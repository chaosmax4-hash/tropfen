// Unterschriften für Nachrichten und Dateien (Ed25519) – Rechenteil, byte-genau wie tropfen/core/signatur.py (dort steht, was genau unterschrieben
// wird, warum die Unterschrift nur in EINEM Schlüsselbund gilt, und was sie nicht kann). Die eigene und die bekannten: signaturen.js.
import { cat, edPk, edSign, edVerify, hex, hkdf512, S1Daten, sha512, unhex } from "./core.js";
const u = s => new TextEncoder().encode(s), leer = new Uint8Array(0), CTX = "Tropfen-Unterschrift/1/";
export const LAENGE = 6 + 32 + 64, NACHRICHT = "Nachricht", DATEI = "Datei";
export const SIEGEL = Uint8Array.of(0x54, 0x52, 0x50, 0x53, 1), SIEGEL_LAENGE = SIEGEL.length + LAENGE;      // letzter Block einer unterschriebenen Datei: „TRPS“ | 01 | Unterschrift
export const istSiegel = p => !!p && p.length === SIEGEL_LAENGE && SIEGEL.every((x, i) => p[i] === x);
const roh = g => typeof g === "string" ? Uint8Array.from(atob(g), c => c.charCodeAt(0)) : g;                 // geheim: Base64-Text oder 32 Bytes

export const oeffentlich = geheim => hex(edPk(roh(geheim)));
/** Zum Vergleichen am Telefon: 24 Zeichen in Vierergruppen (96 Bit) */
export const kennung = pk => hex(sha512(cat(u(CTX + "Kennung|"), unhex(pk))).subarray(0, 12)).toUpperCase().match(/.{4}/g).join("-");
/** root2: Wurzel S2 (langsam gerechnet, hängt an Master S1 und S2); s3Geheim: nur bei Stufe 3 und Dateien */
export const bindung = (root2, s3Geheim) => hkdf512(cat(root2, s3Geheim || leer), leer, u(CTX + "Bindung|" + (s3Geheim ? "3" : "2")), 32);
const satz = (art, bind, zeit, inhalt) => cat(u(CTX + art), Uint8Array.of(0), bind, zeit, inhalt);

export function unterschreiben(geheim, art, bind, inhalt, zeit = Date.now()) {
  const g = roh(geheim), z = new Uint8Array(6); let x = Math.min(Math.max(0, zeit), 2 ** 48 - 1);
  for (let i = 5; i >= 0; i--) { z[i] = x % 256; x = Math.floor(x / 256); }
  return cat(z, edPk(g), edSign(satz(art, bind, z, inhalt), g));
}
/** -> {pk (hex), kennung, zeit (ms), ok}. ok false: verändert, von einem anderen Schlüsselbund übernommen oder nicht von diesem Absender */
export function pruefen(block, art, bind, inhalt) {
  if (block.length !== LAENGE) throw new Error("Unterschrift: Länge stimmt nicht");
  const z = block.subarray(0, 6), pk = block.subarray(6, 38);
  return { pk: hex(pk), kennung: kennung(hex(pk)), zeit: z.reduce((a, b) => a * 256 + b, 0), ok: edVerify(satz(art, bind, z, inhalt), pk, block.subarray(38)) };
}
const nachricht = (root1, c1) => { const h = sha512(u(c1)); return [h, new S1Daten(hkdf512(root1, h, u(CTX + "S1"), 32), u(CTX + "S1"))]; };
/** Unterschrift zu einem S1-Text, schon durch S1 geschickt – so kommt sie mit in den S2-Umschlag */
export function inNachricht(geheim, c1, root1, bind, zeit, angaben = leer) { const [h, s1] = nachricht(root1, c1); return s1.verschluesseln(unterschreiben(geheim, NACHRICHT, bind, cat(h, angaben), zeit), h.subarray(0, 16)); }
export function ausNachricht(block, c1, root1, bind, angaben = leer) { const [h, s1] = nachricht(root1, c1); return pruefen(s1.entschluesseln(block, h.subarray(0, 16)), NACHRICHT, bind, cat(h, angaben)); }
