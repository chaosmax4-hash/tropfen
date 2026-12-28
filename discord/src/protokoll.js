// Protokoll und zuletzt benutzte Dateien (3.9.7) – dieselben Regeln wie tropfen/data/protokoll.py: nur auf Wunsch, nur mit „Schützen…“ und dann so verschlüsselt
// wie die Schlüsselbunde. Eingetragen wird, was geschah und wann – nie Schlüssel, Passwörter oder Texte. Ein Browser weiß nicht, wo eine Datei auf der Platte
// liegt; hier stehen darum nur Name, Schlüsselbund und Zeit, und zum Wiederholen wählt man die Datei noch einmal aus.
export const WAS = { auf: "Entsperrt", zu: "Gesperrt", falsch: "Falsche Versuche", sync: "Geräte-Sync", bund_neu: "Schlüsselbund gespeichert", bund_weg: "Schlüsselbund gelöscht", update: "Update eingespielt", leer: "Protokoll geleert",
  ver: "Verschlüsselt", ent: "Entschlüsselt" };
export const DATEI = ["ver", "ent"], MAX = 1000, NAME = "protokoll";
const EIGENES = ["falsch", "bund_neu", "bund_weg", "update", ...DATEI];          // hier ist der Text ein Name oder eine Zahl und wird nicht übersetzt
const jetzt = () => Math.floor(Date.now() / 1000);

/** Einträge zusammenfügen: nach der Zeit; ein zweites „Gesperrt“ gleich danach (jedes offene Fenster meldet es) sagt nichts Neues */
export function zusammen(alt, neu) {
  const aus = [];
  for (const e of [...alt, ...neu].sort((a, b) => a.t - b.t)) {
    const war = aus[aus.length - 1];
    if (e.art === "zu" && war && war.art === "zu") { if (!war.text) war.text = e.text; } else aus.push(e);
  }
  return aus.slice(-MAX);
}

/** tresor: tresor.js; settings(): Einstellungen (protokoll, protokollDateien); nachher(): nach jedem Eintrag, z. B. neu zeichnen */
export class Protokoll {
  constructor({ tresor, settings, nachher = () => {} }) { Object.assign(this, { tresor, settings, nachher, warten: [], kette: Promise.resolve() }); tresor.melden = (...a) => this.eintragen(...a); }
  /** Lesen, ergänzen, schreiben – immer nur einer: in diesem Fenster der Reihe nach, unter mehreren (Erweiterung, zwei Tabs) mit einer Sperre des Browsers */
  _einzeln(fn) { const p = this.kette.then(() => (globalThis.navigator && navigator.locks ? navigator.locks.request("tropfen-protokoll", fn) : fn())); this.kette = p.catch(() => {}); return p; }
  an(art = "auf") { const s = this.settings() || {}; return !!s.protokoll && (!DATEI.includes(art) || !!s.protokollDateien); }
  /** Wirft nie: Das Protokoll hält nichts auf. Gesperrt: wartet im Arbeitsspeicher bis zum Entsperren */
  async eintragen(art, text = "", { bund = "", t = jetzt() } = {}) {
    if (!WAS[art] || !this.an(art)) return;
    this.warten.push({ t, art, text: String(text).slice(0, 300), ...(bund ? { bund: String(bund).slice(0, 100) } : {}) }); this.warten.splice(0, this.warten.length - 200);
    if (this.tresor.zustand === "aus") { this.warten = []; return; }
    if (this.tresor.zustand !== "offen") return;
    await this._einzeln(async () => {
      const neu = this.warten.splice(0); if (!neu.length) return;
      try { await this.tresor.schreiben(NAME, zusammen(await this._laden(), neu)); } catch { this.warten.unshift(...neu); }
    }).catch(() => {});
    this.nachher();
  }
  async _laden() {
    let l; try { l = await this.tresor.lesen(NAME, []); } catch (e) { if (e.kind === "zu") throw e; await this.tresor.speichern(NAME, null); return []; }      // beschädigt: fängt neu an
    return Array.isArray(l) ? l.filter(e => e && WAS[e.art] && Number.isFinite(e.t)).map(e => ({ ...e, text: String(e.text || "") })) : [];
  }
  /** Neueste zuerst; [] solange gesperrt oder ausgeschaltet */
  async lesen() { if (this.tresor.zustand !== "offen") return []; try { return (await this._laden()).reverse(); } catch { return []; } }
  /** Die letzten Dateien, jede nur einmal */
  async zuletzt(n = 6) {
    if (!this.an("ver")) return [];
    const da = new Set(); return (await this.lesen()).filter(e => DATEI.includes(e.art) && !da.has(e.art + e.text + "|" + e.bund) && da.add(e.art + e.text + "|" + e.bund)).slice(0, n);
  }
  async leeren(ganz = false) { this.warten = []; await this._einzeln(() => this.tresor.speichern(NAME, null)); if (!ganz) await this.eintragen("leer"); }
}

