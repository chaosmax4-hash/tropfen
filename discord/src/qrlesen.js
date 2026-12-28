// QR-Codes aus einem Foto oder Scan lesen (3.9.7) – wie tropfen/data/qrlesen.py der App, ohne fremde Bibliothek und ohne die Schnittstelle des
// Browsers (BarcodeDetector fehlt unter Windows und in Discord). Gelesen wird, was Tropfen druckt: Fehlerkorrektur M, Byte-Modus, Versionen 1–40;
// mehrere Codes auf einem Bild; gedreht, schräg fotografiert, ungleich beleuchtet, leicht gewelltes Papier.
import { alignPositions, ECC_PER_BLOCK, MASKS, NUM_BLOCKS, Q, rawModules } from "./qr.js";

const HOECHSTENS_MS = 20000;                                                 // auf Bildern voller Kästchen nicht ewig suchen
// ---- Reed-Solomon über GF(256), Polynom 0x11D
const E = new Uint8Array(512), L = new Uint8Array(256);
for (let i = 0, x = 1; i < 255; i++) { E[i] = E[i + 255] = x; L[x] = i; x = (x << 1) ^ (x & 0x80 ? 0x11D : 0); }
const mal = (a, b) => (a && b ? E[L[a] + L[b]] : 0), wert = (p, x) => { let y = 0; for (const c of p) y = mal(y, x) ^ c; return y; };
/** Codewörter eines Blocks berichtigen – null, wenn mehr als ecc/2 falsch sind */
export function reparieren(block, ecc) {
  const s = Array.from({ length: ecc }, (_, i) => wert(block, E[i])); if (!s.some(Boolean)) return block;
  let c = [1], b = [1], l = 0, m = 1, bb = 1;                                // Berlekamp–Massey; Polynome mit der kleinsten Potenz zuerst
  for (let n = 0; n < ecc; n++) {
    let d = s[n]; for (let i = 1; i <= l; i++) if (i < c.length) d ^= mal(c[i], s[n - i]);
    if (!d) { m++; continue; }
    const f = E[(L[d] - L[bb] + 255) % 255], neu = c.concat(new Array(Math.max(0, b.length + m - c.length)).fill(0)); b.forEach((x, i) => { neu[i + m] ^= mal(f, x); });
    if (2 * l <= n) { l = n + 1 - l; b = c; bb = d; m = 1; } else m++;
    c = neu;
  }
  while (c.length && !c[c.length - 1]) c.pop();
  if (c.length - 1 !== l || 2 * l > ecc) return null;
  const n = block.length, cr = c.slice().reverse(), wo = []; for (let i = 0; i < n; i++) if (!wert(cr, E[(255 - i) % 255])) wo.push(i);
  if (wo.length !== l) return null;
  const om = new Array(ecc).fill(0); s.forEach((x, i) => c.forEach((y, j) => { if (i + j < ecc) om[i + j] ^= mal(x, y); })); om.reverse();       // Forney
  const aus = block.slice();
  for (const i of wo) {
    const xi = E[(255 - i) % 255], oben = wert(om, xi); let unten = 0; for (let j = 1; j < c.length; j += 2) unten ^= mal(c[j], E[L[xi] * (j - 1) % 255]);
    if (!unten) return null;
    aus[n - 1 - i] ^= mal(mal(oben, E[(255 - L[unten]) % 255]), E[i % 255]);
  }
  for (let i = 0; i < ecc; i++) if (wert(aus, E[i])) return null;
  return aus;
}

// ---- Schwarz/Weiß
function mittelSchwelle(g, w, h, r, t) {                                       // dunkler als der Mittelwert der Umgebung
  const s = new Float64Array((w + 1) * (h + 1)), aus = new Uint8Array(w * h), b = w + 1;
  for (let y = 0; y < h; y++) { let z = 0; for (let x = 0; x < w; x++) { z += g[y * w + x]; s[(y + 1) * b + x + 1] = s[y * b + x + 1] + z; } }
  for (let y = 0; y < h; y++) {
    const y0 = Math.max(0, y - r), y1 = Math.min(h, y + r + 1);
    for (let x = 0; x < w; x++) { const x0 = Math.max(0, x - r), x1 = Math.min(w, x + r + 1); aus[y * w + x] = g[y * w + x] < (s[y1 * b + x1] - s[y0 * b + x1] - s[y1 * b + x0] + s[y0 * b + x0]) / ((y1 - y0) * (x1 - x0)) * t ? 1 : 0; }
  }
  return aus;
}
function otsuSchwelle(g) {
  const h = new Float64Array(256); for (const x of g) h[x | 0]++;
  let alles = 0, summe = 0; h.forEach((n, i) => { alles += n; summe += n * i; });
  let n = 0, s = 0, best = -1, wo = 0; for (let i = 0; i < 256; i++) { n += h[i]; s += h[i] * i; if (n && n < alles) { const v = (summe * n / alles - s) ** 2 / (n * (alles - n)); if (v > best) { best = v; wo = i; } } }
  return Uint8Array.from(g, x => (x <= wo ? 1 : 0));
}

