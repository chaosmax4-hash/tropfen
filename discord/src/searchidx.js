// Such-Index (Punkt 36): entschlüsselte Nachrichten bleiben dauerhaft durchsuchbar – auch nach einem Neustart und ohne sie
// neu zu entschlüsseln. Gespeichert wird der Index nur verschlüsselt, ein Fach je Schlüsselbund:
//   key  = HKDF-SHA512(SHA-512("Tropfen/suche|" ‖ lp(s1, s2, s3, zusatz)), salt "Tropfen/suche", info "v1|" ‖ id, 32)
//   fach = {v:1, n:B64(nonce24), c:B64(XChaCha20-Poly1305(key, nonce, aad "Tropfen/suche/v1|" ‖ id)(zlib(JSON)))}
// Ohne den passenden Schlüsselbund ist ein Fach unlesbar; wird der Schlüsselbund gelöscht oder geändert, verfällt sein Fach.
import pako from "pako";
import * as T from "./core.js";
import { entpacken } from "./entpacken.js";
import { b64, unb64 } from "./sync.js";

export const MAX_ENTRIES = 20000, MAX_TEXT = 4000;
const DISCORD_EPOCH = 1420070400000n;

export function snowflakeTime(id) { try { return Number((BigInt(id) >> 22n) + DISCORD_EPOCH); } catch { return 0; } }

function keyFor(kr) {
  const ikm = T.sha512(T.cat(T.utf8("Tropfen/suche|"), T.lp(T.nfkc(kr.s1_master), T.nfkc(kr.s2_master), T.nfkc(kr.s3_master),
    T.utf8(kr.s3_zusatzschluessel || ""))));
  return T.hkdf512(ikm, T.utf8("Tropfen/suche"), T.utf8("v1|" + kr.id), 32);
}
const aadFor = kr => T.utf8("Tropfen/suche/v1|" + kr.id);

/** entries: [[cid, mid, t, text], …] -> Fach (JSON-taugliches Objekt) */
export function seal(kr, entries) {
  const nonce = T.randomBytes(24);
  const body = pako.deflate(T.utf8(JSON.stringify(entries)));
  return { v: 1, n: b64(nonce), c: b64(T.xcEnc(body, aadFor(kr), nonce, keyFor(kr))) };
}

/** Fach -> entries, oder null (falscher/geänderter Schlüsselbund, beschädigt) */
export function open(kr, box) {
  try {
    if (!box || box.v !== 1) return null;
    const pt = T.xcDec(unb64(box.c), aadFor(kr), unb64(box.n, 24), keyFor(kr));
    if (!pt) return null;
    const e = JSON.parse(T.fromUtf8(entpacken(pt, 64 << 20)));
    return Array.isArray(e) ? e.filter(x => Array.isArray(x) && x.length === 4 && typeof x[3] === "string") : null;
  } catch { return null; }
}

// ---------- Suche (läuft im Hauptthread auf dem entschlüsselten Index im Speicher) ----------
export const norm = s => (s || "").normalize("NFKC").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");

/** Anfrage: Wörter (alle müssen vorkommen), "genaue Wortgruppe", -ausschließen, kanal:name, von:TT.MM.JJJJ, bis:TT.MM.JJJJ */
export function parseQuery(q) {
  const r = { all: [], not: [], chan: null, from: 0, to: Infinity };
  const toks = (q || "").match(/-?"[^"]*"|\S+/g) || [];
  const day = s => { const m = /^(\d{1,2})\.(\d{1,2})\.(\d{4})$/.exec(s); return m ? new Date(+m[3], +m[2] - 1, +m[1]).getTime() : NaN; };
  for (let t of toks) {
    const neg = t.startsWith("-") && t.length > 1; if (neg) t = t.slice(1);
    const m = /^(kanal|channel|von|from|bis|to):(.+)$/i.exec(t);
    if (m && !neg) {
      const k = m[1].toLowerCase(), v = m[2];
      if (k === "kanal" || k === "channel") { r.chan = norm(v.replace(/^#/, "")); continue; }
      const d = day(v); if (!isNaN(d)) { if (k === "von" || k === "from") r.from = d; else r.to = d + 86400000 - 1; continue; }
    }
    t = norm(t.replace(/^"|"$/g, "")); if (!t) continue;
    (neg ? r.not : r.all).push(t);
  }
  return r;
}

/** entries: Map/Array von {cid, mid, t, text, kid}; chanName(cid) für kanal:; Ergebnis neueste zuerst */
export function search(entries, q, chanName = () => "", limit = 200) {
  const p = parseQuery(q);
  if (!p.all.length && !p.chan && !p.from && p.to === Infinity) return [];
  const out = [];
  for (const e of entries) {
    if (e.t < p.from || e.t > p.to) continue;
    if (p.chan && !norm(chanName(e.cid)).replace(/^#/, "").includes(p.chan)) continue;
    const n = e.n || (e.n = norm(e.text));
    if (p.all.every(w => n.includes(w)) && !p.not.some(w => n.includes(w))) out.push(e);
  }
  const sid = e => String(e.mid).padStart(20, "0");
  out.sort((a, b) => b.t - a.t || (sid(b) > sid(a) ? 1 : sid(b) < sid(a) ? -1 : 0));   // gleiche Zeit: höhere Discord-ID = neuer
  return out.slice(0, limit);
}

/** Ausschnitt um den ersten Treffer, als [vorher, treffer, nachher] */
export function snippet(text, q, width = 120) {
  const p = parseQuery(q), n = norm(text);
  let at = -1, len = 0;
  for (const w of p.all) { const i = n.indexOf(w); if (i >= 0 && (at < 0 || i < at)) { at = i; len = w.length; } }
  if (at < 0 || n.length !== text.length) return [text.slice(0, width) + (text.length > width ? " …" : ""), "", ""];
  const s = Math.max(0, at - Math.floor((width - len) / 2)), e = Math.min(text.length, s + width);
  return [(s > 0 ? "… " : "") + text.slice(s, at), text.slice(at, at + len), text.slice(at + len, e) + (e < text.length ? " …" : "")];
}
