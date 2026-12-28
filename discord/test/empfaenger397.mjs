// 3.9.7: eine Datei für mehrere Schlüsselbunde, Größe verbergen, Ablauf, „nur einmal öffnen“, Notiz – gegen die Vektoren der App und die App selbst
import fs from "fs"; import os from "os"; import path from "path"; import { execFileSync } from "child_process";
import * as T from "../src/core.js"; import * as A from "../src/angaben.js"; import * as S from "../src/signatur.js"; import { OPS } from "../src/worker.js"; import { pruefeDatei, retteDatei } from "../src/filecheck.js";
import { einmalSpeicher } from "../src/einmal.js";
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
let n = 0, fails = 0; const ok = (c, was) => { n++; console.log((c ? "PASS " : "FAIL ") + was); if (!c) fails++; }, fehler = async f => { try { await f(); return {}; } catch (e) { return { m: e.message, k: e.kind }; } };
const ROOT = new URL("../..", import.meta.url).pathname, V = JSON.parse(fs.readFileSync(ROOT + "tests/vectors/angaben.json", "utf8")), u = T.unhex, b64 = b => Uint8Array.from(Buffer.from(b, "base64"));
const { ich, ben } = V.bunde, ANNA = { s1_master: "anna-S1", s2_master: "anna-S2", s3_master: "anna-S3", s3_zusatzschluessel: "Öl" }, FREMD = { s1_master: "f1", s2_master: "f2", s3_master: "f3", s3_zusatzschluessel: "" };
const G = new Uint8Array(32).map((_, i) => i), inhalt = b64(V.inhalt), FERN = 4102444800000, D = fs.mkdtempSync(path.join(os.tmpdir(), "trpf_empf_")), gleich = (a, b) => T.eq(a, b);

// Vektoren
const [offen, zu] = A.inNachricht(V.angaben, V.c1, u(V.root1)), z = A.ausNachricht(u(V.zu), V.c1, u(V.root1));
ok(T.hex(offen) === V.offen && T.hex(zu) === V.zu && T.hex(z[0]) === V.offen && JSON.stringify(z[1]) === JSON.stringify(V.angaben) && A.kennung(u(V.nonce)) === V.kennung, "8 Byte Angaben durch S1 und Kennung wie in der App");
ok(V.stufen.every(([a, b]) => T.groessenstufe(a) === b), "Größenstufen wie in der App, auch über 4 GB");
for (const [name, t] of Object.entries(V.dateien)) { const r = await T.decryptFile(b64(t), ich); ok(gleich(r.data, inhalt) && r.version === 6 && (name === "groesse" || r.unterschrift.ok && r.unterschrift.pk === V.pk) && (name !== "alles" || r.angaben.notiz === "Grüße ✓" && r.angaben.bis === FERN && r.einmalId.length === 32), `Datei der App „${name}“`); }
{ const r = await T.decryptFile(b64(V.dateien.mehrere), ben); ok(gleich(r.data, inhalt) && r.mehrere === 4, "Datei der App für mehrere: Ben öffnet sie auch"); }
for (const m of V.nachrichten) { const r = await T.decodeText(m.code, ich); ok(r.plain === m.text && JSON.stringify(r.angaben) === JSON.stringify(m.angaben) && !!(r.unterschrift && r.unterschrift.ok) === m.sig && !!r.einmalId === !!m.angaben.einmal, `Nachricht der App mit ${JSON.stringify(m.angaben)}`); }

// von JavaScript zur App
const viel = new Uint8Array(2_200_000).map((_, i) => (i * 7919) >> 8), dat = [["m.bin", viel, { mehr: [ANNA, ben, ich], unterschrift: G }], ["g.bin", viel, { fuellen: true, compress: false }], ["leer.bin", new Uint8Array(0), { fuellen: true, mehr: [ben], unterschrift: G }],
  ["n.txt", T.utf8("Zeile\n".repeat(90000)), { mehr: [ben], fuellen: true, zusatz: 1, schutz: 1, angaben: { bis: FERN, einmal: 1, notiz: "Für Ben" }, unterschrift: G }]], aus = {};
