// LDPC (IRA) wie tropfen/audio/ldpc.py: gleiche deterministische Konstruktion (SHAKE256), Kodierer, Sum-Product-Dekoder.
import { shake256, cat, utf8 } from "../core.js";

class ShakeU32 {
  constructor(seed) { this.seed = seed; this.ctr = 0; this.buf = new Uint8Array(0); this.pos = 0; }
  u32() {
    if (this.pos + 4 > this.buf.length) {
      const c = new Uint8Array(8); new DataView(c.buffer).setBigUint64(0, BigInt(this.ctr));
      this.buf = shake256(cat(this.seed, c), 4096); this.ctr++; this.pos = 0;
    }
    const b = this.buf, p = this.pos; this.pos += 4;
    return ((b[p] << 24) | (b[p + 1] << 16) | (b[p + 2] << 8) | b[p + 3]) >>> 0;
  }
}
const gcd = (a, b) => { while (b) { const t = a % b; a = b; b = t; } return a; };

export class IRALDPC {
  constructor(n, k, wcol = 4) {
    this.n = n; this.k = k; const m = this.m = n - k;
    const rnd = new ShakeU32(utf8(`Tropfen/LDPC/IRA/v1|${n}|${k}|${wcol}|`));
    const deg = new Float64Array(m), used = new Set();
    for (let i = 0; i < m - 1; i++) used.add(i * m + i + 1);
    const ev = [], ec = [], key = new Float64Array(m), rej = new Uint8Array(m);
    for (let c = 0; c < k; c++) {
      const chosen = [];
      for (let w = 0; w < wcol; w++) {
        let a = rnd.u32() % m;
        while (gcd(a, m) !== 1 || a === 0) a = (a + 1) % m;
        const b = rnd.u32() % m;
        for (let r = 0; r < m; r++) key[r] = deg[r] * m + (r * a + b) % m;
        rej.fill(0);
        let pick = -1;
        for (;;) {
          let best = -1, bk = Infinity;
          for (let r = 0; r < m; r++) if (!rej[r] && key[r] < bk) { bk = key[r]; best = r; }
          if (best < 0) throw new Error("LDPC-Konstruktion: keine Zeile frei");
          const r = best;
          if (!chosen.includes(r) && !chosen.some(q => used.has(Math.min(r, q) * m + Math.max(r, q)))) { pick = r; break; }
          rej[r] = 1;
        }
        chosen.push(pick);
      }
      for (let i = 0; i < chosen.length; i++) for (let j = i + 1; j < chosen.length; j++)
        used.add(Math.min(chosen[i], chosen[j]) * m + Math.max(chosen[i], chosen[j]));
      for (const r of chosen) { deg[r]++; ev.push(c); ec.push(r); }
    }
    for (let j = 0; j < m; j++) { ev.push(k + j); ec.push(j); if (j + 1 < m) { ev.push(k + j); ec.push(j + 1); } }
    // Kanten nach (Prüfgleichung, Variable) sortieren
    const order = ev.map((_, i) => i).sort((x, y) => ec[x] - ec[y] || ev[x] - ev[y]);
    const E = order.length;
    this.eVar = Int32Array.from(order, i => ev[i]); this.eChk = Int32Array.from(order, i => ec[i]);
    this.cStart = new Int32Array(m + 1);
    for (let e = 0; e < E; e++) this.cStart[this.eChk[e] + 1]++;
    for (let r = 0; r < m; r++) this.cStart[r + 1] += this.cStart[r];
    // Kanten je Variable
    this.vStart = new Int32Array(n + 1);
    for (let e = 0; e < E; e++) this.vStart[this.eVar[e] + 1]++;
    for (let v = 0; v < n; v++) this.vStart[v + 1] += this.vStart[v];
    this.vEdges = new Int32Array(E); const fill = this.vStart.slice(0, n);
    for (let e = 0; e < E; e++) this.vEdges[fill[this.eVar[e]]++] = e;
  }
  /** info: Uint8Array(k) Bits -> Uint8Array(n) */
  encode(info) {
    const { n, k, m } = this, out = new Uint8Array(n);
    out.set(info.subarray(0, k));
    const t = new Uint8Array(m);
    for (let r = 0; r < m; r++) {
      let x = 0;
      for (let e = this.cStart[r]; e < this.cStart[r + 1]; e++) { const v = this.eVar[e]; if (v < k) x ^= info[v]; }
      t[r] = x;
    }
    let p = 0;
    for (let r = 0; r < m; r++) { p ^= t[r]; out[k + r] = p; }
    return out;
  }
  /** llr (positiv = Bit 0) -> {hard, ok, post} */
  decode(llr, iters = 60) {
    const { n, m } = this, E = this.eVar.length;
    const L = Float64Array.from(llr), post = Float64Array.from(llr);
    const c2v = new Float64Array(E), v2c = new Float64Array(E), phi = new Float64Array(E);
    const synOk = () => {
      for (let r = 0; r < m; r++) {
        let x = 0;
        for (let e = this.cStart[r]; e < this.cStart[r + 1]; e++) if (post[this.eVar[e]] < 0) x ^= 1;
        if (x) return false;
      }
      return true;
    };
    let ok = false;
    for (let it = 0; it <= iters; it++) {
      if (synOk()) { ok = true; break; }
      if (it === iters) break;
      for (let r = 0; r < m; r++) {
        const a0 = this.cStart[r], a1 = this.cStart[r + 1];
        let sum = 0, par = 0;
        for (let e = a0; e < a1; e++) {
          const v = post[this.eVar[e]] - c2v[e]; v2c[e] = v;
          let a = Math.abs(v); a = a < 1e-7 ? 1e-7 : a > 30 ? 30 : a;
          const p = -Math.log(Math.tanh(a * 0.5)); phi[e] = p; sum += p;
          if (v < 0) par ^= 1;
        }
        for (let e = a0; e < a1; e++) {
          let s = sum - phi[e]; s = s < 1e-7 ? 1e-7 : s > 30 ? 30 : s;
          const mag = -Math.log(Math.tanh(s * 0.5));
          c2v[e] = (par ^ (v2c[e] < 0 ? 1 : 0)) ? -mag : mag;
        }
      }
      for (let v = 0; v < n; v++) {
        let s = L[v];
        for (let j = this.vStart[v]; j < this.vStart[v + 1]; j++) s += c2v[this.vEdges[j]];
        post[v] = s;
      }
    }
    const hard = new Uint8Array(n);
    for (let v = 0; v < n; v++) hard[v] = post[v] < 0 ? 1 : 0;
    return { hard, ok, post };
  }
}
const CODES = new Map();
export function ldpcCode(n, k, wcol = 4) {
  const key = `${n}|${k}|${wcol}`;
  if (!CODES.has(key)) CODES.set(key, new IRALDPC(n, k, wcol));
  return CODES.get(key);
}
