"""Gespeicherte Schlüsselbunde (3.8.6): speichern unter Namen, einsetzen, ersetzen, löschen, bleiben über einen
   Neustart erhalten (neue App-Instanz liest sie wieder und setzt den zuletzt benutzten ein), Namen-Prüfung,
   Dateien im normalen Schlüsselbund-Format, nie in der Einstellungsdatei.
   Aufruf: python3 test_kontakte386.py .."""
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_tk")); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
D = tempfile.mkdtemp(prefix="tropfen_kt_")
CFG = os.path.join(D, "cfg", "einstellungen.json")
os.environ["TROPFEN_CONFIG"] = CFG; os.environ["HOME"] = D
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
from tkinter import messagebox, simpledialog
from tropfen.data import kontakte
from tropfen.data import tresor; tresor.konto_dienst = lambda: None      # die Frage „Schlüsselbunde schützen?“ prüft test_tresor397.py
fails = 0


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name, flush=True)
    if not c: fails += 1


simpledialog.askstring = lambda *a, **k: simpledialog.NEXT.pop(0)
simpledialog.NEXT = []
app = N.App(); app.after = lambda ms, fn: None
ok(app.kontakt_box.kw.get("values") == [] and "noch keine" in app.kontakt_txt.get(), "am Anfang: keine gespeicherten Schlüsselbunde")
# (3.9.7, E4) der Fingerabdruck kommt aus der langsamen Ableitung und wird sonst im Hintergrund (after) berechnet – hier
# ist after() abgeschaltet, also vorab rechnen: danach zeigt das Fenster ihn sofort (Zwischenspeicher)
N.bundle_fingerprint("Anna-S1-xyz", "Anna-S2-xyz", "Anna-S3-xyz", N.parse_extra("anna-zusatz"))
N.bundle_fingerprint("Ben-S1", "Ben-S2", "Ben-S3", None)
app.master1.set("Anna-S1-xyz"); app.master2.set("Anna-S2-xyz"); app.master3.set("Anna-S3-xyz"); app.extra3.set("anna-zusatz")
fp_anna = app.fingerprint.get()
ok(not fp_anna.endswith("…") and N.bundle_pruefwert("Anna-S1-xyz", "Anna-S2-xyz", "Anna-S3-xyz", N.parse_extra("anna-zusatz"))
   not in fp_anna, "Fingerabdruck (langsam, aus dem Zwischenspeicher) – nie der schnelle Prüfwert")
simpledialog.NEXT = ["  Anna  "]; app.kontakt_save()
app.master1.set("Ben-S1"); app.master2.set("Ben-S2"); app.master3.set("Ben-S3"); app.extra3.set("")
fp_ben = app.fingerprint.get()
simpledialog.NEXT = ["Ben"]; app.kontakt_save()
vals = app.kontakt_box.kw.get("values")
ok([kontakte.name_from_label(v) for v in vals] == ["Anna", "Ben"] and fp_anna.split(": ")[1] in vals[0],
   f"zwei Personen gespeichert, mit Fingerabdruck: {vals}")
app.kontakt.set(vals[0]); app.kontakt_use()
ok(app.master2.get() == "Anna-S2-xyz" and app.extra3.get() == "anna-zusatz" and app.fingerprint.get() == fp_anna,
   "„Anna“ einsetzen: S1/S2/S3 und Zusatzschlüssel von Anna")
app.save_settings()
raw = open(CFG, encoding="utf-8").read()
ok("Anna-S2" not in raw and json.loads(raw)["werte"].get("bund_name") == "Anna",
   "Einstellungsdatei: nur der Name des zuletzt benutzten, KEINE Geheimnisse")
# Neustart
app2 = N.App(); app2.after = lambda ms, fn: None
ok(len(app2.kontakt_box.kw.get("values")) == 2 and app2.master2.get() == "Anna-S2-xyz" and app2.fingerprint.get() == fp_anna,
   "nach dem Beenden und Neustart: beide da, der zuletzt benutzte (Anna) ist wieder eingesetzt")
