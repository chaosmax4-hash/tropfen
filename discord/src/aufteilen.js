// Schlüsselbund auf mehrere Personen aufteilen („3 von 5“, Shamir) – byte-genau wie tropfen/core/aufteilen.py, dort stehen Aufbau und Begründung.
import { teilKarte } from "./notfallkarte.js";
import pako from "pako";
import { b32Decode, b32Encode, cat, eq, fromUtf8, hex, Q32, randomBytes, sha256, utf8 } from "./core.js";
import { entpacken } from "./entpacken.js";
const KOPF = 18, ENDE = 8, MAX_TEILE = 30, MAX_KERN = 16000, magic = () => Uint8Array.of(0x54, 0x52, 0x50, 0x41, 1);
const EXP = new Uint8Array(510), LOG = new Uint8Array(256);                    // GF(2^8), Polynom 0x11B, Erzeuger 3
for (let i = 0, x = 1; i < 255; i++) { EXP[i] = EXP[i + 255] = x; LOG[x] = i; x ^= (x << 1) ^ (x & 0x80 ? 0x11B : 0); x &= 0xFF; }
const mal = (a, b) => (a && b ? EXP[LOG[a] + LOG[b]] : 0);

/** text (JSON eines Schlüsselbunds) → n Teile als QWERTZ32-Text; k davon genügen */
export function aufteilen(text, k, n) {
  if (!(Number.isInteger(k) && Number.isInteger(n) && k >= 2 && k <= n && n <= MAX_TEILE)) throw new Error(`Möglich sind 2 bis ${MAX_TEILE} Teile, und mindestens 2 müssen nötig sein.`);
  const kern = pako.deflate(utf8(text), { level: 9 });
  if (kern.length > MAX_KERN) throw new Error("Dieser Schlüsselbund ist zum Aufteilen zu groß.");
  const s = new Uint8Array(Math.ceil((18 + kern.length) / 64) * 64); s.set(sha256(kern).subarray(0, 16)); s[16] = kern.length >> 8; s[17] = kern.length & 255; s.set(kern, 18);
  const a = [s, ...Array.from({ length: k - 1 }, () => randomBytes(s.length))], kennung = randomBytes(8), aus = [];
  for (let nr = 1; nr <= n; nr++) {
    const y = a[k - 1].slice();
    for (let i = k - 2; i >= 0; i--) for (let j = 0; j < y.length; j++) y[j] = mal(y[j], nr) ^ a[i][j];      // Horner
    const t = cat(magic(), Uint8Array.of(k, n, nr), kennung, Uint8Array.of(s.length >> 8, s.length & 255), y);
    aus.push(b32Encode(cat(t, sha256(t).subarray(0, ENDE))));
  }
  return aus;
}
/** Alle Teile aus einem Text holen: [{k, n, nr, kennung, werte}], beschädigte als {fehler} */
export function lesen(text) {
  const t = (text || "").toLowerCase().replace(/\s+/g, ""), anfang = b32Encode(magic()), aus = []; let ab = 0;
  while ((ab = t.indexOf(anfang, ab)) >= 0) {
    let ende = ab; while (ende < t.length && Q32.includes(t[ende])) ende++;
    let roh = b32Decode(t.slice(ab, ab + Math.floor((ende - ab) / 8) * 8));
    if (roh.length < KOPF) { aus.push({ fehler: "Ein Teil ist unvollständig." }); ab = ende; continue; }
    const [k, n, nr] = roh.subarray(5, 8), laenge = roh[16] << 8 | roh[17], ganz = KOPF + laenge + ENDE, z = Math.ceil(ganz * 8 / 5);
    roh = ab + z <= ende ? b32Decode(t.slice(ab, ab + z)) : new Uint8Array(0);
    if (roh.length !== ganz || !eq(sha256(roh.subarray(0, -ENDE)).subarray(0, ENDE), roh.subarray(-ENDE)) || k < 2 || k > n || n > MAX_TEILE || nr < 1 || nr > n || !laenge || laenge % 64) {
      aus.push({ fehler: "Ein Teil ist beschädigt oder unvollständig." }); ab += anfang.length; continue;
    }
    aus.push({ k, n, nr, kennung: hex(roh.subarray(8, 16)), werte: roh.slice(KOPF, -ENDE) }); ab += z;
  }
  return aus;
}
export const kennungText = t => t.kennung.slice(0, 8).toUpperCase().match(/.{4}/g).join("-");
/** Welche Teile sind da? [{k, n, da: [Nummern]}] */
export function stand(teile) {
  const m = new Map();
  for (const t of teile) { if (t.fehler) continue; const x = m.get(t.kennung) || { k: t.k, n: t.n, da: [] }; if (!x.da.includes(t.nr)) x.da.push(t.nr); m.set(t.kennung, x); }
  return [...m.values()].map(x => ({ ...x, da: x.da.sort((a, b) => a - b) }));
}
function* auswahlen(l, k, ab = 0) { if (!k) { yield []; return; } for (let i = ab; i <= l.length - k; i++) for (const r of auswahlen(l, k - 1, i + 1)) yield [l[i], ...r]; }
/** Teile (aus lesen) → der ursprüngliche Text; der Fehler sagt, was fehlt oder nicht passt */
export function zusammensetzen(teile) {
  const da = new Map();
  for (const t of teile) { if (t.fehler) continue; const id = [t.kennung, t.k, t.n, t.werte.length].join(); if (!da.has(id)) da.set(id, { k: t.k, w: new Map() }); const w = da.get(id).w; if (!w.has(t.nr)) w.set(t.nr, t.werte); }
  if (!da.size) throw new Error((teile.find(t => t.fehler) || { fehler: "Hier ist kein Teil eines Schlüsselbunds." }).fehler);
  const fertig = [...da.values()].filter(x => x.w.size >= x.k);
  if (!fertig.length) {
    if (da.size > 1) throw new Error("Diese Teile gehören zu verschiedenen Schlüsselbunden.");
    const { k, w } = [...da.values()][0]; throw new Error(k - w.size > 1 ? `Es fehlen noch ${k - w.size} Teile. Nötig sind ${k}.` : `Es fehlt noch ein Teil. Nötig sind ${k}.`);
  }
  if (fertig.length > 1) throw new Error("Das sind Teile von mehreren Schlüsselbunden. Bitte nur die von einem nehmen.");
  const { k, w } = fertig[0]; let versuche = 0;
  for (const wahl of auswahlen([...w.keys()].sort((a, b) => a - b), k)) {                                  // ist einer absichtlich falsch, geht es mit den anderen
    if (++versuche > 300) break;
    const s = new Uint8Array(w.get(wahl[0]).length);
    for (const i of wahl) {
      let l = 1; for (const j of wahl) if (j !== i) l = mal(l, mal(j, EXP[255 - LOG[i ^ j]]));                // Lagrange bei x = 0
      const y = w.get(i); for (let x = 0; x < s.length; x++) s[x] ^= mal(y[x], l);
    }
    const n = s[16] << 8 | s[17], kern = s.subarray(18, 18 + n);
    if (kern.length === n && eq(sha256(kern).subarray(0, 16), s.subarray(0, 16)) && !s.subarray(18 + n).some(x => x)) return fromUtf8(entpacken(kern, 1 << 20));
  }
  throw new Error("Diese Teile passen nicht zusammen – mindestens einer ist falsch.");
}

