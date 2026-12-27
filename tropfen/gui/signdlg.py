"""Oberfläche (3.9.7): Unterschriften – die eigene und die der anderen. Rechnen: core/signatur.py, Ablage: data/signaturen.py."""
import tkinter as tk
from tkinter import messagebox, ttk

from tropfen.core import signatur
from tropfen.data import signaturen
from tropfen.errors import klartext
from tropfen.gui import bausteine as B, mass, syncdlg, theme
from tropfen.gui.korbdlg import _liste
from tropfen.i18n import Text, t as _t


class SigZeile:
    """Zeile unter einem Ergebnis: von wem ist es unterschrieben? Mit Knopf, um eine neue Unterschrift zu merken oder zu vergleichen."""

    def __init__(self, app, eltern, pady=(6, 0)):
        self.app, self.pady, self.erg = app, pady, None
        self.z = B.Fluss(eltern); self.txt = tk.StringVar(value="")
        self.lbl = self.z.dazu(ttk.Label(self.z, textvariable=self.txt, wraplength=mass.px(620), justify="left"))
        self.knopf = self.z.dazu(ttk.Button(self.z, text="Merken…", command=self._merken))

    def zeige(self, erg=None):
        """erg: Ergebnis von signatur.pruefen, None = keine Unterschrift (dann ist die Zeile weg)."""
        self.erg = erg; satz, art = signaturen.zeile(erg, self.app._kontakt_dir())
        self.text(satz, art)
        if erg and art == "warn":
            self.knopf.configure(text=_t("Merken…" if erg["pk"] not in signaturen.laden(self.app._kontakt_dir())["bekannt"] else "Vergleichen…")); self.z.zeigen(self.knopf)

    def text(self, satz: str, art: str = "mut"):
        self.txt.set(satz); self.z.weg(self.knopf)
        if not satz: self.z.pack_forget(); return
        self.lbl.configure(foreground=theme.farbe(art)); self.z.pack(fill="x", pady=self.pady)

    def _merken(self):
        if self.erg: MerkenDialog(self.app, self.erg["pk"], lambda: self.zeige(self.erg))


class MerkenDialog:
    def __init__(self, app, pk: str, fertig=None):
        self.app, self.pk, self.fertig, self.ordner = app, pk, fertig, app._kontakt_dir()
        alt = signaturen.laden(self.ordner)["bekannt"].get(pk)
        self.win, f = B.fenster(app, "Unterschrift merken", 560)
        B.text(f, "Von wem ist diese Unterschrift? Danach steht der Name bei allem, was damit unterschrieben ist.").pack(fill="x")
        self.name = tk.StringVar(value=alt["name"] if alt else ""); _z, feld = B.feldzeile(f, "Name:", self.name, 30, 12, pady=(10, 4))
        z = B.Fluss(f); z.pack(fill="x"); z.dazu(ttk.Label(z, text="Kennung:", width=12), mit=True)
        z.dazu(ttk.Label(z, text=signatur.kennung(pk), font=theme.schrift("mono")), links=0)
        self.haken = tk.BooleanVar(value=bool(alt and alt["verglichen"]))
        ttk.Checkbutton(f, text="Wir haben die Kennung verglichen, sie ist bei beiden gleich", variable=self.haken).pack(anchor="w", pady=(8, 0))
        B.hinweis(f, "Am sichersten am Telefon oder nebeneinander: Der andere liest seine Kennung vor (Seite „Schlüssel“ → „Unterschriften…“). Ohne "
                     "Vergleich weißt du nur, dass es immer derselbe Absender ist.", pady=(4, 0))
        self.stand = tk.StringVar(value=""); B.meldung(f, self.stand, "err")
        B.knopfzeile(f, ("Merken", self.ok, "haupt"), ("Abbrechen", self.win.destroy, "rechts"))
        feld.bind("<Return>", lambda _e: self.ok()); feld.focus_set()

    def ok(self):
        if not self.name.get().strip(): self.stand.set("Bitte einen Namen eingeben."); return
        try: signaturen.merken(self.pk, self.name.get(), self.haken.get(), self.ordner)
        except (OSError, ValueError) as e: self.stand.set(klartext(e)); return
        self.win.destroy(); self.app.signatur_neu(); syncdlg.auto_sync(self.app, self.ordner)
        if self.fertig: self.fertig()


