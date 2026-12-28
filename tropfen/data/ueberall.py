"""Von überall sperren (3.9.7, Grok 41 und 42): „tropfen sperren“, die Taste, die in jedem Programm gilt, und das Symbol neben der Uhr sagen allen offenen
   Tropfen-Fenstern Bescheid – dem Hauptfenster und dem Fenster „Laufwerke“ (unter Windows ein eigenes Programm mit Administratorrechten). Eine zweite Taste und
   „tropfen kopiert“ öffnen das kleine Fenster für den Text, den man gerade kopiert hat (gui/kopiertdlg.py). Das macht immer nur ein Hauptfenster.

   Windows      Jedes Tropfen-Programm hat ein unsichtbares Fenster (gui/leiste.py) und bekommt eine eigene Fenster-Nachricht. Die Taste vergibt RegisterHotKey.
   Linux, Mac   Jedes Tropfen-Programm hört an einem Unix-Socket in einem Ordner, den nur der Benutzer lesen darf. Die Taste belegt ein kleines Hilfsprogramm:
                unter X11 mit XGrabKey (die Fehlerbehandlung von Xlib gilt für das ganze Programm und gehört schon Tk), auf dem Mac mit RegisterEventHotKey.
                Unter Wayland vergibt sie das System (Portal GlobalShortcuts); wo es das nicht kann, trägt man „tropfen sperren“ in seinen Einstellungen ein.

   Wer so eine Nachricht schickt, kann nur sperren oder ein Fenster von Tropfen zeigen – nichts lesen und nichts öffnen."""
import os, queue, socket, subprocess, sys, threading

from tropfen.i18n import N_

WIN, MAC = sys.platform.startswith("win"), sys.platform == "darwin"
LINUX = sys.platform.startswith("linux") and "ANDROID_ROOT" not in os.environ
TITEL, NACHRICHT = "TropfenUeberall", "Tropfen.Ueberall"
AUFTRAEGE, MIT_TASTE = ("sperren", "zeigen", "kopiert"), ("sperren", "kopiert")
# Kürzel → (Aufschrift, Windows: Umschalttasten und Taste, X11: Umschalttasten und Taste, Mac: Umschalttasten und Taste, Wayland). Nichts mit Strg + Alt: Das ist
# AltGr und schreibt in vielen Sprachen Buchstaben. Nicht F12: Windows hält sie für die Fehlersuche frei. Eine Pause-Taste hat der Mac nicht
TASTEN = {"": (N_("aus"), None, None, None, None),
          "su-f11": (N_("Strg + Umschalt + F11"), (6, 0x7A), (5, "F11"), (0x1200, 103), "CTRL+SHIFT+F11"), "su-f9": (N_("Strg + Umschalt + F9"), (6, 0x78), (5, "F9"), (0x1200, 101), "CTRL+SHIFT+F9"),
          "su-pause": (N_("Strg + Umschalt + Pause"), (6, 0x03), (5, "Break"), None, "CTRL+SHIFT+Pause"), "ua-f11": (N_("Umschalt + Alt + F11"), (5, 0x7A), (9, "F11"), (0xA00, 103), "SHIFT+ALT+F11"),
          "su-f10": (N_("Strg + Umschalt + F10"), (6, 0x79), (5, "F10"), (0x1200, 109), "CTRL+SHIFT+F10"), "su-f8": (N_("Strg + Umschalt + F8"), (6, 0x77), (5, "F8"), (0x1200, 100), "CTRL+SHIFT+F8")}

WAS = {"sperren": N_("Alles sperren"), "kopiert": N_("Kopierten Text lesen oder verschlüsseln")}      # so heißen sie in den Einstellungen des Desktops


