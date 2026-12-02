# -*- coding: utf-8 -*-
"""
Tropfen 3.2 — S1 · S2 · S3 + Binär & WAV (BFSK) + Schlüsselbund

Stufen (die vollständige Dokumentation steht im Programm unter „Hilfe“ und in HELP_TEXT am Dateiende)
- S1  Verschleierung, intern vier getrennte Schritte:
        1a Lexikon (Zeichen -> Symbole)       1b Symbol-Permutation
        1c QWERTZ-Digraphen (+ Kalender)      1d Feistel (10 Runden) + Spaltentausch + Maske/Füllpaare
- S2  XChaCha20-Poly1305 mit Schlüssel pro Nachricht (Master S2 -> Argon2id -> scrypt -> HKDF -> Nonce-HKDF)
- S3  Hochsicherheit: Master S3 + Zusatzschlüssel -> Argon2id 320 MiB -> scrypt -> HKDF,
      Kaskade SHAKE256 -> XChaCha20-Poly1305 -> AES-256-CTR, HMAC-SHA-512, Salt dreifach (Auto-Korrektur)
- Schlüsselbund: Master S1/S2/S3 + Zusatzschlüssel (+ Kalender, Audio) als EINE Datei, .json oder .wav
- Liest Nachrichten aus Tropfen 2.0/2.1 (alte Stufen 4/5/6) und 3.0 sowie 3.0-Schlüsselbünde.

3.1 (nach 3.0 und der Überarbeitung „3.0-fixed“):
- Übernommen: nur noch geprüfte Bibliotheken (PyNaCl für XChaCha20, cryptography für AES), S1 schlägt hart fehl
  statt Zeichensalat anzuzeigen, größere Fehlerkorrektur (4 Flips, 45 s), Altformat-Block klar markiert.
- Repariert: Ohne jeden Schlüssel-Cache rechnete die Auto-Korrektur Argon2id/scrypt für JEDEN Versuch neu
  (1 unsichtbarer Bitfehler: 46 s und Abbruch statt 0,8 s) -> Caches gelten jetzt genau für einen Auftrag und
  werden danach geleert. s3_open(max_salt_diff=None) warf TypeError; die Salt-Schwelle 24 senkte nur die
  Korrekturfähigkeit (sie verhindert keinen „DoS“) -> 96 mit erklärter Begründung. Ungenutzter Wipe-Helfer mit
  verschlucktem Fehler entfernt. Bitfehler-Kandidaten werden gezielt erzeugt statt bis zu 367 000 Tupel zu sortieren.
  Hilfe/Installationshinweise passten nicht mehr zum Code; AES wird vorab geprüft.
- Neu: „Passphrase S3“ heißt „Master S3“, Zusatzschlüssel ist ein normales Eingabefeld (Text, hex:…, datei:…),
  Standardwerte DACHADUS / ÖLLERS55, Schlüsselbund Version 4 (3.0-Bünde werden weiter gelesen).
3.2 (Review-Fixes, Formate unverändert – 3.1-Nachrichten und -Schlüsselbünde bleiben gültig):
- Schlüsselbund: fehlende/falsch typisierte Felder werden abgelehnt, statt Master still durch „“ zu ersetzen;
  Kalender/Audio streng geprüft; Audio-Bund sucht nach einem kaputten Rahmen weiter, entpackte Größe begrenzt.
- Speichern (Schlüsselbund, WAV, Text) atomar über eine temporäre Datei, Rechte 600; Schließen während einer
  laufenden Arbeit wird abgefangen. Kein Tk-Zugriff mehr aus dem Hintergrund-Thread (WAV laden).
- WAV: Größengrenze vor dem Lesen, Chunk-Grenzen, Blockgröße, vollständige Extensible-GUID, NaN/∞ abgelehnt;
  Audio-Werte müssen endlich sein; tatsächliche Bitrate wird gemeldet. Eingaben/Dateien mit Größengrenzen.
- Auto-Suche: das 45-s-Limit gilt für die ganze Suche; Fehlermeldung benennt die plausibelste Variante richtig.
- Startanzeige pro Stufe (S2 braucht kein AES); Doku zu S2-Länge, festen S1/S2-Salts, S1-Prüfung korrigiert.
- Audio: Decodieren erkennt Stufe 2/3 selbst (vorher: falsche „Bis Stufe“ = „Länge passt zu keinem S3-Format“);
  Encodieren lehnt Einstellungen ab, die keine lesbare WAV ergeben (|f1 − f0| < bps, z. B. 2400 bps mit 750/2500 Hz);
  unlesbares Audio wird beim Laden und in der Fehlermeldung als solches benannt; gemessene Töne überschreiben die
  Felder nur noch bei deutlicher Abweichung (die Tonmessung ist nur ungefähr).
- Stärkeanzeige nur für selbst gewürfelte Werte exakt (vorher galt jeder Text im Würfel-Format als
  zufällig), hex:/datei: nicht mehr pauschal 512 Bit, gleiche S3-Texte zählen einmal, Unicode-Bonus 200 -> 30,
  „Quanten-Reserve“ erst ab 256 Bit; Schlüsselbund wird mit Rechten 600 geschrieben; Hilfe stellt klar, dass
  Prüfsumme/Fingerabdruck nur gegen Versehen schützen.
"""

import datetime, hashlib, hmac, os, sys, math, cmath, struct, array, secrets, unicodedata, itertools, string
import json, zlib, threading, time
from functools import lru_cache
from typing import List, Optional, Tuple, Callable

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    _HAS_TK = True
except ImportError:          # Kern bleibt ohne GUI benutzbar (Tests, Skripte)
    tk = ttk = filedialog = messagebox = None
    _HAS_TK = False

VERSION = "3.2"


# =====================================================================================================
# Krypto-Backends
# =====================================================================================================
class CryptoError(ValueError):
    """Authentifizierung/Entschlüsselung fehlgeschlagen (einheitlich, unabhängig vom Backend)."""


_KEYBYTES, _NPUBBYTES = 32, 24
_HAS_X = True
try:
    from nacl.bindings import (
        crypto_aead_xchacha20poly1305_ietf_encrypt as _nacl_xenc,
        crypto_aead_xchacha20poly1305_ietf_decrypt as _nacl_xdec,
    )
    from nacl.exceptions import CryptoError as _NaclCryptoError
    _X_BACKEND = "PyNaCl"

    def _xenc(msg: bytes, aad: bytes, nonce: bytes, key: bytes) -> bytes:
        return _nacl_xenc(msg, aad, nonce, key)

    def _xdec(ct: bytes, aad: bytes, nonce: bytes, key: bytes) -> bytes:
        try:
            return _nacl_xdec(ct, aad, nonce, key)
        except _NaclCryptoError:
            raise CryptoError("Authentifizierung fehlgeschlagen") from None
except (ImportError, OSError):
    # XChaCha20-Poly1305 nur aus libsodium (PyNaCl) – keine selbstgeschriebene HChaCha20-Ersatzlösung mehr.
    _HAS_X = False
    _X_BACKEND = None
    def _xenc(msg, aad, nonce, key):
        raise RuntimeError("XChaCha20-Poly1305 benötigt PyNaCl (libsodium): pip install pynacl")
    def _xdec(ct, aad, nonce, key):
        raise RuntimeError("XChaCha20-Poly1305 benötigt PyNaCl (libsodium): pip install pynacl")

_HAS_ARGON2 = True
try:
    from argon2.low_level import hash_secret_raw as _a2_raw, Type as _A2Type
    _A2_BACKEND = "argon2-cffi"

    def _argon2id_raw(pw: bytes, salt: bytes, t: int, m: int, p: int, length: int, *, secret=None, ad=None) -> bytes:
        if secret or ad:
            raise NotImplementedError("secret/ad nur im cryptography-Backend")
        return _a2_raw(pw, salt, time_cost=t, memory_cost=m, parallelism=p, hash_len=length, type=_A2Type.ID)
except (ImportError, OSError):
    try:
        from cryptography.hazmat.primitives.kdf.argon2 import Argon2id as _CA2
        _A2_BACKEND = "cryptography"

        def _argon2id_raw(pw: bytes, salt: bytes, t: int, m: int, p: int, length: int, *, secret=None, ad=None) -> bytes:
            return _CA2(salt=salt, length=length, iterations=t, lanes=p, memory_cost=m,
                        ad=ad, secret=secret).derive(pw)
    except (ImportError, OSError):
        _HAS_ARGON2 = False
        _A2_BACKEND = None




def _need_x():
    if not _HAS_X:
        raise RuntimeError("Stufe 2 und 3 brauchen XChaCha20-Poly1305 aus libsodium: pip install pynacl")


def _need_argon2():
    if not _HAS_ARGON2: raise RuntimeError("Argon2id benötigt: pip install argon2-cffi  (oder: pip install cryptography)")


# ---------- scrypt (Standardbibliothek, ersatzweise „cryptography“) ----------
if hasattr(hashlib, "scrypt"):
    _SCRYPT_BACKEND = "hashlib"

    def _scrypt(pw: bytes, salt: bytes, n: int, r: int, p: int, dklen: int) -> bytes:
        return hashlib.scrypt(pw, salt=salt, n=n, r=r, p=p, dklen=dklen, maxmem=2 * 128 * r * n * p + (32 << 20))
else:
    try:
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt as _CScrypt
        _SCRYPT_BACKEND = "cryptography"

        def _scrypt(pw: bytes, salt: bytes, n: int, r: int, p: int, dklen: int) -> bytes:
            return _CScrypt(salt=salt, length=dklen, n=n, r=r, p=p).derive(pw)
    except (ImportError, OSError):
        _SCRYPT_BACKEND = None

        def _scrypt(pw, salt, n, r, p, dklen):
            raise RuntimeError("scrypt fehlt (Python mit OpenSSL ≥ 1.1 oder: pip install cryptography)")
_HAS_SCRYPT = _SCRYPT_BACKEND is not None


# ---------- AES-256 (für die zusätzliche S3-Schicht) ----------
# AES-256-CTR nur aus „cryptography“ (OpenSSL, mit AES-NI). Eine Python-AES mit Tabellen wäre anfällig für
# Cache-Timing-Angriffe und langsam – deshalb keine Ersatzlösung.
try:
    from cryptography.hazmat.primitives.ciphers import Cipher as _Cipher, algorithms as _alg, modes as _modes
    _AES_BACKEND = "cryptography"

    def aes256_ctr(key: bytes, iv16: bytes, data: bytes) -> bytes:
        if len(key) != 32 or len(iv16) != 16:
            raise ValueError("AES-256-CTR: Schlüssel muss 32 Byte, IV 16 Byte lang sein.")
        enc = _Cipher(_alg.AES(key), _modes.CTR(iv16)).encryptor()
        return enc.update(data) + enc.finalize()
except (ImportError, OSError):
    _AES_BACKEND = None
    def aes256_ctr(key: bytes, iv16: bytes, data: bytes) -> bytes:
        raise RuntimeError("AES-256-CTR (Stufe 3) benötigt: pip install cryptography")

CRYPTO_BACKEND = (f"AEAD={_X_BACKEND or '–'}, Argon2id={_A2_BACKEND or '–'}, scrypt={_SCRYPT_BACKEND or '–'}, "
                  f"AES={_AES_BACKEND or 'MISSING'}")


