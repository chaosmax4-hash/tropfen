"""Dateien (Tropfen 3.4): Datei-Container .trpf (Stufe 2/3, MKV/AV1-Video, leer, groß im Datenstrom), Manipulation
   (Bit, Kopf, Abschneiden, Anhängen, Blöcke vertauschen, falscher Schlüssel), Namenskollision, Abbruch ohne Reste,
   Dateityp-Erkennung, Einstellungen (nie Geheimnisse), Abbruch/Fortschritt/Speicherprüfung, Fuzzing aller Parser.
   Aufruf: python3 test_files34.py ..  [schnell]"""
import sys, os, time, json, struct, shutil, tempfile, threading
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
import numpy as np
from loadmod import load
import altdatei
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
QUICK = len(sys.argv) > 2 and sys.argv[2] == "schnell"
fails = 0
T0 = time.time()


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c: fails += 1


def err(fn, *exc):
    try:
        fn(); return None
    except exc as e:
        return e


rng = np.random.default_rng(3401)
D = tempfile.mkdtemp(prefix="tropfen34_")
M1, M2, M3, X3 = "Datei-Master-1", "Datei-Master-2", "Datei-Master-3", b"\x07" * 32


def mkv_av1(size: int) -> bytes:
    """Kleines, plausibles Matroska-Video: EBML-Kopf (webm/matroska), Tracks mit V_AV1 + A_OPUS, dann Zufallsdaten."""
    head = (b"\x1a\x45\xdf\xa3\xa3\x42\x86\x81\x01\x42\xf7\x81\x01\x42\xf2\x81\x04\x42\xf3\x81\x08\x42\x82\x88matroska"
            b"\x42\x87\x81\x04\x42\x85\x81\x02" + b"\x18\x53\x80\x67\x01\x00\x00\x00\x00\x00\x10\x00"
            b"\x16\x54\xae\x6b\x40\x30\xae\x40\x14\xd7\x81\x01\x86\x85V_AV1\xe0\x88\xb0\x82\x07\x80\xba\x82\x04\x38"
            b"\xae\x40\x10\xd7\x81\x02\x86\x86A_OPUS\xe1\x84\x9f\x81\x02")
    return head + rng.bytes(max(0, size - len(head)))


def files_equal(a, b):
    with open(a, "rb") as f, open(b, "rb") as g:
        while True:
            x, y = f.read(1 << 20), g.read(1 << 20)
            if x != y: return False
            if not x: return True


def no_temp(d):
    return not [f for f in os.listdir(d) if f.startswith(".tropfen") or f.endswith(".tmp") or "~tropfen" in f]


# ---------------------------------------------------------------- 1. Dateityp-Erkennung
video = os.path.join(D, "Urlaub 2026.mkv")
with open(video, "wb") as f: f.write(mkv_av1(5 << 20))
info = N.detect_file(video)
ok("Matroska" in info["desc"] and "AV1" in info["desc"] and "Opus" in info["desc"] and not info["compressible"],
   f"MKV mit AV1-Video und Opus-Ton erkannt: {info['desc']}")
cases = {b"\x00\x00\x00\x1cftypavif" + bytes(20): "AVIF", b"\x00\x00\x00\x18ftypisom" + bytes(8) + b"av01": "AV1",
         b"\x89PNG\r\n\x1a\n" + bytes(20): "PNG", b"%PDF-1.7\n": "PDF", b"PK\x03\x04" + bytes(26) + b"word/": "Word",
         b"\x1a\x45\xdf\xa3\x01\x42\x82\x84webmV_VP9": "VP9", "Grüße\n".encode() * 1000: "Text",
         ("ä" * 40000).encode()[:65535]: "Text"}
bad = [(want, N.detect_bytes(h)["desc"]) for h, want in cases.items() if want not in N.detect_bytes(h)["desc"]]
ok(not bad, f"Dateitypen: AVIF, MP4/AV1, PNG, PDF, Word, WebM/VP9, Text (auch mit angeschnittenem UTF-8) {bad}")

