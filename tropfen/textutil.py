"""Kleine Text-Helfer (Dezimalkomma, Pegelanzeige)."""


# ---------- Texte und Prüfungen für die Oberfläche (ohne numpy benutzbar) ----------
def _de(x: float, nd: int = 1) -> str:
    """Zahl mit Dezimalkomma."""
    return f"{x:.{nd}f}".replace(".", ",")


def fmt_level(db: float) -> str:
    return "0 dB" if db == 0 else f"−{abs(db):g} dB"
