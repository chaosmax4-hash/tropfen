// Geräte-Sync JS (src/sync.js) <-> Python (tropfen/data/sync.py)
import fs from 'fs'; import os from 'os'; import path from 'path'; import { execFileSync } from 'child_process';
import * as T from '../src/core.js';
import * as S from '../src/sync.js';
import pako from 'pako';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
const py = jobs => { const r = JSON.parse(execFileSync('python3', [new URL('./py_sync.py', import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString()); for (const x of r) if (!x.ok) throw new Error(x.err); return r.map(x => x.r); };
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const b64 = b => Buffer.from(b).toString('base64'), unb = s => new Uint8Array(Buffer.from(s, 'base64'));

// feste Vektoren
const [vec] = py([{ op: 'vec' }]);
ok(S.sameState(S.unseal(unb(vec), 'Vektor'), { items: {} }), 'JS öffnet Python-Vektor');
const jsv = S.seal({ items: {} }, 'Vektor', { salt: Uint8Array.from({ length: 16 }, (_, i) => i), nonce: Uint8Array.from({ length: 24 }, (_, i) => i), t: 1, m: 8192, p: 1 });
ok(b64(jsv) === vec, 'JS-Tresor byte-gleich mit Python (fester Salt/Nonce)');
let threw = false; try { S.unseal(unb(vec), 'falsch'); } catch (e) { threw = e.kind === 'key'; } ok(threw, 'falsches Passwort erkannt');
// (22.12.) Version 2: echtes S1 unter S2; alte Tresore (Version 1, nur S2) öffnen JS und Python weiter
{
  const o = JSON.parse(T.fromUtf8(jsv));
  const head = { format: o.format, v: o.v, kdf: o.kdf, t: o.t, m: o.m, p: o.p, salt: o.salt };
  const salt = unb(o.salt), nonce = unb(o.nonce), K = T.argon2id(T.utf8('Vektor'), salt, 1, 8192, 1, 32);
  const k2 = T.hkdf512(K, salt, T.utf8('Tropfen/sync2/S2'), 32), k1 = T.hkdf512(K, salt, T.utf8('Tropfen/sync2/S1'), 32);
  const unterS2 = T.xcDec(unb(o.ct), T.utf8(S.canon(head)), nonce, k2);
  let roh = true; try { pako.inflate(unterS2); } catch { roh = false; }
  ok(o.v === 2 && unterS2 && !roh && S.sameState(JSON.parse(T.fromUtf8(pako.inflate(new T.S1Daten(k1, T.utf8('Tropfen/sync2')).entschluesseln(unterS2, nonce)))), { items: {} }),
    'Tresor Version 2: unter S2 liegt das echte S1');
  const head1 = { ...head, v: 1 }, st = { items: { [S.itemId('Anna')]: { k: 'bund', name: 'Anna', t: 5, dev: 'ab'.repeat(8), del: false, bund: JSON.parse(T.bundleToJson({ name: 'Anna', s1_master: 'A1 ä', s2_master: 'A2', s3_master: 'A3', s3_zusatzschluessel: '' })) } } };
  ok(Object.keys(S.checkState(st).items).length === 1, 'Prüf-Inhalt: ein gültiger Schlüsselbund');
  const alt = T.utf8(S.canon({ ...head1, nonce: o.nonce, ct: b64(T.xcEnc(pako.deflate(T.utf8(S.canon(st)), { level: 9 }), T.utf8(S.canon(head1)), nonce, K)) }));
  ok(S.sameState(S.unseal(alt, 'Vektor'), st) && S.sameState(py([{ op: 'unseal', blob: b64(alt), pw: 'Vektor' }])[0], st), 'alter Tresor (Version 1) öffnet in JS und Python weiter');
}
for (const n of ['Anna', '  Straße  Nord ', 'ÄÖÜ  Test', 'Funk\trunde 7', 'İstanbul']) ok(py([{ op: 'id', name: n }])[0] === S.itemId(n), 'gleiche Eintrags-ID: ' + JSON.stringify(n));

// PC (Python) -> Discord (JS)
const A = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'sy')), 'schluesselbuende');
const [, blobA, listA] = py([{ op: 'save', dir: A, bunde: [['Anna', 'Anna-S1 Ä', 'Kätzchen 2', 'drei×Drei', 'hex:' + '0a'.repeat(64)], ['Bert', 'B1x', 'B2x', 'B3x', '']] },
  { op: 'export', dir: A, pw: 'Sync-Passwort ÄÖ mit Treppe und Wolke' }, { op: 'list', dir: A }]);
