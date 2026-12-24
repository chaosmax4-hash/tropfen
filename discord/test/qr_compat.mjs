// Einmal-QR (34, v2 seit 3.9.7): QR-Matrix und Inhalt JS <-> Python (App). Immer mit Code, zuerst S1, dann S2.
import fs from 'fs'; import { execFileSync } from 'child_process';
import pako from 'pako';
import * as T from '../src/core.js';
import * as QB from '../src/qrbund.js';
import { encode } from '../src/qr.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
const pyRaw = jobs => JSON.parse(execFileSync('python3', [new URL('./py_qr.py', import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString());
const py = jobs => pyRaw(jobs).map(x => { if (!x.ok) throw new Error(x.err); return x.r; });
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const kind = f => { try { f(); return null; } catch (e) { return e.kind || 'error'; } };
const KR = { name: 'Anna', s1_master: 'Anna-S1 Ä', s2_master: 'Kätzchen 2', s3_master: 'drei×Drei', s3_zusatzschluessel: 'Wolke 7', kalender: null };
const fp = T.fingerprint(KR);
const b64u = u => Buffer.from(u).toString('base64url'), unb64u = s => new Uint8Array(Buffer.from(s, 'base64url'));
const body = text => JSON.parse(T.fromUtf8(pako.inflate(unb64u(text.split(QB.MARK)[1]))));

// JS erzeugt -> App öffnet
const q1 = QB.make(JSON.parse(T.bundleToJson(KR)), 15);
ok(q1.text.startsWith('https://chaosmax4-hash.github.io/tropfen/#qr1=') && q1.text.length < 1200, `JS-QR: Link, ${q1.text.length} Zeichen`);
ok(/^[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$/.test(q1.code) && body(q1.text).v === 2 && !('b' in body(q1.text)), 'JS-QR hat IMMER einen Code (v2, Schlüsselbund nie lesbar im QR): ' + q1.code);
const [r1] = py([{ op: 'open', text: q1.text, code: q1.code }]);
ok(r1[0] === fp && r1[1] === 'Anna', 'App liest JS-QR: gleicher Fingerabdruck + Name');
const q2 = QB.make(JSON.parse(T.bundleToJson(KR)), 15, 'ABCD-EFGH-2345');
const [r2] = py([{ op: 'open', text: q2.text, code: 'abcd efgh 2345' }]);
ok(r2[0] === fp, 'App liest JS-QR mit Code (Groß/klein, Leerzeichen egal)');
const bad = pyRaw([{ op: 'open', text: q2.text, code: 'ABCD-EFGH-234X' }, { op: 'open', text: q2.text }, { op: 'open', text: q1.text, code: q1.code, used: [q1.id] }, { op: 'open', text: q2.text, code: 'ÄBCD-EFGH-2345' }]);
ok(bad.map(x => x.kind).join() === 'code,code,used,code', 'App: falscher/fehlender Code, Umlaut-Code (C-09) und „schon benutzt“ erkannt ' + bad.map(x => x.kind));
ok(kind(() => QB.open(q2.text, 'ÄBCD-EFGH-2345')) === 'code' && kind(() => QB.open(q2.text, 'ABCD-EFGH-2345€')) === 'code', 'Plugin: Code mit Zeichen außer A–Z/0–9 ist ein Fehler (fällt nicht mehr still weg)');
// echtes S1 unter S2: nur S2 abnehmen gibt NICHT den Klartext, erst S1 dazu
{
  const b = body(q2.text), salt = unb64u(b.s), nonce = unb64u(b.n);
  const K = T.argon2id(T.utf8('ABCDEFGH2345'), salt, 3, 64 * 1024, 1, 32);
  const k2 = T.hkdf512(K, salt, T.utf8('Tropfen/qr2/S2'), 32), k1 = T.hkdf512(K, salt, T.utf8('Tropfen/qr2/S1'), 32);
  const unterS2 = T.xcDec(unb64u(b.c), T.utf8(`Tropfen/qr2|${b.id}|${b.exp}`), nonce, k2);
  let roh = null; try { roh = pako.inflate(unterS2); } catch { roh = null; }
  const klar = pako.inflate(new T.S1Daten(k1, T.utf8('Tropfen/qr2')).entschluesseln(unterS2, nonce));
  ok(unterS2 && roh === null && JSON.parse(T.fromUtf8(klar)).s1_master === KR.s1_master, 'unter S2 liegt das echte S1 (ohne S1 kein lesbarer Inhalt)');
}
// alte QRs (v1, auch ohne Code) werden mit klarer Meldung abgelehnt – auf beiden Seiten
{
  const alt = QB.URL_PREFIX + b64u(pako.deflate(T.utf8(JSON.stringify({ v: 1, id: 'aa'.repeat(12), exp: Math.floor(Date.now() / 1000) + 600, b: JSON.parse(T.bundleToJson(KR)) }))));
  let m = ''; try { QB.open(alt); } catch (e) { m = e.message; }
  const [pa] = pyRaw([{ op: 'open', text: alt }]);
  ok(/älteren Tropfen-Version/.test(m) && !pa.ok && /älteren Tropfen-Version/.test(pa.err), 'alter QR (v1) wird in Plugin und App abgelehnt: ' + m);
}
// App erzeugt -> JS öffnet
const [[t3, fp3, c3], [t4, , c4]] = py([{ op: 'make', m: ['P1', 'P2 ö', 'P3', 'hex:' + '0b'.repeat(64)], name: 'Pia' }, { op: 'make', m: ['P1', 'P2 ö', 'P3', ''], name: 'Pia', code: 'QQQQ-2222-QQQQ' }]);
ok(/^[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}$/.test(c3) && c4 === 'QQQQ-2222-QQQQ', 'App-QR hat immer einen Code: ' + c3);
const o3 = QB.open(t3, c3), k3 = T.bundleParse(JSON.stringify(o3.bund), o3.bund.name);
ok(T.fingerprint(k3) === fp3 && k3.name === 'Pia', 'Plugin liest App-QR (gleicher Fingerabdruck)');
ok(kind(() => QB.open(t4)) === 'code' && kind(() => QB.open(t4, 'QQQQ2222QQQR')) === 'code' && QB.open(t4, 'qqqq-2222-qqqq').bund.s1_master === 'P1', 'Plugin: App-QR nur mit richtigem Code');
ok(kind(() => QB.open(t3, c3, [], Date.now() / 1000 + 16 * 60)) === 'expired', 'nach 15 Minuten abgelaufen');
ok(kind(() => QB.open(t3.slice(0, -10), c3)) === 'qr', 'abgeschnittener QR wird abgelehnt');
// QR-Matrix identisch
const [m] = py([{ op: 'matrix', text: q1.text }]);
ok(JSON.stringify(encode(q1.text).map(r => r.map(v => v ? '1' : '0').join(''))) === JSON.stringify(m), `QR-Bild identisch (Version ${(m.length - 17) / 4}, ${m.length}×${m.length})`);
console.log(fails ? `${fails} FEHLER` : 'ALLES OK'); process.exit(fails ? 1 : 0);
