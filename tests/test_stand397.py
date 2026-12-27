"""3.9.7 Stand: neue Dateien mit GLEICHER Versionsnummer kommen von selbst („immer aktuelles ziehen“, die Nummer bleibt
   3.9.7). Geprüft: Prüfsummen-Liste mit Stand je Datei (tools/release_pruefsummen.py), versionCode aus einer APK lesen,
   Entscheidung in update.check (gleicher/neuerer/älterer Stand, fremde Datei neuer, alte Listen ohne Stand, nie endlos),
   Android (geladene APK gleicher Nummer), tools/stand.py, Abläufe und Gradle benutzen dieselbe Zahl.
   Aufruf: python3 tests/test_stand397.py"""
import datetime, hashlib, io, json, os, re, struct, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, ".."); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(2, HERE)
import unterschreiben as S; S.einsetzen()
import release_pruefsummen as RP
import stand as ST
from tropfen.data import update
from tropfen.version import STAND, VERSION, stand_text
fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


def manifest(code, typ=0x10, extra=3):
    """Kleines binäres AndroidManifest.xml: Zeichenkettentabelle, Kennungstabelle, <manifest …> mit Attributen"""
    pool = struct.pack("<HHIIIIII", 1, 28, 28, 0, 0, 0, 28, 0)
    ids = [0x01010003 + i for i in range(extra)] + [RP.VERSION_CODE]
    tab = struct.pack("<HHI", 0x0180, 8, 8 + 4 * len(ids)) + struct.pack(f"<{len(ids)}I", *ids)
    attr = b"".join(struct.pack("<IIIHBBI", 0xFFFFFFFF, i, 0xFFFFFFFF, 8, 0, 3, 7) for i in range(extra)) \
        + struct.pack("<IIIHBBI", 0xFFFFFFFF, extra, 0xFFFFFFFF, 8, 0, typ, code)
    kopf = struct.pack("<II", 1, 0xFFFFFFFF) + struct.pack("<II", 0xFFFFFFFF, 9)
    el = struct.pack("<HHHHHH", 20, 20, extra + 1, 0, 0, 0) + attr
    start = struct.pack("<HHI", 0x0102, 16, 8 + len(kopf) + len(el)) + kopf + el
    ganz = pool + tab + start
    return struct.pack("<HHI", 3, 8, 8 + len(ganz)) + ganz


def apk(code):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z: z.writestr("AndroidManifest.xml", manifest(code)); z.writestr("x", str(code))
    return b.getvalue()


# ---------------------------------------------------------------- Prüfsummen-Liste
ok(re.fullmatch(r"20\d\d(0\d|1[0-2])([0-2]\d|3[01])\d\d", str(STAND)) and STAND <= 2100000000 and stand_text(2026122213) == "2026-12-22 13:00 UTC", f"Stand {STAND} = {stand_text()}")
ok(RP.version_code(manifest(STAND)) == STAND and RP.version_code(manifest(3970, 0x11)) == 3970 and RP.version_code(b"\3\0\10\0\10\0\0\0") == 0, "versionCode aus dem binären Manifest einer APK")
d = tempfile.mkdtemp()
def leg(n, data): open(os.path.join(d, n), "wb").write(data)
MSI, ZIPN = f"Tropfen-{VERSION}-windows-x64.msi", f"Tropfen_{VERSION.replace('.', '_')}.zip"
leg(MSI, b"msi 1"); leg(ZIPN, b"zip 1"); leg(f"Tropfen-{VERSION}-android.apk", apk(2026122105)); leg(f"Tropfen-{VERSION}-android-32bit.apk", apk(2026122104))
leg("Tropfen-alt-android.apk", apk(3970))
t1 = RP.schreiben(d, 2026122110); L = RP.lesen(t1)
ok(L[MSI] == (hashlib.sha256(b"msi 1").hexdigest(), 2026122110) and L[f"Tropfen-{VERSION}-android.apk"][1] == 2026122105
   and L[f"Tropfen-{VERSION}-android-32bit.apk"][1] == 2026122105 and L["Tropfen-alt-android.apk"][1] == 0, "Stand je Datei; APKs tragen ihren eigenen (versionCode), uralte APKs keinen")
