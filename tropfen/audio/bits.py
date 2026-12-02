"""Übertragungs-Schicht: Bit-Hilfen (Text <-> 0/1, Invertieren/Rückwärts)."""
from typing import Optional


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
