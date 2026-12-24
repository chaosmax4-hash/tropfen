// Fehlerschutz für Dateien (.trpf Version 4) – Byte für Byte wie tropfen/core/fehlerschutz.py, dort steht auch der Aufbau. Er liegt als Hülle
// um die fertig verschlüsselte Datei (S1 → S2 → S3), kennt keinen Schlüssel und stellt kaputte Stellen wieder her: Reed-Solomon über GF(2^8),
// 30 Reihen Inhalt und je nach Stufe 6 bis 60 Reihen Zusatz; aus beliebigen 30 davon entsteht der Inhalt wieder.
const K = 30, TEIL = 4092, SPALTEN = 64, VOLL = K * TEIL * SPALTEN, KOPF = 32;
export const STUFEN = { 1: ["5/6", 6], 2: ["3/4", 10], 3: ["2/3", 15], 4: ["1/2", 30], 5: ["1/3", 60] };
export const STANDARD = 1;                                              // Web-App und Plugin fangen damit an; 0 = aus
export const WAHL = [[0, "aus"], [1, "5/6 – 20 % größer (Standard)"], [2, "3/4 – 33 % größer"], [3, "2/3 – 50 % größer"], [4, "1/2 – doppelt so groß"], [5, "1/3 – dreimal so groß"]];
const KAPUTT = "Tropfen-Datei: Der Fehlerschutz ist nicht mehr lesbar (Anfang und Ende beschädigt).";

// ---- Rechnen in GF(2^8), Polynom 0x11D
const EXP = new Uint8Array(510), LOG = new Uint8Array(256);
for (let i = 0, x = 1; i < 255; i++) { EXP[i] = EXP[i + 255] = x; LOG[x] = i; x = (x << 1) ^ (x & 0x80 ? 0x11D : 0); }
const mal = (a, b) => (a && b ? EXP[LOG[a] + LOG[b]] : 0), kehrwert = a => EXP[255 - LOG[a]], faktor = (j, i) => kehrwert((K + j) ^ i);
const TAB = []; const tabelle = c => TAB[c] || (TAB[c] = Uint8Array.from({ length: 256 }, (_, x) => mal(c, x)));
/** ziel ^= c · quelle */
function dazu(ziel, c, quelle) {
  if (!c) return;
  const n = ziel.length;
  if (c === 1) { for (let x = 0; x < n; x++) ziel[x] ^= quelle[x]; return; }
  const t = tabelle(c); for (let x = 0; x < n; x++) ziel[x] ^= t[quelle[x]];
}
/** Kehrmatrix (Gauß–Jordan); die Matrizen hier sind Ausschnitte einer Cauchy-Matrix und immer umkehrbar */
function loesen(a) {
  const n = a.length, m = a.map((z, i) => [...z, ...z.map((_, j) => +(i === j))]);
  for (let s = 0; s < n; s++) {
    let p = s; while (!m[p][s]) p++; [m[s], m[p]] = [m[p], m[s]];
    const f = kehrwert(m[s][s]); m[s] = m[s].map(x => mal(f, x));
    for (let z = 0; z < n; z++) { const g = m[z][s]; if (z !== s && g) m[z] = m[z].map((x, q) => x ^ mal(g, m[s][q])); }
  }
  return m.map(z => z.slice(n));
}
// ---- CRC-32 (wie zlib.crc32: mit Startwert)
const CRC = Uint32Array.from({ length: 256 }, (_, i) => { for (let k = 0; k < 8; k++) i = i & 1 ? 0xEDB88320 ^ (i >>> 1) : i >>> 1; return i >>> 0; });
function crc32(b, start = 0) { let c = ~start; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return ~c >>> 0; }
const kopfTeil = (nr, zahl) => { const b = new Uint8Array(12), v = new DataView(b.buffer); v.setUint32(0, Math.floor(nr / 2 ** 32)); v.setUint32(4, nr >>> 0); v.setUint32(8, zahl); return b; };
const startwert = (nr, platz) => crc32(kopfTeil(nr, platz));

