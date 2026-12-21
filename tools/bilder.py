"""Alle Bilder für GitHub/README neu machen (docs/bilder/): Bildschirmfotos der echten Oberflächen (App über tkweb am PC
und im Handyformat, Discord-Plugin, Web-App, Browser-Erweiterung), die Grafik „So funktioniert Tropfen“ und die
Bild-Versteck-Erklärung (echtes Verstecken mit tropfen.core.stego).

   python3 tools/bilder.py            alles (dauert einige Minuten; braucht numpy, Pillow, Node.js mit Playwright)
   python3 tools/bilder.py zusammen   nur die vorhandenen Rohbilder neu zusammensetzen

Rohbilder landen in $BILDER_OUT (Standard /tmp/tropfen-bilder), die fertigen Bilder in docs/bilder/."""
import base64, io, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("BILDER_OUT", "/tmp/tropfen-bilder"); os.makedirs(OUT, exist_ok=True)
DST = os.path.join(ROOT, "docs", "bilder"); os.makedirs(DST, exist_ok=True)
sys.path.insert(0, ROOT)
try:
    import nacl.bindings  # noqa: F401
except ImportError:                                   # ohne PyNaCl: geprüfter Ersatz aus den Tests (nur für dieses Bild)
    sys.path.insert(1, os.path.join(ROOT, "tests", "stubs_nacl"))


def run(cmd, cwd=ROOT):
    print("→", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, check=True, env=dict(os.environ, BILDER_OUT=OUT))


def html_shot(html_path, png, width):
    """HTML-Datei (lokal) mit Chromium als Bild (doppelte Auflösung, Höhe = Inhalt)."""
    js = f"""
import {{ createRequire }} from "module";
const require = createRequire({repr(os.path.join(ROOT, "discord", "test", "x.mjs"))});
const {{ chromium }} = (() => {{ try {{ return require("/opt/npm-tools/node_modules/playwright"); }} catch {{ return require("playwright"); }} }})();
const b = await chromium.launch(); const p = await b.newPage({{ viewport: {{ width: {width}, height: 600 }}, deviceScaleFactor: 2 }});
await p.goto("file://{html_path}"); await p.waitForTimeout(600);
const h = await p.evaluate(() => document.querySelector(".wrap").getBoundingClientRect().height);
await p.screenshot({{ path: {repr(png)}, clip: {{ x: 0, y: 0, width: {width}, height: Math.ceil(h) }} }});
await b.close();"""
    f = os.path.join(OUT, "_shot.mjs"); open(f, "w").write(js)
    run(["node", f])


# ---------------------------------------------------------------- Bild-Versteck-Erklärung
def landschaft(w=900, h=600, seed=7):
    """Ein ruhiges „Foto“ (Abendhimmel, Berge, See) – erzeugt, damit kein fremdes Bild nötig ist."""
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, h)[:, None]; x = np.linspace(0, 1, w)[None, :]
    sky = np.stack([255 * (0.98 - 0.35 * y) + 0 * x, 255 * (0.62 + 0.25 * y) + 0 * x, 255 * (0.45 + 0.45 * y) + 0 * x], 2)
    sun = np.exp(-(((x - 0.68) ** 2) / 0.004 + ((y - 0.42) ** 2) / 0.006))[..., None] * np.array([40, 30, -30])
    img = sky + sun
    rows = np.arange(h)[:, None] / h
    t = np.linspace(0, 1, w)
    for base, amp, freq, col, ph in ((0.50, 0.08, 1.3, (105, 92, 140), 0.4), (0.58, 0.06, 2.1, (70, 66, 110), 1.7)):
        r = base + amp * (0.6 * np.sin(2 * np.pi * freq * t + ph) + 0.3 * np.sin(2 * np.pi * freq * 2.7 * t + 2 * ph)
                          + 0.1 * np.sin(2 * np.pi * freq * 7.3 * t + ph))
        img[rows > r[None, :]] = col                                   # Bergkette
    horizon = int(0.78 * h)                                            # See: Spiegelbild, etwas dunkler und blauer
    src = np.clip(2 * horizon - np.arange(h), 0, h - 1)
    mirror = img[src] * 0.75 + np.array([10, 25, 45])
    img = np.where((np.arange(h) >= horizon)[:, None, None], mirror, img)
    img += rng.normal(0, 4, img.shape)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


