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
// Pause: hält an, läuft weiter, und der nächste Auftrag steht nicht still
const M = await import("../src/core.js"); await M.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url))); const gross = Buffer.alloc(45 << 20, 7); for (let i = 0; i < gross.length; i += 4096) gross.writeUInt32LE(i * 2654435761 >>> 0, i);
await pg.goto(`http://127.0.0.1:${srv.address().port}/index.html#datei`); await pg.reload(); await pg.waitForSelector(".w-kr"); await pg.evaluate(() => { window.showSaveFilePicker = undefined; });
const zeile = pg.locator(".trpf-fort").first(), prozent = async () => +((await zeile.textContent()).match(/(\d+) %/) || [0, 0])[1], satz = () => pg.textContent(".msg");
const waehle = async () => { const [fc] = await Promise.all([pg.waitForEvent("filechooser"), pg.getByRole("button", { name: "Datei verschlüsseln", exact: false }).first().click()]); await fc.setFiles({ name: "film.mkv", mimeType: "video/x-matroska", buffer: gross }); };
await waehle(); const halt = zeile.getByRole("button", { name: "Pause" }); await halt.waitFor({ state: "visible", timeout: 30000 }); await halt.click();
await pg.waitForTimeout(400); const p1 = await prozent(), t1 = await zeile.textContent(); await pg.waitForTimeout(1200);
ok(await prozent() === p1 && /Angehalten/.test(t1) && await zeile.getByRole("button", { name: "Weiter" }).isVisible(), `„Pause“ hält wirklich an (bei ${p1} %), der Knopf heißt „Weiter“`);
const [dl] = await Promise.all([pg.waitForEvent("download", { timeout: 120000 }), zeile.getByRole("button", { name: "Weiter" }).click()]); const aus = fs.readFileSync(await dl.path());
const zurueck = await M.decryptFile(new Uint8Array(aus), M.DEFAULT_KEYS); ok(Buffer.compare(Buffer.from(zurueck.data), gross) === 0, "„Weiter“: läuft zu Ende, die Datei ist ganz");
await waehle(); await zeile.getByRole("button", { name: "Pause" }).click({ timeout: 30000 }); await knopf.click(); await pg.waitForFunction(() => /Abgebrochen/.test(document.querySelector(".msg").textContent), null, { timeout: 5000 });
const [dl2] = await Promise.all([pg.waitForEvent("download", { timeout: 120000 }), waehle()]); ok(fs.statSync(await dl2.path()).size > gross.length, "angehalten und dann abgebrochen: Der nächste Auftrag läuft sofort los");
await b.close(); srv.close();
console.log(fails ? `${fails} FEHLER` : "ALLE OK"); process.exit(fails ? 1 : 0);
