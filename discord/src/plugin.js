// Tropfen für Discord – gemeinsamer Teil für BetterDiscord, Vencord und (3.9.6) Discord im Browser (über die Erweiterung).
// host = {client, load(key), save(key, val), messageActions(), uploadActions(), messageStore(), channelStore(),
//         selectedChannelId(), patch(obj, name, wrapper) -> unpatch, fetchBytes(url), upload(file, channelId)}
import { STANDARD as FEHLERSCHUTZ, WAHL as SCHUTZ_WAHL } from "./fehlerschutz.js";
import { estimateBits, strengthText } from "./staerke.js";
import { Engine } from "./engine.js";
import { guessStage, looksLikeQ32, FP_VERSION, langHinweis, zusatzSatz } from "./core.js";
import { createLiveUI, LIVE_CSS } from "./liveui.js";
import { hilfeView, HILFE_CSS, kapitelZu } from "./hilfeui.js";
import * as UPD from "./selfupdate.js";
import { syncOnce } from "./syncnet.js";
import { suchView } from "./suchen.js";
import * as ORDNER from "./syncordner.js";
import { beideSatz } from "./sync.js";
import { groesse, pick as pickLang, languages, validLang, zahl } from "./i18n.js";
import "./lang/index.js";
import * as Stego from "./stego.js";
import { icon } from "./icons.js";
import { qrShow, qrTake, looksLike as looksLikeQR } from "./qrui.js";
import * as EXT from "./erweiterungen.js";
import { search as idxSearch, snippet as idxSnippet, snowflakeTime, MAX_ENTRIES, MAX_TEXT } from "./searchidx.js";
import { Tresor, TresorZu, discordKonto } from "./tresor.js";
import { passkey } from "./passkey.js";
import { tresorUI } from "./tresorui.js";
import * as KOPPELN from "./koppeln.js";
import { sperrTaste, tastenHoeren } from "./tasten.js";
import { ablegen, discordGrenze, fehlerSatz, GROESSEN, gruppen, name as teilDatei, teilName } from "./teile.js";
import { gleichInSich, seitWann, sicherheitView, SICHER_CSS } from "./sicherheit.js";
import { ausWahl, datum, GUELTIG } from "./angaben.js";
import { FORT_CSS, fortschrittZeile } from "./fortschritt.js";
import { ANGABEN_CSS, dateiFelder, giltSatz, gueltigFeld, notizZeile, offenSatz } from "./angabenui.js";
import { einmalSpeicher } from "./einmal.js";
import { Fassungen, fassungenView, gleicherInhalt, korbView, KORB_CSS, Papierkorb, unterschied } from "./papierkorb.js";
import { SIG_CSS, Signaturen, signaturView, sigZeile } from "./signaturen.js";
import { bundInfo, bundListe } from "./bundliste.js";
import { kartenWerk } from "./notfallkarte.js";
import { WEB } from "./downloads.js";
import { teilenView, zusammenView } from "./aufteilen.js";
import { genSecret, merkNeu, neueSchluessel } from "./wuerfeln.js";
import { ordnerWaehlen, einsammeln, auspacken, ordnerAnsicht } from "./ordner.js";
import { laenge } from "./quelle.js";
import { ablageBenutzen, dateiLesen, kopieren, kopiertSatz, mimeOf, vorschau } from "./helfer.js";
import { ablageLesen, ablageUhr, discordPC, schutzView, SCHUTZ_STANDARD, sperrUhr, TASTE_ERWEITERUNG } from "./wache.js";
import { ansichtWerk } from "./ansicht.js";
import { fassungEintrag, mitSperren, Protokoll, protokollView, syncEintrag, verlaufView } from "./protokoll.js";
import { tonSeite } from "./tonui.js";
import { laufwerkWerk, LW_CSS } from "./lwui.js";
import { aufraeumen } from "./senke.js";

const STD = { id: "std", name: "Standard (öffentlich bekannt)", s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS",
  s3_zusatzschluessel: "ÖLLERS55", kalender: null, fingerabdruck: "" };
