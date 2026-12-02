// Fountain-Code (GF(256)) und Funk-Sitzungen wie tropfen/audio/fountain.py + session.py
import { shake256, cat, utf8, randomBytes, hex } from "../core.js";
import { LDPC_N, OFDM_RATES, PTYPE_FOUNTAIN, ofdmFrameSeconds, ofdmTxFrames } from "./ofdm.js";

export const MAX_SESSION_BYTES = 4 << 20, MAX_FOUNTAIN_K = 512;
const EXP = new Uint8Array(512), LOG = new Uint8Array(256);
(() => { let x = 1; for (let i = 0; i < 255; i++) { EXP[i] = x; LOG[x] = i; x <<= 1; if (x & 0x100) x ^= 0x11D; } for (let i = 255; i < 510; i++) EXP[i] = EXP[i - 255]; })();
const gmul = (a, b) => (a && b ? EXP[(LOG[a] + LOG[b]) % 255] : 0);
const ginv = a => EXP[(255 - LOG[a]) % 255];
function mulRow(c, src) { const o = new Uint8Array(src.length); if (!c) return o; const lc = LOG[c]; for (let i = 0; i < src.length; i++) { const v = src[i]; o[i] = v ? EXP[(lc + LOG[v]) % 255] : 0; } return o; }
const u32be = v => Uint8Array.of(v >>> 24, (v >>> 16) & 255, (v >>> 8) & 255, v & 255);
export function repairCoeffs(sid, esi, K) {
  const c = shake256(cat(utf8("Tropfen/fountain/v1|"), sid, u32be(esi)), K);
  if (!c.some(v => v)) c[esi % K] = 1;
  return c;
}
export function encodeSymbol(source, sid, esi) {
  const K = source.length;
  if (esi < K) return source[esi];
  const c = repairCoeffs(sid, esi, K), acc = new Uint8Array(source[0].length);
  for (let j = 0; j < K; j++) if (c[j]) { const r = mulRow(c[j], source[j]); for (let i = 0; i < acc.length; i++) acc[i] ^= r[i]; }
  return acc;
}
function solve(A, B) {
  const r = A.length, m = A[0].length, M = A.map((row, i) => { const o = new Uint8Array(m + B[i].length); o.set(row); o.set(B[i], m); return o; });
  let row = 0;
  for (let col = 0; col < m; col++) {
    let p = -1; for (let i = row; i < r; i++) if (M[i][col]) { p = i; break; }
    if (p < 0) return null;
    if (p !== row) [M[row], M[p]] = [M[p], M[row]];
    M[row] = mulRow(ginv(M[row][col]), M[row]);
    for (let i = 0; i < r; i++) if (i !== row && M[i][col]) { const t = mulRow(M[i][col], M[row]); for (let k = 0; k < t.length; k++) M[i][k] ^= t[k]; }
    row++;
  }
  return M.slice(0, m).map(x => x.slice(m));
}
export class FountainDecoder {
  constructor(K, T, sid) { this.K = K; this.T = T; this.sid = sid; this.src = new Map(); this.rep = new Map(); this.result = null; }
  get have() { return this.src.size + this.rep.size; }
  missing() { return this.result ? 0 : this.have < this.K ? this.K - this.have : 1; }
  add(esi, data) {
    if (this.result) return true;
    if (data.length !== this.T) throw new Error("Fountain: Paketlänge passt nicht zur Sitzung");
    (esi < this.K ? this.src : this.rep).set(esi, data);
    return this._try();
  }
  _try() {
    const { K, T } = this;
    if (this.src.size === K) { this.result = cat(...Array.from({ length: K }, (_, i) => this.src.get(i))); return true; }
    if (this.have < K) return false;
    const miss = []; for (let i = 0; i < K; i++) if (!this.src.has(i)) miss.push(i);
    const reps = [...this.rep.keys()].sort((a, b) => a - b), A = [], B = [];
    for (const esi of reps) {
      const c = repairCoeffs(this.sid, esi, K), acc = Uint8Array.from(this.rep.get(esi));
      for (const [j, v] of this.src) if (c[j]) { const t = mulRow(c[j], v); for (let i = 0; i < T; i++) acc[i] ^= t[i]; }
      B.push(acc); A.push(Uint8Array.from(miss, j => c[j]));
    }
    const X = solve(A, B);
    if (!X) return false;
    const out = new Map(this.src); miss.forEach((j, k) => out.set(j, X[k]));
    this.result = cat(...Array.from({ length: K }, (_, i) => out.get(i)));
    return true;
  }
}
// ---------- Sitzungen ----------
export const ITYPE_RAW = 1, ITYPE_TEXT = 2, ITYPE_BUNDLE = 3, ITYPE_FILE = 8;
export const ITYPE_NAMES = { 1: "Stufe-2/3-Nachricht", 2: "Stufe-1-Text", 3: "Schlüsselbund", 8: "Datei" };
export const SESSION_HEAD = 24;
export function packPacket(itype, sid, total, K, T, esi, data) {
  const h = new Uint8Array(SESSION_HEAD), dv = new DataView(h.buffer);
  h[0] = 0x54; h[1] = 0x46; h[2] = 1; h[3] = itype; h.set(sid, 4); dv.setUint32(12, total); dv.setUint16(16, K);
  h[18] = T >>> 16; h[19] = (T >>> 8) & 255; h[20] = T & 255; h[21] = esi >>> 16; h[22] = (esi >>> 8) & 255; h[23] = esi & 255;
  return cat(h, data);
}
export function unpackPacket(p) {
  if (p.length < SESSION_HEAD || p[0] !== 0x54 || p[1] !== 0x46 || p[2] !== 1) throw new Error("Sitzungspaket: unbekanntes Format");
  const dv = new DataView(p.buffer, p.byteOffset, p.byteLength);
  const itype = p[3], sid = p.slice(4, 12), total = dv.getUint32(12), K = dv.getUint16(16);
  const T = (p[18] << 16) | (p[19] << 8) | p[20], esi = (p[21] << 16) | (p[22] << 8) | p[23];
  if (!(itype in ITYPE_NAMES) || K < 1 || K > MAX_FOUNTAIN_K || T < 1 || p.length !== SESSION_HEAD + T) throw new Error("Sitzungspaket: ungültige Kopfdaten");
  if (total > K * T || total > MAX_SESSION_BYTES || ((K - 1) * T >= Math.max(total, 1) && K > 1)) throw new Error("Sitzungspaket: Längenangaben widersprüchlich");
  return { itype, sid, total, K, T, esi, data: p.slice(SESSION_HEAD) };
}
export function frameCapacity(pid, b, ri, frameS) {
  const [n, d] = OFDM_RATES[ri], k = Math.floor(LDPC_N * n / d);
  const perCw = ofdmFrameSeconds(pid, b, ri, Math.floor(k * 3 / 8)) - ofdmFrameSeconds(pid, b, ri, Math.floor(k * 2 / 8));
  const ncw = Math.max(1, Math.round(Math.max(frameS - 0.25, 0.5) / Math.max(perCw, 1e-3)));
  return Math.floor(ncw * k / 8) - 4 - SESSION_HEAD;
}
export class OutSession {
  constructor(payload, itype, pid, b, ri, frameS = 12, spitze = "leistung") {
    if (!payload.length) throw new Error("Sitzung: leere Nutzlast");
    if (payload.length > MAX_SESSION_BYTES) throw new Error("Sitzung: zu groß");
    Object.assign(this, { payload, itype, pid, b, ri, spitze });
    let K = Math.max(1, Math.ceil(payload.length / frameCapacity(pid, b, ri, frameS)));
    if (K > MAX_FOUNTAIN_K) K = MAX_FOUNTAIN_K;
    const T = Math.ceil(payload.length / K);
    this.K = K; this.T = T; this.sid = randomBytes(8);
    const buf = new Uint8Array(K * T); buf.set(payload);
    this.source = Array.from({ length: K }, (_, i) => buf.subarray(i * T, (i + 1) * T));
    this.nextEsi = K;
  }
  packet(esi) { return packPacket(this.itype, this.sid, this.payload.length, this.K, this.T, esi, encodeSymbol(this.source, this.sid, esi)); }
  firstBatch(extraPct) {
    const n = extraPct <= 0 ? 0 : Math.max(1, Math.ceil(this.K * extraPct / 100));
    return [...Array.from({ length: this.K }, (_, i) => i), ...this.more(n)];
  }
  more(n) { const o = []; for (let i = 0; i < Math.max(0, n); i++) o.push(this.nextEsi + i); this.nextEsi += Math.max(0, n); return o; }
  frameSeconds() { return ofdmFrameSeconds(this.pid, this.b, this.ri, SESSION_HEAD + this.T); }
  signals(esis, fsOut, leadS, levelDb, maxWavS = 0, firstLeadS = null, firstExtraS = 0) {
    const per = this.frameSeconds();
    let nFirst, nPer;
    if (maxWavS > 0) {
      const lead0 = firstLeadS == null ? leadS : firstLeadS;
      nFirst = Math.max(1, Math.floor((maxWavS - lead0 - firstExtraS - 0.15) / per)); nPer = Math.max(1, Math.floor((maxWavS - leadS - 0.15) / per));
    } else nFirst = nPer = Math.max(1, esis.length);
    const groups = [esis.slice(0, nFirst)];
    for (let i = nFirst; i < esis.length; i += nPer) groups.push(esis.slice(i, i + nPer));
    return groups.map((g, gi) => ofdmTxFrames(g.map(e => [this.packet(e), PTYPE_FOUNTAIN]), this.pid, this.b, this.ri, fsOut,
      gi === 0 && firstLeadS != null ? firstLeadS : leadS, levelDb, null, this.spitze));
  }
}
export class SessionCollector {
  constructor() { this.sessions = new Map(); }
  add(packet) {
    const p = unpackPacket(packet), key = hex(p.sid);
    let st = this.sessions.get(key);
    if (!st) { st = { dec: new FountainDecoder(p.K, p.T, p.sid), itype: p.itype, total: p.total, K: p.K, T: p.T, sid: p.sid }; this.sessions.set(key, st); }
    else if (st.K !== p.K || st.T !== p.T || st.total !== p.total || st.itype !== p.itype) throw new Error("Sitzungspaket widerspricht früheren Paketen derselben Sitzung");
    return [st.dec.add(p.esi, p.data), st];
  }
  payload(st) { return st.dec.result.slice(0, st.total); }
  missingText(st) { return `Sitzung ${hex(st.sid).slice(0, 8)} (${ITYPE_NAMES[st.itype] || "?"}): ${st.dec.have} von ${st.K} nötigen Paketen – es fehlen noch ${st.dec.missing()}.`; }
}
