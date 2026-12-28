#!/usr/bin/env python3
"""Sprachdatei-Vorlage erzeugen (Punkt 38): sammelt alle sichtbaren deutschen Texte der App (Python) und des
Discord-Plugins / der Web-App / der Browser-Erweiterung (JavaScript) und schreibt eine Vorlage im gemeinsamen Format

  {"format": "tropfen-sprache", "v": 1, "sprache": "xx", "name": "…", "texte": {"Deutscher Text": "Übersetzung", …}}

Platzhalter: {0}, {1} … stehen für eingesetzte Werte (aus f"…{x}…" bzw. `…${x}…`) und müssen in der Übersetzung
vorkommen (Reihenfolge darf sich ändern). Leere Übersetzung = Text bleibt deutsch.

  python tools/i18n_extract.py vorlage  > sprache-xx.json        neue Vorlage
  python tools/i18n_extract.py fehlend tropfen/i18n/en.json      zeigt Texte ohne Übersetzung und leere Einträge;
                                                                 Rückgabewert 1, wenn es welche gibt (für Tests)
  python tools/i18n_extract.py aktualisieren tropfen/i18n/en.json  neue Texte (leer) einfügen – entfernt nie etwas
  python tools/i18n_extract.py veraltet tropfen/i18n/en.json     VORSCHLÄGE: Einträge, deren feste Teile so in keinem
                                                                 Quelltext mehr stehen. Von Hand prüfen – manche Texte
                                                                 setzt das Programm erst zusammen („P{0} · Funk 3 kHz …“)

(3.9.7, Grok C-29) Technische Zeichenketten (Registrierungspfade, CSS, Dateinamen, Kennungen der Verschlüsselung,
Protokollzeilen, Vergleichswörter) werden nicht mehr gesammelt; JavaScript wird richtig zerlegt (Vorlagen in Vorlagen).
"""
import ast, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Alle Fenster der App von selbst – ein neues Fenster kann so nicht vergessen werden (die Hilfe hat je Sprache eine eigene
# Fassung; posixshell.py schreibt Dateien für Dateimanager, übersetzt wird dort nur, was in t(…) steht)
PY_UI = sorted("tropfen/gui/" + f for f in os.listdir(os.path.join(ROOT, "tropfen", "gui"))
               if f.endswith(".py") and f not in ("__init__.py", "posixshell.py", "leistelinux.py") and not f.startswith("help")) + [
         "tropfen/audio/link.py", "tropfen/audio/live.py", "tropfen/audio/looptest.py", "tropfen/deps.py",
         "android/app/src/main/python/tkweb/core.py", "android/app/src/main/python/tkweb/dialogs.py",
         "android/app/src/main/python/tropfen_android/main.py", "android/app/src/main/python/tropfen_android/platform.py", "android/app/src/main/python/tropfen_android/usbplatte.py"]
# Meldungen, die die Oberfläche zeigt (Schritt über dem Balken, Protokoll im Fenster): Texte in say(…) und log(…),
# und Hilfsfunktionen außerhalb der Oberfläche, die Anzeige-Texte bauen und dabei jeden Teil mit _t(…) übersetzen
PY_MELD = {"tropfen/laufwerk/dienst.py": ("say", "log", "t", "_t"), "tropfen/laufwerk/windows.py": ("_m",),
           "tropfen/audio/channeltest.py": ("_t",), "tropfen/audio/ofdm.py": ("_t",), "tropfen/audio/session.py": ("_t",),
           "tropfen/app/radio.py": ("_t",), "tropfen/app/ofdm_settings.py": ("_t",), "tropfen/data/filetypes.py": ("t",),
           "tropfen/resources.py": ("_t",), "tropfen/audio/live.py": ("_t",), "tropfen/audio/link.py": ("_t",),
           "tropfen/gui/posixshell.py": ("t",),
           # Protokoll des Laufwerke-Fensters: Meldungen des iSCSI-Ziels und des Trägers
           "tropfen/laufwerk/iscsi.py": ("log",), "tropfen/laufwerk/traeger.py": ("log",), "tropfen/laufwerk/linux.py": ("log",),
           "tropfen/laufwerk/ablage.py": ("_t",), "tropfen/laufwerk/gesundheit.py": ("t", "_t"),
           "tropfen/app/notfallkarte.py": ("_t",), "tropfen/data/fido.py": ("FidoFehler",), "tropfen/data/tresor.py": ("t",)}
PY_ERR = ["android/app/src/main/python/sounddevice.py", "android/app/src/main/python/serial/__init__.py", "tropfen/gui/posixshell.py", "tropfen/laufwerk", "tropfen/errors.py", "tropfen/data/erweiterungen.py", "tropfen/core/stego.py", "tropfen/core", "tropfen/data", "tropfen/audio", "tropfen/app"]
JS = ["discord/src/plugin.js", "discord/src/liveui.js", "discord/src/hilfeui.js", "discord/src/voice.js", "discord/src/qrui.js", "discord/src/looptest.js", "discord/src/funk/link.js", "discord/src/funk/live.js", "discord/src/funk/runner.js", "discord/src/erweiterungen.js", "discord/src/stego.js", "discord/src/qrbund.js", "discord/src/sync.js", "discord/src/syncnet.js", "discord/src/core.js",
      "discord/src/engine.js", "discord/src/webdiscord.js", "discord/src/selfupdate.js", "discord/src/unterschrift.js", "discord/src/worker.js", "discord/src/muster.js", "discord/src/qr.js",
      "discord/src/tresor.js", "discord/src/tresorui.js", "discord/src/sicherheit.js", "discord/src/filecheck.js", "discord/src/fehlerschutz.js", "discord/src/koppeln.js", "discord/src/wuerfeln.js", "discord/src/ordner.js", "discord/src/helfer.js", "discord/src/tonui.js", "discord/src/funk/ton.js",
      "discord/src/funk/linkkeys.js", "discord/src/funk/session.js", "discord/src/funk/channeltest.js",
      "discord/ext-src/discord-bridge.js", "discord/ext-src/discord-main.js", "discord/ext-src/engine-frame.js",
      "discord/web-src/app.js", "discord/web-src/demo.js", "discord/web-src/index.html", "discord/web-src/demo.html",
      "discord/ext-src/content.js", "discord/ext-src/panel-init.js", "discord/ext-src/panel.html", "discord/ext-src/background.js", "discord/ext-src/seiten.js", "discord/src/wache.js", "discord/src/papierkorb.js", "discord/src/tasten.js", "discord/src/teile.js", "discord/src/signaturen.js", "discord/src/aufteilen.js", "discord/ext-src/chat-frame.js",
      "discord/src/angaben.js", "discord/src/angabenui.js", "discord/src/bundliste.js", "discord/src/downloads.js", "discord/src/einmal.js", "discord/src/fortschritt.js", "discord/src/mitschnitt.js",
      "discord/src/notfallkarte.js", "discord/src/passkey.js", "discord/src/qrlesen.js", "discord/src/ansicht.js", "discord/src/bremse.js",
      "discord/src/inhalt.js", "discord/src/lwdatei.js", "discord/src/lwui.js", "discord/src/protokoll.js", "discord/src/quelle.js", "discord/src/senke.js", "discord/src/suchen.js", "discord/src/syncordner.js",
      "discord/src/funk/bfsk.js"]
# JavaScript-Dateien ohne eigene Oberflächentexte. Jede andere neue Datei muss oben in JS stehen – sonst schlägt „fehlend“ an.
JS_OHNE = {"discord/src/hilfe_text.js", "discord/src/entpacken.js", "discord/src/staerke_listen.js", "discord/src/i18n.js", "discord/src/icons.js", "discord/src/staerke.js",
           "discord/src/bd.js", "discord/src/searchidx.js", "discord/src/funk/fft.js", "discord/src/funk/ldpc.js", "discord/src/funk/ofdm.js",
           "discord/src/funk/presets.js", "discord/web-src/entry.js", "discord/web-src/sw.js", "discord/ext-src/engine.html", "discord/ext-src/chat.html", "discord/ext-src/chats.js", "discord/ext-src/ablage.js", "discord/src/signatur.js", "discord/src/crc.js", "discord/src/inhalt_gross.js", "discord/web-src/speicher.js"}
JS_ORDNER = ("discord/src", "discord/src/funk", "discord/web-src", "discord/ext-src")

GERMAN = re.compile(r"[äöüÄÖÜß]|\b(der|die|das|und|nicht|ist|ein|eine|mit|für|von|zu|auf|bitte|noch|kein|keine|oder|wird|im|den|dem|des|aus|nur|alle|wie|als|bei|nach|Datei|Schlüssel|Text|Fehler|Stufe|Ordner|Bund|Kanal|Nachricht|Senden|Empfangen|Abbrechen|Schließen|Öffnen|Speichern|Zurück|Weiter|Fertig|Einstellungen|Sprache|Hilfe|Suche)\b", re.I)
SKIP = re.compile(r"^(https?:|[\w.-]+\.(py|js|json|trpf|wav|png|svg|txt|md|ico|exe|msi)$)|^<.*>$|^[%{}\[\]()\s\d.,:;/\\|_*+=#-]*$")


# (3.9.7, Grok C-29) keine Oberflächentexte, auch wenn sie so aussehen
TECHNIK = re.compile(
    r"^(Software|Directory|Drive|Local|HKEY_\w+)\\|\\shell\\|^@start |--[a-z]+(-[a-z]+)* ?\"?%|^--[a-z]"     # Registrierung, Befehle
    r"|^trpf-|^(text|image|audio|video|application)/|^text-align|^[a-z-]+:[\w# ]+;|\[(class|role|type|data-)[*^$~|]?=|^(input|form|div)\["   # CSS/HTML
    r"|^Tropfen[\d.]*/|\|\{\d\}\||^\*\.\w+|^[\w{}.-]+\.(part|wav|pyw|cmd|txt|json|png|html)$|\(\\d\+\)"                       # Kennungen, Dateien, Muster
    r"|\[ScriptBlock\]|\(\?:|^TROPFEN(-UI)?: |^\[Tropfen\] |^T?(Label|Button|Entry|Frame|Combobox|Checkbutton|Labelframe|Notebook|Scrollbar)\."
    r"|^\w+\.(T[A-Z][a-z]+|flaeche|unten|label|padding|Heading)$|^\*Text\.pad|^Tropfen-LW|^D-Bus: |^S1\(1a|^row trpf-|^laufwerk:$|^ÇüéâäàåçêëèïîìÄ|^system volume information$|^ (ist kein Base64|hat die falsche Länge)$|^\((prefers|pointer)-?[\w-]*: ?\w+\)$|^var\(--|^xft\.dpi:$")   # Aussehen
TECHNIK_WORTE = frozenset("""Toplevel|Item|Cell|Treeview|Treeview.Item|Treeview.Cell|Listbox|Canvas|Tk|Frame|Vertical.TScrollbar|Horizontal.TScrollbar|TLabelframe.Label
Segoe UI|Segoe UI Emoji|Consolas|Icon|Microsoft|Windows|Python|Explorer|Downloads|Tropfen.Datei|Tropfen.Laufwerk
User-Agent|Bearer |not found|Escape|Enter|#text|vincent burel|cable input|cable output|/im|ÖLLERS55
Running|Stopped|Disabled|Missing|System|Number|Letter|Nr|Reserved|Recovery|Label|Size|Bus|Teile|Serial|Angefangen
lässt die Tropfen-Platte nicht los|alte Tropfen-Sitzungen: 0,|kein lesbares BFSK|Achtung|background:|Unbekannter Laufwerks-Auftrag: |bund:|datei:|Sprachnachricht-
Tropfen-Direktschluessel|Tropfen-Leiste|Tropfen-Festplatte|Tropfen-Oberflaeche|Tropfen-Schluesselbund|Tropfen-Fingerabdruck|Tropfen-Schutz|Tropfen-Tresor
.txt,text/plain|Files|msg bad|note|msg|row note
Tropfen-Bildschirm|Tropfen-Platz|lesen warten|lesen lang|lesen nicht|Kalyna|Kuznyechik|Command|Control|Return|Entry|seite:|{0} ({1}).txt|Tropfen – 
Vertical|Horizontal|Checkbutton|Radiobutton|Menu|Misc|Tropfen.App|lucida console|color:|row trpf-row| / Language|Exception in Tkinter callback
Knopf|Haupt|Still|Reiter|Haken|Punkt|Pfeil|Karte|Feld-|Pfeil-d|GESPERRT - mit Tropfen entsperren.txt|Documents
Anna: |Bert: |Camellia|SEED|LEA|Serpent|Twofish|Bindung|fido:|Tropfen-Angaben/1/|noopener noreferrer|#einstellungen|singulär|Es fehl|Schlüsselbund passt|schlüsseln|{0} Tropfen S{1}
Tropfen-QR-lesen|Tropfen-Schluessel|Intel|Zip""".replace("\n", "|").split("|") + ["Exception in Tkinter callback\n", "Kennung|", "Tropfen {0}/{1} {2}\n", " Tropfen S{0} · {1}"])                                 # (Namen vor Chat-Nachrichten: nie übersetzen)


KLEIN = frozenset(("ja", "nein", "nie", "keine", "immer", "nochmal", "vier: Kalyna, Kuznyechik, SM4, ARIA"))             # ganze Texte aus einem kleinen Wort (Auswahllisten) – sonst sähen sie wie Bezeichner aus


def ui_text(s: str, loose: bool = False) -> bool:
    if s in KLEIN: return True
    if s in TECHNIK_WORTE or TECHNIK.search(s): return False
    if len(s) > 200 and not re.search(r"\s", s): return False                    # Zeichenvorrat (Alphabet), kein Text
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


def _py_direkt(path, calls=("_t", "N_")):
    """Feste Texte, die gleich in _t("…") oder N_("…") stehen: sicher Anzeige-Texte, auch kurze Wörter („dir“, „unbekannt“)."""
    for n in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
        if isinstance(n, ast.Call) and _aufruf(n.func) in calls and n.args:
            for c in (n.args[0].body, n.args[0].orelse) if isinstance(n.args[0], ast.IfExp) else (n.args[0],):
                if isinstance(c, ast.Constant) and isinstance(c.value, str) and re.search(r"[A-Za-zÄÖÜäöüß]{2}", c.value): yield c.value


def _py_fortschritt(path):
    """Texte neben dem Fortschrittsbalken: stage(kennung, text), progress(anteil, text), kdf_slot(art, kennung, text),
       tick(text) und die Pläne [(kennung, sekunden, text), …]."""
    def text(n):
        if isinstance(n, ast.IfExp): yield from text(n.body); yield from text(n.orelse)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str): yield n.value
        elif isinstance(n, ast.JoinedStr):
            i, o = 0, ""
            for v in n.values:
                if isinstance(v, ast.Constant): o += str(v.value)
                else: o += "{%d}" % i; i += 1
            yield o
    stelle = {"stage": 1, "progress": 1, "kdf_slot": 2, "tick": 0}
    for n in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
        if isinstance(n, ast.Call) and _aufruf(n.func) in stelle and len(n.args) > stelle[_aufruf(n.func)]:
            yield from text(n.args[stelle[_aufruf(n.func)]])
        elif isinstance(n, ast.Tuple) and len(n.elts) == 3 and re.match(r"(file|kdf|s1|bfsk|ofdm)\b", next(text(n.elts[0]), "")):
            yield from text(n.elts[2])


