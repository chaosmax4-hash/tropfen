// (3.9.7) In ein offenes Tropfen-Laufwerk hineinsehen, ohne es einzuhängen – Zwilling von tropfen/laufwerk/inhalt.py und fremde.py (Aufbau, Regeln und
// Begründungen stehen dort). exFAT und FAT lesen und schreiben, NTFS und ext2/3/4 nur lesen. Läuft im Rechen-Thread (worker.js), ganz ohne Warten: Gelesen
// wird über einen Träger mit lesen(ab, n) und schreiben(ab, daten) (lwdatei.js). Beide Fassungen werden an denselben Laufwerken geprüft
// (tests/vectors/dateisysteme.json, laufwerk_datei.json).
import { crc32 } from "./crc.js";
import { cat, TropfenError } from "./core.js";
import { GROSS_B64 } from "./inhalt_gross.js";
import pako from "pako";

export const KAPUTT = "Das Dateisystem auf diesem Laufwerk ist beschädigt. Bitte zuerst prüfen lassen (chkdsk).";
const UNSAUBER = "Dieses Laufwerk wurde nicht sauber getrennt. Die neuesten Änderungen fehlen hier vielleicht.";
const VOLL = "In diesem Laufwerk ist nicht genug Platz.", ZU_VIELE = "Dieser Ordner hat zu viele Einträge.";
const ORDNER_MAX = 64 * 2 ** 20, TIEFE_MAX = 100;
export const BLOCK = 4 * 2 ** 20;
const VERBOTEN = '"*/:<>?\\|', SYSTEMORDNER = new Set(["$recycle.bin", "system volume information", ".trashes", ".spotlight-v100", ".fseventsd", "lost+found", "found.000"]);
const fehler = (s = KAPUTT) => new TropfenError(s, "input");
/** Zahlen aus fremden Bytes: außerhalb des Bereichs heißt „beschädigt“, nie undefined */
const da = (b, o, n) => { if (!(o >= 0) || o + n > b.length) throw fehler(); };
const u8 = (b, o) => { da(b, o, 1); return b[o]; };
const u16 = (b, o) => { da(b, o, 2); return b[o] | b[o + 1] << 8; };
const u32 = (b, o) => { da(b, o, 4); return (b[o] | b[o + 1] << 8 | b[o + 2] << 16 | b[o + 3] << 24) >>> 0; };
const u64 = (b, o) => { const v = u32(b, o) + u32(b, o + 4) * 2 ** 32; return v; };
const set16 = (b, o, v) => { b[o] = v; b[o + 1] = v >>> 8; };
const set32 = (b, o, v) => { b[o] = v; b[o + 1] = v >>> 8; b[o + 2] = v >>> 16; b[o + 3] = v >>> 24; };
const set64 = (b, o, v) => { set32(b, o, v % 2 ** 32 >>> 0); set32(b, o + 4, Math.floor(v / 2 ** 32)); };
const hoch = (a, b) => Math.ceil(a / b);
const TD16 = new TextDecoder("utf-16le"), TD8 = new TextDecoder("utf-8");
const text16 = b => { let s = ""; for (let i = 0; i + 1 < b.length; i += 2) s += String.fromCharCode(b[i] | b[i + 1] << 8); return s; };      // ohne Prüfung: halbe Zeichenpaare bleiben, wie sie sind
const bytes16 = s => { const b = new Uint8Array(2 * s.length); for (let i = 0; i < s.length; i++) set16(b, 2 * i, s.charCodeAt(i)); return b; };
const ascii = (b, a, e) => String.fromCharCode(...b.subarray(a, e));
const gleichB = (b, o, t) => { for (let i = 0; i < t.length; i++) if (b[o + i] !== t.charCodeAt(i)) return false; return true; };

export function dateisystem(b) {
  if (gleichB(b, 3, "NTFS    ")) return "NTFS";
  if (gleichB(b, 3, "EXFAT   ")) return "exFAT";
  if (gleichB(b, 82, "FAT32") || gleichB(b, 54, "FAT12") || gleichB(b, 54, "FAT16")) return "FAT";
  if (b.length >= 1104 && b[1080] === 0x53 && b[1081] === 0xef && b[1100] < 2 && !b[1101] && !b[1102] && !b[1103]) return "ext";
  return "";
}

// ---------------------------------------------------------------- Zugriff auf den Datenbereich
/** t: {bs, groesse, nurLesen, lesen(ab, n), schreiben(ab, daten)} – ab und n beliebig; t rechnet auf ganze Sektoren um */
class Partition {
  constructor(t) { this.t = t; this.bs = t.bs; this.groesse = t.groesse; this.nurLesen = !!t.nurLesen; this.merk = new Map(); }
  roh(ab, n) {
    if (!(ab >= 0 && n >= 0 && ab + n <= this.groesse)) throw fehler();
    if (!n) return new Uint8Array(0);
    const bs = this.bs, a = Math.floor(ab / bs) * bs, e = hoch(ab + n, bs) * bs, b = this.t.lesen(a, e - a);
    return b.subarray(ab - a, ab - a + n);
  }
  lesen(ab, n) {
    if (!(ab >= 0 && n >= 0 && ab + n <= this.groesse)) throw fehler();
    const S = 65536, aus = new Uint8Array(n); let p = 0;
    while (p < n) {
      const i = Math.floor((ab + p) / S), o = ab + p - i * S; let b = this.merk.get(i);
      if (b) this.merk.delete(i); else b = this.roh(i * S, Math.min(S, this.groesse - i * S)).slice();
      this.merk.set(i, b); if (this.merk.size > 256) this.merk.delete(this.merk.keys().next().value);
      const m = Math.min(n - p, b.length - o); aus.set(b.subarray(o, o + m), p); p += m;
    }
    return aus;
  }
  schreiben(ab, d) {
    const n = d.length, bs = this.bs;
    if (this.nurLesen) throw fehler("Dieses Laufwerk ist nur zum Lesen geöffnet.");
    if (!(ab >= 0 && ab + n <= this.groesse)) throw fehler();
    if (!n) return;
    const a = Math.floor(ab / bs) * bs, e = hoch(ab + n, bs) * bs;
    if (a !== ab || e !== ab + n) d = cat(this.roh(a, ab - a), d, this.roh(ab + n, e - ab - n));
    this.t.schreiben(a, d);
    for (let i = Math.floor(a / 65536); i * 65536 < e; i++) this.merk.delete(i);
  }
}

// ---------------------------------------------------------------- Gemeinsames
export class Eintrag {
  constructor(name, ordner, groesse, zeit, nr, mehr) { Object.assign(this, { name, ordner, groesse, zeit, nr, verborgen: false, verweis: "", zusammen: false, gueltig: groesse, lagen: null, eltern: null, attribute: 0, extra: null }, mehr); }
  get pfad() { const t = []; for (let e = this; e && e.eltern; e = e.eltern) t.unshift(e.name); return t.join("/"); }
}
const vergleich = (a, b) => (a.ordner === b.ordner ? 0 : a.ordner ? -1 : 1) || (a.name.toLowerCase() < b.name.toLowerCase() ? -1 : a.name.toLowerCase() > b.name.toLowerCase() ? 1 : a.name < b.name ? -1 : 1);

class Dateisystem {
  constructor(p) { this.p = p; this.name = ""; this.art = ""; this.schreibbar = false; this.warnung = ""; this.kaputt = 0; this.wurzel = new Eintrag("", true, 0, 0, 0); }
  schluessel(name) { return grossSchreiben(name, standard()); }
  gleich(a, b) { return this.schluessel(a) === this.schluessel(b); }
  liste(o = this.wurzel, alles = false) {
    if (!o.ordner) throw fehler("Das ist kein Ordner.");
    return this.lesenOrdner(o).filter(e => alles || !e.verborgen).sort(vergleich);
  }
  finden(pfad) {
    let e = this.wurzel;
    for (const t of pfad.replace(/\\/g, "/").split("/").filter(x => x && x !== ".")) {
      const alle = e.ordner ? this.liste(e, true) : [], d = alle.find(x => x.name === t) || alle.find(x => this.gleich(x.name, t));
      if (!d) throw fehler(`In diesem Laufwerk gibt es das nicht: ${pfad}`);
      e = d;
    }
    return e;
  }
  inhalt(e) { return cat(...this.strom(e)); }
  *baum(e, tiefe = 0) {
    yield e;
    if (!e.ordner || e.verweis) return;
    if (tiefe >= TIEFE_MAX) throw fehler("Hier liegen zu viele Ordner ineinander.");
    for (const x of this.liste(e, true)) yield* this.baum(x, tiefe + 1);
  }
  get frei() { return 0; }
  get platz() { return this.p.groesse; }
  nurLesenGrund() {
    if (this.p.nurLesen) return "Dieses Laufwerk ist nur zum Lesen geöffnet.";
    return this.schreibbar ? "" : `In ein Laufwerk mit ${this.art} schreibt Tropfen nur, wenn es eingebunden ist. Ansehen und Herausholen geht.`;
  }
}

