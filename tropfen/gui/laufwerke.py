"""(3.9.7) Fenster „Laufwerke verschlüsseln“ – wie BitLocker, auch über oder unter BitLocker.

Läuft als eigener Prozess mit Administratorrechten (python -m tropfen laufwerke). Das Fenster muss offen bleiben
(oder minimiert), solange Tropfen-Laufwerke eingebunden sind – beim Schließen werden sie sicher getrennt."""
import os, shutil, sys, threading, time, traceback

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from tropfen.laufwerk import kopf as K
from tropfen.laufwerk.dienst import Verwaltung, WIN, cfg_laden
from tropfen.version import VERSION
from tropfen.i18n import roh, t as _t

ZUSTAND = {"fertig": "verschlüsselt", "verschluesseln": "wird verschlüsselt", "entschluesseln": "wird entschlüsselt",
           "klar": "entschlüsselt – Abschluss offen"}
# gesperrt mitten in einer Umwandlung: sie ruht und geht beim nächsten Einbinden an derselben Stelle weiter
RUHT = {"verschluesseln": "🔒 gesperrt – Verschlüsseln ruht", "entschluesseln": "🔒 gesperrt – Entschlüsseln ruht",
        "klar": "🔒 gesperrt – Abschluss offen"}
# Zustand des iSCSI-Dienstes von Windows in Worten (der Dienst startet von selbst, wenn Tropfen ihn braucht)
DIENST = {"Running": "läuft", "Stopped": "aus (startet bei Bedarf)", "StartPending": "startet …",
          "StopPending": "hält an …", "Disabled": "deaktiviert – in „Dienste“ auf „Manuell“ stellen",
          "Missing": "fehlt"}


def protokoll_pfad() -> str:
    from tropfen.data.config import config_dir
    return os.path.join(config_dir(), "laufwerke-protokoll.txt")


