"""Daten-Schicht (3.9.7): Welche Einmal-Nachrichten und -Dateien hat dieses Gerät schon geöffnet?

   Gemerkt wird je Eintrag nur eine Kennung (Prüfsumme der Zufallszahl im Kopf, core/angaben.py) und wann das war – kein Inhalt, kein Name, kein Absender.
   Ist die Frist einer Nachricht vorbei, wird ihr Eintrag nicht mehr gebraucht: Dann öffnet Tropfen sie ohnehin nicht mehr."""
import json, os, threading, time

from tropfen.data.fileio import write_private_file

DATEI, HOECHSTENS = "einmal.json", 20000
_LOCK = threading.Lock()


def pfad() -> str:
    from tropfen.data.config import config_path
    return os.path.join(os.path.dirname(os.path.abspath(config_path())), DATEI)


def _lesen() -> dict:
    """{Kennung: [geöffnet ms, Frist ms]}. Unlesbar heißt: lieber nichts öffnen als zweimal – darum wirft es dann."""
    try:
        with open(pfad(), "rb") as f: d = json.loads(f.read(8 << 20).decode("utf-8"))
    except FileNotFoundError: return {}
    except (OSError, ValueError): d = None
    e = d.get("geoeffnet") if isinstance(d, dict) and d.get("format") == "tropfen-einmal" else None
    if not isinstance(e, dict): raise ValueError(f"Die Liste der schon geöffneten Einmal-Nachrichten ist beschädigt ({pfad()}). Lösche sie, dann fängt Tropfen eine neue an.")
    return {k: v for k, v in e.items() if isinstance(k, str) and isinstance(v, list) and len(v) == 2}


def _schreiben(e: dict):
    os.makedirs(os.path.dirname(pfad()), exist_ok=True)
    write_private_file(pfad(), json.dumps({"format": "tropfen-einmal", "v": 1, "geoeffnet": e}).encode("utf-8"))


def schon(kennung: str) -> bool:
    with _LOCK: return kennung in _lesen()


def merken(kennung: str, frist: int = 0):
    """Abhaken. Wirft OSError/ValueError, wenn es sich nicht speichern lässt."""
    jetzt = int(time.time() * 1000)
    with _LOCK:
        e = {k: v for k, v in _lesen().items() if not (isinstance(v[1], int) and 0 < v[1] < jetzt)}
        e[kennung] = [jetzt, int(frist)]
        if len(e) > HOECHSTENS: e = dict(sorted(e.items(), key=lambda x: x[1][0])[-HOECHSTENS:])
        _schreiben(e)


def vergessen(kennung: str):
    with _LOCK:
        e = _lesen()
        if e.pop(kennung, None): _schreiben(e)