def _py_konstanten(path):
    """Meldungen, die als Konstante oben in der Datei stehen (S1_MISMATCH_MSG = "Prüfung S1 fehlgeschlagen: …")."""
    for n in ast.parse(open(path, encoding="utf-8").read()).body:
        if isinstance(n, ast.Assign) and all(isinstance(z, ast.Name) and re.fullmatch(r"[A-Z][A-Z0-9_]+", z.id) for z in n.targets):
            for c in ast.walk(n.value):
                if isinstance(c, ast.Constant) and isinstance(c.value, str) and " " in c.value.strip(): yield c.value


# ---------- JavaScript ----------
JS_ESC = {"n": "\n", "t": "\t", "r": "\r", "v": "\v", "f": "\f", "b": "\b", '"': '"', "'": "'", "\\": "\\", "`": "`", "$": "$", "\n": ""}
JS_WORT = re.compile(r"[\w$]+")
VOR_MUSTER = set("(,=:[!&|?{};+-*%~^<>")                         # nach diesen Zeichen ist „/“ der Anfang eines Musters
VOR_MUSTER_WORT = {"return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do", "await"}


def _js_unescape(s):
    return re.sub(r"\\(u\{[0-9a-fA-F]+\}|u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)",
                  lambda m: chr(int(m.group(1)[2:-1] if m.group(1).startswith("u{") else m.group(1)[1:], 16)) if m.group(1)[0] in "ux" and len(m.group(1)) > 1
                  else JS_ESC.get(m.group(1), m.group(1)), s, flags=re.S)


