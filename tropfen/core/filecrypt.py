"""Krypto-Schicht: Datei-Container „.trpf“ – Dateien JEDER Größe (Bilder, PDF, Video wie AV1/MKV …) verschlüsselt
   im Datenstrom (Block für Block, wenig Arbeitsspeicher). Wie bei Nachrichten kommen IMMER zuerst S1 und S2, erst
   danach S3: Stufe 2 = S1 + S2, Stufe 3 = S1 + S2 + S3 (seit 3.9.7, Version 2; Version 1 ohne S1 wird weiter gelesen).

   Kopf (klar, aber authentisiert, siehe AAD):
       "TRPF" | Version 2 | Stufe 2/3 | Flags (Bit 0: zlib je Block) | 0 | Blockgröße u32 | Nonce S2 (24) | Nonce S1 (24)
       [Stufe 3: Salt S3 (32) | Nonce S3 (24)]                                   (Version 1: ohne Nonce S1)
   Blöcke (Block 0 = Metadaten: Name, Größe, Zeit, Typ – damit ist auch der Dateiname verschlüsselt):
       Länge u32 | Chiffrat              … am Ende Länge 0, bei Stufe 3 danach HMAC-SHA-512[0:32]
   Je Block i (AAD = SHA-512(Kopf)[0:32] | i | „letzter Block?“):
       S1:  b = Klartext ⊕ SHAKE256(„…/S1|“ | k1 | Nonce S1 | i)                 k1 aus Master S1 (Argon2id + scrypt)
            (Text-S1 arbeitet mit Wörtern und Zeichen – Binärdaten haben keine; darum hier ein Schlüsselstrom.
             Bewusst OHNE eigene Prüfsumme: ein S1-Versuch lässt sich nur prüfen, wenn S2 schon geknackt ist.)
       S2:  c = XChaCha20-Poly1305(k2, Nonce S2[0:16] | i)(b)                    k2 aus Master S2 (wie Nachrichten)
       S3:  d = c ⊕ SHAKE256(k_shake | Nonce S3 | i)
            e = XChaCha20-Poly1305(k_aead, Nonce S3[0:16] | i)(d)
            f = AES-256-CTR(k_aes, SHA-256(Nonce S3 | i)[0:16])(e)                Schlüssel aus Master S3 + Zusatz,
       HMAC über Kopf und alle Blöcke (Stufe 3) – Argon2id 320 MiB + scrypt mit Zufalls-Salt (wie S3-Nachrichten)
   Jeder Block ist einzeln geprüft (Poly1305); das „letzter Block“-Bit erkennt Abschneiden oder Anhängen, die
   Metadaten nennen die Gesamtgröße (zweite Prüfung). Ausgabe immer erst in eine temporäre Datei, die nur bei
   vollständigem Erfolg an ihren Platz kommt – ein Fehler hinterlässt nie eine halbe Datei."""
import hashlib, hmac, json, os, secrets, struct, time, zlib
from typing import Optional

from tropfen import resources
from tropfen.core.backends import _xdec, _xenc, aes256_ctr, _need_x, _AES_BACKEND
from tropfen.core.kdf import kdf_root
from tropfen.core.keys import s3_secret
from tropfen.core.primitives import _xor, hkdf_sha512
from tropfen.core.s3 import kdf_s3
from tropfen.errors import CryptoError, DecodeError

FILE_MAGIC = b"TRPF"
FILE_VERSION = 2                  # 2 (3.9.7): S1 → S2 → [S3];  1 (3.4–3.9.6): S2 → [S3] – wird weiter gelesen
FILE_VERSIONS = (1, 2)
FILE_EXT = ".trpf"
FLAG_ZLIB = 1
_CTX = b"Tropfen3.4/Datei"


def _aad(head_hash: bytes, i: int, last: bool) -> bytes:
    return head_hash + struct.pack(">QB", i, 1 if last else 0)


class _Keys:
    def __init__(self, stage: int, master2: str, master3: str, extra: Optional[bytes], n2: bytes, salt3=None, n3=None,
                 master1: Optional[str] = None, n1: Optional[bytes] = None):
        self.k1, self.n1 = None, n1
        if n1 is not None:                                 # Version 2: S1 zuerst
            if not master1: raise ValueError("Dateien: Master S1 fehlt – S1 und S2 kommen immer zuerst.")
            self.k1 = hkdf_sha512(kdf_root("S1", master1), n1, _CTX + b"/S1", 32)
        root2 = kdf_root("S2", master2)
        self.k2 = hkdf_sha512(root2, n2, _CTX + b"/S2", 32)
        self.stage = stage
        if stage == 3:
            ka, ks, kx, km = kdf_s3(s3_secret(master3, extra), salt3)
            sub = lambda k, lab, n: hkdf_sha512(k, n3, _CTX + b"/S3|" + lab, n)
            self.k_aead, self.k_shake, self.k_aes, self.k_mac = sub(ka, b"aead", 32), sub(ks, b"shake", 32), \
                sub(kx, b"aes", 32), sub(km, b"mac", 64)
            self.n3 = n3


