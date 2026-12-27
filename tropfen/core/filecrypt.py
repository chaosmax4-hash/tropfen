"""Krypto-Schicht: Datei-Container „.trpf“ – Dateien JEDER Größe (Bilder, PDF, Video wie AV1/MKV …) verschlüsselt
   im Datenstrom (Block für Block, wenig Arbeitsspeicher). Jede Datei geht IMMER durch alle drei Schichten, in dieser
   Reihenfolge: S1 → S2 → S3 (Teng, 23.12.) – eine Wahl gibt es beim Schreiben nicht. Version 3 (3.9.7 ab 22.12.): S1 ist das
   ECHTE S1 mit seinen vier Schritten 1a–1d und Tropfens Alphabet (core/s1daten.py). Nur noch gelesen werden Dateien der
   Stufe 2 (S1 + S2) und die Versionen 1 (ohne S1) und 2 (S1 nur als Schlüsselstrom).

   Kopf (klar, aber authentisiert, siehe AAD):
       "TRPF" | Version 3 | Stufe 2/3 | Flags (Bit 0: zlib je Block) | 0 | Blockgröße u32 | Nonce S2 (24) | Nonce S1 (24)
       [Stufe 3: Salt S3 (32) | Nonce S3 (24)]                                   (Version 1: ohne Nonce S1)
   Blöcke (Block 0 = Metadaten: Name, Größe, Zeit, Typ – damit ist auch der Dateiname verschlüsselt):
       Länge u32 | Chiffrat              … am Ende Länge 0, bei Stufe 3 danach HMAC-SHA-512[0:32]
   Je Block i (AAD = SHA-512(Kopf)[0:32] | i | „letzter Block?“):
       S1:  b = S1-Daten(k1)(Klartext, Abschnitt i): 1a Lexikon → 1b Permutation → 1c Digraph → 1d Feistel,
            Spalten-Transposition, Maske (core/s1daten.py)                      k1 aus Master S1 (Argon2id + scrypt)
            (Wie Text-S1 OHNE eigene Prüfsumme: ein S1-Versuch lässt sich nur prüfen, wenn S2 schon geknackt ist.)
       S2:  c = XChaCha20-Poly1305(k2, Nonce S2[0:16] | i)(b)         k2 aus Master S2, Salt aus Master S1 (wie Nachrichten)
            Block 0 trägt vor b noch die Schlüssel-Bindung (32 Byte, HKDF(Wurzel S2, Nonce S2)): Die Datei passt nur zu
            EINEM Schlüsselbund (Grok E5). Sie steht innen, damit unter S3 nichts über S1/S2 prüfbar wird.
       S3:  d = c ⊕ SHAKE256(k_shake | Nonce S3 | i)
            e = XChaCha20-Poly1305(k_aead, Nonce S3[0:16] | i)(d)
            f = AES-256-CTR(k_aes, SHA-256(Nonce S3 | i)[0:16])(e)                Schlüssel aus Master S3 + Zusatz,
       HMAC über Kopf und alle Blöcke (Stufe 3) – Argon2id 320 MiB + scrypt mit Zufalls-Salt (wie S3-Nachrichten)
   Auf Wunsch liegen über S3 vier Zusatz-Schichten (Version 5, sonst wie Version 3; core/zusatz.py): f wird je Block noch durch Kalyna,
   Kuznyechik, SM4 und ARIA im Zählermodus geschickt, jede mit eigenem Schlüssel aus S3 und Nonce S3. Welche es sind, steht im Kopf (Byte 7),
   und der HMAC geht über das Ergebnis.
   Mit Unterschrift (core/signatur.py) steht in den Metadaten "unterschrift": 1, und nach den Daten kommt noch ein Block, ungepackt und auf demselben
   Weg S1 → S2 → S3 verschlüsselt: "TRPS" | 01 | Unterschrift (102). Von außen ist sie nicht zu erkennen.
   Mit Fehlerschutz steckt das Ganze unverändert in einer Hülle mit Zusatzdaten (Version 4, core/fehlerschutz.py). lesen() nimmt sie ab.
   Jeder Block ist einzeln geprüft (Poly1305); das „letzter Block“-Bit erkennt Abschneiden oder Anhängen, die
   Metadaten nennen die Gesamtgröße (zweite Prüfung). Ausgabe immer erst in eine temporäre Datei, die nur bei
   vollständigem Erfolg an ihren Platz kommt – ein Fehler hinterlässt nie eine halbe Datei."""
import contextlib, hashlib, hmac, io, json, os, struct, time, zlib
from typing import Optional

from tropfen import resources
from tropfen.core import fehlerschutz, signatur, teile as T, zusatz as Z
from tropfen.core.backends import _xdec, _xenc, aes256_ctr, _need_x, _AES_BACKEND
from tropfen.core.kdf import kdf_root, kdf_root2
from tropfen.core.keys import s3_secret
from tropfen.core.primitives import _xor, hkdf_sha512
from tropfen.core.s1daten import S1Daten
from tropfen.core.s3 import kdf_s3
from tropfen.errors import CryptoError, DecodeError

