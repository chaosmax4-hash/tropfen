// Tropfen Web (PWA), Demo und Browser-Erweiterung in Chromium – Kompatibilität mit der App (Python) und dem Plugin
import { createRequire } from "module"; import { execFileSync, spawn } from "child_process";
import http from "http"; import fs from "fs"; import os from "os"; import path from "path";
const ROOT = new URL("../..", import.meta.url).pathname.replace(/\/$/, "");
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const D = path.dirname(new URL(import.meta.url).pathname), OUT = fs.existsSync(`${D}/../out/web`) ? `${D}/../out` : `${D}/../..`;   // frisch gebaut, sonst die Dateien im Repo
const py = (f, jobs) => { const r = JSON.parse(execFileSync("python3", [`${D}/${f}`], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString()); for (const x of r) if (!x.ok) throw new Error(x.err); return r.map(x => x.r); };
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const ANNA = { s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7" };
const types = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json" };
const srv = http.createServer((q, r) => { let f = q.url.split("?")[0]; if (f.endsWith("/")) f += "index.html"; const p = path.join(OUT, "web", f);
  if (!fs.existsSync(p)) { r.writeHead(404); return r.end(); } r.writeHead(200, { "content-type": types[path.extname(p)] || "application/octet-stream" }); r.end(fs.readFileSync(p)); }).listen(0, "127.0.0.1");
await new Promise(r => srv.on("listening", r));
const base = `http://127.0.0.1:${srv.address().port}/`;
const browser = await chromium.launch();
const ctx = await browser.newContext({ acceptDownloads: true, locale: "de-DE" });
const page = await ctx.newPage();
const errs = []; page.on("pageerror", e => errs.push(e.message));
page.on("dialog", d => d.accept());
await page.goto(base);
await page.waitForSelector("nav button");
ok(await page.locator("nav button").count() === 7, "Web-App lädt: Text, Dateien, Live, Schlüsselbunde, Sync, Hilfe, Info");
// Schlüsselbund „Anna“ anlegen
await page.getByRole("button", { name: "Schlüsselbunde", exact: true }).click(); await page.getByText("+ Neu").click();
const f = page.locator("section input");
await f.nth(0).fill("Anna"); await f.nth(1).fill(ANNA.s1_master); await f.nth(2).fill(ANNA.s2_master); await f.nth(3).fill(ANNA.s3_master); await f.nth(4).fill(ANNA.s3_zusatzschluessel);
await page.getByText("Speichern").click();
await page.waitForFunction(() => /gespeichert/.test(document.querySelector(".msg").textContent));
const fpWeb = (await page.locator(".msg").innerText()).match(/\(([0-9A-F-]+)\)/)[1];
const [pyFp] = py("pyref.py", [{ op: "bundle", json: JSON.stringify({ format: "Tropfen-Schluesselbund", version: 4, ...ANNA, kalender: null, audio: null }) }]);
ok(fpWeb === pyFp.fp, "Schlüsselbund: gleicher Fingerabdruck wie die App " + fpWeb);
// Python S3 -> Web entschlüsselt (automatisch, alle Bunde)
const [code3] = py("pyref.py", [{ op: "enc", until: 3, text: "Grüße aus der App 🌧", kr: ANNA }]);
await page.getByRole("button", { name: "Text", exact: true }).click();
await page.locator("section textarea").first().fill(code3);
await page.getByRole("button", { name: "Entschlüsseln", exact: true }).click();
await page.waitForFunction(() => /Entschlüsselt|passt|Fehler/.test(document.querySelector(".msg").textContent), null, { timeout: 60000 });
ok(await page.locator("section textarea").nth(1).inputValue() === "Grüße aus der App 🌧" && /S3 · Anna/.test(await page.locator(".msg").innerText()), "App-S3 → Web entschlüsselt (S3 · Anna)");
// Web S2 -> Python
await page.locator("section select").first().evaluate(s => { s.value = [...s.options].find(o => o.text.startsWith("Anna")).value; s.dispatchEvent(new Event("change")); });
await page.locator("section select").nth(1).selectOption("2");
await page.locator("section textarea").first().fill("Hallo App, hier ist der Browser");
await page.getByRole("button", { name: "Verschlüsseln", exact: true }).click();
await page.waitForFunction(() => /Verschlüsselt: S2/.test(document.querySelector(".msg").textContent), null, { timeout: 60000 });
const webCode = await page.locator("section textarea").nth(1).inputValue();
const [back] = py("pyref.py", [{ op: "dec", until: 2, code: webCode, kr: ANNA }]);
ok(back === "Hallo App, hier ist der Browser", "Web-S2 → App entschlüsselt");
// Datei: Web verschlüsselt -> App entschlüsselt
await page.getByRole("button", { name: "Dateien", exact: true }).click();
await page.locator("section select").first().evaluate(s => { s.value = [...s.options].find(o => o.text.startsWith("Anna")).value; s.dispatchEvent(new Event("change")); });
const tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "w")), "brief.txt"); fs.writeFileSync(tmp, "Geheimer Brief\n".repeat(50));
const [chooser] = await Promise.all([page.waitForEvent("filechooser"), page.getByText("Dateien wählen & verschlüsseln …").click()]);
const [dl] = await Promise.all([page.waitForEvent("download", { timeout: 60000 }), chooser.setFiles(tmp)]);
const trpf = fs.readFileSync(await dl.path());
const [dec] = py("pyref.py", [{ op: "fdec", data: trpf.toString("base64"), kr: ANNA }]);
ok(dec.name === "brief.txt" && Buffer.from(dec.data, "base64").toString() === "Geheimer Brief\n".repeat(50), "Datei: Web → .trpf → App entschlüsselt (" + dl.suggestedFilename() + ")");
// Ordner im Browser verschlüsseln -> App packt ihn aus
const od = fs.mkdtempSync(path.join(os.tmpdir(), "od")), top = path.join(od, "Fotos");
fs.mkdirSync(path.join(top, "sub", "x".repeat(110)), { recursive: true });
fs.writeFileSync(path.join(top, "a.txt"), "eins"); fs.writeFileSync(path.join(top, "sub", "x".repeat(110), "bild.bin"), Buffer.alloc(70000, 7));
const p2 = await ctx.newPage(); await p2.goto(base + "#datei"); await p2.waitForSelector("nav button");
await p2.locator("section select").first().evaluate(s => { s.value = [...s.options].find(o => o.text.startsWith("Anna")).value; s.dispatchEvent(new Event("change")); });
await p2.getByText("Ordner wählen & verschlüsseln …").click();
const [dl2] = await Promise.all([p2.waitForEvent("download", { timeout: 60000 }), p2.setInputFiles("input[webkitdirectory]", top)]);
await p2.close();
fs.writeFileSync(path.join(od, "o.trpf"), fs.readFileSync(await dl2.path()));
const outd = path.join(od, "aus"); fs.mkdirSync(outd);
execFileSync("python3", ["-c", `import sys; sys.path[:0]=['${ROOT}']; sys.path.append('${ROOT}/tests/stubs_full')
from tropfen.core.filecrypt import decrypt_file; from tropfen.core.keys import parse_extra
print(decrypt_file(sys.argv[1], sys.argv[2], ${JSON.stringify(ANNA.s2_master)}, ${JSON.stringify(ANNA.s3_master)}, parse_extra(${JSON.stringify(ANNA.s3_zusatzschluessel)}), master1=${JSON.stringify(ANNA.s1_master)})["path"])`, path.join(od, "o.trpf"), outd]);
ok(fs.readFileSync(path.join(outd, "Fotos", "a.txt"), "utf8") === "eins" && fs.readFileSync(path.join(outd, "Fotos", "sub", "x".repeat(110), "bild.bin")).length === 70000,
  "Ordner im Browser verschlüsselt (lange Pfade) → die App packt ihn wieder als Ordner aus");
