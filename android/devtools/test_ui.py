"""Ende-zu-Ende-Test der Android-Oberfläche im Browser (Chromium, Handygröße 412×915): die echte Tropfen-
   Oberfläche läuft über tkweb und wird wie von Hand bedient – Text, Dateien mit Dateiauswahl, Schlüsselbund,
   Ton-Datei, Meldungen, Hilfe, Live-Leiste und Live-Funk-Fenster („Mehr…“), Zurück-Taste, Beenden.
   Aufruf: python3 test_ui.py [Tropfen-Ordner]   (braucht: pip install playwright; playwright install chromium)"""
import os, re, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if len(sys.argv) > 1: os.environ["TROPFEN_SRC"] = os.path.abspath(sys.argv[1])
from ui import UI, S
VER = open(os.path.join(os.environ.get("TROPFEN_SRC", os.path.join(HERE, "..", "..")), "tropfen", "version.py"), encoding="utf-8").read().split('VERSION = "')[1].split('"')[0]

fails = 0
T0 = time.time()


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c: fails += 1
    return c


def wait_for(fn, timeout=60, step=0.25):
    end = time.time() + timeout
    while time.time() < end:
        try:
            v = fn()
            if v: return v
        except Exception:
            pass
        time.sleep(step)
    return None


HOME = os.path.join(S, "ui_home")
shutil.rmtree(HOME, ignore_errors=True); os.makedirs(HOME)
data = os.urandom(300_000)
with open(os.path.join(HOME, "urlaub.jpg"), "wb") as f: f.write(data)
CFG = os.path.join(S, "ui_cfg.json")
if os.path.exists(CFG): os.remove(CFG)
sys.path.insert(0, os.environ.get("TROPFEN_SRC", os.path.join(HERE, "..", "..")))
from tropfen.data.config import save_config
save_config({"hinweis_gesehen": True, "updates": "aus"}, CFG)                     # (3.9) Erst-Hinweis schon gesehen

