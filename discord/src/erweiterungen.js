// Erweiterungen (Punkt 118) – gleiches Format und gleiche Wirkung wie tropfen/data/erweiterungen.py der App (siehe dort).
// Reine Beschreibung (JSON), kein ausführbarer Code.
export const FORMAT = "tropfen-erweiterung", VERSION = 1;
const MAX_RULES = 50, MAX_PAT = 200, MAX_REP = 4000, MAX_TEXT = 200000;
export class ErweiterungError extends Error {}

function rules(lst, where) {
  const out = [];
  if (lst == null) return out;
  if (!Array.isArray(lst) || lst.length > MAX_RULES) throw new ErweiterungError(`„${where}“: höchstens ${MAX_RULES} Regeln.`);
  for (const r of lst) {
    if (!r || typeof r !== "object" || typeof r.suche !== "string" || typeof (r.ersetze ?? "") !== "string") throw new ErweiterungError(`„${where}“: jede Regel braucht „suche“ und „ersetze“ (Text).`);
    if (!r.suche || r.suche.length > MAX_PAT || (r.ersetze || "").length > MAX_REP) throw new ErweiterungError(`„${where}“: Muster zu lang oder leer.`);
    if (/\(\?[P<=!#]|\(\?[aiLmsux]/.test(r.suche)) throw new ErweiterungError(`„${where}“: diese Schreibweise gibt es nicht in beiden Sprachen – bitte einfache Muster.`);
    let rx; try { rx = new RegExp(r.suche, "g" + (r.gross_klein_egal ? "i" : "")); } catch (e) { throw new ErweiterungError(`„${where}“: Muster ungültig (${e.message}).`); }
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
  if (typeof tb !== "object" || Array.isArray(tb) || Object.keys(tb).length > 200 || !Object.entries(tb).every(([k, v]) => /^[A-Za-z0-9_-]{1,30}$/.test(k) && typeof v === "string" && v.length <= MAX_REP))
    throw new ErweiterungError("„textbausteine“: Kürzel (Buchstaben/Ziffern) -> Text.");
  const sp = obj.sprache;
  if (sp != null && !(sp && sp.format === "tropfen-sprache" && sp.texte && typeof sp.texte === "object")) throw new ErweiterungError("„sprache“ ist keine Tropfen-Sprachdatei.");
  return { id: obj.id, name: String(obj.name || obj.id).slice(0, 60), version: String(obj.version || "").slice(0, 20), beschreibung: String(obj.beschreibung || "").slice(0, 300),
    textbausteine: { ...tb }, vor: rules(obj.vor_verschluesseln, "vor_verschluesseln"), nach: rules(obj.nach_entschluesseln, "nach_entschluesseln"), sprache: sp || null, raw: obj };
}

const fill = (tpl, m) => tpl.replace(/\\(\d)/g, (_, d) => (+d < m.length ? m[+d] ?? "" : ""));
function apply(rs, text) {
  if (typeof text !== "string" || text.length > MAX_TEXT) return text;
  for (const [rx, rep] of rs) { rx.lastIndex = 0; text = text.replace(rx, (...m) => fill(rep, m.slice(0, -2).filter((x, i) => i === 0 || typeof x !== "object"))); }
  return text;
}
export function expandSnippets(exts, text) {
  const tb = {}; for (const e of exts) Object.assign(tb, e.textbausteine);
  if (!Object.keys(tb).length || typeof text !== "string") return text;
  return text.replace(/(?<![A-Za-z0-9_:]):([A-Za-z0-9_-]{1,30})(?![A-Za-z0-9_-])/g, (m, k) => (Object.prototype.hasOwnProperty.call(tb, k) ? tb[k] : m));
}
export function beforeEncrypt(exts, text) { text = expandSnippets(exts, text); for (const e of exts) text = apply(e.vor, text); return text; }
export function afterDecrypt(exts, text) { for (const e of exts) text = apply(e.nach, text); return text; }
