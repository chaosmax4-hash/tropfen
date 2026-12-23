"""(3.9.7) Fenster „Laufwerke verschlüsseln“ – wie BitLocker, auch über oder unter BitLocker.

Läuft als eigener Prozess (python -m tropfen laufwerke): Windows mit Administratorrechten, Linux als normaler Benutzer –
dort fragt das System beim Einbinden einmal nach dem Passwort (tropfen/laufwerk/linux.py). Das Fenster muss offen bleiben
(oder minimiert), solange Tropfen-Laufwerke eingebunden sind – beim Schließen werden sie sicher getrennt."""
import os, shutil, sys, threading, time, traceback

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from tropfen.laufwerk.dienst import Verwaltung, WIN
from tropfen.laufwerk.kopf import CIPHER3
from tropfen.version import VERSION
from tropfen.i18n import roh, t as _t, zahl

ZUSTAND = {"fertig": "verschlüsselt", "verschluesseln": "wird verschlüsselt", "entschluesseln": "wird entschlüsselt",
           "klar": "entschlüsselt – Abschluss offen"}
# gesperrt mitten in einer Umwandlung: sie ruht und geht beim nächsten Einbinden an derselben Stelle weiter
RUHT = {"verschluesseln": "gesperrt – Verschlüsseln ruht", "entschluesseln": "gesperrt – Entschlüsseln ruht",
        "klar": "gesperrt – Abschluss offen"}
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
    """Restzeit lesbar: „12 min“, „3 h 25 min“ oder „2 Tage 5 h“."""
    m = max(1, int(round(sek / 60)))
    if m < 60:
        return f"{m} min"
    if m < 48 * 60:
        return f"{m // 60} h {m % 60:02d} min"
    return _t("{0} Tage {1} h").replace("{0}", str(m // 1440)).replace("{1}", str(m % 1440 // 60))


def ungefaehr(sek: float) -> str:
    """Geschätzte Dauer, grob gerundet – eine Schätzung soll nicht genauer aussehen, als sie ist."""
    m = sek / 60
    if m < 10:
        return _t("ein paar Minuten")
    if m < 90:
        return f"{round(m / 5) * 5} min"
    if m < 36 * 60:
        return f"{round(m / 60)} h"
    t = m / 1440
    return _t("{0} Tage").replace("{0}", zahl(t) if t < 5 and round(t, 1) % 1 else str(round(t)))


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
        self._geholt = None              # (Nummer, Stand) des Updates, das dieses Fenster schon geladen hat
        root.after(60000, self._updates)

    # ------------------------------------------------------------------ Aufbau
    def _bauen(self):
        f = ttk.Frame(self.w, padding=10)
        f.pack(fill="both", expand=True)
        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Label(top, text="Laufwerke verschlüsseln", font=("Segoe UI", 14, "bold")).pack(side="left")
        self.status = ttk.Label(top, text="", foreground="#555555")
        self.status.pack(side="right")
        ttk.Label(f, wraplength=1000, justify="left", foreground="#444444", text=(
            "Wie BitLocker: ganze Laufwerke mit S1 → S2 → S3 verschlüsseln (jeder Sektor geht durch alle drei) – vorhandene "
            "Daten bleiben erhalten, die Verschlüsselung läuft im Hintergrund, das Laufwerk bleibt benutzbar. Geht auch "
            "zusammen mit BitLocker: Tropfen ÜBER BitLocker = Container auf einem BitLocker-Laufwerk; Tropfen UNTER "
            "BitLocker = BitLocker auf dem Tropfen-Laufwerk einschalten. Das Windows-Laufwerk C: selbst geht nicht (dafür "
            "BitLocker).") if WIN else (
            "Wie BitLocker, für Linux: Container-Dateien und einzelne Ordner mit S1 → S2 → S3 verschlüsseln (jeder Sektor geht "
            "durch alle drei). Entsperrt sind sie ein ganz normales Laufwerk – ein Ordner bleibt an seinem Platz. "
            "USB-Sticks und Laufwerke, die unter Windows verschlüsselt wurden, stehen von selbst in der Liste. Beim Einbinden "
            "fragt Linux einmal nach deinem Passwort. Dieses Fenster muss offen bleiben, solange etwas entsperrt ist "
            "(verkleinern geht).")
                  ).pack(fill="x", pady=(4, 8))
        cols = ("name", "ort", "groesse", "zustand", "laufwerk", "bitlocker")
        self.tree = ttk.Treeview(f, columns=cols, show="headings", height=9, selectmode="browse")
        for c, txt, wd in (("name", "Name", 150), ("ort", "Ort", 280), ("groesse", "Größe", 80), ("zustand", "Zustand", 230),
                           ("laufwerk", "Laufwerk" if WIN else "Eingebunden in", 70 if WIN else 280), ("bitlocker", "Schichten", 220)):
            self.tree.heading(c, text=_t(txt))
            self.tree.column(c, width=wd, anchor="w")
        if not WIN:
            self.tree.configure(displaycolumns=cols[:-1])        # BitLocker gibt es nur unter Windows
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._knoepfe())
        self.tree.bind("<Double-1>", lambda e: self.einbinden_oder_oeffnen())
        b1 = ttk.Frame(f)
        b1.pack(fill="x", pady=(8, 2))
        self.btn = {}
        for key, txt, cmd in (("neu", "＋ Neues Tropfen-Laufwerk…", self.neu),
                              ("hinzu", "Container-Datei öffnen…", self.container_oeffnen),
                              ("ein", "Entsperren und einbinden…", self.einbinden),
                              ("aus", "Trennen (sperren)", self.trennen),
                              ("explorer", "Im Explorer öffnen" if WIN else "Im Dateimanager öffnen", self.explorer),
                              ("neu_laden", "⟳ Aktualisieren", lambda: self.aktualisieren())):
            b = ttk.Button(b1, text=txt, command=cmd)
            b.pack(side="left", padx=(0, 6))
            self.btn[key] = b
        b2 = ttk.Frame(f)
        b2.pack(fill="x", pady=2)
        for key, txt, cmd in (("schluessel", "Schlüssel verwalten…", self.schluessel),
                              ("bitlocker", "BitLocker darauf einschalten…", self.bitlocker_darauf),
                              ("pause", "Umwandlung pausieren", self.pause),
                              ("entfernen", "Tropfen entfernen (entschlüsseln)…", self.entfernen)):
            b = ttk.Button(b2, text=txt, command=cmd)
            if WIN or key not in ("bitlocker", "entfernen"):       # die zwei gibt es nur unter Windows
                b.pack(side="left", padx=(0, 6))
            self.btn[key] = b
        # Seltenere Aktionen: Knopf „Mehr“ und Rechtsklick auf ein Laufwerk
        self.mehr = tk.Menu(self.w, tearoff=0)
        self.MEHR = [("ordner_fertig", "Ordner fertig sperren", self.ordner_fertig),
                     ("ordner_zurueck", "Ordnerschutz entfernen (wieder normaler Ordner)…", self.ordner_zurueck), None,
                     ("umbenennen", "Umbenennen…", self.umbenennen), ("sichern", "Kopf sichern…", self.kopf_sichern),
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
        if WIN:
            self.cb_auto.pack(side="left")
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
                liste = getattr(res["err"], "liste", None)         # (3.9.7) Ordner: betroffene Dateien zeigen
                text = _t(str(res["err"])) + ("\n\n" + "\n".join("• " + str(x) for x in liste[:20]) +
                                              ("\n…" if len(liste) > 20 else "") if liste else "")
                if type(res["err"]).__name__ == "OrdnerRest":     # nichts verloren – nur noch nicht fertig
                    messagebox.showwarning("Laufwerke", text)
                else:
                    messagebox.showerror("Laufwerke", text or res.get("tb", ""))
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

    @staticmethod
    def _pfad(e) -> str:
        """Linux: wo das Laufwerk gerade eingehängt ist (sonst leer)."""
        return e.platte.pfad if e.platte is not None else ""

    def _moeglich(self, e) -> dict:
        """Was mit dem gewählten Laufwerk gerade geht (für Knöpfe, „Mehr“ und das Rechtsklick-Menü)."""
        lesbar = e is not None and e.lw is not None
        rechte = e is not None and e.fehler_art == "rechte"      # Linux: Partition, das System fragt beim Entsperren
        return {"ein": (lesbar or rechte) and not e.eingebunden, "aus": e is not None and e.eingebunden,
                "explorer": e is not None and (bool(e.buchstabe) or bool(e.vordner) or bool(self._pfad(e))),
                "ordner_fertig": lesbar and bool(e.ordner) and e.lw.kopf.get("ordner_zustand", "fertig") != "fertig",
                "ordner_zurueck": lesbar and bool(e.ordner) and e.lw.kopf.get("ordner_zustand", "fertig") == "fertig",
                "schluessel": lesbar, "bitlocker": lesbar and bool(e.buchstabe) and WIN and not self._bl_darauf(e),
                "pause": lesbar and e.eingebunden and e.lw.wandelt,
                "entfernen": lesbar and e.quelle == "partition",
                "umbenennen": lesbar, "sichern": lesbar,
                "einspielen": e is not None and not e.eingebunden and not lesbar and e.fehler_art == "kopf",
                "sichtbar": e is not None and WIN and e.quelle == "partition" and e.fehler_art == "klartext",
                "vergessen": e is not None and e.quelle == "container" and not e.eingebunden and not e.ordner,
                "fehler": e is not None and bool(e.fehler) and not rechte, "protokoll": True}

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
            self.btn["pause"].configure(text="Umwandlung fortsetzen" if e.pause.is_set() or (geht["pause"] and e.fehler) else "Umwandlung pausieren")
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
        for k, txt, cmd in (("ein", "Entsperren und einbinden…", self.einbinden), ("aus", "Trennen (sperren)", self.trennen),
                            ("explorer", "Im Explorer öffnen" if WIN else "Im Dateimanager öffnen", self.explorer),
                            ("schluessel", "Schlüssel verwalten…", self.schluessel)):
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
            txt, benannt = _t(ZUSTAND.get(z, z)), False       # benannt: der Fehler steht schon im Zustand
            if e.lw is None and e.fehler and not e.eingebunden:
                benannt = True
                txt = _t({"rechte": "gesperrt", "fehlt": "Achtung: Datei nicht gefunden" if e.quelle == "container" else "Achtung: nicht gefunden",
                          "kopf": "Achtung: Kopf beschädigt", "klartext": "Achtung: schon entschlüsselt (versteckt)"}
                         .get(e.fehler_art, "Achtung: nicht lesbar"))
            elif e.lw is not None and e.lw.offen and e.lw.wandelt:
                txt += f" – {self._erledigt(e) * 100:.1f} %"
            elif z == "fertig":
                txt = _t("gesperrt") if not e.eingebunden else _t("offen")
            elif not e.eingebunden and z in RUHT:
                txt = _t(RUHT[z])
            if e.fehler and not benannt:
                txt += _t(" – Fehler, siehe unten")
            elif e.lw is not None and z == "fertig" and e.lw.kopf.get("chiffre") != CIPHER3:
                txt += _t(" (älteres Verfahren)")
            ort = e.ordner if e.ordner else e.pfad if e.quelle == "container" or e.pfad else \
                _t("Datenträger {0}, Partition {1}").replace("{0}", str(e.disk)).replace("{1}", str(e.part))
            if e.ordner and e.lw is not None and e.lw.kopf.get("ordner_zustand", "fertig") != "fertig":
                txt = _t("Achtung: Ordner noch nicht fertig gesperrt")
            gr = info.get("groesse") or (e.groesse if e.quelle == "partition" else 0)
            self.tree.insert("", "end", iid=str(i), values=(e.name, ort, groesse(gr) if gr else "–", txt,
                                                            (e.buchstabe + ":") if e.buchstabe else self._pfad(e) or
                                                            (_t("Ordner") if e.vordner else "–"),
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

    def _platz_warnen(self):
        """Alle 30 Sekunden: Wird der Datenträger voll, auf dem ein eingebundener Container noch wachsen will? Einmal je Laufwerk."""
        if time.monotonic() < getattr(self, "_platz_zeit", 0):
            return
        self._platz_zeit = time.monotonic() + 30
        knapp = {id(e): (e, frei, offen) for e, frei, offen in self.v.platz_knapp()}
        neu = [knapp[k] for k in knapp if k not in getattr(self, "_platz_gemeldet", set())]
        self._platz_gemeldet = set(knapp)
        for e, frei, offen in neu:
            messagebox.showwarning("Laufwerke", _t(
                "Der Datenträger, auf dem „{0}“ liegt, ist fast voll: frei sind nur noch {1}, der Container kann aber noch um {2} "
                "wachsen. Bitte dort Platz schaffen – sonst gehen neue Dateien auf dem Tropfen-Laufwerk kaputt.")
                .replace("{0}", e.name).replace("{1}", groesse(frei)).replace("{2}", groesse(offen)), parent=self.w)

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
                # in der Liste (sonst käme z. B. bei jedem Start eine Meldung für einen abgezogenen USB-Stick)
                if e.fehler and e.lw is not None and not getattr(e, "_gemeldet", False):
                    e._gemeldet = True
                    self._knoepfe()
                    messagebox.showwarning("Laufwerke", f"{e.name}: {_t(e.fehler)}")
                if e.warnung:
                    w, e.warnung = e.warnung, ""
                    messagebox.showwarning("Laufwerke", f"{e.name}: {_t(w)}")
            self._platz_warnen()
            if self._zu:                              # während einer Meldung geschlossen
                return
            e = self._sel()
            wand = [x for x in self.v.eintraege if x.lw is not None and x.lw.offen and x.lw.wandelt and x.eingebunden]
            if wand and not self.busy:
                x = e if e in wand else wand[0]
                f = self._erledigt(x)
                enc = x.lw.kopf["zustand"] == "verschluesseln"
                rest = ""
                if x.tempo > 0:
                    rest = _t(", noch ca. {0} ({1}/s)").replace("{0}", dauer(x.rest)).replace("{1}", groesse(x.tempo))
                head = _t("Verschlüsseln „{0}“: {1} %" if enc else "Entschlüsseln „{0}“: {1} %")
                self.p_txt.configure(text=head.replace("{0}", x.name).replace("{1}", f"{f * 100:.1f}") + rest +
                                     (_t(" – pausiert") if x.pause.is_set() else _t(" – angehalten") if x.fehler else ""))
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
            if erstes:
                try:
                    self.v.ordner_aufraeumen()           # (3.9.7) gesperrte Tropfen-Ordner nach einem Absturz
                except Exception as ex:
                    self._log_bg(f"Ordner aufräumen: {ex}")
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
            if WIN:
                st = _t("Admin {0}").replace("{0}", "✓" if self._admin() else _t("✗ (keine Administratorrechte)"))
            else:
                st = _t("Einbinden: per Klick (Linux fragt nach deinem Passwort)") if self.v.linux else \
                    _t("Einbinden: mit Befehlen (hier fehlt pkexec)")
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
        if e.lw is None and e.fehler and not e.eingebunden and e.fehler_art != "rechte":
            self.fehler_zeigen()
        elif e.buchstabe or self._pfad(e):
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
                g = self._geheimnis_fragen(e, f"„{e.name}“ entsperren", "", fehler=hinweis)
                if not g:
                    if e.platte is not None:                # Linux: Hilfsprogramm vom ersten Versuch beenden
                        self._bg("Trennen …", lambda: self.v.trennen(e), danach=self._liste)
                    return

        def work():
            if not (e.lw and e.lw.offen) and not self.v.entsperren(e, g):
                return None                                 # falsch: im Hauptthread gleich nochmal fragen
            return self.v.einbinden(e)

        def done(l):
            if l is None:
                self.einbinden(e, "Automatisch entsperren hat nicht geklappt – bitte von Hand entsperren." if auto
                               else "Das war nicht richtig – bitte nochmal.")
                return
            if not self._pfad(e):                           # Linux mit pkexec: steht schon im Protokoll
                self._log_bg(f"{e.name}: eingebunden als {l}:" if l else f"{e.name}: Ziel läuft")
                if not l and not WIN:
                    self._linux_befehle(e)

        self._bg(self._passwort_folgt("Entsperren und einbinden …"), work, done)

    def _passwort_folgt(self, text: str) -> str:
        """Linux: vorher sagen, dass gleich das System nach dem Passwort fragt."""
        if self.v.linux and hasattr(os, "geteuid") and os.geteuid() != 0:
            return _t(text) + " " + _t("Linux fragt gleich nach deinem Passwort.")
        return text

    def trennen(self):
        e = self._sel()
        if e is None:
            return

        def work():
            try:
                self.v.trennen(e)
            except Exception as ex:
                if "benutzt" in str(ex):
                    return _t(str(ex)) + self._wer_text(e.buchstabe)   # Rückfrage im Hauptthread (Tk ist nicht threadfest)
                raise RuntimeError(festgehalten(ex)) from ex

        def zwingen():
            try:
                self.v.trennen(e, erzwingen=True)
            except Exception as ex:
                raise RuntimeError(festgehalten(ex)) from ex

        def done(frage):
            if frage and messagebox.askyesno("Laufwerk wird benutzt", frage + "\n\n" + _t(
                    "Trotzdem trennen? Ungespeicherte Änderungen in offenen Programmen auf diesem Laufwerk gehen dann verloren.")):
                self.w.after(50, lambda: self._bg("Trennen …", zwingen))

        self._bg("Trennen …", work, done)

    def _wer_text(self, buchstabe: str) -> str:
        """Windows: „Das hält Y: gerade offen: …“ als Absatz für eine Frage, leer, wenn nichts gefunden wird."""
        if not WIN or not buchstabe:
            return ""
        from tropfen.laufwerk import windows as W
        try:
            z = wer_zeilen(W.wer_benutzt(buchstabe[:1] + ":"), 6)
        except Exception as ex:                       # nur eine Hilfe: nie das Trennen verhindern
            self._log_bg(f"Wer benutzt {buchstabe[:1]}? – {ex}")
            return ""
        return "\n\n" + _t("Das hält {0} gerade offen:").replace("{0}", buchstabe[:1] + ":") + "\n" + "\n".join("• " + x for x in z) if z else ""

    def autostart(self):
        an = bool(self.v_auto.get())
        from tropfen.laufwerk import windows as W

        def done(_r):
            self._log_bg(_t("Autostart beim Anmelden: an") if an else _t("Autostart beim Anmelden: aus"))
        self._bg("Aufgabenplanung …", lambda: W.autostart_setzen(an), done)

    def explorer(self):
        e = self._sel()
        if e and e.vordner and WIN:
            try:
                os.startfile(e.vordner)
            except OSError:
                pass
        elif e and e.buchstabe and WIN:
            from tropfen.laufwerk import windows as W
            W.explorer(e.buchstabe)
        elif e and self._pfad(e):
            import subprocess
            from tropfen.laufwerk.linux import umgebung
            try:
                subprocess.Popen(["xdg-open", self._pfad(e)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True, env=umgebung())
            except OSError:                                 # kein xdg-open: wenigstens sagen, wo es ist
                messagebox.showinfo("Laufwerke", self._pfad(e))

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
        if art.startswith("ordner"):                    # (3.9.7) Rechtsklick auf einen Ordner
            try:
                e = self.v.ordner_finden(ziel)          # auch umbenannt, verschoben oder noch nicht in der Liste
            except Exception as ex:
                messagebox.showerror("Laufwerke", str(ex), parent=self.w); return
            self._liste()
            if art == "ordner":
                if e is not None:
                    self._waehlen(e)
                    messagebox.showinfo("Laufwerke", _t("{0} ist schon ein Tropfen-Ordner.").replace("{0}", ziel), parent=self.w)
                    return
                NeuDialog(self, ordner=ziel)
            elif e is None:
                messagebox.showinfo("Laufwerke", _t("{0} ist kein Tropfen-Ordner.").replace("{0}", ziel), parent=self.w)
            else:
                self._waehlen(e)
                if art == "ordner-auf" and not e.eingebunden:
                    self.einbinden(e)
                elif art == "ordner-zu" and e.eingebunden:
                    self.trennen()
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
            g = self._geheimnis_fragen(e, "Schlüssel verwalten", "Zum Verwalten erst entsperren.")
            if not g:
                return

            def work():
                if not self.v.entsperren(e, g):
                    raise PermissionError(self._falsch_text(e))
            self._bg("Entsperren …", work, lambda _r: SchluesselDialog(self, e))
            return
        SchluesselDialog(self, e)

    @staticmethod
    def _fmt(e) -> int:
        """Art des Laufwerks: 2 = S1 → S2 → S3 mit Schlüsselbund (Format 2 und 3), 1 = alte Laufwerke (eine Schicht, Passwort)."""
        try:
            return min(2, e.lw.format) if e.lw is not None else 2
        except Exception:
            return 2

    def _falsch_text(self, e) -> str:
        return _t("Schlüsselbund oder Wiederherstellungsschlüssel stimmt nicht." if self._fmt(e) == 2
                  else "Passwort oder Wiederherstellungsschlüssel stimmt nicht.")

    def _geheimnis_fragen(self, e, titel: str, text: str = "", fehler: str = "", fmt: int = 0):
        """(3.9.7) Fragt je nach Format nach Schlüsselbund/512-Zeichen-Schlüssel oder (alte Laufwerke) Passwort."""
        fmt = fmt or self._fmt(e)
        if fmt == 2:
            text = (text + "\n" if text else "") + _t(
                "Den Schlüsselbund wählen, mit dem das Laufwerk angelegt wurde (Master S1, S2, S3 und Zusatzschlüssel "
                "– alle vier gehören dazu). Oder unten den Wiederherstellungsschlüssel (512 Zeichen) laden.")
        else:
            text = (text + "\n" if text else "") + _t("Altes Laufwerk (eine Schicht): Passwort oder Wiederherstellungsschlüssel.")
        return EntsperrDialog.fragen(self.w, titel, text, fmt, fehler)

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
        from tropfen.laufwerk import kopf as K
        d = K.kopf_parsen(blob)
        if not d:
            messagebox.showerror("Kopf-Sicherung einspielen", _t("Das ist keine gültige Kopf-Sicherung."))
            return
        g = self._geheimnis_fragen(e, "Kopf-Sicherung einspielen", _t("Wie zur Zeit der Sicherung."),
                                   fmt=min(2, int(d.get("v", 1))))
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
        g = self._geheimnis_fragen(e, "Umbenennen", "Zum Umbenennen erst entsperren.")
        if not g:
            return

        def work():
            if not self.v.entsperren(e, g):
                raise PermissionError(self._falsch_text(e))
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
        elif e.thread is None or not e.thread.is_alive():      # angehalten, weil die Festplatte nicht antwortete: neuer Versuch
            e._gemeldet = False
            self.v.wandler_start(e)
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
        if e.lw is not None and e.lw.kopf.get("zustand") == "verschluesseln":
            frage = _t("„{0}“ wird gerade noch verschlüsselt ({1} %). Doch nicht? Dann macht Tropfen den fertigen Teil wieder rückgängig.\n\n"
                       "Das läuft im Hintergrund, das Laufwerk bleibt benutzbar. Danach ist es ein normales Windows-Laufwerk ohne "
                       "Tropfen-Schutz.").replace("{0}", e.name).replace("{1}", f"{self._erledigt(e) * 100:.0f}")
        else:
            frage = (f"„{e.name}“ wieder entschlüsseln?\n\nDas läuft im Hintergrund, das Laufwerk bleibt benutzbar. Danach ist es ein "
                     "normales Windows-Laufwerk ohne Tropfen-Schutz.")
        if not messagebox.askyesno("Tropfen entfernen", frage):
            return
        self._bg("Entschlüsseln wird gestartet …", lambda: self.v.entfernen_starten(e))

    def _abschliessen(self, e):
        unklar = e.lw.unklar() if e.lw is not None else 0
        if unklar and not messagebox.askyesno("Tropfen entfernen", _t(
                "Bei {0} KiB weiß niemand mehr, was dort steht: Die Festplatte hatte bei einem Stromausfall etwas verloren. Solange "
                "Tropfen da ist, kommt dort ein Lesefehler. Danach zeigt Windows einfach, was gerade dort steht – das kann falsch sein.\n\n"
                "Bitte zuerst nachsehen, welche Dateien es trifft (Rechtsklick auf das Laufwerk → Eigenschaften → Tools → „Prüfen“), und "
                "sie aus einer Sicherung zurückholen.\n\nTrotzdem jetzt fertig machen?").replace("{0}", str(unklar >> 10)), icon="warning", default="no"):
            return
        # danach immer neu einlesen – auch wenn etwas schiefging, zeigt die Liste dann den echten Stand
        self._bg("Tropfen wird entfernt …", lambda: self.v.entfernen_abschliessen(e),
                 lambda l: self._log_bg(_t("Fertig: normales Laufwerk {0}").replace("{0}", f"{l}:" if l else "")),
                 danach=self.aktualisieren)

    # ------------------------------------------------------------------ Updates
    def _updates(self):
        """(3.9.7) Wer nur seine Laufwerke benutzt, öffnet das Hauptfenster vielleicht nie. Darum sieht auch dieses Fenster nach
           Updates: eine Minute nach dem Start, dann alle 6 Stunden – außer das Hauptfenster war in der Zeit schon dran."""
        if self._zu:
            return
        self.w.after(6 * 3600 * 1000 + 60000, self._updates)
        threading.Thread(target=self._updates_bg, daemon=True).start()

    def _updates_bg(self):
        try:
            from tropfen.data import update
            from tropfen.data.config import load_config, save_config
            c = load_config()
            if c.get("updates", "auto") != "auto" or not update.can_auto() or update.wird_eingespielt():
                return
            d = update.bereit()
            if time.time() - c.get("update_geprueft", 0) >= update.INTERVAL:
                st = update.zustand(c)
                info = update.holen(st, update.kind(), (d["version"], d["stand"]) if d else self._geholt, d and d["sha256"])[0]
                if info:
                    self._geholt = (info["version"], info.get("stand", 0))
                c = load_config()                            # das Hauptfenster kann inzwischen etwas gespeichert haben
                update.zustand_merken(c, st)
                save_config(c)
                d = update.bereit()
            if d:
                self._log_bg(f"Tropfen {d['version']} ist geladen und geprüft – wird eingespielt, sobald auch das Fenster „Laufwerke“ zu ist.")
        except Exception:                                    # kein Netz oder GitHub nicht erreichbar: beim nächsten Mal
            pass

    # ------------------------------------------------------------------ Schließen
    def _schliessen(self):
        offen = [e for e in self.v.eintraege if e.eingebunden]
        if not offen:
            for e in self.v.eintraege:                      # nichts eingebunden: nur noch laufende Umwandlungen anhalten
                self.v.wandler_stop(e)
                if e.platte is not None:                    # Linux: Hilfsprogramm wartet noch (nach einem Fehler)
                    self.v.trennen(e, erzwingen=True)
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

        def work(erzwingen: bool = WIN):
            self.v.alle_trennen(erzwingen=erzwingen)
            return [e.name for e in self.v.eintraege if e.eingebunden]

        def done(rest):
            if rest and not WIN and messagebox.askyesno("Laufwerk wird benutzt", _t("Nicht getrennt: {0}").replace(
                    "{0}", ", ".join(rest)) + "\n\n" + _t("Trotzdem trennen? Ungespeicherte Änderungen in offenen Programmen "
                                                         "auf diesem Laufwerk gehen dann verloren.")):
                self.w.after(50, lambda: self._bg("Alle Laufwerke werden sicher getrennt …", lambda: work(True), done))
                return
            if rest and not WIN:
                return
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

    def _nach_anlegen(self, e, wh: str, opts: dict):
        """Nach dem Anlegen: Wiederherstellungsschlüssel zeigen (falls einer), Optionen ausführen, Liste neu."""
        v = self.v
        if wh:
            wh_zeigen(self.w, e.name, wh, e.buchstabe)
        else:
            messagebox.showinfo("Schlüsselbund", _t(
                "„{0}“ ist eingerichtet – ohne Wiederherstellungsschlüssel. Es geht nur mit diesem Schlüsselbund auf: "
                "ihn gut aufheben (z. B. im Hauptfenster gespeichert und als Datei auf einem USB-Stick).")
                .replace("{0}", e.name))
        if opts.get("auto") and WIN:
            try:
                v.auto_an(e)
            except Exception as ex:
                messagebox.showwarning("Automatisch entsperren", str(ex))
        if opts.get("bl") and e.buchstabe:
            from tropfen.laufwerk import windows as W
            try:
                W.bitlocker_assistent(e.buchstabe)
            except Exception as ex:
                messagebox.showwarning("BitLocker", str(ex))
        if not WIN and e.ziel is not None:                  # nur ohne pkexec
            self._linux_befehle(e)
        self.aktualisieren()

    def _ordner_anlegen(self, ordner: str, name: str, bund: dict, groesse: int, mit_wh: bool, opts: dict,
                        ueberschreiben: bool = False):
        """(3.9.7) Ordner wie BitLocker verschlüsseln (Hintergrund). Danach: Wiederherstellungsschlüssel zeigen,
           Linux: Befehle; auf Wunsch den freien Platz überschreiben (cipher /w, eigener Hintergrund-Thread)."""
        v = self.v

        def work():
            return v.ordner_verschluesseln(ordner, name, bund, groesse, mit_wh, fortschritt=self._schritt_bg)

        def done(r):
            e, wh = r
            self._nach_anlegen(e, wh, opts)
            if ueberschreiben and WIN:
                from tropfen.laufwerk import windows as W
                threading.Thread(target=W.freien_platz_ueberschreiben, args=(ordner, self._log_bg),
                                 name="tropfen-cipher", daemon=True).start()

        self._bg(self._passwort_folgt("Ordner wird verschlüsselt …"), work, done, danach=self._liste)

    def ordner_fertig(self):
        e = self._sel()
        if e is None or not e.ordner:
            return
        if not (e.lw and e.lw.offen):
            g = self._geheimnis_fragen(e, "Ordner fertig sperren", "Zum Weitermachen erst entsperren.")
            if not g:
                return
        else:
            g = None

        def work():
            if g is not None and not self.v.entsperren(e, g):
                raise PermissionError(self._falsch_text(e))
            self.v.ordner_fertig(e, self._schritt_bg)
        self._bg(self._passwort_folgt("Ordner wird fertig gesperrt …"), work, lambda _r: self._liste(), danach=self._liste)

    def ordner_zurueck(self):
        e = self._sel()
        if e is None or not e.ordner:
            return
        if not messagebox.askyesno("Ordnerschutz entfernen", _t(
                "„{0}“ wird wieder ein normaler, unverschlüsselter Ordner. Tropfen kopiert alles zurück, vergleicht jede "
                "Datei und löscht ERST DANN den verschlüsselten Container.").replace("{0}", e.ordner) + "\n\n" +
                _t("Weiter?")):
            return
        g = None
        if not (e.lw and e.lw.offen):
            g = self._geheimnis_fragen(e, "Ordnerschutz entfernen", "Dazu erst entsperren.")
            if not g:
                return

        def work():
            if g is not None and not self.v.entsperren(e, g):
                raise PermissionError(self._falsch_text(e))
            self.v.ordner_zurueck(e, self._schritt_bg)
        self._bg(self._passwort_folgt("Ordnerschutz wird entfernt …"), work, lambda _r: self._liste(), danach=self._liste)

    def _umwandeln(self, disk: int, part: int, name: str, bund: dict, mit_wh: bool, lw: str, opts: dict,
                   erzwingen: bool = False, gruendlich: bool = True):
        """(3.9.7) Ohne Datenverlust umwandeln. Lässt sich das Laufwerk nicht sperren (offene Fenster/Programme), wird
           gezeigt, was es offen hält, und gefragt: Explorer-Fenster schließen, nochmal, oder wie chkdsk /X übernehmen."""
        v = self.v

        def work():
            from tropfen.laufwerk import windows as W
            try:
                return ("ok", v.umwandeln(disk, part, name, bund, inventar=self.inv, fortschritt=self._schritt_bg,
                                          mit_wh=mit_wh, erzwingen=erzwingen, gruendlich=gruendlich))
            except W.LaufwerkBenutzt as ex:
                ziel = lw or ex.pfad
                try:
                    wer = W.wer_benutzt(ziel) if ziel else []
                except Exception as ex2:
                    self._log_bg(f"Wer benutzt {ziel.rstrip(':')}? – {ex2}")
                    wer = []
                return ("benutzt", (str(ex), wer, ziel))

        def done(r):
            art, x = r
            if art == "ok":
                self._nach_anlegen(x[0], x[1], opts)
                return
            meldung, wer, ziel = x
            self._log_bg(f"{ziel.rstrip(':')}: wird benutzt – {len(wer)} Programm(e)/Fenster gefunden")
            wahl = benutzt_fragen(self.w, ziel or "?", meldung, wer)
            if wahl == "schliessen":
                from tropfen.laufwerk import windows as W
                try:
                    n = W.explorer_schliessen(ziel)
                    self._log_bg(f"{n} Explorer-Fenster auf {ziel} geschlossen")
                except Exception as ex:
                    self._log_bg(f"Explorer-Fenster schließen: {ex}")
            if wahl in ("schliessen", "nochmal", "erzwingen"):
                self.w.after(300, lambda: self._umwandeln(disk, part, name, bund, mit_wh, lw, opts,
                                                          erzwingen=(wahl == "erzwingen"), gruendlich=gruendlich))
            else:                                         # abgebrochen: das Laufwerk ist wieder genau wie vorher
                self.w.after(300, lambda: self._bg("Laufwerk bleibt, wie es war …", lambda: v.umwandeln_absagen(disk, part, lw)))

        self._bg("Laufwerk wird ohne Datenverlust verschlüsselt …", work, done)

    def _abmelden(self):
        self._log_bg("Windows meldet sich ab oder fährt herunter – alle Laufwerke werden getrennt" if WIN else
                     "Abmelden oder Herunterfahren – alle Laufwerke werden getrennt")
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


MIN_BITS_LAUFWERK = 50          # (3.9.7) wie beim Sync-Tresor: darunter wird kein Laufwerk angelegt


class BundWahl(ttk.Frame):
    """(3.9.7) Schlüsselbund wählen – gespeicherte Schlüsselbunde, Datei (.json/.txt/.wav) oder von Hand: Master S1,
       Master S2, Master S3 und Zusatzschlüssel. bund() → dict wie bundle_parse (s1_master, s2_master, s3_master,
       extra, extra_text, name) oder ValueError mit verständlichem Text."""
    VON_HAND = "– von Hand eingeben –"
    AUTO = "– automatischer Schlüsselbund (Direktverbindung) –"

    def __init__(self, parent, mit_staerke: bool = False):
        super().__init__(parent)
        werte = self._laden()
        self.wahl = tk.StringVar()
        ttk.Label(self, text=_t("Schlüsselbund:")).grid(row=0, column=0, sticky="w")
        cb = ttk.Combobox(self, textvariable=self.wahl, values=werte, state="readonly", width=40)
        cb.grid(row=0, column=1, sticky="w", padx=4)
        ttk.Button(self, text=_t("Aus Datei…"), command=self._datei).grid(row=0, column=2, sticky="w", padx=4)
        self.cb = cb; self.auf = None
        if self.gesperrt:                                 # (3.9.7) gespeicherte Schlüsselbunde sind mit einem Passwort verschlüsselt
            self.auf = ttk.Button(self, text=_t("Gespeicherte entsperren…"), command=self._entsperren)
            self.auf.grid(row=0, column=3, sticky="w", padx=4)
        self.vars = [tk.StringVar() for _ in range(4)]
        self.felder = []
        for i, lab in enumerate(("Master S1:", "Master S2:", "Master S3:", "Zusatzschlüssel:")):
            ttk.Label(self, text=_t(lab)).grid(row=1 + i, column=0, sticky="w")
            ent = ttk.Entry(self, textvariable=self.vars[i], show="•", width=52)
            ent.grid(row=1 + i, column=1, columnspan=2, sticky="w", padx=4, pady=1)
            self.felder.append(ent)
        self.zeigen = tk.BooleanVar(value=False)
        ttk.Checkbutton(self, text=_t("Zeichen anzeigen"), variable=self.zeigen,
                        command=lambda: [e.configure(show="" if self.zeigen.get() else "•") for e in self.felder]
                        ).grid(row=5, column=1, sticky="w")
        self.info = ttk.Label(self, text="", wraplength=560, justify="left")
        self.info.grid(row=6, column=0, columnspan=3, sticky="w", pady=(2, 0))
        self.mit_staerke = mit_staerke
        cb.bind("<<ComboboxSelected>>", lambda _e: self._gewaehlt())
        for v in self.vars:
            v.trace_add("write", lambda *_a: self._staerke())
        self.wahl.set(werte[0])
        self._gewaehlt()

    def _laden(self) -> list:
        """Gespeicherte Schlüsselbunde und den automatischen einlesen (verschlüsselt abgelegte öffnet das Benutzerkonto
           von selbst, sonst „Gespeicherte entsperren…“). Rückgabe: Einträge der Auswahl."""
        from tropfen.data import tresor
        try:
            tresor.oeffnen_konto(); self.gesperrt = tresor.zustand() == "zu"
        except Exception:
            self.gesperrt = False
        try:
            from tropfen.data import kontakte
            self.liste = [n for n, _pw, _p in kontakte.list_all()]      # gespeicherte Schlüsselbunde (Hauptfenster)
        except Exception:
            self.liste = []
        try:
            from tropfen.data.autobund import auto_load
            a = auto_load()
            self.auto, self.auto_warn = (a[0], a[2]) if a else (None, None)
        except Exception:
            self.auto, self.auto_warn = None, None
        return self.liste + ([_t(self.AUTO)] if self.auto else []) + [_t(self.VON_HAND)]

    def _entsperren(self):
        from tkinter import simpledialog
        from tropfen.data import tresor
        pw = simpledialog.askstring(_t("Gespeicherte Schlüsselbunde entsperren"), _t("Passwort:"), show="•", parent=self.winfo_toplevel())
        if not pw: return
        self.configure(cursor="watch"); self.update_idletasks()
        try: gut = tresor.oeffnen(pw)
        except ValueError as ex: messagebox.showerror(_t("Schlüsselbund"), str(ex), parent=self.winfo_toplevel()); return
        finally: self.configure(cursor="")
        if not gut:
            messagebox.showerror(_t("Schlüsselbund"), _t("Das Passwort stimmt nicht."), parent=self.winfo_toplevel()); return
        self.cb.configure(values=self._laden()); self.auf.grid_remove()

    def _bestaetigt(self, warn) -> bool:
        """(Grok C-30) Prüfsumme/Prüfwert passen nicht: nur nach „Ja“ benutzen – ein Laufwerk mit veränderten Schlüsseln
           ginge später mit dem echten Schlüsselbund nicht mehr auf. Nein = Felder leer, Hinweis bleibt stehen."""
        if not warn: return True
        if messagebox.askyesno(_t("Schlüsselbund laden"), _t(warn) + "\n\n" + _t("Trotzdem übernehmen? (Nein = nichts ändern)"),
                               parent=self.winfo_toplevel()):
            return True
        self._setzen({})
        self.info.configure(text=_t("Schlüsselbund nicht übernommen (Prüfsumme passt nicht).") + " " + _t(warn).replace("\n", " "),
                            foreground="#b00020")
        return False

    def _setzen(self, d: dict):
        for v, k in zip(self.vars, ("s1_master", "s2_master", "s3_master", "extra_text")):
            v.set(str(d.get(k) or ""))

    def _gewaehlt(self):
        name = self.wahl.get()
        if self.auto and name == _t(self.AUTO):
            if not self._bestaetigt(self.auto_warn): return
            self._setzen(self.auto)
        elif name in self.liste:
            try:
                from tropfen.data import kontakte
                d, warn = kontakte.load(name)
            except Exception as ex:
                self.info.configure(text=_t("Schlüsselbund nicht lesbar: {0}").replace("{0}", str(ex)), foreground="#b00020")
                return
            if not self._bestaetigt(warn): return
            self._setzen(d)
        else:
            self._setzen({})
            if self.felder:
                self.felder[0].focus_set()
        self._staerke()

    def _datei(self):
        p = filedialog.askopenfilename(parent=self, title=_t("Schlüsselbund laden"),
                                       filetypes=[(_t("Schlüsselbund"), "*.json *.txt *.wav *.trpk"), (_t("Alle Dateien"), "*.*")])
        if not p:
            return
        try:
            from tropfen.data.bundle import bundle_load
            d, warn, _info = bundle_load(p, 1000, 750.0, 2500.0)
        except Exception as ex:
            messagebox.showerror(_t("Schlüsselbund laden"), str(ex), parent=self)
            return
        # (Grok C-30) verändert/beschädigt: ein Laufwerk damit ginge später mit dem echten Schlüsselbund nicht mehr auf
        if not self._bestaetigt(warn): return
        self.wahl.set(_t(self.VON_HAND))
        self._setzen(d)
        self._staerke()

    def bits(self) -> float:
        """Vorsichtige Schätzung für den ganzen Schlüsselbund. Werte des öffentlichen Standard-Schlüsselbunds zählen 0."""
        from tropfen.app.jobs import DEFAULT_EXTRA3, DEFAULT_MASTER1, DEFAULT_MASTER2, DEFAULT_MASTER3
        from tropfen.core.keys import estimate_bits, s3_bits
        m1, m2, m3, ex = (v.get() for v in self.vars)
        b = (0.0 if m1 == DEFAULT_MASTER1 else estimate_bits(m1)) + (0.0 if m2 == DEFAULT_MASTER2 else estimate_bits(m2))
        b3, _ = s3_bits("" if m3 == DEFAULT_MASTER3 else m3, "" if ex == DEFAULT_EXTRA3 else ex)
        return b + b3

    def _staerke(self):
        if not self.mit_staerke:
            self.info.configure(text="")
            return
        try:
            b = self.bits()
        except Exception:
            b = 0.0
        if b < MIN_BITS_LAUFWERK:
            self.info.configure(foreground="#b00020", text=_t(
                "≈{0} Bit – zu schwach für ein Laufwerk (mindestens {1} Bit; der öffentliche Standard-Schlüsselbund "
                "zählt nicht).").replace("{0}", f"{b:.0f}").replace("{1}", str(MIN_BITS_LAUFWERK)))
        else:
            self.info.configure(foreground="#1b5e20", text=_t("≈{0} Bit – alle vier Teile zusammen.").replace("{0}", f"{b:.0f}"))

    def bund(self) -> dict:
        from tropfen.core.keys import parse_extra
        m1, m2, m3, ex = (v.get() for v in self.vars)
        if not (m1.strip() and m2.strip() and m3.strip()):
            raise ValueError(_t("Bitte Master S1, Master S2 und Master S3 angeben – alle drei werden gebraucht."))
        extra = parse_extra(ex)                       # ValueError mit Text, z. B. falsche hex:-Länge
        name = self.wahl.get() if self.wahl.get() in self.liste else ("automatisch" if self.auto and self.wahl.get() == _t(self.AUTO) else "")
        return {"s1_master": m1, "s2_master": m2, "s3_master": m3, "extra": extra, "extra_text": ex, "name": name}


class EntsperrDialog(tk.Toplevel):
    """(3.9.7) Entsperren: ab Format 2 mit dem Schlüsselbund ODER dem Wiederherstellungsschlüssel (512 Zeichen, Datei oder
       einfügen); Format 1 (alte Laufwerke) mit Passwort oder 48 Ziffern. res: dict (Schlüsselbund) oder Text."""

    def __init__(self, parent, titel: str, text: str, fmt: int = 2, fehler: str = ""):
        super().__init__(parent)
        self.title(_t(titel))
        self.transient(parent)
        self.res, self.fmt = None, fmt
        f = ttk.Frame(self, padding=12)
        f.pack(fill="both", expand=True)
        if fehler:
            ttk.Label(f, text=_t(fehler), foreground="#b00020", wraplength=560).pack(anchor="w")
        ttk.Label(f, text=_t(text), wraplength=560, justify="left").pack(anchor="w", pady=(4, 6))
        if fmt == 2:
            self.bw = BundWahl(f)
            self.bw.pack(anchor="w", fill="x")
            ttk.Separator(f).pack(fill="x", pady=8)
            zl = ttk.Frame(f)
            zl.pack(anchor="w", fill="x")
            ttk.Label(zl, text=_t("Oder der Wiederherstellungsschlüssel (512 Zeichen):")).pack(side="left")
            ttk.Button(zl, text=_t("Aus Datei…"), command=self._wh_datei).pack(side="left", padx=6)
            self.wh = tk.Text(f, height=4, width=70, wrap="char")
            self.wh.pack(anchor="w", fill="x", pady=(4, 0))
        else:
            self.pw = tk.StringVar()
            ttk.Label(f, text=_t("Passwort – oder den Wiederherstellungsschlüssel (48 Ziffern):")).pack(anchor="w")
            ent = ttk.Entry(f, textvariable=self.pw, show="•", width=56)
            ent.pack(anchor="w", pady=4)
            ent.focus_set()
        b = ttk.Frame(f)
        b.pack(pady=(10, 0))
        ttk.Button(b, text="OK", command=self._ok).pack(side="left", padx=4)
        ttk.Button(b, text=_t("Abbrechen"), command=self.destroy).pack(side="left", padx=4)
        self.bind("<Escape>", lambda _e: self.destroy())
        mittig(self, parent)
        self.grab_set()

    def _wh_datei(self):
        p = filedialog.askopenfilename(parent=self, title=_t("Wiederherstellungsschlüssel laden"),
                                       filetypes=[(_t("Textdatei"), "*.txt"), (_t("Alle Dateien"), "*.*")])
        if not p:
            return
        try:
            with open(p, encoding="utf-8") as fh:
                text = fh.read(1 << 16)
        except (OSError, UnicodeDecodeError) as ex:
            messagebox.showerror(_t("Wiederherstellungsschlüssel"), str(ex), parent=self)
            return
        from tropfen.laufwerk import kopf as K
        k = wh_aus_text(text)
        if not k:
            messagebox.showerror(_t("Wiederherstellungsschlüssel"), _t(
                "In der Datei steht kein Wiederherstellungsschlüssel mit 512 Zeichen."), parent=self)
            return
        self.wh.delete("1.0", "end")
        self.wh.insert("1.0", K.wh2_lesen(k) or k)

    def _ok(self):
        if self.fmt == 2:
            text = self.wh.get("1.0", "end").strip()
            if text:
                from tropfen.laufwerk import kopf as K
                if K.wh2_lesen(text) is None:
                    messagebox.showerror(_t("Wiederherstellungsschlüssel"), _t(
                        "Das sind keine 512 gültigen Zeichen – bitte die Datei laden oder den Schlüssel ganz einfügen."),
                        parent=self)
                    return
                self.res = text
            else:
                try:
                    self.res = self.bw.bund()
                except ValueError as ex:
                    messagebox.showerror(_t("Schlüsselbund"), str(ex), parent=self)
                    return
        else:
            self.res = self.pw.get() or None
        self.destroy()

    @classmethod
    def fragen(cls, parent, titel: str, text: str, fmt: int = 2, fehler: str = ""):
        d = cls(parent, titel, text, fmt, fehler)
        parent.wait_window(d)
        return d.res


def wh_aus_text(text: str) -> str:
    from tropfen.laufwerk import kopf as K
    return K.wh2_aus_text(text)


def wer_zeilen(wer: list, hoechstens: int = 14) -> list:
    """Was ein Laufwerk offen hält (windows.wer_benutzt), eine Zeile je Programm oder Fenster."""
    art = {"programm": _t("Programm"), "dienst": _t("Dienst"), "explorer": _t("Explorer-Fenster")}
    out = []
    for x in wer[:hoechstens]:
        name = str(x.get("name", "")) + (f" (PID {x['pid']})" if x.get("pid") else "")
        if x.get("art") == "offen":
            out.append(_t("{0}: {1} offene Dateien oder Ordner, z. B. {2}").replace("{0}", name).replace("{1}", str(x.get("anzahl", 1)))
                       .replace("{2}", str(x.get("pfad", ""))))
        else:
            out.append(f"{art.get(x.get('art'), x.get('art'))}: {name} – {x.get('pfad', '')}")
    if len(wer) > hoechstens:
        out.append(_t("… und {0} weitere").replace("{0}", str(len(wer) - hoechstens)))
    return out


def benutzt_fragen(parent, laufwerk: str, meldung: str, wer: list):
    """(3.9.7) Laufwerk lässt sich nicht sperren: zeigen, was es offen hält, und fragen. Rückgabe: "schliessen"
       (Explorer-Fenster dort schließen, nochmal versuchen), "erzwingen" (wie chkdsk /X) oder None."""
    d = tk.Toplevel(parent)
    d.title(_t("Laufwerk wird benutzt"))
    d.transient(parent)
    res = {"r": None}
    f = ttk.Frame(d, padding=12)
    f.pack(fill="both", expand=True)
    ttk.Label(f, text=_t(meldung), wraplength=600, justify="left").pack(anchor="w")
    if wer:
        ttk.Label(f, text=_t("Das hält {0} gerade offen:").replace("{0}", laufwerk), font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 2))
        for z in wer_zeilen(wer):
            ttk.Label(f, text="  • " + z, wraplength=600, justify="left").pack(anchor="w")
    else:
        ttk.Label(f, wraplength=600, justify="left", text=_t(
            "Tropfen findet kein Programm, das dort etwas offen hat. Dann ist es meist Windows selbst: eine virtuelle Maschine (WSL, "
            "Docker, Hyper-V) mit Dateien oder einem freigegebenen Ordner auf diesem Laufwerk, der Virenscanner oder die "
            "Windows-Suche.")).pack(anchor="w", pady=(8, 0))
    ttk.Label(f, wraplength=600, justify="left", foreground="#8a4b00", text=_t(
        "„Trotzdem übernehmen“ macht es wie chkdsk /X: Windows meldet das Laufwerk kurz ab, dann sperrt Tropfen es für sich. "
        "Programme, die dort gerade Dateien offen haben, verlieren dabei ungespeicherte Änderungen. Danach ist das "
        "Laufwerk sofort wieder da (über Tropfen).")).pack(anchor="w", pady=(10, 0))
    b = ttk.Frame(f)
    b.pack(pady=(12, 0))

    def wahl(r):
        res["r"] = r
        d.destroy()
    if any(x.get("art") == "explorer" for x in wer):
        ttk.Button(b, text=_t("Explorer-Fenster schließen und nochmal"), command=lambda: wahl("schliessen")).pack(side="left", padx=4)
    ttk.Button(b, text=_t("Nochmal versuchen"), command=lambda: wahl("nochmal")).pack(side="left", padx=4)
    ttk.Button(b, text=_t("Trotzdem übernehmen"), command=lambda: wahl("erzwingen")).pack(side="left", padx=4)
    ttk.Button(b, text=_t("Abbrechen"), command=d.destroy).pack(side="left", padx=4)
    mittig(d, parent)
    d.grab_set()
    parent.wait_window(d)
    return res["r"]


def wh_zeigen(parent, name: str, wh: str, buchstabe: str = ""):
    """Wiederherstellungsschlüssel anzeigen – erst schließbar, wenn er gesichert wurde (wie bei BitLocker).
       buchstabe: Laufwerk, das der Schlüssel öffnet – dorthin darf er nicht gespeichert werden."""
    d = tk.Toplevel(parent)
    d.title("Wiederherstellungsschlüssel – unbedingt sichern")
    d.transient(parent)
    ttk.Label(d, text=f"Wiederherstellungsschlüssel für „{name}“", font=("Segoe UI", 12, "bold")).pack(padx=14, pady=(12, 4))
    lang = len("".join(wh.split())) > 60                # (3.9.7) 512 Zeichen aus allen Tropfen-Alphabeten
    ttk.Label(d, wraplength=620, justify="left", text=_t(
        "Mit diesem Schlüssel kommst du an deine Daten, wenn der Schlüsselbund verloren geht. Ohne Schlüsselbund UND "
        "ohne diesen Schlüssel sind die Daten für immer weg – auch Tropfen kann dann nicht helfen. Als Datei woanders "
        "speichern (z. B. USB-Stick, nicht auf dem verschlüsselten Laufwerk) oder ausdrucken." if lang else
        "Mit diesem Schlüssel kommst du an deine Daten, wenn du das Passwort vergisst. Ohne Passwort UND ohne "
        "diesen Schlüssel sind die Daten für immer weg – auch Tropfen kann dann nicht helfen. Aufschreiben, "
        "ausdrucken oder als Datei woanders speichern (nicht auf dem verschlüsselten Laufwerk).")).pack(padx=14, pady=4)
    if lang:
        e = tk.Text(d, font=("Consolas", 11), width=66, height=9, wrap="char")
        e.insert("1.0", wh)
        e.configure(state="disabled")
    else:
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
                if lang:
                    f.write(f"Tropfen-Laufwerk: {name}\nWiederherstellungsschlüssel (512 Zeichen):\n{wh}\n\n"
                            "Zum Entsperren: Fenster „Laufwerke“ → Entsperren → „Aus Datei…“ und diese Datei wählen.\n")
                else:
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


FS_TEXT = {"ext4": "ext4 – für Linux, am besten", "NTFS": "NTFS – Linux und Windows", "exFAT": "exFAT – Linux, Windows und macOS"}


class NeuDialog(tk.Toplevel):
    ARTEN = (("umwandeln", "Laufwerk verschlüsseln – Daten bleiben erhalten (wie BitLocker)"),
             ("ordner", "Ordner verschlüsseln – bleibt an seinem Platz (wie BitLocker, nur für einen Ordner)"),
             ("container", "Container-Datei als Laufwerk – auch auf einem BitLocker-Laufwerk (= Tropfen über BitLocker)"),
             ("partition", "Partition neu einrichten – ALLES darauf wird gelöscht"),
             ("datentraeger", "Ganzer Datenträger neu (z. B. USB-Stick) – ALLES darauf wird gelöscht"))

    def __init__(self, app: Fenster, vorwahl: str = None, ordner: str = ""):
        super().__init__(app.w)
        self.app = app
        self.vorwahl = (vorwahl or "")[:1].upper()     # Laufwerksbuchstabe aus dem Explorer-Rechtsklick
        self.o_vorwahl = ordner                        # (3.9.7) Ordner aus dem Explorer-Rechtsklick
        self.title("Neues Tropfen-Laufwerk")
        self.transient(app.w)
        self.art = tk.StringVar(value="ordner" if ordner else "umwandeln" if WIN else "container")
        f = ttk.Frame(self, padding=12)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="1. Was soll verschlüsselt werden?", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        for k, txt in self.ARTEN:
            if not WIN:                                    # ganze Laufwerke umwandeln geht nur mit Windows/NTFS
                if k not in ("container", "ordner"):
                    continue
                txt = {"container": "Container-Datei als Laufwerk – eine Datei, die sich wie ein USB-Stick benutzen lässt",
                       "ordner": "Ordner verschlüsseln – bleibt an seinem Platz, gesperrt ist er leer"}[k]
            rb = ttk.Radiobutton(f, text=txt, value=k, variable=self.art, command=self._ziele)
            rb.pack(anchor="w", padx=10)
        ttk.Label(f, text="2. Wo?", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
        self.ziel = tk.StringVar()
        self.ziel_box = ttk.Combobox(f, textvariable=self.ziel, state="readonly", width=90)
        self.ziel_box.pack(anchor="w", padx=10, pady=2)
        self.ziel_box.bind("<<ComboboxSelected>>", lambda _e: (self._name_vorschlag(), self._dauer()))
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
        self.fs_namen, self.fs = {}, tk.StringVar()
        if app.v.linux:                                  # (3.9.7) Linux: Dateisystem wählen (nur, was hier geht)
            from tropfen.laufwerk import linux as X
            self.fs_namen = {_t(FS_TEXT[k]): k for k in X.dateisysteme()}
            self.fs.set(next(iter(self.fs_namen), ""))
            ttk.Label(cf, text="Dateisystem:").grid(row=2, column=0, sticky="w")
            ttk.Combobox(cf, textvariable=self.fs, state="readonly", width=46, values=list(self.fs_namen)).grid(
                row=2, column=1, sticky="w", padx=4, pady=(2, 0))
        self.c_frame = cf
        of = ttk.Frame(f)                                # (3.9.7) Ordner wie BitLocker
        self.o_pfad, self.o_groesse, self.o_info = tk.StringVar(value=ordner or ""), tk.StringVar(value=""), None
        ttk.Label(of, text=_t("Ordner:")).grid(row=0, column=0, sticky="w")
        ttk.Entry(of, textvariable=self.o_pfad, width=62).grid(row=0, column=1, sticky="w", padx=4)
        ttk.Button(of, text="…", width=3, command=self._ordner_waehlen).grid(row=0, column=2)
        ttk.Label(of, text=_t("Platz (GB):")).grid(row=1, column=0, sticky="w")
        oz = ttk.Frame(of)
        oz.grid(row=1, column=1, sticky="w", padx=4, pady=(2, 0))
        ttk.Entry(oz, textvariable=self.o_groesse, width=10).pack(side="left")
        self.o_text = ttk.Label(oz, text="", foreground="#555555")
        self.o_text.pack(side="left", padx=(8, 0))
        self.cipher = tk.BooleanVar(value=False)
        if WIN:
            ttk.Checkbutton(of, variable=self.cipher, text=_t(
                "Danach den freien Platz überschreiben (cipher /w) – die gelöschten Originale sind dann wirklich weg (dauert)")
            ).grid(row=2, column=0, columnspan=3, sticky="w")
        self.o_frame = of
        self.hinweis = ttk.Label(f, text="", foreground="#8a4b00", wraplength=760, justify="left")
        self.hinweis.pack(anchor="w", padx=10, pady=(4, 0))
        self.dauer = ttk.Label(f, text="", wraplength=760, justify="left")      # „Umwandeln“: wie viel belegt ist und wie lange es dauert
        self.dauer.pack(anchor="w", padx=10)
        self._schaetzung = {}                             # Ziel → Schätzung (dienst.dauer_schaetzen) oder None (misst gerade)
        ttk.Label(f, text="3. Name und Schlüsselbund – S1 → S2 → S3 (alle vier Teile werden gebraucht)",
                  font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
        g = ttk.Frame(f)
        g.pack(anchor="w", padx=10)
        self.name = tk.StringVar(value="Tropfen")
        ttk.Label(g, text="Name:").grid(row=0, column=0, sticky="w")
        ttk.Entry(g, textvariable=self.name, width=30).grid(row=0, column=1, sticky="w", padx=4)
        self.bundwahl = BundWahl(f, mit_staerke=True)
        self.bundwahl.pack(anchor="w", padx=10, pady=(4, 0))
        ttk.Label(f, text="4. Optionen", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 0))
        self.wh_art = tk.StringVar(value="512")
        whf = ttk.Frame(f)
        whf.pack(anchor="w", padx=10)
        ttk.Label(whf, text=_t("Wiederherstellungsschlüssel:")).pack(side="left")
        ttk.Radiobutton(whf, text=_t("512 Zeichen aus allen Tropfen-Alphabeten (Notfall, als Datei sichern)"), value="512",
                        variable=self.wh_art).pack(side="left", padx=(6, 0))
        ttk.Radiobutton(whf, text=_t("keiner – nur der Schlüsselbund"), value="keiner",
                        variable=self.wh_art).pack(side="left", padx=(6, 0))
        self.gruendlich = tk.BooleanVar(value=True)
        self.auto = tk.BooleanVar(value=False)
        self.bl = tk.BooleanVar(value=False)
        self.cb_gr = ttk.Checkbutton(f, text="Gründlich: auch den freien Platz verschlüsseln (alte Reste unlesbar, dauert länger)",
                                     variable=self.gruendlich)
        self.cb_gr.pack(anchor="w", padx=10)
        cb = ttk.Checkbutton(f, text="Auf diesem PC automatisch entsperren (wie BitLocker „automatisch entsperren“)",
                             variable=self.auto)
        cb2 = ttk.Checkbutton(f, text="Danach BitLocker darauf einschalten (Tropfen UNTER BitLocker – doppelt)",
                              variable=self.bl)
        if WIN:
            cb.pack(anchor="w", padx=10)
            cb2.pack(anchor="w", padx=10)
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
                    lab += " (BitLocker)"
                out.append((lab, d, p))
        return out

    def _ziele(self):
        art = self.art.get()
        self.o_frame.pack_forget()
        if art == "ordner":
            self.ziel_box.pack_forget()
            self.c_frame.pack_forget()
            self.o_frame.pack(anchor="w", padx=10, fill="x", before=self.hinweis)
            self.cb_gr.state(["disabled"])
            self.gruendlich.set(False)
            if self.o_pfad.get() and self.o_info is None:
                self._ordner_pruefen()
        elif art == "container":
            self.ziel_box.pack_forget()
            self.c_frame.pack(anchor="w", padx=10, fill="x", before=self.hinweis)
            self.cb_gr.configure(text="Gründlich: Container ganz mit verschlüsselten Daten füllen (belegt sofort den Platz)")
            self.gruendlich.set(False)
            self.cb_gr.state(["!disabled"])           # war bei „Ordner“ gesperrt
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
            self.cb_gr.state(["!disabled"])
        self._ziele_hinweis()
        self._dauer()

    def _dauer(self):
        """Umwandeln: Wie lange dauert das? Kurz vom gewählten Laufwerk lesen (im Hintergrund) und beide Zeiten nennen."""
        k = next((k for k in getattr(self, "kand", []) if k[0] == self.ziel.get()), None) if self.art.get() == "umwandeln" else None
        self.dauer.configure(text="")
        if k is None or not WIN:
            return
        lab, d, p = k
        if lab not in self._schaetzung:
            self._schaetzung[lab] = None

            def messen():
                try:
                    self._schaetzung[lab] = self.app.v.dauer_schaetzen(d, p)
                except Exception as ex:                   # ohne Schätzung geht es auch
                    self._schaetzung[lab] = {}
                    self.app._log_bg(f"Dauer schätzen: {ex}")
            threading.Thread(target=messen, name="tropfen-dauer", daemon=True).start()

        def zeigen():
            if not self.winfo_exists() or self.art.get() != "umwandeln" or self.ziel.get() != lab:
                return
            x = self._schaetzung[lab]
            if x is None:
                self.dauer.configure(text=_t("Tempo des Laufwerks wird gemessen …"))
                self.after(250, zeigen)
            elif x:
                self.dauer.configure(text=_t(
                    "Belegt sind {0} von {1}. Das Verschlüsseln dauert ungefähr: {2} – mit „Gründlich“ (auch der freie Platz) {3}. "
                    "Das Laufwerk bleibt dabei benutzbar, ist aber langsamer. Der PC darf aus sein: Danach geht es an derselben Stelle weiter.")
                    .replace("{0}", groesse(x["belegt"])).replace("{1}", groesse(x["groesse"]))
                    .replace("{2}", ungefaehr(x["schnell"])).replace("{3}", ungefaehr(x["gruendlich"])))
            else:
                self.dauer.configure(text="")
        zeigen()

    def _ordner_waehlen(self):
        p = filedialog.askdirectory(parent=self, title=_t("Welcher Ordner soll verschlüsselt werden?"), mustexist=True)
        if p:
            self.o_pfad.set(os.path.normpath(p))
            self._ordner_pruefen()

    def _ordner_pruefen(self):
        """Ordner prüfen (Links? Cloud? NTFS?), Dateien zählen, Größe vorschlagen, Namen vorschlagen."""
        from tropfen.laufwerk import ordner as O
        self.o_info = None
        try:
            info = O.pruefen(self.o_pfad.get().strip(), [x.ordner for x in self.app.v.eintraege if x.ordner])
        except O.OrdnerFehler as ex:
            text = _t(str(ex)) + ("\n\n" + "\n".join("• " + x for x in ex.liste[:15]) if ex.liste else "")
            messagebox.showerror("Ordner", text, parent=self)
            self.o_text.configure(text="")
            return
        except OSError as ex:
            messagebox.showerror("Ordner", str(ex), parent=self)
            return
        self.o_info = info
        vor = O.vorschlag_groesse(info)
        self.o_groesse.set(f"{vor / (1 << 30):.2f}".replace(".", ","))
        self.o_text.configure(text=_t("{0} Dateien, {1} – vorgeschlagen mit Luft für Neues")
                              .replace("{0}", str(info["dateien"])).replace("{1}", groesse(info["bytes"])))
        if self.name.get() in ("Tropfen", getattr(self, "_vorschlag", "")):
            self._vorschlag = os.path.basename(info["pfad"])[:30] or "Tropfen"
            self.name.set(self._vorschlag)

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
             "ordner": "Der Ordner bleibt, wo er ist: entsperrt ganz normal benutzbar, gesperrt leer (nur ein Hinweis). "
                       "Tropfen kopiert den Inhalt in einen verschlüsselten Container daneben, vergleicht JEDE Datei und "
                       "löscht erst dann die Originale. Nur auf NTFS, ohne Links/Junctions und ohne „nur online“-Dateien."
                       if WIN else "Der Ordner bleibt, wo er ist: entsperrt ganz normal benutzbar, gesperrt leer (nur ein "
                       "Hinweis). Tropfen kopiert den Inhalt in einen verschlüsselten Container daneben (Rechte, Zeiten und Links "
                       "bleiben), vergleicht JEDE Datei und löscht erst dann die Originale."
                       if self.app.v.linux else "Linux: Tropfen legt den verschlüsselten Container an; kopiert und im Ordner "
                       "eingehängt wird mit den angezeigten Befehlen (Originale werden erst nach dem Vergleich gelöscht).",
             "container": "Tropfen ÜBER BitLocker: einfach die Datei auf ein BitLocker-Laufwerk legen (z. B. C:)." if WIN else
                          "Die Datei kann überall liegen, auch auf einem USB-Stick. Soll sie auch unter Windows aufgehen, NTFS oder "
                          "exFAT wählen – ext4 kann nur Linux lesen.",
             "partition": "Achtung: alle Daten auf der Partition werden gelöscht.",
             "datentraeger": "Achtung: alle Partitionen und Daten auf dem Datenträger werden gelöscht."}[art]
        if art not in ("container", "ordner") and not getattr(self, "kand", None):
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
        try:
            pw = self.bundwahl.bund()               # (3.9.7) der ganze Schlüsselbund – kein Einzel-Passwort mehr
        except ValueError as ex:
            messagebox.showerror("Schlüsselbund", str(ex), parent=self)
            return
        if self.bundwahl.bits() < MIN_BITS_LAUFWERK:
            messagebox.showerror("Schlüsselbund", _t(
                "Dieser Schlüsselbund ist zu schwach für ein Laufwerk (zusammen ≈{0} Bit, nötig sind {1}). Der öffentliche "
                "Standard-Schlüsselbund geht nie – jeder kennt ihn. Im Hauptfenster „Neu würfeln“ nimmt sichere Werte.")
                .replace("{0}", f"{self.bundwahl.bits():.0f}").replace("{1}", str(MIN_BITS_LAUFWERK)), parent=self)
            return
        mit_wh = self.wh_art.get() == "512"
        if not mit_wh and not messagebox.askyesno("Ohne Wiederherstellungsschlüssel", _t(
                "Ohne Wiederherstellungsschlüssel geht das Laufwerk NUR mit diesem Schlüsselbund auf. Geht er verloren, "
                "sind die Daten für immer weg.") + "\n\n" + _t("Weiter?"), parent=self):
            return
        v, app = self.app.v, self.app
        opts = {"auto": self.auto.get(), "bl": self.bl.get()}
        if art == "ordner":
            o = self.o_pfad.get().strip()
            if not o or self.o_info is None:
                self._ordner_pruefen()
                if self.o_info is None:
                    return
            try:
                gb = float(self.o_groesse.get().replace(",", ".") or 0)
            except ValueError:
                gb = 0
            info = self.o_info
            if not messagebox.askyesno("Ordner verschlüsseln", _t(
                    "„{0}“ wird jetzt verschlüsselt ({1} Dateien). Tropfen kopiert alles in den verschlüsselten "
                    "Container daneben, vergleicht jede Datei und löscht ERST DANN die Originale. Bitte vorher Programme "
                    "schließen, die dort Dateien offen haben.").replace("{0}", info["pfad"])
                    .replace("{1}", str(info["dateien"])) + "\n\n" + _t("Weiter?"), parent=self):
                return
            uebersch = self.cipher.get()
            self.destroy()
            app._ordner_anlegen(info["pfad"], name, pw, int(gb * (1 << 30)), mit_wh, dict(opts), uebersch)
            return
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
            gr, fs = self.gruendlich.get(), self.fs_namen.get(self.fs.get(), "")
            work = lambda: v.neu_container(pfad, int(gb * (1 << 30)), name, pw, gr, fs, fortschritt=app._schritt_bg,
                                           mit_wh=mit_wh)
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
                                                   fortschritt=app._schritt_bg, mit_wh=mit_wh)
                else:
                    work = lambda: v.neu_partition(d["Number"], None, name, pw, gr, inventar=app.inv,
                                                   ganzer_datentraeger=True, fortschritt=app._schritt_bg, mit_wh=mit_wh)
            else:
                was = f"{p['Letter']}:" if p.get("Letter") else _t("Partition {0} auf Datenträger {1}") \
                    .replace("{0}", str(p["Nr"])).replace("{1}", str(d["Number"]))
                gr, x = bool(self.gruendlich.get()), self._schaetzung.get(_lab)
                if not messagebox.askyesno("Ohne Datenverlust verschlüsseln", was + " " + _t(
                        "wird jetzt verschlüsselt. Bitte vorher Programme und Fenster auf diesem Laufwerk schließen. "
                        "Das Laufwerk ist danach sofort wieder da (über Tropfen), die Verschlüsselung läuft im "
                        "Hintergrund.") + ("\n\n" + _t("Das dauert ungefähr: {0}.").replace("{0}", ungefaehr(x["gruendlich" if gr else "schnell"])) if x else "")
                        + "\n\n" + _t("Weiter?"), parent=self):
                    return
                lwb = f"{p['Letter']}:" if p.get("Letter") else ""
                self.destroy()
                app._umwandeln(d["Number"], p["Nr"], name, pw, mit_wh, lwb, dict(opts), gruendlich=gr)
                return
        self.destroy()

        def fertig(r):
            e, wh = r
            app._nach_anlegen(e, wh, opts)

        app._bg(app._passwort_folgt("Tropfen-Laufwerk wird eingerichtet …"), work, fertig)


class SchluesselDialog(tk.Toplevel):
    NAMEN = {"passwort": "Passwort", "wiederherstellung": "Wiederherstellungsschlüssel", "auto": "Dieser PC (automatisch)",
             "datei": "Schlüsseldatei", "bund": "Schlüsselbund (S1 + S2 + S3 + Zusatz)",
             "wiederherstellung2": "Wiederherstellungsschlüssel (512 Zeichen)"}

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
        self.fmt = min(2, e.lw.format)
        if self.fmt == 2:                    # (3.9.7) S1 → S2 → S3: nur Schlüsselbunde und der 512-Zeichen-Schlüssel
            knoepfe = (("Schlüsselbund hinzufügen…", self.bund_neu), ("Neuer Wiederherstellungsschlüssel (512)…", self.wh_neu),
                       ("Wiederherstellungsschlüssel abschaffen", self.wh_weg), ("Entfernen", self.weg))
        else:
            knoepfe = (("Passwort hinzufügen…", self.pw_neu), ("Passwort ändern…", self.pw_aendern),
                       ("Neuer Wiederherstellungsschlüssel…", self.wh_neu), ("Entfernen", self.weg))
        for txt, cmd in knoepfe:
            ttk.Button(b, text=_t(txt), command=cmd).pack(side="left", padx=(0, 6))
        self.auto = tk.BooleanVar(value=app.v.auto_hat(e) if WIN else False)
        cb = ttk.Checkbutton(f, text="Auf diesem PC automatisch entsperren", variable=self.auto, command=self.auto_set)
        if WIN:
            cb.pack(anchor="w", pady=(8, 0))
        ttk.Label(f, foreground="#555555", wraplength=600, justify="left", text=_t(
            "Schlüsselbund verloren? Mit dem Wiederherstellungsschlüssel (512 Zeichen) entsperren, hier „Schlüsselbund "
            "hinzufügen…“ mit einem neuen Schlüsselbund und danach den alten auswählen und „Entfernen“. Jeder "
            "Schlüsselbund-Platz braucht immer alle vier Teile (S1, S2, S3, Zusatzschlüssel)." if self.fmt == 2 else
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

    def bund_neu(self):
        """(3.9.7) Weiteren Schlüsselbund-Platz anlegen (z. B. neuer Schlüsselbund, bevor der alte entfernt wird)."""
        d = tk.Toplevel(self)
        d.title(_t("Schlüsselbund hinzufügen"))
        d.transient(self)
        f = ttk.Frame(d, padding=12)
        f.pack(fill="both", expand=True)
        ttk.Label(f, wraplength=560, justify="left", text=_t(
            "Mit diesem Schlüsselbund geht das Laufwerk zusätzlich auf. Alle vier Teile werden gebraucht.")).pack(anchor="w")
        bw = BundWahl(f, mit_staerke=True)
        bw.pack(anchor="w", pady=6)
        res = {}

        def ok():
            try:
                res["b"] = bw.bund()
            except ValueError as ex:
                messagebox.showerror(_t("Schlüsselbund"), str(ex), parent=d)
                return
            if bw.bits() < MIN_BITS_LAUFWERK:
                messagebox.showerror(_t("Schlüsselbund"), _t("Dieser Schlüsselbund ist zu schwach für ein Laufwerk."), parent=d)
                res.pop("b", None)
                return
            d.destroy()
        z = ttk.Frame(f)
        z.pack(pady=(8, 0))
        ttk.Button(z, text="OK", command=ok).pack(side="left", padx=4)
        ttk.Button(z, text=_t("Abbrechen"), command=d.destroy).pack(side="left", padx=4)
        mittig(d, self)
        d.grab_set()
        self.wait_window(d)
        if "b" not in res:
            return
        b = res["b"]
        name = ("Schlüsselbund " + b["name"]).strip() if b.get("name") else "Schlüsselbund"
        self._bg("Schlüsselbund wird hinzugefügt …",
                 lambda: self.e.lw.slot_hinzufuegen("bund", b, name, self.app.v.kdf))

    def wh_weg(self):
        if not messagebox.askyesno(_t("Wiederherstellungsschlüssel abschaffen"), _t(
                "Danach geht das Laufwerk NUR noch mit einem Schlüsselbund auf. Geht er verloren, sind die Daten für "
                "immer weg.") + "\n\n" + _t("Weiter?"), parent=self):
            return
        self._bg("Wiederherstellungsschlüssel wird abgeschafft …", self.e.lw.wh_entfernen)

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
        if not messagebox.askyesno("Wiederherstellungsschlüssel", _t("Neuen Wiederherstellungsschlüssel erzeugen? Der alte "
                                   "gilt danach nicht mehr."), parent=self):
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


AUFTRAG_ARTEN = ("verschluesseln", "sperren", "verwalten", "oeffnen", "ordner", "ordner-auf", "ordner-zu")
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
    elif art.startswith("ordner"):                      # (3.9.7) Rechtsklick auf einen Ordner
        from tropfen.laufwerk.ordner import normal
        ziel = normal(ziel) if ziel else ""
        if not ziel or not os.path.isdir(ziel):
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


def _update(neustart=None) -> bool:
    """(3.9.7) Geladenes Update einspielen: beim Schließen dieses Fensters oder – beim Anmelden, es bleibt dann meist bis zum
       Herunterfahren offen – noch vor dem Start. Nur das Windows-Programm; bei der Python-Fassung macht es das Hauptfenster."""
    if not (WIN and getattr(sys, "frozen", False)):
        return False
    try:
        from tropfen.data import update
        from tropfen.data.config import load_config
        if load_config().get("updates", "auto") != "auto":
            return False
        return update.vor_dem_start(neustart) if neustart else update.beim_beenden()
    except Exception:                               # ein Update darf die Laufwerke nie aufhalten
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
    if auto and _update(["laufwerke", "--auto"]):                    # startet danach von selbst wieder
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
    fenster = Fenster(root, auto=auto)
    if not WIN:                                  # Linux: Abmelden/Herunterfahren schickt SIGTERM – vorher sicher trennen
        import signal

        def beenden(*_a):
            fenster._abmelden()
            os._exit(0)
        for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            signal.signal(s, beenden)
    root.update_idletasks()
    _fenster_merken(root)
    if auto:                                     # beim Anmelden: still im Hintergrund (Taskleiste)
        root.iconify()
    root.mainloop()
    _update()
