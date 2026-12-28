"""Maße der Oberfläche (3.9.7): scharf auf jedem Bildschirm und nie größer als der Bildschirm.

Windows vergrößert Programme, die sich nicht als „DPI-bewusst“ melden, auf Bildschirmen mit Skalierung (125 … 300 %, z. B. 4K)
wie ein Foto: alles wird unscharf. scharf() meldet Tropfen vor dem ersten Fenster an, messen() liest danach den Faktor des
Bildschirms. Schriften (Punkt) rechnet Tk selbst um, Pixel nicht. Darum gilt überall in der Oberfläche:
  • padx, pady, ipadx, ipady, padding, wraplength und length schreibt man wie für 100 % – sie werden hier von selbst umgerechnet,
  • alles andere in Pixeln (Fenstergröße, Spaltenbreiten, Zeichenflächen, Bilder) geht durch px() bzw. groesse().
Linux: der Faktor kommt aus Xft.dpi (so stellen ihn GNOME, KDE und Xfce ein). macOS und Android skalieren selbst: Faktor 1."""
import os, re, shutil, subprocess, sys

try:
    import tkinter as tk
except ImportError:                                    # Kern und Tests laufen ohne tkinter
    tk = None

_F = 1.0                                               # 1.0 = 100 % (96 dpi)
_MASSE = frozenset(("padx", "pady", "ipadx", "ipady", "padding", "wraplength", "length",
                    "spacing1", "spacing2", "spacing3", "lmargin1", "lmargin2", "rmargin"))


def web() -> bool:
    """Android (tkweb): die Seite im WebView macht Umbruch, Größe und Schärfe selbst."""
    return bool(getattr(tk, "TKWEB", False))


def faktor() -> float:
    return _F


def px(n) -> int:
    """Pixel für 100 % → Pixel auf diesem Bildschirm."""
    return int(round(n * _F))


def scharf():
    """Vor dem ersten Fenster aufrufen. Windows: „System-DPI-bewusst“ – scharf auf dem Hauptbildschirm (mehr kann Tk 8.6 nicht)."""
    if not sys.platform.startswith("win"): return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)             # Windows 8.1 und neuer
    except Exception:
        try: ctypes.windll.user32.SetProcessDPIAware()             # Windows 7/8
        except Exception: pass
    try:                                                           # Taskleiste: eigenes Symbol statt „Python“
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Tropfen.App")
    except Exception:
        pass


def _xft_dpi() -> float:
    """Linux: eingestellte Bildschirm-Skalierung (Xft.dpi, 96 = 100 %) – 0, wenn nichts eingestellt ist."""
    if not shutil.which("xrdb"): return 0.0
    try:
        r = subprocess.run(["xrdb", "-query"], capture_output=True, text=True, timeout=2)
        for z in r.stdout.splitlines():
            if z.lower().startswith("xft.dpi:"): return float(z.split(":", 1)[1])
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return 0.0


def messen(root) -> float:
    """Nach tk.Tk(): Faktor des Bildschirms bestimmen; Abstände und Umbruchbreiten rechnen ab jetzt mit."""
    global _F
    if web() or sys.platform == "darwin" or not hasattr(root, "winfo_fpixels"): return _F
    try:
        if sys.platform.startswith("linux") and "TROPFEN_SKALIERUNG" not in os.environ:
            dpi = _xft_dpi()
            if 100 < dpi <= 480: root.tk.call("tk", "scaling", dpi / 72)
        f = float(os.environ.get("TROPFEN_SKALIERUNG") or root.winfo_fpixels("1i") / 96)
        if "TROPFEN_SKALIERUNG" in os.environ: root.tk.call("tk", "scaling", f * 96 / 72)      # für Fotos und Prüfungen
    except (tk.TclError, ValueError, TypeError):
        return _F
    _F = 1.0 if f < 1.1 else min(4.0, f)
    if _F != 1.0: _anbinden()
    return _F


