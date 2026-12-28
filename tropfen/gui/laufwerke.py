"""(3.9.7) Fenster „Laufwerke verschlüsseln“ – wie BitLocker, auch über oder unter BitLocker.

Läuft als eigener Prozess (python -m tropfen laufwerke): Windows mit Administratorrechten, Linux als normaler Benutzer –
dort fragt das System beim Einbinden einmal nach dem Passwort (tropfen/laufwerk/linux.py). Das Fenster muss offen bleiben
(oder minimiert), solange Tropfen-Laufwerke eingebunden sind – beim Schließen werden sie sicher getrennt."""
import os, shutil, sys, threading, time, traceback

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from tropfen.data import bremse
from tropfen.laufwerk import ablage as A
from tropfen.laufwerk.dienst import Verwaltung, WIN
from tropfen.laufwerk.kopf import CIPHER3, CIPHER6
from tropfen.gui import bausteine as B, fachdlg, mass, theme
from tropfen.version import VERSION
from tropfen.i18n import Text, roh, t as _t, zahl
from tropfen.errors import klartext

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
            return f"{n:.0f} {u}" if u in ("B", "KB") or round(n, 1) % 1 == 0 else f"{zahl(n)} {u}"
        n /= 1024


def ziel_name(z: dict) -> str:
    """Wie ein Ziel aus windows.ziele() heißt: „Y:“, „Partition 2 auf Datenträger 1“ oder „Datenträger 1 (E:, F:)“."""
    nr = str(z["disk"]["Number"])
    if z["teil"] is None:
        return _t("Datenträger {0}").replace("{0}", nr) + (f" ({z['lw']})" if z["lw"] else "")
    return z["lw"] or _t("Partition {0} auf Datenträger {1}").replace("{0}", str(z["teil"]["Nr"])).replace("{1}", nr)


def ziel_text(z: dict) -> str:
    """Woran man dieses Laufwerk vor dem Start noch einmal sicher erkennt: Name, Größe, belegter Platz, Festplatte mit Seriennummer."""
    nr = (z["disk"].get("Serial") or "").strip()
    return "\n".join([ziel_name(z) + (f" „{z['name']}“" if z["name"] else ""),
                      _t("Größe: {0}, davon belegt: {1}").replace("{0}", groesse(z["groesse"])).replace("{1}", groesse(z["belegt"])),
                      _t("Festplatte: {0}").replace("{0}", _t(z["platte"])) + (", " + _t("Seriennummer {0}").replace("{0}", nr) if nr else "")])


