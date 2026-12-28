// Tropfen Web (PWA), Demo und Browser-Erweiterung in Chromium – Kompatibilität mit der App (Python) und dem Plugin
import { createRequire } from "module"; import { execFileSync, spawn } from "child_process";
import http from "http"; import fs from "fs"; import os from "os"; import path from "path";
const ROOT = new URL("../..", import.meta.url).pathname.replace(/\/$/, "");
import { webserver } from "./serve.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const D = path.dirname(new URL(import.meta.url).pathname), OUT = fs.existsSync(`${D}/../out/web`) ? `${D}/../out` : `${D}/../..`;   // frisch gebaut, sonst die Dateien im Repo
const py = (f, jobs) => { const r = JSON.parse(execFileSync("python3", [`${D}/${f}`], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString()); for (const x of r) if (!x.ok) throw new Error(x.err); return r.map(x => x.r); };
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const ANNA = { s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7" };
const srv = await webserver(path.join(OUT, "web"));
const base = `http://127.0.0.1:${srv.address().port}/`;
const browser = await chromium.launch();
const ctx = await browser.newContext({ acceptDownloads: true, locale: "de-DE" });
const page = await ctx.newPage();
const errs = []; page.on("pageerror", e => errs.push(e.message));
page.on("dialog", d => d.accept());
await page.goto(base);
await page.waitForSelector("nav button");
ok(await page.locator("nav button").count() === 9, "Web-App lädt: Nachricht, Dateien, Laufwerke, Live-Funk, Ton, Schlüssel, Geräte-Sync, Einstellungen, Hilfe");
// Schlüsselbund „Anna“ anlegen
await page.getByRole("button", { name: "Schlüssel", exact: true }).click(); await page.getByRole("button", { name: "Von Hand eingeben…" }).click();
const f = page.locator("section input");
await f.nth(0).fill("Anna"); await f.nth(1).fill(ANNA.s1_master); await f.nth(2).fill(ANNA.s2_master); await f.nth(3).fill(ANNA.s3_master); await f.nth(4).fill(ANNA.s3_zusatzschluessel);
await page.getByRole("button", { name: "Speichern", exact: true }).click();
await page.waitForFunction(() => /gespeichert/.test(document.querySelector(".msg").textContent));
const fpWeb = (await page.locator(".msg").innerText()).match(/\(([0-9A-F-]+)\)/)[1];
const [pyFp] = py("pyref.py", [{ op: "bundle", json: JSON.stringify({ format: "Tropfen-Schluesselbund", version: 4, ...ANNA, kalender: null, audio: null }) }]);
ok(fpWeb === pyFp.fp, "Schlüsselbund: gleicher Fingerabdruck wie die App " + fpWeb);
// Python S3 -> Web entschlüsselt (automatisch, alle Bunde)
const [code3] = py("pyref.py", [{ op: "enc", until: 3, text: "Grüße aus der App 🌧", kr: ANNA }]);
await page.getByRole("button", { name: "Nachricht", exact: true }).click();
await page.locator("section textarea").first().fill(code3);
await page.getByRole("button", { name: "Entschlüsseln", exact: true }).click();
await page.waitForFunction(() => /Entschlüsselt|passt|Fehler/.test(document.querySelector(".msg").textContent), null, { timeout: 60000 });
ok(await page.locator("section textarea").nth(1).inputValue() === "Grüße aus der App 🌧" && /S3, Schlüsselbund „Anna“/.test(await page.locator(".msg").innerText()), "App-S3 → Web entschlüsselt (S3 · Anna)");
// Web S2 -> Python
await page.locator("section select").first().evaluate(s => { s.value = [...s.options].find(o => o.text.startsWith("Anna")).value; s.dispatchEvent(new Event("change")); });
await page.locator("section select").nth(1).selectOption("2");
await page.locator("section textarea").first().fill("Hallo App, hier ist der Browser");
await page.getByRole("button", { name: "Verschlüsseln", exact: true }).click();
await page.waitForFunction(() => /Verschlüsselt \(Stufe 2\)/.test(document.querySelector(".msg").textContent), null, { timeout: 60000 });
const webCode = await page.locator("section textarea").nth(1).inputValue();
const [back] = py("pyref.py", [{ op: "dec", until: 2, code: webCode, kr: ANNA }]);
ok(back === "Hallo App, hier ist der Browser", "Web-S2 → App entschlüsselt");
// Datei: Web verschlüsselt -> App entschlüsselt
await page.getByRole("button", { name: "Dateien", exact: true }).click();
await page.locator("section select").first().evaluate(s => { s.value = [...s.options].find(o => o.text.startsWith("Anna")).value; s.dispatchEvent(new Event("change")); });
const tmp = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "w")), "brief.txt"); fs.writeFileSync(tmp, "Geheimer Brief\n".repeat(50));
const [chooser] = await Promise.all([page.waitForEvent("filechooser"), page.getByRole("button", { name: "Datei verschlüsseln…" }).click()]);
const [dl] = await Promise.all([page.waitForEvent("download", { timeout: 60000 }), chooser.setFiles(tmp)]);
const trpf = fs.readFileSync(await dl.path());
const [dec] = py("pyref.py", [{ op: "fdec", data: trpf.toString("base64"), kr: ANNA }]);
ok(dec.name === "brief.txt" && Buffer.from(dec.data, "base64").toString() === "Geheimer Brief\n".repeat(50), "Datei: Web → .trpf → App entschlüsselt (" + dl.suggestedFilename() + ")");
// Ordner im Browser verschlüsseln -> App packt ihn aus
const od = fs.mkdtempSync(path.join(os.tmpdir(), "od")), top = path.join(od, "Fotos");
fs.mkdirSync(path.join(top, "sub", "x".repeat(110)), { recursive: true });
fs.writeFileSync(path.join(top, "a.txt"), "eins"); fs.writeFileSync(path.join(top, "sub", "x".repeat(110), "bild.bin"), Buffer.alloc(70000, 7));
{ // Adresse mit einem Namen, den es nicht gibt (auch Namen, die jedes Objekt kennt): Startseite statt leerer Seite
  const pa = await ctx.newPage(), fehler = []; pa.on("pageerror", e => fehler.push(e.message)); let gut = 0;
  for (const n of ["constructor", "toString", "__proto__", "gibtesnicht", "info"]) {
    await pa.goto("about:blank"); await pa.goto(base + "#" + n); await pa.waitForSelector("nav button.on");
    gut += (await pa.locator("nav button.on").innerText()) === (n === "info" ? "Einstellungen" : "Nachricht") && await pa.locator("section").count() > 0;
  }
  ok(gut === 5 && !fehler.length, "unbekannte Adressen (#constructor, #toString …) öffnen die Startseite, die alte Adresse #info die Einstellungen"); await pa.close();
}
const p2 = await ctx.newPage(); await p2.goto(base + "#datei"); await p2.waitForSelector("nav button");
await p2.locator("section select").first().evaluate(s => { s.value = [...s.options].find(o => o.text.startsWith("Anna")).value; s.dispatchEvent(new Event("change")); });
const [ordnerwahl] = await Promise.all([p2.waitForEvent("filechooser"), p2.getByRole("button", { name: "Ordner verschlüsseln…" }).click()]);
const [dl2] = await Promise.all([p2.waitForEvent("download", { timeout: 60000 }), ordnerwahl.setFiles(top)]);
await p2.close();
fs.writeFileSync(path.join(od, "o.trpf"), fs.readFileSync(await dl2.path()));
const outd = path.join(od, "aus"); fs.mkdirSync(outd);
execFileSync("python3", ["-c", `import sys; sys.path[:0]=['${ROOT}']; sys.path.append('${ROOT}/tests/stubs_full')
from tropfen.core.filecrypt import decrypt_file; from tropfen.core.keys import parse_extra
print(decrypt_file(sys.argv[1], sys.argv[2], ${JSON.stringify(ANNA.s2_master)}, ${JSON.stringify(ANNA.s3_master)}, parse_extra(${JSON.stringify(ANNA.s3_zusatzschluessel)}), master1=${JSON.stringify(ANNA.s1_master)})["path"])`, path.join(od, "o.trpf"), outd]);
ok(fs.readFileSync(path.join(outd, "Fotos", "a.txt"), "utf8") === "eins" && fs.readFileSync(path.join(outd, "Fotos", "sub", "x".repeat(110), "bild.bin")).length === 70000,
  "Ordner im Browser verschlüsselt (lange Pfade) → die App packt ihn wieder als Ordner aus");
{ // (3.9.7) … und der Browser macht selbst wieder einen Ordner daraus: ZIP von selbst, auf Wunsch gleich in einen gewählten Ordner
  const p3 = await ctx.newPage(); await p3.goto(base + "#datei"); await p3.waitForSelector("nav button");
  const [fc] = await Promise.all([p3.waitForEvent("filechooser"), p3.getByRole("button", { name: "Datei entschlüsseln…" }).click()]);
  const [z] = await Promise.all([p3.waitForEvent("download", { timeout: 60000 }), fc.setFiles(path.join(od, "o.trpf"))]);
  const inhalt = JSON.parse(execFileSync("python3", ["-c", "import sys,zipfile,json; z=zipfile.ZipFile(sys.argv[1]); print(json.dumps([z.testzip(), {n: len(z.read(n)) for n in z.namelist() if not n.endswith('/')}]))", await z.path()]));
  ok(z.suggestedFilename() === "Fotos.zip" && inhalt[0] === null && inhalt[1]["a.txt"] === 4 && inhalt[1][`sub/${"x".repeat(110)}/bild.bin`] === 70000, "Ordner im Browser entschlüsselt: Fotos.zip mit allen Unterordnern");
  await p3.evaluate(() => { window.showDirectoryPicker = () => navigator.storage.getDirectory(); });      // statt des Auswahlfensters: der eigene Speicher der Seite
  await p3.getByRole("button", { name: "In einen Ordner auspacken…" }).click(); await p3.getByText("Ausgepackt nach").waitFor({ timeout: 20000 });
  const da = await p3.evaluate(async l => { const d = await (await navigator.storage.getDirectory()).getDirectoryHandle("Fotos"), u = await (await d.getDirectoryHandle("sub")).getDirectoryHandle("x".repeat(l));
    return [await (await (await d.getFileHandle("a.txt")).getFile()).text(), (await (await u.getFileHandle("bild.bin")).getFile()).size]; }, 110);
  ok(da[0] === "eins" && da[1] === 70000, "„In einen Ordner auspacken…“ schreibt den ganzen Ordner");
  // Ordner-Auswahl abgebrochen: nichts bleibt hängen
  const [ab] = await Promise.all([p3.waitForEvent("filechooser"), p3.getByRole("button", { name: "Ordner verschlüsseln…" }).click()]); void ab;
  await p3.evaluate(() => document.querySelector("input[webkitdirectory]").dispatchEvent(new Event("cancel")));
  ok(await p3.locator("input[webkitdirectory]").count() === 0, "Ordner-Auswahl abgebrochen: das unsichtbare Feld ist wieder weg");
  // Text und Ergebnis bleiben beim Seitenwechsel; ein misslungener Versuch lässt kein altes Ergebnis stehen
  const seite = n => p3.getByRole("button", { name: n, exact: true }).click(), feld = i => p3.locator("section textarea").nth(i), sagt = t => p3.waitForFunction(x => new RegExp(x).test(document.querySelector(".msg").textContent), t, { timeout: 60000 });
  await seite("Nachricht"); await p3.locator("section select").nth(1).selectOption("2"); await feld(0).fill("Entwurf"); await p3.getByRole("button", { name: "Verschlüsseln", exact: true }).click(); await sagt("Verschlüsselt \\(");
  const code = await feld(1).inputValue(); await seite("Dateien"); await seite("Nachricht");
  ok(code.length > 20 && await feld(0).inputValue() === "Entwurf" && await feld(1).inputValue() === code, "Seitenwechsel: Text und Ergebnis stehen noch da");
  await feld(0).fill(""); await p3.getByRole("button", { name: "Verschlüsseln", exact: true }).click(); await p3.waitForFunction(() => document.querySelector(".msg.bad"));
  ok(await feld(1).inputValue() === "", "misslungener Versuch: das alte Ergebnis ist weg – " + await p3.locator(".msg").innerText());
  await feld(0).fill("noch einmal"); await p3.getByRole("button", { name: "Verschlüsseln", exact: true }).click(); await sagt("Verschlüsselt \\(");
  await p3.evaluate(() => Object.defineProperty(navigator, "clipboard", { value: { writeText: () => Promise.reject(new Error("verboten")) }, configurable: true }));
  await p3.getByRole("button", { name: "Kopieren", exact: true }).click(); await sagt("Kopieren nicht erlaubt");
  ok(await p3.evaluate(() => { const t = document.querySelectorAll("section textarea")[1]; return t.selectionEnd - t.selectionStart === t.value.length; }), "Kopieren verboten: gesagt und der Text ist markiert");
  await p3.close();
}
{ // (3.9.7) Seite „Ton“: Text als Ton-Datei und wieder zurück, Kanaltest mit Antwort
  const p4 = await ctx.newPage(); await p4.goto(base + "#ton"); await p4.waitForSelector("nav button"); const ablage = fs.mkdtempSync(path.join(os.tmpdir(), "ton"));
  const wahl = i => p4.locator("section select").nth(i), knopf = n => p4.getByRole("button", { name: n }), sagt = t => p4.waitForFunction(x => new RegExp(x).test(document.querySelector(".msg").textContent), t, { timeout: 90000 });
  await wahl(0).evaluate(s => { s.value = [...s.options].find(o => o.text.startsWith("Anna")).value; s.dispatchEvent(new Event("change")); }); await wahl(1).selectOption("2");
  const speichere = async (n, als) => { const [d] = await Promise.all([p4.waitForEvent("download", { timeout: 90000 }), knopf(n).click()]), q = path.join(ablage, als); fs.copyFileSync(await d.path(), q); return [d.suggestedFilename(), q]; };
  const oeffne = async q => { const [c] = await Promise.all([p4.waitForEvent("filechooser"), knopf("Aufnahme öffnen…").click()]); await c.setFiles(q); };
  await p4.locator("section textarea").first().fill("Ton-Gruß 🌧"); const [n1, q1] = await speichere("Text als Ton-Datei…", "a.wav"); await sagt("zur Probe gelesen");
  await oeffne(q1); await sagt("Aufnahme gelesen");
  ok(n1 === "Tropfen_Nachricht.wav" && await p4.locator("section textarea[readonly]").inputValue() === "Ton-Gruß 🌧", "Seite „Ton“: Text als Ton-Datei gespeichert und aus der Aufnahme entschlüsselt");
  const [, q2] = await speichere("Kanaltest-WAV erzeugen…", "test.wav"); await oeffne(q2); await p4.locator("section table").waitFor({ timeout: 90000 }); const zeilen = await p4.locator("section tbody tr").count();
  const [, q3] = await speichere("Antwort-WAV: nur Ergebnis…", "antwort.wav"); await sagt("Antwort gespeichert"); await oeffne(q3); await p4.getByText("Bericht der Gegenstelle").waitFor({ timeout: 60000 });
  await knopf("Empfehlung übernehmen").click(); await sagt("Übernommen");      // (nur bei der Antwort: das Ergebnis eines Tests gilt für die andere Seite)
  ok(zeilen === 9 && await wahl(3).inputValue() === "13", `Kanaltest: ausgewertet (${zeilen} Zeilen), Antwort gelesen, Tempo-Stufe ${await wahl(3).inputValue()} übernommen`);
  const [c4] = await Promise.all([p4.waitForEvent("filechooser"), knopf("Datei als Ton-Datei…").click()]), brief4 = path.join(ablage, "zettel.txt"); fs.writeFileSync(brief4, "Kleiner Zettel");
  const [d4] = await Promise.all([p4.waitForEvent("download", { timeout: 90000 }), c4.setFiles(brief4)]), q4 = path.join(ablage, "zettel.wav"); fs.copyFileSync(await d4.path(), q4); await oeffne(q4); await p4.locator("section pre").waitFor({ timeout: 90000 });
  ok(d4.suggestedFilename() === "zettel_funk.wav" && await p4.locator("section pre").innerText() === "Kleiner Zettel", "Datei als Ton-Datei und zurück"); await p4.close(); fs.rmSync(ablage, { recursive: true, force: true });
}
// Sync mit eigenem Server (CORS) – gleicher Tresor wie die App
const sdir = fs.mkdtempSync(path.join(os.tmpdir(), "srv")), port = 19765 + Math.floor(Math.random() * 500);
const sp = spawn("python3", [ROOT + "/tools/sync_server.py", "--ordner", sdir, "--token", "tok", "--host", "127.0.0.1", "--port", String(port)], { stdio: "ignore" });
await sleep(700);
const PC = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "pc")), "schluesselbuende");
py("py_sync.py", [{ op: "save", dir: PC, bunde: [["Bert", "B1x", "B2x", "B3x", ""]] }, { op: "srvsync", dir: PC, url: `http://127.0.0.1:${port}/anna`, token: "tok", pw: "treppe-wolke-geige-salz-mond" }]);
await page.getByRole("button", { name: "Geräte-Sync", exact: true }).click();
await page.locator("section select").first().selectOption("server");
await page.locator('section input[placeholder^="https://"]').fill(`http://127.0.0.1:${port}/anna`);
await page.locator('section input[placeholder="Token"]').fill("tok");
await page.locator('section input[placeholder^="auf allen"]').fill("treppe-wolke-geige-salz-mond");
await page.getByRole("button", { name: "Jetzt abgleichen" }).click();
await page.waitForFunction(() => /Abgeglichen|Achtung/.test(document.querySelector(".msg").textContent), null, { timeout: 60000 });
ok(/Abgeglichen: 1 neu/.test(await page.locator(".msg").innerText()), "Sync (eigener Server, CORS): Web holt „Bert“ von der App – " + await page.locator(".msg").innerText());
const [, listPC] = py("py_sync.py", [{ op: "srvsync", dir: PC, url: `http://127.0.0.1:${port}/anna`, token: "tok", pw: "treppe-wolke-geige-salz-mond" }, { op: "list", dir: PC }]);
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
if (await page.locator("nav button").count().catch(() => 0) !== 9) console.log("offline debug", JSON.stringify(swInfo), (await page.content().catch(() => "")).slice(0, 300));
ok(await page.locator("nav button").count().catch(() => 0) === 9, "offline: Web-App startet aus dem Zwischenspeicher");
await ctx.setOffline(false);
// (3.9.7) nirgends „null“, „undefined“ oder „NaN“ auf dem Bildschirm
await page.goto(base); await page.locator("nav button").first().waitFor({ timeout: 20000 }); const schrott = [];
for (let i = 0; i < 7; i++) { await page.locator("nav button").nth(i).click(); await page.waitForTimeout(150); const t = await page.evaluate(() => document.body.innerText); if (i !== 6 && /\b(null|undefined|NaN)\b/.test(t)) schrott.push(i + ": " + t.match(/.{0,40}\b(null|undefined|NaN)\b.{0,40}/)[0]); }
ok(!schrott.length, "kein „null“ oder „undefined“ in den Ansichten " + schrott.join(" | "));
// Demo
await page.goto(base + "demo.html"); await page.waitForFunction(() => /Fingerabdruck/.test(document.getElementById("fp").textContent), null, { timeout: 20000 });
await page.fill("#ai", "Treffen um 8?"); await page.click("#as");
await page.waitForFunction(() => document.querySelectorAll("#b .bubble").length === 1, null, { timeout: 30000 });
ok(/Treffen um 8\?/.test(await page.locator("#b .bubble").innerText()) && !(await page.locator("#w").innerText()).includes("Treffen"), "Demo: Anna → (Geheimtext) → Bert liest");
ok(!errs.length, "keine Fehler (Web) " + errs.join(" | "));
await browser.close();

