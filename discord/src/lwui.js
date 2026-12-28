// (3.9.7) Seite „Laufwerke“ in Web-App, Browser-Erweiterung und Discord: Laufwerk-Dateien (.tlw) öffnen, ansehen, füllen und neu anlegen – dieselben Dateien
// und Schritte wie im Fenster „Laufwerk-Datei“ der App (tropfen/gui/inhaltdlg.py). Gerechnet wird in einem eigenen Rechen-Thread (lwdatei.js): Er hält die
// offene Datei, und wer sperrt, beendet ihn – danach liegt hier nur noch Verschlüsseltes.
import { laufwerk } from "./bremse.js";
import { Engine } from "./engine.js";
import { DEFAULT_KEYS } from "./core.js";
import { fortschrittZeile } from "./fortschritt.js";
import { mimeOf, vorschau } from "./helfer.js";
import { ENDUNG, groesseLesen, KLEINSTE } from "./lwdatei.js";
import { wiederKarte } from "./notfallkarte.js";
import { einordnen, inOrdner, kannSchreiben, ordnerWaehlen, zipBauen } from "./ordner.js";
import { flicken, kannOeffnen, kannWaehlen, oeffnen as waehlen, senke, zusammen } from "./senke.js";
import { estimateBits, ganz, s3Bits } from "./staerke.js";
import { wh2AusText, wh2Lesen } from "./tresor.js";

const GROESSEN = ["100 MB", "500 MB", "1 GB", "2 GB", "5 GB", "10 GB", "20 GB", "50 GB", "100 GB"], ZEIGEN = 3000, MIN_BITS = 50, ZUFALL = 1 << 23, OHNE_THREAD = 1 << 29;
const ART = [{ description: "Tropfen", accept: { "application/octet-stream": [ENDUNG] } }];
const FELDER = ["s1_master", "s2_master", "s3_master", "s3_zusatzschluessel"];
const bund = k => ({ name: k.name || "", ...Object.fromEntries(FELDER.map(f => [f, k[f] || ""])) });
/** Alle vier Teile zusammen, vorsichtig geschätzt; die öffentlichen Standard-Werte zählen nichts (laufwerke.py BundWahl.bits) */
export const bundBits = k => { const w = f => (k[f] === DEFAULT_KEYS[f] ? "" : k[f] || ""); return (w("s1_master") ? estimateBits(w("s1_master")) : 0) + (w("s2_master") ? estimateBits(w("s2_master")) : 0) + s3Bits(w("s3_master"), w("s3_zusatzschluessel")); };

/** u: {h, T (Getter), fill, note(text), karte(titel, …), say(text, schlecht), fmtSize, download(Bytes | Blob, name), pick(arten, mehrere), makeWorker, bunde() → Schlüsselbunde, der gewählte
    zuerst, kopieren(text) → Satz, karten (notfallkarte.js), fremd: null oder {text, knopf, tun} – dann nur ein Verweis auf den eigenen Tab, bremse: bremse.js} */
