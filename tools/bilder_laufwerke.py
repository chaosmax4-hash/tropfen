"""Bildschirmfotos der Laufwerke für GitHub: das Fenster „Laufwerke“ und die Auswahl, welches Laufwerk verschlüsselt wird. Die Oberfläche ist
die echte, der PC darunter ist ausgedacht (vier Laufwerke) – verschlüsselt wird hier nichts.
   xvfb-run -a -s "-screen 0 2600x2000x24" python3 tools/bilder_laufwerke.py <Zielordner>      (alles zusammen: python3 tools/bilder.py)"""
import os, sys, tempfile, threading, time, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
sprache = os.environ.get("BILD_SPRACHE")
if not sprache:                                                   # je Sprache ein eigener Prozess
    import subprocess
    for s in ("de", "en"): subprocess.run([sys.executable, __file__, OUT], env={**os.environ, "BILD_SPRACHE": s}, check=True)
    sys.exit(0)
T = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=T, HOME=T, TROPFEN_SKALIERUNG="2")
import tkinter as tk
from PIL import ImageGrab
from tropfen.data import config, kontakte, update
update.check = lambda *a, **k: None
c = config.load_config(); c.update(sprache=sprache, ui_modus="hell", hinweis_gesehen=True, updates="aus", schutz_gefragt=True); config.save_config(c)
kontakte.save("Anna", "kH7mQ-x2PzR-9tWvB-3nYcD-qL5sF-8gJeA", "Rv4tN-mK8pX-2wZqH-7cBdL-5sGfJ-9yTeU", "Wb3nE-hQ7rT-4mZpK-8xVcL-2dFgS-6jYuA-9tRwN-5kPqH-3bMvC", "Zt8qW-3mHpL-7xNcV-4bKfR")
from tropfen.gui import app as A, laufwerke as L, theme
from tropfen.laufwerk import gesundheit as H, windows as W
A.setup_language(); root = tk.Tk(); theme.start(root, "hell"); root.report_callback_exception = lambda *a: (sys.excepthook(*a), os._exit(1))
GB = 1 << 30; D = sprache == "de"


def teil(nr, lw, name, fs, gr, frei, **kw):
    return {"Disk": 0, "Nr": nr, "Offset": nr << 40, "Size": gr, "Letter": lw, "Gpt": "", "Mbr": 0, "Typ": "Basic", "FS": fs, "Label": name, "Frei": frei, "VolPfad": lw, "BitLocker": None, "System": False, "Tropfen": False, **kw}


def platte(n, name, bus, gr, *teile, **kw):
    return {"Number": n, "Name": name, "Serial": f"S{n}K7QF42", "Uid": f"U{n}", "Bus": bus, "Stil": "GPT", "Size": gr, "LBS": 512, "IsBoot": False, "IsSystem": False, "Teile": list(teile), **kw}


INV = {"disks": [platte(0, "SSD 1 TB", "NVMe", 954 * GB, teil(3, "C", "Windows", "NTFS", 953 * GB, 512 * GB, System=True), IsBoot=True, IsSystem=True),
                 platte(1, "HDD 4 TB", "SATA", 3726 * GB, teil(2, "D", "Fotos" if D else "Photos", "NTFS", 3726 * GB, 2610 * GB)),
                 platte(2, "HDD 8 TB", "SATA", 7452 * GB, teil(2, "E", "Sicherung" if D else "Backup", "NTFS", 7452 * GB, 6980 * GB)),
                 platte(3, "USB-Stick" if D else "USB stick", "USB", 119 * GB, teil(1, "F", "STICK", "exFAT", 119 * GB, 87 * GB))], "bitlocker": False, "iscsi": "Running", "sys": "C"}
W.inventar = lambda *a, **k: dict(INV); W.aufraeumen = lambda **k: "alte Tropfen-Sitzungen: 0, abgemeldet: 0"; W.autostart_an = lambda: True; W.eigene_laufwerke = lambda: {"C"}
L.WIN = True; L.Fenster._admin = staticmethod(lambda: True)


class Nachbau(types.SimpleNamespace): __hash__ = object.__hash__          # wie dienst.Eintrag: Schlüssel in Tabellen


def eintrag(nr, name, buchstabe, gr, anteil=None):
    lw = types.SimpleNamespace(offen=True, nur_lesen=False, fach=False, schutz=None, schutz_an=False, wandelt=anteil is not None, anteil=anteil or 0, grenze=5, erster_schritt=0, format=3, fortschritt=lambda: anteil or 0,
                               kopf={"zustand": "fertig" if anteil is None else "verschluesseln", "chiffre": L.CIPHER3, "slots": [{"id": "1", "art": "bund", "name": "Anna", "erstellt": "2026-12-27"}, {"id": "2", "art": "wh2", "name": "", "erstellt": "2026-12-27"}]})
    return Nachbau(fach=False, aussen=None, nr=nr, name=name, pfad="", quelle="partition", lw=lw, eingebunden=True, buchstabe=buchstabe, groesse=gr, fehler="", fehler_art="", ordner="", disk=4 + nr, part=2, vordner="", platte=types.SimpleNamespace(pfad=""),
                                 info={"zustand": lw.kopf["zustand"], "groesse": gr}, meldung="", warnung="", pause=threading.Event(), tempo=210e6 if anteil else 0, rest=1500, vdisk=None, t=None, uuid=name * 4)


EIGENE = [eintrag(1, "Dokumente" if D else "Documents", "G", 930 * GB), eintrag(2, "Spiele" if D else "Games", "H", 1862 * GB, 0.62)]
L.Verwaltung.suchen = lambda self, inv=None: setattr(self, "eintraege", EIGENE)
H.lesen = lambda nr: H.urteil({"urteil": "Healthy", "stunden": 8760})
L.Verwaltung.dauer_schaetzen = lambda self, d, p, neu=False, zusatz=False: {"belegt": 1116 * GB, "groesse": 3726 * GB, "schnell": 1.6 * 3600, "gruendlich": 5.4 * 3600}


def ruhe(s=0.6):
    e = time.time() + s
    while time.time() < e: root.update(); time.sleep(0.01)


def foto(name, f):
    f.lift(); ruhe(0.8); x, y, b, h = f.winfo_rootx(), f.winfo_rooty(), f.winfo_width(), f.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + b, y + h), xdisplay=os.environ["DISPLAY"]).save(os.path.join(OUT, f"app_{name}_{sprache}.png"), compress_level=1); print(name, sprache, b, h, flush=True)


from tropfen.gui import lwschutz
lwschutz.Schutz._platz = lambda self, offen: setattr(self, "belegt", {EIGENE[0]: (402 * GB, 930 * GB), EIGENE[1]: (1204 * GB, 1862 * GB)})      # sonst fragt es echte Laufwerke
lwschutz.Schutz.erinnern = lambda self, nur=None: None
w = L.Fenster(root); root.geometry("2300x1320+0+0"); ruhe(2); foto("laufwerke", root)


def auswahl():
    try:
        t = [x for x in root.winfo_children() if isinstance(x, tk.Toplevel) and x.winfo_viewable()][-1]
        t.liste.selection_set(next(i for i, z in t.zeilen.items() if z["lw"] == "D:")); ruhe(0.8); foto("laufwerk_waehlen", t); t.destroy(); fertig.append(1)
    except Exception: sys.excepthook(*sys.exc_info()); os._exit(1)


fertig = []; root.after(1500, auswahl); L.NeuDialog(w)
while not fertig: ruhe(0.2)
os._exit(0)                                                        # das Fenster „Laufwerke“ fragt beim Schließen nach laufender Arbeit
