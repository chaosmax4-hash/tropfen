"""Alle Bilder für die GitHub-Seite neu machen (docs/bilder/), jedes auf Deutsch und Englisch: Bildschirmfotos der echten Oberflächen
(PC-App mit Tk, Handy-App über tkweb, Discord-Plugin, Web-App) und die Grafik „So funktioniert Tropfen“.

   python3 tools/bilder.py            alles (dauert einige Minuten; braucht numpy, Pillow, xvfb und Node.js mit Playwright)
   python3 tools/bilder.py zusammen   nur die vorhandenen Rohbilder neu zusammensetzen

Rohbilder landen in $BILDER_OUT (sonst /tmp/tropfen-bilder), die fertigen in docs/bilder/. Hat dieses Python kein tkinter, nimmt es für
die PC-Bilder das aus $TK_PYTHON."""
import os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("BILDER_OUT", "/tmp/tropfen-bilder"); os.makedirs(OUT, exist_ok=True)
DST = os.path.join(ROOT, "docs", "bilder"); os.makedirs(DST, exist_ok=True)


def run(cmd, cwd=ROOT):
    print("→", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True, env=dict(os.environ, BILDER_OUT=OUT))


def html_shot(adresse, png, width):
    """HTML-Datei (lokal) mit Chromium als Bild (doppelte Auflösung, Höhe = Inhalt)."""
    js = f"""
import {{ createRequire }} from "module";
const require = createRequire({repr(os.path.join(ROOT, "discord", "test", "x.mjs"))});
const {{ chromium }} = (() => {{ try {{ return require("/opt/npm-tools/node_modules/playwright"); }} catch {{ return require("playwright"); }} }})();
const b = await chromium.launch(); const p = await b.newPage({{ viewport: {{ width: {width}, height: 600 }}, deviceScaleFactor: 2 }});
await p.goto("file://{adresse}"); await p.waitForTimeout(600);
const h = await p.evaluate(() => document.querySelector(".wrap").getBoundingClientRect().height);
await p.screenshot({{ path: {repr(png)}, clip: {{ x: 0, y: 0, width: {width}, height: Math.ceil(h) }} }});
await b.close();"""
    f = os.path.join(OUT, "_shot.mjs"); open(f, "w").write(js); run(["node", f])


def save(im, name, w):
    if im.width != w: im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    im.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(os.path.join(DST, name)); print("  ", name, im.size)


def content_bottom(im):
    a = np.asarray(im.convert("RGB")).astype(int)
    return np.where((np.abs(a - a[-5, a.shape[1] // 2]).sum(2) > 30).any(1))[0].max() + 1


def phones(namen, out, width):
    ph = [Image.open(os.path.join(OUT, n)).convert("RGB") for n in namen]
    pw, phh, frame, gap, pad = 824, 1830, 24, 64, 64
    canvas = Image.new("RGB", (pad * 2 + len(ph) * (pw + 2 * frame) + (len(ph) - 1) * gap, pad * 2 + phh + 2 * frame), (236, 240, 246)); dr = ImageDraw.Draw(canvas); x = pad
    for p in ph:
        dr.rounded_rectangle((x, pad, x + pw + 2 * frame, pad + phh + 2 * frame), radius=88, fill=(28, 30, 36))
        m = Image.new("L", (pw, phh), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, pw, phh), radius=64, fill=255)
        canvas.paste(p.resize((pw, phh), Image.LANCZOS), (x + frame, pad + frame), m); x += pw + 2 * frame + gap
    save(canvas, out, width)


def zusammen():
    o = lambda n: Image.open(os.path.join(OUT, n))
    for s, e in (("de", ""), ("en", "-en")):
        for n in ("nachricht", "dateien", "schluessel", "einstellungen", "hilfe"): save(o(f"app_{n}_{s}.png"), f"app-{n}{e}.png", 1280 if n == "nachricht" else 1000)
        save(o(f"app_laufwerke_{s}.png"), f"app-laufwerke{e}.png", 1000)
        save(o(f"app_laufwerk_waehlen_{s}.png").crop((0, 0, 1608, 1100)), f"app-laufwerk-waehlen{e}.png", 1000)    # nur Was, Wo und Wie viel
        phones([f"handy_{i}_{s}.png" for i in (1, 2, 3, 4)], f"android{e}.png", 1500)
        save(o(f"discord_chat_{s}.png"), f"discord-chat{e}.png", 1000); save(o(f"discord_panel_{s}.png"), f"discord-panel{e}.png", 1000)
        for n in ("pc", "demo"):
            w = o(f"web_{n}_{s}.png"); save(w.crop((0, 0, w.width, min(content_bottom(w) + 40, w.height))), f"web-{n}{e}.png", 1000)
        save(o(f"web_handy_{s}.png"), f"web-handy{e}.png", 412)
        save(o(f"so_{s}.png"), f"so-funktionierts{e}.png", 1240)


if __name__ == "__main__":
    if "zusammen" not in sys.argv:
        for n in ("bilder_app", "bilder_laufwerke"): run(["xvfb-run", "-a", "-s", "-screen 0 2600x2000x24", os.environ.get("TK_PYTHON", sys.executable), f"tools/{n}.py", OUT])
        run([sys.executable, "android/devtools/bilder.py"])
        run(["node", "test/shots_discord.mjs", OUT], cwd=os.path.join(ROOT, "discord"))
        run(["node", "test/shots_web.mjs", OUT], cwd=os.path.join(ROOT, "discord"))
        for s in ("de", "en"): html_shot(os.path.join(ROOT, "tools", "bilder", "so-funktionierts.html") + "#" + s, os.path.join(OUT, f"so_{s}.png"), 1240)
    zusammen()
