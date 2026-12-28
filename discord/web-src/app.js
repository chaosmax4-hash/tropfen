// Tropfen Web (PWA) und Browser-Erweiterung: Nachrichten und Dateien ver-/entschlüsseln, Schlüsselbunde, Geräte-Sync, Live-Funk –
// gleiche Formate, Seiten und Texte wie die Tropfen-App und das Discord-Plugin. Läuft komplett im Browser (offline-fähig).
import { Engine } from "../src/engine.js";
import { FP_VERSION, langHinweis, DEFAULT_KEYS, zusatzSatz } from "../src/core.js";
import { syncOnce } from "../src/syncnet.js";
import { suchView } from "../src/suchen.js";
import * as ORDNER from "../src/syncordner.js";
import { FLUECHTIG, fach, umschalten } from "./speicher.js";
import { beideSatz } from "../src/sync.js";
import { groesse, pick as pickLang, languages, validLang, translateDom, zahl } from "../src/i18n.js";
import "../src/lang/index.js";
import * as Stego from "../src/stego.js";
import { STANDARD as FEHLERSCHUTZ, WAHL as SCHUTZ_WAHL } from "../src/fehlerschutz.js";
import { estimateBits, strengthText } from "../src/staerke.js";
import { qrShow, qrTake, looksLike as looksLikeQR } from "../src/qrui.js";
import * as KOPPELN from "../src/koppeln.js";
import * as EXT from "../src/erweiterungen.js";
import { createLiveUI, LIVE_CSS } from "../src/liveui.js";
import { hilfeView, HILFE_CSS, kapitelZu } from "../src/hilfeui.js";
import { tastenHoeren } from "../src/tasten.js";
import { ablegen, fehlerSatz, GROESSEN, gruppen } from "../src/teile.js";
import { alsBytes, anfang, laenge } from "../src/quelle.js";
import { gleichInSich, seitWann, sicherheitView, SICHER_CSS } from "../src/sicherheit.js";
import { ausWahl } from "../src/angaben.js";
import { FORT_CSS, fortschrittZeile } from "../src/fortschritt.js";
import { ANGABEN_CSS, dateiFelder, giltSatz, gueltigFeld, notizZeile, offenSatz } from "../src/angabenui.js";
import { einmalSpeicher } from "../src/einmal.js";
import { Fassungen, fassungenView, gleicherInhalt, korbView, KORB_CSS, Papierkorb, unterschied } from "../src/papierkorb.js";
import { SIG_CSS, Signaturen, signaturView, sigZeile } from "../src/signaturen.js";
import { bundInfo, bundListe } from "../src/bundliste.js";
import { kartenWerk } from "../src/notfallkarte.js";
import { DOWNLOAD_CSS, downloadsView } from "../src/downloads.js";
import { teilenView, zusammenView } from "../src/aufteilen.js";
import * as UPD from "../src/selfupdate.js";
import { Tresor, TresorZu } from "../src/tresor.js";
import { tresorUI } from "../src/tresorui.js";
import { genSecret, merkNeu, neueSchluessel, FELDER } from "../src/wuerfeln.js";
import { ordnerWaehlen, einsammeln, auspacken, ordnerAnsicht } from "../src/ordner.js";
import { dateiLesen as inhalt, ablageBenutzen, kopieren, kopiertSatz, mimeOf, vorschau } from "../src/helfer.js";
import { ablageLesen, ablageUhr, schutzView, SCHUTZ_STANDARD, sperrUhr, TASTE_ERWEITERUNG } from "../src/wache.js";
import { ansichtWerk } from "../src/ansicht.js";
import { fassungEintrag, mitSperren, Protokoll, protokollView, syncEintrag, verlaufView } from "../src/protokoll.js";
import { tonSeite } from "../src/tonui.js";
import { passkey } from "../src/passkey.js";
import { laufwerkWerk, LW_CSS } from "../src/lwui.js";
import { aufraeumen } from "../src/senke.js";

