"""sounddevice-Ersatz für Android (Tropfen): Eingang über AudioRecord, Ausgabe über AudioTrack.

   Bildet genau den Teil der sounddevice-API nach, den Tropfen benutzt: query_devices(), InputStream(callback=…)
   mit start/stop/close, play() und wait(). Ausgewählte Geräte (USB-Soundkarte, Headset …) werden über
   setPreferredDevice() angesprochen. Die Aufnahme nutzt – wenn das Gerät es kann – die unbearbeitete Quelle
   (UNPROCESSED, ohne Rauschunterdrückung/Pegelautomatik), sonst VOICE_RECOGNITION."""
import threading, time
import numpy as np

__version__ = "0.5-android"

try:
    from java import jarray, jclass, jfloat
    try:
        from java import cast as _cast
    except ImportError:
        _cast = None
    _AR = jclass("android.media.AudioRecord")
    _AT = jclass("android.media.AudioTrack")
    _AF = jclass("android.media.AudioFormat")
    _AM = jclass("android.media.AudioManager")
    _AA = jclass("android.media.AudioAttributes")
    _MR = jclass("android.media.MediaRecorder$AudioSource")
    _ADI = jclass("android.media.AudioDeviceInfo")
    _OK = True
except Exception as _e:                    # außerhalb von Android (Tests): klare Meldung beim Benutzen
    _OK = False
    _ERR = _e


class PortAudioError(Exception):
    pass


class CallbackFlags:
    def __init__(self):
        self.input_overflow = False
        self.input_underflow = False
        self.output_overflow = False
        self.output_underflow = False
        self.priming_output = False

    def __bool__(self):
        return False


def _need():
    if not _OK: raise PortAudioError(f"Android-Audio nicht verfügbar ({_ERR})")


def _ctx():
    from tropfen_android import main
    if main.ACT is None: raise PortAudioError("Die App ist gerade nicht im Vordergrund – bitte Tropfen öffnen und noch einmal versuchen.")
    return main.ACT


_TYPE_NAMES = {
    "TYPE_BUILTIN_MIC": "Mikrofon (eingebaut)", "TYPE_BUILTIN_SPEAKER": "Lautsprecher (eingebaut)",
    "TYPE_BUILTIN_EARPIECE": "Hörmuschel", "TYPE_WIRED_HEADSET": "Headset (Kabel)",
    "TYPE_WIRED_HEADPHONES": "Kopfhörer (Kabel)", "TYPE_USB_DEVICE": "USB-Audio", "TYPE_USB_HEADSET": "USB-Headset",
    "TYPE_USB_ACCESSORY": "USB-Zubehör", "TYPE_BLUETOOTH_SCO": "Bluetooth (Sprache)",
    "TYPE_BLUETOOTH_A2DP": "Bluetooth (Musik)", "TYPE_BLE_HEADSET": "Bluetooth LE", "TYPE_LINE_ANALOG": "Line analog",
    "TYPE_LINE_DIGITAL": "Line digital", "TYPE_AUX_LINE": "AUX", "TYPE_HDMI": "HDMI", "TYPE_DOCK": "Dock",
    "TYPE_TELEPHONY": None, "TYPE_REMOTE_SUBMIX": None, "TYPE_FM_TUNER": "UKW-Tuner", "TYPE_TV_TUNER": None,
    "TYPE_BUILTIN_SPEAKER_SAFE": None, "TYPE_ECHO_REFERENCE": None, "TYPE_BUS": None, "TYPE_HEARING_AID": None,
}
_TYPES = None
_LAST = []                 # zuletzt gemeldete Geräte (Index wie in query_devices)


def _type_names():
    global _TYPES
    if _TYPES is None:
        _TYPES = {}
        for k, v in _TYPE_NAMES.items():
            try:
                _TYPES[int(getattr(_ADI, k))] = v
            except Exception:
                pass
    return _TYPES


def _audio_manager():
    am = _ctx().getSystemService("audio")
    if _cast is not None:
        try: am = _cast(_AM, am)
        except Exception: pass
    return am


def _devices():
    _need()
    am = _audio_manager()
    names = _type_names()
    out = []
    for flag, is_in in ((int(_AM.GET_DEVICES_INPUTS), True), (int(_AM.GET_DEVICES_OUTPUTS), False)):
        for d in am.getDevices(flag):
            t = int(d.getType())
            label = names.get(t, f"Gerät Typ {t}")
            if label is None: continue
            prod = str(d.getProductName() or "").strip()
            rates = [int(r) for r in (d.getSampleRates() or [])]
            sr = 48000 if (not rates or 48000 in rates) else max(rates)
            name = f"{label} – {prod} [{int(d.getId())}]" if prod else f"{label} [{int(d.getId())}]"
            out.append({"name": name, "max_input_channels": 1 if is_in else 0,
                        "max_output_channels": 0 if is_in else 2, "default_samplerate": float(sr),
                        "hostapi": 0, "_info": d})
    return out


class DeviceList(list):
    def __str__(self):
        return "\n".join(f"{i} {d['name']}" for i, d in enumerate(self))


