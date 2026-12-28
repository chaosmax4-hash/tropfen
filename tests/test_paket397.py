"""(3.9.7) Das pip-Paket (pyproject.toml) enthält ALLE Datendateien von tropfen/ – sonst fehlen sie nach
   „pip install tropfen“ (so war es mit core/staerke_listen.json: die Passwort-Stärke brach mit FileNotFoundError ab).
   Prüft statisch: jede Nicht-.py-Datei unter tropfen/ passt zu einem Muster in [tool.setuptools.package-data]."""
import fnmatch, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n); fails += not c

text = open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8").read()
m = re.search(r"\[tool\.setuptools\.package-data\][^\[]*?^tropfen\s*=\s*\[([^\]]*)\]", text, re.M | re.S)
ok(m is not None, "package-data für „tropfen“ steht in pyproject.toml")
muster = re.findall(r'"([^"]+)"', m.group(1)) if m else []
try:
    files = subprocess.check_output(["git", "ls-files", "tropfen"], cwd=ROOT, text=True).split()
except Exception:                                       # ohne git (z. B. aus dem Zip): alle Dateien des Ordners
    files = [os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/") for d, _, fs in os.walk(os.path.join(ROOT, "tropfen")) for f in fs]
daten = [f for f in files if not f.endswith((".py", ".pyc")) and "__pycache__" not in f]
ok(len(daten) >= 2, f"{len(daten)} Datendateien unter tropfen/ gefunden")
for f in daten:
    rel = f[len("tropfen/"):]
    ok(any(fnmatch.fnmatch(rel, pat) for pat in muster), f"{f} ist im pip-Paket (Muster {muster})")

# ---- (3.9.7) Pakete vom eigenen PC (packaging/pakete.py): nur, was im Quelltext steht, und immer Byte für Byte gleich
import hashlib, io, json, plistlib, struct, tempfile, zipfile
sys.path.insert(0, os.path.join(ROOT, "packaging")); import pakete as P
try: alle = subprocess.check_output(["git", "-c", "core.quotepath=off", "ls-files", "-z"], cwd=ROOT).decode("utf-8").split("\0")[:-1]
except Exception: alle = [os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/") for d, _o, fs in os.walk(ROOT) for f in fs if "node_modules" not in d and "__pycache__" not in d and ".git" not in d.split(os.sep)]
T = tempfile.mkdtemp(); src = os.path.join(T, "src.zip")
with zipfile.ZipFile(src, "w") as z:
    for f in alle:
        if os.path.isfile(os.path.join(ROOT, f)):
            i = zipfile.ZipInfo("src/" + f); i.external_attr = (0o755 if f.endswith(".sh") else 0o644) << 16; z.writestr(i, open(os.path.join(ROOT, f), "rb").read())
def machen(n):
    o = os.path.join(T, n); os.makedirs(o); aus = sys.stdout; sys.stdout = io.StringIO()
    try: P.klein(P.Quelle(src), o)
    finally: sys.stdout = aus
    return o, {f: hashlib.sha256(open(os.path.join(o, f), "rb").read()).hexdigest() for f in os.listdir(o)}
o, eins = machen("a"); _o, zwei = machen("b")
ok(eins == zwei and len(eins) == 6 and all(f.startswith("Tropfen") for f in eins), "sechs kleine Pakete, zweimal gemacht: Byte für Byte gleich")
name = lambda art: next(f for f in eins if art in f)
def zip_(art):                                          # ganz eingelesen: unter Windows ließe sich eine offene Datei nicht weglegen
    z = zipfile.ZipFile(io.BytesIO(open(os.path.join(o, name(art)), "rb").read())); return z, z.namelist()
z, n = zip_("Tropfen_3"); kopf = n[0].split("/")[0]
ok(all(x.startswith(kopf + "/") for x in n) and f"{kopf}/Tropfen.pyw" in n and f"{kopf}/tropfen/gui/help_ja.py" in n and not [x for x in n if "/tests/" in x or "__pycache__" in x or "/packaging/" in x], "Python-Fassung: vollständig, ohne Tests und Bau-Werkzeug")
z, n = zip_("Discord"); ok(any(x.endswith("Tropfen.plugin.js") for x in n) and any("/vencord/" in x for x in n) and all((z.getinfo(x).external_attr >> 16) & 0o111 for x in n if x.endswith(".sh")), "Discord-Paket: Plugin, Vencord, Installer (die .sh sind ausführbar)")
z, n = zip_("chrome"); m = json.loads(z.read("manifest.json")); ok("service_worker" in m["background"] and "manifest.firefox.json" not in n, "Erweiterung für Chrome und Edge")
z, n = zip_("firefox"); m = json.loads(z.read("manifest.json")); ok("scripts" in m["background"] and m["browser_specific_settings"]["gecko"]["data_collection_permissions"] == {"required": ["none"]}, "Erweiterung für Firefox, mit der Angabe zu Daten, die der Laden von Mozilla verlangt")
z, n = zip_("Web"); ok("index.html" in n and "app.js" in n, "Web-App")
P.weglegen(os.path.join(o, name("Web"))); ok(not os.path.exists(os.path.join(o, name("Web"))) and len(os.listdir(os.path.join(o, "alt - NICHT hochladen"))) == 1, "alte Pakete werden weggelegt, nicht gelöscht")
echt, schlaf, mal = os.replace, P.time.sleep, []; P.time.sleep = lambda _s: None
def klemmt(a, b):                                       # Windows: Virenschutz hält die neue Datei kurz fest
    mal.append(1)
    if len(mal) < 4: raise PermissionError(13, "in Benutzung", a)
    echt(a, b)
def zu(a, b): raise PermissionError(13, "in Benutzung", a)
try:
    a, b = os.path.join(T, "neu.txt"), os.path.join(T, "alt.txt"); open(a, "w").write("neu"); open(b, "w").write("alt")
    os.replace = klemmt; P.ersetzen(a, b); ok(open(b).read() == "neu" and len(mal) == 4, "Datei kurz festgehalten: noch einmal versuchen")
    open(a, "w").write("neuer"); os.replace = zu
    try: P.ersetzen(a, b); m = ""
    except SystemExit as e: m = str(e)
    ok(m.startswith("alt.txt ist gerade in einem anderen Programm offen"), "Datei bleibt offen: klare Meldung statt Programmabsturz")
finally: os.replace, P.time.sleep = echt, schlaf

# ---- Mac-App: Info.plist und die eigene Gegenprobe der Unterschrift (an einem nachgebauten Programm)
i = plistlib.loads(plistlib.dumps(P.mac_info())); ok(i["CFBundleExecutable"] == "Tropfen" and i["NSMicrophoneUsageDescription"] and i["CFBundleDocumentTypes"][0]["LSItemContentTypes"], "Mac-App: Name, Mikrofon-Erlaubnis (ohne sie bricht macOS ab) und Dateityp .trpf")
def macho(code: bytes, falsch=False):
    seiten = [code[k:k + 4096] for k in range(0, len(code) + 48, 4096)]; ab = 32 + 16; gesamt = struct.pack("<8I", 0xFEEDFACF, 0x0100000C, 0, 2, 1, 16, 0, 0) + struct.pack("<4I", 0x1D, 16, 0, 0) + code
    grenze = len(gesamt); gesamt = gesamt[:40] + struct.pack("<2I", grenze, 0) + gesamt[48:]
    h = [hashlib.sha256(gesamt[k:k + 4096]).digest() for k in range(0, grenze, 4096)]
    cd = struct.pack(">9I4B", 0xFADE0C02, 0, 0x20400, 2, 44 + 96, 44, 3, len(h), grenze, 32, 2, 0, 12) + b"\0" * 4 + b"3" * 32 + b"2" * 32 + b"1" * 32 + b"".join(h)
    p = os.path.join(T, "prog"); d = gesamt + struct.pack(">5I", 0xFADE0CC0, 0, 1, 0, 20) + cd
    if falsch: d = d[:100] + bytes([d[100] ^ 1]) + d[101:]
    open(p, "wb").write(d); return p
try: r = P.macho_pruefen(macho(os.urandom(9000)), 0x0100000C)
except ValueError as e: r = str(e)
ok(isinstance(r, dict) and r[1] == b"1" * 32 and r[3] == b"3" * 32, f"Unterschrift eines Mac-Programms wird Seite für Seite nachgerechnet {r if isinstance(r, str) else ''}")
def fehler(p, cpu=0x0100000C):
    try: P.macho_pruefen(p, cpu); return ""
    except ValueError as e: return str(e)
ok("verändert" in fehler(macho(os.urandom(9000), True)) and "Prozessor" in fehler(macho(b"x" * 99), 0x01000007), "ein verändertes Byte oder der falsche Prozessor fällt auf")

# ---- Windows- und Linux-Programm: die Prüfung nach dem Bauen (an nachgebauten Dateien)
def pe(maschine, dlls, wein=False):                     # kleinste Windows-Datei mit einer Liste benötigter DLLs
    lang = maschine == 0x8664; opt = 240 if lang else 224; ordner = 112 if lang else 96; va, stelle = 0x1000, 0x400
    namen, tab = b"", b""; fuss = 20 * (len(dlls) + 1)
    for d in dlls: tab += struct.pack("<5I", 0, 0, 0, va + fuss + len(namen), 0); namen += d.encode() + b"\0"
    inhalt = tab + b"\0" * 20 + namen; kopf = b"MZ".ljust(60, b"\0") + struct.pack("<I", 0x80) + (b"Wine builtin DLL" if wein else b"").ljust(64, b"\0")
    o = bytearray(opt); struct.pack_into("<H", o, 0, 0x20B if lang else 0x10B); struct.pack_into("<2I", o, ordner + 8, va, len(tab) + 20)
    return (kopf + b"PE\0\0" + struct.pack("<2H3I2H", maschine, 1, 0, 0, 0, opt, 0) + bytes(o) + struct.pack("<8s4I16x", b".idata", len(inhalt), va, len(inhalt), stelle)).ljust(stelle, b"\0") + inhalt
ok(P.pe_lesen(pe(0x8664, ["KERNEL32.dll", "ucrtbase.dll"])) == (0x8664, ["kernel32.dll", "ucrtbase.dll"]) and P.pe_lesen(pe(0x14C, [])) == (0x14C, []), "Windows-Datei: Prozessor und benötigte DLLs werden gelesen")
ANGABEN = f"FileDescription\0Tropfen\0Tropfen.exe\0{P.VERSION} ({P.stand_text()})\0".encode("utf-16-le")
def programm(art, **mehr):
    o = tempfile.mkdtemp(dir=T); m = P.WIN[art][1]
    da = {**{n: b"x" for n in P.WIN_MUSS}, f"_internal/tkinterdnd2/tkdnd/win-{art}/pkgIndex.tcl": b"x", f"_internal/_sounddevice_data/portaudio-binaries/libportaudio{'64' if art == 'x64' else '32'}bit.dll": b"x",
          "Tropfen.exe": pe(m, ["KERNEL32.dll", "python313.dll", "api-ms-win-crt-heap-l1-1-0.dll"]) + ANGABEN, "_internal/python313.dll": pe(m, ["ADVAPI32.dll"])}
    if art == "x64": da["_internal/tropfen/laufwerk/kern/lwkern.dll"] = pe(m, ["KERNEL32.dll"])
    for n, b in {**da, **{k.replace("__", "/"): v for k, v in mehr.items()}}.items():
        if b is not None: p = os.path.join(o, n); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(b)
    aus = sys.stdout; sys.stdout = io.StringIO()
    try: P.windows_pruefen(o, art); return ""
    except ValueError as e: return str(e)
    finally: sys.stdout = aus
ok(programm("x64") == "" and programm("x86") == "", "vollständiges Windows-Programm, 64 und 32 Bit: gut")
ok("Fassung" in programm("x64", **{"Tropfen.exe": pe(0x8664, [])}), "Tropfen.exe ohne Namen und Fassung: abgelehnt")
ok("msvcp140.dll" in programm("x86", **{"_internal__rechnen.pyd": pe(0x14C, ["MSVCP140.dll"])}) and "Prozessor" in programm("x64", **{"_internal__falsch.pyd": pe(0x14C, [])})
   and "stammt aus Wine" in programm("x64", **{"_internal__nachbau.dll": pe(0x8664, [], True)}) and "fehlt im Paket" in programm("x64", **{"_internal__tropfen__laufwerk__kern__lwkern.dll": None}),
   "fehlende DLL, falscher Prozessor, DLL aus Wine, fehlende Datei: Es entsteht kein Paket")
o = tempfile.mkdtemp(dir=T); open(os.path.join(o, "a.so"), "wb").write(b"\x7fELF..\0GLIBC_2.2.5\0GLIBC_2.34\0GLIBC_2.38\0"); open(os.path.join(o, "b.txt"), "wb").write(b"\0GLIBC_2.99\0")
ok(P.glibc_noetig(o) == 38 > P.GLIBC, "Linux-Programm: Bibliotheken aus einem zu neuen System fallen auf")

# ---- fertige Pakete ausprobieren (tools/fertig_pruefen.py): Prüfsumme, Unterschrift, noch nicht hochgeladen
sys.path.insert(0, os.path.join(ROOT, "tools")); import fertig_pruefen as F, contextlib
o = tempfile.mkdtemp(dir=T); n1, n2 = f"Tropfen-{F.VERSION}-a.zip", f"Tropfen-{F.VERSION}-b.zip"
for n in (n1, n2): open(os.path.join(o, n), "wb").write(b"Inhalt")
open(os.path.join(o, "SHA256SUMS.txt"), "w").write(f"{hashlib.sha256(b'Inhalt').hexdigest()}  {n1}\n{'0' * 64}  {n2}\n")
with contextlib.redirect_stdout(io.StringIO()) as aus:
    q = F.Pakete(o); q.signiert = {n1: (hashlib.sha256(b"Inhalt").hexdigest(), 1)}; b1 = q.holen("a.zip"); gut = not F.fehler; q.holen("b.zip"); schlecht = len(F.fehler); b3 = q.holen("c.zip")
ok(b1 == b"Inhalt" and gut and schlecht == 2 and b3 is None and len(F.fehler) == 2 and "c.zip fehlt noch" in aus.getvalue(), "falsche Prüfsumme und fehlende Unterschrift fallen auf, eine noch fehlende Datei ist nur ein Hinweis")
from cryptography.hazmat.primitives import serialization as Z
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers
ok(F.schluessel_kennung(F.unterschrift.N, F.unterschrift.E) == hashlib.sha256(RSAPublicNumbers(F.unterschrift.E, F.unterschrift.N).public_key().public_bytes(Z.Encoding.DER, Z.PublicFormat.SubjectPublicKeyInfo)).hexdigest(),
   "Kennung des Tropfen-Schlüssels wie bei apksigner")

# ---- Pakete und Quelltext gehören zusammen: Datei für Datei wie im Repository, alle mit demselben Stand
o = tempfile.mkdtemp(dir=T); F.fehler.clear(); name = f"Tropfen_{F.VERSION.replace('.', '_')}.zip"
def quellzip(**anders):
    with zipfile.ZipFile(os.path.join(o, name), "w") as z:
        for p in ("tropfen/version.py", "LICENSE"): z.writestr("Tropfen/" + p, anders.get(p.split("/")[-1].split(".")[0], open(os.path.join(ROOT, p), "rb").read()))
    F.fehler.clear(); st = anders.get("stand", P.STAND); open(os.path.join(o, "SHA256SUMS.txt"), "w").write(f"# Stand {st}  {name}\n{'0' * 64}  {name}\n")
    with contextlib.redirect_stdout(io.StringIO()): F.quelltext(F.Pakete(o))
    return list(F.fehler)
a, b, c = quellzip(), quellzip(LICENSE=b"anders"), quellzip(stand=2020010101); ok(not a and len(b) == 1 and "anders: LICENSE" in b[0] and len(c) == 1 and "Stand" in c[0], "Release und Quelltext: gleich ist gut, eine geänderte Datei oder ein anderer Stand fällt auf"); F.fehler.clear()

# ---- Debian-Paket und Dateien für die Paket-Verzeichnisse
import shutil, tarfile
o = tempfile.mkdtemp(dir=T); prog = os.path.join(o, "prog"); os.makedirs(os.path.join(prog, "_internal")); open(os.path.join(prog, "Tropfen"), "wb").write(b"#!/bin/sh\necho ja\n"); os.chmod(os.path.join(prog, "Tropfen"), 0o755); open(os.path.join(prog, "_internal", "Größe.txt"), "w").write("x"); os.symlink("Größe.txt", os.path.join(prog, "_internal", "zeiger"))
roh = open(P.deb(prog, os.path.join(ROOT, "packaging", "linux"), os.path.join(ROOT, "LICENSE"), o), "rb").read(); teile, pos = {}, 8
while pos < len(roh): kopf = roh[pos:pos + 60]; lang = int(kopf[48:58]); teile[kopf[:16].decode().strip()] = roh[pos + 60:pos + 60 + lang]; pos += 60 + lang + lang % 2
t1, t2 = tarfile.open(fileobj=io.BytesIO(teile["control.tar.gz"])), tarfile.open(fileobj=io.BytesIO(teile["data.tar.xz"])); text = t1.extractfile("./control").read().decode(); inhalt = {m.name: m for m in t2.getmembers()}
ok(roh[:8] == b"!<arch>\n" and list(teile) == ["debian-binary", "control.tar.gz", "data.tar.xz"] and teile["debian-binary"] == b"2.0\n" and f"Version: {P.VERSION}-{P.STAND}\n" in text and "Architecture: amd64\n" in text and not text.count("\n\n"), "deb: Aufbau und Beschreibung")
ok(inhalt["./opt/tropfen/Tropfen"].mode == 0o755 and inhalt["./usr/bin/tropfen"].linkname == "/opt/tropfen/Tropfen" and inhalt["./opt/tropfen/_internal/zeiger"].issym() and "./usr/share/applications/tropfen.desktop" in inhalt and all(m.uid == 0 and m.uname == "root" for m in inhalt.values())
   and [m.name for m in t1.getmembers()] == ["./", "./control", "./md5sums"] or [m.name for m in t1.getmembers()] == [".", "./control", "./md5sums"], "deb: Programm, Befehl, Startmenü; gehört root; keine Skripte, die beim Installieren laufen")
if shutil.which("dpkg-deb"):
    r = subprocess.run(["dpkg-deb", "-x", os.path.join(o, f"Tropfen-{P.VERSION}-linux-x64.deb"), os.path.join(o, "aus")], capture_output=True, text=True); ok(r.returncode == 0 and subprocess.run([os.path.join(o, "aus", "opt", "tropfen", "Tropfen")], capture_output=True, text=True).stdout == "ja\n", "deb: dpkg packt es aus, das Programm läuft " + r.stderr)
for x in ("windows-x64.msi", "windows-x64-portable.zip", "windows-x86.msi", "windows-x86-portable.zip", "linux-x64.tar.gz"): open(os.path.join(o, f"Tropfen-{P.VERSION}-{x}"), "wb").write(x.encode())
sys.path.insert(0, os.path.join(ROOT, "tools")); import release_pruefsummen
with contextlib.redirect_stdout(io.StringIO()): release_pruefsummen.schreiben(o); v = P.verzeichnisse(o)
sicht = lambda p: open(os.path.join(v, *p.split("/")), encoding="utf-8").read(); sha = lambda x: hashlib.sha256(x.encode()).hexdigest()
ok(json.loads(sicht("scoop/tropfen.json"))["architecture"]["64bit"]["hash"] == sha("windows-x64-portable.zip") and sha("windows-x86.msi") in sicht("winget/chaosmax4-hash.Tropfen.installer.yaml") and sha("windows-x64.msi") in sicht("chocolatey/tools/chocolateyinstall.ps1")
   and sha("linux-x64.tar.gz") in sicht("aur/PKGBUILD") and sha("linux-x64.tar.gz") in sicht("aur/.SRCINFO") and f"pkgver={P.VERSION}" in sicht("aur/PKGBUILD") and not any("{{" in sicht(os.path.relpath(os.path.join(w_, n), v).replace(os.sep, "/")) for w_, _o, d in os.walk(v) for n in d if n != "LIESMICH.md"),
   "winget, Scoop, Chocolatey, AUR: Fassung und Prüfsummen eingesetzt, nichts bleibt offen")
if shutil.which("bash") and os.name != "nt": ok(subprocess.run(["bash", "-n", os.path.join(v, "aur", "PKGBUILD")]).returncode == 0, "PKGBUILD: gültig")
shutil.rmtree(T, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
