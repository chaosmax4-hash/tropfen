// Sprachen (Punkt 38) – gleiches Verfahren und gleiche Sprachdateien wie die App (tropfen/i18n):
// {"format":"tropfen-sprache","v":1,"sprache":"en","name":"English","texte":{"Deutscher Text":"Übersetzung"}}
// Der Programmtext bleibt deutsch; t() übersetzt beim Anzeigen (ganzer Text, Muster mit {0}…, bekannter Anfang).
// Eingebaute Sprachen trägt src/lang/index.js ein (eigene Datei: sie kommt aus dem Bau, dieses Modul läuft auch so in Node).
export const BUILTIN = {};

export function validLang(d) {
  return !!d && d.format === "tropfen-sprache" && d.texte && typeof d.texte === "object" && typeof (d.sprache || "") === "string";
}

const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
/** (3.9.7, Grok C-24) Schlüssel mit Platzhaltern als feste Teile – gleiche Zerlegung wie ein regulärer Ausdruck mit
 *  möglichst kurzen Platzhaltern, aber nur mit Textsuche (Aufwand wächst mit der Länge; Begründung: tropfen/i18n Vorlage). */
export function vorlage(k, wert) {
  const st = k.split(/\{(\d+)\}/), teile = st.filter((_, i) => i % 2 === 0), nummern = st.filter((_, i) => i % 2 === 1), da = new Set();
  // derselbe Platzhalter zweimal („{0}: … auf {0}:“): beide Stellen müssen gleich sein – das entscheidet der Ausdruck
  const rx = new Set(nummern).size === nummern.length ? null
    : new RegExp("^" + esc(k).replace(/\\\{(\d+)\\\}/g, (_, n) => da.has(n) ? `\\k<p${n}>` : (da.add(n), `(?<p${n}>[\\s\\S]+?)`)) + "$");
  const passt = s => {
    const n = teile.length - 1;
    if (!s.startsWith(teile[0]) || !s.endsWith(teile[n])) return null;
    let pos = teile[0].length; const ende = s.length - teile[n].length, werte = {};
    for (let j = 1; j < n; j++) {
      const i = s.indexOf(teile[j], pos + 1);
      if (i < 0 || i + teile[j].length > ende) return null;
      werte[nummern[j - 1]] = s.slice(pos, i); pos = i + teile[j].length;
    }
    if (pos >= ende) return null;
    werte[nummern[n - 1]] = s.slice(pos, ende);
    if (!rx) return werte;
    const m = rx.exec(s);
    return m ? Object.fromEntries(Object.entries(m.groups).map(([a, b]) => [a.slice(1), b])) : null;
  };
  return { passt, wert };
}
const MERKEN_MAX = 1000;                          // längere Texte (keine Oberflächentexte) nicht merken (wie in der App)

export function createT(data) {
  if (!validLang(data)) return Object.assign(s => s, { lang: "de", dez: "," });
  const tab = new Map(), pat = [], pref = [], wort = [], gleich = [], cache = new Map();
  for (const [k, v] of Object.entries(data.texte)) {
    if (typeof v !== "string" || !v) continue;
    if (/\{\d+\}/.test(k)) {
      const fest = [...k.replace(/\{\d+\}/g, "")].length;
      if (!fest) continue;                         // nur Platzhalter: der Wert wäre wieder der ganze Text (endlos)
      // in beiden Sprachen gleich („Tropfen S{0} · {1}“): übersetzt nur noch die Werte darin („Standard (öffentlich)“) und
      // kommt deshalb erst ganz zum Schluss dran – vorher würde „Tropfen {0}“ genauere Treffer verdecken (wie in der App)
      (k === v ? gleich : pat).push([vorlage(k, v), fest]);
    }
    else {
      tab.set(k, v);
      if (k.length >= 4 && /(: | – |:)$/.test(k)) pref.push([k, v]);
      else if (k.length >= 4 && k.endsWith(" ")) wort.push([k, v]);
    }
  }
  for (const liste of [pref, wort]) liste.sort((a, b) => b[0].length - a[0].length);
  // genauere Muster zuerst (mehr fester Text, in Zeichen wie Python) – wie in der App (tropfen/i18n); sort ist stabil
  for (const liste of [pat, gleich]) liste.sort((a, b) => b[1] - a[1]);
  /** Übersetzung mit der ersten passenden Vorlage (je Vorlage erst mit, dann ohne Leerraum außen) – oder undefined */
  const mitVorlage = (liste, s, core, vor, nach) => {
    for (const [vl] of liste) {
      let w = vl.passt(s), a = "", b = "";
      if (!w && core !== s) { w = vl.passt(core); a = vor; b = nach; }
      if (w) return a + vl.wert.replace(/\{(\d+)\}/g, (_, n) => { const g = w[n] ?? ""; return g.includes(" ") ? t(g) : g; }) + b;   // Werte mit Leerzeichen (Meldungen) mitübersetzen, Namen nicht
    }
    return undefined;
  };
  /** bekannter Anfang („Achtung: “, „Fehler: “) – der Rest wie ein Wert (wie in der App) – oder undefined */
  const mitAnfang = (liste, s) => {
    for (const [k, v] of liste) if (s.startsWith(k)) { const rest = s.slice(k.length); return v + (rest.includes(" ") ? t(rest) : rest); }
    return undefined;
  };
  function t(s) {
    if (typeof s !== "string" || !s) return s;
    let r = cache.get(s);
    if (r !== undefined) return r;
    r = tab.get(s);
    const core = r === undefined ? s.trim() : s, i = s.indexOf(core), vor = s.slice(0, i), nach = s.slice(i + core.length);   // Leerraum außen bleibt
    if (r === undefined && core !== s && tab.has(core)) r = vor + tab.get(core) + nach;
    if (r === undefined) r = mitVorlage(pat, s, core, vor, nach);
    if (r === undefined) r = mitAnfang(pref, s);
    if (r === undefined && s.includes("\n")) {
      const parts = s.split("\n");
      if (parts.length <= 40) { const tr = parts.map(t); if (tr.some((x, i) => x !== parts[i])) r = tr.join("\n"); }
    }
    if (r === undefined) r = mitAnfang(wort, s);   // bloßes Wort als Anfang („Stufe “ + Zahl) – erst nach den Zeilen, sonst würde aus einer mehrzeiligen Meldung ein Gemisch
    if (r === undefined) r = mitVorlage(gleich, s, core, vor, nach);
    if (r === undefined) r = s;
    if (cache.size < 20000 && s.length <= MERKEN_MAX) cache.set(s, r);
    return r;
  }
  t.lang = String(data.sprache || "xx");
  t.dez = data.dezimal === "," || data.dezimal === "." ? data.dezimal : ".";   // Dezimalzeichen wie in der App (tropfen/i18n)
  return t;
}

