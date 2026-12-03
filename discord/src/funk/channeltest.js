// Kanaltest, Steuerrahmen, Transinformation (MIESM) und Empfehlung wie tropfen/audio/channeltest.py
import pako from "pako";
import { shake256, utf8 } from "../core.js";
import {
  LDPC_N, OFDM_MODS, OFDM_PEAK, OFDM_PROFILE_DEFS, OFDM_RATES, PTYPE_CTRL, PTYPE_TEST, OFDMError, ofdmNetBps, ofdmProfile,
  resampleFft, ofdmTx, _frameSymbols, _streams, _candidates, _parabolic, _readHeader, _sync, _frameDemod, _missingTail, _dataMask,
  _decodePayload as decodePayloadFor, _frameBody as frameBodyFor, _leadTone as leadToneFor,
} from "./ofdm.js";

export const TEST_LEVELS_DB = [0, -6, -12];
export const TEST_PLAN = [...[0, 1, 2].flatMap(pid => TEST_LEVELS_DB.map(l => [pid, l])), [0, 0]];
const TEST_NCW = { 0: 2, 1: 2, 2: 4 }, TEST_CLIP = 3.6, FLUCT_CAP_DB = 33;
export const MAX_CTRL_BYTES = 8 << 10;
const TP = new Map();
export function testPayload(pid) {
  if (!TP.has(pid)) TP.set(pid, shake256(utf8(`Tropfen/OFDM/Kanaltest/v1|${pid}`), TEST_NCW[pid] * (LDPC_N / 2 / 8) - 4));
  return TP.get(pid);
}
const concat = parts => { let n = 0; for (const p of parts) n += p.length; const o = new Float64Array(n); let i = 0; for (const p of parts) { o.set(p, i); i += p.length; } return o; };
const rms = x => { let e = 0; for (const v of x) e += v * v; return Math.sqrt(e / (x.length || 1)); };

export function ofdmTestTx(fsOut = 48000, leadS = 0.5, report = null, tids = null, levelDb = 0) {
  const segs = [];
  if (report) segs.push(ctrlSignal(report, fsOut));
  TEST_PLAN.forEach(([pid, lvl], i) => {
    if (tids && !tids.includes(i)) return;
    const P = ofdmProfile(pid);
    const { Xr, Xi } = _frameSymbols(P, testPayload(pid), PTYPE_TEST, 2, 0, i);
    const y = resampleFft(frameBodyFor(P, Xr, Xi, TEST_CLIP), P.fs, fsOut);
    let mx = 0; for (const v of y) mx = Math.max(mx, Math.abs(v));
    const g = OFDM_PEAK * 10 ** (lvl / 20) / (mx || 1);
    segs.push(y.map(v => v * g));
  });
  const P0 = ofdmProfile(0);
  const lead = leadToneFor(fsOut, Math.floor((P0.klo + P0.khi) / 2) * P0.df, rms(segs[segs.length - 1]), leadS);
  const sil = new Float64Array(Math.floor(0.05 * fsOut));
  const x = concat([sil, lead, ...segs, new Float64Array(Math.floor(0.03 * fsOut)), sil]);
  const g = 10 ** (levelDb / 20);
  if (g !== 1) for (let i = 0; i < x.length; i++) x[i] *= g;
  return x;
}

// ---------- Steuerrahmen ----------
const CTRL_MAGIC = Uint8Array.of(0x54, 0x43, 0x01);
export const CTRL_TYPES = ["bericht", "ruf", "daten", "nachschub", "ok"];
export function makeCtrl(obj) {
  if (!CTRL_TYPES.includes(obj.typ)) throw new Error("Steuerrahmen: unbekannter Typ");
  const z = pako.deflate(utf8(JSON.stringify(obj)), { level: 9 });
  const raw = new Uint8Array(3 + z.length); raw.set(CTRL_MAGIC); raw.set(z, 3);
  if (raw.length > MAX_CTRL_BYTES) throw new Error("Steuerrahmen zu groß");
  return raw;
}
export function inflateLimited(b, limit) {
  let out;
  try { out = pako.inflate(b); } catch { throw new Error("unlesbar"); }
  if (!out || out.length > limit) throw new Error("zu groß");
  return out;
}
export function parseCtrl(p) {
  if (p.length > MAX_CTRL_BYTES || p[0] !== 0x54 || p[1] !== 0x43 || p[2] !== 1) throw new Error("kein Steuerrahmen");
  let obj;
  try { obj = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(inflateLimited(p.subarray(3), 64 << 10))); }
  catch { throw new Error("Steuerrahmen unlesbar"); }
  if (!obj || typeof obj !== "object" || Array.isArray(obj) || !CTRL_TYPES.includes(obj.typ)) throw new Error("Steuerrahmen: unbekannter Typ");
  return obj;
}
export const ctrlSignal = (obj, fsOut, leadS = 0, levelDb = 0) => ofdmTx(makeCtrl(obj), PTYPE_CTRL, 0, 2, 0, fsOut, leadS, levelDb);

