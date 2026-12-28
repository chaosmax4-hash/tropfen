// 3.9.7: Unterschriften (src/signatur.js, signaturen.js) und Schlüsselbund aufteilen (src/aufteilen.js) – gegen die Vektoren der App und die App selbst
import fs from "fs"; import os from "os"; import path from "path"; import { execFileSync } from "child_process";
import * as T from "../src/core.js"; import * as S from "../src/signatur.js"; import * as A from "../src/aufteilen.js"; import * as Y from "../src/sync.js"; import { OPS } from "../src/worker.js"; import { Signaturen, saubere } from "../src/signaturen.js"; import { Tresor } from "../src/tresor.js";
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
let n = 0, fails = 0; const ok = (c, was) => { n++; console.log((c ? "PASS " : "FAIL ") + was); if (!c) fails++; }, fehler = async f => { try { await f(); return ""; } catch (e) { return e.message; } };
const ROOT = new URL("../..", import.meta.url).pathname, V = JSON.parse(fs.readFileSync(ROOT + "tests/vectors/signatur.json", "utf8")), u = T.unhex, b64 = b => Buffer.from(b).toString("base64"), G = u(V.geheim), G64 = b64(G), D = fs.mkdtempSync(path.join(os.tmpdir(), "sigjs-"));
const py = (code, ...arg) => execFileSync("python3", ["-c", "import sys, json; sys.path.insert(0, " + JSON.stringify(ROOT) + ")\n" + code, ...arg], { maxBuffer: 1 << 28 }).toString().trim();

ok(V.rfc8032.every(([g, pk, m, sig]) => T.hex(T.edPk(u(g))) === pk && T.hex(T.edSign(u(m), u(g))) === sig && T.edVerify(u(m), u(pk), u(sig)) && !T.edVerify(u(m + "00"), u(pk), u(sig))), "Ed25519: die Beispiele aus RFC 8032");
const L = (1n << 252n) + 27742317777372353535851937790883648493n, le = (x, k = 32) => Uint8Array.from({ length: k }, (_, i) => Number(x >> BigInt(8 * i) & 255n)), zahl = b => b.reduceRight((a, x) => a * 256n + BigInt(x), 0n);
{ const [g, pk, m, sig] = V.rfc8032[1].map(u), hoch = new Uint8Array(sig); hoch.set(le(zahl(sig.subarray(32)) + L), 32); const klein = le(1n), p = 2n ** 255n - 19n;
  ok(!T.edVerify(m, pk, hoch) && !T.edVerify(m, klein, T.cat(klein, new Uint8Array(32))) && !T.edVerify(m, le(p + 1n), T.cat(klein, new Uint8Array(32))) && !T.edVerify(m, pk.slice(1), sig), "S über der Gruppenordnung, ausgeartete und falsch geschriebene Punkte: abgelehnt (wie libsodium)"); void g; }
const r1 = u(V.root1), r2 = u(V.root2), g3 = u(V.s3_geheim), inh = u(V.inhalt);
ok(S.oeffentlich(G64) === V.pk && S.kennung(V.pk) === V.kennung && T.hex(S.bindung(r2)) === V.bindung2 && T.hex(S.bindung(r2, g3)) === V.bindung3 && T.hex(S.unterschreiben(G64, S.DATEI, u(V.bindung3), inh, V.zeit)) === V.block
  && T.hex(S.inNachricht(G, V.c1, r1, u(V.bindung2), V.zeit)) === V.in_nachricht, "Vektoren der App: Kennung, Bindung, Unterschrift");
