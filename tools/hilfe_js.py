"""Hilfe für Discord-Plugin, Web-App und Browser-Erweiterung: schreibt discord/src/hilfe_text.js aus der Hilfe der App
   (tropfen/gui/help.py und help_en.py) – alle Plattformen zeigen so dieselbe Hilfe (Teile A–E, alle Kapitel).
   Aufruf: python3 tools/hilfe_js.py        (prüfen ohne Schreiben: python3 tools/hilfe_js.py --pruefen)"""
import json, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from tropfen.gui.help import HELP_TEXT, reflow          # noqa: E402
from tropfen.gui.help_en import HELP_TEXT_EN            # noqa: E402
from tropfen.version import VERSION                     # noqa: E402

ZIEL = os.path.join(ROOT, "discord", "src", "hilfe_text.js")


def inhalt() -> str:
    de = "\n".join(reflow(HELP_TEXT.strip("\n").split("\n")))
    en = "\n".join(reflow(HELP_TEXT_EN.strip("\n").split("\n")))
    return ("// Automatisch erzeugt aus tropfen/gui/help.py und help_en.py – nicht von Hand ändern: python3 tools/hilfe_js.py\n"
            f"export const HILFE_VERSION = {json.dumps(VERSION)};\n"
            f"export const HILFE_DE = {json.dumps(de, ensure_ascii=False)};\n"
            f"export const HILFE_EN = {json.dumps(en, ensure_ascii=False)};\n")


if __name__ == "__main__":
    neu = inhalt()
    alt = open(ZIEL, encoding="utf-8").read() if os.path.exists(ZIEL) else ""
    if "--pruefen" in sys.argv:
        print("Hilfe für Plugin/Web aktuell" if alt == neu else "VERALTET – python3 tools/hilfe_js.py ausführen")
        sys.exit(0 if alt == neu else 1)
    if alt != neu:
        open(ZIEL, "w", encoding="utf-8", newline="\n").write(neu)
    print(ZIEL, len(neu.encode()) // 1024, "KiB")
