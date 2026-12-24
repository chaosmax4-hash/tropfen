"""Aussehen der Oberfläche und Barrierefreiheit: Hell/Dunkel/System, Schriftgröße, hoher Kontrast, Tastenkürzel.

(3.9.7) Ein eigenes Aussehen für alle PCs, mit denselben Farben wie die Web-App: abgerundete Knöpfe und Felder, gut lesbare
Hinweise in jedem Modus, scharf bei jeder Bildschirm-Skalierung. Die Formen zeichnet formen.py, die Maße rechnet mass.py um.
Farben haben Namen („mut“ = gedämpft, „ok“, „warn“, „err“, „blau“): farbe("ok") liefert den Farbwert des laufenden Modus; beim
Umschalten werden alle Texte umgefärbt. Auf Android (tkweb) übernimmt tk.css dieselben Farben – dort sind es CSS-Variablen."""
import base64, os, struct, subprocess, sys
import tkinter as tk
from tkinter import ttk

from tropfen.gui import formen, mass

MODES = ("system", "hell", "dunkel")
PALETTES = {
    "hell": dict(seite="#f3f5fa", flaeche="#ffffff", feld="#f8f9fc", text="#1d2130", mut="#5a6072", rand="#d5d9e5", feldrand="#a9b1c4",
                 knopf="#ffffff", knopf2="#eaeefa", haupt="#3565d8", haupt2="#2c57bf", ok="#177a3e", warn="#8f5400", err="#c0281c",
                 blau="#2f5bc4", sel="#3565d8", schieber="#b3b9c9"),
    "dunkel": dict(seite="#16181d", flaeche="#1f2229", feld="#15171c", text="#e8eaf0", mut="#a7adbc", rand="#353a46", feldrand="#565e70",
                   knopf="#2a2e38", knopf2="#373d4b", haupt="#4668e0", haupt2="#5b7bee", ok="#5fd08f", warn="#f0b45a", err="#ff8a7d",
                   blau="#8fa8ff", sel="#4668e0", schieber="#5a6275"),
    "kontrast": dict(seite="#000000", flaeche="#000000", feld="#000000", text="#ffffff", mut="#e6e6e6", rand="#ffffff", feldrand="#ffffff",
                     knopf="#000000", knopf2="#333333", haupt="#ffff00", haupt2="#ffffff", ok="#7dff9b", warn="#ffd34d", err="#ff9d92",
                     blau="#8fd0ff", sel="#ffff00", schieber="#ffffff"),
}
AUF_HAUPT = {"hell": "#ffffff", "dunkel": "#ffffff", "kontrast": "#000000"}      # Schrift auf der Hauptfarbe
ROLLEN = ("text", "mut", "ok", "warn", "err", "blau")
_CSS = {"text": "", "mut": "var(--muted)", "ok": "var(--ok)", "warn": "var(--warn)", "err": "var(--danger)", "blau": "var(--accent-text)"}
_CSS_FLAECHEN = {"text": "--text", "seite": "--seite", "flaeche": "--flaeche", "feld": "--feld", "rand": "--rand", "feldrand": "--feldrand", "knopf": "--knopf",
                 "knopf2": "--knopf2", "haupt": "--haupt", "haupt2": "--haupt2", "sel": "--auswahl", "schieber": "--schieber"}
_ZU_ROLLE = {p[r]: r for p in PALETTES.values() for r in ROLLEN if r != "text"}  # Farbwert irgendeines Modus → Name

_SCHRIFT = {"text": (10, "normal"), "fett": (10, "bold"), "gross": (12, "bold"), "titel": (15, "bold"), "klein": (9, "normal"),
            "mono": (10, "normal"), "eingabe": (12, "normal")}
_FAMILIE = {"mono": "Consolas", "eingabe": "Segoe UI Emoji"}                      # „eingabe“: zeigt unter Windows auch alle S1-Symbole
_STAND = {"name": "hell", "g": 1.0, "skala": 1.0}                                  # was gerade gilt


