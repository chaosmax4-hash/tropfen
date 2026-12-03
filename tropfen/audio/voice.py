"""Übertragungs-Schicht: Sprachnachrichten (3.9.1) – Sprechtaste im Live-Funk: aufnehmen, als kleine WAV-Datei
(IMA-ADPCM, 8 kHz, 4 Bit = 4 KB/s) verschlüsselt über die Direktverbindung bzw. den Live-Funk schicken; die Gegenstelle
spielt sie sofort ab. Gleiches Verfahren im Discord-Plugin/der Web-App (discord/src/voice.js) – bitgenau gleich.

Erkennungszeichen ist nur der Dateiname „Sprachnachricht-JJJJMMTT-HHMMSS.wav“: ältere Versionen bekommen eine normale
WAV-Datei, die jeder Player abspielt. Die WAV ist das Standardformat „IMA ADPCM“ (Formatkennung 0x0011, Blöcke zu
256 Byte = 505 Abtastwerte), also auch in Windows/VLC/Handy abspielbar."""
import os, struct, threading, time

VOICE_PREFIX = "Sprachnachricht-"
VOICE_FS = 8000
MAX_VOICE_S = 60.0
BLOCK = 256
SPB = (BLOCK - 4) * 2 + 1                         # 505 Abtastwerte je Block

_STEP = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97,
         107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796,
         876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871,
         5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623,
         27086, 29794, 32767]
_IDX = [-1, -1, -1, -1, 2, 4, 6, 8]


def voice_name(t: float = None) -> str:
    return time.strftime(VOICE_PREFIX + "%Y%m%d-%H%M%S.wav", time.localtime(t))


def is_voice(name) -> bool:
    b = os.path.basename(str(name or ""))
    return b.startswith(VOICE_PREFIX) and b.lower().endswith(".wav")


# ---------------------------------------------------------------- IMA-ADPCM
def _enc_step(s, pred, idx):
    step = _STEP[idx]; diff = s - pred; code = 0
    if diff < 0: code = 8; diff = -diff
    vp = step >> 3
    if diff >= step: code |= 4; diff -= step; vp += step
    step >>= 1
    if diff >= step: code |= 2; diff -= step; vp += step
    step >>= 1
    if diff >= step: code |= 1; vp += step
    pred = pred - vp if code & 8 else pred + vp
    pred = -32768 if pred < -32768 else 32767 if pred > 32767 else pred
    idx += _IDX[code & 7]
    idx = 0 if idx < 0 else 88 if idx > 88 else idx
    return code, pred, idx


def _dec_step(code, pred, idx):
    step = _STEP[idx]; vp = step >> 3
    if code & 4: vp += step
    if code & 2: vp += step >> 1
    if code & 1: vp += step >> 2
    pred = pred - vp if code & 8 else pred + vp
    pred = -32768 if pred < -32768 else 32767 if pred > 32767 else pred
    idx += _IDX[code & 7]
    idx = 0 if idx < 0 else 88 if idx > 88 else idx
    return pred, idx


def ima_encode(samples) -> bytes:
    """int16-Werte (Liste/Array) -> IMA-ADPCM-Blöcke (Startwerte je Block: Vorhersage = 1. Wert, Index fortgeführt)."""
    s = [int(v) for v in samples]
    n = len(s); out = bytearray(); idx = 0
    for a in range(0, max(n, 1), SPB):
        blk = s[a:a + SPB]; blk += [0] * (SPB - len(blk))
        pred = blk[0]
        out += struct.pack("<hBB", pred, idx, 0)
        codes = []
        for v in blk[1:]:
            c, pred, idx = _enc_step(v, pred, idx); codes.append(c)
        for i in range(0, len(codes), 2):
            out.append(codes[i] | (codes[i + 1] << 4))
    return bytes(out)


def ima_decode(data: bytes, n: int = None, block: int = BLOCK) -> list:
    """IMA-ADPCM-Blöcke -> int16-Werte (n: Anzahl laut „fact“, sonst alle)."""
    out = []
    for a in range(0, len(data) - 3, block):
        b = data[a:a + block]
        pred, idx = struct.unpack("<hB", b[:3]); idx = min(88, idx)
        out.append(pred)
        for byte in b[4:]:
            for c in (byte & 15, byte >> 4):
                pred, idx = _dec_step(c, pred, idx); out.append(pred)
    return out[:n] if n is not None else out


