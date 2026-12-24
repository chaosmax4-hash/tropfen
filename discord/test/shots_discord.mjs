// Bildschirmfotos des Discord-Plugins für GitHub (keine Prüfung): node test/shots_discord.mjs <Zielordner>
import { createRequire } from "module"; import { execFileSync } from "child_process"; import fs from "fs";
import { serve } from "./serve.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const OUT = process.argv[2] || "/tmp/tropfen-bilder"; fs.mkdirSync(OUT, { recursive: true });
const py = jobs => JSON.parse(execFileSync("python3", [new URL("./pyref.py", import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString());
const ANNA = { id: "kA", name: "Anna & Bert", s1_master: "kH7mQ-x2PzR-9tWvB", s2_master: "Rv4tN-mK8pX-2wZqH", s3_master: "Wb3nE-hQ7rT-4mZpK", s3_zusatzschluessel: "Zt8qW-3mHpL" };
const WORTE = { de: ["Treffen morgen um 8 am alten Bahnhof?", "Ja! Ich bringe die Karte mit.", "Hallo zusammen – heute Abend wieder Runde?", "Nachricht an #allgemein", "heute um 18:2", " Uhr"],
  en: ["Meet at the old station tomorrow at 8?", "Yes! I will bring the map.", "Hi everyone – another round tonight?", "Message #general", "Today at 18:2", ""] };
const srv = await serve(); const base = `http://127.0.0.1:${srv.address().port}`;
const browser = await chromium.launch();
for (const [lang, w] of Object.entries(WORTE)) {
const fx = py([{ op: "enc", until: 3, text: w[0], kr: ANNA }, { op: "enc", until: 3, text: w[1], kr: ANNA }]);
const page = await browser.newPage({ viewport: { width: 1100, height: 760 }, deviceScaleFactor: 2 });
await page.goto(base + "/");
// Discord-ähnliches Aussehen der Attrappe (nur fürs Foto)
await page.addStyleTag({ content: `
  body{margin:0;background:#313338;font:15px/1.4 "gg sans","Noto Sans",Helvetica,Arial,sans-serif}
  #list{list-style:none;margin:0;padding:18px 18px 90px 18px}
  #list li{display:flex;gap:12px;padding:6px 0}
  .av{width:40px;height:40px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:600}
  .nm{color:#f2f3f5;font-weight:600;margin-right:8px} .tm{color:#949ba4;font-size:12px}
  [id^=message-content-]{color:#dbdee1;word-break:break-all;max-width:880px}
  form{position:fixed;left:16px;right:16px;bottom:16px} .channelTextArea_abc{background:#383a40;border-radius:8px;padding:10px 12px}
  .inner_q{display:flex;align-items:center;gap:8px} [role=textbox]{flex:1;color:#949ba4;background:transparent!important}
  .buttons__x1 button{background:none;border:0;color:#b5bac1}` });
await page.evaluate(async ({ kr, lang, w }) => {
  document.documentElement.lang = lang; BdApi.Data.save("Tropfen", "settings", { notice: 1, lang });
  BdApi.Data.save("Tropfen", "keyrings", [kr]);
  const P = await loadBD(); window.plug = new P(); window.plug.start();
  const orig = window.addMsg;
  window.addMsg = (cid, content, author = "u2", att = []) => {
    const mid = orig(cid, content, author, att), li = document.getElementById(`chat-messages-${cid}-${mid}`);
    const who = author === "u1" ? ["Anna", "#5865f2"] : ["Bert", "#23a55a"];
    const av = document.createElement("div"); av.className = "av"; av.style.background = who[1]; av.textContent = who[0][0];
    const head = document.createElement("div"); head.innerHTML = `<span class="nm">${who[0]}</span><span class="tm">${w[4]}${mid % 10}${w[5]}</span>`;
    li.prepend(av); li.children[1].prepend(head);
    return mid;
  };
}, { kr: ANNA, lang, w });
await page.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
await page.evaluate(t => addMsg("111", t, "u2"), w[2]);
await page.evaluate(t => addMsg("111", t, "u2"), fx[0].r);
await page.evaluate(t => addMsg("111", t, "u1"), fx[1].r);
await page.waitForFunction(() => document.querySelectorAll(".trpf-box").length >= 2 && [...document.querySelectorAll(".trpf-box")].every(b => !/entschlüssele|decrypting/i.test(b.innerText)), null, { timeout: 120000 }).catch(() => console.log("Zeit abgelaufen"));
await page.waitForTimeout(2500);
await page.evaluate(t => { document.querySelector("[role=textbox]").textContent = t; }, w[3]);
await page.setViewportSize({ width: 1100, height: 390 }); await page.waitForTimeout(400);
await page.screenshot({ path: `${OUT}/discord_chat_${lang}.png` });
await page.setViewportSize({ width: 1100, height: 760 }); await page.waitForTimeout(300);
// Panel
await page.evaluate(() => plug.t._openPanel("111")); await page.waitForTimeout(800);
await page.screenshot({ path: `${OUT}/discord_panel_${lang}.png` });
await page.close();
}
await browser.close(); srv.close();
console.log("ok", fs.readdirSync(OUT));
