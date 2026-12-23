"""3.9.7 Unterschriebene Updates (Groks Prüfung, „high 3“). Geprüft: RSA-Prüfung und Liste gegen feste Fälle (auch typische
   Fälschungen), derselbe öffentliche Schlüssel in App und Plugin, die Regel „einmal unterschrieben, immer unterschrieben“ in
   update.check/sync_extension, dass die Einstellungen dafür wirklich gespeichert werden, und das Werkzeug
   android/selbst-bauen/Unterschreiben.java, das auf dem eigenen PC die fertigen Pakete unterschreibt.
   Aufruf: python3 tests/test_unterschrift397.py"""
import base64, functools, hashlib, json, os, re, shutil, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, ".."); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import release_pruefsummen as RP
from tropfen.data import unterschrift as U, update
fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


def wirft(f, art=Exception):
    try: f()
    except art as e: return str(e) or "?"
    return ""


# ---------------------------------------------------------------- feste Fälle (gleich in discord/test/unterschrift397.mjs)
V = json.load(open(os.path.join(HERE, "vectors", "unterschrift397.json"), encoding="utf-8")); TN = int(V["n"], 16)
D = {}
for f in V["faelle"]:
    daten = b"x" * 70000 if f["gross"] else base64.b64decode(f["daten"]); D[f["name"]] = daten
    if f["soll"] is None: gut = bool(wirft(lambda: U.lesen(daten, f["version"], TN), U.UnterschriftFalsch))
    else: gut = {k: list(v) for k, v in U.lesen(daten, f["version"], TN).items()} == f["soll"]
    ok(gut, ("angenommen: " if f["soll"] else "abgelehnt: ") + f["name"])
ok(wirft(lambda: U.lesen(D["gültig"], "9.9.9"), U.UnterschriftFalsch), "mit dem echten Tropfen-Schlüssel gilt die Test-Unterschrift nicht")
js = open(os.path.join(ROOT, "discord", "src", "unterschrift.js"), encoding="utf-8").read()
ok("".join(re.findall(r'"([0-9a-f]{128})"', js)) == format(U.N, "x") and U.N.bit_length() == 3072 and U.E == 65537, "App und Plugin kennen denselben öffentlichen Schlüssel")

# ---------------------------------------------------------------- Auto-Update: einmal unterschrieben, immer unterschrieben
echt_lesen = U.lesen; U.lesen = functools.partial(echt_lesen, n=TN)
MSI, PLUG, ERW = "Tropfen-9.9.9-windows-x64.msi", "Tropfen.plugin.js", "Tropfen-Browser-Erweiterung-1.2.3-chrome-edge.zip"
h = lambda b: hashlib.sha256(b).hexdigest()
def release(dateien, unterschrift=None):
    inhalt = dict(dateien); inhalt["SHA256SUMS.txt"] = "".join(f"# Stand 2026122214  {n}\n{h(b)}  {n}\n" for n, b in dateien.items()).encode()
    if unterschrift is not None: inhalt[U.NAME] = unterschrift
    geladen = []
    def get(url, timeout=30, limit=1 << 20):
        if url == update.API: return json.dumps({"tag_name": "v9.9.9", "html_url": "https://x/", "assets": [{"name": n, "browser_download_url": "https://t/" + n} for n in inhalt]}).encode()
        geladen.append(url[10:]); return inhalt[url[10:]]
    get.geladen = geladen; return get
DAT = {MSI: MSI.encode(), PLUG: PLUG.encode(), ERW: ERW.encode()}                    # Inhalt = eigener Name, so stehen die Prüfsummen in der Liste
st = {}; i = update.check(st, force=True, get=release(DAT), k="msi")
ok(i["sha256"] == h(MSI.encode()) and not i["ohne_unterschrift"] and "unterschrieben" not in st, "Release ohne Unterschrift, noch nie eine gesehen: wie bisher über SHA256SUMS.txt")
i = update.check(st, force=True, get=release(DAT, D["gültig"]), k="msi")
ok(i["sha256"] == h(MSI.encode()) and i["stand"] == 2026122214 and st["unterschrieben"] is True, "gültige Unterschrift: Prüfsumme und Stand kommen aus der unterschriebenen Liste, gemerkt")
with tempfile.TemporaryDirectory() as t: ok(open(update.download(i, get=release(DAT), folder=t), "rb").read() == MSI.encode(), "unterschriebenes Paket wird geladen")
i = update.check(st, force=True, get=release(DAT), k="msi")
ok(i["sha256"] is None and i["ohne_unterschrift"] and wirft(lambda: update.download(i, get=release(DAT))), "danach ein Release ohne Unterschrift: nur Hinweis, nichts wird geladen")
BOESE = dict(DAT, **{MSI: b"boese"}); g = release(BOESE, D["gültig"]); i = update.check(st, force=True, get=g, k="msi")
ok(i["sha256"] is None and i["ohne_unterschrift"] and MSI not in g.geladen, "Datei und SHA256SUMS.txt ausgetauscht, alte Unterschrift daneben: nicht einmal geladen")
frisch = {}
ok(wirft(lambda: update.check(frisch, force=True, get=release(DAT, D["Prüfsumme geändert"]), k="msi"), U.UnterschriftFalsch) and not frisch.get("unterschrieben"), "gefälschte Liste: Fehler, auch beim allerersten Mal")
ok(wirft(lambda: update.check({}, force=True, get=release({"Tropfen-9.9.9-windows-x64.msi": b"alt"}, D["leer"]), k="msi"), U.UnterschriftFalsch), "leere Unterschrift-Datei: Fehler statt „keine Unterschrift“")
i = update.check({"unterschrieben": True}, force=True, get=release(dict(DAT, **{"Tropfen-9.9.9-windows-x64-portable.zip": b"p"}), D["gültig"]), k="portable")
ok(i["sha256"] is None and i["ohne_unterschrift"], "Paket fehlt in der unterschriebenen Liste: wartet")
i = update.check({"unterschrieben": True}, force=True, get=release({"Tropfen-9.9.9-android.apk": b"apk"}), k="android")
ok(i["sha256"] == h(b"apk"), "APK: Android prüft die Unterschrift selbst, sie braucht die Liste nicht")
alt = update.VERSION, update.STAND
try:
    update.VERSION = "9.9.9"; update.STAND = 2026122213
    i = update.check({}, force=True, get=release(DAT, D["gültig"]), k="msi"); ok(i and i["gleich"], "gleiche Nummer, neuerer unterschriebener Stand: kommt")
    update.STAND = 2026122214; ok(update.check({}, force=True, get=release(DAT, D["gültig"]), k="msi") is None, "gleicher Stand: nichts zu tun")
    update.STAND = 2026122213; ok(update.check({"unterschrieben": True}, force=True, get=release(DAT), k="msi") is None, "gleiche Nummer ohne Unterschrift: still warten")
