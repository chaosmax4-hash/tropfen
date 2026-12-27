// 3.9.7: Groks Prüfbericht – die JavaScript-Seite (Plugin, Web, Browser-Erweiterung). Python: tests/test_grok397.py.
// A6 PNG-Bombe/kaputte Bilder, B2 Kalender vor 1970, B7 einzelne Ersatzzeichen, B8 Bild-Grenze – je wie Python.
// D3 Bilder verstecken: schnell, größte Datei geht wirklich.
// C3 Schlüsselbund: Prüfsumme genau wie Python (auch Kommazahlen), Kalender ohne Datum, halbe Zeichen; Abgleich-Zeiten;
//    Einmal-QR mit verändertem Schlüsselbund wird erst nach Bestätigung übernommen.
import pako from "pako";
import { pngRead, StegoError, MAX_DATEN, embed, extract, cover, capacity } from "../src/stego.js";
import { calDayFrom, nfkc, encodeText, TropfenError, bundleParse, bundleToJson, pyFloat, KAL_OHNE_DATUM, initCore } from "../src/core.js";
import fs from "fs";
import { checkState, localState, zeitNach, itemId, T_MAX } from "../src/sync.js";
import { qrTake } from "../src/qrui.js";
import { execFileSync } from "child_process";
await initCore(fs.readFileSync(new URL("../wasm/tcore.wasm", import.meta.url)));
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const SIG = Uint8Array.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const u32 = n => Uint8Array.from([n >>> 24, (n >>> 16) & 255, (n >>> 8) & 255, n & 255]);
const cat = (...a) => { const o = new Uint8Array(a.reduce((s, x) => s + x.length, 0)); let k = 0; for (const x of a) { o.set(x, k); k += x.length; } return o; };
const chunk = (t, b) => cat(u32(b.length), new TextEncoder().encode(t), b, u32(0));            // CRC wird nicht geprüft
const ihdr = (w, h, ct) => cat(u32(w), u32(h), Uint8Array.from([8, ct, 0, 0, 0]));
const png = (w, h, ct, idat, plte = null, kopf = null) => cat(SIG, chunk("IHDR", kopf || ihdr(w, h, ct)), plte ? chunk("PLTE", plte) : new Uint8Array(0), chunk("IDAT", idat), chunk("IEND", new Uint8Array(0)));
const fehler = f => { try { f(); return null; } catch (e) { return e; } };

const bombe = png(10, 10, 0, pako.deflate(new Uint8Array(300 << 20), { level: 9 }));
const m0 = process.memoryUsage().rss, t0 = Date.now();
const r = pngRead(bombe);
const mehr = (process.memoryUsage().rss - m0) >> 20;
ok(r.w === 10 && r.h === 10 && Date.now() - t0 < 2000 && mehr < 64, `A6: PNG-Bombe (${bombe.length >> 10} KB, ganz entpackt 300 MiB) gelesen: +${mehr} MiB, ${Date.now() - t0} ms`);
const F = {
  "Palette zu klein (Farbe 5 von 2)": png(2, 1, 3, pako.deflate(Uint8Array.from([0, 0, 5])), new Uint8Array(6)),
  "Palette fehlt": png(2, 1, 3, pako.deflate(Uint8Array.from([0, 0, 1]))),
  "Kopf nur 8 Byte": png(2, 1, 0, pako.deflate(Uint8Array.from([0, 0, 0])), null, cat(u32(2), u32(1))),
  "Bilddaten kaputt": png(2, 1, 0, Uint8Array.from([0x78, 0x9c, 0xff, 0xff, 0xff])),
  "zu wenig Bilddaten": png(4, 4, 0, pako.deflate(Uint8Array.from([0, 1]))),
  "Breite 0": png(0, 5, 0, pako.deflate(new Uint8Array(5))),
  "abgeschnitten": png(4, 4, 0, pako.deflate(new Uint8Array(20))).slice(0, 40),
};
for (const [was, d] of Object.entries(F)) { const e = fehler(() => pngRead(d)); ok(e instanceof StegoError, `A6: ${was} -> klare Meldung (${e && e.message})`); }
const gut = pngRead(png(3, 2, 2, pako.deflate(Uint8Array.from([0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 0, 9, 10, 11, 12, 13, 14, 15, 16, 17]))));
ok(gut.w === 3 && gut.h === 2 && Array.from(gut.px.slice(0, 8)).join() === "0,1,2,255,3,4,5,255", "A6: gültiges PNG wird weiter richtig gelesen");
// B2 (C-04): Kalender-Tag – gleiche Zahlen wie Python (auch vor 1970 und für die Jahre 1–99)
const tag = d => calDayFrom({ aktiv: true, datum: d });
ok(tag("31.12.1969") === 719162 && tag("01.01.1900") === 693596 && tag("01.01.1970") === 719163 && tag("22.12.2026") === 739972
   && tag("0050-01-01") === 17898 && tag("1969-12-31 23:59") === 719162, "B2: Kalender-Tage wie Python (vor 1970, Jahr 50)");