# ---------- Hilfsfunktionen ----------
def sha256(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


_SECRET_CACHES = []


def _secret_cache(maxsize: int):
    """lru_cache für Werte, die aus Geheimnissen abgeleitet sind. Gilt nur für EINEN Auftrag: encode_job/decode_job
       leeren alle diese Caches am Ende (auch bei Fehlern). So wird innerhalb eines Auftrags nichts doppelt gerechnet
       (die Auto-Korrektur prüft tausende Varianten), aber nach dem Auftrag hält Tropfen keine Schlüssel mehr fest.
       Grenze: Python kann bytes/str nicht überschreiben – freigegebener Speicher wird erst später wiederverwendet."""
    def deco(fn):
        cached = lru_cache(maxsize=maxsize)(fn)
        _SECRET_CACHES.append(cached)
        return cached
    return deco


def clear_secret_caches() -> None:
    for c in _SECRET_CACHES:
        c.cache_clear()


def sha_int(s: str) -> int:
    return int.from_bytes(sha256(s.encode("utf-8")), "big")


def _xor(a: bytes, b: bytes) -> bytes:
    return (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(len(a), "big")


def hkdf_sha512(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    """HKDF nach RFC 5869 mit SHA-512 (gegen „cryptography“ geprüft)."""
    prk = hmac.new(salt, ikm, hashlib.sha512).digest()
    out = b""; t = b""; i = 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha512).digest(); out += t; i += 1
    return out[:length]


def _lp(*parts: bytes) -> bytes:
    """Längenpräfigierte Verkettung -> eindeutige Zerlegung (keine Mehrdeutigkeit zwischen Feldern)."""
    return b"".join(len(p).to_bytes(4, "big") + p for p in parts)


def nfkc(s: str) -> bytes:
    return unicodedata.normalize("NFKC", s or "").encode("utf-8")


# =====================================================================================================
# Schlüsselableitung v3:  Geheimnis -> Argon2id -> scrypt (oben drauf) -> HKDF-SHA-512
# =====================================================================================================
# Für S1/S2 (deterministisch, Master -> Wurzelschlüssel; gecacht):
KDF_ROOT_A2 = (2, 128000, 4)          # t, m (KiB = 125 MiB, +25 % gegenüber 2.x), p
KDF_ROOT_SCRYPT = (1 << 17, 8, 1)     # N, r, p  -> 128 MiB
# Für S3 (pro Nachricht mit Zufalls-Salt):
KDF_S3_A2 = (4, 327680, 4)            # 320 MiB (+25 % gegenüber 2.x)
KDF_S3_SCRYPT = (1 << 17, 8, 1)


def _argon2id(pw: bytes, salt: bytes, params, length: int = 64) -> bytes:
    _need_argon2()
    t, m, p = params
    try:
        return _argon2id_raw(pw, salt, t, m, p, length)
    except MemoryError:
        raise RuntimeError(f"Argon2id ({m // 1024} MiB) braucht mehr freien Arbeitsspeicher.") from None


def _kdf_chain(secret: bytes, salt: bytes, label: bytes, a2_params, sc_params) -> bytes:
    """Zwei unabhängige speicherharte Verfahren HINTEREINANDER: wer rät, muss pro Versuch beide rechnen."""
    if not _HAS_SCRYPT: _scrypt(b"", b"", 2, 1, 1, 1)               # wirft die passende Fehlermeldung
    a = _argon2id(_lp(label, secret), salt, a2_params, 64)
    n, r, p = sc_params
    s = _scrypt(_lp(label, a, secret), salt, n, r, p, 64)
    return hkdf_sha512(a + s, salt, b"Tropfen3/kdf|" + label, 64)


@_secret_cache(maxsize=8)
def kdf_root(stage: str, master: str) -> bytes:
    """Wurzelschlüssel (512 Bit) für S1 bzw. S2 aus dem Master. Fester, stufenspezifischer Salt (deterministisch).
       Nur innerhalb eines Auftrags zwischengespeichert (siehe _secret_cache)."""
    label = b"Tropfen3/" + stage.encode()
    return _kdf_chain(nfkc(master), sha256(label + b"/salt")[:16], label, KDF_ROOT_A2, KDF_ROOT_SCRYPT)


@_secret_cache(maxsize=8)
def kdf_s3(secret: bytes, salt: bytes) -> Tuple[bytes, bytes, bytes, bytes]:
    """S3-Schlüssel pro Nachricht: (k_aead, k_shake, k_aes, k_mac) – unabhängig per HKDF.
       Nur innerhalb eines Auftrags zwischengespeichert: Selbsttest und Auto-Korrektur rechnen Argon2id nicht neu."""
    okm = _kdf_chain(secret, salt, b"Tropfen3/S3", KDF_S3_A2, KDF_S3_SCRYPT)
    k = lambda lab, n: hkdf_sha512(okm, salt, S3_CONTEXT + b"|" + lab, n)
    return k(b"aead", 32), k(b"shake", 32), k(b"aes", 32), k(b"mac", 64)


class KeyStream:
    """Deterministischer, kryptographischer Zufallsstrom: SHAKE256(Kontext | Label | Schlüssel | Zähler).
       Ersetzt in v3 den Mersenne-Twister (der aus 624 Ausgaben vollständig rekonstruierbar ist)."""
    def __init__(self, key: bytes, label: str = ""):
        self._prefix = b"Tropfen3/KeyStream|" + _lp(label.encode("utf-8"), key)
        self._ctr = 0; self._buf = bytearray()

    def take(self, n: int) -> bytes:
        while len(self._buf) < n:
            self._buf += hashlib.shake_256(self._prefix + self._ctr.to_bytes(8, "big")).digest(272)
            self._ctr += 1
        out = bytes(self._buf[:n]); del self._buf[:n]
        return out

    def randbelow(self, n: int) -> int:
        limit = (1 << 32) - ((1 << 32) % n)          # Rejection Sampling -> exakt gleichverteilt
        while True:
            v = int.from_bytes(self.take(4), "big")
            if v < limit: return v % n

    def shuffle(self, x: list):
        for i in range(len(x) - 1, 0, -1):
            j = self.randbelow(i + 1)
            x[i], x[j] = x[j], x[i]


# =====================================================================================================
# Geheimnisse erzeugen / Stärke schätzen (keine Mindestlängen mehr – nur Hinweise)
# =====================================================================================================
GEN_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"   # 57 Zeichen, ohne I/O/l/0/1
GEN_SIZE = 5
GEN_GROUPS = {"S1": 6, "S2": 6, "S3": 9}        # ≈175 / 175 / 262 Bit


def generate_secret(groups: int) -> str:
    return "-".join("".join(secrets.choice(GEN_ALPHABET) for _ in range(GEN_SIZE)) for _ in range(groups))


def generated_bits(groups: int) -> float:
    return groups * GEN_SIZE * math.log2(len(GEN_ALPHABET))


def estimate_bits(pw: str, generated: bool = False) -> float:
    """generated=True NUR, wenn Tropfen den Wert selbst gewürfelt hat: dann exakt. Sonst grobe, eher optimistische
       Schätzung – sie kennt weder Wörterbücher noch Muster wie Geburtstage. Ein Text, der nur so AUSSIEHT wie ein
       erzeugtes Geheimnis (z. B. „AAAAA-AAAAA“), wird ganz normal geschätzt."""
    pw = unicodedata.normalize("NFKC", pw or "")
    if not pw: return 0.0
    parts = pw.split("-")
    if generated and len(parts) >= 1 and all(len(p) == GEN_SIZE and all(c in GEN_ALPHABET for c in p) for p in parts):
        return generated_bits(len(parts))
    pool = 0
    if any(c.islower() for c in pw): pool += 26
    if any(c.isupper() for c in pw): pool += 26
    if any(c.isdigit() for c in pw): pool += 10
    if any((not c.isalnum()) and ord(c) < 128 for c in pw): pool += 33
    if any(ord(c) >= 128 for c in pw): pool += 30          # Umlaute/Akzente: kleine Zusatzmenge, nicht „200 Zeichen“
    eff = len(set(pw)) + 0.5 * (len(pw) - len(set(pw)))
    eff -= 0.5 * sum(1 for a, b in zip(pw, pw[1:]) if abs(ord(a) - ord(b)) <= 1)   # „abcd“, „1111“ zählen wenig
    return max(0.0, eff) * math.log2(max(pool, 2))


def strength_text(b: float) -> Tuple[str, str]:
    """(Text, Stufe 'ok'|'warn'|'err') für die Stärkeanzeige; b = geschätzte Bit."""
    if b < 40: return f"≈{b:.0f} Bit – sehr schwach (erlaubt, aber leicht zu erraten)", "err"
    if b < 80: return f"≈{b:.0f} Bit – schwach (erlaubt)", "warn"
    if b < 128: return f"≈{b:.0f} Bit – mittel", "ok"
    if b < 256: return f"≈{b:.0f} Bit – stark", "ok"
    return f"≈{b:.0f} Bit – sehr stark (auch nach Grover noch ≥128 Bit)", "ok"


def keyfile_digest(path: str) -> bytes:
    """Zusatzschlüssel aus einer beliebigen Datei (kompatibel zur 2.x-Schlüsseldatei)."""
    h = hashlib.sha512(); h.update(b"Tropfen2.0/S6/keyfile/v1"); size = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            size += len(chunk); h.update(chunk)
    if size == 0:
        raise ValueError("Die gewählte Datei ist leer – als Zusatzschlüssel ungeeignet.")
    return h.digest()


EXTRA_PREFIX_HEX = "hex:"         # genau diese 64 Byte (zufällig erzeugt oder aus einem 3.0-Schlüsselbund)
EXTRA_PREFIX_FILE = "datei:"      # SHA-512-Wert einer Datei (kompatibel zur Schlüsseldatei aus Tropfen 2.x)


def parse_extra(text: str) -> Optional[bytes]:
    """Zusatzschlüssel-Feld -> 64 Byte, oder None wenn leer.
       „hex:…“ / „datei:…“ mit 128 Hex-Zeichen = genau diese Bytes; jeder andere Text = SHA-512(Domain | NFKC(Text))."""
    if not text: return None
    t = text.strip()
    for pre in (EXTRA_PREFIX_HEX, EXTRA_PREFIX_FILE):
        if t.lower().startswith(pre):
            body = "".join(t[len(pre):].split())
            if any(c not in string.hexdigits for c in body):
                raise ValueError(f"Zusatzschlüssel: nach „{pre}“ dürfen nur Hex-Zeichen (0–9, a–f) folgen.")
            if len(body) != 128:
                raise ValueError(f"Zusatzschlüssel: nach „{pre}“ müssen genau 128 Hex-Zeichen (64 Byte) folgen, "
                                 f"gefunden: {len(body)}.")
            return bytes.fromhex(body)
    return hashlib.sha512(b"Tropfen3/S3/zusatz|" + nfkc(text)).digest()


def extra_bits(text: str, generated: bool = False) -> Optional[float]:
    """Geschätzte Stärke des Zusatzschlüssels; None = nicht schätzbar. Ein datei:-Wert ist nur so geheim wie die
       Datei (der Hash eines öffentlichen Dokuments ist öffentlich), ein hex:-Wert nur so zufällig wie seine Quelle."""
    if not text: return 0.0
    if text.strip().lower().startswith((EXTRA_PREFIX_HEX, EXTRA_PREFIX_FILE)): return None
    return estimate_bits(text, generated)


def s3_bits(master3: str, extra_text: str, gen_master: bool = False, gen_extra: bool = False) -> Tuple[float, bool]:
    """(geschätzte Bit für Master S3 + Zusatzschlüssel, Zusatzschlüssel schätzbar?). Gleiche oder ineinander
       enthaltene Texte zählen nur einmal – sonst würde „Hund“ + „Hund“ doppelt gezählt."""
    bm = estimate_bits(master3, gen_master)
    be = extra_bits(extra_text, gen_extra)
    if be is None: return bm, False
    a, b = (unicodedata.normalize("NFKC", x or "").casefold() for x in (master3, extra_text))
    if a and b and (a in b or b in a): return max(bm, be), True
    return bm + be, True


def s3_secret(master3: str, extra: Optional[bytes]) -> bytes:
    """S3-Geheimnis = SHA-512 über (Domain | Master S3 NFKC | Zusatzschlüssel-Bytes?) – längenpräfigiert.
       (Identisch zu 3.0, wo Master S3 noch „Passphrase“ hieß – 3.0-Nachrichten bleiben lesbar.)"""
    return hashlib.sha512(b"Tropfen3/S3/secret|" + _lp(nfkc(master3), b"\x01" + extra if extra else b"\x00")).digest()


# =====================================================================================================
# QWERTZ32 (Base32 mit eigenem Alphabet, ohne Padding-Zeichen)
# =====================================================================================================
QWERTZ32_ALPHABET = "qwertzuiopasdfghjklyxcvbnm234567"
_MAP32_DEC = {ch: i for i, ch in enumerate(QWERTZ32_ALPHABET)}


def b32_qwertz_encode(data: bytes) -> str:
    n = len(data) * 8
    if n == 0: return ""
    nchars = (n + 4) // 5
    v = int.from_bytes(data, "big") << (nchars * 5 - n)       # mit Null-Bits auf volle 5er-Gruppen
    return "".join(QWERTZ32_ALPHABET[(v >> (5 * (nchars - 1 - i))) & 31] for i in range(nchars))


def _b32_values(s: str, strip_foreign: bool) -> List[int]:
    vals = []
    for ch in s:
        v = _MAP32_DEC.get(ch)
        if v is not None:
            vals.append(v)
        elif ch.isspace() or strip_foreign:
            continue
        else:
            raise ValueError(f"Ungültiges QWERTZ32-Zeichen: {ch!r}")
    return vals


def _b32_unpack(vals: List[int]) -> Tuple[bytes, int, int]:
    nbits = 5 * len(vals); nbytes = nbits // 8; rest = nbits - 8 * nbytes
    v = 0
    for x in vals: v = (v << 5) | x
    data = (v >> rest).to_bytes(nbytes, "big") if nbytes else b""
    return data, rest, v & ((1 << rest) - 1)


def b32_qwertz_decode(s: str, *, strip_foreign: bool = False) -> bytes:
    """Tolerant: überzählige Rest-Bits werden verworfen."""
    return _b32_unpack(_b32_values(s, strip_foreign))[0]


# =====================================================================================================
# 1a – Lexikon (gemeinsam für v3 und Altformat)
# =====================================================================================================
SHIFT = '⇧'
LOWER_MAP = {
    'a': '⚘', 'b': '⚱', 'c': '⚚', 'd': '⚗', 'e': '⚓', 'f': '⚿', 'g': '⚖', 'h': '⚛',
    'i': '✧', 'j': '✲', 'k': '⚑', 'l': '✶', 'm': '⚡', 'n': '✷', 'o': '⟁', 'p': '✺',
    'q': '✹', 'r': '✵', 's': '𓂀', 't': '◇', 'u': '✦', 'v': '⬤', 'w': '⬥', 'x': '⬣',
    'y': '◌', 'z': '◆'
}
EXTRA_MAP = {'ä': '🜁', 'ö': '🜄', 'ü': '🜆', 'ß': '𝔖'}
DIGIT_MAP = {'0': '⓿', '1': '①', '2': '②', '3': '③', '4': '④', '5': '⑤', '6': '⑥', '7': '⑦', '8': '⑧', '9': '⑨'}
ENCODE_LET = {**LOWER_MAP, **EXTRA_MAP}
DECODE_LET = {v: k for k, v in ENCODE_LET.items()}
DECODE_DIG = {v: k for k, v in DIGIT_MAP.items()}
LETTER_ALPHA = list(ENCODE_LET.values())
DIGIT_ALPHA = list(DIGIT_MAP.values())
QWERTZ = list("qwertzuiopasdfghjklyxcvbnm")
RESERVED_CHARS = frozenset(SHIFT) | frozenset(DECODE_LET) | frozenset(DECODE_DIG)
_ASCII_LETTERS = frozenset(string.ascii_letters)
_UPPER_SPECIAL = {'ß': 'ẞ'}          # 'ß'.upper() == 'SS' wäre nicht umkehrbar


def _upper1(c: str) -> str:
    return _UPPER_SPECIAL.get(c, c.upper())


def lex_encode(text: str) -> str:
    bad = sorted({ch for ch in text if ch in RESERVED_CHARS})
    if bad:
        raise ValueError("Der Text enthält reservierte Tropfen-Symbole, die beim Decodieren nicht von "
                         "verschlüsselten Zeichen unterscheidbar wären: " + " ".join(bad))
    out = []
    for ch in text:
        lo = ch.lower()
        if lo in ENCODE_LET:
            if ch == lo:
                out.append(ENCODE_LET[lo])
            elif ch == _upper1(lo):
                out.append(SHIFT + ENCODE_LET[lo])
            else:                       # z. B. KELVIN SIGN 'K' -> 'k': nicht exakt umkehrbar, daher unverändert
                out.append(ch)
        elif ch in DIGIT_MAP:
            out.append(DIGIT_MAP[ch])
        else:
            out.append(ch)
    return "".join(out)


def lex_decode(code: str) -> str:
    out = []; i = 0; n = len(code)
    while i < n:
        c = code[i]
        if c == SHIFT and i + 1 < n and code[i + 1] in DECODE_LET:
            out.append(_upper1(DECODE_LET[code[i + 1]])); i += 2; continue
        out.append(DECODE_LET.get(c) or DECODE_DIG.get(c) or c); i += 1
    return "".join(out)




# =====================================================================================================
# Gemeinsame Bausteine: Kalender, Integritätsfehler, Buchstabenpaare
# =====================================================================================================
_DATE_FMTS = ["%Y-%m-%d", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S",
              "%d.%m.%Y", "%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S"]


def parse_human_date(s: str) -> Optional[int]:
    """UTC-Timestamp; None bei leerem Text; ValueError bei ungültigem Text."""
    s = (s or "").strip()
    if not s: return None
    for f in _DATE_FMTS:
        try:
            dt = datetime.datetime.strptime(s, f)
            return int(dt.replace(tzinfo=datetime.timezone.utc).timestamp())
        except ValueError:
            pass
    raise ValueError(f"Datum nicht lesbar: {s!r}\nErlaubt: YYYY-MM-DD oder DD.MM.YYYY (optional HH:MM[:SS])")


def cal_day(active: bool, ts64: Optional[int]) -> int:
    """v3: fortlaufende Tagesnummer des Datums (inkl. Jahr) oder 0 = Kalender aus. Aktiv ohne Datum = Fehler."""
    if not active: return 0
    if ts64 is None:
        raise ValueError("Kalender ist aktiv, aber es ist kein Datum eingetragen.")
    return datetime.datetime.fromtimestamp(int(ts64), tz=datetime.timezone.utc).date().toordinal()


_LETTER_SYMS = frozenset(LETTER_ALPHA)


class IntegrityError(ValueError):
    """Struktur passt nicht zu Master/Datum (oder Daten beschädigt)."""


class DecodeError(ValueError):
    """Entschlüsselung fehlgeschlagen – die Meldung sagt konkret, an welcher Stelle."""


def split_letter_chunks(text: str):
    """Zerlegt in (ist_buchstabenfolge, segment); Buchstaben = nur ASCII a–z/A–Z."""
    buf = []; is_letters = None
    for ch in text:
        cur = ch in _ASCII_LETTERS
        if is_letters is None: is_letters = cur
        if cur == is_letters:
            buf.append(ch)
        else:
            yield is_letters, "".join(buf); buf = [ch]; is_letters = cur
    if buf: yield is_letters, "".join(buf)


def chunk_to_pairs(seg: str):
    """[(a, b|None, a_upper, b_upper)] – b None = einzelnes Restzeichen."""
    res = [(seg[i].lower(), seg[i + 1].lower(), seg[i].isupper(), seg[i + 1].isupper())
           for i in range(0, len(seg) - 1, 2)]
    if len(seg) % 2:
        res.append((seg[-1].lower(), None, seg[-1].isupper(), False))
    return res


def pairs_to_text(pairs) -> str:
    out = []
    for a, b, au, bu in pairs:
        out.append(a.upper() if au else a)
        if b is not None: out.append(b.upper() if bu else b)
    return "".join(out)


# =====================================================================================================
# S1 – Verschleierung, intern 1a → 1b → 1c → 1d (getrennte Schritte, gemeinsam „S1“)
# =====================================================================================================
S1_CONTEXT = b"Tropfen3/S1"
S1_FEISTEL_ROUNDS = 10            # 2.x: 8 Runden (+25 %)
S1_MIN_COLS, S1_MAX_COLS = 5, 12  # 2.x: 5..9 Spalten


class S1Keys:
    """Alle Tabellen/Schlüssel von S1 für (Wurzelschlüssel, Kalendertag). Jeder Teilschritt hat einen eigenen,
       per HKDF getrennten Schlüssel; Zufall kommt aus SHAKE256 (KeyStream), nicht aus Python-random."""
    def __init__(self, root: bytes, day: int):
        sub = lambda lab: hkdf_sha512(root, S1_CONTEXT, _lp(S1_CONTEXT, lab, str(day).encode()), 32)
        self.day = day
        # 1b – Permutation der Buchstaben- und Ziffernsymbole
        ks = KeyStream(sub(b"1b-perm"))
        L = LETTER_ALPHA[:]; ks.shuffle(L); D = DIGIT_ALPHA[:]; ks.shuffle(D)
        self.perm_enc = {**dict(zip(LETTER_ALPHA, L)), **dict(zip(DIGIT_ALPHA, D))}
        self.perm_dec = {v: k for k, v in self.perm_enc.items()}
        # 1c – Symbol -> Digraph aus (kalender-rotiertem) QWERTZ
        shift = day % 26
        self.alph = QWERTZ[shift:] + QWERTZ[:shift]
        self.L2I = {ch: i for i, ch in enumerate(self.alph)}
        digraphs = [a + b for a in self.alph for b in self.alph]
        KeyStream(sub(b"1c-digraph")).shuffle(digraphs)
        self.dig_enc = {sym: digraphs[i] for i, sym in enumerate(LETTER_ALPHA + DIGIT_ALPHA)}
        self.dig_dec = {v: k for k, v in self.dig_enc.items()}
        # 1d – Feistel-Rundenfunktionen (gleichverteilte Zufallsfunktionen Z26 -> Z26), Transposition, Maske
        kf = KeyStream(sub(b"1d-feistel"))
        self.F = tuple(tuple(kf.randbelow(26) for _ in range(26)) for _ in range(S1_FEISTEL_ROUNDS))
        self.k_trans = sub(b"1d-transpo")
        self.k_mask = sub(b"1d-mask")


@_secret_cache(maxsize=16)
def s1_keys(root: bytes, day: int) -> S1Keys:
    return S1Keys(root, day)


def _digraph_apply(code: str, enc: dict) -> str:
    out = []; i = 0; n = len(code)
    while i < n:
        c = code[i]
        if c == SHIFT and i + 1 < n and code[i + 1] in _LETTER_SYMS:
            pair = enc[code[i + 1]]
            out.append(pair[0].upper() + pair[1]); i += 2; continue
        out.append(enc.get(c, c)); i += 1
    return "".join(out)


def _digraph_revert(text: str, dec: dict, strict: bool) -> str:
    out = []; i = 0; n = len(text)
    while i < n:
        ch = text[i]
        if ch in _ASCII_LETTERS:
            if i + 1 < n and text[i + 1] in _ASCII_LETTERS:
                sym = dec.get((ch + text[i + 1]).lower())
                if sym is not None and not text[i + 1].isupper() and not (ch.isupper() and sym not in _LETTER_SYMS):
                    if ch.isupper(): out.append(SHIFT)
                    out.append(sym); i += 2; continue
            if strict:
                raise IntegrityError("1c: ungültiger Digraph")
        out.append(ch); i += 1
    return "".join(out)


def _transpo_layout(n: int, ks: KeyStream):
    cols = S1_MIN_COLS + ks.randbelow(S1_MAX_COLS - S1_MIN_COLS + 1)
    rows = (n + cols - 1) // cols
    full_cols = n % cols or cols
    perm = list(range(cols)); ks.shuffle(perm)
    heights = [rows if c < full_cols else rows - 1 for c in range(cols)]
    return cols, rows, full_cols, perm, heights


def _1d_apply(text: str, K: S1Keys) -> str:
    alph, L2I, F = K.alph, K.L2I, K.F
    out = []; ci = 0
    for is_letters, seg in split_letter_chunks(text):
        if not is_letters: out.append(seg); continue
        real = []; tail = []
        for a, b, au, bu in chunk_to_pairs(seg):
            if b is None: tail.append((a, b, au, bu)); continue
            L, R = L2I[a], L2I[b]
            for Fr in F:                                         # Feistel über Z_26
                L, R = R, (L + Fr[R]) % 26
            real.append((alph[L], alph[R], au, bu))
        n = len(real)
        if n:                                                    # Spaltentransposition – pro Abschnitt eigener Schlüssel
            cols, rows, full_cols, perm, heights = _transpo_layout(n, KeyStream(K.k_trans, f"chunk={ci}|n={n}"))
            real = [real[r * cols + c] for c in perm for r in range(heights[c])]
        ks = KeyStream(K.k_mask, f"chunk={ci}")                  # Maske + Füllpaare – pro Abschnitt neu (2.x: wiederholt!)
        expanded = []
        for a, b, au, _bu in real:
            k = 3 if ks.randbelow(2) else 2
            mA = ks.randbelow(26); mB = ks.randbelow(26)
            expanded.append((alph[(L2I[a] + mA) % 26], alph[(L2I[b] + mB) % 26], au, k == 3))
            for _ in range(1, k):
                expanded.append((alph[ks.randbelow(26)], alph[ks.randbelow(26)], False, False))
        out.append(pairs_to_text(expanded + tail)); ci += 1
    return "".join(out)


def _1d_revert(text: str, K: S1Keys, strict: bool) -> str:
    alph, L2I, F = K.alph, K.L2I, K.F
    out = []; ci = 0
    for is_letters, seg in split_letter_chunks(text):
        if not is_letters: out.append(seg); continue
        pairs = chunk_to_pairs(seg)
        ks = KeyStream(K.k_mask, f"chunk={ci}")
        rec = []; tail = []; i = 0
        while i < len(pairs):
            a, b, au, bu = pairs[i]
            if b is None: tail.append(pairs[i]); i += 1; continue
            k_ks = 3 if ks.randbelow(2) else 2
            k = 3 if bu else 2
            mA = ks.randbelow(26); mB = ks.randbelow(26)
            rec.append((alph[(L2I[a] - mA) % 26], alph[(L2I[b] - mB) % 26], au, False))
            if strict:
                fill = pairs[i + 1:i + k]
                if k != k_ks or len(fill) != k - 1 or any(p[1] is None or p[2] or p[3] for p in fill):
                    raise IntegrityError("1d: Struktur passt nicht")
            for _ in range(1, k): ks.randbelow(26); ks.randbelow(26)
            i += k
        if strict and tail:
            raise IntegrityError("1d: unerwartetes Restzeichen")
        n = len(rec)
        if n:
            cols, rows, full_cols, perm, heights = _transpo_layout(n, KeyStream(K.k_trans, f"chunk={ci}|n={n}"))
            columns = [None] * cols; pos = 0
            for c in perm:
                columns[c] = rec[pos:pos + heights[c]]; pos += heights[c]
            rec = [columns[c][r] for r in range(rows) for c in range(cols if r < rows - 1 else full_cols)]
        final = []
        for a, b, au, bu in rec:
            L, R = L2I[a], L2I[b]
            for Fr in reversed(F):
                L, R = (R - Fr[L]) % 26, L
            final.append((alph[L], alph[R], au, False))
        out.append(pairs_to_text(final + tail)); ci += 1
    return "".join(out)


def s1_encode(text: str, K: S1Keys) -> str:
    c = lex_encode(text)                                            # 1a
    c = "".join(K.perm_enc.get(ch, ch) for ch in c)                # 1b
    c = _digraph_apply(c, K.dig_enc)                               # 1c
    return _1d_apply(c, K)                                         # 1d


def s1_decode(code: str, K: S1Keys, *, strict: bool = False) -> str:
    """strict=True: jede deterministische Eigenschaft wird geprüft -> IntegrityError bei falschem Master/Datum."""
    c = _1d_revert(code, K, strict)
    c = _digraph_revert(c, K.dig_dec, strict)
    c = "".join(K.perm_dec.get(ch, ch) for ch in c)
    return lex_decode(c)


# =====================================================================================================
# S2 – XChaCha20-Poly1305, Schlüssel pro Nachricht
# =====================================================================================================
# Wurzel = kdf_root("S2", Master)  (Argon2id 125 MiB -> scrypt 128 MiB -> HKDF; gecacht)
# Nachrichtenschlüssel = HKDF-SHA-512(Wurzel, Salt = Nonce)   -> jede Nachricht hat ihren eigenen Schlüssel
# Ausgabe = QWERTZ32( Nonce(24) | XChaCha20-Poly1305( 03 | pad_len | pad | S1-Text , AAD = Kontext ) )
S2_CONTEXT = b"Tropfen3/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)"
S2_PAD_MIN, S2_PAD_MAX = 8, 64


def _s2_msg_key(root2: bytes, nonce: bytes) -> bytes:
    return hkdf_sha512(root2, nonce, S2_CONTEXT + b"|msg", 32)


def s2_seal(c1: str, root2: bytes) -> bytes:
    _need_x()
    nonce = secrets.token_bytes(_NPUBBYTES)
    pad = S2_PAD_MIN + secrets.randbelow(S2_PAD_MAX - S2_PAD_MIN + 1)
    payload = bytes([3, pad]) + secrets.token_bytes(pad) + c1.encode("utf-8")
    return nonce + _xenc(payload, S2_CONTEXT, nonce, _s2_msg_key(root2, nonce))


def s2_open(raw: bytes, root2: bytes) -> str:
    """Wirft CryptoError (falscher Master S2 / beschädigt) oder DecodeError (Format)."""
    _need_x()
    if len(raw) < _NPUBBYTES + 16 + 2: raise CryptoError("S2: zu kurz")
    nonce = raw[:_NPUBBYTES]
    msg = _xdec(raw[_NPUBBYTES:], S2_CONTEXT, nonce, _s2_msg_key(root2, nonce))
    if msg[0] != 3 or len(msg) < 2 + msg[1]: raise DecodeError("S2: unbekanntes Innenformat")
    return msg[2 + msg[1]:].decode("utf-8")


# =====================================================================================================
# S3 – Hochsicherheit (Kaskade aus drei Chiffren-Familien)
# =====================================================================================================
# Geheimnis  = s3_secret(Master S3, Zusatzschlüssel)
# Schlüssel  = kdf_s3(Geheimnis, Salt 32 B zufällig): Argon2id 320 MiB -> scrypt 128 MiB -> HKDF -> 4 Teilschlüssel
# Klartext   = "T3" | Länge(4) | S2-Bytes | Nullen bis Vielfaches von 256 B
# Schicht 1  = XOR SHAKE256(k_shake | Nonce)                     Keccak / SHA-3     (Schwamm-Konstruktion)
# Schicht 2  = XChaCha20-Poly1305(k_aead, Nonce, AAD=Kontext|Salt) ChaCha            (ARX)
# Schicht 3  = AES-256-CTR(k_aes, IV = Nonce[0:16])               AES / Rijndael     (SPN)  – NEU „oben drauf“
# Tag        = HMAC-SHA-512(k_mac, Kontext|Salt|Nonce|Chiffre)[0:32]   (zweiter MAC + Key-Commitment)
# Ausgabe    = QWERTZ32( Salt | Salt | Salt | Nonce | Tag | Chiffre )
# Der Salt steht dreimal da: Bitfehler darin werden per Mehrheitsentscheid behoben, ohne Argon2 neu zu rechnen.
S3_CONTEXT = (b"Tropfen3/S3|Argon2id(t=4,m=320MiB,p=4)+scrypt(N=2^17,r=8)|HKDF-SHA512|"
              b"SHAKE256>XChaCha20-Poly1305>AES-256-CTR|HMAC-SHA512-256")
S3_SALT_LEN, S3_SALT_COPIES, S3_TAG_LEN, S3_BUCKET = 32, 3, 32, 256
# Summe der abweichenden Bits über die drei Kopienpaare. Zufälliger Müll liegt bei ≈384 (±15), ein echter S3-Text
# mit k gestörten Salt-Bits bei 2·k. 96 trennt beides sicher und erlaubt ≈48 gestörte Salt-Bits.
# Hinweis: Keine Schwelle verhindert, dass dasselbe Bit in zwei Kopien kippt (Abweichung nur 2) – dann wählt die
# Mehrheit falsch und der HMAC schlägt fehl. Pro Nachricht einmal Argon2id ist bei passwortbasierter
# Verschlüsselung unvermeidbar; die Auto-Suche begrenzt die Zahl verschiedener Salts (DecodeContext).
S3_SALT_DIFF_MAX = 96
_S3_HEAD = S3_SALT_LEN * S3_SALT_COPIES + _NPUBBYTES + S3_TAG_LEN          # 152


def _majority3(a: bytes, b: bytes, c: bytes) -> bytes:
    x, y, z = (int.from_bytes(v, "big") for v in (a, b, c))
    return ((x & y) | (x & z) | (y & z)).to_bytes(len(a), "big")


def s3_format(raw_len: int) -> Optional[int]:
    """3 = Tropfen 3.0, 1/2 = Altformat (2.0/2.1), None = keine passende Länge."""
    if raw_len >= _S3_HEAD + 16 + S3_BUCKET and (raw_len - _S3_HEAD - 16) % S3_BUCKET == 0: return 3
    return alt_s6_format(raw_len)


def s3_salt(raw: bytes) -> Tuple[bytes, int]:
    """(Mehrheits-Salt, Anzahl abweichender Bits zwischen den Kopien)."""
    L = S3_SALT_LEN
    a, b, c = raw[:L], raw[L:2 * L], raw[2 * L:3 * L]
    diff = sum(bin(int.from_bytes(_xor(u, v), "big")).count("1") for u, v in ((a, b), (a, c), (b, c)))
    return _majority3(a, b, c), diff


def _s3_stream(k_shake: bytes, nonce: bytes, n: int) -> bytes:
    return hashlib.shake_256(b"Tropfen3/S3/shake|" + k_shake + nonce).digest(n)


def s3_seal(inner: bytes, secret: bytes) -> bytes:
    _need_x()
    salt = secrets.token_bytes(S3_SALT_LEN); nonce = secrets.token_bytes(_NPUBBYTES)
    k_aead, k_shake, k_aes, k_mac = kdf_s3(secret, salt)
    body = b"T3" + len(inner).to_bytes(4, "big") + inner
    body += b"\x00" * ((-len(body)) % S3_BUCKET)
    c1 = _xor(body, _s3_stream(k_shake, nonce, len(body)))
    c2 = _xenc(c1, S3_CONTEXT + salt, nonce, k_aead)
    c3 = aes256_ctr(k_aes, nonce[:16], c2)
    tag = hmac.new(k_mac, S3_CONTEXT + salt + nonce + c3, hashlib.sha512).digest()[:S3_TAG_LEN]
    raw = salt * S3_SALT_COPIES + nonce + tag + c3
    if s3_open(raw, secret) != inner:                    # Selbsttest – kdf_s3 kommt aus dem Auftrags-Cache
        raise RuntimeError("S3: interner Selbsttest fehlgeschlagen.")
    return raw


def s3_open(raw: bytes, secret: bytes, *, max_salt_diff: Optional[int] = S3_SALT_DIFF_MAX) -> bytes:
    """Nur Format 3. Wirft DecodeError mit konkreter Ursache. Weichen die drei Salt-Kopien um mehr als
       max_salt_diff Bits ab, ist es kein S3-Text: Abbruch VOR Argon2id. None = keine Prüfung."""
    _need_x()
    if s3_format(len(raw)) != 3:
        raise DecodeError("S3: Die Länge passt zu keinem S3-Text (falsche Stufe gewählt oder Daten unvollständig).")
    salt, diff = s3_salt(raw)
    if max_salt_diff is not None and diff > max_salt_diff:
        raise DecodeError("S3: Salt-Kopien widersprechen sich (kein S3-Text oder stark beschädigt).")
    p = S3_SALT_LEN * S3_SALT_COPIES
    nonce, tag, c3 = raw[p:p + _NPUBBYTES], raw[p + _NPUBBYTES:_S3_HEAD], raw[_S3_HEAD:]
    k_aead, k_shake, k_aes, k_mac = kdf_s3(secret, salt)
    exp = hmac.new(k_mac, S3_CONTEXT + salt + nonce + c3, hashlib.sha512).digest()[:S3_TAG_LEN]
    if not hmac.compare_digest(exp, tag):
        raise DecodeError("S3: Prüfsumme (HMAC-SHA-512) passt nicht – Master S3 oder Zusatzschlüssel falsch, "
                          "oder der Text wurde verändert/beschädigt.")
    try:
        c1 = _xdec(aes256_ctr(k_aes, nonce[:16], c3), S3_CONTEXT + salt, nonce, k_aead)
    except CryptoError:
        raise DecodeError("S3: HMAC stimmt, aber Poly1305 nicht – Daten gezielt manipuliert?") from None
    body = _xor(c1, _s3_stream(k_shake, nonce, len(c1)))
    n = int.from_bytes(body[2:6], "big")
    if body[:2] != b"T3" or 6 + n > len(body) or any(body[6 + n:]):
        raise DecodeError("S3: Innenformat ungültig.")
    return body[6:6 + n]


# =====================================================================================================
# ALTFORMAT Tropfen 2.0 / 2.1 – NUR LESEN, VOM NEUEN CODE GETRENNT
#   alte Stufe 4 (S1–S4) -> heute S1, alte Stufe 5 -> heute S2, alte Stufe 6 (v1/v2) -> heute S3.
#   Unveränderter, getesteter 2.1-Code (bit-identisch zu 2.0); er wird nur zum Entschlüsseln alter Nachrichten
#   benutzt und automatisch gewählt, wenn das neue Format nicht passt. Neue Nachrichten entstehen nie in diesem Format.
#   ACHTUNG: enthält den Mersenne-Twister (aus 624 Ausgaben vollständig rekonstruierbar) und ältere Argon2-Werte.
#   Wird NIE zum Verschlüsseln benutzt – nur, um alte Nachrichten weiter lesen zu können.
# =====================================================================================================
@_secret_cache(maxsize=16)
def alt_kdf_argon2(secret: bytes, salt: bytes, length: int,
               time_cost: int = 2, memory_cost: int = 102400, parallelism: int = 8) -> bytes:
    """Altformat: Argon2id der alten Stufen 1–5 (feste Salts, deterministisch, gecacht)."""
    if not _HAS_ARGON2:
        raise RuntimeError("Argon2id benötigt: pip install argon2-cffi")
    return _argon2id_raw(secret, salt, time_cost, memory_cost, parallelism, length)


@_secret_cache(maxsize=64)
def _alt_mt_initial_state(seed: int) -> tuple:
    """Exakt init_by_array() aus CPython (_randommodule.c) mit den 32-Bit-Wörtern von abs(seed)."""
    n = abs(seed)
    key = []
    while n:
        key.append(n & 0xFFFFFFFF); n >>= 32
    if not key:
        key = [0]
    mt = [0] * 624
    mt[0] = 19650218
    for i in range(1, 624):
        mt[i] = (1812433253 * (mt[i - 1] ^ (mt[i - 1] >> 30)) + i) & 0xFFFFFFFF
    i, j = 1, 0
    for _ in range(max(624, len(key))):
        mt[i] = ((mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525)) + key[j] + j) & 0xFFFFFFFF
        i += 1; j += 1
        if i >= 624: mt[0] = mt[623]; i = 1
        if j >= len(key): j = 0
    for _ in range(623):
        mt[i] = ((mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941)) - i) & 0xFFFFFFFF
        i += 1
        if i >= 624: mt[0] = mt[623]; i = 1
    mt[0] = 0x80000000
    return tuple(mt)