FILE_MAGIC = b"TRPF"
FILE_VERSION = 3                  # 3 (3.9.7 ab 22.12.): echtes S1 (1a–1d, Tropfens Alphabet) → S2 → [S3]
FILE_VERSION_ZUSATZ = 5           # 5 (27.12.): dasselbe mit Zusatz-Schichten über S3 (4 = Hülle für den Fehlerschutz, fehlerschutz.py)
FILE_VERSIONS = (1, 2, 3, 5)      # 2 (21.12.): S1 nur als Schlüsselstrom; 1 (3.4–3.9.6): ohne S1 – nur noch lesen
FILE_EXT = ".trpf"
FLAG_ZLIB = 1
_STUFE = 3                        # so wird geschrieben: S1 → S2 → S3. Nur Prüfungen stellen es um, um alte Dateien (Stufe 2) nachzubauen.
_CTX = b"Tropfen3.4/Datei"
SIEGEL = b"TRPS\x01"               # so beginnt der letzte Block einer unterschriebenen Datei
_SIEGEL_LEN = len(SIEGEL) + signatur.LAENGE


def _aad(head_hash: bytes, i: int, last: bool) -> bytes:
    return head_hash + struct.pack(">QB", i, 1 if last else 0)


class _Keys:
    def __init__(self, stage: int, master2: str, master3: str, extra: Optional[bytes], n2: bytes, salt3=None, n3=None,
                 master1: Optional[str] = None, n1: Optional[bytes] = None, ver: int = FILE_VERSION, satz: int = 0):
        self.k1, self.n1, self.ver, self.s1d, self.zusatz, self.unterschrift = None, n1, ver, None, None, None
        if ver >= 2 and not master1: raise ValueError("Dateien: Master S1 fehlt – S1 und S2 kommen immer zuerst.")
        if n1 is not None:                                 # ab Version 2: S1 zuerst
            self.k1 = hkdf_sha512(kdf_root("S1", master1), n1, _CTX + b"/S1", 32)
            if ver >= 3:                                   # echtes S1 für Daten, Tabellen je Datei (Nonce S1)
                self.s1d = S1Daten(self.k1, _CTX + b"/S1-Daten")
        root2 = kdf_root2(master2, master1) if ver >= 3 else kdf_root("S2", master2)       # Version 1/2: fester Salt
        self.k2 = hkdf_sha512(root2, n2, _CTX + b"/S2", 32)
        self.bindung = hkdf_sha512(root2, n2, _CTX + b"/Bindung", 32) if ver >= 3 else b""
        self.stage, geheim3 = stage, s3_secret(master3, extra) if stage == 3 else None
        self.siegel = signatur.bindung(root2, geheim3) if ver >= 3 else None      # Unterschriften gelten nur in diesem Schlüsselbund
        if stage == 3:
            ka, ks, kx, km, kz = kdf_s3(geheim3, salt3)
            sub = lambda k, lab, n: hkdf_sha512(k, n3, _CTX + b"/S3|" + lab, n)
            self.k_aead, self.k_shake, self.k_aes, self.k_mac = sub(ka, b"aead", 32), sub(ks, b"shake", 32), \
                sub(kx, b"aes", 32), sub(km, b"mac", 64)
            self.n3 = n3
            if satz: self.zusatz = Z.material(sub(kz, b"zusatz", 64))


def _zusatz(K: _Keys, i: int, data: bytes) -> bytes:
    """Zusatz-Schichten auflegen oder abnehmen. Jeder Datei-Block bekommt 2^24 eigene Zählerwerte (ein Block hat höchstens 2^22,1)."""
    return Z.auflegen(K.zusatz, i << 24, data) if K.zusatz else data


def _s1(K: _Keys, i: int, data: bytes, rueck: bool = False) -> bytes:
    """S1 für Dateien. Version 3: echtes S1 (1a–1d) je Block (Abschnitt = Blocknummer). Version 2 (nur lesen):
       Schlüsselstrom. Version 1: ohne S1."""
    if K.k1 is None or not data: return data
    if K.s1d is not None:
        ab = struct.pack(">Q", i)
        return K.s1d.entschluesseln(data, ab) if rueck else K.s1d.verschluesseln(data, ab)
    return _xor(data, hashlib.shake_256(_CTX + b"/S1|" + K.k1 + K.n1 + struct.pack(">Q", i)).digest(len(data)))


def _seal_block(K: _Keys, n2: bytes, i: int, last: bool, plain: bytes, hh: bytes) -> bytes:
    b = _s1(K, i, plain)
    c = _xenc(K.bindung + b if i == 0 else b, _aad(hh, i, last), n2[:16] + struct.pack(">Q", i), K.k2)
    if K.stage == 3:
        ks = hashlib.shake_256(K.k_shake + K.n3 + struct.pack(">Q", i)).digest(len(c))
        e = _xenc(_xor(c, ks), _aad(hh, i, last), K.n3[:16] + struct.pack(">Q", i), K.k_aead)
        c = _zusatz(K, i, aes256_ctr(K.k_aes, hashlib.sha256(K.n3 + struct.pack(">Q", i)).digest()[:16], e))
    return c


