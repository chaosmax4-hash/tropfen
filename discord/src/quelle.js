// (3.9.7) Dateien jeder Größe in Browser und Discord: gelesen und geschrieben wird stückweise, nichts Großes liegt je ganz im Arbeitsspeicher.
//   Quelle  – Bytes oder Blob/Datei, lesbar an jeder Stelle (lesen ist immer ein Versprechen)
//   Ausgabe – Kleines wird ein Uint8Array; Großes ein Blob, den der Browser selbst auf die Platte legt, oder (Firefox, Safari: dort bliebe ein Blob im
//             Arbeitsspeicher) eine Datei im eigenen Bereich dieser Seite, die nach dem Herunterladen wieder verschwindet (senke.js aufraeumen)
export const GROSS = 64 << 20, TMP = "tropfen-ablage-";
const VORAUS = 4 << 20, STUECK = 32 << 20, LEER = new Uint8Array(0);
export const OHNE_PLATZ = "Dafür reicht der Platz hier nicht: Der Browser braucht für das Ergebnis so viel freien Platz auf der Festplatte, wie die Datei groß ist.";
export const laenge = b => b.size ?? b.length;
/** Die ersten n Byte */
export const anfang = async (b, n) => (b.size === undefined ? b.subarray(0, n) : new Uint8Array(await b.slice(0, n).arrayBuffer()));
export const alsBytes = async b => (b.size === undefined ? b : new Uint8Array(await b.arrayBuffer()));
export function verbinden(teile) { if (teile.length === 1) return teile[0]; const o = new Uint8Array(teile.reduce((s, t) => s + t.length, 0)); let p = 0; for (const t of teile) { o.set(t, p); p += t.length; } return o; }

// „Pause“: Lange Aufträge fragen zwischen zwei Blöcken nach. Die Nachricht dazu kommt am Auftrag vorbei an (worker.js)
let halt = null, los = null;
export function pause(an) { if (an && !halt) halt = new Promise(r => { los = r; }); else if (!an && halt) { halt = null; los(); } }
export const atem = () => halt;

export class Quelle {
  constructor(b) { this.b = b; this.laenge = laenge(b); this.ab = 0; this.puffer = LEER; }
  /** n Byte ab hier, am Ende weniger. Das Ergebnis bleibt gültig, auch wenn weitergelesen wird */
  async lesen(ab, n) {
    if (this.b.size === undefined) return this.b.subarray(ab, ab + n);
    const bis = Math.min(this.laenge, ab + n); if (bis <= ab) return LEER;
    if (ab < this.ab || bis > this.ab + this.puffer.length) {
      let p; try { p = await this.b.slice(ab, Math.max(bis, ab + VORAUS)).arrayBuffer(); } catch { throw new Error("Die Datei lässt sich nicht lesen."); }
      if (p.byteLength < bis - ab) throw new Error("Die Datei lässt sich nicht lesen."); this.puffer = new Uint8Array(p); this.ab = ab;
    }
    return this.puffer.subarray(ab - this.ab, bis - this.ab);
  }
}
export const quelle = b => (typeof b.lesen === "function" ? b : new Quelle(b));

/** Inhalt, der nur der Reihe nach kommt (Generator von Uint8Array). Die letzten Megabyte bleiben lesbar */
export class Fluss {
  constructor(g, laenge) { this.g = g; this.laenge = laenge; this.ab = 0; this.puffer = LEER; }
  async lesen(ab, n) {
    if (ab < this.ab) throw new Error("Dieser Inhalt lässt sich nur der Reihe nach lesen.");
    const teile = [this.puffer.subarray(Math.min(this.puffer.length, ab - this.ab))]; let da = teile[0].length, vor = Math.max(0, ab - this.ab - this.puffer.length);
    while (da < n) { const x = await this.g.next(); if (x.done) break; let b = x.value; if (vor) { const w = Math.min(vor, b.length); b = b.subarray(w); vor -= w; } if (b.length) { teile.push(b); da += b.length; } }
    this.puffer = verbinden(teile); this.ab = ab; return this.puffer.subarray(0, n);
  }
}

const chromium = () => typeof navigator !== "undefined" && (!!navigator.userAgentData || /Chrome\//.test(navigator.userAgent || ""));
export class Ausgabe {
  /** groesse: ungefähr. klein: Rückgabe als Uint8Array */
  static async neu(groesse) {
    const a = new Ausgabe(); a.gross = groesse > GROSS && typeof Blob !== "undefined";
    if (a.gross && typeof WorkerGlobalScope !== "undefined" && !chromium() && navigator.storage && navigator.storage.getDirectory && navigator.locks) try {
      const dir = await navigator.storage.getDirectory(), n = TMP + crypto.randomUUID(); await new Promise(da => { navigator.locks.request(n, () => { da(); return new Promise(() => {}); }); });      // solange dieser Rechen-Thread lebt
      const hd = await dir.getFileHandle(n, { create: true }); a.datei = { dir, n, hd, w: await hd.createSyncAccessHandle() };
    } catch { a.datei = null; }
    return a;
  }
  constructor() { this.gross = false; this.datei = null; this.teile = []; this.rest = []; this.n = 0; this.laenge = 0; }
  dazu(b) {
    if (!b.length) return; this.rest.push(b); this.n += b.length; this.laenge += b.length;
    if (this.gross && this.n >= STUECK) this.auslagern();
  }
  auslagern() {
    if (!this.rest.length) return;
    if (this.datei) { let ab = this.laenge - this.n; for (const b of this.rest) { if (this.datei.w.write(b, { at: ab }) !== b.length) throw new Error(OHNE_PLATZ); ab += b.length; } } else this.teile.push(new Blob(this.rest));
    this.rest = []; this.n = 0;
  }
  async fertig() {
    if (!this.gross) return verbinden(this.rest.length ? this.rest : [LEER]);
    this.auslagern(); if (this.datei) { this.datei.w.close(); return this.datei.hd.getFile(); }
    try { for (const t of this.teile) await t.slice(0, 1).arrayBuffer(); } catch { throw new Error(OHNE_PLATZ); }      // passt es nicht auf die Platte, merkt man das erst beim Lesen
    return new Blob(this.teile);
  }
  weg() { this.teile = this.rest = []; if (this.datei) { try { this.datei.w.close(); } catch { /* schon zu */ } this.datei.dir.removeEntry(this.datei.n).catch(() => {}); this.datei = null; } }
}
