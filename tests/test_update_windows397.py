"""3.9.7: Update der portablen Windows-Fassung – das Skript, das beim Beenden die Dateien austauscht.
   Überall: der Text des Skripts. Unter Windows (GitHub): wirklich durchgespielt, in einem Ordner mit Leerzeichen, Umlaut und
   Prozentzeichen, während noch ein zweites „Tropfen.exe“ läuft (wie das Laufwerke-Fenster)."""
import os, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from tropfen.data import update as U
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c

if len(sys.argv) > 1 and sys.argv[1] == "kind":              # das „beendete Tropfen“
    U.program_dir = lambda: sys.argv[3]
    U.apply_on_exit(sys.argv[2], "portable")
    sys.exit(0)

s = U.portable_skript("C:\\neu 50%\\x", "D:\\Tröpfchen 100%", 4711)
ok(s.endswith("\r\n") and "\n\n" not in s and s.count("\r\n") == s.count("\n"), "Zeilenenden wie Windows sie braucht")
ok('"C:\\neu 50%%\\x" "D:\\Tröpfchen 100%%" /E' in s and "PID eq 4711" in s, "Prozentzeichen im Pfad verdoppelt, Prozessnummer drin")
ok("timeout" not in s and s.index("goto warte") < s.index("robocopy") and 'if %N% gtr 120' in s, "wartet erst, kopiert dann, hört nach zwei Minuten auf")
s = U.portable_skript("C:\\neu", "E:\\", 1)
ok('"C:\\neu" "E:\\." /E' in s and s.count('"E:\\Tropfen.exe"') == 2, "Tropfen liegt direkt auf einem USB-Stick: der Pfad bleibt heil")
if not sys.platform.startswith("win"):
    print("(der echte Durchlauf braucht Windows – übersprungen)"); print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)

TMP = tempfile.mkdtemp(prefix="tropfen update 100% ä-")
dest, prep = os.path.join(TMP, "Tropfen portable"), os.path.join(TMP, "laden", "neu")
os.makedirs(os.path.join(dest, "_internal")); os.makedirs(os.path.join(prep, "_internal"))
shutil.copy(os.path.join(os.environ["SystemRoot"], "System32", "ping.exe"), os.path.join(dest, "Tropfen.exe"))
open(os.path.join(dest, "_internal", "alt.txt"), "w").write("alt")
open(os.path.join(prep, "Tropfen.exe"), "wb").write(b"NEUE FASSUNG"); open(os.path.join(prep, "_internal", "alt.txt"), "w").write("neu")
inhalt = lambda: (open(os.path.join(dest, "Tropfen.exe"), "rb").read(12) == b"NEUE FASSUNG", open(os.path.join(dest, "_internal", "alt.txt")).read())
laeuft = subprocess.Popen([os.path.join(dest, "Tropfen.exe"), "-n", "12", "127.0.0.1"], stdout=subprocess.DEVNULL)    # hält die Datei etwa 11 Sekunden fest
time.sleep(0.5)
r = subprocess.run([sys.executable, os.path.abspath(__file__), "kind", prep, dest], capture_output=True, text=True, timeout=60)
ok(r.returncode == 0, f"Tropfen beendet sich ({(r.stderr or '')[-200:]})")
time.sleep(5)
ok(laeuft.poll() is None and inhalt() == (False, "alt"), "ein zweites Tropfen läuft noch: es ist nichts ausgetauscht, auch keine einzelne Datei")
laeuft.wait(60); t0 = time.time()
while inhalt() != (True, "neu") and time.time() - t0 < 30: time.sleep(0.5)
ok(inhalt() == (True, "neu"), f"danach ist alles ausgetauscht ({time.time() - t0:.1f} s später)")
time.sleep(1); shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