leg(MSI, b"msi 2")
L = RP.lesen(RP.schreiben(d, 2026122215))
ok(L[MSI][1] == 2026122215 and L[ZIPN][1] == 2026122110, "nur geänderte Dateien bekommen den neuen Stand, unveränderte behalten ihren")
r = subprocess.run(["sha256sum", "-c", "SHA256SUMS.txt"], cwd=d, capture_output=True, text=True)
ok(r.returncode == 0 and "WARNING" not in r.stderr, "sha256sum -c überspringt die Kommentarzeilen " + r.stderr[:80])
alt = {}                                                     # so lesen ältere Tropfen-Versionen die Liste
for line in open(os.path.join(d, "SHA256SUMS.txt"), encoding="utf-8").read().splitlines():
    p = line.split()
    if len(p) == 2: alt[p[1].lstrip("*")] = p[0]
ok(set(alt) == set(L) and all(alt[n] == L[n][0] for n in L), "ältere Tropfen-Versionen lesen dieselbe Liste unverändert")
open(os.path.join(d, "SHA256SUMS.txt"), "w").write(f"{hashlib.sha256(b'zip 1').hexdigest()}  {ZIPN}\n")       # Liste von früher, ohne Stand
L = RP.lesen(RP.schreiben(d, 2026122216))
ok(L[ZIPN][1] == 0 and L[MSI][1] == 2026122216, "Datei aus einer alten Liste ohne Stand: bleibt „unbekannt“ (nichts erfinden)")

# ---------------------------------------------------------------- Entscheidung im Auto-Update
WEB = {}
BASIS = "https://github.com/chaosmax4-hash/tropfen/releases/download/v9/"


def get(url, limit=0, timeout=0):
    if not update.ALLOWED.match(url): raise ValueError("Adresse")
    return WEB[url]


def release(ver, inhalt, staende, liste=None):
    """staende: {Datei: Stand}; liste: eigener Text statt der erzeugten SHA256SUMS.txt. Unterschrieben ist dieselbe Liste."""
    WEB.clear()
    WEB[update.API] = json.dumps({"tag_name": "v" + ver, "assets": [{"name": n, "browser_download_url": BASIS + n} for n in list(inhalt) + ["SHA256SUMS.txt", "UNTERSCHRIFT.txt"]]}).encode()
    WEB[BASIS + "UNTERSCHRIFT.txt"] = S.liste(ver, inhalt, staende, liste)
    for n, x in inhalt.items(): WEB[BASIS + n] = x
    WEB[BASIS + "SHA256SUMS.txt"] = (liste if liste is not None else f"# Tropfen {ver}\n" + "".join(f"# Stand {s}  {n}\n" for n, s in staende.items())
                                     + "".join(f"{hashlib.sha256(x).hexdigest()}  {n}\n" for n, x in inhalt.items())).encode()


def frage(st=None, k="quelle"): return update.check(st if st is not None else {}, force=True, get=get, k=k)


