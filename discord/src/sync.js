// Geräte-Sync (wie tropfen/data/sync.py der App 3.9): verschlüsselter Tresor „tropfen-sync.trps“,
// Argon2id(Sync-Passwort) -> XChaCha20-Poly1305, Inhalt zlib(JSON), Zusammenführen: jüngste Änderung je Eintrag gewinnt.
import pako from "pako";
import * as T from "./core.js";
import { entpacken } from "./entpacken.js";

import { schaetzen } from "./staerke.js";
export const FORMAT = "tropfen-sync", VERSION = 2, FILE_NAME = "tropfen-sync.trps";   // 2 = S1 → S2; 1 nur lesen
export const KDF = { t: 3, m: 256 * 1024, p: 1 };          // (3.9.7) 256 MiB (vorher 64), wie die App
// (3.9.7) Obergrenzen für die Werte AUS der Datei, geprüft VOR der Schlüsselableitung (keine 1-GiB-Falle mehr), wie die App
export const KDF_MAX = { t: 6, m: 512 * 1024, p: 4, arbeit: 3 * 256 * 1024 };
export const MIN_SYNC_BITS = 50;                             // (3.9.7) neue Tresore nur mit starkem Sync-Passwort
export function checkNewPassword(pw) {
  const bits = schaetzen(pw || "");
  if (bits < MIN_SYNC_BITS)
    throw new SyncError(`Sync-Passwort zu schwach (geschätzt ${Math.floor(bits)} Bit). Für einen neuen Tresor braucht es mindestens ${MIN_SYNC_BITS} Bit – z. B. 5 zufällige Wörter oder 14 zufällige Zeichen.`, "input");
}
const MAX_BLOB = 8 << 20;
const SKIP = new Set(["erstellt", "pruefsumme", "herkunft", "name"]);

export class SyncError extends Error { constructor(m, kind = "sync") { super(m); this.kind = kind; } }

// --- kanonisches JSON wie Python json.dumps(sort_keys=True, ensure_ascii=False, separators=(",", ":"))
export function canon(v) {
  if (v === null || v === undefined) return "null";
  if (v === true) return "true"; if (v === false) return "false";
  if (typeof v === "number") { if (!Number.isFinite(v)) throw new SyncError("Sync: ungültige Zahl."); return String(v); }
  if (typeof v === "string") return JSON.stringify(v);
  if (Array.isArray(v)) return "[" + v.map(canon).join(",") + "]";
  return "{" + Object.keys(v).sort().map(k => JSON.stringify(k) + ":" + canon(v[k])).join(",") + "}";
}
const canonB = v => T.utf8(canon(v));

export function b64(b) { let s = ""; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768)); return btoa(s); }
export function unb64(s, n) {
  let bin;
  try { if (typeof s !== "string" || !/^[A-Za-z0-9+/]*={0,2}$/.test(s)) throw 0; bin = atob(s); } catch { throw new SyncError("Sync-Datei beschädigt (Base64)."); }
  const o = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) o[i] = bin.charCodeAt(i);
  if (n != null && o.length !== n) throw new SyncError("Sync-Datei beschädigt (Länge).");
  return o;
}

function key(password, salt, t, m, p) {
  if (!password) throw new SyncError("Bitte ein Sync-Passwort angeben (auf allen Geräten dasselbe).", "input");
  return T.argon2id(T.utf8(password.normalize("NFKC")), salt, t, m, p, 32);
}

// Version 2 (wie sync.py): EINE Argon2id-Ableitung → k2 (S2) und k1 (S1); zuerst das echte S1 für Daten, dann S2
function keys2(password, salt, t, m, p) {
  const k = key(password, salt, t, m, p);
  return [T.hkdf512(k, salt, T.utf8("Tropfen/sync2/S2"), 32), T.hkdf512(k, salt, T.utf8("Tropfen/sync2/S1"), 32)];
}
export function seal(state, password, opts = {}) {
  const salt = opts.salt || T.randomBytes(16), nonce = opts.nonce || T.randomBytes(24);
  const t = opts.t || KDF.t, m = opts.m || KDF.m, p = opts.p || KDF.p;
  const head = { format: FORMAT, v: VERSION, kdf: "argon2id", t, m, p, salt: b64(salt) };
  const [k2, k1] = keys2(password, salt, t, m, p);
  const inner = new T.S1Daten(k1, T.utf8("Tropfen/sync2")).verschluesseln(pako.deflate(canonB(state), { level: 9 }), nonce);
  const ct = T.xcEnc(inner, canonB(head), nonce, k2);
  return T.utf8(canon({ ...head, nonce: b64(nonce), ct: b64(ct) }) + "\n");
}

