// Baut: dist/Tropfen.plugin.js (BetterDiscord) und dist/vencord/tropfen/ (Vencord-Userplugin)
//   --repo  legt beide zusätzlich an ihren Platz im Repository (npm run build) – von dort nimmt sie das Release
//   --kern  übersetzt vorher den Rechenkern wasm/tcore.c neu (nur nach einer Änderung daran nötig; clang 18)
import { createRequire } from "module"; import fs from "fs"; import path from "path"; import { execFileSync } from "child_process"; import { createHash } from "crypto";
import { modul, uebernehmen } from "./build-sprachen.mjs";
const require = createRequire(import.meta.url);
const esbuild = (() => { for (const m of [process.env.ESBUILD, "esbuild", "/opt/npm-tools/node_modules/esbuild"]) { if (!m) continue; try { return require(m); } catch {} } throw new Error("esbuild fehlt – npm install"); })();
const D = path.dirname(new URL(import.meta.url).pathname);
const VERSION = "1.4.16";
uebernehmen(D);
// Der Rechenkern liegt fertig im Repository: Andere clang-Fassungen ergeben andere Bytes, dann wäre kein Paket mehr nachprüfbar. Dass er
// genau aus tcore.c kommt, prüft GitHub (repro.yml, clang 18.1.3); dass niemand das Übersetzen vergisst, die Prüfsummen daneben.
const KERN = ["wasm/tcore.c", ...["zusatz.h", "zusatz2.h", "sektor.h", "zusatzxts.h"].map(f => "../tropfen/laufwerk/kern/" + f)];        // alle vier stecken auch in der Laufwerks-Bibliothek der App
const kernSumme = KERN.map(f => createHash("sha256").update(fs.readFileSync(`${D}/${f}`, "utf8").replace(/\r\n/g, "\n")).digest("hex") + "  " + f.split("/").pop() + "\n").join("");
if (process.argv.includes("--kern")) {
  execFileSync("clang", ["--target=wasm32", "-O3", "-nostdlib", "-mbulk-memory", "-Wl,--no-entry", "-Wl,--export-dynamic",
    "-Wl,--initial-memory=1048576", "-Wl,--max-memory=1073741824", "-Wl,-z,stack-size=262144", "-o", `${D}/wasm/tcore.wasm`, `${D}/wasm/tcore.c`]);
  fs.chmodSync(`${D}/wasm/tcore.wasm`, 0o644); fs.writeFileSync(`${D}/wasm/tcore.c.sha256`, kernSumme);
} else if (fs.readFileSync(`${D}/wasm/tcore.c.sha256`, "utf8").replace(/\r\n/g, "\n") !== kernSumme) throw new Error("wasm/tcore.c oder eine der Dateien aus tropfen/laufwerk/kern ist geändert – bitte einmal „node build.mjs --kern“ ausführen (clang 18)");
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
if (process.argv.includes("--repo")) for (const f of ["Tropfen.plugin.js", "vencord/tropfen/tropfen.js"]) fs.copyFileSync(`${D}/dist/${f}`, `${D}/${f}`);
for (const f of ["dist/Tropfen.plugin.js", "dist/vencord/tropfen/tropfen.js"]) console.log(f, (fs.statSync(`${D}/${f}`).size / 1024).toFixed(0), "KiB");
