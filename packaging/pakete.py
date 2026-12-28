#!/usr/bin/env python3
"""Release-Pakete selbst machen – nie bei GitHub (3.9.7). Android: android/selbst-bauen. Alles auf einem Windows-PC in einem Rutsch:
   packaging/selbst-bauen/ALLES_BAUEN.bat.

   python3 packaging/pakete.py klein <Zielordner>    Python-Fassung, Discord-Plugin, Browser-Erweiterungen, Web-App (läuft überall)
   python3 packaging/pakete.py linux <Zielordner>    Linux: Tropfen-…-linux-x64.tar.gz, .AppImage und .deb (auf einem Linux mit 64 Bit)
   python3 packaging/pakete.py mac   <Zielordner>    macOS: Tropfen-…-macos-arm64.zip und -x64.zip mit Tropfen.app – zusammengesetzt aus
                                                     fertigen Teilen, ein Mac ist dafür nicht nötig (auf einem Linux mit 64 Bit)
   python3 packaging/pakete.py windows <Zielordner>  Windows: MSI und portables Zip, 64 und 32 Bit – auf einem Linux mit Wine, mit denselben
                                                     Werkzeugen wie auf einem Windows-PC (PC_PAKETE_BAUEN.bat); ein Fenster geht dabei nicht auf
   python3 packaging/pakete.py alles <Zielordner>    alle vier
   python3 packaging/pakete.py summen <Zielordner>   SHA256SUMS.txt für alle fertigen Dateien im Ordner
   python3 packaging/pakete.py verzeichnisse <Ordner> danach: Dateien für winget, Scoop, Chocolatey und AUR ausfüllen (packaging/verzeichnisse)

   Quelltext ist immer src.zip (git archive --prefix=src/): die Datei neben dem ausgepackten Ordner „src“, sonst mit --quelle DATEI. So kommt
   nichts hinein, was nicht im Repository steht. Der Inhalt der kleinen Pakete ist dadurch überall gleich (die gepackten Bytes hängen noch von zlib ab).
   Heruntergeladen wird nur mit fester Prüfsumme (Python, Werkzeuge) bzw. fester Fassung (Python-Pakete, packaging/pakete.txt), alles in den
   Arbeitsordner (--arbeit, sonst ~/.cache/tropfen-bau); installiert wird nichts."""
import argparse, calendar, getpass, glob, hashlib, io, os, platform, plistlib, re, shlex, shutil, stat, struct, subprocess, sys, tarfile, time, urllib.request, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tropfen.version import STAND, VERSION, stand_text                                                                  # noqa: E402

PY, PY_KURZ = "3.13.18", "3.13"
_PBS = f"https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-{PY}%2B20261215-{{}}-install_only_stripped.tar.gz"
_JRE = "https://github.com/adoptium/temurin17-binaries/releases/download/jdk-17.0.17%2B10/OpenJDK17U-jre_{}_windows_hotspot_17.0.17_10.zip"
LADEN = {                                                                                                   # Name: (Adresse, SHA-256 oder SHA-512)
    "python-linux.tar.gz": (_PBS.format("x86_64-unknown-linux-gnu"), "ff74eb4cbfedf13968cb04545b4626bbcd1c05bf976f7dbaa625cb5143ef44b7"),
    "python-arm64.tar.gz": (_PBS.format("aarch64-apple-darwin"), "d48c41b0e03bb060c3a87e18b00e4b1947671fb0286fa6c9066e1637f40c82c8"),
    "python-x64.tar.gz": (_PBS.format("x86_64-apple-darwin"), "f42a1c210e73a27dcbecb5bafc0ef6733b5d9f2606c73fc714ecef3e3428cfc0"),
    "appimagetool": ("https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage", "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"),
    "appimage-runtime": ("https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64", "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"),
    "rcodesign.tar.gz": ("https://github.com/indygreg/apple-platform-rs/releases/download/apple-codesign%2F0.29.0/"
                         "apple-codesign-0.29.0-x86_64-unknown-linux-musl.tar.gz", "dbe85cedd8ee4217b64e9a0e4c2aef92ab8bcaaa41f20bde99781ff02e600002"),
    "python-win-x64.tar.gz": (_PBS.format("x86_64-pc-windows-msvc"), "8eeb270d51cc9cd544cb6c314719f170b251859b61016ec7915494d016ef5932"),
    "python-win-x86.tar.gz": (_PBS.format("i686-pc-windows-msvc"), "11d7d3466da93ecad087bf3a4ea53d3038d28a80a211f7e922526c99300e697b"),
    "wix.5.0.2.nupkg": ("https://www.nuget.org/api/v2/package/wix/5.0.2", "f30ef0c74e2a986126539c5780be93ac24e8136eaf723b1937b26272703ae173"),
    "dotnet-runtime-8.0.12-win-x64.zip": ("https://download.visualstudio.microsoft.com/download/pr/463d3b85-bccb-477d-8ecc-7e70dfa250f9/"        # für WiX
                         "b95b5ffb83a79ede10fcbeb03abafc00/dotnet-runtime-8.0.12-win-x64.zip",
                         "6e08f5290183569daef70b558939246fb72930608e291c9941802a350918cca0f4ae30df0bb8fb07cd8f2b18aa4174506c9118892356dc84cd0c7fe6582c0d2d"),
    "jre-x64.zip": (_JRE.format("x64"), "bd17db1cc08b3a8a98cedc7b8b8a203f683793be65a9ffbe4ceaacde71fc2b6b"),                                    # daraus nur WIN_LAUFZEIT
    "jre-x86.zip": (_JRE.format("x86-32"), "89ece1b874eea3107aee11e0bd3370e3b40e45838786540dfd9f73e03ed3787b")}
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
    ist = (hashlib.sha512 if len(soll) == 128 else hashlib.sha256)(open(ziel, "rb").read()).hexdigest()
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


