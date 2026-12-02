"""Daten-Schicht (3.8.6): gespeicherte Schlüsselbunde verschiedener Personen – bleiben nach dem Beenden erhalten.

   Ordner „schluesselbuende“ im Einstellungsordner (Windows %APPDATA%\\Tropfen\\schluesselbuende, Linux
   ~/.config/tropfen/schluesselbuende, Android: privater Ordner der App). Je Person eine Datei im normalen
   Tropfen-Schlüsselbund-Format (.json) mit zusätzlichem Feld „name“ – also auch mit „Schlüsselbund laden…“ lesbar.
   Wie jeder Schlüsselbund UNVERSCHLÜSSELT: wer an das Gerät kommt, kann sie lesen."""
import hashlib, json, os, re

from tropfen import resources
from tropfen.data.bundle import bundle_from_json_text, bundle_make, bundle_to_json
from tropfen.data.config import config_path
from tropfen.data.fileio import write_private_file

DIR_NAME = "schluesselbuende"
MAX_NAME = 60
MAX_ENTRIES = 500


def store_dir(folder: str = None) -> str:
    return folder or os.path.join(os.path.dirname(os.path.abspath(config_path())), DIR_NAME)


def clean_name(name: str) -> str:
    name = re.sub(r"[\x00-\x1f\x7f]", "", str(name or "")).strip()
    name = re.sub(r"\s+", " ", name)[:MAX_NAME]
    if not name: raise ValueError("Bitte einen Namen angeben (z. B. „Anna“ oder „Funkrunde Nord“).")
    return name


def _file_for(name: str, folder: str = None) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", name.lower()).strip("_")[:30] or "bund"
    h = hashlib.sha256(name.casefold().encode("utf-8")).hexdigest()[:8]
    return os.path.join(store_dir(folder), f"{slug}_{h}.json")


def _read(path: str):
    if os.path.getsize(path) > resources.MAX_BUNDLE_BYTES: raise ValueError("zu groß")
    with open(path, "r", encoding="utf-8-sig") as f: text = f.read()
    d, warn = bundle_from_json_text(text)
    obj = json.loads(text)
    name = obj.get("name") if isinstance(obj.get("name"), str) else os.path.splitext(os.path.basename(path))[0]
    return name, d, warn


def list_all(folder: str = None) -> list:
    """[(Name, Fingerabdruck, Pfad)] nach Namen sortiert – kaputte Dateien werden übersprungen."""
    out = []
    try:
        files = sorted(os.listdir(store_dir(folder)))[:MAX_ENTRIES]
    except OSError:
        return []
    for fn in files:
        if not fn.lower().endswith(".json"): continue
        p = os.path.join(store_dir(folder), fn)
        try:
            name, d, _w = _read(p)
        except (OSError, ValueError, TypeError):
            continue
        out.append((name, d["fingerprint"], p))
    return sorted(out, key=lambda x: x[0].casefold())


def exists(name: str, folder: str = None) -> bool:
    try:
        n = clean_name(name).casefold()
    except ValueError:
        return False
    return any(x[0].casefold() == n for x in list_all(folder))


def save(name: str, m1: str, m2: str, m3: str, extra_text: str, herkunft: str = "", folder: str = None) -> str:
    """Schlüsselbund unter einem Namen speichern (gleicher Name = ersetzen). Rückgabe: Pfad."""
    name = clean_name(name)
    for n, _fp, p in list_all(folder):                    # gleicher Name (anders geschrieben): bisherige Schreibweise
        if n.casefold() == name.casefold():
            name = n
            if p != _file_for(name, folder):
                try: os.remove(p)
                except OSError: pass
    b = bundle_make(m1, m2, m3, extra_text)
    b["name"] = name
    if herkunft: b["herkunft"] = herkunft
    p = _file_for(name, folder)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    write_private_file(p, bundle_to_json(b).encode("utf-8"))
    return p


def load(name: str, folder: str = None):
    """(Bund wie bundle_parse, Warnung) für den Namen – KeyError, wenn es ihn nicht gibt."""
    n = clean_name(name).casefold()
    for nm, _fp, p in list_all(folder):
        if nm.casefold() == n:
            _n, d, warn = _read(p)
            return d, warn
    raise KeyError(name)


def delete(name: str, folder: str = None) -> bool:
    n = clean_name(name).casefold()
    for nm, _fp, p in list_all(folder):
        if nm.casefold() == n:
            os.remove(p); return True
    return False


def label(name: str, fp: str) -> str:
    return f"{name}  ·  {fp}"


def name_from_label(lbl: str) -> str:
    return (lbl or "").rsplit("  ·  ", 1)[0]
