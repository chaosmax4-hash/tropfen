// (3.9.7) Ton-Dateien (WAV) und Kanaltest in Browser und Discord – dieselben Töne wie in der App (tropfen/app/radio.py, audio/wavio.py):
// Nachrichten und kleine Dateien als Ton speichern, Aufnahmen lesen, die Strecke zur Gegenstelle ausmessen. Läuft im Rechen-Thread. BFSK und Bits: bfsk.js
import { BFSK_STANDARD, alsBits, bfskLesen, bfskWav, bitsText, drehen, finden, istBits, mitWerten } from "./bfsk.js";
import { b32Decode, b32Encode, bundleParse, decryptFile, encodeText, encryptFile, eq, fromUtf8, utf8 } from "../core.js";
import { entpacken } from "../entpacken.js";
import { HAND_STUFEN, kbpsText, modeText } from "./presets.js";
import { OFDM_MAX_PAYLOAD, OFDM_MODS, OFDM_PROFILE_DEFS, OFDM_RATES, PTYPE_BUNDLE, PTYPE_CTRL, PTYPE_FOUNTAIN, PTYPE_LINK, PTYPE_RAW, PTYPE_TEST, PTYPE_TEXT, ofdmNetBps, ofdmRxAll, ofdmTx } from "./ofdm.js";
import { ITYPE_BUNDLE, ITYPE_FILE, ITYPE_NAMES, ITYPE_RAW, ITYPE_TEXT, MAX_SESSION_BYTES, OutSession, SESSION_HEAD, SessionCollector, frameCapacity } from "./session.js";
import { ctrlSignal, ofdmRecommend, ofdmTestRx, ofdmTestTx, parseCtrl, reportFrom, reportRec } from "./channeltest.js";

export const RATE = 48000, MAX_WAV = 512 << 20;                       // wie tropfen/resources.py
const MAX_SR = 384000, MAX_BUND = 1 << 20;
const P_AUS_I = { [ITYPE_RAW]: PTYPE_RAW, [ITYPE_TEXT]: PTYPE_TEXT, [ITYPE_BUNDLE]: PTYPE_BUNDLE };

