// Tropfen: kleines 🔒 an Textfeldern – öffnet das Tropfen-Panel über dem Feld; Ergebnis wird ins Feld eingesetzt.
(() => {
  if (window.__tropfenCS) return; window.__tropfenCS = true;
  let btn = null, field = null, overlay = null;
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
  function openPanel(text) {
    closePanel();
    overlay = document.createElement("div");
    overlay.style.cssText = "position:fixed;inset:0;z-index:2147483647;background:rgba(0,0,0,.35);display:flex;align-items:center;justify-content:center";
    const fr = document.createElement("iframe");
    fr.src = chrome.runtime.getURL("panel.html?inline=1");
    fr.style.cssText = "width:min(560px,94vw);height:min(640px,88vh);border:0;border-radius:10px;background:#fff;box-shadow:0 10px 40px rgba(0,0,0,.4)";
    overlay.append(fr); overlay.addEventListener("click", e => { if (e.target === overlay) closePanel(); });
    document.documentElement.append(overlay);
    const target = field;
    const onMsg = e => {
      if (e.source !== fr.contentWindow || !e.data || !e.data.tropfen) return;
      if (e.data.tropfen === "ready") fr.contentWindow.postMessage({ tropfen: "text", text }, "*");
      if (e.data.tropfen === "insert") { if (target) setText(target, e.data.text); closePanel(); }
    };
    window.addEventListener("message", onMsg); overlay._off = () => window.removeEventListener("message", onMsg);
  }
  function closePanel() { if (overlay) { overlay._off && overlay._off(); overlay.remove(); overlay = null; } }
  document.addEventListener("focusin", e => {
    const el = e.target;
    if (!editable(el) || el.closest("[data-tropfen-off]")) return;
    field = el;
    if (!btn) {
      btn = document.createElement("button"); btn.type = "button"; btn.textContent = "🔒"; btn.title = /^de/i.test(navigator.language) ? "Mit Tropfen ver-/entschlüsseln" : "Encrypt/decrypt with Tropfen";   // (38)
      btn.style.cssText = "position:fixed;z-index:2147483646;width:24px;height:24px;padding:0;border:0;border-radius:6px;background:#3b6fe0;color:#fff;font-size:13px;cursor:pointer;opacity:.85";
      btn.addEventListener("mousedown", e => e.preventDefault());
      btn.addEventListener("click", () => field && openPanel(getText(field)));
      document.documentElement.append(btn);
    }
    btn.style.display = ""; place();
  }, true);
  document.addEventListener("focusout", () => setTimeout(() => { if (btn && document.activeElement !== field) btn.style.display = "none"; }, 200), true);
  addEventListener("scroll", place, true); addEventListener("resize", place);
  // Tropfen-Geheimtext auf der Seite (z. B. WhatsApp Web, Telegram Web, Mail): beim Überfahren ein „🔓“ zum Entschlüsseln
  const Q32 = /[qwertzuiopasdfghjklyxcvbnm234567]{80,}/i;
  let hov = null, hovText = "";
  document.addEventListener("mouseover", e => {
    const el = e.target;
    if (!el || el === hov || (btn && el === btn) || (overlay && overlay.contains(el)) || editable(el)) return;
    const t = (el.innerText || "").slice(0, 20000), m = t.length < 20000 && Q32.exec(t.replace(/\s+/g, ""));
    if (!m || el.children.length > 20) return;
    if (!hov) {
      hov = document.createElement("button"); hov.type = "button"; hov.textContent = "🔓 Tropfen";
      hov.style.cssText = "position:fixed;z-index:2147483646;padding:2px 7px;border:0;border-radius:6px;background:#1e8e4e;color:#fff;font:12px system-ui;cursor:pointer";
      hov.addEventListener("click", () => { field = null; openPanel(hovText); hov.style.display = "none"; });
      document.documentElement.append(hov);
    }
    hovText = m[0];
    const r = el.getBoundingClientRect();
    hov.style.top = Math.max(0, r.top - 22) + "px"; hov.style.left = Math.max(0, r.right - 80) + "px"; hov.style.display = "";
    clearTimeout(hov._t); hov._t = setTimeout(() => { if (hov) hov.style.display = "none"; }, 5000);
  }, true);
  chrome.runtime.onMessage.addListener(m => { if (m && m.tropfen === "open") { field = editable(document.activeElement) ? document.activeElement : null; openPanel(m.text || ""); } });
})();