finally:
    update.VERSION, update.STAND = alt
with tempfile.TemporaryDirectory() as t:
    for name, sig, state, soll in (("ohne Unterschrift", None, {"unterschrieben": True}, None), ("ausgetauscht", D["gültig"], {}, None)):
        g = release(dict(DAT, **{ERW: b"boese"}), sig); rel = json.loads(g(update.API))
        ok(update.sync_extension(rel, os.path.join(t, "e"), g, state) is soll and ERW not in g.geladen, f"Erweiterungs-Ordner: {name} – nicht geladen")
U.lesen = echt_lesen
with tempfile.TemporaryDirectory() as t:
    for n in (MSI, U.NAME): open(os.path.join(t, n), "wb").write(b"1")
    ok(U.NAME not in RP.schreiben(t, 2026122214), "SHA256SUMS.txt führt UNTERSCHRIFT.txt nicht auf (sie kommt erst danach)")

# ---------------------------------------------------------------- Einstellungen überleben einen Neustart
from tropfen.data import config
from tropfen.gui.app import App
app = type("A", (), {})()
class Var:
    def __init__(s, v): s.v = v
    def get(s): return s.v
app._config = {"update_paket": "a" * 64 + " 2", "update_unterschrieben": True, "schutz_gefragt": True, "updates": "auto", "live_in": "Mikro", "bund_name": "Anna", "s_tempo": "robust", "unbekannt": 1, "sr": 44100}
for k, x in dict(audio_mode="ofdm", auto_fix=True, outFormat="text", spitze="?", sr="48000", bps="1200", f0="kein", f1="2200", show_details=False).items(): setattr(app, k, Var(x))
app._until_val = lambda: 3; app._decoder = lambda: "sp"; app._ofdm_settings = lambda: (_ for _ in ()).throw(ValueError()); app._live = None
app.quick = type("Q", (), {"settings": lambda s: {}})(); app._wav_stufe = lambda: None; app._wav_ri = lambda: 1
w = App._settings_values(app)
with tempfile.TemporaryDirectory() as t:
    p = os.path.join(t, "e.json"); config.save_config(w, p); z = config.load_config(p)
ok(all(z.get(k) == app._config[k] for k in ("update_paket", "update_unterschrieben", "schutz_gefragt", "updates", "live_in", "bund_name")), "gemerkte Werte ohne eigenes Bedienelement gehen beim Speichern nicht mehr verloren")
ok(z["sr"] == 48000 and "f0" not in z and "s_tempo" not in z and "unbekannt" not in z, "Bedienelemente gehen vor, alte und unbekannte Werte nicht")

# ---------------------------------------------------------------- Werkzeug auf dem eigenen PC (Java)
JAVA = os.path.join(ROOT, "android", "selbst-bauen", "Unterschreiben.java"); quelle = open(JAVA, encoding="utf-8").read()
gradle = open(os.path.join(ROOT, "android", "app", "build.gradle.kts"), encoding="utf-8").read()
ok(re.search(r'ALTES_PASSWORT = "([^"]+)"', quelle).group(1) in gradle, "Werkzeug und Android-Bau benutzen dieselben Passwort-Regeln")
ablaeufe = {n: open(os.path.join(ROOT, ".github", "workflows", n), encoding="utf-8").read() for n in os.listdir(os.path.join(ROOT, ".github", "workflows"))} if os.path.isdir(os.path.join(ROOT, ".github")) else {}
ok(not [n for n, y in ablaeufe.items() if "contents: write" in y or "gh release" in y and "upload" in y or "build_pc.py" in y or "gradle" in y or "pypi-publish" in y],
   "GitHub baut keine Pakete und lädt keine hoch – das macht nur der eigene PC")
