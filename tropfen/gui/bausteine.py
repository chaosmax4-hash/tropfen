"""Bausteine für alle Fenster (3.9.7): Zeilen, die umbrechen, Texte, die sich der Breite anpassen, Karten, Reiter, Dialoge.

Damit wird nichts mehr abgeschnitten – egal wie lang die Übersetzung, wie groß die Schrift oder wie schmal das Fenster ist.
Auf Android (tkweb) bricht die Seite selbst um; dort werden daraus einfache Rahmen."""
import os, re, subprocess, sys, time

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError:                                    # nur mit GUI benutzt
    tk = ttk = filedialog = messagebox = None

from tropfen.gui import mass, theme
from tropfen.gui.mass import px
from tropfen.i18n import t as _t


def echt() -> bool:
    """Echtes Tk (PC) – nicht Android und nicht der Nachbau der Prüfungen."""
    return tk is not None and hasattr(tk, "Misc") and not mass.web()


_Rahmen = ttk.Frame if ttk is not None else object


class Fluss(_Rahmen):
    """Zeile aus Knöpfen, Feldern und Texten, die in die nächste Zeile umbricht, wenn der Platz nicht reicht.
       f = Fluss(eltern); f.pack(fill="x"); knopf = f.dazu(ttk.Button(f, …))
       dazu(…, mit=True): bleibt beim nächsten Teil (Beschriftung und Feld werden nie getrennt) · dehnen=True: bekommt den übrigen
       Platz · rechts=True: ab hier rechtsbündig · weg()/zeigen(): aus- und einblenden."""

    def __init__(self, eltern, luecke=8, zeile=6, wunsch=420, **kw):
        super().__init__(eltern, **kw)
        self._teile, self._luecke, self._zeile, self._wunsch = [], luecke, zeile, wunsch
        self._b, self._geplant, self._fluss = 0, None, echt()
        if self._fluss: self.bind("<Configure>", self._breite)

    def dazu(self, w, links=None, dehnen=False, rechts=False, mit=False):
        t = {"w": w, "l": self._luecke if links is None else links, "d": dehnen, "r": rechts, "m": mit, "da": True}
        self._teile.append(t)
        if self._fluss:
            w.bind("<Configure>", lambda e: self._planen(), add="+")
            self._planen()
        else: self._packen(t)
        return w

    def _packen(self, t, vor=None):
        """Android und Prüfungen: gewöhnlich nebeneinander. Auf Android macht tk.css (.k-Fluss) die Abstände und hält mit=True zusammen."""
        kw = dict(side="right" if t["r"] else "left")
        if mass.web(): kw["mit"] = t["m"]
        elif t is not self._teile[0]: kw["padx"] = (t["l"], 0)
        if t["d"]: kw.update(fill="x", expand=True)
        if vor is not None: kw["before"] = vor
        t["w"].pack(**kw)

    def weg(self, w): self._sichtbar(w, False)
    def zeigen(self, w): self._sichtbar(w, True)

    def _sichtbar(self, w, an: bool):
        for i, t in enumerate(self._teile):
            if t["w"] is not w or t["da"] == an: continue
            t["da"] = an
            if self._fluss:
                if not an: w.place_forget()
                self._planen()
            elif an: self._packen(t, next((n["w"] for n in self._teile[i + 1:] if n["da"]), None))
            else: w.pack_forget()

    def _breite(self, e):
        if e.width != self._b:
            self._b = e.width; self._ordnen()

    def _planen(self):
        if self._geplant is None:
            try: self._geplant = self.after_idle(self._ordnen)
            except tk.TclError: pass

    def _ordnen(self):
        self._geplant = None
        try:
            da = [t for t in self._teile if t["da"]]
            masse = [(t["w"].winfo_reqwidth(), t["w"].winfo_reqheight()) for t in da]
            luecken = [0] + [px(t["l"]) for t in da[1:]]
            natur = sum(b for b, _h in masse) + sum(luecken)
            breite = self._b if self._b > 1 else max(natur, 1)
            zeilen, z, x = [], [], 0
            for i, (t, (b, h), l) in enumerate(zip(da, masse, luecken)):
                if z and not (i and da[i - 1]["m"]):               # Anfang einer Gruppe: passt sie als Ganzes noch hierher?
                    j, gruppe = i, l + b
                    while da[j]["m"] and j + 1 < len(da): j += 1; gruppe += luecken[j] + masse[j][0]
                    if x + gruppe > breite: zeilen.append((z, x)); z, x, l = [], 0, 0
                z.append((t, x + l, b, h)); x += l + b
            if z: zeilen.append((z, x))
            y = 0
            for i, (z, ende) in enumerate(zeilen):
                hoch, rest, schieb = max(h for *_a, h in z), max(0, breite - ende), 0
                for t, x, b, h in z:
                    if t["r"] and rest: schieb, rest = schieb + rest, 0
                    mehr = rest if t["d"] else 0
                    ort = dict(x=x + schieb, y=y + (hoch - h) // 2)
                    platz = max(px(40), breite - x - schieb)       # sehr schmal: das Feld wird kürzer statt abgeschnitten
                    ort["width"] = min(b + mehr, platz) if mehr or b > platz else ""
                    if t.get("ort") != ort or not t["w"].winfo_ismapped(): t["w"].place(**ort); t["ort"] = ort
                    if mehr: schieb, rest = schieb + mehr, 0
                y += hoch + (px(self._zeile) if i < len(zeilen) - 1 else 0)
            soll = (max([min(natur, px(self._wunsch))] + [b for b, _h in masse]) if masse else 1, max(1, y))
            if soll != getattr(self, "_soll", None):
                self._soll = soll; self.configure(width=soll[0], height=soll[1])
        except tk.TclError:                                        # Fenster geht gerade zu
            pass


def umbruch(label, abzug: int = 6):
    """Text bricht immer an der wirklichen Breite um. Der Text muss mit fill="x" (bzw. sticky="we") eingesetzt sein."""
    if echt():
        def neu(e):
            if e.width > px(60) and abs(getattr(label, "_tropfen_b", 0) - e.width) > 1:
                label._tropfen_b = e.width
                label.configure(wraplength=str(max(px(60), e.width - abzug)))
        label.bind("<Configure>", neu, add="+")
    return label


def gleich_breit(namen):
    """Beschriftungen untereinander gleich breit machen, damit die Felder dahinter bündig stehen – auch nach einer anderen Schriftgröße."""
    if not echt(): return

    def neu():
        for n in namen: n.configure(padding="0")
        breiten = [n.winfo_reqwidth() for n in namen]
        for n, b in zip(namen, breiten): n.configure(padding=f"0 0 {max(breiten) - b} 0")      # (Text: schon echte Pixel)
    neu(); namen[0].bind("<<ThemeChanged>>", lambda e: namen[0].after_idle(neu), add="+")


def text(eltern, text="", rolle="", art=None, breite=560, **kw):
    """Umbrechender Text; rolle = Farbe nach Namen („mut“, „ok“ …), art = Schrift nach Namen."""
    if art: kw["font"] = theme.schrift(art)
    if text: kw["text"] = text
    return umbruch(ttk.Label(eltern, justify="left", anchor="w", wraplength=breite, foreground=theme.farbe(rolle), **kw))


def hinweis(eltern, text="", **kw):
    """Erklärung in gedämpfter Farbe, direkt eingesetzt."""
    pack = {k: kw.pop(k) for k in ("padx", "pady") if k in kw}
    l = globals()["text"](eltern, text, "mut", **kw)
    l.pack(fill="x", **pack)
    return l


def meldung(eltern, var, rolle="", pady=(4, 0), **kw):
    """Textzeile zu einer Variablen, die nur dann Platz braucht, wenn etwas darin steht. Rückgabe: der Text (Label)."""
    halter = ttk.Frame(eltern); halter.pack(fill="x")
    l = globals()["text"](halter, textvariable=var, rolle=rolle, **kw)

    def zeigen(*_a):
        an = bool(var.get())
        if an == getattr(l, "_da", None): return
        l._da = an
        if an: l.pack(fill="x", pady=pady)
        else: l.pack_forget(); leer(halter)
    var.trace_add("write", zeigen); zeigen()
    return l


class Ansicht:
    """Einfache Ansicht (3.9.7, Grok 87): Angemeldete Teile verschwinden, solange sie an ist – außer, sie sind gerade in Gebrauch (aktiv() sagt ja):
       Was gilt, muss man auch sehen. Umgeschaltet wird sofort, ohne Neustart; jedes Teil kommt genau an seine Stelle zurück."""

    def __init__(self, an: bool = False): self.an, self._teile, self._folge = an, [], {}

    def nur_alles(self, *teile, zeile=None, aktiv=None):
        """zeile: Die Teile stecken in diesem Fluss (sonst sind sie einzeln gepackt). Rückgabe: das erste Teil"""
        self._teile += [dict(w=w, zeile=zeile, zeigen=lambda: not self.an or bool(aktiv and aktiv()), info=None) for w in teile]; return teile[0]

    def nur_einfach(self, w): self._teile.append(dict(w=w, zeile=None, zeigen=lambda: self.an, info=None)); return w

    def versteckt(self, w) -> bool: return any(t["w"] is w and not t["zeigen"]() for t in self._teile)

    def setzen(self, an: bool = None):
        """Neu entscheiden, was zu sehen ist (nach dem Umschalten und bevor eine Seite aufgeht)"""
        if an is not None: self.an = an
        for t in self._teile:                                      # die Reihenfolge der Geschwister, solange noch alle da sind
            if t["zeile"] is None and t["w"].master not in self._folge: self._folge[t["w"].master] = t["w"].master.pack_slaves()
        for t in self._teile:
            w, da = t["w"], t["zeigen"]()
            if t["zeile"] is not None: (t["zeile"].zeigen if da else t["zeile"].weg)(w)
            elif da and t["info"] is not None:
                folge = self._folge[w.master]; gepackt = w.master.pack_slaves(); danach = next((x for x in folge[folge.index(w) + 1:] if x in gepackt), None)
                w.pack(**t["info"], **({"before": danach} if danach is not None else {})); t["info"] = None
            elif not da and t["info"] is None:
                i = w.pack_info(); t["info"] = {k: i[k] for k in ("side", "fill", "expand", "padx", "pady", "anchor")}; w.pack_forget()


def karte(eltern, titel: str, pady=(0, 12), **kw):
    """Rahmen mit Überschrift, direkt eingesetzt."""
    k = ttk.LabelFrame(eltern, text=titel, **kw)
    k.pack(fill="x", pady=pady)
    return k


def roller(oben, app=None, polster=0):
    """Scrollbarer Inhalt (Leiste nur, wenn etwas zu rollen ist). Rückgabe: (Rahmen für den Inhalt, Zeichenfläche)."""
    leinwand = tk.Canvas(oben, highlightthickness=0)
    leiste = ttk.Scrollbar(oben, orient="vertical", command=leinwand.yview)
    innen = ttk.Frame(leinwand, padding=polster)
    nr = leinwand.create_window((0, 0), window=innen, anchor="nw")
    if echt():
        def stand(a, b):
            leiste.set(a, b)
            if float(a) <= 0.0 and float(b) >= 1.0: leiste.pack_forget()
            elif not leiste.winfo_ismapped(): leiste.pack(side="right", fill="y", before=leinwand)
        leinwand.configure(yscrollcommand=stand)
    else:
        leinwand.configure(yscrollcommand=leiste.set)
        leiste.pack(side="right", fill="y")
    leinwand.pack(side="left", fill="both", expand=True)
    innen.bind("<Configure>", lambda e: leinwand.configure(scrollregion=leinwand.bbox("all")))
    leinwand.bind("<Configure>", lambda e: leinwand.itemconfigure(nr, width=e.width))
    # Beim Ausblenden nimmt die Fläche ihren Inhalt mit weg und holt ihn erst zurück, wenn sie wirklich gemalt wird. Liegt sie noch verdeckt unter
    # einer anderen Seite (Reiter), wäre sie nach dem Umschalten zuerst leer: darum gleich beim Einblenden neu malen lassen.
    if echt(): leinwand.bind("<Map>", lambda e: leinwand.itemconfigure(nr, anchor="nw"))
    try: app._scrollers[str(oben.winfo_toplevel())] = leinwand
    except (AttributeError, KeyError, TypeError): pass
    return innen, leinwand


def mit_leiste(w):
    """Liste oder Textfeld einsetzen, rechts daneben eine Rollleiste – nur, solange es etwas zu rollen gibt."""
    leiste = ttk.Scrollbar(w.master, orient="vertical", command=w.yview)
    if echt():
        def stand(a, b):
            leiste.set(a, b)
            if float(a) <= 0.0 and float(b) >= 1.0: leiste.pack_forget()
            elif not leiste.winfo_ismapped(): leiste.pack(side="right", fill="y", before=w)
        w.configure(yscrollcommand=stand)
    else:
        w.configure(yscrollcommand=leiste.set)
        leiste.pack(side="right", fill="y")
    w.pack(side="left", fill="both", expand=True)
    return w


def rad_binden(wurzel, tun):
    """Mausrad und Touchpad für das ganze Programm: tun(Ereignis). Ab Tk 9 melden sich Touchpads mit einem eigenen Ereignis und genauen
       Pixeln (die Mac-App hat Tk 9); sie stehen dann in e.pixel."""
    for folge in ("<MouseWheel>", "<Button-4>", "<Button-5>"): wurzel.bind_all(folge, tun)
    def fein(e):
        try: e.pixel = float(wurzel.tk.splitlist(wurzel.tk.call("tk::PreciseScrollDeltas", e.delta))[1])
        except (tk.TclError, TypeError, ValueError, IndexError): return
        if e.pixel: tun(e)
    if not mass.web() and tk.TkVersion >= 9:
        try: wurzel.bind_all("<TouchpadScroll>", fein)
        except tk.TclError: pass


def hinauf(e) -> bool:
    """Rollt dieses Mausrad-Ereignis nach oben?"""
    return e.pixel > 0 if hasattr(e, "pixel") else getattr(e, "num", None) == 4 or getattr(e, "delta", 0) > 0


def rad(canvas, e):
    """Mausrad: eine Raste = 60 Pixel (bei 100 %), Touchpads rollen in feinen Schritten."""
    if canvas is None: return
    try:
        oben, unten = canvas.yview()
        if oben <= 0.0 and unten >= 1.0: return                    # alles zu sehen: nichts zu rollen
    except (tk.TclError, TypeError, ValueError):
        pass
    n = getattr(e, "num", None)
    raste = 1.0 if sys.platform == "darwin" and tk.TkVersion < 8.7 else 120.0      # Tk 8.6 zählt auf dem Mac anders
    schritt = -1.0 if n == 4 else 1.0 if n == 5 else -float(getattr(e, "delta", 0)) / raste
    weit = -e.pixel if hasattr(e, "pixel") else schritt * px(60)
    try:
        hoch = float(canvas.bbox("all")[3])
        if hoch > 0: canvas.yview_moveto(max(0.0, (canvas.canvasy(0) + weit) / hoch))
    except (tk.TclError, TypeError, ValueError, IndexError):
        canvas.yview_scroll(-1 if weit < 0 else 1, "units")


class Fenster(tk.Toplevel if tk is not None else object):
    """Neues Fenster, das erst gezeigt wird, wenn es fertig gebaut ist: richtige Farben, mittig, nie größer als der Bildschirm.
       .innen = Rahmen für den Inhalt. Ohne breite/hoehe: so groß wie der Inhalt. rollen=True: Inhalt rollbar. Esc schließt.
       spaeter=True: erst modal() zeigt es (Fragen, auf deren Antwort gewartet wird). geheim=True: Es zeigt Schlüssel und fehlt darum auf
       Bildschirmfotos (abschaltbar). allein=True: gehört zu keinem Fenster, erscheint beim Mauszeiger und bleibt vor allen Programmen."""

    def __init__(self, eltern, titel: str, breite: int = None, hoehe: int = None, polster=16, rollen=False, mindest=None, app=None, spaeter=False,
                 geheim=False, allein=False):
        super().__init__(eltern)
        self.geheim, self.allein = geheim, allein and echt()
        if echt(): self.withdraw()
        elif geheim: self.after(1, self.schuetzen)                 # Handy: gilt für die ganze App, solange das Fenster offen ist
        self.title(titel)
        try:
            if self.allein: self.zeiger = self.winfo_pointerxy(); self.attributes("-topmost", True)
            else: self.transient(eltern)
        except (tk.TclError, AttributeError): pass
        if rollen: self.innen, self.leinwand = roller(self, app or eltern, polster)
        else:
            self.innen = ttk.Frame(self, padding=polster); self.innen.pack(fill="both", expand=True)
        self.bind("<Escape>", lambda e: _schliessen(self))
        self._masse = (None if self.allein else eltern, breite, hoehe, mindest)
        # nicht after_idle: Das liefe noch, während Tk das neue Fenster anlegt – dann lässt es sich weder zeigen noch messen
        if not spaeter: self.after(1, lambda: zeigen(self, *self._masse))

    def schuetzen(self):
        from tropfen.data.config import load_config
        from tropfen.gui import wache
        if load_config().get("kein_foto", True) and self.winfo_exists(): wache.kein_foto(self)

    def modal(self, fokus=None):
        """Zeigen, Eingaben der anderen Fenster sperren. Danach wartet der Aufrufer mit warten()."""
        zeigen(self, *self._masse)
        for _ in range(20):                                        # X11: erst greifbar, wenn es wirklich zu sehen ist
            try: self.update(); self.grab_set(); break
            except tk.TclError:
                if not self.winfo_exists(): return                 # schon wieder zu
                self.after(25)
        if fokus is not None and self.winfo_exists(): fokus.focus_set()

    def warten(self):
        """Warten, bis das Fenster zu ist (auch wenn es das schon ist)."""
        if self.winfo_exists(): self.wait_window(self)


def fenster(eltern, titel: str, breite: int = None, hoehe: int = None, **kw):
    """Kurzform: (Fenster, Rahmen für den Inhalt)."""
    t = Fenster(eltern, titel, breite, hoehe, **kw)
    return t, t.innen


def knopfzeile(eltern, *knoepfe, pady=(12, 0)):
    """Untere Knopfzeile: (Aufschrift, Befehl[, "haupt" | "rechts"]) – Rückgabe: {Aufschrift: Knopf}."""
    z = Fluss(eltern); z.pack(fill="x", pady=pady)
    aus = {}
    for name, cmd, *art in knoepfe:
        aus[name] = z.dazu(ttk.Button(z, text=name, command=cmd, style="Haupt.TButton" if "haupt" in art else "TButton"), rechts="rechts" in art)
    return aus


def fehler(app, titel: str, satz: str, kapitel: int = None, eltern=None):
    """(3.9.7) Fehlermeldung mit „Hilfe dazu“: öffnet das passende Kapitel der Hilfe. Wartet, bis das Fenster zu ist."""
    d = Fenster(eltern or app, titel, 520, spaeter=True)
    text(d.innen, satz, "err", breite=470).pack(fill="x")

    def hilfe():
        d.destroy(); app.show_help(kapitel)
    k = knopfzeile(d.innen, ("OK", d.destroy, "haupt"), *([("Hilfe dazu", hilfe, "rechts")] if kapitel else []))
    d.bind("<Return>", lambda _e: d.destroy())
    try: d.bell()
    except (tk.TclError, AttributeError): pass
    d.modal(k["OK"]); d.warten()


def feldzeile(eltern, name: str, var, breite=44, w=18, geheim=False, dehnen=True, pady=3):
    """Zeile „Name: [Eingabefeld]“ – Rückgabe: (Zeile, Feld)."""
    z = Fluss(eltern); z.pack(fill="x", pady=pady)
    z.dazu(ttk.Label(z, text=name, width=w), mit=True)
    e = z.dazu(ttk.Entry(z, textvariable=var, width=breite, show="•" if geheim else ""), links=0, dehnen=dehnen)
    return z, e


def _schliessen(t):
    """Esc = wie das „X“ (mit allem, was das Fenster dabei erledigt)."""
    cmd = t.protocol("WM_DELETE_WINDOW") if hasattr(t, "protocol") else ""
    if cmd: t.tk.call(cmd)
    else: t.destroy()


def _durchsicht(t, wert: float):
    try: t.attributes("-alpha", wert)
    except tk.TclError: pass                                       # kann nicht jeder Fenstermanager


def ruhig(w, hoechstens: float = 0.6) -> bool:
    """Fenster-Ereignisse abarbeiten, bis alles seinen Platz hat: Texte umgebrochen, Knopfzeilen geordnet, Leisten da. Zeitgeber warten so lange.
       False: nach „hoechstens“ Sekunden bewegte sich immer noch etwas."""
    import _tkinter
    alles, ende = _tkinter.WINDOW_EVENTS | _tkinter.IDLE_EVENTS | _tkinter.DONT_WAIT, time.monotonic() + hoechstens
    while w.tk.dooneevent(alles):
        if time.monotonic() > ende: return False
    return True


def _anordnen(t, innen):
    """Ein gerade gezeigtes Fenster fertig anordnen (höchstens eine halbe Sekunde; X11 zeigt es manchmal erst einen Augenblick später)."""
    ende = time.monotonic() + 0.5
    while time.monotonic() < ende:
        ruhig(t, ende - time.monotonic())
        if innen.winfo_width() > 1: break
        time.sleep(0.005)
    t.update_idletasks()


def hauptfenster(root):
    """Vor dem ersten Baustein eines Hauptfensters aufrufen: Es bleibt durchsichtig, bis alles seinen Platz hat, und erscheint dann in einem Zug.
       Vorher sah man beim Start zu, wie sich die Seite aufbaut und verschiebt."""
    if not echt(): return
    _durchsicht(root, 0.0)

    def zeigen_():
        try:
            if root.state() != "withdrawn": _anordnen(root, root); theme.titelleiste(root)
        except tk.TclError: pass
        finally: _durchsicht(root, 1.0)
    root.after(1, zeigen_)                                         # der erste Zeitgeber: läuft, sobald alles gebaut ist und das Fenster erscheint


def zeigen(t, eltern=None, breite=None, hoehe=None, mindest=None):
    """Fertig gebautes Fenster zeigen (siehe fenster()). Ohne feste Höhe wird es genau so hoch wie sein Inhalt.
       Solange ein Fenster noch nie zu sehen war, ordnet Tk seinen Inhalt nicht an: Die Texte kennen ihre Breite nicht, brechen nicht um, und die Höhe
       kam zu klein heraus – die letzte Zeile lag unter den Knöpfen. Auch das Windows-Fenster mit Rahmen gibt es erst dann. Darum erst durchsichtig
       zeigen, umbrechen lassen, messen, Titelleiste und Foto-Schutz setzen – und dann in einem Zug sichtbar machen."""
    if not echt(): return
    try:
        if not t.winfo_exists(): return
        t.update_idletasks()
        f = mass.faktor()
        _ax, _ay, ab, ah = mass.arbeitsflaeche(t)
        ueber = eltern.winfo_toplevel() if eltern is not None else None
        ueber = ueber if ueber is not None and ueber.winfo_viewable() else None
        rolle, b, h = getattr(t, "leinwand", None), breite or min(t.winfo_reqwidth(), ab) / f, hoehe
        _durchsicht(t, 0.0)
        mass.groesse(t, b, h or min(t.winfo_reqheight(), ah) / f, ueber=ueber)
        t.deiconify(); _anordnen(t, getattr(t, "innen", None) or t)
        if not h:
            if rolle is not None:                                  # rollbarer Inhalt: so hoch wie er selbst, wenn das auf den Bildschirm passt
                rolle.configure(height=t.innen.winfo_reqheight(), width=t.innen.winfo_reqwidth()); t.update_idletasks()
            if not t.winfo_exists(): return                        # inzwischen geschlossen
            h = min(t.winfo_reqheight(), ah) / f
        mass.groesse(t, b, h, ueber=ueber, mindest=mindest)
        ruhig(t, 0.3); theme.titelleiste(t)
        if getattr(t, "geheim", False): t.schuetzen()
        _durchsicht(t, 1.0)
        t.lift(); (t.focus_force if getattr(t, "allein", False) else t.focus_set)()
    except tk.TclError:
        pass


def anpassen(t, nur_groesser: bool = False):
    """Der Inhalt hat sich geändert: Höhe neu nehmen, Breite behalten. Ragt das Fenster danach unten aus dem Bildschirm, rückt es hoch.
       nur_groesser: nie kleiner werden (sonst springen die Knöpfe beim Umschalten hin und her)."""
    if not echt() or not t.winfo_ismapped(): return
    t.update_idletasks()
    if getattr(t, "leinwand", None) is not None:                   # rollbarer Inhalt: so hoch wie er selbst
        t.leinwand.configure(height=t.innen.winfo_reqheight()); t.update_idletasks()
    ax, ay, ab, ah = mass._bildschirm_bei(t, *t.zeiger) if getattr(t, "allein", False) else mass.arbeitsflaeche(t)
    unten = ay + ah - px(38)
    h = min(max(t.winfo_reqheight(), t.winfo_height() if nur_groesser else 0), unten - ay)
    x, y = (int(n) for n in re.search(r"\+(-?\d+)\+(-?\d+)$", t.geometry()).groups())
    if ax <= x < ax + ab: y = max(ay, min(y, unten - h))           # (zweiter Bildschirm: Platz behalten)
    t.geometry(f"{t.winfo_width()}x{h}+{x}+{y}")


class Reiter(Fluss):
    """Reiter-Leiste: Reiter(eltern, [(name, Aufschrift, Seite), …]). zeige(name) wechselt; Seiten sind Rahmen im selben Eltern-Rahmen.
       vorher(name): Inhalt der neuen Seite auffrischen, bevor sie zu sehen ist · beim_wechsel(name): danach.
       Am PC liegen die Seiten übereinander: Die neue wird unter der alten fertig angeordnet und kommt dann in einem Zug nach vorn. Vorher baute sie
       sich vor den Augen auf (Karten leer, dann Knöpfe, dann sprangen die Texte) – auf Windows über eine Sekunde lang."""

    def __init__(self, eltern, seiten, beim_wechsel=None, vorher=None, **kw):
        super().__init__(eltern, luecke=4, zeile=4, **kw)
        self.seiten, self.knoepfe, self.offen = {}, {}, None
        self._vorher, self._nachher, self._stapel = vorher, beim_wechsel, echt()
        self._laeuft, self._dann, self._masse, self._spaeter, self._anlauf = False, None, {}, None, 0
        for name, aufschrift, seite in seiten:
            self.seiten[name] = seite
            self.knoepfe[name] = self.dazu(ttk.Button(self, text=aufschrift, style="Reiter.TButton", command=lambda n=name: self.zeige(n)))
        if self._stapel and self.seiten: next(iter(self.seiten.values())).master.bind("<Configure>", lambda e: self._bald(600), add="+")

    def zeige(self, name: str):
        if name not in self.seiten: return
        if self._laeuft: self._dann = name; return                 # während des Anordnens noch einmal geklickt: gleich danach
        if name == self.offen: return
        self._laeuft = True
        try:
            alt, self.offen = self.offen, name
            if alt is not None: self.knoepfe[alt].configure(style="Reiter.TButton")
            self.knoepfe[name].configure(style="ReiterAn.TButton")
            if self._vorher is not None: self._vorher(name)
            if self._stapel:
                neu, unter = self.seiten[name], self.seiten.get(alt)
                self._darunter(neu, unter)
                if unter is not None: ruhig(neu, 1.5); neu.lift(); unter.place_forget(); ruhig(neu, 0.3)
                self._merken(name)
            else:
                if alt is not None: self.seiten[alt].pack_forget()
                self.seiten[name].pack(fill="both", expand=True)
            if self._nachher is not None: self._nachher(name)
        finally: self._laeuft = False
        self._nachholen()

    def _darunter(self, seite, oben):
        if oben is not None: seite.lower(oben)
        seite.place(x=0, y=0, relwidth=1, relheight=1)

    def _merken(self, name):
        m = self.seiten[name].master; self._masse[name] = (m.winfo_width(), m.winfo_height())

    def _nachholen(self):
        name, self._dann = self._dann, None
        if name is not None: self.zeige(name)

    def _bald(self, ms: int):
        """Die übrigen Seiten im Hintergrund anordnen, eine nach der anderen – dann zeigt schon der erste Klick sofort die fertige Seite."""
        if self._spaeter is not None: self.after_cancel(self._spaeter)
        self._spaeter = self.after(ms, self._vorbereiten)

    def _vorbereiten(self):
        self._spaeter = None
        try:
            if self.offen is None or self._laeuft or not self.winfo_viewable(): return
            m = self.seiten[self.offen].master; mass_ = (m.winfo_width(), m.winfo_height())
            name = next((n for n in self.seiten if n != self.offen and self._masse.get(n) != mass_), None)
            if name is None: return
            self._laeuft = True
            try:
                self._darunter(self.seiten[name], self.seiten[self.offen]); fertig = ruhig(self, 0.3); self.seiten[name].place_forget()
                self._anlauf += 1                                  # langsamer Rechner: lieber mehrmals kurz als einmal lange nicht erreichbar
                if fertig or self._anlauf >= 8: self._anlauf = 0; self._merken(name)
            finally: self._laeuft = False
            self._bald(80); self._nachholen()
        except tk.TclError: pass                                   # Fenster geht gerade zu


def oeffnen(pfad: str, eltern=None) -> bool:
    """Ordner oder Datei mit dem Programm des Systems zeigen (am Handy: eigene Dateiansicht). False = hat nicht geklappt."""
    try:
        if sys.platform.startswith("win"): os.startfile(pfad)
        elif hasattr(filedialog, "browse"): filedialog.browse(pfad, parent=eltern)
        else:
            from tropfen.laufwerk.linux import umgebung                          # ohne die Bibliotheken aus dem eigenen Paket
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", pfad], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True, env=umgebung())
        return True
    except (OSError, AttributeError):
        return False


def webseite(url: str, eltern=None) -> bool:
    """Feste https-Adresse im Browser des Systems öffnen. Klappt es nicht, steht die Adresse zum Abschreiben da."""
    if not url.startswith("https://"): return False
    try:
        if mass.web():
            from java import jclass
            from tropfen_android import main as handy
            absicht, ort = jclass("android.content.Intent"), jclass("android.net.Uri")
            i = absicht(absicht.ACTION_VIEW, ort.parse(url)); i.addFlags(absicht.FLAG_ACTIVITY_NEW_TASK); handy.ACT.startActivity(i); return True
        if oeffnen(url, eltern): return True
    except Exception: pass                                                   # kein Browser da
    messagebox.showinfo("Webseite", _t("Der Browser ließ sich nicht öffnen. Die Adresse:") + "\n" + url, parent=eltern)
    return False


KOPIEREN_GEHT_NICHT = "Kopieren ging nicht: Ein anderes Programm hält die Zwischenablage gerade fest. Bitte noch einmal versuchen."


def kopieren(w, text: str, geheim: bool = False) -> bool:
    """Text in die Zwischenablage. False, wenn ein anderes Programm sie auch nach mehreren Versuchen festhält. geheim: Klartext oder
       Schlüssel – verschwindet nach einer Zeit wieder daraus (gui/ablage.py)."""
    from tropfen.gui import ablage
    if geheim: return ablage.geheim(w, text)
    ablage.vergessen()
    for i in range(6):
        if i: time.sleep(0.05)
        try: w.clipboard_clear(); w.clipboard_append(text); w.update(); return True
        except tk.TclError: pass
    return False


def ordnerzeile(eltern, pfad: str, pady=(4, 10)):
    """Pfad eines Ordners zum Ablesen, darunter „Ordner öffnen“ und „Pfad kopieren“. Rückgabe: Zeile mit den Knöpfen."""
    v = tk.StringVar(value=pfad)
    e = ttk.Entry(eltern, textvariable=v, state="readonly"); e._var = v; e.pack(fill="x", pady=(pady[0], 6))
    z = Fluss(eltern); z.pack(fill="x", pady=(0, pady[1]))

    def auf():
        if not oeffnen(pfad, eltern.winfo_toplevel()):
            messagebox.showinfo("Ordner", _t("Der Ordner ließ sich nicht öffnen.") + "\n\n" + pfad, parent=eltern.winfo_toplevel())

    def ablegen():
        k.configure(text="Kopiert" if kopieren(eltern, pfad) else "Ging nicht"); eltern.after(2000, lambda: k.winfo_exists() and k.configure(text="Pfad kopieren"))
    z.dazu(ttk.Button(z, text="Ordner öffnen", command=auf))
    k = z.dazu(ttk.Button(z, text="Pfad kopieren", command=ablegen))
    return z


def leer(rahmen):
    """Rahmen, aus dem das letzte Teil herausgenommen wurde: Tk lässt ihm sonst die alte Höhe (Lücke im Fenster)."""
    if echt() and not rahmen.pack_slaves(): rahmen.configure(height=1)


class Tipp:
    """Kurze Erklärung, wenn der Mauszeiger auf einem Knopf stehen bleibt (PC)."""

    def __init__(self, w, inhalt: str):
        self.w, self.inhalt, self.t, self.nr = w, inhalt, None, None
        w.bind("<Enter>", self._warten, add="+")
        for f in ("<Leave>", "<ButtonPress>", "<Destroy>"): w.bind(f, self._weg, add="+")

    def _warten(self, _e=None):
        self._weg(); self.nr = self.w.after(600, self._zeigen)

    def _zeigen(self):
        self.nr = None
        from tropfen.i18n import t as _t
        try:
            self.t = t = tk.Toplevel(self.w); t.withdraw(); t.overrideredirect(True)
            ttk.Label(t, text=_t(self.inhalt), wraplength=360, justify="left", padding=(8, 5), font="TkTooltipFont").pack(padx=1, pady=1)
            t.configure(background=theme.p("feldrand")); t.update_idletasks()
            x = min(self.w.winfo_rootx(), t.winfo_screenwidth() - t.winfo_reqwidth() - 4)
            y = self.w.winfo_rooty() + self.w.winfo_height() + px(4)
            if y + t.winfo_reqheight() > t.winfo_screenheight(): y = self.w.winfo_rooty() - t.winfo_reqheight() - px(4)
            t.geometry(f"+{x}+{y}"); t.deiconify()
        except tk.TclError:
            self._weg()

    def _weg(self, _e=None):
        if self.nr is not None:
            try: self.w.after_cancel(self.nr)
            except tk.TclError: pass
            self.nr = None
        if self.t is not None:
            try: self.t.destroy()
            except tk.TclError: pass
            self.t = None


def tipp(w, inhalt: str):
    if echt(): Tipp(w, inhalt)
    return w


def frage(titel: str, text: str, eltern=None, vorgabe="", zeichen: str = "", grenzen=None):
    """Eine Zeile eingeben lassen. Rückgabe: der Text, bei grenzen=(kleinste, größte) eine ganze Zahl – oder None (abgebrochen)."""
    wurzel = eltern.winfo_toplevel() if eltern is not None else tk._get_default_root("frage")
    t = Fenster(wurzel, titel, 460, spaeter=True)
    globals()["text"](t.innen, text).pack(fill="x")
    wert, fehler, antwort = tk.StringVar(t, value="" if vorgabe is None else str(vorgabe)), tk.StringVar(t, value=""), [None]
    feld = ttk.Entry(t.innen, textvariable=wert, show=zeichen); feld.pack(fill="x", pady=(8, 0))
    meldung(t.innen, fehler, "err")

    def fertig(_e=None):
        ein = wert.get()
        if grenzen is not None:
            a, b = grenzen
            try: ein = int(ein.strip())
            except ValueError: ein = None
            if ein is None or (a is not None and ein < a) or (b is not None and ein > b):
                fehler.set(_t(f"Bitte eine ganze Zahl von {a} bis {b} eingeben.") if None not in (a, b) else _t("Bitte eine ganze Zahl eingeben."))
                anpassen(t); feld.focus_set(); return
        antwort[0] = ein; t.destroy()
    knopfzeile(t.innen, ("Abbrechen", t.destroy, "rechts"), ("OK", fertig, "haupt"))
    feld.bind("<Return>", fertig); feld.bind("<KP_Enter>", fertig)
    feld.select_range(0, "end"); feld.icursor("end")
    t.modal(feld); t.warten()
    return antwort[0]


def fragen_ersetzen():
    """tkinter.simpledialog zeigt graue Knöpfe von 1995, immer hell und mit „Cancel“ auf Englisch. Danach öffnen askstring und askinteger ein
       Fenster im Aussehen des Programms und in der gewählten Sprache. (Prüfungen können die beiden weiter austauschen.)"""
    from tkinter import simpledialog as S
    eigen = lambda n: getattr(S, n).__module__ in ("tkinter.simpledialog", "tropfen.i18n")
    if eigen("askstring"):
        S.askstring = lambda title, prompt, **kw: frage(title, prompt, kw.get("parent"), kw.get("initialvalue"), kw.get("show") or "")
    if eigen("askinteger"):
        S.askinteger = lambda title, prompt, **kw: frage(title, prompt, kw.get("parent"), kw.get("initialvalue"), grenzen=(kw.get("minvalue"), kw.get("maxvalue")))
