// (3.9.7) .trpf-Dateien prüfen und retten – ohne etwas zu verändern. Dieselbe Prüfung wie tropfen/core/filecheck.py: Jeder Block ist
// einzeln verschlüsselt und geprüft, darum lässt sich genau sagen, WO etwas kaputt ist (abgebrochener Download, defekter USB-Stick).
import { cat, eq, u64be, dateiKopf, dateiSchluessel, dateiBlock, dateiMac, entpacken, sichererName, fromUtf8, Sha512, siegelPruefen, hatFuellung } from "./core.js";
import * as ANG from "./angaben.js";
import { istSiegel } from "./signatur.js";
import { abnehmen, erkennen, schuetzen } from "./fehlerschutz.js";

class Datei {
  constructor(b, k, K) {
    this.b = b; this.k = k; this.K = K; this.dv = k.dv;
    this.mehr = 16 + (k.stage === 3 ? 16 : 0);                          // Prüfsummen je Block (S2, S3)
    this.ende = b.length - (k.stage === 3 ? 32 : 0);                    // hier endet eine vollständige Datei (dahinter der HMAC)
    this.gepackt = !!(k.flags & 1); this.geflickt = false;              // geflickt: eine Längenangabe war kaputt, der Block dahinter aber heil
    this.daten = null; this.rest = 0;                                   // so viele Blöcke gehören zum Inhalt (null: unbekannt); dahinter nur Füllung
    this.letzter = false;                                               // der zuletzt geöffnete Block trägt das Zeichen „letzter“
  }
  /** {n, ct, letzter} an dieser Stelle – oder null, wenn dort kein Block stehen kann */
  satz(pos) {
    if (pos + 4 > this.b.length) return null;
    const n = this.dv.getUint32(pos);
    if (n < this.mehr || n > this.k.maxct || pos + 4 + n > this.b.length) return null;
    const danach = pos + 4 + n;
    return { n, ct: this.b.subarray(pos + 4, danach), letzter: danach + 4 <= this.b.length && this.dv.getUint32(danach) === 0 && danach + 4 === this.ende };
  }
  /** Block i öffnen (Klartext, noch gepackt) – null, wenn die Prüfsumme nicht stimmt */
  async auf(i, ct, letzter) {                                           // abgeschnitten: der echte letzte Block fehlt, alle tragen „nicht letzter“
    for (const l of [letzter, !letzter]) { const p = await dateiBlock(this.K, this.k, i, l, ct).catch(() => null); if (p) { this.letzter = l; return p; } }
    return null;
  }
  /** Hinter dem letzten Block (pos) stehen Länge 0 und bei S3 der HMAC. „“ = genau so; sonst, was damit nicht stimmt. */
  abschluss(pos) {
    const L = this.b.length, soll = pos + 4 + (this.k.stage === 3 ? 32 : 0), null4 = pos + 4 <= L && this.dv.getUint32(pos) === 0;
    if (L > soll && null4) return "Hinter dem Ende stehen noch fremde Daten, der Inhalt ist heil.";
    return L < soll || !null4 ? "Nur der Abschluss mit der Gesamt-Prüfsumme fehlt oder ist beschädigt, der Inhalt ist heil." : "";
  }
  /** Nur das Längenfeld ist kaputt? Ungepackte Blöcke sind alle gleich lang (der letzte füllt den Rest). */
  async ohneLaenge(pos, i) {
    for (const n of new Set([this.k.chunk + this.mehr, this.ende - 4 - (pos + 4), ...(this.daten ? [this.rest + this.mehr] : [])])) {
      if (n < this.mehr || n > this.k.maxct || pos + 4 + n > this.b.length) continue;
      const p = await this.auf(i, this.b.subarray(pos + 4, pos + 4 + n), pos + 8 + n === this.ende);
      if (p) { this.geflickt = true; return { n, p }; }
    }
    return null;
  }
  /** Nächsten heilen Block hinter pos finden: {pos, i, n, p} oder null */
  async suchen(pos, i) {
    const fest = 4 + this.k.chunk + this.mehr;
    if (!this.gepackt && i > 0) {                                       // feste Länge: einfach blockweise weitergehen
      for (let j = i + 1, q = pos + fest; q + 4 < this.b.length; j++, q += fest) {
        const s = this.satz(q), p = s && await this.auf(j, s.ct, s.letzter);
        if (p) return { pos: q, i: j, n: s.n, p };
        const o = await this.ohneLaenge(q, j); if (o) return { pos: q, i: j, n: o.n, p: o.p };
      }
    }
    // sonst (gepackt, oder es fehlen/kommen Bytes dazu): nach etwas suchen, das wie ein Block aussieht, und es prüfen
    const grenze = Math.min(this.b.length, pos + (96 << 20)), hoch = Math.min(255, (this.k.maxct >> 16) + 1);
    for (let a = pos + 1; a < grenze; a++) {
      if (this.b[a] !== 0 || this.b[a + 1] > hoch) continue;
      const s = this.satz(a); if (!s) continue;
      const w = a + 4 + s.n;
      if (!s.letzter) { if (w + 4 > this.b.length) continue; const nl = this.dv.getUint32(w); if (nl < this.mehr || nl > this.k.maxct) continue; }
      const bis = a - pos < 4096 ? i + 2 + Math.floor((a - pos) / Math.max(1, this.mehr + 1)) : i + 12;
      for (let j = i; j < bis; j++) { const p = await this.auf(j, s.ct, s.letzter); if (p) return { pos: a, i: j, n: s.n, p }; }
    }
    return null;
  }
  /** Alle Blöcke der Reihe nach: {i, p, pos} (p null = verloren); am Ende {i: -1, p: "ende" | "abgeschnitten"} */
  async *bloecke() {
    let pos = this.k.hl, i = 0, schluss = false; const L = this.b.length, null4 = q => q + 4 <= L && this.dv.getUint32(q) === 0;
    for (;;) {
      if (schluss || null4(pos) && pos + 4 === this.ende) { yield { i: -1, p: "ende", pos }; return; }
      if (pos + 4 > L) { yield { i: -1, p: "abgeschnitten", pos }; return; }
      const s = this.satz(pos); let p = s && await this.auf(i, s.ct, s.letzter), n = s && s.n;
      if (!p && !this.gepackt && i > 0) { const o = await this.ohneLaenge(pos, i); if (o) { p = o.p; n = o.n; } }
      if (p) { pos += 4 + n; schluss = this.letzter; yield { i, p, pos }; i++; continue; }      // „letzter“: dahinter kommt kein Block mehr
      if (s) {                                                          // Block kaputt, Länge stimmt: der nächste schließt direkt an
        const w = pos + 4 + s.n, t = s.letzter ? null : this.satz(w);
        if (s.letzter || t && await this.auf(i + 1, t.ct, t.letzter)) { pos = w; yield { i, p: null, pos }; i++; continue; }
      }
      const x = await this.suchen(pos, i);
      if (!x) { yield { i, p: null, pos: L }; yield { i: -1, p: "abgeschnitten", pos: L }; return; }
      for (let j = i; j < x.i; j++) yield { i: j, p: null, pos: x.pos };
      pos = x.pos; i = x.i;
    }
  }
  /** Merken, wo der Inhalt aufhört – bei Dateien mit verborgener Größe folgen darauf noch Blöcke ohne Bedeutung */
  metadaten(m) {
    if (!hatFuellung(this.k, m) || !Number.isSafeInteger(m.size) || m.size < 0) return;
    this.daten = Math.ceil(m.size / this.k.chunk); this.rest = m.size ? m.size - (this.daten - 1) * this.k.chunk : 0;
  }
  fuellung(i) { return this.daten != null && i > this.daten; }
  /** Ist dieser gerade geöffnete Block die Unterschrift am Ende? Sie gehört nicht zum Inhalt. */
  siegel(p) { return this.letzter && istSiegel(p); }
  /** Klartext eines Datenblocks (gepackte Dateien: entpackt) – null, wenn er sich nicht entpacken lässt */
  async auspacken(p) { return this.gepackt ? entpacken(p, this.k.chunk).catch(() => null) : p; }
}

