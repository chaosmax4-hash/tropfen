// Steganografie (32): JS (src/stego.js) <-> App (tropfen/core/stego.py)
import fs from "fs"; import os from "os"; import path from "path"; import { execFileSync } from "child_process";
import * as S from "../src/stego.js";
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const PYR = [new URL("../..", import.meta.url).pathname];
const py = code => execFileSync("python3", ["-c", `import sys\nsys.path[:0]=${JSON.stringify(PYR)}\nfrom tropfen.core import stego as S\n` + code], { maxBuffer: 1 << 28 }).toString();
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "sg"));
const data = new Uint8Array(30000).map((_, i) => (i * 131 + 7) & 255);
fs.writeFileSync(`${dir}/d.bin`, data);
// App versteckt (eigenes Farbverlauf-Bild und ein PIL-JPEG→PNG-Bild) -> JS liest
py(`d=open("${dir}/d.bin","rb").read(); open("${dir}/a.png","wb").write(S.embed(None,d))
from PIL import Image; import io, random
random.seed(3); im=Image.new("RGB",(400,300)); im.putdata([(random.randrange(256),x%256,(x*5)%256) for x in range(120000)])
b=io.BytesIO(); im.convert("P").save(b,"PNG"); open("${dir}/c.png","wb").write(S.embed(b.getvalue(), d))`);
for (const f of ["a.png", "c.png"]) { const r = S.extract(new Uint8Array(fs.readFileSync(`${dir}/${f}`))); ok(r && r.length === data.length && r.every((v, i) => v === data[i]), `JS liest App-Bild ${f}`); }
// JS versteckt -> App liest, PIL öffnet es als normales Bild
const img = S.cover(data.length), out = S.embed(img, data); fs.writeFileSync(`${dir}/j.png`, out);
const r = py(`from PIL import Image\nim=Image.open("${dir}/j.png"); im.load()\nprint(im.size, S.extract(open("${dir}/j.png","rb").read())==open("${dir}/d.bin","rb").read())`).trim();
ok(/True$/.test(r), "App liest JS-Bild, normales PNG für Bildprogramme: " + r);
ok(S.extract(S.pngWrite(img.w, img.h, img.px)) === null, "Bild ohne Versteck: nichts gefunden");
const bad = new Uint8Array(out); const p = S.pngRead(bad); p.px[4 * 5000] ^= 1;
let e = null; try { S.extract(S.pngWrite(p.w, p.h, p.px)); } catch (x) { e = x.message; } ok(/Prüfsumme/.test(e || ""), "verändertes Bild erkannt");
let e2 = null; try { S.embed({ w: 50, h: 50, px: new Uint8Array(10000) }, data, true); } catch (x) { e2 = x.message; } ok(/zu klein/.test(e2 || ""), "zu kleines Bild (streng): klare Meldung");
// zu kleines Bild wird vergrößert – und die App liest das Ergebnis
const small = S.embed({ w: 50, h: 40, px: new Uint8Array(8000).fill(200) }, data); fs.writeFileSync(`${dir}/k.png`, small);
const kk = S.pngRead(small), rx = S.extract(small);
ok(kk.w % 50 === 0 && kk.w > 50 && rx && rx.length === data.length && rx.every((v, i) => v === data[i]), `zu kleines Bild automatisch vergrößert (${kk.w}×${kk.h})`);
ok(/True$/.test(py(`print(S.extract(open("${dir}/k.png","rb").read())==open("${dir}/d.bin","rb").read())`).trim()), "App liest das vergrößerte Bild");
// App: kleines Bild + JPEG-Tarnbild
const r2 = py(`import io
from PIL import Image
d=open("${dir}/d.bin","rb").read()
b=io.BytesIO(); Image.new("RGB",(60,40),(10,120,200)).save(b,"PNG"); p=S.embed(b.getvalue(), d); open("${dir}/ak.png","wb").write(p)
j=io.BytesIO(); Image.new("RGB",(300,200),(200,100,50)).save(j,"JPEG"); p2=S.embed(j.getvalue(), d); open("${dir}/aj.png","wb").write(p2)
print(S.png_read(p)[0], S.png_read(p2)[0])`).trim().split(" ");
for (const f of ["ak.png", "aj.png"]) { const r = S.extract(new Uint8Array(fs.readFileSync(`${dir}/${f}`))); ok(r && r.length === data.length && r.every((v, i) => v === data[i]), `JS liest App-Bild ${f} (App: kleines PNG vergrößert / JPEG als Tarnbild) – Breite ${r2.join("/")}`); }
console.log(fails ? `${fails} FEHLER` : "ALLES OK"); process.exit(fails ? 1 : 0);
