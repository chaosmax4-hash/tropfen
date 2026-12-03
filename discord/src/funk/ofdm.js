// OFDM-Funkmodem wie tropfen/audio/ofdm.py (Profile, QAM, Rahmen, Sender, Empfänger). Komplexe Zahlen als getrennte
// Float64Arrays (re, im). Rahmenformat bitgenau wie die App; Signalverarbeitung gleichwertig.
import { shake256, cat, utf8 } from "../core.js";
import { ldpcCode } from "./ldpc.js";
import { fft, rfft, irfft, nextSmooth } from "./fft.js";
export const LAST_CONST = { seq: 0, b: 0, pts: null };

export const PILOT_SPACING = 12, PILOT_SHIFT = 3, PILOT_PERIOD = 4, PILOT_BOOST = 4 / 3;
export const OFDM_PROFILE_DEFS = {
  0: ["Funk 3 kHz", "Walkie-Talkie / FM / AM über Mikrofon und Lautsprecher", 8000, 256, 32, 13, 92],
  1: ["Funk schmal", "schmale oder alte Funkgeräte, starke Rand-Dämpfung", 8000, 256, 32, 19, 83],
  2: ["Breit 5 kHz", "Datenbuchse/9600-Port, Kabel, PC – Funk nur mit ≥ 5 kHz NF-Bandbreite", 12000, 384, 48, 13, 152],
};
export const PIDS = [0, 1, 2];
export const OFDM_MODS = [1, 2, 4, 6, 8, 10];
export const OFDM_MOD_NAMES = { 1: "BPSK", 2: "QPSK", 4: "16-QAM", 6: "64-QAM", 8: "256-QAM", 10: "1024-QAM" };
// (3.9.1) Rate-Index 4 = 1/3 (noch robuster als 1/2) – im Kopf als Version 2 + Rate-Feld 0, wie in der App
export const OFDM_RATES = [[1, 2], [2, 3], [3, 4], [5, 6], [1, 3]];
export const OFDM_RATE_NAMES = ["1/2", "2/3", "3/4", "5/6", "1/3"];
export const LDPC_N = 2304, HDR_N = 256, HDR_K = 64, OFDM_VERSION = 1;
export const PTYPE_RAW = 1, PTYPE_TEXT = 2, PTYPE_BUNDLE = 3, PTYPE_TEST = 4, PTYPE_FOUNTAIN = 5, PTYPE_CTRL = 6, PTYPE_LINK = 7;
const CLIP_TABLE = { 1: [1.5, 1.5, 1.5, 1.5, 1.5], 2: [1.6, 1.6, 1.6, 1.6, 1.6], 4: [1.7, 1.8, 1.9, 2.1, 1.7], 6: [2.1, 2.3, 2.4, 2.5, 2.1], 8: [2.4, 2.6, 2.8, 3.0, 2.4], 10: [2.6, 3.0, 3.2, 3.4, 2.6] };
const CLIP_CLEAN = { 1: 2.2, 2: 2.4, 4: 2.8, 6: 3.2, 8: 3.6, 10: 3.6 };
export const clipRatio = (b, ri, spitze = "leistung") => (spitze === "sauber" ? CLIP_CLEAN[b] : CLIP_TABLE[b][ri]);
export const OFDM_PEAK = 0.89, OFDM_MAX_PAYLOAD = 512 << 10;

export class OFDMError extends Error {}
export class OFDMNotFound extends OFDMError {}

const pmod = (a, m) => ((a % m) + m) % m;
export function nPilots(Nc, s) {
  const first = pmod(PILOT_SHIFT * (s % PILOT_PERIOD), PILOT_SPACING);
  return first >= Nc ? 0 : Math.floor((Nc - 1 - first) / PILOT_SPACING) + 1;
}
function geom(pid) { const [, , fs, N, cp, klo, khi] = OFDM_PROFILE_DEFS[pid]; return { fs, N, cp, klo, khi, Nc: khi - klo + 1 }; }
export function ofdmNetBps(pid, b, ri) {
  const { fs, N, cp, Nc } = geom(pid), [n, d] = OFDM_RATES[ri];
  let avg = 0; for (let s = 0; s < PILOT_PERIOD; s++) avg += Nc - nPilots(Nc, s);
  return avg / PILOT_PERIOD * b * n / d * fs / (N + cp);
}
export function frameDims(pid, b, ri, length) {
  const { Nc } = geom(pid), [n, d] = OFDM_RATES[ri], k = Math.floor(LDPC_N * n / d);
  const Lb = 8 * (length + 4), ncw = Math.max(1, Math.ceil(Lb / k));
  let H = 0, cap = 0;
  while (cap < HDR_N) { cap += Nc - nPilots(Nc, H); H++; }
  const nq = Math.ceil(ncw * LDPC_N / b);
  let D = 0; cap = 0;
  while (cap < nq) { cap += Nc - nPilots(Nc, H + D); D++; }
  return { k, Lb, ncw, H, nq, D, S: H + D };
}
export function ofdmFrameSeconds(pid, b, ri, length) {
  const { fs, N, cp } = geom(pid), S = frameDims(pid, b, ri, length).S;
  return (2 * cp + 2 * N + S * (N + cp) + cp + N) / fs;
}

// ---------- Profil ----------
class Profile {
  constructor(pid) {
    const [name, desc, fs, N, cp, klo, khi] = OFDM_PROFILE_DEFS[pid];
    Object.assign(this, { pid, name, desc, fs, N, cp, klo, khi });
    const Nc = this.Nc = khi - klo + 1;
    this.Ns = N + cp; this.df = fs / N; this.fLo = klo * this.df; this.fHi = khi * this.df;
    this.backoff = Math.floor(cp / 4);
    this.k = Float64Array.from({ length: Nc }, (_, c) => klo + c);
    const seed = utf8(`Tropfen/OFDM/v1/profile${pid}`);
    const q = shake256(cat(seed, utf8("/lts")), Nc), pv = shake256(cat(seed, utf8("/pilot")), Nc);
    this.ltsR = new Float64Array(Nc); this.ltsI = new Float64Array(Nc); this.pilotVal = new Float64Array(Nc);
    for (let c = 0; c < Nc; c++) {
      const a = Math.PI / 4 + Math.PI / 2 * (q[c] & 3);
      this.ltsR[c] = Math.cos(a); this.ltsI[c] = Math.sin(a);
      this.pilotVal[c] = (1 - 2 * (pv[c] & 1)) * PILOT_BOOST;
    }
    // DFT-Tabellen nur für die genutzten Träger
    this.cosT = new Float64Array(Nc * N); this.sinT = new Float64Array(Nc * N);
    for (let c = 0; c < Nc; c++) for (let n = 0; n < N; n++) {
      const a = 2 * Math.PI * ((this.k[c] * n) % N) / N;
      this.cosT[c * N + n] = Math.cos(a); this.sinT[c * N + n] = Math.sin(a);
    }
    this.ltsTime = this.ifft(this.ltsR, this.ltsI);
    this.symRate = fs / this.Ns;
    this.pmasks = [0, 1, 2, 3].map(s => Uint8Array.from({ length: Nc }, (_, c) => (pmod(c - PILOT_SHIFT * (s % PILOT_PERIOD), PILOT_SPACING) === 0 ? 1 : 0)));
  }
  pilotMask(s) { return this.pmasks[s % PILOT_PERIOD]; }
  /** Träger (Nc) -> Zeit (N) */
  ifft(Xr, Xi) {
    const { N, Nc } = this, out = new Float64Array(N), sc = 2 / Math.sqrt(2 * Nc);
    for (let c = 0; c < Nc; c++) {
      const xr = Xr[c], xi = Xi[c]; if (!xr && !xi) continue;
      const o = c * N;
      for (let n = 0; n < N; n++) out[n] += xr * this.cosT[o + n] - xi * this.sinT[o + n];
    }
    for (let n = 0; n < N; n++) out[n] *= sc;
    return out;
  }
  /** Zeit (N Werte ab off, außerhalb = 0) -> Träger; optional Phasendrehung um fr Samples */
  fft(y, off, fr = 0) {
    const { N, Nc } = this, re = new Float64Array(Nc), im = new Float64Array(Nc), sc = Math.sqrt(2 * Nc) / N;
    const seg = new Float64Array(N);
    for (let n = 0; n < N; n++) { const i = off + n; seg[n] = i >= 0 && i < y.length ? y[i] : 0; }
    for (let c = 0; c < Nc; c++) {
      let r = 0, q = 0; const o = c * N;
      for (let n = 0; n < N; n++) { r += seg[n] * this.cosT[o + n]; q -= seg[n] * this.sinT[o + n]; }
      r *= sc; q *= sc;
      if (fr) { const a = 2 * Math.PI * this.k[c] * fr / N, cr = Math.cos(a), ci = Math.sin(a); re[c] = r * cr - q * ci; im[c] = r * ci + q * cr; }
      else { re[c] = r; im[c] = q; }
    }
    return [re, im];
  }
}
const PROFILES = new Map();
export function ofdmProfile(pid) { if (!PROFILES.has(pid)) PROFILES.set(pid, new Profile(pid)); return PROFILES.get(pid); }

