"""3.9.7: Was gehört zu diesem Schlüsselbund? (app/zuordnen.py, gui/pruefdlg.py SuchDialog). Braucht einen Bildschirm (xvfb-run)."""
import os, shutil, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="zuordnen397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
from tropfen import resources
from tropfen.app import stapel, zuordnen
from tropfen.core import filecrypt as F, kdf, s3 as S3
from tropfen.data import kontakte, lwbunde
from tropfen.data.config import save_config
from tropfen.errors import Cancelled
from tropfen.laufwerk import datei
kdf.KDF_ROOT_A2, kdf.KDF_ROOT_SCRYPT, S3.KDF_S3_A2, S3.KDF_S3_SCRYPT = ((1, 8192, 1), (1 << 10, 8, 1)) * 2      # die langsame Ableitung prüfen andere Tests
fails = 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
from tropfen.core.keys import parse_extra
A, B = ("Anna", "Anna-S1 mit Wolke 7", "Kätzchen und Treppe 2", "drei mal Drei mit Geige", parse_extra("wolke")), ("Bert", "B1x lang genug", "B2x lang genug", "B3x lang genug", None)
O = os.path.join(D, "akten"); os.makedirs(os.path.join(O, "2025", "alt")); q = os.path.join(D, "q"); os.makedirs(q); namen = []
for i in range(6):
    p = os.path.join(q, f"{i}.txt"); namen.append(p)
    with open(p, "wb") as f: f.write(b"Inhalt %d " % i * 2000)
stapel.verschluesseln(namen[:3], O, *A[1:]); F.encrypt_file(namen[3], os.path.join(O, "2025", "drei.trpf"), *B[1:]); F.encrypt_file(namen[4], os.path.join(O, "2025", "alt", "beide.trpf"), *B[1:], mehr=[A[1:]], schutz=1)
F.encrypt_file(None, os.path.join(O, "gross.trpf"), *A[1:], source=type("Q", (), dict(name="g.bin", size=3 << 20, mtime=0, _n=3 << 20, read=lambda s, n: (lambda k: (setattr(s, "_n", s._n - k), os.urandom(k))[1])(min(n, s._n))))(), teile=1 << 20)
with open(os.path.join(O, "kaputt.trpf"), "wb") as f: f.write(b"TRPF" + os.urandom(5000))
with open(os.path.join(O, "brief.txt"), "wb") as f: f.write(b"nicht verschluesselt")
bund = lambda x: {"name": x[0], "s1_master": x[1], "s2_master": x[2], "s3_master": x[3], "extra": x[4]}
for n, x in (("a.tlw", A), ("b.tlw", B)): datei.neu(os.path.join(O, "2025", n), 70 << 20, n, bund(x), mit_wh=False).schliessen()
l = zuordnen.dateien([O]); ok(len(l) == 9, f"gefunden: alle Tropfen-Dateien mit Unterordnern, eine aufgeteilte zählt einmal ({len(l)})")
gemeldet = []; r = zuordnen.zugehoerig(l, A, gemeldet.append); soll = {"0.txt.trpf", "1.txt.trpf", "2.txt.trpf", "beide.trpf", "a.tlw"}; ist = {os.path.basename(p) for p in r["ja"]}
ok(soll <= ist and len(ist) == 6 and any("gross" in n for n in ist) and r["nein"] == 2 and [os.path.basename(p) for p in r["unlesbar"]] == ["kaputt.trpf"] and gemeldet == r["ja"], "Dateien, eine für mehrere, eine aufgeteilte und eine Laufwerk-Datei: Alles, was dazugehört, und nichts sonst")
ok({os.path.basename(p) for p in zuordnen.zugehoerig(l, B)["ja"]} == {"drei.trpf", "beide.trpf", "b.tlw"} and not zuordnen.zugehoerig(l, ("x", "x", "y", "z", None))["ja"], "ein anderer Schlüsselbund: seine Dateien; ein fremder: keine")
d = datei.LaufwerkDatei(os.path.join(O, "2025", "a.tlw")); ok(zuordnen.zugehoerig([os.path.join(O, "2025", "a.tlw")], A)["ja"] != [], "auch wenn die Laufwerk-Datei gerade offen ist"); d.schliessen()
job, n = resources.Job(), []
def nach_zwei(p): n.append(p); len(n) == 2 and job.cancel()
try:
    with resources.running(job): zuordnen.zugehoerig(l, A, nach_zwei)
    ok(False, "Abbruch")
except Cancelled: ok(len(n) == 2, "abbrechen geht zwischen zwei Dateien")

# ---------------------------------------------------------------- Oberfläche
save_config({"schutz_gefragt": 9, "onboarding": True}); from tkinter import filedialog
from tropfen.gui import app as M; a = M.App(); folder = a._kontakt_dir(); kontakte.save("Anna", *A[1:4], "wolke", folder=folder); a.kontakte_refresh(select="Anna"); a.kontakt_use(); a.update(); lwbunde.merken("u1", "Backup-Platte", bund(A))
w = a.zugehoerig_open(); a.update(); filedialog.askdirectory = lambda **k: O; w.knopf.invoke(); t = time.time() + 90
while time.time() < t and w.laeuft: a.update(); time.sleep(0.02)
a.update(); texte = " ".join(str(x.cget("text")) for x in w.innen.winfo_children() if "text" in x.keys())
ok("6 von 9 Dateien gehören dazu." in w.stand.get() and "1 ließen" in w.stand.get() and len(w.tab.get_children()) == 6 and "Backup-Platte" in texte, "Fenster: Trefferliste, Zahl und bekannte Laufwerke – " + w.stand.get())
w.kopieren(); ok("beide.trpf" in a.clipboard_get(), "Liste kopieren"); fragen = []; M.messagebox.askyesno = lambda *t, **k: fragen.append(t[1]) or False; a.kontakt_delete("Anna"); ok("Backup-Platte" in fragen[0] and "Dateien dazu suchen…" in fragen[0] and kontakte.exists("Anna", folder), "vor dem Löschen: warnt vor Laufwerken und sagt, wie man nach Dateien sucht")
a.destroy(); shutil.rmtree(D, ignore_errors=True)
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
