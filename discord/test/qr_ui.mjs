// Einmal-QR (34) in Plugin und Web-App: QR zeigen (Bild lesbar), Link mit Code übernehmen, „nur einmal“
import { createRequire } from "module"; import { execFileSync } from "child_process";
import http from "http"; import fs from "fs"; import os from "os"; import path from "path";
import { serve } from "./serve.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const D = path.dirname(new URL(import.meta.url).pathname), OUT = fs.existsSync(`${D}/../out/web`) ? `${D}/../out` : `${D}/../..`;   // frisch gebaut, sonst die Dateien im Repo
const py = jobs => JSON.parse(execFileSync("python3", [`${D}/py_qr.py`], { input: JSON.stringify(jobs) }).toString()).map(x => { if (!x.ok) throw new Error(x.err); return x.r; });
const cvRead = png => { try { return execFileSync("python3", ["-c", "import cv2,sys\nimg=cv2.imread(sys.argv[1],0)\nfor d in [cv2.QRCodeDetector()]+([cv2.QRCodeDetectorAruco()] if hasattr(cv2,'QRCodeDetectorAruco') else []):\n  t=d.detectAndDecode(img)[0]\n  if t: print(t); break", png]).toString().trim(); } catch { return "?"; } };
const browser = await chromium.launch(); const errs = [];

// ---- Plugin: QR zeigen
const srv = await serve();
const page = await browser.newPage(); page.on("pageerror", e => errs.push(e.message));
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
const KR = { id: "anna1", name: "Anna", s1_master: "QA1", s2_master: "QA2 ä", s3_master: "QA3", s3_zusatzschluessel: "", kalender: null, fingerabdruck: "" };
await page.evaluate(async kr => { BdApi.Data.save("Tropfen", "keyrings", [kr]); BdApi.Data.save("Tropfen", "settings", { notice: 1 }); const P = await loadBD(); window.plug = new P(); window.plug.start(); }, KR);
await page.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
const fp = await page.evaluate(kr => plug.t._engine.call("fingerprint", kr), KR);
await page.evaluate(() => plug.t._openPanel(null));
await page.click("text=▦ QR");
await page.click("text=QR zeigen");
await page.waitForSelector(".trpf-qr canvas", { timeout: 20000 });
const link = await page.$eval(".trpf-qr canvas", c => c.dataset.qr);
const info = await page.$eval(".trpf-qrinfo", e => e.textContent);
const code = (info.match(/Code: (\S+)/) || [])[1];
ok(/^https:\/\/chaosmax4-hash\.github\.io\/tropfen\/#qr1=/.test(link) && /^[A-Z2-9]{4}-[A-Z2-9]{4}$/.test(code || "") && /noch 1[45]:/.test(info), "Plugin zeigt QR mit Code und Ablauf-Uhr: " + info);
const shot = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "qr")), "p.png");
await page.locator(".trpf-qr canvas").screenshot({ path: shot });
ok(cvRead(shot) === link, "QR-Bild aus dem Plugin ist lesbar (Kamera)");
srv.close();

// ---- Web-App: Link öffnen (wie nach dem Scannen mit der Handy-Kamera)
const types = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json" };
const ws = http.createServer((q, r) => { let f = q.url.split("?")[0]; if (f.endsWith("/")) f += "index.html"; const p = path.join(OUT, "web", f);
  if (!fs.existsSync(p)) { r.writeHead(404); return r.end(); } r.writeHead(200, { "content-type": types[path.extname(p)] || "application/octet-stream" }); r.end(fs.readFileSync(p)); }).listen(0, "127.0.0.1");
