#!/usr/bin/env python3
"""Sprachdatei-Vorlage erzeugen (Punkt 38): sammelt alle sichtbaren deutschen Texte der App (Python) und des
Discord-Plugins / der Web-App / der Browser-Erweiterung (JavaScript) und schreibt eine Vorlage im gemeinsamen Format

  {"format": "tropfen-sprache", "v": 1, "sprache": "xx", "name": "…", "texte": {"Deutscher Text": "Übersetzung", …}}

Platzhalter: {0}, {1} … stehen für eingesetzte Werte (aus f"…{x}…" bzw. `…${x}…`) und müssen in der Übersetzung
vorkommen (Reihenfolge darf sich ändern). Leere Übersetzung = Text bleibt deutsch.

  python tools/i18n_extract.py vorlage  > sprache-xx.json        neue Vorlage
  python tools/i18n_extract.py fehlend tropfen/i18n/en.json      zeigt Texte ohne Übersetzung
  python tools/i18n_extract.py aktualisieren tropfen/i18n/en.json  neue Texte (leer) einfügen, veraltete entfernen
"""
import ast, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY_UI = ["tropfen/gui/app.py", "tropfen/gui/linkchat.py", "tropfen/gui/live_window.py", "tropfen/gui/quicklive.py",
         "tropfen/gui/syncdlg.py", "tropfen/gui/qrdlg.py", "tropfen/audio/link.py", "tropfen/audio/live.py", "tropfen/gui/setupwiz.py", "tropfen/audio/looptest.py", "tropfen/deps.py", "tropfen/gui/virtmic.py", "tropfen/gui/winshell.py", "tropfen/gui/theme.py", "tropfen/gui/laufwerke.py",
         "android/app/src/main/python/tropfen_android/main.py"]
# Meldungen, die die Oberfläche zeigt (Schritt über dem Balken, Protokoll im Fenster): Texte in say(…) und log(…),
# und Hilfsfunktionen außerhalb der Oberfläche, die Anzeige-Texte bauen und dabei jeden Teil mit _t(…) übersetzen
PY_MELD = {"tropfen/laufwerk/dienst.py": ("say", "log", "t"), "tropfen/laufwerk/windows.py": ("_m",),
           "tropfen/audio/channeltest.py": ("_t",), "tropfen/audio/ofdm.py": ("_t",), "tropfen/audio/session.py": ("_t",),
           "tropfen/app/radio.py": ("_t",), "tropfen/app/ofdm_settings.py": ("_t",), "tropfen/data/filetypes.py": ("t",),
           "tropfen/resources.py": ("_t",), "tropfen/audio/live.py": ("_t",), "tropfen/audio/link.py": ("_t",),
           # Protokoll des Laufwerke-Fensters: Meldungen des iSCSI-Ziels und des Trägers
           "tropfen/laufwerk/iscsi.py": ("log",), "tropfen/laufwerk/traeger.py": ("log",)}
PY_ERR = ["tropfen/laufwerk", "tropfen/errors.py", "tropfen/data/erweiterungen.py", "tropfen/core/stego.py", "tropfen/core", "tropfen/data", "tropfen/audio", "tropfen/app"]
JS = ["discord/src/plugin.js", "discord/src/liveui.js", "discord/src/hilfeui.js", "discord/src/voice.js", "discord/src/qrui.js", "discord/src/looptest.js", "discord/src/funk/link.js", "discord/src/funk/live.js", "discord/src/funk/runner.js", "discord/src/erweiterungen.js", "discord/src/stego.js", "discord/src/qrbund.js", "discord/src/sync.js", "discord/src/syncnet.js", "discord/src/core.js",
      "discord/web-src/app.js", "discord/web-src/demo.js", "discord/web-src/index.html", "discord/web-src/demo.html",
      "discord/ext-src/content.js", "discord/ext-src/panel-init.js", "discord/ext-src/panel.html", "discord/ext-src/background.js"]

