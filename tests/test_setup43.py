"""Punkt 43: Einrichtungshilfe – Schleifentest (Auswertung) und Fenster (echtes Tk, Geräte simuliert)."""
import os, random, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try: import nacl.bindings  # noqa: F401
except ImportError: sys.path.insert(1, os.path.join(ROOT, "tests", "stubs_nacl"))
home = tempfile.mkdtemp(); os.environ.update(HOME=home, APPDATA=home, TROPFEN_CONFIG=os.path.join(home, "e.json"))
from tropfen.audio import looptest as L
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails += 1
fs = 48000; sig = L.signal(fs); random.seed(2)
def chan(g, d, nz):
    out = [0.0] * int(d * fs / 1000) + [v * 10 ** (g / 20) for v in sig] + [0.0] * int(0.8 * fs)
    return [v + random.gauss(0, 10 ** (nz / 20)) for v in out]
r = L.analyze(chan(-3, 60, -75), fs); ok(r["stufe"] == "gut" and 50 <= r["verzoegerung_ms"] <= 70, "gutes Kabel: " + L.summary(r))
r = L.analyze(chan(-90, 0, -95), fs); ok(r["stufe"] == "nichts" and "CABLE Output" in r["tipps"][0], "falscher Eingang: Tipp zum Gegenstück")
r = L.analyze(chan(-50, 0, -80), fs); ok(any("leise" in t for t in r["tipps"]), "sehr leise: Tipp Lautstärke")
try:
    import tkinter as tk; tk.Tk().destroy()
except Exception as e:
    print("SKIP Tk:", e); print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
from tropfen.data.config import save_config
save_config({"hinweis_gesehen": True, "updates": "aus"})
from tropfen.gui import app as A, setupwiz
app = A.App(); app.update()
bar = app.quick if hasattr(app, "quick") else next(v for v in vars(app).values() if v.__class__.__name__ == "QuickLive")
bar.devices = [(0, "Mikrofon (Realtek)", 2, 0, 48000), (1, "CABLE Output (VB-Audio Virtual Cable)", 2, 0, 48000),
               (2, "Lautsprecher (Realtek)", 0, 2, 48000), (3, "CABLE Input (VB-Audio Virtual Cable)", 0, 2, 48000)]
w = setupwiz.open_wizard(app, bar); app.update()
ok(w.out.get().startswith("CABLE Input") and w.inp.get().startswith("CABLE Output"), "Kabel automatisch erkannt (Senden an CABLE Input, Prüfen über CABLE Output)")
seen = []
L.run_sounddevice = lambda o, i, fs=48000: (seen.append((o, i)), L.analyze(chan(-3, 40, -80), fs))[1]
w.run()
for _ in range(100):
    app.update(); time.sleep(0.02)
    if "Schleifentest" in w.res.get(): break
ok(seen == [(3, 1)] and "✓" in w.res.get(), "Schleifentest mit den richtigen Geräten: " + w.res.get().split("\n")[0])
w.take(); app.update()
ok(bar.out_name.get().startswith("CABLE Input"), "„Übernehmen“ setzt „Senden an“ in der Live-Leiste")
app.destroy()
print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
