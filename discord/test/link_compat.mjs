// Direktverbindung JS-Plugin <-> Tropfen-App (Python 3.8.6) über eine simulierte Strecke (Rauschen, Takt, Rauschsperre;
// optional echter Opus-Codec wie Discord-Voice). Aufruf: node test/link_compat.mjs [opus]
import fs from 'fs'; import { spawn, execFileSync } from 'child_process'; import readline from 'readline';
import * as T from '../src/core.js'; import { LinkEngine } from '../src/funk/link.js'; import { LinkKeys } from '../src/funk/linkkeys.js'; import { fracResample } from '../src/funk/ofdm.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
const OPUS = process.argv.includes('opus');
let fails = 0; const t00 = Date.now(); const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n + `   [${((Date.now() - t00) / 1000).toFixed(0)}s]`); if (!c) fails++; };
const FS = OPUS ? 48000 : 24000;
const KA = { s1_master: 'm1-dc', s2_master: 'm2-dc', s3_master: 'm3-dc', s3_zusatzschluessel: 'z-dc' };
const KB = { s1_master: 'anders1', s2_master: 'anders2', s3_master: 'anders3', s3_zusatzschluessel: '' };
let seed = 11; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
const gauss = () => { let u = 0; while (!u) u = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rnd()); };
function opus(x) {
  const raw = Buffer.from(Float32Array.from(x).buffer);
  const ogg = execFileSync('ffmpeg', ['-v', 'error', '-f', 'f32le', '-ar', String(FS), '-ac', '1', '-i', '-', '-c:a', 'libopus', '-b:a', '64k', '-application', 'voip', '-f', 'ogg', '-'], { input: raw, maxBuffer: 1 << 28 });
  const out = execFileSync('ffmpeg', ['-v', 'error', '-i', '-', '-f', 'f32le', '-ar', String(FS), '-ac', '1', '-'], { input: ogg, maxBuffer: 1 << 28 });
  return Float64Array.from(new Float32Array(out.buffer, out.byteOffset, out.length / 4));
}
function chan(snr, ppm) {
  return x => {
    let y = OPUS ? opus(x) : Float64Array.from(x);
    if (ppm) y = fracResample(y, 0, 1 + ppm * 1e-6, Math.floor(y.length / (1 + ppm * 1e-6)) - 50);
    let p = 0, n = 0; for (const v of y) if (Math.abs(v) > 1e-6) { p += v * v; n++; } p /= n || 1;
    const s = Math.sqrt(p / 10 ** (snr / 10) / ((3000 - 300) / (FS / 2)));
    return y.map(v => 0.5 * v + 0.5 * s * gauss());
  };
}
class PyPeer {
  constructor(cfg) {
    this.p = spawn('python3', [new URL('./py_link_peer.py', import.meta.url).pathname, JSON.stringify(cfg)], { stdio: ['pipe', 'pipe', 'inherit'] });
    this.rl = readline.createInterface({ input: this.p.stdout }); this.q = [];
    this.rl.on('line', l => this.q.shift()(JSON.parse(l)));
  }
  cmd(o) { return new Promise(r => { this.q.push(r); this.p.stdin.write(JSON.stringify(o) + '\n'); }); }
  close() { this.p.stdin.end(); }
}
class JsStation { constructor(name, eng) { Object.assign(this, { name, eng, busyUntil: 0, incoming: [], events: [] }); } }
class PyStation { constructor(name, peer) { Object.assign(this, { name, peer, busyUntil: 0, incoming: [], events: [], tx: [] }); } }
const evs = (st, k) => st.events.filter(e => e[0] === k).map(e => e[1]);
let clock = 0;
async function run(A, B, chAB, chBA, seconds, until) {
  const n = Math.floor(0.1 * FS);
  for (let s = 0; s < seconds * 10; s++) {
    for (const [S, R, ch] of [[A, B, chAB], [B, A, chBA]]) {
      const txs = S.eng ? S.eng.tx.splice(0) : S.tx.splice(0);
      for (const [sig, what] of txs) {
        const start = Math.max(clock, S.busyUntil);
        S.busyUntil = start + sig.length + Math.floor(0.3 * FS);
        const ms = (S.busyUntil - clock) / FS + 0.3;
        if (S.eng) S.eng.rx.mute(ms); else await S.peer.cmd({ op: 'mute', s: ms });
        const y = ch(sig); y.fill(0, 0, Math.floor(0.15 * FS));
        R.incoming.push([start, y]);
      }
    }
    for (const S of [A, B]) {
      const blk = new Float32Array(n); for (let i = 0; i < n; i++) blk[i] = gauss() * 10 ** (-65 / 20);
      for (const [st, y] of S.incoming) { const a = Math.max(st, clock), b = Math.min(st + y.length, clock + n); for (let i = a; i < b; i++) blk[i - clock] += y[i - st]; }
      S.incoming = S.incoming.filter(([st, y]) => st + y.length > clock + n);
      if (S.eng) { S.eng.feed(blk); for (const e of S.eng.step()) S.events.push(e); }
      else {
        const r = await S.peer.cmd({ op: 'feed', blk: Buffer.from(blk.buffer).toString('base64') });
        for (const e of r.events) S.events.push(e);
        for (const [b64, what] of r.tx) S.tx.push([Float64Array.from(new Float32Array(Uint8Array.from(Buffer.from(b64, 'base64')).buffer)), what]);
      }
    }
    clock += n;
    if (until && until()) return true;
  }
  return false;
}
const pyState = async P => (await P.peer.cmd({ op: 'status' })).zustand;
// ---- 1: JS ruft Python (gleicher Schlüsselbund) ----
{
  const jsA = new JsStation('A', new LinkEngine(FS, new LinkKeys(KA), { stufen: OPUS ? 'chat' : 'walkie' }));
  const pyB = new PyStation('B', new PyPeer({ fs: FS, kr: KA, stufen: OPUS ? 'chat' : 'walkie' }));
  const ab = chan(22, 40), ba = chan(22, -30);
  jsA.eng.connect();
  let bState = '';
  await run(jsA, pyB, ab, ba, 120, () => { const l = evs(pyB, 'link'); bState = l.length ? l[l.length - 1].zustand : ''; return jsA.eng.connected && bState === 'verbunden'; });
  ok(jsA.eng.connected && bState === 'verbunden', `${OPUS ? '[Opus 64k] ' : ''}JS-Plugin ruft Tropfen-App: verbunden (gleicher Schlüsselbund) – ${jsA.eng.status().kbps.toFixed(1)} kbit/s`);
  jsA.eng.sendText('Hallo aus dem Discord-Plugin 👋 äöü');
  await pyB.peer.cmd({ op: 'text', text: 'Antwort aus der Tropfen-App ✓' });
  await run(jsA, pyB, ab, ba, 120, () => evs(pyB, 'link_text').length && evs(jsA, 'link_text').length);
  ok(evs(pyB, 'link_text')[0]?.text === 'Hallo aus dem Discord-Plugin 👋 äöü', 'Text JS -> App');
  ok(evs(jsA, 'link_text')[0]?.text === 'Antwort aus der Tropfen-App ✓', 'Text App -> JS (gleichzeitig in beide Richtungen)');
  const fA = T.randomBytes(OPUS ? 3000 : 9000), fB = Uint8Array.from({ length: 6000 }, (_, i) => (i * 7) & 255);
  jsA.eng.sendFile('vom-plugin.bin', fA);
  await pyB.peer.cmd({ op: 'file', name: 'von-app.bin', data: Buffer.from(fB).toString('base64') });
  await run(jsA, pyB, ab, ba, 300, () => evs(pyB, 'link_datei').length && evs(jsA, 'link_datei').length);
  const gotB = evs(pyB, 'link_datei')[0], gotA = evs(jsA, 'link_datei')[0];
  ok(gotB && gotB.name === 'vom-plugin.bin' && Buffer.from(gotB.data.b64, 'base64').equals(Buffer.from(fA)), `Datei JS -> App (${fA.length} Byte)`);
  ok(gotA && gotA.name === 'von-app.bin' && Buffer.from(gotA.data).equals(Buffer.from(fB)), `Datei App -> JS (${fB.length} Byte)`);
  jsA.eng.disconnect();
  await run(jsA, pyB, ab, ba, 30, () => evs(pyB, 'link').some(e => e.zustand === 'getrennt'));
  ok(evs(pyB, 'link').some(e => e.zustand === 'getrennt' && e.text.includes('getrennt')), 'Trennen: App merkt es');
  pyB.peer.close();
}
// ---- 2: App ruft JS, anderer Schlüsselbund mit Schlüsseltausch (X25519 + ML-KEM) ----
if (!OPUS) {
  const pyA = new PyStation('A', new PyPeer({ fs: FS, kr: KB, kex: true, stufen: 'walkie' }));
  const jsB = new JsStation('B', new LinkEngine(FS, new LinkKeys(KA), { kex: true, stufen: 'walkie' }));
  const ab = chan(20, -20), ba = chan(24, 25);
  await pyA.peer.cmd({ op: 'connect' });
  await run(pyA, jsB, ab, ba, 240, () => evs(pyA, 'link_sas').length && evs(jsB, 'link_sas').length);   // (E2) erst CPace, dann Tausch-Ruf
  const sa = evs(pyA, 'link_sas')[0], sb = evs(jsB, 'link_sas')[0];
  ok(sa && sb && sa.code === sb.code && sa.pq && sb.pq && JSON.stringify(sa.bund) === JSON.stringify(sb.bund), `Schlüsseltausch App -> JS: gleicher Vergleichscode ${sa && sa.code} (X25519 + ML-KEM-${sa && sa.kem}/${sb && sb.kem}), gleicher neuer Schlüsselbund`);
  ok(sa && sb && sa.kem === 1024 && sb.kem === 1024, "Schlüsseltausch nutzt ML-KEM-1024, wenn beide Seiten es können (3.9.2)");
  jsB.eng.sendText('nach dem Tausch');
  await run(pyA, jsB, ab, ba, 90, () => evs(pyA, 'link_text').length);
  ok(evs(pyA, 'link_text')[0]?.text === 'nach dem Tausch', 'Text über die getauschte Sitzung');
  pyA.peer.close();
  // ---- 3: anderer Schlüsselbund ohne Tausch -> abgelehnt ----
  const pyC = new PyStation('C', new PyPeer({ fs: FS, kr: KB, kex: false }));
  const jsD = new JsStation('D', new LinkEngine(FS, new LinkKeys(KA), { kex: false }));
  jsD.eng.connect();
  await run(jsD, pyC, ab, ba, 120, () => jsD.eng.state === 'getrennt' && evs(pyC, 'link').some(e => e.zustand === 'getrennt'));
  ok(jsD.eng.state === 'getrennt' && evs(jsD, 'link').some(e => e.text.includes('ANDEREN Schlüsselbund'))
     && evs(pyC, 'link').some(e => e.zustand === 'getrennt' && e.text.includes('ANDEREN Schlüsselbund')),
     'Anderer Schlüsselbund ohne Tausch (CPace passt nicht): beide Seiten trennen und sagen warum');
  pyC.peer.close();
}
console.log(`\nDirektverbindung${OPUS ? ' (Opus)' : ''}: ${fails ? fails + ' FEHLER' : 'ALLE OK'}`); process.exit(fails ? 1 : 0);
