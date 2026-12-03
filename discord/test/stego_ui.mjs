// (32) Datei im Bild verstecken: Web-App versteckt, Plugin findet das Versteck unter einem PNG im Chat und entschlüsselt
import { createRequire } from "module"; import http from "http"; import fs from "fs"; import path from "path";
import { serve } from "./serve.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const D = path.dirname(new URL(import.meta.url).pathname), OUT = fs.existsSync(`${D}/../out/web`) ? `${D}/../out` : `${D}/../..`;   // frisch gebaut, sonst die Dateien im Repo
const types = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json" };
const ws = http.createServer((q, r) => { let f = q.url.split("?")[0]; if (f.endsWith("/")) f += "index.html"; const p = path.join(OUT, "web", f);
  if (!fs.existsSync(p)) { r.writeHead(404); return r.end(); } r.writeHead(200, { "content-type": types[path.extname(p)] || "application/octet-stream" }); r.end(fs.readFileSync(p)); }).listen(0, "127.0.0.1");
await new Promise(r => ws.on("listening", r));
const browser = await chromium.launch(); const errs = [];
const ctx = await browser.newContext({ locale: "de-DE", acceptDownloads: true });
const wp = await ctx.newPage(); wp.on("pageerror", e => errs.push(e.message));
await wp.goto(`http://127.0.0.1:${ws.address().port}/#datei`);
await wp.waitForSelector("text=🖼 Datei wählen & im Bild verstecken …", { timeout: 20000 });
const secret = Buffer.from("Geheimes Dokument ".repeat(200));
const cover = fs.readFileSync(`${OUT}/web/icon512.png`);
let n = 0;
wp.on("filechooser", fc => { n++; fc.setFiles(n === 1 ? { name: "plan.txt", mimeType: "text/plain", buffer: secret } : { name: "urlaub.png", mimeType: "image/png", buffer: cover }); });
// (3.9.1) das Tarn-Bild wird über einen eigenen Knopf gewählt (Browser öffnen eine zweite Auswahl nur nach einem Klick)
await wp.click("text=🖼 Datei wählen & im Bild verstecken …");
await wp.waitForSelector("text=🖼 Tarn-Bild wählen …", { timeout: 20000 });
const [dl] = await Promise.all([wp.waitForEvent("download", { timeout: 30000 }), wp.click("text=🖼 Tarn-Bild wählen …")]);
const png = fs.readFileSync(await dl.path());
ok(dl.suggestedFilename() === "urlaub.png" && png.subarray(1, 4).toString() === "PNG", `Web-App: Bild ${dl.suggestedFilename()} (${png.length} Byte)`);
// Web-App öffnet das Bild wieder
n = 10; wp.removeAllListeners("filechooser"); wp.on("filechooser", fc => fc.setFiles({ name: "urlaub.png", mimeType: "image/png", buffer: png }));
await wp.click("text=📂 .trpf wählen …");
await wp.waitForFunction(() => /plan\.txt \(/.test(document.body.innerText), null, { timeout: 30000 });
ok(/🔓 plan\.txt .*S3/.test(await wp.evaluate(() => document.body.innerText)), "Web-App: Bild gewählt -> versteckte Datei entschlüsselt");
// Plugin: Bild als Anhang in einem Tropfen-Kanal
const srv = await serve(); const page = await browser.newPage(); page.on("pageerror", e => errs.push(e.message));
await page.route("**/att/urlaub.png", r => r.fulfill({ body: png, contentType: "image/png" }));
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
await page.evaluate(async () => { BdApi.Data.save("Tropfen", "settings", { notice: 1 }); BdApi.Data.save("Tropfen", "channels", { "111": { on: true } }); const P = await loadBD(); window.plug = new P(); window.plug.start(); });
await page.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
await page.evaluate(() => addMsg("111", "", "u2", [{ filename: "urlaub.png", url: location.origin + "/att/urlaub.png", size: 1 }]));
await page.waitForSelector("text=🔍 urlaub.png: Versteck prüfen", { timeout: 20000 });
await page.click("text=🔍 urlaub.png: Versteck prüfen");
await page.waitForSelector("text=💾 plan.txt speichern", { timeout: 30000 });
ok(/Geheimes Dokument/.test(await page.evaluate(() => document.body.innerText)), "Plugin: Versteck im Chat-Bild gefunden und entschlüsselt");
srv.close(); ws.close();
ok(errs.length === 0, "keine Seitenfehler " + JSON.stringify(errs));
await browser.close();
console.log(fails ? `${fails} FEHLER` : "ALLES OK"); process.exit(fails ? 1 : 0);