# ---------------------------------------------------------------- Farben und Schriften nach Namen
def system_dark() -> bool:
    """Ist das Betriebssystem auf dunkel gestellt? (Windows-Registry, macOS-Einstellung, Linux/GTK-Thema)"""
    try:
        if sys.platform.startswith("win"):
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
        if sys.platform == "darwin":
            r = subprocess.run(["defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, text=True, timeout=2)
            return "dark" in r.stdout.lower()
        t = (os.environ.get("GTK_THEME", "") + " " + os.environ.get("COLORFGBG", "")).lower()
        if "dark" in t: return True
        r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"], capture_output=True, text=True, timeout=2)
        return "dark" in r.stdout.lower()
    except Exception:
        return False


def name_fuer(mode: str, contrast: bool) -> str:
    if contrast: return "kontrast"
    if mode == "system": mode = "dunkel" if system_dark() else "hell"
    return "dunkel" if mode == "dunkel" else "hell"


def palette(mode: str, contrast: bool) -> dict:
    return PALETTES[name_fuer(mode, contrast)]


def farbe(rolle: str) -> str:
    """Schriftfarbe nach Namen: „“ (normal), „mut“, „ok“, „warn“, „err“, „blau“."""
    if rolle in ("", "text"): return ""                             # leer = die Farbe des Stils
    return _CSS[rolle] if mass.web() else PALETTES[_STAND["name"]][rolle]


def p(rolle: str) -> str:
    """Ein Farbwert des laufenden Modus für Zeichenflächen (auch „flaeche“, „rand“ …)."""
    if mass.web(): return _CSS.get(rolle) or f"var({_CSS_FLAECHEN[rolle]})"
    return PALETTES[_STAND["name"]][rolle]


def schrift(art: str):
    """Schrift nach Namen (text, fett, gross, titel, klein, mono, eingabe): ändert sich mit „A+“ von selbst mit."""
    g, w = _SCHRIFT[art]
    if _STAND.get("benannt"): return "Tropfen_" + art
    return (_FAMILIE.get(art, "Segoe UI"), g) + ((w,) if w != "normal" else ())


def breite(text: str, art: str = "fett") -> int:
    """Breite eines Textes in Pixeln (vor dem Einrichten der Schriften und ohne echtes Tk: geschätzt)."""
    if _STAND.get("benannt"):
        import tkinter.font as tkf
        return tkf.nametofont(schrift(art)).measure(text)
    return mass.px(7 * len(text))


def _is_real_tk(root) -> bool:
    if mass.web(): return False                                    # Android/WebView: tk.css
    return hasattr(root, "tk") and hasattr(root.tk, "call") and hasattr(root, "winfo_children")


def _walk(w):
    yield w
    try: kids = w.winfo_children()
    except Exception: kids = []
    for k in kids: yield from _walk(k)


def _schriften(root, skala: float):
    """Benannte Schriften anlegen bzw. auf die gewählte Größe stellen – alle Widgets ändern sich von selbst mit."""
    import tkinter.font as tkf
    da = set(tkf.names(root))
    basis = tkf.nametofont("TkDefaultFont", root=root).actual("family")
    vorhanden = {f.lower() for f in tkf.families(root)}
    for art, (g, w) in _SCHRIFT.items():
        fam = _FAMILIE.get(art, basis)
        if fam.lower() not in vorhanden: fam = tkf.nametofont("TkFixedFont", root=root).actual("family") if art == "mono" else basis
        n, werte = "Tropfen_" + art, dict(family=fam, size=max(6, round(g * skala)), weight=w)
        if n in da: tkf.nametofont(n, root=root).configure(**werte)
        else: root._tropfen_schriften = getattr(root, "_tropfen_schriften", []) + [tkf.Font(root=root, name=n, exists=False, **werte)]
    for n, g in (("TkDefaultFont", 10), ("TkTextFont", 10), ("TkMenuFont", 10), ("TkHeadingFont", 10), ("TkCaptionFont", 10),
                 ("TkSmallCaptionFont", 9), ("TkIconFont", 10), ("TkTooltipFont", 9), ("TkFixedFont", 10)):
        if n in da: tkf.nametofont(n, root=root).configure(size=max(6, round(g * skala)))
    _STAND["benannt"] = True


# ---------------------------------------------------------------- das eigene ttk-Aussehen
def _stil(root, st, thema: str, art: str, g: float):
    """Ein ttk-Thema „tropfen-…“ für einen Farbmodus und eine Größe (g = Bildschirm-Faktor × Schriftgröße) bauen."""
    f, weiss, mi = PALETTES[art], AUF_HAUPT[art], formen.mischen
    def z(n): return max(1, round(n * g))
    st.theme_create(thema, parent="clam")
    st.theme_use(thema)
    bilder = {}

    def bild(name, daten):
        bilder[name] = tk.PhotoImage(master=root, data=base64.b64encode(daten), format="png")
        return bilder[name]
    d, r, m = max(1.0, round(g)), z(6), z(12)                       # Rahmendicke, Eckradius, Kachel
    stark = 2 * d if art == "kontrast" else d

    # Knöpfe: normal, Hauptknopf (blau), still (ohne Rahmen), Reiter
    aus = mi(f["knopf"], f["flaeche"], .6)
    blass = mi(f["haupt"], f["flaeche"], .55)
    for stil, normal, drueber, druck, ohne in (
            ("Knopf", (f["knopf"], f["feldrand"]), (f["knopf2"], f["haupt"]), (mi(f["knopf2"], f["haupt"], .25), f["haupt"]), (aus, f["rand"])),
            ("Haupt", (f["haupt"], f["haupt"]), (f["haupt2"], f["haupt2"]), (mi(f["haupt"], "#000000", .2), f["haupt"]), (blass, blass)),
            ("Still", (f["flaeche"], f["flaeche"]), (f["knopf2"], f["knopf2"]), (mi(f["knopf2"], f["haupt"], .25), f["knopf2"]), (f["flaeche"], f["flaeche"])),
            ("Reiter", (f["seite"], f["seite"]), (f["knopf2"], f["knopf2"]), (mi(f["knopf2"], f["haupt"], .25), f["knopf2"]), (f["seite"], f["seite"]))):
        b = {k: bild(f"{stil}-{k}", formen.neun(r, m, *w, d)) for k, w in (("n", normal), ("a", drueber), ("p", druck), ("d", ohne))}
        b["f"] = bild(stil + "-f", formen.neun(r, m, normal[0], f["text"] if stil == "Haupt" else f["haupt"], 2 * d))
        st.element_create(f"{stil}.flaeche", "image", b["n"], ("disabled", b["d"]), ("pressed", b["p"]), ("active", b["a"]), ("focus", b["f"]),
                          border=r, padding=z(2), sticky="nswe")

    def knopf(stil, element, grund, schriftfarbe, abstand=(12, 6), **mehr):
        st.layout(stil, [(element, {"sticky": "nswe", "children": [("Button.padding", {"sticky": "nswe", "children": [
            ("Button.label", {"sticky": "nswe"})]})]})])
        st.configure(stil, background=grund, foreground=schriftfarbe, padding=tuple(z(x) for x in abstand), anchor="center", relief="flat",
                     borderwidth=0, focuscolor=grund, **mehr)
        st.map(stil, background=[], foreground=[("disabled", mi(f["mut"], f["flaeche"], .35))], relief=[])
    st.configure(".", background=f["flaeche"], foreground=f["text"], fieldbackground=f["feld"], bordercolor=f["rand"], lightcolor=f["rand"],
                 darkcolor=f["rand"], troughcolor=f["feld"], selectbackground=f["sel"], selectforeground=weiss, insertcolor=f["text"],
                 focuscolor=f["haupt"], insertwidth=z(1), font="TkDefaultFont")
    knopf("TButton", "Knopf.flaeche", f["flaeche"], f["text"])
    knopf("Haupt.TButton", "Haupt.flaeche", f["flaeche"], weiss)
    st.map("Haupt.TButton", foreground=[("disabled", mi(weiss, blass, .35))])
    knopf("Still.TButton", "Still.flaeche", f["flaeche"], f["text"], (8, 4))
    knopf("Reiter.TButton", "Reiter.flaeche", f["seite"], f["text"], (13, 6))
    knopf("ReiterAn.TButton", "Haupt.flaeche", f["seite"], weiss, (13, 6))
    knopf("Klein.TButton", "Knopf.flaeche", f["flaeche"], f["text"], (7, 3))

    # Haken und Radioknöpfe
    k, luft = z(17), z(7)
    grau = mi(f["mut"], f["flaeche"], .5)
    for name, form in (("Haken", formen.haken), ("Punkt", formen.punkt)):
        voll = (f["haupt"], f["haupt"], weiss) if name == "Haken" else (f["feld"], f["haupt"], f["haupt"])
        b = [bild(name + i, form(k, luft, *w, dicke=d)) for i, w in (
            ("0", (f["feld"], f["feldrand"])), ("1", voll), ("0a", (f["feld"], f["haupt"])),
            ("0d", (f["flaeche"], f["rand"])), ("1d", (f["flaeche"], grau, grau)))]
        st.element_create(name + ".bild", "image", b[0], ("disabled", "selected", b[4]), ("disabled", b[3]), ("selected", b[1]),
                          ("active", b[2]), ("focus", b[2]), sticky="w")
        stil = "TCheckbutton" if name == "Haken" else "TRadiobutton"
        art_ = "Checkbutton" if name == "Haken" else "Radiobutton"
        st.layout(stil, [(art_ + ".padding", {"sticky": "nswe", "children": [(name + ".bild", {"side": "left", "sticky": ""}), (
            art_ + ".label", {"side": "left", "sticky": "nswe"})]})])
        st.configure(stil, background=f["flaeche"], foreground=f["text"], padding=(0, z(3)), focuscolor=f["flaeche"])
        st.map(stil, background=[], foreground=[("disabled", grau)], indicatorcolor=[])

    # Eingabefelder und Auswahllisten
    b = {n: bild("Feld-" + n, formen.neun(r, m, *w)) for n, w in (
        ("n", (f["feld"], f["feldrand"], stark)), ("f", (f["feld"], f["haupt"], 2 * d)), ("a", (f["feld"], f["haupt"], stark)), ("d", (f["flaeche"], f["rand"], d)))}
    st.element_create("Feld.flaeche", "image", b["n"], ("disabled", b["d"]), ("focus", b["f"]), ("active", b["a"]), border=r, padding=z(2), sticky="nswe")
    pf = z(26)
    st.element_create("Pfeil.unten", "image", bild("Pfeil", formen.pfeil(pf, z(18), f["text"])),
                      ("disabled", bild("Pfeil-d", formen.pfeil(pf, z(18), grau))), sticky="")
    st.layout("TEntry", [("Feld.flaeche", {"sticky": "nswe", "children": [("Entry.padding", {"sticky": "nswe", "children": [
        ("Entry.textarea", {"sticky": "nswe"})]})]})])
    st.layout("TCombobox", [("Feld.flaeche", {"sticky": "nswe", "children": [("Pfeil.unten", {"side": "right", "sticky": "ns"}), (
        "Combobox.padding", {"expand": "1", "sticky": "nswe", "children": [("Combobox.textarea", {"sticky": "nswe"})]})]})])
    st.layout("TMenubutton", [("Knopf.flaeche", {"sticky": "nswe", "children": [("Pfeil.unten", {"side": "right", "sticky": "ns"}), (
        "Menubutton.padding", {"expand": "1", "sticky": "we", "children": [("Menubutton.label", {"side": "left", "sticky": ""})]})]})])
    st.configure("TMenubutton", background=f["flaeche"], foreground=f["text"], padding=(z(12), z(6), 0, z(6)), relief="flat", borderwidth=0)
    st.map("TMenubutton", background=[], foreground=[("disabled", grau)], relief=[])
    for stil in ("TEntry", "TCombobox"):
        st.configure(stil, padding=(z(8), z(5)), foreground=f["text"], fieldbackground=f["feld"], insertcolor=f["text"], selectbackground=f["sel"],
                     selectforeground=weiss, borderwidth=0)
        st.map(stil, foreground=[("disabled", grau)], fieldbackground=[], selectbackground=[("readonly", f["feld"]), ("!focus", mi(f["sel"], f["feld"], .5))]
               if stil == "TCombobox" else [("!focus", mi(f["sel"], f["feld"], .5))],
               selectforeground=[("readonly", f["text"])] if stil == "TCombobox" else [], background=[], bordercolor=[], lightcolor=[])

    # Rahmen mit Überschrift, Trennlinie, Texte
    st.element_create("Karte.flaeche", "image", bild("Karte", formen.neun(z(8), z(48), f["flaeche"], f["rand"], stark)), border=z(8), padding=0, sticky="nswe")
    st.layout("TLabelframe", [("Karte.flaeche", {"sticky": "nswe"})])
    st.configure("TLabelframe", background=f["flaeche"], borderwidth=0, padding=(z(10), z(8)), labeloutside=True, labelmargins=(z(3), 0, 0, z(3)))
    st.configure("TLabelframe.Label", background=f["flaeche"], foreground=f["text"], font="Tropfen_fett")
    st.configure("TSeparator", background=f["rand"])
    st.configure("Seite.TFrame", background=f["seite"])
    st.configure("Seite.TLabel", background=f["seite"], foreground=f["text"])
    st.configure("Seite.TCheckbutton", background=f["seite"])

    # Bildlaufleisten, Fortschritt, Tabellen
    dick, rund = z(13), z(4)
    hell2 = mi(f["schieber"], f["haupt"], .6)
    for lage in ("Vertical", "Horizontal"):
        st.element_create(f"{lage}.schieber", "image", bild(lage + "-s", _schieber(rund, dick, z(3), f["schieber"], f["flaeche"])),
                          ("pressed", bild(lage + "-sp", _schieber(rund, dick, z(3), f["haupt"], f["flaeche"]))),
                          ("active", bild(lage + "-sa", _schieber(rund, dick, z(3), hell2, f["flaeche"]))),
                          border=rund + z(3) + 1, sticky="nswe")
        s = "ns" if lage == "Vertical" else "we"
        st.layout(f"{lage}.TScrollbar", [(f"{lage}.Scrollbar.trough", {"sticky": s, "children": [
            (f"{lage}.schieber", {"expand": "1", "sticky": "nswe"})]})])
        st.configure(f"{lage}.TScrollbar", troughcolor=f["flaeche"], background=f["schieber"], bordercolor=f["flaeche"], lightcolor=f["flaeche"],
                     darkcolor=f["flaeche"], borderwidth=0, arrowsize=dick, gripcount=0)
        st.map(f"{lage}.TScrollbar", background=[])
    st.configure("TProgressbar", troughcolor=f["feld"], background=f["haupt"], bordercolor=f["rand"], lightcolor=f["haupt"], darkcolor=f["haupt"],
                 thickness=z(10))
    st.configure("Treeview", background=f["feld"], fieldbackground=f["feld"], foreground=f["text"], borderwidth=0, bordercolor=f["rand"], rowheight=z(26), indent=z(18))
    for stil in ("Item", "Treeview.Item"): st.configure(stil, foreground=f["mut"], indicatorsize=z(11), indicatormargins=(z(3), z(2), z(5), z(2)))
    for stil in ("Cell", "Treeview.Cell"): st.configure(stil, padding=(z(4), 0))              # bündig unter den Spaltenköpfen
    st.map("Treeview", background=[("selected", f["sel"])], foreground=[("selected", weiss)])
    st.configure("Treeview.Heading", background=f["knopf2"], foreground=f["text"], relief="flat", padding=(z(8), z(5)), font="Tropfen_fett",
                 bordercolor=f["rand"], lightcolor=f["knopf2"], darkcolor=f["knopf2"], borderwidth=0)
    st.map("Treeview.Heading", background=[("active", f["rand"])], relief=[])
    root._tropfen_bilder = {**getattr(root, "_tropfen_bilder", {}), thema: bilder}       # Tk hält sie nicht selbst fest


def _schieber(r, dick, luft, innen, grund) -> bytes:
    """Schieber der Bildlaufleiste: Pille mit „luft“ Abstand zur Rinne (in beiden Richtungen kachelbar)."""
    n = max(dick, 2 * (r + luft) + 3)
    f, g, m = formen.rgb(innen), formen.rgb(grund), n / 2

    def schichten(x, y):
        qx, qy = abs(x - m) - (m - luft) + r, abs(y - m) - (m - luft) + r
        a = min(max(qx, qy), 0.0) + formen.hypot(max(qx, 0.0), max(qy, 0.0)) - r
        return [(g, 1.0), (f, formen._anteil(a))]
    return formen._bild(n, n, schichten)


def _vorgaben(root, art: str):
    """Farben für alles, was kein ttk ist (Textfelder, Fenster, Menüs, Aufklapplisten): neue Widgets kommen gleich richtig, schon
       offene werden umgefärbt – so blitzt kein Fenster mehr weiß auf."""
    f, weiss, ein = PALETTES[art], AUF_HAUPT[art], max(1, mass.px(1))
    def opt(muster, wert): root.option_add(muster, wert, "widgetDefault")
    text = dict(background=f["feld"], foreground=f["text"], insertbackground=f["text"], selectbackground=f["sel"], selectforeground=weiss,
                highlightthickness=ein, highlightbackground=f["feldrand"], highlightcolor=f["haupt"], relief="flat", borderwidth=0)
    liste = dict(text, highlightthickness=0)
    menue = dict(background=f["flaeche"], foreground=f["text"], activebackground=f["sel"], activeforeground=weiss, disabledforeground=f["mut"])
    klein = {"insertbackground": "insertBackground", "selectbackground": "selectBackground", "selectforeground": "selectForeground",
             "highlightthickness": "highlightThickness", "highlightbackground": "highlightBackground", "highlightcolor": "highlightColor",
             "borderwidth": "borderWidth", "activebackground": "activeBackground", "activeforeground": "activeForeground",
             "disabledforeground": "disabledForeground"}
    for klasse, werte in (("Text", text), ("Listbox", liste), ("Menu", menue)):
        for k, v in werte.items(): opt(f"*{klasse}.{klein.get(k, k)}", v)
    opt("*Text.padX", mass.px(8)); opt("*Text.padY", mass.px(6))
    opt("*TCombobox*Listbox.font", "TkDefaultFont")
    for klasse in ("Toplevel", "Canvas", "Frame", "Label"): opt(f"*{klasse}.background", f["flaeche"])
    opt("*Label.foreground", f["text"]); opt("*Canvas.highlightThickness", 0)
    alt = {q["flaeche"] for q in PALETTES.values()} | {q["seite"] for q in PALETTES.values()}
    for w in _walk(root):
        if getattr(w, "_tropfen_fest", False): continue             # z. B. QR-Code: immer schwarz auf weiß
        try:
            klasse = w.winfo_class()
            if klasse == "Text": w.configure(**text)
            elif klasse == "Listbox": w.configure(**liste)
            elif klasse == "Menu": w.configure(**menue)
            elif klasse in ("Toplevel", "Tk", "Canvas", "Frame", "Label"):
                if getattr(w, "_tropfen_grund", None): w.configure(background=f[w._tropfen_grund])
                elif klasse in ("Toplevel", "Tk", "Frame", "Label") or str(w.cget("background")) in alt: w.configure(background=f["flaeche"])
            elif klasse == "TCombobox":
                pop = root.tk.call("ttk::combobox::PopdownWindow", w)
                root.tk.call(f"{pop}.f.l", "configure", *[x for k, v in liste.items() for x in ("-" + k, v)])
        except tk.TclError:
            pass
        _umfaerben(w, f)


def _umfaerben(w, f):
    """Schriftfarben mit Namen (farbe("ok") …) auf den neuen Modus umstellen – auch in Textfeldern."""
    try:
        if w.winfo_class() == "Text":
            for t in w.tag_names():
                rolle = _ZU_ROLLE.get(str(w.tag_cget(t, "foreground")))
                if rolle: w.tag_configure(t, foreground=f[rolle])
        elif w.winfo_class() == "Treeview":
            for t in w.tk.splitlist(w.tk.call(w, "tag", "names")):
                rolle = _ZU_ROLLE.get(str(w.tag_configure(t, "foreground")))
                if rolle: w.tag_configure(t, foreground=f[rolle])
        else:
            rolle = _ZU_ROLLE.get(str(w.cget("foreground")))
            if rolle: w.configure(foreground=f[rolle])
    except (tk.TclError, AttributeError):
        pass


def titelleiste(win):
    """Windows 10/11: Titelleiste passend zum Modus (sonst bleibt sie im dunklen Modus grellweiß)."""
    if not sys.platform.startswith("win"): return
    try:
        import ctypes
        hwnd, an = int(win.wm_frame(), 16), ctypes.c_int(0 if _STAND["name"] == "hell" else 1)
        for nummer in (20, 19):                                    # 19: Windows 10 vor 20H1
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), nummer, ctypes.byref(an), 4) == 0: break
    except Exception:
        pass


