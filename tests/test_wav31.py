"""WAV-Robustheit 3.0: Nachrichten (Stufe 2 und 3) und Schlüsselbund unter realistischen Störungen."""
import sys, os, random, math, struct, array, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from loadmod import load
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
N = load(sys.argv[1] if len(sys.argv) > 1 else __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), ".."), "NEW")
R = random.Random(7); D = os.path.join(HERE, "_wav"); os.makedirs(D, exist_ok=True)
base = dict(in_fmt="auto", master1="M1", master2="M2", master3="P3", extra3=None, cal_active=False, cal_ts=None,
            inv=False, rev=False, out_fmt="text", sr=48000, bps=1000, f0=750.0, f1=2500.0, auto_fix=True, wav_cands=None)
MSG = "Treffpunkt 21:30 am Brunnen. Ä Ö Ü ß"

def write_wav(path, x, sr, ch=1, width=2):
    if ch == 2: x = [v for s in x for v in (s * 0.3, s)]
    if width == 2: pcm = array.array("h", (max(-32768, min(32767, int(v * 32767))) for v in x)).tobytes()
    else: pcm = b"".join(max(-2**23, min(2**23 - 1, int(v * 2**23))).to_bytes(3, "little", signed=True) for v in x)
    ba = ch * width
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVE" + b"fmt " + struct.pack("<I", 16)
                + struct.pack("<HHIIHH", 1, ch, sr, sr * ba, ba, width * 8) + b"data" + struct.pack("<I", len(pcm)) + pcm)
def resample(x, f):
    return [x[int(i * f)] * (1 - (i * f - int(i * f))) + (x[int(i * f) + 1] if int(i * f) + 1 < len(x) else 0) * (i * f - int(i * f))
            for i in range(int(len(x) / f))]
noise = lambda x, s: [v + R.gauss(0, s) for v in x]
def burst(x, n, bits):
    x = x[:]; pre = 4800
    for _ in range(n):
        b = R.randrange(10, len(bits) - 10); c = pre + b * 48
        for k in range(c, c + 48): x[k] = 0.5 * math.sin(2 * math.pi * (2500 if bits[b] == "0" else 750) * k / 48000)
    return x
def signal_of(wavbytes):
    p = os.path.join(D, "_tmp.wav"); open(p, "wb").write(wavbytes); return list(N.read_wav_mono(p)[0])
def variants(x, bits):
    return {"sauber": (x, 48000, 1, 2), "Rauschen σ=0,25": (noise(x, 0.25), 48000, 1, 2),
            "44,1 kHz": (resample(x, 48000 / 44100), 44100, 1, 2), "Tempo +1,5 % + Rauschen": (noise(resample(x, 1.015), .1), 48000, 1, 2),
            "Stereo 24 Bit leise": ([v * .2 for v in x], 48000, 2, 3), "Anfang abgeschnitten": (x[4807:], 48000, 1, 2),
            "1 Störknall": (burst(x, 1, bits), 48000, 1, 2)}

for u in (2, 3):
    p = dict(base, raw=MSG, until=u, out_fmt="wav"); r = N.encode_job(p)
    x = signal_of(r["wav"]); print(f"\nStufe {u}: {len(r['bits'])} Bits")
    for name, (y, sr, ch, w) in variants(x, r["bits"]).items():
        path = os.path.join(D, f"s{u}.wav"); write_wav(path, y, sr, ch, w); t = time.time()
        try:
            cands, info, rep = N.wav_load(path, True, 1000, 750.0, 2500.0)
            d = N.decode_job(dict(p, raw=cands[0][1], wav_cands=cands, out_fmt="text"))
            res = "OK " if d["plain"] == MSG else "FALSCH"; extra = d["info"].split("Bits: ")[-1]
        except ValueError as e:
            res, extra = "-- ", str(e)[:70]
        print(f"  {name:26} {res} ({time.time()-t:4.1f}s) {extra}")

XT = "hex:" + os.urandom(64).hex(); b = N.bundle_make("Master eins", "Master zwei", "Master drei", XT)
x = signal_of(N.bundle_to_wav(b, 48000, 1000, 750.0, 2500.0)); bits = N.bundle_wav_bits(b)
print(f"\nSchlüsselbund-WAV: {len(bits)} Bits ({len(bits)/1000:.1f} s)")
for name, (y, sr, ch, w) in dict(variants(x, bits), **{"3 Störknalle": (burst(x, 3, bits), 48000, 1, 2)}).items():
    path = os.path.join(D, "bund.wav"); write_wav(path, y, sr, ch, w); t = time.time()
    try:
        d, warn, how = N.bundle_load(path, 1000, 750.0, 2500.0)
        res = "OK " if d["s3_master"] == "Master drei" and d["extra_text"] == XT else "FALSCH"
    except ValueError as e:
        res, how = "-- ", str(e)[:70]
    print(f"  {name:26} {res} ({time.time()-t:4.1f}s)")