export function laufwerkWerk(u) {
  const { h, fill, note, say, fmtSize } = u, t = s => u.T(s), roh = s => document.createTextNode(String(s)), wurzel = h("div", { class: "trpf-lw" });
  // z: die Laufwerk-Datei: {name, datei (null = noch nie gespeichert), groesse, griff, offen, id, info, pfad, wahl, suche, stuecke, gesichert, fuellen}
  let z = null, E = null, form = "", frage = null, lauf = null, schau = null, wh = null, ansicht = [];
  const zeile = fortschrittZeile(h, fill, fmtSize, () => E), stopp = h("button", { class: "bad", onclick: () => { if (lauf) { stoppe(); } } }, "Abbrechen"); zeile.el.append(stopp);
  const stoppe = () => { lauf.ab = true; if (E) E.pause(false); if (lauf.p) lauf.p.abbrechen(); };
  const Abbruch = () => Object.assign(new Error("Abgebrochen."), { kind: "abbruch" }), pruefe = () => { if (lauf && lauf.ab) throw Abbruch(); };

  async function thread() {
    if (E) return E;
    const e = new Engine(); await e.start(u.makeWorker); e.onFort = (f, n) => { if (lauf) { zeile.melde(f, n); } };
    return (E = e);
  }
  const rufe = (op, ...a) => E.call(op, ...a);
  /** Ein Auftrag: Knöpfe gesperrt, Balken, „Abbrechen“. töten: rechnet am Stück, dann beendet „Abbrechen“ den Rechen-Thread (nur, solange noch nichts offen ist) */
  async function arbeite(text, tun) {
    if (lauf) { say("Tropfen arbeitet noch an etwas anderem. Versuche es danach noch einmal.", true); return undefined; }
    lauf = { ab: false, n: 0, von: 0, p: null }; lauf.ende = new Promise(r => { lauf.fertig = r; }); say(text); zeile.start(); zeichne();
    try { return await tun(); } catch (e) { say(e.kind === "abbruch" ? "Abgebrochen." : e.message, e.kind !== "abbruch"); return undefined; } finally { const l = lauf; lauf = null; zeile.ende(); l.fertig(); zeichne(); }
  }
  const dazu = n => { if (!lauf) return; lauf.n += n; zeile.melde(lauf.von ? lauf.n / lauf.von : 0, lauf.n); };
  /** Frage mitten auf der Seite (eigene Fenster kennt Discord nicht): knoepfe [[Text, Wert, Art]] → Wert. feld: Vorgabe für ein Textfeld */
  function fragen(text, knoepfe, feld = null) {
    if (frage) frage.fertig(null);
    return new Promise(res => { frage = { text, knoepfe, feld, fertig: x => { frage = null; zeichne(); res(x); } }; zeichne(); });
  }
  const ungesichert = () => !!z && (z.offen ? z.info.geaendert > (z.gesichert || 0) : z.stuecke.length > 0 && !z.sicher) && !(z.neu && z.info && !z.angefasst);

  // ---------------------------------------------------------------- öffnen
  async function auf(datei, griff = null) {
    if (z && !await weg()) return;
    form = ""; z = { name: datei.name, datei, groesse: datei.size, griff, offen: false, id: 0, info: null, pfad: "", wahl: new Set(), suche: "", stuecke: [], gesichert: 0 };
    const b = u.bunde(); if (b.length) await versuchen(b, ""); else { form = "schloss"; say("Womit soll sie aufgehen? Wähle den Schlüsselbund oder nimm den Wiederherstellungsschlüssel."); zeichne(); }
  }
  async function versuchen(bunde, whText, beide = false, vonHand = false) {
    let wer = ""; const m = z, r = await arbeite("Laufwerk-Datei öffnen …", async () => {
      const e = await thread(); let d = m.datei;
      if (e.mode !== "worker" && d) { if (d.size > OHNE_THREAD) throw new Error("So große Laufwerk-Dateien brauchen einen eigenen Rechen-Thread (Web Worker) – den gibt es hier nicht."); d = new Uint8Array(await d.arrayBuffer()); }
      const was = { datei: d, groesse: m.groesse, zufall: m.fuellen, stuecke: m.stuecke }; if (vonHand) { wer = await laufwerk(await e.call("lw_kennung", was)); await u.bremse.pruefen(wer); }
      lauf.p = e.call("lw_auf", was, bunde.map(bund), whText, beide); const aus = await lauf.p; if (wer) await u.bremse.ergebnis(wer, aus.passt); return aus;
    });
    if (z !== m) return;
    if (!r) { if (E && !E.worker && E.mode === "worker") { E.stop(); E = null; } form = "schloss"; zeichne(); return; }
    m.kopf = r.name || m.name;
    if (!r.passt) { form = "schloss"; const noch = wer ? await u.bremse.satz(wer) : ""; say(t(m.versuche || bunde.length < 2 ? "Das passt nicht zu dieser Laufwerk-Datei." : "Keiner deiner gespeicherten Schlüsselbunde passt.") + (noch ? " " + t(noch) : ""), true); m.versuche = (m.versuche || 0) + 1; zeichne(); return; }
    Object.assign(m, { id: r.id, info: r, offen: true, stuecke: [], gesichert: m.sicher ? r.geaendert : 0, versuche: 0 }); form = ""; say(r.fach ? "Geheimfach offen." : "Laufwerk-Datei offen."); await lade();
  }
  async function lade() {
    if (!z || !z.offen) return zeichne();
    try {
      if (z.suche.trim()) { ansicht = await rufe("lw_suche", z.id, z.suche.trim(), ZEIGEN); z.info = await rufe("lw_stand", z.id); }
      else { const r = await rufe("lw_liste", z.id, z.pfad); z.info = r; ansicht = r.eintraege.map(e => ({ ...e, voll: (z.pfad ? z.pfad + "/" : "") + e.name })); }
    } catch (e) { ansicht = []; say(e.message, true); if (z.pfad) { z.pfad = ""; return lade(); } }
    const da = new Set(ansicht.map(e => e.voll)); for (const p of z.wahl) if (!da.has(p)) z.wahl.delete(p);
    zeichne();
  }
  const gehe = pfad => { z.pfad = pfad; z.suche = ""; z.wahl.clear(); schauWeg(); return lade(); };

  // ---------------------------------------------------------------- sperren, schließen
  /** Schlüssel weg: Rechen-Thread beenden. Geändertes bleibt verschlüsselt hier und ist nach dem Entsperren wieder da. */
  async function sperren() {
    if (lauf) { stoppe(); await lauf.ende; }
    if (frage) frage.fertig(null);
    schauWeg(); wh = null;
    if (z && z.offen) { const g = z.info.geaendert, sicher = !ungesichert(); try { z.stuecke = g || !z.datei ? await rufe("lw_stuecke", z.id) : []; } catch { /* Rechen-Thread weg: dann gilt die Datei */ } Object.assign(z, { offen: false, id: 0, sicher, wahl: new Set() }); form = "schloss"; }
    if (E) { E.stop(); E = null; } ansicht = []; zeichne();
  }
  /** Laufwerk-Datei weglegen → true, wenn sie weg ist */
  async function weg() {
    if (!z) return true;
    if (lauf) { say("Wird gleich geschlossen – der Auftrag läuft noch."); stoppe(); await lauf.ende; }
    if (ungesichert()) {
      const a = await fragen("Das Geänderte ist noch nicht gespeichert.", [["Speichern", "ja", "pri"], ["Verwerfen", "nein", "bad"], ["Abbrechen", null]]);
      if (!a) return false;
      if (a === "ja") { if (!z.offen) { say("Dafür muss sie offen sein. Bitte erst entsperren.", true); return false; } if (!await speichern()) return false; }
    }
    await sperren(); z = null; form = ""; say("Laufwerk-Datei gesperrt."); zeichne(); return true;
  }

  // ---------------------------------------------------------------- speichern
  /** Der ganze Inhalt der Reihe nach; Leeres in einer neuen Datei auf Wunsch als Zufall */
  async function* teile(m, stuecke) {
    if (!(m.fuellen && !m.datei)) { yield zusammen(m.datei, m.groesse, stuecke); return; }
    let p = 0; const zufall = async function* (bis) { while (p < bis) { pruefe(); const n = Math.min(ZUFALL, bis - p); p += n; yield await rufe("lw_zufall", n); } };
    for (const [ab, d] of stuecke) { yield* zufall(ab); yield d; p = ab + (d.length ?? d.size); }
    yield* zufall(m.groesse);
  }
  async function schreibe(m, ziel) {
    const st = await rufe("lw_stuecke", m.id); lauf.von = m.groesse;
    const am_stueck = ziel.direkt ? 1 << 25 : Infinity;                    // in eine Datei: in Stücken, mit Balken und „Abbrechen“; in die Downloads: der Browser setzt sie selbst zusammen
    try { for await (const x of teile(m, st)) for (let i = 0, n = x.length ?? x.size; i < n; i += am_stueck) { pruefe(); const b = n > am_stueck ? x.slice(i, i + am_stueck) : x; await ziel.schreiben(b); dazu(b.length ?? b.size); } const f = await ziel.fertig(); return ziel.griff ? await ziel.griff.getFile() : f; } catch (e) { await ziel.weg(); throw e; }
  }
  async function speichern() {
    const m = z;
    if (m.griff && m.datei) return !!await arbeite(m.groesse > 1 << 30 ? "Speichere – der Browser schreibt dafür die ganze Datei neu, das dauert etwas …" : "Speichere …", async () => {
      const f = await flicken(m.griff, await rufe("lw_stuecke", m.id)); await rufe("lw_gespeichert", m.id, f); m.datei = f; await danach(m); say(fill("Gespeichert: {0}", m.name)); return true;
    });
    let ziel; try { ziel = await senke(m.name, { groesse: m.fuellen && !m.datei ? m.groesse : 0, arten: ART }); } catch (e) { say(e.message, true); return false; }
    if (!ziel) return false;
    return !!await arbeite("Speichere …", async () => {
      const f = await schreibe(m, ziel);
      if (ziel.griff) { await rufe("lw_gespeichert", m.id, f); Object.assign(m, { datei: f, griff: ziel.griff, name: ziel.name }); await danach(m); say(fill("Gespeichert: {0}", m.name)); return true; }
      u.download(f, m.name); m.gesichert = (await rufe("lw_stand", m.id)).geaendert; m.angefasst = false;
      say(m.neu ? fill("„{0}“ liegt bei deinen Downloads.", m.name) : fill("Die neue Fassung von „{0}“ liegt bei deinen Downloads. Ersetze damit die alte Datei.", m.name)); return true;
    });
  }
  async function danach(m) { m.neu = m.angefasst = false; m.gesichert = 0; m.info = await rufe("lw_stand", m.id); }

  // ---------------------------------------------------------------- herausholen, ansehen
  async function* strom(pfad) {
    const a = await rufe("lw_holen", z.id, pfad);
    try { for (;;) { pruefe(); const s = await rufe("lw_stueck", a.auftrag); if (s.ende) return; yield s.data; dazu(s.data.length); } } finally { rufe("lw_ab", a.auftrag).catch(() => {}); }
  }
  const alsBlob = async e => { const s = await senke(e.name, { waehlen: false, groesse: e.groesse }); lauf.von = e.groesse; try { for await (const x of strom(e.voll)) await s.schreiben(x); return await s.fertig(); } catch (x) { await s.weg(); throw x; } };
  const gewaehlt = () => ansicht.filter(e => z.wahl.has(e.voll));
  async function heraus() {
    const w = gewaehlt(), m = z;
    if (w.length === 1 && !w[0].ordner) {
      const e = w[0]; if (e.verweis) return say("Das ist nur ein Verweis auf eine andere Datei.", true);
      const s = await senke(e.name, { groesse: e.groesse }); if (!s) return;
      return arbeite(fill("Hole {0} heraus …", e.name), async () => { lauf.von = e.groesse; try { for await (const x of strom(e.voll)) await s.schreiben(x); const f = await s.fertig(); if (f) u.download(f, e.name); } catch (x) { await s.weg(); throw x; } say(fill("Dateien herausgeholt: {0} ({1}).", 1, fmtSize(e.groesse))); });
    }
    let ziel = null; if (kannSchreiben()) try { ziel = await showDirectoryPicker({ mode: "readwrite" }); } catch (e) { if (e.name === "AbortError") return; }
    return arbeite("Dateien herausholen", async () => {
      const alle = await rufe("lw_baum", m.id, w.length ? w.map(e => e.voll) : [m.pfad]), ab = !w.length && m.pfad ? m.pfad.split("/").pop().length + 1 : 0, verweise = alle.filter(e => e.verweis).length;
      const ein = alle.filter(e => !e.verweis).map(e => ({ teile: ["", ...e.pfad.slice(ab).split("/").filter(Boolean)], ordner: e.ordner, mtime: e.zeit, groesse: e.groesse, strom: () => strom(e.voll) })).filter(e => e.teile.length > 1);
      const o = einordnen(ein), name = (w.length === 1 ? w[0].name : m.pfad.split("/").pop()) || m.info.name || t("Ordner"); lauf.von = o.dateien.reduce((s, d) => s + d.groesse, 0) || 1; let wo;
      if (w.length === 1 && w[0].ordner) for (const l of [o.ordner, o.dateien]) l.forEach((x, i) => { const p = (x.pfad ?? x).split("/").slice(1).join("/"); if (x.pfad) x.pfad = p; else l[i] = p; });      // der Ordner selbst wird der neue Ordner
      o.ordner = o.ordner.filter(Boolean);
      if (ziel) wo = `${ziel.name}/${await inOrdner(o, name, ziel)}`; else { const b = await zipBauen(o); wo = name + ".zip"; u.download(b, wo, "application/zip"); }
      say(fill("Dateien herausgeholt: {0} ({1}).", o.dateien.length, fmtSize(o.dateien.reduce((s, d) => s + d.groesse, 0))) + " → " + wo + (verweise ? " " + fill("{0} Verknüpfungen o. Ä. übersprungen.", verweise) : ""));
    });
  }
  function schauWeg() { if (schau && schau.url) URL.revokeObjectURL(schau.url); schau = null; }
  /** Bild, Ton, Film und Text gleich hier; alles andere herausholen */
  async function ansehen(e) {
    if (e.ordner) return gehe(e.voll);
    if (e.verweis) return say("Das ist nur ein Verweis auf eine andere Datei.", true);
    const typ = mimeOf(e.name); z.wahl = new Set([e.voll]);
    if (!/^(image|video|audio|text)\//.test(typ)) { say(fill("„{0}“ lässt sich hier nicht anzeigen. „Herausholen…“ speichert sie.", e.name)); return zeichne(); }
    schauWeg();
    await arbeite(fill("Hole {0} heraus …", e.name), async () => {
      const b = await alsBlob(e); if (/^text\//.test(typ)) schau = { e, text: await b.slice(0, 200000).text(), mehr: b.size > 200000 };
      else if (typ === "image/svg+xml") schau = { e, typ, src: vorschau(new Uint8Array(await b.arrayBuffer()), typ) };
      else { const url = URL.createObjectURL(b.slice(0, b.size, typ)); schau = { e, typ, src: url, url }; }
      say(fill("„{0}“ ist offen. Beim Schließen verschwindet die Kopie dafür wieder.", e.name));
    });
  }

  // ---------------------------------------------------------------- hineinlegen, ändern
  /** liste: [{teil: [Ordner …], name, datei (null = nur der Ordner)}] */
  async function hinein(liste) {
    if (!liste.length || !z || !z.offen || z.info.nur) return;
    const m = z, oben = [...new Set(liste.map(x => x.teil[0] ?? x.name))]; let rein, doppelt, ersetzen = false;
    try { rein = await rufe("lw_namen", m.id, m.pfad, oben, false); doppelt = await rufe("lw_da", m.id, m.pfad, rein); } catch (e) { return say(e.message, true); }
    if (doppelt.length) {
      const a = await fragen(fill("Das gibt es hier schon: {0}", doppelt.slice(0, 4).join(", ") + (doppelt.length > 4 ? " …" : "")) + "\n" + t("Ersetzen? Bei „Nein“ kommen die neuen mit einer Nummer dazu."), [["Ersetzen", "ja", "pri"], ["Nein", "nein"], ["Abbrechen", null]]);
      if (!a) return; ersetzen = a === "ja";
    }
    await arbeite("Dateien hineinlegen", async () => {
      const neu = new Map(ersetzen ? [] : oben.map((n, i) => [n, i])), namen = ersetzen ? [] : await rufe("lw_namen", m.id, m.pfad, oben, true), schlecht = []; let gut = 0, byte = 0;
      lauf.von = liste.reduce((s, x) => s + (x.datei ? x.datei.size : 0), 0) || 1; m.angefasst = true;
      try {
        for (const x of liste) {
          pruefe(); const teil = x.teil.length && neu.has(x.teil[0]) ? [namen[neu.get(x.teil[0])], ...x.teil.slice(1)] : x.teil; let a;
          try {
            const d = x.datei && E.mode !== "worker" ? new Uint8Array(await x.datei.arrayBuffer()) : x.datei;
            a = await rufe("lw_legen", m.id, m.pfad, teil, x.name, d, x.datei ? x.datei.lastModified / 1000 : 0, ersetzen); if (!a.auftrag) continue;
            for (;;) { const r = await rufe("lw_weiter", a.auftrag); dazu(r.n); if (r.fertig) break; if (lauf.ab) { await rufe("lw_ab", a.auftrag); throw Abbruch(); } }
            gut++; byte += x.datei.size;
          } catch (e) { if (e.kind === "abbruch") throw e; schlecht.push([x.name, e.message]); if (/genug Platz/.test(e.message)) break; }
        }
      } finally { await lade(); }
      say(fill("Dateien hineingelegt: {0} ({1}). Die Originale sind noch da.", gut, fmtSize(byte)) + (schlecht.length ? " " + fill("{0} nicht: „{1}“ – {2}", schlecht.length, schlecht[0][0], t(schlecht[0][1])) : ""), !!schlecht.length);
    });
  }
  const ausDateien = files => files.map(f => { const p = (f.webkitRelativePath || f.name).split("/"); return { teil: p.slice(0, -1), name: p[p.length - 1], datei: f }; });
  /** Aus dem Dateifenster gezogen: Dateien und Ordner */
  async function gezogen(dt) {
    const oben = [...dt.items].map(i => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean), liste = []; if (!oben.length) return ausDateien([...dt.files]);
    const lies = async (e, teil) => {
      if (e.isFile) { liste.push({ teil, name: e.name, datei: await new Promise((ja, nein) => e.file(ja, nein)) }); return; }
      const l = e.createReader(), hier = [...teil, e.name]; let leer = true;
      for (;;) { const x = await new Promise((ja, nein) => l.readEntries(ja, nein)); if (!x.length) break; leer = false; for (const k of x) await lies(k, hier); }
      if (leer) liste.push({ teil: hier, name: "", datei: null });
    };
    for (const e of oben) await lies(e, []); return liste;
  }
  const aendern = async (op, ...a) => { try { z.angefasst = true; await rufe(op, z.id, ...a); } catch (e) { say(e.message, true); } await lade(); };
  const ordnerNeu = async () => { const n = await fragen("Name des Ordners:", [["OK", true, "pri"], ["Abbrechen", null]], ""); if (n && n.trim()) await aendern("lw_ordner", z.pfad, n.trim()); };
  const umbenennen = async () => { const [e] = gewaehlt(), n = await fragen("Neuer Name:", [["OK", true, "pri"], ["Abbrechen", null]], e.name); if (n && n.trim() && n.trim() !== e.name) await aendern("lw_um", e.voll, n.trim()); };
  const loeschen = async () => {
    const w = gewaehlt(), was = w.length === 1 ? `„${w[0].name}“` : fill("{0} Einträge", w.length);
    if (await fragen(fill("{0} aus der Laufwerk-Datei löschen? Das lässt sich nicht zurückholen.", was), [["Löschen", true, "bad"], ["Abbrechen", null]])) { schauWeg(); await aendern("lw_weg", w.map(e => e.voll)); }
  };

  // ---------------------------------------------------------------- Teile der Seite
  const wahlBund = (alle, dazuText) => h("select", {}, dazuText ? h("option", { value: "" }, dazuText) : null, alle.map((k, i) => h("option", { value: String(i) }, roh(k.name))));
  function schlossKarte() {
    const alle = u.bunde(), sel = wahlBund(alle, alle.length > 1 ? "alle der Reihe nach probieren" : null), feld = h("textarea", { rows: 3, spellcheck: false, autocomplete: "off" });
    const nimm = async f => { const k = wh2AusText(f || ""); if (!k) return say("In der Datei steht kein Wiederherstellungsschlüssel mit 512 Zeichen.", true); feld.value = k; await los(); };
    const los = () => {
      if (feld.value.trim()) { if (!wh2Lesen(feld.value)) return say("Das sind keine 512 gültigen Zeichen – bitte die Datei laden oder den Schlüssel ganz einfügen.", true); return versuchen([], feld.value, (z.versuche || 0) > 0, true); }
      if (!alle.length) return say("Hier ist kein Schlüsselbund gespeichert. Nimm den Wiederherstellungsschlüssel oder lege den Schlüsselbund auf der Seite „Schlüssel“ an.", true);
      return versuchen(sel.value === "" ? alle : [alle[+sel.value]], "", (z.versuche || 0) > 0, sel.value !== "" || !u.bunde().length);
    };
    return u.karte(roh(t("Laufwerk-Datei öffnen") + ": " + (z.kopf || z.name)), ungesichert() ? note("Sie ist gesperrt. Das Geänderte ist noch nicht gespeichert, aber verschlüsselt noch da.") : null, alle.length ? h("label", {}, "Schlüsselbund:", " ", sel) : null,
      h("label", {}, "Oder mit dem Wiederherstellungsschlüssel (512 Zeichen):", feld),
      h("div", { class: "row" }, h("button", { onclick: async () => { const [f] = await u.pick(".txt,text/plain"); if (f) await nimm(f.size > 65536 ? "" : await f.text()); } }, "Aus Datei…"),
        h("button", { onclick: async () => { try { const x = await u.karten.lesen(); if (x) await nimm(x); } catch (e) { say(e.message, true); } } }, "Aus Foto oder Scan…")),
      h("div", { class: "row" }, h("button", { class: "pri", onclick: los }, "Entsperren"), h("button", { onclick: weg }, "Schließen")));
  }
  function neuKarte() {
    const alle = u.bunde(), name = h("input", { type: "text", value: t("Tropfen"), maxlength: 60 }), gr = h("input", { type: "text", value: "1 GB", list: "trpf-lw-gr", style: "width:8em" }), sel = wahlBund(alle), st = h("p", { class: "trpf-lw-st" });
    const staerke = () => { if (!alle.length) return; const b = bundBits(alle[+sel.value]), ok = b >= MIN_BITS; st.textContent = fill(ok ? "≈{0} Bit – alle vier Teile zusammen." : "≈{0} Bit – zu schwach für ein Laufwerk (mindestens {1} Bit; der öffentliche Standard-Schlüsselbund zählt nicht).", ganz(b), MIN_BITS); st.classList.toggle("warnung", !ok); };
    const mitWh = h("input", { type: "checkbox", checked: true }), zufall = h("input", { type: "checkbox" }), mehr = h("input", { type: "checkbox" }); sel.onchange = staerke; staerke();
    const los = async () => {
      let groesse; try { groesse = groesseLesen(gr.value); if (groesse < KLEINSTE) throw new Error("Zu klein – eine Laufwerk-Datei braucht mindestens 64 MB."); } catch (e) { return say(e.message, true); }
      if (!alle.length) return say("Lege auf der Seite „Schlüssel“ zuerst einen Schlüsselbund an.", true);
      const k = alle[+sel.value], n = name.value.trim() || "Tropfen", o = { groesse, name: n, bund: bund(k), bundName: k.name, mitWh: mitWh.checked, zusatz: mehr.checked, zufall: zufall.checked };
      if (bundBits(k) < MIN_BITS) return say("Dieser Schlüsselbund ist zu schwach oder öffentlich bekannt. Lege auf der Seite „Schlüssel“ zuerst einen eigenen an.", true);
      if (z && !await weg()) return;
      const r = await arbeite("Laufwerk-Datei anlegen …", async () => { const e = await thread(); lauf.p = e.call("lw_neu", o); return lauf.p; }); if (!r) { if (E && !E.worker) { E.stop(); E = null; } return; }
      z = { name: n.replace(/[\\/:*?"<>|\x00-\x1f]+/g, "-") + ENDUNG, datei: null, groesse, griff: null, offen: true, id: r.id, info: r, kopf: r.name, pfad: "", wahl: new Set(), suche: "", stuecke: [], gesichert: 0, fuellen: zufall.checked, neu: true };
      form = ""; wh = r.wh ? { text: r.wh, name: n } : null; say("Laufwerk-Datei angelegt. Lege Dateien hinein und speichere sie dann."); await lade();
    };
    return u.karte("Neue Laufwerk-Datei", h("datalist", { id: "trpf-lw-gr" }, GROESSEN.map(g => h("option", { value: g }))), h("label", {}, "Name:", " ", name), h("div", { class: "row" }, h("label", {}, "Größe:", " ", gr)),
      alle.length ? h("label", {}, "Schlüsselbund:", " ", sel) : note("Lege auf der Seite „Schlüssel“ zuerst einen Schlüsselbund an."), st,
      h("label", {}, mitWh, " ", "Wiederherstellungsschlüssel machen (512 Zeichen) – falls der Schlüsselbund verloren geht"),
      h("label", {}, zufall, " ", "Leeren Platz mit Zufall füllen (dauert länger; dann sieht man der Datei nicht an, wie voll sie ist)"), h("label", {}, mehr, " ", "Vier Zusatz-Schichten über S3 legen (langsamer)"),
      h("div", { class: "row" }, h("button", { class: "pri", onclick: los }, "Anlegen"), h("button", { onclick: () => { form = ""; zeichne(); } }, "Abbrechen")));
  }
  function whKarte() {
    let da = false; const fertig = h("button", { class: "pri", onclick: () => { if (!da) return say("Bitte erst speichern, kopieren oder drucken. Ohne Schlüsselbund und ohne diesen Schlüssel sind die Daten für immer weg.", true); wh = null; zeichne(); } }, "Fertig – er ist gesichert");
    const datei = () => {
      const d = new Date(), z2 = x => String(x).padStart(2, "0"), text = [fill("Tropfen-Laufwerk: {0}", wh.name), fill("Laufwerk-Datei: {0}", z.name), `${d.getFullYear()}-${z2(d.getMonth() + 1)}-${z2(d.getDate())} ${z2(d.getHours())}:${z2(d.getMinutes())}`, "", t("Wiederherstellungsschlüssel (512 Zeichen):"), wh.text, "",
        t("Zum Entsperren: Fenster „Laufwerke“, dort „Entsperren…“, dann „Aus Datei…“ und diese Datei wählen.")].join("\n") + "\n";
      u.download(new TextEncoder().encode(text), t("Tropfen-Wiederherstellungsschluessel") + "-" + (wh.name.replace(/[\\/:*?"<>|\x00-\x1f]+/g, "-").trim() || "Tropfen") + ".txt", "text/plain;charset=utf-8"); da = true; say("Liegt bei deinen Downloads. Hebe die Datei gut auf, am besten auf einem USB-Stick.");
    };
    return u.karte("Wiederherstellungsschlüssel – unbedingt sichern", h("p", {}, "Mit diesem Schlüssel kommst du an deine Daten, wenn der Schlüsselbund verloren geht. Ohne Schlüsselbund UND ohne diesen Schlüssel sind die Daten für immer weg – auch Tropfen kann dann nicht helfen. Speichere ihn als Datei, am besten auf einem USB-Stick, der nicht beim PC liegt."),
      h("pre", { class: "trpf-lw-wh", "data-notr": "1" }, roh(wh.text)), h("div", { class: "row" }, h("button", { class: "pri", onclick: datei }, "Als Datei speichern"),
        h("button", { onclick: async () => { const s = await u.kopieren(wh.text); if (s) { da = true; say(s); } else say("Kopieren nicht erlaubt – der Text ist markiert (Strg+C).", true); } }, "Kopieren"),
        h("button", { onclick: () => { say(u.karten.drucken([{ ...wiederKarte(wh.text, u.T), was: fill("Wiederherstellungsschlüssel für das Laufwerk „{0}“", wh.name) }])); da = true; } }, "Notfallkarte drucken…"), fertig));
  }
  /** „Geheimfach…“: ein neues im freien Platz anlegen oder ein vorhandenes schützen (inhaltdlg.py FachFenster) */
  function fachKarte() {
    const alle = u.bunde(), sel = wahlBund(alle), platz = z.fachPlatz || 0, mb = n => Math.floor(n / (1 << 20)) + " MB", gr = h("input", { type: "text", value: mb(Math.max(80 << 20, platz * 0.7)), style: "width:8em" }), mitWh = h("input", { type: "checkbox" }), mehr = h("input", { type: "checkbox" });
    let neu = !!platz; const teil = h("div", {}, h("div", { class: "row" }, h("label", {}, "Größe:", " ", gr), h("span", { class: "note" }, fill("höchstens {0}", mb(platz)))), h("label", {}, mehr, " ", "Vier Zusatz-Schichten über S3 legen (langsamer)"),
      h("label", {}, mitWh, " ", "Wiederherstellungsschlüssel machen (512 Zeichen) – falls der Schlüsselbund verloren geht"), note("Eine Datei damit verrät, dass es ein Geheimfach gibt. Ohne sie ist der Schlüsselbund der einzige Weg hinein: Geht er verloren, sind die Daten für immer weg."),
      h("p", { class: "warnung" }, "Wichtig: Speichere außen danach nur noch wenig, oder schütze das Geheimfach vorher hier. Die Laufwerk-Datei zeigt den Platz weiter als frei an; wird er voll, überschreibt sie das Geheimfach."));
    const schutz = note("Tropfen legt dann nichts dorthin, wo das Geheimfach liegt – bis du die Laufwerk-Datei sperrst."), los = h("button", { class: "pri" }), zeig = () => { teil.hidden = !neu; schutz.hidden = neu; los.textContent = t(neu ? "Geheimfach anlegen" : "Schützen"); };
    const art = (wert, text) => h("label", {}, h("input", { type: "radio", name: "trpf-lw-fach", checked: neu === wert, disabled: wert && !platz, onchange: () => { neu = wert; zeig(); } }), " ", text); zeig();
    los.onclick = async () => {
      const k = alle[+sel.value]; if (!k) return say("Lege auf der Seite „Schlüssel“ zuerst einen Schlüsselbund an.", true);
      if (!neu) {
        const r = await arbeite("Suche das Geheimfach …", () => rufe("lw_schutz", z.id, bund(k))); if (r === undefined) return;
        if (r) { form = ""; say("Das Geheimfach ist geschützt, bis du die Laufwerk-Datei sperrst."); await lade(); } else say("Dieser Schlüsselbund passt zu keinem Geheimfach in dieser Laufwerk-Datei.", true); return;
      }
      let groesse; try { groesse = groesseLesen(gr.value); if (groesse < 80 << 20 || groesse > platz) throw new Error(fill("Bitte eine Größe zwischen {0} und {1} angeben.", "80 MB", mb(platz))); if (bundBits(k) < MIN_BITS) throw new Error("Dieser Schlüsselbund ist zu schwach für ein Laufwerk."); } catch (e) { return say(e.message, true); }
      const w = mitWh.checked ? await rufe("lw_whneu") : "";
      const fertig = await arbeite("Geheimfach wird angelegt …", async () => {
        const a = await rufe("lw_fach", z.id, { groesse, bund: bund(k), wh: w, zusatz: mehr.checked, name: "Tropfen" }); lauf.von = z.info.frei; z.angefasst = true;
        for (;;) { const r = await rufe("lw_weiter", a.auftrag); dazu(r.n); if (r.fertig) return true; if (lauf.ab) { await rufe("lw_ab", a.auftrag); throw Abbruch(); } }
      });
      form = ""; if (fertig) { if (w) wh = { text: w, name: "Notiz" }; say("Das Geheimfach ist fertig. Offen ist weiter der äußere Teil. Zum Benutzen: speichern, sperren, dann mit dem anderen Schlüsselbund öffnen."); } await lade();
    };
    return u.karte("Geheimfach", h("p", {}, roh(fill("Ein Geheimfach ist ein zweites, verstecktes Laufwerk im freien Platz von „{0}“. Es bekommt einen eigenen Schlüsselbund. Beim Entsperren entscheidet der Schlüsselbund: Der bisherige öffnet wie immer das Laufwerk, der neue das Geheimfach. Von außen ist es nicht zu erkennen, dort steht nur Zufall.", z.info.name || z.name))),
      art(true, "Ein neues Geheimfach anlegen"), art(false, "Es gibt schon eins, und ich will außen etwas speichern: schützen"), platz ? null : note("Für ein neues ist hier zu wenig Platz: Am Ende müssen mindestens 80 MB frei sein."),
      h("label", {}, "Schlüsselbund für das Geheimfach – ein anderer als außen", " ", sel), teil, schutz, h("div", { class: "row" }, los, h("button", { onclick: () => { form = ""; zeichne(); } }, "Abbrechen")));
  }
  function schauKarte() {
    const { e, typ, src, text, mehr } = schau, stil = "max-width:100%";
    return u.karte(roh(e.name), text !== undefined ? h("pre", { "data-notr": "1" }, roh(text + (mehr ? "\n…" : ""))) : /^image\//.test(typ) ? h("img", { src, style: stil }) : /^video\//.test(typ) ? h("video", { src, controls: true, style: stil }) : h("audio", { src, controls: true, style: stil }),
      h("div", { class: "row" }, h("button", { onclick: () => { schauWeg(); zeichne(); } }, "Schließen")));
  }
  function frageKarte() {
    const f = frage, feld = f.feld === null ? null : h("input", { type: "text", value: f.feld, onkeydown: e => { if (e.key === "Enter") { e.preventDefault(); f.fertig(feld.value); } else if (e.key === "Escape") f.fertig(null); } });
    if (feld) setTimeout(() => { feld.focus(); const i = f.feld.lastIndexOf("."); feld.setSelectionRange(0, i > 0 ? i : f.feld.length); });
    return h("div", { class: "trpf-lw-frage", role: "alertdialog" }, ...t(f.text).split("\n").map(x => h("p", {}, roh(x))), feld, h("div", { class: "row" }, f.knoepfe.map(([x, wert, art]) => h("button", { class: art || "", onclick: () => f.fertig(wert === true && feld ? feld.value : wert) }, x))));
  }
  function liste() {
    const los = !lauf && !frage, w = gewaehlt(), nur = z.info.nur, an = (k, x) => h("button", { disabled: !los || !x, onclick: k[1], class: k[2] || "" }, k[0]), wege = z.pfad ? z.pfad.split("/") : [];
    const dateien = ansicht.filter(e => !e.ordner), zeit = e => (e.zeit ? new Date(e.zeit * 1000).toLocaleString(u.T.lang || "de", { dateStyle: "short", timeStyle: "short" }) : "–");
    const suche = h("input", { type: "search", value: z.suche, placeholder: "Suchen …", "aria-label": "Suchen", class: "trpf-lw-such", oninput: () => { z.suche = suche.value; clearTimeout(suche.t); suche.t = setTimeout(async () => { await lade(); const n = wurzel.querySelector(".trpf-lw-such"); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }, 250); } });
    const alleAn = h("input", { type: "checkbox", "aria-label": "Alle auswählen", checked: ansicht.length > 0 && w.length === ansicht.length, onchange: () => { z.wahl = new Set(alleAn.checked ? ansicht.map(e => e.voll) : []); zeichne(); } });
    const box = h("div", { class: "trpf-lw-liste" }, ansicht.length ? h("div", { class: "trpf-lw-z trpf-lw-k" }, alleAn, h("span", { class: "n" }, "Name"), h("span", { class: "g" }, "Größe"), h("span", { class: "d" }, "Geändert")) : h("p", { class: "note" }, z.suche ? "Nichts gefunden." : nur ? "Hier ist nichts." : "Noch leer. Lege Dateien hinein oder ziehe sie hierher."),
      ansicht.slice(0, ZEIGEN).map(e => h("div", { class: "trpf-lw-z" + (z.wahl.has(e.voll) ? " an" : "") }, h("input", { type: "checkbox", "aria-label": e.name, checked: z.wahl.has(e.voll), onchange: ev => { if (ev.target.checked) z.wahl.add(e.voll); else z.wahl.delete(e.voll); zeichne(); } }),
        h("button", { class: "n" + (e.verweis ? " mut" : ""), disabled: !los, title: z.suche ? e.voll : null, "data-notr": "1", onclick: () => ansehen(e) }, roh((z.suche ? e.voll : e.name) + (e.ordner ? "/" : ""))), h("span", { class: "g" }, roh(e.ordner ? "" : fmtSize(e.groesse))), h("span", { class: "d" }, roh(zeit(e))))));
    if (!nur) {
      box.ondragover = e => { if (e.dataTransfer && [...e.dataTransfer.types].includes("Files")) { e.preventDefault(); e.stopPropagation(); box.classList.add("zieh"); } }; box.ondragleave = () => box.classList.remove("zieh");
      box.ondrop = async e => { e.preventDefault(); e.stopPropagation(); box.classList.remove("zieh"); if (los) await hinein(await gezogen(e.dataTransfer)); };
    }
    const wo = h("div", { class: "trpf-lw-weg", "data-notr": "1" }, [z.info.name || z.name, ...wege].flatMap((x, i, a) => [i ? roh(" / ") : null, i < a.length - 1 ? h("button", { disabled: !los, onclick: () => gehe(wege.slice(0, i).join("/")) }, roh(x)) : h("b", {}, roh(x))]));
    return u.karte("", wo, h("div", { class: "row" }, suche), nur ? note(nur) : null, z.info.warnung ? h("p", { class: "warnung" }, z.info.warnung) : null, z.info.schutz ? note("Das Geheimfach ist geschützt.") : null, box,
      h("p", { class: "note" }, roh(fill("Ordner: {0} · Dateien: {1} ({2}) · frei: {3} von {4}", ansicht.length - dateien.length, dateien.length, fmtSize(dateien.reduce((s, e) => s + e.groesse, 0)), fmtSize(z.info.frei), fmtSize(z.info.platz)))),
      h("div", { class: "row" }, an([w.length ? "Herausholen…" : "Alles herausholen…", heraus], ansicht.length), nur ? null : an(["Dateien hineinlegen…", async () => hinein(ausDateien(await u.pick("*/*", true)))], true), nur ? null : an(["Ordner hineinlegen…", async () => hinein(ausDateien(await ordnerWaehlen(h)))], true),
        nur ? null : an(["Neuer Ordner…", ordnerNeu], true), nur ? null : an(["Umbenennen…", umbenennen], w.length === 1), nur ? null : an(["Löschen…", loeschen, "bad"], w.length), nur || z.info.fach || z.info.schutz ? null : an(["Geheimfach…", async () => { try { z.fachPlatz = await rufe("lw_fachplatz", z.id); } catch { z.fachPlatz = 0; } form = "fach"; zeichne(); }], true)),
      h("div", { class: "row" }, nur ? null : an([z.datei && !z.griff && !kannWaehlen() ? "Neue Fassung speichern" : "Speichern", speichern, "pri"], ungesichert() || z.neu), an(["Sperren und schließen", weg], true),
        ungesichert() || z.neu ? h("span", { class: "warnung" }, z.neu ? "Noch nicht gespeichert – bisher gibt es sie nur hier im Browser." : "Geändert, noch nicht gespeichert.") : null));
  }
  function anfang() {
    const oeffnen = async () => { const r = await waehlen(null, () => u.pick("*/*")); if (r) await auf(...r); };
    const k = u.karte("Laufwerk-Datei – ein Tresor in einer Datei", h("p", {}, "Eine Laufwerk-Datei ist wie ein Tresor in einer einzigen Datei: Ordner und Dateien liegen darin, alles geht durch S1 → S2 → S3. Du öffnest sie in Tropfen auf jedem Gerät. Am PC mit Windows oder Linux kannst du sie auch als richtiges Laufwerk einbinden."),
      h("div", { class: "row" }, h("button", { class: "pri", onclick: oeffnen }, "Laufwerk-Datei öffnen…"), h("button", { onclick: () => { form = "neu"; zeichne(); } }, "Neue Laufwerk-Datei…")),
      note(kannOeffnen() ? "Dateien mit der Endung .tlw. Sie dürfen beliebig groß sein: Gelesen wird nur, was du ansiehst. „Speichern“ schreibt in dieselbe Datei zurück." : "Dateien mit der Endung .tlw. Sie dürfen beliebig groß sein: Gelesen wird nur, was du ansiehst. Dieser Browser darf nicht in deine Dateien schreiben – nach Änderungen bekommst du eine neue Fassung in die Downloads."));
    k.ondragover = e => { if (e.dataTransfer && [...e.dataTransfer.types].includes("Files")) { e.preventDefault(); e.stopPropagation(); } };
    k.ondrop = async e => { e.preventDefault(); e.stopPropagation(); const i = e.dataTransfer.items[0], [f] = e.dataTransfer.files; const g = i && i.getAsFileSystemHandle ? await i.getAsFileSystemHandle().catch(() => null) : null; if (f) await auf(f, g && g.kind === "file" && g.createWritable ? g : null); };
    return k;
  }
  const ganze = () => u.karte("Ganze Laufwerke, USB-Sticks und Ordner", h("p", {}, "Die verschlüsselt die Tropfen-App am PC mit Windows oder Linux, wie BitLocker. USB-Sticks, die am PC ganz verschlüsselt wurden, öffnet die App auch am Handy und auf dem Mac. Browser und Discord dürfen das nicht. Eine Laufwerk-Datei auf dem Stick geht dagegen überall auf."));
  function zeichne() {
    if (u.fremd) { wurzel.replaceChildren(u.karte("Laufwerk-Datei – ein Tresor in einer Datei", h("p", {}, u.fremd.text), h("button", { class: "pri", onclick: u.fremd.tun }, u.fremd.knopf)), ganze()); return; }
    const k = [frage ? frageKarte() : null, zeile.el];
    if (!z) k.push(form === "neu" ? neuKarte() : anfang(), ganze());
    else if (!z.offen) k.push(form === "schloss" && !lauf ? schlossKarte() : null);
    else if (wh) k.push(whKarte());
    else k.push(form === "fach" ? fachKarte() : null, schau ? schauKarte() : null, liste());
    if (lauf) for (const x of k) if (x && x !== zeile.el && !x.classList.contains("trpf-lw-frage")) for (const b of x.querySelectorAll("button,input,select,textarea")) b.disabled = true;
    zeile.el.hidden = !lauf; wurzel.replaceChildren(...k.filter(Boolean));
  }
  const halt = e => { if (ungesichert()) { e.preventDefault(); e.returnValue = true; } }; if (!u.fremd) window.addEventListener("beforeunload", halt);      // „Seite wirklich verlassen?“
  return { seite: () => { zeichne(); return wurzel; }, ende: () => { window.removeEventListener("beforeunload", halt); if (E) E.stop(); E = z = null; }, auf, sperren, ungesichert, get offen() { return !!z && z.offen; }, get arbeitet() { return !!lauf; }, _z: () => z, _hinein: hinein };
}

export const LW_CSS = `
.trpf-lw{min-width:0}.trpf-lw-liste{border:1px solid var(--bd,var(--border-subtle,#5558));border-radius:8px;max-height:min(60vh,560px);overflow:auto;margin:8px 0}.trpf-lw-liste.zieh{outline:3px dashed var(--pri,#5865f2);outline-offset:2px}.trpf-lw-liste>p{padding:18px 12px;margin:0}
.trpf-lw-z{display:grid;grid-template-columns:auto minmax(0,1fr) 6.5em 9.5em;gap:10px;align-items:center;padding:2px 10px;border-bottom:1px solid var(--bd,var(--border-subtle,#5554))}.trpf-lw-z:last-child{border-bottom:0}.trpf-lw-z.an{background:var(--sel,rgba(88,101,242,.18))}
.trpf-lw .trpf-lw-z button.n{all:unset;box-sizing:border-box;cursor:pointer;padding:8px 0;min-width:0;overflow-wrap:anywhere;width:100%}.trpf-lw .trpf-lw-z button.n:hover{text-decoration:underline}.trpf-lw .trpf-lw-z button.n:focus-visible{outline:2px solid var(--pri,#5865f2);outline-offset:-2px}.trpf-lw-z .mut{opacity:.6}
.trpf-lw-z .g{text-align:right;white-space:nowrap}.trpf-lw-z .d{white-space:nowrap;opacity:.8}.trpf-lw-k{position:sticky;top:0;background:var(--card,var(--modal-background,var(--background-primary,#313338)));font-weight:600;z-index:1;padding:8px 10px}.trpf-lw-z input{width:18px;height:18px;margin:0}
.trpf-lw-weg{display:flex;flex-wrap:wrap;gap:2px 6px;align-items:center;overflow-wrap:anywhere}.trpf-lw .trpf-lw-weg button{all:unset;cursor:pointer;color:var(--lnk,var(--text-link,#00a8fc));padding:4px 0}.trpf-lw .trpf-lw-weg button:hover{text-decoration:underline}
.trpf-lw-frage{border:2px solid var(--pri,#5865f2);border-radius:10px;padding:10px 14px;margin:0 0 12px;background:var(--card,var(--background-secondary,transparent))}.trpf-lw-frage p{margin:4px 0}.trpf-lw .row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}
.trpf-lw-wh{white-space:pre-wrap;word-break:break-all;font:14px/1.5 ui-monospace,Consolas,monospace;user-select:all}.trpf-lw pre{max-height:50vh;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}.trpf-lw .trpf-lw-such{max-width:320px}
@media (max-width:560px){.trpf-lw-z{grid-template-columns:auto minmax(0,1fr) auto}.trpf-lw-z .d{display:none}}
`;