const e = S.ausNachricht(u(V.in_nachricht), V.c1, r1, u(V.bindung2)); ok(e.ok && e.pk === V.pk && e.zeit === V.zeit && e.kennung === V.kennung && !S.ausNachricht(u(V.in_nachricht), V.c1, r1, u(V.bindung3)).ok && !S.pruefen(u(V.block), S.NACHRICHT, u(V.bindung3), inh).ok, "prüfen: Zeit, Kennung; andere Stufe oder Art gilt nicht");
const KR = V.bund; for (const m of V.nachrichten) { const r = await T.decodeText(m.code, KR); ok(r.plain === m.text && r.unterschrift.ok && r.unterschrift.pk === V.pk && r.zusatz === m.zusatz, `Nachricht der App (S${m.stufe}${m.zusatz ? " mit Zusatz-Schichten" : ""}): lesbar, Unterschrift stimmt`); }
for (const [name, m] of Object.entries(V.dateien)) { const b = Uint8Array.from(Buffer.from(m.trpf, "base64")), r = await T.decryptFile(b, KR), c = await OPS.fileCheck(b, [{ ...KR, name: "Anna", id: "k" }]); ok(T.hex(T.sha256(r.data)) === m.sha256 && r.name === name && r.unterschrift.ok && c.zustand === "ok" && c.unterschrift.ok && c.unterschrift.pk === V.pk, `Datei der App: ${name}`); }

// von JavaScript zur App
const codes = [await T.encodeText("Hallo aus JS ✓", KR, 2, 0, G64), await T.encodeText("S3 aus JS", KR, 3, 0, G64), await T.encodeText("mit Schichten", KR, 3, 1, G64)], ohne = await T.encodeText("ohne", KR, 2);
const gross = new Uint8Array(2_500_000).map((_, i) => (i * 7919) >> 8), dat = [["leer.bin", new Uint8Array(0), {}], ["text.txt", T.utf8("Zeile\n".repeat(400000)), {}], ["gross.bin", gross, { zusatz: 1 }], ["schutz.bin", gross.subarray(0, 70000), { schutz: 1 }]];
for (const [name, d, o] of dat) fs.writeFileSync(path.join(D, name + ".trpf"), await T.encryptFile(d, name, KR, { ...o, unterschrift: G64 }));
const erg = JSON.parse(py(`
import os
from tropfen.app import jobs
from tropfen.core import filecrypt as F, filecheck as C, signatur as S
from tropfen.core.keys import parse_extra
kr, codes, D = json.loads(sys.argv[1]), json.loads(sys.argv[2]), sys.argv[3]; x = parse_extra(kr["s3_zusatzschluessel"])
P = dict(in_fmt="auto", master1=kr["s1_master"], master2=kr["s2_master"], master3=kr["s3_master"], extra3=x, cal_active=False, cal_ts=None, inv=False, rev=False)
aus = [[(r := jobs.decode_auto(dict(P, raw=c)))["plain"], r["unterschrift"]] for c in codes]; dat = {}
for n in sorted(os.listdir(D)):
    p = os.path.join(D, n); c = C.pruefen(p, [("A", P["master1"], P["master2"], P["master3"], x)]); i = F.decrypt_file(p, None, P["master2"], P["master3"], x, dst=p + ".x", master1=P["master1"])
    dat[i["name"]] = [__import__("hashlib").sha256(open(p + ".x", "rb").read()).hexdigest(), i["unterschrift"], c["zustand"], c["unterschrift"]]
print(json.dumps([aus, dat]))`, JSON.stringify(KR), JSON.stringify([...codes, ohne]), D));
ok(erg[0].slice(0, 3).every(([t, s], i) => t === ["Hallo aus JS ✓", "S3 aus JS", "mit Schichten"][i] && s.ok && s.pk === V.pk) && erg[0][3][1] === null, "Nachrichten aus JavaScript: die App liest sie und prüft die Unterschrift");
ok(dat.every(([name, d]) => { const x = erg[1][name]; return x && x[0] === T.hex(T.sha256(d)) && x[1].ok && x[1].pk === V.pk && x[2] === "ok" && x[3].ok; }), "Dateien aus JavaScript (leer, gepackt, viele Blöcke mit Zusatz-Schichten, Fehlerschutz): dasselbe");

