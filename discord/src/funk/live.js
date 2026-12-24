// Live-Funk wie tropfen/audio/live.py: StreamReceiver (laufende Aufnahme -> Rahmen), LiveEngine (Protokoll ohne Geräte),
// LiveSender (Auto-Rate, Fountain-Sitzung, Nachschub).
import { randomBytes, hex } from "../core.js";
import { OFDMError, PTYPE_CTRL, PTYPE_FOUNTAIN, PTYPE_LINK, PTYPE_TEST, ofdmFrameSeconds, ofdmRx, ofdmScan } from "./ofdm.js";
import { TEST_PLAN, testPayload, ctrlSignal, ofdmRecommend, ofdmTestRx, ofdmTestTx, parseCtrl, reportFrom, reportRec } from "./channeltest.js";
import { ITYPE_NAMES, OutSession, SessionCollector } from "./session.js";
import { modeText } from "./presets.js";
const komma = x => x.toFixed(1).replace(".", ",");               // (Dezimalzeichen je Sprache setzt die Anzeige)

export const PROBE_TIDS = [0, 2, 3, 6];
export const ROBUST_MODE = [0, 2, 0];
export function probeSeconds(tids = PROBE_TIDS) {
  let s = 0; for (const t of tids) { const pid = TEST_PLAN[t][0]; s += ofdmFrameSeconds(pid, 2, 0, testPayload(pid).length); } return s;
}
const concat = parts => { let n = 0; for (const p of parts) n += p.length; const o = new Float64Array(n); let i = 0; for (const p of parts) { o.set(p, i); i += p.length; } return o; };
function percentile(a, q) { const s = a.slice().sort((x, y) => x - y); if (!s.length) return NaN; const p = (s.length - 1) * q / 100, lo = Math.floor(p), hi = Math.ceil(p); return s[lo] + (s[hi] - s[lo]) * (p - lo); }

