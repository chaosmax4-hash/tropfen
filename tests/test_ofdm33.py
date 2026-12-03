"""OFDM-Funkmodem (Tropfen 3.3): Rundweg aller Modi, Grenzen, WAV-Formate, Takt, Funkstrecken-Simulation,
   Kanaltest -> Empfehlung -> echte Sendungen, Einbindung in Encodieren/Laden/Decodieren und Schlüsselbund.
   Aufruf: python3 test_ofdm33.py ../Tropfen_3_3.pyw [schnell]"""
import sys, os, time, json, struct, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
import numpy as np
from loadmod import load
import funk_sim as fs_
N = load(sys.argv[1] if len(sys.argv) > 1 else __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), ".."), "NEW")
QUICK = len(sys.argv) > 2 and sys.argv[2] == "schnell"
fails = 0
T0 = time.time()


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c: fails += 1


def err_of(fn):
    try:
        fn(); return None
    except Exception as e:
        return e


rng = np.random.default_rng(33)
D = os.path.join(HERE, "_ofdm_tmp"); os.makedirs(D, exist_ok=True)

# ---------------------------------------------------------------- 1. Rundweg aller Modi
bad = []
for pid in (0, 1, 2):
    for b in N.OFDM_MODS:
        for ri in range(4):
            if QUICK and (pid, ri) not in ((0, 2), (2, 3), (1, 0)): continue
            pl = rng.bytes(int(rng.integers(1, 900)))
            r = N.ofdm_rx(N.ofdm_tx(pl, N.PTYPE_RAW, pid, b, ri, lead_s=0.1), 48000)
            if not (r["payload"] == pl and (r["pid"], r["b"], r["ri"]) == (pid, b, ri)): bad.append((pid, b, ri))
ok(not bad, f"Rundweg aller Profile × Modulationen × Coderaten (fehlerhaft: {bad})")
for n in (0, 1, 139, 140, 141, 2000):
    pl = rng.bytes(n); r = N.ofdm_rx(N.ofdm_tx(pl, N.PTYPE_TEXT, 0, 6, 2), 48000)
    if r["payload"] != pl or r["ptype"] != N.PTYPE_TEXT: bad.append(n)
ok(not bad, "Längen 0, 1, Codewortgrenzen, 2000 Byte")
ok(abs(N.ofdm_net_bps(0, 8, 3) - 13565) < 2 and abs(N.ofdm_net_bps(2, 8, 3) - 23750) < 2 and N.ofdm_net_bps(2, 6, 2) > 15000,
   f"Netto-Bitraten: P0 256-QAM 5/6 = {N.ofdm_net_bps(0, 8, 3):.0f}, P2 64-QAM 3/4 = {N.ofdm_net_bps(2, 6, 2):.0f}, "
   f"P2 256-QAM 5/6 = {N.ofdm_net_bps(2, 8, 3):.0f} bit/s")
x = N.ofdm_tx(rng.bytes(1000), N.PTYPE_RAW, 0, 8, 3)
spec = np.abs(np.fft.rfft(x)) ** 2; f = np.fft.rfftfreq(len(x), 1 / 48000)
inband = spec[(f >= 300) & (f <= 3000)].sum() / spec.sum()
ok(inband > 0.999, f"P0 bleibt im Funkband 300–3000 Hz ({inband * 100:.3f} % der Leistung)")
ok(abs(np.max(np.abs(x)) - N.OFDM_PEAK) < 1e-9 and abs(np.max(np.abs(N.ofdm_tx(b"x", 1, 0, 2, 0, level_db=-6))) - N.OFDM_PEAK / 2) < 0.01,
   "Spitzenpegel −1 dBFS bei 0 dB, halbe Amplitude bei −6 dB")