def _js_zerlegen(src):
    """Alle Zeichenketten und Vorlagen eines JavaScript-Quelltexts der Reihe nach. Vorlagen: ${…} -> {0}, {1} …; Texte und
       Vorlagen INNERHALB von ${…} kommen einzeln dazu (vorher zerriss ein regulärer Ausdruck sie am ersten `)."""
    out, n = [], len(src)

    def kette(i):
        q, j = src[i - 1], i
        while j < n and src[j] != q: j += 2 if src[j] == "\\" else 1
        return src[i:j], j + 1

    def vorlage(i):
        platz, teile, nr = len(out), [], 0
        out.append(None)
        while i < n and src[i] != "`":
            if src[i] == "\\": teile.append(src[i:i + 2]); i += 2
            elif src.startswith("${", i): teile.append("{%d}" % nr); nr += 1; i = code(i + 2, True)
            else: teile.append(src[i]); i += 1
        out[platz] = _js_unescape("".join(teile))
        return i + 1

    def muster(i):
        klasse = False
        while i < n and src[i] != "\n":
            if src[i] == "\\": i += 2; continue
            if src[i] == "[": klasse = True
            elif src[i] == "]": klasse = False
            elif src[i] == "/" and not klasse: return i + 1
            i += 1
        return i

    def code(i, innen=False):
        tiefe, davor = 0, ""
        while i < n:
            c = src[i]
            if c.isspace(): i += 1; continue
            if src.startswith("//", i): i = src.find("\n", i); i = n if i < 0 else i; continue
            if src.startswith("/*", i): i = src.find("*/", i + 2); i = n if i < 0 else i + 2; continue
            if c in "\"'": s, i = kette(i + 1); out.append(_js_unescape(s)); davor = "text"; continue
            if c == "`": i = vorlage(i + 1); davor = "text"; continue
            if c == "/" and (not davor or davor in VOR_MUSTER or davor in VOR_MUSTER_WORT): i = muster(i + 1); davor = "text"; continue
            m = JS_WORT.match(src, i)
            if m: davor, i = m.group(), m.end(); continue
            if c == "{": tiefe += 1
            elif c == "}":
                if innen and not tiefe: return i + 1
                tiefe -= 1
            davor = c; i += 1
        return i
    code(0)
    return out


