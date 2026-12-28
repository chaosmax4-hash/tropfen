"""Kopierter Text (3.9.7): das kleine Fenster für jedes Programm am PC – dasselbe wie die Kachel „Kopierter Text“ am Handy (ImText.java). Man kopiert Text und drückt
   die Taste, die überall gilt, oder wählt es am Symbol neben der Uhr („tropfen kopiert“ tut dasselbe). Einen Tropfen-Code liest es gleich, anderen Text
   verschlüsselt es und kopiert den Code zum Einfügen. Was dabei zu tun ist, steht in app/imtext.py. Das Hauptfenster bleibt, wo es ist."""
import tkinter as tk
from tkinter import ttk

from tropfen.app import imtext
from tropfen.gui import bausteine as B, theme, tresordlg

ZU_NACH = 2500                                                     # ms: So lange steht „Verschlüsselt und kopiert“ da, damit man gleich einfügen kann


class KopiertFenster(B.Fenster):
    def __init__(self, app, text: str):
        super().__init__(app, "Kopierter Text", 480, allein=True); self.app, self.klar, self.texte, self.wahl = app, text, {}, None
        self.mitte = ttk.Frame(self.innen); self.mitte.pack(fill="both", expand=True); self._warten(); self._rechnen("lage", "", self._lage)

    def _rechnen(self, was, name, fertig):
        """Einer der Schritte im Hintergrund: Argon2id dauert, das Fenster soll dabei nicht stehen"""
        def da(r, e):
            if not self.winfo_exists(): return
            if e is not None or "fehler" in r: self._satz(str(e) if e is not None else r["fehler"], "err"); self._zu("haupt")
            else: fertig(r)
            B.anpassen(self)
        tresordlg._bg(self, lambda: imtext.auftrag(was, self.klar, name), da)

    # ---- was im Fenster steht
    def _leer(self):
        for w in self.mitte.winfo_children(): w.destroy()
        B.leer(self.mitte)

    def _warten(self): self._leer(); B.text(self.mitte, "Einen Moment …").pack(fill="x")
    def _satz(self, satz, rolle=""): self._leer(); B.text(self.mitte, satz, rolle, breite=440).pack(fill="x")
    def _zu(self, *art): return self._knoepfe(("Schließen", self.destroy, *art))

    def _knoepfe(self, *k):
        da = B.knopfzeile(self.mitte, *k); tun = {str(da[name]): befehl for name, befehl, *_art in k}; next(iter(da.values())).focus_set()
        self.bind("<Return>", lambda e: tun.get(str(e.widget), k[0][1])()); return da

    def _lage(self, r):
        self.texte = r["texte"]
        if r["tun"] == "lesen": self._rechnen("lesen", "", self._gelesen); return
        if r["tun"] == "schreiben": self._schreiben(r); return
        self._satz(r["satz"])
        if r["tun"] == "auf": self._knoepfe(("Tropfen öffnen", self._auf, "haupt"), ("Schließen", self.destroy))
        else: self._zu("haupt")

    def _auf(self):
        """Gesperrt: im Hauptfenster entsperren, danach geht es hier weiter"""
        app, text = self.app, self.klar; self.destroy(); app.fenster_zeigen(); weiter = lambda: zeigen(app, text)
        if not app.wache.spaeter(weiter) and app._entsperrt(weiter): weiter()

    def _gelesen(self, r):
        self._leer(); klar = r["text"]; zeilen = sum(1 + len(z) // 52 for z in klar.split("\n"))
        rahmen = ttk.Frame(self.mitte); rahmen.pack(fill="both", expand=True); t = tk.Text(rahmen, height=min(14, max(2, zeilen)), width=52, wrap="word", font=theme.schrift("text"))
        t.insert("1.0", klar); t.configure(state="disabled"); B.mit_leiste(t); B.text(self.mitte, r["satz"], "mut", breite=440).pack(fill="x", pady=(8, 0))
        k = self._knoepfe(("Kopieren", lambda: self._kopieren(klar), "haupt"), ("Schließen", self.destroy)); self.k_kopieren = k["Kopieren"]

    def _kopieren(self, klar): self.k_kopieren.configure(text="Kopiert." if B.kopieren(self.app, klar, geheim=True) else "Noch einmal kopieren")

    def _schreiben(self, r):
        self._leer(); B.text(self.mitte, r["vorschau"], breite=440).pack(fill="x", pady=(0, 10)); z = B.Fluss(self.mitte); z.pack(fill="x")
        z.dazu(ttk.Label(z, text="Schlüsselbund:"), mit=True); w = self.wahl = z.dazu(ttk.Combobox(z, state="readonly", width=28, values=r["namen"])); w.current(r["gewaehlt"])
        warnung = B.text(self.mitte, "Achtung: Dieser Schlüsselbund ist leicht zu erraten.", "warn", breite=440)

        def gewaehlt(_e=None):
            if r["schwach"][w.current()]: warnung.pack(fill="x", pady=(6, 0), after=z)
            else: warnung.pack_forget()
            B.anpassen(self)
        w.bind("<<ComboboxSelected>>", gewaehlt); gewaehlt()
        self._knoepfe(("Verschlüsseln", lambda: (name := r["namen"][w.current()], self._warten(), self._rechnen("schreiben", name, self._fertig)), "haupt"), ("Schließen", self.destroy))

    def _fertig(self, r):
        if not B.kopieren(self.app, r["text"]): self._satz("Ein anderes Programm hält die Zwischenablage gerade fest. Versuche es noch einmal.", "err"); self._zu("haupt"); return
        self._satz("Verschlüsselt und kopiert. Füge den Code jetzt in der anderen App ein.", "ok"); self._zu("haupt"); self.after(ZU_NACH, self.destroy)


def zeigen(app, text: str):
    """Das kleine Fenster für diesen Text; ein altes geht dafür zu"""
    alt = getattr(app, "_kopiert", None)
    if alt is not None and alt.winfo_exists(): alt.destroy()
    app._kopiert = KopiertFenster(app, text); return app._kopiert


def oeffnen(app):
    """Für das, was gerade in der Zwischenablage liegt"""
    from tropfen.gui.app import _qr_link
    try: text = app.clipboard_get()
    except tk.TclError: text = ""
    if _qr_link(text):                                             # Einmal-QR-Link aus der Handy-Kamera: ein Schlüsselbund, keine Nachricht
        from tropfen.gui import qrdlg
        app._aus_der_leiste(lambda: qrdlg.import_text(app, text.strip())); return None
    return zeigen(app, text)