def query_devices(device=None, kind=None):
    global _LAST
    devs = _devices()
    _LAST = devs
    pub = DeviceList({k: v for k, v in d.items() if not k.startswith("_")} for d in devs)
    if device is not None:
        if isinstance(device, int): return pub[device]
        for d in pub:
            if d["name"] == device: return d
        raise ValueError(f"Gerät nicht gefunden: {device}")
    if kind == "input": return next((d for d in pub if d["max_input_channels"] > 0), None)
    if kind == "output": return next((d for d in pub if d["max_output_channels"] > 0), None)
    return pub


def _info(device):
    if device is None: return None
    if isinstance(device, int):
        if 0 <= device < len(_LAST): return _LAST[device]["_info"]
        devs = _devices()
        return devs[device]["_info"] if 0 <= device < len(devs) else None
    for d in _LAST or _devices():
        if d["name"] == device: return d["_info"]
    return None


class _Default:
    device = [None, None]
    samplerate = None
    channels = [1, 1]
    dtype = ["float32", "float32"]


default = _Default()


# ------------------------------------------------------------------ Umwandlung Java <-> numpy
def _to_np(buf, n):
    try:
        return np.frombuffer(memoryview(buf), dtype=np.float32, count=n).copy()
    except Exception:
        return np.fromiter((buf[i] for i in range(n)), dtype=np.float32, count=n)


def _to_java(arr):
    a = np.ascontiguousarray(arr, dtype=np.float32)
    try:
        return jarray(jfloat)(a)
    except Exception:
        return jarray(jfloat)(a.tolist())


def _mic_permission():
    from tropfen_android import main
    if not main.need_permission("android.permission.RECORD_AUDIO", 11):
        raise PortAudioError("Mikrofon-Berechtigung fehlt – bitte in den Android-Einstellungen für Tropfen "
                             "„Mikrofon“ erlauben und erneut starten.")


def _service(on: bool):
    try:
        a = _ctx()
        a.liveService(bool(on))
    except Exception:
        pass


