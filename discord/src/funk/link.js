// Direktverbindung wie tropfen/audio/link.py (LinkEngine, Protokoll-Version 2, kompatibel zu Tropfen 3.9)
import pako from "pako";
import { cat, utf8, randomBytes, hex, unhex, sha256 } from "../core.js";
import { LDPC_N, OFDM_MODS, OFDM_PROFILE_DEFS, OFDM_RATES, OFDM_PEAK, PTYPE_LINK, ofdmFrameSeconds, ofdmNetBps, ofdmTxFrames, ofdmProfile, _leadTone } from "./ofdm.js";
import { TEST_PLAN, OFDM_REQ_SNR, noiseSlope, ofdmRecommend, ofdmTestTx } from "./channeltest.js";
import { entpacken } from "../entpacken.js";
import { LiveEngine, probeSeconds } from "./live.js";
import { FUNK_LEITERN, funkErlaubt, funkProfile, modeText } from "./presets.js";
import { COMMIT_LEN, KEM_EK_LEN, TAG_LEN, HAS_KEM, PAKE, SCHICHTEN, kemLevel, LinkSession, commitHash, cpaceNew, exchangedBundle, fingerprintText, kemDecaps, kemEncaps, kemNew, sasCode, sessionOkm, transcript, x25519New, x25519Shared } from "./linkkeys.js";

export const TROPFEN_VERSION = "3.9.7";
const LINK_VERSION = 2;
export const K_CONNECT = 1, K_ACCEPT = 2, K_CONFIRM = 3, K_DATA = 4, K_ACK = 5, K_BYE = 6, K_REJECT = 7;
export const KIND_NAMES = { 1: "Ruf", 2: "Annahme", 3: "Bestätigung", 4: "Daten", 5: "Quittung", 6: "Trennen", 7: "Abgelehnt" };
const FL_INIT = 1, HEAD = 13, SEG = 240, DATA_HEAD = 20, RUNS_PER_FRAME = 8, MAX_ACK_RUNS = 200, MAX_META = 4096;
const F_LAST = 1, F_FILE = 2, F_COMP = 4, ST_RUN = 0, ST_DONE = 1, ST_REJ = 2;
const SPAN = Math.floor((8 << 20) / SEG), MAX_INCOMING = 16, CACHE_CHUNKS = 48;
const PROFILE_PROBE = { 0: 0, 1: 3, 2: 6 }, LOW_PROBE = 2, LINK_PROBE_TIDS = [0, 2, 3, 6];
export const ROBUST = { pid: 0, b: 2, ri: 0, spitze: "leistung", level_db: 0 };
const CTRL_MODES = [ROBUST, { ...ROBUST, b: 1 }, { ...ROBUST, pid: 1, b: 1 }];
const MARGIN_MIN = 2, MARGIN_MAX = 6, DUPLEX_WINDOW = 2;
const LINK_CHUNK = 32 << 10, MAX_LINK_BYTES = 256 * 2 ** 30, MAX_LINK_TEXT = 16 << 20, MAX_LINK_MEM = 64 << 20;
const TD = new TextDecoder("utf-8", { fatal: true }), TDL = new TextDecoder("utf-8");
const isInt = v => typeof v === "number" && Number.isInteger(v);
const u16 = v => Uint8Array.of((v >> 8) & 255, v & 255);
const u32 = v => Uint8Array.of(v >>> 24, (v >>> 16) & 255, (v >>> 8) & 255, v & 255);
const u64 = v => { const b = new Uint8Array(8); new DataView(b.buffer).setBigUint64(0, BigInt(v)); return b; };
const concatF = parts => { let n = 0; for (const p of parts) n += p.length; const o = new Float64Array(n); let i = 0; for (const p of parts) { o.set(p, i); i += p.length; } return o; };

// ---------- Pakete ----------
export function pack(kind, flags, linkId, seq, body, restS = 0, tagger = null) {
  const rest = Math.max(0, Math.min(65535, Math.ceil(restS * 10)));
  const p = cat(Uint8Array.of(0x54, 0x4C, LINK_VERSION, kind, flags), linkId, u16(seq & 0xFFFF), u16(rest), body);
  return cat(p, tagger ? tagger(p) : new Uint8Array(TAG_LEN));
}
export function unpack(p) {
  if (p.length < HEAD + TAG_LEN || p[0] !== 0x54 || p[1] !== 0x4C || p[2] !== LINK_VERSION || !(p[3] in KIND_NAMES) || (p[4] & ~FL_INIT))
    throw new Error("kein Rahmen der Direktverbindung");
  return { kind: p[3], init: !!(p[4] & FL_INIT), link_id: p.slice(5, 9), seq: (p[9] << 8) | p[10], rest_s: ((p[11] << 8) | p[12]) / 10,
    body: p.slice(HEAD, p.length - TAG_LEN), signed: p.slice(0, p.length - TAG_LEN), tag: p.slice(p.length - TAG_LEN) };
}
const js = obj => pako.deflate(utf8(JSON.stringify(obj)), { level: 9 });
function unjs(b, limit = 64 << 10) {
  let obj;
  try { obj = JSON.parse(TD.decode(entpacken(b, limit))); } catch { throw new Error("Inhalt unlesbar"); }
  if (!obj || typeof obj !== "object" || Array.isArray(obj)) throw new Error("Inhalt unlesbar");
  return obj;
}
const safeJs = b => { try { return unjs(b); } catch { return {}; } };
function splitMeta(body, off) {
  if (body.length < off + 2) throw new Error("zu kurz");
  const n = (body[off] << 8) | body[off + 1];
  if (body.length < off + 2 + n) throw new Error("zu kurz");
  return [unjs(body.slice(off + 2, off + 2 + n)), body.slice(off + 2 + n)];
}
const withMeta = obj => { const j = js(obj); return cat(u16(j.length), j); };
function intv(v, lo = 0, hi = 2 ** 62) { if (!isInt(v) || v < lo || v > hi) throw new Error("keine gültige Zahl"); return v; }
const maxTotal = () => MAX_LINK_BYTES + MAX_META + 16 + 16 * (Math.floor(MAX_LINK_BYTES / LINK_CHUNK) + 2);
export function dataBody(tid, flags, total, metaLen, batch, runs, payload) {
  const h = new Uint8Array(DATA_HEAD), dv = new DataView(h.buffer);
  dv.setUint32(0, tid); h[4] = flags; dv.setBigUint64(5, BigInt(total)); dv.setUint16(13, metaLen); dv.setUint32(15, batch >>> 0); h[19] = runs.length;
  const r = new Uint8Array(6 * runs.length), rv = new DataView(r.buffer);
  runs.forEach(([s, c], i) => { rv.setUint32(6 * i, s); rv.setUint16(6 * i + 4, c); });
  return cat(h, r, payload);
}
export function parseData(body) {
  if (body.length < DATA_HEAD) throw new Error("Datenrahmen zu kurz");
  const dv = new DataView(body.buffer, body.byteOffset, body.byteLength);
  const tid = dv.getUint32(0), flags = body[4], total = Number(dv.getBigUint64(5)), mlen = dv.getUint16(13), batch = dv.getUint32(15), nr = body[19];
  if ((flags & ~(F_LAST | F_FILE | F_COMP)) || !(total > 0 && total <= maxTotal()) || !(mlen >= 2 && mlen <= MAX_META) || !(nr > 0 && nr <= RUNS_PER_FRAME) || body.length < DATA_HEAD + 6 * nr)
    throw new Error("Datenrahmen: ungültige Kopfdaten");
  const nseg = Math.ceil(total / SEG), runs = []; let pos = DATA_HEAD, prev = 0;
  for (let k = 0; k < nr; k++) {
    const s = dv.getUint32(pos), c = dv.getUint16(pos + 4); pos += 6;
    if (c === 0 || s < prev || s + c > nseg) throw new Error("Datenrahmen: Segmentnummern ungültig");
    runs.push([s, c]); prev = s + c;
  }
  const payload = body.slice(pos);
  let want = runs.reduce((a, [, c]) => a + c, 0) * SEG;
  const last = runs[runs.length - 1];
  if (last[0] + last[1] === nseg) want -= SEG - (total - (nseg - 1) * SEG);
  if (payload.length !== want) throw new Error("Datenrahmen: Länge passt nicht");
  return { tid, flags, total, meta_len: mlen, batch, runs, payload };
}
export function toRuns(idx) {
  const runs = [];
  for (const i of [...idx].sort((a, b) => a - b)) { const r = runs[runs.length - 1]; if (r && r[0] + r[1] === i) r[1]++; else runs.push([i, 1]); }
  return runs;
}
function inRuns(i, runs) { for (const [s, c] of runs) { if (i < s) return false; if (i < s + c) return true; } return false; }

