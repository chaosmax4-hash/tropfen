// (3.9.7) BFSK (zwei Töne, einer für 0, einer für 1) und Bits in Browser und Discord – dieselben Rechnungen wie tropfen/audio/bfsk.py, bits.py und autofix.py:
// Eine Aufnahme wird ausgemessen (Töne, Tempo, Takt), Bits werden in allen Lagen probiert, und einzelne Bitfehler korrigiert die Prüfsumme der Nachricht.
import { TropfenError, b32Decode, b32Encode, fromUtf8, k1For, rohAuf, s1Decode, utf8 } from "../core.js";
import { fft2 } from "./fft.js";

const MAX_SR = 384000, PI2 = 2 * Math.PI, de = x => String(Math.round(x));
export const BFSK_STANDARD = { sr: 48000, bps: 1000, f0: 750, f1: 2500 };

// ---------------------------------------------------------------- Bits
export const sauber = s => s.replace(/[^01]/g, "");
export const istBits = s => { const t = String(s || "").replace(/\s+/g, ""); return t.length >= 8 && !/[^01]/.test(t); };
export const alsBits = text => { let o = ""; for (const b of utf8(text)) o += b.toString(2).padStart(8, "0"); return o; };
/** Invertieren und umkehren: selbstinvers, dieselbe Funktion macht es rückgängig */
export function drehen(bits, inv, rev) { let b = sauber(bits); if (inv) b = b.replace(/[01]/g, c => (c === "0" ? "1" : "0")); return rev ? [...b].reverse().join("") : b; }
function bytesAus(b) { const n = b.length >> 3, o = new Uint8Array(n); for (let i = 0; i < n; i++) o[i] = parseInt(b.slice(8 * i, 8 * i + 8), 2); return o; }
/** Bits → Text, wenn das genau aufgeht, sonst null */
export function bitsText(bits) { const b = sauber(bits); if (!b || b.length % 8) return null; try { return new TextDecoder("utf-8", { fatal: true }).decode(bytesAus(b)); } catch { return null; } }

// ---------------------------------------------------------------- Ton machen
export function pruefen({ sr, bps, f0, f1 }) {
  if (![sr, bps, f0, f1].every(Number.isFinite)) throw new Error("Audio: sr, bps, f0 und f1 müssen endliche Zahlen sein.");
  if (sr < 1000 || sr > MAX_SR || bps <= 0) throw new Error(`Audio: sr muss zwischen 1000 und ${MAX_SR} liegen, bps > 0.`);
  if (Math.min(f0, f1) <= 0) throw new Error("Audio: f0 und f1 müssen > 0 sein.");
  if (Math.max(f0, f1) >= sr / 2) throw new Error("Audio: Frequenzen müssen unter sr/2 liegen.");
  if (f0 === f1) throw new Error("Audio: f0 und f1 müssen verschieden sein.");
  const n = Math.floor(sr / bps); if (n < 4) throw new Error(`Audio: bps zu hoch für sr=${sr} (mind. 4 Samples pro Bit).`);
  return n;
}
/** Strenger, fürs Erzeugen: In einem Bit lassen sich zwei Töne nur trennen, wenn sie mindestens bps Hz auseinanderliegen */
export function machbar(o) {
  const n = pruefen(o), { sr, bps, f0, f1 } = o, ab = Math.abs(f1 - f0), tief = Math.min(f0, f1);
  if (ab < bps) throw new Error(`Audio: Bei ${bps} bps müssen f0 und f1 mindestens ${Math.ceil(bps)} Hz auseinanderliegen (jetzt ${de(ab)} Hz) – sonst ist die WAV nicht lesbar. Kleinere Bitrate wählen (höchstens ${Math.floor(ab)} bps) oder die Töne weiter auseinander legen (z. B. f0 ${de(tief)}, f1 ${de(tief + 2 * bps)} – beide unter sr/2 = ${Math.floor(sr / 2)}).`);
  return n;
}
/** Bits → 16-Bit-WAV mit 0,1 s Stille vorn und hinten; die Phase läuft stetig weiter (kein Knacken) */
export function bfskWav(bits, o) {
  const n = machbar(o), { sr, f0, f1 } = o, b = sauber(bits); if (!b) throw new Error("Audio: keine Bits.");
  const pre = Math.floor(sr * 0.1), len = 2 * pre + n * b.length, aus = new Uint8Array(44 + 2 * len), d = new DataView(aus.buffer), t = (s, i) => aus.set(utf8(s), i);
  t("RIFF", 0); d.setUint32(4, 36 + 2 * len, true); t("WAVEfmt ", 8); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true); d.setUint32(24, sr, true); d.setUint32(28, sr * 2, true);
  d.setUint16(32, 2, true); d.setUint16(34, 16, true); t("data", 36); d.setUint32(40, 2 * len, true);
  let phase = 0, p = 44 + 2 * pre;
  for (const c of b) { const s = PI2 * (c === "1" ? f1 : f0) / sr; for (let k = 1; k <= n; k++, p += 2) d.setInt16(p, Math.trunc(Math.sin(phase + s * k) * 16383.5), true); phase = (phase + s * n) % PI2; }
  return aus;
}

