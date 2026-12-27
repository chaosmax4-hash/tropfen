"""Übertragungs-Schicht: Direktverbindung (Tropfen 3.6) – zwei Tropfen-Programme verbinden sich per Ton (Funkgerät mit
   PTT/VOX, Kabel, Lautsprecher und Mikrofon) und tauschen verschlüsselt Nachrichten und Dateien in BEIDE Richtungen aus.

   Aufbau (Krypto siehe core/linkkeys.py):
      A: RUF (Nonce_A, CPace ya·G, X25519_A, Wünsche: Schlüsseltausch? Vollduplex? Funk-Art) + Probe  ──►  B
         (3.9.7, E2: ohne Kennung und ohne Prüfwert aus dem Schlüsselbund – ein Mithörer hat nichts zum Raten)
      B: beide Schlüsselbunde nicht öffentlich und kein Tausch verlangt -> „psk“ (CPace: G aus dem eigenen
         Schlüsselbund – ob er passt, zeigt erst die Prüfsumme der Annahme bei A);  ist einer öffentlich oder will A
         tauschen und beide erlauben den Tausch -> „kex“;  sonst ABGELEHNT
      B: ANNAHME (Nonce_B, yb·G bzw. X25519_B, [ML-KEM-Schlüssel, Festlegung], Bericht A→B) + Probe  ◄──  A misst B→A
         A: Prüfsumme falsch bei „psk“ -> ANDERER Schlüsselbund: mit erlaubtem Tausch noch einmal rufen (jetzt „kex“),
            sonst ablehnen (beide Seiten sagen warum)
      A: BESTÄTIGUNG (Bericht B→A, [ML-KEM-Kapsel, Zufallszahl N_A]) [+ erste Daten]               ──►  verbunden
      B: erste Quittung (deckt bei „kex“ N_B auf)                                                   ◄──  Vergleichscode
   Bei „kex“ zeigen beide Seiten denselben 6-stelligen Vergleichscode: vorlesen und vergleichen. Stimmt er, merken sich
   beide den aus dem Tausch abgeleiteten Schlüsselbund – beim nächsten Mal gilt „psk“, ganz ohne Code.

   Übertragen: jede Nachricht/Datei ist ein verschlüsselter Datenstrom aus Blöcken (Metadaten-Block + Inhaltsblöcke à
   32 KiB, XChaCha20-Poly1305 je Block, Nonce aus Übertragung und Blocknummer, die AAD bindet Richtung, Gesamtlänge und
   „letzter Block“). Dateien werden stückweise von der Platte gelesen und beim Empfänger sofort in eine Teil-Datei im
   Empfangsordner geschrieben: die Größe begrenzt nur die Sendezeit (5 GB brauchen bei 20 kbit/s gut drei Wochen).
   Selective-Repeat-ARQ in Segmenten à 240 Byte; jeder Funkrahmen trägt einen HMAC (je Richtung ein eigener Schlüssel).
      eine Sendung:  [QUITTUNG] [Probe] [Datenrahmen … der Sendung Nr. k, der letzte mit „Ende“]
   Der Empfänger misst Proben und Datenrahmen und empfiehlt mit der Quittung die schnellste sichere Einstellung für die
   nächste Sendung – unter den 10 Stufen der gewählten Funk-Art (bzw. frei): Band, Modulation, Coderate, Spitzen-
   begrenzung und Pegel passen sich laufend an, auch mitten in einer Datei.
   Halbduplex (ein Kanal): die Seiten wechseln sich blockweise ab; wer quittiert, hängt eigene Daten an – beide
   Richtungen kommen gleichzeitig voran. Vollduplex (nur wenn BEIDE es eingeschaltet haben: getrennte Hin- und
   Rückwege, z. B. Kabel oder zwei Frequenzen): beide senden ohne Pause, bis zu zwei Sendungen ohne Quittung.
   Nebenbei bleibt alles von Live-Funk aktiv (normale Tropfen-Rahmen, Sitzungen, Kanaltests, Auto-Rate-Sendungen und
   automatische Antworten) – Live-Funk und Direktverbindung laufen in EINER Engine."""
import bisect, collections, json, math, os, random, re, shutil, struct, zlib

from tropfen import resources
from tropfen.i18n import N_, Text, t as _t
from tropfen.deps import np
from tropfen.errors import CryptoError
from tropfen.audio.ofdm import (LDPC_N, OFDM_MODS, OFDM_PROFILE_DEFS, OFDM_RATES, PTYPE_LINK, OFDM_MOD_NAMES,
                                OFDM_RATE_NAMES, ofdm_frame_seconds, ofdm_net_bps, ofdm_tx_frames)
from tropfen.audio.channeltest import OFDM_REQ_SNR, TEST_PLAN, noise_slope, ofdm_recommend, ofdm_test_tx
from tropfen.audio.live import LiveEngine, probe_seconds
from tropfen.audio.presets import FUNK_LEITERN, funk_erlaubt, funk_profile
from tropfen.core.linkkeys import (COMMIT_LEN, HAS_KEM, HAS_X25519, PAKE, SCHICHTEN, TAG_LEN, LinkSession, commit_hash, cpace_new, exchanged_bundle, fingerprint_text,
                                   kem_decaps, kem_encaps, kem_level, kem_new, sas_code, session_okm, transcript, x25519_new, x25519_shared)
from tropfen.version import VERSION

LINK_MAGIC = b"TL"
LINK_VERSION = 2
K_CONNECT, K_ACCEPT, K_CONFIRM, K_DATA, K_ACK, K_BYE, K_REJECT = 1, 2, 3, 4, 5, 6, 7
KIND_NAMES = {1: "Ruf", 2: "Annahme", 3: "Bestätigung", 4: "Daten", 5: "Quittung", 6: "Trennen", 7: "Abgelehnt"}
FL_INIT = 1                       # Kopf-Flag: Rahmen der rufenden Seite (A) – eigene Rahmen (Echo) fallen so heraus
HEAD = 13                         # "TL" | Version | Art | Flags | Verbindung 4 | Zähler 2 | Rest der Sendung (1/10 s) 2
SEG = 240                         # Bytes je Segment
DATA_HEAD = 20                    # Übertragung 4 | Flags 1 | Gesamtlänge 8 | Metadaten 2 | Sendung 4 | Läufe 1
RUNS_PER_FRAME = 8
MAX_ACK_RUNS = 200
MAX_META = 4096
F_LAST, F_FILE, F_COMP = 1, 2, 4
ST_RUN, ST_DONE, ST_REJ = 0, 1, 2
SPAN = (8 << 20) // SEG           # so weit (in Segmenten) darf der Sender dem Empfänger vorauseilen (≈ 8 MiB)
MAX_INCOMING = 16
CACHE_CHUNKS = 48
PROFILE_PROBE = {0: 0, 1: 3, 2: 6}  # Testrahmen je Band bei 0 dB
LOW_PROBE = 2                       # P0 bei −12 dB: ist die Strecke rauschbegrenzt?
LINK_PROBE_TIDS = (0, 2, 3, 6)
ROBUST = {"pid": 0, "b": 2, "ri": 0, "spitze": "leistung", "level_db": 0.0}
# (3.8) Steuerrahmen noch robuster, wenn die Gegenstelle meldet, dass meine Quittungen nicht ankommen
CTRL_MODES = (ROBUST, dict(ROBUST, b=1), dict(ROBUST, pid=1, b=1))      # QPSK 1/2 · BPSK 1/2 · BPSK 1/2 schmal
MARGIN_MIN, MARGIN_MAX = 2.0, 6.0
DUPLEX_WINDOW = 2
_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


# ---------- Pakete ----------
def pack(kind: int, flags: int, link_id: bytes, seq: int, body: bytes, rest_s: float = 0.0, tagger=None) -> bytes:
    rest = max(0, min(65535, int(math.ceil(rest_s * 10))))
    p = LINK_MAGIC + bytes([LINK_VERSION, kind, flags]) + link_id + struct.pack(">HH", seq & 0xFFFF, rest) + body
    return p + (tagger(p) if tagger is not None else bytes(TAG_LEN))


def unpack(p: bytes) -> dict:
    """Streng (fremde/kaputte Daten -> ValueError). Die Prüfsumme prüft der Aufrufer (welcher Schlüssel, hängt
       von der Art ab)."""
    if (len(p) < HEAD + TAG_LEN or p[:2] != LINK_MAGIC or p[2] != LINK_VERSION or p[3] not in KIND_NAMES
            or p[4] & ~FL_INIT):
        raise ValueError("kein Rahmen der Direktverbindung")
    seq, rest = struct.unpack(">HH", p[9:13])
    return dict(kind=p[3], init=bool(p[4] & FL_INIT), link_id=p[5:9], seq=seq, rest_s=rest / 10.0,
                body=p[HEAD:-TAG_LEN], signed=p[:-TAG_LEN], tag=p[-TAG_LEN:])