def _open_block(K: _Keys, n2: bytes, i: int, last: bool, ct: bytes, hh: bytes) -> bytes:
    try:
        if K.stage == 3:
            e = aes256_ctr(K.k_aes, hashlib.sha256(K.n3 + struct.pack(">Q", i)).digest()[:16], _zusatz(K, i, ct))
            d = _xdec(e, _aad(hh, i, last), K.n3[:16] + struct.pack(">Q", i), K.k_aead)
            ct = _xor(d, hashlib.shake_256(K.k_shake + K.n3 + struct.pack(">Q", i)).digest(len(d)))
        b = _xdec(ct, _aad(hh, i, last), n2[:16] + struct.pack(">Q", i), K.k2)
        if i == 0 and K.bindung:
            if not hmac.compare_digest(b[:32], K.bindung): raise CryptoError("Datei: Schlüssel-Bindung passt nicht")
            b = b[32:]
        return _s1(K, i, b, rueck=True)
    except CryptoError:
        raise


def _temp_beside(path: str):
    from tropfen.data.fileio import temp_name
    tmp = temp_name(path)                                   # (Grok C-10) kurz – auch bei sehr langen Namen
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    return tmp, os.fdopen(fd, "wb")


def _finish_temp(tmp: str, f, path: str, ok: bool):
    """Temp-Datei an ihren Platz bringen (ok) oder entfernen. (3.9.7, Grok C-05) Scheitert das Umbenennen (Ziel ist ein
       Ordner, gesperrt, keine Rechte …), wird die Temp-Datei trotzdem entfernt – sie enthält beim Entschlüsseln
       KLARTEXT und darf nie liegen bleiben. Der Fehler geht danach normal weiter an den Aufrufer."""
    fertig = False
    try:
        if ok:
            f.flush(); os.fsync(f.fileno())
        f.close()
        if ok:
            resources.geduldig(os.replace, tmp, path)
            fertig = True
    finally:
        if not fertig:
            try: f.close()
            except OSError: pass
            try: os.remove(tmp)
            except OSError: pass


def _geaendert(soll: int, ist: int, source) -> None:
    if source is not None:
        raise ValueError(f"Der Inhalt hat sich während des Verschlüsselns geändert ({_size(ist)} statt {_size(soll)}) – "
                         "nichts gespeichert. Bitte erneut versuchen, wenn kein Programm mehr hineinschreibt.")
    raise ValueError(f"Die Datei hat sich während des Verschlüsselns geändert ({_size(ist)} statt {_size(soll)}) – nichts "
                     "gespeichert. Bitte erneut versuchen, wenn kein Programm mehr hineinschreibt.")