def _js_strings(path):
    src = open(path, encoding="utf-8").read()
    if path.endswith(".html"):
        for m in re.finditer(r">([^<>{}]+)<|(?:title|placeholder|aria-label|content)=\"([^\"]+)\"", src):
            v = (m.group(1) or m.group(2) or "").strip()
            if v: yield v
        src = "\n".join(re.findall(r"<script\b[^>]*>(.*?)</script\b[^>]*>", src, re.S | re.I))
    src = re.sub(r"^\s*(import|export \* from)[^\n]*\n", "\n", src, flags=re.M)
    yield from _js_zerlegen(src)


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
                for s in _py_direkt(f, ("t",) if rel.endswith("laufwerk/ordner.py") else ("_t", "N_")):
                    if s not in seen: seen.add(s); keys.append(s)
                for s in _py_fortschritt(f): add(s, True)
                for s in _py_konstanten(f): add(s)
                if rel in PY_MELD:                          # Anzeige-Texte (Hilfsfunktionen auch kurze: „1 Paket“)
                    for s in _py_strings(f, only_raise=True, calls=PY_MELD[rel], nur_aufrufe=True):
                        add(s, rel not in ("tropfen/laufwerk/dienst.py", "tropfen/laufwerk/windows.py"))
    for n in ast.parse(open(os.path.join(root, "tropfen/i18n/__init__.py"), encoding="utf-8").read()).body:   # Texte für die eigenen Fenster von Tk
        if isinstance(n, ast.Assign) and _aufruf(n.targets[0]) == "TK_TEXTE":
            for en, de in ast.literal_eval(n.value).items():
                if en != de and de not in seen: seen.add(de); keys.append(de)
    unbekannt = [f"{d}/{x}" for d in JS_ORDNER if os.path.isdir(os.path.join(root, d)) for x in sorted(os.listdir(os.path.join(root, d)))
                 if x.endswith((".js", ".html")) and f"{d}/{x}" not in JS_OHNE and f"{d}/{x}" not in JS]
    if unbekannt: raise SystemExit(f"i18n_extract: neue Dateien in JS oder JS_OHNE eintragen: {unbekannt}")
    for f in JS:
        p = os.path.join(root, f)
        if os.path.exists(p):
            for s in _js_strings(p): add(s, not p.endswith(("core.js", "sync.js", "syncnet.js")))
    return keys


