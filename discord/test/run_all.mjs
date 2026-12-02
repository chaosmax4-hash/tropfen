// Alle JS-Prüfungen (Plugin, Web, Erweiterung, Kompatibilität zur App) nacheinander:  npm test
import { spawnSync } from "child_process"; import fs from "fs";
const D = new URL(".", import.meta.url).pathname;
const files = fs.readdirSync(D).filter(f => f.endsWith(".mjs") && !["run_all.mjs", "serve.mjs"].includes(f)).sort();
const bad = [];
for (const f of files) {
  const t = Date.now(), r = spawnSync(process.execPath, [D + f], { encoding: "utf8", timeout: 1800000 });
  const last = ((r.stdout || "").trim().split("\n").pop() || "").slice(0, 90);
  console.log(`${r.status === 0 ? "OK    " : "FEHLER"} ${f.padEnd(20)} ${((Date.now() - t) / 1000).toFixed(1).padStart(6)} s  ${last}`);
  if (r.status !== 0) bad.push(f);
}
console.log(`\n${files.length - bad.length}/${files.length} bestanden` + (bad.length ? ": " + bad.join(", ") : ""));
process.exit(bad.length ? 1 : 0);
