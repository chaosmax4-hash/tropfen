"""Runde 42: Meldungen aus Teilen in der gewählten Sprache (Englisch), ohne dass sich Deutsch ändert.

1) Statisch: jede Anzeige-Stelle der Oberfläche (Statuszeile, Protokolle, Meldungsfenster, Beschriftungen, Zustände und
   Fehler der Funk-Engines) wird in alle Varianten aufgefächert – „A“ + („B“ if x else „“), f"…{'Binär' if …}…",
   Zusätze wie „Achtung: zu laut“ und Hilfsfunktionen wie ofdm_wav_text/report_text. Jede Variante läuft durch die echte
   Übersetzung mit en.json und muss danach englisch sein. (So blieb z. B. das Live-Fenster bisher halb deutsch: die
   Sprachdatei kannte die Teile, aber nie den zusammengesetzten Satz.)
2) Laufzeit: Hilfstexte englisch, Dezimalpunkt statt -komma, Anführungszeichen, Text/anzeige, roh(); Deutsch unverändert.
3) Tk: Auswahllisten zeigen die Übersetzung (das Programm sieht weiter die deutschen Werte), Tabellenköpfe und
   Diagramm-Beschriftungen werden übersetzt."""
import ast, itertools, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import i18n_extract as X
from tropfen import i18n

fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True)
    if not c: fails += 1


# ---------------------------------------------------------------- 1) statische Prüfung
DE = re.compile(r"[äöüÄÖÜß„]|\b(der|die|das|und|nicht|ist|ein|eine|einen|mit|für|von|zu|zum|zur|auf|bitte|noch|kein|keine|"
                r"oder|wird|werden|im|den|dem|des|aus|nur|alle|wie|als|bei|nach|jetzt|erst|dann|sind|gespeichert|geladen|"
                r"gesendet|empfangen|Fehler|Stufe|Ordner|Nachricht|Datei|Dateien|Schlüssel|Laufwerk|Eingänge|Ausgänge|"
                r"Gegenstelle|Verbinde|Pegel|Bericht|Selbsttest|Binär|Aufräumen|Trotzdem|verbunden|getrennt|startet|läuft|"
                r"bereit|Empfang|Hinweis|Sekunden|Minuten|Paket|Pakete|Paketen|Zusatzpakete|Sitzung|Aufnahme|Aufnahmen|"
                r"Rahmen|Ruf|Quittung|Annahme|Segmente|Runde|Teil|wiederhole|robuster|messe|Strecke|Rückrichtung|Versuch|"
                r"Verbindung|abgelehnt|Abgelehnt)\b")
SAMPLE = "7"                                               # Platzhalter für unbekannte Werte (Zahlen, Namen)
TR_CALLS = {"_t", "t"}
SINKS_TR = {"_set_status", "log", "_log_bg", "_schritt_bg", "showinfo", "showwarning", "showerror", "askyesno",
            "askokcancel", "askyesnocancel", "askquestion", "title", "wm_title", "add_command", "add_checkbutton",
            "add_radiobutton", "add_cascade", "entryconfigure"}
SINKS_KW = {"text", "label", "title", "message"}
SINKS_RAW = {"insert", "create_text"}                     # Textfelder: dort übersetzt niemand mehr nachträglich
SINKS_ARG = {"_say": 1, "_set_state": 1, "_set_duplex": 1, "note": 0, "_fail": 1}
DICT_KEYS = {"error", "text"}                              # Ereignisse der Engines: ("fehler", {"error": …})
SKIP_FN = {"str", "repr", "join", "format", "get", "basename", "dirname", "upper", "lower", "title", "set", "t", "_t",
           "len", "int", "float", "round", "max", "min", "sorted", "list", "tuple", "dict", "abs", "sum"}
MAXV = 96
FUNKS = {}
for base in ("tropfen", "android/app/src/main/python"):
    for dp, _dn, fn in os.walk(os.path.join(ROOT, base)):
        for f in fn:
            if f.endswith(".py"):
                try: tree = ast.parse(open(os.path.join(dp, f), encoding="utf-8").read())
                except SyntaxError: continue
                for n in ast.walk(tree):
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)): FUNKS.setdefault(n.name, []).append(n)


