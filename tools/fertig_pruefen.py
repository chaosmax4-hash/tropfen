"""(3.9.7) Probiert die fertigen Pakete dort aus, wo es läuft: Windows, Linux oder Mac. Gebaut wird nichts.

    python tools/fertig_pruefen.py [--ordner O | --release TAG] [--bilder B]    ohne Angabe: aus dem Release dieser Version laden
    python tools/fertig_pruefen.py --apk android|android-32bit Ziel              nur holen und prüfen; ausprobiert wird sie danach im Emulator (android/ci/app-test.sh)

Prüfsumme und Unterschrift stimmen, das Programm startet, sein Selbsttest ist gut, sein Fenster bleibt offen (mit Foto). Windows dazu: MSI über eine
ältere Version einspielen, Ordner mit dem portablen Zip vergleichen, wieder entfernen. Mac dazu: Das Siegel der App stimmt vorher und nachher.
Läuft bei GitHub auf echten Rechnern, sobald ein Release gespeichert wird (.github/workflows/fertig.yml). Fehlt eine Datei im Release noch, ist das nur ein Hinweis.
Neue Pakete kommen zuerst in ein Vorab-Release (Tag v3.9.7-probe): Das spielt kein Auto-Update ein. Erst wenn hier alles gut ist, wird es das richtige."""
import argparse, glob, hashlib, io, os, platform, re, shutil, subprocess, sys, tarfile, tempfile, time, urllib.error, urllib.request, zipfile, zlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
from release_pruefsummen import lesen                                                                       # noqa: E402
from tropfen.data import unterschrift                                                                       # noqa: E402
from tropfen.version import VERSION                                                                         # noqa: E402

WIN, MAC = sys.platform.startswith("win"), sys.platform == "darwin"
AELTER = "3.9.6"                                                                                            # über diese Fassung wird drüber installiert
RELEASE = "https://github.com/chaosmax4-hash/tropfen/releases/download/"
fehler = []


def ok(gut, was: str):
    print(("PASS " if gut else "FAIL ") + was, flush=True)
    if not gut: fehler.append(was)


def hinweis(was: str):
    print(("::warning::" if os.environ.get("GITHUB_ACTIONS") else "Hinweis: ") + was, flush=True)


def laden(name: str, tag: str):
    """Datei aus dem Release → Bytes, None wenn sie dort (noch) nicht liegt."""
    try:
        with urllib.request.urlopen(f"{RELEASE}{tag}/{name}", timeout=300) as r: return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise


class Pakete:
    """Die Dateien aus einem Ordner oder aus dem Release, jede mit geprüfter Prüfsumme und Unterschrift."""
    def __init__(self, ordner, tag=""):
        self.ordner, self.tag = ordner, tag or "v" + VERSION
        self.summen = lesen((self.roh("SHA256SUMS.txt") or b"").decode("utf-8")); u = self.roh(unterschrift.NAME); self.signiert = {}
        if u is None: hinweis(f"{unterschrift.NAME} fehlt noch"); return
        try: self.signiert = unterschrift.lesen(u, VERSION)
        except unterschrift.UnterschriftFalsch as e: ok(False, f"{unterschrift.NAME}: {e}")

    def roh(self, name: str, tag: str = ""):
        if not self.ordner: return laden(name, tag or self.tag)
        p = os.path.join(self.ordner, name)
        return open(p, "rb").read() if os.path.exists(p) else None

    def holen(self, ende: str):
        name = f"Tropfen-{VERSION}-{ende}"; b = self.roh(name)
        if b is None: hinweis(f"{name} fehlt noch"); return None
        sha = hashlib.sha256(b).hexdigest(); print(f"\n==> {name} ({len(b) / 1048576:.1f} MB)", flush=True)
        ok(self.summen.get(name, ("",))[0] == sha, "Prüfsumme wie in SHA256SUMS.txt")
        if not name.endswith(".apk"): ok(self.signiert.get(name, ("",))[0] == sha, f"steht in {unterschrift.NAME}")       # die Unterschrift einer APK prüft Android
        return b


def lauf(*befehl, zeit=600):
    r = subprocess.run(befehl, input=b"", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=zeit)
    return r.returncode, r.stdout.decode("utf-8", "replace").strip()


