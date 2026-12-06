// Erweiterungs-Panel: als Popup (Symbolleiste) oder als Overlay in einer Seite (Textfeld → Schloss)
import { startApp } from "../web-src/app.js";

// (3.9.6) Schlüsselbunde gemeinsam mit Tropfen auf discord.com: chrome.storage.local ist die gemeinsame Ablage.
// Einmalig werden die bisherigen Panel-Bunde dazugenommen (nur hinzufügen); danach spiegelt jedes Speichern dorthin.
async function shareKeyrings() {
  const S = globalThis.chrome && chrome.storage && chrome.storage.local;
  if (!S) return;
  try {
    const K = "tropfen.keyrings";
    const loc = JSON.parse(localStorage.getItem(K) || "[]"), cur = (await S.get(K))[K];
    let all = cur || [];
    if (!localStorage.getItem("tropfen.shared_ok")) {
      const ids = new Set(all.map(k => k && k.id));
      all = all.concat(loc.filter(k => k && k.id && !ids.has(k.id)));
      await S.set({ [K]: all }); localStorage.setItem("tropfen.shared_ok", "1");
    }
    localStorage.setItem(K, JSON.stringify(all));
    const set = Storage.prototype.setItem;
    Storage.prototype.setItem = function (k, v) {
      set.call(this, k, v);
      if (this === localStorage && k === K) { try { S.set({ [K]: JSON.parse(v) }); } catch {} }
    };
  } catch (e) { console.warn("[Tropfen] Schlüsselbunde teilen:", e); }
}
const shared = shareKeyrings();
const qs = new URLSearchParams(location.search), inline = qs.get("inline") === "1";
let app = null, pendingText = "";
let booting = false;
async function boot(text) {
  if (booting) return; booting = true;
  await shared;
  app = await startApp(document.getElementById("app"), { embedded: true, tab: "text", text,
    onResult(res, decrypted) {
      if (!inline) return;
      if (!decrypted) parent.postMessage({ tropfen: "insert", text: res }, "*");
    } });
  if (inline) document.getElementById("hint").textContent = "Verschlüsseln setzt das Ergebnis ins Textfeld ein.";
}
if (!inline && location.hash === "#live") {             // (3.9.2) Live-Link im eigenen Tab (Mikrofon erlaubt)
  document.body.classList.add("tab");
  shared.then(() => startApp(document.getElementById("app"), { tab: "live" })).then(a => { app = a; });
} else if (inline) {
  window.addEventListener("message", e => { if (e.data && e.data.tropfen === "text" && !app) boot(String(e.data.text || "")); });
  parent.postMessage({ tropfen: "ready" }, "*");
  setTimeout(() => { if (!app) boot(""); }, 1500);
} else {
  chrome.storage?.session?.get?.("tropfenText").then(v => { boot(v?.tropfenText || ""); chrome.storage.session.remove("tropfenText"); }).catch(() => boot(""));
  if (!chrome.storage?.session) boot("");
}
