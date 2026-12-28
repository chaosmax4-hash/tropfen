// (3.9.7) Angaben, die verschlüsselt mit in einer Nachricht oder Datei stecken: Ablauf, „nur einmal öffnen“ und Notiz – byte-genau wie
// tropfen/core/angaben.py (dort steht auch, was das kann und was nicht: Es ist eine Absprache, kein Schloss).
import { cat, hex, hkdf512, S1Daten, sha256, sha512, TropfenError, utf8 } from "./core.js";
export const LAENGE = 8, NOTIZ_MAX = 2000;
const CTX = "Tropfen-Angaben/1/", TAG = 86400, LEER = new Uint8Array(0);
/** Auswahl in allen Oberflächen: Name -> Sekunden (0 = ohne, -1 = nur einmal) */
export const GUELTIG = { "immer": 0, "1 Stunde": 3600, "1 Tag": TAG, "1 Woche": 7 * TAG, "30 Tage": 30 * TAG, "nur einmal öffnen": -1 };

/** Geprüfte Angaben ({} = keine) */
export function neu(bis = 0, einmal = false, notiz = "", jetzt = Date.now()) {
  const aus = {}; notiz = (notiz || "").trim();
  if (bis) {
    if (!Number.isSafeInteger(bis) || bis < 0 || bis >= 2 ** 48) throw new TropfenError("Dieses Ablaufdatum geht nicht.", "input");
    if (bis <= jetzt) throw new TropfenError("Das Ablaufdatum ist schon vorbei – bitte ein späteres nehmen.", "input");
    aus.bis = bis;
  }
  if (einmal) aus.einmal = 1;
  if (Array.from(notiz).length > NOTIZ_MAX) throw new TropfenError(`Die Notiz ist zu lang (höchstens ${NOTIZ_MAX} Zeichen).`, "input");
  if (notiz) aus.notiz = notiz;
  return aus;
}
/** Angaben zu einem Eintrag aus GUELTIG */
export function ausWahl(name, notiz = "", jetzt = Date.now()) {
  const s = GUELTIG[name] || 0;
  return neu(s > 0 ? Math.floor(jetzt + s * 1000) : 0, s < 0, notiz, jetzt);
}
/** Aus den Metadaten einer Datei. Unbrauchbares gilt als nicht da. */
export function ausMeta(m) {
  const aus = {};
  if (Number.isSafeInteger(m.bis) && m.bis > 0 && m.bis < 2 ** 48) aus.bis = m.bis;
  if (m.einmal === 1) aus.einmal = 1;
  if (typeof m.notiz === "string" && m.notiz.trim()) aus.notiz = Array.from(m.notiz.trim()).slice(0, NOTIZ_MAX).join("");
  return aus;
}
const s1Fuer = (root1, c1) => { const h = sha512(utf8(c1)); return [new S1Daten(hkdf512(root1, h, utf8(CTX + "S1"), 32), utf8(CTX + "S1")), h.subarray(0, 16)]; };
/** [die 8 Byte im Klartext (für die Unterschrift), dieselben durch S1 geschickt] – beide leer, wenn es keine Angaben gibt */
export function inNachricht(a, c1, root1) {
  if (!a || !(a.bis || a.einmal)) return [LEER, LEER];
  const roh = new Uint8Array(8); if (a.einmal) roh[1] = 1;
  for (let i = 7, x = a.bis || 0; i > 1; i--) { roh[i] = x % 256; x = Math.floor(x / 256); }
  const [s1, ab] = s1Fuer(root1, c1);
  return [roh, s1.verschluesseln(roh, ab)];
}
/** [die 8 Byte im Klartext, Angaben] */
export function ausNachricht(block, c1, root1) {
  const [s1, ab] = s1Fuer(root1, c1), roh = s1.entschluesseln(block, ab), aus = {}, bis = roh.subarray(2).reduce((x, y) => x * 256 + y, 0);
  if (roh[0] || roh[1] & ~1) throw new TropfenError("Diese Nachricht hat Angaben, die dieses Tropfen nicht kennt (neueres Tropfen nötig).");
  if (bis) aus.bis = bis;
  if (roh[1] & 1) aus.einmal = 1;
  return [roh, aus];
}
/** Woran Tropfen eine Einmal-Nachricht oder -Datei wiedererkennt. Verrät nichts über den Inhalt. */
export const kennung = nonce => hex(sha256(cat(utf8(CTX + "Kennung|"), nonce))).slice(0, 32);
const zwei = n => String(n).padStart(2, "0");
export function datum(ms) { const d = new Date(ms); return `${zwei(d.getDate())}.${zwei(d.getMonth() + 1)}.${d.getFullYear()} ${zwei(d.getHours())}:${zwei(d.getMinutes())}`; }
export const SCHON = datei => datei ? "Diese Datei ließ sich nur einmal öffnen, und das ist auf diesem Gerät schon geschehen." : "Diese Nachricht ließ sich nur einmal öffnen, und das ist auf diesem Gerät schon geschehen.";
/** Wirft (kind „verfallen“), wenn die Frist vorbei ist. Ob eine Einmal-Nachricht hier schon offen war, prüft einmal.js. */
export function pruefen(a, datei = false, jetzt = Date.now()) {
  if (a.bis && jetzt >= a.bis) throw new TropfenError(datei ? `Diese Datei ist am ${datum(a.bis)} abgelaufen. Tropfen öffnet sie nicht mehr.` : `Diese Nachricht ist am ${datum(a.bis)} abgelaufen. Tropfen öffnet sie nicht mehr.`, "verfallen");
}