def probe(exe: str, was: str, bilder, app=None):
    """Startet, kann rechnen, und das Fenster bleibt offen."""
    code, aus = lauf(exe, "--version"); ok(code == 0 and (WIN or VERSION in aus), f"{was}: startet ({aus.splitlines()[-1] if aus else 'ohne Ausgabe'})")
    code, aus = lauf(exe, "selbsttest"); ok(code == 0, f"{was}: Selbsttest" + ("" if code == 0 else f" – Code {code}\n{aus[-3000:]}"))
    um = dict(os.environ)
    if not um.get("CI"): um["TROPFEN_CONFIG"] = os.path.join(tempfile.mkdtemp(), "config.json")             # auf einem PC mit eigenem Tropfen: dessen Daten nicht anfassen
    p = subprocess.Popen(["open", "-n", "-W", app] if app else [exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=um)
    time.sleep(25)
    if bilder:
        try:
            from PIL import ImageGrab
            os.makedirs(bilder, exist_ok=True); ImageGrab.grab().save(os.path.join(bilder, was + ".png"))
        except Exception as e: hinweis(f"kein Foto ({e})")                                                   # Foto ist nur zum Ansehen
    ok(p.poll() is None, f"{was}: Fenster offen, läuft nach 25 Sekunden noch")
    if app: lauf("pkill", "-f", exe)
    elif WIN: lauf("taskkill", "/F", "/T", "/PID", str(p.pid))
    else: p.terminate()
    try: p.wait(30)
    except subprocess.TimeoutExpired: p.kill()


def windows(q: Pakete, t: str, bilder):
    ort = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "Tropfen"); exe = os.path.join(ort, "Tropfen.exe")
    for art in ("x64", "x86"):
        z = q.holen(f"windows-{art}-portable.zip"); soll = {}
        if z:
            with zipfile.ZipFile(io.BytesIO(z)) as f:
                f.extractall(os.path.join(t, art)); soll = {i.filename.split("/", 1)[1]: i.CRC for i in f.infolist() if not i.is_dir()}
            probe(os.path.join(t, art, "Tropfen", "Tropfen.exe"), f"windows-{art}-portable", bilder)
        m = q.holen(f"windows-{art}.msi")
        if not m: continue
        if os.path.exists(exe): hinweis("MSI nicht ausprobiert: Auf diesem PC ist Tropfen schon installiert"); continue
        neu, alt = os.path.join(t, f"neu-{art}.msi"), os.path.join(t, f"alt-{art}.msi"); open(neu, "wb").write(m)
        b = q.roh(f"Tropfen-{AELTER}-windows-{art}.msi", "v" + AELTER)
        if b: open(alt, "wb").write(b); ok(lauf("msiexec", "/i", alt, "/qn")[0] == 0 and os.path.exists(exe), f"ältere Fassung {AELTER} eingespielt")
        ok(lauf("msiexec", "/i", neu, "/qn")[0] == 0 and os.path.exists(exe), "MSI darüber eingespielt")
        ist = {os.path.relpath(p, ort).replace(os.sep, "/"): zlib.crc32(open(p, "rb").read()) for p in glob.glob(os.path.join(glob.escape(ort), "**"), recursive=True) if os.path.isfile(p)}
        if soll: ok(ist == soll, f"installiert ist genau dasselbe wie im portablen Zip, von {AELTER} blieb nichts liegen ({len(ist)} Dateien)")
        probe(exe, f"windows-{art}-msi", bilder)
        ok(lauf("msiexec", "/x", neu, "/qn")[0] == 0 and not os.path.exists(exe), "wieder entfernt")


def quelltext(q: Pakete):
    """Gehören Tag und Pakete zusammen? Die Pakete, die nur aus Quelltext bestehen, müssen Datei für Datei dem gleichen, was unter diesem Tag liegt, und
       alle Pakete tragen denselben Stand wie tropfen/version.py."""
    from tropfen.version import STAND
    def sicht(p):
        with open(os.path.join(ROOT, p), encoding="utf-8") as f: return f.read()
    web = re.search(r'WEB_VERSION = "([^"]+)"', sicht("discord/build-web.mjs")).group(1); erw = f"Tropfen-Browser-Erweiterung-{web}-"; print("\n==> Quelltext", flush=True)
    for name, wo in ((f"Tropfen_{VERSION.replace('.', '_')}.zip", lambda p: p.split("/", 1)[1]), (f"Tropfen-Web-{web}.zip", lambda p: "web/" + p), (erw + "chrome-edge.zip", lambda p: "browser-extension/" + p),
                     (erw + "firefox.zip", lambda p: "browser-extension/" + ("manifest.firefox.json" if p == "manifest.json" else p)), ("Tropfen.plugin.js", None)):
        b = q.roh(name)
        if b is None: hinweis(f"{name} fehlt noch"); continue
        if wo is None: da = {"discord/Tropfen.plugin.js": b}
        else:
            with zipfile.ZipFile(io.BytesIO(b)) as z: da = {wo(n): z.read(n) for n in z.namelist() if not n.endswith("/")}
        anders = [p for p, x in da.items() if not os.path.isfile(os.path.join(ROOT, p)) or open(os.path.join(ROOT, p), "rb").read() != x]
        ok(da and not anders, f"{name}: genau der Quelltext unter diesem Tag ({len(da)} Dateien)" + (f" – anders: {', '.join(anders[:5])}" if anders else ""))
    alt = [f"{n} ({s})" for n, (_h, s) in q.summen.items() if s and s != STAND]; ok(q.summen and not alt, f"alle Pakete tragen den Stand {STAND}" + (f" – nicht: {', '.join(alt)}" if alt else ""))