// B7 (C-12): einzelne Ersatzzeichen -> dieselbe Meldung wie Python
const MELDUNG = "Master/Schlüssel: ungültiges Zeichen an Stelle 3 (ein einzelnes Ersatzzeichen U+D800, z. B. aus einer kaputten Zwischenablage) – bitte neu tippen oder neu einfügen.";
let e7 = fehler(() => nfkc("ab\ud800"));
ok(e7 instanceof TropfenError && e7.message === MELDUNG && Buffer.from(nfkc("Grüße 😀")).toString() === "Grüße 😀", "B7: Master mit Ersatzzeichen -> gleiche Meldung wie Python");
e7 = null; try { await encodeText("Hallo \udc00 Welt", { s1_master: "m1" }, 1); } catch (e) { e7 = e; }
ok(e7 && /^Eingabe: ungültiges Zeichen an Stelle 7 \(ein einzelnes Ersatzzeichen U\+DC00/.test(e7.message), "B7: Text mit Ersatzzeichen -> klare Meldung (" + (e7 && e7.message.slice(0, 50)) + ")");
// B8 (C-14): Grenze eines Bildes wie Python
const e8 = fehler(() => embed({ w: 1, h: 1, px: new Uint8Array(4) }, new Uint8Array(MAX_DATEN + 1)));
ok(MAX_DATEN === 14999988 && e8 instanceof StegoError && /Zu groß zum Verstecken/.test(e8.message), "B8: mehr als ein Bild fasst -> sofort klare Meldung");
// C3 (C-30): Schlüsselbund – Prüfsumme wie Python (Python schreibt 750.0, JSON.parse macht 750 daraus)
const REPO = new URL("../..", import.meta.url).pathname;
const py = code => JSON.parse(execFileSync("python3", ["-c", code], { env: { ...process.env, PYTHONPATH: REPO }, maxBuffer: 1 << 26 }).toString());
const faelle = py(`
import json
from tropfen.data.bundle import bundle_make, bundle_to_json, bundle_from_json_text, _bundle_checksum
def b(**extra):
    d = bundle_make("S1 äöü 😀", "S2", "S3", "hex:" + "ab" * 64, cal_active=True, cal_date="24.12.2026",
                    audio={"sr": 48000, "bps": 50, "f0": 750.0, "f1": 2500.0, "verfahren": "bfsk"})
    d.update(extra); return d
roh = [b(), b(name="Ölf 😀 ß"), b(zusatz={"ä": [1, 2.5, -0.0, 1e100, 1e-07, 12345678901234567890, True, None], "😀": {"z": "\\n\\t\\u0001"}}),
       b(audio={"sr": 44100, "bps": 100, "f0": 1000.5, "f1": 3000.25, "verfahren": "bfsk"})]
out = []
for d in roh:
    t = bundle_to_json(d); out.append(t)
    o = json.loads(t); o["s2_master"] = "S2x"; out.append(json.dumps(o, ensure_ascii=False, indent=2))       # Prüfsumme alt
    o = json.loads(t); o["audio"]["f0"] = 751.0; out.append(json.dumps(o, ensure_ascii=False))            # nur Zahl geändert
res = []
for t in out:
    try: res.append([t, (bundle_from_json_text(t)[1] or "")])
    except ValueError as e: res.append([t, "FEHLER " + str(e)])
print(json.dumps(res, ensure_ascii=False))`);
let gleich = 0;
for (const [t, warnPy] of faelle) {
  let warnJs; try { warnJs = bundleParse(t, "x").warn || ""; } catch (e) { warnJs = "FEHLER " + e.message; }
  if (warnPy.includes("Prüfsumme") === warnJs.includes("Prüfsumme") && warnPy.startsWith("FEHLER") === warnJs.startsWith("FEHLER")) gleich++;
  else console.log("  Python:", warnPy, "| JS:", warnJs, "|", t.slice(0, 80));
}
ok(gleich === faelle.length && faelle.filter(f => f[1].includes("Prüfsumme")).length === 8,
   `C3: Prüfsumme in JS genau wie in Python (${gleich}/${faelle.length} Fälle, mit 750.0, -0.0, 1e100, großen Ganzzahlen, Emoji)`);
ok([750, 0.1, 1e16, 1e-5, -0, 2 ** 70].map(pyFloat).join(" ") === "750.0 0.1 1e+16 1e-05 -0.0 1.1805916207174113e+21", "C3: Kommazahlen wie Pythons repr()");
const kal = JSON.parse(bundleToJson({ s1_master: "a", s2_master: "b", s3_master: "c", kalender: { aktiv: false, datum: "" } }));
kal.kalender = { aktiv: true, datum: "  " };
const ek = fehler(() => bundleParse(JSON.stringify(kal), "x"));
ok(ek && ek.message === KAL_OHNE_DATUM, "C3: Kalender an, aber ohne Datum -> abgelehnt (wie Python)");
const halb = JSON.stringify(kal).replace('"a"', '"a\\ud800"'), ganz = JSON.stringify({ ...kal, kalender: null }).replace('"a"', '"a\\ud83d\\ude00"');
const eh = fehler(() => bundleParse(halb, "x"));
ok(eh && /U\+D800/.test(eh.message) && /beschädigt/.test(eh.message) && !fehler(() => bundleParse(ganz, "x")),
   "C3: halbes Zeichen -> klare Meldung (vorher still „�“ = andere Schlüssel als Python); ganzes Emoji bleibt erlaubt");
// Abgleich-Zeiten wie Python
const st = t => checkState({ items: { x: { k: "bund", name: "X", t, dev: "d", del: true } } }).items;
ok(!st(T_MAX + 1).x && !st(-1).x && !st(true).x && st(T_MAX).x, "C3: Abgleich: Zeit nur als ganze Zahl von 1970 bis 9999");
const pyZeit = py(`
from tropfen.data.sync import _zeit_nach
import json; print(json.dumps([_zeit_nach(n, k) for n, k in [(5, None), (5, {"t": 9}), (50, {"t": 9}), (5, {"t": 253402300799999})]]))`);
ok(JSON.stringify([zeitNach(5, null), zeitNach(5, { t: 9 }), zeitNach(50, { t: 9 }), zeitNach(5, { t: T_MAX })]) === JSON.stringify(pyZeit),
   `C3: „zuletzt gesehen + 1“ genau wie Python (${pyZeit})`);
const kr = { name: "Xaver", s1_master: "X1", s2_master: "X2-a", s3_master: "X3" }, ZUKUNFT = 4102444800000;
const ls = localState([kr], { dev: "aa", known: { [itemId("Xaver")]: { t: ZUKUNFT, dev: "bb", h: "anders", name: "Xaver" } } }, 1790000000000);
ok(ls.items[itemId("Xaver")].t === ZUKUNFT + 1, "C3: eigene Änderung nach einer Fassung aus dem Jahr 2100 gewinnt (Zeit 2100 + 1 ms)");
// Einmal-QR mit verändertem Schlüsselbund
const used = [], gespeichert = []; let dazu = 0;
const r3 = await qrTake({ engine: { call: async fn => fn === "qrPeek" ? { needsCode: false } : { id: "qr1", k: { name: "V", warn: "Prüfsumme des Schlüsselbunds passt nicht" } } },
  used, saveUsed: async l => gespeichert.push([...l]), addKeyring: async () => { dazu++; } }, "tropfen-qr", null);
ok(r3.warn && r3.k && dazu === 0 && !used.length && !gespeichert.length, "C3: Einmal-QR mit verändertem Schlüsselbund: erst fragen – bei „Nein“ gilt der QR weiter");
await r3.nehmen(); ok(dazu === 1 && used.includes("qr1") && gespeichert.length === 1, "C3: … nach dem „Ja“ vermerkt und übernommen");
// D3 (C-25): verstecken/auslesen schnell, größte Datei geht wirklich (vorher Bild über 40 Mio. Punkte = „kein Versteck“)
{
  const zufall = n => { const d = new Uint8Array(n); for (let i = 0; i < n; i++) d[i] = (i * 2654435761 >>> 13) & 255; return d; };
  let d = zufall(300 << 10), t = performance.now(); let p = embed(cover(d.length), d); const t1 = performance.now() - t; t = performance.now();
  let x = extract(p); const gleich = x && x.length === d.length && x.every((v, i) => v === d[i]);
  ok(gleich && t1 < 3000, `D3: 300 KiB verstecken ${(t1 / 1000).toFixed(2)} s (vorher 14,5 s), auslesen ${((performance.now() - t) / 1000).toFixed(2)} s`);
  d = zufall(12000000); p = embed(cover(d.length), d); x = extract(p);
  ok(x && x.length === d.length && x[11999999] === d[11999999], "D3: 12 MB ohne eigenes Bild: wieder vollständig ausgelesen (vorher verloren)");
  const k = cover(MAX_DATEN); ok(k.w * k.h <= 40000000 && capacity(k.w, k.h) >= MAX_DATEN, `D3: größte Datei passt in ${k.w}×${k.h}`);
}
console.log(fails ? `${fails} FEHLER` : "ALLE OK"); process.exit(fails ? 1 : 0);
