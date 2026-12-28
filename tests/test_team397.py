"""(3.9.7) Punkte aus der Prüfung von GPT: kein altes Ergebnis nach einem Fehler, ehrliches Kopieren, klare Knöpfe für Ordner, nichts still
überschreiben, begrenzte Rechenarbeit bei fremden Tresoren, Aufnahmen nur einmal lesen, Frage zum Sprachwechsel in der neuen Sprache."""
import json, os, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); sys.path.append(os.path.join(ROOT, "tests", "stubs_full"))
D = tempfile.mkdtemp(prefix="tropfen-team397-")
os.environ.update(HOME=D, USERPROFILE=D, TROPFEN_CONFIG=os.path.join(D, "cfg", "einstellungen.json"), TROPFEN_NO_UPDATE="1", PYTHONUTF8="1")
import atexit, shutil
atexit.register(shutil.rmtree, D, True)
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
def fehler(f):
    try: f(); return ""
    except Exception as e: return str(e)

# ------------------------------------------------------------------ ohne Fenster
from tropfen import i18n
from tropfen.data import fileio, sync as S, tresor as T
from tropfen.app import jobs
from tropfen.audio import bfsk, wavio
frage = "Tropfen jetzt neu starten, damit die Sprache wechselt?"
s = [i18n.in_sprache(frage, c) for c in ("de", "en", "zh", "ja", "xx")]
ok(s[0] == frage and s[1].startswith("Restart Tropfen") and "重新启动" in s[2] and "再起動" in s[3] and s[4] == s[1] and all("\n" not in x for x in s), "Sprachwechsel: ein Satz, in der neuen Sprache")
p = os.path.join(D, "geheim.json"); alt = fileio.privat_machen
ok(fileio.write_private_file(p, b"x") is True and os.stat(p).st_mode & 0o77 == 0 if os.name != "nt" else fileio.write_private_file(p, b"x") in (True, False), "Schlüsseldatei: nur für den eigenen Benutzer")
fileio.privat_machen = lambda *a, **k: False
ok(fileio.write_private_file(p, b"y") is False and open(p, "rb").read() == b"y", "Laufwerk ohne Rechte (FAT-Stick): gespeichert, aber gemeldet")
fileio.privat_machen = alt
# Aufnahme: einmal lesen und umrechnen
w = os.path.join(D, "ton.wav"); open(w, "wb").write(bfsk.binary_to_wav("0110" * 40, 48000, 1000, 750.0, 2500.0)); n = [0]; echt = wavio._wav_parse
def zaehl(pfad): n[0] += 1; return echt(pfad)
wavio._wav_parse = zaehl
art, (kand, _info, _rep) = jobs.load_audio_message(w, True, 1000, 750.0, 2500.0)
wavio._wav_parse = echt
ok(art == "bfsk" and any("0110" * 40 in b for _l, b, _k in kand) and n[0] == 1, f"Ton-Datei wird einmal gelesen statt dreimal ({n[0]}×)")
# Tresor: höchstens ein Schloss je Art, begrenzte Rechenarbeit
d = os.path.join(D, "tresor"); os.makedirs(d); T.einrichten(d, passwort="treppe-wolke-geige-salz-mond")
o = json.load(open(os.path.join(d, T.NAME))); T.sperren(d)
def mit(x):
    open(os.path.join(d, T.NAME), "w").write(json.dumps(x)); t = time.time(); return fehler(lambda: T.oeffnen("falsch", d)), time.time() - t
a, za = mit(dict(o, schloesser=o["schloesser"] * 50)); b, zb = mit(dict(o, schloesser=[dict(o["schloesser"][0], t=6, m=512 << 10)]))
ok("beschädigt" in a and "beschädigt" in b and max(za, zb) < 1, f"fremde tresor.json mit 50 Schlössern oder riesiger Rechenarbeit: sofort abgelehnt ({max(za, zb):.2f} s)")
# Sync-Ordner: zu große Datei wird nicht erst ganz gelesen
q = os.path.join(D, "sync"); os.makedirs(q); z = S.FolderTarget(q); open(os.path.join(q, S.FILE_NAME), "wb").write(b"gut")
with open(os.path.join(q, "Kopie von " + S.FILE_NAME), "wb") as f: f.truncate(S.MAX_BLOB + 1)
ok([x for x in z.read()] == [b"gut"], "Sync-Ordner: zu große Datei wird übergangen")

