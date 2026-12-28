// Eine .trpf in Teile fester Größe aufteilen und wieder zusammensetzen (3.9.7) – Format und Regeln wie tropfen/core/teile.py der App:
//   Teil = Kopf (48) | Ausschnitt | SHA-256(Ausschnitt | Kopf)[0:16]
//   Kopf = "TRPT" | 1 0 0 0 | Kennung (8) | Nummer u32 (ab 1) | Anzahl u32 | Länge der ganzen Datei u64 | Stelle u64 | Länge dieses Teils u64
import { cat, eq, randomBytes, sha256, Sha256 } from "./core.js";
import { anfang, GROSS, laenge as lang, Quelle } from "./quelle.js";

export const KOPF = 48, ENDE = 16, MAX_TEILE = 9999;
/** SHA-256 über viele Megabyte rechnet der Browser selbst am schnellsten; ohne sichere Verbindung (http) der eigene Rechenkern */
const summe = async (a, b) => {
  if (a.size !== undefined && a.size > GROSS) { const h = new Sha256(), q = new Quelle(a); for (let ab = 0; ab < a.size; ab += 4 << 20) h.update(await q.lesen(ab, 4 << 20)); return h.update(b).digest().slice(0, ENDE); }
  const x = cat(a.size === undefined ? a : new Uint8Array(await a.arrayBuffer()), b), s = globalThis.crypto && crypto.subtle; return (s ? new Uint8Array(await s.digest("SHA-256", x)) : sha256(x)).slice(0, ENDE);
};
const stueck = (b, a, e) => (b.size === undefined ? b.subarray(a, e) : b.slice(a, e));
const MAGIC = [0x54, 0x52, 0x50, 0x54];
/** Höchstgröße einer Datei: Wert → Aufschrift (dieselbe Auswahl wie in der App) */
export const GROESSEN = { 0: "nein", 18: "je 18 MB (E-Mail)", 20: "je 20 MB (Discord)", 50: "je 50 MB (Discord mit Nitro Basic)", 100: "je 100 MB",
  1000: "je 1000 MB (Discord mit Nitro)", 4000: "je 4 GB (USB-Stick mit FAT32)" };
/** So viel darf bei Discord eine Datei haben (Stand Dezember 2026: ohne Nitro 20 MB, Nitro Basic 50 MB, Nitro 1 GB; Server mit Boost-Stufe 2: 50 MB, Stufe 3:
 *  100 MB – es zählt das größere). In Millionen Byte, etwas weniger als erlaubt. */
export const discordGrenze = (premium, boost) => Math.max(premium === 3 ? 50 : premium > 0 ? 1000 : 20, boost >= 3 ? 100 : boost === 2 ? 50 : 0) * 1e6;

export const istTeil = b => b.length >= KOPF && MAGIC.every((x, i) => b[i] === x);
/** Dateiname eines Teils? (nur ein Hinweis – es zählt der Kopf; Discord ersetzt Sonderzeichen im Namen) */
export const teilName = n => { const m = /^(.*)\.(?:teil|part)(\d+)(?:von|of)(\d+)\.trpf$/i.exec(n || ""); return m && { basis: m[1], nr: +m[2], anzahl: +m[3] }; };
export function name(basis, nr, anzahl, worte = ["teil", "von"]) {
  const b = Math.max(2, String(anzahl).length), z = n => String(n).padStart(b, "0");
  return `${basis.replace(/\.trpf$/i, "")}.${worte[0]}${z(nr)}${worte[1]}${z(anzahl)}.trpf`;
}
function kopfLesen(b) {
  const v = new DataView(b.buffer, b.byteOffset, b.length), gross = i => Number(v.getBigUint64(i));
  if (b[4] !== 1) throw new Error("Dieser Teil stammt von einem neueren Tropfen – bitte Tropfen aktualisieren.");
  const k = { kennung: b.slice(8, 16), nr: v.getUint32(16), anzahl: v.getUint32(20), ganz: gross(24), ab: gross(32), laenge: gross(40) };
  if (!(k.nr >= 1 && k.nr <= k.anzahl && k.anzahl <= MAX_TEILE && k.laenge > 0 && k.ab + k.laenge <= k.ganz && Number.isSafeInteger(k.ganz))) throw new Error("Tropfen-Datei: Kopf dieses Teils beschädigt.");
  return k;
}

