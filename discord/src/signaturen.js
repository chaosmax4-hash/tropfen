// Die eigene Unterschrift und die der anderen (3.9.7) – wie tropfen/data/signaturen.py der App: Ablage, Sätze und Anzeige für Plugin, Web-App und Erweiterung.
// Eintrag „unterschriften“ in derselben Ablage wie die Schlüsselbunde (tresor.js schützt ihn mit, der Geräte-Sync überträgt ihn):
//   {ich: {geheim: Base64(32), seit: ms}|null, bekannt: {öffentlicher Teil (hex): {name, verglichen}}}. Gerechnet wird im Rechen-Thread (signatur.js).
export const MAX = 500, leer = () => ({ ich: null, bekannt: {} });
const PK = /^[0-9a-f]{64}$/, fold = s => String(s || "").normalize("NFKC").toLocaleLowerCase();
const sauberer = n => Array.from(String(n || "").replace(/[\x00-\x1f\x7f]/g, "").trim().replace(/\s+/g, " ")).slice(0, 60).join("");

export function saubere(d) {
  const aus = leer(); if (!d || typeof d !== "object") return aus;
  if (d.ich && /^[A-Za-z0-9+/]{43}=$/.test(d.ich.geheim)) aus.ich = { geheim: d.ich.geheim, seit: Number.isInteger(d.ich.seit) ? d.ich.seit : 0 };
  for (const [pk, x] of Object.entries(d.bekannt || {}).slice(0, MAX)) if (PK.test(pk) && x && sauberer(x.name)) aus.bekannt[pk] = { name: sauberer(x.name), verglichen: x.verglichen === true };
  return aus;
}

export class Signaturen {
  constructor({ tresor, engine, geaendert = null }) { Object.assign(this, { tresor, engine, geaendert, d: leer(), pk: null, kennungen: {}, lesbar: true }); }
  /** Geheimer Teil der eigenen (Base64) oder null */
  get geheim() { return this.d.ich ? this.d.ich.geheim : null; }
  /** Einlesen: beim Start, nach dem Entsperren, wenn ein anderes Fenster etwas ändert. Gesperrt: leer. */
  async laden() {
    let d = leer(); this.lesbar = this.tresor.zustand !== "zu";
    if (this.lesbar) { try { d = saubere(await this.tresor.lesen("unterschriften", null)); } catch { this.lesbar = false; } }
    await this._nehmen(d);
  }
  /** Für den Geräte-Sync: null, wenn sie hier gerade nicht lesbar sind – sonst gälten sie als gelöscht */
  get fuerSync() { return this.lesbar && this.tresor.zustand !== "zu" ? this.d : null; }
  async _nehmen(d) {
    this.d = d; const r = await this.engine.call("sigInfo", d.ich && d.ich.geheim, Object.keys(d.bekannt)).catch(() => ({ ich: null, kennungen: {} }));
    if (this.d === d) { this.pk = r.ich; this.kennungen = r.kennungen; }
  }
  async setzen(d, sync = true) { d = saubere(d); await this.tresor.schreiben("unterschriften", d); await this._nehmen(d); if (sync && this.geaendert) this.geaendert(); }
  async anlegen() { const r = await this.engine.call("sigNeu"); await this.setzen({ ...this.d, ich: { geheim: r.geheim, seit: Date.now() } }); }
  loeschen() { return this.setzen({ ...this.d, ich: null }); }
  async merken(pk, name, verglichen) {
    name = sauberer(name); if (!name) throw new Error("Bitte einen Namen angeben.");
    if (pk === this.pk) throw new Error("Das ist deine eigene Unterschrift.");
    if (Object.entries(this.d.bekannt).some(([p, x]) => p !== pk && fold(x.name) === fold(name))) throw new Error(`„${name}“ heißt schon eine andere Unterschrift. Ist sie neu, entferne zuerst die alte – oder nimm einen anderen Namen.`);
    if (!this.d.bekannt[pk] && Object.keys(this.d.bekannt).length >= MAX) throw new Error("Mehr Unterschriften kann sich Tropfen nicht merken.");
    await this.setzen({ ...this.d, bekannt: { ...this.d.bekannt, [pk]: { name, verglichen: !!verglichen } } });
  }
  vergessen(pk) { const b = { ...this.d.bekannt }; delete b[pk]; return this.setzen({ ...this.d, bekannt: b }); }

