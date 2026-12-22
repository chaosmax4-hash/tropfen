// Tropfen-Muster – Zwilling von tropfen/data/muster.py (Beschreibung und Sprache siehe dort): eigene kleine
// Mustersprache für Erweiterungen, ausgeführt als Pike-VM in linearer Zeit (kein Zurückprobieren, kein Einfrieren),
// mit derselben Wirkung wie in der App. Text und Muster werden als Unicode-Zeichen (Codepoints) gelesen, nicht als
// UTF-16-Einheiten – „.“ ist also auch bei Emoji genau ein Zeichen, wie in Python.
export const MAX_PROGRAMM = 4000, MAX_ZAHL = 1000, MAX_GRUPPEN = 9, SCHRITTE_JE_ANWENDUNG = 3000000;
export const LEERRAUM = new Set(Array.from("\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"));
const ZEICHEN = 0, KLASSE = 1, BELIEBIG = 2, TEILE = 3, SPRUNG = 4, MERKE = 5, PRUEFE = 6, TREFFER = 7;
const ANFANG = 0, ENDE = 1, GRENZE = 2, KEINE_GRENZE = 3;
const ZIFFERN = "0123456789", HEX = "0123456789abcdefABCDEF";

export class MusterFehler extends Error { constructor(m) { super(m); this.kind = "input"; } }
export class MusterZuAufwendig extends Error { constructor() { super("Muster zu aufwendig"); } }

const WORT = /^[\p{L}\p{N}_]$/u, wortCache = new Map();
export function istWortzeichen(c) {
  if (c.length === 1 && c.charCodeAt(0) < 128) return c === "_" || (c >= "0" && c <= "9") || (c >= "a" && c <= "z") || (c >= "A" && c <= "Z");
  let r = wortCache.get(c);
  if (r === undefined) { r = WORT.test(c); if (wortCache.size < 50000) wortCache.set(c, r); }
  return r;
}
const ein = s => { let n = 0; for (const _ of s) if (++n > 1) return false; return n === 1; };
const klein1 = c => { const k = c.toLowerCase(); return ein(k) ? k : c; };
const gross1 = c => { const g = c.toUpperCase(); return ein(g) ? g : c; };
const kanon = c => klein1(gross1(c));

function kurz(k, c) {
  switch (k) {
    case "d": return c >= "0" && c <= "9" && c.length === 1;
    case "D": return !(c >= "0" && c <= "9" && c.length === 1);
    case "w": return istWortzeichen(c);
    case "W": return !istWortzeichen(c);
    case "s": return LEERRAUM.has(c);
    case "S": return !LEERRAUM.has(c);
  }
  throw new Error(k);
}
class Klasse {
  constructor(nicht = false) { this.zeichen = new Set(); this.bereiche = []; this.kurz = []; this.nicht = nicht; this.ic = false; }
  roh(c) {
    if (this.zeichen.has(c)) return true;
    const o = c.codePointAt(0);
    for (const [a, b] of this.bereiche) if (a <= o && o <= b) return true;
    for (const k of this.kurz) if (kurz(k, c)) return true;
    return false;
  }
  passt(c) {
    let t = this.roh(c);
    if (!t && this.ic) t = this.roh(klein1(c)) || this.roh(gross1(c)) || this.roh(kanon(c));
    return t !== this.nicht;
  }
}

