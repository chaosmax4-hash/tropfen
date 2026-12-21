"""Oberfläche (3.9): Erscheinungsbild und Barrierefreiheit – Hell/Dunkel/System (Punkt 59), Schriftgröße, hoher Kontrast
   und Tastenkürzel (Punkt 60). Läuft mit echtem Tk (PC) und wird auf Android (tkweb) still übersprungen, wo die
   WebView selbst Dunkelmodus und Schriftgröße des Systems übernimmt."""
import os, subprocess, sys
import tkinter as tk
from tkinter import ttk

MODES = ("system", "hell", "dunkel")
PALETTES = {
    "hell": dict(bg="#f3f4f7", fg="#1d2130", field="#ffffff", sel="#3b6fe0", selfg="#ffffff", mut="#555a66", bd="#c9cdd8", btn="#e6e8ef"),
    "dunkel": dict(bg="#1e2026", fg="#e6e8ee", field="#15171c", sel="#6d8dff", selfg="#0b0c10", mut="#a3a8b5", bd="#3a3f4b", btn="#2a2e37"),
    "kontrast": dict(bg="#000000", fg="#ffffff", field="#000000", sel="#ffff00", selfg="#000000", mut="#ffffff", bd="#ffffff", btn="#000000"),
}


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


def _is_real_tk(root) -> bool:
    if getattr(tk, "TKWEB", False): return False                   # Android/WebView: das System übernimmt Farben/Schrift
    return hasattr(root, "tk") and hasattr(root.tk, "call") and hasattr(root, "winfo_children")


def palette(mode: str, contrast: bool) -> dict:
    if contrast: return PALETTES["kontrast"]
    if mode == "system": mode = "dunkel" if system_dark() else "hell"
    return PALETTES["dunkel" if mode == "dunkel" else "hell"]


def _walk(w):
    yield w
    try: kids = w.winfo_children()
    except Exception: kids = []
    for k in kids: yield from _walk(k)


_BASE_FONTS = {}


def _scale_fonts(root, scale: float):
    try:
        import tkinter.font as tkfont
        for name in ("TkDefaultFont", "TkTextFont", "TkFixedFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont",
                     "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont"):
            try:
                f = tkfont.nametofont(name, root=root)
            except Exception:
                continue
            base = _BASE_FONTS.setdefault(name, f.cget("size"))
            f.configure(size=int(round(base * scale)) if base > 0 else int(round(base * scale)))
    except Exception:
        pass
    for w in _walk(root):                                 # Widgets mit eigener Schrift (z. B. ("Segoe UI Emoji", 12))
        try:
            f = w.cget("font")
        except Exception:
            continue
        if isinstance(f, str) and f.startswith("{") or not f:
            try: f = root.tk.splitlist(f) if f else None
            except Exception: f = None
        if isinstance(f, (tuple, list)) and len(f) >= 2:
            key = ("w", str(w))
            base = _BASE_FONTS.setdefault(key, tuple(f))
            try: w.configure(font=(base[0], max(6, int(round(int(base[1]) * scale))), *base[2:]))
            except Exception: pass


