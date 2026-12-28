// (3.9.7) Laufwerk-Dateien (.tlw) in Browser und Discord: öffnen, ansehen, füllen, neu anlegen – dieselben Dateien wie am PC und am Handy.
// Zwilling von tropfen/laufwerk/kopf.py (Kopf, Schlüsselplätze), volume.py (Sektoren), geheimfach.py (Öffnen) und datei.py; Aufbau und Begründungen stehen dort.
// Läuft im Rechen-Thread. Gelesen wird stückweise aus der Datei selbst, sie muss nie ganz in den Arbeitsspeicher. Geändertes bleibt verschlüsselt im Speicher,
// bis man speichert: Browser dürfen nicht mitten in eine Datei schreiben (Chrome und Edge schon, wenn man sie dort über „Öffnen“ gewählt hat).
import * as T from "./core.js";
import { KAPUTT, formatieren, nameHinein, nummeriert, oeffnen as dateisystemOeffnen } from "./inhalt.js";
import { crc32 } from "./crc.js";
import { canon } from "./sync.js";
import { wh2Lesen, wh2Neu } from "./tresor.js";

const MiB = 2 ** 20, META = 32 * MiB, HDR = 65536, VORNE = MiB, KLEINSTE_DATEN = 16 * MiB;
export const KLEINSTE = 64 * MiB, ENDUNG = ".tlw";
/** „1,5 GB“, „700 MB“, „2“ (GB) → Byte, auf ganze MiB (datei.py groesse_lesen) */
export function groesseLesen(text) {
  let t = String(text).trim().replace(",", ".").toUpperCase().replace(/ /g, ""), mal = 2 ** 30;
  for (const [ende, m] of [["TB", 2 ** 40], ["GB", 2 ** 30], ["MB", MiB]]) if (t.endsWith(ende)) { t = t.slice(0, -2); mal = m; break; }
  const n = /^\d*\.?\d+$|^\d+\.$/.test(t) ? +t : 0; if (!(n > 0) || n * mal > 2 ** 48) throw fehler("Bitte eine Größe angeben, zum Beispiel „2 GB“ oder „500 MB“.");
  return Math.floor(n * mal / MiB) * MiB;
}
const MAGIC = "TROPFEN-LAUFWERK", C3 = "S1(1a-1d, Daten)>S2 aes-256-xts>S3 aes-256-xts", C6 = C3 + ">kalyna-128/256-xts>kuznyechik-xts>sm4-xts>aria-256-xts";
const MASTER = { 3: 192, 6: 448 }, A2 = [2, 128000, 4], A2_S3 = [4, 327680, 4], SC = [1 << 17, 8, 1];
const fehler = (s, kind = "input") => new T.TropfenError(s, kind);
const KEINS = "Das ist keine Laufwerk-Datei von Tropfen – oder ihr Kopf ist beschädigt. Mit einer Kopf-Sicherung geht sie am PC im Fenster „Laufwerke“ vielleicht wieder auf.";
const ANDERS = "Diese Laufwerk-Datei kann nur die Tropfen-App am PC öffnen: Sie ist aus einer sehr alten Fassung oder wird gerade noch umgewandelt.";
const utf8 = T.utf8, leer = new Uint8Array(0);

