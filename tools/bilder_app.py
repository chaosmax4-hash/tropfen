"""Bildschirmfotos der PC-App für GitHub (echtes Tk unter Linux, unsichtbarer Bildschirm):
   xvfb-run -a -s "-screen 0 2600x2000x24" python3 tools/bilder_app.py <Zielordner>      (alles zusammen: python3 tools/bilder.py)"""
import os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
T = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=T, HOME=T, TROPFEN_SKALIERUNG="2")
from PIL import ImageGrab
from tropfen.data import config, kontakte, update
update.check = lambda *a, **k: None
BUNDE = {"Anna": ("kH7mQ-x2PzR-9tWvB-3nYcD-qL5sF-8gJeA", "Rv4tN-mK8pX-2wZqH-7cBdL-5sGfJ-9yTeU", "Wb3nE-hQ7rT-4mZpK-8xVcL-2dFgS-6jYuA-9tRwN-5kPqH-3bMvC", "Zt8qW-3mHpL-7xNcV-4bKfR"),
         "Bert": ("pQ2wE-8rTzU-4iOpA-7sDfG-3hJkL-9yXcV", "mN6bV-2cXzA-8sDfG-5hJkL-3qWeR-7tZuI", "aS4dF-9gHjK-2lQwE-6rTzU-8iOpY-3xCvB-7nMqW-5eRtZ", "cV7bN-4mQwE-8rTzU-2iOpA")}
TEXT = {"de": "Treffen morgen um 8 Uhr am alten Bahnhof. Bring die Karte mit!", "en": "Let’s meet at the old station tomorrow at 8. Bring the map!"}
SEITEN = {"text": ("nachricht", 1560), "datei": ("dateien", 1180), "schluessel": ("schluessel", 1500), "einstellungen": ("einstellungen", 1320)}
sprache = os.environ.get("BILD_SPRACHE")
if not sprache:                                                   # je Sprache ein eigener Prozess
    import subprocess
    for s in ("de", "en"): subprocess.run([sys.executable, __file__, OUT], env={**os.environ, "BILD_SPRACHE": s}, check=True)
    sys.exit(0)
c = config.load_config(); c.update(sprache=sprache, ui_modus="hell", hinweis_gesehen=True, updates="auto", update_geprueft=time.time(), schutz_gefragt=True, bund_name="Anna"); config.save_config(c)
class Ton:                                                          # Attrappe: der Rechner, der die Bilder macht, hat keine Soundkarte
    @staticmethod
    def query_devices(*_a): return [{"name": n, "max_input_channels": e, "max_output_channels": 2 - e, "default_samplerate": 48000.0, "hostapi": 0} for n, e in (("Mikrofon", 2), ("Lautsprecher", 0))]
    @staticmethod
    def query_hostapis(*_a): return {"name": "ALSA"} if _a else [{"name": "ALSA"}]
sys.modules["sounddevice"] = Ton
from tropfen.gui import app as A
A.setup_language(); w = A.App(); w.update_check = lambda *a, **k: None
for n, (a, b, d, e) in BUNDE.items(): kontakte.save(n, a, b, d, e, "Beispiel", folder=w._kontakt_dir())
w.kontakte_refresh(); w.geometry("2300x1500+0+0")


def ruhe(s=0.6):
    e = time.time() + s
    while time.time() < e: w.update(); time.sleep(0.01)


def foto(name, fenster=None, hoehe=None):
    f = fenster or w; f.lift(); ruhe(0.5); x, y, b, h = f.winfo_rootx(), f.winfo_rooty(), f.winfo_width(), f.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + b, y + min(h, hoehe or h)), xdisplay=os.environ["DISPLAY"]).save(os.path.join(OUT, f"app_{name}_{sprache}.png"), compress_level=1); print(name, sprache, b, h, flush=True)


ruhe(2); w.kontakte_refresh("Anna"); w.kontakt_use(); ruhe(6)               # Fingerabdruck rechnen lassen
w._set_text(w.input, TEXT[sprache]); w.on_encode()
ende = time.time() + 90
while time.time() < ende and not w.output.get("1.0", "end").strip(): ruhe(0.2)
ruhe(1.5)
for seite, (name, hoch) in SEITEN.items():
    w.geometry(f"2300x{hoch}+0+0"); w.reiter.zeige(seite); foto(name)
w.show_help(); ruhe(0.8)
from tropfen.gui.hilfefenster import HilfeFenster
h = next(x for x in w.winfo_children() if isinstance(x, HilfeFenster)); h.geometry("2300x1500+0+0"); ruhe(0.6); h.springen("2"); foto("hilfe", h)
w.destroy()