// ---------------------------------------------------------------- Zeit und Namen
/** FAT-Zeit (32 Bit) → Sekunden seit 1970, 0 = steht nicht da; utc: Abstand zur Weltzeit in Viertelstunden (exFAT) */
function ausDos(w, h = 0, utc = 0) {
  if (!w) return 0;
  const t = [1980 + (w >>> 25), (w >>> 21 & 15) - 1, w >>> 16 & 31, w >>> 11 & 31, w >>> 5 & 63, (w & 31) * 2];
  if (t[1] < 0 || t[1] > 11) return 0;
  if (utc & 0x80) { const v = utc & 0x7f; return Math.max(0, Date.UTC(...t) / 1000 - (v & 0x40 ? v - 128 : v) * 900 + h / 100); }
  return Math.max(0, new Date(...t).getTime() / 1000 + h / 100) || 0;
}
function nachDos(s) {
  let d = new Date((s || 0) * 1000), j = d.getFullYear();
  if (!(j >= 1980 && j <= 2107)) { d = new Date(1980, 0, 1); j = 1980; }
  const w = ((j - 1980) << 25 | (d.getMonth() + 1) << 21 | d.getDate() << 16 | d.getHours() << 11 | d.getMinutes() << 5 | d.getSeconds() >> 1) >>> 0;
  return [w, d.getSeconds() % 2 * 100 + Math.floor(d.getMilliseconds() / 10), 0x80 | Math.round(-d.getTimezoneOffset() / 15) & 0x7f];
}
export function nameHinein(name) {
  let x = "";
  for (const c of name) x += c.codePointAt(0) < 32 || VERBOTEN.includes(c) ? "_" : c;
  x = x.replace(/[. ]+$/, "") || "_";
  if (x.length > 255) {
    const i = x.lastIndexOf("."); let stamm = i > 0 ? x.slice(0, i) : x, ext = i > 0 ? x.slice(i) : "";
    if (ext.length > 24) { stamm = x; ext = ""; }
    let a = Array.from(stamm); while (a.join("").length + ext.length > 255) a = a.slice(0, -1);
    x = a.join("").replace(/[. ]+$/, "") + ext;
  }
  return x;
}
export function nummeriert(name, belegt) {
  if (!belegt(name)) return name;
  const i = name.lastIndexOf("."), stamm = i > 0 ? name.slice(0, i) : name, ext = i > 0 ? name.slice(i) : "";
  for (let n = 2; ; n++) {
    const neu = ` (${n})${ext}`; let a = Array.from(stamm); while (a.join("").length + neu.length > 255) a = a.slice(0, -1);
    if (!belegt(a.join("") + neu)) return a.join("") + neu;
  }
}

// Groß- und Kleinschreibung: Tabelle der exFAT-Beschreibung (inhalt.py GROSS)
let ROH = null, STD = null;
const grosstabelle = () => ROH ||= pako.inflate(Uint8Array.from(atob(GROSS_B64), c => c.charCodeAt(0)));
function grossListe(roh) {
  const aus = new Uint16Array(65536); let p = 0;
  for (let i = 0; i + 1 < roh.length && p < 65536; i += 2) {
    const w = u16(roh, i);
    if (w === 0xffff && i + 3 < roh.length) { let n = u16(roh, i + 2); i += 2; while (n-- && p < 65536) { aus[p] = p; p++; } } else aus[p++] = w;
  }
  while (p < 65536) { aus[p] = p; p++; }
  return aus;
}
const standard = () => STD ||= grossListe(grosstabelle());
const grossSchreiben = (s, g) => { let o = ""; for (let i = 0; i < s.length; i++) o += String.fromCharCode(g[s.charCodeAt(i)]); return o; };

// ---------------------------------------------------------------- FAT und exFAT
class Stand { constructor(eintraege, schluessel, ende) { this.eintraege = eintraege; this.namen = new Map(eintraege.map(e => [schluessel(e.name), e])); this.ende = ende; this.kurz = new Set(eintraege.map(e => e.extra)); } }

