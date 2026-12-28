"""Fenster „Dateien prüfen“ (3.9.7): Sind .trpf-Dateien heil? Welcher Schlüsselbund passt? Beschädigte Dateien retten, so weit es
   geht. Es wird nie etwas an den Dateien geändert. Rechnen: core/filecheck.py."""
import os, queue
import tkinter as tk
from tkinter import filedialog, ttk

from tropfen.app import zuordnen
from tropfen.core import angaben, filecheck
from tropfen.core.teile import nur_erste
from tropfen.core.filecrypt import FILE_EXT
from tropfen.data import kontakte, lwbunde, signaturen
from tropfen.data.filetypes import human_size
from tropfen.gui import bausteine as B, mass, theme
from tropfen.i18n import t as _t, zitat
from tropfen.errors import klartext

ZUSTAND = {"ok": ("in Ordnung", "ok"), "reparierbar": ("reparierbar", "warn"), "beschaedigt": ("beschädigt", "warn"), "abgeschnitten": ("abgeschnitten", "warn"),
           "schluessel": ("kein Schlüssel passt", "warn"), "keine": ("keine Tropfen-Datei", "mut"), "fehler": ("nicht lesbar", "err")}
MAX_DATEIEN = 20000


def _alle(pfade) -> list:
    """Dateien und Ordner → alle .trpf-Dateien (eine einzeln gewählte Datei immer, auch mit anderer Endung)."""
    aus = []
    for p in pfade:
        if os.path.isdir(p):
            for w, _o, namen in os.walk(p):
                aus += [os.path.join(w, n) for n in sorted(namen) if n.lower().endswith(FILE_EXT)]
                if len(aus) >= MAX_DATEIEN: return aus[:MAX_DATEIEN]
        elif os.path.isfile(p): aus.append(p)
    return nur_erste(aus)                                  # eine aufgeteilte Datei zählt einmal


