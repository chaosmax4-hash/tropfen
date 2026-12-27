// Alle JS-Prüfungen (Plugin, Web, Erweiterung, Kompatibilität zur App) nacheinander:  npm test
import { spawnSync } from "child_process"; import fs from "fs";
const D = new URL(".", import.meta.url).pathname;
const files = fs.readdirSync(D).filter(f => f.endsWith(".mjs") && !["run_all.mjs", "serve.mjs", "shots_discord.mjs", "shots_web.mjs", "unterschreiben.mjs"].includes(f)).sort();
const bad = [];
for (const f of files) {
  const t = Date.now(), r = spawnSync(process.execPath, [D + f], { encoding: "utf8", timeout: 1800000 });
  const last = ((r.stdout || "").trim().split("\n").pop() || "").slice(0, 90);
  console.log(`${r.status === 0 ? "OK    " : "FEHLER"} ${f.padEnd(20)} ${((Date.now() - t) / 1000).toFixed(1).padStart(6)} s  ${last}`);
  if (r.status !== 0) {
    bad.push(f);
    // Bei Fehlern: die fehlgeschlagenen Punkte und das Ende der Fehlerausgabe zeigen (für GitHub-Prüfungen)
    const fl = (r.stdout || "").split("\n").filter(l => /^FAIL|FEHLER|Error/.test(l)).slice(0, 15);
    const er = (r.stderr || "").trim().split("\n").slice(-15);
    for (const l of [...fl, ...er]) if (l.trim()) console.log("         │ " + l.slice(0, 300));
    if (r.error) console.log("         │ " + r.error.message);
  }
}
console.log(`\n${files.length - bad.length}/${files.length} bestanden` + (bad.length ? ": " + bad.join(", ") : ""));
process.exit(bad.length ? 1 : 0);