export class StreamReceiver {
  constructor(fs, maxFrameS = 300) {
    this.fs = fs | 0; this.maxFrameS = maxFrameS;
    this.buf = new Float32Array(0); this.chunks = []; this.base = 0; this.cursor = 0; this.total = 0;
    this.muteUntil = 0; this.pendingEnd = null; this.levels = [];
  }
  now() { return this.total / this.fs; }
  feed(block) {
    if (!block.length) return;
    let b = Float32Array.from(block);
    if (this.muteUntil > this.total) { const k = Math.min(b.length, this.muteUntil - this.total); b.fill(0, 0, k); }
    else {
      let p = 0; for (const v of b) p += v * v; p /= b.length;
      this.levels.push([this.total, 10 * Math.log10(p + 1e-14)]);
      while (this.levels.length && this.levels[0][0] < this.total - 30 * this.fs) this.levels.shift();
    }
    this.chunks.push(b); this.total += b.length;
  }
  mute(seconds) { this.muteUntil = Math.max(this.muteUntil, this.total + Math.floor(seconds * this.fs)); }
  busy() { return this.pendingEnd !== null && this.total < this.pendingEnd; }
  carrier() {
    const lv = this.levels.filter(([s]) => s >= this.total - Math.floor(0.3 * this.fs)).map(x => x[1]);
    if (this.levels.length < 20 || !lv.length) return false;
    const floor = percentile(this.levels.map(x => x[1]), 10);
    const now = 10 * Math.log10(lv.reduce((a, l) => a + 10 ** (l / 10), 0) / lv.length);
    return now > floor + 10 && now > -55;
  }
  channelBusy() { return this.busy() || this.carrier(); }
  levelDb() {
    const n = Math.floor(0.3 * this.fs), parts = []; let have = 0;
    for (const c of [...this.chunks, this.buf].reverse()) { const t = c.subarray(Math.max(0, c.length - (n - have))); parts.push(t); have += t.length; if (have >= n) break; }
    let e = 0, k = 0; for (const p of parts) for (const v of p) { e += v * v; k++; }
    return 20 * Math.log10(Math.max(k ? Math.sqrt(e / k) : 0, 1e-6));
  }
  _merge() {
    if (!this.chunks.length) return;
    let n = this.buf.length; for (const c of this.chunks) n += c.length;
    const o = new Float32Array(n); o.set(this.buf); let i = this.buf.length;
    for (const c of this.chunks) { o.set(c, i); i += c.length; }
    this.buf = o; this.chunks = [];
  }
  poll() {
    const fs = this.fs, end = this.total;
    if (this.pendingEnd !== null && end < this.pendingEnd) return [];
    if (end - this.cursor < Math.floor(0.4 * fs)) return [];
    this._merge();
    const a = Math.max(this.base, this.cursor - Math.floor(0.3 * fs));
    const heads = ofdmScan(Float64Array.from(this.buf.subarray(a - this.base)), fs);
    const out = [];
    let newCursor = Math.max(this.cursor, end - Math.floor(0.8 * fs));
    this.pendingEnd = null;
    for (const h of heads) {
      const sAbs = a + Math.floor(h.t_start * fs), eAbs = a + Math.ceil(h.t_end * fs);
      if (eAbs <= this.cursor + Math.floor(0.05 * fs)) continue;
      const item = { t_start: sAbs / fs, t_end: eAbs / fs, hdr: h.hdr, pid: h.pid };
      if ((eAbs - sAbs) / fs > this.maxFrameS) {
        item.error = `Rahmen zu lang für den Live-Empfang (${Math.round((eAbs - sAbs) / fs)} s).`;
        out.push(item); newCursor = Math.max(newCursor, sAbs + Math.floor(0.1 * fs)); continue;
      }
      if (eAbs + Math.floor(0.15 * fs) > end) {
        newCursor = Math.max(this.cursor, sAbs - Math.floor(0.25 * fs));
        this.pendingEnd = eAbs + Math.floor(0.15 * fs);
        break;
      }
      const lo = Math.max(this.base, sAbs - Math.floor(0.3 * fs)), hi = Math.min(end, eAbs + Math.floor(0.15 * fs));
      const region = Float64Array.from(this.buf.subarray(lo - this.base, hi - this.base));
      try {
        if (h.hdr.ptype === PTYPE_TEST) item.test = ofdmTestRx(region, fs);
        else { const r = ofdmRx(region, fs); delete r.t_start; delete r.t_end; Object.assign(item, r); }
      } catch (e) {
        if (e instanceof OFDMError || e instanceof Error) item.error = e.message; else throw e;
      }
      out.push(item);
      newCursor = Math.max(newCursor, eAbs);
    }
    this.cursor = newCursor;
    const drop = (this.cursor - Math.floor(1.0 * fs)) - this.base;
    if (drop > 0) { this.buf = this.buf.slice(drop); this.base += drop; }
    return out;
  }
}

