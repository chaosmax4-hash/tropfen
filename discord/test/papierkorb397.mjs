// Papierkorb für Schlüsselbunde (30 Tage) und die letzten 5 Fassungen des Sync-Tresors in Plugin, Web-App und Erweiterung (src/papierkorb.js, sync.js, syncnet.js)
import fs from "fs"; import * as T from "../src/core.js"; import * as P from "../src/papierkorb.js"; import * as TR from "../src/tresor.js"; import { OPS } from "../src/worker.js"; import * as SY from "../src/sync.js"; import { syncOnce } from "../src/syncnet.js";
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
let n = 0, fails = 0; const ok = (x, was) => { n++; if (!x) fails++; console.log((x ? "PASS " : "FAIL ") + was); }, fehler = async f => { try { await f(); return ""; } catch (e) { return e.message; } };
const engine = { call: async (op, ...a) => structuredClone(await OPS[op](...structuredClone(a))) }, TAG = 86400000, PW = "treppe-wolke-geige-salz-mond";
class Ablage { o = {}; laden = async k => this.o[k] === undefined ? null : JSON.parse(this.o[k]); speichern = async (k, v) => { if (this.voll) throw new Error("kein Platz"); this.o[k] = JSON.stringify(v); }; get text() { return Object.values(this.o).join("\n"); } }
const neu = a => { const t = new TR.Tresor({ engine, laden: a.laden, speichern: a.speichern }); t.kdf = { t: 1, m: 8192, p: 1 }; return t; };
const kr = (id, name, s1 = "S1-" + name) => ({ id, name, s1_master: s1, s2_master: "S2-" + name, s3_master: "S3-" + name, s3_zusatzschluessel: "" });
const a = new Ablage(), t = neu(a); await t.start(); const K = new P.Papierkorb(t); let bunde = [kr("k1", "Anna"), kr("k2", "Bert")]; const speichern = async l => { bunde = l; };
const korb = async () => (await K.liste()).map(x => x.kr.name + ":" + x.grund);

// ---- hinein, zurück, endgültig
ok((await K.liste()).length === 0, "am Anfang leer"); await K.hinein([]); ok(a.o.papierkorb === undefined, "nichts hineingelegt: nichts geschrieben");
await K.hinein([{ grund: "geloescht", kr: bunde[1] }]); bunde = bunde.slice(0, 1); let [x] = await K.liste(); ok(x.kr.name === "Bert" && x.noch === 30 && x.grund === "geloescht", "gelöscht: liegt 30 Tage im Papierkorb");
ok(await K.zurueck(x.id, bunde, speichern) === "Bert" && bunde.map(k => k.name + k.id).join() === "Annak1,Bertk2" && (await K.liste()).length === 0, "zurückgeholt mit derselben Kennung – Kanäle finden ihn wieder");
await K.hinein([{ grund: "ersetzt", kr: bunde[0] }]); bunde = [kr("k1", "Anna", "neu"), bunde[1]]; [x] = await K.liste();
ok(await K.zurueck(x.id, bunde, speichern) === "Anna (2)" && bunde.length === 3 && bunde[1].name === "Anna (2)" && bunde[1].s1_master === "S1-Anna" && new Set(bunde.map(k => k.id)).size === 3, "Name inzwischen vergeben: „Anna (2)“ mit eigener Kennung");
await K.hinein([{ grund: "geloescht", kr: bunde[2] }]); [x] = await K.liste(); ok(await K.zurueck(x.id, bunde, () => { throw new Error("darf nicht"); }) === "Bert" && bunde.length === 3 && (await K.liste()).length === 0, "gibt es ihn genauso, wird nur der Eintrag aufgeräumt");
const lang = "x".repeat(60); await K.hinein([{ grund: "geloescht", kr: kr("l", lang) }]); [x] = await K.liste(); const nl = await K.zurueck(x.id, [kr("m", lang, "anders")], speichern); ok(nl.length === 60 && nl.endsWith(" (2)"), "langer Name passt mit „(2)“ in die Grenze");
await K.hinein([{ grund: "geloescht", kr: kr("q", "Quer") }]); [x] = await K.liste(); ok((await fehler(() => K.zurueck(x.id, [], async () => { throw new Error("kein Platz"); }))) === "kein Platz" && (await K.liste()).length === 1, "Speichern scheitert: er bleibt im Papierkorb");
await K.weg(x.id); ok((await K.liste()).length === 0 && !a.text.includes("Quer"), "endgültig löschen: nichts bleibt"); ok(/nicht mehr da/.test(await fehler(() => K.zurueck("gibtsnicht", [], speichern))), "unbekannter Eintrag: klare Meldung");
await Promise.all([K.hinein([{ grund: "geloescht", kr: kr("a", "A") }]), K.hinein([{ grund: "geloescht", kr: kr("b", "B") }]), K.hinein([{ grund: "geloescht", kr: kr("c", "C") }])]); ok((await K.liste()).length === 3, "gleichzeitig hineingelegt: keiner geht verloren");
await K.leeren(); ok((await K.liste()).length === 0, "Papierkorb leeren"); a.voll = true; ok((await fehler(() => K.hinein([{ grund: "geloescht", kr: bunde[0] }]))) === "kein Platz", "kein Platz: Fehler – der Aufrufer löscht dann nichts"); a.voll = false;