APK = f"Tropfen-{VERSION}-android.apk"
release(VERSION, {ZIPN: b"neu", APK: b"apk"}, {ZIPN: STAND + 1, APK: STAND - 5})
i = frage()
ok(i and i["gleich"] and i["stand"] == STAND + 1 and i["version"] == VERSION and update.download(i, get=get), "gleiche Nummer, neuerer Stand: wird geladen")
ok(frage(k="android") is None, "… das Paket der eigenen Plattform zählt: ältere APK neben neuer Python-Fassung -> auf dem Handy nichts zu tun")
release(VERSION, {ZIPN: b"neu"}, {ZIPN: STAND}); ok(frage() is None, "gleicher Stand: nichts zu tun")
release(VERSION, {ZIPN: b"neu"}, {ZIPN: STAND - 100}); ok(frage() is None, "älterer Stand: nie zurück")
release(VERSION, {ZIPN: b"neu"}, {}); ok(frage() is None, "alte Liste ohne Stand: wie bisher nichts zu tun")
release("3.9.6", {"Tropfen_3_9_6.zip": b"alt"}, {"Tropfen_3_9_6.zip": STAND + 50}); ok(frage() is None, "kleinere Versionsnummer mit neuerem Stand: nie zurück")
release("99.0", {"Tropfen_99_0.zip": b"x"}, {}); i = frage(); ok(i and not i["gleich"] and i["stand"] == 0, "höhere Nummer: wie bisher, auch ohne Stand")
release(VERSION, {ZIPN: b"neu"}, {}, liste=f"# Stand {STAND + 9}  {ZIPN}\n"); ok(frage() is None, "Stand ohne Prüfsumme: nichts wird geladen")
release(VERSION, {ZIPN: b"neu"}, {}, liste=f"# Stand 99999999999  {ZIPN}\n# Stand x  {ZIPN}\n{'0' * 64}  {ZIPN}\n"); ok(frage() is None, "unsinniger Stand wird überlesen")
release(VERSION, {ZIPN: b"neu"}, {ZIPN + "x": STAND + 9}); ok(frage() is None, "Stand einer anderen Datei mit ähnlichem Namen zählt nicht")
release(VERSION, {ZIPN: b"neu"}, {ZIPN: STAND + 1}); st = {}; n = 0
while n < 9 and (i := frage(st)): update.eingespielt(st, i); n += 1
ok(n == update.HOECHSTENS, f"ändert das Einspielen den Stand nicht (z. B. gescheitert), ist nach {n} Versuchen Schluss – keine Endlosschleife")
release(VERSION, {ZIPN: b"neuer"}, {ZIPN: STAND + 2}); ok(frage(st) is not None, "… ein wirklich neues Paket kommt danach trotzdem")

# ---------------------------------------------------------------- Android: geladene APK gleicher Nummer
o = tempfile.mkdtemp(); p = os.path.join(o, APK)
open(p, "wb").write(b"a"); ok(update.apk_pending(o) is None and not os.path.exists(p), "APK gleicher Nummer ohne Stand: schon installiert, wird aufgeräumt")
open(p, "wb").write(b"a"); update.apk_stand_merken(p, {"stand": STAND + 1}); ok(update.apk_pending(o) == p, "APK gleicher Nummer mit neuerem Stand: wird installiert")
update.apk_stand_merken(p, {"stand": STAND}); ok(update.apk_pending(o) is None and not os.listdir(o), "nach dem Installieren (gleicher Stand): beide Dateien weg")
open(p, "wb").write(b"a"); update.apk_stand_merken(p, {"stand": STAND + 1}); q = os.path.join(o, "Tropfen-99.1-android.apk"); open(q, "wb").write(b"b")
ok(update.apk_pending(o) == q and os.listdir(o) == [os.path.basename(q)], "höhere Versionsnummer geht vor, der Rest wird aufgeräumt")

# ---------------------------------------------------------------- Werkzeug, Abläufe, Gradle
z = datetime.datetime(2026, 12, 23, 7, tzinfo=datetime.timezone.utc)
ok(ST.naechster(2026122213, z) == 2026122307 and ST.naechster(2026122307, z) == 2026122308 and ST.naechster(2026122309, z) == 2026122310, "tools/stand.py: jetzt, aber nie kleiner oder gleich")
q = open(os.path.join(ROOT, "packaging", "pakete.py"), encoding="utf-8").read()
ok("from release_pruefsummen import lesen, schreiben" in q, "die Pakete auf dem PC bekommen ihre Liste vom selben Werkzeug")
g = open(os.path.join(ROOT, "android", "app", "build.gradle.kts"), encoding="utf-8").read()
ok("tropfenStand - 1 else tropfenStand" in g and "versionName = tropfenVersion" in g and re.search(r"(?m)^STAND = (\d{10})\s*$", open(os.path.join(ROOT, "tropfen", "version.py"), encoding="utf-8").read()),
   "Android: versionCode und versionName kommen aus tropfen/version.py")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
