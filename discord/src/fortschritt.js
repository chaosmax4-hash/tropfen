// (3.9.7) Fortschritt langer Aufträge in Discord-Plugin, Web-App und Erweiterung: Balken, Tempo und Restzeit – wie unten im Fenster der App
// (tropfen/resources.py). Der Rechen-Thread meldet den Anteil (0…1) und die fertigen Byte, siehe worker.js und engine.js.

export class Fortschritt {
  constructor(jetzt = () => performance.now()) { this.jetzt = jetzt; this.neu(); }
  neu() { this.start = this.jetzt(); this.anteil = 0; this.punkte = []; }
  melde(anteil, menge) {
    const t = this.jetzt(); this.anteil = Math.min(1, Math.max(0, anteil || 0));
    this.punkte.push([t, menge || 0]); while (this.punkte.length > 2 && t - this.punkte[0][0] > 5000) this.punkte.shift();
  }
  /** Byte je Sekunde über die letzten Sekunden, null = noch nichts zu sagen */
  tempo() { const p = this.punkte, a = p[0], b = p[p.length - 1]; return p.length > 2 && b[0] - a[0] > 500 && b[1] > a[1] ? (b[1] - a[1]) / (b[0] - a[0]) * 1000 : null; }
  /** Restzeit in Sekunden, null = noch nicht abzusehen */
  rest() { const s = (this.jetzt() - this.start) / 1000; return this.anteil > 0.01 && this.anteil < 1 && s > 1 ? s * (1 - this.anteil) / this.anteil : null; }
  /** „43 %  12,5 MB/s  noch ≈ 8 s“ */
  text(fill, fmtSize) {
    const v = this.tempo(), r = this.rest(), s = r == null ? 0 : Math.max(1, Math.round(r));
    return [`${Math.floor(this.anteil * 100)} %`, v && fmtSize(v) + "/s", s && (s < 90 ? fill("noch ≈ {0} s", s) : fill("noch ≈ {0} min {1} s", Math.floor(s / 60), String(s % 60).padStart(2, "0")))].filter(Boolean).join("  ");
  }
}

/** Zeile mit Balken und Text: {el, start(), melde(anteil, menge), ende()} – erst zu sehen, wenn der Auftrag etwas gemeldet hat */
export function fortschrittZeile(h, fill, fmtSize) {
  const f = new Fortschritt(), balken = h("progress", { max: "1", value: "0" }), text = h("span", {}), el = h("div", { class: "trpf-fort", hidden: true, "data-notr": "1" }, balken, text);
  return { el, start() { f.neu(); el.hidden = true; }, ende() { el.hidden = true; },
    melde(anteil, menge) { f.melde(anteil, menge); balken.value = f.anteil; text.textContent = f.text(fill, fmtSize); el.hidden = false; } };
}
export const FORT_CSS = `
.trpf-fort{display:flex;gap:10px;align-items:center;margin:4px 0;font-size:13px;font-variant-numeric:tabular-nums}.trpf-fort[hidden]{display:none}
.trpf-fort progress{flex:0 1 220px;min-width:80px;height:8px;accent-color:var(--brand-500,var(--akzent,#3866dc))}
`;
