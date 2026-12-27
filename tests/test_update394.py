"""3.9.4 „immer aktuell“: Art der Installation erkennen, passendes Paket wählen, im Hintergrund laden + prüfen und
   einspielen – Python-Fassung (Ordner ersetzen), portabel (Zip entpacken), AppImage (Datei ersetzen), Android (APK
   beim nächsten Start). Nichts ohne Prüfsumme, nichts aus fremden Pfaden im Zip."""
import hashlib, io, json, os, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(1, HERE)
import unterschreiben as S; S.einsetzen()
from tropfen.data import update
from tropfen.version import VERSION
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n); fails += not c
NEU = "99.0.1"
def zipped(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in files.items(): z.writestr(n, d)
    return b.getvalue()
WEB = {}
def get(url, limit=0, timeout=0):
    if not update.ALLOWED.match(url): raise ValueError("Adresse")
    return WEB[url]
def release(assets):
    WEB[update.API] = json.dumps({"tag_name": "v" + NEU, "html_url": "https://github.com/chaosmax4-hash/tropfen/releases/tag/v" + NEU,
        "assets": [{"name": n, "browser_download_url": "https://github.com/chaosmax4-hash/tropfen/releases/download/v9/" + n} for n in list(assets) + ["SHA256SUMS.txt", "UNTERSCHRIFT.txt"]]}).encode()
    WEB["https://github.com/chaosmax4-hash/tropfen/releases/download/v9/UNTERSCHRIFT.txt"] = S.liste(NEU, assets)
    for n, d in assets.items(): WEB["https://github.com/chaosmax4-hash/tropfen/releases/download/v9/" + n] = d
    WEB["https://github.com/chaosmax4-hash/tropfen/releases/download/v9/SHA256SUMS.txt"] = "".join(f"{hashlib.sha256(d).hexdigest()}  {n}\n" for n, d in assets.items()).encode()

# ---- Paketnamen je Art
ok(update.asset_name("3.9.4", "portable").endswith("-windows-x64-portable.zip") or update.asset_name("3.9.4", "portable").endswith("-windows-x86-portable.zip"), "portabel → portable.zip")
ok(update.asset_name("3.9.4", "appimage") == "Tropfen-3.9.4-linux-x64.AppImage" and update.asset_name("3.9.4", "android") == "Tropfen-3.9.4-android.apk"
   and update.asset_name("3.9.4", "quelle") == "Tropfen_3_9_4.zip" and update.asset_name("3.9.4", None) is None, "AppImage, APK, Python-Zip; macOS nur Hinweis")
ok(update.kind() in (None, "quelle"), "Arbeitskopie mit .git wird nie überschrieben: " + str(update.kind()))

# ---- Python-Fassung: Zip mit EINEM Hauptordner, beim Beenden Dateien ersetzen
d = tempfile.mkdtemp()
os.makedirs(os.path.join(d, "tropfen")); open(os.path.join(d, "Tropfen.pyw"), "w").write("alt")
open(os.path.join(d, "tropfen", "version.py"), "w").write('VERSION = "alt"'); open(os.path.join(d, "meins.txt"), "w").write("bleibt")
src = f"Tropfen_{NEU.replace('.', '_')}/"
release({f"Tropfen_{NEU.replace('.', '_')}.zip": zipped({src + "Tropfen.pyw": "neu", src + "tropfen/version.py": f'VERSION = "{NEU}"', src + "LIESMICH.txt": "neu"})})
update.program_dir = lambda: d
info = update.check({}, force=True, get=get, k="quelle")
ok(info and info["version"] == NEU and info["sha256"], "neueres Release erkannt, Prüfsumme gefunden")
p = update.download(info, get=get)
prep = update.prepare(p, "quelle")
ok(open(os.path.join(d, "Tropfen.pyw")).read() == "alt", "vor dem Beenden ändert sich nichts")
os.environ["TROPFEN_CONFIG"] = os.path.join(tempfile.mkdtemp(), "einstellungen.json")
update.merken(info, prep, "quelle"); update.beim_beenden()
ok(open(os.path.join(d, "Tropfen.pyw")).read() == "neu" and NEU in open(os.path.join(d, "tropfen", "version.py")).read()
   and open(os.path.join(d, "meins.txt")).read() == "bleibt", "beim Beenden: Programm ersetzt, eigene Dateien bleiben")

# ---- manipuliertes Paket
WEB[f"https://github.com/chaosmax4-hash/tropfen/releases/download/v9/Tropfen_{NEU.replace('.', '_')}.zip"] += b"!"
try: update.download(info, get=get); ok(False, "Prüfsumme")
except ValueError: ok(True, "veränderter Download wird nicht eingespielt")

# ---- Zip mit Pfad nach außen
bad = os.path.join(tempfile.mkdtemp(), "b.zip"); open(bad, "wb").write(zipped({"../../boese.txt": "x", "Tropfen.pyw": "x"}))
try: update.prepare(bad, "quelle"); ok(False, "Zip-Slip")
except ValueError: ok(True, "Zip mit Pfad nach außen wird abgelehnt")

# ---- portabel: Tropfen.exe im Zip nötig
zp = os.path.join(tempfile.mkdtemp(), "p.zip"); open(zp, "wb").write(zipped({"Tropfen/Tropfen.exe": "exe", "Tropfen/_internal/x.dll": "dll"}))
prep = update.prepare(zp, "portable")
ok(prep and os.path.isfile(os.path.join(prep, "Tropfen.exe")) and prep.startswith(d + os.sep), "portabel: neben dem Programm entpackt, wird beim Beenden getauscht")

# ---- AppImage: Datei sofort ersetzen (gilt ab dem nächsten Start)
app = os.path.join(tempfile.mkdtemp(), "Tropfen.AppImage"); open(app, "wb").write(b"alt")
new = os.path.join(tempfile.mkdtemp(), "neu.AppImage"); open(new, "wb").write(b"neu")
os.environ["APPIMAGE"] = app
ok(update.prepare(new, "appimage") is None and open(app, "rb").read() == b"neu" and os.access(app, os.X_OK), "AppImage ersetzt und ausführbar")
del os.environ["APPIMAGE"]

# ---- Android: geladene neuere APK beim nächsten Start; alte wird aufgeräumt
ad = tempfile.mkdtemp()
open(os.path.join(ad, f"Tropfen-{VERSION}-android.apk"), "wb").write(b"alt")
ok(update.apk_pending(ad) is None and not os.listdir(ad), "schon installierte APK wird aufgeräumt")
open(os.path.join(ad, f"Tropfen-{NEU}-android.apk"), "wb").write(b"neu")
ok(update.apk_pending(ad) == os.path.join(ad, f"Tropfen-{NEU}-android.apk"), "neuere APK wird beim Start installiert")
release({f"Tropfen-{NEU}-android.apk": b"APK"})
info = update.check({}, force=True, get=get, k="android")
p = update.download(info, get=get, folder=os.path.join(ad, "x"))
ok(os.path.basename(p) == f"Tropfen-{NEU}-android.apk" and update.prepare(p, "android") == p, "Android: APK in den App-Ordner geladen und geprüft")

# ---- (3.9.7) 32-Bit-Handy: eigene APK (Python 3.11, armeabi-v7a/x86) – nie die 64-Bit-APK laden
_arch = update.platform.architecture
update.platform.architecture = lambda *a, **k: ("32bit", "ELF")
try:
    ok(update.asset_name("3.9.8", "android") == "Tropfen-3.9.8-android-32bit.apk", "32-Bit-Handy → …-android-32bit.apk")
    release({f"Tropfen-{NEU}-android.apk": b"APK64", f"Tropfen-{NEU}-android-32bit.apk": b"APK32"})
    info = update.check({}, force=True, get=get, k="android")
    ok(info and info["asset"]["name"] == f"Tropfen-{NEU}-android-32bit.apk" and info["sha256"] == hashlib.sha256(b"APK32").hexdigest(),
       "32-Bit-Handy: Release mit beiden APKs → die 32-Bit-APK samt eigener Prüfsumme")
    ad32 = tempfile.mkdtemp()
    p = update.download(info, get=get, folder=ad32)
    ok(open(p, "rb").read() == b"APK32" and update.apk_pending(ad32) == p, "32-Bit-APK geladen und beim nächsten Start installiert")
    release({f"Tropfen-{NEU}-android.apk": b"APK64"})
    info = update.check({}, force=True, get=get, k="android")
    ok(info and info["asset"] is None, "Release ohne 32-Bit-APK: nichts laden (nur Hinweis) – nie die 64-Bit-APK")
finally:
    update.platform.architecture = _arch
ok(update.asset_name("3.9.8", "android") == "Tropfen-3.9.8-android.apk", "64-Bit-Handy → …-android.apk")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
