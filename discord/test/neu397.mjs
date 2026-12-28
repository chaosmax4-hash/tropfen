// (3.9.7) Dateien prüfen und retten, Geräte koppeln, Sicherheits-Übersicht, Würfeln: Browser-Seite = App (py_397.py)
import fs from "fs"; import { execFileSync } from "child_process";
import * as T from "../src/core.js"; import { pruefeDatei, retteDatei } from "../src/filecheck.js"; import * as K from "../src/koppeln.js";
import * as QB from "../src/qrbund.js"; import { punkte, fazit, system } from "../src/sicherheit.js"; import { genSecret, neueSchluessel } from "../src/wuerfeln.js";
await T.initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const py = jobs => JSON.parse(execFileSync("python3", [new URL("./py_397.py", import.meta.url).pathname], { input: JSON.stringify(jobs), maxBuffer: 1 << 28 }).toString());
const b64 = b => Buffer.from(b).toString("base64"), un = s => new Uint8Array(Buffer.from(s, "base64")), gleich = (a, b) => Buffer.compare(Buffer.from(a), Buffer.from(b)) === 0;
const ANNA = { id: "k1", name: "Anna", s1_master: "Anna-S1 ÄÖÜ", s2_master: "Kätzchen 2", s3_master: "drei×Drei", s3_zusatzschluessel: "Wolke 7" }, BEN = { id: "k2", name: "Ben", s1_master: "B1", s2_master: "B2", s3_master: "B3", s3_zusatzschluessel: "" };

// ---- Dateien prüfen und retten: dieselben Befunde und dieselben geretteten Bytes wie die App
let s = 7; const zufall = n => { const o = new Uint8Array(n); for (let i = 0; i < n; i++) { s = (Math.imul(s, 1103515245) + 12345) >>> 0; o[i] = s >>> 16; } return o; };
const ROH = zufall(41000), TEXT = new TextEncoder().encode("Tropfen prüft jeden Block einzeln. ".repeat(1500)), arten = [["roh.bin", ROH, false], ["text.txt", TEXT, true]], jobs = [], faelle = [];
for (const [name, data, packen] of arten) for (const stufe of [2, 3]) jobs.push({ op: "zu", name, data: b64(data), kr: ANNA, stufe, packen, chunk: 4096 });
const dateien = py(jobs).map(un), lagen = b => { const dv = new DataView(b.buffer, b.byteOffset), l = []; let p = b[5] === 3 ? 116 : 60; for (;;) { const n = dv.getUint32(p); if (!n) return [...l, [p, 0]]; l.push([p, n]); p += 4 + n; } };
dateien.forEach((b, i) => {
  const L = lagen(b), art = `${arten[i >> 1][0]} S${2 + i % 2}`, mit = (n, f) => { const c = f(new Uint8Array(b)); faelle.push([art + ": " + n, c, i]); };
  mit("heil", c => c);
  mit("ein Bit in Block 3", c => { c[L[3][0] + 40] ^= 1; return c; });
  mit("Länge von Block 2 kaputt", c => { c[L[2][0] + 2] ^= 5; return c; });
  mit("Name und Größe kaputt", c => { c[L[0][0] + 20] ^= 8; return c; });
  mit("abgeschnitten", c => c.slice(0, L[Math.min(5, L.length - 2)][0] + 30));
  mit("300 Byte fehlen mittendrin", c => T.cat(c.subarray(0, L[4][0] + 50), c.subarray(L[4][0] + 350)));
  mit("300 Byte fehlen, davor zwei Nullen", c => { c[L[5][0] - 1] = c[L[5][0] - 2] = 0; return T.cat(c.subarray(0, L[4][0] + 50), c.subarray(L[4][0] + 350)); });      // der Anfang von Block 5 darf nicht übersehen werden
  mit("Kopf kaputt", c => { c[40] ^= 1; return c; });
  mit("fremde Daten am Ende", c => T.cat(c, zufall(500)));
  mit("vorletzter Block kaputt", c => { c[L[L.length - 3][0] + 30] ^= 1; return c; });
  if (i % 2) { mit("nur die Gesamt-Prüfsumme kaputt", c => { c[c.length - 5] ^= 1; return c; }); mit("die Gesamt-Prüfsumme fehlt", c => c.slice(0, -32)); }
});
faelle.push(["keine Tropfen-Datei", TEXT, -1]);
const app = py(faelle.map(([, d]) => ({ op: "pruefen", data: b64(d), bunde: [BEN, ANNA] })));
for (let k = 0; k < faelle.length; k++) {
  const [name, d, i] = faelle[k], a = app[k], j = await pruefeDatei(d, [BEN, ANNA]);
  const gl = ["zustand", "bund", "name", "groesse", "stufe", "ordner", "verloren", "grund"].filter(f => JSON.stringify(j[f]) !== JSON.stringify(a[f]));
  let rett = true, r = null;
  if (a.gerettet) { try { r = (await retteDatei(d, ANNA)).data; rett = gleich(r, un(a.gerettet)); } catch (e) { rett = e.message === a.gerettet; } }
  ok(!gl.length && rett, `${name} → ${j.zustand}` + (gl.length ? ` – anders als die App: ${gl.map(f => `${f} ${JSON.stringify(j[f])} statt ${JSON.stringify(a[f])}`).join(", ")}` : "") + (a.gerettet ? rett ? ", gerettet wie in der App" : ", Gerettetes anders" : ""));
}
ok((await pruefeDatei(dateien[0], [BEN])).zustand === "schluessel", "kein passender Schlüsselbund: sagt das ehrlich");
ok((await retteDatei(faelle.find(f => f[0].startsWith("roh.bin S3: ein Bit"))[1], ANNA)).name === "roh (gerettet).bin", "gerettete Datei heißt „… (gerettet)“");

