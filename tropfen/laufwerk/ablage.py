"""(3.9.7) Wohin kommt der Wiederherstellungsschlüssel? Orte vorschlagen, den gewählten prüfen, die Datei schreiben und gleich wieder lesen.

Gespeichert wird er, BEVOR Tropfen etwas verschlüsselt (sichern=… in dienst.py). Geht das nicht, bleibt alles, wie es war."""
import os, re, sys, time

from tropfen.data.fileio import privat_machen
from tropfen.errors import klartext
from tropfen.i18n import t as _t
from tropfen.laufwerk import kopf as K

WIN = sys.platform.startswith("win")


def _bekannt(name: str) -> str:
    """Ordner „Dokumente“ oder „Schreibtisch“ des Benutzers – dort, wo er wirklich liegt (auch verschoben oder in einer anderen Sprache)."""
    if WIN:
        import ctypes
        buf = ctypes.create_unicode_buffer(300)
        nr = {"DOCUMENTS": 5, "DESKTOP": 0x10}[name]
        return buf.value if ctypes.windll.shell32.SHGetFolderPathW(None, nr, None, 0, buf) == 0 else ""
    heim = os.path.expanduser("~")
    try:
        with open(os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(heim, ".config"), "user-dirs.dirs"), encoding="utf-8") as f:
            m = re.search(rf'^XDG_{name}_DIR="(.+)"', f.read(), re.M)
        if m: return m.group(1).replace("$HOME", heim)
    except (OSError, UnicodeDecodeError):
        pass
    return heim


def orte(inv: dict = None) -> list:
    """Vorschläge: Dokumente, Schreibtisch und alles, was über USB angeschlossen ist. inv: Bestand von windows.inventar(). Am Handy: Dokumente, Downloads,
       Speicherkarte – der eigene Ordner der App ist dort für niemanden zu sehen."""
    if hasattr(sys, "getandroidapilevel") or "ANDROID_ROOT" in os.environ:
        innen = os.environ.get("TROPFEN_SPEICHER") or "/storage/emulated/0"; out = [os.path.join(innen, n) for n in ("Documents", "Download")]
        try: out += [os.path.join("/storage", n) for n in sorted(os.listdir("/storage")) if re.fullmatch(r"[0-9A-F]{4}-[0-9A-F]{4}", n)]
        except OSError: pass
        return [o for o in out if os.path.isdir(o) and os.access(o, os.W_OK)]
    out = [_bekannt("DOCUMENTS"), _bekannt("DESKTOP")]
    if WIN:
        out += [p["Letter"] + ":\\" for d in (inv or {}).get("disks", []) if d.get("Bus") == "USB" for p in d["Teile"]
                if p.get("Letter") and p.get("FS") and not p.get("Tropfen")]
    else:
        for eltern in ("/media/" + os.path.basename(os.path.expanduser("~")), "/run/media/" + os.path.basename(os.path.expanduser("~"))):
            try: out += [os.path.join(eltern, n) for n in sorted(os.listdir(eltern))]
            except OSError: pass
    return list(dict.fromkeys(o for o in out if o and os.path.isdir(o)))


def datei_name(name: str) -> str:
    """„Tropfen-Wiederherstellungsschluessel-Daten.txt“ – ohne Zeichen, die ein Dateisystem nicht nimmt."""
    rein = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "-", name).strip(" .-")[:60] or "Tropfen"
    return _t("Tropfen-Wiederherstellungsschluessel") + "-" + rein + ".txt"


def vorschlag(ordner: str, name: str) -> str:
    """Freier Dateiname in diesem Ordner: Der Schlüssel eines anderen Laufwerks darf nie überschrieben werden."""
    stamm, endung = os.path.splitext(os.path.join(ordner, datei_name(name)))
    n, p = 1, stamm + endung
    while os.path.lexists(p):
        n, p = n + 1, f"{stamm}-{n + 1}{endung}"
    return p


def _in(pfad: str, ordner: str) -> bool:
    a, b = os.path.normcase(os.path.abspath(pfad)), os.path.normcase(os.path.abspath(ordner)).rstrip("\\/")
    return a == b or a.startswith(b + os.sep)


