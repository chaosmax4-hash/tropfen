// Sprachen (Punkt 38) – gleiches Verfahren und gleiche Sprachdateien wie die App (tropfen/i18n):
// {"format":"tropfen-sprache","v":1,"sprache":"en","name":"English","texte":{"Deutscher Text":"Übersetzung"}}
// Der Programmtext bleibt deutsch; t() übersetzt beim Anzeigen (ganzer Text, Muster mit {0}…, bekannter Anfang).
// Eingebaute Sprachen trägt src/lang/index.js ein (eigene Datei, damit dieses Modul ohne JSON-Import auch in Node läuft).
export const BUILTIN = {};

export function validLang(d) {
  return !!d && d.format === "tropfen-sprache" && d.texte && typeof d.texte === "object" && typeof (d.sprache || "") === "string";
}

const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

export function createT(data) {
  if (!validLang(data)) return Object.assign(s => s, { lang: "de", dez: "," });
  const tab = new Map(), pat = [], pref = [], cache = new Map();
  for (const [k, v] of Object.entries(data.texte)) {
    if (typeof v !== "string" || !v) continue;
    if (/\{\d+\}/.test(k)) {
      // ein Platzhalter mehrmals („{0}: … auf {0}:“): an der zweiten Stelle Rückverweis (wie in der App)
      const da = new Set();
      const rx = esc(k).replace(/\\\{(\d+)\\\}/g, (_, n) => da.has(n) ? `\\k<p${n}>` : (da.add(n), `(?<p${n}>[\\s\\S]+?)`));
      try { pat.push([new RegExp("^" + rx + "$"), v, [...k.replace(/\{\d+\}/g, "")].length]); } catch {}
    } else {
      tab.set(k, v);
      if (k.length >= 4 && (/(: | | – )$/.test(k) || k.endsWith(":"))) pref.push([k, v]);
    }
  }
  pref.sort((a, b) => b[0].length - a[0].length);
  // genauere Muster zuerst (mehr fester Text, in Zeichen wie Python) – wie in der App (tropfen/i18n); sort ist stabil
  pat.sort((a, b) => b[2] - a[2]);
  function t(s) {
    if (typeof s !== "string" || !s) return s;
    let r = cache.get(s);
    if (r !== undefined) return r;
    r = tab.get(s);
    if (r === undefined) {
      const core = s.trim();
      if (core !== s && tab.has(core)) { const i = s.indexOf(core); r = s.slice(0, i) + tab.get(core) + s.slice(i + core.length); }
    }
    if (r === undefined) for (const [rx, v] of pat) {
      const m = rx.exec(s);
      if (m) { r = v.replace(/\{(\d+)\}/g, (_, n) => { const g = m.groups["p" + n] ?? ""; return g.includes(" ") ? t(g) : g; }); break; }   // Werte mit Leerzeichen (Meldungen) mitübersetzen, Namen nicht
    }
    if (r === undefined) for (const [k, v] of pref) if (s.startsWith(k)) { const rest = s.slice(k.length); r = v + (rest.includes(" ") ? t(rest) : rest); break; }   // Rest wie ein Wert (wie in der App)
    if (r === undefined && s.includes("\n")) {
      const parts = s.split("\n");
      if (parts.length <= 40) { const tr = parts.map(t); if (tr.some((x, i) => x !== parts[i])) r = tr.join("\n"); }
    }
    if (r === undefined) r = s;
    if (cache.size < 20000) cache.set(s, r);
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

/** Sprache wählen: code "auto" -> locale; eigene Dateien (custom: {code: data}) vor eingebauten. Deutsch -> Identität. */
export function pick(code, locale, custom = {}) {
  let c = (code || "auto").toLowerCase();
  if (c === "auto") c = short(locale) || "de";
  if (c === "de") return createT(null);
  return createT(custom[c] || BUILTIN[c] || null);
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