# Text mit Ben verschlüsseln, mit Ben entschlüsseln
app2.kontakt.set([v for v in app2.kontakt_box.kw.get("values") if v.startswith("Ben")][0]); app2.kontakt_use()
ok(app2.master1.get() == "Ben-S1" and app2.fingerprint.get() == fp_ben, "„Ben“ auswählen: Bens Schlüsselbund")
# Ersetzen mit Rückfrage
app2.master2.set("Ben-S2-neu")
messagebox.ANSWER["yesno"] = False
simpledialog.NEXT = ["ben"]; app2.kontakt_save()
d, _w = kontakte.load("Ben", app2._kontakt_dir())
ok(d["s2_master"] == "Ben-S2", "gleicher Name (auch anders geschrieben), Rückfrage „Nein“: nichts ersetzt")
messagebox.ANSWER["yesno"] = True
simpledialog.NEXT = ["ben"]; app2.kontakt_save()
d, _w = kontakte.load("Ben", app2._kontakt_dir())
ok(d["s2_master"] == "Ben-S2-neu" and len(kontakte.list_all(app2._kontakt_dir())) == 2, "Rückfrage „Ja“: ersetzt, keine Doppelung")
# Namen-Prüfung
n = len(messagebox.LOG)
simpledialog.NEXT = ["   "]; app2.kontakt_save()
ok(len(messagebox.LOG) > n and "Namen" in messagebox.LOG[-1][2], "leerer Name: klare Meldung")
simpledialog.NEXT = [None]; app2.kontakt_save()
ok(len(kontakte.list_all(app2._kontakt_dir())) == 2, "Abbrechen: nichts gespeichert")
# Dateiformat
p = kontakte.list_all(app2._kontakt_dir())[0][2]
d2, w2, how = N.bundle_load(p, 1000, 750, 2500)
ok(d2["s1_master"] == "Anna-S1-xyz" and w2 is None, "jede Datei ist ein normaler Schlüsselbund (auch mit „Schlüsselbund laden…“)")
# Löschen
app2.kontakt.set([v for v in app2.kontakt_box.kw.get("values") if v.startswith("Anna")][0])
app2.kontakt_delete()
ok([kontakte.name_from_label(v) for v in app2.kontakt_box.kw.get("values")] == ["Ben"] and not os.path.exists(p),
   "„Löschen…“ (mit Rückfrage): Anna ist weg, Datei gelöscht")
# kaputte Datei wird übersprungen
with open(os.path.join(app2._kontakt_dir(), "kaputt.json"), "w") as f: f.write("{kein json")
ok([n for n, _f, _p in kontakte.list_all(app2._kontakt_dir())] == ["Ben"], "kaputte Datei im Ordner: übersprungen, kein Absturz")
app2.kontakte_refresh()
ok("nicht lesbar" in app2.kontakt_txt.get() and "kaputt.json" in app2.kontakt_txt.get(),
   f"(3.9.7) … aber nicht still: das Fenster nennt sie ({app2.kontakt_txt.get()[:70]}…)")
os.remove(os.path.join(app2._kontakt_dir(), "kaputt.json"))
# (3.9.7, Grok C-30) veränderte Datei: nur nach „Ja“ einsetzen
bp = kontakte.list_all(app2._kontakt_dir())[0][2]
bt = open(bp, encoding="utf-8").read().replace("Ben-S2-neu", "Ben-S2-falsch")       # erst lesen, dann schreiben
open(bp, "w", encoding="utf-8").write(bt)
app2.master2.set("vorher")
messagebox.ANSWER["yesno"] = False
n = len(messagebox.LOG)
app2.kontakte_refresh(); app2.kontakt.set(app2.kontakt_box.kw.get("values")[0]); app2.kontakt_use()
ok(app2.master2.get() == "vorher" and len(messagebox.LOG) > n and messagebox.LOG[-1][0] == "ask" and "Prüfsumme" in messagebox.LOG[-1][2],
   "C3: veränderter Schlüsselbund, Rückfrage „Nein“: nichts eingesetzt")
messagebox.ANSWER["yesno"] = True
app2.kontakt_use()
ok(app2.master2.get() == "Ben-S2-falsch", "C3: Rückfrage „Ja“: trotzdem eingesetzt (bewusste Entscheidung)")
print(f"\nGespeicherte Schlüsselbunde: {'ALLE OK' if not fails else f'{fails} FEHLER'}")
sys.exit(1 if fails else 0)