def encrypt_file(src: str, dst: str, master1: str, master2: str, master3: str, extra: Optional[bytes] = None,
                 compress: Optional[bool] = None, file_type: Optional[dict] = None, source=None, meta_extra: Optional[dict] = None,
                 salt3: Optional[bytes] = None, schutz: int = 0, zusatz: int = 0, teile: int = 0, unterschrift: Optional[bytes] = None) -> dict:
    """Verschlüsselt src nach dst (atomar): S1 → S2 → S3, immer alle drei. Fehlt ein Master, bricht es ab.
       schutz: Fehlerschutz-Stufe 1–5 (core/fehlerschutz.py), 0 = ohne. zusatz: 1 = Zusatz-Schichten über S3 (core/zusatz.py), 0 = ohne.
       teile: höchstens so viele Byte je Datei (core/teile.py), 0 = eine Datei. Was sicher hineinpasst, wird nicht aufgeteilt.
       unterschrift: geheimer Teil der eigenen Unterschrift (core/signatur.py), None = ohne.
       salt3: gemeinsames Salz für viele Dateien EINES Auftrags – dann läuft die langsame Ableitung nur einmal. Die Schlüssel
       jeder Datei bleiben eigene: Sie hängen zusätzlich an ihrer zufälligen Nonce (24 Byte).
       file_type: Ergebnis von data.filetypes.detect_file (Beschreibung und ob Kompression lohnt). compress: None =
       automatisch (nur wenn der Typ nicht ohnehin komprimiert ist und eine Probe spürbar kleiner wird).
       Rückgabe: Info-dict (Größen, Typ, Dauer)."""
    # (3.9) source: Datenstrom statt Datei (z. B. ein Ordner als tar) – Objekt mit .read(n), .size, .name, .mtime
    if source is None:
        st = os.stat(src)
        q = dict(name=os.path.basename(src), size=st.st_size, mtime=int(st.st_mtime))
        def probe():
            with open(src, "rb") as f: return f.read(PROBE)
    else:
        q, probe = dict(name=source.name, size=source.size, mtime=int(source.mtime)), None
    t0 = time.monotonic(); offen = {}
    if teile and fehlerschutz.groesse_mit(q["size"] + q["size"] // 1000 + 200_000, schutz) <= teile: teile = 0      # Obergrenze: Köpfe, Prüfsummen, Name

    def ziel():
        if teile: roh = offen["teile"] = T.Schreiber(dst, teile)
        else: offen["tmp"], roh = _temp_beside(dst); offen["out"] = roh
        if schutz: offen["huelle"] = fehlerschutz.Schreiber(roh, schutz)
        return offen.get("huelle") or roh
    ok = False
    try:
        meta = _schreiben(ziel, (lambda: contextlib.nullcontext(source)) if source is not None else (lambda: open(src, "rb")),
                          q, master1, master2, master3, extra, compress, probe, file_type, meta_extra, source, salt3, zusatz, unterschrift)
        if schutz: offen["huelle"].fertig()
        ok = True
    finally:
        if "teile" in offen: offen["teile"].ende(ok)
        elif offen: _finish_temp(offen["tmp"], offen["out"], dst, ok)
    pfade = offen["teile"].pfade if teile else [dst]; dst = pfade[0]
    return dict(meta, teile=pfade if len(pfade) > 1 else [], stage=_STUFE, version=FILE_VERSION_ZUSATZ if zusatz else FILE_VERSION, zusatz=1 if zusatz else 0, schutz=schutz, out_size=sum(map(os.path.getsize, pfade)), seconds=time.monotonic() - t0, path=dst)


PROBE = 256 << 10                                          # so viel vom Anfang entscheidet, ob Packen lohnt


def _schreiben(ziel, quelle, q: dict, master1: str, master2: str, master3: str, extra, compress, probe, file_type, meta_extra,
               source=None, salt3: Optional[bytes] = None, zusatz: int = 0, unterschrift: Optional[bytes] = None) -> dict:
    """Gemeinsamer Kern von encrypt_file und encrypt_bytes: Container in den Strom ziel() schreiben (erst wenn die Schlüssel
       fertig sind). quelle(): Kontext mit .read(n); q: name, size, mtime; probe(): Anfang der Daten (None = nie packen,
       außer compress=True). Rückgabe: Metadaten."""
    stage = _STUFE; satz = Z.SATZ if zusatz and stage == 3 else 0
    for name, wert in (("Master S1", master1), ("Master S2", master2), ("Master S3", master3)):
        if not wert and (stage == 3 or name != "Master S3"):
            raise ValueError(f"{name} fehlt. Dateien gehen immer durch S1, S2 und S3 – dafür braucht Tropfen alle drei Schlüssel.")
    _need_x()
    if stage == 3 and _AES_BACKEND is None: raise RuntimeError("S3 braucht AES-256: pip install cryptography")
    size = q["size"]
    kind = file_type or {"desc": "", "compressible": True}
    if compress is None:
        compress = probe is not None and kind["compressible"]
        if compress:
            p = probe(); compress = bool(p) and len(zlib.compress(p, 6)) < 0.9 * len(p)
    chunk = resources.FILE_CHUNK
    n2, n1 = os.urandom(24), os.urandom(24)
    salt3 = (salt3 or os.urandom(32)) if stage == 3 else b""; n3 = os.urandom(24) if stage == 3 else b""
    head = FILE_MAGIC + bytes([FILE_VERSION_ZUSATZ if satz else FILE_VERSION, stage, FLAG_ZLIB if compress else 0, satz]) + struct.pack(">I", chunk) + n2 + n1 \
        + salt3 + n3
    hh = hashlib.sha512(_CTX + b"/head|" + head).digest()[:32]
    resources.stage("file-kdf", "Schlüssel berechnen", 3.0 if stage == 3 else 1.5)
    K = _Keys(stage, master2, master3, extra, n2, salt3 or None, n3 or None, master1=master1, n1=n1, satz=satz)
    meta = dict(q, typ=kind["desc"], komprimiert=bool(compress))
    if meta_extra: meta.update(meta_extra)
    meta.pop("unterschrift", None)
    if unterschrift: meta["unterschrift"] = 1
    mb = json.dumps(meta, ensure_ascii=False).encode("utf-8")
    mb += b" " * (-len(mb) % 64)
    if len(mb) > resources.MAX_FILE_META: raise ValueError("Datei: Metadaten zu groß.")
    resources.stage("file-enc", "Datei verschlüsseln", max(1.0, size / 60e6 * (2 if stage == 3 else 1)))
    out = ziel()
    mac = hmac.new(K.k_mac, _CTX + b"/mac|" + head, hashlib.sha512) if stage == 3 else None
    out.write(head)

    def put(i, last, plain):
        c = _seal_block(K, n2, i, last, plain, hh)
        rec = struct.pack(">I", len(c)) + c
        out.write(rec)
        if mac: mac.update(rec)
    done, summe = 0, hashlib.sha512()
    with quelle() as f:
        cur = f.read(chunk)
        put(0, not (cur or unterschrift), mb)             # Metadaten; „letzter“ nur bei leerer Datei
        i = 1
        while cur:
            # (3.9.7, Grok C-01) Die Metadaten nennen die Größe von vorher; schreibt ein Programm währenddessen in
            # die Datei, passt sie nicht mehr – so ein Container ließe sich NIE entschlüsseln. Darum abbrechen
            # (nichts wird gespeichert), sobald mehr kommt als angesagt, und am Ende, wenn es weniger war.
            if done + len(cur) > size: _geaendert(size, done + len(cur), source)
            nxt = f.read(chunk)
            put(i, not (nxt or unterschrift), zlib.compress(cur, 6) if compress else cur)
            done += len(cur); i += 1
            if unterschrift: summe.update(cur)
            resources.progress(done / max(size, 1), f"Datei verschlüsseln: {_size(done)} von {_size(size)}")
            cur = nxt
    if done != size: _geaendert(size, done, source)
    if unterschrift:
        put(i, True, SIEGEL + signatur.unterschreiben(unterschrift, signatur.DATEI, K.siegel, hashlib.sha512(mb).digest() + summe.digest())); i += 1
    end = struct.pack(">I", 0)
    out.write(end)
    if mac:
        mac.update(end + struct.pack(">Q", i)); out.write(mac.digest()[:32])
    return meta


class Kopf:
    """Gelesener Kopf einer .trpf-Datei."""
    def __init__(self, head, ver, stage, flags, chunk, n2, n1, salt3, n3):
        self.head, self.ver, self.stage, self.flags, self.chunk = head, ver, stage, flags, chunk
        self.n2, self.n1, self.salt3, self.n3, self.satz = n2, n1, salt3, n3, head[7]            # satz: Zusatz-Schichten (0 = ohne)


@contextlib.contextmanager
def lesen(pfad: str, luecken: bool = False):
    """Eine .trpf-Datei öffnen. Mit Fehlerschutz (Version 4) kommt schon der reparierte Inhalt heraus: Kaputte Stellen sind wieder ganz. Ist sie
       aufgeteilt, genügt irgendein Teil: Die anderen aus demselben Ordner gehören dazu (core/teile.py). luecken=True: auch lesen, wenn Teile
       fehlen (dort stehen Nullen) – für „Prüfen“ und „Retten“."""
    with open(pfad, "rb") as f:
        if not T.ist_teil(f): yield fehlerschutz.Leser(f) if fehlerschutz.erkennen(f) else f; return
    with T.Leser(pfad) as t:
        huelle = fehlerschutz.erkennen(t)
        if not huelle and not luecken: t.vollstaendig()
        try: yield fehlerschutz.Leser(t) if huelle else t
        except DecodeError as e:
            if t.fehlend: t.vollstaendig()                 # der Fehlerschutz hat nicht gereicht
            kaputt = t.kaputte()
            if kaputt: raise DecodeError(T._kaputt_text(kaputt, t.anzahl)) from e
            raise


def innen(f, pfad: str) -> int:
    """Länge der Datei ohne Fehlerschutz."""
    return f.laenge if isinstance(f, (fehlerschutz.Leser, T.Leser)) else os.path.getsize(pfad)


def teile_von(f):
    """Der Leser der einzelnen Teile, wenn die Datei aufgeteilt ist – sonst None."""
    f = f.f if isinstance(f, fehlerschutz.Leser) else f
    return f if isinstance(f, T.Leser) else None


def schutz_von(f) -> dict:
    """Was der Fehlerschutz bisher gefunden hat: schutz (Stufe), repariert und offen (Anzahl Teile)."""
    if not isinstance(f, fehlerschutz.Leser): return dict(schutz=0, repariert=0, offen=0)
    return dict(schutz=f.stufe, repariert=f.kaputt - f.offen, offen=f.offen)


def read_header(f) -> Kopf:
    head = f.read(12)
    if len(head) < 12 or head[:4] != FILE_MAGIC:
        raise DecodeError("Das ist keine Tropfen-Datei (.trpf): Kennung „TRPF“ fehlt.")
    ver, stage, flags = head[4], head[5], head[6]
    if ver not in FILE_VERSIONS:
        raise DecodeError(f"Tropfen-Datei Version {ver} wird nicht unterstützt (neueres Tropfen nötig).")
    if ver == FILE_VERSION_ZUSATZ and stage == 3 and head[7] > Z.SATZ:
        raise DecodeError("Diese Tropfen-Datei benutzt Zusatz-Schichten, die dieses Tropfen nicht kennt (neueres Tropfen nötig).")
    if stage not in (2, 3) or flags & ~FLAG_ZLIB or (head[7] == 0 or stage != 3 if ver == FILE_VERSION_ZUSATZ else head[7] != 0):
        raise DecodeError("Tropfen-Datei: Kopf beschädigt.")
    chunk = struct.unpack(">I", head[8:12])[0]
    if not 1024 <= chunk <= (64 << 20): raise DecodeError("Tropfen-Datei: Blockgröße ungültig (Kopf beschädigt).")
    n = 24 + (24 if ver >= 2 else 0) + (56 if stage == 3 else 0)
    rest = f.read(n)
    if len(rest) != n: raise DecodeError("Tropfen-Datei: Kopf abgeschnitten.")
    n2, rest3 = rest[:24], rest[24:]
    n1 = None
    if ver >= 2: n1, rest3 = rest3[:24], rest3[24:]
    return Kopf(head + rest, ver, stage, flags, chunk, n2, n1, rest3[:32] if stage == 3 else None,
                rest3[32:56] if stage == 3 else None)


def peek_file(path: str) -> dict:
    """Kopf lesen ohne Schlüssel (Stufe, Kompression, Schichten) – für Anzeige und Vorab-Prüfung."""
    with lesen(path) as f:
        k = read_header(f)
        t = teile_von(f)
        return dict(stage=k.stage, compressed=bool(k.flags & FLAG_ZLIB), chunk=k.chunk, size=t.laenge if t else os.path.getsize(path), teile=t.anzahl if t else 0,
                    version=k.ver, s1=k.n1 is not None, zusatz=k.satz, schutz=schutz_von(f)["schutz"])


def _auf(f, kopf: Kopf, K: _Keys):
    """Eine geöffnete .trpf der Reihe nach entschlüsseln: zuerst (Metadaten, Name, Größe), danach die Klartext-Blöcke. Jeder Block ist einzeln
       geprüft; dass die Datei vollständig und unverändert ist, steht aber erst fest, wenn der Generator ohne Fehler zu Ende ist – bis dahin darf
       niemand den Inhalt an seinen Platz bringen. Danach steht in K.unterschrift, wer sie unterschrieben hat ({pk, zeit, ok}) – oder None."""
    head, stage, flags, chunk, n2 = kopf.head, kopf.stage, kopf.flags, kopf.chunk, kopf.n2
    hh = hashlib.sha512(_CTX + b"/head|" + head).digest()[:32]
    mac = hmac.new(K.k_mac, _CTX + b"/mac|" + head, hashlib.sha512) if stage == 3 else None
    maxct = chunk + chunk // 100 + 1024 + 32            # Obergrenze je Block (zlib-Puffer + Tags)

    def read_rec():
        lb = f.read(4)
        if len(lb) < 4: raise DecodeError("Tropfen-Datei ist abgeschnitten (Ende fehlt).")
        n = struct.unpack(">I", lb)[0]
        if n == 0:
            if mac: mac.update(lb)
            return None
        if n > maxct: raise DecodeError("Tropfen-Datei: Blocklänge ungültig (Datei beschädigt).")
        c = f.read(n)
        if len(c) != n: raise DecodeError("Tropfen-Datei ist abgeschnitten (Ende fehlt).")
        if mac: mac.update(lb + c)
        return c

    def open_rec(i, c, last):
        try:
            return _open_block(K, n2, i, last, c, hh)
        except CryptoError:
            if i == 0:
                if kopf.ver >= 3:                      # der S2-Schlüssel hängt auch an Master S1
                    raise DecodeError("Tropfen-Datei: Prüfung fehlgeschlagen – Master S1 oder Master S2 falsch, oder die "
                                      "Datei ist beschädigt." if stage == 2 else
                                      "Tropfen-Datei: Prüfung fehlgeschlagen – Master S1, Master S2, Master S3 oder "
                                      "Zusatzschlüssel falsch, oder die Datei ist beschädigt.") from None
                if stage == 2:
                    raise DecodeError("Tropfen-Datei: Prüfung fehlgeschlagen – Master S2 falsch, oder die Datei ist "
                                      "beschädigt.") from None
                raise DecodeError("Tropfen-Datei: Prüfung fehlgeschlagen – Master S2, Master S3 oder Zusatzschlüssel "
                                  "falsch, oder die Datei ist beschädigt.") from None
            raise DecodeError(f"Tropfen-Datei: Block {i} ist beschädigt oder verändert (Prüfsumme falsch) – "
                              "es wurde nichts gespeichert.") from None
    cur = read_rec()
    if cur is None: raise DecodeError("Tropfen-Datei: keine Metadaten (beschädigt).")
    nxt = read_rec()
    meta_raw = open_rec(0, cur, nxt is None)
    try:
        meta = json.loads(meta_raw.decode("utf-8"))
        name = os.path.basename(str(meta["name"])).strip() or "entschluesselt.bin"
        size = int(meta["size"])
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        if kopf.n1 is not None:                       # S2 (und S3) haben gepasst – also stimmt S1 nicht
            raise DecodeError("Tropfen-Datei: Master S1 falsch (S2 und S3 haben gepasst) – es wurde nichts gespeichert."
                              if stage == 3 else
                              "Tropfen-Datei: Master S1 falsch (S2 hat gepasst) – es wurde nichts gespeichert.") from None
        raise DecodeError("Tropfen-Datei: Metadaten unlesbar.") from None
    unterschrieben = meta.get("unterschrift") == 1 and K.siegel is not None
    yield meta, name, size
    i, done, cur, summe, siegel = 1, 0, nxt, hashlib.sha512(), None
    while cur is not None:
        nxt = read_rec()
        p = open_rec(i, cur, nxt is None)
        if unterschrieben and nxt is None: siegel = p; i += 1; break
        if flags & FLAG_ZLIB:
            z = zlib.decompressobj()
            try:
                p = z.decompress(p, chunk + 1)
            except zlib.error:
                raise DecodeError(f"Tropfen-Datei: Block {i} lässt sich nicht entpacken.") from None
            if z.unconsumed_tail or len(p) > chunk: raise DecodeError("Tropfen-Datei: Block zu groß (beschädigt).")
        done += len(p); i += 1
        if done > size: raise DecodeError("Tropfen-Datei: mehr Daten als angegeben (verändert).")
        if unterschrieben: summe.update(p)
        yield p
        cur = nxt
    if mac is not None:
        mac.update(struct.pack(">Q", i))
        tag = f.read(32)
        if len(tag) != 32 or not hmac.compare_digest(mac.digest()[:32], tag):
            raise DecodeError("Tropfen-Datei: Gesamtprüfung (HMAC-SHA-512) fehlgeschlagen – Datei verändert.")
    if f.read(1): raise DecodeError("Tropfen-Datei: Daten nach dem Ende (verändert oder zusammengeklebt).")
    if done != size: raise DecodeError("Tropfen-Datei: Größe stimmt nicht (abgeschnitten oder verändert).")
    if unterschrieben: K.unterschrift = siegel_pruefen(K, siegel, meta_raw, summe)


def siegel_pruefen(K: _Keys, block: bytes, meta_raw: bytes, summe) -> dict:
    """Unterschrift am Ende einer Datei prüfen (summe: hashlib-Objekt über den ganzen Klartext)."""
    if not block or len(block) != _SIEGEL_LEN or not block.startswith(SIEGEL): raise DecodeError("Tropfen-Datei: Die Unterschrift fehlt oder ist unlesbar.")
    return signatur.pruefen(block[len(SIEGEL):], signatur.DATEI, K.siegel, hashlib.sha512(meta_raw).digest() + summe.digest())


def unterzeichner(f, kopf: Kopf, K: _Keys) -> Optional[str]:
    """Öffentlicher Teil (hex) der Unterschrift im letzten Block, ohne die Datei ganz zu lesen und ohne sie zu prüfen. Die Leseposition bleibt."""
    da = f.tell(); pos, i, letzter = len(kopf.head), 0, None
    try:
        while True:
            f.seek(pos); lb = f.read(4); n = struct.unpack(">I", lb)[0] if len(lb) == 4 else 0
            if not n: break
            letzter = pos + 4, n, i; pos += 4 + n; i += 1
        if not letzter: return None
        f.seek(letzter[0]); p = _open_block(K, kopf.n2, letzter[2], True, f.read(letzter[1]), hashlib.sha512(_CTX + b"/head|" + kopf.head).digest()[:32])
        return p[len(SIEGEL) + 6:len(SIEGEL) + 38].hex() if len(p) == _SIEGEL_LEN and p.startswith(SIEGEL) else None
    except CryptoError: return None                        # beschädigt: Das meldet gleich das richtige Lesen
    finally: f.seek(da)


def _schluessel_zu(kopf: Kopf, master1, master2, master3, extra) -> _Keys:
    """Schlüssel zu einer gelesenen Datei berechnen (langsam: Argon2id + scrypt)."""
    if kopf.stage == 3 and _AES_BACKEND is None: raise RuntimeError("S3 braucht AES-256: pip install cryptography")
    resources.stage("file-kdf", "Schlüssel berechnen", (3.0 if kopf.stage == 3 else 1.5) if kopf.n1 else (2.5 if kopf.stage == 3 else 1.0))
    return _Keys(kopf.stage, master2, master3, extra, kopf.n2, kopf.salt3, kopf.n3, master1=master1, n1=kopf.n1, ver=kopf.ver, satz=kopf.satz)


def decrypt_file(src: str, out_dir: Optional[str], master2: str, master3: str = "", extra: Optional[bytes] = None,
                 dst: Optional[str] = None, extract_folder: bool = True, master1: Optional[str] = None, senke=None) -> dict:
    """Entschlüsselt src. Ziel: dst oder out_dir/<ursprünglicher Name> (gibt es ihn schon: „ (entschlüsselt)“, dann
       „ (2)“ …). Erst nach vollständiger Prüfung wird die Datei angelegt (atomar). master1: für Dateien ab Version 2
       (3.9.7) nötig. senke: Objekt mit write(Bytes) und finish(ok) statt einer Datei – so vergleicht app/stapel.py mit dem Original, ohne etwas
       zu speichern. Rückgabe: Info-dict."""
    _need_x()
    with lesen(src) as f:
        kopf = read_header(f)
        K = _schluessel_zu(kopf, master1, master2, master3, extra)
        total = innen(f, src); strom = _auf(f, kopf, K)
        meta, name, size = next(strom)
        # (3.9.7, Grok C-10) Name so, dass er hier gültig ist (Windows: Gerätenamen, Punkt/Leerzeichen am Ende) und
        # höchstens 200 UTF-8-Bytes hat – die Endung bleibt dabei erhalten
        from tropfen.core.folder import _name_fuer_hier
        from tropfen.data.fileio import name_kuerzen
        name = "".join(c if c not in '<>:"/\\|?*\0' and ord(c) >= 32 else "_" for c in name)
        name = name_kuerzen(_name_fuer_hier(name)) if name not in (".", "..") else ""
        if name in (".", "..") or not name: name = "entschluesselt.bin"
        folder_mode = bool(extract_folder and meta.get("ordner") is True and senke is None)
        if folder_mode and name.lower().endswith(".tar"): name = name[:-4] or "Ordner"
        if dst is None:
            dst = _free_name(os.path.join(out_dir or os.path.dirname(os.path.abspath(src)), name))
        resources.stage("file-dec", "Datei entschlüsseln", max(1.0, total / 60e6 * (2 if kopf.stage == 3 else 1)))
        if folder_mode:                                       # (3.9) Ordner: tar-Strom direkt entpacken
            from tropfen.core.folder import FolderSink
            tmp, out = None, FolderSink(dst)
        elif senke is not None: tmp, out = None, senke
        else:
            tmp, out = _temp_beside(dst)
        ok, done = False, 0
        try:
            for p in strom:
                out.write(p); done += len(p)
                resources.progress(done / max(size, 1), f"Datei entschlüsseln: {_size(done)} von {_size(size)}")
            ok = True
        finally:
            if tmp is None: out.finish(ok)
            else: _finish_temp(tmp, out, dst, ok)
        geschuetzt = schutz_von(f)
    geschuetzt["unterschrift"] = K.unterschrift
    if senke is not None: return dict(meta, stage=kopf.stage, version=kopf.ver, zusatz=kopf.satz, **geschuetzt)
    try:
        if "mtime" in meta: os.utime(dst, (time.time(), int(meta["mtime"])))
    except (OSError, ValueError, TypeError, OverflowError):    # (Grok C-11) unmögliche Zeit: Datei ist trotzdem gespeichert
        pass
    info = dict(meta, path=dst, stage=kopf.stage, version=kopf.ver, zusatz=kopf.satz, **geschuetzt)
    if folder_mode and out.umbenannt: info["umbenannt"] = list(out.umbenannt)
    return info


class _Weiter:
    """Klartext aus _auf als Quelle für encrypt_file. Das Ende (b"") kommt erst nach der Gesamtprüfung der alten Datei."""

    def __init__(self, strom, meta: dict, size: int):
        self.strom, self.name, self.size, self.mtime = strom, str(meta["name"]), size, int(meta.get("mtime") or 0)
        self.rest, self.summe = b"", hashlib.sha256()

    def read(self, n: int) -> bytes:
        while len(self.rest) < n:
            p = next(self.strom, None)
            if p is None: break
            self.rest = self.rest + p if self.rest else p
        aus, self.rest = self.rest[:n], self.rest[n:]
        self.summe.update(aus); return aus


class _Summe:
    """Senke, die nur den SHA-256 des Klartexts bildet."""
    def __init__(self): self.summe = hashlib.sha256()
    def write(self, b): self.summe.update(b)
    def finish(self, ok: bool): pass


def umschluesseln(src: str, dst: str, alt: tuple, neu: tuple, zusatz: int = 0, salt3: Optional[bytes] = None, unterschrift: Optional[bytes] = None) -> dict:
    """src mit den alten Schlüsseln öffnen und gleich mit den neuen nach dst schreiben – Block für Block im Arbeitsspeicher, auf die Platte kommt nie
       Klartext. alt, neu: (Master S1, S2, S3, Zusatz-Bytes|None). Name, Zeit, Art (auch Ordner), Packen und Fehlerschutz bleiben; Zusatz-Schichten
       hat die neue Datei, wenn die alte sie hatte oder zusatz gesetzt ist. Eine Unterschrift gilt nur im alten Schlüsselbund: Die eigene
       (unterschrift: ihr geheimer Teil) wird neu gesetzt, eine fremde fällt weg – dann steht ihr öffentlicher Teil in „unterschrift_weg“.
       Danach wird dst mit den neuen Schlüsseln ganz gelesen und verglichen."""
    _need_x()
    with resources.teil(0.0, 0.6):
        with lesen(src) as f:
            kopf = read_header(f)
            K = _schluessel_zu(kopf, *alt); wer = unterzeichner(f, kopf, K); eigene = bool(wer and unterschrift and signatur.oeffentlich(unterschrift).hex() == wer)
            strom = _auf(f, kopf, K); meta, _name, size = next(strom)
            quelle = _Weiter(strom, meta, size)
            mehr = {k: v for k, v in meta.items() if k not in ("name", "size", "mtime", "typ", "komprimiert")}
            info = encrypt_file(None, dst, *neu, compress=bool(kopf.flags & FLAG_ZLIB), file_type={"desc": meta.get("typ", ""), "compressible": False},
                                source=quelle, meta_extra=mehr, salt3=salt3, schutz=schutz_von(f)["schutz"], zusatz=1 if zusatz or kopf.satz else 0,
                                unterschrift=unterschrift if eigene else None)
    try:
        if K.unterschrift and not K.unterschrift["ok"]: raise DecodeError("Die Unterschrift dieser Datei stimmt nicht – sie bleibt, wie sie ist.")
        with resources.teil(0.6, 1.0):
            probe = _Summe(); decrypt_file(dst, None, neu[1], neu[2], neu[3], dst=dst, master1=neu[0], senke=probe)
        if probe.summe.digest() != quelle.summe.digest(): raise DecodeError("Die Gegenprobe ist fehlgeschlagen – die alte Datei bleibt.")
    except BaseException:
        os.remove(dst); raise
    return dict(info, unterschrift_weg=wer if wer and not eigene else None)


def _free_name(path: str) -> str:
    if not os.path.exists(path): return path
    stem, ext = os.path.splitext(path)
    cand = f"{stem} (entschlüsselt){ext}"
    n = 2
    while os.path.exists(cand):
        cand = f"{stem} ({n}){ext}"; n += 1
    return cand


def _size(n: int) -> str:
    from tropfen.data.filetypes import human_size
    return human_size(n)


def encrypt_bytes(data: bytes, name: str, master1: str, master2: str, master3: str, extra: Optional[bytes] = None,
                  file_type: Optional[dict] = None, mtime: Optional[float] = None, schutz: int = 0, zusatz: int = 0, unterschrift: Optional[bytes] = None) -> bytes:
    """Container im Speicher (für kleine Dateien, z. B. im Bild versteckt). Gleiches Format wie encrypt_file.
       (3.9.7, Grok C-27) Der Klartext bleibt im Arbeitsspeicher – vorher lag er kurz lesbar in einem Temp-Ordner (und
       nach einem Absturz für immer). mtime: Änderungszeit der Datei (ohne Angabe: jetzt)."""
    out = io.BytesIO()
    q = dict(name=os.path.basename(name) or "datei.bin", size=len(data), mtime=int(time.time() if mtime is None else mtime))
    ziel = fehlerschutz.Schreiber(out, schutz) if schutz else out
    _schreiben(lambda: ziel, lambda: io.BytesIO(data), q, master1, master2, master3, extra, None, lambda: data[:PROBE], file_type, None,
               zusatz=zusatz, unterschrift=unterschrift)
    if schutz: ziel.fertig()
    return out.getvalue()
