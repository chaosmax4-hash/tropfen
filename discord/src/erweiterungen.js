// Erweiterungen (Punkt 118) – gleiches Format und gleiche Wirkung wie tropfen/data/erweiterungen.py der App (siehe dort).
// Reine Beschreibung (JSON), kein ausführbarer Code. (3.9.7, Grok C-17) Muster laufen in Tropfens eigener Mustersprache
// (muster.js = tropfen/data/muster.py): lineare Zeit, kein Einfrieren, überall genau dieselbe Wirkung.
import { Muster, MusterFehler, MusterZuAufwendig, SCHRITTE_JE_ANWENDUNG } from "./muster.js";
export const FORMAT = "tropfen-erweiterung", VERSION = 1;
const MAX_RULES = 50, MAX_PAT = 200, MAX_REP = 4000, MAX_TEXT = 200000;
export class ErweiterungError extends Error {}
const zeichen = s => { let n = 0; for (const _ of s) n++; return n; };      // Länge in Zeichen (Codepoints) wie Python

function rules(lst, where) {
  const out = [];
  if (lst == null) return out;
  if (!Array.isArray(lst) || lst.length > MAX_RULES) throw new ErweiterungError(`„${where}“: höchstens ${MAX_RULES} Regeln.`);
  for (const r of lst) {
    if (!r || typeof r !== "object" || typeof r.suche !== "string" || typeof (r.ersetze ?? "") !== "string") throw new ErweiterungError(`„${where}“: jede Regel braucht „suche“ und „ersetze“ (Text).`);
    if (!r.suche || zeichen(r.suche) > MAX_PAT || zeichen(r.ersetze || "") > MAX_REP) throw new ErweiterungError(`„${where}“: Muster zu lang oder leer.`);
    let rx; try { rx = new Muster(r.suche, !!r.gross_klein_egal); } catch (e) { if (e instanceof MusterFehler) throw new ErweiterungError(`„${where}“: ${e.message}`); throw e; }
    out.push([rx, r.ersetze || ""]);
  }
  return out;
}

export function parse(obj) {
  if (typeof obj === "string") { try { obj = JSON.parse(obj); } catch { throw new ErweiterungError("Erweiterung ist kein gültiges JSON."); } }
  if (!obj || typeof obj !== "object" || obj.format !== FORMAT) throw new ErweiterungError("Das ist keine Tropfen-Erweiterung.");
  if (obj.v !== VERSION) throw new ErweiterungError("Diese Erweiterung braucht eine neuere Tropfen-Version.");
  if (typeof obj.id !== "string" || !/^[a-z0-9][a-z0-9_-]{0,39}$/.test(obj.id)) throw new ErweiterungError("„id“ fehlt oder ist ungültig (a–z, 0–9, - und _).");
  const tb = obj.textbausteine || {};
  if (typeof tb !== "object" || Array.isArray(tb) || Object.keys(tb).length > 200 || !Object.entries(tb).every(([k, v]) => /^[A-Za-z0-9_-]{1,30}$/.test(k) && typeof v === "string" && zeichen(v) <= MAX_REP))
    throw new ErweiterungError("„textbausteine“: Kürzel (Buchstaben/Ziffern) -> Text.");
  const sp = obj.sprache;
  if (sp != null && !(sp && sp.format === "tropfen-sprache" && sp.texte && typeof sp.texte === "object")) throw new ErweiterungError("„sprache“ ist keine Tropfen-Sprachdatei.");
  return { id: obj.id, name: String(obj.name || obj.id).slice(0, 60), version: String(obj.version || "").slice(0, 20), beschreibung: String(obj.beschreibung || "").slice(0, 300),
    textbausteine: { ...tb }, vor: rules(obj.vor_verschluesseln, "vor_verschluesseln"), nach: rules(obj.nach_entschluesseln, "nach_entschluesseln"), sprache: sp || null, raw: obj };
}

// Alle Regeln (key "vor"/"nach") aller Erweiterungen – ganz oder gar nicht, wie in der App (Länge in Zeichen wie Python)
function applyAll(exts, key, text, hinweise) {
  const rules = exts.flatMap(e => e[key]);
  if (!rules.length || typeof text !== "string") return text;
  let n = 0; for (const _ of text) if (++n > MAX_TEXT) break;
  if (n > MAX_TEXT) { if (hinweise) hinweise.push(`Erweiterungen: Text zu lang für die Regeln (über ${MAX_TEXT} Zeichen) – unverändert gelassen.`); return text; }
  const budget = [SCHRITTE_JE_ANWENDUNG];
  let neu = text;
  try { for (const [rx, rep] of rules) neu = rx.ersetze(rep, neu, budget); }
  catch (e) { if (!(e instanceof MusterZuAufwendig)) throw e; if (hinweise) hinweise.push("Erweiterungen: Regeln für diesen Text zu aufwendig – unverändert gelassen."); return text; }
  return neu;
}
export function expandSnippets(exts, text) {
  const tb = {}; for (const e of exts) Object.assign(tb, e.textbausteine);
  if (!Object.keys(tb).length || typeof text !== "string") return text;
  return text.replace(/(?<![A-Za-z0-9_:]):([A-Za-z0-9_-]{1,30})(?![A-Za-z0-9_-])/g, (m, k) => (Object.prototype.hasOwnProperty.call(tb, k) ? tb[k] : m));
}
export function beforeEncrypt(exts, text, hinweise = null) { return applyAll(exts, "vor", expandSnippets(exts, text), hinweise); }
export function afterDecrypt(exts, text, hinweise = null) { return applyAll(exts, "nach", text, hinweise); }
