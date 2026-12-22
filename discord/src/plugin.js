// Tropfen für Discord – gemeinsamer Teil für BetterDiscord, Vencord und (3.9.6) Discord im Browser (über die Erweiterung).
// host = {client, load(key), save(key, val), messageActions(), uploadActions(), messageStore(), channelStore(),
//         selectedChannelId(), patch(obj, name, wrapper) -> unpatch, fetchBytes(url), upload(file, channelId)}
import { estimateBits, strengthText } from "./staerke.js";
import { Engine } from "./engine.js";
import { guessStage, looksLikeQ32, FP_VERSION, langHinweis } from "./core.js";
import { createLiveUI, LIVE_CSS } from "./liveui.js";
import { hilfeView, HILFE_CSS } from "./hilfeui.js";
import * as UPD from "./selfupdate.js";
import { syncOnce } from "./syncnet.js";
import { pick as pickLang, languages, validLang, zahl } from "./i18n.js";
import "./lang/index.js";
import * as Stego from "./stego.js";
import { icon } from "./icons.js";
import { qrShow, qrTake, looksLike as looksLikeQR } from "./qrui.js";
import * as EXT from "./erweiterungen.js";
import { search as idxSearch, snippet as idxSnippet, snowflakeTime, MAX_ENTRIES, MAX_TEXT } from "./searchidx.js";
import { Tresor, TresorZu, discordKonto } from "./tresor.js";
import { tresorUI } from "./tresorui.js";

const STD = { id: "std", name: "Standard (öffentlich)", s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS",
  s3_zusatzschluessel: "ÖLLERS55", kalender: null, fingerabdruck: "" };
const DEF_SETTINGS = { stage: 3, limit: "auto", auto: true, tryAll: true, hide: true, rim: true, badge: true, index: true, lang: "auto", autoUpdate: true };
/* global __TROPFEN_PLUGIN_VERSION__ */
export const PLUGIN_VERSION = typeof __TROPFEN_PLUGIN_VERSION__ !== "undefined" ? __TROPFEN_PLUGIN_VERSION__ : "0";
const PLAIN_WARN = { kind: "err", err: "ACHTUNG: diese Nachricht ging UNVERSCHLÜSSELT raus (Discord-Update? Tropfen konnte das Senden nicht abfangen)" };
const GEN = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
const CSS = `
.trpf-rim{box-shadow:0 0 0 2px var(--trpf-rim,#3ba55d)!important;border-radius:8px;position:relative}
.trpf-rim1{--trpf-rim:#faa61a}.trpf-rim2{--trpf-rim:#5865f2}.trpf-rim3{--trpf-rim:#3ba55d}
.trpf-rim::after{content:attr(data-trpf-rim);position:absolute;right:8px;top:-9px;font-size:10px;line-height:14px;padding:0 6px;border-radius:7px;
 background:var(--trpf-rim,#3ba55d);color:#fff;pointer-events:none;z-index:2}
.trpf-meta.trpf-s1{color:#faa61a}.trpf-meta.trpf-s2{color:#7983f5}.trpf-meta.trpf-s3{color:#3ba55d}
.trpf-btn{display:flex;align-items:center;justify-content:center;gap:2px;height:32px;min-width:32px;padding:0 6px;margin:0 2px;border:0;border-radius:6px;
 background:none;color:var(--interactive-normal,#b5bac1);cursor:pointer;font-size:16px;line-height:1;align-self:center}
.trpf-btn:hover{color:var(--interactive-hover,#fff);background:var(--background-modifier-hover,rgba(255,255,255,.06))}
.trpf-btn.on{color:var(--status-positive,#23a55a)}
.trpf-btn small{font-size:10px;font-weight:700}
.trpf-float{position:fixed;right:24px;bottom:84px;z-index:9999;background:var(--background-floating,#111214);box-shadow:0 2px 10px rgba(0,0,0,.4)}
.trpf-box{margin:4px 0 2px;padding:6px 10px;border-radius:6px;border-left:3px solid var(--status-positive,#23a55a);
 background:var(--background-secondary,rgba(0,0,0,.15));color:var(--text-normal,#dbdee1);font-size:15px;line-height:1.35;white-space:pre-wrap;word-break:break-word;user-select:text}
.trpf-box.wait{border-left-color:var(--text-muted,#949ba4);color:var(--text-muted,#949ba4);font-style:italic}
.trpf-box.err{border-left-color:var(--status-danger,#f23f43);color:var(--text-muted,#949ba4)}
.trpf-meta{display:block;font-size:11px;color:var(--text-muted,#949ba4);margin-bottom:2px;font-style:normal}
.trpf-box button,.trpf-panel button{font:inherit;font-size:13px;padding:3px 10px;margin:4px 6px 0 0;border:0;border-radius:4px;cursor:pointer;
 background:var(--button-secondary-background,#4e5058);color:var(--white-500,#fff)}
.trpf-panel button.pri{background:var(--brand-experiment,var(--brand-500,#5865f2))}
.trpf-panel button.bad{background:var(--status-danger,#da373c)}
.trpf-box img,.trpf-box video{display:block;max-width:400px;max-height:300px;margin-top:6px;border-radius:4px}
[data-trpf-hide] {max-height:1.3em;overflow:hidden;opacity:.45;font-size:11px!important;word-break:break-all}
.trpf-bg{position:fixed;inset:0;z-index:10000;background:rgba(0,0,0,.7);display:flex;align-items:center;justify-content:center}
.trpf-panel{width:min(620px,94vw);max-height:88vh;overflow:auto;padding:16px 20px;border-radius:8px;background:var(--modal-background,var(--background-primary,#313338));
 color:var(--text-normal,#dbdee1);font-size:14px;box-shadow:0 8px 32px rgba(0,0,0,.5)}
.trpf-panel h2{margin:0 0 8px;font-size:20px;color:var(--header-primary,#f2f3f5)}
.trpf-panel h3{margin:16px 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--header-secondary,#b5bac1)}
.trpf-panel input[type=text],.trpf-panel textarea,.trpf-panel select{box-sizing:border-box;width:100%;padding:6px 8px;margin:2px 0 6px;border:0;border-radius:4px;
 background:var(--input-background,var(--background-tertiary,#1e1f22));color:var(--text-normal,#dbdee1);font:inherit}
.trpf-panel textarea{min-height:70px;font-family:monospace;font-size:12px}
.trpf-panel label{display:block;margin:4px 0}
.trpf-row{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid var(--background-modifier-accent,rgba(255,255,255,.06))}
.trpf-row .n{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.trpf-row .fp{font-family:monospace;font-size:12px;color:var(--text-muted,#949ba4)}
.trpf-note{font-size:12px;color:var(--text-muted,#949ba4);margin:6px 0}
.trpf-hits{max-height:50vh;overflow:auto;margin:6px 0}.trpf-hit{padding:6px 8px;border-radius:6px;cursor:pointer;white-space:pre-wrap;word-break:break-word}.trpf-hit:hover,.trpf-hit:focus{background:var(--background-modifier-hover,rgba(255,255,255,.06));outline:none}.trpf-hit-h{font-size:11px;color:var(--text-muted,#949ba4)}.trpf-hit mark{background:#faa61a;color:#000;border-radius:2px}
.trpf-warn{font-size:12px;color:var(--text-warning,#f0b232);margin:6px 0}
.trpf-toast{position:fixed;left:50%;bottom:90px;transform:translateX(-50%);z-index:10001;padding:8px 14px;border-radius:6px;max-width:80vw;
 background:var(--background-floating,#111214);color:var(--text-normal,#dbdee1);box-shadow:0 4px 16px rgba(0,0,0,.4);font-size:14px}
.trpf-toast.err{border-left:3px solid var(--status-danger,#f23f43)}
`;

// (38) Sprache: T übersetzt sichtbare Texte (Deutsch = unverändert). Nutzertexte als Textknoten übergeben, nicht als String.
let T = s => s;
// Meldung aus Vorlage + Werten: die Vorlage wird übersetzt, die Werte (Namen, Zahlen) nie – so bleibt auch ein Satz mit
// Zusatzteil übersetzbar (die Sprachdatei kennt die Teile, nicht jede Kombination)
const fill = (tpl, ...v) => v.reduce((s, x, i) => s.split(`{${i}}`).join(String(x)), T(tpl));
const TR_PROPS = new Set(["title", "placeholder", "aria-label"]);
function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (let [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (TR_PROPS.has(k) && typeof v === "string") v = T(v);
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (k === "style") e.style.cssText = v;
    else if (k in e && k !== "list") e[k] = v;
    else e.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c != null && c !== false) e.append(c instanceof Node ? c : typeof c === "string" ? T(c) : String(c));
  return e;
}
/** (62c) Ergebnis aus dem Fenster auf Desktop/Ordner ziehen (Chromium/Electron: DownloadURL) */
function dragOut(el, name, type, data) {
  el.draggable = true; el.title = "Klicken zum Speichern – oder auf den Desktop/in einen Ordner ziehen";
  el.addEventListener("dragstart", e => {
    const url = URL.createObjectURL(new Blob([data], { type: type || "application/octet-stream" }));
    e.dataTransfer.setData("DownloadURL", `${type || "application/octet-stream"}:${name.replace(/:/g, "_")}:${url}`);
    e.dataTransfer.effectAllowed = "copy"; setTimeout(() => URL.revokeObjectURL(url), 120000);
  });
  return el;
}
const genSecret = groups => Array.from({ length: groups }, () => Array.from(crypto.getRandomValues(new Uint32Array(5)), x => GEN[x % GEN.length]).join("")).join("-");
const KR_FEHLT = "Der Schlüsselbund dieses Kanals ist nicht mehr da – bitte einen anderen wählen (Rechtsklick auf das Schloss). Es wurde nichts gesendet.";
const fold = s => (s || "").normalize("NFKC").toLocaleLowerCase();

