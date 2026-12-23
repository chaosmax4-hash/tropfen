// Plugin 1.4: Hinweis beim ersten Start, farbiger Rand + Stufe, Zeichenlimit automatisch (Nitro), Discord-Audiofilter
// beim Live-Start aus und beim Stopp wieder an.
import { createRequire } from "module";
import { serve } from "./serve.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const srv = await serve();
const browser = await chromium.launch({ args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", "--autoplay-policy=no-user-gesture-required"] });
const ctx = await browser.newContext(); await ctx.grantPermissions(["microphone"]);
const page = await ctx.newPage();
const errs = []; page.on("pageerror", e => errs.push(e.message));
await page.addInitScript(() => { window.FRESH = true; });
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
await page.evaluate(async () => {
  window.AUD = { echo: true, noise: true, krisp: true, agc: true, input: "mic1", calls: [] };
  Object.assign(Flux, {
    setInputDevice: id => { AUD.calls.push("in=" + id); AUD.input = id; },
    setEchoCancellation: v => { AUD.calls.push("echo=" + v); AUD.echo = v; }, setNoiseSuppression: v => { AUD.noise = v; },
    setNoiseCancellation: v => { AUD.krisp = v; }, setAutomaticGainControl: v => { AUD.agc = v; },
  });
  window.MediaEngineStore = { getInputDevices: () => ({ a: { id: "mic1", name: "Mikrofon" }, b: { id: "cab", name: "CABLE Output (VB-Audio)" } }),
    getEchoCancellation: () => AUD.echo, getNoiseSuppression: () => AUD.noise, getNoiseCancellation: () => AUD.krisp,
    getAutomaticGainControl: () => AUD.agc, getInputDeviceId: () => AUD.input };
  const P = await loadBD(); window.plug = new P(); window.plug.start();
});
await page.waitForSelector(".trpf-bg", { timeout: 20000 });
const nt = await page.locator(".trpf-bg").innerText();
ok(/Willkommen bei Tropfen/.test(nt) && /drei Schritten/.test(nt), "erster Start: Willkommen mit den drei Schritten");
ok(/Discord erlaubt veränderte Programme/.test(nt) && /öffentlich/.test(nt) && /nicht von unabhängigen Fachleuten/.test(nt) && /Amateurfunk/.test(nt) && /Gesetze zu Verschlüsselung/.test(nt), "… und den Hinweisen (Discord-Regeln, Standard-Schlüssel, kein Audit, Funk, Gesetze)");
await page.getByText("Später", { exact: true }).click();
ok(await page.evaluate(() => BdApi.Data.load("Tropfen", "settings").notice === 1), "„Später“ wird gemerkt (kommt nicht wieder)");

// Rand + Stufe
await page.click(".trpf-btn:not(.trpf-livebtn)");
await page.waitForTimeout(300);
const rim = await page.evaluate(() => { const f = document.querySelector(".trpf-rim"); return f ? [f.className, f.dataset.trpfRim] : null; });
ok(rim && /trpf-rim3/.test(rim[0]) && /S3/.test(rim[1]), "Schloss an: farbiger Rand ums Eingabefeld mit „S3 · Bund“ " + JSON.stringify(rim));
await page.click(".trpf-btn:not(.trpf-livebtn)");
await page.waitForTimeout(300);
ok(await page.locator(".trpf-rim").count() === 0, "Schloss aus: Rand weg");

// Zeichenlimit automatisch
const parts = async premium => page.evaluate(async p => {
  UserStore.getCurrentUser = () => ({ id: "me", premiumType: p });
  const before = LOG.sent.length;
  const cid = SelectedChannelStore.getChannelId();
  await MessageActions.sendMessage(cid, { content: "x".repeat(1200) });
  await new Promise(r => setTimeout(r, 200));
  return LOG.sent.length - before;
}, premium);
await page.evaluate(() => { const s = BdApi.Data.load("Tropfen", "settings"); s.stage = 2; BdApi.Data.save("Tropfen", "settings", s); });
await page.evaluate(() => { plug.stop(); plug.start(); });
await page.waitForSelector(".trpf-btn:not(.trpf-livebtn)", { timeout: 20000 });
await page.click(".trpf-btn:not(.trpf-livebtn)");
await page.waitForTimeout(300);
const n2000 = await parts(0); const n4000 = await parts(2);
ok(n2000 >= 2 && n4000 * 2 <= n2000 + 1, `automatisch: ohne Nitro ${n2000} Nachrichten, mit Nitro nur ${n4000} (4000 Zeichen)`);

// Audiofilter beim Live-Start aus, beim Stopp zurück
await page.click(".trpf-livebtn");
await page.waitForSelector(".trpf-live select"); await page.waitForTimeout(500);
await page.getByRole("button", { name: "Live starten" }).click();
await page.waitForFunction(() => document.querySelector(".trpf-live .trpf-log").innerText.includes("Live an –"), null, { timeout: 30000 });
await page.waitForTimeout(300);
const during = await page.evaluate(() => ({ ...AUD, log: document.querySelector(".trpf-live .trpf-log").innerText.slice(0, 400) }));
ok(!during.echo && !during.noise && !during.krisp && !during.agc && during.input === "cab", "Live-Start: Echo/Rauschen/Krisp/Verstärkung aus, Eingang = CABLE Output " + JSON.stringify(during));
// Signal-Ampel + Details, Übertragung mit Balken/Restzeit/Kurve und Meldung bei Fertig (Ereignisse direkt eingespeist;
// echte Pegel-Meldungen des Rechen-Threads kommen alle 0,25 s dazwischen – deshalb in einem Schritt prüfen)
const sigRes = await page.evaluate(() => {
  const L = plug.t._live, pts = []; for (let i = 0; i < 64; i++) pts.push((i % 4) - 1.5, ((i >> 2) % 4) - 1.5);
  for (let i = 0; i < 5; i++) L._onLive(["ev", "pegel", { db: -20, status: { zustand: "verbunden", snr_db: 16 + i, kbps: 7 + i / 10, reserve: 5 }, konst: { b: 4, pts } }]);
  const txt = document.querySelector(".trpf-sigbox").innerText;
  [...document.querySelectorAll(".trpf-sigbox button")].find(b => /Details/.test(b.textContent)).click();
  return { txt, svg: document.querySelectorAll(".trpf-sigd svg").length, cv: document.querySelectorAll(".trpf-sigd canvas.trpf-const").length };
});
ok(/Signal gut/.test(sigRes.txt) && /Reserve 5,0 dB/.test(sigRes.txt), "Signalanzeige: Signal gut · Reserve – " + sigRes.txt.replace(/\n/g, " "));
ok(sigRes.svg === 2 && sigRes.cv === 1, "Details: Kurven SNR + Tempo und Konstellation");
await page.evaluate(() => plug.t._live._onLive(["ev", "link_fortschritt", { richtung: "aus", tid: 7, fertig: 0, gesamt: 100, name: "foto.jpg", art: "datei", groesse: 500000 }]));
await page.waitForTimeout(300);
await page.evaluate(() => plug.t._live._onLive(["ev", "link_fortschritt", { richtung: "aus", tid: 7, fertig: 20, gesamt: 100, name: "foto.jpg", art: "datei", groesse: 500000 }]));
await page.waitForTimeout(300);
await page.evaluate(() => plug.t._live._onLive(["ev", "link_fortschritt", { richtung: "aus", tid: 7, fertig: 40, gesamt: 100, name: "foto.jpg", art: "datei", groesse: 500000 }]));
const xf = await page.locator(".trpf-xf").innerText();
ok(/foto\.jpg/.test(xf) && /40 %/.test(xf) && /noch /.test(xf) && /\/s/.test(xf) && await page.locator(".trpf-xf svg").count() === 1, "Übertragung: Balken 40 %, Tempo, Restzeit, Kurve – " + xf.replace(/\n/g, " "));
await page.evaluate(() => { document.querySelector(".trpf-live").style.display = "none"; plug.t._live._onLive(["ev", "link_fortschritt", { richtung: "aus", tid: 7, fertig: 100, gesamt: 100, name: "foto.jpg", art: "datei", groesse: 500000 }]); });
ok(/Gesendet: „foto\.jpg“/.test(await page.locator(".trpf-toast").innerText()), "fertig: Meldung „Gesendet: „foto.jpg““ (Fenster zu, Name in Anführungszeichen)");
await page.evaluate(() => { document.querySelector(".trpf-live").style.display = ""; });
await page.getByRole("button", { name: "Live beenden" }).click();
await page.waitForFunction(() => !plug.t._live.running, null, { timeout: 10000 });
const after = await page.evaluate(() => ({ ...AUD, calls: undefined }));
ok(after.echo && after.noise && after.krisp && after.agc && after.input === "mic1", "Live-Stopp: alle Discord-Einstellungen wie vorher " + JSON.stringify(after));
ok(!errs.length, "keine Fehler im Browser " + errs.join(" | "));
await browser.close(); srv.close();
console.log(fails ? `\n${fails} FEHLER` : "\nalle 1.4-Prüfungen bestanden"); process.exit(fails ? 1 : 0);