export function reportFrom(meas, rec) {
  const b = rec.best, r2 = v => Math.round(v * 100) / 100;
  return { typ: "bericht", v: 1, margin: rec.margin, fluct: r2(rec.fluct || 0),
    empf: b == null ? null : { pid: b.pid, b: b.b, ri: b.ri, level_db: b.level_db, kbps: r2(b.kbps), reserve: r2(b.reserve), spitze: b.spitze || "leistung" },
    zeilen: rec.rows.map(r => [r.pid, r.level_db, Math.round(r.snr_db * 10) / 10, r.b, r.ri, r2(r.kbps)]) };
}
export function reportRec(rep) {
  const e = rep && rep.empf;
  if (!e || typeof e !== "object") return null;
  const num = v => (typeof v === "number" && Number.isFinite(v) ? v : NaN);
  const out = { pid: Math.trunc(num(e.pid)), b: Math.trunc(num(e.b)), ri: Math.trunc(num(e.ri)), level_db: num(e.level_db),
    kbps: e.kbps == null ? 0 : num(e.kbps), reserve: e.reserve == null ? 0 : num(e.reserve), spitze: e.spitze === "sauber" ? "sauber" : "leistung" };
  if ([out.pid, out.b, out.ri, out.level_db, out.kbps, out.reserve].some(Number.isNaN)) return null;
  if (!(out.pid in OFDM_PROFILE_DEFS) || !OFDM_MODS.includes(out.b) || !(out.ri >= 0 && out.ri < OFDM_RATES.length) || !(out.level_db >= -40 && out.level_db <= 0)) return null;
  return out;
}