# ---------------------------------------------------------------- 2. Grenzen und Fehlerfälle
e = err_of(lambda: N.ofdm_tx(bytes(N.OFDM_MAX_PAYLOAD + 1), 1, 0, 2, 0)); ok(isinstance(e, ValueError) and "zu groß" in str(e), "zu große Nachricht abgelehnt")
e = err_of(lambda: N.ofdm_tx(b"x", 1, 2, 2, 0, fs_out=8000)); ok(isinstance(e, ValueError) and "12000" in str(e), "P2 mit sr 8000 abgelehnt")
e = err_of(lambda: N.ofdm_tx(b"x", 1, 0, 3, 0)); ok(isinstance(e, ValueError), "unbekannte Modulation abgelehnt")
e = err_of(lambda: N.ofdm_tx(b"x", 1, 0, 2, 0, lead_s=float("nan"))); ok(isinstance(e, ValueError), "Vorlauf NaN abgelehnt")
for name, y in (("Stille", np.zeros(48000)), ("Rauschen", rng.normal(0, 0.2, 96000)), ("Sinus", 0.5 * np.sin(np.arange(96000) * 0.21)),
                ("BFSK", np.frombuffer(N.binary_to_wav("01" * 3000, 48000, 1000, 750, 2500)[44:], "<i2") / 32768.0)):
    ok(isinstance(err_of(lambda: N.ofdm_rx(y, 48000)), N.OFDMNotFound), f"kein Fehlalarm: {name}")
for v in (0, 9, 15):
    bits = N._hdr_pack(0, 3, 2, 1, 1234, 0).copy()
    bits[v] ^= 1; ok(N._hdr_unpack(bits) is None, f"Kopf mit gekipptem Bit {v} abgelehnt (CRC-16)")
