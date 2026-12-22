// Oberflächen-Test in Chromium mit einer Discord-Attrappe: BetterDiscord-Plugin + Vencord-Modul (generischer Patch).
import { createRequire } from "module"; import { execFileSync } from "child_process"; import zlib from "zlib";
import { serve } from "./serve.mjs";
const TMPD = (await import("fs")).mkdtempSync((await import("os")).tmpdir() + "/tropfen-test-");
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const py = jobs => JSON.parse(execFileSync("python3", [new URL("./pyref.py", import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString());
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const ANNA = { s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7" };
// kleines PNG
function png() {
  const crc = b => { let c, t = []; for (let n = 0; n < 256; n++) { c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } let x = 0xffffffff; for (const v of b) x = t[(x ^ v) & 255] ^ (x >>> 8); return (x ^ 0xffffffff) >>> 0; };
  const chunk = (ty, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(ty), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(8, 0); ihdr.writeUInt32BE(8, 4); ihdr[8] = 8; ihdr[9] = 2;
  const raw = Buffer.alloc(8 * (1 + 24)); for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) { raw[y * 25 + 1 + x * 3] = 200; raw[y * 25 + 2 + x * 3] = 30 * y; }
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", zlib.deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}
const PNG = png();
const LOCK = ".trpf-btn:not(.trpf-livebtn)";
const fx = py([{ op: "enc", until: 3, text: "Geheime Nachricht von Anna 🌧", kr: ANNA }, { op: "enc", until: 2, text: "Zweite (S2) von Anna", kr: ANNA },
  { op: "fenc", name: "bild.png", stage: 3, data: PNG.toString("base64"), kr: ANNA }, { op: "mkbundle", name: "Anna", kr: ANNA }]);
ok(fx.every(x => x.ok), "Python-Vorlagen erzeugt (S3-/S2-Text, .trpf-Bild, Schlüsselbund „Anna“)");
const srv = await serve({ "/att/bild.png.trpf": Buffer.from(fx[2].r, "base64") });
const base = `http://127.0.0.1:${srv.address().port}`;
const browser = await chromium.launch();
const page = await browser.newPage();
const errs = []; page.on("pageerror", e => errs.push(e.message)); page.on("console", m => { if (m.type() === "error") errs.push(m.text()); });
page.on("dialog", d => d.accept());
await page.goto(base + "/");
await page.evaluate(async () => { const P = await loadBD(); window.plug = new P(); window.plug.start(); });
await page.waitForSelector(LOCK, { timeout: 20000 });
await page.waitForFunction(() => plug.t._engine.mode, null, { timeout: 20000 });
ok(await page.evaluate(() => plug.t._engine.mode) === "worker", "Rechenwerk läuft im eigenen Thread (Web Worker)");
ok(await page.locator(LOCK).count() === 1 && await page.locator(".buttons__x1 > .trpf-btn").count() === 2, "Schloss-Knopf (und Live-Link) sitzen in der Chat-Leiste");
// unverschlüsselt bei AUS
await page.evaluate(() => MessageActions.sendMessage("111", { content: "klartext aus" }));
ok(await page.evaluate(() => LOG.sent.at(-1).content) === "klartext aus", "Schloss aus: Nachricht geht normal raus");
// AN
await page.click(LOCK);
ok(await page.locator(".trpf-toast").innerText().then(t => t.includes("öffentlich")), "Schloss an ohne eigenen Bund: Warnung „Standard-Schlüssel öffentlich“");
await page.evaluate(() => MessageActions.sendMessage("111", { content: "Hallo Welt – verschlüsselt \u{1F512}", tts: false }, undefined, { messageReference: { message_id: "1" } }));
await page.waitForFunction(() => LOG.sent.length === 2, null, { timeout: 30000 });
const c1 = await page.evaluate(() => LOG.sent[1].content);
ok(/^[qwertzuiopasdfghjklyxcvbnm234567]+$/.test(c1) && c1.length === 679 + 0 || /^[a-z2-7]+$/.test(c1), `Schloss an: gesendet wird nur der Geheimtext (${c1.length} Zeichen)`);
const pyd = py([{ op: "dec", until: 3, code: c1, kr: { s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55" } }]);
ok(pyd[0].ok && pyd[0].r === "Hallo Welt – verschlüsselt \u{1F512}", "Tropfen-App (Python) entschlüsselt die gesendete Nachricht");
await page.waitForFunction(() => [...document.querySelectorAll(".trpf-box")].some(b => b.innerText.includes("Hallo Welt – verschlüsselt")), null, { timeout: 15000 });
ok(true, "Eigene Nachricht wird sofort lesbar angezeigt");
// Nachricht von Anna (S3, eigener Bund) -> erst kein Schlüssel
const midA = await page.evaluate(t => addMsg("111", t), fx[0].r);
await page.waitForFunction(m => document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("kein passender"), midA, { timeout: 30000 });
ok(true, "Fremde S3-Nachricht ohne passenden Bund: „kein passender Schlüsselbund“ + Knöpfe");
// Bund „Anna“ per Einfügen (JSON) übernehmen
await page.click(LOCK, { button: "right" });
await page.getByText("Einfügen (JSON-Text oder QR-Link) …").click();
await page.locator(".trpf-bg").last().locator("textarea").fill(fx[3].r);
await page.getByText("Übernehmen", { exact: true }).click();
await page.waitForFunction(() => document.querySelector(".trpf-toast")?.innerText.includes("übernommen"), null, { timeout: 10000 });
ok(await page.locator(".trpf-row .n", { hasText: "Anna" }).count() === 1, "Schlüsselbund „Anna“ (aus der Tropfen-App) übernommen, mit Fingerabdruck in der Liste");
await page.keyboard.press("Escape");
// Nach dem Import leert das Plugin den Zwischenspeicher und entschlüsselt von selbst neu – „Nochmal“ ist dafür nicht
// nötig (ein Klick darauf ginge ins Leere: die Box zeigt sofort „entschlüssele …“ und hat den Knopf nicht mehr)
await page.waitForFunction(m => document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("Geheime Nachricht von Anna 🌧"), midA, { timeout: 40000 });
ok(await page.locator(`.trpf-box[data-mid="${midA}"]`).innerText().then(t => t.includes("S3 · Anna")), "Nach dem Import: Annas S3-Nachricht von selbst entschlüsselt („S3 · Anna“)");
ok(await page.locator(`#message-content-${midA}[data-trpf-hide]`).count() === 1, "Geheimtext darunter klein gemacht");
ok(await page.evaluate(() => JSON.stringify(BdApi.Data.load("Tropfen", "channels"))).then(s => s.includes('"kr":"k')), "Kanal merkt sich den passenden Bund automatisch");
const midB = await page.evaluate(t => addMsg("111", t), fx[1].r);
await page.waitForFunction(m => document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("Zweite (S2) von Anna"), midB, { timeout: 20000 });
ok(true, "S2-Nachricht von Anna automatisch entschlüsselt");
// Lange Nachricht, Stufe 2 -> Teile
await page.evaluate(() => { const s = BdApi.Data.load("Tropfen", "settings") || {}; });
await page.click(LOCK, { button: "right" });
await page.locator(".trpf-bg select").nth(2).selectOption("2");
await page.keyboard.press("Escape");
const long = ("Ein sehr langer Satz über Tropfen, Funk und Discord. ").repeat(60);
const n0 = await page.evaluate(() => LOG.sent.length);
await page.evaluate(t => MessageActions.sendMessage("111", { content: t }, undefined, { messageReference: { message_id: "9" } }), long);
await page.waitForFunction(n => LOG.sent.length > n + 1 && !plug.t._engine.busy, n0, { timeout: 60000 });
const parts = await page.evaluate(n => LOG.sent.slice(n), n0);
const dec = py(parts.map(p => ({ op: "dec", until: 2, code: p.content, kr: ANNA })));
ok(parts.length >= 2 && parts.every(p => p.content.length <= 2000) && dec.every(d => d.ok) && dec.map(d => d.r).join("") === long,
  `Lange Nachricht (${long.length} Zeichen, S2): ${parts.length} Teile ≤ 2000, Tropfen-App setzt sie exakt zusammen`);
ok(parts[0].opts && parts[0].opts.messageReference && parts.slice(1).every(p => !p.opts || !p.opts.messageReference), "Antwort-Bezug nur beim ersten Teil");
// Datei-Anhang (.trpf von der Tropfen-App)
const midF = await page.evaluate(u => addMsg("111", "", "u2", [{ filename: "bild.png.trpf", url: u, size: 1 }]), base + "/att/bild.png.trpf");
ok(await page.evaluate(m => !document.getElementById("message-content-" + m), midF), "(Attrappe: Nachricht nur mit Anhang, ohne Textfeld – wie in Discord)");
await page.locator(`.trpf-box[data-mid="${midF}"] button`, { hasText: "Entschlüsseln: bild.png.trpf" }).click({ timeout: 10000 });
await page.waitForSelector(`.trpf-box[data-mid="${midF}"] img`, { timeout: 40000 });
const nat = await page.locator(`.trpf-box[data-mid="${midF}"] img`).evaluate(i => new Promise(r => i.complete ? r(i.naturalWidth) : (i.onload = () => r(i.naturalWidth))));
ok(nat === 8, "Anhang bild.png.trpf (Tropfen-App, S3): entschlüsselt, Bild-Vorschau + Speichern-Knopf");
// Datei verschlüsseln & senden
await page.click(LOCK, { button: "right" });
const [fc] = await Promise.all([page.waitForEvent("filechooser"), page.getByText("Datei verschlüsseln & senden …").click()]);
await fc.setFiles({ name: "notiz.txt", mimeType: "text/plain", buffer: Buffer.from("Datei aus Discord äöü\n".repeat(50)) });
await page.waitForFunction(() => LOG.uploads.length === 1, null, { timeout: 60000 });
const up = await page.evaluate(() => LOG.uploads[0]);
const fd = py([{ op: "fdec", data: up.b64, kr: ANNA }]);
ok(up.name === "notiz.txt.trpf" && fd[0].ok && Buffer.from(fd[0].r.data, "base64").toString() === "Datei aus Discord äöü\n".repeat(50) && fd[0].r.name === "notiz.txt",
  "Datei verschlüsseln & senden: notiz.txt.trpf liegt im Upload, Tropfen-App entschlüsselt sie (Name + Inhalt)");
// Bearbeiten
await page.evaluate(() => MessageActions.editMessage("111", "1", { content: "neu" }));
await page.waitForFunction(() => LOG.edits.length === 1, null, { timeout: 30000 });
const ed = await page.evaluate(() => LOG.edits[0]);
ok(py([{ op: "dec", until: 2, code: ed, kr: ANNA }])[0].r === "neu", "Bearbeiten bei Schloss an: neuer Text wird auch verschlüsselt");
// Sicherheitsnetz: eigene Klartext-Nachricht trotz Schloss an
await page.waitForTimeout(1100);
const midP = await page.evaluate(() => addMsg("111", "das ging am Plugin vorbei", "u1"));
await page.waitForFunction(m => document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("UNVERSCHLÜSSELT"), midP, { timeout: 15000 });
ok(true, "Sicherheitsnetz: eigene Klartext-Nachricht trotz Schloss an wird rot markiert");
// Neuer Bund im Editor, Export
await page.click(LOCK, { button: "right" });
await page.getByText("+ Neuer Schlüsselbund").click();
const ed2 = page.locator(".trpf-bg").last();
await page.waitForTimeout(100);
await page.keyboard.type("Bert");   // echtes Tippen (Fokus steht im Namensfeld)
ok(await ed2.locator("input[type=text]").first().inputValue() === "Bert", "Tippen im Schlüsselbund-Editor kommt im Namensfeld an");
await ed2.getByText("Alles zufällig erzeugen").click();
await ed2.getByText("Speichern", { exact: true }).click();
await page.waitForFunction(() => [...document.querySelectorAll(".trpf-row .n")].some(n => n.textContent === "Bert"), null, { timeout: 10000 });
const [dl] = await Promise.all([page.waitForEvent("download"), page.locator(".trpf-row", { hasText: "Bert" }).getByText("Exportieren").click()]);
const bj = require("fs").readFileSync(await dl.path(), "utf8");
const pb = py([{ op: "bundle", json: bj }]);
ok(dl.suggestedFilename() === "Bert.json" && pb[0].ok && pb[0].r.warn === null, "Neuer Bund „Bert“ (zufällige Master), Export als Bert.json – Tropfen-App liest ihn ohne Warnung");
await page.keyboard.press("Escape");
// Leerlauf: keine Dauerschleife durch eigene DOM-Änderungen
const sc0 = await page.evaluate(() => plug.t._stats.scans); await page.waitForTimeout(2000);
const sc1 = await page.evaluate(() => plug.t._stats.scans);
ok(sc1 - sc0 <= 2, `Leerlauf: keine Dauerschleife (${sc1 - sc0} Durchläufe in 2 s)`);
// Ersatz-Knopf, wenn Discord die Leiste umbaut
await page.evaluate(() => { document.querySelector(".buttons__x1").className = "neu_x"; document.querySelectorAll(".trpf-btn").forEach(b => b.remove()); });
await page.waitForSelector(".trpf-float", { timeout: 5000 });
ok(true, "Leiste nicht gefunden: schwebender Schloss-Knopf als Ersatz");
await page.evaluate(() => { document.querySelector(".trpf-float").remove(); document.querySelector(".neu_x").className = "buttons__x1"; });
await page.waitForSelector(".buttons__x1 > .trpf-btn", { timeout: 5000 });
// Plugin-Einstellungen in einem Discord-Dialog mit Fokusfalle (so verhalten sich BetterDiscord/Vencord-Einstellungen)
await page.evaluate(() => {
  const dlg = document.createElement("div"); dlg.id = "fakesettings"; dlg.style.cssText = "position:fixed;inset:40px;overflow:auto;background:#313338;z-index:5000";
  const own = document.createElement("input"); own.id = "trapinput"; dlg.append(own, plug.getSettingsPanel()); document.body.append(dlg);
  window.__trap = e => { if (!dlg.contains(e.target)) own.focus(); };
  document.addEventListener("focusin", window.__trap);            // wie react-focus-lock: Fokus außerhalb -> zurückholen
});
await page.locator("#fakesettings").getByText("+ Neuer Schlüsselbund").click();
await page.waitForTimeout(100);
await page.keyboard.type("Clara");
await page.locator("#fakesettings input[type=text]").nth(1).click(); await page.keyboard.type("S1-geheim");
await page.locator("#fakesettings input[type=text]").nth(2).click(); await page.keyboard.type("S2-geheim");
await page.locator("#fakesettings input[type=text]").nth(3).click(); await page.keyboard.type("S3-geheim");
ok(await page.locator("#fakesettings input[type=text]").first().inputValue() === "Clara" && await page.locator("#fakesettings input[type=text]").nth(3).inputValue() === "S3-geheim",
  "Plugin-Einstellungen mit Fokusfalle: Name und Passwörter lassen sich eintippen (Editor im selben Dialog)");
await page.locator("#fakesettings").getByText("Speichern", { exact: true }).click();
await page.waitForFunction(() => [...document.querySelectorAll("#fakesettings .trpf-row .n")].some(n => n.textContent === "Clara"), null, { timeout: 10000 });
ok(true, "Schlüsselbund „Clara“ in den Plugin-Einstellungen angelegt");
// Datei entschlüsseln (lokale .trpf) im Einstellungs-Dialog
await page.locator("#fakesettings").getByText("Datei entschlüsseln / verschlüsseln …").click();
const [fc2] = await Promise.all([page.waitForEvent("filechooser"), page.locator("#fakesettings").getByText(".trpf-Datei wählen & entschlüsseln …").click()]);
await fc2.setFiles({ name: "bild.png.trpf", mimeType: "application/octet-stream", buffer: Buffer.from(fx[2].r, "base64") });
await page.waitForSelector("#fakesettings .trpf-box img", { timeout: 40000 });
const [dl2] = await Promise.all([page.waitForEvent("download"), page.locator("#fakesettings").getByText("Speichern: bild.png").click()]);
ok(require("fs").readFileSync(await dl2.path()).equals(PNG), "Datei entschlüsseln (Datei vom PC): Vorschau + Speichern liefert exakt das Original-PNG");
// Text ver-/entschlüsseln
await page.locator("#fakesettings").getByText("← Zurück").click();
await page.locator("#fakesettings").getByText("Text ver-/entschlüsseln …").click();
await page.locator("#fakesettings textarea").first().click();
await page.keyboard.type("Grüße per Hand");
// Bund „Anna“ in der ersten Auswahlliste wählen (über den Wert – robust gegen Leerzeichen/Emojis im Text)
await page.waitForFunction(() => [...document.querySelector("#fakesettings select").options].some(o => o.textContent.includes("Anna")), null, { timeout: 30000 });
const annaVal = await page.evaluate(() => [...document.querySelector("#fakesettings select").options].find(o => o.textContent.includes("Anna")).value);
await page.locator("#fakesettings select").first().selectOption(annaVal);
await page.locator("#fakesettings").getByRole("button", { name: "Verschlüsseln", exact: true }).click();
await page.waitForFunction(() => document.querySelectorAll("#fakesettings textarea")[1].value.length > 100, null, { timeout: 30000 });
const handEnc = await page.locator("#fakesettings textarea").nth(1).inputValue();
ok(py([{ op: "dec", until: 2, code: handEnc, kr: ANNA }])[0].r === "Grüße per Hand", "Text per Hand verschlüsselt (Bund Anna) – Tropfen-App entschlüsselt ihn");
await page.locator("#fakesettings textarea").first().fill(fx[1].r);
await page.locator("#fakesettings").getByRole("button", { name: "Entschlüsseln", exact: true }).click();
await page.waitForFunction(() => document.querySelectorAll("#fakesettings textarea")[1].value === "Zweite (S2) von Anna", null, { timeout: 30000 });
ok(true, "Text per Hand entschlüsselt (Tropfen-App-Text)");
await page.evaluate(() => { document.removeEventListener("focusin", window.__trap); document.getElementById("fakesettings").remove(); });
// AUS
await page.click(LOCK);
await page.evaluate(() => MessageActions.sendMessage("111", { content: "wieder klar" }));
ok(await page.evaluate(() => LOG.sent.at(-1).content) === "wieder klar", "Schloss wieder aus: Klartext");
ok(await page.evaluate(() => JSON.stringify(BdApi.Data.load("Tropfen", "keyrings"))).then(s => s.includes("Anna") && s.includes("Bert") && s.includes("Clara")), "Schlüsselbunde bleiben gespeichert (BdApi.Data)");
// Stop
await page.evaluate(() => plug.stop());
ok(await page.evaluate(() => !document.querySelector(".trpf-btn,.trpf-box,#tropfen-css") && MessageActions.sendMessage.toString().includes("LOG.sent")), "Stop: Knöpfe/Kästen weg, sendMessage wieder original");
// Neustart: Bunde wieder da, alte Nachricht wieder lesbar
await page.evaluate(async () => { const P = await loadBD(); window.plug = new P(); window.plug.start(); });
await page.waitForFunction(m => document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("Geheime Nachricht von Anna"), midA, { timeout: 40000 });
ok(true, "Nach Neustart des Plugins: Bunde geladen, Annas Nachricht wieder entschlüsselt");
await page.evaluate(() => plug.stop());
// Vencord-Modul (ESM, generischer Patch)
const vres = await page.evaluate(async () => {
  const m = await import("/tropfen.js");
  const store = { settings: { notice: 1 } };
  const t = m.createTropfen({ client: "Vencord", load: async k => store[k], save: async (k, v) => { store[k] = v; }, messageActions: () => MessageActions, uploadActions: () => null,
    messageStore: () => MessageStore, channelStore: () => ChannelStore, selectedChannelId: () => "222", currentUserId: () => "u1", patch: m.genericPatch,
    fetchBytes: async u => new Uint8Array(await (await fetch(u)).arrayBuffer()), upload: (f, c) => m.uploadVia(UploadHandler, ChannelStore, f, c) });
  await t.start();
  document.querySelector(".trpf-btn:not(.trpf-livebtn)").click();
  const n = LOG.sent.length;
  await MessageActions.sendMessage("222", { content: "Vencord sagt hallo" });
  const sent = LOG.sent[n].content;
  t.stop();
  return { sent, restored: MessageActions.sendMessage.toString().includes("LOG.sent") };
});
ok(/^[a-z2-7]{600,}$/.test(vres.sent), "Vencord-Modul: generischer Patch verschlüsselt (S3)");
ok(py([{ op: "dec", until: 3, code: vres.sent, kr: { s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55" } }])[0].r === "Vencord sagt hallo" && vres.restored,
  "Vencord-Modul: Tropfen-App entschlüsselt, Stop stellt sendMessage wieder her");
const ts = await (async () => { const esb = (() => { try { return require("esbuild"); } catch { return require("/opt/npm-tools/node_modules/esbuild"); } })(); try { await esb.transform(require("fs").readFileSync(new URL("../dist/vencord/tropfen/index.ts", import.meta.url), "utf8"), { loader: "ts" }); await esb.transform(require("fs").readFileSync(new URL("../dist/vencord/tropfen/native.ts", import.meta.url), "utf8"), { loader: "ts" }); return true; } catch (e) { console.log(e.message); return false; } })();
ok(ts, "Vencord index.ts / native.ts: TypeScript-Syntax ok");
ok(!errs.length, "keine Fehler in der Konsole" + (errs.length ? ": " + errs.slice(0, 3).join(" | ") : ""));
await page.screenshot({ path: process.env.SHOT || `${TMPD}/ui.png` });
await browser.close(); srv.close();
console.log(`\nOberfläche: ${fails ? fails + " FEHLER" : "ALLE OK"}`);
process.exit(fails ? 1 : 0);