// ---------- Messung ----------
function polyfit2(xs, ys) { // unbewichtet, Grad 2 -> [a, b, c] für a x² + b x + c
  const S = Array.from({ length: 5 }, (_, k) => xs.reduce((s, x) => s + x ** k, 0)), T = [0, 1, 2].map(k => xs.reduce((s, x, i) => s + x ** k * ys[i], 0));
  const M = [[S[4], S[3], S[2]], [S[3], S[2], S[1]], [S[2], S[1], S[0]]], R = [T[2], T[1], T[0]];
  return gauss3(M, R);
}
function gauss3(M, R) {
  const A = M.map((r, i) => [...r, R[i]]);
  for (let c = 0; c < 3; c++) {
    let p = c; for (let r = c + 1; r < 3; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
    [A[c], A[p]] = [A[p], A[c]];
    if (Math.abs(A[c][c]) < 1e-300) return [0, 0, 0];
    for (let r = 0; r < 3; r++) if (r !== c) { const f = A[r][c] / A[c][c]; for (let k = c; k < 4; k++) A[r][k] -= f * A[c][k]; }
  }
  return [A[0][3] / A[0][0], A[1][3] / A[1][1], A[2][3] / A[2][2]];
}
const median = a => { const s = Array.from(a).sort((x, y) => x - y), n = s.length; return n ? (n % 2 ? s[n >> 1] : (s[n / 2 - 1] + s[n / 2]) / 2) : NaN; };
const std = a => { const m = a.reduce((s, v) => s + v, 0) / a.length; return Math.sqrt(a.reduce((s, v) => s + (v - m) ** 2, 0) / a.length); };

function measureTestFrame(y, P, t0, nc, hdr) {
  const { Xr, Xi, dims, tag } = _frameSymbols(P, testPayload(P.pid), PTYPE_TEST, 2, 0, hdr.tidx);
  if (_missingTail(y, P, t0, dims.S).n) throw new OFDMError("Aufnahme abgeschnitten");
  const sy = _sync(y, P, t0, nc, dims.S);
  const dm = _frameDemod(sy.y, P, sy.t0, hdr, dims, tag);
  const { H, S } = dims, Nc = P.Nc, dmask = _dataMask(P, S, H);
  const G = (s, c) => { const hr = dm.Hr[c], hi = dm.Hi[c], cr = dm.Cr[s][c], ci = dm.Ci[s][c]; return [hr * cr - hi * ci, hr * ci + hi * cr]; };
  const err = [];
  const sum = new Float64Array(Nc), cnt = new Float64Array(Nc);
  for (let s = H; s < S; s++) {
    const row = new Float64Array(Nc).fill(NaN);
    for (let c = 0; c < Nc; c++) {
      if (!dmask[s][c]) continue;
      const [gr, gi] = G(s, c), pr = gr * Xr[s][c] - gi * Xi[s][c], pi = gr * Xi[s][c] + gi * Xr[s][c];
      const e = (dm.Yr[s][c] - pr) ** 2 + (dm.Yi[s][c] - pi) ** 2; row[c] = e; sum[c] += e; cnt[c]++;
    }
    err.push(row);
  }
  let sig2 = Array.from(sum, (v, c) => v / cnt[c]);
  const pad = Array.from({ length: Nc + 6 }, (_, i) => sig2[Math.min(Nc - 1, Math.max(0, i - 3))]);
  let mH = 0; for (let c = 0; c < Nc; c++) mH += dm.Hr[c] ** 2 + dm.Hi[c] ** 2; mH /= Nc;
  sig2 = sig2.map((_, c) => Math.max(pad.slice(c, c + 7).reduce((a, b) => a + b, 0) / 7, 1e-12 * mH));
  let eta = err.map(row => { let t = 0, n = 0; for (let c = 0; c < Nc; c++) if (!Number.isNaN(row[c])) { t += row[c] / sig2[c]; n++; } return t / n; });
  const me = eta.reduce((a, b) => a + b, 0) / eta.length; eta = eta.map(v => v / me);
  const snr = [];
  for (let s = H; s < S; s++) {
    const row = new Float64Array(Nc);
    for (let c = 0; c < Nc; c++) { const [gr, gi] = G(s, c); row[c] = (gr * gr + gi * gi) / (sig2[c] * eta[s - H]); }
    snr.push(row);
  }
  if (snr.some(r => r.some(v => !Number.isFinite(v)))) throw new OFDMError("Messung unbrauchbar");
  const ps = snr.map(r => Math.min(10 * Math.log10(r.reduce((a, b) => a + b, 0) / Nc), FLUCT_CAP_DB));
  const xs = ps.map((_, i) => ps.length > 1 ? -1 + 2 * i / (ps.length - 1) : 0);
  let trend;
  if (ps.length >= 8) { const [a, b, c] = polyfit2(xs, ps); trend = xs.map(x => a * x * x + b * x + c); }
  else trend = ps.map(() => median(ps));
  const dip = (Math.max(...trend) - Math.min(...trend)) / 2 - 2 * std(ps.map((v, i) => v - trend[i])) * Math.sqrt(3 / Math.max(ps.length, 1));
  const flat = []; for (const r of snr) for (const v of r) flat.push(v);
  const out = { pid: P.pid, level_db: TEST_PLAN[hdr.tidx][1], tidx: hdr.tidx, snr, snr_db: 10 * Math.log10(median(flat)), sco_ppm: (sy.rho - 1) * 1e6,
    clicks: eta.filter(v => v > 3).length / eta.length, decoded: true, sym_db: ps, dip: Math.max(0, dip) };
  try { decodePayloadFor(dm, P, hdr, dims, tag); } catch (e) { if (e instanceof OFDMError) out.decoded = false; else throw e; }
  return out;
}
export function ofdmTestRx(x, fsIn) {
  if (!x.length) throw new Error("Aufnahme ist leer.");
  let cl = 0; for (let i = 1; i < x.length; i++) if (Math.abs(x[i]) >= 0.98 && x[i] === x[i - 1]) cl++;
  const st = _streams(x, fsIn), res = {};
  for (const cd of _candidates(st, 8, 0.3)) {
    const P = ofdmProfile(cd.pid), y = st.get(P.fs), t0 = _parabolic(cd.nc, cd.i), hdr = _readHeader(y, P, t0);
    if (!hdr || hdr.ptype !== PTYPE_TEST || hdr.tidx >= TEST_PLAN.length || TEST_PLAN[hdr.tidx][0] !== cd.pid || hdr.b !== 2 || hdr.ri !== 0
        || hdr.length !== testPayload(cd.pid).length || hdr.tidx in res) continue;
    try { res[hdr.tidx] = measureTestFrame(y, P, t0, cd.nc, hdr); } catch (e) { if (!(e instanceof OFDMError) && !(e instanceof RangeError)) throw e; }
  }
  if (!Object.keys(res).length) throw new Error("In der Aufnahme wurde kein Kanaltest-Rahmen gefunden.");
  return { frames: res, clipped: x.length > 1 ? cl / (x.length - 1) : 0, fs: fsIn };
}

// ---------- Transinformation ----------
function hermgauss(n) {
  // Golub-Welsch: Jacobi-Matrix (Hermite, Gewicht e^{-x²}), symmetrisches QL mit Eigenvektoren
  const d = new Float64Array(n), e = new Float64Array(n), z = Array.from({ length: n }, (_, i) => Float64Array.from({ length: n }, (_, j) => (i === j ? 1 : 0)));
  for (let i = 1; i < n; i++) e[i - 1] = Math.sqrt(i / 2);
  for (let l = 0; l < n; l++) {
    let iter = 0, m;
    do {
      for (m = l; m < n - 1; m++) { const dd = Math.abs(d[m]) + Math.abs(d[m + 1]); if (Math.abs(e[m]) <= 1e-15 * dd) break; }
      if (m !== l) {
        if (iter++ > 60) break;
        let g = (d[l + 1] - d[l]) / (2 * e[l]), r = Math.hypot(g, 1);
        g = d[m] - d[l] + e[l] / (g + (g >= 0 ? Math.abs(r) : -Math.abs(r)));
        let s = 1, c = 1, p = 0, i;
        for (i = m - 1; i >= l; i--) {
          let f = s * e[i]; const b = c * e[i];
          e[i + 1] = r = Math.hypot(f, g);
          if (r === 0) { d[i + 1] -= p; e[m] = 0; break; }
          s = f / r; c = g / r; g = d[i + 1] - p; r = (d[i] - g) * s + 2 * c * b; d[i + 1] = g + (p = s * r); g = c * r - b;
          for (let k = 0; k < n; k++) { f = z[k][i + 1]; z[k][i + 1] = s * z[k][i] + c * f; z[k][i] = c * z[k][i] - s * f; }
        }
        if (r === 0 && i >= l) continue;
        d[l] -= p; e[l] = g; e[m] = 0;
      }
    } while (m !== l);
  }
  const idx = Array.from({ length: n }, (_, i) => i).sort((a, b) => d[a] - d[b]);
  return { x: idx.map(i => d[i]), w: idx.map(i => Math.sqrt(Math.PI) * z[0][i] ** 2) };
}
let HG = null;
const MI = new Map();
function qamAxisPlain(b) {
  if (b === 1) return { lv: [1, -1], pat: [[0], [1]], h: 1 };
  const h = b / 2, L = 1 << h, sc = Math.sqrt(2 * (L * L - 1) / 3), lv = [], pat = [];
  for (let i = 0; i < L; i++) { lv.push((2 * i - (L - 1)) / sc); const g = i ^ (i >> 1); pat.push(Array.from({ length: h }, (_, j) => (g >> (h - 1 - j)) & 1)); }
  return { lv, pat, h };
}
function miTable(b) {
  if (MI.has(b)) return MI.get(b);
  HG = HG || hermgauss(48);
  const { lv, pat, h } = qamAxisPlain(b), G = 241, grid = Float64Array.from({ length: G }, (_, i) => -10 + 0.25 * i), mi = new Float64Array(G);
  const lse = a => { let mx = -Infinity; for (const v of a) if (v > mx) mx = v; let s = 0; for (const v of a) s += Math.exp(v - mx); return mx + Math.log(s); };
  for (let gi = 0; gi < G; gi++) {
    const sd = Math.sqrt(1 / (2 * 10 ** (grid[gi] / 10))), s2 = 2 * sd * sd;
    for (let j = 0; j < h; j++) {
      let acc = 0;
      for (let l = 0; l < lv.length; l++) {
        const sgn = pat[l][j] === 0 ? 1 : -1;
        for (let q = 0; q < HG.x.length; q++) {
          const y = lv[l] + Math.SQRT2 * sd * HG.x[q], d0 = [], d1 = [];
          for (let t = 0; t < lv.length; t++) (pat[t][j] === 0 ? d0 : d1).push(-((y - lv[t]) ** 2) / s2);
          const llr = lse(d0) - lse(d1), z = -sgn * llr;
          const lae = z > 0 ? z + Math.log1p(Math.exp(-z)) : Math.log1p(Math.exp(z));
          acc += HG.w[q] * lae / Math.LN2 / Math.sqrt(Math.PI);
        }
      }
      mi[gi] += 1 - acc / lv.length;
    }
    mi[gi] = Math.min(1, Math.max(0, mi[gi] / h));
  }
  const mono = new Float64Array(G); let mx = -Infinity;
  for (let i = 0; i < G; i++) { mx = Math.max(mx, mi[i] + i * 1e-12); mono[i] = mx; }
  const r = { grid, mi, mono }; MI.set(b, r); return r;
}
function interp(x, xp, fp) {
  if (x <= xp[0]) return fp[0];
  const n = xp.length; if (x >= xp[n - 1]) return fp[n - 1];
  let lo = 0, hi = n - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (xp[m] <= x) lo = m; else hi = m; }
  return fp[lo] + (fp[hi] - fp[lo]) * (x - xp[lo]) / (xp[hi] - xp[lo]);
}
export const bicmMi = (b, snrDb) => { const t = miTable(b); return interp(snrDb, t.grid, t.mi); };
export const bicmSnrForMi = (b, mi) => { const t = miTable(b); return interp(mi, t.mono, t.grid); };