// ---- Geräte koppeln: beide Richtungen, gleiche Prüfungen
const cfg = { art: "server", url: " http://192.168.1.10:8765/anna ", token: "tok", gist_id: "alt", repo: "", dev: "geheim" }, pw = "treppe-wolke-geige-salz-mond", code = "ABCD-EF23-GH45";
const pk = K.paket(cfg, pw, true), soll = { ziele: { art: "server", url: "http://192.168.1.10:8765/anna", token: "tok" }, pw, auto: true };
ok(JSON.stringify(pk) === JSON.stringify({ format: "tropfen-koppeln", v: 1, ...soll }), "Paket: nur Ablageort, Token, Passwort – keine Geräte-Kennung, keine alten Felder");
const [vonApp, inApp] = py([{ op: "koppeln_zu", ziele: { art: "gist", token: "ghp_x", gist_id: "abc" }, pw, auto: false, code }, { op: "koppeln_auf", text: QB.make(pk, 15, code).text, code }]);
ok(JSON.stringify(inApp) === JSON.stringify(soll), "QR aus dem Browser → App");
const auf = QB.open(vonApp, code); ok(K.istPaket(auf.bund) && JSON.stringify(K.lesen(auf.bund)) === JSON.stringify({ ziele: { art: "gist", token: "ghp_x", gist_id: "abc" }, pw, auto: false }), "QR aus der App → Browser");
ok(JSON.stringify(py([{ op: "koppeln_auf", text: QB.make(K.paket({ art: "ordner", ordner: "C:\\Meine Cloud" }, pw), 15, code).text, code }])[0]) === JSON.stringify({ ziele: { art: "ordner" }, pw, auto: true }), "Ordner einer Cloud: Der eigene Pfad bleibt hier, die App nimmt das Paket an");
const wirft = f => { try { f(); return ""; } catch (e) { return e.message; } };
ok(/Code falsch/.test(wirft(() => QB.open(vonApp, "ABCD-EF23-GH46"))), "falscher Code: nichts verraten");
ok([() => K.paket({ art: "gist", token: "t", gist_id: "" }, pw), () => K.paket({ art: "server", url: "x" }, ""), () => K.paket({ art: "datei" }, pw), () => K.paket({ art: "constructor" }, pw), () => K.paket({}, pw),
  () => K.lesen({ format: K.FORMAT, v: 2 }), () => K.lesen({ ...pk, ziele: { art: "toString" } }), () => K.lesen({ ...pk, pw: "" }), () => K.lesen({ ...pk, ziele: { art: "server", url: 5 } }), () => K.lesen({ ...pk, ziele: { art: "repo", token: "t" } })].every(wirft),
  "unvollständige und verfälschte Pakete werden abgelehnt");

// ---- Sicherheits-Übersicht: Wort für Wort wie in der App
// (Die Festplatte kann nur die App ansehen: Der Browser sagt stattdessen, wo es steht)
const ohneP = l => { const p = l.filter(x => x.titel === "Festplatte dieses Geräts"); if (p.length !== 1 || p[0].stufe !== "info" || p[0].tat) throw new Error("Zeile zur Festplatte fehlt"); return l.filter(x => !p.includes(x)); };
ok([["Win32", "", 0, "win"], ["MacIntel", "", 0, "mac"], ["MacIntel", "", 5, "ios"], ["Linux x86_64", "X11", 0, "linux"], ["Linux armv8l", "Mozilla/5.0 (Linux; Android 15)", 5, "android"], ["iPhone", "", 5, "ios"], ["", "", 0, ""]].every(([platform, userAgent, maxTouchPoints, s]) => system({ platform, userAgent, maxTouchPoints }) === s), "Festplatte: Hinweis passend zum System");
const gew = { ...neueSchluessel() }, lagenS = [[{ ...T.DEFAULT_KEYS }, 3, 0, "auto"], [{ ...T.DEFAULT_KEYS, s2_master: "Kv7!mQ2$xR9pLw4Z" }, 2, 1, "aus"], [{ s1_master: "hallo", s2_master: "qwertz123", s3_master: "abc", s3_zusatzschluessel: "" }, 1, 2, "hinweis"], [gew, 3, 0, "auto"],
  [{ ...gew, s1_master: "xqzvkwjpfgbnrtd" }, 3, 0, "auto"]];                  // genau 70,5 Bit: Die App rundet halbe auf die gerade Zahl (70), nicht immer auf
