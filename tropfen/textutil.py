"""Kleine Text-Helfer (Dezimalzeichen, Pegelanzeige)."""
from tropfen.i18n import zahl


# ---------- Texte und Prüfungen für die Oberfläche (ohne numpy benutzbar) ----------
def _de(x: float, nd: int = 1) -> str:
    """Zahl mit dem Dezimalzeichen der gewählten Sprache (Deutsch 7,1 – Englisch 7.1)."""
    return zahl(x, nd)


def fmt_level(db: float) -> str:
    if db == 0: return "0 dB"
    a = abs(db)
    return f"−{a:.0f} dB" if float(a).is_integer() else f"−{zahl(a, 1)} dB"
