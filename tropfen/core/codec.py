"""Krypto-Schicht: QWERTZ32-Textkodierung (5 Bit je Zeichen) für S2/S3.

(3.9.7, Grok C-02) Linear: je 5 Byte = 8 Zeichen über base64.b32encode/b32decode (in C) und eine feste Umsetzungs-
tabelle ins QWERTZ32-Alphabet. Früher wurde der ganze Text als EINE große Ganzzahl verschoben – Aufwand quadratisch
(400 KB brauchten 28 s und ließen sich nicht abbrechen). Ausgabe und Eingabe sind Bit für Bit gleich wie vorher
(geprüft gegen die alte Rechnung in tests/test_grok397.py)."""
import base64, re
from typing import List, Tuple


# =====================================================================================================
# QWERTZ32 (Base32 mit eigenem Alphabet, ohne Padding-Zeichen)
# =====================================================================================================
QWERTZ32_ALPHABET = "qwertzuiopasdfghjklyxcvbnm234567"
_MAP32_DEC = {ch: i for i, ch in enumerate(QWERTZ32_ALPHABET)}
_STD32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"                      # RFC 4648 – gleiche Reihenfolge der Werte 0…31
_ZU_QWERTZ = str.maketrans(_STD32, QWERTZ32_ALPHABET)
_ZU_STD = str.maketrans(QWERTZ32_ALPHABET, _STD32)
_FREMD = re.compile("[^" + QWERTZ32_ALPHABET + "]")


def b32_qwertz_encode(data: bytes) -> str:
    if not data: return ""
    return base64.b32encode(bytes(data)).decode("ascii").rstrip("=").translate(_ZU_QWERTZ)


def _b32_text(s: str, strip_foreign: bool) -> str:
    """Nur die QWERTZ32-Zeichen von s. Leerraum fällt immer weg; andere Zeichen: Fehler (oder weg mit strip_foreign)."""
    m = _FREMD.search(s)
    if m is None: return s
    if not strip_foreign:
        for ch in s:
            if ch not in _MAP32_DEC and not ch.isspace():
                raise ValueError(f"Ungültiges QWERTZ32-Zeichen: {ch!r}")
        return "".join(s.split())
    return _FREMD.sub("", s)


def _b32_values(s: str, strip_foreign: bool) -> List[int]:
    return [_MAP32_DEC[c] for c in _b32_text(s, strip_foreign)]


def _b32_unpack_text(t: str) -> Tuple[bytes, int, int]:
    """t nur aus QWERTZ32-Zeichen -> (Bytes, Anzahl Rest-Bits, Wert der Rest-Bits). Volle 8er-Gruppen in C (b32decode),
       der Rest (höchstens 7 Zeichen) wie früher bitweise – darum genau dieselbe Ausgabe für jede Länge."""
    voll = len(t) - len(t) % 8
    data = base64.b32decode(t[:voll].translate(_ZU_STD)) if voll else b""
    v = 0
    for c in t[voll:]: v = (v << 5) | _MAP32_DEC[c]
    nbits = 5 * (len(t) - voll); nbytes = nbits // 8; rest = nbits - 8 * nbytes
    if nbytes: data += (v >> rest).to_bytes(nbytes, "big")
    return data, rest, v & ((1 << rest) - 1)


def _b32_unpack(vals: List[int]) -> Tuple[bytes, int, int]:
    return _b32_unpack_text("".join(QWERTZ32_ALPHABET[x] for x in vals))


def b32_qwertz_decode(s: str, *, strip_foreign: bool = False) -> bytes:
    """Tolerant: überzählige Rest-Bits werden verworfen."""
    return _b32_unpack_text(_b32_text(s, strip_foreign))[0]
