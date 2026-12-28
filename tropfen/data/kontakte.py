"""Daten-Schicht (3.8.6): gespeicherte Schlüsselbunde verschiedener Personen – bleiben nach dem Beenden erhalten.

   Ordner „schluesselbuende“ im Einstellungsordner (Windows %APPDATA%\\Tropfen\\schluesselbuende, Linux
   ~/.config/tropfen/schluesselbuende, Android: privater Ordner der App). Je Person eine Datei im normalen
   Tropfen-Schlüsselbund-Format (.json) mit zusätzlichem Feld „name“ – also auch mit „Schlüsselbund laden…“ lesbar.
   (3.9.7) Ist der Tresor an (data/tresor.py), liegen sie verschlüsselt als „p_….trpk“ da – auch der Dateiname verrät dann
   nicht mehr, von wem der Schlüsselbund ist. Ohne Tresor sind sie lesbar für jeden, der an das Gerät kommt."""
import hashlib, json, os, re, time

from tropfen import resources
from tropfen.core import merkzeichen
from tropfen.core.keys import parse_extra
from tropfen.data.bundle import bundle_from_json_text, bundle_make, bundle_to_json
from tropfen.data.config import config_path
from tropfen.data import protokoll, tresor
from tropfen.data.fileio import same_file
from tropfen.errors import klartext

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


def _tresor_dir(folder: str = None) -> str:
    return os.path.dirname(store_dir(folder))


def _file_for(name: str, folder: str = None) -> str:
    """Pfad für einen Namen – im Tresor ohne lesbaren Namen. TresorZu, wenn der Tresor gesperrt ist."""
    t = tresor.name_im_tresor(name, _tresor_dir(folder))
    return os.path.join(store_dir(folder), t) if t else datei_klar(name, folder)


def datei_klar(name: str, folder: str = None) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", name.lower()).strip("_")[:30] or "bund"
    h = hashlib.sha256(name.casefold().encode("utf-8")).hexdigest()[:8]
    return os.path.join(store_dir(folder), f"{slug}_{h}.json")


def text_lesen(path: str) -> str:
    """Inhalt einer Schlüsselbund-Datei (JSON-Text), verschlüsselt oder nicht."""
    return tresor.lesen(path, "bund", os.path.dirname(os.path.dirname(os.path.abspath(path))),
                        resources.MAX_BUNDLE_BYTES).decode("utf-8-sig")


def schreiben(path: str, text: str) -> str:
    """Schlüsselbund-Datei schreiben (im Tresor verschlüsselt). Rückgabe: wirklicher Pfad."""
    return tresor.schreiben(path, text.encode("utf-8"), "bund", os.path.dirname(os.path.dirname(os.path.abspath(path))))


def _read(path: str):
    return _read_text(text_lesen(path), path)


def _read_text(text: str, path: str):
    d, warn = bundle_from_json_text(text)
    obj = json.loads(text)
    name = obj.get("name") if isinstance(obj.get("name"), str) else os.path.splitext(os.path.basename(path))[0]
    return name, d, warn


def _scan(folder: str = None, ganz: bool = False):
    """([(Name, Prüfwert, Pfad)], [(Dateiname, Grund, Name)]) – lesbare und nicht lesbare Schlüsselbund-Dateien. ganz: statt des Pfads der Inhalt."""
    gut, kaputt = [], []
    try:
        files = sorted(os.listdir(store_dir(folder)))[:MAX_ENTRIES]
    except OSError:
        return [], []
    for fn in files:
        if not fn.lower().endswith((".json", tresor.ENDUNG)): continue
        p = os.path.join(store_dir(folder), fn)
        try:
            name, d, _w = _read(p)
        except (OSError, ValueError, TypeError, RecursionError) as e:
            kaputt.append((fn, klartext(e), _name_roh(p, fn)))
            continue
        gut.append((name, d["pruefwert"], dict(d, pfad=p) if ganz else p))
    return sorted(gut, key=lambda x: x[0].casefold()), kaputt


def _name_roh(p: str, fn: str) -> str:
    """Name aus einer nicht lesbaren Datei, soweit es geht (für den Abgleich: so eine Datei nie als „gelöscht“ melden)."""
    try:
        if os.path.getsize(p) <= resources.MAX_BUNDLE_BYTES:
            obj = json.loads(text_lesen(p))
            if isinstance(obj, dict) and isinstance(obj.get("name"), str) and obj["name"].strip(): return obj["name"]
    except (OSError, ValueError, RecursionError):
        pass
    return os.path.splitext(fn)[0]


def list_all(folder: str = None) -> list:
    """[(Name, Prüfwert, Pfad)] nach Namen sortiert – kaputte Dateien werden übersprungen (siehe kaputte). (Prüfwert =
       interner, schneller Wert – nie anzeigen; den Fingerabdruck dazu liefert bundle.fingerprint_known, wenn schon
       berechnet.)"""
    return _scan(folder)[0]


def alle(folder: str = None) -> list:
    """[(Name, Inhalt wie bundle_parse, dazu „pfad“)] aller gespeicherten – jede Datei einmal gelesen (load() sucht jedes Mal den ganzen Ordner durch: Bei hundert
       Schlüsselbunden stand das Fenster dafür zwei Sekunden still)"""
    return [(name, d) for name, _pw, d in _scan(folder, ganz=True)[0]]


def kaputte(folder: str = None) -> list:
    """(3.9.7) [(Dateiname, Grund, Name)] der Schlüsselbund-Dateien, die gerade nicht lesbar sind – das Hauptfenster
       zeigt sie an, statt sie still verschwinden zu lassen; der Abgleich meldet sie nie als gelöscht."""
    return _scan(folder)[1]