const DEF_SETTINGS = { ...SCHUTZ_STANDARD, stage: 3, limit: "auto", auto: true, tryAll: true, hide: true, rim: true, badge: true, index: true, lang: "auto", autoUpdate: true };
/* global __TROPFEN_PLUGIN_VERSION__ */
export const PLUGIN_VERSION = typeof __TROPFEN_PLUGIN_VERSION__ !== "undefined" ? __TROPFEN_PLUGIN_VERSION__ : "0";
const PLAIN_WARN = { kind: "err", err: "ACHTUNG: diese Nachricht ging UNVERSCHLÜSSELT raus (Discord-Update? Tropfen konnte das Senden nicht abfangen)" };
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
.trpf-box button,.trpf-panel button{font:inherit;font-size:14px;padding:5px 12px;margin:4px 6px 2px 0;border:0;border-radius:6px;cursor:pointer;
 background:var(--button-secondary-background,#4e5058);color:var(--white-500,#fff)}
.trpf-panel button.pri{background:var(--brand-experiment,var(--brand-500,#5865f2))}
.trpf-panel button.bad{background:var(--status-danger,#da373c)}
.trpf-box img,.trpf-box video{display:block;max-width:400px;max-height:300px;margin-top:6px;border-radius:4px}
[data-trpf-hide] {max-height:1.3em;overflow:hidden;opacity:.45;font-size:11px!important;word-break:break-all}
.trpf-bg{position:fixed;inset:0;z-index:10000;background:rgba(0,0,0,.7);display:flex;align-items:center;justify-content:center}
.trpf-panel{width:min(740px,94vw);max-height:88vh;overflow:auto;padding:16px 20px;border-radius:8px;background:var(--modal-background,var(--background-primary,#313338));
 color:var(--text-normal,#dbdee1);font-size:14px;box-shadow:0 8px 32px rgba(0,0,0,.5)}
.trpf-panel h2{margin:0 0 8px;font-size:18px;color:var(--header-primary,#f2f3f5)}
.trpf-panel h3{margin:18px 0 8px;font-size:15px;color:var(--header-primary,#f2f3f5)}
.trpf-zustand{margin-top:12px;padding-top:6px;border-top:1px solid rgba(127,127,127,.25);font-size:12px;opacity:.7}.trpf-dazu{padding:1px 8px !important;font-size:12px !important}
.trpf-kopf{display:flex;align-items:center;gap:8px}.trpf-kopf h2{flex:1;min-width:0;margin:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.trpf-panel .trpf-sperren{margin:0;padding:4px 10px;font-size:13px}
.trpf-panel .trpf-zu{background:none;color:var(--text-muted,#949ba4);font-size:16px;margin:0}
.trpf-reiter{display:flex;flex-wrap:wrap;gap:2px;margin:10px 0 14px;border-bottom:1px solid var(--background-modifier-accent,rgba(255,255,255,.08));padding-bottom:8px}
.trpf-panel .trpf-reiter button{background:none;margin:0;padding:5px 10px;color:var(--text-muted,#b5bac1)}.trpf-panel .trpf-reiter button:hover{background:var(--background-modifier-hover,rgba(255,255,255,.06))}
.trpf-panel .trpf-reiter button.an{background:var(--background-modifier-selected,rgba(255,255,255,.1));color:var(--header-primary,#f2f3f5);font-weight:600}
.trpf-panel input[type=text],.trpf-panel input[type=search],.trpf-panel input[type=password],.trpf-panel textarea,.trpf-panel select{box-sizing:border-box;width:100%;padding:7px 9px;margin:3px 0 6px;border:0;border-radius:6px;
 background:var(--input-background,var(--background-tertiary,#1e1f22));color:var(--text-normal,#dbdee1);font:inherit}
.trpf-panel textarea{min-height:84px;font-size:14px;resize:vertical;font-variant-ligatures:none;font-feature-settings:"calt" 0}
.trpf-panel label{display:block;margin:7px 0}.trpf-panel input[type=checkbox]{width:16px;height:16px;vertical-align:-3px;margin:0}
.trpf-row{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;padding:6px 0;border-bottom:1px solid var(--background-modifier-accent,rgba(255,255,255,.06))}
.trpf-row:last-child{border-bottom:0}.trpf-knoepfe{display:flex;flex-wrap:wrap}.trpf-bund .trpf-knoepfe{flex-basis:100%}
.trpf-panel .trpf-row .bund-suche{flex:1;width:auto;min-width:160px;margin:0}.trpf-panel .trpf-row .bund-nach{width:auto;margin:0}
.trpf-row .n{flex:1;min-width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.trpf-row .fp{font-family:monospace;font-size:12px;color:var(--text-muted,#949ba4)}.trpf-row .fpw{font-size:13px;color:var(--text-muted,#949ba4)}
.trpf-note{font-size:13px;color:var(--text-muted,#a5abb3);margin:6px 0}
.trpf-hits{max-height:50vh;overflow:auto;margin:6px 0}.trpf-hit{padding:6px 8px;border-radius:6px;cursor:pointer;white-space:pre-wrap;word-break:break-word}.trpf-hit:hover,.trpf-hit:focus{background:var(--background-modifier-hover,rgba(255,255,255,.06));outline:none}.trpf-hit-h{font-size:11px;color:var(--text-muted,#949ba4)}.trpf-hit mark{background:#faa61a;color:#000;border-radius:2px}
.trpf-warn{font-size:13px;color:var(--text-warning,#f0b232);margin:6px 0}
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
  const tresor = new Tresor({ engine, laden: k => host.load(k), speichern: (k, v) => host.save(k, v), sitzung: host.sitzung, konto: discordKonto(), weitere: host.weitere,
    passkey: host.noSelfUpdate ? null : passkey(globalThis, { discord: true }) });      // in der Erweiterung fragt deren eigenes Fenster danach (der Tresor ist derselbe)
  const korb = new Papierkorb(tresor), fassungen = new Fassungen(k => host.load(k), (k, v) => host.save(k, v));      // (3.9.7) papierkorb.js
  let verlauf = null; const protokoll = new Protokoll({ tresor, settings: () => settings, nachher: () => { if (verlauf && verlauf.isConnected) verlauf.neu(); } });      // (3.9.7) nur auf Wunsch
  const einmal = einmalSpeicher({ laden: () => host.load("einmal"), speichern: v => host.save("einmal", v) });        // (3.9.7) schon geöffnete Einmal-Nachrichten
  const gesperrt = () => tresor.zustand === "zu", zusatz = () => zusatzSatz(settings.zusatz);
  const sig = new Signaturen({ tresor, engine, geaendert: () => { cache.clear(); scanSoon(); syncSoon(); } });      // (3.9.7) signaturen.js
  /** Eigene Unterschrift für diesen Auftrag (geheimer Teil) oder null */
  const ich = () => (settings.unterschreiben === false ? null : sig.geheim);
  // (3.9.7) Kopiertes Geheimes wieder löschen, von selbst sperren (wache.js); Discord am PC darf die Zwischenablage lesen, der Browser meist nicht
  let ablage = null, uhrEnde = null, tasteEnde = null;
  const flaechen = new Set();                                             // offene Tropfen-Fenster: leeren ihre Textfelder, false = schon zu
  /** Sperren: Schlüsselbunde zu, Entschlüsseltes und offene Tropfen-Fenster weg. Ohne Passwort-Schutz gibt es nichts zu sperren → false */
  async function sperren(grund = "") {
    const war = lw.offen; await lw.sperren(); if (tresor.zustand !== "offen") { if (war) toast("Laufwerk-Datei gesperrt."); return war; }
    if (idxDirty.size) { try { await idxSave(); } catch {} }
    await tresor.sperren(grund || "von Hand"); await geheimLaden();
    document.querySelectorAll(".trpf-bg").forEach(b => b.close ? b.close() : b.remove());
    refreshButtons(); toast(T("Tropfen ist gesperrt") + (grund ? " – " + T(grund) : ""), false, 6000);
    return true;
  }

  // ---------- Speicher ----------
  async function loadAll() {
    channels = (await host.load("channels")) || {};
    settings = { ...DEF_SETTINGS, ...((await host.load("settings")) || {}) };
    customLangs = (await host.load("sprachen")) || {};
    qrUsed = (await host.load("qr_benutzt")) || []; await einmal.laden();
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
      await sig.laden();
      cache.clear(); fpFill();
      if (gesperrt()) {                                                   // auch schon Entschlüsseltes wieder zu
        if (ablage) ablage.leeren();
        for (const f of flaechen) if (!f()) flaechen.delete(f);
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
      zumFeld(inhalt, "input");
    });
    return offenP;
  }
  const karten = kartenWerk({ tr: () => T, fill, engine, pick: pickFiles, download, direkt: !!host.noSelfUpdate });      // (3.9.7) Notfallkarten; in der Erweiterung druckt der Browser
  let zustandNeu = () => {};                                 // Zeile unten im Fenster: auch nach „Jetzt sperren“ richtig
  // (3.9.7) Laufwerk-Dateien (.tlw): bleiben offen, wenn das Fenster zugeht – bis man sie sperrt
  let lwSay = null; const lw = laufwerkWerk({ bremse: tresor.bremse, h, get T() { return T; }, fill, say: (t, bad) => (lwSay || ((x, b) => toast(T(x), b, 6000)))(t, bad), fmtSize, download, pick: pickFiles, makeWorker: host.makeWorker, karten,
    note: t => h("div", { class: "trpf-note" }, t), karte: (titel, ...kids) => h("div", {}, titel ? h("h3", {}, titel) : null, ...kids), bunde: () => { const k = chanKr(curCid()); return gesperrt() ? [] : [...keyrings].sort((a, b) => (b === k) - (a === k)); },
    kopieren: async t => { const r = await kopieren(t, null, true); return r ? kopiertSatz(r, T, fill) : ""; } });
  const schutzUI = () => tresorUI({ h, T, tresor, download, karten, pick: pickFiles, klassen: { hinweis: "trpf-note", warnung: "trpf-warn" }, vorSperren: () => idxDirty.size ? idxSave() : null,
    nachher: async () => { await geheimLaden(); refreshButtons(); zustandNeu(); if (syncReady()) runSync(true).catch(() => {}); } });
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
      toastEl = el = shield(h("div", { class: "trpf-toast" }, text, " ", h("button", { onclick: () => p.abbrechen() }, "Abbrechen"), lauf.el));
      document.body.append(el);
    }, engine.halt ? 0 : 1500), lauf = fortschrittZeile(h, fill, fmtSize, () => engine);
    p.beginn = () => { lauf.start(); engine.onFort = lauf.melde; };                       // erst wenn dieser Auftrag an der Reihe ist
    if (engine.laeuft === p) p.beginn();
    const weg = () => { clearTimeout(uhr); if (engine.onFort === lauf.melde) engine.onFort = null; if (el) { el.remove(); if (toastEl === el) toastEl = null; } };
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
    const feld = h("textarea", { readOnly: true, value: text });
    const bg = modal(h("div", {},
      h("h2", {}, "Tropfen: nicht gesendet"),
      h("div", { class: "trpf-warn" }, "Die Nachricht wurde NICHT gesendet (auch nicht unverschlüsselt): " + (e && e.message || e)),
      h("div", { class: "trpf-note" }, "Dein Text:"), feld,
      h("button", { class: "pri", onclick: async () => { if (await kopieren(text, feld)) toast("Kopiert."); else toast("Kopieren nicht erlaubt – der Text ist markiert (Strg+C).", true); } }, "Kopieren"),
      h("button", { onclick: () => bg.close() }, "Schließen")));
    if (e && e.kind === "zu") offen().catch(() => {});                       // gleich darüber: entsperren
  }
  let gesendet = 0;                                                         // so viele Nachrichten gingen schon verschlüsselt hinaus (für nachholen)
  /** (3.9.7) Ablauf für neue Nachrichten und Dateien in diesem Kanal (Fenster „Dieser Kanal“); unter S2 geht es nicht */
  const angabenFuer = cid => (stageFor() >= 2 ? ausWahl(Object.hasOwn(GUELTIG, chan(cid).gueltig || "") ? chan(cid).gueltig : "immer") : {});
  function patchSending() {
    const MA = host.messageActions();
    if (!MA || typeof MA.sendMessage !== "function") { console.warn("[Tropfen] sendMessage nicht gefunden"); return false; }
    unpatch.push(host.patch(MA, "sendMessage", (orig, args) => {
      const [cid, msg, ...rest] = args;
      if (!cid || !isOn(cid) || !msg || typeof msg.content !== "string" || !msg.content.trim() || sendingOwn.has(msg) || looksLikeQ32(msg.content))
        return orig(...args);
      const text = msg.content, st = stageFor(), ang = angabenFuer(cid);
      let kr; try { kr = needKr(cid); } catch (e) { failSend(text, e); return Promise.resolve(undefined); }
      return (async () => {
        toast(st === 3 ? T("Tropfen verschlüsselt (S3, ein paar Sekunden) …") : fill("Tropfen verschlüsselt (S{0}) …", st), false, 15000);
        let parts;
        const hw = [];                                      // (Grok C-15) Erweiterungen sagen, wenn sie nichts tun konnten
        try { parts = await engine.call("encodeParts", EXT.beforeEncrypt(exts, text, hw), kr, st, limitNow(), zusatz(), ich(), ang); }
        catch (e) { toastEl && toastEl.remove(); failSend(text, e); return undefined; }
        toastEl && toastEl.remove();
        if (hw.length) toast(hw.map(x => T(x)).join(" – "), true, 8000);
        let res;
        for (const p of parts) own.set(p.code, { kind: "ok", plain: p.plain, stage: st, kr: kr.name, kid: kr.id, unterschrift: eigene(st), angaben: ang });
        if (own.size > 200) own.delete(own.keys().next().value);
        for (let i = 0; i < parts.length; i++) {
          const m = { ...msg, content: parts[i].code };
          sendingOwn.add(m);
          res = await orig(cid, m, ...(i === 0 ? rest : rest.map(o => (o && typeof o === "object" ? { ...o, messageReference: undefined } : o))));
        }
        gesendet++;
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
        const ang = angabenFuer(cid);
        try { parts = await engine.call("encodeParts", EXT.beforeEncrypt(exts, text, hw), needKr(cid), stageFor(), limitNow(), zusatz(), ich(), ang); }
        catch (e) { failSend(text, e); return undefined; }
        if (hw.length) toast(hw.map(x => T(x)).join(" – "), true, 8000);
        if (parts.length > 1) { failSend(text, "Zu lang für eine bearbeitete Nachricht (Teile nur beim Senden)."); return undefined; }
        own.set(parts[0].code, { kind: "ok", plain: parts[0].plain, stage: stageFor(), kr: needKr(cid).name, kid: needKr(cid).id, unterschrift: eigene(stageFor()), angaben: ang });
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
        const ang = angabenFuer(o.channelId);
        try { parts = await engine.call("encodeParts", EXT.beforeEncrypt(exts, text, hw), needKr(o.channelId), stageFor(), limitNow(), zusatz(), ich(), ang); if (parts.length > 1) throw new Error("Bildunterschrift zu lang"); }
        catch (e) { failSend(text, e); return undefined; }
        if (hw.length) toast(hw.map(x => T(x)).join(" – "), true, 8000);
        own.set(parts[0].code, { kind: "ok", plain: parts[0].plain, stage: stageFor(), kr: needKr(o.channelId).name, kid: needKr(o.channelId).id, unterschrift: eigene(stageFor()), angaben: ang });
        return orig({ ...o, parsedMessage: { ...pm, content: parts[0].code } }, ...args.slice(1));
      })();
    }));
    return true;
  }

  /** Anzeige für gerade selbst Gesendetes */
  const eigene = st => (st >= 2 && ich() ? { pk: sig.pk, kennung: sig.kennungen[sig.pk], zeit: Date.now(), ok: true } : null);

  // ---------- Empfangen: Tropfen-Nachrichten erkennen und entschlüsseln ----------
  function tryOrder(cid, stage) {
    const first = chanKr(cid);
    const rest = settings.tryAll || !first ? allKeyrings().filter(k => k !== first) : [];
    const list = first ? [first, ...rest] : rest;
    return stage === 3 ? list.slice(0, 8) : list;
  }
  /** Reihenfolge für eine Datei: der, dessen Merkzeichen darin steht, sonst wie bei Nachrichten */
  async function dateiReihe(data, cid) { const i = keyrings.length > 1 ? await engine.call("merk", "datei", data, keyrings.map(strip)).catch(() => -1) : -1; return i >= 0 ? [keyrings[i]] : tryOrder(cid, 3); }
  async function decryptText(cid, content, stage, allowS1) {
    let last = null;
    let order = allowS1 && !stage ? [chanKr(cid) || STD] : tryOrder(cid, stage);
    if (keyrings.length > 1) { const i = await engine.call("merk", "text", content, keyrings.map(strip)).catch(() => -1); if (i >= 0) order = [keyrings[i]]; }      // (3.9.7) steht darin, welcher es ist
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
      .map(a => /\.png$/i.test(a.filename || "") ? { ...a, stego: true } : teilName(a.filename) ? { ...a, teil: teilName(a.filename) } : a);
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
    if (st.kind === "ok" && st.angaben && st.angaben.bis) {                 // Frist vorbei: ab jetzt nicht mehr zeigen
      if (Date.now() >= st.angaben.bis) { st = { kind: "weg", stage: st.stage, err: fill("Diese Nachricht ist am {0} abgelaufen.", datum(st.angaben.bis)) }; cache.set(ckey(info), st); own.delete(info.content); }
      else fristBis(st.angaben.bis);
    }
    if (st.kind === "einmal" && einmal.schon(st.einmalId)) { st = { kind: "weg", stage: st.stage, err: "Einmal-Nachricht – auf diesem Gerät schon geöffnet." }; cache.set(ckey(info), st); }
    const wer = st.kind === "ok" && st.unterschrift ? sig.kurz(st.unterschrift, { T, fill }) : null;
    const key = JSON.stringify([st.kind, st.plain, st.err, st.kr, st.stage, st.text, info.atts.length, wer]);
    if (box.dataset.key === key) return;
    box.dataset.key = key; box.textContent = "";
    box.className = "trpf-box" + (st.kind === "wait" ? " wait" : st.kind === "err" ? " err" : "");
    if (st.kind === "wait") box.append(h("span", { class: "trpf-meta" }, `Tropfen S${st.stage || "?"} – entschlüssele …`));
    else if (st.kind === "ok") {
      if (settings.badge !== false || wer && wer[1] === "err") box.append(h("span", { class: "trpf-meta trpf-s" + st.stage }, `Tropfen S${st.stage} · ${st.kr}`, wer ? [" · ", h("span", { class: "trpf-sig-" + wer[1], title: sig.satz(st.unterschrift, { T, fill })[0],
        ...(wer[1] === "warn" ? { style: "cursor:pointer", onclick: () => openPanel(info.cid, null, { name: "signatur", erg: st.unterschrift }) } : {}) }, document.createTextNode(wer[0]))] : null));
      const hw = []; box.append(EXT.afterDecrypt(exts, st.plain, hw)); if (hw.length) box.append(h("span", { class: "trpf-meta" }, " " + hw.map(x => T(x)).join(" – ")));
      const a = st.angaben || {}; if (a.bis || a.einmal) box.append(h("span", { class: "trpf-meta" }, document.createTextNode(a.bis ? fill("verschwindet am {0}", datum(a.bis)) : T("für andere nur einmal zu öffnen"))));
    } else if (st.kind === "weg") box.append(h("span", { class: "trpf-meta" }, `Tropfen S${st.stage}`), document.createTextNode(T(st.err)));
    else if (st.kind === "einmal") {
      box.append(h("span", { class: "trpf-meta" }, `Tropfen S${st.stage} · ${st.kr}`), h("button", { onclick: () => einmalZeigen(info, st) }, "Einmal-Nachricht ansehen"));
    }
    else if (st.kind === "err") {
      box.append(h("span", { class: "trpf-meta" }, `Tropfen${st.stage ? " S" + st.stage : ""} – ${st.err}`));
      if (st === PLAIN_WARN) { const b = h("button", { onclick: () => nachholen(info, b) }, "Löschen und verschlüsselt senden"); box.append(b); }
      else box.append(h("button", { onclick: () => openPanel(info.cid) }, "Schlüsselbund wählen …"),
        h("button", { onclick: () => { cache.delete(ckey(info)); scanSoon(); } }, "Nochmal"));
    } else if (st.kind === "click") {
      box.append(h("span", { class: "trpf-meta" }, `Tropfen S${st.stage}`),
        h("button", { onclick: () => { cache.set(ckey(info), { kind: "wait", stage: st.stage }); queue.unshift(info); pump(); scanSoon(); } }, "Entschlüsseln"));
    }
    const sets = new Map();                                    // Teile einer aufgeteilten Datei: ein Knopf für alle
    for (const a of info.atts) {
      if (!a.teil) { box.append(fileButton(info, a)); continue; }
      const k = a.teil.basis + "|" + a.teil.anzahl; if (sets.has(k)) sets.get(k).push(a.teil.nr); else sets.set(k, [a.teil.nr]);
    }
    for (const [k, nr] of sets) box.append(teileButton(info, info.atts.find(a => a.teil && a.teil.basis + "|" + a.teil.anzahl === k).teil, nr));
    if (info.contentEl) { if (settings.hide && (st.kind === "ok")) info.contentEl.setAttribute("data-trpf-hide", ""); else info.contentEl.removeAttribute("data-trpf-hide"); }
  }
  /** Wenn die nächste Frist einer angezeigten Nachricht vorbei ist, neu zeichnen */
  let fristT = 0, fristAm = Infinity;
  function fristBis(ms) {
    if (ms >= fristAm) return;
    clearTimeout(fristT); fristAm = ms;
    fristT = setTimeout(() => { fristAm = Infinity; if (alive) scan(); }, Math.min(ms - Date.now() + 50, 2 ** 31 - 1));
  }
  /** Einmal-Nachricht in einem eigenen Fenster zeigen; danach ist sie hier nicht mehr zu öffnen */
  async function einmalZeigen(info, st) {
    try { await einmal.oeffnen(st.r); } catch (e) { toast(e.message, true, 6000); return scanSoon(); }
    const wer = st.r.unterschrift ? sigZeile({ h, T, fill, sig, erg: st.r.unterschrift, say: (t, schlimm) => toast(T(t), schlimm) }) : null;
    const bg = modal(h("div", {}, h("h2", {}, "Einmal-Nachricht"), h("div", { class: "trpf-box", style: "white-space:pre-wrap" }, document.createTextNode(EXT.afterDecrypt(exts, st.r.plain, []))), wer,
      h("div", { class: "trpf-note" }, "Sobald du dieses Fenster schließt, ist sie auf diesem Gerät nicht mehr zu lesen."), h("button", { class: "pri", onclick: () => bg.close() }, "Schließen")), () => { st.r = null; scanSoon(); });
  }
  /** (3.9.7) Eine Nachricht, die unverschlüsselt hinausging, noch einmal verschlüsselt senden und die offene danach löschen */
  async function nachholen(info, knopf) {
    const MA = host.messageActions(), text = info.content;
    if (!isOn(info.cid)) return toast("Schalte zuerst das Schloss für diesen Kanal an.", true);
    if (!sendOk || !MA || typeof MA.sendMessage !== "function" || typeof MA.deleteMessage !== "function") return toast("Das geht in dieser Discord-Version nicht. Lösche die Nachricht von Hand und sende sie noch einmal.", true, 8000);
    knopf.disabled = true; const vorher = gesendet;
    try { await MA.sendMessage(info.cid, { content: text, tts: false, invalidEmojis: [], validNonShortcutEmojis: [] }, undefined, {}); }
    catch (e) { knopf.disabled = false; return toast("Nicht gesendet: " + (e && e.message || e), true, 8000); }
    if (gesendet === vorher) { knopf.disabled = false; return; }              // nicht verschlüsselt gesendet (ein Fenster sagt warum): die alte bleibt
    try { await MA.deleteMessage(info.cid, info.mid); toast("Verschlüsselt gesendet, die offene Nachricht ist gelöscht. Wer sie schon gesehen hat, kennt sie trotzdem.", false, 9000); }
    catch { toast("Verschlüsselt gesendet. Lösche die offene Nachricht bitte von Hand.", true, 9000); }
  }
  /** (3.9.7) Alle Teile einer aufgeteilten Datei in den geladenen Nachrichten dieses Kanals: Nummer → Anhang, die nächstgelegene Nachricht zuerst */
  function teileSuchen(info, t) {
    const da = new Map(); let alle = [];
    try { const m = host.messageStore()?.getMessages?.(info.cid); alle = m ? (m.toArray ? m.toArray() : m._array || []) : []; } catch {}
    const hier = Math.max(0, alle.findIndex(m => m.id === info.mid)), nah = alle.map((m, i) => [Math.abs(i - hier), m]).sort((a, b) => a[0] - b[0]);
    for (const [, m] of nah) for (const a of m.attachments || []) {
      const x = teilName(a.filename); if (x && x.basis === t.basis && x.anzahl === t.anzahl && !da.has(x.nr)) da.set(x.nr, a);
    }
    for (const a of info.atts) if (a.teil && a.teil.basis === t.basis && !da.has(a.teil.nr)) da.set(a.teil.nr, a);
    return da;
  }
  function teileButton(info, t, hier) {
    hier.sort((a, b) => a - b);
    const text = hier.length === t.anzahl ? fill("Entschlüsseln: {0} ({1} Teile)", t.basis, t.anzahl) : fill("Entschlüsseln: {0} (Teil {1} von {2})", t.basis, hier.length > 1 ? `${hier[0]}–${hier.at(-1)}` : hier[0], t.anzahl);
    const wrap = h("div", {}), btn = h("button", { onclick: async () => {
      btn.disabled = true;
      try {
        const da = teileSuchen(info, t), weg = t.anzahl - da.size;
        if (weg > 0) throw new Error(fill("Es fehlen {0} von {1} Teilen. Blättere im Chat zu ihnen und versuche es noch einmal.", weg, t.anzahl));
        const daten = []; for (const [nr, a] of [...da].sort((x, y) => x[0] - y[0])) { btn.textContent = fill("Lade Teil {0} von {1} …", nr, t.anzahl); daten.push({ name: a.filename, data: await host.fetchBytes(a.url) }); }
        const r = await engine.call("zusammensetzen", daten); if (!r.ganz.length) throw new Error(r.fehlt.length ? r.fehlt[0].satz : "Das sind keine Teile einer Tropfen-Datei.");
        btn.textContent = fill("Entschlüssele {0} …", t.basis); let v; try { v = preview(await decryptFileBytes(r.ganz[0].data, info.cid, t.basis)); } catch (e) { throw new Error(fehlerSatz(r.ganz[0], e)); } btn.remove(); wrap.append(v);
      } catch (e) { btn.disabled = false; btn.textContent = T(e.message) + " – " + T("nochmal"); }
    } }, text);
    wrap.prepend(btn); return wrap;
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
        for (const kr of await dateiReihe(data, info.cid)) {
          try { out = await einmal.oeffnen(await engine.call("decryptFile", data, kr)); out.kr = kr.name; break; }
          catch (e) { last = e; if (e.kind !== "auth") break; }
        }
        if (!out) throw last || new Error("kein Schlüsselbund passt");
        protokoll.eintragen("ent", a.filename, { bund: out.kr });
        const v = preview(out); btn.remove(); wrap.append(v);
      } catch (e) { btn.disabled = false; btn.textContent = T(`${a.filename}: ${T(e.message)} – nochmal`); }
    } }, a.stego ? `${a.filename}: Versteck prüfen` : `Entschlüsseln: ${a.filename}`);
    wrap.prepend(btn);
    return wrap;
  }
  /** Was verschwinden soll, kommt nicht in die Suche */
  const vergaenglich = st => st.kind !== "ok" || !!(st.angaben && (st.angaben.bis || st.angaben.einmal));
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
      if (st === undefined && own.has(info.content)) { st = own.get(info.content); cache.set(k, st); if (st && st.kind === "ok" && !vergaenglich(st)) idxAdd(info.cid, info.mid, st.plain, st.kid); }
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
          res = r.einmalId ? einmal.schon(r.einmalId) ? { kind: "weg", stage: r.stage, err: "Einmal-Nachricht – auf diesem Gerät schon geöffnet." } : { kind: "einmal", stage: r.stage, kr: r.kr, einmalId: r.einmalId, r }
            : { kind: "ok", plain: r.plain, stage: r.stage, kr: r.kr, kid: r.kid, unterschrift: r.unterschrift, angaben: r.angaben };
          if (!vergaenglich(res)) idxAdd(info.cid, info.mid, r.plain, r.kid);
        } catch (e) {
          if (e.kind === "verfallen") res = { kind: "weg", stage: st.stage, err: e.message };
          else res = st.s1 ? (info.plainOwn ? PLAIN_WARN : null) : { kind: "err", stage: st.stage, err: e.kind === "auth" ? "kein passender Schlüsselbund" : e.message };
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
  const liveBtn = () => h("button", { class: "trpf-btn trpf-livebtn", type: "button", title: "Tropfen Live-Funk – verschlüsselt sprechen und Text oder Dateien über den Sprachkanal schicken",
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
  /** Cursor ins erste Feld, sobald das Fenster steht. Schreibt schon jemand in einem Feld, bleibt er dort: Auf einem trägen PC kommt der Sprung
   *  spät, und ein getippter Schlüssel landete sonst lesbar im Namensfeld. */
  function zumFeld(wurzel, wahl = "input[type=text]:not(.spaeter),textarea") {      // .spaeter: Felder, die man meist leer lässt (Notiz, Gist-ID …)
    setTimeout(() => { const da = document.activeElement; if (!(da && wurzel.contains(da) && da.matches("input,textarea,select"))) wurzel.querySelector(wahl)?.focus(); }, 30);
  }
  function openPanel(cid, hint, view) {
    document.querySelectorAll(".trpf-bg").forEach(b => b.close ? b.close() : b.remove());
    const root = h("div", {});
    const bg = modal(root);
    buildPanel(root, cid, hint, () => bg.close(), view);
    zumFeld(root);
  }
  const strip = k => ({ name: k.name, s1_master: k.s1_master, s2_master: k.s2_master, s3_master: k.s3_master, s3_zusatzschluessel: k.s3_zusatzschluessel || "", kalender: k.kalender || null, ...(k.merk ? { merk: k.merk } : {}) });
  const safeFile = n => (n || "bund").replace(/[<>:"/\\|?*\x00-\x1f]+/g, "_").slice(0, 60);
  async function addKeyring(k, replaceId) {
    await offen();                                                          // gesperrt: erst entsperren, dann weiter – nichts geht verloren
    const alt = keyrings.find(x => gleicherInhalt(x, k)); k = { ...strip(k), merk: k.merk || alt && alt.merk || merkNeu(), seit: alt && seitWann(alt) || Date.now(), id: replaceId || "k" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6) };
    k.name = (k.name || "").replace(/[\x00-\x1f\x7f]/g, "").replace(/\s+/g, " ").trim().slice(0, 60);
    if (!k.name) throw new Error("Bitte einen Namen angeben.");
    k.fingerabdruck = await engine.call("fingerprint", k); k.fpv = FP_VERSION;     // (3.9.7, E4) langsam, im Worker
    const same = keyrings.find(x => x.id !== replaceId && fold(x.name) === fold(k.name));
    if (same) { k.id = same.id; k.name = same.name; }
    await korb.hinein(keyrings.filter(x => (x.id === k.id || x.id === replaceId) && !gleicherInhalt(x, k)).map(kr => ({ grund: "ersetzt", kr })));
    keyrings = keyrings.filter(x => x.id !== k.id && x.id !== replaceId).concat(k).sort((a, b) => fold(a.name).localeCompare(fold(b.name)));
    if (replaceId && replaceId !== k.id) for (const c of Object.keys(channels)) if (channels[c].kr === replaceId) channels[c].kr = k.id;
    await geheimSpeichern("keyrings", keyrings); saveChannels(); cache.clear(); scanSoon(); syncSoon(); protokoll.eintragen("bund_neu", k.name);
    return k;
  }
  /** was: Name der Datei fürs Protokoll */
  async function decryptFileBytes(data, cid, was = "") {
    let last = null;
    for (const kr of await dateiReihe(data, cid)) {
      try { const out = await einmal.oeffnen(await mitAbbruch(engine.call("decryptFile", data, kr), "Entschlüssele …")); out.kr = kr.name; if (was) protokoll.eintragen("ent", was, { bund: kr.name }); return out; }
      catch (e) { last = e; if (e.kind !== "auth") break; }
    }
    throw last && last.kind === "auth" ? new Error("Kein Schlüsselbund passt zu dieser Datei.") : (last || new Error("kein Schlüsselbund"));
  }
  const ordnerTeile = satz => ({ h, T, fill, download, fmtSize, satz });
  function preview(out) {
    const unter = out.unterschrift ? sigZeile({ h, T, fill, sig, erg: out.unterschrift, say: (t, schlimm) => toast(T(t), schlimm) }) : null;
    const satz = offenSatz(out.angaben, { T, fill }), dazu = [notizZeile(h, out.angaben, "trpf-note"), satz ? h("div", { class: "trpf-note" }, document.createTextNode(satz.trim())) : null].filter(Boolean);
    if (out.ordner) { const a = ordnerAnsicht(ordnerTeile(`${T("Entschlüsselt")}: S${out.stage} · ${out.kr}.`), auspacken(out)); return unter || dazu.length ? h("div", {}, unter, ...dazu, a) : a; }
    const type = mimeOf(out.name), wrap = h("div", {});
    wrap.append(h("span", { class: "trpf-meta" }, `Entschlüsselt: S${out.stage} · ${out.kr} · ${out.name} (${fmtSize(out.size)})`),
      dragOut(h("button", { class: "pri", onclick: () => download(out.data, out.name, type) }, `Speichern: ${out.name}`), out.name, type, out.data));
    if (unter) wrap.append(unter);
    wrap.append(...dazu, ...(out.sha256 ? [h("div", { class: "trpf-note" }, document.createTextNode(fill("SHA-256 des Originals: {0}", out.sha256)))] : []));
    const url = /^(image|video|audio)\//.test(type) && !(type === "image/svg+xml" && out.data.size) ? vorschau(out.data, type) : "";
    if (!url && !type.startsWith("text/")) return wrap;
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
    const zu = danach => { settings.notice = 1; saveSettings(); bg.close(); if (danach) danach(); }, liste = (art, ...z) => h(art, { style: "margin:0 0 10px 20px;line-height:1.5" }, z.map(x => h("li", {}, x)));
    root.append(h("h2", {}, "Willkommen bei Tropfen"), h("h3", {}, "In drei Schritten sicher schreiben"),
      liste("ol", "Lege einen eigenen Schlüsselbund an – Tropfen würfelt ihn für dich.", "Gib ihn der anderen Person: als Einmal-QR, als Datei oder über den Geräte-Sync.",
        "Klick auf das Schloss neben dem Eingabefeld: Ab dann gehen deine Nachrichten in diesem Kanal verschlüsselt raus."),
      h("h3", {}, "Gut zu wissen"),
      liste("ul", "Bis dahin gelten die Standard-Schlüssel. Sie sind öffentlich: Jeder mit Tropfen kann sie benutzen.",
        "Die Verschlüsselung ist gegen amtliche Testwerte geprüft, aber nicht von unabhängigen Fachleuten. Tropfen kommt ohne Gewähr (MIT-Lizenz).",
        "Funk: Im Amateurfunk ist Verschlüsseln verboten; bei PMR446, Freenet und CB hängt es vom Land ab. Beachte auch die Gesetze zu Verschlüsselung in deinem Land.",
        "Discord erlaubt veränderte Programme (BetterDiscord, Vencord) offiziell nicht."),
      h("div", { style: "text-align:right" }, h("button", { onclick: () => zu() }, "Später"), h("button", { class: "pri", onclick: () => zu(() => openPanel(curCid(), null, { name: "neu" })) }, "Eigenen Schlüsselbund anlegen…")));
  }

  // ---------- Geräte-Sync (wie die App 3.9) ----------
  const syncReady = () => syncCfg.auto && syncCfg.pw && (["gist", "repo", "server"].includes(syncCfg.art) || syncCfg.art === "ordner" && syncCfg.ordner && host.ordner);
  function syncSoon() { if (!syncReady()) return; clearTimeout(syncTimer); syncTimer = setTimeout(() => runSync(true).catch(() => {}), 3000); }
  /** Kanäle, deren Schlüsselbund gelöscht wurde: verschlüsselt der Kanal, bleibt die Wahl stehen – Senden meldet dann, dass er
   *  fehlt, statt still die öffentlichen Standard-Schlüssel zu nehmen. */
  function krWeg(weg) { for (const c of Object.keys(channels)) if (channels[c].kr && channels[c].kr !== "std" && weg(channels[c].kr) && !channels[c].on) delete channels[c].kr; }
  /** Neue Liste der Schlüsselbunde ablegen (Fehler: der Aufrufer meldet ihn) */
  async function krSetzen(list) {
    keyrings = list.slice().sort((a, b) => fold(a.name).localeCompare(fold(b.name)));
    krWeg(id => !keyrings.some(k => k.id === id));
    const p = geheimSpeichern("keyrings", keyrings); saveChannels(); cache.clear(); scanSoon(); fpFill(); await p;
  }
  /** Ergebnis eines Abgleichs übernehmen – was dabei verschwindet oder ersetzt wird, kommt zuerst in den Papierkorb */
  async function adoptKeyrings(list, dev, unter, weg = []) { await korb.hinein([...unterschied(keyrings, list), ...weg.map(kr => ({ grund: "sync-ersetzt", kr }))]); syncCfg.dev = dev; if (unter && JSON.stringify(unter) !== JSON.stringify(sig.d)) await sig.setzen(unter, false); await krSetzen(list); }
  /** Schlüsselbunde aus einer älteren Fassung des Sync-Tresors übernehmen */
  async function uebernehmen({ fehlt, anders }) {
    const ids = new Set(anders.map(k => k.id));
    await korb.hinein(keyrings.filter(k => ids.has(k.id)).map(kr => ({ grund: "ersetzt", kr })));
    await krSetzen(keyrings.filter(k => !ids.has(k.id)).concat(anders, fehlt)); syncSoon();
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
  const syncMsg = st => fill("Abgeglichen: {0} neu, {1} geändert, {2} gelöscht – {3} Schlüsselbunde auf allen Geräten.", st.neu, st.geaendert, st.geloescht, st.eintraege) + beideSatz(st.beide, fill);
  async function runSync(silent, pw = syncCfg.pw) {
    const lokal = syncCfg.art === "ordner";
    if (syncBusy) throw new Error("Abgleich läuft schon.");
    if (lokal && !host.ordner) throw new Error(ORDNER.NUR_FENSTER);
    if (!lokal && !host.http) throw new Error("Diese Plugin-Version kann nicht ins Netz – bitte neu installieren.");
    if (!pw) throw new Error("Bitte das Sync-Passwort eingeben.");
    syncBusy = true;
    try {
      const ordner = lokal ? await host.ordner.zugriff(syncCfg, !silent) : null;
      let r; const beide = [], weg = [];
      for (let i = 0; i < 4; i++) {                         // hat sich hier inzwischen etwas geändert: noch einmal mit der neuen Liste, nichts geht verloren
        const stand = keyrings, unter = sig.d; r = await syncOnce({ http: host.http, engine, cfg: syncCfg, keyrings, dev: syncCfg.dev, pw, merken: b => fassungen.merken(b), sig: sig.fuerSync, ordner });
        beide.push(...r.stats.beide); weg.push(...r.weg); r.stats.beide = [...new Set(beide)];
        if (r.gist_id) syncCfg.gist_id = r.gist_id;
        if (keyrings === stand && sig.d === unter) break;
      }
      await adoptKeyrings(r.keyrings, r.dev, r.sig, weg); syncEintrag(protokoll, r.stats);
      if (r.gist_id) syncCfg.gist_id = r.gist_id;
      syncCfg.letzter = new Date().toLocaleString(T.lang || "de", { dateStyle: "short", timeStyle: "short" }); saveSync();
      if (!silent || r.stats.neu + r.stats.geaendert + r.stats.geloescht + beide.length) toast(T("Geräte-Sync:") + " " + syncMsg(r.stats));
      return r;
    } catch (e) { if (silent) toast(T("Geräte-Sync:") + " " + T(e.message), true, 6000); throw e; }
    finally { syncBusy = false; }
  }

  /** (3.9.7) Koppel-QR eines anderen Geräts: Einstellungen übernehmen und gleich abgleichen */
  async function koppeln(p) {
    if (p.ziele.art === "ordner" && !host.ordner) throw new Error(ORDNER.NUR_FENSTER);
    if (!(await fragen("Dieses Gerät mit dem Geräte-Sync verbinden?", [T("Ablageort:") + " " + T(KOPPELN.NAMEN[p.ziele.art]), p.auto && "Danach gleicht Tropfen beim Start und nach jeder Änderung von selbst ab.",
      syncCfg.pw && syncCfg.art && "Der bisherige Geräte-Sync auf diesem Gerät wird dadurch ersetzt. Deine Schlüsselbunde bleiben."], "Verbinden"))) return null;
    syncCfg = { dev: syncCfg.dev, ...p.ziele, pw: p.pw, auto: p.auto }; saveSync();
    return p.ziele.art === "ordner" ? { ordner: true } : (await runSync(true)).stats;
  }

  function buildPanel(root, cid, hint, close, startView) {
    shield(root);
    let view = startView || { name: cid ? "main" : "bunde" };
    const entwurf = { text: "", ergebnis: "" };            // Seite „Nachricht“: bleibt beim Seitenwechsel stehen, solange das Fenster offen ist
    for (const f of flaechen) if (!f(true)) flaechen.delete(f);
    flaechen.add(nurFragen => { if (!nurFragen) { entwurf.text = entwurf.ergebnis = ""; if (root.isConnected) setTimeout(draw, 0); } return root.isConnected; });
    const go = v => { view = v; draw(); zumFeld(root); };
    const zurueck = (name = "bunde") => h("div", { style: "text-align:right" }, h("button", { onclick: () => go({ name }) }, "← Zurück"));
    const status = h("div", { role: "status" });
    const say = (text, bad) => {
      status.className = bad ? "trpf-warn" : "trpf-note"; status.textContent = T(text);
      if (bad && view.name !== "hilfe") status.append(" ", h("button", { class: "trpf-dazu", onclick: () => go({ name: "hilfe", kapitel: kapitelZu(text, view.name) }) }, "Hilfe dazu"));
    };
    // (3.9.7) unten im Fenster wie in der App: womit gerade verschlüsselt wird
    const zustandZeile = () => h("div", { class: "trpf-zustand" }, roh(`${T("Schlüsselbund:")} ${tresor.zustand === "zu" ? T("gesperrt") : name(cid && chanKr(cid) || keyrings[0] || STD)}  ·  ${T("Schutz:")} ${["S1", "S2", "S3"].slice(0, stageFor()).join(" + ")}  ·  ${T("Schlüsselbunde auf diesem Gerät:")} ${T({ aus: "nicht geschützt", zu: "gesperrt", offen: "geschützt, gerade offen" }[tresor.zustand] || "nicht lesbar")}`));
    const note = (...t) => h("div", { class: "trpf-note" }, ...t), roh = s => document.createTextNode(String(s));
    const name = k => (k === STD ? T(STD.name) : k.name);

    const sucheBund = {};
    const ansicht = ansichtWerk({ h, settings: () => settings, um: an => { settings.einfach = an; saveSettings(); draw(); say(an ? "Einfache Ansicht: nur Nachrichten, Dateien, Laufwerke und Schlüsselbunde." : "Alle Funktionen sind zu sehen."); } }), nur = ansicht.nur;      // (3.9.7) ansicht.js

    // ---- „Dieser Kanal“
    function viewMain() {
      const sel = krSelect(cid, true);
      sel.onchange = () => { setChan(cid, { kr: sel.value || undefined }); hint = null; draw(); };
      root.append(h("label", {}, h("input", { type: "checkbox", checked: isOn(cid), onchange: e => { if (e.target.checked && !sendOk) { e.target.checked = false; return toggle(cid); } setChan(cid, { on: e.target.checked }); draw(); } }),
        " ", "Meine Nachrichten in diesem Kanal verschlüsseln"), h("label", {}, "Schlüsselbund:", sel),
        nur(h("label", {}, "Gültig:", " ", gueltigFeld(h, chan(cid).gueltig, v => { setChan(cid, { gueltig: v === "immer" ? undefined : v }); draw(); })), chan(cid).gueltig),
        ...(chan(cid).gueltig ? [note(stageFor() < 2 ? "Das geht erst ab S1 + S2 – stelle den Schutz höher." : "Neue Nachrichten und Dateien in diesem Kanal verschwinden bei allen von selbst. Wer sie vorher gelesen hat, kann sie aber abschreiben, und ohne Tropfen bleibt der verschlüsselte Text bei Discord stehen.")] : []));
      if ((chanKr(cid) || STD) === STD) root.append(h("div", { class: "trpf-warn" }, "Achtung: Das sind die Standard-Schlüssel – jeder mit Tropfen kann mitlesen. Lege auf der Seite „Schlüssel“ einen eigenen an."));
      root.append(note("Schneller: Das Schloss in der Chat-Leiste schaltet das Verschlüsseln an und aus; Rechtsklick darauf öffnet dieses Fenster."),
        h("h3", {}, "Datei in den Chat"),
        h("button", { class: "pri", onclick: () => sendFile(cid) }, "Datei verschlüsseln und senden…"),
        ...nur([h("button", { onclick: () => sendStego(cid) }, "Im Bild verstecken und senden…"),
        h("h3", {}, "Live-Funk"),
        h("button", { onclick: () => { close && close(); live.open(); } }, "Live-Funk öffnen…"),
        note("Verschlüsselt sprechen und Text oder Dateien über den Sprachkanal schicken: Tropfen sendet als „Mikrofon“ über ein virtuelles Kabel (VB-CABLE) und hört mit. Schlüsseltausch quantensicher (X25519 + ML-KEM-1024).")]));
    }

    // ---- „Schlüssel“
    function viewBunde() {
      if (gesperrt()) { root.append(h("h3", {}, "Gespeicherte Schlüsselbunde entsperren"), schutzUI().entsperren(draw), status); return; }
      root.append(h("h3", {}, "Gespeicherte Schlüsselbunde – einer je Person oder Gruppe"),
        h("button", { class: "pri", onclick: () => go({ name: "neu" }) }, "Neuer Schlüsselbund…"),
        nur(h("button", { onclick: () => go({ name: "edit", k: null }) }, "Von Hand eingeben…")), ansicht.einfach ? h("button", { onclick: () => go({ name: "sync" }) }, "Geräte-Sync…") : "",
        h("button", { onclick: () => importFiles() }, "Aus Datei laden…"),
        h("button", { onclick: () => go({ name: "paste" }) }, "QR-Link oder Text einfügen…"),
        nur(h("button", { onclick: () => go({ name: "zusammen" }) }, "Aus Teilen zusammensetzen…")), status,
        h("div", { class: "trpf-row" }, h("span", { class: "n" }, STD.name), h("span", { class: "fpw" }, "jeder kann mitlesen – nur zum Ausprobieren")));
      const kasten = h("div", {}), zeile = k => {
        let armed = false, t = 0;
        const del = h("button", { class: "bad", onclick: async () => {
          if (!armed) { armed = true; del.textContent = T("Wirklich löschen?"); t = setTimeout(() => { armed = false; del.textContent = T("Löschen…"); }, 4000); return; }
          clearTimeout(t);
          try { await korb.hinein([{ grund: "geloescht", kr: k }]); await krSetzen(keyrings.filter(x => x !== k)); protokoll.eintragen("bund_weg", k.name); } catch (e) { return say(e.message, true); }
          syncSoon(); idxClear(k.id); draw(); say(fill("„{0}“ gelöscht. Er liegt noch 30 Tage im Papierkorb.", k.name)); } }, "Löschen…");
        return h("div", { class: "trpf-row trpf-bund" }, h("span", { class: "n", title: k.name }, roh(k.name)), h("span", { class: "fpw" }, roh(bundInfo(k, fill))), h("span", { class: "fp" }, roh(fpOf(k) || "…")), h("div", { class: "trpf-knoepfe" },
          nur(h("button", { onclick: () => go({ name: "edit", k }) }, "Bearbeiten…")),
          h("button", { onclick: () => go({ name: "qr", k }) }, "Einmal-QR…"),
          h("button", { onclick: async () => { download(new TextEncoder().encode(await engine.call("bundleToJson", strip(k))), safeFile(k.name) + ".json", "application/json"); say("Schlüsselbund gespeichert. Die Datei ist NICHT verschlüsselt: wer sie hat, kann alles lesen."); } }, "In Datei speichern…"),
          ...nur([h("button", { onclick: () => go({ name: "teilen", k }) }, "Aufteilen…"), h("button", { onclick: () => go({ name: "suchen", k }) }, "Dateien dazu suchen…")]),
          del));
      }, liste = bundListe({ h, keyrings, merker: sucheBund, zeile, abdruck: k => fpOf(k) || "", eltern: kasten });
      root.append(...[liste.kopf, liste.liste].filter(Boolean));
      root.append(note("Der Fingerabdruck ist bei beiden gleich, wenn alle Schlüssel stimmen – am besten vorlesen und vergleichen. Schlüssel nie über Discord schicken, sondern persönlich, als Einmal-QR oder über den Geräte-Sync."),
        keyrings.length ? note("„In Datei speichern…“ schreibt alle Schlüssel lesbar in eine Datei: Wer sie bekommt, kann alles lesen. Sicherer sind „Einmal-QR…“ und der Geräte-Sync.") : "",
        korbView({ h, T, fill, korb, keyrings: () => keyrings, speichern: async l => { await krSetzen(l); syncSoon(); }, nachher: draw, say }),
        nur(signaturView({ h, T, fill, sig, an: () => settings.unterschreiben !== false, um: v => { settings.unterschreiben = v; saveSettings(); }, nachher: draw, say,
          kopieren: async t => { if (await kopieren(t, null, false)) say("Kennung kopiert. Sie ist nicht geheim."); else say("Kopieren nicht erlaubt – der Text ist markiert (Strg+C).", true); } })),
        h("h3", {}, "Schutz auf diesem Gerät"),
        h("div", { class: "trpf-row" }, h("button", { onclick: () => go({ name: "schutz" }) }, "Schützen…"), h("span", { class: "trpf-note" }, schutzUI().zustandText())));
    }
    /** (3.9.7) „3 von 5“: ein Schlüsselbund für mehrere Personen (aufteilen.js) */
    function viewTeilen(k) {
      root.append(h("h2", {}, roh(T("Schlüsselbund aufteilen") + " – " + k.name)), teilenView({ h, T, fill, engine, karten, kr: strip(k), say, ablegen: (t, n) => download(new TextEncoder().encode(t), n, "text/plain;charset=utf-8") }), status, zurueck());
    }
    function viewSuchen(k) { root.append(h("h2", {}, roh(fill("Was gehört zu „{0}“?", k.name))), suchView({ h, T, fill, say, note, engine, kr: strip(k), fmtSize, laeuft: (p, n) => mitAbbruch(p, n) }), status, zurueck()); }
    function viewZusammen() {
      root.append(h("h2", {}, "Aus Teilen zusammensetzen"), zusammenView({ h, T, fill, engine, karten, say, waehlen: () => pickFiles(".txt,text/plain", true), fertig: async kr => {
        const name = kr.name || T("Wiederhergestellt"), da = new Set(keyrings.map(k => fold(k.name))); let frei = name; for (let i = 2; da.has(fold(frei)); i++) frei = `${name} (${i})`;
        const k = await addKeyring({ ...kr, name: frei }); go({ name: "bunde" }); say(fill("„{0}“ ist wieder bei deinen Schlüsselbunden.", k.name));
      } }), status, zurueck());
    }
    /** Unterschrift einer Nachricht merken oder vergleichen (Klick auf den Hinweis unter der Nachricht) */
    function viewSignatur(erg) { root.append(h("h2", {}, "Unterschrift"), sigZeile({ h, T, fill, sig, erg, say }), status, zurueck()); }
    function viewSchutz() { root.append(h("h2", {}, "Gespeicherte Schlüsselbunde schützen"), schutzUI().schutz(), zurueck()); }

    /** Wie in der App: Name eintippen genügt, die vier Schlüssel würfelt Tropfen */
    function viewNeu() {
      const n = h("input", { type: "text", placeholder: "z. B. Anna", autocomplete: "off" });
      const los = async () => {
        const wer = n.value.trim(); if (!wer) return say("Bitte einen Namen angeben.", true);
        if (keyrings.some(k => fold(k.name) === fold(wer))) return say(fill("„{0}“ gibt es schon – bitte einen anderen Namen nehmen.", wer), true);
        say("Lege den Schlüsselbund an …");
        try {
          const k = await addKeyring({ name: wer, ...neueSchluessel() });
          if (cid && !chan(cid).kr) setChan(cid, { kr: k.id });
          go({ name: "bunde" }); say(fill("Schlüsselbund „{0}“ ist angelegt. Gib ihn jetzt der anderen Seite: „Einmal-QR…“, „Geräte-Sync“ oder „In Datei speichern…“.", k.name));
        } catch (e) { say(e.message, true); }
      };
      n.addEventListener("keydown", e => { if (e.key === "Enter") los(); });
      root.append(h("h2", {}, "Neuer Schlüsselbund"), h("label", {}, "Für wen ist er? Name der Person oder Gruppe:", n), note("Tropfen würfelt alle vier Schlüssel für dich."), status,
        h("div", { style: "text-align:right" }, h("button", { onclick: () => go({ name: "bunde" }) }, "Abbrechen"), h("button", { class: "pri", onclick: los }, "Anlegen")));
    }

    function viewEdit(k) {
      const f = {};
      const gewuerfelt = new Set();                              // (3.9.7) Stärke wie in der App (vorsichtig geschätzt)
      let gleichOk = "";                                         // gleiche Schlüssel: erst beim zweiten Klick speichern
      const field = (key, label, val, ph, gruppen) => {
        f[key] = h("input", { type: gruppen ? "password" : "text", value: val || "", spellcheck: false, autocomplete: "off", placeholder: ph || "" });
        if (!gruppen) return h("label", {}, label, f[key]);
        const anz = h("small", { class: "trpf-note" });
        f[key]._staerke = () => {
          const v = f[key].value;
          if (!v || /^(hex|datei):/i.test(v.trim())) { anz.textContent = ""; return; }
          const [t, lvl] = strengthText(estimateBits(v, gewuerfelt.has(v)));
          anz.textContent = T(t); anz.style.color = lvl === "err" ? "#ff8a7d" : lvl === "warn" ? "#f0b45a" : "#5fd08f";
        };
        f[key]._neu = () => { f[key].value = genSecret(gruppen); gewuerfelt.add(f[key].value); f[key]._staerke(); };
        f[key].addEventListener("input", f[key]._staerke); f[key]._staerke();
        return h("div", {}, h("label", {}, label, f[key]), h("button", { onclick: f[key]._neu }, "Würfeln"), anz);
      };
      const GEHEIM = ["s1_master", "s2_master", "s3_master", "s3_zusatzschluessel"];
      const calOn = h("input", { type: "checkbox", checked: !!(k && k.kalender && k.kalender.aktiv) }), an = h("input", { type: "checkbox", onchange: () => { for (const x of GEHEIM) f[x].type = an.checked ? "text" : "password"; } });
      root.append(h("h2", {}, k ? roh(fill("„{0}“ bearbeiten", k.name)) : "Von Hand eingeben"), note("Bei beiden müssen alle vier gleich sein."),
        field("name", "Name der Person oder Gruppe:", k && k.name, "z. B. Anna"),
        field("s1_master", "Master S1:", k && k.s1_master, "", 6), field("s2_master", "Master S2:", k && k.s2_master, "", 6),
        field("s3_master", "Master S3:", k && k.s3_master, "", 9), field("s3_zusatzschluessel", "Zusatzschlüssel:", k && k.s3_zusatzschluessel, "", 9),
        h("button", { onclick: () => { for (const x of GEHEIM) f[x]._neu(); } }, "Alle neu würfeln…"), h("label", {}, an, " ", "Schlüssel anzeigen"),
        h("h3", {}, "Kalender (Zusatz für S1)"), h("label", {}, calOn, " ", "Kalender benutzen"), field("datum", "Datum (2026-12-24 oder 24.12.2026):", k && k.kalender && k.kalender.datum),
        status,
        h("div", { style: "text-align:right" }, h("button", { onclick: () => go({ name: "bunde" }) }, "Abbrechen"),
          h("button", { class: "pri", onclick: async () => {
            try {
              const satz = gleichInSich(Object.fromEntries(GEHEIM.map(x => [x, f[x].value])), T), stand = GEHEIM.map(x => f[x].value).join("\n");
              if (satz && gleichOk !== stand) { gleichOk = stand; return say(satz + " " + T("Noch einmal auf „Speichern“ speichert ihn trotzdem."), true); }
              say("Speichere Schlüsselbund …");
              const nk = { name: f.name.value, s1_master: f.s1_master.value, s2_master: f.s2_master.value, s3_master: f.s3_master.value,
                s3_zusatzschluessel: f.s3_zusatzschluessel.value, kalender: calOn.checked || f.datum.value.trim() ? { aktiv: calOn.checked, datum: f.datum.value.trim() } : null };
              await engine.call("bundleParse", JSON.stringify({ format: "Tropfen-Schluesselbund", version: 4, ...strip(nk) }), nk.name);
              const saved = await addKeyring(nk, k && k.id);
              if (cid && !chan(cid).kr) setChan(cid, { kr: saved.id });
              go({ name: "bunde" }); say(fill("Schlüsselbund „{0}“ gespeichert ({1}).", saved.name, saved.fingerabdruck));
            } catch (e) { say(e.message, true); }
          } }, "Speichern")));
    }

    function viewPaste() {
      const ta = h("textarea", { value: view.text || "", placeholder: "Einmal-QR-Link oder Schlüsselbund als Text" }), wer = h("input", { type: "text", placeholder: "Name (falls nicht im Text)" });
      const code = h("input", { type: "text", placeholder: "Code zum QR (12 Zeichen)", style: "display:none", autocomplete: "off" });
      let fraglich = null;                             // {nehmen, text, name}: wartet auf „Trotzdem übernehmen“ (C-30)
      root.append(h("h2", {}, "QR-Link oder Text einfügen"), note("Den Link aus der Handy-Kamera (Einmal-QR) oder den Inhalt einer Schlüsselbund-Datei."), ta, wer, code, status,
        h("div", { style: "text-align:right" }, h("button", { onclick: async () => { try { const t = await karten.lesen(); if (t) ta.value = t.trim(); } catch (e) { say(e.message, true); } } }, "Aus Foto oder Scan…"), h("button", { onclick: () => go({ name: "bunde" }) }, "Abbrechen"),
          h("button", { class: "pri", onclick: async ev => {
            // (Grok C-30) Prüfsumme/Prüfwert passen nicht: erst beim zweiten Klick („Trotzdem übernehmen“) übernehmen
            const btn = ev.currentTarget, fertig = k => { fraglich = null; go({ name: "bunde" }); say(fill("Schlüsselbund „{0}“ übernommen ({1}).", k.name, k.fingerabdruck)); };
            const warne = (nehmen, w) => { fraglich = { nehmen, text: ta.value, name: wer.value }; btn.textContent = T("Trotzdem übernehmen");
                                      say(T(w) + " " + T("Mit veränderten Schlüsseln wären neue Nachrichten für die Gegenstelle unlesbar – nur übernehmen, wenn du weißt, warum die Datei anders ist."), true); };
            try {
              if (fraglich && fraglich.text === ta.value && fraglich.name === wer.value) return fertig(await fraglich.nehmen());
              fraglich = null; btn.textContent = T("Übernehmen");
              if (looksLikeQR(ta.value)) {
                const r = await qrTake({ engine, used: qrUsed, saveUsed: l => host.save("qr_benutzt", l), addKeyring, offen, koppeln }, ta.value.trim(), code, wer.value.trim());
                if (r.needCode) return say("Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.", true);
                if ("gekoppelt" in r && !r.gekoppelt) return say("Nicht gekoppelt. Für einen neuen Versuch lass dir auf dem anderen Gerät einen neuen QR-Code zeigen.", true);
                if ("gekoppelt" in r) { go({ name: "sync" }); return say(r.gekoppelt.ordner ? KOPPELN.ORDNER_WAEHLEN : fill("Gerät gekoppelt: {0} Schlüsselbunde sind jetzt auch hier.", r.gekoppelt.eintraege)); }
                if (r.warn) return warne(r.nehmen, r.warn);
                return fertig(r.k);
              }
              const k = await engine.call("bundleParse", ta.value, wer.value.trim()); if (!k.name) throw new Error("Bitte einen Namen angeben.");
              if (k.warn) return warne(() => addKeyring(k), k.warn);
              fertig(await addKeyring(k));
            } catch (e) { say(e.message, true); }
          } }, "Übernehmen")));
    }

    function viewQR(k) {
      root.append(h("h2", {}, roh(T("Einmal-QR") + " – " + k.name)), qrShow({ h, T, engine, onError: e => say(e.message, true) }, k), status, zurueck());
    }

    /** Text entschlüsseln: zuerst der gewählte Schlüsselbund, dann alle anderen */
    async function textAuf(code, zuerst) {
      let last = null;
      const alle = [zuerst, ...allKeyrings().filter(x => x !== zuerst)], t = await engine.call("merk", "text", code, alle.map(strip)).catch(() => -1);
      for (const k of t >= 0 ? [alle[t]] : alle) {
        try { return { ...await einmal.oeffnen(await engine.call("decode", code, k, !guessStage(code))), kr: name(k) }; } catch (e) { last = e; if (e.kind !== "auth") break; }
      }
      throw last && last.kind !== "auth" ? last : new Error("Kein Schlüsselbund passt.");
    }

    // ---- „Ton“
    function viewTon() {
      const sel = krSelect(cid, false), st = stufenWahl(), kr = () => krById(sel.value) || STD;
      root.append(h("label", {}, "Schlüsselbund:", sel), h("label", {}, "Schutz:", st), ...tonSeite({ h, T, fill, say, note, download, pick: pickFiles, fmtSize, zahl: x => zahl(T, x), entwurf, kr, stufe: stageFor, zusatz, ich, bunde: () => { const g = kr(); return [g, ...(gesperrt() ? [] : keyrings.filter(k => k.id !== g.id)), ...(g === STD ? [] : [STD])].map(strip); },
        karte: (titel, ...kids) => h("div", {}, h("h3", {}, titel), ...kids), rufe: (op, ...a) => mitAbbruch(engine.call(op, ...a), "Rechne …"), get wahl() { return settings.ton; }, merken: x => { settings.ton = x; saveSettings(); },
        nachricht: code => textAuf(code, kr()), wer: erg => sigZeile({ h, T, fill, sig, erg, say }), datei: trpf => decryptFileBytes(trpf, cid), zeigeDatei: preview,
        bund: k => addKeyring(k) }), status);
    }

    // ---- „Laufwerke“
    function viewLaufwerke() {
      if (gesperrt()) root.append(h("h3", {}, "Gespeicherte Schlüsselbunde entsperren"), schutzUI().entsperren(draw));
      root.append(lw.seite(), status); lwSay = (t, bad) => { if (status.isConnected) say(t, bad); else { lwSay = null; toast(T(t), bad, 6000); } };
    }

    // ---- „Nachricht“
    function viewText() {
      const sel = krSelect(cid, false), st = stufenWahl();
      if (view.text != null) { entwurf.text = view.text; view.text = null; }
      const inp = h("textarea", { value: entwurf.text }), out = h("textarea", { readOnly: true, value: entwurf.ergebnis });
      const wer = h("div", {}), sigZeig = (erg, satz = "") => { entwurf.sig = [erg, satz]; wer.replaceChildren(erg ? sigZeile({ h, T, fill, sig, erg, say }) : satz ? note(satz) : ""); };
      const kr = () => krById(sel.value) || STD, zeig = t => { out.value = entwurf.ergebnis = t; sigZeig(null); };
      if (entwurf.ergebnis && entwurf.sig) sigZeig(...entwurf.sig);
      inp.addEventListener("input", () => { entwurf.text = inp.value; });
      const auf = async () => {
        if (!inp.value.trim()) return say("Erst Tropfen-Text einfügen.", true);
        say("Entschlüssele …"); zeig("");
        try {
          const r = await textAuf(inp.value, kr()), hw = []; zeig(EXT.afterDecrypt(exts, r.plain, hw)); entwurf.klar = true; sigZeig(r.unterschrift);
          say(fill("Entschlüsselt, alle Prüfungen in Ordnung (S{0}, Schlüsselbund „{1}“).", r.stage, r.kr) + offenSatz(r.angaben, { T, fill }, false) + hw.map(x => " – " + T(x)).join(""), hw.length > 0);
        } catch (e) { say(e.message, true); }
      };
      root.append(h("label", {}, "Schlüsselbund:", sel), nur(h("label", {}, "Schutz:", st), stageFor() !== 3), nur(h("label", {}, "Gültig:", " ", gueltigFeld(h, entwurf.gueltig, v => { entwurf.gueltig = v; })), (entwurf.gueltig || "immer") !== "immer"), h("label", {}, "Dein Text – oder ein Tropfen-Code, den du entschlüsseln willst:", inp),
        h("button", { class: "pri", "data-taste": "zu", onclick: async () => {
          if (!inp.value) return say("Erst Text eingeben.", true);
          say("Verschlüssele und prüfe …"); zeig(""); entwurf.klar = false;
          try {
            const hw = [], ang = ausWahl(entwurf.gueltig || "immer"); zeig(await mitAbbruch(engine.call("encode", EXT.beforeEncrypt(exts, inp.value, hw), kr(), stageFor(), zusatz(), ich(), ang), "Verschlüssele …"));
            if (ich()) sigZeig(null, stageFor() >= 2 ? "Mit deiner Unterschrift." : "Ohne Unterschrift: Die gibt es erst ab S1 + S2.");
            say(fill("Verschlüsselt (Stufe {0}) und zur Probe wieder entschlüsselt – alles in Ordnung.", stageFor()) + giltSatz(ang, { T, fill }) + (kr() === STD ? " " + T("Achtung: Standard-Schlüssel sind öffentlich.") : "")
              + [...hw, ...langHinweis(inp.value.length, out.value.length)].map(x => " – " + T(x)).join(""), kr() === STD || hw.length > 0);
          } catch (e) { say(e.message, true); }
        } }, "Verschlüsseln"),
        h("button", { "data-taste": "auf", onclick: auf }, "Entschlüsseln"),
        h("button", { onclick: async () => {
          let t = ""; try { t = discordPC() ? DiscordNative.clipboard.read() : await navigator.clipboard.readText(); } catch { /* nicht erlaubt */ } if (!t) return say("Zwischenablage nicht lesbar – bitte einfügen (Strg+V).", true);
          if (looksLikeQR(t)) return go({ name: "paste", text: t.trim() });
          inp.value = entwurf.text = t; await auf();
        } }, "Einfügen und entschlüsseln"),
        h("button", { onclick: () => { inp.value = entwurf.text = ""; zeig(""); say("Eingabe und Ergebnis geleert."); } }, "Leeren"),
        ...(keyrings.length ? [note("Zum Entschlüsseln probiert Tropfen auch alle anderen Schlüsselbunde. Du musst nicht suchen, welcher passt.")] : []),
        h("label", {}, "Ergebnis:", out), wer, h("button", { onclick: async () => {
          if (!out.value) return say("Es gibt noch kein Ergebnis zum Kopieren.", true);
          const r = await kopieren(out.value, out, entwurf.klar); if (r) say(kopiertSatz(r, T, fill)); else say("Kopieren nicht erlaubt – der Text ist markiert (Strg+C).", true);
        } }, "Kopieren"),
        h("button", { onclick: () => { if (!out.value) return say("Es gibt noch kein Ergebnis zum Speichern.", true); download(new TextEncoder().encode(out.value), "Tropfen.txt", "text/plain;charset=utf-8"); say("Gespeichert."); } }, "Speichern…"), status);
    }

    // ---- „Dateien“
    function viewFile() {
      const sel = krSelect(cid, false), res = h("div", { class: "trpf-box", style: "display:none" }), liste = h("div", {}); let kZu, kAuf;
      const busy = t => { res.style.display = ""; res.className = "trpf-box wait"; res.textContent = T(t); };
      const fehler = e => { res.className = "trpf-box err"; res.textContent = T(e.message); };
      const bytes = f => f;                                  // die Datei selbst: gelesen wird sie stückweise im Rechen-Thread
      const kr = () => krById(sel.value) || STD, schutz = () => settings.datei_schutz ?? FEHLERSCHUTZ;
      const felder = dateiFelder({ h, T, fill, entwurf: entwurf.datei = entwurf.datei || {}, bunde: () => keyrings, gewaehlt: kr, settings, saveSettings }), mehrStrip = w => ({ ...w, mehr: w.mehr.map(strip) });
      const schutzWahl = h("select", { onchange: () => { settings.datei_schutz = +schutzWahl.value; saveSettings(); } }, SCHUTZ_WAHL.map(([k, t]) => h("option", { value: String(k), selected: k === schutz() }, t)));
      const teilWahl = h("select", { onchange: () => { settings.datei_teile = +teilWahl.value; saveSettings(); } }, Object.entries(GROESSEN).map(([k, t]) => h("option", { value: k, selected: +k === (settings.datei_teile || 0) }, t)));
      const rechne = (...a) => engine.call(...a), laden = async (enc, n) => { const t = await ablegen(enc, n, settings.datei_teile, { rechne, download, sprache: T.lang }); return t ? " " + fill("Aufgeteilt in {0} Teile – zum Öffnen alle zusammen auswählen.", t) : ""; };
      root.append(h("label", {}, "Schlüsselbund:", sel), h("label", {}, "Schutz:", " ", h("span", {}, ["S1 + S2 + S3 – bei Dateien immer", "S1 + S2 + S3 + Zusatz-Schichten", "S1 + S2 + S3 + neun Zusatz-Schichten"][zusatz()]), ich() ? " · " : "", ich() ? h("span", {}, "mit deiner Unterschrift") : ""),
        verlauf = verlaufView({ h, T, note, protokoll, titel: (t, ...k) => h("div", {}, h("h3", {}, t), ...k), nochmal: e => {      // Schlüsselbund einstellen, dann der gewohnte Knopf
          if (e.art === "ver") { const k = [...sel.options].find(o => { const x = krById(o.value) || (o.value === "std" ? STD : null); return x && name(x) === e.bund; }); if (!k) return fehler(new Error(fill("Den Schlüsselbund „{0}“ gibt es nicht mehr.", e.bund))); sel.value = k.value; }
          (e.art === "ver" ? kZu : kAuf).click();
        } }),
        h("h3", {}, "Verschlüsseln"),
        kZu = h("button", { class: "pri", onclick: async () => {
          const files = await pickFiles("*/*", true); if (!files.length) return;
          const k = kr(), salt3 = crypto.getRandomValues(new Uint8Array(32));      // ein Auftrag, ein Salz: die langsame Ableitung läuft nur einmal
          let neu; try { neu = felder.wahl(); } catch (e) { return fehler(e); }
          for (const [i, file] of files.entries()) {
            const text = (files.length > 1 ? fill("{0} von {1}", i + 1, files.length) + ": " : "") + fill("Verschlüssele {0} ({1}) …", file.name, fmtSize(file.size));
            try {
              busy(text); const enc = await mitAbbruch(engine.call("encryptFile", file, file.name, k, { salt3, schutz: schutz(), zusatz: zusatz(), unterschrift: ich(), ...mehrStrip(neu) }), text);
              const teile = await laden(enc, file.name + ".trpf") + felder.satz(neu); protokoll.eintragen("ver", file.name, { bund: name(k) });
              res.className = "trpf-box"; res.textContent = (files.length > 1 ? fill("{0} Dateien verschlüsselt. Sie liegen bei deinen Downloads.", i + 1) : fill("Datei verschlüsselt: {0} → {1} ({2}).", file.name, file.name + ".trpf", fmtSize(laenge(enc)))) + teile;
            } catch (e) { fehler(e); return; }
          }
        } }, "Datei verschlüsseln…"),
        h("button", { onclick: async () => {
          const files = await ordnerWaehlen(h); if (!files.length) return;
          let neu; try { neu = felder.wahl(); } catch (e) { return fehler(e); }
          const k = kr(), top = (files[0].webkitRelativePath || files[0].name).split("/")[0] || T("Ordner"), text = fill("{0}: {1} Dateien ({2}) packen …", top, files.length, fmtSize(files.reduce((a, f) => a + f.size, 0)));
          try {
            const { liste: l, ordner } = einsammeln(files);
            busy(text); const tar = await engine.call("tarBuild", l, ordner); l.length = 0;
            const enc = await mitAbbruch(engine.call("encryptFile", tar, top + ".tar", k, { schutz: schutz(), zusatz: zusatz(), unterschrift: ich(), compress: false, typ: "Ordner (tar)", metaExtra: { ordner: true, dateien: files.length }, ...mehrStrip(neu) }), text);
            const teile = await laden(enc, top + ".trpf") + felder.satz(neu); protokoll.eintragen("ver", top, { bund: name(k) });
            res.className = "trpf-box"; res.textContent = fill("Ordner „{0}“ → {1}.trpf ({2} Dateien, {3}). Beim Entschlüsseln wird wieder ein Ordner daraus.", top, top, files.length, fmtSize(laenge(enc))) + teile;
          } catch (e) { fehler(e); }
        } }, "Ordner verschlüsseln…"),
        ...(cid ? [h("button", { onclick: () => sendFile(cid, kr()) }, "Datei verschlüsseln und senden…")] : []),
        ...nur([h("label", {}, "Fehlerschutz:", schutzWahl), h("label", {}, "In Teile aufteilen:", teilWahl)], settings.datei_teile), ...nur([...felder.el, note(felder.HINWEIS)], felder.aktiv),
        nur(note("Mit Fehlerschutz repariert Tropfen kaputte Stellen beim Öffnen von selbst, zum Beispiel nach einem abgebrochenen Download oder auf einem alten USB-Stick. Die Datei wird dafür größer. Aufgeteilte Dateien öffnest du, indem du alle Teile zusammen auswählst."), settings.datei_teile),
        ...(cid && !ansicht.einfach ? [note("In den Chat gehen Dateien ohne Fehlerschutz: Discord überträgt sie heil, und dort zählt jedes Megabyte. Zu große teilt Tropfen dort von selbst auf.")] : []),
        h("h3", {}, "Entschlüsseln"),
        kAuf = h("button", { class: "pri", onclick: async () => {
          const [file, ...mehr] = await gruppen(await pickFiles(".trpf,*/*", true), bytes, rechne); if (!file) return;
          if (mehr.length) {                                          // mehrere: jede gleich zu den Downloads, Fehler am Ende
            const gut = [], schlecht = [], wer = new Map();
            for (const [i, f] of [file, ...mehr].entries()) {
              try { const b = await f.lesen(); busy(fill("{0} von {1}", i + 1, mehr.length + 1) + ": " + fill("Entschlüssele {0} …", f.name)); const out = await decryptFileBytes(b, cid, f.name);
                if (out.ordner) download(out.data, out.name); else download(out.data, out.name, mimeOf(out.name)); gut.push(f.name);
                if (out.unterschrift) { const x = sig.kurz(out.unterschrift, { T, fill })[0]; wer.set(x, (wer.get(x) || 0) + 1); } }
              catch (e) { schlecht.push(f.name + ": " + T(fehlerSatz(f, e))); }
            }
            res.className = "trpf-box" + (schlecht.length ? " err" : ""); res.replaceChildren(roh(fill("{0} Dateien entschlüsselt. Sie liegen bei deinen Downloads.", gut.length)), ...[...wer].map(([x, i]) => note(roh(`${x}: ${i}`))), ...schlecht.map(s => note(roh(s))));
            return;
          }
          try { const b = await file.lesen(); busy(fill("Entschlüssele {0} …", file.name)); const out = await decryptFileBytes(b, cid, file.name); res.className = "trpf-box"; res.replaceChildren(preview(out), out.repariert ? note(fill("{0} beschädigte Stellen hat der Fehlerschutz repariert. Mache am besten eine neue Kopie der verschlüsselten Datei („Dateien prüfen…“ → „Reparieren…“).", out.repariert)) : ""); } catch (e) { fehler(new Error(fehlerSatz(file, e))); }
        } }, "Datei entschlüsseln…"),
        h("button", { onclick: async () => {
          const files = await gruppen(await pickFiles(".trpf,*/*", true), bytes, rechne); if (!files.length) return;
          let gut = 0; liste.replaceChildren();
          for (const f of files) {
            let b, x; try { b = await f.lesen(); busy(fill("Prüfe {0} …", f.name)); x = await engine.call("fileCheck", b, [kr(), ...allKeyrings().filter(k => k !== kr())].map(k => ({ ...strip(k), id: k.id, name: name(k) }))); } catch (e) { x = { zustand: f.teile ? "abgeschnitten" : "fehler", grund: e.message }; }
            if (f.satz && x.zustand !== "ok") x.grund = f.satz;
            const [txt, farbe] = { ok: ["in Ordnung", "#5fd08f"], reparierbar: ["reparierbar", "#f0b45a"], beschaedigt: ["beschädigt", "#f0b45a"], abgeschnitten: ["abgeschnitten", "#f0b45a"], schluessel: ["kein Schlüssel passt", "#f0b45a"], keine: ["keine Tropfen-Datei", ""] }[x.zustand] || ["nicht lesbar", "#ff8a7d"];
            gut += x.zustand === "ok";
            liste.append(h("div", { class: "trpf-row", title: x.grund ? T(x.grund) : x.sha256 ? fill("SHA-256 des Originals: {0}", x.sha256) : "" }, h("span", { class: "n" }, roh(f.name)), h("span", { style: "color:" + farbe }, txt), h("span", { class: "fp" }, roh(x.bund || "–")), x.unterschrift ? h("span", { class: "trpf-sig-" + sig.kurz(x.unterschrift, { T, fill })[1], title: sig.satz(x.unterschrift, { T, fill })[0] }, roh(sig.kurz(x.unterschrift, { T, fill })[0])) : null,
              x.repariert > 0 && !x.offen ? h("button", { onclick: async () => {
                try { const r = await engine.call("fileRepair", b); download(r.data, f.name.replace(/(\.trpf)?$/i, " " + T("(repariert)") + ".trpf")); res.className = "trpf-box"; res.textContent = fill("{0} beschädigte Stellen repariert. Die heile Kopie liegt bei deinen Downloads.", r.repariert); } catch (e) { fehler(e); }
              } }, "Reparieren…") : b && ["beschaedigt", "abgeschnitten"].includes(x.zustand) ? h("button", { onclick: async () => {
                busy(fill("Rette {0} …", f.name));
                try {
                  const r = await einmal.oeffnen(await engine.call("fileRescue", b, krById(x.kr) || kr())), text = fill("Gerettet: {0} – {1} heil, {2} fehlen.", r.name, fmtSize(r.heil), fmtSize(r.verloren));
                  res.className = "trpf-box"; if (r.ordner) res.replaceChildren(ordnerAnsicht(ordnerTeile(text), auspacken(r), true)); else { download(r.data, r.name, r.typ || undefined); res.textContent = text; }
                } catch (e) { fehler(e); }
              } }, "Retten…") : null));
          }
          res.className = "trpf-box"; res.textContent = fill("{0} von {1} Dateien in Ordnung.", gut, files.length);
        } }, "Dateien prüfen…"),
        note("„Dateien prüfen“ sagt dir, ob sie heil sind und welcher Schlüsselbund passt – ohne etwas zu verändern."),
        ...nur([h("h3", {}, "Schlüsselbund wechseln"),
        h("button", { onclick: async () => {
          const neu = kr(); if (neu === STD) return fehler(new Error("Wähle oben zuerst den neuen Schlüsselbund. Die Standard-Schlüssel sind öffentlich und schützen nichts."));
          const alle = await gruppen(await pickFiles(".trpf,*/*", true), bytes, rechne), andere = allKeyrings().filter(k => k !== neu), gut = [], schon = [], schlecht = []; let ohne = 0; if (!alle.length) return;
          for (const [i, g] of alle.entries()) {
            try { const b = await g.lesen(), text = fill("{0} von {1}", i + 1, alle.length) + ": " + fill("Schlüssele {0} um …", g.name); busy(text);
              const enc = await mitAbbruch(engine.call("umschluesseln", b, strip(neu), andere.map(strip), zusatz(), sig.geheim, felder.wahl().mehr.map(strip)), text); if (enc) { await laden(enc.data, g.name); gut.push(g.name); ohne += !!enc.weg; } else schon.push(g.name); }
            catch (e) { schlecht.push(`${g.name}: ${T(fehlerSatz(g, e))}`); }
          }
          res.className = "trpf-box" + (schlecht.length ? " err" : "");
          res.replaceChildren(...[gut.length && fill("{0} Dateien haben jetzt den neuen Schlüsselbund. Sie liegen bei deinen Downloads – ersetze damit die alten.", gut.length), schon.length && fill("{0} hatten ihn schon.", schon.length), ohne && fill("Bei {0} fiel die Unterschrift eines anderen weg: Sie galt nur mit dem alten Schlüsselbund.", ohne), ...schlecht].filter(Boolean).map(s => h("div", {}, roh(s))));
        } }, "Dateien umschlüsseln…"),
        note("Schon verschlüsselte Dateien bekommen den Schlüsselbund, der oben gewählt ist – zum Beispiel, wenn jemand den alten kennt, der ihn nicht mehr haben soll. Der alte muss noch gespeichert sein.")]), res, liste);
    }

    // ---- „Geräte-Sync“
    function viewSync() {
      if (gesperrt()) { root.append(h("h3", {}, "Gespeicherte Schlüsselbunde entsperren"), schutzUI().entsperren(draw)); return; }
      const ARTEN = [["ordner", KOPPELN.NAMEN.ordner], ["gist", "Privater GitHub-Gist"], ["repo", "Privates GitHub-Repository"], ["server", "Eigener Sync-Server"], ["datei", "Nur als Datei (speichern und laden)"]];
      const z = syncCfg, inp = (v, ph, type = "text") => h("input", { type, class: "spaeter", value: v || "", placeholder: ph || "" });      // „spaeter“: kein Cursor von selbst
      const art = h("select", {}, ARTEN.map(([k, l]) => h("option", { value: k, selected: (z.art || (host.ordner ? "ordner" : "gist")) === k }, l)));
      const wahl = { ordner: z.ordner || "" };
      const token = inp(z.token, "Token", "password"), gid = inp(z.gist_id, "leer = neu anlegen"),
        repo = inp(z.repo, "besitzer/name"), url = inp(z.url, "http://192.168.1.10:8765/anna"), pw = inp(z.pw, "auf allen Geräten gleich", "password");
      const keep = h("input", { type: "checkbox", checked: !!z.pw }), auto = h("input", { type: "checkbox", checked: !!z.auto });
      const rows = { ordner: () => ORDNER.ordnerZeilen({ h, T: () => T, o: host.ordner, grund: ORDNER.NUR_FENSTER, wahl, say, note }),
        gist: () => [h("label", {}, "GitHub-Token:", token), h("label", {}, "Gist-ID:", gid)],      // erst beim Zeigen bauen: dasselbe Token-Feld steht in drei Listen
        repo: () => [h("label", {}, "GitHub-Token:", token), h("label", {}, "Repository:", repo)],
        server: () => [h("label", {}, "Server-Adresse:", url), h("label", {}, "Token:", token)], datei: () => [] };
      const box = h("div", {});
      const show = () => box.replaceChildren(...rows[art.value]());
      art.onchange = show; show();
      // Ort, Passwort und „von selbst“ gehören zusammen: gemerkt wird das Passwort erst nach einem gelungenen Abgleich. Vorher merkte sich das
      // Fenster auch das einmalige für „Tresor in Datei speichern…“ und ein vertipptes – der Abgleich von selbst ging danach nicht mehr.
      const ort = () => ({ art: art.value, token: token.value.trim(), gist_id: gid.value.trim(), repo: repo.value.trim(), url: url.value.trim(), ordner: wahl.ordner });
      const wahlMerken = () => { if (!syncCfg.letzter) Object.assign(syncCfg, ort()); syncCfg.auto = auto.checked; if (!keep.checked) delete syncCfg.pw; saveSync(); };
      const abgleichen = async () => {
        const vorher = { ...syncCfg }; Object.assign(syncCfg, ort());
        try { const r = await runSync(false, pw.value); syncCfg.auto = auto.checked; if (keep.checked) syncCfg.pw = pw.value; else delete syncCfg.pw; saveSync(); return r; }
        catch (e) { if (vorher.letzter) { for (const k of ["art", "token", "gist_id", "repo", "url", "ordner"]) syncCfg[k] = vorher[k]; saveSync(); } throw e; }
      };
      const passwort = () => { wahlMerken(); if (!pw.value) { say("Bitte erst das Sync-Passwort eingeben.", true); return false; } return true; };
      root.append(
        note("Deine Geräte (PC, Handy, Discord-Plugin, Browser) teilen sich einen verschlüsselten Tresor mit allen gespeicherten Schlüsselbunden. Du bestimmst, wo er liegt; dort sieht man nur verschlüsselte Daten. Gib auf jedem Gerät dasselbe Sync-Passwort ein – Änderungen und Löschungen wandern dann mit."),
        h("label", {}, "Ablageort:", art), box, h("label", {}, "Sync-Passwort:", pw),
        h("label", {}, keep, " ", "auf diesem Gerät merken"),
        ...(tresor.zustand === "offen" ? [] : [note("Ein gemerktes Sync-Passwort liegt nur dann verschlüsselt auf diesem Gerät, wenn auf der Seite „Schlüssel“ der Schutz („Schützen…“) eingeschaltet ist.")]),
        h("label", {}, auto, " ", "Beim Start und nach jeder Änderung von selbst abgleichen"),
        h("button", { class: "pri", onclick: async () => {
          if (!passwort()) return; if (art.value === "datei") return say("Bei „Nur als Datei“ bitte „Tresor in Datei speichern…“ und „Tresor aus Datei laden…“ benutzen.", true);
          say("Gleiche ab …");
          try { const r = await abgleichen(); say(syncMsg(r.stats) + (r.gist_id && !gid.value ? " " + fill("Gist-ID für die anderen Geräte: {0}", r.gist_id) : "")); gid.value = syncCfg.gist_id || ""; }
          catch (e) { say("Achtung: " + T(e.message), true); }
        } }, "Jetzt abgleichen"),
        h("button", { onclick: () => { const c = ort(); try { KOPPELN.paket(c, pw.value, auto.checked); } catch (e) { return say(e.message, true); } go({ name: "koppeln", c, pw: pw.value, auto: auto.checked }); } }, "Weiteres Gerät koppeln (QR)…"),
        h("button", { onclick: async () => {
          if (!passwort()) return;
          try { const r = await engine.call("sync_export", keyrings, syncCfg.dev, pw.value, sig.fuerSync); syncCfg.dev = r.dev; saveSync(); download(r.blob, "tropfen-sync.trps"); say("Tresor gespeichert: tropfen-sync.trps"); }
          catch (e) { say("Achtung: " + T(e.message), true); }
        } }, "Tresor in Datei speichern…"),
        h("button", { onclick: async () => {
          if (!passwort()) return;
          const [file] = await pickFiles(".trps,*/*"); if (!file) return;
          try { const r = await engine.call("sync_run", keyrings, syncCfg.dev, [await dateiLesen(file)], pw.value, sig.fuerSync); await adoptKeyrings(r.keyrings, r.dev, r.sig, r.weg); saveSync(); say(syncMsg(r.stats)); }
          catch (e) { say("Achtung: " + T(e.message), true); }
        } }, "Tresor aus Datei laden…"),
        status, note(syncCfg.letzter ? fill("Letzter Abgleich: {0}", syncCfg.letzter) : "Noch nie abgeglichen."),
        fassungenView({ h, T, fill, fassungen, pw: () => pw.value, oeffnen: (b, p) => engine.call("sync_fassung", keyrings, b, p), uebernehmen, say }));
    }
    function viewKoppeln({ c, pw, auto }) {
      root.append(h("h2", {}, "Weiteres Gerät koppeln"), qrShow({ h, T, engine, onError: e => say(e.message, true) }, { koppeln: () => KOPPELN.paket(c, pw, auto) }), status, zurueck("sync"));
    }

    // ---- „Suchen“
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
            h("div", { class: "trpf-hit-h" }, roh(chanName(e.cid) + " · " + new Date(e.t).toLocaleString() + (kr ? " · " + kr.name : ""))),
            h("div", { "data-notr": "1" }, roh(a), b ? h("mark", {}, roh(b)) : "", roh(c)));
        }));
        info.textContent = T(q.value.trim() ? `${hits.length}${hits.length >= 200 ? "+" : ""} Treffer · ${idx.size} Nachrichten im Index` : `${idx.size} entschlüsselte Nachrichten im Index.`);
      };
      q.oninput = () => { clearTimeout(t); t = setTimeout(run, 150); };
      let armed = false;
      const wipe = h("button", { class: "bad", onclick: async () => {
        if (!armed) { armed = true; wipe.textContent = T("Wirklich den ganzen Index löschen?"); setTimeout(() => { armed = false; wipe.textContent = T("Index löschen"); }, 4000); return; }
        await idxClear(); run(); } }, "Index löschen");
      root.append(h("h3", {}, "In entschlüsselten Nachrichten suchen"), q, info, list,
        note(settings.index ? `Gemerkt wird jede Nachricht, die Tropfen entschlüsselt hat – gespeichert nur verschlüsselt mit dem jeweiligen Schlüsselbund, höchstens ${MAX_ENTRIES} Nachrichten.` :
          "Das Merken ist in den Einstellungen ausgeschaltet – gesucht wird nur im bisherigen Index."), wipe);
      run();
    }

    // ---- „Einstellungen“
    const stufenWahl = () => {
      const s = h("select", { onchange: () => { settings.stage = +s.value; saveSettings(); refreshButtons(); } }, [3, 2, 1].map(x => h("option", { value: x, selected: stageFor() === x },
        { 3: "S1 + S2 + S3 – höchste Sicherheit", 2: "S1 + S2 – schnell und stark", 1: "S1 – nur Tarnung" }[x])));
      return s;
    };
    function viewEinstellungen() {
      const limSel = h("select", { onchange: () => { settings.limit = limSel.value === "auto" ? "auto" : +limSel.value; saveSettings(); } },
        [["auto", `automatisch (jetzt ${limitNow()})`], [2000, "2000 Zeichen (normal)"], [4000, "4000 Zeichen (Nitro)"]].map(([v, t]) => h("option", { value: v, selected: String(settings.limit) === String(v) }, t)));
      const cb = (key, text) => h("label", {}, h("input", { type: "checkbox", checked: !!settings[key], onchange: e => { settings[key] = e.target.checked; saveSettings(); cache.clear(); scanSoon(); } }), " ", text);
      const lgSel = h("select", { onchange: () => { settings.lang = lgSel.value; saveSettings(); applyLang(); cache.clear(); refreshButtons(); scanSoon(); draw(); } },
        [["auto", "Wie Discord"], ...Object.entries(languages(customLangs))].map(([v, n]) => h("option", { value: v, selected: (settings.lang || "auto") === v }, n)));
      const lgLoad = h("button", { onclick: async () => {
        const [f] = await pickFiles(".json,application/json");
        if (!f) return;
        try {
          const d = JSON.parse(await f.text());
          if (!validLang(d) || !d.sprache) throw new Error("Das ist keine Tropfen-Sprachdatei.");
          customLangs[String(d.sprache).toLowerCase().slice(0, 12)] = d; await host.save("sprachen", customLangs);
          settings.lang = String(d.sprache).toLowerCase().slice(0, 12); saveSettings(); applyLang(); cache.clear(); refreshButtons(); scanSoon(); draw();
          toast(fill("Sprache „{0}“ geladen.", d.name || d.sprache));
        } catch (e) { toast(e.message, true); }
      } }, "Sprachdatei laden…");
      const extBox = h("div", {}, exts.map((e, i) => h("div", { class: "trpf-row" }, h("span", { class: "n", title: e.beschreibung }, roh(e.name + (e.version ? " " + e.version : ""))),
        h("button", { class: "bad", onclick: async () => { extRaw.splice(i, 1); await host.save("erweiterungen", extRaw); loadExts(extRaw); applyLang(); draw(); } }, "Entfernen"))),
        h("button", { onclick: async () => {
          const [f] = await pickFiles(".json,application/json"); if (!f) return;
          try { const o = JSON.parse(await f.text()); const e = EXT.parse(o); const i = extRaw.findIndex(x => x.id === e.id); if (i >= 0) extRaw[i] = o; else extRaw.push(o);
            await host.save("erweiterungen", extRaw); loadExts(extRaw); applyLang(); toast(fill("Erweiterung „{0}“ geladen.", e.name)); draw(); }
          catch (e) { toast(e.message, true, 6000); }
        } }, "Erweiterung laden…"));
      root.append(h("h3", {}, "Sicherheit"), sicherheitView({ h, T, kr: chanKr(cid) || keyrings[0] || STD, stage: stageFor(), anzahl: keyrings.length, bunde: keyrings, tresor, sync: syncCfg,
          updates: host.noSelfUpdate || host.writeSelf ? (settings.autoUpdate === false && !host.noSelfUpdate ? "aus" : "auto") : "hinweis",
          bausteine: !!engine.mode,
          taten: { bund_neu: ["Neuer Schlüsselbund…", () => go({ name: "neu" })], schluessel: ["Schlüssel ansehen", () => go({ name: "bunde" })], stufe3: ["Auf S3 stellen", () => { settings.stage = 3; saveSettings(); refreshButtons(); draw(); }],
            schuetzen: ["Schützen…", () => go({ name: gesperrt() ? "bunde" : "schutz" })], sync: ["Geräte-Sync…", () => go({ name: "sync" })], updates: ["Updates einschalten", () => { settings.autoUpdate = true; saveSettings(); draw(); autoUpdate(true); }] } }),
        h("h3", {}, "Schutz beim Benutzen"), schutzView({ h, note, settings, save: saveSettings, geschuetzt: tresor.zustand !== "aus", erweiterung: !!host.noSelfUpdate, nur, taste: host.noSelfUpdate ? TASTE_ERWEITERUNG : "Alt + L sperrt sofort, überall in Discord." }), nur(protokollView({ h, T, note, protokoll, settings, save: saveSettings }), settings.protokoll),
        h("h3", {}, "Ansicht"), ansicht.wahl(), note(ansicht.HINWEIS),
        ...nur([h("h3", {}, "Verschlüsseln"), h("label", {}, "Schutz:", stufenWahl())], stageFor() !== 3), ...nur([h("label", {}, "Nachrichtenlänge:", limSel), note("S3 braucht ein paar Sekunden je Nachricht. Erwähnungen, Emoji-Kürzel und Links wirken in verschlüsselten Nachrichten nicht."),
        h("h3", {}, "Nachrichten"),
        cb("auto", "Empfangene Tropfen-Nachrichten automatisch entschlüsseln"),
        cb("tryAll", "Passt der Kanal-Schlüsselbund nicht: alle anderen probieren"),
        cb("hide", "Geheimtext unter der entschlüsselten Nachricht klein machen"),
        cb("rim", "Farbigen Rand ums Eingabefeld zeigen, solange verschlüsselt wird"),
        cb("badge", "Stufe und Schlüsselbund an jeder entschlüsselten Nachricht anzeigen"),
        cb("index", "Entschlüsselte Nachrichten für die Suche merken (nur verschlüsselt gespeichert)")]),
        h("h3", {}, "Sprache / Language"), lgSel, lgLoad,
        h("h3", {}, "Updates"),
        host.noSelfUpdate ? note("Aktualisiert sich mit der Tropfen-Browser-Erweiterung.") : cb("autoUpdate", host.writeSelf ? "Neue Versionen von selbst laden und einspielen (von GitHub, mit Prüfsumme)" : "Neue Versionen melden (Vencord: zum Aktualisieren VENCORD_INSTALLIEREN.bat erneut ausführen)"),
        ...(host.noSelfUpdate ? [] : [h("button", { onclick: () => autoUpdate(true) }, "Jetzt nach Updates suchen")]),
        note(`Plugin-Version ${PLUGIN_VERSION} · ${host.client} · ${T(engine.mode === "worker" ? "rechnet in einem eigenen Thread (Discord bleibt flüssig)" : "rechnet im Hauptthread – S3 nur auf Klick")}`),
        ...nur([h("h3", {}, "Erweiterungen"), extBox, note("Textbausteine, Ersetzungen und Sprachen als JSON-Datei, gleich wie in der Tropfen-App. Erweiterungen enthalten keinen Programmcode.")], exts.length),
        h("h3", {}, "Tropfen für deine Geräte"), note("Windows, macOS, Linux, Android, Browser: Alle Downloads stehen nach System sortiert in der Web-App unter „Einstellungen“."),
        h("a", { href: WEB + "#einstellungen", target: "_blank", rel: "noopener noreferrer" }, "Web-App öffnen"),
        note("Discord erlaubt veränderte Programme (BetterDiscord, Vencord) offiziell nicht."));
    }

    function viewHilfe() { root.append(hilfeView(h, T.lang || "de", view.kapitel)); }                     // (3.9.2) dieselbe Hilfe wie in der App

    const ALLE_REITER = [...(cid ? [["main", "Dieser Kanal"]] : []), ["text", "Nachricht"], ["file", "Dateien"], ["laufwerke", "Laufwerke"], ["ton", "Ton"], ["bunde", "Schlüssel"], ["sync", "Geräte-Sync"], ["search", "Suchen"], ["einstellungen", "Einstellungen"], ["hilfe", "Hilfe"]];
    const GEHOERT = { neu: "bunde", edit: "bunde", paste: "bunde", qr: "bunde", schutz: "bunde", teilen: "bunde", suchen: "bunde", zusammen: "bunde", signatur: "bunde", koppeln: "sync" };
    const reiter = () => { const hier = GEHOERT[view.name] || view.name; return ALLE_REITER.filter(([k]) => nur(true, k === hier || !["ton", "sync", "search"].includes(k))); };
    const SEITEN = { main: viewMain, text: viewText, file: viewFile, laufwerke: viewLaufwerke, ton: viewTon, bunde: viewBunde, sync: viewSync, search: viewSearch, einstellungen: viewEinstellungen, hilfe: viewHilfe,
      neu: viewNeu, edit: () => viewEdit(view.k), paste: viewPaste, qr: () => viewQR(view.k), schutz: viewSchutz, teilen: () => viewTeilen(view.k), suchen: () => viewSuchen(view.k), zusammen: viewZusammen, signatur: () => viewSignatur(view.erg), koppeln: () => viewKoppeln(view) };
    function draw() {
      if (!SEITEN[view.name] || view.name === "main" && !cid) view = { name: "bunde" };
      const hier = GEHOERT[view.name] || view.name; status.textContent = ""; status.className = "";
      root.replaceChildren(h("div", { class: "trpf-kopf" }, h("h2", {}, roh("Tropfen" + (cid ? " – " + chanName(cid) : ""))), tresor.zustand === "offen" ? h("button", { class: "trpf-sperren", title: "Schlüsselbunde schließen, Entschlüsseltes verbergen", onclick: () => sperren() }, "Sperren") : null,
        close ? h("button", { class: "trpf-zu", title: "Schließen", "aria-label": "Schließen", onclick: close }, "×") : null),
        h("div", { class: "trpf-reiter", role: "tablist" }, reiter().map(([k, t]) => h("button", { class: hier === k ? "an" : "", role: "tab", "aria-selected": String(hier === k), onclick: () => go({ name: k }) }, t))));
      if (hint) root.append(h("div", { class: "trpf-warn" }, hint));
      SEITEN[view.name]();
      root.append(view.name === "hilfe" ? "" : ansicht.zeile(), zustandZeile()); zustandNeu = () => { const z = root.querySelector(":scope > .trpf-zustand"); if (z) z.replaceWith(zustandZeile()); };
    }
    tastenHoeren(root, { sperren: () => sperren(), seite: i => { const l = reiter(); if (!l[i]) return false; go({ name: l[i][0] }); return true; } });
    draw();
    return root;
  }
  const live = createLiveUI({ h, t: s => T(s), get tr() { return T; }, toast, download, allKeyrings, krById, chanKr, curCid, addKeyring, getSettings: () => settings, host, stage: () => stageFor(),
    saveSettings: () => saveSettings(), get keyrings() { return keyrings; } });
  /** Rückfrage: true = der Knopf „ja“ wurde gedrückt */
  function fragen(titel, saetze, ja) {
    return new Promise(res => {
      let antwort = false;
      const bg = modal(h("div", {}, h("h3", {}, titel), ...saetze.filter(Boolean).map(s => h("div", { class: "trpf-note" }, s)),
        h("div", { class: "trpf-row" }, h("button", { class: "pri", onclick: () => { antwort = true; bg.close(); } }, ja), h("button", { onclick: () => bg.close() }, "Abbrechen"))), () => res(antwort));
    });
  }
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
    let kr; try { kr = needKr(cid); } catch (e) { if (e.kind === "zu") offen().catch(() => {}); return toast(e.message, true, 8000); }
    toast(`${file.name}: verschlüssele …`, false, 60000);
    try {
      const enc = await mitAbbruch(engine.call("encryptFile", file, file.name, kr, { zusatz: zusatz(), unterschrift: ich(), angaben: angabenFuer(cid) }), `${file.name}: verschlüssele …`);
      protokoll.eintragen("ver", file.name, { bund: kr.name }); const img = cov ? await Stego.imageFromFile(await dateiLesen(cov), cov.type) : null;
      const png = await mitAbbruch(engine.call("stegoEmbed", img, enc), "Verstecke im Bild …");
      const name = cov ? cov.name.replace(/\.[^.]+$/, "") + ".png" : "bild.png";
      toastEl && toastEl.remove();
      document.querySelectorAll(".trpf-bg").forEach(b => b.close ? b.close() : b.remove());
      const out = new File([png], name, { type: "image/png" });
      if (!(await host.upload([out], cid))) { download(png, name, "image/png"); toast("Hochladen ging nicht automatisch – das Bild wurde gespeichert, bitte in den Chat ziehen.", true, 7000); }
      else toast(`${name} liegt im Chat bereit – mit Enter senden. Empfänger: „Versteck prüfen“ unter dem Bild.`, false, 7000);
    } catch (e) { toast(e.message, true, 8000); }
  }
  /** Größte Datei, die man in diesem Kanal hochladen darf (Konto oder Server, das größere) */
  function grenzeHier(cid) {
    let premium = 0, boost = 0;
    try { premium = host.userStore()?.getCurrentUser?.()?.premiumType || 0; } catch {}
    try { boost = (host.boost && host.boost(cid)) || 0; } catch {}
    return discordGrenze(premium, boost);
  }
  /** (3.9.7) Größer als erlaubt: in Teilen – je Nachricht höchstens zehn, danach auf Klick die nächsten */
  async function inTeilenSenden(enc, datei, cid, grenze) {
    const teile = await engine.call("teilen", enc, grenze), worte = T.lang === "de" ? ["teil", "von"] : ["part", "of"], m = teile.length;
    const dateien = teile.map((t, i) => new File([t], teilDatei(datei + ".trpf", i + 1, m, worte), { type: "application/octet-stream" }));
    const box = shield(h("div", { class: "trpf-toast", style: "pointer-events:auto" })); let ab = 0;
    const weiter = async () => {
      const jetzt = dateien.slice(ab, ab + 10); box.remove();
      if (!(await host.upload(jetzt, cid))) { for (const d of jetzt) download(new Uint8Array(await d.arrayBuffer()), d.name); toast("Hochladen ging nicht automatisch – die Teile wurden gespeichert, bitte in den Chat ziehen.", true, 8000); }
      ab += jetzt.length;
      const satz = fill("{0} ist in {1} Teile aufgeteilt ({2} je Datei sind hier erlaubt). Im Chat liegen bereit: Teil {3} bis {4}. Sende sie mit Enter.", datei, m, fmtSize(grenze), ab - jetzt.length + 1, ab);
      if (ab >= m) return toast(satz, false, 12000);
      box.replaceChildren(document.createTextNode(satz + " "), h("button", { onclick: weiter }, "Gesendet – nächste Teile"), h("button", { onclick: () => box.remove() }, "Abbrechen")); document.body.append(box);
    };
    await weiter();
  }
  async function sendFile(cid, kr) {
    const [file] = await pickFiles("*/*");
    if (!file) return;
    if (!kr) { try { kr = needKr(cid); } catch (e) { if (e.kind === "zu") offen().catch(() => {}); return toast(e.message, true, 8000); } }
    toast(`${file.name}: verschlüssele …`, false, 60000);
    try {
      const enc = await mitAbbruch(engine.call("encryptFile", file, file.name, kr, { zusatz: zusatz(), unterschrift: ich(), angaben: angabenFuer(cid) }), `${file.name}: verschlüssele …`);
      toastEl && toastEl.remove();
      document.querySelectorAll(".trpf-bg").forEach(b => b.close ? b.close() : b.remove());
      protokoll.eintragen("ver", file.name, { bund: kr.name }); const grenze = grenzeHier(cid); if (laenge(enc) > grenze) return await inTeilenSenden(enc, file.name, cid, grenze);
      const out = new File([enc], file.name + ".trpf", { type: "application/octet-stream" });
      if (!(await host.upload([out], cid))) { download(enc, out.name); toast("Hochladen ging nicht automatisch – die .trpf-Datei wurde gespeichert, bitte in den Chat ziehen.", true, 7000); }
      else toast(`${out.name} liegt im Chat bereit – mit Enter senden.`);
    } catch (e) { toast("Datei: " + e.message, true, 7000); }
  }

  // (3.9.4) Immer aktuell: neueste Plugin-Version aus dem GitHub-Release laden, Prüfsumme prüfen, Datei ersetzen
  // (BetterDiscord lädt das Plugin dann von selbst neu). Vencord kann sich nicht selbst ersetzen – dort nur ein Hinweis.
  let updTimer = 0, updBusy = false;
  async function autoUpdate(manual) {
    clearTimeout(updTimer);
    if (alive) updTimer = setTimeout(() => autoUpdate(false), UPD.INTERVAL);
    if (host.noSelfUpdate) { if (manual) toast("Tropfen auf discord.com aktualisiert sich mit der Browser-Erweiterung (Erweiterung → Einstellungen)."); return; }
    if ((!manual && (settings.autoUpdate === false || lw.ungesichert() || lw.arbeitet)) || updBusy || !host.http) return;      // danach startet das Plugin neu
    updBusy = true;
    try {
      const rel = await UPD.latestRelease((m, u, hd) => host.http(m, u, hd));
      const bytes = await UPD.fetchVerified((m, u, hd) => host.http(m, u, hd), rel, "Tropfen.plugin.js");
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
      styleEl = h("style", { id: "tropfen-css" }, CSS + LIVE_CSS + HILFE_CSS + SICHER_CSS + KORB_CSS + SIG_CSS + ANGABEN_CSS + FORT_CSS + LW_CSS); document.head.append(styleEl);
      await engine.start(host.makeWorker);
      await geheimLaden();                                       // (3.9.7) Schlüsselbunde – braucht das Rechenwerk, wenn sie verschlüsselt liegen
      fassungEintrag(protokoll, settings, PLUGIN_VERSION, saveSettings);
      sendOk = patchSending();
      // (3.9.6) Discord im Browser: Schlüsselbunde teilt sich das Plugin mit dem Erweiterungs-Panel – Änderungen dort gleich übernehmen
      if (host.watch) host.watch(async k => {
        if (!alive) return;
        if (k === "alles_zu") return sperren("Du hast alles gesperrt.");                          // Alt + Umschalt + L in der Erweiterung
        if (k === "tresor_sitzung" && !(await host.sitzung.laden())) { await lw.sperren(); await mitSperren(tresor, host.sitzung); }      // im anderen Fenster „Jetzt sperren“
        if (["keyrings", "tresor", "tresor_sitzung"].includes(k)) await geheimLaden(k === "keyrings");
        else if (k === "unterschriften") { await sig.laden(); cache.clear(); scanSoon(); }
      });
      ablage = ablageUhr({ sekunden: () => settings.ablage, lesen: ablageLesen }); ablageBenutzen(ablage);
      tasteEnde = sperrTaste(() => { if (tresor.zustand === "offen" || lw.offen) sperren("Du hast alles gesperrt."); else return false; });      // Alt + L überall in Discord
      uhrEnde = sperrUhr({ nach: () => settings.sperrenNach, offen: () => tresor.zustand === "offen" || lw.offen, beschaeftigt: () => live.running || lw.arbeitet, sperren: () => sperren("Es kam längere Zeit keine Eingabe.") });
      if (gesperrt()) setTimeout(() => { if (alive && gesperrt()) offen().catch(() => {}); }, 1200);
      if (!sendOk) toast("Tropfen: Senden ließ sich nicht einbinden (Discord-Update?) – Entschlüsseln geht trotzdem.", true, 8000);
      observer = new MutationObserver(scanSoon);
      observer.observe(document.body, { childList: true, subtree: true });
      scan(); aufraeumen();
      setTimeout(() => idxLoad(), 2500);
      if (syncReady()) setTimeout(() => runSync(true).catch(() => {}), 4000);
      if (settings.notice !== 1) setTimeout(() => showNotice(), 1500);
      updTimer = setTimeout(() => autoUpdate(false), 30000);           // (3.9.4) immer aktuell: nach 30 s, dann alle 6 h
    },
    stop() {
      alive = false; clearTimeout(syncTimer); clearTimeout(updTimer);
      if (uhrEnde) { uhrEnde(); uhrEnde = null; } if (tasteEnde) { tasteEnde(); tasteEnde = null; } if (ablage) { ablage.ende(); ablage = null; ablageBenutzen(null); }
      if (idxDirty.size) idxSave().catch(() => {});
      try { live.stop(); } catch {}
      lw.ende();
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

const fmtSize = n => groesse(T, n);

/** Methode ersetzen (für Vencord / ohne Patcher). Rückgabe: Rückgängig-Funktion, oder Fehler wenn nicht möglich. */
export { nativOrdner } from "./syncordner.js";                // für vencord/tropfen/index.ts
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
export async function uploadVia(uploadHandler, channelStore, files, cid) {
  try {
    if (uploadHandler && typeof uploadHandler.promptToUpload === "function" && channelStore) {
      const ch = channelStore.getChannel(cid);
      if (ch) { uploadHandler.promptToUpload(files, ch, 0); return true; }
    }
  } catch (e) { console.warn("[Tropfen] promptToUpload", e); }
  try {
    const box = document.querySelector('form [role="textbox"]');
    if (!box) return false;
    const dt = new DataTransfer(); for (const f of files) dt.items.add(f);
    box.focus();
    box.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true }));
    return true;
  } catch { return false; }
}