// ---- Maße und Köpfe
function masse(laenge) { const d = Math.max(1, Math.ceil(laenge / (K * TEIL))); return [d, Math.ceil(laenge / (K * d))]; }
function abschnittGroesse(laenge, stufe) { const [d, n] = masse(laenge); return 2 * KOPF + (K + STUFEN[stufe][1]) * d * (n + 4); }
/** So groß wird eine Datei mit diesem Inhalt (für die Anzeige vorher). */
export function groesseMit(inhalt, stufe) {
  if (!stufe) return inhalt;
  const voll = Math.floor(inhalt / VOLL), rest = inhalt % VOLL;
  return voll * abschnittGroesse(VOLL, stufe) + (rest || !voll ? abschnittGroesse(rest, stufe) : 0);
}
function kopf(stufe, nr, laenge, letzter) {
  const b = new Uint8Array(KOPF); b.set([0x54, 0x52, 0x50, 0x46, 4, stufe, letzter ? 1 : 0, 0]); b.set(kopfTeil(nr, laenge), 8);
  new DataView(b.buffer).setUint32(28, crc32(b.subarray(0, 28))); return b;
}
function kopfLesen(b, wo) {
  if (wo < 0 || wo + KOPF > b.length || b[wo] !== 0x54 || b[wo + 1] !== 0x52 || b[wo + 2] !== 0x50 || b[wo + 3] !== 0x46 || b[wo + 4] !== 4) return null;
  const v = new DataView(b.buffer, b.byteOffset + wo, KOPF);
  if (v.getUint32(28) !== crc32(b.subarray(wo, wo + 28)) || !STUFEN[b[wo + 5]] || v.getUint32(16) > VOLL) return null;
  return { stufe: b[wo + 5], nr: v.getUint32(8) * 2 ** 32 + v.getUint32(12), laenge: v.getUint32(16) };
}

/** Hülle dazutun: Bytes → Bytes (Stufe 1–5) */
export function schuetzen(b, stufe) {
  if (!STUFEN[stufe]) throw new Error("Fehlerschutz: diese Stufe gibt es nicht.");
  const m = STUFEN[stufe][1], aus = new Uint8Array(groesseMit(b.length, stufe)); let wo = 0;
  for (let nr = 0, ab = 0; nr === 0 || ab < b.length; nr++, ab += VOLL) {
    const inhalt = b.subarray(ab, ab + VOLL), [d, n] = masse(inhalt.length), reihe = d * n, daten = [];
    for (let i = 0; i < K; i++) { const r = new Uint8Array(reihe); r.set(inhalt.subarray(i * reihe, (i + 1) * reihe)); daten.push(r); }
    const h = kopf(stufe, nr, inhalt.length, ab + VOLL >= b.length); aus.set(h, wo); wo += KOPF;
    const v = new DataView(aus.buffer);
    for (let j = 0; j < K + m; j++) {
      let r = daten[j]; if (j >= K) { r = new Uint8Array(reihe); for (let i = 0; i < K; i++) dazu(r, faktor(j - K, i), daten[i]); }
      for (let s = 0; s < d; s++) { const t = r.subarray(s * n, (s + 1) * n); aus.set(t, wo); v.setUint32(wo + n, crc32(t, startwert(nr, j * d + s))); wo += n + 4; }
    }
    aus.set(h, wo); wo += KOPF;
  }
  return aus;
}

/** Hat diese Datei Fehlerschutz? Auch, wenn ihr Anfang kaputt ist. */
export function erkennen(b) {
  if (b.length >= 5 && b[0] === 0x54 && b[1] === 0x52 && b[2] === 0x50 && b[3] === 0x46 && b[4] >= 1 && b[4] <= 4) return b[4] === 4;
  return !!stufeFinden(b);
}
function stufeFinden(b) {                                               // aus dem ersten Kopf, dem letzten – oder dem zweiten Abschnitt
  for (const wo of [0, b.length - KOPF, ...Object.keys(STUFEN).flatMap(s => [abschnittGroesse(VOLL, s), abschnittGroesse(VOLL, s) - KOPF])]) { const k = kopfLesen(b, wo); if (k) return k.stufe; }
  return 0;
}

