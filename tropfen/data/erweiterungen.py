"""Erweiterungen (Punkt 118): ein Format für App (Python) und Discord-Plugin/Web (discord/src/erweiterungen.js).

Eine Erweiterung ist EINE JSON-Datei – reine Beschreibung, kein ausführbarer Code (Tropfen ist ein Verschlüsselungs-
programm: fremder Code darf nie an die Schlüssel kommen). Ablage App: <Einstellungsordner>/erweiterungen/*.json;
Plugin/Web: „Erweiterung laden …“.

{"format": "tropfen-erweiterung", "v": 1, "id": "kurz-name", "name": "Anzeigename", "version": "1.0",
 "beschreibung": "…",
 "textbausteine": {"gruss": "Viele Grüße aus …"},            # „:gruss“ im Klartext wird vor dem Verschlüsseln ersetzt
 "vor_verschluesseln": [{"suche": "regex", "ersetze": "…", "gross_klein_egal": true}],
 "nach_entschluesseln": [{"suche": "…", "ersetze": "…"}],
 "sprache": {"format": "tropfen-sprache", …}}                # liefert eine zusätzliche Sprache (Punkt 38)
Ersetzen: \\1 … \\9 für Gruppen. Reguläre Ausdrücke bitte einfach halten (gleich in Python und JavaScript)."""
import json, os, re

FORMAT, VERSION = "tropfen-erweiterung", 1
MAX_RULES, MAX_PAT, MAX_REP, MAX_TEXT = 50, 200, 4000, 200_000


class ErweiterungError(ValueError):
    pass


def folder() -> str:
    from tropfen.data.config import config_dir
    return os.path.join(config_dir(), "erweiterungen")


def _rules(lst, where):
    out = []
    if lst is None: return out
    if not isinstance(lst, list) or len(lst) > MAX_RULES: raise ErweiterungError(f"„{where}“: höchstens {MAX_RULES} Regeln.")
    for r in lst:
        if not isinstance(r, dict) or not isinstance(r.get("suche"), str) or not isinstance(r.get("ersetze", ""), str):
            raise ErweiterungError(f"„{where}“: jede Regel braucht „suche“ und „ersetze“ (Text).")
        if not r["suche"] or len(r["suche"]) > MAX_PAT or len(r.get("ersetze", "")) > MAX_REP:
            raise ErweiterungError(f"„{where}“: Muster zu lang oder leer.")
        if re.search(r"\(\?[P<=!#]|\(\?[aiLmsux]", r["suche"]):
            raise ErweiterungError(f"„{where}“: diese Schreibweise gibt es nicht in beiden Sprachen – bitte einfache Muster.")
        try: rx = re.compile(r["suche"], re.I if r.get("gross_klein_egal") else 0)
        except re.error as e: raise ErweiterungError(f"„{where}“: Muster ungültig ({e}).") from None
        out.append((rx, r.get("ersetze", "")))
    return out


def parse(obj) -> dict:
    if isinstance(obj, (str, bytes)):
        try: obj = json.loads(obj)
        except ValueError: raise ErweiterungError("Erweiterung ist kein gültiges JSON.") from None
    if not isinstance(obj, dict) or obj.get("format") != FORMAT: raise ErweiterungError("Das ist keine Tropfen-Erweiterung.")
    if obj.get("v") != VERSION: raise ErweiterungError("Diese Erweiterung braucht eine neuere Tropfen-Version.")
    eid = obj.get("id")
    if not isinstance(eid, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", eid):
        raise ErweiterungError("„id“ fehlt oder ist ungültig (a–z, 0–9, - und _).")
    tb = obj.get("textbausteine") or {}
    if not isinstance(tb, dict) or len(tb) > 200 or not all(isinstance(k, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,30}", k) and isinstance(v, str) and len(v) <= MAX_REP for k, v in tb.items()):
        raise ErweiterungError("„textbausteine“: Kürzel (Buchstaben/Ziffern) -> Text.")
    sp = obj.get("sprache")
    if sp is not None and not (isinstance(sp, dict) and sp.get("format") == "tropfen-sprache" and isinstance(sp.get("texte"), dict)):
        raise ErweiterungError("„sprache“ ist keine Tropfen-Sprachdatei.")
    return {"id": eid, "name": str(obj.get("name") or eid)[:60], "version": str(obj.get("version") or "")[:20],
            "beschreibung": str(obj.get("beschreibung") or "")[:300], "textbausteine": dict(tb),
            "vor": _rules(obj.get("vor_verschluesseln"), "vor_verschluesseln"),
            "nach": _rules(obj.get("nach_entschluesseln"), "nach_entschluesseln"), "sprache": sp}


def _repl(template: str):
    return lambda m: re.sub(r"\\(\d)", lambda g: (m.group(int(g.group(1))) or "") if int(g.group(1)) <= (m.re.groups or 0) else "", template)


def _apply(rules, text):
    if not isinstance(text, str) or len(text) > MAX_TEXT: return text
    for rx, rep in rules: text = rx.sub(_repl(rep), text)
    return text


def expand_snippets(exts, text: str) -> str:
    tb = {}
    for e in exts: tb.update(e["textbausteine"])
    if not tb or not isinstance(text, str): return text
    return re.sub(r"(?<![A-Za-z0-9_:]):([A-Za-z0-9_-]{1,30})(?![A-Za-z0-9_-])", lambda m: tb.get(m.group(1), m.group(0)), text)


def before_encrypt(exts, text: str) -> str:
    text = expand_snippets(exts, text)
    for e in exts: text = _apply(e["vor"], text)
    return text


def after_decrypt(exts, text: str) -> str:
    for e in exts: text = _apply(e["nach"], text)
    return text


def load_all(path: str = None):
    """-> (Liste gültiger Erweiterungen, Liste von Fehlermeldungen)"""
    d = path or folder(); exts, errs = [], []
    try: names = sorted(os.listdir(d))
    except OSError: return exts, errs
    for n in names:
        if not n.lower().endswith(".json"): continue
        try:
            with open(os.path.join(d, n), encoding="utf-8") as f: exts.append(parse(f.read()))
        except (OSError, ErweiterungError) as e:
            errs.append(f"{n}: {e}")
    return exts, errs
