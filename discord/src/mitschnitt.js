// (3.9.7) Ton des Live-Funks mitschneiden, zur Fehlersuche: eine WAV-Datei mit zwei Kanälen – links alles, was Tropfen gehört hat, rechts, was es
// zur selben Zeit gesendet hat (wie audio/mitschnitt.py der App). Der Browser sammelt im Speicher, darum ist nach zehn Minuten Schluss.
export const MAX_S = 600;
const pcm = x => Math.round(Math.max(-1, Math.min(1, x || 0)) * 32767);

export class Mitschnitt {
  constructor(fs, maxS = MAX_S) { this.fs = Math.round(fs); this.teile = []; this.n = 0; this.rest = Math.floor(maxS * this.fs); this.warten = []; this.pos = 0; }
  /** Diese Sendung beginnt jetzt (rechter Kanal) */
  gesendet(f32) { this.warten.push(Float32Array.from(f32)); }
  /** Der nächste Block vom Eingang (linker Kanal) – er gibt die Zeit vor. false = voll */
  gehoert(blk) {
    const n = Math.min(blk.length, this.rest); if (!n) return false;
    const aus = new Int16Array(2 * n);
    for (let i = 0; i < n; i++) {
      aus[2 * i] = pcm(blk[i]);
      if (this.warten.length) { const w = this.warten[0]; aus[2 * i + 1] = pcm(w[this.pos++]); if (this.pos >= w.length) { this.warten.shift(); this.pos = 0; } }
    }
    this.teile.push(aus); this.n += n; this.rest -= n; return this.rest > 0;
  }
  get sekunden() { return this.n / this.fs; }
  wav() {
    const daten = this.n * 4, b = new Uint8Array(44 + daten), v = new DataView(b.buffer), txt = (o, s) => { for (let i = 0; i < s.length; i++) b[o + i] = s.charCodeAt(i); };
    txt(0, "RIFF"); v.setUint32(4, 36 + daten, true); txt(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 2, true);
    v.setUint32(24, this.fs, true); v.setUint32(28, this.fs * 4, true); v.setUint16(32, 4, true); v.setUint16(34, 16, true); txt(36, "data"); v.setUint32(40, daten, true);
    let o = 44; for (const t of this.teile) for (let i = 0; i < t.length; i++, o += 2) v.setInt16(o, t[i], true);
    return b;
  }
}
