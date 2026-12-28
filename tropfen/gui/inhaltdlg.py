"""Fenster „Laufwerk-Datei“ (3.9.7): den Inhalt einer .tlw ansehen, herausholen und hineinlegen, ohne sie einzuhängen – am PC, auf dem Mac und am Handy
gleich, ohne Administratorrechte. Rechnen und Lesen: laufwerk/datei.py und laufwerk/inhalt.py. Am Handy und auf dem Mac geht genauso ein ganzer USB-Stick
auf, den Tropfen am PC verschlüsselt hat (stick(), laufwerk/platte.py).

Ansehen: Eine Datei öffnet sich mit dem Programm des Geräts. Dafür liegt kurz eine Kopie im Einstellungsordner (Unterordner „ansehen“, nur für diesen
Benutzer); sie verschwindet, sobald die Laufwerk-Datei zugeht, spätestens beim nächsten Start. Ändert man die Kopie, bietet Tropfen an, sie zurückzulegen."""
import os, secrets, shutil, time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tropfen.data import bremse
from tropfen.data.config import config_dir
from tropfen.data.filetypes import human_size
from tropfen.errors import klartext
from tropfen.gui import bausteine as B, mass, theme
from tropfen.i18n import N_, Text, roh, t as _t, zitat
from tropfen.laufwerk import datei as D, inhalt as I, platte as P, traeger as T
from tropfen.laufwerk.kopf import KopfFehler

ZEIGEN = 3000                               # so viele Zeilen auf einmal; der Rest über die Suche
GROESSEN = ("100 MB", "500 MB", "1 GB", "2 GB", "5 GB", "10 GB", "20 GB", "50 GB", "100 GB")
ARTEN = [("Tropfen-Laufwerk", "*.tlw"), ("Alle Dateien", "*.*")]
# was gerade aufgeht: (Überschrift, solange es läuft, danach, falscher Schlüssel)
DATEI = (N_("Laufwerk-Datei öffnen"), N_("Laufwerk-Datei öffnen …"), N_("Laufwerk-Datei offen."), N_("Das passt nicht zu dieser Laufwerk-Datei."))
STICK = (N_("USB-Stick öffnen"), N_("USB-Stick öffnen …"), N_("USB-Stick offen."), N_("Das passt nicht zu diesem USB-Stick."))


def _handy() -> bool: return mass.web()


_MEINER = []                                # [Ordner, Griff auf die Sperrdatei darin] dieses Programms


def ansehen_ordner() -> str:
    """Ordner für die Kopien dieses Programms. Eine gesperrte Datei darin sagt anderen Tropfen, dass er noch gebraucht wird."""
    if not _MEINER or not os.path.isdir(_MEINER[0]):
        o = os.path.join(config_dir(), "ansehen", secrets.token_hex(8)); os.makedirs(o, mode=0o700)
        with open(os.path.join(o, "offen"), "xb"): pass
        g = T.oeffnen(os.path.join(o, "offen")); T.allein(g); _MEINER[:] = [o, g]
    return _MEINER[0]


def aufraeumen():
    """Beim Start: was ein Absturz zum Ansehen liegen gelassen hat. Ordner anderer, noch laufender Tropfen bleiben."""
    oben = os.path.join(config_dir(), "ansehen")
    for n in os.listdir(oben) if os.path.isdir(oben) else ():
        o = os.path.join(oben, n)
        if _MEINER and o == _MEINER[0]: continue
        try:
            g = T.oeffnen(os.path.join(o, "offen")); frei = T.allein(g); g.close()
        except OSError: frei = True
        if frei: shutil.rmtree(o, ignore_errors=True)


def bunde_von(app) -> list:
    """Alle Schlüsselbunde, die in Frage kommen, so wie das Laufwerk sie braucht. Der im Fenster eingesetzte zuerst; ist er nicht gespeichert, ohne Namen."""
    from tropfen.data import kontakte
    return [dict(name=n if kontakte.exists(n, app._kontakt_dir()) else "", s1_master=a, s2_master=b, s3_master=c, extra=x) for n, a, b, c, x in app.alle_bunde() if a and b and c]


def offene(app) -> list: return [w for w in app.winfo_children() if isinstance(w, InhaltFenster)]


def oeffnen(app, pfad: str = None):
    """Datei wählen, alle Schlüsselbunde probieren, sonst fragen, dann den Inhalt zeigen"""
    if not pfad:
        pfad = filedialog.askopenfilename(title="Laufwerk-Datei öffnen", initialdir=app._dir(), filetypes=ARTEN)
        if not pfad: return
        app._remember_dir(pfad)
    for w in offene(app):
        if os.path.normcase(w.d.pfad) == os.path.normcase(os.path.abspath(pfad)): w.lift(); return
    try: d = D.LaufwerkDatei(pfad)
    except (I.InhaltFehler, KopfFehler, OSError) as ex: app._fail(DATEI[0], ex); return
    aufschliessen(app, d, DATEI)


