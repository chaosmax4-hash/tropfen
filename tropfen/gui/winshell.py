"""Oberfläche (3.9): Windows-Explorer-Einbindung (Punkt 63) und Drag & Drop (Punkt 62).

   Einbindung (nur für den angemeldeten Benutzer, HKCU – keine Admin-Rechte, jederzeit entfernbar):
     • .trpf-Dateien öffnen sich per Doppelklick in Tropfen (Entschlüsseln)
     • Rechtsklick auf Datei/Ordner → „Mit Tropfen verschlüsseln“ ; auf .trpf → „Mit Tropfen entschlüsseln“
     • „Senden an“ → Tropfen
   Drag & Drop: Dateien/Ordner aufs Fenster ziehen (Windows: WM_DROPFILES; anderswo, wenn das Tk-Paket „tkdnd“
   vorhanden ist), oder aufs Programmsymbol/eine Verknüpfung (kommt als Startargument an – überall)."""
import os, sys

APP_ID = "Tropfen.Datei"
MENU_ENC = "TropfenVerschluesseln"
MENU_DEC = "TropfenEntschluesseln"


def launch_command() -> str:
    """Befehl, mit dem Windows Tropfen mit einem Pfad startet (pythonw + Tropfen.pyw, oder die installierte .exe)."""
    if getattr(sys, "frozen", False): return f'"{sys.executable}"'
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        w = exe[:-10] + "pythonw.exe"
        if os.path.exists(w): exe = w
    pyw = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "Tropfen.pyw")
    return f'"{exe}" "{pyw}"'


def _set(winreg, path, value, name=""):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)


def install(cmd: str = None) -> list:
    if not sys.platform.startswith("win"): raise OSError("Nur unter Windows.")
    import winreg
    cmd = cmd or launch_command()
    C = r"Software\Classes"
    _set(winreg, rf"{C}\.trpf", APP_ID)
    _set(winreg, rf"{C}\{APP_ID}", "Tropfen-Datei (verschlüsselt)")
    _set(winreg, rf"{C}\{APP_ID}\shell\open\command", f'{cmd} --oeffnen "%1"')
    for base, label, verb in ((rf"{C}\*\shell\{MENU_ENC}", "Mit Tropfen verschlüsseln", "--verschluesseln"),
                              (rf"{C}\Directory\shell\{MENU_ENC}", "Ordner mit Tropfen verschlüsseln", "--verschluesseln"),
                              (rf"{C}\{APP_ID}\shell\{MENU_DEC}", "Mit Tropfen entschlüsseln", "--oeffnen")):
        _set(winreg, base, label); _set(winreg, base, cmd.split('"')[1] if '"' in cmd else cmd, "Icon")
        _set(winreg, base + r"\command", f'{cmd} {verb} "%1"')
    sendto = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "SendTo", "Tropfen.cmd")
    try:
        with open(sendto, "w", encoding="ascii", errors="replace") as f:
            f.write(f'@start "" {cmd} --oeffnen %1\r\n')
    except OSError:
        sendto = None
    _notify()
    return ["Doppelklick auf .trpf", "Rechtsklick → Mit Tropfen verschlüsseln/entschlüsseln"] + (["Senden an → Tropfen"] if sendto else [])


def uninstall() -> None:
    if not sys.platform.startswith("win"): return
    import winreg
    C = r"Software\Classes"
    def rm(path):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_ALL_ACCESS) as k:
                while True:
                    try: rm(path + "\\" + winreg.EnumKey(k, 0))
                    except OSError: break
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            pass
    for p in (rf"{C}\{APP_ID}", rf"{C}\*\shell\{MENU_ENC}", rf"{C}\Directory\shell\{MENU_ENC}"): rm(p)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{C}\.trpf", 0, winreg.KEY_ALL_ACCESS) as k:
            if winreg.QueryValueEx(k, "")[0] == APP_ID: winreg.DeleteValue(k, "")
    except OSError:
        pass
    try: os.remove(os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "SendTo", "Tropfen.cmd"))
    except OSError: pass
    _notify()


def installed() -> bool:
    if not sys.platform.startswith("win"): return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{APP_ID}\shell\open\command"): return True
    except OSError:
        return False


def _notify():
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)          # SHCNE_ASSOCCHANGED
    except Exception:
        pass