// Sync mit eigenem Server (CORS) – gleicher Tresor wie die App
const sdir = fs.mkdtempSync(path.join(os.tmpdir(), "srv")), port = 19765 + Math.floor(Math.random() * 500);
const sp = spawn("python3", [ROOT + "/tools/sync_server.py", "--ordner", sdir, "--token", "tok", "--host", "127.0.0.1", "--port", String(port)], { stdio: "ignore" });
await sleep(700);
const PC = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "pc")), "schluesselbuende");
py("py_sync.py", [{ op: "save", dir: PC, bunde: [["Bert", "B1x", "B2x", "B3x", ""]] }, { op: "srvsync", dir: PC, url: `http://127.0.0.1:${port}/derk`, token: "tok", pw: "treppe-wolke-geige-salz-mond" }]);
await page.getByText("⟳ Sync").click();
await page.locator("section select").first().selectOption("server");
await page.locator('section input[placeholder^="https://"]').fill(`http://127.0.0.1:${port}/derk`);
await page.locator('section input[placeholder="Token"]').fill("tok");
await page.locator('section input[placeholder^="auf allen"]').fill("treppe-wolke-geige-salz-mond");
await page.getByText("⟳ Jetzt abgleichen").click();
await page.waitForFunction(() => /✓|Achtung/.test(document.querySelector(".msg").textContent), null, { timeout: 60000 });
ok(/✓ 1 neu/.test(await page.locator(".msg").innerText()), "Sync (eigener Server, CORS): Web holt „Bert“ von der App – " + await page.locator(".msg").innerText());
const [, listPC] = py("py_sync.py", [{ op: "srvsync", dir: PC, url: `http://127.0.0.1:${port}/derk`, token: "tok", pw: "treppe-wolke-geige-salz-mond" }, { op: "list", dir: PC }]);
ok(JSON.stringify(listPC.map(x => x[0])) === '["Anna","Bert"]', "App bekommt „Anna“ aus dem Browser");
sp.kill();
// offline (Service Worker)
await page.goto(base);
await page.waitForFunction(async () => (await caches.keys()).length > 0 && !!(await navigator.serviceWorker.ready).active, null, { timeout: 20000, polling: 500 }).catch(() => {});
await page.reload(); await page.waitForFunction(() => !!navigator.serviceWorker.controller, null, { timeout: 15000 }).catch(() => {});
await page.waitForTimeout(1000);
const swInfo = await page.evaluate(async () => ({ c: !!navigator.serviceWorker.controller, k: await caches.keys(), u: location.href }));
await ctx.setOffline(true);
await page.reload().catch(e => console.log("reload:", e.message.slice(0, 120)));
await page.waitForTimeout(1500);
if (await page.locator("nav button").count().catch(() => 0) !== 7) console.log("offline debug", JSON.stringify(swInfo), (await page.content().catch(() => "")).slice(0, 300));
ok(await page.locator("nav button").count().catch(() => 0) === 7, "offline: Web-App startet aus dem Zwischenspeicher");
await ctx.setOffline(false);
// (3.9.7) nirgends „null“, „undefined“ oder „NaN“ auf dem Bildschirm
await page.goto(base); await page.locator("nav button").first().waitFor({ timeout: 20000 }); const schrott = [];
for (let i = 0; i < 7; i++) { await page.locator("nav button").nth(i).click(); await page.waitForTimeout(150); const t = await page.evaluate(() => document.body.innerText); if (i !== 5 && /\b(null|undefined|NaN)\b/.test(t)) schrott.push(i + ": " + t.match(/.{0,40}\b(null|undefined|NaN)\b.{0,40}/)[0]); }
ok(!schrott.length, "kein „null“ oder „undefined“ in den Ansichten " + schrott.join(" | "));
// Demo
await page.goto(base + "demo.html"); await page.waitForFunction(() => /Fingerabdruck/.test(document.getElementById("fp").textContent), null, { timeout: 20000 });
await page.fill("#ai", "Treffen um 8?"); await page.click("#as");
await page.waitForFunction(() => document.querySelectorAll("#b .bubble").length === 1, null, { timeout: 30000 });
ok(/Treffen um 8\?/.test(await page.locator("#b .bubble").innerText()) && !(await page.locator("#w").innerText()).includes("Treffen"), "Demo: Anna → (Geheimtext) → Bert liest");
ok(!errs.length, "keine Fehler (Web) " + errs.join(" | "));
await browser.close();

