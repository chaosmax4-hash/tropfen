"""3.9 Updates (56): neuere Version erkennen, passendes MSI wählen, Prüfsumme erzwingen, fremde Adressen ablehnen."""
import hashlib, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(1, HERE)
import unterschreiben as S; S.einsetzen()
from tropfen.data import update
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n); fails += not c
msi = b"MSI-Inhalt" * 1000
WEB = {}
def get(url, limit=0, timeout=0):
    if not update.ALLOWED.match(url): raise ValueError("Adresse")
    return WEB[url]
update.sys = type("S", (), {"platform": "win32", "frozen": True})(); update.platform.architecture = lambda: ("64bit", "")
update.kind = lambda: "msi"                                    # (3.9.4) installiert per MSI
def release(tag, sums):
    WEB[update.API] = json.dumps({"tag_name": tag, "html_url": "https://github.com/chaosmax4-hash/tropfen/releases/tag/" + tag, "assets": [
        {"name": f"Tropfen-{tag[1:]}-windows-x64.msi", "browser_download_url": "https://github.com/chaosmax4-hash/tropfen/releases/download/v9/msi"},
        {"name": "SHA256SUMS.txt", "browser_download_url": "https://github.com/chaosmax4-hash/tropfen/releases/download/v9/sums"},
        {"name": "UNTERSCHRIFT.txt", "browser_download_url": "https://github.com/chaosmax4-hash/tropfen/releases/download/v9/unterschrift"}]}).encode()
    WEB["https://github.com/chaosmax4-hash/tropfen/releases/download/v9/unterschrift"] = S.liste(tag[1:], {}, zeilen=sums)
    WEB["https://github.com/chaosmax4-hash/tropfen/releases/download/v9/msi"] = msi; WEB["https://github.com/chaosmax4-hash/tropfen/releases/download/v9/sums"] = sums.encode()
release("v3.9", "00 Tropfen-3.9-windows-x64.msi\n")
ok(update.check({}, force=True, get=get) is None, "gleiche Version (3.9): kein Update")
good = hashlib.sha256(msi).hexdigest()
release("v4.0.1", f"{good}  Tropfen-4.0.1-windows-x64.msi\n")
st = {}; info = update.check(st, get=get)
ok(info and info["version"] == "4.0.1" and info["sha256"] == good and info["asset"]["name"].endswith("windows-x64.msi"), "neuere Version: passendes MSI + Prüfsumme gefunden")
ok(update.check(st, get=get) is None, "höchstens alle 6 Stunden (ohne force)")
p = update.download(info, get=get); ok(open(p, "rb").read() == msi, "Download geprüft und gespeichert")
WEB["https://github.com/chaosmax4-hash/tropfen/releases/download/v9/msi"] = msi + b"!"
try: update.download(info, get=get); ok(False, "Prüfsumme")
except ValueError: ok(True, "veränderter Download: Prüfsumme falsch → nicht installiert")
try: update._get("https://evil.example.com/x.msi"); ok(False, "fremd")
except ValueError: ok(True, "fremde Adresse abgelehnt (nur GitHub über HTTPS)")
ok(update.vtuple("3.10") > update.vtuple("3.9") and update.vtuple("4.0") > update.vtuple("3.9.9"), "Versionsvergleich (3.10 > 3.9)")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