const dev = S.newDevice();
const st1 = S.merge(S.localState([], dev), S.unseal(unb(blobA), 'Sync-Passwort ÄÖ mit Treppe und Wolke'));
let { keyrings, stats } = S.applyState(st1, [], dev);
ok(stats.neu === 2 && keyrings.length === 2, 'Plugin übernimmt 2 Bunde vom PC');
ok(JSON.stringify(keyrings.map(k => [k.name, T.fingerprint(k)]).sort()) === JSON.stringify(listA), 'gleiche Namen + Fingerabdrücke wie die App');
ok(keyrings.every(k => k.fingerabdruck === "" && k.fpv === undefined), 'Sync rechnet keine langsamen Fingerabdrücke (das macht die Oberfläche im Hintergrund – E4)');
ok(!S.sameState(S.localState(keyrings, dev, 1), { items: {} }) && Object.values(S.localState(keyrings, dev, 1).items).every(it => it.t !== 1), 'unveränderte Bunde behalten ihre Zeit');

// Discord ändert: Carla neu, Bert gelöscht -> PC
const carla = T.bundleParse(T.bundleToJson({ name: 'Carla', s1_master: 'C1', s2_master: 'C2', s3_master: 'C3', s3_zusatzschluessel: '' })); carla.id = 'c';
keyrings = keyrings.filter(k => k.name !== 'Bert').concat(carla);
const st2 = S.merge(S.localState(keyrings, dev), S.unseal(unb(blobA), 'Sync-Passwort ÄÖ mit Treppe und Wolke'));
({ keyrings } = S.applyState(st2, keyrings, dev));
const blobJ = S.seal(st2, 'Sync-Passwort ÄÖ mit Treppe und Wolke');
const [imp, listA2] = py([{ op: 'import', dir: A, pw: 'Sync-Passwort ÄÖ mit Treppe und Wolke', blob: b64(blobJ) }, { op: 'list', dir: A }]);
ok(JSON.stringify(listA2.map(x => x[0])) === '["Anna","Carla"]', 'PC übernimmt: Carla neu, Bert gelöscht ' + JSON.stringify(imp));
ok(listA2.find(x => x[0] === 'Carla')[1] === T.fingerprint(carla), 'Carla: gleicher Fingerabdruck in der App');
const pyState = py([{ op: 'unseal', blob: b64(blobJ), pw: 'Sync-Passwort ÄÖ mit Treppe und Wolke' }])[0];
ok(Object.keys(pyState.items).length === 3, 'Python liest JS-Tresor (inkl. Löschvermerk)');

// nochmal zurück: nichts ändert sich mehr (stabil)
const [blobA3] = py([{ op: 'export', dir: A, pw: 'treppe-wolke-geige-salz-mond' }]);
const st3 = S.merge(S.localState(keyrings, dev), S.unseal(unb(blobA3), 'treppe-wolke-geige-salz-mond'));
const r3 = S.applyState(st3, keyrings, dev);
ok(r3.stats.neu + r3.stats.geaendert + r3.stats.geloescht === 0, 'Rundreise stabil (keine weiteren Änderungen)');
console.log(fails ? `\n${fails} FEHLER` : '\nalle Sync-Kompatibilitätsprüfungen bestanden');
process.exit(fails ? 1 : 0);