def bild_versteck():
    from tropfen.core import stego
    from tropfen.core.filecrypt import encrypt_bytes
    foto = landschaft()
    b = io.BytesIO(); foto.save(b, "PNG"); cover = b.getvalue()
    geheim = np.random.default_rng(3).integers(0, 256, 40000, dtype=np.uint8).tobytes()   # wie ein PDF/Foto (nicht packbar)
    enc = encrypt_bytes(geheim, "plan.pdf", 3, "Bild-S2-Beispiel", "Bild-S3-Beispiel", b"\x01" * 16,
                        master1="Bild-S1-Beispiel")
    png = stego.embed(cover, enc)
    w, h, a = stego.png_read(cover); _w, _h, c = stego.png_read(png)
    a = np.frombuffer(bytes(a), np.uint8).reshape(h, w, 4)[..., :3].astype(int)
    c = np.frombuffer(bytes(c), np.uint8).reshape(h, w, 4)[..., :3].astype(int)
    diff = (np.abs(a - c).max(2) > 0)
    d = np.full((h, w, 3), 245, np.uint8); d[diff] = (30, 90, 200)
    n_px = int(diff.sum()); n_txt = f"{n_px:,}".replace(",", ".")
    def uri(im):
        bb = io.BytesIO(); im.save(bb, "PNG"); return "data:image/png;base64," + base64.b64encode(bb.getvalue()).decode()
    zoom = Image.fromarray(c.astype(np.uint8)).crop((560, 60, 620, 100)).resize((360, 240), Image.NEAREST)
    zoom0 = Image.fromarray(a.astype(np.uint8)).crop((560, 60, 620, 100)).resize((360, 240), Image.NEAREST)
    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#f6f8fb;font:16px/1.4 "Noto Sans",Helvetica,Arial,sans-serif;color:#1d2433}}
