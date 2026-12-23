// Einmal-QR mit Schlüsselbund (Punkt 34) – gleiches Format wie tropfen/data/qrbund.py der App (siehe dort).
import pako from "pako";
import * as T from "./core.js";
import { canon } from "./sync.js";

export const URL_PREFIX = "https://chaosmax4-hash.github.io/tropfen/#qr1=", MARK = "#qr1=";
const CODE_ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789", CODE_LEN = 12, KDF = [3, 64 * 1024, 1];

export class QRError extends Error { constructor(m, kind = "qr") { super(m); this.kind = kind; } }

function b64u(b) { let s = ""; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768)); return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }
function unb64u(s) {
  s = String(s).replace(/\s+/g, "").replace(/-/g, "+").replace(/_/g, "/"); s += "=".repeat((4 - s.length % 4) % 4);
  const bin = atob(s), o = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) o[i] = bin.charCodeAt(i); return o;
}
const canonB = o => T.utf8(canon(o));

export function newCode() {
  const c = Array.from(T.randomBytes(CODE_LEN), x => CODE_ALPHA[x % 32]).join("");
  return c.match(/.{4}/g).join("-");
}
// (3.9.7, Grok C-09) nur A–Z und 0–9 (Leerzeichen/Striche fallen weg); andere Zeichen sind ein Fehler – früher fielen
// sie still weg und verschiedene Codes gaben denselben Schlüssel
export function normCode(c) {
  const n = (c || "").normalize("NFKC").toUpperCase().replace(/[\s\-_.]/g, "");
  if (/[^A-Z0-9]/.test(n)) throw new QRError("Der Code besteht nur aus Buchstaben A–Z und Ziffern – bitte genau so eingeben, wie er beim Absender steht.", "code");
  return n;
}
// Version 2: EINE Argon2id-Ableitung → k2 (S2) und k1 (S1) – wie qrbund.py
function keys(code, salt) {
  const c = normCode(code);
  if (c.length !== CODE_LEN) throw new QRError("Der Code zum QR hat 12 Zeichen – bitte ganz eingeben.", "code");
  const k = T.argon2id(T.utf8(c), salt, KDF[0], KDF[1], KDF[2], 32);
  return [T.hkdf512(k, salt, T.utf8("Tropfen/qr2/S2"), 32), T.hkdf512(k, salt, T.utf8("Tropfen/qr2/S1"), 32)];
}
const randHex = n => T.hex(T.randomBytes(n));

// (3.9.7, Grok A8) IMMER mit Code – ohne Code stand der Schlüsselbund lesbar im QR. Zuerst S1 (echt, für Daten), dann S2.
export function make(bund, minutes = 15, code = "", now = Date.now() / 1000) {
  minutes = Math.max(1, Math.min(24 * 60, minutes));
  const id = randHex(12), exp = Math.floor(now + minutes * 60);
  code = code || newCode();
  const salt = T.randomBytes(16), nonce = T.randomBytes(24), [k2, k1] = keys(code, salt);
  const inner = new T.S1Daten(k1, T.utf8("Tropfen/qr2")).verschluesseln(pako.deflate(canonB(bund), { level: 9 }), nonce);
  const ct = T.xcEnc(inner, T.utf8(`Tropfen/qr2|${id}|${exp}`), nonce, k2);
  const body = { v: 2, id, exp, s: b64u(salt), n: b64u(nonce), c: b64u(ct) };
  return { text: URL_PREFIX + b64u(pako.deflate(canonB(body), { level: 9 })), id, exp, code };
}

export const looksLike = t => typeof t === "string" && (t.includes(MARK) || /^\s*tropfen-qr1:/i.test(t));

export function peek(text) {
  let t = String(text || "").trim();
  if (t.includes(MARK)) t = t.split(MARK)[1]; else if (/^tropfen-qr1:/i.test(t)) t = t.slice(t.indexOf(":") + 1); else throw new QRError("Das ist kein Tropfen-QR.");
  t = t.split("&")[0];
  let body;
  try {
    const raw = unb64u(t); if (raw.length > 64 << 10) throw 0;
    const out = pako.inflate(raw); if (out.length > 256 << 10) throw 0;
    body = JSON.parse(T.fromUtf8(out));
  } catch { throw new QRError("Tropfen-QR beschädigt oder unvollständig."); }
  if (body && body.v === 1) throw new QRError("Dieser QR kommt von einer älteren Tropfen-Version – beim Absender Tropfen aktualisieren und einen neuen QR zeigen lassen.");
  if (!body || body.v !== 2 || typeof body.id !== "string" || !Number.isInteger(body.exp) || !["s", "n", "c"].every(k => typeof body[k] === "string"))
    throw new QRError("Tropfen-QR: unbekannte Version – Tropfen aktualisieren.");
  return { id: body.id, exp: body.exp, needsCode: true, body };
}

export function open(text, code = "", used = [], now = Date.now() / 1000) {
  const h = peek(text), body = h.body;
  if (used.includes(h.id)) throw new QRError("Dieser QR wurde auf diesem Gerät schon benutzt (jeder Einmal-QR gilt nur einmal).", "used");
  if (now > h.exp) throw new QRError("Dieser QR ist abgelaufen – bitte beim Absender einen neuen zeigen lassen.", "expired");
  let b;
  if (!code) throw new QRError("Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.", "code");
  let pt = null;
  try {
    const nonce = unb64u(body.n), [k2, k1] = keys(code, unb64u(body.s));
    pt = T.xcDec(unb64u(body.c), T.utf8(`Tropfen/qr2|${body.id}|${body.exp}`), nonce, k2);              // S2
    if (pt) pt = new T.S1Daten(k1, T.utf8("Tropfen/qr2")).entschluesseln(pt, nonce);                   // S1
  } catch (e) { if (e instanceof QRError) throw e; pt = null; }
  if (!pt) throw new QRError("Code falsch (oder der QR wurde verändert).", "code");
  try { const raw = pako.inflate(pt); if (raw.length > 256 << 10) throw 0; b = JSON.parse(T.fromUtf8(raw)); } catch { throw new QRError("Tropfen-QR: Inhalt ungültig."); }
  if (!b || typeof b !== "object" || Array.isArray(b)) throw new QRError("Tropfen-QR: Inhalt ungültig.");
  return { id: h.id, bund: b };
}