// ---------------------------------------------------------------- WAV
/** 16-Bit-WAV, mono */
export function wavSchreiben(x, fs) {
  const o = new Uint8Array(44 + 2 * x.length), d = new DataView(o.buffer), t = (s, i) => o.set(utf8(s), i);
  t("RIFF", 0); d.setUint32(4, 36 + 2 * x.length, true); t("WAVEfmt ", 8); d.setUint32(16, 16, true); d.setUint16(20, 1, true); d.setUint16(22, 1, true);
  d.setUint32(24, fs, true); d.setUint32(28, fs * 2, true); d.setUint16(32, 2, true); d.setUint16(34, 16, true); t("data", 36); d.setUint32(40, 2 * x.length, true);
  for (let i = 0; i < x.length; i++) {                                // runden wie numpy: genau in der Mitte zur geraden Zahl
    const v = x[i] * 32767, u = Math.floor(v), r = v - u; let g = r > 0.5 || (r === 0.5 && u % 2 !== 0) ? u + 1 : u;
    if (g > 32767) g = 32767; else if (g < -32768) g = -32768;
    d.setInt16(44 + 2 * i, g, true);
  }
  return o;
}
/** WAV lesen: PCM 8/16/24/32 Bit, Float 32/64, beliebig viele Kanäle (es zählt der lauteste) → {x, sr} */
export function wavLesen(b) {
  if (b.length > MAX_WAV) throw new Error("Die Aufnahme ist zu groß.");
  const d = new DataView(b.buffer, b.byteOffset, b.byteLength), id = p => String.fromCharCode(b[p], b[p + 1], b[p + 2], b[p + 3]);
  if (b.length < 12 || id(0) !== "RIFF" || id(8) !== "WAVE") throw new Error("Keine gültige WAV-Datei (RIFF/WAVE).");
  let p = 12, f = null, pcm = null;
  while (p + 8 <= b.length) {
    const was = id(p), n = d.getUint32(p + 4, true), a = p + 8;
    if (was === "fmt ") {
      if (n < 16 || a + n > b.length) throw new Error("WAV: fmt-Chunk defekt oder abgeschnitten.");
      let tag = d.getUint16(a, true); const bits = d.getUint16(a + 14, true), ch = d.getUint16(a + 2, true), block = d.getUint16(a + 12, true);
      if (tag === 0xfffe) { if (n < 40) throw new Error("WAV: unbekanntes Extensible-Format."); tag = d.getUint16(a + 24, true); }
      if (block && bits && block !== ch * (bits >> 3)) throw new Error("WAV: Blockgröße passt nicht zu Kanälen/Bits (Datei beschädigt?).");
      f = { tag, ch, sr: d.getUint32(a + 4, true), bits };
    } else if (was === "data") { pcm = b.subarray(a, Math.min(b.length, n === 0xffffffff ? b.length : a + n)); break; }
    p = a + n + (n & 1);
  }
  if (!f || !pcm) throw new Error("WAV: fmt- oder data-Chunk fehlt.");
  const { tag, ch, sr, bits } = f, br = bits >> 3;
  if (ch < 1 || ch > 32 || sr < 1000 || sr > MAX_SR || !bits || bits % 8 || bits > 64) throw new Error("WAV: ungültige Formatangaben.");
  const n = Math.floor(pcm.length / (br * ch)), v = new DataView(pcm.buffer, pcm.byteOffset, pcm.byteLength);
  if (!n) throw new Error("WAV enthält keine Samples.");
  const hol = tag === 1 && bits === 8 ? o => (pcm[o] - 128) / 128 : tag === 1 && bits === 16 ? o => v.getInt16(o, true) / 32768
    : tag === 1 && bits === 24 ? o => ((pcm[o] | pcm[o + 1] << 8 | pcm[o + 2] << 16) << 8 >> 8) / 8388608 : tag === 1 && bits === 32 ? o => v.getInt32(o, true) / 2147483648
      : tag === 3 && bits === 32 ? o => v.getFloat32(o, true) : tag === 3 && bits === 64 ? o => v.getFloat64(o, true) : null;
  if (!hol) throw new Error("WAV: nicht unterstütztes Format.");
  let kanal = 0, laut = -1;
  for (let c = 0; ch > 1 && c < ch; c++) { let e = 0; for (let i = 0; i < Math.min(n, 200000); i++) { const s = hol((i * ch + c) * br); e += s * s; } if (e > laut) { laut = e; kanal = c; } }
  const x = new Float64Array(n); for (let i = 0; i < n; i++) x[i] = hol((i * ch + kanal) * br);
  if (tag === 3 && x.some(s => !Number.isFinite(s))) throw new Error("WAV: Float-Samples enthalten NaN/unendlich (Datei beschädigt).");
  return { x, sr };
}

// ---------------------------------------------------------------- Nachricht, Datei → Ton
const zwischen = (v, a, b, satz) => { if (!(Number.isFinite(v) && v >= a && v <= b)) throw new Error(satz); return v; };
/** Tempo-Stufe 1–13 und Fehlerschutz (Nummer der Rate) → Einstellungen wie in der App. einzeln: alle Werte von Hand (pid, b, ri, level_db, lead_s, frame_s, max_wav_s,
 *  extra_pct, spitze, sr) statt Stufe und Rate; Grenzen wie tropfen/app/radio.py radio_opts */
