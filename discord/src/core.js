// Tropfen-Kern in JavaScript – byte-genau wie Tropfen 3.9 (tropfen/core/*.py, app/jobs.py, core/filecrypt.py,
// data/bundle.py). Schwere Teile (Argon2id, scrypt, Hashes, XChaCha20-Poly1305) laufen als WebAssembly (tcore.c),
// AES-256-CTR kommt aus WebCrypto.
import { Geschuetzt, Huelle, rechner } from "./fehlerschutz.js";
import { atem, Ausgabe, Fluss, quelle } from "./quelle.js";
import * as SIG from "./signatur.js";
import * as ANG from "./angaben.js";
const TE = new TextEncoder();
const TD = new TextDecoder("utf-8", { fatal: true });

export class TropfenError extends Error {
  constructor(msg, kind = "decode") { super(msg); this.kind = kind; }
}

// ---------------- WebAssembly ----------------
let MOD = null, SMALL = null;
export async function initCore(wasmBytes) {
  if (MOD) return;
  MOD = await WebAssembly.compile(wasmBytes);
  SMALL = new WebAssembly.Instance(MOD, {}).exports;
  rechner((daten, n, m, faktoren) => call(SMALL, io => { const o = io.out(m * n); SMALL.rs_zusatz(io.put(daten), n, m, io.put(faktoren), o); return io.get(o, m * n); }));
}
function inst() { return new WebAssembly.Instance(MOD, {}).exports; }   // eigene Instanz -> Speicher wird wieder frei

function call(X, fn) {
  const mark = X.tmark();
  const mem = () => new Uint8Array(X.memory.buffer);
  const io = {
    put(b) { const p = X.talloc(b.length || 1); if (!p) throw new Error("Arbeitsspeicher reicht nicht"); mem().set(b, p); return p; },
    out(n) { const p = X.talloc(n || 1); if (!p) throw new Error("Arbeitsspeicher reicht nicht"); return p; },
    get(p, n) { return mem().slice(p, p + n); },
    wipe(p, n) { mem().fill(0, p, p + n); },
  };
  try { return fn(io); } finally { X.treset(mark); }
}

