// 3.9.7: Fingerabdruck, Windows Hello, Passkey und Sicherheitsschlüssel als Schloss (src/passkey.js, tresor.js): dieselben Werte wie die App (tresor.py),
// danach in Web-App und Erweiterungs-Fenster mit einem Sicherheitsgerät, das Chromium selbst nachbildet (WebAuthn mit „prf“)
import { createRequire } from "module"; import fs from "fs"; import os from "os"; import path from "path"; import { execFileSync } from "child_process"; import { webserver } from "./serve.mjs";
globalThis.__TROPFEN_WASM__ = fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)).toString("base64");
import * as T from "../src/core.js"; import * as TR from "../src/tresor.js"; import { kurz, passkey, wert } from "../src/passkey.js"; import { OPS } from "../src/worker.js";
const require = createRequire(import.meta.url), OUT = new URL("../out", import.meta.url).pathname, ROOT = new URL("../..", import.meta.url).pathname;
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let n = 0, fails = 0; const ok = (c, was) => { n++; console.log((c ? "PASS " : "FAIL ") + was); if (!c) fails++; };
await OPS.init();

// ---------------------------------------------------------------- gleiche Rechnung wie in der App
const id = "ab".repeat(16), k = T.randomBytes(32), kennung = T.randomBytes(40), geheim = T.randomBytes(32), art = await kurz(kennung), s = TR.schlossNeu(art, geheim, id, k);
const erg = JSON.parse(execFileSync("python3", ["-c", `
import sys, json; sys.path.insert(0, ${JSON.stringify(ROOT)}); from tropfen.data import fido, tresor as T
s, k, g, ke = json.loads(sys.argv[1]), bytes.fromhex(sys.argv[2]), bytes.fromhex(sys.argv[3]), bytes.fromhex(sys.argv[4]); tid = "ab" * 16
print(json.dumps([T._schloss_auf(s, g, tid) == k, T._schloss_auf(s, bytes(32), tid) is None, T._kurz(ke), fido.wert(tid).hex(), T._schloss_neu(T._kurz(ke), g, tid, k)]))`, JSON.stringify(s), T.hex(k), T.hex(geheim), T.hex(kennung)], { encoding: "utf8" }));
ok(erg[0] && erg[1] && erg[2] === art && erg[3] === T.hex(await wert(id)), "die App öffnet ein Schloss aus dem Browser (falsches Geheimnis: nicht); Kennung und fester Wert gleich");
ok(T.hex(TR.schlossAuf(erg[4], geheim, id)) === T.hex(k) && TR.schlossAuf(erg[4], new Uint8Array(32), id) === null && s.kdf === "hkdf", "und der Browser eines aus der App");
ok(passkey({}) === null && passkey({ isSecureContext: true, navigator: {} }) === null, "kein WebAuthn: wird gar nicht erst angeboten");

