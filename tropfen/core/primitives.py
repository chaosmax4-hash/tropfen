"""Krypto-Schicht: Grundbausteine (SHA-256, HKDF-SHA-512, Längenpräfix, NFKC, SHAKE-Schlüsselstrom, Auftrags-Caches)."""
import hashlib, hmac, re, unicodedata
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


_ERSATZ = re.compile("[\ud800-\udfff]")


def ohne_ersatzzeichen(s: str, was: str = "Text") -> str:
    """(3.9.7, Grok C-12) Einzelne Ersatzzeichen (Surrogate, z. B. aus einer kaputten Zwischenablage oder einem
       Windows-Dateinamen) lassen sich nicht als UTF-8 schreiben. Statt eines rohen UnicodeEncodeError (Python) bzw.
       eines still eingesetzten „�“ (JavaScript – dort entstünden andere Schlüssel!) gibt es überall dieselbe Meldung.
       Gültige Texte bleiben unverändert (gleiche Schlüssel wie bisher)."""
    m = _ERSATZ.search(s or "")
    if m:
        i, u = m.start() + 1, f"{ord(m.group()):04X}"
        if was == "Eingabe":                              # ganze Sätze (je einer übersetzbar), kein Baukasten
            raise ValueError(f"Eingabe: ungültiges Zeichen an Stelle {i} (ein einzelnes Ersatzzeichen U+{u}, z. B. aus einer "
                             "kaputten Zwischenablage) – bitte neu tippen oder neu einfügen.")
        if was == "Master/Schlüssel":
            raise ValueError(f"Master/Schlüssel: ungültiges Zeichen an Stelle {i} (ein einzelnes Ersatzzeichen U+{u}, z. B. aus "
                             "einer kaputten Zwischenablage) – bitte neu tippen oder neu einfügen.")
        raise ValueError(f"Text: ungültiges Zeichen an Stelle {i} (ein einzelnes Ersatzzeichen U+{u}, z. B. aus einer kaputten "
                         "Zwischenablage) – bitte neu tippen oder neu einfügen.")
    return s


def nfkc(s: str) -> bytes:
    return unicodedata.normalize("NFKC", ohne_ersatzzeichen(s or "", "Master/Schlüssel")).encode("utf-8")


class KeyStream:
    """Deterministischer, kryptographischer Zufallsstrom: SHAKE256(Kontext | Label | Schlüssel | Zähler).
       Ersetzt in v3 den Mersenne-Twister (der aus 624 Ausgaben vollständig rekonstruierbar ist)."""
    def __init__(self, key: bytes, label: str = ""):
        self._prefix = b"Tropfen3/KeyStream|" + _lp(label.encode("utf-8"), key)
        self._ctr = 0; self._buf = bytearray()

    def take(self, n: int) -> bytes:
        fehlt = n - len(self._buf)
        if fehlt > 0:                                  # (3.9.7) alle fehlenden Blöcke auf einmal statt einzeln anhängen
            k, p, a, shake = (fehlt + 271) // 272, self._prefix, self._ctr, hashlib.shake_256
            self._buf += b"".join([shake(p + i.to_bytes(8, "big")).digest(272) for i in range(a, a + k)])
            self._ctr = a + k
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
