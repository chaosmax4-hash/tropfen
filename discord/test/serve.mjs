import http from "http"; import fs from "fs"; import path from "path";
const D = path.dirname(new URL(import.meta.url).pathname);
// frisch gebaut (dist/) – sonst die im Repo liegenden Fertig-Dateien
const pick = (...c) => c.find(f => fs.existsSync(f)) || c[0];
const files = { "/": `${D}/www/index.html`, "/Tropfen.plugin.js": pick(`${D}/../dist/Tropfen.plugin.js`, `${D}/../Tropfen.plugin.js`),
  "/tropfen.js": pick(`${D}/../dist/vencord/tropfen/tropfen.js`, `${D}/../vencord/tropfen/tropfen.js`) };
export function serve(extra = {}) {
  return new Promise(res => {
    const s = http.createServer((q, r) => {
      const u = q.url.split("?")[0];
      const f = extra[u] || files[u];
      if (!f) { r.writeHead(404); return r.end(); }
      const body = typeof f === "string" && fs.existsSync(f) ? fs.readFileSync(f) : f;
      r.writeHead(200, { "content-type": u.endsWith(".js") ? "text/javascript" : u === "/" ? "text/html; charset=utf-8" : "application/octet-stream", "access-control-allow-origin": "*" });
      r.end(body);
    }).listen(0, "127.0.0.1", () => res(s));
  });
}
/** Seite im Plugin-Fenster wählen (3.9.7: oben stehen Reiter: Dieser Kanal · Nachricht · Dateien · Schlüssel · …) */
export async function reiter(page, name, wo = ".trpf-panel") {
  await page.locator(`${wo} .trpf-reiter button`).getByText(name, { exact: true }).click();
}
const TYP = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json" };
/** Ordner mit fertigen Dateien (z. B. out/web) ausliefern. Eingelesen wird beim Start: die Adresse ist nur ein Name in der Liste,
 *  nie ein Pfad auf der Platte. */
export function webserver(ordner) {
  const da = new Map(fs.readdirSync(ordner).filter(f => fs.statSync(path.join(ordner, f)).isFile()).map(f => ["/" + f, [TYP[path.extname(f)] || "application/octet-stream", fs.readFileSync(path.join(ordner, f))]]));
  da.set("/", da.get("/index.html"));
  return new Promise(res => {
    const s = http.createServer((q, r) => {
      const x = da.get(q.url.split("?")[0]);
      if (!x) { r.writeHead(404); return r.end(); }
      r.writeHead(200, { "content-type": x[0] }); r.end(x[1]);
    }).listen(0, "127.0.0.1", () => res(s));
  });
}
