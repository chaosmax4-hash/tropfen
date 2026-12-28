// Fehlerschutz für Dateien: JavaScript und Python machen dieselben Bytes, beide reparieren dieselben Schäden, Dateien gehen in beide Richtungen.
import { execFileSync } from "child_process"; import { createHash } from "crypto"; import fs from "fs"; import os from "os"; import path from "path";
import * as T from "../src/core.js"; import * as F from "../src/fehlerschutz.js"; import { pruefeDatei, repariereDatei, retteDatei } from "../src/filecheck.js";
const D = path.dirname(new URL(import.meta.url).pathname), R = path.join(D, "..", ".."), TMP = fs.mkdtempSync(path.join(os.tmpdir(), "fs397-"));
await T.initCore(fs.readFileSync(path.join(D, "..", "wasm", "tcore.wasm")));
let fails = 0; const ok = (c, t) => { console.log((c ? "PASS " : "FAIL ") + t); if (!c) fails++; };
const sha = b => createHash("sha256").update(b).digest("hex"), gleich = (a, b) => a.length === b.length && Buffer.compare(Buffer.from(a), Buffer.from(b)) === 0;
const wuerfel = n => { const b = new Uint8Array(n); let x = 397; for (let i = 0; i < n; i++) { x = (Math.imul(x, 1103515245) + 12345) >>> 0; b[i] = x >>> 16; } return b; };
const py = (code, ...args) => execFileSync("python3", ["-c", `import sys, os; sys.path.insert(0, ${JSON.stringify(R)})
try:
    import nacl.bindings
except ImportError: sys.path.insert(1, os.path.join(${JSON.stringify(R)}, "tests", "stubs_nacl"))
import io, hashlib
from tropfen.core import fehlerschutz as F, filecrypt as C
` + code, ...args], { maxBuffer: 1 << 28 }).toString().trim();
const kaputt = (b, ...stellen) => { b = b.slice(); for (const [a, n] of stellen) for (let i = a; i < Math.min(b.length, a + n); i++) b[i] ^= 0x5A; return b; };

const groessen = [0, 1, 300, 122760, 122761, 500000, 7856641], quelle = path.join(TMP, "q"); fs.writeFileSync(quelle, wuerfel(groessen.at(-1)));
const soll = JSON.parse(py(`import json
d = open(sys.argv[1], "rb").read(); aus = {}
for n in ${JSON.stringify(groessen)}:
    for s in (F.STUFEN if n < 600000 else (1,)):
        o = io.BytesIO(); w = F.Schreiber(o, s); w.write(d[:n]); w.fertig(); aus[f"{n}/{s}"] = hashlib.sha256(o.getvalue()).hexdigest()
print(json.dumps(aus))`, quelle)), alles = wuerfel(groessen.at(-1));
const falsch = []; for (const k of Object.keys(soll)) { const [n, s] = k.split("/").map(Number), b = F.schuetzen(alles.subarray(0, n), s); if (sha(b) !== soll[k] || b.length !== F.groesseMit(n, s) || !gleich((await F.abnehmen(b)).inhalt, alles.subarray(0, n))) falsch.push(k); }
ok(!falsch.length && Object.keys(soll).length === 31, `31 Fälle (0 Byte bis 7,8 MB, alle Stufen): dieselben Bytes wie Python ${falsch}`);
const vek = JSON.parse(fs.readFileSync(path.join(R, "tests", "vectors", "fehlerschutz.json"), "utf8")).cases;
ok(vek.length === 40 && vek.every(v => sha(F.schuetzen(new Uint8Array(createHash("shake256", { outputLength: Math.max(1, v.length) }).update("Tropfen/Fehlerschutz/Vektor").digest()).subarray(0, v.length), v.rate)) === v.sha256), "40 feste Prüfwerte (tests/vectors/fehlerschutz.json)");
const h = F.schuetzen(alles, 1), x = await F.abnehmen(kaputt(h, [0, 40], [300000, 1200000])); ok(gleich(x.inhalt, alles) && x.repariert > 290 && !x.offen, `Loch von 1,2 MB und kaputter Anfang: repariert (${x.repariert} Teile)`);
const zuviel = await F.abnehmen(kaputt(h, [300000, 4000000])); ok(zuviel.offen > 0 && zuviel.inhalt.length === alles.length, "zu viel kaputt: ehrlich gezählt, Länge bleibt");
ok(gleich((await F.abnehmen(F.schuetzen(alles.subarray(0, 200000), 1).subarray(0, 220000))).inhalt, alles.subarray(0, 200000)), "abgebrochener Download: wieder ganz");