// ---- die großen Quadrate: Schwarz, Weiß, Schwarz, Weiß, Schwarz im Verhältnis 1:1:3:1:1
const passt = l => { const e = (l[0] + l[1] + l[2] + l[3] + l[4]) / 7; return e >= 1 && [1, 1, 3, 1, 1].every((f, i) => Math.abs(l[i] - f * e) <= (f === 1 ? 0.55 : 0.9) * e + 0.5); };
/** Von der Mitte m aus entlang einer Linie (z(i) = dunkel?, n Punkte): [Mitte, Längen] oder null */
function laeufe(z, n, m) {
  if (m < 0 || m >= n || !z(m)) return null;
  let a = m, b = m; while (a > 0 && z(a - 1)) a--; while (b < n - 1 && z(b + 1)) b++;
  const l = [0, 0, b - a + 1, 0, 0]; let p = a - 1;
  for (const [k, d] of [[1, 0], [0, 1]]) while (p >= 0 && z(p) === d && l[k] <= 2 * l[2]) { l[k]++; p--; }
  p = b + 1; for (const [k, d] of [[3, 0], [4, 1]]) while (p < n && z(p) === d && l[k] <= 2 * l[2]) { l[k]++; p++; }
  return l.every(Boolean) && passt(l) ? [(a + b) / 2, l] : null;
}
function quadrate(bw, w, h) {
  const funde = [], schritt = Math.max(1, Math.floor(h / 1100)), k = new Int32Array(w + 2), l = [0, 0, 0, 0, 0], sum = x => x[0] + x[1] + x[2] + x[3] + x[4];
  for (let y = 0; y < h; y += schritt) {
    const o = y * w; let n = 1; k[0] = 0; for (let x = 1; x < w; x++) if (bw[o + x] !== bw[o + x - 1]) k[n++] = x;
    k[n] = w;
    for (let i = bw[o] ? 0 : 1; i + 5 <= n; i += 2) {
      for (let j = 0; j < 5; j++) l[j] = k[i + j + 1] - k[i + j];
      if (!passt(l)) continue;
      const cx = (k[i + 2] + k[i + 3]) >> 1, v = laeufe(q => bw[q * w + cx], h, y); if (!v) continue;
      const cy = v[0], z = Math.min(h - 1, Math.round(cy)) * w, q = laeufe(p => bw[z + p], w, cx); if (!q) continue;
      const x2 = q[0], sv = sum(v[1]), sq = sum(q[1]), mo = (sv + sq) / 14; if (sv / sq <= 0.5 || sv / sq >= 2) continue;
      const f = funde.find(p => Math.abs(p[0] - x2) < 2 * mo && Math.abs(p[1] - cy) < 2 * mo);
      if (f) { const m = f[3]; f[0] = (f[0] * m + x2) / (m + 1); f[1] = (f[1] * m + cy) / (m + 1); f[2] = (f[2] * m + mo) / (m + 1); f[3]++; } else funde.push([x2, cy, mo, 1]);
    }
  }
  return funde.filter(f => f[3] >= 2).sort((a, b) => b[3] - a[3]).slice(0, 24);
}

