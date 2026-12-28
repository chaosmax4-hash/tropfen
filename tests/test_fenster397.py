"""Die neuen Fenster mit ECHTEM Tk (3.9.7): Liste der Schlüsselbunde, „Für wen noch?“, Notfallkarten, Sync-Server auf diesem PC, Reisemodus, Fehler mit
   „Hilfe dazu“ und das Laufzeichen der Seite „Dateien“ (für mehrere, gültig, Notiz, Größe). Danach alle Fenster auf Englisch, Chinesisch und Japanisch:
   Kein sichtbarer Text darf deutsch geblieben sein. Braucht tkinter und einen Bildschirm (Linux: xvfb-run -a python tests/test_fenster397.py)."""
import os, re, sys, tempfile, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.append(os.path.join(HERE, "stubs_full"))
D = tempfile.mkdtemp(prefix="fenster_"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json")
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk
    tk.Tk().destroy()
except Exception as e:
    print(f"ÜBERSPRUNGEN: echtes Tk nicht nutzbar ({type(e).__name__}: {e})"); sys.exit(0)
import numpy as np

from tropfen import i18n
from tropfen.data.config import save_config
save_config({"hinweis_gesehen": True, "updates": "aus", "sprache": "de"})
from tropfen.app import notfallkarte
from tropfen.core import kdf, s3 as S3
from tropfen.data import kontakte, lwbunde, qr, reise, sync, tresor
from tropfen.errors import Verfallen
from tropfen.gui import app as A, bausteine as B, bundliste, kartendlg, reisedlg, serverdlg
from tropfen.laufwerk import ablage, kopf as K
kdf.KDF_ROOT_A2, kdf.KDF_ROOT_SCRYPT, S3.KDF_S3_A2, S3.KDF_S3_SCRYPT = ((1, 8192, 1), (1 << 10, 8, 1)) * 2      # leicht, hier geht es um die Fenster
tresor.konto_dienst = lambda: None
n, meldungen = [0, 0], []
for art in ("showerror", "showinfo", "showwarning"): setattr(messagebox, art, lambda t, m="", _a=art, **k: meldungen.append((_a, str(m))))
FRAGEN = []; messagebox.askyesno = lambda t, m="", **k: FRAGEN.append(str(m)) or True


def ok(c, was):
    n[0] += 1; n[1] += not c; print(("PASS " if c else "FAIL ") + was, flush=True)


P = lambda *x: os.path.join(D, *x)
app = A.App(); app.update(); KD = app._kontakt_dir()
def bis(f, s=60):
    ende = time.time() + s
    while time.time() < ende and not f(): app.update(); time.sleep(0.01)
    app.update(); return bool(f())
def knopf(w, text):
    """Schaltfläche mit dieser Aufschrift irgendwo in w"""
    for x in w.winfo_children():
        if isinstance(x, (ttk.Button, tk.Button)) and str(x.cget("text")) == text: return x
        k = knopf(x, text)
        if k: return k


for name, s in (("Anna", "A"), ("Ben", "B"), ("Zoe", "Z")): kontakte.save(name, *(f"{s}{i}-Kiefer-Wolke-Segel-{i * 7919}" for i in (1, 2, 3)), "", folder=KD)
app.kontakte_refresh(select="Anna"); app.kontakt_use(); app.update()

# ---------------------------------------------------------------- Liste der Schlüsselbunde
d = bundliste.AlleDialog(app, KD); app.update(); T = d.liste.tab; namen = lambda: list(T.get_children())
ok(namen() == ["Anna", "Ben", "Zoe"] and all(str(k.cget("state")) == "disabled" for k in d.knoepfe), "Liste: alle Schlüsselbunde nach Namen, nichts gewählt")
d.liste.sortieren("name"); ok(namen() == ["Zoe", "Ben", "Anna"], "ein Klick auf „Name“ dreht die Reihenfolge um")
d.liste.suche.set("be"); ok(namen() == ["Ben"], "Suchen: nur, was passt"); d.liste.suche.set("")
T.selection_set("Ben"); app.update(); ok(all(str(k.cget("state")) == "normal" for k in d.knoepfe), "gewählt: Knöpfe frei")
simpledialog.askstring = lambda *a, **k: "Anna"
d.umbenennen(); ok("gibt es schon" in d.stand.get() and namen() == ["Zoe", "Ben", "Anna"], f"Umbenennen auf einen vorhandenen Namen geht nicht ({d.stand.get()})")
lwbunde.merken("u-1", "Daten", {"name": "Ben"}); simpledialog.askstring = lambda *a, **k: "Benno"
T.selection_set("Ben"); d.umbenennen(); ok("Benno" in namen() and "Ben" not in namen() and lwbunde.mit("Benno") == ["Daten"], "Umbenennen: Liste und die Laufwerke, die er öffnet, ziehen mit")
T.selection_set("Benno"); d.loeschen(); app.update()
ok(any("öffnet „Daten“" in f for f in FRAGEN) and "Benno" not in namen(), "Löschen warnt: Dieser Schlüsselbund öffnet noch ein Laufwerk")
T.selection_set("Zoe"); d.benutzen(); app.update(); ok(app._bund_name() == "Zoe" and not d.win.winfo_exists(), "Benutzen: eingesetzt, Fenster zu")
app.kontakte_refresh(select="Anna"); app.kontakt_use(); app.update()

# ---------------------------------------------------------------- Seite „Dateien“: für mehrere, gültig, Notiz, Größe
w = app.mehr_open(); app.update(); ok(list(w.liste.tab.get_children()) == ["Zoe"], "„Für wen noch?“ zeigt alle außer dem gerade benutzten")
w.liste.umschalten("Zoe"); ok(w.stand.get() == "1 ausgewählt.", w.stand.get()); w.nehmen(); app.update()
ok(app.mehr_txt.get() == "Auch für: Zoe" and app.datei_mehr == ["Zoe"], "der Knopf sagt, für wen die Datei noch ist")
app.datei_gueltig.set("nur einmal öffnen"); app.datei_notiz.set("Bitte bis Freitag"); app.datei_fuellen.set(True)
with open(P("bild.bin"), "wb") as f: f.write(os.urandom(70_000))
filedialog.askopenfilename = lambda **k: P("bild.bin"); filedialog.asksaveasfilename = lambda **k: P("b.trpf"); filedialog.askopenfilenames = lambda **k: (P("bild.bin"),)
app.file_encrypt(); bis(lambda: os.path.exists(P("b.trpf")) and not app._busy_flag)
from tropfen.core import filecrypt as F
kopf = open(P("b.trpf"), "rb").read(8); os.mkdir(P("aus")); zoe = kontakte.load("Zoe", KD)[0]
r = F.decrypt_file(P("b.trpf"), P("aus"), zoe["s2_master"], zoe["s3_master"], None, master1=zoe["s1_master"])
ok(kopf[4] in (4, 6) and open(r["path"], "rb").read() == open(P("bild.bin"), "rb").read() and r["angaben"] == {"einmal": 1, "notiz": "Bitte bis Freitag"}, "Zoe öffnet die Datei mit ihrem Schlüsselbund und liest die Notiz")
try: F.decrypt_file(P("b.trpf"), P("aus"), zoe["s2_master"], zoe["s3_master"], None, master1=zoe["s1_master"]); ok(False, "zweites Mal")
except Verfallen as e: ok("nur einmal" in str(e), "ein zweites Mal geht es auf diesem Gerät nicht")
app.datei_gueltig.set("immer"); app.datei_notiz.set(""); app.datei_fuellen.set(False); app._mehr_zeigen([])

# ---------------------------------------------------------------- Notfallkarte: drucken, dann vom Bild wieder einlesen
wh = K.wh2_neu(); ablage.schreiben(P("w.txt"), "Büro", "", wh); gezeigt = []
def oeffnen(pfad, eltern=None):
    gezeigt.append((pfad, open(pfad, encoding="utf-8").read())); app.after(200, lambda: knopf(app, "Fertig").invoke()); return True
B.oeffnen = oeffnen; filedialog.askopenfilename = lambda **k: P("w.txt")
d = kartendlg.KartenDialog(app); app.update(); d.wieder(); app.update()
ok(len(gezeigt) == 1 and "Büro" in gezeigt[0][1] and "<script" not in gezeigt[0][1] and gezeigt[0][1].count("<svg") == 2 and not os.path.exists(gezeigt[0][0]),
   "Karte: Seite ohne Skript mit zwei QR-Codes; nach „Fertig“ ist die Datei mit dem Schlüssel wieder weg")
from PIL import Image
teile = notfallkarte.codes(notfallkarte.wieder_karte(wh, "Büro")["zeilen"])
tafel = [np.where(np.kron(np.pad(np.array(qr.encode(x.encode("utf-8"))), 4), np.ones((5, 5), bool)), 20, 235).astype(np.uint8) for x in teile]
h = max(t.shape[0] for t in tafel); Image.fromarray(np.hstack([np.pad(t, ((0, h - t.shape[0]), (0, 0)), constant_values=235) for t in tafel])).save(P("foto.png"))
Image.fromarray(tafel[0]).save(P("halb.png")); Image.fromarray(np.full((300, 300), 230, np.uint8)).save(P("leer.png"))
filedialog.askopenfilenames = lambda **k: (P("foto.png"),); ok(K.wh2_lesen(kartendlg.aus_bild(d.win)) == K.wh2_lesen(wh), "Foto der Karte: Tropfen liest den Schlüssel wieder")
meldungen.clear(); filedialog.askopenfilenames = lambda **k: (P("halb.png"),); ok(kartendlg.aus_bild(d.win) == "" and "fehlt noch QR-Code 2" in meldungen[-1][1], "nur ein Teil fotografiert: sagt, welcher Code fehlt")
filedialog.askopenfilenames = lambda **k: (P("leer.png"),); ok(kartendlg.aus_bild(d.win) == "" and "kein QR-Code" in meldungen[-1][1], "Bild ohne Code: klare Meldung")
d.win.destroy()

# ---------------------------------------------------------------- Sync-Server auf diesem PC
ziel = []; d = serverdlg.ServerDialog(app, KD, lambda url, token: ziel.append((url, token))); app.update()
ok(d.stand.get() == "Der Server ist aus." and str(d.k_start.cget("state")) == "normal" and str(d.k_nehmen.cget("state")) == "disabled", "Server: am Anfang aus")
d.port.set("12"); d.start(); ok("zwischen 1024 und 65535" in d.stand.get(), "falscher Port: Meldung im Fenster")
d.weg.set("https"); d.https.set("https://x/y"); d.port.set("18765"); d.start(); ok("Internet-Adresse" in d.stand.get(), "falsche Internet-Adresse: Meldung im Fenster"); d.weg.set("netz")
d.start(); bis(lambda: app.sync_server.server is not None and d.stand.get() == "Der Server läuft."); url = app.sync_server.url()
ok(re.fullmatch(r"http://[\d.]+:18765/tropfen", url) is not None and url in d.adr.get(), f"gestartet: {url}")
def holen(token):
    q = urllib.request.Request("http://127.0.0.1:18765/tropfen", headers={"Authorization": "Bearer " + token} if token else {})
    try: return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=5).status
    except urllib.error.HTTPError as e: return e.code
