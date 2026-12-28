"""Fenster mit allen gespeicherten Schlüsselbunden (3.9.7): suchen, sortieren, umbenennen – und „Für wen noch?“, wenn eine Datei für mehrere sein soll."""
import tkinter as tk
from tkinter import simpledialog, ttk

from tropfen.core.keys import estimate_bits, s3_bits
from tropfen.data import kontakte, lwbunde
from tropfen.data.bundle import fingerprint_known
from tropfen.errors import klartext
from tropfen.gui import bausteine as B, mass, syncdlg
from tropfen.i18n import Text, t as _t


def eintraege(ordner: str) -> list:
    """[{name, abdruck, seit („2026-12-24“), monate, bits}] aller lesbaren Schlüsselbunde"""
    aus = []
    for name, pw, pfad in kontakte.list_all(ordner):
        try: d, _w = kontakte.load(name, ordner)
        except (KeyError, ValueError, OSError): continue
        seit = kontakte.erstellt(pfad)
        aus.append(dict(name=name, abdruck=fingerprint_known(pw) or "", seit=seit[:10], monate=kontakte.monate_alt(seit),
                        bits=min(estimate_bits(d["s1_master"]), estimate_bits(d["s2_master"]), s3_bits(d["s3_master"], d["extra_text"])[0])))
    return aus


def _tag(iso: str) -> str: return ".".join(reversed(iso.split("-"))) if iso else "–"


class Liste:
    """Tabelle mit Suchfeld. Klick auf eine Überschrift sortiert danach (noch einmal: umgekehrt). haken: mehrere wählbar, mit Häkchen vorn."""
    SPALTEN = (("name", "Name", 230), ("abdruck", "Fingerabdruck", 190), ("seit", "Seit", 95), ("bits", "Stärke", 90))

    def __init__(self, eltern, daten: list, hoehe: int = 9, haken=None, wechsel=None):
        self.daten, self.haken, self.wechsel, self.nach, self.rueck = daten, haken, wechsel or (lambda: None), "name", False
        z = B.Fluss(eltern); z.pack(fill="x", pady=(10, 0))
        self.suche = tk.StringVar(value=""); self.suche.trace_add("write", lambda *_a: self.zeigen())
        z.dazu(ttk.Label(z, text="Suchen:"), mit=True); self.feld = z.dazu(ttk.Entry(z, textvariable=self.suche, width=30), dehnen=True)
        body = ttk.Frame(eltern); body.pack(fill="both", expand=True, pady=(8, 0))
        self.tab = ttk.Treeview(body, columns=[s[0] for s in self.SPALTEN], show="headings", selectmode="browse", height=hoehe)
        for c, name, b in self.SPALTEN:
            self.tab.heading(c, text=_t(name), anchor="w", command=lambda c=c: self.sortieren(c)); self.tab.column(c, width=mass.px(b), anchor="w")
        B.mit_leiste(self.tab)
        self.tab.bind("<<TreeviewSelect>>", lambda _e: self.wechsel())
        if haken is not None:
            self.tab.bind("<ButtonRelease-1>", lambda e: self.umschalten(self.tab.identify_row(e.y)) if self.tab.identify_region(e.x, e.y) != "heading" else None)
            self.tab.bind("<space>", lambda _e: self.umschalten(self.gewaehlt()))
        self.zeigen()

    def sortieren(self, spalte: str):
        self.rueck = not self.rueck if spalte == self.nach else False
        self.nach = spalte; self.zeigen()

    def zeigen(self):
        da, q = self.gewaehlt(), self.suche.get().strip().casefold()
        l = [d for d in self.daten if q in d["name"].casefold() or q and q.replace("-", "") in d["abdruck"].replace("-", "").casefold()]
        l.sort(key=lambda d: d["name"].casefold())
        if self.nach != "name": l.sort(key=lambda d: d[self.nach])
        if self.rueck: l.reverse()
        self.tab.delete(*self.tab.get_children())
        for d in l:
            name = d["name"] if self.haken is None else ("☑ " if d["name"] in self.haken else "☐ ") + d["name"]
            self.tab.insert("", "end", iid=d["name"], values=(Text(name, name), d["abdruck"] or _t("noch nicht berechnet"), _tag(d["seit"]), _t("≈ {0} Bit").replace("{0}", f"{d['bits']:.0f}")))
        if da and self.tab.exists(da): self.tab.selection_set(da)
        self.wechsel()

    def gewaehlt(self) -> str:
        s = self.tab.selection(); return s[0] if s else ""

    def umschalten(self, name: str):
        if not name: return
        self.haken.symmetric_difference_update({name}); self.zeigen()