export function einstellung({ stufe = 7, rate = 2, level_db = 0, max_wav_s = 0, einzeln = null } = {}) {
  if (einzeln) {
    const e = einzeln, P = OFDM_PROFILE_DEFS[e.pid]; if (!P || !OFDM_MODS.includes(e.b) || !OFDM_RATES[e.ri]) throw new Error("OFDM: unbekanntes Profil, Modulation oder Coderate.");
    zwischen(e.lead_s, 0, 10, "OFDM: Vorlauf muss zwischen 0 und 10 Sekunden liegen."); zwischen(e.level_db, -40, 0, "OFDM: Pegel muss zwischen −40 und 0 dB liegen."); zwischen(e.frame_s, 2, 120, "Rahmenlänge muss zwischen 2 und 120 Sekunden liegen.");
    if (e.max_wav_s !== 0) zwischen(e.max_wav_s, 5, 3600, "„WAV max.“ muss 0 (keine Grenze) oder 5 … 3600 Sekunden sein."); zwischen(e.extra_pct, 0, 200, "Zusatzpakete müssen zwischen 0 und 200 % liegen.");
    if (!["leistung", "sauber"].includes(e.spitze)) throw new Error("Spitzenbegrenzung: unbekannte Auswahl."); if (!Number.isInteger(e.sr) || e.sr < P[2] || e.sr > MAX_SR) throw new Error(`OFDM: Abtastrate sr muss für Profil P${e.pid} zwischen ${P[2]} und ${MAX_SR} liegen (jetzt ${e.sr}) – üblich: 48000.`);
    return { pid: e.pid, b: e.b, ri: e.ri, level_db: e.level_db, lead_s: e.lead_s, frame_s: e.frame_s, extra_pct: e.extra_pct, max_wav_s: e.max_wav_s, spitze: e.spitze, sr: e.sr };
  }
  const [pid, b] = HAND_STUFEN[Math.min(HAND_STUFEN.length, Math.max(1, stufe | 0)) - 1], max = max_wav_s ? Math.min(3600, Math.max(5, +max_wav_s)) : 0;
  return { pid, b, ri: rate >= 0 && rate < 5 ? rate | 0 : 0, level_db: Math.min(0, Math.max(-40, +level_db || 0)), lead_s: 0.5, frame_s: max ? Math.min(12, max - 1) : 12, extra_pct: 10,
    max_wav_s: max, spitze: "leistung", sr: RATE };
}
function signale(nutz, itype, o) {
  const passt = Math.min(frameCapacity(o.pid, o.b, o.ri, o.frame_s) + SESSION_HEAD, OFDM_MAX_PAYLOAD);
  if (itype !== ITYPE_FILE && nutz.length <= passt) return { sigs: [ofdmTx(nutz, P_AUS_I[itype], o.pid, o.b, o.ri, o.sr, o.lead_s, o.level_db, null, 0, o.spitze)], sess: null };
  const sess = new OutSession(nutz, itype, o.pid, o.b, o.ri, o.frame_s, o.spitze);
  return { sigs: sess.signals(sess.firstBatch(o.extra_pct), o.sr, o.lead_s, o.level_db, o.max_wav_s), sess };
}
/** Die fertigen WAVs müssen genau die Nutzlast liefern – sonst wird nichts gespeichert */
function probe(wavs, nutz, itype, sess) {
  const col = new SessionCollector();
  for (const w of wavs) for (const fr of (({ x, sr }) => ofdmRxAll(x, sr))(wavLesen(w)).frames) {
    if (!sess) { if (fr.ptype === P_AUS_I[itype] && eq(fr.payload, nutz)) return; } else if (fr.ptype === PTYPE_FOUNTAIN) { const [fertig, st] = col.add(fr.payload); if (fertig && eq(col.payload(st), nutz)) return; }
  }
  throw new Error("Selbsttest OFDM fehlgeschlagen – die WAV wäre nicht exakt lesbar.");
}
let letzte = null;                                                    // für „Nachschub“: die zuletzt erzeugte Sitzung
function fertig(nutz, itype, o) {
  const { sigs, sess } = signale(nutz, itype, o), wavs = sigs.map(s => wavSchreiben(s, o.sr)); probe(wavs, nutz, itype, sess);
  if (sess) letzte = { sess, o };
  return { wavs, sekunden: sigs.reduce((s, x) => s + x.length, 0) / o.sr, laengste: Math.max(...sigs.map(x => x.length)) / o.sr, bytes: nutz.length,
    kbps: ofdmNetBps(o.pid, o.b, o.ri) / 1000, pakete: sess ? sess.nextEsi : 1, noetig: sess ? sess.K : 1, sitzung: !!sess };
}
/** Text → verschlüsselt → Bits (0 und 1), auf Wunsch getauscht und rückwärts */
export async function textBits(text, kr, stufe, { inv = false, rev = false } = {}, zusatz = 0, ich = null) { return drehen(alsBits(await encodeText(text, kr, stufe, zusatz, ich)), inv, rev); }
export async function textTon(text, kr, stufe, wahl, zusatz = 0, ich = null) {
  if (wahl && wahl.verfahren === "bfsk") {
    const w = { ...BFSK_STANDARD, ...wahl.bfsk }, bits = await textBits(text, kr, stufe, wahl, zusatz, ich), wav = bfskWav(bits, w), sekunden = (wav.length - 44) / 2 / w.sr;
    if (mitWerten(wavLesen(wav).x, w) !== bits) throw new Error("Selbsttest BFSK fehlgeschlagen – die WAV wäre nicht exakt lesbar.");
    return { bits, wavs: [wav], sekunden, laengste: sekunden, bytes: bits.length / 8, kbps: w.sr / Math.floor(w.sr / w.bps) / 1000, pakete: 1, noetig: 1, sitzung: false };
  }
  const code = await encodeText(text, kr, stufe, zusatz, ich), o = einstellung(wahl);
  return { code, ...fertig(stufe >= 2 ? b32Decode(code) : utf8(code), stufe >= 2 ? ITYPE_RAW : ITYPE_TEXT, o) };
}
export async function dateiTon(data, name, kr, wahl, zusatz = 0, ich = null) {
  const g = "Datei zu groß für den Funk (Grenze 4 MiB) – lieber als .trpf-Datei verschlüsseln und anders weitergeben.";
  if (data.length > MAX_SESSION_BYTES) throw new Error(g);
  const trpf = await encryptFile(data, name, kr, { zusatz, unterschrift: ich }); if (trpf.length > MAX_SESSION_BYTES) throw new Error(g);
  return fertig(trpf, ITYPE_FILE, einstellung(wahl));
}
/** Weitere Pakete der letzten Sitzung: jedes neue hilft, egal welche unterwegs verloren gingen */
export function nachschub(n) {
  if (!letzte) throw new Error("Nachschub gibt es für die zuletzt erzeugte lange Nachricht oder Datei, solange dieses Fenster offen ist.");
  const { sess, o } = letzte; n = Math.min(2048, Math.max(1, n | 0 || Math.ceil(sess.K * 0.25)));
  const wavs = sess.signals(sess.more(n), o.sr, o.lead_s, o.level_db, o.max_wav_s).map(s => wavSchreiben(s, o.sr));
  return { wavs, pakete: n };
}

