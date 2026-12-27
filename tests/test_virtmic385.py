"""„Als Spiel-Mikrofon“ (3.8.5): VB-CABLE laden (Ersatz-Server), Installer passend zur CPU wählen, sicher entpacken,
   Signatur prüfen (Ersatz-PowerShell), nur echte Signatur wird gestartet; Linux: pactl-Befehle; Oberfläche: Kabel
   gefunden -> „Senden an“ gestellt, sonst Rückfrage, Installation im Hintergrund, Kabel wird danach selbst gesucht.
   Aufruf: python3 test_virtmic385.py .."""
import io, os, sys, tempfile, time, types, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_tk")); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
D = tempfile.mkdtemp(prefix="tropfen_vm_")
os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["HOME"] = D
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
from tkinter import messagebox
from tropfen.gui import virtmic
fails = 0


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name, flush=True)
    if not c: fails += 1


def pack(names, evil=False):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n in names: z.writestr(n, b"MZ" + n.encode())
        if evil: z.writestr("../../boese.exe", b"x")
    return b.getvalue()


NAMES = ["VBCABLE_Setup.exe", "VBCABLE_Setup_x64.exe", "VBCABLE_Setup_ARM64.exe", "vbMmeCable64_win7.inf", "readme.txt"]
ok(virtmic.pick_setup(NAMES, "AMD64") == "VBCABLE_Setup_x64.exe", "x64: VBCABLE_Setup_x64.exe")
ok(virtmic.pick_setup(NAMES, "ARM64") == "VBCABLE_Setup_ARM64.exe", "ARM64: passender Installer")
ok(virtmic.pick_setup(NAMES, "x86") == "VBCABLE_Setup.exe", "32 Bit: VBCABLE_Setup.exe")
ok(virtmic.pick_setup(["readme.txt"], "AMD64") is None, "ohne Installer: None")


class Resp:
    def __init__(self, data): self.data = data
    def read(self, n=-1): return self.data[:n] if n >= 0 else self.data
    def __enter__(self): return self
    def __exit__(self, *a): return False


calls = []


def opener_factory(table):
    def opener(req, timeout=0):
        calls.append(req.full_url)
        v = table.get(req.full_url)
        if v is None: raise OSError("404")
        return Resp(v)
    return opener


good = pack(NAMES)
z = virtmic.download_pack(os.path.join(D, "dl"), opener=opener_factory({virtmic.PACK_URLS[1]: good}))
ok(os.path.basename(z) == "VBCABLE_Driver_Pack45.zip" and calls[:2] == list(virtmic.PACK_URLS[:2]),
   "erste Adresse fehlt -> nächste Adresse beim Hersteller")
try:
    virtmic.download_pack(os.path.join(D, "dl2"), opener=opener_factory({u: b"kein zip" for u in virtmic.PACK_URLS}))
    ok(False, "kaputtes Paket wird abgelehnt")
except RuntimeError as e:
    ok("Herstellerseite" in str(e), "kaputtes Paket: abgelehnt, Hinweis auf die Herstellerseite")
exe = virtmic.extract_setup(z, os.path.join(D, "x"), "AMD64")
ok(exe.endswith("VBCABLE_Setup_x64.exe") and os.path.exists(exe), "entpackt, Installer gefunden")
bad = os.path.join(D, "boese.zip")
with open(bad, "wb") as f: f.write(pack(NAMES, evil=True))
try:
    virtmic.extract_setup(bad, os.path.join(D, "y"), "AMD64"); ok(False, "Pfad außerhalb wird abgelehnt")
except ValueError:
    ok(not os.path.exists(os.path.join(D, "boese.exe")), "Paket mit Pfad außerhalb des Ordners: abgelehnt, nichts entpackt")


def ps(status, subject):
    return lambda *a, **k: types.SimpleNamespace(stdout=f"{status}\n{subject}\n", returncode=0)


ok(virtmic.check_signature("x.exe", ps("Valid", "CN=Vincent Burel, O=Vincent Burel"))[0], "gültige Signatur von VB-Audio: ok")
ok(not virtmic.check_signature("x.exe", ps("HashMismatch", "CN=Vincent Burel"))[0], "veränderte Datei: abgelehnt")
ok(not virtmic.check_signature("x.exe", ps("Valid", "CN=Jemand Anderes"))[0], "fremder Unterzeichner: abgelehnt")
ok(not virtmic.check_signature("x.exe", ps("NotSigned", ""))[0], "unsigniert: abgelehnt")
ok(not any(virtmic.check_signature("x.exe", ps("Valid", s))[0] for s in ("CN=Burelle GmbH, O=Burelle GmbH", "CN=Jemand, OU=wie Vincent Burel", "CN=Kein VB-Audio"))
   and virtmic.check_signature("x.exe", ps("Valid", 'CN="VB-Audio Software", O=x'))[0], "ähnlich klingende Namen zählen nicht, nur der Inhaber des Zertifikats")

