// Kompatibilität JS <-> Python (Tropfen 3.8.6): Text S1/S2/S3, Kalender, Dateien S2/S3, Schlüsselbund.
import fs from 'fs'; import { execFileSync } from 'child_process';
import * as T from '../src/core.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
const py = jobs => JSON.parse(execFileSync('python3', [new URL('./pyref.py', import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 30 }).toString());
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const DEF = { s1_master: 'A1B2C3D4', s2_master: 'DULLUNGEN', s3_master: 'DACHADUS', s3_zusatzschluessel: 'ÖLLERS55' };
const ANNA = { s1_master: 'Anna-S1 ÄÖÜ', s2_master: 'Kätzchen 2', s3_master: 'drei×Drei', s3_zusatzschluessel: 'hex:' + '0a'.repeat(64), kalender: { aktiv: true, datum: '24.12.2026' } };
const TEXTS = ['Hallo', 'Hallo Welt! Grüße aus München, Straße 12 – ẞ und ß. 😀👍🏽 Ünïcödé', 'A', 'aB', 'XYZxyz 0123456789 ÄÖÜäöü',
  'Ein längerer Text mit vielen Wörtern, damit die Transposition mehrere Spalten nutzt: ' + 'abcdefghijklmnopqrstuvwxyz '.repeat(8),
  '日本語 текст, ελληνικά – ﬁ Ligatur, Ⅻ', 'line1\nline2\ttab'];
const t0 = Date.now();
// S1 deterministisch: identische Ausgabe
for (const kr of [DEF, ANNA]) {
  const r = py(TEXTS.map(text => ({ op: 'enc', until: 1, text, kr })));
  TEXTS.forEach((text, i) => ok(r[i].ok && r[i].r === T.s1Only(text, kr), `S1 gleich wie Python (${kr === DEF ? 'Standard' : 'Anna+Kalender'}): ${JSON.stringify(text.slice(0, 20))}`));
  const back = await Promise.all(TEXTS.map(async (text, i) => (await T.decodeText(r[i].r, kr)).plain === text));
  ok(back.every(Boolean), 'JS entschlüsselt Python-S1');
}
// JS -> Python (S2, S3)
for (const [kr, nm] of [[DEF, 'Standard'], [ANNA, 'Anna']]) {
  for (const u of [2, 3]) {
    const texts = u === 3 ? TEXTS.slice(0, 3) : TEXTS;
    const codes = []; for (const text of texts) codes.push(await T.encodeText(text, kr, u));
    const r = py(codes.map(code => ({ op: 'dec', until: u, code, kr })));
    ok(r.every((x, i) => x.ok && x.r === texts[i]), `JS S${u} -> Python entschlüsselt (${nm}) ${r.filter(x=>!x.ok).map(x=>x.err).join(';')}`);
    ok(codes.every(c => T.guessStage(c) === u), `Stufe ${u} wird ohne Schlüssel erkannt`);
  }
}
// Python -> JS
for (const [kr, nm] of [[DEF, 'Standard'], [ANNA, 'Anna']]) {
  for (const u of [2, 3]) {
    const texts = u === 3 ? TEXTS.slice(0, 2) : TEXTS;
    const r = py(texts.map(text => ({ op: 'enc', until: u, text, kr })));
    let good = true;
    for (let i = 0; i < texts.length; i++) { const d = await T.decodeText(r[i].r, kr); good = good && d.plain === texts[i] && d.stage === u; }
    ok(good, `Python S${u} -> JS entschlüsselt (${nm})`);
  }
}
// falscher Schlüssel
const c3 = await T.encodeText('geheim', DEF, 3);
try { await T.decodeText(c3, ANNA); ok(false, 'falscher Schlüssel'); } catch (e) { ok(e.kind === 'auth', 'S3 falscher Schlüsselbund: sauberer Fehler (' + e.message.slice(0, 40) + '…)'); }
ok(T.guessStage('hallo wie gehts') === 0 && T.guessStage('lol') === 0, 'normaler Chat-Text wird nicht für Tropfen gehalten');
// Längenformel
for (const u of [2, 3]) { const c1 = T.s1Only(TEXTS[1], DEF); const real = (await T.encodeText(TEXTS[1], DEF, u)).length; ok(real <= T.outLength(c1, u), `Längenabschätzung S${u}: ${real} ≤ ${T.outLength(c1, u)}`); }
// Dateien
const big = new Uint8Array(2.5 * 1048576 | 0); for (let i = 0; i < big.length; i++) big[i] = (i * 7) & 255 ^ (i >> 11);
const rnd = T.randomBytes(1048576 + 5);
const FILES = [['leer.txt', new Uint8Array(0)], ['notiz.txt', T.utf8('Hallo Datei äöü\n'.repeat(100))], ['gross.bin', big], ['zufall.mp4', rnd]];
for (const st of [2, 3]) {
  const encs = []; for (const [n, d] of FILES) encs.push(await T.encryptFile(d, n, ANNA, { alt: st }));
  const r = py(encs.map(e => ({ op: 'fdec', data: Buffer.from(e).toString('base64'), kr: ANNA })));
  ok(r.every((x, i) => x.ok && x.r.name === FILES[i][0] && Buffer.from(x.r.data, 'base64').equals(Buffer.from(FILES[i][1]))), `Datei S${st}: JS -> Python (leer, Text, 2,5 MiB, 1 MiB+5 Zufall) ${r.filter(x=>!x.ok).map(x=>x.err).join(';')}`);
  const r2 = py(FILES.map(([n, d]) => ({ op: 'fenc', name: n, stage: st, data: Buffer.from(d).toString('base64'), kr: ANNA })));
  let good = true;
  for (let i = 0; i < FILES.length; i++) { const o = await T.decryptFile(Uint8Array.from(Buffer.from(r2[i].r, 'base64')), ANNA); good = good && o.name === FILES[i][0] && Buffer.from(o.data).equals(Buffer.from(FILES[i][1])); }
  ok(good, `Datei S${st}: Python -> JS`);
  const bad = encs[1].slice(); bad[bad.length - 40] ^= 1;
  try { await T.decryptFile(bad, ANNA); ok(false, 'veränderte Datei'); } catch (e) { ok(true, `Datei S${st}: verändert -> abgelehnt (${e.message.slice(0, 50)}…)`); }
}
// Schlüsselbund
const bj = T.bundleToJson({ ...ANNA, name: 'Anna' });
const rb = py([{ op: 'bundle', json: bj }, { op: 'mkbundle', name: 'Bert', kr: DEF }]);
ok(rb[0].ok && rb[0].r.pw === T.pruefwert(ANNA) && rb[0].r.fp === T.fingerprint(ANNA) && rb[0].r.warn === null && rb[0].r.fp !== rb[0].r.pw,
   `Schlüsselbund aus JS: Python liest ihn ohne Warnung (Prüfsumme, Prüfwert); Fingerabdruck aus der langsamen Ableitung gleich: ${rb[0].r.fp} (E4)`);
const kb = T.bundleParse(rb[1].r, "", true);
ok(kb.name === 'Bert' && kb.s3_zusatzschluessel === 'ÖLLERS55' && !kb.warn && kb.fingerabdruck === T.fingerprint(DEF) && kb.fpv === T.FP_VERSION, 'Schlüsselbund aus Python (mit Name): JS liest ihn');
ok(T.bundleParse(rb[1].r).fingerabdruck === "", 'ohne Wunsch kein (langsamer) Fingerabdruck beim Lesen – z. B. beim Sync');
console.log(`\n${fails ? fails + ' FEHLER' : 'ALLE OK'} (${((Date.now() - t0) / 1000).toFixed(0)} s)`);
process.exit(fails ? 1 : 0);
