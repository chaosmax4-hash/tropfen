// (3.9.7) Rahmen der Erweiterung in Messengern (chats.js): „kern“ (unsichtbar, rechnet), „lesen“ (Klartext einer Nachricht), „schreiben“ (eigene
// Schreibzeile). Welche Rolle und welcher Text, sagt der Hintergrund – nur gegen die Einmal-Marke unserer chats.js. Ohne sie (eine Website baut den
// Rahmen selbst ein) bleibt er leer. Die Rahmen einer Seite reden über einen eigenen Kanal, dessen Name (raum) die Website nicht kennt.
import { DEFAULT_KEYS, zusatzSatz } from "../src/core.js"; import { Engine } from "../src/engine.js"; import { pick } from "../src/i18n.js"; import { Tresor } from "../src/tresor.js"; import { Signaturen } from "../src/signaturen.js"; import { dateiLesen } from "../src/helfer.js";
import { ausWahl, datum } from "../src/angaben.js"; import { gueltigFeld } from "../src/angabenui.js"; import { einmalSpeicher } from "../src/einmal.js"; import * as A from "./ablage.js"; import "../src/lang/index.js";
const marke = new URLSearchParams(location.search).get("m") || "", melden = m => chrome.runtime.sendMessage({ ...m, marke }).catch(() => null), WAHL = "tropfen.chat", S = chrome.storage.local;
const STD = { id: "std", name: "Standard (öffentlich bekannt)", ...DEFAULT_KEYS }, holen = async k => (await S.get(k).catch(() => ({})))[k];
let T = s => s, kanal = null;
const fill = (tpl, ...v) => v.reduce((s, x, i) => s.split(`{${i}}`).join(String(x)), T(tpl));
function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag); for (const [k, v] of Object.entries(props)) if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (k in e) e[k] = v; else e.setAttribute(k, v);
  for (const c of kids.flat()) if (c != null && c !== false) e.append(c); return e;
}
/** Höhe des Inhalts an chats.js melden, bei jeder Änderung */
function hoeheMelden(e) { let alt = 0; const f = () => { const n = Math.ceil(e.getBoundingClientRect().height); if (n && n !== alt) { alt = n; melden({ tropfen: "hoehe", h: n }); } }; new ResizeObserver(f).observe(e); f(); }

