// (3.9.7) Ordner in Browser und Discord: einsammeln, nach dem Entschlüsseln auspacken, als ZIP speichern oder in einen Ordner schreiben,
// den man auswählt. Gleiche Regeln wie tropfen/core/folder.py: nie aus dem Ziel heraus, nie still überschreiben, keine Verknüpfungen.
import { crc32 } from "./crc.js";
import { quelle } from "./quelle.js";
const u8 = s => new TextEncoder().encode(s), text = b => new TextDecoder("utf-8", { ignoreBOM: true }).decode(b);
const KAPUTT = "Das Ordner-Archiv ist beschädigt.";
const RESERVIERT = /^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)/i;
const WIN = () => typeof navigator !== "undefined" && /Windows/.test(navigator.userAgent || "");

/** Auswahl eines Ordners (leer: abgebrochen) */
export const ordnerWaehlen = h => new Promise(fertig => {
  const ende = () => { fertig([...i.files]); i.remove(); };
  const i = h("input", { type: "file", webkitdirectory: true, multiple: true, style: "position:fixed;left:-9999px;top:0", onchange: ende, oncancel: ende });
  document.body.append(i); i.click();
});

/** Dateien eines gewählten Ordners – für tarBuild(liste, ordner). Gelesen werden sie erst beim Verschlüsseln, Stück für Stück */
export function einsammeln(files) {
  const pfad = f => f.webkitRelativePath || f.name, ordner = new Set(), liste = [];
  for (const f of files) {
    const p = pfad(f).split("/"); for (let i = 1; i < p.length; i++) ordner.add(p.slice(0, i).join("/"));
    liste.push({ path: pfad(f), data: f, mtime: f.lastModified / 1000 });
  }
  return { liste, ordner: [...ordner].sort().map(path => ({ path })) };
}

// ---------------------------------------------------------------- tar lesen (POSIX/PAX, GNU-Langnamen)
const bis0 = b => { const n = b.indexOf(0); return n < 0 ? b : b.subarray(0, n); };
function zahl(b) {                                         // Oktalziffern – oder (GNU, ab 8 GiB) binär
  if (b[0] & 0x80) return b[0] & 0x40 ? NaN : b.subarray(1).reduce((z, x) => z * 256 + x, b[0] & 0x3f);
  const s = text(bis0(b)).trim();
  return s === "" ? 0 : /^[0-7]+$/.test(s) ? parseInt(s, 8) : NaN;
}
function pruefsumme(h) {
  let s = 0; for (let i = 0; i < 512; i++) s += i >= 148 && i < 156 ? 32 : h[i];
  return s === zahl(h.subarray(148, 156));
}
function paxSaetze(b, dazu) {                              // „LÄNGE name=wert\n“ …
  for (let p = 0; p < b.length;) {
    const l = b.indexOf(32, p), n = l < 0 ? NaN : +text(b.subarray(p, l)), g = b.indexOf(61, l);
    if (!Number.isSafeInteger(n) || n < 5 || p + n > b.length || b[p + n - 1] !== 10 || g < 0 || g >= p + n) throw new Error(KAPUTT);
    dazu.set(text(b.subarray(l + 1, g)), text(b.subarray(g + 1, p + n - 1))); p += n;
  }
  return dazu;
}
/** Teile eines Pfads. „..“ und absolute Pfade zeigen aus dem Ziel heraus: abgelehnt */
function teileVon(name) {
  const n = name.replace(/\\/g, "/"), t = n.split("/").filter(x => x && x !== ".");
  if (!t.length || t.includes("..") || n.startsWith("/")) throw new Error("Unsicherer Pfad im Ordner-Archiv: " + JSON.stringify(name));
  return t;
}

const stroemen = b => async function* () { for (let i = 0; i < b.size; i += 4 << 20) yield new Uint8Array(await b.slice(i, i + (4 << 20)).arrayBuffer()); };
/** Ordner-Strom (Bytes oder Blob) lesen. luecken [[von, bis]]: aus einer beschädigten Datei gerettet – dann zählt nur, was ganz heil ist.
    Rückgabe: {eintraege: [{teile, ordner, data | strom und groesse, mtime}], fehlt: [Name], uebersprungen} – der erste Teil ist der Name des Ordners selbst.
    Aus einem Blob werden nur die Köpfe gelesen, der Inhalt kommt später Stück für Stück (strom) */