pl = rng.bytes(3000); x = N.ofdm_tx(pl, 1, 0, 8, 3)
y = x.copy(); n = len(y); y[n // 3: n // 3 + 30000] += rng.normal(0, 0.5, 30000)       # 0,6 s Störung mitten im Rahmen
e = err_of(lambda: N.ofdm_rx(y, 48000))
ok(isinstance(e, N.OFDMError) and "LDPC" in str(e), f"zerstörter Rahmen -> klare OFDM-Fehlermeldung ({str(e)[:70]}…)")

pl = rng.bytes(3000); x = N.ofdm_tx(pl, 1, 0, 8, 3)
y1 = x.copy(); y1[len(y1) // 3: len(y1) // 3 + 20000] += rng.normal(0, 0.4, 20000)
r = N.ofdm_rx(np.concatenate([np.zeros(24000), y1, rng.normal(0, 0.001, 30000), x]), 48000)
ok(r["payload"] == pl and r["t_start"] > len(y1) / 48000, "zweimal gesendet, erste Kopie gestört -> zweite Kopie wird genommen")

# ---------------------------------------------------------------- 3. WAV-Formate, Abtastraten, Verpolung, Takt
def wav_write(path, x, sr, fmt):
    if fmt == "pcm16": data, tag, bits = np.round(np.clip(x, -1, 1) * 32767).astype("<i2").tobytes(), 1, 16
    elif fmt == "pcm24":
        v = np.round(np.clip(x, -1, 1) * 8388607).astype("<i4"); b4 = v.view(np.uint8).reshape(-1, 4)
        data, tag, bits = b4[:, :3].tobytes(), 1, 24
    elif fmt == "pcm8": data, tag, bits = (np.round(np.clip(x, -1, 1) * 127) + 128).astype(np.uint8).tobytes(), 1, 8
    elif fmt == "f32": data, tag, bits = x.astype("<f4").tobytes(), 3, 32
    elif fmt == "stereo":
        st = np.stack([0.01 * x, x], axis=1); data, tag, bits = np.round(st * 32767).astype("<i2").tobytes(), 1, 16
        ch = 2
    ch = 2 if fmt == "stereo" else 1
    ba = ch * bits // 8
    open(path, "wb").write(b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE" + b"fmt " +
                           struct.pack("<IHHIIHH", 16, tag, ch, sr, sr * ba, ba, bits) + b"data" + struct.pack("<I", len(data)) + data)


pl = rng.bytes(1500)
for fmt, sr, pid, b, ri, pol in (("pcm16", 44100, 0, 6, 2, -1), ("pcm24", 96000, 2, 8, 3, 1), ("pcm8", 22050, 1, 4, 1, 1),
                                 ("f32", 48000, 0, 8, 2, 1), ("stereo", 48000, 2, 6, 3, -1), ("pcm16", 8000, 0, 4, 2, 1),
                                 ("pcm16", 11025, 1, 2, 0, 1), ("pcm16", 12000, 2, 4, 3, 1)):
    x = N.ofdm_tx(pl, 1, pid, b, ri, fs_out=sr)
    p = os.path.join(D, f"fmt_{fmt}_{sr}.wav"); wav_write(p, pol * x, sr, fmt)
    xn, srn = N.read_wav_np(p)
    xm, _ = N.read_wav_mono(p)
    same = np.allclose(xn, np.array(xm), atol=1e-12)
    r = N.ofdm_rx(xn, srn)
    ok(r["payload"] == pl and same, f"WAV {fmt} {sr} Hz {'verpolt ' if pol < 0 else ''}P{pid} {N.OFDM_MOD_NAMES[b]}: "
                                    f"gelesen (numpy == Standardleser: {same})")
for ppm, cut in ((-450, False), (300, False), (180, True), (-250, True), (37, True), (-120, 0.02)):
    pl = rng.bytes(4000); x = N.ofdm_tx(pl, 1, 2, 6, 2)
    y = fs_.soundcard(x, 48000, ppm, -70, rng)
    if cut:           # Aufnahme endet direkt nach den Daten (Postambel fehlt) bzw. 20 ms vor deren Ende
        y = y[: len(y) - int(round((0.05 + 0.03 + 432 / 12000 + (cut if cut is not True else 0)) * 48000 * (1 + ppm * 1e-6)))]
    r = err_of(lambda: N.ofdm_rx(y, 48000)) or N.ofdm_rx(y, 48000)
    good = isinstance(r, dict) and r["payload"] == pl
    ok(good, f"Takt {ppm:+d} ppm {('OHNE Postambel' + (', letztes Symbol angeschnitten' if cut is not True else '')) if cut else 'mit Postambel'}: "
             + (f"geschätzt {r['sco_ppm']:+.1f} ppm" if good else str(r)[:80]))

pl = rng.bytes(4000); x = N.ofdm_tx(pl, 1, 0, 6, 2)
e = err_of(lambda: N.ofdm_rx(x[: len(x) // 2], 48000))
ok(isinstance(e, N.OFDMError) and "endet mitten im Rahmen" in str(e), "halbe Aufnahme -> „Aufnahme endet mitten im Rahmen“")

# ---------------------------------------------------------------- 4. Funkstrecken (feste Einstellungen)
CH = [
    ("Walkie-Talkie NFM, CNR 25 dB", lambda x, s: fs_.fm_channel(x, 48000, 25, rng=np.random.default_rng(s)), 0, 6, 2),
    ("Walkie-Talkie NFM, CNR 30 dB, 256-QAM", lambda x, s: fs_.fm_channel(x, 48000, 30, rng=np.random.default_rng(s)), 0, 8, 3),
    ("Walkie-Talkie NFM, CNR 12 dB, QPSK", lambda x, s: fs_.fm_channel(x, 48000, 12, rng=np.random.default_rng(s)), 0, 2, 1),
    ("NFM übersteuert (Begrenzer 3×)", lambda x, s: fs_.fm_channel(x, 48000, 30, drive=3.0, rng=np.random.default_rng(s)), 0, 4, 2),
    ("Datenbuchse breites FM, CNR 30 dB, ≥ 15 kbit/s", lambda x, s: fs_.wfm_dataport(x, 48000, 30, rng=np.random.default_rng(s)), 2, 6, 2),
    ("Datenbuchse breites FM, CNR 40 dB, 23,8 kbit/s", lambda x, s: fs_.wfm_dataport(x, 48000, 40, rng=np.random.default_rng(s)), 2, 8, 3),
    ("AM 3 kHz, CNR 30 dB", lambda x, s: fs_.am_channel(x, 48000, 30, rng=np.random.default_rng(s)), 0, 6, 2),
    ("AM 5 kHz, Fading 3 dB, CNR 35 dB", lambda x, s: fs_.am_channel(x, 48000, 35, a_hi=5000, fade_db=3, rng=np.random.default_rng(s)), 2, 6, 2),
]
for name, ch, pid, b, ri in CH:
    good = 0; trials = 2 if QUICK else 4
    for t in range(trials):
        pl = rng.bytes(2500)
        y = fs_.soundcard(ch(N.ofdm_tx(pl, 1, pid, b, ri), 7 + t), 48000, 60 * (t - 1), -75, rng)
        try: good += N.ofdm_rx(y, 48000)["payload"] == pl
        except ValueError: pass
    ok(good == trials, f"{name}: P{pid} {N.OFDM_MOD_NAMES[b]} {N.OFDM_RATE_NAMES[ri]} "
                       f"({N.ofdm_net_bps(pid, b, ri) / 1000:.1f} kbit/s) {good}/{trials} fehlerfrei")

# ---------------------------------------------------------------- 5. Kanaltest -> Empfehlung -> echte Sendungen
test = N.ofdm_test_tx(48000, 0.5)
ok(14 < len(test) / 48000 < 17.5, f"Kanaltest-WAV dauert {len(test) / 48000:.1f} s")
meas = N.ofdm_test_rx(test, 48000); rec = N.ofdm_recommend(meas)
ok(len(meas["frames"]) == 10 and len(rec["rows"]) == 9 and rec["best"]["pid"] == 2 and rec["best"]["b"] == 10
   and rec["best"]["ri"] == 3 and rec["fluct"] < 0.3, f"Kanaltest direkt (Kabel): alle 10 Rahmen, Empfehlung P2 1024-QAM 5/6 = "
   f"29,7 kbit/s, Schwankung {rec['fluct']:.1f} dB")
notes = N.ofdm_test_notes(meas, rec)
ok(any("erreichbar" in n and "NICHT" not in n for n in notes), "Hinweis: 15 kbit/s erreichbar")
VAL = [
    ("Walkie-Talkie CNR 20", lambda x, s: fs_.fm_channel(x, 48000, 20, drive=1.0, absolute=True, rng=np.random.default_rng(s))),
    ("Walkie-Talkie CNR 30", lambda x, s: fs_.fm_channel(x, 48000, 30, drive=1.0, absolute=True, rng=np.random.default_rng(s))),
    ("Walkie-Talkie übersteuert", lambda x, s: fs_.fm_channel(x, 48000, 30, drive=4.0, absolute=True, rng=np.random.default_rng(s))),
    ("Datenbuchse CNR 32", lambda x, s: fs_.wfm_dataport(x, 48000, 32, rng=np.random.default_rng(s))),
    ("AM 3 kHz CNR 30", lambda x, s: fs_.am_channel(x, 48000, 30, absolute=True, rng=np.random.default_rng(s))),
]
VAL.append(("AM 3 kHz CNR 40, Fading 4 dB", lambda x, s: fs_.am_channel(x, 48000, 40, absolute=True, fade_db=4,
                                                                     fade_phase=(s * 2.3) % 6.28, rng=np.random.default_rng(s))))
if QUICK: VAL = VAL[1:2]
for name, ch in VAL:
    meas = N.ofdm_test_rx(fs_.soundcard(ch(test, 1), 48000, 50, -75), 48000)
    rec = N.ofdm_recommend(meas); bst = rec["best"]
    good = 0; trials = 2 if QUICK else 4
    for t in range(trials):
        pl = rng.bytes(2000)
        x = N.ofdm_tx(pl, 1, bst["pid"], bst["b"], bst["ri"], level_db=bst["level_db"])
        try: good += N.ofdm_rx(fs_.soundcard(ch(x, 100 + t), 48000, 50, -75), 48000)["payload"] == pl
        except ValueError: pass
    ok(good == trials, f"Kanaltest {name}: Empfehlung P{bst['pid']} {N.fmt_level(bst['level_db'])} "
                       f"{N.OFDM_MOD_NAMES[bst['b']]} {N.OFDM_RATE_NAMES[bst['ri']]} ({bst['kbps']:.1f} kbit/s, Schwankung "
                       f"{rec['fluct']:.1f} dB) -> {good}/{trials} fehlerfrei")
    if "Fading" in name: ok(rec["fluct"] >= 1.5, f"Fading erkannt: {rec['fluct']:.1f} dB Schwankungsreserve")
    elif "Walkie" in name: ok(rec["fluct"] < 1.0, f"ruhiger Kanal: Schwankung nur {rec['fluct']:.1f} dB")
meas = N.ofdm_test_rx(fs_.fm_channel(test, 48000, 25, drive=1.0, absolute=True, rng=np.random.default_rng(4)), 48000)
ok(all(i in meas["frames"] for i in range(6)), "Kanaltest über Walkie-Talkie: P0/P1-Rahmen alle gelesen")
meas = N.ofdm_test_rx(test[: len(test) // 2], 48000)
ok(0 < len(meas["frames"]) < 10 and any("Nicht lesbar" in n for n in N.ofdm_test_notes(meas, N.ofdm_recommend(meas))),
   "abgeschnittene Kanaltest-Aufnahme: gelesene Rahmen ausgewertet, fehlende genannt")
loud = np.clip(test * 1.6, -1, 1)
ok(N.ofdm_test_rx(loud, 48000)["clipped"] > 1e-4, "übersteuerte Aufnahme wird erkannt")
ok(isinstance(err_of(lambda: N.ofdm_test_rx(rng.normal(0, 0.1, 48000 * 3), 48000)), ValueError), "Rauschen statt Kanaltest -> Meldung")
# Transinformation: monoton, Grenzen
ok(all(np.all(np.diff(N._mi_table(b)[1]) >= -1e-9) for b in N.OFDM_MODS) and abs(N.bicm_mi(2, 40) - 1) < 1e-6
   and N.bicm_mi(8, -10) < 0.05, "BICM-Transinformation monoton, 0 … 1")
ok(all(N.OFDM_REQ_SNR[b][i] < N.OFDM_REQ_SNR[b][i + 1] for b in N.OFDM_MODS for i in range(3)), "Schwellen steigen mit der Coderate")

# ---------------------------------------------------------------- 6. Einbindung: Encodieren -> WAV -> Laden -> Decodieren
base = dict(in_fmt="auto", master1="M1", master2="M2", master3="M3", extra3=None, cal_active=False, cal_ts=None,
            inv=False, rev=False, out_fmt="wav", sr=48000, bps=1000, f0=750.0, f1=2500.0, audio_mode="ofdm",
            ofdm=dict(pid=0, b=6, ri=2, level_db=-3.0, lead_s=0.4))
MSG = "Funkspruch über OFDM: Ölkanne, 256-QAM, 😀 – Stufe {}"
for u in (1, 2, 3):
    p = dict(base, raw=MSG.format(u), until=u)
    res = N.encode_job(p)
    wp = os.path.join(D, f"msg{u}.wav"); open(wp, "wb").write(res["wav"])
    kind, r = N.load_audio_message(wp, True, 1000, 750.0, 2500.0)
    text = N.b32_qwertz_encode(r["payload"]) if r["ptype"] == N.PTYPE_RAW else r["payload"].decode()
    dec = N.decode_job(dict(p, raw=text, until=max(u, 1), out_fmt="text"))
    ok(kind == "ofdm" and text == res["code"] and dec["plain"] == MSG.format(u) and res["wav_info"]["seconds"] < 5,
       f"Stufe {u}: Encodieren -> OFDM-WAV ({res['wav_info']['seconds']:.1f} s) -> Laden -> Decodieren")
p = dict(base, raw="über Funk", until=3, ofdm=dict(pid=0, b=8, ri=3, level_db=0.0, lead_s=0.5))
res = N.encode_job(p); y = fs_.fm_channel(np.frombuffer(res["wav"][44:], "<i2") / 32768.0, 48000, 32, rng=rng)
wp = os.path.join(D, "funk.wav"); wav_write(wp, y, 48000, "pcm16")
kind, r = N.load_audio_message(wp, True, 1000, 750.0, 2500.0)
ok(kind == "ofdm" and N.decode_job(dict(p, raw=N.b32_qwertz_encode(r["payload"]), out_fmt="text"))["plain"] == "über Funk",
   f"Stufe 3 über simuliertes Walkie-Talkie (256-QAM 5/6): {N.ofdm_info_text(r)}")
pb = dict(base, raw="BFSK bleibt", until=2, audio_mode="bfsk")
res = N.encode_job(pb); wp = os.path.join(D, "bfsk.wav"); open(wp, "wb").write(res["wav"])
kind, val = N.load_audio_message(wp, True, 1000, 750.0, 2500.0)
ok(kind == "bfsk" and N.decode_job(dict(pb, raw=val[0][0][1], wav_cands=val[0], wav_report=val[2], out_fmt="text"))["plain"] == "BFSK bleibt",
   "BFSK-WAV wird weiterhin als BFSK gelesen und decodiert")
wp = os.path.join(D, "kanaltest.wav"); wav_write(wp, test, 48000, "pcm16")
kind, val = N.load_audio_message(wp, True, 1000, 750.0, 2500.0)
ok(kind == "test" and len(val["frames"]) == 10, "Kanaltest-WAV über „Laden…“ wird als Kanaltest erkannt")
e = err_of(lambda: N.check_ofdm_settings(8000, dict(N.OFDM_DEFAULT, pid=2))); ok(isinstance(e, ValueError) and "12000" in str(e), "GUI-Prüfung: P2 braucht sr ≥ 12000")
big = N.encode_job(dict(base, raw="x" * 10000, until=2, ofdm=dict(pid=0, b=4, ri=1, level_db=0.0, lead_s=0.5)))
ok(big["wav_info"]["seconds"] > 60 and "TOT" in N.ofdm_wav_text(big["wav_info"]), f"lange Sendung ({big['wav_info']['seconds']:.0f} s) -> Warnung Sendezeitbegrenzung")

# ---------------------------------------------------------------- 7. Schlüsselbund über OFDM, Audio-Felder, Abwärtskompatibilität
o = dict(pid=1, b=4, ri=1, level_db=-6.0, lead_s=1.5)
bund = N.bundle_make("A", "B", "C", "ÖLLERS55", cal_active=True, cal_date="2026-10-31",
                     audio=N.bundle_audio_json(48000, 1000, 750.0, 2500.0, "ofdm", o))
wp = os.path.join(D, "bund.wav"); open(wp, "wb").write(N.bundle_to_ofdm_wav(bund, 48000, o))
d, warn, how = N.bundle_load(wp, 1000, 750.0, 2500.0)
ok(d["s3_master"] == "C" and d["extra_text"] == "ÖLLERS55" and warn is None and d["audio"]["verfahren"] == "ofdm"
   and d["audio"]["ofdm"] == o and "OFDM" in how and "QPSK 1/2" in how, f"Schlüsselbund als OFDM-WAV: {how}")
jp = os.path.join(D, "bund.json"); open(jp, "w", encoding="utf-8").write(N.bundle_to_json(bund))
d, warn, _ = N.bundle_load(jp, 1000, 750.0, 2500.0); ok(d["audio"]["ofdm"] == o and warn is None, "Schlüsselbund JSON mit OFDM-Einstellungen")
obj = json.loads(N.bundle_to_json(bund))
for bad_o, what in (({"profil": 5}, "Profil 5"), (dict(obj["audio"]["ofdm"], modulation="4096-QAM"), "4096-QAM"),
                    (dict(obj["audio"]["ofdm"], profil=1.0), "Profil als Kommazahl"), (dict(obj["audio"]["ofdm"], modulation=[]), "Liste"),
                    (dict(obj["audio"]["ofdm"], pegel_db=3), "Pegel +3 dB"), (dict(obj["audio"]["ofdm"], vorlauf_s=True), "Vorlauf true")):
    o2 = json.loads(json.dumps(obj)); o2["audio"]["ofdm"] = bad_o
    e = err_of(lambda: N.bundle_parse(o2)); ok(isinstance(e, ValueError) and "audio.ofdm" in str(e), f"ungültiges audio.ofdm ({what}) abgelehnt")
o2 = json.loads(json.dumps(obj)); o2["audio"]["verfahren"] = "psk31"
ok(isinstance(err_of(lambda: N.bundle_parse(o2)), ValueError), "unbekanntes audio.verfahren abgelehnt")
V32 = load(os.path.join(HERE, "ref", "Tropfen_3_2.pyw"), "V32")
d32, w32 = V32.bundle_from_json_text(N.bundle_to_json(bund))
ok(d32["s3_master"] == "C" and w32 is None and d32["audio"]["sr"] == 48000, "Tropfen 3.2 liest einen 3.3-Bund mit OFDM-Feldern (ohne Warnung)")
b32 = V32.bundle_make("A", "B", "C", "x", audio={"sr": 44100, "bps": 1200, "f0": 1200.0, "f1": 2400.0})
d, w = N.bundle_from_json_text(V32.bundle_to_json(b32))
ok(d["audio"]["verfahren"] == "bfsk" and d["audio"]["ofdm"] is None and w is None, "3.2-Bund in 3.3: Verfahren BFSK, keine OFDM-Felder")
wp2 = os.path.join(D, "msg_as_bund.wav"); open(wp2, "wb").write(N.encode_job(dict(base, raw="kein Bund", until=2))["wav"])
e = err_of(lambda: N.bundle_load(wp2, 1000, 750.0, 2500.0)); ok(isinstance(e, ValueError) and "keinen Schlüsselbund" in str(e), "Nachrichten-WAV als Bund geladen -> klare Meldung")
kind, r = N.load_audio_message(wp, True, 1000, 750.0, 2500.0)
ok(kind == "ofdm" and r["ptype"] == N.PTYPE_BUNDLE, "Schlüsselbund-WAV über „Laden…“ wird als Bund erkannt")

# ---------------------------------------------------------------- 8. ohne numpy
N.deps.HAS_NP = False
try:
    e = err_of(lambda: N.ofdm_tx(b"x", 1, 0, 2, 0)); ok(isinstance(e, RuntimeError) and "pip install numpy" in str(e), "ohne numpy: OFDM meldet „pip install numpy“")
    kind, val = N.load_audio_message(os.path.join(D, "bfsk.wav"), True, 1000, 750.0, 2500.0)
    ok(kind == "bfsk", "ohne numpy: BFSK-WAV lädt weiter")
    hints = dec_hints = 0
    for u in (1, 2, 3):
        kind, val = N.load_audio_message(os.path.join(D, f"msg{u}.wav"), True, 1000, 750.0, 2500.0)
        hints += kind == "bfsk" and "numpy" in val[1]
        e = err_of(lambda: N.decode_job(dict(base, raw=val[0][0][1], until=u, wav_cands=val[0], wav_report=val[2], out_fmt="text")))
        dec_hints += isinstance(e, ValueError) and "numpy" in str(e)
    ok(hints == 3, f"ohne numpy: OFDM-WAV -> Hinweis auf numpy beim Laden ({hints}/3)")
    ok(dec_hints == 3, f"ohne numpy: Decodieren nennt numpy als mögliche Ursache ({dec_hints}/3)")
    e = err_of(lambda: N.check_ofdm_settings(48000, N.OFDM_DEFAULT)); ok(isinstance(e, ValueError) and "numpy" in str(e), "ohne numpy: Encodieren mit OFDM wird vorab abgelehnt")
    ok(abs(N.ofdm_net_bps(0, 6, 2) - 9156.25) < 0.01, "ohne numpy: Bitratenanzeige funktioniert (9,2 kbit/s)")
finally:
    N.deps.HAS_NP = True

# ---------------------------------------------------------------- 9. große Nachricht
if not QUICK:
    pl = rng.bytes(200_000); t = time.time()
    x = N.ofdm_tx(pl, 1, 2, 8, 3); r = N.ofdm_rx(fs_.soundcard(x, 48000, -120, -70, rng), 48000)
    ok(r["payload"] == pl, f"200 KB über P2 256-QAM 5/6: {len(x) / 48000:.0f} s Audio, Senden+Empfangen in {time.time() - t:.1f} s")

for f_ in os.listdir(D):
    os.remove(os.path.join(D, f_))
os.rmdir(D)
print("\nOFDM:", "ALLE OK" if not fails else f"{fails} FEHLER", f"({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
