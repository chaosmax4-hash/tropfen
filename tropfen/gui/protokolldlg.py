"""Fenster „Protokoll“ und Karte „Zuletzt benutzte Dateien“ (3.9.7) – data/protokoll.py. Beides nur, wenn man es unter „Schutz beim Benutzen“ einschaltet."""
import os, time
import tkinter as tk
from tkinter import messagebox, ttk

from tropfen.data import kontakte, protokoll, tresor
from tropfen.gui import bausteine as B, mass, theme
from tropfen.i18n import Text, t as _t, zitat


def _wann(t: int) -> str: return time.strftime("%d.%m.%Y %H:%M", time.localtime(t))


def _einzelheit(e: dict) -> str:
    if e["art"] in protokoll.DATEI: return (e.get("pfad") or e["text"]) + (f"  ·  {e['bund']}" if e.get("bund") else "")
    return e["text"] if e["art"] in ("bund_neu", "bund_weg", "falsch", "update") else _t(e["text"])


def noch_einmal(app, e: dict):
    """Eine Datei aus dem Verlauf mit demselben Schlüsselbund noch einmal ver- oder entschlüsseln"""
    if not os.path.exists(e["pfad"]): app._set_status(_t("{0} gibt es dort nicht mehr.").replace("{0}", zitat(os.path.basename(e["pfad"]))), "warn"); return
    if e["art"] == "ent": app.file_decrypt(e["pfad"]); return                # findet den passenden selbst
    if e.get("bund") and e["bund"] != app._bund_name():
        if not kontakte.exists(e["bund"], app._kontakt_dir()): app._set_status(_t("Den Schlüsselbund {0} gibt es nicht mehr.").replace("{0}", zitat(e["bund"])), "warn"); return
        app.kontakte_refresh(select=e["bund"]); app.kontakt_use()
    if os.path.isdir(e["pfad"]): app.folder_encrypt(e["pfad"])
    else: app.file_encrypt(e["pfad"])


class ProtokollFenster(B.Fenster):
    def __init__(self, app):
        super().__init__(app, "Protokoll", 860, 560, mindest=(440, 380)); self.app, self.zeilen = app, {}; f = self.innen
        B.text(f, "Was Tropfen auf diesem Gerät getan hat, das Neueste oben. Es liegt verschlüsselt wie deine Schlüsselbunde. Schlüssel, Passwörter und Texte stehen nie darin.").pack(fill="x", pady=(0, 8))
        body = ttk.Frame(f); body.pack(fill="both", expand=True); self.tab = t = ttk.Treeview(body, columns=("wann", "was", "genau"), show="headings", selectmode="browse", height=10)
        for c, name, b in (("wann", "Zeit", 140), ("was", "Was", 170), ("genau", "Einzelheiten", 480)): t.heading(c, text=_t(name), anchor="w"); t.column(c, width=mass.px(b), anchor="w")
        t.tag_configure("falsch", foreground=theme.p("warn")); B.mit_leiste(t); t.bind("<<TreeviewSelect>>", lambda _e: self._knoepfe()); t.bind("<Double-1>", lambda _e: self.nochmal())
        k = B.knopfzeile(f, ("Datei noch einmal…", self.nochmal, "haupt"), ("Im Ordner zeigen", self.ort), ("Leeren…", self.leeren), ("Schließen", self.destroy, "rechts"))
        self.k_noch, self.k_ort, self.k_leer = k["Datei noch einmal…"], k["Im Ordner zeigen"], k["Leeren…"]; self.zeigen()

    def zeigen(self):
        self.tab.delete(*self.tab.get_children()); self.zeilen = {}
        for e in protokoll.lesen(self.app._auto_dir):
            i = self.tab.insert("", "end", values=(_wann(e["t"]), _t(protokoll.WAS[e["art"]]), Text(x := _einzelheit(e), x)), tags=(e["art"],)); self.zeilen[i] = e
        self.k_leer.configure(state="normal" if self.zeilen else "disabled"); self._knoepfe()

    def _wahl(self):
        s = self.tab.selection(); e = self.zeilen.get(s[0]) if s else None
        return e if e and e["art"] in protokoll.DATEI and e.get("pfad") else None

    def _knoepfe(self):
        for k in (self.k_noch, self.k_ort): k.configure(state="normal" if self._wahl() else "disabled")

    def nochmal(self):
        e = self._wahl()
        if e: self.destroy(); noch_einmal(self.app, e)

    def ort(self):
        e = self._wahl()
        if e:
            from tropfen.gui import winshell
            winshell.reveal(e["pfad"])

    def leeren(self):
        if messagebox.askyesno("Protokoll leeren", "Alle Einträge löschen? Das lässt sich nicht rückgängig machen.", parent=self): protokoll.leeren(self.app._auto_dir); self.zeigen(); self.app.verlauf_zeigen()


