// (3.9.7) Wartezeit nach falschen Versuchen – dieselben Regeln wie tropfen/data/bremse.py: Dreimal darf man sich vertippen, danach dauert es bis zum nächsten
// Versuch 5 Sekunden, dann jedes Mal doppelt so lange, höchstens 15 Minuten. Das bremst jemanden, der kurz an diesem Gerät sitzt und rät. Wer den Speicher des
// Browsers mitnimmt, rechnet mit eigenen Programmen – dagegen helfen nur ein gutes Passwort und die absichtlich langsame Schlüsselableitung.
export const FREI = 3, ERSTE_S = 5, HOECHSTENS_S = 900, VERGESSEN_S = 86400;
const zeit = n => (n < FREI ? 0 : Math.min(HOECHSTENS_S, ERSTE_S * 2 ** Math.min(n - FREI, 20)));
/** Name eines Laufwerks: nur eine Prüfsumme seiner Kennung */
export async function laufwerk(uuid) { return "laufwerk:" + [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode("Tropfen/Versuche|" + uuid)))].slice(0, 8).map(x => x.toString(16).padStart(2, "0")).join(""); }

/** laden(Name)/speichern(Name, Wert): Ablage von Plugin, Web-App oder Erweiterung (Eintrag „versuche“: {Name: [Anzahl, Zeitpunkt des letzten in s]}) */
export class Bremse {
  constructor(laden, speichern, jetzt = () => Date.now() / 1000) { Object.assign(this, { laden, speichern, jetzt }); }
  async _da() {
    const d = await this.laden("versuche").catch(() => null), j = this.jetzt(), aus = {}; if (!d || typeof d !== "object") return aus;
    for (const [k, v] of Object.entries(d)) if (Array.isArray(v) && Number.isFinite(v[0]) && Number.isFinite(v[1]) && j - v[1] < VERGESSEN_S) aus[k] = [v[0], Math.min(v[1], j)];      // eine verstellte Uhr verlängert nichts
    return aus;
  }
  /** So viele falsche Versuche seit dem letzten richtigen */
  async anzahl(was) { return ((await this._da())[was] || [0])[0]; }
  /** So viele Sekunden muss man noch warten (0 = gleich) */
  async rest(was) { const [n, t] = (await this._da())[was] || [0, 0]; return Math.max(0, Math.ceil(t + zeit(n) - this.jetzt())); }
  /** „Der nächste Versuch geht in …“ oder "" */
  async satz(was) { const s = await this.rest(was); return !s ? "" : s < 90 ? `Der nächste Versuch geht in ${s} Sekunden.` : `Der nächste Versuch geht in ${Math.ceil(s / 60)} Minuten.`; }
  /** Vor jedem Versuch von Hand; wirft, solange man warten muss */
  async pruefen(was) { const s = await this.satz(was); if (s) throw Object.assign(new Error(["Zu viele falsche Versuche.", s].join("\n")), { kind: "bremse" }); }
  /** Danach: Ein richtiger löscht den Zähler, ein falscher zählt */
  async ergebnis(was, gut) { const d = await this._da(), alt = d[was]; delete d[was]; if (!gut) d[was] = [(alt ? alt[0] : 0) + 1, this.jetzt()]; if (!gut || alt) try { await this.speichern("versuche", d); } catch { /* gilt dann eben nicht über den Neustart */ } }
}
