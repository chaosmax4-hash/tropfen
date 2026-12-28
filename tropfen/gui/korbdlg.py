"""Fenster „Papierkorb“ für Schlüsselbunde und „Ältere Fassungen“ des Geräte-Syncs (3.9.7). Rechnen und Ablegen: data/papierkorb.py, data/sync.py."""
import os, time
import tkinter as tk
from tkinter import messagebox, ttk

from tropfen.data import papierkorb, sync
from tropfen.data.filetypes import human_size
from tropfen.errors import klartext
from tropfen.gui import bausteine as B, mass, syncdlg
from tropfen.i18n import Text, t as _t


def wann(ms: int) -> str: return time.strftime("%d.%m.%Y %H:%M", time.localtime(ms / 1000))


def _liste(eltern, spalten, hoehe: int):
    body = ttk.Frame(eltern); body.pack(fill="both", expand=True, pady=(10, 0))
    t = ttk.Treeview(body, columns=[c for c, _n, _b in spalten], show="headings", selectmode="browse", height=hoehe)
    for c, name, b in spalten: t.heading(c, text=_t(name), anchor="w"); t.column(c, width=mass.px(b), anchor="w")
    B.mit_leiste(t)
    return t


class KorbDialog:
    def __init__(self, app, ordner: str):
        self.app, self.ordner = app, ordner
        self.win, f = B.fenster(app, "Papierkorb der Schlüsselbunde", 760, 460, mindest=(420, 320))
        B.text(f, "Was du löschst oder überschreibst und was der Geräte-Sync ersetzt, bleibt hier noch 30 Tage. Danach verschwindet es von selbst. "
                  "Jedes Gerät hat seinen eigenen Papierkorb.").pack(fill="x")
        self.tab = _liste(f, (("name", "Name", 230), ("grund", "Was ist passiert?", 210), ("wann", "Wann", 140), ("noch", "Bleibt noch", 110)), 8)
        self.tab.bind("<<TreeviewSelect>>", lambda _e: self._knoepfe()); self.tab.bind("<Double-1>", lambda _e: self.zurueck())
        self.stand = tk.StringVar(value=""); B.meldung(f, self.stand, pady=(8, 0))
        k = B.knopfzeile(f, ("Zurückholen", self.zurueck, "haupt"), ("Endgültig löschen…", self.weg), ("Papierkorb leeren…", self.leeren), ("Schließen", self.win.destroy, "rechts"))
        self.auf_btn, self.weg_btn, self.leer_btn = k["Zurückholen"], k["Endgültig löschen…"], k["Papierkorb leeren…"]
        self.zeigen()

    def zeigen(self):
        try: self.eintraege = {x["id"]: x for x in papierkorb.liste(self.ordner)}
        except (OSError, ValueError) as e: self.eintraege = {}; self.stand.set(f"Achtung: {klartext(e)}")
        self.tab.delete(*self.tab.get_children())
        for i, x in self.eintraege.items():
            self.tab.insert("", "end", iid=i, values=(Text(x["name"], x["name"]), _t(papierkorb.GRUENDE[x["grund"]]), wann(x["zeit"]), _t("1 Tag") if x["noch"] == 1 else _t(f"{x['noch']} Tage")))
        if self.eintraege: self.tab.selection_set(next(iter(self.eintraege)))
        elif not self.stand.get(): self.stand.set("Der Papierkorb ist leer.")
        self._knoepfe()

    def _gewaehlt(self):
        s = self.tab.selection()
        return self.eintraege.get(s[0]) if s else None

    def _knoepfe(self):
        an = "normal" if self._gewaehlt() else "disabled"
        for b in (self.auf_btn, self.weg_btn): b.configure(state=an)
        self.leer_btn.configure(state="normal" if self.eintraege else "disabled")

    def _tun(self, fn, satz):
        try: r = fn()
        except (OSError, ValueError, KeyError) as e: self.stand.set(f"Achtung: {klartext(e)}"); return
        self.stand.set(satz(r)); self.zeigen(); self.app.korb_anzahl()

    def zurueck(self):
        x = self._gewaehlt()
        if not x: return

        def fertig(name):
            self.app.kontakte_refresh(); syncdlg.auto_sync(self.app, self.ordner)
            return f"„{name}“ ist wieder bei deinen Schlüsselbunden."
        self._tun(lambda: papierkorb.zurueck(x["id"], self.ordner), fertig)

    def weg(self):
        x = self._gewaehlt()
        if x and messagebox.askyesno("Endgültig löschen", f"„{x['name']}“ endgültig löschen? Das lässt sich nicht rückgängig machen.\nNachrichten, die damit "
                                     "verschlüsselt wurden, sind danach nur noch mit einer Kopie des Schlüsselbunds lesbar.", parent=self.win):
            self._tun(lambda: papierkorb.endgueltig(x["id"], self.ordner), lambda _r: f"„{x['name']}“ ist endgültig gelöscht.")

    def leeren(self):
        if self.eintraege and messagebox.askyesno("Papierkorb leeren", "Alles im Papierkorb endgültig löschen? Das lässt sich nicht rückgängig machen.", parent=self.win):
            self._tun(lambda: papierkorb.leeren(self.ordner), lambda n: f"{n} Einträge sind endgültig gelöscht.")


