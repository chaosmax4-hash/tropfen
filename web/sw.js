// Tropfen Web: App-Hülle offline zwischenspeichern (Netz zuerst, sonst Zwischenspeicher)
const C = "tropfen-web-1.0.16-9b1d3fe25a";
const FILES = ["./", "index.html", "demo.html", "app.js", "style.css", "icon.svg", "icon192.png", "manifest.webmanifest"];
self.addEventListener("install", e => { e.waitUntil(caches.open(C).then(c => c.addAll(FILES)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== C).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
// (3.9.7) „Teilen → Tropfen“ am Handy (manifest: share_target): Text und Dateien kommen als Formular. Sie bleiben nur im Arbeitsspeicher, bis die Seite sie gleich abholt
let geteilt = null;
self.addEventListener("message", e => { if (e.data === "geteilt" && e.ports[0]) { e.ports[0].postMessage(geteilt); geteilt = null; } });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method === "POST" && u.origin === location.origin && u.pathname.endsWith("/teilen")) {
    e.respondWith(e.request.formData().then(f => { geteilt = { text: f.get("text") || f.get("title") || "", url: f.get("url") || "", dateien: f.getAll("dateien").filter(x => typeof x !== "string" && x.size) }; }, () => {}).then(() => Response.redirect("./?geteilt=1", 303)));
    return;
  }
  if (e.request.method !== "GET" || u.origin !== location.origin) return;
  e.respondWith(fetch(e.request).then(r => { const cp = r.clone(); caches.open(C).then(c => c.put(e.request, cp)); return r; }).catch(() => caches.match(e.request, { ignoreSearch: true })));
});
