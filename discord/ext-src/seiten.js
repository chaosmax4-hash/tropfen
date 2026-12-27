// (3.9.7, B15) Websites, auf denen Tropfen das Schloss an Textfelder setzen und Geheimtext erkennen darf – Leiste im
// Erweiterungs-Fenster („Auf dieser Website: aus – hier erlauben“) und Liste unter „Einstellungen“.
const ALLE = ["https://*/*", "http://*/*"], K = "tropfen.seiten", EIGEN = /^https:\/\/([\w-]+\.)*(discord\.com|discordapp\.(com|net))\//;
const S = chrome.storage.local;
export async function einstellungen() { return { schloss: true, suche: true, chat: true, discord: true, ...((await S.get(K))[K] || {}) }; }
const setzen = async x => S.set({ [K]: { ...await einstellungen(), ...x } });
const erlaubte = async () => ((await chrome.permissions.getAll()).origins || []).filter(o => !EIGEN.test(o));
const istAlle = l => l.some(o => /^(\*|https):\/\/\*\/\*$/.test(o) || o === "<all_urls>");
const nurName = o => o.replace(/^\w+:\/\/|^\*:\/\//, "").replace(/\/\*$/, "");

/** Leiste oben im Symbol-Fenster: die Website des gerade offenen Tabs. */
export async function leiste({ h, zeichnen }) {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true }).catch(() => []);
  let u; try { u = new URL(tab.url); } catch { return null; }
  if (!/^https?:$/.test(u.protocol)) return null;
  if (EIGEN.test(u.href)) return h("p", { class: "note" }, "Discord im Browser: Tropfen startet dort von selbst (abschaltbar unter „Einstellungen“).");
  const muster = `${u.protocol}//${u.hostname}/*`, liste = await erlaubte(), alle = istAlle(liste), hier = alle || await chrome.permissions.contains({ origins: [muster] });
  return h("div", { class: "row note" }, h("b", {}, document.createTextNode(u.hostname)), hier ? (alle ? "Tropfen ist auf allen Websites an." : "Tropfen ist hier an.") : "Tropfen ist hier aus (Rechtsklick → „Mit Tropfen ver-/entschlüsseln“ geht immer).",
    hier ? null : h("button", { class: "pri", onclick: async () => { if (await chrome.permissions.request({ origins: [muster] })) zeichnen(); } }, "Auf dieser Website erlauben"),
    hier && !alle ? h("button", { onclick: async () => { await chrome.permissions.remove({ origins: [muster] }); zeichnen(); } }, "Hier ausschalten") : null);
}

/** Abschnitt „Websites“ unter „Einstellungen“ */
export async function abschnitt({ h, zeichnen }) {
  const liste = await erlaubte(), alle = istAlle(liste), e = await einstellungen();
  const cb = (k, text) => h("label", {}, h("input", { type: "checkbox", checked: e[k], onchange: ev => setzen({ [k]: ev.target.checked }) }), " ", text);
  return h("div", {}, h("h3", {}, "Websites"),
    h("p", {}, "Tropfen läuft nur auf Websites, die du erlaubst. Dort gibt es ein Schloss an Textfeldern und einen Knopf an Geheimtext. Ohne Erlaubnis geht immer: Rechtsklick → „Mit Tropfen ver-/entschlüsseln“ und dieses Fenster."),
    h("ul", { class: "list" }, liste.length ? (alle ? [h("li", {}, h("b", {}, "alle Websites"))] : liste.map(o => h("li", {}, h("b", {}, document.createTextNode(nurName(o))),
      h("button", { class: "bad", onclick: async () => { await chrome.permissions.remove({ origins: [o] }); zeichnen(); } }, "Entfernen")))) : h("li", {}, "noch keine – die Website öffnen und dieses Fenster aufrufen: „Auf dieser Website erlauben“")),
    h("div", { class: "row" }, alle ? h("button", { onclick: async () => { await chrome.permissions.remove({ origins: liste }); zeichnen(); } }, "Nicht mehr auf allen Websites")
      : h("button", { onclick: async () => { if (await chrome.permissions.request({ origins: ALLE })) zeichnen(); } }, "Auf allen Websites erlauben")),
    cb("schloss", "Schloss an Textfeldern zeigen"), cb("suche", "Geheimtext auf der Seite erkennen (Knopf beim Überfahren)"),
    cb("chat", "In Messengern (WhatsApp Web, Telegram Web, Slack, Teams …): Nachrichten von selbst entschlüsseln, Schreibzeile am Eingabefeld"), cb("discord", "Auf discord.com von selbst starten (gilt nach dem Neuladen von Discord)"));
}
