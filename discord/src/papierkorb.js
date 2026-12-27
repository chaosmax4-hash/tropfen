// Papierkorb für Schlüsselbunde (3.9.7) und die letzten 5 Fassungen des Sync-Tresors – wie tropfen/data/papierkorb.py und sync.py der App:
// Gelöschtes, Überschriebenes und vom Geräte-Sync Ersetztes bleibt 30 Tage auf diesem Gerät. Der Eintrag „papierkorb“ liegt in derselben Ablage
// wie die Schlüsselbunde und wird mit ihnen geschützt (tresor.js). Er wandert nicht mit dem Geräte-Sync.
export const TAGE = 30, MAX = 200, FASSUNGEN_MAX = 5;
const TAG = 86400000, MAX_FASSUNG = 1 << 19;                  // größere Tresore hebt der Browser nicht fünfmal auf (Speichergrenze)
export const GRUENDE = { geloescht: "gelöscht", ersetzt: "überschrieben", sync: "vom Geräte-Sync gelöscht", "sync-ersetzt": "vom Geräte-Sync ersetzt" };
const FELDER = ["s1_master", "s2_master", "s3_master", "s3_zusatzschluessel"], fold = s => String(s || "").normalize("NFKC").toLocaleLowerCase();
export const gleicherInhalt = (a, b) => FELDER.every(k => (a[k] || "") === (b[k] || ""));
const kennung = () => Array.from(crypto.getRandomValues(new Uint8Array(6)), x => x.toString(16).padStart(2, "0")).join("");

/** Neueste zuerst, ohne Abgelaufenes. Liegt eine Zeit in der Zukunft (die Uhr ging einmal vor), zählt sie ab jetzt. */
export function aufraeumen(liste, jetzt = Date.now()) {
  return (Array.isArray(liste) ? liste : []).filter(x => x && x.kr && typeof x.kr.name === "string" && Number.isFinite(x.zeit))
    .map(x => (x.zeit > jetzt + TAG ? { ...x, zeit: jetzt } : x)).filter(x => jetzt - x.zeit <= TAGE * TAG).sort((a, b) => b.zeit - a.zeit).slice(0, MAX);
}
/** Was ein Abgleich gelöscht oder ersetzt hat: [{grund, kr}] */
export function unterschied(vorher, nachher) {
  const da = new Map(nachher.map(k => [k.id, k]));
  return vorher.flatMap(k => { const n = da.get(k.id); return !n ? [{ grund: "sync", kr: k }] : gleicherInhalt(k, n) ? [] : [{ grund: "sync-ersetzt", kr: k }]; });
}

export class Papierkorb {
  constructor(tresor) { this.tresor = tresor; this.kette = Promise.resolve(); }
  _reihe(fn) { const p = this.kette.then(fn, fn); this.kette = p.catch(() => {}); return p; }          // Lesen und Schreiben gehören zusammen
  async _alle() { return aufraeumen(await this.tresor.lesen("papierkorb", [])); }
  _aendern(fn) { return this._reihe(async () => { const alt = await this._alle(), neu = fn(alt); if (neu !== alt) await this.tresor.schreiben("papierkorb", neu); return neu; }); }
  liste() { return this._reihe(async () => (await this._alle()).map(x => ({ ...x, noch: Math.max(1, TAGE - Math.floor(Math.max(0, Date.now() - x.zeit) / TAG)) }))); }
  /** [{grund, kr}] hineinlegen – erst wenn das geklappt hat, darf der Aufrufer löschen. */
  hinein(eintraege) { return eintraege.length ? this._aendern(l => aufraeumen(eintraege.map(x => ({ id: kennung(), zeit: Date.now(), grund: x.grund, kr: x.kr })).concat(l))) : Promise.resolve(); }
  /** Zurückholen: speichern(neue Liste) legt sie ab, erst danach verschwindet der Eintrag. Gibt es dort inzwischen einen ANDEREN mit diesem
   *  Namen, heißt der zurückgeholte „Name (2)“. -> Name */
  async zurueck(id, keyrings, speichern) {
    const x = (await this.liste()).find(e => e.id === id); if (!x) throw new Error("Dieser Eintrag ist nicht mehr da.");
    const da = new Map(keyrings.map(k => [fold(k.name), k])); let name = x.kr.name, i = 1;
    if (!(da.has(fold(name)) && gleicherInhalt(da.get(fold(name)), x.kr))) {
      while (da.has(fold(name))) { const z = ` (${++i})`; name = Array.from(x.kr.name).slice(0, 60 - z.length).join("").trimEnd() + z; }
      const kr = { ...x.kr, name }; if (name !== x.kr.name) { delete kr._bund; delete kr._bundPw; }
      if (keyrings.some(k => k.id === kr.id)) kr.id = "k" + kennung();         // sonst dieselbe Kennung: Kanäle, die ihn benutzt haben, finden ihn wieder
      await speichern(keyrings.concat(kr).sort((a, b) => fold(a.name).localeCompare(fold(b.name))));
    }
    await this.weg(id); return name;
  }
  weg(id) { return this._aendern(l => l.filter(x => x.id !== id)); }
  leeren() { return this._aendern(() => []); }
}

