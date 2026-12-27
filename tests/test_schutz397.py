"""3.9.7: Schutz beim Benutzen – Originale löschen (data/loeschen.py, app/stapel.py), Zwischenablage (gui/ablage.py), von selbst sperren
(gui/wache.py), Laufwerke von selbst sperren und Kopf-Sicherung (gui/lwschutz.py). Braucht einen Bildschirm (xvfb-run)."""
import json, os, shutil, stat, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
import tkinter as tk
from tropfen import resources
from tropfen.app import stapel
from tropfen.core import filecrypt as F, kdf, s3 as S3
from tropfen.data import kontakte, loeschen, tresor
from tropfen.data.config import load_config, save_config
kdf.KDF_ROOT_A2, kdf.KDF_ROOT_SCRYPT, S3.KDF_S3_A2, S3.KDF_S3_SCRYPT = ((1, 8192, 1), (1 << 10, 8, 1)) * 2      # die langsame Ableitung prüfen andere Tests
n = fails = 0


def ok(c, was):
    global n, fails
    n += 1; print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c


def fehler(f, *a, **k):
    try: f(*a, **k); return ""
    except (OSError, ValueError, RuntimeError) as e: return str(e) or type(e).__name__


W = os.path.join(D, "w"); os.makedirs(W); K = ("a1", "a2", "a3", None)
def datei(name, inhalt=b"Geheimer Inhalt " * 999):
    p = os.path.join(W, name); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f: f.write(inhalt)
    return p


# ---------------------------------------------------------------- Löschen
p = datei("a.txt"); echt, rest = os.remove, []
def zuschauen(q):                                           # im letzten Augenblick nachsehen, was noch darin steht (Windows: Eine offene Datei ließe sich nicht löschen)
    with open(q, "rb") as f: rest.append(f.read())
    echt(q)
os.remove = zuschauen
try: r = loeschen.weg(p)
finally: os.remove = echt
rest = b"".join(rest)
ok(r is True and not os.path.exists(p) and len(rest) == 999 * 16 and b"Geheim" not in rest, "löschen: der alte Inhalt ist vorher überschrieben")
p = datei("b.txt"); q = os.path.join(W, "zweiter Name.txt"); os.link(p, q); ok(loeschen.weg(p) is False and open(q, "rb").read().startswith(b"Geheim"), "zweiter Name für dieselbe Datei: der bleibt heil, nichts wird überschrieben"); os.remove(q)
p = datei("c.txt"); q = os.path.join(W, "link"); ok("keine normale" in fehler(loeschen.weg, W), "Ordner: nicht anfassen")
try: os.symlink(p, q)
except OSError: pass
if os.path.islink(q): ok("keine normale" in fehler(loeschen.weg, q) and os.path.exists(p) and os.path.islink(q), "Verknüpfungen: nicht anfassen"); os.remove(q)
else: print("SKIP Verknüpfungen: dürfen hier nicht angelegt werden")
os.chmod(p, 0o400); ok(loeschen.weg(p) and not os.path.exists(p), "schreibgeschützte Datei"); p = datei("leer", b""); ok(loeschen.weg(p) and os.listdir(W) == [], "leere Datei; kein Rest im Ordner")
ok(loeschen.dreht(W) in (True, False, None) and loeschen.dreht(os.path.join(D, "gibt es nicht")) is None, "Festplatte oder SSD: eine Antwort oder „weiß nicht“")

# ---------------------------------------------------------------- mehrere Dateien, Originale danach löschen
Z = os.path.join(D, "ziel"); os.makedirs(Z); a, b = datei("eins.txt", b"1" * 5000), datei("zwei.bin", os.urandom(70000)); datei("ordner/x.txt", b"X"); datei("ordner/unter/y.txt", b"Y"); o = os.path.join(W, "ordner"); inhalt = open(b, "rb").read()
open(os.path.join(Z, "eins.txt.trpf"), "w").write("schon da"); r = stapel.verschluesseln([a, os.path.join(W, "fehlt"), b, o], Z, *K, loesche=True)
ok(len(r["fertig"]) == 3 and len(r["fehler"]) == 1 and r["fehler"][0][0].endswith("fehlt") and r["geloescht"] == 4, "vier Aufträge: drei gehen, der eine Fehler hält sie nicht auf, vier Originale gelöscht")
ok(open(os.path.join(Z, "eins.txt.trpf")).read() == "schon da" and os.path.basename(r["fertig"][0][1]) == "eins.txt (2).trpf" and not any(map(os.path.exists, (a, b, o))), "nichts überschrieben; Originale und der leere Ordner sind weg")
r2 = stapel.entschluesseln([z for _q, z in r["fertig"]], W, [("falsch", "x", "y", "z", None), ("richtig", *K)]); ok(len(r2["fertig"]) == 3 and open(b, "rb").read() == inhalt and open(os.path.join(o, "unter", "y.txt")).read() == "Y", "alles wieder da, der passende Schlüsselbund wird gefunden")
echt = stapel.encrypt_file