def protokoll_schreiben(eintraege):
    """Protokoll auch als Datei (für die Fehlersuche, wenn das Fenster schon zu ist). Höchstens ~1 MB, dann wird die
       alte Datei zu …-protokoll.1.txt. Enthält keine Passwörter oder Schlüssel."""
    try:
        p = protokoll_pfad()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if os.path.exists(p) and os.path.getsize(p) > (1 << 20):
            os.replace(p, p[:-4] + ".1.txt")
        with open(p, "a", encoding="utf-8") as f:
            for t, m in eintraege:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t))}  {m}\n")
    except OSError:
        pass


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
        if auto:
            self._log_bg(f"Tropfen {VERSION}: Fenster „Laufwerke“ beim Anmelden gestartet")
        else:
            self._log_bg(f"Tropfen {VERSION}: Fenster „Laufwerke“ gestartet")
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
                              ("bitlocker", "BitLocker darauf einschalten…", self.bitlocker_darauf),
                              ("pause", "⏸ Umwandlung pausieren", self.pause),
                              ("entfernen", "Tropfen entfernen (entschlüsseln)…", self.entfernen)):
            b = ttk.Button(b2, text=txt, command=cmd)
            b.pack(side="left", padx=(0, 6))
            self.btn[key] = b
        # Seltenere Aktionen: Knopf „Mehr“ und Rechtsklick auf ein Laufwerk
        self.mehr = tk.Menu(self.w, tearoff=0)
        self.MEHR = [("umbenennen", "Umbenennen…", self.umbenennen), ("sichern", "Kopf sichern…", self.kopf_sichern),
                     ("einspielen", "Kopf-Sicherung einspielen…", self.kopf_einspielen),
                     ("sichtbar", "Wieder als normales Laufwerk zeigen…", self.sichtbar_machen), None,
                     ("vergessen", "Aus der Liste nehmen (Datei bleibt)", self.vergessen),
                     ("fehler", "Fehler anzeigen", self.fehler_zeigen), None,
                     ("protokoll", "Protokoll-Datei öffnen", self.protokoll_oeffnen)]
        for m in self.MEHR:
            if m is None:
                self.mehr.add_separator()
            else:
                self.mehr.add_command(label=m[1], command=m[2])
        mb = ttk.Menubutton(b2, text="Mehr", menu=self.mehr, direction="below")      # zeigt selbst einen Pfeil
        mb.pack(side="left", padx=(0, 6))
        self.btn["mehr"] = mb
        self.tree.bind("<Button-3>", self._kontext)
        try:                                               # Hinweis in der leeren Liste – in deren Hintergrundfarbe
            hg = ttk.Style().lookup("Treeview", "fieldbackground") or ttk.Style().lookup("Treeview", "background")
            tk.Label(self.tree, bg=hg).destroy()
        except tk.TclError:
            hg = None
        self.leer = tk.Label(self.tree, fg="#777777", justify="center", **({"bg": hg} if hg else {}), text=(
            "Noch keine Tropfen-Laufwerke.\n\nOben links auf „＋ Neues Tropfen-Laufwerk…“ klicken – oder eine "
            "vorhandene Container-Datei öffnen."))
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
        self._logq.append((time.time(), _t(msg)))

    def _schritt_bg(self, msg):
        """Fortschritt einer langen Arbeit: steht im Protokoll und über dem Balken (aus dem Hintergrund-Thread)."""
        self._schritt = msg
        self._log_bg(msg)

    def _log_flush(self):
        if not self._logq:
            return
        eintraege, self._logq = self._logq, []
        self.log.configure(state="normal")
        self.log.insert("end", "\n".join(f"{time.strftime('%H:%M:%S', time.localtime(t))}  {m}" for t, m in eintraege)
                        + "\n")
        zeilen = int(self.log.index("end-1c").split(".")[0])
        if zeilen > 3000:                                   # Fenster läuft oft tagelang: nicht endlos wachsen
            self.log.delete("1.0", f"{zeilen - 2000}.0")
        self.log.see("end")
        self.log.configure(state="disabled")
        protokoll_schreiben(eintraege)

    def _bg(self, text: str, work, done=None, danach=None):
        """Langsame Arbeit (PowerShell, Schlüsselableitung) im Hintergrund; Fenster bleibt bedienbar.
           danach: wird immer aufgerufen (auch nach einem Fehler), z. B. um die Liste neu einzulesen."""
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
            if danach:
                self.w.after(50, danach)

        self.w.after(150, poll)

    def _sel(self):
        s = self.tree.selection()
        if not s:
            return None
        i = int(s[0])
        return self.v.eintraege[i] if i < len(self.v.eintraege) else None

    def _moeglich(self, e) -> dict:
        """Was mit dem gewählten Laufwerk gerade geht (für Knöpfe, „Mehr“ und das Rechtsklick-Menü)."""
        lesbar = e is not None and e.lw is not None
        return {"ein": lesbar and not e.eingebunden, "aus": e is not None and e.eingebunden,
                "explorer": e is not None and bool(e.buchstabe),
                "schluessel": lesbar, "bitlocker": lesbar and bool(e.buchstabe) and WIN and not self._bl_darauf(e),
                "pause": lesbar and e.eingebunden and e.lw.wandelt,
                "entfernen": lesbar and e.quelle == "partition",
                "umbenennen": lesbar, "sichern": lesbar,
                "einspielen": e is not None and not e.eingebunden and not lesbar and e.fehler_art == "kopf",
                "sichtbar": e is not None and WIN and e.quelle == "partition" and e.fehler_art == "klartext",
                "vergessen": e is not None and e.quelle == "container" and not e.eingebunden,
                "fehler": e is not None and bool(e.fehler), "protokoll": True}

    def _knoepfe(self):
        e = self._sel()
        geht = self._moeglich(e)
        on = lambda k, c: self.btn[k].state(["!disabled"] if c and not self.busy else ["disabled"])
        for k in ("neu", "hinzu", "neu_laden"):
            on(k, True)
        for k in ("ein", "aus", "explorer", "schluessel", "bitlocker", "pause", "entfernen"):
            on(k, geht[k])
        on("mehr", True)
        for i, m in enumerate(self.MEHR):
            if m is not None:
                self.mehr.entryconfigure(i, state="normal" if geht[m[0]] and not self.busy else "disabled")
        if e is not None:
            self.btn["pause"].configure(text="▶ Umwandlung fortsetzen" if e.pause.is_set() else "⏸ Umwandlung pausieren")
        if self.v.eintraege:
            self.leer.place_forget()
        else:
            self.leer.place(relx=0.5, rely=0.55, anchor="center")

    def _kontext(self, ev):
        """Rechtsklick auf ein Laufwerk: alle Aktionen, die gerade gehen."""
        iid = self.tree.identify_row(ev.y)
        if not iid or self.busy:
            return
        self.tree.selection_set(iid)
        self._knoepfe()
        e = self._sel()
        geht = self._moeglich(e)
        m = tk.Menu(self.w, tearoff=0)
        for k, txt, cmd in (("ein", "🔓 Entsperren und einbinden…", self.einbinden), ("aus", "🔒 Trennen (sperren)", self.trennen),
                            ("explorer", "📂 Im Explorer öffnen", self.explorer),
                            ("schluessel", "🔑 Schlüssel verwalten…", self.schluessel)):
            if geht[k]:
                m.add_command(label=txt, command=cmd)
        if m.index("end") is not None:
            m.add_separator()
        for x in self.MEHR:
            if x is not None and geht[x[0]]:
                m.add_command(label=x[1], command=x[2])
        if m.index("end") is not None:
            m.tk_popup(ev.x_root, ev.y_root)

    def _liste(self):
        sel = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        for i, e in enumerate(self.v.eintraege):
            info = e.info or {}
            z = info.get("zustand", "?")
            txt = _t(ZUSTAND.get(z, z))
            if e.lw is None and e.fehler and not e.eingebunden:
                txt = _t({"fehlt": "⚠ Datei nicht gefunden" if e.quelle == "container" else "⚠ nicht gefunden",
                          "kopf": "⚠ Kopf beschädigt", "klartext": "⚠ schon entschlüsselt (versteckt)"}
                         .get(e.fehler_art, "⚠ nicht lesbar"))
            elif e.lw is not None and e.lw.offen and e.lw.wandelt:
                txt += f" – {self._erledigt(e) * 100:.1f} %"
            elif z == "fertig":
                txt = _t("🔒 gesperrt") if not e.eingebunden else _t("🔓 offen")
            elif not e.eingebunden and z in RUHT:
                txt = _t(RUHT[z])
            if e.fehler and not txt.startswith("⚠"):
                txt += " ⚠"
            ort = e.pfad if e.quelle == "container" else \
                _t("Datenträger {0}, Partition {1}").replace("{0}", str(e.disk)).replace("{1}", str(e.part))
            gr = info.get("groesse") or (e.groesse if e.quelle == "partition" else 0)
            self.tree.insert("", "end", iid=str(i), values=(e.name, ort, groesse(gr) if gr else "–", txt,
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
            self._auftrag_pruefen()
        except Exception as ex:                       # nie den Takt abbrechen
            self._log_bg(f"Auftrag aus dem Explorer: {ex}")
        try:
            for e in self.v.eintraege:
                if e.meldung == "entschluesselt":
                    e.meldung = ""
                    self._liste()
                    if messagebox.askyesno("Tropfen entfernen", f"„{e.name}“ ist vollständig entschlüsselt.\n\n"
                                           "Jetzt abschließen? Danach ist es wieder ein ganz normales Windows-Laufwerk "
                                           "(ohne Tropfen)."):
                        self._abschliessen(e)
                # nur Fehler einer laufenden Umwandlung melden – nicht gefundene oder kaputte Laufwerke stehen schon
                # mit ⚠ in der Liste (sonst käme z. B. bei jedem Start eine Meldung für einen abgezogenen USB-Stick)
                if e.fehler and e.lw is not None and not getattr(e, "_gemeldet", False):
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
        erstes = not getattr(self, "_aufgeraeumt", False)
        self._aufgeraeumt = True

        def work():
            inv = None
            if WIN:
                from tropfen.laufwerk import windows as W
                if erstes:                              # Reste eines abgestürzten Tropfen zuerst wegräumen – sie
                    try:                                # würden Windows-Datenträgerbefehle sonst lange hängen lassen
                        msg = W.aufraeumen(nur_tote=True)
                        if not msg.startswith("alte Tropfen-Sitzungen: 0,"):
                            self._log_bg("Aufräumen: " + msg)
                    except Exception as ex:             # darf die Liste nie verhindern
                        self._log_bg(f"Aufräumen: {ex}")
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
        if e.lw is None and e.fehler and not e.eingebunden:
            self.fehler_zeigen()
        elif e.buchstabe:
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
            if frage and messagebox.askyesno("Laufwerk wird benutzt", _t(frage) + "\n\n" + _t(
                    "Trotzdem trennen? Ungespeicherte Änderungen in offenen Programmen auf diesem Laufwerk gehen dann verloren.")):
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

    def neu(self, vorwahl: str = None):
        NeuDialog(self, vorwahl=vorwahl)

    # ------------------------------------------------------------------ Aufträge aus dem Explorer
    def _auftrag_pruefen(self):
        """Auftrag vom Explorer-Rechtsklick abholen (auftrag_geben) und wie einen Klick im Fenster ausführen –
           alles Wichtige fragt weiter nach (Passwort, „Trotzdem trennen?“)."""
        a = auftrag_holen()
        if a is None or self.busy:
            if a is not None: auftrag_zurueck(a)            # gerade beschäftigt: beim nächsten Takt nochmal
            return
        art, ziel = a["art"], a.get("ziel", "")
        self._nach_vorn()
        if art == "verwalten":
            return
        if art == "oeffnen":
            e = next((x for x in self.v.eintraege if x.quelle == "container" and os.path.normcase(os.path.abspath(
                x.pfad or "")) == os.path.normcase(os.path.abspath(ziel))), None)
            if e is None:
                try:
                    self.v.container_hinzufuegen(ziel)
                except Exception as ex:
                    messagebox.showerror("Container", str(ex), parent=self.w); return
                self._liste()
                e = next((x for x in self.v.eintraege if x.quelle == "container" and os.path.normcase(os.path.abspath(
                    x.pfad or "")) == os.path.normcase(os.path.abspath(ziel))), None)
            if e is not None:
                self._waehlen(e)
                if not e.eingebunden: self.einbinden(e)
            return
        lw = ziel[:1].upper()
        e = next((x for x in self.v.eintraege if (x.buchstabe or "").upper().startswith(lw)), None) if lw else None
        if art == "sperren":
            if e is None or not e.eingebunden:
                messagebox.showinfo("Laufwerke", _t("{0}: ist kein offenes Tropfen-Laufwerk.").replace("{0}", lw), parent=self.w)
                return
            self._waehlen(e)
            self.trennen()
        elif art == "verschluesseln":
            if e is not None:
                self._waehlen(e)
                messagebox.showinfo("Laufwerke", _t("{0}: ist schon ein Tropfen-Laufwerk.").replace("{0}", lw), parent=self.w)
                return
            self.neu(vorwahl=lw)

    def _waehlen(self, e):
        i = self.v.eintraege.index(e)
        if self.tree.exists(str(i)):
            self.tree.selection_set(str(i)); self.tree.see(str(i))
            self._knoepfe()

    def _nach_vorn(self):
        try:
            self.w.deiconify(); self.w.lift(); self.w.focus_force()
        except tk.TclError:
            pass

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
        if e is None or e.lw is None:
            return
        p = filedialog.asksaveasfilename(title="Kopf-Sicherung speichern", defaultextension=".tlwkopf",
                                         initialfile=f"{e.name}-kopf.tlwkopf",
                                         filetypes=[("Tropfen-Kopfsicherung", "*.tlwkopf")])
        if not p:
            return
        if e.buchstabe and buchstabe_von(p) == e.buchstabe and not messagebox.askyesno(
                "Kopf sichern", "Die Sicherung soll auf das Laufwerk selbst? Ist der Kopf kaputt, kommst du an sie "
                "dann nicht mehr heran.\n\nTrotzdem dort speichern?"):
            return
        try:
            with open(p, "wb") as f:
                f.write(e.lw.kopf_sichern())
        except (OSError, ValueError) as ex:
            messagebox.showerror("Kopf sichern", str(ex))
            return
        messagebox.showinfo("Kopf sichern", "Gespeichert. Die Sicherung hilft, wenn der Kopf auf dem Laufwerk "
                            "beschädigt wird („Mehr → Kopf-Sicherung einspielen…“). Sie enthält die Schlüssel nur "
                            "verpackt – ohne Passwort oder Wiederherstellungsschlüssel nutzlos.")

    def kopf_einspielen(self):
        """Beide Kopf-Kopien kaputt: Sicherung zurückschreiben (nur mit Passwort oder Wiederherstellungsschlüssel)."""
        e = self._sel()
        if e is None or e.eingebunden:
            return
        p = filedialog.askopenfilename(title="Kopf-Sicherung einspielen",
                                       filetypes=[("Tropfen-Kopfsicherung", "*.tlwkopf"), ("Alle Dateien", "*.*")])
        if not p:
            return
        try:
            with open(p, "rb") as f:
                blob = f.read(1 << 20)
        except OSError as ex:
            messagebox.showerror("Kopf-Sicherung einspielen", str(ex))
            return
        g = Eingabe.fragen(self.w, "Kopf-Sicherung einspielen", "Passwort – oder den Wiederherstellungsschlüssel "
                           "(48 Ziffern) – wie zur Zeit der Sicherung:", geheim=True)
        if not g:
            return
        self._bg("Kopf-Sicherung wird eingespielt …", lambda: self.v.kopf_wiederherstellen(e, blob, g),
                 lambda _r: messagebox.showinfo("Kopf-Sicherung einspielen", f"„{e.name}“: Kopf wiederhergestellt. "
                                                "Das Laufwerk lässt sich wieder entsperren."))

    def umbenennen(self):
        e = self._sel()
        if e is None or e.lw is None:
            return

        def fragen():
            n = Eingabe.fragen(self.w, "Umbenennen", "Neuer Name für das Tropfen-Laufwerk:")
            if n and n.strip():
                self._bg("Umbenennen …", lambda: (e.lw.umbenennen(n.strip()), setattr(e, "info", e.lw.info())),
                         lambda _r: self._spaeter_sperren(e))
            else:
                self._spaeter_sperren(e)

        if e.lw.offen:
            fragen()
            return
        g = Eingabe.fragen(self.w, "Umbenennen", "Zum Umbenennen erst entsperren – Passwort oder "
                           "Wiederherstellungsschlüssel:", geheim=True)
        if not g:
            return

        def work():
            if not self.v.entsperren(e, g):
                raise PermissionError("Passwort oder Wiederherstellungsschlüssel stimmt nicht.")
        self._bg("Entsperren …", work, lambda _r: fragen())

    def sichtbar_machen(self):
        e = self._sel()
        if e is None or e.fehler_art != "klartext" or not WIN:
            return
        if not messagebox.askyesno("Wieder als normales Laufwerk zeigen", _t(
                "Partition {0} auf Datenträger {1} ist schon entschlüsselt. Ihren Typ wieder auf „normale Daten“ "
                "setzen, damit Windows sie als Laufwerk zeigt? Die Daten selbst bleiben unverändert.")
                .replace("{0}", str(e.part)).replace("{1}", str(e.disk))):
            return
        self._bg("Partition wird wieder sichtbar gemacht …", lambda: self.v.sichtbar_machen(e),
                 lambda l: self._log_bg(_t("Fertig: normales Laufwerk {0}").replace("{0}", f"{l}:" if l else "")),
                 danach=self.aktualisieren)

    def vergessen(self):
        e = self._sel()
        if e is None or e.quelle != "container" or e.eingebunden:
            return
        if not messagebox.askyesno("Aus der Liste nehmen", f"„{e.name}“ aus der Liste nehmen?\n\nDie Datei selbst "
                                   f"bleibt unverändert:\n{e.pfad}\n\nMit „Container-Datei öffnen…“ kommt sie "
                                   "jederzeit wieder dazu."):
            return
        self.v.container_vergessen(e)
        self._liste()

    def protokoll_oeffnen(self):
        self._log_flush()
        p = protokoll_pfad()
        if not os.path.exists(p):
            messagebox.showinfo("Protokoll", "Noch kein Protokoll vorhanden.")
            return
        try:
            if WIN:
                os.startfile(p)                             # noqa – nur unter Windows vorhanden
            else:
                import subprocess
                subprocess.Popen(["xdg-open", p])
        except (OSError, AttributeError):
            messagebox.showinfo("Protokoll", p)

    def fehler_zeigen(self):
        e = self._sel()
        if e is None or not e.fehler:
            return
        rat = {"fehlt": "Die Container-Datei ist nicht da. Steckt der USB-Stick bzw. ist das Laufwerk da? Wurde die "
                        "Datei verschoben, mit „Container-Datei öffnen…“ neu hinzufügen und die alte Zeile über "
                        "„Mehr → Aus der Liste nehmen“ entfernen." if e.quelle == "container" else
                        "Die Partition ist nicht erreichbar.",
               "kopf": "Beide Kopf-Kopien sind beschädigt. Hast du eine Kopf-Sicherung (.tlwkopf), spiele sie über "
                       "„Mehr → Kopf-Sicherung einspielen…“ ein – zusammen mit dem Passwort oder dem "
                       "Wiederherstellungsschlüssel.",
               "klartext": "Die Partition ist schon entschlüsselt – nur ihr Typ steht noch auf „Tropfen“, darum "
                           "zeigt Windows sie nicht an. „Mehr → Wieder als normales Laufwerk zeigen…“ macht sie "
                           "wieder sichtbar (die Daten werden dabei nicht verändert)."}.get(e.fehler_art, "")
        messagebox.showwarning(e.name, (_t(rat) + "\n\n" if rat else "") + _t("Genau:") + " " + e.fehler)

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
        # danach immer neu einlesen – auch wenn etwas schiefging, zeigt die Liste dann den echten Stand
        self._bg("Tropfen wird entfernt …", lambda: self.v.entfernen_abschliessen(e),
                 lambda l: self._log_bg(_t("Fertig: normales Laufwerk {0}").replace("{0}", f"{l}:" if l else "")),
                 danach=self.aktualisieren)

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

    def _spaeter_sperren(self, e):
        """Ein nur zum Verwalten entsperrtes (nicht eingebundenes) Laufwerk wieder sperren, sobald nichts mehr läuft –
           die Schlüssel sollen nicht länger als nötig im Speicher bleiben."""
        if self._zu:
            return
        if self.busy:
            self.w.after(300, lambda: self._spaeter_sperren(e))
            return
        if not e.eingebunden and e.lw is not None and e.lw.offen and not (e.thread and e.thread.is_alive()):
            e.lw.sperren()
            e.info = e.lw.info()
            try:
                self._liste()
            except tk.TclError:                             # Fenster wird gerade geschlossen
                pass

    def _zumachen(self):
        """Fenster schließen, ohne dass danach noch ein geplanter Aufruf ins Leere läuft."""
        self._log_bg("Fenster „Laufwerke“ geschlossen")
        try:
            self._log_flush()
        except tk.TclError:
            pass
        self._zu = True
        try:
            self.w.after_cancel(self._tick_id)
        except (tk.TclError, ValueError, AttributeError):
            pass
        self.w.destroy()

    def _abmelden(self):
        self._log_bg("Windows meldet sich ab oder fährt herunter – alle Laufwerke werden getrennt")
        try:
            self.v.alle_trennen(erzwingen=True)
        except Exception:
            pass
        try:
            self._log_flush()
        except tk.TclError:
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


def wh_zeigen(parent, name: str, wh: str, buchstabe: str = ""):
    """Wiederherstellungsschlüssel anzeigen – erst schließbar, wenn er gesichert wurde (wie bei BitLocker).
       buchstabe: Laufwerk, das der Schlüssel öffnet – dorthin darf er nicht gespeichert werden."""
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
        if p and buchstabe and buchstabe_von(p) == buchstabe.upper():
            messagebox.showerror("Wiederherstellungsschlüssel", f"{buchstabe}: ist das verschlüsselte Laufwerk selbst – "
                                 "dort wäre der Schlüssel genau dann weg, wenn du ihn brauchst. Bitte woanders speichern "
                                 "(z. B. USB-Stick) oder ausdrucken.", parent=d)
            return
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

    def __init__(self, app: Fenster, vorwahl: str = None):
        super().__init__(app.w)
        self.app = app
        self.vorwahl = (vorwahl or "")[:1].upper()     # Laufwerksbuchstabe aus dem Explorer-Rechtsklick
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
        self.ziel_box.bind("<<ComboboxSelected>>", self._name_vorschlag)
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
        if self.vorwahl:
            self.after(200, self._vorwahl_pruefen)

    def _vorwahl_pruefen(self):
        """Explorer-Rechtsklick auf ein Laufwerk, das sich nicht ohne Datenverlust umwandeln lässt: sagen warum, und
           bei BitLocker gleich den passenden Weg vorbereiten (Container auf dem Laufwerk = Tropfen ÜBER BitLocker)."""
        lw = self.vorwahl
        if not self.winfo_exists():                       # Dialog schon wieder zu
            return
        if any((k[2] or {}).get("Letter", "").upper() == lw for k in getattr(self, "kand", [])):
            return
        p = next((p for d in (self.app.inv or {"disks": []})["disks"] for p in d["Teile"]
                  if (p.get("Letter") or "").upper() == lw), None)
        if p is None:
            messagebox.showinfo("Laufwerke", _t("{0}: wurde nicht gefunden (vielleicht ein Netz- oder CD-Laufwerk).")
                                .replace("{0}", lw), parent=self)
        elif p.get("System") or lw == (os.environ.get("SystemDrive", "C:")[:1].upper()):
            messagebox.showinfo("Laufwerke", _t("{0}: ist das Windows-Laufwerk – das verschlüsselt BitLocker, nicht "
                                                "Tropfen. Ein Container auf {0}: geht aber (Tropfen über BitLocker).")
                                .replace("{0}", lw), parent=self)
            self._container_auf(lw)
        elif (p.get("BitLocker") or {}).get("an"):
            messagebox.showinfo("Laufwerke", _t("{0}: ist mit BitLocker verschlüsselt. Tropfen legt dort einen "
                                                "Container an – dann ist es doppelt geschützt (Tropfen über BitLocker).")
                                .replace("{0}", lw), parent=self)
            self._container_auf(lw)
        else:
            messagebox.showinfo("Laufwerke", _t("{0}: hat das Dateisystem {1}. Ohne Datenverlust geht es nur mit NTFS – "
                                                "oder einen Container darauf anlegen.").replace("{0}", lw)
                                .replace("{1}", p.get("FS") or _t("ohne Dateisystem")), parent=self)
            self._container_auf(lw)

    def _container_auf(self, lw: str):
        self.art.set("container")
        self._ziele()
        roh(self.c_pfad, f"{lw}:\\" + standard_datei())          # Pfad = Daten: nicht übersetzen
        self._ziele_hinweis()

    def _staerke(self):
        from tropfen.core.keys import estimate_bits, strength_text
        txt, lvl = strength_text(estimate_bits(self.pw1.get()))
        self.staerke.configure(text=txt if self.pw1.get() else "",
                               foreground={"err": "#b00020", "warn": "#8a4b00"}.get(lvl, "#1b5e20"))

    def _datei(self):
        p = filedialog.asksaveasfilename(parent=self, title="Container-Datei", defaultextension=".tlw",
                                         initialfile=standard_datei(), filetypes=[("Tropfen-Laufwerk", "*.tlw")],
                                         confirmoverwrite=False)
        if p and os.path.exists(p):
            messagebox.showerror("Container", "Diese Datei gibt es schon. Tropfen überschreibt keine Dateien – bitte "
                                 "einen neuen Namen wählen.", parent=self)
            return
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
        virtuell = {e.vdisk for e in self.app.v.eintraege if e.eingebunden and e.vdisk is not None}
        for d in inv["disks"]:
            if d["Number"] in virtuell:                 # eingebundene Tropfen-Platte selbst: nicht noch einmal anbieten
                continue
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
            vor = next((k for k in self.kand if self.vorwahl and (k[2] or {}).get("Letter", "").upper() == self.vorwahl), None)
            self.ziel.set(vor[0] if vor else (self.kand[0][0] if self.kand else ""))
            self._name_vorschlag()
            self.cb_gr.configure(text="Gründlich: auch den freien Platz verschlüsseln (alte Reste unlesbar, dauert länger)")
            self.gruendlich.set(True)
            if art == "umwandeln":
                self.cb_gr.state(["disabled"])
            else:
                self.cb_gr.state(["!disabled"])
        self._ziele_hinweis()

    def _name_vorschlag(self, *_):
        """Name wie das Laufwerk (Bezeichnung), solange der Name nicht selbst geändert wurde."""
        k = next((k for k in getattr(self, "kand", []) if k[0] == self.ziel.get()), None)
        lab = ((k[2] or {}).get("Label") or "").strip()[:30] if k else ""
        if self.name.get() in ("Tropfen", getattr(self, "_vorschlag", "")):
            self._vorschlag = lab or "Tropfen"
            self.name.set(self._vorschlag)

    def _ziele_hinweis(self):
        art = self.art.get()
        h = {"umwandeln": "Nur NTFS-Laufwerke ohne BitLocker. Tropfen verkleinert das Dateisystem um 32 MiB (dort liegen "
                          "Kopf und Schlüssel), dann wird im Hintergrund verschlüsselt. Vorher eine Sicherung zu machen "
                          "ist trotzdem klug.",
             "container": "Tropfen ÜBER BitLocker: einfach die Datei auf ein BitLocker-Laufwerk legen (z. B. C:).",
             "partition": "Achtung: alle Daten auf der Partition werden gelöscht.",
             "datentraeger": "Achtung: alle Partitionen und Daten auf dem Datenträger werden gelöscht."}[art]
        if art != "container" and not getattr(self, "kand", None):
            h = {"umwandeln": "Kein passendes Laufwerk gefunden. Ohne Datenverlust geht es mit NTFS-Laufwerken ohne "
                              "BitLocker – nicht mit dem Windows-Laufwerk C:. Für BitLocker-Laufwerke: Container "
                              "darauf anlegen.",
                 "partition": "Keine passende Partition gefunden (das Windows-Laufwerk und System-Partitionen sind "
                              "ausgenommen).",
                 "datentraeger": "Kein passender Datenträger gefunden (der Datenträger mit Windows ist ausgenommen)."}[art]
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
            if os.path.exists(pfad):
                messagebox.showerror("Container", "Diese Datei gibt es schon. Tropfen überschreibt keine Dateien – "
                                     "bitte einen neuen Namen wählen.", parent=self)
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
                was = f"{p['Letter']}:" if p.get("Letter") else _t("Partition {0} auf Datenträger {1}") \
                    .replace("{0}", str(p["Nr"])).replace("{1}", str(d["Number"]))
                if not messagebox.askyesno("Ohne Datenverlust verschlüsseln", was + " " + _t(
                        "wird jetzt verschlüsselt. Bitte vorher Programme und Fenster auf diesem Laufwerk schließen. "
                        "Das Laufwerk ist danach sofort wieder da (über Tropfen), die Verschlüsselung läuft im "
                        "Hintergrund.") + "\n\n" + _t("Weiter?"), parent=self):
                    return
                work = lambda: v.umwandeln(d["Number"], p["Nr"], name, pw, inventar=app.inv, fortschritt=app._schritt_bg)
        self.destroy()

        def fertig(r):
            e, wh = r
            wh_zeigen(app.w, e.name, wh, e.buchstabe)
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
        ttk.Label(f, foreground="#555555", wraplength=600, justify="left", text=(
            "Passwort vergessen? Mit dem Wiederherstellungsschlüssel entsperren, hier „Passwort hinzufügen…“ und danach "
            "das alte Passwort auswählen und „Entfernen“.")).pack(anchor="w", pady=(8, 0))
        self._fuellen()
        mittig(self, app.w)

    def destroy(self):
        self.app._spaeter_sperren(self.e)
        super().destroy()

    def _fuellen(self):
        self.tree.delete(*self.tree.get_children())
        for s in self.e.lw.kopf.get("slots", []):
            self.tree.insert("", "end", iid=s["id"], values=(_t(self.NAMEN.get(s["art"], s["art"])), _t(s.get("name", "")),
                                                            s.get("zeit", "").replace("T", " ")))

    def _bg(self, text, work, done=None):
        self.app._bg(text, work, lambda r: (self._fuellen(), done and done(r)))

    def _kurz_ok(self, pw: str) -> bool:
        return len(pw) >= 8 or messagebox.askyesno("Passwort", "Das Passwort ist sehr kurz. Trotzdem nehmen?", parent=self)

    def pw_neu(self):
        p1 = Eingabe.fragen(self, "Passwort hinzufügen", "Neues zusätzliches Passwort:", geheim=True)
        if not p1:
            return
        if Eingabe.fragen(self, "Passwort hinzufügen", "Noch einmal:", geheim=True) != p1:
            messagebox.showerror("Passwort", "Die beiden Eingaben sind nicht gleich – nichts geändert.", parent=self)
            return
        if not self._kurz_ok(p1):
            return
        self._bg("Passwort wird hinzugefügt …", lambda: self.e.lw.slot_hinzufuegen("passwort", p1, "Passwort", self.app.v.kdf))

    def pw_aendern(self):
        alt = Eingabe.fragen(self, "Passwort ändern", "Bisheriges Passwort:", geheim=True)
        if not alt:
            return
        neu = Eingabe.fragen(self, "Passwort ändern", "Neues Passwort:", geheim=True)
        if not neu:
            return
        if Eingabe.fragen(self, "Passwort ändern", "Neues Passwort noch einmal:", geheim=True) != neu:
            messagebox.showerror("Passwort", "Die beiden Eingaben sind nicht gleich – nichts geändert.", parent=self)
            return
        if not self._kurz_ok(neu):
            return
        self._bg("Passwort wird geändert …", lambda: self.e.lw.passwort_aendern(alt, neu, self.app.v.kdf))

    def wh_neu(self):
        if not messagebox.askyesno("Wiederherstellungsschlüssel", "Neuen Wiederherstellungsschlüssel erzeugen? Der alte "
                                   "gilt danach nicht mehr.", parent=self):
            return
        self._bg("Neuer Wiederherstellungsschlüssel …", self.e.lw.wh_erneuern,
                 lambda wh: wh_zeigen(self, self.e.name, wh, self.e.buchstabe))

    def weg(self):
        s = self.tree.selection()
        if not s:
            return
        if not messagebox.askyesno("Entfernen", "Diesen Schlüssel wirklich entfernen?", parent=self):
            return
        slot = next((x for x in self.e.lw.kopf.get("slots", []) if x["id"] == s[0]), {})
        v, e = self.app.v, self.e
        if slot.get("art") == "auto" and WIN and v.auto_hat(e):
            # „Dieser PC“: auch das in Windows gespeicherte Geheimnis löschen, sonst schlägt das nächste
            # automatische Entsperren fehl
            self.auto.set(False)

            def work():
                v.auto_aus(e)                          # entfernt den gemerkten Platz und das Windows-Geheimnis
                if any(x["id"] == slot["id"] for x in e.lw.kopf.get("slots", [])):
                    e.lw.slot_entfernen(slot["id"])    # falls es ein anderer „Dieser PC“-Platz war
            self._bg("Schlüssel wird entfernt …", work)
            return
        self._bg("Schlüssel wird entfernt …", lambda: self.e.lw.slot_entfernen(s[0]))

    def auto_set(self):
        v, e = self.app.v, self.e
        self._bg("Automatisch entsperren …", (lambda: v.auto_an(e)) if self.auto.get() else (lambda: v.auto_aus(e)))


_HALTEN = []                                     # Griff/Datei der Einzel-Sperre (muss offen bleiben)


def einzig() -> bool:
    """Nur EIN Laufwerke-Fenster gleichzeitig – zwei würden dieselben Laufwerke doppelt einbinden. False: läuft schon."""
    if WIN:
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = ctypes.c_void_p
        h = k32.CreateMutexW(None, False, "Local\\TropfenLaufwerke")
        if not h:
            return True
        if ctypes.get_last_error() == 183:          # ERROR_ALREADY_EXISTS
            k32.CloseHandle(ctypes.c_void_p(h))
            return False
        _HALTEN.append(h)
        return True
    try:
        import fcntl
        from tropfen.data.config import config_dir
        os.makedirs(config_dir(), exist_ok=True)
        f = open(os.path.join(config_dir(), "laufwerke.lock"), "w")
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    except (OSError, ImportError):
        return True
    _HALTEN.append(f)
    return True


def laeuft_schon() -> bool:
    """Läuft das Laufwerke-Fenster schon (auch aus einem Prozess OHNE Adminrechte prüfbar)?"""
    if WIN:
        try:
            import ctypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.OpenMutexW.restype = ctypes.c_void_p
            h = k32.OpenMutexW(0x00100000, False, "Local\\TropfenLaufwerke")    # SYNCHRONIZE
            if h:
                k32.CloseHandle(ctypes.c_void_p(h))
                return True
            return ctypes.get_last_error() == 5                                  # gibt es, gehört dem Admin-Prozess
        except (OSError, AttributeError):
            return False
    try:
        import fcntl
        from tropfen.data.config import config_dir
        with open(os.path.join(config_dir(), "laufwerke.lock"), "a") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(f, fcntl.LOCK_UN)
            return False
    except (OSError, ImportError):
        return False


def standard_datei() -> str:
    """Vorgeschlagener Name für eine neue Container-Datei, in der Sprache der Oberfläche („Tropfen-drive.tlw“)."""
    return _t("Tropfen-Laufwerk").replace(" ", "-") + ".tlw"


AUFTRAG_ARTEN = ("verschluesseln", "sperren", "verwalten", "oeffnen")
AUFTRAG_MAX_S = 180                      # ältere Aufträge (z. B. Windows-Nachfrage abgelehnt) verfallen


def _auftrag_pfad() -> str:
    from tropfen.data.config import config_dir
    return os.path.join(config_dir(), "laufwerke-auftrag.json")


def auftrag_geben(art: str, ziel: str = "") -> int:
    """(3.9.7) Explorer-Rechtsklick auf ein Laufwerk bzw. Doppelklick auf .tlw – läuft OHNE Adminrechte: Auftrag
       ablegen; ist das Laufwerke-Fenster schon offen, holt es ihn sich (keine neue Windows-Nachfrage), sonst wird
       es mit Adminrechten gestartet (Windows fragt, wie bei BitLocker). Rückgabe: 0 = ok."""
    import json, re
    if art not in AUFTRAG_ARTEN:
        print("Unbekannter Laufwerks-Auftrag: " + art, file=sys.stderr)
        return 2
    if art == "oeffnen":
        ziel = os.path.abspath(ziel) if ziel else ""
        if not ziel or not os.path.isfile(ziel):
            return 2
    else:
        m = re.match(r"^\s*([A-Za-z]):", ziel or "")
        ziel = m.group(1).upper() + ":" if m else ""
    p = _auftrag_pfad()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"art": art, "ziel": ziel, "zeit": time.time()}, f)
    if laeuft_schon():
        _fenster_nach_vorn()
        return 0
    if WIN:
        from tropfen.laufwerk import windows as W
        if not W.ist_admin():
            if W.als_admin_starten(["laufwerke"]):
                return 0
            try: os.remove(p)
            except OSError: pass
            from tropfen.gui.app import setup_language
            setup_language()
            r = tk.Tk(); r.withdraw()
            messagebox.showerror("Laufwerke", "Ohne Administratorrechte geht es nicht (Windows hat abgelehnt).")
            r.destroy()
            return 1
    run()
    return 0


