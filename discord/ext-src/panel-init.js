// Erweiterungs-Panel: als Popup (Symbolleiste) oder als Overlay in einer Seite (Textfeld → Schloss)
import { startApp } from "../web-src/app.js";
import * as A from "./ablage.js";
import * as SEITEN from "./seiten.js";

// Schlüsselbunde gemeinsam mit Tropfen auf discord.com (ablage.js); alles andere bleibt im Speicher dieses Fensters.
const shared = A.umzug();
const ablage = { laden: k => A.laden("panel", k), speichern: (k, v) => A.speichern("panel", k, v), sitzung: A.sitzung, weitere: ["dc_sync"], beobachten: f => A.beobachten("panel", f) };
const root = document.getElementById("app"), marke = new URLSearchParams(location.search).get("inline") || "";
// Von selbst sperren macht der Hintergrund (chrome.idle), in Messengern verschlüsselt chat-frame.js: Beide müssen wissen, was in den
// Einstellungen dieses Fensters steht (sein localStorage sehen sie nicht)
const sperren = d => { chrome.storage.local.set({ "tropfen.sperren": d }).catch(() => {}); };
const melden = m => chrome.runtime.sendMessage(m).catch(() => null);
let gestartet = false;
/** Symbol-Fenster und eigener Tab. text: Auswahl aus dem Kontextmenü */
async function boot(text, tab) {
  if (gestartet) return; gestartet = true;
  await shared;
  await startApp(root, { ablage, sperren, embedded: !tab, tab: tab || "text", text, leiste: tab ? null : SEITEN.leiste, abschnitt: SEITEN.abschnitt });
}
/** Fenster über einer Website: den Text gibt der Hintergrund heraus – nur gegen die Einmal-Marke unserer content.js. Das Ergebnis
 *  geht denselben Weg zurück; die Website sieht nur, was am Ende in ihrem Feld steht. */
async function inSeite() {
  const d = marke && await melden({ tropfen: "hole", marke });
  if (!d) { document.body.textContent = "Tropfen"; return; }             // eine Seite hat dieses Fenster selbst eingebaut: leer lassen
  await shared;
  if (d.feld) document.getElementById("hint").textContent = "Verschlüsseln setzt das Ergebnis ins Textfeld ein.";
  const code = /^[qwertzuiopasdfghjklyxcvbnm234567\s]{80,}$/i.test(d.text);
  await startApp(root, { ablage, sperren, embedded: true, tab: "text", text: d.text, abschnitt: SEITEN.abschnitt, einsetzen: d.feld ? t => melden({ tropfen: "einsetzen", text: t }) : null, schliessen: () => melden({ tropfen: "zu" }),
    hinweis: !d.feld || code ? "" : d.text.trim() ? "Achtung: Dieser Text stand schon im Feld der Website – sie konnte ihn mitlesen. Sicherer: Feld leer lassen, das Schloss anklicken und den Text gleich hier schreiben."
      : "Text hier schreiben: Die Website bekommt nur den Geheimtext." });
}
if (window !== window.top) inSeite();
else if (["#live", "#laufwerke", "#sync"].includes(location.hash)) { document.body.classList.add("tab"); boot("", location.hash.slice(1)); }      // (3.9.2) Live-Link im eigenen Tab (Mikrofon erlaubt); (3.9.7) Laufwerk-Dateien
else if (!chrome.storage?.session) boot("");
else chrome.storage.session.get("tropfenText").then(v => { boot(v?.tropfenText || ""); chrome.storage.session.remove("tropfenText"); }, () => boot(""));