async function passend(b, k, bunde) {
  for (const kr of bunde) {
    let K; try { K = await dateiSchluessel(k, kr); } catch { continue; }
    const d = new Datei(b, k, K), s = d.satz(k.hl), p = s && await d.auf(0, s.ct, s.letzter);
    if (p) { try { const meta = JSON.parse(fromUtf8(p)); d.metadaten(meta); return { kr, d, meta, roh: p }; } catch { continue; } }       // Versionen 1/2: S2 passt, S1 nicht
    if (s) { const t = d.satz(k.hl + 4 + s.n); if (t && await d.auf(1, t.ct, t.letzter)) return { kr, d, meta: null }; }   // Metadaten kaputt
  }
  return null;
}

/** (3.9.7) Welcher Schlüsselbund passt? Seine Stelle in bunde oder -1 */
export async function welcherBund(b, bunde) {
  if (erkennen(b)) b = abnehmen(b).inhalt;
  const f = await passend(b, dateiKopf(b), bunde); return f ? bunde.indexOf(f.kr) : -1;
}

/** Prüfen. bunde: Schlüsselbunde (mit name/id). Rückgabe: zustand „ok“ | „reparierbar“ (der Fehlerschutz stellt alles wieder her) | „beschaedigt“ |
 *  „abgeschnitten“ | „schluessel“ (keiner passt) | „keine“ (keine Tropfen-Datei), bund (Name), kr (id), name, groesse, stufe, ordner, bloecke,
 *  verloren (Bytes), schutz (Stufe, 0 = ohne), repariert (so viele kaputte Teile stellt er wieder her), grund, unterschrift ({pk, zeit, ok}|null – nur wenn alles heil ist),
 *  angaben (Ablauf, einmal, Notiz), mehrere (Plätze für Schlüsselbunde, 0 = nur einer) */