def betrogen(src, dst, *k, **o_):
    """Ein Fehler beim Schreiben: in der verschlüsselten Datei steht etwas anderes."""
    fremd = datei("fremd.tmp", b"2" * os.path.getsize(src)); i = echt(fremd, dst, *k, **o_); os.remove(fremd); return i


stapel.encrypt_file = betrogen; r = stapel.verschluesseln([a], Z, *K, loesche=True); stapel.encrypt_file = echt; ok(r["geloescht"] == 0 and "Vergleich" in r["fehler"][0][1] and open(a, "rb").read() == b"1" * 5000, "stimmt der Vergleich nicht, bleibt das Original")
v = stapel.vergleichen


def geaendert(*k): v(*k); open(a, "ab").write(b"neu")


stapel.vergleichen = geaendert; r = stapel.verschluesseln([a], Z, *K, loesche=True); stapel.vergleichen = v; ok("gerade geändert" in r["fehler"][0][1] and open(a, "rb").read().endswith(b"neu"), "währenddessen geändert: das Original bleibt")
g = stapel.ordner_plan(o); t = os.path.join(Z, "o.trpf"); stapel.encrypt_folder(o, t, *K, geplant=g); neu = datei("ordner/neu.txt", b"nach dem Verschluesseln"); r = stapel.ordner_loeschen(o, g, t, *K); ok(r["geloescht"] == 2 and os.path.exists(neu) and not os.path.exists(os.path.join(o, "unter")), "Ordner: gelöscht wird genau, was im Archiv ist – Neues bleibt")
j = resources.Job(None, "x"); j.cancel(); abgebrochen = False
try:
    with resources.running(j): stapel.verschluesseln([a], Z, *K, loesche=True)
except resources.Cancelled: abgebrochen = True
ok(abgebrochen and os.path.exists(a) and not any(x.endswith(".tmp") for x in os.listdir(Z)), "abgebrochen: das Original bleibt, nichts Halbes liegt herum")

# ---------------------------------------------------------------- Fenster: Zwischenablage und von selbst sperren
save_config({"hinweis_gesehen": True, "updates": "aus", "sprache": "de", "ui_modus": "hell", "schutz_gefragt": True, "ablage_leeren": 20})
from tropfen.gui import ablage, app as A, lwschutz, wache
A.setup_language(); app = A.App(); app.update()


def pump(t=0.3):
    e = time.time() + t
    while time.time() < e: app.update(); time.sleep(0.01)


def liegt():
    try: return app.clipboard_get()
    except tk.TclError: return ""


ok(ablage.sekunden() == 20 and "20 Sekunden" in ablage.satz(), "Zwischenablage: Zeit aus den Einstellungen")
echt, ablage.sekunden = ablage.sekunden, lambda: 1
ablage.geheim(app, "streng geheim"); pump(0.2); da = liegt(); pump(1.2); ok(da == "streng geheim" and liegt() == "", "Geheimes verschwindet nach der Zeit von selbst")
ablage.geheim(app, "geheim 2"); pump(0.1); app.clipboard_clear(); app.clipboard_append("Einkaufszettel"); pump(1.2); ok(liegt() == "Einkaufszettel", "inzwischen etwas anderes kopiert: bleibt")
ablage.geheim(app, "geheim 3"); pump(0.6); ablage.geheim(app, "geheim 4"); pump(0.7); ok(liegt() == "geheim 4", "neu kopiert: die Uhr beginnt von vorn"); ablage.leeren(); ok(liegt() == "", "sofort löschen (beim Sperren)")
ablage.sekunden = lambda: 0; ablage.geheim(app, "bleibt"); pump(1.2); ok(liegt() == "bleibt" and ablage.satz() == "", "„nie“: bleibt liegen"); ablage.sekunden = echt