// ---------- Hilfen ----------
export function resampleFft(x, fsIn, fsOut) {
  if (fsIn === fsOut) return Float64Array.from(x);
  const g = gcd(fsIn, fsOut), up = fsOut / g, down = fsIn / g;
  const L = x.length, Lp = nextSmooth(Math.ceil(L / down)) * down;     // (glatte Länge: schnelle FFT, nur Randeffekte anders)
  const [Xr, Xi] = rfft(x, Lp);
  const Lo = Lp / down * up, ho = Math.floor(Lo / 2) + 1;
  const Or = new Float64Array(ho), Oi = new Float64Array(ho);
  const m = Math.min(Xr.length, ho) - (up < down ? 1 : 0);
  for (let i = 0; i < m; i++) { Or[i] = Xr[i]; Oi[i] = Xi[i]; }
  const y = irfft(Or, Oi, Lo), f = Lo / Lp;
  const n = Math.round(L * up / down), out = new Float64Array(n);
  for (let i = 0; i < n; i++) out[i] = y[i] * f;
  return out;
}
function gcd(a, b) { while (b) { const t = a % b; a = b; b = t; } return a; }
export function bandFilter(x, fs, fLo, fHi, trans = 100) {
  const L = x.length; if (!L) return new Float64Array(0);
  const Lf = nextSmooth(L);
  const [Xr, Xi] = rfft(x, Lf);
  for (let i = 0; i < Xr.length; i++) {
    const f = i * fs / Lf; let g = 1;
    if (f < fLo) g = 0.5 * (1 + Math.cos(Math.PI * Math.min(1, Math.max(0, (fLo - f) / trans))));
    else if (f > fHi) g = 0.5 * (1 + Math.cos(Math.PI * Math.min(1, Math.max(0, (f - fHi) / trans))));
    Xr[i] *= g; Xi[i] *= g;
  }
  return irfft(Xr, Xi, Lf).slice(0, L);
}
function bitsOf(bytes, n) {
  const o = new Uint8Array(n);
  for (let i = 0; i < n; i++) o[i] = (bytes[i >> 3] >> (7 - (i & 7))) & 1;
  return o;
}
export function prbsBits(tag, n) { return bitsOf(shake256(cat(utf8("Tropfen/OFDM/prbs|"), tag), (n + 7) >> 3), n); }
let HDR_SCR = null;
const hdrScrambler = () => HDR_SCR || (HDR_SCR = prbsBits(utf8("hdr-scr"), HDR_N));
const IL = new Map();
export function interleaver(tag, n) {
  const key = String.fromCharCode(...tag) + "|" + n;
  if (IL.has(key)) return IL.get(key);
  const k = shake256(cat(utf8("Tropfen/OFDM/il|"), tag), 8 * n), dv = new DataView(k.buffer, k.byteOffset, k.byteLength);
  const hi = new Uint32Array(n), lo = new Uint32Array(n);
  for (let i = 0; i < n; i++) { hi[i] = dv.getUint32(8 * i); lo[i] = dv.getUint32(8 * i + 4); }
  const idx = Array.from({ length: n }, (_, i) => i).sort((a, b) => hi[a] - hi[b] || lo[a] - lo[b] || a - b);
  const p = Int32Array.from(idx);
  if (IL.size > 16) IL.delete(IL.keys().next().value);
  IL.set(key, p);
  return p;
}
const tagOf = (pid, b, ri, ncw) => utf8(`${pid}|${b}|${ri}|${ncw}`);

// ---------- QAM ----------
const AX = new Map();
function qamAxis(b) {
  if (AX.has(b)) return AX.get(b);
  let r;
  if (b === 1) r = { lv: [1, -1], pat: [[0], [1]], h: 1 };
  else {
    const h = b / 2, L = 1 << h, sc = Math.sqrt(2 * (L * L - 1) / 3), lv = [], pat = [], lut = new Int32Array(L);
    for (let i = 0; i < L; i++) {
      lv.push((2 * i - (L - 1)) / sc);
      const g = i ^ (i >> 1); pat.push(Array.from({ length: h }, (_, j) => (g >> (h - 1 - j)) & 1)); lut[g] = i;
    }
    r = { lv, pat, h, lut };
  }
  AX.set(b, r); return r;
}
/** bits (Länge Vielfaches von b) -> [re, im] */
export function qamMap(bits, b) {
  const { lv, h, lut } = qamAxis(b), M = bits.length / b, re = new Float64Array(M), im = new Float64Array(M);
  for (let i = 0; i < M; i++) {
    if (b === 1) { re[i] = bits[i] ? -1 : 1; continue; }
    let v = 0; for (let j = 0; j < h; j++) v = (v << 1) | bits[i * b + j];
    let w = 0; for (let j = 0; j < h; j++) w = (w << 1) | bits[i * b + h + j];
    re[i] = lv[lut[v]]; im[i] = lv[lut[w]];
  }
  return [re, im];
}
/** Max-Log-LLR (positiv = Bit 0) -> Float64Array(M·b) */
export function qamLlr(yr, yi, vr, b, M = yr.length) {
  const { lv, pat, h } = qamAxis(b), out = new Float64Array(M * b), d = new Float64Array(lv.length);
  const axis = (v, base, iv) => {
    for (let l = 0; l < lv.length; l++) { const t = v - lv[l]; d[l] = t * t; }
    for (let j = 0; j < h; j++) {
      let m1 = Infinity, m0 = Infinity;
      for (let l = 0; l < lv.length; l++) { if (pat[l][j]) { if (d[l] < m1) m1 = d[l]; } else if (d[l] < m0) m0 = d[l]; }
      out[base + j] = (m1 - m0) * iv;
    }
  };
  for (let i = 0; i < M; i++) {
    const iv = 1 / Math.max(vr[i], 1e-12);
    axis(yr[i], i * b, iv);
    if (b > 1) axis(yi[i], i * b + h, iv);
  }
  return out;
}

