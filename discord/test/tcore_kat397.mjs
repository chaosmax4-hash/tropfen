// (3.9.7) Sicherheits-Prüfung E9 (Grok): die eigene C-Krypto in wasm/tcore.c (als WebAssembly im Plugin, in der Web-App
// und in der Erweiterung) gegen offizielle Testvektoren (FIPS 180-4, FIPS 202, RFC 4231, RFC 7914, XChaCha20-Poly1305-
// Entwurf A.3.1, Argon2-Referenz) und gegen unabhängige Bibliotheken in Python (py_tcore.py) mit Zufallseingaben aller
// Randlängen (0, 1, 15/16/17, 55/56/57, 63/64/65, 111/112/113, 127/128/129, 135/136/137, 167/168/169, 255/256 ...).
import fs from 'fs'; import { execFileSync } from 'child_process';
import * as T from '../src/core.js';
await T.initCore(fs.readFileSync(new URL('../wasm/tcore.wasm', import.meta.url)));
let fails = 0, n = 0; const ok = (c, m) => { n++; if (!c) { fails++; console.log('FAIL ' + m); } };
const H = T.hex, U = T.unhex, E = s => T.utf8(s);
const KAT = [
  ['SHA-256("abc") FIPS 180-4', () => T.sha256(E('abc')), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'],
  ['SHA-256("") FIPS 180-4', () => T.sha256(E('')), 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'],
  ['SHA-256(448 Bit) FIPS 180-4', () => T.sha256(E('abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq')), '248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1'],
  ['SHA-512("abc") FIPS 180-4', () => T.sha512(E('abc')), 'ddaf35a193617abacc417349ae20413112e6fa4e89a97ea20a9eeee64b55d39a2192992a274fc1a836ba3c23a3feebbd454d4423643ce80e2a9ac94fa54ca49f'],
  ['SHA3-256("abc") FIPS 202', () => T.sha3_256(E('abc')), '3a985da74fe225b2045c172d6bd390bd855f086e3e9d525b46bfe24511431532'],
  ['SHA3-256("") FIPS 202', () => T.sha3_256(E('')), 'a7ffc6f8bf1ed76651c14756a061d662f580ff4de43b49fa82d80a4b80f8434a'],
  ['SHA3-512("abc") FIPS 202', () => T.sha3_512(E('abc')), 'b751850b1a57168a5693cd924b6b096e08f621827444f70d884f5d0240d2712e10e116e9192af3c91a7ec57647e3934057340b4cf408d5a56592f8274eec53f0'],
  ['SHAKE128("", 32) FIPS 202', () => T.shake128(E(''), 32), '7f9c2ba4e88f827d616045507605853ed73b8093f6efbc88eb1a6eacfa66ef26'],
  ['SHAKE256("", 64) FIPS 202', () => T.shake256(E(''), 64), '46b9dd2b0ba88d13233b3feb743eeb243fcd52ea62b81b82b50c27646ed5762fd75dc4ddd8c0f200cb05019d67b592f6fc821c49479ab48640292eacb3b7c4be'],
  ['HMAC-SHA-256 RFC 4231 Fall 1', () => T.hmac256(new Uint8Array(20).fill(11), E('Hi There')), 'b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7'],
  ['HMAC-SHA-512 RFC 4231 Fall 1', () => T.hmac512(new Uint8Array(20).fill(11), E('Hi There')), '87aa7cdea5ef619d4ff0b4241a1d6cb02379f4e2ce4ec2787ad0b30545e17cdedaa833b7d6b8a702038b274eaea3f4e4be9d914eeb61f1702e696c203a126854'],
  ['HMAC-SHA-256 RFC 4231 Fall 2', () => T.hmac256(E('Jefe'), E('what do ya want for nothing?')), '5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843'],
  ['HMAC-SHA-512 RFC 4231 Fall 2', () => T.hmac512(E('Jefe'), E('what do ya want for nothing?')), '164b7a7bfcf819e2e395fbe73b56e0a387bd64222e831fd610270cd7ea2505549758bf75c05a994a6d034f65f8f0e6fdcaeab1a34d4a6b4b636e070a38bce737'],
  ['scrypt RFC 7914 (leer, N=16)', () => T.scrypt(E(''), E(''), 16, 1, 1, 64), '77d6576238657b203b19ca42c18a0497f16b4844e3074ae8dfdffa3fede21442fcd0069ded0948f8326a753a0fc81f17e8d3e0fb2e0d3628cf35e20c38d18906'],
  ['scrypt RFC 7914 (password/NaCl, N=1024)', () => T.scrypt(E('password'), E('NaCl'), 1024, 8, 16, 64), 'fdbabe1c9d3472007856e7190d01e9fe7c6ad7cbc8237830e77376634b3731622eaf30d92e22a3886ff109279d9830dac727afb94a83ee6d8360cbdfa2cc0640'],
  ['Argon2id Referenz (password/somesalt, t=2, 64 MiB)', () => T.argon2id(E('password'), E('somesalt'), 2, 65536, 1, 32), '09316115d5cf24ed5a15a31a3ba326e5cf32edc24702987c02b6566f61913cf7'],
  ['XChaCha20-Poly1305 Entwurf A.3.1', () => T.xcEnc(E("Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, sunscreen would be it."), U('50515253c0c1c2c3c4c5c6c7'), U('404142434445464748494a4b4c4d4e4f5051525354555657'), U('808182838485868788898a8b8c8d8e8f909192939495969798999a9b9c9d9e9f')), 'bd6d179d3e83d43b9576579493c0e939572a1700252bfaccbed2902c21396cbb731c7f1b0b4aa6440bf3a82f4eda7e39ae64c6708c54c216cb96b72e1213b4522f8c9ba40db5d945b11b69b982c1bb9e3f3fac2bc369488f76b2383565d3fff921f9664c97637da9768812f615c68b13b52ec0875924c1c7987947deafd8780acf49']
];
for (const [name, f, exp] of KAT) { const got = H(f()); ok(got === exp, `${name}: ${got.slice(0, 16)}… statt ${exp.slice(0, 16)}…`); }
console.log(`offizielle Testvektoren: ${KAT.length - fails} von ${KAT.length} richtig`);
let seed = 0x7a5c3e1;
const rnd = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const bytes = k => Uint8Array.from({ length: k }, () => Math.floor(rnd() * 256));
const LENS = [0, 1, 2, 15, 16, 17, 31, 32, 33, 55, 56, 57, 63, 64, 65, 111, 112, 113, 127, 128, 129, 135, 136, 137, 167, 168, 169, 255, 256, 1000, 4096];
const jobs = [], mine = [], add = (job, out) => { jobs.push(job); mine.push(H(out)); };
for (const L of LENS) {
  const d = bytes(L), k = bytes([0, 1, 31, 32, 64, 128, 129, 200][L % 8]);        // HMAC-Schlüssel aller Größen, auch über der Blockgröße
  add({ op: 'sha256', d: H(d) }, T.sha256(d)); add({ op: 'sha512', d: H(d) }, T.sha512(d));
  add({ op: 'sha3_256', d: H(d) }, T.sha3_256(d)); add({ op: 'sha3_512', d: H(d) }, T.sha3_512(d));
  const on = [1, 32, 64, 136, 168, 200, 1000][L % 7];
  add({ op: 'shake128', d: H(d), n: on }, T.shake128(d, on)); add({ op: 'shake256', d: H(d), n: on }, T.shake256(d, on));
  add({ op: 'hmac256', k: H(k), d: H(d) }, T.hmac256(k, d)); add({ op: 'hmac512', k: H(k), d: H(d) }, T.hmac512(k, d));
  const salt = bytes(L % 3 === 0 ? 0 : 32), info = bytes(L % 20), hn = [1, 32, 64, 65, 150, 255][L % 6];
  add({ op: 'hkdf512', ikm: H(d), salt: H(salt), info: H(info), n: hn }, T.hkdf512(d, salt, info, hn));
  const key = bytes(32), nonce = bytes(24), aad = bytes(L % 40), c = T.xcEnc(d, aad, nonce, key);
  add({ op: 'xc', m: H(d), aad: H(aad), nonce: H(nonce), key: H(key) }, c);
  const back = T.xcDec(c, aad, nonce, key); ok(back && H(back) === H(d), `XChaCha20-Poly1305 zurück, Länge ${L}`);
  const bad = c.slice(); bad[(L * 7) % bad.length] ^= 1; ok(T.xcDec(bad, aad, nonce, key) === null, `XChaCha20-Poly1305 merkt ein gekipptes Bit, Länge ${L}`);
}
for (const [t, m, p, pl, sl, on] of [[1, 8, 1, 0, 8, 16], [1, 16, 2, 1, 16, 32], [2, 64, 1, 17, 16, 64], [3, 32, 4, 64, 32, 65], [1, 1024, 2, 100, 12, 128]]) {
  const pw = bytes(pl), salt = bytes(sl);
  add({ op: 'argon2id', pw: H(pw), salt: H(salt), t, m, p, n: on }, T.argon2id(pw, salt, t, m, p, on));
}
for (const [N, r, p, pl, sl, on] of [[2, 1, 1, 0, 0, 16], [16, 1, 1, 8, 8, 64], [64, 2, 2, 17, 16, 32], [1024, 8, 1, 33, 32, 64]]) {
  const pw = bytes(pl), salt = bytes(sl);
  add({ op: 'scrypt', pw: H(pw), salt: H(salt), N, r, p, n: on }, T.scrypt(pw, salt, N, r, p, on));
}
const ref = JSON.parse(execFileSync('python3', [new URL('./py_tcore.py', import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 26 }).toString());
let diff = 0;
jobs.forEach((j, i) => { const same = ref[i] === mine[i]; if (!same) diff++; ok(same, `${j.op} (Eingabe ${(j.d || j.m || j.pw || '').length / 2} Byte): WASM ${mine[i].slice(0, 16)}… / Python ${String(ref[i]).slice(0, 16)}…`); });
console.log(`Zufallsvergleich WASM = Python: ${jobs.length - diff} von ${jobs.length} gleich`);
console.log(fails ? `\n${fails} FEHLER` : `\nE9 (tcore.c): ALLE ${n} PRÜFUNGEN OK`);
process.exit(fails ? 1 : 0);