// ---------------------------------------------------------------- Bausteine
export function hkdf256(ikm, salz, info, n = 32) {
  const prk = T.hmac256(salz.length ? salz : new Uint8Array(32), ikm); let t = leer, aus = leer;
  for (let i = 1; aus.length < n; i++) { t = T.hmac256(prk, T.cat(t, info, Uint8Array.of(i))); aus = T.cat(aus, t); }
  return aus.slice(0, n);
}
const gcm = async (key, nonce, aad, d, auf) => {
  const k = await crypto.subtle.importKey("raw", key, "AES-GCM", false, [auf ? "decrypt" : "encrypt"]), a = { name: "AES-GCM", iv: nonce, additionalData: aad, tagLength: 128 };
  return new Uint8Array(auf ? await crypto.subtle.decrypt(a, k, d) : await crypto.subtle.encrypt(a, k, d));
};
const b64 = b => { let s = ""; for (const x of b) s += String.fromCharCode(x); return btoa(s); };
const unb64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const le = (n, v) => Uint8Array.from({ length: n }, (_, i) => Math.floor(v / 2 ** (8 * i)) % 256);
const zahlLe = (b, o, n) => { let v = 0; for (let i = n - 1; i >= 0; i--) v = v * 256 + b[o + i]; return v; };
const uuidNeu = () => { const b = T.randomBytes(16); b[6] = b[6] & 15 | 64; b[8] = b[8] & 63 | 128; const h = T.hex(b); return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`; };
const uuidLe = u => { const b = T.unhex(u.replace(/-/g, "")), o = b.slice(); for (const [a, e] of [[0, 4], [4, 6], [6, 8]]) o.set(b.slice(a, e).reverse(), a); return o; };
export function aufteilung(size, bs) {
  if (![512, 1024, 2048, 4096].includes(bs) || size % bs || size - META < KLEINSTE_DATEN) throw fehler(KEINS);
  const daten = (size - META) / bs, pad = VORNE / bs; return { sektoren: size / bs, daten, metaStart: daten, pad, virt: pad + daten + pad };
}

// ---------------------------------------------------------------- Träger: die Datei und darüber, was geändert ist
const STUECK = 262144, IM_SPEICHER = 256;
/** f: Blob/File (im Rechen-Thread sofort lesbar über FileReaderSync), Uint8Array (Prüfungen) oder null = neue, leere Datei der Größe size; zufall: Leeres ist Zufall statt Nullen */
export class Traeger {
  constructor(f, size = f.size ?? f.length, zufall = false) { this.f = f; this.size = size; this.neu = new Map(); this.zaehler = 0; this.zufall = zufall; }
  _alt(ab, n) {
    if (!this.f) return this.zufall ? T.randomBytes(n) : new Uint8Array(n);
    let b;
    if (this.f instanceof Uint8Array) b = this.f.slice(ab, ab + n);
    else try { b = new Uint8Array(new FileReaderSync().readAsArrayBuffer(this.f.slice(ab, ab + n))); } catch { throw fehler("Die Laufwerk-Datei lässt sich nicht mehr lesen. Hat ein anderes Programm sie geändert? Bitte noch einmal öffnen."); }
    if (b.length !== n) throw fehler("Unerwartetes Dateiende");
    return b;
  }
  /** geändertes Stück als Bytes (liegt es schon in einem Blob, wieder herausholen) */
  _stueck(i, zumAendern) {
    let s = this.neu.get(i);
    if (s && s.blob) { const b = new Uint8Array(new FileReaderSync().readAsArrayBuffer(s.blob.slice(s.ab, s.ab + s.n))); if (!zumAendern) return b; s = b; this.neu.set(i, s); this.zaehler++; }
    if (!s && zumAendern) { const a = i * STUECK; s = this._alt(a, Math.min(STUECK, this.size - a)); this.neu.set(i, s); this.zaehler++; }
    return s;
  }
  lesen(ab, n) {
    if (ab < 0 || ab + n > this.size) throw fehler(KAPUTT);
    let da = false; for (let i = Math.floor(ab / STUECK); i * STUECK < ab + n; i++) if (this.neu.has(i)) { da = true; break; }
    if (!da) return this._alt(ab, n);
    const aus = new Uint8Array(n);
    for (let p = ab; p < ab + n;) { const i = Math.floor(p / STUECK), o = p - i * STUECK, m = Math.min(STUECK - o, ab + n - p), s = this._stueck(i, false); aus.set(s ? s.subarray(o, o + m) : this._alt(p, m), p - ab); p += m; }
    return aus;
  }
  schreiben(ab, d) {
    if (ab < 0 || ab + d.length > this.size) throw fehler(KAPUTT);
    for (let p = ab; p < ab + d.length;) {
      const i = Math.floor(p / STUECK), o = p - i * STUECK, m = Math.min(STUECK - o, ab + d.length - p);
      if (!o && m === Math.min(STUECK, this.size - i * STUECK)) { const s = this.neu.get(i); if (!s || s.blob) this.zaehler++; this.neu.set(i, d.slice(p - ab, p - ab + m)); } else this._stueck(i, true).set(d.subarray(p - ab, p - ab + m), o);
      p += m;
    }
    if (this.zaehler > IM_SPEICHER) this.auslagern();
  }
  /** Viel Geändertes: in einen Blob – den legt der Browser selbst auf die Platte, wenn er groß wird */
  auslagern() {
    if (typeof Blob === "undefined" || typeof FileReaderSync === "undefined") { this.zaehler = 0; return; }
    const l = [...this.neu].filter(x => !x[1].blob), blob = new Blob(l.map(x => x[1])); let ab = 0;
    for (const [i, s] of l) { this.neu.set(i, { blob, ab, n: s.length }); ab += s.length; }
    this.zaehler = 0;
  }
  /** Früher Geändertes wieder darüberlegen (stuecke()): nach dem Sperren oder einem neuen Rechen-Thread. Es ist verschlüsselt, wie in der Datei */
  einspielen(stuecke) {
    for (const [ab, d] of stuecke) for (let p = 0, n = d.length ?? d.size; p < n; p += STUECK) { const m = Math.min(STUECK, n - p); this.neu.set((ab + p) / STUECK, d.length === undefined ? { blob: d, ab: p, n: m } : d.slice(p, p + m)); }
    return this;
  }
  get geaendert() { let n = 0; for (const s of this.neu.values()) n += s.blob ? s.n : s.length; return n; }
  /** [[ab, Uint8Array | Blob], …] der Reihe nach, Nachbarn aus demselben Blob zusammen */
  stuecke() {
    const aus = [];
    for (const [i, s] of [...this.neu].sort((a, b) => a[0] - b[0])) {
      const l = aus[aus.length - 1], ab = i * STUECK;
      if (l && s.blob && l.blob === s.blob && l.bis === s.ab && l.ab + (l.bis - l.von) === ab) l.bis += s.n; else aus.push(s.blob ? { ab, blob: s.blob, von: s.ab, bis: s.ab + s.n } : { ab, d: s });
    }
    return aus.map(x => [x.ab, x.blob ? x.blob.slice(x.von, x.bis) : x.d]);
  }
}
class Ausschnitt { constructor(t, ab, size) { this.t = t; this.ab = ab; this.size = size; } lesen(a, n) { return this.t.lesen(this.ab + a, n); } schreiben(a, d) { this.t.schreiben(this.ab + a, d); } }

// ---------------------------------------------------------------- Kopf und Schlüsselplätze
const kopfMac = master => hkdf256(master, leer, utf8("Tropfen-LW/kopf-mac"));
const KLEIN = 4096, FACH_MIN = 80 * MiB, SCHADEN = "Das Dateisystem auf diesem Laufwerk ist beschädigt. Bitte zuerst prüfen lassen (chkdsk).";
const macVon = (kopf, master) => { const { mac, ...rest } = kopf; return T.hex(T.hmac256(kopfMac(master), utf8(canon(rest)))); };
const ganz = x => Number.isSafeInteger(x);
function kopfFelderOk(d) {
  return d && typeof d === "object" && !Array.isArray(d) && ganz(d.v) && /^[0-9a-f]{32}$/.test(d.uuid) && [512, 1024, 2048, 4096].includes(d.bs) && ganz(d.sektoren) && d.sektoren >= 0 && ganz(d.seq ?? 0) && (d.seq ?? 0) >= 0
    && ["fertig", "verschluesseln", "entschluesseln", "klar"].includes(d.zustand) && Array.isArray(d.slots ?? []) && (d.slots ?? []).length <= 64 && (d.slots ?? []).every(s => s && typeof s === "object" && typeof s.id === "string" && typeof s.art === "string")
    && ["name", "art", "ordner", "ordner_zustand", "erstellt", "buchstabe"].every(k => typeof (d[k] ?? "") === "string");
}
function kopfLesen(b) {
  if (T.hex(b.subarray(0, 16)) !== T.hex(utf8(MAGIC))) return null;
  const v = zahlLe(b, 16, 2), n = zahlLe(b, 20, 4); if (v > 6) return { zuNeu: true };
  if (n > HDR - 64) return null;
  const roh = b.subarray(64, 64 + n); if (!T.eq(T.sha256(roh), b.subarray(24, 56))) return null;
  try { const d = JSON.parse(T.fromUtf8(roh)); return kopfFelderOk(d) && d.v === v ? d : null; } catch { return null; }
}
function kopfBytes(kopf, master) {
  const roh = utf8(canon({ ...kopf, mac: macVon(kopf, master) })), b = new Uint8Array(HDR); if (roh.length > HDR - 64) throw fehler("Kopf zu groß (zu viele Schlüsselplätze)");
  b.set(utf8(MAGIC)); b.set(le(2, kopf.v), 16); b.set(le(4, roh.length), 20); b.set(T.sha256(roh), 24); b.set(roh, 64); return b;
}
const a2Ok = v => Array.isArray(v) && v.length === 3 && v.every(ganz) && v[0] >= 1 && v[0] <= 10 && v[1] >= 8192 && v[1] <= 1 << 20 && v[2] >= 1 && v[2] <= 8;
const scOk = v => Array.isArray(v) && v.length === 3 && v.every(ganz) && v[0] >= 1024 && v[0] <= 1 << 20 && (v[0] & v[0] - 1) === 0 && v[1] === 8 && v[2] === 1;
/** leer = in Ordnung, sonst warum nicht – vor jeder Ableitung (kopf.py slot_pruefen) */
export function platzPruefen(s) {
  if (!s || typeof s !== "object" || !/^[0-9a-f]{8}$/.test(s.id)) return "Kennung ungültig";
  if (!["bund", "wiederherstellung2", "auto", "datei"].includes(s.art)) return "unbekannte Art";
  for (const [f, n] of [["salz", 32], ["nonce", 12], ["ct", 0]]) {
    if (typeof s[f] !== "string" || s[f].length > 800) return f + " fehlt";
    let b; try { b = unb64(s[f]); } catch { return f + " ist kein Base64"; }
    if (n ? b.length !== n : b.length !== 208 && b.length !== 464) return f + " hat die falsche Länge";
  }
  const k = s.kdf; if (s.art !== "bund") return k == null || typeof k === "object" && !Object.keys(k).length ? "" : "Ableitungs-Werte, wo keine hingehören";
  return k == null || typeof k === "object" && Object.keys(k).every(x => ["a2", "a2s3", "sc"].includes(x)) && a2Ok(k.a2) && scOk(k.sc) && (k.a2s3 == null || a2Ok(k.a2s3)) ? "" : "Ableitungs-Werte ungültig";
}
/** Schlüsselbund → die drei Geheimnisse für S1, S2, S3 */
export function bundTeile(kr) {
  if (!["s1_master", "s2_master", "s3_master"].every(k => String(kr[k] || "").trim())) throw fehler("Schlüsselbund unvollständig: Master S1, Master S2 und Master S3 werden alle gebraucht");
  return [T.nfkc(kr.s1_master), T.nfkc(kr.s2_master), T.s3Secret(kr.s3_master, T.parseExtra(kr.s3_zusatzschluessel || ""))];
}
function bundKek(teile, salz, kdf, melden = null) {
  const k = kdf ? { a2: kdf.a2, a2s3: kdf.a2s3 || kdf.a2, sc: kdf.sc } : { a2: A2, a2s3: A2_S3, sc: SC }, ks = [];
  ["S1", "S2", "S3"].forEach((st, i) => { const s = hkdf256(salz, leer, utf8("Tropfen-LW/bund/salz/" + st)); ks.push(T.kdfChain(teile[i], s.slice(0, 16), utf8("Tropfen-LW/bund/" + st), i === 2 ? k.a2s3 : k.a2, k.sc)); if (melden) melden((i + 1) / 3); });
  return hkdf256(T.cat(...ks), salz, utf8("Tropfen-LW/bund/kek"));
}
const whKek = (wh, salz) => hkdf256(T.sha512(utf8(wh)), salz, utf8("Tropfen-LW/wiederherstellung2"));
const platzAad = (vid, s) => T.cat(utf8("Tropfen-LW|"), vid, utf8(`|${s.id}|${s.art}`));
/** Hauptschlüssel oder null */
async function platzOeffnen(vid, s, geheim, melden) {
  const salz = unb64(s.salz); let kek;
  if (s.art === "bund") kek = bundKek(geheim.teile, salz, s.kdf, melden);
  else if (s.art === "wiederherstellung2") kek = whKek(geheim.wh, salz);
  else kek = hkdf256(geheim.datei, salz, utf8("Tropfen-LW/" + s.art));
  try { return await gcm(kek, unb64(s.nonce), platzAad(vid, s), unb64(s.ct), true); } catch { return null; }
}
async function platzNeu(vid, master, art, geheim, name, kdf) {
  const s = { id: T.hex(T.randomBytes(4)), art, name: name.slice(0, 60), zeit: jetzt(), salz: b64(T.randomBytes(32)), nonce: b64(T.randomBytes(12)) }, salz = unb64(s.salz);
  if (art === "bund") s.kdf = kdf ? { a2: kdf.a2, a2s3: kdf.a2s3 || kdf.a2, sc: kdf.sc } : { a2: A2, a2s3: A2_S3, sc: SC };
  const kek = art === "bund" ? bundKek(geheim.teile, salz, s.kdf) : whKek(geheim.wh, salz); s.ct = b64(await gcm(kek, unb64(s.nonce), platzAad(vid, s), master, false)); return s;
}
const jetzt = () => { const d = new Date(), z = x => String(x).padStart(2, "0"); return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}T${z(d.getHours())}:${z(d.getMinutes())}:${z(d.getSeconds())}`; };