class PruefDialog(B.Fenster):
    def __init__(self, app, ordner: str, pfade=None):
        super().__init__(app, "Dateien prüfen und retten", 900, 620, mindest=(480, 400))
        self.app, self.ordner, self.befunde = app, ordner, {}
        f = self.innen
        B.text(f, "Tropfen liest die Dateien ganz durch und probiert alle deine Schlüsselbunde. Nichts wird verändert.").pack(fill="x")
        z = B.Fluss(f); z.pack(fill="x", pady=(10, 8))
        self.knoepfe = [z.dazu(ttk.Button(z, text="Dateien wählen…", command=self.dateien, style="Haupt.TButton")),
                        z.dazu(ttk.Button(z, text="Ganzen Ordner prüfen…", command=self.ordner_waehlen))]
        self.stand = tk.StringVar(value="")
        z.dazu(ttk.Label(z, textvariable=self.stand, foreground=theme.farbe("mut")))
        body = ttk.Frame(f); body.pack(fill="both", expand=True)
        self.tab = t = ttk.Treeview(body, columns=("datei", "zustand", "bund", "inhalt"), show="headings", selectmode="browse", height=8)
        for c, name, b in (("datei", "Datei", 250), ("zustand", "Zustand", 170), ("bund", "Schlüsselbund", 160), ("inhalt", "Inhalt", 250)):
            t.heading(c, text=_t(name), anchor="w"); t.column(c, width=mass.px(b), anchor="w")
        for r in ("ok", "warn", "err", "mut"): t.tag_configure(r, foreground=theme.p(r))
        B.mit_leiste(t)
        t.bind("<<TreeviewSelect>>", lambda _e: self.zeigen())
        self.genau = tk.StringVar(value="")
        B.meldung(f, self.genau, pady=(8, 0))
        k = B.knopfzeile(f, ("Retten, was noch heil ist…", self.retten, "haupt"), ("Mit diesem Schlüsselbund entschlüsseln…", self.entschluesseln),
                         ("Schließen", self.destroy, "rechts"))
        self.rett_btn, self.auf_btn = k["Retten, was noch heil ist…"], k["Mit diesem Schlüsselbund entschlüsseln…"]
        self.zeigen()
        if pfade: self.after(200, lambda: self.pruefen(pfade))

    # ---- wählen
    def dateien(self):
        ps = filedialog.askopenfilenames(title="Dateien zum Prüfen wählen", parent=self, initialdir=self.app._dir(),
                                         filetypes=[("Tropfen-Datei", FILE_EXT), ("Alle Dateien", "*.*")])
        if ps: self.app._remember_dir(ps[0]); self.pruefen(ps)

    def ordner_waehlen(self):
        d = filedialog.askdirectory(title="Ordner prüfen (mit allen Unterordnern)", parent=self, initialdir=self.app._dir())
        if d: self.pruefen([d])

    # ---- prüfen
    def pruefen(self, pfade):
        liste = _alle(pfade)
        if not liste:
            self.stand.set("Dort liegen keine .trpf-Dateien."); return
        schluessel = self.app.alle_bunde()
        self.tab.delete(*self.tab.get_children()); self.befunde = {}; self.zeigen()
        neu, self._fertig = queue.SimpleQueue(), False              # vom Hintergrund gefüllt, hier abgeholt

        def leeren():
            while True:
                try: self._zeile(neu.get_nowait())
                except queue.Empty: return

        def frei():
            """Knöpfe wieder an, alles Fertige zeigen, das erste Auffällige wählen."""
            self._fertig = True; leeren()
            for b in self.knoepfe: b.configure(state="normal")
            offen = next((i for i, b in self.befunde.items() if b["zustand"] != "ok"), None) or next(iter(self.befunde), None)
            if offen: self.tab.selection_set(offen); self.tab.see(offen)

        def arbeit():
            passend = None                                         # der zuletzt passende zuerst: spart Zeit bei vielen Dateien
            for p in liste:
                reihe = sorted(schluessel, key=lambda s: s[0] != passend)
                try: b = filecheck.pruefen(p, reihe)
                except OSError as e: b = dict(pfad=p, zustand="fehler", bund=None, name=None, groesse=None, kaputt=[], verloren=0, grund=klartext(e), ordner=False)
                passend = b["bund"] or passend
                neu.put(b)

        def abholen():
            if not self.winfo_exists() or self._fertig: return
            leeren(); self.after(120, abholen)

        def fertig(_r, err):
            if not self.winfo_exists(): return
            frei()
            gut = sum(b["zustand"] == "ok" for b in self.befunde.values()); n = len(self.befunde)
            self.stand.set(_t(f"{gut} von {n} Dateien in Ordnung."))
            if err is not None: self.app._fail("Dateien prüfen", err)

        def nichts(grund):
            if not self.winfo_exists(): return
            frei()
            self.stand.set(_t(f"Abgebrochen nach {len(self.befunde)} von {len(liste)} Dateien.") if grund == "abgebrochen" else
                           _t("Tropfen arbeitet noch an etwas anderem. Versuche es danach noch einmal."))
        self.stand.set(_t(f"Prüfe {len(liste)} Dateien …"))
        for b in self.knoepfe: b.configure(state="disabled")
        if self.app._run_bg("Prüfe Dateien …", arbeit, fertig, sonst=nichts): self.after(120, abholen)

    def _zeile(self, b):
        name, rolle = ZUSTAND[b["zustand"]]
        if b.get("unterschrift") and not b["unterschrift"]["ok"]: name, rolle = "Unterschrift falsch", "err"
        inhalt = (b["name"] or "") + (f" · {human_size(b['groesse'])}" if b["groesse"] is not None else "")
        i = self.tab.insert("", "end", values=(os.path.basename(b["pfad"]), _t(name), b["bund"] or "–", inhalt or "–"), tags=(rolle,))
        self.befunde[i] = b

    def _wahl(self):
        s = self.tab.selection()
        return self.befunde.get(s[0]) if s else None

    def zeigen(self):
        """Einzelheiten zur gewählten Datei und passende Knöpfe."""
        b = self._wahl()
        kaputt = b is not None and b["zustand"] in ("beschaedigt", "abgeschnitten")
        ganz = self._reparierbar(b)
        self.rett_btn.configure(state="normal" if kaputt or ganz else "disabled", text="Reparieren…" if ganz else "Retten, was noch heil ist…")
        self.auf_btn.configure(state="normal" if b is not None and b["zustand"] in ("ok", "reparierbar") else "disabled")
        if b is None: self.genau.set(""); return
        z = [b["pfad"]]
        if b["zustand"] == "ok":
            z.append(_t("Die Datei ist vollständig und unverändert.") + (" " + _t(f"Sie ist in {b['teile']} Teile aufgeteilt, alle sind da.") if b.get("teile") else ""))
        elif b["zustand"] == "schluessel":
            z.append(_t("Kein Schlüsselbund passt. Wähle auf der Seite „Schlüssel“ den richtigen – oder der Anfang der Datei ist beschädigt; dann hilft "
                        "nur eine Kopie."))
        else: z.append(_t(b["grund"]))
        if kaputt:
            z.append(_t(f"Verloren: {human_size(b['verloren'])}. Noch heil: {human_size(b.get('heil', 0))}.") if b["verloren"] else
                     _t("Vom Inhalt fehlt nichts – „Retten“ macht wieder eine heile Datei daraus."))
        if b.get("unterschrift"): z.append(signaturen.zeile(b["unterschrift"], self.ordner)[0])
        a = b.get("angaben") or {}
        if b.get("mehrere"): z.append(_t("Für mehrere Schlüsselbunde verschlüsselt."))
        if a.get("bis"): z.append(_t(f"Tropfen öffnet sie bis {angaben.datum(a['bis'])}."))
        if a.get("einmal"): z.append(_t("Sie lässt sich auf jedem Gerät nur einmal öffnen."))
        if a.get("notiz"): z.append(_t("Notiz:") + " " + a["notiz"])
        if b.get("sha256"): z.append(_t("SHA-256 des Originals: {0}").replace("{0}", b["sha256"]))
        if ganz: z.append(_t("„Reparieren“ schreibt daraus eine heile Kopie. Einen Schlüssel braucht das nicht."))
        self.genau.set("\n".join(z))

    # ---- handeln
    @staticmethod
    def _reparierbar(b) -> bool:
        """Kaputte Stellen, die der Fehlerschutz alle wiederherstellt."""
        return bool(b and b.get("repariert") and not b.get("offen"))

    def reparieren(self, b):
        stamm, ext = os.path.splitext(os.path.basename(b["pfad"]))
        ziel = filedialog.asksaveasfilename(title="Heile Kopie speichern als", parent=self, initialdir=os.path.dirname(b["pfad"]), defaultextension=FILE_EXT,
                                            initialfile=_t("{0} (repariert)").replace("{0}", stamm) + ext, filetypes=[("Tropfen-Datei", FILE_EXT), ("Alle Dateien", "*.*")])
        if not ziel: return

        def fertig(r, err):
            if err is not None: self.app._fail("Reparieren", err); return
            msg = _t(f"{r['repariert']} beschädigte Stellen repariert. Die heile Kopie liegt hier: {r['path']}")
            if self.winfo_exists(): self.genau.set(msg)
            self.app._set_status(msg, "ok"); self.app._result(r["path"])
        self.app._run_bg("Datei reparieren …", lambda: filecheck.reparieren(b["pfad"], ziel), fertig)

    def _bund(self, b): return next((s for s in self.app.alle_bunde() if s[0] == b["bund"]), None)

    def retten(self):
        b = self._wahl()
        if self._reparierbar(b): self.reparieren(b); return
        s = self._bund(b) if b else None
        if s is None: return
        ziel = filedialog.askdirectory(title="Wohin soll das Gerettete?", parent=self, initialdir=os.path.dirname(b["pfad"]))
        if not ziel: return

        def fertig(r, err):
            if err is not None: self.app._fail("Retten", err); return
            if r["ordner"]: msg = _t(f"Gerettet: {r.get('dateien', 0)} Dateien nach {r['path']}.") + (" " + _t(f"Nicht mehr heil: {', '.join(r['fehlend'][:5])}.") if r.get("fehlend") else "")
            else: msg = _t(f"Gerettet: {human_size(r['heil'])} nach {r['path']}.") + (" " + _t(f"Es fehlen {human_size(r['verloren'])}; dort stehen Nullen.") if r["verloren"] else "")
            if self.winfo_exists(): self.genau.set(msg)
            self.app.file_info.set(msg); self.app._set_status(msg, "warn" if r["verloren"] else "ok"); self.app._result(r["path"])
        self.app._run_bg(f"Rette {os.path.basename(b['pfad'])} …", lambda: filecheck.retten(b["pfad"], ziel, s), fertig)

    def entschluesseln(self):
        """Den passenden Schlüsselbund einsetzen und wie gewohnt entschlüsseln."""
        b = self._wahl(); a = self.app
        if not b: return
        if b["bund"] != a._bund_name() and kontakte.exists(b["bund"], self.ordner):
            a.kontakte_refresh(select=b["bund"]); a.kontakt_use()
            a._set_status(_t("Schlüsselbund {0} eingesetzt.").replace("{0}", zitat(b["bund"])), "ok")
        self.destroy(); a.file_decrypt(b["pfad"])


