"""Tests zu den Review-Fixes von 3.2."""
import sys, os, json, struct, array, time, stat
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), ".."), "NEW")
V31 = load(os.path.join(HERE, "ref", "Tropfen_3_1.pyw"), "V31")
fails = 0
def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name); fails += 0 if c else 1
def err(fn, contains=""):
    try: fn()
    except ValueError as e: return contains in str(e)
    return False

b = N.bundle_make("M1", "M2", "M3", "Z", cal_active=True, cal_date="2026-10-30", audio={"sr": 48000, "bps": 1000, "f0": 750.0, "f1": 2500.0})
good = json.loads(N.bundle_to_json(b))
for k in ("s1_master", "s2_master", "s3_master", "s3_zusatzschluessel"):
    o = dict(good); del o[k]; ok(err(lambda: N.bundle_parse(o), "fehlt"), f"Bund ohne „{k}“ abgelehnt")
o = dict(good); o["s2_master"] = None; ok(err(lambda: N.bundle_parse(o), "Text"), "Bund mit null-Master abgelehnt")
o = dict(good); o["kalender"] = {"aktiv": "false", "datum": ""}; ok(err(lambda: N.bundle_parse(o), "kalender"), "„aktiv“: \"false\" abgelehnt")
o = dict(good); o["audio"] = dict(good["audio"], sr=48000.7); ok(err(lambda: N.bundle_parse(o), "audio"), "sr als Kommazahl abgelehnt")
o = dict(good); o["version"] = True; ok(err(lambda: N.bundle_parse(o), "Version"), "version=true abgelehnt")
b30 = {"format": "Tropfen-Schluesselbund", "version": 3, "s1_master": "a", "s2_master": "b", "s3_passphrase": "c",
       "s3_zusatzschluessel": None, "kalender": {"aktiv": False, "datum": ""}, "audio": None}
ok(N.bundle_parse(b30)[0]["extra"] is None, "3.0-Bund mit Zusatzschlüssel null weiter lesbar")
d, w = N.bundle_parse(good); ok(d["calendar"] == (True, "2026-10-30") and w is None, "gültiger 3.1/3.2-Bund")
ok(N.bundle_parse(json.loads(V31.bundle_to_json(V31.bundle_make("x", "y", "z", "w"))))[0]["s3_master"] == "z", "3.1-Bund lesbar")

for bad in (float("nan"), float("inf")):
    ok(err(lambda: N.check_audio_params(48000, 1000, bad, 2500.0), "endliche"), f"f0={bad} abgelehnt")
ok(abs(N.effective_bps(44100, 1000) - 1002.27) < 0.01, "tatsächliche Bitrate 44100/1000 = 1002,27")

# Audio-Bund: gültige Prüfsumme, aber kaputtes JSON davor -> trotzdem gefunden
payload = b"\x78\x9c" + b"kein zlib"
head = N.BUNDLE_WAV_MAGIC + bytes([1]) + len(payload).to_bytes(2, "big")
junk = head + payload + N.sha256(head + payload)[:8]
bits = "".join(f"{x:08b}" for x in junk * 3) + N.bundle_wav_bits(b)
d, w, how = N.bundle_from_bits([("t", bits, None)]); ok(d["s3_master"] == "M3", "kaputter Rahmen blockiert gültigen nicht")

# WAV-Härtung
def wav(path, fmt_tag, bits, samples, ch=1, sr=48000, ba=None):
    pcm = samples
    ba = ba if ba is not None else ch * bits // 8
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVE" + b"fmt " + struct.pack("<I", 16)
                + struct.pack("<HHIIHH", fmt_tag, ch, sr, sr * ba, ba, bits) + b"data" + struct.pack("<I", len(pcm)) + pcm)
p = os.path.join(HERE, "_t.wav")
wav(p, 3, 32, array.array("f", [0.1, float("nan"), 0.2] * 400).tobytes()); ok(err(lambda: N.read_wav_mono(p), "NaN"), "Float-WAV mit NaN abgelehnt")
wav(p, 1, 16, bytes(4000), ba=3); ok(err(lambda: N.read_wav_mono(p), "Blockgröße"), "falsche Blockgröße abgelehnt")
old = N.resources.MAX_WAV_BYTES; N.resources.MAX_WAV_BYTES = 1000
wav(p, 1, 16, bytes(4000)); ok(err(lambda: N.read_wav_mono(p), "zu groß"), "zu große WAV vor dem Lesen abgelehnt")
N.resources.MAX_WAV_BYTES = old; os.remove(p)

# Atomares, privates Schreiben
fp = os.path.join(HERE, "_bund.json"); open(fp, "w").write("alt")
N.write_private_file(fp, b"neu")
ok(open(fp).read() == "neu" and (os.name == "nt" or stat.S_IMODE(os.stat(fp).st_mode) == 0o600) and
   not [f for f in os.listdir(HERE) if f.endswith(".tmp")], "atomar ersetzt, Rechte 600, keine Temp-Reste")
os.remove(fp)

# Auto-Suche: Zeitlimit gilt von Anfang an
base = dict(in_fmt="auto", master1="a", master2="b", master3="c", extra3=None, cal_active=False, cal_ts=None, inv=False,
            rev=False, out_fmt="text", sr=48000, bps=1000, f0=750.0, f1=2500.0, auto_fix=True, wav_cands=None)
bits = N.encode_job(dict(base, raw="x", until=2))["bits"]
t = time.time()
try: N.auto_search([("t", bits, None)], lambda by: (_ for _ in ()).throw(ValueError("nie")), max_seconds=0.0)
except N.DecodeError as e: ok("Zeitlimit" in str(e) and time.time() - t < 2, "Zeitlimit 0 s -> sofort Abbruch mit Hinweis")

# Stärkeanzeige: Würfel-Format allein ist kein Beweis
ok(N.estimate_bits("AAAAA-AAAAA") < 30 and N.estimate_bits(N.generate_secret(9), generated=True) > 260, "„AAAAA-AAAAA“ nicht als zufällig gewertet")
print("\nReview-Tests:", "ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