/** Die letzten 5 Tresore, die dieses Gerät am Ablageort überschrieben hat – verschlüsselt mit dem Sync-Passwort, so wie sie dort lagen. */
export class Fassungen {
  constructor(laden, speichern) { this.laden = laden; this.speichern = speichern; }
  async liste() { const l = await this.laden("sync_fassungen"); return Array.isArray(l) ? l.filter(x => x && typeof x.b === "string" && Number.isFinite(x.zeit)) : []; }
  async merken(blobs) {
    let l = await this.liste(); const vorher = l.length ? l[0].b : null;
    for (const b of blobs) {
      if (b.length > MAX_FASSUNG) continue;
      let s = ""; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768)); s = btoa(s);
      if (!l.some(x => x.b === s)) l = [{ zeit: Date.now(), b: s }, ...l].slice(0, FASSUNGEN_MAX);
    }
    if (l.length && l[0].b !== vorher) await this.speichern("sync_fassungen", l);
  }
  static blob(x) { return Uint8Array.from(atob(x.b), c => c.charCodeAt(0)); }
}

// ---------- Anzeige ----------
const zweimal = (h, T, text, frage, tun) => {                 // Knopf mit Rückfrage auf dem Knopf selbst
  let t = 0; const b = h("button", { class: "bad", onclick: () => { if (!t) { b.textContent = T(frage); t = setTimeout(() => { t = 0; b.textContent = T(text); }, 4000); return; } clearTimeout(t); t = 0; tun(); } }, text);
  return b;
};
const wann = (ms, T) => new Date(ms).toLocaleString(T.lang || "de", { dateStyle: "short", timeStyle: "short" }), roh = s => document.createTextNode(s);

/** Aufklappbarer Abschnitt, der auf- oder zugeklappt bleibt, auch wenn die Seite neu gezeichnet wird (wer: Papierkorb oder Fassungen) */
const klappe = (h, wer, ...inhalt) => { const d = h("details", { open: !!wer.auf, ontoggle: () => { wer.auf = d.open; } }, ...inhalt); return d; };

/** Abschnitt „Papierkorb (n)“ – unsichtbar, solange nichts darin liegt. keyrings(): jetzige Liste, speichern(neue Liste), nachher(): Seite neu
 *  zeichnen, say(Satz, schlimm) */
