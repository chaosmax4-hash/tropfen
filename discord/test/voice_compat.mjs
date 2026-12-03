// (3.9.1) Sprachnachrichten: JS (src/voice.js) und App (tropfen/audio/voice.py) erzeugen bitgleiche WAV-Dateien und lesen
// die der anderen Seite; Dateiname als Erkennungszeichen; Fehlerschutz 1/3 im OFDM-Kopf (Version 2) beidseitig.
import fs from "fs"; import os from "os"; import path from "path"; import { execFileSync } from "child_process";
import * as V from "../src/voice.js";
import { OFDM_RATES, OFDM_RATE_NAMES, ofdmTx, ofdmRx } from "../src/funk/ofdm.js";
import * as T from "../src/core.js";
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const ROOT = new URL("../..", import.meta.url).pathname;
const py = code => execFileSync("python3", ["-c", `import sys\nsys.path[:0]=${JSON.stringify([ROOT])}\nfrom tropfen.audio import voice as V\n` + code], { maxBuffer: 1 << 28 }).toString();
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "vo"));
// Testsignal (int16): Ton mit Hüllkurve + Pseudo-Rauschen
const n = 8000 * 3 + 123, s = new Int16Array(n); let r = 12345;
for (let i = 0; i < n; i++) { r = (r * 1103515245 + 12345) & 0x7fffffff; s[i] = Math.round(9000 * Math.sin(i * 0.07) * Math.sin(i * 0.0013) + ((r >> 8) % 2000) - 1000); }
fs.writeFileSync(`${dir}/s.json`, JSON.stringify([...s]));
const jw = V.wavIma(s); fs.writeFileSync(`${dir}/j.wav`, jw);
py(`import json\nopen("${dir}/p.wav","wb").write(V.wav_ima(json.load(open("${dir}/s.json"))))`);
const pw = new Uint8Array(fs.readFileSync(`${dir}/p.wav`));
ok(pw.length === jw.length && pw.every((v, i) => v === jw[i]), `WAV bitgleich (JS ${jw.length} Byte = App ${pw.length} Byte)`);
const jd = V.wavRead(pw), pd = JSON.parse(py(`import json\nfs,x=V.wav_read(open("${dir}/j.wav","rb").read())\nprint(json.dumps([fs,[round(v*32768) for v in x]]))`));
ok(jd.fs === 8000 && pd[0] === 8000 && jd.x.length === n && pd[1].length === n && pd[1].every((v, i) => v === Math.round(jd.x[i] * 32768)), "beide Seiten dekodieren gleich (8 kHz, alle Werte)");
let err = 0; for (let i = 0; i < n; i++) err = Math.max(err, Math.abs(Math.round(jd.x[i] * 32768) - s[i]));
ok(err < 4000, `Klang erhalten (größte Abweichung ${err} von 32768)`);
const name = V.voiceName(new Date(2026, 11, 3, 9, 5, 7));
ok(name === "Sprachnachricht-20261203-090507.wav" && V.isVoice(name) && V.isVoice("C:/x/" + name) && !V.isVoice("bild.wav") && py(`print(V.is_voice("${name}"), V.voice_name(0).startswith("Sprachnachricht-"))`).trim() === "True True", "Dateiname als Erkennungszeichen (beide Seiten)");
// Aufnahme -> Sprachnachricht (48 kHz -> 8 kHz) bleibt lesbar und klein
const rec = new Float32Array(48000 * 2).map((_, i) => 0.2 * Math.sin(2 * Math.PI * 300 * i / 48000));
const vw = V.toVoice(rec, 48000), back = V.wavRead(vw);
ok(back.fs === 8000 && Math.abs(back.x.length - 16000) <= 1 && vw.length < 8200 + 100, `toVoice: 2 s → ${vw.length} Byte (4 KB/s)`);
// Fehlerschutz 1/3
ok(OFDM_RATES.length === 5 && OFDM_RATE_NAMES[4] === "1/3", "Coderate 1/3 vorhanden (Rate-Index 4)");
const pay = new Uint8Array(300).map((_, i) => (i * 7 + 3) & 255);
const tx = ofdmTx(pay, 1, 0, 2, 4, 48000, 0.3);
const b = Buffer.alloc(tx.length * 4); for (let i = 0; i < tx.length; i++) b.writeFloatLE(tx[i], 4 * i); fs.writeFileSync(`${dir}/t.f32`, b);
const rx = py(`import numpy as np\nfrom tropfen.audio.ofdm import ofdm_rx\nx=np.fromfile("${dir}/t.f32",dtype="<f4")\nr=ofdm_rx(x,48000)\nprint(r["ri"], r["b"], r["payload"]==bytes([(i*7+3)&255 for i in range(300)]))`).trim();
ok(rx === "4 2 True", "JS sendet QPSK 1/3 – App empfängt (Kopf Version 2): " + rx);
py(`import numpy as np\nfrom tropfen.audio.ofdm import ofdm_tx\nofdm_tx(bytes(range(200)),1,0,1,4,48000,0.3).astype("<f4").tofile("${dir}/p.f32")`);
const pf = new Float32Array(new Uint8Array(fs.readFileSync(`${dir}/p.f32`)).buffer), jr = ofdmRx(Float64Array.from(pf), 48000);
ok(jr && jr.ri === 4 && jr.b === 1 && jr.payload.length === 200 && jr.payload.every((v, i) => v === i), "App sendet BPSK 1/3 – JS empfängt");
console.log(fails ? `${fails} FEHLER` : "ALLES OK"); process.exit(fails ? 1 : 0);
