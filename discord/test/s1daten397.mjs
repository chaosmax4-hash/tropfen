// (3.9.7) S1 für Daten: JavaScript = Python (tests/vectors/s1daten.json), hin und zurück, gleiche Länge,
// Datei (.trpf Version 3) und Direktverbindung benutzen das echte S1.
import fs from "fs";
import * as T from "../src/core.js";
import { LinkSession } from "../src/funk/linkkeys.js";
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
let fails = 0;
const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const hx = h => Uint8Array.from((h.match(/../g) || []), x => parseInt(x, 16));
const hex = b => Array.from(b, x => x.toString(16).padStart(2, "0")).join("");
const V = JSON.parse(fs.readFileSync(new URL("../../tests/vectors/s1daten.json", import.meta.url), "utf8"));
let gleich = true;
for (const f of V.faelle) {
  const X = new T.S1Daten(hx(f.root), hx(f.kontext));
  const c = X.verschluesseln(hx(f.klar), hx(f.abschnitt));
  if (hex(c) !== f.geheim || hex(X.entschluesseln(c, hx(f.abschnitt))) !== f.klar) { gleich = false; console.log("  Länge", f.klar.length / 2); }
}
ok(gleich, `S1 für Daten: JavaScript = Python bei allen ${V.faelle.length} Prüfwerten (0 … 4096 Byte), hin und zurück`);
const X = new T.S1Daten(new Uint8Array(32).fill(7), T.utf8("probe"));
const d = new Uint8Array(4096);
const c = X.verschluesseln(d, Uint8Array.of(1));
ok(c.length === 4096 && new Set(c).size > 8 && hex(X.entschluesseln(c, Uint8Array.of(1))) === hex(d), "gleiche Länge, Nullen werden gemischt, zurück wie hin");
// Datei: Version 3 mit echtem S1
const kr = { s1_master: "Test-S1-ÄÖ-12345", s2_master: "Test-S2-xyz-67890", s3_master: "Test-S3-abc", s3_zusatzschluessel: "" };
const daten = T.utf8("Hallo Datei – ".repeat(5000));
const trpf = await T.encryptFile(daten, "probe.txt", kr, { compress: false, alt: 2 });
const pk = T.peekFile(trpf);
const zurueck = await T.decryptFile(trpf, kr);
ok(pk.version === 3 && pk.s1 && hex(zurueck.data) === hex(daten), "alte .trpf der Stufe 2 (Version 3, echtes S1 → S2): JS liest sie");
let falschS1 = "";
try { await T.decryptFile(trpf, { ...kr, s1_master: "falsch" }); } catch (e) { falschS1 = e.message; }
ok(/Prüfung fehlgeschlagen – Master S1 oder Master S2 falsch/.test(falschS1), "falscher Master S1 wird erkannt (der S2-Schlüssel hängt auch an ihm)");
// Direktverbindung: S1 → S2 → S3 mit echtem S1
const okm = new Uint8Array(192).map((_, i) => i * 3 & 255);
const A = new LinkSession(okm, true), B = new LinkSession(okm, false), nonce = new Uint8Array(24).fill(9);
const klar = T.utf8("Funk-Block mit echtem S1");
const ct = A.seal(klar, T.utf8("aad"), nonce);
const innen = T.xcDec(T.aesCtrSync(A.s3Tx, T.sha256(T.cat(T.utf8("Tropfen3.9.7/Direktverbindung"), T.utf8("/S3|"), nonce)).slice(0, 16), ct), T.utf8("aad"), nonce, A.encTx);
ok(hex(B.open(ct, T.utf8("aad"), nonce)) === hex(klar) && hex(innen) === hex(A.s1dTx.verschluesseln(klar, nonce)) && hex(innen) !== hex(klar),
   "Direktverbindung: unter S3 und S2 liegt das echte S1 (nicht der Klartext), Gegenseite liest es");
console.log(fails ? `\n${fails} FEHLER` : "\nALLE OK");
process.exit(fails ? 1 : 0);
