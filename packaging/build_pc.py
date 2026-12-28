"""Baut das Programm für Windows und Linux als eigenständiges Paket (ohne installiertes Python) mit PyInstaller → dist/Tropfen/ (Ordner).
   Aufgerufen von PC_PAKETE_BAUEN.bat (Windows) und packaging/pakete.py linux und windows – nie bei GitHub (3.9.7).
   Die Mac-App setzt packaging/pakete.py mac zusammen.
   --kern-muss: ohne die schnelle Laufwerks-Verschlüsselung (C) nicht weiterbauen; --kern-da: sie liegt schon da, nur gegen Python prüfen."""
import datetime, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def angaben() -> str:
    """(3.9.7) Name, Fassung und Herkunft der Tropfen.exe: stehen in den Eigenschaften der Datei, im Task-Manager und in der Frage „Möchten Sie
       zulassen …“. Ohne sie ist es für Windows und Virenscanner irgendein namenloses Programm. Rückgabe: Datei für PyInstaller."""
    sys.path.insert(0, ROOT)
    from tropfen.version import STAND, VERSION, stand_text
    s = str(STAND); stunden = int((datetime.datetime(int(s[:4]), int(s[4:6]), int(s[6:8]), int(s[8:])) - datetime.datetime(2026, 1, 1)).total_seconds() // 3600)
    nummer = tuple(int(x) for x in VERSION.split(".")) + (min(65535, stunden),)          # vier Zahlen bis 65535: die vierte wächst mit jedem Stand
    texte = {"CompanyName": "Tropfen (github.com/chaosmax4-hash/tropfen)", "FileDescription": "Tropfen", "ProductName": "Tropfen", "ProductVersion": VERSION,
             "FileVersion": f"{VERSION} ({stand_text()})", "InternalName": "Tropfen", "OriginalFilename": "Tropfen.exe", "LegalCopyright": "MIT License"}
    zeilen = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in texte.items())
    p = os.path.join(tempfile.mkdtemp(prefix="tropfen-angaben-"), "angaben.txt")
    with open(p, "w", encoding="utf-8") as f:
        f.write(f"VSVersionInfo(ffi=FixedFileInfo(filevers={nummer}, prodvers={nummer}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),\n"
                f"  kids=[StringFileInfo([StringTable('040904B0', [{zeilen}])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])\n")
    return p


icon = os.path.join(ROOT, "packaging", "windows", "tropfen.ico") if sys.platform.startswith("win") else None
args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--name", "Tropfen", "--windowed",
        "--collect-submodules", "tropfen", "--collect-data", "tropfen", "--hidden-import", "nacl.bindings",
        "--hidden-import", "argon2.low_level", "--hidden-import", "_cffi_backend", os.path.join(ROOT, "Tropfen.pyw")]
try:                                                              # (3.9) tkdnd für Drag & Drop (hinein und heraus)
    import tkinterdnd2  # noqa: F401
    args[4:4] = ["--collect-data", "tkinterdnd2"]
except ImportError:
    pass
try:                                                              # (3.9.7) Sicherheitsschlüssel (FIDO2) und Windows Hello; samt der Liste der Domain-Endungen
    import fido2  # noqa: F401
    args[4:4] = ["--collect-data", "fido2"]
except ImportError:
    pass
# (3.9.7) schnelle Laufwerks-Verschlüsselung (C) – nur 64-Bit-Windows und -Linux; ohne sie rechnet Python
subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "kern_bauen.py")]
                      + (["--muss", "--pruefen"] if "--kern-da" in sys.argv else ["--muss"] if "--kern-muss" in sys.argv else []))
kern = os.path.join(ROOT, "tropfen", "laufwerk", "kern", "lwkern.dll" if sys.platform.startswith("win") else "lwkern.so.1")
if os.path.exists(kern): args[4:4] = ["--add-binary", kern + os.pathsep + os.path.join("tropfen", "laufwerk", "kern")]
if icon and os.path.exists(icon): args[4:4] = ["--icon", icon, "--version-file", angaben()]
if os.environ.get("TROPFEN_PORTAUDIO"): args[4:4] = ["--add-binary", os.environ["TROPFEN_PORTAUDIO"] + os.pathsep + "."]          # Linux: Ton (pakete.py)
print(" ".join(args)); subprocess.check_call(args, cwd=ROOT)