// ---------------------------------------------------------------- Sektoren
class Sektoren {
  constructor(master, bs) { const s = new T.S1Daten(master.slice(0, 64), utf8("Tropfen-LW/S1-Daten")); this.tab = T.cat(s.T, s.Ti, s.kTrans, s.kMask); this.xts = master.slice(64, 192); this.mehr = master.length > 192 ? master.slice(192) : null; this.bs = bs; }
  rechnen(d, sektor, ent) { return T.lwSektoren(this.tab, this.xts, this.mehr, sektor, this.bs, d, ent); }
}
/** Der Datenbereich als Träger für das Dateisystem (inhalt.js) */
class Daten {
  constructor(t, master, bs, sektoren) { this.t = t; this.bs = bs; this.groesse = sektoren * bs; this.x = new Sektoren(master, bs); this.nurLesen = false; this.schutz = null; }
  lesen(ab, n) { return this.x.rechnen(this.t.lesen(ab, n), ab / this.bs, true); }
  schreiben(ab, d) {
    if (this.schutz !== null && ab + d.length > this.schutz) throw fehler("Dort liegt das Geheimfach");
    this.t.schreiben(ab, this.x.rechnen(d, ab / this.bs, false));
  }
}

// ---------------------------------------------------------------- Geheimfach (geheimfach.py oeffnen)
const PLATZ = 512, RUMPF = 4096, AAD_P = utf8("Tropfen-LW/geheimfach/platz"), AAD_K = utf8("Tropfen-LW/geheimfach/kopf");
async function fachOeffnen(t, lay, bs, geheim, beide) {
  const ende = lay.daten * bs; if (ende < 2 * KLEINSTE) return null;
  const orte = [ende - HDR, ende - META], roh = orte.map(p => t.lesen(p, HDR));
  for (const b of roh.slice(0, beide ? 2 : 1)) {
    const salz = b.slice(0, 32), kek = hkdf256(geheim.teile ? bundKek(geheim.teile, salz, geheim.kdf) : whKek(geheim.wh, salz), salz, utf8("Tropfen-LW/geheimfach/kek")); let master = null;
    for (let i = 0; i < 4 && !master; i++) try { const p = b.slice(32 + i * PLATZ, 32 + (i + 1) * PLATZ), x = await gcm(kek, p.slice(0, 12), AAD_P, p.slice(12, 12 + 2 + 448 + 16), true), n = zahlLe(x, 0, 2); if (n === 192 || n === 448) master = x.slice(2, 2 + n); } catch {}
    if (!master) continue;
    const k = hkdf256(master, leer, AAD_K), gut = [];
    for (const r of roh) try { const x = await gcm(k, r.slice(RUMPF, RUMPF + 12), T.cat(AAD_K, r.slice(0, RUMPF)), r.slice(RUMPF + 12), true), d = JSON.parse(T.fromUtf8(x.slice(4, 4 + zahlLe(x, 0, 4)))); if (kopfFelderOk(d) && d.mac === macVon(d, master)) gut.push(d); } catch {}
    const d = gut.sort((x, y) => (y.seq || 0) - (x.seq || 0))[0], groesse = d && d.sektoren * bs;
    if (!d || d.bs !== bs || groesse < KLEINSTE || groesse > ende) throw fehler("Kopf ist nicht echt (wurde verändert oder ist beschädigt)");
    return { kopf: d, master, ab: ende - groesse, t: new Ausschnitt(t, ende - groesse, groesse) };
  }
  return null;
}

