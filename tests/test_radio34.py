"""Funk (Tropfen 3.4): Fountain-Code, Sitzungen (viele Rahmen, mehrere WAVs, verlorene Rahmen, Nachschub, über
   mehrere Ladevorgänge), Steuer-/Berichtsrahmen, Zweiwege-Kanaltest (Antwort-WAV mit Bericht + Gegentest),
   Spitzenbegrenzung (Varianten, Kalibrierung, Leistungsvorteil nur bei rauschbegrenzter Strecke), LDPC-Decoder
   (genau/schnell gleichwertig, schneller), Datei per Funk, Kommandozeile.
   Aufruf: python3 test_radio34.py ..  [schnell]"""
import sys, os, time, shutil, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
import numpy as np
from loadmod import load
import funk_sim as fs_
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."))
N = load(ROOT, "NEW")
QUICK = len(sys.argv) > 2 and sys.argv[2] == "schnell"
fails = 0
T0 = time.time()


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c: fails += 1


rng = np.random.default_rng(3402)
D = tempfile.mkdtemp(prefix="tropfen34r_")
FS = 48000

# ---------------------------------------------------------------- 1. Fountain-Code
bad, extra = 0, []
for t in range(60 if QUICK else 300):
    K = int(rng.integers(1, 60)); T = int(rng.integers(1, 200)); sid = rng.bytes(8)
    src = rng.integers(0, 256, (K, T)).astype(np.uint8)
    dec = N.FountainDecoder(K, T, sid)
    esis = list(rng.permutation(K + 3 * K + 5))
    lost = set(rng.choice(K, size=int(rng.integers(0, K + 1)), replace=False).tolist())
    n = 0
    for e in esis:
        if e in lost: continue
        n += 1
        if dec.add(int(e), N.encode_symbol(src, sid, int(e))): break
    if dec.result != src.tobytes(): bad += 1
    extra.append(n - K)
ok(bad == 0, f"Fountain: {len(extra)} Zufallsversuche, beliebige Pakete verloren – alles zurück ({bad} Fehler)")
ok(np.mean(extra) < 0.1 and max(extra) <= 2, f"Fountain: im Mittel {np.mean(extra):.3f} Pakete mehr als K nötig (max {max(extra)})")
d = N.FountainDecoder(3, 4, b"abcdefgh")
e = None
try:
    d.add(0, b"12345")
except ValueError as ex:
    e = ex
ok(e is not None and d.add(0, b"1234") is False and d.add(0, b"1234") is False and d.have == 1,
   "Fountain: falsche Paketlänge abgelehnt, Doppelte schaden nicht")

# ---------------------------------------------------------------- 2. Sitzungen: viele Rahmen, mehrere WAVs, Verluste, Nachschub
o = dict(N.OFDM_DEFAULT, pid=0, b=6, ri=2, lead_s=0.3, frame_s=5.0, max_wav_s=20.0, extra_pct=10.0)
payload = rng.bytes(40000)
sigs, info, sess = N.message_signals(payload, N.ITYPE_RAW, FS, o)
ok(sess is not None and info["parts"] >= 3 and max(info["part_seconds"]) <= 20.0 and info["K"] >= 4,
   f"40 KB als Sitzung: {info['K']} Pakete + Zusatz, {info['parts']} WAVs je ≤ 20 s ({[round(x, 1) for x in info['part_seconds']]})")
paths = N.wav_names(os.path.join(D, "sitzung.wav"), len(sigs))
for p_, x in zip(paths, sigs):
    with open(p_, "wb") as f: f.write(N.to_wav_bytes(x, FS))
col = N.SessionCollector()
r = N.load_recordings(paths[1:], col)                                # erste WAV fehlt
first_ok = not r["sessions"] and r["partial"] and "es fehlen noch" in r["partial"][0]
missing = next(iter(col.sessions.values()))["dec"].missing()
more, minfo = N.more_signals(sess, missing + 1, FS, o)
mp = N.wav_names(os.path.join(D, "nachschub.wav"), len(more))
for p_, x in zip(mp, more):
    with open(p_, "wb") as f: f.write(N.to_wav_bytes(x, FS))
