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

# ======================================================================== (3.9.7) Laufwerk-Datei am Handy: anlegen, füllen, ansehen, sperren, wieder öffnen
import tempfile
from tropfen.data import kontakte
from tropfen.laufwerk import datei as LWD
for n in ("Documents", "Download"): os.makedirs(os.path.join(HOME, n), exist_ok=True)
os.environ.update(TROPFEN_SPEICHER=HOME, ANDROID_ROOT="/system"); CFG2 = os.path.join(tempfile.mkdtemp(dir=S), "cfg.json"); save_config({"hinweis_gesehen": True, "updates": "aus"}, CFG2)
GUT = {"s1_master": "Ein guter erster Teil 1", "s2_master": "und ein zweiter dazu 2", "s3_master": "der dritte Teil kommt zuletzt 3", "extra": b""}
kontakte.save("Teng", GUT["s1_master"], GUT["s2_master"], GUT["s3_master"], "", folder=os.path.join(os.path.dirname(CFG2), kontakte.DIR_NAME))
u = UI(8783, view="-", home=HOME, cfg=CFG2); pg = u.pg; fenster = lambda: pg.locator(".tkwin:not(.hidden)").last
try:
    u.seite("Laufwerke"); u.click("Neue Laufwerk-Datei…"); u.wait(900); feld = fenster().locator("input.tkentry, .tkentry input, input[type=text]")
    ort = [x for x in fenster().locator("input").evaluate_all("l => l.map(e => e.value)") if x.endswith(".tlw")]; ok(ort and ort[0].startswith(os.path.join(HOME, "Documents")), f"Vorschlag liegt dort, wo man die Datei wiederfindet {ort}")
    gr = fenster().locator("input").evaluate_all("l => l.findIndex(e => /GB$/.test(e.value))"); fenster().locator("input").nth(gr).fill("70 MB"); u.wait(200); fenster().locator("select").first.select_option(label="Teng"); u.wait(300); u.shot("ui_lw_neu"); u.click("Anlegen")
    ok(wait_for(lambda: "Wiederherstellungsschlüssel gespeichert" in pg.locator("body").inner_text(), 120), "Laufwerk-Datei angelegt"); u.wait(500); u.shot("ui_lw_wh"); print("Fenster:", pg.locator(".tkwin:not(.hidden) .tktitle").all_inner_texts())
    pg.locator(".tkwin:not(.hidden)", has_text="Wiederherstellungsschlüssel gespeichert").last.locator(".tkclose").click(); u.wait(600); u.shot("ui_lw_leer")
    u.click("Dateien hineinlegen…"); u.wait(700); fd = pg.locator("#overlay .tkfd")
    while "Documents" in fd.locator(".tkfd-path").inner_text(): fd.locator(".tkfd-bar button").first.click(); u.wait(300)
    fd.locator(".tkfd-item", has_text="urlaub.jpg").first.click(); u.wait(200); fd.locator("button", has_text="Öffnen").click()
    ok(wait_for(lambda: "hineingelegt: 1" in fenster().inner_text(), 60) and "urlaub.jpg" in fenster().inner_text(), "Datei hineingelegt und in der Liste"); u.shot("ui_lw_liste")
    eng = pg.evaluate("document.documentElement.scrollWidth <= innerWidth"); u.click("Sperren und schließen"); u.wait(500); tlw = [f for f in os.listdir(os.path.join(HOME, "Documents")) if f.endswith(".tlw")]
    d = LWD.LaufwerkDatei(os.path.join(HOME, "Documents", tlw[0])); ok(eng and d.probieren([dict(GUT, name="Teng")]) == "Teng" and b"".join(d.fs.strom(d.fs.finden("urlaub.jpg"))) == data, "gesperrt: Am PC steckt dieselbe Datei darin, nichts ragte über den Rand"); d.schliessen()
    ok(any("Wiederherstellung" in f for f in os.listdir(os.path.join(HOME, "Documents")) + os.listdir(os.path.join(HOME, "Download"))), "der Wiederherstellungsschlüssel liegt als Datei bei den Dokumenten")
finally:
    u.close(); os.environ.pop("ANDROID_ROOT"); os.environ.pop("TROPFEN_SPEICHER")
