"""(3.9.7) Geheimfach anlegen und löschen (laufwerk/geheimfach.py): Ablauf im Fenster „Laufwerke“ und der Dialog dafür.

Nichts davon kommt ins Protokoll und in die Einstellungen – beide liegen offen auf der Festplatte und verrieten sonst, dass es ein Geheimfach gibt."""
import threading, time
import tkinter as tk
from tkinter import messagebox, ttk

from tropfen.gui import bausteine as B, theme
from tropfen.i18n import t as _t

FS_TEXT = {"NTFS": "NTFS – für Windows, am besten", "ext4": "ext4 – für Linux, am besten", "exFAT": "exFAT – Windows und Linux"}


def moeglich(e) -> bool:
    """Kann in diesem Laufwerk ein Geheimfach entstehen (soweit man das vor dem Entsperren sieht)?"""
    return e is not None and e.lw is not None and not e.fach and not e.ordner and e.lw.kopf.get("zustand") == "fertig" and e.lw.format >= 2


def neu(f):
    """Knopf „Geheimfach anlegen…“: entsperren (falls nötig), nachsehen, wie viel Platz geht, dann der Dialog. f: Fenster „Laufwerke“"""
    e = f._sel()
    if not moeglich(e): return
    war_offen, g = e.eingebunden, None
    if war_offen and not messagebox.askyesno("Geheimfach", _t("Dafür wird „{0}“ kurz getrennt. Bitte vorher Programme und Fenster darauf schließen.").replace("{0}", e.name)
                                             + "\n\n" + _t("Weiter?"), parent=f.w): return
    if not e.lw.offen:
        g = f._geheimnis_fragen(e, "Geheimfach anlegen", "Zuerst das Laufwerk selbst entsperren, mit dem Schlüsselbund für außen.")
        if not g: return

    def work():
        from tropfen.laufwerk import kopf as K
        try:
            if g is not None and not f.v.entsperren(e, g): raise PermissionError(f._falsch_text(e))
            if e.fach: raise K.KopfFehler(_t("Dieser Schlüsselbund öffnet schon ein Geheimfach in diesem Laufwerk."))
            platz = f.v.fach_platz(e)
            if platz < 80 << 20: raise K.KopfFehler(_t("Am Ende des Laufwerks ist zu wenig Platz frei (nötig sind mindestens 80 MB)."))
            return platz
        except Exception:
            zurueck(f, e, war_offen, gleich=True)
            raise
    f._bg("Laufwerk wird geprüft …", work, lambda platz: FachDialog(f, e, platz, war_offen), still=True)


def zurueck(f, e, war_offen: bool, gleich: bool = False):
    """Doch kein Geheimfach: Das Laufwerk steht wieder da wie vorher (offen oder gesperrt)."""
    if e.eingebunden or e.lw is None: return
    if not war_offen or not e.lw.offen: f.v.zusperren(e)
    elif gleich: f.v.einbinden(e)
    else: f._bg("Einbinden …", lambda: f.v.einbinden(e), danach=f._liste)


