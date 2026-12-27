"""Punkt 32: Datei im Bild verstecken (Steganografie) und Bild-Vorschau – App mit echtem Tk."""
import os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try: import nacl.bindings  # noqa: F401
except ImportError: sys.path.insert(1, os.path.join(ROOT, "tests", "stubs_nacl"))
home = tempfile.mkdtemp(); os.environ.update(HOME=home, APPDATA=home, TROPFEN_CONFIG=os.path.join(home, "e.json"))
from tropfen.core import stego
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails += 1
data = os.urandom(20000)
png = stego.embed(None, data)
ok(stego.extract(png) == data and stego.extract(stego.png_write(10, 10, bytearray(400))) is None, "verstecken/auslesen; leeres Bild: nichts")
try:
    import tkinter as tk; tk.Tk().destroy()
except Exception as e:
    print("SKIP Tk:", e); sys.exit(1 if fails else 0)
from tropfen.data.config import save_config
save_config({"hinweis_gesehen": True, "updates": "aus"})
from tropfen.gui import app as A
from tkinter import filedialog
app = A.App(); app.update()
app.master2.set("Bild-S2"); app.master3.set("Bild-S3"); app.extra3.set("")
src = os.path.join(home, "geheim.png")
with open(src, "wb") as f: f.write(stego.png_write(64, 48, bytearray([200, 30, 30, 255] * 64 * 48)))   # rotes Bild als Inhalt
out = os.path.join(home, "urlaub.png")
answers = iter([src, "", out])
filedialog.askopenfilename = lambda **k: next(answers); filedialog.asksaveasfilename = lambda **k: next(answers)
def wait(cond, s=60):
    t = time.time()
    while time.time() - t < s and not cond(): app.update(); time.sleep(0.05)
app.file_stego(); wait(lambda: os.path.exists(out) and "versteckt" in app.status.get())
ok(os.path.exists(out) and stego.extract(open(out, "rb").read()) is not None, "Datei im Bild versteckt: " + app.status.get()[:90])
outdir = os.path.join(home, "ziel"); os.makedirs(outdir)
import tempfile as _tf
vorher = {x for x in os.listdir(_tf.gettempdir()) if x.startswith("tropfen_bild_")}
vorschlag = []
filedialog.askopenfilenames = lambda **k: (out,)
filedialog.askdirectory = lambda **k: (vorschlag.append(k.get("initialdir")), outdir)[1]
app.file_decrypt(); wait(lambda: os.path.exists(os.path.join(outdir, "geheim.png")))
ok(open(os.path.join(outdir, "geheim.png"), "rb").read() == open(src, "rb").read(), "Bild gewählt -> versteckte Datei entschlüsselt, Original exakt")
wait(lambda: not ({x for x in os.listdir(_tf.gettempdir()) if x.startswith("tropfen_bild_")} - vorher), 5)
ok(not ({x for x in os.listdir(_tf.gettempdir()) if x.startswith("tropfen_bild_")} - vorher) and vorschlag == [os.path.dirname(out)],
   "Temp-Ordner fürs Bild wieder entfernt; Zielordner-Vorschlag = Ordner des Bildes (Grok C-14)")
filedialog.askdirectory = lambda **k: ""                       # Abbrechen beim Zielordner: auch dann kein Rest
app.file_decrypt(); app.update()
ok(not ({x for x in os.listdir(_tf.gettempdir()) if x.startswith("tropfen_bild_")} - vorher), "Abbrechen: Temp-Ordner fürs Bild ebenfalls entfernt")
wait(lambda: any(isinstance(w, tk.Toplevel) for w in app.winfo_children()), 5)
ok(any(isinstance(w, tk.Toplevel) and w.title() == "geheim.png" for w in app.winfo_children()), "Vorschau-Fenster für entschlüsseltes Bild")
app.destroy()
print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
