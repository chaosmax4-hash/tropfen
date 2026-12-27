"""Prüft die Python-Seite der Android-Anbindung ohne Android: ein nachgebautes Chaquopy-Modul „java“ simuliert
   AudioRecord/AudioTrack/AudioManager, UsbPtt und die MainActivity. Getestet werden sounddevice-Ersatz (Geräte,
   Aufnahme mit Rückruf, Wiedergabe mit wait/stop), LiveRunner von Tropfen damit, serial-Ersatz (RTS/DTR über
   UsbPtt), Berechtigungsabfrage, Plattform (Orte, Zwischenablage) und der Start über tropfen_android.main.
   Aufruf: python3 test_android_py.py [Tropfen-Ordner]"""
import array, json, math, os, sys, threading, time, types
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", ".."))
PY = os.path.abspath(os.path.join(HERE, "..", "app", "src", "main", "python"))
sys.path[:0] = [PY, ROOT]
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.append(os.path.join(ROOT, "tests", "stubs_nacl"))
import numpy as np

fails = 0
T0 = time.time()


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.1f}s]", flush=True)
    if not c: fails += 1


# ------------------------------------------------------------------ nachgebautes „java“-Modul
class JFloatArray:
    def __init__(self, init):
        self.a = array.array("f", [0.0] * init) if isinstance(init, int) else array.array("f", list(init))
    def __len__(self): return len(self.a)
    def __getitem__(self, i): return self.a[i]
    def __setitem__(self, i, v): self.a[i] = v
    def __buffer__(self, flags): return memoryview(self.a)


def jarray(kind):
    return JFloatArray


jfloat = "float"
LOG = {"recorded_reads": 0, "written": [], "usb": [], "service": [], "perm_req": []}


class Builder:
    def __init__(self, cls): self.cls, self.kw = cls, {}
    def __getattr__(self, name):
        def setter(v): self.kw[name] = v; return self
        return setter
    def build(self): return self.cls(self.kw)


class FakeAudioFormat:
    ENCODING_PCM_FLOAT = 4; CHANNEL_IN_MONO = 16; CHANNEL_OUT_MONO = 4
    Builder = staticmethod(lambda: Builder(dict))


class FakeAudioRecord:
    STATE_INITIALIZED = 1; READ_BLOCKING = 0
    Builder = staticmethod(lambda: Builder(FakeAudioRecord))
    def __init__(self, kw): self.kw = kw; self.t = 0; self.on = False; self.pref = None
    @staticmethod
    def getMinBufferSize(fs, ch, enc): return 3840 if 8000 <= fs <= 96000 else -2
    def getState(self): return 1
    def setPreferredDevice(self, d): self.pref = d; return True
    def startRecording(self): self.on = True
    def read(self, buf, off, n, mode):
        time.sleep(n / 48000.0 / 4)
        fs = self.kw["setAudioFormat"].get("setSampleRate", 48000)
        for i in range(n): buf[i] = 0.25 * math.sin(2 * math.pi * 1000 * (self.t + i) / fs)
        self.t += n; LOG["recorded_reads"] += 1
        return n
    def stop(self): self.on = False
    def release(self): pass


class FakeAudioTrack:
    MODE_STREAM = 1; WRITE_BLOCKING = 0
    Builder = staticmethod(lambda: Builder(FakeAudioTrack))
    def __init__(self, kw): self.kw = kw; self.n = 0; self.pref = None
    @staticmethod
    def getMinBufferSize(fs, ch, enc): return 7680
    def setPreferredDevice(self, d): self.pref = d; return True
    def play(self): pass
    def write(self, arr, off, n, mode):
        time.sleep(n / 48000.0 / 8)                       # blockiert wie AudioTrack (8-fach beschleunigt)
        LOG["written"].append(np.frombuffer(memoryview(arr), dtype=np.float32, count=n).copy()); self.n += n; return n
    def getPlaybackHeadPosition(self): return self.n
    def stop(self): pass
    def release(self): pass


