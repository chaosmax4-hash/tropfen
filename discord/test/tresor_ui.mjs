// 3.9.7, Grok „High 1“: Schlüsselbunde auf dem Gerät verschlüsselt – Oberfläche im Discord-Plugin und in der Web-App (Chromium).
// Einschalten, sperren, Start mit Passwort-Frage, Wiederherstellungsdatei, Benutzerkonto der Discord-App; und: ein gesperrter
// oder gelöschter Schlüsselbund wird nie still durch die öffentlichen Standard-Schlüssel ersetzt.
import { createRequire } from "module"; import { execFileSync } from "child_process"; import fs from "fs"; import os from "os"; import path from "path";
import { serve, webserver, reiter } from "./serve.mjs"; 
const require = createRequire(import.meta.url), OUT = new URL("../out", import.meta.url).pathname;
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const py = jobs => JSON.parse(execFileSync("python3", [new URL("./pyref.py", import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString());
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const ANNA = { s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7" }, PW = "wolke-treppe-geige-salz-mond";
const [m1] = py([{ op: "enc", until: 2, text: "Hallo von Anna", kr: ANNA }]).map(x => x.r);
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), "tresorui-")), LOCK = ".trpf-btn:not(.trpf-livebtn)";
const srv = await serve(), browser = await chromium.launch(), errs = [];
const page = await browser.newPage(); page.on("pageerror", e => errs.push(e.message)); page.on("dialog", d => d.accept());
const start = async (vorher) => { await page.goto(`http://127.0.0.1:${srv.address().port}/`); if (vorher) await page.evaluate(vorher.fn, vorher.arg);
  await page.evaluate(async () => { const P = await loadBD(); window.plug = new P(); window.plug.start(); }); await page.waitForSelector(LOCK, { timeout: 20000 }); await page.waitForFunction(() => plug.t._engine.mode, null, { timeout: 20000 }); };
const speicher = () => page.evaluate(() => JSON.stringify([BdApi.Data.load("Tropfen", "keyrings"), BdApi.Data.load("Tropfen", "sync"), BdApi.Data.load("Tropfen", "tresor")]));
const box = m => page.waitForFunction(([id, t]) => document.querySelector(`.trpf-box[data-mid="${id}"]`)?.innerText.includes(t), m, { timeout: 40000 }).then(() => true, () => false);
const panel = () => page.locator(".trpf-bg").last(), knopf = n => panel().getByRole("button", { name: n });
const wartet = (re, ms = 40000) => page.waitForFunction(s => new RegExp(s).test([...document.querySelectorAll(".trpf-bg")].at(-1)?.innerText || ""), re, { timeout: ms }).then(() => true, () => false);

// ---------- Discord-Plugin
await start({ fn: a => { BdApi.Data.save("Tropfen", "settings", { notice: 1, stage: 2 }); BdApi.Data.save("Tropfen", "keyrings", [{ id: "kA", name: "Anna", ...a }]); BdApi.Data.save("Tropfen", "sync", { art: "gist", token: "ghp_GEHEIM" }); BdApi.Data.save("Tropfen", "channels", { 111: { on: true, kr: "kA" } }); }, arg: ANNA });
let mid = await page.evaluate(t => addMsg("111", t), m1); ok(await box([mid, "Hallo von Anna"]), "Ausgangslage: Nachricht mit Anna entschlüsselt");
await page.click(LOCK, { button: "right" }); await reiter(page, "Schlüssel");
ok((await panel().innerText()).includes("auf diesem Gerät lesbar") && (await speicher()).includes("Kätzchen"), "Fenster sagt ehrlich: Schlüsselbunde liegen lesbar");
await knopf("Schützen…").click();
ok(await panel().locator("input[type=radio]").count() === 2 && await panel().locator("input[type=radio]").first().isChecked() && await panel().locator("input[type=password]").first().isVisible(), "ohne Discords Schlüsselspeicher: Passwort (vorgewählt) oder Finger und Sicherheitsschlüssel");
await panel().locator("input[type=password]").nth(0).fill("kurz"); await knopf("Jetzt verschlüsseln").click(); ok(await wartet("zu schwach"), "schwaches Passwort abgelehnt");
await panel().locator("input[type=password]").nth(0).fill(PW); await panel().locator("input[type=password]").nth(1).fill(PW + "x"); await knopf("Jetzt verschlüsseln").click(); ok(await wartet("verschieden"), "Tippfehler bei der Wiederholung fällt auf");
await panel().locator("input[type=password]").nth(1).fill(PW); await knopf("Jetzt verschlüsseln").click(); ok(await wartet("erst den Wiederherstellungsschlüssel speichern") && (await speicher()).includes("Kätzchen"), "ohne gespeicherte Wiederherstellungsdatei passiert nichts");
const [dl] = await Promise.all([page.waitForEvent("download"), knopf("Wiederherstellungsdatei speichern").click()]); const WH = path.join(TMP, "wieder.txt"); await dl.saveAs(WH);
ok(Array.from(fs.readFileSync(WH, "utf8").split("\n").slice(1, 9).join("")).length === 512, "Wiederherstellungsdatei mit 512 Zeichen gespeichert");
await knopf("Jetzt verschlüsseln").click(); ok(await wartet("Fertig – deine gespeicherten"), "eingeschaltet");
const roh = await speicher(); ok(!["Anna", "Kätzchen", "ghp_", "Wolke"].some(x => roh.includes(x)) && roh.includes("trpk") && roh.includes("wiederherstellung"), "im Discord-Speicher steht nichts Lesbares mehr");
await page.keyboard.press("Escape"); await page.evaluate(() => { MessageActions.sendMessage("111", { content: "geschützt gesendet" }); });
await page.waitForFunction(() => LOG.sent.length === 1, null, { timeout: 30000 }); const c1 = await page.evaluate(() => LOG.sent.at(-1).content);
ok(py([{ op: "dec", until: 2, code: c1, kr: ANNA }])[0].r === "geschützt gesendet", "offen: Senden geht wie vorher mit Anna");
await page.evaluate(() => plug.t._idxSave()); const suche = await page.evaluate(() => JSON.stringify(BdApi.Data.load("Tropfen", "suche"))); ok(suche.includes("kA"), "Such-Fach von Anna gespeichert");
// nächster Discord-Start
const alles = await page.evaluate(() => Object.fromEntries(["settings", "keyrings", "sync", "channels", "tresor", "suche"].map(k => [k, BdApi.Data.load("Tropfen", k)]))), laden = { fn: a => { for (const k in a) BdApi.Data.save("Tropfen", k, a[k]); }, arg: alles };
await start(laden); ok(await wartet("Passwort eingeben") && await page.evaluate(() => plug.t._keyrings.length) === 0, "nächster Start: fragt nach dem Passwort");
await knopf("Später").click(); mid = await page.evaluate(t => addMsg("111", t), m1); ok(await box([mid, "kein passender"]), "gesperrt: Annas Nachricht bleibt zu");
ok((await page.locator(LOCK).getAttribute("title")).includes("gesperrt"), "Schloss zeigt „gesperrt“");
await page.evaluate(() => { MessageActions.sendMessage("111", { content: "darf nicht raus" }); }); await page.waitForTimeout(700);
ok(await page.evaluate(() => LOG.sent.length) === 0 && await page.locator(".trpf-bg", { hasText: "nicht gesendet" }).count() === 1 && (await page.locator(".trpf-bg textarea").first().inputValue()) === "darf nicht raus", "gesperrt: nichts gesendet (auch nicht mit den öffentlichen Schlüsseln), der Text ist noch da");
await page.waitForTimeout(4500); ok(await page.evaluate(() => JSON.stringify(BdApi.Data.load("Tropfen", "suche"))) === suche, "gesperrt: die Such-Fächer bleiben unberührt");
const frage = page.locator(".trpf-bg", { hasText: "Gespeicherte Schlüsselbunde entsperren" }).last(); await frage.locator("input[type=password]").fill("falsches-passwort-99"); await frage.getByRole("button", { name: "Entsperren" }).click();
ok(await page.waitForFunction(() => document.body.innerText.includes("Das Passwort stimmt nicht."), null, { timeout: 30000 }).then(() => true, () => false), "falsches Passwort: Meldung");
await frage.locator("input[type=password]").fill(PW); await frage.getByRole("button", { name: "Entsperren" }).click();
ok(await box([mid, "Hallo von Anna"]) && await page.evaluate(() => plug.t._keyrings.length) === 1, "entsperrt: Nachrichten gehen von selbst auf");
await page.waitForFunction(() => plug.t._idx.size > 0, null, { timeout: 20000 }).catch(() => {}); ok(await page.evaluate(() => [...plug.t._idx.values()].some(e => e.text === "geschützt gesendet" || e.text === "Hallo von Anna")), "Suche: gespeicherte Fächer sind wieder da");
// sperren von Hand
await page.evaluate(() => document.querySelectorAll(".trpf-bg").forEach(b => b.close())); await page.evaluate(() => plug.t._openPanel(null, null, { name: "schutz" })); await knopf("Jetzt sperren").click(); await wartet("Passwort eingeben");
ok(!(await page.locator("#chat, main, body").first().innerText()).includes("Hallo von Anna"), "„Jetzt sperren“: schon Entschlüsseltes verschwindet vom Bildschirm");
const steht = nr => page.waitForTimeout(150).then(() => page.evaluate(n => document.activeElement === [...document.querySelectorAll(".trpf-bg")].at(-1).querySelectorAll("input")[n], nr));
await page.evaluate(() => { plug.t._openPanel(null, null, { name: "edit", k: null }); [...document.querySelectorAll(".trpf-bg")].at(-1).querySelectorAll("input")[1].focus(); });
ok(await steht(1), "wer schon in einem Feld schreibt, bleibt dort (sonst landet ein Schlüssel im Namensfeld)");
await page.evaluate(() => plug.t._openPanel(null, null, { name: "edit", k: null })); ok(await steht(0), "sonst steht der Cursor im ersten Feld"); const inp = panel().locator("input"); for (const [i, v] of ["Bert", "b1", "b2", "b3", "b4"].entries()) await inp.nth(i).fill(v);
await knopf("Speichern").click(); await page.waitForFunction(() => document.querySelectorAll(".trpf-bg").length === 2, null, { timeout: 10000 }); await panel().locator("input[type=password]").fill(PW); await knopf("Entsperren").click();
ok(await page.waitForFunction(() => plug.t._keyrings.map(k => k.name).join() === "Anna,Bert", null, { timeout: 60000 }).then(() => true, () => false), "neuer Schlüsselbund im gesperrten Zustand: erst entsperren, dann gespeichert – nichts verloren");
// gelöschter Schlüsselbund im verschlüsselnden Kanal
await page.evaluate(() => plug.t._openPanel(null, null)); const zeile = panel().locator(".trpf-row", { hasText: "Anna" }); await zeile.locator("button.bad").click(); await zeile.locator("button.bad").click(); await page.waitForFunction(() => plug.t._keyrings.map(k => k.name).join() === "Bert", null, { timeout: 20000 }); await page.keyboard.press("Escape");
await page.evaluate(() => { MessageActions.sendMessage("111", { content: "nach dem Löschen" }); }); await page.waitForTimeout(700);
ok(await page.evaluate(() => LOG.sent.length) === 0 && (await page.locator(".trpf-bg").last().innerText()).includes("nicht mehr da"), "Schlüsselbund gelöscht: Senden wird abgelehnt statt still die öffentlichen Schlüssel zu nehmen");
await page.keyboard.press("Escape"); await page.evaluate(() => plug.t._openPanel(null, null, { name: "schutz" })); await knopf("Schutz ausschalten").click(); await knopf("Wirklich ausschalten").click();
ok(await wartet("wieder lesbar") && (await speicher()).includes("Bert"), "ausschalten: wieder wie vorher");
// Benutzerkonto der Discord-App
await start({ fn: a => { window.DiscordNative = { safeStorage: { isEncryptionAvailable: () => true, encryptString: s => btoa("v10" + s), decryptString: s => { const x = atob(s); if (!x.startsWith("v10")) throw new Error("nein"); return x.slice(3); } } };
  BdApi.Data.save("Tropfen", "settings", { notice: 1 }); BdApi.Data.save("Tropfen", "tresor", null); BdApi.Data.save("Tropfen", "sync", {}); BdApi.Data.save("Tropfen", "keyrings", [{ id: "kA", name: "Anna", ...a }]); }, arg: ANNA });
await page.evaluate(() => plug.t._openPanel(null, null, { name: "schutz" })); ok(await panel().locator("input[type=radio]").count() === 3 && await panel().locator("input[type=password]").first().isHidden(), "Discord-App: „Benutzerkonto – nichts eintippen“ ist vorgewählt");
await panel().locator("input[type=checkbox]").uncheck(); await knopf("Jetzt verschlüsseln").click(); ok(await wartet("Fertig") && !(await speicher()).includes("Kätzchen"), "mit dem Benutzerkonto verschlüsselt");
const a2 = await page.evaluate(() => Object.fromEntries(["settings", "keyrings", "sync", "tresor"].map(k => [k, BdApi.Data.load("Tropfen", k)])));
await start({ fn: a => { window.DiscordNative = { safeStorage: { encryptString: s => btoa("v10" + s), decryptString: s => atob(s).slice(3) } }; for (const k in a) BdApi.Data.save("Tropfen", k, a[k]); }, arg: a2 });
ok(await page.waitForFunction(() => plug.t._keyrings.length === 1, null, { timeout: 20000 }).then(() => true, () => false) && await page.locator(".trpf-bg").count() === 0, "nächster Start: öffnet ohne Frage");

// ---------- Web-App
const ws = await webserver(path.join(OUT, "web")); const W = `http://127.0.0.1:${ws.address().port}/`, cx = await browser.newContext({ locale: "de-DE", serviceWorkers: "block" }), w = await cx.newPage(); w.on("pageerror", e => errs.push("Web: " + e.message)); w.on("dialog", d => d.accept());
await w.goto(W); await w.evaluate(a => { localStorage.setItem("tropfen.keyrings", JSON.stringify([{ id: "kA", name: "Anna", ...a }])); localStorage.setItem("tropfen.sync", JSON.stringify({ token: "ghp_GEHEIM" })); localStorage.setItem("tropfen.settings", JSON.stringify({ stage: 2, kr: "kA" })); }, ANNA);
await w.goto(W + "#bunde"); await w.reload(); const wt = re => w.waitForFunction(s => new RegExp(s).test(document.querySelector("#app, main, body").innerText), re, { timeout: 40000 }).then(() => true, () => false), wk = n => w.locator("#app, main, body").first().getByRole("button", { name: n });
ok(await wt("auf diesem Gerät lesbar"), "Web-App: sagt ehrlich „lesbar“"); await wk("Schützen…").click(); await w.locator("section input[type=password]").nth(0).fill(PW); await w.locator("section input[type=password]").nth(1).fill(PW);
const [d2] = await Promise.all([w.waitForEvent("download"), wk("Wiederherstellungsdatei speichern").click()]); const WH2 = path.join(TMP, "web.txt"); await d2.saveAs(WH2); await wk("Jetzt verschlüsseln").click(); ok(await wt("Fertig – deine gespeicherten"), "Web-App: eingeschaltet");
const ls = () => w.evaluate(() => JSON.stringify(Object.entries(localStorage))); ok(!["Anna", "Kätzchen", "ghp_"].some(x => false) && !(await ls()).match(/Anna|Kätzchen|ghp_/), "Web-App: im Browser-Speicher steht nichts Lesbares mehr");
await w.goto(W + "#text"); await w.reload(); ok(await wt("Passwort eingeben"), "Web-App: nächster Besuch fragt nach dem Passwort");
await w.locator("textarea").first().fill("Test"); await wk(/^Verschlüsseln$/).click(); ok(await wt("sind gesperrt") && (await w.locator("textarea").nth(1).inputValue()) === "", "Web-App: gesperrt wird nicht mit den öffentlichen Schlüsseln verschlüsselt");
const [fc] = await Promise.all([w.waitForEvent("filechooser"), wk("Wiederherstellungsdatei").click()]); await fc.setFiles(WH); ok(await wt("gehört nicht zu diesen"), "Web-App: fremde Wiederherstellungsdatei passt nicht");
const [f2] = await Promise.all([w.waitForEvent("filechooser"), wk("Wiederherstellungsdatei").click()]); await f2.setFiles(WH2); ok(await w.waitForFunction(() => !document.body.innerText.includes("Passwort eingeben"), null, { timeout: 40000 }).then(() => true, () => false), "Web-App: die eigene öffnet");
await w.locator("textarea").first().fill("Hallo Web"); await wk(/^Verschlüsseln$/).click(); await wt("Verschlüsselt .Stufe 2."); const cw = await w.locator("textarea").nth(1).inputValue(); ok(py([{ op: "dec", until: 2, code: cw, kr: ANNA }])[0].r === "Hallo Web", "Web-App: danach geht alles wie vorher (App entschlüsselt)");
ok(!errs.length, "keine Fehler in der Konsole " + errs.join(" | "));
await browser.close(); srv.close(); ws.close();
console.log(fails ? fails + " FEHLER" : "Tresor-Oberfläche: ALLE OK"); process.exit(fails ? 1 : 0);
