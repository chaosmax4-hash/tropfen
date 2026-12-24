"""Fenster „Dateien prüfen“ mit ECHTEM Tk (3.9.7): Befunde in Worten, Retten, und was früher schiefging – nach „Abbrechen“ blieben die
   Knöpfe gesperrt, und lief schon etwas anderes, stand sofort „0 von 0 Dateien in Ordnung“ da (Grok B-4).
   Braucht tkinter und einen Bildschirm (Linux: xvfb-run -a python tests/test_pruefdlg397.py)."""
import os, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.append(os.path.join(HERE, "stubs_full"))
D = tempfile.mkdtemp(prefix="pruefdlg_"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json")
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox
    tk.Tk().destroy()
except Exception as e:
    print(f"ÜBERSPRUNGEN: echtes Tk nicht nutzbar ({type(e).__name__}: {e})"); sys.exit(0)
from tropfen.data.config import save_config
save_config({"hinweis_gesehen": True, "updates": "aus"})
from tropfen import resources
from tropfen.core import filecheck, filecrypt
from tropfen.data import kontakte, tresor
from tropfen.gui import app as A
tresor.konto_dienst = lambda: None
fails, meldungen = 0, []
for n in ("showerror", "showinfo", "showwarning"): setattr(messagebox, n, lambda t, m, **k: meldungen.append(m))


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


P = lambda n: os.path.join(D, n)
app = A.App(); app.update()
def warten(bis, s=60):
    ende = time.time() + s
    while time.time() < ende and not bis(): app.update(); time.sleep(0.01)
    app.update(); return bool(bis())


kontakte.save("Anna", "Anna-1", "Anna-2", "Anna-3", "", folder=app._kontakt_dir()); app.kontakte_refresh()
daten = os.urandom(400_000); resources.FILE_CHUNK = 64 << 10
with open(P("brief.bin"), "wb") as f: f.write(daten)
filecrypt.encrypt_file(P("brief.bin"), P("a.trpf"), "Anna-1", "Anna-2", "Anna-3")
heil = open(P("a.trpf"), "rb").read(); k = bytearray(heil); k[len(k) // 2] ^= 1
for n, d in (("b.trpf", bytes(k)), ("c.trpf", heil[:len(heil) // 2]), ("d.trpf", b"nichts von Tropfen")):
    with open(P(n), "wb") as f: f.write(d)
w = app.pruefen_open(); app.update()
w.pruefen([D]); ok(all(str(b.cget("state")) == "disabled" for b in w.knoepfe), "während der Prüfung sind die Knöpfe gesperrt")
warten(lambda: not app._busy_flag)
zeilen = {w.tab.item(i, "values")[0]: w.tab.item(i, "values")[1:] for i in w.tab.get_children()}
ok([zeilen[n][0] for n in ("a.trpf", "b.trpf", "c.trpf", "d.trpf")] == ["in Ordnung", "beschädigt", "abgeschnitten", "keine Tropfen-Datei"], f"Befunde in Worten: {[z[0] for z in zeilen.values()]}")
ok(zeilen["a.trpf"][1] == "Anna" and zeilen["a.trpf"][2].startswith("brief.bin") and w.stand.get() == "1 von 4 Dateien in Ordnung.", f"Schlüsselbund, Name und Summe stimmen ({w.stand.get()})")
ok(all(str(b.cget("state")) == "normal" for b in w.knoepfe) and w._wahl()["pfad"] == P("b.trpf") and str(w.rett_btn.cget("state")) == "normal", "danach: Knöpfe frei, die erste auffällige Datei ist gewählt, „Retten“ ist drückbar")
os.makedirs(P("raus")); filedialog.askdirectory = lambda **k: P("raus")
w.retten(); warten(lambda: not app._busy_flag); g = [os.path.join(P("raus"), n) for n in os.listdir(P("raus"))]
ok(len(g) == 1 and os.path.getsize(g[0]) == len(daten) and "Es fehlen" in w.genau.get(), f"Retten: {os.path.basename(g[0]) if g else '-'} – sagt, wie viel fehlt")

# Abbrechen: vorher blieben die Knöpfe für immer gesperrt
halt, echt = threading.Event(), filecheck.pruefen
def langsam(p, bunde, melden=None):
    if p.endswith("b.trpf"):
        while not halt.wait(0.02): resources.checkpoint()
    return echt(p, bunde, melden)
filecheck.pruefen = langsam
w.pruefen([D]); warten(lambda: len(w.befunde) == 1, 20); app.cancel_job(); warten(lambda: not app._busy_flag); warten(lambda: w._fertig, 5)
ok(all(str(b.cget("state")) == "normal" for b in w.knoepfe) and w.stand.get() == "Abgebrochen nach 1 von 4 Dateien.", f"abgebrochen: Knöpfe wieder frei ({w.stand.get()})")
# Es läuft schon etwas anderes: nichts beginnen, nichts Falsches behaupten
los = threading.Event(); app._run_bg("Etwas anderes …", lambda: los.wait(20), lambda r, e: None)
w.pruefen([D]); app.update()
ok("arbeitet noch an etwas anderem" in w.stand.get() and "0 von 0" not in w.stand.get() and all(str(b.cget("state")) == "normal" for b in w.knoepfe), f"läuft schon etwas: {w.stand.get()}")
los.set(); warten(lambda: not app._busy_flag); filecheck.pruefen = echt
w.pruefen([P("a.trpf")]); warten(lambda: not app._busy_flag)
ok(w.stand.get() == "1 von 1 Dateien in Ordnung." and str(w.auf_btn.cget("state")) == "normal" and not meldungen, "danach geht es ganz normal weiter")
app.destroy(); import shutil; shutil.rmtree(D, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
