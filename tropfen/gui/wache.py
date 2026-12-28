"""Oberfläche: Tropfen sperren und Fenster mit Schlüsseln vor Bildschirmfotos schützen (3.9.7).

   Sperren (Knopf oben rechts, Strg + L, nach einer Zeit ohne Eingabe, mit dem Bildschirm): Über das Hauptfenster kommt ein Sperrbild, alle anderen
   Fenster von Tropfen verschwinden, die gespeicherten Schlüsselbunde sind wieder zu, die Schlüsselfelder und die Zwischenablage leer. Wer mag,
   sperrt damit auch alle Tropfen-Laufwerke. Text, an dem man gerade schreibt, bleibt erhalten – er ist nur verdeckt.
   Ein Passwort verlangt das Entsperren, wenn unter „Schützen…“ eins gesetzt ist; ohne Passwort ist es nur ein Sichtschutz (das sagt Tropfen auch).

   Bildschirmfotos: Windows lässt ein Fenster aus Fotos, Aufnahmen und Übertragungen (Discord, OBS …) heraus, Android die ganze App. Linux, macOS
   und Browser bieten Programmen dafür nichts an."""
import sys, threading, time
import tkinter as tk
from tkinter import ttk

from tropfen.data import bildschirm, tresor
from tropfen.gui import ablage, bausteine as B, mass, theme, tresordlg

NACH = {0: "nie", 2: "nach 2 Minuten", 5: "nach 5 Minuten", 10: "nach 10 Minuten", 30: "nach 30 Minuten", 60: "nach 1 Stunde"}
TAKT, SCHLAF = 2000, 60                         # ms zwischen zwei Blicken; so viele Sekunden fehlen: der Rechner hat geschlafen