class Cluster extends Dateisystem {
  constructor(p) { super(p); this.schreibbar = true; this.haufen = this.c = this.anzahl = 0; this._belegt = null; this.freie = 0; this.hinweis = 0; this.offen = 0; this.unsauber = false; this.staende = new Map(); this.grenze = null; }
  /** Ab diesem Byte liegt ein Geheimfach: Dorthin kommt nichts Neues, und als frei zählt es nicht (2 in der Liste, nur im Arbeitsspeicher) */
  schuetzen(ab) { this.grenze = Math.max(0, Math.floor((ab - this.haufen) / this.c)); this.zusperren(this.grenze, this.belegt.length); }
  zusperren(a, e) { const b = this.belegt; for (let i = a; i < e; i++) if (!b[i]) { b[i] = 2; this.freie--; } }
  get belegt() { if (!this._belegt) { this._belegt = this.belegung(); this.freie = 0; for (const x of this._belegt) this.freie += !x; } return this._belegt; }
  get frei() { return this.belegt && this.freie * this.c; }
  get platz() { return this.anzahl * this.c; }
  byte(nr) { return this.haufen + (nr - 2) * this.c; }
  laeufe(nr, anzahl = null, zusammen = false) {
    if (anzahl === 0) return [];
    const grenze = anzahl === null ? this.anzahl : anzahl, ende = this.anzahl + 2;
    if (grenze > this.anzahl || !(nr >= 2 && nr < ende)) throw fehler();
    if (zusammen) { if (nr + anzahl > ende) throw fehler(); return [[nr, anzahl]]; }
    const aus = []; let n = 0;
    for (;;) {
      const l = aus[aus.length - 1];
      if (l && l[0] + l[1] === nr) l[1]++; else aus.push([nr, 1]);
      if (++n === anzahl) return aus;
      nr = this.naechster(nr);
      if (!nr && anzahl === null) return aus;
      if (n >= grenze || !(nr >= 2 && nr < ende)) throw fehler();
    }
  }
  suchen(n, nach = 0) {
    const b = this.belegt, aus = [];
    if (n <= 0) return aus;
    if (n > this.freie) throw fehler(VOLL);
    const frei = (i) => { for (let k = 0; k < n; k++) if (i + k >= b.length || b[i + k]) return k; return n; };
    if (nach && frei(nach - 1) === n) return [[nach + 1, n]];
    for (const start of [this.hinweis, 0]) {
      for (let i = b.indexOf(0, start); i >= 0 && i + n <= b.length;) {
        const k = frei(i);
        if (k === n) { this.hinweis = i + n; return [[i + 2, n]]; }
        i = b.indexOf(0, i + k + 1);
      }
    }
    for (let i = 0; n;) {
      const a = b.indexOf(0, i); let e = a; while (e < b.length && !b[e] && e - a < n) e++;
      const m = Math.min(n, e - a); aus.push([a + 2, m]); n -= m; i = e;
    }
    return aus;
  }
  nehmen(laeufe, belegt) {
    const b = this.belegt;
    for (const [nr, n] of laeufe) {
      for (let i = nr - 2; i < nr - 2 + n; i++) { this.freie += (b[i] === 1 ? 1 : 0) - (belegt ? 1 : 0); b[i] = belegt ? 1 : 0; }
      if (!belegt && this.grenze !== null && nr - 2 + n > this.grenze) this.zusperren(Math.max(nr - 2, this.grenze), nr - 2 + n);
    }
    if (!belegt && laeufe.length) this.hinweis = Math.min(this.hinweis, laeufe[0][0] - 2);
    this.vormerken(laeufe, belegt);
  }
  *stuecke(laeufe, ab, laenge) {
    for (const [nr, n] of laeufe) {
      const m = n * this.c;
      if (ab < m) { const k = Math.min(m - ab, laenge); yield [this.byte(nr) + ab, k]; laenge -= k; ab = 0; if (!laenge) return; } else ab -= m;
    }
    if (laenge) throw fehler();
  }
  dateiLaeufe(e) { return e.groesse ? this.laeufe(e.nr, hoch(e.groesse, this.c), e.zusammen) : []; }
  *strom(e, ab = 0, laenge = Infinity) {
    laenge = Math.min(laenge, e.groesse - ab);
    if (!(laenge > 0)) return;
    const voll = Math.max(0, Math.min(laenge, e.gueltig - ab));
    if (voll) for (const [wo, m] of this.stuecke(this.dateiLaeufe(e), ab, voll)) for (let i = 0; i < m; i += BLOCK) yield this.p.roh(wo + i, Math.min(BLOCK, m - i));
    for (let i = voll; i < laenge; i += BLOCK) yield new Uint8Array(Math.min(BLOCK, laenge - i));
  }
  // ---- Ordner
  ordnerBytes(o) {
    const st = this.ordnerStuecke(o);
    if (st.reduce((s, x) => s + x[1], 0) > ORDNER_MAX) throw fehler(ZU_VIELE);
    return [cat(...st.map(([a, n]) => this.p.lesen(a, n))), st];
  }
  lage(st, i) { let ab = 32 * i; for (const [a, n] of st) { if (ab < n) return a + ab; ab -= n; } throw fehler(); }
  einfuegen(o, satz) {
    const k = satz.length / 32, stand = this.stand(o); let stelle = stand.ende;
    if (stelle === null) {
      const [b] = this.ordnerBytes(o), n = b.length / 32; let frei = 0, i = 0;
      for (; i < n; i++) {
        const art = this.artVon(b[32 * i]);
        if (art === 2) { stelle = i - frei; break; }
        frei = art ? frei + 1 : 0;
        if (frei === k) { stelle = i - k + 1; break; }
      }
      if (stelle === null) stelle = n - frei;
    }
    let st = this.ordnerStuecke(o); const zahl = () => st.reduce((s, x) => s + x[1], 0) / 32; let n = zahl();
    if (stelle + k > n) { this.wachsen(o, 32 * (stelle + k - n)); st = this.ordnerStuecke(o); n = zahl(); }
    const orte = Array.from({ length: k }, (_, i) => this.lage(st, stelle + i));
    if (stand.ende !== null) {
      if (stelle + k < n) { const ort = this.lage(st, stelle + k); if (this.p.lesen(ort, 1)[0]) this.p.schreiben(ort, new Uint8Array(32)); }
      stand.ende += k;
    }
    this.anOrte(orte, satz);
    return orte;
  }
  anOrte(orte, satz) {
    for (let i = 0; i < orte.length;) { let j = i + 1; while (j < orte.length && orte[j] === orte[j - 1] + 32) j++; this.p.schreiben(orte[i], satz.slice(32 * i, 32 * j)); i = j; }
  }
  stand(o) {
    const wo = o.lagen ? o.lagen[0] : -1; let x = this.staende.get(wo);
    if (!x) {
      const e = this.ordnerLesen(o), [b] = this.ordnerBytes(o); let ende = b.length / 32;
      for (let i = 0; i < b.length; i += 32) { const art = this.artVon(b[i]); if (art) { ende = art === 2 ? i / 32 : null; break; } }
      if (this.staende.size > 200) this.staende.clear();
      this.staende.set(wo, x = new Stand(e, n => this.schluessel(n), ende));
    }
    return x;
  }
  lesenOrdner(o) { return this.stand(o).eintraege.slice(); }
  darin(o, name) { return this.stand(o).namen.get(this.schluessel(name)) || null; }
  namePruefen(o, name, ausser = null) {
    if (!name || name !== nameHinein(name) || name === "." || name === "..") throw fehler("Dieser Name geht nicht. Verboten sind die Zeichen \" * / : < > ? \\ | sowie ein Punkt oder Leerzeichen am Ende.");
    const x = this.darin(o, name);
    if (x && !(ausser && ausser.lagen && x.lagen[0] === ausser.lagen[0])) throw Object.assign(fehler(`Das gibt es hier schon: ${name}`), { doppelt: true });
    return name;
  }
  // ---- Ändern
  anfangen() {
    const g = this.nurLesenGrund(); if (g) throw fehler(g);
    if (!this.offen && !this.unsauber) this.zeichen(false);
    this.offen++;
  }
  aufhoeren() { this.offen--; if (!this.offen && !this.unsauber) this.zeichen(true); }
  aendern(tun) { this.anfangen(); try { return tun(); } finally { this.aufhoeren(); } }
  anlegen(o, name, attribute, groesse, laeufe, zeit) {
    const ex = this.art === "exFAT", zusammen = ex && laeufe.length === 1, nr = laeufe.length ? laeufe[0][0] : 0, satz = this.satz(o, name, attribute, nr, groesse, zusammen, zeit);
    const e = new Eintrag(name, !!(attribute & 16), groesse, zeit, nr, { zusammen, attribute, eltern: o }), stand = this.stand(o);
    e.lagen = this.einfuegen(o, satz); e.extra = this.kurzGelesen(e);
    stand.eintraege.push(e); stand.namen.set(this.schluessel(name), e); stand.kurz.add(e.extra);
    return e;
  }
  kurzGelesen() { return null; }
  groessePruefen() {}
  /** quelle(ab, n) → n Byte. Liefert nach jedem Stück dessen Länge; wer vorher aufhört (return), hinterlässt nichts */
  *dateiNeuSchritte(o, name, quelle, groesse, zeit = Date.now() / 1000, ersetzen = null) {
    this.namePruefen(o, name, ersetzen); this.groessePruefen(groesse); this.anfangen();
    let laeufe = [], fertig = false;
    try {
      const l = this.suchen(hoch(groesse, this.c)); this.nehmen(l, true); laeufe = l;
      if (laeufe.length > 1 || this.art !== "exFAT") this.ketteSetzen(laeufe);
      let p = 0; const bs = this.p.bs;
      if (groesse) for (const [wo, m] of this.stuecke(laeufe, 0, groesse)) for (let i = 0; i < m; i += BLOCK) {
        const n = Math.min(BLOCK, m - i), b = quelle(p, n); if (b.length !== n) throw fehler("Die Datei hat sich währenddessen geändert. Bitte noch einmal versuchen.");
        const z = Math.min(hoch(n, bs) * bs, hoch(n, this.c) * this.c); let voll = b; if (z !== n) { voll = new Uint8Array(z); voll.set(b); }
        this.p.schreiben(wo + i, voll); p += n; yield n;
      }
      const e = ersetzen ? this.austauschen(ersetzen, laeufe, groesse, zeit) : this.anlegen(o, name, 0x20, groesse, laeufe, zeit);
      fertig = true; return e;
    } finally { if (!fertig) this.nehmen(laeufe, false); this.aufhoeren(); }
  }
  dateiNeu(o, name, quelle, groesse, zeit, melden = null, ersetzen = null) {
    const g = this.dateiNeuSchritte(o, name, quelle, groesse, zeit, ersetzen);
    for (;;) { const x = g.next(); if (x.done) return x.value; if (melden) melden(x.value); }
  }
  ordnerNeu(o, name, zeit = Date.now() / 1000) {
    this.namePruefen(o, name);
    return this.aendern(() => {
      const laeufe = this.suchen(1); this.nehmen(laeufe, true);
      try {
        if (this.art !== "exFAT") this.ketteSetzen(laeufe);
        this.p.schreiben(this.byte(laeufe[0][0]), this.leererOrdner(o, laeufe[0][0]));
        return this.anlegen(o, name, 0x10, this.art === "exFAT" ? this.c : 0, laeufe, zeit);
      } catch (ex) { this.nehmen(laeufe, false); throw ex; }
    });
  }
  leererOrdner() { return new Uint8Array(this.c); }
  alleLaeufe(e) { return !e.ordner ? this.dateiLaeufe(e) : e.nr ? this.laeufe(e.nr, this.art === "exFAT" ? hoch(e.groesse, this.c) : null, e.zusammen) : []; }
  loeschen(e) {
    if (!e.eltern) throw fehler("Der oberste Ordner lässt sich nicht löschen.");
    this.aendern(() => { const weg = []; for (const x of this.baum(e)) weg.push(...this.alleLaeufe(x)); this.staende.clear(); this.streichen(e); this.nehmen(weg, false); });
  }
  umbenennen(e, neu) {
    if (!e.eltern) throw fehler("Der oberste Ordner lässt sich nicht umbenennen.");
    if (neu === e.name) return e;
    this.namePruefen(e.eltern, neu, e); return this.umziehen(e, e.eltern, neu);
  }
  verschieben(e, ziel) {
    for (let x = ziel; x; x = x.eltern) if (x.lagen && e.lagen && x.lagen[0] === e.lagen[0]) throw fehler("Ein Ordner passt nicht in sich selbst.");
    this.namePruefen(ziel, e.name); return this.umziehen(e, ziel, e.name);
  }
  umziehen(e, o, name) {
    return this.aendern(() => {
      const alt = { lagen: e.lagen }, lagen = this.einfuegen(o, this.satzUmbenannt(o, name, e)); this.staende.clear(); this.streichen(alt);
      Object.assign(e, { name, eltern: o, lagen, extra: null }); this.umgezogen(e, o); return e;
    });
  }
  umgezogen() {}
}

const summe16 = s => { let x = 0; for (let i = 0; i < s.length; i++) if (i !== 2 && i !== 3) x = ((x & 1) << 15 | x >> 1) + s[i] & 0xffff; return x; };
const summe32 = (b, ohne = []) => { let x = 0; for (let i = 0; i < b.length; i++) if (!ohne.includes(i)) x = ((x & 1) << 31 | x >>> 1) + b[i] >>> 0; return x; };
const nullen = n => new Uint8Array(n);