def auftrag_holen():
    """Abgelegten Auftrag abholen (und entfernen). None: keiner da, zu alt oder unlesbar."""
    import json
    p = _auftrag_pfad()
    try:
        with open(p, encoding="utf-8") as f:
            a = json.load(f)
    except (OSError, ValueError):
        return None
    try:
        os.remove(p)
    except OSError:
        try: os.replace(p, p + ".erledigt")
        except OSError: return None              # weder löschen noch umbenennen: lieber nicht doppelt ausführen
    if not isinstance(a, dict) or a.get("art") not in AUFTRAG_ARTEN or not isinstance(a.get("ziel", ""), str):
        return None
    if not isinstance(a.get("zeit"), (int, float)) or abs(time.time() - a["zeit"]) > AUFTRAG_MAX_S:
        return None
    return a


def auftrag_zurueck(a: dict):
    """Auftrag wieder ablegen (das Fenster war gerade beschäftigt)."""
    import json
    try:
        with open(_auftrag_pfad(), "w", encoding="utf-8") as f:
            json.dump(a, f)
    except OSError:
        pass


def einzig_freigeben():
    """Die Einzel-Sperre wieder abgeben (z. B. nach der Prüfung im Selbsttest)."""
    while _HALTEN:
        x = _HALTEN.pop()
        try:
            if isinstance(x, int):
                import ctypes
                ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(x))
            else:
                x.close()
        except (OSError, AttributeError):
            pass


