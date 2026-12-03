// (3.9.1) Sprachnachrichten – Sprechtaste im Live-Link: aufnehmen, als kleine WAV (IMA-ADPCM, 8 kHz, 4 KB/s) verschlüsselt
// über die Verbindung bzw. den Live-Funk schicken; die Gegenstelle spielt sie sofort ab. Bitgenau wie die App
// (tropfen/audio/voice.py). Erkennungszeichen ist nur der Dateiname „Sprachnachricht-JJJJMMTT-HHMMSS.wav“.
export const VOICE_PREFIX = "Sprachnachricht-", VOICE_FS = 8000, MAX_VOICE_S = 60, BLOCK = 256, SPB = (BLOCK - 4) * 2 + 1;
const STEP = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97,
  107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796,
  876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871,
  5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623,
  27086, 29794, 32767];
const IDX = [-1, -1, -1, -1, 2, 4, 6, 8];
const clamp16 = v => (v < -32768 ? -32768 : v > 32767 ? 32767 : v), clampI = i => (i < 0 ? 0 : i > 88 ? 88 : i);
const p2 = n => String(n).padStart(2, "0");

export function voiceName(d = new Date()) {
  return `${VOICE_PREFIX}${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}-${p2(d.getHours())}${p2(d.getMinutes())}${p2(d.getSeconds())}.wav`;
}
export const isVoice = name => { const b = String(name || "").split(/[\\/]/).pop(); return b.startsWith(VOICE_PREFIX) && b.toLowerCase().endsWith(".wav"); };

export function imaEncode(samples) {
  const n = samples.length, blocks = Math.max(1, Math.ceil(n / SPB)), out = new Uint8Array(blocks * BLOCK);
  let idx = 0, o = 0;
  for (let a = 0; a < Math.max(n, 1); a += SPB) {
    const get = i => (a + i < n ? samples[a + i] | 0 : 0);
    let pred = get(0);
    out[o] = pred & 255; out[o + 1] = (pred >> 8) & 255; out[o + 2] = idx; out[o + 3] = 0; o += 4;
    let lo = -1;
    for (let i = 1; i < SPB; i++) {
      let step = STEP[idx], diff = get(i) - pred, code = 0;
      if (diff < 0) { code = 8; diff = -diff; }
      let vp = step >> 3;
      if (diff >= step) { code |= 4; diff -= step; vp += step; }
      step >>= 1; if (diff >= step) { code |= 2; diff -= step; vp += step; }
      step >>= 1; if (diff >= step) { code |= 1; vp += step; }
      pred = clamp16(code & 8 ? pred - vp : pred + vp); idx = clampI(idx + IDX[code & 7]);
      if (lo < 0) lo = code; else { out[o++] = lo | (code << 4); lo = -1; }
    }
  }
  return out;
}
export function imaDecode(data, n = null, block = BLOCK) {
  const out = [];
  for (let a = 0; a + 3 < data.length; a += block) {
    let pred = (data[a] | (data[a + 1] << 8)) << 16 >> 16, idx = Math.min(88, data[a + 2]);
    out.push(pred);
    const end = Math.min(data.length, a + block);
    for (let j = a + 4; j < end; j++) for (const c of [data[j] & 15, data[j] >> 4]) {
      const step = STEP[idx]; let vp = step >> 3;
      if (c & 4) vp += step; if (c & 2) vp += step >> 1; if (c & 1) vp += step >> 2;
      pred = clamp16(c & 8 ? pred - vp : pred + vp); idx = clampI(idx + IDX[c & 7]); out.push(pred);
    }
  }
  return n == null ? out : out.slice(0, n);
}
const u32 = v => [v & 255, (v >> 8) & 255, (v >> 16) & 255, (v >>> 24) & 255], u16 = v => [v & 255, (v >> 8) & 255], tag = s => [...s].map(c => c.charCodeAt(0));
export function wavIma(samples, fs = VOICE_FS) {
  const data = imaEncode(samples), n = samples.length;
  const fmt = [...u16(0x11), ...u16(1), ...u32(fs), ...u32(Math.floor(fs * BLOCK / SPB)), ...u16(BLOCK), ...u16(4), ...u16(2), ...u16(SPB)];
  const head = [...tag("fmt "), ...u32(fmt.length), ...fmt, ...tag("fact"), ...u32(4), ...u32(n), ...tag("data"), ...u32(data.length)];
  const out = new Uint8Array(12 + head.length + data.length);
  out.set([...tag("RIFF"), ...u32(4 + head.length + data.length), ...tag("WAVE")]); out.set(head, 12); out.set(data, 12 + head.length);
  return out;
}
export function wavRead(b) {
  const td = new TextDecoder(), s4 = i => td.decode(b.subarray(i, i + 4)), r32 = i => (b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24)) >>> 0, r16 = i => b[i] | (b[i + 1] << 8);
  if (s4(0) !== "RIFF" || s4(8) !== "WAVE") throw new Error("Keine WAV-Datei.");
  let pos = 12, fmt = null, raw = null, fact = null;
  while (pos + 8 <= b.length) {
    const id = s4(pos), ln = r32(pos + 4), body = b.subarray(pos + 8, pos + 8 + ln); pos += 8 + ln + (ln & 1);
    if (id === "fmt ") fmt = body; else if (id === "data") raw = body; else if (id === "fact" && ln >= 4) fact = r32(pos - ln - (ln & 1));
  }
  if (!fmt || !raw) throw new Error("WAV unvollständig.");
  const tg = fmt[0] | (fmt[1] << 8), ch = fmt[2] | (fmt[3] << 8), fs = (fmt[4] | (fmt[5] << 8) | (fmt[6] << 16) | (fmt[7] << 24)) >>> 0, align = fmt[12] | (fmt[13] << 8), bits = fmt[14] | (fmt[15] << 8);
  if (tg === 0x11 && ch === 1) return { fs, x: Float32Array.from(imaDecode(raw, fact, align), v => v / 32768) };
  if (tg === 1 && bits === 16) { const n = Math.floor(raw.length / 2 / ch), x = new Float32Array(n); for (let i = 0; i < n; i++) x[i] = ((r16Of(raw, 2 * i * ch)) << 16 >> 16) / 32768; return { fs, x }; }
  throw new Error("WAV-Format wird für Sprachnachrichten nicht unterstützt.");
}
const r16Of = (b, i) => b[i] | (b[i + 1] << 8);