// ---------------------------------------------------------------- Ton lesen: genau mit den eingestellten Werten
function goertzel(x, a, n, f, sr) { const c = 2 * Math.cos(PI2 * f / sr); let s1 = 0, s2 = 0; for (let i = a; i < a + n; i++) { const s0 = x[i] + c * s1 - s2; s2 = s1; s1 = s0; } return s1 * s1 + s2 * s2 - c * s1 * s2; }
export function mitWerten(x, o) {
  const n = pruefen(o), { sr, f0, f1 } = o, pre = Math.floor(sr * 0.1), body = x.length - 2 * pre;
  if (body < n * 8) throw new Error("WAV zu kurz für diese Einstellungen.");
  let s = ""; for (let i = 0; i < Math.floor(body / n); i++) s += goertzel(x, pre + i * n, n, f1, sr) > goertzel(x, pre + i * n, n, f0, sr) ? "1" : "0";
  return s;
}

// ---------------------------------------------------------------- Ton lesen: alles aus der Aufnahme messen
const mitte = (a, q = 0.5) => a[Math.floor(q * a.length)], zahlen = a => a.sort((p, q) => p - q), KEIN = () => new Error("Kein Signal gefunden.");
function bereich(x, sr) {
  const B = Math.max(4, Math.floor(sr * 0.002)), nb = Math.floor(x.length / B); if (nb < 8) throw new Error("WAV zu kurz.");
  const bm = new Float64Array(nb); for (let i = 0; i < nb; i++) { let m = 0; for (let j = i * B; j < (i + 1) * B; j++) { const v = Math.abs(x[j]); if (v > m) m = v; } bm[i] = m; }
  const s = Float64Array.from(bm).sort(), spitze = s[Math.floor(0.99 * (nb - 1))], boden = s[Math.floor(0.05 * (nb - 1))]; if (spitze <= 1e-4) throw new Error("WAV ist (fast) still.");
  const thr = boden + 0.25 * (spitze - boden); let i0 = 0, i1 = nb - 1; while (bm[i0] < thr) i0++; while (bm[i1] < thr) i1--;
  let a = i0 * B, b = (i1 + 1) * B; const fein = 0.4 * thr; while (a < b && Math.abs(x[a]) < fein) a++; while (b > a && Math.abs(x[b - 1]) < fein) b--;
  if (b - a < 64) throw KEIN(); return [a, b];
}
function toene(x, a, b, sr) {
  const L = b - a; if (L < 512) return null;
  const N = 1 << (31 - Math.clz32(Math.min(L, 32768))), s0 = a + Math.floor((L - N) / 2), re = new Float64Array(N), im = new Float64Array(N); let m = 0;
  for (let i = 0; i < N; i++) m += x[s0 + i]; m /= N; for (let i = 0; i < N; i++) re[i] = (x[s0 + i] - m) * (0.5 - 0.5 * Math.cos(PI2 * i / (N - 1)));
  fft2(re, im); const half = N >> 1, P = new Float64Array(half); for (let k = 3; k < half; k++) P[k] = re[k] * re[k] + im[k] * im[k];
  const pmax = P.reduce((p, q) => Math.max(p, q), 0); if (pmax <= 0) return null;
  const thr = Math.max(0.01 * pmax, 4 * Float64Array.from(P).sort()[half >> 1]), w = P.map(p => (p >= thr ? p : 0)); let tot = 0, k1 = 0, k2 = 0; for (let k = 0; k < half; k++) { tot += w[k]; if (w[k] > w[k1]) k1 = k; }
  for (let k = 0; k < half; k++) if (w[k] * Math.abs(k - k1) > w[k2] * Math.abs(k2 - k1)) k2 = k;             // stark UND weit weg: der zweite Ton
  let c1 = Math.min(k1, k2), c2 = Math.max(k1, k2), s1 = 0, s2 = 0; if (c1 === c2) return null;
  for (let r = 0; r < 40; r++) {
    const mi = (c1 + c2) / 2; let m1 = 0, m2 = 0; s1 = s2 = 0; for (let k = 0; k < half; k++) if (w[k]) { if (k < mi) { s1 += w[k]; m1 += w[k] * k; } else { s2 += w[k]; m2 += w[k] * k; } }
    if (!s1 || !s2) return null; const n1 = m1 / s1, n2 = m2 / s2, fertig = Math.abs(n1 - c1) < 1e-3 && Math.abs(n2 - c2) < 1e-3; c1 = n1; c2 = n2; if (fertig) break;
  }
  return c2 - c1 < 6 || Math.min(s1, s2) < 0.03 * tot ? null : [c1 * sr / N, c2 * sr / N];
}
/** Vorsummen von x[n]·e^(−j·2π·f·n/sr): Energie eines Fensters bei Frequenz f in einem Schritt */
class Bank {
  constructor(x, lo, hi, f, sr) {
    this.lo = lo; this.hi = hi; const w = PI2 * f / sr, cs = Math.cos(w), sn = -Math.sin(w), re = this.re = new Float64Array(hi - lo + 1), im = this.im = new Float64Array(hi - lo + 1); let cr = 0, ci = 0;
    for (let s = lo; s < hi; s += 65536) {
      const e = Math.min(hi, s + 65536); let zr = Math.cos(w * s), zi = -Math.sin(w * s);
      for (let i = s; i < e; i++) { cr += x[i] * zr; ci += x[i] * zi; const t = zr * cs - zi * sn; zi = zr * sn + zi * cs; zr = t; re[i - lo + 1] = cr; im[i - lo + 1] = ci; }
    }
  }
  e(s, e) { const a = s - this.lo, b = e - this.lo, r = this.re[b] - this.re[a], i = this.im[b] - this.im[a]; return r * r + i * i; }
}
function wechsel(bl, bh, a, b, W, schritt) {
  const half = W >> 1, cs = [], ds = []; for (let c = a + half; c <= b - half; c += schritt) { const el = bl.e(c - half, c + half), eh = bh.e(c - half, c + half); cs.push(c); ds.push((eh - el) / (eh + el + 1e-18)); }
  if (ds.length < 8) return [[], []]; const h = 0.35 * mitte(zahlen(ds.map(Math.abs))); if (h < 0.02) return [[], []];
  const tr = [], dr = []; let st = 0, null_ = null, pc = cs[0], pd = ds[0];
  for (let i = 1; i < cs.length; i++) {
    const c = cs[i], d = ds[i]; if ((pd < 0) !== (d < 0) && pd !== d) null_ = pc + (c - pc) * pd / (pd - d);
    if (d > h && st !== 1) { if (st === -1) { tr.push(null_ ?? c); dr.push(1); } st = 1; } else if (d < -h && st !== -1) { if (st === 1) { tr.push(null_ ?? c); dr.push(-1); } st = -1; }
    pc = c; pd = d;
  }
  return [tr, dr];
}
const runde = v => { const f = Math.floor(v), r = v - f; return r > 0.5 || (r === 0.5 && f % 2 !== 0) ? f + 1 : f; };              // wie Python: genau in der Mitte zur geraden Zahl
/** Bit-Takt T und Raster g0 aus den Wechselzeiten: von der stimmigsten Stelle nach beiden Seiten erweitern */
function takt(tr, dr) {
  const n = tr.length; if (n < 8) return null;
  const dif = zahlen(tr.slice(1).map((t, i) => t - tr[i])), low = dif.slice(0, Math.max(3, Math.floor(dif.length * 0.4))), T0 = low[low.length >> 1]; if (T0 < 3) return null;
  const M = Math.min(n, 48), stimmig = (seg, Ta, Tb, st) => { let best = [-1, Ta]; for (let T = Ta; T <= Tb; T += st) { let c = 0, s = 0; for (const t of seg) { c += Math.cos(PI2 * t / T); s += Math.sin(PI2 * t / T); } const r = Math.hypot(c, s) / seg.length; if (r > best[0]) best = [r, T]; } return best; };
  let best = [-1, T0, 0]; for (let s0 = 0; s0 <= n - M; s0 += Math.max(1, M >> 1)) { const seg = tr.slice(s0, s0 + M), [r, T] = stimmig(seg, 0.85 * T0, 1.15 * T0, T0 / (4 * Math.max((seg[seg.length - 1] - seg[0]) / T0, 8))); if (r > best[0]) best = [r, T, s0]; }
  let T = best[1], t0 = tr[best[2]], lo = best[2], hi = Math.min(n, best[2] + M), wachs = M, letzte = false, ks, ts, ds;
  for (;;) {
    lo = Math.max(0, lo - wachs); hi = Math.min(n, hi + wachs); const cand = new Map();
    for (let j = lo; j < hi; j++) { const k = runde((tr[j] - t0) / T), r = Math.abs(tr[j] - (t0 + k * T)); if (r > 0.3 * T) continue; if (!cand.has(k) || r < cand.get(k)[0]) cand.set(k, [r, tr[j], dr[j]]); }
    if (cand.size < 6) return null; ks = zahlen([...cand.keys()]); ts = ks.map(k => cand.get(k)[1]); ds = ks.map(k => cand.get(k)[2]);
    const mk = ks.reduce((a, b) => a + b, 0) / ks.length, mt = ts.reduce((a, b) => a + b, 0) / ts.length, v = ks.reduce((a, k) => a + (k - mk) ** 2, 0); if (!v) return null;
    T = ks.reduce((a, k, i) => a + (k - mk) * (ts[i] - mt), 0) / v; t0 = mt - T * mk; wachs *= 2;
    if (lo === 0 && hi === n) { if (letzte) break; letzte = true; }
  }
  const res = ks.map((k, i) => ts[i] - (t0 + k * T)), rms = Math.sqrt(res.reduce((a, r) => a + r * r, 0) / res.length), auf = res.filter((_, i) => ds[i] > 0), ab = res.filter((_, i) => ds[i] < 0), mw = a => a.reduce((p, q) => p + q, 0) / a.length;
  return { T, g0: t0 + (auf.length && ab.length ? (mw(auf) + mw(ab)) / 2 : 0), rms: rms / T };
}
/** Kandidaten [[Name, Bits, Sicherheit je Bit]] und Messwerte */
export function messen(x0, sr, hint) {
  if (x0.length < 1024) throw new Error("WAV zu kurz."); let m = 0; for (const v of x0) m += v; m /= x0.length; const x = Float64Array.from(x0, v => v - m), [a, b] = bereich(x, sr), t = toene(x, a, b, sr); if (!t) throw new Error("Keine zwei getrennten Töne gefunden.");
  const [flo, fhi] = t, pad = Math.floor(0.1 * sr), lo = Math.max(0, a - pad), hi = Math.min(x.length, b + pad), bl = new Bank(x, lo, hi, flo, sr), bh = new Bank(x, lo, hi, fhi, sr), beide = (s, e) => bl.e(s, e) + bh.e(s, e), WA = Math.max(8, Math.floor(0.003 * sr));
  // Bereich über die Energie beider Töne: Die Lautstärke allein täuscht bei Rauschen
  const h2 = WA >> 1, cs = []; for (let c = lo + h2; c < hi - h2; c += Math.max(1, WA >> 2)) cs.push(c); if (cs.length < 8) throw KEIN(); const q = cs.map(c => beide(c - h2, c + h2)), ref0 = zahlen([...q])[Math.floor(0.9 * (q.length - 1))]; if (ref0 <= 0) throw KEIN();
  let i0 = 0, i1 = q.length - 1; while (q[i0] < 0.15 * ref0) i0++; while (q[i1] < 0.15 * ref0) i1--; const a2 = cs[i0] - h2, b2 = cs[i1] + h2; let ta = a2 + WA, tb = b2 - WA; if (tb - ta < 200) { ta = a2; tb = b2; }
  const W0 = Math.max(6, runde(0.75 * sr / (fhi - flo))); let fit = null, W = W0;
  for (const mult of [1, 1.5, 2.2, 3.2]) { const Wm = Math.max(6, Math.floor(W0 * mult)), f = takt(...wechsel(bl, bh, ta, tb, Wm, Math.max(1, Wm >> 2))); if (f && f.rms <= 0.2 && (!fit || f.rms < fit.rms)) { fit = f; W = Wm; } if (fit && fit.rms <= 0.06) break; }
  for (let r = 0; fit && r < 3; r++) { const Wn = Math.max(W0, Math.floor(0.85 * fit.T)); if (Wn <= W * 1.05) break; W = Wn; const f = takt(...wechsel(bl, bh, ta, tb, W, Math.max(1, W >> 2))); if (!f || f.rms > fit.rms * 1.2 + 0.01) break; fit = f; }
  if (!fit) throw new Error("Bit-Takt nicht erkennbar (zu wenige/zu unklare Wechsel)."); const { T, g0 } = fit; if (fit.rms > 0.2) throw new Error("Bit-Takt unsicher (Signal zu verrauscht/unregelmäßig).");
  const mc = runde((a2 - g0) / T), nc = runde((b2 - (g0 + mc * T)) / T), rand = 0.06 * T; if (nc < 16) throw new Error("Zu wenige Bits erkannt.");
  const grenzen = i => [runde(g0 + i * T + rand), runde(g0 + (i + 1) * T - rand)], es = new Map(); for (let i = mc - 8; i < mc + nc + 9; i++) { const [s, e] = grenzen(i); es.set(i, e - s < 3 || s < lo || e > hi ? 0 : beide(s, e)); }
  const mi = []; for (let i = mc + 2; i < mc + nc - 2; i++) mi.push(es.get(i)); const ref = mi.length ? mitte(zahlen(mi)) : 0; if (ref <= 0) throw KEIN(); const da = i => (es.get(i) || 0) >= 0.15 * ref;
  let m0 = null, letztes = null; for (let i = mc - 8; i < mc + nc + 8; i++) if (da(i) && da(i + 1)) { m0 = i; break; } for (let i = mc + nc + 8; i >= mc - 8; i--) if (da(i) && da(i - 1)) { letztes = i; break; }
  if (m0 === null || letztes === null) throw KEIN(); const nb = letztes - m0 + 1; if (nb < 16) throw new Error("Zu wenige Bits erkannt.");
  let S = ""; const conf = []; for (let i = m0 - 2; i < m0 + nb + 2; i++) { const [s, e] = grenzen(i); if (e - s < 3 || s < lo || e > hi) { S += "0"; conf.push(0); continue; } const el = bl.e(s, e), eh = bh.e(s, e), d = (eh - el) / (eh + el + 1e-18); S += d > 0 ? "1" : "0"; conf.push(Math.abs(d)); }
  if (hint && hint.f0 > hint.f1) S = drehen(S, true, false);                                                                       // f0 ist der höhere Ton
  const guete = conf.slice(2, 2 + nb).reduce((p, c) => p + c, 0) / nb; if (guete < 0.45) throw new Error(`Signalqualität zu niedrig (${guete.toFixed(2)})`);
  const st = (n, v, h) => [n, S.slice(v, h), conf.slice(v, h)], B = Math.max(1, runde(T)); let bf = runde(sr / T); if (Math.abs(T - B) <= 0.01 * B && Math.floor(sr / B) >= 1 && Math.floor(sr / Math.floor(sr / B)) === B) bf = Math.floor(sr / B);
  return { cands: [st("Auto", 2, 2 + nb), st("Auto +2 vorn", 0, 2 + nb), st("Auto +2 vorn,+1 hinten", 0, 3 + nb), st("Auto +2 vorn,+2 hinten", 0, 4 + nb)], mess: { sr, bps: sr / T, f_lo: flo, f_hi: fhi, bits: nb, guete, bps_feld: bf } };
}
/** x: Abtastwerte. o: eingestellte Werte und auto (messen statt nur einstellen) → {cands, mess, info} */
export function bfskLesen(x, sr, o = BFSK_STANDARD, auto = true) {
  const w = { ...o, sr }, fest = () => ["Einstellungen", mitWerten(x, w), null];
  if (!auto) return { cands: [fest()], mess: null, info: "Einstellungen (ohne Auto)" };
  let r; try { r = messen(x, sr, w); } catch (e) { return { cands: [fest()], mess: null, info: `Auto nicht möglich (${e.message}) – Einstellungen benutzt` }; }
  const m = r.mess; let info = `Auto: sr=${sr}, ${m.bps.toFixed(1)} bps, Töne ${de(m.f_lo)}/${de(m.f_hi)} Hz, ${m.bits} Bits, Qualität ${m.guete.toFixed(2)}`;
  try { r.cands.push(fest()); } catch (e) { info += ` (Einstellungs-Kandidat entfällt: ${e.message})`; }
  return { cands: r.cands, mess: m, info };
}