if not (shutil.which("java") and shutil.which("keytool")):
    print("SKIP Unterschreiben.java: kein Java auf diesem Rechner")
else:
    COMMIT = "6251f834ff4af9d2c146742c86a274b50c5f4108"
    t = tempfile.mkdtemp(prefix="unterschrift-"); src = os.path.join(t, "src"); aus = os.path.join(t, "aus"); os.makedirs(aus)
    for d in ("tropfen/data", "android/keystore"): os.makedirs(os.path.join(src, d))
    jks = os.path.join(src, "android", "keystore", "tropfen.jks")
    subprocess.run(["keytool", "-genkeypair", "-keystore", jks, "-storetype", "JKS", "-storepass", "tropfen-android", "-keypass", "tropfen-android", "-alias", "tropfen",
                    "-keyalg", "RSA", "-keysize", "3072", "-dname", "CN=Test", "-validity", "30"], check=True, capture_output=True)
    der = subprocess.run(["keytool", "-exportcert", "-keystore", jks, "-storepass", "tropfen-android", "-alias", "tropfen"], check=True, capture_output=True).stdout
    p = der.index(b"\x02\x82\x01\x81\x00"); n = int.from_bytes(der[p + 5:p + 5 + 384], "big")
    open(os.path.join(src, "tropfen", "version.py"), "w").write('VERSION = "3.9.7"\nSTAND = 2026122214\n')
    def schluessel(n): open(os.path.join(src, "tropfen", "data", "unterschrift.py"), "w").write('N = int("%s"\n        "%s", 16)\nE = 65537\n' % (format(n, "x")[:200], format(n, "x")[200:]))
    def paket(commit):
        with zipfile.ZipFile(os.path.join(t, "src.zip"), "w") as z: z.writestr("src/x", "1"); z.comment = commit.encode()
    PAKETE = {"Tropfen-3.9.7-windows-x64.msi": b"msi" * 999, "Tropfen-3.9.7-linux-x64.AppImage": b"bild" * 500000, "Tropfen.plugin.js": b"js", "Tropfen-3.9.7-android.apk": b"apk"}
    def ordner(pakete):
        for x in os.listdir(aus): os.remove(os.path.join(aus, x))
        for name, inhalt in pakete.items(): open(os.path.join(aus, name), "wb").write(inhalt)
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "release_pruefsummen.py"), aus], check=True, capture_output=True)
        p = os.path.join(aus, "SHA256SUMS.txt"); s = re.sub(r"# Stand \d{10}", "# Stand 2026122214", open(p, encoding="utf-8").read()); open(p, "w", encoding="utf-8").write(s)
    ziel = os.path.join(aus, "UNTERSCHRIFT.txt")
    def lauf():
        r = subprocess.run(["java", JAVA, src, os.path.join(t, "src.zip"), aus], capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout + r.stderr, (U.lesen(open(ziel, "rb").read(), "3.9.7", n) if os.path.exists(ziel) else None)
    schluessel(n); paket(COMMIT); ordner(PAKETE)
    rc, text, liste = lauf()
    ok(rc == 0 and liste == {k: (hashlib.sha256(v).hexdigest(), 2026122214) for k, v in PAKETE.items() if not k.endswith(".apk")} and "android.apk" not in text,
       "alle Pakete im Ordner werden unterschrieben (die APK nicht, das prüft Android selbst), Tropfen nimmt die Unterschrift an" + ("" if rc == 0 else " " + text[-300:]))
    ordner(PAKETE); open(os.path.join(aus, "Tropfen.plugin.js"), "ab").write(b"!")
    rc, text, liste = lauf(); ok(rc == 1 and liste is None and "passt nicht" in text, "Datei nach dem Bauen verändert: gar keine Unterschrift")
    ordner(PAKETE); os.remove(os.path.join(aus, "Tropfen.plugin.js"))
    rc, text, liste = lauf(); ok(rc == 1 and liste is None and "liegt aber nicht im Ordner" in text, "Datei fehlt: gar keine Unterschrift")
    ordner(PAKETE); schluessel(n ^ 2); rc, text, liste = lauf()
    ok(rc == 1 and not os.path.exists(ziel) and "passt nicht" in text, "falscher Schlüssel auf dem PC: Fehler statt nutzloser Unterschrift")
    schluessel(n); paket("kein Commit"); rc, text, liste = lauf(); ok(rc == 1 and liste is None and "keinen Commit" in text, "Quelltext ohne Commit: keine Unterschrift")
    ordner({}); paket(COMMIT); rc, text, liste = lauf(); ok(rc == 1 and "kein Paket" in text, "leerer Ordner: verständliche Meldung")
    shutil.rmtree(t, ignore_errors=True)

print("ERGEBNIS: " + ("ALLE OK" if not fails else f"{fails} FEHLER")); sys.exit(bool(fails))