// ---------------------------------------------------------------- Kern: eine Rechenmaschine je Seite
async function kernRolle() {
  const engine = new Engine(), tresor = new Tresor({ engine, laden: k => A.laden("panel", k), speichern: (k, v) => A.speichern("panel", k, v), sitzung: A.sitzung, weitere: ["dc_sync"] });
  let bunde = [], zu = false; const da = new Map(), MAX = 500, sig = new Signaturen({ tresor, engine });      // Geheimtext → {klar, stufe, bund, wer: [kurz, Art, ganzer Satz]|null}
  const wer = e => (e ? [...sig.kurz(e, { T, fill }), sig.satz(e, { T, fill })[0]] : null), ich = an => (an ? sig.geheim : null);
  const laden = async () => { try { zu = await tresor.start() === "zu"; bunde = zu ? [] : await tresor.lesen("keyrings", []); } catch { zu = true; bunde = []; } await sig.laden(); if (zu) da.clear(); };
  const merken = (code, x) => { da.set(code, x); if (da.size > MAX) da.delete(da.keys().next().value); };
  const strip = k => ({ name: k.name, s1_master: k.s1_master, s2_master: k.s2_master, s3_master: k.s3_master, s3_zusatzschluessel: k.s3_zusatzschluessel || "", kalender: k.kalender || null, ...(k.merk ? { merk: k.merk } : {}) });
  const einmal = einmalSpeicher({ laden: () => A.laden("panel", "einmal"), speichern: v => A.speichern("panel", "einmal", v) }), SCHON = "Einmal-Nachricht – auf diesem Gerät schon geöffnet.";
  await engine.start(() => new Worker("worker.js")); await A.umzug(); await laden(); let zuletzt = "";
  const tun = {
    /** zeigen: Eine Einmal-Nachricht wirklich öffnen – ohne das sagt die Antwort nur, dass es eine ist */
    async auf({ code, zeigen = false }) {
      const alt = da.get(code); if (alt && !(alt.bis && Date.now() >= alt.bis)) return alt; da.delete(code); if (zu) return { zu: true };
      const reihe = [...bunde.filter(k => k.id === zuletzt), ...bunde.filter(k => k.id !== zuletzt), STD], t = bunde.length > 1 ? await engine.call("merk", "text", code, reihe.map(strip)).catch(() => -1) : -1;      // steht darin, welcher es ist
      for (const k of t >= 0 ? [reihe[t]] : reihe) {
        try {
          const r = await engine.call("decode", code, strip(k), false), x = { klar: r.plain, stufe: r.stage, bund: k === STD ? T(STD.name) : k.name, wer: wer(r.unterschrift), bis: r.angaben.bis || 0 }; zuletzt = k.id;
          if (!r.einmalId) { merken(code, x); return x; }
          await einmal.laden(); if (einmal.schon(r.einmalId)) return { grund: SCHON };
          if (!zeigen) return { einmal: true, stufe: x.stufe, bund: x.bund }; await einmal.oeffnen(r); return x;
        }
        catch (e) { if (e.kind !== "auth") return { grund: e.message }; }
      }
      return { grund: "Kein Schlüsselbund passt." };
    },
    liste() { return { zu, bunde: [...bunde.map(k => ({ id: k.id, name: k.name })), { id: "std", name: T(STD.name) }] }; },
    async verschluesseln({ text, kr, stufe, grenze, zusatz, unterschreiben, gueltig }) {
      if (zu) return { zu: true }; const k = [...bunde, STD].find(x => x.id === kr); if (!k) return { grund: "Dieser Schlüsselbund ist nicht mehr da – bitte einen anderen wählen." };
      const ang = ausWahl(gueltig || "immer"), t = await engine.call("encodeParts", text, strip(k), stufe, grenze, zusatz, ich(unterschreiben), ang), eigene = ich(unterschreiben) ? wer({ pk: sig.pk, kennung: sig.kennungen[sig.pk], zeit: Date.now(), ok: true }) : null;
      for (const x of t) merken(x.code.replace(/\s+/g, ""), { klar: x.plain, stufe, bund: k === STD ? T(STD.name) : k.name, wer: eigene, bis: ang.bis || 0 });
      return { codes: t.map(x => x.code) };
    },
    async datei({ data, name, kr, zusatz, unterschreiben, gueltig }) { if (zu) return { zu: true }; const k = [...bunde, STD].find(x => x.id === kr); return k ? { trpf: await engine.call("encryptFile", data, name, strip(k), { zusatz, unterschrift: ich(unterschreiben), angaben: ausWahl(gueltig || "immer") }) } : { grund: "Dieser Schlüsselbund ist nicht mehr da – bitte einen anderen wählen." }; },
  };
  kanal.onmessage = async ({ data: m }) => {
    if (!m || m.an !== "kern" || !Object.hasOwn(tun, m.was)) return;
    let r; try { r = await tun[m.was](m); } catch (e) { r = { grund: e.message }; } kanal.postMessage({ an: m.von, nr: m.nr, r });
  };
  A.beobachten("panel", async k => { if (["keyrings", "tresor", "tresor_sitzung", "unterschriften"].includes(k)) { if (k === "unterschriften") da.clear(); if (k === "tresor_sitzung" && !(await A.sitzung.laden())) await tresor.sperren(); await laden(); kanal.postMessage({ an: "alle", was: "neu" }); } });
  kanal.postMessage({ an: "alle", was: "neu" });
}
/** Frage an den Kern; er startet vielleicht gerade noch – dann fragt der Rahmen noch einmal, sobald er sich meldet. */
const frager = beiNeu => {
  const ich = Math.random().toString(36).slice(2), offen = new Map(); let nr = 0;
  kanal.onmessage = ({ data: m }) => { if (!m) return; if (m.an === "alle") { for (const o of offen.values()) kanal.postMessage(o.m); if (beiNeu) beiNeu(); } else if (m.an === ich && offen.has(m.nr)) { const o = offen.get(m.nr); offen.delete(m.nr); o.res(m.r); } };
  return (was, x = {}) => new Promise(res => { const m = { an: "kern", von: ich, nr: ++nr, was, ...x }; offen.set(nr, { res, m }); kanal.postMessage(m); });
};

