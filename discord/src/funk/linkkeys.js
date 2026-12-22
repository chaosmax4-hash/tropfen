// Schlüssel der Direktverbindung wie tropfen/core/linkkeys.py (+ X25519, ML-KEM-768 nach FIPS 203)
import { LINK_CTX, linkRoot, rootFingerprint, fingerprintText, hkdf512, hmac256, sha256, sha512, sha3_256, sha3_512, shake128, shake256, xcEnc, xcDec, cat, utf8, randomBytes, aesCtrSync, S1Daten } from "../core.js";

export { LINK_CTX, fingerprintText };
export const LINK_CTX2 = utf8("Tropfen3.6/Direktverbindung");
// (3.9.7) Inhalte wie überall IMMER S1 → S2 → S3, jede Schicht mit eigenem Sitzungsschlüssel (wie linkkeys.py):
// S1 = das echte S1 für Daten (1a–1d, S1Daten, Abschnitt = Nonce), S2 = XChaCha20-Poly1305, S3 = AES-256-CTR.
// „schichten“ 2 = echtes S1 (bis 22.12.: 1 = S1 nur als Schlüsselstrom); andere Zahl: Gegenstelle zu alt.
export const LINK_CTX3 = utf8("Tropfen3.9.7/Direktverbindung"), SCHICHTEN = 2;
// (3.9.7, Prüfung E2) gleicher Schlüsselbund per CPace (IETF draft-irtf-cfrg-cpace, X25519 + Elligator 2, SHA-512):
// über die Luft geht nichts mehr, womit ein Mithörer Passwörter offline raten könnte (keine Kennung, kein Prüfwert).
export const PAKE = 1, CPACE_DSI = utf8("CPace255"), CPACE_CI = cat(LINK_CTX3, utf8("/CPace"));
const s3Iv = nonce => sha256(cat(LINK_CTX3, utf8("/S3|"), nonce)).slice(0, 16);
export const TAG_LEN = 16, X25519_LEN = 32, COMMIT_LEN = 32, KEM_EK_LEN = 1184, KEM_CT_LEN = 1088;
export const HAS_X25519 = true, HAS_KEM = true;
const tag16 = (key, data) => hmac256(key, data).slice(0, TAG_LEN);
const ceq = (a, b) => { if (a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a[i] ^ b[i]; return d === 0; };

export class LinkKeys {
  constructor(kr, isPublic = false) {
    this.root = linkRoot(kr);
    this.prs = hkdf512(this.root, new Uint8Array(0), cat(LINK_CTX3, utf8("|cpace-prs")), 32);   // CPace-Passwort (nie über die Luft)
    this.fp = rootFingerprint(this.root);                                                     // nur zur Anzeige (nie über die Luft)
    this.kennung = this.fingerprint = fingerprintText(this.fp);                               // (E4) = Fingerabdruck, wie die App
    this.public = !!isPublic;
    this.name = kr.name || "";
  }
  cpaceGenerator(sid) { return cpaceGenerator(this.prs, CPACE_CI, sid); }
}
export const sessionOkm = (ikm, tr) => hkdf512(ikm, tr, cat(LINK_CTX2, utf8("|session")), 192);
export class LinkSession {
  constructor(okm, initiator) {
    if (okm.length !== 192) throw new Error("Sitzungsschlüssel: falsche Länge");
    this.root = okm.slice(0, 64);
    const macA = okm.slice(64, 96), macB = okm.slice(96, 128), encA = okm.slice(128, 160), encB = okm.slice(160, 192);
    this.initiator = !!initiator;
    [this.macTx, this.macRx] = initiator ? [macA, macB] : [macB, macA];
    [this.encTx, this.encRx] = initiator ? [encA, encB] : [encB, encA];                       // S2
    const lk = hkdf512(this.root, new Uint8Array(0), cat(LINK_CTX3, utf8("|schichten")), 128);
    const s1A = lk.slice(0, 32), s1B = lk.slice(32, 64), s3A = lk.slice(64, 96), s3B = lk.slice(96, 128);
    [this.s1Tx, this.s1Rx] = initiator ? [s1A, s1B] : [s1B, s1A];
    this.s1dTx = new S1Daten(this.s1Tx, cat(LINK_CTX3, utf8("/S1-Daten")));          // Tabellen je Richtung
    this.s1dRx = new S1Daten(this.s1Rx, cat(LINK_CTX3, utf8("/S1-Daten")));
    [this.s3Tx, this.s3Rx] = initiator ? [s3A, s3B] : [s3B, s3A];
  }
  tag(d) { return tag16(this.macTx, d); }
  check(d, t) { return ceq(tag16(this.macRx, d), t); }
  seal(p, aad, nonce) { return aesCtrSync(this.s3Tx, s3Iv(nonce), xcEnc(this.s1dTx.verschluesseln(p, nonce), aad, nonce, this.encTx)); }
  open(c, aad, nonce) {
    const r = xcDec(aesCtrSync(this.s3Rx, s3Iv(nonce), c), aad, nonce, this.encRx);
    if (!r) { const e = new Error("Authentifizierung fehlgeschlagen"); e.crypto = true; throw e; }
    return this.s1dRx.entschluesseln(r, nonce);
  }
}
const u32be = v => Uint8Array.of(v >>> 24, (v >>> 16) & 255, (v >>> 8) & 255, v & 255);
export const transcript = (...parts) => sha256(cat(LINK_CTX2, utf8("|transkript"), ...parts.flatMap(p => [u32be(p.length), p])));
export const commitHash = (nb, xpubB, ekB) => sha256(cat(LINK_CTX2, utf8("|festlegung"), nb, xpubB, ekB));
export function sasCode(root, na, nb) {
  const b = hkdf512(root, cat(na, nb), cat(LINK_CTX2, utf8("|vergleichscode")), 8);
  let v = 0n; for (const x of b) v = (v << 8n) | BigInt(x);
  const s = String(v % 1000000n).padStart(6, "0");
  return s.slice(0, 3) + " " + s.slice(3);
}
const GEN = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
function secretText(seed, groups) {
  let v = 0n; for (const x of seed) v = (v << 8n) | BigInt(x);
  const n = BigInt(GEN.length), out = [];
  for (let i = 0; i < groups * 5; i++) { out.push(GEN[Number(v % n)]); v /= n; }
  const g = []; for (let i = 0; i < out.length; i += 5) g.push(out.slice(i, i + 5).join(""));
  return g.join("-");
}
export function exchangedBundle(root, na, nb) {
  const okm = hkdf512(root, cat(na, nb), cat(LINK_CTX2, utf8("|schluesselbund")), 256);
  return [6, 6, 9, 9].map((g, i) => secretText(okm.slice(i * 64, (i + 1) * 64), g));
}

// ---------- X25519 (RFC 7748) ----------
const P = (1n << 255n) - 19n, A24 = 121665n;
const md = a => { const r = a % P; return r < 0n ? r + P : r; };
function powmod(b, e) { let r = 1n; b = md(b); while (e > 0n) { if (e & 1n) r = r * b % P; b = b * b % P; e >>= 1n; } return r; }
const le2big = b => { let v = 0n; for (let i = b.length - 1; i >= 0; i--) v = (v << 8n) | BigInt(b[i]); return v; };
const big2le = (v, n = 32) => { const o = new Uint8Array(n); for (let i = 0; i < n; i++) { o[i] = Number(v & 255n); v >>= 8n; } return o; };
function x25519(k, u) {
  const kb = Uint8Array.from(k); kb[0] &= 248; kb[31] &= 127; kb[31] |= 64;
  const ks = le2big(kb), ub = Uint8Array.from(u); ub[31] &= 127;
  const x1 = md(le2big(ub));
  let x2 = 1n, z2 = 0n, x3 = x1, z3 = 1n, swap = 0n;
  for (let t = 254n; t >= 0n; t--) {
    const kt = (ks >> t) & 1n; swap ^= kt;
    if (swap) { [x2, x3] = [x3, x2]; [z2, z3] = [z3, z2]; }
    swap = kt;
    const A = md(x2 + z2), AA = A * A % P, B = md(x2 - z2), BB = B * B % P, E = md(AA - BB), C = md(x3 + z3), D = md(x3 - z3);
    const DA = D * A % P, CB = C * B % P;
    x3 = md((DA + CB) ** 2n); z3 = md(x1 * md((DA - CB) ** 2n)); x2 = AA * BB % P; z2 = E * md(AA + A24 * E) % P;
  }
  if (swap) { [x2, x3] = [x3, x2]; [z2, z3] = [z3, z2]; }
  return big2le(x2 * powmod(z2, P - 2n) % P);
}
const BASE = (() => { const b = new Uint8Array(32); b[0] = 9; return b; })();

// ---------- CPace (draft-irtf-cfrg-cpace, Gruppe X25519, Hash SHA-512) – wie tropfen/core/linkkeys.py ----------
// Geprüft gegen den offiziellen Testvektor (Anhang B.1) und Zufallsvergleich mit Python (test/lk_compat.mjs).
const leb128 = n => { const o = []; for (;;) { const b = n & 0x7f; n = Math.floor(n / 128); if (n) o.push(b | 0x80); else { o.push(b); return Uint8Array.from(o); } } };
export const cpaceLvCat = (...parts) => cat(...parts.flatMap(p => [leb128(p.length), p]));
export function cpaceGeneratorString(prs, ci, sid) {
  const zpad = Math.max(0, 128 - leb128(prs.length).length - prs.length - leb128(CPACE_DSI.length).length - CPACE_DSI.length - 1);
  return cpaceLvCat(CPACE_DSI, prs, new Uint8Array(zpad), ci, sid);
}
const A25519 = 486662n;
/** map_to_curve_elligator2 (RFC 9380, 6.7.1; Z = 2) – nur die Montgomery-u-Koordinate */
export function elligator2(u) {
  u = md(u);
  let tv1 = 2n * u * u % P;
  if (tv1 === P - 1n) tv1 = 0n;                                   // Ausnahmefall 1 + 2u² = 0 wie im RFC
  const x1 = md(-A25519 * powmod(tv1 + 1n, P - 2n));              // x1 = -A / (1 + 2u²)
  const gx1 = md(x1 * x1 % P * x1 + A25519 * x1 % P * x1 + x1);   // x1³ + A·x1² + x1
  return gx1 === 0n || powmod(gx1, (P - 1n) / 2n) === 1n ? x1 : md(-x1 - A25519);
}
/** calculate_generator(SHA-512, PRS, CI, sid) -> 32 Byte (u-Koordinate) */
export function cpaceGenerator(prs, ci, sid) {
  const h = sha512(cpaceGeneratorString(prs, ci, sid)).slice(0, 32);
  h[31] &= 0x7f;                                                  // decodeUCoordinate (RFC 7748), 255 Bit
  return big2le(elligator2(le2big(h)));
}
/** [privat, y·G]; Fehler, falls y·G der neutrale Punkt wäre (dann abbrechen) */
export function cpaceNew(g) { const sk = randomBytes(32); return [sk, x25519Shared(sk, g)]; }
export function x25519New() { const sk = randomBytes(32); return [sk, x25519(sk, BASE)]; }
export function x25519Shared(sk, pub) {
  if (pub.length !== 32) throw new Error("X25519: falsche Länge");
  const s = x25519(sk, pub);
  if (!s.some(v => v)) throw new Error("X25519: ungültiger öffentlicher Schlüssel");
  return s;
}
export const _x25519 = x25519;

// ---------- ML-KEM-768 und ML-KEM-1024 (3.9.2) ----------
const N = 256, Q = 3329;
const PAR = { 768: { K: 3, DU: 10, DV: 4 }, 1024: { K: 4, DU: 11, DV: 5 } };
export const KEM1024_EK_LEN = 1568, KEM1024_CT_LEN = 1568;
/** Stufe aus der Länge eines Kapselschlüssels (1184 -> 768, 1568 -> 1024) */
export const kemLevel = n => (n === KEM_EK_LEN ? 768 : n === KEM1024_EK_LEN ? 1024 : null);
const brv7 = i => parseInt(i.toString(2).padStart(7, "0").split("").reverse().join(""), 2);
const pw = (b, e) => { let r = 1; b %= Q; while (e > 0) { if (e & 1) r = r * b % Q; b = b * b % Q; e >>= 1; } return r; };
const ZETAS = Array.from({ length: 128 }, (_, i) => pw(17, brv7(i))), GAMMAS = Array.from({ length: 128 }, (_, i) => pw(17, 2 * brv7(i) + 1)), NINV = 3303;
const mq = x => ((x % Q) + Q) % Q;
function ntt(f) { f = f.slice(); let i = 1; for (let ln = 128; ln >= 2; ln >>= 1) for (let st = 0; st < 256; st += 2 * ln) { const z = ZETAS[i++]; for (let j = st; j < st + ln; j++) { const t = z * f[j + ln] % Q; f[j + ln] = mq(f[j] - t); f[j] = (f[j] + t) % Q; } } return f; }
function intt(f) { f = f.slice(); let i = 127; for (let ln = 2; ln <= 128; ln <<= 1) for (let st = 0; st < 256; st += 2 * ln) { const z = ZETAS[i--]; for (let j = st; j < st + ln; j++) { const t = f[j]; f[j] = (t + f[j + ln]) % Q; f[j + ln] = mq(z * mq(f[j + ln] - t)); } } return f.map(x => x * NINV % Q); }
function pmul(f, g) { const h = new Array(256); for (let i = 0; i < 128; i++) { const a0 = f[2 * i], a1 = f[2 * i + 1], b0 = g[2 * i], b1 = g[2 * i + 1]; h[2 * i] = (a0 * b0 + (a1 * b1 % Q) * GAMMAS[i]) % Q; h[2 * i + 1] = (a0 * b1 + a1 * b0) % Q; } return h; }
const padd = (f, g) => f.map((a, i) => (a + g[i]) % Q), psub = (f, g) => f.map((a, i) => mq(a - g[i]));
function enc(f, d) { const o = new Uint8Array(32 * d); let bit = 0; for (const x of f) { for (let j = 0; j < d; j++, bit++) if ((x >> j) & 1) o[bit >> 3] |= 1 << (bit & 7); } return o; }
function dec(b, d) { const o = new Array(256); let bit = 0; for (let i = 0; i < 256; i++) { let v = 0; for (let j = 0; j < d; j++, bit++) v |= ((b[bit >> 3] >> (bit & 7)) & 1) << j; o[i] = d === 12 ? v % Q : v; } return o; }
const compress = (f, d) => f.map(x => Math.floor((x * 2 ** (d + 1) + Q) / (2 * Q)) & ((1 << d) - 1));
const decompress = (f, d) => f.map(y => Math.floor((Q * y + (1 << (d - 1))) / 2 ** d));
function sampleNtt(seed) {
  for (let n = 504; ; n += 168) {
    const buf = shake128(seed, n), out = [];
    for (let p = 0; out.length < 256 && p + 3 <= buf.length; p += 3) {
      const d1 = buf[p] + 256 * (buf[p + 1] & 15), d2 = (buf[p + 1] >> 4) + 16 * buf[p + 2];
      if (d1 < Q) out.push(d1);
      if (d2 < Q && out.length < 256) out.push(d2);
    }
    if (out.length === 256) return out;
  }
}
function cbd(b) { const f = new Array(256); for (let i = 0; i < 256; i++) { let x = 0, y = 0; for (let j = 0; j < 2; j++) { const bx = 4 * i + j, by = 4 * i + 2 + j; x += (b[bx >> 3] >> (bx & 7)) & 1; y += (b[by >> 3] >> (by & 7)) & 1; } f[i] = mq(x - y); } return f; }
const prf = (s, b) => shake256(cat(s, Uint8Array.of(b)), 128);
const G = c => { const h = sha3_512(c); return [h.slice(0, 32), h.slice(32)]; };
const matrix = (rho, K) => Array.from({ length: K }, (_, i) => Array.from({ length: K }, (_, j) => sampleNtt(cat(rho, Uint8Array.of(j, i)))));
function pkeKeygen(d, lv = 768) {
  const { K } = PAR[lv], [rho, sigma] = G(cat(d, Uint8Array.of(K))), a = matrix(rho, K);
  let n = 0; const s = [], e = [];
  for (let i = 0; i < K; i++) s.push(cbd(prf(sigma, n++)));
  for (let i = 0; i < K; i++) e.push(cbd(prf(sigma, n++)));
  const sh = s.map(ntt), eh = e.map(ntt), th = [];
  for (let i = 0; i < K; i++) { let acc = eh[i]; for (let j = 0; j < K; j++) acc = padd(acc, pmul(a[i][j], sh[j])); th.push(acc); }
  return [cat(...th.map(p => enc(p, 12)), rho), cat(...sh.map(p => enc(p, 12)))];
}
function pkeEncrypt(ek, m, r, lv = 768) {
  const { K, DU, DV } = PAR[lv];
  const th = Array.from({ length: K }, (_, i) => dec(ek.subarray(384 * i, 384 * (i + 1)), 12)), a = matrix(ek.subarray(384 * K, 384 * K + 32), K);
  let n = 0; const y = [], e1 = [];
  for (let i = 0; i < K; i++) y.push(cbd(prf(r, n++)));
  for (let i = 0; i < K; i++) e1.push(cbd(prf(r, n++)));
  const e2 = cbd(prf(r, n)), yh = y.map(ntt), u = [];
  for (let i = 0; i < K; i++) { let acc = new Array(256).fill(0); for (let j = 0; j < K; j++) acc = padd(acc, pmul(a[j][i], yh[j])); u.push(padd(intt(acc), e1[i])); }
  const mu = decompress(dec(m, 1), 1);
  let acc = new Array(256).fill(0); for (let j = 0; j < K; j++) acc = padd(acc, pmul(th[j], yh[j]));
  const v = padd(padd(intt(acc), e2), mu);
  return cat(...u.map(p => enc(compress(p, DU), DU)), enc(compress(v, DV), DV));
}
function pkeDecrypt(dk, c, lv = 768) {
  const { K, DU, DV } = PAR[lv];
  const u = Array.from({ length: K }, (_, i) => decompress(dec(c.subarray(32 * DU * i, 32 * DU * (i + 1)), DU), DU));
  const v = decompress(dec(c.subarray(32 * DU * K, 32 * (DU * K + DV)), DV), DV);
  const sh = Array.from({ length: K }, (_, i) => dec(dk.subarray(384 * i, 384 * (i + 1)), 12));
  let acc = new Array(256).fill(0); for (let j = 0; j < K; j++) acc = padd(acc, pmul(sh[j], ntt(u[j])));
  return enc(compress(psub(v, intt(acc)), 1), 1);
}
export function kemKeygenInternal(d, z, lv = 768) { const [ek, dkp] = pkeKeygen(d, lv); return [ek, cat(dkp, ek, sha3_256(ek), z)]; }
/** [privat, Kapselschlüssel]; lv 1024 = ML-KEM-1024 (NIST-Stufe 5), wenn beide Seiten es können */
export function kemNew(lv = 768) { const seed = randomBytes(64); const [ek, dk] = kemKeygenInternal(seed.slice(0, 32), seed.slice(32), lv); return [dk, ek]; }
function checkEk(ek) {
  const lv = kemLevel(ek.length); if (!lv) throw new Error("ML-KEM: falsche Schlüssellänge");
  for (let i = 0; i < PAR[lv].K; i++) { const blk = ek.subarray(384 * i, 384 * (i + 1)); if (!ceq(enc(dec(blk, 12), 12), blk)) throw new Error("ML-KEM: ungültiger Schlüssel"); }
  return lv;
}
export function kemEncapsInternal(ek, m) { const lv = kemLevel(ek.length) || 768, [kk, r] = G(cat(m, sha3_256(ek))); return [kk, pkeEncrypt(ek, m, r, lv)]; }
export function kemEncaps(ek) { checkEk(ek); return kemEncapsInternal(ek, randomBytes(32)); }
export function kemDecaps(dk, c) {
  const lv = dk.length === 768 * 4 + 96 ? 1024 : 768, { K } = PAR[lv];
  if (c.length !== (lv === 1024 ? KEM1024_CT_LEN : KEM_CT_LEN)) throw new Error("ML-KEM: falsche Kapsellänge");
  const dkp = dk.subarray(0, 384 * K), ek = dk.subarray(384 * K, 768 * K + 32), h = dk.subarray(768 * K + 32, 768 * K + 64), z = dk.subarray(768 * K + 64);
  if (!ceq(sha3_256(ek), h)) throw new Error("ML-KEM: privater Schlüssel beschädigt");
  const m2 = pkeDecrypt(dkp, c, lv), [k2, r2] = G(cat(m2, h)), kbar = shake256(cat(z, c), 32), c2 = pkeEncrypt(ek, m2, r2, lv);
  return ceq(c, c2) ? k2 : kbar;
}