def _waehlen(app, titel: str, satz: str, zeilen: list, danach):
    """Kleines Fenster mit einem Knopf je Zeile; danach(Nummer)"""
    w = B.Fenster(app, titel, 460); B.text(w.innen, satz).pack(fill="x", pady=(0, 8))
    for n, z in enumerate(zeilen): ttk.Button(w.innen, text=Text(z, z), command=lambda n=n: (w.destroy(), danach(n))).pack(fill="x", pady=3)
    B.knopfzeile(w.innen, ("Abbrechen", w.destroy))


def stick(app):
    """Einen ganzen USB-Stick oder eine USB-Festplatte öffnen, die Tropfen am PC verschlüsselt hat: suchen, wählen, dann wie eine Laufwerk-Datei"""
    from tropfen import resources

    def gefunden(da, err):
        if err is not None: app._fail(STICK[0], err)
        elif not da: messagebox.showinfo(STICK[0], "Es ist kein USB-Stick angeschlossen. Stecke ihn ein und versuche es dann noch einmal.", parent=app)
        elif len(da) == 1: holen(0)
        else: _waehlen(app, STICK[0], "Welcher ist es?", [n or k for k, n in da], holen)

    def suchen():
        liste[:] = P.sticks(); return liste

    def holen(n):
        kennung, name = liste[n]

        def lauf():
            t = P.oeffnen(kennung)
            try:
                resources.checkpoint(); teile = P.laufwerke(t); resources.checkpoint()
                if not teile: raise I.InhaltFehler("Auf diesem USB-Stick ist nichts, was Tropfen als Ganzes verschlüsselt hat. Liegt eine Laufwerk-Datei (.tlw) darauf, nimm „Laufwerk-Datei öffnen…“.")
                return teile
            except BaseException: t.close(); raise

        def da(teile, err):
            if err is not None: app._fail(STICK[0], err); return
            if len(teile) == 1: weiter(teile, 0)
            else: _waehlen(app, STICK[0], "Darauf sind mehrere verschlüsselte Laufwerke. Welches willst du öffnen?", [(P.Laufwerk.erkennen(a) or {}).get("name") or f"{n + 1}" for n, a in enumerate(teile)], lambda n: weiter(teile, n))

        def weiter(teile, n):
            try: d = D.LaufwerkDatei(name or kennung, traeger=teile[n])
            except (I.InhaltFehler, KopfFehler, OSError) as ex: teile[n].close(); app._fail(STICK[0], ex); return
            aufschliessen(app, d, STICK)
        app._run_bg(STICK[1], lauf, da)
    liste = []; app._run_bg("USB-Stick suchen …", suchen, gefunden)


def aufschliessen(app, d, was: tuple):
    """Alle Schlüsselbunde probieren, sonst fragen, dann den Inhalt zeigen. was: DATEI oder STICK"""
    versuche = [0]

    def fertig(name, err):
        if isinstance(err, bremse.Bremst): fragen(); return                   # zu schnell nach falschen Versuchen: Der Dialog sagt, wie lange noch
        if err is not None: d.schliessen(); app._fail(was[0], err); return
        if name: zeigen(); return
        fragen()

    def zeigen():
        try: _fs = d.fs
        except (I.InhaltFehler, OSError) as ex: d.schliessen(); app._fail(was[0], ex)
        else: app._set_status(was[2], "ok"); InhaltFenster(app, d)

    def fragen():
        from tropfen.gui.laufwerke import EntsperrDialog
        g = EntsperrDialog(app, was[0], Text(name := d.info["name"] or os.path.basename(d.pfad), name), 2 if d.lw.format >= 2 else 1,
                           fehler=" ".join(filter(None, (_t(was[3] if versuche[0] else "Keiner deiner gespeicherten Schlüsselbunde passt."),
                                                         _t(bremse.satz(bremse.laufwerk(d.lw.kopf["uuid"])))))))
        g.warten(); versuche[0] += 1
        if g.res is None: d.schliessen(); app._set_status("Nicht geöffnet.", "mut"); return
        app._run_bg(was[1], lambda: "ja" if d.versuchen(g.res, versuche[0] > 1) else "", fertig, sonst=lambda _g: d.schliessen())
    bunde = bunde_von(app)
    if d.lw.format < 2 or not bunde: fragen(); return
    app._run_bg(was[1], lambda: d.probieren(bunde), fertig, sonst=lambda _g: d.schliessen())