// ---------------------------------------------------------------- Aufnahmen lesen
let sammler = new SessionCollector();
export function vergessen() { sammler = new SessionCollector(); letzte = null; }
/** aufnahmen: [{name, data}]; bunde: Schlüsselbunde für BFSK (dort entscheidet erst ihre Prüfsumme, welche Bits die Nachricht sind), der gewählte zuerst; wahl: Werte für
 *  BFSK {bfsk: {bps, f0, f1}, messen, inv, rev} → {nachrichten: [{code, snr, info}], bunde: [k], dateien: [bytes], teile: [Satz], tests, berichte, fehler, leer: [Name]} */
export async function tonLesen(aufnahmen, bunde = [], wahl = {}) {
  const aus = { nachrichten: [], bunde: [], dateien: [], teile: [], tests: [], berichte: [], fehler: [], leer: [] }, beruehrt = new Map();
  const nimm = (itype, nutz, snr) => {
    if (itype === ITYPE_FILE) aus.dateien.push(nutz);
    else if (itype === ITYPE_BUNDLE) aus.bunde.push(bundleParse(fromUtf8(entpacken(nutz, MAX_BUND)), "", true));
    else aus.nachrichten.push({ code: itype === ITYPE_RAW ? b32Encode(nutz) : fromUtf8(nutz), snr });
  };
  const bfsk = async w => {                                          // kein OFDM: zwei Töne?
    try { const messen = wahl.messen !== false, r = bfskLesen(w.x, w.sr, { ...BFSK_STANDARD, ...wahl.bfsk }, messen); if (messen && !r.mess && wahl.verfahren !== "bfsk") return false; const f = await finden(r.cands, bunde, { ...wahl, fehler: messen }); aus.nachrichten.push({ code: f.code, info: `BFSK – ${r.info}` }); return true; }
    catch (e) { if (e.kind === "auth") { aus.fehler.push("BFSK – " + e.message); return true; } return false; }
  };
  const I_AUS_P = { [PTYPE_RAW]: ITYPE_RAW, [PTYPE_TEXT]: ITYPE_TEXT, [PTYPE_BUNDLE]: ITYPE_BUNDLE };
  for (const { name, data } of aufnahmen) {
    const melde = e => aus.fehler.push(`${name}: ${e.message || e}`); let w; try { w = wavLesen(data); } catch (e) { melde(e); continue; }
    const { frames, errs } = ofdmRxAll(w.x, w.sr); errs.forEach(melde);
    if (!frames.length) { if (!errs.length && !await bfsk(w)) aus.leer.push(name); continue; }
    let test = false, live = false;
    for (const fr of frames) {
      try {
        if (fr.ptype === PTYPE_LINK) { if (!live) melde("Das ist eine Direktverbindung – sie lässt sich nur live lesen, nicht als Aufnahme."); live = true; }
        else if (fr.ptype === PTYPE_FOUNTAIN) { const [, st] = sammler.add(fr.payload); st.snr = fr.snr_db; beruehrt.set(st, name); }
        else if (fr.ptype === PTYPE_TEST) test = true;
        else if (fr.ptype === PTYPE_CTRL) { const o = parseCtrl(fr.payload); if (o.typ === "bericht") aus.berichte.push({ name, ...berichtText(o) }); }
        else nimm(I_AUS_P[fr.ptype], fr.payload, fr.snr_db);
      } catch (e) { melde(e); }
    }
    if (test) try { aus.tests.push(auswerten(name, w.x, w.sr)); } catch (e) { melde(e); }
  }
  for (const [st, name] of beruehrt) {
    if (!st.dec.result) { aus.teile.push({ art: ITYPE_NAMES[st.itype], da: st.dec.have, noetig: st.K, fehlen: st.dec.missing() }); continue; }
    if (st.geliefert) continue; st.geliefert = true;
    try { nimm(st.itype, sammler.payload(st), st.snr); } catch (e) { aus.fehler.push(`${name}: ${e.message}`); }
  }
  return aus;
}
export const tonDatei = (trpf, kr) => decryptFile(trpf, kr);
/** Nullen und Einsen → {code, info}; code nimmt „Entschlüsseln“ an */
export async function bitsLesen(bits, bunde, wahl = {}) {
  if (!istBits(bits)) throw new Error("Eingabe-Format „Binär“: nur 0/1 und Leerraum erlaubt (mind. 8 Bits).");
  return finden([["Eingabe", bits, null]], bunde, wahl);
}
export { bitsText, istBits };

