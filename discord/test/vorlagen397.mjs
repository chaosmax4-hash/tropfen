// 3.9.7 (Grok C-24): Übersetzen mit Vorlagen durch Textsuche – in JavaScript genau wie in der Python-App und genau wie der
// frühere reguläre Ausdruck; lange Texte in Millisekunden. Python-Seite: tests/test_vorlagen397.py (--json).
import fs from "fs";
import { execFileSync } from "child_process";
import { createT, vorlage } from "../src/i18n.js";
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const daten = JSON.parse(fs.readFileSync(new URL("../src/lang/en.json", import.meta.url)));
const paare = JSON.parse(execFileSync("python3", [new URL("../../tests/test_vorlagen397.py", import.meta.url).pathname, "--json"], { maxBuffer: 1 << 28 }).toString());
const t = createT(daten), anders = paare.filter(([s, e]) => t(s) !== e);
ok(!anders.length, `${paare.length} Texte: Übersetzung in JavaScript genau wie in Python ${anders.length ? JSON.stringify([anders[0], t(anders[0][0])]).slice(0, 400) : ""}`);
const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const VOR = Object.keys(daten.texte).filter(k => /\{\d+\}/.test(k) && daten.texte[k] && new Set(k.match(/\{\d+\}/g)).size === k.match(/\{\d+\}/g).length);
let n = 0, treffer = 0; const falsch = [];
for (const [i, k] of VOR.entries()) {
  const rx = new RegExp("^" + esc(k).replace(/\\\{(\d+)\\\}/g, (_, x) => `(?<p${x}>[\\s\\S]+?)`) + "$"), v = vorlage(k, "");
  for (let j = 0; j < 40; j++) {
    const s = paare[(i * 3 + (j < 6 ? j : j * 97)) % paare.length][0], m = rx.exec(s), ist = v.passt(s);
    const soll = m ? Object.fromEntries(Object.entries(m.groups).map(([a, b]) => [a.slice(1), b])) : null;
    n++; if (soll) treffer++;
    if (JSON.stringify(Object.entries(soll || {}).sort()) !== JSON.stringify(Object.entries(ist || {}).sort()) || !soll !== !ist) falsch.push([k.slice(0, 50), s.slice(0, 80), soll, ist]);
  }
}
ok(!falsch.length && treffer > 500, `${n} Vergleiche (${treffer} Treffer): Zerlegung genau wie der reguläre Ausdruck ${falsch.length ? JSON.stringify(falsch[0]) : ""}`);
for (const laenge of [20000, 200000]) {
  let s = ""; for (let i = 0; i < laenge; i++) s += "abcdefgh ijklmnop.,–:„“"[(i * 7919 + (i >> 3)) % 23];
  const t0 = performance.now(); t(s); const dt = performance.now() - t0;
  ok(dt < 500, `${laenge} Zeichen: ${dt.toFixed(0)} ms`);
}
ok(t("Tropfen S2 · Standard (öffentlich)") === "Tropfen S2 · Default (public)" && t("Tropfen 3.9.7 ist aktuell (Stand 1).") === "Tropfen 3.9.7 is up to date (build 1)."
  && t("Tropfen S2 · Anna & Bert") === "Tropfen S2 · Anna & Bert", "gleichlautende Vorlagen: Werte werden übersetzt, genauere Treffer nicht verdeckt");
const kaputt = createT({ format: "tropfen-sprache", texte: { "{0}": "{0}", "{0}{1}": "x{0}{1}" } });
ok(kaputt("ab cd") === "ab cd", "Vorlagen nur aus Platzhaltern (kaputte Sprachdatei) werden übergangen – sonst endlose Schleife");
console.log(fails ? `${fails} FEHLER` : "ALLE OK"); process.exit(fails ? 1 : 0);