def _s1(K: _Keys, i: int, data: bytes) -> bytes:
    """S1 für Dateien: Schlüsselstrom aus Master S1 (Version 2). Hin und zurück dasselbe."""
    if K.k1 is None or not data: return data
    return _xor(data, hashlib.shake_256(_CTX + b"/S1|" + K.k1 + K.n1 + struct.pack(">Q", i)).digest(len(data)))


def _seal_block(K: _Keys, n2: bytes, i: int, last: bool, plain: bytes, hh: bytes) -> bytes:
    c = _xenc(_s1(K, i, plain), _aad(hh, i, last), n2[:16] + struct.pack(">Q", i), K.k2)
    if K.stage == 3:
        ks = hashlib.shake_256(K.k_shake + K.n3 + struct.pack(">Q", i)).digest(len(c))
        e = _xenc(_xor(c, ks), _aad(hh, i, last), K.n3[:16] + struct.pack(">Q", i), K.k_aead)
        c = aes256_ctr(K.k_aes, hashlib.sha256(K.n3 + struct.pack(">Q", i)).digest()[:16], e)
    return c


def _open_block(K: _Keys, n2: bytes, i: int, last: bool, ct: bytes, hh: bytes) -> bytes:
    try:
        if K.stage == 3:
            e = aes256_ctr(K.k_aes, hashlib.sha256(K.n3 + struct.pack(">Q", i)).digest()[:16], ct)
            d = _xdec(e, _aad(hh, i, last), K.n3[:16] + struct.pack(">Q", i), K.k_aead)
            ct = _xor(d, hashlib.shake_256(K.k_shake + K.n3 + struct.pack(">Q", i)).digest(len(d)))
        return _s1(K, i, _xdec(ct, _aad(hh, i, last), n2[:16] + struct.pack(">Q", i), K.k2))
    except CryptoError:
        raise


