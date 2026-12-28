// Live-Link im Discord-Plugin: Ton über einen Audiotreiber (z. B. VB-CABLE) – kompatibel zur Live-Leiste der Tropfen-App.
// Hauptthread: Geräte (Eingang aufnehmen, Ausgang abspielen) und Fenster; das Modem läuft in einem eigenen Worker.
import { Engine } from "./engine.js";
import { VoiceRecorder, voiceName, isVoice, playVoice, MAX_VOICE_S, VOICE_FS } from "./voice.js";
import { groesse, zahl, zitat } from "./i18n.js";
import { dateiLesen } from "./helfer.js";
import { Mitschnitt } from "./mitschnitt.js";

const STUFEN = [["chat", "Discord / Sprach-Chat (Opus) – Standard"], ["fm", "Kabel ohne Codec (direkt, breit)"], ["walkie", "Walkie-Talkie"], ["frei", "frei (alle Stufen)"]];
const LOOPBACK = /stereo ?mix|stereomix|what u hear|loopback|hi-?fi cable output|cable-[ab] output|voicemeeter out|aux output/i;

class LiveAudio {
  constructor(onBlock) { this.onBlock = onBlock; this.acc = []; this.accN = 0; this.nextT = 0; this.playing = 0; }
  async start(inId, outId) {
    const md = navigator.mediaDevices;
    if (!md || !md.getUserMedia) throw new Error("Audio-Eingang ist hier nicht verfügbar.");
    try {
      this.stream = await md.getUserMedia({ audio: { deviceId: inId ? { exact: inId } : undefined, echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 } });
    } catch (e) { throw new Error(`Kein Zugriff auf den Eingang (${e.name || e.message}). Discord/Windows muss dem Plugin das Aufnahmegerät erlauben.`); }
    this.inCtx = new AudioContext();
    this.fs = this.inCtx.sampleRate;
    const src = this.inCtx.createMediaStreamSource(this.stream);
    this.proc = this.inCtx.createScriptProcessor(4096, 1, 1);
    const blk = Math.floor(0.1 * this.fs);
    this.proc.onaudioprocess = e => {
      this.acc.push(Float32Array.from(e.inputBuffer.getChannelData(0))); this.accN += e.inputBuffer.length;
      if (this.accN >= blk) { const o = new Float32Array(this.accN); let i = 0; for (const a of this.acc) { o.set(a, i); i += a.length; } this.acc = []; this.accN = 0; this.onBlock(o); }
    };
    const mute = this.inCtx.createGain(); mute.gain.value = 0;
    src.connect(this.proc); this.proc.connect(mute); mute.connect(this.inCtx.destination);
    this.outCtx = new AudioContext({ sampleRate: this.fs });
    this.sinkOk = true;
    if (outId) {
      try {
        if (typeof this.outCtx.setSinkId === "function") await this.outCtx.setSinkId(outId);
        else {                                                         // ältere Chromium-Versionen: über ein <audio>
          const dest = this.outCtx.createMediaStreamDestination(); this.dest = dest;
          this.el = new Audio(); this.el.srcObject = dest.stream; await this.el.setSinkId(outId); await this.el.play();
        }
      } catch (e) { this.sinkOk = false; throw new Error(`Ausgang „Senden an“ ließ sich nicht wählen (${e.name || e.message}).`); }
    }
    if (this.inCtx.state === "suspended") await this.inCtx.resume().catch(() => {});
    if (this.outCtx.state === "suspended") await this.outCtx.resume().catch(() => {});
    return this.fs;
  }
  play(f32) {
    const c = this.outCtx; if (!c) return;
    const buf = c.createBuffer(1, f32.length, this.fs); buf.copyToChannel(f32, 0);
    const s = c.createBufferSource(); s.buffer = buf; s.connect(this.dest || c.destination);
    const t = Math.max(c.currentTime + 0.05, this.nextT) + 0.15;
    s.start(t); this.nextT = t + buf.duration + 0.15;
    this.playing++; s.onended = () => { this.playing--; };
  }
  stop() {
    try { this.proc && (this.proc.onaudioprocess = null); } catch {}
    try { this.stream && this.stream.getTracks().forEach(t => t.stop()); } catch {}
    for (const c of [this.inCtx, this.outCtx]) try { c && c.close(); } catch {}
    try { this.el && this.el.pause(); } catch {}
    Object.assign(this, { stream: null, inCtx: null, outCtx: null, proc: null, el: null, dest: null });
  }
}
export async function listDevices() {
  const md = navigator.mediaDevices; if (!md || !md.enumerateDevices) return { ins: [], outs: [] };
  let ds = await md.enumerateDevices();
  if (!ds.some(d => d.label)) {                                        // Namen gibt es erst nach einer Freigabe
    try { const s = await md.getUserMedia({ audio: true }); s.getTracks().forEach(t => t.stop()); ds = await md.enumerateDevices(); } catch {}
  }
  const clean = k => ds.filter(d => d.kind === k && d.deviceId && d.deviceId !== "communications").map(d => ({ id: d.deviceId === "default" ? "" : d.deviceId, label: d.label || (k === "audioinput" ? "Eingang" : "Ausgang") }));
  return { ins: clean("audioinput"), outs: clean("audiooutput") };
}

