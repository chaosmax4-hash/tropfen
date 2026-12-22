"""3.9.6: Die Browser-Erweiterung liegt entpackt in einem festen Ordner und wird bei jeder Update-Prüfung auf die
   neueste Version aus dem Release gebracht (geprüft gegen SHA256SUMS). Chrome/Edge lädt sie beim nächsten Start neu."""
import hashlib, io, json, os, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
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
    return {"tag_name": "v9.9.9", "assets": [{"name": n, "browser_download_url": "https://github.com/chaosmax4-hash/tropfen/releases/download/v9/" + n} for n in (name, "SHA256SUMS.txt", "Tropfen_9_9_9.zip")]}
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
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
