"""3.9.7 Auto-Update der Mac-App: richtiges Paket, Auspacken mit Rechten und Verweisen, beim Beenden die App tauschen – und bei einem
   Fehler steht die alte wieder da. Läuft überall (die App ist nachgebaut), auf dem Mac zusätzlich mit „codesign“ und „ditto“.
   Aufruf: python3 tests/test_update_mac397.py"""
import hashlib, io, json, os, shutil, stat, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
T = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=os.path.join(T, "cfg"), HOME=os.path.join(T, "home"), APPDATA=os.path.join(T, "cfg"), TMPDIR=os.path.join(T, "tmp"))
for d in ("cfg/tropfen", "home", "tmp", "Programme"): os.makedirs(os.path.join(T, d))
tempfile.tempdir = os.path.join(T, "tmp")
sys.path.insert(1, HERE)
import unterschreiben as S_; S_.einsetzen()
from tropfen.data import update
from tropfen.version import STAND, VERSION
fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


if os.name == "nt": print("SKIP: Rechte und Verweise einer Mac-App gibt es unter Windows nicht\nALLE OK"); sys.exit(0)

# ---- nachgebaute App: Programm (ausführbar), Verweis, Datei
def app_dateien(text):
    return {"Tropfen.app/Contents/MacOS/Tropfen": (text.encode(), 0o755), "Tropfen.app/Contents/Info.plist": (b"<plist/>", 0o644),
            "Tropfen.app/Contents/Resources/lib/a.dylib": (b"lib " + text.encode(), 0o644), "Tropfen.app/Contents/Resources/lib/neueste.dylib": (b"a.dylib", "link")}
def paket(dateien):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, (inhalt, art) in dateien.items():
            i = zipfile.ZipInfo(n, (2026, 12, 23, 0, 0, 0)); i.create_system = 3; i.external_attr = ((stat.S_IFLNK | 0o777) if art == "link" else stat.S_IFREG | art) << 16; z.writestr(i, inhalt)
    return b.getvalue()
APP = os.path.join(T, "Programme", "Tropfen.app"); PROG = os.path.join(APP, "Contents", "MacOS", "Tropfen")
def alte_app():
    shutil.rmtree(APP, ignore_errors=True)
    for n, (inhalt, art) in app_dateien("alt").items():
        p = os.path.join(T, "Programme", *n.split("/")); os.makedirs(os.path.dirname(p), exist_ok=True)
        if art == "link": os.symlink(inhalt.decode(), p)
        else: open(p, "wb").write(inhalt); os.chmod(p, art)
inhalt = lambda p: open(p, "rb").read().decode()

class S: platform = "darwin"; frozen = "mac"; executable = PROG; maxsize = sys.maxsize
update.sys = S; update.platform.machine = lambda: "arm64"; update.platform.architecture = lambda: ("64bit", "")
alte_app(); NAME = f"Tropfen-{VERSION}-macos-arm64.zip"
ok(update.kind() == "mac" and update.can_auto() and update.asset_name(VERSION) == NAME, "Mac-App erkannt, Paket für Apple Silicon")
update.platform.machine = lambda: "x86_64"; ok(update.asset_name(VERSION) == NAME.replace("arm64", "x64"), "Intel-Mac: eigenes Paket"); update.platform.machine = lambda: "arm64"
S.executable = "/private/var/folders/x/AppTranslocation/1234/d/Tropfen.app/Contents/MacOS/Tropfen"
ok(update.kind() is None and update.asset_name(VERSION) == NAME, "noch nicht nach „Programme“ gezogen: nur ein Hinweis, aber mit dem richtigen Paket"); S.executable = PROG

# ---- Release mit neuerem Stand: laden, prüfen, auspacken, beim Beenden tauschen
WEB, B = {}, "https://github.com/chaosmax4-hash/tropfen/releases/download/v9/"
def release(daten, stand):
    sums = f"# Stand {stand}  {NAME}\n{hashlib.sha256(daten).hexdigest()}  {NAME}\n".encode()
    WEB.update({update.API: json.dumps({"tag_name": "v" + VERSION, "html_url": "x", "assets": [{"name": n, "browser_download_url": B + n} for n in (NAME, "SHA256SUMS.txt", "UNTERSCHRIFT.txt")]}).encode(),
                B + "UNTERSCHRIFT.txt": S_.liste(VERSION, {NAME: daten}, {NAME: stand}),
                B + NAME: daten, B + "SHA256SUMS.txt": sums})
def get(url, timeout=0, limit=0): return WEB[url]
def in_datei(url, ziel, timeout=0, limit=0):
    open(ziel, "wb").write(WEB[url]); return hashlib.sha256(WEB[url]).hexdigest()