export const cat = (...a) => {
  let n = 0; for (const x of a) n += x.length;
  const o = new Uint8Array(n); let i = 0;
  for (const x of a) { o.set(x, i); i += x.length; }
  return o;
};
export const utf8 = s => TE.encode(s);
export const fromUtf8 = b => TD.decode(b);
export const hex = b => Array.from(b, x => x.toString(16).padStart(2, "0")).join("");
export const unhex = s => Uint8Array.from(s.match(/../g) || [], h => parseInt(h, 16));
export function randomBytes(n) { const b = new Uint8Array(n); for (let i = 0; i < n; i += 65536) crypto.getRandomValues(b.subarray(i, i + 65536)); return b; }
const u32be = v => Uint8Array.of(v >>> 24, (v >>> 16) & 255, (v >>> 8) & 255, v & 255);
export function u64be(v) { const b = new Uint8Array(8); new DataView(b.buffer).setBigUint64(0, BigInt(v)); return b; }
const xor = (a, b) => { const o = new Uint8Array(a.length); for (let i = 0; i < a.length; i++) o[i] = a[i] ^ b[i]; return o; };
export const eq = (a, b) => { if (a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a[i] ^ b[i]; return d === 0; };

export const sha256 = d => call(SMALL, io => { const o = io.out(32); SMALL.sha256(io.put(d), d.length, o); return io.get(o, 32); });
export const sha512 = d => call(SMALL, io => { const o = io.out(64); SMALL.sha512(io.put(d), d.length, o); return io.get(o, 64); });
export const hmac512 = (k, m) => call(SMALL, io => { const o = io.out(64); SMALL.hmac_sha512(io.put(k), k.length, io.put(m), m.length, o); return io.get(o, 64); });
export const hmac256 = (k, m) => call(SMALL, io => { const o = io.out(32); SMALL.hmac_sha256(io.put(k), k.length, io.put(m), m.length, o); return io.get(o, 32); });
export const hkdf512 = (ikm, salt, info, n) => call(SMALL, io => {
  const o = io.out(n); SMALL.hkdf_sha512(io.put(ikm), ikm.length, io.put(salt), salt.length, io.put(info), info.length, o, n); return io.get(o, n);
});
export const shake256 = (d, n) => call(SMALL, io => { const o = io.out(n); SMALL.shake256(io.put(d), d.length, o, n); return io.get(o, n); });
export const shake128 = (d, n) => call(SMALL, io => { const o = io.out(n); SMALL.shake128(io.put(d), d.length, o, n); return io.get(o, n); });
export const sha3_256 = d => call(SMALL, io => { const o = io.out(32); SMALL.sha3_256(io.put(d), d.length, o); return io.get(o, 32); });
export const sha3_512 = d => call(SMALL, io => { const o = io.out(64); SMALL.sha3_512(io.put(d), d.length, o); return io.get(o, 64); });
export const xcEnc = (m, aad, nonce, key) => call(SMALL, io => {
  const o = io.out(m.length + 16);
  SMALL.xc_enc(io.put(m), m.length, io.put(aad), aad.length, io.put(nonce), io.put(key), o); return io.get(o, m.length + 16);
});
export const xcDec = (c, aad, nonce, key) => call(SMALL, io => {
  if (c.length < 16) return null;
  const o = io.out(c.length - 16);
  const r = SMALL.xc_dec(io.put(c), c.length, io.put(aad), aad.length, io.put(nonce), io.put(key), o);
  return r === 0 ? io.get(o, c.length - 16) : null;
});
/** HMAC-SHA-512 im Datenstrom (Datei-Prüfsumme Stufe 3) */
export class Hmac512 {
  constructor(key) {
    this.X = SMALL; this.ctx = new Uint8Array(0);
    call(SMALL, io => { const c = io.out(SMALL.hmac512_size()); SMALL.hmac512_init(c, io.put(key), key.length); this.ctx = io.get(c, SMALL.hmac512_size()); });
  }
  update(d) {
    call(SMALL, io => { const c = io.put(this.ctx); SMALL.hmac512_update(c, io.put(d), d.length); this.ctx = io.get(c, this.ctx.length); });
    return this;
  }
  digest() { return call(SMALL, io => { const c = io.put(this.ctx), o = io.out(64); SMALL.hmac512_final(c, o); return io.get(o, 64); }); }
}
/** SHA-512 im Datenstrom (Inhalt einer unterschriebenen Datei) */
export class Sha512 {
  constructor() { this.ctx = call(SMALL, io => { const n = SMALL.sha512_size(), c = io.out(n); SMALL.sha512_start(c); return io.get(c, n); }); }
  update(d) { this.ctx = call(SMALL, io => { const c = io.put(this.ctx); SMALL.sha512_weiter(c, io.put(d), d.length); return io.get(c, this.ctx.length); }); return this; }
  digest() { return call(SMALL, io => { const c = io.put(this.ctx), o = io.out(64); SMALL.sha512_ende(c, o); return io.get(o, 64); }); }
}
/** SHA-256 in Stücken (Prüfsumme des Originals, aufgeteilte Dateien) */
export class Sha256 {
  constructor() { this.ctx = call(SMALL, io => { const n = SMALL.sha256_size(), c = io.out(n); SMALL.sha256_start(c); return io.get(c, n); }); }
  update(d) { this.ctx = call(SMALL, io => { const c = io.put(this.ctx); SMALL.sha256_weiter(c, io.put(d), d.length); return io.get(c, this.ctx.length); }); return this; }
  digest() { return call(SMALL, io => { const c = io.put(this.ctx), o = io.out(32); SMALL.sha256_ende(c, o); return io.get(o, 32); }); }
}
/** Ed25519 (RFC 8032): öffentlicher Teil, unterschreiben, prüfen – geheim: 32 Byte */
export const edPk = geheim => call(SMALL, io => { const g = io.put(geheim), o = io.out(32); SMALL.ed25519_pk(g, o); io.wipe(g, 32); return io.get(o, 32); });
export const edSign = (m, geheim) => call(SMALL, io => { const g = io.put(geheim), o = io.out(64); SMALL.ed25519_sign(io.put(m), m.length, g, o); io.wipe(g, 32); return io.get(o, 64); });
export const edVerify = (m, pk, sig) => pk.length === 32 && sig.length === 64 && call(SMALL, io => SMALL.ed25519_verify(io.put(m), m.length, io.put(pk), io.put(sig)) === 1);
export function argon2id(pw, salt, t, m, p, n) {
  const X = inst();
  return call(X, io => {
    const o = io.out(n);
    const r = X.argon2id(io.put(pw), pw.length, io.put(salt), salt.length, t, m, p, o, n);
    if (r !== 0) throw new TropfenError(`Argon2id (${m >> 10} MiB) braucht mehr freien Arbeitsspeicher.`, "mem");
    return io.get(o, n);
  });
}
export function scrypt(pw, salt, N, r, p, n) {
  const X = inst();
  return call(X, io => {
    const o = io.out(n);
    const rc = X.scrypt(io.put(pw), pw.length, io.put(salt), salt.length, N, r, p, o, n);
    if (rc !== 0) throw new TropfenError("scrypt braucht mehr freien Arbeitsspeicher.", "mem");
    return io.get(o, n);
  });
}
export async function aesCtr(key, iv16, data) {
  const k = await crypto.subtle.importKey("raw", key, "AES-CTR", false, ["encrypt"]);
  return new Uint8Array(await crypto.subtle.encrypt({ name: "AES-CTR", counter: iv16, length: 128 }, k, data));
}

// (3.9.7) AES-256-CTR synchron und in konstanter Zeit – für die Direktverbindung (S3-Schicht), die blockweise synchron
// ver- und entschlüsselt (WebCrypto gibt es nur asynchron). Keine Tabellen: die S-Box wird je Byte als Inverses in
// GF(2^8) (x^254) plus affiner Abbildung gerechnet, ohne datenabhängige Sprünge oder Speicherzugriffe – so verrät die
// Laufzeit nichts über Schlüssel oder Daten. Langsam (einige 10 KB/s), für die Direktverbindung (wenige kB/s) reicht es.
// Geprüft gegen FIPS-197 und WebCrypto (test/aes_sync.mjs).
function gfMul(a, b) {
  let p = 0;
  for (let i = 0; i < 8; i++) {
    p ^= -(b & 1) & a;
    a = ((a << 1) ^ (-((a >> 7) & 1) & 0x1b)) & 0xff;
    b >>= 1;
  }
  return p & 0xff;
}
function gfSbox(x) {
  const x2 = gfMul(x, x), x4 = gfMul(x2, x2), x8 = gfMul(x4, x4), x16 = gfMul(x8, x8), x32 = gfMul(x16, x16),
    x64 = gfMul(x32, x32), x128 = gfMul(x64, x64);
  const inv = gfMul(gfMul(gfMul(x2, x4), gfMul(x8, x16)), gfMul(gfMul(x32, x64), x128));    // x^254 = x^-1 (0 → 0)
  const r = v => ((inv << v) | (inv >> (8 - v))) & 0xff;
  return inv ^ r(1) ^ r(2) ^ r(3) ^ r(4) ^ 0x63;
}
function aes256Keys(key) {
  const w = new Uint8Array(240);
  w.set(key);
  let rcon = 1;
  for (let i = 32; i < 240; i += 4) {
    let t0 = w[i - 4], t1 = w[i - 3], t2 = w[i - 2], t3 = w[i - 1];
    if (i % 32 === 0) {
      [t0, t1, t2, t3] = [gfSbox(t1) ^ rcon, gfSbox(t2), gfSbox(t3), gfSbox(t0)];
      rcon = gfMul(rcon, 2);
    } else if (i % 32 === 16) {
      [t0, t1, t2, t3] = [gfSbox(t0), gfSbox(t1), gfSbox(t2), gfSbox(t3)];
    }
    w[i] = w[i - 32] ^ t0; w[i + 1] = w[i - 31] ^ t1; w[i + 2] = w[i - 30] ^ t2; w[i + 3] = w[i - 29] ^ t3;
  }
  return w;
}
function aes256Block(w, inp) {
  const s = new Uint8Array(16), t = new Uint8Array(16);
  for (let i = 0; i < 16; i++) s[i] = inp[i] ^ w[i];
  for (let r = 1; r <= 14; r++) {
    for (let i = 0; i < 16; i++) s[i] = gfSbox(s[i]);                                   // SubBytes
    for (let c = 0; c < 4; c++) for (let row = 0; row < 4; row++) t[4 * c + row] = s[4 * ((c + row) % 4) + row];   // ShiftRows
    if (r < 14) {
      for (let c = 0; c < 4; c++) {                                                      // MixColumns
        const a0 = t[4 * c], a1 = t[4 * c + 1], a2 = t[4 * c + 2], a3 = t[4 * c + 3];
        s[4 * c] = gfMul(a0, 2) ^ gfMul(a1, 3) ^ a2 ^ a3;
        s[4 * c + 1] = a0 ^ gfMul(a1, 2) ^ gfMul(a2, 3) ^ a3;
        s[4 * c + 2] = a0 ^ a1 ^ gfMul(a2, 2) ^ gfMul(a3, 3);
        s[4 * c + 3] = gfMul(a0, 3) ^ a1 ^ a2 ^ gfMul(a3, 2);
      }
    } else s.set(t);
    for (let i = 0; i < 16; i++) s[i] ^= w[16 * r + i];                                  // AddRoundKey
  }
  return s;
}
export function aesCtrSync(key, iv16, data) {
  if (key.length !== 32 || iv16.length !== 16) throw new TropfenError("AES-256-CTR: Schlüssel 32 Byte, IV 16 Byte.", "input");
  const w = aes256Keys(key), ctr = Uint8Array.from(iv16), out = new Uint8Array(data.length);
  for (let off = 0; off < data.length; off += 16) {
    const ks = aes256Block(w, ctr);
    for (let i = 0; i < 16 && off + i < data.length; i++) out[off + i] = data[off + i] ^ ks[i];
    for (let i = 15; i >= 0; i--) { ctr[i] = (ctr[i] + 1) & 0xff; if (ctr[i] !== 0) break; }   // Zähler (128 Bit, wie WebCrypto length 128)
  }
  return out;
}

// ---------------- Grundbausteine (primitives.py) ----------------
export function lp(...parts) {
  return cat(...parts.flatMap(p => [u32be(p.length), p]));
}
// (3.9.7, Grok C-12) einzelne Ersatzzeichen (Surrogate): TextEncoder machte still „�“ daraus – andere Schlüssel als in
// Python. Jetzt überall dieselbe Meldung (wie primitives.ohne_ersatzzeichen).
export function ohneErsatzzeichen(s, was = "Text") {
  const m = /[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/.exec(s || "");
  if (m) {
    const i = Array.from(s.slice(0, m.index)).length + 1, u = m[0].charCodeAt(0).toString(16).toUpperCase().padStart(4, "0");
    if (was === "Eingabe") throw new TropfenError(`Eingabe: ungültiges Zeichen an Stelle ${i} (ein einzelnes Ersatzzeichen U+${u}, z. B. aus einer kaputten Zwischenablage) – bitte neu tippen oder neu einfügen.`, "input");
    if (was === "Master/Schlüssel") throw new TropfenError(`Master/Schlüssel: ungültiges Zeichen an Stelle ${i} (ein einzelnes Ersatzzeichen U+${u}, z. B. aus einer kaputten Zwischenablage) – bitte neu tippen oder neu einfügen.`, "input");
    throw new TropfenError(`Text: ungültiges Zeichen an Stelle ${i} (ein einzelnes Ersatzzeichen U+${u}, z. B. aus einer kaputten Zwischenablage) – bitte neu tippen oder neu einfügen.`, "input");
  }
  return s;
}
export const nfkc = s => utf8(ohneErsatzzeichen(s || "", "Master/Schlüssel").normalize("NFKC"));

export class KeyStream {
  constructor(key, label = "") { this.prefix = cat(utf8("Tropfen3/KeyStream|"), lp(utf8(label), key)); this.ctr = 0; this.buf = new Uint8Array(0); this.pos = 0; }
  take(n) {
    while (this.buf.length - this.pos < n) {
      const blk = shake256(cat(this.prefix, u64be(this.ctr)), 272); this.ctr++;
      this.buf = cat(this.buf.subarray(this.pos), blk); this.pos = 0;
    }
    const o = this.buf.subarray(this.pos, this.pos + n); this.pos += n; return o;
  }
  randbelow(n) {
    const lim = 0x100000000 - (0x100000000 % n);
    for (;;) { const b = this.take(4); const v = ((b[0] << 24) | (b[1] << 16) | (b[2] << 8) | b[3]) >>> 0; if (v < lim) return v % n; }
  }
  shuffle(x) { for (let i = x.length - 1; i > 0; i--) { const j = this.randbelow(i + 1); const t = x[i]; x[i] = x[j]; x[j] = t; } }
}

// ---------------- (3.9.7) S1 für DATEN wie tropfen/core/s1daten.py ----------------
// Die echten vier S1-Schritte: 1a Lexikon (jedes Byte = ein Zeichen aus
// Tropfens 256-Zeichen-Datenalphabet), 1b Permutation, 1c Digraph aus dem QWERTZ-Halbalphabet „qwertzuiopasdfgh“,
// 1d Feistel (10 Runden über Z16), Spalten-Transposition (5–12 Spalten) und Maske je Abschnitt. Gleiche Länge, keine
// Füllpaare, kein Kalender (Sektoren/Funk-Blöcke/QR müssen gleich groß bleiben). Prüfwerte: tests/vectors/s1daten.json.
const S1D_CONTEXT = utf8("Tropfen3.9.7/S1-Daten");
const S1D_LEX = Uint8Array.from("a7aba8a6a4aca5a9aeafa3b1aab2b5b4b3b0fba1adb7b8b6a2a0fdfefffc9f969798999a9b9c9d9e343a2835373d382c3233243627292a2b2d2e2f3c3b26392531300a0b0c0d0e0f101112131415161718191a1b1c1d1e1f2021222300010203040506070809b9cf3e54806af8bad03f55816be5bbd14056826cf5bcd24157836df1bdd34258846ee7bed44359856febbfd5535a8670f6c0d6445b8771efc1d7455c8872ecc2d8465d8973fac3d9475f8a74e9c4da485e8b75f2c5db49608c76eac6dc4a628d77e6c7dd4b618e78e8c8de4c648f79f0c9df4d63907af3cae04e65917beecbe14f66927cf9cce25068937dedcde35167947ef4cee45269957ff7".match(/../g), h => parseInt(h, 16));
const hexOf = b => Array.from(b, x => x.toString(16).padStart(2, "0")).join("");
export class S1Daten {
  constructor(root, kontext = new Uint8Array(0)) {
    if (!root || root.length < 16) throw new Error("S1 (Daten): Schlüssel zu kurz");
    const sub = lab => hkdf512(root, S1D_CONTEXT, lp(S1D_CONTEXT, utf8(lab), kontext), 32);
    const perm = Array.from({ length: 256 }, (_, i) => i); new KeyStream(sub("1b-perm")).shuffle(perm);       // 1b
    const dg = Array.from({ length: 256 }, (_, i) => i); new KeyStream(sub("1c-digraph")).shuffle(dg);      // 1c
    const kf = new KeyStream(sub("1d-feistel")), F = [];
    for (let r = 0; r < 10; r++) { const row = []; for (let j = 0; j < 16; j++) row.push(kf.randbelow(16)); F.push(row); }
    this.T = new Uint8Array(256); this.Ti = new Uint8Array(256);
    for (let b = 0; b < 256; b++) {
      const d = dg[perm[S1D_LEX[b]]]; let L = d >> 4, R = d & 15;                                           // 1a → 1b → 1c
      for (const Fr of F) { const t = (L + Fr[R]) % 16; L = R; R = t; }                                      // 1d Feistel
      this.T[b] = (L << 4) | R;
    }
    for (let b = 0; b < 256; b++) this.Ti[this.T[b]] = b;
    this.kTrans = sub("1d-transpo"); this.kMask = sub("1d-mask"); this.tab = cat(this.T, this.Ti, this.kTrans, this.kMask);
  }
  /** Derselbe Weg in WebAssembly (wasm/tcore.c s1_daten) – null: Das kann es nicht, dann rechnet JavaScript */
  _schnell(d, ab, ent) {
    if (ab.length > 16 || d.length < 32) return null;
    return call(SMALL, io => { const t = io.put(this.tab), o = io.out(d.length), r = SMALL.s1_daten(t, io.put(ab), ab.length, d.length, io.put(d), o, ent ? 1 : 0); io.wipe(t, 576); return r ? null : io.get(o, d.length); });
  }
  _spalten(n, ab) {
    const ks = new KeyStream(this.kTrans, `abschnitt=${hexOf(ab)}|n=${n}`);
    const cols = 5 + ks.randbelow(8), perm = Array.from({ length: cols }, (_, i) => i); ks.shuffle(perm);
    return [cols, perm];
  }
  verschluesseln(data, ab, schnell = true) {
    const n = data.length; if (!n) return new Uint8Array(0);
    const f = schnell && this._schnell(data, ab, false); if (f) return f;
    const [cols, perm] = this._spalten(n, ab), m = new KeyStream(this.kMask, `abschnitt=${hexOf(ab)}`).take(n);
    const out = new Uint8Array(n); let k = 0;
    for (const c of perm) for (let j = c; j < n; j += cols) {                                             // 1d Transposition
      const z = this.T[data[j]], mk = m[k];                                                                // 1a–1d Tabelle
      out[k++] = ((((z >> 4) + (mk >> 4)) & 15) << 4) | (((z & 15) + (mk & 15)) & 15);                      // 1d Maske
    }
    return out;
  }
  entschluesseln(data, ab, schnell = true) {
    const n = data.length; if (!n) return new Uint8Array(0);
    const f = schnell && this._schnell(data, ab, true); if (f) return f;
    const [cols, perm] = this._spalten(n, ab), m = new KeyStream(this.kMask, `abschnitt=${hexOf(ab)}`).take(n);
    const out = new Uint8Array(n); let k = 0;
    for (const c of perm) for (let j = c; j < n; j += cols) {
      const z = data[k], mk = m[k++];
      out[j] = this.Ti[((((z >> 4) - (mk >> 4)) & 15) << 4) | (((z & 15) - (mk & 15)) & 15)];
    }
    return out;
  }
}

// ---------------- Schlüsselableitung (kdf.py, keys.py) ----------------
export const KDF_ROOT_A2 = [2, 128000, 4], KDF_ROOT_SCRYPT = [1 << 17, 8, 1];
export const KDF_S3_A2 = [4, 327680, 4], KDF_S3_SCRYPT = [1 << 17, 8, 1];
export function kdfChain(secret, salt, label, a2, sc) {
  const a = argon2id(lp(label, secret), salt, a2[0], a2[1], a2[2], 64);
  const s = scrypt(lp(label, a, secret), salt, sc[0], sc[1], sc[2], 64);
  return hkdf512(cat(a, s), salt, cat(utf8("Tropfen3/kdf|"), label), 64);
}
const ROOTS = new Map();
export function kdfRoot(stage, master) {
  const ck = stage + "\u0000" + master;
  if (ROOTS.has(ck)) return ROOTS.get(ck);
  const label = utf8("Tropfen3/" + stage);
  const r = kdfChain(nfkc(master), sha256(cat(label, utf8("/salt"))).slice(0, 16), label, KDF_ROOT_A2, KDF_ROOT_SCRYPT);
  if (ROOTS.size > 32) ROOTS.delete(ROOTS.keys().next().value);
  ROOTS.set(ck, r);
  return r;
}
/** (3.9.7, Grok E1) Wurzel S2 ab Generation 4: Salt aus Master S1, also je Schlüsselbund ein anderer (Begründung: kdf.py) */
export function kdfRoot2(master2, master1) {
  const ck = "S2v4\u0000" + master2 + "\u0000" + master1;
  if (ROOTS.has(ck)) return ROOTS.get(ck);
  const label = utf8("Tropfen4/S2");
  const r = kdfChain(nfkc(master2), sha256(cat(label, utf8("/salt|"), lp(nfkc(master1)))).slice(0, 16), label, KDF_ROOT_A2, KDF_ROOT_SCRYPT);
  if (ROOTS.size > 32) ROOTS.delete(ROOTS.keys().next().value);
  ROOTS.set(ck, r);
  return r;
}
export function forgetKeys() { ROOTS.clear(); S3KEYS.clear(); S1CACHE.clear(); }

export function parseExtra(text) {
  if (!text) return null;
  const t = text.trim();
  for (const pre of ["hex:", "datei:"]) {
    if (t.toLowerCase().startsWith(pre)) {
      const body = t.slice(pre.length).replace(/\s+/g, "");
      if (/[^0-9a-fA-F]/.test(body)) throw new TropfenError(`Zusatzschlüssel: nach „${pre}“ dürfen nur Hex-Zeichen (0–9, a–f) folgen.`, "input");
      if (body.length !== 128) throw new TropfenError(`Zusatzschlüssel: nach „${pre}“ müssen genau 128 Hex-Zeichen (64 Byte) folgen, gefunden: ${body.length}.`, "input");
      return unhex(body);
    }
  }
  return sha512(cat(utf8("Tropfen3/S3/zusatz|"), nfkc(text)));
}
export function s3Secret(m3, extra) {
  return sha512(cat(utf8("Tropfen3/S3/secret|"), lp(nfkc(m3), extra ? cat(Uint8Array.of(1), extra) : Uint8Array.of(0))));
}

// ---------------- QWERTZ32 (codec.py) ----------------
export const Q32 = "qwertzuiopasdfghjklyxcvbnm234567";
const Q32D = new Map(Array.from(Q32, (c, i) => [c, i]));
export function b32Encode(data) {
  const n = data.length * 8; if (!n) return "";
  const nchars = Math.ceil(n / 5); let out = "", acc = 0, bits = 0;
  for (const b of data) { acc = (acc << 8) | b; bits += 8; while (bits >= 5) { bits -= 5; out += Q32[(acc >>> bits) & 31]; } acc &= (1 << bits) - 1; }
  if (bits) out += Q32[(acc << (5 - bits)) & 31];
  if (out.length !== nchars) throw new Error("b32");
  return out;
}
export function b32Decode(s, stripForeign = true) {
  const vals = [];
  for (const ch of s) {
    const v = Q32D.get(ch);
    if (v !== undefined) vals.push(v);
    else if (/\s/u.test(ch) || stripForeign) continue;
    else throw new TropfenError(`Ungültiges QWERTZ32-Zeichen: ${ch}`);
  }
  const nbytes = Math.floor(vals.length * 5 / 8), out = new Uint8Array(nbytes);
  let acc = 0, bits = 0, k = 0;
  for (const v of vals) { acc = (acc << 5) | v; bits += 5; if (bits >= 8) { bits -= 8; if (k < nbytes) out[k++] = (acc >>> bits) & 255; } acc &= (1 << bits) - 1; }
  return out;
}

// ---------------- S1 (s1.py) ----------------
const SHIFT = "⇧";
const LOWER_MAP = { a: "⚘", b: "⚱", c: "⚚", d: "⚗", e: "⚓", f: "⚿", g: "⚖", h: "⚛", i: "✧", j: "✲", k: "⚑", l: "✶", m: "⚡", n: "✷", o: "⟁", p: "✺",
  q: "✹", r: "✵", s: "𓂀", t: "◇", u: "✦", v: "⬤", w: "⬥", x: "⬣", y: "◌", z: "◆" };
const EXTRA_MAP = { "ä": "🜁", "ö": "🜄", "ü": "🜆", "ß": "𝔖" };
const DIGIT_MAP = { 0: "⓿", 1: "①", 2: "②", 3: "③", 4: "④", 5: "⑤", 6: "⑥", 7: "⑦", 8: "⑧", 9: "⑨" };
const ENCODE_LET = new Map([...Object.entries(LOWER_MAP), ...Object.entries(EXTRA_MAP)]);
const DECODE_LET = new Map([...ENCODE_LET].map(([k, v]) => [v, k]));
const DIGITS = new Map(Object.entries(DIGIT_MAP));
const DECODE_DIG = new Map([...DIGITS].map(([k, v]) => [v, k]));
const LETTER_ALPHA = [...ENCODE_LET.values()];
const DIGIT_ALPHA = [...DIGITS.values()];
const QWERTZ = Array.from("qwertzuiopasdfghjklyxcvbnm");
const RESERVED = new Set([SHIFT, ...DECODE_LET.keys(), ...DECODE_DIG.keys()]);
const LETTER_SYMS = new Set(LETTER_ALPHA);
const isAsciiLetter = c => c.length === 1 && ((c >= "a" && c <= "z") || (c >= "A" && c <= "Z"));
const isAsciiUpper = c => c.length === 1 && c >= "A" && c <= "Z";
const upper1 = c => (c === "ß" ? "ẞ" : c.toUpperCase());
const mod26 = x => ((x % 26) + 26) % 26;

export function lexEncode(text) {
  const cps = Array.from(text);
  const bad = [...new Set(cps.filter(c => RESERVED.has(c)))].sort();
  if (bad.length) throw new TropfenError("Der Text enthält reservierte Tropfen-Symbole, die beim Entschlüsseln nicht von verschlüsselten Zeichen unterscheidbar wären: " + bad.join(" "), "input");
  let out = "";
  for (const ch of cps) {
    const lo = ch.toLowerCase();
    if (ENCODE_LET.has(lo)) {
      if (ch === lo) out += ENCODE_LET.get(lo);
      else if (ch === upper1(lo)) out += SHIFT + ENCODE_LET.get(lo);
      else out += ch;
    } else if (DIGITS.has(ch)) out += DIGITS.get(ch);
    else out += ch;
  }
  return out;
}
export function lexDecode(code) {
  const c = Array.from(code); let out = "";
  for (let i = 0; i < c.length;) {
    if (c[i] === SHIFT && i + 1 < c.length && DECODE_LET.has(c[i + 1])) { out += upper1(DECODE_LET.get(c[i + 1])); i += 2; continue; }
    out += DECODE_LET.get(c[i]) ?? DECODE_DIG.get(c[i]) ?? c[i]; i++;
  }
  return out;
}
export function calDayFrom(kal) {
  // Kalender aus dem Schlüsselbund: {aktiv, datum} -> fortlaufende Tagesnummer (date.toordinal) oder 0
  if (!kal || !kal.aktiv) return 0;
  const s = (kal.datum || "").trim();
  let m = s.match(/^(\d{4})-(\d{2})-(\d{2})(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$/), y, mo, d;
  if (m) { y = +m[1]; mo = +m[2]; d = +m[3]; }
  else if ((m = s.match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$/))) { y = +m[3]; mo = +m[2]; d = +m[1]; }
  else throw new TropfenError("Kalender ist aktiv, aber das Datum ist nicht lesbar (YYYY-MM-DD oder DD.MM.YYYY).", "input");
  // (3.9.7) setUTCFullYear statt Date.UTC: Date.UTC macht aus den Jahren 0–99 1900–1999 – Python nimmt sie wörtlich
  const dt = new Date(0); dt.setUTCFullYear(y, mo - 1, d);
  if (y < 1 || dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) throw new TropfenError("Kalender: ungültiges Datum.", "input");
  return Math.round(dt.getTime() / 86400000) + 719163;
}

function splitLetterChunks(cps) {
  const res = []; let buf = [], isL = null;
  for (const ch of cps) {
    const cur = isAsciiLetter(ch);
    if (isL === null) isL = cur;
    if (cur === isL) buf.push(ch); else { res.push([isL, buf]); buf = [ch]; isL = cur; }
  }
  if (buf.length) res.push([isL, buf]);
  return res;
}
function chunkToPairs(seg) {
  const res = [];
  for (let i = 0; i + 1 < seg.length; i += 2) res.push([seg[i].toLowerCase(), seg[i + 1].toLowerCase(), isAsciiUpper(seg[i]), isAsciiUpper(seg[i + 1])]);
  if (seg.length % 2) res.push([seg[seg.length - 1].toLowerCase(), null, isAsciiUpper(seg[seg.length - 1]), false]);
  return res;
}
function pairsToText(pairs) {
  let o = "";
  for (const [a, b, au, bu] of pairs) { o += au ? a.toUpperCase() : a; if (b !== null) o += bu ? b.toUpperCase() : b; }
  return o;
}
const S1_CONTEXT = utf8("Tropfen3/S1");
const S1CACHE = new Map();
export class S1Keys {
  constructor(root, day) {
    const sub = lab => hkdf512(root, S1_CONTEXT, lp(S1_CONTEXT, utf8(lab), utf8(String(day))), 32);
    this.day = day;
    const ks = new KeyStream(sub("1b-perm"));
    const L = LETTER_ALPHA.slice(); ks.shuffle(L); const D = DIGIT_ALPHA.slice(); ks.shuffle(D);
    this.permEnc = new Map([...LETTER_ALPHA.map((s, i) => [s, L[i]]), ...DIGIT_ALPHA.map((s, i) => [s, D[i]])]);
    this.permDec = new Map([...this.permEnc].map(([k, v]) => [v, k]));
    const shift = day % 26;
    this.alph = QWERTZ.slice(shift).concat(QWERTZ.slice(0, shift));
    this.L2I = new Map(this.alph.map((c, i) => [c, i]));
    const dg = []; for (const a of this.alph) for (const b of this.alph) dg.push(a + b);
    new KeyStream(sub("1c-digraph")).shuffle(dg);
    this.digEnc = new Map(LETTER_ALPHA.concat(DIGIT_ALPHA).map((s, i) => [s, dg[i]]));
    this.digDec = new Map([...this.digEnc].map(([k, v]) => [v, k]));
    const kf = new KeyStream(sub("1d-feistel"));
    this.F = []; for (let r = 0; r < 10; r++) { const row = []; for (let i = 0; i < 26; i++) row.push(kf.randbelow(26)); this.F.push(row); }
    this.kTrans = sub("1d-transpo"); this.kMask = sub("1d-mask");
  }
}
export function s1Keys(root, day) {
  const ck = hex(root) + ":" + day;
  if (!S1CACHE.has(ck)) { if (S1CACHE.size > 16) S1CACHE.delete(S1CACHE.keys().next().value); S1CACHE.set(ck, new S1Keys(root, day)); }
  return S1CACHE.get(ck);
}
function digraphApply(cps, enc) {
  let out = "";
  for (let i = 0; i < cps.length;) {
    const c = cps[i];
    if (c === SHIFT && i + 1 < cps.length && LETTER_SYMS.has(cps[i + 1])) { const p = enc.get(cps[i + 1]); out += p[0].toUpperCase() + p[1]; i += 2; continue; }
    out += enc.get(c) ?? c; i++;
  }
  return out;
}
function digraphRevert(cps, dec, strict) {
  let out = "";
  for (let i = 0; i < cps.length;) {
    const ch = cps[i];
    if (isAsciiLetter(ch)) {
      if (i + 1 < cps.length && isAsciiLetter(cps[i + 1])) {
        const sym = dec.get((ch + cps[i + 1]).toLowerCase());
        if (sym !== undefined && !isAsciiUpper(cps[i + 1]) && !(isAsciiUpper(ch) && !LETTER_SYMS.has(sym))) {
          if (isAsciiUpper(ch)) out += SHIFT;
          out += sym; i += 2; continue;
        }
      }
      if (strict) throw new TropfenError("1c: ungültiger Digraph", "integrity");
    }
    out += ch; i++;
  }
  return out;
}
function transpoLayout(n, ks) {
  const cols = 5 + ks.randbelow(8), rows = Math.ceil(n / cols), full = (n % cols) || cols;
  const perm = Array.from({ length: cols }, (_, i) => i); ks.shuffle(perm);
  const heights = Array.from({ length: cols }, (_, c) => (c < full ? rows : rows - 1));
  return { cols, rows, full, perm, heights };
}
function d1Apply(text, K) {
  const { alph, L2I, F } = K; let out = "", ci = 0;
  for (const [isL, seg] of splitLetterChunks(Array.from(text))) {
    if (!isL) { out += seg.join(""); continue; }
    let real = []; const tail = [];
    for (const [a, b, au, bu] of chunkToPairs(seg)) {
      if (b === null) { tail.push([a, b, au, bu]); continue; }
      let L = L2I.get(a), R = L2I.get(b);
      for (const Fr of F) { const t = R; R = (L + Fr[R]) % 26; L = t; }
      real.push([alph[L], alph[R], au, bu]);
    }
    const n = real.length;
    if (n) {
      const { cols, perm, heights } = transpoLayout(n, new KeyStream(K.kTrans, `chunk=${ci}|n=${n}`));
      const r2 = []; for (const c of perm) for (let r = 0; r < heights[c]; r++) r2.push(real[r * cols + c]); real = r2;
    }
    const ks = new KeyStream(K.kMask, `chunk=${ci}`), exp = [];
    for (const [a, b, au] of real) {
      const k = ks.randbelow(2) ? 3 : 2, mA = ks.randbelow(26), mB = ks.randbelow(26);
      exp.push([alph[(L2I.get(a) + mA) % 26], alph[(L2I.get(b) + mB) % 26], au, k === 3]);
      for (let j = 1; j < k; j++) { const x = alph[ks.randbelow(26)], y = alph[ks.randbelow(26)]; exp.push([x, y, false, false]); }
    }
    out += pairsToText(exp.concat(tail)); ci++;
  }
  return out;
}
function d1Revert(text, K, strict) {
  const { alph, L2I, F } = K; let out = "", ci = 0;
  for (const [isL, seg] of splitLetterChunks(Array.from(text))) {
    if (!isL) { out += seg.join(""); continue; }
    const pairs = chunkToPairs(seg), ks = new KeyStream(K.kMask, `chunk=${ci}`);
    let rec = []; const tail = [];
    for (let i = 0; i < pairs.length;) {
      const [a, b, au, bu] = pairs[i];
      if (b === null) { tail.push(pairs[i]); i++; continue; }
      const kks = ks.randbelow(2) ? 3 : 2, k = bu ? 3 : 2, mA = ks.randbelow(26), mB = ks.randbelow(26);
      rec.push([alph[mod26(L2I.get(a) - mA)], alph[mod26(L2I.get(b) - mB)], au, false]);
      if (strict) {
        const fill = pairs.slice(i + 1, i + k);
        if (k !== kks || fill.length !== k - 1 || fill.some(p => p[1] === null || p[2] || p[3])) throw new TropfenError("1d: Struktur passt nicht", "integrity");
      }
      for (let j = 1; j < k; j++) { ks.randbelow(26); ks.randbelow(26); }
      i += k;
    }
    if (strict && tail.length) throw new TropfenError("1d: unerwartetes Restzeichen", "integrity");
    const n = rec.length;
    if (n) {
      const { cols, rows, full, perm, heights } = transpoLayout(n, new KeyStream(K.kTrans, `chunk=${ci}|n=${n}`));
      const columns = new Array(cols); let pos = 0;
      for (const c of perm) { columns[c] = rec.slice(pos, pos + heights[c]); pos += heights[c]; }
      const r2 = []; for (let r = 0; r < rows; r++) for (let c = 0; c < (r < rows - 1 ? cols : full); c++) r2.push(columns[c][r]); rec = r2;
    }
    const fin = [];
    for (const [a, b, au] of rec) {
      let L = L2I.get(a), R = L2I.get(b);
      for (let r = F.length - 1; r >= 0; r--) { const t = L; L = mod26(R - F[r][L]); R = t; }
      fin.push([alph[L], alph[R], au, false]);
    }
    out += pairsToText(fin.concat(tail)); ci++;
  }
  return out;
}
export function s1Encode(text, K) {
  let c = lexEncode(text);
  c = Array.from(c, ch => K.permEnc.get(ch) ?? ch);
  c = digraphApply(c, K.digEnc);
  return d1Apply(c, K);
}
export function s1Decode(code, K, strict = false) {
  let c = d1Revert(code, K, strict);
  c = digraphRevert(Array.from(c), K.digDec, strict);
  c = Array.from(c, ch => K.permDec.get(ch) ?? ch).join("");
  return lexDecode(c);
}

// ---------------- S2 (s2.py) ----------------
// Generation 4 (3.9.7): Salt je Schlüsselbund (kdfRoot2), Kennzeichen in der Nonce, Schlüssel-Bindung und Polster auf 64
// Byte – Aufbau und Begründung in s2.py. Generation 3 (bis 3.9.6) wird nur noch gelesen.
const S2_CONTEXT = utf8("Tropfen4/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)|Bindung");
const S2_CONTEXT3 = utf8("Tropfen3/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)");
const S2_BLOCK = 64, S2_KOPF = 1 + 32 + 1, S2_UNTERSCHRIFT = 102, S2_ANGABEN = 8, LEER = new Uint8Array(0);
const s2Key = (root2, nonce, ctx) => hkdf512(root2, nonce, cat(ctx, utf8("|msg")), 32);
const s2Bindung = (root2, nonce) => hkdf512(root2, nonce, cat(S2_CONTEXT, utf8("|bindung")), 32);
const kennzeichen = z => sha256(cat(utf8("Tropfen4/S2|Nonce|"), z)).subarray(0, 2);
// ---------------- Merkzeichen (tropfen/core/merkzeichen.py) ----------------
// Welcher meiner Schlüsselbunde gehört zu dieser Nachricht oder Datei? Die letzten 4 Bytes der öffentlichen Nonce sind HMAC-SHA-512(Merkschlüssel, Art | Anfang
// der Nonce | Salt). Wer denselben Schlüsselbund hat, erkennt es sofort; für alle anderen ist es Zufall wie der Rest. Der Merkschlüssel (16 Zufallsbytes, Feld
// „merkzeichen“, hier kr.merk) hat mit den Mastern nichts zu tun. Nur ein Hinweis: Passt keiner, wird wie immer probiert.
const MERK_RE = /^[0-9a-f]{32}$/;
const merkVon = kr => (kr && typeof kr.merk === "string" && MERK_RE.test(kr.merk) ? unhex(kr.merk) : null);
const merkWert = (merk, art, vorn, salz) => hmac512(merk, cat(utf8(`Tropfen/Merkzeichen|${art}|`), vorn, salz)).subarray(0, 4);
function merkNonce(n, art, merk, salz = new Uint8Array(0)) { const b = randomBytes(n); if (merk) b.set(merkWert(merk, art, b.subarray(0, n - 4), salz), n - 4); return b; }
const merkSuche = (bunde, art, b, salz = new Uint8Array(0)) => bunde.findIndex(kr => { const m = merkVon(kr); return !!m && eq(b.subarray(b.length - 4), merkWert(m, art, b.subarray(0, b.length - 4), salz)); });
/** Stelle des Schlüsselbunds, dessen Merkzeichen in dieser Nachricht steht, oder -1 */
export function merkText(text, bunde) {
  const t = String(text || "").trim(); if (t.length > MAX_INPUT_CHARS || !looksLikeQ32(t)) return -1;
  let raw; try { raw = b32Decode(t.toLowerCase(), true); } catch { return -1; }
  if (s3FormatOk(raw.length)) { const { salt, diff } = s3Salt(raw); if (diff <= 96) return merkSuche(bunde, "S3", raw.subarray(96, 120), salt); }
  return s2Neu(raw) ? merkSuche(bunde, "S2", raw.subarray(0, 22)) : -1;
}
/** Dasselbe für eine Datei; k aus kopfAus/dateiKopf */
export const merkKopf = (k, bunde) => (k.stage === 3 ? merkSuche(bunde, "Datei", k.n3, k.salt3) : -1);
/** Trägt die Nonce das Kennzeichen von Generation 4? (Fehlt es, ist es sicher Generation 3.) */
export const s2Neu = raw => raw.length >= 24 && eq(raw.subarray(22, 24), kennzeichen(raw.subarray(0, 22)));
/** root2 = kdfRoot2(Master S2, Master S1); unterschrift: aus signatur.js inNachricht (102 Byte), angaben: aus angaben.js inNachricht (8), leer = ohne */
export function s2Seal(c1, root2, unterschrift = LEER, angaben = LEER, merk = null) {
  const z = merkNonce(22, "S2", merk), nonce = cat(z, kennzeichen(z)), text = utf8(c1), mit = cat(unterschrift, angaben);
  if (![0, S2_UNTERSCHRIFT].includes(unterschrift.length) || ![0, S2_ANGABEN].includes(angaben.length)) throw new Error("S2: Unterschrift oder Angaben haben die falsche Länge");
  const pad = (S2_BLOCK - (S2_KOPF + mit.length + text.length) % S2_BLOCK) % S2_BLOCK;
  const payload = cat(Uint8Array.of(4 | (unterschrift.length ? 1 : 0) | (angaben.length ? 2 : 0)), s2Bindung(root2, nonce), Uint8Array.of(pad), randomBytes(pad), mit, text);
  return cat(nonce, xcEnc(payload, S2_CONTEXT, nonce, s2Key(root2, nonce, S2_CONTEXT)));
}
const s2Text = (m, ab) => { try { return fromUtf8(m.subarray(ab)); } catch { throw new TropfenError("S2: Innenformat ungültig (UTF-8)"); } };
export const s2Open = (raw, root2) => s2OpenMit(raw, root2)[0];
/** -> [S1-Text, Unterschrift oder leer, Angaben oder leer] */
export function s2OpenMit(raw, root2) {
  if (raw.length < 24 + 16 + S2_KOPF) throw new TropfenError("S2: zu kurz");
  const nonce = raw.subarray(0, 24);
  const m = xcDec(raw.subarray(24), S2_CONTEXT, nonce, s2Key(root2, nonce, S2_CONTEXT));
  if (!m || !eq(m.subarray(1, 33), s2Bindung(root2, nonce))) throw new TropfenError("S2: Prüfung fehlgeschlagen – Master S1 oder Master S2 falsch oder Text beschädigt.", "auth");
  const ab = S2_KOPF + m[33], sig = ab + (m[0] & 1 ? S2_UNTERSCHRIFT : 0), ang = sig + (m[0] & 2 ? S2_ANGABEN : 0);
  if (m[0] < 4 || m[0] > 7 || m.length < ang) throw new TropfenError("S2: unbekanntes Innenformat");
  return [s2Text(m, ang), m.slice(ab, sig), m.slice(sig, ang)];
}
/** Generation 3 (Tropfen 3.0 bis 3.9.6), nur lesen; root3 = kdfRoot("S2", Master S2) */
export function s2Open3(raw, root3) {
  if (raw.length < 24 + 16 + 2) throw new TropfenError("S2: zu kurz");
  const nonce = raw.subarray(0, 24);
  const m = xcDec(raw.subarray(24), S2_CONTEXT3, nonce, s2Key(root3, nonce, S2_CONTEXT3));
  if (!m) throw new TropfenError("S2: Prüfung fehlgeschlagen – Master S2 falsch oder Text beschädigt.", "auth");
  if (m[0] !== 3 || m.length < 2 + m[1]) throw new TropfenError("S2: unbekanntes Innenformat");
  return s2Text(m, 2 + m[1]);
}
/** S2 mit einem Schlüsselbund öffnen → [S1-Text, Generation, Unterschrift, Angaben]. Das Kennzeichen sagt, ob Generation 4 möglich ist. */
function s2Oeffnen(raw, kr) {
  const neu = s2Neu(raw);
  let fehler;
  if (neu) try { const [c1, sig, ang] = s2OpenMit(raw, kdfRoot2(kr.s2_master, kr.s1_master)); return [c1, 4, sig, ang]; } catch (e) { fehler = e; }
  try { return [s2Open3(raw, kdfRoot("S2", kr.s2_master)), 3, LEER, LEER]; } catch (e) { throw fehler || e; }
}

// ---------------- Zusatz-Schichten über S3 (zusatz.py) ----------------
// Satz 1: Kalyna, Kuznyechik, SM4 und ARIA; Satz 2 dazu Camellia, SEED, LEA, Serpent und Twofish. Im Zählermodus, jede mit eigenem Schlüssel; immer
// ÜBER S1 → S2 → S3 und nur, wenn man sie einschaltet. Gerechnet in WebAssembly aus denselben C-Dateien wie am PC (tropfen/laufwerk/kern/zusatz.h, zusatz2.h).
export const ZUSATZ_MAX = 2;                                           // größte Nummer im Kopf von Dateien; 0 = ohne
export const ZUSATZ_WAHL = [[0, "keine"], [1, "vier: Kalyna, Kuznyechik, SM4, ARIA"], [2, "alle neun: dazu Camellia, SEED, LEA, Serpent, Twofish"]];
/** Einstellung (auch true/false von früher) → 0, 1 oder 2 */
export const zusatzSatz = x => Math.min(ZUSATZ_MAX, Math.max(0, Math.trunc(Number(x)) || 0));
const ZUSATZ_NAME = "Kalyna-256/512 > Kuznyechik > SM4 > ARIA-256", ZUSATZ2_NAME = "Camellia-256 > SEED > LEA-256 > Serpent-256 > Twofish-256";
const ZUSATZ_TEILE = [["Kalyna", 64 + 24], ["Kuznyechik", 32 + 8], ["SM4", 16 + 8], ["ARIA", 32 + 8]];       // Schlüssel + Anfang des Zählers
const ZUSATZ2_TEILE = [["Camellia", 32 + 8], ["SEED", 16 + 8], ["LEA", 32 + 8], ["Serpent", 32 + 8], ["Twofish", 32 + 8]], ZUSATZ_LAENGE = 192;
export const zusatzMaterial = (haupt, satz = 1) => cat(...[...ZUSATZ_TEILE, ...(satz === 2 ? ZUSATZ2_TEILE : [])].map(([n, l]) => hkdf512(haupt, new Uint8Array(0), utf8("Tropfen/extra/" + n), l)));
/** Alle Schlüsselströme auf daten (Verschlüsseln und Entschlüsseln sind dasselbe); zaehler: Zahl oder BigInt */
export const zusatzAuflegen = (mat, zaehler, daten) => call(SMALL, io => {
  const z = BigInt(zaehler), m = io.put(mat), p = io.put(daten), hoch = Number(z >> 32n & 0xffffffffn), tief = Number(z & 0xffffffffn);
  SMALL.zusatz_auflegen(m, hoch, tief, p, daten.length, 0);
  if (mat.length > ZUSATZ_LAENGE) SMALL.zusatz_auflegen(m + ZUSATZ_LAENGE, hoch, tief, p, daten.length, 1);
  return io.get(p, daten.length);
});

/** Laufwerk-Dateien (lwdatei.js): ganze Sektoren zu bs Byte durch S1 → S2 → S3 (und die Zusatz-Schichten) – wasm/tcore.c lw_sektoren */
export const lwSektoren = (tab, xts, mehr, sektor, bs, daten, ent) => {
  if (tab.length !== 576 || xts.length !== 128 || mehr && mehr.length !== 256 || daten.length % bs || !Number.isSafeInteger(sektor)) throw new TropfenError("Sektorgröße passt nicht", "input");
  return daten.length ? call(SMALL, io => {
    const t = io.put(tab), x = io.put(xts), m = mehr ? io.put(mehr) : 0, p = io.put(daten), r = SMALL.lw_sektoren(t, x, m, Math.floor(sektor / 2 ** 32), sektor % 2 ** 32, daten.length / bs, bs, p, ent ? 1 : 0);
    io.wipe(t, 576); io.wipe(x, 128); if (m) io.wipe(m, 256);
    if (r) throw new Error(`Sektor-Verschlüsselung: Fehler ${r}`);
    return io.get(p, daten.length);
  }) : daten;
};

// ---------------- S3 (s3.py) ----------------
const S3_CONTEXT = utf8("Tropfen3/S3|Argon2id(t=4,m=320MiB,p=4)+scrypt(N=2^17,r=8)|HKDF-SHA512|SHAKE256>XChaCha20-Poly1305>AES-256-CTR|HMAC-SHA512-256");
const S3_KONTEXTE = [S3_CONTEXT, ...[ZUSATZ_NAME, `${ZUSATZ_NAME} > ${ZUSATZ2_NAME}`].map(n => utf8("Tropfen3.9.7/S3+Zusatz|" + n + "|CTR|HMAC-SHA512-256"))];
export const S3_HEAD = 152;
const S3KEYS = new Map();
export function kdfS3(secret, salt) {
  const ck = hex(secret) + hex(salt);
  if (S3KEYS.has(ck)) return S3KEYS.get(ck);
  const okm = kdfChain(secret, salt, utf8("Tropfen3/S3"), KDF_S3_A2, KDF_S3_SCRYPT);
  const k = (lab, n) => hkdf512(okm, salt, cat(S3_CONTEXT, utf8("|" + lab)), n);
  const r = { aead: k("aead", 32), shake: k("shake", 32), aes: k("aes", 32), mac: k("mac", 64), zusatz: k("zusatz", 64) };
  if (S3KEYS.size > 16) S3KEYS.delete(S3KEYS.keys().next().value);
  S3KEYS.set(ck, r);
  return r;
}
export const s3FormatOk = n => n >= S3_HEAD + 16 + 256 && (n - S3_HEAD - 16) % 256 === 0;
function popcnt(x) { let c = 0; while (x) { c += x & 1; x >>= 1; } return c; }
export function s3Salt(raw) {
  const a = raw.subarray(0, 32), b = raw.subarray(32, 64), c = raw.subarray(64, 96), s = new Uint8Array(32); let diff = 0;
  for (let i = 0; i < 32; i++) { s[i] = (a[i] & b[i]) | (a[i] & c[i]) | (b[i] & c[i]); diff += popcnt(a[i] ^ b[i]) + popcnt(a[i] ^ c[i]) + popcnt(b[i] ^ c[i]); }
  return { salt: s, diff };
}
const s3Stream = (kShake, nonce, n) => shake256(cat(utf8("Tropfen3/S3/shake|"), kShake, nonce), n);
const s3Tag = (K, satz, salt, nonce, c) => hmac512(K.mac, cat(S3_KONTEXTE[satz], salt, nonce, c)).subarray(0, 32);
const s3Zusatz = (K, nonce, c, satz) => zusatzAuflegen(zusatzMaterial(hkdf512(K.zusatz, nonce, utf8("Tropfen/extra|Nachricht"), 64), satz), 0, c);
/** zusatz: 1 = Kalyna, Kuznyechik, SM4 und ARIA kommen über S3, 2 = dazu noch fünf, 0 = ohne. Von außen ist der Unterschied nicht zu sehen. */
export async function s3Seal(inner, secret, zusatz = 0, merk = null) {
  zusatz = zusatzSatz(zusatz);
  const salt = randomBytes(32), nonce = merkNonce(24, "S3", merk, salt), K = kdfS3(secret, salt);
  let body = cat(utf8("T3"), u32be(inner.length), inner);
  body = cat(body, new Uint8Array((256 - (body.length % 256)) % 256));
  const c1 = xor(body, s3Stream(K.shake, nonce, body.length));
  const c2 = xcEnc(c1, cat(S3_CONTEXT, salt), nonce, K.aead);
  let c3 = await aesCtr(K.aes, nonce.subarray(0, 16), c2);
  if (zusatz) c3 = s3Zusatz(K, nonce, c3, zusatz);
  const raw = cat(salt, salt, salt, nonce, s3Tag(K, zusatz, salt, nonce, c3), c3);
  const back = await s3Oeffnen(raw, secret);
  if (!eq(back.inner, inner) || back.satz !== zusatz) throw new Error("S3: interner Selbsttest fehlgeschlagen.");
  return raw;
}
export const s3Open = async (raw, secret) => (await s3Oeffnen(raw, secret)).inner;
/** -> {inner, satz}: innere Bytes und ob Zusatz-Schichten darüber lagen (0, 1 oder 2) */
export async function s3Oeffnen(raw, secret) {
  if (!s3FormatOk(raw.length)) throw new TropfenError("S3: Die Länge passt zu keinem S3-Text.");
  const { salt, diff } = s3Salt(raw);
  if (diff > 96) throw new TropfenError("S3: Salt-Kopien widersprechen sich (kein S3-Text oder stark beschädigt).");
  const nonce = raw.subarray(96, 120), tag = raw.subarray(120, 152); let c3 = raw.subarray(152);
  const K = kdfS3(secret, salt);
  const satz = [0, 1, 2].find(z => eq(s3Tag(K, z, salt, nonce, c3), tag));
  if (satz === undefined) throw new TropfenError("S3: Prüfsumme (HMAC-SHA-512) passt nicht – Master S3 oder Zusatzschlüssel falsch, oder der Text wurde verändert.", "auth");
  if (satz) c3 = s3Zusatz(K, nonce, c3, satz);
  const c1 = xcDec(await aesCtr(K.aes, nonce.subarray(0, 16), c3), cat(S3_CONTEXT, salt), nonce, K.aead);
  if (!c1) throw new TropfenError("S3: HMAC stimmt, aber Poly1305 nicht – Daten gezielt manipuliert?", "auth");
  const body = xor(c1, s3Stream(K.shake, nonce, c1.length));
  const n = ((body[2] << 24) | (body[3] << 16) | (body[4] << 8) | body[5]) >>> 0;
  if (body[0] !== 0x54 || body[1] !== 0x33 || 6 + n > body.length || body.subarray(6 + n).some(x => x)) throw new TropfenError("S3: Innenformat ungültig.");
  return { inner: body.slice(6, 6 + n), satz };
}

// ---------------- Schlüsselbund (bundle.py) ----------------
export const DEFAULT_KEYS = { s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55" };
/** NUR INTERN (3.9.7, Prüfung E4): schneller Prüfwert (SHA-256, Formel seit 3.0) – erkennt Änderungen, steht als Feld
    „fingerabdruck“ in Schlüsselbund-Dateien (neben den Geheimnissen selbst) und prüft sie. NIE anzeigen oder vorlesen. */
export function pruefwert(kr) {
  const ex = parseExtra(kr.s3_zusatzschluessel || "");
  const h = hex(sha256(cat(utf8("Tropfen3/fingerprint|"), lp(nfkc(kr.s1_master), nfkc(kr.s2_master), nfkc(kr.s3_master), ex || new Uint8Array(0)))));
  return [0, 4, 8, 12].map(i => h.slice(i, i + 4).toUpperCase()).join("-");
}
// Wurzel aus dem ganzen Schlüsselbund (wie linkkeys.py link_root): HKDF( Wurzel_S1 | Wurzel_S2 | S3-Geheimnis ) – langsam
export const LINK_CTX = utf8("Tropfen3.5/Direktverbindung");
export function linkRoot(kr) {
  const ikm = cat(kdfRoot("S1", kr.s1_master), kdfRoot2(kr.s2_master, kr.s1_master), s3Secret(kr.s3_master, parseExtra(kr.s3_zusatzschluessel || "")));
  return hkdf512(ikm, LINK_CTX, cat(LINK_CTX, utf8("|root")), 64);
}
export const rootFingerprint = root => hkdf512(root, new Uint8Array(0), cat(LINK_CTX, utf8("|kennung")), 8);
export const fingerprintText = fp8 => hex(fp8).toUpperCase().match(/.{4}/g).join("-");
/** Version des Fingerabdrucks an gespeicherten Schlüsselbunden: 2 = aus der langsamen Ableitung (3.9.7, E4),
    3 = dazu Wurzel S2 mit Salt je Schlüsselbund (3.9.7, E1). Ältere werden im Hintergrund neu gerechnet. */
export const FP_VERSION = 3;
/** Fingerabdruck zum Vergleichen (vorlesen, Bildschirmfoto): (3.9.7, E4) aus der LANGSAMEN Ableitung (Argon2id + scrypt) –
    wer ihn hört, kann Passwörter damit nur so langsam raten wie gegen eine Nachricht. Gleich wie in der App. */
export function fingerprint(kr) { return fingerprintText(rootFingerprint(linkRoot(kr))); }
// json.dumps(…, ensure_ascii=False) – Zahlen hier nur ganzzahlig
function pyStr(s) { return JSON.stringify(s); }
// (3.9.7, Grok C-30) Python-genaue Zahlen für die Prüfsumme des Schlüsselbunds: JSON.parse macht aus „750.0“ die Zahl
// 750 – Python schreibt sie aber als „750.0“ in die kanonische Form. Darum liest pyJsonLesen Zahlen mit ihrer Art
// (ganz / Komma) und pyFloat schreibt sie wie Pythons repr(float).
class PyFloat { constructor(v) { this.v = v; } }
export function pyFloat(x) {
  if (!Number.isFinite(x)) return String(x);                 // NaN, Infinity, -Infinity – genau wie Python
  if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0";
  const [m, e] = Math.abs(x).toExponential().split("e"), exp = parseInt(e, 10), ziffern = m.replace(".", ""), vz = x < 0 ? "-" : "";
  if (exp >= -4 && exp < 16) {
    if (exp >= 0) {
      const ganz = ziffern.slice(0, exp + 1).padEnd(exp + 1, "0"), rest = ziffern.slice(exp + 1);
      return vz + ganz + "." + (rest || "0");
    }
    return vz + "0." + "0".repeat(-exp - 1) + ziffern;
  }
  return vz + ziffern[0] + (ziffern.length > 1 ? "." + ziffern.slice(1) : "") + "e" + (exp < 0 ? "-" : "+") + String(Math.abs(exp)).padStart(2, "0");
}
export function pyJsonLesen(text) {
  let i = 0;
  const fehler = () => { throw new TropfenError("Schlüsselbund ist kein gültiges JSON.", "input"); };
  const ws = () => { while (i < text.length && " \t\n\r".includes(text[i])) i++; };
  const str = () => {
    const a = i++;
    while (i < text.length && text[i] !== '"') { if (text[i] === "\\") i++; i++; }
    if (i >= text.length) fehler();
    i++;
    return JSON.parse(text.slice(a, i));
  };
  const wert = () => {
    ws();
    const c = text[i];
    if (c === "{") {
      i++; const o = Object.create(null); ws();          // (ohne Prototyp: ein Feld „__proto__“ bleibt ein normales Feld)
      if (text[i] === "}") { i++; return o; }
      for (;;) { ws(); if (text[i] !== '"') fehler(); const k = str(); ws(); if (text[i++] !== ":") fehler(); o[k] = wert(); ws(); const d = text[i++]; if (d === "}") return o; if (d !== ",") fehler(); }
    }
    if (c === "[") {
      i++; const a = []; ws();
      if (text[i] === "]") { i++; return a; }
      for (;;) { a.push(wert()); ws(); const d = text[i++]; if (d === "]") return a; if (d !== ",") fehler(); }
    }
    if (c === '"') return str();
    for (const [w, v] of [["true", true], ["false", false], ["null", null]]) if (text.startsWith(w, i)) { i += w.length; return v; }
    const zahl = /-?(?:0|[1-9]\d*)(\.\d+)?([eE][+-]?\d+)?/y; zahl.lastIndex = i;     // wie Pythons NUMBER_RE
    const m = zahl.exec(text);
    if (!m) fehler();
    i += m[0].length;
    if (m[1] || m[2]) return new PyFloat(parseFloat(m[0]));
    return Number.isSafeInteger(+m[0]) ? +m[0] : BigInt(m[0]);
  };
  const v = wert(); ws();
  if (i !== text.length) fehler();
  return v;
}
function pyDump(v, indent, lvl = 0, sortKeys = false) {
  if (v === null || v === undefined) return "null";
  if (v === true) return "true"; if (v === false) return "false";
  if (v instanceof PyFloat) return pyFloat(v.v);
  if (typeof v === "bigint") return String(v);
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : String(v);
  if (typeof v === "string") return pyStr(v);
  const ind = indent == null ? "" : "\n" + " ".repeat(indent * (lvl + 1)), end = indent == null ? "" : "\n" + " ".repeat(indent * lvl);
  const sep = indent == null ? (sortKeys ? "," : ", ") : ",";
  if (Array.isArray(v)) return v.length ? "[" + v.map(x => ind + pyDump(x, indent, lvl + 1, sortKeys)).join(sep) + end + "]" : "[]";
  let keys = Object.keys(v); if (sortKeys) keys = keys.sort((a, b) => { const x = Array.from(a, c => c.codePointAt(0)), y = Array.from(b, c => c.codePointAt(0)); for (let i = 0; i < Math.min(x.length, y.length); i++) if (x[i] !== y[i]) return x[i] - y[i]; return x.length - y.length; });
  const kv = indent == null && sortKeys ? ":" : ": ";
  return keys.length ? "{" + keys.map(k => ind + pyStr(k) + kv + pyDump(v[k], indent, lvl + 1, sortKeys)).join(sep) + end + "}" : "{}";
}
function bundleChecksum(d) {
  const body = {}; for (const k of Object.keys(d)) if (k !== "pruefsumme") body[k] = d[k];
  return hex(sha256(cat(utf8("Tropfen3/bundle|"), utf8(pyDump(body, null, 0, true))))).slice(0, 16);
}
/** Zeit wie Python (ohne Zeitzone); ms: Zeitpunkt, sonst jetzt */
function isoNow(ms) {
  const d = new Date(Number.isFinite(ms) && ms > 0 ? ms : Date.now()), p = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}
/** Erstes einzelnes Ersatzzeichen (Surrogat ohne Partner) in Schlüsseln und Werten eines JSON-Objekts als „D800“ – oder null */
function halbesZeichenIn(obj) {
  const stapel = [obj];
  while (stapel.length) {
    const x = stapel.pop();
    if (typeof x === "string") { const m = /[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/.exec(x); if (m) return m[0].charCodeAt(0).toString(16).toUpperCase(); }
    else if (Array.isArray(x)) stapel.push(...x);
    else if (x && typeof x === "object") for (const k of Object.keys(x)) stapel.push(k, x[k]);
  }
  return null;
}
export const KAL_OHNE_DATUM = "Schlüsselbund: Kalender ist aktiv, aber ohne Datum – bitte ein Datum eintragen oder den Kalender ausschalten.";
/** Schlüsselbund-JSON wie Tropfen (bundle_make + Feld „name“ wie in kontakte.save) */
export function bundleToJson(kr) {
  const b = { format: "Tropfen-Schluesselbund", version: 4, ...(merkVon(kr) ? { merkzeichen: kr.merk } : {}), erstellt: isoNow(kr.seit), s1_master: kr.s1_master, s2_master: kr.s2_master,
    s3_master: kr.s3_master, s3_zusatzschluessel: kr.s3_zusatzschluessel || "", kalender: kr.kalender ? { aktiv: !!kr.kalender.aktiv, datum: kr.kalender.datum || "" } : null,
    audio: null, fingerabdruck: pruefwert(kr) };                 // (Feldname seit 3.0 – E4: nur der Prüfwert)
  if (kr.name) b.name = kr.name;
  b.pruefsumme = bundleChecksum(b);
  return pyDump(b, 2) + "\n";
}
/** Tropfen-Schlüsselbund (Version 3 oder 4) lesen -> {name?, s1_master, …, kalender, fingerabdruck, warn} */
export function bundleParse(text, fallbackName = "", withFp = false) {
  let obj;
  try { obj = JSON.parse(text.replace(/^﻿/, "")); } catch (e) { throw new TropfenError("Schlüsselbund ist kein gültiges JSON.", "input"); }
  if (!obj || typeof obj !== "object" || obj.format !== "Tropfen-Schluesselbund") throw new TropfenError("Das ist kein Tropfen-Schlüsselbund (Feld „format“ fehlt oder ist falsch).", "input");
  const hz = halbesZeichenIn(obj);                 // (3.9.7) wie Python: Tropfen schreibt so etwas nie
  if (hz) throw new TropfenError(`Schlüsselbund: ungültiges Zeichen (ein einzelnes Ersatzzeichen U+${hz}) – die Datei ist beschädigt. Es wurde nichts übernommen.`, "input");
  const need = (k, nul) => {
    if (!(k in obj)) throw new TropfenError(`Schlüsselbund unvollständig: Feld „${k}“ fehlt.`, "input");
    if (obj[k] === null && nul) return "";
    if (typeof obj[k] !== "string") throw new TropfenError(`Schlüsselbund: Feld „${k}“ muss Text sein.`, "input");
    return obj[k];
  };
  if (obj.version !== 3 && obj.version !== 4) throw new TropfenError(`Schlüsselbund-Version ${obj.version} wird nicht unterstützt (3 oder 4).`, "input");
  const kr = { s1_master: need("s1_master"), s2_master: need("s2_master") };
  if (obj.version === 3) { kr.s3_master = need("s3_passphrase"); const ex = need("s3_zusatzschluessel", true); kr.s3_zusatzschluessel = ex ? "hex:" + ex : ""; }
  else { kr.s3_master = need("s3_master"); kr.s3_zusatzschluessel = need("s3_zusatzschluessel"); }
  parseExtra(kr.s3_zusatzschluessel);
  if (typeof obj.merkzeichen === "string" && MERK_RE.test(obj.merkzeichen)) kr.merk = obj.merkzeichen;
  const cal = obj.kalender;
  kr.kalender = null;
  if (cal != null) {
    if (typeof cal !== "object" || typeof cal.aktiv !== "boolean" || typeof cal.datum !== "string") throw new TropfenError("Schlüsselbund: „kalender“ ungültig.", "input");
    kr.kalender = { aktiv: cal.aktiv, datum: cal.datum };
    if (cal.aktiv && !cal.datum.trim()) throw new TropfenError(KAL_OHNE_DATUM, "input");      // (Grok C-30) wie Python
    if (cal.aktiv) calDayFrom(kr.kalender);
  }
  kr.name = typeof obj.name === "string" && obj.name.trim() ? obj.name.trim().slice(0, 60) : fallbackName;
  const pw = pruefwert(kr), warns = [];
  // (Grok C-30) wie bundle_parse: auch die Prüfsumme der Datei prüfen (Zahlen genau wie Python, siehe pyJsonLesen)
  if (Object.prototype.hasOwnProperty.call(obj, "pruefsumme")) { let roh = null; try { roh = pyJsonLesen(text.replace(/^\ufeff/, "")); } catch { roh = null; }
    if (roh && roh.pruefsumme !== bundleChecksum(roh)) warns.push("Prüfsumme des Schlüsselbunds passt nicht – die Datei wurde verändert (von Hand?) oder ist beschädigt."); }
  if (obj.fingerabdruck && obj.fingerabdruck !== pw) warns.push("Der gespeicherte Prüfwert passt nicht zu den Geheimnissen in der Datei – sie wurde verändert (von Hand?) oder ist beschädigt.");
  kr.warn = warns.join("\n") || null;             // je Satz eine Zeile (wie Python) – so übersetzt T() beide
  // (E4) Fingerabdruck nur auf Wunsch (langsam) – sonst rechnet ihn die Oberfläche im Hintergrund nach
  if (withFp) { kr.fingerabdruck = fingerprint(kr); kr.fpv = FP_VERSION; } else kr.fingerabdruck = "";
  return kr;
}

// ---------------- Text ver-/entschlüsseln (app/jobs.py) ----------------
/** Länge (Zeichen) der Ausgabe im ungünstigsten Fall (größtes Polster) – zum Aufteilen langer Nachrichten; mit: unterschrieben */
export function outLength(c1, until, mit = false, angaben = false) {
  if (until === 1) return c1.length;
  const s2 = 24 + 16 + S2_BLOCK * Math.ceil((S2_KOPF + (mit ? S2_UNTERSCHRIFT : 0) + (angaben ? S2_ANGABEN : 0) + utf8(c1).length) / S2_BLOCK);
  const raw = until === 3 ? S3_HEAD + 16 + 256 * Math.ceil((6 + s2) / 256) : s2;
  return Math.ceil(raw * 8 / 5);
}
export function k1For(kr) { return s1Keys(kdfRoot("S1", kr.s1_master), calDayFrom(kr.kalender)); }
export function s1Only(text, kr) { return s1Encode(text, k1For(kr)); }
export const MAX_INPUT_CHARS = 16_000_000, LANG_TEXT = 100_000;      // wie resources.py / jobs.py
/** (3.9.7, Grok C-23) Hinweis für sehr lange Texte: [Satz] oder [] (wie jobs.lang_hinweis) */
export function langHinweis(zeichen, geheim) {
  return zeichen < LANG_TEXT ? [] : [`Langer Text (${zeichen} Zeichen): der Geheimtext ist ${Math.round(geheim / zeichen)}-mal so lang. Als Datei verschlüsselt bleibt er gleich groß und es geht schneller.`];
}
/** zusatz: Zusatz-Schichten über S3, 1 = vier, 2 = neun (nur bei until = 3); ich: geheimer Teil der eigenen Unterschrift (ab until = 2), null = ohne;
 *  angaben: Ablauf und „nur einmal öffnen“ (angaben.js, ab until = 2) */
export async function encodeText(text, kr, until = 3, zusatz = 0, ich = null, angaben = null) {
  if (until < 2 && angaben && (angaben.bis || angaben.einmal)) throw new TropfenError("Ablauf und „nur einmal öffnen“ gibt es erst ab S1 + S2 – stelle den Schutz höher.", "input");
  if (!text) throw new TropfenError("Eingabe ist leer.", "input");
  if (text.length > MAX_INPUT_CHARS) throw new TropfenError("Eingabe zu groß (über 16 Mio. Zeichen).", "input");
  ohneErsatzzeichen(text, "Eingabe");
  const K1 = k1For(kr);
  const code = s1Encode(text, K1);
  if (s1Decode(code, K1, true) !== text) throw new Error("Selbsttest S1 fehlgeschlagen – der Text wäre nicht exakt wiederherstellbar.");
  if (until < 2) return code;
  const root2 = kdfRoot2(kr.s2_master, kr.s1_master);
  const geheim3 = until === 3 ? s3Secret(kr.s3_master, parseExtra(kr.s3_zusatzschluessel)) : null;
  const root1 = kdfRoot("S1", kr.s1_master), [offen, ang] = ANG.inNachricht(angaben, code, root1);
  const mit = ich ? SIG.inNachricht(ich, code, root1, SIG.bindung(root2, geheim3), undefined, offen) : LEER, raw2 = s2Seal(code, root2, mit, ang, merkVon(kr)), probe = s2OpenMit(raw2, root2);
  if (probe[0] !== code || !eq(probe[1], mit) || !eq(probe[2], ang)) throw new Error("Selbsttest S2 fehlgeschlagen.");
  const out = until === 3 ? await s3Seal(raw2, geheim3, zusatz, merkVon(kr)) : raw2;
  return b32Encode(out);
}
/** Nur QWERTZ32 (+Leerraum), mind. eine Ziffer 2–7, lang genug: sieht nach S2/S3 aus */
export function looksLikeQ32(s) {
  const t = (s || "").trim();
  if (t.length < 80 || /[A-Z]/.test(t)) return false;
  for (const c of t) if (!Q32D.has(c) && !/\s/.test(c)) return false;
  return /[2-7]/.test(t);
}
/** Kurz-Einschätzung ohne Schlüssel: 3 (S3-Länge, Salts stimmen), 2 (S2 möglich), 0 (nein) */
export function guessStage(s) {
  if (!looksLikeQ32(s)) return 0;
  const raw = b32Decode(s.toLowerCase(), true);
  if (s3FormatOk(raw.length) && s3Salt(raw).diff <= 96) return 3;
  return raw.length >= 42 ? 2 : 0;
}
/** Entschlüsseln mit einem Schlüsselbund. Rückgabe {plain, stage, zusatz, unterschrift: {pk, zeit, ok}|null, angaben, einmalId (Kennung einer
 *  Einmal-Nachricht, sonst "")}. Ist die Frist vorbei, wirft es (kind „verfallen“). allowS1: auch reinen S1-Text prüfen (streng). */
export async function decodeText(s, kr, allowS1 = true) {
  const t = (s || "").trim();
  if (!t) throw new TropfenError("Eingabe ist leer.", "input");
  if (t.length > MAX_INPUT_CHARS) throw new TropfenError("Eingabe zu groß (über 16 Mio. Zeichen).", "input");
  if (looksLikeQ32(t)) return rohAuf(b32Decode(t.toLowerCase(), true), kr);
  if (!allowS1) throw new TropfenError("Kein Tropfen-Text.");
  try { return { plain: s1Decode(s, k1For(kr), true), stage: 1, zusatz: 0, unterschrift: null, angaben: {}, einmalId: "" }; }
  catch { throw new TropfenError("Passt zu keinem Schlüssel dieses Schlüsselbunds (S1/S2/S3).", "auth"); }
}

/** S2 oder S3 aus den rohen Bytes (QWERTZ32 zurückgerechnet) – Ergebnis wie decodeText */
export async function rohAuf(raw, kr) {
  let inner = null, stage = 2, zusatz = 0;
  if (s3FormatOk(raw.length) && s3Salt(raw).diff <= 96) {
    // drei gleiche Salt-Kopien = sicher S3 (Zufall läge bei ≈384 Bits): ein Fehler hier zählt, S2 nicht erst versuchen
    ({ inner, satz: zusatz } = await s3Oeffnen(raw, s3Secret(kr.s3_master, parseExtra(kr.s3_zusatzschluessel)))); stage = 3;
  }
  let c1, gen, sig, ang, angaben = {}, offen = LEER;
  try { [c1, gen, sig, ang] = s2Oeffnen(inner || raw, kr); }
  catch (e) {                                                          // wie Python
    if (!inner) throw e;
    throw new TropfenError(s2Neu(inner) ? "S3 stimmt, aber S2 passt nicht – Master S1 oder Master S2 falsch." : "S3 stimmt, aber S2 passt nicht – Master S2 falsch.", "auth");
  }
  let plain;
  try { plain = s1Decode(c1, k1For(kr), true); }
  catch { throw new TropfenError(gen === 4 ? "S2 stimmt, aber S1 passt nicht – Kalender falsch." : "S2 stimmt, aber S1 passt nicht – Master S1 oder Kalender falsch.", "auth"); }
  if (ang.length) { [offen, angaben] = ANG.ausNachricht(ang, c1, kdfRoot("S1", kr.s1_master)); ANG.pruefen(angaben); }
  const bind = sig.length && SIG.bindung(kdfRoot2(kr.s2_master, kr.s1_master), stage === 3 ? s3Secret(kr.s3_master, parseExtra(kr.s3_zusatzschluessel)) : null);
  return { plain, stage, zusatz, unterschrift: sig.length ? SIG.ausNachricht(sig, c1, kdfRoot("S1", kr.s1_master), bind, offen) : null, angaben,
    einmalId: angaben.einmal ? ANG.kennung((inner || raw).subarray(0, 24)) : "" };
}

// ---------------- Datei-Container .trpf (filecrypt.py) ----------------
// Version 3 (3.9.7 ab 22.12.): wie bei Nachrichten IMMER zuerst S1 und S2, dann S3 – S1 ist das ECHTE S1 für Daten
// (S1Daten, je Block ein Abschnitt) → XChaCha20-Poly1305 → [S3]. Versionen 1 (ohne S1) und 2 (S1 nur als
// Schlüsselstrom) werden noch gelesen, aber nie mehr geschrieben. Version 5 = Version 3 mit Zusatz-Schichten über S3 (4 ist die Hülle für den
// Fehlerschutz, fehlerschutz.js).
const FCTX = utf8("Tropfen3.4/Datei");
const CHUNK = 1 << 20;
export const FILE_VERSION = 3, FILE_VERSION_ZUSATZ = 5, FILE_VERSION_PLUS = 6;      // 6: für mehrere Schlüsselbunde und/oder mit verborgener Größe (filecrypt.py)
const FLAG_ZLIB = 1, FLAG_MEHRERE = 2, UMSCHLAG = 128;
export const PLAETZE = [4, 8, 16, 32, 64, 128];
const be64 = i => u64be(i);
const aadFor = (hh, i, last) => cat(hh, be64(i), Uint8Array.of(last ? 1 : 0));
function fileKeys(stage, kr, n2, salt3, n3, n1, ver = FILE_VERSION, satz = 0) {
  if (n1 && !kr.s1_master) throw new TropfenError("Dateien: Master S1 fehlt – S1 und S2 kommen immer zuerst.", "input");
  const root2 = ver >= 3 ? kdfRoot2(kr.s2_master, kr.s1_master) : kdfRoot("S2", kr.s2_master);   // Version 1/2: fester Salt
  const K = { stage, k2: hkdf512(root2, n2, cat(FCTX, utf8("/S2")), 32) }, geheim3 = stage === 3 ? s3Secret(kr.s3_master, parseExtra(kr.s3_zusatzschluessel)) : null;
  if (ver >= 3) K.siegel = SIG.bindung(root2, geheim3);                            // Unterschriften gelten nur in diesem Schlüsselbund
  if (ver >= 3) K.bindung = hkdf512(root2, n2, cat(FCTX, utf8("/Bindung")), 32);   // Block 0: passt nur zu EINEM Schlüsselbund (E5)
  if (n1) {
    K.k1 = hkdf512(kdfRoot("S1", kr.s1_master), n1, cat(FCTX, utf8("/S1")), 32); K.n1 = n1;
    if (ver >= 3) K.s1d = new S1Daten(K.k1, cat(FCTX, utf8("/S1-Daten")));
  }
  if (stage === 3) s3File(K, kr, salt3, n3, satz, geheim3);
  return K;
}
/** Schlüssel der äußeren Schicht (S3) in K eintragen */
function s3File(K, kr, salt3, n3, satz, geheim3 = s3Secret(kr.s3_master, parseExtra(kr.s3_zusatzschluessel))) {
  const b = kdfS3(geheim3, salt3), sub = (k, lab, n) => hkdf512(k, n3, cat(FCTX, utf8("/S3|" + lab)), n);
  K.aead = sub(b.aead, "aead", 32); K.shake = sub(b.shake, "shake", 32); K.aes = sub(b.aes, "aes", 32); K.mac = sub(b.mac, "mac", 64); K.n3 = n3;
  if (satz) K.zusatz = zusatzMaterial(sub(b.zusatz, "zusatz", 64), satz);
}
/** Schlüssel einer Datei für mehrere: aus ihrem Zufalls-Geheimnis statt aus Mastern */
function geheimKeys(g, hh, n2, n1, n3, satz) {
  const sub = (lab, salz, n) => hkdf512(g, salz, cat(FCTX, utf8("/Mehrere|" + lab)), n);
  const K = { stage: 3, k1: sub("S1", n1, 32), n1, k2: sub("S2", n2, 32), bindung: sub("Bindung", n2, 32), siegel: sub("Unterschrift", hh, 32),
    aead: sub("S3|aead", n3, 32), shake: sub("S3|shake", n3, 32), aes: sub("S3|aes", n3, 32), mac: sub("S3|mac", n3, 64), n3 };
  K.s1d = new S1Daten(K.k1, cat(FCTX, utf8("/S1-Daten")));
  if (satz) K.zusatz = zusatzMaterial(sub("S3|zusatz", n3, 64), satz);
  return K;
}
// S1 für Dateien: Version 3 echtes S1 (S1Daten, Abschnitt = Blocknummer); Version 2 (nur lesen) Schlüsselstrom.
// Wie Text-S1 bewusst ohne eigene Prüfsumme.
const s1File = (K, i, d, rueck = false) => {
  if (!K.k1 || !d.length) return d;
  if (K.s1d) return rueck ? K.s1d.entschluesseln(d, be64(i)) : K.s1d.verschluesseln(d, be64(i));
  return xor(d, shake256(cat(FCTX, utf8("/S1|"), K.k1, K.n1, be64(i)), d.length));
};
// Zusatz-Schichten: jeder Datei-Block bekommt 2^24 eigene Zählerwerte (er hat höchstens 2^22,1 Chiffre-Blöcke)
const zusatzBlock = (K, i, c) => K.zusatz ? zusatzAuflegen(K.zusatz, BigInt(i) << 24n, c) : c;
/** S2 und S3 (samt Zusatz-Schichten) über b, das schon durch S1 gegangen ist */
async function zu(K, n2, i, last, b, hh) {
  let c = xcEnc(b, aadFor(hh, i, last), cat(n2.subarray(0, 16), be64(i)), K.k2);
  if (K.stage === 3) {
    const ks = shake256(cat(K.shake, K.n3, be64(i)), c.length);
    const e = xcEnc(xor(c, ks), aadFor(hh, i, last), cat(K.n3.subarray(0, 16), be64(i)), K.aead);
    c = zusatzBlock(K, i, await aesCtr(K.aes, sha256(cat(K.n3, be64(i))).subarray(0, 16), e));
  }
  return c;
}
/** Äußere Schichten von S3 ab: Zusatz-Schichten, AES, XChaCha20-Poly1305 – null, wenn die Prüfsumme nicht stimmt */
const s3Ab = async (K, i, last, ct, hh) => xcDec(await aesCtr(K.aes, sha256(cat(K.n3, be64(i))).subarray(0, 16), zusatzBlock(K, i, ct)), aadFor(hh, i, last), cat(K.n3.subarray(0, 16), be64(i)), K.aead);
/** Umkehrung von zu – null, wenn etwas nicht stimmt. gebunden: vorn steht die Schlüssel-Bindung, sie muss stimmen und fällt weg. */
async function offen(K, n2, i, last, ct, hh, gebunden) {
  if (K.stage === 3) {
    const d = await s3Ab(K, i, last, ct, hh);
    if (!d) return null;
    ct = xor(d, shake256(cat(K.shake, K.n3, be64(i)), d.length));
  }
  const p = xcDec(ct, aadFor(hh, i, last), cat(n2.subarray(0, 16), be64(i)), K.k2);
  if (!p || !gebunden) return p;
  return eq(p.subarray(0, 32), K.bindung) ? p.subarray(32) : null;
}
const sealBlock = (K, n2, i, last, plain, hh) => { const b = s1File(K, i, plain); return zu(K, n2, i, last, i === 0 && K.bindung ? cat(K.bindung, b) : b, hh); };
async function openBlock(K, n2, i, last, ct, hh) { const p = await offen(K, n2, i, last, ct, hh, i === 0 && !!K.bindung); return p ? s1File(K, i, p, true) : p; }
const kopfSumme = head => sha512(cat(FCTX, utf8("/head|"), head)).subarray(0, 32);

/** Alle Schlüsselbunde, die eine Datei öffnen sollen: der eigene zuerst, keiner doppelt */
function empfaenger(kr, mehr = []) {
  const aus = [], da = new Set();
  for (const k of [kr, ...mehr]) {
    if (!k.s1_master || !k.s2_master || !k.s3_master) throw new TropfenError("Einem der Schlüsselbunde fehlt ein Master. Dateien gehen immer durch S1, S2 und S3.", "input");
    const x = JSON.stringify([k.s1_master, k.s2_master, k.s3_master, hex(parseExtra(k.s3_zusatzschluessel) || LEER)]);
    if (!da.has(x)) { da.add(x); aus.push(k); }
  }
  if (aus.length > PLAETZE[PLAETZE.length - 1]) throw new TropfenError(`Zu viele Schlüsselbunde: Eine Datei kann für höchstens ${PLAETZE[PLAETZE.length - 1]} sein.`, "input");
  return aus;
}
/** Zufällige Reihenfolge der Zahlen 0 … n-1 (n ≤ 128, ohne Schieflage) */
function gemischt(n) {
  const l = Array.from({ length: n }, (_, i) => i);
  for (let i = n - 1; i > 0; i--) { let x; do x = randomBytes(1)[0]; while (x >= 256 - 256 % (i + 1)); const j = x % (i + 1); [l[i], l[j]] = [l[j], l[i]]; }
  return l;
}
/** Anzahl und Umschläge (filecrypt.py: _umschlaege) */
async function umschlaege(alle, g, basis, n2, n1, salt3, n3, satz) {
  const n = PLAETZE.find(x => x >= alle.length), aus = Array.from({ length: n }, () => randomBytes(UMSCHLAG)), hh = kopfSumme(basis), plaetze = gemischt(n);
  for (const [j, k] of alle.entries()) { const K = fileKeys(3, k, n2, salt3, n3, n1, FILE_VERSION_PLUS, satz), p = plaetze[j]; aus[p] = await zu(K, n2, p, false, cat(K.bindung, s1File(K, p, g)), hh); }
  return cat(Uint8Array.of(n), ...aus);
}
/** Nächste Größenstufe (Padmé) – wie groessenstufe in filecrypt.py; mit Zahlen statt Bits, damit es auch über 2 GB stimmt */
export function groessenstufe(n) {
  if (n <= 4096) return 4096;
  const e = Math.floor(Math.log2(n)), ex = 2 ** (e + 1) <= n ? e + 1 : 2 ** e > n ? e - 1 : e, m = 2 ** (ex - (Math.floor(Math.log2(ex)) + 1));
  return Math.ceil(n / m) * m;
}
async function streamAll(stream, input, limit) {
  const w = stream.writable.getWriter(); w.write(input).catch(() => {}); w.close().catch(() => {});
  const r = stream.readable.getReader(), parts = []; let n = 0;
  for (;;) {
    const { value, done } = await r.read();
    if (done) break;
    n += value.length; if (limit && n > limit) { r.cancel().catch(() => {}); throw new TropfenError("Block zu groß (beschädigt)."); }
    parts.push(value);
  }
  return cat(...parts);
}
const zlibCompress = d => streamAll(new CompressionStream("deflate"), d);
const zlibDecompress = (d, limit) => streamAll(new DecompressionStream("deflate"), d, limit);
const NO_ZIP = /\.(zip|7z|rar|gz|xz|bz2|zst|jpe?g|png|gif|webp|avif|heic|mp4|mkv|webm|mov|avi|m4v|mp3|ogg|opus|m4a|aac|flac|pdf|docx|xlsx|pptx|odt|apk|jar|trpf)$/i;

/** Datei (Bytes, Blob oder eine Quelle aus quelle.js) -> .trpf, immer durch S1 → S2 → S3 (Teng, 23.12.) – eine Wahl gibt es nicht; fehlt ein Master,
 *  bricht es ab. Rückgabe: Bytes, bei großen Dateien ein Blob – gerechnet wird Block für Block, im Arbeitsspeicher liegt nie die ganze Datei.
 *  opts.salt3: gemeinsames Salz für viele Dateien EINES Auftrags – die langsame Ableitung läuft dann nur einmal (die Schlüssel jeder
 *  Datei hängen zusätzlich an ihrer zufälligen Nonce). opts.schutz: Fehlerschutz-Stufe 1–5 (fehlerschutz.js), 0 = ohne.
 *  opts.zusatz: Zusatz-Schichten über S3, 1 = vier, 2 = neun. opts.unterschrift: geheimer Teil der eigenen Unterschrift (signatur.js).
 *  opts.mehr: weitere Schlüsselbunde, die sie öffnen sollen; opts.fuellen: Größe verbergen; opts.angaben: Ablauf, einmal, Notiz (angaben.js).
 *  opts.sha256: Prüfsumme des Originals, wenn sie schon bekannt ist; false = keine (sonst liest Tropfen die Datei vorher einmal durch und schreibt sie zu den Angaben).
 *  opts.alt: nur für Prüfungen – baut eine alte Datei der Stufe 2 nach.
 *  onProgress(anteil) optional. */
export async function encryptFile(data, name, kr, opts = {}) {
  const stage = opts.alt === 2 ? 2 : 3, satz = stage === 3 ? zusatzSatz(opts.zusatz) : 0, q = quelle(data), melde = opts.onProgress || (() => {});
  for (const [n, w] of [["Master S1", kr && kr.s1_master], ["Master S2", kr && kr.s2_master], ["Master S3", stage === 2 || kr && kr.s3_master]])
    if (!w) throw new TropfenError(`${n} fehlt. Dateien gehen immer durch S1, S2 und S3 – dafür braucht Tropfen alle drei Schlüssel.`, "input");
  let compress = opts.compress;
  if (compress == null) {
    compress = !NO_ZIP.test(name || "");
    if (compress && q.laenge) { const pr = await q.lesen(0, 256 << 10); compress = (await zlibCompress(pr)).length < 0.9 * pr.length; }
    else compress = false;
  }
  let sha = opts.sha256 || null, vorher = 0; const doppelt = sha == null && opts.sha256 !== false && !(opts.metaExtra && opts.metaExtra.ordner) && q.laenge <= SUMME_BIS;
  if (doppelt) { const h = new Sha256(); vorher = 0.08; for (let ab = 0; ab < q.laenge; ab += 4 * CHUNK) { await atem(); h.update(await q.lesen(ab, 4 * CHUNK)); melde(vorher * Math.min(1, (ab + 4 * CHUNK) / q.laenge)); } sha = hex(h.digest()); }
  const n2 = randomBytes(24), n1 = randomBytes(24);
  const salt3 = stage === 3 ? opts.salt3 || randomBytes(32) : new Uint8Array(0), n3 = stage === 3 ? merkNonce(24, "Datei", merkVon(kr), salt3) : new Uint8Array(0);
  const alle = stage === 3 ? empfaenger(kr, opts.mehr) : [kr], mehrere = alle.length > 1, fuellen = !!opts.fuellen && stage === 3;
  const version = mehrere || fuellen ? FILE_VERSION_PLUS : satz ? FILE_VERSION_ZUSATZ : FILE_VERSION;
  let head = cat(utf8("TRPF"), Uint8Array.of(version, stage, (compress ? FLAG_ZLIB : 0) | (mehrere ? FLAG_MEHRERE : 0), satz), u32be(CHUNK), n2, n1, salt3, n3), g = null;
  if (mehrere) { g = randomBytes(64); head = cat(head, await umschlaege(alle, g, head, n2, n1, salt3, n3, satz)); }
  const hh = kopfSumme(head), K = mehrere ? geheimKeys(g, hh, n2, n1, n3, satz) : fileKeys(stage, kr, n2, salt3, n3, n1, version, satz);
  const meta = { name: (name || "datei.bin").split(/[\\/]/).pop(), size: q.laenge, mtime: Math.floor((opts.mtime ?? Date.now()) / 1000), typ: opts.typ || "", komprimiert: !!compress };
  if (opts.metaExtra) Object.assign(meta, opts.metaExtra);              // (3.9) z. B. {ordner: true, dateien: n}
  for (const k of ["bis", "einmal", "notiz"]) if (opts.angaben && opts.angaben[k]) meta[k] = opts.angaben[k];
  const ich = stage === 3 && opts.unterschrift || null, danach = ich || fuellen; delete meta.unterschrift; delete meta.fuellung; delete meta.sha256;
  if (ich) meta.unterschrift = 1;
  if (fuellen) meta.fuellung = 1;
  if (sha) meta.sha256 = sha;
  let mb = utf8(pyDump(meta, null));
  mb = cat(mb, new Uint8Array((64 - (mb.length % 64)) % 64).fill(0x20));
  if (mb.length > (64 << 10)) throw new TropfenError("Datei: Metadaten zu groß.", "input");
  const mac = stage === 3 ? new Hmac512(K.mac).update(cat(FCTX, utf8("/mac|"), head)) : null, aus = await Ausgabe.neu(q.laenge * 1.01 + head.length), raus = opts.schutz ? new Huelle(opts.schutz, aus) : aus;
  try {
    raus.dazu(head); let lang = head.length;
    const put = async (i, last, plain) => { const c = await sealBlock(K, n2, i, last, plain, hh), rec = cat(u32be(c.length), c); raus.dazu(rec); lang += rec.length; if (mac) mac.update(rec); };
    await put(0, q.laenge === 0 && !danach, mb);
    let i = 1; const summe = ich && new Sha512(), probe = sha && new Sha256();
    for (let off = 0; off < q.laenge; off += CHUNK, i++) {
      await atem(); const cur = await q.lesen(off, CHUNK); if (cur.length !== Math.min(CHUNK, q.laenge - off)) throw new TropfenError(GEAENDERT, "input");
      if (summe) summe.update(cur); if (probe) probe.update(cur);
      await put(i, off + CHUNK >= q.laenge && !danach, compress ? await zlibCompress(cur) : cur);
      melde(vorher + (1 - vorher) * Math.min(1, (off + cur.length) / q.laenge));
    }
    if (probe && hex(probe.digest()) !== sha) throw new TropfenError(GEAENDERT, "input");
    if (fuellen) {                                                       // Nullen, bis samt Unterschrift und Ende genau die Stufe erreicht ist
      const rand = 36, rest = 4 + 32 + (ich ? rand + SIG.SIEGEL_LAENGE : 0); let fehlt = groessenstufe(lang + rand + rest) - lang - rest;
      while (fehlt) { let n = Math.min(CHUNK, fehlt - rand); fehlt -= n + rand; if (fehlt > 0 && fehlt < rand) { n -= rand; fehlt += rand; } await put(i++, !fehlt && !ich, new Uint8Array(n)); }
    }
    if (ich) await put(i++, true, cat(SIG.SIEGEL, SIG.unterschreiben(ich, SIG.DATEI, K.siegel, cat(sha512(mb), summe.digest()))));
    const end = u32be(0); raus.dazu(end);
    if (mac) { mac.update(cat(end, be64(i))); raus.dazu(mac.digest().subarray(0, 32)); }
    if (raus !== aus) raus.ende();
    return await aus.fertig();
  } catch (e) { aus.weg(); throw e; }
}
const SUMME_BIS = 2 ** 31;                                     // darüber dauerte zweimal lesen zu lange (filecrypt.py)
const GEAENDERT = "Die Datei hat sich geändert, während Tropfen sie gelesen hat. Bitte noch einmal versuchen.";
export function peekFile(b) {
  if (b.length < 12 || b[0] !== 0x54 || b[1] !== 0x52 || b[2] !== 0x50 || b[3] !== 0x46) return null;
  if (b[4] === 4) return { stage: 3, compressed: false, version: 4, s1: true };                   // mit Fehlerschutz: innen steckt immer Stufe 3
  return { stage: b[5], compressed: !!(b[6] & 1), version: b[4], s1: b[4] >= 2, zusatz: b[4] === FILE_VERSION_ZUSATZ || b[4] === FILE_VERSION_PLUS ? b[7] : 0,
    mehrere: b[4] === FILE_VERSION_PLUS && !!(b[6] & FLAG_MEHRERE) };
}
/** Kopf einer .trpf-Datei lesen und prüfen (auch für filecheck.js) */
export function dateiKopf(b) {
  if (b.length < 12 || fromUtf8(b.subarray(0, 4)) !== "TRPF") throw new TropfenError("Das ist keine Tropfen-Datei (.trpf): Kennung „TRPF“ fehlt.");
  const ver = b[4], stage = b[5], flags = b[6];
  const plus = ver === FILE_VERSION_PLUS;
  if (![1, 2, 3, FILE_VERSION_ZUSATZ, FILE_VERSION_PLUS].includes(ver)) throw new TropfenError(`Tropfen-Datei Version ${ver} wird nicht unterstützt (neueres Tropfen nötig).`);
  if ((ver === FILE_VERSION_ZUSATZ || plus) && stage === 3 && b[7] > ZUSATZ_MAX) throw new TropfenError("Diese Tropfen-Datei benutzt Zusatz-Schichten, die dieses Tropfen nicht kennt (neueres Tropfen nötig).");
  if ((stage !== 2 && stage !== 3) || (flags & ~(plus ? FLAG_ZLIB | FLAG_MEHRERE : FLAG_ZLIB)) || (plus ? stage !== 3 : ver === FILE_VERSION_ZUSATZ ? !b[7] || stage !== 3 : b[7] !== 0)) throw new TropfenError("Tropfen-Datei: Kopf beschädigt.");
  const dv = new DataView(b.buffer, b.byteOffset, b.byteLength);
  const chunk = dv.getUint32(8);
  if (chunk < 1024 || chunk > (64 << 20)) throw new TropfenError("Tropfen-Datei: Blockgröße ungültig.");
  const o3 = ver >= 2 ? 60 : 36; let hl = o3 + (stage === 3 ? 56 : 0);
  if (b.length < hl) throw new TropfenError("Tropfen-Datei: Kopf abgeschnitten.");
  const basis = b.subarray(0, hl), briefe = [];
  if (flags & FLAG_MEHRERE) {
    if (b.length > hl && !PLAETZE.includes(b[hl])) throw new TropfenError("Tropfen-Datei: Kopf beschädigt.");
    if (b.length < hl + 1 || b.length < hl + 1 + b[hl] * UMSCHLAG) throw new TropfenError("Tropfen-Datei: Kopf abgeschnitten.");
    const n = b[hl++]; for (let j = 0; j < n; j++, hl += UMSCHLAG) briefe.push(b.subarray(hl, hl + UMSCHLAG));
  }
  const head = b.subarray(0, hl), n2 = b.subarray(12, 36), n1 = ver >= 2 ? b.subarray(36, 60) : null;
  const salt3 = stage === 3 ? b.subarray(o3, o3 + 32) : null, n3 = stage === 3 ? b.subarray(o3 + 32, o3 + 56) : null;
  return { ver, stage, satz: b[7], flags, chunk, hl, head, basis, briefe, n2, n1, salt3, n3, dv, hh: kopfSumme(head), maxct: chunk + Math.floor(chunk / 100) + 1024 + 32 };
}
/** Kopf aus einer Quelle (Anfang der Datei genügt) */
export const kopfAus = async q => dateiKopf(await q.lesen(0, 128 + PLAETZE[PLAETZE.length - 1] * UMSCHLAG), q.laenge);
/** Schneller Blick, ob Master S3 und Zusatzschlüssel passen: nur die äußere Schicht eines Umschlags oder eines der ersten Blöcke [[Nummer, Chiffrat]] (der erste
 *  kann beschädigt sein). Spart beim Suchen die Ableitungen für S1 und S2. true heißt nur: genauer ansehen (filecrypt.py aussen_passt). */
export async function aussenPasst(k, kr, bloecke) {
  if (k.stage !== 3) return true;
  const K = { stage: 3 }; s3File(K, kr, k.salt3, k.n3, k.satz); const hh = k.briefe.length ? kopfSumme(k.basis) : k.hh;
  for (const [i, ct] of k.briefe.length ? k.briefe.entries() : bloecke) for (const last of k.briefe.length ? [false] : [false, true]) if (await s3Ab(K, i, last, ct, hh)) return true;
  return false;
}
/** Schlüssel zu einer gelesenen Datei. Ist sie für mehrere und dieser Schlüsselbund gehört nicht dazu, wirft es (kind „auth“). */
export async function dateiSchluessel(k, kr) {
  const K = fileKeys(k.stage, kr, k.n2, k.salt3, k.n3, k.n1, k.ver, k.satz);
  if (!k.briefe.length) return K;
  const hh = kopfSumme(k.basis);
  for (const [p, u] of k.briefe.entries()) { const b = await offen(K, k.n2, p, false, u, hh, true); if (b) return geheimKeys(s1File(K, p, b, true), k.hh, k.n2, k.n1, k.n3, k.satz); }
  throw new TropfenError("Diese Datei ist für mehrere Schlüsselbunde verschlüsselt, dieser gehört aber nicht dazu – oder die Datei ist beschädigt.", "auth");
}
export const hatFuellung = (k, meta) => k.ver === FILE_VERSION_PLUS && meta.fuellung === 1;
export const dateiBlock = (K, k, i, last, ct) => openBlock(K, k.n2, i, last, ct, k.hh);
export const dateiMac = (K, k) => new Hmac512(K.mac).update(cat(FCTX, utf8("/mac|"), k.head));
export const entpacken = (d, limit) => zlibDecompress(d, limit);
/** Dateiname aus den Metadaten: nur der letzte Teil, ohne verbotene Zeichen */
export function sichererName(name, ersatz = "entschluesselt.bin") {
  let n = String(name || "").split(/[\\/]/).pop().trim() || ersatz;
  n = Array.from(n, c => ('<>:"/\\|?*\0'.includes(c) || c.charCodeAt(0) < 32 ? "_" : c)).join("").slice(0, 200);
  return n === "." || n === ".." || !n ? ersatz : n;
}
/** .trpf der Reihe nach entschlüsseln: liefert zuerst {name, size, meta}, dann den Inhalt in Stücken; return: alle Angaben. Echt und vollständig ist er erst,
 *  wenn der Generator ohne Fehler zu Ende ist. opts.probe: nur zum Vergleichen (Ablauf egal). Mit Fehlerschutz werden kaputte Stellen dabei von selbst wieder ganz. */
export async function* dateiStrom(b, kr, opts = {}) {
  let q = quelle(b); const g = await Geschuetzt.von(q); if (g) q = g;
  const k = await kopfAus(q), { ver, stage, flags, chunk, hl, n2, n1, hh, maxct } = k;
  const K = await dateiSchluessel(k, kr), mac = stage === 3 ? dateiMac(K, k) : null;
  let pos = hl;
  const readRec = async () => {
    const lb = await q.lesen(pos, 4); if (lb.length < 4) throw new TropfenError("Tropfen-Datei ist abgeschnitten (Ende fehlt).");
    const n = lb[0] * 2 ** 24 + (lb[1] << 16 | lb[2] << 8 | lb[3]); pos += 4;
    if (n === 0) { if (mac) mac.update(lb); return null; }
    if (n > maxct) throw new TropfenError("Tropfen-Datei: Blocklänge ungültig (Datei beschädigt).");
    const c = await q.lesen(pos, n); pos += n; if (c.length < n) throw new TropfenError("Tropfen-Datei ist abgeschnitten (Ende fehlt).");
    if (mac) mac.update(cat(lb, c));
    return c;
  };
  const openRec = async (i, c, last) => {
    const p = await openBlock(K, n2, i, last, c, hh);
    if (p) return p;
    if (i === 0) throw new TropfenError("Tropfen-Datei: Prüfung fehlgeschlagen – " + (ver >= 3 ? (stage === 2 ? "Master S1 oder Master S2" : "Master S1, Master S2, Master S3 oder Zusatzschlüssel")
      : stage === 2 ? "Master S2" : "Master S2, Master S3 oder Zusatzschlüssel") + " falsch, oder die Datei ist beschädigt.", "auth");
    throw new TropfenError(`Tropfen-Datei: Block ${i} ist beschädigt oder verändert (Prüfsumme falsch).`);
  };
  let cur = await readRec();
  if (!cur) throw new TropfenError("Tropfen-Datei: keine Metadaten (beschädigt).");
  let nxt = await readRec();
  const metaRaw = await openRec(0, cur, nxt === null);
  let meta;
  try { meta = JSON.parse(fromUtf8(metaRaw)); if (typeof meta.size !== "number") throw 0; }
  catch {                                   // Version 2: S2 (und S3) haben gepasst – also stimmt S1 nicht
    if (n1) throw new TropfenError(stage === 3 ? "Tropfen-Datei: Master S1 falsch (S2 und S3 haben gepasst) – es wurde nichts gespeichert."
                                               : "Tropfen-Datei: Master S1 falsch (S2 hat gepasst) – es wurde nichts gespeichert.", "auth");
    throw new TropfenError("Tropfen-Datei: Metadaten unlesbar.");
  }
  const name = sichererName(meta.name), angaben = ANG.ausMeta(meta), gefuellt = hatFuellung(k, meta), sha = /^[0-9a-f]{64}$/.test(meta.sha256) ? meta.sha256 : "";
  if (!opts.probe) ANG.pruefen(angaben, true);
  yield { name, size: meta.size, meta };
  const mit = meta.unterschrift === 1 && !!K.siegel, summe = mit && new Sha512(), orig = sha && new Sha256(); let i = 1, done = 0, unterschrift = null;
  if (mit && nxt === null) throw new TropfenError("Tropfen-Datei: Die Unterschrift fehlt oder ist unlesbar.");
  cur = nxt;
  while (cur !== null) {
    await atem(); nxt = await readRec();
    let p = await openRec(i, cur, nxt === null);
    if (mit && nxt === null) { unterschrift = siegelPruefen(K, p, metaRaw, summe); i++; break; }
    if (gefuellt && done === meta.size) { i++; cur = nxt; continue; }                // nur zum Verbergen der Größe da
    if (flags & 1) {
      try { p = await zlibDecompress(p, chunk); } catch (e) { throw e instanceof TropfenError ? e : new TropfenError(`Tropfen-Datei: Block ${i} lässt sich nicht entpacken.`); }
    }
    done += p.length; i++; if (summe) summe.update(p); if (orig) orig.update(p);
    if (done > meta.size) throw new TropfenError("Tropfen-Datei: mehr Daten als angegeben (verändert).");
    yield p; opts.onProgress && opts.onProgress(meta.size ? done / meta.size : 1);
    cur = nxt;
  }
  if (mac) {
    mac.update(be64(i));
    const tag = await q.lesen(pos, 32); pos += 32;
    if (tag.length !== 32 || !eq(mac.digest().subarray(0, 32), tag)) throw new TropfenError("Tropfen-Datei: Gesamtprüfung (HMAC-SHA-512) fehlgeschlagen – Datei verändert.");
  }
  if (pos !== q.laenge) throw new TropfenError("Tropfen-Datei: Daten nach dem Ende (verändert oder zusammengeklebt).");
  if (done !== meta.size) throw new TropfenError("Tropfen-Datei: Größe stimmt nicht (abgeschnitten oder verändert).");
  if (orig && hex(orig.digest()) !== sha) throw new TropfenError("Tropfen-Datei: Die Prüfsumme des Originals stimmt nicht – es wurde nichts gespeichert.");
  if (g) await g.alles();
  return { name, size: meta.size, mtime: meta.mtime, typ: meta.typ || "", stage, version: ver, zusatz: k.satz, unterschrift, schutz: g ? g.stufe : 0, repariert: g ? g.repariert : 0, ordner: meta.ordner === true, mehrere: k.briefe.length, angaben, sha256: sha,
    einmalId: angaben.einmal && !opts.probe ? ANG.kennung(n2) : "", ...(opts.meta ? { meta } : {}) };
}
/** .trpf (Bytes, Blob, Quelle) -> {name, size, mtime, typ, data (Bytes, bei großen Dateien ein Blob), stage, schutz, repariert, mehrere, angaben, einmalId, sha256} */
export async function decryptFile(b, kr, opts = {}) {
  const g = dateiStrom(b, kr, opts), kopf = (await g.next()).value, aus = await Ausgabe.neu(kopf.size);
  try { for (;;) { const x = await g.next(); if (x.done) return { ...x.value, data: await aus.fertig() }; aus.dazu(x.value); } } catch (e) { aus.weg(); throw e; }
}
/** Unterschrift am Ende einer Datei prüfen: block = Klartext des letzten Blocks, summe = Sha512 über den ganzen Inhalt */
export function siegelPruefen(K, block, metaRaw, summe) {
  if (!SIG.istSiegel(block)) throw new TropfenError("Tropfen-Datei: Die Unterschrift fehlt oder ist unlesbar.");
  return SIG.pruefen(block.subarray(SIG.SIEGEL.length), SIG.DATEI, K.siegel, cat(sha512(metaRaw), summe.digest()));
}
/** (3.9.7) Auf einen anderen Schlüsselbund umstellen: mit alt öffnen, gleich mit neu verschlüsseln, zur Probe wieder öffnen und vergleichen. Name, Zeit,
 *  Art (auch Ordner), Packen und Fehlerschutz bleiben; Zusatz-Schichten hat sie, wenn die alte sie hatte oder zusatz gesetzt ist. Eine Unterschrift
 *  gilt nur im alten Schlüsselbund: Die eigene (ich: ihr geheimer Teil) wird neu gesetzt, eine fremde fällt weg. empf: für wen sie außerdem sein soll. -> {data, weg: öffentlicher Teil der fremden|null} */
export async function umschluesseln(b, alt, neu, zusatz = 0, ich = null, empf = [], fort = []) {
  // 1. ganz prüfen: Unterschrift und alles andere, bevor etwas geschrieben wird (der Klartext geht nirgends hin)
  let r, meta = null; const sha = new Sha256(), g1 = dateiStrom(b, alt, { probe: true, onProgress: fort[0] });
  for (;;) { const x = await g1.next(); if (x.done) { r = x.value; break; } if (x.value.meta) meta = x.value.meta; else sha.update(x.value); }
  const m = meta, mehr = {}, sig = r.unterschrift, eigene = !!(sig && ich && SIG.oeffentlich(ich) === sig.pk), summe = hex(sha.digest());
  if (sig && !sig.ok) throw new TropfenError("Die Unterschrift dieser Datei stimmt nicht – sie bleibt, wie sie ist.");
  for (const [k, v] of Object.entries(m)) if (!["name", "size", "mtime", "typ", "komprimiert", "sha256"].includes(k)) mehr[k] = v;
  // 2. aus der alten lesen und gleich mit dem neuen verschlüsseln
  const g2 = dateiStrom(b, alt, { probe: true }); await g2.next();
  const aus = await encryptFile(new Fluss(g2, m.size), m.name, neu, { compress: m.komprimiert === true, typ: m.typ || "", mtime: (m.mtime || 0) * 1000, metaExtra: mehr, schutz: r.schutz, zusatz: Math.max(zusatzSatz(zusatz), r.zusatz), unterschrift: eigene ? ich : null,
    mehr: empf, fuellen: m.fuellung === 1, sha256: m.ordner === true ? false : summe, onProgress: fort[1] });
  // 3. zur Probe wieder öffnen
  const probe = new Sha256(), g3 = dateiStrom(aus, neu, { probe: true, onProgress: fort[2] });
  for (;;) { const x = await g3.next(); if (x.done) break; if (!x.value.meta) probe.update(x.value); }
  if (hex(probe.digest()) !== summe) throw new TropfenError("Die Gegenprobe ist fehlgeschlagen – die alte Datei bleibt.");
  return { data: aus, weg: sig && !eigene ? sig.pk : null };
}


// (3.9) Ordner als tar (POSIX/PAX, UTF-8-Namen) – wie tropfen/core/folder.py; files: [{path: "Ordner/a/b.txt", data (Bytes oder Datei), mtime}]
export function tarBuild(files, dirs = []) {
  const parts = [], enc = s => utf8(s);
  const oct = (n, len) => utf8(n.toString(8).padStart(len - 1, "0") + "\0");
  function header(name, size, mtime, type) {
    const h = new Uint8Array(512), put = (b, off) => h.set(b.subarray(0, Math.min(b.length, 512 - off)), off);
    const nb = enc(name), ascii = /^[\x20-\x7e]*$/.test(name);
    let pax = null;
    if (nb.length > 100 || !ascii || size > 0o77777777777) {
      const rec = k => { const body = ` ${k}\n`; let len = enc(body).length; let L = len + String(len).length; if (String(L).length !== String(L - String(len).length).length) L++; return `${L}${body}`; };
      pax = enc(rec(`path=${name}`) + (size > 0o77777777777 ? rec(`size=${size}`) : ""));
    }
    put(enc(ascii && nb.length <= 100 ? name : name.replace(/[^\x20-\x7e]/g, "_").slice(-99)), 0);
    put(oct(type === "5" ? 0o755 : 0o644, 8), 100); put(oct(0, 8), 108); put(oct(0, 8), 116);
    put(oct(size > 0o77777777777 ? 0 : size, 12), 124); put(oct(Math.max(0, Math.floor(mtime)), 12), 136);
    h.fill(0x20, 148, 156); h[156] = type.charCodeAt(0); put(enc("ustar\0"), 257); put(enc("00"), 263);
    let sum = 0; for (const x of h) sum += x; put(utf8(sum.toString(8).padStart(6, "0") + "\0 "), 148);
    return { h, pax };
  }
  const add = (name, data, mtime, type) => {
    const n = data.size ?? data.length, { h, pax } = header(name, n, mtime, type);
    if (pax) { const ph = header("././@PaxHeader", pax.length, mtime, "x").h; parts.push(ph, pax, new Uint8Array((512 - pax.length % 512) % 512)); }
    parts.push(h, data, new Uint8Array((512 - n % 512) % 512));
  };
  for (const d of dirs) add(d.path.replace(/\/?$/, "/"), new Uint8Array(0), d.mtime || Date.now() / 1000, "5");
  for (const f of files) add(f.path, f.data, f.mtime || Date.now() / 1000, "0");
  parts.push(new Uint8Array(1024));
  return parts.some(x => x.size !== undefined) ? new Blob(parts) : cat(...parts);      // sind Dateien selbst dabei, wird nichts davon in den Arbeitsspeicher geholt
}
