#!/usr/bin/env python3
"""Alle Python-Prüfungen nacheinander (Punkt 86: Tests gebündelt).  python tests/run_all.py [--schnell]
   Oberflächen-Tests brauchen tkinter (unter Linux ohne Bildschirm: xvfb-run python tests/run_all.py)."""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
SLOW = {"test_core31.py", "test_gui31.py", "test_gui33.py", "test_gui34.py", "test_gui36.py", "test_gross36.py", "test_live34.py", "test_link36.py", "test_link38.py"}
files = sorted(f for f in os.listdir(HERE) if f.startswith("test_") and f.endswith(".py")) + ["fuzz39.py"]
if "--schnell" in sys.argv: files = [f for f in files if f not in SLOW]
bad = []
for f in files:
    t = time.time()
    r = subprocess.run([sys.executable, os.path.join(HERE, f)], capture_output=True, text=True, timeout=1800)
    last = (r.stdout.strip().splitlines() or [""])[-1][:90]
    print(f"{'OK ' if r.returncode == 0 else 'FEHLER'} {f:24s} {time.time() - t:6.1f} s  {last}", flush=True)
    if r.returncode: bad.append(f)
print(f"\n{len(files) - len(bad)}/{len(files)} bestanden" + (": " + ", ".join(bad) if bad else ""))
sys.exit(1 if bad else 0)
