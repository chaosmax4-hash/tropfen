// (3.9.4) Immer aktuell: Selbst-Update des Discord-Plugins (neueste Version aus dem GitHub-Release, nur mit passender
// Prüfsumme) und die gemeinsamen Hilfsfunktionen (Versionsvergleich, Prüfsummen aus SHA256SUMS bzw. GitHub-digest).
import { createRequire } from "module"; import crypto from "crypto";
import { serve } from "./serve.mjs";
import * as U from "../src/selfupdate.js";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const enc = s => new TextEncoder().encode(s), sha = b => crypto.createHash("sha256").update(b).digest("hex");

// ---- Hilfsfunktionen (Node)
ok(U.vcmp("1.4.10", "1.4.9") === 1 && U.vcmp("3.9.3", "3.9.3") === 0 && U.vcmp("3.9", "3.9.1") === -1, "Versionsvergleich (1.4.10 > 1.4.9)");
const FILE = enc("/**\n * @name Tropfen\n * @version 9.9.9\n */\nmodule.exports = class {};\n");
const web = (map) => async (m, u) => (u in map ? { status: 200, body: map[u] } : { status: 404, body: enc("") });
const rel = (digest) => ({ tag_name: "v9.9.9", assets: [
  { name: "Tropfen.plugin.js", browser_download_url: "https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/plugin", ...(digest ? { digest } : {}) },
  { name: "SHA256SUMS.txt", browser_download_url: "https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/sums" }] });
let got = await U.fetchVerified(web({ "https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/plugin": FILE }), rel("sha256:" + sha(FILE)), "Tropfen.plugin.js");
ok(U.pluginVersionOf(new TextDecoder().decode(got)) === "9.9.9", "geprüft über die von GitHub gemeldete sha256");
got = await U.fetchVerified(web({ "https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/plugin": FILE, "https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/sums": enc(`${sha(FILE)}  Tropfen.plugin.js\n`) }), rel(null), "Tropfen.plugin.js");
ok(got.length === FILE.length, "geprüft über SHA256SUMS.txt");
try { await U.fetchVerified(web({ "https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/plugin": enc("böse") }), rel("sha256:" + sha(FILE)), "Tropfen.plugin.js"); ok(false, "falsch"); }
catch (e) { ok(/Prüfsumme/.test(e.message), "veränderte Datei wird abgelehnt"); }
try { await U.fetchVerified(web({}), { assets: [{ name: "Tropfen.plugin.js", browser_download_url: "https://evil.example.com/p.js" }] }, "Tropfen.plugin.js"); ok(false, "fremd"); }
catch (e) { ok(/fehlt/.test(e.message), "fremde Adresse wird nicht geladen"); }

// ---- Plugin im Browser (BetterDiscord-Attrappe): lädt, prüft und schreibt die neue Datei
const srv = await serve();
const browser = await chromium.launch();
const page = await browser.newPage();
const errs = []; page.on("pageerror", e => errs.push(e.message));
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
const res = await page.evaluate(async ({ file, digest }) => {
  window.WRITES = [];
  window.require = n => ({ fs: { writeFileSync: (p, b) => WRITES.push([p, new TextDecoder().decode(b)]), renameSync: (a, b) => WRITES.push(["mv", a, b]) },
    path: { join: (...a) => a.join("/") } })[n];
  BdApi.Plugins = { folder: "/bd/plugins", get: () => ({ filename: "Tropfen.plugin.js" }) };
  let good = true;
  BdApi.Net.fetch = async (u) => {
    if (new URL(u).hostname === "api.github.com") return new Response(JSON.stringify({ tag_name: "v9.9.9", assets: [{ name: "Tropfen.plugin.js", browser_download_url: "https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/plugin", digest }] }), { status: 200 });
    if (u === "https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/plugin") return new Response(good ? file : file + "//manipuliert", { status: 200 });
    return new Response("", { status: 404 });
  };
  const P = await loadBD(); window.plug = new P(); window.plug.start();
  for (let i = 0; i < 100 && !plug.t._engine.mode; i++) await new Promise(r => setTimeout(r, 100));
  await plug.t._autoUpdate(true);
  const first = WRITES.slice();
  good = false; WRITES.length = 0;
  await plug.t._autoUpdate(true);
  return { first, bad: WRITES.length, toasts: [...document.querySelectorAll(".trpf-toast")].map(t => t.textContent).join(" | ") };
}, { file: new TextDecoder().decode(FILE), digest: "sha256:" + sha(FILE) });
ok(res.first.length === 2 && res.first[0][0] === "/bd/plugins/Tropfen.plugin.js.neu" && /@version 9\.9\.9/.test(res.first[0][1]) && res.first[1][2] === "/bd/plugins/Tropfen.plugin.js",
  "BetterDiscord: neue Version geladen, geprüft und an ihren Platz geschrieben");
ok(res.bad === 0 && /Prüfsumme/.test(res.toasts), "manipulierte Datei: nichts geschrieben, Meldung");
ok(!errs.length, "keine Seitenfehler " + errs.slice(0, 2).join(" | "));
await browser.close(); srv.close();
// (3.9.7, Grok C-21) nur dieses Repository; Versionsnummer geprüft
ok(U.erlaubt("https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/Tropfen.plugin.js") && !U.erlaubt("https://github.com/boese/tropfen/releases/download/v9/x")
   && !U.erlaubt("https://objects.githubusercontent.com/x"), "nur Downloads aus diesem Repository (Besitzer/Name fest)");
ok(U.VERSION_RX.test("v3.9.8") && !U.VERSION_RX.test("v9.9.9-boese") && !U.VERSION_RX.test("v../x"), "Versionsnummer muss eine Zahlenfolge sein");
console.log(fails ? `${fails} FEHLER` : "Selbst-Update: ALLE OK"); process.exit(fails ? 1 : 0);
