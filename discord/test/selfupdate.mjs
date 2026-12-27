// (3.9.4) Immer aktuell: Selbst-Update des Discord-Plugins (neueste Version aus dem GitHub-Release, nur unterschrieben und mit
// passender Prüfsumme) und die gemeinsamen Hilfsfunktionen (Versionsvergleich, Laden und Prüfen).
import { createRequire } from "module"; import crypto from "crypto"; import fs from "fs";
import { serve } from "./serve.mjs";
import * as U from "../src/selfupdate.js";
import { mitTestSchluessel, n as TEST_N, unterschreiben } from "./unterschreiben.mjs";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const enc = s => new TextEncoder().encode(s), sha = b => crypto.createHash("sha256").update(b).digest("hex");

// ---- Hilfsfunktionen (Node)
ok(U.vcmp("1.4.10", "1.4.9") === 1 && U.vcmp("3.9.3", "3.9.3") === 0 && U.vcmp("3.9", "3.9.1") === -1, "Versionsvergleich (1.4.10 > 1.4.9)");
const FILE = enc("/**\n * @name Tropfen\n * @version 9.9.9\n */\nmodule.exports = class {};\n");
const web = (map) => async (m, u) => (u in map ? { status: 200, body: map[u] } : { status: 404, body: enc("") });
const DL = "https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/", P = "Tropfen.plugin.js", LISTE = unterschreiben("9.9.9", { [P]: FILE });
const rel = (...namen) => ({ tag_name: "v9.9.9", assets: namen.map(name => ({ name, browser_download_url: DL + name, digest: "sha256:" + sha(FILE) })) });
const got = await U.fetchVerified(web({ [DL + P]: FILE, [DL + "UNTERSCHRIFT.txt"]: LISTE }), rel(P, "UNTERSCHRIFT.txt"), P, TEST_N);
ok(U.pluginVersionOf(new TextDecoder().decode(got)) === "9.9.9", "unterschrieben und Prüfsumme passt: übernommen");
for (const [name, seite, r, grund] of [["veränderte Datei", { [DL + P]: enc("böse"), [DL + "UNTERSCHRIFT.txt"]: LISTE }, rel(P, "UNTERSCHRIFT.txt"), /Prüfsumme/],
  ["ohne Unterschrift, nur mit GitHubs Prüfsumme", { [DL + P]: FILE }, rel(P), /noch nicht unterschrieben/],
  ["fremde Adresse", {}, { tag_name: "v9.9.9", assets: [{ name: P, browser_download_url: "https://evil.example.com/p.js" }] }, /fehlt/]])
  try { await U.fetchVerified(web(seite), r, P, TEST_N); ok(false, name); } catch (e) { ok(grund.test(e.message), name + ": abgelehnt"); }

// ---- Plugin im Browser (BetterDiscord-Attrappe): lädt, prüft und schreibt die neue Datei
const srv = await serve({ "/Tropfen.plugin.js": mitTestSchluessel(fs.existsSync("dist/Tropfen.plugin.js") ? "dist/Tropfen.plugin.js" : "Tropfen.plugin.js") });
const browser = await chromium.launch();
const page = await browser.newPage();
const errs = []; page.on("pageerror", e => errs.push(e.message));
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
const res = await page.evaluate(async ({ file, liste, dl }) => {
  window.WRITES = [];
  window.require = n => ({ fs: { writeFileSync: (p, b) => WRITES.push([p, new TextDecoder().decode(b)]), renameSync: (a, b) => WRITES.push(["mv", a, b]) },
    path: { join: (...a) => a.join("/") } })[n];
  BdApi.Plugins = { folder: "/bd/plugins", get: () => ({ filename: "Tropfen.plugin.js" }) };
  let good = true;
  BdApi.Net.fetch = async (u) => {
    if (new URL(u).hostname === "api.github.com") return new Response(JSON.stringify({ tag_name: "v9.9.9", assets: ["Tropfen.plugin.js", "UNTERSCHRIFT.txt"].map(name => ({ name, browser_download_url: dl + name })) }), { status: 200 });
    if (u === dl + "UNTERSCHRIFT.txt") return new Response(liste, { status: 200 });
    if (u === dl + "Tropfen.plugin.js") return new Response(good ? file : file + "//manipuliert", { status: 200 });
    return new Response("", { status: 404 });
  };
  const P = await loadBD(); window.plug = new P(); window.plug.start();
  for (let i = 0; i < 100 && !plug.t._engine.mode; i++) await new Promise(r => setTimeout(r, 100));
  await plug.t._autoUpdate(true);
  const first = WRITES.slice();
  good = false; WRITES.length = 0;
  await plug.t._autoUpdate(true);
  return { first, bad: WRITES.length, toasts: [...document.querySelectorAll(".trpf-toast")].map(t => t.textContent).join(" | ") };
}, { file: new TextDecoder().decode(FILE), liste: new TextDecoder().decode(LISTE), dl: DL });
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