def exists(name: str, folder: str = None) -> bool:
    try:
        n = clean_name(name).casefold()
    except ValueError:
        return False
    return any(x[0].casefold() == n for x in list_all(folder))


def save(name: str, m1: str, m2: str, m3: str, extra_text: str, herkunft: str = "", folder: str = None) -> str:
    """Schlüsselbund unter einem Namen speichern (gleicher Name = ersetzen, der bisherige kommt in den Papierkorb). Rückgabe: Pfad."""
    from tropfen.data import papierkorb                   # (spät: papierkorb benutzt dieses Modul)
    name, alt, werte = clean_name(name), [], []
    for n, pw, p in list_all(folder):                     # gleicher Name (anders geschrieben): bisherige Schreibweise
        if n.casefold() == name.casefold():
            name = n; alt.append(p); werte.append(pw)
    b = bundle_make(m1, m2, m3, extra_text)
    if "merkzeichen" not in b: b["merkzeichen"] = merkzeichen.neu(); merkzeichen.lernen(m1, m2, m3, parse_extra(extra_text), b["merkzeichen"])      # (3.9.7) core/merkzeichen.py
    b["name"] = name
    if herkunft: b["herkunft"] = herkunft
    neu = bundle_from_json_text(bundle_to_json(b))[0]["pruefwert"]
    for x, pw in zip(alt, werte):                         # (3.9.7) dieselben Schlüssel noch einmal gespeichert: Sie sind so alt wie vorher
        if pw == neu and erstellt(x): b["erstellt"] = min(b["erstellt"], erstellt(x))
    p = _file_for(name, folder)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for x, pw in zip(alt, werte):
        if pw != neu: papierkorb.hinein(dict(json.loads(text_lesen(x)), name=name), "ersetzt", folder)
    p = schreiben(p, bundle_to_json(b))
    for x in alt:                                         # erst wenn der neue sicher liegt, den alten Ort aufräumen
        if not same_file(x, p):
            try: resources.geduldig(os.remove, x)
            except OSError: pass
    protokoll.eintragen("bund_neu", name, os.path.dirname(store_dir(folder)))
    return p


def erstellt(pfad: str) -> str:
    """Seit wann es diesen Schlüsselbund gibt („2026-12-24T18:00:00“), „“ = unbekannt."""
    try: t = json.loads(text_lesen(pfad)).get("erstellt")
    except (OSError, ValueError, AttributeError, RecursionError): return ""
    return t[:19] if isinstance(t, str) and re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", t) else ""


def monate_alt(wann: str, jetzt: float = None) -> int:
    """So viele ganze Monate ist das her (0, wenn unbekannt)."""
    try: t = time.mktime(time.strptime(wann, "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, OverflowError): return 0
    return max(0, int(((time.time() if jetzt is None else jetzt) - t) / (365.25 / 12 * 86400)))


def umbenennen(alt: str, neu: str, folder: str = None) -> str:
    """Schlüsselbund umbenennen; Schlüssel und Datum bleiben. ValueError, wenn es den neuen Namen schon gibt. Rückgabe: der neue Name.
       Für den Geräte-Sync ist das ein gelöschter und ein neuer Eintrag – auf den anderen Geräten heißt er danach auch so."""
    neu, n = clean_name(neu), clean_name(alt).casefold()
    alle = list_all(folder); quelle = next(((nm, p) for nm, _pw, p in alle if nm.casefold() == n), None)
    if quelle is None:
        if tresor.zustand(_tresor_dir(folder)) == "zu": raise tresor.TresorZu()
        raise KeyError(alt)
    if quelle[0] == neu: return neu
    if neu.casefold() != n and any(nm.casefold() == neu.casefold() for nm, _pw, _p in alle): raise ValueError(f"„{neu}“ gibt es schon – bitte einen anderen Namen nehmen.")
    b = {k: v for k, v in json.loads(text_lesen(quelle[1])).items() if k != "pruefsumme"}
    p = schreiben(_file_for(neu, folder), bundle_to_json(dict(b, name=neu)))
    if not same_file(p, quelle[1]): resources.geduldig(os.remove, quelle[1])
    return neu


def load(name: str, folder: str = None):
    """(Bund wie bundle_parse, Warnung) für den Namen – KeyError, wenn es ihn nicht gibt."""
    n = clean_name(name).casefold()
    for nm, _fp, p in list_all(folder):
        if nm.casefold() == n:
            _n, d, warn = _read(p)
            return d, warn
    if tresor.zustand(_tresor_dir(folder)) == "zu": raise tresor.TresorZu()
    raise KeyError(name)


def delete(name: str, folder: str = None, grund: str = "geloescht") -> bool:
    """Schlüsselbund in den Papierkorb legen (30 Tage, data/papierkorb.py) und hier löschen – in dieser Reihenfolge: Klappt das Erste nicht,
       bleibt er, wo er ist."""
    from tropfen.data import papierkorb
    n = clean_name(name).casefold()
    for nm, _fp, p in list_all(folder):
        if nm.casefold() == n:
            papierkorb.hinein(dict(json.loads(text_lesen(p)), name=nm), grund, folder)
            resources.geduldig(os.remove, p); protokoll.eintragen("bund_weg", nm, os.path.dirname(store_dir(folder))); return True
    return False


def label(name: str, fp: str = None) -> str:
    """Eintrag der Auswahlliste: Name, dazu der (langsam abgeleitete) Fingerabdruck, wenn er schon bekannt ist (E4)."""
    return f"{name}  ·  {fp}" if fp else name


def name_from_label(lbl: str) -> str:
    return (lbl or "").rsplit("  ·  ", 1)[0]