class SignaturDialog:
    def __init__(self, app, ordner: str):
        self.app, self.ordner = app, ordner
        self.win, f = B.fenster(app, "Unterschriften", 720, 560, mindest=(440, 380))
        B.text(f, "Ein gemeinsamer Schlüsselbund zeigt nur, dass jemand aus eurer Runde geschrieben hat. Mit einer Unterschrift sieht der andere, dass es "
                  "wirklich von dir ist und unterwegs niemand etwas geändert hat. Fälschen kann sie niemand, auch nicht mit demselben Schlüsselbund.").pack(fill="x")
        k = B.karte(f, "Deine Unterschrift", pady=(12, 12))
        self.ich = tk.StringVar(value=""); z = B.Fluss(k); z.pack(fill="x")
        z.dazu(ttk.Label(z, text="Kennung:"), mit=True); z.dazu(ttk.Label(z, textvariable=self.ich, font=theme.schrift("mono")), links=0)
        z = B.Fluss(k); z.pack(fill="x", pady=(8, 0)); self.z = z
        self.neu_txt = tk.StringVar(value="")
        self.neu_btn = z.dazu(ttk.Button(z, textvariable=self.neu_txt, command=self.neu, style="Haupt.TButton"))
        self.kopie_btn = z.dazu(ttk.Button(z, text="Kennung kopieren", command=self.kopieren)); self.weg_btn = z.dazu(ttk.Button(z, text="Löschen…", command=self.loeschen))
        B.hinweis(k, "Deine Unterschrift bleibt auf deinen Geräten; der Geräte-Sync überträgt sie verschlüsselt. Hast du auf einem anderen Gerät schon eine, "
                     "gleiche zuerst ab, statt eine zweite anzulegen.", pady=(8, 0))
        ttk.Label(f, text="Unterschriften der anderen:").pack(anchor="w")
        self.tab = _liste(f, (("name", "Name", 190), ("kennung", "Kennung", 290), ("verglichen", "Verglichen", 110)), 6)
        self.tab.bind("<<TreeviewSelect>>", lambda _e: self._knoepfe()); self.tab.bind("<Double-1>", lambda _e: self.aendern())
        self.stand = tk.StringVar(value=""); B.meldung(f, self.stand, pady=(8, 0))
        k = B.knopfzeile(f, ("Ändern…", self.aendern), ("Entfernen…", self.entfernen), ("Schließen", self.win.destroy, "rechts"))
        self.um_btn, self.raus_btn = k["Ändern…"], k["Entfernen…"]
        self.zeigen()

    def zeigen(self):
        try: self.d = signaturen.laden(self.ordner)
        except (OSError, ValueError) as e: self.d = {"ich": None, "bekannt": {}}; self.stand.set(f"Achtung: {klartext(e)}")
        ich = self.d["ich"]
        self.ich.set(signatur.kennung(signatur.oeffentlich(ich["geheim"])) if ich else _t("noch keine")); self.neu_txt.set(_t("Neu anlegen…" if ich else "Unterschrift anlegen"))
        for b in (self.kopie_btn, self.weg_btn): (self.z.zeigen if ich else self.z.weg)(b)
        self.tab.delete(*self.tab.get_children())
        for pk, x in sorted(self.d["bekannt"].items(), key=lambda kv: kv[1]["name"].casefold()):
            self.tab.insert("", "end", iid=pk, values=(Text(x["name"], x["name"]), signatur.kennung(pk), _t("ja" if x["verglichen"] else "noch nicht")))
        self._knoepfe()

    def _knoepfe(self):
        an = "normal" if self.tab.selection() else "disabled"
        for b in (self.um_btn, self.raus_btn): b.configure(state=an)

    def _tun(self, fn, satz: str):
        try: fn()
        except (OSError, ValueError, RuntimeError) as e: self.stand.set(f"Achtung: {klartext(e)}"); return
        self.stand.set(satz); self.zeigen(); self.app.signatur_neu(); syncdlg.auto_sync(self.app, self.ordner)

    def neu(self):
        if self.d["ich"] and not messagebox.askyesno("Neue Unterschrift", "Eine neue Unterschrift ersetzt deine bisherige. Die anderen kennen die neue noch nicht und müssen sie erst "
                                                     "wieder vergleichen. Fortfahren?", parent=self.win): return
        self._tun(lambda: signaturen.anlegen(self.ordner), "Deine Unterschrift ist fertig. Ab jetzt unterschreibt Tropfen deine Nachrichten und Dateien.")

    def kopieren(self):
        if B.kopieren(self.app, self.ich.get()): self.stand.set("Kennung kopiert. Sie ist nicht geheim.")

    def loeschen(self):
        if messagebox.askyesno("Unterschrift löschen", "Deine Unterschrift löschen, auch auf den Geräten im Geräte-Sync? Was du schon unterschrieben hast, bleibt gültig.", parent=self.win):
            self._tun(lambda: signaturen.loeschen(self.ordner), "Deine Unterschrift ist gelöscht.")

    def aendern(self):
        s = self.tab.selection()
        if s: MerkenDialog(self.app, s[0], self.zeigen)

    def entfernen(self):
        s = self.tab.selection()
        if s and messagebox.askyesno("Unterschrift entfernen", f"„{self.d['bekannt'][s[0]]['name']}“ aus der Liste nehmen? Was damit unterschrieben ist, gilt dann wieder als unbekannt.", parent=self.win):
            self._tun(lambda: signaturen.vergessen(s[0], self.ordner), "Entfernt.")
