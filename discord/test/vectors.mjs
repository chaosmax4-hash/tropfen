// Prüft die Testvektoren (tests/vectors/tropfen-vectors.json) mit dem JS-Kern – dasselbe muss jede Nachbau-Implementierung schaffen.
import fs from "fs";
import * as T from "../src/core.js";
import * as S from "../src/sync.js";
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
const V = JSON.parse(fs.readFileSync(process.argv[2] || new URL("../../tests/vectors/tropfen-vectors.json", import.meta.url).pathname, "utf8"));
let fails = 0; const ok = (c, n) => { if (!c) { console.log("FAIL " + n); fails++; } };
for (const [n, kr] of Object.entries(V.keyrings)) {
  ok(T.pruefwert(kr) === kr.fingerprint, "Prüfwert (Feld „fingerabdruck“ der Datei) " + n);
  ok(T.fingerprint(kr) === kr.fingerprint_slow, "Fingerabdruck aus der langsamen Ableitung (3.9.7, E4) " + n);
  ok(T.bundleParse(kr.bundle_json, "", true).fingerabdruck === kr.fingerprint_slow && !T.bundleParse(kr.bundle_json).warn, "Schlüsselbund-JSON " + n);
}
for (const v of V.text) {
  const kr = V.keyrings[v.keyring];
  if (v.deterministic) ok(T.s1Only(v.plain, kr) === v.code, `S1 gleich (${v.keyring}: ${v.plain.slice(0, 12)})`);
  const r = await T.decodeText(v.code, kr); ok(r.plain === v.plain && r.stage === v.stage, `S${v.stage} entschlüsselt (${v.keyring}: ${v.plain.slice(0, 12)})`);
}
for (const f of V.files) {
  const r = await T.decryptFile(Uint8Array.from(Buffer.from(f.trpf_b64, "base64")), V.keyrings[f.keyring]);
  ok(r.name === f.name && Buffer.from(r.data).toString("base64") === f.plain_b64 && r.stage === f.stage && r.version === (f.version || 1),
     `.trpf v${f.version || 1} S${f.stage} ${f.name}`);
}
ok([...new Set(V.files.map(f => f.version || 1))].sort().join() === "1,2,3" && T.FILE_VERSION === 3,
   ".trpf: Prüfwerte für Version 1, 2 und 3 (echtes S1 → S2 → S3, wird geschrieben)");
// Version 3: S1 zuerst – mit falschem Master S1 öffnet sich nichts (S2/S3 passen), und ohne Master S1 wird nicht verschlüsselt
{
  const f = V.files.find(x => x.version === 3 && x.stage === 3 && x.name === "brief.txt"), kr = V.keyrings[f.keyring];
  let msg = "";
  try { await T.decryptFile(Uint8Array.from(Buffer.from(f.trpf_b64, "base64")), { ...kr, s1_master: kr.s1_master + "x" }); } catch (e) { msg = e.message; }
  ok(/Prüfung fehlgeschlagen – Master S1, Master S2/.test(msg), "falscher Master S1 wird erkannt: " + msg);
  const f2 = V.files.find(x => x.version === 2 && x.stage === 3 && x.name === "brief.txt"); msg = "";
  try { await T.decryptFile(Uint8Array.from(Buffer.from(f2.trpf_b64, "base64")), { ...kr, s1_master: kr.s1_master + "x" }); } catch (e) { msg = e.message; }
  ok(/Master S1 falsch \(S2 und S3 haben gepasst\)/.test(msg), "… bei Version 2 (Salt noch ohne Master S1) genau der falsche genannt: " + msg);
  msg = "";
  try { await T.encryptFile(T.utf8("x"), "x.txt", 2, { ...kr, s1_master: "" }); } catch (e) { msg = e.message; }
  ok(/Master S1 fehlt/.test(msg), "ohne Master S1 keine Datei-Verschlüsselung: " + msg);
}
// (3.9.7) Direktverbindung: Inhalt S1 → S2 → S3 byte-gleich mit Python
import { LinkSession } from "../src/funk/linkkeys.js";
const unhx = h => Uint8Array.from(Buffer.from(h, "hex"));
for (const v of V.link || []) {
  const okm = unhx(v.okm_hex), aad = unhx(v.aad_hex), nonce = unhx(v.nonce_hex), plain = unhx(v.plain_hex);
  const ct = new LinkSession(okm, v.initiator).seal(plain, aad, nonce);
  ok(Buffer.from(ct).toString("hex") === v.ct_hex, `Direktverbindung S1→S2→S3 verschlüsseln (${plain.length} Byte)`);
  ok(Buffer.from(new LinkSession(okm, !v.initiator).open(unhx(v.ct_hex), aad, nonce)).toString("hex") === v.plain_hex, `Direktverbindung entschlüsseln (${plain.length} Byte)`);
}
ok((V.link || []).length === 6, "Prüfwerte für die Direktverbindung vorhanden");
for (const s of V.sync) {
  const blob = S.seal(s.state, s.password, { salt: Uint8Array.from(Buffer.from(s.salt_hex, "hex")), nonce: Uint8Array.from(Buffer.from(s.nonce_hex, "hex")), t: s.t, m: s.m, p: s.p });
  ok(T.fromUtf8(blob).trim() === s.vault, "Sync-Tresor byte-gleich");
  ok(S.sameState(S.unseal(T.utf8(s.vault), s.password), s.state), "Sync-Tresor öffnen");
  for (const [n, id] of Object.entries(s.item_id_examples)) ok(S.itemId(n) === id, "Eintrags-ID " + n);
}
// (3.9.7) Wurzeln: S1, S2 mit Salt je Schlüsselbund (Generation 4) und S2 mit festem Salt (Generation 3, nur lesen)
for (const [n, k] of Object.entries(V.keyrings)) {
  const h = b => Buffer.from(b).toString("hex");
  ok(h(T.kdfRoot("S1", k.s1_master)) === k.root_s1 && h(T.kdfRoot2(k.s2_master, k.s1_master)) === k.root_s2 && h(T.kdfRoot("S2", k.s2_master)) === k.root_s2_gen3, `Wurzeln S1/S2 wie Python (${n})`);
}
for (const g of [3, 4]) ok(V.text.some(v => v.stage === 2 && v.generation === g) && V.text.some(v => v.stage === 3 && v.generation === g), `Prüfwerte für S2 Generation ${g} vorhanden`);
const total = Object.keys(V.keyrings).length * 3 + 3 + V.text.length + V.text.filter(v => v.deterministic).length + V.files.length + 3 + (V.link || []).length * 2 + 1 + V.sync.length * 5;
console.log(fails ? `${fails} FEHLER` : `Testvektoren: alle ${total} Prüfungen bestanden (JS)`); process.exit(fails ? 1 : 0);
