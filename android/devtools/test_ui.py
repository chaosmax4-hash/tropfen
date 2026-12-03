"""Ende-zu-Ende-Test der Android-Oberfläche im Browser (Chromium, Handygröße 412×915): die echte Tropfen-
   Oberfläche läuft über tkweb und wird wie von Hand bedient – Text, Dateien mit Dateiauswahl, Schlüsselbund,
   Ton-Datei, Meldungen, Hilfe, Live-Leiste und Live-Funk-Fenster („Mehr…“), Zurück-Taste, Beenden.
   Aufruf: python3 test_ui.py [Tropfen-Ordner]   (braucht: pip install playwright; playwright install chromium)"""
import hashlib, os, shutil, sys, time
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
    ok(pg.locator(".tkwin:not(.hidden) button", has_text="Live verbinden").count() == 1
       and pg.locator(".tkwin:not(.hidden) button", has_text="Mehr…").count() == 1, "Live-Leiste im Hauptfenster")
    u.shot("ui_00_haupt")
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
    u.click("Encodieren")
    outa = pg.locator(".tkwin:not(.hidden) textarea").nth(1)
    code = wait_for(lambda: outa.input_value().strip(), 90)
    ok(bool(code), f"Encodieren ({len(code or '')} Zeichen)")
    inp.fill(code); u.wait(300); u.click("Decodieren")
    ok(wait_for(lambda: outa.input_value().strip() == "Probe 123", 90), "Decodieren -> Original")
    # Schlüsselbund speichern
    u.click("Schlüsselbund speichern…"); u.wait(700)
    fd = pg.locator("#overlay .tkfd")
    ok(fd.count() == 1, "Schlüsselbund speichern: Dateiauswahl")
    nm = fd.locator(".tkfd-foot input"); nm.fill("bund"); fd.locator("button", has_text="Speichern").click(); u.wait(800)
    if pg.locator("#overlay .tkdlg").count(): print("Meldung:", u.dlg_text()); u.dlg_click("OK")
    saved = [f for f in os.listdir(HOME) if f.startswith("bund")]
    ok(bool(saved), f"Schlüsselbund gespeichert: {saved}")
    # Ton-Datei (BFSK) über Ausgabe-Format „Audio WAV“
    pg.locator(".tkwin:not(.hidden) .tkradio", has_text="Audio WAV").click(); u.wait(200)
    inp.fill("Funkspruch"); u.wait(300); u.click("Encodieren")
    fd = pg.locator("#overlay .tkfd")
    ok(wait_for(lambda: fd.count() == 1, 60), "Audio WAV: Speichern-Dialog erscheint nach dem Encodieren")
    ok("wav" in fd.locator(".tkfd-foot select").inner_text().lower(), "Dateityp-Filter „WAV“")
    u.shot("ui_05_wav")
    nm = fd.locator(".tkfd-foot input"); nm.fill("funk"); fd.locator("button", has_text="Speichern").click(); u.wait(1500)
    if pg.locator("#overlay .tkdlg").count(): print("Meldung:", u.dlg_text()); u.dlg_click("OK")
    wavs = [f for f in os.listdir(HOME) if f.endswith(".wav")]
    ok(bool(wavs), f"WAV gespeichert: {wavs}")
    # Hilfe und Zurück
    u.click("Hilfe / Dokumentation"); u.wait(700)
    ok("Hilfe" in pg.locator(".tkwin:not(.hidden) .tktitle").inner_text()
       and pg.locator(".tkwin:not(.hidden) .tkrich .t-h1").count() >= 1, "Hilfe mit Überschriften (Tags)")
    ok(pg.evaluate("tkBack()") is True, "Zurück-Taste (tkBack) bearbeitet")
    u.wait(500)
    ok(f"Tropfen {VER} —" in pg.locator(".tkwin:not(.hidden) .tktitle").inner_text(), "Zurück schließt die Hilfe")
    # Live-Funk-Fenster
    u.click("Mehr…"); u.wait(900)
    ok("Live-Funk" in pg.locator(".tkwin:not(.hidden) .tktitle").inner_text(), "Live-Funk-Fenster geöffnet")
    u.shot("ui_06_live")
    pg.locator(".tkwin:not(.hidden) .tkclose").click(); u.wait(800)
    ok(f"Tropfen {VER} —" in pg.locator(".tkwin:not(.hidden) .tktitle").inner_text(), "Live-Funk geschlossen (✕)")
    # Beenden über ✕ des Hauptfensters
    pg.locator(".tkwin:not(.hidden) .tkclose").click(); u.wait(1500)
    if pg.locator("#overlay .tkdlg").count():
        print("Rückfrage:", u.dlg_text()); u.dlg_click("Ja"); u.wait(1500)
    ok(wait_for(lambda: "Oberfläche beendet" in u.devlog(), 30), "Hauptfenster schließen beendet die Oberfläche")
finally:
    u.close()
ok(not u.errs, f"keine JavaScript-Fehler ({len(u.errs)}) {u.errs[:3]}")
log = u.devlog()
ok("Traceback" not in log, "kein Python-Traceback" + ("" if "Traceback" not in log else ":\n" + log[-3000:]))

print(f"\n{'ALLE OK' if not fails else f'{fails} FEHLER'}  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
