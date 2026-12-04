"""Bildschirmfotos der Tropfen-Oberfläche (über tkweb in Chromium) für GitHub/README:
   python3 android/devtools/bilder.py [desktop en live phone phonelive]   (alles zusammen: python3 tools/bilder.py)"""
import os, sys, shutil, time
OUT = os.environ.get("BILDER_OUT", "/tmp/tropfen-bilder"); os.makedirs(OUT, exist_ok=True)
W = os.path.join(OUT, "_env"); shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
os.environ["TKWEB_OUT"] = W
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
cfg = os.path.join(W, "cfg.json")
from tropfen.data.config import save_config
from tropfen.data import kontakte
save_config({"hinweis_gesehen": True, "updates": "aus", "bund_name": "Anna"}, cfg)
kd = os.path.join(W, kontakte.DIR_NAME)
kontakte.save("Anna", "kH7mQ-x2PzR-9tWvB-3nYcD-qL5sF-8gJeA", "Rv4tN-mK8pX-2wZqH-7cBdL-5sGfJ-9yTeU", "Wb3nE-hQ7rT-4mZpK-8xVcL-2dFgS-6jYuA-9tRwN-5kPqH-3bMvC",
              "Zt8qW-3mHpL-7xNcV-4bKfR-9sDgT-2jYeA-6wRuQ-5nPzH", "Beispiel", folder=kd)
kontakte.save("Bert", "pQ2wE-8rTzU-4iOpA-7sDfG-3hJkL-9yXcV", "mN6bV-2cXzA-8sDfG-5hJkL-3qWeR-7tZuI", "aS4dF-9gHjK-2lQwE-6rTzU-8iOpY-3xCvB-7nMqW-5eRtZ",
              "cV7bN-4mQwE-8rTzU-2iOpA-6sDfG-9hJkL-3yXcV-5qWeR", "Beispiel", folder=kd)
from ui import UI
TEXT = "Treffen morgen um 8 Uhr am alten Bahnhof. Bring die Karte mit! 🌧"


def hide_dev_noise(pg):
    pg.evaluate("""() => { for (const el of document.querySelectorAll('*')) {
        if (el.children.length === 0 && /Android-Audio nicht verfügbar|Android audio not available|Live-Audio braucht/.test(el.textContent)) el.style.visibility = 'hidden'; } }""")


def shot(pg, name, clip=None):
    hide_dev_noise(pg); pg.wait_for_timeout(300)
    pg.screenshot(path=os.path.join(OUT, name + ".png"), clip=clip)


def prepare(u):
    pg = u.pg
    u.wait(2500)
    for lbl in ("Einsetzen", "Use"):
        try:
            if u.pg.get_by_role("button", name=lbl, exact=True).filter(visible=True).count():
                u.click(lbl); u.wait(800); break
        except Exception as e: print("einsetzen", e)
    return pg


def desktop(lang="de"):
    if lang != "de": save_config({"hinweis_gesehen": True, "updates": "aus", "bund_name": "Anna", "sprache": "en"}, cfg)
    u = UI(8841 if lang == "de" else 8842, cfg=cfg, w=1280, h=3600, dpr=2)
    pg = prepare(u)
    ta = pg.locator(".tkwin:not(.hidden) textarea").first
    ta.click(); ta.fill(TEXT); u.wait(300)
    u.click("Encodieren" if lang == "de" else "Encode"); u.wait(9000)
    shot(pg, f"app_full_{lang}")
    u.close()
    # Hilfe (normale Fensterhöhe, damit „Kapitel“ wirklich springt)
    u = UI(8845 if lang == "de" else 8846, cfg=cfg, w=1280, h=900, dpr=2)
    pg = prepare(u)
    u.click("Hilfe / Dokumentation" if lang == "de" else "Help / documentation"); u.wait(1500)
    u.wait(1200)
    shot(pg, f"app_hilfe_{lang}")
    u.close()


def de_cfg():
    save_config({"hinweis_gesehen": True, "updates": "aus", "bund_name": "Anna"}, cfg)


def live_window():
    de_cfg()
    u = UI(8843, cfg=cfg, w=1280, h=2200, dpr=2)
    pg = prepare(u)
    ta = pg.locator(".tkwin:not(.hidden) textarea").first
    ta.click(); ta.fill("Hallo Bert – hörst du mich?"); u.wait(300)
    u.click("Mehr…"); u.wait(1800)
    shot(pg, "app_livefunk_de")
    u.close()


def phone():
    de_cfg()
    u = UI(8844, cfg=cfg, w=412, h=915, dpr=3)
    pg = prepare(u)
    sc = u.scroller()
    ta = pg.locator(".tkwin:not(.hidden) textarea").first
    ta.click(); ta.fill("Treffen morgen um 8 am alten Bahnhof 🚉"); u.wait(300)
    pg.evaluate("e => e.scrollTop = 0", sc); u.wait(300); shot(pg, "android_1")
    # Live-Leiste
    el = pg.get_by_text("▶ Live verbinden").first
    el.scroll_into_view_if_needed(); pg.evaluate("e => e.scrollTop -= 120", sc); u.wait(400); shot(pg, "android_2")
    # Dateien
    el = pg.get_by_text("🖼 Im Bild verstecken…").first
    el.scroll_into_view_if_needed(); pg.evaluate("e => e.scrollTop -= 200", sc); u.wait(400); shot(pg, "android_3")
    # Hilfe
    pg.evaluate("e => e.scrollTop = 0", sc); u.wait(200)
    u.click("Hilfe / Dokumentation"); u.wait(1500)
    sel = pg.locator(".tkwin:not(.hidden) select").first
    sel.select_option(label=[o for o in sel.locator("option").all_inner_texts() if o.startswith("2.")][0]); u.wait(1200)
    shot(pg, "android_4")
    u.close()


def phone_live():
    """Handy: Fenster Live-Funk („Mehr…“) mit Nachrichtenfeld und Direktverbindung (🎙 Sprechtaste), Hilfe-Inhalt."""
    de_cfg()
    u = UI(8847, cfg=cfg, w=412, h=915, dpr=3)
    pg = prepare(u)
    ta = pg.locator(".tkwin:not(.hidden) textarea").first
    ta.click(); ta.fill("Hallo Bert – hörst du mich?"); u.wait(300)
    u.click("Mehr…"); u.wait(1800)
    sc = u.scroller()
    top = u.top()
    el = top.get_by_text("Nachricht:").first
    el.scroll_into_view_if_needed(); pg.evaluate("e => e.scrollTop += 300", sc); u.wait(400); shot(pg, "android_5")
    el = top.get_by_text("🎙 Sprechen (halten)").first
    el.scroll_into_view_if_needed(); pg.evaluate("e => e.scrollTop += 120", sc); u.wait(400); shot(pg, "android_6")
    u.close()
    u = UI(8848, cfg=cfg, w=412, h=915, dpr=3)
    pg = prepare(u)
    u.click("Hilfe / Dokumentation"); u.wait(1500)
    shot(pg, "android_7")
    u.close()


if __name__ == "__main__":
    what = sys.argv[1:] or ["desktop", "en", "live", "phone", "phonelive"]
    if "desktop" in what: desktop("de")
    if "en" in what: desktop("en")
    if "live" in what: live_window()
    if "phone" in what: phone()
    if "phonelive" in what: phone_live()
    print(sorted(os.listdir(OUT)))