class Wache:
    def __init__(self, app):
        self.app, self.zu, self.bild = app, False, None
        self._eingabe = self._blick = time.time()
        self._fenster, self._bund, self._gesperrt, self._fragt = [], "", None, False
        self._danach = []                                          # was gesperrt nicht ging und nach dem Entsperren weitergeht
        for ereignis in ("<KeyPress>", "<ButtonPress>", "<Motion>", "<MouseWheel>"):
            try: app.bind_all(ereignis, self._da, add="+")
            except tk.TclError: pass
        try: app.bind_all("<FocusIn>", self._fokus, add="+")
        except tk.TclError: pass
        if mass.web():
            from tkweb.core import RT
            RT.on_weg = self.weg                                   # das Handy meldet, dass man die App verlassen hat
        app.after(TAKT, self._takt)

    def _da(self, _e=None):
        self._eingabe = time.time()

    def _beschaeftigt(self) -> bool:
        """Läuft gerade etwas, bei dem niemand etwas eingibt? Dann zählt die Zeit nicht."""
        a = self.app
        return bool(a._busy_flag and not (a._job and a._job.pausiert) or (a._live is not None and a._live.running()))

    def _takt(self):
        a, jetzt = self.app, time.time()
        try:
            geschlafen, self._blick = jetzt - self._blick > SCHLAF, jetzt
            if self._beschaeftigt(): self._eingabe = jetzt
            nach, mit = a._config.get("sperren_nach", 0), a._config.get("sperren_bildschirm", False)
            if self.zu: pass
            elif nach and jetzt - max(self._eingabe, self._seite()) > 60 * nach: self.sperren("Es kam längere Zeit keine Eingabe.")
            elif mit and not mass.web():
                if geschlafen: self.sperren("Der Rechner war im Ruhezustand.")
                elif self._gesperrt: self.sperren("Der Bildschirm wurde gesperrt.")
                self._nachsehen()
        except tk.TclError: return                                 # Fenster ist zu
        a.after(TAKT, self._takt)

    def _seite(self) -> float:
        """Handy: Wann hat die Seite zuletzt etwas gemeldet (Tippen, Rollen)?"""
        if not mass.web(): return 0.0
        from tkweb.core import RT
        return getattr(RT, "zuletzt", 0.0)

    def _nachsehen(self):
        """Ist der Bildschirm gesperrt? Im Hintergrund, denn unter Linux und macOS startet das kleine Hilfsprogramme."""
        if self._fragt: return
        self._fragt = True

        def lauf():
            try: self._gesperrt = bildschirm.gesperrt()
            finally: self._fragt = False
        threading.Thread(target=lauf, name="Tropfen-Bildschirm", daemon=True).start()

    def weg(self):
        """Handy: Die App ist nicht mehr vorn."""
        if self.app._config.get("sperren_bildschirm", False) and not self.zu and not self._beschaeftigt():
            self.sperren("Du hast Tropfen verlassen.")

    def _fokus(self, e):
        """Gesperrt: Die Eingabemarke bleibt auf „Entsperren“ – sonst käme man mit der Tabulatortaste in ein verdecktes Textfeld und könnte
           daraus kopieren."""
        if not self.zu or self.bild is None: return
        try:
            w = e.widget
            if w.winfo_toplevel() is self.app and w is not self.app and not str(w).startswith(str(self.bild)): self.knopf.focus_set()
        except (AttributeError, KeyError, tk.TclError): pass

    # ---- sperren und entsperren
    def sperren(self, grund: str = ""):
        a = self.app
        if self.zu: return
        self.zu, self._gesperrt = True, None
        ablage.leeren()
        try: offen = tresor.zustand(a._auto_dir) == "offen"
        except ValueError: offen = False
        self._bund = a._bund_name()
        if offen:
            tresor.sperren(a._auto_dir, grund)
            if self._bund:                                         # nur Gespeichertes: Eigene, nicht gespeicherte Schlüssel wären sonst verloren
                a._bund_pw = None; a._schluessel_setzen("", "", "", "")
        if a._config.get("sperren_laufwerke", True):
            from tropfen.gui import inhaltdlg
            self._laufwerke(); inhaltdlg.alle_zu(a)                  # auch die Laufwerk-Dateien, die Tropfen selbst zeigt
        self._verstecken()
        self._bild(grund, offen)

    def _verstecken(self):
        for t in self.app.winfo_children():
            if not isinstance(t, tk.Toplevel): continue
            try:
                if t.state() == "withdrawn": continue
                if t.grab_status(): B._schliessen(t); continue     # wartet auf eine Antwort: wie „Abbrechen“
                t.withdraw(); self._fenster.append(t)
            except (tk.TclError, AttributeError): pass

    def _bild(self, grund: str, offen: bool):
        a = self.app
        b = self.bild = ttk.Frame(a); b.place(x=0, y=0, relwidth=1, relheight=1)
        f = ttk.Frame(b, padding=16); f.place(relx=0.5, rely=0.4, anchor="center", width=max(mass.px(280), min(mass.px(520), a.winfo_width() - mass.px(32))))
        B.text(f, "Tropfen ist gesperrt", art="gross").pack(fill="x", pady=(0, 6))
        if grund: B.text(f, grund, "mut").pack(fill="x", pady=(0, 6))
        B.text(f, "Deine Texte und Schlüssel sind verdeckt." if offen and self._passwort() else
               "Deine Texte und Schlüssel sind verdeckt. Ohne Passwort kann hier jeder entsperren – ein Passwort setzt du unter „Schlüssel → "
               "Schützen…“.").pack(fill="x", pady=(0, 14))
        k = B.knopfzeile(f, ("Entsperren", self.entsperren, "haupt"), pady=(0, 0))["Entsperren"]
        self.knopf = k; b.lift(); k.focus_set(); k.bind("<Return>", lambda e: (self.entsperren(), "break")[1])

    def _passwort(self) -> bool:
        try: return "passwort" in tresor.arten(self.app._auto_dir)
        except ValueError: return False

    def _laufwerke(self):
        """Alle Tropfen-Laufwerke sperren: Das Fenster „Laufwerke“ läuft als eigenes Programm und holt sich den Auftrag. True = es läuft eins."""
        if not self.app._laufwerke_da(): return False
        from tropfen.gui import laufwerke
        try:
            if laufwerke.laeuft_schon(): laufwerke.auftrag_geben("alle-sperren"); return True
        except (OSError, tk.TclError): pass
        return False

    def spaeter(self, fn) -> bool:
        """Gesperrt? Dann fn() erst nach dem Entsperren (True). Offen: nichts tun (False)."""
        if self.zu: self._danach.append(fn)
        return self.zu

    def entsperren(self):
        a = self.app
        try: zu = tresor.zustand(a._auto_dir) == "zu"
        except ValueError: zu = False
        if not zu: self._auf()
        elif self._passwort(): tresordlg.OeffnenDialog(a, a._auto_dir, self._auf)
        else: tresordlg._bg(a, lambda: tresor.oeffnen_konto(a._auto_dir), lambda ok, _e: self._auf() if ok else tresordlg.OeffnenDialog(a, a._auto_dir, self._auf))

    def _auf(self):
        a = self.app
        if not self.zu: return
        self.zu = False; self._da()
        if self.bild is not None: self.bild.destroy(); self.bild = None
        for t in self._fenster:
            try: t.deiconify()
            except tk.TclError: pass
        self._fenster = []
        a.kontakte_refresh(select=self._bund)
        if self._bund: a.kontakt_use()
        a._set_status("Entsperrt.", "ok")
        weiter, self._danach = self._danach, []
        for fn in weiter: a.after(50, fn)


