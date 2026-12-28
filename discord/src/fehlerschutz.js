// Fehlerschutz für Dateien (.trpf Version 4) – Byte für Byte wie tropfen/core/fehlerschutz.py, dort steht auch der Aufbau. Er liegt als Hülle
// um die fertig verschlüsselte Datei (S1 → S2 → S3), kennt keinen Schlüssel und stellt kaputte Stellen wieder her: Reed-Solomon über GF(2^8),
// 30 Reihen Inhalt und je nach Stufe 6 bis 60 Reihen Zusatz; aus beliebigen 30 davon entsteht der Inhalt wieder.
import { crc32 } from "./crc.js";
import { Quelle, verbinden } from "./quelle.js";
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

let RECHNER = null;
/** Die Zusatz-Reihen rechnet, wenn er da ist, der Rechenkern (wasm/tcore.c rs_zusatz; core.js initCore meldet ihn an) – sonst JavaScript, mit demselben Ergebnis */
export const rechner = f => { RECHNER = f; };
function zusatzReihen(daten, reihe, m) {
  if (RECHNER && reihe) return RECHNER(daten, reihe, m, Uint8Array.from({ length: m * K }, (_, x) => faktor(Math.floor(x / K), x % K)));
  const aus = new Uint8Array(m * reihe); for (let j = 0; j < m; j++) for (let i = 0; i < K; i++) dazu(aus.subarray(j * reihe, (j + 1) * reihe), faktor(j, i), daten.subarray(i * reihe, (i + 1) * reihe)); return aus;
}
/** Ein Abschnitt der Hülle: Kopf, 30 Reihen Inhalt, m Reihen Zusatz, noch einmal der Kopf */
function abschnitt(inhalt, nr, letzter, stufe) {
  const m = STUFEN[stufe][1], aus = new Uint8Array(abschnittGroesse(inhalt.length, stufe)), v = new DataView(aus.buffer), [d, n] = masse(inhalt.length), reihe = d * n, daten = new Uint8Array(K * reihe); let wo = KOPF;
  daten.set(inhalt); const zusatz = zusatzReihen(daten, reihe, m), h = kopf(stufe, nr, inhalt.length, letzter); aus.set(h);
  for (let j = 0; j < K + m; j++) {
    const r = j < K ? daten.subarray(j * reihe, (j + 1) * reihe) : zusatz.subarray((j - K) * reihe, (j - K + 1) * reihe);
    for (let s = 0; s < d; s++) { const t = r.subarray(s * n, (s + 1) * n); aus.set(t, wo); v.setUint32(wo + n, crc32(t, startwert(nr, j * d + s))); wo += n + 4; }
  }
  aus.set(h, wo); return aus;
}
/** Hülle im Datenstrom: dazu(Bytes) so oft man will, dann ende(). ziel: bekommt die fertigen Abschnitte (Ausgabe aus quelle.js) */
export class Huelle {
  constructor(stufe, ziel) { if (!STUFEN[stufe]) throw new Error("Fehlerschutz: diese Stufe gibt es nicht."); this.stufe = stufe; this.ziel = ziel; this.b = new Uint8Array(VOLL); this.n = this.nr = 0; }
  dazu(b) { for (let p = 0; p < b.length;) { if (this.n === VOLL) this.raus(false); const m = Math.min(VOLL - this.n, b.length - p); this.b.set(b.subarray(p, p + m), this.n); this.n += m; p += m; } }
  raus(letzter) { this.ziel.dazu(abschnitt(this.b.subarray(0, this.n), this.nr++, letzter, this.stufe)); this.n = 0; }
  ende() { this.raus(true); }
}
/** Hülle dazutun: Bytes → Bytes (Stufe 1–5) */
export function schuetzen(b, stufe) { const teile = [], h = new Huelle(stufe, { dazu: x => teile.push(x) }); h.dazu(b); h.ende(); return verbinden(teile); }

/** Wo ein Kopf stehen kann: vorn, hinten – oder am zweiten Abschnitt */
const stellen = lang => [0, lang - KOPF, ...Object.keys(STUFEN).flatMap(s => [abschnittGroesse(VOLL, s), abschnittGroesse(VOLL, s) - KOPF])];

/** Inhalt einer Datei mit Fehlerschutz, lesbar an jeder Stelle (wie Quelle in quelle.js): entschützt und repariert wird Abschnitt für Abschnitt. repariert und
 *  offen zählen die kaputten Teile der Abschnitte, die schon gelesen sind; an offenen Stellen stehen Nullen. */