def raeder(py: str, arbeit: str, name: str, plattform: str, fassung: dict, mehr=()) -> tuple:
    """Python-Pakete (packaging/pakete.txt in den festen Fassungen, dazu „mehr“) für ein anderes System laden → (Ordner, Liste „Name==Fassung“)."""
    rad = frisch(os.path.join(arbeit, "raeder-" + name))
    liste = [z.split("==") for z in open(os.path.join(ROOT, "packaging", "pakete.txt"), encoding="utf-8").read().split("\n") if z and not z.startswith("#")]
    liste = [f"{n}=={fassung.get(n, v)}" for n, v in liste] + list(mehr)
    lauf(py, "-m", "pip", "download", "--quiet", "--disable-pip-version-check", "--no-deps", "--only-binary=:all:", "--platform", plattform, "--python-version", PY_KURZ,
         "--implementation", "cp", "-d", rad, *liste)
    return rad, liste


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


GLIBC = 35                                                                                                  # 2.35: Ubuntu 22.04, Debian 12, Fedora 36 – so steht es im README


def glibc_noetig(prog: str) -> int:
    """Das x der kleinsten C-Bibliothek 2.x, mit der alle Programmdateien laufen."""
    n = [0]
    for wo, _o, namen in os.walk(prog):
        for name in namen:
            with open(os.path.join(wo, name), "rb") as f: b = f.read()
            if b[:4] == b"\x7fELF": n += [int(x) for x in re.findall(rb"\0GLIBC_2\.(\d+)(?:\.\d+)?(?=\0)", b)]
    return max(n)


