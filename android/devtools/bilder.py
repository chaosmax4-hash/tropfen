"""Bildschirmfotos der Handy-App (über tkweb in Chromium) für GitHub, je Sprache vier: Nachricht, Dateien, Schlüssel, Hilfe.
   python3 android/devtools/bilder.py      (alles zusammen: python3 tools/bilder.py)"""
import os, sys, shutil
OUT = os.environ.get("BILDER_OUT", "/tmp/tropfen-bilder"); os.makedirs(OUT, exist_ok=True)
W = os.path.join(OUT, "_env"); shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
os.environ["TKWEB_OUT"] = W
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", ".."))
cfg = os.path.join(W, "cfg.json")
from tropfen import i18n
from tropfen.data import kontakte
from tropfen.data.config import save_config
from ui import UI
kontakte.save("Anna", "kH7mQ-x2PzR-9tWvB-3nYcD-qL5sF-8gJeA", "Rv4tN-mK8pX-2wZqH-7cBdL-5sGfJ-9yTeU", "Wb3nE-hQ7rT-4mZpK-8xVcL-2dFgS-6jYuA-9tRwN-5kPqH-3bMvC", "Zt8qW-3mHpL-7xNcV-4bKfR",
              "Beispiel", folder=os.path.join(W, kontakte.DIR_NAME))
TEXT = {"de": "Treffen morgen um 8 Uhr am alten Bahnhof. Bring die Karte mit!", "en": "Let’s meet at the old station tomorrow at 8. Bring the map!"}


def handy(sprache, port):
    save_config({"hinweis_gesehen": True, "updates": "aus", "schutz_gefragt": True, "bund_name": "Anna", "sprache": sprache}, cfg)
    i18n.set_language(sprache); t = i18n.t
    u = UI(port, cfg=cfg, w=412, h=915, dpr=3); pg = u.pg; u.wait(3000)
    def foto(n): u.wait(500); pg.screenshot(path=os.path.join(OUT, f"handy_{n}_{sprache}.png"))
    wahl = pg.locator(".tkwin:not(.hidden) select").first                      # oben: der Schlüsselbund
    wahl.select_option(label=next(x for x in wahl.locator("option").all_inner_texts() if x.startswith("Anna"))); u.wait(5000)
    pg.locator(".tkwin:not(.hidden) textarea").first.fill(TEXT[sprache]); u.wait(300)
    u.click(t("Verschlüsseln"))
    pg.wait_for_function("() => [...document.querySelectorAll('.tkwin:not(.hidden) textarea')].some(x => x.value.length > 200)", timeout=90000); u.wait(1500); foto(1)
    u.seite(t("Dateien")); foto(2)
    u.seite(t("Schlüssel")); foto(3)
    u.seite(t("Hilfe")); u.wait(900); foto(4)
    print(sprache, u.errs[:3]); u.close()


if __name__ == "__main__":
    for i, s in enumerate(("de", "en")): handy(s, 8841 + i)
