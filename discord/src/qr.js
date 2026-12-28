// QR-Code-Erzeuger (Punkt 34) – gleiche Matrix wie tropfen/data/qr.py der App: Byte-Modus, Fehlerkorrektur M, Version 1–40.
export const ECC_PER_BLOCK = [-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28,
  28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28];
export const NUM_BLOCKS = [-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29,
  31, 33, 35, 37, 38, 40, 43, 45, 47, 49];

export function rawModules(v) {
  let r = (16 * v + 128) * v + 64;
  if (v >= 2) { const n = Math.floor(v / 7) + 2; r -= (25 * n - 10) * n - 55; if (v >= 7) r -= 36; }
  return r;
}
const dataCodewords = v => Math.floor(rawModules(v) / 8) - ECC_PER_BLOCK[v] * NUM_BLOCKS[v];
export const capacity = v => Math.floor((dataCodewords(v) * 8 - 4 - (v <= 9 ? 8 : 16)) / 8);

function mul(x, y) { let z = 0; for (let i = 7; i >= 0; i--) { z = (z << 1) ^ ((z >>> 7) * 0x11D); z ^= ((y >>> i) & 1) * x; } return z & 0xFF; }
function divisor(deg) {
  const r = new Array(deg - 1).fill(0).concat([1]); let root = 1;
  for (let k = 0; k < deg; k++) { for (let j = 0; j < deg; j++) { r[j] = mul(r[j], root); if (j + 1 < deg) r[j] ^= r[j + 1]; } root = mul(root, 2); }
  return r;
}
function remainder(data, div) {
  const r = new Array(div.length).fill(0);
  for (const b of data) { const f = b ^ r.shift(); r.push(0); div.forEach((c, i) => { r[i] ^= mul(c, f); }); }
  return r;
}
export function alignPositions(v) {
  if (v === 1) return [];
  const n = Math.floor(v / 7) + 2, step = Math.floor((v * 8 + n * 3 + 5) / (n * 4 - 4)) * 2, size = v * 4 + 17;
  const r = []; for (let i = 0; i < n - 1; i++) r.push(size - 7 - i * step); r.push(6);
  return r.reverse();
}
function codewords(data, v) {
  const bits = []; const put = (x, n) => { for (let i = n - 1; i >= 0; i--) bits.push((x >>> i) & 1); };
  put(4, 4); put(data.length, v <= 9 ? 8 : 16); for (const b of data) put(b, 8);
  const cap = dataCodewords(v) * 8;
  put(0, Math.min(4, cap - bits.length)); put(0, (8 - bits.length % 8) % 8);
  for (let pad = 0xEC; bits.length < cap; pad ^= 0xEC ^ 0x11) put(pad, 8);
  const dc = []; for (let i = 0; i < bits.length; i += 8) dc.push(bits.slice(i, i + 8).reduce((a, b) => a * 2 + b, 0));
  const nb = NUM_BLOCKS[v], ecl = ECC_PER_BLOCK[v], raw = Math.floor(rawModules(v) / 8), nshort = nb - raw % nb, slen = Math.floor(raw / nb);
  const div = divisor(ecl), blocks = []; let k = 0;
  for (let i = 0; i < nb; i++) {
    let d = dc.slice(k, k + slen - ecl + (i < nshort ? 0 : 1)); k += d.length;
    const e = remainder(d, div); if (i < nshort) d = d.concat([0]);
    blocks.push(d.concat(e));
  }
  const out = [];
  for (let i = 0; i < blocks[0].length; i++) blocks.forEach((b, j) => { if (i !== slen - ecl || j >= nshort) out.push(b[i]); });
  return out;
}
export const MASKS = [(x, y) => (x + y) % 2 === 0, (x, y) => y % 2 === 0, (x, y) => x % 3 === 0, (x, y) => (x + y) % 3 === 0,
  (x, y) => (Math.floor(x / 3) + Math.floor(y / 2)) % 2 === 0, (x, y) => x * y % 2 + x * y % 3 === 0,
  (x, y) => (x * y % 2 + x * y % 3) % 2 === 0, (x, y) => ((x + y) % 2 + x * y % 3) % 2 === 0];

