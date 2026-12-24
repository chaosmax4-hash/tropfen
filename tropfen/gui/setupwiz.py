"""Einrichtungshilfe Live-Link (Punkt 43): Ausgang wählen, Schleifentest (Ausgang -> Eingang) und Ergebnis mit Tipps.
Gleicher Schleifentest wie im Discord-Plugin (tropfen/audio/looptest.py = discord/src/looptest.js)."""
import threading
import tkinter as tk
from tkinter import ttk

from tropfen.audio import looptest
from tropfen.gui import bausteine as B
from tropfen.i18n import t as _t

STEPS = ("Damit prüfst du, ob der Ton wirklich ankommt – ohne die Gegenstelle:",
         "1.  „Senden an“: wohin Tropfen sendet. Für Discord und Spiele das virtuelle Kabel „CABLE Input“, für Funk die Soundkarte am Funkgerät.",
         "2.  „Prüfen über“: wo das Gesendete wieder ankommt. Beim Kabel ist das „CABLE Output“, bei einer Soundkarte ihr Eingang (Kabel von "
         "Line-Out nach Line-In).",
         "3.  „Test starten“: Tropfen spielt 2 Sekunden Prüftöne und hört mit.")


def _guess(names, *words):
    for w in words:
        for n in names:
            if w in n.lower(): return n
    return ""


class SetupWizard(B.Fenster):
    def __init__(self, app, bar):
        super().__init__(app, "Live-Funk einrichten und testen", 600)
        self.app, self.bar = app, bar
        f = self.innen
        for zeile in STEPS: B.text(f, zeile).pack(fill="x", pady=(0, 4))
        devs = list(getattr(bar, "devices", []) or [])
        self.ins = [n for _i, n, ci, _co, _s in devs if ci > 0]
        self.outs = [n for _i, n, _ci, co, _s in devs if co > 0]
        self.out = tk.StringVar(value=_guess(self.outs, "cable input", "blackhole", "tropfen") or bar.out_name.get())
        self.inp = tk.StringVar(value=_guess(self.ins, "cable output", "blackhole", "tropfen") or bar.in_name.get())
        for name, var, werte in (("Senden an:", self.out, self.outs), ("Prüfen über:", self.inp, self.ins)):
            z = B.Fluss(f); z.pack(fill="x", pady=3)
            z.dazu(ttk.Label(z, text=name, width=14), mit=True)
            z.dazu(ttk.Combobox(z, textvariable=var, values=werte, state="readonly", width=44), links=0, dehnen=True)
        self.res = tk.StringVar(value="" if devs else _t("Keine Ton-Geräte gefunden. Im Hauptfenster „Geräte neu suchen“ drücken."))
        B.text(f, textvariable=self.res).pack(fill="x", pady=(8, 0))
        self.btn = B.knopfzeile(f, ("Test starten", self.run, "haupt"), ("Übernehmen", self.take), ("Schließen", self.destroy, "rechts"))["Test starten"]

    def _index(self, name, inp):
        for i, n, ci, co, _s in getattr(self.bar, "devices", []):
            if n == name and (ci if inp else co) > 0: return i
        return None

    def run(self):
        lw = getattr(self.bar, "lw", None)
        if lw is not None and lw.alive() and getattr(lw, "runner", None) is not None:
            self.res.set(_t("Die Soundkarte wird gerade benutzt ({0}) – dort erst „Stopp“.").replace("{0}", "Live")); return
        o, i = self._index(self.out.get(), False), self._index(self.inp.get(), True)
        if o is None or i is None:
            self.res.set(_t("Bitte beide Geräte wählen.")); return
        self.btn.configure(state="disabled"); self.res.set(_t("Prüftöne laufen …"))

        box = []

        def work():
            try: box.append(looptest.run_sounddevice(o, i))
            except Exception as e: box.append({"fehler": str(e)})
        threading.Thread(target=work, daemon=True).start()

        def poll():                                       # Ergebnis im Tk-Hauptthread abholen
            if box: self.show(box[0])
            else: self.after(100, poll)
        self.after(100, poll)

    def show(self, r):
        try: self.btn.configure(state="normal")
        except tk.TclError: return
        if "fehler" in r:
            self.res.set(_t("Test nicht möglich: {0}").replace("{0}", r["fehler"])); return
        self.last = r
        self.res.set("\n".join([looptest.summary(r)] + ["•  " + _t(x) for x in r["tipps"]]))
        B.anpassen(self)

    def take(self):
        if self.out.get(): self.bar.out_name.set(self.out.get())
        try: self.app.save_settings()
        except Exception: pass
        self.app._set_status("Einrichtung übernommen: Senden an „{0}“.".replace("{0}", self.out.get()), "ok")
        self.destroy()


def open_wizard(app, bar):
    return SetupWizard(app, bar)