// ---------------------------------------------------------------- lesen
const GESPERRT = "Schlüsselbunde sind gesperrt: auf das Tropfen-Symbol im Browser klicken und entsperren.";
function lesenRolle(d) {
  const k = h("div", { className: "lesen warten" }, T("Entschlüssele …")); document.body.append(k); if (d.farbe) document.body.style.color = d.farbe; if (d.schrift) document.body.style.fontSize = d.schrift; hoeheMelden(k);
  let fertig = false; const frage = frager(() => { if (!fertig) los(); });
  async function los(zeigen = false) {
    const r = await frage("auf", { code: d.text, zeigen }); if (fertig) return;
    if (r.einmal) { k.className = "lesen"; k.replaceChildren(h("button", { onclick: () => los(true) }, T("Einmal-Nachricht ansehen")), h("small", {}, ` Tropfen S${r.stufe} · ${r.bund}`)); return melden({ tropfen: "ergebnis", gut: true }); }
    if (r.klar != null) {
      fertig = true; if (r.bis) setTimeout(() => { k.className = "lesen nicht"; k.replaceChildren(h("small", {}, "Tropfen – " + fill("Diese Nachricht ist am {0} abgelaufen.", datum(r.bis)))); }, Math.min(Math.max(0, r.bis - Date.now()), 2 ** 31 - 1));
      k.className = "lesen lang"; k.replaceChildren(r.klar, h("small", {}, `Tropfen S${r.stufe} · ${r.bund}`, r.wer ? h("span", { className: "sig-" + r.wer[1], title: r.wer[2] }, " · " + r.wer[0]) : null, r.bis ? " · " + fill("verschwindet am {0}", datum(r.bis)) : null)); }
    else { k.className = "lesen nicht"; k.replaceChildren(h("small", {}, "Tropfen – " + T(r.zu ? GESPERRT : r.grund))); }
    melden({ tropfen: "ergebnis", gut: r.klar != null });
  }
  los();
}

