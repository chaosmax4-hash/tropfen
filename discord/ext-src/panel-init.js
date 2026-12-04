// Erweiterungs-Panel: als Popup (Symbolleiste) oder als Overlay in einer Seite (Textfeld → Schloss)
import { startApp } from "../web-src/app.js";
const qs = new URLSearchParams(location.search), inline = qs.get("inline") === "1";
let app = null, pendingText = "";
async function boot(text) {
  app = await startApp(document.getElementById("app"), { embedded: true, tab: "text", text,
    onResult(res, decrypted) {
      if (!inline) return;
      if (!decrypted) parent.postMessage({ tropfen: "insert", text: res }, "*");
    } });
  if (inline) document.getElementById("hint").textContent = "Verschlüsseln setzt das Ergebnis ins Textfeld ein.";
}
if (!inline && location.hash === "#live") {             // (3.9.2) Live-Link im eigenen Tab (Mikrofon erlaubt)
  document.body.classList.add("tab");
  startApp(document.getElementById("app"), { tab: "live" }).then(a => { app = a; });
} else if (inline) {
  window.addEventListener("message", e => { if (e.data && e.data.tropfen === "text" && !app) boot(String(e.data.text || "")); });
  parent.postMessage({ tropfen: "ready" }, "*");
  setTimeout(() => { if (!app) boot(""); }, 1500);
} else {
  chrome.storage?.session?.get?.("tropfenText").then(v => { boot(v?.tropfenText || ""); chrome.storage.session.remove("tropfenText"); }).catch(() => boot(""));
  if (!chrome.storage?.session) boot("");
}
