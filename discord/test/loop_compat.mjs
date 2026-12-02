// Einrichtungshilfe (43): Schleifentest JS (src/looptest.js) == App (tropfen/audio/looptest.py) – Prüftöne und Auswertung
import { execFileSync } from 'child_process';
import * as L from '../src/looptest.js';
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const PYR = ['/home/claude/w/Tropfen-Repo', new URL('../..', import.meta.url).pathname];
const py = (code, input) => execFileSync('python3', ['-c', `import sys,json\nsys.path[:0]=${JSON.stringify(PYR)}\nfrom tropfen.audio import looptest as L\n` + code], { input, maxBuffer: 1 << 28 }).toString();
for (const fs of [44100, 48000]) {
  const ps = JSON.parse(py(`print(json.dumps(L.signal(${fs})))`)), js = L.signal(fs);
  ok(ps.length === js.length && ps.every((v, i) => Math.abs(v - js[i]) < 1e-6), `gleiche Prüftöne bei ${fs} Hz (${js.length} Samples)`);
}
// gleiche Strecken simuliert: Verstärkung, Verzögerung, Rauschen (fester Zufall)
let seed = 7; const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
const gauss = () => Math.sqrt(-2 * Math.log(rnd() + 1e-12)) * Math.cos(2 * Math.PI * rnd());
const fs = 48000, sig = L.signal(fs);
const cases = [[0, 40, -80], [-20, 120, -60], [-6, 10, -40], [0, 0, -25], [-80, 0, -90], [12, 30, -80], [0, 300, -70]];
for (const [g, d, nz] of cases) {
  const x = new Float32Array(Math.floor(d * fs / 1000) + sig.length + Math.floor(0.8 * fs));
  for (let i = 0; i < sig.length; i++) x[i + Math.floor(d * fs / 1000)] = sig[i] * 10 ** (g / 20);
  for (let i = 0; i < x.length; i++) x[i] = Math.max(-1, Math.min(1, x[i] + gauss() * 10 ** (nz / 20)));
  const j = L.analyze(x, fs), p = JSON.parse(py(`x=json.load(sys.stdin)\nprint(json.dumps(L.analyze(x, ${fs})))`, JSON.stringify(Array.from(x))));
  const same = j.stufe === p.stufe && Math.abs(j.snr_db - p.snr_db) < 0.3 && Math.abs(j.pegel_db - p.pegel_db) < 0.3 && j.verzoegerung_ms === p.verzoegerung_ms && j.tipps.join() === p.tipps.join();
  ok(same, `Strecke ${g} dB/${d} ms/${nz} dBFS: ${L.summary(j)}`);
}
console.log(fails ? `${fails} FEHLER` : 'ALLES OK'); process.exit(fails ? 1 : 0);