def _name(f):
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""


def _returns(fn):
    out = []
    def walk(x):
        for c in ast.iter_child_nodes(x):
            if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)): continue
            if isinstance(c, ast.Return) and c.value is not None: out.append(c.value)
            walk(c)
    walk(fn)
    return out


def _assigns(fn, name):
    out = []
    for n in ast.walk(fn):
        if isinstance(n, ast.Assign) and any(isinstance(tg, ast.Name) and tg.id == name for tg in n.targets): out.append(n.value)
        elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == name and isinstance(n.op, ast.Add):
            out.append(("aug", n.value))
    return out


def varianten(n, scopes, tiefe=0):
    """Mögliche Texte eines Ausdrucks: Liste von Varianten, Variante = Teile ("lit" Text | "tr" übersetzt | "unk")."""
    if tiefe > 6: return [[("unk", "?")]]
    if isinstance(n, ast.Constant):
        return [[("lit", n.value)]] if isinstance(n.value, str) else [[("unk", "")]]
    if isinstance(n, ast.JoinedStr):
        acc = [[]]
        for v in n.values:
            if isinstance(v, ast.Constant): sub = [[("lit", str(v.value))]]
            elif isinstance(v, ast.FormattedValue) and v.format_spec is None:
                sub = varianten(v.value, scopes, tiefe + 1)
                if isinstance(v.value, ast.Name):                    # Variable mit leerer Zuweisung (Schutzfall) zählt nicht
                    sub = [x for x in sub if render(x, False) != ""] or sub
            else: sub = [[("unk", "")]]
            acc = [a + b for a, b in itertools.product(acc, sub)][:MAXV]
        return acc
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        return [a + b for a, b in itertools.product(varianten(n.left, scopes, tiefe + 1),
                                                     varianten(n.right, scopes, tiefe + 1))][:MAXV]
    if isinstance(n, ast.IfExp):
        return (varianten(n.body, scopes, tiefe + 1) + varianten(n.orelse, scopes, tiefe + 1))[:MAXV]
    if isinstance(n, ast.BoolOp) and isinstance(n.op, ast.Or):
        return [v for x in n.values for v in varianten(x, scopes, tiefe + 1)][:MAXV]
    if isinstance(n, ast.Call):
        nm = _name(n.func)
        if nm in TR_CALLS and n.args:
            return [[("tr", tuple(v))] for v in varianten(n.args[0], scopes, tiefe + 1)][:MAXV]
        if nm in ("replace", "strip", "rstrip", "lstrip") and isinstance(n.func, ast.Attribute):
            return varianten(n.func.value, scopes, tiefe + 1)
        if nm not in SKIP_FN and nm in FUNKS and len(FUNKS[nm]) <= 3 and tiefe < 5:
            out = [v for fn in FUNKS[nm] for r in _returns(fn) for v in varianten(r, [fn], tiefe + 1)]
            out = [v for v in out if render(v, False) != ""]        # leere Rückgabe (Schutzfall) zählt nicht
            if out: return out[:MAXV]
        return [[("unk", "")]]
    if isinstance(n, ast.Name):
        for sc in scopes:
            a = _assigns(sc, n.id)
            if a:
                out = []
                for x in (x for x in a if not isinstance(x, tuple)):
                    out += varianten(x, [sc] + [s for s in scopes if s is not sc], tiefe + 1)
                for x in (x[1] for x in a if isinstance(x, tuple)):          # s += "…": mit und ohne Zusatz
                    out += [p + q for p, q in itertools.product(out[:12], varianten(x, scopes, tiefe + 1))]
                return out[:MAXV] or [[("unk", "")]]
    return [[("unk", "")]]


def render(v, tr=True):
    """tr=True wie zur Laufzeit (innere Übersetzungen zuerst), tr=False der deutsche Quelltext."""
    s = ""
    for art, w in v:
        if art == "lit": s += w
        elif art == "tr": s += i18n.t(render(w, True)) if tr else render(w, False)
        else: s += SAMPLE
    return s