# ------------------------------------------------------------------ Eingang
class InputStream:
    def __init__(self, samplerate=None, blocksize=None, device=None, channels=1, dtype="float32", latency=None,
                 extra_settings=None, callback=None, finished_callback=None, clip_off=None, dither_off=None,
                 never_drop_input=None, prime_output_buffers_using_stream_callback=None):
        _need()
        self.samplerate = int(samplerate or 48000)
        self.blocksize = int(blocksize or self.samplerate // 10)
        self.channels = 1
        self.device = device
        self._dev = _info(device)
        self._cb = callback
        self._rec = None
        self._th = None
        self.active = False
        self.closed = False
        self.source = ""

    def start(self):
        _mic_permission()
        fs = self.samplerate
        ch = int(_AF.CHANNEL_IN_MONO); enc = int(_AF.ENCODING_PCM_FLOAT)
        minbuf = int(_AR.getMinBufferSize(fs, ch, enc))
        if minbuf <= 0:
            raise PortAudioError(f"Abtastrate {fs} Hz wird für die Aufnahme nicht unterstützt – bitte 48000 wählen.")
        size = max(minbuf * 4, self.blocksize * 4 * 4)
        fmt = _AF.Builder().setEncoding(enc).setSampleRate(fs).setChannelMask(ch).build()
        rec = None; last = None
        for name in ("UNPROCESSED", "VOICE_RECOGNITION", "MIC"):
            try:
                src = int(getattr(_MR, name))
                if name == "UNPROCESSED" and not self._unprocessed_ok(): continue
                rec = _AR.Builder().setAudioSource(src).setAudioFormat(fmt).setBufferSizeInBytes(size).build()
                if int(rec.getState()) == int(_AR.STATE_INITIALIZED):
                    self.source = name; break
                rec.release(); rec = None
            except Exception as e:
                last = e; rec = None
        if rec is None:
            raise PortAudioError(f"Aufnahme ließ sich nicht öffnen ({last or 'unbekannter Fehler'}).")
        if self._dev is not None:
            try: rec.setPreferredDevice(self._dev)
            except Exception: pass
        rec.startRecording()
        self._rec = rec; self.active = True
        _service(True)
        self._th = threading.Thread(target=self._loop, name="Tropfen-Audio-Eingang", daemon=True)
        self._th.start()

    @staticmethod
    def _unprocessed_ok():
        try:
            am = _audio_manager()
            return str(am.getProperty("android.media.property.SUPPORT_AUDIO_SOURCE_UNPROCESSED")) == "true"
        except Exception:
            return False

    def _loop(self):
        n = self.blocksize
        buf = jarray(jfloat)(n)
        mode = int(_AR.READ_BLOCKING)
        while self.active:
            try:
                got = int(self._rec.read(buf, 0, n, mode))
            except Exception:
                got = -1
            if not self.active: break
            if got <= 0:
                time.sleep(0.02); continue
            data = _to_np(buf, got).reshape(-1, 1)
            try:
                if self._cb is not None: self._cb(data, got, None, CallbackFlags())
            except Exception:
                import traceback; traceback.print_exc()

    def stop(self, ignore_errors=True):
        self.active = False
        if self._rec is not None:
            try: self._rec.stop()
            except Exception: pass
        if self._th is not None: self._th.join(timeout=2)

    abort = stop

    def close(self, ignore_errors=True):
        self.stop()
        if self._rec is not None:
            try: self._rec.release()
            except Exception: pass
            self._rec = None
        if not self.closed: _service(False)
        self.closed = True

    def __enter__(self):
        self.start(); return self

    def __exit__(self, *a):
        self.close()


# ------------------------------------------------------------------ Ausgabe
_PLAY = {"thread": None, "stop": None, "err": None}
_PLAY_LOCK = threading.Lock()


def _play_thread(arr, fs, dev, stop_ev):
    tr = None
    try:
        ch = int(_AF.CHANNEL_OUT_MONO); enc = int(_AF.ENCODING_PCM_FLOAT)
        minbuf = int(_AT.getMinBufferSize(fs, ch, enc))
        if minbuf <= 0: raise PortAudioError(f"Abtastrate {fs} Hz wird für die Wiedergabe nicht unterstützt.")
        fmt = _AF.Builder().setEncoding(enc).setSampleRate(fs).setChannelMask(ch).build()
        attrs = _AA.Builder().setUsage(int(_AA.USAGE_MEDIA)).setContentType(int(_AA.CONTENT_TYPE_MUSIC)).build()
        tr = (_AT.Builder().setAudioAttributes(attrs).setAudioFormat(fmt)
              .setBufferSizeInBytes(max(minbuf * 2, fs * 4 // 5)).setTransferMode(int(_AT.MODE_STREAM)).build())
        if dev is not None:
            try: tr.setPreferredDevice(dev)
            except Exception: pass
        tr.play()
        step = max(1024, fs // 10); mode = int(_AT.WRITE_BLOCKING)
        for i in range(0, len(arr), step):
            if stop_ev.is_set(): break
            part = arr[i:i + step]
            w = int(tr.write(_to_java(part), 0, len(part), mode))
            if w < 0: raise PortAudioError(f"Wiedergabe-Fehler {w}")
        end = time.monotonic() + len(arr) / fs + 2.0
        while not stop_ev.is_set() and time.monotonic() < end:
            if int(tr.getPlaybackHeadPosition()) >= len(arr): break
            time.sleep(0.02)
    except Exception as e:
        _PLAY["err"] = e
    finally:
        if tr is not None:
            try: tr.stop()
            except Exception: pass
            try: tr.release()
            except Exception: pass


def play(data, samplerate=None, mapping=None, blocking=False, loop=False, device=None, **kw):
    _need()
    stop()
    arr = np.asarray(data, dtype=np.float32)
    if arr.ndim > 1: arr = arr[:, 0]
    fs = int(samplerate or 48000)
    ev = threading.Event()
    th = threading.Thread(target=_play_thread, args=(arr, fs, _info(device), ev), name="Tropfen-Audio-Ausgabe",
                          daemon=True)
    with _PLAY_LOCK:
        _PLAY.update(thread=th, stop=ev, err=None)
    th.start()
    if blocking: wait()


def play_independent(data, samplerate=None, device=None):
    """(Tropfen 3.9.1) Sprachnachricht abspielen, ohne die Funk-Wiedergabe (play/wait/stop) zu berühren."""
    _need()
    arr = np.asarray(data, dtype=np.float32)
    if arr.ndim > 1: arr = arr[:, 0]
    fs = int(samplerate or 48000)

    def run():
        saved = _PLAY.get("err")
        _play_thread(arr, fs, _info(device), threading.Event())
        _PLAY["err"] = saved                         # Fehler hier nicht der Funk-Wiedergabe anlasten
    threading.Thread(target=run, name="Tropfen-Sprachnachricht", daemon=True).start()


def wait(ignore_errors=True):
    with _PLAY_LOCK:
        th = _PLAY["thread"]
    if th is not None: th.join()
    err = _PLAY.get("err")
    if err is not None and not ignore_errors: raise err
    return None


def stop(ignore_errors=True):
    with _PLAY_LOCK:
        th, ev = _PLAY["thread"], _PLAY["stop"]
    if ev is not None: ev.set()
    if th is not None: th.join(timeout=3)


def check_input_settings(device=None, channels=None, dtype=None, extra_settings=None, samplerate=None):
    _need()
    fs = int(samplerate or 48000)
    if int(_AR.getMinBufferSize(fs, int(_AF.CHANNEL_IN_MONO), int(_AF.ENCODING_PCM_FLOAT))) <= 0:
        raise PortAudioError(f"Abtastrate {fs} Hz wird nicht unterstützt")


def check_output_settings(device=None, channels=None, dtype=None, extra_settings=None, samplerate=None):
    _need()
    fs = int(samplerate or 48000)
    if int(_AT.getMinBufferSize(fs, int(_AF.CHANNEL_OUT_MONO), int(_AF.ENCODING_PCM_FLOAT))) <= 0:
        raise PortAudioError(f"Abtastrate {fs} Hz wird nicht unterstützt")


def get_portaudio_version():
    return (0, "Android AudioRecord/AudioTrack")
