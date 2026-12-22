// Vorübergehend: warum kommt auf GitHub der erste Klick im Tropfen-Fenster nicht an?
import { createRequire } from "module"; import fs from "fs"; import path from "path"; import os from "os"; import http from "http";
const require = createRequire(import.meta.url); const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const D = path.dirname(new URL(import.meta.url).pathname), EXT = path.resolve(D, "../../browser-extension");
const site = http.createServer((q, r) => { r.writeHead(200, { "content-type": "text/html; charset=utf-8" }); r.end(`<html><body><textarea id="t" rows="4" cols="40">Hallo aus dem Webformular</textarea><textarea id="leer"></textarea><p id="m">x</p></body></html>`); }).listen(0, "127.0.0.1");
await new Promise(r => site.on("listening", r)); const SITE = `http://127.0.0.1:${site.address().port}/`, sleep = ms => new Promise(r => setTimeout(r, ms));
for (const art of ["geschlossen", "offen", "ohne"]) for (const warte of [0, 1500]) {
  const TE = fs.mkdtempSync(path.join(os.tmpdir(), "exterl")); fs.cpSync(EXT, TE, { recursive: true });
  const m = JSON.parse(fs.readFileSync(TE + "/manifest.json", "utf8")); m.host_permissions.push("http://127.0.0.1/*"); fs.writeFileSync(TE + "/manifest.json", JSON.stringify(m));
  let c = fs.readFileSync(TE + "/content.js", "utf8"); const alt = 'overlay.attachShadow({ mode: "closed" }).append(grund);'; if (!c.includes(alt)) throw new Error("Stelle fehlt");
  c = c.replace(alt, art === "geschlossen" ? alt : art === "offen" ? alt.replace("closed", "open") : "overlay.append(grund);"); fs.writeFileSync(TE + "/content.js", c);
  const bc = await chromium.launchPersistentContext(fs.mkdtempSync(path.join(os.tmpdir(), "ext")), { headless: false, locale: "de-DE", args: ["--headless=new", "--lang=de-DE", `--disable-extensions-except=${TE}`, `--load-extension=${TE}`] });
  let [sw] = bc.serviceWorkers(); if (!sw) sw = await bc.waitForEvent("serviceworker", { timeout: 15000 });
  for (let i = 0; i < 40 && !(await sw.evaluate(() => chrome.scripting.getRegisteredContentScripts())).length; i++) await sleep(100);
  const pg = await bc.newPage(); await pg.goto(SITE);
  await pg.evaluate(() => { window.KL = []; for (const a of ["mousedown", "mouseup", "click"]) addEventListener(a, e => KL.push([a, e.target.tagName, e.clientX, e.clientY]), true); });
  await pg.click("#t"); await pg.locator('button[title^="Mit Tropfen"]').click(); const t0 = Date.now();
  let fr; for (let i = 0; i < 200 && !fr; i++) { const f = pg.frames().find(x => x.url().includes("panel.html")); if (f && await f.locator("nav button").count().catch(() => 0)) fr = f; else await sleep(100); }
  const t1 = Date.now() - t0;
  await fr.evaluate(() => { window.KL = []; for (const a of ["mousedown", "mouseup", "click"]) addEventListener(a, e => KL.push([a, e.target.tagName, e.target.textContent.slice(0, 14), e.clientX, e.clientY]), true); });
  await pg.evaluate(() => { KL.length = 0; });
  await fr.locator("section select").nth(1).selectOption("2"); await sleep(warte);
  const b = fr.getByRole("button", { name: "Verschlüsseln", exact: true });
  const lage = await b.evaluate(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.bottom, innerWidth, innerHeight, document.documentElement.scrollHeight, outerWidth, outerHeight, screen.width, screen.height, devicePixelRatio].map(Math.round); });
  const probiere = async () => { await b.click(); await sleep(700); return [JSON.stringify(await fr.evaluate(() => KL.splice(0))), JSON.stringify(await pg.evaluate(() => KL.splice(0)))]; };
  console.log(art, "warte", warte, "Fenster nach", t1, "ms; Lage [links, oben, unten, innenB, innenH, ganzH, außenB, außenH, schirmB, schirmH, dpr]", JSON.stringify(lage));
  for (let i = 1; i <= 3; i++) { const [im, in_] = await probiere(); console.log("   Klick", i, "im Fenster:", im, "| auf der Seite:", in_); }
  await bc.close();
}
site.close();