// ---------------------------------------------------------------- die Nachricht in den Bits finden
const A = new Uint8Array(256); for (const c of "qwertzuiopasdfghjklyxcvbnm234567") A[c.charCodeAt(0)] = 1;
const LAGEN = [[false, false], [true, false], [false, true], [true, true]], maske = j => 0x80 >> (j & 7), anteil = by => { let n = 0; for (const v of by) n += A[v]; return by.length ? n / by.length : 0; };
function lage(bits, conf, inv, rev, off) { let b = drehen(bits, inv, false), c = conf; if (rev) { b = [...b].reverse().join(""); c = c && [...c].reverse(); } b = b.slice(off); c = c && c.slice(off); const n = b.length - b.length % 8; return [b.slice(0, n), c && c.slice(0, n)]; }
function* kombis(a, k, ab = 0, vor = []) { if (!k) { yield vor; return; } for (let i = ab; i <= a.length - k; i++) yield* kombis(a, k - 1, i + 1, [...vor, a[i]]); }
function* produkt(l, i = 0, vor = []) { if (i === l.length) { yield vor; return; } for (const x of l[i]) yield* produkt(l, i + 1, [...vor, x]); }
/** Stufe 1 der Korrektur: jedes kaputte Byte mit 1–2 Bits gültig machen, dazu die unsichersten übrigen Bits – das Wahrscheinlichste zuerst */
function* korrektur1(by, tc, max = 4, basis = 24, grenze = 80000) {
  const kaputt = []; by.forEach((v, i) => { if (!A[v]) kaputt.push(i); }); if (kaputt.length > max) return; const je = [];
  for (const bi of kaputt) { const js = [...Array(8).keys()].map(k => bi * 8 + k), w = js.filter(j => A[by[bi] ^ maske(j)]).map(j => [j]); for (const [a, b] of kombis(js, 2)) if (A[by[bi] ^ maske(a) ^ maske(b)]) w.push([a, b]); if (!w.length) return; je.push(w); }
  const sind = new Set(kaputt), extra = zahlenNach([...Array(by.length * 8).keys()].filter(j => !sind.has(j >> 3)), tc).slice(0, basis), l = [];
  aussen: for (const f of produkt(je)) { const fix = f.flat(), platz = max - fix.length; for (let k = fix.length ? 0 : 1; k <= platz; k++) { for (const ex of kombis(extra, k)) { const c = [...fix, ...ex]; l.push([c.reduce((s, j) => s + tc[j], 0), c]); } if (l.length >= grenze) break aussen; } }
  l.sort((p, q) => p[0] - q[0]); for (const [, c] of l) { const o = by.slice(); for (const j of c) o[j >> 3] ^= maske(j); if (c.every(j => A[o[j >> 3]])) yield [c.length, o]; }
}
const zahlenNach = (js, tc) => js.sort((p, q) => tc[p] - tc[q]);
/** Stufe 2: dazu genau ein Bitfehler, der ein erlaubtes Zeichen in ein anderes verwandelt hat (man sieht ihm nichts an) */
function* korrektur2(by, tc) {
  const kaputt = []; by.forEach((v, i) => { if (!A[v]) kaputt.push(i); }); if (kaputt.length > 2) return; const m1 = [...Array(8).keys()].map(j => 1 << j), alle = [...m1, ...[...kombis(m1, 2)].map(([a, b]) => a | b)], je = kaputt.map(bi => alle.filter(m => A[by[bi] ^ m])), sind = new Set(kaputt);
  const still = zahlenNach([...Array(by.length * 8).keys()].filter(j => !sind.has(j >> 3) && A[by[j >> 3] ^ maske(j)]), tc);
  for (const f of produkt(je)) { const o = by.slice(); kaputt.forEach((bi, i) => { o[bi] ^= f[i]; }); const k0 = f.reduce((s, m) => s + m.toString(2).replace(/0/g, "").length, 0); for (const j of still) { const z = o.slice(); z[j >> 3] ^= maske(j); yield [k0 + 1, z]; } }
}
/** S2/S3 in Bits suchen: alle Lagen (invertiert, rückwärts, 8 Versätze), dann Bitfehler. versuch(Bytes) wirft oder liefert; die Prüfsumme entscheidet. → [Ergebnis, Info] */
export async function suchen(cands, versuch, fehler = true, sekunden = 45) {
  const bis = Date.now() + 1000 * sekunden, l = []; let grund = null; const probe = async by => { try { return [await versuch(by)]; } catch (e) { return e; } };
  for (const [name, bits, conf] of cands) { const b = sauber(bits); for (const [inv, rev] of LAGEN) for (let off = 0; off < 8; off++) {
    const [tb, tc] = lage(b, conf, inv, rev, off); if (tb.length < 320) continue; const by = bytesAus(tb), f = anteil(by), wo = `${name}: invert=${inv}, rückwärts=${rev}, offset=${off}`; l.push([f, wo, by, tc || new Array(tb.length).fill(1)]); if (f < 0.5 || Date.now() > bis) continue;
    const r = await probe(by); if (Array.isArray(r)) return [r[0], wo]; if (!grund || f > grund[0]) grund = [f, r];
  } }
  if (fehler) {
    l.sort((p, q) => q[0] - p[0]); const oben = [], da = new Set(); for (const r of l) { if (r[0] < 0.6 || oben.length === 3) break; const k = r[2].join(); if (!da.has(k)) { da.add(k); oben.push(r); } }
    for (const stufe of [korrektur1, korrektur2]) for (const [, wo, by, tc] of oben) for (const [k, o] of stufe(by, tc)) { if (Date.now() > bis) break; const r = await probe(o); if (Array.isArray(r)) return [r[0], `${wo}, ${k} Bitfehler korrigiert`]; }
  }
  if (!l.length) throw new TropfenError("Zu wenige Bits für einen S2/S3-Text.");
  throw new TropfenError((Date.now() > bis ? "Auto-Suche erfolglos (Bit-Varianten, Offsets und Fehlerkorrekturen geprüft, Zeitlimit erreicht)." : "Auto-Suche erfolglos (Bit-Varianten, Offsets und Fehlerkorrekturen geprüft).") + "\n" + (grund ? `Ursache bei der plausibelsten Variante: ${grund[1].message}` : "Keine Variante sah nach QWERTZ32-Text aus."), "auth");
}
const wahrscheinlich = by => { let t; try { t = new TextDecoder("utf-8", { fatal: true }).decode(by); } catch { return 0; } const z = [...t]; if (!z.length) return 0; let b = 0, g = 0; for (const c of z) { if (/[A-Za-z]/.test(c)) b++; if (/[\n\r\t]/.test(c) || !/[\p{C}\p{Z}]/u.test(c) || c === " ") g++; } return (0.7 * b + 0.3 * g) / z.length; };
/** S1 hat keine Prüfsumme: das Wahrscheinlichste, das zum Schlüsselbund passt (gueltig wirft sonst) → [Text, Info] oder null */
export function s1Suchen(cands, inv0, rev0, auto, gueltig) {
  const l = [], lagen = [[inv0, rev0], ...LAGEN.filter(([i, r]) => i !== inv0 || r !== rev0)];
  for (const [name, bits] of cands) { const b = sauber(bits); lagen.forEach(([inv, rev], i) => { if (i && !auto) return; for (let off = 0; off < (auto ? 8 : 1); off++) { const by = bytesAus(lage(b, null, inv, rev, off)[0]); if (by.length) l.push([wahrscheinlich(by), !i && !off, by, `${name}: invert=${inv}, rückwärts=${rev}, offset=${off}`]); } }); }
  l.sort((p, q) => q[0] - p[0] || q[1] - p[1]); for (const [w, , by, info] of l.slice(0, 24)) { if (w < 0.3) break; try { const t = fromUtf8(by); gueltig(t); return [t, info]; } catch { /* der nächste */ } }
  return null;
}
/** Die Nachricht in Bit-Kandidaten finden, mit allen Schlüsselbunden (der gewählte zuerst) → {code: Text, wie ihn „Entschlüsseln“ annimmt, info}. Bitfehler
    korrigiert Tropfen nur mit dem gewählten: Jeder weitere Schlüsselbund dauerte noch einmal so lange. */