r2 = N.load_recordings(mp, col)
ok(first_ok and r2["sessions"] and r2["sessions"][0]["payload"] == payload,
   f"erste WAV verloren -> „es fehlen {missing}“ -> Nachschub ({minfo['packets']} neue Pakete) -> vollständig")
# ein Rahmen mitten in einer Aufnahme zerstört
y = sigs[0].copy()
heads = N.ofdm_scan(y, FS)                                           # genau EINEN Rahmen (den zweiten) zerstören
a_, b_ = int((heads[1]["t_start"] + 0.5) * FS), int((heads[1]["t_end"] - 0.5) * FS)
y[a_:b_] = rng.normal(0, 0.5, b_ - a_)
col2 = N.SessionCollector()
yp = os.path.join(D, "kaputt.wav")
with open(yp, "wb") as f: f.write(N.to_wav_bytes(np.clip(y, -1, 1), FS))
r3 = N.load_recordings([yp] + paths[1:], col2)
ok(r3["sessions"] and r3["sessions"][0]["payload"] == payload and r3["errors"],
   f"zerstörter Rahmen: Fehler gemeldet ({len(r3['errors'])}), Zusatzpakete ersetzen ihn – vollständig")
# Rauschen über die ganze Strecke (NFM) mit Taktabweichung
rec = np.concatenate([fs_.soundcard(fs_.fm_channel(x, FS, 28, rng=np.random.default_rng(5 + i)), FS, ppm=80) for i, x in enumerate(sigs)])
recp = os.path.join(D, "funk.wav")
with open(recp, "wb") as f: f.write(N.to_wav_bytes(rec * 0.8, FS))
r4 = N.load_recordings([recp], N.SessionCollector(), "layered")
ok(r4["sessions"] and r4["sessions"][0]["payload"] == payload,
   "alle WAVs in EINER Aufnahme über Walkie-Talkie-FM (+80 ppm), schneller Decoder: vollständig")
small, _i, s0 = N.message_signals(b"kurz", N.ITYPE_TEXT, FS, o)
ok(s0 is None and len(small) == 1 and N.ofdm_rx(small[0], FS)["ptype"] == N.PTYPE_TEXT,
   "kurze Nachricht = EIN Rahmen wie in 3.3 (kompatibel)")
fsig, finfo, fsess = N.message_signals(b"x" * 300, N.ITYPE_FILE, FS, o)
ok(fsess is not None, "Dateien immer als Sitzung (Inhaltstyp „Datei“)")
e = None
try:
    N.OutSession(bytes(N.resources.MAX_SESSION_BYTES + 1), N.ITYPE_RAW, 0, 6, 2)
except ValueError as ex:
    e = ex
ok(e is not None and "zu groß" in str(e), "Sitzung über 4 MiB abgelehnt")
pk = N.pack_packet(1, b"s" * 8, 100, 2, 50, 0, b"d" * 50)
c3 = N.SessionCollector(); c3.add(pk)
e = None
try:
    c3.add(N.pack_packet(1, b"s" * 8, 99, 2, 50, 1, b"d" * 50))
except ValueError as ex:
    e = ex
ok(e is not None, "widersprüchliche Pakete derselben Sitzung abgelehnt")

# ---------------------------------------------------------------- 3. Zweiwege-Kanaltest
test = N.ofdm_test_tx(FS, 0.5)
chan_ab = lambda x, s: fs_.fm_channel(x, FS, 22, absolute=True, rng=np.random.default_rng(s))
meas = N.ofdm_test_rx(chan_ab(test, 1), FS)
rec_ab = N.ofdm_recommend(meas)
wav, rep, secs = N.test_reply_wav(meas, 2.0, FS, 0.5, True)
rp = os.path.join(D, "antwort.wav")
with open(rp, "wb") as f: f.write(wav)
back = fs_.am_channel(N.read_wav_np(rp)[0], FS, 35, absolute=True, rng=np.random.default_rng(9))
bp = os.path.join(D, "antwort_empfangen.wav")
with open(bp, "wb") as f: f.write(N.to_wav_bytes(back, FS))
r5 = N.load_recordings([bp], N.SessionCollector())
got = N.report_rec(r5["reports"][0][1]) if r5["reports"] else None
ok(got is not None and (got["pid"], got["b"], got["ri"]) == (rec_ab["best"]["pid"], rec_ab["best"]["b"], rec_ab["best"]["ri"])
   and r5["tests"] and len(r5["tests"][0][1]["frames"]) >= 9,
   f"Antwort-WAV ({secs:.1f} s): Bericht für A→B kommt bei A an ({N.report_text(r5['reports'][0][1])[40:120]}…) "
   f"+ Gegentest B→A messbar ({len(r5['tests'][0][1]['frames'])} Rahmen)")