def linux(q: Pakete, t: str, bilder):
    quelltext(q)
    b = q.holen("linux-x64.AppImage")
    if b:
        p = os.path.join(t, "Tropfen.AppImage"); open(p, "wb").write(b); os.chmod(p, 0o755)
        os.environ["APPIMAGE_EXTRACT_AND_RUN"] = "1"                                                        # ohne FUSE, das haben die Rechner von GitHub nicht
        probe(p, "linux-x64-AppImage", bilder)
    b = q.holen("linux-x64.tar.gz")
    if b:
        with tarfile.open(fileobj=io.BytesIO(b)) as f: f.extractall(t, filter="data")
        probe(next(p for p in glob.glob(os.path.join(t, "*", "Tropfen")) if os.access(p, os.X_OK) and os.path.isfile(p)), "linux-x64-tar", bilder)
    b = q.holen("linux-x64.deb")
    if b and os.environ.get("CI") and shutil.which("apt-get"):                                             # nur auf einem Rechner, der danach weggeworfen wird
        p = os.path.join(t, "tropfen.deb"); open(p, "wb").write(b); os.chmod(t, 0o755); code, aus = lauf("sudo", "apt-get", "install", "-y", "-qq", p); ok(code == 0, "deb: installiert" + ("" if code == 0 else "\n" + aus[-2000:]))
        probe("/usr/bin/tropfen", "linux-x64-deb", bilder); ok(lauf("sudo", "apt-get", "remove", "-y", "-qq", "tropfen")[0] == 0 and not os.path.exists("/opt/tropfen/Tropfen"), "deb: wieder entfernt")


def mac(q: Pakete, t: str, bilder):
    art = "arm64" if platform.machine() == "arm64" else "x64"; b = q.holen(f"macos-{art}.zip")
    if not b: return
    p = os.path.join(t, "app.zip"); open(p, "wb").write(b); lauf("ditto", "-x", "-k", p, t); app = os.path.join(t, "Tropfen.app")
    siegel = lambda: lauf("codesign", "--verify", "--deep", "--strict", "--verbose=2", app)
    code, aus = siegel(); ok(code == 0, f"Siegel der App stimmt {aus if code else ''}")
    probe(os.path.join(app, "Contents", "MacOS", "Tropfen"), f"macos-{art}", bilder, app)
    code, aus = siegel(); ok(code == 0, f"Siegel stimmt auch nach dem Laufen {aus if code else ''}")


def schluessel_kennung(n: int, e: int) -> str:
    """SHA-256 des öffentlichen RSA-Schlüssels in der Form, in der apksigner ihn nennt (SubjectPublicKeyInfo, DER)."""
    def der(art: int, b: bytes) -> bytes:
        l = len(b); lang = l.to_bytes((l.bit_length() + 7) // 8, "big"); return bytes([art]) + (bytes([l]) if l < 128 else bytes([0x80 | len(lang)]) + lang) + b
    zahl = lambda x: der(2, x.to_bytes(x.bit_length() // 8 + 1, "big"))
    return hashlib.sha256(der(0x30, bytes.fromhex("300d06092a864886f70d0101010500") + der(3, b"\0" + der(0x30, zahl(n) + zahl(e))))).hexdigest()


def apk(q: Pakete, art: str, ziel: str):
    b = q.holen(art + ".apk")
    if not b: return
    open(ziel, "wb").write(b)
    werkzeug = sorted(glob.glob(os.path.join(os.environ.get("ANDROID_HOME", ""), "build-tools", "*", "lib", "apksigner.jar")))
    if not werkzeug: return hinweis("Schlüssel nicht geprüft: apksigner fehlt (ANDROID_HOME)")
    code, aus = lauf("java", "-jar", werkzeug[-1], "verify", "--print-certs", ziel); gut = code == 0 and schluessel_kennung(unterschrift.N, unterschrift.E) in aus
    ok(gut, "mit dem Tropfen-Schlüssel unterschrieben" + ("" if gut else "\n" + aus))


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--ordner"); a.add_argument("--release", default=""); a.add_argument("--bilder"); a.add_argument("--apk", nargs=2, metavar=("ART", "ZIEL")); o = a.parse_args()
    q = Pakete(o.ordner, o.release); t = tempfile.mkdtemp()
    try:
        if o.apk: apk(q, *o.apk)
        else: (windows if WIN else mac if MAC else linux)(q, t, o.bilder)
    finally: shutil.rmtree(t, ignore_errors=True)
    print("\nALLE OK" if not fehler else f"\n{len(fehler)} FEHLER")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