// Dateien: prüfen, retten, umschlüsseln, fälschen
const N = { s1_master: "n1", s2_master: "n2", s3_master: "n3", s3_zusatzschluessel: "" }, t = Uint8Array.from(fs.readFileSync(path.join(D, "gross.bin.trpf"))), G2 = b64(new Uint8Array(32).fill(9));
const kaputt = t.slice(); kaputt[kaputt.length - 60] ^= 1; const c = await OPS.fileCheck(kaputt, [{ ...KR, name: "A" }]), r = await OPS.fileRescue(kaputt, KR); ok(c.zustand === "beschaedigt" && c.unterschrift === null && T.eq(r.data, gross) && /beschädigt/.test(await fehler(() => T.decryptFile(kaputt, KR))), "Unterschrift beschädigt: nichts entschlüsselt, „Retten“ holt den ganzen Inhalt");
const um = await OPS.umschluesseln(t, N, [KR], 0, G64), um2 = await OPS.umschluesseln(t, N, [KR], 0, G2), um3 = await OPS.umschluesseln(t, N, [KR], 0, null), z = async x => (await T.decryptFile(x, N)).unterschrift;
ok(um.weg === null && (await z(um.data)).ok && um2.weg === V.pk && await z(um2.data) === null && um3.weg === V.pk, "neuer Schlüsselbund: die eigene wird neu gesetzt, eine fremde fällt weg");
{ const klar = T.utf8("Ja, ich will."), echt = await T.encryptFile(klar, "a.txt", KR, { unterschrift: G64, mtime: 0, compress: false }), k = T.dateiKopf(echt), K = await T.dateiSchluessel(k, KR); let pos = k.hl, i = 0, letzter;
  for (;;) { const l = k.dv.getUint32(pos); if (!l) break; letzter = await T.dateiBlock(K, k, i++, k.dv.getUint32(pos + 4 + l) === 0, echt.subarray(pos + 4, pos + 4 + l)); pos += 4 + l; }
  ok(S.istSiegel(letzter) && !T.siegelPruefen(await T.dateiSchluessel(T.dateiKopf(await T.encryptFile(klar, "a.txt", N, { unterschrift: G64, mtime: 0 })), N), letzter, new Uint8Array(1), new T.Sha512().update(klar)).ok, "Unterschrift aus einer Datei in eine andere gehängt: falsch"); }
const teile = await OPS.encodeParts("Wort ".repeat(900), KR, 2, 4000, 0, G64); ok(teile.length > 1 && teile.every(p => p.code.length <= 4000) && teile.map(p => p.plain).join("") === "Wort ".repeat(900) && (await T.decodeText(teile[1].code, KR)).unterschrift.ok, "lange Nachricht in mehreren Teilen: jeder unterschrieben und kurz genug");

// aufteilen
const text = JSON.stringify({ name: "Anna", s1_master: "Ä€漢😀 ".repeat(40) }), P = A.aufteilen(text, 3, 5).map(x => A.lesen(x)[0]); let gut = 0;
for (let a = 0; a < 5; a++) for (let b = 0; b < 5; b++) for (let d = 0; d < 5; d++) if (a !== b && b !== d && a !== d) gut += A.zusammensetzen([P[a], P[b], P[d]]) === text;
ok(gut === 60 && A.zusammensetzen(V.aufteilen.teile.slice(1, 4).flatMap(A.lesen)) === V.aufteilen.text, "3 von 5: jede Auswahl und Reihenfolge, auch Teile der App");
ok(/noch 2 Teile/.test(await fehler(() => A.zusammensetzen(P.slice(0, 1)))) && /noch ein Teil/.test(await fehler(() => A.zusammensetzen([P[0], P[1], P[1]]))) && /verschiedenen/.test(await fehler(() => A.zusammensetzen([P[0], P[1], ...A.lesen(V.aufteilen.teile[0])])))
  && /kein Teil/.test(await fehler(() => A.zusammensetzen(A.lesen("Hallo")))) && /falsch/.test(await fehler(() => A.zusammensetzen([P[0], P[1], { ...P[2], werte: new Uint8Array(P[2].werte.length) }]))) && A.zusammensetzen([P[0], P[1], { ...P[2], werte: new Uint8Array(P[2].werte.length) }, P[3]]) === text, "zu wenige, verschiedene, falsche Teile: klare Meldung");