class FachDialog(B.Fenster):
    def __init__(self, f, e, platz: int, war_offen: bool):
        from tropfen.gui.laufwerke import BundWahl, WhWahl, groesse, zahl
        super().__init__(f.w, "Geheimfach anlegen", 760, spaeter=True, rollen=True, app=f.w)
        self.f, self.e, self.platz, self.war_offen, self.fertig, i = f, e, platz, war_offen, False, self.innen
        B.text(i, _t("Ein Geheimfach ist ein zweites, verstecktes Laufwerk im freien Platz von „{0}“. Es bekommt einen eigenen Schlüsselbund. Beim Entsperren entscheidet der "
                     "Schlüsselbund: Der bisherige öffnet wie immer das Laufwerk, der neue das Geheimfach. Von außen ist es nicht zu erkennen, dort steht nur Zufall.")
               .replace("{0}", e.name)).pack(fill="x", pady=(0, 8))
        B.text(i, "Wichtig: Speichere außen danach nur noch wenig. Das Laufwerk zeigt den Platz weiter als frei an; wird er voll, überschreibt es das Geheimfach. Willst du "
                  "außen schreiben, dann hake beim Entsperren „Ein Geheimfach in diesem Laufwerk schützen“ an.", "warn").pack(fill="x", pady=(0, 10))
        k = B.karte(i, "Wie groß?")
        self.gb = tk.StringVar(value=zahl(max(0.1, int(platz * 0.7) / (1 << 30)), 2))
        z, _e = B.feldzeile(k, "Größe (GB):", self.gb, 10, 14, dehnen=False)
        z.dazu(ttk.Label(z, text=_t("höchstens {0}").replace("{0}", groesse(platz)), foreground=theme.farbe("mut")))
        texte = {_t(FS_TEXT[x]): x for x in self._dateisysteme()}
        self.fs_namen, self.fs = texte, tk.StringVar(value=next(iter(texte), ""))
        if len(texte) > 1:
            z = B.Fluss(k); z.pack(fill="x", pady=3)
            z.dazu(ttk.Label(z, text="Dateisystem:", width=14), mit=True)
            z.dazu(ttk.Combobox(z, textvariable=self.fs, state="readonly", width=40, values=list(texte)), links=0)
        k = B.karte(i, "Schlüsselbund für das Geheimfach – ein anderer als außen")
        self.bw = BundWahl(k, mit_staerke=True); self.bw.pack(fill="x")
        self.zusatz = tk.BooleanVar(value=e.lw.format == 6)
        ttk.Checkbutton(k, text="Zusatz-Schichten: Kalyna, Kuznyechik, SM4 und ARIA über S3 legen (langsamer)", variable=self.zusatz).pack(anchor="w", pady=(6, 0))
        k = B.karte(i, "Wiederherstellungsschlüssel für den Notfall (512 Zeichen)", pady=(0, 0))
        self.name = tk.StringVar(value="Notiz")
        self.wh = WhWahl(k, self.name, f.inv, lambda: ({e.buchstabe} if e.buchstabe else (), ""), vorgabe="keiner"); self.wh.pack(fill="x")
        B.hinweis(k, "Eine Datei damit verrät, dass es ein Geheimfach gibt. Darum ist hier „Keinen“ vorgewählt; dann ist der Schlüsselbund der einzige Weg hinein.", pady=(6, 0))
        B.knopfzeile(i, ("Abbrechen", self.destroy, "rechts"), ("Geheimfach anlegen", self._los, "haupt"))
        self.modal()

    def _dateisysteme(self) -> list:
        if not self.f.v.linux: return ["NTFS", "exFAT"]
        from tropfen.laufwerk import linux as X
        return [x for x in X.dateisysteme() if x in FS_TEXT] or ["ext4"]

    def destroy(self):
        super().destroy()
        if not self.fertig:
            self.fertig = True; self.f.w.after(50, lambda: zurueck(self.f, self.e, self.war_offen))

    def _los(self):
        from tropfen.gui.laufwerke import MIN_BITS_LAUFWERK, klartext
        try: menge = int(float(self.gb.get().replace(",", ".")) * (1 << 30))
        except ValueError: menge = 0
        if not 80 << 20 <= menge <= self.platz:
            messagebox.showerror("Geheimfach", _t("Bitte eine Größe zwischen 0,08 GB und dem Höchstwert angeben."), parent=self); return
        try: bund = self.bw.bund()
        except ValueError as ex: messagebox.showerror("Schlüsselbund", klartext(ex), parent=self); return
        if self.bw.bits() < MIN_BITS_LAUFWERK:
            messagebox.showerror("Schlüsselbund", _t("Dieser Schlüsselbund ist zu schwach für ein Laufwerk."), parent=self); return
        try: ab = self.wh.ablage()
        except ValueError as ex: messagebox.showerror("Wiederherstellungsschlüssel", str(ex), parent=self); return
        if not ab.mit_wh and not messagebox.askyesno("Ohne Wiederherstellungsschlüssel", _t(
                "Ohne Wiederherstellungsschlüssel geht das Geheimfach NUR mit diesem Schlüsselbund auf. Geht er verloren, sind die Daten für immer weg.") + "\n\n" + _t("Weiter?"),
                parent=self): return
        zusatz, fs = bool(self.zusatz.get()), self.fs_namen.get(self.fs.get(), "")
        self.fertig = True; self.destroy()
        anlegen(self.f, self.e, menge, bund, zusatz, ab, fs, self.war_offen)


def anlegen(f, e, menge: int, bund: dict, zusatz: bool, ab, fs: str, war_offen: bool):
    from tropfen.gui.laufwerke import dauer, wh_zeigen, zahl
    halt, anfang = threading.Event(), time.monotonic()

    def stand(fertig, gesamt):
        sek = time.monotonic() - anfang; rest = sek / fertig * (gesamt - fertig) if fertig else 0
        f._schritt = _t("Freier Platz wird mit Zufall gefüllt: {0} %").replace("{0}", zahl(fertig / max(1, gesamt) * 100)) + (
            _t(", noch ca. {0}").replace("{0}", dauer(rest)) if sek > 5 else "")

    def work():
        try: return f.v.fach_anlegen(e, menge, bund, zusatz, mit_wh=ab.mit_wh, sichern=ab.sichern if ab.mit_wh else None, fs=fs, fortschritt=stand, abbruch=halt.is_set)
        except BaseException as ex:
            ab.zurueck()
            if not e.fach: zurueck(f, e, war_offen, gleich=True)
            if isinstance(ex, InterruptedError): return None
            raise

    def done(r):
        if r is None: return
        if ab.text: wh_zeigen(f.w, "Geheimfach", ab.text, e.buchstabe, ab.pfad if ab.da else "")
        messagebox.showinfo("Geheimfach", _t("Das Geheimfach ist fertig und gerade offen. Lege jetzt hinein, was niemand finden soll. Zum Wechseln: sperren und mit dem anderen Schlüsselbund "
                                             "entsperren."), parent=f.w)
    f._bg("Geheimfach wird angelegt …", work, done, danach=f._liste, still=True, abbruch=halt)


def loeschen(f):
    """Das offene Geheimfach für immer löschen"""
    from tropfen.gui.laufwerke import Eingabe
    e = f._sel()
    if e is None or not e.fach: return
    wort = _t("LÖSCHEN")
    ein = Eingabe.fragen(f.w, "Geheimfach löschen", _t("Alles im Geheimfach ist danach für immer weg. Der äußere Teil bleibt, wie er ist. Zum Bestätigen bitte eintippen: {0}").replace("{0}", wort))
    if " ".join((ein or "").upper().split()) not in {wort.upper(), "LÖSCHEN", "LOESCHEN", "DELETE"}: return
    f._bg("Geheimfach wird gelöscht …", lambda: f.v.fach_loeschen(e), danach=f._liste, still=True)
