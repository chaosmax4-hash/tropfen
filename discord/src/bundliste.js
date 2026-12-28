// (3.9.7) Liste der Schlüsselbunde in Discord-Plugin, Web-App und Erweiterung: Suchen und Sortieren wie „Alle anzeigen…“ in der App
// (tropfen/gui/bundliste.py). Bis fünf Einträge reicht die einfache Liste.
import { estimateBits, ganz, s3Bits } from "./staerke.js";
import { seitWann } from "./sicherheit.js";

const fold = s => String(s || "").normalize("NFKC").toLocaleLowerCase();
/** Stärke = der schwächste der drei Schlüssel (Bit) */
export const staerke = k => ganz(Math.min(estimateBits(k.s1_master), estimateBits(k.s2_master), s3Bits(k.s3_master, k.s3_zusatzschluessel || "")));
/** „seit 03.2025 · ≈ 270 Bit“ */
export function bundInfo(k, fill) {
  const t = seitWann(k), d = t && new Date(t), n = staerke(k);
  return [d && fill("seit {0}", `${String(d.getMonth() + 1).padStart(2, "0")}.${d.getFullYear()}`), fill("≈ {0} Bit", n)].filter(Boolean).join(" · ");
}
const NACH = { name: ["nach Namen", (a, b) => fold(a.name).localeCompare(fold(b.name))], neu: ["neueste zuerst", (a, b) => seitWann(b) - seitWann(a)],
  alt: ["älteste zuerst", (a, b) => (seitWann(a) || 9e15) - (seitWann(b) || 9e15)], schwach: ["schwächste zuerst", (a, b) => staerke(a) - staerke(b)] };

/** zeile(k) baut den Eintrag, abdruck(k) seinen Fingerabdruck (auch danach lässt sich suchen). merker: Objekt des Aufrufers – Suchwort, Reihenfolge und
 *  Fokus überleben darin ein Neuzeichnen der Seite. -> {kopf: Suchzeile oder null, liste: Element für eltern} */
export function bundListe({ h, keyrings, zeile, abdruck, eltern, merker = {} }) {
  const reihen = keyrings.map(k => ({ k, el: zeile(k) }));
  if (reihen.length <= 5) { eltern.append(...reihen.map(r => r.el)); return { kopf: null, liste: eltern }; }
  const leer = h("div", { class: "trpf-note note", hidden: true }, "Kein Schlüsselbund mit diesem Namen."), ohne = s => fold(s).replace(/-/g, "");
  const zeigen = () => {
    merker.q = q.value; merker.nach = nach.value;
    const s = fold(q.value.trim()), l = reihen.filter(({ k }) => fold(k.name).includes(s) || s && ohne(abdruck(k)).includes(ohne(s))).sort((a, b) => NACH.name[1](a.k, b.k)).sort((a, b) => NACH[nach.value][1](a.k, b.k));
    for (const r of reihen) r.el.remove();
    eltern.append(...l.map(r => r.el)); leer.hidden = l.length > 0;
  };
  const q = h("input", { type: "search", class: "bund-suche", placeholder: "Schlüsselbund suchen", value: merker.q || "", oninput: zeigen, onfocus: () => { merker.fokus = true; },
    onblur: () => { if (q.isConnected) merker.fokus = false; } });
  const nach = h("select", { class: "bund-nach", onchange: zeigen }, Object.entries(NACH).map(([w, [t]]) => h("option", { value: w, selected: w === (merker.nach || "name") }, t)));
  if (merker.fokus) setTimeout(() => { if (q.isConnected) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); } });
  zeigen();
  return { kopf: h("div", { class: "trpf-row row" }, q, nach, leer), liste: eltern };
}
