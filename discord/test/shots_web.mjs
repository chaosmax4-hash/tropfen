// Bildschirmfotos der Web-App und der Browser-Erweiterung für GitHub (keine Prüfung): node test/shots_web.mjs <Zielordner>
// Braucht die gebauten Fassungen (node build-web.mjs ..  → ../web und ../browser-extension).
import { createRequire } from "module"; import { execFileSync } from "child_process"; import http from "http"; import fs from "fs";
import os from "os"; import path from "path";
import { webserver } from "./serve.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const D = path.dirname(new URL(import.meta.url).pathname), ROOT = path.resolve(D, "..", "..");
const DST = process.argv[2] || "/tmp/tropfen-bilder"; fs.mkdirSync(DST, { recursive: true });
const WEB = path.join(ROOT, "web"), EXT = path.join(ROOT, "browser-extension");
const py = jobs => JSON.parse(execFileSync("python3", [path.join(D, "pyref.py")], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString());
const ws = await webserver(WEB);
const base = `http://127.0.0.1:${ws.address().port}/`;
const b = await chromium.launch();
// Web-App am PC: Text verschlüsselt, Dateien (mit Bild-Versteck)
const ctx = await b.newContext({ locale: "de-DE", viewport: { width: 1100, height: 820 }, deviceScaleFactor: 2 });
const p = await ctx.newPage(); await p.goto(base); await p.waitForTimeout(1500);
await p.locator("textarea").first().fill("Treffen morgen um 8 am alten Bahnhof");
await p.getByRole("button", { name: "Verschlüsseln", exact: true }).click();
await p.waitForFunction(() => document.querySelectorAll("section textarea")[1].value.length > 100, null, { timeout: 90000 }); await p.waitForTimeout(1500);
await p.screenshot({ path: `${DST}/web_text.png` });
await p.goto(base + "#datei"); await p.reload(); await p.waitForTimeout(1500);
await p.screenshot({ path: `${DST}/web_datei.png`, fullPage: true });
// Demo (Anna und Bert)
await p.goto(base + "demo.html"); await p.waitForFunction(() => /Fingerabdruck/.test(document.getElementById("fp").textContent), null, { timeout: 20000 });
await p.fill("#ai", "Treffen um 8 am Bahnhof?"); await p.click("#as");
await p.waitForFunction(() => document.querySelectorAll("#b .bubble").length === 1, null, { timeout: 30000 }).catch(() => {});
await p.waitForTimeout(800);
await p.screenshot({ path: `${DST}/web_demo.png` });
// Web-App am Handy
const ph = await b.newContext({ locale: "de-DE", viewport: { width: 412, height: 860 }, deviceScaleFactor: 3, isMobile: true });
const q = await ph.newPage(); await q.goto(base + "#bunde"); await q.waitForTimeout(1500);
await q.screenshot({ path: `${DST}/web_phone.png` });
await b.close();
// (3.9.2) Live-Link und Hilfe in der Web-App: Fake-Mikrofon = Live-Funk-Sendung der Tropfen-App
const ANNA = { id: "kA", name: "Anna", s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7", kalender: null, fingerabdruck: "B7E2-19C4-77A0-5D31" };
const WAV = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "shot")), "funk.wav");
execFileSync("python3", [path.join(D, "py_funkwav.py"), JSON.stringify(ANNA), "Bin in 10 Minuten am Bahnhof", WAV]);
const bl = await chromium.launch({ args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", `--use-file-for-fake-audio-capture=${WAV}`, "--autoplay-policy=no-user-gesture-required"] });
const lc = await bl.newContext({ locale: "de-DE", viewport: { width: 1100, height: 900 }, deviceScaleFactor: 2 }); await lc.grantPermissions(["microphone"]);
const lp = await lc.newPage();
await lp.addInitScript(kr => { try { localStorage.setItem("tropfen.keyrings", JSON.stringify([kr])); } catch {} }, ANNA);
await lp.goto(base + "#live"); await lp.waitForSelector(".trpf-live select", { timeout: 20000 }); await lp.waitForTimeout(600);
await lp.locator(".trpf-live select").first().selectOption("kA");
await lp.getByRole("button", { name: "Live starten" }).click();
await lp.waitForFunction(() => document.querySelector(".trpf-live .trpf-log").innerText.includes("Bahnhof"), null, { timeout: 90000 }).catch(() => {});
await lp.waitForTimeout(500);
await lp.screenshot({ path: `${DST}/web_live.png`, fullPage: true });
await lp.locator(".trpf-live").getByText("■ Stop").click(); await lp.waitForTimeout(800);
await lp.getByText("Hilfe", { exact: true }).click(); await lp.waitForSelector(".trpf-hl.h2");
await lp.locator(".trpf-hilfe input").fill("Quantenrechner und neue Angriffe"); await lp.locator(".trpf-hilfe-bar button", { hasText: "Suchen" }).click();
await lp.waitForTimeout(400);
await lp.screenshot({ path: `${DST}/web_hilfe.png` });
await bl.close(); ws.close();

// Browser-Erweiterung auf einer Web-Seite (Chat-Attrappe): beim Überfahren → entschlüsselt
const kr = { s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55" };
const [m1, m2] = py([{ op: "enc", until: 2, text: "Wir treffen uns um 8 am alten Bahnhof.", kr }, { op: "enc", until: 2, text: "Alles klar, bis dann!", kr }]);
const site = http.createServer((qq, r) => { r.writeHead(200, { "content-type": "text/html; charset=utf-8" }); r.end(`<!doctype html><html><head><meta charset="utf-8"><style>
 body{margin:0;font:15px/1.45 "Noto Sans",Helvetica,Arial,sans-serif;background:#eef1f5;color:#1d2433}
 header{background:#2b3a55;color:#fff;padding:12px 20px;font-weight:600}
 .chat{max-width:760px;margin:18px auto;background:#fff;border-radius:12px;padding:14px 18px;box-shadow:0 2px 8px rgba(0,0,0,.08)}
 .m{margin:10px 0}.n{font-weight:600;margin-right:6px}.t{word-break:break-all;color:#333}
 textarea{width:100%;box-sizing:border-box;border:1px solid #ccd3de;border-radius:8px;padding:8px;font:inherit}</style></head><body>
 <header>Beispiel-Forum · Nachrichten</header><div class="chat">
 <div class="m"><span class="n">Anna:</span><span class="t" id="m">${m1.r}</span></div>
 <div class="m"><span class="n">Bert:</span><span class="t">${m2.r}</span></div>
 <textarea id="t" rows="3">Antwort schreiben …</textarea></div></body></html>`); }).listen(0, "127.0.0.1");
await new Promise(r => site.on("listening", r));
// (3.9.7) Die Erweiterung läuft nur auf erlaubten Websites: für das Bild eine Kopie, der die Beispielseite schon erlaubt ist
const EXTB = fs.mkdtempSync(path.join(os.tmpdir(), "exterl")); fs.cpSync(EXT, EXTB, { recursive: true });
{ const m = JSON.parse(fs.readFileSync(EXTB + "/manifest.json", "utf8")); m.host_permissions.push("http://127.0.0.1/*"); fs.writeFileSync(EXTB + "/manifest.json", JSON.stringify(m)); }
const udd = fs.mkdtempSync(path.join(os.tmpdir(), "ext"));
const bc = await chromium.launchPersistentContext(udd, { headless: false, locale: "de-DE", viewport: { width: 1100, height: 720 }, deviceScaleFactor: 2,
  args: ["--headless=new", "--lang=de-DE", `--disable-extensions-except=${EXTB}`, `--load-extension=${EXTB}`] });
let [sw] = bc.serviceWorkers(); if (!sw) sw = await bc.waitForEvent("serviceworker", { timeout: 15000 });
for (let i = 0; i < 40 && !(await sw.evaluate(() => chrome.scripting.getRegisteredContentScripts())).length; i++) await new Promise(r => setTimeout(r, 100));
const pg = await bc.newPage(); await pg.goto(`http://127.0.0.1:${site.address().port}/`); await pg.waitForTimeout(800);
await pg.hover("#m"); await pg.waitForTimeout(400);
await pg.locator("button", { hasText: /Tropfen: (entschlüsseln|decrypt)/ }).click();
// das Fenster liegt in einem geschlossenen Schattenbaum – nur über die Rahmen-Liste erreichbar
let fr = null;
for (let i = 0; i < 200 && !fr; i++) { const f = pg.frames().find(x => x.url().includes("panel.html")); if (f && await f.locator("nav button, section textarea").count().catch(() => 0)) fr = f; else await pg.waitForTimeout(100); }
if (!fr) throw new Error("Tropfen-Fenster kam nicht");
await fr.getByRole("button", { name: "Entschlüsseln", exact: true }).click();
for (let i = 0; i < 60 && !(await fr.locator("section textarea").nth(1).inputValue()).includes("Bahnhof"); i++) await pg.waitForTimeout(500);
await pg.waitForTimeout(600);
await pg.screenshot({ path: `${DST}/browser_ext.png` });
await bc.close(); site.close();
console.log("ok", fs.readdirSync(DST));