GERMAN = re.compile(r"[äöüÄÖÜß]|\b(der|die|das|und|nicht|ist|ein|eine|mit|für|von|zu|auf|bitte|noch|kein|keine|oder|wird|im|den|dem|des|aus|nur|alle|wie|als|bei|nach|Datei|Schlüssel|Text|Fehler|Stufe|Ordner|Bund|Kanal|Nachricht|Senden|Empfangen|Abbrechen|Schließen|Öffnen|Speichern|Zurück|Weiter|Fertig|Einstellungen|Sprache|Hilfe|Suche)\b", re.I)
SKIP = re.compile(r"^(https?:|[\w.-]+\.(py|js|json|trpf|wav|png|svg|txt|md|ico|exe|msi)$)|^<.*>$|^[%{}\[\]()\s\d.,:;/\\|_*+=#-]*$")


def ui_text(s: str, loose: bool = False) -> bool:
    s2 = s.strip()
    if len(s2) < 2 or SKIP.search(s2) or not re.search(r"[A-Za-zÄÖÜäöüß]{2}", s2): return False
    if re.search(r"\{(?!\d+\})", s2) and ";" in s2 and ":" in s2 and "\n" in s: return False   # CSS (nicht: Text mit {0})
    if re.fullmatch(r"[a-z_][a-z0-9_.-]*", s2): return False                       # Schlüssel/Bezeichner
    if re.fullmatch(r"[A-Za-z0-9_]+", s2) and not re.fullmatch(r"[A-ZÄÖÜ][a-zäöüß]+", s2): return False
    if re.fullmatch(r"[A-Z][a-z]+[A-Z]\w*", s2): return False                       # CamelCase
    if GERMAN.search(s2) or re.fullmatch(r"[A-ZÄÖÜ][a-zäöüß]+\.?", s2): return True
    if not loose: return False
    # Oberflächen-Dateien: auch Texte ohne typisch deutsche Wörter („Live verbinden“, „Mehr…“), aber keinen Code
    if re.search(r"=>|\(\)|;|\$\{|^[.#<\[]|\.trpf-|^[A-Z_]{3,}$|^\w+\.\w+\(|%[sd]|\\[nt]", s2): return False
    if re.fullmatch(r"[\w-]+:[\w-]+", s2): return False
    return bool(re.search(r"[a-zäöüß]{2}", s2)) and (" " in s2 or s2[:1].isupper() or s2.endswith(("…", ":")))


# ---------- Python ----------
def _aufruf(f) -> str:
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


def _py_strings(path, only_raise=False, calls=(), nur_aufrufe=False):
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    docs = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            b = n.body[0]
            if isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant) and isinstance(b.value.value, str): docs.add(id(b.value))
    roots = [n for n in ast.walk(tree) if (isinstance(n, ast.Raise) and not nur_aufrufe) or
             (isinstance(n, ast.Call) and _aufruf(n.func) in calls)] if only_raise else [tree]
    seen = set()
    for r in roots:
        for n in ast.walk(r):
            if id(n) in seen: continue
            if isinstance(n, ast.JoinedStr):
                parts, i = [], 0
                for v in n.values:
                    if isinstance(v, ast.Constant): parts.append(str(v.value).replace("{", "{{").replace("}", "}}"))
                    else: parts.append("{%d}" % i); i += 1
                    seen.add(id(v))
                    if isinstance(v, ast.FormattedValue): [seen.add(id(x)) for x in ast.walk(v)]
                yield "".join(parts) if i else "".join(parts).replace("{{", "{").replace("}}", "}")
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                yield n.value


