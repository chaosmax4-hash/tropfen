"""Sprachen (Punkt 38): Deutsch (Quelltext), Englisch, Chinesisch (vereinfacht) und Japanisch (3.9.7); weitere über
Sprachdateien der Community. Fehlt einer Sprache ein Text, steht dort der englische – nicht der deutsche.

Format (gleich in App, Discord-Plugin, Web-App und Browser-Erweiterung):
  {"format": "tropfen-sprache", "v": 1, "sprache": "en", "name": "English", "texte": {"Deutscher Text": "Übersetzung", …}}
Platzhalter {0}, {1} … stehen für eingesetzte Werte. Eigene Dateien: <Einstellungsordner>/sprachen/<code>.json
(Windows %APPDATA%\\Tropfen\\sprachen). Vorlage: python tools/i18n_extract.py vorlage.

Übersetzt wird beim Anzeigen: t(text) sucht 1) den ganzen Text, 2) ein Muster mit Platzhaltern, 3) lauter bekannte Teile
(„Titel: Meldung“, zwei Sätze), 4) einen bekannten Anfang („Senden: …“). install_tk() hängt das an Tk/ttk-Widgets, Menüs, Fenstertitel, Meldungsfenster, Auswahllisten,
Tabellenköpfe und Diagramm-Beschriftungen – der Programmcode bleibt deutsch.

(Runde 42) Meldungen aus Teilen („A“ + optionaler Zusatz) findet die Sprachdatei nicht als Ganzes – solche Stellen
übersetzen jeden Teil einzeln (t(…) je Teil; tests/test_i18n42.py prüft alle Anzeige-Stellen). Dazu: zahl() schreibt Zahlen
mit dem Dezimalzeichen der Sprache, zitat() setzt Namen in ihre Anführungszeichen, Text trägt zu einem deutschen Text
(für die Programm-Logik) die Anzeige-Fassung, roh() schreibt fremden Inhalt unübersetzt in eine Anzeige-Variable."""
import json, locale, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANG = "de"
DEZ = ","                                              # Dezimalzeichen der gewählten Sprache (Sprachdatei: "dezimal")
_TAB: dict = {}
_PAT: list = []
_PREF: list = []
_WORT: list = []
_GLEICH: list = []
_CACHE: dict = {}


def user_dir() -> str:
    try:
        from tropfen.data.config import config_dir
        return os.path.join(config_dir(), "sprachen")
    except Exception:
        return os.path.join(os.path.expanduser("~"), ".config", "tropfen", "sprachen")


def _read(path):
    try:
        with open(path, encoding="utf-8") as f: d = json.load(f)
        if d.get("format") != "tropfen-sprache" or not isinstance(d.get("texte"), dict): return None
        return d
    except Exception:
        return None


def _ext_langs() -> dict:
    """(118) Sprachen aus Erweiterungen"""
    try:
        from tropfen.data import erweiterungen
        return {str(e["sprache"].get("sprache") or e["id"])[:12].lower(): e["sprache"] for e in erweiterungen.load_all()[0] if e.get("sprache")}
    except Exception:
        return {}


def available() -> dict:
    """{code: Name} – eingebaute und eigene Sprachdateien, plus Deutsch."""
    out = {"de": "Deutsch"}
    for c, d in _ext_langs().items(): out[c] = str(d.get("name") or c)[:40]
    for folder in (HERE, user_dir()):
        try: names = sorted(os.listdir(folder))
        except OSError: continue
        for n in names:
            if n.endswith(".json"):
                d = _read(os.path.join(folder, n))
                if d: out[str(d.get("sprache") or n[:-5])[:12]] = str(d.get("name") or n[:-5])[:40]
    return out


def system_lang() -> str:
    """Sprache des Systems (Windows-Oberfläche, LANG/LC_ALL, macOS, Android)."""
    try:
        if sys.platform.startswith("win"):
            import ctypes
            return locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "de")[:2].lower()
    except Exception:
        pass
    for v in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        x = os.environ.get(v)
        if x and x not in ("C", "POSIX"): return x[:2].lower()
    try:
        if sys.platform == "darwin":
            import subprocess
            r = subprocess.run(["defaults", "read", "-g", "AppleLocale"], capture_output=True, text=True, timeout=2)
            if r.stdout.strip(): return r.stdout.strip()[:2].lower()
    except Exception:
        pass
    try:
        return (locale.getlocale()[0] or "de")[:2].lower()
    except Exception:
        return "de"


