// (3.9.2) Hilfe & Dokumentation im Discord-Plugin, in der Web-App und in der Browser-Erweiterung – derselbe Text wie
// in der App (Teile A–E, alle Kapitel; erzeugt von tools/hilfe_js.py), mit Kapitel-Auswahl und Suche.
import { HILFE_DE, HILFE_EN } from "./hilfe_text.js";

export function hilfeView(h, lang = "de") {
  const text = String(lang || "de").startsWith("de") ? HILFE_DE : HILFE_EN;
  const body = h("div", { class: "trpf-hilfe-text", "data-notr": "1" });
  const heads = [], rows = [];
  for (const line of text.split("\n")) {
    const num = line.split(". ")[0];
    let cls = "";
    if (line.startsWith("TROPFEN")) cls = "h1";
    else if (/^(TEIL|PART) /.test(line)) cls = "part";
    else if (/^\d+$/.test(num) && /^\d/.test(line)) cls = "h2";
    else if (line.startsWith("    |")) cls = "code";
    const el = document.createElement("div");
    el.className = "trpf-hl" + (cls ? " " + cls : "");
    el.textContent = line || " ";
    if (cls === "part" || cls === "h2") heads.push([cls === "part" ? `— ${line} —` : line, el]);
    rows.push(el); body.append(el);
  }
  const jump = el => { body.scrollTop = el.offsetTop - body.offsetTop - 4; };
  const sel = h("select", { "data-notr": "1", onchange: () => { const x = heads[+sel.value]; if (x) jump(x[1]); } },
    h("option", { value: "" }, document.createTextNode("…")), heads.map(([t], i) => h("option", { value: String(i) }, document.createTextNode(t))));
  const q = h("input", { type: "search", placeholder: "Suchen", onkeydown: e => { if (e.key === "Enter") { e.preventDefault(); find(); } } });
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
  return h("div", { class: "trpf-hilfe" },
    /^(de|en)/.test(String(lang || "de")) ? null : h("div", { class: "trpf-hilfe-info" }, "Die Hilfe gibt es auf Deutsch und Englisch."),
    h("div", { class: "trpf-hilfe-bar" },
      h("label", {}, "Kapitel:", sel),
      h("label", {}, "Suchen:", q), h("button", { onclick: find }, "Suchen"),
      h("button", { onclick: () => { body.scrollTop = 0; sel.value = ""; } }, "↑ Inhalt"), info),
    body);
}

export const HILFE_CSS = `
.trpf-hilfe{display:flex;flex-direction:column;gap:6px;min-height:0}
.trpf-hilfe-bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.trpf-hilfe-bar label{display:flex;align-items:center;gap:4px;flex:1 1 220px;margin:0}
.trpf-hilfe-bar select,.trpf-hilfe-bar input{flex:1;min-width:0;margin:0}
.trpf-hilfe-info{font-size:12px;opacity:.75}
.trpf-hilfe-text{position:relative;overflow:auto;max-height:62vh;padding:8px 10px;border-radius:6px;font-size:13.5px;line-height:1.45;user-select:text;
 background:var(--background-secondary,rgba(127,127,127,.08))}
.trpf-hl{white-space:pre-wrap;word-break:break-word}
.trpf-hl.h1{font-size:18px;font-weight:700;margin:4px 0 8px}
.trpf-hl.part{font-size:15px;font-weight:700;margin-top:16px;color:var(--text-link,#3b6fe0)}
.trpf-hl.h2{font-size:14.5px;font-weight:700;margin-top:12px}
.trpf-hl.code{font-family:ui-monospace,Consolas,monospace;font-size:12px}
.trpf-hl.hit{background:#ffe066;color:#000}
`;