class ExFat extends Cluster {
  constructor(p) {
    super(p); this.art = "exFAT";
    const b = p.lesen(0, 512), [fat, fatL, haufen, anzahl, wurzel] = [80, 84, 88, 92, 96].map(o => u32(b, o)), ss = b[108], cs = b[109], zahl = b[110];
    if (!gleichB(b, 3, "EXFAT   ") || b[510] !== 0x55 || b[511] !== 0xaa || ss < 9 || ss > 12 || cs > 25 - ss || (zahl !== 1 && zahl !== 2) || !anzahl) throw fehler();
    const s = 1 << ss; this.c = s * 2 ** cs; this.anzahl = anzahl; this.haufen = haufen * s; this.schalter = u16(b, 106);
    this.fatAb = fat * s + (zahl === 2 && this.schalter & 1 ? fatL * s : 0);
    if (this.haufen + anzahl * this.c > p.groesse || fatL * s < 4 * (anzahl + 2) || fat < 24 || (fat + zahl * fatL) * s > this.haufen || anzahl >= 0xfffffff5) throw fehler();
    this.unsauber = !!(this.schalter & 2); this.wurzel.nr = wurzel; this.wurzel.groesse = null; this.karte = null; this.karteSt = null; this.gross = standard();
    for (const [, x] of this.saetze(this.ordnerBytes(this.wurzel)[0])) {
      if (x[0] === 0x81 && !this.karteSt && (x[1] & 1) === (zahl === 2 ? this.schalter & 1 : 0)) this.karteSt = [u32(x, 20), u64(x, 24)];
      else if (x[0] === 0x83) this.name = text16(x.subarray(2, 2 + 2 * Math.min(x[1], 11)));
      else if (x[0] === 0x82) {
        const nr = u32(x, 20), n = u64(x, 24);
        if (n > 0 && n <= 131072 && nr >= 2 && nr < anzahl + 2) try {
          const t = cat(...Array.from(this.stuecke(this.laeufe(nr, hoch(n, this.c), !this.naechster(nr)), 0, n), ([a, m]) => this.p.lesen(a, m)));
          if (summe32(t) === u32(x, 4)) this.gross = grossListe(t);
        } catch (ex) { if (!(ex instanceof TropfenError)) throw ex; }
      }
    }
    if (!this.karteSt || this.karteSt[1] < hoch(anzahl, 8)) throw fehler();
  }
  *saetze(b) {
    const n = b.length / 32;
    for (let i = 0; i < n && b[32 * i];) {
      const k = b[32 * i] === 0x85 && b[32 * i + 1] >= 2 && b[32 * i + 1] <= 18 ? 1 + b[32 * i + 1] : 1;
      yield [i, b.subarray(32 * i, 32 * Math.min(n, i + k))];
      let heil = k === 1 || i + k <= n; for (let j = i + 1; heil && j < i + k; j++) heil = (b[32 * j] & 0xc0) === 0xc0;
      i += heil ? k : 1;
    }
  }
  schluessel(name) { return grossSchreiben(name, this.gross); }
  naechster(nr) { const w = u32(this.p.lesen(this.fatAb + 4 * nr, 4), 0); return w === 0xffffffff ? 0 : w; }
  ketteSetzen(laeufe) {
    laeufe.forEach(([nr, n], i) => {
      const b = nullen(4 * n); for (let k = 0; k < n - 1; k++) set32(b, 4 * k, nr + k + 1);
      set32(b, 4 * (n - 1), i + 1 < laeufe.length ? laeufe[i + 1][0] : 0xffffffff); this.p.schreiben(this.fatAb + 4 * nr, b);
    });
  }
  karteLaeufe() { return this.laeufe(this.karteSt[0], hoch(this.karteSt[1], this.c), !this.naechster(this.karteSt[0])); }
  belegung() {
    this.karte = cat(...Array.from(this.stuecke(this.karteLaeufe(), 0, hoch(this.anzahl, 8)), ([a, m]) => this.p.roh(a, m)));
    const b = nullen(this.anzahl); for (let i = 0; i < b.length; i++) b[i] = this.karte[i >> 3] >> (i & 7) & 1; return b;
  }
  vormerken(laeufe, belegt) {
    const orte = this.karteLaeufe();
    for (const [nr, n] of laeufe) {
      for (let i = nr - 2; i < nr - 2 + n; i++) if (belegt) this.karte[i >> 3] |= 1 << (i & 7); else this.karte[i >> 3] &= ~(1 << (i & 7));
      let p = nr - 2 >> 3; const e = (nr - 2 + n - 1 >> 3) + 1;
      for (const [wo, m] of this.stuecke(orte, p, e - p)) { this.p.schreiben(wo, this.karte.slice(p, p + m)); p += m; }
    }
  }
  zeichen(sauber) {
    const b = nullen(2); set16(b, 0, this.schalter & ~2 | (sauber ? 0 : 2)); this.p.schreiben(106, b);
    if (sauber && this._belegt) { let n = 0; for (const x of this._belegt) n += x === 1; this.p.schreiben(112, Uint8Array.of(Math.floor(n * 100 / this.anzahl))); }      // ein geschütztes Geheimfach verrät das nicht
  }
  ordnerStuecke(o) { return (o.groesse === null ? this.laeufe(o.nr) : o.groesse ? this.laeufe(o.nr, hoch(o.groesse, this.c), o.zusammen) : []).map(([nr, n]) => [this.byte(nr), n * this.c]); }
  artVon(b) { return b & 0x80 ? 0 : b ? 1 : 2; }
  ordnerLesen(o) {
    const [b, st] = this.ordnerBytes(o), aus = [];
    for (const [i, x] of this.saetze(b)) {
      if (x[0] !== 0x85) continue;
      const k = x.length / 32;
      if (k < 3 || x[32] !== 0xc0 || u16(x, 2) !== summe16(x)) { this.kaputt++; continue; }
      const laenge = x[35], gueltig = u64(x, 40), nr = u32(x, 52), groesse = u64(x, 56), t = [];
      for (let j = 2; j < k; j++) if (x[32 * j] === 0xc1) t.push(x.subarray(32 * j + 2, 32 * j + 32));
      const u = cat(...t).subarray(0, 2 * laenge);
      if (!laenge || u.length !== 2 * laenge || gueltig > groesse || groesse > this.anzahl * this.c) { this.kaputt++; continue; }
      const attr = u16(x, 4), name = text16(u);
      aus.push(new Eintrag(name, !!(attr & 16), groesse, ausDos(u32(x, 12), x[21], x[23]), nr, { zusammen: !!(x[33] & 2), gueltig, attribute: attr, eltern: o,
        lagen: Array.from({ length: k }, (_, j) => this.lage(st, i + j)), verborgen: (attr & 6) === 6 || SYSTEMORDNER.has(name.toLowerCase()) }));
    }
    return aus;
  }
  satz(o, name, attribute, nr, groesse, zusammen, zeit) {
    const u = bytes16(name), k = hoch(u.length, 30), [w, h, z] = nachDos(zeit), g = bytes16(grossSchreiben(name, this.gross)), x = nullen(64 + 32 * k); let s = 0;
    for (const v of g) s = ((s & 1) << 15 | s >> 1) + v & 0xffff;
    x[0] = 0x85; x[1] = k + 1; set16(x, 4, attribute); for (const p of [8, 12, 16]) set32(x, p, w); x[20] = x[21] = h; x[22] = x[23] = x[24] = z;
    x[32] = 0xc0; x[33] = zusammen && nr ? 3 : 1; x[35] = name.length; set16(x, 36, s); set64(x, 40, groesse); set32(x, 52, nr); set64(x, 56, groesse);
    for (let i = 0; i < k; i++) { x[64 + 32 * i] = 0xc1; x.set(u.subarray(30 * i, 30 * i + 30), 66 + 32 * i); }
    set16(x, 2, summe16(x)); return x;
  }
  satzUmbenannt(o, name, e) {
    const neu = this.satz(o, name, 0, 0, 0, false, 0), x = cat(this.p.lesen(e.lagen[0], 32), this.p.lesen(e.lagen[1], 32), neu.subarray(64));
    x[1] = neu[1]; x[35] = neu[35]; x[36] = neu[36]; x[37] = neu[37]; set16(x, 2, summe16(x)); return x;
  }
  satzAendern(e) {
    const x = cat(...e.lagen.map(a => this.p.lesen(a, 32))), [w, h, z] = nachDos(e.zeit);
    x[33] = x[33] & ~2 | (e.zusammen && e.nr ? 2 : 0); set64(x, 40, e.gueltig); set32(x, 52, e.nr); set64(x, 56, e.groesse); set32(x, 12, w); x[21] = h; x[23] = z;
    set16(x, 2, summe16(x)); this.anOrte(e.lagen, x);
  }
  wachsen(o, byte) {
    const laeufe = o.groesse === null ? this.laeufe(o.nr) : o.groesse ? this.laeufe(o.nr, hoch(o.groesse, this.c), o.zusammen) : [], l = laeufe[laeufe.length - 1], letzter = l ? l[0] + l[1] - 1 : 0;
    const neu = this.suchen(hoch(byte, this.c), letzter); this.nehmen(neu, true);
    for (const [nr, n] of neu) this.p.schreiben(this.byte(nr), nullen(n * this.c));
    if (o.groesse === null) { this.ketteSetzen([[letzter, 1], ...neu]); return; }
    const zusammen = neu.length === 1 && (!l || laeufe.length === 1 && o.zusammen && neu[0][0] === letzter + 1);
    if (!zusammen) this.ketteSetzen([...(o.zusammen ? laeufe : l ? [[letzter, 1]] : []), ...neu]);
    o.nr ||= neu[0][0]; o.zusammen = zusammen; o.groesse += neu.reduce((s, x) => s + x[1], 0) * this.c; o.gueltig = o.groesse; this.satzAendern(o);
  }
  streichen(e) { for (const a of e.lagen) this.p.schreiben(a, Uint8Array.of(this.p.lesen(a, 1)[0] & 0x7f)); }
  austauschen(e, laeufe, groesse, zeit) {
    const alt = this.dateiLaeufe(e); Object.assign(e, { nr: laeufe.length ? laeufe[0][0] : 0, zusammen: laeufe.length === 1, groesse, gueltig: groesse, zeit });
    this.satzAendern(e); this.nehmen(alt, false); return e;
  }
}

const TD850 = "ÇüéâäàåçêëèïîìÄÅÉæÆôöòûùÿÖÜø£Ø×ƒáíóúñÑªº¿®¬½¼¡«»░▒▓│┤ÁÂÀ©╣║╗╝¢¥┐└┴┬├─┼ãÃ╚╔╩╦╠═╬¤ðÐÊËÈıÍÎÏ┘┌█▄¦Ì▀ÓßÔÒõÕµþÞÚÛÙýÝ¯´\u00ad±‗¾¶§÷¸°¨·¹³²■\u00a0";
const cp850 = b => Array.from(b, v => v < 128 ? String.fromCharCode(v) : TD850[v - 128]).join("").trimEnd();

