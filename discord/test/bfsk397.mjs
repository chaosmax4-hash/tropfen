// (3.9.7) BFSK, Bits und einzelne Funk-Werte in Browser und Discord – in beide Richtungen gegen die App
import { execFileSync } from "node:child_process"; import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs"; import { tmpdir } from "node:os"; import path from "node:path";
import { initCore, DEFAULT_KEYS } from "../src/core.js"; import * as TON from "../src/funk/ton.js"; import * as B from "../src/funk/bfsk.js"; import { runOp } from "../src/worker.js";
let fehler = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fehler++; };
await initCore(readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
const ROOT = path.resolve(import.meta.dirname, "../.."), T = mkdtempSync(path.join(tmpdir(), "tropfen-bfsk-")), p = n => path.join(T, n), bytes = n => new Uint8Array(readFileSync(p(n))), lies = n => JSON.parse(readFileSync(p(n), "utf8"));
const py = (code, ...a) => execFileSync("python3", ["-c", `import sys, os, json\nsys.path.insert(0, ${JSON.stringify(ROOT)}); sys.path.append(${JSON.stringify(ROOT + "/tests/stubs_full")})\n` + code, ...a], { maxBuffer: 1 << 28 }).toString();
const KR = { ...DEFAULT_KEYS, s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7", kalender: null, name: "Anna" }, FREMD = { ...DEFAULT_KEYS, name: "Bert" };
writeFileSync(p("kr.json"), JSON.stringify(KR)); const TEXT = "Hallo über zwei Töne 🌧 – mit Umlauten: äöüß";
const GEMEINSAM = `
from tropfen.app.jobs import encode_job, decode_auto
from tropfen.core.keys import parse_extra
from tropfen.audio import bfsk, bits as BITS
from tropfen.audio.wavio import read_wav_mono
d = sys.argv[1]; kr = json.load(open(os.path.join(d, "kr.json"))); TEXT = ${JSON.stringify(TEXT)}
P = dict(until=3, master1=kr["s1_master"], master2=kr["s2_master"], master3=kr["s3_master"], extra3=parse_extra(kr["s3_zusatzschluessel"]), cal_active=False, cal_ts=None, inv=False, rev=False, in_fmt="auto", sr=48000, bps=1000, f0=750.0, f1=2500.0)
`;
// ---- App → Browser
py(GEMEINSAM + `
import random, array, struct, math
random.seed(7); aus = {}
def schreib(n, b): open(os.path.join(d, n), "wb").write(b)
def wav(x, sr): b = b"".join(struct.pack("<h", max(-32768, min(32767, int(v * 32767)))) for v in x); return b"RIFF" + struct.pack("<I", 36 + len(b)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, sr, sr * 2, 2, 16) + b"data" + struct.pack("<I", len(b)) + b
for n, kw in (("s3", {}), ("s2", dict(until=2)), ("s1", dict(until=1)), ("schnell", dict(sr=44100, bps=1200, f0=1200.0, f1=2600.0)), ("langsam", dict(until=2, sr=8000, bps=300, f0=900.0, f1=1500.0)), ("umgekehrt", dict(until=2, inv=True, rev=True)), ("hoch0", dict(until=2, f0=2500.0, f1=750.0))):
    r = encode_job(dict(P, raw=TEXT, out_fmt="wav", audio_mode="bfsk", **kw)); schreib(n + ".wav", r["wav"]); aus[n] = r["bits"]
x, sr = read_wav_mono(os.path.join(d, "s2.wav"))
schreib("rauschen.wav", wav([v * 0.5 + random.gauss(0, 0.12) for v in x], sr))                    # Funkrauschen
y = [0.0] * 3000 + [random.gauss(0, 0.01) for _ in range(20000)]; i = 0.0
while i < len(x) - 2: k = int(i); f = i - k; y.append(0.7 * (x[k] * (1 - f) + x[k + 1] * f)); i += 1.004     # anderes Tempo, anderer Anfang, leiser
schreib("tempo.wav", wav(y + [0.0] * 5000, sr))
ALPHA = set(b"qwertzuiopasdfghjklyxcvbnm234567"); byte = lambda b, i: int(b[8 * i:8 * i + 8], 2)
dreh = lambda b, j: b[:j] + ("1" if b[j] == "0" else "0") + b[j + 1:]
for versuch in range(12):                                                                              # welche Fehler sich finden lassen, hängt von den Zeichen daneben ab: ein Geheimtext, bei dem es der App gelingt
    z = aus["s2"] if not versuch else encode_job(dict(P, raw=TEXT, out_fmt="wav", audio_mode="bfsk", until=2))["bits"]
    still = next(j for j in range(900, 2000) if byte(dreh(z, j), j // 8) in ALPHA)                      # ein Fehler, der ein erlaubtes Zeichen in ein anderes verwandelt …
    z = dreh(dreh(dreh(z, still), 8 * 20), 8 * 200 + 1)                                                  # … und zwei, die man sieht
    schreib("fehler.wav", bfsk.binary_to_wav(z, 48000, 1000, 750.0, 2500.0)); aus["fehler"] = z
    c, info, rep = bfsk.wav_load(os.path.join(d, "fehler.wav"), True, 1000, 750.0, 2500.0)
    try: aus["fehler_app"] = decode_auto(dict(P, raw=c[0][1], wav_cands=c, wav_report=rep))["info"]; break
    except ValueError: aus["fehler_app"] = "nicht gefunden"
schreib("musik.wav", wav([0.3 * math.sin(i * 0.05 + 3 * math.sin(i * 0.0004)) + random.gauss(0, 0.05) for i in range(96000)], 48000))
for n in ("rauschen", "tempo"):
    c, rep = bfsk.wav_auto_candidates(os.path.join(d, n + ".wav")); aus[n + "_mess"] = [c[0][1], rep["bps"], rep["f_lo"], rep["f_hi"], rep["quality"]]
json.dump(aus, open(os.path.join(d, "app.json"), "w"))`, T);
const app = lies("app.json"), W = (n, bunde = [KR], wahl = {}) => TON.tonLesen([{ name: n, data: bytes(n + ".wav") }], bunde, wahl), auf = async r => (r.nachrichten.length ? (await runOp("decode", [r.nachrichten[0].code, KR, true])).plain : "– " + r.fehler.concat(r.leer).join(" | "));
for (const [n, was] of [["s3", "S3"], ["s2", "S2"], ["s1", "S1"], ["schnell", "44,1 kHz, 1200 Bit/s, andere Töne"], ["langsam", "8 kHz, 300 Bit/s"], ["umgekehrt", "invertiert und rückwärts"], ["hoch0", "der höhere Ton ist die 0"], ["rauschen", "mit Funkrauschen"], ["tempo", "anderes Tempo, leiser, Rauschen davor"], ["fehler", "drei Bitfehler, einer davon unsichtbar"]]) {
  const r = await W(n), t = await auf(r); ok(t === TEXT, `App → Browser, BFSK ${was}` + (t === TEXT ? "" : ": " + t.slice(0, 200)));
}
for (const n of ["rauschen", "tempo"]) { const w = TON.wavLesen(bytes(n + ".wav")), r = B.messen(w.x, w.sr), [b, bps, lo, hi, g] = app[n + "_mess"]; ok(r.cands[0][1] === b && Math.abs(r.mess.bps - bps) < 1e-6 && Math.abs(r.mess.f_lo - lo) < 1e-6 && Math.abs(r.mess.f_hi - hi) < 1e-6 && Math.abs(r.mess.guete - g) < 1e-9, `${n}: genau dieselbe Messung wie in der App (${r.mess.bps.toFixed(2)} bps, Töne ${r.mess.f_lo.toFixed(0)}/${r.mess.f_hi.toFixed(0)} Hz)`); }
let r = await W("fehler"); const hier = await TON.bitsLesen(app.fehler, [KR]); ok(/3 Bitfehler korrigiert/.test(app.fehler_app) && /3 Bitfehler korrigiert/.test(hier.info), "Bitfehler: App und Browser finden dieselben drei – " + hier.info); r = await W("s3", [FREMD, KR]); ok(await auf(r) === TEXT, "mehrere Schlüsselbunde: Der passende zählt"); r = await W("s3", [FREMD]); ok(!r.nachrichten.length && /Auto-Suche erfolglos|passt/.test(r.fehler.join()), "falscher Schlüsselbund: klarer Satz"); r = await W("musik"); ok(!r.nachrichten.length && r.fehler.length + r.leer.length === 1, "eine Aufnahme ohne Tropfen: " + (r.leer.length ? "sagt, dass nichts darin ist" : r.fehler[0].slice(0, 80)));
// ---- Browser → App
const wavs = {}; for (const [n, stufe, wahl] of [["b_s3", 3, {}], ["b_s1", 1, {}], ["b_anders", 2, { bfsk: { sr: 44100, bps: 600, f0: 1300, f1: 2300 }, inv: true, rev: true }]]) { const t = await TON.textTon(TEXT, KR, stufe, { verfahren: "bfsk", ...wahl }); writeFileSync(p(n + ".wav"), t.wavs[0]); wavs[n] = t; }
writeFileSync(p("bits.json"), JSON.stringify({ gerade: await TON.textBits(TEXT, KR, 3), gedreht: await TON.textBits(TEXT, KR, 2, { inv: true, rev: true }), s1: await TON.textBits(TEXT, KR, 1) }));
const zurueck = JSON.parse(py(GEMEINSAM + `
aus = {}
for n in ("b_s3", "b_s1", "b_anders"):
    c, info, rep = bfsk.wav_load(os.path.join(d, n + ".wav"), True, 1000, 750.0, 2500.0); aus[n] = decode_auto(dict(P, raw=c[0][1], wav_cands=c, wav_report=rep))["plain"]
for n, b in json.load(open(os.path.join(d, "bits.json"))).items(): aus["bits_" + n] = decode_auto(dict(P, raw=b))["plain"]
r = encode_job(dict(P, raw=TEXT, until=2)); aus["app_bits"] = r["bits"]; r = encode_job(dict(P, raw=TEXT, until=1, inv=True)); aus["app_bits1"] = r["bits"]
b = "1011001110001111" * 50; import array
for i, (sr, bps, f0, f1) in enumerate(((48000, 1000, 750.0, 2500.0), (44100, 1000, 800.0, 2400.0), (8000, 300, 900.0, 1500.0))): open(os.path.join(d, f"roh{i}.wav"), "wb").write(bfsk.binary_to_wav(b, sr, bps, f0, f1))
fehl = []
for w in (dict(sr=500, bps=10, f0=20.0, f1=40.0), dict(sr=48000, bps=0, f0=750.0, f1=2500.0), dict(sr=8000, bps=300, f0=900.0, f1=4100.0), dict(sr=8000, bps=300, f0=900.0, f1=900.0), dict(sr=8000, bps=3000, f0=900.0, f1=3950.0), dict(sr=48000, bps=2400, f0=750.0, f1=2500.0)):
    try: bfsk.binary_to_wav("10101010", **w); fehl.append("")
    except ValueError as e: fehl.append(str(e))
aus["fehl"] = fehl; print(json.dumps(aus))`, T));
for (const [n, was] of [["b_s3", "BFSK S3"], ["b_s1", "BFSK S1"], ["b_anders", "BFSK 44,1 kHz, 600 Bit/s, invertiert und rückwärts"], ["bits_gerade", "Bits S3"], ["bits_gedreht", "Bits invertiert und rückwärts"], ["bits_s1", "Bits S1"]]) ok(zurueck[n] === TEXT, `Browser → App: ${was}`);
ok((await runOp("decode", [zurueck.app_bits.replace(/(.{8})/g, "$1 "), KR, true])).plain === TEXT && (await runOp("decode", [zurueck.app_bits1, KR, true])).plain === TEXT, "App → Browser: Bits im Textfeld, auch invertiertes S1");
const muster = "1011001110001111".repeat(50); [[48000, 1000, 750, 2500], [44100, 1000, 800, 2400], [8000, 300, 900, 1500]].forEach(([sr, bps, f0, f1], i) => { const a = B.bfskWav(muster, { sr, bps, f0, f1 }), b = bytes(`roh${i}.wav`), x = TON.wavLesen(a).x, y = TON.wavLesen(b).x; let m = 0; x.forEach((v, j) => { m = Math.max(m, Math.abs(v - y[j])); }); ok(a.length === b.length && m <= 1.01 / 32768, `derselbe Ton wie aus der App (${sr} Hz, ${bps} Bit/s): größter Unterschied ${Math.round(m * 32768)} von 32768`); });
const f = [[500, 10, 20, 40], [48000, 0, 750, 2500], [8000, 300, 900, 4100], [8000, 300, 900, 900], [8000, 3000, 900, 3950], [48000, 2400, 750, 2500]].map(([sr, bps, f0, f1]) => { try { B.bfskWav("10101010", { sr, bps, f0, f1 }); return ""; } catch (e) { return e.message; } }); ok(JSON.stringify(f) === JSON.stringify(zurueck.fehl), "unmögliche Werte: dieselben Sätze wie in der App – " + f[5].slice(0, 90) + "…");
ok(await TON.bitsLesen("0101", [KR]).then(() => "", e => e.message).then(m => /nur 0\/1/.test(m)) && await TON.bitsLesen("01".repeat(400), [KR]).then(() => "", e => e.message).then(m => m.length > 20), "zu wenige oder sinnlose Bits: klarer Satz");
// ---- einzelne OFDM-Werte
const E = { pid: 2, b: 2, ri: 4, level_db: -6, lead_s: 1.2, frame_s: 5, max_wav_s: 0, extra_pct: 30, spitze: "sauber", sr: 44100 }, o = await TON.textTon(TEXT, KR, 3, { einzeln: E }), o2 = await TON.textTon(TEXT.repeat(60), KR, 3, { einzeln: { ...E, max_wav_s: 8, frame_s: 3 } }); writeFileSync(p("e.wav"), o.wavs[0]); o2.wavs.forEach((w, i) => writeFileSync(p(`f${i}.wav`), w));
const z = JSON.parse(py(GEMEINSAM + `
from tropfen.audio.ofdm import ofdm_rx_all
from tropfen.audio.wavio import read_wav_np
from tropfen.audio.session import SessionCollector
from tropfen.core.codec import b32_qwertz_encode
x, sr = read_wav_np(os.path.join(d, "e.wav")); fr, _e = ofdm_rx_all(x, sr); f = fr[0]
col = SessionCollector(); fertig = None
for i in range(int(sys.argv[2])):
    y, sr2 = read_wav_np(os.path.join(d, f"f{i}.wav"))
    for g in ofdm_rx_all(y, sr2)[0]:
        ok, st = col.add(g["payload"])
        if ok: fertig = col.payload(st)
print(json.dumps([decode_auto(dict(P, raw=b32_qwertz_encode(f["payload"])))["plain"], sr, f.get("pid"), f.get("b"), f.get("ri"), decode_auto(dict(P, raw=b32_qwertz_encode(fertig)))["plain"] == TEXT * 60]))`, T, String(o2.wavs.length)));
ok(z[0] === TEXT && z[1] === 44100 && [z[2], z[3], z[4]].join() === "2,2,4" && z[5] && o2.wavs.length > 1 && o2.laengste <= 8, `einzelne OFDM-Werte (Band, Modulation, Rate, Vorlauf, Rahmen, Abtastrate): die App liest beides, ${o2.wavs.length} Dateien zu höchstens ${o2.laengste.toFixed(1)} s`);
const g = [{ lead_s: 11 }, { level_db: 3 }, { frame_s: 1 }, { max_wav_s: 3 }, { extra_pct: 300 }, { sr: 8000 }, { b: 3 }, { spitze: "x" }].map(k => { try { TON.einstellung({ einzeln: { ...E, ...k } }); return ""; } catch (e) { return e.message; } }); ok(g.every(Boolean), "Werte außerhalb der Grenzen: jeweils ein klarer Satz");
rmSync(T, { recursive: true, force: true }); console.log(fehler ? `${fehler} FEHLER` : "ALLE OK"); process.exit(fehler ? 1 : 0);
