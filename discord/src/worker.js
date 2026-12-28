// Rechen-Teil: läuft im Web Worker (oder ersatzweise im Hauptthread). Nachrichten: {id, op, args} -> {id, ok, r|err}
import * as T from "./core.js";
import * as SIG from "./signatur.js";
import * as AT from "./aufteilen.js";
import { LiveRunnerW } from "./funk/runner.js";
import * as SY from "./sync.js";
import * as IX from "./searchidx.js";
import * as QB from "./qrbund.js";
import * as ST from "./stego.js";
import { RECHNEN } from "./tresor.js";
import { merkDatei, pruefeDatei, repariereDatei, retteDatei, welcherBund } from "./filecheck.js";
import * as KO from "./koppeln.js";
import { ZU_GROSS } from "./helfer.js";
import * as TON from "./funk/ton.js";
import { teilen, zusammensetzen } from "./teile.js";
import { texte } from "./qrlesen.js";
import { LW_OPS } from "./lwdatei.js";
import { laenge as lang, pause } from "./quelle.js";

let LIVE = null;
let POST = () => {};
const TRESOR = new Map(Object.entries(RECHNEN));             // feste Listen erlaubter Aufgaben – nie etwas Geerbtes wie „constructor“
/** Rechenkern (wasm/tcore.wasm): beim Bauen fest eingesetzt (build.mjs) – er kommt nie von außen */
function kern() {
  const bin = atob(typeof __TROPFEN_WASM__ === "string" ? __TROPFEN_WASM__ : ""), o = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) o[i] = bin.charCodeAt(i);
  return o;
}

function splitParts(text, kr, until, limit, mit, ang) {
  const len = t => T.outLength(T.s1Only(t, kr), until, mit, ang);
  const cps = Array.from(text);
  if (len(text) <= limit) return [text];
  const parts = [];
  let rest = cps;
  while (rest.length) {
    if (len(rest.join("")) <= limit) { parts.push(rest.join("")); break; }
    let lo = 1, hi = rest.length - 1;
    if (len(rest[0]) > limit) throw new T.TropfenError(`Zeichenlimit zu klein für Stufe ${until}.`, "input");
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (len(rest.slice(0, mid).join("")) <= limit) lo = mid; else hi = mid - 1; }
    let cut = lo;
    for (let k = lo; k > lo * 0.6; k--) if (/\s/.test(rest[k - 1])) { cut = k; break; }   // möglichst an einem Leerzeichen
    parts.push(rest.slice(0, cut).join(""));
    rest = rest.slice(cut);
  }
  return parts;
}

/** Fortschritt eines Auftrags: this.melden(Anteil 0…1, fertige Byte) – gibt es nur im Rechen-Thread (Hauptthread: die Anzeige stünde ohnehin still) */
const fort = (auftrag, n, von = 0, bis = 1) => auftrag && auftrag.melden ? f => auftrag.melden(von + f * (bis - von), f * n) : null;

