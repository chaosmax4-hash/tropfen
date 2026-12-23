"""(3.9.7) Baut die schnelle Laufwerks-Verschlüsselung: tropfen/laufwerk/kern/lwkern.c → lwkern.dll (Windows) bzw. lwkern.so.1 (Linux).

    python tools/kern_bauen.py [Zieldatei]        --muss: klappt es auf 64-Bit-Windows/-Linux nicht, mit Fehler enden (GitHub-Abläufe)

Nur 64-Bit-Intel/AMD; anderswo und ohne Übersetzer (gcc oder clang) bleibt Tropfen bei Python – alles geht dann genauso, nur langsamer.
Danach wird die Bibliothek gleich gegen Python geprüft (laufwerk/kern/__init__.py, dieselbe Probe wie bei jedem Start)."""
import os, platform, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KERN = os.path.join(ROOT, "tropfen", "laufwerk", "kern")
WIN = sys.platform.startswith("win")
SCHALTER = ["-std=gnu11", "-O3", "-Wall", "-Wextra", "-fvisibility=hidden", "-shared", "-s"]


def uebersetzer() -> list:
    """gcc oder clang; unter Windows auch das MinGW, das auf den GitHub-Rechnern liegt."""
    orte = [os.environ.get("CC"), "gcc", "clang", "cc"] + ([r"C:\mingw64\bin\gcc.exe", r"C:\msys64\mingw64\bin\gcc.exe"] if WIN else [])
    return [p for p in (shutil.which(o) for o in orte if o) if p]


def passt() -> bool:
    return platform.machine().lower() in ("amd64", "x86_64") and sys.maxsize > 1 << 32 and sys.platform in ("win32", "linux")


def _extra(cc: str) -> list:
    if not WIN:
        return ["-fPIC", "-Wl,-z,relro,-z,now", "-Wl,--build-id=none"]
    if "clang" in os.path.basename(cc).lower():
        return ["-fuse-ld=lld", "-Wl,/Brepro"]
    # -static-libgcc: nichts aus der Umgebung des Übersetzers nötig; ohne Zeitstempel, damit gleicher Quelltext gleiche Dateien gibt.
    # Ausgerichtete Vektor-Befehle verboten: gcc richtet den Stapel unter 64-Bit-Windows nur auf 16 Byte aus, nimmt für 32-Byte-Werte
    # (AVX2) aber trotzdem Befehle, die 32 verlangen – das stürzt je nach Faden ab (GCC-Fehler 54412)
    return ["-static-libgcc", "-Wl,--no-insert-timestamp", "-Wa,-muse-unaligned-vector-move"]


def bauen(ziel: str) -> str:
    """Leerer Text = gebaut, sonst der Grund."""
    if not passt():
        return f"nur für 64-Bit-Windows und -Linux auf Intel/AMD (hier: {sys.platform}, {platform.machine()})"
    fehler = "kein gcc oder clang gefunden"
    for cc in uebersetzer():
        r = subprocess.run([cc, *SCHALTER, *_extra(cc), "-o", ziel, os.path.join(KERN, "lwkern.c")], capture_output=True, text=True)
        if r.returncode == 0:
            print(f"gebaut mit {cc}: {ziel} ({os.path.getsize(ziel)} Byte)" + (("\n" + r.stderr.strip()) if r.stderr.strip() else ""))
            return ""
        fehler = f"{cc}: {(r.stderr or r.stdout).strip()[-1500:]}"
    return fehler


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--muss"]
    ziel = os.path.abspath(args[0]) if args else os.path.join(KERN, "lwkern.dll" if WIN else "lwkern.so.1")
    fehler = bauen(ziel)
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