export class Q {
  constructor(v) { this.v = v; this.s = v * 4 + 17; this.m = Array.from({ length: this.s }, () => new Array(this.s).fill(false)); this.f = Array.from({ length: this.s }, () => new Array(this.s).fill(false)); }
  setf(x, y, d) { this.m[y][x] = !!d; this.f[y][x] = true; }
  functions() {
    const s = this.s;
    for (let i = 0; i < s; i++) { this.setf(6, i, i % 2 === 0); this.setf(i, 6, i % 2 === 0); }
    for (const [cx, cy] of [[3, 3], [s - 4, 3], [3, s - 4]])
      for (let dy = -4; dy <= 4; dy++) for (let dx = -4; dx <= 4; dx++) {
        const x = cx + dx, y = cy + dy, d = Math.max(Math.abs(dx), Math.abs(dy));
        if (x >= 0 && x < s && y >= 0 && y < s) this.setf(x, y, d !== 2 && d !== 4);
      }
    const al = alignPositions(this.v), n = al.length;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      if ((i === 0 && j === 0) || (i === 0 && j === n - 1) || (i === n - 1 && j === 0)) continue;
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) this.setf(al[i] + dx, al[j] + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
    }
    this.formatBits(0);
    if (this.v >= 7) {
      let r = this.v; for (let k = 0; k < 12; k++) r = (r << 1) ^ ((r >>> 11) * 0x1F25);
      const bits = this.v << 12 | r;
      for (let i = 0; i < 18; i++) { const b = (bits >>> i) & 1, a = s - 11 + i % 3, c = Math.floor(i / 3); this.setf(a, c, b); this.setf(c, a, b); }
    }
  }
  formatBits(mask) {
    const d = 0 << 3 | mask; let r = d;
    for (let k = 0; k < 10; k++) r = (r << 1) ^ ((r >>> 9) * 0x537);
    const bits = (d << 10 | r) ^ 0x5412, g = i => (bits >>> i) & 1, s = this.s;
    for (let i = 0; i < 6; i++) this.setf(8, i, g(i));
    this.setf(8, 7, g(6)); this.setf(8, 8, g(7)); this.setf(7, 8, g(8));
    for (let i = 9; i < 15; i++) this.setf(14 - i, 8, g(i));
    for (let i = 0; i < 8; i++) this.setf(s - 1 - i, 8, g(i));
    for (let i = 8; i < 15; i++) this.setf(8, s - 15 + i, g(i));
    this.setf(8, s - 8, true);
  }
  place(cw) {
    const s = this.s, n = cw.length * 8; let i = 0;
    for (let right = s - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let vert = 0; vert < s; vert++) for (let j = 0; j < 2; j++) {
        const x = right - j, up = ((right + 1) & 2) === 0, y = up ? s - 1 - vert : vert;
        if (!this.f[y][x] && i < n) { this.m[y][x] = ((cw[i >>> 3] >>> (7 - (i & 7))) & 1) === 1; i++; }
      }
    }
  }
  mask(k) { const fn = MASKS[k]; for (let y = 0; y < this.s; y++) for (let x = 0; x < this.s; x++) if (!this.f[y][x] && fn(x, y)) this.m[y][x] = !this.m[y][x]; }
  penalty() {
    const s = this.s, m = this.m; let p = 0;
    const lines = []; for (let y = 0; y < s; y++) lines.push(m[y]); for (let x = 0; x < s; x++) lines.push(m.map(r => r[x]));
    for (const line of lines) {
      let run = 0, prev = null;
      for (const v of line) { if (v === prev) run++; else { if (run >= 5) p += 3 + run - 5; run = 1; prev = v; } }
      if (run >= 5) p += 3 + run - 5;
      const st = line.map(v => v ? "1" : "0").join("");
      for (const pat of ["10111010000", "00001011101"]) { let i = st.indexOf(pat); while (i >= 0) { p += 40; i = st.indexOf(pat, i + 1); } }
    }
    for (let y = 0; y < s - 1; y++) for (let x = 0; x < s - 1; x++) { const c = m[y][x]; if (c === m[y][x + 1] && c === m[y + 1][x] && c === m[y + 1][x + 1]) p += 3; }
    let dark = 0; for (const r of m) for (const v of r) if (v) dark++;
    const total = s * s, k = Math.floor((Math.abs(dark * 20 - total * 10) + total - 1) / total) - 1;
    return p + Math.max(0, k) * 10;
  }
}

/** data: Uint8Array oder String (UTF-8) -> Matrix (Zeilen, true = dunkel) */
export function encode(data, minVer = 1) {
  if (typeof data === "string") data = new TextEncoder().encode(data);
  let v = Math.max(1, minVer); while (v <= 40 && capacity(v) < data.length) v++;
  if (v > 40) throw new Error(`Zu viele Daten für einen QR-Code (${data.length} Byte, höchstens ${capacity(40)}).`);
  const cw = codewords(data, v); let best = null;
  for (let k = 0; k < 8; k++) { const q = new Q(v); q.functions(); q.place(cw); q.mask(k); q.formatBits(k); const pen = q.penalty(); if (!best || pen < best[0]) best = [pen, q]; }
  return best[1].m;
}

/** Matrix -> <canvas> (weißer Rand, scharfe Kanten) */
export function toCanvas(m, scale = 6, border = 4) {
  const n = m.length + 2 * border, c = document.createElement("canvas");
  c.width = c.height = n * scale; const g = c.getContext("2d");
  g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.fillStyle = "#000";
  m.forEach((row, y) => row.forEach((v, x) => { if (v) g.fillRect((x + border) * scale, (y + border) * scale, scale, scale); }));
  return c;
}
