// Vorübergehend: Chromium 130 gibt Klicks an die Seite statt an das Tropfen-Fenster – woran liegt es?
import { createRequire } from "module"; import fs from "fs"; import path from "path"; import os from "os"; import http from "http";
const require = createRequire(import.meta.url); const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const D = path.dirname(new URL(import.meta.url).pathname), EXT = process.env.EXT || path.resolve(D, "../../browser-extension");
const site = http.createServer((q, r) => { r.writeHead(200, { "content-type": "text/html; charset=utf-8" }); r.end(`<html><body><textarea id="t" rows="4" cols="40">Hallo aus dem Webformular</textarea><p id="m">x</p></body></html>`); }).listen(0, "127.0.0.1");
await new Promise(r => site.on("listening", r)); const SITE = `http://127.0.0.1:${site.address().port}/`, sleep = ms => new Promise(r => setTimeout(r, ms));
const SCH = 'overlay.attachShadow({ mode: "closed" }).append(grund);', RAD = "border-radius:10px;", SCHAT = ";box-shadow:0 10px 40px rgba(0,0,0,.4)", ALL = '"all:initial;position:fixed', FLEX = "display:flex;align-items:center;justify-content:center";
const ARTEN = {
  "wie jetzt": c => c,
  "ohne Schattenbaum": c => c.replace(SCH, "overlay.append(grund);"),
  "ohne runde Ecken": c => c.replace(RAD, ""),
  "ohne runde Ecken und Schatten": c => c.replace(RAD, "").replace(SCHAT, ""),
  "ohne all:initial": c => c.replace(ALL, '"position:fixed'),
  "Schattenbaum an body": c => c.replace("document.documentElement.append(overlay)", "document.body.append(overlay)"),
};
for (const [art, f] of Object.entries(ARTEN)) {
  const TE = fs.mkdtempSync(path.join(os.tmpdir(), "exterl")); fs.cpSync(EXT, TE, { recursive: true });
  const m = JSON.parse(fs.readFileSync(TE + "/manifest.json", "utf8")); m.host_permissions.push("http://127.0.0.1/*"); fs.writeFileSync(TE + "/manifest.json", JSON.stringify(m));
  const c = fs.readFileSync(TE + "/content.js", "utf8"), neu = f(c); if (neu === c && art !== "wie jetzt") throw new Error("nichts geändert: " + art); fs.writeFileSync(TE + "/content.js", neu);
  const bc = await chromium.launchPersistentContext(fs.mkdtempSync(path.join(os.tmpdir(), "ext")), { headless: false, locale: "de-DE", args: ["--headless=new", "--lang=de-DE", `--disable-extensions-except=${TE}`, `--load-extension=${TE}`] });
  let [sw] = bc.serviceWorkers(); if (!sw) sw = await bc.waitForEvent("serviceworker", { timeout: 15000 });
  for (let i = 0; i < 60 && !(await sw.evaluate(() => globalThis.chrome?.scripting ? chrome.scripting.getRegisteredContentScripts() : [])).length; i++) await sleep(100);
  const pg = await bc.newPage(); await pg.goto(SITE);
  await pg.evaluate(() => { window.KL = []; for (const a of ["click"]) addEventListener(a, e => KL.push([a, e.target.tagName, e.clientX, e.clientY]), true); });
  await pg.click("#t"); await pg.locator("button[title]").click();
  let fr; for (let i = 0; i < 200 && !fr; i++) { const x = pg.frames().find(x => x.url().includes("panel.html")); if (x && await x.locator("nav button").count().catch(() => 0)) fr = x; else await sleep(100); }
  await fr.evaluate(() => { window.KL = []; for (const a of ["click"]) addEventListener(a, e => KL.push([a, e.target.tagName, e.target.textContent.slice(0, 14), e.clientX, e.clientY]), true); });
  await pg.evaluate(() => { KL.length = 0; }); await sleep(700);
  const b = fr.getByRole("button", { name: "Verschlüsseln", exact: true }); await b.click().catch(e => console.log("   ", e.message.slice(0, 200))); await sleep(500);
  console.log((bc.browser()?.version() || "") + " " + art.padEnd(32), "im Fenster:", JSON.stringify(await fr.evaluate(() => KL)), "| auf der Seite:", JSON.stringify(await pg.evaluate(() => KL)));
  await bc.close();
}
site.close();
