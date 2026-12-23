"""(3.9.7) Alle PowerShell-Dateien im Repository (Bau-Werkzeuge für APK und Windows-Pakete, Vencord-Installer):
   kein typografisches Anführungszeichen im Code, UTF-8-BOM bei Umlauten, Syntax (tree-sitter, falls installiert).
   Anlass: ein fehlendes " in pc_bauen.ps1 fiel erst beim Doppelklick auf dem PC auf. Den echten Windows-PowerShell-
   Parser fährt zusätzlich GitHub (tests.yml, Windows-Job)."""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ps1_pruefen as pp
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n); fails += not c

try: files = subprocess.check_output(["git", "ls-files", "*.ps1"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).split()
except (OSError, subprocess.CalledProcessError):                   # aus einem Archiv ohne Git
    files = [os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/") for d, o, fs in os.walk(ROOT) for f in fs if f.endswith(".ps1") and "node_modules" not in d]
ok(len(files) >= 3 and "android/selbst-bauen/bauen.ps1" in files and "packaging/windows/selbst-bauen/pc_bauen.ps1" in files,
   f"{len(files)} PowerShell-Dateien gefunden (beide Bau-Werkzeuge dabei)")
mit_ts = True
for f in files:
    msgs, used = pp.check(os.path.join(ROOT, f)); mit_ts = mit_ts and used
    ok(not msgs, f + (": " + "; ".join(msgs[:3]) if msgs else ""))

# Die Prüfung selbst: genau der Fehler von heute (offener Text) und typografische Anführungszeichen werden gefunden
d = tempfile.mkdtemp()
def probe(text, bom=True):
    p = os.path.join(d, "probe.ps1"); open(p, "wb").write((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8")); return pp.check(p)[0]
ok(not probe('$a = "TargetDir=`"$z`""\r\nWrite-Host "fertig – gut"\r\n'), "richtiges Beispiel: keine Meldung")
ok(any("„" in m for m in probe('Write-Host "wie „yes“ in Android Studio"\n')), "„ “ mitten im Text wird gemeldet")
ok(not probe('# Kommentar mit „Anführungszeichen“\nWrite-Host "ok"\n'), "„ “ im Kommentar: harmlos")
ok(any("BOM" in m for m in probe('Write-Host "Prüfung"\n', bom=False)), "Umlaute ohne BOM werden gemeldet")
if mit_ts:
    ok(any("Syntaxfehler" in m for m in probe('$p = Start-Process x -ArgumentList "TargetDir=`"$z`"\r\nif ($a) { Write-Host "b" }\r\n')),
       "offener Text (der Fehler von heute) wird gemeldet")
else:
    print("Hinweis: tree-sitter fehlt – Syntaxprüfung übersprungen (pip install tree-sitter-language-pack)")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
