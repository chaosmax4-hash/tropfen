"""Oberfläche (3.9.7): einen Schlüsselbund auf mehrere Personen aufteilen („3 von 5“) und aus Teilen zusammensetzen. Rechnen: core/aufteilen.py."""
import os
import tkinter as tk
from tkinter import filedialog, ttk

from tropfen.core import aufteilen
from tropfen.data.bundle import bundle_from_json_text, bundle_to_json
from tropfen.data.fileio import write_private_file
from tropfen.errors import klartext
from tropfen.gui import bausteine as B, theme
from tropfen.i18n import t as _t


class AufteilenDialog:
    def __init__(self, app, bund: dict, name: str):
        self.app, self.bund, self.name = app, bund, name
        self.win, f = B.fenster(app, "Schlüsselbund aufteilen", 600)
        B.text(f, "Der Schlüsselbund kommt in mehrere Teile, zum Beispiel für fünf Personen oder fünf Orte. Erst genug davon zusammen ergeben ihn wieder; wer weniger "
                  "hat, erfährt nichts über ihn.").pack(fill="x")
        z = B.Fluss(f); z.pack(fill="x", pady=(12, 0)); zahlen = [str(i) for i in range(2, 11)]
        self.n, self.k = tk.StringVar(value="5"), tk.StringVar(value="3")
        z.dazu(ttk.Label(z, text="Teile:"), mit=True); z.dazu(ttk.Combobox(z, textvariable=self.n, values=zahlen, width=5, state="readonly"), links=0)
        z.dazu(ttk.Label(z, text="Davon nötig:"), links=16, mit=True); z.dazu(ttk.Combobox(z, textvariable=self.k, values=zahlen, width=5, state="readonly"), links=0)
        B.hinweis(f, "Gib jedem nur einen Teil und schicke nie alle über denselben Weg. Der Schlüsselbund selbst bleibt, wie er ist.", pady=(8, 0))
        self.stand = tk.StringVar(value=""); B.meldung(f, self.stand, pady=(8, 0))
        B.knopfzeile(f, ("Teile speichern…", self.speichern, "haupt"), ("Als Karten drucken…", self.drucken), ("Schließen", self.win.destroy, "rechts"))

    def _teile(self) -> tuple:
        """(k, n, Teile, Kennung) – ValueError mit einem Satz"""
        k, n = int(self.k.get()), int(self.n.get())
        if k > n: raise ValueError("Es können nicht mehr Teile nötig sein, als es gibt.")
        teile = aufteilen.aufteilen(bundle_to_json(dict(self.bund, **({"name": self.name} if self.name else {}))), k, n)
        return k, n, teile, aufteilen.kennung_text(aufteilen.lesen(teile[0])[0])

    def drucken(self):
        """(3.9.7) Jeden Teil auf eine eigene Karte"""
        from tropfen.app.notfallkarte import teil_karte
        from tropfen.gui.kartendlg import drucken
        try: k, n, teile, kennung = self._teile()
        except ValueError as e: self.stand.set(f"Achtung: {klartext(e)}"); return
        drucken(self.win, [teil_karte(code, nr, n, k, kennung) for nr, code in enumerate(teile, 1)])
        self.stand.set(f"{n} Karten. Gib jedem eine; {k} davon ergeben den Schlüsselbund wieder.")

    def speichern(self):
        k, n = int(self.k.get()), int(self.n.get())
        if k > n: self.stand.set("Es können nicht mehr Teile nötig sein, als es gibt."); return
        ordner = filedialog.askdirectory(title="Ordner für die Teile wählen", initialdir=self.app._dir(), parent=self.win)
        if not ordner: return
        try:
            (_k, _n, teile, kennung), gut = self._teile(), []
            for nr, code in enumerate(teile, 1):
                p = os.path.join(ordner, aufteilen.dateiname(nr, n, kennung)); write_private_file(p, aufteilen.als_text(code, nr, n, k, kennung)); gut.append(p)
        except (OSError, ValueError) as e: self.stand.set(f"Achtung: {klartext(e)}"); return
        self.stand.set(f"{n} Teile gespeichert in {ordner}. Gib jedem einen; {k} davon ergeben den Schlüsselbund wieder.")
        self.app._result(gut[0])


