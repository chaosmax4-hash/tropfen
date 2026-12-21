// (3.9.7) Synchrones AES-256-CTR (Direktverbindung, S3-Schicht) gegen FIPS-197 und WebCrypto prüfen.
import { aesCtr, aesCtrSync } from "../src/core.js";
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const hx = s => Uint8Array.from(s.match(/../g).map(h => parseInt(h, 16)));
const toHex = b => [...b].map(x => x.toString(16).padStart(2, "0")).join("");
// FIPS-197 Anhang C.3: AES-256, Klartext 00112233…ff – als CTR mit IV = Klartext und Daten = 0 ergibt das den Block selbst
const key = hx("000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f");
const blk = aesCtrSync(key, hx("00112233445566778899aabbccddeeff"), new Uint8Array(16));
ok(toHex(blk) === "8ea2b7ca516745bfeafc49904b496089", "FIPS-197 C.3 (AES-256): " + toHex(blk));
// NIST SP 800-38A F.5.5 (CTR-AES256.Encrypt), erste zwei Blöcke
const k2 = hx("603deb1015ca71be2b73aef0857d77811f352c073b6108d72d9810a30914dff4");
const iv = hx("f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff");
const pt = hx("6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e51");
ok(toHex(aesCtrSync(k2, iv, pt)) === "601ec313775789a5b7a7f504bbf3d228f443e3ca4d62b59aca84e990cacaf5c5", "NIST SP 800-38A F.5.5 (CTR-AES256)");
// zufällige Längen, Zählerüberlauf: gleich wie WebCrypto
let gleich = true;
for (let n = 0; n < 40; n++) {
  const k = crypto.getRandomValues(new Uint8Array(32)), v = crypto.getRandomValues(new Uint8Array(16));
  if (n % 5 === 0) v.fill(0xff, 12);                                                      // Überlauf über mehrere Bytes
  const d = crypto.getRandomValues(new Uint8Array(Math.floor(Math.random() * 300)));
  if (toHex(aesCtrSync(k, v, d)) !== toHex(await aesCtr(k, v, d))) { gleich = false; break; }
}
ok(gleich, "40 Zufallsfälle (auch Zählerüberlauf) byte-gleich mit WebCrypto");
const t0 = performance.now(); aesCtrSync(k2, iv, new Uint8Array(32 << 10)); const ms = performance.now() - t0;
ok(ms < 5000, `Tempo: 32 KiB in ${ms.toFixed(0)} ms (≈ ${(32 / (ms / 1000)).toFixed(0)} KiB/s)`);
console.log(fails ? `${fails} FEHLER` : "ALLE OK"); process.exit(fails ? 1 : 0);