// ---- entzerren und ablesen
function loesen(a, b) {                                                        // lineares Gleichungssystem (Gauß mit Spaltentausch); wirft, wenn es keine Lösung hat
  const n = b.length;
  for (let i = 0; i < n; i++) {
    let p = i; for (let j = i + 1; j < n; j++) if (Math.abs(a[j][i]) > Math.abs(a[p][i])) p = j;
    if (Math.abs(a[p][i]) < 1e-12) throw new Error("singulär");
    [a[i], a[p]] = [a[p], a[i]]; [b[i], b[p]] = [b[p], b[i]];
    for (let j = i + 1; j < n; j++) { const f = a[j][i] / a[i][i]; if (f) { for (let k = i; k < n; k++) a[j][k] -= f * a[i][k]; b[j] -= f * b[i]; } }
  }
  for (let i = n - 1; i >= 0; i--) { for (let k = i + 1; k < n; k++) b[i] -= a[i][k] * b[k]; b[i] /= a[i][i]; }
  return b;
}
/** Projektive Abbildung aus Punktpaaren: drei → ohne Fluchtpunkt, ab vier mit; mehr → kleinster Fehler. Gerechnet wird mit verschobenen und verkleinerten Zahlen (genauer). */
function abbildung(von, nach) {
  const norm = p => { const n = p.length, mx = p.reduce((s, q) => s + q[0], 0) / n, my = p.reduce((s, q) => s + q[1], 0) / n, d = p.reduce((s, q) => s + Math.hypot(q[0] - mx, q[1] - my), 0) / n || 1; return [mx, my, d]; };
  const [ax, ay, ad] = norm(von), [bx, by, bd] = norm(nach), nr = von.length === 3 ? 6 : 8, A = Array.from({ length: nr }, () => new Float64Array(nr)), B = new Float64Array(nr);
  von.forEach((p, i) => {
    const x = (p[0] - ax) / ad, y = (p[1] - ay) / ad, u = (nach[i][0] - bx) / bd, v = (nach[i][1] - by) / bd;
    for (const [z, r] of [[[x, y, 1, 0, 0, 0, -u * x, -u * y], u], [[0, 0, 0, x, y, 1, -v * x, -v * y], v]])
      for (let j = 0; j < nr; j++) { B[j] += z[j] * r; for (let k = 0; k < nr; k++) A[j][k] += z[j] * z[k]; }
  });
  const m = [...loesen(A, Array.from(B)), ...(nr === 6 ? [0, 0] : []), 1];
  return (x, y) => { x = (x - ax) / ad; y = (y - ay) / ad; const n = m[6] * x + m[7] * y + m[8]; return [(m[0] * x + m[1] * y + m[2]) / n * bd + bx, (m[3] * x + m[4] * y + m[5]) / n * bd + by]; };
}
const FELD = []; for (let y = -2; y <= 2; y++) for (let x = -2; x <= 2; x++) FELD.push([x, y, Math.max(Math.abs(x), Math.abs(y)) !== 1 ? 1 : 0]);

