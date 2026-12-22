// Baut: dist/Tropfen.plugin.js (BetterDiscord) und dist/vencord/tropfen/ (Vencord-Userplugin)
import { createRequire } from "module"; import fs from "fs"; import path from "path"; import { execFileSync } from "child_process";
import { modul, uebernehmen } from "./build-sprachen.mjs";
const require = createRequire(import.meta.url);
const esbuild = (() => { for (const m of [process.env.ESBUILD, "esbuild", "/opt/npm-tools/node_modules/esbuild"]) { if (!m) continue; try { return require(m); } catch {} } throw new Error("esbuild fehlt – npm install"); })();
const D = path.dirname(new URL(import.meta.url).pathname);
const VERSION = "1.4.10";
uebernehmen(D);
execFileSync("clang", ["--target=wasm32", "-O3", "-nostdlib", "-mbulk-memory", "-Wl,--no-entry", "-Wl,--export-dynamic",
  "-Wl,--initial-memory=1048576", "-Wl,--max-memory=1073741824", "-Wl,-z,stack-size=262144", "-o", `${D}/wasm/tcore.wasm`, `${D}/wasm/tcore.c`]);
const wasmB64 = fs.readFileSync(`${D}/wasm/tcore.wasm`).toString("base64");
const WASM = { __TROPFEN_WASM__: JSON.stringify(wasmB64) };          // Rechenkern fest im Rechen-Teil (src/worker.js kern())
const w = await esbuild.build({ entryPoints: [`${D}/src/worker.js`], define: WASM, bundle: true, format: "iife", write: false, target: "es2020", legalComments: "none", minify: true });
const workerSrc = w.outputFiles[0].text;
const virt = { name: "virt", setup(b) {
  b.onResolve({ filter: /^tropfen:/ }, a => ({ path: a.path, namespace: "virt" }));
  b.onLoad({ filter: /sprachen$/, namespace: "virt" }, () => ({ contents: modul(D), loader: "js" }));
  b.onLoad({ filter: /.*/, namespace: "virt" }, a => ({ contents: "export default " + JSON.stringify(workerSrc) + ";", loader: "js" }));
} };
const META = `/**
 * @name Tropfen
 * @author Tropfen
 * @description Tropfen-Verschlüsselung in Discord: Nachrichten und Dateien mit S1/S2/S3 (kompatibel zur Tropfen-App 3.9), Personen-Schlüsselbunde. Schloss in der Chat-Leiste – Rechtsklick für Einstellungen.
 * @version ${VERSION}
 */
`;
fs.mkdirSync(`${D}/dist/vencord/tropfen`, { recursive: true });
await esbuild.build({ entryPoints: [`${D}/src/bd.js`], bundle: true, format: "iife", globalName: "__TropfenBD", target: "es2020", plugins: [virt],
  outfile: `${D}/dist/Tropfen.plugin.js`, banner: { js: META }, footer: { js: "module.exports = __TropfenBD.default;" }, legalComments: "none", charset: "utf8",
  external: ["fs", "path"], define: { ...WASM, __TROPFEN_PLUGIN_VERSION__: JSON.stringify(VERSION) } });
await esbuild.build({ entryPoints: [`${D}/src/plugin.js`], bundle: true, format: "esm", target: "es2020", plugins: [virt],
  outfile: `${D}/dist/vencord/tropfen/tropfen.js`, legalComments: "none", charset: "utf8",
  define: { ...WASM, __TROPFEN_PLUGIN_VERSION__: JSON.stringify(VERSION) },
  banner: { js: `// Tropfen ${VERSION} – gebaut aus tropfen-discord/src (core.js, plugin.js …); WebAssembly aus wasm/tcore.c\n` } });
for (const f of ["index.ts", "native.ts"]) fs.copyFileSync(`${D}/vencord/tropfen/${f}`, `${D}/dist/vencord/tropfen/${f}`);
for (const f of ["dist/Tropfen.plugin.js", "dist/vencord/tropfen/tropfen.js"]) console.log(f, (fs.statSync(`${D}/${f}`).size / 1024).toFixed(0), "KiB");
