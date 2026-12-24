#!/usr/bin/env python3
"""Release-Pakete auf dem eigenen PC machen – nie bei GitHub (3.9.7). Ergänzt PC_PAKETE_BAUEN.bat (Windows) und APK_BAUEN.bat (Android):

   python3 packaging/pakete.py klein <Zielordner>    Python-Fassung, Discord-Plugin, Browser-Erweiterungen, Web-App (läuft überall)
   python3 packaging/pakete.py linux <Zielordner>    Linux: Tropfen-…-linux-x64.tar.gz und .AppImage (auf einem Linux mit 64 Bit)
   python3 packaging/pakete.py mac   <Zielordner>    macOS: Tropfen-…-macos-arm64.zip und -x64.zip mit Tropfen.app – zusammengesetzt aus
                                                     fertigen Teilen, ein Mac ist dafür nicht nötig (auf einem Linux mit 64 Bit)
   python3 packaging/pakete.py alles <Zielordner>    alle drei
   python3 packaging/pakete.py summen <Zielordner>   SHA256SUMS.txt für alle fertigen Dateien im Ordner

   Quelltext ist immer src.zip (git archive --prefix=src/): die Datei neben dem ausgepackten Ordner „src“, sonst mit --quelle DATEI. So kommt
   nichts hinein, was nicht im Repository steht. Die kleinen Pakete sind dadurch überall Byte für Byte gleich.
   Heruntergeladen wird nur mit fester Prüfsumme (Python, Werkzeuge) bzw. fester Fassung (Python-Pakete, packaging/pakete.txt), alles in den
   Arbeitsordner (--arbeit, sonst ~/.cache/tropfen-bau); installiert wird nichts."""
import argparse, calendar, glob, hashlib, os, platform, plistlib, re, shutil, stat, struct, subprocess, sys, tarfile, time, urllib.request, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tropfen.version import STAND, VERSION                                                                  # noqa: E402

PY, PY_KURZ = "3.13.18", "3.13"
_PBS = f"https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-{PY}%2B20261215-{{}}-install_only_stripped.tar.gz"
LADEN = {                                                                                                   # Name: (Adresse, SHA-256)
    "python-linux.tar.gz": (_PBS.format("x86_64-unknown-linux-gnu"), "ff74eb4cbfedf13968cb04545b4626bbcd1c05bf976f7dbaa625cb5143ef44b7"),
    "python-arm64.tar.gz": (_PBS.format("aarch64-apple-darwin"), "d48c41b0e03bb060c3a87e18b00e4b1947671fb0286fa6c9066e1637f40c82c8"),
    "python-x64.tar.gz": (_PBS.format("x86_64-apple-darwin"), "f42a1c210e73a27dcbecb5bafc0ef6733b5d9f2606c73fc714ecef3e3428cfc0"),
    "appimagetool": ("https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage", "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"),
    "appimage-runtime": ("https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64", "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"),
    "rcodesign.tar.gz": ("https://github.com/indygreg/apple-platform-rs/releases/download/apple-codesign%2F0.29.0/"
                         "apple-codesign-0.29.0-x86_64-unknown-linux-musl.tar.gz", "dbe85cedd8ee4217b64e9a0e4c2aef92ab8bcaaa41f20bde99781ff02e600002")}
BAUZEUG = ("pyinstaller==6.22.3", "pyinstaller-hooks-contrib==2026.11", "ziglang==0.17.1")
KENNUNG = "io.github.chaosmax4-hash.tropfen"
ZEIT = (int(str(STAND)[:4]), int(str(STAND)[4:6]), int(str(STAND)[6:8]), int(str(STAND)[8:10]), 0, 0)         # Stand = Zeit aller Dateien in den Zips


def sage(text: str): print("==> " + text, flush=True)


def lauf(*befehl, **kw):
    print("    $", " ".join(str(b) for b in befehl)[:300], flush=True); return subprocess.run([str(b) for b in befehl], check=True, **kw)