def wayland() -> bool: return LINUX and (os.environ.get("XDG_SESSION_TYPE") == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY")))


def tasten() -> dict:
    """Kürzel → Aufschrift: nur, was es auf diesem System gibt"""
    return {n: x[0] for n, x in TASTEN.items() if not n or not MAC or x[3]}


# ---------------------------------------------------------------- Bescheid sagen
def melden(auftrag: str = "sperren", nur_versteckt: bool = False) -> int:
    """Allen Tropfen-Programmen dieses Benutzers sagen, was sie tun sollen („kopiert“: nur einem Hauptfenster). Rückgabe: wie viele es waren (0 = es läuft keins)"""
    if auftrag not in AUFTRAEGE: raise ValueError(auftrag)
    return _melden_win(auftrag, nur_versteckt) if WIN else _melden_unix(auftrag, nur_versteckt)


def fenster(nur_versteckt: bool = False) -> list:
    """Windows: die unsichtbaren Fenster aller laufenden Tropfen-Programme"""
    import ctypes
    from ctypes import wintypes as W
    u = ctypes.WinDLL("user32"); f = u.FindWindowExW; f.argtypes, f.restype = [W.HWND, W.HWND, W.LPCWSTR, W.LPCWSTR], W.HWND
    aus = []
    for titel in (TITEL + "|versteckt",) if nur_versteckt else (TITEL, TITEL + "|versteckt"):
        h = None
        while len(aus) < 64:
            h = f(None, h, None, titel)
            if not h: break
            aus.append(h)
    return aus


def _melden_win(auftrag, nur_versteckt) -> int:
    import ctypes
    from ctypes import wintypes as W
    u = ctypes.WinDLL("user32"); u.RegisterWindowMessageW.argtypes = [W.LPCWSTR]; u.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    if auftrag != "sperren": u.AllowSetForegroundWindow(0xFFFFFFFF)            # sonst blinkte das alte Fenster nur in der Taskleiste
    m = u.RegisterWindowMessageW(NACHRICHT)
    if auftrag == "kopiert":                                       # fragen und die Antwort abwarten: Das Fenster „Laufwerke“ kann das nicht, und zwei Hauptfenster sollen es nicht beide tun
        u.SendMessageTimeoutW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM, W.UINT, W.UINT, ctypes.POINTER(ctypes.c_size_t)]; r = ctypes.c_size_t()
        return int(any(u.SendMessageTimeoutW(h, m, AUFTRAEGE.index(auftrag), 0, 2, 3000, ctypes.byref(r)) and r.value == 1 for h in fenster()))
    return sum(bool(u.PostMessageW(h, m, AUFTRAEGE.index(auftrag), 0)) for h in fenster(nur_versteckt))


def _ordner() -> str:
    from tropfen.data.config import benutzer_dir
    o = os.environ.get("XDG_RUNTIME_DIR"); o = os.path.join(o, "tropfen") if o and os.path.isdir(o) else os.path.join(benutzer_dir(), "laeuft")
    os.makedirs(o, mode=0o700, exist_ok=True); return o


VERSTECKT, HAUPT = ".versteckt", ".haupt"                          # Dateien neben dem Socket: Das Hauptfenster läuft gerade unsichtbar weiter; es ist ein Hauptfenster


def _weg(p):
    for x in (p, p + VERSTECKT, p + HAUPT):
        try: os.remove(x)
        except OSError: pass


def _melden_unix(auftrag, nur_versteckt) -> int:
    n = 0
    for name in sorted(os.listdir(_ordner())):
        if not name.endswith(".sock"): continue
        p = os.path.join(_ordner(), name)
        if nur_versteckt and not os.path.exists(p + VERSTECKT) or auftrag == "kopiert" and (n or not os.path.exists(p + HAUPT)): continue
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
            s.setblocking(False)
            try: s.sendto(auftrag.encode(), p); n += 1
            except (ConnectionRefusedError, FileNotFoundError): _weg(p)      # von einem Tropfen, das abgestürzt ist
            except OSError: pass
    return n


def andere() -> bool:
    """Läuft außer diesem noch ein Tropfen-Programm (Hauptfenster oder „Laufwerke“)?"""
    if WIN: return len(fenster()) > 1
    for name in os.listdir(_ordner()):
        nr = name[:-5] if name.endswith(".sock") else ""
        if not nr.isdigit() or int(nr) == os.getpid(): continue
        try: os.kill(int(nr), 0); return True
        except (OSError, OverflowError): pass
    return False


# ---------------------------------------------------------------- Bescheid bekommen
class Ohr:
    """Linux und Mac: hört zu und legt Aufträge in post (queue.Queue)"""

    def __init__(self, post: queue.Queue, haupt: bool = False):
        self.post, self.pfad = post, os.path.join(_ordner(), f"{os.getpid()}.sock"); _weg(self.pfad)
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM); self.s.bind(self.pfad); os.chmod(self.pfad, 0o600)
        if haupt: open(self.pfad + HAUPT, "w").close()
        threading.Thread(target=self._hoeren, name="Tropfen-Ohr", daemon=True).start()

    def _hoeren(self):
        while True:
            try: t = self.s.recv(64)
            except OSError: return
            if t == b"ende": return
            if t.decode("ascii", "replace") in AUFTRAEGE: self.post.put(t.decode())

    def versteckt(self, an: bool):
        try: open(self.pfad + VERSTECKT, "w").close() if an else os.remove(self.pfad + VERSTECKT)
        except OSError: pass

    def ende(self):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s: s.sendto(b"ende", self.pfad)
        except OSError: pass
        _weg(self.pfad)


