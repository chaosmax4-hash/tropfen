"""Krypto-Schicht: Grundbausteine (SHA-256, HKDF-SHA-512, Längenpräfix, NFKC, SHAKE-Schlüsselstrom, Auftrags-Caches)."""
import hashlib, hmac, unicodedata
from functools import lru_cache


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