def wav_ima(samples, fs: int = VOICE_FS) -> bytes:
    """int16-Werte -> WAV-Datei (IMA ADPCM, mono)."""
    data = ima_encode(samples); n = len(samples)
    fmt = struct.pack("<HHIIHHHH", 0x0011, 1, fs, fs * BLOCK // SPB, BLOCK, 4, 2, SPB)
    body = (b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"fact" + struct.pack("<II", 4, n)
            + b"data" + struct.pack("<I", len(data)) + data)
    return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WAVE" + body


def wav_read(data: bytes):
    """WAV (IMA ADPCM oder PCM 16 Bit, mono/stereo) -> (fs, Liste float −1 … 1)."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE": raise ValueError("Keine WAV-Datei.")
    pos, fmt, raw, fact = 12, None, None, None
    while pos + 8 <= len(data):
        cid, ln = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + ln]; pos += 8 + ln + (ln & 1)
        if cid == b"fmt ": fmt = body
        elif cid == b"data": raw = body
        elif cid == b"fact" and len(body) >= 4: fact = struct.unpack("<I", body[:4])[0]
    if fmt is None or raw is None: raise ValueError("WAV unvollständig.")
    tag, ch, fs, _bps, align, bits = struct.unpack("<HHIIHH", fmt[:16])
    if tag == 0x0011 and ch == 1:
        return fs, [v / 32768 for v in ima_decode(raw, fact, align)]
    if tag == 1 and bits == 16:
        vals = struct.unpack(f"<{len(raw) // 2}h", raw[:len(raw) // 2 * 2])
        return fs, [v / 32768 for v in vals[::ch]]
    raise ValueError("WAV-Format wird für Sprachnachrichten nicht unterstützt.")


# ---------------------------------------------------------------- Umrechnen
def resample(x, fs_in: int, fs_out: int):
    """Abtastrate wandeln (numpy): beim Verkleinern vorher Tiefpass (gefenstertes sinc)."""
    import numpy as np
    x = np.asarray(x, dtype=np.float64)
    if fs_in == fs_out or len(x) == 0: return x
    if fs_out < fs_in:
        fc = 0.45 * fs_out / fs_in; L = 63; t = np.arange(L) - (L - 1) / 2
        h = 2 * fc * np.sinc(2 * fc * t) * np.hamming(L); h /= h.sum()
        x = np.convolve(x, h, mode="same")
    n = int(round(len(x) * fs_out / fs_in))
    return np.interp(np.arange(n) * fs_in / fs_out, np.arange(len(x)), x)


def to_voice(x, fs_in: int) -> bytes:
    """Aufnahme (float, beliebige Rate) -> Sprachnachricht (WAV, 8 kHz IMA ADPCM): Gleichanteil weg, Pegel angleichen."""
    import numpy as np
    y = resample(x, fs_in, VOICE_FS)[: int(MAX_VOICE_S * VOICE_FS)]
    if len(y) == 0: raise ValueError("Die Aufnahme ist leer.")
    y = y - float(np.mean(y))
    pk = float(np.max(np.abs(y))) or 1.0
    y = y * min(0.9 / pk, 12.0)
    q = np.clip(np.round(y * 32767), -32768, 32767).astype(np.int64)
    return wav_ima(q.tolist(), VOICE_FS)


# ---------------------------------------------------------------- Aufnehmen / Abspielen
def _sd():
    from tropfen import deps
    from tropfen.deps import SOUNDDEVICE_HINT
    return deps.optional("sounddevice", SOUNDDEVICE_HINT)


class Recorder:
    """Sprechtaste: start() nimmt vom Mikrofon auf (Standard-Eingang, nicht das Live-Kabel), stop() -> WAV-Bytes."""

    def __init__(self, device=None):
        self.device = device; self.parts = []; self.stream = None; self.fs = 48000; self.t0 = 0.0; self.level = 0.0

    def start(self):
        import numpy as np
        sd = _sd()
        fs = 48000
        try:
            info = sd.query_devices(self.device, "input")
            fs = int(info.get("default_samplerate") or 48000) if isinstance(info, dict) else 48000
        except Exception:
            pass
        self.fs = fs if fs in (8000, 16000, 22050, 24000, 32000, 44100, 48000) else 48000
        self.parts = []

        def cb(indata, frames, t, status):
            a = np.array(indata[:, 0] if getattr(indata, "ndim", 1) > 1 else indata, dtype=np.float32, copy=True)
            self.parts.append(a)
            if len(a): self.level = float(np.sqrt(np.mean(a.astype(np.float64) ** 2)))
        self.stream = sd.InputStream(samplerate=self.fs, channels=1, device=self.device, dtype="float32",
                                     blocksize=self.fs // 10, callback=cb)
        self.stream.start(); self.t0 = time.monotonic()

    def seconds(self) -> float:
        return time.monotonic() - self.t0 if self.stream is not None else 0.0

    def stop(self):
        """-> WAV-Bytes (Sprachnachricht) oder None (zu kurz / nichts aufgenommen)."""
        import numpy as np
        st, self.stream = self.stream, None
        if st is not None:
            for f in (st.stop, st.close):
                try: f()
                except Exception: pass
        if not self.parts: return None
        x = np.concatenate(self.parts); self.parts = []
        if len(x) < 0.3 * self.fs: return None
        return to_voice(x, self.fs)

    def cancel(self):
        st, self.stream = self.stream, None
        if st is not None:
            for f in (st.stop, st.close):
                try: f()
                except Exception: pass
        self.parts = []


def play(data: bytes, device=None):
    """Sprachnachricht abspielen (Standard-Ausgang), ohne eine laufende Funk-Sendung zu stören."""
    import numpy as np
    fs, x = wav_read(data)
    y = np.asarray(resample(x, fs, 48000), dtype=np.float32)
    sd = _sd()
    if hasattr(sd, "play_independent"):                      # Android
        sd.play_independent(y, 48000, device=device); return
    pos = [0]

    def cb(outdata, frames, t, status):
        a = y[pos[0]:pos[0] + frames]; pos[0] += frames
        outdata[:len(a), 0] = a; outdata[len(a):, 0] = 0
        if len(a) < frames: raise sd.CallbackStop

    def run():
        try:
            with sd.OutputStream(samplerate=48000, channels=1, device=device, dtype="float32", callback=cb) as s:
                while s.active: time.sleep(0.05)
        except Exception:
            pass
    threading.Thread(target=run, name="Tropfen-Sprachnachricht", daemon=True).start()