# ---------------------------------------------------------------- die Taste
class TastePortal:
    """Wayland: Das System vergibt die Tasten und fragt beim ersten Mal selbst nach (KDE, GNOME ab 48, Hyprland). tasten: {Auftrag: Kürzel}"""
    ORT, WEG, NAME = "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.GlobalShortcuts"

    def __init__(self, tasten: dict, post: queue.Queue):
        self.tasten, self.post, self.bus, self.zu, self.nr, self.antworten = tasten, post, None, False, 0, queue.Queue()
        threading.Thread(target=self._start, name="Tropfen-Taste", daemon=True).start()

    def _start(self):
        from tropfen.data import dbus
        from tropfen.i18n import t as _t
        try:
            self.bus = b = dbus.Bus(bei_signal=self._signal)
            for i, m in (("org.freedesktop.portal.Request", "Response"), (self.NAME, "Activated")):
                b.rufen("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "AddMatch", "s", [f"type='signal',sender='{self.ORT}',interface='{i}',member='{m}'"])
            try: b.rufen(self.ORT, self.WEG, "org.freedesktop.host.portal.Registry", "Register", "sa{sv}", ["tropfen", {}], 30)      # welches Programm hier fragt
            except OSError: pass                                   # ältere Systeme erkennen das selbst
            sitzung = self._frage("CreateSession", "a{sv}", [], {"session_handle_token": ("s", "tropfen")})["session_handle"]
            self._frage("BindShortcuts", "oa(sa{sv})sa{sv}", [sitzung, [(a, {"description": ("s", _t(WAS[a])), "preferred_trigger": ("s", TASTEN[t][4])}) for a, t in self.tasten.items() if t], ""], {})
        except Exception:
            if not self.zu: self.post.put("taste-geht-nicht")
            self.ende()

    def _frage(self, name, sig, werte, optionen) -> dict:
        """Portale antworten nicht gleich, sondern mit einem Signal an der Adresse, die der Ruf zurückgibt"""
        self.nr += 1; weg = self.bus.rufen(self.ORT, self.WEG, self.NAME, name, sig, [*werte, {**optionen, "handle_token": ("s", f"tropfen{self.nr}")}], 30)[0]
        while True:
            pfad, w = self.antworten.get(timeout=600)              # vielleicht steht gerade die Nachfrage des Systems offen
            if pfad is None or pfad == weg and w[0] != 0: raise OSError("abgelehnt")
            if pfad == weg: return w[1]

    def _signal(self, pfad, name, werte):
        if name == "Response" and len(werte) == 2: self.antworten.put((pfad, werte))
        elif name == "Activated" and len(werte) > 1 and werte[1] in self.tasten:
            if werte[1] == "sperren": melden()
            else: self.post.put(werte[1])

    def ende(self):
        self.zu = True; self.antworten.put((None, None))
        if self.bus is not None: self.bus.ende()                   # mit der Verbindung endet auch die Sitzung


class TasteHelfer:
    """X11 und Mac: startet das Hilfsprogramm (main_taste) und beendet es wieder – eins für jede Taste"""

    def __init__(self, taste: str, befehl: list, post: queue.Queue, auftrag: str = "sperren"):
        from tropfen.laufwerk.linux import umgebung
        self.p = subprocess.Popen(befehl + ["--taste-hoeren", taste, auftrag], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=umgebung() if getattr(sys, "frozen", False) else None, start_new_session=True)

        def lesen():
            z = self.p.stdout.readline().strip()
            if z != b"da": post.put(("taste-belegt:" if z == b"belegt" else "taste-geht-nicht:") + auftrag); return
            for z in self.p.stdout:                                # „sperren“ sagt das Hilfsprogramm gleich allen, alles andere nur hier
                if z.strip() == b"druck": post.put(auftrag)
        threading.Thread(target=lesen, name="Tropfen-Taste", daemon=True).start()

    def ende(self):
        try: self.p.stdin.close()                                  # das Hilfsprogramm endet, sobald niemand mehr da ist
        except OSError: pass
        try: self.p.wait(2)
        except subprocess.TimeoutExpired: self.p.kill()


def main_taste(taste: str, auftrag: str = "sperren") -> int:
    """Hilfsprogramm: belegt die Taste und meldet jeden Druck, bis das Hauptprogramm endet"""
    import ctypes, select
    if taste not in TASTEN or auftrag not in MIT_TASTE or TASTEN[taste][3 if MAC else 2] is None: return 2
    druck = melden if auftrag == "sperren" else lambda: print("druck", flush=True)
    if MAC: return _taste_mac(*TASTEN[taste][3], druck)
    mods, name = TASTEN[taste][2]
    try: x = ctypes.CDLL("libX11.so.6")
    except OSError: print("fehlt", flush=True); return 3
    Z, L, U = ctypes.c_void_p, ctypes.c_long, ctypes.c_ulong
    x.XOpenDisplay.argtypes, x.XOpenDisplay.restype = [ctypes.c_char_p], Z; x.XDefaultRootWindow.argtypes, x.XDefaultRootWindow.restype = [Z], U
    x.XStringToKeysym.argtypes, x.XStringToKeysym.restype = [ctypes.c_char_p], U; x.XKeysymToKeycode.argtypes, x.XKeysymToKeycode.restype = [Z, U], ctypes.c_ubyte
    x.XGrabKey.argtypes = [Z, ctypes.c_int, ctypes.c_uint, U, ctypes.c_int, ctypes.c_int, ctypes.c_int]; x.XSync.argtypes = [Z, ctypes.c_int]
    x.XPending.argtypes = x.XConnectionNumber.argtypes = [Z]; x.XNextEvent.argtypes = [Z, Z]
    d = x.XOpenDisplay(None)
    if not d: print("fehlt", flush=True); return 3
    belegt = []; melder = ctypes.CFUNCTYPE(ctypes.c_int, Z, Z)(lambda _d, _e: belegt.append(1) or 0); x.XSetErrorHandler.argtypes = [type(melder)]; x.XSetErrorHandler.restype = Z; x.XSetErrorHandler(melder)
    code, wurzel = x.XKeysymToKeycode(d, x.XStringToKeysym(name.encode())), x.XDefaultRootWindow(d)
    if not code: print("fehlt", flush=True); return 3
    for mehr in (0, 2, 16, 18): x.XGrabKey(d, code, mods | mehr, wurzel, 1, 1, 1)      # auch mit Feststelltaste und Num-Taste
    x.XSync(d, 0)
    if belegt: print("belegt", flush=True); return 4
    print("da", flush=True); ereignis, nr = (L * 24)(), x.XConnectionNumber(d)
    while True:
        while x.XPending(d):
            x.XNextEvent(d, ctypes.byref(ereignis))
            if ctypes.cast(ereignis, ctypes.POINTER(ctypes.c_int))[0] == 2: druck()                                  # KeyPress
        bereit, _w, _x = select.select([nr, 0], [], [])
        if 0 in bereit and not os.read(0, 64): return 0            # das Hauptprogramm ist zu Ende


def _taste_mac(mods: int, code: int, druck) -> int:
    """Wie main_taste, mit dem Tastendienst des Mac (Carbon). Läuft als eigenes Programm: Ginge hier etwas schief, liefe Tropfen selbst weiter"""
    import ctypes as c
    Z, N, U4 = c.c_void_p, c.c_int32, c.c_uint32
    class Nummer(c.Structure): _fields_ = [("wer", U4), ("nr", U4)]
    class Art(c.Structure): _fields_ = [("klasse", U4), ("art", U4)]
    MELDER = c.CFUNCTYPE(N, Z, Z, Z); h = c.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
    h.TransformProcessType.argtypes, h.TransformProcessType.restype = [c.POINTER(Nummer), U4], N; h.GetApplicationEventTarget.restype = Z
    h.InstallEventHandler.argtypes, h.InstallEventHandler.restype = [Z, MELDER, c.c_ulong, c.POINTER(Art), Z, Z], N
    h.RegisterEventHotKey.argtypes, h.RegisterEventHotKey.restype = [U4, U4, Nummer, Z, U4, c.POINTER(Z)], N; h.RunApplicationEventLoop.restype = None
    h.TransformProcessType(c.byref(Nummer(0, 2)), 4)               # ohne eigenes Symbol im Dock
    melder, ziel, griff = MELDER(lambda *_a: druck() and 0 or 0), h.GetApplicationEventTarget(), Z()
    if h.InstallEventHandler(ziel, melder, 1, c.byref(Art(0x6B657962, 5)), None, None): print("fehlt", flush=True); return 3      # „keyb“, Taste gedrückt
    r = h.RegisterEventHotKey(code, mods, Nummer(0x54726F70, 1), ziel, 0, c.byref(griff))
    if r: print("belegt" if r == -9878 else "fehlt", flush=True); return 4

    def bis():
        while os.read(0, 64): pass
        os._exit(0)                                                # das Hauptprogramm ist zu Ende
    threading.Thread(target=bis, daemon=True).start(); print("da", flush=True); h.RunApplicationEventLoop(); return 0
