"""Übertragungs-Schicht: WAV lesen (geprüft, alle üblichen Formate) und schreiben."""
import array, math, os, struct, sys
from tropfen.deps import _need_numpy, np
from tropfen import resources


_TC32 = "i" if array.array("i").itemsize == 4 else "l"

# ---------- WAV lesen: PCM 8/16/24/32, Float 32/64, Extensible, Mono/Stereo/Mehrkanal ----------
_WAV_GUID_TAIL = bytes.fromhex("000000001000800000aa00389b71")


def _wav_parse(path: str):
    """Prüft und zerlegt eine WAV-Datei. Rückgabe (Format-Tag 1=PCM/3=Float, Kanäle, Abtastrate, Bits, PCM-Bytes)."""
    size = os.path.getsize(path)
    if size > resources.MAX_WAV_BYTES:
        raise ValueError(f"WAV zu groß ({size >> 20} MiB, Grenze {resources.MAX_WAV_BYTES >> 20} MiB).")
    with open(path, "rb") as f: data = f.read()
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("Keine gültige WAV-Datei (RIFF/WAVE).")
    pos = 12; fmt = None; pcm = None
    while pos + 8 <= len(data):
        cid = data[pos:pos+4]
        size = int.from_bytes(data[pos+4:pos+8], "little")
        body = pos + 8
        if cid == b"fmt ":
            if size < 16 or body + size > len(data): raise ValueError("WAV: fmt-Chunk defekt oder abgeschnitten.")
            tag, ch, sr, _br, ba, bits = struct.unpack("<HHIIHH", data[body:body+16])
            if tag == 0xFFFE:                       # WAVE_FORMAT_EXTENSIBLE: Untertyp-GUID vollständig prüfen
                guid = data[body+24:body+40]
                if size < 40 or guid[2:] != _WAV_GUID_TAIL:
                    raise ValueError("WAV: unbekanntes Extensible-Format.")
                tag = int.from_bytes(guid[:2], "little")
            if ba and bits and ba != ch * (bits // 8):
                raise ValueError("WAV: Blockgröße passt nicht zu Kanälen/Bits (Datei beschädigt?).")
            fmt = (tag, ch, sr, bits)
        elif cid == b"data":
            end = body + size
            if size == 0xFFFFFFFF or end > len(data): end = len(data)
            pcm = data[body:end]
            break
        pos = body + size + (size & 1)      # Chunks sind auf gerade Länge aufgefüllt
    if fmt is None or pcm is None: raise ValueError("WAV: fmt- oder data-Chunk fehlt.")
    tag, ch, sr, bits = fmt
    if ch < 1 or ch > 32 or not 1000 <= sr <= resources.MAX_SR or bits == 0 or bits % 8 or bits > 64:
        raise ValueError("WAV: ungültige Formatangaben.")
    frame = (bits // 8) * ch
    pcm = pcm[:len(pcm) - len(pcm) % frame]
    if not pcm: raise ValueError("WAV enthält keine Samples.")
    if not ((tag == 1 and bits in (8, 16, 24, 32)) or (tag == 3 and bits in (32, 64))):
        raise ValueError(f"WAV: nicht unterstütztes Format (Tag {tag}, {bits} Bit).")
    return tag, ch, sr, bits, pcm


def read_wav_mono(path):
    """Liest eine WAV als Mono-Folge (float, -1..1): PCM 8/16/24/32, Float 32/64, Extensible, beliebig viele Kanäle.
       Schon gelesen: (Folge, Abtastrate) statt des Pfads – kommt unverändert zurück."""
    if isinstance(path, tuple): return path
    tag, ch, sr, bits, pcm = _wav_parse(path)
    little = (sys.byteorder == "little")
    if tag == 1 and bits == 8:
        raw = array.array("d", ((v - 128) / 128.0 for v in pcm))
    elif tag == 1 and bits == 16:
        a = array.array("h"); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = array.array("d", (v / 32768.0 for v in a))
    elif tag == 1 and bits == 24:
        n = len(pcm) // 3
        buf = bytearray(n * 4)
        buf[1::4] = pcm[0:n*3:3]; buf[2::4] = pcm[1:n*3:3]; buf[3::4] = pcm[2:n*3:3]
        a = array.array(_TC32); a.frombytes(bytes(buf))
        if not little: a.byteswap()
        raw = array.array("d", (v / 2147483648.0 for v in a))
    elif tag == 1 and bits == 32:
        a = array.array(_TC32); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = array.array("d", (v / 2147483648.0 for v in a))
    elif tag == 3 and bits == 32:
        a = array.array("f"); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = array.array("d", a)
    elif tag == 3 and bits == 64:
        a = array.array("d"); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = a
    else:
        raise ValueError(f"WAV: nicht unterstütztes Format (Tag {tag}, {bits} Bit).")
    if tag == 3 and not all(math.isfinite(v) for v in raw):
        raise ValueError("WAV: Float-Samples enthalten NaN/unendlich (Datei beschädigt).")
    if ch == 1:
        x = raw
    else:   # lautesten Kanal nehmen (Mitteln würde bei gegenphasigen Kanälen auslöschen)
        chans = [raw[c::ch] for c in range(ch)]
        x = max(chans, key=lambda c: sum(v*v for v in c[:200000]))
    return x, sr


def read_wav_np(path: str):
    """Wie read_wav_mono, aber schnell über numpy (für das OFDM-Funkmodem). Rückgabe (float64-Array, Abtastrate)."""
    _need_numpy()
    tag, ch, sr, bits, pcm = _wav_parse(path)
    if tag == 1 and bits == 8:
        a = (np.frombuffer(pcm, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
    elif tag == 1 and bits == 16:
        a = np.frombuffer(pcm, dtype="<i2") / 32768.0
    elif tag == 1 and bits == 24:
        b3 = np.frombuffer(pcm, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        v = b3[:, 0] | (b3[:, 1] << 8) | (b3[:, 2] << 16)
        a = np.where(v >= 1 << 23, v - (1 << 24), v) / 8388608.0
    elif tag == 1 and bits == 32:
        a = np.frombuffer(pcm, dtype="<i4") / 2147483648.0
    elif tag == 3 and bits == 32:
        a = np.frombuffer(pcm, dtype="<f4").astype(np.float64)
    else:
        a = np.frombuffer(pcm, dtype="<f8").astype(np.float64)
    if tag == 3 and not np.all(np.isfinite(a)):
        raise ValueError("WAV: Float-Samples enthalten NaN/unendlich (Datei beschädigt).")
    a = a.reshape(-1, ch)
    c = int(np.argmax(np.sum(a[:200000] ** 2, axis=0))) if ch > 1 else 0     # lautester Kanal (wie read_wav_mono)
    return np.ascontiguousarray(a[:, c], dtype=np.float64), sr


def to_wav_bytes(x, fs: int) -> bytes:
    """16-Bit-PCM-WAV (Mono)."""
    pcm = np.clip(np.round(np.asarray(x) * 32767), -32768, 32767).astype("<i2").tobytes()
    return (b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVE" + b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, fs, fs * 2, 2, 16)
            + b"data" + struct.pack("<I", len(pcm)) + pcm)