  /** Kurz, für die Zeile unter einer Nachricht: ["· von Anna unterschrieben", Art] – Art „ok“, „warn“, „err“ */
  kurz(erg, { T, fill }) {
    const x = this.d.bekannt[erg.pk];
    if (!erg.ok) return [T("Unterschrift falsch"), "err"];
    if (erg.pk === this.pk) return [T("von dir unterschrieben"), "ok"];
    return x ? [fill("unterschrieben von {0}", x.name), x.verglichen ? "ok" : "warn"] : [T("Unterschrift unbekannt"), "warn"];
  }
  /** Ganzer Satz (wie signaturen.zeile der App): [Text, Art] */
  satz(erg, { T, fill }) {
    const x = this.d.bekannt[erg.pk], k = erg.kennung, wann = new Date(Math.min(erg.zeit, 253402214400000)).toLocaleString(T.lang || "de", { dateStyle: "medium", timeStyle: "short" });
    if (!erg.ok) return [fill("Die Unterschrift stimmt nicht (angeblich {0}). Jemand hat sie von woanders übernommen oder etwas verändert.", x ? x.name : k), "err"];
    if (erg.pk === this.pk) return [fill("Von dir unterschrieben, {0}.", wann), "ok"];
    if (x) return x.verglichen ? [fill("Unterschrieben von {0}, {1}.", x.name, wann), "ok"] : [fill("Unterschrieben von {0}, {1}. Vergleicht noch die Kennung: {2}", x.name, wann, k), "warn"];
    return [fill("Unterschrieben am {0}, aber diese Unterschrift kennst du noch nicht: {1}", wann, k), "warn"];
  }
}

