"""3.9.6: Die Browser-Erweiterung liegt entpackt in einem festen Ordner und wird bei jeder Update-Prüfung auf die
   neueste Version aus dem Release gebracht (nur unterschrieben). Chrome/Edge lädt sie beim nächsten Start neu.
   (3.9.7) Dazu mit echtem Tk: das Fenster „Browser-Erweiterung“ zeigt den Ordner und jeden Schritt; im Hintergrund bleibt es still."""
import hashlib, io, json, os, subprocess, sys, tempfile, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
HEIM = tempfile.mkdtemp(); os.environ["TROPFEN_CONFIG"] = os.path.join(HEIM, "cfg", "einstellungen.json")
sys.path.insert(1, HERE)
import unterschreiben as S; S.einsetzen()
from tropfen.data import update
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n); fails += not c
def zipped(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in files.items(): z.writestr(n, d)
    return b.getvalue()
WEB = {}
def get(url, limit=0, timeout=0):
    if not update.ALLOWED.match(url): raise ValueError("Adresse")
    return WEB[url]
def rel(ver, files, sums=None):
    name = f"Tropfen-Browser-Erweiterung-{ver}-chrome-edge.zip"; data = zipped(files)
    WEB["https://github.com/chaosmax4-hash/tropfen/releases/download/v9/" + name] = data
    WEB["https://github.com/chaosmax4-hash/tropfen/releases/download/v9/SHA256SUMS.txt"] = (sums or f"{hashlib.sha256(data).hexdigest()}  {name}\n").encode()
    WEB["https://github.com/chaosmax4-hash/tropfen/releases/download/v9/UNTERSCHRIFT.txt"] = S.liste("9.9.9", {name: data}, zeilen=sums)
    return {"tag_name": "v9.9.9", "assets": [{"name": n, "browser_download_url": "https://github.com/chaosmax4-hash/tropfen/releases/download/v9/" + n} for n in (name, "SHA256SUMS.txt", "UNTERSCHRIFT.txt", "Tropfen_9_9_9.zip")]}
d = os.path.join(tempfile.mkdtemp(), "Browser-Erweiterung")
v1 = {"manifest.json": json.dumps({"manifest_version": 3, "version": "1.0.7"}), "discord-main.js": "neu", "alt.js": "x"}
ok(update.sync_extension(rel("1.0.7", v1), d, get) == "1.0.7" and update.extension_version(d) == "1.0.7"
   and open(os.path.join(d, "discord-main.js")).read() == "neu", "leerer Ordner: Erweiterung 1.0.7 entpackt")
ok(update.sync_extension(rel("1.0.7", v1), d, get) is None, "gleiche Version: nichts zu tun")
v2 = {"manifest.json": json.dumps({"manifest_version": 3, "version": "1.0.8"}), "discord-main.js": "neuer"}
ok(update.sync_extension(rel("1.0.8", v2), d, get) == "1.0.8" and not os.path.exists(os.path.join(d, "alt.js"))
   and open(os.path.join(d, "discord-main.js")).read() == "neuer", "neuere Version ersetzt den Ordnerinhalt (alte Dateien weg)")
try: update.sync_extension(rel("1.0.9", {"manifest.json": json.dumps({"version": "1.0.9"})}, sums="0" * 64 + "  Tropfen-Browser-Erweiterung-1.0.9-chrome-edge.zip\n"), d, get); ok(False, "Prüfsumme")
except ValueError: ok(update.extension_version(d) == "1.0.8", "falsche Prüfsumme: abgelehnt, Ordner bleibt")
try: update.sync_extension(rel("1.1.0", {"../boese.txt": "x", "manifest.json": json.dumps({"version": "1.1.0"})}), d, get); ok(False, "Pfad")
except ValueError: ok(update.extension_version(d) == "1.0.8" and not os.path.exists(os.path.join(os.path.dirname(d), "boese.txt")), "Pfad außerhalb im Zip: abgelehnt")
ok(update.sync_extension({"tag_name": "v1", "assets": []}, d, get) is None and update.sync_extension(None, d, get) is None, "Release ohne Erweiterung: nichts")
ok(not [n for n in os.listdir(os.path.dirname(d)) if n.startswith(".erweiterung-")], "keine Reste im Ordner daneben")
ok(update.extension_dir().endswith("Browser-Erweiterung"), "fester Ordner: " + update.extension_dir())

# ------------------------------------------------------------------ (3.9.7) Oberfläche
from tropfen.gui import bausteine as B
if sys.platform.startswith("linux"):
    rufe, echt, umwelt = [], subprocess.Popen, dict(os.environ)
    os.environ.update(LD_LIBRARY_PATH="/paket/_internal", LD_LIBRARY_PATH_ORIG="/vorher")
    def popen(befehl, **kw):
        rufe.append((befehl, kw.get("env", {}))); return None
    def fehlt(befehl, **kw): raise FileNotFoundError(befehl[0])
    try:
        subprocess.Popen = popen; gut = B.oeffnen(d)
        ok(gut and rufe[0][0] == ["xdg-open", d] and rufe[0][1].get("LD_LIBRARY_PATH") == "/vorher", "Ordner öffnen: Dateimanager ohne die Bibliotheken aus dem eigenen Paket")
        subprocess.Popen = fehlt; ok(B.oeffnen(d) is False, "kein Dateimanager da: Rückgabe False statt Absturz")
    finally:
        subprocess.Popen = echt; os.environ.clear(); os.environ.update(umwelt)
try:
    import tkinter as tk; from tkinter import ttk; tk.Tk().destroy()
except Exception as e:
    print(f"(ohne Fenster-Prüfung: {e})"); tk = None
if tk is not None:
    from tropfen.data import erweiterungen
    from tropfen.data.config import save_config
    from tropfen.gui import app as A
    save_config({"hinweis_gesehen": True, "updates": "aus", "sprache": "de", "schutz_gefragt": True})
    A.setup_language(); app = A.App()
    o, angebot = os.path.join(HEIM, "x", "Browser-Erweiterung"), {"v": "1.2.0", "fehler": None}
    def check(st, force=False, **_k):
        if angebot["fehler"]: raise angebot["fehler"]
        st["rel"] = rel(angebot["v"], {"manifest.json": json.dumps({"version": angebot["v"]})}); return None
    holen_echt = update.sync_extension
    update.extension_dir, update.check = lambda: o, check
    update.sync_extension = lambda r: holen_echt(r, o, get)
    update.holen = lambda st, *a, **k: (check(st), None, False)
    def pumpe(bis, s=15):
        ende = time.time() + s
        while time.time() < ende and not bis(): app.update(); time.sleep(0.01)
        app.update(); return bis()
    def alle(w):
        aus = [w]
        for x in w.winfo_children(): aus += alle(x)
        return aus
    texte = lambda w: "\n".join(str(x.cget("text")) for x in alle(w) if isinstance(x, (ttk.Label, ttk.Button)) and x.winfo_manager())
    knopf = lambda w, name: next(x for x in alle(w) if isinstance(x, ttk.Button) and str(x.cget("text")) == name)
    app.update()
    t = app.browser_dialog(); app.update(); s0 = texte(t)
    ok("chrome://extensions" in s0 and "Entwicklermodus" in s0 and "noch leer" in s0 and any(isinstance(x, ttk.Entry) and x.get() == o for x in alle(t)),
       "Fenster „Browser-Erweiterung“: Schritte, Ordner zum Ablesen, sagt, dass der Ordner noch leer ist")
    knopf(t, "Neueste Version laden").invoke(); pumpe(lambda: not app._busy_flag and "liegt bereit" in texte(t))
    ok(update.extension_version(o) == "1.2.0" and "Version 1.2.0 liegt bereit." in texte(t) and "von selbst aktuell" not in texte(t),
       "„Neueste Version laden“ füllt den Ordner; bei ausgeschalteten Updates verspricht das Fenster nichts")
    angebot["fehler"] = OSError("kein Netz"); knopf(t, "Neueste Version laden").invoke(); pumpe(lambda: not app._busy_flag and "nicht geklappt" in texte(t))
    ok("Laden hat nicht geklappt" in texte(t) and str(knopf(t, "Neueste Version laden").cget("state")) == "normal", "ohne Internet: klare Meldung, noch einmal versuchen geht")
    angebot["fehler"] = None; t.destroy()
    app._config["updates"] = "auto"; angebot["v"] = "1.3.0"; app._set_status("vorher")
    app.update_check(); pumpe(lambda: update.extension_version(o) == "1.3.0"); pumpe(lambda: False, 0.5)
    ok(update.extension_version(o) == "1.3.0" and app.status.get() == "vorher", "im Hintergrund: Ordner auf 1.3.0 gebracht, ohne eine Meldung, mit der niemand etwas anfangen kann")
    t = app.browser_dialog(); app.update(); ok("Version 1.3.0 liegt bereit." in texte(t) and "von selbst aktuell" in texte(t), "Fenster zeigt den neuen Stand"); t.destroy()
    e = erweiterungen.folder(); os.makedirs(e, exist_ok=True); open(os.path.join(e, "kaputt.json"), "w").write("{")
    A.setup_language("en"); t = app.ext_open(); app.update()
    ok("kaputt.json: Extension is not valid JSON." in texte(t) and "There is no extension yet." in texte(t), "Fenster „Erweiterungen“: Fehler einer Datei in der Sprache der Oberfläche")
    t.destroy(); app.destroy()
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