def muster(k: str) -> str:
    """Schlüssel mit Platzhaltern → regulärer Ausdruck. Kommt ein Platzhalter mehrmals vor („{0}: … auf {0}:“), muss
       an der zweiten Stelle derselbe Text stehen (Rückverweis) – zwei gleichnamige Gruppen gäbe es nicht."""
    da = set()

    def ein(m):
        n = m.group(1)
        if n in da: return "(?P=p%s)" % n
        da.add(n); return "(?P<p%s>.+?)" % n
    return "^" + re.sub(r"\\\{(\d+)\\\}", ein, re.escape(k)) + "$"


class Vorlage:
    """(3.9.7, Grok C-24) Schlüssel mit Platzhaltern als feste Teile: „Partition {0} auf {1} frei“ = „Partition “, „ auf “,
       „ frei“. passt(s) findet dieselbe Zerlegung wie der reguläre Ausdruck muster(k) (jeder Platzhalter mindestens ein
       Zeichen und so kurz wie möglich) – aber nur mit Textsuche: Aufwand wächst mit der Länge, nie quadratisch. Vorher
       kosteten 630 Ausdrücke bei 20 000 Zeichen über 2 Sekunden. Warum das gleich ist: nimmt man jeden festen Teil an
       der ERSTEN möglichen Stelle und der Rest passt dann nicht, passt er bei einer späteren Stelle erst recht nicht."""
    __slots__ = ("teile", "nummern", "wert", "rx")

    def __init__(self, k: str, wert: str):
        st = re.split(r"\{(\d+)\}", k)
        self.teile, self.nummern, self.wert = st[0::2], st[1::2], wert
        # derselbe Platzhalter zweimal: beide Stellen müssen gleich sein – das entscheidet der Ausdruck (selten)
        self.rx = re.compile(muster(k), re.S) if len(set(self.nummern)) != len(self.nummern) else None

    def passt(self, s: str):
        """{Nummer: Wert} oder None"""
        t = self.teile
        if not s.startswith(t[0]) or not s.endswith(t[-1]): return None
        pos, ende, werte = len(t[0]), len(s) - len(t[-1]), []
        for teil in t[1:-1]:
            i = s.find(teil, pos + 1, ende)
            if i < 0: return None
            werte.append(s[pos:i]); pos = i + len(teil)
        if pos >= ende: return None
        werte.append(s[pos:ende])
        if self.rx is None: return dict(zip(self.nummern, werte))
        m = self.rx.fullmatch(s)
        return {k[1:]: v for k, v in m.groupdict().items()} if m else None


def _compile(texte: dict):
    """(Tabelle fester Texte, Vorlagen, Anfänge „Fehler: “, bloße Wörter als Anfang „Stufe “, gleichlautende Vorlagen)"""
    tab, pat, pref, wort, gleich = {}, [], [], [], []
    for k, v in texte.items():
        if not isinstance(k, str) or not isinstance(v, str) or not v: continue
        if re.search(r"\{\d+\}", k):
            fest = len(re.sub(r"\{\d+\}", "", k))
            if not fest: continue                            # nur Platzhalter: der Wert wäre wieder der ganze Text (endlos)
            # in beiden Sprachen gleich („Tropfen S{0} · {1}“): übersetzt nur noch die Werte darin („Standard (öffentlich)“)
            # und kommt deshalb erst ganz zum Schluss dran – vorher würde „Tropfen {0}“ genauere Treffer verdecken
            (gleich if k == v else pat).append((Vorlage(k, v), fest))
        else:
            tab[k] = v
            if len(k) >= 4 and k.endswith((": ", " – ", ":")): pref.append((k, v))
            elif len(k) >= 4 and k.endswith(" "): wort.append((k, v))
    for liste in (pref, wort): liste.sort(key=lambda kv: -len(kv[0]))
    # genauere Muster zuerst (mehr fester Text): „Partition {0} auf Datenträger {1} ist wieder …“ vor
    # „Partition {0} auf Datenträger {1}“ – sonst schluckt das kurze Muster den Rest als Platzhalter
    for liste in (pat, gleich): liste.sort(key=lambda x: -x[1])   # stabil: bei gleicher Länge bleibt die Reihenfolge der Datei
    return tab, [v for v, _n in pat], pref, wort, [v for v, _n in gleich]