def linux(q: Quelle, ziel: str, arbeit: str):
    nur_linux(); sage("Linux: Programm bauen (PyInstaller)")
    py = python_linux(arbeit); src = frisch(os.path.join(arbeit, "linux-src")); q.auspacken(src)
    umgebung = {**os.environ, **portaudio(arbeit), "PYTHONDONTWRITEBYTECODE": "1", "SOURCE_DATE_EPOCH": str(calendar.timegm(ZEIT + (0, 0, 0)))}
    lauf(py, os.path.join(src, "packaging", "build_pc.py"), "--kern-muss", cwd=src, env=umgebung)
    prog = os.path.join(src, "dist", "Tropfen")
    for p in glob.glob(os.path.join(prog, "_internal", "libasound.so*")): os.remove(p)      # muss die des Systems sein: nur sie kennt dessen Ton-Dienst (PipeWire, PulseAudio)
    lauf(os.path.join(prog, "Tropfen"), "selbsttest", env={k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"}); n = glibc_noetig(prog)
    if n > GLIBC: sys.exit(f"Dieses Programm liefe erst ab glibc 2.{n}, versprochen ist 2.{GLIBC}: Bibliotheken aus diesem System sind zu neu. Bitte auf Ubuntu 22.04 bauen.")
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
    paket = deb(prog, os.path.join(src, "packaging", "linux"), os.path.join(src, "LICENSE"), ziel)
    for p in (tgz, bild, paket): print(f"    {os.path.basename(p)}  {os.path.getsize(p) / 1048576:.1f} MB")


DEB_BRAUCHT = f"libc6 (>= 2.{GLIBC}), libx11-6, libxext6, libasound2t64 | libasound2"


def deb(prog: str, linux_ordner: str, lizenz: str, ziel: str) -> str:
    """Paket für Debian, Ubuntu, Mint – ohne fremdes Werkzeug: ein ar-Archiv mit Beschreibung und Inhalt. Es enthält keine Skripte, die beim
       Installieren als root liefen. Nach /opt/tropfen, dazu Startmenü-Eintrag, Symbol und der Befehl „tropfen“."""
    zeit = calendar.timegm(ZEIT + (0, 0, 0)); groesse, summen_, baum = 0, [], []
    baum.append(("opt/tropfen", None, 0o755))
    for wurzel, ordner, dateien in os.walk(prog):
        ordner.sort(); r = os.path.relpath(wurzel, prog); r = "" if r == "." else r + "/"
        for n in ordner:
            p = os.path.join(wurzel, n); baum.append((f"opt/tropfen/{r}{n}", p if os.path.islink(p) else None, 0o755))
        for n in sorted(dateien): p = os.path.join(wurzel, n); baum.append((f"opt/tropfen/{r}{n}", p, 0o755 if os.access(p, os.X_OK) else 0o644))
    for d in ("usr", "usr/bin", "usr/share", "usr/share/applications", "usr/share/icons", "usr/share/icons/hicolor", "usr/share/icons/hicolor/256x256",
              "usr/share/icons/hicolor/256x256/apps", "usr/share/doc", "usr/share/doc/tropfen"): baum.append((d, None, 0o755))
    baum += [("usr/share/applications/tropfen.desktop", os.path.join(linux_ordner, "tropfen.desktop"), 0o644), ("usr/share/doc/tropfen/copyright", lizenz, 0o644),
             ("usr/share/icons/hicolor/256x256/apps/tropfen.png", os.path.join(linux_ordner, "tropfen.png"), 0o644)]

    def eintrag(t, name, art, inhalt=b"", rechte=0o644, zeiger=""):
        i = tarfile.TarInfo("./" + name); i.mtime, i.uname, i.gname, i.type, i.mode, i.linkname, i.size = zeit, "root", "root", art, rechte, zeiger, len(inhalt)
        t.addfile(i, io.BytesIO(inhalt) if art == tarfile.REGTYPE else None)
    inhalt = io.BytesIO()
    with tarfile.open(fileobj=inhalt, mode="w:xz", preset=6, format=tarfile.GNU_FORMAT) as t:
        eintrag(t, "", tarfile.DIRTYPE, rechte=0o755); eintrag(t, "opt", tarfile.DIRTYPE, rechte=0o755)
        for name, p, rechte in baum:
            if p is None: eintrag(t, name, tarfile.DIRTYPE, rechte=rechte)
            elif os.path.islink(p): eintrag(t, name, tarfile.SYMTYPE, rechte=0o777, zeiger=os.readlink(p))
            else:
                with open(p, "rb") as f: b = f.read()
                groesse += len(b); summen_.append(f"{hashlib.md5(b).hexdigest()}  {name}"); eintrag(t, name, tarfile.REGTYPE, b, rechte)
        for n in ("Tropfen", "tropfen"): eintrag(t, "usr/bin/" + n, tarfile.SYMTYPE, rechte=0o777, zeiger="/opt/tropfen/Tropfen")
    text = (f"Package: tropfen\nVersion: {VERSION}-{STAND}\nArchitecture: amd64\nMaintainer: chaosmax4-hash <chaosmax4-hash@users.noreply.github.com>\n"
            f"Installed-Size: {groesse // 1024 + 1}\nDepends: {DEB_BRAUCHT}\nSuggests: open-iscsi, policykit-1 | polkitd\nSection: utils\nPriority: optional\n"
            "Homepage: https://github.com/chaosmax4-hash/tropfen\nDescription: encrypts text, files, folders and whole drives in three layers\n"
            " Tropfen encrypts messages, files, folders and drives (S1, S2, S3), syncs keyrings\n between devices and works in Discord and in the browser.\n")
    kopf = io.BytesIO()
    with tarfile.open(fileobj=kopf, mode="w:gz", format=tarfile.GNU_FORMAT) as t:
        eintrag(t, "", tarfile.DIRTYPE, rechte=0o755); eintrag(t, "control", tarfile.REGTYPE, text.encode()); eintrag(t, "md5sums", tarfile.REGTYPE, ("\n".join(summen_) + "\n").encode())
    aus = os.path.join(ziel, f"Tropfen-{VERSION}-linux-x64.deb")
    with open(aus + ".neu", "wb") as f:
        f.write(b"!<arch>\n")
        for name, b in (("debian-binary", b"2.0\n"), ("control.tar.gz", kopf.getvalue()), ("data.tar.xz", inhalt.getvalue())):
            f.write(f"{name:<16}{zeit:<12}{0:<6}{0:<6}{'100644':<8}{len(b):<10}`\n".encode()); f.write(b + b"\n" * (len(b) % 2))
    os.replace(aus + ".neu", aus)
    return aus


# ------------------------------------------------------------------ macOS
MAC = {"arm64": ("aarch64", "11.0", "macosx_11_0_arm64"), "x64": ("x86_64", "10.15", "macosx_10_15_x86_64")}
MAC_FASSUNG = {"x64": {"cryptography": "48.0.1", "argon2-cffi-bindings": "25.1.0"}}                           # die letzten, die es für Intel-Macs fertig gibt
WEG_MAC = ("bin", "include", "share", "lib/pkgconfig", "lib/itcl*", "lib/thread*", "lib/*.tbd.in", "lib/python*/test", "lib/python*/idlelib", "lib/python*/turtledemo",
           "lib/python*/ensurepip", "lib/python*/pydoc_data", "lib/python*/config-*", "lib/python*/site-packages/*", "lib/python*/lib-dynload/_xx*", "lib/python*/lib-dynload/xx*",
           "lib/python*/**/__pycache__", "lib/tk*/demos")


def mac_info() -> dict:
    t, lw = KENNUNG + ".trpf", KENNUNG + ".tlw"
    return {"CFBundleName": "Tropfen", "CFBundleDisplayName": "Tropfen", "CFBundleIdentifier": KENNUNG, "CFBundleExecutable": "Tropfen", "CFBundleIconFile": "tropfen.icns",
            "CFBundlePackageType": "APPL", "CFBundleInfoDictionaryVersion": "6.0", "CFBundleShortVersionString": VERSION, "CFBundleVersion": str(STAND),
            "NSHighResolutionCapable": True, "NSRequiresAquaSystemAppearance": False, "LSApplicationCategoryType": "public.app-category.utilities",
            "NSMicrophoneUsageDescription": "Tropfen hört beim Live-Funk über das Mikrofon oder die Soundkarte zu und nimmt Sprachnachrichten auf.",
            "UTExportedTypeDeclarations": [{"UTTypeIdentifier": t, "UTTypeDescription": "Tropfen-Datei (verschlüsselt)", "UTTypeConformsTo": ["public.data"],
                                            "UTTypeTagSpecification": {"public.filename-extension": ["trpf"], "public.mime-type": "application/x-tropfen"}},
                                           {"UTTypeIdentifier": lw, "UTTypeDescription": "Tropfen-Laufwerk (verschlüsselt)", "UTTypeConformsTo": ["public.data"],
                                            "UTTypeTagSpecification": {"public.filename-extension": ["tlw"], "public.mime-type": "application/x-tropfen-laufwerk"}}],
            "CFBundleDocumentTypes": [{"CFBundleTypeName": "Tropfen-Datei", "CFBundleTypeRole": "Editor", "LSHandlerRank": "Owner", "LSItemContentTypes": [t]},
                                      {"CFBundleTypeName": "Tropfen-Laufwerk", "CFBundleTypeRole": "Editor", "LSHandlerRank": "Owner", "LSItemContentTypes": [lw]},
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
        rad, _l = raeder(py, arbeit, art, plattform, MAC_FASSUNG.get(art, {})); sp = os.path.join(heim, "lib", "python" + PY_KURZ, "site-packages"); os.makedirs(sp, exist_ok=True)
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


# ------------------------------------------------------------------ Windows, gebaut auf einem Linux mit Wine
WIN = {"x64": ("win_amd64", 0x8664), "x86": ("win32", 0x14C)}
WIN_FASSUNG = {"x86": {"cryptography": "48.0.1"}}                                                              # die letzte, die es für 32-Bit-Windows fertig gibt
WIN_BAUZEUG = ("pyinstaller==6.22.3", "pyinstaller-hooks-contrib==2026.11", "altgraph==0.17.5", "packaging==26.4", "pefile==2024.8.26", "pywin32-ctypes==0.2.3", "setuptools==84.2.1")
WIN_LAUFZEIT = ("ucrtbase.dll", "msvcp140.dll")                                                            # C- und C++-Laufzeit von Microsoft; Weitergeben ist erlaubt
WIN_MUSS = ("Tropfen.exe", "_internal/python313.dll", "_internal/tcl86t.dll", "_internal/tk86t.dll", "_internal/tropfen/i18n/en.json", "_internal/tropfen/core/staerke_listen.json",
            "_internal/tropfen/gui/tropfen.png", "_internal/fido2/public_suffix_list.dat")
# DLLs, die Windows 10 und neuer selbst mitbringt (alle anderen müssen im Paket liegen)
WIN_SYSTEM = set("advapi32 bcrypt bcryptprimitives cabinet cfgmgr32 comctl32 comdlg32 crypt32 dbghelp dnsapi dwmapi gdi32 imm32 iphlpapi kernel32 mpr msi msvcrt ncrypt netapi32 "
                 "normaliz ntdll ole32 oleaut32 powrprof propsys psapi rpcrt4 secur32 setupapi shell32 shlwapi ucrtbase user32 userenv uxtheme version winhttp wininet winmm winspool.drv "
                 "wintrust wldap32 ws2_32 wsock32".split())


def wein(arbeit: str, *befehl, konsole=False, cwd=None, frist=1500, **mehr) -> str:
    """Ein Windows-Programm in Wine laufen lassen → seine Ausgabe. Eigener Ordner und saubere Umgebung (Speicher-Einstellungen von außen bringen Wine zum
       Absturz); Ein- und Ausgabe über Leitungen, denn mit Dateien oder /dev/null kommt Python dort nicht zurecht."""
    um = {"HOME": os.path.expanduser("~"), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "WINEPREFIX": os.path.join(arbeit, "wine"), "WINEDEBUG": "-all", "PYTHONUTF8": "1",
          "WINEDLLOVERRIDES": "mshtml=;ucrtbase,msvcp140=n,b", "PYTHONDONTWRITEBYTECODE": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1", **mehr}
    b = ["wine", *(str(x) for x in befehl)]; print("    $", " ".join(b)[:300], flush=True)
    if konsole: b = ["script", "-qec", shlex.join(b), os.devnull]                                              # WiX braucht eine echte Konsole
    r = subprocess.run(b, input=b"", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=um, cwd=cwd, timeout=frist)
    text = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]|\r", "", r.stdout.decode("utf-8", "replace"))
    if r.returncode: sys.exit(f"{text[-4000:]}\nin Wine fehlgeschlagen (Rückgabe {r.returncode}): {' '.join(b)[:200]}")
    return text


def winpfad(arbeit: str, p: str) -> str:
    c = os.path.join(arbeit, "wine", "drive_c") + os.sep
    return ("C:\\" + p[len(c):] if p.startswith(c) else "Z:" + p).replace("/", "\\")


def wine_einrichten(arbeit: str) -> str:
    """Windows-Ordner für Wine anlegen → sein Laufwerk C:. Die nachgebaute Laufzeit von Wine kennt nicht alles, was numpy braucht, und darf nicht ins Paket; die echte liegt
       jedem Java für Windows bei. Ins Paket kommt davon nur msvcp140.dll für 32 Bit: Für 64 Bit bringt numpy sie selbst mit (gleiche Fassung)."""
    if not shutil.which("wine"): sys.exit("Für die Windows-Pakete fehlt Wine ab 9, auch für 32 Bit: dpkg --add-architecture i386; apt install wine wine64 wine32:i386")
    c = os.path.join(arbeit, "wine", "drive_c"); fertig = os.path.join(arbeit, "wine", "fertig")
    if not os.path.exists(fertig):
        sage("Wine einrichten"); frisch(os.path.join(arbeit, "wine")); wein(arbeit, "wineboot", "-i", WINEDLLOVERRIDES="mscoree,mshtml=")
        for art, ordner in (("x64", "system32"), ("x86", "syswow64")):
            with zipfile.ZipFile(holen(f"jre-{art}.zip", arbeit)) as z:
                for name in WIN_LAUFZEIT:
                    with open(os.path.join(c, "windows", ordner, name), "wb") as f: f.write(z.read(next(n for n in z.namelist() if n.endswith("/bin/" + name))))
        wein(arbeit, "reg", "add", r"HKCU\Software\Wine\WineDbg", "/v", "ShowCrashDialog", "/t", "REG_DWORD", "/d", "0", "/f")
        wix = os.path.join(c, "wix"); dn = os.path.join(c, "dotnet"); da = os.path.join(arbeit, "dotnet")         # dotnet: schon ausgepackt im Arbeitsordner (z. B. von einem PC) oder laden
        with zipfile.ZipFile(holen("wix.5.0.2.nupkg", arbeit)) as z: z.extractall(wix)
        if os.path.exists(os.path.join(da, "dotnet.exe")): shutil.copytree(da, dn)
        else:
            with zipfile.ZipFile(holen("dotnet-runtime-8.0.12-win-x64.zip", arbeit)) as z: z.extractall(dn)
        open(fertig, "w").close()
    return c


def pe_lesen(b: bytes) -> tuple:
    """Windows-Programm oder DLL → (Prozessor, benötigte DLLs in Kleinbuchstaben)."""
    kopf = struct.unpack_from("<I", b, 0x3C)[0]
    if b[kopf:kopf + 4] != b"PE\0\0": raise ValueError("kein Windows-Programm")
    maschine, zahl = struct.unpack_from("<2H", b, kopf + 4); gross = struct.unpack_from("<H", b, kopf + 20)[0]; opt = kopf + 24
    ordner = opt + (112 if struct.unpack_from("<H", b, opt)[0] == 0x20B else 96)
    teile = [struct.unpack_from("<4I", b, opt + gross + 40 * i + 8) for i in range(zahl)]                       # (Größe im Speicher, Adresse, Größe in der Datei, Stelle)
    stelle = lambda rva: next((d + rva - a for v, a, s, d in teile if a <= rva < a + max(v, s)), None)
    text = lambda rva: b[stelle(rva):b.index(b"\0", stelle(rva))].decode("ascii").lower()
    aus = []
    for nr, laenge, wo in ((1, 20, 12), (13, 32, 4)):                                                       # normale und erst bei Bedarf geladene DLLs
        rva = struct.unpack_from("<I", b, ordner + 8 * nr)[0]
        if not rva: continue
        p = stelle(rva)
        while struct.unpack_from("<I", b, p + wo)[0]: aus.append(text(struct.unpack_from("<I", b, p + wo)[0])); p += laenge
    return maschine, aus


def windows_pruefen(prog: str, art: str):
    """Das fertige Programm: alles da, nichts aus Wine hineingerutscht, jede Datei für den richtigen Prozessor, jede benötigte DLL im Paket oder Teil von Windows."""
    da = {os.path.relpath(os.path.join(w, n), prog).replace(os.sep, "/"): os.path.join(w, n) for w, _o, namen in os.walk(prog) for n in namen}
    muss = WIN_MUSS + ((f"_internal/tkinterdnd2/tkdnd/win-{art}/pkgIndex.tcl", f"_internal/_sounddevice_data/portaudio-binaries/libportaudio{'64' if art == 'x64' else '32'}bit.dll")
                       + (("_internal/tropfen/laufwerk/kern/lwkern.dll",) if art == "x64" else ()))
    fehlt = [m for m in muss if m not in da]
    if fehlt: raise ValueError(f"fehlt im Paket: {', '.join(fehlt)}")
    eigene = {os.path.basename(r).lower() for r in da}; n = 0
    for r, p in sorted(da.items()):
        with open(p, "rb") as f: b = f.read()
        if b[:2] != b"MZ": continue
        if b[0x40:0x60].startswith((b"Wine builtin DLL", b"Wine placeholder DLL")): raise ValueError(f"{r} stammt aus Wine")
        if re.search(r"(^|/)(portaudio-binaries|tkdnd)/", r): continue                                       # liegen für alle Prozessoren bei, das Programm nimmt die passende
        maschine, braucht = pe_lesen(b); n += 1
        if maschine != WIN[art][1]: raise ValueError(f"{r} ist für einen anderen Prozessor")
        weg = [d for d in braucht if d not in eigene and not d.startswith(("api-ms-win-", "ext-ms-win-")) and d.removesuffix(".dll") not in WIN_SYSTEM]
        if weg: raise ValueError(f"{r} braucht {', '.join(weg)} – weder im Paket noch in Windows")
    with open(da["Tropfen.exe"], "rb") as f: b = f.read()
    if any(x.encode("utf-16-le") not in b for x in ("FileDescription", "Tropfen.exe", f"{VERSION} ({stand_text()})")): raise ValueError("Tropfen.exe nennt weder Namen noch Fassung")
    if art == "x86" and "_internal/tropfen/laufwerk/kern/lwkern.dll" in da: raise ValueError("lwkern.dll gibt es nur für 64 Bit")
    print(f"    geprüft: {len(da)} Dateien, {n} Programmdateien für {art}, alle DLLs da, nichts aus Wine")


def msi_pruefen(arbeit: str, msi: str, c: str):
    """Einmal wirklich einspielen, das installierte Programm testen, wieder entfernen."""
    ort = os.path.join(c, "users", getpass.getuser(), "AppData", "Local", "Programs", "Tropfen"); exe = os.path.join(ort, "Tropfen.exe")
    wein(arbeit, "msiexec", "/i", winpfad(arbeit, msi), "/qn")
    if not os.path.exists(exe): sys.exit(f"{os.path.basename(msi)}: nach dem Installieren ist Tropfen.exe nicht da")
    wein(arbeit, winpfad(arbeit, exe), "selbsttest"); wein(arbeit, "msiexec", "/x", winpfad(arbeit, msi), "/qn")
    if os.path.exists(exe): sys.exit(f"{os.path.basename(msi)}: Tropfen.exe ist nach dem Entfernen noch da")
    print("    geprüft: installiert, Selbsttest gut, wieder entfernt")


def windows(q: Quelle, ziel: str, arbeit: str):
    nur_linux(); py = python_linux(arbeit); c = wine_einrichten(arbeit); w = lambda *t: winpfad(arbeit, os.path.join(*t))
    dort = frisch(os.path.join(c, "tropfen")); src = os.path.join(dort, "src"); q.auspacken(src); kern = os.path.join(src, "tropfen", "laufwerk", "kern", "lwkern.dll")
    sage("Schnelle Laufwerks-Verschlüsselung für Windows (C, zig)")
    lauf(py, os.path.join(src, "tools", "kern_bauen.py"), "--windows", "--muss", kern, env={**os.environ, "ZIG_GLOBAL_CACHE_DIR": os.path.join(arbeit, "zig")})
    if not os.path.exists(kern): sys.exit("lwkern.dll ist nicht entstanden")
    for art, (plattform, _m) in WIN.items():
        name = f"Tropfen-{VERSION}-windows-{art}"
        sage(f"Windows ({art}): Programm bauen (PyInstaller)")
        heim = frisch(os.path.join(dort, "python-" + art))
        with tarfile.open(holen(f"python-win-{art}.tar.gz", arbeit)) as t: t.extractall(heim, filter="data") if hasattr(tarfile, "data_filter") else t.extractall(heim)
        rad, liste = raeder(py, arbeit, "win-" + art, plattform, WIN_FASSUNG.get(art, {}), WIN_BAUZEUG)
        wpy = w(heim, "python", "python.exe")
        wein(arbeit, wpy, "-m", "pip", "install", "--no-index", "--no-deps", "--no-compile", "--find-links", w(rad), *liste)
        if art == "x86": os.remove(kern)                                                                    # nur für 64 Bit
        wein(arbeit, wpy, r"packaging\build_pc.py", *(["--kern-da"] if art == "x64" else []), cwd=src, SOURCE_DATE_EPOCH=str(calendar.timegm(ZEIT + (0, 0, 0))), PYTHONHASHSEED="1")
        prog = os.path.join(src, "dist", "Tropfen"); windows_pruefen(prog, art)
        wein(arbeit, w(prog, "Tropfen.exe"), "selbsttest"); print("    Selbsttest des fertigen Programms: gut")
        zip_schreiben(os.path.join(ziel, name + "-portable.zip"), {"Tropfen/" + os.path.relpath(os.path.join(wo, n), prog).replace(os.sep, "/"): (open(os.path.join(wo, n), "rb").read(), False)
                                                                   for wo, _o, namen in os.walk(prog) for n in namen})
        sage(f"Windows ({art}): MSI (WiX)")
        msi = os.path.join(dort, name + ".msi")
        # mszip statt LZX: das kann die Kabinett-Bibliothek von Wine; der Windows Installer liest beides
        wein(arbeit, r"C:\dotnet\dotnet.exe", r"C:\wix\tools\net6.0\any\wix.dll", "build", w(src, "packaging", "windows", "tropfen.wxs"), "-dcl", "mszip", "-d", "Version=" + VERSION,
             "-d", "Dist=" + w(prog), "-arch", art, "-pdbtype", "none", "-o", w(msi), konsole=True, DOTNET_ROLL_FORWARD="Major", DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_EnableWriteXorExecute="0")
        if not os.path.exists(msi) or os.path.getsize(msi) < 10 << 20: sys.exit("Das MSI ist nicht fertig geworden")
        msi_pruefen(arbeit, msi, c)
        shutil.copyfile(msi, os.path.join(ziel, name + ".msi.neu")); ersetzen(os.path.join(ziel, name + ".msi.neu"), os.path.join(ziel, name + ".msi"))
        print(f"    {name}.msi  {os.path.getsize(msi) / 1048576:.1f} MB")


def summen(ziel: str):
    sage("SHA256SUMS.txt")
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from release_pruefsummen import lesen, schreiben
    text = schreiben(ziel); print(text, end=""); da = lesen(text)
    soll = [f"Tropfen-{VERSION}-{x}" for x in ("windows-x64.msi", "windows-x64-portable.zip", "windows-x86.msi", "windows-x86-portable.zip", "linux-x64.AppImage",
            "linux-x64.tar.gz", "linux-x64.deb", "macos-arm64.zip", "macos-x64.zip", "android.apk", "android-32bit.apk")]
    for n in soll:                                                                                          # nur ein Hinweis: ein Teil darf später kommen
        if n not in da: print(f"Hinweis: {n} fehlt noch")
        elif da[n][1] < STAND: print(f"Hinweis: {n} ist von einem älteren Stand ({da[n][1]})")


def verzeichnisse(ziel: str) -> str:
    """Dateien für winget, Scoop, Chocolatey und AUR aus den Vorlagen (packaging/verzeichnisse): Fassung und Prüfsummen eingesetzt. Eingereicht wird
       nichts – dafür braucht jedes Verzeichnis ein eigenes Konto."""
    sage("Dateien für die Paket-Verzeichnisse")
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    from release_pruefsummen import lesen
    with open(os.path.join(ziel, "SHA256SUMS.txt"), encoding="utf-8") as f: da = lesen(f.read())
    vorlagen, aus = os.path.join(ROOT, "packaging", "verzeichnisse"), frisch(os.path.join(ziel, "Verzeichnisse"))

    def ersetzen(m):
        art, _p, was = m[1].partition(":")
        if art == "VERSION": return VERSION
        if art == "URL": return f"https://github.com/chaosmax4-hash/tropfen/releases/download/v{VERSION}"
        if art == "SHA":
            n = f"Tropfen-{VERSION}-{was}"
            if n not in da: sys.exit(f"{n} fehlt in SHA256SUMS.txt")
            return da[n][0]
        with open(os.path.join(ROOT, was), "rb") as f: return hashlib.sha256(f.read()).hexdigest()                # DATEI: liegt im Quelltext
    for wurzel, _o, dateien in os.walk(vorlagen):
        for n in dateien:
            p = os.path.join(wurzel, n); z = os.path.join(aus, os.path.relpath(p, vorlagen)); os.makedirs(os.path.dirname(z), exist_ok=True)
            with open(p, encoding="utf-8") as f: t = f.read()
            with open(z, "w", encoding="utf-8", newline="\n") as f: f.write(t if n == "LIESMICH.md" else re.sub(r"\{\{([^{}]+)\}\}", ersetzen, t))
    return aus


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("was", choices=("klein", "linux", "mac", "windows", "alles", "summen", "verzeichnisse")); a.add_argument("ziel"); a.add_argument("--quelle"); a.add_argument("--arbeit")
    o = a.parse_args(); ziel = os.path.abspath(o.ziel); os.makedirs(ziel, exist_ok=True)
    if o.was == "summen": return summen(ziel)
    if o.was == "verzeichnisse": print(verzeichnisse(ziel)); return
    q = Quelle(o.quelle or os.path.join(os.path.dirname(ROOT), "src.zip"))
    arbeit = os.path.abspath(o.arbeit or os.path.join(os.path.expanduser("~"), ".cache", "tropfen-bau")); os.makedirs(arbeit, exist_ok=True)
    if o.was in ("klein", "alles"): klein(q, ziel)
    if o.was in ("linux", "alles"): linux(q, ziel, arbeit)
    if o.was in ("mac", "alles"): mac(q, ziel, arbeit)
    if o.was in ("windows", "alles"): windows(q, ziel, arbeit)
    sage("fertig: " + ziel)


if __name__ == "__main__":
    main()
