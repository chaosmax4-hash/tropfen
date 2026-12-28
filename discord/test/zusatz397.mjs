// Zusatz-Schichten über S3 im Browser und in Discord: dieselben Vektoren wie tests/test_zusatz397.py (Python, numpy, C), dann hin und zurück
import fs from "fs"; import * as T from "../src/core.js"; import { pruefeDatei } from "../src/filecheck.js"; import { OPS } from "../src/worker.js";
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
let n = 0, fails = 0; const ok = (x, was) => { n++; if (!x) fails++; console.log((x ? "PASS " : "FAIL ") + was); };
const V = JSON.parse(fs.readFileSync(new URL("../../tests/vectors/zusatz.json", import.meta.url), "utf8"));
ok(V.auflegen.length === 4 && V.auflegen.every(v => T.hex(T.zusatzAuflegen(T.unhex(v.mat), BigInt(v.zaehler), T.unhex(v.daten))) === v.aus), "Schlüsselströme von Kalyna, Kuznyechik, SM4 und ARIA wie in Python, auch über 2^64 hinweg");
ok(T.hex(T.zusatzMaterial(T.unhex(V.material.haupt))) === V.material.aus, "Schlüssel der vier Chiffren wie in Python");
const N = V.nachricht, KR = { s1_master: N.s1, s2_master: N.s2, s3_master: N.s3, s3_zusatzschluessel: "" };
let r = await T.decodeText(N.code, KR); ok(r.plain === N.klar && r.stage === 3 && r.zusatz === 1, "Nachricht aus der App mit Zusatz-Schichten: " + r.plain);
const f = await T.decryptFile(T.unhex(V.datei.trpf), KR); ok(f.name === V.datei.name && T.hex(f.data) === V.datei.inhalt && f.version === 5 && f.zusatz === 1, "Datei aus der App (Version 5): " + f.name);
const c = await T.encodeText("Hallo aus JS – äöü", KR, 3, 1), c0 = await T.encodeText("Hallo aus JS – äöü", KR, 3);
r = await T.decodeText(c, KR); ok(r.plain === "Hallo aus JS – äöü" && r.zusatz === 1 && c.length === c0.length && (await T.decodeText(c0, KR)).zusatz === 0, "hin und zurück; mit und ohne gleich lang");
ok((await T.decodeText(await T.encodeText("x", KR, 2, 1), KR)).zusatz === 0, "nur S1 + S2: ohne Zusatz-Schichten");
let m = ""; try { await T.decodeText(c.slice(0, -40) + (c.at(-40) === "q" ? "w" : "q") + c.slice(-39), KR); } catch (e) { m = e.message; } ok(/Prüfsumme/.test(m), "verändert: abgelehnt");
const daten = crypto.getRandomValues(new Uint8Array(60000)), gross = T.cat(...Array(20).fill(daten));
for (const schutz of [0, 1]) {
  const t = await T.encryptFile(gross, "groß.bin", KR, { zusatz: 1, schutz }), z = await T.decryptFile(t, KR);
  ok(T.eq(z.data, gross) && z.zusatz === 1 && z.schutz === schutz, `Datei über zwei Blöcke, Fehlerschutz ${schutz}`);
}
const t = await T.encryptFile(daten, "a.bin", KR, { zusatz: 1 }), p = await pruefeDatei(t, [{ ...KR, id: "a", name: "Ich" }]); ok(T.peekFile(t).version === 5 && T.peekFile(t).zusatz === 1 && p.zustand === "ok" && p.bund === "Ich", "Datei-Prüfung liest Version 5");
ok(T.peekFile(await T.encryptFile(daten, "a.bin", KR)).version === 3, "ohne Zusatz-Schichten bleibt es Version 3");
const mit = (i, w) => { const b = t.slice(); b[i] = w; return b; }, sagt = async b => { try { await T.decryptFile(b, KR); return ""; } catch (e) { return e.message; } };
ok(/nicht kennt/.test(await sagt(mit(7, 3))) && /beschädigt/.test(await sagt(mit(7, 0))) && await sagt(mit(t.length - 60, t[t.length - 60] ^ 1)) !== "", "unbekannte Schichten und Verändertes: klare Meldung");
// zweiter Satz: fünf weitere Chiffren (zusatz2.h), zusammen neun
const V2 = JSON.parse(fs.readFileSync(new URL("../../tests/vectors/zusatz2.json", import.meta.url), "utf8")), KR2 = { s1_master: V2.nachricht.s1, s2_master: V2.nachricht.s2, s3_master: V2.nachricht.s3, s3_zusatzschluessel: "" };
ok(V2.auflegen.length === 6 && V2.auflegen.every(v => T.hex(T.zusatzAuflegen(T.zusatzMaterial(T.unhex(v.haupt), 2), BigInt(v.zaehler), T.unhex(v.daten))) === v.aus), "neun Schlüsselströme (dazu Camellia, SEED, LEA, Serpent, Twofish) wie in Python");
r = await T.decodeText(V2.nachricht.code, KR2); ok(r.plain === V2.nachricht.klar && r.zusatz === 2, "Nachricht aus der App mit neun Schichten: " + r.plain);
const f2 = await T.decryptFile(T.unhex(V2.datei.trpf), KR2); ok(f2.name === V2.datei.name && T.hex(f2.data) === V2.datei.inhalt && f2.zusatz === 2, "Datei aus der App mit neun Schichten: " + f2.name);
const c2 = await T.encodeText("neun", KR2, 3, 2), t2 = await T.encryptFile(gross, "g.bin", KR2, { zusatz: 2 }); ok((await T.decodeText(c2, KR2)).zusatz === 2 && c2.length === (await T.encodeText("neun", KR2, 3)).length && T.peekFile(t2).zusatz === 2 && T.eq((await T.decryptFile(t2, KR2)).data, gross), "hin und zurück, Text und Datei");
const um = await T.umschluesseln(t2, KR2, KR, 0); ok(T.peekFile(um.data).zusatz === 2 && [true, false, 2, "1", undefined, 9].map(T.zusatzSatz).join() === "1,0,2,1,0,2", "umschlüsseln behält sie; alte Einstellung an/aus zählt weiter");
const teile = await OPS.encodeParts("x".repeat(900), KR, 3, 2000, 1); ok(teile.length > 1 && (await T.decodeText(teile[0].code, KR)).zusatz === 1, "Discord: auch geteilte Nachrichten tragen sie");
console.log(fails ? `\n${fails} FEHLER` : `\nALLE ${n} OK`); process.exit(fails ? 1 : 0);