export async function pruefeDatei(b, bunde, fort = null) {
  const aus = { zustand: "keine", bund: null, kr: null, name: null, groesse: null, stufe: null, ordner: false, bloecke: 0, verloren: 0, grund: "", dateigroesse: b.length, schutz: 0, repariert: 0, offen: 0, angaben: {}, mehrere: 0, unterschrift: null };
  if (erkennen(b)) {
    let h; try { h = abnehmen(b); } catch (e) { aus.grund = e.message; return aus; }
    b = h.inhalt; aus.schutz = h.stufe; aus.repariert = h.repariert; aus.offen = h.offen;
  }
  let k; try { k = dateiKopf(b); } catch (e) { aus.grund = e.message; return aus; }
  aus.stufe = k.stage; aus.zustand = "schluessel"; aus.mehrere = k.briefe.length;
  const f = await passend(b, k, bunde);
  if (!f) { aus.grund = "Kein Schlüsselbund passt – oder der Anfang der Datei ist beschädigt."; return aus; }
  const { d, meta } = f; aus.bund = f.kr.name || ""; aus.kr = f.kr.id || null;
  if (meta) { aus.name = String(meta.name || ""); aus.groesse = Number(meta.size) || 0; aus.ordner = meta.ordner === true; aus.angaben = ANG.ausMeta(meta); }
  let leerKaputt = false, heil = 0, stand = "ende", letzter = 0, hinten = 0, siegel = null; const kaputt = [], summe = new Sha512();
  for await (const x of d.bloecke()) {
    if (x.i < 0) { stand = x.p; hinten = x.pos; break; }
    if (fort) fort(Math.min(1, x.i * k.chunk / b.length));
    letzter = x.i; if (x.i > 0 && d.siegel(x.p)) { siegel = x.p; continue; }
    if (d.fuellung(x.i)) { leerKaputt = leerKaputt || !x.p; continue; }
    aus.bloecke = x.i;
    let p = x.p; if (p && x.i > 0) { p = await d.auspacken(p); if (p) { heil += p.length; summe.update(p); } }
    if (!p) kaputt.push(x.i);
  }
  aus.verloren = aus.groesse != null ? Math.max(0, aus.groesse - heil) : kaputt.filter(i => i > 0).length * k.chunk;
  if (stand === "abgeschnitten" || aus.groesse != null && !kaputt.length && heil < aus.groesse) { aus.zustand = "abgeschnitten"; aus.grund = "Das Ende der Datei fehlt."; }
  else if (kaputt.length) { aus.zustand = "beschaedigt"; aus.grund = kaputt.length === 1 && kaputt[0] === 0 ? "Der Name und die Größe sind beschädigt, der Inhalt ist heil." : "Ein Teil der Datei ist beschädigt."; }
  else if (leerKaputt) { aus.zustand = "beschaedigt"; aus.grund = "Nur die Füllung zum Verbergen der Größe ist beschädigt, der Inhalt ist heil."; }
  else if (d.geflickt) { aus.zustand = "beschaedigt"; aus.grund = "Nur eine Längenangabe ist beschädigt, der Inhalt ist heil."; }
  else {
    const falsch = d.abschluss(hinten); aus.zustand = falsch ? "beschaedigt" : "ok"; aus.grund = falsch;
    if (!falsch && k.stage === 3) {
      const m = dateiMac(d.K, k).update(b.subarray(k.hl, d.ende)).update(u64be(letzter + 1)).digest().subarray(0, 32), tag = b.subarray(d.ende, d.ende + 32);
      if (tag.length !== 32 || !eq(m, tag)) { aus.zustand = "beschaedigt"; aus.grund = "Nur die Gesamt-Prüfsumme am Ende ist beschädigt, der Inhalt ist heil."; }
    }
  }
  if (meta && meta.unterschrift === 1 && aus.zustand === "ok") {
    if (siegel) aus.unterschrift = siegelPruefen(d.K, siegel, f.roh, summe); else { aus.zustand = "beschaedigt"; aus.grund = "Die Unterschrift am Ende fehlt, der Inhalt ist heil."; }
  }
  if (aus.zustand === "ok" && aus.repariert) { aus.zustand = "reparierbar"; aus.grund = "Die Datei hat kaputte Stellen, aber der Fehlerschutz stellt alles wieder her."; }
  return aus;
}

