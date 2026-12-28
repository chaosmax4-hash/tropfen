// Baut die Web-App (PWA + Demo, für GitHub Pages) nach ../web und die Browser-Erweiterung nach ../browser-extension
// (Chrome/Edge/Firefox, Manifest V3) – aus denselben Quellen wie das Discord-Plugin (src/core.js, src/sync.js …).
import { createRequire } from "module"; import fs from "fs"; import path from "path";
import { modul, uebernehmen } from "./build-sprachen.mjs";
const require = createRequire(import.meta.url);
const esbuild = (() => { for (const m of [process.env.ESBUILD, "esbuild", "/opt/npm-tools/node_modules/esbuild"]) { if (!m) continue; try { return require(m); } catch {} } throw new Error("esbuild fehlt – npm install"); })();
const D = path.dirname(new URL(import.meta.url).pathname);
const OUT = process.argv[2] || `${D}/out`;
const WEB_VERSION = "1.0.16";
uebernehmen(D);
const PLUGIN_VERSION = (fs.readFileSync(`${D}/build.mjs`, "utf8").match(/const VERSION = "([\d.]+)"/) || [])[1] || "0";
const wasmB64 = fs.readFileSync(`${D}/wasm/tcore.wasm`).toString("base64");
const WASM = { __TROPFEN_WASM__: JSON.stringify(wasmB64) };          // Rechenkern fest im Rechen-Teil (src/worker.js kern())
const w = await esbuild.build({ entryPoints: [`${D}/src/worker.js`], define: WASM, bundle: true, format: "iife", write: false, target: "es2020", legalComments: "none", minify: true });
const virt = { name: "virt", setup(b) {
  b.onResolve({ filter: /^tropfen:/ }, a => ({ path: a.path, namespace: "virt" }));
  b.onLoad({ filter: /sprachen$/, namespace: "virt" }, () => ({ contents: modul(D), loader: "js" }));
  b.onLoad({ filter: /.*/, namespace: "virt" }, a => ({ contents: "export default " + JSON.stringify(w.outputFiles[0].text) + ";", loader: "js" }));
} };
const banner = { js: `// Tropfen Web ${WEB_VERSION} – gebaut aus github.com/chaosmax4-hash/tropfen (discord/src, discord/web-src); MIT-Lizenz` };
// Web-App
const web = `${OUT}/web`; fs.mkdirSync(web, { recursive: true });
await esbuild.build({ entryPoints: [`${D}/web-src/entry.js`], bundle: true, format: "iife", globalName: "Tropfen", target: "es2020", plugins: [virt], define: { ...WASM, __TROPFEN_WEB_VERSION__: JSON.stringify(WEB_VERSION) },
  outfile: `${web}/app.js`, legalComments: "none", charset: "utf8", minify: true, banner });
for (const f of ["index.html", "demo.html", "style.css", "icon.svg", "icon192.png", "icon512.png", "manifest.webmanifest"]) fs.copyFileSync(`${D}/web-src/${f}`, `${web}/${f}`);
// (20) reproduzierbar: Cache-Version = Prüfsumme der Dateien statt Uhrzeit
const hash = require("crypto").createHash("sha256");
for (const f of ["app.js", "index.html", "demo.html", "style.css", "manifest.webmanifest"]) hash.update(fs.readFileSync(`${web}/${f}`));
fs.writeFileSync(`${web}/sw.js`, fs.readFileSync(`${D}/web-src/sw.js`, "utf8").replace("__VER__", WEB_VERSION + "-" + hash.digest("hex").slice(0, 10)));
// Browser-Erweiterung
const ext = `${OUT}/browser-extension`; fs.mkdirSync(ext, { recursive: true });
await esbuild.build({ entryPoints: [`${D}/ext-src/panel-init.js`], bundle: true, format: "iife", target: "es2020", plugins: [virt], define: { ...WASM, __TROPFEN_WEB_VERSION__: JSON.stringify(WEB_VERSION) },
  outfile: `${ext}/panel.js`, legalComments: "none", charset: "utf8", minify: true, banner });
await esbuild.build({ entryPoints: [`${D}/ext-src/engine-frame.js`], bundle: true, format: "iife", target: "es2020", outfile: `${ext}/engine-frame.js`, legalComments: "none", charset: "utf8" });
await esbuild.build({ entryPoints: [`${D}/ext-src/chat-frame.js`], bundle: true, format: "iife", target: "es2020", plugins: [virt], define: WASM,
  outfile: `${ext}/chat-frame.js`, legalComments: "none", charset: "utf8", minify: true, banner });
for (const f of ["panel.html", "chat.html", "content.js", "chats.js", "background.js", "discord-bridge.js", "engine.html"]) fs.copyFileSync(`${D}/ext-src/${f}`, `${ext}/${f}`);
fs.rmSync(`${ext}/_locales`, { recursive: true, force: true }); fs.cpSync(`${D}/ext-src/_locales`, `${ext}/_locales`, { recursive: true });   // Name, Beschreibung, Rechtsklick, Schloss
// (3.9.6) Discord im Browser: Tropfen-Plugin als Seiten-Skript + Rechen-Thread als eigene Datei (Erweiterungs-Regeln erlauben kein blob:)
await esbuild.build({ entryPoints: [`${D}/ext-src/discord-main.js`], bundle: true, format: "iife", target: "es2020", plugins: [virt],
  outfile: `${ext}/discord-main.js`, legalComments: "none", charset: "utf8", minify: true, banner,
  define: { ...WASM, __TROPFEN_PLUGIN_VERSION__: JSON.stringify(PLUGIN_VERSION) } });
fs.writeFileSync(`${ext}/worker.js`, w.outputFiles[0].text);
for (const f of ["style.css", "icon.svg"]) fs.copyFileSync(`${D}/web-src/${f}`, `${ext}/${f}`);
for (const n of [16, 32, 48, 128]) if (fs.existsSync(`${D}/ext-src/icon${n}.png`)) fs.copyFileSync(`${D}/ext-src/icon${n}.png`, `${ext}/icon${n}.png`);
const man = JSON.parse(fs.readFileSync(`${D}/ext-src/manifest.json`, "utf8")); man.version = WEB_VERSION;
fs.writeFileSync(`${ext}/manifest.json`, JSON.stringify(man, null, 2) + "\n");
// Firefox: eigenes Manifest (Hintergrund als Skript, Add-on-ID)
const ff = { ...man, background: { scripts: ["background.js"] }, browser_specific_settings: { gecko: { id: "tropfen@chaosmax4-hash.github.io", strict_min_version: "128.0", data_collection_permissions: { required: ["none"] } } } };
fs.writeFileSync(`${ext}/manifest.firefox.json`, JSON.stringify(ff, null, 2) + "\n");
for (const f of ["web/app.js", "browser-extension/panel.js", "browser-extension/discord-main.js"]) console.log(f, (fs.statSync(`${OUT}/${f}`).size / 1024).toFixed(0), "KiB");