class InhaltFenster(B.Fenster):
    SPALTEN = (("name", "Name", 380), ("groesse", "Größe", 110), ("zeit", "Geändert", 160))

    def __init__(self, app, d):
        self.name = d.info["name"] or os.path.basename(d.pfad)
        super().__init__(app, Text(self.name, self.name), 900, 640, mindest=(420, 420))
        self.app, self.d, self.fs, self.ordner, self.zeilen, self._beschaeftigt, self._danach_zu, self._ansehen, self._weg = app, d, d.fs, d.fs.wurzel, {}, False, False, {}, False
        self.nur = d.fs.nur_lesen_grund(); f = self.innen
        z = B.Fluss(f); z.pack(fill="x")
        self.hoch = z.dazu(ttk.Button(z, text="Nach oben", command=self.nach_oben))
        self.wo = tk.StringVar(self); z.dazu(ttk.Label(z, textvariable=self.wo), dehnen=True)
        z = B.Fluss(f); z.pack(fill="x", pady=(8, 0))
        self.suche = tk.StringVar(self, value=""); self.suche.trace_add("write", lambda *_a: self.zeigen())
        z.dazu(ttk.Label(z, text="Suchen:"), mit=True); z.dazu(ttk.Entry(z, textvariable=self.suche, width=30), dehnen=True)
        self.mehrere = tk.BooleanVar(self, value=False)
        if _handy(): z.dazu(ttk.Checkbutton(z, text="Mehrere wählen", variable=self.mehrere, command=self.zeigen))
        if self.nur: B.text(f, self.nur, "mut").pack(fill="x", pady=(8, 0))
        if d.fs.warnung or getattr(d.fs, "unsauber", False):
            B.text(f, d.fs.warnung or "Dieses Laufwerk wurde zuletzt nicht sauber getrennt. Es geht trotzdem auf; lass es bei Gelegenheit unter Windows prüfen (chkdsk).", "warn").pack(fill="x", pady=(8, 0))
        body = ttk.Frame(f); body.pack(fill="both", expand=True, pady=(8, 0))
        self.tab = t = ttk.Treeview(body, columns=[s[0] for s in self.SPALTEN], show="headings", selectmode="browse" if _handy() else "extended", height=12)
        for c, name, b in self.SPALTEN: t.heading(c, text=_t(name), anchor="w"); t.column(c, width=mass.px(b), anchor="w")
        t.tag_configure("mut", foreground=theme.p("mut")); B.mit_leiste(t)
        t.bind("<<TreeviewSelect>>", self._gewaehlt); t.bind("<Double-1>", lambda _e: self.ansehen()); t.bind("<Return>", lambda _e: self.ansehen())
        t.bind("<BackSpace>", lambda _e: self.nach_oben()); t.bind("<Delete>", lambda _e: self.loeschen()); t.bind("<F2>", lambda _e: self.umbenennen())
        self.haken, self.sel = set(), []
        self.stand = tk.StringVar(self, value=""); B.meldung(f, self.stand, pady=(8, 0))
        self.balken = ttk.Progressbar(f, maximum=1.0, mode="determinate")
        self.zurueck = B.Fluss(f); self.zurueck_txt = tk.StringVar(self)
        self.zurueck.dazu(ttk.Label(self.zurueck, textvariable=self.zurueck_txt)); self.zurueck.dazu(ttk.Button(self.zurueck, text="Zurück ins Laufwerk legen", command=self.zuruecklegen, style="Haupt.TButton"))
        k = B.knopfzeile(f, ("Öffnen", self.ansehen, "haupt"), ("Herausholen…", self.heraus), ("Dateien hineinlegen…", self.dateien), ("Ordner hineinlegen…", self.ordner_hinein),
                         ("Neuer Ordner…", self.ordner_neu), ("Umbenennen…", self.umbenennen), ("Löschen…", self.loeschen), *(() if self.nur or d.fach else [("Geheimfach…", self.geheimfach)]), ("Sperren und schließen", self.zumachen, "rechts"))
        self.k = k; self.protocol("WM_DELETE_WINDOW", self.zumachen); app._busy_hooks.append(self._arbeitet)
        if not self.nur and not _handy():
            from tropfen.gui import winshell
            self.after(300, lambda: self.winfo_exists() and winshell.enable_drop(self, lambda ps: self.hineinlegen(list(ps))))
        self.zeigen(); self.after(2000, self._nachsehen)

    # ---------------------------------------------------------------- Liste
    def zeigen(self):
        try: alle = self.fs.liste(self.ordner)
        except (I.InhaltFehler, OSError) as ex: self.stand.set(_t(klartext(ex))); alle = []
        q = self.suche.get().strip().casefold(); da = [e for e in alle if q in e.name.casefold()] if q else alle
        self.haken &= {e.name for e in alle}; self.tab.delete(*self.tab.get_children()); self.zeilen, self.sel = {}, []
        for e in da[:ZEIGEN]:
            name = e.name + ("/" if e.ordner else ""); name = (("☑ " if e.name in self.haken else "☐ ") if self.mehrere.get() else "") + name
            zeit = time.strftime("%d.%m.%Y %H:%M", time.localtime(e.zeit)) if e.zeit else "–"
            i = self.tab.insert("", "end", values=(Text(name, name), "" if e.ordner else human_size(e.groesse), zeit), tags=("mut",) if e.verweis else ())
            self.zeilen[i] = e
        roh(self.wo, self.name + (" / " + self.ordner.pfad.replace("/", " / ") if self.ordner.pfad else "")); self.hoch.configure(state="normal" if self.ordner.eltern else "disabled")
        dateien = [e for e in alle if not e.ordner]; frei = self.fs.frei
        s = _t("Ordner: {0} · Dateien: {1} ({2}) · frei: {3} von {4}").replace("{0}", str(len(alle) - len(dateien))).replace("{1}", str(len(dateien)))
        s = s.replace("{2}", human_size(sum(e.groesse for e in dateien))).replace("{3}", human_size(frei)).replace("{4}", human_size(I.groessen_text(self.fs)[1]))
        if len(da) > ZEIGEN: s += "\n" + _t("Gezeigt werden die ersten {0}. Mehr findest du über die Suche.").replace("{0}", str(ZEIGEN))
        if not self._beschaeftigt: self.stand.set(s)
        self._knoepfe()

    def _gewaehlt(self, _e=None):
        self.sel = list(self.tab.selection())
        if self.mehrere.get() and self.sel and self.sel[0] in self.zeilen:       # Handy: Antippen setzt oder löscht das Häkchen
            self.haken ^= {self.zeilen[self.sel[0]].name}; self.zeigen(); return
        self._knoepfe()

    def wahl(self) -> list:
        if self.mehrere.get(): return [e for e in self.zeilen.values() if e.name in self.haken]
        return [self.zeilen[i] for i in self.tab.selection() if i in self.zeilen]

    def _knoepfe(self):
        w, los = self.wahl(), not self._beschaeftigt
        an = {"Öffnen": len(w) == 1 and not w[0].verweis, "Herausholen…": True, "Umbenennen…": len(w) == 1 and not self.nur, "Löschen…": bool(w) and not self.nur}
        for name, b in self.k.items(): b.configure(state="normal" if los and an.get(name, name == "Sperren und schließen" or not self.nur) else "disabled")
        self.k["Herausholen…"].configure(text="Herausholen…" if w else "Alles herausholen…")

    def nach_oben(self):
        if self.ordner.eltern is None or self._beschaeftigt: return
        self.ordner = self.ordner.eltern; self.haken = set(); roh(self.suche, ""); self.zeigen()

    # ---------------------------------------------------------------- Aufträge
    def _arbeitet(self, an: bool):
        """Von der App: Es läuft ein Auftrag (irgendeiner) oder er ist zu Ende"""
        if not self.winfo_exists(): return
        self._beschaeftigt = an
        if an: self.balken.pack(fill="x", pady=(6, 0)); self._fortschritt()
        else: self.balken.pack_forget()
        self._knoepfe()
        if not an and self._danach_zu: self.after(10, self.zumachen)

    def _fortschritt(self):
        j = self.app._job
        if not self.winfo_exists() or not self._beschaeftigt or j is None: return
        f, text, _eta, _el = j.snapshot(); self.balken.configure(value=f); self.stand.set(_t(text) + f"  {f * 100:.0f} %"); self.after(150, self._fortschritt)

    def _los(self, titel: str, arbeit, fertig):
        def zu_ende(r, err):
            if not self.winfo_exists(): return
            self._beschaeftigt = False; self.zeigen()
            if err is not None: self.app._fail(titel, err); return
            fertig(r)

        def nichts(grund):
            if self.winfo_exists(): self._beschaeftigt = grund == "laeuft"; self.zeigen(); self.stand.set(_t("Abgebrochen.") if grund == "abgebrochen" else _t("Tropfen arbeitet noch an etwas anderem. Versuche es danach noch einmal."))
        self.app._run_bg(titel, arbeit, zu_ende, sonst=nichts)

    def _bericht(self, r: dict, satz: str):
        """satz mit {0} = Dateien, {1} = Größe; dazu, was ausgelassen wurde"""
        s = _t(satz).replace("{0}", str(r["dateien"])).replace("{1}", human_size(r["byte"]))
        if r["ausgelassen"]:
            p, grund = r["ausgelassen"][0]
            s += " " + _t("{0} nicht: „{1}“ – {2}").replace("{0}", str(len(r["ausgelassen"]))).replace("{1}", os.path.basename(p)).replace("{2}", _t(grund))
        self.stand.set(s); self.app._set_status(s, "warn" if r["ausgelassen"] else "ok")

    def heraus(self):
        was = self.wahl() or [self.ordner]
        ziel = filedialog.askdirectory(title="Wohin herausholen?", parent=self, initialdir=self.app._dir())
        if not ziel: return
        self.app._remember_dir(os.path.join(ziel, "x"))

        def fertig(r):
            self._bericht(r, "Dateien herausgeholt: {0} ({1}).")
            if r["pfade"]: self.app._result(r["pfade"][0])
        self._los("Dateien herausholen", lambda: I.herausholen(self.fs, was, ziel), fertig)

    def dateien(self):
        ps = filedialog.askopenfilenames(title="Dateien hineinlegen", parent=self, initialdir=self.app._dir())
        if ps: self.app._remember_dir(ps[0]); self.hineinlegen(list(ps))

    def ordner_hinein(self):
        p = filedialog.askdirectory(title="Ordner hineinlegen", parent=self, initialdir=self.app._dir())
        if p: self.hineinlegen([p])

    def hineinlegen(self, pfade: list):
        if self.nur or self._beschaeftigt or not pfade: return
        eigen = os.path.normcase(self.d.pfad); pfade = [p for p in pfade if os.path.normcase(os.path.abspath(p)) != eigen]
        doppelt = [n for n in (I.name_hinein(os.path.basename(os.path.normpath(p))) for p in pfade) if self.fs.darin(self.ordner, n)]; ersetzen = False
        if doppelt:
            a = messagebox.askyesnocancel("Dateien hineinlegen", _t("Das gibt es hier schon: {0}").replace("{0}", ", ".join(doppelt[:4]) + (" …" if len(doppelt) > 4 else "")) + "\n\n"
                                          + _t("Ersetzen? Bei „Nein“ kommen die neuen mit einer Nummer dazu."), parent=self)
            if a is None: return
            ersetzen = a
        self._los("Dateien hineinlegen", lambda: I.hineinlegen(self.fs, pfade, self.ordner, ersetzen), lambda r: self._bericht(r, "Dateien hineingelegt: {0} ({1}). Die Originale sind noch da."))

    def ordner_neu(self):
        n = B.frage("Neuer Ordner", "Name des Ordners:", self)
        if n: self._aendern(lambda: self.fs.ordner_neu(self.ordner, n.strip()))

    def umbenennen(self):
        w = self.wahl()
        if len(w) != 1 or self.nur or self._beschaeftigt: return
        n = B.frage("Umbenennen", "Neuer Name:", self, w[0].name)
        if n and n.strip() != w[0].name: self._aendern(lambda: self.fs.umbenennen(w[0], n.strip()))

    def loeschen(self):
        w = self.wahl()
        if not w or self.nur or self._beschaeftigt: return
        was = zitat(w[0].name) if len(w) == 1 else _t("{0} Einträge").replace("{0}", str(len(w)))
        if not messagebox.askyesno("Löschen", _t("{0} aus der Laufwerk-Datei löschen? Das lässt sich nicht zurückholen.").replace("{0}", was), icon="warning", default="no", parent=self): return

        def tun():
            for e in w: self.fs.loeschen(e)
        self._aendern(tun)

    def _aendern(self, tun):
        try: tun()
        except (I.InhaltFehler, FileExistsError, OSError) as ex: self.zeigen(); self.app._fail("Laufwerk-Datei", ex); return
        self.zeigen()

    def geheimfach(self):
        if self.nur or self.d.fach or self._beschaeftigt: return
        d = FachFenster(self); d.warten()
        if d.res is None: return
        was, bund, o = d.res

        def geschuetzt(ja):
            if ja: self.stand.set(_t("Das Geheimfach ist geschützt, bis du die Laufwerk-Datei sperrst."))
            else: messagebox.showerror("Geheimfach", "Dieser Schlüsselbund passt zu keinem Geheimfach in dieser Laufwerk-Datei.", parent=self)

        def angelegt(_r):
            if o["ablage"].text:
                from tropfen.gui.laufwerke import wh_zeigen
                wh_zeigen(self, "Geheimfach", o["ablage"].text, datei=o["ablage"].pfad if o["ablage"].da else "")
            self.stand.set(_t("Das Geheimfach ist fertig. Offen ist weiter der äußere Teil. Zum Benutzen: sperren, dann mit dem anderen Schlüsselbund öffnen."))
        if was == "schutz": self._los("Suche das Geheimfach …", lambda: self.d.schuetzen(bund), geschuetzt); return
        ab = o["ablage"]

        def anlegen():
            try: self.d.fach_anlegen(o["groesse"], bund, o["zusatz"], ab.mit_wh, ab.sichern if ab.mit_wh else None)
            except BaseException: ab.zurueck(); raise
        self._los("Geheimfach wird angelegt …", anlegen, angelegt)

    # ---------------------------------------------------------------- Ansehen
    def ansehen(self):
        w = self.wahl() if not self.mehrere.get() else []
        if len(w) != 1 or self._beschaeftigt or w[0].verweis: return
        e = w[0]
        if e.ordner: self.ordner = e; self.haken = set(); roh(self.suche, ""); self.zeigen(); return
        fuer = os.path.join(ansehen_ordner(), str(id(self)), str(len(self._ansehen)))

        def arbeit():
            os.makedirs(fuer, mode=0o700, exist_ok=True); r = I.herausholen(self.fs, [e], fuer)
            if not r["pfade"]: raise I.InhaltFehler(r["ausgelassen"][0][1] if r["ausgelassen"] else I.KAPUTT)
            return r["pfade"][0]

        def fertig(p):
            st = os.stat(p); self._ansehen[p] = [e, (st.st_mtime_ns, st.st_size)]
            if _handy():
                from tropfen_android import platform as handy
                ok = handy.open_path(p)
            else: ok = B.oeffnen(p, self)
            self.stand.set(_t("„{0}“ ist offen. Die Kopie dafür verschwindet, wenn du dieses Fenster schließt.").replace("{0}", e.name) if ok else _t("Kein Programm zum Öffnen gefunden. Hole die Datei heraus."))
        self._los("Datei ansehen", arbeit, fertig)

    def _nachsehen(self):
        """Wurde eine angesehene Kopie geändert (und gespeichert)? Dann den Knopf zum Zurücklegen zeigen."""
        if not self.winfo_exists(): return
        g = self._geaendert()
        if g: self.zurueck_txt.set(_t("Geändert: {0}").replace("{0}", ", ".join(self._ansehen[p][0].name for p in g[:3]))); self.zurueck.pack(fill="x", pady=(8, 0))
        else: self.zurueck.pack_forget()
        self.after(1500, self._nachsehen)

    def _geaendert(self) -> list:
        """Kopien, die anders sind als beim Öffnen – gleich nachgesehen"""
        if self.nur: return []
        aus = []
        for p, x in self._ansehen.items():
            try: st = os.stat(p)
            except OSError: continue
            if (st.st_mtime_ns, st.st_size) != x[1]: aus.append(p)
        return aus

    def zuruecklegen(self, danach=None):
        g = self._geaendert()

        def arbeit():
            for p in g:
                e = self._ansehen[p][0]; st = os.stat(p); da = self.fs.darin(e.eltern, e.name)
                with open(p, "rb") as f: neu = self.fs.datei_neu(e.eltern, e.name, f, st.st_size, st.st_mtime, ersetzen=da)
                self._ansehen[p] = [neu, (st.st_mtime_ns, st.st_size)]
            return len(g)

        def fertig(n):
            self.zurueck.pack_forget(); self.stand.set(_t("Zurückgelegt: {0}.").replace("{0}", str(n)))
            if danach: danach()
        if g and danach is not False: self._los("Zurück ins Laufwerk legen", arbeit, fertig)
        elif g: arbeit()                                                  # sofort, ohne Fenster dazwischen (Sperren)

    # ---------------------------------------------------------------- Ende
    def zumachen(self, fragen: bool = True):
        """Sperren und schließen. Läuft noch etwas, danach. fragen=False (alles sperren, von selbst sperren): Geändertes kommt ohne Rückfrage zurück ins Laufwerk."""
        if self._weg: return
        if self._beschaeftigt: self._danach_zu = True; self.stand.set(_t("Wird gleich geschlossen – der Auftrag läuft noch.")); return
        if fragen and self._geaendert():
            a = messagebox.askyesnocancel("Laufwerk-Datei", "Du hast angesehene Dateien geändert. Vor dem Schließen zurück ins Laufwerk legen?", parent=self)
            if a is None: self._danach_zu = False; return
            if a: self.zuruecklegen(lambda: self.zumachen()); return
        elif self._geaendert():
            try: self.zuruecklegen(False)
            except (I.InhaltFehler, OSError) as ex: self.app._fail("Zurück ins Laufwerk legen", ex); self._ansehen.clear(); return      # Fenster bleibt, die Kopie auch
        self._weg = True
        try: self.d.schliessen()
        except OSError as ex: self.app._fail("Laufwerk-Datei schließen", ex)
        shutil.rmtree(os.path.join(ansehen_ordner(), str(id(self))), ignore_errors=True)
        try: self.app._busy_hooks.remove(self._arbeitet)
        except ValueError: pass
        self.destroy(); self.app._set_status("Laufwerk-Datei gesperrt.", "ok")


