"""Daten-Schicht (3.9.7): Papierkorb für Schlüsselbunde. Was du löschst, überschreibst oder was der Geräte-Sync ersetzt, bleibt noch
   30 Tage auf diesem Gerät und lässt sich zurückholen.

   Ordner „papierkorb“ neben „schluesselbuende“, je Eintrag eine Datei „w_<Zeit in ms>_<Zufall>.json“ – der Name verrät keine Person. Ist der
   Schutz der Schlüsselbunde an (data/tresor.py), sind auch sie verschlüsselt (Art „papierkorb“: keine lässt sich als gespeicherter
   Schlüsselbund unterschieben). Inhalt: {"format":"tropfen-papierkorb","v":1,"grund":…,"zeit":ms,"bund":{Schlüsselbund mit „name“}}.
   Jedes Gerät hat seinen eigenen; der Geräte-Sync überträgt ihn nicht. „Endgültig löschen“ überschreibt die Datei vorher."""
import json, os, re, secrets, time

from tropfen import resources
from tropfen.data import kontakte, loeschen, tresor
from tropfen.data.bundle import bundle_parse, bundle_to_json

DIR_NAME, ART, FORMAT = "papierkorb", "papierkorb", "tropfen-papierkorb"
TAGE, MAX, TAG_MS = 30, 200, 86400000
GRUENDE = {"geloescht": "gelöscht", "ersetzt": "überschrieben", "sync": "vom Geräte-Sync gelöscht", "sync-ersetzt": "vom Geräte-Sync ersetzt"}
_NAME = re.compile(r"w_(\d{13,15})_([0-9a-f]{8})")


def ordner(folder: str = None) -> str:
    """folder wie überall: der Ordner der gespeicherten Schlüsselbunde."""
    return os.path.join(os.path.dirname(kontakte.store_dir(folder)), DIR_NAME)


def _dateien(folder: str = None) -> list:
    """[(Zeit, Kennung, Pfad)], neueste zuerst – geht auch bei gesperrtem Tresor (die Zeit steht im Dateinamen)."""
    aus = []
    try: namen = os.listdir(ordner(folder))
    except OSError: return []
    for n in namen:
        stamm, ext = os.path.splitext(n); m = _NAME.fullmatch(stamm)
        if m and ext in (".json", tresor.ENDUNG): aus.append((int(m[1]), stamm, os.path.join(ordner(folder), n)))
    return sorted(aus, reverse=True)


def aufraeumen(folder: str = None, now: int = None) -> int:
    """Einträge löschen, die älter als 30 Tage sind (oder über MAX hinaus die ältesten). Liegt eine Zeit in der Zukunft (die Uhr ging einmal vor),
       zählt sie ab jetzt – sonst bliebe der Eintrag für immer."""
    now, n = now or int(time.time() * 1000), 0
    for i, (zeit, stamm, p) in enumerate(_dateien(folder)):
        try:
            if zeit > now + TAG_MS: resources.geduldig(os.replace, p, os.path.join(os.path.dirname(p), f"w_{now}_{stamm[-8:]}{os.path.splitext(p)[1]}"))
            elif i >= MAX or now - zeit > TAGE * TAG_MS: loeschen.weg(p); n += 1
        except (OSError, ValueError): pass
    return n


def hinein(bund: dict, grund: str, folder: str = None, now: int = None) -> str:
    """Schlüsselbund (JSON mit „name“) in den Papierkorb legen. Rückgabe: Kennung. Geht das nicht (kein Platz, gesperrt), gibt es einen Fehler –
       der Aufrufer löscht dann nichts."""
    now = now or int(time.time() * 1000); d = ordner(folder)
    b = {k: v for k, v in bund.items() if k != "pruefsumme"}
    inhalt = {"format": FORMAT, "v": 1, "grund": grund, "zeit": now, "bund": json.loads(bundle_to_json(b))}
    os.makedirs(d, exist_ok=True); stamm = f"w_{now}_{secrets.token_hex(4)}"
    tresor.schreiben(os.path.join(d, stamm + ".json"), json.dumps(inhalt, ensure_ascii=False, indent=1).encode("utf-8"), ART, os.path.dirname(d))
    aufraeumen(folder, now)
    return stamm


def _lesen(p: str) -> dict:
    o = json.loads(tresor.lesen(p, ART, os.path.dirname(os.path.dirname(p)), 2 * resources.MAX_BUNDLE_BYTES).decode("utf-8"))
    if not isinstance(o, dict) or o.get("format") != FORMAT or not isinstance(o.get("bund"), dict) or not isinstance(o["bund"].get("name"), str): raise ValueError("kein Eintrag")
    o["werte"], _w = bundle_parse(o["bund"])
    return o


def liste(folder: str = None, now: int = None) -> list:
    """Alle Einträge, neueste zuerst: {id, name, grund, zeit (ms), noch (Tage), pw (Prüfwert, nie anzeigen)}. TresorZu, wenn gesperrt."""
    aufraeumen(folder, now); now, aus = now or int(time.time() * 1000), []
    if tresor.zustand(os.path.dirname(ordner(folder))) == "zu": raise tresor.TresorZu()
    for zeit, stamm, p in _dateien(folder):
        try: o = _lesen(p)
        except tresor.TresorZu: raise
        except (OSError, ValueError, TypeError, RecursionError): continue
        aus.append({"id": stamm, "name": o["bund"]["name"], "grund": o.get("grund") if o.get("grund") in GRUENDE else "geloescht", "zeit": zeit,
                    "noch": max(1, TAGE - max(0, now - zeit) // TAG_MS), "pw": o["werte"]["pruefwert"]})
    return aus


def anzahl(folder: str = None) -> int: return len(_dateien(folder))


def _pfad(kennung: str, folder) -> str:
    p = next((p for _z, s, p in _dateien(folder) if s == kennung), None)
    if not p: raise KeyError(kennung)
    return p


def zurueck(kennung: str, folder: str = None) -> str:
    """Eintrag wieder zu den gespeicherten Schlüsselbunden legen. Gibt es dort inzwischen einen ANDEREN mit diesem Namen, heißt der zurückgeholte
       „Name (2)“. Rückgabe: sein Name. Aus dem Papierkorb verschwindet er erst, wenn er gespeichert ist."""
    p = _pfad(kennung, folder); o = _lesen(p); b, name = o["bund"], kontakte.clean_name(o["bund"]["name"])
    da = {n.casefold(): pw for n, pw, _p in kontakte.list_all(folder)}
    if da.get(name.casefold()) != o["werte"]["pruefwert"]:
        stamm, i = name, 1
        while name.casefold() in da: i += 1; zusatz = f" ({i})"; name = stamm[:kontakte.MAX_NAME - len(zusatz)].rstrip() + zusatz
        ziel = kontakte._file_for(name, folder); os.makedirs(os.path.dirname(ziel), exist_ok=True)
        kontakte.schreiben(ziel, bundle_to_json(dict({k: v for k, v in b.items() if k != "pruefsumme"}, name=name)))
    loeschen.weg(p)
    return name


def endgueltig(kennung: str, folder: str = None) -> None: loeschen.weg(_pfad(kennung, folder))


def leeren(folder: str = None) -> int:
    n = 0
    for _z, _s, p in _dateien(folder): loeschen.weg(p); n += 1
    return n