export function unseal(blob, password) {
  if (blob.length > MAX_BLOB) throw new SyncError("Sync-Datei ist zu groß.");
  let o;
  try { o = JSON.parse(T.fromUtf8(blob).replace(/^﻿/, "")); } catch { throw new SyncError("Das ist keine Tropfen-Sync-Datei.", "input"); }
  if (!o || typeof o !== "object" || o.format !== FORMAT) throw new SyncError("Das ist keine Tropfen-Sync-Datei.", "input");
  if ((o.v !== 1 && o.v !== VERSION) || o.kdf !== "argon2id") throw new SyncError(`Sync-Datei-Version ${o.v} wird nicht unterstützt – Tropfen aktualisieren.`);
  const { t, m, p } = o, int = x => Number.isInteger(x);
  if (!(int(t) && int(m) && int(p) && t >= 1 && t <= KDF_MAX.t && m >= 8192 && m <= KDF_MAX.m && p >= 1 && p <= KDF_MAX.p && t * m <= KDF_MAX.arbeit))
    throw new SyncError("Sync-Datei: ungültige Schlüssel-Parameter.");
  const head = { format: o.format, v: o.v, kdf: o.kdf, t, m, p, salt: o.salt };
  const salt = unb64(o.salt, 16), nonce = unb64(o.nonce, 24), ct = unb64(o.ct);
  let raw;
  if (o.v === 1) raw = T.xcDec(ct, canonB(head), nonce, key(password, salt, t, m, p));          // alt: nur S2
  else {                                                                                          // S2, dann S1
    const [k2, k1] = keys2(password, salt, t, m, p);
    raw = T.xcDec(ct, canonB(head), nonce, k2);
    if (raw) raw = new T.S1Daten(k1, T.utf8("Tropfen/sync2")).entschluesseln(raw, nonce);
  }
  if (!raw) throw new SyncError("Falsches Sync-Passwort (oder die Sync-Datei wurde verändert).", "key");
  let st;
  try { st = JSON.parse(T.fromUtf8(entpacken(raw, 8 * MAX_BLOB))); } catch { throw new SyncError("Sync-Inhalt beschädigt."); }
  return checkState(st);
}

// --- Inhalt
export const empty = () => ({ items: {} });
export function cleanName(name) {
  let n = String(name || "").replace(/[\x00-\x1f\x7f]/g, "").trim().replace(/\s+/g, " ");
  n = Array.from(n).slice(0, 60).join("");
  if (!n) throw new SyncError("Bitte einen Namen angeben.", "input");
  return n;
}
export const itemId = name => "bund:" + T.hex(T.sha256(T.utf8(cleanName(name).toLowerCase()))).slice(0, 16);
export function contentHash(bund) {
  const o = {}; for (const k of Object.keys(bund)) if (!SKIP.has(k)) o[k] = bund[k];
  return T.hex(T.sha256(canonB(o))).slice(0, 16);
}
// Unterschriften (signaturen.js) als eigene Art von Einträgen, wie sync.py: „unterschrift:ich“ und je bekannter eine
const U_ICH = "unterschrift:ich", uId = pk => "unterschrift:" + T.hex(T.sha256(T.utf8(pk))).slice(0, 16), uHash = it => T.hex(T.sha256(canonB({ name: it.name, wert: it.wert }))).slice(0, 16);
function uWert(id, name, w) {
  if (!w || typeof w !== "object") return null;
  if (id === U_ICH) return /^[A-Za-z0-9+/]{43}=$/.test(w.geheim) && Number.isInteger(w.seit) && w.seit >= 0 && w.seit <= T_MAX ? { geheim: w.geheim, seit: w.seit } : null;
  let rein; try { rein = cleanName(name); } catch { return null; }
  return /^[0-9a-f]{64}$/.test(w.pk) && uId(w.pk) === id && rein === name && typeof w.verglichen === "boolean" ? { pk: w.pk, verglichen: w.verglichen } : null;
}
function validBund(b) { try { T.bundleParse(JSON.stringify(b)); return true; } catch { return false; } }

