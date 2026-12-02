// Schleifentest für die Live-Einrichtung (Punkt 43) – gleiche Prüftöne und Auswertung wie tropfen/audio/looptest.py der App.
export const TONES = [700, 1100, 1700, 2600];
const PRE = 0.30, SEG = 0.40, POST = 0.30, RAMP = 0.010, AMP = 10 ** (-12 / 20);

export function signal(fs) {
  const nPre = Math.floor(PRE * fs), nSeg = Math.floor(SEG * fs), nPost = Math.floor(POST * fs), nR = Math.max(1, Math.floor(RAMP * fs));
  const out = new Float32Array(nPre + 4 * nSeg + nPost); let k = nPre;
  for (const f of TONES) { const w = 2 * Math.PI * f / fs; for (let i = 0; i < nSeg; i++) out[k++] = AMP * Math.min(1, i / nR, (nSeg - 1 - i) / nR) * Math.sin(w * i); }
  return out;
}
function goertzel(x, start, n, f, fs) {
  const w = 2 * Math.PI * f / fs, c = 2 * Math.cos(w); let s1 = 0, s2 = 0;
  for (let i = start; i < start + n; i++) { const s0 = x[i] + c * s1 - s2; s2 = s1; s1 = s0; }
  return Math.max(s1 * s1 + s2 * s2 - c * s1 * s2, 1e-30) / (n * n);
}
const db = p => 10 * Math.log10(Math.max(p, 1e-30));
const r1 = v => Math.round(v * 10) / 10;

export function analyze(x, fs) {
  const n = x.length;
  const res = { ok: false, stufe: "nichts", pegel_db: -120, spitze_db: -120, snr_db: 0, verzoegerung_ms: null, gang_db: 0, tipps: [] };
  if (n < Math.floor(0.5 * fs)) { res.tipps.push("Aufnahme zu kurz."); return res; }
  let peak = 0; for (let i = 0; i < n; i++) peak = Math.max(peak, Math.abs(x[i])); peak = peak || 1e-9;
  res.spitze_db = r1(20 * Math.log10(peak));
  const win = Math.max(1, Math.floor(0.010 * fs)), en = [];
  for (let i = 0; i < n - win; i += win) en.push(goertzel(x, i, win, TONES[0], fs));
  if (!en.length) { res.tipps.push("Aufnahme zu kurz."); return res; }
  const floor = [...en].sort((a, b) => a - b)[Math.floor(en.length / 2)];
  const thr = Math.max(10 ** (-75 / 10), floor * 10 ** 1.2);
  let onset = null;
  for (let k = 0; k + 2 < en.length; k++) if (en[k] > thr && en[k + 1] > thr && en[k + 2] > thr) { onset = k; break; }
  const seg = Math.floor(SEG * fs);
  if (onset === null || peak < 10 ** (-60 / 20)) {
    res.tipps.push("Nichts empfangen: „Hören von“ ist nicht das Gegenstück zu „Senden an“ (bei VB-CABLE: Senden an „CABLE Input“, Hören von „CABLE Output“) oder das Kabel ist nicht installiert.",
      "Windows: Einstellungen → Datenschutz → Mikrofon: Zugriff für Apps erlauben.");
    return res;
  }
  const start = onset * win;
  res.verzoegerung_ms = Math.round(Math.max(0, start / fs - PRE) * 1000);
  if (start + 4 * seg > n) { res.tipps.push("Aufnahme endet zu früh (Verzögerung zu groß?)."); return res; }
  const snrs = [], levels = [], m = Math.floor(seg * 0.6), off = Math.floor(seg * 0.2);
  TONES.forEach((f, k) => {
    const s0 = start + k * seg + off, p = goertzel(x, s0, m, f, fs);
    const other = TONES.filter(g => g !== f).reduce((a, g) => a + goertzel(x, s0, m, g, fs), 0) / 3;
    let tot = 0; for (let i = s0; i < s0 + m; i++) tot += x[i] * x[i]; tot /= m;
    const noise = Math.max(other, tot - 2 * p, 1e-12);
    snrs.push(Math.max(-30, db(2 * p / noise))); levels.push(db(2 * p));
  });
  let rms = 0; for (let i = start; i < start + 4 * seg; i++) rms += x[i] * x[i]; rms /= 4 * seg;
  res.pegel_db = r1(db(rms)); res.snr_db = r1(Math.min(...snrs)); res.gang_db = r1(Math.max(...levels) - Math.min(...levels));
  if (res.spitze_db > -0.5) res.tipps.push("Übersteuert: Pegel am Ausgang oder Eingang verringern.");
  if (res.pegel_db < -45) res.tipps.push("Sehr leise: Lautstärke von „Senden an“ und Aufnahmepegel von „Hören von“ (Windows-Sound) erhöhen.");
  if (res.gang_db > 12) res.tipps.push("Töne sehr ungleich laut: Klangverbesserungen/Equalizer am Gerät ausschalten (Windows-Sound → Eigenschaften → Erweitert).");
  if (res.snr_db < 15) res.tipps.push("Viel Störung: Rauschunterdrückung/Echo-Unterdrückung aus, keine anderen Programme auf diesem Kabel.");
  res.stufe = res.snr_db >= 30 && res.pegel_db >= -40 && res.spitze_db <= -0.5 ? "gut" : res.snr_db >= 15 ? "mittel" : "schlecht";
  res.ok = res.stufe === "gut" || res.stufe === "mittel";
  return res;
}

