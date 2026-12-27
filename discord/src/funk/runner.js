import { LAST_CONST } from "./ofdm.js";
// Live-Link im Worker: wie LiveRunner der App (Halbduplex: Eingang stumm während der eigenen Sendung, „erst hören,
// dann senden“), nur ohne Geräte – Audio kommt per Nachricht vom Hauptthread, Sendungen gehen dorthin zurück.
import { decodeText, b32Encode, encodeText, b32Decode, encryptFile, decryptFile } from "../core.js";
import { LinkEngine } from "./link.js";
import { LinkKeys } from "./linkkeys.js";
import { LiveSender } from "./live.js";
import { ITYPE_RAW, ITYPE_TEXT, ITYPE_FILE } from "./session.js";
import { PTYPE_RAW, PTYPE_TEXT } from "./ofdm.js";

const PRE_S = 0.15, POST_S = 0.15, MAX_WAIT_S = 20;

export class LiveRunnerW {
  constructor(post) { this.post = post; this.eng = null; this.kr = null; this.krs = []; }
  ev(kind, data) { this.post(["ev", kind, data]); }
  start(cfg) {
    this.kr = cfg.kr; this.zusatz = cfg.zusatz || 0; this.krs = cfg.krs || [cfg.kr];
    const keys = new LinkKeys(cfg.kr, !!cfg.public);
    this.eng = new LinkEngine(cfg.fs, keys, { kex: !!cfg.kex, duplex: !!cfg.duplex, stufen: cfg.stufen || "chat", leadS: cfg.leadS ?? 0.5,
      levelDb: cfg.levelDb ?? 0, txFix: cfg.txFix ?? "auto", rxFix: cfg.rxFix ?? "auto", txCr: cfg.txCr ?? "auto", rxCr: cfg.rxCr ?? "auto" });
    this.eng.autoReply = true;
    this.fs = cfg.fs; this.txBusyUntil = 0; this.busySince = 0; this.waiting = false; this.lastLevel = 0; this.stage = cfg.stage || 3;
    this.ev("log", `Live bereit – Schlüsselbund „${cfg.kr.name || "?"}“, Fingerabdruck ${keys.fingerprint}, ${cfg.fs} Hz.`);
    return { kennung: keys.kennung };
  }
  stop() { if (this.eng && this.eng.connected) this.eng.disconnect(); this.eng = null; }
  setKeyring(kr, isPublic) { this.kr = kr; this.eng.setKeys(new LinkKeys(kr, !!isPublic)); }
  setOptions(o) { this.eng.setOptions(o); }
  audio(blk) {
    const e = this.eng; if (!e) return;
    e.feed(blk);
    for (const [k, d] of e.step()) this._event(k, d);
    const t = e.now();
    if (t - this.lastLevel > 0.25) {
      this.lastLevel = t;
      const d = { db: e.rx.levelDb(), status: e.status() };
      if (LAST_CONST.seq !== this.constSeq && LAST_CONST.pts) { this.constSeq = LAST_CONST.seq; d.konst = { b: LAST_CONST.b, pts: Array.from(LAST_CONST.pts) }; }
      this.ev("pegel", d);
    }
    while (e.tx.length) {
      if (!e.duplexActive && e.channelBusy() && t < this.busySince + MAX_WAIT_S) {
        if (!this.waiting) { this.ev("log", "Kanal belegt – warte mit dem Senden."); this.waiting = true; }
        break;
      }
      this.waiting = false;
      const [sig, what] = e.tx.shift();
      const now = e.rx.total, start = Math.max(now, this.txBusyUntil);
      this.txBusyUntil = start + sig.length + Math.floor((PRE_S + POST_S) * this.fs);
      if (!e.duplexActive) e.rx.mute((this.txBusyUntil - now) / this.fs + 0.5);
      const f32 = Float32Array.from(sig);
      this.post(["tx", f32, what], [f32.buffer]);
    }
    if (!e.tx.length || !e.channelBusy()) this.busySince = t;
  }
  async _event(kind, d) {
    if (kind === "sitzung") {                                  // Live-Funk ohne Verbindung: Nachricht/Datei an alle
      try {
        if (d.itype === ITYPE_FILE) {
          const out = await this._tryKeys(kr => decryptFile(d.payload, kr));
          this.ev("funk_datei", { name: out.name, data: out.data, size: out.size, kr: out.krName });
        } else {
          const code = d.itype === ITYPE_RAW ? b32Encode(d.payload) : new TextDecoder().decode(d.payload);
          const r = await this._tryKeys(kr => decodeText(code, kr, d.itype === ITYPE_TEXT));
          this.ev("funk_text", { text: r.plain, stage: r.stage, kr: r.krName });
        }
      } catch (e) { this.ev("log", "Live-Funk-Nachricht empfangen, aber kein Schlüsselbund passt (" + e.message + ")."); }
      return;
    }
    if (kind === "nachricht" && (d.ptype === PTYPE_RAW || d.ptype === PTYPE_TEXT)) {
      try {
        const code = d.ptype === PTYPE_RAW ? b32Encode(d.payload) : new TextDecoder().decode(d.payload);
        const r = await this._tryKeys(kr => decodeText(code, kr, d.ptype === PTYPE_TEXT));
        this.ev("funk_text", { text: r.plain, stage: r.stage, kr: r.krName });
      } catch {}
      return;
    }
    if (kind === "test" || kind === "steuer" || kind === "sitzung_teil" || kind === "link_rahmen") {
      if (kind === "sitzung_teil") this.ev("log", d);
      return;
    }
    if (kind === "fehler") { const msg = d && (d.error || d); if (d && d.hdr && !this.eng.connected) return; this.ev("log", "Achtung: " + msg); return; }
    this.ev(kind, d);
  }
  async _tryKeys(fn) {
    let last = null;
    for (const kr of [this.kr, ...this.krs.filter(k => k !== this.kr && k.id !== this.kr.id)]) {
      try { const r = await fn(kr); r.krName = kr.name; return r; } catch (e) { last = e; if (e.kind !== "auth") break; }
    }
    throw last || new Error("kein Schlüsselbund");
  }
  connect() { this.eng.connect(); }
  disconnect() { this.eng.disconnect(); }
  test() { return this.eng.requestTest(); }
  sendText(text) {
    if (this.eng.connected) return { tid: this.eng.sendText(text), via: "link" };
    return null;
  }
  sendFile(name, data) { if (!this.eng.connected) return null; return { tid: this.eng.sendFile(name, data, "", true), via: "link" }; }
  /** Live-Funk ohne Verbindung (wie die App): Nachricht verschlüsselt als Sitzung an alle, die zuhören */
  async broadcast(text, stage) {
    const code = await encodeText(text, this.kr, stage, this.zusatz);
    const [payload, itype] = stage >= 2 ? [b32Decode(code), ITYPE_RAW] : [new TextEncoder().encode(code), ITYPE_TEXT];
    this.eng.startSender(new LiveSender(this.eng, payload, itype, { mode: [0, 2, 0, "leistung"], probe: true, extraPct: 15, frameS: 8 }));
    return { via: "funk", bytes: payload.length };
  }
  async broadcastFile(name, data) {
    const enc = await encryptFile(data, name, this.kr, { zusatz: this.zusatz });
    if (enc.length > (4 << 20)) throw new Error("Datei zu groß für Live-Funk (Grenze 4 MiB).");
    this.eng.startSender(new LiveSender(this.eng, enc, ITYPE_FILE, { mode: [0, 2, 0, "leistung"], probe: true, extraPct: 15, frameS: 8 }));
    return { via: "funk", bytes: enc.length };
  }
  cancelBroadcast() { if (this.eng.sender) this.eng.sender.cancel(); }
}