import { runWebAudio as runLoopTest, summary as loopSummary } from "./looptest.js";
export function createLiveUI(ctx) {
  // ctx: {h, toast, download, keyrings(), allKeyrings(), krById, chanKr(cid), curCid(), addKeyring(k), settings, saveSettings(), host, stage()}
  // ctx.web: Web-App / Browser-Erweiterung (3.9.2) – ohne Discord-Knöpfe, Fenster im Tab statt schwebend
  const { h, toast } = ctx, WEB = !!ctx.web, HOST = ctx.host || {}, tt = s => (ctx.t ? ctx.t(s) : s);
  // Zahlen und Namen in der gewählten Sprache (Englisch: 7.1 und “Name”); Meldungen aus Teilen: jeder Teil einzeln
  // übersetzt – die Sprachdatei kennt die Teile, nicht jede Kombination (wie in der App)
  const zz = (x, nd = 1) => zahl(ctx.tr || null, x, nd), zit = s => zitat(ctx.tr || ctx.t, s);
  const fill = (tpl, ...v) => v.reduce((s, x, i) => s.split(`{${i}}`).join(String(x)), tt(tpl));
  // Beschreibung einer Sendung aus der Funk-Engine (läuft im Worker ohne Übersetzung, bleibt deutsch – die Engine
  // vergleicht darauf) → Anzeige: jeder Teil einzeln übersetzt, Zahlen mit dem Dezimalzeichen der Sprache
  const dezi = s => (ctx.tr && ctx.tr.dez === "." ? String(s).replace(/(\d),(\d)/g, "$1.$2") : String(s));
  function sendungText(what) {
    const s = String(what || ""), pre = "Direktverbindung: ";
    if (s.startsWith(pre)) return tt(pre) + s.slice(pre.length).split(", ").map(teil => {
      const m = /^(\d+) Segmente mit (.+?)( \+ Probe)?$/.exec(teil);
      if (m) return fill("{0} Segmente mit {1}", m[1], dezi(m[2])) + (m[3] ? " + " + tt("Probe") : "");
      return teil.split(" + ").map(x => tt(x)).join(" + ");
    }).join(", ");
    const m = /^(.+?) \((\d+) Pakete\)(?:, Teil (\d+) von (\d+))?$/.exec(s);
    if (m) return fill("{0} ({1} Pakete)", tt(m[1]), m[2]) + (m[3] ? fill(", Teil {0} von {1}", m[3], m[4]) : "");
    return tt(s);
  }
  let engine = null, audio = null, win = null, running = false, st = { zustand: "aus" }, level = -100, logEl = null, sasBox = null, kennung = "";
  const S = new Proxy({}, { get: (_, k) => ctx.getSettings()[k], set: (_, k, v) => { ctx.getSettings()[k] = v; return true; } });

  function log(text, cls = "") {
    if (!logEl) return;
    const t = new Date().toTimeString().slice(0, 8);
    if (typeof text === "string" && ctx.tr && ctx.tr.dez === ".") text = text.replace(/(\d),(\d+)(?= ?(?:kbit\/s|dB|s\b|[KMG]i?B))/g, "$1.$2");      // Zahlen des Rechen-Threads
    logEl.append(h("div", { class: "trpf-ll " + cls }, h("span", { class: "trpf-lt" }, t + " "), text));
    while (logEl.childNodes.length > 300) logEl.firstChild.remove();
    logEl.scrollTop = logEl.scrollHeight;
  }
  function onLive(m) {
    if (m[0] === "tx") { if (schnitt) schnitt.gesendet(m[1]); if (audio) audio.play(m[1]); log("⇢ " + sendungText(m[2]), "trpf-sys"); return; }
    const [, kind, d] = m;
    if (kind === "pegel") {
      level = d.db; st = d.status;
      if (running && st && st.zustand === "verbunden") { const t = Date.now(); hist.push([t, st.snr_db, st.kbps]); while (hist.length > 240) hist.shift(); }
      if (d.konst) konst = d.konst;
      drawStatus(); return;
    }
    if (kind === "link_fortschritt") { progress(d); return; }
    if (kind === "log") { log(String(d), "trpf-sys"); return; }
    if (kind === "link") { st = { ...st, zustand: d.zustand }; log(d.text, "trpf-sys"); drawStatus(); if (d.zustand === "verbunden" || d.zustand === "getrennt") drawControls(); return; }
    if (kind === "link_text") { log(h("b", {}, "Gegenstelle: "), "trpf-in"); logEl.lastChild.append(d.text); notify("Live: " + d.text); return; }
    if (kind === "funk_text") { log(h("b", {}, `Live-Funk (S${d.stage} · ${d.kr}): `), "trpf-in"); logEl.lastChild.append(d.text); notify("Live: " + d.text); return; }
    if (kind === "link_datei" || kind === "funk_datei") {
      const a = h("a", { href: "#", onclick: e => { e.preventDefault(); ctx.download(d.data, d.name); } }, `Speichern: ${d.name} (${d.data.length} Byte)`);
      if (isVoice(d.name)) {                                           // (3.9.1) Sprachnachricht: sofort abspielen
        const again = h("a", { href: "#", onclick: e => { e.preventDefault(); playVoice(d.data).catch(() => {}); } }, "nochmal abspielen");
        log(h("span", {}, "Sprachnachricht der Gegenstelle – ", again, " · ", a), "trpf-in"); notify("Sprachnachricht");
        playVoice(d.data).catch(e => log("Achtung: Sprachnachricht ließ sich nicht abspielen: " + e.message, "trpf-err"));
        return;
      }
      log(h("span", {}, "Datei empfangen: ", a), "trpf-in"); notify(fill("Live: Datei {0}", d.name)); return;
    }
    if (kind === "link_gesendet") { log(fill("angekommen: {0}", d.art === "text" ? tt("Nachricht") : zit(d.name)), "trpf-ok"); return; }
    if (kind === "link_tempo") { log(fill("Tempo jetzt: {0} kbit/s", zz(d.kbps)) + (d.stufe ? " " + fill("(Stufe {0})", d.stufe) : ""), "trpf-sys"); return; }
    if (kind === "link_test") { log(fill("Qualitätstest: ich sende jetzt mit {0} kbit/s.", zz(d.kbps)), "trpf-ok"); return; }
    if (kind === "link_sas") { showSas(d); return; }
    if (kind === "link_abgebrochen") { log(fill("Abgebrochen: {0}", d.name ? zit(d.name) : tt("Nachricht")), "trpf-sys"); return; }
  }
  function notify(text) { if (!win || win.style.display === "none") toast(text.slice(0, 160), false, 6000); }
  function showSas(d) {
    if (!sasBox) return;
    sasBox.replaceChildren(h("div", { class: "trpf-warn" }, `Vergleichscode: `, h("b", { style: "font-size:18px;letter-spacing:2px" }, d.code),
      ` – auf beiden Seiten gleich? (${d.pq ? `X25519 + ML-KEM-${d.kem || 768}` : "X25519"})`),
      h("button", { class: "pri", onclick: async () => {
        const name = `Tausch ${d.code} (${new Date().toLocaleDateString("de-DE")})`;     // (E2) wie die App: beide Seiten gleich
        try { await ctx.addKeyring({ name, s1_master: d.bund[0], s2_master: d.bund[1], s3_master: d.bund[2], s3_zusatzschluessel: d.bund[3], kalender: null });
          toast(`Gespeichert als Schlüsselbund „${name}“ – beim nächsten Mal ohne Code.`); sasBox.replaceChildren(); } catch (e) { toast(e.message, true); }
      } }, "Code stimmt – Schlüsselbund merken"),
      h("button", { class: "bad", onclick: () => { engine.direct("live_disconnect"); sasBox.replaceChildren(); toast("Getrennt (Code stimmte nicht)."); } }, "Code stimmt nicht – trennen"));
  }
  let statusEl = null, ctrlEl = null, meterEl = null, sigEl = null, xferEl = null, detailsOpen = false, konst = null;
  const hist = [], xfers = new Map();
  // ---------- (1.4) Signal: Ampel + aufklappbar Kurven (SNR, Tempo) und Konstellation ----------
  const light = snr => snr == null ? ["#8a8f98", "Signal: noch kein Messwert"] : snr >= 15 ? ["#3ba55d", "Signal gut"] : snr >= 8 ? ["#faa61a", "Signal mittel"] : ["#ed4245", "Signal schwach"];
  function spark(vals, w, hgt, col, lo, hi) {
    const v = vals.filter(x => x != null && Number.isFinite(x));
    if (v.length < 2) return h("span", { class: "trpf-note" }, "–");
    lo = lo ?? Math.min(...v); hi = hi ?? Math.max(...v); if (hi - lo < 1e-9) hi = lo + 1;
    const pts = v.map((x, i) => `${(i / (v.length - 1) * w).toFixed(1)},${(hgt - (x - lo) / (hi - lo) * hgt).toFixed(1)}`).join(" ");
    const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg"), pl = document.createElementNS(NS, "polyline");
    svg.setAttribute("width", w); svg.setAttribute("height", hgt); svg.setAttribute("class", "trpf-spark");
    pl.setAttribute("points", pts); pl.setAttribute("fill", "none"); pl.setAttribute("stroke", col); pl.setAttribute("stroke-width", "1.5");
    svg.append(pl); return svg;
  }
  function constellation(k) {
    const c = h("canvas", { width: 120, height: 120, class: "trpf-const", title: `Konstellation (${1 << (k ? k.b : 0)}-QAM, entzerrt)` });
    const g = c.getContext && c.getContext("2d");
    if (!g || !k || !k.pts) return c;
    g.fillStyle = "#1e1f22"; g.fillRect(0, 0, 120, 120); g.strokeStyle = "#444"; g.beginPath(); g.moveTo(60, 0); g.lineTo(60, 120); g.moveTo(0, 60); g.lineTo(120, 60); g.stroke();
    let m = 1e-9; for (const x of k.pts) m = Math.max(m, Math.abs(x));
    g.fillStyle = "#5865f2";
    for (let i = 0; i < k.pts.length; i += 2) g.fillRect(60 + k.pts[i] / m * 54 - 1, 60 - k.pts[i + 1] / m * 54 - 1, 2, 2);
    return c;
  }
  function drawSignal() {
    if (!sigEl) return;
    sigEl.replaceChildren();
    if (!running || !st || st.zustand !== "verbunden") return;
    const [dot, word] = light(st.snr_db);
    sigEl.append(h("span", { class: "trpf-sig", title: "Signalqualität" }, h("span", { class: "trpf-punkt", style: "background:" + dot }), tt(word) + (st.reserve != null ? " · " + fill("Reserve {0} dB", zz(st.reserve)) : "")),
      h("button", { class: "trpf-mini", onclick: () => { detailsOpen = !detailsOpen; drawSignal(); } }, detailsOpen ? "▾ weniger" : "▸ Details"));
    if (detailsOpen) sigEl.append(h("div", { class: "trpf-sigd" },
      h("div", {}, h("div", { class: "trpf-note" }, "SNR (dB)"), spark(hist.map(x => x[1]), 150, 40, "#3ba55d")),
      h("div", {}, h("div", { class: "trpf-note" }, "Tempo (kbit/s)"), spark(hist.map(x => x[2]), 150, 40, "#faa61a", 0)),
      h("div", {}, h("div", { class: "trpf-note" }, "Konstellation"), constellation(konst))));
  }
  // ---------- (1.4) Übertragungen: Balken, Restzeit, Tempo-Kurve, Meldung bei Fertig ----------
  const fmtB = n => groesse(ctx.tr || null, n);
  const fmtT = s => !Number.isFinite(s) ? "…" : s >= 3600 ? `${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min` : s >= 60 ? `${Math.floor(s / 60)} min ${Math.round(s % 60)} s` : `${Math.max(1, Math.round(s))} s`;
  function progress(d) {
    const key = d.richtung + ":" + d.tid, now = Date.now();
    let x = xfers.get(key);
    if (!x) { x = { ...d, t0: now, pts: [[now, 0]] }; xfers.set(key, x); }
    Object.assign(x, d); x.pts.push([now, d.fertig]); if (x.pts.length > 120) x.pts.splice(1, 1);
    if (d.gesamt && d.fertig >= d.gesamt && !x.done) {
      x.done = now;
      const what = d.name ? zit(d.name) : tt(d.art === "text" ? "Nachricht" : "Datei");
      const msg = fill(d.richtung === "ein" ? "Empfangen: {0} ({1}, {2})" : "Gesendet: {0} ({1}, {2})", what, fmtB(d.groesse || 0), fmtT((now - x.t0) / 1000));
      notify(msg);
      try { if (typeof Notification !== "undefined" && Notification.permission === "granted" && document.hidden) new Notification("Tropfen Live-Funk", { body: msg }); } catch {}
      setTimeout(() => { xfers.delete(key); drawXfers(); }, 8000);
    }
    drawXfers();
  }
  function drawXfers() {
    if (!xferEl) return;
    xferEl.replaceChildren();
    for (const x of xfers.values()) {
      const pct = x.gesamt ? Math.min(100, x.fertig / x.gesamt * 100) : 0, size = x.groesse || 0;
      const p = x.pts, a = p[Math.max(0, p.length - 8)], b = p[p.length - 1];
      const rate = b[0] > a[0] ? (b[1] - a[1]) / (b[0] - a[0]) * 1000 : 0;               // Pakete/s
      const bps = x.gesamt ? rate * size / x.gesamt : 0, eta = rate > 0 ? (x.gesamt - x.fertig) / rate : Infinity;
      const speeds = []; for (let i = 1; i < p.length; i++) speeds.push(p[i][0] > p[i - 1][0] ? (p[i][1] - p[i - 1][1]) / (p[i][0] - p[i - 1][0]) * 1000 * (x.gesamt ? size / x.gesamt : 0) : null);
      xferEl.append(h("div", { class: "trpf-xf" },
        h("div", { class: "trpf-xfh" }, `${x.richtung === "ein" ? "⇣" : "⇡"} ` + (x.name || tt(x.art === "text" ? "Nachricht" : "Datei")),
          h("span", {}, x.done ? "fertig" : `${Math.floor(pct)} % · ${fmtB(Math.round(size * pct / 100))}/${fmtB(size)} · ${fmtB(Math.round(bps))}/s · ` + fill("noch {0}", fmtT(eta)))),
        h("div", { class: "trpf-bar" }, h("div", { style: `width:${pct}%` })), spark(speeds, 300, 18, "#7983f5", 0)));
    }
  }
  function drawStatus() {
    if (!statusEl) return;
    const z = running ? (st.zustand || "frei") : "aus";
    const names = { aus: "aus", frei: "hört zu (nicht verbunden)", ruft: "ruft …", antwortet: "antwortet …", verbindet: "verbindet …", verbunden: "verbunden", getrennt: "getrennt" };
    let t = "● " + tt(names[z] || z);
    if (running && st.zustand === "verbunden") t += ` · ${zz(st.kbps || 0)} kbit/s` + (st.snr_db != null ? ` · SNR ${Math.round(st.snr_db)} dB` : "") + (st.duplex ? " · " + tt("Vollduplex") : "");
    statusEl.textContent = t; statusEl.className = "trpf-ls " + (z === "verbunden" ? "ok" : running ? "on" : "");
    drawSignal();
    if (meterEl) { const p = Math.max(0, Math.min(100, (level + 70) / 70 * 100)); meterEl.style.width = p + "%"; meterEl.title = ctx.t ? ctx.t(`Eingang ${Math.round(level)} dBFS`) : `Eingang ${Math.round(level)} dBFS`; }
  }
  function drawControls() {
    if (!ctrlEl) return;
    ctrlEl.replaceChildren();
    if (!running) return;
    const conn = st.zustand === "verbunden", busy = ["ruft", "antwortet", "verbindet"].includes(st.zustand);
    ctrlEl.append(
      conn || busy ? h("button", { onclick: () => engine.direct("live_disconnect") }, "Trennen") : h("button", { class: "pri", onclick: () => engine.direct("live_connect") }, "Verbinden"),
      h("button", { disabled: !conn, onclick: () => engine.direct("live_test") }, "Qualitätstest"),
      h("button", { title: "Zur Fehlersuche: eine WAV-Datei, links das Gehörte, rechts das Gesendete. Darauf ist auch, was das Mikrofon sonst hört.",
        onclick: () => { if (schnitt) return mitschnittEnde(); schnitt = new Mitschnitt(audio.fs); log("Mitschnitt läuft.", "trpf-ok"); drawControls(); } }, schnitt ? "Mitschnitt beenden" : "Ton mitschneiden"),
      h("button", { class: "bad", onclick: stop }, "Live beenden"));
  }
  // (3.9.7) Mitschnitt zur Fehlersuche: beim Beenden wird er als Datei gespeichert
  let schnitt = null;
  function mitschnittEnde() {
    const m = schnitt; schnitt = null; if (!m || !m.n) return drawControls();
    const d = new Date(), z = n => String(n).padStart(2, "0"), name = `Tropfen-Mitschnitt-${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}-${z(d.getHours())}${z(d.getMinutes())}.wav`;
    ctx.download(m.wav(), name, "audio/wav"); log(fill("Mitschnitt gespeichert: {0} ({1} s)", name, Math.round(m.sekunden)), "trpf-ok"); drawControls();
  }
  async function start(sel) {
    const kr = ctx.krById(sel.kr);
    if (!kr) { toast("Dieser Schlüsselbund ist nicht mehr da – bitte einen anderen wählen.", true, 8000); return; }     // (3.9.7) nie still die öffentlichen nehmen
    try {
      engine = new Engine();
      if ((await engine.start(HOST.makeWorker)) !== "worker") throw new Error(WEB ? "Live-Funk braucht einen eigenen Rechen-Thread (Web Worker) – den erlaubt dieser Browser hier nicht." : "Live-Funk braucht einen eigenen Rechen-Thread (Web Worker) – den erlaubt diese Discord-Version nicht.");
      engine.onLive = onLive;
      audio = new LiveAudio(blk => { if (schnitt && !schnitt.gehoert(blk)) mitschnittEnde(); engine.post("live_audio", [blk], [blk.buffer]); });
      const fs = await audio.start(sel.inId, sel.outId);
      const r = await engine.direct("live_start", { fs, kr: strip(kr), krs: ctx.allKeyrings().map(strip), public: kr.id === "std", kex: sel.kex, stufen: sel.stufen, duplex: false, stage: ctx.stage(), zusatz: +!!S.zusatz, txCr: sel.cr || "auto", rxCr: sel.cr || "auto" });
      kennung = r.kennung; running = true; st = { zustand: "frei" };
      if (!WEB && S.liveAutoDiscord !== false) setupDiscord(true);
      log(fill("Live an – {0} Hz, Schlüsselbund „{1}“ (Fingerabdruck {2}). Andere Seite: auch Live an, dann „Verbinden“.", fs, kr.name, kennung), "trpf-ok");
      if (!audio.sinkOk) log("Achtung: Ausgang nicht gewählt – Ton geht an den Standard-Lautsprecher.", "trpf-err");
      if (kr.id === "std") log("Achtung: Standard-Schlüsselbund ist öffentlich – für Geheimes eigenen Bund wählen oder Schlüsseltausch erlauben.", "trpf-err");
    } catch (e) { log("Achtung: " + e.message, "trpf-err"); toast(tt("Live-Funk:") + " " + tt(e.message), true, 8000); await stop(); }
    drawSetup(); drawStatus(); drawControls();
  }
  async function stop() {
    // höchstens 1,5 s auf das Trennen warten (rechnet der Worker gerade viel, soll „Stop“ trotzdem sofort gehen)
    if (engine && running) { try { await Promise.race([engine.direct("live_disconnect").then(() => new Promise(r => setTimeout(r, 300))), new Promise(r => setTimeout(r, 1500))]); } catch {} }
    running = false; if (schnitt) mitschnittEnde();
    try { restoreDiscord(); } catch {}
    try { audio && audio.stop(); } catch {}
    try { engine && engine.stop(); } catch {}
    audio = null; engine = null; st = { zustand: "aus" };
    drawSetup(); drawStatus(); drawControls();
  }
  const strip = k => ({ id: k.id, name: k.name, s1_master: k.s1_master, s2_master: k.s2_master, s3_master: k.s3_master, s3_zusatzschluessel: k.s3_zusatzschluessel || "", kalender: k.kalender || null, fingerabdruck: k.fingerabdruck || "" });
  let setupEl = null;
  async function drawSetup() {
    if (!setupEl) return;
    setupEl.replaceChildren();
    if (running) return;
    const soll = S.liveKr || (ctx.chanKr(ctx.curCid()) || {}).id || "";
    const krSel = h("select", {}, soll && !ctx.krById(soll) ? h("option", { value: "", selected: true }, "– bitte wählen –") : null,      // gelöscht/gesperrt: nie still „Standard“
      ctx.allKeyrings().map(k => h("option", { value: k.id, selected: soll === k.id }, k.name)));
    const inSel = h("select", {}, h("option", { value: "" }, "Standard-Aufnahmegerät")), outSel = h("select", {}, h("option", { value: "" }, "Standard-Wiedergabegerät"));
    const stSel = h("select", {}, STUFEN.map(([v, t]) => h("option", { value: v, selected: (S.liveStufen || "chat") === v }, t)));
    // (3.9.1) Fehlerschutz wie in der App: Auto oder fest (1/3 = am robustesten, 5/6 = am schnellsten)
    const CRS = [["auto", "Auto (misst selbst)"], ["4", "1/3 (am robustesten)"], ["0", "1/2 (Standard)"], ["1", "2/3"], ["2", "3/4"], ["3", "5/6"]];
    const crSel = h("select", {}, CRS.map(([v, t]) => h("option", { value: v, selected: String(S.liveCr ?? "auto") === v }, t)));
    const kex = h("input", { type: "checkbox", checked: S.liveKex !== false });
    const autoD = h("input", { type: "checkbox", checked: S.liveAutoDiscord !== false, onchange: () => { S.liveAutoDiscord = autoD.checked; ctx.saveSettings(); } });
    setupEl.append(h("label", {}, "Schlüsselbund:", krSel),
      h("label", {}, WEB ? "Senden an (Lautsprecher, Kopfhörer oder virtuelles Kabel):" : "Senden an (virtuelles Kabel, z. B. „CABLE Input“):", outSel),
      h("label", {}, WEB ? "Hören von (Mikrofon – oder z. B. „CABLE Output“ / „Stereomix“):" : "Hören von (was Discord abspielt, z. B. „Stereomix“ oder ein zweites Kabel):", inSel),
      h("label", {}, "Strecke:", stSel), h("label", {}, "Fehlerschutz (beide Richtungen):", crSel), h("label", {}, kex, " ", "Schlüssel beim Verbinden tauschen (nötig, wenn ihr noch keinen gemeinsamen habt)"),
      WEB ? "" : h("label", {}, autoD, " Discord-Audiofilter beim Start automatisch aus und beim Stopp wieder an"),
      h("button", { class: "pri", onclick: () => {
        Object.assign(S, { liveKr: krSel.value, liveIn: inSel.value, liveOut: outSel.value, liveStufen: stSel.value, liveKex: kex.checked, liveCr: crSel.value }); ctx.saveSettings();
        start({ kr: krSel.value, inId: inSel.value, outId: outSel.value, stufen: stSel.value, kex: kex.checked, cr: crSel.value });
      } }, "Live starten"),
      WEB ? "" : h("button", { onclick: () => setupDiscord() }, "Discord-Sprache dafür einstellen"),
      h("button", { onclick: () => wizard() }, "Einrichten und testen…"));
    const wiz = h("div", {}); setupEl.append(wiz);
    // (43) Einrichtungshilfe: Prüftöne auf „Senden an“ spielen und über „Prüfen über“ (z. B. CABLE Output) mithören
    async function wizard() {
      const chk = h("select", {}), res = h("div", { class: "trpf-note" }), go = h("button", { class: "pri" }, "Test starten");
      wiz.replaceChildren(h("div", { class: "trpf-note" }, "Damit prüfst du, ob der Ton wirklich ankommt – ohne die Gegenstelle. „Prüfen über“: wo das Gesendete wieder ankommt, beim virtuellen Kabel „CABLE Output“. Tropfen spielt 2 Sekunden Prüftöne und hört mit."),
        h("label", {}, "Prüfen über:", chk), go, res);
      try { const { ins } = await listDevices(); for (const d of ins) chk.append(h("option", { value: d.id, selected: /cable output|blackhole/i.test(d.label) }, d.label)); } catch {}
      go.onclick = async () => {
        go.disabled = true; res.textContent = ctx.t ? ctx.t("Prüftöne laufen …") : "Prüftöne laufen …";
        try {
          const r = await runLoopTest(outSel.value, chk.value);
          const T = ctx.t || (x => x);
          res.replaceChildren(h("b", {}, document.createTextNode(loopSummary(r, T))), ...r.tipps.map(x => h("div", {}, "• " + T(x))));
          if (r.ok) { S.liveOut = outSel.value; ctx.saveSettings(); }
        } catch (e) { res.textContent = (ctx.t ? ctx.t("Test nicht möglich: {0}") : "Test nicht möglich: {0}").replace("{0}", e.message); }
        finally { go.disabled = false; }
      };
    }
    try {
      const { ins, outs } = await listDevices();
      for (const d of outs) outSel.append(h("option", { value: d.id, selected: S.liveOut ? S.liveOut === d.id : /cable input/i.test(d.label) }, d.label));
      for (const d of ins) inSel.append(h("option", { value: d.id, selected: S.liveIn ? S.liveIn === d.id : LOOPBACK.test(d.label) }, d.label));
      if (WEB) setupEl.append(h("div", { class: "trpf-note" }, "Ohne Kabel geht es auch über Lautsprecher und Mikrofon (z. B. Handy mit Tropfen daneben legen, leise Umgebung, Strecke „Walkie-Talkie“). Gegenstelle: Tropfen-App, Discord-Plugin oder diese Seite – alle verstehen sich."));
      else if (!outs.some(d => /cable input|voicemeeter in|hi-?fi cable input/i.test(d.label)))
        setupEl.append(h("div", { class: "trpf-warn" }, "Kein virtuelles Kabel gefunden. Am PC: in der Tropfen-App „Als Spiel-Mikrofon…“ (installiert VB-CABLE) – oder VB-CABLE von vb-audio.com."));
    } catch {}
  }
  // (1.4) Discords Audiofilter: beim Live-Start merken + ausschalten, beim Stopp wiederherstellen
  const FILTERS = [["EchoCancellation", "Echounterdrückung aus"], ["NoiseSuppression", "Rauschunterdrückung aus"], ["NoiseCancellation", "Krisp aus"], ["AutomaticGainControl", "automatische Verstärkung aus"]];
  let saved = null;
  function snapshotDiscord() {
    const M = HOST.mediaEngineStore && HOST.mediaEngineStore();
    if (!M) return null;
    const snap = {};
    for (const [n] of FILTERS) { const g = M["get" + n]; if (typeof g === "function") { try { snap[n] = !!g.call(M); } catch {} } }
    try { if (typeof M.getInputDeviceId === "function") snap.input = M.getInputDeviceId(); } catch {}
    return snap;
  }
  function restoreDiscord() {
    const A = HOST.audioActions && HOST.audioActions();
    if (!A || !saved) { saved = null; return; }
    const back = [];
    for (const [n] of FILTERS) if (n in saved && typeof A["set" + n] === "function") { try { A["set" + n](saved[n]); back.push(n); } catch {} }
    if (saved.input && typeof A.setInputDevice === "function") { try { A.setInputDevice(saved.input); back.push("Eingabegerät"); } catch {} }
    saved = null;
    if (back.length) log("Discord-Spracheinstellungen wiederhergestellt (wie vor dem Live-Start).", "trpf-sys");
  }
  async function setupDiscord(auto = false) {
    // versuchsweise: Discords Spracheinstellungen über die internen Funktionen (Namen können sich ändern)
    const A = HOST.audioActions && HOST.audioActions(), M = HOST.mediaEngineStore && HOST.mediaEngineStore();
    const done = [];
    if (auto && !saved) saved = snapshotDiscord();
    try {
      if (A && M) {
        const ins = Object.values(M.getInputDevices ? M.getInputDevices() : {});
        const cab = ins.find(d => /cable output/i.test(d.name || ""));
        if (cab && A.setInputDevice) { A.setInputDevice(cab.id); done.push(fill("Eingabegerät = {0}", cab.name)); }
        for (const [n, label] of FILTERS)
          if (typeof A["set" + n] === "function") { try { A["set" + n](false); done.push(tt(label)); } catch {} }
      }
    } catch {}
    const rest = "Prüfen in Discord → Einstellungen → Sprache & Video: Eingabegerät „CABLE Output“, Eingabemodus Sprachaktivierung mit niedriger, fester Empfindlichkeit, Rauschunterdrückung/Echo/automatische Verstärkung AUS.";
    if (done.length) { log(fill("Discord eingestellt: {0}.", done.join(", ")) + " " + tt(rest), "trpf-ok"); toast(fill("Discord-Sprache eingestellt ({0} Punkte).", done.length), false, 6000); }
    else { log(rest, "trpf-sys"); toast("Bitte von Hand einstellen – siehe Live-Fenster.", false, 6000); }
  }
  async function send(text, inp) {
    if (!running) return toast("Erst „Live starten“.", true);
    if (!text.trim()) return;
    try {
      const r = await engine.direct("live_text", text);
      if (r) { log(h("span", {}, h("b", {}, "Ich: "), document.createTextNode(text)), "trpf-out"); inp.value = ""; return; }
      log(h("span", {}, h("b", {}, "Ich (Live-Funk an alle): "), document.createTextNode(text)), "trpf-out"); inp.value = "";
      const b = await engine.direct("live_broadcast", text, ctx.stage());
      log(fill("Nachricht verschlüsselt (Stufe {0}, {1} Byte). Zuerst misst Tropfen das Tempo …", ctx.stage(), b.bytes), "trpf-sys");
    } catch (e) { log("Achtung: " + e.message, "trpf-err"); }
  }
  async function sendFile() {
    if (!running) return toast("Erst „Live starten“.", true);
    const i = h("input", { type: "file", style: "display:none", onchange: async () => {
      const f = i.files[0]; i.remove(); if (!f) return;
      try {
        const data = await dateiLesen(f), r = await engine.direct("live_file", f.name, data);
        if (r) log(fill("Datei {0} ({1} Byte) wird über die Verbindung gesendet …", zit(f.name), data.length), "trpf-out");
        else { const b = await engine.direct("live_broadcast_file", f.name, data); log(fill("Datei {0} verschlüsselt ({1} Byte) – Live-Funk an alle …", zit(f.name), b.bytes), "trpf-out"); }
      } catch (e) { log("Achtung: " + e.message, "trpf-err"); }
    } });
    document.body.append(i); i.click();
  }
  // (3.9.1) Sprechtaste: gedrückt halten = aufnehmen, loslassen = senden; kurz antippen = an, nochmal = senden
  async function sendBytes(name, data, what) {
    const r = await engine.direct("live_file", name, data);
    if (r) log(fill("{0} ({1} Byte) wird über die Verbindung gesendet …", what, data.length), "trpf-out");
    else { const b = await engine.direct("live_broadcast_file", name, data); log(fill("{0} verschlüsselt ({1} Byte) – Live-Funk an alle …", what, b.bytes), "trpf-out"); }
  }
  function voiceKey() {
    const IDLE = "Sprechen (halten)";
    let rec = null, tDown = 0, hold = false, timer = null, starting = false;
    const btn = h("button", { title: "Gedrückt halten und sprechen – beim Loslassen geht die Sprachnachricht verschlüsselt raus (kurz antippen: an/aus)" }, IDLE);
    const finish = async () => {
      const r = rec; rec = null; clearInterval(timer); btn.textContent = tt(IDLE); btn.classList.remove("bad");
      if (!r) return;
      let wav = null; try { wav = r.stop(); } catch (e) { log("Achtung: Sprachnachricht: " + e.message, "trpf-err"); return; }
      if (!wav) { log("Sprachnachricht zu kurz (mindestens ½ Sekunde sprechen) – nichts gesendet.", "trpf-sys"); return; }
      const secs = Math.round((wav.length - 60) * 2 / VOICE_FS);
      try { await sendBytes(voiceName(), wav, fill("Sprachnachricht ({0} s)", secs)); } catch (e) { log("Achtung: " + e.message, "trpf-err"); }
    };
    btn.addEventListener("pointerdown", async e => {
      e.preventDefault();
      if (rec) { hold = false; finish(); return; }
      if (!running) { toast("Erst „Live starten“.", true); return; }
      tDown = performance.now(); hold = true;
      const r = new VoiceRecorder(); starting = true;
      try { await r.start(); } catch (err) { starting = false; log("Achtung: Mikrofon: " + (err.message || err.name), "trpf-err"); return; }
      starting = false;
      rec = r; btn.classList.add("bad");
      timer = setInterval(() => { if (!rec) return; const s = rec.seconds(); btn.textContent = tt(`● ${Math.floor(s)} s – ${hold ? "loslassen = senden" : "antippen = senden"}`); if (s >= MAX_VOICE_S) finish(); }, 250);
    });
    const up = () => { if (!rec) { if (starting) hold = false; return; } if (hold && performance.now() - tDown >= 600) finish(); else { hold = false; btn.textContent = tt("Senden (antippen)"); } };
    btn.addEventListener("pointerup", up); btn.addEventListener("pointercancel", up);
    return btn;
  }
  function build(inPage) {
    statusEl = h("span", { class: "trpf-ls" }); meterEl = h("div", { class: "trpf-meter-in" });
    ctrlEl = h("div", {}); setupEl = h("div", {}); sasBox = h("div", {}); logEl = h("div", { class: "trpf-log" });
    sigEl = h("div", { class: "trpf-sigbox" }); xferEl = h("div", {});
    try { if (typeof Notification !== "undefined" && Notification.permission === "default") Notification.requestPermission().catch(() => {}); } catch {}
    const inp = h("input", { type: "text", placeholder: "Nachricht (verbunden: an die Gegenstelle · sonst Live-Funk an alle)", onkeydown: e => { if (e.key === "Enter") { e.preventDefault(); send(inp.value, inp); } } });
    win = h("div", { class: "trpf-live" + (inPage ? " trpf-live-in" : "") },
      h("div", { class: "trpf-lh" }, h("b", {}, "Tropfen Live-Funk"), statusEl,
        inPage ? null : h("button", { class: "trpf-x", title: "Fenster schließen (Live läuft weiter)", onclick: () => { win.style.display = "none"; } }, "×")),
      h("div", { class: "trpf-meter" }, meterEl), sigEl, setupEl, ctrlEl, sasBox, xferEl, logEl,
      h("div", { class: "trpf-lrow" }, inp, h("button", { class: "pri", onclick: () => send(inp.value, inp) }, "Senden"), h("button", { onclick: sendFile, title: "Datei senden" }, "Datei…"), voiceKey()));
    for (const t of ["keydown", "keyup", "keypress", "input", "beforeinput", "paste", "copy", "cut", "focusin", "focusout"]) win.addEventListener(t, e => e.stopPropagation());
    log(WEB ? "So geht es: „Live starten“ drücken, die andere Seite auch (Tropfen-App, Discord-Plugin oder Web-App), dann „Verbinden“. Text, Dateien und Sprachnachrichten gehen verschlüsselt."
      : "So geht es: Tropfen sendet in ein virtuelles Kabel (Mikrofon in Discord = „CABLE Output“) und hört, was Discord abspielt. „Live starten“ drücken, die andere Seite auch, dann „Verbinden“.", "trpf-sys");
    drawSetup(); drawStatus(); drawControls();
  }
  function open() {
    if (win) { win.style.display = win.style.display === "none" ? "" : "none"; return; }
    build(false); document.body.append(win);
  }
  /** (3.9.2) Web-App/Erweiterung: Live-Fenster in einen Tab einsetzen (bleibt beim Tab-Wechsel erhalten) */
  function mount(container) {
    if (!win) build(true);
    container.append(win);
  }
  return { open, mount, stop, get running() { return running; }, _onLive: onLive, _xfers: xfers };
}