// ---------------------------------------------------------------- Kanaltest
const stufeVon = (pid, b) => HAND_STUFEN.findIndex(([p, x]) => p === pid && x === b) + 1;
const empfehlung = r => r && ({ stufe: stufeVon(r.pid, r.b), rate: r.ri, level_db: r.level_db, text: modeText(r), reserve: r.reserve });
export const testTon = () => ({ wav: wavSchreiben(ofdmTestTx(RATE), RATE) });
function auswerten(name, x, sr) {
  const m = ofdmTestRx(x, sr), rec = ofdmRecommend(m);
  return { name, uebersteuert: m.clipped > 0.001, beste: empfehlung(rec.best), bericht: reportFrom(m, rec),
    zeilen: rec.rows.map(r => ({ band: OFDM_PROFILE_DEFS[r.pid][0], level_db: r.level_db, snr: r.snr_db, text: r.b == null ? "" : modeText(r), kbps: r.b == null ? "" : kbpsText(r.pid, r.b, r.ri) })) };
}
function berichtText(o) { const r = reportRec(o); return { beste: r && empfehlung(r) }; }
/** Antwort auf einen Kanaltest: was die Gegenstelle senden soll – mit Gegentest kann sie gleich auch die andere Richtung messen */
export const testAntwort = (bericht, gegentest) => ({ wav: wavSchreiben(gegentest ? ofdmTestTx(RATE, 0.5, bericht) : ctrlSignal(bericht, RATE, 0.5), RATE) });