const STEUER = { n: "\n", t: "\t", r: "\r", f: "\f", v: "\v" };
class Zerleger {
  constructor(muster) { this.m = Array.from(muster); this.i = 0; this.gruppen = 0; }
  fehler(t) { throw new MusterFehler(`Muster ungültig an Stelle ${this.i + 1}: ${t}`); }
  ende() { return this.i >= this.m.length; }
  sieh() { return this.i < this.m.length ? this.m[this.i] : ""; }
  nimm() { return this.m[this.i++]; }
  beginntMit(s) { return this.m.slice(this.i, this.i + s.length).join("") === s; }
  ganz() { const b = this.oder(); if (!this.ende()) this.fehler("„)“ ohne „(“"); return b; }
  oder() { const t = [this.folge()]; while (this.sieh() === "|") { this.nimm(); t.push(this.folge()); } return t.length === 1 ? t[0] : ["oder", t]; }
  folge() { const t = []; while (!this.ende() && this.sieh() !== "|" && this.sieh() !== ")") t.push(this.wiederholung()); return ["folge", t]; }
  wiederholung() {
    const atom = this.atom(), c = this.sieh();
    if (c === "*" || c === "+" || c === "?" || c === "{") {
      if (atom[0] === "pruefe") this.fehler("ein Anker (^ $ \\b \\B) lässt sich nicht wiederholen");
      let lo, hi;
      if (c === "*") { this.nimm(); lo = 0; hi = null; } else if (c === "+") { this.nimm(); lo = 1; hi = null; }
      else if (c === "?") { this.nimm(); lo = 0; hi = 1; } else [lo, hi] = this.zahlen();
      let gierig = true;
      if (this.sieh() === "?") { this.nimm(); gierig = false; }
      if ("*+?{".includes(this.sieh()) && this.sieh() !== "") this.fehler("zwei Wiederholungen hintereinander – bitte mit (?: … ) klammern");
      return ["wdh", atom, lo, hi, gierig];
    }
    return atom;
  }
  zahlen() {
    const start = this.i; this.nimm();
    const zahl = () => { const j = this.i; while (this.sieh() !== "" && ZIFFERN.includes(this.sieh())) this.nimm(); return this.i > j ? parseInt(this.m.slice(j, this.i).join(""), 10) : null; };
    const lo = zahl(); let hi = lo;
    if (lo === null) { this.i = start; this.fehler("„{“ ohne Zahl – ein wörtliches { bitte als \\{ schreiben"); }
    if (this.sieh() === ",") { this.nimm(); hi = zahl(); }
    if (this.sieh() !== "}") { this.i = start; this.fehler("„{“ ohne passendes „}“ – ein wörtliches { bitte als \\{ schreiben"); }
    this.nimm();
    if (lo > MAX_ZAHL || (hi !== null && hi > MAX_ZAHL)) this.fehler(`Wiederholung höchstens ${MAX_ZAHL}`);
    if (hi !== null && hi < lo) this.fehler("{m,n} mit n kleiner als m");
    return [lo, hi];
  }
  atom() {
    const c = this.nimm();
    if (c === "(") {
      let nr;
      if (this.beginntMit("?:")) { this.i += 2; nr = null; }
      else if (this.sieh() === "?") this.fehler("(? … ) gibt es hier nur als (?: … ) – keine Vorschau/Rückschau, keine Namen, keine Schalter");
      else { this.gruppen++; if (this.gruppen > MAX_GRUPPEN) this.fehler(`höchstens ${MAX_GRUPPEN} Gruppen`); nr = this.gruppen; }
      const inner = this.oder();
      if (this.sieh() !== ")") this.fehler("„(“ ohne „)“");
      this.nimm();
      return ["gruppe", nr, inner];
    }
    if (c === ")") { this.i--; this.fehler("„)“ ohne „(“"); }
    if (c === "[") return this.klasse();
    if (c === "]") { this.i--; this.fehler("„]“ ohne „[“ – ein wörtliches ] bitte als \\] schreiben"); }
    if (c === "}") { this.i--; this.fehler("„}“ ohne „{“ – ein wörtliches } bitte als \\} schreiben"); }
    if ("*+?{".includes(c)) { this.i--; this.fehler("nichts zum Wiederholen davor"); }
    if (c === ".") return ["beliebig"];
    if (c === "^") return ["pruefe", ANFANG];
    if (c === "$") return ["pruefe", ENDE];
    if (c === "\\") return this.flucht(false);
    return ["zeichen", c];
  }
  flucht(inKlasse) {
    if (this.ende()) this.fehler("„\\“ am Ende");
    const c = this.nimm();
    if ("dDwWsS".includes(c)) return ["kurz", c];
    if ((c === "b" || c === "B") && !inKlasse) return ["pruefe", c === "b" ? GRENZE : KEINE_GRENZE];
    if (Object.prototype.hasOwnProperty.call(STEUER, c)) return ["zeichen", STEUER[c]];
    if (c === "x" || c === "u") {
      const n = c === "x" ? 2 : 4, h = this.m.slice(this.i, this.i + n);
      if (h.length !== n || h.some(x => !HEX.includes(x) || x === "")) this.fehler(`\\${c} braucht ${n} Hex-Ziffern`);
      this.i += n;
      const cp = parseInt(h.join(""), 16);
      if (cp >= 0xd800 && cp <= 0xdfff) this.fehler("Ersatzzeichen (Surrogat) nicht erlaubt");
      return ["zeichen", String.fromCodePoint(cp)];
    }
    if (ZIFFERN.includes(c)) this.fehler("Rückverweise (\\1 …) gibt es im Muster nicht – nur im Ersatztext");
    if (istWortzeichen(c)) this.fehler(`unbekanntes Zeichen \\${c}`);
    return ["zeichen", c];
  }
  klasse() {
    const k = new Klasse(false);
    if (this.sieh() === "^") { this.nimm(); k.nicht = true; }
    let erst = true;
    for (;;) {
      if (this.ende()) this.fehler("„[“ ohne „]“");
      if (this.sieh() === "]") { if (erst) this.fehler("leere Zeichenklasse [] – ein wörtliches ] bitte als \\] schreiben"); this.nimm(); break; }
      erst = false;
      const a = this.klassenZeichen();
      if (a[0] === "kurz") { k.kurz.push(a[1]); continue; }
      const nach = this.m[this.i + 1];
      if (this.sieh() === "-" && nach !== undefined && nach !== "]") {
        this.nimm();
        const b = this.klassenZeichen();
        if (b[0] === "kurz") this.fehler("Bereich mit \\d/\\w/\\s geht nicht");
        if (b[1].codePointAt(0) < a[1].codePointAt(0)) this.fehler("Bereich rückwärts (z. B. z-a)");
        k.bereiche.push([a[1].codePointAt(0), b[1].codePointAt(0)]);
      } else k.zeichen.add(a[1]);
    }
    return ["klasse", k];
  }
  klassenZeichen() { const c = this.nimm(); return c === "\\" ? this.flucht(true) : ["zeichen", c]; }
}

