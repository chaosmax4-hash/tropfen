// Steganografie (Punkt 32) – gleiches Verfahren wie tropfen/core/stego.py der App: .trpf-Daten in den niedrigsten Bits
// von R, G, B eines PNG ("TRSG" ‖ u32 n ‖ Daten ‖ u32 CRC-32). PNG-Lesen/-Schreiben hier ohne Canvas (exakt, auch mit Alpha).
import pako from "pako";

export const MAGIC = [0x54, 0x52, 0x53, 0x47];
const SIG = [137, 80, 78, 71, 13, 10, 26, 10];
export class StegoError extends Error { constructor(m) { super(m); this.kind = "stego"; } }

const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
export function crc32(b, c = 0xFFFFFFFF) { for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8); return c >>> 0; }
const u32 = (b, o) => ((b[o] << 24) | (b[o + 1] << 16) | (b[o + 2] << 8) | b[o + 3]) >>> 0;
const put32 = v => [(v >>> 24) & 255, (v >>> 16) & 255, (v >>> 8) & 255, v & 255];
const isPng = d => SIG.every((v, i) => d[i] === v);

function paeth(a, b, c) { const p = a + b - c, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - c); return pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }

/** PNG -> {w, h, px: Uint8Array RGBA} */
export function pngRead(d) {
  if (!isPng(d)) throw new StegoError("Kein PNG-Bild.");
  let pos = 8, hdr = null, plte = null, trns = null; const idat = [];
  while (pos + 8 <= d.length) {
    const n = u32(d, pos), typ = String.fromCharCode(...d.subarray(pos + 4, pos + 8)), body = d.subarray(pos + 8, pos + 8 + n); pos += 12 + n;
    if (typ === "IHDR") hdr = { w: u32(body, 0), h: u32(body, 4), depth: body[8], ctype: body[9], inter: body[12] };
    else if (typ === "IDAT") idat.push(body); else if (typ === "PLTE") plte = body; else if (typ === "tRNS") trns = body; else if (typ === "IEND") break;
  }
  if (!hdr) throw new StegoError("PNG beschädigt.");
  const { w, h, depth, ctype, inter } = hdr;
  if (depth !== 8 || inter !== 0 || ![0, 2, 3, 4, 6].includes(ctype)) throw new StegoError("Dieses PNG-Format wird nicht unterstützt (nur 8 Bit, ohne Interlace).");
  if (w * h > 40e6) throw new StegoError("Bild zu groß.");
  const ch = { 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 }[ctype], stride = w * ch;
  const all = new Uint8Array(idat.reduce((a, b) => a + b.length, 0)); let k = 0; for (const b of idat) { all.set(b, k); k += b.length; }
  const raw = pako.inflate(all);
  if (raw.length < h * (stride + 1)) throw new StegoError("PNG beschädigt (zu wenig Bilddaten).");
  const px = new Uint8Array(w * h * 4); let prev = new Uint8Array(stride); k = 0;
  for (let y = 0; y < h; y++) {
    const f = raw[k], line = raw.slice(k + 1, k + 1 + stride); k += stride + 1;
    if (f === 1) for (let i = ch; i < stride; i++) line[i] = (line[i] + line[i - ch]) & 255;
    else if (f === 2) for (let i = 0; i < stride; i++) line[i] = (line[i] + prev[i]) & 255;
    else if (f === 3) for (let i = 0; i < stride; i++) line[i] = (line[i] + (((i >= ch ? line[i - ch] : 0) + prev[i]) >> 1)) & 255;
    else if (f === 4) for (let i = 0; i < stride; i++) line[i] = (line[i] + paeth(i >= ch ? line[i - ch] : 0, prev[i], i >= ch ? prev[i - ch] : 0)) & 255;
    else if (f !== 0) throw new StegoError("PNG beschädigt (Filter).");
    const o = y * w * 4;
    for (let x = 0; x < w; x++) {
      let r, g, b, a = 255;
      if (ctype === 6) { r = line[4 * x]; g = line[4 * x + 1]; b = line[4 * x + 2]; a = line[4 * x + 3]; }
      else if (ctype === 2) { r = line[3 * x]; g = line[3 * x + 1]; b = line[3 * x + 2]; }
      else if (ctype === 0) { r = g = b = line[x]; }
      else if (ctype === 4) { r = g = b = line[2 * x]; a = line[2 * x + 1]; }
      else { if (!plte) throw new StegoError("PNG beschädigt (Palette fehlt)."); const i = line[x]; r = plte[3 * i]; g = plte[3 * i + 1]; b = plte[3 * i + 2]; a = trns && i < trns.length ? trns[i] : 255; }
      px[o + 4 * x] = r; px[o + 4 * x + 1] = g; px[o + 4 * x + 2] = b; px[o + 4 * x + 3] = a;
    }
    prev = line;
  }
  return { w, h, px };
}

export function pngWrite(w, h, px) {
  const stride = w * 4, raw = new Uint8Array(h * (stride + 1));
  for (let y = 0; y < h; y++) {
    raw[y * (stride + 1)] = 2;
    for (let i = 0; i < stride; i++) raw[y * (stride + 1) + 1 + i] = (px[y * stride + i] - (y ? px[(y - 1) * stride + i] : 0)) & 255;
  }
  const chunk = (t, b) => { const tb = new Uint8Array(4 + b.length); tb.set([...t].map(c => c.charCodeAt(0))); tb.set(b, 4); return [...put32(b.length), ...tb, ...put32(crc32(tb) ^ 0xFFFFFFFF)]; };
  const ihdr = new Uint8Array([...put32(w), ...put32(h), 8, 6, 0, 0, 0]), z = pako.deflate(raw, { level: 9 });
  const parts = [SIG, chunk("IHDR", ihdr), chunk("IDAT", z), chunk("IEND", new Uint8Array(0))];
  const out = new Uint8Array(parts.reduce((a, p) => a + p.length, 0)); let k = 0; for (const p of parts) { out.set(p, k); k += p.length; }
  return out;
}