// ---------- Kopf ----------
function crcHqx(bytes, crc = 0xFFFF) {
  for (const by of bytes) { crc ^= by << 8; for (let i = 0; i < 8; i++) crc = crc & 0x8000 ? ((crc << 1) ^ 0x1021) & 0xFFFF : (crc << 1) & 0xFFFF; }
  return crc;
}
const CRC32T = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
export function crc32(b) { let x = 0xffffffff; for (const v of b) x = CRC32T[(x ^ v) & 255] ^ (x >>> 8); return (x ^ 0xffffffff) >>> 0; }
function hdrPack(pid, mi, ri, ptype, length, tidx = 0) {
  const ver = ri < 4 ? 1n : 2n, rf = ri < 4 ? ri : ri - 4;                 // Rate 1/3: Version 2
  const v = (ver << 44n) | (BigInt(pid) << 41n) | (BigInt(mi) << 38n) | (BigInt(rf) << 36n) | (BigInt(ptype) << 33n) | (BigInt(length) << 9n) | BigInt(tidx & 0x1FF);
  const b = new Uint8Array(8);
  for (let i = 0; i < 6; i++) b[i] = Number((v >> BigInt(8 * (5 - i))) & 0xFFn);
  const c = crcHqx(b.subarray(0, 6)); b[6] = c >> 8; b[7] = c & 255;
  return bitsOf(b, 64);
}
function hdrUnpack(bits) {
  const by = new Uint8Array(8);
  for (let i = 0; i < 64; i++) by[i >> 3] |= bits[i] << (7 - (i & 7));
  if (crcHqx(by.subarray(0, 6)) !== ((by[6] << 8) | by[7])) return null;
  let v = 0n; for (let i = 0; i < 6; i++) v = (v << 8n) | BigInt(by[i]);
  const ver = Number(v >> 44n), pid = Number((v >> 41n) & 7n), mi = Number((v >> 38n) & 7n);
  let ri = Number((v >> 36n) & 3n);
  const ptype = Number((v >> 33n) & 7n), length = Number((v >> 9n) & 0xFFFFFFn), tidx = Number(v & 0x1FFn);
  if ((ver !== OFDM_VERSION && ver !== OFDM_VERSION + 1) || !(pid in OFDM_PROFILE_DEFS) || mi >= OFDM_MODS.length || ptype < 1 || ptype > 7) return null;
  if (ver === OFDM_VERSION + 1) { if (ri !== 0) return null; ri = 4; }
  return { pid, mi, b: OFDM_MODS[mi], ri, ptype, length, tidx };
}

// ---------- Sender ----------
function frameSymbols(P, payload, ptype, b, ri, tidx = 0) {
  const dims = frameDims(P.pid, b, ri, payload.length), tag = tagOf(P.pid, b, ri, dims.ncw);
  let hbits = ldpcCode(HDR_N, HDR_K, 5).encode(hdrPack(P.pid, OFDM_MODS.indexOf(b), ri, ptype, payload.length, tidx));
  const hs = hdrScrambler(); hbits = hbits.map((x, i) => x ^ hs[i]);
  const crc = crc32(payload), pl = cat(payload, Uint8Array.of(crc >>> 24, (crc >>> 16) & 255, (crc >>> 8) & 255, crc & 255));
  const pb = bitsOf(pl, pl.length * 8);
  const code = ldpcCode(LDPC_N, dims.k), nbits = dims.ncw * LDPC_N, cw = new Uint8Array(nbits);
  for (let w = 0; w < dims.ncw; w++) {
    const info = new Uint8Array(dims.k); info.set(pb.subarray(w * dims.k, Math.min(pb.length, (w + 1) * dims.k)));
    cw.set(code.encode(info), w * LDPC_N);
  }
  const perm = interleaver(tag, nbits), scr = prbsBits(cat(tag, utf8("/scr")), nbits);
  const all = new Uint8Array(dims.nq * b);
  for (let i = 0; i < nbits; i++) all[i] = cw[perm[i]] ^ scr[i];
  all.set(prbsBits(cat(tag, utf8("/pad")), dims.nq * b - nbits), nbits);
  const [qr, qi] = qamMap(all, b);
  const { S, H } = dims, Nc = P.Nc;
  const Xr = Array.from({ length: S }, () => new Float64Array(Nc)), Xi = Array.from({ length: S }, () => new Float64Array(Nc));
  let hpos = 0, qpos = 0;
  for (let s = 0; s < S; s++) {
    const pm = P.pilotMask(s), dc = [];
    for (let c = 0; c < Nc; c++) { if (pm[c]) Xr[s][c] = P.pilotVal[c]; else dc.push(c); }
    if (s < H) {
      const take = Math.min(dc.length, HDR_N - hpos), fill = prbsBits(cat(tag, utf8("/hfill"), Uint8Array.of(s)), dc.length - take);
      for (let j = 0; j < dc.length; j++) Xr[s][dc[j]] = 1 - 2 * (j < take ? hbits[hpos + j] : fill[j - take]);
      hpos += take;
    } else {
      const take = Math.min(dc.length, dims.nq - qpos);
      let tr = null, ti = null;
      if (take < dc.length) [tr, ti] = qamMap(prbsBits(cat(tag, utf8("/tail")), (dc.length - take) * b), b);
      for (let j = 0; j < dc.length; j++) {
        if (j < take) { Xr[s][dc[j]] = qr[qpos + j]; Xi[s][dc[j]] = qi[qpos + j]; }
        else { Xr[s][dc[j]] = tr[j - take]; Xi[s][dc[j]] = ti[j - take]; }
      }
      qpos += take;
    }
  }
  return { Xr, Xi, dims, tag };
}
function frameBody(P, Xr, Xi, clip) {
  const { N, cp } = P, lts = P.ltsTime, S = Xr.length;
  let body = new Float64Array(2 * cp + 2 * N + S * (N + cp) + cp + N), p = 0;
  body.set(lts.subarray(N - 2 * cp), p); p += 2 * cp; body.set(lts, p); p += N; body.set(lts, p); p += N;
  for (let s = 0; s < S; s++) { const t = P.ifft(Xr[s], Xi[s]); body.set(t.subarray(N - cp), p); p += cp; body.set(t, p); p += N; }
  body.set(lts.subarray(N - cp), p); p += cp; body.set(lts, p);
  let e = 0; for (const v of body) e += v * v;
  const A = clip * Math.sqrt(e / body.length);
  for (let it = 0; it < 3; it++) {
    for (let i = 0; i < body.length; i++) body[i] = body[i] > A ? A : body[i] < -A ? -A : body[i];
    body = bandFilter(body, P.fs, P.fLo - 60, P.fHi + 60);
  }
  return body;
}
function leadTone(fs, freq, rms, seconds) {
  const n = Math.round(seconds * fs), out = new Float64Array(n), nr = Math.min(n, Math.floor(0.02 * fs));
  for (let i = 0; i < n; i++) out[i] = Math.SQRT2 * rms * Math.sin(2 * Math.PI * freq * i / fs);
  for (let i = 0; i < nr; i++) out[i] *= 0.5 * (1 - Math.cos(Math.PI * i / nr));
  return out;
}
/** Rahmen [[payload, ptype, tidx?], …] in EINER Sendung -> Float64Array (Abtastrate fsOut) */
export function ofdmTxFrames(frames, pid, b, ri, fsOut = 48000, leadS = 0.5, levelDb = 0, clip = null, spitze = "leistung") {
  if (!frames.length) throw new Error("OFDM: keine Rahmen.");
  if (!OFDM_MODS.includes(b) || !(ri >= 0 && ri < OFDM_RATES.length) || !(pid in OFDM_PROFILE_DEFS)) throw new Error("OFDM: unbekanntes Profil, Modulation oder Coderate.");
  const P = ofdmProfile(pid);
  if (fsOut < P.fs) throw new Error(`OFDM: Profil P${pid} braucht mindestens sr = ${P.fs}.`);
  const bodies = frames.map(fr => { const { Xr, Xi } = frameSymbols(P, fr[0], fr[1], b, ri, fr[2] || 0); return frameBody(P, Xr, Xi, clip == null ? clipRatio(b, ri, spitze) : clip); });
  let e = 0; for (const v of bodies[0]) e += v * v;
  const parts = [leadTone(P.fs, Math.floor((P.klo + P.khi) / 2) * P.df, Math.sqrt(e / bodies[0].length), leadS), ...bodies, new Float64Array(Math.floor(0.03 * P.fs))];
  let n = 0; for (const q of parts) n += q.length;
  let x = new Float64Array(n), o = 0; for (const q of parts) { x.set(q, o); o += q.length; }
  x = resampleFft(bandFilter(x, P.fs, P.fLo - 60, P.fHi + 60), P.fs, fsOut);
  const sil = Math.floor(0.05 * fsOut), out = new Float64Array(x.length + 2 * sil);
  out.set(x, sil);
  let mx = 0; for (const v of out) mx = Math.max(mx, Math.abs(v));
  const g = OFDM_PEAK * 10 ** (levelDb / 20) / (mx || 1);
  for (let i = 0; i < out.length; i++) out[i] *= g;
  return out;
}
export const ofdmTx = (payload, ptype, pid, b, ri, fsOut = 48000, leadS = 0.5, levelDb = 0, clip = null, tidx = 0, spitze = "leistung") =>
  ofdmTxFrames([[payload, ptype, tidx]], pid, b, ri, fsOut, leadS, levelDb, clip, spitze);

