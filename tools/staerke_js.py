#!/usr/bin/env python3
"""Schreibt discord/src/staerke_listen.js aus tropfen/core/staerke_listen.json – Plugin, Web-App und Erweiterung
schätzen mit denselben Listen wie die App (tests/test_staerke397.py prüft, dass die Datei aktuell ist)."""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def text() -> str:
    d = json.load(open(os.path.join(ROOT, "tropfen", "core", "staerke_listen.json"), encoding="utf-8"))
    return ("// Erzeugt von tools/staerke_js.py aus tropfen/core/staerke_listen.json – nicht von Hand ändern.\n"
            "export const LISTEN = " + json.dumps(d, ensure_ascii=False, separators=(",", ":")) + ";\n")


if __name__ == "__main__":
    p = os.path.join(ROOT, "discord", "src", "staerke_listen.js")
    open(p, "w", encoding="utf-8").write(text())
    print(p, os.path.getsize(p), "Bytes")
    sys.exit(0)
