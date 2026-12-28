// 3.9.7: „Was gehört zu diesem Schlüsselbund?“ in Web-App und Discord – mit Dateien aus der App
import { createRequire } from "module"; import { execFileSync } from "child_process"; import fs from "fs"; import os from "os"; import path from "path"; import { serve, webserver } from "./serve.mjs";
const D = path.dirname(new URL(import.meta.url).pathname), ROOT = path.resolve(D, "../.."), OUT = fs.existsSync(`${D}/../out/web`) ? `${D}/../out` : ROOT, require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })(); let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const O = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "suchen")), "akten"); fs.mkdirSync(path.join(O, "2025"), { recursive: true });
execFileSync("python3", ["-c", `
import os, sys; sys.path.insert(0, ${JSON.stringify(ROOT)}); sys.path.append(${JSON.stringify(ROOT + "/tests/stubs_full")})
from tropfen.core import filecrypt as F
from tropfen.core.keys import parse_extra
from tropfen.laufwerk import datei
O = sys.argv[1]; A, B = ("Anna-S1 mit Wolke 7", "Kätzchen und Treppe 2", "drei mal Drei mit Geige", parse_extra("wolke")), ("B1x lang genug", "B2x lang genug", "B3x lang genug", None)
def leg(n, b): p = os.path.join(O, "..", n); open(p, "wb").write(b); return p
F.encrypt_file(leg("a.txt", b"eins"), os.path.join(O, "a.txt.trpf"), *A); F.encrypt_file(leg("b.txt", b"zwei"), os.path.join(O, "2025", "b.txt.trpf"), *B); F.encrypt_file(leg("c.txt", b"drei"), os.path.join(O, "2025", "beide.trpf"), *B, mehr=[A], schutz=1)
F.encrypt_file(leg("g.bin", os.urandom(300000)), os.path.join(O, "gross.trpf"), *A, teile=100000); open(os.path.join(O, "kaputt.trpf"), "wb").write(b"TRPF" + os.urandom(3000)); open(os.path.join(O, "brief.txt"), "w").write("nichts")
datei.neu(os.path.join(O, "2025", "a.tlw"), 70 << 20, "a", dict(name="A", s1_master=A[0], s2_master=A[1], s3_master=A[2], extra=A[3]), mit_wh=False).schliessen()`, O]);
const KR = ["Anna-S1 mit Wolke 7", "Kätzchen und Treppe 2", "drei mal Drei mit Geige", "wolke"], srv = await webserver(path.join(OUT, "web")), b = await chromium.launch(), p = await (await b.newContext({ locale: "de-DE" })).newPage(), errs = []; p.on("pageerror", e => errs.push(e.message)); const fragen = []; p.on("dialog", d => { fragen.push(d.message()); d.dismiss(); });
await p.goto(`http://127.0.0.1:${srv.address().port}/`); await p.waitForSelector("nav button"); await p.getByRole("button", { name: "Schlüssel", exact: true }).click(); await p.getByRole("button", { name: "Von Hand eingeben…" }).click(); const f = p.locator("section input"); await f.nth(0).fill("Anna"); for (let i = 0; i < 4; i++) await f.nth(i + 1).fill(KR[i]);
await p.getByRole("button", { name: "Speichern", exact: true }).click(); await p.waitForFunction(() => /gespeichert/.test(document.querySelector(".msg").textContent)); await p.getByRole("button", { name: "Löschen…" }).click(); ok(/Dateien dazu suchen…/.test(fragen[0]), "vor dem Löschen: Hinweis auf die Suche");
await p.getByRole("button", { name: "Dateien dazu suchen…" }).click(); const [fc] = await Promise.all([p.waitForEvent("filechooser"), p.getByRole("button", { name: "Ordner durchsuchen…" }).click()]); await fc.setFiles(O); await p.waitForFunction(() => /gehören dazu/.test(document.querySelector(".msg").textContent), null, { timeout: 180000 });
const t = await p.locator("section").first().innerText(), m = await p.locator(".msg").innerText(); ok(/4 von 6 Dateien gehören dazu\. 1 ließen/.test(m) && ["akten/a.txt.trpf", "akten/2025/beide.trpf", "akten/2025/a.tlw", "akten/gross.teil01von"].every(x => t.includes(x)) && !t.includes("b.txt.trpf"), "Web-App: findet Dateien, eine für mehrere, eine aufgeteilte und eine Laufwerk-Datei – " + m);
ok(await p.getByRole("button", { name: "Liste kopieren" }).isVisible() && !errs.length, "Liste zum Kopieren, keine Fehler " + errs.join());
// Discord
const web = await serve(), dc = await b.newPage(); dc.on("pageerror", e => errs.push(e.message)); await dc.goto(`http://127.0.0.1:${web.address().port}/`); await dc.evaluate(async () => { const P = await loadBD(); window.plug = new P(); window.plug.start(); }); await dc.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
await dc.evaluate(k => plug.t._openPanel(null, null, { name: "suchen", k: { id: "x", name: "Anna", s1_master: k[0], s2_master: k[1], s3_master: k[2], s3_zusatzschluessel: k[3], kalender: null } }), KR); const [fc2] = await Promise.all([dc.waitForEvent("filechooser"), dc.locator(".trpf-bg").getByRole("button", { name: "Ordner durchsuchen…" }).click()]); await fc2.setFiles(O);
await dc.waitForFunction(() => /gehören dazu/.test(document.querySelector(".trpf-bg").innerText), null, { timeout: 180000 }); ok(/4 von 6 Dateien gehören dazu/.test(await dc.locator(".trpf-bg").innerText()) && !errs.length, "Discord: genauso " + errs.join());
await b.close(); srv.close(); web.close(); fs.rmSync(path.dirname(O), { recursive: true, force: true }); console.log(fails ? `${fails} FEHLER` : "ALLE OK"); process.exit(fails ? 1 : 0);