/** Ein Abgleich steht nur darin, wenn er etwas geändert hat */
export const syncEintrag = (protokoll, st) => { if (st.neu + st.geaendert + st.geloescht) protokoll.eintragen("sync", `${st.neu} neu, ${st.geaendert} geändert, ${st.geloescht} gelöscht`); };
/** Beim Start: Läuft seit dem letzten Mal eine andere Fassung? */
export function fassungEintrag(protokoll, settings, version, save) { if (!version || settings.fassung === version) return; const war = settings.fassung; settings.fassung = version; save(); if (war) protokoll.eintragen("update", version); }
/** Ein anderes Fenster oder der Hintergrund-Teil der Erweiterung hat gesperrt: hier auch */
export async function mitSperren(tresor, sitzung) { const g = sitzung && sitzung.gesperrt ? await sitzung.gesperrt().catch(() => null) : null; await tresor.sperren(g ? g.grund : ""); }

const wann = (t, T) => new Date(t * 1000).toLocaleString(T.lang || "de", { dateStyle: "short", timeStyle: "short" });

/** Die beiden Haken für „Schutz beim Benutzen“ und darunter auf Wunsch die Liste */
export function protokollView({ h, T, note, protokoll, settings, save, neu = () => {} }) {
  const liste = h("div", {}), meldung = h("div", { role: "status" }), hinweis = t => { meldung.textContent = T(t); }; let offen = false, sicher = 0;
  const zeigen = async () => {
    if (!offen) return liste.replaceChildren();
    if (protokoll.tresor.zustand === "zu") return liste.replaceChildren(note("Die gespeicherten Schlüsselbunde sind gesperrt – bitte erst entsperren."));
    const l = await protokoll.lesen(); if (!l.length) return liste.replaceChildren(note("Noch nichts eingetragen."));
    liste.replaceChildren(h("div", { class: "tab", style: "max-height:320px;overflow:auto" }, h("table", {}, h("thead", {}, h("tr", {}, ["Zeit", "Was", "Einzelheiten"].map(x => h("th", {}, x)))), h("tbody", {}, l.map(e => h("tr", {}, h("td", {}, document.createTextNode(wann(e.t, T))),
      h("td", {}, WAS[e.art]), h("td", {}, document.createTextNode((EIGENES.includes(e.art) ? e.text : T(e.text)) + (e.bund ? `  ·  ${e.bund}` : "")))))))), leer);
  };
  const leer = h("button", { onclick: async () => {
    if (!sicher) { leer.textContent = T("Wirklich alle Einträge löschen?"); sicher = setTimeout(() => { sicher = 0; leer.textContent = T("Leeren…"); }, 6000); return; }
    clearTimeout(sicher); sicher = 0; leer.textContent = T("Leeren…"); await protokoll.leeren(); await zeigen(); neu();
  } }, "Leeren…");
  const ansehen = h("button", { onclick: () => { offen = !offen; ansehen.textContent = T(offen ? "Protokoll schließen" : "Protokoll ansehen…"); zeigen(); } }, "Protokoll ansehen…");
  const an = h("input", { type: "checkbox", checked: !!settings.protokoll, onchange: async () => {
    if (an.checked && protokoll.tresor.zustand === "aus") { an.checked = false; return hinweis("Dafür müssen deine gespeicherten Schlüsselbunde geschützt sein: Seite „Schlüssel“, Knopf „Schützen…“. Sonst läge das Protokoll lesbar auf diesem Gerät."); }
    settings.protokoll = an.checked; if (!an.checked) { dateien.checked = settings.protokollDateien = offen = false; ansehen.textContent = T("Protokoll ansehen…"); } save(); stand(); zeigen(); hinweis("");
    if (!an.checked) { await protokoll.leeren(true); hinweis("Ausgeschaltet. Alle Einträge sind gelöscht."); } neu();
  } });
  const dateien = h("input", { type: "checkbox", checked: !!settings.protokollDateien, onchange: () => { settings.protokollDateien = dateien.checked; save(); neu(); } });
  const stand = () => { dateien.disabled = ansehen.disabled = !settings.protokoll; }; stand();
  return h("div", {}, h("label", {}, an, " ", "Protokoll führen: Wann wurde entsperrt, abgeglichen, etwas gelöscht?"), h("label", { style: "margin-left:22px" }, dateien, " ", "Auch Dateien: welche ich mit welchem Schlüsselbund ver- und entschlüsselt habe"),
    note("Von sich aus schreibt Tropfen nichts mit. Das Protokoll liegt verschlüsselt auf diesem Gerät, darum geht es nur mit „Schlüssel → Schützen…“. Schlüssel, Passwörter und Texte stehen nie darin."), ansehen, meldung, liste);
}

/** „Zuletzt benutzte Dateien“ für die Seite „Dateien“: füllt sich selbst, leer, wenn ausgeschaltet. nochmal(e): Schlüsselbund einstellen und Datei wählen lassen */
export function verlaufView({ h, T, note, protokoll, titel, nochmal }) {
  const box = h("div", {});
  const neu = async () => {
    const l = await protokoll.zuletzt(); if (!l.length) return box.replaceChildren();
    box.replaceChildren(titel("Zuletzt benutzte Dateien", ...l.map(e => h("div", { class: "row trpf-zuletzt" }, h("button", { onclick: () => nochmal(e) }, e.art === "ver" ? "Noch einmal verschlüsseln…" : "Noch einmal entschlüsseln…"), " ",
      h("span", {}, document.createTextNode([e.text, e.bund, wann(e.t, T)].filter(Boolean).join("  ·  "))))), note("Ein Browser merkt sich nicht, wo eine Datei liegt: Du wählst sie noch einmal aus, der Schlüsselbund ist dann schon eingestellt.")));
  };
  neu(); box.neu = neu; return box;
}
