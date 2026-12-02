"""3.9: Hinweise beim ersten Start – einmal anzeigen, danach gemerkt. Aufruf: python3 test_hinweis39.py .."""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_tk")); sys.path.insert(0, HERE); sys.path.append(os.path.join(HERE, "stubs_full"))
D = tempfile.mkdtemp(); os.environ["HOME"] = D; os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json")
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
from tkinter import messagebox
Q = []
def mk():
    a = N.App(); a.after = lambda ms, fn: Q.append(fn); return a
a = mk(); [f() for f in Q if getattr(f, "__name__", "") == "_first_notice"]; Q.clear()
a._first_notice() if not any(m[1].startswith("Tropfen – bitte") for m in messagebox.LOG) else None
info = [m for m in messagebox.LOG if m[1].startswith("Tropfen – bitte")]
ok1 = len(info) == 1 and "öffentlich" in info[0][2] and "auditiert" in info[0][2] and "Amateurfunk" in info[0][2]
print(("PASS" if ok1 else "FAIL"), "erster Start: Hinweis angezeigt")
messagebox.LOG.clear(); b = mk()
ok2 = not any(getattr(f, "__self__", None) is b and f.__name__ == "_first_notice" for f in Q)
print(("PASS" if ok2 else "FAIL"), "zweiter Start: kein Hinweis mehr (gemerkt)")
sys.exit(0 if ok1 and ok2 else 1)
