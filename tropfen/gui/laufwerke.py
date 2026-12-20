"""(3.9.7) Fenster „Laufwerke verschlüsseln“ – wie BitLocker, auch über oder unter BitLocker.

Läuft als eigener Prozess mit Administratorrechten (python -m tropfen laufwerke). Das Fenster muss offen bleiben
(oder minimiert), solange Tropfen-Laufwerke eingebunden sind – beim Schließen werden sie sicher getrennt."""
import os, shutil, sys, threading, time, traceback

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from tropfen.laufwerk import kopf as K
from tropfen.laufwerk.dienst import Verwaltung, WIN, cfg_laden
from tropfen.version import VERSION
from tropfen.i18n import t as _t

ZUSTAND = {"fertig": "verschlüsselt", "verschluesseln": "wird verschlüsselt", "entschluesseln": "wird entschlüsselt",
           "klar": "entschlüsselt – Abschluss offen"}
# gesperrt mitten in einer Umwandlung: sie ruht und geht beim nächsten Einbinden an derselben Stelle weiter
RUHT = {"verschluesseln": "🔒 gesperrt – Verschlüsseln ruht", "entschluesseln": "🔒 gesperrt – Entschlüsseln ruht",
        "klar": "🔒 gesperrt – Abschluss offen"}
# Zustand des iSCSI-Dienstes von Windows in Worten (der Dienst startet von selbst, wenn Tropfen ihn braucht)
DIENST = {"Running": "läuft", "Stopped": "aus (startet bei Bedarf)", "StartPending": "startet …",
          "StopPending": "hält an …"}


def buchstabe_von(pfad: str) -> str:
    """Laufwerksbuchstabe aus einem Windows-Pfad („C:\\…“ → „C“), sonst leer."""
    p = (pfad or "").strip()
    return p[0].upper() if len(p) >= 2 and p[1] == ":" and p[0].isalpha() else ""


def dauer(sek: float) -> str:
    """Restzeit lesbar: „12 min“ oder „3 h 25 min“."""
    m = max(1, int(round(sek / 60)))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d} min"


def schichten(unter: bool, darauf: bool) -> str:
    """Spalte „Schichten“: von außen (Platte) nach innen gelesen wie in der Hilfe."""
    if unter and darauf:
        return "BitLocker über Tropfen über BitLocker"
    if unter:
        return "Tropfen über BitLocker"
    if darauf:
        return "BitLocker über Tropfen"
    return "nur Tropfen"


def groesse(n) -> str:
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f} {u}" if u in ("B", "KB") else f"{n:.1f} {u}"
        n /= 1024