await new Promise(r => ws.on("listening", r));
const base = `http://127.0.0.1:${ws.address().port}/`;
const ctx = await browser.newContext({ locale: "de-DE" });
const wp = await ctx.newPage(); wp.on("pageerror", e => errs.push(e.message));
await wp.goto(base + "#" + link.split("#")[1]);
await wp.waitForFunction(() => /Code eingeben/.test(document.body.innerText), null, { timeout: 20000 });
ok(!/qr1=/.test(await wp.evaluate(() => location.href)), "Link-Inhalt verschwindet sofort aus der Adresszeile");
await wp.fill("input[placeholder^='Code zum QR']", code.toLowerCase().replace("-", " "));
await wp.click("text=QR übernehmen");
await wp.waitForFunction(() => /übernommen/.test(document.body.innerText), null, { timeout: 20000 });
const wtxt = await wp.evaluate(() => document.body.innerText);
ok(wtxt.includes("Anna") && wtxt.includes(fp), "Web-App übernimmt den Schlüsselbund (gleicher Fingerabdruck " + fp + ")");
await wp.goto(base + "#" + link.split("#")[1]); await wp.reload();
await wp.waitForSelector("input[placeholder^='Code zum QR']");
await wp.fill("input[placeholder^='Code zum QR']", code);
await wp.evaluate(() => { const c = document.querySelector("input[placeholder^='Code zum QR']"); c.style.display = ""; });
await wp.click("text=QR übernehmen");
await wp.waitForFunction(() => /schon benutzt/.test(document.body.innerText), null, { timeout: 20000 });
ok(true, "zweites Öffnen desselben QR: „schon benutzt“");
// Web-App zeigt QR, App (Python) liest ihn
await wp.goto(base + "#bunde"); await wp.reload();
await wp.click("text=▦ QR");
ok(!(await wp.evaluate(() => /ohne Code|zusätzlich mit Code/.test(document.body.innerText))), "Web-App: keine Wahl „ohne Code“ mehr (immer mit Code)");
await wp.click("text=QR zeigen");
await wp.waitForSelector(".trpf-qr canvas");
const wlink = await wp.$eval(".trpf-qr canvas", c => c.dataset.qr);
const wcode = ((await wp.$eval(".trpf-qrinfo", e => e.textContent)).match(/Code: (\S+)/) || [])[1];
const [r] = py([{ op: "open", text: wlink, code: wcode }]);
ok(/^[A-Z2-9]{4}-[A-Z2-9]{4}$/.test(wcode || "") && r[1] === "Anna", "App (Python) liest den QR aus der Web-App (mit dem gezeigten Code)");
// Plugin: App-QR als Link einfügen
const [[appLink, appFp, appCode]] = py([{ op: "make", m: ["Z1", "Z2", "Z3", ""], name: "Zora" }]);
const srv2 = await serve(); const p2 = await browser.newPage(); p2.on("pageerror", e => errs.push(e.message));
await p2.goto(`http://127.0.0.1:${srv2.address().port}/`);
await p2.evaluate(async () => { BdApi.Data.save("Tropfen", "settings", { notice: 1 }); const P = await loadBD(); window.plug = new P(); window.plug.start(); });
await p2.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
await p2.evaluate(() => plug.t._openPanel(null, null, { name: "paste" }));
await p2.fill(".trpf-panel textarea", appLink);
await p2.click("text=Übernehmen");
await p2.waitForSelector(".trpf-panel input[placeholder^='Code zum QR']:visible", { timeout: 20000 });   // erst der Code, dann übernehmen
ok(!(await p2.evaluate(() => plug.t._keyrings.some(k => k.name === "Zora"))), "Plugin: App-QR ohne Code wird nicht übernommen (fragt nach dem Code)");
await p2.fill(".trpf-panel input[placeholder^='Code zum QR']", appCode);
await p2.click("text=Übernehmen");
await p2.waitForFunction(() => plug.t._keyrings.some(k => k.name === "Zora"), null, { timeout: 20000 });
ok(await p2.evaluate(() => plug.t._keyrings.find(k => k.name === "Zora").fingerabdruck) === appFp, "Plugin übernimmt App-QR-Link (gleicher Fingerabdruck)");
srv2.close(); ws.close();
ok(errs.length === 0, "keine Seitenfehler " + JSON.stringify(errs));
await browser.close();
console.log(fails ? `${fails} FEHLER` : "ALLES OK"); process.exit(fails ? 1 : 0);