def _umrechnen(k, v):
    if k not in _MASSE or isinstance(v, (bool, str)) or v is None: return v
    if isinstance(v, (int, float)): return px(v)
    if isinstance(v, (tuple, list)): return tuple(px(x) if isinstance(x, (int, float)) else x for x in v)
    return v


def _anbinden():
    """Alle Optionen laufen in tkinter durch Misc._options – dort werden die Maße aus _MASSE umgerechnet (einmalig)."""
    orig = getattr(tk.Misc, "_options", None)
    if orig is None or getattr(orig, "_tropfen_mass", False): return

    def _options(self, cnf, kw=None):
        cnf = tk._cnfmerge((cnf, kw)) if kw else tk._cnfmerge(cnf)
        if isinstance(cnf, dict): cnf = {k: _umrechnen(k, v) for k, v in cnf.items()}
        return orig(self, cnf)
    _options._tropfen_mass = True
    tk.Misc._options = _options


def arbeitsflaeche(win):
    """Nutzbarer Bildschirm (x, y, Breite, Höhe) ohne Taskleiste."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            from ctypes import wintypes
            r = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):          # SPI_GETWORKAREA
                return r.left, r.top, r.right - r.left, r.bottom - r.top
        except Exception:
            pass
    return 0, 0, win.winfo_screenwidth(), win.winfo_screenheight() - (px(60) if sys.platform.startswith("linux") else 0)


def _bildschirm_bei(win, x: int, y: int):
    """Wie arbeitsflaeche(), aber für den Bildschirm, auf dem dieser Punkt liegt (nur Windows kennt hier mehrere)"""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            from ctypes import wintypes as W
            class Lage(ctypes.Structure): _fields_ = [("cbSize", W.DWORD), ("ganz", W.RECT), ("frei", W.RECT), ("dwFlags", W.DWORD)]
            u = ctypes.WinDLL("user32"); u.MonitorFromPoint.argtypes, u.MonitorFromPoint.restype = [W.POINT, W.DWORD], W.HANDLE; u.GetMonitorInfoW.argtypes = [W.HANDLE, ctypes.POINTER(Lage)]
            m = Lage(cbSize=ctypes.sizeof(Lage))
            if u.GetMonitorInfoW(u.MonitorFromPoint(W.POINT(x, y), 2), ctypes.byref(m)): r = m.frei; return r.left, r.top, r.right - r.left, r.bottom - r.top
        except (AttributeError, OSError): pass
    return arbeitsflaeche(win)


def groesse(win, b: int, h: int, ueber=None, mindest=None):
    """Fenster b × h (Maße für 100 %), höchstens so groß wie der Bildschirm, mittig – über dem Fenster „ueber“ oder auf dem Bildschirm.
       mindest=(b, h): kleinste Größe beim Ziehen. win.zeiger = (x, y): dort, wo der Mauszeiger war, als das Fenster aufging."""
    if web() or not hasattr(win, "winfo_screenwidth"): return
    try:
        zeiger = getattr(win, "zeiger", None); ax, ay, ab, ah = _bildschirm_bei(win, *zeiger) if zeiger else arbeitsflaeche(win)
        rand = px(38)                                              # Titelleiste und Rahmen
        w_, h_ = min(px(b), ab), min(px(h), ah - rand)
        if ueber is not None and ueber.winfo_ismapped():
            x = ueber.winfo_rootx() + (ueber.winfo_width() - w_) // 2
            y = ueber.winfo_rooty() + (ueber.winfo_height() - h_) // 3
        elif zeiger: x, y = zeiger[0] - w_ // 2, zeiger[1] - h_ // 3
        else:
            x, y = ax + (ab - w_) // 2, ay + (ah - rand - h_) // 2
        if ax <= x < ax + ab or ueber is None:                     # zweiter Bildschirm: dort lassen, sonst ganz ins Bild rücken
            x, y = max(ax, min(x, ax + ab - w_)), max(ay, min(y, ay + ah - rand - h_))
        win.geometry(f"{w_}x{h_}+{x}+{y}")
        if mindest: win.minsize(min(px(mindest[0]), w_), min(px(mindest[1]), h_))
    except (tk.TclError, TypeError, ValueError):                   # Prüfungen mit nachgebautem Tk
        pass


# ---------------------------------------------------------------- Größe und Lage merken
def _maximiert(win) -> bool:
    try: return bool(win.attributes("-zoomed")) if sys.platform.startswith("linux") else win.state() == "zoomed"
    except (tk.TclError, AttributeError): return False


def beobachten(win):
    """Letzte Größe und Lage außerhalb von „maximiert“ mitschreiben – im maximierten Zustand kennt Tk sie nicht mehr."""
    if web() or not hasattr(win, "winfo_screenwidth"): return

    def merken_(e):
        if e.widget is win and win.state() == "normal" and not _maximiert(win): win._mass = (win.winfo_width(), win.winfo_height(), win.winfo_x(), win.winfo_y())
    try: win.bind("<Configure>", merken_, add="+")
    except (tk.TclError, TypeError, AttributeError): pass


def merken(win) -> str:
    """Größe (für 100 %) und Lage als Text für die Einstellungen: „1120x880+80+40“, am Ende „!“ = maximiert. „“ = unbekannt."""
    m = getattr(win, "_mass", None)
    if not isinstance(m, tuple): return ""
    return f"{round(m[0] / _F)}x{round(m[1] / _F)}{m[2]:+d}{m[3]:+d}" + ("!" if _maximiert(win) else "")


def _schirm(win, x: int, y: int):
    """Nutzbare Fläche (x, y, Breite, Höhe) des Bildschirms, auf dem dieser Punkt liegt – None, wenn dort keiner (mehr) ist."""
    if sys.platform.startswith("win"):
        import ctypes
        from ctypes import wintypes as W

        class Info(ctypes.Structure): _fields_ = [("n", W.DWORD), ("ganz", W.RECT), ("frei", W.RECT), ("art", W.DWORD)]
        u = ctypes.WinDLL("user32"); u.MonitorFromPoint.argtypes, u.MonitorFromPoint.restype = [W.POINT, W.DWORD], W.HANDLE
        u.GetMonitorInfoW.argtypes = [W.HANDLE, ctypes.POINTER(Info)]
        h, i = u.MonitorFromPoint(W.POINT(x, y), 0), Info(n=ctypes.sizeof(Info))
        if not h or not u.GetMonitorInfoW(h, ctypes.byref(i)): return None
        r = i.frei; return r.left, r.top, r.right - r.left, r.bottom - r.top
    a = arbeitsflaeche(win)
    return a if a[0] <= x < a[0] + a[2] and a[1] <= y < a[1] + a[3] else None


def wieder(win, text: str) -> bool:
    """Gemerkte Größe und Lage einsetzen (nach groesse()). Der Bildschirm fehlt oder ist kleiner geworden: Die Größe passt sich an, und das Fenster
       bleibt in der Mitte. Rückgabe: Wurde etwas eingesetzt?"""
    m = re.fullmatch(r"(\d{2,5})x(\d{2,5})([+-]\d{1,5})([+-]\d{1,5})(!?)", text or "")
    if not m or web() or not hasattr(win, "winfo_screenwidth"): return False
    try:
        b, h, x, y = px(int(m[1])), px(int(m[2])), int(m[3]), int(m[4]); rand = px(38)
        frei = _schirm(win, x + b // 2, y + px(12)); fl = frei or arbeitsflaeche(win)
        kb, kh = win.minsize()
        b, h = max(kb, min(b, fl[2])), max(kh, min(h, fl[3] - rand))
        if not frei: x, y = fl[0] + (fl[2] - b) // 2, fl[1] + (fl[3] - rand - h) // 2
        x, y = max(fl[0] - px(8), min(x, fl[0] + fl[2] - b + px(8))), max(fl[1], min(y, fl[1] + fl[3] - rand - h))
        win.geometry(f"{b}x{h}{x:+d}{y:+d}")
        if m[5]:
            if sys.platform.startswith("linux"): win.attributes("-zoomed", True)
            else: win.state("zoomed")
        return True
    except (tk.TclError, TypeError, ValueError, AttributeError): return False