class FakeDev:
    def __init__(self, i, t, name): self.i, self.t, self.name = i, t, name
    def getType(self): return self.t
    def getProductName(self): return self.name
    def getSampleRates(self): return [44100, 48000]
    def getId(self): return self.i


class FakeAudioManager:
    GET_DEVICES_INPUTS = 1; GET_DEVICES_OUTPUTS = 2
    def getDevices(self, flag):
        return [FakeDev(1, 15, "Pixel"), FakeDev(7, 11, "Digirig")] if flag == 1 else [FakeDev(2, 2, "Pixel"), FakeDev(8, 11, "Digirig")]
    def getProperty(self, k): return "true"


class FakeADI:
    TYPE_BUILTIN_MIC = 15; TYPE_BUILTIN_SPEAKER = 2; TYPE_USB_DEVICE = 11; TYPE_TELEPHONY = 18


class FakeSource:
    UNPROCESSED = 9; VOICE_RECOGNITION = 6; MIC = 1


class FakeUsbPtt:
    @staticmethod
    def list(ctx): return ["/dev/bus/usb/001/002|Digirig (cp210x, 10c4:ea60)"]
    @staticmethod
    def open(ctx, name, timeout): LOG["usb"].append(("open", name)); return 5
    @staticmethod
    def setLines(h, dtr, rts): LOG["usb"].append(("lines", h, dtr, rts))
    @staticmethod
    def close(h): LOG["usb"].append(("close", h))


CLASSES = {"android.media.AudioRecord": FakeAudioRecord, "android.media.AudioTrack": FakeAudioTrack,
           "android.media.AudioFormat": FakeAudioFormat, "android.media.AudioManager": FakeAudioManager,
           "android.media.AudioAttributes": types.SimpleNamespace(USAGE_MEDIA=1, CONTENT_TYPE_MUSIC=2,
                                                                  Builder=lambda: Builder(dict)),
           "android.media.MediaRecorder$AudioSource": FakeSource, "android.media.AudioDeviceInfo": FakeADI,
           "de.tropfen.app.UsbPtt": FakeUsbPtt}
java = types.ModuleType("java")
java.jclass = lambda name: CLASSES[name]
java.jarray = jarray
java.jfloat = jfloat
sys.modules["java"] = java


class FakeActivity:
    def __init__(self): self.js = []; self.clip = ""; self.perm = {"android.permission.RECORD_AUDIO": False}
    def getSystemService(self, name): return FakeAudioManager()
    def hasPermission(self, p): return self.perm.get(p, True)
    def requestPermission(self, p, code):
        LOG["perm_req"].append(p)
        def grant():
            time.sleep(0.2); self.perm[p] = True
            from tropfen_android import main; main.on_permission(p, True)
        threading.Thread(target=grant).start()
    def liveService(self, on): LOG["service"].append(bool(on))
    def toJs(self, text): self.js.append(text)
    def setClipboard(self, t): self.clip = t
    def getClipboard(self): return self.clip
    def setClipboardGeheim(self, t, sekunden): self.clip = t; self.geheim = (t, sekunden)
    def leereClipboard(self): self.clip = "" if self.clip == getattr(self, "geheim", ("",))[0] else self.clip
    def setSecure(self, an): self.secure = getattr(self, "secure", []) + [an]
    def hasAllFilesAccess(self): return True
    def requestAllFilesAccess(self): pass
    def openFile(self, p): return True
    def shareFile(self, p): return True
    def fatal(self, t): self.js.append("FATAL " + t)
    def pythonFinished(self): self.js.append("FINISHED")
    def equals(self, o): return o is self


act = FakeActivity()
from tropfen_android import main
main.ACT = act
main.ARGS = {"sdk": 37, "files": os.path.join(HERE, "_out")}

# ------------------------------------------------------------------ sounddevice
import sounddevice as sd
devs = sd.query_devices()
ok(len(devs) == 4 and devs[0]["max_input_channels"] == 1 and devs[2]["max_output_channels"] == 2
   and "Digirig" in devs[1]["name"] and devs[1]["default_samplerate"] == 48000.0,
   f"query_devices: {[d['name'] for d in devs]}")