// ---------- Anzeige ----------
/** Ein Teil als Textdatei zum Weitergeben oder Ausdrucken, mit kurzer Anleitung */
export function alsText({ T, fill }, code, nr, n, k, kennung) {
  const g = code.match(/.{1,8}/g), zeilen = []; for (let i = 0; i < g.length; i += 6) zeilen.push(g.slice(i, i + 6).join(" "));
  return "\ufeff" + [fill("TROPFEN – TEIL {0} VON {1}", nr, n) + `  (${kennung})`, "", fill("Das ist ein Teil eines Schlüsselbunds. {0} von {1} Teilen ergeben ihn wieder, einer allein verrät nichts.", k, n),
    T("So geht es: Tropfen öffnen, Seite „Schlüssel“, „Aus Teilen zusammensetzen…“."), "", "-----", ...zeilen, "-----", ""].join("\r\n");
}
/** Seite „Schlüsselbund aufteilen“. kr: Schlüsselbund, ablegen(Text, Name): speichern oder herunterladen */
export function teilenView({ h, T, fill, engine, kr, ablegen, say, karten }) {
  const wahl = v => h("select", {}, [2, 3, 4, 5, 6, 7, 8, 9, 10].map(x => h("option", { value: x, selected: x === v }, String(x)))), n = wahl(5), k = wahl(3);
  return h("div", { class: "trpf-teilen" }, h("p", {}, "Der Schlüsselbund kommt in mehrere Teile, zum Beispiel für fünf Personen oder fünf Orte. Erst genug davon zusammen ergeben ihn wieder; wer weniger hat, erfährt nichts über ihn."),
    h("label", {}, "Teile:", " ", n), " ", h("label", {}, "Davon nötig:", " ", k), h("p", {}, "Gib jedem nur einen Teil und schicke nie alle über denselben Weg. Der Schlüsselbund selbst bleibt, wie er ist."),
    h("button", { onclick: async () => {                                                                   // (3.9.7) jeder Teil auf eine eigene Karte
      const N = +n.value, K = +k.value; if (K > N) return say("Es können nicht mehr Teile nötig sein, als es gibt.", true);
      try { const r = await engine.call("bundTeilen", kr, K, N); say(karten.drucken(r.teile.map((t, i) => teilKarte(t, i + 1, N, K, r.kennung, T, fill)))); } catch (e) { say(e.message, true); } } }, "Als Karten drucken…"),
    h("button", { class: "pri", onclick: async () => {
      const N = +n.value, K = +k.value; if (K > N) return say("Es können nicht mehr Teile nötig sein, als es gibt.", true);
      try {
        const r = await engine.call("bundTeilen", kr, K, N);
        for (let i = 0; i < N; i++) { await ablegen(alsText({ T, fill }, r.teile[i], i + 1, N, K, r.kennung), `${fill("Tropfen-Teil {0} von {1}", i + 1, N)} (${r.kennung}).txt`); if (i < N - 1) await new Promise(x => setTimeout(x, 350)); }
        say(fill("{0} Teile gespeichert. Gib jedem einen; {1} davon ergeben den Schlüsselbund wieder.", N, K));
      } catch (e) { say(e.message, true); } } }, "Teile speichern…"));
}
/** Seite „Aus Teilen zusammensetzen“. waehlen(): Dateien, fertig(Schlüsselbund) */
export function zusammenView({ h, T, fill, engine, waehlen, fertig, say, karten }) {
  const feld = h("textarea", { rows: 7, spellcheck: "false", oninput: () => pruefen() }), satz = h("p", {}), los = h("button", { class: "pri", disabled: true, onclick: async () => {
    try { await fertig(await engine.call("bundAusTeilen", feld.value)); } catch (e) { say(e.message, true); } } }, "Zusammensetzen");
  let lauf = 0;
  async function pruefen() {
    const nr = ++lauf; let r; try { r = await engine.call("teileStand", feld.value); } catch (e) { return say(e.message, true); }
    if (nr !== lauf) return;
    los.disabled = !r.stand.some(x => x.da.length >= x.k);
    satz.textContent = [...r.stand.map(x => fill("Da sind {0} von {1} nötigen Teilen (Nummer {2}).", x.da.length, x.k, x.da.join(", "))), ...(r.fehler ? [T(r.fehler)] : [])].join(" ") || T("Noch kein Teil da.");
  }
  pruefen();
  return h("div", { class: "trpf-teilen" }, h("p", {}, "Wähle die Dateien mit den Teilen oder füge ihren Text ein. Sobald genug da sind, setzt Tropfen den Schlüsselbund zusammen."), feld, satz,
    h("button", { onclick: async () => {
      for (const f of await waehlen()) { if (f.size > 1 << 20) { say(`${f.name}: ${T("Das ist kein Teil eines Schlüsselbunds.")}`, true); continue; } feld.value += (await f.text()).trim() + "\n\n"; }
      pruefen(); } }, "Dateien wählen…"),
    h("button", { onclick: async () => { try { const t = await karten.lesen(); if (t) { feld.value += t.trim() + "\n\n"; pruefen(); } } catch (e) { say(e.message, true); } } }, "Aus Foto oder Scan…"), los);
}
