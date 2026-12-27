"""3.9.7: Seiten und Fenster erscheinen fertig – nichts baut sich vor den Augen auf, nichts springt.

Auf Windows dauerte ein Seitenwechsel über eine Sekunde: Man sah leere Karten, dann Knöpfe, dann sprangen die Texte. Jetzt liegt die neue Seite schon
fertig angeordnet unter der alten. Geprüft: Nach dem Wechsel bewegt sich nichts mehr, immer nur eine Seite ist da, jede rollt für sich, Klicks während
des Wechsels gehen nicht verloren, die übrigen Seiten werden im Hintergrund vorbereitet (auch nach einer neuen Fenstergröße).
Auf Windows dazu: Fenster mit Schlüsseln und QR-Codes fehlen wirklich auf Bildschirmfotos, und die Titelleiste passt zum dunklen Modus."""
import os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="seiten397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json")
WIN = sys.platform.startswith("win"); fails = 0
if WIN: import ctypes
WINE = WIN and hasattr(ctypes.windll.ntdll, "wine_get_version")   # Wine kennt den Foto-Schutz und die Farbe der Titelleiste nicht
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
from tropfen.data.config import save_config
save_config({"hinweis_gesehen": True, "updates": "aus", "sprache": "de", "schutz_gefragt": True, "ui_modus": "dunkel"})
from tropfen.gui import app as A, bausteine as B, wache
A.setup_language(); app = A.App()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.update(); time.sleep(0.01)
def orte(w):
    """{Baustein: (x, y, Breite, Höhe)} – alles, was unter w zu sehen ist."""
    aus = {}
    def geh(x):
        for y in x.winfo_children():
            if y.winfo_toplevel() is not w.winfo_toplevel() or not y.winfo_ismapped(): continue
            aus[str(y)] = (y.winfo_rootx(), y.winfo_rooty(), y.winfo_width(), y.winfo_height()); geh(y)
    geh(w); return aus
app.update(); vor = orte(app); pump(0.3)
ok(vor and orte(app) == vor and float(app.attributes("-alpha")) == 1.0, "Start: das Fenster ist erst zu sehen, wenn alles seinen Platz hat")
R = app.reiter; SEITEN = list(R.seiten)
ende = time.time() + 20                                           # der Fingerabdruck wird im Hintergrund gerechnet und ändert danach seine Breite
while time.time() < ende and app.fingerprint.get().count("-") < 3: pump(0.1)
# ---------------------------------------------------------------- erster Wechsel ohne Vorbereitung, zweiter Wechsel
schlecht, dauer = [], []
for runde in (1, 2):
    for n in SEITEN[1:] + SEITEN[:1]:
        t0 = time.perf_counter(); R.zeige(n); dauer.append(time.perf_counter() - t0); sofort = orte(app); pump(0.25); spaeter = orte(app)
        if sofort != spaeter: schlecht.append((runde, n, [(k, sofort.get(k), spaeter.get(k)) for k in sorted(set(sofort) | set(spaeter)) if sofort.get(k) != spaeter.get(k)][:3]))
ok(not schlecht, f"nach dem Wechsel bewegt sich auf keiner Seite noch etwas {schlecht[:3] or ''}")
print(f"     (Wechsel: im Mittel {sum(dauer) / len(dauer) * 1000:.0f} ms, längster {max(dauer) * 1000:.0f} ms)")
ok([n for n in SEITEN if R.seiten[n].winfo_ismapped()] == [SEITEN[0]] == [R.offen], "immer nur eine Seite ist da")
# ---------------------------------------------------------------- jede Seite rollt für sich und beginnt oben
app.geometry("900x500"); pump(0.5); R.zeige("schluessel"); c1 = app._canvas; pump(0.1); c1.yview_moveto(1.0); pump(0.1); unten = c1.yview()
R.zeige("datei"); c2 = app._canvas; oben = c2.yview(); R.zeige("schluessel")
ok(c1 is not c2 and c1 is app._canvas and unten[0] > 0.1 and oben[0] == 0.0 == c1.yview()[0], "jede Seite rollt für sich; wer sie öffnet, sieht den Anfang")
class Rad: num, delta, x_root, y_root = 5, -120, app.winfo_rootx() + 300, app.winfo_rooty() + 200
app._on_wheel(Rad); pump(0.05); ok(c1.yview()[0] > 0.0 == c2.yview()[0], "das Mausrad rollt die Seite, die gerade offen ist")
# ---------------------------------------------------------------- Klicks während des Wechsels
echt, waehrend = B.ruhig, []
def ruhig(w, hoechstens=0.6):
    if not waehrend: waehrend.append(1); R.zeige("ton"); R.zeige("einstellungen")
    return echt(w, hoechstens)
