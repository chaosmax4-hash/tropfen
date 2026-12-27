// (3.9.7) Tropfen fest in Messengern im Browser (WhatsApp Web, Telegram Web, Slack …) – nur auf Websites, die man erlaubt hat:
//   • Tropfen-Nachrichten im Chat werden von selbst lesbar. Der Klartext steht in einem eigenen Rahmen der Erweiterung in einem geschlossenen
//     Schattenbaum: Die Website sieht, dass dort ein Kasten ist und wie hoch er ist, aber nie, was darin steht.
//   • Ein Schloss am Eingabefeld öffnet Tropfens eigene Schreibzeile darüber. Man schreibt dort; ins Feld der Website kommt nur Geheimtext.
// Gerechnet wird in einem unsichtbaren Rahmen (chat-frame.js, Rolle „kern“), einer je Seite. Die Rahmen reden über den Hintergrund der Erweiterung und
// ihren eigenen Kanal miteinander, nie über die Seite.
(() => {
  const C = window.__tropfenCS; if (!C || window.__tropfenChat) return; window.__tropfenChat = true;
  // feld: Eingabefeld · senden: Knopf zum Abschicken (sonst Eingabetaste) · chat: Name des offenen Chats (merkt sich den Schlüsselbund) ·
  // mehr: Knopf „Mehr lesen“ in gekürzten Nachrichten · grenze: so viele Zeichen darf dort eine Nachricht haben
  const RICH = '[contenteditable="true"][role="textbox"]';
  const CHATS = [
    { host: /^web\.whatsapp\.com$/, feld: 'footer [contenteditable="true"]', senden: 'footer [data-icon="send"], footer [data-icon^="wds-ic-send"], footer button[aria-label="Send"], footer button[aria-label="Senden"]', chat: "#main header span[dir]", mehr: ".read-more-button", grenze: 60000 },
    { host: /^web\.telegram\.org$/, feld: '.input-message-input[contenteditable="true"]:not(.input-field-input-fake), #editable-message-text', senden: ".btn-send, .main-button.send, .main-button", chat: ".chat-info .peer-title, .MiddleHeader .fullName, .chat-info-wrapper h3", grenze: 4000 },
    { host: /^app\.slack\.com$/, feld: '.ql-editor[contenteditable="true"]', senden: '[data-qa="texty_send_button"]', chat: '[data-qa="channel_name"]', grenze: 11000 },
    { host: /^(teams\.microsoft\.com|teams\.live\.com|teams\.cloud\.microsoft)$/, feld: `[data-tid="ckeditor"][contenteditable="true"], ${RICH}`, senden: '[data-tid="newMessageCommands-send"], button[name="send"]', chat: '[data-tid="chat-title"]', grenze: 20000 },
    { host: /^messages\.google\.com$/, feld: "[data-e2e-message-input-box], textarea.input", senden: "[data-e2e-send-text-button], .send-button", chat: "h2.title", grenze: 1500 },
    { host: /^chat\.google\.com$/, feld: RICH, chat: "[role=main] h1, [role=heading]", grenze: 4000 },
    { host: /(^|\.)(messenger|facebook)\.com$/, feld: RICH, chat: "[role=main] h1, [role=main] h2", grenze: 15000 },
    { host: /(^|\.)instagram\.com$/, feld: RICH, grenze: 950 },
    { host: /(^|\.)(x|twitter)\.com$/, feld: '[data-testid="dmComposerTextInput"]', senden: '[data-testid="dmComposerSendButton"]', grenze: 9500 },
    { host: /(^|\.)(element\.io|schildi\.chat)$/, feld: '.mx_BasicMessageComposer_input, .mx_WysiwygComposer_Editor_content', senden: ".mx_MessageComposer_sendMessage", chat: ".mx_RoomHeader_heading, .mx_RoomTile_selected .mx_RoomTile_title", grenze: 30000 },
  ];
  const hier = CHATS.find(c => c.host.test(location.hostname)); if (!hier) return;
  const { setText, getText, zufall, schloss } = C, T = chrome.i18n.getMessage, L = chrome.storage.local, WAHL = "tropfen.chat", raum = zufall();
  const schlafe = ms => new Promise(r => setTimeout(r, ms)), sichtbar = e => { const r = e.getBoundingClientRect(); return r.width > 40 && r.height > 8 && r.bottom > 0 && r.top < innerHeight; };
  let an = true, kern = null;

  // ---------------------------------------------------------------- Rahmen der Erweiterung
  const rahmen = new Map();                                                // Marke → {wirt, fr, beiHoehe, beiSenden …}
  /** rolle: „kern“, „lesen“ oder „schreiben“; daten holt sich der Rahmen beim Hintergrund ab – einmal, mit dieser Marke */
  async function neu(rolle, daten, stil) {
    const marke = zufall(); if (!await chrome.runtime.sendMessage({ tropfen: "neu", marke, daten: { rolle, raum, ...daten } }).catch(() => false)) return null;
    const wirt = document.createElement("div"), fr = document.createElement("iframe"); wirt.setAttribute("data-tropfen-off", ""); wirt.style.cssText = "all:initial;" + stil;
    fr.src = chrome.runtime.getURL("chat.html?m=" + marke); fr.title = "Tropfen"; fr.style.cssText = "display:block;width:100%;height:100%;border:0;background:transparent;color-scheme:normal";
    wirt.attachShadow({ mode: "closed" }).append(fr); const r = { marke, wirt, fr }; rahmen.set(marke, r); return r;
  }
  const weg = r => { if (r) { rahmen.delete(r.marke); r.wirt.remove(); } };
  async function kernDa() { if (!kern) { kern = neu("kern", {}, "position:fixed;left:-20px;top:-20px;width:1px;height:1px;opacity:0;pointer-events:none").then(r => { if (r) document.documentElement.append(r.wirt); return r; }); } return kern; }

  // ---------------------------------------------------------------- lesen
  const Q32 = /[qwertzuiopasdfghjklyxcvbnm234567]{80,}/i, KURZ = /[qwertzuiopasdfghjklyxcvbnm234567]{40,}/i, fertig = new WeakMap(), sicht = new WeakMap();
  const stil = document.createElement("style"); stil.textContent = "[data-tropfen-zu]{display:block!important;max-height:1.4em!important;overflow:hidden!important;opacity:.45!important;word-break:break-all!important}";
  const auge = new IntersectionObserver(l => { for (const e of l) if (e.isIntersecting) { auge.unobserve(e.target); const f = sicht.get(e.target); if (f) f(); } }, { rootMargin: "200px" });
  /** Kleinstes Element, das den ganzen Geheimtext enthält (lange Nachrichten bestehen manchmal aus mehreren Stücken) */
  function huelle(el) {
    let code = (el.textContent || "").replace(/\s+/g, "");
    for (let p = el.parentElement, i = 0; p && i < 4; p = p.parentElement, i++) {
      const t = (p.textContent || "").replace(/\s+/g, ""); if (t === code) continue; if (!/^[qwertzuiopasdfghjklyxcvbnm234567]+$/i.test(t)) break;
      el = p; code = t;
    }
    const m = Q32.exec(code); return m && m[0].length === code.length ? [el, code] : m && code.length < m[0].length + 40 ? [el, m[0]] : null;
  }
  function pruefen(el) {
    if (!an || C.editable(el) || el.closest("[data-tropfen-off],[contenteditable=true],textarea,script,style")) return;
    if (hier.mehr) { const m = el.closest("[data-id],[role=row],div")?.querySelector(hier.mehr); if (m) { sicht.set(el, () => { m.click(); setTimeout(() => pruefen(el), 400); }); auge.observe(el); return; } }
    const h = huelle(el); if (!h) return; const [ganz, code] = h, da = fertig.get(ganz);
    if (da && da.code === code && da.r && da.r.wirt.isConnected) return; if (da && da.r) weg(da.r);
    const eintrag = { code, r: null }; fertig.set(ganz, eintrag);
    sicht.set(ganz, async () => {
      await kernDa(); const s = getComputedStyle(ganz), r = await neu("lesen", { text: code, farbe: s.color, schrift: s.fontSize }, "display:block;width:100%;min-width:min(260px,60vw);height:44px;margin:2px 0");
      if (!r || fertig.get(ganz) !== eintrag) return weg(r);
      eintrag.r = r; r.beiHoehe = px => { r.wirt.style.height = px + "px"; }; r.beiErgebnis = gut => { if (gut) ganz.setAttribute("data-tropfen-zu", ""); else ganz.removeAttribute("data-tropfen-zu"); };
      ganz.after(r.wirt);
    });
    auge.observe(ganz);
  }
  function suchen(wurzel) {
    if (!an || !wurzel || !wurzel.isConnected) return;
    const w = document.createTreeWalker(wurzel, NodeFilter.SHOW_TEXT); for (let n = w.currentNode.nodeType === 3 ? w.currentNode : w.nextNode(); n; n = w.nextNode()) if (n.data.length >= 40 && KURZ.test(n.data) && n.parentElement) pruefen(n.parentElement);
  }
  const offen = new Set(); let t = 0;
  const waechter = new MutationObserver(l => {
    for (const m of l) { if (m.type === "characterData") { if (m.target.parentElement) offen.add(m.target.parentElement); } else for (const n of m.addedNodes) { const e = n.nodeType === 1 ? n : n.parentElement; if (e && !rahmenWirt(e)) offen.add(e); } }
    if (offen.size && !t) t = setTimeout(() => { t = 0; const j = [...offen]; offen.clear(); for (const e of j) suchen(e); }, 250);
  });
  const rahmenWirt = e => { for (const r of rahmen.values()) if (r.wirt === e) return true; return false; };

  // ---------------------------------------------------------------- schreiben
  let knopf = null, zeile = null, feld = null, jetzt = "";
  const feldFinden = () => [...document.querySelectorAll(hier.feld)].filter(sichtbar).pop() || null;
  /** Kennung des offenen Chats: gesalzener Hash – der Name selbst wird nirgends gespeichert */
  async function chatKennung() {
    const n = hier.chat && document.querySelector(hier.chat)?.textContent.trim() || location.pathname + location.hash, v = await L.get(WAHL), w = v[WAHL] || {};
    if (!w.salz) { w.salz = zufall(); await L.set({ [WAHL]: w }); }
    const h = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${w.salz}|${location.hostname}|${n}`))); return Array.from(h.subarray(0, 10), x => x.toString(16).padStart(2, "0")).join("");
  }
  function legen() {
    if (!knopf) return; const f = feldFinden(); if (f !== feld) { feld = f; if (!f && zeile) schliessen(false); }
    if (!f) { knopf.style.display = "none"; return; }
    const r = f.getBoundingClientRect(); knopf.style.display = zeile ? "none" : "";
    knopf.style.top = Math.max(0, r.top - 30) + "px"; knopf.style.left = Math.max(4, r.right - 34) + "px";
    if (zeile) { const s = zeile.wirt.style, b = Math.max(300, r.width + 24); s.left = Math.max(4, Math.min(innerWidth - b - 4, r.left - 12)) + "px"; s.width = b + "px"; s.bottom = Math.max(4, innerHeight - r.bottom - 6) + "px"; }
  }
  async function oeffnen() {
    if (zeile || !feldFinden()) return; const chat = await chatKennung(); await kernDa();
    const r = await neu("schreiben", { chat, grenze: hier.grenze, website: location.hostname }, "position:fixed;z-index:2147483646;height:104px;border-radius:12px;box-shadow:0 6px 24px rgba(0,0,0,.35);overflow:hidden"); if (!r) return;
    zeile = r; r.beiHoehe = px => { r.wirt.style.height = px + "px"; legen(); }; document.documentElement.append(r.wirt); legen(); merken(chat, true);
  }
  function schliessen(vonHand = true) { const z = zeile; zeile = null; weg(z); if (vonHand) chatKennung().then(c => merken(c, false)); legen(); }
  async function merken(chat, offen_) { const v = await L.get(WAHL), w = v[WAHL] || {}; w.offen = { ...(w.offen || {}) }; if (offen_) w.offen[chat] = 1; else delete w.offen[chat]; await L.set({ [WAHL]: w }); }
  const enthaelt = (f, code) => (getText(f) || "").replace(/\s+/g, "").includes(code.replace(/\s+/g, ""));
  /** Geheimtext ins Feld der Website setzen; manche Editoren nehmen nur Eingefügtes an */
  async function einsetzen(f, code) {
    setText(f, code); await schlafe(80); if (enthaelt(f, code)) return true;
    const dt = new DataTransfer(); dt.setData("text/plain", code); f.focus(); f.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true })); await schlafe(200); return enthaelt(f, code);
  }
  async function abschicken(f) {
    for (let i = 0; i < 12; i++) {                                         // der Knopf erscheint oft erst, wenn die Website den Text bemerkt hat
      const k = hier.senden && [...document.querySelectorAll(hier.senden)].map(x => x.closest("button,[role=button]") || x).filter(sichtbar).pop();
      if (k && !k.disabled && k.getAttribute("aria-disabled") !== "true") { k.click(); break; }
      if (!hier.senden || i === 11) { for (const art of ["keydown", "keypress", "keyup"]) f.dispatchEvent(new KeyboardEvent(art, { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true, cancelable: true })); break; }
      await schlafe(60);
    }
    for (let i = 0; i < 25; i++) { await schlafe(80); const x = feldFinden(); if (!x || !(getText(x) || "").trim()) return true; }
    return false;
  }
  /** codes nacheinander senden → {ok, gesendet, grund} */
  async function senden(codes) {
    let n = 0;
    for (const c of codes) {
      const f = feldFinden(); if (!f) return { ok: false, gesendet: n, grund: "feld" };
      if ((getText(f) || "").trim()) return { ok: false, gesendet: n, grund: "belegt" };          // dort steht ein Entwurf: nicht überschreiben
      if (!await einsetzen(f, c)) return { ok: false, gesendet: n, grund: "einsetzen" };
      if (!await abschicken(f)) return { ok: false, gesendet: n, grund: "abschicken" };
      n++;
    }
    return { ok: true, gesendet: n };
  }
  /** Verschlüsselte Datei: wie eingefügt in den Chat legen – die Website zeigt dann ihre eigene Vorschau zum Senden */
  const stuecke = new Map();
  function datei(m) {
    const s = stuecke.get(m.marke) || []; s[m.nr] = Uint8Array.from(atob(m.b64), c => c.charCodeAt(0)); stuecke.set(m.marke, s); if (m.nr + 1 < m.von) return { ok: true };
    stuecke.delete(m.marke); const f = feldFinden(); if (!f) return { ok: false };
    const dt = new DataTransfer(); dt.items.add(new File(s, m.name, { type: "application/octet-stream" })); f.focus(); f.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt, bubbles: true, cancelable: true })); return { ok: true };
  }
  chrome.runtime.onMessage.addListener((m, _von, antwort) => {
    const r = m && m.marke && rahmen.get(m.marke); if (!r) return;
    if (m.tropfen === "hoehe" && r.beiHoehe) r.beiHoehe(Math.max(24, Math.min(600, Math.ceil(+m.h || 0))));
    if (m.tropfen === "ergebnis" && r.beiErgebnis) r.beiErgebnis(!!m.gut);
    if (m.tropfen === "zu" && r === zeile) schliessen();
    if (m.tropfen === "senden" && r === zeile) { senden((m.codes || []).map(String)).then(antwort); return true; }
    if (m.tropfen === "datei" && r === zeile) antwort(datei(m));
  });

  // ---------------------------------------------------------------- an und aus
  async function einstellen(v) {
    const soll = !v || v.chat !== false; if (soll === an && knopf) return; an = soll;
    if (!an) { waechter.disconnect(); for (const r of [...rahmen.values()]) weg(r); kern = zeile = null; if (knopf) knopf.style.display = "none"; document.querySelectorAll("[data-tropfen-zu]").forEach(e => e.removeAttribute("data-tropfen-zu")); return; }
    if (!knopf) {
      knopf = document.createElement("button"); knopf.type = "button"; knopf.append(schloss()); knopf.title = T("chat_schreiben"); knopf.setAttribute("data-tropfen-off", "");
      knopf.style.cssText = "position:fixed;z-index:2147483645;width:26px;height:26px;padding:0;border:0;border-radius:7px;background:#3b6fe0;color:#fff;cursor:pointer;opacity:.9;display:none";
      knopf.addEventListener("mousedown", e => e.preventDefault()); knopf.addEventListener("click", e => { if (e.isTrusted) oeffnen(); }); document.documentElement.append(knopf); (document.head || document.documentElement).append(stil);
      setInterval(async () => {                                            // Messenger wechseln den Chat, ohne die Seite neu zu laden
        if (!an) return; legen(); if (!feld) return; const c = await chatKennung().catch(() => ""); if (!c || c === jetzt) return; jetzt = c;
        const v = await L.get(WAHL), auf = (v[WAHL]?.offen || {})[c]; if (zeile) schliessen(false); if (auf) oeffnen();
      }, 700);
      addEventListener("resize", legen); addEventListener("scroll", legen, true);
    }
    waechter.observe(document.body, { childList: true, subtree: true, characterData: true }); suchen(document.body); legen();
  }
  L.get("tropfen.seiten").then(v => einstellen(v["tropfen.seiten"]), () => einstellen());
  chrome.storage.onChanged.addListener((ch, b) => { if (b === "local" && ch["tropfen.seiten"]) einstellen(ch["tropfen.seiten"].newValue); });
})();
