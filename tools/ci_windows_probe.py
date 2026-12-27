#!/usr/bin/env python3
"""CI (Windows): die Abmelde- und Aufräum-Skripte der Laufwerk-Funktion einmal wirklich laufen lassen – ohne
Tropfen-Sitzung (nichts zu tun), das darf trotzdem nicht scheitern. Fehler werden als GitHub-Annotation gemeldet
(„::error::…“), die auch ohne Anmeldung über die API lesbar ist."""
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main() -> int:
    try:
        from tropfen.laufwerk import windows as W
        r = W.trennen(1, "iqn.2026-12.de.tropfen:ciprobe", "")
        print(r)
        if not (r["weg"] and r["offline"] and r["bericht"].startswith("abgemeldet (Sitzungen vorher: 0)")):
            raise AssertionError(f"trennen: {r}")
        a = W.aufraeumen(nur_tote=True)
        print(a)
        if not a.startswith("alte Tropfen-Sitzungen: 0,"):
            raise AssertionError("aufraeumen: " + a)
    except Exception as ex:
        zeile = " | ".join(traceback.format_exception_only(type(ex), ex)).strip().replace("\n", " | ")
        print(f"::error title=Laufwerk-Probe::{zeile[:900]}")
        return 1
    print("Abmelden und Aufräumen: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