export class LiveEngine {
  constructor(fs = 48000, leadS = 0.5, levelDb = 0, guardS = 1.0, maxFrameS = 300) {
    this.fs = fs | 0; this.rx = new StreamReceiver(fs, maxFrameS); this.collector = new SessionCollector();
    this.leadS = leadS; this.levelDb = levelDb; this.guardS = guardS;
    this.autoReply = false; this.sender = null; this.tx = []; this.events = []; this.probe = null; this.incoming = new Map();
  }
  now() { return this.rx.now(); }
  feed(b) { this.rx.feed(b); }
  send(signal, what) { this.tx.push([signal, what]); }
  log(text) { this.events.push(["log", text]); }
  _jitter() { if (!this.station) this.station = hex(randomBytes(2)); return (parseInt(this.station, 16) % 8) * 0.25; }   // (50) versetzt antworten
  idle(t, after) { return t >= after + this.guardS && !this.rx.channelBusy(); }
  channelBusy() { return this.rx.channelBusy(); }
  startSender(s) { this.sender = s; s.start(); }
  step() {
    for (const it of this.rx.poll()) this._handle(it);
    const t = this.now();
    if (this.sender) this.sender.tick(t);
    if (this.autoReply) this._responderTick(t);
    const out = this.events; this.events = []; return out;
  }
  _handle(it) {
    if ("error" in it) { this.events.push(["fehler", it]); return; }
    if ("test" in it) { this.events.push(["test", it]); this._probeAdd(it); return; }
    const pt = it.ptype;
    if (pt === PTYPE_CTRL) {
      let obj; try { obj = parseCtrl(it.payload); } catch (e) { this.events.push(["fehler", { ...it, error: e.message }]); return; }
      this.events.push(["steuer", obj]);
      if (this.sender) this.sender.onCtrl(obj, it.t_end);
      if (this.autoReply) this._responderCtrl(obj, it);
    } else if (pt === PTYPE_FOUNTAIN) {
      let done, st;
      try { [done, st] = this.collector.add(it.payload); } catch (e) { this.events.push(["fehler", { ...it, error: e.message }]); return; }
      const sid = hex(st.sid);
      if (!this.incoming.has(sid)) this.incoming.set(sid, { end: null, last_end: 0, done: false, replied: false });
      const inc = this.incoming.get(sid);
      inc.last_end = Math.max(inc.last_end, it.t_end);
      if (done) {
        if (inc.done) inc.replied = false;
        else { inc.done = true; inc.replied = false; this.events.push(["sitzung", { itype: st.itype, payload: this.collector.payload(st), sid, pakete: st.dec.have, K: st.K, info: it }]); }
      } else this.events.push(["sitzung_teil", this.collector.missingText(st)]);
    } else if (pt === PTYPE_LINK) return;
    else this.events.push(["nachricht", it]);
  }
  _sendCtrl(obj, what) { this.send(ctrlSignal(obj, this.fs, this.leadS, this.levelDb), what); }
  _responderCtrl(obj, it) {
    if (obj.typ === "ruf") {
      const tids = (Array.isArray(obj.probe) ? obj.probe : []).filter(t => Number.isInteger(t) && t >= 0 && t < TEST_PLAN.length).slice(0, TEST_PLAN.length);
      this.probe = { sid: String(obj.sid ?? "").slice(0, 32), tids: new Set(tids), meas: {}, last_end: it.t_end, deadline: it.t_end + probeSeconds(tids) + 2.5 };
      this.log(`Ruf empfangen – messe die Probe (${tids.length} Testrahmen).`);
    } else if (obj.typ === "daten") {
      const sid = String(obj.sid ?? "").slice(0, 32), dauer = obj.dauer;
      if (!(typeof dauer === "number" && dauer >= 0 && dauer < 3600)) return;
      if (!this.incoming.has(sid)) this.incoming.set(sid, { end: null, last_end: 0, done: false, replied: false });
      const inc = this.incoming.get(sid);
      inc.end = it.t_end + dauer; inc.last_end = Math.max(inc.last_end, it.t_end); inc.replied = false;
    }
  }
  _probeAdd(it) {
    const p = this.probe; if (!p) return;
    for (const [k, m] of Object.entries(it.test.frames)) if (p.tids.has(+k)) p.meas[k] = m;
    p.last_end = Math.max(p.last_end, it.t_end);
  }
  _responderTick(t) {
    const p = this.probe;
    if (p && !this.rx.channelBusy() && ((Object.keys(p.meas).length >= p.tids.size && [...p.tids].every(x => x in p.meas) && this.idle(t, p.last_end)) || t > p.deadline)) {
      this.probe = null;
      const meas = { frames: p.meas, clipped: 0, fs: this.fs };
      const rep = Object.keys(p.meas).length ? reportFrom(meas, ofdmRecommend(meas)) : { typ: "bericht", v: 1, empf: null, zeilen: [], margin: 2.0, fluct: 0.0 };
      rep.sid = p.sid;
      const r = reportRec(rep);
      this.log(r ? `Tempo-Messung beantwortet: ${modeText(r)} empfohlen.` : "Tempo-Messung beantwortet: keine Einstellung ist sicher.");
      this._sendCtrl(rep, "Antwort: Bericht zur Probe");
    }
    for (const [sid, inc] of this.incoming) {
      if (inc.replied) continue;
      const ref = Math.max(inc.end || 0, inc.last_end);
      if (inc.done) { if (this.idle(t, ref + this._jitter())) { inc.replied = true; this._sendCtrl({ typ: "ok", sid, von: this.station }, "Antwort: OK (vollständig)"); } }
      else if (t >= ref + this._jitter() + (inc.end !== null ? this.guardS + 1 : 3) && !this.rx.channelBusy()) {
        const sess = [...this.collector.sessions.values()].find(s => hex(s.sid) === sid);
        const fehlen = sess ? sess.dec.missing() : -1;
        inc.replied = true;
        this.log(`Nachschub angefordert: es fehlen ${fehlen >= 0 ? fehlen : "alle"} Pakete.`);
        this._sendCtrl({ typ: "nachschub", sid, fehlen, von: this.station }, "Antwort: Nachschub anfordern");
      }
    }
  }
}

