"""Daten-Schicht: Ist der Bildschirm gesperrt, und wie lange hat niemand etwas eingegeben? (3.9.7, für das automatische Sperren)

   Nur Fragen an das System, nichts wird verändert. None = hier nicht festzustellen (dann sperrt Tropfen deswegen auch nicht).
   Windows: Terminaldienste (WTSSessionInfoEx) und GetLastInputInfo · Linux: loginctl, GNOME oder KDE über D-Bus · macOS: ioreg."""
import os, re, subprocess, sys

WIN = sys.platform.startswith("win")


def _lauf(*args) -> str:
    from tropfen.laufwerk.linux import umgebung          # ohne die Bibliotheken aus dem eigenen Paket
    try:
        r = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=5, env=umgebung())
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _dbus(ziel: str, pfad: str, methode: str) -> str:
    return _lauf("gdbus", "call", "--session", "--timeout", "2", "--dest", ziel, "--object-path", pfad, "--method", methode)


def gesperrt():
    """True/False oder None (nicht festzustellen)."""
    if WIN: return _win_gesperrt()
    if sys.platform == "darwin":
        t = _lauf("ioreg", "-n", "Root", "-d1")
        return bool(re.search(r'CGSSessionScreenIsLocked"?\s*=\s*(Yes|1)', t)) if t else None
    if not sys.platform.startswith("linux") or "ANDROID_ROOT" in os.environ: return None
    antwort = None
    m = re.search(r"^LockedHint=(\w+)", _lauf("loginctl", "show-session", os.environ.get("XDG_SESSION_ID") or "auto", "-p", "LockedHint"), re.M)
    if m: antwort = m.group(1) == "yes"
    if antwort: return True
    for ziel, pfad in (("org.gnome.ScreenSaver", "/org/gnome/ScreenSaver"), ("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver")):
        t = _dbus(ziel, pfad, ziel + ".GetActive")
        if t: antwort = antwort or "true" in t
    return antwort


def ohne_eingabe():
    """Sekunden seit der letzten Eingabe an diesem Rechner (Maus, Tastatur) oder None."""
    if WIN: return _win_ohne_eingabe()
    if sys.platform == "darwin":
        m = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', _lauf("ioreg", "-c", "IOHIDSystem"))
        return int(m.group(1)) / 1e9 if m else None
    if not sys.platform.startswith("linux") or "ANDROID_ROOT" in os.environ: return None
    for ziel, pfad, methode in (("org.gnome.Mutter.IdleMonitor", "/org/gnome/Mutter/IdleMonitor/Core", "org.gnome.Mutter.IdleMonitor.GetIdletime"),
                                ("org.freedesktop.ScreenSaver", "/org/freedesktop/ScreenSaver", "org.freedesktop.ScreenSaver.GetSessionIdleTime")):
        m = re.search(r"(\d+),?\)", _dbus(ziel, pfad, methode))
        if m: return int(m.group(1)) / 1000
    m = re.search(r"(\d+)", _lauf("xprintidle"))
    return int(m.group(1)) / 1000 if m else None


def _win_gesperrt():
    import ctypes
    from ctypes import wintypes as W
    try: w = ctypes.WinDLL("wtsapi32", use_last_error=True)
    except OSError: return None
    p, n = ctypes.c_void_p(), W.DWORD()
    w.WTSQuerySessionInformationW.argtypes = [W.HANDLE, W.DWORD, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(W.DWORD)]
    w.WTSFreeMemory.argtypes = [ctypes.c_void_p]
    if not w.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 25, ctypes.byref(p), ctypes.byref(n)) or not p: return None      # dieser Rechner, diese Sitzung
    try:
        if n.value < 20: return None
        stufe, _sitzung, _verbunden, zeichen = (ctypes.c_int32.from_address(p.value + o).value for o in (0, 8, 12, 16))
        return {0: True, 1: False}.get(zeichen) if stufe == 1 else None            # WTS_SESSIONSTATE_LOCK = 0, _UNLOCK = 1 (ab Windows 8)
    finally: w.WTSFreeMemory(p)


def _win_ohne_eingabe():
    import ctypes
    from ctypes import wintypes as W

    class Letzte(ctypes.Structure): _fields_ = [("cbSize", W.UINT), ("dwTime", W.DWORD)]
    u, k, l = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), Letzte()
    l.cbSize = ctypes.sizeof(l); k.GetTickCount.restype = W.DWORD
    return ((k.GetTickCount() - l.dwTime) & 0xFFFFFFFF) / 1000 if u.GetLastInputInfo(ctypes.byref(l)) else None
