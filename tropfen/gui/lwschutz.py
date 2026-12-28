"""Oberfläche „Laufwerke“: alles sperren, von selbst sperren, Füllstand und Kopf-Sicherung (3.9.7).

   Von selbst sperren: wenn der Bildschirm gesperrt wird, der Rechner geschlafen hat oder eine Zeit lang niemand Maus und Tastatur benutzt. Ein
   Laufwerk, auf dem noch Dateien offen sind, bleibt offen (sonst gingen ungespeicherte Änderungen verloren) – das steht dann im Protokoll; Tropfen
   versucht es alle paar Minuten noch einmal. Läuft gerade eine Umwandlung, wird erst danach gesperrt.
   Kopf-Sicherung: Ohne die ersten 64 KiB eines Laufwerks sind alle Daten verloren. Tropfen hat zwei Kopien; eine dritte an einem anderen Ort hilft,
   wenn der Datenträger kaputtgeht. Darum bietet es sie nach dem Anlegen an, nach jeder Änderung an den Schlüsseln und sonst alle 30 Tage, bis es
   eine gibt."""
import hashlib, json, os, shutil, threading, time
import tkinter as tk
from tkinter import messagebox, ttk

from tropfen.data import bildschirm
from tropfen.data.config import config_dir, load_config, save_config
from tropfen.data.fileio import write_private_file
from tropfen.gui import bausteine as B
from tropfen.gui.wache import NACH, SCHLAF
from tropfen.i18n import t as _t

ERINNERN, NOCHMAL = 30 * 86400, 180            # s: Kopf-Sicherung, nächster Versuch bei offenen Dateien


def merken(**werte):
    """Einstellungen dieses Fensters sofort speichern (das Hauptfenster läuft als eigenes Programm mit derselben Datei)."""
    try: save_config(dict(load_config(), **werte))
    except OSError: pass


# ---------------------------------------------------------------- Kopf-Sicherung merken (nur Zeit und Prüfsumme, nichts Geheimes)
def _pfad() -> str: return os.path.join(config_dir(), "laufwerke-koepfe.json")


def koepfe() -> dict:
    try:
        with open(_pfad(), encoding="utf-8") as f: d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}
    except (OSError, ValueError): return {}


def _schreiben(d: dict):
    try: os.makedirs(config_dir(), exist_ok=True); write_private_file(_pfad(), json.dumps(d, indent=1).encode("utf-8"))
    except OSError: pass


def schloesser(kopf: dict) -> str:
    """Prüfsumme über alles, womit sich das Laufwerk öffnen lässt: Ändert sie sich, ist eine alte Sicherung überholt."""
    return hashlib.sha256(json.dumps(kopf.get("slots", []), sort_keys=True).encode("utf-8")).hexdigest()[:16]


def gesichert(kopf: dict):
    d = koepfe(); d[kopf["uuid"]] = {"zeit": int(time.time()), "schloesser": schloesser(kopf)}; _schreiben(d)


def gefragt(kopf: dict):
    d = koepfe(); d.setdefault(kopf["uuid"], {}).update(gefragt=int(time.time()), gefragt_bei=schloesser(kopf)); _schreiben(d)


def faellig(kopf: dict, jetzt: float = None) -> str:
    """„“ = nichts zu tun, sonst der Satz, warum jetzt eine Kopf-Sicherung gut wäre."""
    x, jetzt = koepfe().get(kopf["uuid"], {}), jetzt or time.time()
    if x.get("gefragt_bei") == schloesser(kopf) and jetzt - x.get("gefragt", 0) < ERINNERN: return ""       # „Nein“ gilt 30 Tage
    if "zeit" not in x: return "Von „{0}“ gibt es noch keine Kopf-Sicherung."
    if x.get("schloesser") != schloesser(kopf): return "An den Schlüsseln von „{0}“ hat sich etwas geändert – die alte Kopf-Sicherung passt nicht mehr."
    return ""