def pruefen(pfad: str, buchstaben=(), ordner: str = "") -> tuple:
    """(Fehler, Hinweis) zu diesem Ort, beide verständlich und meist leer. buchstaben: Laufwerke, die gerade verschlüsselt werden (dort käme
       man an den Schlüssel nicht mehr heran), ordner: ebenso ein Ordner."""
    pfad = (pfad or "").strip()
    if not pfad or not os.path.isabs(pfad): return _t("Bitte wählen, wo der Wiederherstellungsschlüssel hin soll."), ""
    lw = pfad[0].upper() if pfad[1:2] == ":" else ""
    if lw and lw in buchstaben:
        return _t("{0}: wird gerade selbst verschlüsselt. Dort wäre der Schlüssel genau dann weg, wenn du ihn brauchst. Bitte einen anderen Ort "
                  "wählen.").replace("{0}", lw), ""
    if ordner and _in(pfad, ordner): return _t("Das liegt in dem Ordner, der gerade verschlüsselt wird. Bitte einen anderen Ort wählen."), ""
    if not os.path.isdir(os.path.dirname(pfad)): return _t("Diesen Ordner gibt es nicht: {0}").replace("{0}", os.path.dirname(pfad)), ""
    if os.path.lexists(pfad): return _t("Diese Datei gibt es schon. Tropfen überschreibt sie nicht, bitte einen anderen Namen nehmen."), ""
    from tropfen.laufwerk.ordner import _wolke
    if _wolke(os.path.dirname(pfad)):
        return "", _t("Dieser Ordner wird in die Cloud hochgeladen. Wer dort hineinkommt, hat dann auch diesen Schlüssel.")
    return "", ""


def schreiben(pfad: str, name: str, was: str, wh: str):
    """Schlüssel als Textdatei ablegen (nie eine vorhandene überschreiben, nur für dich lesbar), wirklich auf den Datenträger bringen, wieder
       lesen, vergleichen."""
    zeilen = [_t("Tropfen-Laufwerk: {0}").replace("{0}", name)] + ([was] if was else []) + [time.strftime("%Y-%m-%d %H:%M"), "",
              _t("Wiederherstellungsschlüssel (512 Zeichen):"), wh, "",
              _t("Zum Entsperren: Fenster „Laufwerke“, dort „Entsperren…“, dann „Aus Datei…“ und diese Datei wählen.")]
    angelegt = False
    try:
        with open(pfad, "x", encoding="utf-8", opener=lambda p, art: os.open(p, art, 0o600)) as f:
            angelegt = True
            privat_machen(pfad)                                   # VOR dem Inhalt: Windows kennt 0600 nicht, dort setzt das die Zugriffsliste
            f.write("\n".join(zeilen) + "\n")
            f.flush()
            os.fsync(f.fileno())
        with open(pfad, encoding="utf-8") as f:
            if K.wh2_aus_text(f.read()) != K.wh2_lesen(wh): raise OSError(_t("In der Datei steht etwas anderes."))
    except OSError as ex:
        if angelegt:                                              # halb geschrieben (Stick voll oder abgezogen)
            try: os.remove(pfad)
            except OSError: pass
        raise OSError(_t("Der Wiederherstellungsschlüssel ließ sich nicht speichern: {0}").replace("{0}", _t(klartext(ex)))) from ex


def wofuer(text: str) -> str:
    """Name des Laufwerks aus einer Datei, die schreiben() angelegt hat (erste Zeile „Tropfen-Laufwerk: Name“, in jeder Sprache) – sonst „“."""
    m = re.match(r"\s*[^:：\n]{3,60}[:：][ \t]*(\S[^\n]*)", text)
    return m.group(1).strip()[:100] if m else ""


class Ablage:
    """Was mit dem Wiederherstellungsschlüssel eines neuen Laufwerks passiert. art: „datei“ (nach pfad), „zeigen“ oder „keiner“."""

    def __init__(self, art: str = "zeigen", pfad: str = "", name: str = "", was: str = ""):
        self.art, self.pfad, self.name, self.was = art, pfad, name, was
        self.text, self.da = "", False

    @property
    def mit_wh(self) -> bool: return self.art != "keiner"

    def sichern(self, text: str):
        self.text = text
        if self.art == "datei":
            schreiben(self.pfad, self.name, self.was, text)
            self.da = True

    def zurueck(self):
        """Es wurde doch nichts verschlüsselt: Eine Datei mit einem Schlüssel, der nichts öffnet, würde nur verwirren."""
        self.text = ""
        if self.da:
            self.da = False
            try: os.remove(self.pfad)
            except OSError: pass