# ======================================================================== Start: eine Ansicht (3.7)
u = UI(8781, view="-", home=HOME, cfg=CFG)
pg = u.pg
try:
    title = lambda: pg.locator(".tkwin:not(.hidden) .tktitle").inner_text()
    ok(pg.locator(".tkwin.modal").count() == 0 and f"Tropfen {VER}" in title(), f"Start: sofort das Hauptfenster, keine Auswahl ({title()[:40]})")
    ok(pg.locator(".tkwin:not(.hidden) .k-Reiter .tkbtn").all_inner_texts()[:4] == ["Nachricht", "Dateien", "Laufwerke", "Schlüssel"]
       and pg.locator(".tkwin:not(.hidden) button", has_text="Live verbinden").count() == 1, "Reiter oben, Live-Leiste auf der ersten Seite")
    u.shot("ui_00_haupt")
    # --- Leisten: die Seite meldet Android Farbe und Helligkeit; Android meldet den Nachtmodus
    pg.evaluate("window.TkBridge = {leisten: (f, d) => { window.LEISTEN = [f, d]; }}")
    pg.evaluate("tkSystemDunkel(true)"); dunkel = pg.evaluate("[document.documentElement.dataset.modus, ...LEISTEN]")
    pg.evaluate("tkSystemDunkel(false)"); hell = pg.evaluate("[document.documentElement.dataset.modus, ...LEISTEN]")
    pg.evaluate("delete window.TkBridge")
    ok(dunkel == ["dunkel", "#16181d", True] and hell == ["hell", "#f3f5fa", False], f"Nachtmodus des Handys gilt sofort, Leisten in derselben Farbe {dunkel} {hell}")
    gross = "() => parseFloat(getComputedStyle(document.body).fontSize)"; vorher = pg.evaluate(gross)
    pg.evaluate("tkSystemSchrift(1.3)"); da = pg.evaluate(gross); breit = pg.evaluate("document.documentElement.scrollWidth <= innerWidth"); u.shot("ui_00_schrift")
    pg.evaluate("tkSystemSchrift(1)")
    ok(abs(da / vorher - 1.3) < 0.02 and breit and pg.evaluate(gross) == vorher, f"Schriftgröße aus den Einstellungen des Handys gilt sofort ({vorher:.1f} → {da:.1f}), nichts ragt über den Rand")
    u.seite("Dateien")
    # --- Datei verschlüsseln über die Dateiauswahl
    u.click("Datei verschlüsseln…"); u.wait(600)
    fd = pg.locator("#overlay .tkfd")
    ok(fd.count() == 1 and HOME in fd.locator(".tkfd-path").inner_text(), "Dateiauswahl öffnet im Startordner")
    u.shot("ui_02_dateiauswahl")
    fd.locator(".tkfd-item", has_text="urlaub.jpg").click(); u.wait(200)
    fd.locator("button", has_text="Öffnen").click(); u.wait(800)
    fd = pg.locator("#overlay .tkfd")
    name_in = fd.locator(".tkfd-foot input")
    ok(fd.count() == 1 and name_in.input_value().endswith(".trpf"), f"Speichern-unter mit Vorschlag „{name_in.input_value()}“")
    u.shot("ui_03_speichern")
    fd.locator("button", has_text="Speichern").click()
    got = wait_for(lambda: [f for f in os.listdir(HOME) if f.endswith(".trpf")], 60)
    ok(bool(got), f"verschlüsselte Datei geschrieben: {got}")
    enc = os.path.join(HOME, got[0]) if got else ""
    wait_for(lambda: pg.locator(".tkwin:not(.hidden) button", has_text="Datei entschlüsseln…").is_enabled(), 60)
    if pg.locator("#overlay .tkdlg").count(): u.dlg_click("OK")
    # --- prüfen: heil, passt zum eingesetzten Schlüsselbund
    u.click("Dateien prüfen…"); u.wait(900)
    ok("Dateien prüfen" in title(), f"Fenster „Dateien prüfen“ ({title()})")
    pg.locator(".tkwin:not(.hidden) .tkclose").click(); u.wait(500)
    # --- entschlüsseln in neuen Ordner
    u.click("Datei entschlüsseln…"); u.wait(600)
    fd = pg.locator("#overlay .tkfd")
    fd.locator(".tkfd-item", has_text=os.path.basename(enc)).click(); u.wait(200)
    fd.locator("button", has_text="Öffnen").click(); u.wait(800)
    fd = pg.locator("#overlay .tkfd")
    ok(fd.count() == 1 and fd.locator(".tktitle").inner_text().startswith("Zielordner"), "Zielordner-Auswahl erscheint")
    fd.locator("button", has_text="Ordner").first.click(); u.wait(300)
    sheet = pg.locator("#overlay .tksheet")
    sheet.locator("input").fill("entschluesselt"); sheet.locator("button", has_text="OK").click(); u.wait(700)
    ok(pg.locator("#overlay .tkfd .tkfd-path").inner_text().endswith("entschluesselt"), "neuer Ordner angelegt und geöffnet")
    pg.locator("#overlay .tkfd button", has_text="Diesen Ordner wählen").click()
    out = os.path.join(HOME, "entschluesselt", "urlaub.jpg")
    wait_for(lambda: os.path.exists(out) and os.path.getsize(out) == len(data), 60)
    ok(os.path.exists(out) and open(out, "rb").read() == data, "Datei entschlüsselt – Inhalt identisch")
    u.shot("ui_04_fertig")
    print("Hinweise:", u.errs[:5])
finally:
    u.close()
ok(not u.errs, f"keine JavaScript-Fehler ({len(u.errs)})")
log = u.devlog()
ok("Traceback" not in log, "kein Python-Traceback im Protokoll" + ("" if "Traceback" not in log else ":\n" + log[-3000:]))