// ---------- Einstellungen ----------
export const modeKbps = m => ofdmNetBps(m.pid, m.b, m.ri) / 1000;
const ladder = () => OFDM_MODS.flatMap(b => OFDM_RATES.map((_, ri) => [b, ri])).sort((x, y) => OFDM_REQ_SNR[x[0]][x[1]] - OFDM_REQ_SNR[y[0]][y[1]]);
export function stepDown(m, rungs, stufen = "frei") {
  const lad = FUNK_LEITERN[stufen];
  if (!lad) {
    const l1 = ladder(); let i = l1.findIndex(([b, ri]) => b === m.b && ri === m.ri); if (i < 0) i = 0;
    const [b, ri] = l1[Math.max(0, i - rungs)]; return { ...m, b, ri };
  }
  let i = lad.findIndex(([p, b, ri]) => p === m.pid && b === m.b && ri === m.ri);
  if (i < 0) { const kb = modeKbps(m) * 1000 + 1e-6; i = 0; lad.forEach((r, j) => { if (ofdmNetBps(...r) <= kb) i = j; }); }
  const [p, b, ri] = lad[Math.max(0, i - rungs)];
  return { ...m, pid: p, b, ri };
}
export function stufeNr(m, stufen) { const lad = FUNK_LEITERN[stufen]; if (!lad) return null; const i = lad.findIndex(([p, b, ri]) => p === m.pid && b === m.b && ri === m.ri); return i < 0 ? null : i + 1; }
export function validMode(e) {
  if (!e || typeof e !== "object") return null;
  const num = v => (typeof v === "number" ? v : typeof v === "string" && v.trim() !== "" ? Number(v) : NaN);
  const m = { pid: Math.trunc(num(e.pid)), b: Math.trunc(num(e.b)), ri: Math.trunc(num(e.ri)), level_db: e.level_db == null ? 0 : num(e.level_db), spitze: e.spitze === "sauber" ? "sauber" : "leistung" };
  if ([m.pid, m.b, m.ri, m.level_db].some(v => !Number.isFinite(v))) return null;
  if (!(m.pid in OFDM_PROFILE_DEFS) || !OFDM_MODS.includes(m.b) || !(m.ri >= 0 && m.ri < OFDM_RATES.length) || !(m.level_db >= -40 && m.level_db <= 0)) return null;
  return m;
}
export function parseFix(v) {
  if (v == null || v === "auto" || v === "") return null;
  if (!Array.isArray(v) || v.length !== 3) return null;
  const [p, b, ri] = v.map(x => Math.trunc(+x));
  return validMode({ pid: p, b, ri }) ? [p, b, ri] : null;
}
export function parseCr(v) { if (v == null || v === "auto" || v === "" || typeof v === "boolean") return null; const n = Math.trunc(+v); return Number.isFinite(n) && n >= 0 && n < OFDM_RATES.length ? n : null; }
export function withRate(m, ri) {
  if (!m || ri == null || m.ri === ri) return m;
  const need = OFDM_REQ_SNR[m.b][m.ri], ok = OFDM_MODS.filter(b => OFDM_REQ_SNR[b][ri] <= need + 1e-9);
  return { ...m, b: ok.length ? Math.max(...ok) : Math.min(...OFDM_MODS), ri };
}
export function probeTids(stufen) {
  if (!(stufen in FUNK_LEITERN)) return [...LINK_PROBE_TIDS];
  return [PROFILE_PROBE[0], LOW_PROBE, ...funkProfile(stufen).filter(p => p !== 0).map(p => PROFILE_PROBE[p])];
}

// ---------- Datenstrom ----------
class Layout {
  constructor(total, metaLen) {
    if (!(metaLen >= 2 && metaLen <= MAX_META)) throw new Error("Datenstrom: Metadaten ungültig");
    const m0 = metaLen + 16;
    if (total < m0) throw new Error("Datenstrom: zu kurz");
    const rest = total - m0, step = LINK_CHUNK + 16, n = Math.ceil(rest / step);
    if (n && rest - (n - 1) * step < 17) throw new Error("Datenstrom: Länge ungültig");
    Object.assign(this, { total, metaLen, m0, step, ch: LINK_CHUNK });
    this.content = rest - 16 * n;
    if (this.content > MAX_LINK_BYTES) throw new Error("Datenstrom: zu groß");
    this.nchunks = n + 1; this.nseg = Math.ceil(total / SEG);
  }
  static totalFor(metaLen, content) { return metaLen + 16 + content + 16 * Math.ceil(content / LINK_CHUNK); }
  chunkSpan(c) { if (c === 0) return [0, this.m0]; const a = this.m0 + (c - 1) * this.step; return [a, Math.min(a + this.step, this.total)]; }
  chunkAt(pos) { return pos < this.m0 ? 0 : 1 + Math.floor((pos - this.m0) / this.step); }
  segSpan(i) { const a = i * SEG; return [a, Math.min(a + SEG, this.total)]; }
}
const chunkNonce = (tid, c, fromInit) => cat(utf8("TLv2"), u32(tid), u64(c), Uint8Array.of(fromInit ? 1 : 2), new Uint8Array(7));
const chunkAad = (linkId, tid, c, lay, fromInit) => cat(utf8("Tropfen3.6/Link|"), linkId, Uint8Array.of(fromInit ? 1 : 2), u32(tid), u64(c), u64(lay.total), u16(lay.metaLen), Uint8Array.of(c === lay.nchunks - 1 ? 1 : 0));

// (3.9, Punkt 49) Fortsetzen – gleiche Kennung wie file_fid() der App: Name, Größe und der ganze Inhalt
export const fileFid = (name, size, data) => hex(sha256(cat(utf8(`Tropfen/fid2|${name}|${size}|`), data))).slice(0, 32);
const fidOk = f => typeof f === "string" && /^[0-9a-f]{32}$/.test(f);
const MAX_PARKED = 128 << 20;
class OutTransfer {
  constructor(tid, art, name, typ, size, meta, sess, linkId, fromInit, data, comp) {
    Object.assign(this, { tid, art, name, typ, size, comp, meta, sess, linkId, fromInit, data });
    this.lay = new Layout(Layout.totalFor(meta.length, data.length), meta.length);
    this.n = this.lay.nseg; this.nextNew = 0; this.retx = new Set(); this.inflight = new Map();
    this.base = 0; this.have = 0; this.done = false; this.failed = null; this.cache = new Map();
  }
  close() {}
  _plain(c) { if (c === 0) return this.meta; const [a, b] = this.lay.chunkSpan(c), off = (c - 1) * this.lay.ch; return this.data.subarray(off, off + b - a - 16); }
  sealed(c) {
    let ct = this.cache.get(c);
    if (ct) { this.cache.delete(c); this.cache.set(c, ct); return ct; }
    ct = this.sess.seal(this._plain(c), chunkAad(this.linkId, this.tid, c, this.lay, this.fromInit), chunkNonce(this.tid, c, this.fromInit));
    this.cache.set(c, ct);
    while (this.cache.size > CACHE_CHUNKS) this.cache.delete(this.cache.keys().next().value);
    return ct;
  }
  seg(i) {
    let [a, b] = this.lay.segSpan(i); const out = []; let c = this.lay.chunkAt(a);
    while (a < b) { const [ca, cb] = this.lay.chunkSpan(c), e = Math.min(b, cb); out.push(this.sealed(c).subarray(a - ca, e - ca)); a = e; c++; }
    return cat(...out);
  }
  remaining() { return this.retx.size + (this.n - this.nextNew); }
  canSend() { return !this.done && (this.retx.size > 0 || this.nextNew < Math.min(this.n, this.base + SPAN)); }
  take(k) {
    const out = [...this.retx].sort((a, b) => a - b).slice(0, k);
    for (const i of out) this.retx.delete(i);
    const lim = Math.min(this.n, this.base + SPAN);
    while (out.length < k && this.nextNew < lim) out.push(this.nextNew++);
    return out.sort((a, b) => a - b);
  }
  onAck(upto, runs, have, hi, batchLimit) {
    upto = Math.min(upto, this.n);
    this.base = Math.max(this.base, upto); this.have = Math.max(have, upto);
    if (upto > this.nextNew) this.nextNew = upto;
    for (const [i, b] of [...this.inflight]) {
      if (i < upto || inRuns(i, runs)) this.inflight.delete(i);
      else if (batchLimit == null || (b <= batchLimit && i < hi)) { this.inflight.delete(i); this.retx.add(i); }
    }
    if (this.retx.size) this.retx = new Set([...this.retx].filter(i => !(i < upto || inRuns(i, runs))));
  }
  lost(batchLimit = null) { for (const [i, b] of [...this.inflight]) if (batchLimit == null || b <= batchLimit) { this.inflight.delete(i); this.retx.add(i); } }
}
class InTransfer {
  constructor(eng, tid, total, metaLen, flags) {
    this.lay = new Layout(total, metaLen); this.tid = tid; this.flags = flags; this.n = this.lay.nseg;
    this.upto = 0; this.got = new Set(); this.count = 0; this.cbuf = new Map(); this.cdone = new Uint8Array(this.lay.nchunks); this.ndone = 0;
    this.meta = null; this.state = ST_RUN; this.grund = ""; this.mem = null; this.eng = eng; this.resumed = 0;
    const limit = flags & F_FILE ? MAX_LINK_MEM : MAX_LINK_TEXT;
    if (this.lay.content > limit) { this.fail(flags & F_FILE ? "zu groß ohne Empfangsordner" : "zu groß für eine Nachricht"); return; }
    let belegt = this.lay.content; for (const t of (eng && eng.inc ? eng.inc.values() : [])) belegt += t.mem ? t.mem.length : 0;
    if (belegt > MAX_LINK_MEM) { this.fail("gerade kommt zu viel auf einmal an"); return; }      // die Grenze gilt für alle zusammen
    this.mem = new Uint8Array(this.lay.content);
  }
  fail(g) { this.state = ST_REJ; this.grund = g; this.cleanup(); }
  cleanup(keep = false) {
    this.cbuf = new Map();
    if (!keep || this.state !== ST_RUN || !this.meta || !fidOk(this.meta.fid) || !this.mem || !this.eng) return;
    let k = 1; while (k < this.lay.nchunks && this.cdone[k]) k++;
    if (k <= 1) return;
    const P = this.eng.parked || (this.eng.parked = new Map());
    P.set(this.meta.fid, { total: this.lay.total, metaLen: this.lay.metaLen, k, mem: this.mem });
    let sum = 0; for (const v of P.values()) sum += v.mem.length;
    while (sum > MAX_PARKED && P.size > 1) { const [f, v] = P.entries().next().value; P.delete(f); sum -= v.mem.length; }
  }
  _tryResume() {
    const P = this.eng && this.eng.parked, fid = this.meta && this.meta.fid;
    if (!P || !fidOk(fid) || !P.has(fid)) return;
    const r = P.get(fid); if (r.total !== this.lay.total || r.metaLen !== this.lay.metaLen) return;
    P.delete(fid);
    this.mem = r.mem;
    for (let ch = 1; ch < r.k; ch++) { if (!this.cdone[ch]) { this.cdone[ch] = 1; this.ndone++; } this.cbuf.delete(ch); }
    const s0 = r.k < this.lay.nchunks ? Math.floor(this.lay.chunkSpan(r.k)[0] / SEG) : this.lay.nseg;
    if (s0 > this.upto) {
      let below = 0; for (const i of this.got) if (i < s0) below++;
      this.count += s0 - this.upto - below; this.got = new Set([...this.got].filter(i => i >= s0)); this.upto = s0;
      while (this.got.has(this.upto)) { this.got.delete(this.upto); this.upto++; }
    }
    this.resumed = (r.k - 1) * this.lay.ch;
  }
  get complete() { return this.state === ST_RUN && this.ndone === this.lay.nchunks; }
  report() {
    let runs = toRuns(this.got);
    if (runs.length > MAX_ACK_RUNS) { runs = runs.slice(0, MAX_ACK_RUNS); const l = runs[runs.length - 1]; return [this.upto, runs, l[0] + l[1]]; }
    return [this.upto, runs, this.n];
  }
  add(runs, payload, sess, linkId, peerInit) {
    let pos = 0; const touched = new Set(), lay = this.lay;
    for (const [s, c] of runs) for (let i = s; i < s + c; i++) {
      const [a, b] = lay.segSpan(i), part = payload.subarray(pos, pos + b - a); pos += b - a;
      if (this.state !== ST_RUN || i < this.upto || this.got.has(i) || i >= this.upto + SPAN) continue;
      this.got.add(i); this.count++;
      for (let ch = lay.chunkAt(a); ch <= lay.chunkAt(b - 1); ch++) {
        if (this.cdone[ch]) continue;
        const [ca, cb] = lay.chunkSpan(ch);
        let buf = this.cbuf.get(ch); if (!buf) { buf = new Uint8Array(cb - ca); this.cbuf.set(ch, buf); }
        const oa = Math.max(a, ca), ob = Math.min(b, cb);
        buf.set(part.subarray(oa - a, ob - a), oa - ca);
        touched.add(ch);
      }
    }
    while (this.got.has(this.upto)) { this.got.delete(this.upto); this.upto++; }
    for (const ch of [...touched].sort((x, y) => x - y)) if (this.state === ST_RUN && !this.cdone[ch] && this._ready(ch)) this._finish(ch, sess, linkId, peerInit);
  }
  _ready(ch) { const [ca, cb] = this.lay.chunkSpan(ch); for (let j = Math.floor(ca / SEG); j <= Math.floor((cb - 1) / SEG); j++) if (!(j < this.upto || this.got.has(j))) return false; return true; }
  _finish(ch, sess, linkId, peerInit) {
    const ct = this.cbuf.get(ch); this.cbuf.delete(ch);
    let plain;
    try { plain = sess.open(ct, chunkAad(linkId, this.tid, ch, this.lay, peerInit), chunkNonce(this.tid, ch, peerInit)); }
    catch { this.fail("Block ließ sich nicht entschlüsseln (beschädigt oder manipuliert)"); return; }
    try {
      if (ch === 0) { this.meta = this._checkMeta(plain); this._tryResume(); }
      else this.mem.set(plain, (ch - 1) * this.lay.ch);
    } catch (e) { this.fail(e.message); return; }
    this.cdone[ch] = 1; this.ndone++;
  }
  _checkMeta(plain) {
    let m; try { m = JSON.parse(TD.decode(plain)); } catch { throw new Error("Metadaten unlesbar"); }
    let ok = m && typeof m === "object" && ["text", "datei"].includes(m.art) && typeof (m.name ?? "") === "string" && typeof (m.typ ?? "") === "string" && typeof (m.zlib ?? false) === "boolean";
    let size = -1; if (ok) { try { size = intv(m.groesse, 0, MAX_LINK_BYTES); } catch { ok = false; } }
    if (!ok) throw new Error("Metadaten unvollständig");
    if ((m.art === "datei") !== !!(this.flags & F_FILE) || !!m.zlib !== !!(this.flags & F_COMP)) throw new Error("Metadaten passen nicht zum Datenstrom");
    if (!m.zlib && size !== this.lay.content) throw new Error("Größe passt nicht");
    if (m.zlib && size > MAX_LINK_MEM) throw new Error("entpackt zu groß");
    if (m.art === "text" && size > MAX_LINK_TEXT) throw new Error("Nachricht zu groß");
    return m;
  }
}

