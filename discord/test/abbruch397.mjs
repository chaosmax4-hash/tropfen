// 3.9.7 (Grok C-23): „Abbrechen“ in Web-App, Erweiterung und Plugin – der Rechen-Thread wird beendet und neu gestartet, der
// nächste Auftrag läuft normal, wartende Aufträge werden übersprungen, andere nicht. Dazu: Grenze und Hinweis für lange Texte.
import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
import fs from "fs"; import http from "http"; import path from "path";
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const WEB = new URL("../../web/", import.meta.url).pathname;
const TYP = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".wasm": "application/wasm", ".png": "image/png", ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json" };
const srv = http.createServer((q, r) => {
  const f = path.join(WEB, decodeURIComponent(new URL(q.url, "http://x").pathname).replace(/\/$/, "/index.html"));
  if (!f.startsWith(WEB) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { "content-type": TYP[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(r);
}).listen(0);
await new Promise(r => srv.on("listening", r));
const b = await chromium.launch(), pg = await b.newPage({ locale: "de-DE" });
await pg.goto(`http://127.0.0.1:${srv.address().port}/index.html#text`);
await pg.waitForSelector("textarea");
const lang = "Ein langer Text für den Abbruch-Test, ohne Pause. ".repeat(60000);            // 3 Mio. Zeichen: rechnet viele Sekunden
await pg.evaluate(t => { document.querySelector("textarea").value = t; }, lang);
await pg.getByText("Verschlüsseln", { exact: true }).click();
const knopf = pg.getByRole("button", { name: "Abbrechen" });
ok(!(await knopf.isVisible()), "in der ersten Sekunde kein „Abbrechen“ (kurze Texte sind sofort fertig)");
await knopf.waitFor({ state: "visible", timeout: 5000 });
const t0 = Date.now(); await knopf.click();
await pg.waitForFunction(() => /Abgebrochen/.test(document.querySelector(".msg").textContent), null, { timeout: 5000 });
ok(Date.now() - t0 < 1500 && !(await knopf.isVisible()), `„Abbrechen“ wirkt sofort (${Date.now() - t0} ms), Knopf wieder weg`);
await pg.evaluate(() => { document.querySelector("textarea").value = "danach geht alles normal"; });
await pg.getByText("Verschlüsseln", { exact: true }).click();
await pg.waitForFunction(() => /alles in Ordnung/.test(document.querySelector(".msg").textContent), null, { timeout: 60000 });
const code = await pg.evaluate(() => document.querySelectorAll("textarea")[1].value);
await pg.evaluate(c => { document.querySelector("textarea").value = c; }, code);
await pg.getByText("Entschlüsseln", { exact: true }).click();
await pg.waitForFunction(() => document.querySelectorAll("textarea")[1].value === "danach geht alles normal", null, { timeout: 60000 });
ok(true, "nächster Auftrag nach dem Abbruch: verschlüsselt und wieder entschlüsselt (Rechen-Thread neu gestartet)");
// 100 000 Zeichen: Hinweis auf den Datei-Weg
await pg.evaluate(() => { document.querySelector("textarea").value = "a b c d e ".repeat(10000); });
await pg.getByText("Verschlüsseln", { exact: true }).click();
await pg.waitForFunction(() => /Langer Text \(100000 Zeichen\)/.test(document.querySelector(".msg").textContent), null, { timeout: 60000 });
ok(true, "100 000 Zeichen: Hinweis, dass eine Datei gleich groß bleibt (" + (await pg.textContent(".msg")).slice(0, 110) + "…)");
await b.close(); srv.close();
console.log(fails ? `${fails} FEHLER` : "ALLE OK"); process.exit(fails ? 1 : 0);
