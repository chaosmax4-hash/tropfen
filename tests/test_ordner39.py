"""3.9 Ordner verschlüsseln (Punkt 64): Datenstrom (tar → .trpf → direkt entpackt), einzeln, Unicode/lange Namen,
   leere Ordner/Dateien, falscher Schlüssel/abgeschnitten = nichts bleibt liegen, Speicher bleibt klein bei großen Daten.
   Aufruf: python3 test_ordner39.py .. [gross]"""
import os, sys, tempfile, hashlib
try:
    import resource
    speicher = lambda: resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
except ImportError:                                      # Windows: Speicher wird dort nicht gemessen
    speicher = lambda: 0
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.append(os.path.join(HERE, "stubs_full"))
import altdatei
from tropfen.core import filecrypt, folder
import atexit, shutil
_BASIS = tempfile.mkdtemp(prefix="tropfen-ordner39-"); tempfile.tempdir = _BASIS   # alles darunter, am Ende weg
atexit.register(shutil.rmtree, _BASIS, True)
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
def tree(root):
    out = {}
    for d, ds, fs in os.walk(root):
        for x in ds: out[os.path.relpath(os.path.join(d, x), root)] = "dir"
        for x in fs: out[os.path.relpath(os.path.join(d, x), root)] = hashlib.sha256(open(os.path.join(d, x), "rb").read()).hexdigest()
    return out
T = tempfile.mkdtemp(); src = os.path.join(T, "Urlaub 2026 ÄÖÜ")
os.makedirs(os.path.join(src, "leer")); os.makedirs(os.path.join(src, "a", "b" * 120, "c"))
open(os.path.join(src, "leere.txt"), "wb").close()
open(os.path.join(src, "Grüße 😀.txt"), "w", encoding="utf-8").write("Hallo\n" * 1000)
open(os.path.join(src, "a", "b" * 120, "c", "lang" * 30 + ".bin"), "wb").write(os.urandom(3_500_123))
open(os.path.join(src, "a", "bild.jpg"), "wb").write(os.urandom(70_000))
for st in (2, 3):                                              # Stufe 2: alte Datei, neue gibt es nur noch mit allen drei Schichten
    dst = os.path.join(T, f"ordner{st}.trpf")
    with altdatei.stufe(st): info = folder.encrypt_folder(src, dst, "m1", "m2", "m3")
    ok(info["dateien"] == 4 and info["size"] == folder.plan(src)[1], f"S{st}: Ordner → .trpf (4 Dateien, Größe vorab exakt berechnet)")
    out = tempfile.mkdtemp()
    r = filecrypt.decrypt_file(dst, out, "m2", "m3", None, master1="m1")
    ok(os.path.isdir(r["path"]) and os.path.basename(r["path"]) == "Urlaub 2026 ÄÖÜ" and tree(r["path"]) == tree(src), f"S{st}: entschlüsselt + entpackt = identischer Ordner (auch leere Ordner/Dateien, Unicode, 360 Zeichen lange Pfade)")
    r2 = filecrypt.decrypt_file(dst, out, "m2", "m3", None, extract_folder=False, master1="m1")
    ok(r2["path"].endswith(".tar") and os.path.getsize(r2["path"]) == info["size"], f"S{st}: ohne Entpacken = normale .tar (wie Plugin/Web/alte Versionen)")
