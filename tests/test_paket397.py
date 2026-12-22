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
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