# ------------------------------------------------------------------ Kommandozeile: nichts still überschreiben
q = os.path.join(D, "brief.txt"); open(q, "w").write("Hallo"); og = os.path.join(D, "Ordner"); os.makedirs(og); open(os.path.join(og, "a.txt"), "w").write("a")
def cli(*a): return subprocess.run([sys.executable, "-m", "tropfen.cli", *a, "--unsicher", "--master1", "m1", "--master2", "m2", "--master3", "m3"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                                   env=dict(os.environ, PYTHONPATH=os.pathsep.join(x for x in (os.environ.get("PYTHONPATH"), os.path.join(ROOT, "tests", "stubs_full")) if x)))
da = os.path.join(D, "da.trpf"); open(da, "wb").write(b"wichtig"); voll = os.path.join(D, "voll"); os.makedirs(voll); open(os.path.join(voll, "alt.txt"), "w").write("alt")
r = [cli("datei-verschluesseln", q, "--ziel", da), cli("ordner-verschluesseln", og, "--ziel", da), cli("ordner-verschluesseln", og, "--einzeln", "--ziel", voll)]
ok(all(x.returncode for x in r) and open(da, "rb").read() == b"wichtig" and os.listdir(voll) == ["alt.txt"] and all("gibt es schon" in x.stderr for x in r[:2]) and "liegt schon etwas" in r[2].stderr,
   "Kommandozeile: vorhandene Ziele bleiben, mit klarer Meldung" + "".join(" | " + x.stderr[-160:] for x in r if not x.returncode))
r = cli("datei-verschluesseln", q, "--ziel", da, "--ueberschreiben"); r2 = cli("datei-entschluesseln", da, "--ziel", q)
ok(r.returncode == 0 and open(da, "rb").read(4) == b"TRPF" and r2.returncode and open(q).read() == "Hallo", "… mit --ueberschreiben ersetzt; beim Entschlüsseln gilt dasselbe" + (r.stderr[-300:] if r.returncode else ""))

# ------------------------------------------------------------------ mit Fenster
try:
    import tkinter as tk; tk.Tk().destroy()
except Exception as e:
    print("Oberfläche: hier nicht möglich –", e); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
from tkinter import filedialog, messagebox, ttk
fragen, antwort = [], [False]
for k in ("showinfo", "showwarning", "showerror"): setattr(messagebox, k, lambda *a, _k=k, **kw: fragen.append((_k, *a)) or "ok")
messagebox.askyesno = lambda *a, **k: fragen.append(("askyesno", *a)) or antwort[0]
from tropfen.gui import app as A, bausteine as B
B.fehler = lambda _a, titel, satz, kapitel=None, eltern=None: messagebox.showerror(titel, satz)      # das echte Fenster wartet auf einen Klick
app = A.App(); app.geometry("1100x800+0+0"); app.update()
def fertig(sek=90):
    e = time.time() + sek
    while app._busy_flag and time.time() < e: app.update(); time.sleep(0.02)
    app.update()
aus = lambda: app.output.get("1.0", "end-1c")
app.master1.set("t-eins"); app.master2.set("t-zwei"); app.master3.set("t-drei"); app.until.set(2)
app._set_text(app.input, "Hallo Anna"); app.on_encode(); fertig(); code = aus(); ok(len(code) > 20, "verschlüsselt")
app._set_text(app.input, ""); app.on_encode(); fertig(); ok(aus() == "", "nächster Versuch misslingt: das alte Ergebnis steht nicht mehr da")
app._set_text(app.input, code); app.on_decode(); fertig(); ok(aus() == "Hallo Anna", "entschlüsselt")
app._set_text(app.input, code[:-9] + "aaaaaaaaa"); app.on_decode(); fertig(); ok(aus() == "", "Entschlüsseln misslingt: ebenso")
# Kopieren
app._set_text(app.output, "Ergebnis"); app.copy_out(); ok(app.clipboard_get() == "Ergebnis" and app.status_var.get() == "Ergebnis kopiert." if hasattr(app, "status_var") else app.clipboard_get() == "Ergebnis", "kopiert")
app.clipboard_append = lambda *a, **k: (_ for _ in ()).throw(tk.TclError("clipboard besetzt"))
t0 = time.time(); ok(B.kopieren(app, "x") is False and time.time() - t0 < 2, "Zwischenablage belegt: mehrmals versucht, dann ehrlich „ging nicht“"); del app.clipboard_append
# Sprachwechsel
app.ui_lang.set("日本語"); fragen.clear(); app._lang_set(); ok(len(fragen) == 1 and "再起動" in fragen[0][2] and "\n" not in fragen[0][2], f"Frage zum Sprachwechsel: {fragen[-1][2] if fragen else '–'}")
app._config["sprache"] = "auto"
# Ordner: zwei Knöpfe statt Ja/Nein
def druecke(name):
    def los():
        for w in app.winfo_children():
            if isinstance(w, tk.Toplevel) and w.winfo_viewable():
                for k in alle(w):
                    if isinstance(k, ttk.Button) and str(k.cget("text")).startswith(name): k.invoke(); return
        app.after(80, los)
    app.after(80, los)
def alle(w):
    for k in w.winfo_children(): yield k; yield from alle(k)
druecke("Jede Datei einzeln"); e1 = app._ordner_wie("Fotos", og); druecke("Als eine Datei"); e2 = app._ordner_wie("Fotos", og); druecke("Abbrechen"); e3 = app._ordner_wie("Fotos", og)
ok((e1, e2, e3) == ("einzeln", "strom", None), f"„Ordner verschlüsseln“ fragt mit klaren Knöpfen {(e1, e2, e3)}")
ziel = os.path.join(D, "Ziel"); os.makedirs(ziel); filedialog.askdirectory = lambda *a, **k: ziel
app.folder_encrypt(og, "einzeln"); fertig(); app.folder_encrypt(og, "einzeln"); fertig()
ok(sorted(os.listdir(ziel)) == ["Ordner (verschlüsselt)", "Ordner (verschlüsselt) (2)"] and os.path.exists(os.path.join(ziel, "Ordner (verschlüsselt)", "a.txt.trpf")), f"einzeln: immer ein neuer Ordner {sorted(os.listdir(ziel))}")
# ein Programm schreibt währenddessen weiter
from tropfen.core import folder as F
plan = F.plan
def plan2(x):
    p = plan(x); open(os.path.join(og, "a.txt"), "a").write("neu"); return p
F.plan = plan2; filedialog.asksaveasfilename = lambda *a, **k: os.path.join(D, "strom.trpf"); fragen.clear(); app.folder_encrypt(og, "strom"); fertig(); F.plan = plan
ok(os.path.exists(os.path.join(D, "strom.trpf")) and fragen and fragen[-1][0] == "showwarning" and "a.txt" in fragen[-1][2], "Datei wächst währenddessen: fertig, aber mit Hinweis, welche")
app.destroy()
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.stdout.flush(); os._exit(1 if fails else 0)
