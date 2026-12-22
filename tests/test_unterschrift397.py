"""3.9.7 Unterschriebene Updates (Groks Prüfung, „high 3“). Geprüft: RSA-Prüfung und Liste gegen feste Fälle (auch typische
   Fälschungen), derselbe öffentliche Schlüssel in App und Plugin, die Regel „einmal unterschrieben, immer unterschrieben“ in
   update.check/sync_extension, dass die Einstellungen dafür wirklich gespeichert werden, und das Werkzeug
   android/selbst-bauen/Unterschreiben.java mit einem echten Herkunftsnachweis von GitHub (tests/vectors/nachweis397.json)
   gegen einen Test-Server.   Aufruf: python3 tests/test_unterschrift397.py"""
import base64, functools, hashlib, http.server, json, os, re, shutil, subprocess, sys, tempfile, threading, zipfile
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
for y in ("pc-pakete.yml", "release.yml"):
    t = open(os.path.join(ROOT, ".github", "workflows", y), encoding="utf-8").read()
    ok("inputs.quelle" not in t and t.count("actions/checkout@") == t.count("ref: ${{ github.sha }}"), f"{y}: gebaut wird genau der Commit, den der Herkunftsnachweis nennt")
if not (shutil.which("java") and shutil.which("keytool")):
    print("SKIP Unterschreiben.java: kein Java auf diesem Rechner")
else:
    COMMIT, NACHWEIS = "6251f834ff4af9d2c146742c86a274b50c5f4108", json.load(open(os.path.join(HERE, "vectors", "nachweis397.json"), encoding="utf-8"))
    aussage = json.loads(base64.b64decode(NACHWEIS["attestations"][0]["bundle"]["dsseEnvelope"]["payload"]))
    BELEGT = {s["name"]: s["digest"]["sha256"] for s in aussage["subject"]}
    antwort = {"nachweis": NACHWEIS, "summen": {}}
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            p, b = self.path, None
            if p == "/chaosmax4-hash/tropfen/releases/download/v3.9.7/SHA256SUMS.txt" and antwort["summen"] is not None:
                b = "".join(f"# Stand 2026122214  {n}\n{s}  {n}\n" for n, s in antwort["summen"].items()).encode()
            elif p.startswith("/repos/chaosmax4-hash/tropfen/attestations/sha256:") and p.rsplit(":", 1)[1] in BELEGT.values(): b = json.dumps(antwort["nachweis"]).encode()
            self.send_response(200 if b is not None else 404); self.send_header("Content-Length", str(len(b or b""))); self.end_headers(); self.wfile.write(b or b"")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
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
    env = dict(os.environ, TROPFEN_TEST_WEB=f"http://127.0.0.1:{srv.server_port}", TROPFEN_TEST_API=f"http://127.0.0.1:{srv.server_port}")
    ziel = os.path.join(aus, "UNTERSCHRIFT.txt")
    def lauf():
        if os.path.exists(ziel): os.remove(ziel)
        r = subprocess.run(["java", JAVA, src, os.path.join(t, "src.zip"), aus], capture_output=True, text=True, env=env, timeout=120)
        return r.returncode, r.stdout + r.stderr, (U.lesen(open(ziel, "rb").read(), "3.9.7", n) if os.path.exists(ziel) else None)
    schluessel(n); paket(COMMIT); antwort["summen"] = dict(BELEGT, **{"Tropfen-3.9.7-macos-x64.dmg": "0" * 64, "Tropfen-3.9.7-android.apk": "1" * 64})
    rc, text, liste = lauf()
    ok(rc == 0 and liste == {k: (v, 2026122214) for k, v in BELEGT.items()} and "macos-x64.dmg  - kein Herkunftsnachweis" in text and "android.apk" not in text,
       "echter GitHub-Nachweis: genau die belegten Pakete werden unterschrieben, Tropfen nimmt die Unterschrift an" + ("" if rc == 0 else " " + text[-300:]))
    paket("0" * 40); rc, text, liste = lauf()
    ok(rc == 3 and liste is None and "aus anderem Commit" in text, "Pakete aus einem anderen Commit: keine Unterschrift")
    paket(COMMIT); MSI7 = "Tropfen-3.9.7-windows-x64.msi"; antwort["summen"] = {"Tropfen-3.9.7-windows-x86.msi": BELEGT[MSI7]}
    rc, text, liste = lauf(); ok(rc == 3 and liste is None and "nennt diese Datei nicht" in text, "Datei unter anderem Namen angeboten: keine Unterschrift")
    antwort["summen"] = {MSI7: BELEGT[MSI7]}
    def anders(f): b = json.loads(json.dumps(NACHWEIS)); f(b["attestations"][0]["bundle"]); antwort["nachweis"] = b; return lauf()
    def nutz(b): e = b["dsseEnvelope"]; e["payload"] = base64.b64encode(base64.b64decode(e["payload"]).replace(b"github-hosted", b"github-Hosted")).decode()
    rc, text, liste = anders(nutz); ok(rc == 3 and "Unterschrift des Nachweises" in text, "veränderter Nachweis: keine Unterschrift")
    rc, text, liste = anders(lambda b: b["verificationMaterial"]["tlogEntries"][0].update(integratedTime="1700000000"))
    ok(rc == 3 and "Nachweis ungueltig" in text, "Zeitangabe außerhalb der Zertifikatsdauer: keine Unterschrift")
    rc, text, liste = anders(lambda b: b["verificationMaterial"]["certificate"].update(rawBytes=base64.b64encode(der).decode()))
    ok(rc == 3 and "Nachweis ungueltig" in text, "selbst gemachtes Zertifikat statt Sigstore: keine Unterschrift")
    antwort["nachweis"] = NACHWEIS; schluessel(n ^ 2); rc, text, liste = lauf()
    ok(rc == 1 and not os.path.exists(ziel) and "passt nicht" in text, "falscher Schlüssel auf dem PC: Fehler statt nutzloser Unterschrift")
    schluessel(n); antwort["summen"] = None; rc, text, liste = lauf(); ok(rc == 3 and "noch keine SHA256SUMS" in text, "Release noch nicht fertig: verständlicher Hinweis")
    srv.shutdown(); shutil.rmtree(t, ignore_errors=True)

print("ERGEBNIS: " + ("ALLE OK" if not fails else f"{fails} FEHLER")); sys.exit(bool(fails))