# ------------------------------------------------------------------ Drag & Drop aufs Fenster
def enable_drop(root, on_paths) -> bool:
    """on_paths(list[str]) wird im GUI-Faden aufgerufen. Rückgabe: ob Drag & Drop aufs Fenster aktiv ist."""
    if sys.platform.startswith("win"):
        try:
            return _win_drop(root, on_paths)
        except Exception:
            return False
    try:                                                     # tkdnd (falls installiert, z. B. über tkinterdnd2)
        _tkdnd_path(root)
        root.tk.call("package", "require", "tkdnd")
        cmd = root.register(lambda data: (on_paths(list(root.tk.splitlist(data))), "copy")[1])
        root.tk.call("tkdnd::drop_target", "register", root, "DND_Files")
        root.tk.call("bind", root, "<<Drop:DND_Files>>", cmd + " %D")
        return True
    except Exception:
        return False


def _win_drop(root, on_paths) -> bool:
    import ctypes
    from ctypes import wintypes
    user32, shell32 = ctypes.windll.user32, ctypes.windll.shell32
    WM_DROPFILES, GWLP_WNDPROC = 0x0233, -4
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    root.update_idletasks()
    hwnd = int(root.wm_frame(), 16)
    set_long = getattr(user32, "SetWindowLongPtrW", None) or user32.SetWindowLongW
    set_long.restype = ctypes.c_void_p; set_long.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    user32.CallWindowProcW.restype = LRESULT
    user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_wchar_p, wintypes.UINT]
    shell32.DragFinish.argtypes = [ctypes.c_void_p]
    state = {}

    def proc(h, msg, wp, lp):
        if msg == WM_DROPFILES:
            n = shell32.DragQueryFileW(wp, 0xFFFFFFFF, None, 0); paths = []
            for i in range(n):
                ln = shell32.DragQueryFileW(wp, i, None, 0) + 1
                buf = ctypes.create_unicode_buffer(ln); shell32.DragQueryFileW(wp, i, buf, ln); paths.append(buf.value)
            shell32.DragFinish(wp)
            root.after(0, lambda: on_paths(paths))
            return 0
        return user32.CallWindowProcW(state["old"], h, msg, wp, lp)

    state["cb"] = WNDPROC(proc)                              # Referenz halten (sonst räumt Python sie weg)
    state["old"] = set_long(hwnd, GWLP_WNDPROC, ctypes.cast(state["cb"], ctypes.c_void_p).value)
    shell32.DragAcceptFiles(hwnd, True)
    root._tropfen_drop = state
    return True


# ---------------------------------------------------------------- (3.9, Punkt 62c) Ergebnis herausziehen / zeigen
def reveal(path: str) -> bool:
    """Datei im Dateimanager zeigen (markiert): Windows Explorer, macOS Finder, Linux Ordner öffnen."""
    import subprocess
    try:
        if sys.platform.startswith("win"):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            subprocess.Popen(["xdg-open", path if os.path.isdir(path) else os.path.dirname(path) or "."])
        return True
    except Exception:
        return False


def _tkdnd_path(w):
    """tkdnd aus tkinterdnd2 (pip bzw. im Installer) für Tk auffindbar machen."""
    try:
        import tkinterdnd2
        w.tk.call("lappend", "auto_path", os.path.join(os.path.dirname(tkinterdnd2.__file__), "tkdnd"))
    except Exception:
        pass


def enable_drag_out(widget, get_path) -> bool:
    """Widget als Ziehquelle: Ergebnis-Datei in Explorer/Finder/Discord/Mail ziehen. Braucht das Tk-Paket „tkdnd“
       (in den Installern enthalten, sonst über tkinterdnd2). Ohne tkdnd bleibt der Klick „im Ordner zeigen“."""
    try:
        _tkdnd_path(widget)
        widget.tk.call("package", "require", "tkdnd")
        widget.tk.call("tkdnd::drag_source", "register", widget, "DND_Files")
        def init(*_a):
            p = get_path()
            return ("copy", "DND_Files", widget.tk.call("list", p)) if p else "refuse_drop"
        cmd = widget.register(init)
        widget.tk.call("bind", widget, "<<DragInitCmd>>", cmd)
        return True
    except Exception:
        return False