wav2, rep2, secs2 = N.test_reply_wav(meas, 2.0, FS, 0.5, False)
ok(secs2 < 3.0, f"nur Ergebnis: {secs2:.1f} s")

# ---------------------------------------------------------------- 4. Spitzenbegrenzung und Empfehlung
x1 = N.ofdm_tx(rng.bytes(2000), 1, 0, 2, 0, fs_out=FS, lead_s=0.0)
x2 = N.ofdm_tx(rng.bytes(2000), 1, 0, 2, 0, fs_out=FS, lead_s=0.0, spitze="sauber")
p1, p2 = (20 * np.log10(np.max(np.abs(x)) / np.sqrt(np.mean(x[np.abs(x) > 1e-4] ** 2))) for x in (x1, x2))
ok(p2 - p1 > 1.0 and np.max(np.abs(x1)) <= N.OFDM_PEAK + 1e-9, f"QPSK „leistung“ {p1:.1f} dB vs „sauber“ {p2:.1f} dB Spitze/Effektivwert")
spec = np.abs(np.fft.rfft(x1)) ** 2; f_ = np.fft.rfftfreq(len(x1), 1 / FS)
ok(spec[(f_ >= 300) & (f_ <= 3000)].sum() / spec.sum() > 0.999, "trotz stärkerer Begrenzung bleibt das Signal im Funkband")
ok(all(N.OFDM_REQ_SNR[b][i] < N.OFDM_REQ_SNR[b][i + 1] for b in N.OFDM_MODS for i in range(3)) and
   all(N.OFDM_CLIP_FLOOR[b][i] <= N.OFDM_CLIP_FLOOR[b][i + 1] for b in N.OFDM_MODS for i in range(3)),
   "Kalibrierung: Schwellen steigen mit der Rate, Begrenzung wird mit der Rate vorsichtiger")
# rauschbegrenzt (absolutes Rauschen) vs. verzerrungsbegrenzt (Rauschen proportional zum Signal)
absn = N.ofdm_test_rx(test + np.random.default_rng(1).normal(0, 0.12, len(test)), FS)     # absolutes Rauschen
reln = {"frames": {}, "clipped": 0.0, "fs": FS}
segs = []
for t_ in range(10):
    seg = N.ofdm_test_tx(FS, 0.3, tids=[t_])
    segs.append(fs_.awgn(seg, 16, 406, 4750, FS, np.random.default_rng(10 + t_)))
for t_, sg in enumerate(segs):
    try: reln["frames"].update(N.ofdm_test_rx(sg, FS)["frames"])
    except ValueError: pass
s_abs, s_rel = N.noise_slope(absn, 0), N.noise_slope(reln, 0)
ra, rr = N.ofdm_recommend(absn), N.ofdm_recommend(reln)
ok(s_abs > 0.8 and s_rel < 0.2 and ra["best"]["gain"] > 0 and rr["best"]["gain"] == 0,
   f"Leistungsvorteil nur bei rauschbegrenzter Strecke (Steigung {s_abs:.2f} -> +{ra['best']['gain']:.1f} dB; "
   f"Steigung {s_rel:.2f} -> +{rr['best']['gain']:.1f} dB)")
NT = 3 if QUICK else 6
okc = 0
best = ra["best"]
for t_ in range(NT):
    pl = rng.bytes(1500)
    y = N.ofdm_tx(pl, 1, best["pid"], best["b"], best["ri"], fs_out=FS, level_db=best["level_db"], spitze=best["spitze"])
    y = y + np.random.default_rng(100 + t_).normal(0, 0.12, len(y))
    try: okc += N.ofdm_rx(y, FS)["payload"] == pl
    except ValueError: pass
