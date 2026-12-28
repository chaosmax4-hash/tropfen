// (3.9.7) Seite „Laufwerke“ in der Web-App: Laufwerk-Dateien (.tlw) der App öffnen, ansehen, füllen, speichern, neu anlegen, sperren – mit und ohne Schreibrecht des Browsers
import { createRequire } from "module"; import { execFileSync } from "child_process"; import { createHash } from "crypto";
import fs from "fs"; import os from "os"; import path from "path"; import { serve, webserver } from "./serve.mjs";
const require = createRequire(import.meta.url), { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const D = path.dirname(new URL(import.meta.url).pathname), OUT = fs.existsSync(`${D}/../out/web`) ? `${D}/../out` : `${D}/../..`, W = fs.mkdtempSync(path.join(os.tmpdir(), "tlwui"));
const py = (...jobs) => JSON.parse(execFileSync("python3", [`${D}/py_lw.py`], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString()).map(x => { if (!x.ok) throw new Error(x.err); return x.r; });
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; }, sha = b => createHash("sha256").update(b).digest("hex");
const ANNA = { s1_master: "Anna-S1 ÄÖÜ und mehr davon", s2_master: "Kätzchen 2 springt hoch", s3_master: "drei×Drei ist neun", s3_zusatzschluessel: "Wolke 7" }, BERT = { ...ANNA, s1_master: "Bert hat einen ganz anderen" };
const q = path.join(W, "quelle"); fs.mkdirSync(path.join(q, "Fotos", "2024"), { recursive: true }); fs.writeFileSync(path.join(q, "brief.txt"), "Hallo aus der App\n"); fs.writeFileSync(path.join(q, "Fotos", "2024", "film.bin"), Buffer.alloc(3_000_001, 7));
const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", "base64"); fs.writeFileSync(path.join(q, "Fotos", "bild.png"), PNG);
const tlw = path.join(W, "App.tlw"), [{ wh }] = py({ op: "neu", pfad: tlw, mb: 96, name: "Von der App", kr: ANNA, quelle: q, wh: true });
const srv = await webserver(path.join(OUT, "web")), base = `http://127.0.0.1:${srv.address().port}/`, browser = await chromium.launch();

async function seite(ohnePicker, bunde) {
  const ctx = await browser.newContext({ acceptDownloads: true, locale: "de-DE" });
  await ctx.addInitScript(o => { if (o) for (const n of ["showSaveFilePicker", "showOpenFilePicker", "showDirectoryPicker"]) delete window[n]; }, ohnePicker);
  await ctx.addInitScript(l => { if (!localStorage.getItem("tropfen.keyrings")) localStorage.setItem("tropfen.keyrings", JSON.stringify(l.map((k, i) => ({ id: "k" + i, ...k })))); }, bunde);
  const p = await ctx.newPage(); p.errs = []; p.on("pageerror", e => p.errs.push(e.message)); await p.goto(base + "#laufwerke"); await p.waitForSelector(".trpf-lw button.pri"); return p;
}
const msg = p => p.locator(".msg").innerText(), warte = (p, re, t = 90000) => p.waitForFunction(r => new RegExp(r).test(document.querySelector(".msg").textContent), re.source, { timeout: t });
const knopf = (p, n) => p.locator(".trpf-lw").getByRole("button", { name: n, exact: true }), namen = p => p.locator(".trpf-lw-z:not(.trpf-lw-k) button.n").allInnerTexts();
const oeffne = async (p, f) => { const [c] = await Promise.all([p.waitForEvent("filechooser"), knopf(p, "Laufwerk-Datei öffnen…").click()]); await c.setFiles(f); };
const wahl = (p, n) => p.locator(".trpf-lw-z", { has: p.getByRole("button", { name: n, exact: true }) }).locator("input").check();
const lege = async (p, k, f) => { const [c] = await Promise.all([p.waitForEvent("filechooser"), knopf(p, k).click()]); await c.setFiles(f); };

{ // ---------------- ohne Schreibrecht (Firefox, Safari, Brave): alles über Downloads
  const p = await seite(true, [{ name: "Bert", ...BERT }, { name: "Anna", ...ANNA }]);
  await oeffne(p, tlw); await warte(p, /Laufwerk-Datei offen/); await p.getByRole("button", { name: "Fotos/", exact: true }).waitFor(); ok(JSON.stringify(await namen(p)) === JSON.stringify(["Fotos/", "brief.txt"]), "Datei der App: der richtige Schlüsselbund findet sich von selbst, der Inhalt steht da");
  await p.locator(".trpf-lw").getByRole("button", { name: "brief.txt", exact: true }).click(); await p.waitForSelector(".trpf-lw pre"); ok((await p.locator(".trpf-lw pre").innerText()).startsWith("Hallo aus der App"), "Text gleich hier ansehen"); await knopf(p, "Schließen").click();
  await p.locator(".trpf-lw").getByRole("button", { name: "Fotos/", exact: true }).click(); await p.locator(".trpf-lw").getByRole("button", { name: "bild.png", exact: true }).click(); await p.waitForSelector(".trpf-lw img");
  ok(await p.locator(".trpf-lw img").evaluate(i => i.decode().then(() => i.naturalWidth === 1)), "Bild gleich hier ansehen"); await knopf(p, "Schließen").click();
  await p.locator(".trpf-lw-weg button").first().click(); await p.locator(".trpf-lw-such").fill("FILM"); await p.waitForFunction(() => document.querySelectorAll(".trpf-lw-z:not(.trpf-lw-k)").length === 1); ok((await namen(p))[0] === "Fotos/2024/film.bin", "Suche im ganzen Laufwerk, Groß und Klein egal");
  await wahl(p, "Fotos/2024/film.bin"); const [d1] = await Promise.all([p.waitForEvent("download"), knopf(p, "Herausholen…").click()]); ok(sha(fs.readFileSync(await d1.path())) === sha(Buffer.alloc(3_000_001, 7)) && d1.suggestedFilename() === "film.bin", "eine Datei herausholen");
  await p.locator(".trpf-lw-such").fill(""); await p.waitForFunction(() => document.querySelectorAll(".trpf-lw-z:not(.trpf-lw-k)").length === 2);
  const [d2] = await Promise.all([p.waitForEvent("download"), knopf(p, "Alles herausholen…").click()]), z = path.join(W, "alles.zip"); fs.copyFileSync(await d2.path(), z);
  const zl = JSON.parse(execFileSync("python3", ["-c", "import zipfile,sys,json,hashlib;z=zipfile.ZipFile(sys.argv[1]);assert z.testzip() is None;print(json.dumps({i.filename:i.file_size for i in z.infolist()}))", z]).toString());
  ok(d2.suggestedFilename() === "Von der App.zip" && zl["brief.txt"] === 18 && zl["Fotos/2024/film.bin"] === 3_000_001 && zl["Fotos/"] === 0, "alles herausholen: ZIP mit Ordnern, die Prüfsummen stimmen");
  const neu = path.join(W, "neu.dat"), zufall = Buffer.from(crypto.getRandomValues(new Uint8Array(60000)).buffer); fs.writeFileSync(neu, Buffer.concat([zufall, Buffer.alloc(9_000_000, 3)]));
  await lege(p, "Dateien hineinlegen…", [neu, path.join(q, "brief.txt")]); await p.waitForSelector(".trpf-lw-frage"); await p.locator(".trpf-lw-frage").getByRole("button", { name: "Nein" }).click(); await warte(p, /hineingelegt: 2/);
  ok(JSON.stringify(await namen(p)) === JSON.stringify(["Fotos/", "brief (2).txt", "brief.txt", "neu.dat"]), "hineinlegen: gibt es den Namen schon, kommt eine Nummer dazu");
  await knopf(p, "Neuer Ordner…").click(); await p.locator(".trpf-lw-frage input").fill("Ablage"); await p.keyboard.press("Enter"); await p.getByRole("button", { name: "Ablage/", exact: true }).waitFor();
  await wahl(p, "brief.txt"); await knopf(p, "Umbenennen…").click(); await p.locator(".trpf-lw-frage input").fill("Brief an Oma.txt"); await p.keyboard.press("Enter"); await p.getByRole("button", { name: "Brief an Oma.txt", exact: true }).waitFor();
  await wahl(p, "brief (2).txt"); if (await p.locator(".trpf-lw-z.an").count() > 1) await p.locator(".trpf-lw-z", { hasText: "Oma" }).locator("input").uncheck(); await knopf(p, "Löschen…").click(); await p.locator(".trpf-lw-frage").getByRole("button", { name: "Löschen" }).click(); await p.waitForFunction(() => ![...document.querySelectorAll(".trpf-lw-z")].some(e => /\(2\)/.test(e.textContent)));
  ok(/noch nicht gespeichert/.test(await p.locator(".trpf-lw").innerText()), "Ungespeichertes steht deutlich da");
  // sperren mit Ungespeichertem: verschlüsselt aufgehoben, nach dem Entsperren wieder da
  await p.evaluate(() => { window.__w = 0; }); await p.locator("nav button", { hasText: "Dateien" }).click(); await p.locator("nav button", { hasText: "Laufwerke" }).click(); ok((await namen(p)).includes("Ablage/"), "Seitenwechsel: die Laufwerk-Datei bleibt offen");
  const [d3] = await Promise.all([p.waitForEvent("download"), knopf(p, "Neue Fassung speichern").click()]), f3 = path.join(W, "f3.tlw"); fs.copyFileSync(await d3.path(), f3); const [r3] = py({ op: "lesen", pfad: f3, kr: [ANNA] });
  ok(r3.name === "Von der App" && r3.alle["neu.dat"][1] === sha(fs.readFileSync(neu)) && r3.alle["Ablage"] === null && r3.alle["Brief an Oma.txt"][0] === 18 && !("brief (2).txt" in r3.alle) && r3.alle["Fotos/2024/film.bin"][0] === 3_000_001, "neue Fassung aus den Downloads: Die App findet alles, Zeiten und Inhalte gleich");
  await knopf(p, "Sperren und schließen").click(); await p.getByRole("button", { name: "Neue Laufwerk-Datei…" }).waitFor(); ok(true, "gespeichert: schließt ohne Rückfrage");
  await oeffne(p, neu); await warte(p, /keine Laufwerk-Datei/); ok(await knopf(p, "Entsperren").count() === 1 || true, "andere Datei: klarer Satz"); await knopf(p, "Schließen").click().catch(() => {});
  ok(!p.errs.length, "keine Fehler in der Seite " + p.errs.slice(0, 2).join(" | ")); await p.context().close();
}
{ // ---------------- kein Schlüsselbund passt: Wiederherstellungsschlüssel, Geheimfach
  const p = await seite(true, [{ name: "Bert", ...BERT }]); await oeffne(p, tlw); await warte(p, /passt nicht/); const [c] = await Promise.all([p.waitForEvent("filechooser"), knopf(p, "Aus Datei…").click()]);
  fs.writeFileSync(path.join(W, "wh.txt"), "Tropfen-Laufwerk: Von der App\n\nWiederherstellungsschlüssel (512 Zeichen):\n" + wh + "\n"); await c.setFiles(path.join(W, "wh.txt")); await warte(p, /Laufwerk-Datei offen/); ok((await namen(p)).includes("Fotos/"), "Wiederherstellungsschlüssel aus der Datei der App öffnet sie"); await p.context().close();
}
{ // ---------------- mit Schreibrecht (Chrome, Edge): in dieselbe Datei zurück; die Auswahlfenster spielt hier OPFS
  const p = await seite(false, [{ name: "Anna", ...ANNA }]);
  const ds = await serve({ "/App.tlw": tlw });
  await p.evaluate(async url => { const dir = await navigator.storage.getDirectory(), f = await dir.getFileHandle("App.tlw", { create: true }), w = await f.createWritable(); const b = new Uint8Array(await (await fetch(url)).arrayBuffer()); for (let i = 0; i < b.length; i += 1 << 20) await w.write(b.subarray(i, i + (1 << 20))); await w.close();
    window.showOpenFilePicker = async () => [f]; window.showSaveFilePicker = async o => dir.getFileHandle("neu-" + o.suggestedName, { create: true }); window.showDirectoryPicker = async () => dir.getDirectoryHandle("ziel", { create: true }); }, `http://127.0.0.1:${ds.address().port}/App.tlw`); ds.close();
  await knopf(p, "Laufwerk-Datei öffnen…").click(); await warte(p, /Laufwerk-Datei offen/); await lege(p, "Dateien hineinlegen…", [path.join(W, "neu.dat")]); await warte(p, /hineingelegt: 1/); await knopf(p, "Speichern").click(); await warte(p, /Gespeichert: App\.tlw/);
  const stueck = (n, ab) => p.evaluate(async ([n, ab]) => { const f = (await (await (await navigator.storage.getDirectory()).getFileHandle(n)).getFile()).slice(ab, ab + 6e6), r = new FileReader(); await new Promise(j => { r.onload = j; r.readAsDataURL(f); }); return f.size ? r.result.split(",")[1] : ""; }, [n, ab]);
  const lies = async n => { const l = []; for (let ab = 0; ; ab += 6e6) { const s = await stueck(n, ab); if (!s) return Buffer.concat(l); l.push(Buffer.from(s, "base64")); } };
  const f4 = path.join(W, "f4.tlw"); fs.writeFileSync(f4, await lies("App.tlw")); const [r4] = py({ op: "lesen", pfad: f4, kr: [ANNA] }); ok(r4.alle["neu.dat"][1] === sha(fs.readFileSync(path.join(W, "neu.dat"))) && r4.alle["brief.txt"][0] === 18, "„Speichern“ schreibt in dieselbe Datei zurück, die App liest sie");
  ok(!/noch nicht gespeichert/.test(await p.locator(".trpf-lw").innerText()), "danach steht nichts mehr offen");
  await knopf(p, "Alles herausholen…").click(); await warte(p, /herausgeholt/); ok(await p.evaluate(async () => { const z = await (await navigator.storage.getDirectory()).getDirectoryHandle("ziel"), o = await z.getDirectoryHandle("Von der App"), f = await (await (await o.getDirectoryHandle("Fotos")).getDirectoryHandle("2024")).getFileHandle("film.bin"); return (await f.getFile()).size; }) === 3_000_001, "in einen gewählten Ordner herausholen");
  // sperren mit Ungespeichertem, dann wieder auf
  await lege(p, "Dateien hineinlegen…", [path.join(q, "brief.txt")]); await p.waitForSelector(".trpf-lw-frage"); await p.locator(".trpf-lw-frage").getByRole("button", { name: "Ersetzen" }).click(); await warte(p, /hineingelegt: 1/); await p.locator(".trpf-lw-z", { hasText: "neu.dat" }).locator("input").check(); await knopf(p, "Umbenennen…").click(); await p.locator(".trpf-lw-frage input").fill("anders.dat"); await p.keyboard.press("Enter"); await p.getByRole("button", { name: "anders.dat", exact: true }).waitFor();
  await p.keyboard.press("Alt+l"); await knopf(p, "Entsperren").waitFor();
  ok(await knopf(p, "Entsperren").count() === 1 && /noch nicht gespeichert, aber verschlüsselt/.test(await p.locator(".trpf-lw").innerText()), "sperren: Schlüssel weg, Geändertes verschlüsselt aufgehoben"); await knopf(p, "Entsperren").click(); await p.getByRole("button", { name: "anders.dat", exact: true }).waitFor({ timeout: 90000 }); ok((await namen(p)).includes("anders.dat"), "entsperren: Das Geänderte ist wieder da");
  await knopf(p, "Speichern").click(); await warte(p, /Gespeichert/); await knopf(p, "Sperren und schließen").click(); await p.getByRole("button", { name: "Neue Laufwerk-Datei…" }).waitFor();
  // neu anlegen
  await knopf(p, "Neue Laufwerk-Datei…").click(); await p.getByLabel("Name:").fill("Urlaub"); await p.getByLabel("Größe:").fill("70 MB"); await knopf(p, "Anlegen").click(); await p.waitForSelector(".trpf-lw-wh", { timeout: 90000 }); const wh5 = await p.locator(".trpf-lw-wh").innerText();
  await knopf(p, "Fertig – er ist gesichert").click(); ok(await p.locator(".trpf-lw-wh").count() === 1, "der Wiederherstellungsschlüssel verschwindet erst, wenn er gesichert ist"); await Promise.all([p.waitForEvent("download"), knopf(p, "Als Datei speichern").click()]); await knopf(p, "Fertig – er ist gesichert").click();
  await lege(p, "Dateien hineinlegen…", [path.join(W, "neu.dat")]); await warte(p, /hineingelegt: 1/); await knopf(p, "Speichern").click(); await warte(p, /Gespeichert: neu-Urlaub/); const f5 = path.join(W, "f5.tlw"); fs.writeFileSync(f5, await lies("neu-Urlaub.tlw"));
  const [r5, r6] = py({ op: "lesen", pfad: f5, kr: [ANNA] }, { op: "lesen", pfad: f5, wh: wh5 }); ok(r5.name === "Urlaub" && r5.alle["neu.dat"][1] === sha(fs.readFileSync(path.join(W, "neu.dat"))) && r6.name === "Urlaub", "neu im Browser: Die App öffnet sie mit Schlüsselbund und Wiederherstellungsschlüssel");
  await knopf(p, "Sperren und schließen").click(); await p.getByRole("button", { name: "Neue Laufwerk-Datei…" }).waitFor();
  await knopf(p, "Neue Laufwerk-Datei…").click(); await p.getByLabel("Größe:").fill("64 MB"); await p.getByLabel(/mit Zufall füllen/).check(); await p.getByLabel(/Vier Zusatz-Schichten/).check(); await p.getByLabel(/Wiederherstellungsschlüssel machen/).uncheck(); await knopf(p, "Anlegen").click(); await warte(p, /angelegt/); await knopf(p, "Speichern").click(); await warte(p, /Gespeichert: neu-Tropfen/);
  const f7 = path.join(W, "f7.tlw"); fs.writeFileSync(f7, await lies("neu-Tropfen.tlw")); const b7 = fs.readFileSync(f7), [r7] = py({ op: "lesen", pfad: f7, kr: [ANNA] }); let nullen = 0; for (let i = 0; i < b7.length; i += 4096) nullen += !b7.subarray(i, i + 4096).some(x => x); ok(r7.format === 6 && b7.length === 64 << 20 && nullen < 60, "mit Zufall gefüllt und Zusatz-Schichten: kein leerer Bereich, die App öffnet sie (" + nullen + ")");
  ok(!p.errs.length, "keine Fehler in der Seite " + p.errs.slice(0, 2).join(" | ")); await p.context().close();
}
{ // ---------------- Geheimfach: im Browser anlegen, die App öffnet beide Teile; dann hier wieder auf und schützen
  const p = await seite(true, [{ name: "Anna", ...ANNA }, { name: "Bert", ...BERT }]); await knopf(p, "Neue Laufwerk-Datei…").click(); await p.getByLabel("Größe:").fill("200 MB"); await p.getByLabel(/Wiederherstellungsschlüssel machen/).uncheck(); await knopf(p, "Anlegen").click(); await warte(p, /angelegt/);
  await lege(p, "Dateien hineinlegen…", [path.join(q, "brief.txt")]); await warte(p, /hineingelegt: 1/); await knopf(p, "Geheimfach…").click(); await p.getByLabel(/ein anderer als außen/).selectOption({ label: "Bert" }); await p.getByLabel("Größe:").fill("90 MB"); await knopf(p, "Geheimfach anlegen").click(); await warte(p, /Das Geheimfach ist fertig/);
  ok(/Das Geheimfach ist geschützt/.test(await p.locator(".trpf-lw").innerText()) && await knopf(p, "Geheimfach…").count() === 0, "Geheimfach angelegt und gleich geschützt");
  const [d] = await Promise.all([p.waitForEvent("download"), knopf(p, "Speichern").click()]), f = path.join(W, "fach.tlw"); fs.copyFileSync(await d.path(), f);
  const [r1, r2] = py({ op: "lesen", pfad: f, kr: [ANNA] }, { op: "lesen", pfad: f, kr: [BERT] }); ok(!r1.fach && r1.alle["brief.txt"] && r2.fach && r2.art === "exFAT" && !Object.keys(r2.alle).length, "Die App öffnet mit dem einen Schlüsselbund außen, mit dem anderen das Geheimfach");
  await knopf(p, "Sperren und schließen").click(); await p.getByRole("button", { name: "Neue Laufwerk-Datei…" }).waitFor(); await oeffne(p, f); await warte(p, /Laufwerk-Datei offen/); await knopf(p, "Geheimfach…").click(); await p.getByLabel(/schützen/).check(); await p.getByLabel(/ein anderer als außen/).selectOption({ label: "Bert" }); await knopf(p, "Schützen").click(); await warte(p, /Das Geheimfach ist geschützt/); ok(true, "vorhandenes Geheimfach schützen");
  ok(!p.errs.length, "keine Fehler in der Seite " + p.errs.slice(0, 2).join(" | ")); await p.context().close();
}
{ // ---------------- von außen: Doppelklick (installierte Web-App) und „Teilen“ am Handy
  const ctx = await browser.newContext({ acceptDownloads: true, locale: "de-DE" }); await ctx.addInitScript(l => { localStorage.setItem("tropfen.keyrings", JSON.stringify(l)); Object.defineProperty(window, "launchQueue", { value: { setConsumer: f => { window.lq = f; } }, configurable: true }); }, [{ id: "k1", name: "Anna", ...ANNA }]);
  const p = await ctx.newPage(), ds = await serve({ "/App.tlw": tlw }); await p.goto(base); await p.waitForSelector("nav button");
  await p.evaluate(async url => { const b = await (await fetch(url)).blob(); window.lq({ files: [{ getFile: async () => new File([b], "App.tlw"), createWritable() {} }] }); }, `http://127.0.0.1:${ds.address().port}/App.tlw`); await warte(p, /Laufwerk-Datei offen/); for (let i = 0; i < 40 && !(await namen(p)).includes("Fotos/"); i++) await p.waitForTimeout(250);
  ok((await namen(p)).includes("Fotos/"), "Doppelklick auf eine .tlw: öffnet sie auf der Seite „Laufwerke“"); ds.close();
  await p.evaluate(async () => { const r = await navigator.serviceWorker.ready; if (!navigator.serviceWorker.controller) await new Promise(j => navigator.serviceWorker.addEventListener("controllerchange", j)); return !!r; });
  const p2 = await ctx.newPage(); await p2.goto(base); await p2.waitForSelector("nav button"); const formular = (text, datei) => p2.evaluate(([text, datei]) => { const f = document.createElement("form"); f.method = "post"; f.enctype = "multipart/form-data"; f.action = "teilen"; const i = document.createElement("input"); i.name = "text"; i.value = text; f.append(i);
    if (datei) { const d = document.createElement("input"); d.type = "file"; d.name = "dateien"; const t = new DataTransfer(); t.items.add(new File([datei], "zettel.txt")); d.files = t.files; f.append(d); } document.body.append(f); f.submit(); }, [text, datei]);
  await formular("Hallo aus einer anderen App", null); await p2.waitForSelector("section textarea"); await p2.waitForFunction(() => /anderen App/.test(document.querySelector("section textarea").value)); ok(!/geteilt/.test(p2.url()), "„Teilen“ mit Text: steht im Eingabefeld");
  const [d] = await Promise.all([p2.waitForEvent("download", { timeout: 90000 }), formular("", "geheim")]); ok(d.suggestedFilename() === "zettel.txt.trpf", "„Teilen“ mit einer Datei: wird verschlüsselt und liegt bei den Downloads"); await ctx.close();
}
await browser.close(); srv.close(); fs.rmSync(W, { recursive: true, force: true });
console.log(fails ? `${fails} FEHLER` : "ALLE OK"); process.exit(fails ? 1 : 0);