export const capacity = (w, h) => Math.max(0, Math.floor(w * h * 3 / 8) - 12);

/** Zu kleines Bild: ganzzahlig vergrößern (jeder Bildpunkt k×k – sieht aus wie vorher, nur größer). Gleich in der App. */
export function fit(img, nBytes) {
  const need = Math.floor((nBytes + 12) * 8 / 3) + 1;
  if (img.w * img.h >= need) return img;
  const k = Math.ceil(Math.sqrt(need / (img.w * img.h))), w = img.w * k, h = img.h * k;
  if (w * h > 40000000) throw new StegoError(`Datei zu groß für ein Bild (${nBytes} Byte) – lieber „Datei verschlüsseln“.`);
  const px = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) {
    const sy = Math.floor(y / k) * img.w;
    for (let x = 0; x < w; x++) { const s = 4 * (sy + Math.floor(x / k)), o = 4 * (y * w + x); px[o] = img.px[s]; px[o + 1] = img.px[s + 1]; px[o + 2] = img.px[s + 2]; px[o + 3] = img.px[s + 3]; }
  }
  return { w, h, px };
}

/** {w,h,px} (RGBA) + Daten -> PNG (zu kleine Bilder werden vorher vergrößert) */
export function embed(img, data, strict = false) {
  if (!strict) img = fit(img, data.length);
  const { w, h } = img, px = new Uint8Array(img.px);
  if (data.length > capacity(w, h)) throw new StegoError(`Bild zu klein: ${w}×${h} fasst ${capacity(w, h)} Byte, gebraucht ${data.length} – mindestens ${Math.floor((data.length + 12) * 8 / 3) + 1} Pixel.`);
  const c = crc32(data) ^ 0xFFFFFFFF;
  const pay = new Uint8Array(12 + data.length); pay.set(MAGIC); pay.set(put32(data.length), 4); pay.set(data, 8); pay.set(put32(c >>> 0), 8 + data.length);
  let bit = 0;
  for (const byte of pay) for (let k = 7; k >= 0; k--) { const p = Math.floor(bit / 3), i = 4 * p + bit % 3; px[i] = (px[i] & 0xFE) | ((byte >> k) & 1); bit++; }
  return pngWrite(w, h, px);
}
function readBytes(px, startBit, n) {
  const out = new Uint8Array(n); let bit = startBit;
  for (let j = 0; j < n; j++) { let v = 0; for (let k = 0; k < 8; k++) { v = (v << 1) | (px[4 * Math.floor(bit / 3) + bit % 3] & 1); bit++; } out[j] = v; }
  return out;
}
/** PNG-Bytes -> versteckte Daten oder null */
export function extract(png) {
  let img; try { img = pngRead(png); } catch { return null; }
  const { w, h, px } = img;
  if (w * h * 3 < 96) return null;
  const head = readBytes(px, 0, 8);
  if (!MAGIC.every((v, i) => head[i] === v)) return null;
  const n = u32(head, 4);
  if (n > capacity(w, h)) throw new StegoError("Verstecktes Bild beschädigt (Länge).");
  const body = readBytes(px, 64, n + 4), data = body.slice(0, n);
  if (((crc32(data) ^ 0xFFFFFFFF) >>> 0) !== u32(body, n)) throw new StegoError("Verstecktes Bild beschädigt (Prüfsumme) – wurde das Bild verändert oder neu gespeichert?");
  return data;
}

/** Ohne eigenes Bild: Farbverlauf wie in der App */
export function cover(nBytes) {
  const need = Math.floor((nBytes + 12) * 8 / 3) + 1; let w = 640, h = 360;
  while (w * h < need) { w = Math.floor(w * 1.25) + 1; h = Math.floor(h * 1.25) + 1; }
  const px = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const o = 4 * (y * w + x); px[o] = 40 + Math.floor(120 * x / w); px[o + 1] = 90 + Math.floor(100 * y / h); px[o + 2] = 200 - Math.floor(80 * x / w); px[o + 3] = 255; }
  return { w, h, px };
}

/** Browser: beliebiges Bild (JPG/PNG/WebP …) -> {w,h,px}. PNG wird exakt gelesen, sonst über Canvas (Alpha = 255). */
export async function imageFromFile(bytes, type) {
  if (isPng(bytes)) { try { return pngRead(bytes); } catch {} }
  const bmp = await createImageBitmap(new Blob([bytes], { type: type || "image/*" }));
  const c = typeof OffscreenCanvas !== "undefined" ? new OffscreenCanvas(bmp.width, bmp.height) : Object.assign(document.createElement("canvas"), { width: bmp.width, height: bmp.height });
  const g = c.getContext("2d"); g.drawImage(bmp, 0, 0);
  const px = new Uint8Array(g.getImageData(0, 0, bmp.width, bmp.height).data.buffer.slice(0));
  for (let i = 3; i < px.length; i += 4) px[i] = 255;
  return { w: bmp.width, h: bmp.height, px };
}
export { isPng };