def pruefen(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    parents = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
    def scopes_of(n):
        out = []
        while n in parents:
            n = parents[n]
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)): out.append(n)
        return out
    funde = []
    for n in ast.walk(tree):                         # Fehlermeldungen: raise X(„Satz“ + Zusatz …) – angezeigt übersetzt
        if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call) and n.exc.args:
            for v in varianten(n.exc.args[0], scopes_of(n)):
                if not any(a in ("lit", "tr") for a, _w in v): continue
                fertig = i18n.t(render(v))
                if DE.search(fertig) and DE.search(render(v, False)):
                    funde.append(f"{os.path.relpath(path, ROOT)}:{n.lineno} raise: {fertig[:160]!r}"); break
    if os.path.relpath(path, ROOT).replace(os.sep, "/") not in ANZEIGE: return funde    # sonst nur Fehlermeldungen
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call): continue
        nm, ziele = _name(n.func), []
        if nm in SINKS_TR and n.args:
            ziele.append((n.args[0], True))
            if nm.startswith(("show", "ask")) and len(n.args) > 1: ziele.append((n.args[1], True))
        if nm == "set" and n.args and isinstance(n.func, ast.Attribute): ziele.append((n.args[0], True))
        if nm in SINKS_RAW and len(n.args) >= 2: ziele.append((n.args[1], False))
        if nm in SINKS_ARG and len(n.args) > SINKS_ARG[nm]: ziele.append((n.args[SINKS_ARG[nm]], True))
        ziele += [(k.value, True) for k in n.keywords if k.arg in SINKS_KW]
        if nm == "append" and n.args and isinstance(n.args[0], ast.Tuple):
            for el in n.args[0].elts:
                if isinstance(el, ast.Dict):
                    ziele += [(v, True) for k, v in zip(el.keys, el.values) if isinstance(k, ast.Constant) and k.value in DICT_KEYS]
        for arg, uebersetzt in ziele:
            for v in varianten(arg, scopes_of(n)):
                if not any(a in ("lit", "tr") for a, _w in v): continue
                roh = render(v)
                fertig = i18n.t(roh) if uebersetzt else roh
                if "语言" in roh: continue                       # „Sprache wechselt beim nächsten Start“ steht absichtlich in allen Sprachen da
                if DE.search(re.sub(r"https?://\S+", "", fertig)) and DE.search(render(v, False)):
                    funde.append(f"{os.path.relpath(path, ROOT)}:{n.lineno} {nm}: {fertig[:160]!r}"); break
    return funde


i18n.set_language("en")
ANZEIGE = set(X.PY_UI) | set(X.PY_MELD)                    # Module, deren Meldungen die Oberfläche zeigt
DATEIEN = list(X.PY_UI) + sorted({os.path.relpath(os.path.join(dp, f), ROOT) for d in X.PY_ERR for dp, _dn, fs in
                                  os.walk(os.path.join(ROOT, d)) for f in fs if f.endswith(".py")} - set(X.PY_UI))
funde = [f for p in DATEIEN if os.path.exists(os.path.join(ROOT, p)) for f in pruefen(os.path.join(ROOT, p))]
ok(not funde, f"zusammengesetzte Meldungen werden vollständig englisch ({len(funde)} Stellen offen) " + "\n  ".join([""] + funde[:20]))

# Gegenprobe: die Prüfung findet so einen Fehler wirklich
probe = ast.parse('def f(x):\n    self.log("Verbinde …" + (" (Schlüsseltausch erlaubt)" if x else ""))\n')
pfad = os.path.join(ROOT, "tests", "_probe_i18n42.py")
open(pfad, "w", encoding="utf-8").write(ast.unparse(probe))
try:
    ANZEIGE.add("tests/_probe_i18n42.py")
    ok(len(pruefen(pfad)) == 1, "Gegenprobe: zusammengesetzte Meldung ohne Übersetzung der Teile wird erkannt")
finally:
    os.remove(pfad)

# ---------------------------------------------------------------- 2) Hilfstexte zur Laufzeit
from tropfen.app.ofdm_settings import ofdm_wav_text
from tropfen.app.radio import load_summary
from tropfen.audio.channeltest import ofdm_rec_text, report_text
from tropfen.audio.link import mode_text
from tropfen.audio.ofdm import ofdm_info_text
from tropfen.audio.presets import hand_text, stufe_text
from tropfen.data.filetypes import human_size, typ_text
from tropfen.textutil import _de, fmt_level

