// Vorübergehend: derselbe Ablauf wie in web.mjs (Erweiterung über einer Seite), mit Mitschrift, wo Klicks ankommen
import { createRequire } from "module"; import fs from "fs"; import path from "path"; import os from "os"; import http from "http";
const require = createRequire(import.meta.url); const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const EXT = process.env.EXT || path.resolve(path.dirname(new URL(import.meta.url).pathname), "../../browser-extension");
const CODE = Array.from({ length: 260 }, (_, i) => "qwertzuiopasdfghjklyxcvbnm234567"[(i * 7 + (i >> 3)) % 32]).join("");
const sleep = ms => new Promise(r => setTimeout(r, ms));
const TE = fs.mkdtempSync(path.join(os.tmpdir(), "exterl")); fs.cpSync(EXT, TE, { recursive: true });
{ const m = JSON.parse(fs.readFileSync(TE + "/manifest.json", "utf8")); m.host_permissions.push("http://127.0.0.1/*"); fs.writeFileSync(TE + "/manifest.json", JSON.stringify(m)); }
for (const [name, code, warte, text] of [["genau wie im Test", CODE, 0, "Hallo aus dem Webformular"], ["mit Pause", CODE, 800, "Hallo aus dem Webformular"], ["ohne Geheimtext", "x", 0, "Hallo aus dem Webformular"], ["noch einmal genau", CODE, 0, "Hallo aus dem Webformular"]]) {
  const site = http.createServer((q, r) => { r.writeHead(200, { "content-type": "text/html; charset=utf-8" }); r.end(`<html><body><textarea id="t" rows="4" cols="40">${text}</textarea><textarea id="leer"></textarea><div class="chat"><p id="m">${code}</p></div><script>window.MIT = []; addEventListener("message", e => MIT.push(JSON.stringify(e.data)));</script></body></html>`); }).listen(0, "127.0.0.1");
  await new Promise(r => site.on("listening", r)); const SITE = `http://127.0.0.1:${site.address().port}/`, kon = [];
  const bc = await chromium.launchPersistentContext(fs.mkdtempSync(path.join(os.tmpdir(), "ext")), { headless: false, locale: "de-DE", args: ["--headless=new", "--lang=de-DE", `--disable-extensions-except=${TE}`, `--load-extension=${TE}`] });
  let [sw] = bc.serviceWorkers(); if (!sw) sw = await bc.waitForEvent("serviceworker", { timeout: 15000 });
  for (let i = 0; i < 40 && !(await sw.evaluate(() => chrome.scripting.getRegisteredContentScripts())).length; i++) await sleep(100);
  const pg = await bc.newPage(); pg.on("pageerror", e => kon.push("Seitenfehler " + e.message)); pg.on("console", m => kon.push(m.type() + ": " + m.text().slice(0, 200)));
  pg.on("worker", w => { kon.push("Rechen-Thread da"); w.on("close", () => kon.push("Rechen-Thread weg")); }); await pg.goto(SITE);
  await pg.evaluate(() => { window.KL = []; for (const a of ["mousedown", "mouseup", "click"]) addEventListener(a, e => KL.push([a, e.target.tagName, e.clientX, e.clientY]), true); });
  await pg.click("#t"); await pg.locator('button[title^="Mit Tropfen"]').click(); const t0 = Date.now();
  let fr; for (let i = 0; i < 200 && !fr; i++) { const f = pg.frames().find(x => x.url().includes("panel.html")); if (f && await f.locator("nav button").count().catch(() => 0)) fr = f; else await sleep(100); }
  const mit = () => fr.evaluate(() => { const b = [...document.querySelectorAll("button")].find(x => x.textContent === "Verschlüsseln"), r = b.getBoundingClientRect(); return { knopf: [r.left, r.top, r.right, r.bottom].map(Math.round), innen: [innerWidth, innerHeight], rollen: [scrollX, scrollY, document.documentElement.scrollWidth, document.documentElement.scrollHeight], klicks: window.KL || null, status: [...document.querySelectorAll(".msg")].map(x => x.className + ": " + x.textContent.slice(0, 60)), aus: [...document.querySelectorAll("section textarea")].map(x => x.value.length), stufe: [...document.querySelectorAll("section select")].map(x => x.value) }; });
  await fr.evaluate(() => { window.KL = []; for (const a of ["mousedown", "mouseup", "click"]) addEventListener(a, e => KL.push([a, e.target.tagName, e.target.textContent.slice(0, 14), e.clientX, e.clientY]), true); });
  console.log("==", name, "– Fenster nach", Date.now() - t0, "ms"); console.log("  vorher ", JSON.stringify(await mit()));
  await fr.locator("section textarea").first().inputValue(); await fr.locator("#app").innerText(); await pg.evaluate(() => document.querySelector("iframe") === null && ![...document.querySelectorAll("*")].some(e => e.shadowRoot)); await sleep(warte);
  await fr.locator("section select").nth(1).selectOption("2"); await fr.getByRole("button", { name: "Verschlüsseln", exact: true }).click();
  for (const w of [50, 1000, 4000, 6000]) { await sleep(w); console.log("  +" + w, JSON.stringify(await mit().catch(e => e.message))); }
  console.log("  Seite:", JSON.stringify(await pg.evaluate(() => [KL, document.documentElement.scrollWidth, innerWidth, innerHeight])), "Konsole:", JSON.stringify(kon));
  await bc.close(); site.close();
}
