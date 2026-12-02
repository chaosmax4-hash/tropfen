// FFT für das Funkmodem: Radix-2 (iterativ) und Bluestein für beliebige Längen; reelle Hilfen wie numpy rfft/irfft.
const TW = new Map();
function twiddles(n) {
  let t = TW.get(n);
  if (!t) {
    t = { c: new Float64Array(n / 2), s: new Float64Array(n / 2), rev: new Uint32Array(n) };
    for (let i = 0; i < n / 2; i++) { t.c[i] = Math.cos(2 * Math.PI * i / n); t.s[i] = Math.sin(2 * Math.PI * i / n); }
    const bits = Math.log2(n) | 0;
    for (let i = 0; i < n; i++) { let r = 0, x = i; for (let b = 0; b < bits; b++) { r = (r << 1) | (x & 1); x >>= 1; } t.rev[i] = r; }
    if (TW.size > 24) TW.delete(TW.keys().next().value);
    TW.set(n, t);
  }
  return t;
}
/** in place, n = 2^k; inverse ohne 1/n */
export function fft2(re, im, inverse = false) {
  const n = re.length;
  if (n <= 1) return;
  const { c, s, rev } = twiddles(n);
  for (let i = 0; i < n; i++) { const j = rev[i]; if (j > i) { let t = re[i]; re[i] = re[j]; re[j] = t; t = im[i]; im[i] = im[j]; im[j] = t; } }
  const sg = inverse ? 1 : -1;
  for (let size = 2; size <= n; size <<= 1) {
    const half = size >> 1, step = n / size;
    for (let st = 0; st < n; st += size) {
      for (let k = 0, ti = 0; k < half; k++, ti += step) {
        const wr = c[ti], wi = sg * s[ti];
        const a = st + k, b = a + half;
        const xr = re[b] * wr - im[b] * wi, xi = re[b] * wi + im[b] * wr;
        re[b] = re[a] - xr; im[b] = im[a] - xi; re[a] += xr; im[a] += xi;
      }
    }
  }
}
const pow2 = n => { let m = 1; while (m < n) m <<= 1; return m; };
// ---- gemischte Basis (2, 3, 5, 7): rekursives Cooley-Tukey, Drehfaktoren aus einer Tabelle der Gesamtlänge ----
function factors(n) { const f = []; for (const p of [4, 2, 3, 5, 7]) while (n % p === 0) { f.push(p); n /= p; } return n === 1 ? f : null; }
export function isSmooth(n) { return factors(n) !== null; }
export function nextSmooth(n) { for (let m = Math.max(1, n); ; m++) if (factors(m)) return m; }
function mixed(re, im, inverse) {
  const n = re.length, fs = factors(n), sg = inverse ? 1 : -1;
  const C = new Float64Array(n), S = new Float64Array(n);
  for (let i = 0; i < n; i++) { const a = 2 * Math.PI * i / n; C[i] = Math.cos(a); S[i] = sg * Math.sin(a); }
  const oR = new Float64Array(n), oI = new Float64Array(n), tR = new Float64Array(n), tI = new Float64Array(n);
  const zr = new Float64Array(8), zi = new Float64Array(8);
  function rec(off, st, len, fi, outR, outI, o, tmpR, tmpI) {
    if (len === 1) { outR[o] = re[off]; outI[o] = im[off]; return; }
    const p = fs[fi], m = len / p, scale = n / len, wp = n / p;
    for (let r = 0; r < p; r++) rec(off + r * st, st * p, m, fi + 1, tmpR, tmpI, o + r * m, outR, outI);
    for (let k = 0; k < m; k++) {
      for (let r = 0; r < p; r++) {                       // Drehfaktor W_len^(r·k)
        const yr = tmpR[o + r * m + k], yi = tmpI[o + r * m + k];
        if (r === 0 || k === 0) { zr[r] = yr; zi[r] = yi; continue; }
        const idx = r * k * scale, wr = C[idx], wi = S[idx];
        zr[r] = yr * wr - yi * wi; zi[r] = yr * wi + yi * wr;
      }
      if (p === 2) {
        outR[o + k] = zr[0] + zr[1]; outI[o + k] = zi[0] + zi[1]; outR[o + k + m] = zr[0] - zr[1]; outI[o + k + m] = zi[0] - zi[1];
      } else if (p === 4) {
        const ar = zr[0] + zr[2], ai = zi[0] + zi[2], br = zr[0] - zr[2], bi = zi[0] - zi[2];
        const cr = zr[1] + zr[3], ci = zi[1] + zi[3], dr = zr[1] - zr[3], di = zi[1] - zi[3];
        // (−j)·d für die Vorwärts-, (+j)·d für die Rückwärtsrichtung
        const er = sg < 0 ? di : -di, ei = sg < 0 ? -dr : dr;
        outR[o + k] = ar + cr; outI[o + k] = ai + ci;
        outR[o + k + m] = br + er; outI[o + k + m] = bi + ei;
        outR[o + k + 2 * m] = ar - cr; outI[o + k + 2 * m] = ai - ci;
        outR[o + k + 3 * m] = br - er; outI[o + k + 3 * m] = bi - ei;
      } else {
        for (let q = 0; q < p; q++) {
          let sr = 0, si = 0;
          for (let r = 0; r < p; r++) { const idx = ((r * q) % p) * wp, wr = C[idx], wi = S[idx]; sr += zr[r] * wr - zi[r] * wi; si += zr[r] * wi + zi[r] * wr; }
          outR[o + k + q * m] = sr; outI[o + k + q * m] = si;
        }
      }
    }
  }
  rec(0, 1, n, 0, oR, oI, 0, tR, tI);
  return [oR, oI];
}
/** komplexe DFT beliebiger Länge (Kopie), inverse ohne 1/n */
export function fft(reIn, imIn, inverse = false) {
  const n = reIn.length;
  const re = Float64Array.from(reIn), im = imIn ? Float64Array.from(imIn) : new Float64Array(n);
  if ((n & (n - 1)) === 0) { fft2(re, im, inverse); return [re, im]; }
  if (factors(n)) return mixed(re, im, inverse);
  // Bluestein
  const m = pow2(2 * n - 1), sg = inverse ? 1 : -1;
  const wr = new Float64Array(n), wi = new Float64Array(n);
  for (let k = 0; k < n; k++) { const a = Math.PI * ((k * k) % (2 * n)) / n; wr[k] = Math.cos(a); wi[k] = sg * Math.sin(a); }
  const ar = new Float64Array(m), ai = new Float64Array(m), br = new Float64Array(m), bi = new Float64Array(m);
  for (let k = 0; k < n; k++) { ar[k] = re[k] * wr[k] - im[k] * wi[k]; ai[k] = re[k] * wi[k] + im[k] * wr[k]; }
  br[0] = wr[0]; bi[0] = -wi[0];
  for (let k = 1; k < n; k++) { br[k] = br[m - k] = wr[k]; bi[k] = bi[m - k] = -wi[k]; }
  fft2(ar, ai); fft2(br, bi);
  for (let k = 0; k < m; k++) { const r = ar[k] * br[k] - ai[k] * bi[k], i = ar[k] * bi[k] + ai[k] * br[k]; ar[k] = r; ai[k] = i; }
  fft2(ar, ai, true);
  for (let k = 0; k < n; k++) { const r = ar[k] / m, i = ai[k] / m; re[k] = r * wr[k] - i * wi[k]; im[k] = r * wi[k] + i * wr[k]; }
  return [re, im];
}
/** numpy.fft.rfft(x, n): Rückgabe [re, im] der Länge n/2+1 */
export function rfft(x, n = x.length) {
  const re = new Float64Array(n);
  re.set(x.length > n ? x.subarray(0, n) : x);
  const [R, I] = fft(re, null, false);
  const h = (n >> 1) + 1;
  return [R.slice(0, h), I.slice(0, h)];
}
/** numpy.fft.irfft(X, n) */
export function irfft(Xr, Xi, n) {
  const re = new Float64Array(n), im = new Float64Array(n);
  const h = (n >> 1) + 1, L = Math.min(h, Xr.length);
  for (let k = 0; k < L; k++) { re[k] = Xr[k]; im[k] = Xi[k]; }
  im[0] = 0; if (n % 2 === 0 && L === h) im[h - 1] = 0;
  for (let k = 1; k < h; k++) { if (n - k > k || (n % 2 === 1)) { if (n - k !== k) { re[n - k] = re[k]; im[n - k] = -im[k]; } } }
  const [R] = fft(re, im, true);
  for (let i = 0; i < n; i++) R[i] /= n;
  return R;
}