@_secret_cache(maxsize=64)
def _alt_mt_first_block(seed: int) -> tuple:
    mt = list(_alt_mt_initial_state(seed)); AltDetRandom._twist_list(mt)
    return tuple(mt)


class AltDetRandom:
    """Mersenne-Twister wie random.Random(seed:int) – random(), randrange(n), randint(a,b), shuffle()
    liefern dieselben Werte (per Test gegen random.Random geprüft), hängen aber nicht von der Python-Version ab.
    NICHT kryptographisch – wird nur für die (kompatiblen) Tabellen von S2–S4 benutzt."""
    __slots__ = ("mt", "idx")

    def __init__(self, seed: int):
        self.mt = list(_alt_mt_first_block(seed)); self.idx = 0      # erster Block vorberechnet & gecacht

    @staticmethod
    def _twist_list(mt: list):
        for k in range(624):
            y = (mt[k] & 0x80000000) | (mt[(k + 1) % 624] & 0x7FFFFFFF)
            mt[k] = mt[(k + 397) % 624] ^ (y >> 1) ^ (0x9908B0DF if y & 1 else 0)

    def _twist(self):
        self._twist_list(self.mt); self.idx = 0

    def _u32(self) -> int:
        if self.idx >= 624: self._twist()
        y = self.mt[self.idx]; self.idx += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9D2C5680
        y ^= (y << 15) & 0xEFC60000
        return y ^ (y >> 18)

    def random(self) -> float:
        a = self._u32() >> 5; b = self._u32() >> 6
        return (a * 67108864.0 + b) * (1.0 / 9007199254740992.0)

    def _randbelow(self, n: int) -> int:
        k = n.bit_length()
        if not 0 < k <= 32: raise ValueError("AltDetRandom: n außerhalb 1..2^32")
        r = self._u32() >> (32 - k)
        while r >= n:
            r = self._u32() >> (32 - k)
        return r

    def randrange(self, n: int) -> int:
        return self._randbelow(n)

    def randint(self, a: int, b: int) -> int:
        return a + self._randbelow(b - a + 1)

    def shuffle(self, x: list):
        for i in range(len(x) - 1, 0, -1):
            j = self._randbelow(i + 1)
            x[i], x[j] = x[j], x[i]


GERMAN_LOWER = "abcdefghijklmnopqrstuvwxyzäöüß"


GERMAN_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ"


HIRAGANA = "ぁあぃいぅうぇえぉおかがきぎくぐけげこごさざしじすずせぜそぞただちぢつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもゃやゅゆょよらりるれろわをん"


KATAKANA = "ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロワヲン"


RUS_LOWER = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"


RUS_UPPER = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"


MANDARIN_COMMON = ("的一是在不了有和人这中大为上个国我以要他时来用们生到作地于出就分"
                   "对成会可主年动同工也能下过子说产种面而方后多定行学法所民得经十三之进等部度家电力"
                   "里如水化高自二理起小物现实加量都两体制机当使点从业本去把性好应开它合还因由其些然前外天"
                   "政四日那社义事平形相全表间样与关各重新线内数正心反你明看原又么利比或但质气第向道命此变条"
                   "只没结解问意建月公无系军很情者最立代想已通并提直题党程展五果料象员革位入常文总次品式活设及管特件")


HEBREW = "אבגדהוזחטיכךלמםנןסעפףצץקרשת"


DEVANAGARI = "अआइईउऊऋएऐओऔकखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह"


ARABIC = "ابتثجحخدذرزسشصضطظعغفقكلمنهوي"


def _uniq(x: str) -> str:
    return "".join(dict.fromkeys(x))


POOL_DE = GERMAN_LOWER + GERMAN_UPPER


POOL_JP = HIRAGANA + KATAKANA


POOL_RU = RUS_LOWER + RUS_UPPER


POOL_ZH = _uniq(MANDARIN_COMMON)


POOL_HE = HEBREW


POOL_HI = DEVANAGARI


POOL_AR = ARABIC


POOL_ALL_S14 = POOL_DE + POOL_JP + POOL_RU + POOL_ZH


POOL_ALL_S5 = POOL_DE + POOL_JP + POOL_RU + POOL_ZH + POOL_HE + POOL_HI + POOL_AR