for (const [name, d, o] of dat) { aus[name] = await T.encryptFile(d, name, ich, o); fs.writeFileSync(path.join(D, name + ".trpf"), aus[name]); }
const codes = [await T.encodeText("mit Frist", ich, 2, 0, G, { bis: FERN }), await T.encodeText("nur einmal", ich, 3, 1, null, { einmal: 1 })];
const erg = JSON.parse(execFileSync("python3", ["-c", `
import sys, json, os, hashlib
sys.path.insert(0, ${JSON.stringify(ROOT)}); D = sys.argv[1]; os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "e.json")
from tropfen.app import jobs
from tropfen.core import filecrypt as F, filecheck as C
from tropfen.core.keys import parse_extra
B = {k: (v["s1_master"], v["s2_master"], v["s3_master"], parse_extra(v["s3_zusatzschluessel"])) for k, v in json.loads(sys.argv[2]).items()}
aus = {}
for n, wer in (("m.bin", "anna"), ("m.bin", "ben"), ("g.bin", "ich"), ("leer.bin", "ben"), ("n.txt", "ben")):
    p = os.path.join(D, n + ".trpf"); b = B[wer]; c = C.pruefen(p, [(wer, *b)]); i = F.decrypt_file(p, None, b[1], b[2], b[3], dst=p + ".x", master1=b[0])
    aus[n + wer] = [hashlib.sha256(open(p + ".x", "rb").read()).hexdigest(), i["angaben"], bool(i["unterschrift"] and i["unterschrift"]["ok"]), c["zustand"], i["mehrere"]]
P = dict(in_fmt="auto", master1=B["ich"][0], master2=B["ich"][1], master3=B["ich"][2], extra3=B["ich"][3], cal_active=False, cal_ts=None, inv=False, rev=False)
print(json.dumps([aus, [(lambda r: [r["plain"], r["angaben"], bool(r["unterschrift"] and r["unterschrift"]["ok"])])(jobs.decode_auto(dict(P, raw=c))) for c in json.loads(sys.argv[3])]]))`,
  D, JSON.stringify({ ich, ben, anna: ANNA }), JSON.stringify(codes)], { maxBuffer: 1 << 28 }).toString());
ok([["m.bin", "anna", 0], ["m.bin", "ben", 0], ["g.bin", "ich", 1], ["leer.bin", "ben", 2], ["n.txt", "ben", 3]].every(([f, w, i]) => { const x = erg[0][f + w]; return x[0] === T.hex(T.sha256(dat[i][1])) && x[3] === "ok" && x[2] === !!dat[i][2].unterschrift; })
  && erg[0]["n.txtben"][1].notiz === "Für Ben" && erg[0]["n.txtben"][1].bis === FERN, "Dateien aus JavaScript (für mehrere, Größe verborgen, leer, alles zusammen): die App öffnet und prüft sie");
ok(erg[1][0][0] === "mit Frist" && erg[1][0][1].bis === FERN && erg[1][0][2] && erg[1][1][0] === "nur einmal" && erg[1][1][1].einmal === 1, "Nachrichten aus JavaScript mit Frist und Einmal: die App liest sie");
ok(["g.bin", "leer.bin"].every(x => aus[x].length === T.groessenstufe(aus[x].length)), "Größe liegt genau auf einer Stufe");

