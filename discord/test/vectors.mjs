// Prüft die Testvektoren (tests/vectors/tropfen-vectors.json) mit dem JS-Kern – dasselbe muss jede Nachbau-Implementierung schaffen.
import fs from "fs";
import * as T from "../src/core.js";
import * as S from "../src/sync.js";
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
const V = JSON.parse(fs.readFileSync(process.argv[2] || new URL("../../tests/vectors/tropfen-vectors.json", import.meta.url).pathname, "utf8"));
let fails = 0; const ok = (c, n) => { if (!c) { console.log("FAIL " + n); fails++; } };
for (const [n, kr] of Object.entries(V.keyrings)) {
  ok(T.fingerprint(kr) === kr.fingerprint, "Fingerabdruck " + n);
  ok(T.bundleParse(kr.bundle_json).fingerabdruck === kr.fingerprint && !T.bundleParse(kr.bundle_json).warn, "Schlüsselbund-JSON " + n);
}
for (const v of V.text) {
  const kr = V.keyrings[v.keyring];
  if (v.deterministic) ok(T.s1Only(v.plain, kr) === v.code, `S1 gleich (${v.keyring}: ${v.plain.slice(0, 12)})`);
  const r = await T.decodeText(v.code, kr); ok(r.plain === v.plain && r.stage === v.stage, `S${v.stage} entschlüsselt (${v.keyring}: ${v.plain.slice(0, 12)})`);
}
for (const f of V.files) {
  const r = await T.decryptFile(Uint8Array.from(Buffer.from(f.trpf_b64, "base64")), V.keyrings[f.keyring]);
  ok(r.name === f.name && Buffer.from(r.data).toString("base64") === f.plain_b64 && r.stage === f.stage, `.trpf S${f.stage} ${f.name}`);
}
for (const s of V.sync) {
  const blob = S.seal(s.state, s.password, { salt: Uint8Array.from(Buffer.from(s.salt_hex, "hex")), nonce: Uint8Array.from(Buffer.from(s.nonce_hex, "hex")), t: s.t, m: s.m, p: s.p });
  ok(T.fromUtf8(blob).trim() === s.vault, "Sync-Tresor byte-gleich");
  ok(S.sameState(S.unseal(T.utf8(s.vault), s.password), s.state), "Sync-Tresor öffnen");
  for (const [n, id] of Object.entries(s.item_id_examples)) ok(S.itemId(n) === id, "Eintrags-ID " + n);
}
const total = Object.keys(V.keyrings).length * 2 + V.text.length + V.text.filter(v => v.deterministic).length + V.files.length + V.sync.length * 5;
console.log(fails ? `${fails} FEHLER` : `Testvektoren: alle ${total} Prüfungen bestanden (JS)`); process.exit(fails ? 1 : 0);
