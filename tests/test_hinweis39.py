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
from tropfen.gui import bausteine as B                        # (3.9.7) ein eigenes Fenster statt einer Meldung: Texte und Knöpfe mitschreiben
from tkinter import ttk
TEXTE, KNOEPFE = [], {}
_text, _knopf = B.text, ttk.Button.__init__
def text(eltern, t="", *a, **k): TEXTE.append(t); return _text(eltern, t, *a, **k)
def knopf(self, *a, **k): _knopf(self, *a, **k); KNOEPFE[k.get("text")] = self
B.text = text
ttk.Button.__init__ = knopf; a = mk(); alles = "\n".join(TEXTE)       # (im nachgebauten Tk läuft after() sofort – das Willkommen ist schon gebaut)
ok1 = all(x in alles for x in ("öffentlich", "Lege einen eigenen Schlüsselbund an", "nicht von unabhängigen Fachleuten", "Amateurfunk", "Discord")) and {"Später", "Eigenen Schlüsselbund anlegen…"} <= set(KNOEPFE)
print(("PASS" if ok1 else "FAIL"), "erster Start: Willkommen mit den drei Schritten, den Hinweisen und dem Knopf für den eigenen Schlüsselbund")
TEXTE.clear(); b = mk()
ok2 = bool(TEXTE) and "Lege einen eigenen Schlüsselbund an" not in "\n".join(TEXTE)
print(("PASS" if ok2 else "FAIL"), "zweiter Start: kein Hinweis mehr (gemerkt)")
sys.exit(0 if ok1 and ok2 else 1)