const KR = { id: "k", name: "Anna", s1_master: "Fs-M1", s2_master: "Fs-M2", s3_master: "Fs-M3", s3_zusatzschluessel: "" }, inhalt = alles.subarray(0, 3000000);
const js = await T.encryptFile(inhalt, "Foto ä.jpg", KR, { schutz: 1 }), datei = path.join(TMP, "js.trpf"); fs.writeFileSync(datei, kaputt(js, [10, 20], [200000, 400000]));
ok(js[4] === 4 && js[5] === 1 && T.peekFile(js).stage === 3, "Datei aus dem Browser: Version 4, Stufe 5/6");
ok(py(`r = C.decrypt_file(sys.argv[1], sys.argv[2], "Fs-M2", "Fs-M3", None, master1="Fs-M1"); print(hashlib.sha256(open(r["path"], "rb").read()).hexdigest(), r["repariert"] > 0)`, datei, TMP) === sha(inhalt) + " True", "Python öffnet die beschädigte Datei aus dem Browser");
const vonPy = path.join(TMP, "py.trpf"); fs.writeFileSync(quelle, inhalt); py(`C.encrypt_file(sys.argv[1], sys.argv[2], "Fs-M1", "Fs-M2", "Fs-M3", None, schutz=4)`, quelle, vonPy);
const p = new Uint8Array(fs.readFileSync(vonPy)), pk = kaputt(p, [0, 30], [100000, 2000000]), r = await T.decryptFile(pk, KR);
ok(gleich(r.data, inhalt) && r.repariert > 0 && r.schutz === 4, `der Browser öffnet die beschädigte Datei aus Python (${r.repariert} Teile repariert)`);
let c = await pruefeDatei(pk, [KR]); ok(c.zustand === "reparierbar" && c.bund === "Anna" && c.repariert > 0 && !c.offen, "Prüfen: reparierbar");
c = await pruefeDatei(pk, [{ ...KR, s1_master: "falsch" }]); ok(c.zustand === "schluessel" && c.repariert > 0, "Prüfen ohne passenden Schlüssel zählt die Schäden trotzdem");
ok(gleich((await repariereDatei(pk)).data, p), "Reparieren ohne Schlüssel: Byte für Byte wieder die ursprüngliche Datei");
const hin = kaputt(js, [1500000, 1200000]); let m = ""; try { await repariereDatei(hin); } catch (e) { m = e.message; }
const g = await retteDatei(hin, KR); c = await pruefeDatei(hin, [KR]);
ok(/mehr kaputt/.test(m) && ["beschaedigt", "abgeschnitten"].includes(c.zustand) && g.data.length === inhalt.length && g.verloren > 0 && g.heil > 0, "zu viel kaputt: klare Meldung, „Retten“ holt den Rest");
const ohne = await T.encryptFile(inhalt, "x.bin", KR); m = ""; try { await repariereDatei(ohne); } catch (e) { m = e.message; }
ok(ohne[4] === 3 && (await T.decryptFile(ohne, KR)).schutz === 0 && /keinen Fehlerschutz/.test(m), "ohne Fehlerschutz: alles wie bisher");
let t = Date.now(); F.schuetzen(alles, 1); const t1 = Date.now() - t; console.log(`     Tempo 5/6: ${(alles.length / 1000 / t1).toFixed(0)} MB/s`);
fs.rmSync(TMP, { recursive: true, force: true }); console.log(fails ? `${fails} FEHLER` : "ALLE OK"); process.exit(fails ? 1 : 0);