// ---- 30 Tage, falsche Uhr, Grenze
const e = (zeit, name = "x") => ({ id: name, zeit, grund: "geloescht", kr: kr(name, name) }), J = Date.now();
ok(P.aufraeumen([e(J - 30 * TAG)], J).length === 1 && P.aufraeumen([e(J - 30 * TAG - 1)], J).length === 0, "nach 30 Tagen verschwindet er von selbst");
ok(P.aufraeumen([e(J + 900 * TAG)], J)[0].zeit === J, "Uhr ging vor: zählt ab jetzt"); ok(P.aufraeumen(Array.from({ length: 250 }, (_, i) => e(J - i, "n" + i)), J).length === 200 && P.aufraeumen([null, 5, { kr: {} }, "x"], J).length === 0 && P.aufraeumen("quatsch", J).length === 0, "höchstens 200, Beschädigtes stört nicht");

// ---- Schutz an, gesperrt, aus
await K.hinein([{ grund: "geloescht", kr: kr("k9", "Cara", "Cara-geheim") }]); ok(a.text.includes("Cara-geheim"), "(ohne Schutz liegt er lesbar da)"); await t.einrichten({ pw: PW });
ok(!a.text.includes("Cara") && (await korb())[0] === "Cara:geloescht", "Schutz an: der Papierkorb wird mit verschlüsselt"); await K.hinein([{ grund: "ersetzt", kr: kr("k8", "Dora") }]); ok(!a.text.includes("Dora") && (await korb()).length === 2, "Neues kommt verschlüsselt hinein");
await t.sperren(); ok(/gesperrt/.test(await fehler(() => K.liste())) && /gesperrt/.test(await fehler(() => K.hinein([{ grund: "geloescht", kr: kr("z", "Z") }]))), "gesperrt: nichts zu lesen, nichts zu schreiben");
const alt = a.o.papierkorb, kr0 = a.o.keyrings; a.o.keyrings = alt; await t.oeffnen(PW); ok(/beschädigt/.test(await fehler(() => t.lesen("keyrings", []))), "ein Papierkorb lässt sich nicht als Schlüsselbunde unterschieben"); if (kr0) a.o.keyrings = kr0; else delete a.o.keyrings;
await t.ausschalten(); ok((await korb()).length === 2 && a.text.includes("Dora"), "Schutz aus: er ist noch da");

