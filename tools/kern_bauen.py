"""(3.9.7) Baut die schnelle Laufwerks-Verschlüsselung: tropfen/laufwerk/kern/lwkern.c → lwkern.dll (Windows) bzw. lwkern.so.1 (Linux).

    python tools/kern_bauen.py [Zieldatei]        --muss: klappt es auf 64-Bit-Windows/-Linux nicht, mit Fehler enden (für die Pakete)
                                                  --windows: auf einem Linux die lwkern.dll für Windows bauen (mit zig, ohne Probe)
                                                  --pruefen: nichts bauen, nur die vorhandene Bibliothek gegen Python prüfen

Übersetzer: gcc oder clang, sonst zig aus dem Python-Paket „ziglang“ – so baut es ein Windows-PC, auf dem kein C-Übersetzer installiert ist
(packaging/windows/selbst-bauen/pc_bauen.ps1). Nur 64-Bit-Intel/AMD; anderswo und ganz ohne Übersetzer bleibt Tropfen bei Python – alles geht
dann genauso, nur langsamer. Danach wird die Bibliothek gleich gegen Python geprüft (laufwerk/kern/__init__.py, dieselbe Probe wie bei jedem Start)."""
import importlib.util, os, platform, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERN = os.path.join(ROOT, "tropfen", "laufwerk", "kern")
WIN = sys.platform.startswith("win")
SCHALTER = ["-std=gnu11", "-O3", "-Wall", "-Wextra", "-fvisibility=hidden", "-shared", "-s"]


def uebersetzer(windows: bool = WIN) -> list:
    """Befehle, die der Reihe nach probiert werden: gcc oder clang (unter Windows auch das MinGW der GitHub-Rechner), dann zig.
       windows auf einem Linux: nur zig, es baut für beide Systeme."""
    if windows != WIN: return [[sys.executable, "-m", "ziglang", "cc"]] if importlib.util.find_spec("ziglang") else []
    orte = [os.environ.get("CC"), "gcc", "clang", "cc"] + ([r"C:\mingw64\bin\gcc.exe", r"C:\msys64\mingw64\bin\gcc.exe"] if WIN else [])
    return [[p] for p in (shutil.which(o) for o in orte if o) if p] + ([[sys.executable, "-m", "ziglang", "cc"]] if importlib.util.find_spec("ziglang") else [])


def passt() -> bool:
    return platform.machine().lower() in ("amd64", "x86_64") and sys.maxsize > 1 << 32 and sys.platform in ("win32", "linux")


def _extra(cc: list, windows: bool = WIN) -> list:
    if "ziglang" in cc:                                    # „baseline“: läuft auf jedem 64-Bit-PC, nicht nur auf dem Prozessor, auf dem gebaut wird
        return ["-target", "x86_64-windows-gnu" if windows else "x86_64-linux-gnu.2.17", "-mcpu=baseline"] + ([] if windows else ["-fPIC", "-Wl,-z,relro,-z,now", "-Wl,--build-id=none"])
    if not WIN:
        return ["-fPIC", "-Wl,-z,relro,-z,now", "-Wl,--build-id=none"]
    if "clang" in os.path.basename(cc[0]).lower():
        return ["-fuse-ld=lld", "-Wl,/Brepro"]
    # -static-libgcc: nichts aus der Umgebung des Übersetzers nötig; ohne Zeitstempel, damit gleicher Quelltext gleiche Dateien gibt.
    # Ausgerichtete Vektor-Befehle verboten: gcc richtet den Stapel unter 64-Bit-Windows nur auf 16 Byte aus, nimmt für 32-Byte-Werte
    # (AVX2) aber trotzdem Befehle, die 32 verlangen – das stürzt je nach Faden ab (GCC-Fehler 54412)
    return ["-static-libgcc", "-Wl,--no-insert-timestamp", "-Wa,-muse-unaligned-vector-move"]


def bauen(ziel: str, mit=None, windows: bool = WIN) -> str:
    """Leerer Text = gebaut, sonst der Grund. mit: nur diese Übersetzer (für die Prüfung), sonst alle, die da sind."""
    if not passt():
        return f"nur für 64-Bit-Windows und -Linux auf Intel/AMD (hier: {sys.platform}, {platform.machine()})"
    fehler = "kein gcc oder clang gefunden (geht auch: python -m pip install ziglang)"
    for cc in mit or uebersetzer(windows):
        with tempfile.TemporaryDirectory() as t:           # manche Übersetzer legen noch andere Dateien daneben (.lib, .pdb) – die bleiben hier
            neu = os.path.join(t, os.path.basename(ziel))
            r = subprocess.run([*cc, *SCHALTER, *_extra(cc, windows), "-o", neu, os.path.join(KERN, "lwkern.c")], capture_output=True, text=True, errors="replace")
            if r.returncode == 0:
                shutil.copyfile(neu, ziel)
                print(f"gebaut mit {' '.join(cc)}: {ziel} ({os.path.getsize(ziel)} Byte)" + (("\n" + r.stderr.strip()) if r.stderr.strip() else ""))
                return ""
        fehler = f"{' '.join(cc)}: {(r.stderr or r.stdout).strip()[-1500:]}"
    return fehler


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; windows = WIN or "--windows" in sys.argv
    ziel = os.path.abspath(args[0]) if args else os.path.join(KERN, "lwkern.dll" if windows else "lwkern.so.1")
    fehler = "" if "--pruefen" in sys.argv else bauen(ziel, windows=windows)
    if not fehler and windows != WIN: return 0             # hier nicht ausführbar; geprüft wird sie unter Windows
    if not fehler:
        os.environ["TROPFEN_LWKERN"] = ziel
        sys.path.insert(0, ROOT)
        try:
            from tropfen.laufwerk import kern
            if kern.bibliothek() is not None:
                print("Probe gegen Python: gleich")
                return 0
            fehler = "Probe: " + kern.GRUND
        except ImportError as ex:                       # cryptography fehlt: gebaut, aber hier nicht prüfbar (Tropfen prüft beim Start)
            print(f"Probe übersprungen ({ex})")
            return 0
    print(("::warning::" if os.environ.get("GITHUB_ACTIONS") else "") + f"Schnelle Laufwerks-Verschlüsselung nicht gebaut – es rechnet Python: {fehler}")
    return 1 if "--muss" in sys.argv and passt() else 0


if __name__ == "__main__":
    sys.exit(main())