const LABELS = { gut: "Gut", mittel: "Mittel", schlecht: "Schlecht" };
export function summary(r, T = s => s) {
  if (r.stufe === "nichts") return T("✗ Schleifentest: nichts empfangen.");
  const icon = { gut: "✓", mittel: "◐", schlecht: "✗" }[r.stufe];
  return T(`${icon} Schleifentest: ${T(LABELS[r.stufe])} – Pegel ${Math.round(r.pegel_db)} dBFS, Störabstand ${Math.round(r.snr_db)} dB, Verzögerung ${r.verzoegerung_ms} ms.`);
}

/** Im Browser/Discord: Prüftöne auf Ausgabegerät outId spielen und Eingabegerät inId aufnehmen (WebAudio). */
export async function runWebAudio(outId, inId) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { deviceId: inId ? { exact: inId } : undefined, echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 } });
  const ctx = new AudioContext({ latencyHint: "interactive" });
  try {
    if (outId && ctx.setSinkId) await ctx.setSinkId(outId);
    const fs = ctx.sampleRate, sig = signal(fs);
    const src = ctx.createMediaStreamSource(stream), proc = ctx.createScriptProcessor(4096, 1, 1), chunks = [];
    proc.onaudioprocess = e => chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
    const sink = ctx.createGain(); sink.gain.value = 0;
    src.connect(proc); proc.connect(sink); sink.connect(ctx.destination);
    const buf = ctx.createBuffer(1, sig.length, fs); buf.copyToChannel(sig, 0);
    const play = ctx.createBufferSource(); play.buffer = buf; play.connect(ctx.destination);
    await new Promise(r => setTimeout(r, 150));
    const before = chunks.reduce((a, c) => a + c.length, 0);
    play.start();
    await new Promise(r => setTimeout(r, (sig.length / fs + 0.9) * 1000));
    proc.disconnect(); src.disconnect();
    const len = chunks.reduce((a, c) => a + c.length, 0), rec = new Float32Array(len); let k = 0;
    for (const c of chunks) { rec.set(c, k); k += c.length; }
    const res = analyze(rec, fs);
    if (res.verzoegerung_ms != null) res.verzoegerung_ms = Math.max(0, Math.round(res.verzoegerung_ms - before / fs * 1000));
    return res;
  } finally { stream.getTracks().forEach(t => t.stop()); ctx.close().catch(() => {}); }
}
