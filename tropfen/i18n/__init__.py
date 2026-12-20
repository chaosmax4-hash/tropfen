"""Sprachen (Punkt 38): Deutsch (Quelltext) + Englisch, weitere über Sprachdateien der Community.

Format (gleich in App, Discord-Plugin, Web-App und Browser-Erweiterung):
  {"format": "tropfen-sprache", "v": 1, "sprache": "en", "name": "English", "texte": {"Deutscher Text": "Übersetzung", …}}
Platzhalter {0}, {1} … stehen für eingesetzte Werte. Eigene Dateien: <Einstellungsordner>/sprachen/<code>.json
(Windows %APPDATA%\\Tropfen\\sprachen). Vorlage: python tools/i18n_extract.py vorlage.

Übersetzt wird beim Anzeigen: t(text) sucht 1) den ganzen Text, 2) ein Muster mit Platzhaltern, 3) einen bekannten
Anfang („Senden: …“). install_tk() hängt das an Tk/ttk-Widgets, Menüs, Fenstertitel und Meldungsfenster – der
Programmcode bleibt deutsch."""
import json, locale, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANG = "de"
_TAB: dict = {}
_PAT: list = []
_PREF: list = []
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


def _compile(texte: dict):
    tab, pat, pref = {}, [], []
    for k, v in texte.items():
        if not isinstance(k, str) or not isinstance(v, str) or not v: continue
        if re.search(r"\{\d+\}", k):
            rx = "^" + re.sub(r"\\\{(\d+)\\\}", lambda m: "(?P<p%s>.+?)" % m.group(1), re.escape(k)) + "$"
            try: pat.append((re.compile(rx, re.S), v, len(re.sub(r"\{\d+\}", "", k))))
            except re.error: pass
        else:
            tab[k] = v
            if len(k) >= 4 and (k.endswith((": ", " ", " – ")) or k.endswith(":")): pref.append((k, v))
    pref.sort(key=lambda kv: -len(kv[0]))
    # genauere Muster zuerst (mehr fester Text): „Partition {0} auf Datenträger {1} ist wieder …“ vor
    # „Partition {0} auf Datenträger {1}“ – sonst schluckt das kurze Muster den Rest als Platzhalter
    pat.sort(key=lambda x: -x[2])                       # stabil: bei gleicher Länge bleibt die Reihenfolge der Datei
    return tab, [(rx, v) for rx, v, _n in pat], pref


def set_language(code: str = "auto") -> str:
    """Sprache wählen ('auto' = wie das System). Unbekannt -> Deutsch. Rückgabe: tatsächlicher Code."""
    global LANG, _TAB, _PAT, _PREF
    code = (code or "auto").lower()
    if code == "auto": code = system_lang()
    _CACHE.clear(); _TAB, _PAT, _PREF = {}, [], []
    if code == "de":
        LANG = "de"; return LANG
    d = _read(os.path.join(user_dir(), code + ".json")) or _ext_langs().get(code) or _read(os.path.join(HERE, code + ".json"))
    if not d:
        LANG = "de"; return LANG
    LANG = code
    _TAB, _PAT, _PREF = _compile(d["texte"])
    return LANG


def _sub(g):
    return t(g) if " " in g else g                     # Meldungen mitübersetzen, Namen/Dateien nicht


def t(s):
    """Text übersetzen (Deutsch bleibt unverändert)."""
    if LANG == "de" or not isinstance(s, str) or not s: return s
    r = _CACHE.get(s)
    if r is not None: return r
    r = _TAB.get(s)
    if r is None:
        core = s.strip()
        if core != s and core in _TAB:
            i = s.index(core); r = s[:i] + _TAB[core] + s[i + len(core):]
    if r is None:
        for rx, v in _PAT:
            m = rx.match(s)
            if m:
                g = m.groupdict()
                r = re.sub(r"\{(\d+)\}", lambda x: _sub(g.get("p" + x.group(1)) or ""), v); break
    if r is None:
        for k, v in _PREF:
            if s.startswith(k): r = v + s[len(k):]; break
    if r is None and "\n" in s:
        parts = s.split("\n")
        if len(parts) <= 40:
            tr = [t(p) for p in parts]
            if tr != parts: r = "\n".join(tr)
    if r is None: r = s
    if len(_CACHE) < 20000: _CACHE[s] = r
    return r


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
        var.set = set_; var._tropfen_i18n = True
        cur = var.get()
        if isinstance(cur, str) and cur: orig(t(cur))
    except Exception:
        pass


def _wrap_init(cls, display=False):
    orig = cls.__init__
    if getattr(orig, "_tropfen_i18n", False): return
    def init(self, *a, **kw):
        if len(a) >= 2 and isinstance(a[1], dict): a = (a[0], _tr_kw(dict(a[1]))) + tuple(a[2:])
        if display and "textvariable" in kw: _tr_var(kw["textvariable"])
        orig(self, *a, **_tr_kw(kw))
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
