// Fuzzing (Punkt 97) im JS-Kern: beschädigte .trpf, Sync-Tresore, Text-Codes, Schlüsselbunde, Live-Rahmen dürfen nie
// abstürzen oder Falsches liefern – nur saubere Fehler. node test/fuzz.mjs [Durchläufe] [Startwert]
import fs from "fs";
import * as T from "../src/core.js";
import * as S from "../src/sync.js";
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
const N = +(process.argv[2] || 300); let seed = +(process.argv[3] || Math.floor(Math.random() * 2 ** 30)); console.log("Startwert", seed);
const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; }, ri = n => Math.floor(rnd() * n);
function mutate(b) {
  let a = Array.from(b);
  for (let k = 1 + ri(6); k > 0; k--) {
    const op = rnd();
    if (op < 0.5 && a.length) a[ri(a.length)] ^= 1 << ri(8);
    else if (op < 0.7 && a.length) a.splice(ri(a.length), 1 + ri(64));
    else if (op < 0.85) a.splice(ri(a.length + 1), 0, ...Array.from({ length: 1 + ri(64) }, () => ri(256)));
    else if (a.length) a = a.slice(0, ri(a.length));
  }
  return Uint8Array.from(a);
}
const KR = { s1_master: "A1B2C3D4", s2_master: "DULLUNGEN", s3_master: "DACHADUS", s3_zusatzschluessel: "ÖLLERS55" };
const data = T.randomBytes(200000);
const good = { 2: await T.encryptFile(data, "x.bin", KR, { alt: 2 }), 3: await T.encryptFile(data, "x.bin", KR) };
const blob = S.seal({ items: {} }, "pw", { t: 1, m: 8192, p: 1 });
const code = await T.encodeText("Fuzz-Text mit Ümlauten", KR, 2);
const bund = T.bundleToJson({ ...KR, name: "F" });
let fails = 0;
const clean = e => e && (e instanceof T.TropfenError || e instanceof S.SyncError || e instanceof SyntaxError || /Sync|Tropfen|Schlüssel|ungültig|beschädigt/.test(e.message));
for (let i = 0; i < N; i++) {
  const kind = i % 4;
  try {
    if (kind < 2) {
      const st = 2 + kind, bad = mutate(good[st]);
      try { const r = await T.decryptFile(bad, KR); if (r.data.length !== data.length || r.data.some((x, j) => x !== data[j])) { console.log("FALSCH: andere Daten ohne Fehler"); fails++; } }
      catch (e) { if (!clean(e)) throw e; }
    } else if (kind === 2) {
      try { S.unseal(mutate(blob), "pw"); } catch (e) { if (!clean(e)) throw e; }
      try { T.bundleParse(new TextDecoder().decode(mutate(T.utf8(bund)))); } catch (e) { if (!clean(e)) throw e; }
    } else {
      const m = code.split(""); for (let k = 1 + ri(4); k > 0; k--) m[ri(m.length)] = T.Q32[ri(32)];
      try { const r = await T.decodeText(m.join(""), KR); if (r.plain !== "Fuzz-Text mit Ümlauten") { console.log("FALSCH:", r.plain.slice(0, 40)); fails++; } }
      catch (e) { if (!clean(e)) throw e; }
    }
  } catch (e) { console.log(`ABSTURZ (${e.name}) Durchlauf ${i}, Art ${kind}: ${e.message}`); fails++; }
}
console.log(`\nFuzzing JS: ${N} Durchläufe, ` + (fails ? `${fails} FEHLER` : "ALLE OK"));
process.exit(fails ? 1 : 0);