export async function tarLesen(b, luecken = null) {
  const q = quelle(b), L = q.laenge, eintraege = [], fehlt = [], alle = new Map(); let eigen = null, lang = null, uebersprungen = 0;
  const heil = (a, z) => !luecken || !luecken.some(([x, y]) => x < z && y > a);
  for (let p = 0; p + 512 <= L;) {
    const h = await q.lesen(p, 512), a = p + 512;
    if (h.every(x => !x)) { if (!luecken) break; p = a; continue; }
    const typ = String.fromCharCode(h[156] || 48), n = eigen && eigen.has("size") ? +eigen.get("size") : zahl(h.subarray(124, 136));
    if (!pruefsumme(h) || !Number.isSafeInteger(n) || n < 0 || a + n > L) {
      if (!luecken) throw new Error(KAPUTT);
      eigen = lang = null; p = a; continue;                // gerettet: beim nächsten heilen Eintrag weiter
    }
    p = a + Math.ceil(n / 512) * 512;
    if ("xgLK".includes(typ)) {
      if (n > 1 << 24) throw new Error(KAPUTT); const data = await q.lesen(a, n);
      if (!heil(a, a + n)) { eigen = lang = null; continue; }
      if (typ === "L") lang = text(bis0(data)); else if (typ !== "K") { const m = paxSaetze(data, typ === "g" ? alle : new Map(alle)); if (typ === "x") eigen = m; }
      continue;
    }
    const e = eigen || alle, vorn = text(h.subarray(257, 263)) === "ustar\0" ? text(bis0(h.subarray(345, 500))) : "";
    const name = e.get("path") ?? lang ?? (vorn ? vorn + "/" : "") + text(bis0(h.subarray(0, 100))), mtime = e.has("mtime") ? +e.get("mtime") : zahl(h.subarray(136, 148));
    eigen = lang = null;
    let teile; try { teile = teileVon(name); } catch (f) { if (!luecken) throw f; continue; }
    if (typ === "5" || typ === "0" && name.endsWith("/")) eintraege.push({ teile, ordner: true, data: null, mtime });
    else if (typ !== "0" && typ !== "7") uebersprungen++;  // Verknüpfungen, Geräte …
    else if (!heil(a, a + n)) fehlt.push(teile.slice(1).join("/"));
    else if (teile.length < 2) throw new Error("Unsicherer Pfad im Ordner-Archiv: " + JSON.stringify(name));
    else eintraege.push(b.size === undefined ? { teile, ordner: false, data: b.subarray(a, a + n), mtime } : { teile, ordner: false, strom: stroemen(b.slice(a, a + n)), groesse: n, mtime });
  }
  return { eintraege, fehlt, uebersprungen };
}

