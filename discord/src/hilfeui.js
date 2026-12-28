// Hilfe im Discord-Plugin, in der Web-App und in der Browser-Erweiterung – derselbe Text wie in der App, in allen Sprachen
// (erzeugt von tools/hilfe_js.py): anklickbares Inhaltsverzeichnis, Kapitel-Auswahl, Verweise und Suche.
import { HILFE } from "./hilfe_text.js";

/** (3.9.7) Welches Kapitel zu einer Fehlermeldung passt (deutscher Satz) – wie hilfe_kapitel in der App; seite: wo sie steht */
const KAPITEL = [[20, "Schlüsselbund passt"], [20, "Prüfsumme"], [20, "Unterschrift"], [20, "Es fehl"], [7, "beschädigt"], [7, "abgeschnitten"], [11, "Sync"], [9, "QR"], [10, "Passwort"], [9, "Schlüsselbund"]];
const SEITE = { text: 5, main: 16, datei: 6, file: 6, ton: 14, live: 12, bunde: 9, sync: 11, schutz: 10, teilen: 9, zusammen: 9, signatur: 9, qr: 9, koppeln: 11, einstellungen: 17 };
export const kapitelZu = (satz, seite) => (KAPITEL.find(([, w]) => String(satz).includes(w)) || [SEITE[seite] || 20])[0];

export function hilfeView(h, lang = "de", kapitel = 0) {
  const text = HILFE[String(lang || "de").slice(0, 2)] || HILFE.en;
  const body = h("div", { class: "trpf-hilfe-text", "data-notr": "1", tabindex: "0" });
  const heads = [], rows = [];
  const jump = el => { body.scrollTop += el.getBoundingClientRect().top - body.getBoundingClientRect().top - 6; };
  const zu = nr => { const i = heads.findIndex(x => x[2] === nr); if (i >= 0) { sel.value = String(i); jump(heads[i][1]); } };
  const link = (t, nr) => {
    const a = h("a", { class: "trpf-hv", href: "#", onclick: e => { e.preventDefault(); zu(nr); } });
    a.textContent = t; return a;
  };
  for (const [art, inhalt] of text) {
    const el = document.createElement("div"), nr = /^\d+(?=\. )/.exec(typeof inhalt === "string" ? inhalt : "");
    el.className = "trpf-hl" + (art ? " " + art : "");
    if (art === "inhalt" && nr) el.append(link(inhalt, nr[0]));
    else if (art === "inhalt") { el.textContent = inhalt; el.classList.add("teil"); }
    else if (typeof inhalt === "string") el.textContent = inhalt;
    else for (const st of inhalt) {
      if (typeof st === "string") el.append(document.createTextNode(st));
      else if (st[2]) el.append(link(st[0], st[2]));
      else { const b = document.createElement("b"); b.textContent = st[0]; el.append(b); }
    }
    if (!art && /^(• |\d+\) )/.test(el.textContent)) el.classList.add("punkt");
    if (art === "part" || art === "h2") heads.push([art === "part" ? `— ${inhalt} —` : inhalt, el, nr ? nr[0] : ""]);
    rows.push(el); body.append(el);
  }
  const sel = h("select", { onchange: () => { const x = heads[+sel.value]; if (x) jump(x[1]); } },
    h("option", { value: "" }, "Kapitel wählen…"), heads.map(([t], i) => h("option", { value: String(i), "data-notr": "1" }, document.createTextNode(t))));
  const q = h("input", { type: "search", placeholder: "In der Hilfe suchen", onkeydown: e => { if (e.key === "Enter") { e.preventDefault(); find(); } } });
  const info = h("span", { class: "trpf-hilfe-info" });
  let last = -1, hit = null;
  function find() {
    const s = q.value.trim().toLowerCase();
    if (hit) hit.classList.remove("hit");
    info.textContent = "";
    if (!s) return;
    for (let k = 1; k <= rows.length; k++) {
      const i = (last + k) % rows.length;
      if (rows[i].textContent.toLowerCase().includes(s)) { last = i; hit = rows[i]; hit.classList.add("hit"); jump(hit); return; }
    }
    info.replaceChildren(h("span", {}, "nicht gefunden"));
  }
  if (kapitel) setTimeout(() => zu(String(kapitel)), 60);               // erst wenn die Seite steht
  return h("div", { class: "trpf-hilfe" },
    h("div", { class: "trpf-hilfe-bar" },
      sel, q, h("button", { onclick: find }, "Suchen"),
      h("button", { onclick: () => { body.scrollTop = 0; sel.value = ""; } }, "↑ Inhalt"), info),
    body);
}

export const HILFE_CSS = `
.trpf-hilfe{display:flex;flex-direction:column;gap:6px;min-height:0}
.trpf-hilfe-bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.trpf-hilfe-bar select{flex:2 1 220px;width:auto;min-width:0;margin:0}
.trpf-hilfe-bar input{flex:1 1 150px;width:auto;min-width:0;margin:0}
.trpf-hilfe-info{font-size:12px;opacity:.75}
.trpf-hilfe-text{position:relative;overflow:auto;max-height:62vh;padding:10px 14px;border-radius:6px;font-size:14px;line-height:1.5;user-select:text;
 background:var(--background-secondary,rgba(127,127,127,.08))}
.trpf-hl{white-space:pre-wrap;overflow-wrap:break-word;margin:0 0 5px}
.trpf-hl.h1{font-size:19px;font-weight:700;margin:2px 0 10px}
.trpf-hl.part{font-size:15.5px;font-weight:700;margin:22px 0 6px;color:var(--text-link,#3b6fe0)}
.trpf-hl.h2{font-size:15px;font-weight:700;margin:16px 0 6px}
.trpf-hl.inhalt{margin:0 0 2px 14px}.trpf-hl.inhalt.teil{margin:8px 0 2px;font-weight:600}
.trpf-hl.punkt{padding-left:14px;text-indent:-12px}
.trpf-hl.code{font-family:ui-monospace,Consolas,monospace;font-size:12.5px;margin:0 0 3px;padding-left:14px}
.trpf-hv{color:var(--text-link,#3b6fe0);cursor:pointer;text-decoration:none}
.trpf-hv:hover,.trpf-hv:focus{text-decoration:underline}
.trpf-hl.hit{background:#ffe066;color:#000}
`;
