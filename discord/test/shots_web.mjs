// Bildschirmfotos der Web-App für GitHub (keine Prüfung), je Sprache: am PC, am Handy, Demo.   node test/shots_web.mjs <Zielordner>
// Braucht die gebaute Fassung (node build-web.mjs ..  → ../web).
import { createRequire } from "module"; import fs from "fs"; import path from "path";
import { webserver } from "./serve.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const D = path.dirname(new URL(import.meta.url).pathname), DST = process.argv[2] || "/tmp/tropfen-bilder"; fs.mkdirSync(DST, { recursive: true });
const ws = await webserver(path.join(D, "..", "..", "web")), base = `http://127.0.0.1:${ws.address().port}/`;
const ANNA = { id: "kA", name: "Anna", s1_master: "kH7mQ-x2PzR-9tWvB", s2_master: "Rv4tN-mK8pX-2wZqH", s3_master: "Wb3nE-hQ7rT-4mZpK", s3_zusatzschluessel: "Zt8qW-3mHpL", kalender: null };
const WORTE = { de: ["de-DE", "Treffen morgen um 8 am alten Bahnhof. Bring die Karte mit!", "Verschlüsseln", "Treffen um 8 am Bahnhof?"],
  en: ["en-US", "Let’s meet at the old station tomorrow at 8. Bring the map!", "Encrypt", "Meet at the station at 8?"] };
const b = await chromium.launch();
for (const [lang, [locale, text, knopf, frage]] of Object.entries(WORTE)) {
  const neu = async (breite, hoehe, fein, handy) => {
    const c = await b.newContext({ locale, viewport: { width: breite, height: hoehe }, deviceScaleFactor: fein, isMobile: handy }), p = await c.newPage();
    await p.addInitScript(kr => { try { localStorage.setItem("tropfen.keyrings", JSON.stringify([kr])); } catch {} }, ANNA); return p;
  };
  for (const [name, breite, hoehe, fein, handy] of [["web_pc", 1100, 760, 2, false], ["web_handy", 412, 860, 3, true]]) {
    const p = await neu(breite, hoehe, fein, handy); await p.goto(base); await p.waitForTimeout(1500);
    await p.locator("section select").first().selectOption("kA");
    await p.locator("textarea").first().fill(text); await p.getByRole("button", { name: knopf, exact: true }).click();
    await p.waitForFunction(() => document.querySelectorAll("section textarea")[1].value.length > 100, null, { timeout: 90000 }); await p.waitForTimeout(1500);
    await p.evaluate(() => scrollTo(0, 0)); await p.screenshot({ path: `${DST}/${name}_${lang}.png` }); await p.close();
  }
  const p = await neu(1100, 820, 2, false);
  await p.goto(base + "demo.html"); await p.waitForFunction(() => /\w{4}-\w{4}/.test(document.getElementById("fp").textContent), null, { timeout: 20000 });
  await p.fill("#ai", frage); await p.click("#as");
  await p.waitForFunction(() => document.querySelectorAll("#b .bubble").length === 1, null, { timeout: 30000 }).catch(() => {});
  await p.waitForTimeout(800); await p.screenshot({ path: `${DST}/web_demo_${lang}.png` }); await p.close();
}
await b.close(); ws.close();
console.log("ok", fs.readdirSync(DST));