def apply(root, mode: str = "system", scale: float = 1.0, contrast: bool = False) -> dict:
    """Farben + Schriftgröße auf alle Fenster anwenden. Rückgabe: benutzte Palette."""
    if not _is_real_tk(root): return {}
    p = palette(mode, contrast)
    st = ttk.Style(root)
    try:
        if st.theme_use() != "clam" and (contrast or p is PALETTES["dunkel"]): st.theme_use("clam")
        elif p is PALETTES["hell"] and sys.platform.startswith("win") and "vista" in st.theme_names(): st.theme_use("vista")
    except tk.TclError:
        pass
    if contrast or p is PALETTES["dunkel"]:
        st.configure(".", background=p["bg"], foreground=p["fg"], fieldbackground=p["field"], bordercolor=p["bd"],
                     lightcolor=p["bd"], darkcolor=p["bd"], troughcolor=p["field"], selectbackground=p["sel"],
                     selectforeground=p["selfg"], insertcolor=p["fg"], focuscolor=p["sel"])
        for s in ("TButton", "TCheckbutton", "TRadiobutton", "TMenubutton"):
            st.configure(s, background=p["btn"], foreground=p["fg"])
            st.map(s, background=[("active", p["bd"]), ("disabled", p["bg"])], foreground=[("disabled", p["mut"])])
        st.configure("TEntry", fieldbackground=p["field"], foreground=p["fg"], insertcolor=p["fg"])
        st.configure("TCombobox", fieldbackground=p["field"], foreground=p["fg"], arrowcolor=p["fg"])
        st.map("TCombobox", fieldbackground=[("readonly", p["field"])], foreground=[("readonly", p["fg"])])
        st.configure("TLabelframe.Label", foreground=p["fg"], background=p["bg"])
        st.configure("Treeview", background=p["field"], fieldbackground=p["field"], foreground=p["fg"])
        # (3.9.7) Bildlaufleiste deutlich sichtbar (vorher fast so dunkel wie ihre Schiene – man sah nicht, dass das
        # Fenster nach unten weitergeht)
        schieber = "#ffffff" if contrast else "#6b7386"
        for sb in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            st.configure(sb, background=schieber, troughcolor=p["field"], bordercolor=p["bd"], arrowcolor=p["fg"],
                         lightcolor=schieber, darkcolor=schieber)
            st.map(sb, background=[("pressed", p["sel"]), ("active", p["sel"])])
        try:
            root.option_add("*TCombobox*Listbox.background", p["field"]); root.option_add("*TCombobox*Listbox.foreground", p["fg"])
        except Exception:
            pass
    elif st.theme_use() in ("default", "clam", "alt"):
        # (3.9.7) Hell unter Linux: der Schieber war hellgrau auf grauer Schiene (kaum zu sehen). Windows ("vista") und
        # macOS ("aqua") zeichnen ihre eigene, gut sichtbare Leiste und bleiben unberührt.
        for sb in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
            st.configure(sb, background="#9aa1ad", troughcolor="#e6e8ef", arrowcolor=p["fg"])
            st.map(sb, background=[("pressed", p["sel"]), ("active", "#7d8594")])
    for w in _walk(root):
        cls = w.winfo_class() if hasattr(w, "winfo_class") else ""
        try:
            if cls in ("Text", "Listbox"):
                w.configure(background=p["field"], foreground=p["fg"], insertbackground=p["fg"],
                            selectbackground=p["sel"], selectforeground=p["selfg"])
            elif cls in ("Canvas", "Toplevel", "Tk", "Frame"):
                w.configure(background=p["bg"])
        except Exception:
            pass
        if contrast and cls in ("Text", "Listbox", "Canvas"):
            try: w.configure(highlightthickness=2, highlightcolor=p["sel"], highlightbackground=p["bd"])
            except Exception: pass
    _scale_fonts(root, scale)
    return p


def bind_keys(app):
    """Tastenkürzel (Punkt 60): Strg+Plus/Minus/0 Schriftgröße, F1 Hilfe, Strg+Eingabe Encodieren,
       Strg+Umschalt+Eingabe Decodieren, F6 nächster Bereich (Tab-Reihenfolge der ttk-Widgets bleibt Standard)."""
    if not _is_real_tk(app): return
    def zoom(d):
        app._ui["scale"] = 1.0 if d == 0 else max(0.8, min(2.5, round(app._ui["scale"] + d, 2)))
        app.apply_theme(); return "break"
    for seq, d in (("<Control-plus>", 0.1), ("<Control-equal>", 0.1), ("<Control-KP_Add>", 0.1), ("<Control-minus>", -0.1),
                   ("<Control-KP_Subtract>", -0.1), ("<Control-0>", 0)):
        app.bind_all(seq, lambda e, d=d: zoom(d))
    app.bind_all("<F1>", lambda e: app.show_help())
    app.bind_all("<Control-Return>", lambda e: (app.on_encode(), "break")[1])
    app.bind_all("<Control-Shift-Return>", lambda e: (app.on_decode(), "break")[1])