# ------------------------------------------------------------------ Quelltext und Zips
class Quelle:
    """Inhalt von src.zip: {Pfad ohne „src/“: (Bytes, ausführbar?)}."""

    def __init__(self, pfad: str):
        self.pfad, self.dateien = pfad, {}
        with zipfile.ZipFile(pfad) as z:
            for i in z.infolist():
                if i.is_dir() or not i.filename.startswith("src/"): continue
                self.dateien[i.filename[4:]] = (z.read(i), bool(i.external_attr >> 16 & 0o111))
        if f'VERSION = "{VERSION}"'.encode() not in self.dateien.get("tropfen/version.py", (b"", 0))[0]: sys.exit(f"{pfad} ist nicht Tropfen {VERSION}")

    def unter(self, *wege: str) -> dict:
        """Dateien und ganze Ordner auswählen (Fehlendes ist ein Fehler, nie eine stille Lücke)."""
        aus = {}
        for w in wege:
            t = {p: d for p, d in self.dateien.items() if p == w or p.startswith(w + "/")}
            if not t: sys.exit(f"fehlt im Quelltext: {w}")
            aus.update(t)
        return aus

    def lesen(self, weg: str) -> str: return self.dateien[weg][0].decode("utf-8")

    def auspacken(self, ordner: str, dateien=None):
        for p, (inhalt, x) in (dateien or self.dateien).items():
            z = os.path.join(ordner, *p.split("/")); os.makedirs(os.path.dirname(z), exist_ok=True)
            with open(z, "wb") as f: f.write(inhalt)
            os.chmod(z, 0o755 if x else 0o644)


def ersetzen(von: str, nach: str):
    """Umbenennen, auch wenn Windows die Datei noch kurz festhält (Virenschutz). Bleibt sie offen, sagt eine klare Meldung, welche es ist."""
    for n in range(20):
        try: return os.replace(von, nach)
        except PermissionError:
            if n < 19: time.sleep(0.5)
    sys.exit(f"{os.path.basename(nach if os.path.exists(nach) else von)} ist gerade in einem anderen Programm offen. Dort schließen und noch einmal bauen.")


