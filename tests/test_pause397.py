"""3.9.7: Aufträge anhalten und weiterlaufen lassen, ehrliche Sätze nach „Abbrechen“, abbrechen und schließen, eine Verschlüsselung in der Oberfläche fortsetzen.
Braucht einen Bildschirm (xvfb-run)."""
import hashlib, os, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="pause397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
from tkinter import filedialog
from tropfen import resources
from tropfen.app import stapel
from tropfen.core import filecrypt as F, folder, fortsetzen as W, kdf, s3 as S3
from tropfen.data.config import save_config
from tropfen.errors import Cancelled
kdf.KDF_ROOT_A2, kdf.KDF_ROOT_SCRYPT, S3.KDF_S3_A2, S3.KDF_S3_SCRYPT = ((1, 8192, 1), (1 << 10, 8, 1)) * 2      # die langsame Ableitung prüfen andere Tests
fails = 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c

# ---------------------------------------------------------------- der Auftrag selbst
j, schritte = resources.Job(), []
def arbeit():
    with resources.running(j):
        resources.stage("a", "Arbeit", 1.0)
        try:
            for i in range(10 ** 6): resources.progress(i / 10 ** 6, None, i * (1 << 20)); schritte.append(i); time.sleep(0.002)
        except Cancelled: schritte.append("ab")
th = threading.Thread(target=arbeit); th.start(); time.sleep(0.9); v = j.tempo(); j.pause(True); time.sleep(0.05); n = len(schritte); vorher = j.snapshot(); time.sleep(0.8); nachher = j.snapshot()
ok(v and j.pausiert and len(schritte) == n and nachher[3] == vorher[3] and nachher[2] == vorher[2], "angehalten: Es geht wirklich nichts weiter, und die Uhr steht")
j.pause(False); time.sleep(0.2); ok(not j.pausiert and len(schritte) > n + 20 and j.snapshot()[3] < vorher[3] + 0.6 and j.tempo() is None, "weiter: ab derselben Stelle, die Pause zählt nicht zur Dauer und nicht zum Tempo")
j.pause(True); j.pause(True); time.sleep(0.05); j.cancel(); th.join(2); ok(not th.is_alive() and schritte[-1] == "ab", "abbrechen geht auch, solange er angehalten ist")

# ---------------------------------------------------------------- was nach dem Abbrechen da ist
K = ("a1", "a2", "a3", None); Z = os.path.join(D, "ziel"); os.makedirs(Z); O = os.path.join(D, "o"); os.makedirs(O); viele = []
for i in range(5):
    p = os.path.join(O, f"{i}.bin"); viele.append(p)
    with open(p, "wb") as f: f.write(os.urandom(3 << 20))
def bis_zu(nr, tun, wort="verschlüsseln"):
    """tun() laufen lassen und abbrechen, wenn die Datei Nummer nr dran ist"""
    job, echt = resources.Job(), resources.progress
    def fort(f, text=None, *a):
        if f"{nr}.bin" in job.text and f > 0.3 and wort in str(text): job.cancel()
        return echt(f, text, *a)
    resources.progress = fort
    try:
        with resources.running(job): tun()
    except Cancelled as e: return e
    finally: resources.progress = echt
    return None
e = bis_zu(3, lambda: stapel.verschluesseln(viele, Z, *K)); ok(e.fertig == 3 and e.geloescht == 0 and sorted(os.listdir(Z)) == ["0.bin.trpf", "1.bin.trpf", "2.bin.trpf"], "Stapel: drei waren fertig und bleiben, die vierte ist weg")
e = bis_zu(1, lambda: stapel.entschluesseln([os.path.join(Z, f"{i}.bin.trpf") for i in range(3)], D, [("", *K)]), "entschlüsseln"); ok(e.fertig == 1, "Stapel entschlüsseln: eine war fertig")
from tropfen.app import umschluesseln as U
e = bis_zu(1, lambda: U.umschluesseln([os.path.join(Z, f"{i}.bin.trpf") for i in range(3)], ("neu", "b1", "b2", "b3", None), [("alt", *K)]), ""); ok(e is not None and e.fertig == 1, "Schlüsselbund wechseln: eine hatte ihn schon")
job = resources.Job(); echt = folder.__dict__.get("encrypt_file"); import tropfen.core.filecrypt as FC; alt = FC.encrypt_file; gezaehlt = []
def zaehlt(*a, **k):
    if len(gezaehlt) == 2: job.cancel()
    gezaehlt.append(1); return alt(*a, **k)
FC.encrypt_file = zaehlt
try:
    with resources.running(job): folder.encrypt_folder_each(O, os.path.join(D, "einzeln"), *K)
    e = None
except Cancelled as ex: e = ex
FC.encrypt_file = alt; ok(e is not None and e.fertig == 2, "jede Datei in einem Ordner: zwei waren fertig")
geplant = folder.plan(O); trpf = F.encrypt_file(None, os.path.join(D, "o.trpf"), *K, source=folder.TarStream(O, geplant))["path"]; job = resources.Job(); weg = stapel.loeschen.weg; n = []
def loescht(p):
    if len(n) == 2: job.cancel()
    n.append(p); return weg(p)
stapel.loeschen.weg = loescht
try:
    with resources.running(job): stapel.ordner_loeschen(O, geplant, trpf, *K)
    e = None