ok(okc == NT, f"Empfehlung mit Leistungsvorteil hält ({N.OFDM_MOD_NAMES[best['b']]} {N.OFDM_RATE_NAMES[best['ri']]}, "
              f"„{best['spitze']}“, +{best['gain']:.1f} dB): {okc}/{NT}")
rep3 = N.report_from(absn, ra)
rr3 = N.report_rec(N.parse_ctrl(N.make_ctrl(rep3)))
ok(rr3["spitze"] == ra["best"]["spitze"], "Bericht überträgt auch die Spitzenbegrenzung")

# ---------------------------------------------------------------- 5. LDPC-Decoder
code = N.ldpc_code(N.LDPC_N, N.LDPC_N * 3 // 4)
info = rng.integers(0, 2, (96, N.LDPC_N * 3 // 4)).astype(np.uint8)
cw = code.encode(info)
res = {}
for sn in (4.2, 4.6, 5.0):                                     # Rate 3/4, BPSK-LLRs knapp über der Schwelle
    sig = 10 ** (-sn / 20)
    llr = (1 - 2.0 * cw) * 2.0 / sig ** 2 + rng.normal(0, 2.0 / sig, cw.shape)
    for m in ("sp", "layered"):
        falsch = lambda hard: int(np.sum(np.any(hard[:, :info.shape[1]] != info, axis=1)))
        t = time.process_time(); hard, okk, _p = code.decode(llr, method=m); dt = time.process_time() - t
        # Wie weit kommt es mit 10 Durchläufen? Das ist auf jedem Rechner gleich – die Rechenzeit schwankt, wenn daneben etwas läuft
        res[(sn, m)] = (falsch(hard), dt, falsch(code.decode(llr, iters=10, method=m)[0]))
ok(all(res[(sn, "layered")][0] <= res[(sn, "sp")][0] + 1 for sn in (4.2, 4.6, 5.0)),
   "LDPC „schnell“ mindestens so gut wie „genau“: " + ", ".join(f"{sn} dB: {res[(sn, 'sp')][0]}/{res[(sn, 'layered')][0]} Fehler"
                                                              for sn in (4.2, 4.6, 5.0)))
sp_t = sum(res[(sn, "sp")][1] for sn in (4.2, 4.6, 5.0)); la_t = sum(res[(sn, "layered")][1] for sn in (4.2, 4.6, 5.0))
sp_n, la_n = (sum(res[(sn, m)][2] for sn in (4.2, 4.6, 5.0)) for m in ("sp", "layered"))
ok(sp_n >= 20 and la_n <= 0.6 * sp_n, "LDPC „schnell“ braucht viel weniger Durchläufe – nach 10 noch falsch (genau/schnell): " + ", ".join(f"{sn} dB: {res[(sn, 'sp')][2]}/{res[(sn, 'layered')][2]} Fehler" for sn in (4.2, 4.6, 5.0))
   + f" (Rechenzeit hier: {sp_t:.2f} s -> {la_t:.2f} s)")

# ---------------------------------------------------------------- 6. Datei per Funk
src = os.path.join(D, "bild.jpg")
with open(src, "wb") as f: f.write(b"\xff\xd8\xff\xe0" + rng.bytes(30000))
data, finfo2 = N.file_radio_payload(src, 3, "m2", "m3", b"z" * 8, master1="m1")
fs3, _wi, _s = N.message_signals(data, N.ITYPE_FILE, FS, dict(o, max_wav_s=0.0))
fp = os.path.join(D, "datei_funk.wav")
with open(fp, "wb") as f: f.write(N.to_wav_bytes(fs3[0], FS))
r6 = N.load_recordings([fp], N.SessionCollector())
outd = os.path.join(D, "empfang"); os.makedirs(outd)
got = N.save_received_file(r6["sessions"][0]["payload"], outd, "m2", "m3", b"z" * 8, master1="m1")
ok(r6["sessions"][0]["itype"] == N.ITYPE_FILE and open(got["path"], "rb").read() == open(src, "rb").read()
   and os.path.basename(got["path"]) == "bild.jpg" and "JPEG" in finfo2["kind"]["desc"],
   "Datei per Funk (Stufe 3): Sitzung -> entschlüsselt mit Originalnamen, Typ JPEG erkannt")

# ---------------------------------------------------------------- 7. Kommandozeile
def cli(*args, stdin=None):
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([p for p in sys.path if "stubs_nacl" in p] + [os.environ.get("PYTHONPATH", "")]))
    pr = subprocess.run([sys.executable, os.path.join(ROOT, "Tropfen.pyw"), *args], capture_output=True, text=True,
                        input=stdin, cwd=D, env=env, timeout=600)
    return pr.returncode, pr.stdout, pr.stderr


rc, out, err = cli("bund-erzeugen", "--ausgabe", "b.json")
ok(rc == 0 and os.path.exists(os.path.join(D, "b.json")), "CLI: bund-erzeugen")
rc, out, err = cli("verschluesseln", "--stufe", "3", "--text", "Grüße per CLI", "--bund", "b.json")
code3 = out.strip()
rc2, out2, err2 = cli("entschluesseln", "--text", code3, "--bund", "b.json")
ok(rc == 0 and rc2 == 0 and out2.strip() == "Grüße per CLI" and "S3 v3" in err2, "CLI: Stufe 3 hin und zurück (stdout/stderr)")
rc, out, err = cli("entschluesseln", "--text", code3, "--master3", "falsch", "--bund", "b.json")
ok(rc == 1 and "Fehler" in err and "S3" in err, f"CLI: falscher Master -> Rückgabe 1 ({err.strip()[:70]}…)")
rc, out, err = cli("verschluesseln", "--stufe", "9")
ok(rc == 2 and "Fehler" in err, "CLI: falscher Aufruf -> Rückgabe 2 mit deutscher Meldung")
rc, out, err = cli("verschluesseln", "--stufe", "2", "--bund", "b.json", stdin="über stdin\nzweite Zeile")
rc2, out2, err2 = cli("entschluesseln", "--bund", "b.json", stdin=out)
ok(rc == 0 and rc2 == 0 and out2 == "über stdin\nzweite Zeile\n", "CLI: Ein-/Ausgabe über stdin/stdout (Pipes)")
with open(os.path.join(D, "film.mkv"), "wb") as f: f.write(b"\x1a\x45\xdf\xa3V_AV1" + rng.bytes(200000))
rc, out, err = cli("datei-verschluesseln", "film.mkv", "--stufe", "3", "--bund", "b.json")
os.makedirs(os.path.join(D, "cliout"))
rc2, out2, err2 = cli("datei-entschluesseln", "film.mkv.trpf", "--ordner", "cliout", "--bund", "b.json")
ok(rc == 0 and rc2 == 0 and "AV1" in err and open(os.path.join(D, "cliout", "film.mkv"), "rb").read() == open(os.path.join(D, "film.mkv"), "rb").read(),
   "CLI: Datei (MKV/AV1) verschlüsseln und entschlüsseln")
rc, out, err = cli("verschluesseln", "--text", "W" * 30000, "--format", "wav", "--ausgabe", "lang.wav", "--rahmen", "4",
                   "--wav-max", "15", "--bund", "b.json")
parts = sorted(f for f in os.listdir(D) if f.startswith("lang_") and f.endswith(".wav"))
rc2, out2, err2 = cli("entschluesseln", "--eingabe", *parts, "--bund", "b.json")
ok(rc == 0 and len(parts) >= 2 and rc2 == 0 and out2.strip() == "W" * 30000,
   f"CLI: lange Nachricht als Sitzung in {len(parts)} WAVs und zurück")
rc, out, err = cli("selbsttest")
ok(rc == 0 and "alles OK" in out, "CLI: selbsttest")

shutil.rmtree(D, ignore_errors=True)
print(f"\n{'ALLE TESTS BESTANDEN' if not fails else f'{fails} FEHLER'}  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
