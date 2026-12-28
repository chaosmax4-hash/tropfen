// Einfache Ansicht (3.9.7, Grok 87) für Web-App, Erweiterung und Discord-Plugin – wie „Ansicht“ in tropfen/gui/bausteine.py: Sie versteckt nur Knöpfe und
// Felder für Fortgeschrittene. Was gerade in Gebrauch ist (aktiv), bleibt immer sichtbar: Was gilt, muss man auch sehen.
export const ANSICHT = ["alle Funktionen", "einfach: nur Nachrichten, Dateien und Laufwerke"];

/** settings(): Einstellungen (einfach: ja/nein); um(einfach): speichern und neu zeichnen */
export function ansichtWerk({ h, settings, um }) {
  const einfach = () => !!settings().einfach;
  return {
    get einfach() { return einfach(); },
    /** Teile, die nur die volle Ansicht zeigt – oder wenn aktiv. Mehrere Teile: als Liste zum Einsetzen */
    nur: (teil, aktiv = false) => (!einfach() || aktiv ? teil : Array.isArray(teil) ? [] : ""),
    /** Auswahl für die Einstellungen */
    wahl() { const s = h("select", { class: "w-ansicht", onchange: () => um(s.value === "1") }, ANSICHT.map((t, i) => h("option", { value: String(i), selected: einfach() === !!i }, t))); return h("label", {}, "Ansicht:", " ", s); },
    HINWEIS: "Die einfache Ansicht versteckt nur Knöpfe und Felder für Fortgeschrittene. Was du dort eingestellt hast und noch gilt, bleibt sichtbar.",
    /** Letzte Zeile jeder Seite: der Weg zurück */
    zeile: () => (einfach() ? h("div", { class: "row trpf-ansicht" }, h("span", { style: "opacity:.75" }, "Einfache Ansicht: Hier ist nicht alles zu sehen."), " ", h("button", { onclick: () => um(false) }, "Alle Funktionen zeigen")) : ""),
  };
}