# ---------- JavaScript ----------
JS_STR = re.compile(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'|`((?:[^`\\]|\\.)*)`', re.S)
JS_ESC = {"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\", "`": "`", "$": "$"}


def _js_unescape(s):
    return re.sub(r"\\(u\{[0-9a-fA-F]+\}|u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)",
                  lambda m: chr(int(m.group(1)[2:-1] if m.group(1).startswith("u{") else m.group(1)[1:], 16)) if m.group(1)[0] in "ux" and len(m.group(1)) > 1
                  else JS_ESC.get(m.group(1), m.group(1)), s)


def _template(s):
    out, i, n, depth = [], 0, 0, 0
    while i < len(s):
        if s.startswith("${", i):
            j, depth = i + 2, 1
            while j < len(s) and depth:
                depth += {"{": 1, "}": -1}.get(s[j], 0); j += 1
            inner = s[i + 2:j - 1]
            for m in JS_STR.finditer(inner):                          # Texte in ${ a ? "x" : "y" } auch sammeln
                v = m.group(1) or m.group(2)
                if v: yield ("inner", _js_unescape(v))
            out.append("{%d}" % n); n += 1; i = j
        else:
            out.append(s[i]); i += 1
    yield ("main", _js_unescape("".join(out)))


def _js_strings(path):
    src = open(path, encoding="utf-8").read()
    if path.endswith(".html"):
        for m in re.finditer(r">([^<>{}]+)<|(?:title|placeholder|aria-label|content)=\"([^\"]+)\"", src):
            v = (m.group(1) or m.group(2) or "").strip()
            if v: yield v
        src = "\n".join(re.findall(r"<script[^>]*>(.*?)</script>", src, re.S))
    src = re.sub(r"^\s*(import|export \* from)[^\n]*\n", "\n", src, flags=re.M)
    src = re.sub(r"(?<![:\"'`\\])//[^\n]*", "", src)
    for m in JS_STR.finditer(src):
        if m.group(3) is not None:
            for _, v in _template(m.group(3)): yield v
        else:
            yield _js_unescape(m.group(1) if m.group(1) is not None else m.group(2))


def collect(root=ROOT):
    keys = []
    def add(s, loose=False):
        if s not in seen and ui_text(s, loose): seen.add(s); keys.append(s)
    seen = set()
    for f in PY_UI:
        p = os.path.join(root, f)
        if os.path.exists(p):
            for s in _py_strings(p): add(s, True)
    for d in PY_ERR:
        p = os.path.join(root, d)
        files = [p] if p.endswith(".py") else [os.path.join(dp, x) for dp, _, fs in os.walk(p) for x in sorted(fs) if x.endswith(".py")]
        for f in files:
            if os.path.exists(f):
                rel = os.path.relpath(f, root).replace(os.sep, "/")
                for s in _py_strings(f, only_raise=not f.endswith("errors.py")): add(s)
                for s in _py_strings(f, only_raise=True, calls=("N_",), nur_aufrufe=True): add(s, True)   # vorgemerkte Hinweise
                if rel in PY_MELD:                          # Anzeige-Texte (Hilfsfunktionen auch kurze: „1 Paket“)
                    for s in _py_strings(f, only_raise=True, calls=PY_MELD[rel], nur_aufrufe=True):
                        add(s, rel not in ("tropfen/laufwerk/dienst.py", "tropfen/laufwerk/windows.py"))
    for f in JS:
        p = os.path.join(root, f)
        if os.path.exists(p):
            for s in _js_strings(p): add(s, not p.endswith(("core.js", "sync.js", "syncnet.js")))
    return keys


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "vorlage"
    keys = collect()
    if cmd == "vorlage":
        print(json.dumps({"format": "tropfen-sprache", "v": 1, "sprache": "xx", "name": "Sprachname", "texte": {k: "" for k in keys}},
                         ensure_ascii=False, indent=1))
    elif cmd in ("fehlend", "aktualisieren"):
        data = json.load(open(argv[2], encoding="utf-8"))
        t = data["texte"]
        miss = [k for k in keys if not t.get(k)]
        if cmd == "fehlend":
            for k in miss: print(json.dumps(k, ensure_ascii=False))
            print(f"{len(miss)} von {len(keys)} ohne Übersetzung", file=sys.stderr)
        else:
            data["texte"] = {k: t.get(k, "") for k in keys}
            json.dump(data, open(argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"{len(keys)} Texte, {len(miss)} ohne Übersetzung")
    else:
        print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv) or 0)
