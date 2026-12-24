"""Hilfe für Discord-Plugin, Web-App und Browser-Erweiterung: schreibt discord/src/hilfe_text.js aus der Hilfe der App
   (tropfen/gui/help*.py) – alle Plattformen zeigen so dieselbe Hilfe, in allen Sprachen mit denselben Kapiteln.
   Aufbereitet wird hier (Überschriften, fette Anfänge, Verweise auf Kapitel), das Plugin zeigt nur noch an:
   jede Zeile ist [Art, Text] oder ["", [Text | [Text, 1] fett | [Text, 0, "8"] Verweis auf Kapitel 8, …]].
   Aufruf: python3 tools/hilfe_js.py        (prüfen ohne Schreiben: python3 tools/hilfe_js.py --pruefen)"""
import importlib, json, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from tropfen.gui.help import art, stuecke               # noqa: E402
from tropfen.version import VERSION                     # noqa: E402

ZIEL = os.path.join(ROOT, "discord", "src", "hilfe_text.js")
SPRACHEN = {"de": "help", "en": "help_en", "zh": "help_zh", "ja": "help_ja"}


def zeilen(text: str) -> list:
    aus = []
    for z in text.strip("\n").split("\n"):
        a = art(z)
        if a: aus.append([a, z.lstrip(" |") if a in ("code", "inhalt") else z])
        elif z:
            st = [t if not fett and not kap else [t, 1] if fett else [t, 0, kap] for t, fett, kap in stuecke(z)]
            aus.append(["", st if len(st) != 1 or isinstance(st[0], list) else st[0]])
    return aus


def inhalt() -> str:
    alle = {k: zeilen(importlib.import_module("tropfen.gui." + m).HELP_TEXT) for k, m in SPRACHEN.items()}
    knapp = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    return ("// Automatisch erzeugt aus tropfen/gui/help*.py – nicht von Hand ändern: python3 tools/hilfe_js.py\n"
            f"export const HILFE_VERSION = {json.dumps(VERSION)};\n"
            "export const HILFE = {\n" + "".join(f"{k}: [\n" + ",\n".join(knapp(z) for z in v) + "\n],\n" for k, v in alle.items()) + "};\n")


if __name__ == "__main__":
    neu = inhalt()
    alt = open(ZIEL, encoding="utf-8").read() if os.path.exists(ZIEL) else ""
    if "--pruefen" in sys.argv:
        print("Hilfe für Plugin/Web aktuell" if alt == neu else "VERALTET – python3 tools/hilfe_js.py ausführen")
        sys.exit(0 if alt == neu else 1)
    if alt != neu:
        open(ZIEL, "w", encoding="utf-8", newline="\n").write(neu)
    print(ZIEL, len(neu.encode()) // 1024, "KiB")
