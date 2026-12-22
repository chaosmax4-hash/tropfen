import fs from 'fs'; import { execFileSync } from 'child_process';
import * as T from '../src/core.js'; import * as L from '../src/funk/linkkeys.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
let fails = 0; const ok = (c, n) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const KR = { s1_master: 'Anna-S1 ÄÖÜ', s2_master: 'Kätzchen 2', s3_master: 'drei×Drei', s3_zusatzschluessel: 'Wolke 7' };
const p = JSON.parse(execFileSync('python3', [new URL('./py_lk.py', import.meta.url).pathname, JSON.stringify(KR)]).toString());
const R = n => Uint8Array.from({ length: 32 }, (_, i) => i + n);
const [ek, dk] = L.kemKeygenInternal(R(0), R(32)), [ss, ct] = L.kemEncapsInternal(ek, R(64));
ok(T.hex(ek) === p.ek && T.hex(dk) === p.dk, 'ML-KEM-768 Schlüssel aus Seed wie Python');
ok(T.hex(ss) === p.ss && T.hex(ct) === p.ct, 'ML-KEM-768 Kapsel wie Python');
ok(T.hex(L.kemDecaps(dk, ct)) === p.ss, 'ML-KEM-768 Entkapseln');
const bad = ct.slice(); bad[5] ^= 1; ok(T.hex(L.kemDecaps(dk, bad)) !== p.ss, 'ML-KEM-768 implizite Zurückweisung');
const [dk2, ek2] = L.kemNew(), [s2, c2] = L.kemEncaps(ek2); ok(T.hex(L.kemDecaps(dk2, c2)) === T.hex(s2), 'ML-KEM zufällig: Rundlauf');
// (3.9.2) ML-KEM-1024
const [ek4, dk4] = L.kemKeygenInternal(R(0), R(32), 1024), [ss4, ct4] = L.kemEncapsInternal(ek4, R(64));
ok(ek4.length === 1568 && T.hex(ek4) === p.ek4 && T.hex(dk4) === p.dk4, 'ML-KEM-1024 Schlüssel aus Seed wie Python');
ok(ct4.length === 1568 && T.hex(ss4) === p.ss4 && T.hex(ct4) === p.ct4, 'ML-KEM-1024 Kapsel wie Python');
ok(T.hex(L.kemDecaps(dk4, ct4)) === p.ss4, 'ML-KEM-1024 Entkapseln');
const bad4 = ct4.slice(); bad4[9] ^= 1; ok(T.hex(L.kemDecaps(dk4, bad4)) !== p.ss4, 'ML-KEM-1024 implizite Zurückweisung');
const [dk5, ek5] = L.kemNew(1024), [s5, c5] = L.kemEncaps(ek5); ok(L.kemLevel(ek5.length) === 1024 && T.hex(L.kemDecaps(dk5, c5)) === T.hex(s5), 'ML-KEM-1024 zufällig: Rundlauf');
ok(T.hex(L._x25519(Uint8Array.from({ length: 32 }, (_, i) => 100 + i), (() => { const b = new Uint8Array(32); b[0] = 9; return b; })())) === p.pub, 'X25519 öffentlicher Schlüssel wie cryptography');
const peer = L._x25519(Uint8Array.from({ length: 32 }, (_, i) => 7 + i), (() => { const b = new Uint8Array(32); b[0] = 9; return b; })());
ok(T.hex(L.x25519Shared(Uint8Array.from({ length: 32 }, (_, i) => 100 + i), peer)) === p.sh, 'X25519 gemeinsames Geheimnis wie cryptography');
const lk = new L.LinkKeys(KR);
ok(T.hex(lk.fp) === p.fp && T.hex(lk.prs) === p.prs && lk.kennung === p.kennung && !('kStatic' in lk) && !lk.tagStatic, `LinkKeys (Kennung ${lk.kennung}, CPace-Passwort) wie Python – kein statischer Prüfwert mehr (E2)`);
// (3.9.7, E2) CPace: offizieller Testvektor (draft-irtf-cfrg-cpace, Anhang B.1: X25519, SHA-512) und Zufallsvergleich mit Python
{
  const ci = T.unhex('0b415f696e69746961746f720b425f726573706f6e646572'), sid = T.unhex('7e4b4791d6a8ef019b936c79fb7f2c57');
  const g = L.cpaceGenerator(T.utf8('Password'), ci, sid);
  const ya = T.unhex('21b4f4bd9e64ed355c3eb676a28ebedaf6d8f17bdc365995b319097153044080'), yb = T.unhex('848b0779ff415f0af4ea14df9dd1d3c29ac41d836c7808896c4eba19c51ac40a');
  const Ya = L.x25519Shared(ya, g), Yb = L.x25519Shared(yb, g);
  ok(L.cpaceGeneratorString(T.utf8('Password'), ci, sid).length === 170 && T.hex(g) === 'd04bf6d41f6a289632a2e929fa29bebd51092512a7829fdde7d314b62f05a73f', 'CPace-Generator G wie im Entwurf (Anhang B.1.1)');
  ok(T.hex(Ya) === '1d13c89278cdadd826f6d8d7f887701430f8380ddc17611cdd6dc989ce0c9f32' && T.hex(Yb) === '248cccf6d5cdc3646f0ad593f9e6cef4e69d4945f8372e623512ecea32185623', 'CPace ya·G und yb·G wie im Entwurf');
  ok(T.hex(L.x25519Shared(ya, Yb)) === '5b067effbdc0b2a0e1d907b21ebb25cfedb96a852179a847c37e43ee71322c6b' && T.hex(L.x25519Shared(yb, Ya)) === T.hex(L.x25519Shared(ya, Yb)), 'CPace gemeinsames K wie im Entwurf (beide Seiten)');
  ok(T.hex(L.cpaceLvCat(T.utf8('1234'), T.utf8('5'), new Uint8Array(0), T.utf8('678'))) === '043132333401350003363738', 'lv_cat wie im Entwurf (Anhang A.1.4)');
  const gens = Array.from({ length: 64 }, (_, i) => T.hex(L.cpaceGenerator(new Uint8Array(i % 70).fill(i), L.CPACE_CI, new Uint8Array(i % 23).fill(255 - i))));
  ok(T.hex(lk.cpaceGenerator(Uint8Array.from({ length: 20 }, (_, i) => i))) === p.gen && JSON.stringify(gens) === JSON.stringify(p.gens), '64 CPace-Generatoren (verschiedene Längen) wie Python');
  const [skA, YA] = L.cpaceNew(g), [skB, YB] = L.cpaceNew(g), [skC, YC] = L.cpaceNew(L.cpaceGenerator(T.utf8('Passwort'), ci, sid));
  ok(T.hex(L.x25519Shared(skA, YB)) === T.hex(L.x25519Shared(skB, YA)) && T.hex(L.x25519Shared(skA, YC)) !== T.hex(L.x25519Shared(skC, YA)), 'CPace: gleiches Passwort -> gleiches K, anderes Passwort -> anderes K');
}
const root = Uint8Array.from({ length: 64 }, (_, i) => i), a = new Uint8Array(16).fill(97), b = new Uint8Array(16).fill(98);
ok(L.sasCode(root, a, b) === p.sas && JSON.stringify(L.exchangedBundle(root, a, b)) === JSON.stringify(p.bund), `Vergleichscode ${p.sas} und getauschter Schlüsselbund wie Python`);
ok(T.hex(L.transcript(T.utf8('abc'), new Uint8Array(0), new Uint8Array(300).fill(120))) === p.tr && T.hex(L.sessionOkm(T.utf8('ikm'), T.utf8('tr'))) === p.ok, 'Transkript und Sitzungsschlüssel wie Python');
console.log(`\nLinkKeys: ${fails ? fails + ' FEHLER' : 'ALLE OK'}`); process.exit(fails ? 1 : 0);
