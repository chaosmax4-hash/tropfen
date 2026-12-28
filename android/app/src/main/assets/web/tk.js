/* tkweb – zeichnet den tkinter-Widgetbaum von Tropfen als HTML und meldet Eingaben zurück.
   Nachrichten von Python: tkRecv('{"t":"ops","ops":[…]}'); an Python: TkBridge.post(json) (Android) bzw. POST /ev. */
'use strict';
(function () {
  if (window.zuAlt) return;            // index.html zeigt schon, was hilft
  // Alte Handys ohne Updates zeigen die Seite mit einer alten „Android System WebView“ (Android 11: 83, Android 8: 58). Was dort fehlt, steht hier
  // und in tk.css unter „ohne-gap“; was noch älter ist, erkennt index.html und sagt, was zu tun ist.
  if (!Element.prototype.replaceChildren) {                                 // gibt es erst ab 86
    Element.prototype.replaceChildren = function (...neu) { while (this.lastChild) this.removeChild(this.lastChild); this.append(...neu); };
  }
  const ABSTAND = (() => {                                                  // „gap“ zwischen Bausteinen einer Zeile gibt es erst ab 84
    const p = document.createElement('div'); p.style.cssText = 'position:absolute;visibility:hidden;display:flex;flex-direction:column;row-gap:1px';
    p.append(document.createElement('div'), document.createElement('div')); document.body.appendChild(p);
    const ok = p.scrollHeight === 1; document.body.removeChild(p); return ok;
  })();
  if (!ABSTAND) document.documentElement.classList.add('ohne-gap');
  const N = new Map();                 // id -> Knoten
  const layoutDirty = new Set();
  const gridCheck = new Set();
  let winsDirty = false;
  const winsEl = document.getElementById('wins');
  const overlay = document.getElementById('overlay');
  const toasts = document.getElementById('toasts');
  const splash = document.getElementById('splash');
  const hold = document.createElement('div'); hold.className = 'tk-hold'; document.body.appendChild(hold);
  const dialogs = new Map();           // did -> {el, close(r)}
  const touch = matchMedia('(pointer: coarse)').matches;
  let popup = null;

  // ------------------------------------------------------------ Aussehen und Sprache (Nachrichten „thema“ und „texte“, tkweb/core.py)
  let TEXTE = {};
  function T(text, ...werte) {               // deutscher Text -> Sprache der Anwendung; {0}, {1} = eingesetzte Werte
    return (TEXTE[text] || text).replace(/\{(\d)\}/g, (m, i) => (werte[i] === undefined ? m : String(werte[i])));
  }
  const mqDunkel = matchMedia('(prefers-color-scheme: dark)');
  let systemDunkel = mqDunkel.matches, systemSchrift = 1, thema = { modus: 'system', skala: 1 };
  try { thema = Object.assign(thema, JSON.parse(localStorage.getItem('tk-thema') || '{}')); } catch (e) { /* ohne Gedächtnis */ }
  function themaAnwenden() {
    const r = document.documentElement, modus = thema.modus === 'system' ? (systemDunkel ? 'dunkel' : 'hell') : thema.modus;
    r.dataset.modus = modus; r.style.setProperty('--skala', String(Math.min(3, Math.round((+thema.skala || 1) * systemSchrift * 100) / 100)));
    if (window.TkBridge && window.TkBridge.leisten) window.TkBridge.leisten(getComputedStyle(r).getPropertyValue('--seite').trim(), modus !== 'hell');
    for (const n of N.values()) if (n.box && n.box.classList.contains('tk-grid')) gridCheck.add(n.id);
  }
  mqDunkel.addEventListener('change', (e) => { systemDunkel = e.matches; themaAnwenden(); });
  window.tkSystemDunkel = (an) => { systemDunkel = !!an; themaAnwenden(); };      // Android meldet den Nachtmodus des Handys …
  window.tkSystemSchrift = (f) => { systemSchrift = Math.min(2, Math.max(0.8, +f || 1)); themaAnwenden(); };      // … und die Schriftgröße aus seinen Einstellungen („A−“ und „A+“ kommen dazu)
  themaAnwenden();

  function el(tag, cls, parent, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }

  // Startbild: hier läuft Python noch nicht – Sprache des Geräts
  const START = { de: ['Tropfen startet …', 'Tropfen konnte nicht starten:'], zh: ['Tropfen 正在启动…', 'Tropfen 无法启动：'],
    ja: ['Tropfen を起動しています…', 'Tropfen を起動できませんでした：'] }[(navigator.language || 'de').slice(0, 2).toLowerCase()]
    || ['Tropfen is starting …', 'Tropfen could not start:'];
  splash.querySelector('.msg').textContent = START[0];

  // ------------------------------------------------------------ Verbindung
  let sse = null;
  function send(obj) {
    const s = JSON.stringify(obj);
    if (window.TkBridge && window.TkBridge.post) { window.TkBridge.post(s); return; }
    fetch('ev', { method: 'POST', body: s, headers: { 'Content-Type': 'application/json' } }).catch(() => {});
  }
  function ev(id, k, extra) { send(Object.assign({ t: 'ev', id: id, k: k }, extra || {})); }
  // Tippen und Rollen melden, auch wenn kein Feld davon betroffen ist: Daran misst Tropfen, ob noch jemand da ist (höchstens alle 20 s)
  let wach = 0;
  for (const e of ['pointerdown', 'keydown', 'scroll']) {
    addEventListener(e, () => { const j = Date.now(); if (j - wach > 20000) { wach = j; send({ t: 'wach' }); } }, { capture: true, passive: true });
  }
  window.tkSend = send;
  window.tkRecv = function (text) {
    let msg;
    try { msg = typeof text === 'string' ? JSON.parse(text) : text; } catch (e) { console.error(e); return; }
    try { handle(msg); } catch (e) { console.error(e); toast(T('Anzeigefehler: {0}', e && e.message || e), 'err'); }
  };
  window.tkFatal = function (text) {
    splash.classList.remove('gone');
    splash.querySelector('.msg').textContent = START[1];
    let pre = splash.querySelector('.err');
    if (!pre) pre = el('div', 'err', splash);
    pre.textContent = text;
  };
  function hello() {
    send({ t: 'hello', w: innerWidth, h: innerHeight, dpr: devicePixelRatio || 1, touch: touch });
  }
  let gotSnapshot = false;
  function connect() {
    if (window.TkBridge && window.TkBridge.post) {
      // Python startet evtl. erst noch: „hello“ wiederholen, bis das erste Bild kommt
      hello();
      const t = setInterval(() => { if (gotSnapshot) clearInterval(t); else hello(); }, 1500);
      return;
    }
    sse = new EventSource('stream');
    sse.onmessage = (e) => window.tkRecv(e.data);
    sse.onopen = () => hello();
  }

  // ------------------------------------------------------------ Nachrichten
  let firstDraw = true;
  function handle(msg) {
    if (msg.t !== 'ops') return;
    let snap = false;
    for (const op of msg.ops) {
      if (op.op === 'reset') { snap = true; gotSnapshot = true; }
      if (op.op === 'rehello') { hello(); continue; }
      try { applyOp(op); } catch (e) { console.error(op, e); }
    }
    finish();
    if (snap) {
      const vis = [...N.values()].filter(n => n.isWin && !n.el.classList.contains('hidden')).length;
      send({ t: 'call', what: 'rendered', widgets: N.size, windows: vis, first: firstDraw });
      firstDraw = false;
    }
  }
  function applyOp(op) {
    switch (op.op) {
      case 'reset': reset(); break;
      case 'thema':
        thema = { modus: op.modus || 'system', skala: +op.skala || 1 };
        try { localStorage.setItem('tk-thema', JSON.stringify(thema)); } catch (e) { /* ohne Gedächtnis */ }
        themaAnwenden(); break;
      case 'texte': TEXTE = op.texte || {}; document.documentElement.lang = op.sprache || 'de'; break;
      case 'w': upsert(op); break;
      case 'del': remove(op.id); break;
      case 'text': textOp(op); break;
      case 'see': seeOp(op); break;
      case 'yview': yviewOp(op); break;
      case 'yscroll': yscrollOp(op); break;
      case 'focus': focusOp(op); break;
      case 'dlg': openDialog(op); break;
      case 'dlgclose': closeDialog(op.did, true); break;
      case 'fsl': fsListing(op); break;
      case 'fsmsg': if (op.err) toast(op.err, 'err'); break;
      case 'toast': toast(op.text, op.kind); break;
      case 'clip': clip(op.text); break;
      case 'treesee': break;
      case 'bell': break;
    }
  }
  function finish() {
    for (let i = 0; i < 3 && layoutDirty.size; i++) {
      const ids = [...layoutDirty]; layoutDirty.clear();
      for (const id of ids) { const n = N.get(id); if (n) layout(n); }
    }
    if (winsDirty) { winsDirty = false; updateWindows(); }
    if (gridCheck.size) requestAnimationFrame(runGridChecks);
  }
  function reset() {
    for (const n of N.values()) { if (n.el && n.el.parentNode) n.el.remove(); }
    N.clear(); layoutDirty.clear();
    for (const d of [...dialogs.keys()]) closeDialog(d, true);
  }

  // ------------------------------------------------------------ Knoten
  function upsert(s) {
    let n = N.get(s.id);
    if (!n) {
      n = create(s);
      N.set(s.id, n);
      const p = N.get(s.p);
      if (p) { p.kids.add(n.id); layoutDirty.add(p.id); }
      if (!n.isWin) hold.appendChild(n.el);
    }
    n.s = s; n.o = s.o || {};
    apply(n);
    const g = JSON.stringify(s.g || null);
    if (g !== n.gkey) {
      const old = n.gcont; n.gkey = g; n.g = s.g || null;
      n.gcont = containerOf(n);
      if (old !== undefined && old !== n.gcont) layoutDirty.add(old);
      if (n.gcont) layoutDirty.add(n.gcont);
    }
    const lk = JSON.stringify([s.pack || null, s.gc || null, s.gr || null]);
    if (lk !== n.lkey) { n.lkey = lk; layoutDirty.add(n.id); }
    if (n.isWin) winsDirty = true;
  }
  function containerOf(n) {
    const g = n.g;
    if (!g) return n.s.p;
    if (g.m === 'canvas') return g.canvas;
    if (g.m === 'tab') return g.nb;
    return n.s.p;
  }
  function remove(id) {
    const n = N.get(id);
    if (!n) return;
    for (const k of [...n.kids]) remove(k);
    const p = N.get(n.s.p);
    if (p) { p.kids.delete(id); layoutDirty.add(p.id); }
    if (n.gcont !== undefined && n.gcont !== n.s.p) layoutDirty.add(n.gcont);
    if (n.el) n.el.remove();
    if (n.styleEl) n.styleEl.remove();
    if (n.ro) n.ro.disconnect();
    N.delete(id);
    if (n.isWin) winsDirty = true;
  }

  function create(s) {
    const n = { id: s.id, cls: s.cls, kids: new Set(), s: s, o: {}, el: null, box: null, seq: 0 };
    const id = s.id;
    switch (s.cls) {
      case 'Tk': case 'Toplevel': {
        n.isWin = true;
        n.el = el('section', 'tkwin hidden', winsEl);
        const head = el('header', 'tkhead', n.el);
        n.titleEl = el('div', 'tktitle', head);
        const x = el('button', 'tkclose', head, '×'); x.title = T('Schließen'); x.setAttribute('aria-label', T('Schließen'));
        x.onclick = () => ev(id, 'close');
        n.box = el('div', 'tkbody', n.el);
        break;
      }
      case 'LabelFrame': {
        n.el = el('fieldset', 'tklf');
        n.legend = el('legend', '', n.el);
        n.box = el('div', 'tklf-box', n.el);
        break;
      }
      case 'Label': n.el = el('div', 'tklabel'); break;
      case 'Button': {
        n.el = el('button', 'tkbtn'); n.el.type = 'button';
        n.el.addEventListener('click', () => { closePopup(); ev(id, 'invoke'); });
        break;
      }
      case 'Checkbutton': case 'Radiobutton': {
        const radio = s.cls === 'Radiobutton';
        n.el = el('label', radio ? 'tkradio' : 'tkcheck');
        n.input = el('input', '', n.el); n.input.type = radio ? 'radio' : 'checkbox';
        n.span = el('span', '', n.el);
        n.input.addEventListener('change', () => {
          if (radio) ev(id, 'radio'); else ev(id, 'check', { v: n.input.checked });
        });
        break;
      }
      case 'Entry': case 'Spinbox': {
        n.el = el('input', s.cls === 'Spinbox' ? 'tkspin' : 'tkentry');
        n.el.type = 'text'; n.el.autocomplete = 'off'; n.el.spellcheck = false;
        n.el.setAttribute('autocapitalize', 'off'); n.el.setAttribute('autocorrect', 'off');
        n.input = n.el;
        n.el.addEventListener('input', () => { n.seq++; ev(id, 'input', { v: n.el.value, seq: n.seq }); });
        n.el.addEventListener('keydown', (e) => { if (e.key === 'Enter') { ev(id, 'key', { key: 'Return' }); } });
        hookFocus(n);
        break;
      }
      case 'Combobox': {
        n.el = el('span', 'tkcombo-holder');
        hookFocus(n);
        break;
      }
      case 'Scale': {
        n.el = el('input', 'tkscale'); n.el.type = 'range';
        n.el.addEventListener('input', () => ev(id, 'input', { v: parseFloat(n.el.value) }));
        break;
      }
      case 'Progressbar': n.el = el('div', 'tkprog'); n.bar = el('div', '', n.el); break;
      case 'Scrollbar': case 'Hidden': n.el = el('span', 'tk-hold'); break;
      case 'Separator': n.el = el('hr', 'tksep'); break;
      case 'Text': {
        n.el = el('div', 'tktext');
        n.text = { runs: [], seq: 0 };
        n.mode = null;
        break;
      }
      case 'Canvas': n.el = el('div', 'tkcanvas'); n.box = n.el; break;
      case 'Treeview': {
        n.el = el('div', 'tktree');
        n.table = el('table', '', n.el);
        n.thead = el('thead', '', n.table); n.tbody = el('tbody', '', n.table);
        n.tbody.addEventListener('click', (e) => {
          const tr = e.target.closest('tr'); if (!tr) return;
          const iid = tr.dataset.iid; let sel = [iid];
          if ((n.o.selectmode || 'extended') === 'none') return;
          ev(id, 'tree_select', { sel: sel });
          for (const r of n.tbody.children) r.classList.toggle('sel', r.dataset.iid === iid);
        });
        n.tbody.addEventListener('dblclick', (e) => {
          const tr = e.target.closest('tr'); if (tr) ev(id, 'dblclick', { iid: tr.dataset.iid });
        });
        break;
      }
      case 'Notebook': {
        n.el = el('div', 'tknb'); n.tabs = el('div', 'tknb-tabs', n.el); n.box = el('div', 'tknb-body', n.el);
        break;
      }
      case 'Listbox': n.el = el('div', 'tklist'); break;
      default: n.el = el('div', 'tkframe'); n.box = n.el;
    }
    if (!n.box) n.box = n.el;
    if (s.k) n.el.classList.add('k-' + s.k);                // Baustein der Anwendung (Fluss, Reiter …)
    if (s.k === 'Reiter') {
      n.el.addEventListener('scroll', () => randPruefen(n.el), { passive: true });
      if (window.ResizeObserver) { n.ro = new ResizeObserver(() => randPruefen(n.el)); n.ro.observe(n.el); }
    }
    n.el.dataset.tk = String(id);
    return n;
  }

  function hookFocus(n) {
    const target = () => n.input || n.el;
    n.el.addEventListener('focusin', () => { if (has(n, 'FocusIn')) ev(n.id, 'focus'); else if (n.cls === 'Combobox') ev(n.id, 'focus'); });
    n.el.addEventListener('focusout', () => { if (has(n, 'FocusOut')) ev(n.id, 'blur'); });
    return target;
  }
  function has(n, seq) { return !!(n.s.b && n.s.b.indexOf(seq) >= 0); }

  // ------------------------------------------------------------ Optionen anwenden
  const PT = 1.45;
  function groesse(pt) { return `calc(var(--skala) * ${Math.max(10, Math.round(pt * PT * 10) / 10)}px)`; }
  function fontCss(f, st) {
    if (!f) return;
    st.fontFamily = f.mono ? 'ui-monospace, "Roboto Mono", "Cascadia Mono", Consolas, monospace' : '';
    st.fontSize = groesse(f.size);
    st.fontWeight = f.bold ? '700' : '';
    st.fontStyle = f.italic ? 'italic' : '';
  }
  function common(n) {
    const o = n.o, st = n.el.style;
    const stil = /^(\w+)\.T\w+$/.exec(o.style || ''), klasse = stil ? 's-' + stil[1] : '';      // „Haupt.TButton“ -> s-Haupt (tk.css)
    if (klasse !== (n.klasse || '')) {
      if (n.klasse) n.el.classList.remove(n.klasse);
      if (klasse) n.el.classList.add(klasse);
      n.klasse = klasse;
      if (klasse === 's-ReiterAn') requestAnimationFrame(() => n.el.scrollIntoView({ block: 'nearest', inline: 'center' }));
    }
    if (o.font) fontCss(o.font, st);
    if (o.foreground !== undefined) st.color = o.foreground || '';
    if (o.background !== undefined && n.cls !== 'Tk' && n.cls !== 'Toplevel') st.backgroundColor = o.background || '';
    if (o.padding) {
      const p = o.padding; n.box.style.padding = `${p[1]}px ${p[2]}px ${p[3]}px ${p[0]}px`;
    } else if (o.padx !== undefined || o.pady !== undefined) {
      if (n.cls === 'Text') { /* im Textfeld */ } else n.box.style.padding = `${o.pady || 0}px ${o.padx || 0}px`;
    }
    const dis = (n.s.st || []).indexOf('disabled') >= 0;
    n.disabled = dis;
    if (o.cursor === 'watch' && (n.cls === 'Tk' || n.cls === 'Toplevel')) n.busy = true; else if (n.isWin) n.busy = false;
  }
  function textAlign(o) {
    const a = o.anchor || 'w';
    if (o.justify && o.justify !== 'left') return o.justify === 'right' ? 'right' : 'center';
    if (a === 'e' || a === 'ne' || a === 'se') return 'right';
    if (a === 'center' || a === 'n' || a === 's') return 'center';
    return '';
  }
  function setText(e, t) { if (e.textContent !== t) e.textContent = t; }

  function apply(n) {
    const o = n.o;
    common(n);
    switch (n.cls) {
      case 'Tk': case 'Toplevel': {
        const w = n.s.win || {};
        setText(n.titleEl, w.title || '');
        break;
      }
      case 'LabelFrame': setText(n.legend, o.text || ''); n.legend.style.display = o.text ? '' : 'none'; break;
      case 'Label': {
        setText(n.el, o.text == null ? '' : String(o.text));
        n.el.style.textAlign = textAlign(o);
        n.el.style.minWidth = o.width ? `min(${Math.abs(o.width)}ch, 100%)` : '';
        n.el.style.maxWidth = o.wraplength ? `min(${o.wraplength}px, 100%)` : '';
        const click = has(n, 'Button:1');
        n.el.classList.toggle('click', click);
        if (click && !n.clickHooked) {
          n.clickHooked = true;
          n.el.addEventListener('click', (e) => ev(n.id, 'click', { x: e.offsetX, y: e.offsetY }));
        }
        break;
      }
      case 'Button': {
        setText(n.el, o.text || '');
        n.el.disabled = n.disabled;
        n.el.style.minWidth = o.width ? `min(${Math.abs(o.width) * 0.62 + 2}em, 100%)` : '';
        n.el.classList.toggle('default', o.default === 'active');
        break;
      }
      case 'Checkbutton': case 'Radiobutton': {
        setText(n.span, o.text || '');
        n.input.checked = !!o.checked;
        n.input.disabled = n.disabled;
        n.el.classList.toggle('disabled', n.disabled);
        if (n.cls === 'Radiobutton') n.input.name = 'g' + (o.group || n.id);
        break;
      }
      case 'Entry': case 'Spinbox': applyEntry(n); break;
      case 'Combobox': applyCombo(n); break;
      case 'Scale': {
        n.el.min = o.from; n.el.max = o.to; n.el.step = o.resolution || 'any';
        if (document.activeElement !== n.el) n.el.value = o.value;
        n.el.disabled = n.disabled;
        break;
      }
      case 'Progressbar': {
        const ind = o.mode === 'indeterminate';
        n.el.classList.toggle('ind', ind && !!o.running);
        const f = o.maximum ? Math.max(0, Math.min(1, (o.value || 0) / o.maximum)) : 0;
        n.bar.style.width = (ind ? (o.running ? 35 : 0) : f * 100) + '%';
        n.el.style.width = o.length ? `min(${o.length}px, 100%)` : '';
        break;
      }
      case 'Separator': n.el.classList.toggle('v', o.orient === 'vertical'); break;
      case 'Text': applyText(n); break;
      case 'Canvas': layoutDirty.add(n.id); break;
      case 'Treeview': applyTree(n); break;
      case 'Notebook': layoutDirty.add(n.id); break;
      case 'Listbox': applyList(n); break;
    }
  }

  function applyEntry(n) {
    const o = n.o, e = n.el;
    if (o.seq === undefined || o.seq >= n.seq) {
      const soll = o.value === undefined || o.value === null ? '' : String(o.value);
      if (e.value !== soll) e.value = soll;
      if (o.seq !== undefined) n.seq = Math.max(n.seq, o.seq);
    }
    e.type = o.show ? 'password' : 'text';
    if (n.cls === 'Spinbox') e.inputMode = 'decimal';
    e.disabled = n.disabled;
    e.readOnly = (n.s.st || []).indexOf('readonly') >= 0;
    e.style.width = o.width ? `min(${Math.abs(o.width) + 2}ch, 100%)` : '';
    e.style.setProperty('--req-w', o.width ? `${Math.min(Math.abs(o.width) + 2, 34)}ch` : '16ch');
    e.style.textAlign = o.justify === 'right' ? 'right' : o.justify === 'center' ? 'center' : '';
  }

  function applyCombo(n) {
    const o = n.o, ro = (n.s.st || []).indexOf('readonly') >= 0;
    const values = o.values || [];
    const val = o.value === undefined || o.value === null ? '' : String(o.value);
    const kind = ro ? 'select' : 'input';
    if (n.kind !== kind) {
      n.kind = kind; n.el.textContent = '';
      if (ro) {
        n.input = el('select', 'tkcombo', n.el);
        n.input.addEventListener('change', () => { n.seq++; ev(n.id, 'select', { v: n.input.value, seq: n.seq }); });
      } else {
        const wrap = el('span', 'tkcombo-wrap', n.el);
        n.input = el('input', 'tkcombo', wrap); n.input.type = 'text'; n.input.autocomplete = 'off';
        n.input.spellcheck = false;
        const b = el('button', '', wrap); b.type = 'button'; b.tabIndex = -1;
        b.addEventListener('click', (e) => { e.preventDefault(); openPopup(n, b); });
        n.input.addEventListener('input', () => { n.seq++; ev(n.id, 'input', { v: n.input.value, seq: n.seq }); });
        n.input.addEventListener('keydown', (e) => { if (e.key === 'Enter') ev(n.id, 'key', { key: 'Return' }); });
        n.wrapBtn = b;
      }
      n.valuesKey = null;
    }
    const inp = n.input;
    if (ro) {
      const key = JSON.stringify([values, val]);
      if (key !== n.valuesKey) {
        n.valuesKey = key; inp.textContent = '';
        const vs = values.slice();
        if (vs.indexOf(val) < 0) { const op = el('option', '', inp, val); op.value = val; op.hidden = val === ''; }
        for (const v of vs) { const op = el('option', '', inp, v); op.value = v; }
      }
      if (o.seq === undefined || o.seq >= n.seq) { if (inp.value !== val) inp.value = val; }
    } else {
      n.values = values;
      if (o.seq === undefined || o.seq >= n.seq) { if (inp.value !== val) inp.value = val; }
      if (n.wrapBtn) n.wrapBtn.disabled = n.disabled || !values.length;
    }
    if (o.seq !== undefined) n.seq = Math.max(n.seq, o.seq);
    inp.disabled = n.disabled;
    const w = o.width ? `min(${Math.abs(o.width) + 4}ch, 100%)` : '';
    (ro ? inp : n.el.firstChild).style.width = w;
    (ro ? inp : n.el.firstChild).style.setProperty('--req-w', o.width ? `${Math.min(Math.abs(o.width) + 4, 34)}ch` : '16ch');
  }

  function openPopup(n, anchor) {
    closePopup();
    const vals = n.values || [];
    if (!vals.length) return;
    const p = el('div', 'tkpop', document.body);
    const cur = n.input.value;
    for (const v of vals) {
      const d = el('div', v === cur ? 'cur' : '', p, v);
      d.addEventListener('click', () => {
        n.input.value = v; n.seq++;
        ev(n.id, 'select', { v: v, seq: n.seq });
        closePopup();
      });
    }
    const r = (n.input.parentNode || n.input).getBoundingClientRect();
    p.style.minWidth = Math.max(140, r.width) + 'px';
    const below = innerHeight - r.bottom;
    p.style.left = Math.max(6, Math.min(r.left, innerWidth - p.offsetWidth - 6)) + 'px';
    if (below > 220 || below > r.top) p.style.top = (r.bottom + 4) + 'px';
    else p.style.bottom = (innerHeight - r.top + 4) + 'px';
    popup = p;
    setTimeout(() => document.addEventListener('pointerdown', popDown, true), 0);
  }
  function popDown(e) { if (popup && !popup.contains(e.target)) closePopup(); }
  function closePopup() {
    if (!popup) return false;
    popup.remove(); popup = null; document.removeEventListener('pointerdown', popDown, true);
    return true;
  }

  // ------------------------------------------------------------ Text
  function tagClass(t) { return 't-' + t.replace(/[^A-Za-z0-9_-]/g, '_'); }
  function applyText(n) {
    const o = n.o;
    const editable = !n.disabled;
    const mode = editable ? 'edit' : 'rich';
    if (mode !== n.mode) {
      n.mode = mode; n.el.textContent = '';
      if (editable) {
        n.area = el('textarea', 'tktextarea', n.el);
        n.area.spellcheck = false; n.area.setAttribute('autocapitalize', 'off'); n.area.setAttribute('autocorrect', 'off');
        let timer = null;
        n.area.addEventListener('input', () => {
          n.text.local = (n.text.local || 0) + 1;
          clearTimeout(timer);
          timer = setTimeout(() => { n.seq++; ev(n.id, 'text', { v: n.area.value, seq: n.seq }); }, 120);
          n.text.pendingSeq = n.seq + 1;
        });
        n.area.addEventListener('blur', () => {
          if (timer) { clearTimeout(timer); timer = null; n.seq++; ev(n.id, 'text', { v: n.area.value, seq: n.seq }); }
        });
        n.rich = null;
      } else {
        n.rich = el('div', 'tkrich', n.el); n.area = null;
      }
      renderText(n);
    }
    const lines = o.height || 0;
    const target = n.area || n.rich;
    const lh = 1.42 * (o.font ? Math.max(10, o.font.size * PT) : 14.5);
    const hoch = (z) => `calc(var(--skala) * ${Math.round(z * lh)}px + 18px)`;
    target.style.height = lines ? hoch(lines) : '';
    target.style.minHeight = lines ? hoch(Math.min(lines, 3)) : '';
    if (o.font) fontCss(o.font, target.style);
    if (n.rich) n.rich.classList.toggle('nowrap', o.wrap === 'none');
    if (n.area) n.area.wrap = o.wrap === 'none' ? 'off' : 'soft';
    if (o.padx !== undefined || o.pady !== undefined) target.style.padding = `${(o.pady || 0) + 6}px ${(o.padx || 0) + 8}px`;
    // Tag-Stile
    const tags = o.tags || [];
    const css = tags.map(([t, c]) => {
      const r = [];
      if (c.font) {
        if (c.font.mono) r.push('font-family: ui-monospace, "Roboto Mono", Consolas, monospace');
        r.push('font-size:' + groesse(c.font.size));
        if (c.font.bold) r.push('font-weight:700');
        if (c.font.italic) r.push('font-style:italic');
      }
      if (c.foreground) r.push('color:' + c.foreground);
      if (c.background) r.push('background:' + c.background);
      if (c.underline) r.push('text-decoration:underline');
      if (c.overstrike) r.push('text-decoration:line-through');
      if (c.elide) r.push('display:none');
      if (c.klick) r.push('cursor:pointer');
      const z = [];                              // gilt wie in Tk für die ganze Zeile (Tags ihres ersten Zeichens)
      if (c.spacing1) z.push('margin-top:' + c.spacing1 + 'px');
      if (c.spacing3) z.push('margin-bottom:' + c.spacing3 + 'px');
      if (c.justify) z.push('text-align:' + c.justify);
      if (c.lmargin1 || c.lmargin2) z.push(`padding-left:${c.lmargin2 || 0}px;text-indent:${(c.lmargin1 || 0) - (c.lmargin2 || 0)}px`);
      return `[data-tk="${n.id}"] .${tagClass(t)}{${r.join(';')}}` + (z.length ? `\n[data-tk="${n.id}"] .z${tagClass(t)}{${z.join(';')}}` : '');
    }).join('\n');
    if (css !== n.css) {
      n.css = css;
      if (!n.styleEl) { n.styleEl = document.createElement('style'); document.head.appendChild(n.styleEl); }
      n.styleEl.textContent = css;
      n.klickTags = new Set(tags.filter(([t, c]) => c.klick).map(([t]) => t));
      if (n.rich) renderText(n);
    }
  }
  function fullText(n) { return n.text.runs.map(r => r[0]).join(''); }
  function runEl(n, text, tags) {
    if (!tags) return document.createTextNode(text);
    const s = document.createElement('span');
    const list = tags.split(' ');
    s.className = list.map(tagClass).join(' ');
    s.textContent = text;
    const klick = n.klickTags ? list.filter(x => n.klickTags.has(x)) : [];
    if (klick.length) {                      // antippbare Stelle (Text.tag_bind)
      s.classList.add('klick'); s.setAttribute('role', 'link'); s.tabIndex = 0;
      s.addEventListener('click', e => { e.stopPropagation(); ev(n.id, 'tag', { tags: klick }); });
      s.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); ev(n.id, 'tag', { tags: klick }); } });
    }
    return s;
  }
  function renderText(n) {
    if (n.area) {
      const v = fullText(n);
      if (n.area.value !== v) n.area.value = v;
    } else if (n.rich) {
      const atEnd = n.rich.scrollTop + n.rich.clientHeight >= n.rich.scrollHeight - 4;
      const frag = document.createDocumentFragment();
      n.zeilen = []; n.offen = null; n.laenge = 0;
      anhaengen(n, n.text.runs, frag);
      n.rich.textContent = ''; n.rich.appendChild(frag);
      if (atEnd && n.rich.scrollTop) n.rich.scrollTop = n.rich.scrollHeight;
    }
  }
  // Text zeilenweise aufbauen: jede Zeile ein Kasten (Abstand und Einzug wie in Tk), darin die Stellen mit Schrift und Farbe
  function anhaengen(n, runs, wohin) {
    for (const [t, tags] of runs) {
      for (let a = 0; a < t.length;) {
        if (!n.offen) {
          n.offen = el('div', 'zeile' + (tags ? ' ' + tags.split(' ').map(x => 'z' + tagClass(x)).join(' ') : ''), wohin);
          n.zeilen.push([n.laenge, n.offen]);
        }
        const e = t.indexOf('\n', a), ende = e < 0 ? t.length : e;
        if (ende > a) n.offen.appendChild(runEl(n, t.slice(a, ende), tags));
        else if (!n.offen.firstChild) n.offen.appendChild(runEl(n, '\u200b', tags));      // leere Zeile: Höhe ihrer Schrift
        n.laenge += ende - a + (e < 0 ? 0 : 1);
        if (e < 0) break;
        n.offen = null; a = e + 1;
      }
    }
  }
  function textOp(op) {
    const n = N.get(op.id); if (!n || !n.text) return;
    const stale = n.area && op.seq < n.seq;     // Benutzer tippt gerade weiter: alte Fassung nicht zurückschreiben
    if (op.full) { n.text.runs = op.full.slice(); if (!stale) renderText(n); return; }
    if (op.app) {
      for (const r of op.app) n.text.runs.push(r);
      if (stale) return;
      if (n.area) { n.area.value += op.app.map(r => r[0]).join(''); }
      else if (n.rich) {
        const atEnd = n.rich.scrollTop + n.rich.clientHeight >= n.rich.scrollHeight - 4;
        anhaengen(n, op.app, n.rich);
        if (atEnd) n.rich.scrollTop = n.rich.scrollHeight;
      }
    }
  }
  function scrollTarget(n) { return n.area || n.rich || n.el; }
  // Bildschirmposition eines Zeichens im Rich-Text (für see(): genau die Zeile, nicht nur ungefähr)
  function posRect(n, pos) {
    if (!n.rich || !n.zeilen || !n.zeilen.length) return null;
    let i = n.zeilen.length - 1;
    while (i > 0 && n.zeilen[i][0] > pos) i--;
    const root = n.zeilen[i][1]; pos -= n.zeilen[i][0];
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let k = 0, node;
    while ((node = w.nextNode())) {
      const L = node.data.length;
      if (k + L > pos) { const r = document.createRange(); r.setStart(node, pos - k); r.setEnd(node, Math.min(L, pos - k + 1)); return r.getBoundingClientRect(); }
      k += L;
    }
    return root.getBoundingClientRect();
  }
  function scrollerOf(el) {
    for (let p = el; p; p = p.parentElement)
      if (p.scrollHeight > p.clientHeight + 4 && /(auto|scroll)/.test(getComputedStyle(p).overflowY)) return p;
    return null;
  }
  function seeOp(op) {
    const n = N.get(op.id); if (!n) return;
    const t = scrollTarget(n);
    requestAnimationFrame(() => {
      const own = t.scrollHeight > t.clientHeight + 4;
      if (op.end) { if (own) t.scrollTop = t.scrollHeight; return; }
      // Text wächst mit dem Inhalt (z. B. Hilfe): das umgebende Fenster so scrollen, dass die Stelle oben steht
      const sc = own ? t : scrollerOf(t.parentElement), r = posRect(n, op.pos);
      if (sc && r) { sc.scrollTop += r.top - sc.getBoundingClientRect().top - (own ? sc.clientHeight / 3 : 12); return; }
      if (own) { const total = fullText(n).length || 1; t.scrollTop = t.scrollHeight * (op.pos / total) - t.clientHeight / 2; }
    });
  }
  function yviewOp(op) {
    const n = N.get(op.id); if (!n) return;
    const t = scrollTarget(n);
    requestAnimationFrame(() => { t.scrollTop = (t.scrollHeight - t.clientHeight) * op.f; });
  }
  function yscrollOp(op) {
    const n = N.get(op.id); if (!n) return;
    const t = scrollTarget(n);
    t.scrollTop += op.n * (op.what === 'pages' ? t.clientHeight * 0.9 : 40);
  }
  function focusOp(op) {
    const n = N.get(op.id); if (!n) return;
    const t = n.input || n.area || n.el;
    if (touch && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA')) return;   // keine Tastatur aufdrängen
    setTimeout(() => { try { t.focus({ preventScroll: true }); } catch (e) { } }, 30);
  }

  // ------------------------------------------------------------ Treeview, Listbox
  function applyTree(n) {
    const o = n.o;
    const showHead = String(o.show || '').indexOf('headings') >= 0;
    const showTree = String(o.show || 'tree headings').indexOf('tree') >= 0;
    const cols = o.cols || [];
    const key = JSON.stringify([cols, showHead, showTree, o.tree]);
    if (key !== n.headKey) {
      n.headKey = key; n.thead.textContent = '';
      if (showHead) {
        const tr = el('tr', '', n.thead);
        if (showTree) el('th', '', tr, (o.tree && o.tree[0]) || '');
        for (const c of cols) { const th = el('th', '', tr, c[1]); th.style.textAlign = c[2] === 'e' ? 'right' : c[2] === 'center' ? 'center' : 'left'; }
      }
    }
    const rows = o.rows || [];
    const tc = o.tagconf || {};
    const sel = new Set(o.sel || []);
    const frag = document.createDocumentFragment();
    for (const r of rows) {
      const [iid, depth, text, values, tags] = r;
      const tr = el('tr', sel.has(iid) ? 'sel' : '', frag);
      tr.dataset.iid = iid;
      if (showTree) { const td = el('td', '', tr, text); td.style.paddingLeft = (8 + depth * 16) + 'px'; }
      const idx = o.colidx || cols.map((c, i) => i);
      cols.forEach((c, k) => {
        const td = el('td', '', tr, values[idx[k]] !== undefined ? values[idx[k]] : '');
        td.style.textAlign = c[2] === 'e' ? 'right' : c[2] === 'center' ? 'center' : 'left';
      });
      for (const t of tags || []) {
        const c = tc[t]; if (!c) continue;
        if (c.foreground) tr.style.color = c.foreground;
        if (c.background) tr.style.background = c.background;
        if (c.font) fontCss(c.font, tr.style);
      }
    }
    n.tbody.textContent = ''; n.tbody.appendChild(frag);
    n.el.style.maxHeight = o.height ? Math.round((o.height + 1.3) * 34) + 'px' : '';
  }
  function applyList(n) {
    const o = n.o; n.el.textContent = '';
    (o.items || []).forEach((t, i) => {
      const d = el('div', (o.sel || []).indexOf(i) >= 0 ? 'sel' : '', n.el, t);
      d.addEventListener('click', () => { ev(n.id, 'list_select', { sel: [i] }); for (const x of n.el.children) x.classList.remove('sel'); d.classList.add('sel'); });
    });
  }

  // ------------------------------------------------------------ Anordnung
  const ANKER = { n: [-50, 0], ne: [-100, 0], e: [-100, -50], se: [-100, -100], s: [-50, -100], sw: [0, -100], w: [0, -50], center: [-50, -50] };   // place(anchor=…), Vorgabe nw
  const GEO_PROPS = ['transform', 'margin', 'flex', 'alignSelf', 'justifySelf', 'gridRow', 'gridColumn', 'order', 'minWidth',
    'minHeight', 'marginLeft', 'marginTop', 'position', 'left', 'top', 'width', 'height', 'paddingLeft', 'paddingRight',
    'paddingTop', 'paddingBottom'];
  function resetGeo(n) {
    const st = n.el.style;
    for (const p of GEO_PROPS) {
      if ((p === 'minWidth' && (n.cls === 'Label')) || ((p === 'width') && (n.cls === 'Progressbar'))) continue;
      if (p.startsWith('padding') && !n.ipad) continue;
      st[p] = '';
    }
    n.ipad = false;
    n.el.classList.remove('tk-sticky-ew');
  }
  function margins(g, dazu) {
    const px = g.padx || [0, 0], py = g.pady || [0, 0], d = dazu || 0;
    return `${py[0] + d}px ${px[1] + d}px ${py[1] + d}px ${px[0] + d}px`;
  }
  function ipad(n, g) {
    if (g.ipadx || g.ipady) {
      n.ipad = true;
      const st = n.el.style;
      if (g.ipady) { st.paddingTop = `calc(6px + ${g.ipady}px)`; st.paddingBottom = `calc(6px + ${g.ipady}px)`; }
      if (g.ipadx) { st.paddingLeft = `calc(14px + ${g.ipadx}px)`; st.paddingRight = `calc(14px + ${g.ipadx}px)`; }
    }
  }
  function managedKids(n) {
    const out = [];
    for (const id of n.kids) {
      const k = N.get(id);
      if (!k || k.isWin) continue;
      out.push(k);
    }
    return out;
  }
  const CONTAINERS = new Set(['Tk', 'Toplevel', 'Frame', 'LabelFrame', 'Canvas', 'Notebook']);
  function layout(n) {
    if (!CONTAINERS.has(n.cls)) return;
    if (n.cls === 'Canvas') return layoutCanvas(n);
    if (n.cls === 'Notebook') return layoutNotebook(n);
    const kids = managedKids(n);
    const pack = [], grid = [], place = [];
    for (const k of kids) {
      const m = k.g && k.g.m;
      if (m === 'pack') pack.push(k);
      else if (m === 'grid') grid.push(k);
      else if (m === 'place') place.push(k);
      else if (m === 'canvas' || m === 'tab') { /* anderswo */ }
      else if (k.el.parentNode !== hold) hold.appendChild(k.el);
    }
    const box = n.box;
    box.classList.remove('tk-col', 'tk-row', 'tk-grid', 'tk-gridwrap', 'roll', 'tk-place', 'tk-verdeckt');
    box.style.gridTemplateColumns = ''; box.style.gridTemplateRows = '';
    if (grid.length) layoutGrid(n, grid);
    else layoutPack(n, pack);
    if (place.length) {
      box.classList.add('tk-place');
      for (const k of place) {
        resetGeo(k); const g = k.g, st = k.el.style;
        st.position = 'absolute';
        st.left = g.relx !== undefined ? `calc(${g.relx * 100}% + ${g.x || 0}px)` : (g.x || 0) + 'px';
        st.top = g.rely !== undefined ? `calc(${g.rely * 100}% + ${g.y || 0}px)` : (g.y || 0) + 'px';
        if (g.relwidth !== undefined) st.width = (g.relwidth * 100) + '%'; else if (g.width) st.width = g.width + 'px';
        if (g.relheight !== undefined) st.height = (g.relheight * 100) + '%'; else if (g.height) st.height = g.height + 'px';
        const [ax, ay] = ANKER[g.anchor] || [0, 0]; if (ax || ay) st.transform = `translate(${ax}%, ${ay}%)`;
        // Was alles überdeckt (Sperrbild, gui/wache.py), ist undurchsichtig, und darunter ist nichts mehr zu sehen – auch nicht für Vorleseprogramme
        const ganz = g.relwidth >= 1 && g.relheight >= 1; k.el.classList.toggle('tk-decke', ganz); if (ganz) box.classList.add('tk-verdeckt');
        box.appendChild(k.el);
      }
    }
  }

  function layoutPack(n, items) {
    const order = n.s.pack || [];
    const pos = new Map(order.map((id, i) => [id, i]));
    items.sort((a, b) => (pos.has(a.id) ? pos.get(a.id) : 1e9) - (pos.has(b.id) ? pos.get(b.id) : 1e9));
    const box = n.box;
    if (!items.length) { box.replaceChildren(); box.classList.add('tk-col'); return; }
    const dazu = ABSTAND ? 0 : box.classList.contains('k-Fluss') ? 4 : box.classList.contains('k-Reiter') ? 1 : 0;      // statt „gap“ in tk.css
    const cavs = [];
    let cur = { el: box, dir: null, start: [], end: [], nested: null };
    cavs.push(cur);
    for (const k of items) {
      const side = k.g.side || 'top';
      const d = (side === 'top' || side === 'bottom') ? 'col' : 'row';
      if (cur.dir === null) cur.dir = d;
      else if (cur.dir !== d) {
        const nc = { el: document.createElement('div'), dir: d, start: [], end: [], nested: null };
        nc.el.className = 'tk-cav'; cur.nested = nc; cur = nc; cavs.push(nc);
      }
      (side === 'bottom' || side === 'right' ? cur.end : cur.start).push(k);
    }
    for (const c of cavs) {
      const kids = [];
      const row = c.dir === 'row';
      c.el.classList.add(row ? 'tk-row' : 'tk-col');
      // rollbarer Inhalt in einer Zeile: nie umbrechen – sonst wächst die Zeile mit dem Inhalt, statt dass er darin rollt
      c.el.classList.toggle('roll', row && c.start.concat(c.end).some(k => k.cls === 'Canvas' && (k.o.items || []).some(it => it[1] === 'window')));
      let grow = false;
      const place = (k, first) => {
        resetGeo(k); ipad(k, k.g);
        const g = k.g, st = k.el.style;
        st.margin = margins(g, dazu);
        const fill = g.fill || 'none';
        if (!row) {
          st.alignSelf = (fill === 'x' || fill === 'both') ? 'stretch' : anchorH(g.anchor);
          if (g.expand) { st.flex = '1 1 auto'; st.minHeight = '0'; grow = true; } else st.flex = '0 0 auto';
          if (first) st.marginTop = 'auto';
        } else {
          st.alignSelf = (fill === 'y' || fill === 'both') ? 'stretch' : anchorV(g.anchor);
          if (g.expand) { st.flex = '1 1 14ch'; st.minWidth = 'min(14ch, 100%)'; grow = true; } else st.flex = '0 1 auto';
          if (first) st.marginLeft = 'auto';
        }
        kids.push(k.el);
      };
      let gruppe = null;                                    // „mit“: Beschriftung und Feld umbrechen nur zusammen
      for (const k of c.start) {
        place(k, false);
        if (!row || !(gruppe || k.g.mit)) continue;
        kids.pop();
        if (!gruppe) { gruppe = document.createElement('div'); gruppe.className = 'tk-gruppe'; kids.push(gruppe); }
        gruppe.appendChild(k.el); if (k.g.expand) gruppe.classList.add('dehnen');
        if (!k.g.mit) gruppe = null;
      }
      if (c.nested) {
        kids.push(c.nested.el);
        c.nested.el.style.flex = '1 1 auto';
        if (!row) c.nested.el.style.minHeight = '0'; else c.nested.el.style.minWidth = '0';
        c.nested.el.style.alignSelf = 'stretch';
        grow = true;
      }
      const ends = c.end.slice().reverse();
      ends.forEach((k, i) => place(k, i === 0 && !c.nested && !c.start.some(x => x.g.expand)));
      const alt = c.el.children;
      if (alt.length !== kids.length || kids.some((k, i) => alt[i] !== k)) c.el.replaceChildren(...kids);
    }
  }
  // Reiter-Leiste, die nicht ganz auf den Bildschirm passt: am Rand ausblenden, wo es weitergeht (tk.css .mehr-…)
  function randPruefen(e) {
    e.classList.toggle('mehr-links', e.scrollLeft > 4);
    e.classList.toggle('mehr-rechts', e.scrollLeft + e.clientWidth < e.scrollWidth - 4);
  }
  function anchorH(a) {
    a = a || 'center';
    if (a === 'center') return 'center';
    if (a.indexOf('w') >= 0) return 'flex-start';
    if (a.indexOf('e') >= 0) return 'flex-end';
    return 'center';
  }
  function anchorV(a) {
    a = a || 'center';
    if (a === 'center') return 'center';
    if (a.indexOf('n') >= 0) return 'flex-start';
    if (a.indexOf('s') >= 0) return 'flex-end';
    return 'center';
  }

  function layoutGrid(n, items) {
    const box = n.box;
    box.classList.add('tk-grid');
    let ncols = 0, nrows = 0;
    for (const k of items) {
      ncols = Math.max(ncols, k.g.column + (k.g.columnspan || 1));
      nrows = Math.max(nrows, k.g.row + (k.g.rowspan || 1));
    }
    const gc = n.s.gc || {}, gr = n.s.gr || {};
    const cols = [];
    for (let c = 0; c < ncols; c++) {
      const conf = gc[c] || {};
      const w = +conf.weight || 0, mn = +conf.minsize || 0;
      cols.push(w > 0 ? `minmax(${mn}px, ${w}fr)` : (mn ? `minmax(${mn}px, auto)` : 'auto'));
    }
    const rows = [];
    for (let r = 0; r < nrows; r++) {
      const conf = gr[r] || {};
      const w = +conf.weight || 0, mn = +conf.minsize || 0;
      rows.push(w > 0 ? `minmax(${mn}px, ${w}fr)` : (mn ? `minmax(${mn}px, auto)` : 'auto'));
    }
    box.style.gridTemplateColumns = cols.join(' ');
    box.style.gridTemplateRows = rows.join(' ');
    items.sort((a, b) => (a.g.row - b.g.row) || (a.g.column - b.g.column));
    const kids = [];
    let lastRow = null;
    for (const k of items) {
      const g = k.g;
      if (lastRow !== null && g.row !== lastRow) {
        const br = document.createElement('div'); br.className = 'tk-br'; br.style.order = lastRow * 1000 + 999;
        kids.push(br);
      }
      lastRow = g.row;
      resetGeo(k); ipad(k, g);
      const st = k.el.style;
      st.gridRow = `${g.row + 1} / span ${g.rowspan || 1}`;
      st.gridColumn = `${g.column + 1} / span ${g.columnspan || 1}`;
      st.margin = margins(g);
      const s = g.sticky || '';
      const h = (s.indexOf('e') >= 0 && s.indexOf('w') >= 0) ? 'stretch' : s.indexOf('w') >= 0 ? 'start' : s.indexOf('e') >= 0 ? 'end' : 'center';
      const v = (s.indexOf('n') >= 0 && s.indexOf('s') >= 0) ? 'stretch' : s.indexOf('n') >= 0 ? 'start' : s.indexOf('s') >= 0 ? 'end' : 'center';
      st.justifySelf = h; st.alignSelf = v;
      st.order = g.row * 1000 + g.column;
      st.minWidth = '0';
      if (h === 'stretch') k.el.classList.add('tk-sticky-ew');
      kids.push(k.el);
    }
    box.replaceChildren(...kids);
    gridCheck.add(n.id);
    if (!n.ro && window.ResizeObserver) {
      let lastW = 0;
      n.ro = new ResizeObserver((ents) => {
        const w = Math.round(ents[0].contentRect.width);
        if (Math.abs(w - lastW) > 2) { lastW = w; gridCheck.add(n.id); requestAnimationFrame(runGridChecks); }
      });
      n.ro.observe(box);
    }
  }
  function depth(n) { let d = 0, p = N.get(n.s.p); while (p) { d++; p = N.get(p.s.p); } return d; }
  function runGridChecks() {
    if (!gridCheck.size) return;
    const list = [...gridCheck].map(id => N.get(id)).filter(n => n && n.box.classList.contains('tk-grid'));
    gridCheck.clear();
    list.sort((a, b) => depth(b) - depth(a));
    for (const n of list) {
      const box = n.box;
      if (!box.isConnected || box.offsetParent === null) continue;
      box.classList.remove('tk-gridwrap');
      const avail = box.clientWidth;
      box.classList.add('tk-measure');
      const need = box.scrollWidth;
      box.classList.remove('tk-measure');
      if (need > avail + 2) box.classList.add('tk-gridwrap');
    }
  }

  function layoutCanvas(n) {
    const items = n.o.items || [];
    const wins = items.filter(it => it[1] === 'window');
    const draws = items.filter(it => it[1] !== 'window');
    const box = n.el;
    if (wins.length && !draws.length) {
      box.classList.add('tk-scrollarea'); box.classList.remove('draw');
      const kids = [];
      for (const it of wins) {
        const k = N.get(it[3].window); if (!k) continue;
        resetGeo(k); kids.push(k.el);
      }
      box.replaceChildren(...kids);
      return;
    }
    box.classList.remove('tk-scrollarea'); box.classList.add('draw');
    const W = +n.o.width || 380, H = +n.o.height || 260;
    const svgNS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(svgNS, 'svg');
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('width', '100%');
    svg.style.minWidth = Math.min(W, 640) + 'px';
    svg.style.background = n.o.background || 'var(--feld)';
    for (const it of draws) {
      const [iid, type, c, o] = it;
      let e = null;
      const stroke = (v, d) => (v === undefined ? d : (v === '' ? 'none' : v));
      if (type === 'line' && c.length >= 4) {
        e = document.createElementNS(svgNS, 'polyline');
        const pts = []; for (let i = 0; i + 1 < c.length; i += 2) pts.push(c[i] + ',' + c[i + 1]);
        e.setAttribute('points', pts.join(' '));
        e.setAttribute('fill', 'none'); e.setAttribute('stroke', stroke(o.fill, 'var(--text)'));
        e.setAttribute('stroke-width', o.width || 1);
        if (o.dash) e.setAttribute('stroke-dasharray', Array.isArray(o.dash) ? o.dash.join(' ') : String(o.dash));
      } else if ((type === 'rectangle' || type === 'oval') && c.length >= 4) {
        const x = Math.min(c[0], c[2]), y = Math.min(c[1], c[3]), w = Math.abs(c[2] - c[0]), h = Math.abs(c[3] - c[1]);
        if (type === 'rectangle') {
          e = document.createElementNS(svgNS, 'rect');
          e.setAttribute('x', x); e.setAttribute('y', y); e.setAttribute('width', w); e.setAttribute('height', h);
        } else {
          e = document.createElementNS(svgNS, 'ellipse');
          e.setAttribute('cx', x + w / 2); e.setAttribute('cy', y + h / 2); e.setAttribute('rx', w / 2); e.setAttribute('ry', h / 2);
        }
        e.setAttribute('fill', stroke(o.fill, 'none')); e.setAttribute('stroke', stroke(o.outline, 'var(--text)'));
        e.setAttribute('stroke-width', o.width || 1);
        if (o.dash) e.setAttribute('stroke-dasharray', Array.isArray(o.dash) ? o.dash.join(' ') : String(o.dash));
      } else if (type === 'polygon' && c.length >= 6) {
        e = document.createElementNS(svgNS, 'polygon');
        const pts = []; for (let i = 0; i + 1 < c.length; i += 2) pts.push(c[i] + ',' + c[i + 1]);
        e.setAttribute('points', pts.join(' '));
        e.setAttribute('fill', stroke(o.fill, 'var(--text)')); e.setAttribute('stroke', stroke(o.outline, 'none'));
      } else if (type === 'text' && c.length >= 2) {
        e = document.createElementNS(svgNS, 'text');
        e.setAttribute('x', c[0]); e.setAttribute('y', c[1]);
        const a = (o.anchor && o.anchor !== 'center') ? o.anchor : '';
        e.setAttribute('text-anchor', a.indexOf('w') >= 0 ? 'start' : a.indexOf('e') >= 0 ? 'end' : 'middle');
        e.setAttribute('dominant-baseline', a.indexOf('n') >= 0 ? 'hanging' : a.indexOf('s') >= 0 ? 'auto' : 'central');
        e.setAttribute('fill', stroke(o.fill, 'var(--text)'));
        const f = o.font;
        e.setAttribute('font-size', f ? f.size * 1.333 : 13);
        if (f && f.bold) e.setAttribute('font-weight', '700');
        if (f && f.mono) e.setAttribute('font-family', 'monospace');
        const lines = String(o.text || '').split('\n');
        if (lines.length === 1) e.textContent = lines[0];
        else lines.forEach((ln, i) => {
          const ts = document.createElementNS(svgNS, 'tspan');
          ts.setAttribute('x', c[0]); ts.setAttribute('dy', i ? '1.2em' : '0'); ts.textContent = ln; e.appendChild(ts);
        });
      }
      if (e) svg.appendChild(e);
    }
    box.replaceChildren(svg);
  }

  function layoutNotebook(n) {
    const tabs = n.o.tabs || [];
    n.tabs.textContent = '';
    for (const [tid, text, state] of tabs) {
      if (state === 'hidden') continue;
      const b = el('button', tid === n.o.cur ? 'cur' : '', n.tabs, text);
      b.type = 'button'; b.disabled = state === 'disabled';
      b.onclick = () => ev(n.id, 'tab', { tab: tid });
    }
    const kids = [];
    for (const [tid] of tabs) {
      const k = N.get(tid); if (!k) continue;
      resetGeo(k);
      k.el.style.display = tid === n.o.cur ? '' : 'none';
      k.el.style.flex = '1 1 auto';
      kids.push(k.el);
    }
    n.box.replaceChildren(...kids);
  }

  // ------------------------------------------------------------ Fenster
  function updateWindows() {
    const wins = [...N.values()].filter(n => n.isWin);
    const vis = wins.filter(n => (n.s.win || {}).state === 'normal').sort((a, b) => a.s.win.z - b.s.win.z);
    const pages = vis.filter(n => !n.s.win.grab);
    const modals = vis.filter(n => n.s.win.grab);
    const top = pages[pages.length - 1];
    for (const w of wins) {
      const isModal = modals.indexOf(w) >= 0;
      w.el.classList.toggle('hidden', !(w === top || isModal));
      w.el.classList.toggle('modal', isModal);
      w.el.style.zIndex = isModal ? String(50 + modals.indexOf(w)) : '';
    }
    const shown = modals.length ? modals[modals.length - 1] : top;
    document.title = shown ? (shown.s.win.title || 'Tropfen') : 'Tropfen';
    if (vis.length) splash.classList.add('gone');
    document.body.classList.toggle('busy', vis.some(w => w.busy));
    if (gridCheck.size || true) { for (const n of N.values()) if (n.box && n.box.classList.contains('tk-grid')) gridCheck.add(n.id); }
  }
  function topWindow() {
    const vis = [...N.values()].filter(n => n.isWin && (n.s.win || {}).state === 'normal').sort((a, b) => a.s.win.z - b.s.win.z);
    const modals = vis.filter(n => n.s.win.grab);
    if (modals.length) return modals[modals.length - 1];
    const pages = vis.filter(n => !n.s.win.grab);
    return pages[pages.length - 1] || null;
  }

  // Android-Zurück / Esc: Auswahlliste, Dialog, sonst oberstes Fenster schließen
  window.tkBack = function () {
    if (closePopup()) return true;
    const sh = overlay.querySelectorAll('.tksheet');
    if (sh.length) { sh[sh.length - 1].remove(); return true; }
    const ds = [...dialogs.values()];
    if (ds.length) { ds[ds.length - 1].cancel(); return true; }
    const w = topWindow();
    if (w) { ev(w.id, 'close'); return true; }
    return false;
  };
  window.tkResume = function () {
    for (const d of dialogs.values()) if (d.refresh) d.refresh();
  };
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { e.preventDefault(); window.tkBack(); }
  });
  let rsz = null;
  addEventListener('resize', () => {
    clearTimeout(rsz);
    rsz = setTimeout(() => {
      send({ t: 'size', w: innerWidth, h: innerHeight });
      for (const n of N.values()) if (n.box && n.box.classList.contains('tk-grid')) gridCheck.add(n.id);
      runGridChecks();
    }, 150);
  });

  // ------------------------------------------------------------ Hinweise, Zwischenablage
  function toast(text, kind) {
    const t = el('div', 'tktoast ' + (kind || ''), toasts, text);
    setTimeout(() => t.remove(), kind === 'err' ? 9000 : 4500);
  }
  window.tkToast = toast;
  function clip(text) {
    if (window.TkBridge) return;          // Android: erledigt die App (ClipboardManager)
    try { navigator.clipboard && navigator.clipboard.writeText(text).catch(() => {}); } catch (e) { }
  }

  // ------------------------------------------------------------ Dialoge
  function closeDialog(did, silent) {
    const d = dialogs.get(did);
    if (!d) return;
    dialogs.delete(did);
    d.el.remove();
    overlay.classList.toggle('on', dialogs.size > 0);
  }
  function answer(did, r) {
    if (!dialogs.has(did)) return;
    send({ t: 'dialog', did: did, r: r });
    closeDialog(did);
  }
  const ICONS = { info: 'i', warning: '!', error: '×', question: '?' };        // im farbigen Kreis (tk.css), keine Emojis
  function openDialog(op) {
    if (dialogs.has(op.did)) return;
    closePopup();
    if (op.kind === 'file') return openFileDialog(op);
    const back = el('div', 'tkdlg-back', overlay);
    const box = el('div', 'tkdlg icon-' + (op.icon || 'info'), back);
    box.setAttribute('role', 'dialog');
    const head = el('div', 'tkdlg-head', box);
    el('span', 'tkdlg-icon', head, op.kind === 'ask' ? '✎' : (ICONS[op.icon] || ICONS.info));
    el('span', '', head, op.title || 'Tropfen');
    const d = { el: back };
    if (op.kind === 'msg') {
      el('div', 'tkdlg-msg', box, op.msg || '');
      if (op.detail) el('div', 'tkdlg-detail', box, op.detail);
      const btns = el('div', 'tkdlg-btns', box);
      const keys = (op.buttons || [['ok', 'OK']]).map(b => b[0]);
      for (const [k, label] of op.buttons || [['ok', 'OK']]) {
        const b = el('button', 'tkbtn' + (k === op.default ? ' default' : ''), btns, label);
        b.type = 'button'; b.onclick = () => answer(op.did, k);
        if (k === op.default) setTimeout(() => b.focus({ preventScroll: true }), 30);
      }
      d.cancel = () => answer(op.did, keys.indexOf('cancel') >= 0 ? 'cancel' : keys.indexOf('no') >= 0 ? 'no' : keys[0]);
    } else if (op.kind === 'ask') {
      el('div', 'tkdlg-msg', box, op.prompt || '');
      const wrap = el('div', 'tkdlg-in', box);
      const inp = el('input', 'tkentry', wrap);
      inp.type = op.show ? 'password' : 'text';
      if (op.type === 'int') inp.inputMode = 'numeric';
      if (op.type === 'float') inp.inputMode = 'decimal';
      inp.value = op.init || '';
      if (op.min != null || op.max != null) {
        el('div', 'tkdlg-detail', box, T('Erlaubt: {0} bis {1}', op.min != null ? op.min : '…', op.max != null ? op.max : '…'));
      }
      const btns = el('div', 'tkdlg-btns', box);
      const cancel = el('button', 'tkbtn', btns, T('Abbrechen')); cancel.type = 'button';
      const ok = el('button', 'tkbtn default', btns, T('OK')); ok.type = 'button';
      ok.onclick = () => answer(op.did, inp.value);
      cancel.onclick = () => answer(op.did, null);
      inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') ok.click(); });
      setTimeout(() => { inp.focus(); inp.select(); }, 50);
      d.cancel = () => answer(op.did, null);
    }
    dialogs.set(op.did, d);
    overlay.classList.add('on');
  }

  // ------------------------------------------------------------ Dateiauswahl
  function fmtSize(b) {
    if (b < 1024) return b + ' B';
    const u = ['KB', 'MB', 'GB', 'TB']; let v = b / 1024, i = 0;
    while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
    return v.toLocaleString(document.documentElement.lang || 'de', { maximumFractionDigits: v < 10 ? 1 : 0 }) + ' ' + u[i];
  }
  function fmtDate(t) {
    return new Date(t * 1000).toLocaleString(document.documentElement.lang || 'de', { dateStyle: 'short', timeStyle: 'short' });
  }
  function globRe(pats) {
    const res = [];
    for (let p of pats) {
      if (p === '*' || p === '*.*' || p === '.*' || p === '') return null;
      if (p.startsWith('.')) p = '*' + p;                // Tk: „.wav“ steht für „*.wav“
      res.push('^' + p.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.') + '$');
    }
    return res.length ? new RegExp(res.join('|'), 'i') : null;
  }
  function extOf(pats) {
    for (const p of pats || []) { const m = /^\*?(\.[A-Za-z0-9_]+)$/.exec(p); if (m) return m[1]; }
    return '';
  }
  function openFileDialog(op) {
    const mode = op.mode;
    const back = el('div', 'tkfd', overlay);
    const st = { path: op.dir, entries: [], sel: new Set(), filter: 0, perm: op.perm !== false, parent: null };
    const head = el('header', 'tkhead', back);
    el('div', 'tktitle', head, op.title || T({ open: 'Datei öffnen', opens: 'Dateien öffnen', save: 'Speichern unter', dir: 'Ordner wählen', browse: 'Dateien' }[mode] || 'Dateien'));
    const x = el('button', 'tkclose', head, '×'); x.type = 'button'; x.title = T('Schließen'); x.setAttribute('aria-label', T('Schließen'));
    const bar = el('div', 'tkfd-bar', back);
    const up = el('button', 'tkbtn', bar, '↑'); up.type = 'button'; up.title = T('Übergeordneter Ordner'); up.setAttribute('aria-label', up.title);
    const pathEl = el('div', 'tkfd-path', bar);
    const roots = el('select', 'tkcombo', bar);
    const permBox = el('div', 'tkfd-perm', back);
    el('span', 'grow', permBox, T('Tropfen darf noch nicht auf deine Dateien zugreifen.'));
    const permBtn = el('button', 'tkbtn default', permBox, T('Zugriff erlauben')); permBtn.type = 'button';
    const errEl = el('div', 'tkfd-err', back); errEl.style.display = 'none';
    const list = el('div', 'tkfd-list', back);
    const foot = el('div', 'tkfd-foot', back);
    let nameIn = null, typeSel = null, okBtn = null;
    const mk = el('button', 'tkbtn', foot, '＋ ' + T('Neuer Ordner')); mk.type = 'button';
    if (mode === 'save') {
      nameIn = el('input', 'tkentry', foot); nameIn.value = op.file || ''; nameIn.placeholder = T('Dateiname');
      nameIn.autocomplete = 'off'; nameIn.spellcheck = false;
    } else el('span', 'grow', foot);
    if ((op.types || []).length && mode !== 'dir') {
      typeSel = el('select', 'tkcombo', foot);
      op.types.forEach((t, i) => { const o = el('option', '', typeSel, `${t[0]} (${t[1].join(' ')})`); o.value = i; });
      typeSel.onchange = () => { st.filter = +typeSel.value; render(); };
    }
    if (mode !== 'browse') {
      okBtn = el('button', 'tkbtn default', foot, T(mode === 'save' ? 'Speichern' : mode === 'dir' ? 'Diesen Ordner wählen' : 'Öffnen'));
      okBtn.type = 'button';
    }
    const d = { el: back };
    function request(path) { send({ t: 'fs', did: op.did, op: 'list', path: path }); }
    d.refresh = () => request(st.path);
    d.listing = (msg) => {
      st.path = msg.path; st.entries = msg.entries || []; st.parent = msg.parent; st.perm = msg.perm !== false;
      st.sel.clear();
      if (msg.roots) op.roots = msg.roots;
      render(msg.err);
    };
    function render(err) {
      pathEl.textContent = st.path;
      up.disabled = !st.parent;
      permBox.style.display = st.perm ? 'none' : '';
      errEl.style.display = err ? '' : 'none'; errEl.textContent = err || '';
      roots.textContent = '';
      const r0 = el('option', '', roots, T('Orte …')); r0.value = '';
      for (const [label, p] of op.roots || []) { const o = el('option', '', roots, label); o.value = p; }
      roots.value = '';
      const re = typeSel ? globRe(op.types[st.filter][1]) : null;
      const frag = document.createDocumentFragment();
      let shown = 0;
      for (const [name, isdir, size, mtime] of st.entries) {
        if (!isdir && mode === 'dir') continue;
        if (!isdir && re && !re.test(name)) continue;
        const it = el('div', 'tkfd-item', frag);
        el('span', isdir ? 'ic ic-ordner' : 'ic ic-datei', it, '');
        el('span', 'nm', it, name);
        el('span', 'mt', it, isdir ? '' : fmtSize(size) + '\n' + fmtDate(mtime)).style.whiteSpace = 'pre';
        const full = st.path.replace(/\/+$/, '') + '/' + name;
        it.onclick = () => {
          if (isdir) { request(full); return; }
          if (mode === 'browse') { fileActions(full); return; }
          if (mode === 'save') { nameIn.value = name; return; }
          if (mode === 'opens') {
            if (st.sel.has(full)) st.sel.delete(full); else st.sel.add(full);
            it.classList.toggle('sel', st.sel.has(full));
          } else {
            st.sel.clear(); st.sel.add(full);
            for (const c of list.children) c.classList.remove('sel');
            it.classList.add('sel');
          }
          updOk();
        };
        it.ondblclick = () => { if (!isdir && mode === 'open') answer(op.did, full); };
        shown++;
      }
      list.replaceChildren(frag);
      if (!shown) el('div', 'tkfd-empty', list, st.perm ? T('Keine passenden Dateien in diesem Ordner.') : '');
      updOk();
    }
    function updOk() {
      if (!okBtn) return;
      if (mode === 'open') okBtn.disabled = st.sel.size !== 1;
      if (mode === 'opens') { okBtn.disabled = !st.sel.size; okBtn.textContent = st.sel.size > 1 ? T('Öffnen ({0})', st.sel.size) : T('Öffnen'); }
    }
    function fileActions(full) {
      const sheet = el('div', 'tkdlg-back tksheet', overlay);
      const box = el('div', 'tkdlg', sheet);
      el('div', 'tkdlg-head', box, full.split('/').pop());
      const btns = el('div', 'tkdlg-btns', box);
      const close = () => sheet.remove();
      const b1 = el('button', 'tkbtn', btns, T('Öffnen mit …')); b1.type = 'button';
      b1.onclick = () => { send({ t: 'fs', did: op.did, op: 'open', path: full }); close(); };
      const b2 = el('button', 'tkbtn', btns, T('Teilen …')); b2.type = 'button';
      b2.onclick = () => { send({ t: 'fs', did: op.did, op: 'share', path: full }); close(); };
      const b3 = el('button', 'tkbtn', btns, T('Abbrechen')); b3.type = 'button'; b3.onclick = close;
      sheet.onclick = (e) => { if (e.target === sheet) close(); };
    }
    up.onclick = () => { if (st.parent) request(st.parent); };
    roots.onchange = () => { if (roots.value) request(roots.value); };
    permBtn.onclick = () => send({ t: 'fs', did: op.did, op: 'perm', path: st.path });
    mk.onclick = () => askText(T('Neuer Ordner'), T('Name des neuen Ordners:'), '', (name) => {
      if (name) send({ t: 'fs', did: op.did, op: 'mkdir', path: st.path, name: name });
    });
    x.onclick = () => answer(op.did, mode === 'opens' ? [] : null);
    d.cancel = () => answer(op.did, mode === 'opens' ? [] : null);
    if (okBtn) okBtn.onclick = () => {
      if (mode === 'dir') { answer(op.did, st.path); return; }
      if (mode === 'open') { if (st.sel.size === 1) answer(op.did, [...st.sel][0]); return; }
      if (mode === 'opens') { if (st.sel.size) answer(op.did, [...st.sel]); return; }
      if (mode === 'save') {
        let name = (nameIn.value || '').trim();
        if (!name || name.indexOf('/') >= 0) { nameIn.focus(); toast(T('Bitte einen gültigen Dateinamen eingeben.')); return; }
        if (name.indexOf('.') < 0) {
          const ext = op.ext || (typeSel ? extOf(op.types[st.filter][1]) : '');
          if (ext) name += ext.startsWith('.') ? ext : '.' + ext;
        }
        const exists = st.entries.some(e => e[0] === name && !e[1]);
        const full = st.path.replace(/\/+$/, '') + '/' + name;
        if (exists && op.confirm !== false) {
          confirmBox(T('„{0}“ gibt es schon.\nErsetzen?', name), () => answer(op.did, full));
          return;
        }
        answer(op.did, full);
      }
    };
    function confirmBox(text, yes) {
      const sheet = el('div', 'tkdlg-back tksheet', overlay);
      const box = el('div', 'tkdlg icon-warning', sheet);
      const h = el('div', 'tkdlg-head', box); el('span', 'tkdlg-icon', h, ICONS.warning); el('span', '', h, T('Datei ersetzen?'));
      el('div', 'tkdlg-msg', box, text);
      const btns = el('div', 'tkdlg-btns', box);
      const no = el('button', 'tkbtn', btns, T('Nein')); no.type = 'button'; no.onclick = () => sheet.remove();
      const ja = el('button', 'tkbtn default', btns, T('Ersetzen')); ja.type = 'button';
      ja.onclick = () => { sheet.remove(); yes(); };
    }
    dialogs.set(op.did, d);
    overlay.classList.add('on');
    render();
    request(st.path);
  }
  function askText(title, label, init, done) {
    const sheet = el('div', 'tkdlg-back tksheet', overlay);
    const box = el('div', 'tkdlg', sheet);
    const h = el('div', 'tkdlg-head', box); el('span', 'tkdlg-icon', h, '✎'); el('span', '', h, title);
    el('div', 'tkdlg-msg', box, label);
    const wrap = el('div', 'tkdlg-in', box);
    const inp = el('input', 'tkentry', wrap); inp.value = init || ''; inp.autocomplete = 'off'; inp.spellcheck = false;
    const btns = el('div', 'tkdlg-btns', box);
    const no = el('button', 'tkbtn', btns, T('Abbrechen')); no.type = 'button';
    const ja = el('button', 'tkbtn default', btns, T('OK')); ja.type = 'button';
    const close = (v) => { sheet.remove(); done(v); };
    no.onclick = () => close(null);
    ja.onclick = () => close(inp.value.trim());
    inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') ja.click(); });
    setTimeout(() => inp.focus(), 50);
  }
  function fsListing(msg) {
    const d = dialogs.get(msg.did);
    if (d && d.listing) d.listing(msg);
  }

  // ------------------------------------------------------------ Start
  window.tkState = function () {     // für Tests
    return { widgets: N.size, dialogs: [...dialogs.keys()], top: (topWindow() || {}).id };
  };
  connect();
})();