from tropfen.audio.live import list_devices
ld = list_devices()
ok(len(ld) == 4 and ld[1][1] == devs[1]["name"] and ld[1][2] == 1 and ld[3][3] == 2, "tropfen.audio.live.list_devices")
got = []
st = sd.InputStream(samplerate=48000, channels=1, device=1, dtype="float32", blocksize=4800,
                    callback=lambda d, n, t, s: got.append((d.copy(), n, bool(s.input_overflow))))
t = time.time(); st.start()
ok(LOG["perm_req"] == ["android.permission.RECORD_AUDIO"], "Mikrofon-Berechtigung wird erfragt (und abgewartet)")
rec = st._rec; time.sleep(0.6); st.stop(); st.close()
ok(got and got[0][0].shape == (4800, 1) and got[0][0].dtype == np.float32 and abs(float(got[0][0].max()) - 0.25) < 0.01
   and st.source == "UNPROCESSED" and rec.pref is not None, f"Aufnahme: {len(got)} Blöcke à 4800, Quelle {st.source}, Gerät gewählt")
ok(LOG["service"] == [True, False], "Vordergrund-Dienst an beim Start, aus beim Schließen")
sig = (0.5 * np.sin(np.arange(24000) / 10)).astype(np.float32)
sd.play(sig, 48000, device=3); sd.wait()
w = np.concatenate(LOG["written"])
ok(len(w) == len(sig) and np.allclose(w, sig), "Wiedergabe: alle Werte geschrieben, wait() wartet bis zum Ende")
LOG["written"].clear()
sd.play(np.zeros(480000, dtype=np.float32), 48000); time.sleep(0.05); sd.stop()
ok(sum(len(x) for x in LOG["written"]) < 480000, "stop() bricht eine laufende Wiedergabe ab")
try:
    sd.InputStream(samplerate=200000, callback=lambda *a: None).start(); ok(False, "ungültige Abtastrate")
except sd.PortAudioError as e:
    ok("200000" in str(e), f"ungültige Abtastrate -> klare Meldung ({e})")

# ------------------------------------------------------------------ LiveRunner von Tropfen auf dem Ersatz
from tropfen.audio.live import LiveEngine, LiveRunner, PTT
eng = LiveEngine(48000)
runner = LiveRunner(eng, in_dev=0, out_dev=2, ptt=PTT("vox"))
runner.start(); time.sleep(0.8)
lv = []
while not runner.events.empty():
    ev = runner.events.get()
    if ev[0] == "pegel": lv.append(ev[1])
runner.stop()
ok(lv and runner.stream is None, f"LiveRunner läuft mit Android-Audio (Pegel-Ereignisse: {len(lv)})")

# ------------------------------------------------------------------ serial-Ersatz (Sendetaste)
import serial
from serial.tools import list_ports
ports = list_ports.comports()
ok(len(ports) == 1 and ports[0].device.startswith("USB: Digirig") and ports[0].device.endswith("[/dev/bus/usb/001/002]"),
   f"Anschlüsse: {[p.device for p in ports]}")
ok(PTT.ports() == [ports[0].device], "tropfen PTT.ports() zeigt den USB-Adapter")
p = PTT("rts", ports[0].device, invert=False)
p.open(); p.key(True); p.key(False); p.close()
ok(LOG["usb"][0] == ("open", "/dev/bus/usb/001/002") and ("lines", 5, False, True) in LOG["usb"]
   and LOG["usb"][-1] == ("close", 5), f"PTT über RTS: {LOG['usb']}")

# ------------------------------------------------------------------ Plattform, Start
from tropfen_android.platform import AndroidPlatform
home = os.path.join(HERE, "_out", "android_home"); os.makedirs(os.path.join(home, "Download"), exist_ok=True)
pf = AndroidPlatform({"storage": home, "download": os.path.join(home, "Download"), "documents": os.path.join(home, "Documents"),
                      "appfiles": os.path.join(home, "appfiles"), "files": "/data/user/0/de.tropfen.app/files"})
