// (3.9.7) „Gültig“, „Auch für andere“, Notiz und „Größe verbergen“: dieselben Felder im Discord-Plugin, in der Web-App und in der Erweiterung.
import { GUELTIG, NOTIZ_MAX, ausWahl, datum } from "./angaben.js";
const roh = s => document.createTextNode(String(s));

/** Auswahlfeld „Gültig“; geaendert(Name) */
export function gueltigFeld(h, wert, geaendert) {
  const s = h("select", { class: "trpf-gueltig", onchange: () => geaendert && geaendert(s.value) }, Object.keys(GUELTIG).map(k => h("option", { value: k, selected: k === (wert || "immer") }, k)));
  return s;
}
/** Was für neue Nachrichten oder Dateien gilt, als Satz danach („“ = nichts Besonderes) */
export const giltSatz = (a, { T, fill }) => (a && a.bis ? " " + fill("Sie lässt sich bis {0} öffnen.", datum(a.bis)) : "") + (a && a.einmal ? " " + T("Sie lässt sich auf jedem Gerät nur einmal öffnen.") : "");
/** Dasselbe für etwas Geöffnetes */
export const offenSatz = (a, { T, fill }, datei = true) => (a && a.bis ? " " + fill("Tropfen öffnet sie noch bis {0}.", datum(a.bis)) : "")
  + (a && a.einmal ? " " + T(datei ? "Sie war nur für einmal gedacht: Noch einmal öffnet Tropfen sie hier nicht." : "Sie war nur für einmal gedacht: Noch einmal zeigt Tropfen sie hier nicht.") : "");
/** Notiz einer geöffneten Datei als eigene Zeile oder null */
export const notizZeile = (h, a, klasse) => (a && a.notiz ? h("div", { class: klasse, style: "white-space:pre-wrap" }, h("b", {}, "Notiz:"), roh(" " + a.notiz)) : null);

/** Felder für neue Dateien. entwurf: Objekt der Seite, darin bleiben die Eingaben stehen, solange sie offen ist; bunde(): [{id, name, …}];
 *  gewaehlt(): der gerade benutzte (er ist immer dabei). -> {el, wahl() für encryptFile, satz(wahl)} */
export function dateiFelder({ h, T, fill, entwurf, bunde, gewaehlt, settings, saveSettings }) {
  const auch = entwurf.auch = entwurf.auch || new Set(), kopf = h("summary", {}), liste = h("div", { class: "trpf-auch" }), titel = () => bunde().filter(k => auch.has(k.id) && k.id !== gewaehlt().id);
  const zeigKopf = () => { const l = titel(); kopf.replaceChildren(roh(l.length ? fill("Auch für: {0}", l.map(k => k.name).join(", ")) : T("Auch für andere…"))); };
  const suche = h("input", { type: "text", placeholder: "Suchen", autocomplete: "off", oninput: () => zeigListe() });
  const zeigListe = () => {
    const q = suche.value.trim().toLowerCase(), l = bunde().filter(k => k.id !== gewaehlt().id);
    liste.replaceChildren(...(l.length ? l.filter(k => k.name.toLowerCase().includes(q)).map(k => h("label", {}, h("input", { type: "checkbox", checked: auch.has(k.id), onchange: e => { if (e.target.checked) auch.add(k.id); else auch.delete(k.id); zeigKopf(); } }), roh(" " + k.name)))
      : [h("span", {}, "Es ist kein weiterer Schlüsselbund gespeichert. Lege für jede Person einen an (Seite „Schlüssel“).")]));
  };
  const details = h("details", { class: "trpf-auchfuer", ontoggle: () => { if (details.open) zeigListe(); } }, kopf, bunde().length > 8 ? suche : null, liste);
  const gueltig = gueltigFeld(h, entwurf.gueltig, v => { entwurf.gueltig = v; });
  const fuellen = h("input", { type: "checkbox", checked: !!settings.datei_fuellen, onchange: () => { settings.datei_fuellen = fuellen.checked; saveSettings(); } });
  const notiz = h("input", { type: "text", class: "spaeter", value: entwurf.notiz || "", maxlength: String(NOTIZ_MAX), autocomplete: "off", oninput: () => { entwurf.notiz = notiz.value; } });
  zeigKopf();
  return {
    el: [details, h("label", {}, "Gültig:", " ", gueltig), h("label", {}, fuellen, " ", "Größe verbergen"), h("label", {}, "Notiz dazu:", " ", notiz)],
    HINWEIS: "„Auch für andere…“: Mehrere Personen öffnen dieselbe Datei, jede mit ihrem eigenen Schlüsselbund. „Gültig“: Danach öffnet Tropfen sie nicht mehr – wer den Inhalt gesehen hat, kann ihn aber behalten. „Größe verbergen“: Von außen sieht man nur noch ungefähr, wie groß sie ist. Die Notiz liest der Empfänger nach dem Öffnen.",
    /** Ist hier gerade etwas eingestellt? */
    get aktiv() { return titel().length > 0 || !!settings.datei_fuellen || (entwurf.gueltig || "immer") !== "immer" || !!entwurf.notiz; },
    wahl: () => ({ mehr: titel(), fuellen: !!settings.datei_fuellen, angaben: ausWahl(entwurf.gueltig || "immer", entwurf.notiz || "") }),
    satz: w => (w.mehr.length ? " " + fill("Öffnen können sie du und: {0}.", w.mehr.map(k => k.name).join(", ")) : "") + giltSatz(w.angaben, { T, fill }),
  };
}
export const ANGABEN_CSS = ".trpf-auchfuer{margin:6px 0}.trpf-auchfuer summary{cursor:pointer;width:max-content;max-width:100%}.trpf-auch{display:flex;flex-wrap:wrap;gap:4px 16px;padding:6px 0 2px;max-height:180px;overflow:auto}.trpf-auch label{display:inline-flex!important;align-items:center;gap:4px;margin:0!important;width:auto!important}";