ok(holen("") == 401 and holen("falsch") == 401 and holen(d.token) in (200, 404), "nur mit dem Token kommt man hinein")
d.nehmen(); app.update(); ok(ziel == [(url, d.token)] and (sync.load_device(KD).get("server") or {}).get("an") is True, "„Für den Geräte-Sync benutzen“ trägt Adresse und Token ein und merkt es sich")
d = serverdlg.ServerDialog(app, KD, lambda *_a: None); app.update(); d.stopp(); ok(app.sync_server.server is None and d.stand.get() == "Der Server ist aus.", "Anhalten"); d.win.destroy()

# ---------------------------------------------------------------- Reisemodus
neustart = []; app.neustart = lambda: neustart.append(1)
alt = reise.ort; reise.ort = lambda: ""
d = reisedlg.ReiseDialog(app); app.update(); ok(knopf(d.win, "Einschalten und neu starten") is None and knopf(d.win, "Schlüsselbunde schützen…") is None, "fest installiert: erklärt, warum es nicht geht"); d.win.destroy()
os.mkdir(P("stick")); reise.ort = lambda: P("stick", reise.ORDNER)
d = reisedlg.ReiseDialog(app); app.update(); ok(knopf(d.win, "Schlüsselbunde schützen…") is not None or os.environ.get("TROPFEN_CONFIG"), "ohne Passwort: zuerst schützen"); d.win.destroy()
reise.ort = alt