def _laden(code: str):
    """Sprachdatei: eigene vor denen aus Erweiterungen vor den eingebauten – oder None"""
    return _read(os.path.join(user_dir(), code + ".json")) or _ext_langs().get(code) or _read(os.path.join(HERE, code + ".json"))


def set_language(code: str = "auto") -> str:
    """Sprache wählen ('auto' = wie das System; gibt es dessen Sprache hier nicht, z. B. Französisch: Englisch).
       Unbekannter Code -> Deutsch. Rückgabe: tatsächlicher Code."""
    global LANG, DEZ, _TAB, _PAT, _PREF, _WORT, _GLEICH
    code = (code or "auto").lower()
    auto = code == "auto"
    if auto: code = system_lang()
    _CACHE.clear(); _TAB, _PAT, _PREF, _WORT, _GLEICH = {}, [], [], [], []
    if code == "de":
        LANG, DEZ = "de", ","; return LANG
    d = _laden(code)
    if not d and auto and re.fullmatch(r"[a-z]{2}", code):      # („C.UTF-8“ = gar keine Sprache eingestellt: bleibt Deutsch)
        code = "en"; d = _laden(code)
    if not d:
        LANG, DEZ = "de", ","; return LANG
    LANG = code
    DEZ = _dezimal(d)
    _TAB, _PAT, _PREF, _WORT, _GLEICH = _compile(ergaenzt(d["texte"], code))
    return LANG


def in_sprache(text: str, code: str) -> str:
    """Ein fester Text in einer anderen Sprache als der laufenden (Frage beim Sprachwechsel: in der neuen Sprache)."""
    code = (code or "auto").lower()
    if code == "auto": code = system_lang()
    if code == "de": return text
    d = _laden(code) or _read(os.path.join(HERE, "en.json"))
    return ergaenzt(d["texte"], code).get(text) or text if d else text


def ergaenzt(texte: dict, code: str) -> dict:
    """(3.9.7) Texte einer Sprache; was ihr fehlt (neuere Meldung, eigene Sprachdatei mit nur einem Teil), kommt aus der
       englischen Datei. Wer Chinesisch oder Japanisch wählt, liest eher Englisch als Deutsch."""
    if code == "en": return texte
    en = _read(os.path.join(HERE, "en.json")) or {"texte": {}}
    return {**en["texte"], **{k: v for k, v in texte.items() if isinstance(v, str) and v}}


def _dezimal(d: dict) -> str:
    """Dezimalzeichen aus der Sprachdatei ("dezimal": "," oder "."); ohne Angabe ein Punkt (wie im Englischen)."""
    v = d.get("dezimal")
    return v if v in (",", ".") else "."


def zahl(x, nd: int = 1) -> str:
    """Zahl mit nd Nachkommastellen und dem Dezimalzeichen der Sprache: Deutsch 7,1 – Englisch 7.1."""
    s = f"{x:.{nd}f}"
    return s.replace(".", ",") if DEZ == "," else s


def N_(s):
    """Text für die Sprachdatei vormerken, ohne ihn jetzt zu übersetzen (übersetzt wird erst beim Anzeigen) – für
       Hinweise, die an Fehlermeldungen angehängt werden; tools/i18n_extract.py sammelt alle N_(…)-Texte."""
    return s


def _sub(g):
    """Wert eines Platzhalters: Meldungen (mit Leerzeichen) mitübersetzen, Namen/Dateien nicht – nur ihre Anführungszeichen"""
    if " " in g: return t(g)
    return zitat(g[1:-1]) if len(g) > 2 and g[0] == "„" and g[-1] == "“" and "„" not in g[1:] else g


MERKEN_MAX = 1000                                      # längere Texte (keine Oberflächentexte) nicht merken: 20 000 Einträge
                                                       # mit je 20 kB wären sonst 400 MB; der längste Schlüssel hat 671 Zeichen


def _mit_vorlage(liste, s, core, vor, nach, streng=False):
    """Übersetzung mit der ersten passenden Vorlage (genaueste zuerst; je Vorlage erst mit, dann ohne Leerraum außen) – oder None.
       streng: nur, wenn kein Platzhalter einen ganzen weiteren Satz verschluckt („Geladen: {0}.“ und dahinter noch eine Warnung)."""
    for vorlage in liste:
        g = vorlage.passt(s); a, b = "", ""
        if g is None and core != s: g = vorlage.passt(core); a, b = vor, nach
        if g is not None and not (streng and any(_SATZ.search(w) for w in g.values())):
            return a + re.sub(r"\{(\d+)\}", lambda x: _sub(g.get(x.group(1)) or ""), vorlage.wert) + b
    return None