export function checkState(st) {
  if (!st || typeof st !== "object" || !st.items || typeof st.items !== "object") throw new SyncError("Sync-Inhalt ungültig.");
  const out = {};
  for (const [id, it] of Object.entries(st.items)) {
    if (!it || (it.k !== "bund" && it.k !== "unterschrift") || (it.k === "unterschrift") !== id.startsWith("unterschrift:") || !Number.isInteger(it.t) || it.t < 0 || it.t > T_MAX || typeof it.dev !== "string" || typeof it.name !== "string") continue;
    if (it.del === true) { out[id] = { k: it.k, name: it.name, t: it.t, dev: it.dev, del: true }; continue; }
    if (it.k === "unterschrift") { const wert = uWert(id, it.name, it.wert); if (wert) out[id] = { k: "unterschrift", name: it.name, wert, t: it.t, dev: it.dev, del: false }; continue; }
    if (!validBund(it.bund)) continue;
    out[id] = { k: "bund", name: it.name, bund: it.bund, t: it.t, dev: it.dev, del: false };
  }
  return { items: out };
}
const newer = (a, b) => a.t !== b.t ? a.t > b.t : a.dev > b.dev;
export const T_MAX = 253402300799999;                    // 9999-12-31 23:59:59.999 UTC (wie sync.py)
/** (3.9.7, Grok C-30) Zeit einer eigenen Änderung/Löschung: mindestens „zuletzt abgeglichene Fassung + 1“ (hybride Uhr) –
 *  sonst gewann ein Gerät mit vorgehender Uhr jeden Abgleich (Begründung: sync.py _zeit_nach). */
export function zeitNach(now, k) {
  let t = now;
  if (k && Number.isInteger(k.t)) t = Math.max(t, k.t + 1);
  return Math.min(t, T_MAX);
}
export function merge(...states) {
  const out = {};
  for (const st of states) for (const [id, it] of Object.entries(st.items)) if (!out[id] || newer(it, out[id])) out[id] = it;
  return { items: out };
}

/** (3.9.7) Schlüsselbunde, die seit dem letzten Abgleich hier UND auf einem anderen Gerät geändert wurden: [[Name, unterlegene fremde Fassung oder
 *  null, wenn die hiesige unterliegt]] – wie sync.konflikte in der App */
export function konflikte(local, remote, dev) {
  const aus = [];
  for (const [id, hier] of Object.entries(local.items)) {
    if (hier.k !== "bund" || hier.del) continue;
    const k = dev.known[id], wie = it => k && it.t === k.t && it.dev === k.dev; if (wie(hier)) continue;
    let dort = null; for (const st of remote) { const it = st.items[id]; if (it && !it.del && !wie(it) && (!dort || newer(it, dort))) dort = it; }
    if (!dort || contentHash(dort.bund) === contentHash(hier.bund)) continue;
    aus.push([hier.name, newer(hier, dort) ? krAusBund({ ...dort.bund, name: cleanName(dort.name) }, null, neueId) : null]);
  }
  return aus;
}
/** Satz für die Oberfläche oder "" */
export function beideSatz(namen, fill) {
  if (!namen || !namen.length) return "";
  const wer = "„" + namen.slice(0, 5).join("“, „") + "“" + (namen.length > 5 ? " …" : "");
  return " " + (namen.length === 1 ? fill("{0} wurde auf zwei Geräten geändert. Es gilt die neuere Fassung, die andere liegt noch 30 Tage im Papierkorb.", wer)
    : fill("{0} wurden auf zwei Geräten geändert. Es gilt jeweils die neuere Fassung, die anderen liegen noch 30 Tage im Papierkorb.", wer));
}

// --- Plugin-Schlüsselbunde <-> Sync-Einträge.  dev = {dev, known:{id:{t,dev,h,name,del}}}
export function newDevice() { return { dev: T.hex(T.randomBytes(8)), known: {} }; }

/** Schlüsselbund-Objekt (wie die App speichert) zu einem Plugin-Bund – unverändert übernommene Bunde behalten ihr Original */
export function bundOf(kr) {
  if (kr._bund && kr._bundPw === T.pruefwert(kr)) return { ...kr._bund, name: cleanName(kr.name) };   // (E4) interner Prüfwert
  const b = JSON.parse(T.bundleToJson({ ...kr, name: cleanName(kr.name) }));
  delete b.pruefsumme;
  return b;
}