class FachFenster(B.Fenster):
    """„Geheimfach…“: ein neues im freien Platz anlegen oder ein vorhandenes schützen. res: (Art, Schlüsselbund, Angaben). Nichts davon wird irgendwo gemerkt."""

    def __init__(self, w: InhaltFenster):
        from tropfen.gui.laufwerke import BundWahl, WhWahl
        super().__init__(w, "Geheimfach", 720, spaeter=True, rollen=True, app=w.app)
        self.res, self.platz, f = None, w.d.fach_platz(), self.innen
        B.text(f, _t("Ein Geheimfach ist ein zweites, verstecktes Laufwerk im freien Platz von „{0}“. Es bekommt einen eigenen Schlüsselbund. Beim Entsperren entscheidet der "
                     "Schlüsselbund: Der bisherige öffnet wie immer das Laufwerk, der neue das Geheimfach. Von außen ist es nicht zu erkennen, dort steht nur Zufall.")
               .replace("{0}", w.name)).pack(fill="x", pady=(0, 10))
        self.art = tk.StringVar(self, value="neu" if self.platz else "schutz")
        for wert, text in (("neu", "Ein neues Geheimfach anlegen"), ("schutz", "Es gibt schon eins, und ich will außen etwas speichern: schützen")):
            ttk.Radiobutton(f, text=text, value=wert, variable=self.art, command=self._zeigen, state="normal" if self.platz or wert == "schutz" else "disabled").pack(anchor="w", pady=2)
        if not self.platz: B.hinweis(f, "Für ein neues ist hier zu wenig Platz: Am Ende müssen mindestens 80 MB frei sein.", pady=(4, 0))
        k = B.karte(f, "Schlüsselbund für das Geheimfach – ein anderer als außen", pady=(10, 0)); self.bw = BundWahl(k, mit_staerke=True); self.bw.pack(fill="x")
        self.neu = ttk.Frame(f); self.groesse, self.zusatz = tk.StringVar(self, value=f"{max(80, int(self.platz * 0.7) >> 20)} MB"), tk.BooleanVar(self, value=w.d.lw.format == 6)
        z, _e = B.feldzeile(self.neu, "Größe:", self.groesse, 12, 14, dehnen=False); z.dazu(ttk.Label(z, text=_t("höchstens {0}").replace("{0}", f"{self.platz >> 20} MB"), foreground=theme.farbe("mut")))
        ttk.Checkbutton(self.neu, text="Vier Zusatz-Schichten über S3 legen (langsamer)", variable=self.zusatz).pack(anchor="w", pady=(4, 8))
        B.text(self.neu, "Wiederherstellungsschlüssel – falls der Schlüsselbund verloren geht:").pack(fill="x", pady=(0, 4))
        self.wh = WhWahl(self.neu, tk.StringVar(self, value="Notiz"), vorgabe="keiner"); self.wh.pack(fill="x")
        B.hinweis(self.neu, "Eine Datei damit verrät, dass es ein Geheimfach gibt. Darum ist hier „Keinen“ vorgewählt; dann ist der Schlüsselbund der einzige Weg hinein.", pady=(6, 0))
        B.text(self.neu, "Wichtig: Speichere außen danach nur noch wenig, oder schütze das Geheimfach vorher hier. Die Laufwerk-Datei zeigt den Platz weiter als frei an; wird er voll, "
                         "überschreibt sie das Geheimfach.", "warn").pack(fill="x", pady=(8, 0))
        self.hinweis = B.hinweis(f, "Tropfen legt dann nichts dorthin, wo das Geheimfach liegt – bis du die Laufwerk-Datei sperrst.", pady=(8, 0))
        self.k = B.knopfzeile(f, ("Abbrechen", self.destroy, "rechts"), ("Geheimfach anlegen", self._ok, "haupt")); self._zeigen(); self.modal()

    def _zeigen(self):
        neu = self.art.get() == "neu"
        if neu: self.neu.pack(fill="x", pady=(10, 0), before=self.k["Geheimfach anlegen"].master); self.hinweis.pack_forget()
        else: self.neu.pack_forget(); self.hinweis.pack(fill="x", pady=(8, 0), before=self.k["Geheimfach anlegen"].master)
        self.k["Geheimfach anlegen"].configure(text="Geheimfach anlegen" if neu else "Schützen"); B.anpassen(self)

    def _ok(self):
        from tropfen.gui.laufwerke import MIN_BITS_LAUFWERK
        o = {}
        try:
            bund = self.bw.bund()
            if self.art.get() == "neu":
                n = D.groesse_lesen(self.groesse.get())
                if not 80 << 20 <= n <= self.platz: raise ValueError(_t("Bitte eine Größe zwischen {0} und {1} angeben.").replace("{0}", "80 MB").replace("{1}", f"{self.platz >> 20} MB"))
                if self.bw.bits() < MIN_BITS_LAUFWERK: raise ValueError(_t("Dieser Schlüsselbund ist zu schwach für ein Laufwerk."))
                o = {"groesse": n, "zusatz": self.zusatz.get(), "ablage": self.wh.ablage()}
        except ValueError as ex: messagebox.showerror("Geheimfach", _t(klartext(ex)), parent=self); return
        if o and not o["ablage"].mit_wh and not messagebox.askyesno("Ohne Wiederherstellungsschlüssel", _t(
                "Ohne Wiederherstellungsschlüssel geht das Geheimfach NUR mit diesem Schlüsselbund auf. Geht er verloren, sind die Daten für immer weg.") + "\n\n" + _t("Weiter?"), parent=self): return
        self.res = self.art.get(), bund, o; self.destroy()