class Fenster:
    def __init__(self, root, auto: bool = False):
        self.w = root
        self.v = Verwaltung(log=self._log_bg)
        self.inv = None
        self.busy = False
        self._zu = False                 # Fenster wird gerade geschlossen
        self._schritt = ""               # aktueller Schritt einer langen Arbeit (vom Hintergrund gesetzt)
        self._logq = []
        root.title(f"Tropfen {VERSION} – Laufwerke verschlüsseln")
        root.geometry("1060x640")
        root.minsize(860, 520)
        self._bauen()
        root.protocol("WM_DELETE_WINDOW", self._schliessen)
        try:
            root.protocol("WM_SAVE_YOURSELF", self._abmelden)        # Windows fährt herunter: sicher trennen
        except tk.TclError:
            pass
        root.after(300, lambda: self.aktualisieren(auto_einbinden=auto))
        self._tick_id = root.after(1000, self._tick)

    # ------------------------------------------------------------------ Aufbau
    def _bauen(self):
        f = ttk.Frame(self.w, padding=10)
        f.pack(fill="both", expand=True)
        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Label(top, text="💽 Laufwerke verschlüsseln", font=("Segoe UI", 14, "bold")).pack(side="left")
        self.status = ttk.Label(top, text="", foreground="#555555")
        self.status.pack(side="right")
        ttk.Label(f, wraplength=1000, justify="left", foreground="#444444", text=(
            "Wie BitLocker: ganze Laufwerke mit XTS-AES-256 verschlüsseln – vorhandene Daten bleiben erhalten, die "
            "Verschlüsselung läuft im Hintergrund, das Laufwerk bleibt benutzbar. Geht auch zusammen mit BitLocker: "
            "Tropfen ÜBER BitLocker = Container auf einem BitLocker-Laufwerk; Tropfen UNTER BitLocker = BitLocker auf "
            "dem Tropfen-Laufwerk einschalten. Das Windows-Laufwerk C: selbst geht nicht (dafür BitLocker).")
                  ).pack(fill="x", pady=(4, 8))
        cols = ("name", "ort", "groesse", "zustand", "laufwerk", "bitlocker")
        self.tree = ttk.Treeview(f, columns=cols, show="headings", height=9, selectmode="browse")
        for c, txt, wd in (("name", "Name", 150), ("ort", "Ort", 280), ("groesse", "Größe", 80),
                           ("zustand", "Zustand", 230), ("laufwerk", "Laufwerk", 70), ("bitlocker", "Schichten", 220)):
            self.tree.heading(c, text=_t(txt))
            self.tree.column(c, width=wd, anchor="w")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._knoepfe())
        self.tree.bind("<Double-1>", lambda e: self.einbinden_oder_oeffnen())
        b1 = ttk.Frame(f)
        b1.pack(fill="x", pady=(8, 2))
        self.btn = {}
        for key, txt, cmd in (("neu", "＋ Neues Tropfen-Laufwerk…", self.neu),
                              ("hinzu", "Container-Datei öffnen…", self.container_oeffnen),
                              ("ein", "🔓 Entsperren und einbinden…", self.einbinden),
                              ("aus", "🔒 Trennen (sperren)", self.trennen),
                              ("explorer", "📂 Im Explorer öffnen", self.explorer),
                              ("neu_laden", "⟳ Aktualisieren", lambda: self.aktualisieren())):
            b = ttk.Button(b1, text=txt, command=cmd)
            b.pack(side="left", padx=(0, 6))
            self.btn[key] = b
        b2 = ttk.Frame(f)
        b2.pack(fill="x", pady=2)
        for key, txt, cmd in (("schluessel", "🔑 Schlüssel verwalten…", self.schluessel),
                              ("sichern", "Kopf sichern…", self.kopf_sichern),
                              ("bitlocker", "BitLocker darauf einschalten…", self.bitlocker_darauf),
                              ("pause", "⏸ Umwandlung pausieren", self.pause),
                              ("entfernen", "Tropfen entfernen (entschlüsseln)…", self.entfernen)):
            b = ttk.Button(b2, text=txt, command=cmd)
            b.pack(side="left", padx=(0, 6))
            self.btn[key] = b
        b3 = ttk.Frame(f)                                  # eigene Zeile: der lange Text wird nie abgeschnitten
        b3.pack(fill="x", pady=(2, 0))
        self.v_auto = tk.BooleanVar(value=False)
        self.cb_auto = ttk.Checkbutton(b3, text="Beim Anmelden starten (automatisch entsperrte Laufwerke einbinden)",
                                       variable=self.v_auto, command=self.autostart)
        self.cb_auto.pack(side="left")
        if not WIN:
            self.cb_auto.state(["disabled"])
        pf = ttk.Frame(f)
        pf.pack(fill="x", pady=(8, 2))
        self.p_txt = ttk.Label(pf, text="")
        self.p_txt.pack(side="left")
        self.bar = ttk.Progressbar(pf, mode="determinate", maximum=1000, length=360)
        self.bar.pack(side="right")
        self.log = tk.Text(f, height=7, wrap="word", font=("Consolas", 9), state="disabled")
        self.log.pack(fill="x", pady=(6, 0))
        self._knoepfe()

    # ------------------------------------------------------------------ Hilfen
    def _log_bg(self, msg):
        self._logq.append(f"{time.strftime('%H:%M:%S')}  {_t(msg)}")

    def _schritt_bg(self, msg):
        """Fortschritt einer langen Arbeit: steht im Protokoll und über dem Balken (aus dem Hintergrund-Thread)."""
        self._schritt = msg
        self._log_bg(msg)

    def _log_flush(self):
        if not self._logq:
            return
        lines, self._logq = self._logq, []
        self.log.configure(state="normal")
        self.log.insert("end", "\n".join(lines) + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _bg(self, text: str, work, done=None):
        """Langsame Arbeit (PowerShell, Schlüsselableitung) im Hintergrund; Fenster bleibt bedienbar."""
        if self.busy:
            messagebox.showinfo("Bitte warten", "Tropfen ist noch mit dem letzten Schritt beschäftigt.")
            return
        self.busy = True
        self._schritt = ""
        self._knoepfe()
        self.p_txt.configure(text=text)
        self.bar.configure(mode="indeterminate")          # läuft, solange gearbeitet wird
        self.bar.start(15)
        self._log_bg(text)
        res = {}

        def run():
            try:
                res["ok"] = work()
            except Exception as e:
                res["err"] = e
                res["tb"] = traceback.format_exc()

        th = threading.Thread(target=run, daemon=True)
        th.start()

        def poll():
            if th.is_alive():
                if self._schritt:
                    self.p_txt.configure(text=self._schritt)
                self.w.after(150, poll)
                return
            self.busy = False
            self._schritt = ""
            self.bar.stop()
            self.bar.configure(mode="determinate", value=0)
            self.p_txt.configure(text="")
            if "err" in res:
                self._log_bg("Fehler: " + str(res["err"]))
                self._log_flush()
                messagebox.showerror("Laufwerke", str(res["err"]) or res.get("tb", ""))
            elif done:
                try:
                    done(res.get("ok"))
                except Exception as e:                          # Fehler beim Anzeigen nie verschlucken
                    self._log_bg("Fehler: " + repr(e))
                    messagebox.showerror("Laufwerke", repr(e))
            if self._zu:                                        # Fenster ist schon zu
                return
            self._knoepfe()
            self._liste()

        self.w.after(150, poll)

    def _sel(self):
        s = self.tree.selection()
        if not s:
            return None
        i = int(s[0])
        return self.v.eintraege[i] if i < len(self.v.eintraege) else None

    def _knoepfe(self):
        e = self._sel()
        on = lambda k, c: self.btn[k].state(["!disabled"] if c and not self.busy else ["disabled"])
        for k in ("neu", "hinzu", "neu_laden"):
            on(k, True)
        on("ein", e is not None and not e.eingebunden)
        on("aus", e is not None and e.eingebunden)
        on("explorer", e is not None and bool(e.buchstabe))
        on("schluessel", e is not None)
        on("sichern", e is not None)
        on("bitlocker", e is not None and bool(e.buchstabe) and WIN)
        on("pause", e is not None and e.eingebunden and bool(e.lw and e.lw.wandelt))
        on("entfernen", e is not None and e.quelle == "partition")
        if e is not None:
            self.btn["pause"].configure(text="▶ Umwandlung fortsetzen" if e.pause.is_set() else "⏸ Umwandlung pausieren")

    def _liste(self):
        sel = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for i, e in enumerate(self.v.eintraege):
            info = e.info or {}
            z = info.get("zustand", "?")
            txt = _t(ZUSTAND.get(z, z))
            if e.lw is not None and e.lw.offen and e.lw.wandelt:
                txt += f" – {self._erledigt(e) * 100:.1f} %"
            elif z == "fertig":
                txt = _t("🔒 gesperrt") if not e.eingebunden else _t("🔓 offen")
            elif not e.eingebunden and z in RUHT:
                txt = _t(RUHT[z])
            if e.fehler:
                txt += " ⚠"
            ort = e.pfad if e.quelle == "container" else \
                _t("Datenträger {0}, Partition {1}").replace("{0}", str(e.disk)).replace("{1}", str(e.part))
            self.tree.insert("", "end", iid=str(i), values=(e.name, ort, groesse(info.get("groesse", 0)), txt,
                                                            (e.buchstabe + ":") if e.buchstabe else "–",
                                                            _t(schichten(self._bl_ueber(e), self._bl_darauf(e)))))
        if sel and self.tree.exists(sel[0]):
            self.tree.selection_set(sel[0])
        self._knoepfe()

    def _bl_ueber(self, e) -> bool:
        """Liegt der Container auf einem BitLocker-Laufwerk (Tropfen über BitLocker)?"""
        if e.quelle != "container" or not self.inv:
            return False
        l = buchstabe_von(e.pfad)
        return bool(l) and any(p.get("Letter") == l and (p.get("BitLocker") or {}).get("an")
                               for d in self.inv["disks"] for p in d["Teile"])

    def _bl_darauf(self, e) -> bool:
        if not e.buchstabe or not self.inv:
            return False
        return any(p.get("Letter") == e.buchstabe and (p.get("BitLocker") or {}).get("an")
                   for d in self.inv["disks"] for p in d["Teile"])

    @staticmethod
    def _erledigt(e) -> float:
        """Wie weit die laufende Umwandlung ist (0 … 1) – beim Entschlüsseln der entschlüsselte Anteil."""
        f = e.lw.fortschritt()
        return f if e.lw.kopf.get("zustand") == "verschluesseln" else 1.0 - f

    @staticmethod
    def _abschlussbereit(e) -> bool:
        z = e.lw.kopf.get("zustand") if e.lw is not None else ""
        return z == "klar" or (z == "entschluesseln" and e.lw.grenze <= e.lw.erster_schritt)

    def _tick(self):
        self._log_flush()
        try:
            for e in self.v.eintraege:
                if e.meldung == "entschluesselt":
                    e.meldung = ""
                    self._liste()
                    if messagebox.askyesno("Tropfen entfernen", f"„{e.name}“ ist vollständig entschlüsselt.\n\n"
                                           "Jetzt abschließen? Danach ist es wieder ein ganz normales Windows-Laufwerk "
                                           "(ohne Tropfen)."):
                        self._abschliessen(e)
                if e.fehler and not getattr(e, "_gemeldet", False):
                    e._gemeldet = True
                    messagebox.showwarning("Laufwerke", f"{e.name}: {e.fehler}")
            e = self._sel()
            wand = [x for x in self.v.eintraege if x.lw is not None and x.lw.offen and x.lw.wandelt and x.eingebunden]
            if wand and not self.busy:
                x = e if e in wand else wand[0]
                f = self._erledigt(x)
                enc = x.lw.kopf["zustand"] == "verschluesseln"
                rest = ""
                if x.tempo > 0:
                    todo = (1 - f) * x.lw.lay["daten"] * x.lw.bs
                    rest = _t(", noch ca. {0} ({1}/s)").replace("{0}", dauer(todo / x.tempo)) \
                        .replace("{1}", groesse(x.tempo))
                head = _t("Verschlüsseln „{0}“: {1} %" if enc else "Entschlüsseln „{0}“: {1} %")
                self.p_txt.configure(text=head.replace("{0}", x.name).replace("{1}", f"{f * 100:.1f}") + rest +
                                     (_t(" – pausiert") if x.pause.is_set() else ""))
                self.bar.configure(value=int(f * 1000))
                self._liste_werte()
            elif not self.busy:
                self.bar.configure(value=0)
        finally:
            if not self._zu:
                self._tick_id = self.w.after(1000, self._tick)

    def _liste_werte(self):
        for i, e in enumerate(self.v.eintraege):
            if self.tree.exists(str(i)) and e.lw is not None and e.lw.offen and e.lw.wandelt:
                vals = list(self.tree.item(str(i), "values"))
                vals[3] = _t(ZUSTAND.get(e.lw.kopf["zustand"], "")) + f" – {self._erledigt(e) * 100:.1f} %"
                self.tree.item(str(i), values=vals)

    # ------------------------------------------------------------------ Aktionen
    def aktualisieren(self, auto_einbinden: bool = False):
        def work():
            inv = None
            if WIN:
                from tropfen.laufwerk import windows as W
                inv = W.inventar()
                inv["autostart"] = W.autostart_an()
            self.inv = inv
            self.v.suchen(inv)
            got = []
            if auto_einbinden:
                for e in list(self.v.eintraege):
                    g = self.v.auto_geheimnis(e) if WIN else None
                    if g and not e.eingebunden:
                        try:
                            got.append(self.v.einbinden(e, g))
                        except Exception as ex:
                            self._log_bg(f"{e.name}: automatisch einbinden ging nicht: {ex}")
            return inv, got

        def done(r):
            inv, got = r
            st = _t("Admin {0}").replace("{0}", "✓" if self._admin() else _t("✗ (keine Administratorrechte)"))
            if inv:
                dienst = inv.get("iscsi")
                st += _t("   iSCSI-Dienst: {0}   BitLocker: {1}").replace(
                    "{0}", _t(DIENST.get(dienst, dienst or "nicht gefunden"))).replace(
                    "{1}", _t("verfügbar") if inv.get("bitlocker") else _t("nicht verfügbar"))
            self.status.configure(text=st)
            if inv:
                self.v_auto.set(bool(inv.get("autostart")))
            if got:
                self._log_bg(_t("Automatisch eingebunden: ") + ", ".join(g + ":" for g in got if g))
            self._liste()

        self._bg("Laufwerke werden gesucht …", work, done)

    @staticmethod
    def _admin() -> bool:
        from tropfen.laufwerk.windows import ist_admin
        return ist_admin()

    def einbinden_oder_oeffnen(self):
        e = self._sel()
        if e is None:
            return
        if e.buchstabe:
            self.explorer()
        elif not e.eingebunden:
            self.einbinden()
        elif not WIN:                                       # Linux: Befehle zum Einbinden nochmal zeigen
            self._linux_befehle(e)

    def _linux_befehle(self, e):
        """Linux: Tropfen startet nur die Platte (iSCSI auf 127.0.0.1) – eingebunden wird mit open-iscsi."""
        text = self.v.linux_befehle(e, _t)
        if text:
            befehle_zeigen(self.w, _t("„{0}“ unter Linux einbinden").replace("{0}", e.name), text)

    def einbinden(self, e=None, hinweis: str = ""):
        e = e or self._sel()
        if e is None or e.eingebunden:
            return
        g, auto = None, False
        if not (e.lw and e.lw.offen):                       # schon entsperrt (Schlüssel behalten): nicht fragen
            g = self.v.auto_geheimnis(e) if WIN and not hinweis else None
            auto = g is not None
            if g is None:
                g = Eingabe.fragen(self.w, f"„{e.name}“ entsperren",
                                   "Passwort – oder den Wiederherstellungsschlüssel (48 Ziffern):", geheim=True,
                                   fehler=hinweis)
                if not g:
                    return

        def work():
            if not (e.lw and e.lw.offen) and not self.v.entsperren(e, g):
                return None                                 # falsch: im Hauptthread gleich nochmal fragen
            return self.v.einbinden(e)

        def done(l):
            if l is None:
                self.einbinden(e, "Automatisch entsperren hat nicht geklappt – bitte von Hand entsperren." if auto
                               else "❌ Das war nicht richtig – bitte nochmal.")
                return
            self._log_bg(f"{e.name}: eingebunden als {l}:" if l else f"{e.name}: Ziel läuft")
            if not l and not WIN:
                self._linux_befehle(e)

        self._bg("Entsperren und einbinden …", work, done)

    def trennen(self):
        e = self._sel()
        if e is None:
            return

        def work():
            try:
                self.v.trennen(e)
            except Exception as ex:
                if "benutzt" in str(ex):
                    return str(ex)                              # Rückfrage im Hauptthread (Tk ist nicht threadfest)
                raise RuntimeError(festgehalten(ex)) from ex

        def zwingen():
            try:
                self.v.trennen(e, erzwingen=True)
            except Exception as ex:
                raise RuntimeError(festgehalten(ex)) from ex

        def done(frage):
            if frage and messagebox.askyesno("Laufwerk wird benutzt", frage + "\n\nTrotzdem trennen? Ungespeicherte "
                                             "Änderungen in offenen Programmen auf diesem Laufwerk gehen dann verloren."):
                self.w.after(50, lambda: self._bg("Trennen …", zwingen))

        self._bg("Trennen …", work, done)

    def autostart(self):
        an = bool(self.v_auto.get())
        from tropfen.laufwerk import windows as W

        def done(_r):
            self._log_bg(_t("Autostart beim Anmelden: an") if an else _t("Autostart beim Anmelden: aus"))
        self._bg("Aufgabenplanung …", lambda: W.autostart_setzen(an), done)

    def explorer(self):
        e = self._sel()
        if e and e.buchstabe and WIN:
            from tropfen.laufwerk import windows as W
            W.explorer(e.buchstabe)

    def container_oeffnen(self):
        p = filedialog.askopenfilename(title="Tropfen-Container öffnen",
                                       filetypes=[("Tropfen-Laufwerk", "*.tlw"), ("Alle Dateien", "*.*")])
        if p:
            try:
                self.v.container_hinzufuegen(p)
            except Exception as ex:
                messagebox.showerror("Container", str(ex))
            self._liste()

    def neu(self):
        NeuDialog(self)

    def schluessel(self):
        e = self._sel()
        if e is None:
            return
        if not (e.lw and e.lw.offen):
            g = Eingabe.fragen(self.w, "Schlüssel verwalten", "Zum Verwalten erst entsperren – Passwort oder "
                               "Wiederherstellungsschlüssel:", geheim=True)
            if not g:
                return

            def work():
                if not self.v.entsperren(e, g):
                    raise PermissionError("Passwort oder Wiederherstellungsschlüssel stimmt nicht.")
            self._bg("Entsperren …", work, lambda _r: SchluesselDialog(self, e))
            return
        SchluesselDialog(self, e)

    def kopf_sichern(self):
        e = self._sel()
        if e is None:
            return
        if not (e.lw and e.lw.offen):
            messagebox.showinfo("Kopf sichern", "Bitte zuerst entsperren (einbinden).")
            return
        p = filedialog.asksaveasfilename(title="Kopf-Sicherung speichern", defaultextension=".tlwkopf",
                                         initialfile=f"{e.name}-kopf.tlwkopf",
                                         filetypes=[("Tropfen-Kopfsicherung", "*.tlwkopf")])
        if p:
            with open(p, "wb") as f:
                f.write(e.lw.kopf_sichern())
            messagebox.showinfo("Kopf sichern", "Gespeichert. Die Sicherung hilft, wenn der Kopf auf dem Laufwerk "
                                "beschädigt wird. Sie enthält die Schlüssel nur verpackt – ohne Passwort oder "
                                "Wiederherstellungsschlüssel nutzlos. Trotzdem nicht auf dem Laufwerk selbst ablegen.")

    def bitlocker_darauf(self):
        e = self._sel()
        if not (e and e.buchstabe and WIN):
            return
        if not messagebox.askyesno("Tropfen unter BitLocker", f"BitLocker auf {e.buchstabe}: einschalten?\n\n"
                                   "Dann liegt BitLocker ÜBER Tropfen: Windows verschlüsselt mit BitLocker, Tropfen "
                                   "verschlüsselt das Ergebnis noch einmal. Den BitLocker-Assistenten bedienst du "
                                   "selbst (Passwort, Wiederherstellungsschlüssel von BitLocker gut aufheben)."):
            return
        from tropfen.laufwerk import windows as W
        try:
            W.bitlocker_assistent(e.buchstabe)
        except Exception as ex:
            messagebox.showerror("BitLocker", str(ex))

    def pause(self):
        e = self._sel()
        if e is None:
            return
        if e.pause.is_set():
            e.pause.clear()
        else:
            e.pause.set()
        self._knoepfe()

    def entfernen(self):
        e = self._sel()
        if e is None or e.quelle != "partition":
            return
        if not e.eingebunden:
            messagebox.showinfo("Tropfen entfernen", "Bitte zuerst entsperren und einbinden.")
            return
        if self._abschlussbereit(e):
            self._abschliessen(e)
            return
        if not messagebox.askyesno("Tropfen entfernen", f"„{e.name}“ wieder entschlüsseln?\n\nDas läuft im Hintergrund, "
                                   "das Laufwerk bleibt benutzbar. Danach ist es ein normales Windows-Laufwerk ohne "
                                   "Tropfen-Schutz."):
            return
        self._bg("Entschlüsseln wird gestartet …", lambda: self.v.entfernen_starten(e))

    def _abschliessen(self, e):
        self._bg("Tropfen wird entfernt …", lambda: self.v.entfernen_abschliessen(e),
                 lambda l: (self._log_bg(f"Fertig: normales Laufwerk {l + ':' if l else ''}"), self.aktualisieren()))

    # ------------------------------------------------------------------ Schließen
    def _schliessen(self):
        offen = [e for e in self.v.eintraege if e.eingebunden]
        if not offen:
            for e in self.v.eintraege:                      # nichts eingebunden: nur noch laufende Umwandlungen anhalten
                self.v.wandler_stop(e)
            self._zumachen()
            return
        r = messagebox.askyesnocancel("Laufwerke", "Es sind noch Tropfen-Laufwerke eingebunden.\n\n"
                                      "Ja = alle sicher trennen und beenden\nNein = Fenster nur verkleinern "
                                      "(Laufwerke bleiben offen)\nAbbrechen = nichts tun")
        if r is None:
            return
        if r is False:
            self.w.iconify()
            return

        def work():
            self.v.alle_trennen(erzwingen=True)
            return [e.name for e in self.v.eintraege if e.eingebunden]

        def done(rest):
            if rest:
                messagebox.showwarning("Laufwerke", _t("Nicht getrennt: {0}").replace("{0}", ", ".join(rest)) + "\n\n" +
                                       _t("Das Fenster bleibt offen, damit Windows nicht an einer verschwundenen Platte "
                                          "hängt. Bitte Programme auf dem Laufwerk schließen und nochmal versuchen – "
                                          "notfalls Windows neu starten."))
                return
            self._zumachen()

        self._bg("Alle Laufwerke werden sicher getrennt …", work, done)

    def _zumachen(self):
        """Fenster schließen, ohne dass danach noch ein geplanter Aufruf ins Leere läuft."""
        self._zu = True
        try:
            self.w.after_cancel(self._tick_id)
        except (tk.TclError, ValueError, AttributeError):
            pass
        self.w.destroy()

    def _abmelden(self):
        try:
            self.v.alle_trennen(erzwingen=True)
        except Exception:
            pass


def festgehalten(ex) -> str:
    """Trennen ging nicht, weil Windows die Platte festhält: verständlich sagen, was jetzt hilft."""
    s = str(ex)
    if "nicht abgemeldet" not in s:
        return s
    return (_t("Windows hält die Tropfen-Platte noch fest. Sie bleibt deshalb eingebunden – so geht nichts verloren.")
            + "\n\n" + _t("Bitte Programme und Explorer-Fenster auf dem Laufwerk schließen und nochmal „Trennen“ "
                           "drücken. Hilft das nicht: Windows neu starten.") + "\n\n(" + s + ")")


def befehle_zeigen(parent, titel: str, text: str):
    """Befehle zum Abtippen/Kopieren zeigen (Linux: open-iscsi)."""
    d = tk.Toplevel(parent)
    d.title(titel)
    d.transient(parent)
    ttk.Label(d, wraplength=760, justify="left", text=(
        "Unter Linux stellt Tropfen die entschlüsselte Platte nur bereit (iSCSI, nur auf diesem PC). Einbinden geht mit "
        "open-iscsi – diese Befehle als root ausführen. Das Passwort darin gilt nur, solange die Platte läuft.")
              ).pack(padx=12, pady=(12, 6), anchor="w")
    rahmen = ttk.Frame(d)
    rahmen.pack(padx=12, pady=4, fill="both", expand=True)
    t = tk.Text(rahmen, height=min(16, text.count("\n") + 2), width=110, wrap="none", font=("Consolas", 9))
    quer = ttk.Scrollbar(rahmen, orient="horizontal", command=t.xview)      # lange Befehle seitlich lesen
    t.configure(xscrollcommand=quer.set)
    t.insert("1.0", text)
    t.configure(state="disabled")
    t.pack(fill="both", expand=True)
    quer.pack(fill="x")
    b = ttk.Frame(d)
    b.pack(pady=(4, 12))

    def kopieren():
        d.clipboard_clear()
        d.clipboard_append(text)

    ttk.Button(b, text="Kopieren", command=kopieren).pack(side="left", padx=4)
    ttk.Button(b, text="Schließen", command=d.destroy).pack(side="left", padx=4)
    mittig(d, parent)
    return d


def mittig(d, parent):
    """Dialog über dem Hauptfenster zeigen (Windows setzt neue Fenster sonst oft in die Ecke oben links)."""
    try:
        d.update_idletasks()
        top = parent.winfo_toplevel()
        if top.state() == "iconic":
            return
        w, h = d.winfo_reqwidth(), d.winfo_reqheight()
        x = top.winfo_rootx() + max(0, (top.winfo_width() - w) // 2)
        y = top.winfo_rooty() + max(0, (top.winfo_height() - h) // 3)
        d.geometry(f"+{x}+{y}")
    except tk.TclError:
        pass


class Eingabe(tk.Toplevel):
    """Kleiner Dialog für Passwort/Schlüssel (verdeckt). fehler: rote Zeile darüber (z. B. „falsches Passwort“)."""

    def __init__(self, parent, titel, text, geheim=False, fehler=""):
        super().__init__(parent)
        self.title(titel)
        self.transient(parent)
        self.res = None
        if fehler:
            ttk.Label(self, text=fehler, foreground="#b00020", wraplength=420).pack(padx=14, pady=(12, 0), anchor="w")
        ttk.Label(self, text=text, wraplength=420).pack(padx=14, pady=(12, 4), anchor="w")
        self.var = tk.StringVar()
        ent = ttk.Entry(self, textvariable=self.var, show="•" if geheim else "", width=56)
        ent.pack(padx=14, pady=4)
        if geheim:
            self.zeigen = tk.BooleanVar(value=False)
            ttk.Checkbutton(self, text="Zeichen anzeigen", variable=self.zeigen,
                            command=lambda: ent.configure(show="" if self.zeigen.get() else "•")).pack(padx=14, anchor="w")
        b = ttk.Frame(self)
        b.pack(pady=10)
        ttk.Button(b, text="OK", command=self._ok).pack(side="left", padx=4)
        ttk.Button(b, text="Abbrechen", command=self.destroy).pack(side="left", padx=4)
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())
        mittig(self, parent)
        ent.focus_set()
        self.grab_set()

    def _ok(self):
        self.res = self.var.get()
        self.destroy()

    @classmethod
    def fragen(cls, parent, titel, text, geheim=False, fehler=""):
        d = cls(parent, titel, text, geheim, fehler)
        parent.wait_window(d)
        return d.res


def wh_zeigen(parent, name: str, wh: str):
    """Wiederherstellungsschlüssel anzeigen – erst schließbar, wenn er gesichert wurde (wie bei BitLocker)."""
    d = tk.Toplevel(parent)
    d.title("Wiederherstellungsschlüssel – unbedingt sichern")
    d.transient(parent)
    ttk.Label(d, text=f"Wiederherstellungsschlüssel für „{name}“", font=("Segoe UI", 12, "bold")).pack(padx=14, pady=(12, 4))
    ttk.Label(d, wraplength=560, justify="left", text=(
        "Mit diesem Schlüssel kommst du an deine Daten, wenn du das Passwort vergisst. Ohne Passwort UND ohne "
        "diesen Schlüssel sind die Daten für immer weg – auch Tropfen kann dann nicht helfen. Aufschreiben, "
        "ausdrucken oder als Datei woanders speichern (nicht auf dem verschlüsselten Laufwerk).")).pack(padx=14, pady=4)
    e = ttk.Entry(d, font=("Consolas", 14), width=58, justify="center")
    e.insert(0, wh)
    e.configure(state="readonly")
    e.pack(padx=14, pady=8)
    bf = ttk.Frame(d)
    bf.pack(pady=4)

    def kopieren():
        d.clipboard_clear()
        d.clipboard_append(wh)

    def speichern():
        p = filedialog.asksaveasfilename(parent=d, title="Wiederherstellungsschlüssel speichern", defaultextension=".txt",
                                         initialfile=f"Tropfen-Wiederherstellungsschluessel-{name}.txt")
        if p:
            with open(p, "w", encoding="utf-8") as f:
                f.write(f"Tropfen-Laufwerk: {name}\nWiederherstellungsschlüssel:\n{wh}\n\n"
                        "Beim Entsperren statt des Passworts eingeben.\n")
            ok.set(True)
            fertig.state(["!disabled"])

    ttk.Button(bf, text="Kopieren", command=kopieren).pack(side="left", padx=4)
    ttk.Button(bf, text="Als Datei speichern…", command=speichern).pack(side="left", padx=4)
    ok = tk.BooleanVar(value=False)
    ttk.Checkbutton(d, text="Ich habe den Wiederherstellungsschlüssel sicher aufgehoben", variable=ok,
                    command=lambda: fertig.state(["!disabled"] if ok.get() else ["disabled"])).pack(pady=(8, 4))
    fertig = ttk.Button(d, text="Fertig", command=d.destroy)
    fertig.pack(pady=(0, 12))
    fertig.state(["disabled"])
    d.protocol("WM_DELETE_WINDOW", lambda: d.destroy() if ok.get() else messagebox.showinfo(
        "Wiederherstellungsschlüssel", "Bitte erst sichern und das Häkchen setzen.", parent=d))
    mittig(d, parent)
    d.grab_set()
    parent.wait_window(d)


class NeuDialog(tk.Toplevel):
    ARTEN = (("umwandeln", "Laufwerk verschlüsseln – Daten bleiben erhalten (wie BitLocker)"),
             ("container", "Container-Datei als Laufwerk – auch auf einem BitLocker-Laufwerk (= Tropfen über BitLocker)"),
             ("partition", "Partition neu einrichten – ALLES darauf wird gelöscht"),
             ("datentraeger", "Ganzer Datenträger neu (z. B. USB-Stick) – ALLES darauf wird gelöscht"))

    def __init__(self, app: Fenster):
        super().__init__(app.w)
        self.app = app
        self.title("Neues Tropfen-Laufwerk")
        self.transient(app.w)
        self.art = tk.StringVar(value="umwandeln" if WIN else "container")
        f = ttk.Frame(self, padding=12)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="1. Was soll verschlüsselt werden?", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        for k, txt in self.ARTEN:
            rb = ttk.Radiobutton(f, text=txt, value=k, variable=self.art, command=self._ziele)
            rb.pack(anchor="w", padx=10)
            if not WIN and k != "container":
                rb.state(["disabled"])
        ttk.Label(f, text="2. Wo?", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
        self.ziel = tk.StringVar()
        self.ziel_box = ttk.Combobox(f, textvariable=self.ziel, state="readonly", width=90)
        self.ziel_box.pack(anchor="w", padx=10, pady=2)
        cf = ttk.Frame(f)
        cf.pack(anchor="w", padx=10, fill="x")
        self.c_pfad = tk.StringVar()
        self.c_groesse = tk.StringVar(value="10")
        ttk.Label(cf, text="Datei:").grid(row=0, column=0, sticky="w")
        ttk.Entry(cf, textvariable=self.c_pfad, width=62).grid(row=0, column=1, sticky="w", padx=4)
        ttk.Button(cf, text="…", width=3, command=self._datei).grid(row=0, column=2)
        ttk.Label(cf, text="Größe (GB):").grid(row=1, column=0, sticky="w")
        gz = ttk.Frame(cf)
        gz.grid(row=1, column=1, sticky="w", padx=4, pady=(2, 0))
        ttk.Entry(gz, textvariable=self.c_groesse, width=10).pack(side="left")
        ttk.Button(gz, text="So groß wie möglich", command=self._max).pack(side="left", padx=(8, 0))
        self.c_frame = cf
        self.hinweis = ttk.Label(f, text="", foreground="#8a4b00", wraplength=760, justify="left")
        self.hinweis.pack(anchor="w", padx=10, pady=(4, 0))
        ttk.Label(f, text="3. Name und Passwort", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
        g = ttk.Frame(f)
        g.pack(anchor="w", padx=10)
        self.name = tk.StringVar(value="Tropfen")
        self.pw1, self.pw2 = tk.StringVar(), tk.StringVar()
        ttk.Label(g, text="Name:").grid(row=0, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.name, width=30).grid(row=0, column=1, sticky="w", padx=4)
        ttk.Label(g, text="Passwort:").grid(row=1, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.pw1, show="•", width=40).grid(row=1, column=1, sticky="w", padx=4)
        ttk.Label(g, text="Wiederholen:").grid(row=2, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.pw2, show="•", width=40).grid(row=2, column=1, sticky="w", padx=4)
        self.staerke = ttk.Label(g, text="")
        self.staerke.grid(row=1, column=2, sticky="w", padx=6)
        self.pw1.trace_add("write", lambda *a: self._staerke())
        ttk.Label(f, text="4. Optionen", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
        self.gruendlich = tk.BooleanVar(value=True)
        self.auto = tk.BooleanVar(value=False)
        self.bl = tk.BooleanVar(value=False)
        self.cb_gr = ttk.Checkbutton(f, text="Gründlich: auch den freien Platz verschlüsseln (alte Reste unlesbar, dauert länger)",
                                     variable=self.gruendlich)
        self.cb_gr.pack(anchor="w", padx=10)
        cb = ttk.Checkbutton(f, text="Auf diesem PC automatisch entsperren (wie BitLocker „automatisch entsperren“)",
                             variable=self.auto)
        cb.pack(anchor="w", padx=10)
        cb2 = ttk.Checkbutton(f, text="Danach BitLocker darauf einschalten (Tropfen UNTER BitLocker – doppelt)",
                              variable=self.bl)
        cb2.pack(anchor="w", padx=10)
        if not WIN:
            cb.state(["disabled"])
            cb2.state(["disabled"])
        b = ttk.Frame(f)
        b.pack(pady=(14, 0))
        ttk.Button(b, text="Verschlüsseln", command=self._los).pack(side="left", padx=4)
        ttk.Button(b, text="Abbrechen", command=self.destroy).pack(side="left", padx=4)
        self._ziele()
        mittig(self, app.w)
        self.grab_set()

    def _staerke(self):
        from tropfen.core.keys import estimate_bits, strength_text
        txt, lvl = strength_text(estimate_bits(self.pw1.get()))
        self.staerke.configure(text=txt if self.pw1.get() else "",
                               foreground={"err": "#b00020", "warn": "#8a4b00"}.get(lvl, "#1b5e20"))

    def _datei(self):
        p = filedialog.asksaveasfilename(parent=self, title="Container-Datei", defaultextension=".tlw",
                                         initialfile="Tropfen-Laufwerk.tlw", filetypes=[("Tropfen-Laufwerk", "*.tlw")])
        if p:
            self.c_pfad.set(p)
            self._ziele_hinweis()

    def _max(self):
        p = self.c_pfad.get().strip()
        if not p:
            return
        try:
            frei = shutil.disk_usage(os.path.dirname(os.path.abspath(p))).free
            self.c_groesse.set(f"{max(0.1, frei * 0.98 / (1 << 30)):.1f}")
        except OSError:
            pass

    def _kandidaten(self):
        inv = self.app.inv or {"disks": []}
        art = self.art.get()
        out = []
        for d in inv["disks"]:
            if art == "datentraeger":
                if d.get("IsBoot") or d.get("IsSystem") or any(p.get("System") for p in d["Teile"]):
                    continue
                out.append((_t("Datenträger {0}: {1} ({2}), {3}").replace("{0}", str(d["Number"])).replace("{1}", d["Name"])
                            .replace("{2}", d["Bus"]).replace("{3}", groesse(d["Size"])), d, None))
                continue
            for p in d["Teile"]:
                if p.get("System") or p.get("Tropfen") or p.get("Typ") in ("Reserved", "Recovery", "System"):
                    continue
                if art == "umwandeln" and ((p.get("FS") or "").upper() != "NTFS" or (p.get("BitLocker") or {}).get("an")):
                    continue
                lab = f"{p['Letter'] + ': ' if p.get('Letter') else ''}{p.get('Label') or ''} – " \
                      f"{p.get('FS') or _t('ohne Dateisystem')}, {groesse(p['Size'])} (" + \
                      _t("Datenträger {0}, Partition {1}").replace("{0}", str(d["Number"])).replace("{1}", str(p["Nr"])) + ")"
                if (p.get("BitLocker") or {}).get("an"):
                    lab += " 🔒 BitLocker"
                out.append((lab, d, p))
        return out

    def _ziele(self):
        art = self.art.get()
        if art == "container":
            self.ziel_box.pack_forget()
            self.c_frame.pack(anchor="w", padx=10, fill="x", before=self.hinweis)
            self.cb_gr.configure(text="Gründlich: Container ganz mit verschlüsselten Daten füllen (belegt sofort den Platz)")
            self.gruendlich.set(False)
            self.cb_gr.state(["!disabled"])           # war beim Umwandeln gesperrt (dort wird ohnehin alles verschlüsselt)
        else:
            self.c_frame.pack_forget()
            self.ziel_box.pack(anchor="w", padx=10, pady=2, before=self.hinweis)
            self.kand = self._kandidaten()
            self.ziel_box.configure(values=[k[0] for k in self.kand])
            self.ziel.set(self.kand[0][0] if self.kand else "")
            self.cb_gr.configure(text="Gründlich: auch den freien Platz verschlüsseln (alte Reste unlesbar, dauert länger)")
            self.gruendlich.set(True)
            if art == "umwandeln":
                self.cb_gr.state(["disabled"])
            else:
                self.cb_gr.state(["!disabled"])
        self._ziele_hinweis()

    def _ziele_hinweis(self):
        art = self.art.get()
        h = {"umwandeln": "Nur NTFS-Laufwerke ohne BitLocker. Tropfen verkleinert das Dateisystem um 32 MiB (dort liegen "
                          "Kopf und Schlüssel), dann wird im Hintergrund verschlüsselt. Vorher eine Sicherung zu machen "
                          "ist trotzdem klug.",
             "container": "Tropfen ÜBER BitLocker: einfach die Datei auf ein BitLocker-Laufwerk legen (z. B. C:).",
             "partition": "Achtung: alle Daten auf der Partition werden gelöscht.",
             "datentraeger": "Achtung: alle Partitionen und Daten auf dem Datenträger werden gelöscht."}[art]
        if art == "container" and self.c_pfad.get() and self.app.inv:
            l = buchstabe_von(self.c_pfad.get())
            if l and any(p.get("Letter") == l and (p.get("BitLocker") or {}).get("an") for d in self.app.inv["disks"] for p in d["Teile"]):
                h = f"{l}: ist mit BitLocker verschlüsselt → dieser Container liegt ÜBER BitLocker (doppelt geschützt)."
        self.hinweis.configure(text=h)

    def _los(self):
        art, name = self.art.get(), self.name.get().strip() or "Tropfen"
        pw = self.pw1.get()
        if not pw or pw != self.pw2.get():
            messagebox.showerror("Passwort", "Die beiden Passwörter sind leer oder nicht gleich.", parent=self)
            return
        if len(pw) < 8 and not messagebox.askyesno("Passwort", "Das Passwort ist sehr kurz. Trotzdem nehmen?", parent=self):
            return
        v, app = self.app.v, self.app
        opts = {"auto": self.auto.get(), "bl": self.bl.get()}
        if art == "container":
            pfad = self.c_pfad.get().strip()
            try:
                gb = float(self.c_groesse.get().replace(",", "."))
            except ValueError:
                gb = 0
            if not pfad or gb < 0.08:
                messagebox.showerror("Container", "Bitte Datei und Größe (mindestens 0,08 GB) angeben.", parent=self)
                return
            gr = self.gruendlich.get()
            work = lambda: v.neu_container(pfad, int(gb * (1 << 30)), name, pw, gr, fortschritt=app._schritt_bg)
        else:
            k = next((k for k in getattr(self, "kand", []) if k[0] == self.ziel.get()), None)
            if k is None:
                messagebox.showerror("Laufwerk", "Bitte ein Ziel auswählen.", parent=self)
                return
            _lab, d, p = k
            if art in ("partition", "datentraeger"):
                was = _t("Datenträger {0} ({1})").replace("{0}", str(d["Number"])).replace("{1}", d["Name"]) \
                    if art == "datentraeger" else (f"{p['Letter']}:" if p.get("Letter") else _t("Partition {0} auf Datenträger {1}")
                                                   .replace("{0}", str(p["Nr"])).replace("{1}", str(d["Number"])))
                ein = Eingabe.fragen(self, "Wirklich alles löschen?", f"ALLE Daten auf {was} werden gelöscht.\n"
                                     "Zum Bestätigen LÖSCHEN eintippen:")
                if (ein or "").strip().upper() not in ("LÖSCHEN", "LOESCHEN", "DELETE"):
                    return
                gr = self.gruendlich.get()
                if art == "partition":
                    work = lambda: v.neu_partition(d["Number"], p["Nr"], name, pw, gr, inventar=app.inv,
                                                   fortschritt=app._schritt_bg)
                else:
                    work = lambda: v.neu_partition(d["Number"], None, name, pw, gr, inventar=app.inv,
                                                   ganzer_datentraeger=True, fortschritt=app._schritt_bg)
            else:
                if not messagebox.askyesno("Ohne Datenverlust verschlüsseln", f"{p.get('Letter', '?')}: wird jetzt "
                                           "verschlüsselt. Bitte vorher Programme und Fenster auf diesem Laufwerk "
                                           "schließen. Das Laufwerk ist danach sofort wieder da (über Tropfen), die "
                                           "Verschlüsselung läuft im Hintergrund.\n\nWeiter?", parent=self):
                    return
                work = lambda: v.umwandeln(d["Number"], p["Nr"], name, pw, inventar=app.inv, fortschritt=app._schritt_bg)
        self.destroy()

        def fertig(r):
            e, wh = r
            wh_zeigen(app.w, e.name, wh)
            if opts["auto"] and WIN:
                try:
                    v.auto_an(e)
                except Exception as ex:
                    messagebox.showwarning("Automatisch entsperren", str(ex))
            if opts["bl"] and e.buchstabe:
                from tropfen.laufwerk import windows as W
                try:
                    W.bitlocker_assistent(e.buchstabe)
                except Exception as ex:
                    messagebox.showwarning("BitLocker", str(ex))
            if not WIN and e.eingebunden:
                app._linux_befehle(e)
            app.aktualisieren()

        app._bg("Tropfen-Laufwerk wird eingerichtet …", work, fertig)


class SchluesselDialog(tk.Toplevel):
    NAMEN = {"passwort": "Passwort", "wiederherstellung": "Wiederherstellungsschlüssel", "auto": "Dieser PC (automatisch)",
             "datei": "Schlüsseldatei"}

    def __init__(self, app: Fenster, e):
        super().__init__(app.w)
        self.app, self.e = app, e
        self.title(f"Schlüssel – {e.name}")
        self.transient(app.w)
        f = ttk.Frame(self, padding=12)
        f.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(f, columns=("art", "name", "zeit"), show="headings", height=7)
        for c, t, w in (("art", "Art", 200), ("name", "Bezeichnung", 220), ("zeit", "Angelegt", 160)):
            self.tree.heading(c, text=_t(t))
            self.tree.column(c, width=w)
        self.tree.pack(fill="both", expand=True)
        b = ttk.Frame(f)
        b.pack(fill="x", pady=(8, 0))
        for txt, cmd in (("Passwort hinzufügen…", self.pw_neu), ("Passwort ändern…", self.pw_aendern),
                         ("Neuer Wiederherstellungsschlüssel…", self.wh_neu), ("Entfernen", self.weg)):
            ttk.Button(b, text=txt, command=cmd).pack(side="left", padx=(0, 6))
        self.auto = tk.BooleanVar(value=app.v.auto_hat(e) if WIN else False)
        cb = ttk.Checkbutton(f, text="Auf diesem PC automatisch entsperren", variable=self.auto, command=self.auto_set)
        cb.pack(anchor="w", pady=(8, 0))
        if not WIN:
            cb.state(["disabled"])
        self._fuellen()
        mittig(self, app.w)

    def _fuellen(self):
        self.tree.delete(*self.tree.get_children())
        for s in self.e.lw.kopf.get("slots", []):
            self.tree.insert("", "end", iid=s["id"], values=(_t(self.NAMEN.get(s["art"], s["art"])), _t(s.get("name", "")),
                                                            s.get("zeit", "").replace("T", " ")))

    def _bg(self, text, work, done=None):
        self.app._bg(text, work, lambda r: (self._fuellen(), done and done(r)))

    def pw_neu(self):
        p1 = Eingabe.fragen(self, "Passwort hinzufügen", "Neues zusätzliches Passwort:", geheim=True)
        if not p1:
            return
        if Eingabe.fragen(self, "Passwort hinzufügen", "Noch einmal:", geheim=True) != p1:
            messagebox.showerror("Passwort", "Nicht gleich.", parent=self)
            return
        self._bg("Passwort wird hinzugefügt …", lambda: self.e.lw.slot_hinzufuegen("passwort", p1, "Passwort", self.app.v.kdf))

    def pw_aendern(self):
        alt = Eingabe.fragen(self, "Passwort ändern", "Bisheriges Passwort:", geheim=True)
        if not alt:
            return
        neu = Eingabe.fragen(self, "Passwort ändern", "Neues Passwort:", geheim=True)
        if not neu or Eingabe.fragen(self, "Passwort ändern", "Neues Passwort noch einmal:", geheim=True) != neu:
            return
        self._bg("Passwort wird geändert …", lambda: self.e.lw.passwort_aendern(alt, neu, self.app.v.kdf))

    def wh_neu(self):
        if not messagebox.askyesno("Wiederherstellungsschlüssel", "Neuen Wiederherstellungsschlüssel erzeugen? Der alte "
                                   "gilt danach nicht mehr.", parent=self):
            return
        self._bg("Neuer Wiederherstellungsschlüssel …", self.e.lw.wh_erneuern,
                 lambda wh: wh_zeigen(self, self.e.name, wh))

    def weg(self):
        s = self.tree.selection()
        if not s:
            return
        if not messagebox.askyesno("Entfernen", "Diesen Schlüssel wirklich entfernen?", parent=self):
            return
        self._bg("Schlüssel wird entfernt …", lambda: self.e.lw.slot_entfernen(s[0]))

    def auto_set(self):
        v, e = self.app.v, self.e
        self._bg("Automatisch entsperren …", (lambda: v.auto_an(e)) if self.auto.get() else (lambda: v.auto_aus(e)))


def run(auto: bool = False):
    from tropfen.gui.app import setup_language
    setup_language()
    root = tk.Tk()
    try:
        from tropfen.data.config import load_config
        from tropfen.gui import theme
        c = load_config()
        theme.apply(root, c.get("ui_modus", "system"), float(c.get("ui_scale", 1.0)), bool(c.get("ui_kontrast", False)))
    except Exception:
        pass
    if WIN:
        from tropfen.laufwerk.windows import ist_admin
        if not ist_admin():
            root.withdraw()
            messagebox.showerror("Laufwerke", "Für Laufwerke braucht Tropfen Administratorrechte (wie BitLocker). "
                                 "Bitte über den Knopf „Laufwerke verschlüsseln“ in Tropfen starten – Windows fragt "
                                 "dann nach.")
            root.destroy()
            return
    Fenster(root, auto=auto)
    if auto:                                     # beim Anmelden: still im Hintergrund (Taskleiste)
        root.iconify()
    root.mainloop()
