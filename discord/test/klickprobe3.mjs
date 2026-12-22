// Vorübergehend: Chromium 130 gibt Klicks an die Seite statt an das Tropfen-Fenster – woran liegt es?
import { createRequire } from "module"; import fs from "fs"; import path from "path"; import os from "os"; import http from "http";
const require = createRequire(import.meta.url); const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const D = path.dirname(new URL(import.meta.url).pathname), EXT = process.env.EXT || path.resolve(D, "../../browser-extension");
const site = http.createServer((q, r) => { r.writeHead(200, { "content-type": "text/html; charset=utf-8" }); r.end(`<html><body><textarea id="t" rows="4" cols="40">Hallo aus dem Webformular</textarea><p id="m">x</p></body></html>`); }).listen(0, "127.0.0.1");
await new Promise(r => site.on("listening", r)); const SITE = `http://127.0.0.1:${site.address().port}/`, sleep = ms => new Promise(r => setTimeout(r, ms));
const SCH = 'overlay.attachShadow({ mode: "closed" }).append(grund);', RAD = "border-radius:10px;", SCHAT = ";box-shadow:0 10px 40px rgba(0,0,0,.4)", ALL = '"all:initial;position:fixed', FLEX = "display:flex;align-items:center;justify-content:center";
const MAN_NEU = m => { m.host_permissions.push("http://127.0.0.1/*"); };
const MAN_ALT = m => { m.content_scripts.push({ matches: ["http://127.0.0.1/*"], js: ["content.js"], run_at: "document_idle", all_frames: false }); };
const AUFBAU = c => { const v = c.indexOf('    overlay.style.cssText = "all:initial'), n = c.indexOf("    document.documentElement.append(overlay);", v); if (v < 0 || n < 0) throw new Error("Aufbau");
  return c.slice(0, v) + `    overlay.style.cssText = "position:fixed;inset:0;z-index:2147483647;background:rgba(0,0,0,.35);display:flex;align-items:center;justify-content:center";
    const fr = document.createElement("iframe"); fr.src = chrome.runtime.getURL("panel.html?inline=" + marke);
    fr.style.cssText = "width:min(560px,94vw);height:min(640px,88vh);border:0;border-radius:10px;background:#fff;box-shadow:0 10px 40px rgba(0,0,0,.4)";
    overlay.append(fr); overlay.addEventListener("click", e => { if (e.target === overlay) closePanel(); });
` + c.slice(n); };
const SOFORT = c => c.replace("if (!(await chrome.runtime.sendMessage({ tropfen: \"neu\", marke, text, feld: !!feld }))) return;", "chrome.runtime.sendMessage({ tropfen: \"neu\", marke, text, feld: !!feld });");
const ALT = process.env.ALT || "/tmp/alt/browser-extension";
const ARTEN = {
  "alte Erweiterung (6251f83)": [ALT, c => c, () => {}],
  "alte, Rechte wie neu": [ALT, c => c, MAN_NEU],
  "neue": [EXT, c => c, MAN_NEU],
  "neue, Rechte wie alt": [EXT, c => c, MAN_ALT],
  "neue, Aufbau wie alt": [EXT, AUFBAU, MAN_NEU],
  "neue, ohne Warten": [EXT, SOFORT, MAN_NEU],
  "neue, Browserfenster 1400x1000": [EXT, c => c, MAN_NEU, ["--window-size=1400,1000"]],
  "neue, Schirm 1600x1200": [EXT, c => c, MAN_NEU, ["--window-size=1400,1000", "--screen-info={1600x1200}"]],
};
for (const [art, [QUELLE, f, man, dazu]] of Object.entries(ARTEN)) {
  const TE = fs.mkdtempSync(path.join(os.tmpdir(), "exterl")); fs.cpSync(QUELLE, TE, { recursive: true });
  const m = JSON.parse(fs.readFileSync(TE + "/manifest.json", "utf8")); man(m); fs.writeFileSync(TE + "/manifest.json", JSON.stringify(m));
  const c = fs.readFileSync(TE + "/content.js", "utf8"), neu = f(c); fs.writeFileSync(TE + "/content.js", neu);
  const bc = await chromium.launchPersistentContext(fs.mkdtempSync(path.join(os.tmpdir(), "ext")), { headless: false, locale: "de-DE", args: ["--headless=new", "--lang=de-DE", ...(dazu || []), `--disable-extensions-except=${TE}`, `--load-extension=${TE}`] });
  let [sw] = bc.serviceWorkers(); if (!sw) sw = await bc.waitForEvent("serviceworker", { timeout: 15000 });
  await sleep(1500);
  const pg = await bc.newPage(); await pg.goto(SITE);
  await pg.evaluate(() => { window.KL = []; for (const a of ["click"]) addEventListener(a, e => KL.push([a, e.target.tagName, e.clientX, e.clientY]), true); });
  await pg.click("#t"); await pg.locator("button[title]").click();
  let fr; for (let i = 0; i < 200 && !fr; i++) { const x = pg.frames().find(x => x.url().includes("panel.html")); if (x && await x.locator("nav button").count().catch(() => 0)) fr = x; else await sleep(100); }
  await fr.evaluate(() => { window.KL = []; for (const a of ["click"]) addEventListener(a, e => KL.push([a, e.target.tagName, e.target.textContent.slice(0, 14), e.clientX, e.clientY]), true); });
  await pg.evaluate(() => { KL.length = 0; }); await sleep(700);
  const b = fr.getByRole("button", { name: "Verschlüsseln", exact: true }); await b.click().catch(e => console.log("   ", e.message.slice(0, 200))); await sleep(500);
  const erst = [await fr.evaluate(() => KL.splice(0)), await pg.evaluate(() => KL.splice(0))]; await sleep(2500); await b.click().catch(() => {}); await sleep(500);
  console.log((bc.browser()?.version() || "") + " " + art.padEnd(32), JSON.stringify(await pg.evaluate(() => [outerWidth, outerHeight, screen.width, screen.height, innerHeight])), "1.:", JSON.stringify(erst), "2.:", JSON.stringify([await fr.evaluate(() => KL), await pg.evaluate(() => KL)]));
  await bc.close();
}
site.close();
