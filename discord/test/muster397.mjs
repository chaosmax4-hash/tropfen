// 3.9.7 (Grok C-17): Tropfen-Muster in JavaScript (src/muster.js) = Python (tropfen/data/muster.py), Prüfwerte
// tests/vectors/muster.json (erzeugt von tests/test_muster397.py). Dazu: lineare Zeit und Erweiterungen mit Hinweis.
import fs from "fs";
import { Muster, MusterFehler, MusterZuAufwendig } from "../src/muster.js";
import * as EXT from "../src/erweiterungen.js";
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const V = JSON.parse(fs.readFileSync(new URL("../../tests/vectors/muster.json", import.meta.url), "utf8"));

let gleich = 0, erste = null;
for (const f of [...V.faelle, ...V.zufall]) {
  let r; try { r = new Muster(f.muster, f.ic).ersetze(f.vorlage, f.text); } catch (e) { r = "FEHLER " + e.message; }
  if (r === f.ergebnis) gleich++; else if (!erste) erste = [f.muster, f.text, r, f.ergebnis];
}
ok(gleich === V.faelle.length + V.zufall.length, `${gleich}/${V.faelle.length + V.zufall.length} Muster-Prüfwerte gleich wie Python` + (erste ? " – erste Abweichung " + JSON.stringify(erste) : ""));
let fe = 0;
for (const m of V.fehler) { try { new Muster(m); } catch (e) { if (e instanceof MusterFehler && e.message.startsWith("Muster")) fe++; } }
ok(fe === V.fehler.length, `${fe}/${V.fehler.length} ungültige Muster mit Meldung abgelehnt (wie Python)`);
let gr = 0;
for (const g of V.grenze) {
  const budget = [g.budget]; let r;
  try { const e = new Muster(g.muster).ersetze("", g.text, budget); r = { ergebnis: e, rest: budget[0] }; } catch (e) { if (!(e instanceof MusterZuAufwendig)) throw e; r = { zu_aufwendig: true }; }
  if (JSON.stringify(r) === JSON.stringify(g.zu_aufwendig ? { zu_aufwendig: true } : { ergebnis: g.ergebnis, rest: g.rest })) gr++;
}
ok(gr === V.grenze.length, `Schrittgrenze an genau derselben Stelle wie Python (${gr}/${V.grenze.length})`);

for (const [m, t] of [["\\s+$", " ".repeat(200000) + "x"], ["(a+)+$", "a".repeat(200000) + "!"], ["(a|aa)*b", "a".repeat(200000)], ["(\\w+\\s?)+$", "wort ".repeat(40000) + "!"]]) {
  const t0 = Date.now(); let was;
  try { was = new Muster(m).ersetze("", t).length + " Zeichen"; } catch (e) { if (!(e instanceof MusterZuAufwendig)) throw e; was = "Schrittgrenze"; }
  const dt = (Date.now() - t0) / 1000;
  ok(dt < 10, `linear: ${m} auf ${t.length} Zeichen in ${dt.toFixed(2)} s (${was})`);
}

// Erweiterungen: Regel aus der Datei, Angriffstext von der Gegenstelle -> kein Einfrieren, Hinweis statt stiller Lücke
const ext = EXT.parse({ format: "tropfen-erweiterung", v: 1, id: "trimmen", name: "Trimmen", nach_entschluesseln: [{ suche: "\\s+$", ersetze: "" }, { suche: "[ab]{0,1000}c", ersetze: "" }] });
let hw = [], t0 = Date.now();
const angriff = "ab".repeat(20000);
const r = EXT.afterDecrypt([ext], angriff, hw);
ok(r === angriff && hw.length === 1 && /zu aufwendig/.test(hw[0]) && Date.now() - t0 < 10000, "Erweiterung: zu aufwendiger Text bleibt unverändert, mit Hinweis (" + hw[0] + ")");
hw = [];
ok(EXT.afterDecrypt([ext], "Hallo   ", hw) === "Hallo" && hw.length === 0, "Erweiterung: normaler Text wird bearbeitet, kein Hinweis");
hw = [];
ok(EXT.afterDecrypt([ext], "x".repeat(200001), hw).length === 200001 && /zu lang/.test(hw[0] || ""), "Erweiterung: zu langer Text -> Hinweis statt stillem Überspringen (Grok C-15)");
let msg = ""; try { EXT.parse({ format: "tropfen-erweiterung", v: 1, id: "x", vor_verschluesseln: [{ suche: "(?<=a)b", ersetze: "" }] }); } catch (e) { msg = e.message; }
ok(/Muster ungültig/.test(msg), "Erweiterung mit Rückschau wird abgelehnt: " + msg);
console.log(fails ? `${fails} FEHLER` : "ALLE OK"); process.exit(fails ? 1 : 0);