// (38) Sprache: T übersetzt Anzeige-Texte (Deutsch = unverändert); Nutzertexte als Textknoten übergeben
let T = s => s;
// Meldung aus Vorlage + Werten: Vorlage übersetzt, Werte (Namen, Zahlen) nie – wie im Plugin
const fill = (tpl, ...v) => v.reduce((s, x, i) => s.split(`{${i}}`).join(String(x)), T(tpl));
const TRP = new Set(["title", "placeholder", "aria-label"]);
function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (let [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (TRP.has(k) && typeof v === "string") v = T(v);
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (k === "class") e.className = v; else if (k in e && k !== "list") e[k] = v; else e.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c != null && c !== false) e.append(c instanceof Node ? c : typeof c === "string" ? T(c) : String(c));
  return e;
}
const roh = s => document.createTextNode(String(s));                 // Namen und Dateinamen: nie übersetzen
/** Was der Hintergrund-Teil (sw.js) beim „Teilen“ bekommen hat: {text, url, dateien} – einmal abgeholt, ist es dort weg */
const geteiltes = () => new Promise(res => {
  const sw = navigator.serviceWorker && navigator.serviceWorker.controller; if (!sw) return res({});
  const k = new MessageChannel(); k.port1.onmessage = e => res(e.data || {}); sw.postMessage("geteilt", [k.port2]); setTimeout(() => res({}), 3000);
});
/** (62c) Ergebnis aus dem Fenster auf Desktop/Ordner ziehen (Chromium/Electron: DownloadURL) */
function dragOut(el, name, type, data) {
  el.draggable = true; el.title = T("Klicken zum Speichern – oder auf den Desktop/in einen Ordner ziehen");
  el.addEventListener("dragstart", e => {
    const url = URL.createObjectURL(new Blob([data], { type: type || "application/octet-stream" }));
    e.dataTransfer.setData("DownloadURL", `${type || "application/octet-stream"}:${name.replace(/:/g, "_")}:${url}`);
    e.dataTransfer.effectAllowed = "copy"; setTimeout(() => URL.revokeObjectURL(url), 120000);
  });
  return el;
}
const STD = { id: "std", name: "Standard (öffentlich bekannt)", ...DEFAULT_KEYS, kalender: null };
const STUFEN = { 3: "S1 + S2 + S3 – höchste Sicherheit", 2: "S1 + S2 – schnell und stark", 1: "S1 – nur Tarnung" };
const fold = s => (s || "").normalize("NFKC").toLocaleLowerCase();
const store = {
  get(k, d) { try { const v = fach.getItem("tropfen." + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { fach.setItem("tropfen." + k, JSON.stringify(v)); } catch {} },
};
const http = async (method, url, headers = {}, body) => {
  const r = await fetch(url, { method, headers, body, cache: "no-store" });
  const hd = {}; r.headers.forEach((v, k) => { hd[k.toLowerCase()] = v; });
  return { status: r.status, headers: hd, body: new Uint8Array(await r.arrayBuffer()) };
};
function download(bytes, name, type = "application/octet-stream") {
  const url = URL.createObjectURL(new Blob([bytes], { type })); const a = h("a", { href: url, download: name }); document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}
const pick = (accept, multiple = false) => new Promise(res => { const i = h("input", { type: "file", accept, multiple, style: "display:none", onchange: () => { res([...i.files]); i.remove(); }, oncancel: () => { res([]); i.remove(); } }); document.body.append(i); i.click(); });
const fmtSize = n => groesse(T, n);

/** Farben und Schriftgröße (style.css: data-modus, --skala) */
function aussehen(s) {
  const m = s.kontrast ? "kontrast" : s.modus === "dunkel" || s.modus === "hell" ? s.modus : matchMedia("(prefers-color-scheme: dark)").matches ? "dunkel" : "hell";
  document.documentElement.dataset.modus = m; document.documentElement.style.setProperty("--skala", String(s.skala || 1));
}

export async function startApp(root, opts = {}) {
  let settings = store.get("settings", { stage: 3 }); aussehen(settings);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => aussehen(settings));
  const engine = new Engine(); await engine.start();
  let keyrings = [], cfg = {}, ladeFehler = "", spaeter = false;
  // (3.9.7) Schlüsselbunde und Sync-Einstellungen auf Wunsch verschlüsselt (tresor.js). Web-App: Speicher dieser Seite; die
  // Erweiterung bringt ihre gemeinsame Ablage mit (ext-src/ablage.js)
  const ablage = opts.ablage || { laden: async k => store.get(k, null), speichern: async (k, v) => { fach.setItem("tropfen." + k, JSON.stringify(v)); },
    beobachten: f => addEventListener("storage", e => { if (!FLUECHTIG && /^tropfen\.(keyrings|tresor|unterschriften)$/.test(e.key || "")) f(e.key.slice(8)); }) };      // zweiter Tab
  const tresor = new Tresor({ engine, laden: ablage.laden, speichern: ablage.speichern, sitzung: ablage.sitzung, weitere: ablage.weitere, passkey: passkey() });
  const korb = new Papierkorb(tresor), fassungen = new Fassungen(ablage.laden, ablage.speichern);       // (3.9.7) papierkorb.js
  let verlauf = null; const protokoll = new Protokoll({ tresor, settings: () => settings, nachher: () => { if (verlauf && verlauf.isConnected) verlauf.neu(); } });      // (3.9.7) nur auf Wunsch
  // (3.9.7) Schutz beim Benutzen (wache.js): Zusatz-Schichten, Zwischenablage, von selbst sperren
  settings = { ...SCHUTZ_STANDARD, ...settings };
  const sig = new Signaturen({ tresor, engine, geaendert: () => syncSoon() }), wer = erg => (erg ? sigZeile({ h, T, fill, sig, erg, say }) : null);      // (3.9.7) signaturen.js
  /** Eigene Unterschrift für diesen Auftrag (geheimer Teil) oder null */
  const ich = () => (settings.unterschreiben === false ? null : sig.geheim);
  const zusatz = () => zusatzSatz(settings.zusatz), uhr = ablageUhr({ sekunden: () => settings.ablage, lesen: ablageLesen }); ablageBenutzen(uhr);
  /** Sperren: Schlüsselbunde zu, Text und Ergebnis weg, nur noch die Karte „entsperren“ */
  async function sperren(grund = "") {
    const war = lw.offen; await lw.sperren(); if (tresor.zustand !== "offen") { if (war) say("Laufwerk-Datei gesperrt."); return; }
    uhr.leeren(); opts.text = opts.ergebnis = ""; opts.sig = null; editK = null; spaeter = false; await tresor.sperren(grund || "von Hand"); await geheimLaden(); verdeckt = true; draw();
    say(T("Tropfen ist gesperrt") + (grund ? " – " + T(grund) : ""));
  }
  if (FLUECHTIG) addEventListener("beforeunload", e => { if (keyrings.length || opts.text) e.preventDefault(); });      // aus Versehen neu geladen: Der Browser fragt nach
  let verdeckt = false;
  sperrUhr({ nach: () => settings.sperrenNach, offen: () => tresor.zustand === "offen" || lw.offen, beschaeftigt: () => live.running || lw.arbeitet, sperren: () => sperren("Es kam längere Zeit keine Eingabe.") });
  const gesperrt = () => tresor.zustand === "zu", offen = async () => { if (gesperrt()) throw new TresorZu(); };
  async function geheimLaden() {
    let kr = [], sy = {}; ladeFehler = "";
    try {
      if (await tresor.start() === "zu") ladeFehler = tresor.fehler;
      else { kr = await tresor.lesen("keyrings", []); sy = await tresor.lesen("sync", {}); }
    } catch (e) { ladeFehler = e.message; }
    keyrings = kr; cfg = sy; await sig.laden();
  }
  await geheimLaden();
  const saveSettings = () => { store.set("settings", settings); if (opts.sperren) opts.sperren({ nach: settings.sperrenNach, bildschirm: !!settings.sperrenBildschirm, stufe: settings.stage || 3, zusatz: zusatz(), unterschreiben: settings.unterschreiben !== false, lang: settings.lang || "auto" }); };
  const geheim = (k, v) => tresor.schreiben(k, v).catch(e => { say(`Nicht gespeichert: ${T(e.message)}`, true); throw e; });
  const save = () => { saveSettings(); if (!gesperrt()) { geheim("keyrings", keyrings).catch(() => {}); geheim("sync", cfg).catch(() => {}); } };
  // (3.9.7, E4) Fingerabdruck = langsame Ableitung; ältere (schnelle) Werte nie zeigen, im Hintergrund neu rechnen
  const fpOf = k => k.id !== "std" && k.fpv === FP_VERSION ? k.fingerabdruck : "";
  let fpBusy = false;
  async function fpFill() {
    if (fpBusy) return; fpBusy = true;
    try {
      for (;;) {
        const k = keyrings.find(x => x.fpv !== FP_VERSION);
        if (!k) break;
        const p = engine.call("fingerprint", { s1_master: k.s1_master, s2_master: k.s2_master, s3_master: k.s3_master, s3_zusatzschluessel: k.s3_zusatzschluessel || "" });
        p.still = true; const fp = await p;                              // nebenbei: ohne Balken und „Abbrechen“
        if (keyrings.includes(k)) { k.fingerabdruck = fp; k.fpv = FP_VERSION; save(); if (tab === "bunde" && !editK) draw(); }
      }
    } catch { /* (nächster Start versucht es wieder) */ } finally { fpBusy = false; }
  }
  let customLangs = store.get("sprachen", {});
  // (118) Erweiterungen (gleiches Format wie App und Plugin)
  let extRaw = store.get("erweiterungen", []), exts = [];
  const loadExts = () => { exts = []; for (const o of extRaw) { try { const e = EXT.parse(o); exts.push(e); if (e.sprache) customLangs[String(e.sprache.sprache || e.id).toLowerCase().slice(0, 12)] = e.sprache; } catch {} } };
  loadExts();
  const applyLang = () => {
    T = pickLang(settings.lang || "auto", navigator.language, customLangs);
    document.documentElement.lang = T.lang === "de" ? "de" : T.lang;
    translateDom(document.body, T);                       // feste Texte der Seite (Kopf, Fuß, Erweiterungs-Panel)
    try { const tt = document.querySelector("title"); if (tt) tt.textContent = T(tt.textContent); } catch {}
  };
  applyLang();
  const all = () => [STD, ...keyrings], byId = id => all().find(k => k.id === id);
  const status = h("div", { class: "msg", role: "status" }), say = (t, bad) => {
    status.className = "msg " + (bad ? "bad" : "ok"); status.textContent = T(t);
    if (bad && tab !== "hilfe") status.append(" ", h("button", { class: "hilfe-dazu", onclick: () => { kapitel = kapitelZu(t, tab); zeige("hilfe"); } }, "Hilfe dazu"));
  };
  let kapitel = 0;
  // (3.9.7, Grok C-23) rechnet etwas länger als eine Sekunde: Knopf „Abbrechen“ unter der Statuszeile (wie in der PC-App)
  const abbrKnopf = h("button", { class: "bad", hidden: true }, "Abbrechen"); let abbrT = 0;
  const lauf = fortschrittZeile(h, fill, fmtSize, () => engine); let laufAn = false; lauf.el.append(abbrKnopf);
  engine.onFort = (f, menge) => { lauf.melde(f, menge); lauf.el.hidden = !laufAn; };
  engine.onLauf = p => {
    clearTimeout(abbrT); abbrKnopf.hidden = true; laufAn = false; lauf.start();
    if (p && !p.still && engine.mode === "worker") { abbrKnopf.onclick = () => p.abbrechen(); abbrT = setTimeout(() => { laufAn = true; abbrKnopf.hidden = lauf.el.hidden = false; }, engine.halt ? 0 : 1000); }
  };
  const name = k => (k === STD ? T(STD.name) : k.name);
  const gewaehlt = () => byId(settings.kr) || keyrings[0] || STD;          // gemerkte Wahl; ohne eigenen Schlüsselbund: Standard
  const stufe = () => settings.stage || 3;
  /** „Schlüsselbund … Schutz …“ mit Warnung – auf den Seiten Nachricht und Dateien (dieselbe Wahl). kr(): der Schlüsselbund, der im Feld
   *  steht – gesperrt oder inzwischen gelöscht → Fehler, nie still ein anderer. */
  function wahl(dateien = false, dazu = null) {
    const warn = h("div", { class: "warnung" }), zu = gesperrt() && settings.kr !== "std";
    const sel = h("select", { class: "w-kr", onchange: () => { settings.kr = sel.value; saveSettings(); zeig(); zustandZeigen(); } }, zu ? h("option", { value: "" }, "gesperrt – erst entsperren") : null,
      all().map(k => h("option", { value: k.id, selected: !zu && k === gewaehlt() }, roh(fpOf(k) ? `${k.name} · ${fpOf(k)}` : name(k)))));
    const st = h("select", { class: "w-stufe", onchange: () => { settings.stage = +st.value; saveSettings(); zeig(); zustandZeigen(); } },
      [3, 2, 1].map(s => h("option", { value: s, selected: stufe() === s }, STUFEN[s])));
    const zeig = () => {
      const w = sel.value === "std" ? "Achtung: Das sind die Standard-Schlüssel – jeder mit Tropfen kann mitlesen. Lege auf der Seite „Schlüssel“ einen eigenen an."
        : !dateien && stufe() === 1 ? "Achtung: Stufe S1 ist nur Tarnung, keine echte Verschlüsselung." : "";
      warn.textContent = T(w); warn.hidden = !w;
    };
    zeig();
    return { el: h("div", {}, h("div", { class: "row" }, h("label", {}, "Schlüsselbund:", " ", sel), nur(h("label", {}, "Schutz:", " ", dateien ? h("span", {}, "S1 + S2 + S3 – bei Dateien immer") : st), dateien || stufe() !== 3), dazu), warn),
      kr() {
        if (!sel.value) throw new TresorZu();
        const k = byId(sel.value); if (!k) throw new Error("Dieser Schlüsselbund ist nicht mehr da – bitte einen anderen wählen.");
        return k;
      } };
  }
  /** Entschlüsseln: zuerst der gewählte Schlüsselbund, dann alle anderen – man muss nie suchen, welcher passt */
  const reihe = () => { const g = gewaehlt(); return [g, ...keyrings.filter(k => k !== g), ...(g === STD ? [] : [STD])]; };
  const einmal = einmalSpeicher({ laden: () => ablage.laden("einmal"), speichern: v => ablage.speichern("einmal", v) });      // (3.9.7) schon geöffnete Einmal-Nachrichten
  async function probieren(op, ...args) {
    let last = null; const alle = reihe(), t = alle.length > 1 && ["decode", "decryptFile"].includes(op) ? await engine.call("merk", op === "decode" ? "text" : "datei", args[0], alle).catch(() => -1) : -1;      // (3.9.7) steht darin, welcher es ist
    for (const kr of t >= 0 ? [alle[t]] : alle) {
      try { return { ...await einmal.oeffnen(await engine.call(op, args[0], kr, ...args.slice(1))), kr: name(kr) }; } catch (e) { last = e; if (e.kind !== "auth" && e.kind !== undefined) break; }
    }
    throw last && last.kind !== "auth" ? last : new Error("Kein Schlüsselbund passt.");
  }
  // (Grok C-30) Prüfsumme/Prüfwert passen nicht: nur nach ausdrücklichem OK übernehmen
  const trotzdem = (n, warn) => confirm(`„${n}“: ${T(warn)}\n\n${T("Mit veränderten Schlüsseln wären neue Nachrichten für die Gegenstelle unlesbar – nur übernehmen, wenn du weißt, warum die Datei anders ist.")}\n\n${T("Trotzdem übernehmen?")}`);
  async function addKeyring(k, replaceId) {
    await offen();                                         // gesperrt: Meldung statt still verlieren
    k = { name: (k.name || "").trim().slice(0, 60), s1_master: k.s1_master, s2_master: k.s2_master, s3_master: k.s3_master, s3_zusatzschluessel: k.s3_zusatzschluessel || "", kalender: k.kalender || null, merk: k.merk };
    if (!k.name) throw new Error("Bitte einen Namen angeben.");
    const alt = keyrings.find(x => gleicherInhalt(x, k)); k.merk = k.merk || alt && alt.merk || merkNeu(); k.seit = alt && seitWann(alt) || Date.now();
    k.fingerabdruck = await engine.call("fingerprint", k); k.fpv = FP_VERSION;     // (3.9.7, E4) langsam, im Worker
    const same = keyrings.find(x => x.id !== replaceId && fold(x.name) === fold(k.name));
    k.id = same ? same.id : replaceId || "k" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    await korb.hinein(keyrings.filter(x => (x.id === k.id || x.id === replaceId) && !gleicherInhalt(x, k)).map(kr => ({ grund: "ersetzt", kr })));
    await krSetzen(keyrings.filter(x => x.id !== k.id && x.id !== replaceId).concat(k)); protokoll.eintragen("bund_neu", k.name); syncSoon(); return k;
  }
  /** Neue Liste der Schlüsselbunde ablegen */
  async function krSetzen(list) { keyrings = list.slice().sort((a, b) => fold(a.name).localeCompare(fold(b.name))); const p = geheim("keyrings", keyrings); fpFill(); await p; }
  /** Ergebnis eines Abgleichs übernehmen – was dabei verschwindet oder ersetzt wird, kommt zuerst in den Papierkorb */
  async function abgleichUebernehmen(r) {
    await korb.hinein([...unterschied(keyrings, r.keyrings), ...(r.weg || []).map(kr => ({ grund: "sync-ersetzt", kr }))]); cfg.dev = r.dev;
    if (r.sig && JSON.stringify(r.sig) !== JSON.stringify(sig.d)) await sig.setzen(r.sig, false);
    await krSetzen(r.keyrings); save();
  }
  /** Schlüsselbunde aus einer älteren Fassung des Sync-Tresors übernehmen */
  async function uebernehmen({ fehlt, anders }) {
    const ids = new Set(anders.map(k => k.id));
    await korb.hinein(keyrings.filter(k => ids.has(k.id)).map(kr => ({ grund: "ersetzt", kr })));
    await krSetzen(keyrings.filter(k => !ids.has(k.id)).concat(anders, fehlt)); syncSoon();
  }
  let syncT = 0;
  const ordner = ORDNER.browserOrdner(FLUECHTIG), syncReady = () => cfg.auto && cfg.pw && (["gist", "repo", "server"].includes(cfg.art) || cfg.art === "ordner" && cfg.ordner && ordner);
  const stillSync = () => { if (syncReady()) runSync(true).catch(e => { if (e.kind === "erlaubnis") say(e.message); }); };      // Fehler sieht man bei „Jetzt abgleichen“
  function syncSoon() { if (syncReady()) { clearTimeout(syncT); syncT = setTimeout(stillSync, 2500); } }
  /** klick: Es war ein Klick, der Browser darf um Erlaubnis für den Ordner bitten */
  async function runSync(silent, pw = cfg.pw, klick = false) {
    if (cfg.art === "ordner" && !ordner) throw new Error(ORDNER.KEIN_ORDNER);
    let r; const beide = [], weg = [], zugriff = cfg.art === "ordner" ? await ordner.zugriff(cfg, klick) : null;
    for (let i = 0; i < 4; i++) {                          // hat sich hier inzwischen etwas geändert: noch einmal mit der neuen Liste, nichts geht verloren
      const stand = keyrings, unter = sig.d; r = await syncOnce({ http, engine, cfg, keyrings, dev: cfg.dev, pw, merken: b => fassungen.merken(b), sig: sig.fuerSync, ordner: zugriff });
      beide.push(...r.stats.beide); weg.push(...r.weg); r.stats.beide = [...new Set(beide)]; r.weg = weg.slice();
      if (r.gist_id) cfg.gist_id = r.gist_id;
      if (keyrings === stand && sig.d === unter) break;
    }
    if (zugriff) ordner.nurDiesen(cfg).catch(() => {});
    await abgleichUebernehmen(r); syncEintrag(protokoll, r.stats); cfg.letzter = new Date().toLocaleString(document.documentElement.lang || "de", { dateStyle: "short", timeStyle: "short" }); save();
    if (!silent) draw();
    return r;
  }
  const syncMsg = st => fill("Abgeglichen: {0} neu, {1} geändert, {2} gelöscht – {3} Schlüsselbunde auf allen Geräten.", st.neu, st.geaendert, st.geloescht, st.eintraege) + beideSatz(st.beide, fill);
  /** (3.9.7) Koppel-QR eines anderen Geräts: Einstellungen übernehmen und gleich abgleichen */
  async function koppeln(p) {
    if (p.ziele.art === "ordner" && !ordner) throw new Error(ORDNER.KEIN_ORDNER);
    if (!confirm(T("Dieses Gerät mit dem Geräte-Sync verbinden?") + "\n\n" + T("Ablageort:") + " " + T(KOPPELN.NAMEN[p.ziele.art])
      + (p.auto ? "\n" + T("Danach gleicht Tropfen beim Start und nach jeder Änderung von selbst ab.") : "")
      + (cfg.pw && cfg.art ? "\n\n" + T("Der bisherige Geräte-Sync auf diesem Gerät wird dadurch ersetzt. Deine Schlüsselbunde bleiben.") : ""))) return null;
    cfg = { dev: cfg.dev, ...p.ziele, pw: p.pw, auto: p.auto }; save();
    if (p.ziele.art === "ordner") return { ordner: true };
    say("Gleiche ab …");
    return (await runSync(true)).stats;
  }

  if (!opts.embedded) {                                  // (3.9) „Teilen → Tropfen“ (installierte Web-App, Android); (3.9.7) auch Dateien: sw.js hebt sie bis hier auf
    const q = new URLSearchParams(location.search), g = q.has("geteilt") ? await geteiltes() : {}, shared = [g.text || q.get("text"), g.url || q.get("url")].filter(Boolean).join("\n");
    if (shared || q.has("geteilt")) { opts.text = shared; opts.tab = "text"; history.replaceState(null, "", location.pathname + "#text"); }
    if (g.dateien && g.dateien.length) setTimeout(() => vonAussen(g.dateien.map(f => [f, null])));
  }
  // (34) Einmal-QR: Link aus der Handy-Kamera (#qr1=…) oder eingefügt
  let qrUsed = store.get("qr_benutzt", []), qrPending = "";
  if (!opts.embedded && looksLikeQR(location.href)) { qrPending = location.href; history.replaceState(null, "", location.pathname + "#bunde"); opts.tab = "bunde"; }
  function qrBox() {
    const inp = h("input", { type: "text", placeholder: "Einmal-QR-Link einfügen …", value: qrPending, autocomplete: "off" });
    const code = h("input", { type: "text", placeholder: "Code zum QR (12 Zeichen)", style: "display:none", autocomplete: "off" });
    const run = async () => {
      if (!inp.value.trim()) return;
      try {
        const r = await qrTake({ engine, used: qrUsed, saveUsed: l => store.set("qr_benutzt", l), addKeyring, offen, koppeln }, inp.value.trim(), code);
        if (r.needCode) return say("Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.", true);
        if ("gekoppelt" in r) { qrPending = ""; draw(); if (r.gekoppelt && r.gekoppelt.ordner) { zeige("sync"); say(KOPPELN.ORDNER_WAEHLEN); } else if (r.gekoppelt) say(fill("Gerät gekoppelt: {0} Schlüsselbunde sind jetzt auch hier.", r.gekoppelt.eintraege)); else say("Nicht gekoppelt. Für einen neuen Versuch lass dir auf dem anderen Gerät einen neuen QR-Code zeigen.", true); return; }
        let k = r.k;
        if (r.warn) {                                  // (Grok C-30) verändert/beschädigt: nur nach Bestätigung
          qrPending = "";
          if (!trotzdem(r.k.name, r.warn)) return say(fill("„{0}“ nicht übernommen.", r.k.name), true);
          k = await r.nehmen();
        }
        qrPending = ""; settings.kr = k.id; saveSettings(); draw(); say(fill("Schlüsselbund „{0}“ übernommen ({1}).", k.name, k.fingerabdruck));
      } catch (e) { say(e.message, true); }
    };
    const el = h("div", { class: "row" }, inp, code, h("button", { class: "pri", onclick: run }, "Übernehmen"),
      h("button", { onclick: async () => { try { const t = await karten.lesen(); if (t) { inp.value = t.trim(); await run(); } } catch (e) { say(e.message, true); } } }, "Aus Foto oder Scan…"));
    if (qrPending) setTimeout(run, 50);
    return el;
  }
  /** Dateien von außen: Doppelklick (installierte Web-App) oder „Teilen“ → [[Datei, Griff oder null], …] */
  async function vonAussen(l) {
    const tlw = l.find(([f]) => /\.tlw$/i.test(f.name)); if (tlw) { zeige("laufwerke"); await lw.auf(...tlw); return; }
    opts.dateien = l.map(([f]) => f); zeige("datei");
  }
  const ALT = { info: "einstellungen" };                  // alte Adressen (#info) gehen weiter
  let tab = opts.tab || location.hash.slice(1) || "text", editK = null; if (Object.hasOwn(ALT, tab)) tab = ALT[tab];
  const ansicht = ansichtWerk({ h, settings: () => settings, um: an => { settings.einfach = an; saveSettings(); draw(); say(an ? "Einfache Ansicht: nur Nachrichten, Dateien, Laufwerke und Schlüsselbunde." : "Alle Funktionen sind zu sehen."); } }), nur = ansicht.nur;      // (3.9.7) ansicht.js
  const TABS = [["text", "Nachricht"], ["datei", "Dateien"], ["laufwerke", "Laufwerke"], ["live", "Live-Funk"], ["ton", "Ton"], ["bunde", "Schlüssel"], ["sync", "Geräte-Sync"], ["einstellungen", "Einstellungen"], ["hilfe", "Hilfe"]];
  const tabs = () => TABS.filter(([k]) => nur(true, k === tab || !["live", "ton", "sync"].includes(k) || k === "live" && live.running));
  if (!TABS.some(([k]) => k === tab)) tab = "text";
  const zeige = k => { tab = k; editK = null; if (!opts.embedded) location.hash = k; draw(); };
  // (3.9.2) Live-Link (Ton) und Hilfe wie in App und Discord-Plugin – alle Plattformen haben alles
  if (!document.getElementById("trpf-css-live")) document.head.append(h("style", { id: "trpf-css-live" }, document.createTextNode(LIVE_CSS + HILFE_CSS + SICHER_CSS + KORB_CSS + SIG_CSS + ANGABEN_CSS + FORT_CSS + DOWNLOAD_CSS + LW_CSS)));
  const isExt = typeof chrome !== "undefined" && !!(chrome.runtime && chrome.runtime.id);
  const live = createLiveUI({ h, web: true, t: s => T(s), get tr() { return T; }, toast: (t, bad) => say(t, bad), download: (d, n) => download(d, n),
    allKeyrings: () => all(), krById: id => all().find(k => k.id === id), chanKr: () => null, curCid: () => "",
    addKeyring: k => addKeyring(k).then(r => { draw(); return r; }), getSettings: () => settings, saveSettings, stage: () => settings.stage || 3 });
  // (3.9.7) Laufwerk-Dateien (.tlw). Das kleine Fenster der Erweiterung schließt sich von selbst – darum dort nur der Weg in den eigenen Tab
  const lw = laufwerkWerk({ bremse: tresor.bremse, h, get T() { return T; }, fill, say: (t, bad) => say(t, bad), fmtSize, download, pick, note: t => note(t), karte: (...a) => karte(...a), karten: { lesen: () => karten.lesen(), drucken: k => karten.drucken(k) },
    bunde: () => (gesperrt() ? [] : [...keyrings].sort((a, b) => (b.id === settings.kr) - (a.id === settings.kr))), kopieren: async t => { const r = await kopieren(t, null, true); return r ? kopiertSatz(r, T, fill) : ""; },
    fremd: opts.embedded && isExt ? { text: "Laufwerk-Dateien brauchen einen eigenen Tab: Dieses kleine Fenster schließt sich, sobald du woanders klickst.", knopf: "In eigenem Tab öffnen", tun: () => { window.open(chrome.runtime.getURL("panel.html#laufwerke"), "_blank"); } } : null });
  aufraeumen();
  if (!opts.embedded && "launchQueue" in window) window.launchQueue.setConsumer(async p => { if (p.files && p.files.length) await vonAussen(await Promise.all(p.files.map(async g => [await g.getFile(), g]))); });      // Doppelklick auf .trpf und .tlw
  // (3.9.7) Erweiterung: Leiste „Auf dieser Website erlauben“ (ext-src/seiten.js) – unabhängig vom Rest neu gezeichnet
  const kopf = h("div", {}), kopfLaden = async () => { if (opts.leiste) { try { kopf.replaceChildren(await opts.leiste({ h, zeichnen: kopfLaden }) || ""); } catch (e) { console.warn("[Tropfen]", e); } } };
  let zuKnopf = null;
  // (3.9.7) Fußzeile wie in der App: womit gerade verschlüsselt wird, immer zu sehen
  const zustand = h("a", { class: "zustand", href: "#bunde", onclick: e => { e.preventDefault(); zeige("bunde"); } }), zustandZeigen = () => {
    zustand.textContent = (FLUECHTIG ? T("Fremdes Gerät: Nichts wird gespeichert.") + "  ·  " : "") + `${T("Schlüsselbund:")} ${gesperrt() && settings.kr !== "std" ? T("gesperrt") : name(gewaehlt())}  ·  ${T("Schutz:")} ${["S1", "S2", "S3"].slice(0, stufe()).join(" + ")}  ·  ${T("Schlüsselbunde auf diesem Gerät:")} ${T({ aus: "nicht geschützt", zu: "gesperrt", offen: "geschützt, gerade offen" }[tresor.zustand] || "nicht lesbar")}`;
  };
  const sucheBund = {};
  const karte = (titel, ...kids) => h("section", {}, titel ? h("h3", {}, titel) : null, ...kids), note = t => h("p", { class: "note" }, t);
  function draw() {
    root.replaceChildren(kopf,
      h("nav", {}, tresor.zustand === "offen" ? h("button", { class: "sperren", title: "Schlüsselbunde schließen, Entschlüsseltes verbergen", onclick: () => sperren() }, "Sperren") : null, tabs().map(([k, t]) => h("button", { class: tab === k ? "on" : "", "aria-current": tab === k ? "page" : null, onclick: () => zeige(k) }, t))),
      gesperrt() && !spaeter && !["bunde", "sync"].includes(tab) ? schutzKarte(() => { spaeter = true; verdeckt = false; draw(); }) : "", ...(verdeckt && gesperrt() && !["bunde", "sync"].includes(tab) ? [] : [seite()].flat()), tab === "hilfe" ? "" : ansicht.zeile(), h("div", { class: "fuss" }, status, lauf.el, zustand));
    zustandZeigen();
    // Fenster über einer Website: „Schließen“ gleich oben neben dem Namen, nicht erst am Ende
    if (opts.schliessen) { zuKnopf?.remove(); (document.querySelector("header") || root).append(zuKnopf = h("button", { class: "zu", onclick: opts.schliessen }, "Schließen")); }
  }
  tastenHoeren(window, { sperren: () => sperren(), seite: i => { const l = tabs(); if (!l[i]) return false; zeige(l[i][0]); return true; } });
  // (3.9.7) „Schützen…“: Schlüsselbunde auf diesem Gerät verschlüsseln, entsperren, Passwort … (gleiche Schritte wie in App und Plugin)
  const karten = kartenWerk({ tr: () => T, fill, engine, pick, download, direkt: true });      // (3.9.7) Notfallkarten drucken und einlesen
  const schutzUI = () => tresorUI({ h, T, tresor, download, karten, pick, klassen: { hinweis: "note", warnung: "warnung" },
    nachher: async () => { await geheimLaden(); fpFill(); zustandZeigen(); if (ladeFehler) say(ladeFehler, true); stillSync(); } });
  const schutzKarte = weg => karte("Gespeicherte Schlüsselbunde entsperren", schutzUI().entsperren(draw, weg));

  /** Entschlüsselte Datei: Vorschau und „Speichern“ – ein Ordner mit „Als ZIP speichern“ und „In einen Ordner auspacken…“ */
  function dateiAnsicht(r, satz, gleich = false) {
    const notiz = notizZeile(h, r.angaben, "note");
    if (r.ordner) { const a = ordnerAnsicht({ h, T, fill, download, fmtSize, satz }, auspacken(r), gleich); return r.unterschrift || notiz ? h("div", {}, wer(r.unterschrift), notiz, a) : a; }
    const typ = mimeOf(r.name), url = /^(image|video|audio)\//.test(typ) && !(typ === "image/svg+xml" && r.data.size) ? vorschau(r.data, typ) : "";
    return h("div", {}, h("p", {}, roh(satz + " "), dragOut(h("a", { href: URL.createObjectURL(new Blob([r.data])), download: r.name }, "Speichern"), r.name, typ, r.data)), wer(r.unterschrift), notiz, r.sha256 ? note(fill("SHA-256 des Originals: {0}", r.sha256)) : null,
      /^image\//.test(typ) ? h("img", { src: url, style: "max-width:100%" }) : /^video\//.test(typ) ? h("video", { src: url, controls: true, style: "max-width:100%" })
        : /^audio\//.test(typ) ? h("audio", { src: url, controls: true }) : /^text\//.test(typ) && r.data.length < 200000 ? h("pre", {}, roh(new TextDecoder().decode(r.data))) : "");
  }
  const ALLE_BUNDE = () => (keyrings.length ? note("Zum Entschlüsseln probiert Tropfen auch alle anderen Schlüsselbunde. Du musst nicht suchen, welcher passt.") : null);

  // ------------------------------------------------------------------------------------------------ Seiten
  const SEITEN = {
    // ---- Nachricht
    text() {
      const w = wahl(false, nur(h("label", {}, "Gültig:", " ", gueltigFeld(h, opts.gueltig, v => { opts.gueltig = v; })), (opts.gueltig || "immer") !== "immer")), inp = h("textarea", { rows: 6, value: opts.text || "" }), out = h("textarea", { rows: 6, readOnly: true, value: opts.ergebnis || "" });
      inp.addEventListener("input", () => { opts.text = inp.value; });
      const unter = h("div", {}), sigZeig = (erg, satz = "") => { opts.sig = [erg, satz]; unter.replaceChildren(erg ? wer(erg) : satz ? note(satz) : ""); };
      const zeig = t => { out.value = opts.ergebnis = t; sigZeig(null); };          // Text und Ergebnis bleiben beim Seitenwechsel stehen (nur im Speicher dieser Seite)
      if (opts.ergebnis && opts.sig) sigZeig(...opts.sig);
      const ein = h("div", {});
      const auf = async () => {
        say("Entschlüssele …"); zeig("");
        try {
          const r = await probieren("decode", inp.value, true), hw = []; zeig(EXT.afterDecrypt(exts, r.plain, hw)); opts.klar = true; sigZeig(r.unterschrift);
          say(fill("Entschlüsselt, alle Prüfungen in Ordnung (S{0}, Schlüsselbund „{1}“).", r.stage, r.kr) + offenSatz(r.angaben, { T, fill }, false) + hw.map(x => " – " + T(x)).join(""), hw.length > 0);
        } catch (e) { say(e.message, true); }
      };
      return karte("", opts.hinweis ? h("div", { class: opts.hinweis.startsWith("Achtung") ? "warnung" : "note" }, opts.hinweis) : null, w.el,
        h("label", {}, "Dein Text – oder ein Tropfen-Code, den du entschlüsseln willst:", inp), ein,
        h("div", { class: "row" },
          h("button", { class: "pri", "data-taste": "zu", onclick: async () => {
            say("Verschlüssele und prüfe …"); ein.replaceChildren(); zeig("");
            try {
              const kr = w.kr(), st = stufe(), hw = [], ang = ausWahl(opts.gueltig || "immer"); zeig(await engine.call("encode", EXT.beforeEncrypt(exts, inp.value, hw), kr, st, zusatz(), ich(), ang)); opts.klar = false;
              if (ich()) sigZeig(null, st >= 2 ? "Mit deiner Unterschrift." : "Ohne Unterschrift: Die gibt es erst ab S1 + S2.");
              const lang = langHinweis(inp.value.length, out.value.length);
              say(fill("Verschlüsselt (Stufe {0}) und zur Probe wieder entschlüsselt – alles in Ordnung.", st) + giltSatz(ang, { T, fill }) + (kr === STD ? " " + T("Achtung: Standard-Schlüssel sind öffentlich.") : "")
                + [...hw, ...lang].map(x => " – " + T(x)).join(""), kr === STD || hw.length > 0);
              if (opts.einsetzen) {                       // Fenster über einer Website: Schwaches nicht ungefragt in ihr Feld setzen
                const schwach = kr === STD ? "Die Standard-Schlüssel sind öffentlich – jeder mit Tropfen kann das lesen." : st === 1 ? "Stufe 1 ist nur Tarnung, keine echte Verschlüsselung." : "";
                if (schwach) ein.replaceChildren(h("div", { class: "warnung" }, "Noch nicht im Feld der Website."), h("div", { class: "warnung" }, schwach), h("button", { onclick: () => opts.einsetzen(out.value) }, "Trotzdem einsetzen"));
                else await opts.einsetzen(out.value);
              }
            } catch (e) { say(e.message, true); }
          } }, "Verschlüsseln"),
          h("button", { "data-taste": "auf", onclick: auf }, "Entschlüsseln"),
          h("button", { onclick: async () => {
            try { inp.value = opts.text = await navigator.clipboard.readText(); } catch { return say("Zwischenablage nicht lesbar – bitte einfügen (Strg+V).", true); }
            if (looksLikeQR(inp.value)) { qrPending = inp.value.trim(); inp.value = opts.text = ""; return zeige("bunde"); }
            await auf();
          } }, "Einfügen und entschlüsseln"),
          h("button", { class: "still", onclick: () => { inp.value = opts.text = ""; zeig(""); ein.replaceChildren(); say("Eingabe und Ergebnis geleert."); } }, "Leeren")),
        ALLE_BUNDE(), h("label", {}, "Ergebnis:", out), unter,
        h("div", { class: "row" },
          h("button", { onclick: async () => {
            if (!out.value) return say("Es gibt noch kein Ergebnis zum Kopieren.", true);
            const r = await kopieren(out.value, out, opts.klar); if (r) say(kopiertSatz(r, T, fill)); else say("Kopieren nicht erlaubt – der Text ist markiert (Strg+C).", true);
          } }, "Kopieren"),
          h("button", { onclick: () => { if (!out.value) return say("Es gibt noch kein Ergebnis zum Speichern.", true); download(new TextEncoder().encode(out.value), "Tropfen.txt", "text/plain;charset=utf-8"); say("Gespeichert."); } }, "Speichern…")));
    },

    // ---- Dateien
    datei() {
      const w = wahl(true), res = h("div", {}), liste = h("div", {}), schutz = () => settings.datei_schutz ?? FEHLERSCHUTZ;
      const felder = dateiFelder({ h, T, fill, entwurf: opts.datei = opts.datei || {}, bunde: () => keyrings, gewaehlt, settings, saveSettings });
      const rechne = (...a) => engine.call(...a), teilWahl = h("select", { class: "w-teile", onchange: () => { settings.datei_teile = +teilWahl.value; saveSettings(); } }, Object.entries(GROESSEN).map(([k, t]) => h("option", { value: k, selected: +k === (settings.datei_teile || 0) }, t)));
      const laden = async (enc, n) => { const t = await ablegen(enc, n, settings.datei_teile, { rechne, download, sprache: T.lang }); return t ? " " + fill("Aufgeteilt in {0} Teile – zum Öffnen alle zusammen auswählen.", t) : ""; };
      const schutzWahl = h("select", { onchange: () => { settings.datei_schutz = +schutzWahl.value; saveSettings(); } }, SCHUTZ_WAHL.map(([k, t]) => h("option", { value: String(k), selected: k === schutz() }, t)));
      const zuDateien = async files => {
        let kr, neu; try { kr = w.kr(); neu = felder.wahl(); } catch (e) { return say(e.message, true); }
        const salt3 = crypto.getRandomValues(new Uint8Array(32));       // ein Auftrag, ein Salz: die langsame Ableitung läuft nur einmal
        for (const f of files) {
          try {
            say(fill("Verschlüssele {0} ({1}) …", f.name, fmtSize(f.size)));
            const enc = await engine.call("encryptFile", f, f.name, kr, { salt3, schutz: schutz(), zusatz: zusatz(), unterschrift: ich(), ...neu }), teile = await laden(enc, f.name + ".trpf");
            protokoll.eintragen("ver", f.name, { bund: name(kr) }); say(fill("Datei verschlüsselt: {0} → {1} ({2}).", f.name, f.name + ".trpf", fmtSize(laenge(enc))) + teile + felder.satz(neu) + (kr === STD ? " " + T("Achtung: Standard-Schlüssel sind öffentlich.") : ""), kr === STD);
          } catch (e) { say(e.message, true); return; }
        }
      };
      const zuOrdner = async files => {
        if (!files.length) return;
        let kr, neu; try { kr = w.kr(); neu = felder.wahl(); } catch (e) { return say(e.message, true); }
        const top = (files[0].webkitRelativePath || files[0].name).split("/")[0] || T("Ordner");
        try {
          const { liste: l, ordner } = einsammeln(files);
          say(fill("{0}: {1} Dateien ({2}) packen …", top, files.length, fmtSize(files.reduce((a, f) => a + f.size, 0)))); const tar = await engine.call("tarBuild", l, ordner); l.length = 0;
          say(fill("Verschlüssele {0} ({1}) …", top, fmtSize(laenge(tar))));
          const enc = await engine.call("encryptFile", tar, top + ".tar", kr, { schutz: schutz(), zusatz: zusatz(), unterschrift: ich(), compress: false, typ: "Ordner (tar)", metaExtra: { ordner: true, dateien: files.length }, ...neu });
          const teile = await laden(enc, top + ".trpf"); protokoll.eintragen("ver", top, { bund: name(kr) }); say(fill("Ordner „{0}“ → {1}.trpf ({2} Dateien, {3}). Beim Entschlüsseln wird wieder ein Ordner daraus.", top, top, files.length, fmtSize(laenge(enc))) + teile + felder.satz(neu) + (kr === STD ? " " + T("Achtung: Standard-Schlüssel sind öffentlich.") : ""), kr === STD);
        } catch (e) { say(e.message, true); }
      };
      const aufDatei = async f => {                          // f: ein Eintrag aus gruppen() – eine Datei oder alle Teile einer aufgeteilten
        say(fill("Lese {0} …", f.name)); res.replaceChildren();
        try {
          let bytes = await f.lesen(); say(fill("Entschlüssele {0} …", f.name));
          if (Stego.isPng(await anfang(bytes, 16))) { bytes = await alsBytes(bytes); const hid = await engine.call("stegoExtract", bytes); if (!hid) throw new Error("In diesem Bild ist keine Tropfen-Datei versteckt."); bytes = hid; }   // (32)
          const r = await probieren("decryptFile", bytes), geflickt = r.repariert ? " " + fill("{0} beschädigte Stellen hat der Fehlerschutz repariert. Mache am besten eine neue Kopie der verschlüsselten Datei („Dateien prüfen…“ → „Reparieren…“).", r.repariert) : "";
          const dazu = offenSatz(r.angaben, { T, fill }); protokoll.eintragen("ent", f.name, { bund: r.kr });
          if (r.ordner) { res.replaceChildren(dateiAnsicht(r, fill("Entschlüsselt und vollständig geprüft (S{0}, „{1}“).", r.stage, r.kr), true)); return say(T("Ordner entschlüsselt und vollständig geprüft.") + dazu + geflickt, !!geflickt); }
          res.replaceChildren(dateiAnsicht(r, fill("Entschlüsselt: {0} ({1}, S{2}, „{3}“)", r.name, fmtSize(r.size), r.stage, r.kr)));
          download(r.data, r.name); say(fill("Datei entschlüsselt und vollständig geprüft: {0} liegt bei deinen Downloads.", r.name) + dazu + geflickt, !!geflickt);
        } catch (e) { say(fehlerSatz(f, e), true); }
      };
      const selbst = f => f, aufDateien = async files => { for (const g of await gruppen(files, selbst, rechne)) await aufDatei(g); };      // die Datei selbst: gelesen wird sie stückweise im Rechen-Thread
      const umschluesseln = async files => {
        let neu, empf; try { neu = w.kr(); empf = felder.wahl().mehr; } catch (e) { return say(e.message, true); }
        if (neu === STD) return say("Wähle oben zuerst den neuen Schlüsselbund. Die Standard-Schlüssel sind öffentlich und schützen nichts.", true);
        const andere = [...keyrings, STD].filter(k => k !== neu), gut = [], schon = [], schlecht = [], alle = await gruppen(files, selbst, rechne); let ohne = 0;
        for (const [i, g] of alle.entries()) {
          say(fill("{0} von {1}", i + 1, alle.length) + ": " + fill("Schlüssele {0} um …", g.name));
          try { const enc = await engine.call("umschluesseln", await g.lesen(), neu, andere, zusatz(), sig.geheim, empf); if (enc) { await laden(enc.data, g.name); gut.push(g.name); ohne += !!enc.weg; } else schon.push(g.name); }
          catch (e) { schlecht.push(`${g.name}: ${T(fehlerSatz(g, e))}`); }
        }
        say([gut.length && fill("{0} Dateien haben jetzt den neuen Schlüsselbund. Sie liegen bei deinen Downloads – ersetze damit die alten.", gut.length), schon.length && fill("{0} hatten ihn schon.", schon.length), ohne && fill("Bei {0} fiel die Unterschrift eines anderen weg: Sie galt nur mit dem alten Schlüsselbund.", ohne), ...schlecht].filter(Boolean).join(" "), schlecht.length > 0);
      };
      const pruefen = async alle => {
        const files = await gruppen(alle, selbst, rechne);
        const zeilen = h("tbody", {}); liste.replaceChildren(h("div", { class: "tab" }, h("table", {}, h("thead", {}, h("tr", {}, ["Datei", "Zustand", "Schlüsselbund", "Inhalt", "Unterschrift", ""].map(x => h("th", {}, x)))), zeilen)));
        let gut = 0;
        for (const f of files) {
          say(fill("Prüfe {0} …", f.name));
          let b, x; try { b = await f.lesen(); x = await engine.call("fileCheck", b, reihe().map(k => ({ ...k, name: name(k) }))); } catch (e) { x = { zustand: f.teile ? "abgeschnitten" : "fehler", grund: e.message }; }
          if (f.satz && x.zustand !== "ok") x.grund = f.satz;
          const [txt, art] = { ok: ["in Ordnung", "ok"], reparierbar: ["reparierbar", "warn"], beschaedigt: ["beschädigt", "warn"], abgeschnitten: ["abgeschnitten", "warn"], schluessel: ["kein Schlüssel passt", "warn"], keine: ["keine Tropfen-Datei", "info"] }[x.zustand] || ["nicht lesbar", "err"];
          gut += x.zustand === "ok";
          const rettbar = b && ["beschaedigt", "abgeschnitten"].includes(x.zustand), ganz = x.repariert > 0 && !x.offen;
          zeilen.append(h("tr", {}, h("td", {}, roh(f.name)), h("td", { class: "s-" + art, title: x.grund || (x.sha256 ? fill("SHA-256 des Originals: {0}", x.sha256) : "") }, txt), h("td", {}, roh(x.bund || "–")), h("td", {}, roh((x.name || "–") + (x.groesse != null ? " · " + fmtSize(x.groesse) : ""))),
            h("td", { class: x.unterschrift ? "trpf-sig-" + sig.kurz(x.unterschrift, { T, fill })[1] : "", title: x.unterschrift ? sig.satz(x.unterschrift, { T, fill })[0] : "" }, roh(x.unterschrift ? sig.kurz(x.unterschrift, { T, fill })[0] : "–")),
            h("td", {}, ganz ? h("button", { onclick: async () => {
              try { const r = await engine.call("fileRepair", b); download(r.data, f.name.replace(/(\.trpf)?$/i, " " + T("(repariert)") + ".trpf")); say(fill("{0} beschädigte Stellen repariert. Die heile Kopie liegt bei deinen Downloads.", r.repariert)); } catch (e) { say(e.message, true); }
            } }, "Reparieren…") : rettbar ? h("button", { onclick: async () => {
              say(fill("Rette {0} …", f.name));
              try {
                const r = await einmal.oeffnen(await engine.call("fileRescue", b, reihe().find(k => k.id === x.kr) || gewaehlt())); say(fill("Gerettet: {0} – {1} heil, {2} fehlen.", r.name, fmtSize(r.heil), fmtSize(r.verloren)));
                if (r.ordner) return res.replaceChildren(dateiAnsicht(r, "", true)); download(r.data, r.name);
              } catch (e) { say(e.message, true); }
            } }, "Retten…") : null)));
        }
        say(fill("{0} von {1} Dateien in Ordnung.", gut, files.length), gut < files.length);
      };
      const annehmen = async files => { const trpf = files.filter(f => /\.trpf$/i.test(f.name)), rest = files.filter(f => !/\.trpf$/i.test(f.name)); if (trpf.length) await aufDateien(trpf); if (rest.length) await zuDateien(rest); };
      verlauf = verlaufView({ h, T, note, protokoll, titel: karte, nochmal: async e => {      // die Dateiauswahl muss gleich nach dem Klick aufgehen
        const fs = await pick(e.art === "ver" ? "*/*" : ".trpf,*/*", true); if (!fs.length) return; if (e.art === "ent") return aufDateien(fs);
        const k = all().find(x => name(x) === e.bund); if (!k) return say(fill("Den Schlüsselbund „{0}“ gibt es nicht mehr.", e.bund), true);
        settings.kr = k.id; saveSettings(); opts.dateien = fs; draw(); zustandZeigen();
      } });
      const zone = h("div", { class: "seite", ondragover: e => { e.preventDefault(); zone.classList.add("zieh"); }, ondragleave: () => zone.classList.remove("zieh"),
        ondrop: e => { e.preventDefault(); zone.classList.remove("zieh"); annehmen([...e.dataTransfer.files]); } },
        karte("", w.el), verlauf,
        karte("Verschlüsseln", h("div", { class: "row" },
            h("button", { class: "pri", onclick: async () => { const fs = await pick("*/*", true); if (fs.length) await zuDateien(fs); } }, "Datei verschlüsseln…"),
            h("button", { onclick: async () => zuOrdner(await ordnerWaehlen(h)) }, "Ordner verschlüsseln…")),
          h("p", { class: "note" }, "Jede Art von Datei. Heraus kommt eine Datei mit der Endung .trpf; Name, Größe und Datum stecken verschlüsselt mit darin.", matchMedia("(pointer: coarse)").matches ? null : roh(" " + T("Noch schneller: Dateien auf diese Seite ziehen.")),
            roh(" " + T("Dateien und Ordner dürfen beliebig groß sein: Tropfen liest sie Stück für Stück. Für das Ergebnis braucht der Browser so viel freien Platz auf der Festplatte."))),
          nur(h("div", { class: "row" }, h("label", {}, "Fehlerschutz:", " ", schutzWahl), h("label", {}, "In Teile aufteilen:", " ", teilWahl)), settings.datei_teile),
          nur([h("div", { class: "row" }, felder.el), note(felder.HINWEIS)], felder.aktiv),
          nur(note("Mit Fehlerschutz repariert Tropfen kaputte Stellen beim Öffnen von selbst, zum Beispiel nach einem abgebrochenen Download oder auf einem alten USB-Stick. Die Datei wird dafür größer. Aufgeteilte Dateien öffnest du, indem du alle Teile zusammen auswählst."), settings.datei_teile)),
        karte("Entschlüsseln", h("div", { class: "row" },
            h("button", { class: "pri", onclick: async () => aufDateien(await pick(".trpf,*/*", true)) }, "Datei entschlüsseln…"),
            h("button", { onclick: async () => { const fs = await pick(".trpf,*/*", true); if (fs.length) await pruefen(fs); } }, "Dateien prüfen…")),
          note("Öffnet .trpf-Dateien und Bilder, in denen eine Datei versteckt ist. „Dateien prüfen“ sagt dir, ob sie heil sind und welcher Schlüsselbund passt – ohne etwas zu verändern."), res, liste),
        nur(karte("Schlüsselbund wechseln", h("div", { class: "row" }, h("button", { onclick: async () => { const fs = await pick(".trpf,*/*", true); if (fs.length) await umschluesseln(fs); } }, "Dateien umschlüsseln…")),
          note("Schon verschlüsselte Dateien bekommen den Schlüsselbund, der oben gewählt ist – zum Beispiel, wenn jemand den alten kennt, der ihn nicht mehr haben soll. Der alte muss noch gespeichert sein."))),
        nur(karte("Verstecken", (() => {
          const box = h("div", {}), knopf = h("button", { onclick: async () => {
            const [f] = await pick("*/*"); if (!f) return;
            // zweite Auswahl über eigene Knöpfe (Browser öffnen eine Dateiauswahl nur direkt nach einem Klick)
            const cov = await new Promise(ja => {
              box.replaceChildren(h("div", { class: "row" },
                h("button", { class: "pri", onclick: async () => { const [c] = await pick("image/*"); ja(c || null); } }, "Tarn-Bild wählen…"),
                h("button", { onclick: () => ja(null) }, "Ohne eigenes Bild (Farbbild)")));
              say(fill("{0}: jetzt das Tarn-Bild wählen (Foto, JPG, PNG …) – oder ohne eigenes Bild.", f.name));
            });
            box.replaceChildren();
            try {
              const kr = w.kr();
              say(fill("Verstecke {0} im Bild …", f.name));
              const enc = await engine.call("encryptFile", await inhalt(f), f.name, kr, { zusatz: zusatz(), unterschrift: ich(), ...felder.wahl() }), img = cov ? await Stego.imageFromFile(await inhalt(cov), cov.type) : null;
              const png = await engine.call("stegoEmbed", img, enc), n = cov ? cov.name.replace(/\.[^.]+$/, "") + ".png" : "bild.png";
              download(png, n, "image/png"); say(fill("Datei versteckt: {0} im Bild {1} ({2}). Öffnen mit „Datei entschlüsseln…“ (Bild wählen).", f.name, n, fmtSize(png.length)));
            } catch (e) { say(e.message, true); }
          } }, "Im Bild verstecken…");
          return h("div", {}, h("div", { class: "row" }, knopf), box);
        })(), note("„Im Bild verstecken“ legt die verschlüsselte Datei unsichtbar in ein Foto (ein Fachprogramm kann merken, dass etwas darin steckt). Das Ergebnis ist immer ein PNG-Bild."))));
      if (opts.dateien) { const l = opts.dateien; opts.dateien = null; setTimeout(() => annehmen(l)); }      // von außen: Doppelklick, „Teilen“
      return zone;
    },

    // ---- Laufwerke
    laufwerke() { return [gesperrt() ? schutzKarte(draw) : "", lw.seite()]; },

    // ---- Live-Funk
    live() {
      if (opts.embedded && isExt)                          // Erweiterung: Mikrofon geht nur in einem eigenen Tab
        return karte("Live-Funk", h("p", {}, "Text, Dateien und Sprachnachrichten verschlüsselt über Ton – mit der Tropfen-App, dem Discord-Plugin oder der Web-App. Schlüsseltausch quantensicher (X25519 + ML-KEM-1024)."),
          note("Das Mikrofon darf die Erweiterung nur in einem eigenen Tab benutzen."),
          h("button", { class: "pri", onclick: () => { window.open(chrome.runtime.getURL("panel.html#live"), "_blank"); } }, "Live in eigenem Tab öffnen"));
      const box = h("section", {}); live.mount(box); return box;
    },

    // ---- Ton
    ton() {
      const w = wahl();
      return [karte("", w.el), ...tonSeite({ h, T, fill, say, karte, note, download, pick, fmtSize, zahl: x => zahl(T, x), entwurf: opts, kr: () => w.kr(), bunde: () => { let g = null; try { g = w.kr(); } catch { /* gesperrt */ } return [...(g ? [g] : []), ...(gesperrt() ? [] : keyrings).filter(k => k !== g), ...(g === STD ? [] : [STD])]; }, stufe, zusatz, ich, wer, rufe: (op, ...a) => engine.call(op, ...a),
        get wahl() { return settings.ton; }, merken: x => { settings.ton = x; saveSettings(); }, nachricht: code => probieren("decode", code, true), datei: trpf => probieren("decryptFile", trpf),
        zeigeDatei: r => dateiAnsicht(r, fill("Entschlüsselt: {0} ({1}, S{2}, „{3}“)", r.name, fmtSize(r.size), r.stage, r.kr)),
        bund: k => addKeyring(k) })];
    },

    // ---- Schlüssel
    bunde() {
      if (gesperrt()) return schutzKarte();
      const zurueck = h("div", { class: "row" }, h("button", { onclick: () => { editK = null; draw(); } }, "← Zurück"));
      if (editK && editK.schutz) return karte("Gespeicherte Schlüsselbunde schützen", schutzUI().schutz(), zurueck);
      if (editK && editK.teilen) return karte("", h("h3", {}, roh(T("Schlüsselbund aufteilen") + " – " + editK.teilen.name)), teilenView({ h, T, fill, engine, karten, kr: editK.teilen, say, ablegen: (t, n) => download(new TextEncoder().encode(t), n, "text/plain;charset=utf-8") }), zurueck);
      if (editK && editK.suchen) return karte("", h("h3", {}, roh(fill("Was gehört zu „{0}“?", editK.suchen.name))), suchView({ h, T, fill, say, note, engine, kr: editK.suchen, fmtSize }), zurueck);
      if (editK === "zusammen") return karte("Aus Teilen zusammensetzen", zusammenView({ h, T, fill, engine, karten, say, waehlen: () => pick(".txt,text/plain", true), fertig: async kr => {
        const name = kr.name || T("Wiederhergestellt"), da = new Set(keyrings.map(k => fold(k.name))); let frei = name; for (let i = 2; da.has(fold(frei)); i++) frei = `${name} (${i})`;
        const k = await addKeyring({ ...kr, name: frei }); editK = null; settings.kr = k.id; saveSettings(); draw(); say(fill("„{0}“ ist wieder bei deinen Schlüsselbunden.", k.name)); } }), zurueck);
      if (editK && editK.qr) return karte("", h("h3", {}, roh(T("Einmal-QR") + " – " + editK.qr.name)), qrShow({ h, T, engine, onError: e => say(e.message, true) }, editK.qr), zurueck);
      if (editK) return bearbeiten(editK === "neu" ? {} : editK);
      const neu = async () => {                            // wie in der App: Name eintippen genügt – alles andere würfelt Tropfen
        const n = prompt(T("Für wen ist er? Name der Person oder Gruppe, z. B. „Anna“:")); if (!n || !n.trim()) return;
        if (keyrings.some(k => fold(k.name) === fold(n.trim()))) return say(fill("„{0}“ gibt es schon – bitte einen anderen Namen nehmen.", n.trim()), true);
        say("Lege den Schlüsselbund an …");
        try {
          const k = await addKeyring({ name: n, ...neueSchluessel() }); settings.kr = k.id; saveSettings(); draw();
          say(fill("Schlüsselbund „{0}“ ist angelegt und wird benutzt. Gib ihn jetzt der anderen Seite: „Einmal-QR…“, „Geräte-Sync“ oder „In Datei speichern…“.", k.name));
        } catch (e) { say(e.message, true); }
      };
      const liste = bundListe({ h, keyrings, merker: sucheBund, abdruck: k => fpOf(k) || "", eltern: h("ul", { class: "list" }, h("li", {}, h("b", {}, STD.name), h("span", { class: "fpw" }, "jeder kann mitlesen – nur zum Ausprobieren"))),
        zeile: k => h("li", { class: "bund" }, h("b", {}, roh(k.name)), h("span", { class: "fp" }, roh(fpOf(k) || "…")), h("span", { class: "fpw" }, roh(bundInfo(k, fill))), h("div", { class: "row" },
          nur(h("button", { onclick: () => { editK = k; draw(); } }, "Bearbeiten…")),
          h("button", { onclick: () => { editK = { qr: k }; draw(); } }, "Einmal-QR…"),
          h("button", { onclick: async () => { download(new TextEncoder().encode(await engine.call("bundleToJson", k)), (k.name || "bund").replace(/[^\w.-]+/g, "_") + ".json", "application/json"); say("Schlüsselbund gespeichert. Die Datei ist NICHT verschlüsselt: wer sie hat, kann alles lesen."); } }, "In Datei speichern…"),
          ...nur([h("button", { onclick: () => { editK = { teilen: k }; draw(); } }, "Aufteilen…"), h("button", { onclick: () => { editK = { suchen: k }; draw(); } }, "Dateien dazu suchen…")]),
          h("button", { class: "bad", onclick: async () => {
            if (!confirm(fill("„{0}“ löschen?\nEr bleibt noch 30 Tage im Papierkorb und lässt sich dort zurückholen.", k.name) + "\n\n" + T("Ob noch Dateien damit verschlüsselt sind, zeigt „Dateien dazu suchen…“."))) return;
            try { await korb.hinein([{ grund: "geloescht", kr: k }]); await krSetzen(keyrings.filter(x => x !== k)); protokoll.eintragen("bund_weg", k.name); } catch (e) { return say(e.message, true); }
            syncSoon(); draw(); say(fill("„{0}“ gelöscht. Er liegt noch 30 Tage im Papierkorb.", k.name)); } }, "Löschen…"))) });
      return [karte("Gespeicherte Schlüsselbunde – einer je Person oder Gruppe",
        h("div", { class: "row" }, h("button", { class: "pri", onclick: neu }, "Neuer Schlüsselbund…"), nur(h("button", { onclick: () => { editK = "neu"; draw(); } }, "Von Hand eingeben…")), ansicht.einfach ? h("button", { onclick: () => zeige("sync") }, "Geräte-Sync…") : null,
          h("button", { onclick: async () => {
            let n = 0, letzter = null;
            for (const file of await pick(".json,application/json", true)) {
              try {
                const k = await engine.call("bundleParse", await file.text(), file.name.replace(/\.json$/i, ""));
                if (k.warn && !trotzdem(k.name, k.warn)) { say(fill("„{0}“ nicht übernommen.", k.name), true); continue; }   // (C-30)
                letzter = await addKeyring(k); n++;
              } catch (e) { say(`${file.name}: ${T(e.message)}`, true); }
            }
            if (n) { settings.kr = letzter.id; saveSettings(); draw(); say(fill("{0} Schlüsselbund(e) geladen.", n)); }
          } }, "Aus Datei laden…"), nur(h("button", { onclick: () => { editK = "zusammen"; draw(); } }, "Aus Teilen zusammensetzen…"))),
        liste.kopf, liste.liste,
        note("Der Fingerabdruck ist bei beiden gleich, wenn alle Schlüssel stimmen – am besten vorlesen und vergleichen."),
        keyrings.length ? note("„In Datei speichern…“ schreibt alle Schlüssel lesbar in eine Datei: Wer sie bekommt, kann alles lesen. Sicherer sind „Einmal-QR…“ und der Geräte-Sync.") : null,
        korbView({ h, T, fill, korb, keyrings: () => keyrings, speichern: async l => { await krSetzen(l); syncSoon(); }, nachher: draw, say })),
      nur(karte("", signaturView({ h, T, fill, sig, an: () => settings.unterschreiben !== false, um: v => { settings.unterschreiben = v; saveSettings(); }, nachher: draw, say,
        kopieren: async t => { if (await kopieren(t, null)) say("Kennung kopiert. Sie ist nicht geheim."); else say("Kopieren nicht erlaubt – der Text ist markiert (Strg+C).", true); } }))),
      karte("Einmal-QR empfangen", note("Den Link aus der Handy-Kamera hier einfügen:"), qrBox()),
      karte("Schutz auf diesem Gerät", h("div", { class: "row" }, h("button", { onclick: () => { editK = { schutz: true }; draw(); } }, "Schützen…"), h("span", { class: "note" }, schutzUI().zustandText())))];
    },

    // ---- Geräte-Sync
    sync() {
      if (gesperrt()) return schutzKarte();
      if (editK && editK.koppeln) return karte("Weiteres Gerät koppeln", qrShow({ h, T, engine, onError: e => say(e.message, true) }, { koppeln: editK.koppeln }),
        h("div", { class: "row" }, h("button", { onclick: () => { editK = null; draw(); } }, "← Zurück")));
      const z = cfg, inp = (v, ph, type = "text") => h("input", { type, value: v || "", placeholder: ph || "", autocomplete: "off" });
      const ART = [["ordner", KOPPELN.NAMEN.ordner], ["gist", "Privater GitHub-Gist"], ["repo", "Privates GitHub-Repository"], ["server", "Eigener Sync-Server"], ["datei", "Nur als Datei (speichern und laden)"]];
      const art = h("select", {}, ART.map(([k, l]) => h("option", { value: k, selected: (z.art || (ordner ? "ordner" : "gist")) === k }, l))), wahl = { ordner: z.ordner || "", ordner_id: z.ordner_id || "" };
      const token = inp(z.token, "Token", "password"), gid = inp(z.gist_id, "leer = neu anlegen"), repo = inp(z.repo, "besitzer/name"),
        url = inp(z.url, "https://sync.example.org/name"), pw = inp(z.pw, "auf allen Geräten gleich", "password");
      const keep = h("input", { type: "checkbox", checked: !!z.pw }), auto = h("input", { type: "checkbox", checked: !!z.auto });
      const rows = { ordner: () => (opts.embedded && isExt ? [note("Ein Ordner lässt sich nur in einem eigenen Tab wählen: Dieses kleine Fenster schließt sich, sobald du woanders klickst."), h("button", { onclick: () => { window.open(chrome.runtime.getURL("panel.html#sync"), "_blank"); } }, "In eigenem Tab öffnen")]
          : ORDNER.ordnerZeilen({ h, T: () => T, o: ordner, grund: ORDNER.KEIN_ORDNER, wahl, say, note })),
        gist: () => [h("label", {}, "GitHub-Token:", token), h("label", {}, "Gist-ID:", gid),
          note("Lass die Gist-ID beim ersten Gerät leer: Tropfen legt einen privaten Gist an. Trage seine ID dann auf den anderen Geräten ein. Den Token gibt es auf github.com unter Settings → Developer settings → Personal access tokens (Recht „gist“).")],
        repo: () => [h("label", {}, "GitHub-Token:", token), h("label", {}, "Repository:", repo),
          note("Als „besitzer/name“, zum Beispiel „anna/tropfen-sync“. Den Token gibt es auf github.com unter Settings → Developer settings → Personal access tokens (feingranular, nur dieses Repository, „Contents: read & write“).")],
        server: () => [h("label", {}, "Server-Adresse:", url), h("label", {}, "Token:", token), note("Den Server startest du in der Tropfen-App am PC: Geräte-Sync, „Eigener Sync-Server“, „Server auf diesem PC…“."), isExt ? "" : note("Die Web-App erreicht nur Server mit https://. Für http:// im eigenen Netz nimm die Browser-Erweiterung.")], datei: () => [] };             // erst beim Zeigen bauen: dasselbe Token-Feld steht in drei Listen
      const fields = h("div", {}), zeig = () => fields.replaceChildren(...rows[art.value]()); art.onchange = zeig; zeig();
      // Ort, Passwort und „von selbst“ gehören zusammen: gemerkt wird das Passwort erst nach einem gelungenen Abgleich (wie in App und Plugin)
      const ort = () => ({ art: art.value, token: token.value.trim(), gist_id: gid.value.trim(), repo: repo.value.trim(), url: url.value.trim(), ordner: wahl.ordner, ordner_id: wahl.ordner_id });
      const wahlMerken = () => { if (!cfg.letzter) Object.assign(cfg, ort()); cfg.auto = auto.checked; if (!keep.checked) delete cfg.pw; save(); };
      const abgleichen = async () => {
        const vorher = { ...cfg }; Object.assign(cfg, ort());
        try { const r = await runSync(true, pw.value, true); cfg.auto = auto.checked; if (keep.checked) cfg.pw = pw.value; else delete cfg.pw; save(); return r; }
        catch (e) { if (vorher.letzter) { for (const k of ["art", "token", "gist_id", "repo", "url", "ordner", "ordner_id"]) cfg[k] = vorher[k]; save(); } throw e; }
      };
      const passwort = () => { wahlMerken(); if (!pw.value) { say("Bitte erst das Sync-Passwort eingeben.", true); return false; } return true; };
      return karte("Auf allen Geräten dieselben Schlüsselbunde",
        note("Deine Geräte (PC, Handy, Discord-Plugin, Browser) teilen sich einen verschlüsselten Tresor mit allen gespeicherten Schlüsselbunden. Du bestimmst, wo er liegt; dort sieht man nur verschlüsselte Daten. Gib auf jedem Gerät dasselbe Sync-Passwort ein – Änderungen und Löschungen wandern dann mit."),
        h("label", {}, "Ablageort:", " ", art), fields, h("label", {}, "Sync-Passwort:", pw),
        h("label", {}, keep, " ", "auf diesem Gerät merken"), h("label", {}, auto, " ", "Beim Start und nach jeder Änderung von selbst abgleichen"),
        h("div", { class: "row" },
          h("button", { class: "pri", onclick: async () => {
            if (!passwort()) return; if (art.value === "datei") return say("Bei „Nur als Datei“ bitte „Tresor in Datei speichern…“ und „Tresor aus Datei laden…“ benutzen.", true);
            say("Gleiche ab …"); try { const r = await abgleichen(); gid.value = cfg.gist_id || ""; say(syncMsg(r.stats)); } catch (e) { say("Achtung: " + T(e.message), true); }
          } }, "Jetzt abgleichen"),
          h("button", { onclick: () => { const c = ort(), p = pw.value, a = auto.checked; try { KOPPELN.paket(c, p, a); } catch (e) { return say(e.message, true); } editK = { koppeln: () => KOPPELN.paket(c, p, a) }; draw(); } }, "Weiteres Gerät koppeln (QR)…"),
          h("button", { onclick: async () => { if (!passwort()) return;
            try { const r = await engine.call("sync_export", keyrings, cfg.dev, pw.value, sig.fuerSync); cfg.dev = r.dev; save(); download(r.blob, "tropfen-sync.trps"); say("Tresor gespeichert: tropfen-sync.trps"); } catch (e) { say(e.message, true); } } }, "Tresor in Datei speichern…"),
          h("button", { onclick: async () => { if (!passwort()) return;
            const [f] = await pick(".trps,*/*"); if (!f) return;
            try { const r = await engine.call("sync_run", keyrings, cfg.dev, [await inhalt(f)], pw.value, sig.fuerSync); await abgleichUebernehmen(r); say(syncMsg(r.stats)); } catch (e) { say(e.message, true); } } }, "Tresor aus Datei laden…")),
        note(cfg.letzter ? fill("Letzter Abgleich: {0}", cfg.letzter) : "Noch nie abgeglichen."),
        fassungenView({ h, T, fill, fassungen, pw: () => pw.value, oeffnen: (b, p) => engine.call("sync_fassung", keyrings, b, p), uebernehmen, say }));
    },

    // ---- Einstellungen
    einstellungen() {
      const gr = h("span", { class: "groesse" }, `${Math.round((settings.skala || 1) * 100)} %`);
      const neu = x => { Object.assign(settings, x); saveSettings(); aussehen(settings); gr.textContent = `${Math.round((settings.skala || 1) * 100)} %`; };
      const farben = h("select", { onchange: () => neu({ modus: farben.value }) }, [["system", "Wie das System"], ["hell", "Hell"], ["dunkel", "Dunkel"]].map(([v, n]) => h("option", { value: v, selected: (settings.modus || "system") === v }, n)));
      const lg = h("select", { onchange: () => { settings.lang = lg.value; saveSettings(); location.reload(); } },
        [["auto", "Wie der Browser"], ...Object.entries(languages(customLangs))].map(([v, n]) => h("option", { value: v, selected: (settings.lang || "auto") === v }, n)));
      const lgFile = h("input", { type: "file", accept: ".json,application/json", style: "display:none", onchange: async () => {
        try {
          const d = JSON.parse(await lgFile.files[0].text());
          if (!validLang(d) || !d.sprache) throw new Error("Das ist keine Tropfen-Sprachdatei.");
          const c = String(d.sprache).toLowerCase().slice(0, 12); customLangs[c] = d; store.set("sprachen", customLangs);
          settings.lang = c; saveSettings(); if (FLUECHTIG) { applyLang(); draw(); } else location.reload();
        } catch (e) { say(e.message, true); }
      } });
      const extFile = h("input", { type: "file", accept: ".json,application/json", style: "display:none", onchange: async () => {
        try { const o = JSON.parse(await extFile.files[0].text()); const e = EXT.parse(o); extRaw = extRaw.filter(x => x.id !== e.id).concat(o); store.set("erweiterungen", extRaw); loadExts(); draw(); say(fill("Erweiterung „{0}“ geladen.", e.name)); }
        catch (e) { say(e.message, true); }
      } });
      const s = h("div", {});
      if (opts.abschnitt) { const z = () => opts.abschnitt({ h, zeichnen: () => { z(); kopfLaden(); } }).then(x => s.replaceChildren(x), e => console.warn("[Tropfen]", e)); z(); }
      return [karte("Sicherheit", sicherheitView({ h, T, kr: gewaehlt(), stage: stufe(), anzahl: keyrings.length, bunde: keyrings, tresor, sync: cfg, updates: isExt ? "hinweis" : "seite", bausteine: !!engine.mode, taten: {
          bund_neu: ["Neuer Schlüsselbund…", () => zeige("bunde")], schluessel: ["Schlüssel ansehen", () => zeige("bunde")], stufe3: ["Auf S3 stellen", () => { settings.stage = 3; saveSettings(); draw(); }],
          schuetzen: ["Schützen…", () => { zeige("bunde"); if (!gesperrt()) { editK = { schutz: true }; draw(); } }], sync: ["Geräte-Sync…", () => zeige("sync")] } })),
        karte("Schutz beim Benutzen", schutzView({ h, note, settings, save: saveSettings, geschuetzt: tresor.zustand !== "aus", erweiterung: !!opts.sperren, nur, taste: isExt ? TASTE_ERWEITERUNG : "Alt + L sperrt sofort." }), nur(protokollView({ h, T, note, protokoll, settings, save: saveSettings }), settings.protokoll)),
        karte("Aussehen und Sprache",
          h("div", { class: "row" }, h("label", {}, "Farben:", " ", farben), h("label", {}, "Schriftgröße:"), h("button", { "aria-label": "Schrift kleiner", onclick: () => neu({ skala: Math.max(0.8, Math.round(((settings.skala || 1) - 0.1) * 10) / 10) }) }, "A−"), gr,
            h("button", { "aria-label": "Schrift größer", onclick: () => neu({ skala: Math.min(2, Math.round(((settings.skala || 1) + 0.1) * 10) / 10) }) }, "A+"),
            h("label", {}, h("input", { type: "checkbox", checked: !!settings.kontrast, onchange: e => neu({ kontrast: e.target.checked }) }), " ", "Hoher Kontrast")),
          h("div", { class: "row" }, h("label", {}, roh(T("Sprache") + (T.lang === "en" ? "" : " / Language") + ": "), lg), h("button", { onclick: () => lgFile.click() }, "Sprachdatei laden…"), lgFile), h("div", { class: "row" }, ansicht.wahl()), note(ansicht.HINWEIS)),
        karte("Updates", isExt ? updBox() : h("div", {}, note("Diese Seite lädt immer zuerst die neueste Fassung. Ohne Internet läuft die zuletzt geladene."),
          h("div", { class: "row" }, h("button", { onclick: () => updCheck(true) }, "Jetzt nach Updates suchen")))),
        opts.abschnitt ? h("section", {}, s) : "",
        isExt || opts.embedded ? "" : nur(karte("Fremdes Gerät", note(FLUECHTIG ? "Tropfen merkt sich hier nichts: Schlüsselbunde, Texte und Einstellungen liegen nur im Arbeitsspeicher dieses Tabs. Beim Neuladen oder Schließen sind sie weg."
            : "Für einen PC oder ein Handy, das dir nicht gehört: Tropfen merkt sich dann nichts in diesem Browser. Alles liegt nur im Arbeitsspeicher dieses Tabs und ist beim Neuladen oder Schließen weg. Was hier schon gespeichert ist, bleibt, wie es ist."),
          note("Gespeicherte Dateien landen trotzdem in den Downloads – lösche sie danach selbst. Und auf einem fremden Gerät kann jemand mitlesen, was du tippst."),
          h("div", { class: "row" }, h("button", { onclick: () => umschalten(!FLUECHTIG) }, FLUECHTIG ? "Beenden und alles vergessen" : "Nichts speichern…"))), FLUECHTIG),
        nur(karte("Erweiterungen", h("ul", { class: "list" }, exts.map(e => h("li", {}, h("b", {}, roh(e.name + (e.version ? " " + e.version : ""))), h("span", { class: "fpw" }, roh(e.beschreibung || "")),
            h("button", { class: "bad", onclick: () => { extRaw = extRaw.filter(x => x.id !== e.id); store.set("erweiterungen", extRaw); loadExts(); draw(); } }, "Entfernen")))),
          h("div", { class: "row" }, h("button", { onclick: () => extFile.click() }, "Erweiterung laden…"), extFile)), exts.length),
        karte("Tropfen für deine Geräte", downloadsView({ h, say, laden: u => { const a = h("a", { href: u, rel: "noopener noreferrer" }); document.body.append(a); a.click(); a.remove(); }, seite: u => window.open(u, "_blank", "noopener") })),
        karte("Über Tropfen", isExt ? h("p", {}, "Tropfen verschlüsselt und entschlüsselt hier in deinem Browser und schickt nichts an einen eigenen Server. Was du auf einer Website oder in Discord abschickst, geht verschlüsselt über deren Server. Dort sieht man, dass du etwas schickst, wann und wie viel – nicht, was darin steht.")
            : h("p", {}, "Alles läuft in deinem Browser. Nichts wird an einen Server geschickt – nur der Geräte-Sync legt seinen verschlüsselten Tresor dort ab, wo du es willst. Einmal geladen, geht die Seite auch ohne Internet; „Zum Startbildschirm hinzufügen“ macht eine App daraus."),
          isExt ? h("p", {}, "Auf discord.com startet Tropfen mit dieser Erweiterung von selbst: Schloss neben dem Chat-Feld, Nachrichten und Anhänge werden automatisch entschlüsselt. Die Schlüsselbunde hier gelten auch dort.") : null,
          note("Die Verschlüsselung ist gegen amtliche Testwerte geprüft, aber nicht von unabhängigen Fachleuten. Tropfen kommt ohne Gewähr (MIT-Lizenz)."),
          h("p", {}, h("a", { href: "https://github.com/chaosmax4-hash/tropfen", target: "_blank", rel: "noopener" }, "Quelltext und Downloads auf GitHub")))];
    },

    hilfe() { const k = kapitel; kapitel = 0; return h("section", {}, hilfeView(h, T.lang || "de", k)); },
  };
  // nachschlagen nur unter eigenen Namen: die Adresse in der Browserzeile kann alles Mögliche enthalten
  const SEITE = new Map(Object.entries(SEITEN)), seite = () => { const f = SEITE.get(tab); return typeof f === "function" ? f() : SEITEN.text(); };

  /** Schlüsselbund von Hand anlegen oder ändern */
  function bearbeiten(k) {
    const f = {}, gewuerfelt = new Set(), an = h("input", { type: "checkbox", onchange: () => { for (const [x] of FELDER) f[x].type = an.checked ? "text" : "password"; } });
    f.name = h("input", { type: "text", value: k.name || "", autocomplete: "off" });
    const zeile = ([key, label, gruppen]) => {                   // (3.9.7) Stärke wie in der App (vorsichtig geschätzt)
      const anz = h("small", {}), e = f[key] = h("input", { type: "password", value: k[key] || "", autocomplete: "off" });
      const zeig = () => {
        const v = e.value;
        if (!v || /^(hex|datei):/i.test(v.trim())) { anz.textContent = ""; return; }
        const [t, lvl] = strengthText(estimateBits(v, gewuerfelt.has(v))); anz.textContent = T(t); anz.className = "s-" + lvl;
      };
      e._neu = () => { e.value = genSecret(gruppen); gewuerfelt.add(e.value); zeig(); };
      e.addEventListener("input", zeig); zeig();
      return h("div", {}, h("label", {}, label + ":", e), h("div", { class: "row" }, h("button", { type: "button", onclick: e._neu }, "Würfeln"), anz));
    };
    return karte("", h("h3", {}, k.id ? roh(fill("„{0}“ bearbeiten", k.name)) : "Von Hand eingeben"), note("Bei beiden müssen alle vier gleich sein."),
      h("label", {}, "Name der Person oder Gruppe:", f.name), FELDER.map(zeile),
      h("div", { class: "row" }, h("button", { onclick: () => FELDER.forEach(([x]) => f[x]._neu()) }, "Alle neu würfeln…"), h("label", {}, an, " ", "Schlüssel anzeigen")),
      h("div", { class: "row" },
        h("button", { class: "pri", onclick: async () => {
          const satz = gleichInSich(Object.fromEntries(FELDER.map(([x]) => [x, f[x].value])), T);
          if (satz && !confirm(satz + "\n\n" + T("Trotzdem speichern?"))) return;
          say("Speichere Schlüsselbund …");
          try { const n = await addKeyring(Object.fromEntries(Object.entries(f).map(([a, b]) => [a, b.value])), k.id); editK = null; settings.kr = n.id; saveSettings(); draw(); say(fill("Schlüsselbund „{0}“ gespeichert ({1}).", n.name, n.fingerabdruck)); }
          catch (e) { say(e.message, true); }
        } }, "Speichern"), h("button", { onclick: () => { editK = null; draw(); } }, "Abbrechen")));
  }

  // (3.9.4) Immer aktuell. Web-App: lädt immer zuerst die neueste Fassung vom Netz; ist während der Benutzung eine neue
  // erschienen, wird sie beim nächsten Wegschalten (Tab im Hintergrund, kein Live) still aktiviert.
  // Erweiterung: schaut alle 6 h im GitHub-Release nach; entpackte Erweiterungen kann der Browser nicht selbst ersetzen –
  // dann ein Hinweis mit direktem Download.
  let extUpd = store.get("upd_ext", null);
  const eigene = () => (chrome.runtime.getManifest && chrome.runtime.getManifest().version) || "?";
  function updBox() {
    const mine = eigene(), suchen = h("div", { class: "row" }, h("button", { onclick: () => updCheck(true) }, "Jetzt nach Updates suchen"));
    if (!extUpd || UPD.vcmp(extUpd.ver, mine) <= 0)
      return h("div", {}, note(fill("Erweiterung {0} – aktuell. Tropfen schaut alle 6 Stunden bei GitHub nach neuen Versionen.", mine)), suchen,
        note("Immer aktuell: Lade die Erweiterung aus dem Ordner, den die Tropfen-App am PC aktuell hält (in der App: Einstellungen → „Browser-Erweiterung…“). Dann ist jede neue Version beim nächsten Start des Browsers da."));
    return h("div", {}, h("p", {}, fill("Neue Version {0} der Erweiterung ist da (installiert: {1}).", extUpd.ver, mine)),
      h("div", { class: "row" }, extUpd.ce ? h("a", { href: extUpd.ce, target: "_blank" }, "Chrome/Edge laden") : null, " ", extUpd.ff ? h("a", { href: extUpd.ff, target: "_blank" }, "Firefox laden") : null), suchen,
      note("Hast du die Erweiterung aus dem Ordner der Tropfen-App geladen? Dann ist die neue Version schon da: Browser neu starten."),
      note("Browser lassen eine selbst geladene Erweiterung nicht automatisch ersetzen: Zip entpacken, den alten Ordner damit überschreiben, dann unter chrome://extensions bei Tropfen „Neu laden“ (Firefox: neu laden). Schlüsselbunde bleiben erhalten."));
  }
  async function updCheck(jetzt) {
    if (isExt) {
      const last = store.get("upd_zeit", 0);
      if (!jetzt && Date.now() - last < UPD.INTERVAL) return;
      store.set("upd_zeit", Date.now());
      try {
        const rel = await UPD.latestRelease(http), a = UPD.assetLike(rel, /^Tropfen-Browser-Erweiterung-[\d.]+-chrome-edge\.zip$/);
        if (!a) { if (jetzt === true) say("Kein neues Update gefunden."); return; }
        const ver = /-([\d.]+)-chrome-edge/.exec(a.name)[1], ff = UPD.assetLike(rel, /^Tropfen-Browser-Erweiterung-[\d.]+-firefox\.zip$/);
        extUpd = { ver, ce: a.browser_download_url, ff: ff && ff.browser_download_url }; store.set("upd_ext", extUpd);
        const neu = UPD.vcmp(ver, eigene()) > 0;
        if (jetzt === true) draw();
        if (neu) say(fill("Neue Version {0} der Erweiterung – siehe Einstellungen.", ver)); else if (jetzt === true) say(fill("Erweiterung {0} ist aktuell.", eigene()));
      } catch (e) { if (jetzt === true) say(fill("Update-Prüfung nicht möglich: {0}", T(e.message)), true); }
    } else if (!opts.embedded && navigator.serviceWorker) {
      try {
        const t = await (await fetch("sw.js", { cache: "no-store" })).text(), alt = updCheck.sw; if (alt == null) updCheck.sw = t;
        const r = await navigator.serviceWorker.getRegistration(); if (jetzt === true && r) await r.update();
        const neu = alt != null && t !== alt || jetzt === true && r && (r.installing || r.waiting);
        if (neu) { updCheck.neu = true; r && r.update(); if (jetzt === true) { say("Neue Fassung geladen – die Seite startet neu."); setTimeout(() => location.reload(), 900); } }
        else if (jetzt === true) say("Das ist die neueste Fassung.");
      } catch { if (jetzt === true) say("Keine Verbindung – ohne Internet läuft die zuletzt geladene Fassung.", true); }
    }
  }
  if (!opts.embedded || isExt) {
    setTimeout(updCheck, 4000); setInterval(updCheck, isExt ? UPD.INTERVAL : 3600 * 1000);
    document.addEventListener("visibilitychange", () => { if (updCheck.neu && document.hidden && !live.running) location.reload(); });
  }
  if (!opts.embedded) addEventListener("hashchange", () => { const k = ALT[location.hash.slice(1)] || location.hash.slice(1); if (k !== tab && TABS.some(([x]) => x === k)) zeige(k); });
  draw(); kopfLaden(); if (ladeFehler) say(ladeFehler, true);
  fassungEintrag(protokoll, settings, typeof __TROPFEN_WEB_VERSION__ !== "undefined" ? __TROPFEN_WEB_VERSION__ : "", saveSettings);      /* global __TROPFEN_WEB_VERSION__ */
  fpFill();                                                    // (3.9.7, E4) ältere Fingerabdrücke im Hintergrund neu
  if (ablage.beobachten) ablage.beobachten(async k => {
    if (k === "alles_zu") return sperren("Du hast alles gesperrt.");                                                                       // Alt + Umschalt + L, in irgendeinem Tab gedrückt        // Erweiterung: Tropfen auf discord.com (oder ein zweites Fenster) hat etwas geändert
    if (k === "tresor_sitzung" && !(await ablage.sitzung.laden())) {        // in einem anderen Fenster oder von selbst gesperrt: auch hier nichts stehen lassen
      if (tresor.zustand === "offen") { uhr.leeren(); opts.text = opts.ergebnis = ""; opts.sig = null; editK = null; spaeter = false; verdeckt = true; }
      await lw.sperren(); await mitSperren(tresor, ablage.sitzung);
    }
    if (!["keyrings", "tresor", "tresor_sitzung", "unterschriften"].includes(k)) return;
    const vorher = JSON.stringify([tresor.zustand, keyrings, sig.d]); await geheimLaden();
    if (JSON.stringify([tresor.zustand, keyrings, sig.d]) !== vorher && (verdeckt || ["bunde", "sync"].includes(tab)) && !editK) draw();
  });
  if (syncReady()) runSync(false).then(r => say(T("Geräte-Sync:") + " " + syncMsg(r.stats))).catch(e => say(T("Geräte-Sync:") + " " + T(e.message), true));
  return { engine, get keyrings() { return keyrings; }, draw, setTab: t => { tab = ALT[t] || t; draw(); } };
}