def vor_ende(app) -> bool:
    """Tropfen soll zugehen. False: Es sind noch geänderte Kopien da, und die Antwort war „Abbrechen“ – oder sie werden gerade zurückgelegt (dann geht es
       danach von selbst weiter)."""
    for w in offene(app):
        if not w._geaendert(): continue
        a = messagebox.askyesnocancel("Laufwerk-Datei", "Du hast angesehene Dateien geändert. Vor dem Schließen zurück ins Laufwerk legen?", parent=w)
        if a is None: return False
        if a: w.zuruecklegen(app._on_close); return False
        w._ansehen.clear()
    return True


def alle_zu(app, fragen: bool = False) -> int:
    """„Alles sperren“ und Programmende: jede offene Laufwerk-Datei sperren → so viele waren es"""
    l = offene(app)
    for w in l: w.zumachen(fragen)
    return len(l)


# ======================================================================================================
# Neue Laufwerk-Datei
# ======================================================================================================
def _ort_vorschlag(app) -> str:
    from tropfen.gui.laufwerke import standard_datei
    from tropfen.laufwerk import ablage
    ordner = app._dir() or next(iter(ablage.orte()), "") or os.path.expanduser("~"); stamm, ext = os.path.splitext(standard_datei()); n, p = 1, os.path.join(ordner, stamm + ext)
    while os.path.lexists(p): n += 1; p = os.path.join(ordner, f"{stamm}-{n}{ext}")
    return p