def _temp_beside(path: str):
    folder = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(folder, f".{os.path.basename(path)}.{secrets.token_hex(4)}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    return tmp, os.fdopen(fd, "wb")


def _finish_temp(tmp: str, f, path: str, ok: bool):
    try:
        if ok:
            f.flush(); os.fsync(f.fileno())
        f.close()
        if ok: os.replace(tmp, path)
    finally:
        if not ok:
            try: os.remove(tmp)
            except OSError: pass


def encrypt_file(src: str, dst: str, stage: int, master2: str, master3: str = "", extra: Optional[bytes] = None,
                 compress: Optional[bool] = None, file_type: Optional[dict] = None, source=None, meta_extra: Optional[dict] = None,
                 master1: Optional[str] = None) -> dict:
    """Verschlüsselt src nach dst (atomar): S1 → S2 → [S3]. master1 ist Pflicht (S1 und S2 kommen immer zuerst).
       file_type: Ergebnis von data.filetypes.detect_file (Beschreibung und ob Kompression lohnt). compress: None =
       automatisch (nur wenn der Typ nicht ohnehin komprimiert ist und eine Probe spürbar kleiner wird).
       Rückgabe: Info-dict (Größen, Typ, Dauer)."""
    if stage not in (2, 3): raise ValueError("Dateien: „Bis Stufe“ muss 2 oder 3 sein (Stufe 2 = S1 + S2, Stufe 3 = S1 + S2 + S3).")
    if not master1: raise ValueError("Dateien: Master S1 fehlt – S1 und S2 kommen immer zuerst.")
    _need_x()
    if stage == 3 and _AES_BACKEND is None: raise RuntimeError("Stufe 3 braucht AES-256: pip install cryptography")
    # (3.9) source: Datenstrom statt Datei (z. B. ein Ordner als tar) – Objekt mit .read(n), .size, .name, .mtime
    size = source.size if source is not None else os.path.getsize(src)
    kind = file_type or {"desc": "", "compressible": True}
    if compress is None and source is not None: compress = False
    if compress is None:
        compress = kind["compressible"]
        if compress:
            with open(src, "rb") as f: probe = f.read(256 << 10)
            compress = bool(probe) and len(zlib.compress(probe, 6)) < 0.9 * len(probe)
    chunk = resources.FILE_CHUNK
    n2, n1 = os.urandom(24), os.urandom(24)
    salt3 = os.urandom(32) if stage == 3 else b""; n3 = os.urandom(24) if stage == 3 else b""
    head = FILE_MAGIC + bytes([FILE_VERSION, stage, FLAG_ZLIB if compress else 0, 0]) + struct.pack(">I", chunk) + n2 + n1 \
        + salt3 + n3
    hh = hashlib.sha512(_CTX + b"/head|" + head).digest()[:32]
    resources.stage("file-kdf", "Datei: Schlüssel ableiten", 3.0 if stage == 3 else 1.5)
    K = _Keys(stage, master2, master3, extra, n2, salt3 or None, n3 or None, master1=master1, n1=n1)
    if source is not None:
        meta = dict(name=source.name, size=size, mtime=int(source.mtime), typ=kind["desc"], komprimiert=bool(compress))
    else:
        st = os.stat(src)
        meta = dict(name=os.path.basename(src), size=size, mtime=int(st.st_mtime), typ=kind["desc"], komprimiert=bool(compress))
    if meta_extra: meta.update(meta_extra)
    mb = json.dumps(meta, ensure_ascii=False).encode("utf-8")
    mb += b" " * (-len(mb) % 64)
    if len(mb) > resources.MAX_FILE_META: raise ValueError("Datei: Metadaten zu groß.")
    resources.stage("file-enc", "Datei verschlüsseln", max(1.0, size / 60e6 * (2 if stage == 3 else 1)))
    t0 = time.monotonic()
    tmp, out = _temp_beside(dst)
    ok = False
    mac = hmac.new(K.k_mac, _CTX + b"/mac|" + head, hashlib.sha512) if stage == 3 else None
    try:
        out.write(head)

        def put(i, last, plain):
            c = _seal_block(K, n2, i, last, plain, hh)
            rec = struct.pack(">I", len(c)) + c
            out.write(rec)
            if mac: mac.update(rec)
        done = 0
        import contextlib
        with (contextlib.nullcontext(source) if source is not None else open(src, "rb")) as f:
            cur = f.read(chunk)
            put(0, not cur, mb)                               # Metadaten; „letzter“ nur bei leerer Datei
            i = 1
            while cur:
                nxt = f.read(chunk)
                put(i, not nxt, zlib.compress(cur, 6) if compress else cur)
                done += len(cur); i += 1
                resources.progress(done / max(size, 1), f"Datei verschlüsseln: {_size(done)} von {_size(size)}")
                cur = nxt
        end = struct.pack(">I", 0)
        out.write(end)
        if mac:
            mac.update(end + struct.pack(">Q", i)); out.write(mac.digest()[:32])
        ok = True
    finally:
        _finish_temp(tmp, out, dst, ok)
    return dict(meta, stage=stage, version=FILE_VERSION, out_size=os.path.getsize(dst), seconds=time.monotonic() - t0, path=dst)


class Kopf:
    """Gelesener Kopf einer .trpf-Datei."""
    def __init__(self, head, ver, stage, flags, chunk, n2, n1, salt3, n3):
        self.head, self.ver, self.stage, self.flags, self.chunk = head, ver, stage, flags, chunk
        self.n2, self.n1, self.salt3, self.n3 = n2, n1, salt3, n3


def read_header(f) -> Kopf:
    head = f.read(12)
    if len(head) < 12 or head[:4] != FILE_MAGIC:
        raise DecodeError("Das ist keine Tropfen-Datei (.trpf): Kennung „TRPF“ fehlt.")
    ver, stage, flags = head[4], head[5], head[6]
    if ver not in FILE_VERSIONS:
        raise DecodeError(f"Tropfen-Datei Version {ver} wird nicht unterstützt (neueres Tropfen nötig).")
    if stage not in (2, 3) or flags & ~FLAG_ZLIB or head[7] != 0: raise DecodeError("Tropfen-Datei: Kopf beschädigt.")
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
    with open(path, "rb") as f:
        k = read_header(f)
    return dict(stage=k.stage, compressed=bool(k.flags & FLAG_ZLIB), chunk=k.chunk, size=os.path.getsize(path),
                version=k.ver, s1=k.n1 is not None)


def decrypt_file(src: str, out_dir: Optional[str], master2: str, master3: str = "", extra: Optional[bytes] = None,
                 dst: Optional[str] = None, extract_folder: bool = True, master1: Optional[str] = None) -> dict:
    """Entschlüsselt src. Ziel: dst oder out_dir/<ursprünglicher Name> (gibt es ihn schon: „ (entschlüsselt)“, dann
       „ (2)“ …). Erst nach vollständiger Prüfung wird die Datei angelegt (atomar). master1: für Dateien ab Version 2
       (3.9.7) nötig. Rückgabe: Info-dict."""
    _need_x()
    with open(src, "rb") as f:
        kopf = read_header(f)
        head, stage, flags, chunk, n2, salt3, n3 = kopf.head, kopf.stage, kopf.flags, kopf.chunk, kopf.n2, kopf.salt3, kopf.n3
        if stage == 3 and _AES_BACKEND is None: raise RuntimeError("Stufe 3 braucht AES-256: pip install cryptography")
        hh = hashlib.sha512(_CTX + b"/head|" + head).digest()[:32]
        resources.stage("file-kdf", "Datei: Schlüssel ableiten", (3.0 if stage == 3 else 1.5) if kopf.n1 else
                        (2.5 if stage == 3 else 1.0))
        K = _Keys(stage, master2, master3, extra, n2, salt3, n3, master1=master1, n1=kopf.n1)
        mac = hmac.new(K.k_mac, _CTX + b"/mac|" + head, hashlib.sha512) if stage == 3 else None
        total = os.path.getsize(src)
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
        name = "".join(c if c not in '<>:"/\\|?*\0' and ord(c) >= 32 else "_" for c in name)[:200]
        if name in (".", "..") or not name: name = "entschluesselt.bin"
        folder_mode = bool(extract_folder and meta.get("ordner") is True)
        if folder_mode and name.lower().endswith(".tar"): name = name[:-4] or "Ordner"
        if dst is None:
            dst = _free_name(os.path.join(out_dir or os.path.dirname(os.path.abspath(src)), name))
        resources.stage("file-dec", "Datei entschlüsseln", max(1.0, total / 60e6 * (2 if stage == 3 else 1)))
        if folder_mode:                                       # (3.9) Ordner: tar-Strom direkt entpacken
            from tropfen.core.folder import FolderSink
            tmp, out = None, FolderSink(dst)
        else:
            tmp, out = _temp_beside(dst)
        ok = False
        try:
            i, done = 1, 0
            cur = nxt
            while cur is not None:
                nxt = read_rec()
                p = open_rec(i, cur, nxt is None)
                if flags & FLAG_ZLIB:
                    z = zlib.decompressobj()
                    try:
                        p = z.decompress(p, chunk + 1)
                    except zlib.error:
                        raise DecodeError(f"Tropfen-Datei: Block {i} lässt sich nicht entpacken.") from None
                    if z.unconsumed_tail or len(p) > chunk: raise DecodeError("Tropfen-Datei: Block zu groß (beschädigt).")
                out.write(p); done += len(p); i += 1
                if done > size: raise DecodeError("Tropfen-Datei: mehr Daten als angegeben (verändert).")
                resources.progress(done / max(size, 1), f"Datei entschlüsseln: {_size(done)} von {_size(size)}")
                cur = nxt
            if mac is not None:
                mac.update(struct.pack(">Q", i))
                tag = f.read(32)
                if len(tag) != 32 or not hmac.compare_digest(mac.digest()[:32], tag):
                    raise DecodeError("Tropfen-Datei: Gesamtprüfung (HMAC-SHA-512) fehlgeschlagen – Datei verändert.")
            if f.read(1): raise DecodeError("Tropfen-Datei: Daten nach dem Ende (verändert oder zusammengeklebt).")
            if done != size: raise DecodeError("Tropfen-Datei: Größe stimmt nicht (abgeschnitten oder verändert).")
            ok = True
        finally:
            if folder_mode: out.finish(ok)
            else: _finish_temp(tmp, out, dst, ok)
    try:
        if "mtime" in meta: os.utime(dst, (time.time(), int(meta["mtime"])))
    except (OSError, ValueError, TypeError):
        pass
    return dict(meta, path=dst, stage=stage, version=kopf.ver)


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


def encrypt_bytes(data: bytes, name: str, stage: int, master2: str, master3: str = "", extra: Optional[bytes] = None,
                  file_type: Optional[dict] = None, master1: Optional[str] = None) -> bytes:
    """Container im Speicher (für kleine Dateien per Funk). Gleiches Format wie encrypt_file."""
    import tempfile
    d = tempfile.mkdtemp(prefix="tropfen_")
    try:
        p = os.path.join(d, os.path.basename(name) or "datei.bin")
        with open(p, "wb") as f: f.write(data)
        q = p + FILE_EXT
        encrypt_file(p, q, stage, master2, master3, extra, file_type=file_type, master1=master1)
        with open(q, "rb") as f: return f.read()
    finally:
        for fn in os.listdir(d):
            try: os.remove(os.path.join(d, fn))
            except OSError: pass
        os.rmdir(d)