// ---------- Empfänger ----------
export function ncorr(y, t) {
  const N = t.length, L = y.length;
  if (L < N + 1) return new Float64Array(1);
  let nfft = 1; while (nfft < L + N) nfft <<= 1;
  const ar = new Float64Array(nfft), ai = new Float64Array(nfft), br = new Float64Array(nfft), bi = new Float64Array(nfft);
  ar.set(y); br.set(t);
  const [Ar, Ai] = fft(ar, ai), [Br, Bi] = fft(br, bi);
  for (let i = 0; i < nfft; i++) { const r = Ar[i] * Br[i] + Ai[i] * Bi[i], q = Ai[i] * Br[i] - Ar[i] * Bi[i]; Ar[i] = r; Ai[i] = q; }
  const [c] = fft(Ar, Ai, true);
  let tt = 0; for (const v of t) tt += v * v;
  const M = L - N + 1, out = new Float64Array(M), cs = new Float64Array(L + 1);
  for (let i = 0; i < L; i++) cs[i + 1] = cs[i] + y[i] * y[i];
  for (let i = 0; i < M; i++) out[i] = c[i] / nfft / Math.sqrt(Math.max(cs[i + N] - cs[i], 1e-20) * tt);
  return out;
}
function findPreambles(y, P, thr = 0.35, maxc = 64) {
  const nc = ncorr(y, P.ltsTime), N = P.N;
  if (nc.length <= N) return { found: [], nc };
  const M = nc.length - N, groups = []; let cur = null, last = -1e9;
  for (let i = 0; i < M; i++) {
    const a = nc[i], b = nc[i + N];
    const met = Math.sign(a) === Math.sign(b) ? Math.min(Math.abs(a), Math.abs(b)) : 0;
    if (met >= thr) {
      if (cur && i - last <= 2 * N) { if (met > cur.met) { cur.met = met; cur.i = i; } }
      else { cur = { met, i }; groups.push(cur); }
      last = i;
    }
  }
  groups.sort((p, q) => q.met - p.met);
  return { found: groups.slice(0, maxc).map(g => [g.met, g.i]), nc };
}
function parabolic(v, i) {
  if (i > 0 && i < v.length - 1) {
    const a = Math.abs(v[i - 1]), b = Math.abs(v[i]), c = Math.abs(v[i + 1]), den = a - 2 * b + c;
    if (den !== 0) return i + 0.5 * (a - c) / den;
  }
  return i;
}
function besselI0(x) { let s = 1, t = 1; for (let k = 1; k < 60; k++) { t *= (x / (2 * k)) ** 2; s += t; if (t < 1e-17 * s) break; } return s; }
const I08 = besselI0(8);
export function fracResample(y, start, step, count, taps = 48) {
  const half = taps / 2, out = new Float64Array(count), L = y.length;
  for (let j = 0; j < count; j++) {
    const pos = start + j * step, i0 = Math.floor(pos), fr = pos - i0;
    let s = 0;
    for (let m = -half + 1; m <= half; m++) {
      const idx = i0 + m; if (idx < 0 || idx >= L) continue;
      const d = m - fr, x = 1 - (d / (half + 0.5)) ** 2;
      if (x <= 0) continue;
      const kw = besselI0(8 * Math.sqrt(Math.min(1, x))) / I08;
      const sinc = d === 0 ? 1 : Math.sin(Math.PI * d) / (Math.PI * d);
      s += y[idx] * sinc * kw;
    }
    out[j] = s;
  }
  return out;
}
const cmul = (ar, ai, br, bi) => [ar * br - ai * bi, ar * bi + ai * br];
const angle = (r, i) => Math.atan2(i, r);
function preciseRho(y, P, t0, tp, Dnom) {
  const N = P.N, b0 = P.backoff, a = Math.round(t0) - b0, c = Math.round(tp) - b0;
  if (a < 0 || c + N > y.length) return (tp - t0) / Dnom;
  const [Cr, Ci] = P.fft(y, c), [Ar, Ai] = P.fft(y, a);
  const crR = new Float64Array(P.Nc), crI = new Float64Array(P.Nc);
  for (let k = 0; k < P.Nc; k++) { crR[k] = Cr[k] * Ar[k] + Ci[k] * Ai[k]; crI[k] = Ci[k] * Ar[k] - Cr[k] * Ai[k]; }
  let sr = 0, si = 0;
  for (let k = 1; k < P.Nc; k++) { sr += crR[k] * crR[k - 1] + crI[k] * crI[k - 1]; si += crI[k] * crR[k - 1] - crR[k] * crI[k - 1]; }
  const frac = -angle(sr, si) * N / (2 * Math.PI), D = (c - a) + frac;
  if (Math.abs(D - (tp - t0)) > 2) return (tp - t0) / Dnom;
  return D / Dnom;
}
function unwrap(p) {
  const o = Float64Array.from(p);
  for (let i = 1; i < o.length; i++) { let d = o[i] - o[i - 1]; d = d - 2 * Math.PI * Math.round(d / (2 * Math.PI)); o[i] = o[i - 1] + d; }
  return o;
}
function win(y, P, st) { const i = Math.floor(st); return P.fft(y, i, st - i); }
function driftFromPilots(y, P, t0, S) {
  const N = P.N, b0 = P.backoff;
  const ok = st => Math.floor(st) >= 0 && Math.floor(st) + N <= y.length;
  if (!ok(t0 - b0) || !ok(t0 + N - b0)) return null;
  const [Ar, Ai] = win(y, P, t0 - b0), [Br, Bi] = win(y, P, t0 + N - b0);
  const Hr = new Float64Array(P.Nc), Hi = new Float64Array(P.Nc);
  for (let c = 0; c < P.Nc; c++) { // (A+B)/(2 lts)
    const nr = (Ar[c] + Br[c]) / 2, ni = (Ai[c] + Bi[c]) / 2, lr = P.ltsR[c], li = P.ltsI[c];
    Hr[c] = nr * lr + ni * li; Hi[c] = ni * lr - nr * li;
  }
  const ph = [], wt = [];
  for (let s = 0; s < S; s++) {
    const st = t0 + 2 * N + s * P.Ns + P.cp - b0;
    if (!ok(st)) break;
    const [Yr, Yi] = win(y, P, st), pm = P.pilotMask(s), Z = [], W = [];
    for (let c = 0; c < P.Nc; c++) if (pm[c]) {
      const dr = Hr[c] * P.pilotVal[c], di = Hi[c] * P.pilotVal[c], dd = dr * dr + di * di || 1e-30;
      Z.push([(Yr[c] * dr + Yi[c] * di) / dd, (Yi[c] * dr - Yr[c] * di) / dd]); W.push(Hr[c] * Hr[c] + Hi[c] * Hi[c]);
    }
    let sr = 0, si = 0;
    for (let j = 1; j < Z.length; j++) { const w = Math.sqrt(W[j] * W[j - 1]); sr += (Z[j][0] * Z[j - 1][0] + Z[j][1] * Z[j - 1][1]) * w; si += (Z[j][1] * Z[j - 1][0] - Z[j][0] * Z[j - 1][1]) * w; }
    ph.push(angle(sr, si)); wt.push(Math.hypot(sr, si));
  }
  if (ph.length < 8) return null;
  const delay = Array.from(unwrap(ph), v => -v * N / (2 * Math.PI * PILOT_SPACING));
  // gewichtete Gerade (np.polyfit mit w = sqrt(wt) -> Gewicht wt)
  let s0 = 0, s1 = 0, s2 = 0, t0_ = 0, t1 = 0;
  for (let i = 0; i < delay.length; i++) { const x = i * P.Ns, w = wt[i] + 1e-12; s0 += w; s1 += w * x; s2 += w * x * x; t0_ += w * delay[i]; t1 += w * x * delay[i]; }
  const sl = (s0 * t1 - s1 * t0_) / (s0 * s2 - s1 * s1);
  if (!Number.isFinite(sl) || Math.abs(sl) > 600e-6) return null;
  return 1 + sl;
}
function smoothFreq(Hr, Hi, w = 9, wt = null) {
  const n = Hr.length; wt = wt || new Float64Array(n).fill(1);
  let sr = 0, si = 0;
  for (let i = 1; i < n; i++) { const g = Math.sqrt(wt[i] * wt[i - 1]); sr += (Hr[i] * Hr[i - 1] + Hi[i] * Hi[i - 1]) * g; si += (Hi[i] * Hr[i - 1] - Hr[i] * Hi[i - 1]) * g; }
  const slope = angle(sr, si), Gr = new Float64Array(n), Gi = new Float64Array(n);
  for (let i = 0; i < n; i++) { const c = Math.cos(slope * i), s = Math.sin(slope * i); Gr[i] = Hr[i] * c + Hi[i] * s; Gi[i] = Hi[i] * c - Hr[i] * s; }
  const oR = new Float64Array(n), oI = new Float64Array(n), h = w >> 1;
  for (let i = 0; i < n; i++) {
    const lo = Math.max(0, i - h), hi = Math.min(n, i + h + 1);
    let c0r, c0i;
    if (hi - lo >= 5) {
      // gewichtete Normalgleichungen (Gewicht wt), Basis 1, x, x²
      const M = [[0, 0, 0], [0, 0, 0], [0, 0, 0]], br = [0, 0, 0], bi = [0, 0, 0];
      for (let j = lo; j < hi; j++) {
        const x = j - i, ww = wt[j], v = [1, x, x * x];
        for (let a = 0; a < 3; a++) { br[a] += ww * v[a] * Gr[j]; bi[a] += ww * v[a] * Gi[j]; for (let b = 0; b < 3; b++) M[a][b] += ww * v[a] * v[b]; }
      }
      c0r = solve3(M, br); c0i = solve3(M, bi);
    } else {
      let sw = 0; c0r = 0; c0i = 0;
      for (let j = lo; j < hi; j++) { sw += wt[j]; c0r += wt[j] * Gr[j]; c0i += wt[j] * Gi[j]; }
      c0r /= sw || 1; c0i /= sw || 1;
    }
    const c = Math.cos(slope * i), s = Math.sin(slope * i);
    oR[i] = c0r * c - c0i * s; oI[i] = c0r * s + c0i * c;
  }
  return [oR, oI];
}
function solve3(M, b) { // erste Komponente der Lösung (Cramer, mit Ausweichlösung)
  const det = m => m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
  const D = det(M);
  if (Math.abs(D) < 1e-18) return b[0] / (M[0][0] || 1);
  const Mx = [[b[0], M[0][1], M[0][2]], [b[1], M[1][1], M[1][2]], [b[2], M[2][1], M[2][2]]];
  return det(Mx) / D;
}
function smoothTime(v, w = 9) {
  const n = v.length; if (w <= 1 || n < 3) return Float64Array.from(v);
  const h = w >> 1, out = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const lo = Math.max(0, i - h), hi = Math.min(n, i + h + 1);
    let n0 = 0, sx = 0, sxx = 0, sy = 0, sxy = 0;
    for (let j = lo; j < hi; j++) { n0++; sx += j; sxx += j * j; sy += v[j]; sxy += j * v[j]; }
    const den = n0 * sxx - sx * sx, slope = den > 1e-9 ? (n0 * sxy - sx * sy) / den : 0;
    out[i] = (sy - slope * sx) / n0 + slope * i;
  }
  return out;
}

