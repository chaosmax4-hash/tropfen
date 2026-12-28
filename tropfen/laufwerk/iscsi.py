"""iSCSI-Ziel (RFC 7143) für EIN Tropfen-Laufwerk – nur auf 127.0.0.1, mit CHAP-Anmeldung.

Windows hat einen iSCSI-Initiator eingebaut (Dienst „MSiSCSI“). Tropfen spielt die „Gegenseite“: es stellt die
ENTSCHLÜSSELTE Sicht des Laufwerks als SCSI-Platte bereit. Windows bindet sie wie eine echte Festplatte ein –
mit Laufwerksbuchstabe, NTFS, Datenträgerverwaltung und sogar BitLocker obendrauf. Kein fremder Treiber nötig.

Sicherheit: lauscht nur auf 127.0.0.1 (nicht im Netzwerk erreichbar), zufälliger Port, CHAP mit zufälligem
16-Zeichen-Geheimnis pro Einbindung, höchstens EINE Sitzung gleichzeitig.

Umfang: Fehlerstufe 0, keine Prüfsummen (Loopback), InitialR2T=Yes, ImmediateData=Yes, ein LUN. SCSI: SPC-4/SBC-3
Grundbefehle (INQUIRY mit VPD 00/80/83/B0/B1, READ CAPACITY 10/16, READ/WRITE 6/10/12/16 mit FUA,
SYNCHRONIZE CACHE, MODE SENSE 6/10 mit Caching-Seite, REPORT LUNS, TEST UNIT READY, REQUEST SENSE, VERIFY …)."""
import hashlib, hmac, os, secrets, socket, struct, threading, time
from concurrent.futures import ThreadPoolExecutor

ALL1 = 0xFFFFFFFF
WINDOW = 32                       # so viele Befehle darf der Initiator vorausschicken
OUR_MRDSL = 262144                # so große Datenpakete nehmen wir an
OUR_MAXBURST = 1 << 20
OUR_FIRSTBURST = 262144
MAX_XFER = 16 << 20               # größte Übertragung je Befehl (Schutz vor Speicherverbrauch)
VERSION = b"3.97"


def zufalls_geheimnis(n: int = 16) -> str:
    abc = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
    return "".join(secrets.choice(abc) for _ in range(n))


def _u24(b, o):
    return (b[o] << 16) | (b[o + 1] << 8) | b[o + 2]


def _keys(data: bytes) -> list:
    out = []
    for part in bytes(data).split(b"\x00"):
        if part:
            k, _, v = part.decode("utf-8", "replace").partition("=")
            out.append((k, v))
    return out


def _text(pairs) -> bytes:
    return b"".join(f"{k}={v}".encode() + b"\x00" for k, v in pairs)


class SenseFehler(Exception):
    def __init__(self, key: int, asc: int, ascq: int = 0):
        super().__init__(f"sense {key:x}/{asc:02x}/{ascq:02x}")
        self.key, self.asc, self.ascq = key, asc, ascq


ILLEGAL = 0x05
INVALID_OPCODE = SenseFehler(ILLEGAL, 0x20)
INVALID_FIELD = SenseFehler(ILLEGAL, 0x24)
HALBER_SEKTOR = SenseFehler(ILLEGAL, 0x0E, 0x03)       # „INVALID FIELD IN COMMAND INFORMATION UNIT“
GESPERRT = SenseFehler(0x02, 0x04, 0x03)               # „NOT READY, MANUAL INTERVENTION REQUIRED“


def sense_bytes(e: SenseFehler) -> bytes:
    s = bytearray(18)
    s[0], s[2], s[7], s[12], s[13] = 0x70, e.key, 10, e.asc, e.ascq
    return bytes(s)


class Ruhe:
    """Platte eines gesperrten Laufwerks, die Windows noch nicht loslassen kann (Ziel.ruhen): gleich groß, aber ohne Inhalt."""
    def __init__(self, platte):
        self.bs, self.virt_sektoren, self.nur_lesen = platte.bs, platte.virt_sektoren, True

    def lesen(self, lba: int, n: int): raise GESPERRT
    def schreiben(self, lba: int, data): raise GESPERRT
    def flush(self): pass


