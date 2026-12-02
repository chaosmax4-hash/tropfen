// Einmal-QR mit Schlüsselbund (Punkt 34) – gleiches Format wie tropfen/data/qrbund.py der App (siehe dort).
import pako from "pako";
import * as T from "./core.js";
import { canon } from "./sync.js";

export const URL_PREFIX = "https://chaosmax4-hash.github.io/tropfen/#qr1=", MARK = "#qr1=";
const CODE_ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789", KDF = [3, 64 * 1024, 1];

export class QRError extends Error { constructor(m, kind = "qr") { super(m); this.kind = kind; } }

function b64u(b) { let s = ""; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768)); return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); }
function unb64u(s) {
  s = String(s).replace(/\s+/g, "").replace(/-/g, "+").replace(/_/g, "/"); s += "=".repeat((4 - s.length % 4) % 4);
  const bin = atob(s), o = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) o[i] = bin.charCodeAt(i); return o;
}
const canonB = o => T.utf8(canon(o));

export function newCode() {
  const r = T.randomBytes(8); let c = ""; for (const x of r) c += CODE_ALPHA[x % 32];
  return c.slice(0, 4) + "-" + c.slice(4);
}
export const normCode = c => (c || "").normalize("NFKC").toUpperCase().replace(/[^\p{L}\p{N}]/gu, "");
function key(code, salt) {
  const c = normCode(code);
  if (c.length < 6) throw new QRError("Bitte den Code zum QR eingeben (8 Zeichen).", "code");
  return T.argon2id(T.utf8(c.replace(/[^\x00-\x7f]/g, "")), salt, KDF[0], KDF[1], KDF[2], 32);
}
const randHex = n => T.hex(T.randomBytes(n));

export function make(bund, minutes = 15, code = "", now = Date.now() / 1000) {
  minutes = Math.max(1, Math.min(24 * 60, minutes));
  const id = randHex(12), exp = Math.floor(now + minutes * 60);
  let body;
  if (code) {
    const salt = T.randomBytes(16), nonce = T.randomBytes(24);
    const ct = T.xcEnc(pako.deflate(canonB(bund), { level: 9 }), T.utf8(`Tropfen/qr1|${id}|${exp}`), nonce, key(code, salt));
    body = { v: 1, id, exp, s: b64u(salt), n: b64u(nonce), c: b64u(ct) };
  } else body = { v: 1, id, exp, b: bund };
  return { text: URL_PREFIX + b64u(pako.deflate(canonB(body), { level: 9 })), id, exp, code: code || "" };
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
  if (!body || body.v !== 1 || typeof body.id !== "string" || !Number.isInteger(body.exp)) throw new QRError("Tropfen-QR: unbekannte Version – Tropfen aktualisieren.");
  return { id: body.id, exp: body.exp, needsCode: "c" in body, body };
}

export function open(text, code = "", used = [], now = Date.now() / 1000) {
  const h = peek(text), body = h.body;
  if (used.includes(h.id)) throw new QRError("Dieser QR wurde auf diesem Gerät schon benutzt (jeder Einmal-QR gilt nur einmal).", "used");
  if (now > h.exp) throw new QRError("Dieser QR ist abgelaufen – bitte beim Absender einen neuen zeigen lassen.", "expired");
  let b;
  if (h.needsCode) {
    if (!code) throw new QRError("Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.", "code");
    let pt = null;
    try { pt = T.xcDec(unb64u(body.c), T.utf8(`Tropfen/qr1|${body.id}|${body.exp}`), unb64u(body.n), key(code, unb64u(body.s))); }
    catch (e) { if (e instanceof QRError) throw e; pt = null; }
    if (!pt) throw new QRError("Code falsch (oder der QR wurde verändert).", "code");
    try { b = JSON.parse(T.fromUtf8(pako.inflate(pt))); } catch { throw new QRError("Tropfen-QR: Inhalt ungültig."); }
  } else b = body.b;
  if (!b || typeof b !== "object" || Array.isArray(b)) throw new QRError("Tropfen-QR: Inhalt ungültig.");
  return { id: h.id, bund: b };
}