// ---------------------------------------------------------------- Web-App in Chromium mit nachgebildetem Gerät
const ws = await webserver(path.join(OUT, "web")), W = `http://localhost:${ws.address().port}/`, browser = await chromium.launch(), errs = [], BUND = [{ id: "k1", name: "Anna", s1_master: "S1-anna-lang-genug-77", s2_master: "S2-anna-lang-genug-88", s3_master: "S3-anna-lang-genug-99", s3_zusatzschluessel: "" }];
const cx = await browser.newContext({ locale: "de-DE", serviceWorkers: "block", acceptDownloads: true }), w = await cx.newPage(); w.on("pageerror", e => errs.push(e.message)); const cdp = await cx.newCDPSession(w); await cdp.send("WebAuthn.enable");
const geraet = (mehr = {}) => cdp.send("WebAuthn.addVirtualAuthenticator", { options: { protocol: "ctap2", ctap2Version: "ctap2_1", transport: "usb", hasResidentKey: true, hasUserVerification: true, isUserVerified: true, hasPrf: true, automaticPresenceSimulation: true, ...mehr } }).then(r => r.authenticatorId);
const wt = async (re, ms = 60000) => { try { await w.waitForFunction(r => new RegExp(r).test(document.body.innerText), re, { timeout: ms }); return true; } catch { console.log("   Seite:", (await w.evaluate(() => document.body.innerText)).slice(-700)); return false; } }, wk = name => w.getByRole("button", { name, exact: true });
const lager = () => w.evaluate(() => ({ t: localStorage.getItem("tropfen.tresor"), k: localStorage.getItem("tropfen.keyrings") }));
await w.goto(W); await w.evaluate(a => localStorage.setItem("tropfen.keyrings", JSON.stringify(a)), BUND); await w.goto(W + "#bunde"); await w.reload(); await wk("Schützen…").click();
ok(await wt("Mit Fingerabdruck, Windows Hello oder Sicherheitsschlüssel"), "Web-App: steht zur Wahl"); const wahl = w.locator('input[name="trpf-tresor-art"]').nth(1); await wahl.check();
const ohne = await geraet({ hasPrf: false }); const [d1] = await Promise.all([w.waitForEvent("download"), wk("1. Wiederherstellungsdatei speichern").click()]); const wh = TR.wh2AusText(fs.readFileSync(await d1.path(), "utf8")); await wk("2. Jetzt verschlüsseln").click();
ok(await wt("Das kann dieses Gerät oder dieser Browser leider nicht") && JSON.parse((await lager()).k)[0].name === "Anna" && !(await lager()).t, "Gerät ohne „prf“: verständliche Meldung, nichts verändert"); await cdp.send("WebAuthn.removeVirtualAuthenticator", { authenticatorId: ohne });
const g1 = await geraet(); await wk("2. Jetzt verschlüsseln").click(); ok(await wt("Fertig – deine gespeicherten Schlüsselbunde sind auf diesem Gerät verschlüsselt"), "eingerichtet und verschlüsselt");
const l1 = await lager(), t1 = JSON.parse(l1.t); ok(!l1.k.includes("Anna") && !l1.k.includes("S1-anna") && t1.schloesser.map(x => x.art.slice(0, 5)).join() === "fido:,wiede" && t1.schloesser[0].name === "Mein Schlüssel", "im Speicher steht nichts Lesbares mehr; zwei Schlösser: Gerät und Wiederherstellung");
ok(await wt("Sicherheitsschlüssel „Mein Schlüssel“"), "die Ansicht nennt ihn beim Namen"); await w.reload(); ok(await wt("Einmal entsperrt bleiben sie offen"), "neu geladen: gesperrt"); await wk("Fingerabdruck, Windows Hello oder Sicherheitsschlüssel").click(); ok(await wt("Anna"), "mit dem Gerät wieder offen, der Schlüsselbund ist da");
// falsches Gerät, abgebrochen, zweites Gerät, entfernen
await wk("Schützen…").click(); await wk("Fingerabdruck oder Sicherheitsschlüssel dazunehmen…").click(); await wk("Einrichten").click(); ok(await wt("schon eingerichtet"), "dasselbe Gerät noch einmal: abgelehnt");
await cdp.send("WebAuthn.removeVirtualAuthenticator", { authenticatorId: g1 }); const g2 = await geraet({ transport: "internal" }); await w.locator("input[maxlength='40']").last().fill("Handy"); await wk("Einrichten").click(); ok(await wt("Sicherheitsschlüssel „Handy“"), "ein zweites Gerät dazugenommen");
await w.reload(); await wt("Einmal entsperrt"); await wk("Fingerabdruck, Windows Hello oder Sicherheitsschlüssel").click(); ok(await wt("Anna"), "das zweite öffnet allein"); await wk("Schützen…").click(); await wk("„Mein Schlüssel“ entfernen").click(); await wk("„Mein Schlüssel“ wirklich entfernen?").click(); ok(await wt("Gespeichert") && JSON.parse((await lager()).t).schloesser.length === 2, "das erste entfernt");
await wk("Jetzt sperren").click(); ok(await wt("Einmal entsperrt"), "von Hand gesperrt"); await cdp.send("WebAuthn.setUserVerified", { authenticatorId: g2, isUserVerified: false });
await wk("Fingerabdruck, Windows Hello oder Sicherheitsschlüssel").click(); ok(await wt("Abgebrochen, zu lange gewartet") && !(await w.evaluate(() => document.body.innerText)).includes("Anna"), "Finger nicht erkannt: rote Zeile, bleibt gesperrt"); const [fc] = await Promise.all([w.waitForEvent("filechooser"), wk("Wiederherstellungsdatei…").click()]); await fc.setFiles({ name: "w.txt", mimeType: "text/plain", buffer: Buffer.from(wh) }); ok(await wt("Anna"), "auch die Wiederherstellungsdatei öffnet");
ok(!errs.length, "keine JavaScript-Fehler" + (errs.length ? ": " + errs.join(" | ") : "")); await browser.close(); ws.close();
void os;
console.log(fails ? `\n${fails} von ${n} FEHLER` : "\nALLE TESTS BESTANDEN"); process.exit(fails ? 1 : 0);