# ---------------------------------------------------------------- Bildschirmfotos
def foto_schutz_da() -> bool:
    if mass.web():
        from tkweb.core import RT
        return hasattr(RT.platform, "kein_foto")
    return sys.platform.startswith("win")


def kein_foto(fenster, an: bool = True):
    """Fenster auf Bildschirmfotos und in Übertragungen unsichtbar machen (an) oder wieder zeigen. Geht es hier nicht, passiert nichts."""
    if mass.web():
        from tkweb.core import RT
        if not hasattr(RT.platform, "kein_foto"): return
        name = str(fenster); RT.platform.kein_foto(name, an)
        if an: fenster.bind("<Destroy>", lambda _e: RT.platform.fenster_weg(name), add="+")
        return
    if not sys.platform.startswith("win") or not B.echt(): return
    fenster._ohne_foto = _affinitaet(fenster, an)
    uhr = getattr(fenster, "_foto_uhr", None)
    if uhr is not None: fenster.after_cancel(uhr)
    fenster._foto_uhr = fenster.after(1000, lambda: _nachsehen(fenster)) if an else None


def _user32():
    import ctypes
    from ctypes import wintypes as W
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.SetWindowDisplayAffinity.argtypes, u.GetWindowDisplayAffinity.argtypes = [W.HWND, W.DWORD], [W.HWND, ctypes.POINTER(W.DWORD)]
    return u


def _rahmen(fenster) -> int:
    """Das Windows-Fenster mit dem Rahmen. Es gibt es erst, wenn das Fenster zum ersten Mal gezeigt wurde, und Tk legt es manchmal neu an."""
    try: return int(fenster.wm_frame(), 16)
    except (tk.TclError, ValueError): return 0


def _affinitaet(fenster, an: bool) -> int:
    h, u = _rahmen(fenster), _user32()
    # 0x11 = fehlt ganz auf dem Bild (ab Windows 10, Mai 2020), 1 = schwarze Fläche (alle)
    if not u.SetWindowDisplayAffinity(h, 0x11 if an else 0) and an: u.SetWindowDisplayAffinity(h, 1)
    return h


def _nachsehen(fenster):
    """Hat Tk den Rahmen neu angelegt (andere Fenster-Art), wären Schutz und Farbe der Titelleiste weg: jede Sekunde nachsehen, solange er gelten soll."""
    try:
        if _rahmen(fenster) != fenster._ohne_foto: fenster._ohne_foto = _affinitaet(fenster, True); theme.titelleiste(fenster)
        fenster._foto_uhr = fenster.after(1000, lambda: _nachsehen(fenster))
    except tk.TclError: pass                                       # Fenster ist zu


def foto_stand(fenster) -> int:
    """Was Windows zu diesem Fenster sagt: 0 = auf Bildschirmfotos zu sehen, 1 = schwarz, 0x11 = fehlt, -1 = weiß es nicht."""
    if mass.web() or not sys.platform.startswith("win"): return -1
    import ctypes
    n = ctypes.c_ulong(0)
    return n.value if _user32().GetWindowDisplayAffinity(_rahmen(fenster), ctypes.byref(n)) else -1