export async function finden(cands, bunde, { inv = false, rev = false, fehler = true } = {}) {
  const versuch = kr => async by => { const roh = b32Decode(String.fromCharCode(...by).toLowerCase(), true); await rohAuf(roh, kr).catch(e => { if (e.kind !== "verfallen") throw e; }); return b32Encode(roh); };
  let grund = null; const erster = e => { grund = grund || e; };
  for (const kr of bunde) try { const [code, info] = await suchen(cands, versuch(kr), false); return { code, info }; } catch (e) { erster(e); }
  const q32 = cands.some(([, b]) => LAGEN.some(([i, r]) => [...Array(8).keys()].some(o => { const by = bytesAus(lage(sauber(b), null, i, r, o)[0]); return by.length >= 80 && anteil(by) > 0.9; })));      // sieht nach S2/S3 mit Bitfehlern aus
  const s1 = () => { for (const kr of bunde) { const r = s1Suchen(cands, inv, rev, true, t => s1Decode(t, k1For(kr), true)); if (r) return { code: r[0], info: r[1] }; } return null; };
  if (!q32) { const r = s1(); if (r) return r; }
  if (fehler && bunde.length) try { const [code, info] = await suchen(cands, versuch(bunde[0]), true); return { code, info }; } catch (e) { grund = e; }
  const r = q32 ? s1() : null; if (r) return r;
  throw grund || new TropfenError("Zu wenige Bits.");
}