# ---------- Meldungen aus mehreren Teilen ----------
# (3.9.7) „Verschlüsseln: OFDM: Abtastrate …“, „Passt zum Schlüsselbund „Carla“ – er ist jetzt ausgewählt. Datei entschlüsselt …“:
# Titel und Meldung oder zwei Sätze, die das Programm aneinanderhängt. Als Ganzes stehen sie in keiner Sprachdatei – vorher blieb
# dann alles oder die Hälfte deutsch. Jetzt wird an „. “, „: “ und „ – “ geteilt und immer das längste bekannte Stück genommen.
_TRENN = re.compile(r"([.!?…:])([ \n]+)|( [–—·] )")
_SATZ = re.compile(r"[.!?…] +[A-ZÄÖÜ„]")
_BREIT = "：。！？"                                      # nach diesen Zeichen (Chinesisch, Japanisch) steht kein Leerzeichen


def _stuecke(s):
    """[(Teil, Trenner dahinter), …] – „.“, „:“ gehören zum Teil, „ – “ ist der Trenner"""
    out, a = [], 0
    for m in _TRENN.finditer(s):
        if m.end() >= len(s): break
        e = m.end(1) if m.group(1) else m.start()
        out.append((s[a:e], s[e:m.end()])); a = m.end()
    return out + [(s[a:], "")]


def _kern(s):
    """Übersetzung eines Stücks, wenn es wirklich in der Sprachdatei steht – sonst None"""
    r = _TAB.get(s)
    if r is None and s + " " in _TAB: r = _TAB[s + " "].rstrip(" ")
    if r is None: r = _mit_vorlage(_PAT, s, s, "", "", True)
    if r is None and len(s) > 1 and s.endswith(":"):
        r = _kern(s[:-1])
        if r is not None: r += ":"
    return r


def _aus_teilen(s, alle):
    """Meldung stückweise übersetzen. alle: jedes Stück muss bekannt sein (oder ein einzelnes Wort, eine Zahl, ein Name);
       sonst bleibt Unbekanntes stehen. Das erste Stück muss immer bekannt sein (fremder Inhalt bleibt unangetastet)."""
    if len(s) > 2000: return None
    st = _stuecke(s)
    if not 2 <= len(st) <= 16: return None
    aus, i = "", 0
    while i < len(st):
        r = None
        for j in range(len(st), i, -1):
            if i == 0 and j == len(st): continue            # als Ganzes schon versucht
            teil = "".join(x + y for x, y in st[i:j - 1]) + st[j - 1][0]
            r = _kern(teil)
            if i == 0 and r == teil and " " not in teil: r = None      # „Anna:“ heißt überall so – vielleicht nur ein Name
            if r is not None: break
        if r is None:
            r, j = st[i][0], i + 1
            if i == 0 or alle and " " in r and re.search(r"[A-Za-zÄÖÜäöüß]{2}", r): return None
        trenner = st[j - 1][1]
        aus += r + ("" if trenner == " " and r[-1:] in _BREIT else trenner)
        i = j
    return aus


def t(s):
    """Text übersetzen (Deutsch bleibt unverändert)."""
    if LANG == "de" or not isinstance(s, str) or not s: return s
    r = _CACHE.get(s)
    if r is not None: return r
    r = _TAB.get(s)
    if r is None:
        core = s.strip(); i = s.index(core)                  # Leerraum außen (z. B. Zeilenende) bleibt, wie er ist
        vor, nach = s[:i], s[i + len(core):]
        if core != s and core in _TAB: r = vor + _TAB[core] + nach
    if r is None: r = _mit_vorlage(_PAT, s, core, vor, nach, True)
    if r is None: r = _aus_teilen(s, True)                 # mehrere bekannte Sätze hintereinander, „Titel: Meldung“
    if r is None: r = _mit_vorlage(_PAT, s, core, vor, nach)
    if r is None:
        for k, v in _PREF:                                 # bekannter Anfang („Achtung: “, „Fehler: “) – der Rest wie ein Wert
            if s.startswith(k): r = v + _sub(s[len(k):]); break
    if r is None and "\n" in s:
        parts = s.split("\n")
        if len(parts) <= 40:
            tr = [t(p) for p in parts]
            if tr != parts: r = "\n".join(tr)
    if r is None: r = _aus_teilen(s, False)                # wenigstens das, was bekannt ist
    if r is None:
        for k, v in _WORT:                                 # bloßes Wort als Anfang („Stufe “ + Zahl) – erst nach den Zeilen, sonst
            if s.startswith(k): r = v + _sub(s[len(k):]); break         # würde aus einer mehrzeiligen Meldung ein Gemisch
    if r is None: r = _mit_vorlage(_GLEICH, s, core, vor, nach)
    if r is None: r = s
    if len(_CACHE) < 20000 and len(s) <= MERKEN_MAX: _CACHE[s] = r
    return r