B.ruhig = ruhig; R.zeige("datei"); B.ruhig = echt
ok(R.offen == "einstellungen" and R.seiten["einstellungen"].winfo_ismapped() and not R._laeuft, "zweimal schnell geklickt: es gilt der letzte Klick")
# ---------------------------------------------------------------- Vorbereitung im Hintergrund
app.geometry("1000x700"); pump(0.3); m = R.seiten["text"].master; ende = time.time() + 60
while time.time() < ende and any(R._masse.get(n) != (m.winfo_width(), m.winfo_height()) for n in SEITEN if n != R.offen): pump(0.1)
ok(all(R._masse.get(n) == (m.winfo_width(), m.winfo_height()) for n in SEITEN if n != R.offen), "neue Fenstergröße: die anderen Seiten werden im Hintergrund angeordnet")
ok([n for n in SEITEN if R.seiten[n].winfo_ismapped()] == ["einstellungen"], "… und bleiben dabei unsichtbar")
gezaehlt, ordnen = [], B.Fluss._ordnen
def zaehlen(self): gezaehlt.append(str(self)); return ordnen(self)
B.Fluss._ordnen = zaehlen
for n in ("datei", "laufwerke", "schluessel", "ton", "text"): R.zeige(n)
B.Fluss._ordnen = ordnen; ok(not [x for x in gezaehlt if not x.startswith(str(R))], f"vorbereitete Seiten müssen beim Wechsel nichts mehr ordnen {gezaehlt[:3] or ''}")
# ---------------------------------------------------------------- Bildschirmfotos und Titelleiste (nur Windows)
from tropfen.gui import qrdlg
R.zeige("schluessel"); pump(0.2); q = qrdlg.open_dialog(app); pump(0.8)
ok(float(q.attributes("-alpha")) == 1.0 and q.geheim, "Fenster mit QR-Code: sichtbar und als geheim gemerkt")
if WIN and not WINE:
    ok(wache.foto_stand(app) in (1, 0x11), "Seite „Schlüssel“ fehlt auf Bildschirmfotos"); ok(wache.foto_stand(q) in (1, 0x11), "Fenster mit QR-Code fehlt auf Bildschirmfotos")
    q.resizable(False, False); q.attributes("-topmost", True); pump(1.5); ok(wache.foto_stand(q) in (1, 0x11), "… auch wenn Tk den Rahmen neu anlegt")
    R.zeige("text"); pump(0.1); ok(wache.foto_stand(app) == 0 and wache.foto_stand(q) in (1, 0x11), "andere Seiten sind auf Bildschirmfotos wieder zu sehen")
    def dunkel(w):
        n = ctypes.c_int(-1); r = ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(int(w.wm_frame(), 16)), 20, ctypes.byref(n), 4); return None if r else n.value
    ok(dunkel(app) in (1, None) and dunkel(q) in (1, None), f"dunkler Modus: dunkle Titelleiste am Hauptfenster und an anderen Fenstern ({dunkel(app)}, {dunkel(q)})")
q.destroy(); pump(0.2); app.destroy()
print("\n" + (f"{fails} FEHLER" if fails else "ALLE OK")); sys.exit(1 if fails else 0)
