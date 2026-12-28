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
// (3.9.7) Meldungen aus mehreren Teilen („Titel: Meldung“, zwei Sätze hintereinander) – gleiches Verfahren wie in der App
const TRENN = /([.!?…:])([ \n]+)|( [–—·] )/g, SATZ = /[.!?…] +[A-ZÄÖÜ„]/, BREIT = "：。！？";
function stuecke(s) {
  const out = []; let a = 0;
  for (const m of s.matchAll(TRENN)) {
    const ende = m.index + m[0].length;
    if (ende >= s.length) break;
    const e = m[1] ? m.index + 1 : m.index;
    out.push([s.slice(a, e), s.slice(e, ende)]); a = ende;
  }
  out.push([s.slice(a), ""]);
  return out;
}
const MERKEN_MAX = 1000;                          // längere Texte (keine Oberflächentexte) nicht merken (wie in der App)

// Fehler des Browsers kommen auf Englisch und technisch („Failed to fetch“) – hier steht, was los ist und was hilft (wie klartext in tropfen/errors.py)
const BROWSER = [
  [/^(The requested file could not be read|A requested file or directory could not be found|The file could not be read|The object can ?not be found here)/, "Die Datei lässt sich nicht lesen. Vielleicht wurde sie verschoben, gelöscht oder ist gerade in einem anderen Programm offen."],
  [/^(Failed to fetch|Load failed|Network ?Error)\b/, "Keine Verbindung. Prüfe das Internet und die Adresse und versuche es noch einmal."],
  [/^(The quota has been exceeded|Failed to execute 'setItem'|QuotaExceededError)/, "Der Speicher des Browsers ist voll. Lösche alte Daten oder schaffe Platz auf dem Gerät."],
  [/^(Array buffer allocation failed|Invalid (typed )?array length|memory access out of bounds|out of memory|WebAssembly\.\w+\(\): )/i, "Zu wenig freier Arbeitsspeicher. Schließe andere Programme und versuche es noch einmal."],
  [/^(Permission (denied|dismissed)|The request is not allowed by the user agent)/, "Nicht erlaubt: Der Browser oder das System hat den Zugriff abgelehnt."],
  [/^(Requested device not found|The object can not be found)/, "Das gewählte Gerät wurde nicht gefunden. Ist es angeschlossen?"],
  [/^(Could not start (audio|video) source|Device in use|Starting audioinput failed)/, "Das Gerät lässt sich nicht öffnen. Vielleicht benutzt es gerade ein anderes Programm."],
];
export function klartext(s) {
  if (typeof s !== "string" || s.length > 600 || !/^(Achtung: |Datei: )?[A-Z]\w+ /i.test(s)) return s;
  const [, vor, rest] = /^(Achtung: |Datei: )?([^]*)$/.exec(s), b = BROWSER.find(([m]) => m.test(rest));
  return b ? (vor || "") + b[1] : s;
}