export function createTropfen(host) {
  const engine = new Engine();
  let keyrings = [], channels = {}, settings = { ...DEF_SETTINGS }, syncCfg = {}, syncTimer = 0, syncBusy = false;
  const cache = new Map(), queue = [], unpatch = [], own = new Map();
  let observer = null, styleEl = null, scanTimer = 0, running = false, alive = false, toastEl = null, toastT = 0, sendOk = false;
  const sendingOwn = new WeakSet();
  // (36) Such-Index: "cid:mid" -> {cid, mid, t, text, kid}; gespeichert nur verschlüsselt (searchidx.js), ein Fach je Schlüsselbund
  const idx = new Map(), idxDirty = new Set();
  let idxBoxes = {}, idxReady = null, idxTimer = 0;
  // (3.9.7) Schlüsselbunde und Sync-Einstellungen auf diesem Gerät verschlüsselt, wenn „Schützen…“ an ist (tresor.js)
  const tresor = new Tresor({ engine, laden: k => host.load(k), speichern: (k, v) => host.save(k, v), sitzung: host.sitzung, konto: discordKonto(), weitere: host.weitere });
  const gesperrt = () => tresor.zustand === "zu";

  // ---------- Speicher ----------
  async function loadAll() {
    channels = (await host.load("channels")) || {};
    settings = { ...DEF_SETTINGS, ...((await host.load("settings")) || {}) };
    customLangs = (await host.load("sprachen")) || {};
    qrUsed = (await host.load("qr_benutzt")) || [];
    loadExts((await host.load("erweiterungen")) || []);
    applyLang();
  }
  // (38) Sprache: automatisch wie Discord (oder Browser), Deutsch, Englisch oder eigene Sprachdatei (gleiches Format wie die App)
  let customLangs = {}, qrUsed = [], exts = [], extRaw = [];
  // (118) Erweiterungen: gleiches JSON-Format wie in der App (Textbausteine, Ersetzungen, Sprachen) – kein fremder Code
  function loadExts(list) {
    exts = []; extRaw = [];
    for (const o of list) { try { exts.push(EXT.parse(o)); extRaw.push(o); } catch (e) { console.warn("[Tropfen] Erweiterung:", e.message); } }
    for (const e of exts) if (e.sprache) customLangs[String(e.sprache.sprache || e.id).toLowerCase().slice(0, 12)] = e.sprache;
  }
  function applyLang() {
    let loc = "";
    try { loc = (host.locale && host.locale()) || document.documentElement.lang || navigator.language; } catch {}
    T = pickLang(settings.lang || "auto", loc, customLangs);
  }
  /** Schlüsselbunde und Sync-Einstellungen (neu) einlesen – beim Start, nach dem Entsperren und wenn ein anderes Fenster etwas ändert. */
  let ladeKette = Promise.resolve();
  function geheimLaden(nurKeyrings = false) {
    return ladeKette = ladeKette.then(async () => {
      let kr = [], sy = {};
      try {
        if (await tresor.start() === "zu") { if (tresor.fehler) throw new Error(tresor.fehler); }
        else { kr = await tresor.lesen("keyrings", []); if (!nurKeyrings) sy = await tresor.lesen("sync", {}); }
      } catch (e) { toast("Achtung: " + e.message, true, 10000); }
      keyrings = kr; if (!nurKeyrings || gesperrt()) syncCfg = sy;
      cache.clear(); fpFill();
      if (gesperrt()) {                                                   // auch schon Entschlüsseltes wieder zu
        idx.clear(); idxDirty.clear(); idxBoxes = {}; idxReady = null; own.clear(); clearTimeout(syncTimer);
        document.querySelectorAll(".trpf-box").forEach(e => e.remove()); document.querySelectorAll("[data-trpf-hide]").forEach(e => e.removeAttribute("data-trpf-hide"));
      } else if (alive) idxLoad();
      scanSoon();
    });
  }
  /** Sind die gespeicherten Schlüsselbunde offen? Sonst fragt ein Fenster nach dem Passwort; „Später“ → TresorZu. */
  let offenP = null;
  function offen() {
    if (!gesperrt()) return Promise.resolve();
    if (!offenP) offenP = new Promise((res, rej) => {
      let gut = false;
      const inhalt = h("div", {}, h("h2", {}, "Gespeicherte Schlüsselbunde entsperren"));
      const bg = modal(inhalt, () => { offenP = null; if (gut) res(); else rej(new TresorZu()); });
      inhalt.append(schutzUI().entsperren(() => { gut = true; bg.close(); }, () => bg.close()));
      setTimeout(() => inhalt.querySelector("input")?.focus(), 30);
    });
    return offenP;
  }
  const schutzUI = () => tresorUI({ h, T, tresor, download, pick: pickFiles, klassen: { hinweis: "trpf-note", warnung: "trpf-warn" }, vorSperren: () => idxDirty.size ? idxSave() : null,
    nachher: async () => { await geheimLaden(); refreshButtons(); if (syncReady()) runSync(true).catch(() => {}); } });
  const geheimSpeichern = (k, v) => tresor.schreiben(k, v).catch(e => { toast(`Nicht gespeichert: ${T(e.message)}`, true, 10000); throw e; });
  const nebenbei = p => { p.catch(() => {}); return p; };                 // Fehler steht schon im Hinweis
  const saveSync = () => nebenbei(geheimSpeichern("sync", syncCfg));
  // (1.4) Zeichenlimit: „auto“ = 4000 mit Nitro, sonst 2000
  function limitNow() {
    if (settings.limit !== "auto") return Math.max(500, +settings.limit || 2000);
    try { const u = host.userStore()?.getCurrentUser?.(); return u && u.premiumType > 0 ? 4000 : 2000; } catch { return 2000; }
  }
  const saveKeyrings = () => nebenbei(geheimSpeichern("keyrings", keyrings));
  const saveChannels = () => host.save("channels", channels);
  const saveSettings = () => host.save("settings", settings);
  const allKeyrings = () => [STD, ...keyrings];
  const krById = id => allKeyrings().find(k => k.id === id) || null;
  const chan = cid => channels[cid] || {};
  const chanKr = cid => krById(chan(cid).kr) || null;
  const isOn = cid => !!chan(cid).on;
  function setChan(cid, patch) {
    if (patch.on && !chan(cid).on) patch.since = Date.now();
    channels[cid] = { ...chan(cid), ...patch }; saveChannels(); refreshButtons();
  }
  const curCid = () => { try { return host.selectedChannelId() || urlCid(); } catch { return urlCid(); } };
  const urlCid = () => (location.pathname.match(/\/channels\/[^/]+\/(\d+)/) || [])[1] || null;
  const chanName = cid => { try { const c = host.channelStore()?.getChannel?.(cid); return c ? (c.name ? "#" + c.name : (c.rawRecipients || []).map(r => r.global_name || r.username).join(", ") || "Direktnachricht") : "Kanal"; } catch { return "Kanal"; } };

  // ---------- Meldungen ----------
  function toast(text, err = false, ms = 3500) {
    if (toastEl) toastEl.remove();
    toastEl = h("div", { class: "trpf-toast" + (err ? " err" : "") }, String(text));
    document.body.append(toastEl);
    clearTimeout(toastT); toastT = setTimeout(() => { toastEl && toastEl.remove(); toastEl = null; }, ms);
  }
  /** (3.9.7, Grok C-23) lange Rechnung (Datei, langer Text): nach 1,5 s ein Hinweis mit „Abbrechen“ (wie in der PC-App) */
  function mitAbbruch(p, text) {
    let el = null;
    const uhr = setTimeout(() => {
      if (engine.mode !== "worker") return;
      if (toastEl) toastEl.remove();
      clearTimeout(toastT);
      toastEl = el = shield(h("div", { class: "trpf-toast" }, text, " ", h("button", { onclick: () => p.abbrechen() }, "Abbrechen")));
      document.body.append(el);
    }, 1500);
    const weg = () => { clearTimeout(uhr); if (el) { el.remove(); if (toastEl === el) toastEl = null; } };
    p.then(weg, weg);
    return p;
  }
  function download(bytes, name, type = "application/octet-stream") {
    const url = URL.createObjectURL(new Blob([bytes], { type }));
    const a = h("a", { href: url, download: name, style: "display:none" }); document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }
  function pickFiles(accept, multiple = false) {
    return new Promise(res => {
      const i = h("input", { type: "file", accept, multiple, style: "display:none", onchange: () => { res([...i.files]); i.remove(); }, oncancel: () => { res([]); i.remove(); } });
      document.body.append(i); i.click();
    });
  }

  // ---------- Senden: Nachricht vor dem Absenden verschlüsseln ----------
  function stageFor() { return [1, 2, 3].includes(+settings.stage) ? +settings.stage : 3; }
  /** Schlüsselbund zum Senden. Ist der gewählte gesperrt oder gelöscht, wird NICHT still mit den öffentlichen
   *  Standard-Schlüsseln verschlüsselt (3.9.7) – das sähe aus wie geheim, wäre es aber nicht. */
  function needKr(cid) {
    const kr = chanKr(cid);
    if (kr) return kr;
    if (gesperrt()) throw new TresorZu();
    if (chan(cid).kr) throw new Error(KR_FEHLT);
    return STD;
  }
  function failSend(text, e) {
    const bg = modal(h("div", {},
      h("h2", {}, "Tropfen: nicht gesendet"),
      h("div", { class: "trpf-warn" }, "Die Nachricht wurde NICHT gesendet (auch nicht unverschlüsselt): " + (e && e.message || e)),
      h("div", { class: "trpf-note" }, "Dein Text:"), h("textarea", { readOnly: true, value: text }),
      h("button", { class: "pri", onclick: () => { navigator.clipboard?.writeText(text); toast("Kopiert."); } }, "Kopieren"),
      h("button", { onclick: () => bg.close() }, "Schließen")));
    if (e && e.kind === "zu") offen().catch(() => {});                       // gleich darüber: entsperren
  }
  function patchSending() {
    const MA = host.messageActions();
    if (!MA || typeof MA.sendMessage !== "function") { console.warn("[Tropfen] sendMessage nicht gefunden"); return false; }
    unpatch.push(host.patch(MA, "sendMessage", (orig, args) => {
      const [cid, msg, ...rest] = args;
      if (!cid || !isOn(cid) || !msg || typeof msg.content !== "string" || !msg.content.trim() || sendingOwn.has(msg) || looksLikeQ32(msg.content))
        return orig(...args);
      const text = msg.content, st = stageFor();
      let kr; try { kr = needKr(cid); } catch (e) { failSend(text, e); return Promise.resolve(undefined); }
      return (async () => {
        toast(st === 3 ? T("Tropfen verschlüsselt (S3, ein paar Sekunden) …") : fill("Tropfen verschlüsselt (S{0}) …", st), false, 15000);
        let parts;
        const hw = [];                                      // (Grok C-15) Erweiterungen sagen, wenn sie nichts tun konnten
        try { parts = await engine.call("encodeParts", EXT.beforeEncrypt(exts, text, hw), kr, st, limitNow()); }
        catch (e) { toastEl && toastEl.remove(); failSend(text, e); return undefined; }
        toastEl && toastEl.remove();
        if (hw.length) toast(hw.map(x => T(x)).join(" – "), true, 8000);
        let res;
        for (const p of parts) own.set(p.code, { kind: "ok", plain: p.plain, stage: st, kr: kr.name, kid: kr.id });
        if (own.size > 200) own.delete(own.keys().next().value);
        for (let i = 0; i < parts.length; i++) {
          const m = { ...msg, content: parts[i].code };
          sendingOwn.add(m);
          res = await orig(cid, m, ...(i === 0 ? rest : rest.map(o => (o && typeof o === "object" ? { ...o, messageReference: undefined } : o))));
        }
        if (parts.length > 1) toast(`Lange Nachricht: in ${parts.length} Teilen gesendet.`);
        return res;
      })();
    }));
    if (typeof MA.editMessage === "function") unpatch.push(host.patch(MA, "editMessage", (orig, args) => {
      const [cid, mid, body, ...rest] = args;
      if (!cid || !isOn(cid) || !body || typeof body.content !== "string" || !body.content.trim() || looksLikeQ32(body.content)) return orig(...args);
      const text = body.content;
      return (async () => {
        let parts;
        const hw = [];
        try { parts = await engine.call("encodeParts", EXT.beforeEncrypt(exts, text, hw), needKr(cid), stageFor(), limitNow()); }
        catch (e) { failSend(text, e); return undefined; }
        if (hw.length) toast(hw.map(x => T(x)).join(" – "), true, 8000);
        if (parts.length > 1) { failSend(text, "Zu lang für eine bearbeitete Nachricht (Teile nur beim Senden)."); return undefined; }
        own.set(parts[0].code, { kind: "ok", plain: parts[0].plain, stage: stageFor(), kr: needKr(cid).name, kid: needKr(cid).id });
        return orig(cid, mid, { ...body, content: parts[0].code }, ...rest);
      })();
    }));
    const UA = host.uploadActions && host.uploadActions();
    if (UA && typeof UA.uploadFiles === "function") unpatch.push(host.patch(UA, "uploadFiles", (orig, args) => {
      const o = args[0];
      const pm = o && o.parsedMessage;
      if (!o || !isOn(o.channelId) || !pm || typeof pm.content !== "string" || !pm.content.trim() || looksLikeQ32(pm.content)) return orig(...args);
      const text = pm.content;
      return (async () => {
        let parts;
        const hw = [];
        try { parts = await engine.call("encodeParts", EXT.beforeEncrypt(exts, text, hw), needKr(o.channelId), stageFor(), limitNow()); if (parts.length > 1) throw new Error("Bildunterschrift zu lang"); }
        catch (e) { failSend(text, e); return undefined; }
        if (hw.length) toast(hw.map(x => T(x)).join(" – "), true, 8000);
        own.set(parts[0].code, { kind: "ok", plain: parts[0].plain, stage: stageFor(), kr: needKr(o.channelId).name, kid: needKr(o.channelId).id });
        return orig({ ...o, parsedMessage: { ...pm, content: parts[0].code } }, ...args.slice(1));
      })();
    }));
    return true;
  }

  // ---------- Empfangen: Tropfen-Nachrichten erkennen und entschlüsseln ----------
  function tryOrder(cid, stage) {
    const first = chanKr(cid);
    const rest = settings.tryAll || !first ? allKeyrings().filter(k => k !== first) : [];
    const list = first ? [first, ...rest] : rest;
    return stage === 3 ? list.slice(0, 8) : list;
  }
  async function decryptText(cid, content, stage, allowS1) {
    let last = null;
    const order = allowS1 && !stage ? [chanKr(cid) || STD] : tryOrder(cid, stage);
    for (const kr of order) {
      try {
        const r = await engine.call("decode", content, kr, allowS1);
        if (!chanKr(cid) && kr.id !== "std") { setChan(cid, { kr: kr.id }); toast(`${chanName(cid)} nutzt jetzt den Schlüsselbund „${kr.name}“.`); }
        return { ...r, kr: kr.name, kid: kr.id };
      } catch (e) {
        last = e;
        if (e.kind !== "auth") break;
      }
    }
    throw last || new Error("kein Schlüsselbund");
  }
  function msgInfo(li) {
    const m = li.id.match(/^chat-messages-(\d+)-(\d+)$/);
    if (!m) return null;
    const [, cid, mid] = m;
    let msg = null;
    try { msg = host.messageStore()?.getMessage?.(cid, mid) || null; } catch {}
    const contentEl = li.querySelector(`[id="message-content-${mid}"]`);
    let content = msg ? msg.content : null;
    if (content == null && contentEl) {
      const c = contentEl.cloneNode(true); c.querySelectorAll("time,[class*='timestamp']").forEach(x => x.remove()); content = c.textContent;
    }
    // .trpf – und (32) PNG-Bilder in Kanälen mit Tropfen: könnten eine versteckte Tropfen-Datei tragen
    const atts = (msg && msg.attachments || []).filter(a => /\.trpf$/i.test(a.filename || "") || (/\.png$/i.test(a.filename || "") && isOn(cid)))
      .map(a => /\.png$/i.test(a.filename || "") ? { ...a, stego: true } : a);
    let plainOwn = false, mine = false;
    try {
      const me = host.currentUserId && host.currentUserId(), c = chan(cid), ts = msg && msg.timestamp ? +new Date(msg.timestamp) : 0;
      mine = !!(me && msg && msg.author && msg.author.id === me);
      plainOwn = !!(mine && c.on && c.since && ts > c.since + 1000 && (msg.content || "").trim() && !looksLikeQ32(msg.content) && !own.has(msg.content));
    } catch {}
    const accEl = li.querySelector(`[id="message-accessories-${mid}"]`);
    return { cid, mid, li, content: content || "", contentEl, accEl, atts, plainOwn, mine, ts: msg && msg.timestamp ? +new Date(msg.timestamp) : 0, author: msg && msg.author && msg.author.id };
  }
  function boxFor(info) {
    let box = info.li.querySelector(`.trpf-box[data-mid="${info.mid}"]`);
    if (box) return box;
    box = h("div", { class: "trpf-box", "data-mid": info.mid });
    if (info.contentEl && info.contentEl.parentElement) info.contentEl.after(box);            // unter dem Text
    else if (info.accEl && info.accEl.parentElement) info.accEl.before(box);                  // Nachricht nur mit Anhang
    else return null;
    return box;
  }
  function render(info, st) {
    const box = boxFor(info);
    if (!box) return;
    const key = JSON.stringify([st.kind, st.plain, st.err, st.kr, st.stage, st.text, info.atts.length]);
    if (box.dataset.key === key) return;
    box.dataset.key = key; box.textContent = "";
    box.className = "trpf-box" + (st.kind === "wait" ? " wait" : st.kind === "err" ? " err" : "");
    if (st.kind === "wait") box.append(h("span", { class: "trpf-meta" }, `Tropfen S${st.stage || "?"} – entschlüssele …`));
    else if (st.kind === "ok") { if (settings.badge !== false) box.append(h("span", { class: "trpf-meta trpf-s" + st.stage }, `Tropfen S${st.stage} · ${st.kr}`)); const hw = []; box.append(EXT.afterDecrypt(exts, st.plain, hw)); if (hw.length) box.append(h("span", { class: "trpf-meta" }, " " + hw.map(x => T(x)).join(" – "))); }
    else if (st.kind === "err") {
      box.append(h("span", { class: "trpf-meta" }, `Tropfen${st.stage ? " S" + st.stage : ""} – ${st.err}`));
      box.append(h("button", { onclick: () => openPanel(info.cid) }, "Schlüsselbund wählen …"),
        h("button", { onclick: () => { cache.delete(ckey(info)); scanSoon(); } }, "Nochmal"));
    } else if (st.kind === "click") {
      box.append(h("span", { class: "trpf-meta" }, `Tropfen S${st.stage}`),
        h("button", { onclick: () => { cache.set(ckey(info), { kind: "wait", stage: st.stage }); queue.unshift(info); pump(); scanSoon(); } }, "Entschlüsseln"));
    }
    for (const a of info.atts) box.append(fileButton(info, a));
    if (info.contentEl) { if (settings.hide && (st.kind === "ok")) info.contentEl.setAttribute("data-trpf-hide", ""); else info.contentEl.removeAttribute("data-trpf-hide"); }
  }
  function fileButton(info, a) {
    const wrap = h("div", {});
    const btn = h("button", { onclick: async () => {
      btn.disabled = true; btn.textContent = T(`${a.filename}: lade …`);
      try {
        let data = await host.fetchBytes(a.url);
        if (a.stego) {
          const hidden = await mitAbbruch(engine.call("stegoExtract", data), "Lese das Bild …");
          if (!hidden) { btn.textContent = T(`${a.filename}: kein Versteck`); return; }
          data = hidden;
        }
        btn.textContent = T(`${a.filename}: entschlüssele …`);
        let out = null, last = null;
        for (const kr of tryOrder(info.cid, 3)) {
          try { out = await engine.call("decryptFile", data, kr); out.kr = kr.name; break; }
          catch (e) { last = e; if (e.kind !== "auth") break; }
        }
        if (!out) throw last || new Error("kein Schlüsselbund passt");
        const type = mimeOf(out.name);
        btn.textContent = T(`Speichern: ${out.name}`); btn.disabled = false;
        btn.onclick = () => download(out.data, out.name, type);
        dragOut(btn, out.name, type, out.data);
        wrap.append(h("span", { class: "trpf-meta" }, `Entschlüsselt: S${out.stage} · ${out.kr} · ${out.name} (${fmtSize(out.size)})`));
        const url = URL.createObjectURL(new Blob([out.data], { type }));
        if (type.startsWith("image/")) wrap.append(h("img", { src: url }));
        else if (type.startsWith("video/")) wrap.append(h("video", { src: url, controls: true }));
        else if (type.startsWith("audio/")) wrap.append(h("audio", { src: url, controls: true }));
        else if (type.startsWith("text/") && out.size < 200000) wrap.append(h("div", { style: "margin-top:6px;font-family:monospace;font-size:12px;max-height:240px;overflow:auto" }, new TextDecoder().decode(out.data)));
      } catch (e) { btn.disabled = false; btn.textContent = T(`${a.filename}: ${T(e.message)} – nochmal`); }
    } }, a.stego ? `${a.filename}: Versteck prüfen` : `Entschlüsseln: ${a.filename}`);
    wrap.prepend(btn);
    return wrap;
  }
  const ckey = info => info.mid + ":" + info.content.length + ":" + info.content.slice(0, 40) + info.content.slice(-40);
  const stats = { scans: 0 };
  function scan() {
    scanTimer = 0; stats.scans++;
    if (!alive) return;
    injectButtons();
    const lis = document.querySelectorAll('li[id^="chat-messages-"]');
    for (const li of lis) {
      const info = msgInfo(li);
      if (!info) continue;
      const k = ckey(info);
      let st = cache.get(k);
      if (st === undefined && own.has(info.content)) { st = own.get(info.content); cache.set(k, st); if (st && st.kind === "ok") idxAdd(info.cid, info.mid, st.plain, st.kid); }
      if (st === undefined) {
        const stage = guessStage(info.content);
        const letters = (info.content.match(/[A-Za-z]/g) || []).length;
        const s1 = !stage && isOn(info.cid) && (letters >= 8 || (info.mine && letters >= 1));
        if (!stage && !s1 && info.plainOwn) { st = PLAIN_WARN; cache.set(k, st); render(info, st); continue; }
        if (!stage && !s1 && !info.atts.length) { cache.set(k, null); continue; }
        if (!stage && !s1) st = { kind: "files" };
        else if (settings.auto && (stage !== 3 || engine.mode === "worker")) { st = { kind: "wait", stage, s1 }; queue.push(info); }
        else st = { kind: "click", stage };
        cache.set(k, st);
        if (cache.size > 2000) cache.delete(cache.keys().next().value);
      }
      if (st) render(info, st);
    }
    pump();
  }
  async function pump() {
    if (running) return;
    running = true;
    try {
      while (alive && queue.length) {
        const info = queue.shift(), k = ckey(info), st = cache.get(k);
        if (!st || st.kind !== "wait") continue;
        if (!document.getElementById(`chat-messages-${info.cid}-${info.mid}`)) { cache.delete(k); continue; }
        let res;
        try {
          const r = await decryptText(info.cid, info.content, st.stage, !!st.s1);
          res = { kind: "ok", plain: r.plain, stage: r.stage, kr: r.kr, kid: r.kid };
          idxAdd(info.cid, info.mid, r.plain, r.kid);
        } catch (e) {
          res = st.s1 ? (info.plainOwn ? PLAIN_WARN : null) : { kind: "err", stage: st.stage, err: e.kind === "auth" ? "kein passender Schlüsselbund" : e.message };
        }
        cache.set(k, res);
        const li = document.getElementById(`chat-messages-${info.cid}-${info.mid}`);
        if (li) { const ni = msgInfo(li); if (ni && res) render(ni, res); else if (ni && !res && ni.atts.length) render(ni, { kind: "files" }); else if (ni && !res) removeBox(ni); }
      }
    } finally { running = false; }
  }
  function removeBox(info) { info.li.querySelector(`.trpf-box[data-mid="${info.mid}"]`)?.remove(); }
  const scanSoon = () => { if (!scanTimer) scanTimer = setTimeout(scan, 120); };

  // ---------- (36) Such-Index ----------
  function idxLoad() {
    if (gesperrt()) return Promise.resolve();                              // ohne Schlüsselbunde sähe jedes Fach wie verfallen aus
    if (!idxReady) idxReady = (async () => {
      idxBoxes = (await host.load("suche")) || {};
      for (const [kid, box] of Object.entries(idxBoxes)) {
        const kr = krById(kid);
        const ents = kr ? await engine.call("idxOpen", kr, box).catch(() => null) : null;
        if (!ents) { delete idxBoxes[kid]; continue; }                 // Schlüsselbund weg/geändert -> Fach verfällt
        for (const [cid, mid, t, text] of ents) idx.set(cid + ":" + mid, { cid, mid, t, text, kid });
      }
    })().catch(e => { console.warn("[Tropfen] Such-Index:", e); });
    return idxReady;
  }
  async function idxAdd(cid, mid, text, kid) {
    if (!settings.index || !text || !kid) return;
    await idxLoad();
    const key = cid + ":" + mid, old = idx.get(key);
    text = String(text).slice(0, MAX_TEXT);
    if (old && old.text === text && old.kid === kid) return;
    if (old && old.kid !== kid) idxDirty.add(old.kid);
    idx.set(key, { cid, mid, t: snowflakeTime(mid), text, kid });
    if (idx.size > MAX_ENTRIES) {                                       // älteste zuerst weg
      const all = [...idx.entries()].sort((a, b) => a[1].t - b[1].t);
      for (const [k2, e] of all.slice(0, idx.size - MAX_ENTRIES)) { idx.delete(k2); idxDirty.add(e.kid); }
    }
    idxDirty.add(kid);
    clearTimeout(idxTimer); idxTimer = setTimeout(() => idxSave().catch(() => {}), 4000);
  }
  async function idxSave() {
    clearTimeout(idxTimer); idxTimer = 0;
    if (gesperrt()) return;                                                 // (gespeicherte Fächer sind nicht geladen – nicht überschreiben)
    await idxLoad();
    const kids = [...idxDirty]; idxDirty.clear();
    for (const kid of kids) {
      const kr = krById(kid);
      const ents = [...idx.values()].filter(e => e.kid === kid).sort((a, b) => a.t - b.t).map(e => [e.cid, e.mid, e.t, e.text]);
      if (!kr || !ents.length) { delete idxBoxes[kid]; continue; }
      idxBoxes[kid] = await engine.call("idxSeal", kr, ents);
    }
    await host.save("suche", idxBoxes);
  }
  async function idxClear(kid) {
    for (const [k, e] of idx) if (!kid || e.kid === kid) idx.delete(k);
    if (kid) delete idxBoxes[kid]; else idxBoxes = {};
    await host.save("suche", idxBoxes);
  }
  function jumpTo(e) {
    let gid = "@me";
    try { gid = host.channelStore()?.getChannel?.(e.cid)?.guild_id || "@me"; } catch {}
    const path = `/channels/${gid}/${e.cid}/${e.mid}`;
    try { if (host.navigate && host.navigate(path) !== false) return true; } catch {}
    const li = document.getElementById(`chat-messages-${e.cid}-${e.mid}`);
    if (li) { li.scrollIntoView({ block: "center" }); return true; }
    try { history.pushState({}, "", path); dispatchEvent(new PopStateEvent("popstate")); return true; } catch { return false; }
  }

  // ---------- Knopf in der Chat-Leiste ----------
  const lockBtn = extra => h("button", { class: "trpf-btn" + (extra || ""), type: "button",
    onclick: e => { e.preventDefault(); toggle(curCid()); },
    oncontextmenu: e => { e.preventDefault(); openPanel(curCid()); } });
  const liveBtn = () => h("button", { class: "trpf-btn trpf-livebtn", type: "button", title: "Tropfen Live-Link – Ton über ein virtuelles Kabel (wie die Live-Leiste der App)",
    onclick: e => { e.preventDefault(); live.open(); }, oncontextmenu: e => { e.preventDefault(); openPanel(curCid()); } }, icon("live"));
  function injectButtons() {
    const cid = curCid();
    let any = false;
    for (const ta of document.querySelectorAll('form [class*="channelTextArea"]')) {
      const bar = ta.querySelector('[class^="buttons"], [class*=" buttons_"]');
      if (!bar) continue;
      any = true;
      if (!bar.querySelector(":scope > .trpf-btn")) bar.prepend(liveBtn(), lockBtn());
    }
    const flo = document.querySelector(".trpf-float");
    if (any) flo && flo.remove();
    else if (!flo && document.querySelector('form [role="textbox"]')) document.body.append(lockBtn(" trpf-float"));   // Ersatz, falls Discord die Leiste umbaut
    refreshButtons(cid);
  }
  function refreshButtons(cid = curCid()) {
    for (const b of document.querySelectorAll(".trpf-btn:not(.trpf-livebtn)")) {
      const on = cid && isOn(cid), kr = chanKr(cid);
      const fehlt = on && !kr && (gesperrt() ? "gesperrt" : chan(cid).kr ? "Schlüsselbund fehlt" : "");
      const state = [on, stageFor(), kr && kr.id, fehlt].join("|");
      if (b.dataset.state === state) continue;
      b.dataset.state = state;
      b.classList.toggle("on", !!on);
      b.title = T(fehlt ? `Tropfen AN, aber: ${fehlt} – Nachrichten werden nicht gesendet, bis das behoben ist (Rechtsklick: Einstellungen)` : on ? `Tropfen AN – S${stageFor()} mit „${(kr || STD).name}“ (Klick: aus · Rechtsklick: Einstellungen)`
        : "Tropfen AUS – Nachrichten gehen unverschlüsselt raus (Klick: an · Rechtsklick: Einstellungen)");
      b.replaceChildren(icon(on ? "schloss" : "offen"), on ? h("small", {}, "S" + stageFor()) : "");
    }
    // (1.4) farbiger Rand ums Eingabefeld: zeigt Stufe und dass verschlüsselt wird (abschaltbar)
    const on = cid && isOn(cid) && settings.rim !== false;
    for (const f of document.querySelectorAll('[class*="channelTextArea"]')) {
      if (f.parentElement && f.parentElement.closest('[class*="channelTextArea"]')) continue;
      f.classList.toggle("trpf-rim", !!on);
      for (const n of [1, 2, 3]) f.classList.toggle("trpf-rim" + n, !!on && stageFor() === n);
      if (on) f.dataset.trpfRim = `Tropfen S${stageFor()} · ${(chanKr(cid) || (gesperrt() ? { name: T("gesperrt") } : chan(cid).kr ? { name: T("Schlüsselbund fehlt") } : STD)).name}`; else delete f.dataset.trpfRim;
    }
  }
  function toggle(cid) {
    if (!cid) return toast("Erst einen Kanal öffnen.", true);
    if (!sendOk && !isOn(cid)) return toast("Tropfen kann das Senden in dieser Discord-Version nicht abfangen – Verschlüsseln ist aus Sicherheitsgründen gesperrt. Entschlüsseln geht.", true, 8000);
    if (isOn(cid)) { setChan(cid, { on: false }); return toast("Tropfen aus – Nachrichten in diesem Kanal gehen unverschlüsselt raus."); }
    if (gesperrt()) { offen().then(() => toggle(cid), () => {}); return; }
    if (!chanKr(cid) && keyrings.length) { setChan(cid, { on: true }); openPanel(cid, "Wähle den Schlüsselbund für diesen Kanal."); return; }
    setChan(cid, { on: true });
    const kr = chanKr(cid) || STD;
    toast(kr === STD ? "Tropfen an – ACHTUNG: Standard-Schlüssel sind öffentlich. Für echte Geheimhaltung einen eigenen Schlüsselbund anlegen (Rechtsklick)."
      : `Tropfen an – S${stageFor()} mit „${kr.name}“.`, kr === STD, 6000);
  }

  // ---------- Fenster ----------
  // Tastatur-/Fokus-Ereignisse nicht zu Discord durchlassen (sonst greifen Discords Tastenkürzel bzw. Fokusfallen)
  function shield(el) {
    for (const t of ["keydown", "keyup", "keypress", "input", "beforeinput", "paste", "copy", "cut", "focusin", "focusout"])
      el.addEventListener(t, e => { if (!(t === "keydown" && e.key === "Escape" && el.classList.contains("trpf-bg"))) e.stopPropagation(); });
    return el;
  }
  function modal(content, onClose) {
    const bg = shield(h("div", { class: "trpf-bg", onmousedown: e => { if (e.target === bg) close(); } }, h("div", { class: "trpf-panel" }, content)));
    const esc = e => { if (e.key === "Escape" && bg.isConnected && bg === [...document.querySelectorAll(".trpf-bg")].pop()) { e.stopPropagation(); close(); } };
    let zu = false;
    function close() { bg.remove(); document.removeEventListener("keydown", esc, true); if (!zu) { zu = true; if (onClose) onClose(); } }
    document.addEventListener("keydown", esc, true);
    document.body.append(bg);
    bg.close = close;
    return bg;
  }
  function openPanel(cid, hint, view) {
    document.querySelectorAll(".trpf-bg").forEach(b => b.close ? b.close() : b.remove());
    const root = h("div", {});
    const bg = modal(root);
    buildPanel(root, cid, hint, () => bg.close(), view);
    setTimeout(() => root.querySelector("input[type=text],textarea")?.focus(), 30);
  }
  const strip = k => ({ name: k.name, s1_master: k.s1_master, s2_master: k.s2_master, s3_master: k.s3_master, s3_zusatzschluessel: k.s3_zusatzschluessel || "", kalender: k.kalender || null });
  const safeFile = n => (n || "bund").replace(/[<>:"/\\|?*\x00-\x1f]+/g, "_").slice(0, 60);
  async function addKeyring(k, replaceId) {
    await offen();                                                          // gesperrt: erst entsperren, dann weiter – nichts geht verloren
    k = { ...strip(k), id: replaceId || "k" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6) };
    k.name = (k.name || "").replace(/[\x00-\x1f\x7f]/g, "").replace(/\s+/g, " ").trim().slice(0, 60);
    if (!k.name) throw new Error("Bitte einen Namen angeben.");
    k.fingerabdruck = await engine.call("fingerprint", k); k.fpv = FP_VERSION;     // (3.9.7, E4) langsam, im Worker
    const same = keyrings.find(x => x.id !== replaceId && fold(x.name) === fold(k.name));
    if (same) { k.id = same.id; k.name = same.name; }
    keyrings = keyrings.filter(x => x.id !== k.id && x.id !== replaceId).concat(k).sort((a, b) => fold(a.name).localeCompare(fold(b.name)));
    if (replaceId && replaceId !== k.id) for (const c of Object.keys(channels)) if (channels[c].kr === replaceId) channels[c].kr = k.id;
    await geheimSpeichern("keyrings", keyrings); saveChannels(); cache.clear(); scanSoon(); syncSoon();
    return k;
  }
  async function decryptFileBytes(data, cid) {
    let last = null;
    for (const kr of tryOrder(cid, 3)) {
      try { const out = await mitAbbruch(engine.call("decryptFile", data, kr), "Entschlüssele …"); out.kr = kr.name; return out; }
      catch (e) { last = e; if (e.kind !== "auth") break; }
    }
    throw last && last.kind === "auth" ? new Error("Kein Schlüsselbund passt zu dieser Datei.") : (last || new Error("kein Schlüsselbund"));
  }
  function preview(out) {
    const type = mimeOf(out.name), wrap = h("div", {});
    wrap.append(h("span", { class: "trpf-meta" }, `Entschlüsselt: S${out.stage} · ${out.kr} · ${out.name} (${fmtSize(out.size)})`),
      dragOut(h("button", { class: "pri", onclick: () => download(out.data, out.name, type) }, `Speichern: ${out.name}`), out.name, type, out.data));
    const url = URL.createObjectURL(new Blob([out.data], { type }));
    if (type.startsWith("image/")) wrap.append(h("img", { src: url }));
    else if (type.startsWith("video/")) wrap.append(h("video", { src: url, controls: true }));
    else if (type.startsWith("audio/")) wrap.append(h("audio", { src: url, controls: true }));
    else if (type.startsWith("text/") && out.size < 200000) wrap.append(h("div", { style: "margin-top:6px;font-family:monospace;font-size:12px;max-height:240px;overflow:auto;white-space:pre-wrap" }, new TextDecoder().decode(out.data)));
    return wrap;
  }
  function krSelect(cid, withAuto) {
    const cur = cid && chan(cid).kr;
    return h("select", {},
      withAuto ? h("option", { value: "" }, "– automatisch (der passende wird gemerkt) –") : null,
      allKeyrings().map(k => h("option", { value: k.id, selected: cur ? cur === k.id : (!withAuto && k === (keyrings[0] || STD)) }, fpOf(k) ? `${k.name}  ·  ${fpOf(k)}` : k.name)));
  }

  /** Einstellungs-Oberfläche – im Fenster (Rechtsklick auf das Schloss) und in den Plugin-Einstellungen. Alles in EINEM Fenster
      (Unteransichten statt weiterer Fenster), damit Eingabefelder auch in Discords Einstellungs-Dialog funktionieren. */
  // ---------- (1.4) Hinweise beim ersten Start ----------
  function showNotice() {
    const root = h("div", {});
    const bg = modal(root);
    root.append(h("h2", {}, "Tropfen – bitte einmal lesen"),
      h("ul", { style: "margin:0 0 10px 18px;line-height:1.5" },
        h("li", {}, "Client-Mods wie BetterDiscord und Vencord verstoßen gegen die Discord-Nutzungsbedingungen. Gesperrt wird dafür selten – das Risiko trägst du."),
        h("li", {}, "Die Standard-Schlüssel sind öffentlich (nur Tarnung). Für echte Geheimhaltung einen eigenen Schlüsselbund anlegen und nur persönlich/über den Schlüsseltausch weitergeben."),
        h("li", {}, "Die Verschlüsselung ist gegen Testvektoren und die Tropfen-App geprüft, aber nicht von unabhängiger Seite auditiert. Keine Gewähr (MIT-Lizenz)."),
        h("li", {}, "Live-Link über Funkgeräte: Im Amateurfunk ist Verschlüsselung verboten; PMR446/Freenet/CB je nach Land eingeschränkt."),
        h("li", {}, "Weitergabe/Nutzung in anderen Ländern: dort geltende Gesetze zu Verschlüsselung beachten.")),
      h("div", { style: "text-align:right" }, h("button", { class: "pri", onclick: () => { settings.notice = 1; saveSettings(); bg.close(); } }, "Verstanden")));
  }

  // ---------- Geräte-Sync (wie die App 3.9) ----------
  const syncReady = () => syncCfg.auto && syncCfg.pw && ["gist", "repo", "server"].includes(syncCfg.art);
  function syncSoon() { if (!syncReady()) return; clearTimeout(syncTimer); syncTimer = setTimeout(() => runSync(true).catch(() => {}), 3000); }
  /** Kanäle, deren Schlüsselbund gelöscht wurde: verschlüsselt der Kanal, bleibt die Wahl stehen – Senden meldet dann, dass er
   *  fehlt, statt still die öffentlichen Standard-Schlüssel zu nehmen. */
  function krWeg(weg) { for (const c of Object.keys(channels)) if (channels[c].kr && channels[c].kr !== "std" && weg(channels[c].kr) && !channels[c].on) delete channels[c].kr; }
  function adoptKeyrings(list, dev) {
    keyrings = list.sort((a, b) => fold(a.name).localeCompare(fold(b.name)));
    krWeg(id => !keyrings.some(k => k.id === id));
    syncCfg.dev = dev; saveKeyrings(); saveChannels(); cache.clear(); scanSoon(); fpFill();
  }
  // (3.9.7, E4) Fingerabdruck = langsame Ableitung. Ältere (schnell berechnete) Werte werden nie angezeigt, sondern im
  // Hintergrund einer nach dem anderen neu gerechnet; bis dahin zeigt die Liste „…“.
  const fpOf = k => k.id !== "std" && k.fpv === FP_VERSION ? k.fingerabdruck : "";
  let fpBusy = false;
  async function fpFill() {
    if (fpBusy) return; fpBusy = true;
    try {
      for (;;) {
        const k = keyrings.find(x => x.fpv !== FP_VERSION);
        if (!k || !alive) break;
        const fp = await engine.call("fingerprint", strip(k));
        if (keyrings.includes(k)) { k.fingerabdruck = fp; k.fpv = FP_VERSION; await saveKeyrings(); }
      }
    } catch { /* (nächster Start versucht es wieder) */ } finally { fpBusy = false; }
  }
  const syncMsg = st => fill("{0} neu, {1} geändert, {2} gelöscht – {3} Schlüsselbunde auf allen Geräten.", st.neu, st.geaendert, st.geloescht, st.eintraege);
  async function runSync(silent, pw = syncCfg.pw) {
    if (syncBusy) throw new Error("Abgleich läuft schon.");
    if (!host.http) throw new Error("Diese Plugin-Version kann nicht ins Netz – bitte neu installieren.");
    if (!pw) throw new Error("Bitte das Sync-Passwort eingeben.");
    syncBusy = true;
    try {
      const r = await syncOnce({ http: host.http, engine, cfg: syncCfg, keyrings, dev: syncCfg.dev, pw });
      adoptKeyrings(r.keyrings, r.dev);
      if (r.gist_id) syncCfg.gist_id = r.gist_id;
      syncCfg.letzter = new Date().toLocaleString("de-DE"); saveSync();
      if (!silent || r.stats.neu + r.stats.geaendert + r.stats.geloescht) toast(T("⟳ Geräte-Sync: ") + syncMsg(r.stats));
      return r;
    } catch (e) { if (silent) toast("Geräte-Sync: " + e.message, true, 6000); throw e; }
    finally { syncBusy = false; }
  }

  function buildPanel(root, cid, hint, close, startView) {
    shield(root);
    let view = startView || { name: "main" };
    const go = v => { view = v; draw(); setTimeout(() => root.querySelector("input[type=text],textarea")?.focus(), 30); };
    const back = () => h("button", { onclick: () => go({ name: "main" }) }, "← Zurück");
    const status = h("div", {});
    const say = (text, bad) => { status.className = bad ? "trpf-warn" : "trpf-note"; status.textContent = T(text); };

    function viewMain() {
      root.append(h("h2", {}, "Tropfen" + (cid ? " – " + chanName(cid) : "")));
      if (hint) root.append(h("div", { class: "trpf-warn" }, hint));
      if (cid) {
        const sel = krSelect(cid, true);
        sel.onchange = () => { setChan(cid, { kr: sel.value || undefined }); hint = null; draw(); };
        root.append(h("h3", {}, "Dieser Kanal"),
          h("label", {}, h("input", { type: "checkbox", checked: isOn(cid), onchange: e => { if (e.target.checked && !sendOk) { e.target.checked = false; return toggle(cid); } setChan(cid, { on: e.target.checked }); draw(); } }),
            " Meine Nachrichten hier verschlüsseln (Schloss in der Chat-Leiste)"),
          h("label", {}, "Schlüsselbund:", sel));
        if ((chanKr(cid) || STD) === STD && isOn(cid)) root.append(h("div", { class: "trpf-warn" }, "Standard-Schlüssel sind öffentlich (stehen in der Tropfen-Hilfe) – nur Tarnung, keine Geheimhaltung."));
        root.append(h("button", { class: "pri", onclick: () => sendFile(cid) }, "Datei verschlüsseln & senden …"),
          h("button", { onclick: () => sendStego(cid) }, "Datei im Bild verstecken & senden …"));
      }
      root.append(h("h3", {}, "Live-Link (Ton über ein virtuelles Kabel)"),
        h("button", { class: "pri", onclick: () => { close && close(); live.open(); } }, "Live-Link öffnen …"),
        h("div", { class: "trpf-note" }, "Wie die Live-Leiste der Tropfen-App: Tropfen sendet als „Mikrofon“ in Discord-Voice (über VB-CABLE) und hört mit – verbinden, Text, Dateien und Sprachnachrichten in beide Richtungen, mit der App, der Web-App oder einem anderen Plugin. Schlüsseltausch quantensicher (X25519 + ML-KEM-1024)."));
      root.append(h("h3", {}, "Dateien & Text"),
        h("button", { onclick: () => go({ name: "file" }) }, "Datei entschlüsseln / verschlüsseln …"),
        h("button", { onclick: () => go({ name: "text" }) }, "Text ver-/entschlüsseln …"),
        h("button", { onclick: () => go({ name: "search" }) }, "In entschlüsselten Nachrichten suchen …"),
        h("button", { onclick: () => go({ name: "hilfe" }) }, "Hilfe & Dokumentation …"));
      root.append(h("h3", {}, "Geräte-Sync"),
        h("button", { onclick: () => go({ name: "sync" }) }, "⟳ Schlüsselbunde mit PC/Handy abgleichen …"),
        h("div", { class: "trpf-note" }, syncCfg.letzter ? "Zuletzt abgeglichen: " + syncCfg.letzter : "Noch nicht eingerichtet."));
      root.append(h("h3", {}, "Schlüsselbunde (Personen)"));
      if (gesperrt()) root.append(schutzUI().entsperren(draw), status); else bundeListe();
      viewMainRest();
    }
    function viewSchutz() {
      root.append(h("h2", {}, "Gespeicherte Schlüsselbunde schützen"), schutzUI().schutz(), h("div", { style: "text-align:right" }, back()));
    }
    function bundeListe() {
      root.append(h("div", { class: "trpf-row" }, h("span", { class: "n" }, STD.name), h("span", { class: "fp" }, "öffentlich")));
      for (const k of keyrings) {
        let armed = false, t = 0;
        const del = h("button", { class: "bad", onclick: () => {
          if (!armed) { armed = true; del.textContent = T("Wirklich löschen?"); t = setTimeout(() => { armed = false; del.textContent = T("Löschen"); }, 4000); return; }
          clearTimeout(t);
          keyrings = keyrings.filter(x => x !== k); saveKeyrings(); syncSoon(); idxClear(k.id);
          krWeg(id => id === k.id);
          saveChannels(); cache.clear(); draw(); } }, "Löschen");
        root.append(h("div", { class: "trpf-row" }, h("span", { class: "n", title: k.name }, k.name), h("span", { class: "fp" }, fpOf(k) || "…"),
          h("button", { onclick: () => go({ name: "edit", k }) }, "Bearbeiten"),
          h("button", { title: "Einmal-QR: Schlüsselbund per Kamera an ein anderes Gerät geben", onclick: () => go({ name: "qr", k }) }, "▦ QR"),
          h("button", { onclick: async () => download(new TextEncoder().encode(await engine.call("bundleToJson", strip(k))), safeFile(k.name) + ".json", "application/json") }, "Exportieren"),
          del));
      }
      root.append(h("button", { class: "pri", onclick: () => go({ name: "edit", k: null }) }, "+ Neuer Schlüsselbund"),
        h("button", { onclick: () => importFiles() }, "Importieren (Tropfen-.json) …"),
        h("button", { onclick: () => go({ name: "paste" }) }, "Einfügen (JSON-Text oder QR-Link) …"), status);
      root.append(h("div", { class: "trpf-note" }, "Gleiches Format wie die Tropfen-App (gespeicherte Personen in %APPDATA%\\Tropfen\\schluesselbuende). ",
        "Schlüssel nie über Discord schicken – persönlich, per USB oder per Tropfen-Tausch."),
        h("div", { class: "trpf-row" }, h("span", { class: "n" }, "Gespeicherte Schlüsselbunde:", " ", schutzUI().zustandText()), h("button", { onclick: () => go({ name: "schutz" }) }, "Schützen…")));
    }
    function viewMainRest() {
      const stSel = h("select", { onchange: () => { settings.stage = +stSel.value; saveSettings(); refreshButtons(); } },
        [3, 2, 1].map(s => h("option", { value: s, selected: stageFor() === s }, s === 3 ? "S3 – höchste Sicherheit (Standard, ein paar Sekunden je Nachricht)" : s === 2 ? "S2 – schnell, stark" : "S1 – nur Tarnung")));
      const limSel = h("select", { onchange: () => { settings.limit = limSel.value === "auto" ? "auto" : +limSel.value; saveSettings(); } },
        [["auto", `automatisch (jetzt ${limitNow()})`], [2000, "2000 Zeichen (normal)"], [4000, "4000 Zeichen (Nitro)"]].map(([v, t]) => h("option", { value: v, selected: String(settings.limit) === String(v) }, t)));
      const cb = (key, text) => h("label", {}, h("input", { type: "checkbox", checked: !!settings[key], onchange: e => { settings[key] = e.target.checked; saveSettings(); cache.clear(); scanSoon(); } }), " " + text);
      const langs = languages(customLangs);
      const lgSel = h("select", { onchange: () => { settings.lang = lgSel.value; saveSettings(); applyLang(); cache.clear(); refreshButtons(); scanSoon(); draw(); } },
        [["auto", "automatisch (wie Discord)"], ...Object.entries(langs)].map(([v, n]) => h("option", { value: v, selected: (settings.lang || "auto") === v }, n)));
      const lgLoad = h("button", { onclick: async () => {
        const [f] = await pickFiles(".json,application/json");
        if (!f) return;
        try {
          const d = JSON.parse(await f.text());
          if (!validLang(d) || !d.sprache) throw new Error("Das ist keine Tropfen-Sprachdatei.");
          customLangs[String(d.sprache).toLowerCase().slice(0, 12)] = d; await host.save("sprachen", customLangs);
          settings.lang = String(d.sprache).toLowerCase().slice(0, 12); saveSettings(); applyLang(); cache.clear(); refreshButtons(); scanSoon(); draw();
          toast(`Sprache „${d.name || d.sprache}“ geladen.`);
        } catch (e) { toast(e.message, true); }
      } }, "Sprachdatei laden …");
      const extBox = h("div", {}, exts.map((e, i) => h("div", { class: "trpf-row" }, h("span", { class: "n", title: e.beschreibung }, "" + e.name + (e.version ? " " + e.version : "")),
        h("button", { class: "bad", onclick: async () => { extRaw.splice(i, 1); await host.save("erweiterungen", extRaw); loadExts(extRaw); applyLang(); draw(); } }, "Entfernen"))),
        h("button", { onclick: async () => {
          const [f] = await pickFiles(".json,application/json"); if (!f) return;
          try { const o = JSON.parse(await f.text()); const e = EXT.parse(o); const i = extRaw.findIndex(x => x.id === e.id); if (i >= 0) extRaw[i] = o; else extRaw.push(o);
            await host.save("erweiterungen", extRaw); loadExts(extRaw); applyLang(); toast(`Erweiterung „${e.name}“ geladen.`); draw(); }
          catch (e) { toast(e.message, true, 6000); }
        } }, "Erweiterung laden …"));
      root.append(h("h3", {}, "Erweiterungen"), extBox, h("div", { class: "trpf-note" }, "Textbausteine, Ersetzungen und Sprachen – eine JSON-Datei, gleich wie in der Tropfen-App (docs/ERWEITERUNGEN.md im Repository). Erweiterungen enthalten keinen Programmcode."));
      root.append(h("h3", {}, "Einstellungen"), h("label", {}, "Sprache / Language:", lgSel), lgLoad, h("label", {}, "Bis Stufe:", stSel), h("label", {}, "Nachrichtenlänge:", limSel),
        cb("auto", "Empfangene Tropfen-Nachrichten automatisch entschlüsseln"),
        cb("tryAll", "Passt der Kanal-Schlüsselbund nicht: alle anderen probieren"),
        cb("hide", "Geheimtext unter der entschlüsselten Nachricht klein machen"),
        cb("rim", "Farbigen Rand ums Eingabefeld zeigen, solange verschlüsselt wird (mit Stufe und Schlüsselbund)"),
        cb("badge", "Stufe und Schlüsselbund an jeder entschlüsselten Nachricht anzeigen"),
        cb("index", "Entschlüsselte Nachrichten für die Suche merken (nur verschlüsselt gespeichert)"),
        host.noSelfUpdate ? h("div", { class: "trpf-note" }, "Aktualisiert sich mit der Tropfen-Browser-Erweiterung.") : cb("autoUpdate", host.writeSelf ? "Automatisch aktualisieren (neueste Version von GitHub, mit Prüfsumme – im Hintergrund)" : "Neue Versionen melden (Vencord: zum Aktualisieren VENCORD_INSTALLIEREN.bat erneut ausführen)"),
        host.noSelfUpdate ? null : h("button", { onclick: () => autoUpdate(true) }, "⟳ Jetzt nach Updates suchen"),
        h("div", { class: "trpf-note" }, `Plugin-Version ${PLUGIN_VERSION}`));
      root.append(h("div", { class: "trpf-note" }, `Rechenwerk: ${T(engine.mode === "worker" ? "eigener Thread (Discord bleibt flüssig)" : "Hauptthread – S3 nur auf Klick")} · ${host.client}. `,
        "Erwähnungen, Emoji-Kürzel und Links wirken in verschlüsselten Nachrichten nicht. Client-Mods verstoßen gegen die Discord-Nutzungsbedingungen."));
    }

    function viewEdit(k) {
      const f = {};
      const gewuerfelt = new Set();                              // (3.9.7) Stärke wie in der App (vorsichtig geschätzt)
      const field = (key, label, val, ph) => {
        f[key] = h("input", { type: "text", value: val || "", spellcheck: false, autocomplete: "off", placeholder: ph || "" });
        if (!/master|zusatz/.test(key)) return h("label", {}, label, f[key]);
        const anz = h("small", { class: "trpf-note" });
        f[key]._staerke = () => {
          const v = f[key].value;
          if (!v || /^(hex|datei):/i.test(v.trim())) { anz.textContent = ""; return; }
          const [t, lvl] = strengthText(estimateBits(v, gewuerfelt.has(v)));
          anz.textContent = T(t); anz.style.color = lvl === "err" ? "#e5484d" : lvl === "warn" ? "#d9a400" : "#3fb950";
        };
        f[key].addEventListener("input", f[key]._staerke); f[key]._staerke();
        return h("label", {}, label, f[key], anz);
      };
      const calOn = h("input", { type: "checkbox", checked: !!(k && k.kalender && k.kalender.aktiv) });
      root.append(h("h2", {}, k ? `„${k.name}“ bearbeiten` : "Neuer Schlüsselbund"),
        field("name", "Name (Person oder Gruppe)", k && k.name, "z. B. Anna"),
        field("s1_master", "Master S1", k && k.s1_master), field("s2_master", "Master S2", k && k.s2_master),
        field("s3_master", "Master S3", k && k.s3_master), field("s3_zusatzschluessel", "Zusatzschlüssel (Text, hex:… oder datei:…)", k && k.s3_zusatzschluessel),
        h("label", {}, calOn, " Kalender aktiv"), field("datum", "Kalender-Datum (YYYY-MM-DD oder TT.MM.JJJJ, nur wenn aktiv)", k && k.kalender && k.kalender.datum),
        h("button", { onclick: () => {
          f.s1_master.value = genSecret(6); f.s2_master.value = genSecret(6); f.s3_master.value = genSecret(9); f.s3_zusatzschluessel.value = genSecret(9);
          for (const k of ["s1_master", "s2_master", "s3_master", "s3_zusatzschluessel"]) { gewuerfelt.add(f[k].value); f[k]._staerke(); }
        } }, "Alles zufällig erzeugen"),
        status,
        h("div", { style: "text-align:right" }, back(),
          h("button", { class: "pri", onclick: async () => {
            try {
              say("prüfe …");
              const nk = { name: f.name.value, s1_master: f.s1_master.value, s2_master: f.s2_master.value, s3_master: f.s3_master.value,
                s3_zusatzschluessel: f.s3_zusatzschluessel.value, kalender: calOn.checked || f.datum.value.trim() ? { aktiv: calOn.checked, datum: f.datum.value.trim() } : null };
              await engine.call("bundleParse", JSON.stringify({ format: "Tropfen-Schluesselbund", version: 4, ...strip(nk) }), nk.name);
              const saved = await addKeyring(nk, k && k.id);
              if (cid && !chan(cid).kr) setChan(cid, { kr: saved.id });
              toast(`„${saved.name}“ gespeichert.`); go({ name: "main" });
            } catch (e) { say(e.message, true); }
          } }, "Speichern")));
    }

    function viewPaste() {
      const ta = h("textarea", { placeholder: '{"format": "Tropfen-Schluesselbund", …} – oder Einmal-QR-Link' }), name = h("input", { type: "text", placeholder: "Name (falls nicht im JSON)" });
      const code = h("input", { type: "text", placeholder: "Code zum QR (8 Zeichen)", style: "display:none", autocomplete: "off" });
      let fraglich = null;                             // {k, text, name}: wartet auf „Trotzdem übernehmen“ (C-30)
      root.append(h("h2", {}, "Schlüsselbund einfügen"), ta, name, code, status,
        h("div", { style: "text-align:right" }, back(),
          h("button", { class: "pri", onclick: async ev => {
            // (Grok C-30) Prüfsumme/Prüfwert passen nicht: erst beim zweiten Klick („Trotzdem übernehmen“) übernehmen
            const btn = ev.currentTarget, nimm = async k => { const s = await addKeyring(k); fraglich = null; toast(fill("„{0}“ übernommen.", s.name)); go({ name: "main" }); };
            const warne = (k, w) => { fraglich = { k, text: ta.value, name: name.value }; btn.textContent = T("Trotzdem übernehmen");
                                      say(T(w) + " " + T("Mit veränderten Schlüsseln wären neue Nachrichten für die Gegenstelle unlesbar – nur übernehmen, wenn du weißt, warum die Datei anders ist."), true); };
            try {
              if (fraglich && fraglich.text === ta.value && fraglich.name === name.value) return await nimm(fraglich.k);
              fraglich = null; btn.textContent = T("Übernehmen");
              if (looksLikeQR(ta.value)) {
                const r = await qrTake({ engine, used: qrUsed, saveUsed: l => host.save("qr_benutzt", l), addKeyring, offen }, ta.value.trim(), code, name.value.trim());
                if (r.needCode) return say("Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.", true);
                if (r.warn) return warne(r.k, r.warn);
                toast(fill("„{0}“ übernommen.", r.k.name)); go({ name: "main" });
                return;
              }
              const k = await engine.call("bundleParse", ta.value, name.value.trim()); if (!k.name) throw new Error("Bitte einen Namen angeben.");
              if (k.warn) return warne(k, k.warn);
              await nimm(k);
            } catch (e) { say(e.message, true); }
          } }, "Übernehmen")));
    }

    function viewQR(k) {
      root.append(h("h2", {}, "▦ Einmal-QR – " + k.name), qrShow({ h, T, engine, onError: e => say(e.message, true) }, k), status,
        h("div", { style: "text-align:right" }, back()));
    }

    function viewText() {
      const sel = krSelect(cid, false);
      const inp = h("textarea", { placeholder: "Klartext zum Verschlüsseln – oder Tropfen-Text (S1/S2/S3) zum Entschlüsseln" });
      const out = h("textarea", { readOnly: true, placeholder: "Ergebnis" });
      const kr = () => krById(sel.value) || STD;
      root.append(h("h2", {}, "Text ver-/entschlüsseln"), h("label", {}, "Schlüsselbund:", sel), inp,
        h("button", { class: "pri", onclick: async () => {
          if (!inp.value) return say("Erst Text eingeben.", true);
          say(`verschlüssele (S${stageFor()}) …`);
          try {
            const hw = []; out.value = await mitAbbruch(engine.call("encode", EXT.beforeEncrypt(exts, inp.value, hw), kr(), stageFor()), "Verschlüssele …");
            say(T(`Verschlüsselt: S${stageFor()} mit „${kr().name}“ – ${out.value.length} Zeichen, in der Tropfen-App lesbar.`) + [...hw, ...langHinweis(inp.value.length, out.value.length)].map(x => " – " + T(x)).join(""), hw.length > 0);
          }
          catch (e) { say(e.message, true); }
        } }, `Verschlüsseln`),
        h("button", { onclick: async () => {
          if (!inp.value.trim()) return say("Erst Tropfen-Text einfügen.", true);
          say("entschlüssele …");
          const stage = guessStage(inp.value);
          let last = null;
          for (const k of [kr(), ...allKeyrings().filter(x => x !== kr())]) {
            try { const r = await engine.call("decode", inp.value, k, !stage); out.value = r.plain; say(fill("Entschlüsselt: S{0} · „{1}“", r.stage, k.name)); return; }
            catch (e) { last = e; if (e.kind !== "auth") break; }
          }
          out.value = ""; say(last && last.kind === "auth" ? "Kein Schlüsselbund passt." : (last ? last.message : "Fehler"), true);
        } }, "Entschlüsseln"),
        out, h("button", { onclick: () => { navigator.clipboard?.writeText(out.value); say("Kopiert."); } }, "Ergebnis kopieren"),
        status, h("div", { style: "text-align:right" }, back()));
    }

    function viewFile() {
      const sel = krSelect(cid, false), res = h("div", { class: "trpf-box", style: "display:none" });
      const busy = t => { res.style.display = ""; res.className = "trpf-box wait"; res.textContent = T(t); };
      root.append(h("h2", {}, "Dateien"),
        h("h3", {}, "Entschlüsseln (.trpf von der Tropfen-App oder aus Discord)"),
        h("button", { class: "pri", onclick: async () => {
          const [file] = await pickFiles(".trpf,*/*");
          if (!file) return;
          busy(`${file.name}: entschlüssele …`);
          try { const out = await decryptFileBytes(new Uint8Array(await file.arrayBuffer()), cid); res.className = "trpf-box"; res.replaceChildren(preview(out)); }
          catch (e) { res.className = "trpf-box err"; res.textContent = T(e.message); }
        } }, ".trpf-Datei wählen & entschlüsseln …"),
        h("h3", {}, "Verschlüsseln"), h("label", {}, "Schlüsselbund:", sel),
        h("button", { onclick: async () => {
          const [file] = await pickFiles("*/*");
          if (!file) return;
          const k = krById(sel.value) || STD, st = Math.max(2, stageFor());
          busy(`${file.name}: verschlüssele (S${st}) …`);
          try {
            const enc = await mitAbbruch(engine.call("encryptFile", new Uint8Array(await file.arrayBuffer()), file.name, st, k), `${file.name}: verschlüssele (S${st}) …`);
            download(enc, file.name + ".trpf");
            res.className = "trpf-box"; res.textContent = fill("{0}.trpf gespeichert (S{1}, „{2}“, {3}).", file.name, st, k.name, fmtSize(enc.length));
          } catch (e) { res.className = "trpf-box err"; res.textContent = T(e.message); }
        } }, "Datei wählen, verschlüsseln & speichern …"),
        h("button", { onclick: async () => {
          const files = await new Promise(res => { const i = h("input", { type: "file", webkitdirectory: true, multiple: true, style: "position:fixed;left:-9999px", onchange: () => { res([...i.files]); i.remove(); } }); document.body.append(i); i.click(); });
          if (!files.length) return;
          const k = krById(sel.value) || STD, st = Math.max(2, stageFor()), top = (files[0].webkitRelativePath || files[0].name).split("/")[0] || "Ordner";
          busy(`${top}: ${files.length} Dateien packen & verschlüsseln (S${st}) …`);
          try {
            const dirs = new Set(); for (const f of files) { const p = (f.webkitRelativePath || f.name).split("/"); for (let i = 1; i < p.length; i++) dirs.add(p.slice(0, i).join("/")); }
            const list = []; for (const f of files) list.push({ path: f.webkitRelativePath || f.name, data: new Uint8Array(await f.arrayBuffer()), mtime: f.lastModified / 1000 });
            const tar = await engine.call("tarBuild", list, [...dirs].sort().map(p => ({ path: p })));
            const enc = await mitAbbruch(engine.call("encryptFile", tar, top + ".tar", st, k, { compress: false, typ: "Ordner (tar)", metaExtra: { ordner: true, dateien: files.length } }),
              `${top}: ${files.length} Dateien packen & verschlüsseln (S${st}) …`);
            download(enc, top + ".trpf");
            res.className = "trpf-box"; res.textContent = fill("{0}.trpf gespeichert ({1} Dateien, S{2}, {3}) – die Tropfen-App packt ihn wieder als Ordner aus.", top, files.length, st, fmtSize(enc.length));
          } catch (e) { res.className = "trpf-box err"; res.textContent = T(e.message); }
        } }, "Ordner wählen, verschlüsseln & speichern …"),
        cid ? h("button", { onclick: () => sendFile(cid, krById(sel.value)) }, "… und gleich in den Chat legen") : null,
        res, h("div", { style: "text-align:right" }, back()));
    }

    function viewSync() {
      if (gesperrt()) { root.append(h("h2", {}, "Geräte-Sync"), schutzUI().entsperren(draw), h("div", { style: "text-align:right" }, back())); return; }
      const ARTEN = [["gist", "Privater GitHub-Gist"], ["repo", "Privates GitHub-Repository"], ["server", "Eigener Sync-Server"], ["datei", "Nur Datei (exportieren / importieren)"]];
      const z = syncCfg, inp = (v, ph, type = "text") => h("input", { type, value: v || "", placeholder: ph || "" });
      const art = h("select", {}, ARTEN.map(([k, l]) => h("option", { value: k, selected: (z.art || "gist") === k }, l)));
      const token = inp(z.token, "GitHub-Token bzw. Server-Token", "password"), gid = inp(z.gist_id, "leer = neu anlegen"),
        repo = inp(z.repo, "besitzer/name"), url = inp(z.url, "http://192.168.1.10:8765/derk"), pw = inp(z.pw, "auf allen Geräten gleich", "password");
      const keep = h("input", { type: "checkbox", checked: !!z.pw }), auto = h("input", { type: "checkbox", checked: !!z.auto });
      const rows = { gist: [h("label", {}, "Token:", token), h("label", {}, "Gist-ID:", gid)],
        repo: [h("label", {}, "Token:", token), h("label", {}, "Repository:", repo)],
        server: [h("label", {}, "Adresse:", url), h("label", {}, "Token:", token)], datei: [] };
      const box = h("div", {});
      const show = () => box.replaceChildren(...rows[art.value]);
      art.onchange = show; show();
      const store = () => {
        Object.assign(syncCfg, { art: art.value, token: token.value.trim(), gist_id: gid.value.trim(), repo: repo.value.trim(), url: url.value.trim(), auto: auto.checked });
        if (keep.checked && pw.value) syncCfg.pw = pw.value; else delete syncCfg.pw;
        saveSync();
      };
      const busy = t => say(t);
      root.append(h("h2", {}, "Geräte-Sync"),
        h("div", { class: "trpf-note" }, "PC, Handy und Discord teilen einen verschlüsselten Tresor mit deinen gespeicherten Schlüsselbunden – Änderungen und Löschungen wandern mit. Am Ablageort liegen nur verschlüsselte Daten. In der Tropfen-App: „⟳ Geräte-Sync…“ mit demselben Ort und Passwort. (Cloud-Ordner wie OneDrive kann Discord nicht selbst lesen – dafür in der App den Ordner nehmen und hier Gist/Server, oder Datei exportieren/importieren.)"),
        h("label", {}, "Ablageort:", art), box, h("label", {}, "Sync-Passwort:", pw),
        h("label", {}, keep, tresor.zustand === "offen" ? " Passwort hier merken (verschlüsselt wie die Schlüsselbunde)" : " Passwort hier merken (wie die Schlüsselbunde lesbar im Discord-Speicher – „Schützen…“ verschlüsselt beides)"),
        h("label", {}, auto, " beim Start und nach jeder Änderung automatisch abgleichen"),
        h("button", { class: "pri", onclick: async () => {
          store(); if (art.value === "datei") return say("Bei „Nur Datei“ die Knöpfe Exportieren/Importieren nehmen.", true);
          busy("Gleiche ab … (Schlüssel aus dem Passwort ableiten, Ablage lesen/schreiben)");
          try { const r = await runSync(false, pw.value); say("✓ " + syncMsg(r.stats) + (r.gist_id && !gid.value ? " " + fill("Gist-ID für die anderen Geräte: {0}", r.gist_id) : "")); gid.value = syncCfg.gist_id || ""; }
          catch (e) { say("Achtung: " + e.message, true); }
        } }, "⟳ Jetzt abgleichen"),
        h("button", { onclick: async () => {
          store(); if (!pw.value) return say("Bitte das Sync-Passwort eingeben.", true);
          busy("Exportiere …");
          try { const r = await engine.call("sync_export", keyrings, syncCfg.dev, pw.value); syncCfg.dev = r.dev; saveSync(); download(r.blob, "tropfen-sync.trps"); say("✓ tropfen-sync.trps gespeichert – auf dem anderen Gerät importieren (gleiches Passwort)."); }
          catch (e) { say("Achtung: " + e.message, true); }
        } }, "Tresor exportieren …"),
        h("button", { onclick: async () => {
          store(); if (!pw.value) return say("Bitte das Sync-Passwort des anderen Geräts eingeben.", true);
          const [file] = await pickFiles(".trps,*/*"); if (!file) return;
          busy("Importiere …");
          try { const r = await engine.call("sync_run", keyrings, syncCfg.dev, [new Uint8Array(await file.arrayBuffer())], pw.value); adoptKeyrings(r.keyrings, r.dev); saveSync(); say("✓ " + syncMsg(r.stats)); }
          catch (e) { say("Achtung: " + e.message, true); }
        } }, "Tresor importieren …"),
        status, h("div", { class: "trpf-note" }, syncCfg.letzter ? "Zuletzt abgeglichen: " + syncCfg.letzter : ""),
        h("div", { style: "text-align:right" }, back()));
    }

    function viewSearch() {
      const q = h("input", { type: "text", placeholder: "Suchbegriff …  (\"genaue Worte\", -ohne, kanal:name, von:1.1.2026, bis:31.1.2026)", value: view.q || "" });
      const list = h("div", { class: "trpf-hits" }), info = h("div", { class: "trpf-note" });
      let t = 0;
      const run = async () => {
        view.q = q.value;
        await idxLoad();
        const hits = idxSearch(idx.values(), q.value, chanName);
        list.replaceChildren(...hits.map(e => {
          const [a, b, c] = idxSnippet(e.text, q.value);
          const kr = krById(e.kid);
          return h("div", { class: "trpf-hit", tabindex: 0, role: "button", onclick: () => { if (jumpTo(e)) { close && close(); } else toast("Springen ging nicht – Kanal öffnen und hochscrollen.", true); },
            onkeydown: ev => { if (ev.key === "Enter") ev.target.click(); } },
            h("div", { class: "trpf-hit-h" }, chanName(e.cid) + " · " + new Date(e.t).toLocaleString() + (kr ? " · " + kr.name : "")),
            h("div", { "data-notr": "1" }, document.createTextNode(a), b ? h("mark", {}, document.createTextNode(b)) : "", document.createTextNode(c)));
        }));
        info.textContent = T(q.value.trim() ? `${hits.length}${hits.length >= 200 ? "+" : ""} Treffer · ${idx.size} Nachrichten im Index` : `${idx.size} entschlüsselte Nachrichten im Index.`);
      };
      q.oninput = () => { clearTimeout(t); t = setTimeout(run, 150); };
      let armed = false;
      const wipe = h("button", { class: "bad", onclick: async () => {
        if (!armed) { armed = true; wipe.textContent = T("Wirklich den ganzen Index löschen?"); setTimeout(() => { armed = false; wipe.textContent = T("Index löschen"); }, 4000); return; }
        await idxClear(); run(); } }, "Index löschen");
      root.append(h("h2", {}, "Suchen"), q, info, list,
        h("div", { class: "trpf-note" }, settings.index ? "Gemerkt wird jede Nachricht, die Tropfen entschlüsselt hat – gespeichert nur verschlüsselt mit dem jeweiligen Schlüsselbund, höchstens " + MAX_ENTRIES + " Nachrichten." :
          "Das Merken ist in den Einstellungen ausgeschaltet – gesucht wird nur im bisherigen Index."),
        h("div", { style: "display:flex;gap:6px;justify-content:space-between" }, wipe, back()));
      run();
    }

    function viewHilfe() {                     // (3.9.2) dieselbe Hilfe wie in der App (Teile A–E, alle Kapitel)
      root.append(h("h2", {}, "Hilfe & Dokumentation"), hilfeView(h, T.lang || "de"), h("div", { style: "text-align:right;margin-top:6px" }, back()));
    }

    function draw() {
      root.replaceChildren(); status.textContent = "";
      if (view.name === "edit") viewEdit(view.k);
      else if (view.name === "paste") viewPaste();
      else if (view.name === "text") viewText();
      else if (view.name === "file") viewFile();
      else if (view.name === "sync") viewSync();
      else if (view.name === "schutz") viewSchutz();
      else if (view.name === "search") viewSearch();
      else if (view.name === "hilfe") viewHilfe();
      else if (view.name === "qr") viewQR(view.k);
      else viewMain();
      if (close && view.name === "main") root.append(h("div", { style: "text-align:right" }, h("button", { onclick: close }, "Schließen")));
    }
    draw();
    return root;
  }
  const live = createLiveUI({ h, t: s => T(s), get tr() { return T; }, toast, download, allKeyrings, krById, chanKr, curCid, addKeyring, getSettings: () => settings, host, stage: () => stageFor(),
    saveSettings: () => saveSettings(), get keyrings() { return keyrings; } });
  // (Grok C-30) veränderte/beschädigte Schlüsselbunde nur nach ausdrücklicher Bestätigung – true = übernehmen
  function fraglichBestaetigen(liste) {
    return new Promise(res => {
      let ja = false;
      const bg = modal(h("div", {}, h("h3", {}, "Achtung: Schlüsselbund verändert oder beschädigt"),
        ...liste.map(k => h("div", { class: "trpf-warn" }, `${k.name}: ${T(k.warn)}`)),
        h("div", { class: "trpf-note" }, "Mit veränderten Schlüsseln wären neue Nachrichten für die Gegenstelle unlesbar – nur übernehmen, wenn du weißt, warum die Datei anders ist."),
        h("div", { class: "trpf-row" },
          h("button", { class: "pri", onclick: () => { ja = true; bg.close(); } }, "Trotzdem übernehmen"),
          h("button", { onclick: () => bg.close() }, "Nicht übernehmen"))), () => res(ja));
    });
  }
  async function importFiles() {
    const files = await pickFiles(".json,.txt,application/json", true);
    let n = 0; const msgs = [], fraglich = [];
    for (const file of files) {
      try {
        const k = await engine.call("bundleParse", await file.text(), file.name.replace(/\.(json|txt)$/i, "").replace(/_[0-9a-f]{8}$/, ""));
        if (k.warn) { fraglich.push(k); continue; }
        await addKeyring(k); n++;
      } catch (e) { msgs.push(`${file.name}: ${T(e.message)}`); }
    }
    if (fraglich.length) {
      if (await fraglichBestaetigen(fraglich)) {
        for (const k of fraglich) { try { await addKeyring(k); n++; } catch (e) { msgs.push(`${k.name}: ${T(e.message)}`); } }
      } else for (const k of fraglich) msgs.push(fill("„{0}“ nicht übernommen.", k.name));
    }
    if (files.length) toast((n === 1 ? T("1 Schlüsselbund übernommen.") : fill("{0} Schlüsselbunde übernommen.", n))
                            + (msgs.length ? " " + msgs.join(" · ") : ""), msgs.length > 0, 7000);
    document.querySelectorAll(".trpf-bg").forEach(b => b.close && b.close());
    if (files.length) openPanel(curCid());
  }
  // (32) Datei verschlüsseln und unsichtbar in einem Bild verstecken (sieht im Chat wie ein normales Foto aus)
  async function sendStego(cid) {
    const [file] = await pickFiles("*/*");
    if (!file) return;
    // Zweite Dateiauswahl über einen eigenen Knopf: Browser/Discord öffnen eine Dateiauswahl nur direkt nach einem Klick
    // (vorher blieb das zweite Fenster einfach aus und nichts passierte)
    const cov = await new Promise(res => {
      const bg = modal(h("div", {}, h("h3", {}, "Tarn-Bild"),
        h("div", { class: "trpf-note" }, `Datei: ${file.name}. In welchem Bild soll sie versteckt werden? (Foto, JPG, PNG, WebP … – zu kleine Bilder werden automatisch vergrößert)`),
        h("div", { class: "trpf-row" },
          h("button", { class: "pri", onclick: async () => { const [c] = await pickFiles("image/*"); bg.close(); res(c || null); } }, "Bild wählen …"),
          h("button", { onclick: () => { bg.close(); res(null); } }, "Ohne eigenes Bild (Farbbild)"))));
    });
    const st = Math.max(2, stageFor());
    let kr; try { kr = needKr(cid); } catch (e) { if (e.kind === "zu") offen().catch(() => {}); return toast(e.message, true, 8000); }
    toast(`${file.name}: verschlüssele (S${st}) …`, false, 60000);
    try {
      const enc = await mitAbbruch(engine.call("encryptFile", new Uint8Array(await file.arrayBuffer()), file.name, st, kr), `${file.name}: verschlüssele (S${st}) …`);
      const img = cov ? await Stego.imageFromFile(new Uint8Array(await cov.arrayBuffer()), cov.type) : null;
      const png = await mitAbbruch(engine.call("stegoEmbed", img, enc), "Verstecke im Bild …");
      const name = cov ? cov.name.replace(/\.[^.]+$/, "") + ".png" : "bild.png";
      toastEl && toastEl.remove();
      document.querySelectorAll(".trpf-bg").forEach(b => b.close ? b.close() : b.remove());
      const out = new File([png], name, { type: "image/png" });
      if (!(await host.upload(out, cid))) { download(png, name, "image/png"); toast("Hochladen ging nicht automatisch – das Bild wurde gespeichert, bitte in den Chat ziehen.", true, 7000); }
      else toast(`${name} liegt im Chat bereit – mit Enter senden. Empfänger: „Versteck prüfen“ unter dem Bild.`, false, 7000);
    } catch (e) { toast(e.message, true, 8000); }
  }
  async function sendFile(cid, kr) {
    const [file] = await pickFiles("*/*");
    if (!file) return;
    const st = Math.max(2, stageFor());
    if (!kr) { try { kr = needKr(cid); } catch (e) { if (e.kind === "zu") offen().catch(() => {}); return toast(e.message, true, 8000); } }
    toast(`${file.name}: verschlüssele (S${st}) …`, false, 60000);
    try {
      const enc = await mitAbbruch(engine.call("encryptFile", new Uint8Array(await file.arrayBuffer()), file.name, st, kr), `${file.name}: verschlüssele (S${st}) …`);
      const out = new File([enc], file.name + ".trpf", { type: "application/octet-stream" });
      toastEl && toastEl.remove();
      document.querySelectorAll(".trpf-bg").forEach(b => b.close ? b.close() : b.remove());
      if (!(await host.upload(out, cid))) { download(enc, out.name); toast("Hochladen ging nicht automatisch – die .trpf-Datei wurde gespeichert, bitte in den Chat ziehen.", true, 7000); }
      else toast(`${out.name} liegt im Chat bereit – mit Enter senden.`);
    } catch (e) { toast("Datei: " + e.message, true, 7000); }
  }

  // (3.9.4) Immer aktuell: neueste Plugin-Version aus dem GitHub-Release laden, Prüfsumme prüfen, Datei ersetzen
  // (BetterDiscord lädt das Plugin dann von selbst neu). Vencord kann sich nicht selbst ersetzen – dort nur ein Hinweis.
  let updTimer = 0, updBusy = false;
  async function autoUpdate(manual) {
    clearTimeout(updTimer);
    if (alive) updTimer = setTimeout(() => autoUpdate(false), UPD.INTERVAL);
    if (host.noSelfUpdate) { if (manual) toast("Tropfen auf discord.com aktualisiert sich mit der Browser-Erweiterung (Erweiterung → Info)."); return; }
    if ((!manual && settings.autoUpdate === false) || updBusy || !host.http) return;
    updBusy = true;
    try {
      const rel = await UPD.latestRelease((m, u, hd) => host.http(m, u, hd));
      const merk = { unterschrieben: settings.updUnterschrieben === true };
      let bytes;
      try { bytes = await UPD.fetchVerified((m, u, hd) => host.http(m, u, hd), rel, "Tropfen.plugin.js", merk); }
      finally { if (merk.unterschrieben && settings.updUnterschrieben !== true) { settings.updUnterschrieben = true; saveSettings(); } }
      const text = new TextDecoder().decode(bytes), ver = UPD.pluginVersionOf(text);
      if (!ver || UPD.vcmp(ver, PLUGIN_VERSION) <= 0) { if (manual) toast(`Tropfen-Plugin ${PLUGIN_VERSION} ist aktuell.`); return; }
      if (host.writeSelf) {
        await host.writeSelf(bytes);
        toast(`Tropfen-Plugin auf ${ver} aktualisiert (geprüft) – wird neu geladen.`, false, 8000);
      } else if (manual || settings.updHinweis !== ver) {
        settings.updHinweis = ver; saveSettings();
        toast(`Neue Tropfen-Version ${ver}: zum Aktualisieren VENCORD_INSTALLIEREN.bat erneut ausführen (${UPD.RELEASES}).`, false, 12000);
      }
    } catch (e) {
      if (manual || e.unterschriftFalsch) toast("Update: " + e.message, true, 8000);      // falsche Unterschrift: immer sagen
    } finally { updBusy = false; }
  }

  return {
    async start() {
      alive = true;
      await loadAll();
      styleEl = h("style", { id: "tropfen-css" }, CSS + LIVE_CSS + HILFE_CSS); document.head.append(styleEl);
      await engine.start(host.makeWorker);
      await geheimLaden();                                       // (3.9.7) Schlüsselbunde – braucht das Rechenwerk, wenn sie verschlüsselt liegen
      sendOk = patchSending();
      // (3.9.6) Discord im Browser: Schlüsselbunde teilt sich das Plugin mit dem Erweiterungs-Panel – Änderungen dort gleich übernehmen
      if (host.watch) host.watch(async k => {
        if (!alive) return;
        if (k === "tresor_sitzung" && !(await host.sitzung.laden())) await tresor.sperren();       // im anderen Fenster „Jetzt sperren“
        if (["keyrings", "tresor", "tresor_sitzung"].includes(k)) await geheimLaden(k === "keyrings");
      });
      if (gesperrt()) setTimeout(() => { if (alive && gesperrt()) offen().catch(() => {}); }, 1200);
      if (!sendOk) toast("Tropfen: Senden ließ sich nicht einbinden (Discord-Update?) – Entschlüsseln geht trotzdem.", true, 8000);
      observer = new MutationObserver(scanSoon);
      observer.observe(document.body, { childList: true, subtree: true });
      scan();
      setTimeout(() => idxLoad(), 2500);
      if (syncReady()) setTimeout(() => runSync(true).catch(() => {}), 4000);
      if (settings.notice !== 1) setTimeout(() => showNotice(), 1500);
      updTimer = setTimeout(() => autoUpdate(false), 30000);           // (3.9.4) immer aktuell: nach 30 s, dann alle 6 h
    },
    stop() {
      alive = false; clearTimeout(syncTimer); clearTimeout(updTimer);
      if (idxDirty.size) idxSave().catch(() => {});
      try { live.stop(); } catch {}
      for (const u of unpatch.splice(0)) { try { u(); } catch {} }
      observer && observer.disconnect(); observer = null;
      styleEl && styleEl.remove();
      document.querySelectorAll(".trpf-btn,.trpf-box,.trpf-bg,.trpf-toast,.trpf-float,.trpf-live").forEach(e => e.remove());
      document.querySelectorAll("[data-trpf-hide]").forEach(e => e.removeAttribute("data-trpf-hide"));
      engine.stop(); cache.clear(); queue.length = 0;
    },
    settingsPanel() { const root = h("div", { class: "trpf-panel", style: "width:auto;max-height:none;box-shadow:none" }); buildPanel(root, null, null, null); return root; },
    _autoUpdate: m => autoUpdate(m), _engine: engine, _openPanel: openPanel, _runSync: runSync, get _keyrings() { return keyrings; }, _stats: stats, _live: live, _idx: idx, _idxSave: () => idxSave(), get _exts() { return exts; },
  };
}

const MIME = { png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", gif: "image/gif", webp: "image/webp", avif: "image/avif", bmp: "image/bmp", svg: "image/svg+xml",
  mp4: "video/mp4", webm: "video/webm", mov: "video/quicktime", mkv: "video/x-matroska", mp3: "audio/mpeg", ogg: "audio/ogg", opus: "audio/ogg", wav: "audio/wav", m4a: "audio/mp4", flac: "audio/flac",
  txt: "text/plain", md: "text/plain", csv: "text/plain", log: "text/plain", json: "text/plain", pdf: "application/pdf" };
function mimeOf(name) { return MIME[(name.split(".").pop() || "").toLowerCase()] || "application/octet-stream"; }
function fmtSize(n) { for (const [u, d] of [["GiB", 2 ** 30], ["MiB", 2 ** 20], ["KiB", 1024]]) if (n >= d) return zahl(T, n / d) + " " + u; return fill("{0} Byte", n); }

/** Methode ersetzen (für Vencord / ohne Patcher). Rückgabe: Rückgängig-Funktion, oder Fehler wenn nicht möglich. */
export function genericPatch(obj, name, wrapper) {
  const orig = obj[name];
  const fn = function (...args) { return wrapper((...a) => orig.apply(this, a), args); };
  try { obj[name] = fn; } catch {}
  if (obj[name] !== fn) {
    Object.defineProperty(obj, name, { value: fn, configurable: true, writable: true });
    if (obj[name] !== fn) throw new Error("nicht ersetzbar: " + name);
  }
  return () => { if (obj[name] === fn) { try { obj[name] = orig; } catch { Object.defineProperty(obj, name, { value: orig, configurable: true, writable: true }); } } };
}

/** Datei in die Upload-Leiste legen: promptToUpload, sonst Einfügen-Ereignis im Textfeld. */
export async function uploadVia(uploadHandler, channelStore, file, cid) {
  try {
    if (uploadHandler && typeof uploadHandler.promptToUpload === "function" && channelStore) {
      const ch = channelStore.getChannel(cid);
      if (ch) { uploadHandler.promptToUpload([file], ch, 0); return true; }
    }
  } catch (e) { console.warn("[Tropfen] promptToUpload", e); }
  try {
    const box = document.querySelector('form [role="textbox"]');
    if (!box) return false;
    const dt = new DataTransfer(); dt.items.add(file);
    box.focus();
    box.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    return true;
  } catch { return false; }
}
