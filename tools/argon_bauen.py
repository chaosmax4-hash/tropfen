"""(3.9.7) Baut android/argon/argonteile.c für die 32-Bit-App: android/app/src/main/jniLibs/<armeabi-v7a|x86>/libtropfenargon.so

    python tools/argon_bauen.py               baut beide neu (braucht: python -m pip install ziglang==0.17.1)
    python tools/argon_bauen.py --pruefen     nichts ändern, nur vergleichen: Kommt aus dem Quelltext genau das heraus, was im Projekt liegt?

Die fertigen Dateien liegen im Projekt, damit zum Bauen der App kein C-Übersetzer nötig ist. tests/test_argonteile397.py baut sie nach und vergleicht
Byte für Byte. Die Bibliothek braucht nichts vom System (keine C-Bibliothek, keine Fäden) – darum genügt ein Übersetzer für irgendein Linux."""
import importlib.util, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUELLE = os.path.join(ROOT, "android", "argon", "argonteile.c")
ZIELE = {"armeabi-v7a": ("arm-linux-musleabi", "generic+v7a"), "x86": ("x86-linux-musl", "i686")}
SCHALTER = ["-std=gnu11", "-O3", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-nostdlib", "-fPIC", "-shared", "-s", "-fvisibility=hidden", "-fno-stack-protector",
            "-fno-exceptions", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
            "-Wl,--hash-style=both", "-Wl,-soname,libtropfenargon.so", "-Wl,-z,noexecstack", "-Wl,-z,relro,-z,now", "-Wl,--build-id=none", "-Wl,-z,max-page-size=4096"]


def fertig(abi: str) -> str: return os.path.join(ROOT, "android", "app", "src", "main", "jniLibs", abi, "libtropfenargon.so")


def bauen(abi: str) -> bytes:
    ziel, cpu = ZIELE[abi]
    with tempfile.TemporaryDirectory() as t:
        aus = os.path.join(t, "libtropfenargon.so")
        subprocess.run([sys.executable, "-m", "ziglang", "cc", "-target", ziel, f"-mcpu={cpu}", *SCHALTER, "-o", aus, os.path.basename(QUELLE)], check=True, cwd=os.path.dirname(QUELLE))
        with open(aus, "rb") as f: return f.read()


def main() -> int:
    if not importlib.util.find_spec("ziglang"): print("Es fehlt: python -m pip install ziglang==0.17.1"); return 1
    falsch = 0
    for abi in ZIELE:
        neu, ort = bauen(abi), fertig(abi)
        if "--pruefen" in sys.argv:
            with open(ort, "rb") as f: gleich = f.read() == neu
            print(f"{abi}: {'gleich' if gleich else 'ANDERS als im Projekt'}"); falsch += not gleich; continue
        os.makedirs(os.path.dirname(ort), exist_ok=True)
        with open(ort, "wb") as f: f.write(neu)
        print(f"{abi}: {len(neu)} Byte")
    return 1 if falsch else 0


if __name__ == "__main__": sys.exit(main())