def alt_seed_blocks_s14(s: str) -> int: return max(1, len(s) // 6)             # S1–S4: 256 Zeichen je 6


def alt_seed_len_s5(master_len: int) -> int: return max(1, master_len) * 64     # S5: 64 Zeichen je 1


class _AltHashStream:
    """Deterministischer Zufallsstrom aus SHA-256(seed || zähler)."""
    def __init__(self, seed: bytes):
        self.seed = seed; self.ctr = 0; self.buf = bytearray()

    def _bytes(self, n: int) -> bytes:
        while len(self.buf) < n:
            self.buf += hashlib.sha256(self.seed + self.ctr.to_bytes(8, "big")).digest()
            self.ctr += 1
        out = bytes(self.buf[:n]); del self.buf[:n]
        return out

    def randbelow(self, n: int) -> int:
        limit = (1 << 32) - ((1 << 32) % n)          # Rejection Sampling -> kein Modulo-Bias
        while True:
            v = int.from_bytes(self._bytes(4), "big")
            if v < limit: return v % n

    def shuffle(self, lst: list):
        for i in range(len(lst) - 1, 0, -1):
            j = self.randbelow(i + 1)
            lst[i], lst[j] = lst[j], lst[i]


def alt_derive_long_seed_generic(master: str, label: str, length: int, pool_all: str,
                             guarantees: List[tuple]) -> str:
    rnd = _AltHashStream(alt_kdf_argon2((label + "|" + master).encode("utf-8"), b"seed-rng", 64))
    pick = lambda pool, k: [pool[rnd.randbelow(len(pool))] for _ in range(max(0, k))]
    full = []
    for pool, k_each in guarantees:
        full += pick(pool, k_each)
    full += pick(pool_all, length - len(full))
    rnd.shuffle(full)
    return "".join(full)


def alt_derive_long_seed_s14(master: str, label: str) -> str:
    blocks = alt_seed_blocks_s14(master)
    g = 24 * blocks
    return alt_derive_long_seed_generic(master, label, 256 * blocks, POOL_ALL_S14,
                                    [(POOL_DE, g), (POOL_JP, g), (POOL_RU, g), (POOL_ZH, g)])


def alt_derive_long_seed_s5(master_s5: str, label: str) -> str:
    length = alt_seed_len_s5(len(master_s5))
    k = max(1, length // 14)
    return alt_derive_long_seed_generic(master_s5, label, length, POOL_ALL_S5,
                                    [(p, k) for p in (POOL_DE, POOL_JP, POOL_RU, POOL_ZH, POOL_HE, POOL_HI, POOL_AR)])


def alt_derive_s14_seeds(master4: str) -> Tuple[str, str, str]:
    if not master4:
        raise ValueError("Master S1–S4 darf nicht leer sein.")
    return tuple(alt_derive_long_seed_s14(master4, lab) for lab in ("S2-seed", "S3-seed", "S4-seed"))


def alt_derive_s5_seed(master5: str) -> str:
    if not master5:
        raise ValueError("Master S5 darf nicht leer sein.")
    return alt_derive_long_seed_s5(master5, "S5-seed")


@_secret_cache(maxsize=8)
def alt_s2_tables(seed: str):
    rnd = AltDetRandom(sha_int("S2|" + seed))
    L = LETTER_ALPHA[:]; rnd.shuffle(L)
    D = DIGIT_ALPHA[:]; rnd.shuffle(D)
    enc = {**dict(zip(LETTER_ALPHA, L)), **dict(zip(DIGIT_ALPHA, D))}
    dec = {v: k for k, v in enc.items()}
    return enc, dec


def alt_s2_revert(code: str, seed: str) -> str:
    dec = alt_s2_tables(seed)[1]
    return "".join(dec.get(c, c) for c in code)


def alt_cal_doy(active: bool, ts64: Optional[int]) -> int:
    """Tag im Jahr (1..366) oder 0, wenn der Kalender aus ist. Aktiv ohne Datum = Fehler (kein „heute“-Raten)."""
    if not active: return 0
    if ts64 is None:
        raise ValueError("Kalender ist aktiv, aber es ist kein Datum eingetragen.")
    return datetime.datetime.fromtimestamp(int(ts64), tz=datetime.timezone.utc).timetuple().tm_yday


def alt_rotated_qwertz(active: bool, ts64: Optional[int]) -> List[str]:
    shift = alt_cal_doy(active, ts64) % 26
    return QWERTZ[shift:] + QWERTZ[:shift]


@_secret_cache(maxsize=16)
def _alt_s3_tables_doy(seed3: str, doy: int):
    shift = doy % 26
    letters = QWERTZ[shift:] + QWERTZ[:shift]
    digraphs = [a + b for a in letters for b in letters]
    AltDetRandom(sha_int("S3|" + seed3)).shuffle(digraphs)
    enc = {sym: digraphs[i] for i, sym in enumerate(LETTER_ALPHA + DIGIT_ALPHA)}
    return enc, {v: k for k, v in enc.items()}


def alt_s3_tables(seed3: str, active: bool, ts64: Optional[int]):
    return _alt_s3_tables_doy(seed3, alt_cal_doy(active, ts64))


def alt_s3_revert(text: str, seed3: str, active: bool, ts64: Optional[int], *, strict: bool = False) -> str:
    """strict=True: jede Buchstabenfolge muss vollständig aus gültigen Digraphen bestehen (sonst IntegrityError)."""
    _, dec = alt_s3_tables(seed3, active, ts64)
    out = []; i = 0; n = len(text)
    while i < n:
        ch = text[i]
        if ch in _ASCII_LETTERS:
            if i + 1 < n and text[i + 1] in _ASCII_LETTERS:
                sym = dec.get((ch + text[i + 1]).lower())
                if sym is not None and not text[i + 1].isupper() and not (ch.isupper() and sym not in _LETTER_SYMS):
                    if ch.isupper(): out.append(SHIFT)
                    out.append(sym); i += 2; continue
            if strict:
                raise IntegrityError("S3: ungültiger Digraph")
        out.append(ch); i += 1
    return "".join(out)


@_secret_cache(maxsize=8)
def _alt_s4_round_table(seed4: str) -> tuple:
    """F[r][R] = SHA-256(f"{R}|{c_r}")[0] mod 26 mit c_r = sha_int("S4A|A|seed4|r") – einmal statt pro Paar."""
    tab = []
    for r in range(8):
        c = sha_int(f"S4A|A|{seed4}|{r}")
        tab.append(tuple(sha256(f"{R}|{c}".encode("utf-8"))[0] % 26 for R in range(26)))
    return tuple(tab)


def _alt_s4_transpo_layout(n: int, seed4: str, doy: int):
    rnd = AltDetRandom(sha_int(f"S4B|B|{seed4}|n={n}|doy={doy}"))
    cols = 5 + rnd.randint(0, 4)
    rows = (n + cols - 1) // cols
    full_cols = n % cols or cols
    perm = list(range(cols)); rnd.shuffle(perm)
    heights = [rows if c < full_cols else rows - 1 for c in range(cols)]
    return cols, rows, full_cols, perm, heights


def _alt_s4_untranspose(real: list, seed4: str, doy: int) -> list:
    n = len(real)
    cols, rows, full_cols, perm, heights = _alt_s4_transpo_layout(n, seed4, doy)
    columns = [None] * cols; pos = 0
    for c in perm:
        columns[c] = real[pos:pos + heights[c]]; pos += heights[c]
    return [columns[c][r] for r in range(rows) for c in range(cols if r < rows - 1 else full_cols)]


def alt_s4_revert(text: str, seed4: str, active: bool, ts64: Optional[int], *, strict: bool = False) -> str:
    """strict=True prüft alle Merkmale, die der Encoder deterministisch erzeugt (Füllpaar-Anzahl, Großschreibung
       der Füllpaare, kein Restzeichen) -> falscher Master/Datum fällt fast immer auf (IntegrityError)."""
    if not text: return text
    alph = alt_rotated_qwertz(active, ts64)
    L2I = {ch: i for i, ch in enumerate(alph)}
    doy = alt_cal_doy(active, ts64)
    F = _alt_s4_round_table(seed4)
    out_chunks = []
    for is_letters, seg in split_letter_chunks(text):
        if not is_letters: out_chunks.append(seg); continue
        pairs = chunk_to_pairs(seg)
        rndC = AltDetRandom(sha_int(f"S4C|C|{seed4}|doy={doy}"))
        rec = []; tail = []; i = 0
        while i < len(pairs):
            a, b, au, bu = pairs[i]
            if b is None: tail.append(pairs[i]); i += 1; continue
            k_rnd = 3 if rndC.random() >= 0.5 else 2
            k = 3 if bu else 2
            mA = rndC.randrange(26); mB = rndC.randrange(26)
            rec.append((alph[(L2I[a] - mA) % 26], alph[(L2I[b] - mB) % 26], au, False))
            if strict:
                fill = pairs[i + 1:i + k]
                if k != k_rnd or len(fill) != k - 1 or any(p[1] is None or p[2] or p[3] for p in fill):
                    raise IntegrityError("S4: Struktur passt nicht")
            for _ in range(1, k): rndC.randrange(26); rndC.randrange(26)
            i += k
        if strict and tail:
            raise IntegrityError("S4: unerwartetes Restzeichen")
        if rec:
            rec = _alt_s4_untranspose(rec, seed4, doy)
        final = []
        for a, b, au, bu in rec:
            L, R = L2I[a], L2I[b]
            for r in range(7, -1, -1):
                L, R = (R - F[r][L]) % 26, L
            final.append((alph[L], alph[R], au, False))
        out_chunks.append(pairs_to_text(final + tail))
    return "".join(out_chunks)


def alt_s5_key(long_seed5: str) -> bytes:
    return alt_kdf_argon2(long_seed5.encode("utf-8"), b"xchacha-key-s5", _KEYBYTES)


def alt_s5_unpack(p: bytes) -> bytes:
    if len(p) < 2: raise ValueError("S5-Payload zu kurz")
    if p[0] != 1: raise ValueError("S5-Version unbekannt")
    if len(p) < 2 + p[1]: raise ValueError("S5-Padding fehlerhaft")
    return p[2 + p[1]:]


ALT_S6V1_CONTEXT = b"Tropfen2.0/S6/v1"


ALT_S6V1_SALT_LEN = 16


ALT_S6V1_COMMIT_LEN = 16


_ALT_S6V1_HEAD = ALT_S6V1_SALT_LEN + _NPUBBYTES + ALT_S6V1_COMMIT_LEN       # 56


ALT_S6V2_CONTEXT = (b"Tropfen2.1/S6/v2|Argon2id;t=4;m=262144;p=4|HKDF-SHA512|"
              b"SHAKE256+XChaCha20-Poly1305|HMAC-SHA512-256")


ALT_S6V2_SALT_LEN = 32


ALT_S6V2_TAG_LEN = 32


_ALT_S6V2_HEAD = ALT_S6V2_SALT_LEN + _NPUBBYTES + ALT_S6V2_TAG_LEN                 # 88


ALT_S6_BUCKET = 256


def alt_s6_secret(passphrase: str, keyfile_digest: Optional[bytes]) -> bytes:
    pw = unicodedata.normalize("NFKC", passphrase).encode("utf-8")
    h = hashlib.sha512()
    h.update(b"Tropfen2.0/S6/composite/v1")
    h.update(len(pw).to_bytes(4, "big")); h.update(pw)
    if keyfile_digest: h.update(b"\x01"); h.update(keyfile_digest)
    else: h.update(b"\x00")
    return h.digest()


def _alt_s6v2_keys(secret: bytes, salt: bytes) -> Tuple[bytes, bytes, bytes]:
    okm = _alt_s6_argon(secret, salt)
    k = lambda label, n: hkdf_sha512(okm, ALT_S6V2_CONTEXT, ALT_S6V2_CONTEXT + b"|" + label, n)
    return k(b"aead", 32), k(b"stream", 32), k(b"mac", 64)


def _alt_s6v2_stream(k_stream: bytes, nonce: bytes, n: int) -> bytes:
    return hashlib.shake_256(b"Tropfen2.1/S6/v2/shake-stream|" + k_stream + nonce).digest(n)


def _alt_s6v2_open(raw: bytes, keys) -> bytes:
    """Liefert die inneren S5-Bytes oder wirft (ohne Details)."""
    k_aead, k_stream, k_mac = keys
    salt = raw[:ALT_S6V2_SALT_LEN]; nonce = raw[ALT_S6V2_SALT_LEN:ALT_S6V2_SALT_LEN + _NPUBBYTES]
    tag = raw[ALT_S6V2_SALT_LEN + _NPUBBYTES:_ALT_S6V2_HEAD]; ct = raw[_ALT_S6V2_HEAD:]
    exp = hmac.new(k_mac, ALT_S6V2_CONTEXT + salt + nonce + ct, hashlib.sha512).digest()[:ALT_S6V2_TAG_LEN]
    if not hmac.compare_digest(exp, tag): raise ValueError
    c1 = _xdec(ct, ALT_S6V2_CONTEXT + salt, nonce, k_aead)
    body = _xor(c1, _alt_s6v2_stream(k_stream, nonce, len(c1)))
    if len(body) % ALT_S6_BUCKET or body[:2] != b"\x06\x02": raise ValueError
    n = int.from_bytes(body[2:6], "big")
    if 6 + n > len(body) or any(body[6 + n:]): raise ValueError
    return body[6:6 + n]


def _alt_s6v1_open(raw: bytes, secret: bytes) -> bytes:
    salt = raw[:ALT_S6V1_SALT_LEN]; nonce = raw[ALT_S6V1_SALT_LEN:ALT_S6V1_SALT_LEN + _NPUBBYTES]
    commit = raw[ALT_S6V1_SALT_LEN + _NPUBBYTES:_ALT_S6V1_HEAD]; ct = raw[_ALT_S6V1_HEAD:]
    okm = _alt_s6_argon(secret, salt)
    k_enc = hmac.new(okm, ALT_S6V1_CONTEXT + b"/enc", hashlib.sha512).digest()[:32]
    k_com = hmac.new(okm, ALT_S6V1_CONTEXT + b"/commit", hashlib.sha512).digest()
    try:
        exp = hmac.new(k_com, salt + nonce + ct, hashlib.sha256).digest()[:ALT_S6V1_COMMIT_LEN]
        if not hmac.compare_digest(exp, commit): raise ValueError
        body = _xdec(ct, ALT_S6V1_CONTEXT + salt, nonce, k_enc)
        if len(body) % ALT_S6_BUCKET or body[0] != 6: raise ValueError
        n = int.from_bytes(body[1:5], "big")
        if 5 + n > len(body) or any(body[5 + n:]): raise ValueError
        return body[5:5 + n]
    except (ValueError, IndexError):
        raise CryptoError("Alt-S6 v1: Prüfung fehlgeschlagen") from None


def alt_s14_decode(c4: str, seed2: str, seed3: str, seed4: str, cal_active: bool, cal_ts64: Optional[int],
               *, strict: bool = False) -> str:
    c3 = alt_s4_revert(c4, seed4, cal_active, cal_ts64, strict=strict)
    c2 = alt_s3_revert(c3, seed3, cal_active, cal_ts64, strict=strict)
    return lex_decode(alt_s2_revert(c2, seed2))


ALT_S6_ARGON = (4, 262144, 4)


@_secret_cache(maxsize=4)
def _alt_s6_argon(secret: bytes, salt: bytes) -> bytes:
    return _argon2id(secret, salt, ALT_S6_ARGON, 64)


def alt_s5_open(raw: bytes, key: bytes) -> str:
    """Alte Stufe 5: Nonce(24) | XChaCha20-Poly1305(01 | pad_len | pad | umgedrehter S4-Text)."""
    if len(raw) <= _NPUBBYTES + 16: raise CryptoError("zu kurz")
    msg = _xdec(raw[_NPUBBYTES:], b"", raw[:_NPUBBYTES], key)
    return alt_s5_unpack(msg).decode("utf-8")[::-1]


def alt_s6_format(raw_len: int) -> Optional[int]:
    if raw_len >= _ALT_S6V2_HEAD + 16 + ALT_S6_BUCKET and (raw_len - _ALT_S6V2_HEAD - 16) % ALT_S6_BUCKET == 0: return 2
    if raw_len >= _ALT_S6V1_HEAD + 16 + ALT_S6_BUCKET and (raw_len - _ALT_S6V1_HEAD - 16) % ALT_S6_BUCKET == 0: return 1
    return None


def alt_s6_open(raw: bytes, alt_secret: bytes) -> bytes:
    """Alte Stufe 6 (v1 oder v2, an der Länge erkannt) -> innere Bytes der alten Stufe 5. Wirft CryptoError."""
    ver = alt_s6_format(len(raw))
    if ver == 1:
        return _alt_s6v1_open(raw, alt_secret)
    if ver == 2:
        try:
            return _alt_s6v2_open(raw, _alt_s6v2_keys(alt_secret, raw[:ALT_S6V2_SALT_LEN]))
        except (ValueError, IndexError):          # CryptoError ist ein ValueError
            raise CryptoError("Alt-S6 v2: Prüfung fehlgeschlagen") from None
    raise CryptoError("keine Alt-S6-Länge")
# =====================================================================================================
# Binär & WAV
# =====================================================================================================
_INV_TABLE = str.maketrans("01", "10")


def looks_like_bits(s: str) -> bool:
    """Nur 0/1 und Leerraum, mindestens 8 Bits."""
    t = "".join(s.split())
    return len(t) >= 8 and not t.strip("01")


def clean_bits(s: str) -> str:
    return "".join(ch for ch in s if ch in "01")


def to_binary(text: str) -> str:
    return "".join(f"{b:08b}" for b in text.encode("utf-8"))


def bits_to_bytes(bits: str) -> bytes:
    b = clean_bits(bits)
    n = len(b) // 8
    return int(b[:8 * n], 2).to_bytes(n, "big") if n else b""


def apply_bit_ops(bits: str, inv: bool, rev: bool) -> str:
    """Invertieren und Umkehren vertauschen miteinander und sind selbstinvers -> dieselbe Funktion decodiert."""
    out = clean_bits(bits)
    if inv: out = out.translate(_INV_TABLE)
    if rev: out = out[::-1]
    return out


def bits_as_text(bits: str) -> Optional[str]:
    """Bits -> UTF-8-Text, wenn das exakt aufgeht (Länge Vielfaches von 8, gültiges UTF-8), sonst None."""
    b = clean_bits(bits)
    if not b or len(b) % 8: return None
    try:
        return bits_to_bytes(b).decode("utf-8")
    except UnicodeDecodeError:
        return None

_TC32 = "i" if array.array("i").itemsize == 4 else "l"

MAX_WAV_BYTES = 512 << 20          # größere WAV-Dateien werden abgelehnt, bevor sie gelesen werden
MAX_TEXT_BYTES = 32 << 20          # Text-/Bits-Dateien beim „Laden…“
MAX_BUNDLE_BYTES = 1 << 20         # Schlüsselbund (.json) – echte Bünde sind < 2 KiB
MAX_BUNDLE_JSON = 256 << 10        # entpackter Inhalt eines Audio-Schlüsselbunds
MAX_SR = 384000


def effective_bps(sr: int, bps: int) -> float:
    """Tatsächliche Bitrate: jedes Bit bekommt int(sr/bps) Samples (z. B. 44100/1000 -> 44 Samples = 1002,3 bps)."""
    return sr / int(sr / bps)


def check_audio_params(sr: int, bps: int, f0: float, f1: float) -> int:
    """Prüft die Audio-Einstellungen und gibt Samples pro Bit zurück."""
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (sr, bps, f0, f1)):
        raise ValueError("Audio: sr, bps, f0 und f1 müssen endliche Zahlen sein.")
    if not 1000 <= sr <= MAX_SR or bps <= 0: raise ValueError(f"Audio: sr muss zwischen 1000 und {MAX_SR} liegen, bps > 0.")
    if min(f0, f1) <= 0: raise ValueError("Audio: f0 und f1 müssen > 0 sein.")
    if max(f0, f1) >= sr / 2: raise ValueError("Audio: Frequenzen müssen unter sr/2 liegen.")
    if f0 == f1: raise ValueError("Audio: f0 und f1 müssen verschieden sein.")
    bit_samples = int(sr / bps)
    if bit_samples < 4: raise ValueError(f"Audio: bps zu hoch für sr={sr} (mind. 4 Samples pro Bit).")
    return bit_samples


def check_audio_encodable(sr: int, bps: int, f0: float, f1: float) -> int:
    """Strengere Regel fürs ERZEUGEN von Audio: Innerhalb eines Bits (1/bps Sekunden) lassen sich zwei Töne nur
       trennen, wenn sie mindestens bps Hz auseinanderliegen. Sonst entsteht eine WAV, die niemand lesen kann
       (Beispiel: 2400 bps mit 750/2500 Hz -> rund 400 Bitfehler in einer S3-Nachricht)."""
    bit_samples = check_audio_params(sr, bps, f0, f1)
    if abs(f1 - f0) < bps:
        need = int(math.ceil(bps))
        raise ValueError(f"Audio: Bei {bps} bps müssen f0 und f1 mindestens {need} Hz auseinanderliegen "
                         f"(jetzt {abs(f1 - f0):.0f} Hz) – sonst ist die WAV nicht lesbar. Kleinere Bitrate wählen "
                         f"(höchstens {int(abs(f1 - f0))} bps) oder die Töne weiter auseinander legen "
                         f"(z. B. f0 {min(f0, f1):.0f}, f1 {min(f0, f1) + 2 * bps:.0f} – beide unter sr/2 = {sr // 2}).")
    return bit_samples


def binary_to_wav(bits: str, sr: int, bps: int, f0: float, f1: float) -> bytes:
    bit_samples = check_audio_encodable(sr, bps, f0, f1)
    bits = clean_bits(bits)
    if not bits: raise ValueError("Audio: keine Bits.")
    pre = int(sr*0.1); post = int(sr*0.1)
    pcm = array.array("h", bytes(2 * pre))
    phase = 0.0; twopi = 2.0*math.pi; sin = math.sin
    for ch in bits:
        step = twopi*(f1 if ch == '1' else f0)/sr
        pcm.extend(int(sin(phase + step*(k+1))*16383.5) for k in range(bit_samples))
        phase = (phase + step*bit_samples) % twopi                # Phase läuft stetig weiter (kein Knacken)
    pcm.extend([0]*post)
    if sys.byteorder == "big": pcm.byteswap()
    pcm = pcm.tobytes()
    def u32(x): return x.to_bytes(4, 'little')
    def u16(x): return x.to_bytes(2, 'little')
    byte_rate = sr*2; block_align = 2
    riff = b"RIFF"+u32(36+len(pcm))+b"WAVE"
    fmt  = b"fmt "+u32(16)+u16(1)+u16(1)+u32(sr)+u32(byte_rate)+u16(block_align)+u16(16)
    data = b"data"+u32(len(pcm))+pcm
    return riff+fmt+data

# ---------- WAV lesen: PCM 8/16/24/32, Float 32/64, Extensible, Mono/Stereo/Mehrkanal ----------
_WAV_GUID_TAIL = bytes.fromhex("000000001000800000aa00389b71")


def read_wav_mono(path: str):
    """Liest eine WAV als Mono-Folge (float, -1..1): PCM 8/16/24/32, Float 32/64, Extensible, beliebig viele Kanäle."""
    size = os.path.getsize(path)
    if size > MAX_WAV_BYTES:
        raise ValueError(f"WAV zu groß ({size >> 20} MiB, Grenze {MAX_WAV_BYTES >> 20} MiB).")
    with open(path, "rb") as f: data = f.read()
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("Keine gültige WAV-Datei (RIFF/WAVE).")
    pos = 12; fmt = None; pcm = None
    while pos + 8 <= len(data):
        cid = data[pos:pos+4]
        size = int.from_bytes(data[pos+4:pos+8], "little")
        body = pos + 8
        if cid == b"fmt ":
            if size < 16 or body + size > len(data): raise ValueError("WAV: fmt-Chunk defekt oder abgeschnitten.")
            tag, ch, sr, _br, ba, bits = struct.unpack("<HHIIHH", data[body:body+16])
            if tag == 0xFFFE:                       # WAVE_FORMAT_EXTENSIBLE: Untertyp-GUID vollständig prüfen
                guid = data[body+24:body+40]
                if size < 40 or guid[2:] != _WAV_GUID_TAIL:
                    raise ValueError("WAV: unbekanntes Extensible-Format.")
                tag = int.from_bytes(guid[:2], "little")
            if ba and bits and ba != ch * (bits // 8):
                raise ValueError("WAV: Blockgröße passt nicht zu Kanälen/Bits (Datei beschädigt?).")
            fmt = (tag, ch, sr, bits)
        elif cid == b"data":
            end = body + size
            if size == 0xFFFFFFFF or end > len(data): end = len(data)
            pcm = data[body:end]
            break
        pos = body + size + (size & 1)      # Chunks sind auf gerade Länge aufgefüllt
    if fmt is None or pcm is None: raise ValueError("WAV: fmt- oder data-Chunk fehlt.")
    tag, ch, sr, bits = fmt
    if ch < 1 or ch > 32 or not 1000 <= sr <= MAX_SR or bits == 0 or bits % 8 or bits > 64:
        raise ValueError("WAV: ungültige Formatangaben.")
    frame = (bits // 8) * ch
    pcm = pcm[:len(pcm) - len(pcm) % frame]
    if not pcm: raise ValueError("WAV enthält keine Samples.")
    little = (sys.byteorder == "little")
    if tag == 1 and bits == 8:
        raw = array.array("d", ((v - 128) / 128.0 for v in pcm))
    elif tag == 1 and bits == 16:
        a = array.array("h"); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = array.array("d", (v / 32768.0 for v in a))
    elif tag == 1 and bits == 24:
        n = len(pcm) // 3
        buf = bytearray(n * 4)
        buf[1::4] = pcm[0:n*3:3]; buf[2::4] = pcm[1:n*3:3]; buf[3::4] = pcm[2:n*3:3]
        a = array.array(_TC32); a.frombytes(bytes(buf))
        if not little: a.byteswap()
        raw = array.array("d", (v / 2147483648.0 for v in a))
    elif tag == 1 and bits == 32:
        a = array.array(_TC32); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = array.array("d", (v / 2147483648.0 for v in a))
    elif tag == 3 and bits == 32:
        a = array.array("f"); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = array.array("d", a)
    elif tag == 3 and bits == 64:
        a = array.array("d"); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = a
    else:
        raise ValueError(f"WAV: nicht unterstütztes Format (Tag {tag}, {bits} Bit).")
    if tag == 3 and not all(math.isfinite(v) for v in raw):
        raise ValueError("WAV: Float-Samples enthalten NaN/unendlich (Datei beschädigt).")
    if ch == 1:
        x = raw
    else:   # lautesten Kanal nehmen (Mitteln würde bei gegenphasigen Kanälen auslöschen)
        chans = [raw[c::ch] for c in range(ch)]
        x = max(chans, key=lambda c: sum(v*v for v in c[:200000]))
    return x, sr

def _goertzel_power(win, freq: float, sr: int) -> float:
    N = len(win)
    if N <= 1: return 0.0
    coeff = 2*math.cos(2*math.pi*freq/sr)      # exakte Frequenz (kein Runden auf ganze Bins)
    s1 = s2 = 0.0
    for v in win:
        s0 = v + coeff*s1 - s2; s2 = s1; s1 = s0
    return (s1*s1 + s2*s2 - coeff*s1*s2) / N

def wav_to_binary_settings(path: str, bps: int, f0: float, f1: float) -> str:
    """Liest genau mit den eingestellten Werten (Rahmung wie binary_to_wav: 0,1 s Stille vorn/hinten)."""
    x, sr = read_wav_mono(path)
    bit_samples = check_audio_params(sr, bps, f0, f1)
    pre = int(sr*0.1); post = int(sr*0.1)
    body = len(x) - pre - post
    if body < bit_samples * 8: raise ValueError("WAV zu kurz für diese Einstellungen.")
    return "".join('1' if _goertzel_power(x[pre + i*bit_samples: pre + (i+1)*bit_samples], f1, sr)
                   > _goertzel_power(x[pre + i*bit_samples: pre + (i+1)*bit_samples], f0, sr) else '0'
                   for i in range(body // bit_samples))


# ---------- WAV automatisch anpassen ----------
def _fft(a: list) -> list:
    n = len(a); j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit; bit >>= 1
        j ^= bit
        if i < j: a[i], a[j] = a[j], a[i]
    length = 2
    while length <= n:
        half = length >> 1
        tw = [cmath.exp(-2j*math.pi*k/length) for k in range(half)]
        for i in range(0, n, length):
            for k in range(half):
                u = a[i+k]; v = a[i+k+half]*tw[k]
                a[i+k] = u+v; a[i+k+half] = u-v
        length <<= 1
    return a

def _active_range(x, sr):
    n = len(x); B = max(4, int(sr*0.002)); nb = n // B
    if nb < 8: raise ValueError("WAV zu kurz.")
    bm = [max(map(abs, x[i*B:(i+1)*B])) for i in range(nb)]
    srt = sorted(bm)
    peak = srt[int(0.99*(nb-1))]; floor = srt[int(0.05*(nb-1))]
    if peak <= 1e-4: raise ValueError("WAV ist (fast) still.")
    thr = floor + 0.25*(peak - floor)
    idx = [i for i, v in enumerate(bm) if v >= thr]
    a = idx[0]*B; b = (idx[-1]+1)*B
    fine = 0.4*thr
    while a < b and abs(x[a]) < fine: a += 1
    while b > a and abs(x[b-1]) < fine: b -= 1
    if b - a < 64: raise ValueError("Kein Signal gefunden.")
    return a, b

def _estimate_tones(x, a, b, sr):
    L = b - a
    if L < 512: return None
    N = 1 << (min(L, 32768).bit_length() - 1)
    s0 = a + (L - N)//2
    seg = x[s0:s0+N]
    mean = sum(seg)/N
    z = [complex((v-mean)*(0.5-0.5*math.cos(2*math.pi*i/(N-1))), 0.0) for i, v in enumerate(seg)]
    F = _fft(z)
    half = N // 2
    P = [F[k].real**2 + F[k].imag**2 for k in range(half)]
    for k in range(min(3, half)): P[k] = 0.0
    pmax = max(P)
    if pmax <= 0: return None
    med = sorted(P)[half//2]
    thr = max(0.01*pmax, 4*med)
    w = [p if p >= thr else 0.0 for p in P]
    tot = sum(w)
    k1 = max(range(half), key=lambda k: w[k])
    k2 = max(range(half), key=lambda k: w[k]*abs(k-k1))      # starker UND weit weg -> zweiter Ton
    c1, c2 = float(min(k1, k2)), float(max(k1, k2))
    if c1 == c2: return None
    s1 = s2 = 0.0
    for _ in range(40):
        mid = (c1+c2)/2
        s1 = m1 = s2 = m2 = 0.0
        for k, p in enumerate(w):
            if p:
                if k < mid: s1 += p; m1 += p*k
                else: s2 += p; m2 += p*k
        if s1 == 0 or s2 == 0: return None
        n1, n2 = m1/s1, m2/s2
        done = abs(n1-c1) < 1e-3 and abs(n2-c2) < 1e-3
        c1, c2 = n1, n2
        if done: break
    df = sr / N
    if (c2-c1) < 6 or min(s1, s2) < 0.03*tot: return None
    return c1*df, c2*df

class _Bank:
    """Präfixsummen von x[n]*exp(-j*2*pi*f*n/sr) über [lo,hi) -> Fensterenergie bei Frequenz f in O(1)."""
    def __init__(self, x, lo, hi, freq, sr):
        self.lo, self.hi = lo, hi
        w = 2.0*math.pi*freq/sr
        step = cmath.exp(-1j*w)
        re = array.array("d", [0.0]); im = array.array("d", [0.0])
        rapp, iapp = re.append, im.append
        c = 0j
        CH = 1 << 16
        for s in range(lo, hi, CH):
            e = min(hi, s+CH)
            z = cmath.exp(-1j*w*s)
            for v in x[s:e]:
                c += v*z; z *= step
                rapp(c.real); iapp(c.imag)
        self.re, self.im = re, im
    def energy(self, s, e):
        i0 = s - self.lo; i1 = e - self.lo
        dr = self.re[i1] - self.re[i0]; di = self.im[i1] - self.im[i0]
        return dr*dr + di*di

def _transitions(bl, bh, a, b, W, stride):
    half = W // 2; lo = bl.lo
    rl, il, rh, ih = bl.re, bl.im, bh.re, bh.im
    cs = []; ds = []
    for c in range(a+half, b-half+1, stride):
        i0 = c-half-lo; i1 = c+half-lo
        x1 = rl[i1]-rl[i0]; y1 = il[i1]-il[i0]; x2 = rh[i1]-rh[i0]; y2 = ih[i1]-ih[i0]
        el = x1*x1 + y1*y1; eh = x2*x2 + y2*y2
        cs.append(c); ds.append((eh-el)/(eh+el+1e-18))
    if len(ds) < 8: return [], []
    ad = sorted(abs(v) for v in ds)
    h = 0.35*ad[len(ad)//2]
    if h < 0.02: return [], []
    tr = []; dr = []; state = 0; last_zero = None
    pc, pd = cs[0], ds[0]
    for c, d in zip(cs[1:], ds[1:]):
        if (pd < 0) != (d < 0) and pd != d:
            last_zero = pc + (c-pc)*pd/(pd-d)
        if d > h and state != 1:
            if state == -1: tr.append(last_zero if last_zero is not None else c); dr.append(1)
            state = 1
        elif d < -h and state != -1:
            if state == 1: tr.append(last_zero if last_zero is not None else c); dr.append(-1)
            state = -1
        pc, pd = c, d
    return tr, dr

def _fit_clock(tr, dr):
    """Bit-Takt T und Raster g0 aus den Wechselzeiten. Startet an der kohärentesten Stelle (nicht am Anfang, dort
       kann Rauschen liegen) und erweitert nach beiden Seiten; Wechsel pro Rasterplatz: der mit dem kleinsten Fehler."""
    n = len(tr)
    if n < 8: return None
    dif = sorted(tr[i+1]-tr[i] for i in range(n-1))
    low = dif[:max(3, int(len(dif)*0.4))]
    T0 = low[len(low)//2]
    if T0 < 3: return None
    M = min(n, 48); twopi = 2*math.pi
    def coh(seg, Ta, Tb, step):
        best = (-1.0, Ta); T = Ta
        while T <= Tb:
            sc = ss = 0.0
            for t in seg:
                ang = twopi*t/T; sc += math.cos(ang); ss += math.sin(ang)
            r = math.hypot(sc, ss)/len(seg)
            if r > best[0]: best = (r, T)
            T += step
        return best
    best = (-1.0, T0, 0)
    for s0 in range(0, n-M+1, max(1, M//2)):
        seg = tr[s0:s0+M]
        span = (seg[-1]-seg[0]) / T0
        r, T = coh(seg, 0.85*T0, 1.15*T0, T0/(4.0*max(span, 8.0)))
        if r > best[0]: best = (r, T, s0)
    _, T, s0 = best
    ref = tr[s0]; lo_i, hi_i = s0, min(n, s0+M)
    t0 = ref; grow = M; final = False; ks = ts = ds_ = None
    while True:
        lo_i = max(0, lo_i - grow); hi_i = min(n, hi_i + grow)
        cand = {}
        for j in range(lo_i, hi_i):
            k = round((tr[j]-t0)/T); r_ = abs(tr[j]-(t0+k*T))
            if r_ > 0.3*T: continue
            if k not in cand or r_ < cand[k][0]: cand[k] = (r_, tr[j], dr[j])
        if len(cand) < 6: return None
        ks = sorted(cand); ts = [cand[k][1] for k in ks]; ds_ = [cand[k][2] for k in ks]
        mk = sum(ks)/len(ks); mt = sum(ts)/len(ts)
        var = sum((k-mk)**2 for k in ks)
        if var == 0: return None
        T = sum((k-mk)*(t-mt) for k, t in zip(ks, ts))/var
        t0 = mt - T*mk
        grow *= 2
        if lo_i == 0 and hi_i == n:
            if final: break
            final = True
    res = [t - (t0 + k*T) for k, t in zip(ks, ts)]
    rms = math.sqrt(sum(r*r for r in res)/len(res))
    up = [r for r, d in zip(res, ds_) if d > 0]; dn = [r for r, d in zip(res, ds_) if d < 0]
    g0 = t0 + ((sum(up)/len(up) + sum(dn)/len(dn))/2 if up and dn else 0.0)
    return {"T": T, "g0": g0, "rms": rms/T, "used": len(ks), "total": n}

def _demod_bits(bl, bh, g0, T, i0, i1):
    bits = []; conf = []
    lo, hi = bl.lo, bl.hi; margin = 0.06*T
    for i in range(i0, i1):
        s = int(round(g0 + i*T + margin)); e = int(round(g0 + (i+1)*T - margin))
        if e - s < 3 or s < lo or e > hi:
            bits.append('0'); conf.append(0.0); continue
        el = bl.energy(s, e); eh = bh.energy(s, e)
        d = (eh-el)/(eh+el+1e-18)
        bits.append('1' if d > 0 else '0'); conf.append(abs(d))
    return bits, conf

def _energy_region(bl, bh, Wact):
    """Signal-Bereich über die Energie BEIDER Töne (rauschfest; die reine Amplitude täuscht bei Rauschen)."""
    lo, hi = bl.lo, bl.hi; half = Wact // 2; st = max(1, Wact // 4)
    cs = list(range(lo+half, hi-half, st))
    if len(cs) < 8: return None
    q = [bl.energy(c-half, c+half) + bh.energy(c-half, c+half) for c in cs]
    ref = sorted(q)[int(0.9*(len(q)-1))]
    if ref <= 0: return None
    thr = 0.15*ref
    idx = [i for i, v in enumerate(q) if v >= thr]
    if not idx: return None
    return cs[idx[0]] - half, cs[idx[-1]] + half

def wav_auto_candidates(path: str, hint_f0: Optional[float] = None, hint_f1: Optional[float] = None):
    """Misst Abtastrate, Töne, Bitrate, Takt/Versatz/Tempo direkt aus der Datei.
       Gibt (Kandidaten, Bericht) zurück; Kandidat = (Label, Bits, Konfidenzliste)."""
    x, sr = read_wav_mono(path)
    if len(x) < 1024: raise ValueError("WAV zu kurz.")
    mean = sum(x)/len(x)
    x = array.array("d", (v-mean for v in x))
    a, b = _active_range(x, sr)
    tones = _estimate_tones(x, a, b, sr)
    if tones is None: raise ValueError("Keine zwei getrennten Töne gefunden.")
    flo, fhi = tones
    pad = int(0.1*sr)
    lo = max(0, a-pad); hi = min(len(x), b+pad)
    bl = _Bank(x, lo, hi, flo, sr); bh = _Bank(x, lo, hi, fhi, sr)
    Wact = max(8, int(0.003*sr))
    reg = _energy_region(bl, bh, Wact)
    if reg is None: raise ValueError("Kein Signal gefunden.")
    a2, b2 = reg
    ta, tb = a2 + Wact, b2 - Wact                       # innen, ohne Randeffekte
    if tb - ta < 200: ta, tb = a2, b2
    W0 = max(6, int(round(0.75*sr/(fhi-flo))))
    fit = None; W = W0
    for mult in (1.0, 1.5, 2.2, 3.2):                    # bei starkem Rauschen auch breitere Fenster probieren; beste Anpassung gewinnt
        Wm = max(6, int(W0*mult))
        tr, dr = _transitions(bl, bh, ta, tb, Wm, max(1, Wm//4))
        f2 = _fit_clock(tr, dr)
        if f2 is not None and f2["rms"] <= 0.2 and (fit is None or f2["rms"] < fit["rms"]):
            fit = f2; W = Wm
        if fit is not None and fit["rms"] <= 0.06: break
    if fit is not None:
        for _ in range(3):                                # Fenster verbreitern, sobald T bekannt ist (weniger Rauschen)
            Wn = max(W0, int(0.85*fit["T"]))
            if Wn <= W * 1.05: break
            W = Wn
            tr, dr = _transitions(bl, bh, ta, tb, W, max(1, W//4))
            f2 = _fit_clock(tr, dr)
            if f2 is None or f2["rms"] > fit["rms"]*1.2 + 0.01: break
            fit = f2
    if fit is None: raise ValueError("Bit-Takt nicht erkennbar (zu wenige/zu unklare Wechsel).")
    T, g0 = fit["T"], fit["g0"]
    if fit["rms"] > 0.2: raise ValueError("Bit-Takt unsicher (Signal zu verrauscht/unregelmäßig).")
    # erstes/letztes Bit über die Bit-Energie bestimmen
    mc = round((a2 - g0)/T); nc = round((b2 - (g0 + mc*T))/T)
    if nc < 16: raise ValueError("Zu wenige Bits erkannt.")
    margin = 0.06*T
    def ebit(i):
        s_ = int(round(g0 + i*T + margin)); e_ = int(round(g0 + (i+1)*T - margin))
        if e_ - s_ < 3 or s_ < lo or e_ > hi: return 0.0
        return bl.energy(s_, e_) + bh.energy(s_, e_)
    es = {i: ebit(i) for i in range(mc-8, mc+nc+9)}
    mid = sorted(es[i] for i in range(mc+2, mc+nc-2))
    ref = mid[len(mid)//2] if mid else 0.0
    if ref <= 0: raise ValueError("Kein Signal gefunden.")
    inside = [i for i in range(mc-8, mc+nc+8) if es[i] >= 0.15*ref and es[i+1] >= 0.15*ref]
    if not inside: raise ValueError("Kein Signal gefunden.")
    m0 = inside[0]
    last = [i for i in range(mc-8, mc+nc+9) if es[i] >= 0.15*ref and es.get(i-1, 0) >= 0.15*ref][-1]
    nb = last - m0 + 1
    if nb < 16: raise ValueError("Zu wenige Bits erkannt.")
    bits, conf = _demod_bits(bl, bh, g0, T, m0-2, m0+nb+2)
    if hint_f0 is not None and hint_f1 is not None and hint_f0 > hint_f1:
        bits = ['1' if c == '0' else '0' for c in bits]          # f0 ist der höhere Ton
    S = "".join(bits)
    n0 = 2
    cands = [
        ("Auto", S[n0:n0+nb], conf[n0:n0+nb]),
        ("Auto +2 vorn", S[:n0+nb], conf[:n0+nb]),
        ("Auto +2 vorn,+1 hinten", S[:n0+nb+1], conf[:n0+nb+1]),
        ("Auto +2 vorn,+2 hinten", S[:n0+nb+2], conf[:n0+nb+2]),
    ]
    q = sum(conf[n0:n0+nb])/nb
    if q < 0.45: raise ValueError(f"Signalqualität zu niedrig ({q:.2f})")
    rep = {"sr": sr, "bps": sr/T, "f_lo": flo, "f_hi": fhi, "bits": nb, "quality": q,
           "clock": fit["rms"], "edges": f'{fit["used"]}/{fit["total"]}'}
    B = max(1, int(round(T)))                       # bps-Feld so setzen, dass int(sr/bps) dieselben Samples/Bit ergibt
    bf = int(round(sr/T))
    if abs(T - B) <= 0.01*B and sr // B >= 1 and int(sr / (sr // B)) == B: bf = int(sr // B)
    rep["bps_field"] = bf
    return cands, rep

def wav_report_text(rep: dict) -> str:
    return (f'Auto: sr={rep["sr"]}, {rep["bps"]:.1f} bps, Töne {rep["f_lo"]:.0f}/{rep["f_hi"]:.0f} Hz, '
            f'{rep["bits"]} Bits, Qualität {rep["quality"]:.2f}')

def wav_load(path: str, auto: bool, bps: int, f0: float, f1: float):
    """Gibt (Kandidaten, Info, Bericht|None) zurück. Kandidat = (Label, Bits, Konfidenz|None).
       auto=True: gemessene Werte + zusätzlich die Einstellungen als Kandidat; auto=False: nur Einstellungen."""
    if not auto:
        return [("Einstellungen", wav_to_binary_settings(path, bps, f0, f1), None)], "Einstellungen (ohne Auto)", None
    try:
        cands, rep = wav_auto_candidates(path, f0, f1)
    except (ValueError, ArithmeticError, IndexError) as e_auto:     # Analyse scheitert an diesem Signal
        bits = wav_to_binary_settings(path, bps, f0, f1)
        return [("Einstellungen", bits, None)], f"Auto nicht möglich ({e_auto}) – Einstellungen benutzt", None
    info = wav_report_text(rep)
    try:
        cands.append(("Einstellungen", wav_to_binary_settings(path, bps, f0, f1), None))
    except ValueError as e_set:
        info += f" (Einstellungs-Kandidat entfällt: {e_set})"
    return cands, info, rep


# =====================================================================================================
# Auto-Erkennung für Bits/Audio (gemeinsam für S2 und S3): Varianten, Offsets, Bitfehler-Korrektur
# =====================================================================================================
_ALPHA_BYTES = frozenset(QWERTZ32_ALPHABET.encode("ascii"))
_COMBOS = [(False, False), (True, False), (False, True), (True, True)]


def _transform_bits(bits: str, conf, inv: bool, rev: bool, off: int):
    b = apply_bit_ops(bits, inv, False)
    c = conf
    if rev:
        b = b[::-1]; c = c[::-1] if c is not None else None
    b = b[off:]; c = c[off:] if c is not None else None
    cut = len(b) - len(b) % 8
    return b[:cut], (c[:cut] if c is not None else None)


def _alpha_fraction(by: bytes) -> float:
    return (sum(1 for v in by if v in _ALPHA_BYTES) / len(by)) if by else 0.0


def _flip_candidates(by: bytes, tc, max_flips: int = 4, base: int = 24, limit: int = 80000):
    """Stufe 1 der Bitfehler-Korrektur, wahrscheinlichste Korrektur zuerst (kleinste Summe der Bit-Konfidenzen).
       • Jedes kaputte Byte (kein QWERTZ32-Zeichen) wird durch 1–2 Flips IN diesem Byte gültig gemacht.
       • Bis zur Grenze max_flips kommen Flips an den `base` unsichersten übrigen Bits dazu.
       • Nur Ergebnisse aus lauter gültigen Bytes werden geliefert (billige Vorprüfung vor der MAC-Prüfung).
       Die Kandidaten werden gezielt aufgebaut statt alle Kombinationen aus bis zu 56 Bits aufzuzählen und zu
       sortieren (das wären bei 4 kaputten Bytes über 367 000 Tupel)."""
    A = _ALPHA_BYTES
    bad = [i for i, v in enumerate(by) if v not in A]
    if len(bad) > max_flips: return
    mask = lambda j: 0x80 >> (j & 7)
    per_bad = []
    for bi in bad:
        js = range(bi * 8, bi * 8 + 8)
        opts = [(j,) for j in js if by[bi] ^ mask(j) in A]
        opts += [(a, b) for a, b in itertools.combinations(js, 2) if by[bi] ^ mask(a) ^ mask(b) in A]
        if not opts: return
        per_bad.append(opts)
    bad_set = set(bad)
    extras = sorted((j for j in range(len(by) * 8) if (j >> 3) not in bad_set), key=lambda j: tc[j])[:base]
    cands = []
    for fix in itertools.product(*per_bad):
        fixed = tuple(j for f in fix for j in f)
        room = max_flips - len(fixed)
        for k in range(0 if fixed else 1, max(room, -1) + 1):
            for ex in itertools.combinations(extras, k):
                cands.append((sum(tc[j] for j in fixed + ex), fixed + ex))
            if len(cands) >= limit: break
        if len(cands) >= limit: break
    cands.sort()
    for _score, combo in cands:
        out = bytearray(by)
        for j in combo: out[j >> 3] ^= mask(j)
        if all(out[j >> 3] in A for j in combo):
            yield len(combo), bytes(out)


def _flip_exhaustive(by: bytes, tc):
    """Stufe 2: Bitfehler, die ein Alphabet-Byte in ein ANDERES Alphabet-Byte verwandeln, sind strukturell
       unsichtbar. Hier: alle kaputten Bytes reparieren (je 1–2 Bit) + GENAU EIN beliebiges unsichtbares Bit
       (sortiert nach Konfidenz). Aufwand ~ (Optionen) × (Anzahl Bits) – nur MAC-Prüfungen, keine Schätzung."""
    bad = [i for i, v in enumerate(by) if v not in _ALPHA_BYTES]
    if len(bad) > 2: return
    masks1 = [1 << j for j in range(8)]
    masks2 = [a | b for a, b in itertools.combinations(masks1, 2)]
    per_bad = [[m for m in masks1 + masks2 if by[bi] ^ m in _ALPHA_BYTES] for bi in bad]
    bad_set = set(bad)
    silent = sorted((j for j in range(len(by) * 8)
                     if (j >> 3) not in bad_set and by[j >> 3] ^ (0x80 >> (j & 7)) in _ALPHA_BYTES),
                    key=lambda j: tc[j])
    for fix in itertools.product(*per_bad):
        base = bytearray(by)
        for bi, m in zip(bad, fix): base[bi] ^= m
        k0 = sum(bin(m).count("1") for m in fix)
        for j in silent:
            out = bytearray(base); out[j >> 3] ^= (0x80 >> (j & 7))
            yield k0 + 1, bytes(out)


def auto_search(cands, attempt: Callable[[bytes], object], *, min_frac: float = 0.5, try_flips: bool = True,
                max_seconds: float = 45.0):
    """Sucht den gültigen QWERTZ32-Text in Bit-Kandidaten: Kandidat × Invertieren × Rückwärts × 8 Offsets, danach
       Bitfehler-Korrektur (Stufe 1: sichtbare Fehler + Konfidenz, Stufe 2: zusätzlich ein unsichtbarer Fehler).
       attempt(bytes) liefert das Ergebnis oder wirft; die Prüfsumme (MAC) entscheidet, nicht eine Schätzung.
       Rückgabe (Ergebnis, Info). Scheitert alles: DecodeError mit der Ursache der plausibelsten Variante.
       Zeitlimit 45 s. Zwei oder mehr unsichtbare Bitfehler bleiben ohne Fehlerkorrektur-Code unbehebbar."""
    deadline = time.monotonic() + max_seconds            # gilt für die GANZE Suche (eine laufende Ableitung
    ranked = []; best_err = None                         # wird nicht unterbrochen, danach wird abgebrochen)
    for label, bits, conf in cands:
        b = clean_bits(bits)
        for inv, rev in _COMBOS:
            for off in range(8):
                tb, tc = _transform_bits(b, conf, inv, rev, off)
                if len(tb) < 8 * 40: continue
                by = bits_to_bytes(tb)
                frac = _alpha_fraction(by)
                ranked.append((frac, label, inv, rev, off, by, tc if tc is not None else [1.0] * len(tb)))
                if frac < min_frac or time.monotonic() > deadline: continue
                try:
                    return attempt(by), f"{label}: invert={inv}, rückwärts={rev}, offset={off}"
                except (ValueError, UnicodeDecodeError) as e:        # CryptoError/DecodeError sind ValueErrors
                    if best_err is None or frac > best_err[0]: best_err = (frac, e)
    if try_flips:
        ranked.sort(key=lambda r: -r[0])
        top, seen_bytes = [], set()
        for r in ranked:                                   # gleiche Bytes aus verschiedenen Kandidaten nur einmal
            if r[0] < 0.6 or len(top) == 3: break
            if r[5] not in seen_bytes: seen_bytes.add(r[5]); top.append(r)
        for stage in (_flip_candidates, _flip_exhaustive):
            for frac, label, inv, rev, off, by, tc in top:
                if time.monotonic() > deadline: break
                for k, fixed in stage(by, tc):
                    if time.monotonic() > deadline: break
                    try:
                        res = attempt(fixed)
                    except (ValueError, UnicodeDecodeError):
                        continue
                    return res, f"{label}: invert={inv}, rückwärts={rev}, offset={off}, {k} Bitfehler korrigiert"
    if not ranked:
        raise DecodeError("Zu wenige Bits für einen S2/S3-Text.")
    why = (f" Ursache bei der plausibelsten Variante: {best_err[1]}" if best_err
           else " Keine Variante sah nach QWERTZ32-Text aus.")
    limit = " (Zeitlimit erreicht.)" if time.monotonic() > deadline else ""
    raise DecodeError("Auto-Suche erfolglos (Bit-Varianten, Offsets und Fehlerkorrekturen geprüft)." + limit + why)


def _s1_plausibility(by: bytes) -> float:
    try: t = by.decode("utf-8")
    except UnicodeDecodeError: return 0.0
    if not t: return 0.0
    letters = sum(1 for ch in t if ch in _ASCII_LETTERS)
    ok = sum(1 for ch in t if ch.isprintable() or ch in "\n\r\t")
    return 0.7*letters/len(t) + 0.3*ok/len(t)


def pick_s1_text(cands, man_inv: bool, man_rev: bool, auto: bool, validate=None):
    """Bei Stufe 1 gibt es keine Prüfsumme. Kandidaten werden nach Plausibilität sortiert; ist `validate`
       gegeben (strukturelle S1-Prüfung mit Master/Datum), gewinnt der plausibelste GÜLTIGE Kandidat.
       Rückgabe: (Text, Info, geprüft: bool)."""
    found = []
    order = [(man_inv, man_rev)] + [c for c in _COMBOS if c != (man_inv, man_rev)]
    for label, bits, conf in cands:
        b = clean_bits(bits)
        for ci, (inv, rev) in enumerate(order):
            if ci > 0 and not auto: break
            for off in (range(8) if auto else range(1)):
                tb, _ = _transform_bits(b, None, inv, rev, off)
                by = bits_to_bytes(tb)
                if not by: continue
                found.append((_s1_plausibility(by), ci == 0 and off == 0, by, f"{label}: invert={inv}, rückwärts={rev}, offset={off}"))
    if not found: raise ValueError("Zu wenige Bits.")
    found.sort(key=lambda f: (-f[0], not f[1]))
    if validate is not None:
        for sc, _m, by, info in found[:24]:
            if sc < 0.3: break
            try:
                t = by.decode("utf-8"); validate(t)
                return t, info, True
            except ValueError:
                continue
    sc, _m, by, info = found[0]
    return by.decode("utf-8", errors="replace"), info, False




# =====================================================================================================
# Schlüsselbund: alle Geheimnisse (+ Kalender, Audio) in EINER Datei – als .json (Text) oder .wav (Audio)
# =====================================================================================================
BUNDLE_FORMAT = "Tropfen-Schluesselbund"
BUNDLE_VERSION = 4                # 4: Master S3 + Zusatzschlüssel als Text;  3 (Tropfen 3.0): Passphrase + Hex
BUNDLE_WAV_MAGIC = b"TRSB"
BUNDLE_WAV_VERSION = 1
BUNDLE_WAV_COPIES = 3


def bundle_fingerprint(m1: str, m2: str, m3: str, extra: Optional[bytes]) -> str:
    """Kurzer Fingerabdruck der Geheimnisse – zum Vergleichen mit dem Gegenüber (z. B. am Telefon).
       extra = Zusatzschlüssel-Bytes (parse_extra); dieselbe Formel wie 3.0 -> alte Fingerabdrücke bleiben gleich."""
    h = hashlib.sha256(b"Tropfen3/fingerprint|" + _lp(nfkc(m1), nfkc(m2), nfkc(m3), extra or b"")).hexdigest()
    return "-".join(h[i:i + 4].upper() for i in range(0, 16, 4))


def bundle_make(m1: str, m2: str, m3: str, extra_text: str, *, cal_active: Optional[bool] = None,
                cal_date: str = "", audio: Optional[dict] = None) -> dict:
    """cal_active=None bzw. audio=None: Kalender bzw. Audio werden NICHT gespeichert (beim Laden bleibt die
       aktuelle Einstellung stehen)."""
    return {
        "format": BUNDLE_FORMAT, "version": BUNDLE_VERSION,
        "erstellt": datetime.datetime.now().replace(microsecond=0).isoformat(),
        "s1_master": m1, "s2_master": m2, "s3_master": m3, "s3_zusatzschluessel": extra_text or "",
        "kalender": None if cal_active is None else {"aktiv": bool(cal_active), "datum": cal_date or ""},
        "audio": audio,
        "fingerabdruck": bundle_fingerprint(m1, m2, m3, parse_extra(extra_text)),
    }


def _bundle_checksum(d: dict) -> str:
    body = {k: v for k, v in d.items() if k != "pruefsumme"}
    canon = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(b"Tropfen3/bundle|" + canon).hexdigest()[:16]


def bundle_to_json(d: dict) -> str:
    out = dict(d); out["pruefsumme"] = _bundle_checksum(d)
    return json.dumps(out, ensure_ascii=False, indent=2) + "\n"


def _bundle_text(obj: dict, key: str, allow_null: bool = False) -> str:
    """Pflichtfeld: muss vorhanden und Text sein (leerer Text ist erlaubt). Ein fehlendes Feld würde sonst still
       einen Master durch „“ ersetzen – dann wären alle damit verschlüsselten Nachrichten scheinbar verloren."""
    if key not in obj:
        raise ValueError(f"Schlüsselbund unvollständig: Feld „{key}“ fehlt. Es wurde nichts übernommen.")
    v = obj[key]
    if v is None and allow_null: return ""
    if not isinstance(v, str):
        raise ValueError(f"Schlüsselbund: Feld „{key}“ muss Text sein. Es wurde nichts übernommen.")
    return v


def bundle_parse(obj) -> Tuple[dict, Optional[str]]:
    """Prüft und normalisiert einen geladenen Schlüsselbund (Version 3 aus Tropfen 3.0 oder 4).
       Rückgabe (Bund, Warnung|None); Bund-Felder: s1_master, s2_master, s3_master, extra_text, extra, …"""
    if not isinstance(obj, dict) or obj.get("format") != BUNDLE_FORMAT:
        raise ValueError("Das ist kein Tropfen-Schlüsselbund (Feld „format“ fehlt oder ist falsch).")
    ver = obj.get("version")
    if isinstance(ver, bool) or ver not in (3, 4):
        raise ValueError(f"Schlüsselbund-Version {ver!r} wird nicht unterstützt (3 oder 4).")
    d = {"s1_master": _bundle_text(obj, "s1_master"), "s2_master": _bundle_text(obj, "s2_master")}
    if ver == 3:                                       # Tropfen 3.0: „s3_passphrase“, Zusatzschlüssel als reines Hex
        d["s3_master"] = _bundle_text(obj, "s3_passphrase")
        ex = _bundle_text(obj, "s3_zusatzschluessel", allow_null=True)        # 3.0 schrieb null = keiner
        d["extra_text"] = EXTRA_PREFIX_HEX + ex if ex else ""
    else:
        d["s3_master"] = _bundle_text(obj, "s3_master")
        d["extra_text"] = _bundle_text(obj, "s3_zusatzschluessel")
    try:
        d["extra"] = parse_extra(d["extra_text"])
    except ValueError as e:
        raise ValueError(f"Schlüsselbund: {e}") from None
    cal = obj.get("kalender")
    d["calendar"] = None                                                   # None = nicht im Bund enthalten
    if cal is not None:
        if not (isinstance(cal, dict) and isinstance(cal.get("aktiv"), bool) and isinstance(cal.get("datum"), str)):
            raise ValueError("Schlüsselbund: „kalender“ muss {\"aktiv\": true/false, \"datum\": \"…\"} sein.")
        d["calendar"] = (cal["aktiv"], cal["datum"])
        if cal["datum"]: parse_human_date(cal["datum"])                    # früh melden, wenn unlesbar
    au = obj.get("audio")
    d["audio"] = None
    if au is not None:
        num = lambda v, kinds: isinstance(v, kinds) and not isinstance(v, bool)
        if not (isinstance(au, dict) and num(au.get("sr"), int) and num(au.get("bps"), int)
                and num(au.get("f0"), (int, float)) and num(au.get("f1"), (int, float))):
            raise ValueError("Schlüsselbund: „audio“ braucht ganze Zahlen sr/bps und Zahlen f0/f1.")
        d["audio"] = {"sr": au["sr"], "bps": au["bps"], "f0": float(au["f0"]), "f1": float(au["f1"])}
        try:
            check_audio_params(**d["audio"])
        except ValueError as e:
            raise ValueError(f"Schlüsselbund: Audio-Angaben ungültig ({e}).") from None
    warns = []
    if "pruefsumme" in obj and obj["pruefsumme"] != _bundle_checksum(obj):
        warns.append("Prüfsumme des Schlüsselbunds passt nicht – die Datei wurde verändert (von Hand?) oder ist beschädigt.")
    fp = bundle_fingerprint(d["s1_master"], d["s2_master"], d["s3_master"], d["extra"])
    if obj.get("fingerabdruck") and obj["fingerabdruck"] != fp:
        warns.append(f"Gespeicherter Fingerabdruck {obj['fingerabdruck']} ≠ berechneter {fp}.")
    d["fingerprint"] = fp
    return d, (" ".join(warns) or None)


def bundle_from_json_text(text: str) -> Tuple[dict, Optional[str]]:
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Schlüsselbund ist kein gültiges JSON (Zeile {e.lineno}, Spalte {e.colno}).") from None
    return bundle_parse(obj)


def _bundle_frame(d: dict) -> bytes:
    payload = zlib.compress(bundle_to_json(d).encode("utf-8"), 9)
    if len(payload) > 0xFFFF: raise ValueError("Schlüsselbund zu groß für Audio.")
    head = BUNDLE_WAV_MAGIC + bytes([BUNDLE_WAV_VERSION]) + len(payload).to_bytes(2, "big")
    return head + payload + sha256(head + payload)[:8]


def bundle_wav_bits(d: dict) -> str:
    """Rahmen = MAGIC | Version | Länge | zlib(JSON) | SHA-256[0:8], dreimal hintereinander (Mehrheitsentscheid)."""
    return "".join(f"{b:08b}" for b in _bundle_frame(d) * BUNDLE_WAV_COPIES)


def bundle_to_wav(d: dict, sr: int, bps: int, f0: float, f1: float) -> bytes:
    return binary_to_wav(bundle_wav_bits(d), sr, bps, f0, f1)


def _bundle_check_frame(fr: bytes) -> Optional[bytes]:
    if len(fr) < 15 or fr[:4] != BUNDLE_WAV_MAGIC or fr[4] != BUNDLE_WAV_VERSION: return None
    n = int.from_bytes(fr[5:7], "big")
    if len(fr) != 7 + n + 8 or sha256(fr[:7 + n])[:8] != fr[7 + n:]: return None
    return fr[7:7 + n]


def _bundle_scan(by: bytes):
    """Liefert NACHEINANDER alle Rahmen mit gültiger Prüfsumme (ohne Doppelte): über jede MAGIC-Stelle die drei
       Kopien per Mehrheit vereint oder einzeln, zusätzlich ohne MAGIC über die Drittelung der Gesamtlänge.
       Der Aufrufer prüft jeden einzeln – ein kaputter (oder absichtlich gebauter) Rahmen blockiert keinen guten."""
    seen = set()

    def emit(fr):
        p = _bundle_check_frame(fr)
        if p is not None and p not in seen:
            seen.add(p); return p
        return None
    starts = []
    i = by.find(BUNDLE_WAV_MAGIC)
    while i != -1 and len(starts) < 64:
        starts.append(i); i = by.find(BUNDLE_WAV_MAGIC, i + 1)
    for pos in starts:
        if pos + 7 > len(by): continue
        F = 7 + int.from_bytes(by[pos + 5:pos + 7], "big") + 8
        copies = [by[pos + k * F: pos + (k + 1) * F] for k in range(-2, 3)
                  if pos + k * F >= 0 and pos + (k + 1) * F <= len(by)]
        for fr in [_majority3(*copies[j:j + 3]) for j in range(len(copies) - 2)] + copies:
            p = emit(fr)
            if p is not None: yield p
    L = len(by) // BUNDLE_WAV_COPIES
    for start in range(0, min(9, len(by) - 3 * L + 1)):
        for LL in (L, L - 1):
            if LL < 15: continue
            p = emit(_majority3(by[start:start + LL], by[start + LL:start + 2 * LL], by[start + 2 * LL:start + 3 * LL]))
            if p is not None: yield p


def bundle_from_bits(cands) -> Tuple[dict, Optional[str], str]:
    last = None
    for label, bits, _conf in cands:
        b = clean_bits(bits)
        for inv, rev in _COMBOS:
            for off in range(8):
                tb, _ = _transform_bits(b, None, inv, rev, off)
                for payload in _bundle_scan(bits_to_bytes(tb)):
                    try:                           # jeder Kandidat einzeln: ein kaputter blockiert keinen guten
                        z = zlib.decompressobj()
                        raw = z.decompress(payload, MAX_BUNDLE_JSON)
                        if z.unconsumed_tail: raise ValueError("entpackt zu groß")
                        d, warn = bundle_from_json_text(raw.decode("utf-8"))
                    except (zlib.error, UnicodeDecodeError, ValueError) as e:
                        last = e; continue
                    return d, warn, f"{label}: invert={inv}, rückwärts={rev}, offset={off}"
    raise ValueError("Im Audio wurde kein gültiger Schlüsselbund gefunden (alle Varianten und Mehrheitsentscheid geprüft)."
                     + (f" Letzter gefundener Rahmen war ungültig: {last}" if last else ""))


def write_private_file(path: str, data: bytes) -> None:
    """Schreibt ATOMAR und nur für den eigenen Benutzer lesbar (Linux/macOS: Rechte 600; unter Windows gelten die
       Rechte des Ordners): erst in eine temporäre Datei im selben Ordner, auf die Platte zwingen, dann in einem
       Schritt umbenennen. Bricht etwas ab (Absturz, Strom weg), bleibt die alte Datei unverändert erhalten."""
    folder = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(folder, f".{os.path.basename(path)}.{secrets.token_hex(4)}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try: os.remove(tmp)
        except OSError: pass
        raise


def bundle_load(path: str, bps: int, f0: float, f1: float) -> Tuple[dict, Optional[str], str]:
    """Lädt .json/.txt oder .wav. Rückgabe (Bund, Warnung|None, Info)."""
    if path.lower().endswith(".wav"):
        cands, info, _rep = wav_load(path, True, bps, f0, f1)
        d, warn, how = bundle_from_bits(cands)
        return d, warn, f"Audio ({info}; {how})"
    if os.path.getsize(path) > MAX_BUNDLE_BYTES:
        raise ValueError("Das ist kein Schlüsselbund (Datei viel zu groß).")
    with open(path, "r", encoding="utf-8-sig") as f:
        d, warn = bundle_from_json_text(f.read())
    return d, warn, "Text (JSON)"


# =====================================================================================================
# Aufträge (ohne GUI – testbar, laufen im Hintergrund-Thread)
# =====================================================================================================
DEFAULT_MASTER1 = "A1B2C3D4"
DEFAULT_MASTER2 = "DULLUNGEN"
DEFAULT_MASTER3 = "DACHADUS"
DEFAULT_EXTRA3 = "ÖLLERS55"
STAGE_NAMES = {1: "S1 (Verschleierung)", 2: "S1+S2 (XChaCha20)", 3: "S1+S2+S3 (Hochsicherheit)"}
S1_MISMATCH_MSG = ("Prüfung S1 fehlgeschlagen: Master S1 oder Kalender (an/aus, Datum) passt nicht zum Encodieren, "
                   "oder der Text ist beschädigt.")
S1_MISMATCH_AFTER_MAC = ("S2/S3 sind korrekt entschlüsselt (Prüfsumme stimmt), aber S1 passt nicht: "
                         "Master S1 oder Kalender (an/aus, Datum) stimmt nicht mit dem Encodieren überein.")


def check_libs(until: int):
    _need_argon2()
    if not _HAS_SCRYPT: _scrypt(b"", b"", 2, 1, 1, 1)
    if until >= 2: _need_x()
    if until == 3 and _AES_BACKEND is None:
        raise RuntimeError("Stufe 3 braucht AES-256: pip install cryptography")


def resolve_plaintext(raw: str, in_fmt: str) -> Tuple[str, str]:
    """Klartext fürs Encodieren bestimmen. in_fmt: 'auto' | 'text' | 'bin'. Rückgabe (Text, Hinweis)."""
    if in_fmt == "text":
        return raw, ""
    t = bits_as_text(raw) if looks_like_bits(raw) else None
    if in_fmt == "bin":
        if not looks_like_bits(raw):
            raise ValueError("Eingabe-Format „Binär“: nur 0/1 und Leerraum erlaubt (mind. 8 Bits).")
        if not t:
            raise ValueError("Eingabe-Format „Binär“: Bits ergeben keinen gültigen UTF-8-Text "
                             "(Anzahl muss ein Vielfaches von 8 sein).")
        return t, "Eingabe als Binär (UTF-8) gelesen"
    if t:
        return t, "Eingabe sah nach Bits aus und wurde als Binär (UTF-8) gelesen – sonst Eingabe-Format „Text“ wählen"
    return raw, ""


def encode_job(p: dict) -> dict:
    try:
        return _encode_job(p)
    finally:
        clear_secret_caches()


MAX_INPUT_CHARS = 16_000_000


def _encode_job(p: dict) -> dict:
    raw = p["raw"]
    if len(raw) > MAX_INPUT_CHARS: raise ValueError("Eingabe zu groß (über 16 Mio. Zeichen).")
    if not raw: raise ValueError("Eingabe ist leer.")
    text, note = resolve_plaintext(raw, p.get("in_fmt", "auto"))
    if not text: raise ValueError("Eingabe ist leer.")
    u = p["until"]; check_libs(u)
    K1 = s1_keys(kdf_root("S1", p["master1"]), cal_day(p["cal_active"], p["cal_ts"]))
    code = s1_encode(text, K1)
    if s1_decode(code, K1, strict=True) != text:
        raise RuntimeError("Selbsttest S1 fehlgeschlagen – der Text wäre nicht exakt wiederherstellbar.")
    if u >= 2:
        root2 = kdf_root("S2", p["master2"])
        raw2 = s2_seal(code, root2)
        if s2_open(raw2, root2) != code: raise RuntimeError("Selbsttest S2 fehlgeschlagen.")
        raw_out = s3_seal(raw2, s3_secret(p.get("master3", ""), p.get("extra3"))) if u == 3 else raw2
        code = b32_qwertz_encode(raw_out)
    bits = apply_bit_ops(to_binary(code), p["inv"], p["rev"])
    wav = binary_to_wav(bits, p["sr"], p["bps"], p["f0"], p["f1"]) if p.get("out_fmt") == "wav" else None
    return {"code": code, "bits": bits, "wav": wav, "note": note}


def looks_like_s1_text(s: str) -> bool:
    """S2/S3-Texte bestehen nur aus qwertz…234567 in EINER Schreibweise. Gemischte Groß-/Kleinschreibung oder
       fremde Zeichen (Satzzeichen, 0/1/8/9, Umlaute) sprechen für einen S1-Text. Nur für Hinweise benutzt."""
    t = s.strip()
    foreign = any(not (c.lower() in _MAP32_DEC or c.isspace()) for c in t)
    return foreign or (any(c.isupper() for c in t) and any(c.islower() for c in t))


def looks_like_qwertz32(s: str) -> bool:
    """Nur QWERTZ32-Zeichen (+ Leerraum), mindestens eine Ziffer 2–7 und keine Großbuchstaben: typisch S2/S3."""
    t = s.strip()
    return bool(t) and all(c in _MAP32_DEC or c.isspace() for c in t) and any(c in "234567" for c in t)


QWERTZ32_HINT = " Hinweis: Der Text besteht nur aus qwertz…/2–7 – vermutlich ein S2- oder S3-Text: „Bis Stufe“ = 2 oder 3 wählen."
S1_HINT = " Hinweis: Der Text sieht nach einem S1-Text aus (Groß-/Kleinschreibung bzw. Satzzeichen) – „Bis Stufe“ = 1 wählen."


class DecodeContext:
    """Leitet Schlüssel erst bei Bedarf ab (neu und Altformat getrennt) und kennt alle Prüfungen."""
    MAX_KDF_SALTS = 3              # so viele verschiedene S3-Salts darf die Auto-Suche teuer durchrechnen

    def __init__(self, p: dict):
        self.p = p
        self._alt_seeds = self._alt_key5 = None
        self._alt_tried = set()
        self._salts = set()

    # ---- Schlüssel ----
    def K1(self) -> S1Keys:
        return s1_keys(kdf_root("S1", self.p["master1"]), cal_day(self.p["cal_active"], self.p["cal_ts"]))

    def root2(self) -> bytes:
        return kdf_root("S2", self.p["master2"])

    def alt_seeds(self):
        if "seeds" not in self._alt_tried:
            self._alt_tried.add("seeds")
            try: self._alt_seeds = alt_derive_s14_seeds(self.p["master1"])
            except ValueError: self._alt_seeds = None            # leerer Master war in 2.x unmöglich
        return self._alt_seeds

    def alt_key5(self):
        if "key5" not in self._alt_tried:
            self._alt_tried.add("key5")
            try: self._alt_key5 = alt_s5_key(alt_derive_s5_seed(self.p["master2"]))
            except ValueError: self._alt_key5 = None
        return self._alt_key5

    # ---- S3 ----
    def open_s3_text(self, text: str) -> Tuple[bytes, int]:
        try:
            return self.open_s3(text)
        except DecodeError as e:
            raise DecodeError(str(e) + (S1_HINT if looks_like_s1_text(text) else "")) from None

    def open_s2_text(self, text: str) -> Tuple[str, int]:
        try:
            return self.open_s2(text)
        except DecodeError as e:
            raise DecodeError(str(e) + (S1_HINT if looks_like_s1_text(text) else "")) from None

    def open_s3(self, data, *, auto: bool = False) -> Tuple[bytes, int]:
        """data: QWERTZ32 als str oder ASCII-Bytes. Rückgabe (innere S2-Bytes, Format 3|2|1).
           auto=True: billige Plausibilitätsprüfungen VOR Argon2 und ein Budget für teure Salt-Varianten."""
        s = data.decode("latin1") if isinstance(data, (bytes, bytearray)) else data
        raw = b32_qwertz_decode(s.lower(), strip_foreign=True)
        fmt = s3_format(len(raw))
        if fmt is None:
            raise DecodeError("S3: Die Länge passt zu keinem S3-Format – vermutlich ein S2- oder S1-Text "
                              "(„Bis Stufe“ prüfen) oder der Text ist unvollständig.")
        if fmt == 3:
            salt, diff = s3_salt(raw)
            if auto and diff > S3_SALT_DIFF_MAX:
                raise DecodeError("S3: Salt-Kopien widersprechen sich (kein S3-Text oder stark beschädigt).")
        else:
            salt = raw[:ALT_S6V1_SALT_LEN if fmt == 1 else ALT_S6V2_SALT_LEN]
        if auto and salt not in self._salts:
            if len(self._salts) >= self.MAX_KDF_SALTS:
                raise DecodeError("S3: Auto-Suche – Rechenbudget für weitere Salt-Varianten erschöpft.")
            self._salts.add(salt)
        if fmt == 3:
            return s3_open(raw, s3_secret(self.p.get("master3", ""), self.p.get("extra3"))), 3
        try:
            return alt_s6_open(raw, alt_s6_secret(self.p.get("master3", ""), self.p.get("extra3"))), fmt
        except CryptoError:
            raise DecodeError(f"S3 (Altformat Tropfen 2.x, S6 v{fmt}): Prüfung fehlgeschlagen – Master S3 (alte Passphrase)/"
                              "Zusatzschlüssel (alte Schlüsseldatei) falsch oder der Text wurde verändert/beschädigt.") from None

    # ---- S2 ----
    def open_s2_raw(self, raw2: bytes, prefer_alt: bool = False) -> Tuple[str, int]:
        """Rückgabe (S1-Text, Format 3|2). Probiert v3 und Altformat; MAC entscheidet."""
        def v3():
            try: return s2_open(raw2, self.root2()), 3
            except CryptoError: return None

        def alt():
            k = self.alt_key5()
            if k is None: return None
            try: return alt_s5_open(raw2, k), 2
            except (CryptoError, ValueError, UnicodeDecodeError): return None
        for f in ((alt, v3) if prefer_alt else (v3, alt)):
            r = f()
            if r is not None: return r
        hint = ""
        if s3_format(len(raw2)) == 3 and s3_salt(raw2)[1] <= 48:
            hint = " Hinweis: Der Text sieht nach einem S3-Text aus – „Bis Stufe“ = 3 wählen."
        raise DecodeError("S2: Prüfsumme (Poly1305) passt nicht – Master S2 falsch oder Text beschädigt "
                          "(neues Format und Altformat 2.x geprüft)." + hint)

    def open_s2(self, data) -> Tuple[str, int]:
        s = data.decode("latin1") if isinstance(data, (bytes, bytearray)) else data
        raw = b32_qwertz_decode(s.lower(), strip_foreign=True)
        if len(raw) < _NPUBBYTES + 18:
            raise DecodeError("S2: Text zu kurz (falsche Stufe gewählt oder unvollständig).")
        return self.open_s2_raw(raw)

    # ---- S1 ----
    def _s1_strict(self, text: str, fmt: int) -> str:
        if fmt == 3:
            return s1_decode(text, self.K1(), strict=True)
        seeds = self.alt_seeds()
        if seeds is None: raise IntegrityError("kein Altformat-Master")
        return alt_s14_decode(text, *seeds, self.p["cal_active"], self.p["cal_ts"], strict=True)

    def validate_s1(self, text: str) -> str:
        for fmt in (3, 2):
            try:
                return self._s1_strict(text, fmt)
            except IntegrityError:
                continue
        raise IntegrityError("S1 passt weder im neuen noch im Altformat")

    def decode_s1(self, text: str, hint: Optional[int], after_mac: bool) -> Tuple[str, int]:
        """Rückgabe (Klartext, Format 3|2). Passt die S1-Struktur weder im neuen noch im Altformat, gibt es eine
           harte DecodeError-Meldung – nie einen „decodierten“ Zeichensalat."""
        order = (2, 3) if hint == 2 else (3, 2)
        for fmt in order:
            try:
                return self._s1_strict(text, fmt), fmt
            except IntegrityError:
                continue
        if after_mac:
            raise DecodeError(S1_MISMATCH_AFTER_MAC)
        raise DecodeError(S1_MISMATCH_MSG + (QWERTZ32_HINT if looks_like_qwertz32(text) else ""))


_S3_NAMES = {3: "S3 v3", 2: "S3 Altformat (2.1, S6 v2)", 1: "S3 Altformat (2.0, S6 v1)"}
_S2_NAMES = {3: "S2 v3", 2: "S2 Altformat (2.x, S5)"}
_S1_NAMES = {3: "S1 v3", 2: "S1 Altformat (2.x, S1–S4)"}


def decode_job(p: dict) -> dict:
    try:
        return _decode_job(p)
    finally:
        clear_secret_caches()


def _audio_hint(p: dict) -> str:
    """Zusatzhinweis, wenn die Ursache sehr wahrscheinlich das Audio selbst ist (Töne zu nah für die Bitrate)."""
    rep_ = p.get("wav_report")
    if not p.get("wav_cands") or not rep_: return ""
    if rep_["f_hi"] - rep_["f_lo"] < rep_["bps"] or rep_["quality"] < 0.6:
        return (f" Hinweis: Das Audio ist kaum lesbar (Qualität {rep_['quality']:.2f}, gemessene Töne "
                f"{rep_['f_lo']:.0f}/{rep_['f_hi']:.0f} Hz bei {rep_['bps']:.0f} bps). Die beiden Töne müssen mindestens "
                "so weit auseinanderliegen wie die Bitrate – neu encodieren mit kleinerer Bitrate oder weiter "
                "auseinanderliegenden Tönen (z. B. bps 1000, f0 750, f1 2500).")
    return ""


def _decode_job(p: dict) -> dict:
    raw = p["raw"]
    if len(raw) > MAX_INPUT_CHARS: raise ValueError("Eingabe zu groß (über 16 Mio. Zeichen).")
    if not raw.strip(): raise ValueError("Eingabe ist leer.")
    u = p["until"]; check_libs(u)
    in_fmt = p.get("in_fmt", "auto")
    if in_fmt == "bin" and not looks_like_bits(raw):
        raise ValueError("Eingabe-Format „Binär“: nur 0/1 und Leerraum erlaubt (mind. 8 Bits).")
    is_bits = in_fmt == "bin" or (in_fmt == "auto" and looks_like_bits(raw))
    cal_day(p["cal_active"], p["cal_ts"])                        # Kalenderfehler sofort melden
    ctx = DecodeContext(p)
    cands = (p.get("wav_cands") or [("Eingabe", clean_bits(raw), None)]) if is_bits else None
    res = {"bits": clean_bits(raw) if is_bits else None, "info": ""}
    path = []; how = ""

    if u >= 2:
        # Stufe 2 oder 3 ist eine Eigenschaft der Daten: beide werden erkannt, egal welche gewählt ist.
        # Passt die Länge zu S3, wird zuerst S3 versucht (MAC entscheidet), sonst bzw. danach S2.
        def attempt(data, auto=True):
            s_ = data.decode("latin1") if isinstance(data, (bytes, bytearray)) else data
            raw_len = len(b32_qwertz_decode(s_.lower(), strip_foreign=True))
            err3 = None
            if s3_format(raw_len) is not None:
                try:
                    inner, f3 = ctx.open_s3(data, auto=auto)
                    return f3, ctx.open_s2_raw(inner, prefer_alt=(f3 != 3))
                except DecodeError as e:
                    err3 = e
            try:
                return None, ctx.open_s2(data)
            except DecodeError as e2:
                if err3 is not None: raise err3 from None   # Länge passte zu S3 -> dessen Ursache zählt
                if u == 3:
                    raise DecodeError(f"Weder S3 (die Länge passt zu keinem S3-Text) noch S2 ({e2})") from None
                raise
        try:
            if is_bits:
                (f3, (c1, f2)), how = auto_search(cands, attempt, min_frac=0.5, try_flips=p.get("auto_fix", True))
            else:
                try:
                    f3, (c1, f2) = attempt(raw, auto=False)
                except DecodeError as e:
                    raise DecodeError(str(e) + (S1_HINT if looks_like_s1_text(raw) else "")) from None
        except DecodeError as e:
            raise DecodeError(str(e) + _audio_hint(p)) from None
        if f3 is not None: path.append(_S3_NAMES[f3])
        path.append(_S2_NAMES[f2])
        found = 3 if f3 is not None else 2
        if found != u: path.insert(0, f"Stufe {found} erkannt (gewählt war {u})")
        plain, f1 = ctx.decode_s1(c1, hint=f2, after_mac=True)
    else:
        if is_bits:
            text, how, _ok = pick_s1_text(cands, p["inv"], p["rev"], p.get("auto_fix", True), validate=ctx.validate_s1)
        else:
            text = raw
        plain, f1 = ctx.decode_s1(text, hint=None, after_mac=False)
    path.append(_S1_NAMES[f1])
    res["plain"] = plain
    res["info"] = " → ".join(path) + (f"; Bits: {how}" if how else "")
    res["legacy"] = any("Altformat" in x for x in path)
    return res


# =====================================================================================================
# GUI
# =====================================================================================================
_TkBase = tk.Tk if _HAS_TK else object
_LEVEL_COLORS = {"ok": "#1d6b2a", "warn": "#b35900", "err": "#a00000", "": ""}


class App(_TkBase):
    def __init__(self):
        super().__init__()
        self.title(f"Tropfen {VERSION} — S1 · S2 · S3 + Binär & WAV + Schlüsselbund")
        self.geometry("1120x860"); self.minsize(900, 560)
        self._wav_state = None            # {"primary": bits, "cands": [...]} nach WAV-Laden
        self._busy_flag = False
        self._buttons = []
        self._generated = set()           # nur diese Werte hat Tropfen selbst gewürfelt -> exakte Stärkeangabe

        # scrollbarer Inhalt (kleine Bildschirme)
        self._canvas = tk.Canvas(self, highlightthickness=0)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y"); self._canvas.pack(side="left", fill="both", expand=True)
        main = ttk.Frame(self._canvas, padding=10)
        win = self._canvas.create_window((0, 0), window=main, anchor="nw")
        main.bind("<Configure>", lambda e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>", lambda e: self._canvas.itemconfigure(win, width=e.width))
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.bind_all("<Button-4>", self._on_wheel)          # Linux/X11
        self.bind_all("<Button-5>", self._on_wheel)

        top = ttk.Frame(main); top.pack(fill="x")
        s1_ok = _HAS_ARGON2 and _HAS_SCRYPT; s2_ok = s1_ok and _HAS_X; s3_ok = s2_ok and _AES_BACKEND is not None
        ready = " ".join(f"S{i} {'✅' if ok else '❌'}" for i, ok in ((1, s1_ok), (2, s2_ok), (3, s3_ok)))
        ttk.Label(top, text=f"Bereit: {ready}   [{CRYPTO_BACKEND}]")\
            .pack(side="left")
        ttk.Button(top, text="Hilfe / Dokumentation", command=self.show_help).pack(side="right")

        inl = ttk.Frame(main); inl.pack(fill="x", pady=(6, 0))
        ttk.Label(inl, text="Eingabe (Text/Code ODER Binär 0/1; WAV über „Laden…“):").pack(side="left")
        self.inFormat = tk.StringVar(value="auto")
        for key, lab in [("bin", "Binär"), ("text", "Text"), ("auto", "Auto")]:
            ttk.Radiobutton(inl, text=lab, value=key, variable=self.inFormat).pack(side="right", padx=4)
        ttk.Label(inl, text="Eingabe-Format:").pack(side="right", padx=4)
        self.input = tk.Text(main, height=6, wrap="word", font=("Segoe UI Emoji", 12), undo=True)
        self.input.pack(fill="x", pady=6)

        # ---- Schlüsselbund ----
        kb = ttk.LabelFrame(main, text="Schlüsselbund – Master S1/S2/S3 und Zusatzschlüssel in EINER Datei (.json oder .wav)")
        kb.pack(fill="x", pady=4)
        for txt, cmd in (("Alles neu erzeugen…", self.bundle_generate), ("Schlüsselbund speichern…", self.bundle_save),
                         ("Schlüsselbund laden…", self.bundle_load)):
            b = ttk.Button(kb, text=txt, command=cmd); b.pack(side="left", padx=6, pady=4); self._buttons.append(b)
        self.bundle_extras = tk.BooleanVar(value=True)
        ttk.Checkbutton(kb, text="Kalender & Audio mitspeichern", variable=self.bundle_extras).pack(side="left", padx=10)
        self.fingerprint = tk.StringVar(value="")
        ttk.Label(kb, textvariable=self.fingerprint, font=("Consolas", 10)).pack(side="right", padx=8)

        # ---- S1 / S2 / S3 ----
        self.master1 = tk.StringVar(value=DEFAULT_MASTER1)
        self.master2 = tk.StringVar(value=DEFAULT_MASTER2)
        self.master3 = tk.StringVar(value=DEFAULT_MASTER3)
        self.extra3 = tk.StringVar(value=DEFAULT_EXTRA3)
        self._strength_lbl = {}
        rows = (
            ("S1 – Verschleierung (intern getrennt: 1a Lexikon · 1b Permutation · 1c Digraph/Kalender · "
             "1d Feistel 10 Runden/Transposition/Maske)", "Master S1:", self.master1, "S1"),
            ("S2 – XChaCha20-Poly1305, eigener Schlüssel pro Nachricht (Argon2id + scrypt + HKDF)",
             "Master S2:", self.master2, "S2"),
            ("S3 – Hochsicherheit: SHAKE256 → XChaCha20-Poly1305 → AES-256 (Argon2id 320 MiB + scrypt, HMAC-SHA-512)",
             "Master S3:", self.master3, "S3"),
        )
        for title, label, var, key in rows:
            fr = ttk.LabelFrame(main, text=title); fr.pack(fill="x", pady=4)
            ttk.Label(fr, text=label, width=14, anchor="e").grid(row=0, column=0, padx=6, pady=4)
            ttk.Entry(fr, textvariable=var, width=60).grid(row=0, column=1, sticky="w")
            ttk.Button(fr, text="Würfeln", command=lambda v=var, k=key: self._roll(v, k)).grid(row=0, column=2, padx=6)
            lbl = ttk.Label(fr, text=""); lbl.grid(row=0, column=3, sticky="w", padx=6)
            self._strength_lbl[key] = (lbl, var)
            var.trace_add("write", lambda *a: self._refresh_secrets())
            if key == "S3":                                  # Zusatzschlüssel: frei eintippbar (Text, hex:…, datei:…)
                ttk.Label(fr, text="Zusatzschlüssel:", width=14, anchor="e").grid(row=1, column=0, padx=6, pady=4)
                ttk.Entry(fr, textvariable=self.extra3, width=60).grid(row=1, column=1, sticky="w")
                bx = ttk.Frame(fr); bx.grid(row=1, column=2, sticky="w")
                ttk.Button(bx, text="Würfeln", command=lambda: self._roll(self.extra3, "S3", "Zusatzschlüssel"))\
                    .pack(side="left", padx=(6, 2))
                ttk.Button(bx, text="Aus Datei…", command=self.extra_from_file).pack(side="left", padx=2)
                ttk.Button(bx, text="Leeren", command=lambda: self.extra3.set("")).pack(side="left", padx=2)
                self.extra_lbl = ttk.Label(fr, text=""); self.extra_lbl.grid(row=1, column=3, sticky="w", padx=6)
                self.extra3.trace_add("write", lambda *a: self._refresh_secrets())

        sel = ttk.Frame(main); sel.pack(fill="x", pady=4)
        ttk.Label(sel, text="Bis Stufe:").pack(side="left")
        self.until = tk.IntVar(value=2)
        ttk.Combobox(sel, textvariable=self.until, values=[1, 2, 3], state="readonly", width=4).pack(side="left", padx=6)
        self.until_note = tk.StringVar(value="")
        ttk.Label(sel, textvariable=self.until_note).pack(side="left", padx=10)

        calf = ttk.LabelFrame(main, text="Kalender (wirkt auf S1)")
        calf.pack(fill="x", pady=4)
        self.cal_active = tk.BooleanVar(value=False)
        ttk.Checkbutton(calf, text="Aktiv", variable=self.cal_active).pack(side="left", padx=6)
        ttk.Label(calf, text="Datum (YYYY-MM-DD oder DD.MM.YYYY; leer = heute beim Encodieren; beim Decodieren Pflicht):")\
            .pack(side="left", padx=6)
        self.cal_human = tk.StringVar(value="")
        ttk.Entry(calf, textvariable=self.cal_human, width=20).pack(side="left")

        fmt = ttk.LabelFrame(main, text="Ausgabe-Format"); fmt.pack(fill="x", pady=4)
        self.outFormat = tk.StringVar(value="text")
        for key, lab in [("text", "Text/Code"), ("bin", "Binär (0/1)"), ("wav", "Audio WAV")]:
            ttk.Radiobutton(fmt, text=lab, value=key, variable=self.outFormat).pack(side="left", padx=6)

        audio = ttk.LabelFrame(main, text="Audio (BFSK) & Bit-Optionen"); audio.pack(fill="x", pady=4)
        self.sr, self.bps = tk.StringVar(value="48000"), tk.StringVar(value="1000")
        self.f0, self.f1 = tk.StringVar(value="750"), tk.StringVar(value="2500")
        for label, var in (("sr", self.sr), ("bps", self.bps), ("f0(0)", self.f0), ("f1(1)", self.f1)):
            frm = ttk.Frame(audio); frm.pack(side="left", padx=6)
            ttk.Label(frm, text=label).pack(anchor="w"); ttk.Entry(frm, textvariable=var, width=9).pack()
        self.auto_fix = tk.BooleanVar(value=True)
        ttk.Checkbutton(audio, text="Automatisch anpassen & Bitfehler korrigieren (WAV-Messung, Varianten, Fehlerkorrektur – alle Stufen)",
                        variable=self.auto_fix).pack(side="left", padx=14)

        opts = ttk.Frame(main); opts.pack(fill="x", pady=2)
        self.bitInvert = tk.BooleanVar(value=False)
        self.bitReverse = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="Invertieren (1↔0)", variable=self.bitInvert).pack(side="left", padx=6)
        ttk.Checkbutton(opts, text="Rückwärts (Bits umkehren)", variable=self.bitReverse).pack(side="left", padx=6)

        btns = ttk.Frame(main); btns.pack(fill="x", pady=6)
        for txt, cmd in (("Encodieren", self.on_encode), ("Decodieren", self.on_decode),
                         ("Kopieren Ausgabe", self.copy_out), ("Speichern…", self.save_out),
                         ("Laden… (Text/WAV)", self.load_in)):
            b = ttk.Button(btns, text=txt, command=cmd); b.pack(side="left", padx=6); self._buttons.append(b)

        ttk.Label(main, text="Ausgabe:").pack(anchor="w")
        self.output = tk.Text(main, height=8, wrap="word", font=("Segoe UI Emoji", 12))
        self.output.pack(fill="x", pady=6)
        ttk.Label(main, text="Binärpuffer (nach Bit-Optionen):").pack(anchor="w")
        self.binbuf = tk.Text(main, height=4, wrap="none", font=("Consolas", 10))
        self.binbuf.pack(fill="x")

        self.status = tk.StringVar(value="Bereit.")
        self.status_lbl = ttk.Label(main, textvariable=self.status, wraplength=1040, justify="left")
        self.status_lbl.pack(anchor="w", pady=4)

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.until.trace_add("write", lambda *a: self._on_until())
        self._on_until(); self._refresh_secrets()

    # ---- Anzeige-Helfer ----
    def _on_wheel(self, e):
        w = self.winfo_containing(e.x_root, e.y_root)
        if isinstance(w, tk.Text): return                    # Textfelder scrollen selbst
        up = (getattr(e, "num", None) == 4) or (getattr(e, "delta", 0) > 0)
        self._canvas.yview_scroll(-1 if up else 1, "units")

    def _on_close(self):
        """Nicht schließen, solange gerechnet oder gespeichert wird (Hintergrund-Threads würden mitten im Schreiben
           beendet). Die Dateien selbst sind durch atomares Schreiben ohnehin geschützt."""
        if self._busy_flag:
            messagebox.showwarning("Bitte warten", "Tropfen rechnet oder speichert gerade. Bitte kurz warten und dann schließen.")
            return
        self.destroy()

    def _until_val(self) -> int:
        v = self.until.get()
        return v if v in (1, 2, 3) else 2

    def _on_until(self):
        self.until_note.set({1: "nur S1 – Verschleierung, KEIN kryptographischer Schutz",
                             2: "S1 + S2 – verschlüsselt mit Master S2",
                             3: "S1 + S2 + S3 – Hochsicherheit, braucht zusätzlich Master S3 und Zusatzschlüssel"}
                            [self._until_val()])

    _DEFAULTS = {"S1": DEFAULT_MASTER1, "S2": DEFAULT_MASTER2, "S3": DEFAULT_MASTER3}

    def _extra_bytes(self) -> Optional[bytes]:
        """Zusatzschlüssel-Bytes aus dem Feld (ValueError bei kaputtem hex:/datei:-Wert)."""
        return parse_extra(self.extra3.get())

    def _refresh_secrets(self):
        try:
            extra = self._extra_bytes(); extra_err = None
        except ValueError as e:
            extra, extra_err = None, str(e)
        gen = self._generated
        for key, (lbl, var) in self._strength_lbl.items():
            if key == "S3" and not extra_err:
                b, known = s3_bits(var.get(), self.extra3.get(), var.get() in gen, self.extra3.get() in gen)
                txt, lvl = strength_text(b)
                if self.extra3.get():
                    txt = txt.replace(" Bit", " Bit (mit Zusatzschlüssel)" if known else
                                      " Bit + Zusatzschlüssel (Stärke nicht schätzbar)", 1)
            else:
                txt, lvl = strength_text(estimate_bits(var.get(), var.get() in gen))
            if var.get() == self._DEFAULTS[key] and (key != "S3" or self.extra3.get() in ("", DEFAULT_EXTRA3)):
                txt, lvl = "Standardwerte – öffentlich bekannt, schützen nicht", "err"
            lbl.configure(text=txt, foreground=_LEVEL_COLORS[lvl])
        if extra_err:
            self.extra_lbl.configure(text="ungültig", foreground=_LEVEL_COLORS["err"])
            self.fingerprint.set("Fingerabdruck: – (Zusatzschlüssel ungültig)")
            return
        self.extra_lbl.configure(text="— keiner —" if extra is None else f"Kennung {sha256(extra).hex()[:8].upper()}",
                                 foreground="")
        self.fingerprint.set("Fingerabdruck: " + bundle_fingerprint(self.master1.get(), self.master2.get(),
                                                                   self.master3.get(), extra))

    def _new_secret(self, key: str) -> str:
        v = generate_secret(GEN_GROUPS[key]); self._generated.add(v)
        return v

    def _roll(self, var, key, what: str = ""):
        var.set(self._new_secret(key))
        self._set_status(f"{what or 'Master ' + key}: neues Zufallsgeheimnis (≈{generated_bits(GEN_GROUPS[key]):.0f} Bit) – "
                         "im Schlüsselbund speichern oder notieren.", "warn")

    def extra_from_file(self):
        fp = filedialog.askopenfilename(title="Datei als Zusatzschlüssel wählen (Inhalt wird gehasht)")
        if not fp: return
        try:
            self.extra3.set(EXTRA_PREFIX_FILE + keyfile_digest(fp).hex())
        except (OSError, ValueError) as e:
            self._fail("Zusatzschlüssel", e); return
        self._set_status(f"Zusatzschlüssel aus „{os.path.basename(fp)}“ übernommen (SHA-512 der Datei).", "ok")

    def _set_status(self, msg: str, level: str = ""):
        self.status.set(msg)
        self.status_lbl.configure(foreground=_LEVEL_COLORS.get(level, ""))

    def _set_text(self, widget, s: str):
        widget.delete("1.0", "end"); widget.insert("1.0", s)

    def _num(self, var, name: str, typ):
        try:
            return typ(str(var.get()).strip().replace(",", "."))
        except ValueError:
            raise ValueError(f"Audio: „{name}“ ist keine gültige Zahl.") from None

    def _audio(self) -> dict:
        return {"sr": self._num(self.sr, "sr", int), "bps": self._num(self.bps, "bps", int),
                "f0": self._num(self.f0, "f0", float), "f1": self._num(self.f1, "f1", float)}

    def _collect(self, encode: bool) -> dict:
        """Liest ALLE Eingaben im GUI-Thread (der Hintergrund-Thread fasst Tk nicht an)."""
        cal_active = self.cal_active.get()
        if cal_active and encode and not self.cal_human.get().strip():
            self.cal_human.set(datetime.date.today().strftime("%Y-%m-%d"))
        cal_ts = parse_human_date(self.cal_human.get()) if cal_active else None
        if cal_active and cal_ts is None:
            raise ValueError("Kalender ist aktiv: bitte dasselbe Datum eintragen, das beim Encodieren benutzt wurde.")
        p = {"raw": self.input.get("1.0", "end-1c"), "in_fmt": self.inFormat.get(), "until": self._until_val(),
             "master1": self.master1.get(), "master2": self.master2.get(),
             "master3": self.master3.get(), "extra3": self._extra_bytes(),
             "cal_active": cal_active, "cal_ts": cal_ts,
             "inv": self.bitInvert.get(), "rev": self.bitReverse.get(),
             "out_fmt": self.outFormat.get(), "auto_fix": self.auto_fix.get(), **self._audio()}
        if encode and p["out_fmt"] == "wav":
            check_audio_encodable(p["sr"], p["bps"], p["f0"], p["f1"])
        st = self._wav_state
        use = bool(st and not encode and st["primary"] == clean_bits(p["raw"]))
        p["wav_cands"] = st["cands"] if use else None
        p["wav_report"] = st.get("rep") if use else None
        return p

    def _weak_hint(self, p: dict) -> str:
        weak = []
        if p["master1"] == DEFAULT_MASTER1 or estimate_bits(p["master1"]) < 40: weak.append("S1")
        if p["until"] >= 2 and (p["master2"] == DEFAULT_MASTER2 or estimate_bits(p["master2"]) < 40): weak.append("S2")
        if p["until"] == 3 and s3_bits(p["master3"], self.extra3.get())[0] < 40: weak.append("S3")
        elif p["until"] == 3 and p["master3"] == DEFAULT_MASTER3 and self.extra3.get() in ("", DEFAULT_EXTRA3):
            weak.append("S3")
        return f"  ⚠ Schwaches/Standard-Geheimnis bei {', '.join(weak)}." if weak else ""

    def _run_bg(self, busy_msg: str, work, done):
        """work() läuft im Hintergrund (rechnet nur), done(result, error) danach im GUI-Thread."""
        if self._busy_flag: return
        self._busy_flag = True
        for b in self._buttons: b.configure(state="disabled")
        self._set_status(busy_msg)
        self.configure(cursor="watch")
        box = {}

        def runner():
            try: box["ok"] = work()
            except Exception as e: box["err"] = e          # wird im GUI-Thread angezeigt, nie verschluckt
        th = threading.Thread(target=runner, daemon=True); th.start()

        def poll():
            if th.is_alive():
                self.after(40, poll); return
            self._busy_flag = False
            for b in self._buttons: b.configure(state="normal")
            self.configure(cursor="")
            done(box.get("ok"), box.get("err"))
        self.after(40, poll)

    def _fail(self, title: str, err: Exception):
        self._set_status(f"{title}: {err}", "err")
        messagebox.showerror(title, str(err))

    # ---- Schlüsselbund ----
    def bundle_generate(self):
        has = (self.master1.get() not in ("", DEFAULT_MASTER1) or self.master2.get() not in ("", DEFAULT_MASTER2)
               or self.master3.get() not in ("", DEFAULT_MASTER3) or self.extra3.get() not in ("", DEFAULT_EXTRA3))
        if has and not messagebox.askyesno("Alles neu erzeugen",
                                           "Master S1, S2, S3 und der Zusatzschlüssel werden ersetzt.\n"
                                           "Nachrichten, die damit verschlüsselt wurden, sind danach nur noch mit dem "
                                           "alten Schlüsselbund lesbar. Fortfahren?"):
            return
        self.master1.set(self._new_secret("S1")); self.master2.set(self._new_secret("S2"))
        self.master3.set(self._new_secret("S3")); self.extra3.set(self._new_secret("S3"))
        self._set_status("Neue Geheimnisse erzeugt (S1/S2 je ≈175 Bit, S3 ≈262 Bit + Zusatzschlüssel ≈262 Bit). "
                         "Jetzt als EINE Datei speichern.", "warn")
        self.bundle_save()

    def bundle_save(self):
        fp = filedialog.asksaveasfilename(title="Schlüsselbund speichern", defaultextension=".json",
                                          filetypes=[("Schlüsselbund (Text)", ".json"), ("Schlüsselbund (Audio)", ".wav"),
                                                     ("Alle Dateien", "*.*")])
        if not fp: return
        try:
            audio = self._audio()
            if fp.lower().endswith(".wav"): check_audio_encodable(**audio)
            b = bundle_make(self.master1.get(), self.master2.get(), self.master3.get(), self.extra3.get(),
                            cal_active=self.cal_active.get() if self.bundle_extras.get() else None,
                            cal_date=self.cal_human.get().strip() if self.bundle_extras.get() else "",
                            audio=audio if self.bundle_extras.get() else None)
        except ValueError as e:
            self._fail("Schlüsselbund speichern", e); return

        def work():
            data = bundle_to_wav(b, **audio) if fp.lower().endswith(".wav") else bundle_to_json(b).encode("utf-8")
            write_private_file(fp, data)
            return len(data)

        def done(n, err):
            if err is not None: self._fail("Schlüsselbund speichern", err); return
            self._set_status(f"Schlüsselbund gespeichert: {os.path.basename(fp)} ({n // 1024 or 1} KiB) – "
                             f"Fingerabdruck {b['fingerabdruck']}. Die Datei ist NICHT verschlüsselt: wer sie hat, kann alles lesen.",
                             "warn")
        self._run_bg("Speichere Schlüsselbund …", work, done)

    def bundle_load(self):
        fp = filedialog.askopenfilename(title="Schlüsselbund laden",
                                        filetypes=[("Schlüsselbund", ".json .wav .txt"), ("Alle Dateien", "*.*")])
        if not fp: return
        try:
            audio = self._audio()
        except ValueError as e:
            self._fail("Schlüsselbund laden", e); return

        def done(res, err):
            if err is not None: self._fail("Schlüsselbund laden", err); return
            d, warn, how = res
            self.master1.set(d["s1_master"]); self.master2.set(d["s2_master"]); self.master3.set(d["s3_master"])
            self.extra3.set(d["extra_text"])
            if d["calendar"] is not None:
                self.cal_active.set(d["calendar"][0]); self.cal_human.set(d["calendar"][1])
            if d["audio"]:
                for var, k in ((self.sr, "sr"), (self.bps, "bps"), (self.f0, "f0"), (self.f1, "f1")):
                    var.set(str(d["audio"][k]))
            msg = f"Schlüsselbund geladen ({how}) – Fingerabdruck {d['fingerprint']}."
            if warn:
                self._set_status(msg + " ⚠ " + warn, "warn"); messagebox.showwarning("Schlüsselbund", warn)
            else:
                self._set_status(msg, "ok")
        self._run_bg("Lade Schlüsselbund …", lambda: bundle_load(fp, audio["bps"], audio["f0"], audio["f1"]), done)

    # ---- Aktionen ----
    def on_encode(self):
        try:
            p = self._collect(encode=True)
        except ValueError as e:
            self._fail("Fehler (Encodieren)", e); return

        def done(res, err):
            if err is not None: self._fail("Fehler (Encodieren)", err); return
            self._wav_state = None
            self._set_text(self.binbuf, res["bits"])
            fmt = p["out_fmt"]
            self._set_text(self.output, res["bits"] if fmt == "bin" else res["code"])
            note = (f" ({res['note']})" if res["note"] else "") + self._weak_hint(p)
            lvl = "warn" if "⚠" in note else "ok"
            if fmt == "wav":
                fp = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV", ".wav")])
                if not fp:
                    self._set_status("Encodiert – WAV nicht gespeichert (abgebrochen)." + note, "warn"); return
                try:
                    write_private_file(fp, res["wav"])
                except OSError as e:
                    self._fail("WAV speichern", e); return
                eff = effective_bps(p["sr"], p["bps"])
                rate = "" if abs(eff - p["bps"]) < 1e-9 else f" (tatsächliche Bitrate {eff:.2f} bps, da {int(p['sr'] / p['bps'])} Samples/Bit)"
                self._set_status(f"Bis Stufe {p['until']} encodiert, Selbsttest OK, WAV gespeichert{rate}." + note, lvl)
            else:
                self._set_status(f"Bis Stufe {p['until']} encodiert ({'Binär' if fmt == 'bin' else 'Text'}), "
                                 "Selbsttest OK." + note, lvl)
        self._run_bg("Rechne (Argon2id + scrypt" + (", S3 320 MiB" if p["until"] == 3 else "") + ") …",
                     lambda: encode_job(p), done)

    def on_decode(self):
        try:
            p = self._collect(encode=False)
        except ValueError as e:
            self._fail("Fehler (Decodieren)", e); return

        def done(res, err):
            if err is not None:
                self._set_text(self.output, "")              # kein altes Ergebnis stehen lassen
                self._fail("Fehler (Decodieren)", err); return
            if res["bits"] is not None: self._set_text(self.binbuf, res["bits"])
            self._set_text(self.output, res["plain"])
            self._set_status(f"Decodiert, alle Prüfungen OK. [{res['info']}]" +
                             ("  (Altformat Tropfen 2.x erkannt – neu verschlüsseln empfohlen)" if res["legacy"] else ""),
                             "ok")
        self._run_bg("Rechne (Argon2id + scrypt / Auto-Suche) …", lambda: decode_job(p), done)

    def copy_out(self):
        s = self.output.get("1.0", "end-1c")
        if not s: return
        self.clipboard_clear(); self.clipboard_append(s); self.update()
        self._set_status("Ausgabe kopiert.")

    def save_out(self):
        s = self.output.get("1.0", "end-1c")
        if not s: messagebox.showwarning("Hinweis", "Keine Ausgabe zum Speichern."); return
        fp = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text", ".txt")])
        if not fp: return
        try:
            write_private_file(fp, s.encode("utf-8"))
        except OSError as e:
            self._fail("Speichern", e); return
        self._set_status("Gespeichert.")

    def load_in(self):
        fp = filedialog.askopenfilename(filetypes=[("Text/WAV", ".txt .wav"), ("Alle Dateien", "*.*")])
        if not fp: return
        if not fp.lower().endswith(".wav"):
            try:
                if os.path.getsize(fp) > MAX_TEXT_BYTES:
                    raise ValueError(f"Datei zu groß (Grenze {MAX_TEXT_BYTES >> 20} MiB).")
                with open(fp, "r", encoding="utf-8-sig", newline="") as f: txt = f.read()
            except (OSError, UnicodeDecodeError, ValueError) as e:
                self._fail("Laden fehlgeschlagen", e); return
            self._set_text(self.input, txt); self._wav_state = None
            self._set_status("Text geladen."); return
        try:
            a = self._audio()
        except ValueError as e:
            self._fail("Laden fehlgeschlagen", e); return
        auto = self.auto_fix.get()                 # im GUI-Thread lesen – der Hintergrund-Thread fasst Tk nie an

        def done(res, err):
            if err is not None: self._fail("Laden fehlgeschlagen", err); return
            cands, info, rep = res
            bits = clean_bits(cands[0][1])
            self._set_text(self.input, bits); self._set_text(self.binbuf, bits)
            self.inFormat.set("auto")
            self._wav_state = {"primary": bits, "cands": cands, "rep": rep}
            warn = ""
            if rep:      # gemessene Werte übernehmen: sr/bps sind exakt messbar, die Töne nur ungefähr
                self.sr.set(str(int(rep["sr"]))); self.bps.set(str(int(rep["bps_field"])))
                lo_, hi_ = rep["f_lo"], rep["f_hi"]
                cur_lo, cur_hi = sorted((a["f0"], a["f1"]))
                if abs(lo_ - cur_lo) > 0.2 * cur_lo or abs(hi_ - cur_hi) > 0.2 * cur_hi:   # andere Töne als eingestellt
                    if a["f0"] <= a["f1"]: self.f0.set(f"{lo_:.0f}"); self.f1.set(f"{hi_:.0f}")
                    else: self.f0.set(f"{hi_:.0f}"); self.f1.set(f"{lo_:.0f}")
                if hi_ - lo_ < rep["bps"] or rep["quality"] < 0.6:
                    warn = (f" ⚠ Audio kaum lesbar: Töne {lo_:.0f}/{hi_:.0f} Hz liegen zu nah für {rep['bps']:.0f} bps "
                            f"(Qualität {rep['quality']:.2f}).")
            self._set_status("WAV→Binär geladen. " + info + " – jetzt „Decodieren“." + warn, "warn" if warn else "")
        self._run_bg("Analysiere Audio …",
                     lambda: wav_load(fp, auto, a["bps"], a["f0"], a["f1"]), done)

    def show_help(self):
        t = tk.Toplevel(self); t.title(f"Hilfe & Dokumentation — Tropfen {VERSION}"); t.geometry("980x820")
        sb = ttk.Scrollbar(t, orient="vertical")
        txt = tk.Text(t, wrap="word", yscrollcommand=sb.set, padx=12, pady=8, font=("Segoe UI", 10))
        sb.configure(command=txt.yview); sb.pack(side="right", fill="y"); txt.pack(fill="both", expand=True)
        txt.tag_configure("h1", font=("Segoe UI", 15, "bold"), spacing1=6, spacing3=6)
        txt.tag_configure("h2", font=("Segoe UI", 12, "bold"), spacing1=10, spacing3=3)
        txt.tag_configure("code", font=("Consolas", 9))
        for line in HELP_TEXT.strip("\n").split("\n"):
            num = line.partition(". ")[0]
            tag = ("h1" if line.startswith("TROPFEN") else "h2" if num.isdigit() and line[:1].isdigit()
                   else "code" if line.startswith("    |") else None)
            txt.insert("end", line + "\n", tag or ())
        txt.configure(state="disabled")


HELP_TEXT = r"""
TROPFEN 3.2 – DOKUMENTATION

Inhalt: 1. Überblick · 2. Schnellstart · 3. Die drei Stufen · 4. Geheimnisse & Schlüsselableitung · 5. Schlüsselbund ·
6. Kalender · 7. Eingabe & Ausgabe · 8. Audio (WAV) · 9. Automatische Korrektur · 10. Decodieren & Altformate ·
11. Meldungen · 12. Sicherheit · 13. Technische Referenz · 14. Installation · 15. Standardwerte

1. Überblick
Tropfen verwandelt Text in Geheimtext – wahlweise als Zeichen, als 0/1-Bits oder als Ton (WAV) – und wieder zurück.
Es gibt drei Stufen, die aufeinander aufbauen („Bis Stufe“):
   • Stufe 1 = S1: Verschleierung (vier interne Schritte 1a–1d). Sieht aus wie Buchstabensalat, ist aber KEINE moderne
     Verschlüsselung. Allein nur für Spielereien geeignet.
   • Stufe 2 = S1 + S2: echte Verschlüsselung (XChaCha20-Poly1305) mit Master S2.
   • Stufe 3 = S1 + S2 + S3: Hochsicherheit mit Master S3 und Zusatzschlüssel, drei Chiffren
     verschiedener Bauart hintereinander.
Alle Geheimnisse lassen sich als EINE Datei speichern und laden (Schlüsselbund, als .json oder als .wav).
Nachrichten aus Tropfen 2.0/2.1 werden beim Decodieren automatisch erkannt (alte Stufe 4/5/6 = neue Stufe 1/2/3).

2. Schnellstart
   1) „Alles neu erzeugen…“ klicken: erzeugt Master S1, Master S2, Master S3 und einen Zusatzschlüssel und
      fragt gleich nach dem Speicherort des Schlüsselbunds (.json für Text, .wav für Audio).
   2) Den Schlüsselbund dem Gegenüber geben (USB-Stick, persönlich …). Zum Abgleich den „Fingerabdruck“ vorlesen –
      beide Seiten müssen denselben sehen.
   3) Text eingeben, „Bis Stufe“ wählen (empfohlen: 3), Ausgabe-Format wählen, „Encodieren“.
   4) Das Gegenüber lädt denselben Schlüsselbund, fügt den Geheimtext (oder die WAV über „Laden…“) ein, wählt dieselbe
      Stufe und klickt „Decodieren“.
Tipp: Die Statuszeile sagt nach jedem Schritt, was passiert ist und welche Formate erkannt wurden.

3. Die drei Stufen
S1 – Verschleierung (intern getrennt, nach außen eine Stufe)
   1a Lexikon: jeder Buchstabe a–z, ä, ö, ü, ß und jede Ziffer wird ein Symbol (⚘ ⚱ ⚚ …); Großbuchstaben bekommen ⇧ davor.
      Alle anderen Zeichen (Leerzeichen, Satzzeichen, é, Emoji …) bleiben unverändert stehen.
   1b Permutation: die 30 Buchstaben- und 10 Ziffernsymbole werden mit einem Schlüssel aus Master S1 vertauscht.
   1c Digraph: jedes Symbol wird ein Paar aus zwei QWERTZ-Buchstaben (676 mögliche Paare, 40 benutzt); ⇧ wird zum
      großen ersten Buchstaben. Ist der Kalender aktiv, wird das Buchstaben-Alphabet je nach Datum gedreht.
   1d Feistel/Transposition/Maske: jede Buchstabenfolge wird paarweise durch ein Feistel-Netz mit 10 Runden über
      Z₂₆ geschickt, dann in eine Tabelle mit 5–12 Spalten geschrieben und spaltenweise in zufälliger Reihenfolge
      gelesen, danach maskiert (Verschiebung) und mit 1–2 Füllpaaren aufgefüllt (ein großer zweiter Buchstabe
      bedeutet „2 Füllpaare“). Jede Buchstabenfolge (jedes Wort) bekommt eigene Masken und eine eigene Tabelle.
   Alle Zufallsentscheidungen kommen aus SHAKE256 mit eigenen, per HKDF getrennten Schlüsseln je Teilschritt.
   Beim Decodieren prüft Tropfen jede Eigenschaft, die der Encoder fest erzeugt (gültige Paare, Füllpaar-Anzahl,
   Kleinschreibung der Füllpaare …). Falscher Master oder falsches Datum fällt so fast immer auf. Das ist eine
   Plausibilitätsprüfung, KEIN Manipulationsschutz: ein gezielt veränderter S1-Text kann trotzdem „gültig“ sein.
S2 – XChaCha20-Poly1305
   Aus Master S2 entsteht ein Wurzelschlüssel (siehe 4.). Für jede Nachricht wird eine zufällige 24-Byte-Nonce gezogen
   und daraus per HKDF ein eigener Nachrichtenschlüssel abgeleitet. Verschlüsselt wird der S1-Text samt 8–64 Byte
   Zufallsfüllung; Poly1305 erkennt jede Veränderung. Ausgabe: QWERTZ32-Text aus den Zeichen qwertz…m und 2–7.
S3 – Hochsicherheit
   Master S3 + Zusatzschlüssel → pro Nachricht zufälliges 256-Bit-Salt → Argon2id (320 MiB) → scrypt
   (128 MiB) → HKDF → vier unabhängige Schlüssel. Der S2-Text wird auf ein Vielfaches von 256 Byte aufgefüllt
   (versteckt die Länge) und dann dreifach verschlüsselt:
      Schicht 1: SHAKE256-Schlüsselstrom (Keccak/SHA-3 – Schwamm-Bauart)
      Schicht 2: XChaCha20-Poly1305 (ARX-Bauart)
      Schicht 3: AES-256 im CTR-Modus (SPN-Bauart) – neu „oben drauf“
   Darüber liegt ein HMAC-SHA-512-Tag (256 Bit), der zugleich den Schlüssel bindet (Key-Commitment).
   Das Salt steht dreimal im Geheimtext; Bitfehler darin werden per Mehrheitsentscheid behoben. Weichen die Kopien
   um mehr als 96 Bit voneinander ab, ist es kein S3-Text – dann bricht Tropfen VOR der teuren Ableitung ab.
   Bricht eine der drei Chiffren-Familien, schützen die beiden anderen weiter.

4. Geheimnisse & Schlüsselableitung
   • Es gibt KEINE Mindestlängen mehr. Jedes Geheimnis ist erlaubt, auch ein leeres. Die Stärkeanzeige neben jedem
     Feld färbt sich rot/orange bei schwachen Werten. Für echte Sicherheit: ≥ 80 Bit (S1/S2) bzw. ≥ 128 Bit
     (S3: Master S3 und Zusatzschlüssel zusammen); „sehr stark“ (≥ 256 Bit) bleibt auch gegen Grover ≥ 128 Bit.
   • Die Anzeige ist nur bei Werten EXAKT, die Tropfen in dieser Sitzung selbst gewürfelt hat. Alles andere ist eine
     grobe, eher zu optimistische Schätzung: sie kennt keine Wörter, Namen oder Geburtstage. Gleiche Texte in
     Master S3 und Zusatzschlüssel zählen nur einmal. hex:/datei:-Werte werden nicht geschätzt.
   • „Würfeln“ erzeugt ein zufälliges Geheimnis: S1/S2 6 Gruppen à 5 Zeichen (≈175 Bit), Master S3 und
     Zusatzschlüssel je 9 Gruppen (≈262 Bit).
     Das Alphabet lässt verwechselbare Zeichen (I, O, l, 0, 1) weg.
   • Ableitung für S1 und S2 (aus dem Master, deterministisch):
    |  Master (Unicode-NFKC) → Argon2id (125 MiB, 2 Durchläufe, 4 Lanes) → scrypt (N=2¹⁷, r=8: 128 MiB)
    |  → HKDF-SHA-512 → 512-Bit-Wurzelschlüssel → per HKDF je Teilschritt eigene Schlüssel
     Die zwei speicherharten Verfahren laufen HINTEREINANDER: wer rät, muss pro Versuch beide bezahlen.
     Wichtig: Keine Ableitung macht ein kurzes Geheimnis sicher. Sie macht jeden Rateversuch nur teuer
     (etwa 0,6 s und 128 MiB je Versuch und Stufe). Ein Geheimnis aus 4 Ziffern ist trotzdem in Stunden gefunden.
   • Abgeleitete Schlüssel werden nur während EINES Vorgangs (Encodieren/Decodieren) zwischengespeichert – damit
     Selbsttest und Auto-Korrektur Argon2id nicht tausendfach neu rechnen – und danach verworfen. Jeder neue
     Klick rechnet die Ableitung neu (etwa 0,6 s je Stufe, S3 zusätzlich etwa 1,4 s).
   • Master S3 (hieß in 3.0 „Passphrase S3“): das Hauptgeheimnis von Stufe 3.
   • Zusatzschlüssel (nur S3): ein Feld zum Eintippen, das in die S3-Ableitung eingeht. Erlaubt sind:
    |  beliebiger Text        → SHA-512(Domain | Text)        z. B. ÖLLERS55
    |  hex:<128 Hex-Zeichen>  → genau diese 64 Byte           (Zusatzschlüssel aus einem 3.0-Schlüsselbund)
    |  datei:<128 Hex>        → SHA-512-Wert einer Datei      („Aus Datei…“ füllt das aus; = 2.x-Schlüsseldatei)
     Ein datei:-Wert ist nur so geheim wie die Datei: der Hash eines Dokuments, das andere auch haben (Foto aus dem
     Netz, PDF), schützt nicht.
     „Würfeln“ erzeugt einen zufälligen, „Leeren“ entfernt ihn (dann zählt nur Master S3). Die „Kennung“ daneben
     ist ein kurzer Prüfwert zum Vergleichen; bei einem kaputten hex:/datei:-Wert steht dort „ungültig“.

5. Schlüsselbund (eine Datei für alles)
   Enthält: Master S1, Master S2, Master S3, Zusatzschlüssel (genau wie im Feld), Fingerabdruck, Erstellungszeit und – wenn
   „Kalender & Audio mitspeichern“ an ist – Kalender (an/aus, Datum) und Audio-Werte (sr, bps, f0, f1).
   • .json: lesbarer Text (UTF-8). Eine Prüfsumme erkennt VERSEHENTLICHE Beschädigung; wurde die Datei von Hand geändert, wird sie
     trotzdem geladen und es erscheint eine Warnung.
   • .wav: derselbe Inhalt, komprimiert, als BFSK-Ton mit den aktuellen Audio-Werten. Der Rahmen
    |  "TRSB" | Version | Länge | zlib(JSON) | SHA-256[0:8]
     steht dreimal hintereinander. Beim Laden misst Tropfen den Ton selbst (wie bei Nachrichten), probiert
     Invertierung, Rückwärts und alle Bit-Versätze und vereint die drei Kopien per Mehrheitsentscheid. Fehler, die
     nicht in zwei Kopien an derselben Stelle liegen, werden so korrigiert.
   • Schlüsselbünde aus Tropfen 3.0 (Version 3, mit „s3_passphrase“) werden weiterhin geladen; der Zusatzschlüssel
     erscheint dann als „hex:…“ – alle 3.0-Nachrichten bleiben lesbar, der Fingerabdruck bleibt gleich.
   • Fingerabdruck: 16 Hex-Zeichen aus allen vier Geheimnissen. Gleicher Fingerabdruck = gleiche Schlüssel.
   • Prüfsumme und Fingerabdruck sind KEIN Schutz gegen absichtliche Änderung: wer die Datei verändern kann, kann
     beide neu berechnen. Deshalb den Fingerabdruck über einen ANDEREN Weg vergleichen (Telefon, persönlich) als
     den, über den der Schlüsselbund kam – stimmt er, wurde unterwegs nichts ausgetauscht.
   • ACHTUNG: Der Schlüsselbund ist NICHT verschlüsselt (auch nicht als .wav – Ton ist nur eine andere Schreibweise).
     Wer die Datei hat, kann alle Nachrichten lesen. Unter Linux/macOS legt Tropfen sie nur für den eigenen
     Benutzer lesbar an (Rechte 600). Sicher aufbewahren, nicht zusammen mit den Nachrichten verschicken.

6. Kalender
   Aktiv = das Datum wird Teil des S1-Schlüssels (inkl. Jahr) und dreht das Digraph-Alphabet. Encodieren und
   Decodieren brauchen dasselbe Datum. Beim Encodieren wird ein leeres Feld mit dem heutigen Datum gefüllt; beim
   Decodieren ist das Datum Pflicht (es wird nie geraten). Formate: YYYY-MM-DD oder DD.MM.YYYY (Uhrzeit wird ignoriert).

7. Eingabe & Ausgabe
   • Eingabe-Format „Auto“: eine reine 0/1-Folge (Vielfaches von 8, gültiges UTF-8) gilt als Bits, sonst Text.
     „Text“ bzw. „Binär“ erzwingt die Deutung (z. B. um den Text „01000001“ selbst zu verschlüsseln).
   • Ausgabe-Format: Text/Code, Binär (0/1) oder Audio WAV (Speicherort wird abgefragt).
   • Bit-Optionen „Invertieren“ und „Rückwärts“ wirken auf die Bit-Ausgabe; beim Decodieren werden sie mit
     „Automatisch anpassen“ ohnehin selbst erkannt.
   • Leerzeichen und Zeilenumbrüche am Anfang/Ende bleiben exakt erhalten (auch beim Kopieren/Speichern).

8. Audio (WAV, BFSK)
   Jedes Bit wird ein kurzer Ton: f0 für 0, f1 für 1, bps Bits pro Sekunde, Abtastrate sr; vorn und hinten 0,1 s Stille.
   Regeln: f0 ≠ f1, beide unter sr/2, mindestens 4 Samples pro Bit und beim Encodieren |f1 − f0| ≥ bps – liegen die
   Töne näher beieinander als die Bitrate, lassen sie sich innerhalb eines Bits nicht unterscheiden (Beispiel:
   2400 bps mit 750/2500 Hz ergibt Hunderte Bitfehler). Für hohe Bitraten die Töne weiter auseinander legen,
   z. B. 2400 bps mit f0 1200 / f1 6000.
   Jedes Bit bekommt ganzzahlig int(sr/bps) Samples – geht das nicht auf (z. B. 44100/1000 = 44), ist die echte
   Bitrate etwas anders (1002,3 bps); die Statuszeile nennt sie dann. Grenzen: WAV bis 512 MiB, sr bis 384 kHz.
   Beim Laden einer WAV misst Tropfen selbst: Abtastrate, beide Töne, Bitrate, Takt und Versatz, leichte
   Tempo-Abweichung, Lautstärke, Mono/Stereo, 8/16/24/32-Bit/Float. Gemessene Werte werden in die Felder eingetragen.
   Geprüft gegen: Rauschen, Umrechnung auf 44,1 kHz, ±1,5 % Tempo, leiser Stereo-24-Bit, abgeschnittener Anfang.

9. Automatische Korrektur („Automatisch anpassen & Bitfehler korrigieren“)
   Gilt jetzt für ALLE Stufen, auch S3. Bei Bits/Audio wird probiert: jeder Kandidat aus der Audio-Messung ×
   Invertieren × Rückwärts × 8 Bit-Versätze. Bei Stufe 2 und 3 entscheidet die Prüfsumme (Poly1305 bzw. HMAC) –
   es wird nichts geraten, ein Treffer ist sicher richtig. Danach Bitfehler-Korrektur:
   • „sichtbare“ Fehler (ein Zeichen ist kein QWERTZ32-Zeichen mehr): bis zu 4 Bit-Flips, bevorzugt an unsicheren Bits;
   • zusätzlich EIN „unsichtbarer“ Fehler (ein gültiges Zeichen wird zu einem anderen gültigen Zeichen);
   • S3: Fehler im Salt behebt der Mehrheitsentscheid sofort. Argon2id läuft höchstens für 3 verschiedene Salts.
   Grenze: zwei oder mehr unsichtbare Fehler sind ohne zusätzliche Fehlerkorrektur-Codes nicht behebbar.
   Bei Stufe 1 gibt es keine Prüfsumme: Kandidaten werden nach Plausibilität sortiert und mit der S1-Strukturprüfung
   bestätigt. Die Fehlerkorrektur sucht höchstens 45 Sekunden, meist nur wenige Sekunden. Ein falscher Schlüssel
   zeigt sich bei Bits/Audio deshalb erst nach dieser Suche (bei Text-Eingabe sofort).

10. Decodieren & Altformate
   Ist „Bis Stufe“ 2 oder 3, erkennt Tropfen selbst, ob die Nachricht Stufe 2 oder 3 ist (die Statuszeile sagt es).
   Jede Stufe erkennt ihr Format selbst:
   • S3: an der Länge (Tropfen 3.0, 2.1 = „S6 v2“, 2.0 = „S6 v1“).
   • S2: neues Format zuerst, sonst Tropfen-2.x-„S5“ (Master S2 = alter Master S5).
   • S1: neues Format zuerst, sonst Tropfen-2.x-„S1–S4“ (Master S1 = alter Master S1–S4).
   Die Statuszeile zeigt den erkannten Weg, z. B. „S3 v3 → S2 v3 → S1 v3“. Altformate werden nur gelesen. Neu
   verschlüsseln erzeugt immer das sichere 3.0-Format.

11. Meldungen – was sie bedeuten
   • „S2: Prüfsumme (Poly1305) passt nicht“ → Master S2 falsch, falsche Stufe oder Text beschädigt.
   • „S3: Prüfsumme (HMAC-SHA-512) passt nicht“ → Master S3/Zusatzschlüssel falsch oder Text verändert.
   • „Zusatzschlüssel: nach „hex:“ …“ → der hex:/datei:-Wert ist unvollständig oder enthält Nicht-Hex-Zeichen.
   • „S3: Die Länge passt zu keinem S3-Format“ → vermutlich S2- oder S1-Text, oder unvollständig kopiert.
   • „Hinweis: … sieht nach einem S1-Text/S3-Text aus“ → „Bis Stufe“ anpassen.
   • „S2/S3 korrekt entschlüsselt, aber S1 passt nicht“ → Master S1 oder Kalender stimmt nicht.
   • „Prüfung S1 fehlgeschlagen“ (Stufe 1) → Master S1/Kalender falsch, Text beschädigt oder es ist gar kein
     S1-Text (dann folgt ein Hinweis). Es wird KEIN Ergebnis angezeigt – nie ein „decodierter“ Zeichensalat.
   • „Auto-Suche erfolglos …“ → Audio zu stark gestört oder Schlüssel falsch. Die letzte Ursache steht dabei.
   • „Kalender ist aktiv, aber es ist kein Datum eingetragen“ → beim Decodieren das Datum vom Encodieren eintragen.

12. Sicherheit
   Was schützt wovor:
   • S1 allein schützt nicht gegen jemanden, der sich Mühe gibt (Struktur bleibt erkennbar, z. B. Wortgrenzen und
     Großschreibung). S1 ist Verschleierung.
   • S2 ist moderne authentisierte Verschlüsselung. Die Stärke hängt vom Master S2 ab.
   • S3 ist für hohe Ansprüche. Die Stärke hängt von Master S3 und Zusatzschlüssel ab.
   Quantencomputer: Shors Algorithmus bricht RSA/ECC – Tropfen benutzt kein Public-Key-Verfahren. Grovers Algorithmus
   halbiert die effektive Schlüssellänge: 256 Bit → 128 Bit, das gilt als sicher. Damit das auch für selbst gewählte
   Geheimnisse gilt, braucht S3 zusammen ≥ 256 Bit Ratbarkeit (z. B. gewürfelter Master S3 ≈262 Bit).
   Änderungen gegenüber Tropfen 2.x (konkrete Parameter statt Prozent-Versprechen):
    |  S1: Feistel 8 → 10 Runden (+25 %), Argon2id 100 → 125 MiB (+25 %) + scrypt oben drauf,
    |      Masken/Tabellen pro Wort statt wiederholt, SHAKE256 statt Mersenne-Twister, gleichverteilte
    |      Rundenfunktionen (vorher Modulo-Verzerrung), Kalender mit Jahr (vorher nur Tag im Jahr)
    |  S2: Argon2id 100 → 125 MiB (+25 %) + scrypt oben drauf, eigener Schlüssel pro Nachricht,
    |      Kontextbindung (AAD), kein „umgedrehter Text“-Trick mehr
    |  S3: Argon2id 256 → 320 MiB (+25 %) + scrypt oben drauf, dritte Chiffre AES-256 (neue Bauart),
    |      Salt dreifach (Auto-Korrektur möglich), Prüfung mit genauer Fehlerursache
   Ehrliche Grenzen: Python kann Geheimnisse im Arbeitsspeicher nicht sicher löschen; gegen Schadsoftware auf dem
   Rechner hilft keine Verschlüsselung; der Schlüsselbund ist unverschlüsselt; Wortgrenzen und Länge sind in S1
   sichtbar; S2 verrät die Länge bis auf 8–64 Byte Zufallsfüllung ungefähr, erst S3 nur noch in 256-Byte-Stufen.
   S1 und S2 leiten den Schlüssel mit festem Salt ab: wer denselben Master benutzt, hat denselben Schlüssel, und ein
   Angreifer kann Ratelisten für häufige Master einmal vorrechnen. S3 nutzt pro Nachricht ein zufälliges Salt.

13. Technische Referenz
    |  QWERTZ32-Alphabet: qwertzuiopasdfghjklyxcvbnm234567 (5 Bit je Zeichen, Rest-Bits = 0, kein Padding-Zeichen)
    |  S2 = QWERTZ32( Nonce 24 | XChaCha20-Poly1305_k( 03 | p | Zufall[p] | UTF-8(S1) , AAD=Kontext ) )
    |       k = HKDF-SHA-512(Wurzel_S2, Salt=Nonce, Info=Kontext|"msg"), p ∈ [8, 64]
    |  S3 = QWERTZ32( Salt 32 ×3 | Nonce 24 | Tag 32 | C )
    |       Schlüssel = HKDF(Argon2id(320 MiB, t=4, p=4) → scrypt(N=2^17, r=8)) → k_aead, k_shake, k_aes, k_mac
    |       B = "T3" | Länge 4 | S2-Bytes | 00… bis Vielfaches von 256
    |       C = AES-256-CTR_k_aes,IV=Nonce[0:16]( XChaCha20-Poly1305_k_aead( B ⊕ SHAKE256(k_shake|Nonce) ) )
    |       Tag = HMAC-SHA-512(k_mac, Kontext | Salt | Nonce | C)[0:32]
    |  Formaterkennung S3 über die Rohlänge L: (L − 168) mod 256 = 0 → 3.0; (L − 104) → 2.1; (L − 72) → 2.0
    |  Schlüsselbund-WAV: ("TRSB" | 01 | Länge 2 | zlib(JSON) | SHA-256[0:8]) × 3 als BFSK
   Alle Krypto-Bausteine stammen aus geprüften Bibliotheken (libsodium, OpenSSL/cryptography, argon2). Die
   mitgelieferte Testsuite (Ordner tests, test_vectors) prüft sie gegen offizielle Testvektoren (RFC 9106,
   RFC 7914, SP 800-38A, draft-irtf-cfrg-xchacha); die Selbsttests im Programm prüfen nur den Hin- und Rückweg.
   Die Kaskade in S3 ist eine eigene Zusammenstellung bekannter Bausteine und wurde nicht unabhängig begutachtet.

14. Installation
   • Python 3.9 oder neuer (Windows: python.org, „Add Python to PATH“ ankreuzen).
   • Pakete:  python -m pip install pynacl cryptography argon2-cffi
     PyNaCl (libsodium) ist Pflicht für XChaCha20 (Stufe 2 und 3), „cryptography“ ist Pflicht für AES-256 (Stufe 3).
     argon2-cffi ist optional, wenn „cryptography“ Argon2id mitbringt (ab Version 44 mit OpenSSL ≥ 3.2).
     scrypt kommt aus der Standardbibliothek. Es gibt bewusst keine selbstgeschriebenen Ersatz-Chiffren mehr.
   • Linux braucht ggf. tkinter:  sudo apt install python3-tk
   • Start: Doppelklick auf die .pyw-Datei oder  python Tropfen_3_2.pyw

15. Standardwerte
   Master S1: A1B2C3D4 · Master S2: DULLUNGEN · Master S3: DACHADUS · Zusatzschlüssel: ÖLLERS55
   – alle öffentlich bekannt (stehen im Programm), bitte für echte Geheimnisse ersetzen
   („Alles neu erzeugen…“). Kalender aus. Audio: sr=48000, bps=1000, f0=750, f1=2500. Bis Stufe: 2.
"""


if __name__ == "__main__":
    if not _HAS_TK:
        sys.exit("tkinter fehlt – unter Linux z. B.: sudo apt install python3-tk")
    try:
        App().mainloop()
    except Exception:
        import traceback
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("Startfehler", traceback.format_exc())