class Fat extends Cluster {
  constructor(p) {
    super(p); const b = p.lesen(0, 512), s = u16(b, 11), sc = b[13], res = u16(b, 14), zahl = b[16], wz = u16(b, 17), f16 = u16(b, 22), je = f16 || u32(b, 36), ganz = u16(b, 19) || u32(b, 32);
    if (b[510] !== 0x55 || b[511] !== 0xaa || ![512, 1024, 2048, 4096].includes(s) || !sc || sc & sc - 1 || !res || (zahl !== 1 && zahl !== 2) || !je || ganz * s > p.groesse) throw fehler();
    this.wurzelAb = (res + zahl * je) * s; this.wurzelN = wz * 32; const daten = res + zahl * je + hoch(wz * 32, s);
    if (daten >= ganz) throw fehler();
    this.c = sc * s; this.haufen = daten * s; this.anzahl = Math.floor((ganz - daten) / sc); this.bits = !f16 ? 32 : this.anzahl < 4085 ? 12 : 16;
    if (this.c > 262144 || !this.anzahl || je * s < Math.floor((this.anzahl + 2) * this.bits / 8)) throw fehler();
    this.art = "FAT" + this.bits; this.ende = { 12: 0xfff, 16: 0xffff, 32: 0x0fffffff }[this.bits]; this.info = null;
    let alle = Array.from({ length: zahl }, (_, i) => (res + i * je) * s);
    if (this.bits === 32) {
      const schalter = u16(b, 40), info = u16(b, 48); this.wurzel.nr = u32(b, 44);
      if (schalter & 0x80) alle = [alle[schalter & 15] || alle[0]];
      if (info > 0 && info < res && gleichB(p.lesen(info * s, 4), 0, "RRaA") && gleichB(p.lesen(info * s + 484, 4), 0, "rrAa")) this.info = info * s;
      if (!(this.wurzel.nr >= 2 && this.wurzel.nr < this.anzahl + 2)) throw fehler();
    }
    this.fats = alle; this.unsauber = this.bits > 12 && !(this.wert(1) & 1 << (this.bits === 32 ? 27 : 15));
    const r = this.ordnerBytes(this.wurzel)[0];
    for (let i = 0; i < r.length && r[i]; i += 32) if (r[i] !== 0xe5 && (r[i + 11] & 0x18) === 8 && r[i + 11] !== 15) { this.name = cp850(r.subarray(i, i + 11)); break; }
  }
  wert(nr) {
    const a = this.fats[0];
    if (this.bits === 32) return u32(this.p.lesen(a + 4 * nr, 4), 0);
    if (this.bits === 16) return u16(this.p.lesen(a + 2 * nr, 2), 0);
    return u16(this.p.lesen(a + nr + (nr >> 1), 2), 0) >> (nr & 1 ? 4 : 0) & 0xfff;
  }
  naechster(nr) { const w = this.wert(nr) & this.ende; return w >= this.ende - 7 ? 0 : w || -1; }
  werte(nr, w) {
    for (const a of this.fats) {
      if (this.bits === 32) { const alt = this.p.lesen(a + 4 * nr, 4 * w.length); w.forEach((v, i) => set32(alt, 4 * i, v | u32(alt, 4 * i) & 0xf0000000)); this.p.schreiben(a + 4 * nr, alt); }
      else if (this.bits === 16) { const b = nullen(2 * w.length); w.forEach((v, i) => set16(b, 2 * i, v)); this.p.schreiben(a + 2 * nr, b); }
      else w.forEach((v, i) => { const k = nr + i, ort = a + k + (k >> 1), x = u16(this.p.lesen(ort, 2), 0), b = nullen(2); set16(b, 0, k & 1 ? x & 0x000f | v << 4 : x & 0xf000 | v); this.p.schreiben(ort, b); });
    }
  }
  ketteSetzen(laeufe, danach = 0) {
    laeufe.forEach(([nr, n], i) => { const w = Array.from({ length: n - 1 }, (_, k) => nr + k + 1); w.push(i + 1 < laeufe.length ? laeufe[i + 1][0] : danach || this.ende); this.werte(nr, w); });
  }
  belegung() {
    const b = nullen(this.anzahl);
    if (this.bits === 12) { for (let i = 0; i < b.length; i++) b[i] = this.wert(i + 2) ? 1 : 0; return b; }
    const j = this.bits / 8; for (let i = 0; i < b.length;) { const n = Math.min(BLOCK / j, b.length - i), r = this.p.roh(this.fats[0] + (i + 2) * j, n * j); for (let k = 0; k < n; k++) b[i + k] = (j === 4 ? u32(r, 4 * k) & this.ende : u16(r, 2 * k)) ? 1 : 0; i += n; }
    return b;
  }
  vormerken(laeufe, belegt) {
    for (const [nr, n] of laeufe) for (let i = 0; i < n; i += 65536) this.werte(nr + i, new Array(Math.min(65536, n - i)).fill(belegt ? this.ende : 0));
    if (this.info !== null) { const b = nullen(8); set32(b, 0, this.freie); set32(b, 4, Math.min(this.hinweis + 2, this.anzahl + 1)); this.p.schreiben(this.info + 488, b); }
  }
  zeichen(sauber) {
    if (this.bits === 12) return;
    const j = this.bits / 8, bit = 1 << (this.bits === 32 ? 27 : 15), w = sauber ? this.wert(1) | bit : this.wert(1) & ~bit, b = nullen(j); if (j === 4) set32(b, 0, w); else set16(b, 0, w);
    for (const a of this.fats) this.p.schreiben(a + j, b);
  }
  groessePruefen(n) { if (n >= 2 ** 32) throw fehler("Dieses Laufwerk hat FAT32: Dort geht keine Datei ab 4 GB. Ein neues Laufwerk mit exFAT kann das."); }
  ordnerStuecke(o) { return !o.eltern && this.bits !== 32 ? [[this.wurzelAb, this.wurzelN]] : this.laeufe(o.nr).map(([nr, n]) => [this.byte(nr), n * this.c]); }
  artVon(b) { return !b ? 2 : b === 0xe5 ? 1 : 0; }
  static kurzsumme(k) { let s = 0; for (const v of k) s = ((s & 1) << 7 | s >> 1) + v & 0xff; return s; }
  ordnerLesen(o) {
    const [b, st] = this.ordnerBytes(o), aus = []; let lang = [];
    for (let i = 0; i < b.length / 32; i++) {
      const x = b.subarray(32 * i, 32 * i + 32);
      if (!x[0]) break;
      if (x[0] === 0xe5) { lang = []; continue; }
      if ((x[11] & 0x3f) === 15) { lang = x[0] & 0x40 ? [i] : [...lang, i]; continue; }
      let alt = lang; lang = [];
      const kurz = ascii(x, 0, 11); if (x[11] & 8 || kurz === ".          " || kurz === "..         ") continue;
      let name = ""; const teile = alt.map(j => b.subarray(32 * j, 32 * j + 32)), s = Fat.kurzsumme(x.subarray(0, 11));
      if (teile.length && teile.every((t, j) => (t[0] & 0x3f) === teile.length - j && t[13] === s)) {
        name = text16(cat(...teile.slice().reverse().flatMap(t => [t.subarray(1, 11), t.subarray(14, 26), t.subarray(28, 32)]))); const e = name.indexOf("\0"); if (e >= 0) name = name.slice(0, e);
      }
      if (!name) {
        alt = []; const v8 = x.slice(0, 8); if (v8[0] === 5) v8[0] = 0xe5; const v = cp850(v8), h = cp850(x.subarray(8, 11));
        name = (x[12] & 8 ? v.toLowerCase() : v) + (h ? "." + (x[12] & 16 ? h.toLowerCase() : h) : "");
      }
      const nr = this.bits === 32 ? (u16(x, 26) | u16(x, 20) << 16) >>> 0 : u16(x, 26), groesse = u32(x, 28), ordner = !!(x[11] & 16);
      if (!name || nr && !(nr >= 2 && nr < this.anzahl + 2) || !ordner && groesse > this.anzahl * this.c || ordner && !nr) { this.kaputt++; continue; }
      aus.push(new Eintrag(name, ordner, ordner ? 0 : groesse, ausDos((u16(x, 24) << 16 | u16(x, 22)) >>> 0), nr, { attribute: x[11], eltern: o, extra: kurz, lagen: [...alt, i].map(j => this.lage(st, j)),
        verborgen: (x[11] & 6) === 6 || SYSTEMORDNER.has(name.toLowerCase()) }));
    }
    return aus;
  }
  kurzname(o, name) {
    const erlaubt = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!#$%&'()-@^_`{}~", i = name.lastIndexOf("."), stamm = i > 0 ? name.slice(0, i) : name, ext = i > 0 ? name.slice(i + 1) : "";
    const knapp = t => Array.from(t.toUpperCase().replace(/[ .]/g, ""), c => erlaubt.includes(c) ? c : "_").join("");
    let a = knapp(stamm); const e = knapp(ext).slice(0, 3);
    if (name === name.toUpperCase() && a && a.length <= 8 && a + (e ? "." + e : "") === name) return [a.padEnd(8) + e.padEnd(3), true];
    a = a || "_"; const z = crc32(new TextEncoder().encode(name)), schon = this.stand(o).kurz;
    for (let n = 0; n < 65536; n++) {
      const k = (n < 9 ? a.slice(0, 6) + "~" + (n + 1) : a.slice(0, 2).padEnd(2, "_") + (z + n & 0xffff).toString(16).toUpperCase().padStart(4, "0") + "~1").padEnd(8) + e.padEnd(3);
      if (!schon.has(k)) return [k, false];
    }
    throw fehler(ZU_VIELE);
  }
  satz(o, name, attribute, nr, groesse, zusammen, zeit) {
    const [kurz, reicht] = this.kurzname(o, name), [w, h] = nachDos(zeit), k11 = Uint8Array.from(kurz, c => c.charCodeAt(0)), teile = [];
    if (!reicht) {
      const u0 = bytes16(name), n = u0.length % 26 ? u0.length + 2 : u0.length, k = hoch(n, 26), u = nullen(26 * k).fill(255), s = Fat.kurzsumme(k11);
      u.set(u0); if (u0.length % 26) { u[u0.length] = u[u0.length + 1] = 0; }
      for (let i = k; i > 0; i--) { const t = u.subarray(26 * (i - 1), 26 * i); teile.push(Uint8Array.of(i | (i === k ? 0x40 : 0)), t.subarray(0, 10), Uint8Array.of(15, 0, s), t.subarray(10, 22), nullen(2), t.subarray(22, 26)); }
    }
    const x = nullen(32); x.set(k11); x[11] = attribute & 0x3f; x[13] = h; set16(x, 14, w); set16(x, 16, w >>> 16); set16(x, 18, w >>> 16); if (this.bits === 32) set16(x, 20, nr >>> 16);
    set16(x, 22, w); set16(x, 24, w >>> 16); set16(x, 26, nr); set32(x, 28, attribute & 16 ? 0 : groesse);
    return cat(...teile, x);
  }
  satzUmbenannt(o, name, e) { const neu = this.satz(o, name, 0, 0, 0, false, 0), alt = this.p.lesen(e.lagen[e.lagen.length - 1], 32), n = neu.length; neu.set(alt.subarray(11), n - 21); neu[n - 20] = 0; return neu; }
  kurzGelesen(e) { return ascii(this.p.lesen(e.lagen[e.lagen.length - 1], 11), 0, 11); }
  wachsen(o, byte) {
    if (!o.eltern && this.bits !== 32) throw fehler("Im obersten Ordner dieses Laufwerks ist kein Platz mehr für weitere Namen. Bitte einen Unterordner benutzen.");
    const laeufe = this.laeufe(o.nr), l = laeufe[laeufe.length - 1], letzter = l[0] + l[1] - 1;
    if (laeufe.reduce((s, x) => s + x[1], 0) * this.c + byte > 65536 * 32) throw fehler(ZU_VIELE);
    const neu = this.suchen(hoch(byte, this.c), letzter); this.nehmen(neu, true);
    for (const [nr, n] of neu) this.p.schreiben(this.byte(nr), nullen(n * this.c));
    this.ketteSetzen(neu); this.ketteSetzen([[letzter, 1]], neu[0][0]);
  }
  leererOrdner(o, nr) {
    const [w, h] = nachDos(Date.now() / 1000), aus = nullen(this.c);
    [[".", nr], ["..", o.eltern ? o.nr : 0]].forEach(([n, k], i) => {
      const x = aus.subarray(32 * i, 32 * i + 32); x.fill(32, 0, 11); for (let j = 0; j < n.length; j++) x[j] = 46;
      x[11] = 0x10; x[13] = h; set16(x, 14, w); set16(x, 16, w >>> 16); set16(x, 18, w >>> 16); if (this.bits === 32) set16(x, 20, k >>> 16); set16(x, 22, w); set16(x, 24, w >>> 16); set16(x, 26, k);
    });
    return aus;
  }
  umgezogen(e, o) {
    e.extra = this.kurzGelesen(e); if (!e.ordner) return;
    const a = this.byte(e.nr) + 32, nr = o.eltern ? o.nr : 0, b = this.p.lesen(a, 32); if (ascii(b, 0, 11) !== "..         ") return;
    if (this.bits === 32) set16(b, 20, nr >>> 16); set16(b, 26, nr); this.p.schreiben(a, b);
  }
  streichen(e) { for (const a of e.lagen.slice().reverse()) this.p.schreiben(a, Uint8Array.of(0xe5)); }
  austauschen(e, laeufe, groesse, zeit) {
    const alt = this.dateiLaeufe(e), nr = laeufe.length ? laeufe[0][0] : 0, [w] = nachDos(zeit), a = e.lagen[e.lagen.length - 1], x = this.p.lesen(a, 32);
    if (this.bits === 32) set16(x, 20, nr >>> 16); set16(x, 22, w); set16(x, 24, w >>> 16); set16(x, 26, nr); set32(x, 28, groesse);
    this.p.schreiben(a, x); this.nehmen(alt, false); return Object.assign(e, { nr, groesse, gueltig: groesse, zeit });
  }
}