// Browser-Erweiterung (Chromium, entpackt geladen)
const ext = path.resolve(`${OUT}/browser-extension`), udd = fs.mkdtempSync(path.join(os.tmpdir(), "ext"));
const bc = await chromium.launchPersistentContext(udd, { headless: false, locale: "de-DE", args: ["--headless=new", "--lang=de-DE", `--disable-extensions-except=${ext}`, `--load-extension=${ext}`] });
let [sw] = bc.serviceWorkers(); if (!sw) sw = await bc.waitForEvent("serviceworker", { timeout: 15000 });
const extId = sw.url().split("/")[2];
ok(!!extId, "Erweiterung geladen (" + extId + ")");
const [msgCode] = py("pyref.py", [{ op: "enc", until: 2, text: "Nachricht im Web-Chat", kr: { s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55" } }]);
const site = http.createServer((q, r) => { r.writeHead(200, { "content-type": "text/html; charset=utf-8" }); r.end(`<html><body><textarea id="t" rows="4" cols="40">Hallo aus dem Webformular</textarea><div class="chat"><p id="m">${msgCode}</p></div></body></html>`); }).listen(0, "127.0.0.1");
await new Promise(r => site.on("listening", r));
const pg = await bc.newPage(); const perr = []; pg.on("pageerror", e => perr.push(e.message));
await pg.goto(`http://127.0.0.1:${site.address().port}/`);
await pg.click("#t"); await sleep(400);
await pg.locator('button[title="Mit Tropfen ver-/entschlüsseln"]').click();
const fr = pg.frameLocator("iframe");
await fr.locator("nav button").first().waitFor({ timeout: 20000 });
ok((await fr.locator("section textarea").first().inputValue()) === "Hallo aus dem Webformular", "am Textfeld öffnet Tropfen mit dem Feldinhalt");
await fr.locator("section select").nth(1).selectOption("2");
await fr.getByRole("button", { name: "Verschlüsseln", exact: true }).click();
await pg.waitForFunction(() => !document.querySelector("iframe"), null, { timeout: 60000 });
const ct = await pg.inputValue("#t");
const [bk] = py("pyref.py", [{ op: "dec", until: 2, code: ct, kr: { s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55" } }]);
ok(bk === "Hallo aus dem Webformular" && ct !== bk, "Erweiterung: Geheimtext steht im Feld, die App entschlüsselt ihn");
await pg.hover("#m"); await sleep(300);
await pg.locator("button", { hasText: /Tropfen: (entschlüsseln|decrypt)/ }).click();
const fr2 = pg.frameLocator("iframe");
await fr2.locator("nav button").first().waitFor({ timeout: 20000 });
await fr2.getByRole("button", { name: "Entschlüsseln", exact: true }).click();
// langsame Rechner (GitHub): Entschlüsseln mit Argon2 kann dauern – bis zu 30 s auf das Ergebnis warten
for (let i = 0; i < 60 && (await fr2.locator("section textarea").nth(1).inputValue()) !== "Nachricht im Web-Chat"; i++) await pg.waitForTimeout(500);
ok((await fr2.locator("section textarea").nth(1).inputValue()) === "Nachricht im Web-Chat", "Geheimtext auf der Seite: „Tropfen“ beim Überfahren → entschlüsselt");
const pop = await bc.newPage(); await pop.goto(`chrome-extension://${extId}/panel.html`);
await pop.locator("nav button").first().waitFor({ timeout: 20000 }).catch(() => {});
ok(await pop.locator("nav button").count() === 7, "Erweiterungs-Popup (panel.html) lädt");
// (3.9.2) Live-Link und Hilfe auch in der Erweiterung
await pop.getByText("Live", { exact: true }).click();
ok(await pop.getByText("Live in eigenem Tab öffnen").count() === 1, "Erweiterung: Live-Tab bietet den eigenen Tab an (Mikrofon)");
const lt = await bc.newPage(); lt.on("pageerror", e => perr.push(e.message)); await lt.goto(`chrome-extension://${extId}/panel.html#live`);
await lt.waitForSelector(".trpf-live", { timeout: 20000 }).catch(() => {});
ok(await lt.getByRole("button", { name: "Live starten" }).count() === 1 && /ML-KEM-1024/.test(await lt.locator(".trpf-live .trpf-log").innerText().catch(() => "")), "Erweiterung: Live-Link im eigenen Tab (wie Plugin/App)");
await pop.getByText("Hilfe", { exact: true }).click();
ok(await pop.locator(".trpf-hl.h2").count() >= 40, "Erweiterung: Hilfe mit allen Kapiteln");
ok(!perr.length, "keine Fehler (Erweiterung) " + perr.join(" | "));
await bc.close(); site.close(); srv.close();
console.log(fails ? `\n${fails} FEHLER` : "\nalle Web-/Erweiterungs-Prüfungen bestanden"); process.exit(fails ? 1 : 0);