# ---------------------------------------------------------------- 2. Rundweg Stufe 2 und 3 (Video, Text, leer)
for stage in (2, 3):                                               # Stufe 2: alte Dateien (S1 + S2) – neue gehen immer durch alle drei Schichten
    dst = video + f".s{stage}.trpf"
    t = time.time()
    with altdatei.stufe(stage): r = N.encrypt_file(video, dst, M1, M2, M3, X3, file_type=info)
    enc_s = time.time() - t
    out = os.path.join(D, f"aus{stage}"); os.makedirs(out)
    t = time.time()
    r2 = N.decrypt_file(dst, out, M2, M3, X3, master1=M1)
    ok(r2["path"] == os.path.join(out, "Urlaub 2026.mkv") and files_equal(video, r2["path"]) and r2["stage"] == stage
       and not r["komprimiert"] and r["out_size"] < os.path.getsize(video) + 4096,
       f"Stufe {stage}: 5 MiB MKV/AV1 hin und zurück, Originalname, nicht komprimiert "
       f"({enc_s:.1f} s / {time.time() - t:.1f} s, +{r['out_size'] - os.path.getsize(video)} Byte)")
txt = os.path.join(D, "notizen.txt")
with open(txt, "w", encoding="utf-8") as f: f.write("Funkprotokoll – Grüße an alle. " * 30000)
r = N.encrypt_file(txt, txt + ".trpf", M1, M2, M3)
r2 = N.decrypt_file(txt + ".trpf", os.path.join(D, "aus2"), M2, M3, master1=M1)
ok(r["komprimiert"] and r["out_size"] < r["size"] / 20 and files_equal(txt, r2["path"]),
   f"Text wird komprimiert ({r['size']} → {r['out_size']} Byte) und exakt zurückgewonnen")
empty = os.path.join(D, "leer.bin"); open(empty, "wb").close()
N.encrypt_file(empty, empty + ".trpf", M1, M2, M3, X3)
r2 = N.decrypt_file(empty + ".trpf", os.path.join(D, "aus3"), M2, M3, X3, master1=M1)
ok(os.path.getsize(r2["path"]) == 0, "leere Datei (Stufe 3)")
r3 = N.decrypt_file(video + ".s2.trpf", os.path.join(D, "aus2"), M2, master1=M1)
r4 = N.decrypt_file(video + ".s2.trpf", os.path.join(D, "aus2"), M2, master1=M1)
ok(r3["path"].endswith("Urlaub 2026 (entschlüsselt).mkv") and r4["path"].endswith("Urlaub 2026 (2).mkv"),
   "vorhandene Datei wird nie überschrieben: „(entschlüsselt)“, dann „(2)“")
st = N.peek_file(video + ".s3.trpf")
ok(st["stage"] == 3 and not st["compressed"], "Kopf ohne Schlüssel lesbar: Stufe 3")

# ---------------------------------------------------------------- 3. Manipulation und falsche Schlüssel
src = video + ".s3.trpf"
blob = open(src, "rb").read()
bad_dir = os.path.join(D, "bad"); os.makedirs(bad_dir)


def tamper(data: bytes, name: str, key=(M2, M3, X3), m1=M1):
    p = os.path.join(D, name)
    with open(p, "wb") as f: f.write(data)
    e = err(lambda: N.decrypt_file(p, bad_dir, *key, master1=m1), N.DecodeError, ValueError)
    return e


