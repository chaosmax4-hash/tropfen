"""Symbol neben der Uhr und die Tasten, die in jedem Programm gelten (3.9.7) – data/ueberall.py. Eine Klasse für alle Systeme: Ueberall(app, sperren, taten, menue).

   Unter Windows gehört beides einem unsichtbaren Fenster in einem eigenen Thread (Symbol, Menü und RegisterHotKey verlangen eine Nachrichtenschleife). Es legt
   seine Aufträge in eine Warteschlange; das Hauptprogramm holt sie ab. Startet der Explorer neu, setzt es das Symbol wieder ein."""
import os, queue, sys, threading
import tkinter as tk

from tropfen.data import ueberall as U
from tropfen.i18n import t as _t

TAKT, NOCHMAL = 120, 30000                                         # ms: so schnell ist überall gesperrt; Taste erneut versuchen
_ICO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tropfen.ico")


class _Windows(threading.Thread):
    """Unsichtbares Fenster mit Symbol, Menü und Taste. Alles hier läuft in diesem Thread; von außen nur einstellen(), text(), titel(), ende()."""
    LEISTE, STELLEN, ENDE = 0x8001, 0x8002, 0x8003                  # WM_APP + 1 …

    def __init__(self, post: queue.Queue, menue: list, kann: set):
        super().__init__(name="Tropfen-Leiste", daemon=True)
        self.post, self.menue, self.kann, self.soll, self.ist, self.tipp, self.hwnd, self.da, self.bereit = post, menue, kann, (False, {}), {}, "Tropfen", None, False, threading.Event()
        self.start(); self.bereit.wait(10)

    def _bibliotheken(self):
        import ctypes
        from ctypes import wintypes as W
        self.c, self.W = ctypes, W; self.u, self.s, self.k = (ctypes.WinDLL(x, use_last_error=True) for x in ("user32", "shell32", "kernel32"))
        LR, P = ctypes.c_ssize_t, ctypes.c_void_p; self.PROC = ctypes.WINFUNCTYPE(LR, W.HWND, W.UINT, W.WPARAM, W.LPARAM)

        class Klasse(ctypes.Structure): _fields_ = [("style", W.UINT), ("proc", self.PROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("inst", P), ("icon", P), ("cursor", P), ("grund", P), ("menue", W.LPCWSTR), ("name", W.LPCWSTR)]
        class Daten(ctypes.Structure): _fields_ = [("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT), ("uFlags", W.UINT), ("uCallbackMessage", W.UINT), ("hIcon", P), ("szTip", W.WCHAR * 128), ("dwState", W.DWORD),
            ("dwStateMask", W.DWORD), ("szInfo", W.WCHAR * 256), ("uVersion", W.UINT), ("szInfoTitle", W.WCHAR * 64), ("dwInfoFlags", W.DWORD), ("guidItem", ctypes.c_ubyte * 16), ("hBalloonIcon", P)]
        self.Klasse, self.Daten, u = Klasse, Daten, self.u
        for f, a, r in ((u.DefWindowProcW, [W.HWND, W.UINT, W.WPARAM, W.LPARAM], LR), (u.CreateWindowExW, [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD] + [ctypes.c_int] * 4 + [W.HWND, P, P, P], W.HWND), (u.PostMessageW, [W.HWND, W.UINT, W.WPARAM, W.LPARAM], W.BOOL),
                        (u.RegisterHotKey, [W.HWND, ctypes.c_int, W.UINT, W.UINT], W.BOOL), (u.UnregisterHotKey, [W.HWND, ctypes.c_int], W.BOOL), (u.LoadImageW, [P, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT], P),
                        (self.s.Shell_NotifyIconW, [W.DWORD, ctypes.POINTER(Daten)], W.BOOL), (u.CreatePopupMenu, [], P), (u.AppendMenuW, [P, W.UINT, ctypes.c_size_t, W.LPCWSTR], W.BOOL), (u.SetMenuDefaultItem, [P, W.UINT, W.UINT], W.BOOL),
                        (u.TrackPopupMenu, [P, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, P], W.UINT), (u.DestroyMenu, [P], W.BOOL), (u.SetForegroundWindow, [W.HWND], W.BOOL), (u.SetWindowTextW, [W.HWND, W.LPCWSTR], W.BOOL),
                        (u.GetMessageW, [ctypes.POINTER(W.MSG), W.HWND, W.UINT, W.UINT], W.BOOL), (u.DestroyWindow, [W.HWND], W.BOOL), (u.DestroyIcon, [P], W.BOOL), (u.RegisterWindowMessageW, [W.LPCWSTR], W.UINT), (u.GetCursorPos, [ctypes.POINTER(W.POINT)], W.BOOL),
                        (self.k.GetModuleHandleW, [W.LPCWSTR], P), (u.UnregisterClassW, [W.LPCWSTR, P], W.BOOL), (u.RegisterClassW, [ctypes.POINTER(Klasse)], W.ATOM)): f.argtypes, f.restype = a, r

    def run(self):
        try:
            self._bibliotheken(); c, W, u = self.c, self.W, self.u; self._proc, inst, name = self.PROC(self._nachricht), self.k.GetModuleHandleW(None), f"{U.TITEL}-{os.getpid()}-{id(self)}"
            k = self.Klasse(proc=self._proc, inst=inst, name=name); u.RegisterClassW(c.byref(k)); self.auftrag, self.neu = u.RegisterWindowMessageW(U.NACHRICHT), u.RegisterWindowMessageW("TaskbarCreated")
            self.hwnd = u.CreateWindowExW(0x80, name, U.TITEL, 0x80000000, 0, 0, 0, 0, None, None, inst, None)
            try:                                                   # auch das Fenster „Laufwerke“ (mit Administratorrechten) soll es hören, wenn ein gewöhnliches Programm ruft
                f = u.ChangeWindowMessageFilterEx; f.argtypes = [W.HWND, W.UINT, W.DWORD, c.c_void_p]
                for m in (self.auftrag, self.neu): f(self.hwnd, m, 1, None)
            except AttributeError: pass
            n = u.GetSystemMetrics(49); self.bild = u.LoadImageW(None, _ICO, 1, n, n, 0x10)
        finally: self.bereit.set()
        m = W.MSG()
        while self.hwnd and u.GetMessageW(c.byref(m), None, 0, 0) > 0: u.TranslateMessage(c.byref(m)); u.DispatchMessageW(c.byref(m))
        if self.bild: u.DestroyIcon(self.bild)
        u.UnregisterClassW(name, inst)

    def _nachricht(self, h, msg, w, l):
        try:
            if msg == self.auftrag:
                if w < len(U.AUFTRAEGE) and U.AUFTRAEGE[w] in self.kann: self.post.put(U.AUFTRAEGE[w]); return 1
            elif msg == self.LEISTE:
                was = l & 0xFFFF
                if was in (0x400, 0x401): self.post.put("zeigen")                       # Klick oder Eingabetaste auf dem Symbol
                elif was == 0x7B: self._menue(self.c.c_short(w & 0xFFFF).value, self.c.c_short(w >> 16 & 0xFFFF).value)
            elif msg == self.STELLEN: self._stellen()
            elif msg == 0x312:                                                          # WM_HOTKEY: gleich hier; „sperren“ auch allen anderen sagen
                self.post.put(U.MIT_TASTE[w - 1])
                if w == 1: U.melden()
            elif msg == self.neu: self.da = False; self._symbol()                       # der Explorer ist neu gestartet
            elif msg == self.ENDE: self._weg(); self.u.DestroyWindow(h)
            elif msg == 2: self.u.PostQuitMessage(0)
            else: return self.u.DefWindowProcW(h, msg, w, l)
        except Exception: pass                                     # darf die Nachrichtenschleife nie beenden
        return 0

    def _daten(self):
        d = self.Daten(); d.cbSize, d.hWnd, d.uID, d.uFlags, d.uCallbackMessage, d.hIcon, d.szTip, d.uVersion = self.c.sizeof(d), self.hwnd, 1, 0x87, self.LEISTE, self.bild, self.tipp[:127], 4
        return d

    def _symbol(self):
        d, s = self._daten(), self.s
        if not self.soll[0]: self._weg(); return
        if self.da: s.Shell_NotifyIconW(1, self.c.byref(d)); return
        self.da = bool(s.Shell_NotifyIconW(0, self.c.byref(d)))
        if self.da: s.Shell_NotifyIconW(4, self.c.byref(d))         # Verhalten wie seit Windows Vista: auch mit der Tastatur bedienbar

    def _weg(self):
        if self.da: self.s.Shell_NotifyIconW(2, self.c.byref(self._daten())); self.da = False

    def _stellen(self):
        self._symbol(); neu = {n: (a, self.soll[1].get(a, "")) for n, a in enumerate(U.MIT_TASTE, 1) if self.soll[1].get(a, "") != self.ist.get(a, "")}
        for n, (a, _x) in neu.items():                             # erst alle freigeben: Vielleicht sind nur zwei vertauscht
            if self.ist.pop(a, ""): self.u.UnregisterHotKey(self.hwnd, n)
        for n, (a, taste) in neu.items():
            if not taste: continue
            mods, vk = U.TASTEN[taste][1]
            if self.u.RegisterHotKey(self.hwnd, n, mods | 0x4000, vk): self.ist[a] = taste
            else: self.post.put(":".join(("taste-belegt", a)))

    def _menue(self, x, y):
        u = self.u; m, texte = u.CreatePopupMenu(), self.menue[:]
        for i, (_auftrag, text) in enumerate(texte, 1):
            if text: u.AppendMenuW(m, 0, i, text)
            else: u.AppendMenuW(m, 0x800, 0, None)
        u.SetMenuDefaultItem(m, 1, 0); u.SetForegroundWindow(self.hwnd)                 # sonst bliebe das Menü offen, wenn man daneben klickt
        n = u.TrackPopupMenu(m, 0x182, x, y, 0, self.hwnd, None); u.PostMessageW(self.hwnd, 0, 0, 0); u.DestroyMenu(m)
        if n: self.post.put(texte[n - 1][0])

    # ---- von außen
    def _sagen(self, m):
        if self.hwnd: self.u.PostMessageW(self.hwnd, m, 0, 0)

    def einstellen(self, symbol: bool, tasten: dict): self.soll = (symbol, tasten); self._sagen(self.STELLEN)
    def nochmal(self, auftrag: str): pass                           # _stellen versucht es ohnehin noch einmal, solange die Taste nicht belegt ist
    def text(self, tipp: str):
        if tipp != self.tipp: self.tipp = tipp; self._sagen(self.STELLEN)
    def versteckt(self, an: bool):
        if self.hwnd: self.u.SetWindowTextW(self.hwnd, U.TITEL + ("|versteckt" if an else ""))
    def ende(self): self._sagen(self.ENDE); self.join(3)


class _Unix:
    """Linux und Mac: ein Socket, dazu die Tasten und unter Linux das Symbol (gui/leistelinux.py). Auf dem Mac ist das Symbol im Dock immer da"""

    def __init__(self, post, menue, kann):
        self.post, self.menue, self.tasten, self.ist, self.symbol, self.soll, self.tipp, self.schloss = post, menue, {}, {}, None, False, "Tropfen", threading.Lock()
        self.ohr = U.Ohr(post, haupt="kopiert" in kann)

    @property
    def da(self) -> bool: return U.MAC or self.symbol is not None and self.symbol.da

    def einstellen(self, symbol, tasten):
        if symbol != self.soll: self.soll = symbol; threading.Thread(target=self._symbol_stellen, name="Tropfen-Leiste", daemon=True).start()       # der Bus kann auf sich warten lassen
        neu = {a: tasten.get(a, "") for a in U.MIT_TASTE if tasten.get(a, "") != self.ist.get(a, "")}
        if not neu: return
        if U.wayland():                                            # dort gibt es nur eine Anmeldung für alle
            if "" in self.tasten: self.tasten.pop("").ende()
            self.ist = dict(tasten)
            if any(tasten.values()): self.tasten[""] = U.TastePortal(dict(tasten), self.post)
            return
        for a in neu:                                              # erst alle freigeben: Vielleicht sind nur zwei vertauscht
            if a in self.tasten: self.tasten.pop(a).ende()
        for a, taste in neu.items():
            self.ist[a] = taste
            if taste:
                from tropfen.gui.posixshell import launch_command
                self.tasten[a] = U.TasteHelfer(taste, [sys.executable] if getattr(sys, "frozen", False) else launch_command(), self.post, a)

    def _symbol_stellen(self):
        with self.schloss:
            if self.symbol is not None and not self.soll: self.symbol.ende(); self.symbol = None
            elif self.symbol is None and self.soll:
                try:
                    from tropfen.gui import leistelinux
                    self.symbol = leistelinux.Symbol(self.post, self.menue, self.tipp)
                except Exception: self.symbol = None               # kein Bus: dann eben ohne

    def nochmal(self, auftrag):                                    # die Taste war nicht zu haben: Das nächste einstellen() versucht es wieder
        if auftrag: self.ist.pop(auftrag, None)
        else: self.ist = {}
    def text(self, tipp):
        self.tipp = tipp
        if self.symbol is not None: self.symbol.text(tipp)
    def versteckt(self, an): self.ohr.versteckt(an)
    def ende(self):
        self.einstellen(False, {})
        with self.schloss: pass
        self._symbol_stellen(); self.ohr.ende()


class Ueberall:
    """sperren(): alles in diesem Programm zumachen · taten: {Auftrag: Funktion} · menue: [(Auftrag, Aufschrift), …] für das Symbol, ("", "") = Strich"""

    def __init__(self, app, sperren, taten: dict = None, menue: list = None, melden=None):
        self.app, self.taten, self.melden, self.post, self.offen, self.wunsch = app, dict(taten or {}, sperren=sperren), melden or (lambda *_a: None), queue.Queue(), True, (False, {})
        try: self.teil = (_Windows if U.WIN else _Unix)(self.post, [(a, _t(x)) for a, x in menue or []], set(self.taten))
        except Exception: self.teil = None                         # dann eben ohne: Tropfen selbst läuft
        self.nr = app.after(TAKT, self._holen)

    @property
    def symbol_da(self) -> bool: return bool(getattr(self.teil, "da", False))

    def _holen(self):
        if not self.offen: return
        try:
            while True:
                a, _x, welche = self.post.get_nowait().partition(":")
                if a.startswith("taste-") and self.teil is not None: self.teil.nochmal(welche)
                if a == "taste-belegt":
                    if U.andere(): self.app.after(NOCHMAL, self._nochmal)               # hat das andere Tropfen-Fenster: Es sagt allen Bescheid. Endet es, übernimmt dieses
                    else: self.melden("Diese Taste benutzt schon ein anderes Programm. Bitte wähle eine andere.")
                elif a == "taste-geht-nicht": self.melden("Diese Taste lässt sich hier nicht belegen.")
                elif a in self.taten: self.taten[a]()
        except queue.Empty: pass
        except tk.TclError: return
        try: self.nr = self.app.after(TAKT, self._holen)
        except tk.TclError: pass

    def einstellen(self, symbol: bool, taste: str, kopiert: str = ""):
        """taste: sperrt alles · kopiert: liest oder verschlüsselt den kopierten Text"""
        self.wunsch = (bool(symbol) and (U.WIN or U.LINUX), {"sperren": taste if taste in U.tasten() else "", "kopiert": kopiert if kopiert in U.tasten() and kopiert != taste else ""})
        if self.teil is not None: self.teil.einstellen(*self.wunsch)

    def _nochmal(self):
        if self.offen and any(self.wunsch[1].values()): self.einstellen(self.wunsch[0], *self.wunsch[1].values())

    def text(self, tipp: str):
        if self.teil is not None: self.teil.text(_t(tipp))

    def versteckt(self, an: bool):
        if self.teil is not None: self.teil.versteckt(an)

    def ende(self):
        self.offen = False
        try: self.app.after_cancel(self.nr)
        except (tk.TclError, ValueError): pass
        if self.teil is not None: self.teil.ende(); self.teil = None