/** Hülle abnehmen und reparieren: {inhalt, stufe, repariert, offen} (Anzahl Teile; an offenen Stellen stehen Nullen) */
export function abnehmen(b) {
  const stufe = stufeFinden(b); if (!stufe) throw new Error(KAPUTT);
  const m = STUFEN[stufe][1], voll = abschnittGroesse(VOLL, stufe), zahl = Math.max(1, Math.ceil(b.length / voll)), teile = []; let kaputt = 0, offen = 0;
  for (let nr = 0; nr < zahl; nr++) {
    const wo = nr * voll, da = Math.min(voll, b.length - wo), laenge = laengeVon(b, nr, zahl, wo, da, m), [d, n] = masse(laenge), reihe = d * n, daten = [], heil = [], v = new DataView(b.buffer, b.byteOffset, b.byteLength);
    let schlecht = 0;
    for (let j = 0; j < K + m; j++) {
      const r = new Uint8Array(reihe), gut = [];
      for (let s = 0; s < d; s++) {
        const p = wo + KOPF + (j * d + s) * (n + 4), t = b.subarray(p, p + n), g = p + n + 4 <= b.length && v.getUint32(p + n) === crc32(t, startwert(nr, j * d + s));
        gut.push(g); if (g) r.set(t, s * n); else schlecht++;
      }
      heil.push(gut); daten.push(r);
    }
    kaputt += schlecht;
    if (schlecht && n) for (let s = 0; s < d; s++) {
      const fehlt = [], ist = [], zusatz = []; for (let i = 0; i < K; i++) (heil[i][s] ? ist : fehlt).push(i);
      if (!fehlt.length) continue;
      for (let j = 0; j < m && zusatz.length < fehlt.length; j++) if (heil[K + j][s]) zusatz.push(j);
      if (zusatz.length < fehlt.length) { offen += fehlt.length; continue; }
      const sp = i => daten[i].subarray(s * n, (s + 1) * n), rest = zusatz.map(j => { const r = sp(K + j).slice(); for (const i of ist) dazu(r, faktor(j, i), sp(i)); return r; });
      loesen(zusatz.map(j => fehlt.map(i => faktor(j, i)))).forEach((z, x) => { const r = sp(fehlt[x]); z.forEach((c, y) => dazu(r, c, rest[y])); });
    }
    const inhalt = new Uint8Array(K * reihe); for (let i = 0; i < K; i++) inhalt.set(daten[i], i * reihe);
    teile.push(inhalt.subarray(0, laenge));
  }
  const aus = new Uint8Array(teile.reduce((x, t) => x + t.length, 0)); let p = 0; for (const t of teile) { aus.set(t, p); p += t.length; }
  return { inhalt: aus, stufe, repariert: kaputt - offen, offen };
}
/** Länge des Inhalts im Abschnitt: aus einem der beiden Köpfe, sonst aus der Größe (alle außer dem letzten sind voll) */
function laengeVon(b, nr, zahl, wo, da, m) {
  let k = kopfLesen(b, wo); if (k && k.nr === nr) return k.laenge;
  if (nr < zahl - 1) return VOLL;
  k = kopfLesen(b, b.length - KOPF); if (k && k.nr === nr) return k.laenge;
  for (let d = 1; d <= SPALTEN; d++) {                                  // beide Köpfe kaputt: Welche Maße ergeben genau diese Größe?
    const n = (da - 2 * KOPF) / ((K + m) * d) - 4;
    if (Number.isInteger(n) && n > 0 && n <= TEIL) { const [x, y] = masse(K * d * n); if (x === d && y === n) return K * d * n; }
  }
  throw new Error(KAPUTT);
}