class Ziel:
    """platte: Objekt mit bs, virt_sektoren, lesen(lba, n), schreiben(lba, data), flush(); optional nur_lesen."""

    def __init__(self, platte, iqn: str, chap_name: str, chap_geheimnis: str, seriennr: str,
                 port: int = 0, host: str = "127.0.0.1", name: str = "Tropfen", log=None, threads: int = 4):
        self.p = platte
        self.iqn, self.chap_name, self.chap_geheimnis = iqn, chap_name, chap_geheimnis
        self.seriennr = (seriennr or "0")[:32]
        self.name = name
        self.log = log or (lambda *a: None)
        self.threads = threads
        self.nur_lesen = bool(getattr(platte, "nur_lesen", False))
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):                   # Windows: Port gehört nur uns
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:                                                        # Linux: nach Neustart sofort wieder frei
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((host, port))
        self.sock.listen(8)
        self.host, self.port = self.sock.getsockname()[:2]
        self._stop = threading.Event()
        self._conns = set()
        self._lock = threading.Lock()
        self.sitzung = None                       # aktuelle normale Verbindung
        self.fehler = []
        self.zaehler = {"befehle": 0, "lesen": 0, "schreiben": 0, "anmeldungen": 0, "unbekannt": {}}
        self._thread = None

    # ------------------------------------------------------------------ Start/Stopp
    def start(self):
        self._thread = threading.Thread(target=self._accept, name="tropfen-iscsi", daemon=True)
        self._thread.start()
        return self

    def stop(self, warten: float = 10.0):
        self._stop.set()
        try:
            self.sock.close()
        except OSError:
            pass
        with self._lock:
            conns = list(self._conns)
        for c in conns:
            c.schliessen()
        t_end = time.monotonic() + warten
        for c in conns:
            c.warten(max(0.1, t_end - time.monotonic()))

    def ruhen(self):
        """Gesperrt, aber ein anderes Programm hält die Platte in Windows noch offen: Die Verbindung bleibt (sonst hinge Windows an einer
           verschwundenen Platte), Lesen und Schreiben beantwortet das Ziel ab jetzt mit „nicht bereit“. Danach dürfen die Schlüssel weg."""
        self.p, self.nur_lesen = Ruhe(self.p), True
        s = self.sitzung
        if s is not None: s._warte_alle(30)                      # was schon lief, hat die alte Platte noch in der Hand

    def wecken(self, platte):
        """Wieder entsperrt, bevor Windows die Platte losgelassen hat: dieselbe Verbindung zeigt wieder den Inhalt."""
        self.nur_lesen = bool(getattr(platte, "nur_lesen", False)); self.p = platte

    def verbunden(self) -> bool:
        s = self.sitzung
        return bool(s and s.full and not s.closed)

    def _accept(self):
        while not self._stop.is_set():
            try:
                s, addr = self.sock.accept()
            except OSError:
                break
            if addr[0] not in ("127.0.0.1", "::1"):
                s.close()
                continue
            c = _Verbindung(self, s)
            with self._lock:
                self._conns.add(c)
            threading.Thread(target=c.run, name="tropfen-iscsi-conn", daemon=True).start()

    def _weg(self, c):
        with self._lock:
            self._conns.discard(c)
            if self.sitzung is c:
                self.sitzung = None

    def _normal_anmelden(self, c):
        """Höchstens eine normale Sitzung: eine neue (gleicher Initiator, z. B. nach Neuverbindung) ersetzt die alte."""
        with self._lock:
            alt = self.sitzung
            self.sitzung = c
        if alt is not None and alt is not c:
            self.log("iSCSI: alte Sitzung wird ersetzt")
            alt.schliessen()
            alt.warten(15)


class _Task:
    __slots__ = ("itt", "lun", "cdb", "edtl", "lba", "n", "fua", "buf", "recv", "ttt", "r2tsn", "next_off",
                 "burst_end", "cmdsn", "datasn")