// ---------- Verbindung ----------
export class LinkEngine extends LiveEngine {
  constructor(fs, keys, { leadS = 0.5, levelDb = 0, guardS = 1.0, batchS = 16, maxTxS = 0, frameS = 4.5, accept = true, kex = false, duplex = false,
    stufen = "frei", txFix = "auto", rxFix = "auto", txCr = "auto", rxCr = "auto" } = {}) {
    super(fs, leadS, levelDb, guardS);
    this.keys = keys; this.accept = accept; this.batchS = batchS; this.maxTxS = maxTxS; this.frameS = frameS;
    this.txFix = this.rxFix = null; this.txCr = this.rxCr = null;
    this.state = "frei"; this.duplex = false;
    this.setOptions({ kex, duplex, stufen, txFix, rxFix, txCr, rxCr });
    this.state = "frei"; this.seq = 0; this.nextTid = 1; this.connectTries = 0; this.tConnect = null; this.txEnd = 0;
    this.jitter = Math.random() * 0.4; this.later = []; this.warnedOld = false;
    this.forceKex = false;            // (3.9.7, E2) „psk“ passte nicht: nächster Ruf gleich mit Schlüsseltausch
    this._resetLink();
  }
  _resetLink() {
    Object.assign(this, { linkId: null, sess: null, sessPre: null, nonceA: null, nonceB: null, initiator: false, modus: null, modeKex: false, kemUsed: false, kemLvl: 768,
      duplex: false, sessStufen: this.stufen, xPriv: null, xpubSelf: null, xpubPeer: null, dh: null, cpPriv: null, cpSelf: null, kemSk: null, ekSelf: new Uint8Array(0), ekPeer: new Uint8Array(0),
      confirmCt: new Uint8Array(0), na: null, nb: null, commit: null, sas: null, bund: null, connectSigned: null, th1: null, peerKennung: null,
      confirmBody: null, confirmPending: false, tConfirm: null, confirmTries: 0, txMode: { ...ROBUST }, peerMode: null, out: [], inc: new Map(),
      doneIn: new Map(), aborted: [], oweAck: false, expectEnd: 0, lastRx: 0, waiting: false, tWait: null, retries: 0, batchOut: 0, ackedBatch: 0,
      batchEnds: new Map(), peerBatch: 0, peerBatchEnds: new Map(), meas: {}, hist: {}, peerSlopes: null, margin: MARGIN_MIN, rxOk: 0, rxFail: 0,
      handshake: null, lastSnr: null, testReq: false, peerTest: false, ctrlRobust: 0, okTurns: 0, lastDataBatch: 0, testSent: false, dxSaid: false });
  }
  setOptions({ kex, duplex, stufen, txFix, rxFix, txCr, rxCr } = {}) {
    if (kex != null) this.kex = !!kex;
    if (duplex != null) {
      const nw = !!duplex, changed = nw !== this.wantDuplex; this.wantDuplex = nw;
      if (changed && this.state === "verbunden") { if (!nw && this.duplex) this._setDuplex(false, "Vollduplex aus – ab jetzt wieder abwechselnd."); this.oweAck = true; }
    }
    if (stufen != null) this.stufen = stufen in FUNK_LEITERN ? stufen : "frei";
    if (txCr != null) this.txCr = parseCr(txCr);
    if (rxCr != null) { const n = parseCr(rxCr); if (n !== this.rxCr) { this.rxCr = n; if (this.state === "verbunden") this.oweAck = true; } }
    if (txFix != null) {
      this.txFix = parseFix(txFix);
      if (this.txFix && this.txMode) {
        const old = { ...this.txMode }, [p, b, ri] = this.txFix;
        this.txMode = { ...this.txMode, pid: p, b, ri };
        if ((old.pid !== p || old.b !== b || old.ri !== ri) && this.state === "verbunden")
          this.events.push(["link_tempo", { senden: { ...this.txMode }, kbps: modeKbps(this.txMode), vorher: old, stufe: stufeNr(this.txMode, this.sessStufen), hand: true }]);
      }
    }
    if (rxFix != null) { const n = parseFix(rxFix); if (JSON.stringify(n) !== JSON.stringify(this.rxFix)) { this.rxFix = n; if (this.state === "verbunden") this.oweAck = true; } }
  }
  _setDuplex(on, text) { this.duplex = on; this.waiting = false; this.retries = 0; this.ackedBatch = this.batchOut; for (const tr of this.out) tr.lost(); this._say("verbunden", text); }
  requestTest() { if (this.state !== "verbunden") return false; this.testReq = true; this._say("verbunden", "Qualitätstest angefordert – meine Proben gehen mit der nächsten Sendung hinaus, die Gegenstelle antwortet mit ihren."); return true; }
  _ctrlMode() { return CTRL_MODES[Math.max(0, Math.min(CTRL_MODES.length - 1, this.ctrlRobust))]; }
  _testProbes() { return funkProfile(this.sessStufen).map(p => PROFILE_PROBE[p]); }
  setKeys(k) { this.keys = k; }
  _seq() { return ++this.seq; }
  _flags() { return this.initiator ? FL_INIT : 0; }
  _say(zustand, text) { this.events.push(["link", { zustand, text }]); }
  _setState(st, text) {
    this.state = st; this._say(st, text);
    if (st === "verbunden" && this.resend && this.resend.length) {               // (49) Abgebrochenes automatisch weitersenden
      const todo = this.resend; this.resend = [];
      for (const [name, typ, data, comp] of todo) { try { this._queue("datei", name, typ, data, comp); this._say(st, `Setze „${name}“ fort …`); } catch {} }
    }
  }
  send(signal, what) { const t = this.now(); this.txEnd = Math.max(t, this.txEnd) + signal.length / this.fs + 0.3; super.send(signal, what); }
  get connected() { return this.state === "verbunden"; }
  get duplexActive() { return this.state === "verbunden" && this.duplex; }
  _allowed() { return funkErlaubt(this.sessStufen); }
  status() {
    return { zustand: this.state, senden: { ...this.txMode }, kbps: modeKbps(this.txMode), empfangen: this.peerMode ? { ...this.peerMode } : null, reserve: this.margin,
      gegenstelle: this.peerKennung ? fingerprintText(this.peerKennung) : "", snr_db: this.lastSnr, modus: this.modus, duplex: this.duplex, stufen: this.sessStufen,
      sas: this.sas, pq: this.kemUsed, stufe: stufeNr(this.txMode, this.sessStufen), hand_senden: this.txFix != null, hand_empfangen: this.rxFix != null,
      test: this.testReq, steuer: this.ctrlRobust, laufend: this.out.map(t => ({ tid: t.tid, name: t.name, art: t.art })) };
  }
  // ----- Befehle -----
  connect() {
    if (["verbunden", "verbindet", "antwortet"].includes(this.state)) return;
    this.later = this.later.filter(x => !x[2].includes("trennen"));
    this._resetLink();
    this.linkId = randomBytes(4); this.nonceA = randomBytes(16); this.initiator = true;
    [this.xPriv, this.xpubSelf] = x25519New();
    [this.cpPriv, this.cpSelf] = cpaceNew(this.keys.cpaceGenerator(cat(this.linkId, this.nonceA)));
    this.connectTries++;
    const tids = probeTids(this.stufen);
    const meta = { v: TROPFEN_VERSION, p: LINK_VERSION, probe: tids, kex: this.kex, kem: HAS_KEM, kem1024: HAS_KEM, duplex: this.wantDuplex, stufen: this.stufen, pub: !!this.keys.public, schichten: SCHICHTEN, pake: PAKE };
    if (this.forceKex && this.kex) meta.modus = "kex";
    const body = cat(this.nonceA, this.cpSelf, this.xpubSelf, js(meta));     // (3.9.7, E2) ohne Kennung, ohne Prüfwert
    const probe = ofdmTestTx(this.fs, 0, null, tids, this.levelDb);
    const pkt = pack(K_CONNECT, FL_INIT, this.linkId, this._seq(), body, probe.length / this.fs, null);
    this.connectSigned = pkt.slice(0, pkt.length - TAG_LEN);
    const sig = concatF([this._frames([pkt], ROBUST, this.leadS), probe]);
    this.send(sig, "Verbindungsruf + Probe");
    this._setState("ruft", `Rufe die Gegenstelle (Versuch ${this.connectTries}) …`);
    this.tConnect = this.now() + sig.length / this.fs + 18 + Math.random() * 2;
  }
  disconnect() {
    const bye = this.sess && ["verbunden", "verbindet", "antwortet"].includes(this.state);
    if (bye) {
      const pkt = pack(K_BYE, this._flags(), this.linkId, this._seq(), new Uint8Array(0), 0, d => this.sess.tag(d));
      const sig = this._frames([pkt], this._ctrlMode(), this.leadS);
      const t = this.now(); let t0 = Math.max(this.expectEnd, this.lastRx) + this.guardS;
      if (this.duplexActive || (!this.channelBusy() && t >= t0)) { this.send(sig, "Verbindung trennen"); t0 = t; }
      else this.later.push([Math.max(t, t0), sig, "Verbindung trennen"]);
      this.later.push([Math.max(t, t0) + 3 + Math.random() * 1.5, sig, "Verbindung trennen (Wiederholung)"]);
    }
    this._drop("Verbindung getrennt.");
    return !!bye;
  }
  _cleanupTransfers(keep = true) {
    this.resend = this.resend || [];
    if (keep) for (const tr of this.out) if (!tr.done && tr.art === "datei") this.resend.push([tr.name, tr.typ, tr.comp ? entpacken(tr.data, MAX_LINK_MEM) : tr.data, tr.comp]);
    this.resend = this.resend.slice(-16);
    for (const tr of this.inc.values()) tr.cleanup(keep);
  }
  _drop(text) {
    const lost = this.out.filter(t => !t.done), lostIn = [...this.inc.values()].filter(t => t.state === ST_RUN);
    this._cleanupTransfers();
    this.out = []; this.inc = new Map(); this.oweAck = this.waiting = false; this.handshake = null;
    if (lost.length) text += " " + (lost.length === 1 ? "Eine Sendung ist noch nicht angekommen – nach dem Wiederverbinden geht sie von selbst weiter."
      : `${lost.length} Sendungen sind noch nicht angekommen – nach dem Wiederverbinden gehen sie von selbst weiter.`);
    if (lostIn.length) text += " " + (lostIn.length === 1 ? "Eine Datei der Gegenstelle ist noch unvollständig – beim nächsten Mal geht es dort weiter."
      : `${lostIn.length} Dateien der Gegenstelle sind noch unvollständig – beim nächsten Mal geht es dort weiter.`);
    this._setState("getrennt", text);
    this.sess = this.sessPre = null; this.linkId = null; this.connectTries = 0; this.confirmPending = false; this.forceKex = false;
  }
  sendText(text) { return this._queue("text", "", "", utf8(text), true); }
  sendFile(name, data, typ = "", compress = false) { return this._queue("datei", name, typ, data, compress); }
  cancel(tid) {
    const tr = this.out.find(t => t.tid === tid); if (!tr) return false;
    this.out = this.out.filter(t => t !== tr); this.aborted.push(tid); if (this.aborted.length > 8) this.aborted.shift(); this.oweAck = true;
    this.events.push(["link_abgebrochen", { tid, name: tr.name, art: tr.art, von: "ich" }]); return true;
  }
  _queue(art, name, typ, data, compress) {
    if (this.state !== "verbunden" || !this.sess) throw new Error("Nicht verbunden – erst „Verbinden“.");
    const size = data.length;
    if (art === "text" && size > MAX_LINK_TEXT) throw new Error("Nachricht zu groß – als Datei senden.");
    if (art === "datei" && size > MAX_LINK_MEM) throw new Error("Datei zu groß für das Plugin (Grenze 64 MiB).");
    let comp = false;
    if (compress && size <= MAX_LINK_MEM / 4) { const packed = pako.deflate(data, { level: 6 }); if (packed.length < size - 16) { data = packed; comp = true; } }
    const nm = String(name).replace(/\\/g, "/").split("/").pop().slice(0, 200);
    const mo = { art, name: nm, groesse: size, typ: String(typ).slice(0, 120), zlib: comp };
    if (art === "datei" && !comp) mo.fid = fileFid(nm, size, data);               // (49) zum Fortsetzen beim Empfänger
    const meta = utf8(JSON.stringify(mo));
    if (meta.length > MAX_META) throw new Error("Dateiname zu lang.");
    const tid = this.nextTid++;
    this.out.push(new OutTransfer(tid, art, nm, typ, size, meta, this.sess, this.linkId, this.initiator, data, comp));
    return tid;
  }
  // ----- Signale -----
  _frames(pkts, mode, leadS) { return ofdmTxFrames(pkts.map(p => [p, PTYPE_LINK]), mode.pid, mode.b, mode.ri, this.fs, leadS, this._level(mode), null, mode.spitze || "leistung"); }
  _level(mode) { return Math.max(-40, Math.min(0, this.levelDb + (mode.level_db || 0))); }
  _cap(m) {
    const [n, d] = OFDM_RATES[m.ri], k = Math.floor(LDPC_N * n / d);
    const perCw = ofdmFrameSeconds(m.pid, m.b, m.ri, Math.floor(k * 3 / 8)) - ofdmFrameSeconds(m.pid, m.b, m.ri, Math.floor(k * 2 / 8));
    const ncw = Math.max(1, Math.round(Math.max(this.frameS - 0.25, 0.5) / Math.max(perCw, 1e-3)));
    return Math.floor(ncw * k / 8) - 4 - HEAD - TAG_LEN - DATA_HEAD - 6 * RUNS_PER_FRAME;
  }
  _budget(fixedS) { let b = this.batchS * (this.duplex ? 0.75 : 1); if (this.maxTxS) b = Math.min(b, this.maxTxS - this.leadS - fixedS - 0.5); return Math.max(1, b); }
  // ----- Empfang -----
  _inLink() { return this.linkId != null && ["verbunden", "antwortet", "verbindet"].includes(this.state); }
  _handle(it) {
    const hdr = it.hdr || {};
    if ("error" in it && hdr.ptype === PTYPE_LINK) {
      if (this._inLink()) { this.rxFail++; this._peerActivity(it.t_end, 0, true); this.events.push(["link_rahmen", { ok: false, fehler: it.error }]); }
      return;
    }
    if ("test" in it && this._inLink()) {
      for (const [k, m] of Object.entries(it.test.frames)) {
        const tidx = +k; if (tidx < 0 || tidx >= TEST_PLAN.length) continue;
        this.meas[tidx] = [this.now(), m];
        (this.hist[tidx] = this.hist[tidx] || []).push(Math.min(m.snr_db, 35)); this.hist[tidx] = this.hist[tidx].slice(-3);
      }
      this._peerActivity(it.t_end, 0, true); return;
    }
    if (!("error" in it) && !("test" in it) && it.ptype === PTYPE_LINK) { this._onLink(it); return; }
    super._handle(it);
  }
  _peerActivity(tEnd, restS, data) { this.lastRx = Math.max(this.lastRx, tEnd); this.expectEnd = Math.max(this.expectEnd, tEnd + restS); if (data && this.state === "verbunden") this.oweAck = true; }
  _onLink(it) {
    const p = it.payload;
    if (p[0] === 0x54 && p[1] === 0x4C && p[2] === 1) {
      if (!this.warnedOld) { this.warnedOld = true; this.events.push(["fehler", { error: "Rahmen einer Direktverbindung von Tropfen 3.5 empfangen – beide Seiten brauchen Tropfen 3.6." }]); }
      return;
    }
    let pk; try { pk = unpack(p); } catch { return; }
    const k = pk.kind;
    if (k === K_CONNECT) { this._onConnect(pk, it); return; }
    if (!this.linkId || hex(pk.link_id) !== hex(this.linkId)) return;
    if (pk.init === this.initiator) return;
    if (it.snr_db != null && Number.isFinite(+it.snr_db)) this.lastSnr = +it.snr_db;
    if (k === K_REJECT) { if (this.state === "ruft" || (this.state === "antwortet" && !this.initiator)) this._onReject(pk); return; }
    if (k === K_ACCEPT) { this._onAccept(pk, it); return; }
    if (k === K_CONFIRM && !this.sess && this.sessPre) { if (!this._finalFromConfirm(pk)) return; }
    if (!this.sess) return;
    if (!this.sess.check(pk.signed, pk.tag)) { this.events.push(["fehler", { error: "Direktverbindung: Rahmen mit falscher Prüfsumme ignoriert." }]); return; }
    if (this.initiator && this.confirmPending && (k === K_DATA || k === K_ACK)) this.confirmPending = false;
    if (k === K_CONFIRM) { this._peerActivity(it.t_end, pk.rest_s, false); this._onConfirm(pk); }
    else if (k === K_DATA) {
      this.peerMode = { pid: it.pid, b: it.b, ri: it.ri, spitze: "leistung", level_db: 0 };
      if (this.state === "antwortet") { if (this.modeKex) return; this._setState("verbunden", this._connectedText()); }
      this._onData(pk, it);
    } else if (k === K_ACK) { this._peerActivity(it.t_end, pk.rest_s, false); this._onAck(safeJs(pk.body)); }
    else if (k === K_BYE) { if (["verbunden", "verbindet", "antwortet"].includes(this.state)) this._drop("Die Gegenstelle hat die Verbindung getrennt."); }
  }
  _connectedText() {
    if (this.modeKex) return `Verbunden – Schlüssel getauscht (${this.kemUsed ? `X25519 + ML-KEM-${this.kemLvl || 768}` : "X25519, ohne Post-Quanten-Schutz"}). Vergleichscode folgt – vorlesen und vergleichen!`;
    let txt = `Verbunden – gleicher Schlüsselbund (${this.keys.name || this.keys.fingerprint})`;
    if (this.keys.public) txt += " – Achtung, Standard-Schlüssel: jeder mit Tropfen kann sich verbinden";
    return txt + `. Ich sende mit ${modeText(this.txMode)}.`;
  }
  _onReject(pk) {
    // Aufbau seit 3.0: 8 Byte (früher die Kennung, seit 3.9.7 Nullen – E2) + JSON
    const info = safeJs(pk.body.slice(8)), grund = info.grund;
    if (info.pake !== PAKE) { this._drop("Abgelehnt: die Gegenstelle hat eine ältere Tropfen-Version – dort bitte Tropfen aktualisieren."); return; }
    if (grund === "veraltet") { this._drop("Abgelehnt: die Gegenstelle braucht eine neuere Verschlüsselung (S1 → S2 → S3) – bitte Tropfen aktualisieren."); return; }
    let hint = { "kex-aus": " Dort ist „Schlüssel beim Verbinden tauschen“ aus.", "kex-gegenseite-aus": " Hier ist „Schlüssel beim Verbinden tauschen“ aus." }[grund] || "";
    if (!hint && !this.kex) hint = " Hier ist „Schlüssel beim Verbinden tauschen“ aus.";
    this._drop(this._mismatchText(hint));
  }
  _mismatchText(hint) {
    return `Abgelehnt: die Gegenstelle hat einen ANDEREN Schlüsselbund.${hint} Entweder beide denselben Schlüsselbund laden (Fingerabdruck vergleichen – meiner: ${this.keys.fingerprint}) oder auf beiden Seiten den Schlüsseltausch erlauben.`;
  }
  /** Ablehnung senden, sobald die Gegenseite fertig ist (nach ihrer Probe) – ohne Kennung (E2) */
  _rejectLater(pk, it, grund, what) {
    const fl = this.initiator && pk.kind === K_ACCEPT ? FL_INIT : 0;
    const sig = this._frames([pack(K_REJECT, fl, pk.link_id, this._seq(), cat(new Uint8Array(8), js({ grund, pake: PAKE })), 0, null)], ROBUST, this.leadS);
    this.later.push([it.t_end + pk.rest_s + this.guardS, sig, what]);
  }
  _onConnect(pk, it) {
    const body = pk.body;
    if (!this.accept || body.length < 56 || !pk.init) return;
    if (this.state === "ruft" && hex(pk.link_id) >= hex(this.linkId || new Uint8Array(4).fill(255))) return;
    if (["verbunden", "verbindet", "antwortet"].includes(this.state) && this.linkId && hex(pk.link_id) === hex(this.linkId)) return;
    const nonceA = body.slice(0, 16), ya = body.slice(16, 48), xpubA = body.slice(48, 80), meta = body.length >= 80 ? safeJs(body.slice(80)) : {};
    if (meta.schichten !== SCHICHTEN || meta.pake !== PAKE) {      // alte Version: ablehnen, beide sagen warum
      this._rejectLater(pk, it, "veraltet", "Verbindung abgelehnt (alte Version)");
      this._say(this.state, "Verbindungsruf von einer alten Tropfen-Version abgelehnt – die Gegenstelle muss Tropfen aktualisieren (3.9.7: S1 → S2 → S3 und Schlüsselbund-Prüfung ohne Rate-Möglichkeit).");
      return;
    }
    const peerKex = meta.kex === true, peerPub = meta.pub === true, willKex = meta.modus === "kex";
    let modus;
    if (this.kex && peerKex && (willKex || this.keys.public || peerPub)) modus = "kex";       // (öffentlicher Schlüsselbund: lieber tauschen)
    else if (!willKex && !!this.keys.public === peerPub) modus = "psk";                      // vorläufig – A prüft an der Annahme (CPace)
    else {
      const grund = peerKex ? "kex-aus" : this.kex ? "kex-gegenseite-aus" : "anderer";
      this._rejectLater(pk, it, grund, "Verbindung abgelehnt (anderer Schlüsselbund)");
      this._say(this.state, peerKex && !this.kex
        ? `Verbindungsversuch mit einem ANDEREN Schlüsselbund abgelehnt (mein Fingerabdruck ${this.keys.fingerprint}). Hier ist „Schlüssel beim Verbinden tauschen“ aus.`
        : `Verbindungsversuch mit einem ANDEREN Schlüsselbund abgelehnt (mein Fingerabdruck ${this.keys.fingerprint}).`);
      return;
    }
    let xPriv, xpubB, dh;
    try {
      if (modus === "psk") { [xPriv, xpubB] = cpaceNew(this.keys.cpaceGenerator(cat(pk.link_id, nonceA))); dh = x25519Shared(xPriv, ya); }
      else { [xPriv, xpubB] = x25519New(); dh = x25519Shared(xPriv, xpubA); }
    } catch { return; }
    if (["verbunden", "verbindet", "antwortet"].includes(this.state)) this._cleanupTransfers();
    this.later = this.later.filter(x => !x[2].includes("trennen"));
    this._resetLink();
    Object.assign(this, { linkId: pk.link_id, initiator: false, modus, nonceA, nonceB: randomBytes(16), xPriv, xpubSelf: xpubB, xpubPeer: modus === "psk" ? ya : xpubA, dh,
      connectSigned: pk.signed, peerKennung: modus === "psk" ? this.keys.fp : null });
    this.sessStufen = meta.stufen in FUNK_LEITERN ? meta.stufen : "frei";
    this.duplex = meta.duplex === true && this.wantDuplex;
    if (modus === "kex") {
      this.modeKex = true;
      // (3.9.2) ML-KEM-1024 (NIST-Stufe 5), wenn die rufende Seite es kann – sonst ML-KEM-768 wie bisher
      if (meta.kem === true && HAS_KEM) { this.kemLvl = meta.kem1024 === true ? 1024 : 768; [this.kemSk, this.ekSelf] = kemNew(this.kemLvl); }
      this.nb = randomBytes(16);
      this.commit = commitHash(this.nb, this.xpubSelf, this.ekSelf);
    }
    const tids = (Array.isArray(meta.probe) ? meta.probe : []).filter(t => isInt(t) && t >= 0 && t < TEST_PLAN.length).slice(0, TEST_PLAN.length);
    this.handshake = { art: "annahme", tids: new Set(tids), t_end: it.t_end, deadline: it.t_end + probeSeconds(tids) + 3 };
    this._setState("antwortet", modus === "psk" ? "Verbindungsruf erkannt – messe die Strecke, der Schlüsselbund wird dabei geprüft …" : "Verbindungsruf erkannt – Schlüsseltausch, messe die Strecke …");
  }
  _sendAccept(t) {
    const rep = this._report(true), tids = probeTids(this.sessStufen);
    const meta = { bericht: rep, probe: tids, modus: this.modus, duplex: this.duplex, stufen: this.sessStufen, kem: this.ekSelf.length > 0, schichten: SCHICHTEN, pake: PAKE };
    if (this.modeKex) meta.commit = hex(this.commit);
    const body = cat(this.nonceB, this.xpubSelf, withMeta(meta), this.ekSelf);          // (3.9.7, E2) ohne Kennung
    const probe = ofdmTestTx(this.fs, 0, null, tids, this.levelDb);
    const full = pack(K_ACCEPT, 0, this.linkId, this._seq(), body, probe.length / this.fs, null), signed = full.slice(0, full.length - TAG_LEN);
    this.th1 = transcript(this.connectSigned, signed);
    const k1 = new LinkSession(sessionOkm(cat(this.modus === "psk" ? this.keys.root : new Uint8Array(0), this.dh), this.th1), false);
    if (this.modeKex && this.ekSelf.length) this.sessPre = k1; else this.sess = k1;
    const sig = concatF([this._frames([cat(signed, k1.tag(signed))], ROBUST, this.leadS), probe]);
    this.send(sig, "Verbindung annehmen + Probe");
    this.tWait = t + sig.length / this.fs + 40;
    this._say("antwortet", "Angenommen – warte auf die Bestätigung …");
  }
  _onAccept(pk, it) {
    const body = pk.body;
    if (this.state !== "ruft" || body.length < 50) return;
    const nonceB = body.slice(0, 16), yB = body.slice(16, 48);
    let meta = null, ekB = new Uint8Array(0), dh;
    try { [meta, ekB] = splitMeta(body, 48); } catch { meta = null; }
    if (!meta || meta.pake !== PAKE) {                              // alte Annahme (mit Kennung, ohne CPace)?
      let alt; try { [alt] = splitMeta(body, 56); } catch { return; }
      if (["psk", "kex"].includes(alt.modus)) this._drop("Die Gegenstelle hat eine alte Tropfen-Version – dort bitte aktualisieren. Tropfen 3.9.7 verbindet nur mit S1 → S2 → S3 und prüft den Schlüsselbund ohne Rate-Möglichkeit.");
      return;
    }
    const modus = meta.modus;
    if (!["psk", "kex"].includes(modus) || (modus === "kex" && !this.kex)) return;
    if (modus === "psk" && this.forceKex && this.kex) return;      // (veraltete Antwort auf den ersten Ruf)
    if (meta.schichten !== SCHICHTEN) { this._drop("Die Gegenstelle hat eine alte Tropfen-Version (ohne das echte S1) – dort bitte aktualisieren. Tropfen verbindet nur mit S1 → S2 → S3."); return; }
    if (ekB.length && (!kemLevel(ekB.length) || !HAS_KEM)) return;
    try { dh = x25519Shared(modus === "psk" ? this.cpPriv : this.xPriv, yB); } catch { return; }
    const th1 = transcript(this.connectSigned, pk.signed);
    const k1 = new LinkSession(sessionOkm(cat(modus === "psk" ? this.keys.root : new Uint8Array(0), dh), th1), true);
    if (!k1.check(pk.signed, pk.tag)) { if (modus === "psk") this._pskMismatch(pk, it); return; }   // CPace: anderes G -> anderes K
    if (ekB.length) this.kemLvl = kemLevel(ekB.length);
    let sess = k1, ct = new Uint8Array(0);
    if (modus === "kex") {
      let commit; try { commit = unhex(String(meta.commit ?? "")); if (!/^([0-9a-fA-F]{2})*$/.test(String(meta.commit ?? ""))) throw 0; } catch { return; }
      if (commit.length !== COMMIT_LEN) return;
      if (ekB.length) {
        let ss; try { [ss, ct] = kemEncaps(ekB); } catch { return; }
        sess = new LinkSession(sessionOkm(cat(k1.root, ss), transcript(th1, ct)), true);
      }
      this.modeKex = true; this.kemUsed = ekB.length > 0; this.commit = commit; this.na = randomBytes(16);
    }
    Object.assign(this, { sess, nonceB, peerKennung: modus === "psk" ? this.keys.fp : null, modus, xpubPeer: yB, ekPeer: ekB, confirmCt: ct });
    this.duplex = meta.duplex === true && this.wantDuplex;
    this.sessStufen = this.stufen;
    this._adopt(meta.bericht);
    const tids = (Array.isArray(meta.probe) ? meta.probe : []).filter(t => isInt(t) && t >= 0 && t < TEST_PLAN.length);
    this.meas = {}; this.hist = {};
    this.handshake = { art: "bestaetigung", tids: new Set(tids), t_end: it.t_end, deadline: it.t_end + probeSeconds(tids) + 3 };
    this._setState("verbindet", "Gegenstelle hat angenommen – " + (modus === "kex" ? "Schlüsseltausch, " : "") + "messe die Rückrichtung …");
  }
  /** Die Annahme passt nicht zu meinem Schlüsselbund (ANDERER – oder gefälscht: auch dann nie verbinden). Mit erlaubtem
      Tausch gleich noch einmal rufen (jetzt „kex“ mit Vergleichscode), sonst ablehnen – beide Seiten sagen warum. */
  _pskMismatch(pk, it) {
    if (this.kex) {
      this.forceKex = true; this.connectTries = 0;
      this.tConnect = it.t_end + pk.rest_s + this.guardS;            // erst nach ihrer Probe
      this._say("ruft", "Die Gegenstelle hat einen ANDEREN Schlüsselbund – rufe noch einmal, jetzt mit Schlüsseltausch …");
      return;
    }
    this._rejectLater(pk, it, "kex-aus", "Verbindung abgelehnt (anderer Schlüsselbund)");
    this._drop(this._mismatchText(" Hier ist „Schlüssel beim Verbinden tauschen“ aus."));
  }
  _finalFromConfirm(pk) {
    let ct, ss;
    try { [, ct] = splitMeta(pk.body, 0); ss = kemDecaps(this.kemSk, ct); } catch { return false; }
    const sess = new LinkSession(sessionOkm(cat(this.sessPre.root, ss), transcript(this.th1, ct)), false);
    if (!sess.check(pk.signed, pk.tag)) return false;
    this.sess = sess; this.kemUsed = true; return true;
  }
  _onConfirm(pk) {
    if (this.state === "verbunden") { this.oweAck = true; return; }
    if (this.state !== "antwortet") return;
    let meta; try { [meta] = splitMeta(pk.body, 0); } catch { return; }
    if (this.modeKex) {
      const s = String(meta.na ?? ""), na = /^[0-9a-fA-F]{32}$/.test(s) ? unhex(s) : new Uint8Array(0);
      if (na.length !== 16) { this._drop("Schlüsseltausch: die Bestätigung ist unvollständig."); return; }
      this.na = na;
    }
    this._adopt(meta.bericht);
    this._setState("verbunden", this._connectedText());
    this.oweAck = true;
    if (this.modeKex) this._makeSas();
  }
  _makeSas() {
    this.sas = sasCode(this.sess.root, this.na, this.nb);
    this.bund = exchangedBundle(this.sess.root, this.na, this.nb);
    this.events.push(["link_sas", { code: this.sas, pq: this.kemUsed, kem: this.kemLvl || 768, bund: this.bund }]);
  }
  _onData(pk, it) {
    let d; try { d = parseData(pk.body); } catch (e) { this.events.push(["fehler", { error: "Direktverbindung: " + e.message }]); return; }
    this.rxOk++;
    this._peerActivity(it.t_end, pk.rest_s, true);
    const b = d.batch;
    if (b > this.lastDataBatch) { this.lastDataBatch = b; this.okTurns++; if (this.okTurns >= 3 && this.ctrlRobust > 0) { this.ctrlRobust--; this.okTurns = 0; } }
    if (b > this.peerBatch) {
      this.peerBatchEnds.set(b, Math.max(this.peerBatchEnds.get(b) || 0, it.t_end + pk.rest_s));
      if (this.peerBatchEnds.size > 64) this.peerBatchEnds.delete(Math.min(...this.peerBatchEnds.keys()));
    }
    if (this.doneIn.has(d.tid)) return;
    let tr = this.inc.get(d.tid);
    if (!tr) {
      if (this.inc.size >= MAX_INCOMING) return;
      try { tr = new InTransfer(this, d.tid, d.total, d.meta_len, d.flags); } catch (e) { this.events.push(["fehler", { error: "Direktverbindung: " + e.message }]); return; }
      this.inc.set(d.tid, tr);
    } else if (tr.lay.total !== d.total || tr.lay.metaLen !== d.meta_len || (tr.flags & ~F_LAST) !== (d.flags & ~F_LAST)) return;
    if (tr.state === ST_RUN) tr.add(d.runs, d.payload, this.sess, this.linkId, !this.initiator);
    if (tr.state === ST_REJ) { this._finishIn(tr, ST_REJ); return; }
    const m = tr.meta || {};
    this.events.push(["link_fortschritt", { richtung: "ein", tid: tr.tid, fertig: tr.count, gesamt: tr.n, datei: !!(d.flags & F_FILE), name: String(m.name || "").slice(0, 200), groesse: tr.lay.content }]);
    if (tr.complete) this._deliver(tr);
  }
  _finishIn(tr, st) {
    this.inc.delete(tr.tid); this.doneIn.set(tr.tid, [st, tr.grund]);
    while (this.doneIn.size > 32) this.doneIn.delete(this.doneIn.keys().next().value);
    if (st === ST_REJ) { const name = (tr.meta || {}).name || (tr.flags & F_FILE ? "Datei" : "Nachricht"); this.events.push(["fehler", { error: `Empfang von „${String(name).slice(0, 80)}“ abgebrochen: ${tr.grund}.` }]); }
  }
  _deliver(tr) {
    const m = tr.meta;
    let content;
    try {
      content = tr.mem;
      if (m.zlib) content = entpacken(content, MAX_LINK_MEM);
      if (content.length !== m.groesse) throw new Error("Größe passt nicht");
    } catch (e) { tr.fail(`nicht gespeichert (${e.message})`); this._finishIn(tr, ST_REJ); return; }
    this._finishIn(tr, ST_DONE);
    if (m.art === "text") { this.events.push(["link_text", { text: TDL.decode(content), tid: tr.tid }]); return; }
    this.events.push(["link_datei", { data: content, name: String(m.name || "datei.bin").slice(0, 200), typ: String(m.typ || "").slice(0, 120), groesse: m.groesse, tid: tr.tid }]);
  }
  _onAck(obj) {
    const batch = obj.batch; let lim = null;
    if (this.duplex) { lim = isInt(batch) && batch >= 0 && batch <= this.batchOut ? batch : 0; if (lim > this.ackedBatch) { this.ackedBatch = lim; this.retries = 0; } }
    const seen = new Set();
    for (const entry of Array.isArray(obj.acks) ? obj.acks.slice(0, 64) : []) {
      let tid, upto, runs, have, st, hi, rr;
      try {
        if (!Array.isArray(entry)) throw 0;
        tid = intv(entry[0], 0, 2 ** 32); upto = intv(entry[1]); runs = entry[2]; have = intv(entry[3]); st = intv(entry[4], 0, 2);
        hi = entry.length > 5 ? intv(entry[5]) : 2 ** 62;
        if (!Array.isArray(runs)) throw 0;
        rr = [];
        for (const r of runs.slice(0, MAX_ACK_RUNS)) { const s = intv(r[0]), c = intv(r[1], 1); if (rr.length && s < rr[rr.length - 1][0] + rr[rr.length - 1][1]) throw 0; rr.push([s, c]); }
      } catch { continue; }
      const tr = this.out.find(t => t.tid === tid); if (!tr) continue;
      seen.add(tid);
      if (st === ST_DONE) tr.done = true;
      else if (st === ST_REJ) {
        const grund = entry.length > 6 ? String(entry[6]).slice(0, 200) : "abgelehnt (ohne Grund)";
        tr.failed = grund; tr.done = true;
        // ganze Sätze (die Oberfläche übersetzt beim Anzeigen; der Grund hat Leerzeichen und wird mitübersetzt)
        this.events.push(["fehler", { error: tr.name ? `Die Gegenstelle hat „${tr.name}“ nicht angenommen: ${grund}.`
                                                     : `Die Gegenstelle hat die Nachricht nicht angenommen: ${grund}.` }]);
      } else tr.onAck(upto, rr, have, hi, lim);
    }
    for (const tr of this.out) {
      if (!seen.has(tr.tid) && !tr.done) tr.lost(lim);
      this.events.push(["link_fortschritt", { richtung: "aus", tid: tr.tid, fertig: tr.done ? tr.n : tr.have, gesamt: tr.n, name: tr.name, art: tr.art, groesse: tr.size }]);
      if (tr.done && tr.failed == null) this.events.push(["link_gesendet", { tid: tr.tid, art: tr.art, name: tr.name, groesse: tr.size }]);
    }
    this.out = this.out.filter(t => !t.done);
    if (!this.duplex) { this.waiting = false; this.retries = 0; }
    const ab = obj.abbruch;
    for (const tid of Array.isArray(ab) ? ab.slice(0, 16) : []) { const tr = isInt(tid) ? this.inc.get(tid) : null; if (tr) { tr.fail("vom Absender abgebrochen"); this._finishIn(tr, ST_REJ); } }
    if (obj.empf != null) {
      this._adopt(obj.empf);
      if (this.testSent) {
        this.testSent = false; const snr = {};
        for (const [k, v] of Object.entries(this.hist)) if (v.length && TEST_PLAN[+k] && TEST_PLAN[+k][1] === 0) snr[TEST_PLAN[+k][0]] = Math.round(v[v.length - 1] * 10) / 10;
        this.events.push(["link_test", { senden: { ...this.txMode }, kbps: modeKbps(this.txMode), stufe: stufeNr(this.txMode, this.sessStufen), empfangen_snr: snr, hand: this.txFix != null }]);
      }
    }
    if (obj.test === true && !this.peerTest) { this.peerTest = true; this.oweAck = true; this._say("verbunden", "Die Gegenstelle hat einen Qualitätstest angefordert – meine Proben gehen mit der Quittung zurück."); }
    const dx = obj.dx;
    if (typeof dx === "boolean") {
      const want = dx && this.wantDuplex;
      if (want !== this.duplex) this._setDuplex(want, want ? "Vollduplex an – beide senden und hören gleichzeitig." : "Vollduplex aus – ab jetzt wieder abwechselnd.");
      else if (this.wantDuplex && !dx && !this.dxSaid) { this.dxSaid = true; this._say("verbunden", "Vollduplex: bei der Gegenstelle ist es aus – es wird weiter abwechselnd gesendet."); }
    }
    const nack = obj.nack;
    if (isInt(nack) && nack > 0) {
      if (nack > this.ctrlRobust && this.ctrlRobust < CTRL_MODES.length - 1) this.ctrlRobust = Math.min(CTRL_MODES.length - 1, Math.max(this.ctrlRobust + 1, Math.min(nack, 2)));
      this.okTurns = 0;
    }
    if (this.modeKex && this.initiator && this.sas == null && "nb" in obj) {
      const s = String(obj.nb), nb = /^[0-9a-fA-F]{32}$/.test(s) ? unhex(s) : new Uint8Array(0);
      if (nb.length !== 16 || hex(commitHash(nb, this.xpubPeer, this.ekPeer)) !== hex(this.commit)) {
        this._drop("Achtung: Schlüsseltausch: die Festlegung der Gegenstelle passt nicht – möglicher Angriff in der Mitte. Verbindung getrennt."); return;
      }
      this.nb = nb; this._makeSas();
    }
  }
  _adopt(e) {
    let m = e && typeof e === "object" ? validMode(e) : null;
    if (!m) return;
    if (this.txFix) { const [p, b, ri] = this.txFix; m = { ...m, pid: p, b, ri }; }
    else if (this.txCr != null) m = withRate(m, this.txCr);
    const level = Math.max(-40, Math.min(0, (this.txMode.level_db || 0) + m.level_db)), old = { ...this.txMode };
    this.txMode = { ...m, level_db: level };
    if (old.pid !== m.pid || old.b !== m.b || old.ri !== m.ri || old.spitze !== m.spitze)
      this.events.push(["link_tempo", { senden: { ...this.txMode }, kbps: modeKbps(this.txMode), vorher: old, stufe: stufeNr(this.txMode, this.sessStufen) }]);
  }
  _fluct() { let f = 0; for (const v of Object.values(this.hist)) if (v.length >= 2) f = Math.max(f, v[v.length - 1] - Math.min(...v) - 0.5); return Math.min(4, Math.max(0, f)); }
  _report(initial) {
    const t = this.now();
    if (initial) {
      if (Object.keys(this.meas).length) {
        const fr = {}; for (const [k, [, m]] of Object.entries(this.meas)) fr[k] = m;
        this.peerSlopes = {}; for (const pid of [0, 1, 2]) this.peerSlopes[pid] = noiseSlope({ frames: fr }, pid);
      }
    } else {
      if (this.rxFail) this.margin = Math.min(MARGIN_MAX, this.margin + 1.5);
      else if (this.rxOk) this.margin = Math.max(MARGIN_MIN, this.margin - 1);
    }
    const ts = Object.values(this.meas).map(x => x[0]), newest = ts.length ? Math.max(...ts) : 0;
    const dropped = Object.values(this.hist).some(v => v.length >= 2 && v[v.length - 1] < v[v.length - 2] - 3);
    const frames = {};
    for (const [k, [t0, m]] of Object.entries(this.meas)) if (t - t0 < 60 && (initial || m.level_db === 0) && (!dropped || t0 >= newest - 5)) frames[k] = m;
    let mode = null;
    if (Object.keys(frames).length) {
      const rec = ofdmRecommend({ frames, clipped: 0, fs: this.fs }, this.margin, this.peerSlopes, this._fluct(), this._allowed());
      const b = rec.best;
      if (b) mode = { pid: b.pid, b: b.b, ri: b.ri, spitze: b.spitze, level_db: b.level_db, kbps: Math.round(b.kbps * 100) / 100, reserve: Math.round(b.reserve * 10) / 10 };
    }
    if (!initial && this.rxFail && this.peerMode) {
      const down = stepDown(this.peerMode, this.rxOk ? 1 : 2, this.sessStufen);
      if (!mode || modeKbps(mode) > modeKbps(down)) mode = { ...down, level_db: 0 };
    }
    if (!mode && initial) mode = { ...ROBUST };
    if (!initial) { const keep = {}; for (const [k, v] of Object.entries(this.meas)) if (TEST_PLAN[+k][1] === 0) keep[k] = v; this.meas = keep; }
    this.rxOk = this.rxFail = 0;
    if (this.rxFix) { const [p, b, ri] = this.rxFix; mode = { pid: p, b, ri, spitze: (mode || {}).spitze || "leistung", level_db: (mode || {}).level_db || 0, hand: true }; }
    else if (this.rxCr != null && mode) mode = withRate(mode, this.rxCr);
    if (mode) mode.margin = Math.round(this.margin * 10) / 10;
    return mode;
  }
  // ----- Wer ist dran? -----
  step() {
    for (const it of this.rx.poll()) this._handle(it);
    const t = this.now();
    this._tick(t);
    if (this.sender) this.sender.tick(t);
    if (this.autoReply) this._responderTick(t);
    const out = this.events; this.events = []; return out;
  }
  _tick(t) {
    const busy = this.channelBusy() && !this.duplexActive;
    if (this.later.length && !busy) {
      const due = this.later.filter(x => x[0] <= t); this.later = this.later.filter(x => x[0] > t);
      for (const [, sig, what] of due) this.send(sig, what);
    }
    if (this.state === "ruft") {
      if (t > (this.tConnect || 0) && !busy) {
        if (this.connectTries >= 3) this._drop("Die Gegenstelle antwortet nicht (dort Live-Funk mit Empfang an? Lautstärke, Kabel, Discord-Einstellungen?).");
        else this.connect();
      }
      return;
    }
    const hs = this.handshake;
    if (hs) {
      const ready = ([...hs.tids].every(k => k in this.meas) && t >= this.lastRx + this.guardS) || t > hs.deadline;
      if (ready && !busy && t >= hs.t_end + this.guardS) {
        this.handshake = null;
        if (hs.art === "annahme") this._sendAccept(t);
        else {
          const rep = this._report(true), cm = { bericht: rep };
          if (this.modeKex) cm.na = hex(this.na);
          this.confirmBody = cat(withMeta(cm), this.confirmCt); this.confirmPending = true; this.confirmTries = 0;
          const keep = {}; for (const [k, v] of Object.entries(this.meas)) if (TEST_PLAN[+k][1] === 0) keep[k] = v; this.meas = keep;
          this._setState("verbunden", this._connectedText());
          this._turn(t, []);
        }
      }
      return;
    }
    if (this.state === "antwortet") {
      if (busy && this.tWait != null) this.tWait = Math.max(this.tWait, t + 3);
      else if (this.tWait != null && t > this.tWait) this._drop("Die Gegenstelle hat die Verbindung nicht bestätigt.");
      return;
    }
    if (this.state !== "verbunden") return;
    if (this.duplex) { this._tickDuplex(t); return; }
    if (busy) {
      if (this.waiting && this.tWait != null) this.tWait = Math.max(this.tWait, t + 3);
      if (this.confirmPending && this.tConfirm != null) this.tConfirm = Math.max(this.tConfirm, t + 3);
      return;
    }
    if (this.oweAck) {
      if (t >= Math.max(this.expectEnd, this.lastRx) + this.guardS) { if (this.waiting) this._requeue(1); this._turn(t, [[K_ACK, null]]); }
      return;
    }
    if (this.waiting) {
      if (this.tWait != null && t > this.tWait + this.jitter * 5 * (this.retries + 1)) {
        this.retries++;
        if (this.retries > 5) { this._drop("Verbindung verloren (keine Quittung mehr)."); return; }
        this._requeue(this.retries === 1 ? 0 : this.retries === 2 ? 1 : 2);
        this.testReq = true;
        this._say("verbunden", `Keine Quittung – ${this.retries === 1 ? "wiederhole" : "sende robuster"} (${modeText(this.txMode)}) mit Qualitätstest, Versuch ${this.retries} von 5.`);
        this._turn(t, [[K_ACK, null]]);
      }
      return;
    }
    if (this.confirmPending && this.tConfirm != null && t > this.tConfirm) {
      this.confirmTries++;
      if (this.confirmTries > 4) { this._drop("Die Gegenstelle bestätigt die Verbindung nicht (keine Antwort mehr)."); return; }
      this._turn(t, []); return;
    }
    if (this.testReq || this.peerTest) {
      if (t >= Math.max(this.lastRx, this.txEnd) + this.guardS + (this.initiator ? 0.1 : 0.8) + this.jitter) this._turn(t, [[K_ACK, null]]);
      return;
    }
    if (this.out.some(tr => tr.canSend())) {
      const delay = this.guardS + (this.initiator ? 0.1 : 1.2) + this.jitter;
      if (t >= Math.max(this.lastRx, this.txEnd) + delay) this._turn(t, []);
    }
  }
  _tickDuplex(t) {
    if (t < this.txEnd - 0.3) return;
    if (this.batchOut > this.ackedBatch) {
      const endB = this.batchEnds.get(this.ackedBatch + 1);
      if (endB != null && t > endB + this.batchS + this.guardS + 12 + this.jitter * 4) {
        this.retries++;
        if (this.retries > 6) { this._drop("Verbindung verloren (keine Quittung mehr)."); return; }
        for (const tr of this.out) tr.lost();
        this.ackedBatch = this.batchOut;
        this._stepTx(this.retries === 1 ? 0 : this.retries === 2 ? 1 : 2);
        this.testReq = true;
      }
    }
    const ackDue = this.oweAck && t >= this.expectEnd + 0.3, win = this.batchOut - this.ackedBatch < DUPLEX_WINDOW;
    const data = win && this.out.some(tr => tr.canSend()), conf = this.confirmPending && this.tConfirm != null && t > this.tConfirm;
    if (conf) { this.confirmTries++; if (this.confirmTries > 4) { this._drop("Die Gegenstelle bestätigt die Verbindung nicht (keine Antwort mehr)."); return; } }
    const test = this.testReq || this.peerTest;
    if (ackDue || data || conf || test) this._turn(t, ackDue || test ? [[K_ACK, null]] : [], win);
  }
  _stepTx(rungs) {
    if (this.txFix || rungs <= 0) return;
    const old = { ...this.txMode };
    this.txMode = stepDown(this.txMode, rungs, this.sessStufen);
    if (this.txCr != null && this.txMode.ri !== this.txCr) { const c = withRate(this.txMode, this.txCr); if (modeKbps(c) < modeKbps(old)) this.txMode = c; }
    if (old.pid !== this.txMode.pid || old.b !== this.txMode.b || old.ri !== this.txMode.ri)
      this.events.push(["link_tempo", { senden: { ...this.txMode }, kbps: modeKbps(this.txMode), vorher: old, stufe: stufeNr(this.txMode, this.sessStufen) }]);
  }
  _requeue(rungs) { for (const tr of this.out) tr.lost(); this._stepTx(rungs); this.waiting = false; }
  _ackBody() {
    const acks = [];
    for (const tr of this.inc.values()) { const [upto, runs, hi] = tr.report(); acks.push([tr.tid, upto, runs, tr.count, ST_RUN, hi]); }
    for (const [tid, [st, grund]] of [...this.doneIn].slice(-16)) acks.push([tid, 0, [], 0, st, 0, ...(st === ST_REJ ? [grund] : [])]);
    const fin = [...this.peerBatchEnds].filter(([, e]) => e <= this.now() + 0.5).map(([b]) => b);
    if (fin.length) this.peerBatch = Math.max(this.peerBatch, ...fin);
    for (const b of [...this.peerBatchEnds.keys()]) if (b <= this.peerBatch) this.peerBatchEnds.delete(b);
    const obj = { acks, batch: this.peerBatch, empf: this._report(false) };
    if (this.testReq) obj.test = true;
    obj.dx = !!this.wantDuplex;
    if (this.retries) obj.nack = this.retries;
    if (this.aborted.length) obj.abbruch = [...this.aborted];
    if (this.modeKex && !this.initiator && this.nb) obj.nb = hex(this.nb);
    return js(obj);
  }
  _turn(t, prefix, data = true) {
    if (this.confirmPending && !prefix.some(([k]) => k === K_CONFIRM)) prefix = [[K_CONFIRM, this.confirmBody], ...prefix];
    const testNow = this.testReq || this.peerTest;
    if (testNow && !prefix.some(([k]) => k === K_ACK)) prefix = [...prefix, [K_ACK, null]];
    const cm = this._ctrlMode();
    const ctrl = prefix.map(([k, b]) => [k, k === K_ACK ? this._ackBody() : b]);
    const ctrlDurs = ctrl.map(([, b]) => ofdmFrameSeconds(cm.pid, cm.b, cm.ri, HEAD + b.length + TAG_LEN));
    const m = { ...this.txMode }, dataPkts = []; let probe = [];
    const bno = this.batchOut + 1;
    if (data && this.out.some(tr => tr.canSend())) {
      const cap = Math.max(SEG, this._cap(m)), per = Math.max(1, Math.floor(cap / SEG));
      probe = [PROFILE_PROBE[m.pid]];
      const others = funkProfile(this.sessStufen).filter(p => p !== m.pid);
      if (others.length && bno % 3 === 0) probe.push(PROFILE_PROBE[others[Math.floor(bno / 3) % others.length]]);
      const probeS = probeSeconds(probe) + 0.1 * probe.length, budget = this._budget(ctrlDurs.reduce((a, b) => a + b, 0) + probeS);
      const full = ofdmFrameSeconds(m.pid, m.b, m.ri, HEAD + DATA_HEAD + 6 * RUNS_PER_FRAME + per * SEG + TAG_LEN);
      let used = 0;
      const order = [...this.out].sort((a, b) => (a.art !== "text") - (b.art !== "text") || a.remaining() - b.remaining());
      for (const tr of order) {
        while (tr.canSend() && (!dataPkts.length || used + full <= budget)) {
          let take = tr.take(per), runs = toRuns(take);
          if (runs.length > RUNS_PER_FRAME) {
            const keep = new Set(); for (const [s, c] of runs.slice(0, RUNS_PER_FRAME)) for (let i = s; i < s + c; i++) keep.add(i);
            for (const i of take) if (!keep.has(i)) tr.retx.add(i);
            take = [...keep].sort((a, b) => a - b); runs = toRuns(take);
          }
          const payload = cat(...take.map(i => tr.seg(i)));
          const flags = (tr.art === "datei" ? F_FILE : 0) | (tr.comp ? F_COMP : 0);
          const body = dataBody(tr.tid, flags, tr.lay.total, tr.lay.metaLen, bno, runs, payload);
          const dur = ofdmFrameSeconds(m.pid, m.b, m.ri, HEAD + body.length + TAG_LEN);
          dataPkts.push([tr, take, body, dur]); used += dur;
          for (const i of take) tr.inflight.set(i, bno);
        }
        if (dataPkts.length && used + full > budget) break;
      }
      if (!dataPkts.length || (used < 3 && this.batchOut >= 2)) probe = [];
    }
    if (testNow) probe = this._testProbes();
    let dataSig = null;
    if (dataPkts.length) {
      const durs = dataPkts.map(x => x[3]);
      const pkts = dataPkts.map(([, , body], i) => {
        if (i === dataPkts.length - 1) { body = Uint8Array.from(body); body[4] |= F_LAST; }
        return pack(K_DATA, this._flags(), this.linkId, this._seq(), body, durs.slice(i + 1).reduce((a, b) => a + b, 0) + 0.1, d => this.sess.tag(d));
      });
      dataSig = this._frames(pkts, m, 0);
    }
    const probeSig = probe.length ? ofdmTestTx(this.fs, 0, null, probe, this._level(m)) : null;
    const tail = ((probeSig ? probeSig.length : 0) + (dataSig ? dataSig.length : 0)) / this.fs;
    const ctrlPkts = ctrl.map(([k, b], i) => pack(k, this._flags(), this.linkId, this._seq(), b, tail + ctrlDurs.slice(i + 1).reduce((a, x) => a + x, 0), d => this.sess.tag(d)));
    const parts = [];
    if (ctrlPkts.length) parts.push(this._frames(ctrlPkts, cm, this.leadS));
    if (probeSig) parts.push(parts.length ? probeSig : concatF([this._leadOnly(), probeSig]));
    if (dataSig) parts.push(parts.length ? dataSig : concatF([this._leadOnly(), dataSig]));
    if (!parts.length) return;
    const sig = concatF(parts), what = [];
    if (ctrlPkts.length) what.push(ctrl.map(([k]) => KIND_NAMES[k]).join(" + "));
    if (dataPkts.length) what.push(`${dataPkts.reduce((a, x) => a + x[1].length, 0)} Segmente mit ${modeText(m)}` + (probe.length ? " + Probe" : ""));
    if (testNow && !dataPkts.length) what.push("Qualitätstest-Proben");
    this.send(sig, "Direktverbindung: " + what.join(", "));
    const end = this.txEnd;
    if (testNow) { if (this.testReq) this.testSent = true; this.testReq = this.peerTest = false; }
    this.jitter = Math.random() * 0.4;
    if (ctrl.some(([k]) => k === K_ACK)) { this.oweAck = false; this.expectEnd = 0; }
    if (ctrl.some(([k]) => k === K_CONFIRM)) this.tConfirm = end + this.guardS + 10 + Math.random() * 3;
    if (dataPkts.length) {
      this.batchOut = bno; this.batchEnds.set(bno, end);
      for (const b of [...this.batchEnds.keys()]) if (b < bno - 8) this.batchEnds.delete(b);
      if (!this.duplex) { this.waiting = true; this.tWait = end + this.guardS + 6 + Math.random() * 1.5; }
    }
  }
  _leadOnly() {
    const fs = this.fs, lvl = this._level(this.txMode);
    if (this.leadS <= 0) return new Float64Array(Math.floor(0.02 * fs));
    const P0 = ofdmProfile(0);
    const x = _leadTone(fs, Math.floor((P0.klo + P0.khi) / 2) * P0.df, OFDM_PEAK / Math.SQRT2 * 10 ** (lvl / 20) * 0.7, this.leadS);
    return concatF([new Float64Array(Math.floor(0.05 * fs)), x]);
  }
}
export { OutTransfer, InTransfer, Layout };