def _js(obj) -> bytes:
    return zlib.compress(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8"), 9)


def _unjs(b: bytes, limit: int = 64 << 10):
    z = zlib.decompressobj()
    try:
        raw = z.decompress(b, limit)
        if z.unconsumed_tail or not z.eof: raise ValueError("zu groß")
        obj = json.loads(raw.decode("utf-8"))
    except (zlib.error, UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
        raise ValueError("Inhalt unlesbar") from None
    if not isinstance(obj, dict): raise ValueError("Inhalt unlesbar")
    return obj


def _safe_js(b: bytes) -> dict:
    try:
        return _unjs(b)
    except ValueError:
        return {}


def _split_meta(body: bytes, off: int):
    """[u16 Länge | JSON (zlib) | Rest] ab off -> (dict, Rest); ValueError bei Unsinn."""
    if len(body) < off + 2: raise ValueError("zu kurz")
    n = struct.unpack(">H", body[off:off + 2])[0]
    if len(body) < off + 2 + n: raise ValueError("zu kurz")
    return _unjs(body[off + 2:off + 2 + n]), body[off + 2 + n:]


def _with_meta(obj: dict) -> bytes:
    j = _js(obj)
    return struct.pack(">H", len(j)) + j


def _int(v, lo=0, hi=1 << 62):
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi: raise ValueError("keine gültige Zahl")
    return v


def _max_total() -> int:
    ch = resources.LINK_CHUNK
    return resources.MAX_LINK_BYTES + MAX_META + 16 + 16 * (resources.MAX_LINK_BYTES // ch + 2)


def data_body(tid: int, flags: int, total: int, meta_len: int, batch: int, runs, payload: bytes) -> bytes:
    return (struct.pack(">IBQHIB", tid, flags, total, meta_len, batch & 0xFFFFFFFF, len(runs))
            + b"".join(struct.pack(">IH", s, c) for s, c in runs) + payload)


def parse_data(body: bytes) -> dict:
    if len(body) < DATA_HEAD: raise ValueError("Datenrahmen zu kurz")
    tid, flags, total, mlen, batch, nr = struct.unpack(">IBQHIB", body[:DATA_HEAD])
    if (flags & ~(F_LAST | F_FILE | F_COMP) or not 0 < total <= _max_total() or not 2 <= mlen <= MAX_META
            or not 0 < nr <= RUNS_PER_FRAME or len(body) < DATA_HEAD + 6 * nr):
        raise ValueError("Datenrahmen: ungültige Kopfdaten")
    nseg = -(-total // SEG)
    runs, pos, prev = [], DATA_HEAD, 0
    for _ in range(nr):
        s, c = struct.unpack(">IH", body[pos:pos + 6]); pos += 6
        if c == 0 or s < prev or s + c > nseg: raise ValueError("Datenrahmen: Segmentnummern ungültig")
        runs.append((s, c)); prev = s + c
    payload = body[pos:]
    want = sum(c for _s, c in runs) * SEG
    if runs[-1][0] + runs[-1][1] == nseg: want -= SEG - (total - (nseg - 1) * SEG)       # letztes Segment ist kürzer
    if len(payload) != want: raise ValueError("Datenrahmen: Länge passt nicht")
    return dict(tid=tid, flags=flags, total=total, meta_len=mlen, batch=batch, runs=runs, payload=payload)


def to_runs(idx):
    runs = []
    for i in sorted(idx):
        if runs and runs[-1][0] + runs[-1][1] == i: runs[-1][1] += 1
        else: runs.append([i, 1])
    return [tuple(r) for r in runs]


def _in_runs(i: int, runs, starts) -> bool:
    k = bisect.bisect_right(starts, i) - 1
    return k >= 0 and i < runs[k][0] + runs[k][1]


# ---------- Dateinamen der Gegenstelle ----------
def safe_name(name: str) -> str:
    """Dateiname der Gegenstelle -> sicherer Name (kein Pfad, keine verbotenen Zeichen, keine Gerätenamen)."""
    n = os.path.basename(str(name).replace("\\", "/")).strip()
    n = "".join(c if c not in '<>:"/\\|?*' and ord(c) >= 32 else "_" for c in n)[:180].rstrip(" .")
    if not n or n in (".", "..") or n.split(".")[0].upper() in _WIN_RESERVED:
        n = "empfangen_" + (n or "datei.bin")
    return n


def free_name(path: str) -> str:
    if not os.path.exists(path): return path
    stem, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(f"{stem} ({n}){ext}"): n += 1
    return f"{stem} ({n}){ext}"


def _create_private(path: str):
    """Neue Datei nur für den eigenen Benutzer (Linux/macOS 600) – nie eine vorhandene überschreiben."""
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    return os.fdopen(fd, "w+b")


# ---------- Einstellungen („Modus“) ----------
def mode_kbps(m: dict) -> float:
    return ofdm_net_bps(m["pid"], m["b"], m["ri"]) / 1000


def mode_text(m: dict) -> str:
    from tropfen.i18n import zahl
    return f"{OFDM_MOD_NAMES[m['b']]} {OFDM_RATE_NAMES[m['ri']]} · P{m['pid']} · {zahl(mode_kbps(m))} kbit/s"


def ladder(pid: int):
    return sorted(((b, ri) for b in OFDM_MODS for ri in range(len(OFDM_RATES))), key=lambda m: OFDM_REQ_SNR[m[0]][m[1]])


def step_down(m: dict, rungs: int, stufen: str = "frei") -> dict:
    """rungs Stufen langsamer: innerhalb der 10 Stufen der Funk-Art (Band darf wechseln) bzw. frei im selben Band."""
    lad = FUNK_LEITERN.get(stufen)
    if lad is None:
        lad1 = ladder(m["pid"])
        i = lad1.index((m["b"], m["ri"])) if (m["b"], m["ri"]) in lad1 else 0
        b, ri = lad1[max(0, i - rungs)]
        return dict(m, b=b, ri=ri)
    key = (m["pid"], m["b"], m["ri"])
    if key in lad:
        i = lad.index(key)
    else:
        kb = mode_kbps(m) * 1000 + 1e-6
        i = max([j for j, r in enumerate(lad) if ofdm_net_bps(*r) <= kb], default=0)
    p, b, ri = lad[max(0, i - rungs)]
    return dict(m, pid=p, b=b, ri=ri)


def stufe_nr(m: dict, stufen: str):
    """Nummer der Stufe (1 … 10) innerhalb der Funk-Art – None bei „frei“ oder unbekannter Einstellung."""
    lad = FUNK_LEITERN.get(stufen)
    key = (m["pid"], m["b"], m["ri"])
    return lad.index(key) + 1 if lad is not None and key in lad else None


def valid_mode(e) -> dict:
    """Empfehlung aus einer Quittung prüfen (fremde Werte nie ungeprüft übernehmen)."""
    try:
        m = dict(pid=int(e["pid"]), b=int(e["b"]), ri=int(e["ri"]), level_db=float(e.get("level_db", 0.0)),
                 spitze=e.get("spitze") if e.get("spitze") in ("leistung", "sauber") else "leistung")
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    if m["pid"] not in OFDM_PROFILE_DEFS or m["b"] not in OFDM_MODS or not 0 <= m["ri"] < len(OFDM_RATES) \
            or not -40 <= m["level_db"] <= 0:
        return None
    return m


def parse_fix(v):
    """Feste Einstellung von Hand: (Band, Bit/Symbol, Rate-Index) bzw. None = automatisch."""
    if v is None or v == "auto" or v == "": return None
    try:
        p, b, ri = (int(x) for x in v)
    except (TypeError, ValueError):
        return None
    return (p, b, ri) if valid_mode({"pid": p, "b": b, "ri": ri}) is not None else None


def parse_cr(v):
    """Coderate von Hand: Rate-Index 0 … 4 (1/2, 2/3, 3/4, 5/6, 1/3) bzw. None = automatisch."""
    if v is None or v == "auto" or v == "" or isinstance(v, bool): return None
    try:
        v = int(v)
    except (TypeError, ValueError):
        return None
    return v if 0 <= v < len(OFDM_RATES) else None


def with_rate(m: dict, ri: int) -> dict:
    """(3.8.5) Empfehlung m auf Coderate ri umrechnen: im selben Band die schnellste Modulation, die mit ri höchstens
       so viel Signal braucht wie m – mehr Fehlerschutz kostet Tempo, nie Sicherheit."""
    if m is None or ri is None or m.get("ri") == ri: return m
    need = OFDM_REQ_SNR[m["b"]][m["ri"]]
    ok = [b for b in OFDM_MODS if OFDM_REQ_SNR[b][ri] <= need + 1e-9]
    return dict(m, b=max(ok) if ok else min(OFDM_MODS), ri=ri)


def probe_tids(stufen: str) -> list:
    """Testrahmen beim Verbindungsaufbau: P0 bei 0 und −12 dB + die anderen Bänder der Funk-Art."""
    if stufen not in FUNK_LEITERN: return list(LINK_PROBE_TIDS)
    return [PROFILE_PROBE[0], LOW_PROBE] + [PROFILE_PROBE[p] for p in funk_profile(stufen) if p != 0]


# ---------- Datenstrom ----------
class Layout:
    """Aufteilung eines verschlüsselten Datenstroms: Block 0 = Metadaten (meta_len Byte Klartext), Blöcke 1 … = Inhalt
       (je LINK_CHUNK Byte Klartext, der letzte kürzer); jeder Block + 16 Byte Prüfwert. Aus (Gesamtlänge,
       Metadatenlänge) – beide stehen in jedem Datenrahmen – ergibt sich alles Weitere."""

    def __init__(self, total: int, meta_len: int):
        ch = resources.LINK_CHUNK
        if not 2 <= meta_len <= MAX_META: raise ValueError("Datenstrom: Metadaten ungültig")
        m0 = meta_len + 16
        if total < m0: raise ValueError("Datenstrom: zu kurz")
        rest = total - m0
        step = ch + 16
        n = -(-rest // step)
        if n and rest - (n - 1) * step < 17: raise ValueError("Datenstrom: Länge ungültig")
        self.total, self.meta_len, self.m0, self.step, self.ch = total, meta_len, m0, step, ch
        self.content = rest - 16 * n
        if self.content > resources.MAX_LINK_BYTES: raise ValueError("Datenstrom: zu groß")
        self.nchunks = n + 1
        self.nseg = -(-total // SEG)

    @staticmethod
    def total_for(meta_len: int, content: int) -> int:
        return meta_len + 16 + content + 16 * (-(-content // resources.LINK_CHUNK))

    def chunk_span(self, c: int):
        if c == 0: return 0, self.m0
        a = self.m0 + (c - 1) * self.step
        return a, min(a + self.step, self.total)

    def chunk_at(self, pos: int) -> int:
        return 0 if pos < self.m0 else 1 + (pos - self.m0) // self.step

    def seg_span(self, i: int):
        a = i * SEG
        return a, min(a + SEG, self.total)


def chunk_nonce(tid: int, c: int, from_init: bool) -> bytes:
    return b"TLv2" + struct.pack(">IQ", tid, c) + bytes([1 if from_init else 2]) + bytes(7)


def chunk_aad(link_id: bytes, tid: int, c: int, lay: Layout, from_init: bool) -> bytes:
    return (b"Tropfen3.6/Link|" + link_id + bytes([1 if from_init else 2])
            + struct.pack(">IQQHB", tid, c, lay.total, lay.meta_len, 1 if c == lay.nchunks - 1 else 0))


# ---------- (3.9, Punkt 49) Fortsetzen: Teile bleiben auf der Platte, auch nach Abbruch, Trennung oder Neustart ----------
RESUME_DIR = ".tropfen-teile"
RESUME_DAYS = 30
FID_MAX = 1 << 30                    # größere Dateien gehen nach einer Unterbrechung von vorn los (Prüfsumme bräuchte zu lange)
_FID = re.compile(r"[0-9a-f]{32}")


def file_fid(name: str, size: int, path: str = None, data=None) -> str:
    """Kennung einer Datei zum Fortsetzen: Name, Größe und der GANZE Inhalt. Anfang, Ende und Änderungszeit genügten nicht: Manche Programme
       (z. B. VeraCrypt) ändern eine Datei in der Mitte und stellen die Zeit zurück – der Empfänger hätte Altes und Neues gemischt."""
    import hashlib
    h = hashlib.sha256(f"Tropfen/fid2|{name}|{size}|".encode("utf-8"))
    if path is not None:
        with open(path, "rb") as f:
            while b := f.read(1 << 20): h.update(b)
    else:
        h.update(data)
    return h.hexdigest()[:32]


def fid_ok(fid) -> bool:
    """Die Kennung schickt die Gegenstelle, und sie wird hier zum Dateinamen: nur genau so, wie file_fid sie macht (kein „../“, kein Pfad)."""
    return isinstance(fid, str) and _FID.fullmatch(fid) is not None


def _resume_paths(recv_dir: str, fid: str):
    d = os.path.join(recv_dir, RESUME_DIR)
    return d, os.path.join(d, fid + ".part"), os.path.join(d, fid + ".json")


def resume_list(recv_dir: str) -> list:
    """Angefangene Empfänge: [{fid, name, groesse, fertig_bytes, zeit}] (alte Reste > 30 Tage werden entfernt)."""
    import time as _zeit
    d = os.path.join(recv_dir or "", RESUME_DIR); out = []
    try: names = os.listdir(d)
    except OSError: return out
    for n in names:
        if not (n.endswith(".json") and fid_ok(n[:-5])): continue
        p = os.path.join(d, n)
        try:
            with open(p, encoding="utf-8") as f: r = json.load(f)
            if _zeit.time() - float(r.get("zeit", 0)) > RESUME_DAYS * 86400:
                for q in (p, p[:-5] + ".part"):
                    try: os.remove(q)
                    except OSError: pass
                continue
            out.append(r)
        except (OSError, ValueError):
            continue
    return out


class OutTransfer:
    """Ausgehende Nachricht/Datei. Inhalt im Speicher (data) oder stückweise von der Platte (path). Nur der Rand des
       Sendefensters wird verwaltet (nächstes neues Segment, verlorene Segmente, Segmente unterwegs) – nie eine Liste
       aller Segmente: auch viele GB bleiben schnell und klein."""

    def __init__(self, tid: int, art: str, name: str, typ: str, size: int, meta: bytes, sess, link_id: bytes,
                 from_init: bool, data=None, path: str = None, comp: bool = False):
        self.tid, self.art, self.name, self.typ, self.size, self.comp = tid, art, name, typ, size, comp
        self.meta, self.sess, self.link_id, self.from_init = meta, sess, link_id, from_init
        self.data, self.path, self.fh, self.stat = data, path, None, None
        if path is not None:
            self.fh = open(path, "rb")
            st = os.fstat(self.fh.fileno()); self.stat = (st.st_size, st.st_mtime_ns)
            content = st.st_size
        else:
            content = len(data)
        self.lay = Layout(Layout.total_for(len(meta), content), len(meta))
        self.n = self.lay.nseg
        self.next_new = 0; self.retx = set(); self.inflight = {}      # Segment -> Nummer der Sendung
        self.base = 0; self.have = 0; self.done = False; self.failed = None
        self.cache = collections.OrderedDict()

    def close(self):
        if self.fh is not None:
            try: self.fh.close()
            except OSError: pass
            self.fh = None

    def _plain(self, c: int) -> bytes:
        if c == 0: return self.meta
        a, b = self.lay.chunk_span(c)
        off, ln = (c - 1) * self.lay.ch, b - a - 16
        if self.data is not None: return bytes(self.data[off:off + ln])
        st = os.fstat(self.fh.fileno())
        if (st.st_size, st.st_mtime_ns) != self.stat:
            raise ValueError(f"Datei „{self.name}“ wurde während des Sendens verändert – Übertragung abgebrochen.")
        self.fh.seek(off)
        b = self.fh.read(ln)
        if len(b) != ln: raise ValueError(f"Datei „{self.name}“ ließ sich nicht vollständig lesen.")
        return b

    def sealed(self, c: int) -> bytes:
        ct = self.cache.get(c)
        if ct is not None:
            self.cache.move_to_end(c); return ct
        ct = self.sess.seal(self._plain(c), chunk_aad(self.link_id, self.tid, c, self.lay, self.from_init),
                            chunk_nonce(self.tid, c, self.from_init))
        self.cache[c] = ct
        while len(self.cache) > CACHE_CHUNKS: self.cache.popitem(last=False)
        return ct

    def seg(self, i: int) -> bytes:
        a, b = self.lay.seg_span(i)
        out, c = [], self.lay.chunk_at(a)
        while a < b:
            ca, cb = self.lay.chunk_span(c)
            e = min(b, cb)
            out.append(self.sealed(c)[a - ca:e - ca]); a = e; c += 1
        return b"".join(out)

    def remaining(self) -> int:
        return len(self.retx) + (self.n - self.next_new)

    def can_send(self) -> bool:
        return not self.done and bool(self.retx or self.next_new < min(self.n, self.base + SPAN))

    def take(self, k: int) -> list:
        out = sorted(self.retx)[:k]
        self.retx.difference_update(out)
        lim = min(self.n, self.base + SPAN)
        while len(out) < k and self.next_new < lim:
            out.append(self.next_new); self.next_new += 1
        return sorted(out)

    def on_ack(self, upto: int, runs, have: int, hi: int, batch_limit):
        """Quittung: upto = alle Segmente davor sind da; runs = weitere vorhandene; hi = bis hierher ist der Bericht
           vollständig. batch_limit: fehlende Segmente aus Sendungen bis zu dieser Nummer gelten als verloren – None
           (Halbduplex) = alles, was unterwegs war."""
        upto = min(upto, self.n)
        self.base = max(self.base, upto); self.have = max(have, upto)
        if upto > self.next_new: self.next_new = upto            # Empfänger ist schon weiter (z. B. Wiederholung)
        starts = [s for s, _c in runs]
        for i, b in list(self.inflight.items()):
            if i < upto or _in_runs(i, runs, starts):
                del self.inflight[i]
            elif batch_limit is None or (b <= batch_limit and i < hi):
                del self.inflight[i]; self.retx.add(i)
        if self.retx:
            self.retx = {i for i in self.retx if not (i < upto or _in_runs(i, runs, starts))}

    def lost(self, batch_limit=None):
        """Segmente unterwegs (bis Sendung batch_limit, None = alle) als verloren werten."""
        for i, b in list(self.inflight.items()):
            if batch_limit is None or b <= batch_limit:
                del self.inflight[i]; self.retx.add(i)


class InTransfer:
    """Eingehende Nachricht/Datei: Segmente -> Blöcke -> entschlüsseln -> Speicher bzw. Teil-Datei im Empfangsordner.
       Gemerkt werden nur der lückenlose Anfang (upto) und die Segmente dahinter (höchstens SPAN)."""

    def __init__(self, eng, tid: int, total: int, meta_len: int, flags: int):
        self.lay = Layout(total, meta_len)
        self.tid, self.flags = tid, flags
        self.n = self.lay.nseg
        self.upto = 0; self.got = set(); self.count = 0
        self.cbuf = {}; self.cdone = bytearray(self.lay.nchunks); self.ndone = 0
        self.meta = None; self.state = ST_RUN; self.grund = ""
        self.mem = self.fh = self.part = None
        self.recv_dir, self.resumed = getattr(eng, "recv_dir", None), 0
        self.disk = bool(flags & F_FILE) and eng.recv_dir is not None and not flags & F_COMP
        if self.disk:
            try:
                os.makedirs(eng.recv_dir, exist_ok=True)
                free = shutil.disk_usage(eng.recv_dir).free
                if free < self.lay.content + (64 << 20):
                    self.fail(f"zu wenig Speicherplatz im Empfangsordner ({free >> 20} MiB frei, nötig "
                              f"{(self.lay.content >> 20) + 64} MiB)"); return
                self.part = os.path.join(eng.recv_dir, f"Tropfen-Empfang-{eng.link_id.hex()}-{tid}.part")
                self.fh = _create_private(self.part)
            except OSError as e:
                self.fail(f"Empfangsordner nicht beschreibbar ({e})")
        else:
            limit = resources.MAX_LINK_MEM if flags & F_FILE else resources.MAX_LINK_TEXT
            if self.lay.content > limit:
                self.fail("zu groß ohne Empfangsordner" if flags & F_FILE else "zu groß für eine Nachricht"); return
            if self.lay.content + sum(len(t.mem) for t in getattr(eng, "inc", {}).values() if t.mem) > resources.MAX_LINK_MEM:
                self.fail("gerade kommt zu viel auf einmal an"); return            # die Grenze gilt für alle zusammen
            self.mem = bytearray(self.lay.content)

    def fail(self, grund: str):
        self.state, self.grund = ST_REJ, grund
        self.cleanup()

    def cleanup(self, keep: bool = False):
        """Teil-Datei schließen und löschen (abgebrochen/abgelehnt). keep=True (Verbindung weg): Fertiges zum
           Fortsetzen aufheben (Punkt 49) – beim nächsten Senden derselben Datei geht es dort weiter."""
        self.cbuf = {}
        if keep and self._park(): return
        if self.fh is not None:
            try: self.fh.close()
            except OSError: pass
            self.fh = None
        if self.part is not None:
            try: os.remove(self.part)
            except OSError: pass
            self.part = None

    def _done_prefix(self) -> int:
        k = 1
        while k < self.lay.nchunks and self.cdone[k]: k += 1
        return k

    def _park(self) -> bool:
        m = self.meta or {}
        if self.fh is None or self.part is None or self.state != ST_RUN or not fid_ok(m.get("fid")): return False
        k = self._done_prefix()
        if k <= 1: return False
        try:
            import time as _zeit
            self.fh.flush(); os.fsync(self.fh.fileno()); self.fh.close(); self.fh = None
            d, part, rec = _resume_paths(self.recv_dir, m["fid"])
            os.makedirs(d, exist_ok=True)
            resources.geduldig(os.replace, self.part, part); self.part = None
            with open(rec, "w", encoding="utf-8") as f:
                json.dump({"fid": m["fid"], "total": self.lay.total, "meta_len": self.lay.meta_len, "k": k,
                           "name": str(m.get("name", ""))[:200], "groesse": self.lay.content,
                           "fertig_bytes": min(self.lay.content, (k - 1) * self.lay.ch), "zeit": _zeit.time()}, f)
            return True
        except OSError:
            return False

    def _try_resume(self):
        """Nach den Metadaten: gibt es eine angefangene Teil-Datei mit derselben Kennung? Dann dort weitermachen."""
        m = self.meta or {}
        fid = m.get("fid")
        if self.fh is None or not fid_ok(fid): return
        d, part, rec = _resume_paths(self.recv_dir, fid)
        try:
            if os.path.islink(part) or os.path.islink(rec): return
            with open(rec, encoding="utf-8") as f: r = json.load(f)
            if (r.get("total"), r.get("meta_len")) != (self.lay.total, self.lay.meta_len): return
            k = int(r.get("k", 1))
            if not 1 < k <= self.lay.nchunks or os.path.getsize(part) < (k - 1) * self.lay.ch: return
            fh = open(part, "r+b")
        except (OSError, ValueError):
            return
        try: self.fh.close(); os.remove(self.part)
        except OSError: pass
        self.fh, self.part = fh, part
        try: os.remove(rec)
        except OSError: pass
        for ch in range(1, k):
            if not self.cdone[ch]: self.cdone[ch] = 1; self.ndone += 1
            self.cbuf.pop(ch, None)
        s0 = self.lay.chunk_span(k)[0] // SEG if k < self.lay.nchunks else self.lay.nseg
        if s0 > self.upto:
            self.count += s0 - self.upto - sum(1 for i in self.got if i < s0)
            self.got = {i for i in self.got if i >= s0}; self.upto = s0
            while self.upto in self.got:
                self.got.discard(self.upto); self.upto += 1
        self.resumed = (k - 1) * self.lay.ch

    @property
    def complete(self) -> bool:
        return self.state == ST_RUN and self.ndone == self.lay.nchunks

    def report(self):
        """(lückenloser Anfang, weitere Läufe, bis wohin vollständig)."""
        runs = to_runs(self.got)
        if len(runs) > MAX_ACK_RUNS:
            runs = runs[:MAX_ACK_RUNS]
            return self.upto, [list(r) for r in runs], runs[-1][0] + runs[-1][1]
        return self.upto, [list(r) for r in runs], self.n

    def add(self, runs, payload: bytes, sess, link_id: bytes, peer_init: bool):
        pos, touched = 0, set()
        lay = self.lay
        for s, c in runs:
            for i in range(s, s + c):
                a, b = lay.seg_span(i)
                part = payload[pos:pos + b - a]; pos += b - a
                if self.state != ST_RUN or i < self.upto or i in self.got or i >= self.upto + SPAN: continue
                self.got.add(i); self.count += 1
                for ch in range(lay.chunk_at(a), lay.chunk_at(b - 1) + 1):
                    if self.cdone[ch]: continue
                    ca, cb = lay.chunk_span(ch)
                    buf = self.cbuf.get(ch)
                    if buf is None: buf = self.cbuf[ch] = bytearray(cb - ca)
                    oa, ob = max(a, ca), min(b, cb)
                    buf[oa - ca:ob - ca] = part[oa - a:ob - a]
                    touched.add(ch)
        while self.upto in self.got:
            self.got.discard(self.upto); self.upto += 1
        for ch in sorted(touched):
            if self.state == ST_RUN and not self.cdone[ch] and self._chunk_ready(ch):
                self._finish_chunk(ch, sess, link_id, peer_init)

    def _chunk_ready(self, ch: int) -> bool:
        ca, cb = self.lay.chunk_span(ch)
        return all(j < self.upto or j in self.got for j in range(ca // SEG, (cb - 1) // SEG + 1))

    def _finish_chunk(self, ch: int, sess, link_id: bytes, peer_init: bool):
        ct = bytes(self.cbuf.pop(ch))
        try:
            plain = sess.open(ct, chunk_aad(link_id, self.tid, ch, self.lay, peer_init), chunk_nonce(self.tid, ch, peer_init))
        except CryptoError:
            self.fail("Block ließ sich nicht entschlüsseln (beschädigt oder manipuliert)"); return
        try:
            if ch == 0:
                self.meta = self._check_meta(plain)
                self._try_resume()
            else:
                off = (ch - 1) * self.lay.ch
                if self.fh is not None:
                    self.fh.seek(off); self.fh.write(plain)
                else:
                    self.mem[off:off + len(plain)] = plain
        except ValueError as e:
            self.fail(str(e)); return
        except OSError as e:
            self.fail(f"Schreiben fehlgeschlagen ({e})"); return
        self.cdone[ch] = 1; self.ndone += 1

    def _check_meta(self, plain: bytes) -> dict:
        try:
            m = json.loads(plain.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
            raise ValueError("Metadaten unlesbar") from None
        ok = (isinstance(m, dict) and m.get("art") in ("text", "datei") and isinstance(m.get("name", ""), str)
              and isinstance(m.get("typ", ""), str) and isinstance(m.get("zlib", False), bool))
        try:
            size = _int(m.get("groesse"), 0, resources.MAX_LINK_BYTES) if ok else -1
        except ValueError:
            ok = False
        if not ok: raise ValueError("Metadaten unvollständig")
        if (m["art"] == "datei") != bool(self.flags & F_FILE) or m.get("zlib", False) != bool(self.flags & F_COMP):
            raise ValueError("Metadaten passen nicht zum Datenstrom")
        if not m.get("zlib") and size != self.lay.content: raise ValueError("Größe passt nicht")
        if m.get("zlib") and size > resources.MAX_LINK_MEM: raise ValueError("entpackt zu groß")
        if m["art"] == "text" and size > resources.MAX_LINK_TEXT: raise ValueError("Nachricht zu groß")
        return m


# ---------- Verbindung ----------
class LinkEngine(LiveEngine):
    """Live-Funk + Direktverbindung über ein Audio-Gerät (oder eine Simulation): feed() Audio rein, step() ->
       Ereignisse, self.tx -> Sendeaufträge. Ereignisse zusätzlich zu Live-Funk: ("link", {zustand, text}),
       ("link_sas", {code, pq, kem, bund}), ("link_text", {text, tid}), ("link_datei", {name, path|data, typ,
       groesse, tid}), ("link_fortschritt", {…}), ("link_tempo", {…}), ("link_gesendet", {…}), ("link_rahmen", {…}).
       kex: Schlüsseltausch erlauben, wenn die Gegenstelle einen anderen Schlüsselbund hat; duplex: Vollduplex
       wünschen; stufen: "walkie" | "fm" | "am" (10 Stufen) | "frei"; recv_dir: Ordner für empfangene Dateien (None =
       im Speicher, Ereignis mit data)."""

    def __init__(self, fs: int, keys, decoder: str = "layered", lead_s: float = 0.5, level_db: float = 0.0,
                 guard_s: float = 1.0, batch_s: float = 16.0, max_tx_s: float = 0.0, frame_s: float = 4.5,
                 accept: bool = True, kex: bool = False, duplex: bool = False, stufen: str = "frei", recv_dir=None,
                 tx_fix="auto", rx_fix="auto", tx_cr="auto", rx_cr="auto"):
        super().__init__(fs, decoder, lead_s, level_db, guard_s)
        self.keys, self.accept = keys, accept
        self.batch_s, self.max_tx_s, self.frame_s = batch_s, max_tx_s, frame_s
        self.recv_dir = recv_dir
        self.tx_fix = self.rx_fix = None   # (3.8) Tempo von Hand: womit ICH sende / womit die GEGENSTELLE senden soll
        self.tx_cr = self.rx_cr = None     # (3.8.5) Coderate von Hand (je Richtung), None = automatisch
        self.state = "frei"; self.duplex = False
        self.set_options(kex=kex, duplex=duplex, stufen=stufen, tx_fix=tx_fix, rx_fix=rx_fix, tx_cr=tx_cr, rx_cr=rx_cr)
        self.state = "frei"               # frei · ruft · antwortet · verbindet · verbunden · getrennt
        self.seq = 0; self.next_tid = 1
        self.connect_tries = 0; self.t_connect = None
        self.tx_end = 0.0                 # Ende meiner letzten Sendung (geschätzt, Uhr = Aufnahmezeit)
        self.jitter = random.uniform(0.0, 0.4)
        self.later = []                   # [(frühestens, Signal, Beschreibung)] – erst senden, wenn die Gegenseite fertig ist
        self.warned_old = False
        self.force_kex = False            # (3.9.7, E2) „psk“ passte nicht: nächster Ruf gleich mit Schlüsseltausch
        self.resend = []                                             # (49) nach Trennung automatisch weitersenden
        self._reset_link()

    def _reset_link(self):
        self.link_id = self.sess = self.sess_pre = self.nonce_a = self.nonce_b = None
        self.initiator = False; self.modus = None; self.mode_kex = False; self.kem_used = False; self.kem_level = 768
        self.duplex = False; self.sess_stufen = self.stufen
        self.x_priv = self.xpub_self = self.xpub_peer = self.dh = None
        self.cp_priv = self.cp_self = None                         # CPace (A: ya, ya·G)
        self.kem_sk = None; self.ek_self = b""; self.ek_peer = b""; self.confirm_ct = b""
        self.na = self.nb = self.commit = self.sas = self.bund = None
        self.connect_signed = self.th1 = None; self.peer_kennung = None
        self.confirm_body = None; self.confirm_pending = False; self.t_confirm = None; self.confirm_tries = 0
        self.tx_mode = dict(ROBUST)       # womit ICH sende (empfohlen von der Gegenstelle)
        self.peer_mode = None             # womit die Gegenstelle zuletzt gesendet hat
        self.out, self.inc, self.done_in = [], {}, collections.OrderedDict()
        self.aborted = collections.deque(maxlen=8)
        self.owe_ack = False; self.expect_end = 0.0; self.last_rx = 0.0
        self.waiting = False; self.t_wait = None; self.retries = 0
        self.batch_out = 0; self.acked_batch = 0; self.batch_ends = {}; self.peer_batch = 0
        self.peer_batch_ends = {}         # Sendung der Gegenstelle -> Ende (aus „Rest der Sendung“)
        self.meas, self.hist = {}, {}     # Proben der Gegenstelle: tidx -> (Zeit, Messung); SNR-Verlauf
        self.peer_slopes = None
        self.margin = MARGIN_MIN; self.rx_ok = self.rx_fail = 0
        self.handshake = None             # wartet auf die Probe der Gegenstelle: dict(art, deadline, tids, t_end)
        self.last_snr = None
        self.test_req = False             # (3.8) Qualitätstest: ich schicke Proben aller Bänder und bitte um dasselbe
        self.peer_test = False            # … die Gegenstelle hat darum gebeten (wird nie abgelehnt)
        self.ctrl_robust = 0              # Stufe für Steuerrahmen (0 … 2), steigt, wenn meine Quittungen verloren gehen
        self.ok_turns = 0; self.last_data_batch = 0
        self.test_sent = False            # meine Testproben sind raus – die nächste Empfehlung ist das Testergebnis
        self._dx_said = False

    # ----- Hilfen -----
    def set_options(self, kex=None, duplex=None, stufen=None, tx_fix=None, rx_fix=None, tx_cr=None, rx_cr=None):
        """kex/duplex/stufen: Wünsche für die NÄCHSTE Verbindung (eine laufende bleibt, wie sie ist).
           tx_fix/rx_fix ("auto" oder (Band, Bit/Symbol, Rate-Index)): Tempo von Hand – gilt SOFORT, je Richtung."""
        if kex is not None: self.kex = bool(kex) and HAS_X25519
        if duplex is not None:
            new = bool(duplex)
            changed = new != getattr(self, "want_duplex", None)
            self.want_duplex = new
            if changed and self.state == "verbunden":     # (3.8.5) gilt sofort: Wunsch mit der Quittung melden
                if not new and self.duplex: self._set_duplex(False, "Vollduplex aus – ab jetzt wieder abwechselnd.")
                self.owe_ack = True
        if stufen is not None: self.stufen = stufen if stufen in FUNK_LEITERN else "frei"
        if tx_cr is not None: self.tx_cr = parse_cr(tx_cr)
        if rx_cr is not None:
            new = parse_cr(rx_cr)
            if new != self.rx_cr:
                self.rx_cr = new
                if self.state == "verbunden": self.owe_ack = True
        if tx_fix is not None:
            self.tx_fix = parse_fix(tx_fix)
            if self.tx_fix is not None and getattr(self, "tx_mode", None) is not None:
                old = dict(self.tx_mode)
                p, b, ri = self.tx_fix
                self.tx_mode = dict(self.tx_mode, pid=p, b=b, ri=ri)
                if (old["pid"], old["b"], old["ri"]) != self.tx_fix and self.state == "verbunden":
                    self.events.append(("link_tempo", {"senden": dict(self.tx_mode), "kbps": mode_kbps(self.tx_mode),
                                                       "vorher": old, "stufe": stufe_nr(self.tx_mode, self.sess_stufen),
                                                       "hand": True}))
        if rx_fix is not None:
            new = parse_fix(rx_fix)
            if new != self.rx_fix:
                self.rx_fix = new
                if self.state == "verbunden": self.owe_ack = True      # der Gegenstelle gleich sagen (mit der Quittung)

    def _set_duplex(self, on: bool, text: str):
        self.duplex = on
        self.waiting = False; self.retries = 0
        self.acked_batch = self.batch_out                 # offene Sendungen gelten als quittiert – Fehlendes kommt wieder
        for tr in self.out: tr.lost()
        self._say("verbunden", text)

    def request_test(self) -> bool:
        """(3.8) Qualitätstest: mit der nächsten Sendung Proben aller Bänder senden und die Gegenstelle bitten, ebenso zu
           antworten – danach empfehlen beide Seiten frisch gemessen, je Richtung. Läuft auch mitten in einer Datei."""
        if self.state != "verbunden": return False
        self.test_req = True
        self._say("verbunden", "Qualitätstest angefordert – meine Proben gehen mit der nächsten Sendung hinaus, die "
                               "Gegenstelle antwortet mit ihren.")
        return True

    def _ctrl_mode(self) -> dict:
        return CTRL_MODES[max(0, min(len(CTRL_MODES) - 1, self.ctrl_robust))]

    def _test_probes(self) -> list:
        return [PROFILE_PROBE[p] for p in funk_profile(self.sess_stufen)]

    def set_keys(self, keys):
        """Neuer Schlüsselbund (z. B. nach einem Schlüsseltausch) – gilt ab der nächsten Verbindung."""
        self.keys = keys

    def _seq(self) -> int:
        self.seq += 1
        return self.seq

    def _flags(self) -> int:
        return FL_INIT if self.initiator else 0

    def _say(self, zustand: str, text: str):
        # (38) deutsch für die Programm-Logik (die Oberfläche erkennt z. B. „Abgelehnt“), .anzeige in der gewählten Sprache
        self.events.append(("link", {"zustand": zustand, "text": Text(text, _t(text))}))

    def _set_state(self, st: str, text: str):
        self.state = st
        self._say(st, text)
        if st == "verbunden" and getattr(self, "resend", None):            # (49) Abgebrochenes automatisch weitersenden
            todo, self.resend = self.resend, []
            for name, typ, path, data, comp in todo:
                try:
                    if path is not None and not os.path.exists(path): continue
                    if comp and data is not None:
                        data = zlib.decompress(data)
                    self._queue("datei", name, typ, data=data, path=path, compress=comp)
                    self._say(st, f"Setze „{name}“ fort …")
                except (ValueError, OSError, zlib.error):
                    pass

    def send(self, signal, what: str):
        t = self.now()
        self.tx_end = max(t, self.tx_end) + len(signal) / self.fs + 0.3
        super().send(signal, what)

    @property
    def connected(self) -> bool:
        return self.state == "verbunden"

    @property
    def duplex_active(self) -> bool:
        return self.state == "verbunden" and self.duplex

    def _allowed(self):
        return funk_erlaubt(self.sess_stufen)

    def status(self) -> dict:
        return {"zustand": self.state, "senden": dict(self.tx_mode), "kbps": mode_kbps(self.tx_mode),
                "empfangen": dict(self.peer_mode) if self.peer_mode else None, "reserve": self.margin,
                "gegenstelle": fingerprint_text(self.peer_kennung) if self.peer_kennung else "", "snr_db": self.last_snr,
                "modus": self.modus, "duplex": self.duplex, "stufen": self.sess_stufen, "sas": self.sas,
                "pq": self.kem_used, "stufe": stufe_nr(self.tx_mode, self.sess_stufen),
                "hand_senden": self.tx_fix is not None, "hand_empfangen": self.rx_fix is not None,
                "test": self.test_req, "steuer": self.ctrl_robust,
                "laufend": [{"tid": t.tid, "name": t.name, "art": t.art} for t in self.out]}

    # ----- Befehle (aus der Oberfläche) -----
    def connect(self):
        if self.state in ("verbunden", "verbindet", "antwortet"): return
        self.later = [x for x in self.later if "trennen" not in x[2]]       # alte Trenn-Wiederholung verwerfen
        self._cleanup_transfers()
        self._reset_link()
        self.link_id = os.urandom(4); self.nonce_a = os.urandom(16); self.initiator = True
        self.x_priv, self.xpub_self = x25519_new()
        self.cp_priv, self.cp_self = cpace_new(self.keys.cpace_generator(self.link_id + self.nonce_a))
        self.connect_tries += 1
        tids = probe_tids(self.stufen)
        meta = {"v": VERSION, "p": LINK_VERSION, "probe": tids, "kex": self.kex, "kem": HAS_KEM, "kem1024": HAS_KEM,
                "duplex": self.want_duplex, "stufen": self.stufen, "pub": bool(self.keys.public), "schichten": SCHICHTEN,
                "pake": PAKE}
        if self.force_kex and self.kex: meta["modus"] = "kex"
        body = self.nonce_a + self.cp_self + self.xpub_self + _js(meta)
        probe = ofdm_test_tx(self.fs, 0.0, tids=tids, level_db=self.level_db)
        pkt = pack(K_CONNECT, FL_INIT, self.link_id, self._seq(), body, len(probe) / self.fs, None)
        self.connect_signed = pkt[:-TAG_LEN]
        sig = np.concatenate([self._frames([pkt], ROBUST, self.lead_s), probe])
        self.send(sig, "Verbindungsruf + Probe")
        self._set_state("ruft", f"Rufe die Gegenstelle (Versuch {self.connect_tries}) …")
        self.t_connect = self.now() + len(sig) / self.fs + 18.0 + random.uniform(0, 2)

    def disconnect(self) -> bool:
        """Verbindung beenden; True = eine Trenn-Sendung („Trennen“) ist zum Senden eingereiht."""
        bye = self.sess is not None and self.state in ("verbunden", "verbindet", "antwortet")
        if bye:
            pkt = pack(K_BYE, self._flags(), self.link_id, self._seq(), b"", 0.0, self.sess.tag)
            sig = self._frames([pkt], self._ctrl_mode(), self.lead_s)
            # (3.8) nicht in eine laufende Sendung der Gegenstelle hinein (Halbduplex: sie hört dann nichts) – warten,
            # bis der Kanal frei ist; _tick sendet die eingereihte Trenn-Sendung auch nach dem Trennen noch
            t, t0 = self.now(), max(self.expect_end, self.last_rx) + self.guard_s
            if self.duplex_active or (not self.channel_busy() and t >= t0):
                self.send(sig, "Verbindung trennen")
                t0 = t
            else:
                self.later.append((max(t, t0), sig, "Verbindung trennen"))
            # zweimal: fängt die Gegenstelle im Halbduplex gerade selbst an zu senden, hört sie die erste nicht
            self.later.append((max(t, t0) + 3.0 + random.uniform(0.0, 1.5), sig, "Verbindung trennen (Wiederholung)"))
        self._drop("Verbindung getrennt.")
        return bye

    def _cleanup_transfers(self, keep: bool = True):
        """Verbindung weg: ausgehende Dateien zum erneuten Senden merken, eingehende Teile zum Fortsetzen aufheben."""
        for tr in self.out:
            if not tr.done and tr.art == "datei" and (tr.path is not None or tr.data is not None) and keep:
                self.resend.append((tr.name, tr.typ, tr.path, tr.data if tr.path is None else None, tr.comp))
            tr.close()
        del self.resend[:-16]
        for tr in self.inc.values(): tr.cleanup(keep=keep)

    def _drop(self, text: str):
        lost = [t for t in self.out if not t.done]
        lost_in = [t for t in self.inc.values() if t.state == ST_RUN]
        self._cleanup_transfers()
        self.out = []; self.inc = {}; self.owe_ack = self.waiting = False; self.handshake = None
        if lost: text += " " + (N_("Eine Sendung ist noch nicht angekommen – nach dem Wiederverbinden geht sie von selbst weiter.") if len(lost) == 1 else
                                N_(f"{len(lost)} Sendungen sind noch nicht angekommen – nach dem Wiederverbinden gehen sie von selbst weiter."))
        if lost_in: text += " " + (N_("Eine Datei der Gegenstelle ist noch unvollständig – beim nächsten Mal geht es dort weiter.") if len(lost_in) == 1 else
                                   N_(f"{len(lost_in)} Dateien der Gegenstelle sind noch unvollständig – beim nächsten Mal geht es dort weiter."))
        self._set_state("getrennt", text)
        self.sess = self.sess_pre = None; self.link_id = None; self.connect_tries = 0; self.confirm_pending = False
        self.force_kex = False

    def send_text(self, text: str) -> int:
        return self._queue("text", "", "", data=text.encode("utf-8"), compress=True)

    def send_file(self, name: str, data: bytes = None, typ: str = "", compress: bool = False, path: str = None) -> int:
        """Datei aus dem Speicher (data) oder – auch sehr groß – stückweise von der Platte (path)."""
        if (data is None) == (path is None): raise ValueError("send_file: entweder data oder path angeben.")
        return self._queue("datei", name, typ, data=data, path=path, compress=compress)

    def cancel(self, tid: int) -> bool:
        """Eigene Übertragung abbrechen; die Gegenstelle erfährt es mit der nächsten Quittung."""
        tr = next((t for t in self.out if t.tid == tid), None)
        if tr is None: return False
        tr.close(); self.out.remove(tr); self.aborted.append(tid); self.owe_ack = True
        self.events.append(("link_abgebrochen", {"tid": tid, "name": tr.name, "art": tr.art, "von": "ich"}))
        return True

    def _queue(self, art: str, name: str, typ: str, data=None, path=None, compress=False) -> int:
        if self.state != "verbunden" or self.sess is None: raise ValueError("Nicht verbunden – erst „Verbinden“.")
        size = len(data) if data is not None else os.path.getsize(path)
        if art == "text" and size > resources.MAX_LINK_TEXT:
            raise ValueError(f"Nachricht zu groß (Grenze {resources.MAX_LINK_TEXT >> 20} MiB) – als Datei senden.")
        if size > resources.MAX_LINK_BYTES:
            raise ValueError(f"Zu groß für die Direktverbindung (Grenze {resources.MAX_LINK_BYTES >> 30} GiB).")
        comp = False
        if compress and size <= resources.MAX_LINK_MEM // 4:
            raw = data if data is not None else open(path, "rb").read()
            packed = zlib.compress(raw, 6)
            if len(packed) < len(raw) - 16:
                data, path, comp = packed, None, True
        nm = os.path.basename(str(name).replace("\\", "/"))[:200]
        mo = {"art": art, "name": nm, "groesse": size, "typ": str(typ)[:120], "zlib": comp}
        if art == "datei" and not comp and size <= FID_MAX:                  # (49) zum Fortsetzen beim Empfänger
            try: mo["fid"] = file_fid(nm, size, path=path, data=data)
            except OSError: pass
        meta = json.dumps(mo, ensure_ascii=False).encode("utf-8")
        if len(meta) > MAX_META: raise ValueError("Dateiname zu lang.")
        tid = self.next_tid; self.next_tid += 1
        self.out.append(OutTransfer(tid, art, nm, typ, size, meta, self.sess, self.link_id, self.initiator, data=data,
                                    path=path, comp=comp))
        return tid

    # ----- Signale -----
    def _frames(self, pkts, mode: dict, lead_s: float):
        return ofdm_tx_frames([(p, PTYPE_LINK) for p in pkts], mode["pid"], mode["b"], mode["ri"], self.fs, lead_s,
                              self._level(mode), spitze=mode.get("spitze", "leistung"))

    def _level(self, mode: dict) -> float:
        return max(-40.0, min(0.0, self.level_db + mode.get("level_db", 0.0)))

    def _cap(self, m: dict) -> int:
        """Nutzbytes eines Datenrahmens von etwa frame_s Sekunden in Modus m (ganze Codewörter)."""
        n, d = OFDM_RATES[m["ri"]]; k = LDPC_N * n // d
        per_cw = ofdm_frame_seconds(m["pid"], m["b"], m["ri"], k * 3 // 8) - ofdm_frame_seconds(m["pid"], m["b"], m["ri"], k * 2 // 8)
        ncw = max(1, int(round(max(self.frame_s - 0.25, 0.5) / max(per_cw, 1e-3))))
        return ncw * k // 8 - 4 - HEAD - TAG_LEN - DATA_HEAD - 6 * RUNS_PER_FRAME

    def _budget(self, fixed_s: float) -> float:
        b = self.batch_s * (0.75 if self.duplex else 1.0)
        if self.max_tx_s: b = min(b, self.max_tx_s - self.lead_s - fixed_s - 0.5)
        return max(1.0, b)

    # ----- Empfang -----
    def _in_link(self) -> bool:
        return self.link_id is not None and self.state in ("verbunden", "antwortet", "verbindet")

    def _handle(self, it):
        hdr = it.get("hdr") or {}
        if "error" in it and hdr.get("ptype") == PTYPE_LINK:
            if self._in_link():
                self.rx_fail += 1; self._peer_activity(it["t_end"], 0.0, data=True)
                self.events.append(("link_rahmen", {"ok": False, "fehler": it["error"]}))
            return
        if "test" in it and self._in_link():
            for tidx, m in it["test"]["frames"].items():
                if 0 <= tidx < len(TEST_PLAN):
                    self.meas[tidx] = (self.now(), m)
                    self.hist.setdefault(tidx, []).append(min(m["snr_db"], 35.0)); self.hist[tidx] = self.hist[tidx][-3:]
            self._peer_activity(it["t_end"], 0.0, data=True)
            return
        if "error" not in it and "test" not in it and it.get("ptype") == PTYPE_LINK:
            self._on_link(it); return
        super()._handle(it)

    def _peer_activity(self, t_end: float, rest_s: float, data: bool):
        self.last_rx = max(self.last_rx, t_end)
        self.expect_end = max(self.expect_end, t_end + rest_s)
        if data and self.state == "verbunden": self.owe_ack = True

    def _on_link(self, it):
        p = it["payload"]
        if p[:3] == LINK_MAGIC + b"\x01":
            if not self.warned_old:
                self.warned_old = True
                self.events.append(("fehler", {"error": "Rahmen einer Direktverbindung von Tropfen 3.5 empfangen – beide "
                                                        "Seiten brauchen Tropfen 3.6."}))
            return
        try:
            pk = unpack(p)
        except ValueError:
            return
        k = pk["kind"]
        if k == K_CONNECT: self._on_connect(pk, it); return
        if self.link_id is None or pk["link_id"] != self.link_id: return          # andere Verbindung
        if pk["init"] == self.initiator: return                                    # eigener Rahmen (Echo)
        if it.get("snr_db") is not None:
            try: self.last_snr = float(it["snr_db"])
            except (TypeError, ValueError): pass
        if k == K_REJECT:
            if self.state == "ruft" or (self.state == "antwortet" and not self.initiator): self._on_reject(pk)
            return
        if k == K_ACCEPT: self._on_accept(pk, it); return
        if k == K_CONFIRM and self.sess is None and self.sess_pre is not None:
            if not self._final_from_confirm(pk): return
        if self.sess is None:
            return                                                                 # (noch) keine Sitzung
        if not self.sess.check(pk["signed"], pk["tag"]):
            self.events.append(("fehler", {"error": "Direktverbindung: Rahmen mit falscher Prüfsumme ignoriert."}))
            return
        if self.initiator and self.confirm_pending and k in (K_DATA, K_ACK):
            self.confirm_pending = False                                           # B hat die Bestätigung
        if k == K_CONFIRM:
            self._peer_activity(it["t_end"], pk["rest_s"], data=False)
            self._on_confirm(pk)
        elif k == K_DATA:
            self.peer_mode = {"pid": it["pid"], "b": it["b"], "ri": it["ri"], "spitze": "leistung", "level_db": 0.0}
            if self.state == "antwortet":                   # Bestätigung verloren, Daten beweisen die Sitzung
                if self.mode_kex: return                    # (beim Tausch fehlt ohne Bestätigung N_A – sie kommt wieder)
                self._set_state("verbunden", self._connected_text())
            self._on_data(pk, it)
        elif k == K_ACK:
            self._peer_activity(it["t_end"], pk["rest_s"], data=False)
            self._on_ack(_safe_js(pk["body"]))
        elif k == K_BYE:
            if self.state in ("verbunden", "verbindet", "antwortet"):            # (Wiederholung danach: schon getrennt)
                self._drop("Die Gegenstelle hat die Verbindung getrennt.")

    def _connected_text(self) -> str:
        """Ganze Sätze je Fall (übersetzbar als Ganzes – zusammengesetzte Teile fände die Sprachdatei nicht)."""
        if self.mode_kex:
            if self.kem_used:
                return (f"Verbunden – Schlüssel getauscht (X25519 + ML-KEM-{self.kem_level}). Vergleichscode folgt – "
                        "vorlesen und vergleichen!")
            return "Verbunden – Schlüssel getauscht (X25519, ohne Post-Quanten-Schutz). Vergleichscode folgt – vorlesen und vergleichen!"
        if self.keys.public:
            return (f"Verbunden – gleicher Schlüsselbund ({self.keys.fingerprint}) – Achtung, Standard-Schlüssel: jeder mit Tropfen "
                    f"kann sich verbinden. Ich sende mit {mode_text(self.tx_mode)}.")
        return f"Verbunden – gleicher Schlüsselbund ({self.keys.fingerprint}). Ich sende mit {mode_text(self.tx_mode)}."

    def _on_reject(self, pk):
        """Ablehnung der Gegenstelle. Aufbau seit 3.0: 8 Byte (früher die Kennung, seit 3.9.7 Nullen – E2) + JSON."""
        info = _safe_js(pk["body"][8:])
        grund = info.get("grund")
        if info.get("pake") != PAKE:                       # vor 3.9.7-E2: kann mit dieser Version nicht verbinden
            self._drop("Abgelehnt: die Gegenstelle hat eine ältere Tropfen-Version – dort bitte Tropfen aktualisieren."); return
        if grund == "veraltet":
            self._drop("Abgelehnt: die Gegenstelle braucht eine neuere Verschlüsselung (S1 → S2 → S3) – bitte Tropfen "
                       "aktualisieren."); return
        hint = {"kex-aus": " Dort ist „Schlüssel beim Verbinden tauschen“ aus.",          # (Sicht der ablehnenden Seite)
                "kex-gegenseite-aus": " Hier ist „Schlüssel beim Verbinden tauschen“ aus."}.get(grund, "")
        if not hint and not self.kex: hint = " Hier ist „Schlüssel beim Verbinden tauschen“ aus."
        self._drop(self._mismatch_text(hint))

    def _mismatch_text(self, hint: str) -> str:
        return (f"Abgelehnt: die Gegenstelle hat einen ANDEREN Schlüsselbund.{hint} Entweder beide denselben Schlüsselbund "
                f"laden (Fingerabdruck vergleichen – meiner: {self.keys.fingerprint}) oder auf beiden Seiten den "
                f"Schlüsseltausch erlauben.")

    def _reject_later(self, pk, it, grund: str, what: str):
        """Ablehnung senden, sobald die Gegenseite fertig ist (nach ihrer Probe). Unverschlüsselt wie jede Ablehnung –
           sie verrät nichts über den Schlüsselbund (keine Kennung, E2)."""
        body = bytes(8) + _js({"grund": grund, "pake": PAKE})
        fl = FL_INIT if self.initiator and pk["kind"] == K_ACCEPT else 0
        sig = self._frames([pack(K_REJECT, fl, pk["link_id"], self._seq(), body, 0.0, None)], ROBUST, self.lead_s)
        self.later.append((it["t_end"] + pk["rest_s"] + self.guard_s, sig, what))

    def _on_connect(self, pk, it):
        body = pk["body"]
        if not self.accept or len(body) < 56 or not pk["init"]: return
        if self.state == "ruft" and pk["link_id"] >= (self.link_id or b"\xff" * 4): return   # beide rufen: einer gewinnt
        if self.state in ("verbunden", "verbindet", "antwortet") and pk["link_id"] == self.link_id: return
        nonce_a, ya, xpub_a = body[:16], body[16:48], body[48:80]
        meta = _safe_js(body[80:]) if len(body) >= 80 else {}
        if meta.get("schichten") != SCHICHTEN or meta.get("pake") != PAKE:     # alte Version: ablehnen, beide sagen warum
            self._reject_later(pk, it, "veraltet", "Verbindung abgelehnt (alte Version)")
            self._say(self.state, "Verbindungsruf von einer alten Tropfen-Version abgelehnt – die Gegenstelle muss Tropfen "
                                  "aktualisieren (3.9.7: S1 → S2 → S3 und Schlüsselbund-Prüfung ohne Rate-Möglichkeit).")
            return
        peer_kex, peer_pub = meta.get("kex") is True, meta.get("pub") is True
        will_kex = meta.get("modus") == "kex"              # A: „psk“ passte nicht, jetzt Schlüsseltausch
        if self.kex and peer_kex and (will_kex or self.keys.public or peer_pub):
            modus = "kex"                                  # (öffentlicher Schlüsselbund: lieber frisch tauschen)
        elif not will_kex and bool(self.keys.public) == peer_pub:
            modus = "psk"                                  # vorläufig – ob er passt, prüft A an der Annahme (CPace)
        else:
            grund = "kex-aus" if peer_kex else ("kex-gegenseite-aus" if self.kex else "anderer")
            self._reject_later(pk, it, grund, "Verbindung abgelehnt (anderer Schlüsselbund)")
            if peer_kex and not self.kex:
                self._say(self.state, f"Verbindungsversuch mit einem ANDEREN Schlüsselbund abgelehnt (mein Fingerabdruck "
                                      f"{self.keys.fingerprint}). Hier ist „Schlüssel beim Verbinden tauschen“ aus.")
            else:
                self._say(self.state, f"Verbindungsversuch mit einem ANDEREN Schlüsselbund abgelehnt (mein Fingerabdruck "
                                      f"{self.keys.fingerprint}).")
            return
        try:
            if modus == "psk":                             # CPace: G aus MEINEM Schlüsselbund, sid aus dem Ruf
                x_priv, xpub_b = cpace_new(self.keys.cpace_generator(pk["link_id"] + nonce_a))
                dh = x25519_shared(x_priv, ya)
            else:
                x_priv, xpub_b = x25519_new()
                dh = x25519_shared(x_priv, xpub_a)
        except ValueError:
            return
        if self.state in ("verbunden", "verbindet", "antwortet"):
            self._cleanup_transfers()                      # neuer Ruf ersetzt die alte Verbindung (z. B. Neustart dort)
        self.later = [x for x in self.later if "trennen" not in x[2]]
        self._reset_link()
        self.link_id, self.initiator, self.modus = pk["link_id"], False, modus
        self.nonce_a, self.nonce_b = nonce_a, os.urandom(16)
        self.x_priv, self.xpub_self, self.xpub_peer, self.dh = x_priv, xpub_b, ya if modus == "psk" else xpub_a, dh
        self.connect_signed = pk["signed"]
        self.peer_kennung = self.keys.fp if modus == "psk" else None     # (nur bei passender Prüfung „verbunden“)
        st = meta.get("stufen")
        self.sess_stufen = st if st in FUNK_LEITERN else "frei"
        self.duplex = meta.get("duplex") is True and self.want_duplex
        if modus == "kex":
            self.mode_kex = True
            if meta.get("kem") is True and HAS_KEM:
                # (3.9.2) ML-KEM-1024 (NIST-Stufe 5), wenn die rufende Seite es kann – sonst ML-KEM-768 wie bisher
                self.kem_level = 1024 if meta.get("kem1024") is True else 768
                self.kem_sk, self.ek_self = kem_new(self.kem_level)
            self.nb = os.urandom(16)
            self.commit = commit_hash(self.nb, self.xpub_self, self.ek_self)
        tids = [t for t in meta.get("probe", []) if isinstance(t, int) and not isinstance(t, bool)
                and 0 <= t < len(TEST_PLAN)][:len(TEST_PLAN)]
        self.handshake = dict(art="annahme", tids=set(tids), t_end=it["t_end"],
                              deadline=it["t_end"] + probe_seconds(tids) + 3.0)
        self._set_state("antwortet", "Verbindungsruf erkannt – messe die Strecke, der Schlüsselbund wird dabei geprüft …"
                        if modus == "psk" else "Verbindungsruf erkannt – Schlüsseltausch, messe die Strecke …")

    def _send_accept(self, t: float):
        rep = self._report(initial=True)
        tids = probe_tids(self.sess_stufen)
        meta = {"bericht": rep, "probe": tids, "modus": self.modus, "duplex": self.duplex, "stufen": self.sess_stufen,
                "kem": bool(self.ek_self), "schichten": SCHICHTEN, "pake": PAKE}
        if self.mode_kex: meta["commit"] = self.commit.hex()
        body = self.nonce_b + self.xpub_self + _with_meta(meta) + self.ek_self       # (3.9.7, E2) ohne Kennung
        probe = ofdm_test_tx(self.fs, 0.0, tids=tids, level_db=self.level_db)
        signed = pack(K_ACCEPT, 0, self.link_id, self._seq(), body, len(probe) / self.fs, None)[:-TAG_LEN]
        self.th1 = transcript(self.connect_signed, signed)
        k1 = LinkSession(session_okm((self.keys.root if self.modus == "psk" else b"") + self.dh, self.th1), False)
        if self.mode_kex and self.ek_self: self.sess_pre = k1                    # endgültig erst mit der ML-KEM-Kapsel
        else: self.sess = k1
        sig = np.concatenate([self._frames([signed + k1.tag(signed)], ROBUST, self.lead_s), probe])
        self.send(sig, "Verbindung annehmen + Probe")
        self.t_wait = t + len(sig) / self.fs + 40.0
        self._say("antwortet", "Angenommen – warte auf die Bestätigung …")

    def _on_accept(self, pk, it):
        body = pk["body"]
        if self.state != "ruft" or len(body) < 50: return
        nonce_b, y_b = body[:16], body[16:48]
        try:
            meta, ek_b = _split_meta(body, 48)
        except ValueError:
            meta, ek_b = None, b""
        if meta is None or meta.get("pake") != PAKE:           # alte Annahme (mit Kennung, ohne CPace)?
            try:
                alt, _rest = _split_meta(body, 56)
            except ValueError:
                return
            if alt.get("modus") in ("psk", "kex"):
                self._drop("Die Gegenstelle hat eine alte Tropfen-Version – dort bitte aktualisieren. Tropfen 3.9.7 "
                           "verbindet nur mit S1 → S2 → S3 und prüft den Schlüsselbund ohne Rate-Möglichkeit.")
            return
        modus = meta.get("modus")
        if modus not in ("psk", "kex") or (modus == "kex" and not self.kex): return
        if modus == "psk" and self.force_kex and self.kex: return        # (veraltete Antwort auf den ersten Ruf)
        if meta.get("schichten") != SCHICHTEN:                 # (3.9.7) S1 → S2 → S3 ist Pflicht
            self._drop("Die Gegenstelle hat eine alte Tropfen-Version (ohne das echte S1) – dort bitte aktualisieren. "
                       "Tropfen verbindet nur mit S1 → S2 → S3."); return
        if ek_b and (kem_level(len(ek_b)) is None or not HAS_KEM): return
        try:
            dh = x25519_shared(self.cp_priv if modus == "psk" else self.x_priv, y_b)
        except ValueError:
            return
        th1 = transcript(self.connect_signed, pk["signed"])
        k1 = LinkSession(session_okm((self.keys.root if modus == "psk" else b"") + dh, th1), True)
        if not k1.check(pk["signed"], pk["tag"]):
            if modus == "psk": self._psk_mismatch(pk, it)  # CPace: anderes G -> anderes K -> falsche Prüfsumme
            return
        if ek_b: self.kem_level = kem_level(len(ek_b))
        sess, ct = k1, b""
        if modus == "kex":
            try:
                commit = bytes.fromhex(str(meta.get("commit", "")))
            except ValueError:
                return
            if len(commit) != COMMIT_LEN: return
            if ek_b:
                try:
                    ss, ct = kem_encaps(ek_b)
                except ValueError:
                    return
                sess = LinkSession(session_okm(k1.root + ss, transcript(th1, ct)), True)
            self.mode_kex, self.kem_used, self.commit, self.na = True, bool(ek_b), commit, os.urandom(16)
        self.sess, self.nonce_b, self.modus = sess, nonce_b, modus
        self.peer_kennung = self.keys.fp if modus == "psk" else None     # gleiche Wurzel bewiesen (CPace)
        self.xpub_peer, self.ek_peer, self.confirm_ct = y_b, ek_b, ct
        self.duplex = meta.get("duplex") is True and self.want_duplex
        self.sess_stufen = self.stufen
        self._adopt(meta.get("bericht"))
        tids = [t for t in meta.get("probe", []) if isinstance(t, int) and not isinstance(t, bool) and 0 <= t < len(TEST_PLAN)]
        self.meas, self.hist = {}, {}
        self.handshake = dict(art="bestaetigung", tids=set(tids), t_end=it["t_end"],
                              deadline=it["t_end"] + probe_seconds(tids) + 3.0)
        self._set_state("verbindet", "Gegenstelle hat angenommen – Schlüsseltausch, messe die Rückrichtung …" if modus == "kex"
                        else "Gegenstelle hat angenommen – messe die Rückrichtung …")

    def _psk_mismatch(self, pk, it):
        """Die Annahme passt nicht zu meinem Schlüsselbund: die Gegenstelle hat einen ANDEREN (oder die Antwort ist
           gefälscht – auch dann nie verbinden). Mit erlaubtem Tausch gleich noch einmal rufen (jetzt „kex“ mit
           Vergleichscode), sonst ablehnen – beide Seiten sagen warum."""
        if self.kex:
            self.force_kex = True; self.connect_tries = 0
            self.t_connect = it["t_end"] + pk["rest_s"] + self.guard_s          # erst nach ihrer Probe
            self._say("ruft", "Die Gegenstelle hat einen ANDEREN Schlüsselbund – rufe noch einmal, jetzt mit Schlüsseltausch …")
            return
        self._reject_later(pk, it, "kex-aus", "Verbindung abgelehnt (anderer Schlüsselbund)")
        self._drop(self._mismatch_text(" Hier ist „Schlüssel beim Verbinden tauschen“ aus."))

    def _final_from_confirm(self, pk) -> bool:
        """Antwortseite beim Tausch mit ML-KEM: erst die Kapsel in der Bestätigung ergibt die Sitzungsschlüssel."""
        try:
            _meta, ct = _split_meta(pk["body"], 0)
            ss = kem_decaps(self.kem_sk, ct, self.kem_level)
        except ValueError:
            return False
        sess = LinkSession(session_okm(self.sess_pre.root + ss, transcript(self.th1, ct)), False)
        if not sess.check(pk["signed"], pk["tag"]): return False
        self.sess, self.kem_used = sess, True
        return True

    def _on_confirm(self, pk):
        if self.state == "verbunden":
            self.owe_ack = True                              # doppelte Bestätigung: meine Quittung ging wohl verloren
            return
        if self.state != "antwortet": return
        try:
            meta, _rest = _split_meta(pk["body"], 0)
        except ValueError:
            return
        if self.mode_kex:
            try:
                na = bytes.fromhex(str(meta.get("na", "")))
            except ValueError:
                na = b""
            if len(na) != 16:
                self._drop("Schlüsseltausch: die Bestätigung ist unvollständig."); return
            self.na = na
        self._adopt(meta.get("bericht"))
        self._set_state("verbunden", self._connected_text())
        self.owe_ack = True                                  # Quittung bestätigt die Verbindung (und deckt N_B auf)
        if self.mode_kex: self._make_sas()

    def _make_sas(self):
        self.sas = sas_code(self.sess.root, self.na, self.nb)
        self.bund = exchanged_bundle(self.sess.root, self.na, self.nb)
        self.events.append(("link_sas", {"code": self.sas, "pq": self.kem_used, "kem": self.kem_level, "bund": self.bund}))

    def _on_data(self, pk, it):
        try:
            d = parse_data(pk["body"])
        except ValueError as e:
            self.events.append(("fehler", {"error": f"Direktverbindung: {e}"})); return
        self.rx_ok += 1
        self._peer_activity(it["t_end"], pk["rest_s"], data=True)
        b = d["batch"]
        if b > self.last_data_batch:                              # neue Sendung der Gegenstelle ohne Nachfrage:
            self.last_data_batch = b; self.ok_turns += 1          # meine Quittungen kommen also an
            if self.ok_turns >= 3 and self.ctrl_robust > 0: self.ctrl_robust -= 1; self.ok_turns = 0
        if b > self.peer_batch:                                   # Ende dieser Sendung merken (für die Quittung)
            self.peer_batch_ends[b] = max(self.peer_batch_ends.get(b, 0.0), it["t_end"] + pk["rest_s"])
            if len(self.peer_batch_ends) > 64: self.peer_batch_ends.pop(min(self.peer_batch_ends))
        if d["tid"] in self.done_in: return                       # schon fertig (Quittung ging wohl verloren)
        tr = self.inc.get(d["tid"])
        if tr is None:
            if len(self.inc) >= MAX_INCOMING: return
            try:
                tr = InTransfer(self, d["tid"], d["total"], d["meta_len"], d["flags"])
            except ValueError as e:
                self.events.append(("fehler", {"error": f"Direktverbindung: {e}"})); return
            self.inc[d["tid"]] = tr
        elif (tr.lay.total, tr.lay.meta_len, tr.flags & ~F_LAST) != (d["total"], d["meta_len"], d["flags"] & ~F_LAST):
            return
        if tr.state == ST_RUN:
            tr.add(d["runs"], d["payload"], self.sess, self.link_id, not self.initiator)
        if tr.state == ST_REJ:
            self._finish_in(tr, ST_REJ); return
        m = tr.meta or {}
        self.events.append(("link_fortschritt", {"richtung": "ein", "tid": tr.tid, "fertig": tr.count, "gesamt": tr.n,
                                                  "datei": bool(d["flags"] & F_FILE), "name": str(m.get("name", ""))[:200],
                                                  "groesse": tr.lay.content}))
        if tr.complete: self._deliver(tr)

    def _finish_in(self, tr: InTransfer, st: int):
        self.inc.pop(tr.tid, None)
        self.done_in[tr.tid] = (st, tr.grund)
        while len(self.done_in) > 32: self.done_in.popitem(last=False)
        if st == ST_REJ:
            name = (tr.meta or {}).get("name")
            if name:
                self.events.append(("fehler", {"error": f"Empfang von „{str(name)[:80]}“ abgebrochen: {_t(str(tr.grund))}."}))
            else:
                self.events.append(("fehler", {"error": (f"Empfang der Datei abgebrochen: {_t(str(tr.grund))}." if tr.flags & F_FILE
                                                         else f"Empfang der Nachricht abgebrochen: {_t(str(tr.grund))}.")}))

    def _deliver(self, tr: InTransfer):
        m = tr.meta
        try:
            if tr.fh is not None:
                tr.fh.flush(); os.fsync(tr.fh.fileno()); tr.fh.close(); tr.fh = None
                path = free_name(os.path.join(self.recv_dir, safe_name(m.get("name") or "datei.bin")))
                resources.geduldig(os.replace, tr.part, path); tr.part = None
                ev = {"path": path}
            else:
                content = bytes(tr.mem)
                if m.get("zlib"):
                    z = zlib.decompressobj(); content = z.decompress(content, resources.MAX_LINK_MEM + 1)
                    if z.unconsumed_tail or not z.eof: raise ValueError("entpackt zu groß")
                if len(content) != m["groesse"]: raise ValueError("Größe passt nicht")
                if m["art"] == "text":
                    self._finish_in(tr, ST_DONE)
                    self.events.append(("link_text", {"text": content.decode("utf-8", "replace"), "tid": tr.tid}))
                    return
                if self.recv_dir is not None:
                    os.makedirs(self.recv_dir, exist_ok=True)
                    path = free_name(os.path.join(self.recv_dir, safe_name(m.get("name") or "datei.bin")))
                    with _create_private(path) as fh:
                        fh.write(content); fh.flush(); os.fsync(fh.fileno())
                    ev = {"path": path}
                else:
                    ev = {"data": content}
        except (OSError, ValueError, zlib.error) as e:
            tr.fail(f"nicht gespeichert ({e})"); self._finish_in(tr, ST_REJ); return
        self._finish_in(tr, ST_DONE)
        ev.update(name=str(m.get("name") or "datei.bin")[:200], typ=str(m.get("typ", ""))[:120], groesse=m["groesse"],
                  tid=tr.tid)
        self.events.append(("link_datei", ev))

    def _on_ack(self, obj: dict):
        batch = obj.get("batch")
        lim = None
        if self.duplex:
            lim = batch if isinstance(batch, int) and not isinstance(batch, bool) and 0 <= batch <= self.batch_out else 0
            if lim > self.acked_batch: self.acked_batch = lim; self.retries = 0
        seen = set()
        for entry in (obj.get("acks") or [])[:64] if isinstance(obj.get("acks"), list) else []:
            try:
                tid, upto, runs, have, st = _int(entry[0], 0, 1 << 32), _int(entry[1]), entry[2], _int(entry[3]), _int(entry[4], 0, 2)
                hi = _int(entry[5]) if len(entry) > 5 else 1 << 62
                if not isinstance(runs, list): raise ValueError("Läufe")
                rr = []
                for r in runs[:MAX_ACK_RUNS]:
                    s, c = _int(r[0]), _int(r[1], 1)
                    if rr and s < rr[-1][0] + rr[-1][1]: raise ValueError("Läufe")
                    rr.append((s, c))
            except (ValueError, TypeError, IndexError, KeyError):
                continue
            tr = next((t for t in self.out if t.tid == tid), None)
            if tr is None: continue
            seen.add(tid)
            if st == ST_DONE:
                tr.done = True
            elif st == ST_REJ:
                grund = str(entry[6])[:200] if len(entry) > 6 else "abgelehnt (ohne Grund)"
                tr.failed = grund; tr.done = True
                if tr.name:
                    self.events.append(("fehler", {"error": f"Die Gegenstelle hat „{tr.name}“ nicht angenommen: {_t(grund)}."}))
                else:
                    self.events.append(("fehler", {"error": f"Die Gegenstelle hat die Nachricht nicht angenommen: {_t(grund)}."}))
            else:
                tr.on_ack(upto, rr, have, hi, lim)
        for tr in self.out:
            if tr.tid not in seen and not tr.done:
                tr.lost(lim)                             # in der Quittung gar nicht erwähnt: alles davon fehlt
            self.events.append(("link_fortschritt", {"richtung": "aus", "tid": tr.tid, "fertig": tr.n if tr.done else tr.have,
                                                      "gesamt": tr.n, "name": tr.name, "art": tr.art, "groesse": tr.size}))
            if tr.done:
                tr.close()
                if tr.failed is None:
                    self.events.append(("link_gesendet", {"tid": tr.tid, "art": tr.art, "name": tr.name, "groesse": tr.size}))
        self.out = [t for t in self.out if not t.done]
        if not self.duplex:
            self.waiting = False; self.retries = 0
        ab = obj.get("abbruch")
        for tid in ab[:16] if isinstance(ab, list) else []:
            tr = self.inc.get(tid) if isinstance(tid, int) and not isinstance(tid, bool) else None
            if tr is not None:
                tr.fail("vom Absender abgebrochen"); self._finish_in(tr, ST_REJ)
        if obj.get("empf") is not None:
            self._adopt(obj.get("empf"))
            if self.test_sent:                            # (3.8) Ergebnis des Qualitätstests melden
                self.test_sent = False
                snr = {}
                for k, v in self.hist.items():
                    if v and 0 <= k < len(TEST_PLAN) and TEST_PLAN[k][1] == 0:
                        snr[TEST_PLAN[k][0]] = round(float(v[-1]), 1)
                self.events.append(("link_test", {"senden": dict(self.tx_mode), "kbps": mode_kbps(self.tx_mode),
                                                  "stufe": stufe_nr(self.tx_mode, self.sess_stufen),
                                                  "empfangen_snr": snr, "hand": self.tx_fix is not None}))
        if obj.get("test") is True and not self.peer_test:
            self.peer_test = True; self.owe_ack = True
            self._say("verbunden", "Die Gegenstelle hat einen Qualitätstest angefordert – meine Proben gehen mit der "
                                   "Quittung zurück.")
        dx = obj.get("dx")
        if isinstance(dx, bool):                          # (3.8.5) Vollduplex ein/aus während der Verbindung
            want = dx and self.want_duplex
            if want != self.duplex:
                self._set_duplex(want, "Vollduplex an – beide senden und hören gleichzeitig." if want
                                 else "Vollduplex aus – ab jetzt wieder abwechselnd.")
            elif self.want_duplex and not dx and not getattr(self, "_dx_said", False):
                self._dx_said = True
                self._say("verbunden", "Vollduplex: bei der Gegenstelle ist es aus – es wird weiter abwechselnd gesendet.")
        nack = obj.get("nack")
        if isinstance(nack, int) and not isinstance(nack, bool) and nack > 0:
            if nack > self.ctrl_robust and self.ctrl_robust < len(CTRL_MODES) - 1:
                self.ctrl_robust = min(len(CTRL_MODES) - 1, max(self.ctrl_robust + 1, min(nack, 2)))
            self.ok_turns = 0
        if self.mode_kex and self.initiator and self.sas is None and "nb" in obj:
            try:
                nb = bytes.fromhex(str(obj["nb"]))
            except ValueError:
                nb = b""
            if len(nb) != 16 or commit_hash(nb, self.xpub_peer, self.ek_peer) != self.commit:
                self._drop("Achtung: Schlüsseltausch: die Festlegung der Gegenstelle passt nicht – möglicher Angriff in der Mitte. "
                           "Verbindung getrennt."); return
            self.nb = nb
            self._make_sas()

    def _adopt(self, e):
        m = valid_mode(e) if isinstance(e, dict) else None
        if m is None: return
        if self.tx_fix is not None:                       # Tempo von Hand: nur Pegel und Spitzenbegrenzung übernehmen
            p, b, ri = self.tx_fix
            m = dict(m, pid=p, b=b, ri=ri)
        elif self.tx_cr is not None:                      # Coderate von Hand: Modulation passend dazu
            m = with_rate(m, self.tx_cr)
        level = max(-40.0, min(0.0, self.tx_mode.get("level_db", 0.0) + m["level_db"]))
        old = dict(self.tx_mode)
        self.tx_mode = dict(m, level_db=level)
        if (old["pid"], old["b"], old["ri"], old["spitze"]) != (m["pid"], m["b"], m["ri"], m["spitze"]):
            self.events.append(("link_tempo", {"senden": dict(self.tx_mode), "kbps": mode_kbps(self.tx_mode),
                                               "vorher": old, "stufe": stufe_nr(self.tx_mode, self.sess_stufen)}))

    # ----- Bericht für die Gegenstelle (was SIE als Nächstes benutzen soll) -----
    def _fluct(self) -> float:
        """Reserve für Einbrüche: wie weit lag die Strecke zuletzt UNTER dem neuesten Messwert (Schwund, Bewegung)?
           Ist sie gerade schlechter geworden, ist der neueste Wert schon der vorsichtige – dann keine Extra-Reserve."""
        f = 0.0
        for v in self.hist.values():
            if len(v) >= 2: f = max(f, v[-1] - min(v) - 0.5)
        return float(min(4.0, max(0.0, f)))

    def _report(self, initial: bool) -> dict:
        t = self.now()
        if initial:
            if self.meas:
                self.peer_slopes = {pid: noise_slope({"frames": {k: m for k, (t0, m) in self.meas.items()}}, pid)
                                    for pid in OFDM_PROFILE_DEFS}
        else:
            if self.rx_fail: self.margin = min(MARGIN_MAX, self.margin + 1.5)
            elif self.rx_ok: self.margin = max(MARGIN_MIN, self.margin - 1.0)
        # nur frische Proben; ist das aktuelle Band gerade deutlich schlechter geworden, gelten ältere Messungen der
        # anderen Bänder nicht mehr (die Strecke hat sich verändert)
        newest = max((t0 for t0, _m in self.meas.values()), default=0.0)
        dropped = any(len(v) >= 2 and v[-1] < v[-2] - 3.0 for v in self.hist.values())
        frames = {k: m for k, (t0, m) in self.meas.items()
                  if t - t0 < 60 and (initial or m["level_db"] == 0) and (not dropped or t0 >= newest - 5.0)}
        mode = None
        if frames:
            rec = ofdm_recommend({"frames": frames, "clipped": 0.0, "fs": self.fs}, self.margin,
                                 slopes=self.peer_slopes, fluct=self._fluct(), allowed=self._allowed())
            b = rec["best"]
            if b is not None:
                mode = {"pid": b["pid"], "b": b["b"], "ri": b["ri"], "spitze": b["spitze"], "level_db": b["level_db"],
                        "kbps": round(b["kbps"], 2), "reserve": round(b["reserve"], 1)}
        if not initial and self.rx_fail and self.peer_mode is not None:
            down = step_down(self.peer_mode, 1 if self.rx_ok else 2, self.sess_stufen)
            if mode is None or mode_kbps(mode) > mode_kbps(down):
                mode = dict(down, level_db=0.0)
        if mode is None and initial:
            mode = dict(ROBUST)
        if not initial:
            self.meas = {k: v for k, v in self.meas.items() if TEST_PLAN[k][1] == 0}     # −12-dB-Probe nur beim Aufbau
        self.rx_ok = self.rx_fail = 0
        if self.rx_fix is not None:                        # Tempo der Gegenstelle von Hand vorgegeben
            p, b, ri = self.rx_fix
            mode = {"pid": p, "b": b, "ri": ri, "spitze": (mode or {}).get("spitze", "leistung"),
                    "level_db": (mode or {}).get("level_db", 0.0), "hand": True}
        elif self.rx_cr is not None and mode is not None:  # Coderate der Gegenstelle von Hand
            mode = with_rate(mode, self.rx_cr)
        if mode is not None: mode["margin"] = round(self.margin, 1)
        return mode

    # ----- Wer ist dran? -----
    def step(self) -> list:
        for it in self.rx.poll():
            self._handle(it)
        t = self.now()
        self._tick(t)
        if self.sender is not None:                      # Live-Funk: Auto-Rate-Sendung und automatische Antworten
            self.sender.tick(t)
        if self.auto_reply:
            self._responder_tick(t)
        out, self.events = self.events, []
        return out

    def _tick(self, t: float):
        busy = self.channel_busy() and not self.duplex_active
        if self.later and not busy:
            due = [x for x in self.later if x[0] <= t]
            self.later = [x for x in self.later if x[0] > t]
            for _zeit, sig, what in due: self.send(sig, what)     # (nicht _t: das ist die Übersetzung)
        if self.state == "ruft":
            if t > (self.t_connect or 0) and not busy:
                if self.connect_tries >= 3:
                    self._drop("Die Gegenstelle antwortet nicht (dort Live-Funk/Direktverbindung mit Empfang an? "
                               "Lautstärke, Kabel, Funkgerät?).")
                else:
                    self.connect()
            return
        hs = self.handshake
        if hs is not None:
            got = {k for k in self.meas}
            ready = (got >= hs["tids"] and t >= self.last_rx + self.guard_s) or t > hs["deadline"]
            if ready and not busy and t >= hs["t_end"] + self.guard_s:
                self.handshake = None
                if hs["art"] == "annahme":
                    self._send_accept(t)
                else:
                    rep = self._report(initial=True)
                    cm = {"bericht": rep}
                    if self.mode_kex: cm["na"] = self.na.hex()
                    self.confirm_body = _with_meta(cm) + self.confirm_ct
                    self.confirm_pending = True; self.confirm_tries = 0
                    self.meas = {k: v for k, v in self.meas.items() if TEST_PLAN[k][1] == 0}
                    self._set_state("verbunden", self._connected_text())
                    self._turn(t, prefix=[])
            return
        if self.state == "antwortet":
            if busy and self.t_wait is not None: self.t_wait = max(self.t_wait, t + 3.0)
            elif self.t_wait is not None and t > self.t_wait:
                self._drop("Die Gegenstelle hat die Verbindung nicht bestätigt.")
            return
        if self.state != "verbunden": return
        if self.duplex:
            self._tick_duplex(t); return
        if busy:
            if self.waiting and self.t_wait is not None: self.t_wait = max(self.t_wait, t + 3.0)
            if self.confirm_pending and self.t_confirm is not None: self.t_confirm = max(self.t_confirm, t + 3.0)
            return
        if self.owe_ack:
            if t >= max(self.expect_end, self.last_rx) + self.guard_s:
                if self.waiting:                                    # unsere Quittung kam nicht: neu senden
                    self._requeue(1)
                self._turn(t, prefix=[(K_ACK, None)])
            return
        if self.waiting:
            # gestaffelt (Zufallsanteil wächst mit jedem Versuch): so lösen sich Zusammenstöße von selbst auf
            if self.t_wait is not None and t > self.t_wait + self.jitter * 5 * (self.retries + 1):
                self.retries += 1
                if self.retries > 5:
                    self._drop("Verbindung verloren (keine Quittung mehr).")
                    return
                # (3.8) zuerst gleich schnell wiederholen: oft ging nur die QUITTUNG auf dem Rückweg verloren (die
                # Gegenstelle hört gut, sendet aber schlecht) – das eigene Tempo bleibt dann richtig; erst danach langsamer.
                # Mit der Wiederholung geht eine Nachfrage + Qualitätstest hinaus: die Gegenstelle quittiert dann
                # robuster und misst beide Richtungen neu.
                self._requeue(0 if self.retries == 1 else (1 if self.retries == 2 else 2))
                self.test_req = True
                if self.retries == 1:
                    self._say("verbunden", f"Keine Quittung – wiederhole ({mode_text(self.tx_mode)}) mit Qualitätstest, "
                                           f"Versuch {self.retries} von 5.")
                else:
                    self._say("verbunden", f"Keine Quittung – sende robuster ({mode_text(self.tx_mode)}) mit Qualitätstest, "
                                           f"Versuch {self.retries} von 5.")
                self._turn(t, prefix=[(K_ACK, None)])
            return
        if self.confirm_pending and self.t_confirm is not None and t > self.t_confirm:
            self.confirm_tries += 1
            if self.confirm_tries > 4:
                self._drop("Die Gegenstelle bestätigt die Verbindung nicht (keine Antwort mehr)."); return
            self._turn(t, prefix=[])                                 # (wiederholt die Bestätigung)
            return
        if self.test_req or self.peer_test:                          # Qualitätstest: sobald der Kanal frei ist
            if t >= max(self.last_rx, self.tx_end) + self.guard_s + (0.1 if self.initiator else 0.8) + self.jitter:
                self._turn(t, prefix=[(K_ACK, None)])
            return
        if any(tr.can_send() for tr in self.out):
            # Kanal frei: wer anfängt? Der Rufer zuerst, die Gegenstelle wartet 2,5 s länger – so senden nicht beide
            # gleichzeitig los, wenn auf beiden Seiten etwas zu senden ansteht.
            delay = self.guard_s + (0.1 if self.initiator else 1.2) + self.jitter
            if t >= max(self.last_rx, self.tx_end) + delay:
                self._turn(t, prefix=[])

    def _tick_duplex(self, t: float):
        """Vollduplex: senden, sobald die eigene Sendung (fast) zu Ende ist – ohne auf die Gegenseite zu warten."""
        if t < self.tx_end - 0.3: return
        if self.batch_out > self.acked_batch:                        # älteste offene Sendung ohne Quittung?
            end_b = self.batch_ends.get(self.acked_batch + 1)
            if end_b is not None and t > end_b + self.batch_s + self.guard_s + 12.0 + self.jitter * 4:
                self.retries += 1
                if self.retries > 6:
                    self._drop("Verbindung verloren (keine Quittung mehr)."); return
                for tr in self.out: tr.lost()
                self.acked_batch = self.batch_out
                self._step_tx(0 if self.retries == 1 else (1 if self.retries == 2 else 2))
                self.test_req = True
        ack_due = self.owe_ack and t >= self.expect_end + 0.3
        win = self.batch_out - self.acked_batch < DUPLEX_WINDOW
        data = win and any(tr.can_send() for tr in self.out)
        conf = self.confirm_pending and self.t_confirm is not None and t > self.t_confirm
        if conf:
            self.confirm_tries += 1
            if self.confirm_tries > 4:
                self._drop("Die Gegenstelle bestätigt die Verbindung nicht (keine Antwort mehr)."); return
        test = self.test_req or self.peer_test
        if ack_due or data or conf or test:
            self._turn(t, prefix=[(K_ACK, None)] if (ack_due or test) else [], data=win)

    def _step_tx(self, rungs: int):
        if self.tx_fix is not None or rungs <= 0: return          # Tempo von Hand bleibt, wie es ist
        old = dict(self.tx_mode)
        self.tx_mode = step_down(self.tx_mode, rungs, self.sess_stufen)
        if self.tx_cr is not None and self.tx_mode["ri"] != self.tx_cr:
            cand = with_rate(self.tx_mode, self.tx_cr)
            if mode_kbps(cand) < mode_kbps(old): self.tx_mode = cand
        if (old["pid"], old["b"], old["ri"]) != (self.tx_mode["pid"], self.tx_mode["b"], self.tx_mode["ri"]):
            self.events.append(("link_tempo", {"senden": dict(self.tx_mode), "kbps": mode_kbps(self.tx_mode), "vorher": old,
                                               "stufe": stufe_nr(self.tx_mode, self.sess_stufen)}))

    def _requeue(self, rungs: int):
        for tr in self.out: tr.lost()
        self._step_tx(rungs)
        self.waiting = False

    def _ack_body(self) -> bytes:
        acks = []
        for tr in self.inc.values():
            upto, runs, hi = tr.report()
            acks.append([tr.tid, upto, runs, tr.count, ST_RUN, hi])
        for tid, (st, grund) in list(self.done_in.items())[-16:]:
            acks.append([tid, 0, [], 0, st, 0] + ([grund] if st == ST_REJ else []))
        # quittiert wird nur eine Sendung, deren Ende schon vorbei ist – im Vollduplex läuft oft schon die nächste
        fin = [b for b, e in self.peer_batch_ends.items() if e <= self.now() + 0.5]
        if fin: self.peer_batch = max(self.peer_batch, max(fin))
        for b in [b for b in self.peer_batch_ends if b <= self.peer_batch]: del self.peer_batch_ends[b]
        obj = {"acks": acks, "batch": self.peer_batch, "empf": self._report(initial=False)}
        if self.test_req: obj["test"] = True
        obj["dx"] = bool(self.want_duplex)
        if self.retries: obj["nack"] = self.retries
        if self.aborted: obj["abbruch"] = list(self.aborted)
        if self.mode_kex and not self.initiator and self.nb is not None: obj["nb"] = self.nb.hex()
        return _js(obj)

    def _turn(self, t: float, prefix, data: bool = True):
        """Eine Sendung: [Steuerrahmen (Bestätigung/Quittung)] [Probe] [Datenrahmen] – Daten nur, wenn vorhanden."""
        if self.confirm_pending and not any(k == K_CONFIRM for k, _b in prefix):
            prefix = [(K_CONFIRM, self.confirm_body)] + list(prefix)
        test_now = self.test_req or self.peer_test
        if test_now and not any(k == K_ACK for k, _b in prefix):
            prefix = list(prefix) + [(K_ACK, None)]
        cm = self._ctrl_mode()
        ctrl = [(k, self._ack_body() if k == K_ACK else b) for k, b in prefix]
        ctrl_durs = [ofdm_frame_seconds(cm["pid"], cm["b"], cm["ri"], HEAD + len(b) + TAG_LEN) for _k, b in ctrl]
        m = dict(self.tx_mode)
        data_pkts, probe_tids_ = [], []
        bno = self.batch_out + 1
        if data and any(tr.can_send() for tr in self.out):
            cap = max(SEG, self._cap(m))
            per = max(1, cap // SEG)
            probe_tids_ = [PROFILE_PROBE[m["pid"]]]
            others = [p for p in funk_profile(self.sess_stufen) if p != m["pid"]]
            if others and bno % 3 == 0:                          # ab und zu ein anderes Band mitmessen
                probe_tids_.append(PROFILE_PROBE[others[(bno // 3) % len(others)]])
            probe_s = probe_seconds(probe_tids_) + 0.1 * len(probe_tids_)
            budget = self._budget(sum(ctrl_durs) + probe_s)
            full = ofdm_frame_seconds(m["pid"], m["b"], m["ri"], HEAD + DATA_HEAD + 6 * RUNS_PER_FRAME + per * SEG + TAG_LEN)
            used = 0.0
            # Nachrichten vor Dateien, kleine Reste zuerst: ein Chat-Text wartet nie auf eine lange Datei
            for tr in sorted(self.out, key=lambda x: (x.art != "text", x.remaining())):
                while tr.can_send() and (not data_pkts or used + full <= budget):
                    try:
                        take = tr.take(per)
                    except (OSError, ValueError) as e:
                        self._abort_out(tr, str(e)); break
                    runs = to_runs(take)
                    if len(runs) > RUNS_PER_FRAME:
                        keep = {i for s, c in runs[:RUNS_PER_FRAME] for i in range(s, s + c)}
                        tr.retx.update(i for i in take if i not in keep)
                        take = sorted(keep); runs = to_runs(take)
                    try:
                        payload = b"".join(tr.seg(i) for i in take)
                    except (OSError, ValueError) as e:
                        self._abort_out(tr, str(e)); break
                    flags = (F_FILE if tr.art == "datei" else 0) | (F_COMP if tr.comp else 0)
                    body = data_body(tr.tid, flags, tr.lay.total, tr.lay.meta_len, bno, runs, payload)
                    dur = ofdm_frame_seconds(m["pid"], m["b"], m["ri"], HEAD + len(body) + TAG_LEN)
                    data_pkts.append((tr, take, body, dur)); used += dur
                    for i in take: tr.inflight[i] = bno
                if data_pkts and used + full > budget: break
            if not data_pkts or (used < 3.0 and self.batch_out >= 2): probe_tids_ = []   # kleine Nachricht: ohne Probe
        if test_now:                                             # Qualitätstest: Proben aller Bänder der Funk-Art
            probe_tids_ = self._test_probes()
        # Dauer der Teile rückwärts bestimmen (jeder Rahmen trägt „Rest der Sendung“)
        data_sig = None
        if data_pkts:
            durs = [d for _tr, _tk, _b, d in data_pkts]
            pkts = []
            for i, (_tr, _take, body, _d) in enumerate(data_pkts):
                if i == len(data_pkts) - 1: body = body[:4] + bytes([body[4] | F_LAST]) + body[5:]
                pkts.append(pack(K_DATA, self._flags(), self.link_id, self._seq(), body, sum(durs[i + 1:]) + 0.1,
                                 self.sess.tag))
            data_sig = self._frames(pkts, m, 0.0)
        probe_sig = ofdm_test_tx(self.fs, 0.0, tids=probe_tids_, level_db=self._level(m)) if probe_tids_ else None
        tail = sum(len(s) for s in (probe_sig, data_sig) if s is not None) / self.fs
        ctrl_pkts = [pack(k, self._flags(), self.link_id, self._seq(), b, tail + sum(ctrl_durs[i + 1:]), self.sess.tag)
                     for i, (k, b) in enumerate(ctrl)]
        parts = []
        if ctrl_pkts: parts.append(self._frames(ctrl_pkts, cm, self.lead_s))
        if probe_sig is not None: parts.append(probe_sig if parts else np.concatenate([self._lead_only(), probe_sig]))
        if data_sig is not None: parts.append(data_sig if parts else np.concatenate([self._lead_only(), data_sig]))
        if not parts: return
        sig = np.concatenate(parts)
        what, was = [], []                                   # deutsch (Programm, Protokoll) und für die Anzeige
        if ctrl_pkts:
            what.append(" + ".join(KIND_NAMES[k] for k, _b in ctrl))
            was.append(" + ".join(_t(KIND_NAMES[k]) for k, _b in ctrl))
        if data_pkts:
            n = sum(len(tk) for _tr, tk, _b, _d in data_pkts)
            what.append(f"{n} Segmente mit {mode_text(m)}" + (" + Probe" if probe_tids_ else ""))
            was.append(_t(f"{n} Segmente mit {mode_text(m)}") + (" + " + _t("Probe") if probe_tids_ else ""))
        if test_now and not data_pkts:
            what.append("Qualitätstest-Proben"); was.append(_t("Qualitätstest-Proben"))
        self.send(sig, Text("Direktverbindung: " + ", ".join(what), _t("Direktverbindung: ") + ", ".join(was)))
        end = self.tx_end
        if test_now:
            if self.test_req: self.test_sent = True
            self.test_req = self.peer_test = False
        self.jitter = random.uniform(0.0, 0.4)
        if any(k == K_ACK for k, _b in ctrl):
            self.owe_ack = False; self.expect_end = 0.0
        if any(k == K_CONFIRM for k, _b in ctrl):
            self.t_confirm = end + self.guard_s + 10.0 + random.uniform(0, 3)
        if data_pkts:
            self.batch_out = bno; self.batch_ends[bno] = end
            for old in [b for b in self.batch_ends if b < bno - 8]: del self.batch_ends[old]
            if not self.duplex:
                self.waiting = True
                self.t_wait = end + self.guard_s + 6.0 + random.uniform(0, 1.5)

    def _abort_out(self, tr: OutTransfer, why: str):
        tr.close()
        if tr in self.out: self.out.remove(tr)
        self.aborted.append(tr.tid); self.owe_ack = True
        self.events.append(("fehler", {"error": why}))
        self.events.append(("link_abgebrochen", {"tid": tr.tid, "name": tr.name, "art": tr.art, "von": "ich"}))

    def _lead_only(self):
        return _lead_signal(self.fs, self.lead_s, self._level(self.tx_mode))


def _lead_signal(fs: int, lead_s: float, level_db: float):
    """Nur der Vorlauf-Ton (für Sendungen, die ohne Steuerrahmen beginnen)."""
    from tropfen.audio.ofdm import OFDM_PEAK, _lead_tone, ofdm_profile
    if lead_s <= 0: return np.zeros(int(0.02 * fs))
    P0 = ofdm_profile(0)
    x = _lead_tone(fs, (P0.k_lo + P0.k_hi) // 2 * P0.df, OFDM_PEAK / math.sqrt(2) * 10 ** (level_db / 20) * 0.7, lead_s)
    return np.concatenate([np.zeros(int(0.05 * fs)), x])


# eindeutige Namen (für Tests und den flachen Namensraum tropfen.flat)
link_pack, link_unpack, link_mode_kbps, link_mode_text, link_step_down = pack, unpack, mode_kbps, mode_text, step_down
link_safe_name, link_free_name = safe_name, free_name