class ZusammenDialog:
    def __init__(self, app):
        self.app, self.teile = app, []
        self.win, f = B.fenster(app, "Aus Teilen zusammensetzen", 620, 420, mindest=(420, 320))
        B.text(f, "Wähle die Dateien mit den Teilen oder füge ihren Text ein. Sobald genug da sind, setzt Tropfen den Schlüsselbund zusammen.").pack(fill="x")
        self.feld = tk.Text(f, height=7, wrap="word", font=theme.schrift("eingabe")); self.feld.pack(fill="both", expand=True, pady=(10, 0))
        self.feld.bind("<KeyRelease>", lambda _e: self.pruefen()); self.feld.bind("<<Paste>>", lambda _e: self.win.after(50, self.pruefen))
        self.stand = tk.StringVar(value=""); B.meldung(f, self.stand, pady=(8, 0))
        k = B.knopfzeile(f, ("Dateien wählen…", self.waehlen), ("Aus Foto oder Scan…", self.bild), ("Zusammensetzen", self.fertig, "haupt"), ("Schließen", self.win.destroy, "rechts"))
        self.btn = k["Zusammensetzen"]; self.pruefen()

    def waehlen(self):
        for p in filedialog.askopenfilenames(title="Teile wählen", initialdir=self.app._dir(), filetypes=[("Text", ".txt"), ("Alle Dateien", "*.*")], parent=self.win) or ():
            if not p: continue
            try:
                if os.path.getsize(p) > 1 << 20: raise ValueError("Das ist kein Teil eines Schlüsselbunds.")
                with open(p, "rb") as f: t = f.read().decode("utf-8-sig", "replace")
                codes = [z for z in aufteilen.lesen(t) if "fehler" not in z]
                if not codes: raise ValueError("Das ist kein Teil eines Schlüsselbunds.")
            except (OSError, ValueError) as e: satz = f"{os.path.basename(p)}: {_t(klartext(e))}"; self.stand.set(f"Achtung: {satz}"); return
            self.feld.insert("end", t.strip() + "\n\n")
        self.pruefen()

    def bild(self):
        """(3.9.7) Fotos oder Scans der gedruckten Karten"""
        from tropfen.gui.kartendlg import aus_bild
        t = aus_bild(self.win)
        if t: self.feld.insert("end", t.strip() + "\n\n"); self.pruefen()

    def pruefen(self):
        self.teile = aufteilen.lesen(self.feld.get("1.0", "end-1c")); st = aufteilen.stand(self.teile); genug = any(len(x["da"]) >= x["k"] for x in st.values())
        satz = " ".join(_t(f"Da sind {len(x['da'])} von {x['k']} nötigen Teilen (Nummer {', '.join(map(str, sorted(x['da'])))}).") for x in st.values())
        kaputt = [t["fehler"] for t in self.teile if "fehler" in t]
        self.stand.set(" ".join(filter(None, [satz, _t(kaputt[0]) if kaputt else ""])) or _t("Noch kein Teil da."))
        self.btn.configure(state="normal" if genug else "disabled")

    def fertig(self):
        try:
            text = aufteilen.zusammensetzen(self.teile); d, warn = bundle_from_json_text(text)
        except ValueError as e: self.stand.set(f"Achtung: {klartext(e)}"); return
        if self.app._apply_bundle(d, warn, _t("aus Teilen zusammengesetzt")):
            self.win.destroy()
            if not warn: self.app._set_status("Der Schlüsselbund ist wieder da und eingesetzt. Mit „Speichern als…“ bleibt er auf diesem Gerät.", "ok")
