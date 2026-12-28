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
  const s = { id: SEITEN, matches, excludeMatches: AUS, js: ["content.js", "chats.js"], runAt: "document_idle", allFrames: false };
  await (da.length ? chrome.scripting.updateContentScripts([s]) : chrome.scripting.registerContentScripts([{ ...s, persistAcrossSessions: true }]));
  if (!gleich) return;                                       // gerade erlaubt: auch schon offene Tabs, ohne neu zu laden
  for (const t of await chrome.tabs.query({ url: matches })) if (!EIGEN.test(t.url || "")) await einbauen(t.id).catch(() => {});
}).catch(e => console.warn("[Tropfen] Websites:", e));
const einbauen = tabId => chrome.scripting.executeScript({ target: { tabId }, files: ["content.js", "chats.js"] });      // (doppelt schadet nicht)

chrome.permissions.onAdded.addListener(() => abgleich(true));
chrome.permissions.onRemoved.addListener(() => abgleich());
chrome.runtime.onStartup.addListener(() => abgleich());
chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({ id: "tropfen", title: chrome.i18n.getMessage("menue"), contexts: ["selection", "editable"] }, () => void chrome.runtime.lastError);
  abgleich(true);
});

/** Rechtsklick oder Taste: Tropfen über der Seite öffnen – für das Markierte oder das Feld, in dem man schreibt */
async function aufSeite(tab, text = "") {
  if (!tab || tab.id == null) return;
  try { if (!EIGEN.test(tab.url || "")) await einbauen(tab.id); await chrome.tabs.sendMessage(tab.id, { tropfen: "open", text }); }
  catch { try { await chrome.storage.session.set({ tropfenText: text }); await chrome.action.openPopup(); } catch {} }      // Seite lässt nichts zu (z. B. Browser-Seiten)
}
chrome.contextMenus.onClicked.addListener((info, tab) => { if (info.menuItemId === "tropfen") aufSeite(tab, info.selectionText || ""); });

// Tropfen-Fenster in einer Seite: content.js meldet es mit einer Einmal-Marke an, das Fenster holt damit seinen Text ab –
// nur im selben Tab und nur einmal. Fremde Seiten kennen keine gültige Marke; ihr Fenster bleibt leer.
chrome.runtime.onMessage.addListener((m, von, antwort) => {
  if (von.id !== chrome.runtime.id || !m || typeof m.tropfen !== "string" || !von.tab) return;
  const tab = von.tab.id, S = chrome.storage.session, woher = String(von.url || ""), fenster = ["panel.html", "chat.html"].some(x => woher.startsWith(chrome.runtime.getURL(x)));
  if (m.tropfen === "neu" && !fenster) { S.set({ ["marke_" + m.marke]: { ...m.daten, tab } }).then(() => antwort(true), () => antwort(false)); return true; }
  if (m.tropfen === "hole" && fenster) {
    const k = "marke_" + m.marke;
    S.get(k).then(async x => { const d = x[k]; if (d) await S.remove(k); antwort(d && d.tab === tab ? d : null); }, () => antwort(null)); return true;
  }
  // aus einem Fenster an das Skript derselben Seite: Ergebnis einsetzen, schließen; aus Messengern (chats.js) Höhe, Senden, Datei
  if (["einsetzen", "zu", "hoehe", "ergebnis", "senden", "datei"].includes(m.tropfen) && fenster) { chrome.tabs.sendMessage(tab, m).then(a => antwort(a === undefined ? true : a), () => antwort(false)); return true; }
});

// ---- (3.9.7) Von selbst sperren: Der Browser sagt, ob jemand am Rechner ist (chrome.idle, dafür fragt er nichts). Gesperrt wird, indem der
// Tresor-Schlüssel aus dem Arbeitsspeicher verschwindet – alle Tropfen-Fenster und discord.com merken das und machen zu (ablage.js beobachten).
const WANN = ["tropfen.sperren", "tropfen.dc.settings"];
async function sperrWunsch() {
  const v = await chrome.storage.local.get(WANN), a = v[WANN[0]] || {}, b = v[WANN[1]] || {}, nach = [a.nach, b.sperrenNach].filter(n => n > 0);
  return { nach: nach.length ? Math.min(...nach) : 0, bildschirm: !!(a.bildschirm || b.sperrenBildschirm) };
}
const uhrStellen = async () => { const w = await sperrWunsch(); chrome.idle.setDetectionInterval(60 * (w.nach || 60)); };
async function sperren(grund) {
  const S = chrome.storage.session, k = "tropfen.tresor_sitzung"; if (!(await S.get(k))[k]) return;
  await S.set({ "tropfen.gesperrt": { t: Math.floor(Date.now() / 1000), grund } });      // fürs Protokoll (protokoll.js)
  await S.remove(k);
}
chrome.idle.onStateChanged.addListener(async z => {
  const w = await sperrWunsch(); if (z === "locked" && w.bildschirm || z === "idle" && w.nach) await sperren(z === "locked" ? "Der Bildschirm wurde gesperrt." : "Es kam längere Zeit keine Eingabe.");
});
// ---- (3.9.7) Tasten in jedem Tab (ändern: chrome://extensions/shortcuts). Alt + Umschalt + K: das Markierte oder das Textfeld ver- oder entschlüsseln, wie mit dem
// Rechtsklick. Alt + Umschalt + L: alles zu, auch offene Laufwerk-Dateien – das erledigt jedes Fenster selbst
if (chrome.commands) chrome.commands.onCommand.addListener(async (c, tab) => {
  if (c === "tropfen") return aufSeite(tab || (await chrome.tabs.query({ active: true, lastFocusedWindow: true }))[0]);
  if (c !== "sperren") return; await chrome.storage.session.set({ "tropfen.alles_zu": Date.now() }); await sperren("Du hast alles gesperrt.");
});
chrome.storage.onChanged.addListener((ch, bereich) => { if (bereich === "local" && WANN.some(k => ch[k])) uhrStellen(); });
uhrStellen();
