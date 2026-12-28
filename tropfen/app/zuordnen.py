"""Anwendungs-Schicht: Was ist mit diesem Schlüsselbund verschlüsselt? (3.9.7, Grok 84) – bevor man ihn löscht oder ersetzt.

   Tropfen sucht in Ordnern nach Dateien (.trpf) und Laufwerk-Dateien (.tlw) und probiert den Schlüsselbund. Es liest nur ihren Anfang, muss aber für jede
   ihre absichtlich langsamen Schlüssel ausrechnen: ein paar Sekunden je Datei. Dateien aus demselben Auftrag teilen sich ein Salz und gehen zusammen."""
import os

from tropfen import resources
from tropfen.core import filecheck, filecrypt as F, teile
from tropfen.errors import DecodeError

ENDUNGEN = (F.FILE_EXT, ".tlw")
MAX_DATEIEN = 100_000


def dateien(ordner: list) -> list:
    """Alle Tropfen-Dateien darin, mit Unterordnern; eine aufgeteilte zählt einmal."""
    aus = []
    for o in ordner:
        for w, unter, namen in os.walk(o):
            unter.sort(); aus += [os.path.join(w, n) for n in sorted(namen) if n.lower().endswith(ENDUNGEN)]; resources.checkpoint()
            if len(aus) >= MAX_DATEIEN: return teile.nur_erste(aus[:MAX_DATEIEN])
    return teile.nur_erste(aus)


def zugehoerig(pfade: list, bund: tuple, melden=None) -> dict:
    """bund: (Name, Master S1, S2, S3, Zusatz-Bytes|None). melden(Pfad): sobald einer dazugehört. → {"ja": [Pfad], "nein": n, "unlesbar": [Pfad]}"""
    aus, reihe = {"ja": [], "nein": 0, "unlesbar": []}, []
    for p in pfade:
        if p.lower().endswith(".tlw"): reihe.append((b"", p)); continue
        try:
            with F.lesen(p, luecken=True) as f: reihe.append((F.read_header(f).salt3 or b"", p))
        except (DecodeError, OSError, ValueError): aus["unlesbar"].append(p)
    reihe.sort()
    for i, (_salz, p) in enumerate(reihe):
        with resources.teil(i / len(reihe), (i + 1) / len(reihe), f"{i + 1} / {len(reihe)}: {os.path.basename(p)}"):
            resources.checkpoint()
            try: ja = _laufwerk(p, bund) if p.lower().endswith(".tlw") else filecheck.welcher_bund(p, [bund]) is not None
            except (DecodeError, OSError, ValueError): aus["unlesbar"].append(p); continue
        if ja:
            aus["ja"].append(p)
            if melden: melden(p)
        else: aus["nein"] += 1
    return aus


def _laufwerk(pfad: str, bund: tuple) -> bool:
    """Passt er zu dieser Laufwerk-Datei? Nur von außen: Ob ein Geheimfach darin liegt, verrät Tropfen hier nicht."""
    from tropfen.laufwerk import traeger as T
    from tropfen.laufwerk.volume import Laufwerk
    t = T.oeffnen(pfad, nur_lesen=True)
    try: return Laufwerk(t).entsperren({"name": "", "s1_master": bund[1], "s2_master": bund[2], "s3_master": bund[3], "extra": bund[4] or None})
    finally: t.close()