// Browser-Erweiterung (Chromium, entpackt geladen). (3.9.7, B15) Ohne Erlaubnis läuft sie auf keiner Website – den Erlauben-Dialog
// des Browsers kann ein Test nicht anklicken, deshalb: einmal wie ausgeliefert, einmal mit „erlaubter“ Testseite im Manifest.
// Sprache: das Fenster richtet sich nach navigator.language (locale), Schloss und Rechtsklick nach der Sprache des Browsers (LANGUAGE)
// viewport: Der unsichtbare Test-Browser ist in Wahrheit nur 800x600 groß. Klicks weiter unten gibt er (Chromium 130 immer, neuere
// manchmal) der Seite statt dem Fenster darüber – einen echten Browser betrifft das nicht, dort klickt man nur, was man sieht.
const EXT = path.resolve(`${OUT}/browser-extension`), oeffnen = async (dir, locale = "de-DE") => {
  const bc = await chromium.launchPersistentContext(fs.mkdtempSync(path.join(os.tmpdir(), "ext")), { headless: false, locale, viewport: { width: 780, height: 580 }, env: { ...process.env, LANGUAGE: locale.replace("-", "_") }, args: ["--headless=new", `--lang=${locale}`, `--disable-extensions-except=${dir}`, `--load-extension=${dir}`] });
  let [sw] = bc.serviceWorkers(); if (!sw) sw = await bc.waitForEvent("serviceworker", { timeout: 15000 });
  return [bc, sw, sw.url().split("/")[2]];
};
const STDKR = { s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55" };
const [msgCode] = py("pyref.py", [{ op: "enc", until: 2, text: "Nachricht im Web-Chat", kr: STDKR }]);
const site = http.createServer((q, r) => { r.writeHead(200, { "content-type": "text/html; charset=utf-8" }); r.end(`<html><body><textarea id="t" rows="4" cols="40">Hallo aus dem Webformular</textarea><textarea id="leer"></textarea><div class="chat"><p id="m">${msgCode}</p></div><script>window.MIT = []; addEventListener("message", e => MIT.push(JSON.stringify(e.data)));</script></body></html>`); }).listen(0, "127.0.0.1");
await new Promise(r => site.on("listening", r)); const SITE = `http://127.0.0.1:${site.address().port}/`, perr = [];
{
  const [bc, sw, id] = await oeffnen(EXT); ok(!!id, "Erweiterung geladen (" + id + ")");
  const m = JSON.parse(fs.readFileSync(EXT + "/manifest.json", "utf8")); ok(!JSON.stringify([m.content_scripts, m.host_permissions, m.permissions]).includes("*://") && !JSON.stringify(m).includes("<all_urls>") && m.content_scripts.every(c => c.matches.every(x => /discord\.com/.test(x))), "Manifest: von sich aus nur Discord, keine anderen Websites");
  const pg = await bc.newPage(); await pg.goto(SITE); await pg.click("#t"); await pg.hover("#m"); await sleep(700);
  ok(await pg.locator("button").count() === 0 && (await sw.evaluate(() => chrome.scripting.getRegisteredContentScripts())).length === 0, "nicht erlaubte Website: Tropfen fasst sie nicht an");
  // Fenster von einer fremden Seite eingebaut → leer
  await pg.evaluate(u => { const f = document.createElement("iframe"); f.src = u; f.id = "klau"; document.body.append(f); const g = document.createElement("iframe"); g.src = u + "?inline=" + "ab".repeat(16); document.body.append(g); }, `chrome-extension://${id}/panel.html`); await sleep(1500);
  const fremd = pg.frames().filter(f => f.url().includes("panel.html")); ok(fremd.length === 2 && (await Promise.all(fremd.map(f => f.evaluate(() => document.body.innerText + document.querySelectorAll("button,textarea").length)))).every(x => x === "Tropfen0"), "eine Seite kann das Tropfen-Fenster nicht selbst einbauen (bleibt leer)");
  // Leiste im Symbol-Fenster: Website des offenen Tabs, Erlauben fragt genau nach dieser Adresse
  const pop = await bc.newPage(); pop.on("pageerror", e => perr.push(e.message)); await pop.addInitScript(u => { window.FRAGE = []; chrome.tabs.query = async () => [{ url: u }]; chrome.permissions.request = async o => { FRAGE.push(o); return true; }; }, "https://web.whatsapp.com/chat?x=1");
  await pop.goto(`chrome-extension://${id}/panel.html`); await pop.getByRole("button", { name: "Auf dieser Website erlauben" }).click();
  ok(JSON.stringify(await pop.evaluate(() => FRAGE)) === '[{"origins":["https://web.whatsapp.com/*"]}]' && (await pop.locator("#app").innerText()).includes("Tropfen ist hier aus"), "Symbol-Fenster: „Auf dieser Website erlauben“ fragt nur nach dieser einen Website");
  await pop.getByRole("button", { name: "Einstellungen", exact: true }).click(); await pop.getByText("Geheimtext auf der Seite erkennen").waitFor(); await pop.locator("label", { hasText: "Auf discord.com" }).locator("input").uncheck(); await sleep(200);
  ok((await sw.evaluate(() => chrome.storage.local.get("tropfen.seiten")))["tropfen.seiten"].discord === false && (await pop.locator("#app").innerText()).includes("noch keine"), "Einstellungen: Liste der Websites und die Schalter");
  const d = await bc.newPage(); await bc.route("https://discord.com/**", r => r.fulfill({ status: 200, contentType: "text/html", body: "<html><body>Discord</body></html>" })); await d.goto("https://discord.com/app"); await sleep(1500);
  ok(await d.locator("#tropfen-engine").count() === 0 && await d.evaluate(() => !window.__tropfenWeb), "Discord-Schalter aus: Tropfen startet dort nicht"); await bc.close();
}
const TE = fs.mkdtempSync(path.join(os.tmpdir(), "exterl")); fs.cpSync(EXT, TE, { recursive: true });
{ const m = JSON.parse(fs.readFileSync(TE + "/manifest.json", "utf8")); m.host_permissions.push("http://127.0.0.1/*"); fs.writeFileSync(TE + "/manifest.json", JSON.stringify(m)); }
// … und dort liest die Erweiterung ihren Discord-Schalter erst nach einer Sekunde (wie manchmal auf einem langsamen Rechner)
{ const p = TE + "/discord-bridge.js", s = fs.readFileSync(p, "utf8"), t = s.replace("(async () => {", "(async () => { await new Promise(r => setTimeout(r, 1000));"); ok(s !== t, "discord-bridge.js: Verzögerung eingebaut"); fs.writeFileSync(p, t); }
const [bc, sw, extId] = await oeffnen(TE);
for (let i = 0; i < 40 && !(await sw.evaluate(() => chrome.scripting.getRegisteredContentScripts())).length; i++) await sleep(100);
ok(JSON.stringify((await sw.evaluate(() => chrome.scripting.getRegisteredContentScripts()))[0]?.matches) === '["http://127.0.0.1/*"]', "erlaubte Website: genau dort angemeldet");
const konsole = [], pg = await bc.newPage(); pg.on("pageerror", e => perr.push(e.message)); pg.on("console", m => konsole.push(m.type() + ": " + m.text().slice(0, 200))); pg.on("worker", w => { konsole.push("Rechen-Thread da"); w.on("close", () => konsole.push("Rechen-Thread weg")); }); await pg.goto(SITE);
// Das Fenster ist ein eigener Prozess: Im Dokument steht der Knopf schon, bevor der Browser das Fenster zum ersten Mal gezeichnet hat.
// Kein Mensch klickt, bevor er etwas sieht – also erst zeichnen lassen.
const gezeichnet = async f => { await f.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))); await sleep(250); return f; };
const SCHLOSS = 'button[title^="Mit Tropfen ver-/entschlüsseln"]', fenster = async (p = pg) => { for (let i = 0; i < 200; i++) { const f = p.frames().find(x => x.url().includes("panel.html")); if (f && await f.locator("nav button").count().catch(() => 0)) return gezeichnet(f); await sleep(100); } throw new Error("Tropfen-Fenster kam nicht"); };
// Klappt ein Schritt nicht: dazuschreiben, was das Fenster gerade zeigt und meldet (sonst sieht man auf GitHub nur „Timeout“)
const zeigen = async e => { console.log("Error: Fenster zeigt " + JSON.stringify((await fr.locator("#app").innerText().catch(x => x.message)).slice(-500)) + " – Konsole: " + JSON.stringify(konsole.slice(-8))); throw e; };
const weg = async () => { for (let i = 0; i < 600 && pg.frames().some(x => x.url().includes("panel.html")); i++) await sleep(100); };
await pg.click("#t"); await pg.locator(SCHLOSS).click(); let fr = await fenster();
ok((await fr.locator("section textarea").first().inputValue()) === "Hallo aus dem Webformular", "am Textfeld öffnet Tropfen mit dem Feldinhalt");
ok((await fr.locator("#app").innerText()).includes("sie konnte ihn mitlesen"), "Warnung: dieser Text stand schon lesbar im Feld der Website");
ok(await pg.evaluate(() => document.querySelector("iframe") === null && ![...document.querySelectorAll("*")].some(e => e.shadowRoot)), "die Seite kommt an das Fenster nicht heran (geschlossener Schattenbaum)");
await fr.locator("section select").nth(1).selectOption("2"); await fr.getByRole("button", { name: "Verschlüsseln", exact: true }).click();
await fr.getByRole("button", { name: "Trotzdem einsetzen" }).waitFor({ timeout: 60000 }).catch(zeigen); ok((await pg.inputValue("#t")) === "Hallo aus dem Webformular", "öffentliche Standard-Schlüssel: nichts ungefragt ins Feld gesetzt, sondern gewarnt");
await fr.getByRole("button", { name: "Trotzdem einsetzen" }).click(); await weg();
const ct = await pg.inputValue("#t"), [bk] = py("pyref.py", [{ op: "dec", until: 2, code: ct, kr: STDKR }]);
ok(bk === "Hallo aus dem Webformular" && ct !== bk, "Erweiterung: Geheimtext steht im Feld, die App entschlüsselt ihn");
// eigener Schlüsselbund, leeres Feld: direkt einsetzen; die Seite sieht keine Nachricht davon
const EIGENER = { s1_master: "e1-geheim", s2_master: "e2-geheim", s3_master: "e3-geheim", s3_zusatzschluessel: "" };
await sw.evaluate(k => chrome.storage.local.set({ "tropfen.keyrings": [{ id: "kE", name: "Eigener", ...k }] }), EIGENER);
await pg.click("#leer"); await pg.locator(SCHLOSS).click(); fr = await fenster(); ok((await fr.locator("#app").innerText()).includes("bekommt nur den Geheimtext"), "leeres Feld: Tropfen bittet, den Text gleich hier zu schreiben");
await fr.locator("section textarea").first().fill("nur für uns"); await fr.locator("section select").nth(1).selectOption("2"); await fr.getByRole("button", { name: "Verschlüsseln", exact: true }).click(); await weg();
const ct2 = await pg.inputValue("#leer"), [bk2] = py("pyref.py", [{ op: "dec", until: 2, code: ct2, kr: EIGENER }]); ok(bk2 === "nur für uns", "eigener Schlüsselbund: Geheimtext kommt direkt ins Feld");
ok(await pg.evaluate(() => MIT.length) === 0, "über die Seite selbst läuft keine Nachricht – sie bekommt nichts mit");
await pg.hover("#m"); await sleep(300); await pg.locator("button", { hasText: /Tropfen: (entschlüsseln|decrypt)/ }).click(); fr = await fenster();
await fr.getByRole("button", { name: "Entschlüsseln", exact: true }).click();
// langsame Rechner (GitHub): Entschlüsseln mit Argon2 kann dauern – bis zu 30 s auf das Ergebnis warten
for (let i = 0; i < 60 && (await fr.locator("section textarea").nth(1).inputValue()) !== "Nachricht im Web-Chat"; i++) await pg.waitForTimeout(500);
ok((await fr.locator("section textarea").nth(1).inputValue()) === "Nachricht im Web-Chat", "Geheimtext auf der Seite: „Tropfen“ beim Überfahren → entschlüsselt");
await fr.getByRole("button", { name: "Schließen" }).click(); await weg(); ok(!pg.frames().some(x => x.url().includes("panel.html")), "„Schließen“ im Fenster");
// Seite klickt den Knopf selbst (Skript) → nichts; abgeschaltet → kein Knopf
await pg.click("#t"); await pg.evaluate(s => document.querySelector(s).click(), SCHLOSS); await sleep(600); ok(!pg.frames().some(x => x.url().includes("panel.html")), "Klicks aus der Seite heraus (Skript) öffnen nichts");
await sw.evaluate(() => chrome.storage.local.set({ "tropfen.seiten": { schloss: false, suche: false } })); await sleep(300); await pg.click("#leer"); await pg.click("#t"); await pg.mouse.move(5, 5); await pg.hover("#m"); await sleep(500);
ok(await pg.locator("button:visible").count() === 0, "Schalter aus: kein Schloss, kein Suchen auf der Seite"); await sw.evaluate(() => chrome.storage.local.remove("tropfen.seiten"));
// Rechtsklick auf einer Seite ohne laufendes content.js (wie bei einmaliger Erlaubnis)
await sw.evaluate(async () => chrome.scripting.unregisterContentScripts()); await pg.reload(); await sw.evaluate(async t => { const [tab] = await chrome.tabs.query({ url: "http://127.0.0.1/*" }); chrome.contextMenus.onClicked.dispatch({ menuItemId: "tropfen", selectionText: t }, tab); }, msgCode);
fr = await fenster(); ok((await fr.locator("section textarea").first().inputValue()) === msgCode, "Rechtsklick → „Mit Tropfen …“: geht ohne dauerhafte Erlaubnis, mit dem markierten Text");
const pop = await bc.newPage(); await pop.goto(`chrome-extension://${extId}/panel.html`);
await pop.locator("nav button").first().waitFor({ timeout: 20000 }).catch(() => {});
ok(await pop.locator("nav button").count() === 9, "Erweiterungs-Popup (panel.html) lädt");
// (3.9.2) Live-Link und Hilfe auch in der Erweiterung
await pop.getByRole("button", { name: "Live-Funk", exact: true }).click();
ok(await pop.getByText("Live in eigenem Tab öffnen").count() === 1, "Erweiterung: „Live-Funk“ bietet den eigenen Tab an (Mikrofon)");
const lt = await bc.newPage(); lt.on("pageerror", e => perr.push(e.message)); await lt.goto(`chrome-extension://${extId}/panel.html#live`);
await lt.waitForSelector(".trpf-live", { timeout: 20000 }).catch(() => {});
ok(await lt.getByRole("button", { name: "Live starten" }).count() === 1 && /So geht es/.test(await lt.locator(".trpf-live .trpf-log").innerText().catch(() => "")), "Erweiterung: Live-Link im eigenen Tab (wie Plugin/App)");
await pop.getByRole("button", { name: "Hilfe", exact: true }).click();
ok(await pop.locator(".trpf-hl.h2").count() === 25, "Erweiterung: Hilfe mit allen Kapiteln");
// Discord-Schalter aus, aber erst spät gelesen: Bis dahin darf Tropfen auf discord.com nichts anfassen
await sw.evaluate(() => chrome.storage.local.set({ "tropfen.seiten": { discord: false } }));
await bc.route("https://discord.com/**", r => r.fulfill({ status: 200, contentType: "text/html", body: "<html><body>Discord<script>webpackChunkdiscord_app = [];</script></body></html>" }));
const dc = await bc.newPage(); await dc.goto("https://discord.com/app"); await dc.waitForFunction(() => document.documentElement.dataset.tropfen === "aus", null, { timeout: 15000 }).catch(() => {}); await sleep(500);
ok(await dc.evaluate(() => document.documentElement.dataset.tropfen === "aus" && !window.__tropfenWeb && webpackChunkdiscord_app.length === 0 && !document.getElementById("tropfen-engine")), "Discord-Schalter aus, spät gelesen: Discord bleibt trotzdem unberührt");
ok(!perr.length, "keine Fehler (Erweiterung) " + perr.join(" | "));
await bc.close();
// (3.9.7) dieselbe Erweiterung auf Chinesisch und Japanisch: Beschreibung, Schloss auf der Seite und das Fenster selbst
for (const [locale, ordner, reiter, knopf] of [["zh-CN", "zh_CN", "密钥", "加密"], ["ja-JP", "ja", "鍵", "暗号化"]]) {
  const [bc, sw] = await oeffnen(TE, locale), M = JSON.parse(fs.readFileSync(`${EXT}/_locales/${ordner}/messages.json`, "utf8"));
  for (let i = 0; i < 40 && !(await sw.evaluate(() => chrome.scripting.getRegisteredContentScripts())).length; i++) await sleep(100);
  const pg = await bc.newPage(); await pg.goto(SITE); await pg.click("#leer"); const schloss = pg.locator("button[title]"); await schloss.waitFor();
  const titel = await schloss.getAttribute("title"), beschr = await sw.evaluate(() => chrome.runtime.getManifest().description); await schloss.click();
  const f = await fenster(pg), text = await f.locator("#app").innerText();
  ok(titel === M.schloss.message && beschr === M.beschreibung.message && text.includes(reiter) && await f.getByRole("button", { name: knopf, exact: true }).count() === 1 && !/[äöüßÄÖÜ„]|Schlüssel| und | der /.test(text), `Erweiterung auf ${locale}: ${titel.slice(0, 24)} … | ${text.split("\n").slice(0, 7).join(" ")}`);
  await bc.close();
}
site.close(); srv.close();
console.log(fails ? `\n${fails} FEHLER` : "\nalle Web-/Erweiterungs-Prüfungen bestanden"); process.exit(fails ? 1 : 0);