class FassungenDialog:
    """Die letzten 5 Tresore, die dieses Gerät am Ablageort überschrieben hat. pw: Sync-Passwort aus dem Fenster „Geräte-Sync“."""

    def __init__(self, app, ordner: str, pw: str = "", fertig=None):
        self.app, self.ordner, self.fertig = app, ordner, fertig
        self.win, f = B.fenster(app, "Ältere Fassungen des Tresors", 620, 460, mindest=(400, 320))
        B.text(f, "Bevor Tropfen den Tresor am Ablageort überschreibt, hebt es den bisherigen hier auf: die letzten fünf. Daraus lassen sich Schlüsselbunde "
                  "zurückholen, die jetzt fehlen oder anders sind. Was neuer ist, bleibt.").pack(fill="x")
        self.tab = _liste(f, (("wann", "Überschrieben am", 200), ("gross", "Größe", 120)), 5)
        self.alle = {x["id"]: x for x in sync.fassungen(ordner)}
        for i, x in self.alle.items(): self.tab.insert("", "end", iid=i, values=(wann(x["zeit"]), human_size(os.path.getsize(x["pfad"]))))
        if self.alle: self.tab.selection_set(next(iter(self.alle)))
        self.pw = tk.StringVar(value=pw); B.feldzeile(f, "Sync-Passwort:", self.pw, 30, 16, geheim=True, pady=(10, 0))
        self.stand = tk.StringVar(value="" if self.alle else "Noch keine ältere Fassung vorhanden."); B.meldung(f, self.stand, pady=(8, 0))
        k = B.knopfzeile(f, ("Daraus zurückholen…", self.holen, "haupt"), ("Schließen", self.win.destroy, "rechts"))
        if not self.alle: k["Daraus zurückholen…"].configure(state="disabled")

    def holen(self):
        s, pw = self.tab.selection(), self.pw.get()
        if not s: return
        if not pw: self.stand.set("Bitte erst das Sync-Passwort eingeben."); return
        self.stand.set("Öffne die Fassung …")

        def gelesen(r, e):
            if e is not None: self.stand.set(f"Achtung: {klartext(e)}"); return
            if not r["fehlt"] and not r["anders"]: self.stand.set("Nichts zurückzuholen: Alles daraus ist schon da."); return
            zeilen = ([_t("Fehlen jetzt:") + " " + ", ".join(r["fehlt"])] if r["fehlt"] else []) + ([_t("Sind jetzt anders:") + " " + ", ".join(r["anders"])] if r["anders"] else [])
            if not messagebox.askyesno("Daraus zurückholen", "\n".join(zeilen) + "\n\n" + _t("Diese Schlüsselbunde zurückholen? Die jetzigen kommen in den Papierkorb."), parent=self.win):
                self.stand.set(""); return
            self.app._run_bg("Hole zurück …", lambda: sync.fassung_zurueck(s[0], pw, self.ordner), geholt, pause=False)

        def geholt(r, e):
            if e is not None: self.stand.set(f"Achtung: {klartext(e)}"); return
            self.stand.set(f"Zurückgeholt: {', '.join(r['fehlt'] + r['anders'])}. Beim nächsten Abgleich kommen sie auf alle Geräte.")
            self.app.kontakte_refresh(); self.app.korb_anzahl()
            if self.fertig: self.fertig()
        self.app._run_bg("Öffne die Fassung …", lambda: sync.fassung_vergleich(s[0], pw, self.ordner), gelesen, pause=False, sonst=lambda _g: self.stand.set("Tropfen arbeitet noch an etwas anderem. Versuche es danach noch einmal."))