export class Geschuetzt {
  /** → Geschuetzt oder null, wenn die Datei keinen Fehlerschutz hat (das zeigt sich auch, wenn ihr Anfang kaputt ist) */
  static async von(q) {
    const b = await q.lesen(0, 5), tropfen = b.length >= 5 && b[0] === 0x54 && b[1] === 0x52 && b[2] === 0x50 && b[3] === 0x46 && b[4] >= 1 && b[4] <= 4; if (tropfen && b[4] !== 4) return null;
    for (const wo of stellen(q.laenge)) { const k = wo >= 0 && kopfLesen(await q.lesen(wo, KOPF), 0); if (k) return new Geschuetzt(q, k.stufe)._masse(); }
    if (tropfen) throw new Error(KAPUTT); return null;
  }
  constructor(q, stufe) { this.q = q; this.stufe = stufe; this.voll = abschnittGroesse(VOLL, stufe); this.zahl = Math.max(1, Math.ceil(q.laenge / this.voll)); this.repariert = this.offen = 0; this.da = new Map(); this.gezaehlt = new Set(); }
  async _masse() { const wo = (this.zahl - 1) * this.voll; this.letzte = laengeVon(await this.q.lesen(wo, KOPF), await this.q.lesen(Math.max(0, this.q.laenge - KOPF), KOPF), this.zahl - 1, this.zahl, this.q.laenge - wo, STUFEN[this.stufe][1]); this.laenge = (this.zahl - 1) * VOLL + this.letzte; return this; }
  async abschnitt(nr) {
    let a = this.da.get(nr); if (a) return a;
    const r = abschnittLesen(await this.q.lesen(nr * this.voll, this.voll), nr, nr === this.zahl - 1 ? this.letzte : VOLL, this.stufe); a = r.inhalt;
    if (!this.gezaehlt.has(nr)) { this.gezaehlt.add(nr); this.repariert += r.kaputt - r.offen; this.offen += r.offen; }
    this.da.set(nr, a); if (this.da.size > 2) this.da.delete(this.da.keys().next().value); return a;
  }
  async lesen(ab, n) {
    const teile = []; n = Math.min(n, this.laenge - ab);
    while (n > 0) { const nr = Math.floor(ab / VOLL), s = (await this.abschnitt(nr)).subarray(ab - nr * VOLL, ab - nr * VOLL + n); if (!s.length) break; teile.push(s); ab += s.length; n -= s.length; }
    return verbinden(teile.length ? teile : [new Uint8Array(0)]);
  }
  /** Alle Abschnitte ansehen: danach stimmen repariert und offen für die ganze Datei */
  async alles(fort = null) { for (let nr = 0; nr < this.zahl; nr++) { if (!this.gezaehlt.has(nr)) await this.abschnitt(nr); if (fort) fort((nr + 1) / this.zahl); } return this; }
}
/** Hat diese Datei (Bytes) Fehlerschutz? Auch, wenn ihr Anfang kaputt ist. */
export function erkennen(b) {
  if (b.length >= 5 && b[0] === 0x54 && b[1] === 0x52 && b[2] === 0x50 && b[3] === 0x46 && b[4] >= 1 && b[4] <= 4) return b[4] === 4;
  return stellen(b.length).some(wo => kopfLesen(b, wo));
}
/** Hülle abnehmen und reparieren: Bytes → {inhalt, stufe, repariert, offen} */
export async function abnehmen(b) {
  const g = await Geschuetzt.von(new Quelle(b)); if (!g) throw new Error(KAPUTT);
  const teile = []; for (let nr = 0; nr < g.zahl; nr++) teile.push(await g.abschnitt(nr)); return { inhalt: verbinden(teile), stufe: g.stufe, repariert: g.repariert, offen: g.offen };
}

/** Ein Abschnitt (b, am Ende vielleicht abgeschnitten) → {inhalt, kaputt, offen}: so viele Teile waren kaputt, so viele ließen sich nicht mehr ausrechnen */
function abschnittLesen(b, nr, laenge, stufe) {
  const m = STUFEN[stufe][1], [d, n] = masse(laenge), reihe = d * n, daten = [], heil = [], v = new DataView(b.buffer, b.byteOffset, b.byteLength); let offen = 0;
  let schlecht = 0;
  for (let j = 0; j < K + m; j++) {
    const r = new Uint8Array(reihe), gut = [];
    for (let s = 0; s < d; s++) {
      const p = KOPF + (j * d + s) * (n + 4), t = b.subarray(p, p + n), g = p + n + 4 <= b.length && v.getUint32(p + n) === crc32(t, startwert(nr, j * d + s));
      gut.push(g); if (g) r.set(t, s * n); else schlecht++;
    }
    heil.push(gut); daten.push(r);
  }
  if (schlecht && n) for (let s = 0; s < d; s++) {
    const fehlt = [], ist = [], zusatz = []; for (let i = 0; i < K; i++) (heil[i][s] ? ist : fehlt).push(i);
    if (!fehlt.length) continue;
    for (let j = 0; j < m && zusatz.length < fehlt.length; j++) if (heil[K + j][s]) zusatz.push(j);
    if (zusatz.length < fehlt.length) { offen += fehlt.length; continue; }
    const sp = i => daten[i].subarray(s * n, (s + 1) * n), rest = zusatz.map(j => { const r = sp(K + j).slice(); for (const i of ist) dazu(r, faktor(j, i), sp(i)); return r; });
    loesen(zusatz.map(j => fehlt.map(i => faktor(j, i)))).forEach((z, x) => { const r = sp(fehlt[x]); z.forEach((c, y) => dazu(r, c, rest[y])); });
  }
  const inhalt = new Uint8Array(K * reihe); for (let i = 0; i < K; i++) inhalt.set(daten[i], i * reihe);
  return { inhalt: inhalt.subarray(0, laenge), kaputt: schlecht, offen };
}
/** Länge des Inhalts im Abschnitt: aus einem der beiden Köpfe, sonst aus der Größe (alle außer dem letzten sind voll) */
function laengeVon(vorn, hinten, nr, zahl, da, m) {
  let k = kopfLesen(vorn, 0); if (k && k.nr === nr) return k.laenge;
  if (nr < zahl - 1) return VOLL;
  k = kopfLesen(hinten, 0); if (k && k.nr === nr) return k.laenge;
  for (let d = 1; d <= SPALTEN; d++) {                                  // beide Köpfe kaputt: Welche Maße ergeben genau diese Größe?
    const n = (da - 2 * KOPF) / ((K + m) * d) - 4;
    if (Number.isInteger(n) && n > 0 && n <= TEIL) { const [x, y] = masse(K * d * n); if (x === d && y === n) return K * d * n; }
  }
  throw new Error(KAPUTT);
}