export const OPS = {
  async init() { await T.initCore(kern()); return true; },
  ping() { return "pong"; },
  idxSeal(kr, entries) { return IX.seal(kr, entries); },
  idxOpen(kr, box) { return IX.open(kr, box); },
  qrMake(kr, minutes, code) { return QB.make(JSON.parse(T.bundleToJson(kr)), minutes, code); },
  qrKoppeln(paket, minutes, code) { return QB.make(paket, minutes, code); },        // (3.9.7) weiteres Gerät in den Geräte-Sync holen
  qrPeek(text) { const h = QB.peek(text); return { id: h.id, exp: h.exp, needsCode: h.needsCode }; },
  qrOpen(text, code, used, name) { const r = QB.open(text, code, used || []); if (KO.istPaket(r.bund)) return { id: r.id, koppeln: KO.lesen(r.bund) }; return { id: r.id, k: T.bundleParse(JSON.stringify(r.bund), name || r.bund.name || "", true) }; },
  // ich: geheimer Teil der eigenen Unterschrift (Base64), null = ohne (signatur.js); ang: Ablauf und „nur einmal öffnen“ (angaben.js)
  async encode(text, kr, until, zusatz, ich, ang) { return T.encodeText(text, kr, until, zusatz, ich, ang); },
  async encodeParts(text, kr, until, limit, zusatz, ich, ang) {
    const parts = splitParts(text, kr, until, limit, !!ich, !!(ang && (ang.bis || ang.einmal))), out = [];
    for (const p of parts) out.push({ plain: p, code: await T.encodeText(p, kr, until, zusatz, ich, ang) });
    return out;
  },
  // Schlüsselbund aufteilen („3 von 5“) und wieder zusammensetzen (aufteilen.js)
  bundTeilen(kr, k, n) { const teile = AT.aufteilen(JSON.stringify(SY.bundOf(kr)), k, n); return { teile, kennung: AT.kennungText(AT.lesen(teile[0])[0]) }; },
  teileStand(text) { const l = AT.lesen(text); return { stand: AT.stand(l), fehler: (l.find(t => t.fehler) || {}).fehler || "" }; },
  bundAusTeilen(text) { const s = AT.zusammensetzen(AT.lesen(text)), b = JSON.parse(s); return T.bundleParse(s, typeof b.name === "string" ? b.name : "", true); },
  sigNeu() { const g = T.randomBytes(32); let s = ""; for (const x of g) s += String.fromCharCode(x); return { geheim: btoa(s), pk: SIG.oeffentlich(g) }; },
  sigInfo(geheim, pks) { return { ich: geheim ? SIG.oeffentlich(geheim) : null, kennungen: Object.fromEntries([...(pks || []), ...(geheim ? [SIG.oeffentlich(geheim)] : [])].map(p => [p, SIG.kennung(p)])) }; },
  /** Auch Nullen und Einsen (wie die App): Die Prüfsumme entscheidet, wie herum sie gehören */
  async decode(s, kr, allowS1) { return T.decodeText(TON.istBits(s) ? (await TON.bitsLesen(s, [kr], { fehler: false })).code : s, kr, allowS1); },
  // data: Bytes oder die Datei selbst – dann wird sie hier stückweise gelesen, und Großes kommt als Blob zurück (quelle.js)
  async encryptFile(data, name, kr, opts) { return T.encryptFile(data, name, kr, { ...(opts || {}), onProgress: fort(this, lang(data)) }); },
  async decryptFile(data, kr) { return T.decryptFile(data, kr, { onProgress: fort(this, lang(data)) }); },
  // (3.9.7) aufteilen, zusammensetzen, auf einen anderen Schlüsselbund umstellen (der Klartext bleibt dabei hier im Rechen-Thread)
  async teilen(data, groesse) { return teilen(data, groesse); },
  async zusammensetzen(dateien) { return zusammensetzen(dateien); },
  /** neu: der neue Schlüsselbund, andere: alle, mit denen sie vielleicht noch verschlüsselt ist -> {data, weg} oder null (hat ihn schon).
   *  empf: für wen sie außerdem sein soll – dann wird auch neu geschrieben, was der neue schon öffnet */
  async umschluesseln(data, neu, andere, zusatz, ich, empf) {
    const i = await welcherBund(data, [neu, ...andere]), mehr = empf && empf.length;
    if (i < 0) throw new Error("Kein gespeicherter Schlüsselbund passt.");
    return i === 0 && !mehr ? null : T.umschluesseln(data, i ? andere[i - 1] : neu, neu, zusatz, ich, empf || [], [0, 1, 2].map(j => fort(this, lang(data), j / 3, (j + 1) / 3)));
  },
  /** Öffnet dieser Schlüsselbund die Datei oder (tlw) die Laufwerk-Datei? Liest nur ihren Anfang */
  /** Welcher Schlüsselbund gehört dazu? Stelle in bunde oder -1 – sofort (core.js Merkzeichen). art: "text" oder "datei" */
  async merk(art, daten, bunde) { return art === "text" ? T.merkText(daten, bunde) : merkDatei(daten, bunde); },
  async gehoert(data, kr, tlw) { return tlw ? LW_OPS.lw_passt({ datei: data }, kr) : await welcherBund(data, [kr]) === 0; },
  async fileCheck(data, bunde) { return pruefeDatei(data, bunde, fort(this, lang(data))); },     // (3.9.7) heil? welcher Schlüsselbund?
  async fileRescue(data, kr) { return retteDatei(data, kr, fort(this, lang(data))); },
  async fileRepair(data) { return repariereDatei(data, fort(this, lang(data))); },
  // (3.9.7, Grok C-25) Bilder im Rechen-Thread: vorher stand Discord bzw. die Seite dabei still. img null = Farbbild
  stegoEmbed(img, data) { if (data.size !== undefined) throw new Error("Für ein Bild ist diese Datei zu groß."); return ST.embed(img || ST.cover(data.length), data); },
  stegoExtract(png) { return ST.extract(png); },
  qrLesen(rgba, w, h) { return texte(rgba, w, h); },                 // (3.9.7) QR-Codes auf einem Foto (qrlesen.js)
  fingerprint(kr) { return T.fingerprint(kr); },                     // (3.9.7, E4) langsam (Argon2id + scrypt) – hier im Worker
  bundleToJson(kr) { return T.bundleToJson(kr); },
  bundleParse(text, name) { return T.bundleParse(text, name, true); },
  live_start(cfg) { LIVE = new LiveRunnerW((m, tr) => POST(m, tr)); return LIVE.start(cfg); },
  live_stop() { if (LIVE) LIVE.stop(); LIVE = null; return true; },
  live_audio(blk) { if (LIVE) LIVE.audio(blk); },
  live_connect() { LIVE.connect(); return true; },
  live_disconnect() { LIVE.disconnect(); return true; },
  live_test() { return LIVE.test(); },
  live_text(text) { return LIVE.sendText(text); },
  live_file(name, data) { return LIVE.sendFile(name, data); },
  async live_broadcast(text, stage) { return LIVE.broadcast(text, stage); },
  async live_broadcast_file(name, data) { return LIVE.broadcastFile(name, data); },
  live_options(o) { LIVE.setOptions(o); return true; },
  live_keyring(kr, pub) { LIVE.setKeyring(kr, pub); return true; },
  live_cancel() { LIVE.cancelBroadcast(); return true; },
  // (3.9.7) Ton-Dateien und Kanaltest (Seite „Ton“)
  async ton_text(text, kr, until, wahl, zusatz, ich) { return TON.textTon(text, kr, until, wahl, zusatz, ich); },
  async ton_datei(data, name, kr, wahl, zusatz, ich) { return TON.dateiTon(data, name, kr, wahl, zusatz, ich); },
  ton_nachschub(n) { return TON.nachschub(n); },
  ton_lesen(aufnahmen, bunde, wahl) { return TON.tonLesen(aufnahmen, bunde, wahl); },
  bits_aus(text, kr, until, wahl, zusatz, ich) { return TON.textBits(text, kr, until, wahl, zusatz, ich); },
  bits_lesen(bits, bunde, wahl) { return TON.bitsLesen(bits, bunde, wahl); },
  ton_test() { return TON.testTon(); },
  ton_antwort(bericht, gegentest) { return TON.testAntwort(bericht, gegentest); },
  forget() { T.forgetKeys(); TON.vergessen(); return true; },
  ...LW_OPS,                                                 // (3.9.7) Laufwerk-Dateien (.tlw)
  tresor(was, ...a) {                                        // (3.9.7) Schlüsselbunde auf dem Gerät verschlüsselt (tresor.js)
    const f = TRESOR.get(was);
    if (typeof f !== "function") throw new Error(`unbekannte Aufgabe: ${was}`);
    return f(...a);
  },
  tarBuild(files, dirs) { return T.tarBuild(files, dirs); },
  // Geräte-Sync (Argon2id 256 MiB + Zusammenführen im Rechen-Thread)
  // sig: Unterschriften dieses Geräts (signaturen.js) – kommen zusammengeführt zurück
  sync_run(keyrings, dev, blobs, pw, sig) {
    dev = dev && dev.dev ? dev : SY.newDevice();
    const remote = blobs.map(b => SY.unseal(b, pw));
    if (!remote.length) SY.checkNewPassword(pw);            // (3.9.7) hier entsteht ein neuer Tresor
    const hier = SY.localState(keyrings, dev, Date.now(), sig), beide = SY.konflikte(hier, remote, dev);
    const merged = SY.merge(...remote, hier);                // gleich alt: die Fassung vom Ablageort bleibt (sync.py)
    const r = SY.applyState(merged, keyrings, dev, undefined, sig);
    const upload = !remote.length || remote.length > 1 || remote.some(x => !SY.sameState(x, merged)) ? SY.seal(merged, pw) : null;
    const count = Object.values(merged.items).filter(it => it.k === "bund" && !it.del).length;
    return { keyrings: r.keyrings, sig: r.sig, stats: { ...r.stats, eintraege: count, beide: beide.map(x => x[0]) }, weg: beide.map(x => x[1]).filter(Boolean), dev, upload };
  },
  sync_fassung(keyrings, blob, pw) { return SY.fassung(SY.unseal(blob, pw), keyrings); },      // (3.9.7) ältere Fassung des Tresors ansehen
  sync_export(keyrings, dev, pw, sig) {
    SY.checkNewPassword(pw);                                 // (3.9.7) ein neuer Tresor
    dev = dev && dev.dev ? dev : SY.newDevice();
    const st = SY.localState(keyrings, dev, Date.now(), sig); SY.applyState(st, keyrings, dev, undefined, sig);
    return { blob: SY.seal(st, pw), dev };
  },
};

