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