// (3.9.1) 5. Wert = Coderate 1/3 (≈ 2,2 dB unter 1/2; Begrenzung/Eigenverzerrung wie 1/2) – gleich in der App
export const OFDM_REQ_SNR = { 1: [-0.7, 1.1, 1.9, 3.3, -2.9], 2: [2.0, 3.7, 4.9, 6.1, -0.2], 4: [7.4, 9.7, 10.7, 12.3, 5.2], 6: [11.5, 14.4, 15.9, 17.4, 9.3], 8: [15.9, 19.5, 20.8, 23.0, 13.7], 10: [20.3, 23.7, 26.2, 28.2, 18.1] };
const OFDM_CLIP_FLOOR = { 1: [13.4, 13.4, 13.4, 13.4, 13.4], 2: [14.3, 14.3, 14.3, 14.3, 14.3], 4: [15.3, 16.3, 17.3, 19.5, 15.3], 6: [19.5, 21.9, 23.2, 24.5, 19.5], 8: [23.2, 25.8, 28.5, 31.2, 23.2], 10: [25.8, 31.2, 33.9, 36.6, 25.8] };
const OFDM_PAPR_GAIN = { 1: [3.2, 3.2, 3.2, 3.3, 3.2], 2: [3.0, 3.0, 3.0, 3.0, 3.0], 4: [2.7, 2.5, 2.4, 1.9, 2.7], 6: [1.9, 1.6, 1.3, 1.1, 1.9], 8: [1.2, 1.0, 0.7, 0.5, 1.2], 10: [1.0, 0.7, 0.4, 0.2, 1.0] };
const REQ_S = { 1: [-0.5, 0.8, 1.8, 3.1, -2.7], 2: [1.9, 3.8, 4.5, 6.1, -0.3], 4: [7.4, 9.7, 10.7, 12.2, 5.2], 6: [11.8, 14.7, 16.2, 17.7, 9.6], 8: [15.7, 19.6, 21.2, 23.1, 13.5], 10: [20.2, 24.4, 26.4, 28.5, 18.0] };
const rep4 = v => [v, v, v, v, v];                                  // (4 Raten + 1/3)
const FLOOR_S = { 1: rep4(21.0), 2: rep4(23.9), 4: rep4(29.6), 6: rep4(35.8), 8: rep4(39.0), 10: rep4(39.2) };
const GAIN_S = { 1: rep4(1.6), 2: rep4(1.2), 4: rep4(0.6), 6: rep4(0.2), 8: rep4(0), 10: rep4(0) };
const VARIANTS = { leistung: [OFDM_REQ_SNR, OFDM_CLIP_FLOOR, OFDM_PAPR_GAIN], sauber: [REQ_S, FLOOR_S, GAIN_S] };
const GAIN_CAP_DB = 4;
export function ofdmEffSnr(snr, b, ri = 0, gainDb = 0, spitze = "leistung") {
  const fl = 10 ** (-VARIANTS[spitze][1][b][ri] / 10), g = 10 ** (gainDb / 10);
  let s = 0, n = 0;
  for (const row of snr) for (const v of row) {
    const x = Math.max(v, 1e-12) * g, q = 1 / (1 / x + fl);
    s += bicmMi(b, 10 * Math.log10(Math.max(q, 1e-6))); n++;
  }
  return bicmSnrForMi(b, s / n);
}
export function noiseSlope(meas, pid) {
  const lv = {};
  for (const m of Object.values(meas.frames)) if (m.pid === pid) (lv[m.level_db] = lv[m.level_db] || []).push(Math.min(m.snr_db, 35));
  if (lv[0] && lv[-12]) return Math.min(1, Math.max(0, (Math.min(...lv[0]) - Math.min(...lv[-12])) / 12));
  return pid !== 0 ? noiseSlope(meas, 0) : 0;
}
const gainFactor = sl => Math.min(1, Math.max(0, (sl - 0.25) / 0.65));
export function ofdmFluctuation(meas) {
  const fr = Object.keys(meas.frames).map(Number).sort((a, b) => a - b).map(k => meas.frames[k]);
  const dips = fr.filter(m => m.snr_db >= 10).map(m => m.dip);
  let f = dips.length ? Math.max(...dips) : 0;
  const same = fr.filter(m => m.pid === TEST_PLAN[0][0] && m.level_db === TEST_PLAN[0][1]);
  if (same.length >= 2) f = Math.max(f, Math.abs(Math.min(same[0].snr_db, FLUCT_CAP_DB) - Math.min(same[same.length - 1].snr_db, FLUCT_CAP_DB)) - 1);
  return Math.min(6, Math.max(0, f));
}
/** allowed: Set von "pid,b,ri" oder null */
export function ofdmRecommend(meas, marginDb = 2, slopes = null, fluct = null, allowed = null) {
  fluct = fluct == null ? ofdmFluctuation(meas) : +fluct;
  const need = marginDb + fluct, groups = new Map();
  for (const tidx of Object.keys(meas.frames).map(Number).sort((a, b) => a - b)) {
    const m = meas.frames[tidx], key = m.pid + "|" + m.level_db;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(m);
  }
  const given = slopes || {}, sl = {};
  for (const ms of groups.values()) { const pid = ms[0].pid; sl[pid] = pid in given ? given[pid] : noiseSlope(meas, pid); }
  const rows = [];
  const keys = [...groups.keys()].sort((a, b) => { const [pa, la] = a.split("|").map(Number), [pb, lb] = b.split("|").map(Number); return pa - pb || lb - la; });
  for (const key of keys) {
    const ms = groups.get(key), pid = ms[0].pid, lvl = ms[0].level_db, gf = gainFactor(sl[pid]);
    let best = null; const eff = {};
    for (const b of OFDM_MODS) for (let ri = 0; ri < OFDM_RATES.length; ri++) {
      const kb = ofdmNetBps(pid, b, ri) / 1000;
      for (const [spitze, [req, , gain]] of Object.entries(VARIANTS)) {
        const g = Math.min(gain[b][ri], GAIN_CAP_DB) * gf;
        const e = Math.min(...ms.map(m => ofdmEffSnr(m.snr, b, ri, g, spitze))), res = e - req[b][ri];
        const ek = b + "," + ri;
        if (!(ek in eff) || res > eff[ek][1]) eff[ek] = [e, res, spitze];
        if (res >= need && (!allowed || allowed.has(`${pid},${b},${ri}`)) && (!best || kb > best.kbps + 1e-9 || (Math.abs(kb - best.kbps) <= 1e-9 && res > best.reserve)))
          best = { b, ri, kbps: kb, reserve: res, gain: g, spitze };
      }
    }
    const row = { tidx: ms[0].tidx, pid, level_db: lvl, snr_db: Math.min(...ms.map(m => m.snr_db)), decoded: ms.every(m => m.decoded), b: null, ri: null, kbps: 0, reserve: null, gain: 0, spitze: "leistung" };
    if (best) Object.assign(row, best);
    rows.push(row);
  }
  const ok = rows.filter(r => r.b != null);
  let best = null;
  for (const r of ok) {
    const k = [Math.round(r.kbps * 1e6), Math.round(r.reserve * 2), r.level_db];
    if (!best) { best = r; continue; }
    const kb = [Math.round(best.kbps * 1e6), Math.round(best.reserve * 2), best.level_db];
    if (k[0] > kb[0] || (k[0] === kb[0] && (k[1] > kb[1] || (k[1] === kb[1] && k[2] > kb[2])))) best = r;
  }
  return { rows, best, margin: marginDb, fluct, slopes: sl };
}