W = dict(pid=0, b=2, ri=0, kbps=1.234, level_db=-3, bytes=120, seconds=4.5, lead_s=1.0, session=True, K=3, packets=5,
         parts=2, part_seconds=[20.0, 18.5])
INFO = dict(pid=2, b=4, ri=1, snr_db=17.25, sco_ppm=-12.4, corrected=3, passes=2)
REP_NONE = {"typ": "bericht", "v": 1, "empf": None, "zeilen": [], "margin": 2.0, "fluct": 0.0}
LOAD = {"messages": [1], "sessions": [{"itype": 8, "payload": b"x" * 3000, "have": 4}], "tests": [], "reports": [1],
        "partial": [], "errors": ["CRC-32 falsch"]}
REC_NONE = {"best": None, "rows": [], "margin": 2.0, "fluct": 0.0}


def alle():
    return [ofdm_wav_text(W), ofdm_wav_text(dict(W, session=False, seconds=75.0, part_seconds=None)), ofdm_info_text(INFO),
            report_text(REP_NONE), report_text(REP_NONE, ihre=True), load_summary(LOAD), ofdm_rec_text(REC_NONE),
            human_size(5), human_size(3 << 20), typ_text("Video: Matroska (MKV), Codec AV1, Ton Opus"), typ_text("Binärdaten"),
            mode_text({"pid": 0, "b": 2, "ri": 0}), stufe_text(0, 2, 0), i18n.t(hand_text(3, 0)), _de(7.25, 2), fmt_level(-4.5),
            hand_text(3, 0)]


i18n.set_language("en")
en = alle()
deutsch_rest = [s for s in en[:-1] if DE.search(s)]           # (letzter: Wert der Auswahlliste, bleibt deutsch)
ok(not deutsch_rest, "Hilfstexte englisch: " + " | ".join(en[:3]) + (" – noch deutsch: " + repr(deutsch_rest) if deutsch_rest else ""))
ok("1.2 kbit/s net" in en[0] and "(incl. 1.0 s lead-in)" in en[0] and "as a session: 3 packets + 2 extra packets" in en[0]
   and "spread over 2 WAV files (each ≤ 20.0 s)" in en[0], "OFDM-WAV-Beschreibung: Dezimalpunkt, Mehrzahl, Teile " + en[0][:90])
ok(en[2].endswith("3 bit errors corrected, 2 passes") and "wide 5 kHz" in en[2], "Empfangsbericht mit Zusatz „Durchgänge“: " + en[2])
ok(en[5] == "Found: 1 message, File (2.9 KiB, from 4 packets), Report from the other side. Warning: 1 frames not readable (CRC-32 falsch)"
   or en[5].startswith("Found: 1 message, File (2.9 KiB, from 4 packets)"), "Zusammenfassung geladener Aufnahmen: " + en[5])
ok(en[7] == "5 bytes" and en[8] == "3.0 MiB", f"Größen: {en[7]}, {en[8]}")
ok(en[9] == "Video: Matroska (MKV), codec AV1, audio Opus" and en[10] == "Binary data", f"Dateitypen: {en[9]} / {en[10]}")
ok(en[11] == "QPSK 1/2 · P0 · 2.0 kbit/s" and en[12] == en[11] and re.fullmatch(r"Level 3: BPSK · wide · \d+\.\d kbit/s", en[13])
   and en[14] == "7.25" and en[15] == "−4.5 dB", f"Zahlen mit Punkt: {en[11]}, {en[13]}, {en[14]}, {en[15]}")
ok(en[16].startswith("Stufe 3: ") and "." in en[16], "Wert der Auswahlliste bleibt deutsch (Programm liest die Stufe), nur mit Punkt: " + en[16])
ok(i18n.zitat("x.pdf") == "“x.pdf”" and i18n.zahl(3.14159, 2) == "3.14", "Anführungszeichen und Zahlen auf Englisch")
txt = i18n.Text("Verbindung trennen", i18n.t("Verbindung trennen"))
ok(txt == "Verbindung trennen" and "trennen" in str(txt).lower() and i18n.anzeige(txt) == "Disconnect"
   and i18n.anzeige("Verbindung trennen") == "Disconnect",
   "Text: Programm sieht Deutsch („trennen“ für die Ablaufsteuerung), angezeigt wird Englisch")