/** Zahl mit nd Nachkommastellen und dem Dezimalzeichen der Sprache (Deutsch 7,1 – Englisch 7.1); t = gewählte Übersetzung */
export function zahl(t, x, nd = 1) {
  const s = Number(x).toFixed(nd);
  return !t || t.dez !== "." ? s.replace(".", ",") : s;
}

/** Name in den Anführungszeichen der Sprache: Deutsch „…“, Englisch “…” (Sprachdatei-Schlüssel „“, wie in der App) */
export function zitat(t, s) {
  const q = t ? t("„“") : "„“";
  return (q && q.length === 2 ? q[0] : "„") + String(s) + (q && q.length === 2 ? q[1] : "“");
}

/** Sprachcode aus einer Locale ("en-US" -> "en") */
export const short = loc => String(loc || "").slice(0, 2).toLowerCase();

/** Sprache wählen: code "auto" -> locale; eigene Dateien (custom: {code: data}) vor eingebauten. Deutsch -> Identität.
 *  (3.9.7, wie in der App) Was einer Sprache fehlt, kommt aus der englischen Datei; „automatisch“ mit einer Sprache, die es hier
 *  nicht gibt (Französisch, Spanisch …), heißt Englisch. */
export function pick(code, locale, custom = {}) {
  let c = (code || "auto").toLowerCase();
  if (c === "auto") { c = short(locale) || "de"; if (c !== "de" && !custom[c] && !BUILTIN[c]) c = "en"; }
  if (c === "de") return createT(null);
  const d = custom[c] || BUILTIN[c], en = BUILTIN.en;
  if (c === "en" || !en || !validLang(d)) return createT(d || null);
  return createT({ ...d, texte: { ...en.texte, ...Object.fromEntries(Object.entries(d.texte).filter(([, v]) => typeof v === "string" && v)) } });
}

export function languages(custom = {}) {
  const out = { de: "Deutsch" };
  for (const [c, d] of Object.entries(BUILTIN)) out[c] = String(d.name || c);
  for (const [c, d] of Object.entries(custom)) if (validLang(d)) out[c] = String(d.name || c).slice(0, 40);
  return out;
}

/** Fertigen DOM-Baum übersetzen (Web-App, Erweiterung): Textknoten + title/placeholder/aria-label, außer [data-notr] */
export function translateDom(root, t) {
  if (!root || t.lang === "de") return;
  const skip = el => el.closest && el.closest("[data-notr],textarea,script,style,code,pre");
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes = []; while (w.nextNode()) nodes.push(w.currentNode);
  for (const n of nodes) {
    if (skip(n.parentElement)) continue;
    const v = n.nodeValue; if (!v || !/[A-Za-zÄÖÜäöüß]{2}/.test(v)) continue;
    const r = t(v); if (r !== v) n.nodeValue = r;
  }
  for (const el of root.querySelectorAll ? root.querySelectorAll("[title],[placeholder],[aria-label]") : []) {
    if (skip(el)) continue;
    for (const a of ["title", "placeholder", "aria-label"]) { const v = el.getAttribute(a); if (v) { const r = t(v); if (r !== v) el.setAttribute(a, r); } }
  }
  if (root.nodeType === 1) for (const a of ["title", "placeholder", "aria-label"]) { const v = root.getAttribute?.(a); if (v) root.setAttribute(a, t(v)); }
}

/** Neue/geänderte Knoten laufend übersetzen (MutationObserver) */
export function watchDom(root, t) {
  if (t.lang === "de") return null;
  translateDom(root, t);
  let busy = false;
  const mo = new MutationObserver(recs => {
    if (busy) return; busy = true;
    try {
      for (const r of recs) {
        if (r.type === "characterData") { const n = r.target; if (n.parentElement && !n.parentElement.closest("[data-notr],textarea")) { const v = n.nodeValue, x = t(v); if (x !== v) n.nodeValue = x; } }
        else for (const n of r.addedNodes) { if (n.nodeType === 1) translateDom(n, t); else if (n.nodeType === 3 && n.parentElement && !n.parentElement.closest("[data-notr],textarea")) { const x = t(n.nodeValue); if (x !== n.nodeValue) n.nodeValue = x; } }
      }
    } finally { busy = false; }
  });
  mo.observe(root, { childList: true, subtree: true, characterData: true });
  return mo;
}
