// Punkt 38: Sprachen im Plugin (Discord-Attrappe) und in der Web-App/Demo – Englisch automatisch, Nutzertexte bleiben unberührt
import { createRequire } from "module";
import fs from "fs"; import path from "path";
import { serve, webserver, reiter } from "./serve.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const D = path.dirname(new URL(import.meta.url).pathname), OUT = fs.existsSync(`${D}/../out/web`) ? `${D}/../out` : `${D}/../..`;   // frisch gebaut, sonst die Dateien im Repo
const browser = await chromium.launch();
const errs = [];

// ---- Plugin
const srv = await serve();
const page = await browser.newPage();
page.on("pageerror", e => errs.push(e.message));
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
await page.evaluate(async () => {
  document.documentElement.lang = "en-US";                         // so meldet Discord seine Sprache
  BdApi.Data.save("Tropfen", "settings", { notice: 1, stage: 2 });
  const P = await loadBD(); window.plug = new P(); window.plug.start();
});
await page.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
await page.waitForSelector(".trpf-btn:not(.trpf-livebtn)");
const title = await page.$eval(".trpf-btn:not(.trpf-livebtn)", b => b.title);
ok(/^Tropfen OFF – messages go out unencrypted/.test(title), "Schloss-Knopf englisch (Discord-Sprache automatisch): " + title);
// empfangene Nachricht, deren Klartext zufällig ein bekannter Text ist -> bleibt unübersetzt
const code = await page.evaluate(() => plug.t._engine.call("encode", "Fertig.", { id: "std", name: "Standard (öffentlich)", s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55", kalender: null }, 2));
await page.evaluate(c => addMsg("111", c, "u2"), code);
await page.waitForFunction(() => [...document.querySelectorAll(".trpf-box")].some(b => /Fertig\./.test(b.textContent)), null, { timeout: 20000 });
const box = await page.$eval(".trpf-box", b => b.textContent);
ok(/Tropfen S2 · Default \(publicly known\)/.test(box) && /Fertig\./.test(box) && !/Done\./.test(box), "entschlüsselte Nachricht: Anzeige englisch, Inhalt unverändert: " + box);
await page.evaluate(() => plug.t._openPanel("111"));
await page.waitForSelector(".trpf-panel");
let txt = ""; const left = [];
for (const seite of ["This channel", "Message", "Files", "Keys", "Device sync", "Search", "Settings"]) {        // jede Seite des Fensters
  await reiter(page, seite); await page.waitForTimeout(100);
  const t = await page.$eval(".trpf-panel", p => p.innerText); txt += t + "\n";
  left.push(...t.split("\n").filter(l => /[äöüÄÖÜß„]|\b(und|der|die|das|mit|ist|nicht|kein|auf)\b/.test(l) && !/Sprache \/ Language|Deutsch|ÖLLERS/.test(l)).map(l => seite + ": " + l));
}
ok(/Encrypt my messages in this channel/.test(txt) && /Saved keyrings/.test(txt) && /Search in decrypted messages/.test(txt) && /Your devices/.test(txt), "Plugin-Fenster englisch (alle Seiten)");
ok(left.length === 0, "keine deutschen Zeilen übrig " + JSON.stringify(left.slice(0, 5)));
// auf Deutsch umstellen
const sel = await page.$$eval(".trpf-panel select", ss => ss.map(s => [...s.options].map(o => o.value).join(",")));
const li = sel.findIndex(v => v.startsWith("auto,de"));
await page.locator(".trpf-panel select").nth(li).selectOption("de");
await page.waitForTimeout(300);
txt = await page.$eval(".trpf-panel", p => p.innerText);
ok(/Einstellungen/i.test(txt) && !/^Settings$/im.test(txt), "umschaltbar auf Deutsch (sofort)");
ok(await page.evaluate(() => BdApi.Data.load("Tropfen", "settings").lang) === "de", "Sprache wird gemerkt");
// (3.9.2) Hilfe im Plugin: dieselbe Hilfe wie in der App
await reiter(page, "Hilfe");
await page.waitForSelector(".trpf-panel .trpf-hl.h2", { timeout: 10000 }).catch(() => {});
ok(await page.locator(".trpf-panel .trpf-hl.h2").count() === 25 && /^TROPFEN .* – HILFE$/.test(await page.locator(".trpf-panel .trpf-hl.h1").innerText().catch(() => "")), "Plugin: Hilfe mit allen 25 Kapiteln");
srv.close();

// ---- Web-App + Demo (Browser-Sprache Englisch)
const ws = await webserver(path.join(OUT, "web"));
const ctx = await browser.newContext({ locale: "en-US" });
const wp = await ctx.newPage(); wp.on("pageerror", e => errs.push(e.message));
await wp.goto(`http://127.0.0.1:${ws.address().port}/`);
await wp.waitForSelector("textarea", { timeout: 20000 });
let wt = await wp.evaluate(() => document.body.innerText);
const ph = await wp.$eval("textarea", t => t.placeholder);
ok(/Files/.test(wt) && /Keys/.test(wt) && /Settings/.test(wt) && /Tropfen code/.test(wt + ph), "Web-App englisch (Browser-Sprache): " + ph);
ok(await wp.evaluate(() => document.documentElement.lang) === "en", "<html lang> = en");
await wp.getByRole("button", { name: "Settings", exact: true }).click();
await wp.waitForTimeout(200);
const opts = await wp.$$eval("select", ss => ss.map(s => [...s.options].map(o => o.textContent).join("|")));
ok(opts.some(o => /Same as the browser\|Deutsch\|English/.test(o)), "Einstellungen: Sprachauswahl " + JSON.stringify(opts));
const dp = await ctx.newPage(); dp.on("pageerror", e => errs.push(e.message));
await dp.goto(`http://127.0.0.1:${ws.address().port}/demo.html`);
await dp.waitForFunction(() => /fingerprint/i.test(document.body.innerText), null, { timeout: 20000 });
const dt = await dp.evaluate(() => document.body.innerText);
ok(/What the chat service sees/.test(dt) && /Shared keyring · fingerprint/.test(dt), "Demo englisch");
ws.close();
ok(errs.length === 0, "keine Seitenfehler " + JSON.stringify(errs));
await browser.close();
console.log(fails ? `${fails} FEHLER` : "ALLES OK"); process.exit(fails ? 1 : 0);