echt = update.check; update.check = lambda st, force=False: echt(st, force=force, get=get); update._laden_in_datei = in_datei
release(paket(app_dateien("neu")), STAND + 1); st = {}
info, pfad, _ = update.holen(st, "mac")
neu = os.path.join(pfad or "", "Contents", "Resources", "lib")
ok(info and info["gleich"] and pfad.endswith("Tropfen.app") and os.access(os.path.join(pfad, "Contents", "MacOS", "Tropfen"), os.X_OK), "neuer Stand geladen, geprüft und ausgepackt – das Programm ist ausführbar")
ok(os.path.islink(os.path.join(neu, "neueste.dylib")) and inhalt(os.path.join(neu, "neueste.dylib")) == "lib neu" and not os.access(os.path.join(neu, "a.dylib"), os.X_OK), "Verweise und Rechte wie im Paket")
ok(inhalt(PROG) == "alt" and update.bereit()["art"] == "mac", "die laufende App bleibt unangetastet, bis Tropfen zugeht")
ok(update.beim_beenden() and inhalt(PROG) == "neu" and os.access(PROG, os.X_OK) and os.listdir(os.path.join(T, "Programme")) == ["Tropfen.app"], "beim Beenden getauscht, keine Reste daneben")
ok(update.bereit() is None and not [x for x in os.listdir(os.path.join(T, "tmp")) if x.startswith("tropfen-update-")], "danach aufgeräumt")

# ---- schiefgegangen: die alte App steht wieder da
alte_app(); st = {}; info, pfad, _ = update.holen(st, "mac"); bewegen = update.shutil.move
def kaputt(*a): os.makedirs(APP); raise OSError("Platte voll")
update.shutil.move = kaputt
try: update.beim_beenden(); r = "kein Fehler"
except OSError as e: r = str(e)
update.shutil.move = bewegen
ok("Platte voll" in r and inhalt(PROG) == "alt" and os.listdir(os.path.join(T, "Programme")) == ["Tropfen.app"], "Tauschen gescheitert: die alte App steht wieder da")
update.verwerfen()

# ---- bösartige oder falsche Pakete
def abgelehnt(dateien):
    z = os.path.join(T, "tmp", "tropfen-update-x", "p.zip"); shutil.rmtree(os.path.dirname(z), ignore_errors=True); os.makedirs(os.path.dirname(z)); open(z, "wb").write(paket(dateien))
    try: update.prepare(z, "mac"); return ""
    except ValueError as e: return str(e)
gut = app_dateien("x")
ok("Pfad" in abgelehnt({**gut, "../boese": (b"x", 0o644)}) and not os.path.exists(os.path.join(T, "tmp", "boese")), "Pfad aus dem Ordner heraus: abgelehnt")
ok("Pfad" in abgelehnt({**gut, "Tropfen.app/weg": (b"../../../..", "link"), "Tropfen.app/weg/boese": (b"x", 0o644)}), "Verweis aus dem Ordner heraus: abgelehnt")
ok("Pfad" in abgelehnt({**gut, "Tropfen.app/weg": (b"/etc", "link")}), "Verweis auf einen festen Pfad: abgelehnt")
# (Grok N-3) der Umweg über zwei Verweise: „a“ zeigt nach innen, solange es „d“ noch nicht gibt – mit „d“ zeigt „a“ plötzlich hinaus
umweg = {**gut, "Tropfen.app/x/a": (b"d/../..", "link"), "Tropfen.app/x/d": (b"..", "link")}
ok("Pfad" in abgelehnt({**umweg, "Tropfen.app/x/a/boese": (b"x", 0o644)}) and not [w for w, _o, n in os.walk(T) if "boese" in n], "Datei durch so einen Umweg: abgelehnt, nirgends geschrieben")
ok("Pfad" in abgelehnt(umweg) and not os.path.exists(os.path.join(T, "tmp", "tropfen-update-x", "neu")), "auch ohne Datei: abgelehnt, und nichts bleibt liegen")
z = os.path.join(T, "tmp", "tropfen-update-y", "p.zip"); os.makedirs(os.path.join(os.path.dirname(z), "neu", "Tropfen.app", "Contents")); open(os.path.join(os.path.dirname(z), "neu", "Tropfen.app", "Contents", "Info.plist"), "w").write("Rest")
open(z, "wb").write(paket(gut)); fremd = os.path.join(T, "fremd"); os.makedirs(fremd)
ok(update.prepare(z, "mac").endswith("Tropfen.app"), "Reste eines abgebrochenen Versuchs stören nicht")
shutil.rmtree(os.path.join(os.path.dirname(z), "neu")); os.symlink(fremd, os.path.join(os.path.dirname(z), "neu")); open(z, "wb").write(paket(gut))
ok(update.prepare(z, "mac").endswith("Tropfen.app") and os.listdir(fremd) == [], "liegt dort ein Verweis, wird er entfernt statt benutzt")
ok("Inhalt" in abgelehnt({"Tropfen.app/Contents/MacOS/Tropfen": (b"x", 0o644)}), "Programm nicht ausführbar: abgelehnt")
shutil.rmtree(T, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
