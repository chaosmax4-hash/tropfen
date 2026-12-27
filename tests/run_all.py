#!/usr/bin/env python3
"""Alle Python-Prüfungen (Punkt 86: Tests gebündelt).  python tests/run_all.py [--schnell | --langsam] [--jobs N]
   Oberflächen-Tests brauchen tkinter (unter Linux ohne Bildschirm: xvfb-run python tests/run_all.py).
   (3.9.7) --jobs N: N Prüfdateien gleichzeitig (jede läuft ohnehin als eigener Prozess), Standard 1 = nacheinander.
   --langsam: nur die langsamen Prüfungen (zusammen mit einem --schnell-Lauf = alles).
   --schnell lässt fuzz39 nur 100 statt 300 Runden laufen; die volle Tiefe prüft GitHub (fuzz.yml: 3000 Runden je Push)."""
import concurrent.futures as cf, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
SLOW = {"test_core31.py", "test_gui31.py", "test_gui33.py", "test_gui34.py", "test_gui36.py", "test_gross36.py", "test_live34.py", "test_link36.py", "test_link38.py"}
LANG = SLOW | {"fuzz39.py", "test_laufwerk397.py", "test_radio34.py", "test_ofdm33.py"}   # gemessen die längsten
args = sys.argv[1:]
fremd = [a for i, a in enumerate(args) if a not in ("--schnell", "--langsam", "--jobs") and args[max(0, i - 1):i] != ["--jobs"]]
if fremd: print(__doc__); sys.exit(0 if fremd[0] in ("-h", "--help", "--hilfe") else 2)
jobs = max(1, int(args[args.index("--jobs") + 1])) if "--jobs" in args else 1
files = sorted(f for f in os.listdir(HERE) if f.startswith("test_") and f.endswith(".py")) + ["fuzz39.py"]
if "--schnell" in args: files = [f for f in files if f not in SLOW]
elif "--langsam" in args: files = [f for f in files if f in SLOW]


ZEIT = 900 if "--schnell" in args else 1800
# (3.9.7) hängt eine Prüfung (meist wartet ein Fenster auf eine Antwort), zeigt Python kurz vor dem Zeitlimit, wo jeder Faden steht
START = ("import faulthandler, os, runpy, sys; faulthandler.dump_traceback_later(float(sys.argv[1]), exit=True); sys.argv = sys.argv[2:]; "
         "sys.path[0] = os.path.dirname(sys.argv[0]); runpy.run_path(sys.argv[0], run_name='__main__')")


def one(f):
    t = time.time()
    try:
        extra = ["100"] if f == "fuzz39.py" and "--schnell" in args else []
        r = subprocess.run([sys.executable, "-c", START, str(ZEIT - 20), os.path.join(HERE, f)] + extra, capture_output=True, text=True, timeout=ZEIT)
        rc, last = r.returncode, (r.stdout.strip().splitlines() or [""])[-1][:90]
        if rc:                                             # (3.9.7) nicht nur „1 FEHLER“: welche Prüfung war es?
            z = [x for x in r.stdout.splitlines() if x.startswith(("FAIL", "FEHLER "))] or r.stdout.strip().splitlines()[-3:]
            last += "".join("\n        " + x[:300] for x in z[:8] + r.stderr.strip().splitlines()[-40 if "Timeout (" in r.stderr else -4:])
    except subprocess.TimeoutExpired as e:                 # hängt – meist wartet ein Fenster auf eine Antwort: bis wohin kam es?
        aus = e.stdout if isinstance(e.stdout, str) else (e.stdout or b"").decode("utf-8", "replace")
        rc, last = 1, f"Zeitlimit ({e.timeout:.0f} s) überschritten, zuletzt:" + "".join("\n        " + x[:300] for x in aus.strip().splitlines()[-3:])
    return f, rc, time.time() - t, last


bad, t0 = [], time.time()
order = sorted(files, key=lambda f: f not in LANG) if jobs > 1 else files      # parallel: die längsten zuerst
with cf.ThreadPoolExecutor(jobs) as ex:
    futs = [ex.submit(one, f) for f in order]
    for fu in (cf.as_completed(futs) if jobs > 1 else futs):
        f, rc, dt, last = fu.result()
        print(f"{'OK ' if rc == 0 else 'FEHLER'} {f:24s} {dt:6.1f} s  {last}", flush=True)
        if rc: bad.append(f)
print(f"\n{len(files) - len(bad)}/{len(files)} bestanden in {time.time() - t0:.0f} s" + (": " + ", ".join(sorted(bad)) if bad else ""))
sys.exit(1 if bad else 0)