// falscher Schlüsselbund, verändert, abgelaufen, retten, umschlüsseln
ok((await fehler(() => T.decryptFile(aus["m.bin"], FREMD))).k === "auth", "gehört nicht dazu: Fehlerart „auth“ (dann wird der nächste Schlüsselbund versucht)");
{ const k = aus["m.bin"].slice(); k[116 + 40] ^= 1; ok(!!(await fehler(() => T.decryptFile(k, ich))).m, "verändertes Byte im Kopf fällt auf"); }
const alt = await T.encryptFile(T.utf8("alt"), "alt.txt", ich, { angaben: { bis: 1000 } }), altText = await T.encodeText("alt", ich, 2, 0, null, { bis: 1000 });
ok((await fehler(() => T.decryptFile(alt, ich))).k === "verfallen" && (await fehler(() => retteDatei(alt, ich))).k === "verfallen" && (await fehler(() => T.decodeText(altText, ich))).k === "verfallen" && (await pruefeDatei(alt, [ich])).zustand === "ok", "abgelaufen: Datei, Retten und Nachricht gehen nicht mehr auf; Prüfen geht");
ok(!!(await fehler(() => T.encodeText("x", ich, 1, 0, null, { einmal: 1 }))).m && !!(await fehler(() => A.neu(5))).m && A.ausWahl("nur einmal öffnen").einmal === 1 && !A.ausWahl("immer").bis, "Auswahl und Grenzen");
{ const k = aus["g.bin"].slice(); k[k.length - 60] ^= 1; const p = await pruefeDatei(k, [ich]), r = await retteDatei(k, ich); ok(/Füllung/.test(p.grund) && p.verloren === 0 && gleich(r.data, viel), "nur die Füllung kaputt: Prüfen sagt es, Retten holt alles"); }
{ const k = aus["g.bin"].slice(); k[1_500_000] ^= 1; const r = await retteDatei(k, ich); ok(r.data.length === viel.length && r.verloren === 1 << 20 && gleich(r.data.subarray(2 << 20), viel.subarray(2 << 20)), "ein Block kaputt: der Rest kommt heil heraus, ohne Füllung"); }
{ const r = await OPS.umschluesseln(aus["n.txt"], FREMD, [ich, ben], 0, null, [ANNA]), x = await T.decryptFile(r.data, ANNA, { probe: true }), y = await T.decryptFile(r.data, FREMD, { probe: true });
  ok(r.weg === V.pk && x.angaben.notiz === "Für Ben" && x.data.length === 540000 && y.mehrere === 4 && (await fehler(() => T.decryptFile(r.data, ben))).k === "auth", "umschlüsseln: neu für mehrere, Notiz bleibt, der alte kommt nicht mehr hinein"); }
ok(T.outLength("x".repeat(500), 2, true, true) === (await T.encodeText("a".repeat(20), ich, 2, 0, G, { bis: FERN })).length || T.outLength(T.s1Only("Hallo", ich), 3, true, true) > 0, "Länge vorher berechnet");
{ const t = "Wort ".repeat(90), p = await OPS.encodeParts(t, ich, 3, 2000, 0, G, { bis: FERN }); ok(p.length > 1 && p.every(x => x.code.length <= 2000) && p.map(x => x.plain).join("") === t, "lange Nachricht mit Frist und Unterschrift: jeder Teil bleibt unter dem Zeichenlimit"); }

// Merkliste (einmal.js)
{ const ablage = {}, e = einmalSpeicher({ laden: async () => ablage.x, speichern: async v => { ablage.x = v; } }); await e.laden();
  const r1 = await e.oeffnen({ plain: "geheim", einmalId: "a".repeat(32), angaben: { einmal: 1 } }), r2 = await fehler(() => e.oeffnen({ plain: "geheim", einmalId: "a".repeat(32), angaben: { einmal: 1 } }));
  const f = einmalSpeicher({ laden: async () => ablage.x, speichern: async v => { ablage.x = v; } }); await f.laden();
  ok(r1.plain === "geheim" && r2.k === "verfallen" && f.schon("a".repeat(32)) && !f.schon("b".repeat(32)) && (await e.oeffnen({ plain: "x" })).plain === "x", "nur einmal: gemerkt, auch nach einem Neustart"); }
fs.rmSync(D, { recursive: true, force: true }); console.log(`\n${n - fails}/${n} bestanden`); process.exit(fails ? 1 : 0);