/** trpf (Bytes oder Blob) → [Teile], jeder höchstens groesse Byte. kennung nur für Prüfungen */
export async function teilen(trpf, groesse, kennung = randomBytes(8)) {
  const platz = groesse - KOPF - ENDE, ganz = lang(trpf), m = Math.ceil(ganz / platz);
  if (platz < 1024) throw new Error("Diese Teile wären zu klein."); if (m > MAX_TEILE) throw new Error("Das wären zu viele Teile – bitte größere wählen.");
  const aus = [];
  for (let i = 0; i < m; i++) {
    const inhalt = stueck(trpf, i * platz, Math.min(ganz, (i + 1) * platz)), k = new Uint8Array(KOPF), v = new DataView(k.buffer);
    k.set([...MAGIC, 1]); k.set(kennung, 8); v.setUint32(16, i + 1); v.setUint32(20, m); v.setBigUint64(24, BigInt(ganz)); v.setBigUint64(32, BigInt(i * platz)); v.setBigUint64(40, BigInt(lang(inhalt)));
    const s = await summe(inhalt, k); aus.push(inhalt.size === undefined ? cat(k, inhalt, s) : new Blob([k, inhalt, s]));
  }
  return aus;
}

/** Aus vielen Dateien [{name, data}] die aufgeteilten zusammensetzen. -> {ganz: [{name, data, teile}], fehlt: [{name, satz}], rest: [andere Dateien]} */
export async function zusammensetzen(dateien) {
  const gruppen = new Map(), rest = [], fehlt = [];
  for (const d of dateien) {
    const vorn = await anfang(d.data, KOPF); if (!istTeil(vorn)) { rest.push(d); continue; }
    let k; try { k = kopfLesen(vorn); } catch (e) { fehlt.push({ name: d.name, satz: e.message }); continue; }
    const g = Array.from(k.kennung).join() + `|${k.anzahl}|${k.ganz}`; if (!gruppen.has(g)) gruppen.set(g, { k, name: d.name, da: new Map() });
    if (!gruppen.get(g).da.has(k.nr)) gruppen.get(g).da.set(k.nr, { ...k, vorn, data: d.data });
  }
  const ganz = [];
  for (const { k, name: n, da } of gruppen.values()) {
    const t = teilName(n), titel = t ? t.basis + ".trpf" : n, weg = [], kaputt = [];
    for (let i = 1; i <= k.anzahl; i++) if (!da.has(i)) weg.push(i);
    const alsBlob = k.ganz > GROSS || [...da.values()].some(x => x.data.size > GROSS), stuecke = [];      // Großes setzt der Browser zusammen, ohne es zu laden
    let out = weg.length > 64 ? null : alsBlob ? leer(0) : new Uint8Array(k.ganz);                 // Löcher bleiben Nullen – ein starker Fehlerschutz rechnet sie nach
    for (const x of [...da.values()].sort((a, b) => a.ab - b.ab)) {
      const inhalt = stueck(x.data, KOPF, KOPF + x.laenge), s = new Uint8Array(await new Blob([stueck(x.data, KOPF + x.laenge, KOPF + x.laenge + ENDE)]).arrayBuffer()), n = lang(inhalt);
      if (n !== x.laenge || s.length !== ENDE || !eq(await summe(inhalt, x.vorn), s)) kaputt.push(x.nr);
      if (alsBlob) stuecke.push([x.ab, stueck(inhalt, 0, Math.max(0, Math.min(n, k.ganz - x.ab)))]); else if (out) out.set((inhalt.size === undefined ? inhalt : new Uint8Array(await inhalt.arrayBuffer())).subarray(0, Math.max(0, Math.min(n, out.length - x.ab))), x.ab);
    }
    if (out && alsBlob) { const t = []; let p = 0; for (const [ab, b] of stuecke) { if (ab < p) continue; if (ab > p) t.push(leer(ab - p)); t.push(b); p = ab + lang(b); } if (p < k.ganz) t.push(leer(k.ganz - p)); out = new Blob(t); }
    kaputt.sort((a, b) => a - b); const satz = fehltSatz(k.anzahl, weg, kaputt);
    if ((weg.length || kaputt.length) && !(out && await huelle(out))) fehlt.push({ name: titel, satz, anzahl: k.anzahl, weg, kaputt });
    else ganz.push({ name: titel, data: out, teile: k.anzahl, weg, kaputt, satz });
  }
  return { ganz, fehlt, rest };
}
/** Hat die (vielleicht lückenhafte) Datei Fehlerschutz? Dann darf decryptFile versuchen, die Löcher zu füllen. Kopf am Anfang oder am Ende. */
async function huelle(b) { const q = new Quelle(b); for (const i of [0, q.laenge - 32]) if (i >= 0) { const x = await q.lesen(i, 5); if (x[0] === 0x54 && x[1] === 0x52 && x[2] === 0x50 && x[3] === 0x46 && x[4] === 4) return true; } return false; }
/** So viele Nullen als Blob, ohne sie alle anzulegen */
function leer(n) { const mb = 1 << 20, eins = new Blob([new Uint8Array(Math.min(n, mb))]); return n <= mb ? eins : new Blob([...new Array(Math.floor(n / mb)).fill(eins), eins.slice(0, n % mb)]); }
/** Fertige .trpf zu den Downloads geben, auf Wunsch in Teilen (mb: Einstellung in Millionen Byte, 0 = nein). -> Anzahl der Teile, 0 = eine Datei */
export async function ablegen(trpf, datei, mb, { rechne, download, sprache }) {
  if (!mb || lang(trpf) <= mb * 1e6) { download(trpf, datei); return 0; }
  const t = await rechne("teilen", trpf, mb * 1e6), worte = sprache === "de" ? ["teil", "von"] : ["part", "of"];
  for (const [i, x] of t.entries()) { download(x, name(datei, i + 1, t.length, worte)); await new Promise(r => setTimeout(r, 200)); }        // sonst verschluckt der Browser welche
  return t.length;
}