.wrap{{width:1240px;padding:26px 30px;box-sizing:border-box}} h1{{margin:0 0 4px;font-size:25px}} .sub{{color:#5b6475;margin-bottom:18px}}
.row{{display:flex;gap:18px}} .card{{background:#fff;border:1px solid #dde3ec;border-radius:14px;padding:12px;box-shadow:0 2px 6px rgba(20,40,80,.06);flex:1}}
.card img{{width:100%;border-radius:8px;display:block;image-rendering:auto}} .card b{{display:block;margin:10px 2px 2px}} .card span{{color:#5b6475;font-size:14px}}
.z{{display:flex;gap:12px;margin-top:16px}} .z .card img{{image-rendering:pixelated}}
</style></head><body><div class="wrap">
<h1>🖼 Im Bild verstecken</h1>
<div class="sub">Tropfen verschlüsselt eine Datei (Stufe 3) und baut sie unsichtbar in ein Foto ein – nur das letzte Bit von Rot, Grün und Blau ändert sich.</div>
<div class="row">
 <div class="card"><img src="{uri(foto)}"><b>Original</b><span>{w}×{h} Bildpunkte</span></div>
 <div class="card"><img src="{uri(Image.fromarray(c.astype(np.uint8)))}"><b>Mit verstecktem Dokument</b><span>Dokument {len(geheim) // 1000} KB, verschlüsselt {len(enc) // 1000} KB – sieht gleich aus</span></div>
 <div class="card"><img src="{uri(Image.fromarray(d))}"><b>Wo sich etwas geändert hat</b><span>{n_txt} Bildpunkte um höchstens 1 von 255 verändert (blau)</span></div>
</div>
<div class="z">
 <div class="card"><img src="{uri(zoom0)}"><b>Ausschnitt vorher (stark vergrößert)</b></div>
 <div class="card"><img src="{uri(zoom)}"><b>Ausschnitt nachher</b><span>kein Unterschied zu sehen</span></div>
 <div class="card" style="flex:1.2"><b>So geht's</b><span>PC/Handy: „🖼 Im Bild verstecken…“ → Datei → Foto (JPG, PNG …) → speichern.<br>Discord-Plugin/Web-App: „🖼 Im Bild verstecken“ → Datei → „Tarn-Bild wählen“.<br><br>Öffnen: „Datei entschlüsseln…“ und das Bild wählen.<br><br>Wichtig: Bild als Original-Datei verschicken – Dienste, die Bilder neu komprimieren, zerstören das Versteck.</span></div>
</div></div></body></html>"""
    f = os.path.join(OUT, "bild_versteck.html"); open(f, "w", encoding="utf-8").write(html)
    html_shot(f, os.path.join(OUT, "bild_versteck.png"), 1240)


# ---------------------------------------------------------------- Zusammensetzen
def save(im, name, w=None):
    if w and im.width != w: im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    im = im.convert("RGB")
    q = im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    q.save(os.path.join(DST, name), optimize=True); print("  ", name, im.size)


def content_bottom(im, bg=None):
    a = np.asarray(im.convert("RGB")).astype(int)
    bg = a[-5, a.shape[1] // 2] if bg is None else np.array(bg)
    rows = np.where((np.abs(a - bg).sum(2) > 30).any(1))[0]
    return rows.max() + 1


def phones(names, out, width):
    ph = [Image.open(os.path.join(OUT, n)).convert("RGB") for n in names]
    pw, phh, frame, gap, pad = 412, 915, 14, 36, 40
    W = pad * 2 + len(ph) * (pw + 2 * frame) + (len(ph) - 1) * gap; H = pad * 2 + phh + 2 * frame
    canvas = Image.new("RGB", (W, H), (236, 240, 246)); dr = ImageDraw.Draw(canvas); x = pad
    for p in ph:
        p = p.resize((pw, phh), Image.LANCZOS)
        dr.rounded_rectangle((x, pad, x + pw + 2 * frame, pad + phh + 2 * frame), radius=46, fill=(28, 30, 36))
        m = Image.new("L", (pw, phh), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, pw, phh), radius=34, fill=255)
        canvas.paste(p, (x + frame, pad + frame), m); x += pw + 2 * frame + gap
    save(canvas, out, width)


def zusammen():
    o = lambda n: Image.open(os.path.join(OUT, n))
    have = lambda *ns: all(os.path.exists(os.path.join(OUT, n)) for n in ns)
    if have("app_full_de.png"):
        full = o("app_full_de.png"); b = content_bottom(full)
        save(full.crop((0, 0, full.width, 1720)), "app-hauptfenster.png", 1280)
        save(full.crop((0, 3200, full.width, min(b + 30, full.height))), "app-verschluesselt.png", 1280)
        save(full.crop((0, 0, full.width, min(b + 30, full.height))), "app-komplett.png", 900)
    if have("app_full_en.png"): save(o("app_full_en.png").crop((0, 0, 2560, 1720)), "app-main-window-en.png", 1280)
    if have("app_livefunk_de.png"):
        lf = o("app_livefunk_de.png"); b = content_bottom(lf)
        save(lf.crop((0, 0, lf.width, min(b + 40, lf.height))), "app-live-funk.png", 1280)
    if have("app_hilfe_de.png"): save(o("app_hilfe_de.png"), "app-hilfe.png", 1280)
    if have("app_hilfe_en.png"): save(o("app_hilfe_en.png"), "app-help-en.png", 1280)
    if have(*(f"android_{i}.png" for i in (1, 2, 3, 4))): phones([f"android_{i}.png" for i in (1, 2, 3, 4)], "android.png", 1400)
    if have(*(f"android_{i}.png" for i in (5, 6, 7))): phones([f"android_{i}.png" for i in (5, 6, 7)], "android-live-hilfe.png", 1100)
    if have("discord_chat.png"): save(o("discord_chat.png"), "discord-chat.png", 1100)
    if have("discord_panel.png"): save(o("discord_panel.png"), "discord-panel.png", 1100)
    if have("discord_live.png"): save(o("discord_live.png"), "discord-live-link.png", 1100)
    if have("web_text.png"):
        wt = o("web_text.png"); b = content_bottom(wt); save(wt.crop((0, 0, wt.width, min(b + 40, wt.height))), "web-app.png", 1100)
    if have("web_datei.png"):
        wd = o("web_datei.png"); b = content_bottom(wd); save(wd.crop((0, 0, wd.width, min(b + 40, wd.height))), "web-app-dateien.png", 1100)
    if have("web_demo.png"):
        wd = o("web_demo.png"); b = content_bottom(wd); save(wd.crop((0, 0, wd.width, min(b + 30, wd.height))), "web-demo.png", 1100)
    if have("web_phone.png"): save(o("web_phone.png"), "web-app-handy.png", 412)
    if have("web_live.png"):
        wl = o("web_live.png"); b = content_bottom(wl); save(wl.crop((0, 0, wl.width, min(b + 40, wl.height))), "web-live.png", 1100)
    if have("web_hilfe.png"):
        wh = o("web_hilfe.png"); b = content_bottom(wh); save(wh.crop((0, 0, wh.width, min(b + 40, wh.height))), "web-hilfe.png", 1100)
    if have("browser_ext.png"): save(o("browser_ext.png"), "browser-erweiterung.png", 1100)
    if have("so_funktionierts.png"): save(o("so_funktionierts.png"), "so-funktionierts.png", 1240)
    if have("bild_versteck.png"): save(o("bild_versteck.png"), "bild-versteck.png", 1240)


if __name__ == "__main__":
    if "zusammen" not in sys.argv:
        run([sys.executable, "android/devtools/bilder.py"])
        run(["node", "test/shots_discord.mjs", OUT], cwd=os.path.join(ROOT, "discord"))
        run(["node", "test/shots_web.mjs", OUT], cwd=os.path.join(ROOT, "discord"))
        html_shot(os.path.join(ROOT, "tools", "bilder", "so-funktionierts.html"), os.path.join(OUT, "so_funktionierts.png"), 1240)
        bild_versteck()
    zusammen()