/** Könnten diese 4 KiB Geheimtext sein? (Chi-Quadrat der Byte-Häufigkeit) */
function wieZufall(b) { const z = new Uint32Array(256); for (const x of b) z[x]++; const e = b.length / 256; let s = 0; for (const x of z) s += (x - e) ** 2; s /= e; return s > 120 && s < 400; }
const auffuellen = (b, n) => T.cat(b, T.randomBytes(n - b.length));
async function fachVorn(schloesser, master, salz) {
  const teile = [salz]; for (const g of schloesser) { const kek = hkdf256(g.teile ? bundKek(g.teile, salz) : whKek(g.wh, salz), salz, utf8("Tropfen-LW/geheimfach/kek")), nonce = T.randomBytes(12), x = new Uint8Array(2 + 448); x.set(le(2, master.length)); x.set(master, 2); teile.push(auffuellen(T.cat(nonce, await gcm(kek, nonce, AAD_P, x, false)), PLATZ)); }
  return auffuellen(T.cat(...teile), RUMPF);
}
async function fachKopf(vorn, kopf, master) {
  const roh = utf8(canon({ ...kopf, mac: macVon(kopf, master) })), x = new Uint8Array(HDR - RUMPF - 28), nonce = T.randomBytes(12); if (roh.length > x.length - 4) throw fehler("Kopf zu groß (zu viele Schlüsselplätze)");
  x.set(le(4, roh.length)); x.set(roh, 4); return T.cat(vorn, nonce, await gcm(hkdf256(master, leer, AAD_K), nonce, T.cat(AAD_K, vorn), x, false));
}