class Text(str):
    """Deutscher Text, wie ihn das Programm vergleicht und protokolliert („Verbindung trennen“), dazu die Anzeige-Fassung
       in der gewählten Sprache (.anzeige) – für zusammengesetzte Beschreibungen, die sich als Ganzes nicht übersetzen
       lassen („Direktverbindung: Ruf + Bestätigung, 12 Segmente mit …“). Verhält sich sonst wie der deutsche str."""
    anzeige = None

    def __new__(cls, de, anzeige=None):
        o = str.__new__(cls, de)
        o.anzeige = anzeige
        return o


def zitat(s) -> str:
    """Name in den Anführungszeichen der gewählten Sprache: Deutsch „…“, Englisch “…” (Sprachdatei-Schlüssel „“)."""
    q = t("„“")
    if not (isinstance(q, str) and len(q) == 2): q = "„“"
    return q[0] + str(s) + q[1]


def anzeige(x):
    """Anzeige-Fassung: bei Text die mitgegebene Übersetzung, sonst t(x)."""
    a = getattr(x, "anzeige", None)
    return a if isinstance(a, str) and a else t(x)


# ---------- Tk anbinden ----------
_KEYS = ("text", "label", "title", "message")


def _tr_kw(kw):
    for k in _KEYS:
        if k in kw and isinstance(kw[k], str): kw[k] = t(kw[k])
    return kw


def _tr_var(var):
    """Anzeige-Variable (textvariable eines Labels): jeder gesetzte Text wird übersetzt."""
    if var is None or isinstance(var, str) or getattr(var, "_tropfen_i18n", False): return
    try:
        orig = var.set
        def set_(v, _o=orig): return _o(t(v) if isinstance(v, str) else v)
        var.set = set_; var._tropfen_i18n = True; var._tropfen_roh = orig
        cur = var.get()
        if isinstance(cur, str) and cur: orig(t(cur))
    except Exception:
        pass


def roh(var, text):
    """Text UNübersetzt in eine Anzeige-Variable schreiben: für Zeilen mit fremdem Inhalt (Nachricht der Gegenstelle,
       Dateiname) – die Übersetzung soll nur den eigenen Rahmen treffen, nie den Inhalt."""
    getattr(var, "_tropfen_roh", var.set)(text)


def _wrap_init(cls, display=False):
    orig = cls.__init__
    if getattr(orig, "_tropfen_i18n", False): return
    def init(self, *a, **kw):
        if len(a) >= 2 and isinstance(a[1], dict): a = (a[0], _tr_kw(dict(a[1]))) + tuple(a[2:])
        if display and "textvariable" in kw: _tr_var(kw["textvariable"])
        orig(self, *a, **_tr_kw(kw))
    init._tropfen_i18n = True
    cls.__init__ = init


