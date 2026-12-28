// (3.9.6) Tropfen in Discord im Browser (discord.com, ptb., canary.) – automatisch über die Browser-Erweiterung,
// ohne BetterDiscord/Vencord. Läuft in der Seite selbst (wie ein Plugin) und nutzt dasselbe plugin.js wie BetterDiscord.
// Rechenwerk (WebAssembly-Thread), Speicher und Downloads kommen aus einem unsichtbaren Erweiterungs-Rahmen
// (engine.html): der ist nicht an die Sicherheitsregeln von discord.com gebunden und teilt die Schlüsselbunde mit dem
// Erweiterungs-Panel.
import { createTropfen, genericPatch, uploadVia } from "./plugin.js";

const sleep = ms => new Promise(r => setTimeout(r, ms));

// ---------- Discord-Module finden (webpack) ----------
let wreq = null;
function req() {
  if (wreq) return wreq;
  const ch = window.webpackChunkdiscord_app;
  if (!ch || typeof ch.push !== "function") return null;
  try { ch.push([[Symbol("tropfen")], {}, r => { wreq = r; }]); ch.pop(); } catch {}
  return wreq;
}
function* mods() {
  const r = req();
  if (!r || !r.c) return;
  for (const id of Object.keys(r.c)) {
    let e;
    try { e = r.c[id] && r.c[id].exports; } catch { continue; }
    if (!e || e === window || (typeof e !== "object" && typeof e !== "function")) continue;
    yield e;
    if (typeof e !== "object") continue;
    for (const k of Object.keys(e)) {
      let v;
      try { v = e[k]; } catch { continue; }
      if (v && v !== e && v !== window && (typeof v === "object" || typeof v === "function")) yield v;
    }
  }
}
const found = new Map(), missed = new Map();
const has = (o, k) => { try { return o[k] !== undefined; } catch { return false; } };
function lookup(id, test) {
  if (found.has(id)) return found.get(id);
  if (Date.now() - (missed.get(id) || 0) < 3000) return null;     // nicht bei jedem Aufruf alle Module durchgehen
  for (const e of mods()) { let hit = false; try { hit = test(e); } catch {} if (hit) { found.set(id, e); return e; } }
  missed.set(id, Date.now());
  return null;
}
export const byKeys = (...keys) => lookup("k:" + keys.join(","), e => keys.every(k => has(e, k)));
export const store = name => lookup("s:" + name, e => typeof e.getName === "function" && typeof e.addChangeListener === "function" && e.getName() === name);

// ---------- Verbindung zum Erweiterungs-Rahmen ----------
let FR = null, FO = "", seq = 0;
const pending = new Map(), workers = new Map(), watchers = new Set();
addEventListener("message", e => {
  if (!FR || e.source !== FR.contentWindow || !e.data || typeof e.data !== "object") return;
  const d = e.data;
  if (d.trpf === "res") { const p = pending.get(d.id); if (p) { pending.delete(d.id); d.ok ? p.res(d.v) : p.rej(new Error(d.err)); } }
  else if (d.trpf === "w") { const w = workers.get(d.wid); w && w.onmessage && w.onmessage({ data: d.m }); }
  else if (d.trpf === "werr") { const w = workers.get(d.wid); w && w.onerror && w.onerror({ message: d.msg }); }
  else if (d.trpf === "change") for (const f of watchers) { try { f(d.k); } catch {} }
});
const post = m => FR.contentWindow.postMessage(m, FO);
async function connect() {
  for (let i = 0; i < 200 && !(FR = document.getElementById("tropfen-engine")); i++) await sleep(100);
  if (!FR) throw new Error("Tropfen-Erweiterung: Rechenwerk-Rahmen fehlt");
  FO = new URL(FR.src).origin;
  await new Promise((res, rej) => {
    const on = e => { if (e.source === FR.contentWindow && e.data && e.data.trpf === "ready") { removeEventListener("message", on); clearInterval(t); clearTimeout(t2); res(); } };
    addEventListener("message", on);
    const t = setInterval(() => { try { post({ trpf: "hello" }); } catch {} }, 200);
    const t2 = setTimeout(() => { clearInterval(t); removeEventListener("message", on); rej(new Error("Tropfen-Erweiterung antwortet nicht")); }, 20000);
  });
}
const call = (op, ...a) => new Promise((res, rej) => { const id = ++seq; pending.set(id, { res, rej }); post({ trpf: "req", id, op, a }); });
function makeWorker() {
  const wid = ++seq;
  const w = { onmessage: null, onerror: null,
    postMessage(m) { post({ trpf: "w", wid, m }); },
    terminate() { workers.delete(wid); try { post({ trpf: "wstop", wid }); } catch {} } };
  workers.set(wid, w);
  post({ trpf: "wstart", wid });
  return w;
}