def zip_schreiben(ziel: str, eintraege: dict):
    """Überall gleiches Zip: sortiert, feste Zeit, Rechte wie im Repository. eintraege: {Pfad: (Bytes, ausführbar? | „link“)}."""
    with zipfile.ZipFile(ziel + ".neu", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(eintraege):
            inhalt, art = eintraege[p]
            i = zipfile.ZipInfo(p, ZEIT); i.compress_type = zipfile.ZIP_DEFLATED; i.create_system = 3
            i.external_attr = ((stat.S_IFLNK | 0o777) if art == "link" else stat.S_IFREG | (0o755 if art else 0o644)) << 16
            z.writestr(i, inhalt)
    ersetzen(ziel + ".neu", ziel); print(f"    {os.path.basename(ziel)}  {os.path.getsize(ziel) / 1048576:.1f} MB", flush=True)


def klein(q: Quelle, ziel: str):
    sage("Python-Fassung, Discord, Browser-Erweiterungen, Web-App")
    mit = lambda ordner, d, weg="": {f"{ordner}/{p[len(weg):]}": x for p, x in d.items()}
    u = VERSION.replace(".", "_")
    zip_schreiben(os.path.join(ziel, f"Tropfen_{u}.zip"), mit(f"Tropfen_{u}", q.unter("tropfen", "tools", "Tropfen.pyw", "LIESMICH.txt", "pyproject.toml", "LICENSE")))
    pv = re.search(r'const VERSION = "([^"]+)"', q.lesen("discord/build.mjs")).group(1); pu = "_".join(pv.split(".")[:2])
    d = q.unter("discord/Tropfen.plugin.js", "discord/vencord", "discord/BD_INSTALLIEREN.bat", "discord/VENCORD_INSTALLIEREN.bat", "discord/vencord_installieren.ps1",
                "discord/BD_INSTALLIEREN.sh", "discord/VENCORD_INSTALLIEREN.sh", "discord/LIESMICH.txt")
    zip_schreiben(os.path.join(ziel, f"TropfenDiscord_{pu}.zip"), {**mit(f"TropfenDiscord_{pu}", d, "discord/"), **mit(f"TropfenDiscord_{pu}", q.unter("LICENSE"))})
    with open(os.path.join(ziel, "Tropfen.plugin.js"), "wb") as f: f.write(q.dateien["discord/Tropfen.plugin.js"][0])
    wv = re.search(r'WEB_VERSION = "([^"]+)"', q.lesen("discord/build-web.mjs")).group(1)
    e = {p[len("browser-extension/"):]: x for p, x in q.unter("browser-extension").items()}
    ff = e.pop("manifest.firefox.json")
    zip_schreiben(os.path.join(ziel, f"Tropfen-Browser-Erweiterung-{wv}-chrome-edge.zip"), e)
    zip_schreiben(os.path.join(ziel, f"Tropfen-Browser-Erweiterung-{wv}-firefox.zip"), {**e, "manifest.json": ff})
    zip_schreiben(os.path.join(ziel, f"Tropfen-Web-{wv}.zip"), {p[4:]: x for p, x in q.unter("web").items()})
    for alt in glob.glob(os.path.join(ziel, "Tropfen-Browser-Erweiterung-*.zip")) + glob.glob(os.path.join(ziel, "Tropfen-Web-*.zip")):
        if f"-{wv}" not in os.path.basename(alt): weglegen(alt)


def weglegen(p: str):
    """Datei einer älteren Fassung aus dem Weg räumen – gelöscht wird nichts."""
    o = os.path.join(os.path.dirname(p), "alt - NICHT hochladen"); os.makedirs(o, exist_ok=True)
    ersetzen(p, os.path.join(o, time.strftime("%Y%m%d-%H%M%S-") + os.path.basename(p))); print("    weggelegt:", os.path.basename(p))


# ------------------------------------------------------------------ Herunterladen
def holen(name: str, arbeit: str) -> str:
    adresse, soll = LADEN[name]; ziel = os.path.join(arbeit, "geladen", name); os.makedirs(os.path.dirname(ziel), exist_ok=True)
    if not os.path.exists(ziel):
        print("    lade", adresse, flush=True)
        with urllib.request.urlopen(adresse, timeout=120) as r, open(ziel + ".teil", "wb") as f: shutil.copyfileobj(r, f, 1 << 20)
        ersetzen(ziel + ".teil", ziel)
    ist = hashlib.sha256(open(ziel, "rb").read()).hexdigest()
    if ist != soll: os.remove(ziel); sys.exit(f"{name}: Prüfsumme stimmt nicht ({ist}) – nicht benutzt")
    return ziel


def frisch(ordner: str) -> str:
    shutil.rmtree(ordner, ignore_errors=True); os.makedirs(ordner); return ordner


def nur_linux():
    if not sys.platform.startswith("linux") or platform.machine() != "x86_64": sys.exit("Dieser Teil braucht ein Linux mit 64 Bit (auch in einer virtuellen Maschine).")


def python_linux(arbeit: str) -> str:
    """Eigenes Python mit Tk und den Paketen (venv im Arbeitsordner) → Pfad zu python."""
    basis = os.path.join(arbeit, f"python-{PY}"); venv = os.path.join(arbeit, f"venv-{PY}"); py = os.path.join(venv, "bin", "python")
    if not os.path.exists(os.path.join(basis, "python", "bin", "python3")):
        with tarfile.open(holen("python-linux.tar.gz", arbeit)) as t: t.extractall(frisch(basis), filter="data") if hasattr(tarfile, "data_filter") else t.extractall(frisch(basis))
    if not os.path.exists(py): lauf(os.path.join(basis, "python", "bin", "python3"), "-m", "venv", venv)
    lauf(py, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--only-binary=:all:", "-r", os.path.join(ROOT, "packaging", "pakete.txt"), *BAUZEUG)
    return py


# ------------------------------------------------------------------ Linux
def portaudio(arbeit: str) -> dict:
    """libportaudio.so.2 (Ton) kommt aus dem System; fehlt sie, aus den Ubuntu-Paketen (nur ausgepackt, nicht installiert)."""
    ordner = os.path.join(arbeit, "portaudio"); da = glob.glob(os.path.join(ordner, "usr", "lib", "*", "libportaudio.so.2"))
    if not da:
        for d in ("/usr/lib/x86_64-linux-gnu", "/usr/lib64", "/usr/lib"):
            if os.path.exists(os.path.join(d, "libportaudio.so.2")): return {"TROPFEN_PORTAUDIO": os.path.join(d, "libportaudio.so.2")}
        frisch(ordner)
        for paket in ("libportaudio2", "libjack-jackd2-0", "libdb5.3"): subprocess.run(["apt-get", "download", paket], cwd=ordner, check=paket == "libportaudio2")
        for deb in glob.glob(os.path.join(ordner, "*.deb")): lauf("dpkg-deb", "-x", deb, ordner)
        da = glob.glob(os.path.join(ordner, "usr", "lib", "*", "libportaudio.so.2"))
    wo = os.path.dirname(da[0])
    return {"TROPFEN_PORTAUDIO": da[0], "LD_LIBRARY_PATH": wo + os.pathsep + os.path.join(wo, "jack") + os.pathsep + os.environ.get("LD_LIBRARY_PATH", "")}


def linux(q: Quelle, ziel: str, arbeit: str):
    nur_linux(); sage("Linux: Programm bauen (PyInstaller)")
    py = python_linux(arbeit); src = frisch(os.path.join(arbeit, "linux-src")); q.auspacken(src)
    umgebung = {**os.environ, **portaudio(arbeit), "PYTHONDONTWRITEBYTECODE": "1", "SOURCE_DATE_EPOCH": str(calendar.timegm(ZEIT + (0, 0, 0)))}
    lauf(py, os.path.join(src, "packaging", "build_pc.py"), "--kern-muss", cwd=src, env=umgebung)
    prog = os.path.join(src, "dist", "Tropfen")
    for p in glob.glob(os.path.join(prog, "_internal", "libasound.so*")): os.remove(p)      # muss die des Systems sein: nur sie kennt dessen Ton-Dienst (PipeWire, PulseAudio)
    lauf(os.path.join(prog, "Tropfen"), "selbsttest", env={k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"})
    sage("Linux: tar.gz und AppImage")
    def gleich(i):
        i.uid = i.gid = 0; i.uname = i.gname = "root"; i.mtime = calendar.timegm(ZEIT + (0, 0, 0)); return i
    tgz = os.path.join(ziel, f"Tropfen-{VERSION}-linux-x64.tar.gz")
    with tarfile.open(tgz + ".neu", "w:gz", compresslevel=9) as t: t.add(prog, "Tropfen", filter=gleich)
    os.replace(tgz + ".neu", tgz)
    ad = frisch(os.path.join(arbeit, "AppDir")); shutil.copytree(prog, os.path.join(ad, "usr", "bin"), symlinks=True)
    for d in ("tropfen.desktop", "tropfen.png"): shutil.copy(os.path.join(src, "packaging", "linux", d), ad)
    with open(os.path.join(ad, "AppRun"), "w") as f: f.write('#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/usr/bin/Tropfen" "$@"\n')
    os.chmod(os.path.join(ad, "AppRun"), 0o755)
    werkzeug = holen("appimagetool", arbeit); os.chmod(werkzeug, 0o755)
    bild = os.path.join(ziel, f"Tropfen-{VERSION}-linux-x64.AppImage")
    lauf(werkzeug, "--appimage-extract-and-run", "--runtime-file", holen("appimage-runtime", arbeit), ad, bild + ".neu",
         env={**os.environ, "ARCH": "x86_64", "VERSION": VERSION}, cwd=arbeit)
    os.chmod(bild + ".neu", 0o755); os.replace(bild + ".neu", bild)
    lauf(bild, "--appimage-extract-and-run", "selbsttest", cwd=arbeit)
    for p in (tgz, bild): print(f"    {os.path.basename(p)}  {os.path.getsize(p) / 1048576:.1f} MB")


# ------------------------------------------------------------------ macOS
MAC = {"arm64": ("aarch64", "11.0", "macosx_11_0_arm64"), "x64": ("x86_64", "10.15", "macosx_10_15_x86_64")}
MAC_FASSUNG = {"x64": {"cryptography": "48.0.1", "argon2-cffi-bindings": "25.1.0"}}                           # die letzten, die es für Intel-Macs fertig gibt
WEG_MAC = ("bin", "include", "share", "lib/pkgconfig", "lib/itcl*", "lib/thread*", "lib/*.tbd.in", "lib/python*/test", "lib/python*/idlelib", "lib/python*/turtledemo",
           "lib/python*/ensurepip", "lib/python*/pydoc_data", "lib/python*/config-*", "lib/python*/site-packages/*", "lib/python*/lib-dynload/_xx*", "lib/python*/lib-dynload/xx*",
           "lib/python*/**/__pycache__", "lib/tk*/demos")


def mac_info() -> dict:
    t = KENNUNG + ".trpf"
    return {"CFBundleName": "Tropfen", "CFBundleDisplayName": "Tropfen", "CFBundleIdentifier": KENNUNG, "CFBundleExecutable": "Tropfen", "CFBundleIconFile": "tropfen.icns",
            "CFBundlePackageType": "APPL", "CFBundleInfoDictionaryVersion": "6.0", "CFBundleShortVersionString": VERSION, "CFBundleVersion": str(STAND),
            "NSHighResolutionCapable": True, "NSRequiresAquaSystemAppearance": False, "LSApplicationCategoryType": "public.app-category.utilities",
            "NSMicrophoneUsageDescription": "Tropfen hört beim Live-Funk über das Mikrofon oder die Soundkarte zu und nimmt Sprachnachrichten auf.",
            "UTExportedTypeDeclarations": [{"UTTypeIdentifier": t, "UTTypeDescription": "Tropfen-Datei (verschlüsselt)", "UTTypeConformsTo": ["public.data"],
                                            "UTTypeTagSpecification": {"public.filename-extension": ["trpf"], "public.mime-type": "application/x-tropfen"}}],
            "CFBundleDocumentTypes": [{"CFBundleTypeName": "Tropfen-Datei", "CFBundleTypeRole": "Editor", "LSHandlerRank": "Owner", "LSItemContentTypes": [t]},
                                      {"CFBundleTypeName": "Datei zum Verschlüsseln", "CFBundleTypeRole": "Viewer", "LSHandlerRank": "None", "LSItemContentTypes": ["public.data", "public.folder"]}]}


def macho_pruefen(p: str, cpu: int) -> dict:
    """Unterschrift eines Mac-Programms nachrechnen (rcodesign kann „ad hoc“ nicht prüfen): Prüfsumme jeder Seite. → {Feld: Prüfsumme}"""
    with open(p, "rb") as f: b = f.read()
    if b[:4] == b"\xca\xfe\xba\xbe":                                                                       # mehrere Prozessoren in einer Datei: den passenden Teil
        for i in range(struct.unpack_from(">I", b, 4)[0]):
            c, _u, ab, lang, _x = struct.unpack_from(">5I", b, 8 + 20 * i)
            if c == cpu: b = b[ab:ab + lang]; break
        else: raise ValueError(f"{p}: kein Teil für diesen Prozessor")
    magie, c, _u, _art, zahl = struct.unpack_from("<5I", b, 0)
    if magie != 0xFEEDFACF or c != cpu: raise ValueError(f"{p}: falscher Prozessor")
    pos, sig = 32, 0
    for _ in range(zahl):
        k, lang = struct.unpack_from("<2I", b, pos)
        if k == 0x1D: sig = struct.unpack_from("<I", b, pos + 8)[0]                                         # LC_CODE_SIGNATURE
        pos += lang
    if not sig or struct.unpack_from(">I", b, sig)[0] != 0xFADE0CC0: raise ValueError(f"{p}: nicht unterschrieben")
    aus = None
    for i in range(struct.unpack_from(">I", b, sig + 8)[0]):
        art, ab = struct.unpack_from(">2I", b, sig + 12 + 8 * i)
        if art != 0 and art >> 12 != 1: continue                                                            # CodeDirectory (0) und weitere davon (0x1000 …)
        d = sig + ab
        magie, _l, _v, flaggen, hash_ab, _id, besonders, seiten, grenze = struct.unpack_from(">9I", b, d); gross, typ, _pl, seite = struct.unpack_from(">4B", b, d + 36)
        rechne = {(1, 20): hashlib.sha1, (2, 32): hashlib.sha256}.get((typ, gross))                         # SHA-1 nur zusätzlich, für alte Macs
        if magie != 0xFADE0C02 or not rechne or not flaggen & 2: raise ValueError(f"{p}: unerwartete Unterschrift")
        for n in range(seiten):
            if rechne(b[n << seite:min((n + 1) << seite, grenze)]).digest() != b[d + hash_ab + gross * n:d + hash_ab + gross * (n + 1)]: raise ValueError(f"{p}: Seite {n} verändert")
        if typ == 2: aus = {n: b[d + hash_ab - 32 * n:d + hash_ab - 32 * n + 32] for n in range(1, besonders + 1)}
    if aus is None: raise ValueError(f"{p}: keine SHA-256-Unterschrift")
    return aus


def mac_pruefen(app: str, art: str):
    """Die fertige App so prüfen, wie macOS es tut: jede Programmdatei für diesen Prozessor und unterschrieben, jede andere Datei im Siegel."""
    cpu = 0x0100000C if art == "arm64" else 0x01000007; summe = lambda p: hashlib.sha256(open(p, "rb").read()).digest()
    inhalt = os.path.join(app, "Contents"); siegel = os.path.join(inhalt, "_CodeSignature", "CodeResources")
    haupt = macho_pruefen(os.path.join(inhalt, "MacOS", "Tropfen"), cpu)
    if haupt.get(1) != summe(os.path.join(inhalt, "Info.plist")) or haupt.get(3) != summe(siegel): raise ValueError("Siegel der App stimmt nicht")
    with open(siegel, "rb") as f: liste = plistlib.load(f)["files2"]
    n = m = 0
    for wo, _o, namen in os.walk(inhalt):
        for name in namen:
            p = os.path.join(wo, name); r = os.path.relpath(p, inhalt).replace(os.sep, "/"); n += 1
            if not os.path.islink(p):
                with open(p, "rb") as f: kopf = f.read(4)
                if kopf in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe") and not p.endswith(".class"): macho_pruefen(p, cpu); m += 1
            if r in ("MacOS/Tropfen", "Info.plist", "PkgInfo", "_CodeSignature/CodeResources"): continue
            e = liste.get(r)
            if not e: raise ValueError(f"nicht im Siegel: {r}")
            if e.get("symlink") != os.readlink(p) if os.path.islink(p) else "hash2" in e and e["hash2"] != summe(p): raise ValueError(f"anders als im Siegel: {r}")
    print(f"    geprüft: {n} Dateien im Siegel, {m} Programmdateien unterschrieben")


def mac(q: Quelle, ziel: str, arbeit: str):
    nur_linux(); py = python_linux(arbeit)
    rc = os.path.join(arbeit, "rcodesign")
    if not os.path.exists(rc):
        with tarfile.open(holen("rcodesign.tar.gz", arbeit)) as t:
            i = next(m for m in t.getmembers() if m.name.endswith("/rcodesign"))
            with open(rc, "wb") as f: f.write(t.extractfile(i).read())
        os.chmod(rc, 0o755)
    for art, (cpu, ab, plattform) in MAC.items():
        sage(f"macOS ({'Apple Silicon' if art == 'arm64' else 'Intel'}): App zusammensetzen")
        app = os.path.join(frisch(os.path.join(arbeit, "mac-" + art)), "Tropfen.app"); res = os.path.join(app, "Contents", "Resources"); os.makedirs(res)
        with tarfile.open(holen(f"python-{art}.tar.gz", arbeit)) as t: t.extractall(res, filter="data") if hasattr(tarfile, "data_filter") else t.extractall(res)
        heim = os.path.join(res, "python")
        os.makedirs(os.path.join(app, "Contents", "MacOS"))
        starter = os.path.join(app, "Contents", "MacOS", "Tropfen")
        lauf(py, "-m", "ziglang", "cc", "-target", f"{cpu}-macos.{ab}", "-O2", "-s", "-I", os.path.join(heim, "include", "python" + PY_KURZ),
             os.path.join(ROOT, "packaging", "macos", "starter.c"), "-o", starter, "-L", os.path.join(heim, "lib"), "-lpython" + PY_KURZ,
             "-Wl,-rpath,@executable_path/../Resources/python/lib", "-Wl,-headerpad,0x1000")
        for m in WEG_MAC:
            for p in glob.glob(os.path.join(heim, m), recursive=True): shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.remove(p)
        rad = frisch(os.path.join(arbeit, "raeder-" + art)); sp = os.path.join(heim, "lib", "python" + PY_KURZ, "site-packages"); os.makedirs(sp, exist_ok=True)
        liste = [z.split("==") for z in open(os.path.join(ROOT, "packaging", "pakete.txt"), encoding="utf-8").read().split("\n") if z and not z.startswith("#")]
        lauf(py, "-m", "pip", "download", "--quiet", "--disable-pip-version-check", "--no-deps", "--only-binary=:all:", "--platform", plattform, "--python-version", PY_KURZ,
             "--implementation", "cp", "-d", rad, *(f"{n}=={MAC_FASSUNG.get(art, {}).get(n, v)}" for n, v in liste))
        for w in sorted(glob.glob(os.path.join(rad, "*.whl"))):
            with zipfile.ZipFile(w) as z: z.extractall(sp)
        for p in glob.glob(os.path.join(sp, "tkinterdnd2", "tkdnd", "*")):                            # nur die Fassung für diesen Mac und Tk 9
            if os.path.isdir(p) and os.path.basename(p) != f"osx-{art}-tcl9": shutil.rmtree(p)
        for p in glob.glob(os.path.join(sp, "**", "tests"), recursive=True): shutil.rmtree(p, ignore_errors=True)
        dort = os.path.join(res, "app")
        q.auspacken(dort, q.unter("tropfen", "LICENSE")); shutil.copy(os.path.join(ROOT, "packaging", "macos", "start.py"), dort)
        shutil.copy(os.path.join(ROOT, "packaging", "macos", "tropfen.icns"), res)
        with open(os.path.join(app, "Contents", "Info.plist"), "wb") as f: plistlib.dump({**mac_info(), "LSMinimumSystemVersion": ab}, f)
        with open(os.path.join(app, "Contents", "PkgInfo"), "w") as f: f.write("APPL????")
        # Übersetzten Code gleich mitgeben (in die unterschriebene App schreibt Python nichts mehr hinein); er hängt nicht von der Dateizeit ab
        lauf(py, "-m", "compileall", "-q", "-j", "0", "--invalidation-mode", "unchecked-hash", "-s", res, "-p", "/Tropfen.app", os.path.join(heim, "lib"), dort, stdout=subprocess.DEVNULL)
        # Ohne Apple-Zertifikat: „Ad-hoc“-Unterschrift über die ganze App – ohne sie startet auf Apple Silicon gar nichts
        lauf(rc, "sign", "--config-file", os.devnull, app, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        mac_pruefen(app, art)
        alle = {}
        for wo, ordner, namen in os.walk(app):
            for n in namen + [o for o in ordner if os.path.islink(os.path.join(wo, o))]:
                p = os.path.join(wo, n); r = os.path.relpath(p, os.path.dirname(app))
                alle[r] = (os.readlink(p).encode(), "link") if os.path.islink(p) else (open(p, "rb").read(), bool(os.stat(p).st_mode & 0o111))
        zip_schreiben(os.path.join(ziel, f"Tropfen-{VERSION}-macos-{art}.zip"), alle)


def summen(ziel: str):
    sage("SHA256SUMS.txt")
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from release_pruefsummen import lesen, schreiben
    text = schreiben(ziel); print(text, end=""); da = lesen(text)
    soll = [f"Tropfen-{VERSION}-{x}" for x in ("windows-x64.msi", "windows-x64-portable.zip", "windows-x86.msi", "windows-x86-portable.zip", "linux-x64.AppImage",
            "linux-x64.tar.gz", "macos-arm64.zip", "macos-x64.zip", "android.apk", "android-32bit.apk")]
    for n in soll:                                                                                          # nur ein Hinweis: ein Teil darf später kommen
        if n not in da: print(f"Hinweis: {n} fehlt noch")
        elif da[n][1] < STAND: print(f"Hinweis: {n} ist von einem älteren Stand ({da[n][1]})")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("was", choices=("klein", "linux", "mac", "alles", "summen")); a.add_argument("ziel"); a.add_argument("--quelle"); a.add_argument("--arbeit")
    o = a.parse_args(); ziel = os.path.abspath(o.ziel); os.makedirs(ziel, exist_ok=True)
    if o.was == "summen": return summen(ziel)
    q = Quelle(o.quelle or os.path.join(os.path.dirname(ROOT), "src.zip"))
    arbeit = os.path.abspath(o.arbeit or os.path.join(os.path.expanduser("~"), ".cache", "tropfen-bau")); os.makedirs(arbeit, exist_ok=True)
    if o.was in ("klein", "alles"): klein(q, ziel)
    if o.was in ("linux", "alles"): linux(q, ziel, arbeit)
    if o.was in ("mac", "alles"): mac(q, ziel, arbeit)
    sage("fertig: " + ziel)


if __name__ == "__main__":
    main()
