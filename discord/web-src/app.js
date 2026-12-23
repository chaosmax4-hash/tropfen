// Tropfen Web (PWA) und Browser-Erweiterung: Text & Dateien ver-/entschlüsseln, Schlüsselbunde, Geräte-Sync –
// gleiche Formate wie Tropfen-App 3.9 und Discord-Plugin 1.4. Läuft komplett im Browser (offline-fähig).
import { Engine } from "../src/engine.js";
import { FP_VERSION, langHinweis } from "../src/core.js";
import { target as syncTarget, syncOnce } from "../src/syncnet.js";
import { pick as pickLang, languages, validLang, translateDom, zahl } from "../src/i18n.js";
import "../src/lang/index.js";
import * as Stego from "../src/stego.js";
import { estimateBits, strengthText } from "../src/staerke.js";
import { qrShow, qrTake, looksLike as looksLikeQR } from "../src/qrui.js";
import * as EXT from "../src/erweiterungen.js";
import { createLiveUI, LIVE_CSS } from "../src/liveui.js";
import { hilfeView, HILFE_CSS } from "../src/hilfeui.js";
import * as UPD from "../src/selfupdate.js";
import { Tresor, TresorZu } from "../src/tresor.js";
import { tresorUI } from "../src/tresorui.js";

const $ = (s, r = document) => r.querySelector(s);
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
const STD = { id: "std", name: "Standard (öffentlich)", s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55", kalender: null };
const GEN = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
const genSecret = n => Array.from({ length: n }, () => Array.from(crypto.getRandomValues(new Uint32Array(5)), x => GEN[x % GEN.length]).join("")).join("-");
const fold = s => (s || "").normalize("NFKC").toLocaleLowerCase();
const store = {
  get(k, d) { try { const v = localStorage.getItem("tropfen." + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("tropfen." + k, JSON.stringify(v)); } catch {} },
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
let stegoBtn = null;                                                // (32) Knopf „im Bild verstecken“ (für die Bild-Auswahl darunter)
const fmtSize = n => n >= 1 << 20 ? zahl(T, n / 1048576) + " MB" : n >= 1024 ? Math.round(n / 1024) + " KB" : n + " B";

export async function startApp(root, opts = {}) {
  const engine = new Engine(); await engine.start();
  let keyrings = [], cfg = {}, settings = store.get("settings", { stage: 3 }), ladeFehler = "", spaeter = false;
  // (3.9.7) Schlüsselbunde und Sync-Einstellungen auf Wunsch verschlüsselt (tresor.js). Web-App: Speicher dieser Seite; die
  // Erweiterung bringt ihre gemeinsame Ablage mit (ext-src/ablage.js)
  const ablage = opts.ablage || { laden: async k => store.get(k, null), speichern: async (k, v) => { localStorage.setItem("tropfen." + k, JSON.stringify(v)); },
    beobachten: f => addEventListener("storage", e => { if (/^tropfen\.(keyrings|tresor)$/.test(e.key || "")) f(e.key.slice(8)); }) };      // zweiter Tab
  const tresor = new Tresor({ engine, laden: ablage.laden, speichern: ablage.speichern, sitzung: ablage.sitzung, weitere: ablage.weitere });
  const gesperrt = () => tresor.zustand === "zu", offen = async () => { if (gesperrt()) throw new TresorZu(); };
  async function geheimLaden() {
    let kr = [], sy = {}; ladeFehler = "";
    try {
      if (await tresor.start() === "zu") ladeFehler = tresor.fehler;
      else { kr = await tresor.lesen("keyrings", []); sy = await tresor.lesen("sync", {}); }
    } catch (e) { ladeFehler = e.message; }
    keyrings = kr; cfg = sy;
  }
  await geheimLaden();
  const saveSettings = () => store.set("settings", settings);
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
        const fp = await engine.call("fingerprint", { s1_master: k.s1_master, s2_master: k.s2_master, s3_master: k.s3_master, s3_zusatzschluessel: k.s3_zusatzschluessel || "" });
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
  const all = () => [STD, ...keyrings], byId = id => all().find(k => k.id === id) || STD;
  const status = h("div", { class: "msg" }), say = (t, bad) => { status.className = "msg " + (bad ? "bad" : "ok"); status.textContent = T(t); };
  // (3.9.7, Grok C-23) rechnet etwas länger als eine Sekunde: Knopf „Abbrechen“ unter der Statuszeile (wie in der PC-App)
  const abbrKnopf = h("button", { class: "bad", hidden: true }, "Abbrechen"); let abbrT = 0;
  engine.onLauf = p => {
    clearTimeout(abbrT); abbrKnopf.hidden = true;
    if (p && engine.mode === "worker") { abbrKnopf.onclick = () => p.abbrechen(); abbrT = setTimeout(() => { abbrKnopf.hidden = false; }, 1000); }
  };
  const krSel = (val, withAuto) => h("select", {}, withAuto ? h("option", { value: "" }, "automatisch (alle probieren)") : null,
    all().map(k => h("option", { value: k.id, selected: val === k.id }, fpOf(k) ? `${k.name} · ${fpOf(k)}` : k.name)));
  const order = id => id ? [byId(id)] : [...keyrings, STD];
  async function decodeAny(text, krId) {
    let last = null;
    for (const kr of order(krId)) { try { const r = await engine.call("decode", text, kr, true); return { ...r, kr: kr.name }; } catch (e) { last = e; if (e.kind !== "auth" && e.kind !== undefined) break; } }
    throw last || new Error("Kein Schlüsselbund passt.");
  }
  async function decryptAny(data, krId) {
    let last = null;
    for (const kr of order(krId)) { try { const r = await engine.call("decryptFile", data, kr); return { ...r, kr: kr.name }; } catch (e) { last = e; if (e.kind !== "auth") break; } }
    throw last || new Error("Kein Schlüsselbund passt.");
  }
  // (Grok C-30) Prüfsumme/Prüfwert passen nicht: nur nach ausdrücklichem OK übernehmen
  const trotzdem = (name, warn) => confirm(`„${name}“: ${T(warn)}\n\n${T("Mit veränderten Schlüsseln wären neue Nachrichten für die Gegenstelle unlesbar – nur übernehmen, wenn du weißt, warum die Datei anders ist.")}\n\n${T("Trotzdem übernehmen?")}`);
  async function addKeyring(k, replaceId) {
    await offen();                                         // gesperrt: Meldung statt still verlieren
    k = { name: (k.name || "").trim().slice(0, 60), s1_master: k.s1_master, s2_master: k.s2_master, s3_master: k.s3_master, s3_zusatzschluessel: k.s3_zusatzschluessel || "", kalender: k.kalender || null };
    if (!k.name) throw new Error("Bitte einen Namen angeben.");
    k.fingerabdruck = await engine.call("fingerprint", k); k.fpv = FP_VERSION;     // (3.9.7, E4) langsam, im Worker
    const same = keyrings.find(x => x.id !== replaceId && fold(x.name) === fold(k.name));
    k.id = same ? same.id : replaceId || "k" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    keyrings = keyrings.filter(x => x.id !== k.id && x.id !== replaceId).concat(k).sort((a, b) => fold(a.name).localeCompare(fold(b.name)));
    await geheim("keyrings", keyrings); syncSoon(); return k;
  }
  let syncT = 0;
  const syncReady = () => cfg.auto && cfg.pw && ["gist", "repo", "server"].includes(cfg.art);
  function syncSoon() { if (syncReady()) { clearTimeout(syncT); syncT = setTimeout(() => runSync(true).catch(() => {}), 2500); } }
  async function runSync(silent, pw = cfg.pw) {
    const r = await syncOnce({ http, engine, cfg, keyrings, dev: cfg.dev, pw });
    keyrings = r.keyrings.sort((a, b) => fold(a.name).localeCompare(fold(b.name))); cfg.dev = r.dev; fpFill();
    if (r.gist_id) cfg.gist_id = r.gist_id; cfg.letzter = new Date().toLocaleString("de-DE"); save();
    if (!silent) draw();
    return r;
  }
  const syncMsg = st => `${st.neu} neu, ${st.geaendert} geändert, ${st.geloescht} gelöscht – ${st.eintraege} Schlüsselbunde auf allen Geräten.`;

  if (!opts.embedded) {                                  // (3.9) „Teilen → Tropfen“ (installierte Web-App, Android)
    const q = new URLSearchParams(location.search), shared = [q.get("text"), q.get("url")].filter(Boolean).join("\n");
    if (shared) { opts.text = shared; opts.tab = "text"; history.replaceState(null, "", location.pathname + "#text"); }
  }
  // (34) Einmal-QR: Link aus der Handy-Kamera (#qr1=…) oder eingefügt
  let qrUsed = store.get("qr_benutzt", []), qrPending = "";
  if (!opts.embedded && looksLikeQR(location.href)) { qrPending = location.href; history.replaceState(null, "", location.pathname + "#bunde"); opts.tab = "bunde"; }
  function qrBox() {
    const inp = h("input", { type: "text", placeholder: "Einmal-QR-Link einfügen …", value: qrPending, autocomplete: "off" });
    const code = h("input", { type: "text", placeholder: "Code zum QR (8 Zeichen)", style: "display:none", autocomplete: "off" });
    const run = async () => {
      if (!inp.value.trim()) return;
      try {
        const r = await qrTake({ engine, used: qrUsed, saveUsed: l => store.set("qr_benutzt", l), addKeyring, offen }, inp.value.trim(), code);
        if (r.needCode) return say("Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.", true);
        let k = r.k;
        if (r.warn) {                                  // (Grok C-30) verändert/beschädigt: nur nach Bestätigung
          qrPending = "";
          if (!trotzdem(r.k.name, r.warn)) return say(fill("„{0}“ nicht übernommen.", r.k.name), true);
          k = await addKeyring(r.k);
        }
        qrPending = ""; say(fill("„{0}“ übernommen ({1}).", k.name, k.fingerabdruck)); draw();
      } catch (e) { say(e.message, true); }
    };
    const el = h("div", { class: "row" }, inp, code, h("button", { class: "pri", onclick: run }, "QR übernehmen"));
    if (qrPending) setTimeout(run, 50);
    return el;
  }
  let tab = opts.tab || location.hash.slice(1) || "text", editK = null;
  const tabs = [["text", "Text"], ["datei", "Dateien"], ["live", "Live"], ["bunde", "Schlüsselbunde"], ["sync", "⟳ Sync"], ["hilfe", "Hilfe"], ["info", "Info"]];
  // (3.9.2) Live-Link (Ton) und Hilfe wie in App und Discord-Plugin – alle Plattformen haben alles
  if (!document.getElementById("trpf-css-live")) document.head.append(h("style", { id: "trpf-css-live" }, document.createTextNode(LIVE_CSS + HILFE_CSS)));
  const isExt = typeof chrome !== "undefined" && !!(chrome.runtime && chrome.runtime.id);
  const live = createLiveUI({ h, web: true, t: s => T(s), get tr() { return T; }, toast: (t, bad) => say(t, bad), download: (d, n) => download(d, n),
    allKeyrings: () => all(), krById: id => all().find(k => k.id === id), chanKr: () => null, curCid: () => "",
    addKeyring: k => addKeyring(k).then(r => { draw(); return r; }), getSettings: () => settings, saveSettings, stage: () => settings.stage || 3 });
  // (3.9.7) Erweiterung: Leiste „Auf dieser Website erlauben“ (ext-src/seiten.js) – unabhängig vom Rest neu gezeichnet
  const kopf = h("div", {}), kopfLaden = async () => { if (opts.leiste) { try { kopf.replaceChildren(await opts.leiste({ h, zeichnen: kopfLaden }) || ""); } catch (e) { console.warn("[Tropfen]", e); } } };
  let zuKnopf = null;
  function draw() {
    root.replaceChildren(kopf,
      h("nav", {}, tabs.map(([k, t]) => h("button", { class: tab === k ? "on" : "", onclick: () => { tab = k; editK = null; if (!opts.embedded) location.hash = k; draw(); } }, t))),
      gesperrt() && !spaeter && !["bunde", "sync"].includes(tab) ? schutzKarte(() => { spaeter = true; draw(); }) : "", view(), status, abbrKnopf);
    // Fenster über einer Website: „Schließen“ gleich oben neben dem Namen, nicht erst am Ende
    if (opts.schliessen) { zuKnopf?.remove(); (document.querySelector("header") || root).append(zuKnopf = h("button", { class: "zu", onclick: opts.schliessen }, "Schließen")); }
  }
  // (3.9.7) „Schützen…“: Schlüsselbunde auf diesem Gerät verschlüsseln, entsperren, Passwort … (gleiche Schritte wie in App und Plugin)
  const schutzUI = () => tresorUI({ h, T, tresor, download, pick, klassen: { hinweis: "note", warnung: "msg bad" },
    nachher: async () => { await geheimLaden(); fpFill(); if (ladeFehler) say(ladeFehler, true); if (syncReady()) runSync(true).catch(() => {}); } });
  const schutzKarte = weg => h("section", {}, h("h3", {}, "Gespeicherte Schlüsselbunde entsperren"), schutzUI().entsperren(draw, weg));
  /** Schlüsselbund zum Verschlüsseln: gewählt, sonst der erste eigene, sonst Standard. Gesperrt oder gelöscht → Fehler statt still „Standard“ */
  function krFuer(id) {
    if (gesperrt() && id !== "std") throw new TresorZu();
    const k = id ? all().find(x => x.id === id) : keyrings[0] || STD;
    if (!k) throw new Error("Dieser Schlüsselbund ist nicht mehr da – bitte einen anderen wählen.");
    return k;
  }
  function view() {
    const box = h("section", {});
    if (tab === "text") {
      const inp = h("textarea", { rows: 7, placeholder: "Text zum Verschlüsseln – oder Tropfen-Text zum Entschlüsseln einfügen", value: opts.text || "" });
      const out = h("textarea", { rows: 7, readOnly: true, placeholder: "Ergebnis" });
      const sel = krSel(settings.kr || "", true), st = h("select", { onchange: () => { settings.stage = +st.value; saveSettings(); } },
        [3, 2, 1].map(s => h("option", { value: s, selected: settings.stage === s }, s === 3 ? "S3 – höchste Sicherheit" : s === 2 ? "S2 – schnell, stark" : "S1 – nur Tarnung")));
      sel.onchange = () => { settings.kr = sel.value; saveSettings(); };
      const ein = h("div", {});
      if (opts.hinweis) box.append(h("div", { class: opts.hinweis.startsWith("Achtung") ? "msg bad" : "note" }, opts.hinweis));
      box.append(inp, ein, h("div", { class: "row" }, h("label", {}, "Schlüsselbund ", sel), h("label", {}, "Stufe ", st)),
        h("div", { class: "row" },
          h("button", { class: "pri", onclick: async () => {
            say("Verschlüssele …"); ein.replaceChildren();
            try { const kr = krFuer(sel.value), hw = []; out.value = await engine.call("encode", EXT.beforeEncrypt(exts, inp.value, hw), kr, +st.value);
              const lang = langHinweis(inp.value.length, out.value.length);
              say(fill("Verschlüsselt: S{0} mit „{1}“.", st.value, kr.name) + (kr === STD ? " " + T("Achtung: Standard-Schlüssel sind öffentlich.") : "") + [...hw, ...lang].map(x => " – " + T(x)).join(""), kr === STD || hw.length > 0);
              if (opts.einsetzen) {                       // Fenster über einer Website: Schwaches nicht ungefragt in ihr Feld setzen
                const schwach = kr === STD ? "Die Standard-Schlüssel sind öffentlich – jeder mit Tropfen kann das lesen." : +st.value === 1 ? "Stufe 1 ist nur Tarnung, keine echte Verschlüsselung." : "";
                if (schwach) ein.replaceChildren(h("div", { class: "msg bad" }, "Noch nicht im Feld der Website."), h("div", { class: "msg bad" }, schwach), h("button", { onclick: () => opts.einsetzen(out.value) }, "Trotzdem einsetzen")); else await opts.einsetzen(out.value);
              } }
            catch (e) { say(e.message, true); }
          } }, "Verschlüsseln"),
          h("button", { onclick: async () => {
            say("Entschlüssele …");
            try { const r = await decodeAny(inp.value, sel.value), hw = []; out.value = EXT.afterDecrypt(exts, r.plain, hw); say(`Entschlüsselt: S${r.stage} · ${r.kr}` + hw.map(x => " – " + T(x)).join(""), hw.length > 0); }
            catch (e) { out.value = ""; say(e.kind === "auth" ? "Kein Schlüsselbund passt." : e.message, true); }
          } }, "Entschlüsseln"),
          h("button", { onclick: () => { navigator.clipboard?.writeText(out.value); say("Kopiert."); } }, "Kopieren"),
          h("button", { onclick: async () => {
            try { inp.value = await navigator.clipboard.readText(); } catch { return say("Zwischenablage nicht lesbar – bitte einfügen (Strg+V).", true); }
            say("Entschlüssele …");
            try { const r = await decodeAny(inp.value, sel.value), hw = []; out.value = EXT.afterDecrypt(exts, r.plain, hw); say(`Entschlüsselt: S${r.stage} · ${r.kr}` + hw.map(x => " – " + T(x)).join(""), hw.length > 0); }
            catch (e) { out.value = ""; say(e.kind === "auth" ? "Kein Schlüsselbund passt." : e.message, true); }
          } }, "Aus Zwischenablage entschlüsseln")), out);
    } else if (tab === "datei") {
      const sel = krSel("", true), res = h("div", {});
      box.append(h("h3", {}, "Entschlüsseln (.trpf)"), h("button", { class: "pri", onclick: async () => {
          const [f] = await pick(".trpf,*/*"); if (!f) return; say(`Entschlüssele ${f.name} …`);
          try {
            let bytes = new Uint8Array(await f.arrayBuffer());
            if (Stego.isPng(bytes)) { const hid = await engine.call("stegoExtract", bytes); if (!hid) throw new Error("In diesem Bild ist keine Tropfen-Datei versteckt."); bytes = hid; }   // (32)
            const r = await decryptAny(bytes, sel.value);
            const url = URL.createObjectURL(new Blob([r.data], { type: r.typ || "application/octet-stream" }));
            res.replaceChildren(h("p", {}, fill("Entschlüsselt: {0} ({1}, S{2}, „{3}“) ", r.name, fmtSize(r.data.length), r.stage, r.kr), dragOut(h("a", { href: url, download: r.name }, "Speichern"), r.name, r.typ, r.data)),
              /^image\//.test(r.typ) ? h("img", { src: url, style: "max-width:100%" }) : /^video\//.test(r.typ) ? h("video", { src: url, controls: true, style: "max-width:100%" })
              : /^audio\//.test(r.typ) ? h("audio", { src: url, controls: true }) : /^text\//.test(r.typ) && r.data.length < 200000 ? h("pre", {}, new TextDecoder().decode(r.data)) : null);
            say("Fertig.");
          } catch (e) { say(e.kind === "auth" ? "Kein Schlüsselbund passt." : e.message, true); }
        } }, ".trpf wählen …"),
        h("h3", {}, "Verschlüsseln"), h("label", {}, "Schlüsselbund ", sel),
        h("div", { class: "row" }, h("button", { onclick: async () => {
          const files = await pick("*/*", true); if (!files.length) return;
          let kr; try { kr = krFuer(sel.value); } catch (e) { return say(e.message, true); }
          const stg = Math.max(2, settings.stage || 3);
          for (const f of files) {
            say(`Verschlüssele ${f.name} (S${stg}) …`);
            try { const enc = await engine.call("encryptFile", new Uint8Array(await f.arrayBuffer()), f.name, stg, kr); download(enc, f.name + ".trpf"); say(`${f.name}.trpf gespeichert (${fmtSize(enc.length)}).`); }
            catch (e) { say(e.message, true); return; }
          }
        } }, "Dateien wählen & verschlüsseln …"),
        h("button", { onclick: async () => {
          const files = await new Promise(res => { const i = h("input", { type: "file", webkitdirectory: true, multiple: true, style: "position:fixed;left:-9999px;top:0", onchange: () => { res([...i.files]); i.remove(); } }); document.body.append(i); i.click(); });
          if (!files.length) return;
          let kr; try { kr = krFuer(sel.value); } catch (e) { return say(e.message, true); }
          const stg = Math.max(2, settings.stage || 3);
          const top = (files[0].webkitRelativePath || files[0].name).split("/")[0] || "Ordner";
          say(fill("{0}: {1} Dateien packen …", top, files.length));
          try {
            const dirs = new Set(); for (const f of files) { const p = (f.webkitRelativePath || f.name).split("/"); for (let i = 1; i < p.length; i++) dirs.add(p.slice(0, i).join("/")); }
            const list = []; for (const f of files) list.push({ path: f.webkitRelativePath || f.name, data: new Uint8Array(await f.arrayBuffer()), mtime: f.lastModified / 1000 });
            const tar = await engine.call("tarBuild", list, [...dirs].sort().map(p => ({ path: p })));
            say(fill("Verschlüssele {0} ({1}, S{2}) …", top, fmtSize(tar.length), stg));
            const enc = await engine.call("encryptFile", tar, top + ".tar", stg, kr, { compress: false, typ: "Ordner (tar)", metaExtra: { ordner: true, dateien: files.length } });
            download(enc, top + ".trpf"); say(fill("Ordner „{0}“ → {1}.trpf ({2} Dateien, {3}). Die Tropfen-App packt ihn beim Entschlüsseln wieder aus.", top, top, files.length, fmtSize(enc.length)));
          } catch (e) { say(e.message, true); }
        } }, "Ordner wählen & verschlüsseln …")),
        h("h3", {}, "Im Bild verstecken"),
        h("p", { class: "note" }, "Die Datei wird verschlüsselt und unsichtbar in ein Foto eingebaut (JPG, PNG, WebP … – das Ergebnis ist ein PNG; zu kleine Bilder werden vergrößert). Im Chat sieht man nur ein Foto. Öffnen: oben bei „Entschlüsseln“ das Bild wählen."),
        stegoBtn = h("button", { onclick: async () => {
          const [f] = await pick("*/*"); if (!f) return;
          // zweite Auswahl über eigene Knöpfe (Browser öffnen eine Dateiauswahl nur direkt nach einem Klick)
          const cov = await new Promise(res => {
            const row = h("div", { class: "row" },
              h("button", { class: "pri", onclick: async () => { const [c] = await pick("image/*"); row.remove(); res(c || null); } }, "Tarn-Bild wählen …"),
              h("button", { onclick: () => { row.remove(); res(null); } }, "Ohne eigenes Bild (Farbbild)"));
            say(`${f.name}: jetzt das Tarn-Bild wählen (Foto, JPG, PNG …) – oder ohne eigenes Bild.`);
            stegoBtn.after(row);
          });
          const stg = Math.max(2, settings.stage || 3);
          try {
            const kr = krFuer(sel.value);
            say(`Verschlüssele ${f.name} (S${stg}) …`);
            const enc = await engine.call("encryptFile", new Uint8Array(await f.arrayBuffer()), f.name, stg, kr);
            const img = cov ? await Stego.imageFromFile(new Uint8Array(await cov.arrayBuffer()), cov.type) : null;
            const png = await engine.call("stegoEmbed", img, enc), name = cov ? cov.name.replace(/\.[^.]+$/, "") + ".png" : "bild.png";
            download(png, name, "image/png"); say(`${f.name} im Bild ${name} versteckt (${fmtSize(png.length)}).`);
          } catch (e) { say(e.message, true); }
        } }, "Datei wählen & im Bild verstecken …"), res);
    } else if (tab === "bunde") {
      if (gesperrt()) { box.append(schutzKarte()); return box; }
      if (editK && editK.schutz) {
        box.append(h("h3", {}, "Gespeicherte Schlüsselbunde schützen"), schutzUI().schutz(), h("div", { class: "row" }, h("button", { onclick: () => { editK = null; draw(); } }, "← Zurück")));
        return box;
      }
      if (editK && editK.qr) {
        box.append(h("h3", {}, "▦ Einmal-QR – " + editK.qr.name), qrShow({ h, T, engine, onError: e => say(e.message, true) }, editK.qr),
          h("div", { class: "row" }, h("button", { onclick: () => { editK = null; draw(); } }, "← Zurück")));
        return box;
      }
      if (editK) {
        const k = editK === "neu" ? {} : editK, f = {};
        const gewuerfelt = new Set();                            // (3.9.7) Stärke wie in der App (vorsichtig geschätzt)
        const field = (key, label) => {
          f[key] = h("input", { type: key === "name" ? "text" : "password", value: k[key] || "", autocomplete: "off" });
          if (key === "name") return h("label", {}, label, f[key]);
          const anz = h("small", { class: "hint" });
          f[key]._staerke = () => {
            const v = f[key].value;
            if (!v || /^(hex|datei):/i.test(v.trim())) { anz.textContent = ""; return; }
            const [t, lvl] = strengthText(estimateBits(v, gewuerfelt.has(v)));
            anz.textContent = T(t); anz.style.color = lvl === "err" ? "#e5484d" : lvl === "warn" ? "#d9a400" : "#3fb950";
          };
          f[key].addEventListener("input", f[key]._staerke); f[key]._staerke();
          return h("label", {}, label, f[key], anz);
        };
        box.append(h("h3", {}, editK === "neu" ? "Neuer Schlüsselbund" : `„${k.name}“ bearbeiten`), field("name", "Name (Person/Gruppe)"),
          field("s1_master", "Master S1"), field("s2_master", "Master S2"), field("s3_master", "Master S3"), field("s3_zusatzschluessel", "Zusatzschlüssel S3"),
          h("div", { class: "row" },
            h("button", { onclick: () => {
              f.s1_master.value = genSecret(6); f.s2_master.value = genSecret(6); f.s3_master.value = genSecret(9); f.s3_zusatzschluessel.value = genSecret(9);
              for (const x of ["s1_master", "s2_master", "s3_master", "s3_zusatzschluessel"]) { gewuerfelt.add(f[x].value); f[x]._staerke(); }
            } }, "Zufällig"),
            h("button", { class: "pri", onclick: async () => {
              try { const n = await addKeyring(Object.fromEntries(Object.entries(f).map(([a, b]) => [a, b.value])), k.id); editK = null; say(`„${n.name}“ gespeichert (${n.fingerabdruck}).`); draw(); }
              catch (e) { say(e.message, true); }
            } }, "Speichern"), h("button", { onclick: () => { editK = null; draw(); } }, "Abbrechen")));
        return box;
      }
      box.append(h("div", { class: "row" }, h("button", { class: "pri", onclick: () => { editK = "neu"; draw(); } }, "+ Neu"),
        h("button", { onclick: async () => {
          let n = 0;
          for (const file of await pick(".json,application/json", true)) {
            try {
              const k = await engine.call("bundleParse", await file.text(), file.name.replace(/\.json$/i, ""));
              if (k.warn && !trotzdem(k.name, k.warn)) { say(fill("„{0}“ nicht übernommen.", k.name), true); continue; }   // (C-30)
              await addKeyring(k); n++;
            } catch (e) { say(`${file.name}: ${T(e.message)}`, true); }
          }
          if (n) { say(`${n} Schlüsselbund(e) importiert.`); draw(); }
        } }, "Importieren (.json) …")),
        h("ul", { class: "list" }, h("li", {}, h("b", {}, STD.name), h("span", { class: "fp" }, "öffentlich – nur Tarnung")),
          keyrings.map(k => h("li", {}, h("b", {}, k.name), h("span", { class: "fp" }, fpOf(k) || "…"),
            h("button", { onclick: () => { editK = k; draw(); } }, "Bearbeiten"),
            h("button", { title: "Einmal-QR: Schlüsselbund per Kamera an ein anderes Gerät geben", onclick: () => { editK = { qr: k }; draw(); } }, "▦ QR"),
            h("button", { onclick: async () => download(new TextEncoder().encode(await engine.call("bundleToJson", k)), (k.name || "bund").replace(/[^\w.-]+/g, "_") + ".json", "application/json") }, "Exportieren"),
            h("button", { class: "bad", onclick: () => { if (!confirm(`„${k.name}“ löschen?`)) return; keyrings = keyrings.filter(x => x !== k); save(); syncSoon(); draw(); } }, "Löschen")))),
        qrBox(),
        h("p", { class: "note" }, "Schlüsselbunde liegen nur in diesem Browser. Mit „⟳ Sync“ auf allen Geräten gleich halten."),
        h("div", { class: "row" }, h("span", { class: "note" }, "Gespeicherte Schlüsselbunde:", " ", schutzUI().zustandText()), h("button", { onclick: () => { editK = { schutz: true }; draw(); } }, "Schützen…")));
    } else if (tab === "live") {
      if (opts.embedded && isExt) {                      // Erweiterung: Mikrofon geht nur in einem eigenen Tab
        box.append(h("h3", {}, "Live-Link (Ton)"),
          h("p", {}, "Text, Dateien und Sprachnachrichten verschlüsselt über Ton – mit der Tropfen-App, dem Discord-Plugin oder der Web-App. Schlüsseltausch quantensicher (X25519 + ML-KEM-1024)."),
          h("p", { class: "note" }, "Das Mikrofon darf die Erweiterung nur in einem eigenen Tab benutzen."),
          h("button", { class: "pri", onclick: () => { window.open(chrome.runtime.getURL("panel.html#live"), "_blank"); } }, "Live in eigenem Tab öffnen"));
      } else live.mount(box);
    } else if (tab === "hilfe") {
      box.append(hilfeView(h, T.lang || "de"));
    } else if (tab === "sync") {
      if (gesperrt()) { box.append(schutzKarte()); return box; }
      const z = cfg, inp = (v, ph, type = "text") => h("input", { type, value: v || "", placeholder: ph || "", autocomplete: "off" });
      const ART = [["gist", "Privater GitHub-Gist"], ["repo", "Privates GitHub-Repository"], ["server", "Eigener Sync-Server"], ["datei", "Nur Datei (exportieren / importieren)"]];
      const art = h("select", {}, ART.map(([k, l]) => h("option", { value: k, selected: (z.art || "gist") === k }, l)));
      const token = inp(z.token, "Token", "password"), gid = inp(z.gist_id, "leer = neu anlegen"), repo = inp(z.repo, "besitzer/name"),
        url = inp(z.url, "https://sync.example.org/name"), pw = inp(z.pw, "auf allen Geräten gleich", "password");
      const keep = h("input", { type: "checkbox", checked: !!z.pw }), auto = h("input", { type: "checkbox", checked: !!z.auto });
      const rows = { gist: [h("label", {}, "GitHub-Token ", token), h("label", {}, "Gist-ID ", gid)], repo: [h("label", {}, "GitHub-Token ", token), h("label", {}, "Repository ", repo)],
        server: [h("label", {}, "Adresse ", url), h("label", {}, "Token ", token)], datei: [] };
      const fields = h("div", {}); const show = () => fields.replaceChildren(...rows[art.value]); art.onchange = show; show();
      const keepCfg = () => { Object.assign(cfg, { art: art.value, token: token.value.trim(), gist_id: gid.value.trim(), repo: repo.value.trim(), url: url.value.trim(), auto: auto.checked });
        if (keep.checked && pw.value) cfg.pw = pw.value; else delete cfg.pw; save(); };
      box.append(h("p", { class: "note" }, "Ein verschlüsselter Tresor für PC, Handy, Discord und Browser. Am Ablageort liegen nur verschlüsselte Daten (Argon2id + XChaCha20-Poly1305)."),
        h("label", {}, "Ablageort ", art), fields, h("label", {}, "Sync-Passwort ", pw),
        h("label", {}, keep, " Passwort in diesem Browser merken"), h("label", {}, auto, " automatisch abgleichen (beim Öffnen und nach Änderungen)"),
        h("div", { class: "row" },
          h("button", { class: "pri", onclick: async () => {
            keepCfg(); if (art.value === "datei") return say("Bei „Nur Datei“ Exportieren/Importieren nehmen.", true);
            say("Gleiche ab …"); try { const r = await runSync(true, pw.value); say("✓ " + syncMsg(r.stats)); gid.value = cfg.gist_id || ""; } catch (e) { say("Achtung: " + e.message, true); }
          } }, "⟳ Jetzt abgleichen"),
          h("button", { onclick: async () => { keepCfg(); if (!pw.value) return say("Sync-Passwort fehlt.", true);
            try { const r = await engine.call("sync_export", keyrings, cfg.dev, pw.value); cfg.dev = r.dev; save(); download(r.blob, "tropfen-sync.trps"); say("✓ tropfen-sync.trps gespeichert."); } catch (e) { say(e.message, true); } } }, "Tresor exportieren"),
          h("button", { onclick: async () => { keepCfg(); if (!pw.value) return say("Sync-Passwort fehlt.", true);
            const [f] = await pick(".trps,*/*"); if (!f) return;
            try { const r = await engine.call("sync_run", keyrings, cfg.dev, [new Uint8Array(await f.arrayBuffer())], pw.value); keyrings = r.keyrings; cfg.dev = r.dev; save(); fpFill(); say("✓ " + syncMsg(r.stats)); } catch (e) { say(e.message, true); } } }, "Tresor importieren")),
        h("p", { class: "note" }, cfg.letzter ? "Zuletzt abgeglichen: " + cfg.letzter : ""));
    } else {
      box.append(h("h3", {}, "Tropfen Web"),
        h("p", {}, "Alles läuft in deinem Browser – nichts wird an einen Server geschickt (außer beim Sync an den Ablageort, den du wählst, und dort nur verschlüsselt). Funktioniert auch offline, wenn die Seite einmal geladen war; „Zum Startbildschirm hinzufügen“ installiert sie wie eine App."),
        h("p", {}, "Gleiche Formate wie die neueste Tropfen-App (PC/Android) und das neueste Discord-Plugin: Text S1/S2/S3, Dateien .trpf, Schlüsselbunde .json, Sync-Tresor .trps, Live-Link über Ton."),
        h("p", { class: "note" }, "Hinweise: Standard-Schlüssel sind öffentlich (nur Tarnung). Die Verschlüsselung ist geprüft, aber nicht unabhängig auditiert – keine Gewähr (MIT-Lizenz). Live-Funk/Direktverbindung über Ton: Tab „Live“."),
        h("p", {}, h("a", { href: "https://github.com/chaosmax4-hash/tropfen" }, "Quelltext & Downloads auf GitHub")));
      const lg = h("select", { onchange: () => { settings.lang = lg.value; saveSettings(); location.reload(); } },
        [["auto", "automatisch (wie der Browser)"], ...Object.entries(languages(customLangs))].map(([v, n]) => h("option", { value: v, selected: (settings.lang || "auto") === v }, n)));
      const lgFile = h("input", { type: "file", accept: ".json,application/json", style: "display:none", onchange: async () => {
        try {
          const d = JSON.parse(await lgFile.files[0].text());
          if (!validLang(d) || !d.sprache) throw new Error("Das ist keine Tropfen-Sprachdatei.");
          const c = String(d.sprache).toLowerCase().slice(0, 12); customLangs[c] = d; store.set("sprachen", customLangs);
          settings.lang = c; saveSettings(); location.reload();
        } catch (e) { say(e.message, true); }
      } });
      const extFile = h("input", { type: "file", accept: ".json,application/json", style: "display:none", onchange: async () => {
        try { const o = JSON.parse(await extFile.files[0].text()); const e = EXT.parse(o); extRaw = extRaw.filter(x => x.id !== e.id).concat(o); store.set("erweiterungen", extRaw); loadExts(); say(`Erweiterung „${e.name}“ geladen.`); draw(); }
        catch (e) { say(e.message, true); }
      } });
      box.append(h("h3", {}, "Erweiterungen"), h("ul", { class: "list" }, exts.map(e => h("li", {}, h("b", {}, e.name + (e.version ? " " + e.version : "")), h("span", { class: "fp" }, e.beschreibung),
          h("button", { class: "bad", onclick: () => { extRaw = extRaw.filter(x => x.id !== e.id); store.set("erweiterungen", extRaw); loadExts(); draw(); } }, "Entfernen")))),
        h("div", { class: "row" }, h("button", { onclick: () => extFile.click() }, "Erweiterung laden …"), extFile));
      if (isExt) box.append(h("h3", {}, "Discord im Browser"),
        h("p", {}, "Auf discord.com startet Tropfen mit dieser Erweiterung von selbst – wie das Discord-Plugin: Schloss neben dem Chat-Feld, Nachrichten und Anhänge werden automatisch entschlüsselt, Rechtsklick auf das Schloss öffnet das Panel. Die Schlüsselbunde hier gelten auch dort."));
      // (3.9.7) Laufwerke verschlüsseln gibt es nur in der App am PC – hier erklären, wo und wie
      box.append(h("h3", {}, "Laufwerke verschlüsseln (wie BitLocker)"),
        h("p", {}, "Ganze Festplatten, USB-Sticks, einzelne Ordner oder Container – jeder Sektor geht durch S1 → S2 → S3, vorhandene Daten bleiben erhalten, auch über oder unter BitLocker. Das geht in der Tropfen-App am PC (Knopf „Laufwerke verschlüsseln…“): Windows alles, Linux Container und Ordner. Browser und Discord dürfen keine Laufwerke einbinden. Alles Weitere: Hilfe, Kapitel 6."));
      if (opts.abschnitt) { const s = h("div", {}), neu = () => opts.abschnitt({ h, zeichnen: () => { neu(); kopfLaden(); } }).then(x => s.replaceChildren(x), e => console.warn("[Tropfen]", e)); box.append(s); neu(); }
      if (isExt) box.append(h("h3", {}, "⟳ Updates"), updBox());
      box.append(h("h3", {}, "Sprache / Language"), h("div", { class: "row" }, lg, h("button", { onclick: () => lgFile.click() }, "Sprachdatei laden …"), lgFile));
    }
    return box;
  }
  // (3.9.4) Immer aktuell. Web-App: lädt immer zuerst die neueste Fassung vom Netz; ist während der Benutzung eine neue
  // erschienen, wird sie beim nächsten Wegschalten (Tab im Hintergrund, kein Live) still aktiviert.
  // Erweiterung: schaut alle 6 h im GitHub-Release nach; entpackte Erweiterungen kann der Browser nicht selbst ersetzen –
  // dann ein Hinweis mit direktem Download.
  let extUpd = store.get("upd_ext", null);
  function updBox() {
    const mine = (chrome.runtime.getManifest && chrome.runtime.getManifest().version) || "?";
    if (!extUpd || UPD.vcmp(extUpd.ver, mine) <= 0)
      return h("div", {}, h("p", { class: "note" }, `Erweiterung ${mine} – aktuell. Tropfen schaut alle 6 Stunden bei GitHub nach neuen Versionen.`),
        h("p", { class: "note" }, "Immer aktuell: Lade die Erweiterung aus dem Ordner „Browser-Erweiterung“, den die Tropfen-App pflegt (neben Tropfen.pyw bzw. %LOCALAPPDATA%\\Tropfen\\Browser-Erweiterung) – dann ist jede neue Version beim nächsten Browser-Start da."));
    return h("div", {}, h("p", {}, `Neue Version ${extUpd.ver} der Erweiterung ist da (installiert: ${mine}).`),
      h("div", { class: "row" }, extUpd.ce ? h("a", { href: extUpd.ce, target: "_blank" }, "Chrome/Edge laden") : null, " ", extUpd.ff ? h("a", { href: extUpd.ff, target: "_blank" }, "Firefox laden") : null),
      h("p", { class: "note" }, "Aus dem Ordner „Browser-Erweiterung“ der Tropfen-App geladen? Dann ist sie schon da – Browser neu starten (oder chrome://extensions → ⟳)."),
      h("p", { class: "note" }, "Browser lassen eine selbst geladene Erweiterung nicht automatisch ersetzen: Zip entpacken, den alten Ordner damit überschreiben, dann unter chrome://extensions bei Tropfen „Neu laden“ (Firefox: neu laden). Schlüsselbunde bleiben erhalten."));
  }
  async function updCheck() {
    if (isExt) {
      const last = store.get("upd_zeit", 0);
      if (Date.now() - last < UPD.INTERVAL) return;
      store.set("upd_zeit", Date.now());
      try {
        const rel = await UPD.latestRelease(http), a = UPD.assetLike(rel, /^Tropfen-Browser-Erweiterung-[\d.]+-chrome-edge\.zip$/);
        if (!a) return;
        const ver = /-([\d.]+)-chrome-edge/.exec(a.name)[1], ff = UPD.assetLike(rel, /^Tropfen-Browser-Erweiterung-[\d.]+-firefox\.zip$/);
        extUpd = { ver, ce: a.browser_download_url, ff: ff && ff.browser_download_url }; store.set("upd_ext", extUpd);
        if (UPD.vcmp(ver, chrome.runtime.getManifest().version) > 0) say(`Neue Version ${ver} der Erweiterung – siehe Info.`);
      } catch {}
    } else if (!opts.embedded && navigator.serviceWorker) {
      try {
        const t = await (await fetch("sw.js", { cache: "no-store" })).text();
        if (updCheck.sw == null) { updCheck.sw = t; return; }
        if (t !== updCheck.sw) { updCheck.neu = true; const r = await navigator.serviceWorker.getRegistration(); r && r.update(); }
      } catch {}
    }
  }
  if (!opts.embedded || isExt) {
    setTimeout(updCheck, 4000); setInterval(updCheck, isExt ? UPD.INTERVAL : 3600 * 1000);
    document.addEventListener("visibilitychange", () => { if (updCheck.neu && document.hidden && !live.running) location.reload(); });
  }
  draw(); kopfLaden(); if (ladeFehler) say(ladeFehler, true);
  fpFill();                                                    // (3.9.7, E4) ältere Fingerabdrücke im Hintergrund neu
  if (ablage.beobachten) ablage.beobachten(async k => {        // Erweiterung: Tropfen auf discord.com (oder ein zweites Fenster) hat etwas geändert
    if (k === "tresor_sitzung" && !(await ablage.sitzung.laden())) await tresor.sperren();
    if (!["keyrings", "tresor", "tresor_sitzung"].includes(k)) return;
    const vorher = JSON.stringify([tresor.zustand, keyrings]); await geheimLaden();
    if (JSON.stringify([tresor.zustand, keyrings]) !== vorher && ["bunde", "sync"].includes(tab) && !editK) draw();
  });
  if (syncReady()) runSync(false).then(r => say("⟳ Sync: " + syncMsg(r.stats))).catch(e => say("Sync: " + e.message, true));
  return { engine, get keyrings() { return keyrings; }, draw, setTab: t => { tab = t; draw(); } };
}