// ---- Geräte-Sync: was er löscht oder ersetzt; Fassungen; Änderung mitten im Abgleich
ok(JSON.stringify(P.unterschied([kr("1", "A"), kr("2", "B"), kr("3", "C")], [kr("1", "A"), kr("2", "B", "neu")]).map(x => x.kr.name + x.grund)) === '["Bsync-ersetzt","Csync"]', "nach dem Abgleich: Ersetztes und Gelöschtes erkannt");
let gist = null, lesen = null; const KDF0 = { ...SY.KDF }; Object.assign(SY.KDF, { t: 1, m: 8192 });
const http = async (art, url, _h, body) => { if (art === "GET") { if (lesen) await lesen(); return gist ? { status: 200, headers: { etag: '"1"' }, body: gist } : { status: 404, headers: {}, body: new Uint8Array() }; } gist = body; return { status: 200, headers: { etag: '"1"' }, body: new Uint8Array() }; };
const F = new P.Fassungen(a.laden, a.speichern), cfg = { art: "server", url: "http://x/y" }, gleich = (l, dev) => syncOnce({ http, engine, cfg, keyrings: l, dev, pw: PW, merken: b => F.merken(b) });
let l1 = [kr("k1", "Anna"), kr("k2", "Bert")], r = await gleich(l1, null); ok(r.uploaded && (await F.liste()).length === 0, "erster Abgleich: noch keine ältere Fassung"); let dev = r.dev;
r = await gleich([kr("k1", "Anna", "neu")], dev); dev = r.dev; ok((await F.liste()).length === 1 && !a.o.sync_fassungen.includes("S1-"), "beim Überschreiben bleibt die alte Fassung hier, verschlüsselt");
const [f0] = await F.liste(); let v = await engine.call("sync_fassung", r.keyrings, P.Fassungen.blob(f0), PW); ok(v.fehlt.map(k => k.name).join() === "Bert" && v.anders.map(k => k.name + k.id + k.s1_master).join() === "Annak1S1-Anna" && v.gleich === 0, "Fassung: sagt, was fehlt und was anders ist (Kennung bleibt)");
ok(/Falsches Sync-Passwort/.test(await fehler(() => engine.call("sync_fassung", [], P.Fassungen.blob(f0), "falsch"))), "falsches Passwort: klare Meldung");
r = await gleich([...v.fehlt, ...v.anders], dev); dev = r.dev; const andere = await gleich([], null); ok(andere.keyrings.map(k => k.name + k.s1_master).sort().join() === "AnnaS1-Anna,BertS1-Bert", "zurückgeholt: kommt beim Abgleich auf die anderen Geräte");
for (let i = 0; i < 7; i++) { r = await gleich([kr("k1", "Anna", "runde" + i), kr("k2", "Bert")], dev); dev = r.dev; } const fl = await F.liste(); ok(fl.length === 5 && fl[0].zeit >= fl[4].zeit && new Set(fl.map(x => x.b)).size === 5, "es bleiben genau die letzten 5");
v = await engine.call("sync_fassung", r.keyrings, P.Fassungen.blob(fl[0]), PW); ok(v.anders.length === 1 && v.gleich === 1 && v.anders[0].s1_master === "runde5", "die neueste ist die letzte überschriebene");
const vorher = a.o.sync_fassungen; await gleich(r.keyrings, dev); ok(a.o.sync_fassungen === vorher, "nichts geändert: keine neue Fassung"); a.voll = true; const w = console.warn; console.warn = () => {}; r = await gleich([kr("k1", "Anna", "voll"), kr("k2", "Bert")], dev); console.warn = w; a.voll = false; ok(r.uploaded, "Aufheben scheitert (kein Platz): der Abgleich geht trotzdem");
const riesig = new Uint8Array(1 << 20); await F.merken([riesig]); ok(a.o.sync_fassungen === vorher, "sehr große Tresore hebt der Browser nicht auf (Speichergrenze)"); Object.assign(SY.KDF, KDF0);
console.log(fails ? `\n${fails} FEHLER` : `\nALLE ${n} OK`); process.exit(fails ? 1 : 0);
