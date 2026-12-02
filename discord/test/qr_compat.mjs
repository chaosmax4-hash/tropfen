// Einmal-QR (34): QR-Matrix und Inhalt JS <-> Python (App)
import fs from 'fs'; import { execFileSync } from 'child_process';
import * as T from '../src/core.js';
import * as QB from '../src/qrbund.js';
import { encode } from '../src/qr.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
const pyRaw = jobs => JSON.parse(execFileSync('python3', [new URL('./py_qr.py', import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString());
const py = jobs => pyRaw(jobs).map(x => { if (!x.ok) throw new Error(x.err); return x.r; });
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const KR = { name: 'Anna', s1_master: 'Anna-S1 Ä', s2_master: 'Kätzchen 2', s3_master: 'drei×Drei', s3_zusatzschluessel: 'Wolke 7', kalender: null };
const fp = T.fingerprint(KR);

// JS erzeugt -> App öffnet
const q1 = QB.make(JSON.parse(T.bundleToJson(KR)), 15);
ok(q1.text.startsWith('https://chaosmax4-hash.github.io/tropfen/#qr1=') && q1.text.length < 1200, `JS-QR: Link, ${q1.text.length} Zeichen`);
const [r1] = py([{ op: 'open', text: q1.text }]);
ok(r1[0] === fp && r1[1] === 'Anna', 'App liest JS-QR: gleicher Fingerabdruck + Name');
const q2 = QB.make(JSON.parse(T.bundleToJson(KR)), 15, 'ABCD-EFGH');
const [r2] = py([{ op: 'open', text: q2.text, code: 'abcd efgh' }]);
ok(r2[0] === fp, 'App liest JS-QR mit Code (Groß/klein, Leerzeichen egal)');
const bad = pyRaw([{ op: 'open', text: q2.text, code: 'ABCD-EFGX' }, { op: 'open', text: q2.text }, { op: 'open', text: q1.text, used: [q1.id] }]);
ok(bad.map(x => x.kind).join() === 'code,code,used', 'App: falscher/fehlender Code und „schon benutzt“ erkannt ' + bad.map(x => x.kind));
// App erzeugt -> JS öffnet
const [[t3, fp3], [t4]] = py([{ op: 'make', m: ['P1', 'P2 ö', 'P3', 'hex:' + '0b'.repeat(64)], name: 'Pia' }, { op: 'make', m: ['P1', 'P2 ö', 'P3', ''], name: 'Pia', code: 'QQQQ-2222' }]);
const o3 = QB.open(t3), k3 = T.bundleParse(JSON.stringify(o3.bund), o3.bund.name);
ok(T.fingerprint(k3) === fp3 && k3.name === 'Pia', 'Plugin liest App-QR (gleicher Fingerabdruck)');
let e1 = null; try { QB.open(t4); } catch (e) { e1 = e.kind; }
let e2 = null; try { QB.open(t4, 'QQQQ2223'); } catch (e) { e2 = e.kind; }
ok(e1 === 'code' && e2 === 'code' && QB.open(t4, 'qqqq-2222').bund.s1_master === 'P1', 'Plugin: App-QR mit Code nur mit richtigem Code');
let e3 = null; try { QB.open(t3, '', [], Date.now() / 1000 + 16 * 60); } catch (e) { e3 = e.kind; }
ok(e3 === 'expired', 'nach 15 Minuten abgelaufen');
let e4 = null; try { QB.open(t3.slice(0, -10)); } catch (e) { e4 = e.kind; }
ok(e4 === 'qr', 'abgeschnittener QR wird abgelehnt');
// QR-Matrix identisch
const [m] = py([{ op: 'matrix', text: q1.text }]);
ok(JSON.stringify(encode(q1.text).map(r => r.map(v => v ? '1' : '0').join(''))) === JSON.stringify(m), `QR-Bild identisch (Version ${(m.length - 17) / 4}, ${m.length}×${m.length})`);
console.log(fails ? `${fails} FEHLER` : 'ALLES OK'); process.exit(fails ? 1 : 0);