ok(pf.default_dir().endswith("Download") and not pf.is_visible("/data/user/0/de.tropfen.app/files/x")
   and [r[0] for r in pf.roots()][:1] == ["Download"], f"Orte: {[r[0] for r in pf.roots()]}")
pf.clipboard_set("hallo"); ok(act.clip == "hallo" and pf.clipboard_get() == "hallo", "Zwischenablage über die Activity")
pf.clipboard_geheim("streng geheim", 40); ok(act.geheim == ("streng geheim", 40) and act.clip == "streng geheim", "Geheimes in der Zwischenablage: mit Frist")
pf.clipboard_leeren(); ok(act.clip == "" and pf.clipboard_get() == "", "… und beim Sperren sofort weg")
pf.clipboard_geheim("a", 40); act.clip = "etwas anderes"; pf.clipboard_leeren(); ok(act.clip == "etwas anderes", "… aber nie etwas, das man inzwischen selbst kopiert hat")
pf.kein_foto(".a", True); pf.kein_foto(".b", True); pf.kein_foto(".a", False); pf.fenster_weg(".b"); pf.fenster_weg(".b")
ok(act.secure == [True, False], f"Bildschirmfotos sind gesperrt, solange irgendein Fenster Schlüssel zeigt: {act.secure}")
ok(main._is_local("192.168.1.5") and not main._is_local("127.0.0.1") and not main._is_local("8.8.8.8"),
   "lokales Netz erkannt (Android 17: ACCESS_LOCAL_NETWORK)")

os.environ["TROPFEN_CONFIG"] = os.path.join(HERE, "_out", "cfg_android_py.json")
act.js.clear()
main.start(act, json.dumps({"sdk": 37, "download": os.path.join(home, "Download"), "storage": home,
                            "files": os.path.join(HERE, "_out")}))
import tkweb
for _ in range(100):
    time.sleep(0.05)
    from tkweb.core import RT
    if RT.root is not None: break
main.on_message('{"t":"hello","w":412,"h":900}')
for _ in range(200):
    time.sleep(0.05)
    if any('"reset"' in j for j in act.js): break
snap = [json.loads(j) for j in act.js if j.startswith("{")]
nwid = sum(1 for m in snap for o in m["ops"] if o["op"] == "w")
ok(nwid > 120, f"Start über tropfen_android.main: Oberfläche läuft im eigenen Faden, Bild mit {nwid} Widgets gesendet")
ok(os.environ.get("TROPFEN_DOWNLOAD_DIR", "").endswith("Download"), "Empfangsordner der Direktverbindung -> Download")
from tropfen.gui.linkchat import default_recv_dir
ok(default_recv_dir() == os.path.join(home, "Download", "Tropfen-Empfang"), f"default_recv_dir = {default_recv_dir()}")
# Hauptfenster schließen -> pythonFinished
root = RT.root
win = [w for w in RT.widgets.values() if w.__class__.__name__ == "Toplevel"]
target = win[0] if win else root
main.on_message(json.dumps({"t": "ev", "id": target._id, "k": "close"}))
for _ in range(100):
    time.sleep(0.05)
    dl = [o for j in act.js if j.startswith("{") for o in json.loads(j)["ops"] if o["op"] == "dlg"]
    if dl:
        main.on_message(json.dumps({"t": "dialog", "did": dl[-1]["did"], "r": "yes"})); act.js.append("x")
    if "FINISHED" in act.js: break
    if not dl and RT.root is not None and target is not root and not target._alive():
        main.on_message(json.dumps({"t": "ev", "id": RT.root._id, "k": "close"}))
ok("FINISHED" in act.js, "Schließen beendet die Oberfläche -> MainActivity.pythonFinished()")

print(f"\n{'ALLE OK' if not fails else f'{fails} FEHLER'}  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