# ======================================================================== Hauptfenster: Text, WAV, Hilfe, Live
u = UI(8782, view="erweitert", home=HOME, cfg=CFG)
pg = u.pg
try:
    ok(f"Tropfen {VER}" in pg.locator(".tkwin:not(.hidden) .tktitle").inner_text(), "alter Aufruf „erweitert“ startet das Hauptfenster")
    inp = pg.locator(".tkwin:not(.hidden) textarea").nth(0)
    inp.fill("Probe 123"); u.wait(300)
    u.click("Verschlüsseln")
    outa = pg.locator(".tkwin:not(.hidden) textarea").nth(1)
    code = wait_for(lambda: outa.input_value().strip(), 90)
    ok(bool(code), f"Verschlüsseln ({len(code or '')} Zeichen)")
    inp.fill(code); u.wait(300); u.click("Entschlüsseln")
    ok(wait_for(lambda: outa.input_value().strip() == "Probe 123", 90), "Entschlüsseln -> Original")
    # Schlüsselbund speichern
    u.seite("Schlüssel"); u.click("In Datei speichern…"); u.wait(700)
    fd = pg.locator("#overlay .tkfd")
    ok(fd.count() == 1, "Schlüsselbund speichern: Dateiauswahl")
    nm = fd.locator(".tkfd-foot input"); nm.fill("bund"); fd.locator("button", has_text="Speichern").click(); u.wait(800)
    if pg.locator("#overlay .tkdlg").count(): print("Meldung:", u.dlg_text()); u.dlg_click("OK")
    saved = [f for f in os.listdir(HOME) if f.startswith("bund")]
    ok(bool(saved), f"Schlüsselbund gespeichert: {saved}")
    # Ton-Datei: „Verschlüsseln als“ → „Ton-Datei (WAV)“
    u.seite("Nachricht"); pg.locator(".tkwin:not(.hidden) .tkradio", has_text="Ton-Datei (WAV)").click(); u.wait(200)
    inp.fill("Funkspruch"); u.wait(300); u.click("Verschlüsseln")
    fd = pg.locator("#overlay .tkfd")
    ok(wait_for(lambda: fd.count() == 1, 90), "Ton-Datei: Speichern-Fenster erscheint nach dem Verschlüsseln")
    ok("wav" in fd.locator(".tkfd-foot select").inner_text().lower(), "Dateityp-Filter „WAV“")
    u.shot("ui_05_wav")
    nm = fd.locator(".tkfd-foot input"); nm.fill("funk"); fd.locator("button", has_text="Speichern").click(); u.wait(1500)
    if pg.locator("#overlay .tkdlg").count(): print("Meldung:", u.dlg_text()); u.dlg_click("OK")
    wavs = [f for f in os.listdir(HOME) if f.endswith(".wav")]
    ok(bool(wavs), f"WAV gespeichert: {wavs}")
    # Hilfe und Zurück
    u.seite("Hilfe"); u.wait(700)
    ok("Hilfe" in pg.locator(".tkwin:not(.hidden) .tktitle").inner_text()
       and pg.locator(".tkwin:not(.hidden) .tkrich .t-h1").count() >= 1, "Hilfe mit Überschriften (Tags)")
    pg.locator(".tkwin:not(.hidden) .tkrich .klick", has_text=re.compile(r"^8\. ")).first.click(); u.wait(700)
    kopf = pg.evaluate("""() => { const e = [...document.querySelectorAll('.tkwin:not(.hidden) .tkrich .t-h2')].find(x => /^8\\. /.test(x.textContent));
        const z = e.closest('.zeile'), n = z.nextElementSibling; return [z.getBoundingClientRect().top, n.children.length, n.getBoundingClientRect().height, innerHeight]; }""")
    ok(0 < kopf[0] < 200, f"Hilfe: Antippen im Inhalt führt zum Kapitel (steht bei {kopf[0]:.0f} px)")
    ok(pg.locator(".tkwin:not(.hidden) .tkrich .zeile").count() > 300 and pg.locator(".tkwin:not(.hidden) .tkrich .zeile > .t-fett").count() > 100,
       "Hilfe: jede Zeile ein Absatz, fette Wörter stehen im Satz")
    ok(pg.evaluate("tkBack()") is True, "Zurück-Taste (tkBack) bearbeitet")
    u.wait(500)
    ok(pg.locator(".tkwin:not(.hidden) .tktitle").inner_text().startswith(f"Tropfen {VER}"), "Zurück schließt die Hilfe")
    # Live-Funk-Fenster
    u.seite("Nachricht"); u.click("Mehr…"); u.wait(900)
    ok("Live-Funk" in pg.locator(".tkwin:not(.hidden) .tktitle").inner_text(), "Live-Funk-Fenster geöffnet")
    u.shot("ui_06_live")
    pg.locator(".tkwin:not(.hidden) .tkclose").click(); u.wait(800)
    ok(pg.locator(".tkwin:not(.hidden) .tktitle").inner_text().startswith(f"Tropfen {VER}"), "Live-Funk geschlossen (×)")
    # Beenden über × des Hauptfensters
    pg.locator(".tkwin:not(.hidden) .tkclose").click(); u.wait(1500)
    if pg.locator("#overlay .tkdlg").count():
        print("Rückfrage:", u.dlg_text()); u.dlg_click("Ja"); u.wait(1500)
    ok(wait_for(lambda: "Oberfläche beendet" in u.devlog(), 30), "Hauptfenster schließen beendet die Oberfläche")