export function setLivePost(fn) { POST = fn; }
const AUFGABEN = new Map(Object.entries(OPS));
export async function runOp(op, args, melden = null) {
  const f = AUFGABEN.get(op);
  if (typeof f !== "function") throw new Error(`unbekannte Aufgabe: ${op}`);
  return f.apply({ melden }, args);
}

if (typeof WorkerGlobalScope !== "undefined" && typeof self !== "undefined" && self instanceof WorkerGlobalScope) {
  POST = (m, tr) => self.postMessage({ live: m }, tr || []);
  self.onmessage = async ev => {
    const { id, op, args } = ev.data; if (ev.data.pause !== undefined) { pause(ev.data.pause); return; }      // „Pause“ und „Weiter“ kommen an laufenden Aufträgen vorbei
    if (id == null) { try { await runOp(op, args); } catch (e) { POST(["ev", "log", "Achtung: " + (e && e.message || e)]); } return; }
    let zuletzt = Date.now();                                // höchstens achtmal je Sekunde – sonst rechnet die Anzeige mehr als der Auftrag
    const melden = (f, menge) => { const t = Date.now(); if (t - zuletzt >= 125) { zuletzt = t; self.postMessage({ id, f, menge }); } };
    try {
      const r = await runOp(op, args, melden);
      self.postMessage({ id, ok: true, r }, r && r.data instanceof Uint8Array ? [r.data.buffer] : r instanceof Uint8Array ? [r.buffer] : []);
    } catch (e) {
      const voll = e instanceof RangeError && /alloc|array (buffer )?length|out of memory/i.test(e.message);
      self.postMessage({ id, ok: false, err: voll ? ZU_GROSS : e && e.message || String(e), kind: e && e.kind || "error" });
    }
  };
}