def oeffnen(app):
    if not app._entsperrt(lambda: oeffnen(app)): return None
    return ProtokollFenster(app)


class Schalter:
    """Die beiden Haken in „Schutz beim Benutzen“"""

    def __init__(self, app, k):
        self.app = app; k = ttk.Frame(k); k.pack(fill="x"); app.ansicht.nur_alles(k, aktiv=lambda: app._config.get("protokoll")); self.an, self.dateien = (tk.BooleanVar(value=bool(app._config.get(n))) for n in ("protokoll", "protokoll_dateien"))
        ttk.Checkbutton(k, text="Protokoll führen: Wann wurde entsperrt, abgeglichen, etwas gelöscht?", variable=self.an, command=self._um).pack(anchor="w", pady=(10, 0))
        self.zweiter = ttk.Checkbutton(k, text="Auch Dateien: welche ich mit welchem Schlüsselbund ver- und entschlüsselt habe", variable=self.dateien, command=self._um); self.zweiter.pack(anchor="w", padx=(22, 0), pady=(4, 0))
        B.hinweis(k, "Von sich aus schreibt Tropfen nichts mit. Das Protokoll liegt verschlüsselt auf diesem Gerät, darum geht es nur mit „Schlüssel → Schützen…“. Mit den Dateien siehst du "
                     "auf der Seite „Dateien“ die letzten und kannst sie mit einem Klick noch einmal verschlüsseln.", pady=(2, 0))
        z = B.Fluss(k); z.pack(fill="x", pady=(6, 0)); self.knopf = z.dazu(ttk.Button(z, text="Protokoll ansehen…", command=lambda: oeffnen(app))); self._zeigen()

    def _zeigen(self):
        for w in (self.zweiter, self.knopf): w.configure(state="normal" if self.an.get() else "disabled")

    def _um(self):
        a = self.app; an = self.an.get()
        if an and tresor.zustand(a._auto_dir) == "aus":
            self.an.set(False); messagebox.showinfo("Protokoll", "Dafür müssen deine gespeicherten Schlüsselbunde geschützt sein: Seite „Schlüssel“, Knopf „Schützen…“. Sonst läge das Protokoll lesbar auf diesem Gerät.", parent=a); return
        if not an and a._config.get("protokoll"):
            if not messagebox.askyesno("Protokoll", "Das Protokoll ausschalten und alle Einträge löschen?", parent=a): self.an.set(True); return
            protokoll.leeren(a._auto_dir, ganz=True); self.dateien.set(False)
        a._config.update(protokoll=an, protokoll_dateien=an and self.dateien.get()); a.save_settings(); self._zeigen(); a.verlauf_zeigen()


class Verlauf:
    """Karte „Zuletzt benutzte Dateien“ auf der Seite „Dateien“ – nur da, wenn eingeschaltet"""

    def __init__(self, app, eltern): self.app, self.halter = app, ttk.Frame(eltern); self.halter.pack(fill="x"); self.karte = None

    def zeigen(self):
        a = self.app
        if self.karte is not None: self.karte.destroy(); self.karte = None
        l = protokoll.zuletzt(6, a._auto_dir) if a._config.get("protokoll_dateien") else []
        if not l: self.halter.configure(height=1); return
        self.karte = ttk.Frame(self.halter); self.karte.pack(fill="x"); k = B.karte(self.karte, "Zuletzt benutzte Dateien")
        for e in l:
            z = B.Fluss(k); z.pack(fill="x", pady=(0, 4)); name = os.path.basename(e["pfad"].rstrip("/\\")) or e["pfad"]
            z.dazu(ttk.Button(z, text="Noch einmal verschlüsseln…" if e["art"] == "ver" else "Noch einmal entschlüsseln…", command=lambda e=e: noch_einmal(a, e)), mit=True)
            z.dazu(ttk.Label(z, text=Text(x := f"{name}  ·  " + (f"{e['bund']}  ·  " if e.get("bund") else "") + _wann(e["t"]), x)))