/** Abtastrate wandeln (beim Verkleinern vorher Tiefpass) – wie in der App */
export function resample(x, fsIn, fsOut) {
  if (fsIn === fsOut || !x.length) return Float64Array.from(x);
  let y = Float64Array.from(x);
  if (fsOut < fsIn) {
    const fc = 0.45 * fsOut / fsIn, L = 63, h = new Float64Array(L); let sum = 0;
    for (let i = 0; i < L; i++) { const t = i - (L - 1) / 2, s = t === 0 ? 1 : Math.sin(Math.PI * 2 * fc * t) / (Math.PI * 2 * fc * t); h[i] = 2 * fc * s * (0.54 - 0.46 * Math.cos(2 * Math.PI * i / (L - 1))); sum += h[i]; }
    const z = new Float64Array(y.length), half = (L - 1) >> 1;
    for (let i = 0; i < y.length; i++) { let acc = 0; for (let k = 0; k < L; k++) { const j = i + half - k; if (j >= 0 && j < y.length) acc += y[j] * h[k]; } z[i] = acc / sum; }
    y = z;
  }
  const n = Math.round(y.length * fsOut / fsIn), out = new Float64Array(n);
  for (let i = 0; i < n; i++) { const t = i * fsIn / fsOut, j = Math.floor(t), f = t - j; out[i] = j + 1 < y.length ? y[j] * (1 - f) + y[j + 1] * f : y[y.length - 1]; }
  return out;
}
/** Aufnahme (float, beliebige Rate) -> Sprachnachricht (WAV-Bytes) */
export function toVoice(x, fsIn) {
  let y = resample(x, fsIn, VOICE_FS); y = y.subarray(0, MAX_VOICE_S * VOICE_FS);
  if (!y.length) throw new Error("Die Aufnahme ist leer.");
  let m = 0; for (const v of y) m += v; m /= y.length;
  let pk = 0; for (let i = 0; i < y.length; i++) { y[i] -= m; pk = Math.max(pk, Math.abs(y[i])); }
  const g = Math.min(0.9 / (pk || 1), 12), q = new Int16Array(y.length);
  for (let i = 0; i < y.length; i++) q[i] = clamp16(Math.round(y[i] * g * 32767));
  return wavIma(q, VOICE_FS);
}

/** Sprechtaste: Mikrofon (Standard-Aufnahmegerät, mit Rauschunterdrückung – es ist Sprache) aufnehmen */
export class VoiceRecorder {
  async start() {
    const md = navigator.mediaDevices;
    if (!md || !md.getUserMedia) throw new Error("Mikrofon ist hier nicht verfügbar.");
    this.stream = await md.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
    this.ctx = new AudioContext(); this.fs = this.ctx.sampleRate; this.parts = []; this.t0 = performance.now();
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.proc = this.ctx.createScriptProcessor(4096, 1, 1);
    this.proc.onaudioprocess = e => this.parts.push(Float32Array.from(e.inputBuffer.getChannelData(0)));
    const mute = this.ctx.createGain(); mute.gain.value = 0;
    src.connect(this.proc); this.proc.connect(mute); mute.connect(this.ctx.destination);
    if (this.ctx.state === "suspended") await this.ctx.resume().catch(() => {});
  }
  seconds() { return this.t0 ? (performance.now() - this.t0) / 1000 : 0; }
  _close() {
    try { this.proc && (this.proc.onaudioprocess = null); } catch {}
    try { this.stream && this.stream.getTracks().forEach(t => t.stop()); } catch {}
    try { this.ctx && this.ctx.close(); } catch {}
  }
  /** -> WAV-Bytes oder null (zu kurz) */
  stop() {
    this._close();
    const n = this.parts.reduce((a, p) => a + p.length, 0); if (n < 0.3 * this.fs) return null;
    const x = new Float32Array(n); let i = 0; for (const p of this.parts) { x.set(p, i); i += p.length; }
    this.parts = []; return toVoice(x, this.fs);
  }
  cancel() { this._close(); this.parts = []; }
}

/** Sprachnachricht abspielen (Standard-Lautsprecher) */
export async function playVoice(bytes) {
  const { fs, x } = wavRead(bytes);
  const c = new AudioContext(), y = resample(x, fs, c.sampleRate), buf = c.createBuffer(1, y.length, c.sampleRate);
  buf.copyToChannel(Float32Array.from(y), 0);
  const s = c.createBufferSource(); s.buffer = buf; s.connect(c.destination);
  if (c.state === "suspended") await c.resume().catch(() => {});
  s.onended = () => { try { c.close(); } catch {} };
  s.start();
  return y.length / c.sampleRate;
}
