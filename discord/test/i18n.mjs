// Punkt 38: Sprachen im Plugin (Discord-Attrappe) und in der Web-App/Demo – Englisch automatisch, Nutzertexte bleiben unberührt
import { createRequire } from "module";
import http from "http"; import fs from "fs"; import path from "path";
import { serve } from "./serve.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const D = path.dirname(new URL(import.meta.url).pathname), OUT = fs.existsSync(`${D}/../out/web`) ? `${D}/../out` : `${D}/../..`;   // frisch gebaut, sonst die Dateien im Repo
const browser = await chromium.launch();
const errs = [];

// ---- Plugin
const srv = await serve();
const page = await browser.newPage();
page.on("pageerror", e => errs.push(e.message));
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
await page.evaluate(async () => {
  document.documentElement.lang = "en-US";                         // so meldet Discord seine Sprache
  BdApi.Data.save("Tropfen", "settings", { notice: 1, stage: 2 });
  const P = await loadBD(); window.plug = new P(); window.plug.start();
});
await page.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
await page.waitForSelector(".trpf-btn:not(.trpf-livebtn)");
const title = await page.$eval(".trpf-btn:not(.trpf-livebtn)", b => b.title);
ok(/^Tropfen OFF – messages go out unencrypted/.test(title), "Schloss-Knopf englisch (Discord-Sprache automatisch): " + title);
// empfangene Nachricht, deren Klartext zufällig ein bekannter Text ist -> bleibt unübersetzt
const code = await page.evaluate(() => plug.t._engine.call("encode", "Fertig.", { id: "std", name: "Standard (öffentlich)", s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55", kalender: null }, 2));
await page.evaluate(c => addMsg("111", c, "u2"), code);
await page.waitForFunction(() => [...document.querySelectorAll(".trpf-box")].some(b => /Fertig\./.test(b.textContent)), null, { timeout: 20000 });
const box = await page.$eval(".trpf-box", b => b.textContent);
ok(/Tropfen S2 · Default \(public\)/.test(box) && /Fertig\./.test(box) && !/Done\./.test(box), "entschlüsselte Nachricht: Anzeige englisch, Inhalt unverändert: " + box);
await page.evaluate(() => plug.t._openPanel("111"));
await page.waitForSelector(".trpf-panel");
let txt = await page.$eval(".trpf-panel", p => p.innerText);
ok(/Settings/i.test(txt) && /Search decrypted messages/.test(txt) && /Keyrings \(people\)/i.test(txt) && !/Einstellungen|Schlüsselbunde \(Personen\)/i.test(txt), "Plugin-Fenster englisch");
const left = txt.split("\n").filter(l => /[äöüÄÖÜß]| und | der | die | mit /.test(l) && !/Sprache \/ Language|Deutsch|Standard \(öffentlich\)|ÖLLERS/.test(l));
ok(left.length === 0, "keine deutschen Zeilen übrig " + JSON.stringify(left.slice(0, 5)));
// auf Deutsch umstellen
await page.selectOption(".trpf-panel select >> nth=-3", "de").catch(() => {});
const sel = await page.$$eval(".trpf-panel select", ss => ss.map(s => [...s.options].map(o => o.value).join(",")));
const li = sel.findIndex(v => v.startsWith("auto,de"));
await page.locator(".trpf-panel select").nth(li).selectOption("de");
await page.waitForTimeout(300);
txt = await page.$eval(".trpf-panel", p => p.innerText);
ok(/Einstellungen/i.test(txt) && !/^Settings$/im.test(txt), "umschaltbar auf Deutsch (sofort)");
ok(await page.evaluate(() => BdApi.Data.load("Tropfen", "settings").lang) === "de", "Sprache wird gemerkt");
// (3.9.2) Hilfe im Plugin: dieselbe Hilfe wie in der App
await page.locator(".trpf-panel button", { hasText: "Hilfe & Dokumentation …" }).click();
await page.waitForSelector(".trpf-panel .trpf-hl.h2", { timeout: 10000 }).catch(() => {});
ok(await page.locator(".trpf-panel .trpf-hl.h2").count() >= 40 && /HILFE & DOKUMENTATION/.test(await page.locator(".trpf-panel .trpf-hl.h1").innerText().catch(() => "")), "Plugin: Hilfe & Dokumentation mit allen Kapiteln");
srv.close();

// ---- Web-App + Demo (Browser-Sprache Englisch)
const types = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json" };
const ws = http.createServer((q, r) => { let f = q.url.split("?")[0]; if (f.endsWith("/")) f += "index.html"; const p = path.join(OUT, "web", f);
  if (!fs.existsSync(p)) { r.writeHead(404); return r.end(); } r.writeHead(200, { "content-type": types[path.extname(p)] || "application/octet-stream" }); r.end(fs.readFileSync(p)); }).listen(0, "127.0.0.1");
await new Promise(r => ws.on("listening", r));
const ctx = await browser.newContext({ locale: "en-US" });
const wp = await ctx.newPage(); wp.on("pageerror", e => errs.push(e.message));
await wp.goto(`http://127.0.0.1:${ws.address().port}/`);
await wp.waitForSelector("textarea", { timeout: 20000 });
let wt = await wp.evaluate(() => document.body.innerText);
const ph = await wp.$eval("textarea", t => t.placeholder);
ok(/Files/.test(wt) && /Keyrings/.test(wt) && /to encrypt/.test(ph), "Web-App englisch (Browser-Sprache): " + ph);
ok(await wp.evaluate(() => document.documentElement.lang) === "en", "<html lang> = en");
await wp.getByRole("button", { name: "Info", exact: true }).click();
await wp.waitForTimeout(200);
const opts = await wp.$$eval("select", ss => ss.map(s => [...s.options].map(o => o.textContent).join("|")));
ok(opts.some(o => /automatic \(like the browser\)\|Deutsch\|English/.test(o)), "Info: Sprachauswahl " + JSON.stringify(opts));
const dp = await ctx.newPage(); dp.on("pageerror", e => errs.push(e.message));
await dp.goto(`http://127.0.0.1:${ws.address().port}/demo.html`);
await dp.waitForFunction(() => /fingerprint/i.test(document.body.innerText), null, { timeout: 20000 });
const dt = await dp.evaluate(() => document.body.innerText);
ok(/What the chat service sees/.test(dt) && /Shared keyring · fingerprint/.test(dt), "Demo englisch");
ws.close();
ok(errs.length === 0, "keine Seitenfehler " + JSON.stringify(errs));
await browser.close();
console.log(fails ? `${fails} FEHLER` : "ALLES OK"); process.exit(fails ? 1 : 0);