except Cancelled as ex: e = ex
stapel.loeschen.weg = weg; ok(e is not None and e.geloescht == 3 and len(os.listdir(O)) == 2, "Originale löschen: drei sind weg, und das weiß man danach auch")

# ---------------------------------------------------------------- Oberfläche
save_config({"schutz_gefragt": 9, "onboarding": True}); from tropfen.gui import app as M; a = M.App(); a.update()
def warten(bis, zeit=60):
    t = time.time() + zeit
    while time.time() < t and not bis(): a.update(); time.sleep(0.01)
    return bis()
S = a._abbruch_text
def bild(**k): e = Cancelled("Abgebrochen."); e.__dict__.update(k); return S(e)
ok(bild() == "Abgebrochen – es wurde nichts gespeichert oder verändert." and bild(fertig=1) == "Abgebrochen. Eine Datei war schon fertig und bleibt."
   and bild(fertig=3, geloescht=2) == "Abgebrochen. 3 Dateien waren schon fertig und bleiben. 2 Originale sind schon verglichen und gelöscht."
   and "„x.trpf.unfertig“" in bild(liegt="/a/x.trpf.unfertig") and S(OSError(28, "voll")).startswith("Abgebrochen –"), "die Sätze dazu")
W.AB = 2 << 20; gross = os.path.join(D, "film.mkv"); inhalt = os.urandom(40 << 20)
with open(gross, "wb") as f: f.write(inhalt)
dst = gross + ".trpf"; filedialog.asksaveasfilename = lambda **k: dst; meldungen = []; M.messagebox.askyesno = lambda *t, **k: meldungen.append(t) or True; M.B.fehler = lambda *t, **k: meldungen.append(t)
a._weak_file_hint = lambda *_a: ""
echt = resources.progress; bremse = [0.0]; da = lambda n: os.path.exists(dst + W.ENDUNG) and os.path.getsize(dst + W.ENDUNG) > n << 20
def langsam(f, *t): time.sleep(bremse[0]); return echt(f, *t)
resources.progress = langsam; bremse[0] = 0.08
a.file_encrypt(gross); ok(warten(lambda: da(6)) and str(a.pause_btn.cget("state")) == "normal" and a.pause_btn.cget("text") == "Pause", "Verschlüsseln läuft, „Pause“ ist da")
a.pause_btn.invoke(); a.update(); time.sleep(0.3); a.update(); p1 = a.progress.get(); t = time.time()
while time.time() - t < 0.6: a.update(); time.sleep(0.01)
ok(a.progress.get() == p1 and a.pause_btn.cget("text") == "Weiter" and "Angehalten" in a.progress_txt.get() and "Angehalten" in a.status.get() and not a.wache._beschaeftigt(), "Pause: der Balken steht, der Knopf heißt „Weiter“, und nach einer Weile darf Tropfen sich sperren")
a.pause_btn.invoke(); ok(warten(lambda: a.progress.get() > p1 + 0.03) and a.pause_btn.cget("text") == "Pause" and a.wache._beschaeftigt() and "Verschlüssele film.mkv" in a.status.get(), "„Weiter“: läuft weiter")
warten(lambda: da(20)); a.cancel_btn.invoke(); ok(warten(lambda: not a._busy_flag) and "film.mkv.trpf.unfertig" in a.status.get() and os.path.exists(dst + ".unfertig") and not os.path.exists(dst) and str(a.pause_btn.cget("state")) == "disabled",
   "Abbrechen: Tropfen sagt, was da liegt und wie es weitergeht")
bremse[0] = 0; a.file_encrypt(gross); ok(warten(lambda: not a._busy_flag) and os.path.exists(dst) and not os.path.exists(dst + ".unfertig") and "% waren vom letzten Mal schon da" in a.file_info.get() and hashlib.sha256(inhalt).hexdigest() in a.file_info.get(),
   "noch einmal: Es geht dort weiter")
d = F.decrypt_file(dst, None, *a._file_keys()[1:], master1=a._file_keys()[0], dst=dst + ".k"); ok(open(d["path"], "rb").read() == inhalt, "die Datei ist ganz")
a._run_bg("Netz …", lambda: time.sleep(0.1), lambda *_r: None, pause=False); ok(str(a.pause_btn.cget("state")) == "disabled", "am anderen Ende wartet ein Server: keine Pause"); warten(lambda: not a._busy_flag)
# schließen, während etwas läuft
bremse[0] = 0.08; os.remove(dst); zu = []; a._finish_close = lambda: zu.append(1); a.file_encrypt(gross); warten(lambda: da(9)); M.messagebox.askyesno = lambda *t, **k: meldungen.append(t) or False; a._on_close()
ok(meldungen[-1][0] == "Noch nicht fertig" and a._busy_flag and not a._job.cancelled, "schließen, während etwas läuft: Tropfen fragt, „Nein“ lässt es weiterlaufen")
M.messagebox.askyesno = lambda *t, **k: True; a._on_close(); ok(warten(lambda: bool(zu)) and os.path.exists(dst + ".unfertig") and not a._busy_flag, "„Ja“: erst sauber abbrechen, dann schließen – beim nächsten Mal geht es dort weiter")
resources.progress = echt; a.destroy()
import shutil; shutil.rmtree(D, ignore_errors=True)
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