export const host = {
  client: "Discord im Browser (Erweiterung)",
  noSelfUpdate: true,
  makeWorker,
  load: k => call("load", k),
  save: (k, v) => call("save", k, JSON.parse(JSON.stringify(v ?? null))),
  watch: f => watchers.add(f),
  // (3.9.7) Tresor: der Schlüssel gilt für die Browser-Sitzung (chrome.storage.session – nur im Arbeitsspeicher); die
  // Sync-Einstellungen des Erweiterungs-Fensters liegen in derselben Ablage und werden mit geschützt
  sitzung: { laden: () => call("load", "tresor_sitzung"), speichern: v => call("save", "tresor_sitzung", v), gesperrt: () => call("load", "tresor_gesperrt") },
  weitere: ["panel_sync"],
  messageActions: () => byKeys("sendMessage", "editMessage"),
  uploadActions: () => byKeys("uploadFiles", "cancel") || null,
  messageStore: () => store("MessageStore"),
  channelStore: () => store("ChannelStore"),
  selectedChannelId: () => store("SelectedChannelStore")?.getChannelId(),
  currentUserId: () => store("UserStore")?.getCurrentUser()?.id,
  userStore: () => store("UserStore"),
  audioActions: () => byKeys("setInputDevice", "setEchoCancellation"),
  mediaEngineStore: () => store("MediaEngineStore"),
  patch: genericPatch,
  async fetchBytes(url) {
    try { const r = await fetch(url); if (r.ok) return new Uint8Array(await r.arrayBuffer()); } catch {}
    return new Uint8Array(await call("fetch", url));
  },
  async http(method, url, headers = {}, body) {
    const r = await call("http", method, url, headers, body ?? null);
    return { status: r.status, headers: r.headers, body: new Uint8Array(r.body) };
  },
  navigate: path => { const r = byKeys("transitionTo", "replaceWith"); if (!r) return false; r.transitionTo(path); },
  locale: () => store("LocaleStore")?.locale,
  upload: (files, cid) => uploadVia(byKeys("promptToUpload"), store("ChannelStore"), files, cid),
  boost: cid => store("GuildStore")?.getGuild(store("ChannelStore")?.getChannel(cid)?.guild_id)?.premiumTier || 0,
};

/** Warten, bis Discord geladen ist (Nachrichten-Modul + Stores), höchstens 2 Minuten – danach trotzdem starten. */
async function discordReady() {
  for (let i = 0; i < 40; i++) {
    if (req() && store("MessageStore") && store("SelectedChannelStore") && byKeys("sendMessage", "editMessage") && document.body) return true;
    await sleep(3000);
  }
  return false;
}

/** Darf Tropfen hier? Die Erweiterung liest erst ihren Schalter, dann hängt sie den Rahmen ein oder meldet „aus“ (discord-bridge.js).
 *  Auf langsamen Rechnern ist die Seite manchmal früher fertig – bis zur Antwort bleibt Discord unberührt. */
async function erlaubt() {
  for (let i = 0; i < 300; i++) {
    if (document.documentElement.dataset.tropfen === "aus") return false;
    if (document.getElementById("tropfen-engine")) return true;
    await sleep(100);
  }
  throw new Error("Tropfen-Erweiterung: Rechenwerk-Rahmen fehlt");
}

export async function boot() {
  if (!await erlaubt()) return null;
  if (window.__tropfenWeb) return window.__tropfenWeb;
  const st = window.__tropfenWeb = { status: "lädt" };
  const ready = await discordReady();
  await connect();
  const t = createTropfen(host);
  st.status = ready ? "läuft" : "läuft (Discord-Module nicht vollständig gefunden)";
  Object.defineProperty(st, "mode", { get: () => t._engine.mode });
  await t.start();
  return st;
}