export function finden(grau, w, h) {
  const g = grau; if (Math.min(w, h) < 21) return [];
  const ende = Date.now() + HOECHSTENS_MS, funde = new Map(), k = Math.min(w, h);
  let bw; const les = p => { const x = Math.floor(p[0]), y = Math.floor(p[1]); return x >= 0 && y >= 0 && x < w && y < h ? bw[y * w + x] : 0; };
  /** Das kleine Quadrat (5 × 5 Felder) nahe der erwarteten Stelle (u, v): seine Mitte im Bild oder null */
  const kleinSuchen = (m, u, v, weit) => {
    const treffer = (a, b) => { let n = 0; for (const [x, y, s] of FELD) if (les(m(a + x, b + y)) === s) n++; return n; }, n = Math.ceil(weit * 3);
    let best = -1, du = 0, dv = 0; for (let b = -n; b <= n; b++) for (let a = -n; a <= n; a++) { const p = treffer(u + a / 3, v + b / 3) - 0.1 * Math.hypot(a / 3, b / 3) / Math.max(1, weit); if (p > best) { best = p; du = a / 3; dv = b / 3; } }
    if (best < 21.5) return null;                                              // höchstens drei der 25 Felder falsch
    const q = []; let hoch = 0; for (let b = -5; b <= 5; b++) for (let a = -5; a <= 5; a++) { const t = treffer(u + du + a / 8, v + dv + b / 8); q.push([du + a / 8, dv + b / 8, t]); if (t > hoch) hoch = t; }
    const gut = q.filter(x => x[2] >= hoch - 1); return m(u + gut.reduce((s, x) => s + x[0], 0) / gut.length, v + gut.reduce((s, x) => s + x[1], 0) / gut.length);
  };
  /** Die kleinen Quadrate der Reihe nach, von den großen aus nach innen; -> [Abbildung, Verschiebung(x, y)] oder null (falsche Version, kein Code) */
  const nachziehen = (von, nach, st, s) => {
    const n = st.length, wo = new Map(), fest = von.slice(); let offen = []; von = von.slice(); nach = nach.slice();
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) if (!(i === 0 && j === 0 || i === n - 1 && j === 0 || i === 0 && j === n - 1)) offen.push([i, j]);
    const nah = q => Math.min(...fest.map(f => Math.hypot(st[q[0]] + 0.5 - f[0], st[q[1]] + 0.5 - f[1])));
    while (offen.length) {
      const q = offen.reduce((a, b) => (nah(b) < nah(a) ? b : a)); offen = offen.filter(x => x !== q);
      const u = st[q[0]] + 0.5, v = st[q[1]] + 0.5, p = kleinSuchen(abbildung(von, nach), u, v, 1.3 + 0.07 * nah(q));
      if (p) { wo.set(q[0] + "," + q[1], p); von.push([u, v]); nach.push(p); fest.push([u, v]); } else if (!wo.size && n * n - 3 - offen.length >= 4) return null;
    }
    const m = abbildung(von, nach), d = Array.from({ length: n }, () => new Array(n).fill(null));       // d[j][i]: Verschiebung an der Stelle
    for (const [q, p] of wo) { const [i, j] = q.split(",").map(Number), e = m(st[i] + 0.5, st[j] + 0.5); d[j][i] = [p[0] - e[0], p[1] - e[1]]; }
    [[0, 0], [n - 1, 0], [0, n - 1]].forEach(([i, j], x) => { const e = m(...von[x]); d[j][i] = [nach[x][0] - e[0], nach[x][1] - e[1]]; });
    const voll = d.map((z, j) => z.map((x, i) => { if (x) return x; const nb = [[j - 1, i], [j + 1, i], [j, i - 1], [j, i + 1]].map(([b, a]) => d[b] && d[b][a]).filter(Boolean); return nb.length ? [0, 1].map(c => nb.reduce((t, y) => t + y[c], 0) / nb.length) : [0, 0]; }));
    const zw = x => { x -= 0.5; if (x <= st[0]) return [0, 0, 0]; if (x >= st[n - 1]) return [n - 1, n - 1, 0]; let i = 0; while (x > st[i + 1]) i++; return [i, i + 1, (x - st[i]) / (st[i + 1] - st[i])]; };
    return [m, (x, y) => { const [i0, i1, a] = zw(x), [j0, j1, b] = zw(y); return [0, 1].map(c => (voll[j0][i0][c] * (1 - a) + voll[j0][i1][c] * a) * (1 - b) + (voll[j1][i0][c] * (1 - a) + voll[j1][i1][c] * a) * b); }];
  };
  /** Kleine Codes haben kein (oder ein verdecktes) kleines Quadrat, an dem man die Schräge sieht: verschiedene vierte Ecken probieren und an den
   *  festen Feldern messen, wie gut sie passen -> die besten Abbildungen */
  const vierteEcke = (vier, [a, b, c], v, s) => {
    const q = new Q(v); q.functions(); const ps = [], aus = new Map(), ex = [(b[0] - a[0]) / (s - 7), (b[1] - a[1]) / (s - 7)], ey = [(c[0] - a[0]) / (s - 7), (c[1] - a[1]) / (s - 7)];
    for (let y = 0; y < s; y++) for (let x = 0; x < s; x++) if (q.f[y][x] && x !== 8 && y !== 8) ps.push([x + 0.5, y + 0.5, q.m[y][x] ? 1 : 0]);
    const messen = (i, j) => {
      const k = i + "," + j; if (aus.has(k)) return;
      const du = i * s / 60, dv = j * s / 60, m = abbildung([...vier, [s - 3.5, s - 3.5]], [a, b, c, [b[0] + c[0] - a[0] + du * ex[0] + dv * ey[0], b[1] + c[1] - a[1] + du * ex[1] + dv * ey[1]]]);
      let n = 0; for (const [x, y, z] of ps) if (les(m(x, y)) === z) n++;
      aus.set(k, [n / ps.length - 1e-4 * Math.hypot(du, dv), m, i, j]);
    }, beste = n => [...aus.values()].sort((x, y) => y[0] - x[0]).slice(0, n);
    for (let i = -8; i <= 8; i += 4) for (let j = -8; j <= 8; j += 4) messen(i, j);                              // erst grob, dann um die besten Stellen herum genauer
    for (const t of [2, 1]) for (const [, , i, j] of beste(3)) for (const di of [-t, 0, t]) for (const dj of [-t, 0, t]) messen(i + di, j + dj);
    return beste(8).filter(x => x[0] > 0.8).map(x => x[1]);
  };
  /** a links oben, b rechts oben, c links unten -> Bytes oder null */
  const code = (a, b, c) => {
    const laenge = (p, q) => { const x = Math.abs(p[0] - q[0]), y = Math.abs(p[1] - q[1]), l = Math.hypot(x, y); return l / ((p[2] + q[2]) / 2 * Math.max(x, y) / l); };
    const roh = (laenge(a, b) + laenge(a, c)) / 2 + 7, v0 = Math.round((roh - 17) / 4), vs = []; for (let v = v0 - 3; v <= v0 + 3; v++) if (v >= 1 && v <= 40) vs.push(v);
    for (const v of vs.sort((x, y) => Math.abs(17 + 4 * x - roh) - Math.abs(17 + 4 * y - roh))) {
      const s = 17 + 4 * v, vier = [[3.5, 3.5], [s - 3.5, 3.5], [3.5, s - 3.5]], im = [a, b, c].map(p => [p[0], p[1]]), st = alignPositions(v), wege = [];
      if (st.length === 2) { const p = kleinSuchen(abbildung(vier, im), s - 6.5, s - 6.5, 3 + s / 25); if (p) wege.push([abbildung([...vier, [s - 6.5, s - 6.5]], [...im, p]), null]); }
      else if (st.length) { const x = nachziehen(vier, im, st, s); if (!x) continue; wege.push(x); }
      if (st.length < 3) wege.push(...vierteEcke(vier, im, v, s).map(m => [m, null]));
      for (const [m, schub] of wege) {
        const n = s - 16; let t1 = 0, t2 = 0; for (let i = 8; i < s - 8; i++) { const soll = i % 2 ? 0 : 1; if (les(m(i + 0.5, 6.5)) === soll) t1++; if (les(m(6.5, i + 0.5)) === soll) t2++; }      // Taktlinien: stimmt die Version?
        if (n > 0 && Math.max(t1, t2) / n < 0.65) continue;
        const mat = []; for (let y = 0; y < s; y++) { const z = []; for (let x = 0; x < s; x++) {
          const o = schub ? schub(x + 0.5, y + 0.5) : [0, 0]; let q = 0; for (const [du, dv, gw] of [[0, 0, 2], [-0.22, 0, 1], [0.22, 0, 1], [0, -0.22, 1], [0, 0.22, 1]]) { const p = m(x + 0.5 + du, y + 0.5 + dv); q += gw * les([p[0] + o[0], p[1] + o[1]]); }
          z.push(q > 3);
        } mat.push(z); }
        const aus = entziffern(mat, v); if (aus) return aus;
      }
    }
    return null;
  };
  const versuche = [() => otsuSchwelle(g), ...[[Math.max(8, k >> 4), 0.92], [Math.max(6, Math.floor(k / 40)), 0.94], [Math.max(10, k >> 3), 0.88]].map(([r, t]) => () => mittelSchwelle(g, w, h, r, t))];
  for (const f of versuche) {
    bw = f(); const q = quadrate(bw, w, h), belegt = new Set(), drei = [];
    for (let i = 0; i < q.length; i++) for (let j = i + 1; j < q.length; j++) for (let l = j + 1; l < q.length; l++) {
      const p = [q[i], q[j], q[l]], mo = p.map(x => x[2]), hoch = Math.max(...mo), tief = Math.min(...mo); if (hoch > 1.8 * tief) continue;
      const ab = (x, y) => Math.hypot(p[x][0] - p[y][0], p[x][1] - p[y][1]), e = [0, 1, 2].reduce((x, y) => (ab((y + 1) % 3, (y + 2) % 3) > ab((x + 1) % 3, (x + 2) % 3) ? y : x));      // der Ecke liegt die längste Seite gegenüber
      const a = p[e]; let b = p[(e + 1) % 3], c = p[(e + 2) % 3]; const l1 = ab(e, (e + 1) % 3), l2 = ab(e, (e + 2) % 3), l3 = ab((e + 1) % 3, (e + 2) % 3), hy = Math.hypot(l1, l2);
      if (l1 / l2 <= 0.6 || l1 / l2 >= 1.7 || l1 < 10 * tief || l3 / hy <= 0.75 || l3 / hy >= 1.3) continue;
      if ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0) [b, c] = [c, b];
      drei.push([Math.abs(Math.log(l1 / l2)) + Math.abs(l3 / hy - 1) + hoch / tief - 1 + 6 / Math.min(...p.map(x => x[3])), [i, j, l], a, b, c]);
    }
    for (const [, t, a, b, c] of drei.sort((x, y) => x[0] - y[0]).slice(0, 60)) {                                 // die geradesten Dreiecke zuerst
      if (t.some(x => belegt.has(x))) continue;
      if (Date.now() > ende) break;
      let x = null; try { x = code(a, b, c); } catch {}                                                           // Zufallsfund, kein Code
      if (x) { t.forEach(y => belegt.add(y)); const s = Array.from(x).join(","); if (!funde.has(s)) funde.set(s, [x, a[1], a[0]]); }
    }
    if (funde.size && q.length - belegt.size < 3) break;
  }
  return [...funde.values()].sort((x, y) => Math.round(x[1] / h * 12) - Math.round(y[1] / h * 12) || x[2] - y[2]).map(x => x[0]);
}