# ---------------------------------------------------------------- Teil des Laufwerke-Fensters
class Schutz:
    def __init__(self, fenster):
        self.f, self.belegt = fenster, {}                         # belegt: Laufwerk → (benutzt, gesamt) in Byte
        self._blick, self._naechster, self._fragt, self._platz_um = time.time(), 0.0, False, 0.0
        self._lage = {}

    def bauen(self, eltern):
        """Zeile „Alle Laufwerke von selbst sperren“ unter der Liste."""
        c, z = load_config(), B.Fluss(eltern)
        texte = {n: _t(x) for n, x in NACH.items()}
        self.nach = tk.StringVar(value=texte[c.get("lw_sperren_nach", 0)])
        z.dazu(ttk.Label(z, text="Offene Laufwerke von selbst sperren, wenn niemand am Rechner ist:"), mit=True)
        cb = z.dazu(ttk.Combobox(z, textvariable=self.nach, state="readonly", width=17, values=list(texte.values())))
        cb.bind("<<ComboboxSelected>>", lambda _e: merken(lw_sperren_nach=next(n for n, x in texte.items() if x == self.nach.get())))
        self.mit = tk.BooleanVar(value=bool(c.get("lw_sperren_bildschirm", False)))
        z.dazu(ttk.Checkbutton(z, text="auch, wenn der Bildschirm gesperrt wird oder der Rechner schläft", variable=self.mit,
                               command=lambda: merken(lw_sperren_bildschirm=bool(self.mit.get()))), links=16)
        return z

    # ---- jede Sekunde aus dem Takt des Fensters
    def takt(self):
        f, jetzt = self.f, time.time()
        geschlafen, self._blick = jetzt - self._blick > SCHLAF, jetzt
        offen = [e for e in f.v.eintraege if e.eingebunden]
        if offen: self._platz(offen)
        nach, mit = next((n for n, x in NACH.items() if _t(x) == self.nach.get()), 0), bool(self.mit.get())
        if not offen or not (nach or mit): self._lage = {}; return
        self._nachsehen(nach, mit)
        ohne, zu = self._lage.get("ohne"), self._lage.get("gesperrt")
        grund = "Der Rechner war im Ruhezustand" if mit and geschlafen else "Der Bildschirm ist gesperrt" if mit and zu else \
            "Es war längere Zeit niemand am Rechner" if nach and ohne is not None and ohne > 60 * nach else ""
        if grund and not f.busy and jetzt >= self._naechster:
            self._naechster = jetzt + NOCHMAL
            self.alle_sperren(grund)
        elif not grund: self._naechster = 0.0

    def _nachsehen(self, nach, mit):
        if self._fragt or time.time() - self._lage.get("um", 0) < 3: return
        self._fragt = True

        def lauf():
            try: self._lage = {"um": time.time(), "ohne": bildschirm.ohne_eingabe() if nach else None, "gesperrt": bildschirm.gesperrt() if mit else None}
            finally: self._fragt = False
        threading.Thread(target=lauf, name="Tropfen-Bildschirm", daemon=True).start()

    # ---- sperren
    def alle_sperren(self, grund: str = ""):
        """Alle offenen Laufwerke sperren. grund: von selbst (nichts fragen, nur ins Protokoll); ohne Grund hat jemand den Knopf gedrückt."""
        f = self.f
        ziele = [e for e in f.v.eintraege if e.eingebunden and not (grund and e.lw is not None and e.lw.offen and e.lw.wandelt and not e.pause.is_set())]
        if not ziele: return
        if grund: f._log_bg(_t(grund) + " – " + _t("alle Laufwerke werden gesperrt."))

        def work():
            blieb = []
            for e in ziele:
                try: f.v.trennen(e)
                except Exception as ex:
                    blieb.append((e, _t(str(ex)) + f._wer_text(e.buchstabe)))
                    f._log_bg(f"„{e.name}“ bleibt offen: {ex}")
            return blieb

        def done(blieb):
            if not blieb or grund: return
            namen = "\n\n".join(f"„{e.name}“: {warum}" for e, warum in blieb[:4])
            if messagebox.askyesno("Laufwerk wird benutzt", namen + "\n\n" + _t(
                    "Trotzdem trennen? Ungespeicherte Änderungen in offenen Programmen auf diesem Laufwerk gehen dann verloren."), parent=f.w):
                f.w.after(50, lambda: f._bg("Trennen …", lambda: [f.v.trennen(e, erzwingen=True) for e, _w in blieb]))
        f._bg("Alle Laufwerke sperren …", work, done)

    # ---- Füllstand
    def _platz(self, offen):
        if time.time() < self._platz_um: return
        self._platz_um = time.time() + 15
        orte = {e: (e.buchstabe + ":\\") if e.buchstabe else e.vordner or self.f._pfad(e) for e in offen}

        def lauf():                                                # im Hintergrund: Ein hängender Datenträger darf das Fenster nicht anhalten
            neu = {}
            for e, ort in orte.items():
                try: p = shutil.disk_usage(ort) if ort else None
                except OSError: p = None
                if p: neu[e] = (p.used, p.total)
            self.belegt = neu
        threading.Thread(target=lauf, name="Tropfen-Platz", daemon=True).start()

    def groesse_text(self, e, ganz: int) -> str:
        """Spalte „Größe“: bei offenen Laufwerken dazu, wie viel noch frei ist."""
        from tropfen.gui.laufwerke import groesse
        text, p = groesse(ganz) if ganz else "–", self.belegt.get(e) if e.eingebunden else None
        return text + _t(" – {0} frei").replace("{0}", groesse(p[1] - p[0])) if p else text

    # ---- Kopf-Sicherung
    def anbieten(self, e):
        """Nach dem Anlegen, nach einer Änderung an den Schlüsseln oder alle 30 Tage: Sicherung des Kopfes anbieten."""
        warum = faellig(e.lw.kopf) if e.lw is not None and not e.fach else ""
        if not warum: return
        gefragt(e.lw.kopf)
        if messagebox.askyesno("Kopf sichern", _t(warum).replace("{0}", e.name) + "\n\n" + _t(
                "Im Kopf des Laufwerks stehen die (verpackten) Schlüssel. Geht er kaputt, sind alle Daten verloren – auch mit dem richtigen Schlüsselbund. "
                "Eine Sicherung an einem anderen Ort hilft dann, zum Beispiel auf einem USB-Stick. Sie ist sehr klein (192 KiB).\n\nJetzt sichern?"), parent=self.f.w):
            self.f.kopf_sichern(e)

    def erinnern(self, nur=None):
        """Nach dem Anlegen, Entsperren oder Ändern der Schlüssel (nur: bloß dieses Laufwerk): Ist eine Kopf-Sicherung fällig? Höchstens eine Frage,
           und nie, solange noch etwas läuft oder ein anderes Tropfen-Fenster offen ist."""
        w = self.f.w
        if self.f._zu: return
        if self.f.busy or any(isinstance(x, tk.Toplevel) and x.winfo_viewable() for x in w.winfo_children()): w.after(1000, lambda: self.erinnern(nur)); return
        for e in [nur] if nur else self.f.v.eintraege:
            if e.lw is not None and e.lw.offen and not e.fach and faellig(e.lw.kopf): self.anbieten(e); return
