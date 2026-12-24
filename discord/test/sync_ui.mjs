// Geräte-Sync im Plugin (Chromium + Discord-Attrappe) gegen die echte App (Python) über tools/sync_server.py
import { createRequire } from "module"; import { execFileSync, spawn } from "child_process";
import fs from "fs"; import os from "os"; import path from "path";
import { serve } from "./serve.mjs";
const ROOT = new URL("../..", import.meta.url).pathname.replace(/\/$/, "");
const require = createRequire(import.meta.url);
const { chromium } = (() => { try { return require("/opt/npm-tools/node_modules/playwright"); } catch { return require("playwright"); } })();
const py = jobs => { const r = JSON.parse(execFileSync("python3", [new URL("./py_sync.py", import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString()); for (const x of r) if (!x.ok) throw new Error(x.err); return r.map(x => x.r); };
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const sleep = ms => new Promise(r => setTimeout(r, ms));

const sdir = fs.mkdtempSync(path.join(os.tmpdir(), "srv")), port = 18765 + Math.floor(Math.random() * 1000);
const srvp = spawn("python3", [ROOT + "/tools/sync_server.py", "--ordner", sdir, "--token", "tok", "--host", "127.0.0.1", "--port", String(port)], { stdio: "ignore" });
await sleep(800);
const URL_ = `http://127.0.0.1:${port}/anna`, PW = "gemeinsames Sync-Passwort mit Treppe und Wolke";
const PC = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "pc")), "schluesselbuende");
const [, st0, listPC] = py([{ op: "save", dir: PC, bunde: [["Anna", "Anna-S1 Ä", "Kätzchen 2", "drei×Drei", "Wolke 7"], ["Bert", "B1x", "B2x", "B3x", ""]] },
  { op: "srvsync", dir: PC, url: URL_, token: "tok", pw: PW }, { op: "list", dir: PC }]);
ok(st0.eintraege === 2, "App (PC) lädt Anna + Bert auf den eigenen Sync-Server");

const web = await serve();
const browser = await chromium.launch();
const page = await browser.newPage();
const errs = []; page.on("pageerror", e => errs.push(e.message));
await page.exposeFunction("nodeFetch", async (url, init) => {
  const r = await fetch(url, { method: init.method, headers: init.headers, body: init.body ? Buffer.from(init.body, "base64") : undefined });
  const h = {}; r.headers.forEach((v, k) => { h[k] = v; });
  return { status: r.status, headers: h, body: Buffer.from(await r.arrayBuffer()).toString("base64") };
});
await page.goto(`http://127.0.0.1:${web.address().port}/`);
await page.evaluate(async () => {
  const b64 = b => btoa(String.fromCharCode(...new Uint8Array(b)));
  BdApi.Net.fetch = async (url, init = {}) => {
    const r = await nodeFetch(url, { method: init.method || "GET", headers: init.headers || {}, body: init.body ? b64(init.body) : null });
    const bin = Uint8Array.from(atob(r.body), c => c.charCodeAt(0));
    return { status: r.status, ok: r.status < 300, headers: new Headers(r.headers), arrayBuffer: async () => bin.buffer };
  };
  const P = await loadBD(); window.plug = new P(); window.plug.start();
});
await page.waitForFunction(() => plug.t && plug.t._engine.mode, null, { timeout: 20000 });
await page.evaluate(() => plug.t._openPanel(null, null, { name: "sync" }));
await page.selectOption(".trpf-panel select, .trpf-bg select", "server").catch(async () => page.selectOption("select", "server"));
const inputs = page.locator(".trpf-bg input");
await page.locator('.trpf-bg input[placeholder^="http://"]').fill(URL_);
await page.locator('.trpf-bg input[placeholder="Token"]').fill("tok");
await page.locator('.trpf-bg input[placeholder^="auf allen"]').fill(PW);
const boxes = page.locator('.trpf-bg input[type=checkbox]');
await boxes.nth(0).check(); await boxes.nth(1).check();
await page.getByRole("button", { name: "Jetzt abgleichen" }).click();
await page.waitForFunction(() => /Abgeglichen:|Achtung/.test(document.querySelector(".trpf-bg").innerText), null, { timeout: 60000 });
const txt = await page.locator(".trpf-bg").innerText();
ok(/Abgeglichen: 2 neu/.test(txt), "Plugin: „Jetzt abgleichen“ holt 2 Schlüsselbunde – " + (txt.match(/(Abgeglichen|Achtung)[^\n]*/) || [""])[0]);
await page.waitForFunction(() => plug.t._keyrings.length && plug.t._keyrings.every(k => k.fpv === 3), null, { timeout: 60000 });   // (E4) im Hintergrund
const kp = await page.evaluate(() => plug.t._keyrings.map(k => [k.name, k.fingerabdruck]));
ok(JSON.stringify(kp) === JSON.stringify(listPC), "Plugin hat dieselben Namen + Fingerabdrücke wie die App");

// Plugin löscht Bert -> automatischer Abgleich -> App
await page.evaluate(() => plug.t._openPanel(null, null));
const row = page.locator(".trpf-row", { hasText: "Bert" });
await row.locator("button.bad").click(); await row.locator("button.bad").click();
await sleep(9000);
const [st1, listPC2] = py([{ op: "srvsync", dir: PC, url: URL_, token: "tok", pw: PW }, { op: "list", dir: PC }]);
ok(JSON.stringify(listPC2.map(x => x[0])) === '["Anna"]', "im Plugin gelöscht -> automatisch abgeglichen -> auch in der App weg " + JSON.stringify(st1));

// App legt Carla an -> Plugin-Neustart gleicht automatisch ab
py([{ op: "save", dir: PC, bunde: [["Carla", "C1x", "C2x", "C3x", ""]] }, { op: "srvsync", dir: PC, url: URL_, token: "tok", pw: PW }]);
await page.evaluate(() => { plug.stop(); plug.start(); });
await page.waitForFunction(() => plug.t._keyrings.some(k => k.name === "Carla"), null, { timeout: 40000 }).catch(() => {});
ok(await page.evaluate(() => plug.t._keyrings.map(k => k.name).join(",")) === "Anna,Carla", "neu in der App -> beim Plugin-Start automatisch da");
ok(!errs.length, "keine Fehler im Browser " + errs.join(" | "));
await browser.close(); web.close(); srvp.kill();
console.log(fails ? `\n${fails} FEHLER` : "\nalle Plugin-Sync-Prüfungen bestanden");
process.exit(fails ? 1 : 0);
