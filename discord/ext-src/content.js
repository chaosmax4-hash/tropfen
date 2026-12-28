// Tropfen auf einer Website, die man erlaubt hat (oder einmalig per Rechtsklick): kleines Schloss an Textfeldern, Geheimtext beim
// Überfahren erkennen, und das Tropfen-Fenster über der Seite. (3.9.7) Das Fenster steckt in einem geschlossenen Schattenbaum,
// Text und Ergebnis laufen über den Hintergrund der Erweiterung – die Seite sieht nur, was am Ende im Feld steht: Geheimtext.
(() => {
  if (window.__tropfenCS) return; window.__tropfenCS = true;
  const T = chrome.i18n.getMessage;                          // Texte je Sprache des Browsers: _locales/*/messages.json
  let btn = null, field = null, overlay = null, ziel = null, an = { schloss: true, suche: true };
  const einstellen = v => { an = { schloss: true, suche: true, ...(v || {}) }; if (!an.schloss && btn) btn.style.display = "none"; if (!an.suche && hov) hov.style.display = "none"; };
  const editable = el => el && (el.tagName === "TEXTAREA" || (el.tagName === "INPUT" && /^(text|search|email|url|)$/i.test(el.type || "")) || el.isContentEditable);
  const getText = el => el.isContentEditable ? el.innerText : el.value;
  function setText(el, text) {
    el.focus();
    if (el.isContentEditable) { const r = document.createRange(); r.selectNodeContents(el); const s = getSelection(); s.removeAllRanges(); s.addRange(r); document.execCommand("insertText", false, text); }
    else { const set = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), "value").set; set.call(el, text); el.dispatchEvent(new Event("input", { bubbles: true })); }
  }
  function place() {
    if (!btn || !field) return;
    const r = field.getBoundingClientRect();
    btn.style.top = Math.max(0, r.top + 4) + "px"; btn.style.left = Math.max(0, r.right - 30) + "px";
  }
  const zufall = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), x => x.toString(16).padStart(2, "0")).join("");
  /** Fenster öffnen; feld = Textfeld, in das das Ergebnis kommt (oder null) */
  async function openPanel(text, feld) {
    closePanel();
    const marke = zufall();
    if (!(await chrome.runtime.sendMessage({ tropfen: "neu", marke, daten: { text, feld: !!feld } }))) return;
    ziel = feld;
    overlay = document.createElement("div");
    overlay.style.cssText = "all:initial;position:fixed;inset:0;z-index:2147483647";
    const grund = document.createElement("div"), fr = document.createElement("iframe");
    grund.style.cssText = "position:absolute;inset:0;background:rgba(0,0,0,.35);display:flex;align-items:center;justify-content:center";
    fr.src = chrome.runtime.getURL("panel.html?inline=" + marke);
    fr.style.cssText = "width:min(560px,94vw);height:min(640px,88vh);border:0;border-radius:10px;background:#fff;box-shadow:0 10px 40px rgba(0,0,0,.4)";
    grund.append(fr); grund.addEventListener("click", e => { if (e.target === grund) closePanel(); });
    overlay.attachShadow({ mode: "closed" }).append(grund);
    document.documentElement.append(overlay);
  }
  function closePanel() { if (overlay) { overlay.remove(); overlay = null; } }
  // Schloss wie im Discord-Plugin (discord/src/icons.js) – hier von Hand, dieses Skript hat keine Module
  const schloss = () => {
    const NS = "http://www.w3.org/2000/svg", g = document.createElementNS(NS, "svg");
    for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", width: 16, height: 16, fill: "none", stroke: "currentColor", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" })) g.setAttribute(k, v);
    for (const d of ["M6 11h12v9H6z", "M8.5 11V8a3.5 3.5 0 0 1 7 0v3"]) { const p = document.createElementNS(NS, "path"); p.setAttribute("d", d); g.append(p); }
    g.style.cssText = "display:block;margin:auto;pointer-events:none"; return g;
  };
  document.addEventListener("focusin", e => {
    const el = e.target;
    if (!an.schloss || !editable(el) || el.closest("[data-tropfen-off]")) return;
    field = el;
    if (!btn) {
      btn = document.createElement("button"); btn.type = "button"; btn.append(schloss());
      btn.title = T("schloss");
      btn.style.cssText = "position:fixed;z-index:2147483646;width:24px;height:24px;padding:0;border:0;border-radius:6px;background:#3b6fe0;color:#fff;font-size:13px;cursor:pointer;opacity:.85";
      btn.addEventListener("mousedown", e => e.preventDefault());
      btn.addEventListener("click", e => { if (e.isTrusted && field) openPanel(getText(field), field); });      // nur echte Klicks, nicht aus der Seite nachgemacht
      document.documentElement.append(btn);
    }
    btn.style.display = ""; place();
  }, true);
  document.addEventListener("focusout", () => setTimeout(() => { if (btn && document.activeElement !== field) btn.style.display = "none"; }, 200), true);
  addEventListener("scroll", place, true); addEventListener("resize", place);
  // Tropfen-Geheimtext auf der Seite (z. B. WhatsApp Web, Telegram Web, Mail): beim Überfahren ein Knopf zum Entschlüsseln (abschaltbar)
  window.__tropfenCS = { setText, getText, editable, zufall, schloss };        // für chats.js (dieselbe, für die Seite unsichtbare Umgebung)
  const Q32 = /[qwertzuiopasdfghjklyxcvbnm234567]{80,}/i;
  let hov = null, hovText = "";
  document.addEventListener("mouseover", e => {
    const el = e.target;
    if (!an.suche || !el || el === hov || (btn && el === btn) || el === overlay || editable(el)) return;
    const t = (el.innerText || "").slice(0, 20000), m = t.length < 20000 && Q32.exec(t.replace(/\s+/g, ""));
    if (!m || el.children.length > 20) return;
    if (!hov) {
      hov = document.createElement("button"); hov.type = "button"; hov.textContent = T("entschluesseln");
      hov.style.cssText = "position:fixed;z-index:2147483646;padding:2px 7px;border:0;border-radius:6px;background:#1e8e4e;color:#fff;font:12px system-ui;cursor:pointer";
      hov.addEventListener("click", e => { if (e.isTrusted) { openPanel(hovText, null); hov.style.display = "none"; } });
      document.documentElement.append(hov);
    }
    hovText = m[0];
    const r = el.getBoundingClientRect();
    hov.style.top = Math.max(0, r.top - 22) + "px"; hov.style.left = Math.max(0, r.right - 80) + "px"; hov.style.display = "";
    clearTimeout(hov._t); hov._t = setTimeout(() => { if (hov) hov.style.display = "none"; }, 5000);
  }, true);
  chrome.runtime.onMessage.addListener(m => {
    if (!m) return;
    if (m.tropfen === "open") { const el = editable(document.activeElement) ? document.activeElement : null; openPanel(m.text || (el ? getText(el) : String(getSelection() || "")), el); }
    if (m.tropfen === "einsetzen" && overlay) { if (ziel) setText(ziel, String(m.text || "")); closePanel(); }
    if (m.tropfen === "zu") closePanel();
  });
  chrome.storage.local.get("tropfen.seiten").then(v => einstellen(v["tropfen.seiten"]), () => {});
  chrome.storage.onChanged.addListener((ch, bereich) => { if (bereich === "local" && ch["tropfen.seiten"]) einstellen(ch["tropfen.seiten"].newValue); });
})();
