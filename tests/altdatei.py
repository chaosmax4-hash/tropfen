"""Für die Prüfungen: .trpf-Dateien so schreiben, wie es ältere Stände konnten (Stufe 2 = nur S1 + S2). Tropfen selbst schreibt Dateien
   immer mit allen drei Schichten (S1 → S2 → S3), muss die alten aber weiter lesen können.
       with altdatei.stufe(2): filecrypt.encrypt_file(…)"""
from contextlib import contextmanager


@contextmanager
def stufe(n: int):
    from tropfen.core import filecrypt
    filecrypt._STUFE = n
    try: yield
    finally: filecrypt._STUFE = 3
