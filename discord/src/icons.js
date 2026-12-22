// Kleine eigene Zeichnungen für Knöpfe ohne Text (Chat-Leiste, Textfeld-Knopf der Erweiterung) – statt Emojis, die jedes
// System anders und bunt zeichnet. Strichfarbe = Textfarbe des Knopfes. Ohne innerHTML (strenge Seitenregeln).
const NS = "http://www.w3.org/2000/svg";
const FORMEN = {
  schloss: ["M6 11h12v9H6z", "M8.5 11V8a3.5 3.5 0 0 1 7 0v3", "M12 14.5v2.5"],           // Schloss zu = Verschlüsseln an
  offen: ["M6 11h12v9H6z", "M8.5 11V7.5a3.5 3.5 0 0 1 6.7-1.4", "M12 14.5v2.5"],          // Bügel offen = aus
  live: ["M12 12m-1.6 0a1.6 1.6 0 1 0 3.2 0a1.6 1.6 0 1 0-3.2 0", "M8.2 15.8a5.4 5.4 0 0 1 0-7.6", "M15.8 8.2a5.4 5.4 0 0 1 0 7.6",
    "M5.3 18.7a9.5 9.5 0 0 1 0-13.4", "M18.7 5.3a9.5 9.5 0 0 1 0 13.4"],                  // Funkwellen = Live-Link
};
export function icon(name, groesse = 20) {
  const s = document.createElementNS(NS, "svg");
  for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", width: groesse, height: groesse, fill: "none", stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" })) s.setAttribute(k, v);
  for (const d of FORMEN[name]) { const p = document.createElementNS(NS, "path"); p.setAttribute("d", d); s.append(p); }
  return s;
}
