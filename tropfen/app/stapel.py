"""Anwendungs-Schicht: mehrere Dateien in einem Rutsch ver- und entschlüsseln, Originale danach löschen (3.9.7).

   Ein Fortschritt für alles (gemessen an den Bytes), Abbruch jederzeit, und ein Fehler bei einer Datei hält die anderen nicht auf – am Ende
   steht, welche nicht ging und warum. Alle Dateien eines Rutsches teilen sich das S3-Salz: Die langsame Schlüsselableitung läuft nur einmal, und
   trotzdem hat jede Datei eigene Schlüssel (core/filecrypt.py). Gelöscht wird ein Original nur, wenn seine verschlüsselte Datei wieder gelesen
   und Byte für Byte mit ihm verglichen ist."""
import os

from tropfen import resources
from tropfen.core import filecheck, teile as T
from tropfen.core.filecrypt import FILE_EXT, decrypt_file, encrypt_file
from tropfen.core.folder import FolderError, TarStream, encrypt_folder, plan as ordner_plan
from tropfen.data import loeschen
from tropfen.data.filetypes import detect_file
from tropfen.errors import DecodeError, Verfallen, klartext
from tropfen.i18n import t as _t

GESPERRT = "Gerade von einem anderen Programm gesperrt oder für dein Benutzerkonto nicht lesbar – sie ist nicht dabei."
GRUND = 1 << 20                                # so viel zählt jede Datei mindestens (auch leere brauchen Zeit)


def frei(pfad: str) -> str:
    """Freier Name: „a.trpf“, sonst „a (2).trpf“ – nie etwas überschreiben."""
    stamm, endung = os.path.splitext(pfad); n = 2; p = pfad
    while os.path.lexists(p): p = f"{stamm} ({n}){endung}"; n += 1
    return p


class _Vergleich:
    """Nimmt den entschlüsselten Strom entgegen und vergleicht ihn mit dem Original (Datei oder Ordner-Strom)."""

    def __init__(self, quelle): self.q = quelle

    def write(self, daten):
        if self.q.read(len(daten)) != bytes(daten): raise DecodeError("Der Vergleich mit dem Original ist fehlgeschlagen – nichts gelöscht.")

    def finish(self, ok: bool):
        if ok and self.q.read(1): raise DecodeError("Der Vergleich mit dem Original ist fehlgeschlagen – nichts gelöscht.")


def vergleichen(trpf: str, quelle, m1, m2, m3, extra):
    """trpf öffnen und mit quelle (Objekt mit read) vergleichen; DecodeError, wenn etwas nicht gleich ist."""
    decrypt_file(trpf, None, m2, m3, extra, dst=trpf, master1=m1, senke=_Vergleich(quelle))


def original_loeschen(src: str, trpf: str, m1, m2, m3, extra) -> bool:
    """Original einer verschlüsselten Datei: erst vergleichen, dann überschreiben und löschen. True = überschrieben."""
    if os.path.islink(src): raise ValueError("Das ist nur eine Verknüpfung – das Original bleibt.")
    st = os.stat(src)
    with open(src, "rb") as f: vergleichen(trpf, f, m1, m2, m3, extra)
    jetzt = os.stat(src)
    if (jetzt.st_size, jetzt.st_mtime_ns) != (st.st_size, st.st_mtime_ns): raise ValueError("Ein Programm hat die Datei gerade geändert – das Original bleibt.")
    return loeschen.weg(src)


def ordner_loeschen(ordner: str, geplant: tuple, trpf: str, m1, m2, m3, extra) -> dict:
    """Original eines Ordners: das ganze Archiv mit ihm vergleichen, dann genau die Dateien löschen, die darin sind. Neues und Übersprungenes
       bleibt. -> {"geloescht": n, "geblieben": n}"""
    eintraege = geplant[0]
    stand = {p: (os.stat(p).st_size, os.stat(p).st_mtime_ns) for _t, p in eintraege if p}
    strom = TarStream(ordner, geplant)
    vergleichen(trpf, strom, m1, m2, m3, extra)
    if strom.geaendert: raise FolderError("Während des Vergleichs hat ein Programm in den Ordner geschrieben – es wurde nichts gelöscht.")
    n = geblieben = 0
    for p, alt in stand.items():
        resources.checkpoint()
        try:
            st = os.stat(p)
            if (st.st_size, st.st_mtime_ns) != alt: geblieben += 1; continue
            loeschen.weg(p); n += 1
        except (OSError, ValueError): geblieben += 1
    for pfad, _unter, _da in os.walk(ordner, topdown=False, followlinks=False):
        try: os.rmdir(pfad)                                # nur, was jetzt leer ist
        except OSError: pass
    return {"geloescht": n, "geblieben": geblieben}


