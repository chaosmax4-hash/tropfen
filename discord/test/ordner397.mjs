// (3.9.7) Ordner in Browser und Discord: tar lesen wie Python, ZIP, das jeder öffnen kann, gerettete Ordner, freie Namen
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { tarBuild } from "../src/core.js";
import { crc32 } from "../src/crc.js"; import { auspacken, einordnen, einsammeln, inOrdner, nameHier, tarLesen, zipBauen } from "../src/ordner.js";

let fehler = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fehler++; };
const T = mkdtempSync(path.join(tmpdir(), "tropfen-ordner-")), u8 = s => new TextEncoder().encode(s), text = b => new TextDecoder().decode(b);
const py = (code, ...a) => execFileSync("python3", ["-c", code, ...a], { encoding: "utf8", maxBuffer: 1 << 28 });
const wirft = f => { try { f(); return ""; } catch (e) { return e.message; } };
const wirftA = async f => { try { await f(); } catch (e) { return e.message; } return ""; };
const bytes = async b => new Uint8Array(await b.arrayBuffer());

// 1) von Python geschrieben (so macht es die App), hier gelesen
py(`
import sys, os, io, tarfile
sys.path.insert(0, sys.argv[1])
from tropfen.core import folder
d = os.path.join(sys.argv[2], "Urlaub ÄÖÜ"); os.makedirs(os.path.join(d, "leer")); os.makedirs(os.path.join(d, "tief", "x" * 120, "y" * 120))
def w(p, b): open(os.path.join(d, p), "wb").write(b)
w("leere.txt", b""); w("Grüße 😀.txt", "Hallo".encode() * 1000); w(os.path.join("tief", "x" * 120, "y" * 120, "z" * 100 + ".bin"), bytes(range(256)) * 700)
os.utime(os.path.join(d, "leere.txt"), (1.5e9, 1500000000.25))
s = folder.TarStream(d); aus = open(os.path.join(sys.argv[2], "a.tar"), "wb")
while b := s.read(1 << 20): aus.write(b)
aus.close()
for name, fmt in (("gnu", tarfile.GNU_FORMAT), ("ustar", tarfile.USTAR_FORMAT)):
    with tarfile.open(os.path.join(sys.argv[2], name + ".tar"), "w", format=fmt) as t:
        n = "Ordner/" + ("lang" * 30 + "/datei.txt" if name == "gnu" else "a" * 90 + "/" + "b" * 60 + ".txt")
        i = tarfile.TarInfo(n); i.size = 3; i.mtime = 1700000000; t.addfile(i, io.BytesIO(b"abc"))
        l = tarfile.TarInfo("Ordner/verweis"); l.type = tarfile.SYMTYPE; l.linkname = "/etc/passwd"; t.addfile(l)
`, path.resolve(import.meta.dirname, "../.."), T);
const lies = n => new Uint8Array(readFileSync(path.join(T, n)));
const a = await auspacken({ name: "Urlaub ÄÖÜ.tar", data: lies("a.tar") }), pf = a.dateien.map(d => d.pfad);
ok(a.name === "Urlaub ÄÖÜ" && pf.length === 3 && pf.includes("Grüße 😀.txt") && pf.includes(`tief/${"x".repeat(120)}/${"y".repeat(120)}/${"z".repeat(100)}.bin`) && a.ordner.includes("leer"),
  `Ordner der App gelesen: ${pf.length} Dateien, ${a.ordner.length} Ordner, lange Namen und Umlaute`);
