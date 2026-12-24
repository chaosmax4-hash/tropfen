// Live-Link im Plugin (Chromium mit Fake-Mikrofon = WAV einer Live-Funk-Sendung der Tropfen-App):
// Empfang -> Entschlüsseln -> Anzeige; Senden (Live-Funk an alle) -> abgespielter Ton -> Python liest den Ruf.
import { createRequire } from "module"; import { execFileSync } from "child_process"; import fs from "fs";
import { serve } from "./serve.mjs";
const ROOT = new URL("../..", import.meta.url).pathname.replace(/\/$/, "");
const TMPD = (await import("fs")).mkdtempSync((await import("os")).tmpdir() + "/tropfen-test-");
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const ANNA = { id: "kA", name: "Anna", s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7", kalender: null, fingerabdruck: "" };
const WAV = process.env.FUNKWAV || `${TMPD}/funk.wav`;
if (!fs.existsSync(WAV)) execFileSync("python3", [new URL("./py_funkwav.py", import.meta.url).pathname, JSON.stringify(ANNA), "Live-Funk aus der Tropfen-App \u{1F4E1}", WAV]);   // Sendung der App erzeugen
const srv = await serve();
const browser = await chromium.launch({ args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream", `--use-file-for-fake-audio-capture=${WAV}`, "--autoplay-policy=no-user-gesture-required"] });
const ctx = await browser.newContext(); await ctx.grantPermissions(["microphone"]);
const page = await ctx.newPage();
const errs = []; page.on("pageerror", e => errs.push(e.message)); page.on("console", m => { if (m.type() === "error") errs.push(m.text()); });
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
await page.evaluate(async kr => {
  window.TX = [];
  const st = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function (...a) { try { TX.push(Array.from(this.buffer.getChannelData(0))); TX.fs = this.buffer.sampleRate; } catch {} return st.apply(this, a); };
  BdApi.Data.save("Tropfen", "keyrings", [kr]);
  const P = await loadBD(); window.plug = new P(); window.plug.start();
}, ANNA);
await page.waitForSelector(".trpf-livebtn", { timeout: 20000 });
ok(await page.locator(".buttons__x1 > .trpf-livebtn").count() === 1, "Knopf „Live-Link“ in der Chat-Leiste");
await page.click(".trpf-livebtn");
await page.waitForSelector(".trpf-live select");
await page.waitForTimeout(500);
await page.locator(".trpf-live select").first().selectOption("kA");
await page.getByRole("button", { name: "Live starten" }).click();
await page.waitForFunction(() => document.querySelector(".trpf-live .trpf-log").innerText.includes("Live an"), null, { timeout: 30000 });
ok(true, "Live gestartet (Eingang = Fake-Mikrofon, eigener Rechen-Thread)");
await page.waitForFunction(() => document.querySelector(".trpf-live .trpf-log").innerText.includes("Live-Funk aus der Tropfen-App \u{1F4E1}"), null, { timeout: 90000 });
const logTxt = await page.locator(".trpf-live .trpf-log").innerText();
ok(/Live-Funk \(S3 · Anna\)/.test(logTxt), "Live-Funk-Sendung der Tropfen-App empfangen, mit Bund „Anna“ (S3) entschlüsselt und angezeigt");
const lvl = await page.evaluate(() => plug.t._live.running);
ok(lvl, "läuft weiter");
// Senden (nicht verbunden -> Live-Funk an alle)
await page.locator(".trpf-live input[type=text]").fill("Antwort vom Plugin");
await page.locator(".trpf-live input[type=text]").press("Enter");
await page.waitForFunction(() => TX.some(b => b.length > 4 * TX.fs), null, { timeout: 60000 });
// die Bestätigung kommt je nach Station bis zu 1,75 s versetzt (einer → viele) – abwarten, bevor mitgeschnitten wird
await page.waitForFunction(() => document.querySelector(".trpf-live .trpf-log").innerText.includes("Antwort: OK"), null, { timeout: 30000 }).catch(() => {});
await page.waitForTimeout(800);
const tx = await page.evaluate(() => ({ fs: TX.fs, sig: TX.flatMap(b => [...b, ...new Array(TX.fs).fill(0)]) }));
fs.writeFileSync(`${TMPD}/tx.f32`, Buffer.from(Float32Array.from(tx.sig).buffer));
const pr = JSON.parse(execFileSync("python3", ["-c", `
import sys, json, numpy as np
sys.path.insert(0, "${ROOT}")
from tropfen.audio.ofdm import ofdm_rx_all
from tropfen.audio.channeltest import parse_ctrl, ofdm_test_rx
x = np.fromfile("${TMPD}/tx.f32", dtype=np.float32).astype(float)
fr, _e = ofdm_rx_all(x, ${tx.fs})
m = ofdm_test_rx(x, ${tx.fs})
print(json.dumps(dict(ctrl=[parse_ctrl(f["payload"]) for f in fr if f["ptype"] == 6], tests=sorted(m["frames"]))))`]).toString());
ok(pr.ctrl.some(c => c.typ === "ok"), "Automatische Bestätigung („ok“) an die Tropfen-App gesendet – die App liest sie");
ok(pr.ctrl.some(c => c.typ === "ruf") && pr.tests.length === 4, `Eigene Nachricht: Tropfen-App liest den Auto-Rate-Ruf + ${pr.tests.length} Testrahmen`);
await page.locator(".trpf-live").getByRole("button", { name: "Live beenden" }).click();
await page.waitForFunction(() => !plug.t._live.running, null, { timeout: 10000 });
ok(true, "Stop");
await page.screenshot({ path: `${TMPD}/live.png` });
await page.evaluate(() => plug.stop());
ok(await page.evaluate(() => !document.querySelector(".trpf-live,.trpf-livebtn")), "Plugin-Stop räumt das Live-Fenster weg");
ok(!errs.length, "keine Fehler" + (errs.length ? ": " + errs.slice(0, 3).join(" | ") : ""));
await browser.close(); srv.close();
console.log(`\nLive-Link (Oberfläche): ${fails ? fails + " FEHLER" : "ALLE OK"}`); process.exit(fails ? 1 : 0);