def veraltet(texte: dict, gesammelt: set, root=ROOT) -> list:
    """Einträge, die weder gesammelt werden noch (alle festen Teile, ab 3 Zeichen, ohne Satzzeichen am Rand) irgendwo im Quelltext
       stehen. Viele Texte entstehen erst im Programm (Tabellen, zusammengesetzte Sätze) – die sammelt niemand, gebraucht werden sie doch."""
    quellen = []
    for d in ("tropfen", "discord/src", "discord/web-src", "discord/ext-src", "android/app/src/main/python", "Tropfen.pyw"):
        p = os.path.join(root, d)
        fs = [p] if os.path.isfile(p) else [os.path.join(dp, x) for dp, _, f in os.walk(p) for x in f if x.endswith((".py", ".js", ".html"))]
        for f in fs:
            t = open(f, encoding="utf-8").read()
            quellen.append(t)
            if f.endswith(".py"):                                  # „…“ über mehrere Zeilen zusammengesetzt
                try: quellen.append("\n".join(n.value for n in ast.walk(ast.parse(t)) if isinstance(n, ast.Constant) and isinstance(n.value, str)))
                except SyntaxError: pass
            else: quellen.append("\n".join(x for x in _js_strings(f) if x))
    alles = "\n".join(quellen)
    teile = lambda k: [t.strip(" ·:–(),.;…!?\n") for t in re.split(r"\{\d+\}|\n| – | · |: | \(|\) ", k)]
    return [k for k in texte if k not in gesammelt and not all(t in alles for t in teile(k) if len(t) >= 3)]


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
            leer = [k for k, v in t.items() if not v and k not in set(miss)]
            for k in miss + leer: print(json.dumps(k, ensure_ascii=False))
            print(f"{len(miss)} von {len(keys)} ohne Übersetzung" + (f", dazu {len(leer)} leere Einträge" if leer else ""), file=sys.stderr)
            return 1 if miss or leer else 0
        for k in keys: t.setdefault(k, "")
        with open(argv[2], "w", encoding="utf-8") as f: f.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
        print(f"{len(t)} Texte, {len(miss)} ohne Übersetzung")
    elif cmd == "veraltet":
        data = json.load(open(argv[2], encoding="utf-8"))
        alt = veraltet(data["texte"], set(keys))
        for k in alt: print(json.dumps(k, ensure_ascii=False))
        print(f"{len(alt)} vielleicht veraltet, {len(data['texte'])} Einträge", file=sys.stderr)
    else:
        print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv) or 0)
