// (3.9.7) Welche Einmal-Nachrichten und -Dateien hat dieses Gerät schon geöffnet? Gemerkt wird nur eine Kennung (angaben.js) und wann – kein Inhalt,
// kein Name. Wie tropfen/data/einmal.py; wo die Liste liegt, sagt der Gastgeber (Discord, Web-App, Erweiterung).
import { TropfenError } from "./core.js";
import { SCHON } from "./angaben.js";
const HOECHSTENS = 20000;

/** ablage: {laden() -> Liste oder undefined, speichern(Liste)} */
export function einmalSpeicher(ablage) {
  let liste = {};                                                       // Kennung -> [geöffnet (ms), Frist (ms oder 0)]
  const e = {
    async laden() { const x = await ablage.laden(); liste = x && typeof x === "object" && !Array.isArray(x) ? { ...x } : {}; },
    schon: id => Object.hasOwn(liste, id),
    async merken(id, frist = 0) {
      const jetzt = Date.now(), l = Object.entries(liste).filter(([, v]) => Array.isArray(v) && !(v[1] > 0 && v[1] < jetzt));
      l.push([id, [jetzt, frist || 0]]); l.sort((a, b) => a[1][0] - b[1][0]);
      liste = Object.fromEntries(l.slice(-HOECHSTENS)); await ablage.speichern(liste);
    },
    /** Ergebnis von decode, decryptFile oder fileRescue freigeben: Eine Einmal-Nachricht wird abgehakt; war sie schon offen, wirft es. */
    async oeffnen(r) {
      if (!r || !r.einmalId) return r;
      await e.laden();                                                  // vielleicht hat ein anderer Tab sie gerade geöffnet
      if (e.schon(r.einmalId)) throw new TropfenError(SCHON(r.data !== undefined), "verfallen");
      await e.merken(r.einmalId, r.angaben && r.angaben.bis); return r;
    },
  };
  return e;
}
