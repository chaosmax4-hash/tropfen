// (3.9.6) Discord im Browser: die Browser-Erweiterung startet Tropfen auf discord.com von selbst (ohne BetterDiscord/Vencord).
// Chromium mit der entpackten Erweiterung; discord.com wird durch eine Attrappe mit Webpack-Modulen und STRENGEN
// Sicherheitsregeln (kein eval/WebAssembly, keine blob:-Worker) ersetzt – das Rechenwerk muss aus der Erweiterung kommen.
import { createRequire } from "module"; import { execFileSync } from "child_process";
import fs from "fs"; import os from "os"; import path from "path"; import { reiter } from "./serve.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const D = path.dirname(new URL(import.meta.url).pathname), OUT = fs.existsSync(`${D}/../out/browser-extension`) ? `${D}/../out` : `${D}/../..`;
const py = jobs => { const r = JSON.parse(execFileSync("python3", [`${D}/pyref.py`], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString()); for (const x of r) if (!x.ok) throw new Error(x.err); return r.map(x => x.r); };
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
// waitForFunction nutzt je nach Playwright-Version eval – das verbieten die strengen Regeln der Attrappe; darum selbst abfragen
async function until(page, fn, arg, { timeout = 30000 } = {}) {
  const end = Date.now() + timeout;
  for (;;) {
    try { if (await page.evaluate(fn, arg)) return true; } catch {}
    if (Date.now() > end) throw new Error("Zeitüberschreitung: " + String(fn).slice(0, 120));
    await sleep(200);
  }
}
const ANNA = { s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7" };
const STD = { s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55" };
const [codeS3, codeS2, trpf] = py([{ op: "enc", until: 3, text: "Hallo aus der App an Discord im Browser 🌧", kr: ANNA },
  { op: "enc", until: 2, text: "Zweite Nachricht (S2)", kr: ANNA }, { op: "fenc", name: "brief.txt", stage: 2, data: Buffer.from("Geheimer Anhang\n").toString("base64"), kr: ANNA }]);

const CSP = "default-src 'self'; script-src 'self' 'unsafe-inline'; worker-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self' https://cdn.discordapp.com";
const FAKE = `<!doctype html><html lang="de"><head><meta charset="utf-8"><link rel="icon" href="data:,"><title>Discord</title>
<style>body{background:#313338;color:#dbdee1;font-family:sans-serif} .buttons__x1{display:flex}</style></head><body>
<div id="app-mount"><ol id="list"></ol>
<form><div class="channelTextArea_abc"><div class="inner_q"><div role="textbox" contenteditable="true" style="min-height:20px">.</div><div class="buttons__x1"><button>GIF</button></div></div></div></form></div>
<script>
window.LOG = { sent: [], uploads: [] };
const msgs = {}; let nextId = 5000;
const listeners = () => ({ addChangeListener() {}, removeChangeListener() {} });
const MessageStore = { ...listeners(), getName: () => "MessageStore", getMessage: (c, m) => (msgs[c] || {})[m], getMessages: () => ({}) };
const ChannelStore = { ...listeners(), getName: () => "ChannelStore", getChannel: c => ({ id: c, name: "allgemein" }), getDMFromUserId() {} };
const SelectedChannelStore = { ...listeners(), getName: () => "SelectedChannelStore", getChannelId: () => "111", getVoiceChannelId() {} };
const UserStore = { ...listeners(), getName: () => "UserStore", getCurrentUser: () => ({ id: "u1" }), getUser: id => ({ id, username: id }) };
window.addMsg = (cid, content, author = "u2", attachments = []) => {
  const mid = String(nextId++);
  (msgs[cid] = msgs[cid] || {})[mid] = { id: mid, content, author: { id: author }, attachments, timestamp: new Date().toISOString() };
  const li = document.createElement("li"); li.id = "chat-messages-" + cid + "-" + mid;
  const wrap = document.createElement("div");
  if (content) { const c = document.createElement("div"); c.id = "message-content-" + mid; c.textContent = content; wrap.append(c); }
  const acc = document.createElement("div"); acc.id = "message-accessories-" + mid; wrap.append(acc);
  li.append(wrap); document.getElementById("list").append(li); return mid;
};
const MessageActions = {
  sendMessage(cid, msg) { LOG.sent.push({ cid, content: msg.content }); addMsg(cid, msg.content, "u1"); return Promise.resolve({ ok: true }); },
  editMessage() { return Promise.resolve({}); },
};
const UploadHandler = { async promptToUpload(files) { for (const f of files) LOG.uploads.push(f.name); } };
// Webpack wie bei Discord: Module erscheinen erst nach und nach (Stores nach 1,5 s)
const cache = { 10: { exports: { Z: UploadHandler } } };
const req = id => cache[id].exports; req.c = cache;
window.webpackChunkdiscord_app = [];
window.webpackChunkdiscord_app.push = function (chunk) { if (typeof chunk[2] === "function") chunk[2](req); return Array.prototype.push.call(this, chunk); };
setTimeout(() => {
  cache[11] = { exports: { ZP: MessageActions, x: 1 } };
  cache[12] = { exports: { default: MessageStore } }; cache[13] = { exports: { Z: ChannelStore } };
  cache[14] = { exports: { Z: SelectedChannelStore } }; cache[15] = { exports: UserStore };
}, 1500);
// strenge Regeln wirklich aktiv?
try { new Function("return 1")(); window.EVAL_OK = true; } catch { window.EVAL_OK = false; }
</script></body></html>`;

const ext = path.resolve(`${OUT}/browser-extension`), udd = fs.mkdtempSync(path.join(os.tmpdir(), "extd"));
const bc = await chromium.launchPersistentContext(udd, { headless: false, locale: "de-DE", args: ["--headless=new", "--lang=de-DE", `--disable-extensions-except=${ext}`, `--load-extension=${ext}`] });
let [sw] = bc.serviceWorkers(); if (!sw) sw = await bc.waitForEvent("serviceworker", { timeout: 15000 });
const extId = sw.url().split("/")[2];
await bc.route("https://discord.com/**", r => r.fulfill({ status: 200, headers: { "content-type": "text/html; charset=utf-8", "content-security-policy": CSP }, body: FAKE }));
await bc.route("https://cdn.discordapp.com/**", r => r.fulfill({ status: 200, headers: { "content-type": "application/octet-stream" }, body: Buffer.from(trpf, "base64") }));
const errs = [];

// 1) Schlüsselbund „Anna“ im Erweiterungs-Panel anlegen (wird mit discord.com geteilt)
const pop = await bc.newPage(); pop.on("pageerror", e => errs.push("Panel: " + e.message)); pop.on("dialog", d => d.accept());
await pop.goto(`chrome-extension://${extId}/panel.html`);
await pop.getByRole("button", { name: "Schlüssel", exact: true }).click(); await pop.getByRole("button", { name: "Von Hand eingeben…" }).click();
const f = pop.locator("section input");
await f.nth(0).fill("Anna"); await f.nth(1).fill(ANNA.s1_master); await f.nth(2).fill(ANNA.s2_master); await f.nth(3).fill(ANNA.s3_master); await f.nth(4).fill(ANNA.s3_zusatzschluessel);
await pop.getByRole("button", { name: "Speichern", exact: true }).click();
await until(pop, () => /gespeichert/.test(document.querySelector(".msg").textContent));
const shared = await sw.evaluate(async () => (await chrome.storage.local.get("tropfen.keyrings"))["tropfen.keyrings"]);
ok(Array.isArray(shared) && shared.some(k => k.name === "Anna"), "Panel: Schlüsselbund „Anna“ liegt im gemeinsamen Speicher (chrome.storage.local)");

// 2) discord.com öffnen – Tropfen startet von selbst
const pg = await bc.newPage(); pg.on("pageerror", e => errs.push(e.message)); pg.on("dialog", d => d.accept());
pg.on("console", m => { if (m.type() === "error" && !/Content Security Policy|Refused to/.test(m.text())) errs.push("Konsole: " + m.text()); });
await pg.goto("https://discord.com/channels/@me/111");
ok(await pg.evaluate(() => window.EVAL_OK) === false, "Attrappe hat strenge Sicherheitsregeln (wie Discord: kein eval/WebAssembly in der Seite)");
await until(pg, () => window.__tropfenWeb && window.__tropfenWeb.status && window.__tropfenWeb.status.startsWith("läuft"), null, { timeout: 40000 });
await pg.waitForSelector(".buttons__x1 > .trpf-btn", { timeout: 20000 });
ok(true, "Tropfen startet automatisch auf discord.com – sitzt in der Chat-Leiste (ohne BetterDiscord/Vencord)");
await until(pg, () => window.__tropfenWeb.mode, null, { timeout: 20000 });
ok(await pg.evaluate(() => window.__tropfenWeb.mode) === "worker", "Rechenwerk: eigener Thread aus der Erweiterung (trotz der strengen Regeln der Seite)");
ok(await pg.locator(".trpf-box, .trpf-toast, .trpf-btn").count() > 0 && await pg.locator('iframe#tropfen-engine').count() === 1, "unsichtbarer Erweiterungs-Rahmen ist da");
// Hinweis „Client-Mods …“ beim ersten Start schließen, falls da
await pg.locator(".trpf-bg button", { hasText: /^Später$/ }).first().click({ timeout: 3000 }).catch(() => {});

// 3) Nachricht von Anna (App, S3) → automatisch entschlüsselt mit dem geteilten Bund
const mid = await pg.evaluate(c => addMsg("111", c), codeS3);
await until(pg, m => document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("Hallo aus der App an Discord im Browser 🌧"), mid, { timeout: 60000 });
ok(await pg.locator(`.trpf-box[data-mid="${mid}"]`).innerText().then(t => t.includes("S3 · Anna")), "App-S3-Nachricht wird von selbst entschlüsselt („S3 · Anna“ – Bund aus dem Panel)");
const mid2 = await pg.evaluate(c => addMsg("111", c), codeS2);
await until(pg, m => document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("Zweite Nachricht (S2)"), mid2, { timeout: 30000 });
ok(true, "S2-Nachricht ebenso");

// 4) Schloss an → Senden verschlüsselt (App entschlüsselt)
await pg.click(".trpf-btn:not(.trpf-livebtn)");
await sleep(300);
await pg.evaluate(() => MessageActions.sendMessage("111", { content: "Antwort aus Discord im Browser" }));
await until(pg, () => LOG.sent.length >= 1, null, { timeout: 60000 });
const sent = await pg.evaluate(() => LOG.sent.at(-1).content);
let back = null; for (const kr of [ANNA, STD]) { try { [back] = py([{ op: "dec", until: 3, code: sent, kr }]); break; } catch {} }
ok(sent !== "Antwort aus Discord im Browser" && back === "Antwort aus Discord im Browser", `Schloss an: es geht nur Geheimtext raus (${sent.length} Zeichen), die App entschlüsselt ihn`);

// 5) Anhang .trpf vom Discord-CDN (die Seite darf ihn nicht laden → Erweiterung lädt)
const midF = await pg.evaluate(() => addMsg("111", "", "u2", [{ filename: "brief.txt.trpf", url: "https://cdn.discordapp.com/attachments/1/2/brief.txt.trpf", size: 1 }]));
await pg.locator(`.trpf-box[data-mid="${midF}"] button`, { hasText: "brief.txt.trpf" }).click({ timeout: 15000 });
await until(pg, m => /Geheimer Anhang|brief\.txt/.test(document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText || "") && !/lade|entschlüssele/.test(document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText || ""), midF, { timeout: 40000 });
const ft = await pg.locator(`.trpf-box[data-mid="${midF}"]`).innerText();
console.log("   Anhang-Kasten: " + JSON.stringify(ft.slice(0, 200)));
ok(/Geheimer Anhang/.test(ft) && !/fehl|Fehler|blockiert/i.test(ft), "Anhang .trpf vom Discord-CDN: über die Erweiterung geladen und entschlüsselt");

// 6) Bund im Panel dazu → Discord-Tab übernimmt ihn sofort; Einstellungen bleiben nach dem Neuladen
await pop.reload(); await pop.getByRole("button", { name: "Schlüssel", exact: true }).click(); await pop.getByRole("button", { name: "Von Hand eingeben…" }).click();
const g = pop.locator("section input");
await g.nth(0).fill("Bert"); await g.nth(1).fill("b1"); await g.nth(2).fill("b2"); await g.nth(3).fill("b3"); await g.nth(4).fill("b4");
await pop.getByRole("button", { name: "Speichern", exact: true }).click();
await until(pop, () => /gespeichert/.test(document.querySelector(".msg").textContent));
await pg.click(".trpf-btn:not(.trpf-livebtn)", { button: "right" }); await reiter(pg, "Schlüssel");
await until(pg, () => [...document.querySelectorAll(".trpf-row .n")].some(e => e.textContent.includes("Bert")), null, { timeout: 10000 }).then(() => ok(true, "neuer Bund aus dem Panel erscheint sofort in Discord (ohne Neuladen)"), () => ok(false, "neuer Bund aus dem Panel erscheint sofort in Discord"));
await pg.keyboard.press("Escape");
await pg.reload();
await until(pg, () => window.__tropfenWeb?.status?.startsWith("läuft"), null, { timeout: 40000 });
await pg.waitForSelector(".buttons__x1 > .trpf-btn.on, .buttons__x1 > .trpf-btn[class*='on']", { timeout: 15000 }).then(() => ok(true, "nach dem Neuladen: Schloss im Kanal bleibt an (Einstellungen gespeichert)"),
  async () => ok(await sw.evaluate(async () => !!(await chrome.storage.local.get("tropfen.dc.channels"))["tropfen.dc.channels"]?.["111"]?.on), "nach dem Neuladen: Kanal-Einstellung gespeichert"));

// 7) (3.9.7) Schlüsselbunde verschlüsselt: im Panel eingeschaltet, Discord im Browser macht ohne Frage mit (Browser-Sitzung);
//    sperren gilt überall; nach dem Browser-Neustart fragt er wieder
const PWT = "wolke-treppe-geige-salz-mond", lokal = () => sw.evaluate(async () => JSON.stringify(await chrome.storage.local.get(null)));
await sw.evaluate(async () => { await chrome.storage.local.set({ "tropfen.dc.sync": { token: "ghp_PLUGIN" }, "tropfen.sync": { token: "ghp_PANEL" } }); });
await pop.reload(); await pop.getByRole("button", { name: "Schlüssel", exact: true }).click(); await pop.getByRole("button", { name: "Schützen…" }).click();
await pop.locator("section input[type=password]").nth(0).fill(PWT); await pop.locator("section input[type=password]").nth(1).fill(PWT); await pop.locator("section input[type=checkbox]").uncheck(); await pop.getByRole("button", { name: "Jetzt verschlüsseln" }).click();
ok(await until(pop, () => /Fertig – deine/.test(document.body.innerText), null, { timeout: 60000 }).then(() => true, () => false), "Panel: Schutz eingeschaltet");
const st = await lokal(); ok(!/Anna|Bert|ghp_|Kätzchen/.test(st) && /tropfen\.tresor/.test(st), "gemeinsame Ablage: Schlüsselbunde und die Sync-Einstellungen von Panel UND Discord nicht mehr lesbar");
ok(await pop.evaluate(() => !Object.entries(localStorage).some(([k, v]) => /keyrings|sync$/.test(k) || /Anna|ghp_/.test(v))), "auch im Fenster-Speicher der Erweiterung liegt keine zweite Fassung");
await sleep(500); await pg.evaluate(() => document.querySelectorAll(".trpf-bg").forEach(b => b.close && b.close()));
const mid7 = await pg.evaluate(c => addMsg("111", c), codeS2);
ok(await until(pg, m => document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("Zweite Nachricht (S2)"), mid7, { timeout: 40000 }).then(() => true, () => false) && await pg.locator(".trpf-bg input[type=password]").count() === 0, "Discord im Browser läuft ohne Frage weiter (gleiche Browser-Sitzung)");
await pg.reload(); await until(pg, () => window.__tropfenWeb?.status?.startsWith("läuft"), null, { timeout: 40000 }); const mid8 = await pg.evaluate(c => addMsg("111", c), codeS2);
ok(await until(pg, m => document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("Zweite Nachricht (S2)"), mid8, { timeout: 40000 }).then(() => true, () => false) && await pg.locator(".trpf-bg input[type=password]").count() === 0, "auch nach dem Neuladen der Seite");
await pop.getByRole("button", { name: "Jetzt sperren" }).click();
ok(await until(pg, m => !document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("Zweite Nachricht (S2)"), mid8, { timeout: 20000 }).then(() => true, () => false), "„Jetzt sperren“ im Panel sperrt auch Discord im Browser");
await pg.reload(); ok(await pg.waitForSelector(".trpf-bg input[type=password]", { timeout: 40000 }).then(() => true, () => false), "gesperrt: Discord im Browser fragt nach dem Passwort");
await pg.locator(".trpf-bg input[type=password]").fill(PWT); await pg.locator(".trpf-bg button", { hasText: "Entsperren" }).click(); const mid9 = await pg.evaluate(c => addMsg("111", c), codeS2);
ok(await until(pg, m => document.querySelector(`.trpf-box[data-mid="${m}"]`)?.innerText.includes("Zweite Nachricht (S2)"), mid9, { timeout: 40000 }).then(() => true, () => false), "entsperrt in Discord …");
await pop.reload(); await pop.getByRole("button", { name: "Schlüssel", exact: true }).click(); ok(await until(pop, () => /Anna/.test(document.body.innerText) && !/Passwort eingeben/.test(document.body.innerText), null, { timeout: 30000 }).then(() => true, () => false), "… gilt auch im Panel");
await pop.getByRole("button", { name: "Schützen…" }).click(); await pop.getByRole("button", { name: "Schutz ausschalten" }).click(); await pop.getByRole("button", { name: "Wirklich ausschalten" }).click();
await until(pop, () => /wieder lesbar/.test(document.body.innerText), null, { timeout: 40000 }).catch(() => {}); const aus = await lokal(); ok(/Anna/.test(aus) && /ghp_PLUGIN/.test(aus) && /ghp_PANEL/.test(aus), "ausschalten: alles wieder da, auch die Einstellungen des Discord-Fensters");
ok(!errs.length, "keine Fehler " + errs.join(" | "));
await bc.close();
console.log(fails ? `\n${fails} FEHLER` : "\nDiscord im Browser: alle Prüfungen bestanden"); process.exit(fails ? 1 : 0);
