// (3.9.7) Ton-Dateien und Kanaltest in Browser und Discord: dieselben Dateien wie die App, in beide Richtungen
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { readFileSync as lies } from "node:fs";
import { initCore, decodeText, decryptFile, DEFAULT_KEYS } from "../src/core.js";
import * as TON from "../src/funk/ton.js";

let fehler = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fehler++; };
await initCore(lies(new URL("../wasm/tcore.wasm", import.meta.url)));
const ROOT = path.resolve(import.meta.dirname, "../.."), T = mkdtempSync(path.join(tmpdir(), "tropfen-ton-")), p = n => path.join(T, n);
const py = (code, ...a) => execFileSync("python3", ["-c", `import sys, os, json\nsys.path.insert(0, ${JSON.stringify(ROOT)}); sys.path.append(${JSON.stringify(ROOT + "/tests/stubs_full")})\n` + code, ...a], { encoding: "utf8", maxBuffer: 1 << 28 });
const KR = { ...DEFAULT_KEYS, s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7", kalender: null, name: "Anna" };
const bytes = n => new Uint8Array(readFileSync(p(n)));
writeFileSync(p("kr.json"), JSON.stringify(KR));

// 1) WAV-Formate: gelesen wie in der App
py(`
import struct, math, random
from tropfen.audio.wavio import read_wav_np
random.seed(5); d = sys.argv[1]; aus = {}
def wav(name, tag, bits, ch, pack, ext=False):
    x = [random.uniform(-.9, .9) * (0.2 if i % ch == 0 and ch > 1 else 1) for i in range(600 * ch)]
    pcm = b"".join(pack(v) for v in x)
    fmt = struct.pack("<HHIIHH", 0xFFFE if ext else tag, ch, 44100, 44100 * ch * bits // 8, ch * bits // 8, bits)
    if ext: fmt += struct.pack("<HHI", 22, bits, 0) + struct.pack("<H", tag) + bytes.fromhex("000000001000800000aa00389b71")
    b = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"LIST" + struct.pack("<I", 3) + b"abc\\0" + b"data" + struct.pack("<I", len(pcm)) + pcm
    p = os.path.join(d, name + ".wav"); open(p, "wb").write(b"RIFF" + struct.pack("<I", len(b)) + b); y, sr = read_wav_np(p); aus[name] = [sr, len(y), [float(v) for v in y[:50]]]
wav("u8", 1, 8, 1, lambda v: struct.pack("B", int(v * 127) + 128)); wav("s16", 1, 16, 2, lambda v: struct.pack("<h", int(v * 32767)))
wav("s24", 1, 24, 2, lambda v: struct.pack("<i", int(v * 8388607))[:3], True); wav("s32", 1, 32, 1, lambda v: struct.pack("<i", int(v * 2147483647)))
wav("f32", 3, 32, 2, lambda v: struct.pack("<f", v), True); wav("f64", 3, 64, 1, lambda v: struct.pack("<d", v))
json.dump(aus, open(os.path.join(d, "wavs.json"), "w"))`, T);
const soll = JSON.parse(readFileSync(p("wavs.json"), "utf8"));
ok(Object.entries(soll).every(([n, [sr, l, x]]) => { const w = TON.wavLesen(bytes(n + ".wav")); return w.sr === sr && w.x.length === l && x.every((v, i) => w.x[i] === v); }), `WAV lesen wie die App: ${Object.keys(soll).join(", ")}, der lauteste Kanal zählt`);
const kaputt = [["keine WAV", new Uint8Array(50)], ["abgeschnitten", bytes("s16.wav").slice(0, 30)], ["ohne Töne", bytes("s16.wav").slice(0, 56)]].map(([, b]) => { try { TON.wavLesen(b); return ""; } catch (e) { return e.message; } });
ok(kaputt.every(m => m && !/undefined|offset|bounds/i.test(m)), "kaputte Dateien: verständlich abgelehnt – " + kaputt.join(" | "));

// 2) hier gemacht, in der App gelesen
const kurz = await TON.textTon("Hallo aus dem Browser 🌧", KR, 3, {});
const brief = new TextEncoder().encode("Geheimer Brief\n".repeat(400)), datei = await TON.dateiTon(brief, "brief.txt", KR, { stufe: 13, rate: 1 });
const lang = await TON.textTon("Lange Nachricht. ".repeat(700), KR, 2, { stufe: 13, rate: 0, max_wav_s: 6 });
kurz.wavs.concat(lang.wavs, datei.wavs, TON.testTon().wav).forEach((w, i) => writeFileSync(p(`js${i}.wav`), w));
ok(kurz.wavs.length === 1 && !kurz.sitzung && lang.sitzung && lang.wavs.length > 1 && lang.laengste <= 6.01, `Ton gemacht: kurz ${kurz.sekunden.toFixed(1)} s, lang ${lang.wavs.length} Dateien je höchstens ${lang.laengste.toFixed(1)} s, Datei ${datei.sekunden.toFixed(1)} s`);
const r = JSON.parse(py(`
from tropfen.app.radio import load_recordings, save_received_file
from tropfen.audio.session import SessionCollector
from tropfen.core.codec import b32_qwertz_encode
from tropfen.app.jobs import decode_auto
from tropfen.audio.channeltest import ofdm_recommend
from tropfen.core.keys import parse_extra
d, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); k = json.load(open(os.path.join(d, "kr.json"))); x = parse_extra(k["s3_zusatzschluessel"])
P = lambda i: os.path.join(d, f"js{i}.wav"); col = SessionCollector(); aus = {}
def text(payload): return decode_auto(dict(raw=b32_qwertz_encode(payload), in_fmt="text", master1=k["s1_master"], master2=k["s2_master"], master3=k["s3_master"], extra3=x, until=3, inv=False, rev=False, cal_active=False, cal_ts=None))["plain"]
r = load_recordings([P(0)], col); aus["kurz"] = text(r["messages"][0]["payload"])
r = load_recordings([P(i) for i in range(1, a) if i != 2], col); aus["ohne2"] = [len(r["sessions"]), len(r["partial"])]; r = load_recordings([P(2)], col) if not r["sessions"] else r; aus["lang"] = text(r["sessions"][0]["payload"])
r = load_recordings([P(i) for i in range(a, b)], col); s = r["sessions"][0]; q = save_received_file(s["payload"], d, k["s2_master"], k["s3_master"], x, master1=k["s1_master"]); aus["datei"] = [s["itype"], os.path.basename(q["path"]), open(q["path"]).read() == "Geheimer Brief\\n" * 400]
r = load_recordings([P(b)], col); rec = ofdm_recommend(r["tests"][0][1]); aus["test"] = [len(r["tests"][0][1]["frames"]), rec["best"]["pid"], rec["best"]["b"]]
print(json.dumps(aus))`, T, String(1 + lang.wavs.length), String(1 + lang.wavs.length + datei.wavs.length)).trim().split("\n").pop());
ok(r.kurz === "Hallo aus dem Browser 🌧" && r.lang === "Lange Nachricht. ".repeat(700), "Nachrichten als Ton → die App liest sie, auch über mehrere Dateien verteilt");
ok(r.datei[0] === 8 && r.datei[1] === "brief.txt" && r.datei[2], "Datei als Ton → die App packt sie aus"); ok(r.test[0] === 10 && r.test[1] === 2 && r.test[2] === 10, `Kanaltest von hier → die App wertet ihn aus (${r.test})`);

// 3) in der App gemacht, hier gelesen
py(`
from tropfen.app.radio import message_signals, file_radio_payload, test_reply_wav
from tropfen.audio.session import ITYPE_RAW, ITYPE_FILE
from tropfen.audio.wavio import to_wav_bytes
from tropfen.audio.channeltest import ofdm_test_tx, ofdm_test_rx, ofdm_recommend
from tropfen.app.ofdm_settings import OFDM_DEFAULT, message_payload
from tropfen.app.jobs import encode_job
from tropfen.data.bundle import bundle_make, bundle_to_ofdm_wav
from tropfen.core.keys import parse_extra
import numpy as np
d = sys.argv[1]; k = json.load(open(os.path.join(d, "kr.json"))); x = parse_extra(k["s3_zusatzschluessel"]); o = dict(OFDM_DEFAULT)
def w(n, sig, sr=48000): open(os.path.join(d, n), "wb").write(to_wav_bytes(sig, sr))
code = encode_job(dict(raw="Grüße aus der App", in_fmt="text", master1=k["s1_master"], master2=k["s2_master"], master3=k["s3_master"], extra3=x, until=3, inv=False, rev=False, cal_active=False, cal_ts=None))["code"]
pl, it = message_payload(code, 3); s, _i, _ = message_signals(pl, it, 44100, o); w("py_kurz.wav", s[0] + 0.004 * np.random.default_rng(1).standard_normal(len(s[0])), 44100)
open(os.path.join(d, "foto.bin"), "wb").write(os.urandom(30000))
data, _info = file_radio_payload(os.path.join(d, "foto.bin"), k["s1_master"], k["s2_master"], k["s3_master"], x)
s, info, sess = message_signals(data, ITYPE_FILE, 48000, dict(o, pid=2, b=8, ri=0, max_wav_s=8.0)); [w(f"py_datei{i}.wav", q) for i, q in enumerate(s)]
open(os.path.join(d, "py_bund.wav"), "wb").write(bundle_to_ofdm_wav(dict(bundle_make("B1", "B2", "B3", "B4"), name="Bert"), 48000, o))
rng = np.random.default_rng(2); t = ofdm_test_tx(48000, 0.5); t = t + 0.02 * rng.standard_normal(len(t)); w("py_test.wav", t)
m = ofdm_test_rx(np.frombuffer(to_wav_bytes(t, 48000), dtype="<i2", offset=44) / 32768.0, 48000); rec = ofdm_recommend(m); b = rec["best"]
open(os.path.join(d, "py_antwort.wav"), "wb").write(test_reply_wav(m, 2.0, 48000, 0.5, True)[0])
json.dump(dict(n=len(s), beste=[b["pid"], b["b"], b["ri"], b["level_db"]]), open(os.path.join(d, "py.json"), "w"))`, T);
const info = JSON.parse(readFileSync(p("py.json"), "utf8")), auf = (...n) => n.map(name => ({ name, data: bytes(name) }));
let a = await TON.tonLesen(auf("py_kurz.wav")); ok(a.nachrichten.length === 1 && (await decodeText(a.nachrichten[0].code, KR)).plain === "Grüße aus der App", "Ton-Nachricht der App (44,1 kHz, etwas Rauschen) → hier entschlüsselt");
const namen = Array.from({ length: info.n }, (_, i) => `py_datei${i}.wav`);
a = await TON.tonLesen(auf(namen[0])); ok(info.n > 1 && !a.dateien.length && a.teile.length === 1 && a.teile[0].fehlen > 0, `erster Teil allein: ${a.teile[0]?.da} von ${a.teile[0]?.noetig} Paketen da`);
a = await TON.tonLesen(auf(...namen.slice(1))); const f = a.dateien.length ? await decryptFile(a.dateien[0], KR) : null; ok(f && f.name === "foto.bin" && Buffer.compare(Buffer.from(f.data), readFileSync(p("foto.bin"))) === 0, "die übrigen Teile später dazu: Datei vollständig, Name und Inhalt stimmen");
a = await TON.tonLesen(auf("py_bund.wav")); ok(a.bunde.length === 1 && a.bunde[0].s1_master === "B1" && a.bunde[0].s3_zusatzschluessel === "B4" && !a.bunde[0].warn, "Schlüsselbund als Ton");
a = await TON.tonLesen(auf("py_test.wav")); const t = a.tests[0], b = TON.einstellung({ stufe: t.beste.stufe, rate: t.beste.rate });
ok(t.zeilen.length === 9 && JSON.stringify([b.pid, b.b, b.ri, t.beste.level_db]) === JSON.stringify(info.beste), `Kanaltest der App ausgewertet: dieselbe Empfehlung (${t.beste.text})`);
a = await TON.tonLesen(auf("py_antwort.wav")); ok(a.berichte.length === 1 && a.berichte[0].beste.stufe === t.beste.stufe && a.tests.length === 1, "Antwort der App: Bericht und Gegentest in einer Aufnahme");
const antwort = TON.testAntwort(t.bericht, false).wav; a = await TON.tonLesen([{ name: "x", data: antwort }]); ok(a.berichte.length === 1 && a.berichte[0].beste.rate === t.beste.rate, "eigene Antwort ist lesbar");
a = await TON.tonLesen([{ name: "stille.wav", data: TON.wavSchreiben(new Float64Array(48000), 48000) }, { name: "text.txt", data: new Uint8Array(9) }]); ok(a.leer.join() === "stille.wav" && /text\.txt/.test(a.fehler[0]), "Stille und fremde Dateien: klar benannt");
// 4) Nachschub
const nach = TON.nachschub(3); ok(nach.pakete === 3 && (await TON.tonLesen(nach.wavs.map((data, i) => ({ name: `n${i}`, data })))).teile[0]?.da === 3, "Nachschub: drei neue Pakete derselben Sitzung");
rmSync(T, { recursive: true, force: true });
console.log(fehler ? `${fehler} FEHLER` : "ALLE OK"); process.exit(fehler ? 1 : 0);