ok(text(a.dateien.find(d => d.pfad.startsWith("Gr")).data) === "Hallo".repeat(1000) && a.dateien.find(d => d.pfad === "leere.txt").mtime === 1500000000, "Inhalt und Datum stimmen");
for (const n of ["gnu", "ustar"]) {
  const r = await tarLesen(lies(n + ".tar"));
  ok(r.eintraege.length === 1 && text(r.eintraege[0].data) === "abc" && r.eintraege[0].teile.join("/").length > 100 && r.uebersprungen === 1, `${n}: langer Name, Verknüpfung nicht übernommen`);
}
// 2) hin und zurück mit dem eigenen Schreiber
const eigene = tarBuild([{ path: "O/a.txt", data: u8("eins"), mtime: 1.7e9 }, { path: "O/ü/" + "n".repeat(150), data: new Uint8Array(3000).fill(7), mtime: 1.7e9 }], [{ path: "O" }, { path: "O/ü" }]);
ok((await auspacken({ name: "O.tar", data: eigene })).dateien.map(d => d.data.length).join() === "4,3000", "tarBuild → tarLesen");
// 3) Angriffe und Schäden
for (const p of ["O/../../böse.txt", "/etc/passwd", "O\\..\\x", "nur-eine-datei"]) ok(/Unsicherer Pfad/.test(await wirftA(() => tarLesen(tarBuild([{ path: p, data: u8("x"), mtime: 1 }])))), `abgelehnt: ${p}`);
const kaputt = eigene.slice(); kaputt[512 + 150] ^= 1; ok(/beschädigt/.test(await wirftA(() => tarLesen(kaputt))), "veränderter Kopf: abgelehnt");
ok(/beschädigt/.test(await wirftA(() => tarLesen(eigene.slice(0, eigene.length - 2500)))), "abgeschnitten: abgelehnt");
// 4) Namen: nie überschreiben, unter Windows erlaubte Namen
const e = (...t) => ({ teile: ["O", ...t], ordner: false, data: u8(t.join("/")), mtime: 0 });
const w = einordnen([e("Datei.txt"), e("datei.TXT"), e("a:b.txt"), e("a_b.txt"), e("CON"), e("nul.tar.gz"), e("punkt."), { teile: ["O", "Sub"], ordner: true }, e("sub", "x"), e("sub"), e("SUB", "x")], true);
ok(w.dateien.map(d => d.pfad).join("|") === "Datei.txt|datei (2).TXT|a_b.txt|a_b (2).txt|_CON|_nul.tar.gz|punkt|Sub/x|sub (2)|Sub/x (2)" && w.ordner.join() === "Sub" && w.umbenannt === 8,
  `doppelte und verbotene Namen: ${w.dateien.map(d => d.pfad).join(", ")}`);