class Fenster:
    def __init__(self, root, auto: bool = False):
        self.w = root
        self.v = Verwaltung(log=self._log_bg)
        self.inv = None
        self.normale = {}                # Zeilen der Liste, die (noch) kein Tropfen-Laufwerk sind: iid → Ziel aus windows.ziele()
        self.dialog = None               # offener Dialog „Neu verschlüsseln“
        self._ende = None                # Fenster ist zu, aber Windows hält noch eine gesperrte Platte: bis dahin weiterlaufen
        self.busy = False
        self._zu = False                 # Fenster wird gerade geschlossen
        self._schritt = ""               # aktueller Schritt einer langen Arbeit (vom Hintergrund gesetzt)
        self._logq = []
        root.title(f"Tropfen {VERSION} – Laufwerke verschlüsseln")
        from tropfen.data.config import load_config
        mass.groesse(root, 1060, 760, mindest=(560, 460)); mass.wieder(root, load_config().get("lw_geometry", "")); mass.beobachten(root)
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
        f = ttk.Frame(self.w, padding=(16, 12))
        f.pack(fill="both", expand=True)
        z = B.Fluss(f); z.pack(fill="x")
        z.dazu(ttk.Label(z, text="Laufwerke verschlüsseln", font=theme.schrift("titel")))
        self.status = z.dazu(ttk.Label(z, text="", foreground=theme.farbe("mut")), rechts=True)
        B.hinweis(f, "Ganze Laufwerke, USB-Sticks, einzelne Ordner oder Container-Dateien. Deine Daten bleiben erhalten, und du kannst dabei "
                     "weiterarbeiten. Nur C: selbst geht nicht – dafür ist BitLocker da; Ordner und Container auf C: gehen." if WIN else
                  "Container-Dateien und einzelne Ordner; USB-Sticks und Laufwerke, die unter Windows verschlüsselt wurden, stehen von selbst in der "
                  "Liste. Lass dieses Fenster offen (verkleinert reicht), solange etwas entsperrt ist.", pady=(4, 10))
        self.btn = {}

        def knopf(zeile, key, txt, cmd, stil="TButton", **kw):
            self.btn[key] = zeile.dazu(ttk.Button(zeile, text=txt, command=cmd, style=stil), **kw)
        z = B.Fluss(f); z.pack(fill="x", pady=(0, 8))
        knopf(z, "neu", "Neu verschlüsseln…", self.neu_gewaehlt, "Haupt.TButton")
        knopf(z, "hinzu", "Container-Datei öffnen…", self.container_oeffnen)
        knopf(z, "neu_laden", "Liste neu einlesen", lambda: self.aktualisieren(), rechts=True)
        # Unten zuerst einsetzen: wird das Fenster klein, schrumpft die Liste und nicht die Knöpfe
        self.log = tk.Text(f, height=5, wrap="word", font=theme.schrift("mono"), state="disabled")
        self.log.pack(side="bottom", fill="x", pady=(8, 0))
        pf = ttk.Frame(f)
        pf.pack(side="bottom", fill="x", pady=(8, 0))
        self.b_abbruch = ttk.Button(pf, text="Abbrechen")   # nur bei Arbeiten, die man anhalten kann (_bg)
        self.bar = ttk.Progressbar(pf, mode="determinate", maximum=1000, length=260)
        self.bar.pack(side="right", padx=(12, 0))
        self.p_txt = B.text(pf)
        self.p_txt.pack(side="left", fill="x", expand=True)
        self.v_auto = tk.BooleanVar(value=False)
        self.cb_auto = ttk.Checkbutton(f, text="Beim Anmelden von selbst starten und automatisch entsperrte Laufwerke einbinden",
                                       variable=self.v_auto, command=self.autostart)
        if WIN:
            self.cb_auto.pack(side="bottom", anchor="w", pady=(8, 0))
        from tropfen.gui.lwschutz import Schutz
        self.schutz = Schutz(self)                          # alles sperren, von selbst sperren, Füllstand, Kopf-Sicherung
        from tropfen.gui.leiste import Ueberall               # (3.9.7) Taste, Symbol neben der Uhr oder „tropfen sperren“ – auch wenn nur dieses Fenster offen ist
        from tropfen.data.config import load_config
        self.ueberall = Ueberall(self.w, lambda: self.schutz.alle_sperren("Du hast alles gesperrt"), melden=self._log_bg)
        self.ueberall.einstellen(False, load_config().get("sperr_taste", ""))
        self.schutz.bauen(f).pack(side="bottom", fill="x", pady=(8, 0))
        self.sanft = tk.BooleanVar(value=self.v.schonend())
        ttk.Checkbutton(f, text="Schonend umwandeln: Andere Programme haben Vorrang (dauert länger)", variable=self.sanft,
                        command=lambda: self.v.schonend_setzen(self.sanft.get())).pack(side="bottom", anchor="w", pady=(6, 0))
        z = B.Fluss(f); z.pack(side="bottom", fill="x", pady=(8, 0))
        knopf(z, "ein", "Entsperren…", self.einbinden, "Haupt.TButton")
        knopf(z, "aus", "Sperren", self.trennen)
        knopf(z, "alle_aus", "Alle sperren", lambda: self.schutz.alle_sperren())
        knopf(z, "explorer", "Öffnen", self.explorer)
        knopf(z, "schluessel", "Schlüssel…", self.schluessel)
        knopf(z, "pause", "Umwandlung pausieren", self.pause)
        # Seltenere Aktionen: Knopf „Mehr“ und Rechtsklick auf ein Laufwerk
        self.mehr = tk.Menu(self.w, tearoff=0)
        self.MEHR = [("nur_lesen", "Nur zum Lesen entsperren…", lambda: self.einbinden(nur_lesen=True)),
                     ("ordner_fertig", "Ordner fertig sperren", self.ordner_fertig),
                     ("ordner_zurueck", "Ordnerschutz entfernen (wieder normaler Ordner)…", self.ordner_zurueck),
                     *([("bitlocker", "BitLocker darauf einschalten…", self.bitlocker_darauf),
                        ("entfernen", "Tropfen entfernen (wieder normales Laufwerk)…", self.entfernen)] if WIN else []),
                     *([("mit_bund", "Mit einem anderen Schlüsselbund entsperren…", lambda: self.einbinden(fragen=True))] if WIN else []), None,
                     ("fach_neu", "Geheimfach anlegen…", lambda: fachdlg.neu(self)), ("fach_weg", "Geheimfach löschen…", lambda: fachdlg.loeschen(self)), None,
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
        self.btn["mehr"] = z.dazu(ttk.Menubutton(z, text="Mehr", menu=self.mehr, direction="below"))
        rahmen = ttk.Frame(f); rahmen.pack(fill="both", expand=True)
        cols = ("name", "ort", "groesse", "zustand", "laufwerk", "bitlocker")
        self.tree = ttk.Treeview(rahmen, columns=cols, show="headings", height=6, selectmode="browse")
        for c, txt, wd in (("name", "Name", 126), ("ort", "Ort", 266), ("groesse", "Größe", 146), ("zustand", "Zustand", 220),
                           ("laufwerk", "Laufwerk" if WIN else "Eingebunden in", 84 if WIN else 280), ("bitlocker", "Schichten", 150)):
            self.tree.heading(c, text=_t(txt), anchor="w")
            self.tree.column(c, width=mass.px(wd), anchor="w")
        if not WIN:
            self.tree.configure(displaycolumns=cols[:-1])        # BitLocker gibt es nur unter Windows
        self.tree.tag_configure("normal", foreground=theme.farbe("mut"))
        B.mit_leiste(self.tree)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._knoepfe())
        self.tree.bind("<Double-1>", lambda e: self.einbinden_oder_oeffnen())
        self.tree.bind("<Button-3>", self._kontext)
        self.leer = ttk.Label(self.tree, justify="center", foreground=theme.farbe("mut"), background=theme.p("feld"), wraplength=520, text=(
            "Noch kein Tropfen-Laufwerk.\n\n„Neu verschlüsseln…“ führt dich durch alles. Eine vorhandene Container-Datei (.tlw) öffnest du mit "
            "„Container-Datei öffnen…“."))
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

    def _bg(self, text: str, work, done=None, danach=None, still: bool = False, abbruch=None):
        """Langsame Arbeit (PowerShell, Schlüsselableitung) im Hintergrund; Fenster bleibt bedienbar.
           danach: wird immer aufgerufen (auch nach einem Fehler), z. B. um die Liste neu einzulesen. still: nichts ins Protokoll (Geheimfach).
           abbruch: threading.Event, das der Knopf „Abbrechen“ neben dem Balken setzt."""
        if self.busy:
            messagebox.showinfo("Bitte warten", "Tropfen ist noch mit dem letzten Schritt beschäftigt.")
            return
        self.busy = True
        self._schritt = ""
        self._knoepfe()
        self.p_txt.configure(text=text)
        self.bar.configure(mode="indeterminate")          # läuft, solange gearbeitet wird
        self.bar.start(15)
        if not still: self._log_bg(text)
        if abbruch is not None:
            self.b_abbruch.configure(command=lambda: (abbruch.set(), self.b_abbruch.state(["disabled"])))
            self.b_abbruch.state(["!disabled"]); self.b_abbruch.pack(side="right", padx=(8, 0), before=self.bar)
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
            self.b_abbruch.pack_forget()
            self.bar.stop()
            self.bar.configure(mode="determinate", value=0)
            self.p_txt.configure(text="")
            if "err" in res:
                if not still: self._log_bg("Fehler: " + str(res["err"]))
                self._log_flush()
                text = fehler_text(res["err"])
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
        """Das gewählte Tropfen-Laufwerk (None: keins oder ein normales Laufwerk, siehe _sel_normal)."""
        s = self.tree.selection()
        return next((e for e in self.v.eintraege if s and str(e.nr) == s[0]), None)

    def _sel_normal(self):
        """Das gewählte Laufwerk des PCs, das noch kein Tropfen-Laufwerk ist (Zeile aus windows.ziele) oder None."""
        s = self.tree.selection()
        return self.normale.get(s[0]) if s else None

    @staticmethod
    def _pfad(e) -> str:
        """Linux: wo das Laufwerk gerade eingehängt ist (sonst leer)."""
        return e.platte.pfad if e.platte is not None else ""

    def _moeglich(self, e) -> dict:
        """Was mit dem gewählten Laufwerk gerade geht (für Knöpfe, „Mehr“ und das Rechtsklick-Menü)."""
        lesbar = e is not None and e.lw is not None
        rechte = e is not None and e.fehler_art == "rechte"      # Linux: Partition, das System fragt beim Entsperren
        z = self._sel_normal() if e is None else None
        return {"ein": (lesbar or rechte) and not e.eingebunden, "aus": e is not None and e.eingebunden,
                "alle_aus": any(x.eingebunden for x in self.v.eintraege), "nur_lesen": lesbar and not e.eingebunden,
                "explorer": e is not None and (bool(e.buchstabe) or bool(e.vordner) or bool(self._pfad(e))) or bool(z and z["lw"]),
                "ordner_fertig": lesbar and bool(e.ordner) and e.lw.kopf.get("ordner_zustand", "fertig") != "fertig",
                "ordner_zurueck": lesbar and bool(e.ordner) and e.lw.kopf.get("ordner_zustand", "fertig") == "fertig",
                "schluessel": lesbar, "bitlocker": lesbar and bool(e.buchstabe) and WIN and not self._bl_darauf(e),
                "pause": lesbar and e.eingebunden and e.lw.wandelt,
                "entfernen": lesbar and e.quelle == "partition" and not e.fach,
                "mit_bund": lesbar and not e.eingebunden and WIN and self.v.auto_hat(e),
                "fach_neu": fachdlg.moeglich(e), "fach_weg": e is not None and e.fach,
                "umbenennen": lesbar and not e.fach, "sichern": lesbar,
                "einspielen": e is not None and not e.eingebunden and (lesbar or e.fehler_art == "kopf"),
                "sichtbar": e is not None and WIN and e.quelle == "partition" and e.fehler_art == "klartext",
                "vergessen": e is not None and e.quelle == "container" and not e.eingebunden and not e.ordner,
                "fehler": e is not None and bool(e.fehler) and not rechte, "protokoll": True}

    def _knoepfe(self):
        e = self._sel()
        geht = self._moeglich(e)
        on = lambda k, c: self.btn[k].state(["!disabled"] if c and not self.busy else ["disabled"])
        for k in ("neu", "hinzu", "neu_laden"):
            on(k, True)
        for k in ("ein", "aus", "explorer", "schluessel", "pause"):
            on(k, geht[k])
        on("mehr", True)
        z = self._sel_normal()
        self.btn["neu"].configure(text=_t("{0} verschlüsseln…").replace("{0}", ziel_name(z)) if z and not z["grund"] else "Neu verschlüsseln…")
        for i, m in enumerate(self.MEHR):
            if m is not None:
                self.mehr.entryconfigure(i, state="normal" if geht[m[0]] and not self.busy else "disabled")
        if e is not None:
            self.btn["pause"].configure(text="Umwandlung fortsetzen" if e.pause.is_set() or (geht["pause"] and e.fehler) else "Umwandlung pausieren")
        if self.tree.get_children():
            self.leer.place_forget()
        else:
            self.leer.place(relx=0.5, rely=0.58, anchor="center")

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
        if self._sel_normal():
            m.add_command(label=self.btn["neu"].cget("text"), command=self.neu_gewaehlt)
        for k, txt, cmd in (("ein", "Entsperren…", self.einbinden), ("aus", "Sperren", self.trennen), ("explorer", "Öffnen", self.explorer),
                            ("schluessel", "Schlüssel…", self.schluessel)):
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
        for e in self.v.eintraege:
            info = e.info or {}
            z = info.get("zustand", "?")
            txt, benannt = _t(ZUSTAND.get(z, z)), False       # benannt: der Fehler steht schon im Zustand
            if e.lw is None and e.fehler and not e.eingebunden:
                benannt = True
                txt = _t({"rechte": "gesperrt", "fehlt": "Achtung: Datei nicht gefunden" if e.quelle == "container" else "Achtung: nicht gefunden",
                          "kopf": "Achtung: Kopf beschädigt", "klartext": "Achtung: schon entschlüsselt (versteckt)"}
                         .get(e.fehler_art, "Achtung: nicht lesbar"))
            elif e.lw is not None and e.lw.offen and e.lw.wandelt:
                txt += f" – {zahl(self._erledigt(e) * 100)} %"
            elif z == "fertig":
                txt = _t("gesperrt" if not e.eingebunden else "Geheimfach offen" if e.fach else "offen, Geheimfach geschützt" if e.lw is not None and e.lw.schutz else
                         "offen, nur lesen" if e.lw is not None and e.lw.nur_lesen else "offen")
            elif not e.eingebunden and z in RUHT:
                txt = _t(RUHT[z])
            if e.fehler and not benannt:
                txt += _t(" – Fehler, siehe unten")
            elif e.lw is not None and z == "fertig" and e.lw.kopf.get("chiffre") not in (CIPHER3, CIPHER6):
                txt += _t(" (älteres Verfahren)")
            ort = e.ordner if e.ordner else e.pfad if e.quelle == "container" or e.pfad else \
                _t("Datenträger {0}, Partition {1}").replace("{0}", str(e.disk)).replace("{1}", str(e.part))
            if e.ordner and e.lw is not None and e.lw.kopf.get("ordner_zustand", "fertig") != "fertig":
                txt = _t("Achtung: Ordner noch nicht fertig gesperrt")
            gr = info.get("groesse") or (e.groesse if e.quelle == "partition" else 0)
            self.tree.insert("", "end", iid=str(e.nr), values=(e.name, ort, self.schutz.groesse_text(e, gr), txt,
                                                            (e.buchstabe + ":") if e.buchstabe else self._pfad(e) or
                                                            (_t("Ordner") if e.vordner else "–"),
                                                            _t(schichten(self._bl_ueber(e), self._bl_darauf(e)))))
        self.normale = {}
        if WIN and self.inv:                                 # darunter alle anderen Laufwerke des PCs, wie bei BitLocker
            from tropfen.laufwerk import windows as W
            for z in W.ziele(self.inv, "umwandeln", self.v.eintraege):
                if z["tropfen"]:
                    continue
                self.normale[z["id"]] = z
                bl = (z["teil"].get("BitLocker") or {}).get("an")
                # Nummer zuerst: Bei zwei gleichen Festplatten ist sie der einzige Unterschied und darf nicht abgeschnitten sein
                ort = _t("Datenträger {0}").replace("{0}", str(z["disk"]["Number"])) + ": " + (z["disk"].get("Name") or "?")
                self.tree.insert("", "end", iid=z["id"], tags=("normal",), values=(
                    z["name"] or "–", ort, groesse(z["groesse"]), _t("mit BitLocker verschlüsselt" if bl else "nicht verschlüsselt"),
                    z["lw"] or "–", "BitLocker" if bl else "–"))
        if sel and self.tree.exists(sel[0]):
            self.tree.selection_set(sel[0])
        self._knoepfe()
        if self.dialog is not None and self.dialog.winfo_exists():
            self.dialog.neu_gelesen()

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
                if e.lw is not None and e.lw.schutz_an and not getattr(e, "_schutz_gesagt", False):
                    e._schutz_gesagt = True
                    messagebox.showwarning("Geheimfach geschützt", _t(
                        "Etwas sollte dorthin geschrieben werden, wo das Geheimfach liegt. Tropfen hat das verhindert. Das Laufwerk „{0}“ nimmt jetzt nichts mehr an, bis "
                        "du es sperrst. Was zuletzt gespeichert wurde, bitte prüfen: Es kann unvollständig sein. Außen ist der Platz knapp, lösche dort etwas.")
                        .replace("{0}", e.name))
                elif e.lw is not None and not e.lw.schutz_an: e._schutz_gesagt = False
                if e.warnung:
                    w, e.warnung = e.warnung, ""
                    messagebox.showwarning("Laufwerke", f"{e.name}: {_t(w)}")
            self._platz_warnen()
            self.schutz.takt()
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
                self.p_txt.configure(text=head.replace("{0}", x.name).replace("{1}", zahl(f * 100)) + rest +
                                     (_t(" – pausiert") if x.pause.is_set() else _t(" – angehalten") if x.fehler else ""))
                self.bar.configure(value=int(f * 1000))
                self._liste_werte()
            elif not self.busy:
                self.bar.configure(value=0)
                self._liste_werte()
        finally:
            if not self._zu:
                self._tick_id = self.w.after(1000, self._tick)

    def _liste_werte(self):
        for e in self.v.eintraege:
            if self.tree.exists(str(e.nr)) and e in self.schutz.belegt:
                neu = self.schutz.groesse_text(e, (e.info or {}).get("groesse") or (e.groesse if e.quelle == "partition" else 0))
                if self.tree.set(str(e.nr), "groesse") != neu: self.tree.set(str(e.nr), "groesse", neu)
            if self.tree.exists(str(e.nr)) and e.lw is not None and e.lw.offen and e.lw.wandelt:
                vals = list(self.tree.item(str(e.nr), "values"))
                vals[3] = _t(ZUSTAND.get(e.lw.kopf["zustand"], "")) + f" – {zahl(self._erledigt(e) * 100)} %"
                self.tree.item(str(e.nr), values=vals)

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
                st = _t("mit Administratorrechten") if self._admin() else _t("ohne Administratorrechte")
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
            if self._sel_normal():
                self.neu_gewaehlt()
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

    def einbinden(self, e=None, hinweis: str = "", nur_lesen: bool = False, fragen: bool = False):
        """fragen: auch dann nach dem Schlüsselbund fragen, wenn dieser PC das Laufwerk von selbst entsperren könnte (Geheimfach)"""
        e = e or self._sel()
        if e is None or e.eingebunden:
            return
        g, schutz, auto = None, None, False
        if not (e.lw and e.lw.offen):                       # schon entsperrt (Schlüssel behalten): nicht fragen
            g = self.v.auto_geheimnis(e) if WIN and not hinweis and not fragen else None
            auto = g is not None
            if g is None:
                g, schutz = self._geheimnis_fragen(e, f"„{e.name}“ entsperren", "", fehler=hinweis, schutz=True)
                if not g:
                    if e.platte is not None:                # Linux: Hilfsprogramm vom ersten Versuch beenden
                        self._bg("Trennen …", lambda: self.v.trennen(e), danach=self._liste)
                    return

        def work():
            if not (e.lw and e.lw.offen) and not (self.v.entsperren if auto else self.v.versuchen)(e, g, schutz):
                return None                                 # falsch: im Hauptthread gleich nochmal fragen
            return self.v.einbinden(e, nur_lesen=nur_lesen)

        def done(l):
            if l is None:
                self.einbinden(e, nur_lesen=nur_lesen, hinweis="Automatisch entsperren hat nicht geklappt – bitte von Hand entsperren." if auto
                               else " ".join(filter(None, (_t("Das war nicht richtig – bitte nochmal."), _t(bremse.satz(bremse.laufwerk(e.uuid)))))))
                return
            if not self._pfad(e):                           # Linux mit pkexec: steht schon im Protokoll
                self._log_bg(f"{e.name}: eingebunden als {l}:" if l else f"{e.name}: Ziel läuft")
                if not l and not WIN:
                    self._linux_befehle(e)
            self.w.after(1500, self.schutz.erinnern)        # Kopf-Sicherung fällig?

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
        e, z = self._sel(), self._sel_normal()
        if z and z["lw"]:
            from tropfen.laufwerk import windows as W
            W.explorer(z["lw"][0])
        elif e and e.vordner and WIN:
            try:
                os.startfile(e.vordner)
            except OSError:
                pass
        elif e and e.buchstabe and WIN:
            from tropfen.laufwerk import windows as W
            W.explorer(e.buchstabe)
        elif e and self._pfad(e):
            if not B.oeffnen(self._pfad(e)):                # kein xdg-open: wenigstens sagen, wo es ist
                messagebox.showinfo("Laufwerke", self._pfad(e))

    def container_oeffnen(self):
        p = filedialog.askopenfilename(title="Tropfen-Container öffnen",
                                       filetypes=[("Tropfen-Laufwerk", "*.tlw"), ("Alle Dateien", "*.*")])
        if p:
            try:
                self.v.container_hinzufuegen(p)
            except Exception as ex:
                messagebox.showerror("Container", klartext(ex))
            self._liste()

    def neu(self, vorwahl=None, ordner: str = ""):
        """Dialog „Neu verschlüsseln“. vorwahl: Laufwerksbuchstabe oder kennung(). Ist er schon offen, bekommt er das neue Ziel – ein zweiter
           Dialog über dem ersten hat früher das falsche Laufwerk stehen lassen."""
        if self.dialog is not None and self.dialog.winfo_exists():
            self.dialog.vorwaehlen(vorwahl, ordner)
        else:
            self.dialog = NeuDialog(self, vorwahl=vorwahl, ordner=ordner)

    def neu_gewaehlt(self):
        z = self._sel_normal()
        self.neu(z and z["ken"])

    # ------------------------------------------------------------------ Aufträge aus dem Explorer
    def _auftrag_pruefen(self):
        """Auftrag vom Explorer-Rechtsklick abholen (auftrag_geben) und wie einen Klick im Fenster ausführen –
           alles Wichtige fragt weiter nach (Passwort, „Trotzdem trennen?“)."""
        a = auftrag_holen()
        if a is None or self.busy:
            if a is not None: auftrag_zurueck(a)            # gerade beschäftigt: beim nächsten Takt nochmal
            return
        art, ziel = a["art"], a.get("ziel", "")
        if art == "alle-sperren":                       # Tropfen selbst wurde gesperrt: still, ohne das Fenster nach vorn zu holen
            self.schutz.alle_sperren("Tropfen wurde gesperrt")
            return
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
                    messagebox.showerror("Container", klartext(ex), parent=self.w); return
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
                messagebox.showerror("Laufwerke", klartext(ex), parent=self.w); return
            self._liste()
            if art == "ordner":
                if e is not None:
                    self._waehlen(e)
                    messagebox.showinfo("Laufwerke", _t("{0} ist schon ein Tropfen-Ordner.").replace("{0}", ziel), parent=self.w)
                    return
                self.neu(ordner=ziel)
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
        if self.tree.exists(str(e.nr)):
            self.tree.selection_set(str(e.nr)); self.tree.see(str(e.nr))
            self._knoepfe()

    def _nach_vorn(self):
        self._ende = None                               # war das Fenster schon zu, geht es wieder auf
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
                if not self.v.versuchen(e, g):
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

    def _geheimnis_fragen(self, e, titel: str, text: str = "", fehler: str = "", fmt: int = 0, schutz: bool = False):
        """(3.9.7) Fragt je nach Format nach Schlüsselbund/512-Zeichen-Schlüssel oder (alte Laufwerke) Passwort. schutz: auch nach dem Schlüsselbund
           eines Geheimfachs, das geschützt werden soll – dann kommt (Geheimnis, Schlüsselbund oder None) zurück."""
        fmt = fmt or self._fmt(e)
        if fmt == 2:
            text = (text + "\n" if text else "") + _t(
                "Den Schlüsselbund wählen, mit dem das Laufwerk angelegt wurde (Master S1, S2, S3 und Zusatzschlüssel "
                "– alle vier gehören dazu). Oder unten den Wiederherstellungsschlüssel (512 Zeichen) laden.")
        else:
            text = (text + "\n" if text else "") + _t("Altes Laufwerk (eine Schicht): Passwort oder Wiederherstellungsschlüssel.")
        d = EntsperrDialog(self.w, titel, text, fmt, fehler, schutz=schutz and fmt == 2)
        d.warten()
        return (d.res, d.res_schutz) if schutz else d.res

    def kopf_sichern(self, e=None):
        e = e or self._sel()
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
                f.write(self.v.kopf_sicherung(e))
        except (OSError, ValueError) as ex:
            messagebox.showerror("Kopf sichern", klartext(ex))
            return
        from tropfen.gui import lwschutz
        lwschutz.gesichert((e.aussen or e.lw).kopf)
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
            messagebox.showerror("Kopf-Sicherung einspielen", klartext(ex))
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
        self._bg("Kopf-Sicherung wird geprüft …", lambda: self.v.kopf_wiederherstellen(e, blob, g),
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
            if not self.v.versuchen(e, g):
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
        if not B.oeffnen(p): messagebox.showinfo("Protokoll", p)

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
            messagebox.showerror("BitLocker", klartext(ex))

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
            self.v.zusperren(e)
            try:
                self._liste()
            except tk.TclError:                             # Fenster wird gerade geschlossen
                pass

    def _zumachen(self):
        """Fenster schließen, ohne dass danach noch ein geplanter Aufruf ins Leere läuft. Hält Windows noch eine schon gesperrte Platte fest,
           bleibt Tropfen dafür höchstens 10 Minuten unsichtbar an: Verschwände sie einfach, hingen die Datenträger-Befehle von Windows."""
        lage = mass.merken(self.w)
        if lage:
            from tropfen.gui import lwschutz
            lwschutz.merken(lw_geometry=lage)
        if self.v.ruhend and self._ende is None:
            self._ende = time.monotonic() + 600
            self.w.withdraw()
            self._log_bg("Fenster „Laufwerke“ zu. Tropfen läuft noch kurz weiter, bis Windows die gesperrte Platte loslässt")
        if self._ende is not None and self.v.ruhend and time.monotonic() < self._ende:
            self.w.after(1000, lambda: self._ende is not None and self._zumachen())
            return
        self.ueberall.ende()
        self.v.ende()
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

    def _einrichten(self, text: str, work, ab, opts: dict, fertig=None, sonst=None):
        """Neues Tropfen-Laufwerk im Hintergrund anlegen: work() → Eintrag (None: noch nicht angefangen, dann sonst()). ab: was mit dem
           Wiederherstellungsschlüssel passiert. Wurde nichts verschlüsselt, verschwindet er wieder. Ging erst danach etwas schief, gibt es
           das Laufwerk schon: dann bekommt man ihn trotzdem."""
        def lauf():
            try:
                return work(), None
            except Exception as ex:
                if type(ex).__name__ in ("Angefangen", "OrdnerRest"):
                    return ex.eintrag, ex
                ab.zurueck()
                raise

        def done(r):
            e, ex = r
            if e is None:
                if sonst: self.w.after(50, sonst)
                return
            if ex is not None:
                self._log_bg("Fehler: " + str(ex))
                messagebox.showwarning("Laufwerke", fehler_text(ex), parent=self.w)
            self._nach_anlegen(e, ab, opts)
            if fertig: fertig(e)
        self._bg(text, lauf, done, danach=self._liste)

    def _nach_anlegen(self, e, ab, opts: dict):
        """Nach dem Anlegen: sagen, wo der Wiederherstellungsschlüssel liegt (oder ihn zeigen), Optionen ausführen, Liste neu."""
        v = self.v
        if ab.text:
            wh_zeigen(self.w, e.name, ab.text, e.buchstabe, ab.pfad if ab.da else "")
        else:
            messagebox.showinfo("Schlüsselbund", _t(
                "„{0}“ ist eingerichtet – ohne Wiederherstellungsschlüssel. Es geht nur mit diesem Schlüsselbund auf: "
                "ihn gut aufheben (z. B. im Hauptfenster gespeichert und als Datei auf einem USB-Stick).")
                .replace("{0}", e.name))
        if opts.get("auto") and WIN and e.lw is not None and e.lw.offen:
            try:
                v.auto_an(e)
            except Exception as ex:
                messagebox.showwarning("Automatisch entsperren", klartext(ex))
        if opts.get("bl") and e.buchstabe:
            from tropfen.laufwerk import windows as W
            try:
                W.bitlocker_assistent(e.buchstabe)
            except Exception as ex:
                messagebox.showwarning("BitLocker", klartext(ex))
        if not WIN and e.ziel is not None:                  # nur ohne pkexec
            self._linux_befehle(e)
        self.aktualisieren()
        self.w.after(1500, self.schutz.erinnern)            # Kopf-Sicherung anbieten

    def _ordner_anlegen(self, ordner: str, name: str, bund: dict, groesse: int, ab, opts: dict, ueberschreiben: bool = False, zusatz: bool = False):
        """(3.9.7) Ordner wie BitLocker verschlüsseln (Hintergrund). Auf Wunsch danach den freien Platz überschreiben (cipher /w, eigener
           Hintergrund-Thread)."""
        def fertig(_e):
            if ueberschreiben and WIN:
                from tropfen.laufwerk import windows as W
                threading.Thread(target=W.freien_platz_ueberschreiben, args=(ordner, self._log_bg),
                                 name="tropfen-cipher", daemon=True).start()
        self._einrichten(self._passwort_folgt("Ordner wird verschlüsselt …"), lambda: self.v.ordner_verschluesseln(
            ordner, name, bund, groesse, ab.mit_wh, fortschritt=self._schritt_bg, sichern=ab.sichern, zusatz=zusatz)[0], ab, opts, fertig)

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
            if g is not None and not self.v.versuchen(e, g):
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
            if g is not None and not self.v.versuchen(e, g):
                raise PermissionError(self._falsch_text(e))
            self.v.ordner_zurueck(e, self._schritt_bg)
        self._bg(self._passwort_folgt("Ordnerschutz wird entfernt …"), work, lambda _r: self._liste(), danach=self._liste)

    def _umwandeln(self, ken: dict, name: str, bund: dict, ab, lw: str, opts: dict, erzwingen: bool = False, gruendlich: bool = False, zusatz: bool = False):
        """(3.9.7) Ohne Datenverlust umwandeln (ken: genau dieses Laufwerk, windows.kennung). Lässt es sich nicht sperren (offene Fenster oder
           Programme), wird gezeigt, was es offen hält, und gefragt: Explorer-Fenster schließen, nochmal, oder wie chkdsk /X übernehmen."""
        v, benutzt = self.v, []

        def work():
            from tropfen.laufwerk import windows as W
            try:
                return v.umwandeln(ken, name, bund, fortschritt=self._schritt_bg, mit_wh=ab.mit_wh, erzwingen=erzwingen, gruendlich=gruendlich,
                                   sichern=ab.sichern, zusatz=zusatz)[0]
            except W.LaufwerkBenutzt as ex:
                ziel = lw or ex.pfad
                try:
                    wer = W.wer_benutzt(ziel) if ziel else []
                except Exception as ex2:
                    self._log_bg(f"Wer benutzt {ziel.rstrip(':')}? – {ex2}")
                    wer = []
                benutzt.extend((str(ex), wer, ziel))
                return None

        def fragen():
            meldung, wer, ziel = benutzt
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
                self.w.after(300, lambda: self._umwandeln(ken, name, bund, ab, lw, opts, erzwingen=(wahl == "erzwingen"), gruendlich=gruendlich, zusatz=zusatz))
            else:                                         # abgebrochen: das Laufwerk ist wieder genau wie vorher
                self.w.after(300, lambda: self._bg("Laufwerk bleibt, wie es war …", lambda: v.umwandeln_absagen(ken)))

        self._einrichten("Laufwerk wird ohne Datenverlust verschlüsselt …", work, ab, opts, sonst=fragen)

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


def fehler_text(ex) -> str:
    """Fehler für ein Meldungsfenster, bei Ordnern mit den betroffenen Dateien (ordner.OrdnerFehler.liste)."""
    liste = getattr(ex, "liste", None)
    return _t(str(ex)) + ("\n\n" + "\n".join("• " + str(x) for x in liste[:20]) + ("\n…" if len(liste) > 20 else "") if liste else "")


def festgehalten(ex) -> str:
    """Sperren ging nicht, weil Windows die Platte festhält: verständlich sagen, was jetzt hilft."""
    s = klartext(ex)
    if "lässt die Tropfen-Platte nicht los" not in str(ex):
        return s
    return (_t("Windows hält die Tropfen-Platte noch fest. Sie bleibt deshalb eingebunden – so geht nichts verloren.")
            + "\n\n" + _t("Bitte Programme und Explorer-Fenster auf dem Laufwerk schließen und nochmal „Sperren“ "
                           "drücken. Hilft das nicht: Windows neu starten.") + "\n\n(" + s + ")")


def befehle_zeigen(parent, titel: str, text: str):
    """Befehle zum Abtippen/Kopieren zeigen (Linux: open-iscsi)."""
    d, f = B.fenster(parent, titel, 860)
    B.text(f, "Unter Linux stellt Tropfen die entschlüsselte Platte nur bereit (iSCSI, nur auf diesem PC). Einbinden geht mit open-iscsi – diese "
              "Befehle als root ausführen. Das Passwort darin gilt nur, solange die Platte läuft.").pack(fill="x", pady=(0, 8))
    t = tk.Text(f, height=min(16, text.count("\n") + 2), width=80, wrap="none", font=theme.schrift("mono"))
    quer = ttk.Scrollbar(f, orient="horizontal", command=t.xview)      # lange Befehle seitlich lesen
    t.configure(xscrollcommand=quer.set)
    t.insert("1.0", text)
    t.configure(state="disabled")
    t.pack(fill="both", expand=True)
    quer.pack(fill="x")

    def kopieren():
        if not B.kopieren(d, text): messagebox.showwarning("Laufwerke", B.KOPIEREN_GEHT_NICHT, parent=d)
    B.knopfzeile(f, ("Kopieren", kopieren, "haupt"), ("Schließen", d.destroy, "rechts"))
    return d


class Eingabe(B.Fenster):
    """Kleiner Dialog für Passwort/Schlüssel (verdeckt). fehler: rote Zeile darüber (z. B. „falsches Passwort“)."""

    def __init__(self, parent, titel, text, geheim=False, fehler=""):
        super().__init__(parent, titel, 460, spaeter=True)
        self.res, f = None, self.innen
        if fehler:
            B.text(f, fehler, "err").pack(fill="x", pady=(0, 6))
        B.text(f, text).pack(fill="x", pady=(0, 6))
        self.var = tk.StringVar()
        ent = ttk.Entry(f, textvariable=self.var, show="•" if geheim else "", width=44)
        ent.pack(fill="x")
        if geheim:
            self.sichtbar = tk.BooleanVar(value=False)
            ttk.Checkbutton(f, text="Zeichen anzeigen", variable=self.sichtbar,
                            command=lambda: ent.configure(show="" if self.sichtbar.get() else "•")).pack(anchor="w", pady=(4, 0))
        B.knopfzeile(f, ("Abbrechen", self.destroy, "rechts"), ("OK", self._ok, "haupt"))
        self.bind("<Return>", lambda e: self._ok())
        self.modal(ent)

    def _ok(self):
        self.res = self.var.get()
        self.destroy()

    @classmethod
    def fragen(cls, parent, titel, text, geheim=False, fehler=""):
        d = cls(parent, titel, text, geheim, fehler)
        d.warten()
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
        z = B.Fluss(self); z.pack(fill="x")
        z.dazu(ttk.Label(z, text=_t("Schlüsselbund:"), width=16), mit=True)
        self.cb = cb = z.dazu(ttk.Combobox(z, textvariable=self.wahl, values=werte, state="readonly", width=30), links=0)
        z.dazu(ttk.Button(z, text=_t("Aus Datei…"), command=self._datei))
        self.auf = None
        if self.gesperrt:                                 # (3.9.7) gespeicherte Schlüsselbunde sind mit einem Passwort verschlüsselt
            self.auf = z.dazu(ttk.Button(z, text=_t("Gespeicherte entsperren…"), command=self._entsperren))
        self._zeile = z
        self.vars = [tk.StringVar() for _ in range(4)]
        self.felder = [B.feldzeile(self, _t(lab), self.vars[i], 40, 16, geheim=True, pady=(3, 0))[1]
                       for i, lab in enumerate(("Master S1:", "Master S2:", "Master S3:", "Zusatzschlüssel:"))]
        self.zeigen = tk.BooleanVar(value=False)
        ttk.Checkbutton(self, text=_t("Zeichen anzeigen"), variable=self.zeigen,
                        command=lambda: [e.configure(show="" if self.zeigen.get() else "•") for e in self.felder]).pack(anchor="w", pady=(4, 0))
        self._info = tk.StringVar(value="")
        self.info = B.meldung(self, self._info, pady=(2, 0))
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
        return [Text(n, n) for n in self.liste] + ([_t(self.AUTO)] if self.auto else []) + [_t(self.VON_HAND)]

    def _entsperren(self):
        """Dasselbe Fenster wie im Hauptprogramm: Passwort, Sicherheitsschlüssel, Windows Hello oder Wiederherstellungsschlüssel"""
        from tropfen.gui.tresordlg import OeffnenDialog

        def danach():
            if self.winfo_exists():
                self.cb.configure(values=self._laden()); self._zeile.weg(self.auf)
        d = OeffnenDialog(self.winfo_toplevel(), None, danach)
        d.win.transient(self.winfo_toplevel())
        try: d.win.grab_set()                             # darunter liegt schon ein Fenster, das alle Eingaben für sich hat
        except tk.TclError: pass
        d.win.wait_window()
        try: self.winfo_toplevel().grab_set()
        except tk.TclError: pass

    def _bestaetigt(self, warn) -> bool:
        """(Grok C-30) Prüfsumme/Prüfwert passen nicht: nur nach „Ja“ benutzen – ein Laufwerk mit veränderten Schlüsseln
           ginge später mit dem echten Schlüsselbund nicht mehr auf. Nein = Felder leer, Hinweis bleibt stehen."""
        if not warn: return True
        if messagebox.askyesno(_t("Schlüsselbund laden"), _t(warn) + "\n\n" + _t("Trotzdem übernehmen? (Nein = nichts ändern)"),
                               parent=self.winfo_toplevel()):
            return True
        self._setzen({})
        self._sagen(_t("Schlüsselbund nicht übernommen (Prüfsumme passt nicht).") + " " + _t(warn).replace("\n", " "))
        return False

    def _sagen(self, text: str, rolle: str = "err"):
        self.info.configure(foreground=theme.farbe(rolle)); self._info.set(text)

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
                self._sagen(_t("Schlüsselbund nicht lesbar: {0}").replace("{0}", klartext(ex)))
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
            messagebox.showerror(_t("Schlüsselbund laden"), klartext(ex), parent=self)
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
            self._info.set("")
            return
        try:
            b = self.bits()
        except Exception:
            b = 0.0
        if b < MIN_BITS_LAUFWERK:
            self._sagen(_t("≈{0} Bit – zu schwach für ein Laufwerk (mindestens {1} Bit; der öffentliche Standard-Schlüsselbund zählt nicht).")
                        .replace("{0}", f"{b:.0f}").replace("{1}", str(MIN_BITS_LAUFWERK)))
        else:
            self._sagen(_t("≈{0} Bit – alle vier Teile zusammen.").replace("{0}", f"{b:.0f}"), "ok")

    def bund(self) -> dict:
        from tropfen.core.keys import parse_extra
        m1, m2, m3, ex = (v.get() for v in self.vars)
        if not (m1.strip() and m2.strip() and m3.strip()):
            raise ValueError(_t("Bitte Master S1, Master S2 und Master S3 angeben – alle drei werden gebraucht."))
        extra = parse_extra(ex)                       # ValueError mit Text, z. B. falsche hex:-Länge
        name = self.wahl.get() if self.wahl.get() in self.liste else ("automatisch" if self.auto and self.wahl.get() == _t(self.AUTO) else "")
        return {"s1_master": m1, "s2_master": m2, "s3_master": m3, "extra": extra, "extra_text": ex, "name": name}


class EntsperrDialog(B.Fenster):
    """(3.9.7) Entsperren: ab Format 2 mit dem Schlüsselbund ODER dem Wiederherstellungsschlüssel (512 Zeichen, Datei oder
       einfügen); Format 1 (alte Laufwerke) mit Passwort oder 48 Ziffern. res: dict (Schlüsselbund) oder Text."""

    def __init__(self, parent, titel: str, text: str, fmt: int = 2, fehler: str = "", schutz: bool = False):
        """schutz: Haken „Geheimfach schützen“ mit einem zweiten Schlüsselbund zeigen (res_schutz)"""
        super().__init__(parent, _t(titel), 620, spaeter=True, rollen=True, app=parent)
        self.res, self.res_schutz, self.fmt, f, fokus = None, None, fmt, self.innen, None
        self.mit_schutz = tk.BooleanVar(value=False)
        if fehler:
            B.text(f, _t(fehler), "err").pack(fill="x", pady=(0, 6))
        if text:
            B.text(f, _t(text)).pack(fill="x", pady=(0, 8))
        if fmt == 2:
            self.bw = BundWahl(f)
            self.bw.pack(fill="x")
            ttk.Separator(f).pack(fill="x", pady=12)
            zl = B.Fluss(f)
            zl.pack(fill="x")
            zl.dazu(ttk.Label(zl, text=_t("Oder mit dem Wiederherstellungsschlüssel (512 Zeichen):")))
            zl.dazu(ttk.Button(zl, text=_t("Aus Datei…"), command=self._wh_datei))
            zl.dazu(ttk.Button(zl, text=_t("Aus Foto oder Scan…"), command=self._wh_bild))
            self.wh = tk.Text(f, height=4, width=50, wrap="char", font=theme.schrift("mono"))
            self.wh.pack(fill="x", pady=(4, 0))
            if schutz:
                ttk.Checkbutton(f, text=_t("Ein Geheimfach in diesem Laufwerk schützen"), variable=self.mit_schutz,
                                command=self._schutz_um).pack(anchor="w", pady=(12, 0))
                self.s_rahmen = ttk.Frame(f); self.s_rahmen.pack(fill="x")
                self.bw2 = None
        else:
            self.pw = tk.StringVar()
            B.text(f, _t("Passwort – oder den Wiederherstellungsschlüssel (48 Ziffern):")).pack(fill="x")
            fokus = ttk.Entry(f, textvariable=self.pw, show="•", width=48)
            fokus.pack(fill="x", pady=4)
            self.bind("<Return>", lambda _e: self._ok())
        B.knopfzeile(f, ("Abbrechen", self.destroy, "rechts"), ("Entsperren", self._ok, "haupt"))
        self.modal(fokus)

    def _schutz_um(self):
        for w in self.s_rahmen.winfo_children(): w.destroy()
        self.bw2 = None
        if self.mit_schutz.get():
            B.text(self.s_rahmen, _t("Nur nötig, wenn du in diesem Laufwerk ein Geheimfach angelegt hast und jetzt außen etwas speichern willst. Oben steht der "
                                         "Schlüsselbund für außen, hier der des Geheimfachs. Tropfen lässt dann nichts dorthin schreiben, wo es liegt.")).pack(fill="x", pady=(4, 4))
            self.bw2 = BundWahl(self.s_rahmen); self.bw2.pack(fill="x")
        B.leer(self.s_rahmen); B.anpassen(self)

    def _wh_bild(self):
        """(3.9.7) Foto oder Scan der gedruckten Notfallkarte"""
        from tropfen.gui.tresordlg import wieder_bild
        from tropfen.laufwerk import kopf as K
        k = wieder_bild(self)
        if k: self.wh.delete("1.0", "end"); self.wh.insert("1.0", K.wh2_lesen(k) or k)

    def _wh_datei(self):
        p = filedialog.askopenfilename(parent=self, title=_t("Wiederherstellungsschlüssel laden"),
                                       filetypes=[(_t("Textdatei"), "*.txt"), (_t("Alle Dateien"), "*.*")])
        if not p:
            return
        try:
            with open(p, encoding="utf-8") as fh:
                text = fh.read(1 << 16)
        except (OSError, UnicodeDecodeError) as ex:
            messagebox.showerror(_t("Wiederherstellungsschlüssel"), klartext(ex), parent=self)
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
        if self.mit_schutz.get() and self.bw2 is not None:
            try:
                self.res_schutz = self.bw2.bund()
            except ValueError as ex:
                messagebox.showerror(_t("Schlüsselbund"), _t("Für das Geheimfach:") + " " + _t(klartext(ex)), parent=self)
                return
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
                    messagebox.showerror(_t("Schlüsselbund"), klartext(ex), parent=self)
                    return
        else:
            self.res = self.pw.get() or None
        self.destroy()

    @classmethod
    def fragen(cls, parent, titel: str, text: str, fmt: int = 2, fehler: str = ""):
        d = cls(parent, titel, text, fmt, fehler)
        d.warten()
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
    d = B.Fenster(parent, _t("Laufwerk wird benutzt"), 660, spaeter=True)
    res, f = {"r": None}, d.innen
    B.text(f, _t(meldung)).pack(fill="x")
    if wer:
        B.text(f, _t("Das hält {0} gerade offen:").replace("{0}", laufwerk), art="fett").pack(fill="x", pady=(10, 2))
        for z in wer_zeilen(wer):
            B.text(f, "•  " + z).pack(fill="x")
    else:
        B.text(f, _t("Tropfen findet kein Programm, das dort etwas offen hat. Dann ist es meist Windows selbst: eine virtuelle Maschine (WSL, "
                     "Docker, Hyper-V) mit Dateien oder einem freigegebenen Ordner auf diesem Laufwerk, der Virenscanner oder die "
                     "Windows-Suche.")).pack(fill="x", pady=(10, 0))
    B.text(f, _t("„Trotzdem übernehmen“ macht es wie chkdsk /X: Windows meldet das Laufwerk kurz ab, dann sperrt Tropfen es für sich. "
                 "Programme, die dort gerade Dateien offen haben, verlieren dabei ungespeicherte Änderungen. Danach ist das "
                 "Laufwerk sofort wieder da (über Tropfen)."), "warn").pack(fill="x", pady=(10, 0))

    def wahl(r):
        res["r"] = r
        d.destroy()
    B.knopfzeile(f, *([(_t("Explorer-Fenster schließen und nochmal"), lambda: wahl("schliessen"), "haupt")] if any(x.get("art") == "explorer" for x in wer) else []),
                 (_t("Nochmal versuchen"), lambda: wahl("nochmal")), (_t("Trotzdem übernehmen"), lambda: wahl("erzwingen")),
                 (_t("Abbrechen"), d.destroy, "rechts"))
    d.modal()
    d.warten()
    return res["r"]


def wh_zeigen(parent, name: str, wh: str, buchstabe: str = "", datei: str = ""):
    """Zum Schluss: wo der Wiederherstellungsschlüssel liegt (datei) – oder, wenn er noch nirgends liegt, der Schlüssel selbst. Dann geht das
       Fenster erst zu, wenn er gesichert ist (wie bei BitLocker). buchstabe: Laufwerk, das er öffnet – dorthin darf er nicht."""
    d = B.Fenster(parent, "Wiederherstellungsschlüssel gespeichert" if datei else "Wiederherstellungsschlüssel – unbedingt sichern", 680, spaeter=True, geheim=True)
    f = d.innen
    lang = len("".join(wh.split())) > 60                # (3.9.7) 512 Zeichen aus allen Tropfen-Alphabeten
    B.text(f, f"„{name}“ ist fertig eingerichtet" if datei else f"Wiederherstellungsschlüssel für „{name}“", art="gross").pack(fill="x", pady=(0, 6))
    B.text(f, _t(
        "Geht dein Schlüsselbund verloren, kommst du nur mit dieser Datei wieder an deine Daten. Hebe sie am besten doppelt auf, zum Beispiel "
        "auf einem USB-Stick, der nicht beim PC liegt." if datei else
        "Mit diesem Schlüssel kommst du an deine Daten, wenn der Schlüsselbund verloren geht. Ohne Schlüsselbund UND ohne diesen Schlüssel sind "
        "die Daten für immer weg – auch Tropfen kann dann nicht helfen. Speichere ihn als Datei, am besten auf einem USB-Stick, der nicht "
        "beim PC liegt." if lang else
        "Mit diesem Schlüssel kommst du an deine Daten, wenn du das Passwort vergisst. Ohne Passwort UND ohne diesen Schlüssel sind die Daten "
        "für immer weg – auch Tropfen kann dann nicht helfen. Aufschreiben, ausdrucken oder als Datei woanders speichern (nicht auf dem "
        "verschlüsselten Laufwerk).")).pack(fill="x")
    if datei:
        ort = tk.StringVar(d, value=datei)
        e = ttk.Entry(f, textvariable=ort, state="readonly")
    elif lang:
        e = tk.Text(f, font=theme.schrift("mono"), width=50, height=9, wrap="char")
        e.insert("1.0", wh)
        e.configure(state="disabled")
    else:
        e = ttk.Entry(f, font=theme.schrift("gross"), width=50, justify="center")
        e.insert(0, wh)
        e.configure(state="readonly")
    e.pack(fill="x", pady=(10, 0))
    gesagt = tk.StringVar(d)

    def kopieren():
        from tropfen.gui import ablage
        gesagt.set(_t("Kopiert.") + " " + _t(ablage.satz()) if B.kopieren(d, wh, geheim=True) else _t(B.KOPIEREN_GEHT_NICHT))

    def speichern():
        p = filedialog.asksaveasfilename(parent=d, title="Wiederherstellungsschlüssel speichern", defaultextension=".txt",
                                         initialfile=A.datei_name(name), confirmoverwrite=False)
        if not p:
            return
        fehler, _hinweis = A.pruefen(os.path.abspath(p), {buchstabe.upper()} if buchstabe else ())
        if not fehler:
            try:
                if lang:
                    A.schreiben(p, name, "", wh)
                else:
                    with open(p, "x", encoding="utf-8") as fh:
                        fh.write(f"Tropfen-Laufwerk: {name}\nWiederherstellungsschlüssel:\n{wh}\n\nBeim Entsperren statt des Passworts eingeben.\n")
            except OSError as ex:
                fehler = klartext(ex)
        if fehler:
            messagebox.showerror("Wiederherstellungsschlüssel", fehler, parent=d)
            return
        gesagt.set(_t("Gespeichert: {0}").replace("{0}", p))
        ok.set(True)
        fertig.state(["!disabled"])
    def karte():                                          # (3.9.7) auf Papier, mit QR-Codes zum Abfotografieren
        from tropfen.app.notfallkarte import wieder_karte
        from tropfen.gui.kartendlg import drucken
        drucken(d, [wieder_karte(wh, name)])
        gesagt.set(_t("Hebe die Karte gut auf – am besten nicht beim PC."))
    ok = tk.BooleanVar(d, value=bool(datei))
    if datei:
        B.knopfzeile(f, ("Ordner öffnen", lambda: B.oeffnen(os.path.dirname(datei), d)), ("Noch woanders speichern…", speichern),
                     *([("Notfallkarte drucken…", karte)] if lang else []), ("Schlüssel kopieren", kopieren), pady=(8, 0))
    else:
        B.knopfzeile(f, ("Als Datei speichern…", speichern, "haupt"), *([("Notfallkarte drucken…", karte)] if lang else []), ("Kopieren", kopieren), pady=(8, 0))
    B.meldung(f, gesagt, "ok", pady=(6, 0))
    if not datei:
        ttk.Checkbutton(f, text="Ich habe den Wiederherstellungsschlüssel sicher aufgehoben", variable=ok,
                        command=lambda: fertig.state(["!disabled"] if ok.get() else ["disabled"])).pack(anchor="w", pady=(12, 0))
    fertig = B.knopfzeile(f, ("Fertig", d.destroy, "rechts"), pady=(4, 0))["Fertig"]
    fertig.state(["!disabled"] if ok.get() else ["disabled"])
    d.protocol("WM_DELETE_WINDOW", lambda: d.destroy() if ok.get() else messagebox.showinfo(
        "Wiederherstellungsschlüssel", "Bitte erst sichern und das Häkchen setzen.", parent=d))
    d.modal()
    d.warten()


class WhWahl(ttk.Frame):
    """(3.9.7) Wohin mit dem Wiederherstellungsschlüssel: als Datei an einen frei wählbaren Ort, nur anzeigen, oder keiner. name: Variable mit
       dem Namen des Laufwerks, tabu() → (Buchstaben, Ordner), die gerade verschlüsselt werden, keiner=False: einer muss sein."""

    def __init__(self, parent, name, inv=None, tabu=None, keiner: bool = True, vorgabe: str = "datei"):
        super().__init__(parent)
        self.name, self.tabu, self.orte = name, tabu or (lambda: ((), "")), A.orte(inv)
        self.art, self.pfad, self._eigen = tk.StringVar(self, value=vorgabe), tk.StringVar(self), ""

        def wahl(wert, text, **kw):
            ttk.Radiobutton(self, text=text, value=wert, variable=self.art, command=self._pruefen).pack(anchor="w", **kw)
        wahl("datei", "Als Datei speichern (empfohlen)" if vorgabe == "datei" else "Als Datei speichern")
        z = B.Fluss(self)
        z.pack(fill="x", padx=(mass.px(22), 0), pady=(3, 0))
        self.feld = z.dazu(ttk.Combobox(z, textvariable=self.pfad, width=52), dehnen=True)
        self.knopf = z.dazu(ttk.Button(z, text="Anderer Ort…", command=self._waehlen))
        self._info = tk.StringVar(self)
        h = ttk.Frame(self)
        h.pack(fill="x", padx=(mass.px(22), 0))
        self.info = B.meldung(h, self._info, pady=(3, 0))
        wahl("zeigen", "Nur anzeigen, ich hebe ihn selbst auf", pady=(6, 0))
        if keiner:
            wahl("keiner", "Keinen – dann gibt es nur den Schlüsselbund")
        self.vorschlagen()
        name.trace_add("write", lambda *_a: self.winfo_exists() and self.vorschlagen())
        self.pfad.trace_add("write", lambda *_a: self._pruefen())

    def vorschlagen(self):
        """Neuer Name oder neues Ziel: Vorschläge neu machen. Einen selbst gewählten Ort lässt das in Ruhe."""
        gehen = [p for p in (A.vorschlag(o, self.name.get()) for o in self.orte) if not A.pruefen(p, *self.tabu())[0]]
        self.feld.configure(values=[Text(p, p) for p in gehen])
        if self.pfad.get() == self._eigen:
            self._eigen = gehen[0] if gehen else ""
            roh(self.pfad, self._eigen)
        self._pruefen()

    def _waehlen(self):
        alt = self.pfad.get()
        p = filedialog.asksaveasfilename(parent=self, title="Wo soll der Wiederherstellungsschlüssel hin?", defaultextension=".txt",
                                         initialdir=os.path.dirname(alt) or None, initialfile=os.path.basename(alt) or A.datei_name(self.name.get()),
                                         filetypes=[("Textdatei", "*.txt")], confirmoverwrite=False)
        if p:
            self.art.set("datei")
            roh(self.pfad, os.path.normpath(p))

    def _pruefen(self) -> str:
        an = self.art.get() == "datei"
        for w in (self.feld, self.knopf):
            w.state(["!disabled"] if an else ["disabled"])
        fehler, hinweis = A.pruefen(self.pfad.get(), *self.tabu()) if an else ("", "")
        self.info.configure(foreground=theme.farbe("err" if fehler else "warn"))
        self._info.set(fehler or hinweis)
        return fehler

    def ablage(self, was: str = ""):
        """→ ablage.Ablage oder ValueError mit verständlichem Grund. was: eine Zeile für die Datei (welches Laufwerk)."""
        fehler = self._pruefen()
        if fehler:
            raise ValueError(fehler)
        return A.Ablage(self.art.get(), self.pfad.get().strip(), self.name.get().strip() or "Tropfen", was)


FS_TEXT = {"NTFS": "NTFS – für Windows, am besten", "exFAT": "exFAT – auch für Linux, und für ein Geheimfach"} if WIN else \
          {"ext4": "ext4 – für Linux, am besten", "NTFS": "NTFS – Linux und Windows", "exFAT": "exFAT – Linux und Windows, und für ein Geheimfach"}


class NeuDialog(B.Fenster):
    ARTEN = (("umwandeln", "Laufwerk verschlüsseln", "Alle Daten bleiben erhalten – wie bei BitLocker."),
             ("ordner", "Ordner verschlüsseln", "Er bleibt an seinem Platz; gesperrt ist er leer."),
             ("container", "Container-Datei anlegen", "Eine Datei, die wie ein USB-Stick funktioniert. Geht auch auf C: und mit BitLocker." if WIN else
                                                      "Eine Datei, die wie ein USB-Stick funktioniert."),
             ("partition", "Partition neu einrichten", "ALLES darauf wird gelöscht."),
             ("datentraeger", "Ganzen Datenträger neu einrichten", "Zum Beispiel einen USB-Stick. ALLES darauf wird gelöscht."))
    LAUFWERK = ("umwandeln", "partition", "datentraeger")           # hier wird in der Liste gewählt
    SPALTEN = (("lw", "Laufwerk", 84), ("name", "Name", 96), ("groesse", "Größe", 72), ("belegt", "Belegt", 72), ("platte", "Festplatte", 176),
               ("nr", "Datenträger", 108), ("geht", "Geht das?", 142))

    def __init__(self, app: Fenster, vorwahl=None, ordner: str = ""):
        """vorwahl: Laufwerksbuchstabe (Rechtsklick im Explorer) oder windows.kennung() (Liste im Fenster). ordner: Rechtsklick auf einen Ordner."""
        super().__init__(app.w, "Neu verschlüsseln", 820, spaeter=True, rollen=True, app=app.w)
        self.app = app
        self.art = tk.StringVar(value="umwandeln" if WIN else "container")
        self.zeilen = {}                                 # Liste „Wo?“: iid → Ziel (windows.ziele)
        self.ziel = None                                 # das gewählte Ziel, nur wenn es wirklich geht
        self.gemerkt = {}                                # gewählte Kennung, getrennt für Laufwerke und ganze Datenträger
        self.fehlt = ""                                  # Buchstabe aus dem Explorer, den es in der Liste nicht gibt
        self._schaetzung = {}                            # (Zeile, Art, Zusatz) → Schätzung (dienst.dauer_schaetzen), None = misst gerade
        self._zustand = {}                               # Datenträger → Zustand (gesundheit.lesen), None = liest gerade
        f = self.innen
        k = B.karte(f, "Was?")
        for nr, titel, erkl in self.ARTEN:
            if not WIN and nr not in ("container", "ordner"):          # ganze Laufwerke umwandeln geht nur mit Windows/NTFS
                continue
            z = B.Fluss(k); z.pack(fill="x")
            z.dazu(ttk.Radiobutton(z, text=titel, value=nr, variable=self.art, command=self._ziele))
            z.dazu(ttk.Label(z, text=erkl, foreground=theme.farbe("mut")), links=4)
        k = B.karte(f, "Wo?")
        lf = self.l_frame = ttk.Frame(k)
        self.liste = ttk.Treeview(lf, columns=[c for c, _t_, _b in self.SPALTEN], show="headings", height=4, selectmode="browse")
        for c, titel, breite in self.SPALTEN:
            self.liste.heading(c, text=_t(titel), anchor="w")
            self.liste.column(c, width=mass.px(breite), anchor="w", stretch=c in ("name", "platte", "geht"))
        self.liste.tag_configure("nicht", foreground=theme.farbe("mut"))
        B.mit_leiste(self.liste)
        self.liste.bind("<<TreeviewSelect>>", lambda _e: self._gewaehlt())
        cf = self.c_frame = ttk.Frame(k)
        self.c_pfad, self.c_groesse = tk.StringVar(), tk.StringVar(value="10")
        z, _e = B.feldzeile(cf, "Datei:", self.c_pfad, 44, 14)
        z.dazu(ttk.Button(z, text="Wählen…", command=self._datei))
        z, _e = B.feldzeile(cf, "Größe (GB):", self.c_groesse, 10, 14, dehnen=False)
        z.dazu(ttk.Button(z, text="So groß wie möglich", command=self._max))
        self.fs_namen, self.fs = {}, tk.StringVar()
        z = self.fs_zeile = B.Fluss(k)                   # (3.9.7) Dateisystem wählen, wo Tropfen neu formatiert (nur, was hier geht)
        if WIN or app.v.linux:
            from tropfen.laufwerk import linux as X
            self.fs_namen = {_t(FS_TEXT[k_]): k_ for k_ in (FS_TEXT if WIN else X.dateisysteme())}
            self.fs.set(next(iter(self.fs_namen), ""))
            z.dazu(ttk.Label(z, text="Dateisystem:", width=14), mit=True)
            z.dazu(ttk.Combobox(z, textvariable=self.fs, state="readonly", width=52, values=list(self.fs_namen)), links=0)
        of = self.o_frame = ttk.Frame(k)                 # (3.9.7) Ordner wie BitLocker
        self.o_pfad, self.o_groesse, self.o_info = tk.StringVar(), tk.StringVar(value=""), None
        z, _e = B.feldzeile(of, _t("Ordner:"), self.o_pfad, 44, 14)
        z.dazu(ttk.Button(z, text="Wählen…", command=self._ordner_waehlen))
        z, _e = B.feldzeile(of, _t("Platz (GB):"), self.o_groesse, 10, 14, dehnen=False)
        self.o_text = z.dazu(ttk.Label(z, text="", foreground=theme.farbe("mut")))
        self.cipher = tk.BooleanVar(value=False)
        if WIN:
            ttk.Checkbutton(of, variable=self.cipher, text=_t(
                "Danach den freien Platz überschreiben, damit gelöschte Originale wirklich weg sind (dauert)")).pack(anchor="w")
        self.hinweis = B.text(k, rolle="mut")
        self.hinweis.pack(fill="x", pady=(6, 0))
        self.platte = B.text(k, rolle="mut")             # Zustand der Festplatte (nur eingesetzt, wenn etwas darin steht)
        self.k_zeile = B.Fluss(k)
        self.k_zeile.dazu(ttk.Button(self.k_zeile, text="Container-Datei darauf anlegen…", command=self._container_auf))
        halter = ttk.Frame(f); halter.pack(fill="x")      # „Wie viel?“ verschwindet bei Ordnern, ohne die Reihenfolge zu ändern
        k = self.k_viel = ttk.LabelFrame(halter, text="Wie viel?")
        self.gruendlich = tk.BooleanVar(value=False)
        self.viel = []                                   # je Knopf: (Knopf, Text mit der Dauer)
        for wert in (False, True):
            z = B.Fluss(k); z.pack(fill="x")
            knopf = z.dazu(ttk.Radiobutton(z, value=wert, variable=self.gruendlich))
            self.viel.append((knopf, z.dazu(ttk.Label(z, foreground=theme.farbe("mut")), links=4)))
        self.viel_text = B.text(k, rolle="mut")
        self.viel_text.pack(fill="x", pady=(4, 0))
        k = B.karte(f, "Name und Schlüsselbund – alle vier Schlüssel werden gebraucht")
        self.name = tk.StringVar(value="Tropfen")
        B.feldzeile(k, "Name:", self.name, 30, 16, dehnen=False)
        self.bundwahl = BundWahl(k, mit_staerke=True)
        self.bundwahl.pack(fill="x", pady=(4, 0))
        from tropfen.data.config import load_config
        self.zusatz = tk.BooleanVar(value=bool(load_config().get("zusatz_schichten", False)))      # wie im Hauptfenster eingestellt
        ttk.Checkbutton(k, text="Zusatz-Schichten: Kalyna, Kuznyechik, SM4 und ARIA über S3 legen", variable=self.zusatz, command=self._zusatz_um).pack(anchor="w", pady=(6, 0))
        self.tempo = B.hinweis(k, "Vier weitere Verfahren aus vier Ländern, jedes mit eigenen Schlüsseln. Das Laufwerk wird damit langsamer.", pady=(0, 0))
        self.tempo.pack_configure(padx=(mass.px(22), 0))
        self._tempo_messen()
        self.auto, self.bl = tk.BooleanVar(value=False), tk.BooleanVar(value=False)
        if WIN:
            ttk.Checkbutton(k, text="Auf diesem PC automatisch entsperren", variable=self.auto).pack(anchor="w", pady=(6, 0))
            ttk.Checkbutton(k, text="Danach zusätzlich BitLocker darauf einschalten (doppelt verschlüsselt)", variable=self.bl).pack(anchor="w")
        k = B.karte(f, "Wiederherstellungsschlüssel für den Notfall (512 Zeichen)", pady=(0, 0))
        self.wh = WhWahl(k, self.name, app.inv, self._tabu)
        self.wh.pack(fill="x")
        self.knopf = B.knopfzeile(f, ("Abbrechen", self.destroy, "rechts"), ("Verschlüsseln", self._los, "haupt"))["Verschlüsseln"]
        self._ziele(vorwahl, ordner)
        self.modal()

    # ------------------------------------------------------------------ Was und wo
    def vorwaehlen(self, vorwahl=None, ordner: str = ""):
        """Der Dialog ist schon offen, und im Explorer oder in der Liste wurde etwas anderes gewählt: dorthin wechseln."""
        self._ziele(vorwahl, ordner)
        self.lift()
        self.focus_force()

    def neu_gelesen(self):
        """Die Liste der Laufwerke wurde neu eingelesen (z. B. USB-Stick eingesteckt)."""
        if self.art.get() in self.LAUFWERK:
            self._ziele()

    def _ziele(self, vorwahl=None, ordner: str = ""):
        """„Was?“ oder die Laufwerke haben sich geändert. Ein gewähltes Laufwerk bleibt gewählt, solange es in der Liste steht; sonst ist keines
           gewählt. Die Auswahl springt nie von selbst auf ein anderes Laufwerk."""
        if ordner:
            self.art.set("ordner")
            roh(self.o_pfad, ordner)
            self.o_info = None
        elif vorwahl:
            self.art.set("umwandeln")
        art = self.art.get()
        for x in (self.l_frame, self.c_frame, self.o_frame, self.k_zeile, self.fs_zeile):
            x.pack_forget()
        {"ordner": self.o_frame, "container": self.c_frame}.get(art, self.l_frame).pack(fill="x", pady=2, before=self.hinweis)
        if self.fs_namen and art in ("container", "partition", "datentraeger"):
            self.fs_zeile.pack(fill="x", pady=3, before=self.hinweis)
        if art == "ordner":
            self.k_viel.pack_forget()
            B.leer(self.k_viel.master)
        else:
            self.k_viel.pack(fill="x", pady=(0, 12))
        self.zeilen, self.fehlt = {}, ""
        if art in self.LAUFWERK:
            self._fuellen(art, vorwahl)
        elif art == "ordner" and self.o_pfad.get() and self.o_info is None:
            self._ordner_pruefen()
        self._gewaehlt()

    def _fuellen(self, art: str, vorwahl):
        from tropfen.laufwerk import windows as W
        ganz = art == "datentraeger"
        for z in W.ziele(self.app.inv or {"disks": []}, art, self.app.v.eintraege):
            self.zeilen[z["id"]] = z
            if isinstance(vorwahl, str) and vorwahl and z["lw"] == vorwahl[:1].upper() + ":":
                vorwahl = z["ken"]
        if isinstance(vorwahl, str) and vorwahl:
            self.fehlt, vorwahl = vorwahl[:1].upper(), None
            self.gemerkt.pop(ganz, None)
        if vorwahl:
            self.gemerkt[ganz] = vorwahl
        self.liste.delete(*self.liste.get_children())
        for iid, z in self.zeilen.items():
            self.liste.insert("", "end", iid=iid, tags=("nicht",) if z["grund"] else (), values=(
                z["lw"] or "–", z["name"], groesse(z["groesse"]), groesse(z["belegt"]), z["disk"].get("Name") or "?", z["disk"]["Number"],
                _t(z["kurz"] or "ja")))
        self.liste.configure(height=min(max(len(self.zeilen), 3), 8))
        da = next((i for i, z in self.zeilen.items() if z["ken"] == self.gemerkt.get(ganz)), None)
        if da:
            self.liste.selection_set(da)
            self.liste.see(da)

    def _zeile(self):
        """Die angeklickte Zeile, auch wenn es dort nicht geht."""
        s = self.liste.selection() if self.art.get() in self.LAUFWERK else ()
        return self.zeilen.get(s[0]) if s else None

    def _gewaehlt(self):
        z, art = self._zeile(), self.art.get()
        if z:
            self.gemerkt[art == "datentraeger"], self.fehlt = z["ken"], ""
        self.ziel = z if z and not z["grund"] else None
        an = self.ziel is not None or art not in self.LAUFWERK
        self.knopf.configure(text="Verschlüsseln" if art not in self.LAUFWERK or not self.ziel else _t(
            "{0} verschlüsseln" if art == "umwandeln" else "{0} löschen und neu einrichten").replace("{0}", ziel_name(self.ziel)))
        self.knopf.state(["!disabled"] if an else ["disabled"])
        self._name_vorschlag()
        self._ziele_hinweis()
        self._wie_viel()
        self.wh.vorschlagen()
        B.anpassen(self, nur_groesser=True)

    def _tabu(self) -> tuple:
        """(Buchstaben, Ordner), die gerade verschlüsselt werden: Dort darf der Wiederherstellungsschlüssel nicht liegen."""
        if self.art.get() == "ordner":
            return (), self.o_pfad.get().strip()
        z = self._zeile()
        return ({x.strip()[0] for x in z["lw"].split(",") if x.strip()} if z else set()), ""

    def _ziele_hinweis(self):
        art, z = self.art.get(), self._zeile()
        h = {"umwandeln": "Alle Dateien bleiben da. Tropfen braucht am Ende des Laufwerks 32 MB für sich und verschlüsselt dann im Hintergrund. "
                          "Eine Sicherung vorher ist trotzdem klug.",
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
                          "exFAT wählen – ext4 kann nur Linux lesen." if self.fs_namen else
                          "Die Datei kann überall liegen, auch auf einem USB-Stick. Formatiert und eingebunden wird sie mit den angezeigten Befehlen.",
             "partition": "Achtung: alle Daten auf der Partition werden gelöscht.",
             "datentraeger": "Achtung: alle Partitionen und Daten auf dem Datenträger werden gelöscht."}[art]
        warnen = art in ("partition", "datentraeger")
        if art in self.LAUFWERK and self.ziel is None:
            warnen = z is not None or bool(self.fehlt)
            if self.fehlt:
                h = _t("{0}: wurde nicht gefunden (vielleicht ein Netz- oder CD-Laufwerk).").replace("{0}", self.fehlt)
            elif z is None:
                h = "Klicke in der Liste auf das Laufwerk, das du verschlüsseln willst." if self.zeilen else "Kein Laufwerk gefunden."
            else:
                h = _t("{0} geht so nicht: {1}.").replace("{0}", ziel_name(z)).replace("{1}", _t(z["grund"]))
                if z["container"]:
                    h += " " + _t("Eine Container-Datei darauf geht aber: Sie funktioniert wie ein eigenes, verschlüsseltes Laufwerk.")
        if art == "container" and self.c_pfad.get() and self.app.inv:
            l = buchstabe_von(self.c_pfad.get())
            if l and any(p.get("Letter") == l and (p.get("BitLocker") or {}).get("an") for d in self.app.inv["disks"] for p in d["Teile"]):
                h = f"{l}: ist mit BitLocker verschlüsselt → dieser Container liegt ÜBER BitLocker (doppelt geschützt)."
        self.hinweis.configure(text=h, foreground=theme.farbe("warn" if warnen else "mut"))
        if art in self.LAUFWERK and z and z["grund"] and z["container"]:
            self.k_zeile.pack(fill="x", pady=(6, 0), after=self.hinweis)
        else:
            self.k_zeile.pack_forget()

    def _container_auf(self):
        """Das gewählte Laufwerk selbst geht nicht: Container-Datei darauf vorbereiten."""
        lw = self._zeile()["lw"]
        self.art.set("container")
        roh(self.c_pfad, f"{lw}\\" + standard_datei())              # Pfad = Daten: nicht übersetzen
        self._ziele()

    # ------------------------------------------------------------------ Zusatz-Schichten, Zustand der Festplatte
    def _zusatz_um(self):
        self._wie_viel()

    def _tempo_messen(self):
        """Im Hintergrund messen, wie schnell dieser Rechner mit und ohne Zusatz-Schichten verschlüsselt, und es dazuschreiben."""
        res = {}

        def messen():
            try:
                res["t"] = self.app.v.tempo_krypto(), self.app.v.tempo_krypto(zusatz=True)
            except Exception as ex:
                res["t"] = None
                self.app._log_bg(f"Dauer schätzen: {ex}")
        threading.Thread(target=messen, name="tropfen-tempo", daemon=True).start()

        def zeigen():
            if not self.winfo_exists():
                return
            if "t" not in res:
                self.after(200, zeigen)
            elif res["t"]:
                self.tempo.configure(text=_t("Vier weitere Verfahren aus vier Ländern, jedes mit eigenen Schlüsseln. Das Laufwerk wird damit langsamer.") + " " + _t(
                    "Dieser Rechner schafft damit ungefähr {0} je Sekunde, ohne sie {1}.").replace("{0}", groesse(res["t"][1])).replace("{1}", groesse(res["t"][0])))
        self.after(200, zeigen)

    def _gesundheit(self):
        """Selbstüberwachung (SMART) der gewählten Festplatte lesen und eine Zeile dazu zeigen. Einmal je Datenträger."""
        from tropfen.laufwerk import gesundheit as H
        z, art = self.ziel, self.art.get()
        nr = z["disk"]["Number"] if z else H.geraet_von(os.path.dirname(os.path.abspath(self.c_pfad.get()))) if not WIN and art == "container" and self.c_pfad.get().strip() else None
        self.platte.pack_forget()
        if nr is None or nr == "":
            return
        if nr not in self._zustand:
            self._zustand[nr] = None
            threading.Thread(target=lambda: self._zustand.__setitem__(nr, H.lesen(nr)), name="tropfen-smart", daemon=True).start()

        def zeigen():
            if not self.winfo_exists() or (self.ziel is not z):
                return
            x = self._zustand[nr]
            if x is None:
                self.after(250, zeigen)
                return
            text, rolle = H.satz(x)
            self.platte.configure(text=text, foreground=theme.farbe(rolle))
            self.platte.pack(fill="x", pady=(4, 0), after=self.hinweis)
            B.anpassen(self, nur_groesser=True)
        zeigen()

    # ------------------------------------------------------------------ Wie viel
    def _wie_viel(self):
        """„Nur was belegt ist, und alles Neue“ oder auch der leere Platz – mit den gemessenen Zeiten für genau dieses Laufwerk."""
        art, z = self.art.get(), self.ziel
        texte = {"container": ("Wächst mit den Dateien (empfohlen)", "Gleich den ganzen Platz belegen",
                               "Alles, was du hineinlegst, ist immer verschlüsselt. Wächst die Datei mit, sieht man von außen, wie viel schon drin ist."),
                 "umwandeln": ("Nur was belegt ist, und alles Neue (empfohlen)", "Auch den leeren Platz",
                               "Alles, was du ab jetzt speicherst, ist immer verschlüsselt. Den leeren Platz braucht nur, wer dort früher Geheimes "
                               "gelöscht hat: Solche Reste bleiben sonst lesbar, bis etwas Neues darüberliegt.")}.get(art, (
                                   "Alles, was du darauf speicherst (empfohlen)", "Auch den leeren Platz überschreiben",
                                   "Den leeren Platz braucht nur, wer dort früher Geheimes hatte: Reste davon bleiben sonst lesbar, bis etwas Neues "
                                   "darüberliegt."))
        for (knopf, zeit), titel in zip(self.viel, texte):
            knopf.configure(text=titel)
            zeit.configure(text="")
        self.viel_text.configure(text=texte[2])
        self._gesundheit()
        if z is None:
            return
        mehr = bool(self.zusatz.get())
        art_neu, key = art != "umwandeln", (z["id"], art, mehr)
        if key not in self._schaetzung:
            self._schaetzung[key] = None

            def messen():
                try:
                    self._schaetzung[key] = self.app.v.dauer_schaetzen(z["disk"], z["teil"], art_neu, mehr)
                except Exception as ex:                   # ohne Schätzung geht es auch
                    self._schaetzung[key] = {}
                    self.app._log_bg(f"Dauer schätzen: {ex}")
            threading.Thread(target=messen, name="tropfen-dauer", daemon=True).start()

        def zeigen():
            if not self.winfo_exists() or self.ziel is not z or bool(self.zusatz.get()) != mehr:
                return
            x = self._schaetzung[key]
            if x is None:
                self.viel[0][1].configure(text="Tempo des Laufwerks wird gemessen …")
                self.after(250, zeigen)
                return
            for (_k, zeit), was in zip(self.viel, ("schnell", "gruendlich")):
                zeit.configure(text=_t("sofort fertig") if x and was == "schnell" and art_neu else
                               _t("ungefähr {0}").replace("{0}", ungefaehr(x[was])) if x else "")
            if x and not art_neu:
                self.viel_text.configure(text=_t(texte[2]) + " " + _t("Das Laufwerk bleibt dabei benutzbar, ist aber langsamer. Der PC darf aus "
                                                                      "sein: Danach geht es an derselben Stelle weiter."))
            B.anpassen(self, nur_groesser=True)
        zeigen()

    # ------------------------------------------------------------------ Container und Ordner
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
            self.c_groesse.set(zahl(max(0.1, frei * 0.98 / (1 << 30))))
        except OSError:
            pass

    def _ordner_waehlen(self):
        p = filedialog.askdirectory(parent=self, title=_t("Welcher Ordner soll verschlüsselt werden?"), mustexist=True)
        if p:
            self.o_pfad.set(os.path.normpath(p))
            self._ordner_pruefen()
            self.wh.vorschlagen()

    def _ordner_pruefen(self):
        """Ordner prüfen (Links? Cloud? NTFS?), Dateien zählen, Größe vorschlagen, Namen vorschlagen."""
        from tropfen.laufwerk import ordner as O
        self.o_info = None
        try:
            info = O.pruefen(self.o_pfad.get().strip(), [x.ordner for x in self.app.v.eintraege if x.ordner])
        except O.OrdnerFehler as ex:
            messagebox.showerror("Ordner", fehler_text(ex), parent=self)
            self.o_text.configure(text="")
            return
        except OSError as ex:
            messagebox.showerror("Ordner", klartext(ex), parent=self)
            return
        self.o_info = info
        vor = O.vorschlag_groesse(info)
        self.o_groesse.set(zahl(vor / (1 << 30), 2))
        self.o_text.configure(text=_t("{0} Dateien, {1} – vorgeschlagen mit Luft für Neues")
                              .replace("{0}", str(info["dateien"])).replace("{1}", groesse(info["bytes"])))
        self._name_vorschlag(os.path.basename(info["pfad"]))

    def _name_vorschlag(self, name: str = None):
        """Name wie das Laufwerk (Bezeichnung) oder der Ordner, solange er nicht selbst geändert wurde."""
        if name is None:
            if self.art.get() == "ordner":
                return
            name = (self.ziel["teil"] or {}).get("Label") or "" if self.ziel else ""
        if self.name.get() in ("Tropfen", getattr(self, "_vorschlag", "")):
            self._vorschlag = name.strip()[:30] or "Tropfen"
            if self.name.get() != self._vorschlag: roh(self.name, self._vorschlag)

    # ------------------------------------------------------------------ Start
    def _los(self):
        art, name, z = self.art.get(), self.name.get().strip() or "Tropfen", self.ziel
        if art in self.LAUFWERK and z is None:
            messagebox.showerror("Laufwerk", "Bitte ein Ziel auswählen.", parent=self)
            return
        try:
            pw = self.bundwahl.bund()               # (3.9.7) der ganze Schlüsselbund – kein Einzel-Passwort mehr
        except ValueError as ex:
            messagebox.showerror("Schlüsselbund", klartext(ex), parent=self)
            return
        if self.bundwahl.bits() < MIN_BITS_LAUFWERK:
            messagebox.showerror("Schlüsselbund", _t(
                "Dieser Schlüsselbund ist zu schwach für ein Laufwerk: zusammen ≈{0} Bit, nötig sind {1}. Lege in Tropfen auf der Seite "
                "„Schlüssel“ einen neuen an. Der öffentliche Standard-Schlüsselbund geht nie – jeder kennt ihn.")
                .replace("{0}", f"{self.bundwahl.bits():.0f}").replace("{1}", str(MIN_BITS_LAUFWERK)), parent=self)
            return
        try:
            ab = self.wh.ablage(ziel_text(z) if z else "")
        except ValueError as ex:
            messagebox.showerror("Wiederherstellungsschlüssel", str(ex), parent=self)
            return
        if not ab.mit_wh and not messagebox.askyesno("Ohne Wiederherstellungsschlüssel", _t(
                "Ohne Wiederherstellungsschlüssel geht das Laufwerk NUR mit diesem Schlüsselbund auf. Geht er verloren, "
                "sind die Daten für immer weg.") + "\n\n" + _t("Weiter?"), parent=self):
            return
        v, app = self.app.v, self.app
        opts = {"auto": self.auto.get(), "bl": self.bl.get()}
        gr, zusatz = bool(self.gruendlich.get()), bool(self.zusatz.get())
        fs = self.fs_namen.get(self.fs.get(), "")
        if art == "ordner":
            if not self.o_pfad.get().strip() or self.o_info is None:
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
            app._ordner_anlegen(info["pfad"], name, pw, int(gb * (1 << 30)), ab, opts, uebersch, zusatz)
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
            self.destroy()
            app._einrichten(app._passwort_folgt("Tropfen-Laufwerk wird eingerichtet …"), lambda: v.neu_container(
                pfad, int(gb * (1 << 30)), name, pw, gr, fs, fortschritt=app._schritt_bg, mit_wh=ab.mit_wh, sichern=ab.sichern, zusatz=zusatz)[0], ab, opts)
            return
        x = self._zustand.get(z["disk"]["Number"])
        if x and x["stand"] in ("achtung", "schlecht"):
            from tropfen.laufwerk import gesundheit as H
            rat = _t("Beim Verschlüsseln hat sie viel zu tun und wird noch wärmer. Besser zuerst abkühlen lassen.") if H.nur_heiss(x) else _t(
                "Beim Verschlüsseln wird jede belegte Stelle gelesen und neu geschrieben. Bitte zuerst wichtige Dateien auf eine andere Festplatte kopieren.")
            if not messagebox.askyesno("Festplatte", H.satz(x)[0] + "\n\n" + rat + "\n\n" + _t("Trotzdem weiter?"), parent=self, icon="warning", default="no"):
                return
        ken = z["ken"]                                    # ab hier zählt nur noch genau dieses Laufwerk, egal was die Liste danach zeigt
        if art == "umwandeln":
            x = self._schaetzung.get((z["id"], art, zusatz))
            if not messagebox.askyesno("Ohne Datenverlust verschlüsseln", ziel_text(z) + "\n\n" + _t(
                    "Dieses Laufwerk wird jetzt verschlüsselt. Bitte vorher Programme und Fenster darauf schließen. Es ist danach sofort wieder "
                    "da (über Tropfen), die Verschlüsselung läuft im Hintergrund.") +
                    ("\n\n" + _t("Das dauert ungefähr: {0}.").replace("{0}", ungefaehr(x["gruendlich" if gr else "schnell"])) if x else "")
                    + "\n\n" + _t("Weiter?"), parent=self):
                return
            self.destroy()
            app._umwandeln(ken, name, pw, ab, z["lw"], opts, gruendlich=gr, zusatz=zusatz)
            return
        wort = " ".join([z["lw"][:1], _t("LÖSCHEN")]).strip()
        ein = Eingabe.fragen(self, "Wirklich alles löschen?", ziel_text(z) + "\n\n" + _t(
            "ALLES auf diesem Laufwerk wird gelöscht, für immer. Zum Bestätigen bitte eintippen: {0}").replace("{0}", wort))
        if " ".join((ein or "").upper().split()) not in {wort.upper().replace(_t("LÖSCHEN").upper(), x) for x in (
                _t("LÖSCHEN").upper(), "LÖSCHEN", "LOESCHEN", "DELETE")}:
            if ein: messagebox.showinfo("Laufwerk", _t("Das war nicht „{0}“. Es wurde nichts gelöscht.").replace("{0}", wort), parent=self)
            return
        self.destroy()
        app._einrichten("Tropfen-Laufwerk wird eingerichtet …", lambda: v.neu_partition(
            ken, name, pw, gr, fs or "NTFS", fortschritt=app._schritt_bg, mit_wh=ab.mit_wh, sichern=ab.sichern, zusatz=zusatz)[0], ab, opts)


class SchluesselDialog(B.Fenster):
    NAMEN = {"passwort": "Passwort", "wiederherstellung": "Wiederherstellungsschlüssel", "auto": "Dieser PC (automatisch)",
             "datei": "Schlüsseldatei", "bund": "Schlüsselbund (S1 + S2 + S3 + Zusatz)",
             "wiederherstellung2": "Wiederherstellungsschlüssel (512 Zeichen)"}

    def __init__(self, app: Fenster, e):
        super().__init__(app.w, f"Schlüssel – {e.name}", 720)
        self.app, self.e, f = app, e, self.innen
        B.text(f, "Diese Schlüssel öffnen das Laufwerk – jeder für sich:").pack(fill="x", pady=(0, 6))
        self.tree = ttk.Treeview(f, columns=("art", "name", "zeit"), show="headings", height=6)
        for c, t, w in (("art", "Art", 260), ("name", "Bezeichnung", 220), ("zeit", "Angelegt", 160)):
            self.tree.heading(c, text=_t(t), anchor="w")
            self.tree.column(c, width=mass.px(w), anchor="w")
        self.tree.pack(fill="both", expand=True)
        self.fmt = min(2, e.lw.format)
        if self.fmt == 2:                    # (3.9.7) S1 → S2 → S3: nur Schlüsselbunde und der 512-Zeichen-Schlüssel
            knoepfe = (("Schlüsselbund hinzufügen…", self.bund_neu, "haupt"), ("Neuer Wiederherstellungsschlüssel…", self.wh_neu),
                       ("Wiederherstellungsschlüssel abschaffen…", self.wh_weg), ("Ausgewählten entfernen…", self.weg))
        else:
            knoepfe = (("Passwort hinzufügen…", self.pw_neu, "haupt"), ("Passwort ändern…", self.pw_aendern),
                       ("Neuer Wiederherstellungsschlüssel…", self.wh_neu), ("Ausgewählten entfernen…", self.weg))
        B.knopfzeile(f, *knoepfe, pady=(8, 0))
        self.auto = tk.BooleanVar(value=app.v.auto_hat(e) if WIN else False)
        if WIN and not e.fach:
            ttk.Checkbutton(f, text="Auf diesem PC automatisch entsperren", variable=self.auto, command=self.auto_set).pack(anchor="w", pady=(8, 0))
        B.hinweis(f, "Schlüsselbund verloren? Entsperre mit dem Wiederherstellungsschlüssel, füge hier einen neuen Schlüsselbund hinzu und entferne "
                     "danach den alten." if self.fmt == 2 else
                  "Passwort vergessen? Entsperre mit dem Wiederherstellungsschlüssel, füge hier ein neues Passwort hinzu und entferne danach das alte.",
                  pady=(8, 0))
        B.knopfzeile(f, ("Schließen", self.destroy, "rechts"), pady=(8, 0))
        self._fuellen()

    def destroy(self):
        app, e = self.app, self.e
        app._spaeter_sperren(e)
        super().destroy()
        app.w.after(400, lambda: app.schutz.erinnern(e))      # Schlüssel geändert? Dann passt die alte Kopf-Sicherung nicht mehr

    def _fuellen(self):
        self.tree.delete(*self.tree.get_children())
        for s in self.e.lw.kopf.get("slots", []):
            self.tree.insert("", "end", iid=s["id"], values=(_t(self.NAMEN.get(s["art"], s["art"])), _t(s.get("name", "")),
                                                            s.get("zeit", "").replace("T", " ")))

    def _bg(self, text, work, done=None):
        self.app._bg(text, work, lambda r: (self._fuellen(), done and done(r)), still=self.e.fach)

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
        d = B.Fenster(self, _t("Schlüsselbund hinzufügen"), 620, spaeter=True)
        f = d.innen
        B.text(f, _t("Mit diesem Schlüsselbund geht das Laufwerk zusätzlich auf. Alle vier Teile werden gebraucht.")).pack(fill="x", pady=(0, 6))
        bw = BundWahl(f, mit_staerke=True)
        bw.pack(fill="x")
        res = {}

        def ok():
            try:
                res["b"] = bw.bund()
            except ValueError as ex:
                messagebox.showerror(_t("Schlüsselbund"), klartext(ex), parent=d)
                return
            if bw.bits() < MIN_BITS_LAUFWERK:
                messagebox.showerror(_t("Schlüsselbund"), _t("Dieser Schlüsselbund ist zu schwach für ein Laufwerk."), parent=d)
                res.pop("b", None)
                return
            d.destroy()
        B.knopfzeile(f, (_t("Abbrechen"), d.destroy, "rechts"), ("OK", ok, "haupt"))
        d.modal()
        d.warten()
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
        frage = _t("Neuen Wiederherstellungsschlüssel erzeugen? Der alte gilt danach nicht mehr.")
        if self.fmt != 2:                    # altes Laufwerk: 48 Ziffern zum Aufschreiben
            if messagebox.askyesno("Wiederherstellungsschlüssel", frage, parent=self):
                self._bg("Neuer Wiederherstellungsschlüssel …", self.e.lw.wh_erneuern,
                         lambda wh: wh_zeigen(self, self.e.name, wh, self.e.buchstabe))
            return
        d = B.Fenster(self, "Neuer Wiederherstellungsschlüssel", 640, spaeter=True)
        B.text(d.innen, frage).pack(fill="x", pady=(0, 8))
        name = tk.StringVar(d, value=self.e.name)
        wahl = WhWahl(d.innen, name, self.app.inv, lambda: ({self.e.buchstabe} if self.e.buchstabe else (), self.e.ordner), keiner=False)
        wahl.pack(fill="x")
        res = []

        def ok():
            try:
                res.append(wahl.ablage())
            except ValueError as ex:
                messagebox.showerror("Wiederherstellungsschlüssel", str(ex), parent=d)
                return
            d.destroy()
        B.knopfzeile(d.innen, ("Abbrechen", d.destroy, "rechts"), ("Erzeugen", ok, "haupt"))
        d.modal()
        d.warten()
        if not res:
            return
        ab, lw = res[0], self.e.lw

        def work():
            from tropfen.laufwerk import kopf as K
            ab.sichern(K.wh2_neu())                       # erst sichern, dann gilt er
            try:
                lw.wh_erneuern(ab.text)
            except Exception:
                ab.zurueck()
                raise
        self._bg("Neuer Wiederherstellungsschlüssel …", work,
                 lambda _r: wh_zeigen(self, self.e.name, ab.text, self.e.buchstabe, ab.pfad if ab.da else ""))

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


AUFTRAG_ARTEN = ("verschluesseln", "sperren", "alle-sperren", "verwalten", "oeffnen", "ordner", "ordner-auf", "ordner-zu")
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
        if art != "alle-sperren": _fenster_nach_vorn()
        return 0
    if art == "alle-sperren":                           # kein Fenster offen: dann ist auch kein Laufwerk offen
        try: os.remove(p)
        except OSError: pass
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


def _rad(root, e):
    """Mausrad: rollt den Inhalt des Fensters unter dem Zeiger (Listen und Textfelder rollen selbst)."""
    w = root.winfo_containing(e.x_root, e.y_root)
    if w is None or isinstance(w, (tk.Text, ttk.Treeview)) and w.yview() != (0.0, 1.0): return
    B.rad(getattr(w.winfo_toplevel(), "leinwand", None), e)


def run(auto: bool = False):
    from tropfen.gui.app import setup_language
    mass.scharf()                                    # vor dem ersten Fenster: scharf auf 4K-Bildschirmen
    setup_language()
    if not einzig():
        if not auto: auftrag_zurueck({"art": "verwalten", "ziel": "", "zeit": time.time()})      # vielleicht läuft es nur noch unsichtbar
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
    B.hauptfenster(root)
    from tropfen.data.config import load_config
    c = load_config()
    theme.start(root, c.get("ui_modus", "system"), float(c.get("ui_scale", 1.0)), bool(c.get("ui_kontrast", False)))
    B.rad_binden(root, lambda e: _rad(root, e))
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
