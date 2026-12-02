"""Einrichtungshilfe Live-Link (Punkt 43): Ausgang wählen, Schleifentest (Ausgang -> Eingang) und Ergebnis mit Tipps.
Gleicher Schleifentest wie im Discord-Plugin (tropfen/audio/looptest.py = discord/src/looptest.js)."""
import threading
import tkinter as tk
from tkinter import ttk

from tropfen.audio import looptest
from tropfen.i18n import t as _t

STEPS = ("1. „Senden an“: wohin Tropfen sendet – für Discord/Spiele das virtuelle Kabel „CABLE Input“, für Funk die Soundkarte "
         "am Funkgerät.\n2. „Prüfen über“: wo das Gesendete wieder ankommt – beim Kabel „CABLE Output“, bei einer Soundkarte deren "
         "Eingang (Kabel Line-Out → Line-In) oder ein zweites Gerät.\n3. „Schleifentest“: Tropfen spielt 2 Sekunden Prüftöne und hört mit.")


def _guess(names, *words):
    for w in words:
        for n in names:
            if w in n.lower(): return n
    return ""


class SetupWizard(tk.Toplevel):
    def __init__(self, app, bar):
        super().__init__(app)
        self.app, self.bar = app, bar
        self.title("Einrichtungshilfe Live-Link")
        f = ttk.Frame(self, padding=10); f.pack(fill="both", expand=True)
        ttk.Label(f, text=STEPS, wraplength=560, justify="left").pack(anchor="w")
        devs = list(getattr(bar, "devices", []) or [])
        self.ins = [n for _i, n, ci, _co, _s in devs if ci > 0]
        self.outs = [n for _i, n, _ci, co, _s in devs if co > 0]
        g = ttk.Frame(f); g.pack(fill="x", pady=8)
        ttk.Label(g, text="Senden an:").grid(row=0, column=0, sticky="w")
        self.out = tk.StringVar(value=_guess(self.outs, "cable input", "blackhole", "tropfen") or bar.out_name.get())
        ttk.Combobox(g, textvariable=self.out, values=self.outs, state="readonly", width=44).grid(row=0, column=1, padx=4, pady=2)
        ttk.Label(g, text="Prüfen über:").grid(row=1, column=0, sticky="w")
        self.inp = tk.StringVar(value=_guess(self.ins, "cable output", "blackhole", "tropfen") or bar.in_name.get())
        ttk.Combobox(g, textvariable=self.inp, values=self.ins, state="readonly", width=44).grid(row=1, column=1, padx=4, pady=2)
        row = ttk.Frame(f); row.pack(fill="x")
        self.btn = ttk.Button(row, text="▶ Schleifentest", command=self.run); self.btn.pack(side="left")
        ttk.Button(row, text="Übernehmen", command=self.take).pack(side="left", padx=6)
        ttk.Button(row, text="Schließen", command=self.destroy).pack(side="right")
        self.res = tk.StringVar(value="" if devs else _t("Keine Geräte gefunden – „Geräte neu einlesen“ oder sounddevice installieren."))
        ttk.Label(f, textvariable=self.res, wraplength=560, justify="left").pack(anchor="w", pady=(8, 0))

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
            self.res.set(_t("Schleifentest nicht möglich: {0}").replace("{0}", r["fehler"])); return
        self.last = r
        self.res.set("\n".join([looptest.summary(r)] + ["• " + _t(x) for x in r["tipps"]]))

    def take(self):
        if self.out.get(): self.bar.out_name.set(self.out.get())
        try: self.app.save_settings()
        except Exception: pass
        self.app._set_status("Einrichtung übernommen: Senden an „{0}“.".replace("{0}", self.out.get()), "ok")
        self.destroy()


def open_wizard(app, bar):
    return SetupWizard(app, bar)