export function createT(data) {
  if (!validLang(data)) return Object.assign(s => klartext(s), { lang: "de", dez: "," });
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
  /** Wert eines Platzhalters: Meldungen (mit Leerzeichen) mitübersetzen, Namen und Dateien nicht – nur ihre Anführungszeichen */
  const wert = g => g.includes(" ") ? t(g) : g.length > 2 && g[0] === "„" && g.endsWith("“") && !g.slice(1).includes("„") ? zitat(t, g.slice(1, -1)) : g;
  /** Übersetzung mit der ersten passenden Vorlage (je Vorlage erst mit, dann ohne Leerraum außen) – oder undefined */
  const mitVorlage = (liste, s, core, vor, nach, streng = false) => {
    for (const [vl] of liste) {
      let w = vl.passt(s), a = "", b = "";
      if (!w && core !== s) { w = vl.passt(core); a = vor; b = nach; }
      if (w && !(streng && Object.values(w).some(x => SATZ.test(x)))) return a + vl.wert.replace(/\{(\d+)\}/g, (_, n) => wert(w[n] ?? "")) + b;
    }
    return undefined;
  };
  /** bekannter Anfang („Achtung: “, „Fehler: “) – der Rest wie ein Wert (wie in der App) – oder undefined */
  const mitAnfang = (liste, s) => {
    for (const [k, v] of liste) if (s.startsWith(k)) { return v + wert(s.slice(k.length)); }
    return undefined;
  };
  /** Übersetzung eines Stücks, wenn es wirklich in der Sprachdatei steht – sonst undefined */
  const kern = s => {
    let r = tab.get(s);
    if (r === undefined && tab.has(s + " ")) r = tab.get(s + " ").replace(/ +$/, "");
    if (r === undefined) r = mitVorlage(pat, s, s, "", "", true);
    if (r === undefined && s.length > 1 && s.endsWith(":")) { r = kern(s.slice(0, -1)); if (r !== undefined) r += ":"; }
    return r;
  };
  /** Meldung stückweise: immer das längste bekannte Stück; alle = jedes Stück muss bekannt sein (oder ein einzelnes Wort,
   *  eine Zahl, ein Name). Das erste Stück muss immer bekannt sein – fremder Inhalt bleibt unangetastet. */
  const ausTeilen = (s, alle) => {
    if ([...s].length > 2000) return undefined;
    const st = stuecke(s); let aus = "";
    if (st.length < 2 || st.length > 16) return undefined;
    for (let i = 0; i < st.length;) {
      let r, j;
      for (j = st.length; j > i; j--) {
        if (i === 0 && j === st.length) continue;            // als Ganzes schon versucht
        const teil = st.slice(i, j - 1).map(x => x[0] + x[1]).join("") + st[j - 1][0];
        r = kern(teil);
        if (i === 0 && r === teil && !teil.includes(" ")) r = undefined;      // „Anna:“ heißt überall so – vielleicht nur ein Name
        if (r !== undefined) break;
      }
      if (r === undefined) {
        r = st[i][0]; j = i + 1;
        if (i === 0 || (alle && r.includes(" ") && /[A-Za-zÄÖÜäöüß]{2}/.test(r))) return undefined;
      }
      const trenner = st[j - 1][1];
      aus += r + (trenner === " " && r && BREIT.includes(r.slice(-1)) ? "" : trenner);
      i = j;
    }
    return aus;
  };
  function t(s) {
    if (typeof s !== "string" || !s) return s;
    s = klartext(s);
    let r = cache.get(s);
    if (r !== undefined) return r;
    r = tab.get(s);
    const core = r === undefined ? s.trim() : s, i = s.indexOf(core), vor = s.slice(0, i), nach = s.slice(i + core.length);   // Leerraum außen bleibt
    if (r === undefined && core !== s && tab.has(core)) r = vor + tab.get(core) + nach;
    if (r === undefined) r = mitVorlage(pat, s, core, vor, nach, true);
    if (r === undefined) r = ausTeilen(s, true);                  // mehrere bekannte Sätze hintereinander, „Titel: Meldung“
    if (r === undefined) r = mitVorlage(pat, s, core, vor, nach);
    if (r === undefined) r = mitAnfang(pref, s);
    if (r === undefined && s.includes("\n")) {
      const parts = s.split("\n");
      if (parts.length <= 40) { const tr = parts.map(t); if (tr.some((x, i) => x !== parts[i])) r = tr.join("\n"); }
    }
    if (r === undefined) r = ausTeilen(s, false);  // wenigstens das, was bekannt ist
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

/** Größe für Menschen, wie in der App (human_size): „12,5 MiB“ */
export function groesse(t, n) {
  for (const [u, d] of [["GiB", 2 ** 30], ["MiB", 2 ** 20], ["KiB", 1024]]) if (n >= d) return zahl(t, n / d) + " " + u;
  return (t ? t("{0} Byte") : "{0} Byte").replace("{0}", String(n));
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
