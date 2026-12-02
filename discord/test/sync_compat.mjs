// Geräte-Sync JS (src/sync.js) <-> Python (tropfen/data/sync.py)
import fs from 'fs'; import os from 'os'; import path from 'path'; import { execFileSync } from 'child_process';
import * as T from '../src/core.js';
import * as S from '../src/sync.js';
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
for (const n of ['Anna', '  Straße  Nord ', 'ÄÖÜ  Test', 'Funk\trunde 7', 'İstanbul']) ok(py([{ op: 'id', name: n }])[0] === S.itemId(n), 'gleiche Eintrags-ID: ' + JSON.stringify(n));

// PC (Python) -> Discord (JS)
const A = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'sy')), 'schluesselbuende');
const [, blobA, listA] = py([{ op: 'save', dir: A, bunde: [['Anna', 'Anna-S1 Ä', 'Kätzchen 2', 'drei×Drei', 'hex:' + '0a'.repeat(64)], ['Bert', 'B1x', 'B2x', 'B3x', '']] },
  { op: 'export', dir: A, pw: 'Sync-Passwort ÄÖ' }, { op: 'list', dir: A }]);
const dev = S.newDevice();
const st1 = S.merge(S.localState([], dev), S.unseal(unb(blobA), 'Sync-Passwort ÄÖ'));
let { keyrings, stats } = S.applyState(st1, [], dev);
ok(stats.neu === 2 && keyrings.length === 2, 'Plugin übernimmt 2 Bunde vom PC');
ok(JSON.stringify(keyrings.map(k => [k.name, k.fingerabdruck]).sort()) === JSON.stringify(listA), 'gleiche Namen + Fingerabdrücke wie die App');
ok(!S.sameState(S.localState(keyrings, dev, 1), { items: {} }) && Object.values(S.localState(keyrings, dev, 1).items).every(it => it.t !== 1), 'unveränderte Bunde behalten ihre Zeit');

// Discord ändert: Carla neu, Bert gelöscht -> PC
const carla = T.bundleParse(T.bundleToJson({ name: 'Carla', s1_master: 'C1', s2_master: 'C2', s3_master: 'C3', s3_zusatzschluessel: '' })); carla.id = 'c';
keyrings = keyrings.filter(k => k.name !== 'Bert').concat(carla);
const st2 = S.merge(S.localState(keyrings, dev), S.unseal(unb(blobA), 'Sync-Passwort ÄÖ'));
({ keyrings } = S.applyState(st2, keyrings, dev));
const blobJ = S.seal(st2, 'Sync-Passwort ÄÖ');
const [imp, listA2] = py([{ op: 'import', dir: A, pw: 'Sync-Passwort ÄÖ', blob: b64(blobJ) }, { op: 'list', dir: A }]);
ok(JSON.stringify(listA2.map(x => x[0])) === '["Anna","Carla"]', 'PC übernimmt: Carla neu, Bert gelöscht ' + JSON.stringify(imp));
ok(listA2.find(x => x[0] === 'Carla')[1] === carla.fingerabdruck, 'Carla: gleicher Fingerabdruck in der App');
const pyState = py([{ op: 'unseal', blob: b64(blobJ), pw: 'Sync-Passwort ÄÖ' }])[0];
ok(Object.keys(pyState.items).length === 3, 'Python liest JS-Tresor (inkl. Löschvermerk)');

// nochmal zurück: nichts ändert sich mehr (stabil)
const [blobA3] = py([{ op: 'export', dir: A, pw: 'pw' }]);
const st3 = S.merge(S.localState(keyrings, dev), S.unseal(unb(blobA3), 'pw'));
const r3 = S.applyState(st3, keyrings, dev);
ok(r3.stats.neu + r3.stats.geaendert + r3.stats.geloescht === 0, 'Rundreise stabil (keine weiteren Änderungen)');
console.log(fails ? `\n${fails} FEHLER` : '\nalle Sync-Kompatibilitätsprüfungen bestanden');
process.exit(fails ? 1 : 0);