// ---------------------------------------------------------------- NTFS (nur lesen, fremde.py)
/** Alte NTFS-Komprimierung ([MS-XCA] 2.5) */
export function lznt1(b, n) {
  const aus = new Uint8Array(n + 4096); let i = 0, p = 0; const ende = b.length;
  while (i + 2 <= ende && p < n) {
    const h = b[i] | b[i + 1] << 8; i += 2; if (!h) break;
    const e = i + (h & 0xfff) + 1, start = p; if (e > ende) throw fehler();
    if (!(h & 0x8000)) { if (e - i > 4096) throw fehler(); aus.set(b.subarray(i, e), p); p += e - i; i = e; }
    while (i < e) {
      const f = b[i++];
      for (let bit = 0; bit < 8 && i < e; bit++) {
        if (!(f >> bit & 1)) { if (p - start >= 4096) throw fehler(); aus[p++] = b[i++]; continue; }
        if (i + 2 > e) throw fehler();
        const t = b[i] | b[i + 1] << 8, weit0 = p - start; i += 2; let k = 12; for (let d = weit0 - 1; d >= 16; d >>= 1) k--;
        const laenge = (t & (1 << k) - 1) + 3, weit = (t >> k) + 1; if (weit > weit0 || weit0 + laenge > 4096) throw fehler();
        for (let q = 0; q < laenge; q++, p++) aus[p] = aus[p - weit];
      }
    }
    if (p - start > 4096) throw fehler();
    p = start + 4096;
  }
  return aus.subarray(0, n);
}
const LISTE = 0x20, INFO = 0x70, DATEN = 0x80;
function laeufeVon(b, p) {
  const aus = []; let lcn = 0;
  while (p < b.length && b[p]) {
    const n = b[p] & 15, o = b[p] >> 4; if (!n || n > 8 || o > 8 || p + 1 + n + o > b.length) throw fehler();
    let zahl = 0; for (let i = n - 1; i >= 0; i--) zahl = zahl * 256 + b[p + 1 + i];
    if (!zahl) throw fehler();
    if (o) { let d = 0; for (let i = o - 1; i >= 0; i--) d = d * 256 + b[p + 1 + n + i]; if (b[p + n + o] & 0x80) d -= 256 ** o; lcn += d; aus.push([lcn, zahl]); } else aus.push([-1, zahl]);
    p += 1 + n + o;
  }
  return aus;
}
function entzacken(e) {
  const stelle = u16(e, 4), zahl = u16(e, 6); if (zahl !== e.length / 512 + 1 || stelle + 2 * zahl > 510) throw fehler();
  for (let i = 1; i < zahl; i++) { const q = 512 * i - 2; if (e[q] !== e[stelle] || e[q + 1] !== e[stelle + 1]) throw fehler(); e[q] = e[stelle + 2 * i]; e[q + 1] = e[stelle + 2 * i + 1]; }
  return e;
}
function attribute(e) {
  const aus = []; let p = u16(e, 0x14); const ende = u32(e, 0x18); if (ende > e.length) throw fehler();
  while (p + 8 <= ende) {
    const art = u32(e, p), n = u32(e, p + 4); if (art === 0xffffffff) return aus;
    if (n < 16 || p + n > ende) throw fehler();
    const a = e.subarray(p, p + n), l = a[9], o = u16(a, 10); aus.push({ art, name: l ? text16(a.subarray(o, o + 2 * l)) : "", a }); p += n;
  }
  throw fehler();
}
const kleinVon = a => { const n = u32(a, 0x10), ab = u16(a, 0x14); if (ab + n > a.length) throw fehler(); return a.slice(ab, ab + n); };