const kr = { id: "k1", name: "Anna Müller", ...KR, kalender: { aktiv: true, datum: "2026-12-24" } }, bt = OPS.bundTeilen(kr, 2, 3), fillS = (s, ...a) => s.replace(/\{(\d)\}/g, (_, i) => a[i]), datei = bt.teile.map((x, i) => A.alsText({ T: s => s, fill: fillS }, x, i + 1, 3, 2, bt.kennung));
const st = OPS.teileStand(datei[0] + datei[2]), zur = OPS.bundAusTeilen(datei[2] + "\n" + datei[0]); ok(/^\ufeffTROPFEN – TEIL 1 VON 3 {2}\([0-9A-F]{4}-[0-9A-F]{4}\)\r\n/.test(datei[0]) && st.stand.length === 1 && st.stand[0].da.join() === "1,3" && zur.name === "Anna Müller" && zur.s3_master === KR.s3_master && zur.s3_zusatzschluessel === KR.s3_zusatzschluessel && zur.kalender.datum === "2026-12-24" && !zur.warn, "Schlüsselbund als Textdateien, wieder zusammengesetzt mit Name und Kalender");
datei.forEach((x, i) => fs.writeFileSync(path.join(D, `t${i}.txt`), x)); ok(py(`
from tropfen.core import aufteilen as A
from tropfen.data.bundle import bundle_from_json_text
t = A.zusammensetzen([x for p in sys.argv[1:] for x in A.lesen(open(p, "rb").read().decode("utf-8-sig"))]); d, w = bundle_from_json_text(t)
print(json.loads(t)["name"], d["s2_master"], d["calendar"], w)`, path.join(D, "t1.txt"), path.join(D, "t2.txt")) === "Anna Müller Kätzchen 2 (True, '2026-12-24') None", "die App setzt Teile aus JavaScript zusammen");

// Ablage, Schutz, Sync
const mem = {}, engine = { call: async (op, ...a) => structuredClone(await OPS[op](...structuredClone(a))) }, tr = new Tresor({ engine, laden: async k => mem[k], speichern: async (k, v) => { mem[k] = v; } }); tr.kdf = { t: 1, m: 8192, p: 1 }; await tr.start(); let gemeldet = 0;
const s = new Signaturen({ tresor: tr, engine, geaendert: () => gemeldet++ }), TX = { T: Object.assign(x => x, { lang: "de" }), fill: fillS }; await s.laden(); ok(s.geheim === null && s.pk === null, "am Anfang: keine Unterschrift");
await s.anlegen(); await s.merken(V.pk, " Anna  M ", false); const satz = (x, k) => s[k || "satz"]({ pk: V.pk, kennung: V.kennung, zeit: V.zeit, ok: true, ...x }, TX);
ok(s.pk && s.kennungen[s.pk] === S.kennung(s.pk) && gemeldet === 2 && satz()[1] === "warn" && satz()[0].includes("Anna M") && satz()[0].includes(V.kennung) && (await s.merken(V.pk, "Anna M", true), satz()[1] === "ok") && satz({ pk: s.pk })[0].startsWith("Von dir") && satz({ ok: false })[1] === "err" && satz({ pk: "a".repeat(64) })[1] === "warn"
  && satz({}, "kurz").join() === "unterschrieben von Anna M,ok" && satz({ ok: false }, "kurz")[1] === "err", "merken, vergleichen; Sätze für bekannt, eigene, unbekannt, falsch");
