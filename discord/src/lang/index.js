// Eingebaute Sprachen – gleiche Dateien wie in der App (tropfen/i18n/*.json). build-sprachen.mjs legt jeden deutschen Text nur einmal
// ab; die Tabelle einer Sprache entsteht erst, wenn man sie wählt.
import { BUILTIN } from "../i18n.js";
import { DE, SPRACHEN } from "tropfen:sprachen";
for (const { w, ...kopf } of SPRACHEN) {
  let texte = null;
  BUILTIN[kopf.sprache] = { format: "tropfen-sprache", v: 1, ...kopf, get texte() { return texte = texte || Object.fromEntries(DE.map((k, i) => [k, w[i]]).filter(x => x[1])); } };
}
