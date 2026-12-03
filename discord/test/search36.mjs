// Punkt 36: dauerhafter, verschlüsselter Such-Index im Plugin (Chromium + Discord-Attrappe)
import { createRequire } from "module";
import { serve } from "./serve.mjs";
import { parseQuery, search, snippet } from "../src/searchidx.js";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };

// --- reine Suchlogik
const day = (d, m, y) => new Date(y, m - 1, d, 12).getTime();
const E = [{ cid: "1", mid: "a", t: day(3, 1, 2026), text: "Treffen am Bahnhof um acht" }, { cid: "2", mid: "b", t: day(5, 2, 2026), text: "Das Café ist zu" },
  { cid: "1", mid: "c", t: day(9, 2, 2026), text: "Bahnhof geht nicht, lieber Café Müller" }];
const cn = c => c === "1" ? "#planung" : "#allgemein";
const ids = q => search(E, q, cn).map(e => e.mid).join(",");
ok(ids("bahnhof") === "c,a", "Wörter: Groß/klein egal, neueste zuerst");
ok(ids("cafe") === "c,b" && ids("MULLER") === "c", "Akzente egal (cafe = Café, muller = Müller)");
ok(ids("bahnhof -café") === "a", "-wort schließt aus");
ok(ids('"am bahnhof"') === "a", "\"genaue Wortgruppe\"");
ok(ids("kanal:allgemein") === "b" && ids("café kanal:#planung") === "c", "kanal:name");
ok(ids("bahnhof von:1.2.2026") === "c" && ids("bahnhof bis:31.1.2026") === "a", "von:/bis: Datum");
ok(ids("") === "" && parseQuery("x von:quatsch").all.length === 2, "leere Anfrage = nichts; kaputtes Datum = normales Wort");
const sn = snippet("Bahnhof geht nicht, lieber Café Müller", "cafe");
ok(sn[1] === "Café", "Ausschnitt markiert den Treffer im Original " + JSON.stringify(sn));

// --- im Plugin
const srv = await serve();
const browser = await chromium.launch();
const page = await browser.newPage();
const errs = []; page.on("pageerror", e => errs.push(e.message));
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
const KR = { id: "anna1", name: "Anna", s1_master: "Anna-S1", s2_master: "Anna-S2 geheim", s3_master: "Anna-S3", s3_zusatzschluessel: "", kalender: null, fingerabdruck: "AAAA-BBBB-CCCC-DDDD" };
await page.evaluate(async kr => {
  BdApi.Data.save("Tropfen", "keyrings", [kr]);
  BdApi.Data.save("Tropfen", "settings", { notice: 1, stage: 2 });
  const P = await loadBD(); window.plug = new P(); window.plug.start();
}, KR);
await page.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
const enc = (t, kr, st = 2) => page.evaluate(([t, kr, st]) => plug.t._engine.call("encode", t, kr, st), [t, kr, st]);
const c1 = await enc("Geheimes Treffen am Leuchtturm, Passwort Zitronenfalter", KR);
const c2 = await enc("Einkaufsliste: Milch, Brot", KR);
await page.evaluate(([a, b]) => { addMsg("111", a, "u2"); addMsg("111", b, "u1"); }, [c1, c2]);
await page.waitForFunction(() => plug.t._idx.size >= 2, null, { timeout: 20000 });
ok(true, "empfangene Nachrichten landen nach dem Entschlüsseln im Index");
// eigene Nachricht (Schloss an, S2)
await page.click(".trpf-btn:not(.trpf-livebtn)");
await page.evaluate(() => MessageActions.sendMessage("111", { content: "Eigene Notiz über den Leuchtturm" }));
await page.waitForFunction(() => plug.t._idx.size >= 3, null, { timeout: 20000 });
ok(true, "eigene verschlüsselt gesendete Nachrichten werden auch gemerkt");
await page.evaluate(() => plug.t._idxSave());
const stored = await page.evaluate(() => JSON.stringify(BdApi.Data.load("Tropfen", "suche")));
ok(/"anna1"/.test(stored) && !/Leuchtturm|Zitronenfalter|Milch/i.test(stored), "gespeichert nur verschlüsselt (kein Klartext im Speicher)");

// Neustart: Chat leer -> trotzdem findbar
await page.evaluate(() => { plug.stop(); document.getElementById("list").innerHTML = ""; plug.start(); });
await page.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
await page.evaluate(() => plug.t._openPanel(null, null, { name: "search" }));
await page.waitForSelector(".trpf-panel input[type=text]");
await page.fill(".trpf-panel input[type=text]", "leuchtturm");
await page.waitForFunction(() => document.querySelectorAll(".trpf-hit").length === 2, null, { timeout: 10000 }).catch(() => {});
const hits = await page.$$eval(".trpf-hit", l => l.map(x => x.innerText));
ok(hits.length === 2 && /Eigene Notiz/.test(hits[0]) && /Anna/.test(hits[1]), "nach Neustart: Suche findet 2 Treffer (neueste zuerst, mit Kanal/Zeit/Bund) " + JSON.stringify(hits));
ok(await page.$eval(".trpf-hit mark", m => m.textContent) === "Leuchtturm", "Treffer hervorgehoben");
await page.fill(".trpf-panel input[type=text]", "leuchtturm -eigene");
await page.waitForTimeout(400);
ok(await page.locator(".trpf-hit").count() === 1, "Ausschließen wirkt in der Oberfläche");
// Springen
await page.evaluate(() => { window.NAV = []; });
const jumped = await page.evaluate(() => { const old = history.pushState.bind(history); history.pushState = (a, b, p) => { NAV.push(p); }; document.querySelector(".trpf-hit").click(); return NAV; });
ok(jumped.length === 1 && /^\/channels\/@me\/111\/\d+$/.test(jumped[0]), "Klick springt zur Nachricht " + JSON.stringify(jumped));

// falscher/geänderter Schlüsselbund -> Fach verfällt, kein Absturz
await page.evaluate(kr => { plug.stop(); BdApi.Data.save("Tropfen", "keyrings", [{ ...kr, s2_master: "anders" }]); plug.start(); }, KR);
await page.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
await page.waitForTimeout(3000);
ok(await page.evaluate(() => plug.t._idx.size) === 0, "geänderter Schlüsselbund: altes Fach unlesbar und verworfen");
ok(errs.length === 0, "keine Seitenfehler " + JSON.stringify(errs));
await browser.close(); srv.close();
console.log(fails ? `${fails} FEHLER` : "ALLES OK"); process.exit(fails ? 1 : 0);