/** sig: {ich, bekannt} aus signaturen.js; null = dieses Gerät kann sie gerade nicht lesen, dann gilt nichts davon als gelöscht */
export function localState(keyrings, dev, now = Date.now(), sig = null) {
  const items = {}, seen = new Set();
  for (const kr of keyrings) {
    let name; try { name = cleanName(kr.name); } catch { continue; }
    const b = bundOf(kr), id = itemId(name), h = contentHash(b), k = dev.known[id];
    seen.add(id);
    items[id] = k && k.h === h && !k.del ? { k: "bund", name, bund: b, t: k.t, dev: k.dev, del: false }
                                         : { k: "bund", name, bund: b, t: zeitNach(now, k), dev: dev.dev, del: false };
  }
  if (sig) {
    const alle = Object.entries(sig.bekannt).map(([pk, x]) => [uId(pk), { name: x.name, wert: { pk, verglichen: x.verglichen } }]);
    if (sig.ich) alle.push([U_ICH, { name: "ich", wert: { geheim: sig.ich.geheim, seit: sig.ich.seit } }]);
    for (const [id, x] of alle) {
      const k = dev.known[id], gleich = k && !k.del && k.h === uHash(x); seen.add(id);
      items[id] = { k: "unterschrift", ...x, t: gleich ? k.t : zeitNach(now, k), dev: gleich ? k.dev : dev.dev, del: false };
    }
  }
  for (const [id, k] of Object.entries(dev.known)) {
    if (seen.has(id)) continue;
    if (id.startsWith("unterschrift:")) { if (sig) items[id] = { k: "unterschrift", name: k.name || "?", t: k.del ? k.t : zeitNach(now, k), dev: k.del ? k.dev : dev.dev, del: true }; continue; }
    items[id] = k.del ? { k: "bund", name: k.name || "?", t: k.t, dev: k.dev, del: true }
                      : { k: "bund", name: k.name || "?", t: zeitNach(now, k), dev: dev.dev, del: true };
  }
  return { items };
}

/** Schlüsselbund-JSON (mit name) -> Plugin-Bund; cur: der bisherige mit diesem Namen (Kennung bleibt, Fingerabdruck, wenn er noch gilt) */
function krAusBund(b, cur, newId) {
  const kr = T.bundleParse(JSON.stringify(b), b.name); delete kr.warn;
  kr.id = cur ? cur.id : newId(); kr._bund = b; kr._bundPw = T.pruefwert(kr);
  if (cur && cur.fpv === T.FP_VERSION && T.pruefwert(cur) === kr._bundPw) { kr.fingerabdruck = cur.fingerabdruck; kr.fpv = cur.fpv; }
  return kr;
}
const neueId = () => T.hex(T.randomBytes(6));

/** (3.9.7) Was brächte eine ältere Fassung des Tresors zurück? {fehlt: [Schlüsselbund], anders: [Schlüsselbund mit der jetzigen Kennung], gleich: n} */
export function fassung(state, keyrings) {
  const hier = new Map(), aus = { fehlt: [], anders: [], gleich: 0 }; for (const kr of keyrings) { try { hier.set(itemId(kr.name), kr); } catch {} }
  for (const [id, it] of Object.entries(state.items)) {
    if (it.del || it.k !== "bund") continue;
    const b = { ...it.bund, name: cleanName(it.name) }, cur = hier.get(id); delete b.pruefsumme;
    if (cur && contentHash(bundOf(cur)) === contentHash(b)) aus.gleich++; else aus[cur ? "anders" : "fehlt"].push(krAusBund(b, cur, neueId));
  }
  return aus;
}

/** Zusammengeführten Zustand auf die Plugin-Schlüsselbunde anwenden -> {keyrings, sig, stats} (dev.known wird aktualisiert) */
export function applyState(state, keyrings, dev, newId = neueId, sig = null) {
  const byId = new Map(); for (const kr of keyrings) { try { byId.set(itemId(kr.name), kr); } catch {} }
  const stats = { neu: 0, geaendert: 0, geloescht: 0 };
  let out = keyrings.slice(); const us = sig && { ich: sig.ich, bekannt: { ...sig.bekannt } };
  for (const [id, it] of Object.entries(state.items)) {
    if (it.k === "unterschrift") {
      if (!us) continue;
      if (id === U_ICH) us.ich = it.del ? null : { geheim: it.wert.geheim, seit: it.wert.seit };
      else if (it.del) { for (const pk of Object.keys(us.bekannt)) if (uId(pk) === id) delete us.bekannt[pk]; } else us.bekannt[it.wert.pk] = { name: it.name, verglichen: it.wert.verglichen };
      dev.known[id] = { t: it.t, dev: it.dev, h: it.del ? null : uHash(it), name: it.name, del: !!it.del }; continue;
    }
    const cur = byId.get(id);
    if (it.del) {
      if (cur) { out = out.filter(x => x !== cur); stats.geloescht++; }
      dev.known[id] = { t: it.t, dev: it.dev, h: null, name: it.name, del: true };
      continue;
    }
    const b = { ...it.bund, name: cleanName(it.name) }, h = contentHash(b);
    if (!(cur && contentHash(bundOf(cur)) === h && cur.name === b.name)) {
      const kr = krAusBund(b, cur, newId);
      out = cur ? out.map(x => x === cur ? kr : x) : out.concat(kr);
      stats[cur ? "geaendert" : "neu"]++;
    }
    dev.known[id] = { t: it.t, dev: it.dev, h, name: it.name, del: false };
  }
  return { keyrings: out, sig: us, stats };
}

export function sameState(a, b) { return canon(a) === canon(b); }
