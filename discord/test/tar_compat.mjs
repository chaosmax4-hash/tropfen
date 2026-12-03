// tarBuild (JS) <-> Python tarfile: Unicode-/lange Namen, leere Ordner und Dateien
import fs from "fs"; import { execFileSync } from "child_process";
import * as T from "../src/core.js";
const TMPD = (await import("fs")).mkdtempSync((await import("os")).tmpdir() + "/tropfen-test-");
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
const files = [{ path: "Fotos Ü/a.txt", data: T.utf8("eins") }, { path: "Fotos Ü/" + "ä".repeat(70) + "/😀 Bild.bin", data: new Uint8Array(70000).fill(7) }, { path: "Fotos Ü/leer.txt", data: new Uint8Array(0) }];
const tar = T.tarBuild(files, [{ path: "Fotos Ü" }, { path: "Fotos Ü/" + "ä".repeat(70) }, { path: "Fotos Ü/leerer Ordner" }]);
fs.writeFileSync(`${TMPD}/js.tar`, tar);
const r = JSON.parse(execFileSync("python3", ["-c", `import tarfile,json; t=tarfile.open('${TMPD}/js.tar'); print(json.dumps([[m.name,m.size,m.isdir()] for m in t]))`]).toString());
const ok = r.length === 6 && r.some(x => x[0] === "Fotos Ü/" + "ä".repeat(70) + "/😀 Bild.bin" && x[1] === 70000) && r.some(x => x[0] === "Fotos Ü/leerer Ordner" && x[2]) && r.some(x => x[0] === "Fotos Ü/leer.txt" && x[1] === 0);
console.log((ok ? "PASS" : "FAIL") + " tarBuild: Python liest Unicode-/lange Namen, leere Ordner/Dateien " + JSON.stringify(r.map(x => x[0].length)));
process.exit(ok ? 0 : 1);