// ---------------------------------------------------------------- Laufwerk-Datei
export class LaufwerkDatei {
  constructor(f) {
    this.t = f instanceof Traeger ? f : new Traeger(f); const n = this.t.size; this.fs = null; this.fach = false; this.bs = 0;
    const kopien = []; let neuer = false;
    for (const bs of [512, 4096, 1024, 2048]) {
      if (n % bs || n - META < KLEINSTE_DATEN) continue;
      for (const p of [n - META, n - HDR]) { const d = kopfLesen(this.t.lesen(p, HDR)); if (d && d.zuNeu) neuer = true; else if (d && d.bs === bs && d.sektoren === n / bs) kopien.push(d); }
      if (kopien.length) { this.bs = bs; break; }
    }
    if (!kopien.length) throw fehler(neuer ? "Diese Laufwerk-Datei kommt aus einem neueren Tropfen. Bitte zuerst das Update einspielen." : KEINS);
    this.kopien = kopien.sort((a, b) => (b.seq || 0) - (a.seq || 0)); this.kopf = kopien[0]; this.lay = aufteilung(n, this.bs);
    if (this.kopf.zustand !== "fertig" || this.kopf.v !== 3 && this.kopf.v !== 6 || this.kopf.chiffre !== (this.kopf.v === 6 ? C6 : C3)) throw fehler(ANDERS);
  }
  get name() { return this.kopf.name || ""; }
  /** geheim: {teile} (Schlüsselbund), {wh} (512 Zeichen) oder {datei} (Bytes) */
  async aussen(geheim, melden = null) {
    const arten = geheim.teile ? ["bund"] : geheim.wh ? ["wiederherstellung2"] : ["auto", "datei"], gesehen = new Set(); let kaputt = 0, heil = 0;
    for (const k of this.kopien) for (const s of k.slots || []) {
      const c = canon(s); if (!arten.includes(s.art) || gesehen.has(c)) continue;
      gesehen.add(c); if (platzPruefen(s)) { kaputt++; continue; }
      const m = await platzOeffnen(T.unhex(k.uuid), s, geheim, melden);
      if (m) return this._mit(m);
      heil++;
    }
    if (kaputt && !heil) throw fehler("Der Schlüsselplatz in dieser Laufwerk-Datei ist beschädigt. Versuche es mit dem Wiederherstellungsschlüssel.");
    return false;
  }
  async innen(geheim, beide = false) {
    if (geheim.datei) return false;
    const f = await fachOeffnen(this.t, this.lay, this.bs, geheim, beide); if (!f) return false;
    this.fach = true; this._auf(f.t, f.master, f.kopf); return true;
  }
  /** Geheimfach darin schützen: dorthin schreibt Tropfen dann nichts. false: Der Schlüsselbund passt zu keinem (datei.py schuetzen) */
  async schuetzen(geheim) {
    if (this.fach) throw fehler("Offen ist gerade das Geheimfach selbst. Schützen lässt es sich nur, wenn das äußere Laufwerk offen ist.");
    const f = await fachOeffnen(this.t, this.lay, this.bs, geheim, true); if (!f) return false;
    this.daten.schutz = f.ab; if (this.fs.schreibbar) this.fs.schuetzen(f.ab); return true;
  }
  /** [[erstes Byte, Länge], …] ohne belegte Cluster, auch der Rest hinter dem letzten; letztes: ab hier ist nichts mehr belegt */
  _frei() {
    const fs = this.fs, b = fs.belegt, ende = this.lay.daten * this.bs, aus = []; if (!b || !/^exFAT$|^FAT(16|32)$/.test(fs.art)) return null;
    for (let i = 0; i < b.length;) { const a = b.indexOf(0, i); if (a < 0) break; let e = a; while (e < b.length && !b[e]) e++; aus.push([fs.haufen + a * fs.c, (e - a) * fs.c]); i = e; }
    const rest = fs.haufen + b.length * fs.c; if (rest < ende) aus.push([rest, ende - rest]);
    return { stuecke: aus, letztes: fs.haufen + (b.lastIndexOf(1) + 1) * fs.c, ende };
  }
  /** Größtes Geheimfach, das hier hineinpasst (Byte); 0 = keins */
  fachPlatz() { if (this.fach || this.daten.schutz !== null || this.lay.daten * this.bs < 2 * KLEINSTE) return 0; const f = this._frei(), n = f ? f.ende - Math.ceil(f.letztes / MiB) * MiB : 0; return n >= FACH_MIN ? n : 0; }
  /** Geheimfach anlegen und gleich als exFAT einrichten (geheimfach.py anlegen); liefert nach jedem Stück die fertigen Byte. Danach ist es hier geschützt. */
  async *fachNeuSchritte({ groesse, bund, wh = "", zusatz = false, name = "Tropfen" }) {
    const f = this.fachPlatz() && this._frei(), bs = this.bs, ab = f ? Math.floor((f.ende - groesse) / MiB) * MiB : 0;
    if (!f || groesse < FACH_MIN || ab < f.letztes) throw fehler("So viel Platz ist am Ende des Laufwerks nicht frei.");
    const teile = bundTeile(bund), geheim = [{ teile }, ...(wh ? [{ wh: wh2Lesen(wh) }] : [])];
    for (const s of this.kopf.slots) if (s.art === "bund" && !platzPruefen(s) && await platzOeffnen(T.unhex(this.kopf.uuid), s, { teile }, null)) throw fehler("Dieser Schlüsselbund öffnet schon den äußeren Teil. Das Geheimfach braucht einen anderen.");
    // Steht im freien Platz schon überall Zufall? Sonst fiele das Geheimfach auf: erst alles füllen
    const gesamt = f.stuecke.reduce((s, x) => s + x[1], 0), abstand = Math.max(KLEIN, Math.floor(gesamt / 1500)); let zufall = true, naechste = 0, vor = 0;
    for (const [a, n] of f.stuecke) { for (; zufall && naechste < vor + n; naechste += abstand) { const p = Math.min(a + Math.floor((naechste - vor) / KLEIN) * KLEIN, a + n - KLEIN); if (n >= KLEIN && !wieZufall(this.t.lesen(p, KLEIN))) zufall = false; } vor += n; }
    if (!zufall) for (const [a, n] of f.stuecke) for (let p = a; p < a + n; p += 4 * MiB) { const m = Math.min(4 * MiB, a + n - p); this.t.schreiben(p, T.randomBytes(m)); yield m; }
    const v = zusatz ? 6 : 3, size = f.ende - ab, t = new Ausschnitt(this.t, ab, size), lay = aufteilung(size, bs), master = T.randomBytes(MASTER[v]), x = new Sektoren(master, bs), meta = lay.metaStart * bs;
    const kopf = { v, uuid: this.kopf.uuid, name, bs, sektoren: lay.sektoren, daten: lay.daten, meta: META, chiffre: v === 6 ? C6 : C3, zustand: "fertig", seq: 0, erstellt: jetzt(), art: "container", fs: "exFAT", buchstabe: this.kopf.buchstabe || "", disk_guid: this.kopf.disk_guid, part_guid: this.kopf.part_guid,
      slots: geheim.map((g, i) => ({ id: T.hex(T.randomBytes(4)), art: g.teile ? "bund" : "wiederherstellung2", name: g.teile ? "Schlüsselbund" : "Wiederherstellungsschlüssel", zeit: jetzt(), platz: i })) };
    const [vorn, hinten] = gpt(bs, lay.virt, lay.pad, lay.pad + lay.daten - 1, kopf.disk_guid, kopf.part_guid, "Tropfen");
    t.schreiben(meta + MiB, x.rechnen(vorn, lay.metaStart + MiB / bs, false)); t.schreiben(meta + 2 * MiB, x.rechnen(hinten, lay.metaStart + 2 * MiB / bs, false)); formatieren(new Daten(t, master, bs, lay.daten), name, lay.pad); yield 0;
    for (const p of [size - HDR, meta]) { t.schreiben(p, await fachKopf(await fachVorn(geheim, master, T.randomBytes(32)), kopf, master)); yield 0; }
    for (const g of geheim) { const probe = await fachOeffnen(this.t, this.lay, bs, g, false); if (!probe || !T.eq(probe.master, master) || probe.ab !== ab) throw fehler("Das Geheimfach ging bei der Probe nicht wieder auf."); yield 0; }
    this.daten.schutz = ab; this.fs.schuetzen(ab);
  }
  _mit(master) {
    const echt = this.kopien.filter(k => k.mac === macVon(k, master)); if (!echt.length) throw fehler("Kopf ist nicht echt (wurde verändert oder ist beschädigt)");
    if (master.length !== MASTER[echt[0].v]) throw fehler(ANDERS);
    this._auf(this.t, master, echt[0]); return true;
  }
  _auf(t, master, kopf) { this.kopf = kopf; this.master = master; this.daten = new Daten(t, master, this.bs, aufteilung(kopf.sektoren * this.bs, this.bs).daten); this.fs = dateisystemOeffnen(this.daten); }
  sperren() { this.fs = this.daten = this.master = null; }
}