finally:
    u.close()
ok(not u.errs, f"keine JavaScript-Fehler ({len(u.errs)}) {u.errs[:3]}")
log = u.devlog()
ok("Traceback" not in log, "kein Python-Traceback" + ("" if "Traceback" not in log else ":\n" + log[-3000:]))

# ======================================================================== altes Handy: „Android System WebView“ ohne Updates
if os.path.exists(CFG): os.remove(CFG)
save_config({"hinweis_gesehen": True, "updates": "aus"}, CFG)
u = UI(8782, view="-", home=HOME, cfg=CFG, alt=True); pg = u.pg
try:
    ok(pg.evaluate("document.documentElement.classList.contains('ohne-gap') && 'replaceChildren' in Element.prototype"), "altes Handy: fehlende Funktionen erkannt und nachgerüstet")
    ok(f"Tropfen {VER}" in pg.locator(".tkwin:not(.hidden) .tktitle").inner_text(), "altes Handy: das Fenster steht da")
    ENG = """() => { const w = [...document.querySelectorAll('.tkwin:not(.hidden)')].pop(), eng = [];      // Knöpfe und Felder, die sich (fast) berühren
        for (const z of w.querySelectorAll('.k-Fluss')) { const k = [...z.querySelectorAll('.tkbtn, .tkcheck, .tkradio, .tkcombo, .tkentry')].filter(e => e.offsetParent).map(e => [e, e.getBoundingClientRect()]);
          for (const [a, x] of k) for (const [b, y] of k) if (a !== b && y.left >= x.right - 1 && y.top < x.bottom && x.top < y.bottom && y.left - x.right < 5) eng.push(a.textContent.trim().slice(0, 20) + '|' + b.textContent.trim().slice(0, 20)); }
        const f = w.getBoundingClientRect(); return [eng, f.width === innerWidth && f.height === innerHeight, document.documentElement.scrollWidth <= innerWidth]; }"""
    for seite in ("Nachricht", "Dateien", "Schlüssel", "Ton", "Einstellungen"):
        u.seite(seite); u.wait(300); eng, voll, breit = pg.evaluate(ENG); ok(not eng and voll and breit, f"altes Handy, Seite „{seite}“: füllt den Bildschirm, Abstände stimmen {eng[:4]}"); u.shot(f"ui_alt_{seite}")
    u.seite("Hilfe"); u.wait(700); u.shot("ui_alt_hilfe"); ok(pg.locator(".tkwin:not(.hidden) .tkrich .t-h1").count() >= 1, "altes Handy: Hilfe")
finally:
    u.close()
ok(not u.errs, f"altes Handy: keine JavaScript-Fehler {u.errs[:3]}")

# ======================================================================== noch älter: ein Satz statt eines Startbilds, das nie verschwindet
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(viewport={"width": 360, "height": 640}, locale="de-DE"); pg = c.new_page(); fehler = []; pg.on("pageerror", lambda e: fehler.append(str(e)))
    pg.add_init_script("CSS.supports = () => false; window.TkBridge = { post() { window.GESENDET = 1; }, anzeigeAktualisieren() { window.LADEN = 1; } };")
    pg.goto("file://" + os.path.join(HERE, "..", "app", "src", "main", "assets", "web", "index.html")); pg.wait_for_timeout(600)
    ok("Android System WebView" in pg.locator("#splash").inner_text(), "viel zu alte Anzeige: das Startbild sagt, was zu tun ist"); pg.screenshot(path=os.path.join(S, "shots", "ui_zu_alt.png"))
    pg.get_by_role("button", name="Play Store öffnen").click(); ok(pg.evaluate("window.LADEN === 1 && !window.GESENDET") and not fehler, f"… der Knopf öffnet den Laden, sonst läuft nichts {fehler[:2]}"); b.close()

print(f"\n{'ALLE OK' if not fails else f'{fails} FEHLER'}  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