# falscher Schlüssel / abgeschnitten: nichts bleibt liegen
out = tempfile.mkdtemp(); dst = os.path.join(T, "ordner2.trpf")
try: filecrypt.decrypt_file(dst, out, "falsch", "m3", None, master1="m1"); ok(False, "falscher Schlüssel")
except Exception: ok(os.listdir(out) == [], "falscher Schlüssel: Fehler, kein halber Ordner")
data = open(dst, "rb").read(); cut = os.path.join(T, "kaputt.trpf"); open(cut, "wb").write(data[:len(data) * 2 // 3])
try: filecrypt.decrypt_file(cut, out, "m2", "m3", None, master1="m1"); ok(False, "abgeschnitten")
except Exception: ok(os.listdir(out) == [], "abgeschnitten: Fehler, kein halber Ordner (Temp-Ordner gelöscht)")
# einzeln
eo = os.path.join(T, "einzeln"); r = folder.encrypt_folder_each(src, eo, "m1", "m2", "m3")
ok(r["dateien"] == 4 and os.path.isfile(os.path.join(eo, "a", "bild.jpg.trpf")) and os.path.isdir(os.path.join(eo, "leer")), "einzeln: jede Datei als .trpf, gleiche Struktur")
d1 = filecrypt.decrypt_file(os.path.join(eo, "a", "bild.jpg.trpf"), tempfile.mkdtemp(), "m2", "m3", master1="m1")
ok(open(d1["path"], "rb").read() == open(os.path.join(src, "a", "bild.jpg"), "rb").read(), "einzeln: Datei wieder lesbar")
try: folder.encrypt_folder_each(src, os.path.join(src, "x"), "m1", "m2", "m3"); ok(False, "Ziel im Quellordner")
except folder.FolderError: ok(True, "Ziel im Quellordner wird abgelehnt")
# (3.9.7, GPT-CODE-14/06) … auch über eine Verknüpfung; und in einen Ordner, in dem schon etwas liegt, wird nichts geschrieben
try:
    os.symlink(src, os.path.join(T, "verweis")); wo = os.path.join(T, "verweis", "y")
except OSError: wo = None                                      # Windows ohne das Recht dazu
if wo:
    try: folder.encrypt_folder_each(src, wo, "m1", "m2", "m3"); ok(False, "Ziel über eine Verknüpfung im Quellordner")
    except folder.FolderError: ok(not os.path.exists(os.path.join(src, "y")), "Ziel liegt über eine Verknüpfung doch im Quellordner: abgelehnt")
voll = tree(eo)
try: folder.encrypt_folder_each(src, eo, "m1", "m2", "m3"); ok(False, "Ziel nicht leer")
except folder.FolderError as e: ok("liegt schon etwas" in str(e) and tree(eo) == voll, "im Zielordner liegt schon etwas: nichts überschrieben")
# (GPT-CODE-09) ein Programm schreibt weiter in eine Datei: Der Ordner wird fertig, aber es steht da, dass das Neueste fehlt
wach = os.path.join(T, "wach"); os.makedirs(wach); open(os.path.join(wach, "log.txt"), "wb").write(b"alt" * 1000); open(os.path.join(wach, "ruhig.txt"), "wb").write(b"r")
geplant = folder.plan(wach)
with open(os.path.join(wach, "log.txt"), "ab") as f: f.write(b"neu")
r = folder.encrypt_folder(wach, os.path.join(T, "wach.trpf"), "m1", "m2", "m3", geplant=geplant)
w = filecrypt.decrypt_file(os.path.join(T, "wach.trpf"), tempfile.mkdtemp(), "m2", "m3", master1="m1")["path"]
ok(r["geaendert"] == ["wach/log.txt"] and open(os.path.join(w, "log.txt"), "rb").read() == b"alt" * 1000, "währenddessen gewachsene Datei: gemeldet, der Rest stimmt")
# viele kleine Dateien: Zusammensetzen kostet nicht quadratisch viel (vorher rund 10 MB/s)
klein = os.path.join(T, "klein"); os.makedirs(klein)
for i in range(4000): open(os.path.join(klein, f"{i}.txt"), "wb").write(b"x" * 700)
import time as _zeit
s = folder.TarStream(klein); t0 = _zeit.time(); n = 0
while b := s.read(1 << 20): n += len(b)
ok(n == s.size and _zeit.time() - t0 < 3, f"4000 kleine Dateien gelesen: {_zeit.time() - t0:.2f} s, {n >> 20} MiB")
if os.name != "nt":                                            # (GPT-CODE-13) solange nicht alles geprüft ist, sieht niemand sonst hinein
    sink = folder.FolderSink(os.path.join(T, "ziel")); m1 = os.stat(sink.tmp).st_mode & 0o777; sink.write(b"\0" * 1024); sink.finish(True)
    ok(m1 == 0o700 and os.stat(os.path.join(T, "ziel")).st_mode & 0o777 == os.stat(T + "/klein").st_mode & 0o777, "beim Entpacken nur für dich lesbar, danach wie jeder andere Ordner")
# Pfad-Ausbruch im tar wird abgelehnt
import tarfile, io
evil = io.BytesIO(); 
with tarfile.open(fileobj=evil, mode="w", format=tarfile.PAX_FORMAT) as tf:
    ti = tarfile.TarInfo("x/../../boese.txt"); ti.size = 3; tf.addfile(ti, io.BytesIO(b"abc"))
class Src:
    def __init__(s, b): s.b = io.BytesIO(b); s.size = len(b); s.name = "x.tar"; s.mtime = 0
    def read(s, n): return s.b.read(n)
ev = os.path.join(T, "evil.trpf"); filecrypt.encrypt_file(None, ev, "m1", "m2", "m3", source=Src(evil.getvalue()), meta_extra={"ordner": True})
o2 = tempfile.mkdtemp()
try: filecrypt.decrypt_file(ev, o2, "m2", "m3", master1="m1"); ok(False, "Ausbruch")
except Exception: ok(not os.path.exists(os.path.join(T, "boese.txt")) and os.listdir(o2) == [], "„../“ im Archiv: abgelehnt, nichts außerhalb geschrieben")
# groß: Speicher bleibt klein (dünn belegte Datei, standardmäßig 1,5 GB; „gross“: 6 GB)
g = os.path.join(T, "gross"); os.makedirs(g)
N = (6 if "gross" in sys.argv else 1.5) * (1 << 30)
with open(os.path.join(g, "riesig.bin"), "wb") as f: f.truncate(int(N))
before = speicher()
gd = os.path.join(T, "gross.trpf"); folder.encrypt_folder(g, gd, "m1", "m2", "m3")
ro = tempfile.mkdtemp(); filecrypt.decrypt_file(gd, ro, "m2", "m3", master1="m1")
grow = (speicher() - before) / 1024
ok(os.path.getsize(os.path.join(ro, "gross", "riesig.bin")) == int(N) and grow < 200, f"{N / (1 << 30):.1f} GB Ordner hin und zurück, Speicherzuwachs {grow:.0f} MB (gleichbleibend)")
# Oberfläche: „Ordner verschlüsseln…“ (fake_tk, echte App)
sys.path.insert(0, os.path.join(HERE, "fake_tk"))
for m in [m for m in list(sys.modules) if m == "tkinter" or m.startswith("tkinter.")]: del sys.modules[m]
os.environ["TROPFEN_CONFIG"] = os.path.join(T, "cfg", "e.json"); os.environ["HOME"] = T
from loadmod import load
N = load(os.path.join(HERE, ".."), "NEW")
import time as _t
from tkinter import filedialog
app = N.App(); Q = []; app.after = lambda ms, fn: Q.append(fn)
app.master2.set("gui-m2"); app.until.set(2)
gdst = os.path.join(T, "gui.trpf"); filedialog.NEXT["save"] = gdst
app.folder_encrypt(src, "strom")
end = _t.time() + 60
while app._busy_flag and _t.time() < end:
    while Q: Q.pop(0)()
    _t.sleep(0.05)
while Q: Q.pop(0)()
gout = tempfile.mkdtemp(); r = filecrypt.decrypt_file(gdst, gout, "gui-m2", app.master3.get(), app._extra_bytes(), master1=app.master1.get())
ok(filecrypt.peek_file(gdst)["stage"] == 3, "Oberfläche: Ordner immer mit S1 → S2 → S3, auch wenn für Nachrichten Stufe 2 eingestellt ist")
ok(tree(r["path"]) == tree(src) and "Ordner verschlüsselt" in app.file_info.get(), "Oberfläche: „Ordner verschlüsseln…“ (Archiv-Strom) – " + app.file_info.get()[:80])
print("\nOrdner: ALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
