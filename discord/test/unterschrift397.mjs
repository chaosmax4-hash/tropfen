// (3.9.7) Unterschriebene Updates in Plugin/Web/Erweiterung: dieselben festen Fälle wie tests/test_unterschrift397.py und die
// Regel „einmal unterschrieben, immer unterschrieben“ in fetchVerified; im Plugin wird das gemerkt und eine falsche
// Unterschrift auch beim stillen Prüfen gemeldet.
import { createRequire } from "module"; import crypto from "crypto"; import fs from "fs"; import path from "path";
import { serve } from "./serve.mjs";
import { fetchVerified } from "../src/selfupdate.js"; import { N, unterschriftLesen } from "../src/unterschrift.js";
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const D = path.dirname(new URL(import.meta.url).pathname), V = JSON.parse(fs.readFileSync(path.join(D, "..", "..", "tests", "vectors", "unterschrift397.json"), "utf8"));
const enc = s => new TextEncoder().encode(s), sha = b => crypto.createHash("sha256").update(b).digest("hex");
const wirft = async f => { try { await f(); return null; } catch (e) { return e; } };
const daten = {};
for (const f of V.faelle) {
  const b = daten[f.name] = f.gross ? new Uint8Array(70000).fill(120) : new Uint8Array(Buffer.from(f.daten, "base64"));
  if (f.soll) ok(JSON.stringify(Object.fromEntries(await unterschriftLesen(b, f.version, V.n))) === JSON.stringify(f.soll), "angenommen: " + f.name);
  else { const e = await wirft(() => unterschriftLesen(b, f.version, V.n)); ok(e?.unterschriftFalsch === true, "abgelehnt: " + f.name + (e?.unterschriftFalsch ? "" : ` (${e})`)); }
}
ok((await wirft(() => unterschriftLesen(daten["gültig"], "9.9.9")))?.unterschriftFalsch && N.length === 768, "mit dem echten Tropfen-Schlüssel gilt die Test-Unterschrift nicht");

const P = "Tropfen.plugin.js", BASIS = "https://github.com/chaosmax4-hash/tropfen/releases/download/v9.9.9/";
const rel = (dateien, sig, digest = true) => { const inhalt = { ...dateien, "SHA256SUMS.txt": enc(Object.entries(dateien).map(([n, b]) => `${sha(b)}  ${n}\n`).join("")), ...(sig ? { "UNTERSCHRIFT.txt": sig } : {}) }, geladen = [];
  return [async (m, u) => { const n = u.slice(BASIS.length); geladen.push(n); return n in inhalt ? { status: 200, body: inhalt[n] } : { status: 404, body: enc("") }; },
    { tag_name: "v9.9.9", assets: Object.entries(inhalt).map(([name, b]) => ({ name, browser_download_url: BASIS + name, ...(digest ? { digest: "sha256:" + sha(b) } : {}) })) }, geladen]; };
const echt = { [P]: enc(P) }, boese = { [P]: enc("boese") };                  // Inhalt = eigener Name, so steht die Prüfsumme in der Liste
const holen = (r, merk) => fetchVerified(r[0], r[1], P, merk, V.n);
const merk = {};
ok((await holen(rel(echt), merk)).length === P.length && !merk.unterschrieben, "ohne Unterschrift, noch nie eine gesehen: wie bisher");
ok((await holen(rel(echt, daten["gültig"]), merk)).length === P.length && merk.unterschrieben === true, "gültige Unterschrift: übernommen und gemerkt");
for (const [name, r] of [["ohne Unterschrift, mit GitHubs digest", rel(boese)], ["ohne Unterschrift, mit SHA256SUMS.txt", rel(boese, null, false)]]) ok(/noch nicht unterschrieben/.test((await wirft(() => holen(r, merk)))?.message) && !r[2].includes(P), `danach ${name}: nicht einmal geladen`);
ok(/Prüfsumme stimmt nicht/.test((await wirft(() => holen(rel(boese, daten["gültig"]), {})))?.message), "Datei samt GitHub-digest ausgetauscht, alte Unterschrift daneben: abgelehnt");
const neu = {}; ok((await wirft(() => holen(rel(boese, daten["Prüfsumme geändert"]), neu)))?.unterschriftFalsch && !neu.unterschrieben, "gefälschte Liste: abgelehnt, auch beim allerersten Mal");

// ---- Plugin (BetterDiscord-Attrappe) mit dem echten Schlüssel: Test-Unterschrift = falsche Unterschrift
const srv = await serve(), browser = await chromium.launch(), page = await browser.newPage(), errs = []; page.on("pageerror", e => errs.push(e.message));
await page.goto(`http://127.0.0.1:${srv.address().port}/`);
const lauf = merkt => page.evaluate(async ({ basis, dateien, merkt }) => {
  window.WRITES = []; const bytes = b => Uint8Array.from(atob(b), c => c.charCodeAt(0));
  window.require = n => ({ fs: { writeFileSync: p => WRITES.push(p), renameSync: () => WRITES.push("mv") }, path: { join: (...a) => a.join("/") } })[n];
  BdApi.Plugins = { folder: "/bd/plugins", get: () => ({ filename: "Tropfen.plugin.js" }) };
  const namen = Object.keys(dateien).filter(n => !merkt || n !== "UNTERSCHRIFT.txt");
  BdApi.Net.fetch = async u => new URL(u).hostname === "api.github.com" ? new Response(JSON.stringify({ tag_name: "v9.9.9", assets: namen.map(name => ({ name, browser_download_url: basis + name })) })) : new Response(bytes(dateien[u.slice(basis.length)]));
  window.plug?.stop?.(); document.querySelectorAll(".trpf-toast").forEach(x => x.remove());
  BdApi.Data.save("Tropfen", "settings", { notice: 1, updUnterschrieben: merkt });
  const P = await loadBD(); window.plug = new P(); window.plug.start();
  for (let i = 0; i < 100 && !plug.t._engine.mode; i++) await new Promise(r => setTimeout(r, 100));
  await plug.t._autoUpdate(merkt); return { geschrieben: WRITES.length, text: [...document.querySelectorAll(".trpf-toast")].map(t => t.textContent).join(" | ") };
}, { basis: BASIS, merkt, dateien: Object.fromEntries(Object.entries({ [P]: enc("/**\n * @version 9.9.9\n */"), "SHA256SUMS.txt": enc(`${sha(enc("/**\n * @version 9.9.9\n */"))}  ${P}\n`), "UNTERSCHRIFT.txt": daten["gültig"] }).map(([n, b]) => [n, Buffer.from(b).toString("base64")])) });
let r = await lauf(false); ok(r.geschrieben === 0 && /Unterschrift stimmt nicht/.test(r.text), "Plugin: falsche Unterschrift – nichts geschrieben, Meldung auch beim stillen Prüfen" + (r.geschrieben ? JSON.stringify(r) : ""));
r = await lauf(true); ok(r.geschrieben === 0 && /noch nicht unterschrieben/.test(r.text), "Plugin: hat es einmal eine Unterschrift gesehen, übernimmt es nichts ohne " + (r.geschrieben ? JSON.stringify(r) : ""));
ok(!errs.length, "keine Fehler " + errs.join(" | "));
await browser.close(); srv.close();
console.log(fails ? `\n${fails} FEHLER` : "\nALLE OK"); process.exit(fails ? 1 : 0);