// ---------------------------------------------------------------- schreiben
async function schreibenRolle(d) {
  const w = await holen("tropfen.sperren") || {}, stufe = w.stufe === 2 ? 2 : 3, zusatz = zusatzSatz(w.zusatz), unterschreiben = w.unterschreiben !== false; let sendet = false;
  const sel = h("select", { title: T("Schlüsselbund:"), onchange: () => waehlen() }), text = h("textarea", { placeholder: T("Verschlüsselt schreiben – die Website sieht nur Geheimtext"), rows: 1 }), satz = h("div", { className: "satz", role: "status" });
  const sag = (t, bad = false) => { satz.textContent = t ? T(t) : ""; satz.className = "satz" + (bad ? " bad" : ""); };
  const los = h("button", { className: "pri", onclick: () => senden() }, T("Senden")), dat = h("button", { onclick: () => datei() }, T("Datei…"));
  let gueltig = "immer";                                                   // je Chat gemerkt, wie der Schlüsselbund
  const frist = gueltigFeld(h, gueltig, async v => { gueltig = v; const m = await holen(WAHL) || {}; m.gueltig = { ...(m.gueltig || {}), [d.chat]: v }; await S.set({ [WAHL]: m }); });
  frist.title = T("Gültig:"); for (const o of frist.options) o.textContent = T(o.value);
  holen(WAHL).then(m => { const v = m && m.gueltig && m.gueltig[d.chat]; if (v && [...frist.options].some(o => o.value === v)) frist.value = gueltig = v; });
  const k = h("div", { className: "schreiben" }, h("div", { className: "oben" }, sel, frist, dat, h("button", { title: T("Schließen"), onclick: () => melden({ tropfen: "zu" }) }, "×")), h("div", { className: "unten" }, text, los), satz);
  document.body.append(k); hoeheMelden(k);
  const wachsen = () => { text.style.height = "38px"; text.style.height = Math.min(180, text.scrollHeight + 2) + "px"; }; text.addEventListener("input", wachsen);
  text.addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); senden(); } if (e.key === "Escape") melden({ tropfen: "zu" }); });
  async function waehlen() { const v = await holen(WAHL) || {}; v.bund = { ...(v.bund || {}), [d.chat]: sel.value }; await S.set({ [WAHL]: v }); warnen(); }
  const warnen = () => sag(sel.value === "std" ? "Achtung: Das sind die Standard-Schlüssel – jeder mit Tropfen kann mitlesen. Lege auf der Seite „Schlüssel“ einen eigenen an." : "", true);
  async function liste() {
    const r = await frage("liste"), vorher = sel.value || (await holen(WAHL))?.bund?.[d.chat]; sel.replaceChildren(...r.bunde.map(b => h("option", { value: b.id }, b.name)));
    if (r.zu) sel.replaceChildren(h("option", { value: "" }, T("gesperrt – erst entsperren"))); else sel.value = r.bunde.some(b => b.id === vorher) ? vorher : r.bunde[0].id;
    los.disabled = dat.disabled = r.zu; if (r.zu) sag(GESPERRT, true); else warnen();
  }
  const frage = frager(() => { if (!sendet) liste(); }); liste(); setTimeout(() => text.focus(), 60);
  const GRUND = { feld: "Das Eingabefeld der Website ist nicht zu finden.", belegt: "Im Feld der Website steht schon etwas. Leere es zuerst.", einsetzen: "Die Website hat den Geheimtext nicht angenommen. Er liegt jetzt in der Zwischenablage: ins Feld klicken und einfügen.",
    abschicken: "Der Geheimtext steht im Feld der Website, wurde aber nicht abgeschickt. Klicke dort auf „Senden“." };
  async function senden() {
    const t = text.value; if (sendet || !t.trim() || !sel.value) return; sendet = true; los.disabled = text.disabled = true; sag("Verschlüssele und prüfe …");
    try {
      const r = await frage("verschluesseln", { text: t, kr: sel.value, stufe, grenze: d.grenze, zusatz, unterschreiben, gueltig }); if (r.zu) throw new Error(GESPERRT); if (r.grund) throw new Error(r.grund);
      sag("Sende …"); const a = await melden({ tropfen: "senden", codes: r.codes });
      if (a && a.ok) { text.value = ""; wachsen(); warnen(); }
      else {
        const g = a ? a.grund : "feld"; if (g === "einsetzen") await navigator.clipboard.writeText(r.codes[a.gesendet]).catch(() => {});
        sag((a && a.gesendet ? fill("{0} von {1} Teilen sind gesendet.", a.gesendet, r.codes.length) + " " : "") + T(GRUND[g] || GRUND.feld), true); if (g === "abschicken" && r.codes.length === 1) { text.value = ""; wachsen(); }
      }
    } catch (e) { sag(e.message, true); }
    sendet = false; los.disabled = text.disabled = false; text.focus();
  }
  async function datei() {
    const i = h("input", { type: "file", style: "display:none" }); document.body.append(i); const [f] = await new Promise(res => { i.onchange = () => res([...i.files]); i.oncancel = () => res([]); i.click(); }); i.remove(); if (!f) return;
    try {
      if (f.size > 48e6) throw new Error("Diese Datei ist zu groß für den Weg über die Website. Verschlüssele sie im Tropfen-Fenster (Seite „Dateien“, bei Bedarf in Teilen) und hänge sie dann an.");
      sag(fill("Verschlüssele {0} …", f.name)); const r = await frage("datei", { data: await dateiLesen(f), name: f.name, kr: sel.value, zusatz, unterschreiben, gueltig }); if (r.zu) throw new Error(GESPERRT); if (r.grund) throw new Error(r.grund);
      const name = f.name + ".trpf", STUECK = 3 << 20, von = Math.ceil(r.trpf.length / STUECK); let gut = true;
      for (let nr = 0; nr < von && gut; nr++) { const b = r.trpf.subarray(nr * STUECK, (nr + 1) * STUECK); let s = ""; for (let j = 0; j < b.length; j += 32768) s += String.fromCharCode(...b.subarray(j, j + 32768)); const a = await melden({ tropfen: "datei", name, nr, von, b64: btoa(s) }); gut = !!(a && a.ok); }
      const url = URL.createObjectURL(new Blob([r.trpf], { type: "application/octet-stream" })); sag(gut ? "Die verschlüsselte Datei sollte jetzt im Chat zum Senden bereitliegen. Falls nicht:" : "Die Website hat die Datei nicht angenommen.", !gut);
      satz.append(" ", h("a", { href: url, download: name }, T("Speichern") + " (" + name + ")"));
    } catch (e) { sag(e.message, true); }
  }
}

(async () => {
  const d = /^[0-9a-f]{32}$/.test(marke) && window !== window.top ? await melden({ tropfen: "hole" }) : null; if (!d || !d.raum) return;
  const w = await holen("tropfen.sperren") || {}; T = pick(w.lang || "auto", navigator.language); document.documentElement.lang = T.lang || "de";
  kanal = new BroadcastChannel("tropfen-" + d.raum);
  if (d.rolle === "kern") await kernRolle(); else if (d.rolle === "lesen") lesenRolle(d); else if (d.rolle === "schreiben") await schreibenRolle(d);
})();
