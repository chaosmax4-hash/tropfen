import fs from 'fs'; import { execFileSync } from 'child_process';
import * as T from '../src/core.js'; import * as O from '../src/funk/ofdm.js'; import * as C from '../src/funk/channeltest.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
const py = jobs => JSON.parse(execFileSync('python3', [new URL('./py_ct.py', import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 30 }).toString());
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const b64 = a => Buffer.from(Float32Array.from(a).buffer).toString('base64');
const f32 = s => Float64Array.from(new Float32Array(Uint8Array.from(Buffer.from(s, 'base64')).buffer));
let seed = 3; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
const gauss = () => { let u = 0; while (!u) u = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rnd()); };
const noisy = (x, snr) => { let p = 0; for (const v of x) p += v * v; p /= x.length; const s = Math.sqrt(p / 10 ** (snr / 10)); return x.map(v => v + s * gauss()); };
const mi = py([{ op: 'mi' }])[0]; let k = 0, md = 0;
for (const b of [1, 2, 4, 6, 8, 10]) for (const s of [-3, 0, 5.5, 12.25, 20, 31]) md = Math.max(md, Math.abs(C.bicmMi(b, s) - mi[k++]));
ok(md < 2e-3, `Transinformations-Tabelle wie Python (max. Abweichung ${md.toExponential(1)})`);
for (const snr of [30, 15]) {
  const pyx = py([{ op: 'tx', fs: 48000 }])[0];
  const x = noisy(f32(pyx), snr);
  const m = C.ofdmTestRx(x, 48000), r = C.ofdmRecommend(m);
  const pr = py([{ op: 'rx', fs: 48000, sig: b64(x) }])[0];
  const js = Object.fromEntries(Object.entries(m.frames).map(([k, v]) => [k, v.snr_db.toFixed(1)]));
  const pys = Object.fromEntries(Object.entries(pr.frames).map(([k, v]) => [k, v.snr.toFixed(1)]));
  ok(Object.keys(m.frames).length === Object.keys(pr.frames).length && Object.keys(js).every(k => Math.abs(js[k] - pys[k]) < 1.0),
    `Kanaltest (Python-Sender, SNR ${snr}): gleiche Rahmen, SNR je Rahmen ±1 dB  JS ${JSON.stringify(js)} / Py ${JSON.stringify(pys)}`);
  const bj = r.best && [r.best.pid, r.best.b, r.best.ri], bp = pr.best && pr.best.slice(0, 3);
  ok(bj && bp && O.ofdmNetBps(...bj) / O.ofdmNetBps(...bp) > 0.7 && O.ofdmNetBps(...bj) / O.ofdmNetBps(...bp) < 1.4, `Empfehlung ähnlich: JS ${bj} / Python ${bp}`);
}
const jx = noisy(C.ofdmTestTx(44100, 0.3, { typ: 'bericht', v: 1, empf: null, zeilen: [] }, [0, 2, 3, 6]), 22);
const pr = py([{ op: 'rx', fs: 44100, sig: b64(jx) }])[0];
ok(Object.keys(pr.frames).sort().join() === '0,2,3,6' && pr.best, `JS-Kanaltest (Probe 0,2,3,6 bei 44,1 kHz) -> Python misst alle (${Object.keys(pr.frames)}) und empfiehlt ${pr.best}`);
const sc = O.ofdmRxAll(jx, 44100);
ok(sc.frames.some(f => f.ptype === O.PTYPE_CTRL && C.parseCtrl(f.payload).typ === 'bericht'), 'Steuerrahmen (Bericht) vor der Probe lesbar');
console.log(`\nKanaltest: ${fails ? fails + ' FEHLER' : 'ALLE OK'}`); process.exit(fails ? 1 : 0);