class SuchDialog(B.Fenster):
    """„Was gehört zu diesem Schlüsselbund?“ – app/zuordnen.py"""

    def __init__(self, app, bund: tuple):
        super().__init__(app, _t("Was gehört zu {0}?").replace("{0}", zitat(bund[0])), 820, 560, mindest=(440, 380))
        self.app, self.bund, self.treffer, self._neu = app, bund, [], queue.SimpleQueue(); f = self.innen
        B.text(f, "Tropfen sucht in einem Ordner und allen Unterordnern nach verschlüsselten Dateien und Laufwerk-Dateien und probiert diesen Schlüsselbund. Nichts wird "
                  "verändert. Jede Datei dauert ein paar Sekunden, weil ihre Schlüssel absichtlich langsam zu berechnen sind.").pack(fill="x")
        lw = lwbunde.mit(bund[0])
        if lw: B.text(f, _t("Diese Laufwerke hast du hier schon damit geöffnet:") + " " + ", ".join(zitat(x) for x in lw[:8]) + (" …" if len(lw) > 8 else ""), art="fett").pack(fill="x", pady=(8, 0))
        z = B.Fluss(f); z.pack(fill="x", pady=(10, 8)); self.knopf = z.dazu(ttk.Button(z, text="Ordner durchsuchen…", command=self.waehlen, style="Haupt.TButton"))
        self.stand = tk.StringVar(value=""); z.dazu(ttk.Label(z, textvariable=self.stand, foreground=theme.farbe("mut")))
        body = ttk.Frame(f); body.pack(fill="both", expand=True); self.tab = t = ttk.Treeview(body, columns=("datei", "groesse", "ort"), show="headings", selectmode="browse", height=8)
        for c, name, b in (("datei", "Datei", 260), ("groesse", "Größe", 100), ("ort", "Ordner", 400)): t.heading(c, text=_t(name), anchor="w"); t.column(c, width=mass.px(b), anchor="w")
        B.mit_leiste(t); self.kopier = B.knopfzeile(f, ("Liste kopieren", self.kopieren), ("Schließen", self.destroy, "rechts"))["Liste kopieren"]; self.kopier.configure(state="disabled")

    def waehlen(self):
        d = filedialog.askdirectory(title="Wo soll Tropfen suchen? (mit allen Unterordnern)", parent=self, initialdir=self.app._dir())
        if d: self.suchen(d)

    def _leeren(self):
        while True:
            try: p = self._neu.get_nowait()
            except queue.Empty: return
            self.treffer.append(p)
            try: g = human_size(os.path.getsize(p))
            except OSError: g = "–"
            self.tab.insert("", "end", values=(os.path.basename(p), g, os.path.dirname(p)))

    def suchen(self, ordner: str):
        self.tab.delete(*self.tab.get_children()); self.treffer = []; self.laeuft = True; self.knopf.configure(state="disabled"); self.kopier.configure(state="disabled"); self.stand.set("Suche …")

        def holen():
            if self.winfo_exists() and self.laeuft: self._leeren(); self.after(150, holen)

        def zu(satz):
            if not self.winfo_exists(): return
            self.laeuft = False; self._leeren(); self.knopf.configure(state="normal"); self.kopier.configure(state="normal" if self.treffer else "disabled"); self.stand.set(satz)

        def fertig(r, err):
            if err is not None: zu(""); self.app._fail("Dateien suchen", err); return
            n = len(r["ja"]) + r["nein"] + len(r["unlesbar"])
            zu("Dort liegen keine Tropfen-Dateien." if not n else _t(f"{len(r['ja'])} von {n} Dateien gehören dazu.") + (" " + _t(f"{len(r['unlesbar'])} ließen sich nicht lesen.") if r["unlesbar"] else ""))
        if self.app._run_bg("Suche Dateien zu diesem Schlüsselbund …", lambda: zuordnen.zugehoerig(zuordnen.dateien([ordner]), self.bund, self._neu.put), fertig,
                            sonst=lambda g: zu(_t(f"Abgebrochen. Bis dahin gefunden: {len(self.treffer) + self._neu.qsize()}.") if g == "abgebrochen" else "Tropfen arbeitet noch an etwas anderem. Versuche es danach noch einmal.")): holen()

    def kopieren(self):
        self.clipboard_clear(); self.clipboard_append("\n".join(self.treffer)); self.stand.set("Liste kopiert.")
