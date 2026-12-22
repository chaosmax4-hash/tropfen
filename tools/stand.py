#!/usr/bin/env python3
"""Stand in tropfen/version.py auf jetzt setzen (Datum und Stunde, UTC) – vor jedem Veröffentlichen, damit installierte
Fassungen mit gleicher Versionsnummer die neuen Dateien von selbst laden.   python3 tools/stand.py [--zeigen]
Der Stand wird nie kleiner: gab es in dieser Stunde schon einen, zählt er um eins weiter (Android braucht dafür immer
eine höhere Zahl)."""
import datetime, os, re, sys
P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tropfen", "version.py")
RX = re.compile(r"^STAND = (\d{10})$", re.M)


def naechster(alt: int, jetzt: datetime.datetime) -> int:
    neu = int(jetzt.strftime("%Y%m%d%H"))
    return neu if neu > alt else alt + 1


if __name__ == "__main__":
    s = open(P, encoding="utf-8").read(); m = RX.search(s)
    if not m: sys.exit("STAND fehlt in tropfen/version.py")
    alt = int(m.group(1))
    if "--zeigen" in sys.argv: print(alt); sys.exit(0)
    neu = naechster(alt, datetime.datetime.now(datetime.timezone.utc))
    with open(P, "w", encoding="utf-8", newline="\n") as f: f.write(RX.sub(f"STAND = {neu}", s))
    print(f"Stand {alt} -> {neu}")
