// Hintergrund der Browser-Erweiterung. (3.9.7, B15) Tropfen darf von sich aus auf KEINE Website: Das Schloss an Textfeldern und
// das Erkennen von Geheimtext laufen nur auf Seiten, die man im Tropfen-Fenster erlaubt hat (chrome.permissions). Der
// Rechtsklick geht überall – der Klick selbst gibt dem Browser die einmalige Erlaubnis (activeTab).
// Text und Ergebnis laufen über die Erweiterung (runtime.sendMessage), nie über die Seite: sie kann nicht mitlesen, nichts
// unterschieben und das Tropfen-Fenster nicht selbst einbauen (Einmal-Marke je Fenster).
const EIGEN = /^https:\/\/([\w-]+\.)*(discord\.com|discordapp\.(com|net))\//, SEITEN = "tropfen-seiten";
const AUS = ["https://discord.com/*", "https://ptb.discord.com/*", "https://canary.discord.com/*"];

/** Erlaubte Websites (ohne die eingebauten Discord-Adressen) als Muster */
async function erlaubt() { return ((await chrome.permissions.getAll()).origins || []).filter(o => !EIGEN.test(o)); }

/** content.js auf genau den erlaubten Websites laufen lassen – nach jeder Änderung und bei jedem Start. */
let reihe = Promise.resolve();
const abgleich = (gleich = false) => reihe = reihe.then(async () => {
  const matches = await erlaubt(), da = await chrome.scripting.getRegisteredContentScripts({ ids: [SEITEN] });
  if (!matches.length) { if (da.length) await chrome.scripting.unregisterContentScripts({ ids: [SEITEN] }); return; }
  const s = { id: SEITEN, matches, excludeMatches: AUS, js: ["content.js"], runAt: "document_idle", allFrames: false };
  await (da.length ? chrome.scripting.updateContentScripts([s]) : chrome.scripting.registerContentScripts([{ ...s, persistAcrossSessions: true }]));
  if (!gleich) return;                                       // gerade erlaubt: auch schon offene Tabs, ohne neu zu laden
  for (const t of await chrome.tabs.query({ url: matches })) if (!EIGEN.test(t.url || "")) await einbauen(t.id).catch(() => {});
}).catch(e => console.warn("[Tropfen] Websites:", e));
const einbauen = tabId => chrome.scripting.executeScript({ target: { tabId }, files: ["content.js"] });      // (doppelt schadet nicht)

chrome.permissions.onAdded.addListener(() => abgleich(true));
chrome.permissions.onRemoved.addListener(() => abgleich());
chrome.runtime.onStartup.addListener(() => abgleich());
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({ id: "tropfen", title: /^de/i.test(navigator.language) ? "Mit Tropfen ver-/entschlüsseln" : "Encrypt/decrypt with Tropfen", contexts: ["selection", "editable"] }, () => void chrome.runtime.lastError);
  abgleich(true);
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== "tropfen" || !tab || tab.id == null) return;
  const text = info.selectionText || "";
  try { if (!EIGEN.test(tab.url || "")) await einbauen(tab.id); await chrome.tabs.sendMessage(tab.id, { tropfen: "open", text }); }
  catch { try { await chrome.storage.session.set({ tropfenText: text }); await chrome.action.openPopup(); } catch {} }      // Seite lässt nichts zu (z. B. Browser-Seiten)
});

// Tropfen-Fenster in einer Seite: content.js meldet es mit einer Einmal-Marke an, das Fenster holt damit seinen Text ab –
// nur im selben Tab und nur einmal. Fremde Seiten kennen keine gültige Marke; ihr Fenster bleibt leer.
chrome.runtime.onMessage.addListener((m, von, antwort) => {
  if (von.id !== chrome.runtime.id || !m || typeof m.tropfen !== "string" || !von.tab) return;
  const tab = von.tab.id, S = chrome.storage.session, fenster = String(von.url || "").startsWith(chrome.runtime.getURL("panel.html"));
  if (m.tropfen === "neu" && !fenster) { S.set({ ["marke_" + m.marke]: { tab, text: String(m.text || ""), feld: !!m.feld } }).then(() => antwort(true), () => antwort(false)); return true; }
  if (m.tropfen === "hole" && fenster) {
    const k = "marke_" + m.marke;
    S.get(k).then(async x => { const d = x[k]; if (d) await S.remove(k); antwort(d && d.tab === tab ? d : null); }, () => antwort(null)); return true;
  }
  if ((m.tropfen === "einsetzen" || m.tropfen === "zu") && fenster) { chrome.tabs.sendMessage(tab, { tropfen: m.tropfen, text: m.text }).then(() => antwort(true), () => antwort(false)); return true; }
});