log = u.devlog(); ok(not u.errs and "Traceback" not in log, f"Laufwerk-Datei: keine Fehler {u.errs[:2]} {log[-1500:] if 'Traceback' in log else ''}")

# ======================================================================== (3.9.7) Geräte-Sync über eine Datei in einer Cloud-App; Pause bei langen Aufträgen
from tropfen.data import sync
PC, CLOUD = os.path.join(tempfile.mkdtemp(dir=S), "schluesselbuende"), tempfile.mkdtemp(dir=S); PW = "gemeinsames Sync-Passwort mit Treppe und Wolke"; kontakte.save("Anna", "Anna-S1 mit Wolke 7", "Kätzchen und Treppe 2", "drei mal Drei mit Geige", "", folder=PC)
sync.sync_once(sync.FolderTarget(CLOUD), PW, PC); os.environ["TROPFEN_DOKUMENT"] = os.path.join(CLOUD, sync.FILE_NAME)
u = UI(8784, view="-", home=HOME, cfg=CFG2); pg = u.pg
try:
    u.seite("Schlüssel"); u.click("Geräte-Sync…"); u.wait(900); t = fenster().inner_text(); wahl = fenster().locator("select").first.evaluate("s => [...s.options].map(o => o.text)")
    ok(wahl[0].startswith("Datei in einer Cloud-App") and "Vorhandene wählen…" in t and "tropfen-sync.trps" in t, f"Handy: eine Datei in Google Drive, OneDrive … als Ablageort {wahl[:2]}"); u.shot("ui_sync_cloud")
    u.click("Vorhandene wählen…"); u.wait(500); fenster().locator("input[type=password]").last.fill(PW); u.wait(200); u.click("Jetzt abgleichen")
    ok(wait_for(lambda: "Abgeglichen: 1 neu" in fenster().inner_text(), 60), "PC → Cloud-Ordner → Handy: Schlüsselbund ist da " + (re.findall("(?:Abgeglichen|Achtung)[^\n]*", fenster().inner_text()) or [""])[0]); u.shot("ui_sync_cloud_fertig")
    r = sync.sync_once(sync.FolderTarget(CLOUD), PW, PC); ok(r["neu"] == 1 and sorted(n for n, _p, _f in kontakte.list_all(PC)) == ["Anna", "Teng"], "und zurück: Der Schlüsselbund vom Handy ist am PC")
    fenster().locator("select").first.select_option(label="Eigener Sync-Server"); u.wait(300); u.click("Server auf diesem Handy…"); u.wait(500); t = fenster().inner_text()
    ok("Sync-Server auf diesem Handy" in t and "Bildschirm bleibt" in t and "HTTPS" not in t, "Handy als Sync-Server: erklärt, was dafür nötig ist"); u.click("Starten"); da = wait_for(lambda: "Der Server läuft." in fenster().inner_text(), 20); adr = re.search(r"http://[\d.]+:(\d+)/tropfen", fenster().inner_text()); u.shot("ui_sync_server")
    ok(da and adr, "Server gestartet, die Adresse steht da"); u.click("Für den Geräte-Sync benutzen"); u.wait(500); pg.locator("#overlay button", has_text="OK").click(); u.wait(300); u.click("Jetzt abgleichen")
    ok(wait_for(lambda: "Abgeglichen: 0 neu" in fenster().inner_text(), 60), "das Handy gleicht mit seinem eigenen Server ab")
finally: u.close(); os.environ.pop("TROPFEN_DOKUMENT")
log = u.devlog(); ok(not u.errs and "Traceback" not in log, f"Cloud-Datei: keine Fehler {u.errs[:2]} {log[-1500:] if 'Traceback' in log else ''}")