export function korbView({ h, T, fill, korb, keyrings, speichern, nachher, say }) {
  const box = h("div", { class: "trpf-korb" });
  const zeigen = async () => {
    let l; try { l = await korb.liste(); } catch (e) { box.replaceChildren(roh(T(e.message))); return; }
    if (!l.length) { box.replaceChildren(); return; }
    const tun = fn => async () => { try { const satz = await fn(); if (satz) { nachher(); say(satz); } } catch (e) { say(e.message, true); } await zeigen(); };
    box.replaceChildren(klappe(h, korb, h("summary", {}, fill("Papierkorb ({0})", l.length)),
      h("p", {}, "Was du löschst oder überschreibst und was der Geräte-Sync ersetzt, bleibt hier noch 30 Tage. Danach verschwindet es von selbst. Jedes Gerät hat seinen eigenen Papierkorb."),
      l.map(x => h("div", { class: "trpf-weg" }, h("b", {}, roh(x.kr.name)), h("span", {}, T(GRUENDE[x.grund] || GRUENDE.geloescht), roh(`, ${wann(x.zeit, T)} · `), x.noch === 1 ? T("noch 1 Tag") : fill("noch {0} Tage", x.noch)),
        h("button", { onclick: tun(async () => fill("„{0}“ ist wieder bei deinen Schlüsselbunden.", await korb.zurueck(x.id, keyrings(), speichern))) }, "Zurückholen"),
        zweimal(h, T, "Endgültig löschen…", "Wirklich endgültig löschen?", tun(async () => { await korb.weg(x.id); return fill("„{0}“ ist endgültig gelöscht.", x.kr.name); })))),
      zweimal(h, T, "Papierkorb leeren…", "Wirklich alles endgültig löschen?", tun(async () => { await korb.leeren(); return "Der Papierkorb ist leer."; }))));
  };
  zeigen(); return box;
}

/** Abschnitt „Ältere Fassungen des Tresors (n)“. holen(blob, pw) -> {fehlt, anders, gleich} (Worker), uebernehmen(neue Liste, ersetzte) speichert */
export function fassungenView({ h, T, fill, fassungen, pw, oeffnen, uebernehmen, say }) {
  const box = h("div", { class: "trpf-korb" });
  const zeigen = async () => {
    const l = await fassungen.liste(); if (!l.length) { box.replaceChildren(); return; }
    box.replaceChildren(klappe(h, fassungen, h("summary", {}, fill("Ältere Fassungen des Tresors ({0})", l.length)),
      h("p", {}, "Bevor Tropfen den Tresor am Ablageort überschreibt, hebt es den bisherigen hier auf: die letzten fünf. Daraus lassen sich Schlüsselbunde zurückholen, die jetzt fehlen oder anders sind. Was neuer ist, bleibt."),
      l.map(x => {
        const zeile = h("div", { class: "trpf-weg" }, h("b", {}, roh(wann(x.zeit, T))), h("span", {}), h("button", { onclick: async () => {
          if (!pw()) return say("Bitte erst das Sync-Passwort eingeben.", true);
          say("Öffne die Fassung …"); let r; try { r = await oeffnen(Fassungen.blob(x), pw()); } catch (e) { return say(e.message, true); }
          const namen = a => a.map(k => k.name).join(", ");
          if (!r.fehlt.length && !r.anders.length) return say("Nichts zurückzuholen: Alles daraus ist schon da.");
          say("");
          zeile.after(h("div", { class: "trpf-weg" }, h("b", {}), h("span", {}, r.fehlt.length ? [T("Fehlen jetzt:"), roh(" " + namen(r.fehlt) + ". ")] : null, r.anders.length ? [T("Sind jetzt anders:"), roh(" " + namen(r.anders) + ". "), T("Die jetzigen kommen in den Papierkorb.")] : null),
            h("button", { class: "pri", onclick: async () => {
              try { await uebernehmen(r); say(fill("Zurückgeholt: {0}. Beim nächsten Abgleich kommen sie auf alle Geräte.", namen(r.fehlt.concat(r.anders)))); } catch (e) { say(e.message, true); }
              zeigen(); } }, "Jetzt zurückholen")));
        } }, "Daraus zurückholen…"));
        return zeile;
      })));
  };
  zeigen(); return box;
}
export const KORB_CSS = `
.trpf-korb details{margin:12px 0}.trpf-korb summary{cursor:pointer;font-weight:600}.trpf-korb p{opacity:.8;margin:6px 0}
.trpf-weg{display:grid;grid-template-columns:minmax(90px,1fr) minmax(140px,2fr) auto auto;gap:6px 8px;align-items:center;padding:5px 0;border-top:1px solid rgba(128,128,128,.3)}
.trpf-weg b{overflow:hidden;text-overflow:ellipsis}.trpf-weg button{margin:0}
@media (max-width:640px){.trpf-weg{grid-template-columns:1fr auto auto}.trpf-weg span{grid-column:1/-1;grid-row:2}}
`;