class NeuDialog(B.Fenster):
    def __init__(self, app):
        from tropfen.gui.laufwerke import BundWahl, WhWahl
        super().__init__(app, "Neue Laufwerk-Datei", 660, spaeter=True, rollen=True, app=app)
        self.app, f = app, self.innen
        B.text(f, "Eine Laufwerk-Datei ist wie ein Tresor in einer einzigen Datei: Ordner und Dateien liegen darin, alles geht durch S1 → S2 → S3. Du öffnest sie in Tropfen auf jedem "
                  "Gerät. Am PC mit Windows oder Linux kannst du sie auch als richtiges Laufwerk einbinden.").pack(fill="x", pady=(0, 10))
        self.name, self.pfad, self.groesse = tk.StringVar(self, value=_t("Tropfen")), tk.StringVar(self, value=_ort_vorschlag(app)), tk.StringVar(self, value="1 GB")
        B.feldzeile(f, "Name:", self.name, 30, 14)
        z, _e = B.feldzeile(f, "Datei:", self.pfad, 46, 14); z.dazu(ttk.Button(z, text="Anderer Ort…", command=self._ort))
        z = B.Fluss(f); z.pack(fill="x", pady=3); z.dazu(ttk.Label(z, text="Größe:", width=14), mit=True)
        z.dazu(ttk.Combobox(z, textvariable=self.groesse, values=[Text(g, g) for g in GROESSEN], width=12), links=0)
        self.platz = tk.StringVar(self); z.dazu(ttk.Label(z, textvariable=self.platz, foreground=theme.farbe("mut")))
        self.pfad.trace_add("write", lambda *_a: self._frei()); self._frei()
        ttk.Separator(f).pack(fill="x", pady=10); self.bw = BundWahl(f, mit_staerke=True); self.bw.pack(fill="x")
        if app._bund_name() in self.bw.liste: self.bw.wahl.set(app._bund_name()); self.bw._gewaehlt()
        ttk.Separator(f).pack(fill="x", pady=10)
        B.text(f, "Wiederherstellungsschlüssel – falls der Schlüsselbund verloren geht:").pack(fill="x", pady=(0, 4))
        self.wh = WhWahl(f, self.name); self.wh.pack(fill="x")
        self.fuellen, self.zusatz = tk.BooleanVar(self, value=False), tk.BooleanVar(self, value=False)
        ttk.Checkbutton(f, text="Leeren Platz mit Zufall füllen (dauert länger; dann sieht man der Datei nicht an, wie voll sie ist)", variable=self.fuellen).pack(anchor="w", pady=(12, 0))
        ttk.Checkbutton(f, text="Vier Zusatz-Schichten über S3 legen (langsamer)", variable=self.zusatz).pack(anchor="w", pady=(4, 0))
        B.knopfzeile(f, ("Abbrechen", self.destroy, "rechts"), ("Anlegen", self._ok, "haupt")); self.res = None
        self.modal()

    def _frei(self):
        n = I._platz(os.path.dirname(self.pfad.get()) or "."); self.platz.set(_t("frei: {0}").replace("{0}", human_size(n)) if n is not None else "")

    def _ort(self):
        p = filedialog.asksaveasfilename(title="Neue Laufwerk-Datei", parent=self, initialdir=os.path.dirname(self.pfad.get()) or None, initialfile=os.path.basename(self.pfad.get()), defaultextension=D.ENDUNG,
                                         filetypes=ARTEN[:1], confirmoverwrite=False)
        if p: roh(self.pfad, os.path.normpath(p))

    def _ok(self):
        from tropfen.gui.laufwerke import MIN_BITS_LAUFWERK
        try:
            pfad = os.path.abspath(self.pfad.get().strip()); groesse = D.groesse_lesen(self.groesse.get()); bund = self.bw.bund()
            if not self.pfad.get().strip() or not os.path.isdir(os.path.dirname(pfad)): raise ValueError(_t("Diesen Ordner gibt es nicht: {0}").replace("{0}", os.path.dirname(pfad)))
            if not pfad.lower().endswith(D.ENDUNG): pfad += D.ENDUNG
            if os.path.lexists(pfad): raise ValueError(_t("Diese Datei gibt es schon. Tropfen überschreibt sie nicht, bitte einen anderen Namen nehmen."))
            if groesse < D.KLEINSTE: raise ValueError(_t("Zu klein – eine Laufwerk-Datei braucht mindestens 64 MB."))
            if self.bw.bits() < MIN_BITS_LAUFWERK: raise ValueError(_t("Dieser Schlüsselbund ist zu schwach oder öffentlich bekannt. Lege auf der Seite „Schlüssel“ zuerst einen eigenen an."))
            ablage = self.wh.ablage(_t("Laufwerk-Datei: {0}").replace("{0}", pfad))
        except ValueError as ex: messagebox.showerror("Neue Laufwerk-Datei", _t(klartext(ex)), parent=self); return
        self.res = dict(pfad=pfad, groesse=groesse, name=self.name.get().strip() or "Tropfen", bund=bund, zusatz=self.zusatz.get(), fuellen=self.fuellen.get()), ablage
        self.destroy()


def neu(app):
    """Alles fragen, anlegen, Wiederherstellungsschlüssel zeigen, öffnen"""
    d = NeuDialog(app); d.warten()
    if not d.res: return
    a, ablage = d.res

    def fertig(tlw, err):
        if err is not None: ablage.zurueck(); app._fail("Neue Laufwerk-Datei", err); return
        app._remember_dir(a["pfad"])
        if ablage.mit_wh:
            from tropfen.gui.laufwerke import wh_zeigen
            wh_zeigen(app, a["name"], ablage.text, datei=ablage.pfad if ablage.da else "")
        InhaltFenster(app, tlw); app._set_status(_t("Laufwerk-Datei angelegt: {0}").replace("{0}", a["pfad"]), "ok")
    app._run_bg("Laufwerk-Datei anlegen …", lambda: D.neu(mit_wh=ablage.mit_wh, sichern=ablage.sichern if ablage.mit_wh else None, **a), fertig, sonst=lambda _g: ablage.zurueck())