/** Auswahl von Dateien (File): Was zusammengehört, wird ein Eintrag. -> [{name, teile, lesen()}]; lesen() liefert die ganze .trpf und wirft einen klaren
 *  Fehler, wenn Teile fehlen oder beschädigt sind. lies(File) liest eine Datei oder gibt sie selbst zurück, rechne = engine.call */
export async function gruppen(files, lies, rechne) {
  const aus = [], sets = new Map();
  for (const f of files) {
    const k = new Uint8Array(await f.slice(0, KOPF).arrayBuffer());
    if (!istTeil(k)) { aus.push({ name: f.name, teile: 0, lesen: () => lies(f) }); continue; }
    const id = Array.from(k.subarray(8, 16)).join(); let g = sets.get(id);
    if (!g) {
      const t = teilName(f.name), alle = []; g = { name: t ? t.basis + ".trpf" : f.name, teile: 0, alle, async lesen() {
        const daten = []; for (const x of alle) daten.push({ name: x.name, data: await lies(x) });
        const r = await rechne("zusammensetzen", daten); if (r.fehlt.length) throw new Error(r.fehlt[0].satz);
        g.satz = r.ganz[0].satz; return r.ganz[0].data;                  // satz: Der Fehlerschutz soll fehlende oder beschädigte Teile ersetzen
      } }; sets.set(id, g); aus.push(g);
    }
    g.alle.push(f); g.teile++;
  }
  return aus;
}
/** Meldung, wenn eine aufgeteilte Datei nicht aufging: Lag es an fehlenden Teilen (und der Fehlerschutz reichte nicht), sagt sie welche. */
export const fehlerSatz = (g, e) => (g.satz && !/Schlüsselbund passt/.test(e.message) ? g.satz : e.message);
function fehltSatz(anzahl, weg, kaputt) {
  const liste = weg.slice(0, 12).join(", ") + (weg.length > 12 ? " …" : "");
  if (weg.length === 1) return `Diese Datei ist in ${anzahl} Teile aufgeteilt. Es fehlt: Teil ${liste}. Wähle alle Teile zusammen aus.`;
  if (weg.length) return `Diese Datei ist in ${anzahl} Teile aufgeteilt. Es fehlen die Teile ${liste}. Wähle alle zusammen aus.`;
  if (kaputt.length === 1) return `Teil ${kaputt[0]} von ${anzahl} ist beschädigt. Lade oder kopiere ihn noch einmal.`;
  return kaputt.length ? `Von ${anzahl} Teilen sind diese beschädigt: ${kaputt.join(", ")}. Lade oder kopiere sie noch einmal.` : "";
}