export const LIVE_CSS = `
.trpf-punkt{display:inline-block;width:.7em;height:.7em;border-radius:50%;margin-right:.4em}
.trpf-sigbox{display:flex;flex-wrap:wrap;align-items:center;gap:6px;font-size:12px}
.trpf-sigd{display:flex;gap:10px;flex-wrap:wrap;width:100%} .trpf-const{border-radius:4px}
.trpf-mini{font-size:11px!important;padding:1px 6px!important}
.trpf-xf{margin:4px 0;font-size:12px} .trpf-xfh{display:flex;justify-content:space-between;gap:8px}
.trpf-bar{height:6px;border-radius:3px;background:rgba(255,255,255,.1);overflow:hidden} .trpf-bar>div{height:100%;background:#5865f2;transition:width .3s}
.trpf-spark{display:block}
.trpf-live{position:fixed;right:24px;bottom:84px;z-index:10003;width:min(440px,92vw);max-height:78vh;overflow-y:auto;display:flex;flex-direction:column;gap:6px;padding:12px 14px;border-radius:8px;
 background:var(--modal-background,var(--background-primary,#313338));color:var(--text-normal,#dbdee1);font-size:13px;box-shadow:0 8px 32px rgba(0,0,0,.5)}
.trpf-live.trpf-live-in{position:static;width:auto;max-height:none;box-shadow:none;background:transparent;color:inherit;padding:0;font-size:14px}
.trpf-live.trpf-live-in .trpf-log{max-height:40vh}
.trpf-live label{display:block;margin:3px 0}
.trpf-live select,.trpf-live input[type=text]{box-sizing:border-box;width:100%;padding:5px 7px;border:0;border-radius:4px;background:var(--input-background,var(--background-tertiary,#1e1f22));color:var(--text-normal,#dbdee1);font:inherit}
.trpf-live button{font:inherit;font-size:13px;padding:4px 10px;margin:3px 6px 0 0;border:0;border-radius:4px;cursor:pointer;background:var(--button-secondary-background,#4e5058);color:#fff}
.trpf-live button.pri{background:var(--brand-experiment,var(--brand-500,#5865f2))} .trpf-live button.bad{background:var(--status-danger,#da373c)}
.trpf-live button:disabled{opacity:.45;cursor:default}
.trpf-lh{display:flex;align-items:center;gap:8px} .trpf-lh b{font-size:15px}
.trpf-x{margin-left:auto!important;background:none!important;color:var(--interactive-normal,#b5bac1)!important}
.trpf-ls{font-size:12px;color:var(--text-muted,#949ba4)} .trpf-ls.on{color:var(--text-warning,#f0b232)} .trpf-ls.ok{color:var(--status-positive,#23a55a)}
.trpf-meter{height:4px;border-radius:2px;background:var(--background-tertiary,#1e1f22);overflow:hidden} .trpf-meter-in{height:100%;width:0;background:var(--status-positive,#23a55a);transition:width .2s}
.trpf-log{flex:1 0 auto;min-height:120px;max-height:36vh;overflow:auto;padding:6px;border-radius:4px;background:var(--background-secondary,rgba(0,0,0,.15));user-select:text}
.trpf-ll{margin:2px 0;white-space:pre-wrap;word-break:break-word} .trpf-lt{color:var(--text-muted,#949ba4);font-size:11px}
.trpf-ll.trpf-sys{color:var(--text-muted,#949ba4)} .trpf-ll.trpf-in{color:var(--text-normal,#dbdee1)} .trpf-ll.trpf-out{color:var(--text-link,#00a8fc)}
.trpf-ll.trpf-ok{color:var(--status-positive,#23a55a)} .trpf-ll.trpf-err{color:var(--status-danger,#f23f43)}
.trpf-lrow{display:flex;gap:6px;align-items:center;flex:none;position:sticky;bottom:-12px;padding:6px 0 2px;background:inherit} .trpf-lrow input{flex:1} .trpf-lrow button{margin:0!important}
`;