class Demod {
  constructor(y, P, t0, S, span = 4) {
    this.P = P; this.span = span; this.S = S;
    const N = P.N, b0 = P.backoff, Nc = P.Nc;
    [this.L1r, this.L1i] = win(y, P, t0 - b0); [this.L2r, this.L2i] = win(y, P, t0 + N - b0);
    this.Yr = []; this.Yi = [];
    for (let s = 0; s < S; s++) { const [r, i] = win(y, P, t0 + 2 * N + s * P.Ns + P.cp - b0); this.Yr.push(r); this.Yi.push(i); }
    this.refR = Array.from({ length: S }, () => new Float64Array(Nc)); this.refI = Array.from({ length: S }, () => new Float64Array(Nc));
    this.rel = Array.from({ length: S }, () => new Uint8Array(Nc));
    for (let s = 0; s < S; s++) { const pm = P.pilotMask(s); for (let c = 0; c < Nc; c++) if (pm[c]) { this.refR[s][c] = P.pilotVal[c]; this.rel[s][c] = 1; } }
    this.estimate();
  }
  estimate(iters = 3) {
    const P = this.P, N = P.N, Nc = P.Nc, S = this.S, kk = P.k;
    const nr0 = new Float64Array(Nc), ni0 = new Float64Array(Nc);
    for (let c = 0; c < Nc; c++) { // (L1+L2)/lts
      const sr = this.L1r[c] + this.L2r[c], si = this.L1i[c] + this.L2i[c], lr = P.ltsR[c], li = P.ltsI[c];
      nr0[c] = sr * lr + si * li; ni0[c] = si * lr - sr * li;
    }
    let [Hr, Hi] = smoothFreq(nr0.map(v => v / 2), ni0.map(v => v / 2));
    const G = Math.round(this.span * 20) + 1, grid = Float64Array.from({ length: G }, (_, g) => -this.span + 2 * this.span * g / (G - 1));
    let cntRel = 0; for (const r of this.rel) for (const v of r) cntRel += v;
    const dense = cntRel / (S * Nc) > 0.5, tw = dense ? 3 : 9;
    let gR = new Float64Array(S), gI = new Float64Array(S), tau = new Float64Array(S);
    const Cr = Array.from({ length: S }, () => new Float64Array(Nc)), Ci = Array.from({ length: S }, () => new Float64Array(Nc));
    const Er = new Float64Array(Nc * G), Ei = new Float64Array(Nc * G);
    for (let c = 0; c < Nc; c++) for (let g = 0; g < G; g++) { const a = -2 * Math.PI * kk[c] * grid[g] / N; Er[c * G + g] = Math.cos(a); Ei[c * G + g] = Math.sin(a); }
    for (let it = 0; it < iters; it++) {
      const ang = new Float64Array(S), mag = new Float64Array(S);
      for (let s = 0; s < S; s++) {
        const rel = this.rel[s], Yr = this.Yr[s], Yi = this.Yi[s], rr = this.refR[s], ri = this.refI[s];
        const WZr = new Float64Array(Nc), WZi = new Float64Array(Nc); let Wsum = 0;
        for (let c = 0; c < Nc; c++) {
          if (!rel[c]) continue;
          const [dr, di] = cmul(Hr[c], Hi[c], rr[c], ri[c]), dd = dr * dr + di * di;
          if (!dd) continue;
          // W*Z = |d|^2 * Y/d = Y * conj(d)
          WZr[c] = Yr[c] * dr + Yi[c] * di; WZi[c] = Yi[c] * dr - Yr[c] * di; Wsum += dd;
        }
        let best = 0, bv = -1; const Fa = new Float64Array(G);
        for (let g = 0; g < G; g++) {
          let fr = 0, fi = 0;
          for (let c = 0; c < Nc; c++) { if (!WZr[c] && !WZi[c]) continue; const er = Er[c * G + g], ei = Ei[c * G + g]; fr += WZr[c] * er - WZi[c] * ei; fi += WZr[c] * ei + WZi[c] * er; }
          Fa[g] = Math.hypot(fr, fi); if (Fa[g] > bv) { bv = Fa[g]; best = g; }
        }
        const jj = Math.min(G - 2, Math.max(1, best)), a = Fa[jj - 1], b = Fa[jj], c3 = Fa[jj + 1], den = a - 2 * b + c3;
        const off = den !== 0 ? 0.5 * (a - c3) / den : 0;
        tau[s] = grid[jj] + off * (grid[1] - grid[0]);
        let sr = 0, si = 0;
        for (let c = 0; c < Nc; c++) { if (!WZr[c] && !WZi[c]) continue; const ph = -2 * Math.PI * kk[c] * tau[s] / N, er = Math.cos(ph), ei = Math.sin(ph); sr += WZr[c] * er - WZi[c] * ei; si += WZr[c] * ei + WZi[c] * er; }
        const d = Math.max(Wsum, 1e-12); gR[s] = sr / d; gI[s] = si / d;
        mag[s] = Math.hypot(gR[s], gI[s]); ang[s] = angle(gR[s], gI[s]);
      }
      const m2 = smoothTime(mag, tw), a2 = smoothTime(unwrap(ang), tw);
      tau = smoothTime(tau, tw);
      for (let s = 0; s < S; s++) {
        let r = m2[s] * Math.cos(a2[s]), i = m2[s] * Math.sin(a2[s]);
        if (Math.hypot(r, i) <= 1e-6) { r = 1e-6; i = 0; }
        gR[s] = r; gI[s] = i;
        for (let c = 0; c < Nc; c++) { const ph = 2 * Math.PI * kk[c] * tau[s] / N; [Cr[s][c], Ci[s][c]] = cmul(r, i, Math.cos(ph), Math.sin(ph)); }
      }
      const numR = Float64Array.from(nr0), numI = Float64Array.from(ni0), den_ = new Float64Array(Nc).fill(2);
      for (let s = 0; s < S; s++) {
        const rel = this.rel[s];
        for (let c = 0; c < Nc; c++) {
          if (!rel[c]) continue;
          const [dr, di] = cmul(Cr[s][c], Ci[s][c], this.refR[s][c], this.refI[s][c]), dd = dr * dr + di * di;
          const wt = this.refR[s][c] ** 2 + this.refI[s][c] ** 2;
          if (dd) { numR[c] += wt * (this.Yr[s][c] * dr + this.Yi[s][c] * di) / dd; numI[c] += wt * (this.Yi[s][c] * dr - this.Yr[s][c] * di) / dd; }
          den_[c] += wt;
        }
      }
      [Hr, Hi] = smoothFreq(numR.map((v, c) => v / den_[c]), numI.map((v, c) => v / den_[c]), dense ? 3 : 9, den_);
    }
    this.Hr = Hr; this.Hi = Hi; this.Cr = Cr; this.Ci = Ci; this.tau = tau;
    const sumR = new Float64Array(Nc), cntC = new Float64Array(Nc), Rm = [];
    for (let s = 0; s < S; s++) {
      const row = new Float64Array(Nc);
      for (let c = 0; c < Nc; c++) {
        if (!this.rel[s][c]) continue;
        const [hc_r, hc_i] = cmul(Hr[c], Hi[c], Cr[s][c], Ci[s][c]), [pr, pi] = cmul(hc_r, hc_i, this.refR[s][c], this.refI[s][c]);
        const v = (this.Yr[s][c] - pr) ** 2 + (this.Yi[s][c] - pi) ** 2; row[c] = v; sumR[c] += v; cntC[c]++;
      }
      Rm.push(row);
    }
    let sig2 = new Float64Array(Nc);
    for (let c = 0; c < Nc; c++) sig2[c] = (sumR[c] + ((this.L1r[c] - this.L2r[c]) ** 2 + (this.L1i[c] - this.L2i[c]) ** 2) / 2) / (cntC[c] + 1);
    const pad = new Float64Array(Nc + 6);
    for (let i = 0; i < Nc + 6; i++) pad[i] = sig2[Math.min(Nc - 1, Math.max(0, i - 3))];
    let mH = 0; for (let c = 0; c < Nc; c++) mH += Hr[c] ** 2 + Hi[c] ** 2; mH /= Nc;
    const s2 = new Float64Array(Nc);
    for (let c = 0; c < Nc; c++) { let s = 0; for (let j = 0; j < 7; j++) s += pad[c + j]; s2[c] = Math.max(s / 7, 1e-9 * mH); }
    this.sig2 = s2;
    this.eta = new Float64Array(S);
    for (let s = 0; s < S; s++) {
      let n = 0, t = 0; for (let c = 0; c < Nc; c++) if (this.rel[s][c]) { n++; t += Rm[s][c] / s2[c]; }
      this.eta[s] = Math.max(1, n > 0 ? t / n : 1);
    }
  }
  /** mask: Array S von Uint8Array(Nc) – zeilenweise -> {xr, xi, v} */
  equalize(mask) {
    const xr = [], xi = [], v = [];
    for (let s = 0; s < this.S; s++) for (let c = 0; c < this.P.Nc; c++) {
      if (!mask[s][c]) continue;
      let [gr, gi] = cmul(this.Hr[c], this.Hi[c], this.Cr[s][c], this.Ci[s][c]);
      let g2 = gr * gr + gi * gi; if (Math.sqrt(g2) <= 1e-12) { gr = 1e-12; gi = 0; g2 = 1e-24; }
      xr.push((this.Yr[s][c] * gr + this.Yi[s][c] * gi) / g2); xi.push((this.Yi[s][c] * gr - this.Yr[s][c] * gi) / g2);
      v.push(this.sig2[c] * this.eta[s] / g2);
    }
    return { xr: Float64Array.from(xr), xi: Float64Array.from(xi), v: Float64Array.from(v) };
  }
  snrDb() { return Array.from(this.sig2, (s2, c) => 10 * Math.log10((this.Hr[c] ** 2 + this.Hi[c] ** 2) / s2)); }
}
function dataMask(P, S, first = 0) {
  return Array.from({ length: S }, (_, s) => { const m = new Uint8Array(P.Nc); if (s >= first) { const pm = P.pilotMask(s); for (let c = 0; c < P.Nc; c++) m[c] = pm[c] ? 0 : 1; } return m; });
}
const clamp30 = v => (Number.isNaN(v) ? 0 : v > 30 ? 30 : v < -30 ? -30 : v);
function readHeader(y, P, t0) {
  const H = frameDims(P.pid, 1, 0, 0).H, dm = new Demod(y, P, t0, H);
  const { xr, xi, v } = dm.equalize(dataMask(P, H));
  const llr = qamLlr(xr, xi, v, 1).subarray(0, HDR_N), hs = hdrScrambler();
  for (let i = 0; i < HDR_N; i++) llr[i] = clamp30(llr[i]) * (1 - 2 * hs[i]);
  const r = ldpcCode(HDR_N, HDR_K, 5).decode(llr);
  if (!r.ok) return null;
  const hdr = hdrUnpack(r.hard.subarray(0, HDR_K));
  if (!hdr || hdr.pid !== P.pid) return null;
  hdr.cw = r.hard;
  return hdr;
}
function sync(y, P, t0, nc, S) {
  const N = P.N, tPost = t0 + 2 * N + S * P.Ns + P.cp, D = tPost - t0, span = Math.floor(500e-6 * D) + 6;
  const lo = Math.floor(tPost) - span, hi = Math.floor(tPost) + span;
  let rho = 1;
  if (lo >= 0 && hi < nc.length) {
    let j = 0, bv = -1; for (let i = lo; i <= hi; i++) if (Math.abs(nc[i]) > bv) { bv = Math.abs(nc[i]); j = i; }
    if (bv > 0.25) { rho = preciseRho(y, P, t0, parabolic(nc, j), D); if (Math.abs(rho - 1) > 600e-6) rho = 1; }
  }
  const margin = 4 * N, cnt = Math.ceil(tPost + N + 2 * margin - t0) + N;
  if (rho === 1 && S >= 8) {
    const r1 = driftFromPilots(y, P, t0, S);
    if (r1 !== null && Math.abs(r1 - 1) > 2e-6) {
      const r2 = driftFromPilots(fracResample(y, t0 - margin * r1, r1, cnt), P, margin, S);
      rho = r1 * (r2 !== null && Math.abs(r2 - 1) < 50e-6 ? r2 : 1);
    }
  }
  if (Math.abs(rho - 1) > 1e-6) return { y: fracResample(y, t0 - margin * rho, rho, cnt), t0: margin, rho };
  return { y, t0, rho };
}
function missingTail(y, P, t0, S) {
  let n = 0;
  for (let s = 0; s < S; s++) if (t0 + 2 * P.N + s * P.Ns + P.cp - P.backoff + P.N > y.length + 0.5) n++;
  return { n, secs: Math.max(0, (t0 + 2 * P.N + S * P.Ns - y.length) / P.fs) };
}
const truncMsg = secs => `Die Aufnahme endet mitten im Rahmen (es fehlen ≈ ${Math.max(secs, 0.05).toFixed(1)} s)`;
function frameDemod(y, P, t0, hdr, dims, tag) {
  const H = dims.H, dm = new Demod(y, P, t0, dims.S), hs = hdrScrambler();
  let hpos = 0;
  for (let s = 0; s < H; s++) {
    const pm = P.pilotMask(s), dc = []; for (let c = 0; c < P.Nc; c++) if (!pm[c]) dc.push(c);
    const take = Math.min(dc.length, HDR_N - hpos), fill = prbsBits(cat(tag, utf8("/hfill"), Uint8Array.of(s)), dc.length - take);
    for (let j = 0; j < dc.length; j++) { dm.refR[s][dc[j]] = 1 - 2 * (j < take ? (hdr.cw[hpos + j] ^ hs[hpos + j]) : fill[j - take]); dm.refI[s][dc[j]] = 0; dm.rel[s][dc[j]] = 1; }
    hpos += take;
  }
  dm.estimate();
  return dm;
}
function decodePayload(dm, P, hdr, dims, tag) {
  const { b, ri } = hdr, { k, ncw, H, S } = dims, code = ldpcCode(LDPC_N, k), nbits = ncw * LDPC_N;
  const perm = interleaver(tag, nbits), scr = prbsBits(cat(tag, utf8("/scr")), nbits);
  const padBits = prbsBits(cat(tag, utf8("/pad")), dims.nq * b - nbits);
  const dmask = dataMask(P, S, H);
  let ndata = 0; for (const r of dmask) for (const v of r) ndata += v;
  const tailN = ndata - dims.nq;
  const [tR, tI] = tailN ? qamMap(prbsBits(cat(tag, utf8("/tail")), tailN * b), b) : [new Float64Array(0), new Float64Array(0)];
  let lastOk = 0;
  for (let it = 0; it < 3; it++) {
    const { xr, xi, v } = dm.equalize(dmask);
    if (it === 0) {                                   // (1.4) Konstellation für die Anzeige: bis 400 entzerrte Punkte
      const n = Math.min(400, dims.nq), step = Math.max(1, Math.floor(dims.nq / n)), pts = new Float32Array(2 * n);
      for (let i = 0; i < n; i++) { pts[2 * i] = xr[i * step]; pts[2 * i + 1] = xi[i * step]; }
      LAST_CONST.seq++; LAST_CONST.b = b; LAST_CONST.pts = pts;
    }
    const L = qamLlr(xr, xi, v, b, dims.nq);
    const cwl = new Float64Array(nbits);
    for (let i = 0; i < nbits; i++) cwl[perm[i]] = clamp30(L[i]) * (1 - 2 * scr[i]);
    const hard = new Uint8Array(nbits), post = new Float64Array(nbits); let allOk = true; lastOk = 0;
    for (let w = 0; w < ncw; w++) {
      const seg = cwl.subarray(w * LDPC_N, (w + 1) * LDPC_N);
      for (let j = 0; j < k; j++) if (w * k + j >= dims.Lb) seg[j] = 30;
      for (let j = 0; j < LDPC_N; j++) seg[j] = clamp30(seg[j]);
      const r = code.decode(seg);
      hard.set(r.hard, w * LDPC_N); post.set(r.post, w * LDPC_N);
      if (r.ok) lastOk++; else allOk = false;
    }
    if (allOk) {
      const bits = new Uint8Array(dims.Lb);
      for (let w = 0, p = 0; w < ncw && p < dims.Lb; w++) for (let j = 0; j < k && p < dims.Lb; j++) bits[p++] = hard[w * LDPC_N + j];
      const by = new Uint8Array(dims.Lb / 8);
      for (let i = 0; i < dims.Lb; i++) by[i >> 3] |= bits[i] << (7 - (i & 7));
      const data = by.slice(0, -4), c = crc32(data);
      if (((by[by.length - 4] << 24 | by[by.length - 3] << 16 | by[by.length - 2] << 8 | by[by.length - 1]) >>> 0) !== c)
        throw new OFDMError("CRC-32 der Nutzdaten falsch");
      let corrected = 0; for (let i = 0; i < nbits; i++) if ((cwl[i] < 0) !== (hard[i] === 1)) corrected++;
      return { data, passes: it + 1, corrected };
    }
    // entscheidungsgestützt nachschätzen
    const qb = new Uint8Array(dims.nq * b), qrel = new Uint8Array(dims.nq);
    for (let i = 0; i < nbits; i++) { const j = perm[i]; qb[i] = (post[j] < 0 ? 1 : 0) ^ scr[i]; }
    qb.set(padBits, nbits);
    for (let q = 0; q < dims.nq; q++) { let ok = 1; for (let j = 0; j < b; j++) { const i = q * b + j; if (i < nbits && !(Math.abs(post[perm[i]]) > 6)) { ok = 0; break; } } qrel[q] = ok; }
    const [mr, mi] = qamMap(qb, b);
    let qi = 0;
    for (let s = 0; s < S; s++) for (let c = 0; c < P.Nc; c++) {
      if (!dmask[s][c]) continue;
      if (qi < dims.nq) { dm.refR[s][c] = mr[qi]; dm.refI[s][c] = mi[qi]; dm.rel[s][c] = qrel[qi]; }
      else { dm.refR[s][c] = tR[qi - dims.nq]; dm.refI[s][c] = tI[qi - dims.nq]; dm.rel[s][c] = 1; }
      qi++;
    }
    dm.estimate();
  }
  throw new OFDMError(`LDPC: ${ncw - lastOk} von ${ncw} Codewörtern nicht korrigierbar – Signal zu schwach/gestört`);
}
function streams(x, fsIn) {
  let m = 0; for (const v of x) m += v; m = x.length ? m / x.length : 0;
  const x0 = Float64Array.from(x, v => v - m), out = new Map();
  for (const pid of PIDS) {
    const P = ofdmProfile(pid);
    if (fsIn < 2 * (P.fHi + 100)) continue;
    if (!out.has(P.fs)) out.set(P.fs, bandFilter(resampleFft(x0, fsIn, P.fs), P.fs, 150, P.fs / 2 - 150, 80));
  }
  return out;
}
function candidates(st, maxc = 4000, thr = 0.35) {
  const cands = [];
  for (const pid of PIDS) {
    const P = ofdmProfile(pid);
    if (!st.has(P.fs)) continue;
    const { found, nc } = findPreambles(st.get(P.fs), P, thr, maxc);
    for (const [met, i] of found) cands.push({ t: i / P.fs, met, pid, i, nc });
  }
  cands.sort((a, b) => a.t - b.t || b.met - a.met);
  return cands;
}
function rxAll(x, fsIn, firstOnly) {
  const st = streams(x, fsIn), cands = candidates(st), frames = [], errs = [], busy = [];
  for (const cd of cands) {
    if (busy.some(([a, e]) => a - 0.01 <= cd.t && cd.t < e)) continue;
    const P = ofdmProfile(cd.pid), y = st.get(P.fs), t0 = parabolic(cd.nc, cd.i);
    const hdr = readHeader(y, P, t0);
    if (!hdr) continue;
    if (hdr.length > OFDM_MAX_PAYLOAD) { errs.push(new OFDMError("Kopf meldet eine unzulässige Länge")); continue; }
    const dims = frameDims(cd.pid, hdr.b, hdr.ri, hdr.length), tag = tagOf(cd.pid, hdr.b, hdr.ri, dims.ncw);
    const tEnd = cd.t + (2 * P.N + dims.S * P.Ns + P.cp + P.N) / P.fs;
    let res;
    try {
      const mt = missingTail(y, P, t0, dims.S);
      if (mt.n > Math.max(2, Math.floor(dims.D / 4))) throw new OFDMError(truncMsg(mt.secs));
      const sy = sync(y, P, t0, cd.nc, dims.S);
      const dm = frameDemod(sy.y, P, sy.t0, hdr, dims, tag);
      const d = decodePayload(dm, P, hdr, dims, tag);
      const snr = dm.snrDb(), sorted = snr.slice().sort((a, b) => a - b);
      const med = sorted.length % 2 ? sorted[sorted.length >> 1] : (sorted[sorted.length / 2 - 1] + sorted[sorted.length / 2]) / 2;
      res = { payload: d.data, ptype: hdr.ptype, pid: cd.pid, b: hdr.b, ri: hdr.ri, tidx: hdr.tidx, passes: d.passes, corrected: d.corrected,
        snr_db: med, snr_carriers: snr, sco_ppm: (sy.rho - 1) * 1e6, metric: cd.met, symbols: dims.S, t_start: cd.t, t_end: tEnd };
    } catch (e) { if (e instanceof OFDMError) { errs.push(e); continue; } throw e; }
    frames.push(res); busy.push([cd.t, tEnd]);
    if (firstOnly) break;
  }
  return { frames, errs };
}
export function ofdmRx(x, fsIn) {
  const { frames, errs } = rxAll(x, fsIn, true);
  if (frames.length) return frames[0];
  if (errs.length) throw new OFDMError("OFDM-Rahmen erkannt, aber nicht decodierbar: " + errs[errs.length - 1].message);
  throw new OFDMNotFound("Kein OFDM-Rahmen gefunden.");
}
export const ofdmRxAll = (x, fsIn) => rxAll(x, fsIn, false);
/** Nur Köpfe (für den Live-Empfang): [{t_start, t_end, pid, hdr}] */
export function ofdmScan(x, fsIn) {
  const st = streams(x, fsIn), out = [];
  for (const cd of candidates(st)) {
    if (out.some(o => o.t_start - 0.01 <= cd.t && cd.t < o.t_end)) continue;
    const P = ofdmProfile(cd.pid), y = st.get(P.fs), hdr = readHeader(y, P, parabolic(cd.nc, cd.i));
    if (!hdr || hdr.length > OFDM_MAX_PAYLOAD) continue;
    const dims = frameDims(cd.pid, hdr.b, hdr.ri, hdr.length);
    out.push({ t_start: cd.t, t_end: cd.t + (2 * P.N + dims.S * P.Ns + P.cp + P.N) / P.fs, pid: cd.pid, hdr });
  }
  return out;
}
export { frameBody as _frameBody, decodePayload as _decodePayload, leadTone as _leadTone, Demod as _Demod, readHeader as _readHeader, sync as _sync, frameDemod as _frameDemod, streams as _streams, candidates as _candidates, parabolic as _parabolic, missingTail as _missingTail, frameSymbols as _frameSymbols, dataMask as _dataMask };