w = app.wache; ordner, PW = app._auto_dir, "treppe-wolke-geige-salz-mond"; kontakte.save("Anna", "A1-geheim", "A2-geheim", "A3-geheim", "", folder=app._kontakt_dir())
tresor.KDF_T, tresor.KDF_M = 1, 8192; tresor.einrichten(ordner, passwort=PW); app.kontakte_refresh(select="Anna"); app.kontakt_use(); app.input.insert("1.0", "mein Entwurf"); app._config["sperren_nach"] = 2; ablage.geheim(app, "geheim 5")
takt = lambda: (w._takt(), pump(0.1)); w._eingabe = time.time() - 60; takt(); ok(not w.zu, "eine Minute ohne Eingabe: noch offen"); w._eingabe = time.time() - 121; app._busy_flag = True; takt(); app._busy_flag = False; ok(not w.zu, "während Tropfen rechnet, zählt die Zeit nicht")
w._eingabe = time.time() - 121; takt(); ok(w.zu and tresor.zustand(ordner) == "zu" and app.master1.get() == "" and liegt() == "" and kontakte.list_all(app._kontakt_dir()) == [], "zwei Minuten: gesperrt – Schlüsselbunde zu, Felder und Zwischenablage leer")
ok(app.input.get("1.0", "end-1c") == "mein Entwurf" and str(w.bild) and w.bild.winfo_ismapped(), "der Entwurf ist nur verdeckt"); from tropfen.gui import tresordlg
geoeffnet = []; echt_d, tresordlg.OeffnenDialog = tresordlg.OeffnenDialog, lambda *a_: geoeffnet.append(a_); w.entsperren(); pump(); ok(len(geoeffnet) == 1 and w.zu, "entsperren fragt nach dem Passwort"); tresor.oeffnen(PW, ordner); w._auf(); pump(); tresordlg.OeffnenDialog = echt_d
ok(not w.zu and app.master1.get() == "A1-geheim" and app.input.get("1.0", "end-1c") == "mein Entwurf", "entsperrt: derselbe Schlüsselbund, der Entwurf ist noch da")
app._config["sperren_nach"] = 0; w._eingabe = 0; takt(); ok(not w.zu, "„nie“: sperrt nicht"); app._config["sperren_bildschirm"] = True; w._nachsehen = lambda: None; w._gesperrt = True; takt(); ok(w.zu, "Bildschirm gesperrt: Tropfen auch"); tresor.oeffnen(PW, ordner); w._auf()
w._gesperrt = False; w._blick = time.time() - 120; takt(); ok(w.zu, "nach dem Ruhezustand auch"); lief = []; w.spaeter(lambda: lief.append(1)); ok(lief == [], "was gesperrt nicht geht, wartet"); tresor.oeffnen(PW, ordner); w._auf(); pump(); ok(lief == [1] and not w.zu, "und läuft nach dem Entsperren")
from tropfen.data import bildschirm; ok(bildschirm.gesperrt() in (True, False, None) and (bildschirm.ohne_eingabe() is None or bildschirm.ohne_eingabe() >= 0), "Bildschirm und Eingabe: das System antwortet oder „weiß nicht“")
app._on_close()

# ---------------------------------------------------------------- Laufwerke von selbst sperren, Kopf-Sicherung
class Kopf(dict): pass


class Eintrag:
    def __init__(self, name, wandelt=False):
        self.name, self.eingebunden, self.buchstabe, self.vordner = name, True, "", None
        self.lw = type("L", (), {"offen": True, "wandelt": wandelt, "kopf": {"uuid": "u-" + name, "slots": [{"salt": name}]}})(); self.pause = type("P", (), {"is_set": lambda s: False})()


class Verwalter:
    def __init__(self, *e): self.eintraege, self.zu = list(e), []
    def trennen(self, e, erzwingen=False):
        if e.name == "benutzt" and not erzwingen: raise ValueError("Es sind noch Dateien offen.")
        e.eingebunden = False; self.zu.append((e.name, erzwingen))


class Fenster:
    busy, _zu, w = False, False, type("W", (), {"after": lambda s, _ms, fn: fn(), "winfo_children": lambda s: []})()
    def __init__(self, *e): self.v, self.log, self.sicher = Verwalter(*e), [], []
    def _log_bg(self, t): self.log.append(t)
    def _wer_text(self, _b): return ""
    def _pfad(self, _e): return D
    def _bg(self, _t, work, done=None): r = work(); done and done(r)
    def kopf_sichern(self, e): self.sicher.append(e.name)


