"""Daten-Schicht: der AUTOMATISCHE Schlüsselbund (Ergebnis eines Schlüsseltauschs über die Direktverbindung).

   Liegt im Einstellungsordner als „schluesselbund_auto.json“ (normales Tropfen-Format, ebenfalls UNVERSCHLÜSSELT –
   wer an den Rechner kommt, kann ihn lesen). Entsteht beim ersten Gebrauch zufällig (dann kennt ihn nur dieser Rechner)
   oder – der eigentliche Zweck – durch einen Schlüsseltausch über die Direktverbindung: danach haben beide Seiten
   denselben und können auch Text, Binär und Ton-Dateien ohne Passwort austauschen. Ein ersetzter Schlüsselbund wird
   nicht gelöscht, sondern als „schluesselbund_auto_<Datum>_<Fingerabdruck>.json“ daneben aufbewahrt (ältere
   Nachrichten bleiben so lesbar: „Schlüssel: Aus Datei“)."""
import datetime, json, os

from tropfen import resources
from tropfen.core.keys import GEN_GROUPS, generate_secret
from tropfen.data.bundle import bundle_from_json_text, bundle_make, bundle_to_json
from tropfen.data.config import config_path
from tropfen.data.fileio import write_private_file

AUTO_NAME = "schluesselbund_auto.json"


def auto_dir() -> str:
    return os.path.dirname(os.path.abspath(config_path()))


def auto_path(folder: str = None) -> str:
    return os.path.join(folder or auto_dir(), AUTO_NAME)


def auto_load(folder: str = None):
    """(Bund, Herkunft) – None, wenn es noch keinen gibt; ValueError, wenn die Datei kaputt ist."""
    p = auto_path(folder)
    if not os.path.exists(p): return None
    try:
        if os.path.getsize(p) > resources.MAX_BUNDLE_BYTES: raise ValueError("zu groß")
        with open(p, "r", encoding="utf-8-sig") as f: text = f.read()
    except OSError as e:
        raise ValueError(f"Automatischer Schlüsselbund nicht lesbar ({e}).") from None
    d, _warn = bundle_from_json_text(text)
    try:
        herkunft = json.loads(text).get("herkunft", "")
    except (ValueError, AttributeError):
        herkunft = ""
    return d, herkunft if isinstance(herkunft, str) else ""


def auto_save(m1: str, m2: str, m3: str, extra_text: str, herkunft: str, folder: str = None) -> str:
    """Neuen automatischen Schlüsselbund speichern; der bisherige wird daneben aufbewahrt. Rückgabe: Pfad."""
    p = auto_path(folder)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p):
        try:
            old, _h = auto_load(folder)
            stamp = datetime.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d_%H%M")
            keep = os.path.join(os.path.dirname(p), f"schluesselbund_auto_{stamp}_{old['fingerprint'][:9]}.json")
            if not os.path.exists(keep): os.replace(p, keep)
        except (ValueError, OSError, TypeError):
            pass                                          # kaputte alte Datei: wird einfach ersetzt
    b = bundle_make(m1, m2, m3, extra_text)
    b["herkunft"] = herkunft
    write_private_file(p, bundle_to_json(b).encode("utf-8"))
    return p


def auto_create(folder: str = None) -> tuple:
    """Zufälligen automatischen Schlüsselbund anlegen (nur, wenn es noch keinen gibt). Rückgabe wie auto_load."""
    got = auto_load(folder)
    if got is not None: return got
    secrets = [generate_secret(GEN_GROUPS[k]) for k in ("S1", "S2", "S3", "S3")]
    herkunft = (f"zufällig erzeugt am {datetime.date.today().strftime('%d.%m.%Y')} – noch mit niemandem geteilt "
                "(Live verbinden und Schlüssel tauschen, oder die Datei weitergeben)")
    auto_save(*secrets, herkunft, folder=folder)
    return auto_load(folder)
