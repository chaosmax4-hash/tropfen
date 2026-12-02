// OFDM-Modem JS <-> Python (Tropfen 3.8.6): beide Richtungen, alle Profile, Modulationen, Coderaten, Rauschen, 44,1 kHz, Taktabweichung.
import fs from 'fs'; import { execFileSync } from 'child_process';
import * as T from '../src/core.js'; import * as O from '../src/funk/ofdm.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
const py = jobs => JSON.parse(execFileSync('python3', [new URL('./py_ofdm.py', import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 30 }).toString());
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const b64 = a => Buffer.from(a.buffer, a.byteOffset, a.byteLength).toString('base64');
const f32 = s => Float64Array.from(new Float32Array(Uint8Array.from(Buffer.from(s, 'base64')).buffer));
let seed = 7; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
const gauss = () => { let u = 0, v = 0; while (!u) u = rnd(); v = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };
function channel(x, snrDb, ppm = 0) {
  let y = x;
  if (ppm) y = O.fracResample(x, 0, 1 + ppm * 1e-6, Math.floor(x.length / (1 + ppm * 1e-6)) - 50);
  let p = 0; for (const v of y) p += v * v; p /= y.length;
  const s = Math.sqrt(p / 10 ** (snrDb / 10)); const o = new Float64Array(y.length + 4000);
  for (let i = 0; i < o.length; i++) o[i] = (i >= 2000 && i - 2000 < y.length ? y[i - 2000] : 0) + s * gauss();
  return o;
}
const CASES = [[0, 2, 0, 48000, 20, 0], [0, 4, 1, 48000, 25, 0], [1, 1, 0, 48000, 12, 0], [2, 6, 2, 48000, 32, 0], [2, 8, 3, 44100, 40, 0], [0, 2, 0, 44100, 18, 60], [2, 4, 0, 48000, 24, -80]];
const pl = n => Uint8Array.from({ length: n }, (_, i) => (i * 37 + 11) & 255);
// JS -> Python
const t0 = Date.now();
const sigs = CASES.map(([pid, b, ri, fs, snr, ppm], i) => channel(O.ofdmTx(pl(60 + 300 * i), 1 + (i % 7), pid, b, ri, fs, 0.3, 0, null, i), snr, ppm));
console.log('JS-Sender', Date.now() - t0, 'ms');
const r = py(sigs.map((s, i) => ({ op: 'rx', fs: CASES[i][3], sig: b64(Float32Array.from(s)) })));
CASES.forEach(([pid, b, ri, fs, snr, ppm], i) => {
  const f = r[i].ok && r[i].frames[0];
  ok(f && Buffer.from(f.payload, 'base64').equals(Buffer.from(pl(60 + 300 * i))) && f.pid === pid && f.b === b && f.ri === ri && f.tidx === i,
    `JS-Sender -> Python-Empfänger: P${pid} ${O.OFDM_MOD_NAMES[b]} ${O.OFDM_RATE_NAMES[ri]} ${fs} Hz SNR ${snr} dB ${ppm} ppm` + (f ? ` (SNR gem. ${f.snr.toFixed(1)}, ${f.ppm.toFixed(0)} ppm)` : ' ' + JSON.stringify(r[i]).slice(0, 200)));
});
// Python -> JS
const tx = py(CASES.map(([pid, b, ri, fs], i) => ({ op: 'tx', payload: Buffer.from(pl(90 + 250 * i)).toString('base64'), ptype: 1 + ((i + 3) % 7), pid, b, ri, fs, lead: 0.3, tidx: 7 * i })));
for (let i = 0; i < CASES.length; i++) {
  const [pid, b, ri, fs, snr, ppm] = CASES[i];
  const t1 = Date.now();
  let f = null, err = '';
  try { f = O.ofdmRx(channel(f32(tx[i].sig), snr, ppm), fs); } catch (e) { err = e.message; }
  ok(f && Buffer.from(f.payload).equals(Buffer.from(pl(90 + 250 * i))) && f.pid === pid && f.b === b && f.ri === ri && f.tidx === 7 * i && f.ptype === 1 + ((i + 3) % 7),
    `Python-Sender -> JS-Empfänger: P${pid} ${O.OFDM_MOD_NAMES[b]} ${O.OFDM_RATE_NAMES[ri]} ${fs} Hz SNR ${snr} dB ${ppm} ppm` + (f ? ` (SNR gem. ${f.snr_db.toFixed(1)}, ${f.sco_ppm.toFixed(0)} ppm, ${Date.now() - t1} ms)` : ' ' + err));
}
// mehrere Rahmen + Scan
const multi = O.ofdmTxFrames([[pl(40), 6, 0], [pl(80), 7, 0], [pl(20), 6, 0]], 0, 2, 0, 48000, 0.2);
const sc = O.ofdmScan(channel(multi, 25), 48000);
const all = O.ofdmRxAll(channel(multi, 25), 48000);
ok(sc.length === 3 && all.frames.length === 3 && all.frames.map(f => f.payload.length).join() === '40,80,20', `Mehrere Rahmen in einer Sendung: Scan ${sc.length}, decodiert ${all.frames.length}`);
console.log(`\nOFDM: ${fails ? fails + ' FEHLER' : 'ALLE OK'}`); process.exit(fails ? 1 : 0);