# Ablauf Windows: Signatur falsch -> nie gestartet
started = []
orig = (virtmic.download_pack, virtmic.check_signature, virtmic.run_elevated)
virtmic.download_pack = lambda d, *a, **k: z
virtmic.check_signature = lambda exe, *a, **k: (False, "Signatur: HashMismatch")
virtmic.run_elevated = lambda exe: started.append(exe) or True
try:
    virtmic.install_windows(os.path.join(D, "w1")); ok(False, "falsche Signatur stoppt")
except RuntimeError as e:
    ok(not started and "keine gültige Signatur" in str(e), "falsche Signatur: Installer wird NICHT gestartet")
virtmic.check_signature = lambda exe, *a, **k: (True, "Signatur: Valid, CN=Vincent Burel")
r = virtmic.install_windows(os.path.join(D, "w2"))
ok(started and started[0].endswith((".exe",)) and "Valid" in r, "echte Signatur: Installer mit Administratorrechten gestartet")

# Linux: pactl
cmds = []
txt = virtmic.install_linux(lambda c, **k: cmds.append(c) or types.SimpleNamespace(returncode=0, stdout="27", stderr=""))
ok(len(cmds) == 2 and "module-null-sink" in cmds[0] and "module-remap-source" in cmds[1] and "Tropfen-Mikrofon" in txt,
   "Linux: virtueller Ausgang + Mikrofon über pactl, ohne Treiber")

# Oberfläche
fake = types.ModuleType("sounddevice")
devs = [{"name": "Mikrofon (Realtek)", "max_input_channels": 2, "max_output_channels": 0, "default_samplerate": 48000, "hostapi": 0},
        {"name": "Lautsprecher (Realtek)", "max_input_channels": 0, "max_output_channels": 2, "default_samplerate": 48000, "hostapi": 0}]
fake.query_devices = lambda: list(devs)
fake.default = types.SimpleNamespace(hostapi=0)
fake._terminate = lambda: None; fake._initialize = lambda: None
sys.modules["sounddevice"] = fake
app = N.App()
q = app.quick
pending = []
app.after = lambda ms, fn: pending.append(fn)


def pump(n=50):
    for _ in range(n):
        if not pending: time.sleep(0.02); continue
        fn = pending.pop(0); fn()


messagebox.ANSWER["yesno"] = False
virtmic.platform_kind = lambda: "windows"
q.game_btn.invoke()
ok(q.out_name.get() == "Standard" and "Spiel" in messagebox.LOG[-1][1], "kein Kabel: Rückfrage (Nein -> nichts passiert)")
messagebox.ANSWER["yesno"] = True
th_done = {}
orig_start = virtmic.start_install


def fake_start(work, done, status, kind):
    status("Lade VB-CABLE vom Hersteller …")
    devs.extend([{"name": "CABLE Input (VB-Audio Virtual Cable)", "max_input_channels": 0, "max_output_channels": 2,
                  "default_samplerate": 48000, "hostapi": 0},
                 {"name": "CABLE Output (VB-Audio Virtual Cable)", "max_input_channels": 2, "max_output_channels": 0,
                  "default_samplerate": 48000, "hostapi": 0}])
    done("Signatur: Valid, CN=Vincent Burel", None)
virtmic.start_install = fake_start
q.game_btn.invoke()
pump(10)
ok(q.out_name.get() == "CABLE Input (VB-Audio Virtual Cable)" and "CABLE Output" in q.last_txt.get(),
   f"nach der Installation: Kabel gefunden, „Senden an“ gestellt ({q.last_txt.get()[:70]}…)")
q.out_name.set("Standard")
q.game_btn.invoke()
ok(q.out_name.get().startswith("CABLE Input"), "Kabel schon da: ein Klick stellt „Senden an“ direkt")
virtmic.platform_kind = lambda: "android"
devs[:] = devs[:2]
q.game_btn.invoke()
ok("Android" in messagebox.LOG[-1][2], "Android: klarer Hinweis, dass es am Handy nicht geht")
virtmic.start_install = orig_start
print(f"\nSpiel-Mikrofon: {'ALLE OK' if not fails else f'{fails} FEHLER'}")
sys.exit(1 if fails else 0)