/** Name so, dass er hier wirklich so entsteht (Windows verbietet mehr) */
export function nameHier(x, win = WIN()) {
  x = x.replace(win ? /[\x00-\x1f<>:"|?*]/g : /[\x00-\x1f]/g, "_");
  if (win) { x = x.replace(/[. ]+$/, "") || "_"; if (RESERVIERT.test(x)) x = "_" + x; }
  return x;
}
/** Einträge → {ordner: ["a/b"], dateien: [{pfad, data, mtime}], umbenannt}: gibt es einen Namen schon (auch in anderer Groß-/Kleinschreibung),
    bekommt der zweite „ (2)“ */
export function einordnen(eintraege, win) {
  const da = new Map(), karte = new Map(), ordner = [], dateien = []; let umbenannt = 0;
  const klein = s => s.normalize("NFC").toLowerCase(), vor = o => (o ? o + "/" : "");
  const frei = (o, n) => { const m = /^(.+?)(\.[^.]*)?$/s.exec(n); let x = n; for (let i = 2; da.has(klein(vor(o) + x)); i++) x = `${m[1]} (${i})${m[2] || ""}`; return vor(o) + x; };
  const ordnerFuer = teile => {
    let hier = "", k = "";
    for (const t of teile) {
      k += "/" + t; let w = karte.get(k);
      if (w === undefined) {
        const n = nameHier(t, win), schon = da.get(klein(vor(hier) + n));
        if (schon && schon.ordner) w = schon.pfad;         // derselbe Ordner, nur anders geschrieben
        else { w = frei(hier, n); da.set(klein(w), { ordner: true, pfad: w }); ordner.push(w); }
        karte.set(k, w);
      }
      hier = w;
    }
    return hier;
  };
  for (const e of eintraege) {
    const t = e.teile.slice(1);
    if (e.ordner) { ordnerFuer(t); continue; }
    const o = ordnerFuer(t.slice(0, -1)), n = t[t.length - 1], pfad = frei(o, nameHier(n, win));
    if (pfad !== vor(o) + n) umbenannt++;
    da.set(klein(pfad), { ordner: false, pfad }); dateien.push({ pfad, data: e.data, mtime: e.mtime, ...(e.strom ? { strom: e.strom, groesse: e.groesse } : null) });
  }
  return { ordner, dateien, umbenannt };
}

// ---------------------------------------------------------------- ZIP schreiben (ohne Packen; ZIP64, wo es nötig ist)
const le = (...felder) => {                                // [Bytes, Wert] …
  const o = new Uint8Array(felder.reduce((s, [n]) => s + n, 0)); let p = 0;
  for (let [n, w] of felder) for (; n; n--) { o[p++] = w % 256; w = Math.floor(w / 256); }
  return o;
};
const atmen = () => new Promise(r => setTimeout(r));

const groesseVon = d => d.data ? d.data.length : d.groesse;
/** Inhalt in Stücken: aus dem Arbeitsspeicher – oder strom(), wenn er von woanders kommt (Laufwerk-Datei) */
async function* stuecke(d) { if (d.strom) yield* d.strom(); else for (let i = 0; i < d.data.length; i += 1 << 24) { yield d.data.subarray(i, i + (1 << 24)); if (i && !(i % (1 << 25))) await atmen(); } }
/** → Blob. dateien: {pfad, mtime, data | strom, groesse}. fortschritt(bytes, von). ab64: ab hier 64-Bit-Felder (nur zum Prüfen kleiner) */
export async function zipBauen({ ordner, dateien }, fortschritt = () => {}, ab64 = 0xffffffff) {
  const teile = [], liste = []; let wo = 0, fertig = 0; const gesamt = dateien.reduce((s, d) => s + groesseVon(d), 0);
  const dazu = (...b) => { for (const x of b) { teile.push(x); wo += x.length; } };
  for (const e of [...ordner.map(o => ({ pfad: o + "/", data: new Uint8Array(0), dir: true })), ...dateien]) {
    const name = u8(e.pfad), t = Number.isFinite(e.mtime) ? e.mtime : Date.now() / 1000, d = new Date(t * 1000), j = d.getFullYear();
    let c = 0, n = 0, rest = [], viel = 0; const inhalt = [];                                     // Prüfsumme in Stücken: das Fenster bleibt bedienbar
    for await (const s of stuecke(e)) {
      c = crc32(s, c); n += s.length; fertig += s.length; fortschritt(fertig, gesamt);
      if (e.strom) { rest.push(s); viel += s.length; if (viel > 1 << 25) { inhalt.push(new Blob(rest)); rest = []; viel = 0; } }      // große lagert der Browser aus
    }
    inhalt.push(...rest); if (!e.strom && n) inhalt.push(e.data);
    const zeit = j < 1980 || j > 2107 || Number.isNaN(j) ? [0, 33] : [d.getHours() << 11 | d.getMinutes() << 5 | d.getSeconds() >> 1, (j - 1980) << 9 | (d.getMonth() + 1) << 5 | d.getDate()];
    const ut = t >= 0 && t < 2 ** 31 ? le([2, 0x5455], [2, 5], [1, 1], [4, Math.floor(t)]) : new Uint8Array(0), gross = n >= ab64, start = wo;
    const kopf = [[2, gross ? 45 : 20], [2, 0x800], [2, 0], [2, zeit[0]], [2, zeit[1]], [4, c], [4, gross ? 0xffffffff : n], [4, gross ? 0xffffffff : n], [2, name.length]];
    const x1 = gross ? le([2, 1], [2, 16], [8, n], [8, n]) : new Uint8Array(0);
    dazu(le([4, 0x04034b50], ...kopf, [2, x1.length + ut.length]), name, x1, ut); teile.push(...inhalt); wo += n;
    const weit = start >= ab64, x2 = gross || weit ? le([2, 1], [2, (gross ? 16 : 0) + (weit ? 8 : 0)], ...(gross ? [[8, n], [8, n]] : []), ...(weit ? [[8, start]] : [])) : new Uint8Array(0);
    if (gross || weit) kopf[0] = [2, 45];
    liste.push(le([4, 0x02014b50], [2, 45], ...kopf, [2, x2.length + ut.length], [2, 0], [2, 0], [2, 0], [4, e.dir ? 0x10 : 0], [4, weit ? 0xffffffff : start]), name, x2, ut);
  }
  const start = wo, anzahl = ordner.length + dateien.length; for (const x of liste) dazu(x); const lang = wo - start, hier = wo;
  if (anzahl >= 0xffff || start >= ab64 || lang >= ab64)
    dazu(le([4, 0x06064b50], [8, 44], [2, 45], [2, 45], [4, 0], [4, 0], [8, anzahl], [8, anzahl], [8, lang], [8, start]), le([4, 0x07064b50], [4, 0], [8, hier], [4, 1]));
  dazu(le([4, 0x06054b50], [2, 0], [2, 0], [2, Math.min(anzahl, 0xffff)], [2, Math.min(anzahl, 0xffff)], [4, lang >= ab64 ? 0xffffffff : lang], [4, start >= ab64 ? 0xffffffff : start], [2, 0]));
  return new Blob(teile, { type: "application/zip" });
}

// ---------------------------------------------------------------- in einen gewählten Ordner schreiben (Chrome, Edge, Opera)
export const kannSchreiben = () => typeof showDirectoryPicker === "function" && isSecureContext && window.top === window;
/** Legt im gewählten Ordner den neuen Ordner name an (nie in einen vorhandenen). Geht etwas schief, bleibt nichts Halbes liegen. Rückgabe: tatsächlicher Name */
export async function inOrdner({ ordner, dateien }, name, ziel, fortschritt = () => {}) {
  const gibt = async n => { try { await ziel.getDirectoryHandle(n); return true; } catch (e) { return e.name !== "NotFoundError"; } };
  let n = name; for (let i = 2; await gibt(n); i++) n = `${name} (${i})`;
  const oben = await ziel.getDirectoryHandle(n, { create: true }), griff = new Map([["", oben]]);
  try {
    for (const o of ordner) { const i = o.lastIndexOf("/"); griff.set(o, await griff.get(o.slice(0, Math.max(0, i))).getDirectoryHandle(o.slice(i + 1), { create: true })); }
    let k = 0;
    for (const d of dateien) {
      const i = d.pfad.lastIndexOf("/"), w = await (await griff.get(d.pfad.slice(0, Math.max(0, i))).getFileHandle(d.pfad.slice(i + 1), { create: true })).createWritable();
      try { if (d.strom) for await (const s of d.strom()) await w.write(s); else await w.write(d.data); } catch (e) { await w.abort().catch(() => {}); throw e; }
      await w.close(); fortschritt(++k, dateien.length);
    }
  } catch (e) { await ziel.removeEntry(n, { recursive: true }).catch(() => {}); throw e; }
  return n;
}

/** Entschlüsselter Ordner (decryptFile mit .ordner, oder gerettet mit .luecken) → Name, Inhalt und Zahlen für die Anzeige */
export async function auspacken(r) {
  const { eintraege, fehlt, uebersprungen } = await tarLesen(r.data, r.luecken || null), inhalt = einordnen(eintraege);
  return { ...inhalt, name: nameHier(r.name.replace(/\.tar$/i, "")) || "Ordner", fehlt, uebersprungen, groesse: inhalt.dateien.reduce((s, d) => s + groesseVon(d), 0) };
}

/** Anzeige des Ergebnisses: Satz und Knöpfe, für Browser und Discord gleich. o: von auspacken (auch noch als Versprechen). gleich: das ZIP sofort speichern */
export function ordnerAnsicht(ctx, o, gleich = false) {
  const { h, T, fill, download, fmtSize, satz = "" } = ctx;
  if (typeof o.then === "function") { const platz = h("div", {}); o.then(x => platz.replaceChildren(ordnerAnsicht(ctx, x, gleich)), e => { platz.textContent = T(e.message); }); return platz; }
  const info = h("div", { role: "status" }), roh = s => document.createTextNode(s), sag = (t, ...w) => { info.textContent = fill(t, ...w); };
  const versuche = f => async () => { try { await f(); } catch (e) { info.textContent = e.name === "AbortError" ? "" : T(e.message); } };
  const zip = versuche(async () => {
    sag("Packe {0} …", o.name + ".zip");
    const b = await zipBauen(o, (n, von) => sag("Packe {0}: {1} % …", o.name + ".zip", Math.floor(n * 100 / von)));
    download(b, o.name + ".zip", "application/zip"); sag("Gespeichert: {0} ({1}).", o.name + ".zip", fmtSize(b.size));
  });
  const auf = versuche(async () => {
    const ziel = await showDirectoryPicker({ mode: "readwrite" });
    const n = await inOrdner(o, o.name, ziel, (i, von) => sag("Schreibe Datei {0} von {1} …", i, von)); sag("Ausgepackt nach „{0}“.", `${ziel.name}/${n}`);
  });
  if (gleich) setTimeout(zip);
  const saetze = [satz, fill("Ordner „{0}“ mit {1} Dateien ({2}).", o.name, o.dateien.length, fmtSize(o.groesse)), o.uebersprungen ? fill("{0} Verknüpfungen o. Ä. übersprungen.", o.uebersprungen) : "",
    o.fehlt.length ? fill("Nicht mehr heil: {0}.", o.fehlt.slice(0, 5).join(", ") + (o.fehlt.length > 5 ? " …" : "")) : "", o.umbenannt ? fill("{0} Namen angepasst, damit nichts überschrieben wird.", o.umbenannt) : ""];
  return h("div", {}, h("p", {}, roh(saetze.filter(Boolean).join(" "))),
    h("div", { class: "row" }, h("button", { onclick: zip }, "Als ZIP speichern"), kannSchreiben() ? h("button", { onclick: auf }, "In einen Ordner auspacken…") : null), info);
}
