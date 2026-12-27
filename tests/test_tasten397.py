"""Tastenkürzel (gui/tasten.py), Sperren gegen Tasten und Eingabemarke (gui/wache.py), Größe und Lage des Fensters (gui/mass.py) – mit echtem Tk."""
import faulthandler; faulthandler.dump_traceback_later(170, exit=True)
import os, shutil, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="tasten397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["HOME"] = D
from tropfen.data.config import save_config, load_config
from tropfen.data import kontakte
save_config({"hinweis_gesehen": True, "updates": "aus", "sprache": "de", "ui_modus": "hell", "schutz_gefragt": True, "lw_sperren_nach": 5})
from tropfen.gui import app as A, mass, tasten
A.setup_language(); app = A.App(); app.update()
kontakte.save("Anna", "Kx7#mQ2vT9pLw4ZsR8nB", "Yb3&fH6jD1kGc5XtV7uM", "Pq9!sW2eN4rTz8LaJ6oC", "Wolke 7", folder=app._kontakt_dir())
def pump(t=0.5):
    e = time.time() + t
    while time.time() < e: app.update(); time.sleep(0.01)
app.kontakte_refresh(select="Anna"); app.kontakt_use(); pump(1)
n = fehl = 0
def ok(c, was):
    global n, fehl
    n += 1; fehl += not c; print(("PASS " if c else "FAIL ") + was, flush=True)
rufe = []
for m in ("on_encode", "on_decode", "paste_decrypt", "copy_out", "file_encrypt", "folder_encrypt", "file_decrypt", "pruefen_open", "bund_neu", "laufwerke_sperren", "show_help"):
    setattr(app, m, lambda m=m: rufe.append(m))
def druecke(folge, w=None):
    rufe.clear(); w = w or app.input; app.lift(); app.focus_force(); w.focus_force(); app.update(); w.event_generate(folge); app.update(); return list(rufe)
app.input.insert("1.0", "eins zwei drei"); app.input.mark_set("insert", "1.0")
for folge, soll in (("<Control-Return>", "on_encode"), ("<Control-Shift-Return>", "on_decode"), ("<Control-Shift-V>", "paste_decrypt"), ("<Control-Shift-C>", "copy_out"), ("<Control-e>", "file_encrypt"),
                    ("<Control-Shift-E>", "folder_encrypt"), ("<Control-d>", "file_decrypt"), ("<Control-p>", "pruefen_open"), ("<Control-n>", "bund_neu"), ("<Control-Shift-L>", "laufwerke_sperren"), ("<F1>", "show_help")):
    r = druecke(folge); ok(r == [soll], f"{folge} im Textfeld: {r}")
ok(app.input.get("1.0", "end-1c") == "eins zwei drei", "der Text im Feld ist unverändert (kein Zeichen gelöscht)")
ok(druecke("<Control-e>", app.output) == ["file_encrypt"], "auch im Ergebnisfeld"); ok(druecke("<Control-e>", app.kontakt_box) == ["file_encrypt"], "auch in der Auswahl")
for i, s in enumerate(tasten.SEITEN, 1): druecke(f"<Control-Key-{i}>"); ok(app.reiter.offen == s, f"Strg+{i}: Seite {s}")
app.reiter.zeige("text"); app.input.focus_force(); app.input.tag_remove("sel", "1.0", "end"); app.input.tag_add("sel", "1.0", "1.4"); app.update(); app.input.event_generate("<<Copy>>"); app.update(); ok(app.clipboard_get() == "eins", "Kopieren im Textfeld geht wie immer")
app._busy_flag = True; ok(druecke("<Control-e>") == [] and "Bitte warten" in app.status.get() and druecke("<Control-n>") == ["bund_neu"], "während eines Auftrags: Meldung statt zweitem Auftrag"); app._busy_flag = False
t = A.B.Fenster(app, "Test"); e = A.ttk.Entry(t.innen); e.pack(); pump(); ok(druecke("<Control-e>", e) == [] and druecke("<F1>", e) == ["show_help"], "in anderen Fenstern nur Hilfe und Sperren"); t.destroy(); pump(0.2)
druecke("<Control-l>"); pump(); ok(app.wache.zu, "Strg+L sperrt"); ok(all(druecke(f) == [] for f in ("<Control-e>", "<Control-n>", "<F1>", "<Control-Shift-V>")), "gesperrt: kein Kürzel tut etwas")
druecke("<Control-Key-2>"); ok(app.reiter.offen == "text" and app.wache.zu, "gesperrt: auch kein Seitenwechsel")
app.input.focus_force(); pump(0.3); ok(app.focus_get() is app.wache.knopf, f"gesperrt: die Eingabemarke springt zurück auf „Entsperren“ ({app.focus_get()})")
app.wache.knopf.event_generate("<Tab>"); pump(0.3); ok(app.focus_get() is app.wache.knopf, "gesperrt: auch mit der Tabulatortaste kommt man nicht in verdeckte Felder")
app.wache.entsperren(); pump(); ok(not app.wache.zu and druecke("<Control-e>") == ["file_encrypt"], "entsperrt: alles geht wieder")
app.geometry("840x600+60+40"); pump(0.6)                      # passt auch auf den kleinen Bildschirm der Windows-Prüfung (1024 × 768)
save_config(dict(load_config(), lw_sperren_nach=30)); app._on_close(); c = load_config(); ok(c.get("geometry", "").startswith("840x600") and c["lw_sperren_nach"] == 30, "beim Schließen gemerkt; die Werte des Fensters „Laufwerke“ bleiben")
app = A.App(); pump(0.6); ok((app.winfo_width(), app.winfo_height()) == (840, 600), f"nächstes Mal wieder so groß: {app.geometry()}")
for text, soll in (("3000x2500+0+0", None), ("900x700+5000+5000", None), ("900x700-4000+10", None), ("quatsch", False), ("", False), ("50x50+10+10", None)):
    r = mass.wieder(app, text); pump(0.3); x, y, b, h = app.winfo_x(), app.winfo_y(), app.winfo_width(), app.winfo_height(); s = app.winfo_screenwidth(), app.winfo_screenheight()
    ok((r is not False) == (soll is None) and x >= -10 and y >= 0 and x + b <= s[0] + 10 and y + h <= s[1] and b >= 560 and h >= 440, f"„{text}“ → {app.geometry()} auf {s}")
app.destroy(); shutil.rmtree(D, ignore_errors=True)
print(f"\n{fehl} FEHLER" if fehl else f"\nALLE {n} OK"); sys.stdout.flush(); os._exit(1 if fehl else 0)