# ---------------------------------------------------------------- Fehler mit „Hilfe dazu“
kapitel = []; app.show_help = lambda k=None: kapitel.append(k)
app.after(300, lambda: knopf(app, "Hilfe dazu").invoke()); app._fail("Datei entschlüsseln", ValueError("Kein Schlüsselbund passt."))
ok(kapitel == [20], f"„Hilfe dazu“ öffnet das passende Kapitel ({kapitel})")

# ---------------------------------------------------------------- alles in den anderen Sprachen: nichts bleibt deutsch
DE = set(i18n._read(os.path.join(i18n.HERE, "en.json"))["texte"])
def texte(w):
    """Was wirklich dasteht: direkt bei Tk gefragt (cget gibt den deutschen Ursprung zurück)"""
    try: t = str(w.tk.call(w._w, "cget", "-text"))
    except tk.TclError: t = ""
    if t.strip(): yield t
    for x in w.winfo_children(): yield from texte(x)
def fenster():
    yield "Liste", bundliste.AlleDialog(app, KD).win
    yield "Für wen noch", bundliste.WahlDialog(app, KD, [], "Anna", lambda _n: None).win
    yield "Notfallkarte", kartendlg.KartenDialog(app).win
    yield "Server", serverdlg.ServerDialog(app, KD, lambda *_a: None).win
    yield "Reisemodus", reisedlg.ReiseDialog(app).win
    from tropfen.gui import korbdlg, signdlg, syncdlg, teildlg, tresordlg
    for name, f in (("Schützen", lambda: tresordlg.SchutzDialog(app, app._auto_dir)), ("Geräte-Sync", lambda: syncdlg.SyncDialog(app, KD)), ("Papierkorb", lambda: korbdlg.KorbDialog(app, KD)),
                    ("Unterschriften", lambda: signdlg.SignaturDialog(app, KD)), ("Aus Teilen", lambda: teildlg.ZusammenDialog(app)), ("Dateien prüfen", app.pruefen_open)):
        x = f(); yield name, getattr(x, "win", x)
app.destroy()
for lang in ("en", "zh", "ja"):
    save_config({"hinweis_gesehen": True, "updates": "aus", "sprache": lang})
    if lang == "en": A.setup_language(lang)                                    # hängt die Übersetzung an Tk, das geht nur einmal
    else: i18n.set_language(lang)
    app = A.App(); app.update(); tab = i18n._read(os.path.join(i18n.HERE, lang + ".json"))["texte"]; offen = []
    for name, f in [("Hauptfenster", app), *fenster()]:
        app.update()
        for t in texte(f):
            if t in DE and tab[t] != t: offen.append((name, t[:60]))
            elif re.search(r"[äöüßÄÖÜ]", t) and not re.search(r"ÖLLERS55|„“", t): offen.append((name, t[:60]))
        if f is not app: f.destroy()
    ok(not offen, f"{lang}: kein sichtbarer Text ist deutsch geblieben {offen[:4]}"); app.destroy()
i18n.set_language("de")
import shutil; shutil.rmtree(D, ignore_errors=True)
print(f"\n{n[1]} FEHLER" if n[1] else f"\nALLE {n[0]} OK"); sys.exit(bool(n[1]))