class _Verbindung:
    def __init__(self, ziel: Ziel, s: socket.socket):
        self.z = ziel
        self.s = s
        try:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4 << 20)
        except OSError:
            pass
        self.send_lock = threading.Lock()
        self.closed = False
        self.full = False
        self.discovery = False
        self.statsn = secrets.randbelow(1 << 20)
        self.expcmdsn = 0
        self.params = {"MaxRecvDataSegmentLength": 8192, "MaxBurstLength": 262144, "FirstBurstLength": 65536,
                       "ImmediateData": True}
        self.tasks_out = {}            # TTT -> _Task (warten auf Data-Out)
        self.ttt_next = 1
        self.pending = 0               # laufende Befehle im Thread-Pool
        self.pend_cv = threading.Condition()
        self.pool = None
        self.done = threading.Event()
        self.isid = b""
        self.tsih = 0
        self.initiator = ""

    # ---------------------------------------------------------------- Socket
    def _recv(self, n: int) -> bytes:
        buf = bytearray(n)
        mv, got = memoryview(buf), 0
        while got < n:
            k = self.s.recv_into(mv[got:], n - got)
            if k == 0:
                raise ConnectionError("Verbindung beendet")
            got += k
        return bytes(buf)

    def _pdu(self):
        bhs = self._recv(48)
        ahs = bhs[4] * 4
        dlen = _u24(bhs, 5)
        if ahs:
            self._recv(ahs)
        if dlen > max(OUR_MRDSL, 65536) * 2:
            raise ConnectionError("Datenpaket zu groß")
        data = self._recv(dlen + ((-dlen) % 4))[:dlen] if dlen else b""
        return bhs, data

    def _send(self, bhs: bytearray, data: bytes = b"", status: bool = False):
        """Sendet ein PDU. status=True: StatSN wird vergeben und erhöht. Füllt ExpCmdSN/MaxCmdSN."""
        if self.closed:
            return
        dlen = len(data)
        bhs[5:8] = dlen.to_bytes(3, "big")
        with self.send_lock:
            struct.pack_into(">III", bhs, 24, self.statsn & ALL1, self.expcmdsn & ALL1,
                             (self.expcmdsn + WINDOW - 1) & ALL1)
            if status:
                self.statsn = (self.statsn + 1) & ALL1
            pkt = bytes(bhs) + data + b"\x00" * ((-dlen) % 4)
            try:
                self.s.sendall(pkt)
            except OSError:
                self.closed = True

    def schliessen(self):
        self.closed = True
        try:
            self.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.s.close()
        except OSError:
            pass

    def warten(self, t: float):
        self.done.wait(t)

    # ---------------------------------------------------------------- Ablauf
    def run(self):
        try:
            if self._login():
                self.full = True
                self.pool = ThreadPoolExecutor(max_workers=self.z.threads, thread_name_prefix="tropfen-scsi")
                self._full_feature()
        except (ConnectionError, OSError):
            pass
        except Exception as e:                                  # nie still verschlucken: ins Protokoll
            self.z.fehler.append(repr(e))
            self.z.log(f"iSCSI-Fehler: {e!r}")
        finally:
            self.closed = True
            if self.pool:
                with self.pend_cv:                               # laufende Schreibvorgänge zu Ende bringen
                    t_end = time.monotonic() + 30
                    while self.pending and time.monotonic() < t_end:
                        self.pend_cv.wait(0.5)
                self.pool.shutdown(wait=True)
            self.schliessen()
            self.z._weg(self)
            self.done.set()

    # ---------------------------------------------------------------- Anmeldung
    def _login(self) -> bool:
        z = self.z
        auth_ok, chap = False, None
        offered = {}
        resp_keys_extra = []
        first = True
        while True:
            bhs, data = self._pdu()
            if (bhs[0] & 0x3F) != 0x03:
                return False
            flags = bhs[1]
            T, C = bool(flags & 0x80), bool(flags & 0x40)
            csg, nsg = (flags >> 2) & 3, flags & 3
            self.isid, tsih = bhs[8:14], struct.unpack_from(">H", bhs, 14)[0]
            itt = bhs[16:20]
            cmdsn = struct.unpack_from(">I", bhs, 24)[0]
            self.expcmdsn = cmdsn
            while C:                                         # Text über mehrere PDUs
                b2, d2 = self._pdu()
                data += d2
                C = bool(b2[1] & 0x40)
            keys = _keys(data)
            kd = dict(keys)
            out = []
            if first:
                self.initiator = kd.get("InitiatorName", "")
                st = kd.get("SessionType", "Normal")
                self.discovery = st == "Discovery"
                if not self.initiator or (not self.discovery and kd.get("TargetName") != z.iqn):
                    return self._login_fail(itt, 0x02, 0x03 if not self.discovery else 0x07)
                out.append(("TargetPortalGroupTag", "1"))
                if not self.discovery:
                    out.append(("TargetAlias", z.name[:40] or "Tropfen"))
                first = False
            for k, v in keys:
                offered[k] = v
            # ---- Sicherheitsphase
            if csg == 0:
                if "AuthMethod" in kd:
                    methods = [m.strip() for m in kd["AuthMethod"].split(",")]
                    if self.discovery and "None" in methods:
                        out.append(("AuthMethod", "None"))
                        auth_ok = True
                    elif "CHAP" in methods:
                        out.append(("AuthMethod", "CHAP"))
                    else:
                        return self._login_fail(itt, 0x02, 0x01)
                if "CHAP_A" in kd:
                    if "5" not in [a.strip() for a in kd["CHAP_A"].split(",")]:
                        return self._login_fail(itt, 0x02, 0x01)
                    chap = (secrets.randbelow(256), os.urandom(16))
                    out += [("CHAP_A", "5"), ("CHAP_I", str(chap[0])), ("CHAP_C", "0x" + chap[1].hex())]
                if "CHAP_R" in kd:
                    if chap is None or kd.get("CHAP_N") != z.chap_name or "CHAP_I" in kd:
                        return self._login_fail(itt, 0x02, 0x01)       # falscher Name oder gegenseitiges CHAP
                    r = kd["CHAP_R"]
                    try:
                        got = bytes.fromhex(r[2:]) if r[:2].lower() == "0x" else __import__("base64").b64decode(r[2:])
                    except ValueError:
                        return self._login_fail(itt, 0x02, 0x01)
                    want = hashlib.md5(bytes([chap[0]]) + z.chap_geheimnis.encode() + chap[1]).digest()
                    if not hmac.compare_digest(got, want):
                        z.log("iSCSI: CHAP falsch")
                        return self._login_fail(itt, 0x02, 0x01)
                    auth_ok = True
                    chap = None
                if T and not auth_ok:
                    T = False                                          # erst CHAP fertig machen (Stufe halten)
            else:                                                      # ---- Betriebsphase
                if not auth_ok and not self.discovery:
                    return self._login_fail(itt, 0x02, 0x01)           # ohne CHAP keine normale Sitzung
                if not auth_ok and self.discovery:
                    auth_ok = True
            out += self._negotiate(keys, csg)
            for k, v in resp_keys_extra:
                out.append((k, v))
            resp_keys_extra = []
            # Antwort
            r = bytearray(48)
            r[0] = 0x23
            done = T and nsg == 3
            r[1] = (0x80 | (csg << 2) | nsg) if T else (csg << 2)
            r[2], r[3] = 0, 0
            r[8:14] = self.isid
            if done:
                self.tsih = tsih or (secrets.randbelow(0xFFFE) + 1)
                if not self.discovery:
                    z._normal_anmelden(self)
            struct.pack_into(">H", r, 14, self.tsih if done else 0)
            r[16:20] = itt
            self._send(r, _text(out), status=True)
            if done:
                z.zaehler["anmeldungen"] += 1
                if self.discovery: z.log(f"iSCSI: angemeldet (Suche) {self.initiator}")
                else: z.log(f"iSCSI: angemeldet (Platte) {self.initiator}")
                return True

    def _login_fail(self, itt, cls: int, detail: int) -> bool:
        r = bytearray(48)
        r[0], r[1] = 0x23, 0
        r[8:14] = self.isid
        r[16:20] = itt
        r[36], r[37] = cls, detail
        self._send(r, b"", status=True)
        self.z.log(f"iSCSI: Anmeldung abgelehnt ({cls}/{detail})")
        return False

    def _negotiate(self, keys, csg) -> list:
        out = []
        p = self.params
        for k, v in keys:
            if k in ("InitiatorName", "InitiatorAlias", "SessionType", "TargetName", "AuthMethod") or k.startswith("CHAP_"):
                continue
            if k in ("HeaderDigest", "DataDigest"):
                out.append((k, "None"))
            elif k == "MaxRecvDataSegmentLength":
                try:
                    p[k] = max(512, min(int(v), 16 << 20))
                except ValueError:
                    pass
                out.append((k, str(OUR_MRDSL)))
            elif k == "MaxBurstLength":
                p[k] = min(int(v), OUR_MAXBURST) if v.isdigit() else 262144
                out.append((k, str(p[k])))
            elif k == "FirstBurstLength":
                p[k] = min(int(v), OUR_FIRSTBURST) if v.isdigit() else 65536
                out.append((k, str(p[k])))
            elif k == "InitialR2T":
                out.append((k, "Yes"))
            elif k == "ImmediateData":
                p[k] = v == "Yes"
                out.append((k, v if v in ("Yes", "No") else "No"))
            elif k == "MaxConnections":
                out.append((k, "1"))
            elif k == "MaxOutstandingR2T":
                out.append((k, "1"))
            elif k in ("DataPDUInOrder", "DataSequenceInOrder"):
                out.append((k, "Yes"))
            elif k == "ErrorRecoveryLevel":
                out.append((k, "0"))
            elif k == "DefaultTime2Wait":
                out.append((k, v if v.isdigit() else "2"))
            elif k == "DefaultTime2Retain":
                out.append((k, "0"))
            elif k in ("IFMarker", "OFMarker"):
                out.append((k, "No"))
            elif k in ("IFMarkInt", "OFMarkInt"):
                out.append((k, "Irrelevant"))
            elif k in ("TargetAlias", "TargetPortalGroupTag", "TargetAddress"):
                continue
            else:
                out.append((k, "NotUnderstood"))
        if csg == 1 and not any(k == "MaxRecvDataSegmentLength" for k, _ in out):
            out.append(("MaxRecvDataSegmentLength", str(OUR_MRDSL)))
        if p["FirstBurstLength"] > p["MaxBurstLength"]:
            p["FirstBurstLength"] = p["MaxBurstLength"]
        return out

    # ---------------------------------------------------------------- Hauptphase
    def _full_feature(self):
        while not self.closed:
            bhs, data = self._pdu()
            op = bhs[0] & 0x3F
            immediate = bool(bhs[0] & 0x40)
            if op in (0x00, 0x01, 0x02, 0x04, 0x06) and not immediate:
                cmdsn = struct.unpack_from(">I", bhs, 24)[0]
                diff = (cmdsn - self.expcmdsn) & ALL1
                if diff >= WINDOW:                       # außerhalb des Fensters (zu alt/zu weit vorn): verwerfen
                    self.z.log(f"iSCSI: CmdSN {cmdsn} außerhalb des Fensters – verworfen")
                    continue
                self.expcmdsn = (cmdsn + 1) & ALL1
            if op == 0x01:
                self._scsi(bhs, data)
            elif op == 0x05:
                self._data_out(bhs, data)
            elif op == 0x00:
                self._nop(bhs, data)
            elif op == 0x04:
                self._text(bhs, data)
            elif op == 0x06:
                self._logout(bhs)
                return
            elif op == 0x02:
                self._tmf(bhs)
            else:
                self._reject(bhs, 0x04)

    def _reject(self, bhs, reason: int):
        r = bytearray(48)
        r[0], r[1], r[2] = 0x3F, 0x80, reason
        r[16:20] = b"\xff\xff\xff\xff"
        self._send(r, bytes(bhs), status=True)

    def _nop(self, bhs, data):
        if bhs[16:20] == b"\xff\xff\xff\xff":
            return
        r = bytearray(48)
        r[0], r[1] = 0x20, 0x80
        r[8:16] = bhs[8:16]
        r[16:20] = bhs[16:20]
        r[20:24] = b"\xff\xff\xff\xff"
        self._send(r, data[:self.params["MaxRecvDataSegmentLength"]], status=True)

    def _text(self, bhs, data):
        """Frage nach den Zielen (SendTargets). Eine Anfrage ohne gültige Frage danach wird abgelehnt – so macht es auch das Ziel im
           Linux-Kern (LIO), und so verlangt es die libiscsi-Prüfsuite."""
        kd = dict(_keys(data))
        st = kd.pop("SendTargets", None)
        if st is None or bhs[1] & 0x40 or not (st in ("All", "") or st[:4] in ("iqn.", "eui.", "naa.")):
            self._reject(bhs, 0x04)
            return
        out = []
        if st == "All" or st == self.z.iqn or (st == "" and not self.discovery):
            out = [("TargetName", self.z.iqn), ("TargetAddress", f"{self.z.host}:{self.z.port},1")]
        out += [(k, "NotUnderstood") for k in kd]
        r = bytearray(48)
        r[0], r[1] = 0x24, 0x80
        r[16:20] = bhs[16:20]
        r[20:24] = b"\xff\xff\xff\xff"
        self._send(r, _text(out), status=True)

    def _logout(self, bhs):
        self._warte_alle(30)
        r = bytearray(48)
        r[0], r[1], r[2] = 0x26, 0x80, 0
        r[16:20] = bhs[16:20]
        self._send(r, b"", status=True)
        self.z.log("iSCSI: abgemeldet")

    def _tmf(self, bhs):
        func = bhs[1] & 0x7F
        ref = bhs[20:24]
        found = False
        for ttt, t in list(self.tasks_out.items()):       # Schreibbefehle, die noch auf Daten warten: verwerfen
            if func != 1 or t.itt == ref:
                self.tasks_out.pop(ttt, None)
                found = True
        self._warte_alle(60)                              # laufende Befehle zu Ende bringen (Antwort geht vorher raus)
        r = bytearray(48)
        r[0], r[1] = 0x22, 0x80
        if func == 1:
            r[2] = 0 if found else 1                      # 1 = Befehl gibt es nicht (mehr) – war schon fertig
        else:
            r[2] = 0 if func in (2, 3, 4, 5, 6, 7) else 5     # 5 = Funktion nicht unterstützt
        r[16:20] = bhs[16:20]
        self._send(r, b"", status=True)
        self.z.log(f"iSCSI: Task-Management {func}")

    def _warte_alle(self, t: float):
        end = time.monotonic() + t
        with self.pend_cv:
            while self.pending and time.monotonic() < end:
                self.pend_cv.wait(0.2)

    # ---------------------------------------------------------------- SCSI
    def _scsi(self, bhs, data):
        z = self.z
        z.zaehler["befehle"] += 1
        t = _Task()
        t.itt, t.lun, t.cdb = bhs[16:20], bhs[8:16], bhs[32:48]
        t.edtl = struct.unpack_from(">I", bhs, 20)[0]
        t.cmdsn = struct.unpack_from(">I", bhs, 24)[0]
        write = bool(bhs[1] & 0x20)
        op = t.cdb[0]
        if write and op in (0x0A, 0x2A, 0xAA, 0x8A):
            try:
                t.lba, t.n, t.fua = self._rw_cdb(t.cdb)
                self._range(t.lba, t.n)
                if z.nur_lesen:
                    raise SenseFehler(0x07, 0x27)                    # schreibgeschützt
                need = t.n * z.p.bs
                if need > MAX_XFER:
                    raise INVALID_FIELD
            except SenseFehler as e:
                # Daten, die noch kommen könnten, werden nicht angefordert (InitialR2T=Yes) – sofort Fehler melden
                self._status(t, 0x02, e)
                return
            if t.edtl < need and t.edtl % z.p.bs:       # weniger Daten angekündigt, als der Befehl braucht, und kein ganzer
                self._status(t, 0x02, HALBER_SEKTOR, resid_over=need - t.edtl)     # Sektor: nichts schreiben und das auch sagen
                return
            need = min(need, t.edtl)                    # weniger angekündigt als im CDB: nur so viel schreiben
            t.buf = bytearray(need)
            imm = data[:need]
            t.buf[:len(imm)] = imm
            t.recv = len(imm)
            t.r2tsn = 0
            if t.recv >= need:
                self._dispatch(self._do_write, t)
            else:
                self._r2t(t)
            return
        if write and t.edtl:                                         # anderer Befehl mit Daten (MODE SELECT …)
            if t.edtl > MAX_XFER:                                    # (Grok B12/L-07) angekündigte Länge kommt vom
                self._status(t, 0x02, INVALID_FIELD)                 # Gegenüber: nie 4 GiB Speicher dafür reservieren
                return
            t.buf, t.recv, t.r2tsn, t.n, t.lba, t.fua = bytearray(t.edtl), len(data[:t.edtl]), 0, 0, 0, False
            t.buf[:t.recv] = data[:t.edtl]
            if t.recv >= t.edtl:
                self._dispatch(self._do_cmd, t)
            else:
                self._r2t(t)
            return
        self._dispatch(self._do_cmd, t)

    def _dispatch(self, fn, t):
        with self.pend_cv:
            self.pending += 1
        self.pool.submit(self._wrap, fn, t)

    def _wrap(self, fn, t):
        try:
            fn(t)
        except SenseFehler as e:
            self._status(t, 0x02, e)
        except Exception as e:
            self.z.fehler.append(repr(e))
            self.z.log(f"iSCSI: Fehler bei Befehl 0x{t.cdb[0]:02x}: {e!r}")
            voll = getattr(e, "errno", None) == 28 or getattr(e, "winerror", None) in (39, 112)
            schreib = t.cdb[0] in (0x0A, 0x2A, 0xAA, 0x8A)
            self._status(t, 0x02, SenseFehler(0x07, 0x27) if type(e).__name__ == "Geschuetzt" else      # dort liegt ein Geheimfach: „schreibgeschützt“
                         SenseFehler(0x07, 0x27, 0x07) if voll else    # Platz auf dem Träger voll
                         SenseFehler(0x03, 0x0C if schreib else 0x11))         # Schreib-/Lesefehler
        finally:
            with self.pend_cv:
                self.pending -= 1
                self.pend_cv.notify_all()

    def _r2t(self, t):
        mb = self.params["MaxBurstLength"]
        total = len(t.buf)
        want = min(mb, total - t.recv)
        ttt = self.ttt_next
        self.ttt_next = (self.ttt_next % 0x7FFFFFFF) + 1
        t.ttt, t.next_off, t.burst_end, t.datasn = ttt, t.recv, t.recv + want, 0
        self.tasks_out[ttt] = t
        r = bytearray(48)
        r[0], r[1] = 0x31, 0x80
        r[8:16] = t.lun
        r[16:20] = t.itt
        struct.pack_into(">I", r, 20, ttt)
        struct.pack_into(">III", r, 36, t.r2tsn, t.recv, want)
        t.r2tsn += 1
        self._send(r, b"", status=False)

    def _data_out(self, bhs, data):
        ttt = struct.unpack_from(">I", bhs, 20)[0]
        t = self.tasks_out.get(ttt)
        if t is None or t.itt != bhs[16:20]:
            return                                                    # verworfene/fremde Daten ignorieren
        off = struct.unpack_from(">I", bhs, 40)[0]
        end = off + len(data)
        if off < t.next_off or end > t.burst_end:
            self.z.log("iSCSI: Data-Out außerhalb des angeforderten Bereichs")
            self.tasks_out.pop(ttt, None)
            self._status(t, 0x02, SenseFehler(0x0B, 0x0C, 0x0D))    # zu viele/falsche Daten
            return
        datasn = struct.unpack_from(">I", bhs, 36)[0]
        if datasn != t.datasn:                                         # Datenpakete fehlen/doppelt: abbrechen
            self.z.log("iSCSI: falsche DataSN")
            self.tasks_out.pop(ttt, None)
            self._status(t, 0x02, SenseFehler(0x0B, 0x4B, 0x00))
            return
        t.datasn += 1
        t.buf[off:end] = data
        t.next_off = end
        t.recv = max(t.recv, end)
        if bhs[1] & 0x80:                                              # Ende dieses Bursts
            self.tasks_out.pop(ttt, None)
            if t.recv >= len(t.buf):
                self._dispatch(self._do_write if t.n else self._do_cmd, t)
            else:
                self._r2t(t)

    def _status(self, t, status: int, err: SenseFehler = None, resid_under: int = 0, resid_over: int = 0):
        r = bytearray(48)
        r[0], r[1], r[2], r[3] = 0x21, 0x80, 0, status
        if resid_under:
            r[1] |= 0x02
            struct.pack_into(">I", r, 44, resid_under)
        elif resid_over:
            r[1] |= 0x04
            struct.pack_into(">I", r, 44, resid_over)
        r[16:20] = t.itt
        struct.pack_into(">I", r, 36, getattr(t, "r2tsn", 0) or 0)
        data = b""
        if err is not None:
            sb = sense_bytes(err)
            data = struct.pack(">H", len(sb)) + sb
        self._send(r, data, status=True)

    def _data_in(self, t, payload: bytes):
        """Daten zum Initiator (READ, INQUIRY …) + Status im letzten Paket."""
        edtl = t.edtl
        under = over = 0
        if len(payload) > edtl:
            over = len(payload) - edtl
            payload = payload[:edtl]
        elif len(payload) < edtl:
            under = edtl - len(payload)
        if not payload:
            self._status(t, 0x00, None, resid_under=under, resid_over=over)
            return
        mrdsl = self.params["MaxRecvDataSegmentLength"]
        mb = self.params["MaxBurstLength"]
        mv, total, off, datasn = memoryview(payload), len(payload), 0, 0
        while off < total:
            n = min(mrdsl, total - off, mb - (off % mb))
            last = off + n >= total
            r = bytearray(48)
            r[0] = 0x25
            fl = 0
            if last or (off + n) % mb == 0:
                fl |= 0x80
            if last:
                fl |= 0x01
                if under:
                    fl |= 0x02
                    struct.pack_into(">I", r, 44, under)
                elif over:
                    fl |= 0x04
                    struct.pack_into(">I", r, 44, over)
            r[1] = fl
            r[3] = 0
            r[8:16] = t.lun
            r[16:20] = t.itt
            r[20:24] = b"\xff\xff\xff\xff"
            struct.pack_into(">II", r, 36, datasn, off)
            self._send(r, bytes(mv[off:off + n]), status=last)
            off += n
            datasn += 1

    # ---------------------------------------------------------------- Befehle
    def _range(self, lba: int, n: int):
        if lba + n > self.z.p.virt_sektoren:
            raise SenseFehler(ILLEGAL, 0x21)

    @staticmethod
    def _rw_cdb(c: bytes):
        op = c[0]
        if op in (0x08, 0x0A):
            lba = ((c[1] & 0x1F) << 16) | (c[2] << 8) | c[3]
            return lba, (c[4] or 256), False
        if c[1] >> 5:                                                   # RD/WRPROTECT: kein Schutzinformations-Format
            raise INVALID_FIELD
        if op in (0x28, 0x2A):
            return struct.unpack_from(">I", c, 2)[0], struct.unpack_from(">H", c, 7)[0], bool(c[1] & 0x08)
        if op in (0xA8, 0xAA):
            return struct.unpack_from(">I", c, 2)[0], struct.unpack_from(">I", c, 6)[0], bool(c[1] & 0x08)
        if op in (0x88, 0x8A):
            return struct.unpack_from(">Q", c, 2)[0], struct.unpack_from(">I", c, 10)[0], bool(c[1] & 0x08)
        raise INVALID_OPCODE

    def _do_write(self, t):
        p = self.z.p
        full = t.n * p.bs
        blocks = len(t.buf) // p.bs
        if blocks:
            p.schreiben(t.lba, bytes(t.buf[:blocks * p.bs]))
            if t.fua:
                p.flush()
        self.z.zaehler["schreiben"] += 1
        self._status(t, 0x00, None, resid_under=max(0, t.edtl - full), resid_over=max(0, full - t.edtl))

    def _do_cmd(self, t):
        z, p, c = self.z, self.z.p, t.cdb
        op = c[0]
        lun0 = t.lun == b"\x00" * 8
        if op == 0xA0:                                                   # REPORT LUNS
            self._data_in(t, struct.pack(">II", 8, 0) + b"\x00" * 8)
            return
        if op == 0x12:                                                   # INQUIRY
            self._data_in(t, self._inquiry(c, lun0))
            return
        if not lun0:
            raise SenseFehler(ILLEGAL, 0x25)
        if op in (0x08, 0x28, 0xA8, 0x88):                               # READ
            lba, n, _fua = self._rw_cdb(c)
            self._range(lba, n)
            if n * p.bs > MAX_XFER:
                raise INVALID_FIELD
            data = p.lesen(lba, n) if n else b""
            z.zaehler["lesen"] += 1
            self._data_in(t, data)
            return
        if op == 0x00 and isinstance(p, Ruhe):
            raise GESPERRT
        if op == 0x00 or op in (0x1B, 0x1E):                             # TEST UNIT READY, START STOP, PREVENT
            self._status(t, 0x00)
            return
        if op in (0x35, 0x91):                                           # SYNCHRONIZE CACHE
            p.flush()
            self._status(t, 0x00)
            return
        if op == 0x25:                                                   # READ CAPACITY(10)
            last = p.virt_sektoren - 1
            self._data_in(t, struct.pack(">II", min(last, 0xFFFFFFFF), p.bs))
            return
        if op == 0x9E and (c[1] & 0x1F) == 0x10:                         # READ CAPACITY(16)
            exp = 3 if p.bs == 512 else 0                                # „physisch 4 KiB“ → Windows richtet aus
            d = struct.pack(">QIBBH", p.virt_sektoren - 1, p.bs, 0, exp, 0) + b"\x00" * 16
            alloc = struct.unpack_from(">I", c, 10)[0]
            self._data_in(t, d[:alloc])
            return
        if op in (0x1A, 0x5A):                                           # MODE SENSE 6/10
            self._data_in(t, self._mode_sense(c))
            return
        if op in (0x15, 0x55):                                           # MODE SELECT: annehmen, nichts ändern
            self._status(t, 0x00)
            return
        if op == 0x03:                                                   # REQUEST SENSE
            alloc = c[4]
            self._data_in(t, sense_bytes(SenseFehler(0, 0))[:alloc])
            return
        if op in (0x2F, 0xAF, 0x8F):                                     # VERIFY 10/12/16
            bytchk = (c[1] >> 1) & 3
            if c[1] >> 5 or bytchk == 2:
                raise INVALID_FIELD
            if op == 0x8F:
                lba, n = struct.unpack_from(">QI", c, 2)
            else:
                lba = struct.unpack_from(">I", c, 2)[0]
                n = struct.unpack_from(">H", c, 7)[0] if op == 0x2F else struct.unpack_from(">I", c, 6)[0]
            self._range(lba, n)
            if bytchk and n:                                             # mit Datenvergleich
                if n * p.bs > MAX_XFER:
                    raise INVALID_FIELD
                want = bytes(t.buf or b"")
                if bytchk == 3:
                    want = want[:p.bs] * n
                if len(want) < n * p.bs:
                    raise INVALID_FIELD
                if p.lesen(lba, n) != want[:n * p.bs]:
                    raise SenseFehler(0x0E, 0x1D)                        # MISCOMPARE
            self._status(t, 0x00)
            return
        z.zaehler["unbekannt"][op] = z.zaehler["unbekannt"].get(op, 0) + 1
        raise INVALID_OPCODE

    def _inquiry(self, c, lun0) -> bytes:
        z, p = self.z, self.z.p
        alloc = struct.unpack_from(">H", c, 3)[0]
        if c[1] & 0x01:                                                  # VPD
            if not lun0:
                raise SenseFehler(ILLEGAL, 0x25)
            page = c[2]
            if page == 0x00:
                pages = bytes([0x00, 0x80, 0x83, 0xB0, 0xB1])
                d = bytes([0, 0x00, 0, len(pages)]) + pages
            elif page == 0x80:
                sn = z.seriennr.encode("ascii", "replace")
                d = bytes([0, 0x80, 0, len(sn)]) + sn
            elif page == 0x83:
                u = bytes.fromhex(z.seriennr[:32].ljust(32, "0")) if all(
                    ch in "0123456789abcdefABCDEF" for ch in z.seriennr[:32]) else hashlib.sha256(z.seriennr.encode()).digest()[:16]
                naa = bytes([0x30 | (u[0] & 0x0F)]) + u[1:8]
                t10 = b"TROPFEN " + z.seriennr.encode("ascii", "replace")
                des = bytes([0x01, 0x03, 0, 8]) + naa + bytes([0x02, 0x01, 0, len(t10)]) + t10
                d = bytes([0, 0x83]) + struct.pack(">H", len(des)) + des
            elif page == 0xB0:
                mx = MAX_XFER // p.bs
                d = bytearray(0x40)
                d[1], d[3] = 0xB0, 0x3C
                struct.pack_into(">HII", d, 6, max(1, 4096 // p.bs), mx, min(mx, (1 << 20) // p.bs))
                d = bytes(d)
            elif page == 0xB1:
                d = bytearray(0x40)
                d[1], d[3] = 0xB1, 0x3C
                d = bytes(d)
            else:
                raise INVALID_FIELD
            return d[:alloc]
        if c[2]:
            raise INVALID_FIELD
        d = bytearray(96)
        d[0] = 0x00 if lun0 else 0x7F
        d[2], d[3], d[4], d[7] = 0x06, 0x12, 91, 0x02
        d[8:16] = b"TROPFEN "
        d[16:32] = b"Tropfen-Laufwerk"
        d[32:36] = VERSION
        d[36:56] = b" " * 20
        struct.pack_into(">HHHH", d, 58, 0x0460, 0x04C0, 0x0960, 0x0000)  # SPC-4, SBC-3, iSCSI
        return bytes(d[:alloc])

    def _mode_sense(self, c) -> bytes:
        p = self.z.p
        six = c[0] == 0x1A
        dbd = bool(c[1] & 0x08)
        pc, page, sub = c[2] >> 6, c[2] & 0x3F, c[3]
        alloc = c[4] if six else struct.unpack_from(">H", c, 7)[0]
        if pc == 3:
            raise SenseFehler(ILLEGAL, 0x39)                                  # gespeicherte Werte: gibt es nicht
        caching = bytearray(20)
        caching[0], caching[1] = 0x08, 0x12
        caching[2] = 0x04 if pc != 1 else 0x00                                # WCE (Schreibcache an)
        control = bytearray(12)
        control[0], control[1] = 0x0A, 0x0A
        if sub not in (0, 0xFF):
            raise INVALID_FIELD
        if page == 0x08:
            pages = bytes(caching)
        elif page == 0x0A:
            pages = bytes(control)
        elif page == 0x3F:
            pages = bytes(caching) + bytes(control)
        else:
            raise INVALID_FIELD
        devspec = 0x10 | (0x80 if self.z.nur_lesen else 0)                    # DPOFUA, ggf. schreibgeschützt
        bd = b""
        if not dbd:
            nb = p.virt_sektoren if p.virt_sektoren <= 0xFFFFFF else 0
            bd = bytes([0]) + nb.to_bytes(3, "big") + bytes([0]) + p.bs.to_bytes(3, "big")
        if six:
            body = bytes([0, devspec, len(bd)]) + bd + pages
            out = bytes([len(body)]) + body
        else:
            body = bytes([0, devspec, 0, 0]) + struct.pack(">H", len(bd)) + bd + pages
            out = struct.pack(">H", len(body)) + body
        return out[:alloc]