class Uebersetzer {
  constructor(ic) { this.p = []; this.ic = ic; }
  neu(...b) { this.p.push(b); if (this.p.length > MAX_PROGRAMM) throw new MusterFehler(`Muster zu groß (mehr als ${MAX_PROGRAMM} Schritte nach dem Ausschreiben der Wiederholungen)`); return this.p.length - 1; }
  teile(s, weiter, raus, gierig) { [this.p[s][1], this.p[s][2]] = gierig ? [weiter, raus] : [raus, weiter]; }
  knoten(n) {
    switch (n[0]) {
      case "zeichen": this.neu(ZEICHEN, this.ic ? kanon(n[1]) : n[1]); break;
      case "kurz": { const k = new Klasse(); k.kurz.push(n[1]); this.neu(KLASSE, k); break; }
      case "klasse": n[1].ic = this.ic; this.neu(KLASSE, n[1]); break;
      case "beliebig": this.neu(BELIEBIG); break;
      case "pruefe": this.neu(PRUEFE, n[1]); break;
      case "folge": for (const t of n[1]) this.knoten(t); break;
      case "oder": {
        const spr = [];
        n[1].forEach((t, j) => {
          if (j < n[1].length - 1) {
            const s = this.neu(TEILE, 0, 0); this.p[s][1] = this.p.length; this.knoten(t);
            spr.push(this.neu(SPRUNG, 0)); this.p[s][2] = this.p.length;
          } else this.knoten(t);
        });
        for (const s of spr) this.p[s][1] = this.p.length;
        break;
      }
      case "gruppe": if (n[1] !== null) this.neu(MERKE, 2 * n[1]); this.knoten(n[2]); if (n[1] !== null) this.neu(MERKE, 2 * n[1] + 1); break;
      case "wdh": {
        const [, atom, lo, hi, gierig] = n;
        for (let i = 0; i < lo; i++) this.knoten(atom);
        if (hi === null) { const l1 = this.neu(TEILE, 0, 0); this.knoten(atom); this.neu(SPRUNG, l1); this.teile(l1, l1 + 1, this.p.length, gierig); }
        else {
          const offen = [];
          for (let i = 0; i < hi - lo; i++) { offen.push(this.neu(TEILE, 0, 0)); this.knoten(atom); }
          const ende = this.p.length;
          for (const s of offen) this.teile(s, s + 1, ende, gierig);
        }
        break;
      }
      default: throw new Error(n[0]);
    }
  }
}