class NStrom {
  constructor(fs, teile) {
    const a = teile[0]; this.fs = fs; this.klein = null; this.laeufe = []; this.einheit = 0;
    if (!a[8]) { this.klein = kleinVon(a); this.groesse = this.gueltig = this.klein.length; return; }
    const art = u16(a, 12); let stelle = 0; this.groesse = u64(a, 0x30); this.gueltig = u64(a, 0x38);
    for (const t of teile) {
      if (!t[8] || u64(t, 0x10) !== stelle) throw fehler();
      const neu = laeufeVon(t, u16(t, 0x20)); if (neu.some(([l, n]) => l < -1 || l >= 0 && l + n > fs.anzahl)) throw fehler();
      this.laeufe.push(...neu); stelle += neu.reduce((s, x) => s + x[1], 0); if (stelle !== u64(t, 0x18) + 1) throw fehler();
    }
    if (art & 0x4000) throw fehler("Diese Datei hat Windows selbst verschlüsselt (EFS). Öffnen kann sie nur das Windows-Konto, dem sie gehört.");
    if (art & 0xff) { if (a[0x22] < 1 || a[0x22] > 6) throw fehler(); this.einheit = fs.c * 2 ** a[0x22]; }
    if (this.gueltig > this.groesse || this.groesse > Math.max(stelle, 1) * fs.c) throw fehler();
  }
  roh(ab, n) {
    const aus = new Uint8Array(n), c = this.fs.c; let p = 0;
    for (const [lcn, k] of this.laeufe) {
      const m = k * c; if (ab >= m) { ab -= m; continue; }
      const j = Math.min(m - ab, n - p); if (lcn >= 0) aus.set(this.fs.p.roh(lcn * c + ab, j), p); p += j; ab = 0; if (p === n) return aus;
    }
    if (p < n) throw fehler();
    return aus;
  }
  gepackt(nr) {
    const c = this.fs.c, e = this.einheit, von = nr * e / c, bis = (nr + 1) * e / c; let voll = 0, p = 0;
    for (const [lcn, k] of this.laeufe) { if (lcn >= 0) voll += Math.max(0, Math.min(p + k, bis) - Math.max(p, von)); p += k; }
    if (!voll) return new Uint8Array(e);
    const b = this.roh(von * c, voll * c); return voll * c === e ? b : lznt1(b, e);
  }
  lesen(ab, n) {
    n = Math.min(n, this.groesse - ab); if (n <= 0) return new Uint8Array(0);
    if (this.klein) return this.klein.slice(ab, ab + n);
    const voll = Math.max(0, Math.min(n, this.gueltig - ab)), aus = new Uint8Array(n);
    if (!voll) return aus;
    if (this.einheit) for (let i = Math.floor(ab / this.einheit); i * this.einheit < ab + voll; i++) { const b = this.gepackt(i), o = i * this.einheit, v = Math.max(ab, o), z = Math.min(ab + voll, o + this.einheit); aus.set(b.subarray(v - o, z - o), v - ab); }
    else aus.set(this.roh(ab, voll));
    return aus;
  }
}
class Ntfs extends Dateisystem {
  constructor(p) {
    super(p); this.art = "NTFS"; const b = p.lesen(0, 512), bps = u16(b, 11), spc = b[13] <= 0x80 ? b[13] : 2 ** (256 - b[13]), c = bps * spc, sektoren = u64(b, 0x28), mft = u64(b, 0x30);
    if (b[510] !== 0x55 || b[511] !== 0xaa || ![512, 1024, 2048, 4096].includes(bps) || !c || c > 2 ** 21 || c & c - 1 || !sektoren) throw fehler();
    this.c = c; this.anzahl = Math.floor(sektoren / spc); this.je = b[0x40] < 0x80 ? b[0x40] * c : 2 ** (256 - b[0x40]);
    if (![1024, 2048, 4096].includes(this.je) || !(mft > 0 && mft < this.anzahl) || this.anzahl * c > p.groesse) throw fehler();
    this.mft = [[mft, hoch(16 * this.je, c)]]; const s = new NStrom(this, this.teile(0).get(DATEN + ":") || [nullen(0)]); this.mft = s.laeufe; this.wurzel.nr = 5;
    const v = this.teile(3), n = v.get(0x60 + ":"), i = v.get(INFO + ":"); this.name = n && !n[0][8] ? TD16.decode(kleinVon(n[0])) : "";
    if (!i || u16(kleinVon(i[0]), 10) & 1 || !this.sauber()) this.warnung = UNSAUBER;
  }
  eintrag(nr) {
    let ab = nr * this.je; const t = []; let da = 0;
    for (const [lcn, n] of this.mft) {
      const m = n * this.c; if (ab >= m) { ab -= m; continue; }
      if (lcn < 0) throw fehler();
      const j = Math.min(this.je - da, m - ab); t.push(this.p.lesen(lcn * this.c + ab, j)); da += j; ab = 0; if (da === this.je) break;
    }
    const e = cat(...t); if (e.length !== this.je || !gleichB(e, 0, "FILE") || !(e[0x16] & 1)) throw fehler();
    return entzacken(e);
  }
  teile(nr) {
    let roh = attribute(this.eintrag(nr)); const liste = roh.filter(x => x.art === LISTE).map(x => x.a);
    if (liste.length) {
      const s = new NStrom(this, liste), b = s.lesen(0, Math.min(s.groesse, 2 ** 20)), mehr = new Set();
      for (let p = 0; p + 26 <= b.length;) { const l = u16(b, p + 4); mehr.add(u32(b, p + 16) + u16(b, p + 20) * 2 ** 32); if (l < 26) throw fehler(); p += l; }
      mehr.delete(nr); for (const x of [...mehr].sort((a, c) => a - c)) roh = roh.concat(attribute(this.eintrag(x)).filter(t => t.art !== LISTE));
    }
    const aus = new Map(); for (const { art, name, a } of roh) { const k = art + ":" + name; if (!aus.has(k)) aus.set(k, []); aus.get(k).push(a); }
    for (const l of aus.values()) l.sort((a, b) => (a[8] ? u64(a, 0x10) : 0) - (b[8] ? u64(b, 0x10) : 0));
    return aus;
  }
  sauber() {                                                    // $LogFile abgeschlossen? (ntfs.py protokoll_sauber)
    const s = new NStrom(this, this.teile(2).get(DATEN + ":") || [nullen(0)]), b = s.lesen(0, Math.min(s.groesse, 131072)); if (b.every(x => x === 255)) return true;
    let gut = null, best = -1; const rstr = gleichB(b, 0, "RSTR");
    for (const ab of [0, rstr ? u32(b, 16) : 4096]) {
      const seite = gleichB(b, ab, "RSTR") ? u32(b, ab + 16) : 0; if (![4096, 8192, 16384, 32768, 65536].includes(seite) || ab + seite > b.length) continue;
      let x; try { x = entzacken(b.slice(ab, ab + seite)); } catch { continue; }
      const p = u16(x, 24); if (p + 16 > seite) continue;
      const lsn = u64(x, p); if (lsn > best) { best = lsn; gut = u16(x, p + 12) === 0xffff || !!(u16(x, p + 14) & 2); }
    }
    return !!gut;
  }
  lesenOrdner(o) {
    const t = this.teile(o.nr), w = t.get(0x90 + ":$I30"), aus = new Map(); if (!w) throw fehler();
    const c = kleinVon(w[0]), block = u32(c, 8), bereiche = [c.subarray(16 + u32(c, 16), 16 + u32(c, 20))], alloc = t.get(0xa0 + ":$I30");
    if (alloc) {
      const s = new NStrom(this, alloc), k = new NStrom(this, t.get(0xb0 + ":$I30") || [nullen(0)]); if (![512, 1024, 2048, 4096, 8192, 16384, 32768, 65536].includes(block) || s.groesse > ORDNER_MAX) throw fehler();
      const bits = k.lesen(0, Math.min(k.groesse, 2 ** 20)), roh = s.lesen(0, s.groesse);
      for (let i = 0; i < Math.floor(roh.length / block); i++) if (i >> 3 < bits.length && bits[i >> 3] >> (i & 7) & 1) {
        const b = roh.slice(i * block, (i + 1) * block); if (!gleichB(b, 0, "INDX")) { this.kaputt++; continue; }
        entzacken(b); bereiche.push(b.subarray(24 + u32(b, 24), 24 + u32(b, 28)));
      }
    }
    for (const b of bereiche) for (let p = 0; p + 16 <= b.length;) {
      const n = u16(b, p + 8), l = u16(b, p + 10); if (u16(b, p + 12) & 2 || n < 16) break;
      const e = l >= 68 ? this.eintragVon(o, u32(b, p) + u16(b, p + 4) * 2 ** 32, b.subarray(p + 16, p + 16 + l)) : null; if (e) aus.set(e.nr + ":" + e.name, e); p += n;
    }
    return [...aus.values()];
  }
  eintragVon(o, nr, f) {
    const n = f[64], art = u32(f, 56), tag = u32(f, 60); if (f[65] === 2 || nr < 16 || f.length < 66 + 2 * n) return null;
    const name = text16(f.subarray(66, 66 + 2 * n)), e = new Eintrag(name, !!(art & 0x10000000), u64(f, 48), Math.max(0, u64(f, 16) / 1e7 - 11644473600), nr, { attribute: art, eltern: o });
    e.verborgen = (art & 6) === 6 || SYSTEMORDNER.has(name.toLowerCase());
    if (art & 0x400) e.verweis = tag === 0x80000017 ? "Diese Datei hat Windows zusammengepresst (compact). Das kann nur Windows selbst öffnen." : tag === 0xa0000003 || tag === 0xa000000c ? "Verknüpfung auf einen anderen Ort" : (tag & 0xffff0fff) >>> 0 === 0x9000001a ? "Diese Datei liegt nur in der Cloud (OneDrive)." : "";
    return e;
  }
  *strom(e, ab = 0, laenge = Infinity) {
    if (e.verweis) throw fehler(e.verweis);
    const t = this.teile(e.nr).get(DATEN + ":"), s = t && new NStrom(this, t); e.groesse = s ? s.groesse : 0; const ende = Math.min(e.groesse, ab + laenge);
    while (ab < ende) { const b = s.lesen(ab, Math.min(BLOCK, ende - ab)); yield b; ab += b.length; }
  }
  get frei() {
    const t = this.teile(6).get(DATEN + ":"); if (!t) return 0;
    const s = new NStrom(this, t); let voll = 0; for (let i = 0; i < s.groesse; i += 2 ** 20) for (let x of s.lesen(i, 2 ** 20)) for (; x; x &= x - 1) voll++;
    return Math.max(0, s.groesse * 8 - voll) * this.c;
  }
  get platz() { return this.anzahl * this.c; }
}

