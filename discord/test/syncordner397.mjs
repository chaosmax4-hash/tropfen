// 3.9.7: Geräte-Sync über einen Ordner (OneDrive, Dropbox, USB-Stick …) in Web-App, Erweiterung und Discord – gegen die echte App (FolderTarget in Python)
import { createRequire } from "module"; import { execFileSync } from "child_process"; import fs from "fs"; import os from "os"; import path from "path";
import { serve, webserver } from "./serve.mjs"; import { nativOrdner, ordnerZiel, pfadOrdner } from "../src/syncordner.js";
const D = path.dirname(new URL(import.meta.url).pathname), OUT = fs.existsSync(`${D}/../out/web`) ? `${D}/../out` : `${D}/../..`;
const require = createRequire(import.meta.url), { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const py = jobs => { const r = JSON.parse(execFileSync("python3", [`${D}/py_sync.py`], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString()); for (const x of r) if (!x.ok) throw new Error(x.err); return r.map(x => x.r); };
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const tmp = n => fs.mkdtempSync(path.join(os.tmpdir(), n)), PW = "gemeinsames Sync-Passwort mit Treppe und Wolke", N = "tropfen-sync.trps";

// ---- der Ablageort selbst
const W = tmp("cloud"), o = pfadOrdner(fs, path, async () => W), wahl = await o.waehlen(), z = ordnerZiel(await o.zugriff(wahl));
ok(wahl.ordner === W && (await z.read()).length === 0, "leerer Ordner: noch kein Tresor");
await z.write(new Uint8Array([1, 2, 3])); fs.writeFileSync(path.join(W, "tropfen-sync (1).trps"), "kopie"); fs.writeFileSync(path.join(W, "Tropfen-Sync-PC.TRPS"), "zwei"); fs.writeFileSync(path.join(W, "brief.txt"), "nicht anfassen"); fs.writeFileSync(path.join(W, "tropfen-sync-riesig.trps"), Buffer.alloc((8 << 20) + 1));
const alle = await z.read(); ok(alle.length === 3 && fs.readdirSync(W).length === 5, "Konfliktkopien der Cloud-Programme werden mitgelesen, viel zu Großes nicht");
await z.write(new Uint8Array([4])); ok(fs.readdirSync(W).sort().join() === ["brief.txt", "tropfen-sync-riesig.trps", N].sort().join() && fs.readFileSync(path.join(W, N))[0] === 4, "nach dem Zusammenführen sind sie weg, alles andere bleibt");
const fehlt = await ordnerZiel(await o.zugriff({ ordner: path.join(W, "gibtsnicht") })).read().then(() => "", e => e.message); ok(/nicht erreichbar/.test(fehlt), "Ordner weg (Stick abgezogen): klarer Satz"); ok(/Wähle zuerst/.test(await o.zugriff({}).then(() => "", e => e.message)), "noch keiner gewählt: klarer Satz");
// Vencord: derselbe Weg über native.ts
const js = (() => { for (const m of ["esbuild", "/opt/npm-tools/node_modules/esbuild"]) try { return require(m); } catch { /* nächster Ort */ } })().transformSync(fs.readFileSync(`${D}/../vencord/tropfen/native.ts`, "utf8"), { loader: "ts", format: "cjs", target: "es2022" }).code, M = { exports: {} };
new Function("require", "module", "exports", js)(n => (n === "electron" ? { dialog: { showOpenDialog: async () => ({ canceled: false, filePaths: [W] }) }, BrowserWindow: { fromWebContents: () => null } } : require(n)), M, M.exports);
const E = { sender: null }, nativ = Object.fromEntries(Object.entries(M.exports).map(([k, f]) => [k, (...a) => f(E, ...a)])), vo = nativOrdner(nativ), vw = await vo.waehlen(), vz = ordnerZiel(await vo.zugriff(vw)); fs.writeFileSync(path.join(W, "tropfen-sync (2).trps"), "k");
ok(vw.ordner === W && (await vz.read()).length === 2 && (await vz.write(new Uint8Array([9])), fs.readFileSync(path.join(W, N))[0] === 9) && !fs.existsSync(path.join(W, "tropfen-sync (2).trps")), "Vencord: lesen, schreiben, Kopien wegräumen über das Hauptprogramm");
ok(await nativ.ordnerLesen(W, "brief.txt").then(() => 0, () => 1) && await nativ.ordnerLesen(W, "../tropfen-sync.trps").then(() => 0, () => 1) && await nativ.ordnerSchreiben(W, "tropfen-sync/../../x.trps", new Uint8Array(1)).then(() => 0, () => 1), "Vencord: an andere Dateien kommt Discord darüber nicht");

// ---- Web-App im Browser: der Ordner ist ein echter Griff (aus dem eigenen Bereich der Seite), denn eine Ordner-Auswahl lässt sich nicht fernsteuern
const PC = path.join(tmp("pc"), "schluesselbuende"), C = tmp("onedrive"); py([{ op: "save", dir: PC, bunde: [["Anna", "Anna-S1 Ä", "Kätzchen 2", "drei×Drei", "Wolke 7"], ["Bert", "B1x", "B2x", "B3x", ""]] }, { op: "ordnersync", dir: PC, ordner: C, pw: PW }]);
const srv = await webserver(path.join(OUT, "web")), browser = await chromium.launch(), ctx = await browser.newContext({ locale: "de-DE" }), page = await ctx.newPage(), errs = []; page.on("pageerror", e => errs.push(e.message)); page.on("dialog", d => d.accept());
await ctx.addInitScript(() => {
  window.showDirectoryPicker = async () => { if (window.ABBRUCH) throw new DOMException("", "AbortError"); return (await navigator.storage.getDirectory()).getDirectoryHandle("OneDrive", { create: true }); };
  const echt = FileSystemHandle.prototype.queryPermission; FileSystemHandle.prototype.queryPermission = function (d) { return localStorage.FRAGT && !window.GEFRAGT ? Promise.resolve("prompt") : echt ? echt.call(this, d) : Promise.resolve("granted"); };
  FileSystemHandle.prototype.requestPermission = async () => { window.GEFRAGT = navigator.userActivation.isActive ? 1 : 0; return window.GEFRAGT ? "granted" : "denied"; };
});
const basis = `http://127.0.0.1:${srv.address().port}/`, satz = re => page.waitForFunction(r => new RegExp(r).test(document.querySelector(".msg").textContent), re, { timeout: 60000 }), msg = () => page.locator(".msg").innerText();
const hinein = (n, b) => page.evaluate(async ([n, b]) => { const d = await (await navigator.storage.getDirectory()).getDirectoryHandle("OneDrive", { create: true }), w = await (await d.getFileHandle(n, { create: true })).createWritable(); await w.write(Uint8Array.from(atob(b), c => c.charCodeAt(0))); await w.close(); }, [n, b.toString("base64")]);
const heraus = () => page.evaluate(async () => { const d = await (await navigator.storage.getDirectory()).getDirectoryHandle("OneDrive"), aus = {}; for await (const [n, h] of d.entries()) aus[n] = btoa(String.fromCharCode(...new Uint8Array(await (await h.getFile()).arrayBuffer()))); return aus; });
await page.goto(basis + "#sync"); await page.waitForSelector("nav button"); await page.getByRole("button", { name: "Geräte-Sync", exact: true }).click();
ok(await page.locator("section select").first().inputValue() === "ordner" && await page.getByRole("button", { name: "Ordner wählen…" }).isVisible() && /noch keiner gewählt/.test(await page.locator("section").first().innerText()), "Geräte-Sync: „Ordner“ steht oben in der Liste");
await page.locator('input[placeholder^="auf allen"]').fill(PW); await page.getByRole("button", { name: "Jetzt abgleichen" }).click(); await satz("Wähle zuerst den Ordner"); ok(true, "ohne Ordner: sagt, was fehlt");
await hinein(N, fs.readFileSync(path.join(C, N))); await page.evaluate(() => { window.ABBRUCH = 1; }); await page.getByRole("button", { name: "Ordner wählen…" }).click(); await page.waitForTimeout(200); await page.evaluate(() => { window.ABBRUCH = 0; });
await page.getByRole("button", { name: "Ordner wählen…" }).click(); await page.waitForFunction(() => /OneDrive/.test(document.querySelector("section").innerText)); const haken = page.locator('section input[type=checkbox]'); await haken.nth(0).check(); await haken.nth(1).check();
await page.getByRole("button", { name: "Jetzt abgleichen" }).click(); await satz("Abgeglichen|Achtung"); ok(/Abgeglichen: 2 neu/.test(await msg()), "App → Ordner → Web-App: " + await msg());
// im Browser löschen → von selbst in den Ordner → App
await page.getByRole("button", { name: "Schlüssel", exact: true }).click(); await page.locator("li", { hasText: "Bert" }).getByRole("button", { name: "Löschen…" }).click(); await satz("gelöscht"); await page.waitForTimeout(6000);
const da = await heraus(); fs.writeFileSync(path.join(C, N), Buffer.from(da[N], "base64")); const [, l1] = py([{ op: "ordnersync", dir: PC, ordner: C, pw: PW }, { op: "list", dir: PC }]); ok(Object.keys(da).join() === N && l1.map(x => x[0]).join() === "Anna", "im Browser gelöscht → von selbst im Ordner → auch in der App weg");
// App legt Carla an, das Cloud-Programm macht eine Konfliktkopie daraus; nach dem Neuladen gleicht der Browser von selbst ab
py([{ op: "save", dir: PC, bunde: [["Carla", "C1x", "C2x", "C3x", ""]] }, { op: "ordnersync", dir: PC, ordner: C, pw: PW }]); await hinein("tropfen-sync-PC von Teng.trps", fs.readFileSync(path.join(C, N)));
await page.reload(); await page.waitForSelector("nav button"); await page.getByRole("button", { name: "Schlüssel", exact: true }).click(); await page.locator("li", { hasText: "Carla" }).waitFor({ timeout: 40000 });
await page.waitForTimeout(1500); ok(Object.keys(await heraus()).join() === N, "beim Start von selbst abgeglichen, auch die Konfliktkopie, und die ist danach weg");
// der Browser will nach dem Neustart noch einmal gefragt werden
await page.evaluate(() => { localStorage.FRAGT = 1; }); await page.reload(); await page.waitForSelector("nav button"); await satz("noch einmal gefragt"); await page.getByRole("button", { name: "Geräte-Sync", exact: true }).click(); await page.getByRole("button", { name: "Jetzt abgleichen" }).click(); await satz("Abgeglichen: 0 neu"); ok(true, "Erlaubnis abgelaufen: sagt Bescheid, ein Klick auf „Jetzt abgleichen“ genügt");
ok(await page.evaluate(() => new Promise(r => { const q = indexedDB.open("tropfen-griffe", 1); q.onsuccess = () => { const k = q.result.transaction("g").objectStore("g").getAllKeys(); k.onsuccess = () => r(k.result.length); }; })) === 1, "nur der Griff zum jetzigen Ordner bleibt gemerkt");
// Firefox und Safari: ohne Ordner-Auswahl
const p2 = await (await browser.newContext({ locale: "de-DE" })).newPage(); await p2.addInitScript(() => { delete window.showDirectoryPicker; }); await p2.goto(basis + "#sync"); await p2.waitForSelector("nav button"); await p2.getByRole("button", { name: "Geräte-Sync", exact: true }).click(); await p2.locator("section select").first().selectOption("ordner");
ok(/keinen Zugriff auf Ordner/.test(await p2.locator("section").first().innerText()), "Browser ohne Ordner-Zugriff: erklärt es und nennt den Ausweg");
ok(!errs.length, "keine Fehler im Browser " + errs.join(" | "));

// ---- BetterDiscord
const web = await serve(), dc = await browser.newPage(); dc.on("pageerror", e => errs.push(e.message));
await dc.goto(`http://127.0.0.1:${web.address().port}/`);
const abbild = {}; for (const n of fs.readdirSync(C)) abbild[n] = [...fs.readFileSync(path.join(C, n))];
await dc.evaluate(async ([ordner, dateien]) => {
  window.PLATTE = new Map(Object.entries(dateien).map(([n, b]) => [ordner + "/" + n, new Uint8Array(b)])); BdApi.UI = { ...(BdApi.UI || {}), openDialog: async o => ({ canceled: !(o.openDirectory && !o.openFile), filePaths: [ordner] }) };
  const fsx = { readdirSync: d => { if (d !== ordner) throw new Error("ENOENT"); return [...PLATTE.keys()].map(p => p.slice(d.length + 1)); }, readFileSync: p => { if (!PLATTE.has(p)) throw new Error("ENOENT"); return PLATTE.get(p); }, writeFileSync: (p, b) => { PLATTE.set(p, new Uint8Array(b)); }, renameSync: (a, b) => { PLATTE.set(b, PLATTE.get(a)); PLATTE.delete(a); }, unlinkSync: p => { PLATTE.delete(p); } };
  window.require = n => (n === "fs" ? fsx : { join: (...a) => a.join("/") }); const P = await loadBD(); window.plug = new P(); window.plug.start();
}, ["C:/OneDrive/Tropfen", abbild]);
await dc.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 }); await dc.evaluate(() => plug.t._openPanel(null, null, { name: "sync" }));
const feld = dc.locator(".trpf-bg"); await feld.getByRole("button", { name: "Ordner wählen…" }).click(); await dc.waitForFunction(() => /C:\/OneDrive\/Tropfen/.test(document.querySelector(".trpf-bg").innerText)); await feld.locator('input[placeholder^="auf allen"]').fill(PW); await feld.locator("input[type=checkbox]").nth(0).check();
await feld.getByRole("button", { name: "Jetzt abgleichen" }).click(); await dc.waitForFunction(() => /Abgeglichen:|Achtung/.test(document.querySelector(".trpf-bg").innerText), null, { timeout: 60000 }); const bt = (await feld.innerText()).match(/(Abgeglichen|Achtung)[^\n]*/)[0];
ok(/2 neu/.test(bt) && await dc.evaluate(() => plug.t._keyrings.map(k => k.name).join()) === "Anna,Carla", "BetterDiscord: Ordner wählen, abgleichen – " + bt);
ok(!errs.length, "keine Fehler in Discord " + errs.join(" | "));
await browser.close(); srv.close(); web.close(); console.log(fails ? `${fails} FEHLER` : "ALLE OK"); process.exit(fails ? 1 : 0);