export class Muster {
  constructor(muster, grossKleinEgal = false) {
    if (typeof muster !== "string" || !muster) throw new MusterFehler("Muster ist leer.");
    for (const c of muster) { const o = c.codePointAt(0); if (o >= 0xd800 && o <= 0xdfff) throw new MusterFehler("Muster enthält ungültige Zeichen (Surrogate)."); }
    const z = new Zerleger(muster), baum = z.ganz(), u = new Uebersetzer(grossKleinEgal);
    u.knoten(baum); u.neu(TREFFER);
    this.programm = u.p; this.gruppen = z.gruppen; this.ic = grossKleinEgal; this.muster = muster;
  }
  // t = Array der Zeichen (Codepoints); Rückgabe Grenzen [s0, e0, s1, e1, …] (-1 = nicht beteiligt) oder null
  suche(t, pos = 0, budget = null, takt = null) {
    const prog = this.programm, n = t.length, ic = this.ic, anz = 2 * (this.gruppen + 1);
    if (!takt) takt = [new Int32Array(prog.length).fill(-1), 0];
    const stempel = takt[0];
    let treffer = null, jetzt = ++takt[1], aktuell = [], sp = pos, rest = budget ? budget[0] : null;
    for (;;) {
      if (treffer === null) { const g0 = new Array(anz).fill(-1); g0[0] = sp; this.dazu(aktuell, 0, g0, sp, t, n, stempel, jetzt); }
      else if (!aktuell.length) break;
      if (rest !== null) { rest -= aktuell.length + 1; if (rest <= 0) { budget[0] = 0; throw new MusterZuAufwendig(); } }
      const c = sp < n ? t[sp] : null, ck = ic && c !== null ? kanon(c) : null;
      const naechste = [], spaeter = ++takt[1];
      for (const [pc, g] of aktuell) {
        const b = prog[pc], op = b[0];
        if (op === TREFFER) { treffer = g; break; }
        if (c === null) continue;
        let ok;
        if (op === ZEICHEN) ok = (ic ? ck : c) === b[1];
        else if (op === KLASSE) ok = b[1].passt(c);
        else if (op === BELIEBIG) ok = c !== "\n";
        else ok = false;
        if (ok) this.dazu(naechste, pc + 1, g, sp + 1, t, n, stempel, spaeter);
      }
      if (c === null) break;
      aktuell = naechste; jetzt = spaeter; sp++;
    }
    if (rest !== null) budget[0] = rest;
    return treffer;
  }
  dazu(liste, pc0, g0, sp, t, n, stempel, stamp) {
    const prog = this.programm, stapel = [[pc0, g0]];
    while (stapel.length) {
      const [pc, g] = stapel.pop();
      if (stempel[pc] === stamp) continue;
      stempel[pc] = stamp;
      const b = prog[pc], op = b[0];
      if (op === SPRUNG) stapel.push([b[1], g]);
      else if (op === TEILE) { stapel.push([b[2], g]); stapel.push([b[1], g]); }
      else if (op === MERKE) { const g2 = g.slice(); g2[b[1]] = sp; stapel.push([pc + 1, g2]); }
      else if (op === PRUEFE) {
        const k = b[1];
        let ok;
        if (k === ANFANG) ok = sp === 0;
        else if (k === ENDE) ok = sp === n;
        else { const vor = sp > 0 && istWortzeichen(t[sp - 1]), nach = sp < n && istWortzeichen(t[sp]); ok = (vor !== nach) === (k === GRENZE); }
        if (ok) stapel.push([pc + 1, g]);
      } else if (op === TREFFER) { const g2 = g.slice(); g2[1] = sp; liste.push([pc, g2]); }
      else liste.push([pc, g]);
    }
  }
  ersetze(vorlage, text, budget = null) {
    if (!budget) budget = [SCHRITTE_JE_ANWENDUNG];
    const t = Array.from(text), n = t.length, aus = [], takt = [new Int32Array(this.programm.length).fill(-1), 0];
    let last = 0, pos = 0;
    while (pos <= n) {
      const g = this.suche(t, pos, budget, takt);
      if (!g) break;
      const s = g[0], e = g[1];
      aus.push(t.slice(last, s).join(""), this.fuelle(vorlage, t, g)); last = e;
      pos = e === s ? e + 1 : e;
    }
    aus.push(t.slice(last).join(""));
    return aus.join("");
  }
  fuelle(vorlage, t, g) {
    if (!vorlage.includes("\\")) return vorlage;
    const v = Array.from(vorlage), aus = [];
    for (let i = 0; i < v.length;) {
      if (v[i] === "\\" && i + 1 < v.length && ZIFFERN.includes(v[i + 1]) && v[i + 1] !== "") {
        const k = +v[i + 1];
        if (k <= this.gruppen && g[2 * k] >= 0) aus.push(t.slice(g[2 * k], g[2 * k + 1]).join(""));
        i += 2;
      } else aus.push(v[i++]);
    }
    return aus.join("");
  }
}