ok(i18n.t("aus") == "off" and i18n.t("Fenster „Live-Funk“") == "Window “Live radio”", "Zustand „aus“ und Fenstername übersetzt")

i18n.set_language("de")
de = alle()
ok(de[0].startswith("OFDM P0 · Funk 3 kHz (406–2875 Hz), QPSK 1/2, 1,2 kbit/s netto, Pegel −3 dB: 120 Byte in 4,5 s (inkl. 1,0 s Vorlauf)")
   and "als Sitzung: 3 Pakete + 2 Zusatzpakete" in de[0], "Deutsch unverändert (Komma, Wortlaut): " + de[0][:80])
ok(de[2] == "OFDM P2 · Breit 5 kHz (406–4750 Hz), 16-QAM 2/3 (9,5 kbit/s), SNR 17,2 dB, Takt -12 ppm, 3 Bitfehler korrigiert, 2 Durchgänge",
   "Deutscher Empfangsbericht wie bisher")
ok(de[7] == "5 Byte" and de[8] == "3,0 MiB" and de[14] == "7,25" and de[15] == "−4,5 dB" and de[11] == "QPSK 1/2 · P0 · 2,0 kbit/s"
   and re.fullmatch(r"Stufe 3: BPSK · breit · \d+,\d kbit/s", de[16]) is not None, "Deutsche Zahlen mit Komma: " + de[16])
ok(i18n.zitat("x.pdf") == "„x.pdf“" and i18n.anzeige(txt) == "Disconnect" and i18n.anzeige("Verbindung trennen") == "Verbindung trennen",
   "Deutsch: Anführungszeichen „…“, Text ohne Sprachdatei unverändert")

# Laufwerke: Bericht vom Abmelden/Aufräumen – PowerShell liefert nur Zahlen und Windows' eigene Meldungen, die Sätze
# baut Python (das Laufwerke-Fenster übersetzt jede Zeile)
from tropfen.laufwerk import windows as WIN
alt_ps = WIN.ps
for ausgabe, erwartet in (('{"weg":true,"offline":true,"vorher":1,"fehler":"","trotzdem":""}\r\n', ["Windows: logged out (sessions before: 1)"]),
                          ('{"weg":true,"offline":true,"vorher":1,"fehler":"A Falscher Parameter.","trotzdem":"B Ungültig"}\r\n',
                           ["Windows: logged out (sessions before: 1)", "Detours (did not work): A Falscher Parameter.",
                            "Windows reported an error, but the session was gone: B Ungültig"]),
                          ('{"weg":false,"offline":true,"vorher":1,"fehler":"A Gerät verwendet","trotzdem":""}\r\n',
                           ["Windows: A program still holds the Tropfen disk open, it cannot be signed off yet", "Detours (did not work): A Gerät verwendet"])):
    WIN.ps = lambda *a, _o=ausgabe, **k: _o
    i18n.set_language("en")
    zeilen = i18n.t("Windows: " + WIN.trennen(1, "iqn.x", "s")["bericht"]).splitlines()
    ok(zeilen == erwartet, f"Laufwerk abgemeldet – Bericht auf Englisch: {zeilen}")
WIN.ps = lambda *a, **k: "2\t2\t\t\r\n"
roh = WIN.aufraeumen()
ok(roh == "alte Tropfen-Sitzungen: 2, abgemeldet: 2" and i18n.t("Aufräumen: " + roh) == "Cleanup: old Tropfen sessions: 2, logged out: 2",
   "Aufräumen-Bericht: deutsch fürs Programm, englisch angezeigt: " + i18n.t("Aufräumen: " + roh))
WIN.ps = lambda *a, **k: "0\t0\t\t\r\n"
ok(WIN.aufraeumen().startswith("alte Tropfen-Sitzungen: 0,"), "nichts aufgeräumt: Laufwerke-Fenster erkennt das weiterhin (kein Protokolleintrag)")
WIN.ps = alt_ps
i18n.set_language("de")