/** Neue Laufwerk-Datei mit leerem exFAT, gleich offen. → {datei, wh}; wh: Wiederherstellungsschlüssel (8 Zeilen) oder "" */
export async function neueDatei({ groesse, name, bund, bundName = "", mitWh = true, zusatz = false, zufall = false, kdf = null }) {
  groesse = Math.floor(groesse / MiB) * MiB; if (groesse < KLEINSTE) throw fehler("Zu klein – eine Laufwerk-Datei braucht mindestens 64 MB.");
  const bs = 512, lay = aufteilung(groesse, bs), v = zusatz ? 6 : 3, master = T.randomBytes(MASTER[v]), vid = T.randomBytes(16), t = new Traeger(null, groesse, zufall), x = new Sektoren(master, bs), wh = mitWh ? wh2Neu() : "";
  const slots = [await platzNeu(vid, master, "bund", { teile: bundTeile(bund) }, ("Schlüsselbund " + bundName).trim(), kdf)]; if (wh) slots.push(await platzNeu(vid, master, "wiederherstellung2", { wh: wh2Lesen(wh) }, "Wiederherstellungsschlüssel"));
  const kopf = { v, uuid: T.hex(vid), name: Array.from(String(name).trim() || "Tropfen").slice(0, 60).join(""), bs, sektoren: lay.sektoren, daten: lay.daten, meta: META, chiffre: v === 6 ? C6 : C3, zustand: "fertig", seq: 0, erstellt: jetzt(), slots,
    disk_guid: uuidNeu(), part_guid: uuidNeu(), art: "container", fs: "exFAT" };
  const [vorn, hinten] = gpt(bs, lay.virt, lay.pad, lay.pad + lay.daten - 1, kopf.disk_guid, kopf.part_guid, kopf.name), meta = lay.metaStart * bs;
  t.schreiben(meta + MiB, x.rechnen(vorn, lay.metaStart + MiB / bs, false)); t.schreiben(meta + 2 * MiB, x.rechnen(hinten, lay.metaStart + 2 * MiB / bs, false));
  const k = kopfBytes(kopf, master); t.schreiben(meta, k); t.schreiben(groesse - HDR, k);
  formatieren(new Daten(t, master, bs, lay.daten), kopf.name, lay.pad);
  const d = new LaufwerkDatei(t); d._mit(master); return { datei: d, wh };
}
/** GPT der virtuellen Platte mit einer Partition (kopf.py gpt_bauen) */
function gpt(bs, total, first, last, disk, part, name) {
  const esec = 128 * 128 / bs, ent = new Uint8Array(128 * 128), n16 = new Uint8Array(72); [...name].join("").split("").slice(0, 36).forEach((c, i) => n16.set(le(2, c.charCodeAt(0)), 2 * i));
  ent.set(uuidLe("ebd0a0a2-b9e5-4433-87c0-68b6b72699c7")); ent.set(uuidLe(part), 16); ent.set(le(8, first), 32); ent.set(le(8, last), 40); ent[55] = 0x80; ent.set(n16, 56);
  const kopf = (hier, dort, wo) => { const h = new Uint8Array(bs); h.set(utf8("EFI PART")); h.set(le(4, 0x10000), 8); h.set(le(4, 92), 12); h.set(le(8, hier), 24); h.set(le(8, dort), 32); h.set(le(8, 2 + esec), 40); h.set(le(8, total - 2 - esec), 48); h.set(uuidLe(disk), 56); h.set(le(8, wo), 72); h.set(le(4, 128), 80); h.set(le(4, 128), 84); h.set(le(4, crc32(ent)), 88); h.set(le(4, crc32(h.subarray(0, 92))), 16); return h; };
  const vorn = new Uint8Array(VORNE), hinten = new Uint8Array(VORNE); vorn.set([0, 0, 2, 0, 0xee, 255, 255, 255], 446); vorn.set(le(4, 1), 454); vorn.set(le(4, Math.min(total - 1, 0xffffffff)), 458); vorn[510] = 0x55; vorn[511] = 0xaa;
  vorn.set(kopf(1, total - 1, 2), bs); vorn.set(ent, 2 * bs); hinten.set(ent, VORNE - bs - ent.length); hinten.set(kopf(total - 1, 1, total - 1 - esec), VORNE - bs); return [vorn, hinten];
}

