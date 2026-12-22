"""Daten-Schicht: der AUTOMATISCHE Schlüsselbund (Ergebnis eines Schlüsseltauschs über die Direktverbindung).

   Liegt im Einstellungsordner als „schluesselbund_auto.json“ (normales Tropfen-Format, lesbar für jeden, der an den
   Rechner kommt) – mit eingeschaltetem Tresor (3.9.7, data/tresor.py) verschlüsselt als „….trpk“. Entsteht beim ersten Gebrauch zufällig (dann kennt ihn nur dieser Rechner)
   oder – der eigentliche Zweck – durch einen Schlüsseltausch über die Direktverbindung: danach haben beide Seiten
   denselben und können auch Text, Binär und Ton-Dateien ohne Passwort austauschen. Ein ersetzter Schlüsselbund wird
   nicht gelöscht, sondern als „schluesselbund_auto_<Datum>_<Fingerabdruck>.json“ daneben aufbewahrt (ältere
   Nachrichten bleiben so lesbar: „Schlüssel: Aus Datei“)."""
import datetime, json, os

from tropfen import resources
from tropfen.data.bundle import bundle_from_json_text, bundle_make, bundle_to_json
from tropfen.data.config import config_path
from tropfen.data import tresor

AUTO_NAME = "schluesselbund_auto.json"


def auto_dir() -> str:
    return os.path.dirname(os.path.abspath(config_path()))


def auto_path(folder: str = None) -> str:
    p = os.path.join(folder or auto_dir(), AUTO_NAME)
    return tresor.vorhanden(p) or p                       # verschlüsselte Fassung (.trpk), wenn der Tresor an ist


def auto_load(folder: str = None):
    """(Bund, Herkunft, Warnung|None) – None, wenn es noch keinen gibt; ValueError, wenn die Datei kaputt ist.
       Warnung: Prüfsumme/Prüfwert passen nicht (verändert?) – vor dem Benutzen bestätigen lassen (Grok C-30)."""
    p = auto_path(folder)
    if not os.path.exists(p): return None
    try:
        text = tresor.lesen(p, "auto", os.path.dirname(p), resources.MAX_BUNDLE_BYTES).decode("utf-8-sig")
    except OSError as e:
        raise ValueError(f"Automatischer Schlüsselbund nicht lesbar ({e}).") from None
    d, warn = bundle_from_json_text(text)
    try:
        herkunft = json.loads(text).get("herkunft", "")
    except (ValueError, AttributeError):
        herkunft = ""
    return d, herkunft if isinstance(herkunft, str) else "", warn


def auto_save(m1: str, m2: str, m3: str, extra_text: str, herkunft: str, folder: str = None) -> str:
    """Neuen automatischen Schlüsselbund speichern; der bisherige wird daneben aufbewahrt. Rückgabe: Pfad."""
    p = auto_path(folder)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p):
        try:
            auto_load(folder)                             # lesbar? (sonst ist die alte Datei kaputt)
            stamp = datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d_%H%M")
            # (3.9.7, E4) kein Prüfwert im Dateinamen (wäre ein schneller Rate-Hinweis) – Zufall gegen gleiche Namen
            keep = os.path.join(os.path.dirname(p), f"schluesselbund_auto_{stamp}_{os.urandom(3).hex()}{os.path.splitext(p)[1]}")
            if not os.path.exists(keep): os.replace(p, keep)
        except (ValueError, OSError, TypeError):
            pass                                          # kaputte alte Datei: wird einfach ersetzt
    b = bundle_make(m1, m2, m3, extra_text)
    b["herkunft"] = herkunft
    return tresor.schreiben(os.path.join(os.path.dirname(p), AUTO_NAME), bundle_to_json(b).encode("utf-8"), "auto", os.path.dirname(p))