const FORMATE = Array.from({ length: 8 }, (_, k) => { let r = k; for (let i = 0; i < 10; i++) r = (r << 1) ^ ((r >>> 9) * 0x537); return (k << 10 | r) ^ 0x5412; });
const FEST = new Map(), einsen = x => { let n = 0; for (; x; x &= x - 1) n++; return n; };
/** Matrix der dunklen Felder -> Bytes oder null */
function entziffern(m, v) {
  const s = m.length, g = (x, y) => (m[y][x] ? 1 : 0), a = [], b = [];
  for (let i = 0; i < 6; i++) a.push(g(8, i));
  a.push(g(8, 7), g(8, 8), g(7, 8)); for (let i = 9; i < 15; i++) a.push(g(14 - i, 8));
  for (let i = 0; i < 8; i++) b.push(g(s - 1 - i, 8)); for (let i = 8; i < 15; i++) b.push(g(8, s - 15 + i));
  const zahl = l => l.reduce((z, x, i) => z | x << i, 0), za = zahl(a), zb = zahl(b), ab = FORMATE.map(f => Math.min(einsen(za ^ f), einsen(zb ^ f))), maske = ab.indexOf(Math.min(...ab));
  if (ab[maske] > 3) return null;
  if (!FEST.has(v)) { const q = new Q(v); q.functions(); FEST.set(v, q.f); }
  const fest = FEST.get(v), fn = MASKS[maske], n = Math.floor(rawModules(v) / 8), cw = new Array(n).fill(0); let p = 0;
  for (let r = s - 1; r >= 1; r -= 2) {
    if (r === 6) r = 5;
    for (let q = 0; q < s; q++) for (let j = 0; j < 2; j++) { const x = r - j, y = ((r + 1) & 2) === 0 ? s - 1 - q : q; if (!fest[y][x]) { if (p < n * 8 && m[y][x] !== fn(x, y)) cw[p >> 3] |= 128 >> (p & 7); p++; } }
  }
  const nb = NUM_BLOCKS[v], ecl = ECC_PER_BLOCK[v], kurz = nb - n % nb, lang = Math.floor(n / nb), bl = Array.from({ length: nb }, () => []); p = 0;
  for (let i = 0; i <= lang; i++) for (let j = 0; j < nb; j++) if (i !== lang - ecl || j >= kurz) bl[j].push(cw[p++]);                  // die kurzen Blöcke haben ein Datenwort weniger
  const d = []; for (const x of bl) { const r = reparieren(x, ecl); if (!r) return null; d.push(...r.slice(0, -ecl)); }
  let o = 0; const les = k => { let z = 0; for (let i = 0; i < k; i++, o++) z = z * 2 + (o >> 3 < d.length ? d[o >> 3] >> (7 - (o & 7)) & 1 : 0); return z; }, aus = [];
  while (o + 4 <= d.length * 8) {
    const art = les(4); if (!art) break; if (art !== 4) return null;                                          // nur Byte-Modus (so schreibt ihn qr.js)
    const menge = les(v <= 9 ? 8 : 16); if (o + 8 * menge > d.length * 8) return null;
    for (let i = 0; i < menge; i++) aus.push(les(8));
  }
  return aus.length ? Uint8Array.from(aus) : null;
}

/** Alle Texte in einem Bild; rgba wie von getImageData (durchsichtig = weiß) */
export function texte(rgba, w, h) {
  const g = new Float32Array(w * h); for (let i = 0, j = 0; i < g.length; i++, j += 4) g[i] = (rgba[j] * 0.299 + rgba[j + 1] * 0.587 + rgba[j + 2] * 0.114) * rgba[j + 3] / 255 + 255 - rgba[j + 3];
  return finden(g, w, h).flatMap(b => { try { return [new TextDecoder("utf-8", { fatal: true }).decode(b)]; } catch { return []; } });
}