def einzeln_loeschen(ordner: str, pfade: dict, m1, m2, m3, extra) -> dict:
    """Originale eines Ordners, dessen Dateien einzeln verschlüsselt sind (pfade: Original → .trpf): jede für sich vergleichen und löschen."""
    alle = list(pfade)
    n = geblieben = 0
    resources.stage("stapel", "Vergleichen und löschen")
    for p, von, bis in _anteile(alle):
        with resources.teil(von, bis, os.path.basename(p)):
            try: original_loeschen(p, pfade[p], m1, m2, m3, extra); n += 1
            except (OSError, ValueError): geblieben += 1
    for pfad, _unter, _da in os.walk(ordner, topdown=False, followlinks=False):
        try: os.rmdir(pfad)
        except OSError: pass
    return {"geloescht": n, "geblieben": geblieben}


def _anteile(pfade: list) -> list:
    """[(Pfad, von, bis)] – Anteil jeder Datei am ganzen Balken"""
    groessen = []
    for p in pfade:
        try: groessen.append(os.path.getsize(p) + GRUND)
        except OSError: groessen.append(GRUND)
    alles, aus, a = sum(groessen) or 1, [], 0
    for p, g in zip(pfade, groessen): aus.append((p, a / alles, (a + g) / alles)); a += g
    return aus


def verschluesseln(pfade: list, ziel: str, m1, m2, m3, extra, loesche: bool = False, **wahl) -> dict:
    """Dateien und Ordner nach ziel (Ordner) – {"fertig": [(Quelle, Ziel)], "fehler": [(Quelle, Grund)], "geloescht": n}. wahl: wie bei
       encrypt_file (schutz, zusatz, teile, unterschrift, mehr, fuellen, angaben); kommt etwas in mehreren Teilen, ist Ziel der erste."""
    aus, salz = {"fertig": [], "fehler": [], "geloescht": 0}, os.urandom(32)
    resources.stage("stapel", "Dateien verschlüsseln")
    for i, (p, von, bis) in enumerate(_anteile(pfade)):
        name = os.path.basename(p.rstrip("/\\")); mitte = von + (bis - von) * (0.55 if loesche else 1)
        titel = _t(f"{i + 1} von {len(pfade)}: {name}")
        try:
            dst = frei(os.path.join(ziel, name + FILE_EXT))
            with resources.teil(von, mitte, titel):
                if os.path.isdir(p):
                    geplant = ordner_plan(p); dst = encrypt_folder(p, dst, m1, m2, m3, extra, geplant=geplant, **wahl)["path"]
                    aus["fehler"] += [(os.path.join(p, x), GESPERRT) for x in geplant[4]]
                else: dst = encrypt_file(p, dst, m1, m2, m3, extra, file_type=detect_file(p), salt3=salz, **wahl)["path"]
            aus["fertig"].append((p, dst))
            if loesche:
                with resources.teil(mitte, bis, titel):
                    if os.path.isdir(p): aus["geloescht"] += ordner_loeschen(p, geplant, dst, m1, m2, m3, extra)["geloescht"]
                    else: original_loeschen(p, dst, m1, m2, m3, extra); aus["geloescht"] += 1
        except resources.Cancelled: raise
        except (OSError, ValueError, RuntimeError) as e: aus["fehler"].append((p, klartext(e)))
    return aus


def entschluesseln(pfade: list, ziel: str, bunde: list) -> dict:
    """bunde: [(Name, S1, S2, S3, Zusatz)], der erste zuerst. Passt er nicht, sucht Tropfen den richtigen. -> wie verschluesseln(), dazu
       "unterschriften": {gespeicherte Datei: {pk, zeit, ok}}"""
    aus, pfade = {"fertig": [], "fehler": [], "repariert": 0, "unterschriften": {}}, T.nur_erste(pfade)      # alle Teile einer Datei gewählt: sie nur einmal öffnen
    resources.stage("stapel", "Dateien entschlüsseln")
    for i, (p, von, bis) in enumerate(_anteile(pfade)):
        try:
            with resources.teil(von, bis, _t(f"{i + 1} von {len(pfade)}: {os.path.basename(p)}")):
                try: info = decrypt_file(p, ziel, bunde[0][2], bunde[0][3], bunde[0][4], master1=bunde[0][1])
                except Verfallen: raise
                except DecodeError:
                    name = filecheck.welcher_bund(p, bunde[1:]) if len(bunde) > 1 else None
                    if name is None: raise
                    b = next(x for x in bunde if x[0] == name)
                    info = decrypt_file(p, ziel, b[2], b[3], b[4], master1=b[1])
            aus["fertig"].append((p, info["path"])); aus["repariert"] += info["repariert"]
            if info["unterschrift"]: aus["unterschriften"][info["path"]] = info["unterschrift"]
        except resources.Cancelled: raise
        except (OSError, ValueError, RuntimeError) as e: aus["fehler"].append((p, klartext(e)))
    return aus
