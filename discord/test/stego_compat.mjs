// Steganografie (32): JS (src/stego.js) <-> App (tropfen/core/stego.py)
import fs from "fs"; import os from "os"; import path from "path"; import { execFileSync } from "child_process";
import * as S from "../src/stego.js";
let fails = 0; const ok = (c, n) => { console.log((c ? "PASS " : "FAIL ") + n); if (!c) fails++; };
const PYR = ["/home/claude/w/Tropfen-Repo", new URL("../..", import.meta.url).pathname];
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
let e2 = null; try { S.embed({ w: 50, h: 50, px: new Uint8Array(10000) }, data); } catch (x) { e2 = x.message; } ok(/zu klein/.test(e2 || ""), "zu kleines Bild: klare Meldung");
console.log(fails ? `${fails} FEHLER` : "ALLES OK"); process.exit(fails ? 1 : 0);