root = tk.Tk(); root.withdraw(); var = lambda x: type("V", (), {"get": lambda s: x})()
f = Fenster(Eintrag("a"), Eintrag("benutzt"), Eintrag("wird umgewandelt", True)); s = lwschutz.Schutz(f); s._platz = lambda _o: None; s._nachsehen = lambda *_a: None; s.nach, s.mit = var("nach 5 Minuten"), var(False)
s._lage = {"ohne": 200}; s.takt(); ok(f.v.zu == [], "Laufwerke: 200 s ohne Eingabe bei 5 Minuten – offen"); s._lage = {"ohne": 301}; s.takt()
ok(f.v.zu == [("a", False)] and any("benutzt" in x and "offen" in x for x in f.log) and f.v.eintraege[1].eingebunden, "nach 5 Minuten: gesperrt; mit offenen Dateien bleibt es offen und steht im Protokoll; Umwandlung läuft weiter")
f.v.eintraege[0].eingebunden = True; s.takt(); ok(len(f.v.zu) == 1, "gleich danach nicht noch einmal"); s._naechster = 0; s.takt(); ok(len(f.v.zu) == 2, "später wieder"); s.mit, s.nach = var(True), var("nie"); f.v.eintraege[0].eingebunden = True; s._naechster = 0; s._lage = {"gesperrt": True}; s.takt(); ok(len(f.v.zu) == 3, "mit dem Bildschirm")
f.v.eintraege[0].eingebunden = True; s._naechster = 0; s._lage = {"gesperrt": False}; s.takt(); ok(len(f.v.zu) == 3, "Bildschirm offen: nichts"); antwort = []; lwschutz.messagebox.askyesno = lambda *a_, **k_: (antwort.append(a_), True)[1]
s.alle_sperren(); ok(("benutzt", True) in f.v.zu and len(antwort) == 1 and not any(e.eingebunden for e in f.v.eintraege), "Knopf „alle sperren“: fragt bei offenen Dateien und trennt dann")
k = {"uuid": "u1", "slots": [{"salt": "x"}]}; ok("noch keine" in lwschutz.faellig(k), "Kopf-Sicherung: es gibt noch keine"); lwschutz.gefragt(k); ok(lwschutz.faellig(k) == "" and "noch keine" in lwschutz.faellig(k, time.time() + 31 * 86400), "gefragt: 30 Tage Ruhe"); lwschutz.gesichert(k); ok(lwschutz.faellig(k, time.time() + 99 * 86400) == "", "gesichert: keine Erinnerung mehr")
k["slots"].append({"salt": "y"}); ok("geändert" in lwschutz.faellig(k) and "slots" not in open(lwschutz._pfad()).read(), "Schlüssel geändert: die alte Sicherung ist überholt; gemerkt wird nichts Geheimes")
e = Eintrag("neu"); f = Fenster(e); s = lwschutz.Schutz(f); offen = tk.Toplevel(root); root.update(); spaeter = []
f.w = type("W2", (), {"after": lambda s, _ms, fn: spaeter.append(fn), "winfo_children": lambda s: [offen]})(); s.erinnern(e); ok(f.sicher == [] and len(antwort) == 1 and len(spaeter) == 1, "Tropfen-Fenster offen: Die Frage wartet")
offen.destroy(); f.w = Fenster.w; spaeter[0](); ok(f.sicher == ["neu"] and len(antwort) == 2, "bietet die Sicherung an"); s.erinnern(); ok(len(antwort) == 2, "nur einmal"); s.belegt = {e: (3 << 30, 10 << 30)}; ok("frei" in s.groesse_text(e, 10 << 30) and "7" in s.groesse_text(e, 10 << 30), "Füllstand: " + s.groesse_text(e, 10 << 30))

# ---------------------------------------------------------------- Windows: Ein Virenscanner hält eine Datei kurz fest
from tropfen import resources
def fest(n, art=PermissionError):
    mal = []
    def tun(p):
        mal.append(p)
        if len(mal) <= n: raise art(13, "wird gerade benutzt")
        return len(mal)
    return tun, mal
def versuch(n, art=PermissionError):
    tun, mal = fest(n, art)
    try: return resources.geduldig(tun, "x"), len(mal)
    except OSError as e_: return type(e_).__name__, len(mal)
war = resources.GEDULDIG, resources.GEDULD; resources.GEDULD = (0.001,) * 7; resources.GEDULDIG = True
ok(versuch(0) == (1, 1) and versuch(3) == (4, 4), "Datei kurz festgehalten: Umbenennen und Löschen klappen beim nächsten Versuch"); ok(versuch(99) == ("PermissionError", 8) and versuch(1, FileNotFoundError) == ("FileNotFoundError", 1), "dauerhaft: der Fehler kommt; andere Fehler sofort")
resources.GEDULDIG = False; ok(versuch(1) == ("PermissionError", 1), "Linux und Mac: ein Versuch"); resources.GEDULDIG, resources.GEDULD = war; ok(2.5 < sum(resources.GEDULD) < 3.5 and resources.GEDULDIG == sys.platform.startswith("win"), "unter Windows höchstens rund 3 Sekunden")
root.destroy(); os.chmod(D, stat.S_IRWXU); shutil.rmtree(D)
print(f"\n{'ALLE ' + str(n) + ' OK' if not fails else str(fails) + ' FEHLER'}"); sys.exit(1 if fails else 0)