// ---------------------------------------------------------------- Aufgaben für den Rechen-Thread (worker.js)
const OFFEN = new Map(), AUFTRAEGE = new Map(); let NR = 0;
const von = id => { const d = OFFEN.get(id); if (!d) throw fehler("Die Laufwerk-Datei ist nicht mehr offen."); return d; };
const zeig = e => ({ name: e.name, ordner: e.ordner, groesse: e.groesse || 0, zeit: e.zeit, verweis: e.verweis });
const stand = (id, d) => ({ id, name: d.name, art: d.fs.art, fach: d.fach, schutz: d.daten.schutz !== null, nur: d.fs.nurLesenGrund(), warnung: d.fs.warnung || (d.fs.unsauber ? "Dieses Laufwerk wurde zuletzt nicht sauber getrennt. Es geht trotzdem auf; lass es bei Gelegenheit unter Windows prüfen (chkdsk)." : ""),
  frei: d.fs.frei, platz: d.fs.platz, geaendert: d.t.geaendert, groesse: d.t.size });
const auftrag = (id, g, mehr = {}) => { const nr = ++NR; AUFTRAEGE.set(nr, { id, g }); return { auftrag: nr, ...mehr }; };

export const LW_OPS = {
  /** was: {datei: Datei oder null (neu, noch nie gespeichert), groesse, zufall, stuecke: Geändertes von vorher}. bunde: [{name, …Schlüsselbund}], wh: Text, oder beides.
      Erst alle außen, dann alle für ein Geheimfach (wie datei.py probieren) */
  /** Kennung aus dem Kopf, ohne etwas zu öffnen (für die Wartezeit nach falschen Versuchen, bremse.js) */
  lw_kennung(was) { return new LaufwerkDatei(new Traeger(was.datei, was.datei ? undefined : was.groesse, was.zufall).einspielen(was.stuecke || [])).kopf.uuid; },
  /** Passt dieser Schlüsselbund von außen? Ob ein Geheimfach darin liegt, verrät Tropfen hier nicht */
  async lw_passt(was, bund) { return !!await new LaufwerkDatei(new Traeger(was.datei)).aussen({ teile: bundTeile(bund) }); },
  async lw_auf(was, bunde, wh, beide = false) {
    const d = new LaufwerkDatei(new Traeger(was.datei, was.datei ? undefined : was.groesse, was.zufall).einspielen(was.stuecke || [])), melden = this && this.melden; let bund = null; const l = [];
    if (wh) { const w = wh2Lesen(wh); if (!w) throw fehler("Das sind keine 512 gültigen Zeichen – bitte die Datei laden oder den Schlüssel ganz einfügen."); l.push({ geheim: { wh: w }, name: "" }); }
    for (const b of bunde || []) try { l.push({ geheim: { teile: bundTeile(b) }, name: b.name || "" }); } catch (e) { if (bunde.length === 1 && !wh) throw e; }
    const n = 2 * l.length; let i = 0;
    for (const innen of [false, true]) for (const x of l) { if (!bund && (innen ? await d.innen(x.geheim, beide) : await d.aussen(x.geheim, melden && (p => melden((i + p) / n))))) bund = x; i++; if (melden) melden(i / n); if (bund) break; }
    if (!bund) return { passt: false, name: d.name };
    const id = ++NR; OFFEN.set(id, d); return { passt: true, bund: bund.name, ...stand(id, d) };
  },
  async lw_neu(o) { const { datei, wh } = await neueDatei(o), id = ++NR; OFFEN.set(id, datei); return { wh, ...stand(id, datei) }; },
  lw_liste(id, pfad) { const d = von(id), o = d.fs.finden(pfad); return { ...stand(id, d), pfad: o.pfad, eintraege: d.fs.liste(o).map(zeig) }; },
  lw_ordner(id, pfad, name) { const d = von(id); d.fs.ordnerNeu(d.fs.finden(pfad), name); },
  lw_um(id, pfad, name) { const d = von(id); d.fs.umbenennen(d.fs.finden(pfad), name); },
  lw_weg(id, pfade) { const d = von(id); for (const e of pfade.map(p => d.fs.finden(p))) d.fs.loeschen(e); },
  lw_da(id, pfad, namen) { const d = von(id), o = d.fs.finden(pfad); return d.fs.darin ? namen.filter(n => d.fs.darin(o, n)) : []; },
  /** Namen so, wie sie hineinkommen: ohne Zeichen, die Windows nicht kennt; frei: mit Nummer, wenn es sie schon gibt */
  lw_namen(id, pfad, namen, frei) { const d = von(id), o = d.fs.finden(pfad); return namen.map(n => { const x = nameHinein(n); return frei ? nummeriert(x, y => !!d.fs.darin(o, y)) : x; }); },
  /** Suche im ganzen Laufwerk: höchstens hoechstens Treffer */
  lw_suche(id, text, hoechstens = 500) { const d = von(id), q = text.toLocaleLowerCase(), aus = []; for (const e of d.fs.baum(d.fs.finden(""))) if (e.eltern && e.name.toLocaleLowerCase().includes(q)) { aus.push({ voll: e.pfad, ...zeig(e) }); if (aus.length >= hoechstens) break; } return aus; },
  lw_zufall(n) { return T.randomBytes(n); },
  /** alles unter diesen Pfaden: [{pfad (ab dem gewählten), voll, ordner, groesse, zeit, verweis}] */
  lw_baum(id, pfade) {
    const d = von(id), aus = [];
    for (const p of pfade) { const oben = d.fs.finden(p), ab = oben.eltern ? oben.pfad.length - oben.name.length : 0; for (const e of d.fs.baum(oben)) if (e.eltern) aus.push({ pfad: e.pfad.slice(ab), voll: e.pfad, ...zeig(e) }); }
    return aus;
  },
  /** eine Datei hineinlegen, Schritt für Schritt (lw_weiter), damit man abbrechen kann. teil: Unterordner ab pfad, werden bei Bedarf angelegt */
  lw_legen(id, pfad, teil, name, f, zeit, ersetzen) {
    const d = von(id), fs = d.fs; let o = fs.finden(pfad);
    for (const t of teil.map(nameHinein)) { const da = fs.darin(o, t); if (da && !da.ordner) throw fehler(`Hier gibt es schon eine Datei mit diesem Namen: „${t}“`); o = da || fs.ordnerNeu(o, t); }
    const n = nameHinein(name), da = fs.darin(o, n), alt = ersetzen && da && !da.ordner ? da : null, q = f && new Traeger(f); if (!q) return { auftrag: 0 };      // nur der Ordner
    return auftrag(id, fs.dateiNeuSchritte(o, alt ? alt.name : nummeriert(n, x => !!fs.darin(o, x)), (ab, m) => q.lesen(ab, m), q.size, zeit, alt));
  },
  /** rechnet höchstens ms Millisekunden weiter → {n: neue Byte, fertig} */
  async lw_weiter(nr, ms = 150) {
    const a = AUFTRAEGE.get(nr); if (!a) throw fehler("Abgebrochen.", "abbruch");
    const t = Date.now(); let n = 0;
    try { for (;;) { const x = await a.g.next(); if (x.done) { AUFTRAEGE.delete(nr); return { n, fertig: true }; } n += x.value; if (Date.now() - t >= ms) return { n, fertig: false }; } } catch (e) { AUFTRAEGE.delete(nr); throw e; }
  },
  lw_holen(id, pfad) { const d = von(id), e = d.fs.finden(pfad); return auftrag(id, d.fs.strom(e), { groesse: e.groesse, zeit: e.zeit, name: e.name }); },
  /** nächstes Stück einer Datei → {data} oder {ende: true} */
  lw_stueck(nr) { const a = AUFTRAEGE.get(nr); if (!a) throw fehler("Abgebrochen.", "abbruch"); const x = a.g.next(); if (x.done) { AUFTRAEGE.delete(nr); return { ende: true }; } return { data: x.value.slice() }; },
  lw_ab(nr) { const a = AUFTRAEGE.get(nr); AUFTRAEGE.delete(nr); if (a) a.g.return(); },
  lw_fachplatz(id) { return von(id).fachPlatz(); },
  lw_fach(id, o) { return auftrag(id, von(id).fachNeuSchritte(o)); },
  lw_whneu() { return wh2Neu(); },
  lw_schutz(id, bund) { return von(id).schuetzen({ teile: bundTeile(bund) }); },
  lw_stand(id) { return stand(id, von(id)); },
  lw_stuecke(id) { return von(id).t.stuecke(); },
  /** Gespeichert: ab jetzt gilt diese Datei, das Geänderte ist darin */
  lw_gespeichert(id, f) { const t = von(id).t; if (f.size !== t.size) throw fehler("Die gespeicherte Datei hat eine andere Größe."); t.f = f; t.neu.clear(); t.zaehler = 0; },
  lw_zu(id) { const d = OFFEN.get(id); if (d) d.sperren(); OFFEN.delete(id); for (const [n, a] of AUFTRAEGE) if (a.id === id) AUFTRAEGE.delete(n); },
};
