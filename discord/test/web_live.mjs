// (3.9.2) Web-App: Live-Link (Ton) wie Plugin und App – Fake-Mikrofon = Live-Funk-Sendung der Tropfen-App:
// empfangen, mit dem Bund entschlüsseln, anzeigen; Senden; Hilfe-Tab mit Kapiteln und Suche.
import { createRequire } from "module"; import { execFileSync } from "child_process"; import fs from "fs"; import http from "http"; import path from "path"; import os from "os";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const D = path.dirname(new URL(import.meta.url).pathname), OUT = fs.existsSync(`${D}/../out/web`) ? `${D}/../out` : `${D}/../..`;
const TMPD = fs.mkdtempSync(os.tmpdir() + "/tropfen-weblive-");
const ANNA = { id: "kA", name: "Anna", s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7", kalender: null, fingerabdruck: "" };
const WAV = `${TMPD}/funk.wav`;
execFileSync("python3", [path.join(D, "py_funkwav.py"), JSON.stringify(ANNA), "Live-Funk aus der Tropfen-App an die Web-App \u{1F4E1}", WAV]);
const types = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json" };
const ws = http.createServer((q, r) => { let f = q.url.split("?")[0]; if (f.endsWith("/")) f += "index.html"; const p = path.join(OUT, "web", f);
  if (!fs.existsSync(p)) { r.writeHead(404); return r.end(); } r.writeHead(200, { "content-type": types[path.extname(p)] || "application/octet-stream" }); r.end(fs.readFileSync(p)); }).listen(0, "127.0.0.1");
await new Promise(r => ws.on("listening", r));
const browser = await chromium.launch({ args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", `--use-file-for-fake-audio-capture=${WAV}`, "--autoplay-policy=no-user-gesture-required"] });
const ctx = await browser.newContext({ locale: "de-DE" }); await ctx.grantPermissions(["microphone"]);
const page = await ctx.newPage();
const errs = []; page.on("pageerror", e => errs.push(e.message));
await page.addInitScript(kr => {
  try { if (!localStorage.getItem("tropfen.keyrings")) localStorage.setItem("tropfen.keyrings", JSON.stringify([kr])); } catch {}
  window.TX = [];
  const st = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function (...a) { try { TX.push(this.buffer.length); } catch {} return st.apply(this, a); };
}, ANNA);
await page.goto(`http://127.0.0.1:${ws.address().port}/#live`);
await page.waitForSelector(".trpf-live select", { timeout: 20000 });
ok(await page.locator("nav button.on").innerText() === "Live", "Web-App: Tab „Live“");
await page.waitForTimeout(500);
await page.locator(".trpf-live select").first().selectOption("kA");
await page.getByRole("button", { name: "Live starten" }).click();
await page.waitForFunction(() => document.querySelector(".trpf-live .trpf-log").innerText.includes("Live an"), null, { timeout: 30000 });
ok(true, "Live gestartet (Fake-Mikrofon, eigener Rechen-Thread)");
await page.waitForFunction(() => document.querySelector(".trpf-live .trpf-log").innerText.includes("an die Web-App \u{1F4E1}"), null, { timeout: 90000 }).catch(() => {});
const logTxt = await page.locator(".trpf-live .trpf-log").innerText();
ok(/Live-Funk \(S3 · Anna\)/.test(logTxt) && logTxt.includes("an die Web-App \u{1F4E1}"), "Live-Funk-Sendung der Tropfen-App in der Web-App empfangen und mit „Anna“ entschlüsselt");
ok(await page.getByText("Sprechen (halten)").count() === 1, "Sprechtaste vorhanden");
// Tab-Wechsel: Live läuft weiter
await page.getByText("Hilfe", { exact: true }).click();
ok(await page.locator(".trpf-hl.h2").count() >= 40 && await page.locator(".trpf-hl.part").count() === 5, "Hilfe: alle Kapitel in fünf Teilen");
await page.locator(".trpf-hilfe input").fill("ML-KEM-1024"); await page.locator(".trpf-hilfe-bar button", { hasText: "Suchen" }).click();
ok(/ML-KEM-1024/.test(await page.locator(".trpf-hl.hit").innerText().catch(() => "")), "Hilfe: Suche findet „ML-KEM-1024“");
await page.locator(".trpf-hilfe select").selectOption({ index: 24 });
ok(await page.evaluate(() => document.querySelector(".trpf-hilfe-text").scrollTop > 100), "Hilfe: Kapitel-Auswahl springt");
await page.getByText("Live", { exact: true }).click();
ok(await page.locator(".trpf-live .trpf-log").innerText().then(t => t.includes("an die Web-App \u{1F4E1}")), "zurück im Live-Tab: Verlauf ist noch da");
await page.locator(".trpf-live input[type=text]").fill("Antwort aus der Web-App");
await page.locator(".trpf-live input[type=text]").press("Enter");
await page.waitForFunction(() => TX.some(n => n > 48000), null, { timeout: 60000 }).catch(() => {});
ok(await page.evaluate(() => TX.some(n => n > 48000)), "Senden: Live-Funk an alle wird abgespielt");
await page.locator(".trpf-live").getByText("■ Stop").click();
await page.waitForFunction(() => document.querySelector(".trpf-live .trpf-ls").textContent.includes("aus"), null, { timeout: 10000 }).catch(() => {});
ok(await page.getByRole("button", { name: "Live starten" }).count() === 1, "Stop");
// Englisch
const en = await browser.newContext({ locale: "en-US" }); const ep = await en.newPage(); ep.on("pageerror", e => errs.push(e.message));
await ep.goto(`http://127.0.0.1:${ws.address().port}/#hilfe`);
await ep.waitForSelector(".trpf-hl.h1", { timeout: 20000 });
ok(/HELP & DOCUMENTATION/.test(await ep.locator(".trpf-hl.h1").innerText()) && await ep.getByText("Help", { exact: true }).count() === 1, "Englisch: Hilfe englisch");
ok(!errs.length, "keine Seitenfehler " + errs.slice(0, 3).join(" | "));
await browser.close(); ws.close();
console.log(`\nWeb-App Live + Hilfe: ${fails ? fails + " FEHLER" : "ALLE OK"}`); process.exit(fails ? 1 : 0);