// ---------- Anzeige ----------
const roh = s => document.createTextNode(s);
/** Formular „von wem ist sie?“ */
function merkenForm({ h, T, sig, pk, kennung, fertig, say }) {
  const alt = sig.d.bekannt[pk], name = h("input", { type: "text", value: alt ? alt.name : "", placeholder: "z. B. Anna", autocomplete: "off" }), haken = h("input", { type: "checkbox", checked: !!(alt && alt.verglichen) });
  const ok = async () => { try { await sig.merken(pk, name.value, haken.checked); fertig(); } catch (e) { say(e.message, true); } };
  name.addEventListener("keydown", e => { if (e.key === "Enter") ok(); });
  return h("div", { class: "trpf-sigform" }, h("label", {}, "Von wem ist diese Unterschrift?", name), h("div", {}, T("Kennung:"), roh(" "), h("code", {}, roh(kennung))),
    h("label", { class: "trpf-haken" }, haken, " ", h("span", {}, "Wir haben die Kennung verglichen, sie ist bei beiden gleich")),
    h("p", {}, "Am sichersten am Telefon oder nebeneinander: Der andere liest seine Kennung vor. Ohne Vergleich weißt du nur, dass es immer derselbe Absender ist."),
    h("button", { class: "pri", onclick: ok }, "Merken"), h("button", { onclick: fertig }, "Abbrechen"));
}
/** Zeile unter einem Ergebnis: von wem ist es? Leer ohne Unterschrift. */
export function sigZeile({ h, T, fill, sig, erg, say }) {
  const box = h("div", { class: "trpf-sig" });
  const zeigen = () => {
    if (!erg) { box.replaceChildren(); return; }
    const [satz, art] = sig.satz(erg, { T, fill }); box.dataset.art = art;
    box.replaceChildren(h("span", {}, roh(satz)), ...(art === "warn" ? [h("button", { onclick: () => box.replaceChildren(merkenForm({ h, T, sig, pk: erg.pk, kennung: erg.kennung, fertig: zeigen, say })) }, sig.d.bekannt[erg.pk] ? "Vergleichen…" : "Merken…")] : []));
  };
  zeigen(); return box;
}
/** Abschnitt „Unterschrift“ auf der Seite „Schlüssel“. an(): Haken „unterschreiben“, um(wert) speichert ihn; nachher(): Seite neu zeichnen; kopieren(Text) */
export function signaturView({ h, T, fill, sig, an, um, nachher, say, kopieren }) {
  const zweimal = (text, frage, tun) => { let t = 0; const b = h("button", { onclick: () => { if (!t) { b.textContent = T(frage); t = setTimeout(() => { t = 0; b.textContent = T(text); }, 5000); return; } clearTimeout(t); t = 0; tun(); } }, text); return b; };
  const tun = (fn, satz) => async () => { try { await fn(); nachher(); say(satz); } catch (e) { say(e.message, true); } }, ich = sig.pk, bekannt = Object.entries(sig.d.bekannt).sort((a, b) => fold(a[1].name).localeCompare(fold(b[1].name)));
  const box = h("div", { class: "trpf-sigseite" }, h("h3", {}, "Unterschrift – zeigt, dass etwas wirklich von dir ist"),
    h("p", {}, "Ein gemeinsamer Schlüsselbund zeigt nur, dass jemand aus eurer Runde geschrieben hat. Mit einer Unterschrift sieht der andere, dass es wirklich von dir ist und unterwegs niemand etwas geändert hat. Fälschen kann sie niemand, auch nicht mit demselben Schlüsselbund."),
    ich ? h("div", {}, h("div", {}, T("Deine Kennung:"), roh(" "), h("code", {}, roh(sig.kennungen[ich] || "…"))),
      h("label", { class: "trpf-haken" }, h("input", { type: "checkbox", checked: an(), onchange: e => um(e.target.checked) }), " ", h("span", {}, "Nachrichten und Dateien unterschreiben")),
      h("button", { onclick: () => kopieren(sig.kennungen[ich]) }, "Kennung kopieren"),
      zweimal("Neu anlegen…", "Wirklich ersetzen?", tun(() => sig.anlegen(), "Deine neue Unterschrift ist fertig. Die anderen müssen sie erst wieder vergleichen.")),
      zweimal("Löschen…", "Wirklich löschen?", tun(() => sig.loeschen(), "Deine Unterschrift ist gelöscht.")))
      : h("div", {}, h("button", { class: "pri", onclick: tun(() => sig.anlegen(), "Deine Unterschrift ist fertig. Ab jetzt unterschreibt Tropfen deine Nachrichten und Dateien.") }, "Unterschrift anlegen")),
    h("p", {}, "Deine Unterschrift bleibt auf deinen Geräten; der Geräte-Sync überträgt sie verschlüsselt. Hast du auf einem anderen Gerät schon eine, gleiche zuerst ab, statt eine zweite anzulegen."));
  if (bekannt.length) box.append(h("p", {}, h("b", {}, "Unterschriften der anderen:")), ...bekannt.map(([pk, x]) => {
    const zeile = h("div", { class: "trpf-weg" }, h("b", {}, roh(x.name)), h("span", {}, h("code", {}, roh(sig.kennungen[pk] || "…")), roh(" · "), T(x.verglichen ? "verglichen" : "noch nicht verglichen")),
      h("button", { onclick: () => zeile.replaceWith(merkenForm({ h, T, sig, pk, kennung: sig.kennungen[pk] || "…", fertig: nachher, say })) }, "Ändern…"), zweimal("Entfernen…", "Wirklich entfernen?", tun(() => sig.vergessen(pk), "Entfernt.")));
    return zeile;
  }));
  return box;
}
export const SIG_CSS = `
.trpf-sig{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:6px 0}.trpf-sig:empty{display:none}.trpf-sig span{flex:0 1 auto}
.trpf-sig[data-art=ok] span{color:#2a8a4a}.trpf-sig[data-art=warn] span{color:#b26a00}.trpf-sig[data-art=err] span{color:#c62828;font-weight:600}
.trpf-sigseite div>button,.trpf-sigform>button,.trpf-teilen>button{margin:4px 8px 4px 0}
.trpf-sigform{display:block;padding:8px 0}.trpf-sigform label{display:block;margin:4px 0}.trpf-sigseite p,.trpf-sigform p,.trpf-teilen p{opacity:.8;margin:6px 0}
.trpf-haken{display:flex!important;gap:6px;align-items:center;margin:6px 0}.trpf-haken input{width:auto;margin:0}.trpf-sigseite code,.trpf-sigform code{font-family:monospace;user-select:all}
.trpf-teilen textarea{width:100%;box-sizing:border-box;font-family:monospace}.trpf-teilen label{display:inline-block;margin-right:12px}.trpf-teilen select{width:auto}
.trpf-sig-ok{color:#2a8a4a}.trpf-sig-warn{color:#b26a00}.trpf-sig-err{color:#c62828;font-weight:600}
`;