export class LiveSender {
  constructor(eng, payload, itype, { mode = null, probe = true, extraPct = 10, frameS = 8, maxRounds = 4, timeoutS = 10, maxWavS = 0, confirm = true } = {}) {
    if (!probe && !mode) throw new Error("Live-Senden: ohne Probe wird eine Einstellung gebraucht.");
    Object.assign(this, { eng, payload, itype, mode, probe, extraPct, frameS, maxRounds, timeoutS, maxWavS, confirm });
    this.state = "neu"; this.rounds = 0; this.probes = 0; this.sess = null; this.tWait = null; this.todo = null;
    this.sid = hex(randomBytes(4)); this.sentPackets = 0;
  }
  get finished() { return ["fertig", "fehler", "abgebrochen"].includes(this.state); }
  _wait(s) { this.tWait = this.eng.now() + s + this.timeoutS + Math.random() * 1.5; }
  start() { if (this.probe) this._sendProbe(); else this._beginData(this.mode, "eingestelltes Tempo"); }
  cancel() { if (!this.finished) { this.state = "abgebrochen"; this.eng.log("Live-Senden abgebrochen."); } }
  _sendProbe() {
    const e = this.eng; this.probes++;
    const sig = ofdmTestTx(e.fs, e.leadS, { typ: "ruf", sid: this.sid, probe: PROBE_TIDS }, PROBE_TIDS, e.levelDb);
    e.send(sig, "Tempo-Messung"); this.state = "probe"; this._wait(sig.length / e.fs);
    e.log("Tempo-Messung gesendet, warte auf die Antwort der Gegenstelle …");
  }
  _beginData(mode, why) {
    const e = this.eng, [pid, b, ri] = mode, spitze = mode[3] || "leistung";
    this.sess = new OutSession(this.payload, this.itype, pid, b, ri, this.frameS, spitze);
    this.state = "daten";
    e.log(`Sende ${ITYPE_NAMES[this.itype] || "Daten"} (${this.payload.length} Byte, ${this.sess.K === 1 ? "1 Paket" : `${this.sess.K} Pakete`}): ${modeText({ pid, b, ri })} – ${why}.`);
    this._sendData(this.sess.firstBatch(this.extraPct), "Daten");
  }
  _announce(n, dauer) { const e = this.eng; return ctrlSignal({ typ: "daten", sid: hex(this.sess.sid), n, dauer: Math.round(dauer * 100) / 100, K: this.sess.K }, e.fs, e.leadS, e.levelDb); }
  _sendData(esis, label) {
    const e = this.eng, annS = this._announce(esis.length, 9999.99).length / e.fs;
    const sigs = this.sess.signals(esis, e.fs, e.leadS, e.levelDb, this.maxWavS, 0, annS);
    const dauer = sigs.reduce((s, x) => s + x.length, 0) / e.fs + 1.0 * (sigs.length - 1);
    const ann = this._announce(esis.length, dauer);
    sigs.forEach((s, i) => e.send(i === 0 ? concat([ann, s]) : s, `${label} (${esis.length} Pakete)` + (sigs.length > 1 ? `, Teil ${i + 1} von ${sigs.length}` : "")));
    this.sentPackets += esis.length;
    if (this.confirm) this._wait(ann.length / e.fs + dauer);
    else { this.state = "fertig"; e.log("Gesendet (ohne Bestätigung)."); }
  }
  _later(fn, tEnd) { this.todo = [fn, tEnd + this.eng.guardS]; }
  onCtrl(obj, tEnd) {
    const e = this.eng;
    if (this.state === "probe" && obj.typ === "bericht" && obj.sid === this.sid) {
      const rec = reportRec(obj); this.state = "start";
      if (!rec) { e.log("Tempo-Messung: Die Gegenstelle meldet, dass keine Einstellung sicher ist – ich nehme die robusteste."); this._later(() => this._beginData(ROBUST_MODE, "robusteste Einstellung"), tEnd); }
      else {
        e.log(`Tempo-Messung: ${komma(rec.kbps)} kbit/s möglich, mit ${komma(rec.reserve)} dB Reserve.`);
        const mode = [rec.pid, rec.b, rec.ri, rec.spitze];
        this._later(() => this._beginData(mode, "von der Gegenstelle empfohlen"), tEnd);
      }
    } else if ((this.state === "daten" || this.state === "sammeln") && this.sess && obj.sid === hex(this.sess.sid)) {
      if (obj.typ === "ok") {                     // (50) einer→viele: nach der ersten Bestätigung weitere Empfänger sammeln
        (this.oks = this.oks || new Set()).add(String(obj.von || "?").slice(0, 8));
        if (this.state === "daten") { this.state = "sammeln"; this.todo = null; this.tWait = tEnd + e.guardS + 3; e.log(`Gegenstelle bestätigt: vollständig empfangen (${this.sentPackets} Pakete gesendet, nötig ${this.sess.K}).`); }
        else this.tWait = Math.max(this.tWait || 0, tEnd + e.guardS + 2);
      }
      else if (obj.typ === "nachschub" && this.state === "sammeln" && !this.todo) { const f = obj.fehlen; this.state = "daten"; this._later(() => this._more(f), tEnd); }
      else if (obj.typ === "nachschub" && !this.todo) { const f = obj.fehlen; this._later(() => this._more(f), tEnd); }
    }
  }
  _more(fehlen) {
    const e = this.eng; this.rounds++;
    if (this.rounds > this.maxRounds) { this.state = "fehler"; e.log("Zu viele Runden ohne Bestätigung – abgebrochen."); return; }
    const ok = Number.isInteger(fehlen) && fehlen > 0 && fehlen <= this.sess.K;
    let n = ok ? fehlen : Math.max(1, Math.ceil(this.sess.K * 0.25)); n += Math.max(1, Math.floor(n / 4));
    e.log(`Nachschub: sende ${n} weitere Pakete (Runde ${this.rounds} von ${this.maxRounds}).`);
    this._sendData(this.sess.more(n), `Nachschub, Runde ${this.rounds}`);
  }
  tick(t) {
    if (this.finished) return;
    if (this.todo) { const [fn, nb] = this.todo; if (t >= nb && !this.eng.channelBusy()) { this.todo = null; fn(); } return; }
    if (this.tWait === null || t < this.tWait || this.eng.channelBusy()) return;
    if (this.state === "sammeln") {
      this.state = "fertig"; const n = this.oks ? this.oks.size : 0;
      if (n > 1) this.eng.log(`${n} Empfänger haben bestätigt (${[...this.oks].sort().join(", ")}).`);
      return;
    }
    if (this.state === "probe") {
      if (this.probes >= 2) {
        if (this.mode) { this.eng.log("Tempo-Messung: keine Antwort – ich sende mit dem eingestellten Tempo."); this._beginData(this.mode, "eingestelltes Tempo"); }
        else { this.state = "fehler"; this.eng.log("Tempo-Messung: keine Antwort der Gegenstelle – abgebrochen."); }
        return;
      }
      this.eng.log("Tempo-Messung: keine Antwort – ich messe noch einmal."); this._sendProbe();
    } else if (this.state === "daten") { this.eng.log("Keine Bestätigung erhalten."); this._more(null); }
  }
}