ok(nameHier("a:b\n", false) === "a:b_" && nameHier("COM1.txt", true) === "_COM1.txt", "anderswo bleiben erlaubte Zeichen");
// 5) ZIP: Python und unzip prüfen es
const pruefe = `
import sys, zipfile, json, time
z = zipfile.ZipFile(sys.argv[1]); print(json.dumps([z.testzip(), len(z.namelist()), [i.filename for i in z.infolist()][:8], [i.date_time[:3] for i in z.infolist() if not i.is_dir()][:3], sum(i.file_size for i in z.infolist())]))`;
const zp = async (o, ab64) => { const p = path.join(T, "x.zip"); writeFileSync(p, await bytes(await zipBauen(o, undefined, ab64))); return p; };
let p = await zp(a), z = JSON.parse(py(pruefe, p));
ok(z[0] === null && z[2].includes("Grüße 😀.txt") && z[2].includes("leer/") && z[4] === 5000 + 179200, `ZIP: Python liest alles, Prüfsummen stimmen (${z[1]} Einträge)`);
let unzip = ""; try { unzip = execFileSync("unzip", ["-t", p], { encoding: "utf8", env: { ...process.env, LC_ALL: "C.UTF-8" } }); } catch (x) { unzip = String(x.stdout || x.message); }
ok(/No errors detected|ENOENT/.test(unzip), "ZIP: „unzip -t“ findet keine Fehler");
p = await zp(a, 1000); z = JSON.parse(py(pruefe, p)); ok(z[0] === null && z[4] === 184200, "ZIP64-Felder (sonst erst ab 4 GiB) sind richtig");
unzip = ""; try { unzip = execFileSync("unzip", ["-t", p], { encoding: "utf8", env: { ...process.env, LC_ALL: "C.UTF-8" } }); } catch (x) { unzip = String(x.stdout || x.message); }
ok(/No errors detected|ENOENT/.test(unzip), "ZIP64: „unzip -t“ findet keine Fehler");
const viele = { ordner: [], dateien: Array.from({ length: 70000 }, (_, i) => ({ pfad: `d${i}`, data: u8(String(i)), mtime: 1.7e9 })) };
z = JSON.parse(py(pruefe, await zp(viele))); ok(z[0] === null && z[1] === 70000, "70 000 Dateien in einem ZIP");
ok(crc32(u8("123456789")) === 0xcbf43926 && crc32(u8("56789"), crc32(u8("1234"))) === 0xcbf43926, "Prüfsumme CRC-32, auch in Stücken");
const gross = new Uint8Array(200 << 20); for (let i = 0; i < gross.length; i += 4096) gross[i] = i >>> 12; let t0 = performance.now(), melden = 0; await zipBauen({ ordner: [], dateien: [{ pfad: "g", data: gross, mtime: 1 }] }, () => { melden++; });
ok(performance.now() - t0 < 4000 && melden >= 4, `200 MB: ${((performance.now() - t0) / 1000).toFixed(1)} s, ${melden} Zwischenstände`);
// 6) gerettet: heile Dateien ja, angeknackste nicht
const drei = tarBuild(["a", "b", "c"].map(n => ({ path: `O/${n}.bin`, data: new Uint8Array(5000).fill(n.charCodeAt(0)), mtime: 1 })), [{ path: "O" }]), stelle = (await tarLesen(drei)).eintraege[2].data.byteOffset, lueck = drei.slice(); lueck.fill(0, stelle + 100, stelle + 900);
let r = await auspacken({ name: "O (gerettet).tar", data: lueck, luecken: [[stelle + 100, stelle + 900]] });
ok(r.dateien.map(d => d.pfad).join() === "a.bin,c.bin" && r.fehlt.join() === "b.bin" && r.name === "O (gerettet)", "Lücke in einer Datei: die anderen beiden sind da, die kaputte wird genannt");
const kopf = stelle - 512; lueck.fill(0, kopf, kopf + 512); r = await auspacken({ name: "O.tar", data: lueck, luecken: [[kopf, stelle + 900]] });
ok(r.dateien.map(d => d.pfad).join() === "a.bin,c.bin", "Lücke über einem Kopf: danach geht es weiter");
r = await auspacken({ name: "O.tar", data: drei.slice(0, drei.length - 4000), luecken: [] }); ok(r.dateien.length === 2, "Ende fehlt: was ganz da ist, kommt heraus");
// 7) einsammeln (webkitdirectory) und in einen Ordner schreiben (File System Access, hier nachgebaut)
const datei = (pfad, inhalt) => Object.defineProperty(new File([inhalt], pfad.split("/").pop(), { lastModified: 1.7e12 }), "webkitRelativePath", { value: pfad });
const g = await einsammeln([datei("F/a.txt", "A"), datei("F/u/v/b.txt", "B")]);
ok(g.ordner.map(o => o.path).join() === "F,F/u,F/u/v" && (await auspacken({ name: "F.tar", data: tarBuild(g.liste, g.ordner) })).dateien.map(d => d.pfad).join() === "a.txt,u/v/b.txt", "gewählter Ordner: alle Unterordner dabei");
class Griff { constructor(n) { this.name = n; this.d = new Map(); this.f = new Map(); }
  async getDirectoryHandle(n, o = {}) { if (this.f.has(n)) throw Object.assign(new Error("x"), { name: "TypeMismatchError" }); if (!this.d.has(n)) { if (!o.create) throw Object.assign(new Error("x"), { name: "NotFoundError" }); this.d.set(n, new Griff(n)); } return this.d.get(n); }
  async getFileHandle(n) { const t = this; return { async createWritable() { if (n === "voll") return { async write() { throw new Error("Datenträger voll"); }, async abort() {} }; return { async write(b) { t.f.set(n, text(b)); }, async close() {} }; } }; }
  async removeEntry(n) { this.d.delete(n); } }
const ziel = new Griff("Ziel"); ziel.d.set("F", new Griff("F"));
const n = await inOrdner(einordnen([e("a.txt"), e("u", "b.txt"), { teile: ["O", "leer"], ordner: true }]), "F", ziel);
ok(n === "F (2)" && ziel.d.get("F").f.size === 0 && ziel.d.get("F (2)").d.get("u").f.get("b.txt") === "u/b.txt" && ziel.d.get("F (2)").d.has("leer"), "in einen Ordner: neuer Name, wenn es ihn schon gibt; vorhandene Ordner bleiben unberührt");
let grund = ""; try { await inOrdner(einordnen([e("a.txt"), e("voll")]), "G", ziel); } catch (x) { grund = x.message; }
ok(grund === "Datenträger voll" && !ziel.d.has("G"), "geht das Schreiben schief, bleibt nichts Halbes liegen");
rmSync(T, { recursive: true, force: true });
console.log(fehler ? `${fehler} FEHLER` : "ALLE OK"); process.exit(fehler ? 1 : 0);