ok(/eigene/.test(await fehler(() => s.merken(s.pk, "ich"))) && /schon/.test(await fehler(() => s.merken("b".repeat(64), "ANNA M"))) && /Namen/.test(await fehler(() => s.merken("b".repeat(64), " "))), "eigene, doppelter und leerer Name: abgelehnt");
await tr.einrichten({ pw: "treppe-wolke-geige-salz-mond" }); ok(typeof mem.unterschriften.trpk === "string" && !JSON.stringify(mem).includes(s.geheim), "Schutz an: die Unterschrift liegt verschlüsselt da"); await tr.sperren(); await s.laden(); ok(s.geheim === null && s.fuerSync === null && Object.keys(s.d.bekannt).length === 0, "gesperrt: nichts lesbar, und der Sync hält es nicht für gelöscht");
await tr.oeffnen("treppe-wolke-geige-salz-mond"); await s.laden(); ok(s.geheim !== null && s.d.bekannt[V.pk].verglichen, "entsperrt: wieder da");
const devA = Y.newDevice(), devB = Y.newDevice(), PW = "treppe-wolke-geige-salz-mond"; Y.KDF.t = 1; Y.KDF.m = 8192; const bunde = [{ id: "k1", name: "Bert", ...KR, kalender: null }];
let x1 = OPS.sync_run(bunde, devA, [], PW, s.d), x2 = OPS.sync_run([], devB, [x1.upload], PW, saubere(null)); ok(x1.stats.eintraege === 1 && Y.canon(x2.sig) === Y.canon(s.d) && x2.keyrings.length === 1 && x2.upload === null, "Geräte-Sync: Unterschriften kommen auf dem zweiten Gerät an");
const pfad = path.join(D, "cfg", "schluesselbuende"); fs.mkdirSync(path.join(D, "cfg")); fs.mkdirSync(path.join(D, "ort")); fs.writeFileSync(path.join(D, "ort", "tropfen-sync.trps"), x1.upload);
const app = JSON.parse(py(`
from tropfen.data import sync as Y, signaturen as U
from tropfen.core import signatur as S
Y.KDF_T, Y.KDF_M = 1, 8192; f, ort = sys.argv[1], Y.FolderTarget(sys.argv[2]); r = Y.sync_once(ort, "${PW}", f); d = U.laden(f); vorher = dict(d["bekannt"]); ich = S.oeffentlich(d["ich"]["geheim"]).hex()
U.merken("${V.pk}", "Anna aus der App", True, f); U.merken("c" * 64, "Neu", folder=f); Y.sync_once(ort, "${PW}", f); print(json.dumps([r["hochgeladen"], vorher, ich]))`, pfad, path.join(D, "ort")));
ok(app[0] === false && app[1][V.pk].name === "Anna M" && app[2] === s.pk, "die App liest sie aus demselben Tresor, ohne etwas zu ändern");
x2 = OPS.sync_run(x2.keyrings, x2.dev, [Uint8Array.from(fs.readFileSync(path.join(D, "ort", "tropfen-sync.trps")))], PW, x2.sig); ok(x2.sig.bekannt[V.pk].name === "Anna aus der App" && x2.sig.bekannt["c".repeat(64)].name === "Neu" && x2.sig.bekannt["c".repeat(64)].verglichen === false && x2.upload === null, "Änderungen der App kommen hier an");
const weg = structuredClone(x2.sig); delete weg.bekannt[V.pk]; weg.ich = null; x1 = OPS.sync_run(x2.keyrings, x2.dev, [x1.upload], PW, weg); const x3 = OPS.sync_run(x1.keyrings, x1.dev, [x1.upload], PW, null);
ok(x1.sig.ich === null && !x1.sig.bekannt[V.pk] && x3.sig === null && x3.upload === null, "gelöscht wandert mit; ein Gerät, das sie nicht lesen kann, ändert nichts daran");
fs.rmSync(D, { recursive: true }); console.log(fails ? `\n${fails} FEHLER` : `\nALLE ${n} OK`); process.exit(fails ? 1 : 0);
