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
# (3.9.7) schnelle Laufwerks-Verschlüsselung (C) – nur 64-Bit-Windows und -Linux; ohne sie rechnet Python
subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "kern_bauen.py")] + (["--muss"] if os.environ.get("GITHUB_ACTIONS") else []))
kern = os.path.join(ROOT, "tropfen", "laufwerk", "kern", "lwkern.dll" if sys.platform.startswith("win") else "lwkern.so.1")
if os.path.exists(kern): args[4:4] = ["--add-binary", kern + os.pathsep + os.path.join("tropfen", "laufwerk", "kern")]
if icon and os.path.exists(icon): args[4:4] = ["--icon", icon]
if sys.platform != "darwin": args = [a for a in args if a not in ("--osx-bundle-identifier", "io.github.chaosmax4-hash.tropfen")]
print(" ".join(args)); subprocess.check_call(args, cwd=ROOT)

# (3.9.7) macOS: Dateityp .trpf anmelden – Doppelklick im Finder öffnet Tropfen (Tk meldet die Datei der App, gui/app.py run()).
# Danach neu (ohne Zertifikat) signieren: eine Änderung an Info.plist macht die Signatur von PyInstaller ungültig.
if sys.platform == "darwin":
    import plistlib
    app = os.path.join(ROOT, "dist", "Tropfen.app"); p = os.path.join(app, "Contents", "Info.plist"); T = "io.github.chaosmax4-hash.tropfen.trpf"
    with open(p, "rb") as f: d = plistlib.load(f)
    d["UTExportedTypeDeclarations"] = [{"UTTypeIdentifier": T, "UTTypeDescription": "Tropfen-Datei (verschlüsselt)", "UTTypeConformsTo": ["public.data"],
                                        "UTTypeTagSpecification": {"public.filename-extension": ["trpf"], "public.mime-type": "application/x-tropfen"}}]
    d["CFBundleDocumentTypes"] = [{"CFBundleTypeName": "Tropfen-Datei", "CFBundleTypeRole": "Editor", "LSHandlerRank": "Owner", "LSItemContentTypes": [T]},
                                  {"CFBundleTypeName": "Datei zum Verschlüsseln", "CFBundleTypeRole": "Viewer", "LSHandlerRank": "None", "LSItemContentTypes": ["public.data", "public.folder"]}]
    with open(p, "wb") as f: plistlib.dump(d, f)
    subprocess.check_call(["codesign", "--force", "--deep", "--sign", "-", app]); subprocess.check_call(["codesign", "--verify", "--deep", app])
