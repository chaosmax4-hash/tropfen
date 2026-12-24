"""Baut das Programm für Windows und Linux als eigenständiges Paket (ohne installiertes Python) mit PyInstaller → dist/Tropfen/ (Ordner).
   Aufgerufen von PC_PAKETE_BAUEN.bat (Windows) und packaging/pakete.py linux und windows – nie bei GitHub (3.9.7).
   Die Mac-App setzt packaging/pakete.py mac zusammen.
   --kern-muss: ohne die schnelle Laufwerks-Verschlüsselung (C) nicht weiterbauen; --kern-da: sie liegt schon da, nur gegen Python prüfen."""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
icon = os.path.join(ROOT, "packaging", "windows", "tropfen.ico") if sys.platform.startswith("win") else None
args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--name", "Tropfen", "--windowed",
        "--collect-submodules", "tropfen", "--collect-data", "tropfen", "--hidden-import", "nacl.bindings",
        "--hidden-import", "argon2.low_level", "--hidden-import", "_cffi_backend", os.path.join(ROOT, "Tropfen.pyw")]
try:                                                              # (3.9) tkdnd für Drag & Drop (hinein und heraus)
    import tkinterdnd2  # noqa: F401
    args[4:4] = ["--collect-data", "tkinterdnd2"]
except ImportError:
    pass
# (3.9.7) schnelle Laufwerks-Verschlüsselung (C) – nur 64-Bit-Windows und -Linux; ohne sie rechnet Python
subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "kern_bauen.py")]
                      + (["--muss", "--pruefen"] if "--kern-da" in sys.argv else ["--muss"] if "--kern-muss" in sys.argv else []))
kern = os.path.join(ROOT, "tropfen", "laufwerk", "kern", "lwkern.dll" if sys.platform.startswith("win") else "lwkern.so.1")
if os.path.exists(kern): args[4:4] = ["--add-binary", kern + os.pathsep + os.path.join("tropfen", "laufwerk", "kern")]
if icon and os.path.exists(icon): args[4:4] = ["--icon", icon]
if os.environ.get("TROPFEN_PORTAUDIO"): args[4:4] = ["--add-binary", os.environ["TROPFEN_PORTAUDIO"] + os.pathsep + "."]          # Linux: Ton (pakete.py)
print(" ".join(args)); subprocess.check_call(args, cwd=ROOT)