/** Aus einer beschädigten Datei mit Fehlerschutz wieder eine heile machen: {data, repariert}. Braucht keinen Schlüssel. */
export function repariereDatei(b) {
  if (!erkennen(b)) throw new Error("Diese Datei hat keinen Fehlerschutz – hier hilft nur „Retten“.");
  const h = abnehmen(b);
  if (h.offen) throw new Error("Es ist mehr kaputt, als der Fehlerschutz ausgleichen kann. „Retten“ holt heraus, was noch heil ist.");
  return { data: schuetzen(h.inhalt, h.stufe), repariert: h.repariert };
}

/** Alles Heile retten: {name, data, heil, verloren, ordner}; Lücken sind mit Nullen gefüllt, damit der Rest an seinem Platz bleibt. */
export async function retteDatei(b, kr, fort = null) {
  if (erkennen(b)) b = abnehmen(b).inhalt;
  const k = dateiKopf(b), f = await passend(b, k, [kr]);
  if (!f) throw new Error("Dieser Schlüsselbund passt nicht zu der Datei – oder ihr Anfang ist beschädigt.");
  const angaben = ANG.ausMeta(f.meta || {}); ANG.pruefen(angaben, true);
  const { d, meta } = f, soll = meta && Number.isSafeInteger(meta.size) && meta.size >= 0 ? meta.size : null, teile = [], luecken = []; let heil = 0, lang = 0;
  const bis = n => { if (n > lang) { teile.push(new Uint8Array(n - lang)); luecken.push([lang, n]); lang = n; } };
  for await (const x of d.bloecke()) {
    if (x.i < 0) break;
    if (fort) fort(Math.min(1, x.i * k.chunk / b.length));
    if (x.i === 0 || d.siegel(x.p) || d.fuellung(x.i)) continue;
    const start = (x.i - 1) * k.chunk, p = x.p && await d.auspacken(x.p);
    if (!p) { bis(soll == null ? start + k.chunk : Math.min(soll, start + k.chunk)); continue; }
    bis(start); teile.push(p); lang += p.length; heil += p.length;
  }
  if (soll != null) bis(soll);
  if (!heil && soll !== 0) throw new Error("Es ist kein einziger heiler Block übrig – hier lässt sich nichts retten.");
  const n = sichererName(meta && meta.name, "gerettet.bin"), punkt = n.lastIndexOf(".");
  return { angaben, einmalId: angaben.einmal ? ANG.kennung(k.n2) : "", name: punkt > 0 ? n.slice(0, punkt) + " (gerettet)" + n.slice(punkt) : n + " (gerettet)", data: cat(...teile), heil, verloren: lang - heil, luecken, ordner: !!(meta && meta.ordner === true), typ: String(meta && meta.typ || "") };
}