const soll2 = py(lagenS.map(([kr, stufe, anzahl, updates]) => ({ op: "sicherheit", kr, stufe, anzahl, updates })));
lagenS.forEach(([kr, stage, anzahl, updates], i) => {
  const l = ohneP(punkte({ kr, stage, anzahl, tresor: { zustand: "aus", fehler: "" }, sync: {}, updates })), hier = [...l.map(x => [x.stufe, x.titel, x.text, x.tat]), fazit(l)], anders = hier.map((x, k) => [x, soll2[i][k]]).filter(([a, b]) => JSON.stringify(a) !== JSON.stringify(b));
  ok(!anders.length, `Übersicht ${i + 1} (${hier[hier.length - 1][1]}) wie in der App` + (anders.length ? " – anders: " + JSON.stringify(anders[0]) : ""));
});
// Derselbe Schlüssel an zwei Stellen: in sich gleich, zwei gleiche Schlüsselbunde, ein gemeinsamer Master, alles verschieden
const zwilling = [gew.s1_master, gew.s2_master, gew.s3_master, "zz"], B1 = ["eins-A", "zwei-A", "drei-A", ""], lagenG = [
  [{ ...gew, s2_master: gew.s1_master }, []], [{ ...gew, s2_master: gew.s1_master, s3_master: gew.s1_master }, [B1]], [gew, [B1, B1]], [gew, [B1, ["eins-B", "zwei-A", "drei-B", ""], ["eins-A", "zwei-C", "drei-C", "x"]]],
  [gew, [B1, [...B1.slice(0, 3), "anders"]]], [gew, [B1, zwilling]], [{ ...gew, s1_master: "ﬁsch-Ⅳ", s3_master: "fisch-IV" }, []]];
const solltG = py(lagenG.map(([kr, bunde]) => ({ op: "sicherheit", kr, stufe: 3, anzahl: bunde.length, bunde, updates: "auto" }))), sieht = [];
lagenG.forEach(([kr, b], i) => {
  const bunde = b.map((x, j) => ({ name: "P" + j, s1_master: x[0], s2_master: x[1], s3_master: x[2], s3_zusatzschluessel: x[3] }));
  const l = ohneP(punkte({ kr, stage: 3, anzahl: b.length, bunde, tresor: { zustand: "aus", fehler: "" }, sync: {}, updates: "auto" })), hier = [...l.map(x => [x.stufe, x.titel, x.text, x.tat]), fazit(l)];
  sieht.push((l.find(x => x.titel === "Gleiche Schlüssel") || {}).text || ""); ok(JSON.stringify(hier) === JSON.stringify(solltG[i]), `Gleiche Schlüssel ${i + 1} wie in der App: ${sieht[i].slice(0, 70) || "keine"}`);
});
ok(/^Master S1 und Master S2 sind gleich/.test(sieht[0]) && /^Master S1, S2 und S3 sind/.test(sieht[1]) && /derselbe Schlüsselbund/.test(sieht[2]) && /denselben Master S2.*Dazu 1 weitere/.test(sieht[3]) && /denselben Master S1/.test(sieht[4]) && !sieht[5]
  && /^Master S1 und Master S3 sind gleich/.test(sieht[6]), "gleiche Schlüssel: jeder Fall wird erkannt, Verschiedenes nicht (auch gleich nach der Unicode-Regel)");
// (Grok B-2) nie mehr versprechen, als geprüft ist
const upd = u => punkte({ kr: gew, stage: 3, anzahl: 0, tresor: { zustand: "aus", fehler: "" }, sync: {}, updates: "auto", ...u }), pkt = (l, t) => l.find(p => p.titel === t);
ok(pkt(upd({ bausteine: false }), "Verschlüsselungs-Bausteine").stufe === "err" && pkt(upd({}), "Verschlüsselungs-Bausteine").stufe === "ok", "startet der Rechenkern nicht, behauptet die Übersicht nicht, alles sei da");
// ---- Würfeln
const viele = Array.from({ length: 400 }, () => genSecret(9)), zaehl = {}; for (const c of viele.join("").replace(/-/g, "")) zaehl[c] = (zaehl[c] || 0) + 1;
const n = Object.values(zaehl); ok(viele.every(x => /^([A-Za-z2-9]{5}-){8}[A-Za-z2-9]{5}$/.test(x) && !/[IOl01]/.test(x)) && n.length === 57 && Math.min(...n) > 220 && Math.max(...n) < 430, `Würfeln: 57 Zeichen ohne verwechselbare, alle gleich oft (${Math.min(...n)}–${Math.max(...n)} von 316)`);
console.log(fails ? `\n${fails} FEHLER` : "\nALLE OK"); process.exit(fails ? 1 : 0);