hl = 12 + 48 + 56                                       # Version 2, Stufe 3: Nonce S2 + Nonce S1 + Salt/Nonce S3
cases = [("Bit im Chiffrat", blob[:hl + 5000] + bytes([blob[hl + 5000] ^ 1]) + blob[hl + 5001:]),
         ("Bit im Kopf (Nonce)", blob[:20] + bytes([blob[20] ^ 0x80]) + blob[21:]),
         ("Stufe im Kopf", blob[:5] + b"\x02" + blob[6:]),
         ("abgeschnitten (letzter Block fehlt)", blob[:len(blob) // 2]),
         ("abgeschnitten (nur HMAC fehlt)", blob[:-32]),
         ("angehängt", blob + b"x"),
         ("letztes Byte", blob[:-1] + bytes([blob[-1] ^ 1]))]
res = [(n, tamper(d, f"t{i}.trpf")) for i, (n, d) in enumerate(cases)]
ok(all(e is not None for _n, e in res), "jede Manipulation erkannt: " + "; ".join(f"{n}: {str(e)[:45]}" for n, e in res))
# Blöcke vertauschen (Stufe 2, kleine Blöcke)
old_chunk = N.resources.FILE_CHUNK
N.resources.FILE_CHUNK = 4096
small = os.path.join(D, "klein.bin")
with open(small, "wb") as f: f.write(rng.bytes(20000))
with altdatei.stufe(2): N.encrypt_file(small, small + ".trpf", M1, M2, M3)
N.resources.FILE_CHUNK = old_chunk
b2 = open(small + ".trpf", "rb").read()
recs, pos = [], 12 + 48
while True:
    n = struct.unpack(">I", b2[pos:pos + 4])[0]
    recs.append(b2[pos:pos + 4 + n]); pos += 4 + n
    if n == 0: break
swapped = b2[:60] + recs[0] + recs[2] + recs[1] + b"".join(recs[3:])
ok(tamper(swapped, "swap.trpf", (M2,)) is not None and len(recs) >= 6, f"vertauschte Blöcke erkannt ({len(recs)} Datensätze)")
e1 = tamper(blob, "w1.trpf", (M2, "falsch", X3)); e2 = tamper(blob, "w2.trpf", (M2, M3, b"\x08" * 32))
e3 = tamper(open(video + ".s2.trpf", "rb").read(), "w3.trpf", ("falsch",))
ok(all(e is not None and "Prüfung fehlgeschlagen" in str(e) for e in (e1, e2, e3)), "falscher Master S3 / Zusatzschlüssel / Master S2")
# (3.9.7) S1 zuerst: falscher Master S1 → klare Meldung; ohne Master S1 keine Verschlüsselung
e4 = tamper(blob, "w4.trpf", m1="falsch"); e5 = tamper(open(video + ".s2.trpf", "rb").read(), "w5.trpf", (M2,), m1="falsch")
ok(all(e is not None and "Prüfung fehlgeschlagen – Master S1" in str(e) for e in (e4, e5)), f"falscher Master S1 erkannt: {e4}")
for nr, m in enumerate((("", M2, M3), (M1, "", M3), (M1, M2, ""))):
    e = err(lambda: N.encrypt_file(txt, txt + ".ohne.trpf", *m), ValueError)
    ok(e is not None and f"Master S{nr + 1} fehlt" in str(e) and not os.path.exists(txt + ".ohne.trpf"),
       f"ohne Master S{nr + 1} entsteht keine Datei – nie werden still weniger Schichten benutzt")
pk = N.peek_file(video + ".s3.trpf")
ok(pk["version"] == 3 and pk["s1"] and pk["stage"] == 3, f"neue Dateien: Version 3 mit dem echten S1 ({pk})")
# Alle drei Schichten sind wirklich drauf (Teng, 23.12.: „es muss alle 3 für files genutzt werden s1 dann s2 dann s3“): Block 0 der neuen
# Datei Schicht für Schicht von Hand abnehmen – S3, dann S2, dann S1. Vorher ist nie etwas lesbar.
import hashlib
from tropfen.core import filecrypt as FC
from tropfen.core.backends import _xdec, aes256_ctr
from tropfen.core.primitives import _xor
from tropfen.core.s1daten import S1Daten
with open(txt + ".trpf", "rb") as f:
    kk = FC.read_header(f); n0 = struct.unpack(">I", f.read(4))[0]; c0 = f.read(n0)
KK, hh0, null = FC._Keys(3, M2, M3, None, kk.n2, kk.salt3, kk.n3, master1=M1, n1=kk.n1), hashlib.sha512(FC._CTX + b"/head|" + kk.head).digest()[:32], struct.pack(">Q", 0)
ad = FC._aad(hh0, 0, False)
ok(err(lambda: _xdec(c0, ad, kk.n2[:16] + null, KK.k2), Exception) is not None, "mit S2 allein geht eine neue Datei nicht auf – S3 liegt darüber")
ohne_s3 = _xdec(aes256_ctr(KK.k_aes, hashlib.sha256(kk.n3 + null).digest()[:16], c0), ad, kk.n3[:16] + null, KK.k_aead)
ohne_s3 = _xor(ohne_s3, hashlib.shake_256(KK.k_shake + kk.n3 + null).digest(len(ohne_s3)))
ohne_s2 = _xdec(ohne_s3, ad, kk.n2[:16] + null, KK.k2)
klar0 = S1Daten(KK.k1, FC._CTX + b"/S1-Daten").entschluesseln(ohne_s2[32:], null)
ok(kk.stage == 3 and ohne_s2[:32] == KK.bindung and b"notizen" not in c0 + ohne_s3 + ohne_s2 and b"notizen.txt" in klar0 and klar0 == FC._open_block(KK, kk.n2, 0, False, c0, hh0),
   "neue Datei: S3 abnehmen → S2 abnehmen → echtes S1 abnehmen → erst dann steht der Name da")
ok(not os.listdir(bad_dir) and no_temp(D), "nach Fehlern: keine (halben) Dateien, keine Temp-Reste")
ok("stage" not in __import__("inspect").signature(N.encrypt_file).parameters, "beim Schreiben gibt es keine Wahl der Stufe mehr")
e = tamper(b"PK\x03\x04" + rng.bytes(500), "nicht.trpf")
ok(e is not None and "TRPF" in str(e), "fremde Datei: „keine Tropfen-Datei“")

# ---------------------------------------------------------------- 4. Fortschritt, Abbruch, Speicherprüfung
big = os.path.join(D, "gross.bin")
size = (24 if QUICK else 96) << 20
with open(big, "wb") as f:
    blk = rng.bytes(1 << 20)
    for i in range(size >> 20): f.write(blk[i:] + blk[:i])
job = N.resources.Job(N.file_plan(3, size, "enc"), "Test")
fr = []


def watch():
    while not job.cancelled and len(fr) < 400:
        fr.append(job.snapshot()[0]); time.sleep(0.02)


th = threading.Thread(target=watch, daemon=True); th.start()
t = time.time()
with N.resources.running(job):
    r = N.encrypt_file(big, big + ".trpf", M1, M2, M3)
dt = time.time() - t
job.cancel(); th.join()
ok(r["out_size"] >= size and fr and max(fr) > 0.5 and all(b >= a - 1e-9 for a, b in zip(fr, fr[1:])),
   f"{size >> 20} MiB im Datenstrom verschlüsselt ({size / dt / 1e6:.0f} MB/s), Fortschritt steigt monoton bis {max(fr):.2f}")
job = N.resources.Job(None, "Abbruch")
outd = os.path.join(D, "abbruch"); os.makedirs(outd)


def cancel_later():                                   # abbrechen, sobald die ersten Blöcke entschlüsselt werden
    while not job.cancelled:
        if job.frac is not None and job.frac > 0.02 and "entschlüsseln" in job.text: job.cancel()
        time.sleep(0.0005)


threading.Thread(target=cancel_later, daemon=True).start()
with N.resources.running(job):
    e = err(lambda: N.decrypt_file(big + ".trpf", outd, M2, M3, master1=M1), N.Cancelled)
ok(isinstance(e, N.Cancelled) and not os.listdir(outd) and no_temp(D), "Abbruch mitten im Entschlüsseln: keine Datei, keine Reste")
orig = N.resources.available_memory
N.resources.available_memory = lambda: 100 << 20
N.clear_secret_caches()
e = err(lambda: N.kdf_root("S2", "speichertest"), MemoryError)
N.resources.available_memory = orig
ok(e is not None and "Arbeitsspeicher" in str(e), f"zu wenig Speicher: klare Meldung vor Argon2id ({str(e)[:70]}…)")
starts, lock = [], threading.Lock()
orig_a2 = N.core.kdf._argon2id if hasattr(N, "core") else None
import tropfen.core.kdf as K
real = K._argon2id
active = {"n": 0, "max": 0}


def spy(*a, **k):
    with lock:
        active["n"] += 1; active["max"] = max(active["max"], active["n"])
    try:
        return real(*a, **k)
    finally:
        with lock: active["n"] -= 1


K._argon2id = spy
N.clear_secret_caches()
ths = [threading.Thread(target=lambda i=i: N.kdf_root("S2", f"parallel{i}")) for i in range(3)]
for x in ths: x.start()
for x in ths: x.join()
K._argon2id = real
ok(active["max"] == 1, "drei Ableitungen gleichzeitig angestoßen – höchstens eine läuft (Speicher!)")
j = N.resources.Job([("a", 1.0, "A"), ("b", 3.0, "B")])
with N.resources.running(j):
    N.resources.stage("a"); time.sleep(0.05); N.resources.stage("b"); N.resources.progress(0.5)
    f, text, eta, _el = j.snapshot()
ok(abs(f - (1.0 + 1.5) / 4.0) < 0.05 and text == "B" and eta is not None, f"Plan-Fortschritt {f:.2f}, Restzeit {N.fmt_eta(eta)}")

# ---------------------------------------------------------------- 5. Einstellungen: nie Geheimnisse
cfg = os.path.join(D, "cfg", "einstellungen.json")
N.save_config({"sr": 44100, "master1": "GEHEIM", "extra3": "x", "ptt_mode": "rts", "ptt_port": "COM3", "frame_s": 8.0,
               "unbekannt": 1, "decoder": "layered", "live_fs": 48000, "bps": "falsch"}, cfg)
raw = open(cfg, encoding="utf-8").read()
c = N.load_config(cfg)
ok("GEHEIM" not in raw and "master1" not in raw and c == {"sr": 44100, "ptt_mode": "rts", "ptt_port": "COM3", "frame_s": 8.0,
                                                          "decoder": "layered", "live_fs": 48000},
   f"Einstellungen: nur Erlaubtes, keine Geheimnisse ({sorted(c)})")
with open(cfg, "w") as f: f.write("{kaputt")
ok(N.load_config(cfg) == {} and N.load_config(os.path.join(D, "gibtsnicht.json")) == {}, "kaputte/fehlende Einstellungen -> Standardwerte")

# ---------------------------------------------------------------- 6. Fuzzing aller Parser (nur saubere Fehler)
import tropfen.audio.ofdm as O
import tropfen.audio.wavio as W
trials = 300 if QUICK else 2000
surprises = []


def fuzz(name, fn, allowed):
    for i in range(trials):
        data = rng.bytes(int(rng.integers(0, 300)))
        if i % 3 == 0 and name in FUZZ_PREFIX: data = FUZZ_PREFIX[name] + data
        try:
            fn(data)
        except allowed:
            pass
        except Exception as e:
            surprises.append((name, type(e).__name__, str(e)[:60])); return


FUZZ_PREFIX = {"Sitzungspaket": b"TF\x01\x02", "Steuerrahmen": b"TC\x01", "Datei-Kopf": b"TRPF\x01\x02\x00\x00",
               "WAV": b"RIFF\x00\x00\x00\x00WAVEfmt ", "Schlüsselbund-JSON": b'{"format":'}
fuzz("Sitzungspaket", N.unpack_packet, (ValueError,))
fuzz("Steuerrahmen", N.parse_ctrl, (ValueError,))
fuzz("Kopf-Bits", lambda d: O._hdr_unpack(np.unpackbits(np.frombuffer((d + bytes(8))[:8], dtype=np.uint8))), ())
import io
fuzz("Datei-Kopf", lambda d: N.read_header(io.BytesIO(d)), (N.DecodeError,))
fuzz("Dateityp", lambda d: N.detect_bytes(d, "x"), ())
WAVP = os.path.join(D, "fuzz.wav")


def wav_try(d):
    with open(WAVP, "wb") as f: f.write(d)
    W._wav_parse(WAVP)


fuzz("WAV", wav_try, (ValueError,))
fuzz("Schlüsselbund-JSON", lambda d: N.bundle_from_json_text(d.decode("utf-8", "replace")), (ValueError,))
fuzz("Fountain-Paket", lambda d: N.FountainDecoder(4, 16, b"12345678").add(int(rng.integers(0, 50)), d), (ValueError,))
fuzz("Bericht", lambda d: N.report_rec(json.loads(json.dumps({"empf": {"pid": d[:1].hex(), "b": len(d), "ri": -1}}))), ())
for _ in range(trials // 4):                                   # gültige Steuerrahmen mit unsinnigem Inhalt
    obj = {"typ": "bericht", "empf": {k: (rng.integers(-5, 20).item() if rng.random() < 0.7 else "x")
                                       for k in ("pid", "b", "ri", "level_db")}}
    try:
        N.report_rec(N.parse_ctrl(N.make_ctrl(obj)))
    except Exception as e:
        surprises.append(("Bericht-Inhalt", type(e).__name__, str(e)[:60])); break
ok(not surprises, f"Fuzzing ({trials}× je Parser): Sitzungspaket, Steuerrahmen, OFDM-Kopf, Datei-Kopf, Dateityp, WAV, "
                  f"Schlüsselbund, Fountain, Bericht – nur saubere Fehler {surprises}")

shutil.rmtree(D, ignore_errors=True)
print(f"\n{'ALLE TESTS BESTANDEN' if not fails else f'{fails} FEHLER'}  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