# ======================================================================== (3.9.7) einfache Ansicht, Kachel zum Sperren, Speicher des Handys, Protokoll
CFG4 = os.path.join(tempfile.mkdtemp(dir=S), "cfg", "einstellungen.json"); os.environ["ANDROID_ROOT"] = "/system"; os.environ["TROPFEN_SPEICHER"] = "1,0"; save_config({"hinweis_gesehen": True, "updates": "aus", "schutz_gefragt": True, "einfach": True}, CFG4)
u = UI(8785, view="-", home=HOME, cfg=CFG4); pg = u.pg; w = ".tkwin:not(.hidden)"; text = lambda: pg.locator(w).last.inner_text()
try:
    reiter = pg.locator(f"{w} .tkbtn", has_text=re.compile("^Ton$")); ok(reiter.count() == 0 or not reiter.first.is_visible(), "einfache Ansicht: Die Seite „Ton“ ist weg")
    for seite, da, weg in (("Nachricht", "Verschlüsseln", "Gültig:"), ("Dateien", "Datei verschlüsseln…", "Fehlerschutz:"), ("Laufwerke", "Laufwerk-Datei öffnen…", "BitLocker-Laufwerk"), ("Schlüssel", "Einmal-QR…", "Master S1:"), ("Einstellungen", "Ansicht:", "Zusatz-Schichten über S3:")):
        u.seite(seite); u.wait(300); t = text(); ok(da in t and weg not in t and "Alle Funktionen zeigen" in t and pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"einfache Ansicht, Seite „{seite}“"); u.shot(f"ui_einfach_{seite}")
    ok(wait_for(lambda: "Dieses Handy hat keine Bildschirmsperre" in text(), 10) and "Einstellung öffnen…" in text(), "Sicherheit: keine Bildschirmsperre → Tropfen sagt es und öffnet die Einstellung")
    u.click("Kachel „Tropfen sperren“ hinzufügen…"); u.wait(300); u.click("Kachel „Kopierter Text“ hinzufügen…"); u.wait(300); ok("Traceback" not in u.devlog(), "zwei Kacheln für die Leiste von oben"); u.click("Alle Funktionen zeigen"); u.wait(500); t = text(); ok("Zusatz-Schichten über S3:" in t and "Protokoll führen" in t and "Ton" in t and "Alle Funktionen zeigen" not in t, "zurück: alles da, gleich auf derselben Seite")
    u.seite("Ton"); u.wait(300); ok("Tempo der Ton-Datei:" in text(), "die Seite „Ton“ ist wieder da")
    # Sperrbild: deckt alles zu, steht in der Mitte, und darunter ist nichts mehr zu sehen
    u.seite("Nachricht"); u.wait(300); pg.locator(f"{w} textarea").first.fill("ganz geheim"); u.click("Sperren"); u.wait(700); u.shot("ui_gesperrt"); lage = pg.evaluate("""() => {
      const d = document.querySelector('.tk-decke'), sicht = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden'; if (!d) return null; const f = d.firstElementChild.getBoundingClientRect(), r = d.getBoundingClientRect();
      const oben = [[20, 120], [innerWidth / 2, 200], [30, innerHeight / 2], [innerWidth - 20, innerHeight - 20]].every(([x, y]) => { const e = document.elementFromPoint(x, y); return e && d.contains(e); });
      return { mitte: Math.abs(f.left + f.width / 2 - innerWidth / 2) < 3, drin: f.left >= 0 && f.right <= innerWidth && f.top >= r.top, deckt: oben, farbe: getComputedStyle(d).backgroundColor,
               offen: [...document.querySelectorAll('.tkwin:not(.hidden) textarea, .tkwin:not(.hidden) .tkbtn')].filter(e => !d.contains(e) && sicht(e)).length }; }""")
    ok(bool(lage) and lage["mitte"] and lage["drin"] and lage["deckt"] and lage["offen"] == 0 and not re.search(r"rgba\(.*, 0(\.\d+)?\)|transparent", lage["farbe"]) and "Tropfen ist gesperrt" in text() and "ganz geheim" not in text(), f"gesperrt: Das Sperrbild deckt alles zu, darunter ist nichts zu sehen {lage}")
    u.click("Entsperren"); u.wait(700); ok(pg.locator(f"{w} textarea").first.input_value() == "ganz geheim" and pg.locator(f"{w} textarea").first.is_visible() and not pg.locator(".tk-decke, .tk-verdeckt").count(), "entsperrt: alles wieder da")
finally: u.close(); os.environ.pop("ANDROID_ROOT"); os.environ.pop("TROPFEN_SPEICHER")
log = u.devlog(); ok(not u.errs and "Traceback" not in log, f"einfache Ansicht: keine Fehler {u.errs[:2]} {log[-1500:] if 'Traceback' in log else ''}")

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