# jeder Schlüssel mit Platzhaltern wird wirklich übersetzt (keiner fällt still weg, auch „{0} … {0}“)
import json
i18n.set_language("en")
texte = json.load(open(os.path.join(ROOT, "tropfen/i18n/en.json"), encoding="utf-8"))["texte"]
weg = [k for k, v in texte.items() if re.search(r"\{\d+\}", k) and v and
       i18n.t(re.sub(r"\{(\d+)\}", r"⟦\1⟧", k)) != re.sub(r"\{(\d+)\}", r"⟦\1⟧", v)]
n_muster = sum(1 for k in texte if re.search(r"\{\d+\}", k))
ok(not weg, f"alle {n_muster} Muster-Schlüssel werden übersetzt" + (f": {weg[:5]}" if weg else ""))
ok(re.match(i18n.muster("{0}: geht, auf {0}: auch"), "D: geht, auf D: auch") and
   not re.match(i18n.muster("{0}: geht, auf {0}: auch"), "D: geht, auf E: auch"), "ein Platzhalter zweimal: Rückverweis")
i18n.set_language("de")

# Sprachdatei mit eigenem Dezimalzeichen (Community, z. B. Niederländisch)
i18n.LANG, i18n.DEZ = "nl", i18n._dezimal({"dezimal": ","})
ok(i18n.zahl(2.5) == "2,5", "Sprachdatei kann das Dezimalzeichen festlegen („dezimal“: „,“)")
i18n.set_language("de")

# ---------------------------------------------------------------- 3) Tk
try:
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk(); root.withdraw()
except Exception as e:
    root = None
    print("(Tk-Teil übersprungen: " + str(e) + ")")
if root is not None:
    i18n.set_language("en")
    i18n.install_tk(tk, ttk)
    var = tk.StringVar(master=root, value="1/2 (Standard)")
    cb = ttk.Combobox(root, textvariable=var, state="readonly", values=["1/3 (am robustesten)", "1/2 (Standard)", "2/3"])
    root.update_idletasks()
    ok(cb.get() == "1/2 (Standard)" and cb._tropfen_spiegel.get() == "1/2 (default)" and "1/3 (most robust)" in cb.cget("values"),
       f"Auswahlliste zeigt Englisch ({cb._tropfen_spiegel.get()}), das Programm liest weiter Deutsch ({cb.get()})")
    cb.current(0)
    ok(var.get() == "1/3 (am robustesten)" and cb._tropfen_spiegel.get() == "1/3 (most robust)", "Auswahl per current() → deutscher Wert")
    var.set("2/3")
    ok(cb._tropfen_spiegel.get() == "2/3", "Variable gesetzt → Anzeige folgt")
    cb._tropfen_spiegel.set("1/2 (default)"); cb.event_generate("<<ComboboxSelected>>"); root.update()
    ok(var.get() == "1/2 (Standard)", "Auswahl in der Liste (Anzeige Englisch) → Variable bekommt den deutschen Wert")
    cb.configure(values=["aus", "an"])
    ok(tuple(cb.cget("values"))[0] == "off", "neue Werte per configure(values=…) ebenfalls übersetzt")
    tv = ttk.Treeview(root, columns=("a",), show="headings")
    tv.heading("a", text="Pegel")
    ok(tv.heading("a", "text") == "Level", "Tabellenkopf übersetzt: " + str(tv.heading("a", "text")))
    cv = tk.Canvas(root)
    i = cv.create_text(10, 10, text="SNR je Träger (Median über die Zeit), je Profil beim besten Pegel")
    ok(not DE.search(cv.itemcget(i, "text")), "Diagramm-Beschriftung übersetzt: " + cv.itemcget(i, "text"))
    lv = tk.StringVar(master=root); ttk.Label(root, textvariable=lv)
    lv.set("Bereit."); r1 = lv.get()
    i18n.roh(lv, "Bereit."); r2 = lv.get()
    ok(r1 == "Ready." and r2 == "Bereit.", "Anzeige-Variable übersetzt, roh() lässt fremden Inhalt (Nachricht) unverändert")
    root.destroy()
    i18n.set_language("de")

print("ALLE OK" if not fails else f"{fails} FEHLER")
sys.exit(1 if fails else 0)