def _fenster_merken(root):
    """Fenster-Griff merken, damit ein zweiter Start das offene Fenster nach vorn holen kann (nur Windows)."""
    if not WIN:
        return
    try:
        from tropfen.data.config import config_dir
        with open(os.path.join(config_dir(), "laufwerke-fenster.txt"), "w", encoding="ascii") as f:
            f.write(str(int(root.wm_frame(), 16)))
    except (OSError, ValueError, tk.TclError):
        pass


def _fenster_nach_vorn() -> bool:
    """Das schon offene Laufwerke-Fenster wiederherstellen und nach vorn holen. False: ging nicht."""
    if not WIN:
        return False
    try:
        import ctypes
        from tropfen.data.config import config_dir
        with open(os.path.join(config_dir(), "laufwerke-fenster.txt"), encoding="ascii") as f:
            hwnd = int(f.read().strip())
        u32 = ctypes.windll.user32
        if not u32.IsWindow(ctypes.c_void_p(hwnd)):
            return False
        u32.ShowWindow(ctypes.c_void_p(hwnd), 9)          # SW_RESTORE
        return bool(u32.SetForegroundWindow(ctypes.c_void_p(hwnd)))
    except (OSError, ValueError, AttributeError):
        return False


def run(auto: bool = False):
    from tropfen.gui.app import setup_language
    setup_language()
    if not einzig():
        if not auto and not _fenster_nach_vorn():   # beim Anmelden still bleiben, sonst nach vorn holen/Bescheid
            r = tk.Tk()
            r.withdraw()
            messagebox.showinfo("Laufwerke", "Das Fenster „Laufwerke verschlüsseln“ ist schon offen – unten in der "
                                "Taskleiste (vielleicht verkleinert).")
            r.destroy()
        return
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
    root.update_idletasks()
    _fenster_merken(root)
    if auto:                                     # beim Anmelden: still im Hintergrund (Taskleiste)
        root.iconify()
    root.mainloop()