class AlleDialog:
    """Seite „Schlüssel“ → „Alle anzeigen…“"""

    def __init__(self, app, ordner: str):
        self.app, self.ordner = app, ordner
        self.win, f = B.fenster(app, "Gespeicherte Schlüsselbunde", 720, 480, mindest=(420, 340))
        B.text(f, "Klick auf eine Überschrift sortiert. „Seit“ sagt, wie lange es den Schlüsselbund gibt – nach ein bis zwei Jahren lohnt sich ein neuer.").pack(fill="x")
        self.liste = Liste(f, eintraege(ordner), 10, wechsel=self._knoepfe)
        self.liste.tab.bind("<Double-1>", lambda _e: self.benutzen())
        self.stand = tk.StringVar(value=""); B.meldung(f, self.stand, pady=(8, 0))
        k = B.knopfzeile(f, ("Benutzen", self.benutzen, "haupt"), ("Umbenennen…", self.umbenennen), ("Löschen…", self.loeschen), ("Schließen", self.win.destroy, "rechts"))
        self.knoepfe = [k[n] for n in ("Benutzen", "Umbenennen…", "Löschen…")]; self._knoepfe()

    def _knoepfe(self):
        for b in getattr(self, "knoepfe", ()): b.configure(state="normal" if self.liste.gewaehlt() else "disabled")

    def neu(self): self.liste.daten = eintraege(self.ordner); self.liste.zeigen()

    def benutzen(self):
        name = self.liste.gewaehlt()
        if name: self.app.kontakte_refresh(select=name); self.app.kontakt_use(); self.win.destroy()

    def umbenennen(self):
        alt = self.liste.gewaehlt()
        neu = alt and simpledialog.askstring("Umbenennen", "Neuer Name:", initialvalue=alt, parent=self.win)
        if not neu: return
        try: neu = kontakte.umbenennen(alt, neu, self.ordner); lwbunde.umbenennen(alt, neu)
        except (KeyError, ValueError, OSError) as e: self.stand.set(_t(klartext(e))); return
        war = self.app._bund_name() == alt
        if self.app._config.get("bund_name") == alt: self.app._config["bund_name"] = neu
        self.app.kontakte_refresh(select=neu if war else None); syncdlg.auto_sync(self.app, self.ordner)
        self.stand.set(_t(f"„{alt}“ heißt jetzt „{neu}“.")); self.neu()

    def loeschen(self):
        name = self.liste.gewaehlt()
        if name: self.app.kontakt_delete(name, self.win); self.neu()


class WahlDialog:
    """„Für wen noch?“: gespeicherte Schlüsselbunde anhaken. fertig(Namen) nach „Übernehmen“. ohne: der gerade benutzte, der ist immer dabei."""

    def __init__(self, app, ordner: str, gewaehlt, ohne: str, fertig):
        self.fertig = fertig
        self.win, f = B.fenster(app, "Für wen noch?", 660, 540, mindest=(420, 380))
        B.text(f, "Hake an, wer die Datei außer dir öffnen soll. Jeder braucht dafür nur seinen eigenen Schlüsselbund, und niemand sieht, für wen sie "
                  "sonst noch ist. Sie wird dadurch kaum größer.").pack(fill="x")
        daten = [d for d in eintraege(ordner) if d["name"] != ohne]
        self.liste = Liste(f, daten, 9, haken={n for n in gewaehlt if any(d["name"] == n for d in daten)}, wechsel=self._zahl)
        self.stand = tk.StringVar(value=""); B.meldung(f, self.stand, pady=(8, 0))
        if not daten: self.stand.set("Es ist kein weiterer Schlüsselbund gespeichert. Lege für jede Person einen an (Seite „Schlüssel“).")
        B.knopfzeile(f, ("Übernehmen", self.nehmen, "haupt"), ("Niemand sonst", lambda: self.nehmen(True)), ("Abbrechen", self.win.destroy, "rechts"))
        self._zahl()

    def _zahl(self):
        l = getattr(self, "liste", None)
        if l is not None and l.daten: self.stand.set(_t(f"{len(l.haken)} ausgewählt.") if l.haken else _t("Noch niemand ausgewählt."))

    def nehmen(self, leer: bool = False):
        self.win.destroy(); self.fertig([] if leer else sorted(self.liste.haken, key=str.casefold))