def _combo_spiegel(cb, var, werte):
    """Auswahlliste (readonly) übersetzt anzeigen, ohne dass sich für den Programmcode etwas ändert: die eigene
       Variable behält die deutschen Werte (Vergleiche, Einstellungen, Zerlegen von „Stufe 3: …“ bleiben gleich),
       angezeigt wird über eine Spiegel-Variable die Übersetzung. Auswahl in der Liste → deutscher Wert zurück."""
    spiegel = var.__class__(master=cb)
    zu, zurueck = {}, {}

    def werte_setzen(liste):
        zu.clear(); zurueck.clear()
        gezeigt = []
        for w in liste or ():
            s = w if isinstance(w, str) else str(w)
            a = anzeige(w) if isinstance(w, str) else s         # Text(…): eigene Anzeige-Fassung (Namen bleiben, wie sie sind)
            if a in zurueck and zurueck[a] != s:            # zwei Werte gleich übersetzt: lieber das Original zeigen
                a = s
            zu[s], zurueck[a] = a, s
            gezeigt.append(a)
        return gezeigt

    def von_var(*_a):
        v = var.get()
        v = v if isinstance(v, str) else str(v)
        spiegel.set(zu.get(v, t(v)))

    def gewaehlt(_e=None):
        a = spiegel.get()
        var.set(zurueck.get(a, a))

    orig_conf = cb.configure
    orig_conf(textvariable=spiegel, values=werte_setzen(list(werte) if werte is not None else []))
    von_var()
    var.trace_add("write", von_var)
    cb.bind("<<ComboboxSelected>>", gewaehlt, add="+")

    def conf(cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = dict(cnf, **kw)
        elif isinstance(cnf, str) and not kw:
            return orig_conf(cnf)
        if "values" in kw:
            kw["values"] = werte_setzen(list(kw["values"] or ()))
            r = orig_conf(**kw)
            von_var()
            return r
        if "textvariable" in kw:                              # neue Variable: Spiegel bleibt, Quelle wechselt nicht
            kw.pop("textvariable")
        return orig_conf(**kw) if kw else orig_conf()

    orig_current = cb.current

    def current(newindex=None):
        if newindex is None:
            return orig_current()
        r = orig_current(newindex)
        gewaehlt()
        return r

    cb.configure = cb.config = conf
    cb.current = current
    cb.get = lambda: zurueck.get(spiegel.get(), spiegel.get())
    cb.set = lambda v: var.set(v)
    cb._tropfen_spiegel = spiegel


def _wrap_combobox(cls):
    orig = cls.__init__
    if getattr(orig, "_tropfen_i18n", False): return
    def init(self, *a, **kw):
        orig(self, *a, **kw)
        var = kw.get("textvariable")
        if kw.get("state") == "readonly" and var is not None and not isinstance(var, str) and hasattr(var, "trace_add"):
            try:
                _combo_spiegel(self, var, kw.get("values"))
            except Exception:                                 # nie die Oberfläche kaputt machen – dann eben deutsch
                pass
    init._tropfen_i18n = True
    cls.__init__ = init


def _wrap_method(cls, name, pos_text=None):
    orig = getattr(cls, name, None)
    if orig is None or getattr(orig, "_tropfen_i18n", False): return
    def m(self, *a, **kw):
        if pos_text is not None and len(a) > pos_text and isinstance(a[pos_text], str):
            a = a[:pos_text] + (t(a[pos_text]),) + a[pos_text + 1:]
        if a and isinstance(a[0], dict): a = (_tr_kw(dict(a[0])),) + a[1:]
        return orig(self, *a, **_tr_kw(kw))
    m._tropfen_i18n = True
    setattr(cls, name, m)


def install_tk(tk=None, ttk=None, messagebox=None, filedialog=None, simpledialog=None):
    """Übersetzung an Tk hängen (einmal beim Start, vor dem Aufbau der Oberfläche). Bei Deutsch: nichts tun."""
    if LANG == "de": return False
    if tk is None:
        import tkinter as tk
    if ttk is None:
        try: from tkinter import ttk
        except Exception: ttk = None
    for mod in (tk, ttk):
        if mod is None: continue
        for name in ("Label", "Button", "Checkbutton", "Radiobutton", "LabelFrame", "Labelframe", "Message", "Menubutton"):
            c = getattr(mod, name, None)
            if isinstance(c, type):
                _wrap_init(c, display=name in ("Label", "Message", "Button", "Menubutton"))
                _wrap_method(c, "configure"); _wrap_method(c, "config")
    for cname, meths in (("Menu", ("add_command", "add_checkbutton", "add_radiobutton", "add_cascade", "entryconfigure")),
                         ("Wm", ("title", "wm_title")), ("Tk", ("title", "wm_title")), ("Toplevel", ("title", "wm_title"))):
        c = getattr(tk, cname, None)
        if isinstance(c, type):
            for m in meths: _wrap_method(c, m, pos_text=0 if m in ("title", "wm_title") else None)
    nb = getattr(ttk, "Notebook", None) if ttk else None
    if isinstance(nb, type):
        _wrap_method(nb, "add"); _wrap_method(nb, "tab")
    cbx = getattr(ttk, "Combobox", None) if ttk else None
    if isinstance(cbx, type):                                 # Auswahllisten: Einträge übersetzt anzeigen
        _wrap_combobox(cbx)
    tv = getattr(ttk, "Treeview", None) if ttk else None
    if isinstance(tv, type):                                  # Spaltenköpfe von Tabellen
        _wrap_method(tv, "heading")
    cv = getattr(tk, "Canvas", None)
    if isinstance(cv, type):                                  # Beschriftungen in Diagrammen (Kanaltest, Pegel)
        for m in ("create_text", "itemconfigure", "itemconfig"): _wrap_method(cv, m)
    if messagebox is None:
        try: from tkinter import messagebox
        except Exception: messagebox = None
    for mod in (messagebox, filedialog, simpledialog):
        if mod is None: continue
        for fn in ("showinfo", "showwarning", "showerror", "askyesno", "askokcancel", "askyesnocancel", "askquestion", "askretrycancel",
                   "askopenfilename", "askopenfilenames", "asksaveasfilename", "askdirectory", "askstring", "askinteger", "askfloat"):
            f = getattr(mod, fn, None)
            if f is None or getattr(f, "_tropfen_i18n", False): continue
            def w(*a, _f=f, **kw):
                a = tuple(t(x) if isinstance(x, str) and i < 2 else x for i, x in enumerate(a))
                if "filetypes" in kw:
                    try: kw["filetypes"] = [(t(n), p) for n, p in kw["filetypes"]]
                    except Exception: pass
                return _f(*a, **_tr_kw(kw))
            w._tropfen_i18n = True
            setattr(mod, fn, w)
    return True


# Unter Linux zeichnet Tk seine Fragen („Yes“, „No“) und das Fenster zum Wählen einer Datei selbst. Dessen Texte hängen an der Sprache des
# Systems, auf Japanisch gibt es sie gar nicht. Hier: der englische Text in Tk und unser deutscher; der Rest kommt aus den Sprachdateien.
TK_TEXTE = {
    "&OK": "&OK", "&Yes": "&Ja", "&No": "&Nein", "&Cancel": "&Abbrechen", "&Retry": "&Wiederholen", "&Open": "Ö&ffnen", "&Save": "&Speichern",
    "Open": "Öffnen", "Save As": "Speichern unter", "Choose Directory": "Ordner wählen",
    "&Directory:": "&Ordner:", "File &name:": "Datei&name:", "File &names:": "Datei&namen:", "Files of &type:": "Art der &Dateien:", "&Selection:": "Aus&wahl:",
    "Show &Hidden Directories": "&Versteckte Ordner zeigen", "Show &Hidden Files and Directories": "&Versteckte Dateien und Ordner zeigen",
    "File \"%1$s\" does not exist.": "Die Datei „%1$s“ gibt es nicht.", "Directory \"%1$s\" does not exist.": "Den Ordner „%1$s“ gibt es nicht.",
    "Invalid file name \"%1$s\".": "„%1$s“ geht nicht als Dateiname.",
    "Cannot change to the directory \"%1$s\".\nPermission denied.": "Der Ordner „%1$s“ lässt sich nicht öffnen: Dafür fehlt das Recht.",
    "File \"%1$s\" already exists.\nDo you want to overwrite it?": "Die Datei „%1$s“ gibt es schon.\nSoll sie überschrieben werden?",
}


def tk_dialoge(root):
    """Tks eigene Fenster in der gewählten Sprache (nach tk.Tk(), nach set_language). Unter Windows und auf dem Mac nimmt Tk die des Systems."""
    try:
        root.tk.eval("package require msgcat")
        root.tk.call("::msgcat::mclocale", LANG)
        for englisch, deutsch in TK_TEXTE.items():
            ziel = englisch if LANG == "en" else t(deutsch)
            for quelle in {englisch, englisch.replace(" does not", "  does not")}:            # (Tk 8.6 schreibt an einer Stelle zwei Leerzeichen)
                root.tk.call("namespace", "eval", "::tk", ("::msgcat::mcset", LANG, quelle, ziel))
    except Exception:
        pass                                                                                    # dann bleiben sie englisch