// ---------------------------------------------------------------- ext2/3/4 (nur lesen, fremde.py)
const EXT_FREMD = "Dieses ext4 benutzt etwas, das Tropfen noch nicht kennt. Bitte unter Linux einbinden.";
class Ext extends Dateisystem {
  constructor(p) {
    super(p); const s = p.lesen(1024, 1024), gr = u32(s, 24), erster = u32(s, 20), kann = u32(s, 96), alt = !u32(s, 76); this.jeIn = u32(s, 40); this.inodes = u32(s, 0);
    if (s[56] !== 0x53 || s[57] !== 0xef || gr > 6 || !u32(s, 32) || !this.jeIn || !this.inodes) throw fehler();
    this.b = 1024 << gr; this.bloecke = u32(s, 4) + (kann & 0x80 ? u32(s, 336) * 2 ** 32 : 0); this.inGr = alt ? 128 : u16(s, 88); this.gd = kann & 0x80 ? u16(s, 254) : 32;
    if (this.inGr < 128 || this.inGr & this.inGr - 1 || this.inGr > this.b || this.gd < 32 || this.bloecke * this.b > p.groesse || erster > 1) throw fehler();
    if (kann & ~(0x2 | 0x4 | 0x40 | 0x80 | 0x100 | 0x200 | 0x400 | 0x2000 | 0x4000 | 0x8000 | 0x10000 | 0x20000 | 0x1)) throw fehler(EXT_FREMD);
    this.gdAb = (erster + 1) * this.b; const n = s.subarray(120, 136), e = n.indexOf(0); this.name = TD8.decode(e < 0 ? n : n.subarray(0, e)); this.wurzel.nr = 2;
    this.art = kann & 0x40 ? "ext4" : u32(s, 92) & 4 ? "ext3" : "ext2"; this._frei = u32(s, 12) + (kann & 0x80 ? u32(s, 344) * 2 ** 32 : 0); if (kann & 4) this.warnung = UNSAUBER;
  }
  schluessel(n) { return n; }
  get frei() { return this._frei * this.b; }
  get platz() { return this.bloecke * this.b; }
  block(nr) { if (!(nr > 0 && nr < this.bloecke)) throw fehler(); return this.p.lesen(nr * this.b, this.b); }
  inode(nr) {
    if (!(nr > 0 && nr <= this.inodes)) throw fehler();
    const g = Math.floor((nr - 1) / this.jeIn), d = this.p.lesen(this.gdAb + g * this.gd, this.gd), t = u32(d, 8) + (this.gd >= 64 ? u32(d, 40) * 2 ** 32 : 0);
    return this.p.lesen(t * this.b + (nr - 1) % this.jeIn * this.inGr, this.inGr);
  }
  laenge(i) { const je = this.b / 4; return Math.min(u32(i, 4) + u32(i, 108) * 2 ** 32, this.b * (u32(i, 32) & 0x80000 ? 2 ** 32 : 12 + je + je ** 2 + je ** 3)); }
  stuecke(i, n) {
    const aus = [];
    if (u32(i, 32) & 0x80000) {
      const gehen = (b, tiefe) => {
        const zahl = u16(b, 2), t = u16(b, 6); if (u16(b, 0) !== 0xf30a || t !== tiefe || 12 + 12 * zahl > b.length) throw fehler();
        for (let k = 0; k < zahl; k++) { const o = 12 + 12 * k; if (t) gehen(this.block(u32(b, o + 4) + u16(b, o + 8) * 2 ** 32), t - 1); else { const m = u16(b, o + 4), leer = m > 32768; aus.push([u32(b, o), leer ? m - 32768 : m, leer ? 0 : u32(b, o + 8) + u16(b, o + 6) * 2 ** 32]); } }
      };
      const t = u16(i, 46); if (t > 5) throw fehler(); gehen(i.subarray(40, 100), t);
      return aus.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    }
    const je = this.b / 4; let fertig = 0;
    const tief = (nr, stufe) => {
      if (fertig >= n) return;
      if (!nr) { fertig += je ** stufe; return; }
      if (!stufe) { const l = aus[aus.length - 1]; if (l && l[0] + l[1] === fertig && l[2] + l[1] === nr) l[1]++; else aus.push([fertig, 1, nr]); fertig++; return; }
      const b = this.block(nr); for (let k = 0; k < je; k++) tief(u32(b, 4 * k), stufe - 1);
    };
    for (let k = 0; k < 15; k++) tief(u32(i, 40 + 4 * k), Math.max(0, k - 11));
    return aus;
  }
  klein(i) {
    const a = 128 + (i.length > 128 ? u16(i, 128) : 0);
    if (a + 4 <= i.length && u32(i, a) === 0xea020000) for (let p = a + 4; p + 16 <= i.length && u32(i, p);) {
      const nl = i[p], wo = u16(i, p + 2), n = u32(i, p + 8); if (i[p + 1] === 7 && ascii(i, p + 16, p + 16 + nl) === "data") return [i.slice(40, 100), i.slice(a + 4 + wo, a + 4 + wo + n)];
      p += 16 + (nl + 3 & ~3);
    }
    return [i.slice(40, 100), new Uint8Array(0)];
  }
  *lauf(i, ab, ende) {
    const b = this.b, art = u32(i, 32); if (art & 0x800) throw fehler("Diese Datei hat Linux selbst verschlüsselt (fscrypt).");
    if (art & 0x10000000) { const x = cat(...this.klein(i)); if (ende > x.length) throw fehler(); yield x.slice(ab, ende); return; }
    const n = hoch(ende, b);
    for (const [e, m, wo] of [...this.stuecke(i, n), [n, 0, 0]]) {
      if (ab >= ende) return;
      for (const l = Math.min(e * b, ende); ab < l;) { const k = Math.min(BLOCK, l - ab); yield new Uint8Array(k); ab += k; }
      const bis = Math.min((e + m) * b, ende); if (wo && wo + m > this.bloecke) throw fehler();
      while (ab < bis) { const k = Math.min(BLOCK, bis - ab); yield wo ? this.p.roh((wo - e) * b + ab, k) : new Uint8Array(k); ab += k; }
    }
  }
  lesenOrdner(o) {
    const i = this.inode(o.nr), n = this.laenge(i), aus = []; if ((i[1] & 0xf0) !== 0x40 || n > ORDNER_MAX) throw fehler();
    let b; if (u32(i, 32) & 0x10000000) { const [x, y] = this.klein(i); b = cat(x.subarray(4), y); } else b = cat(...this.lauf(i, 0, n));
    for (let p = 0; p + 8 <= b.length;) {
      const nr = u32(b, p), l = u16(b, p + 4), nl = b[p + 6]; if (l < 8 || l & 3 || nl + 8 > l || p + 8 + nl > b.length) throw fehler();
      const roh = b.subarray(p + 8, p + 8 + nl); p += l; const name = TD8.decode(roh); if (!nr || name === "." || name === ".." || !name) continue;
      const x = this.inode(nr), mode = u16(x, 0) & 0xf000, e = new Eintrag(name, mode === 0x4000, mode === 0x4000 ? 0 : this.laenge(x), u32(x, 16), nr, { eltern: o, verborgen: SYSTEMORDNER.has(name.toLowerCase()) });
      if (mode === 0xa000) e.verweis = "Verknüpfung auf einen anderen Ort"; else if (mode !== 0x4000 && mode !== 0x8000) e.verweis = "keine gewöhnliche Datei";
      aus.push(e);
    }
    return aus;
  }
  *strom(e, ab = 0, laenge = Infinity) { if (e.verweis) throw fehler(e.verweis); const i = this.inode(e.nr); yield* this.lauf(i, ab, Math.min(this.laenge(i), ab + laenge)); }
}

// ---------------------------------------------------------------- Öffnen und neu anlegen
export function oeffnen(t) {
  const p = new Partition(t), art = dateisystem(p.lesen(0, 4096));
  if (art === "exFAT") return new ExFat(p);
  if (art === "FAT") return new Fat(p);
  if (art === "NTFS") return new Ntfs(p);
  if (art === "ext") return new Ext(p);
  throw fehler("Auf diesem Laufwerk ist kein Dateisystem, das Tropfen kennt (exFAT, FAT32, NTFS oder ext4).");
}

/** Leeres exFAT. vorne: Sektoren vor der Partition (Anfang der virtuellen Platte) */
export function formatieren(t, name, vorne) {
  const p = new Partition(t), s = t.bs, g = p.groesse, c = Math.max(s, g <= 256 * 2 ** 20 ? 4096 : g <= 32 * 2 ** 30 ? 32768 : 131072), rund = g >= 2 ** 30 ? 2 ** 20 : 65536, fatAb = 65536;
  let anzahl = Math.floor((g - fatAb) / c); const fatN = hoch(4 * (anzahl + 2), s) * s, haufen = hoch(fatAb + fatN, rund) * rund; anzahl = Math.floor((g - haufen) / c);
  const gross = grosstabelle(), karteN = hoch(anzahl, 8), kc = hoch(karteN, c), gc = hoch(gross.length, c), benutzt = kc + gc + 1, karte = nullen(kc * c), ort = nr => haufen + (nr - 2) * c;
  for (let i = 0; i < benutzt; i++) karte[i >> 3] |= 1 << (i & 7);
  for (let i = 0; i < fatN; i += BLOCK) p.schreiben(fatAb + i, nullen(Math.min(BLOCK, fatN - i)));
  const fat = nullen(4 * (2 + benutzt)); set32(fat, 0, 0xfffffff8); set32(fat, 4, 0xffffffff); const enden = new Set([1 + kc, 1 + kc + gc, 1 + benutzt]);
  for (let i = 2; i < 2 + benutzt; i++) set32(fat, 4 * i, enden.has(i) ? 0xffffffff : i + 1);
  p.schreiben(fatAb, fat); p.schreiben(ort(2), karte); const gt = nullen(gc * c); gt.set(gross); p.schreiben(ort(2 + kc), gt);
  const w = nullen(c), kurz = bytes16(Array.from(name).reduce((a, x) => (a + x).length <= 11 ? a + x : a, ""));
  if (kurz.length) { w[0] = 0x83; w[1] = kurz.length / 2; w.set(kurz, 2); } else w[0] = 3;
  w[32] = 0x81; set32(w, 52, 2); set64(w, 56, karteN); w[64] = 0x82; set32(w, 68, 0xe619d30d); set32(w, 84, 2 + kc); set64(w, 88, gross.length); p.schreiben(ort(1 + benutzt), w);
  const r = nullen(12 * s), nr = new Uint8Array(4); crypto.getRandomValues(nr); r.set([0xeb, 0x76, 0x90]); r.set(Uint8Array.from("EXFAT   ", x => x.charCodeAt(0)), 3);
  set64(r, 64, vorne); set64(r, 72, g / s); set32(r, 80, fatAb / s); set32(r, 84, fatN / s); set32(r, 88, haufen / s); set32(r, 92, anzahl); set32(r, 96, 1 + benutzt); r.set(nr, 100); set16(r, 104, 0x100);
  r[108] = Math.log2(s); r[109] = Math.log2(c / s); r[110] = 1; r[111] = 0x80; r[112] = Math.floor(benutzt * 100 / anzahl); r.fill(0xf4, 120, 510); r[510] = 0x55; r[511] = 0xaa;
  for (let i = 1; i < 9; i++) { r[(i + 1) * s - 2] = 0x55; r[(i + 1) * s - 1] = 0xaa; }
  const pr = summe32(r.subarray(0, 11 * s), [106, 107, 112]); for (let i = 0; i < s; i += 4) set32(r, 11 * s + i, pr);
  p.schreiben(12 * s, r); p.schreiben(0, r); return new ExFat(new Partition(t));
}