def symbol(root):
    """Tropfen-Symbol für alle Fenster (Titelleiste, Taskleiste) statt der Tk-Feder – aus tropfen.ico, je Größe ein Bild."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tropfen.ico"), "rb") as d: ico = d.read()
        bilder = []
        for i in range(struct.unpack("<H", ico[4:6])[0]):
            lang, ab = struct.unpack("<II", ico[6 + 16 * i + 8:6 + 16 * i + 16])
            bilder.append(tk.PhotoImage(master=root, data=base64.b64encode(ico[ab:ab + lang]), format="png"))
        root._tropfen_symbol = bilder
        root.iconphoto(True, *bilder)
    except (OSError, tk.TclError, struct.error, AttributeError):
        pass


# ---------------------------------------------------------------- anwenden
def start(root, mode: str = "system", scale: float = 1.0, contrast: bool = False) -> dict:
    """Gleich nach tk.Tk(), vor dem ersten Widget: Bildschirm-Faktor messen, Symbol setzen, Aussehen einschalten."""
    if _is_real_tk(root):
        mass.messen(root)
        symbol(root)
        for folge in ("<MouseWheel>", "<Shift-MouseWheel>", "<Button-4>", "<Button-5>", "<TouchpadScroll>"):
            # Mausrad über einer Auswahlliste änderte still ihren Wert (z. B. „Stufe 3“ → 2), während man nur die Seite rollen wollte
            for klasse in ("TCombobox", "TSpinbox"):
                try: root.unbind_class(klasse, folge)
                except tk.TclError: pass
        from tropfen import i18n
        from tropfen.gui import bausteine
        bausteine.fragen_ersetzen()
        i18n.tk_dialoge(root)
    return apply(root, mode, scale, contrast)


def apply(root, mode: str = "system", scale: float = 1.0, contrast: bool = False) -> dict:
    """Farben und Schriftgröße auf alle Fenster anwenden (auch nachträglich). Rückgabe: benutzte Palette."""
    art = name_fuer(mode, contrast)
    if mass.web():                                                 # Android: tk.css und tk.js machen dasselbe
        _STAND.update(name=art, skala=scale)
        try:
            from tkweb import core
            core.thema({"modus": "kontrast" if contrast else mode if mode in MODES else "system", "skala": round(float(scale), 2)})
        except (ImportError, AttributeError):
            pass
        return PALETTES[art]
    if not _is_real_tk(root): return {}
    g = round(mass.faktor() * scale, 2)
    _STAND.update(name=art, g=g, skala=scale)
    _schriften(root, scale)
    st, thema = ttk.Style(root), f"tropfen-{art}-{int(g * 100)}"
    if thema not in st.theme_names(): _stil(root, st, thema, art, g)
    elif st.theme_use() != thema: st.theme_use(thema)
    _vorgaben(root, art)
    for w in [root] + [x for x in _walk(root) if x.winfo_class() == "Toplevel"]: titelleiste(w)
    for haken in list(getattr(root, "_tropfen_thema_hooks", [])):  # Zeichenflächen (Pegel, Diagramme) neu malen
        try: haken()
        except Exception: pass
    return PALETTES[art]


def bind_keys(app):
    """Tastenkürzel: Strg+Plus/Minus/0 Schriftgröße, F1 Hilfe, Strg+Eingabe verschlüsseln, Strg+Umschalt+Eingabe
       entschlüsseln (Tab-Reihenfolge der ttk-Widgets bleibt Standard)."""
    if not _is_real_tk(app): return
    def zoom(d):
        app._ui_set(scale=1.0 if d == 0 else max(0.8, min(2.5, round(app._ui["scale"] + d, 2))))
        return "break"
    for seq, d in (("<Control-plus>", 0.1), ("<Control-equal>", 0.1), ("<Control-KP_Add>", 0.1), ("<Control-minus>", -0.1),
                   ("<Control-KP_Subtract>", -0.1), ("<Control-0>", 0)):
        app.bind_all(seq, lambda e, d=d: zoom(d))
    app.bind_all("<F1>", lambda e: app.show_help())
    app.bind_all("<Control-Return>", lambda e: (app.on_encode(), "break")[1])
    app.bind_all("<Control-Shift-Return>", lambda e: (app.on_decode(), "break")[1])
