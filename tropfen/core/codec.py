"""Krypto-Schicht: QWERTZ32-Textkodierung (5 Bit je Zeichen) für S2/S3."""
from typing import List, Tuple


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
