// (3.9.7) Stärke eines selbst gewählten Geheimnisses VORSICHTIG schätzen – genau wie tropfen/core/staerke.py
// (gleiche Regeln, gleiche Listen, gleiche Zahlen; tests/test_staerke397.py vergleicht beide).
import { LISTEN } from "./staerke_listen.js";

const PASSWOERTER = new Set(LISTEN.passwoerter), WOERTER = new Set(LISTEN.woerter), TASTATUR = LISTEN.tastatur, LEET = LISTEN.leet;
const VOKALE = new Set(Array.from("aeiouyäöüéèêáàâíìîóòôúùû")), TRENNER = new Set(Array.from("-_./,:;+")), RAND = new Set(Array.from("!?.#*+-_@$%&=~"));
const LAUTE = ["sch", "ch", "ck", "ph", "th", "qu"];
const BIT_BUCHSTABE = 4.70, BIT_ZIFFER = 3.32, BIT_ZEICHEN = 5.0;
const art = c => /\p{L}/u.test(c) ? "L" : /\p{Nd}/u.test(c) ? "D" : /[\p{Zs}\t\n\r]/u.test(c) ? "W" : "S";
const low = s => s.toLowerCase();
const cp = c => c.codePointAt(0);

function teile(s) {
  const out = [];
  for (const c of Array.from(s)) {
    const a = art(c);
    if (out.length && out[out.length - 1][0] === a) out[out.length - 1][1].push(c); else out.push([a, [c]]);
  }
  return out.map(([a, t]) => [a, t.join("")]);
}
function folgen(s, je) {
  const x = Array.from(s), n = x.length;
  let b = 0, i = 0;
  while (i < n) {
    let j = i;
    while (j + 1 < n && x[j + 1] === x[i]) j++;
    if (j - i + 1 >= 3) { b += je + Math.log2(j - i + 1); i = j + 1; continue; }
    if (i + 2 < n) {
      const d = cp(x[i + 1]) - cp(x[i]);
      if (d === 1 || d === -1) {
        j = i + 1;
        while (j + 1 < n && cp(x[j + 1]) - cp(x[j]) === d) j++;
        if (j - i + 1 >= 3) { b += je + Math.log2(j - i + 1) + 1; i = j + 1; continue; }
      }
    }
    b += je; i++;
  }
  return b;
}
function wortartig(s) {
  const x = Array.from(s);
  if (x.length < 4) return false;
  const v = x.filter(c => VOKALE.has(c)).length;
  if (!(v / x.length >= 0.2 && v / x.length <= 0.65)) return false;
  let lauf = 0, i = 0;
  while (i < x.length) {
    if (VOKALE.has(x[i])) { lauf = 0; i++; continue; }
    const g = LAUTE.find(g => x.slice(i, i + g.length).join("") === g);
    lauf++; i += g ? g.length : 1;
    if (lauf >= 7) return false;
  }
  return true;
}
const tastatur = x => Array.from(x).length >= 4 && TASTATUR.some(r => r.includes(x) || Array.from(r).reverse().join("").includes(x));
function buchstaben(t) {
  const lw = low(t), z = Array.from(t), n = z.length;
  let b;
  if (PASSWOERTER.has(lw)) b = 6.0;
  else if (WOERTER.has(lw)) b = 9.0;
  else if (tastatur(lw)) b = 8.0 + Math.log2(n);
  else { b = folgen(lw, BIT_BUCHSTABE); if (wortartig(lw)) b = Math.min(b, 15.0 + Math.max(0, n - 8) * 1.5); }
  const gross = z.filter(c => c !== low(c)).length;
  if (gross === 0) return b;
  if (gross === n || (gross === 1 && z[0] !== low(z[0]))) return b + 1.0;
  return b + Math.min(gross, n);
}
function datum(t) {
  const ok = (d, m) => d >= 1 && d <= 31 && m >= 1 && m <= 12, i = (a, e) => parseInt(t.slice(a, e), 10);
  if (t.length === 8) return (ok(i(0, 2), i(2, 4)) && i(4, 8) >= 1900 && i(4, 8) <= 2099) || (i(0, 4) >= 1900 && i(0, 4) <= 2099 && ok(i(6, 8), i(4, 6)));
  if (t.length === 6) return ok(i(0, 2), i(2, 4));
  if (t.length === 4) return ok(i(0, 2), i(2, 4)) || ok(i(2, 4), i(0, 2));
  return false;
}
function ziffern(t) {
  const n = Array.from(t).length;
  if (PASSWOERTER.has(t)) return 6.0;
  if (n === 4 && (t.startsWith("19") || t.startsWith("20"))) return 7.0;
  if ((n === 4 || n === 6 || n === 8) && /^[0-9]+$/.test(t) && datum(t)) return { 4: 9.0, 6: 15.0, 8: 16.0 }[n];
  return folgen(t, BIT_ZIFFER);
}
function zeichen(t, erst, letzt) {
  if (Array.from(t).length === 1) {
    if (TRENNER.has(t) && !erst && !letzt) return 1.0;
    if ((erst || letzt) && RAND.has(t)) return 2.5;
    return BIT_ZEICHEN;
  }
  return folgen(t, BIT_ZEICHEN);
}
function vorrat(s) {
  const z = Array.from(s); let p = 0;
  if (z.some(c => c !== c.toUpperCase())) p += 26;
  if (z.some(c => c !== low(c))) p += 26;
  if (z.some(c => art(c) === "D")) p += 10;
  if (z.some(c => art(c) === "S" && cp(c) < 128)) p += 33;
  if (z.some(c => cp(c) >= 128)) p += 30;
  if (z.some(c => art(c) === "W")) p += 1;
  return Math.max(p, 2);
}
function ganzesDatum(s) {
  for (const tr of "./-") {
    let t = s.split(tr);
    if (t.length === 3 && t.every(x => /^[0-9]+$/.test(x))) {
      if (t[0].length === 4) t = [t[2], t[1], t[0]];
      const [d, m, j] = t;
      if (d.length >= 1 && d.length <= 2 && m.length >= 1 && m.length <= 2 && (j.length === 2 || j.length === 4)
          && +d >= 1 && +d <= 31 && +m >= 1 && +m <= 12) return true;
    }
  }
  return false;
}
function schaetzenRoh(s) {
  if (PASSWOERTER.has(low(s))) return 6.0;
  if (ganzesDatum(s.trim())) return 16.0;
  const tl = teile(s);
  let b = 0;
  tl.forEach(([a, t], i) => { b += a === "L" ? buchstaben(t) : a === "D" ? ziffern(t) : a === "S" ? zeichen(t, i === 0, i === tl.length - 1) : 0; });
  for (let i = 0; i + 1 < tl.length; i++) if (tl[i][0] !== "W" && tl[i + 1][0] !== "W") b += 1.0;
  return Math.min(b, Array.from(s).length * Math.log2(vorrat(s)));
}
function entleet(s) {
  const z = Array.from(s); let k = 0;
  for (let i = 0; i < z.length; i++)
    if (z[i] in LEET && i > 0 && i < z.length - 1 && art(z[i - 1]) === "L" && art(z[i + 1]) === "L") { z[i] = LEET[z[i]]; k++; }
  return [z.join(""), k];
}
/** Vorsichtige Schätzung in Bit (auf 0,01 gerundet) für ein selbst gewähltes Geheimnis. */
export function schaetzen(pw) {
  pw = String(pw || "").normalize("NFKC");
  if (!pw) return 0;
  let b = schaetzenRoh(pw);
  const [ent, k] = entleet(pw);
  if (k) b = Math.min(b, schaetzenRoh(ent) + k);
  return Math.round(Math.max(0, b) * 100) / 100;
}
const GEN_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
/** wie keys.estimate_bits: generated = von Tropfen gewürfelt (dann exakt). */
export function estimateBits(pw, generated = false) {
  pw = String(pw || "").normalize("NFKC");
  if (!pw) return 0;
  const parts = pw.split("-");
  if (generated && parts.every(p => p.length === 5 && Array.from(p).every(c => GEN_ALPHABET.includes(c))))
    return parts.length * 5 * Math.log2(GEN_ALPHABET.length);
  return schaetzen(pw);
}
/** wie keys.s3_bits: Master S3 + Zusatzschlüssel; gleiche oder ineinander enthaltene Texte zählen nur einmal, „datei:“/„hex:“ gar nicht */
export function s3Bits(master3, zusatz) {
  const bm = estimateBits(master3), x = String(zusatz || "");
  if (!x || /^\s*(hex|datei):/i.test(x)) return bm;
  const be = estimateBits(x), [a, b] = [master3, x].map(s => String(s || "").normalize("NFKC").toLowerCase());
  return a && b && (a.includes(b) || b.includes(a)) ? Math.max(bm, be) : bm + be;
}
export const ganz = b => { const f = Math.floor(b); return b - f === 0.5 ? (f % 2 === 0 ? f : f + 1) : Math.round(b); };   // wie Python „:.0f“
export const SCHWACH = 60, MITTEL = 100;                       // Bit: darunter „leicht zu erraten“ bzw. „könnte stärker sein“ (auch in der Sicherheits-Übersicht)
/** wie keys.strength_text: [Text (deutsch, für T()), Stufe "ok"|"warn"|"err"] */
export function strengthText(b) {
  const n = ganz(b);
  if (b < SCHWACH) return [`≈${n} Bit – schwach, leicht zu erraten`, "err"];
  if (b < MITTEL) return [`≈${n} Bit – mittel`, "warn"];
  if (b < 256) return [`≈${n} Bit – stark`, "ok"];
  return [`≈${n} Bit – sehr stark`, "ok"];
}
