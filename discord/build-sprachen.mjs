// Sprachen für Plugin, Web-App und Erweiterung: die Sprachdateien der App (tropfen/i18n/*.json). In discord/src/lang liegen nur Kopien
// davon, damit sich der Ordner discord/ auch allein bauen lässt. Eine neue Datei dort ist ohne weitere Änderung überall dabei.
import fs from "fs";
const dateien = dir => fs.existsSync(dir) ? fs.readdirSync(dir).filter(f => f.endsWith(".json")).sort((a, b) => (b === "en.json") - (a === "en.json") || (a < b ? -1 : 1)) : [];

/** Kopien auffrischen (3.9.7, Grok C-29: eine Sprachdatei für alles) */
export function uebernehmen(D) {
  const quelle = `${D}/../tropfen/i18n`, ziel = `${D}/src/lang`;
  for (const f of dateien(quelle)) {
    const neu = fs.readFileSync(`${quelle}/${f}`);
    if (!fs.existsSync(`${ziel}/${f}`) || !neu.equals(fs.readFileSync(`${ziel}/${f}`))) { fs.writeFileSync(`${ziel}/${f}`, neu); console.log("Sprachdatei übernommen:", `${ziel}/${f}`); }
  }
}

/** Quelltext des Moduls „tropfen:sprachen“: jeder deutsche Text steht nur EINMAL darin, je Sprache nur die Übersetzungen in derselben
 *  Reihenfolge – das spart je Sprache rund 130 KB in jedem fertigen Paket (src/lang/index.js setzt sie wieder zusammen). */
export function modul(D) {
  const L = dateien(`${D}/src/lang`).map(f => JSON.parse(fs.readFileSync(`${D}/src/lang/${f}`, "utf8")));
  const de = [...new Set(L.flatMap(d => Object.keys(d.texte)))];
  const w = L.map(({ sprache, name, dezimal, texte }) => ({ sprache, name, dezimal, w: de.map(k => texte[k] || 0) }));
  return `export const DE = ${JSON.stringify(de)};\nexport const SPRACHEN = ${JSON.stringify(w)};\n`;
}
