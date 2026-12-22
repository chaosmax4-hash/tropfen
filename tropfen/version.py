"""Versionsnummer an einer Stelle."""
VERSION = "3.9.7"
# (3.9.7) Stand dieser Fassung: Datum und Stunde (UTC, JJJJMMTThh). Werden Dateien mit GLEICHER Versionsnummer neu
# veröffentlicht, ist ihr Stand höher – daran erkennt das Auto-Update sie (tropfen/data/update.py). Auf Android ist der
# Stand zugleich der versionCode. Setzen (vor jedem Veröffentlichen): python3 tools/stand.py
STAND = 2026122214


def stand_text(stand: int = STAND) -> str:
    """2026122213 -> „2026-12-22 13:00 UTC“ (in jeder Sprache gleich)"""
    s = f"{int(stand):010d}"
    return f"{s[:4]}-{s[4:6]}-{s[6:8]} {s[8:10]}:00 UTC"
