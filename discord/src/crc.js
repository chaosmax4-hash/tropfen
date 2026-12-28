// CRC-32 (wie zlib.crc32, mit Startwert) – acht Byte auf einmal („slicing by 8“). Für ZIP, Fehlerschutz und Laufwerk-Dateien
const T = Array.from({ length: 8 }, () => new Uint32Array(256));
for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; T[0][n] = c >>> 0; }
for (let j = 1; j < 8; j++) for (let n = 0; n < 256; n++) T[j][n] = T[0][T[j - 1][n] & 255] ^ (T[j - 1][n] >>> 8);
export function crc32(b, start = 0) {
  const [a0, a1, a2, a3, a4, a5, a6, a7] = T; let c = ~start, i = 0;
  for (const n = b.length - 7; i < n; i += 8) {
    c ^= b[i] | b[i + 1] << 8 | b[i + 2] << 16 | b[i + 3] << 24;
    c = a7[c & 255] ^ a6[c >>> 8 & 255] ^ a5[c >>> 16 & 255] ^ a4[c >>> 24] ^ a3[b[i + 4]] ^ a2[b[i + 5]] ^ a1[b[i + 6]] ^ a0[b[i + 7]];
  }
  for (; i < b.length; i++) c = a0[(c ^ b[i]) & 255] ^ (c >>> 8);
  return ~c >>> 0;
}
