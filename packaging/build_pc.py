"""Baut das PC-Programm als eigenständiges Paket (ohne installiertes Python) mit PyInstaller – auf dem jeweiligen
   System im CI (Windows x64/x86, macOS, Linux): python packaging/build_pc.py  → dist/Tropfen/ (onedir)."""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
icon = os.path.join(ROOT, "packaging", "windows", "tropfen.ico") if sys.platform.startswith("win") else \
       os.path.join(ROOT, "packaging", "macos", "tropfen.icns") if sys.platform == "darwin" else None
args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--name", "Tropfen", "--windowed",
        "--collect-submodules", "tropfen", "--collect-data", "tropfen", "--hidden-import", "nacl.bindings",
        "--hidden-import", "argon2.low_level", "--hidden-import", "_cffi_backend",
        "--osx-bundle-identifier", "io.github.chaosmax4-hash.tropfen", os.path.join(ROOT, "Tropfen.pyw")]
try:                                                              # (3.9) tkdnd für Drag & Drop (hinein und heraus)
    import tkinterdnd2  # noqa: F401
    args[4:4] = ["--collect-data", "tkinterdnd2"]
except ImportError:
    pass
if icon and os.path.exists(icon): args[4:4] = ["--icon", icon]
if sys.platform != "darwin": args = [a for a in args if a not in ("--osx-bundle-identifier", "io.github.chaosmax4-hash.tropfen")]
print(" ".join(args)); subprocess.check_call(args, cwd=ROOT)
