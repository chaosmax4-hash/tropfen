"""Tropfen 3.8 für Android – Prüfungen ohne Android-Gerät:
   1. ML-KEM-768 in reinem Python (Ersatz für Android, cryptography 42) gegen OpenSSL/cryptography: gleiche Schlüssel
      aus demselben Seed, Kapseln in beide Richtungen, implizite Zurückweisung, Eingangsprüfung.
   2. Rückfall in linkkeys, wenn cryptography kein ML-KEM hat (Schlüsseltausch bleibt Post-Quanten-geschützt).
   3. tkweb (tkinter-Ersatz der App): Text-Indizes wie Tk, Variablen, Geometrie, Dialoge; die komplette
      Tropfen-Oberfläche (Hauptfenster mit Live-Leiste, Hilfe, Live-Funk, Kanaltest) wird damit ohne Fehler aufgebaut.
   Aufruf: python test_android37.py <Tropfen-Ordner> [<android-Ordner>]"""
import importlib, json, os, re, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."))
ANDROID = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "android"))
PYDIR = os.path.join(ANDROID, "app", "src", "main", "python")
sys.path.insert(0, ROOT)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
import tempfile
os.environ.setdefault("TROPFEN_CONFIG", os.path.join(tempfile.mkdtemp(prefix="tropfen37_"), "einstellungen.json"))

fails = 0
T0 = time.time()


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c: fails += 1


# ---------------------------------------------------------------- 1. ML-KEM-768 in Python
from tropfen.core import mlkem_py as P
try:
    from cryptography.hazmat.primitives.asymmetric import mlkem as C
    C.MLKEM768PrivateKey.generate()
except Exception:
    C = None
if C is None:
    print("HINWEIS: cryptography ohne ML-KEM – Kreuzprüfung übersprungen (nur Eigenprüfung)")
good = True
for trial in range(16):
    seed = os.urandom(64)
    psk = P.MLKEM768PrivateKey.from_seed_bytes(seed)
    pek = psk.public_key().public_bytes_raw()
    ss, ct = P.MLKEM768PublicKey.from_public_bytes(pek).encapsulate()
    good &= psk.decapsulate(ct) == ss and len(pek) == 1184 and len(ct) == 1088 and len(ss) == 32
    if C is not None:
        csk = C.MLKEM768PrivateKey.from_seed_bytes(seed)
        good &= csk.public_key().public_bytes_raw() == pek
        ss2, ct2 = C.MLKEM768PublicKey.from_public_bytes(pek).encapsulate()
        good &= psk.decapsulate(ct2) == ss2
        good &= csk.decapsulate(ct) == ss
        bad = bytearray(ct); bad[(trial * 97) % len(bad)] ^= 1 << (trial % 8); bad = bytes(bad)
        good &= csk.decapsulate(bad) == psk.decapsulate(bad) != ss
ok(good, "ML-KEM-768 (Python): Seed -> gleicher Schlüssel, Kapseln in beide Richtungen, implizite Zurückweisung"
   + ("" if C is None else " – identisch zu OpenSSL"))
ek = bytearray(pek); ek[0] = 0xFF; ek[1] |= 0x0F
try:
    P.MLKEM768PublicKey.from_public_bytes(bytes(ek)); ok(False, "ungültiger Kapselschlüssel abgelehnt")
except ValueError:
    ok(True, "ungültiger Kapselschlüssel (Koeffizient ≥ q) abgelehnt")
for bad_len in (b"", b"x" * 1183, b"x" * 1185):
    try:
        P.MLKEM768PublicKey.from_public_bytes(bad_len); ok(False, f"Länge {len(bad_len)} abgelehnt")
    except ValueError:
        pass
try:
    psk.decapsulate(b"\0" * 1087); ok(False, "zu kurze Kapsel abgelehnt")
except ValueError:
    ok(True, "falsche Längen (Schlüssel 0/1183/1185, Kapsel 1087) abgelehnt")
t = time.time()
for _ in range(5):
    k = P.MLKEM768PrivateKey.generate(); s1, c1 = P.MLKEM768PublicKey.from_public_bytes(k.public_key().public_bytes_raw()).encapsulate()
    assert k.decapsulate(c1) == s1
ok(True, f"Geschwindigkeit: Schlüssel + Kapsel + Öffnen ≈ {(time.time() - t) / 5 * 1000:.0f} ms")

# ---------------------------------------------------------------- 2. linkkeys ohne ML-KEM in cryptography
import builtins
real_import = builtins.__import__


def no_mlkem(name, globals=None, locals=None, fromlist=(), level=0):
    if name.startswith("cryptography.hazmat.primitives.asymmetric") and fromlist and "mlkem" in fromlist:
        raise ImportError("kein ML-KEM (Test)")
    return real_import(name, globals, locals, fromlist, level)


import tropfen.core.linkkeys as LK
builtins.__import__ = no_mlkem
try:
    LK2 = importlib.reload(LK)
    ok(LK2.HAS_KEM and LK2.KEM_BACKEND == "Python" and LK2.KEX_HINT == "",
       f"linkkeys ohne ML-KEM in cryptography: Rückfall auf Python ({LK2.KEM_BACKEND})")
    sk, ekk = LK2.kem_new()
    ss, ct = LK2.kem_encaps(ekk)
    ok(LK2.kem_decaps(sk, ct) == ss, "kem_new/kem_encaps/kem_decaps über den Python-Rückfall")
finally:
    builtins.__import__ = real_import
    importlib.reload(LK)

# ---------------------------------------------------------------- 3. tkweb
if not os.path.isdir(PYDIR):
    print(f"HINWEIS: {PYDIR} fehlt – tkweb-Prüfungen übersprungen")
else:
    sys.path.insert(0, PYDIR)
    for m in [m for m in sys.modules if m == "tkinter" or m.startswith("tkinter.")]: del sys.modules[m]
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog, simpledialog
    import tkweb
    from tkweb.core import RT
    ok(tk.Tk.__module__ == "tkweb.widgets", "tkinter kommt aus tkweb")
    # (3.9.7) Jede Tk-Methode, die das Programm irgendwo aufruft, muss es auch am Handy geben (sonst öffnet dort ein Fenster nicht –
    # so gefunden: Treeview.yview in „Dateien prüfen“). Verglichen wird mit dem echten tkinter dieses Rechners.
    KLASSEN = ("tk.Tk tk.Toplevel tk.Text tk.Canvas tk.Listbox tk.Menu tk.Label tk.Frame ttk.Frame ttk.Label ttk.Button ttk.Entry ttk.Combobox ttk.Checkbutton "
               "ttk.Radiobutton ttk.Treeview ttk.Scrollbar ttk.Progressbar ttk.Separator ttk.Style ttk.LabelFrame").split()
    echt = subprocess.run([sys.executable, "-c", "import json, tkinter as tk; from tkinter import ttk\nprint(json.dumps({k: dir(eval(k)) for k in %r}))" % (KLASSEN,)],
                          capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
    if echt.returncode: print("HINWEIS: kein echtes tkinter hier – Methoden-Vergleich übersprungen")
    else:
        gui = "\n".join(open(os.path.join(ROOT, "tropfen", "gui", f), encoding="utf-8").read() for f in os.listdir(os.path.join(ROOT, "tropfen", "gui")) if f.endswith(".py"))
        benutzt = set(re.findall(r"\.([a-z_]+)\(", gui)) | set(re.findall(r"command=[\w.]+\.([a-z_]+)", gui))
        # gleiche Namen anderer Dinge (send = Senden, info = Hinweis, bbox/itemconfigure nur auf Zeichenflächen, index nur bei Text)
        fehlt = {k: sorted(n for n in namen if n in benutzt and not hasattr(eval(k), n) and n not in ("send", "info", "bbox", "itemconfigure", "index", "insert"))
                 for k, namen in json.loads(echt.stdout).items()}
        ok(not any(fehlt.values()), f"alle {len(benutzt)} im Programm benutzten Aufrufe gibt es auch am Handy {({k: v for k, v in fehlt.items() if v})}")

    class Rec:
        def __init__(self): self.msgs = []
        def send(self, text): self.msgs.append(json.loads(text))
        def ops(self, kind=None):
            return [o for m in self.msgs for o in m["ops"] if kind is None or o["op"] == kind]
    rec = Rec(); tkweb.set_transport(rec)
    root = tk.Tk()
    tkweb.post('{"t":"hello","w":412,"h":900}'); tkweb.step(0)
    # Text-Indizes (Tk-Semantik)
    t = tk.Text(root)
    t.insert("1.0", "Hallo\nWelt\n")
    ok(t.get("1.0", "end") == "Hallo\nWelt\n\n" and t.get("1.0", "end-1c") == "Hallo\nWelt\n" and t.index("end") == "4.0"
       and t.index("end-1c") == "3.0", "Text: get/index wie Tk (abschließender Zeilenumbruch, end, end-1c)")
    ok(t.get("2.0", "2.end") == "Welt" and t.get("1.0 lineend") == "\n" and t.index("1.2+3c") == "1.5"
       and t.index("2.0-1c") == "1.5" and t.index("1.0+1l") == "2.0" and t.index("99.0") == "4.0",
       "Text: Zeile.Spalte, lineend, +Nc/-Nc, +1l, Zeile hinter dem Ende")
    t.delete("1.0", "end"); ok(t.get("1.0", "end") == "\n", "Text: alles löschen lässt den Zeilenumbruch stehen")
    t.insert("end", "A", ("x",)); t.insert("end", "B"); t.insert("end", "C", "y z")
    ok(t.tag_ranges("x") == ("1.0", "1.1") and t.tag_names("1.2") == ("y", "z") and not t.tag_names("1.1"),
       "Text: Tags beim Einfügen (ausdrücklich, Liste als Zeichenkette)")
    t.insert("1.1", "-")
    ok(t.get("1.0", "end-1c") == "A-BC" and t.tag_ranges("y") == ("1.3", "1.4"), "Text: Tags verschieben sich mit")
    t.configure(state="disabled"); t.insert("end", "nicht"); t.delete("1.0", "end")
    ok(t.get("1.0", "end-1c") == "A-BC", "Text: im Zustand disabled ändern insert/delete nichts (wie Tk)")
    runs = t._runs()
    ok("".join(r[0] for r in runs) == "A-BC" and runs[0] == ["A", "x"], f"Text: Abschnitte für die Anzeige {runs}")
    # Variablen
    v = tk.StringVar(value="a"); seen = []
    v.trace_add("write", lambda *a: seen.append(v.get()))
    e = ttk.Entry(root, textvariable=v); v.set("b")
    ok(seen == ["b"] and e.get() == "b", "StringVar: trace_add und Entry-Bindung")
    iv = tk.IntVar(value=3); iv.set("7")
    ok(iv.get() == 7 and tk.BooleanVar(value="1").get() is True, "IntVar/BooleanVar wandeln wie Tk um")
    try:
        tk.IntVar(value="x").get(); ok(False, "IntVar mit Text -> TclError")
    except tk.TclError:
        ok(True, "IntVar mit Text -> TclError")
    # Eingaben aus der Oberfläche
    e._client_event({"k": "input", "v": "neu", "seq": 1})
    cb = tk.BooleanVar(value=False); hits = []
    c = ttk.Checkbutton(root, variable=cb, command=lambda: hits.append(cb.get()))
    c._client_event({"k": "check", "v": True})
    rv = tk.StringVar(value="a"); r1 = ttk.Radiobutton(root, variable=rv, value="b")
    r1._client_event({"k": "radio"})
    combo = ttk.Combobox(root, values=["x", "y"], state="readonly"); sel = []
    combo.bind("<<ComboboxSelected>>", lambda ev: sel.append(combo.get()))
    combo._client_event({"k": "select", "v": "y", "seq": 1})
    ok(v.get() == "neu" and hits == [True] and rv.get() == "b" and sel == ["y"] and combo.current() == 1,
       "Eingaben der Oberfläche: Entry, Checkbutton, Radiobutton, Combobox (mit Ereignis)")
    b = ttk.Button(root, text="X", command=lambda: hits.append("knopf")); b.configure(state="disabled")
    b._client_event({"k": "invoke"}); b.configure(state="normal"); b._client_event({"k": "invoke"})
    ok(hits[-1] == "knopf" and hits.count("knopf") == 1 and str(b.cget("state")) == "normal",
       "Button: gesperrt kein Aufruf, entsperrt ein Aufruf")
    # Geometrie und Abgleich
    f = ttk.Frame(root); f.pack(fill="x"); l1 = ttk.Label(f, text="a"); l1.pack(side="left"); l2 = ttk.Label(f, text="b")
    l2.pack(side="right"); g = ttk.Frame(root); g.pack(); w = ttk.Label(g, text="z"); w.grid(row=1, column=2, sticky="ew")
    g.columnconfigure(2, weight=1)
    tkweb.step(0)
    st = [o for o in rec.ops("w") if o["id"] == f._id][-1]
    gs = [o for o in rec.ops("w") if o["id"] == g._id][-1]
    ok(st["pack"] == [l1._id, l2._id] and gs["gc"]["2"]["weight"] == 1 and w.grid_info()["sticky"] == "ew",
       "pack-Reihenfolge, grid-Spalten und sticky werden übertragen")
    l1.pack_forget(); w.grid_remove(); w.grid()
    ok(not l1.winfo_ismapped() and w.grid_info()["row"] == 1, "pack_forget, grid_remove + grid() stellt Position wieder her")
    # Dialoge (Antwort kommt aus einem anderen Faden wie aus der WebView)
    def answer(r):
        for _ in range(6000):                                # bis zu einer Minute: auf einem vollen Rechner kommt die Frage später
            time.sleep(0.01)
            d = [o for o in rec.ops("dlg")]
            if d: tkweb.post(json.dumps({"t": "dialog", "did": d[-1]["did"], "r": r})); return
    rec.msgs.clear(); threading.Thread(target=answer, args=("yes",)).start()
    ok(messagebox.askyesno("Frage", "Wirklich?") is True, "messagebox.askyesno (modal, Antwort aus der Oberfläche)")
    rec.msgs.clear(); threading.Thread(target=answer, args=("42",)).start()
    ok(simpledialog.askinteger("Zahl", "Wie viele?", minvalue=1, maxvalue=100) == 42, "simpledialog.askinteger")
    rec.msgs.clear(); threading.Thread(target=answer, args=(None,)).start()
    ok(filedialog.askopenfilename(title="x") == "", "filedialog: Abbrechen liefert '' wie tkinter")
    d = [o for o in rec.ops("dlg")][-1]
    ok(d["kind"] == "file" and d["mode"] == "open" and os.path.isdir(d["dir"]), "Dateiauswahl startet in einem Ordner")
    lst = tkweb.dialogs._listing(1, HERE)
    ok(any(e[0] == "test_android37.py" and not e[1] for e in lst["entries"]), "Dateiauswahl: Ordnerinhalt wird gelesen")
    # after() aus anderem Faden
    got = []
    threading.Thread(target=lambda: root.after(10, lambda: got.append(threading.current_thread().name))).start()
    end = time.time() + 2
    while not got and time.time() < end: tkweb.step(0.05)
    ok(got == [threading.current_thread().name], "after() aus einem Hintergrund-Faden läuft im Oberflächen-Faden")
    root.destroy()
    ok(RT.root is None and not [w for w in RT.widgets.values()], "destroy() räumt alle Widgets ab")

    # ---- die echte Tropfen-Oberfläche auf tkweb
    from tkweb import core
    core.reset(); rec.msgs.clear()
    tkweb.post('{"t":"hello","w":412,"h":900}')
    from tropfen.gui import app as A
    from tropfen.data.config import save_config
    save_config({"hinweis_gesehen": True, "updates": "aus"})      # sonst kommt nach 0,7 s der Hinweis vom ersten Start, und auf einem
    t = time.time()                                               # langsamen Rechner wartet er mitten in der Prüfung auf ein OK
    ok(A.App._laufwerke_da() == (sys.platform in ("win32", "linux")), "Laufwerke: Knopf nur unter Windows und Linux am PC")
    os.environ["ANDROID_ROOT"] = "/system"                        # wie auf dem Handy
    app = A.App(); app.update()
    nw = len(RT.widgets); texte = [str(w.cget("text")) for w in RT.widgets.values() if isinstance(w, (ttk.Button, ttk.Label))]
    ok(sys.platform == "win32" or len(texte) > 50 and not any("Laufwerke öffnen" in x for x in texte) and any("verschlüsselt Tropfen am PC mit Windows" in x and "Öffnen kann Tropfen sie hier trotzdem" in x for x in texte) and {"Laufwerk-Datei öffnen…", "USB-Stick öffnen…"} <= set(texte),
       "Handy: kein Knopf, der nur einen Fehler zeigen könnte – dafür steht da, was dort geht")
    app.quick.refresh(); app.show_details.set(True); app._toggle_details(); app.update()
    app.show_help(); app.update()
    app.open_live(); app.update()
    try:
        app.channel_test_window = getattr(app, "channel_test_window", None)
    except Exception:
        pass
    sent = sum(len(json.dumps(m)) for m in rec.msgs)
    ok(nw > 100 and len(RT.widgets) > 200 and not [o for o in rec.ops("toast") if o.get("kind") == "err"],
       f"Tropfen-Oberfläche auf tkweb: Hauptfenster {nw} Widgets, mit Details, Hilfe und Live-Funk "
       f"{len(RT.widgets)} Widgets, {sent // 1024} KiB übertragen ({time.time() - t:.1f} s)")
    tops = [w for w in RT.widgets.values() if isinstance(w, A.tk.Toplevel)]
    ok(len(tops) >= 2 and app._live.win.state() == "normal", f"{len(tops)} Fenster (Hilfe, Live-Funk über „Mehr…“)")
    # (3.9.7) „Schützen…“: gespeicherte Schlüsselbunde verschlüsseln – ganzer Ablauf mit den Handy-Fenstern
    from tropfen.data import kontakte, tresor
    from tropfen.gui import tresordlg
    from tkinter import ttk
    tresor.KDF_T, tresor.KDF_M = 1, 8192
    D7 = app._auto_dir; kontakte.save("Anna", "S1-anna", "S2-anna", "S3-anna", "", folder=app._kontakt_dir())

    def pump7(bis, grenze=30):
        t = time.time()
        while time.time() - t < grenze:
            tkweb.step(0.02)
            if bis(): return True
        return False
    alles7 = lambda w: [x for c in w.winfo_children() for x in [c] + alles7(c)]
    knopf7 = lambda w, text: [x for x in alles7(w) if isinstance(x, ttk.Button) and str(x.cget("text")).startswith(text)][0]
    sd = tresordlg.SchutzDialog(app, D7); sd.p1.set("wolke-treppe-geige-salz-mond"); sd.p2.set("wolke-treppe-geige-salz-mond"); sd.wieder.set(False); sd.art.set("passwort")
    rec.msgs.clear(); threading.Thread(target=answer, args=("yes",)).start(); knopf7(sd.f, "Jetzt verschlüsseln").invoke()
    gut7 = pump7(lambda: tresor.zustand(D7) == "offen" and "Verschlüsselt" in sd.info.get())
    knopf7(sd.f, "Jetzt sperren").invoke(); gut7 = gut7 and tresor.zustand(D7) == "zu" and "gesperrt" in app.kontakt_txt.get()
    od = tresordlg.OeffnenDialog(app, D7); od.pw.set("wolke-treppe-geige-salz-mond"); knopf7(od.win, "Entsperren").invoke()
    ok(gut7 and pump7(lambda: tresor.zustand(D7) == "offen") and [x[0] for x in kontakte.list_all(app._kontakt_dir())] == ["Anna"]
       and not [o for o in rec.ops("toast") if o.get("kind") == "err"], "Handy: Schlüsselbunde verschlüsseln, sperren und entsperren")
    # (3.9.7) Texte, die Android selbst zeigt (Benachrichtigung, „Öffnen mit“): Python schickt sie in der gewählten Sprache
    from tropfen import i18n
    from tropfen_android import platform as AP
    java = "".join(open(os.path.join(ROOT, "android/app/src/main/java/de/tropfen/app", f), encoding="utf-8").read()
                   for f in ("MainActivity.java", "LiveService.java", "FileShareProvider.java"))
    benutzt = set()
    for arg in re.findall(r"MainActivity\.text\(([^)]*)\)", java): benutzt |= set(re.findall(r'"([^"]+)"', arg))
    gesagt = []
    class Akt:
        def texte(self, j): gesagt.append(json.loads(j))
    AP.AndroidPlatform._act = staticmethod(lambda: Akt())
    i18n.set_language("en")
    AP.AndroidPlatform({}).texte(i18n.t); i18n.set_language("de")
    ok(benutzt == set(AP.JAVA_TEXTE) and gesagt and set(gesagt[0]) == benutzt and all(gesagt[0][x] != x for x in benutzt),
       f"Handy: Benachrichtigung und App-Auswahl in der Sprache der App ({gesagt[0] if gesagt else '–'})")
    css = open(os.path.join(ROOT, "android/app/src/main/assets/web/tk.css"), encoding="utf-8").read()
    farbe = lambda d: re.search(r'name="tropfen_bg">#FF([0-9A-Fa-f]{6})<', open(os.path.join(ROOT, "android/app/src/main/res", d, "colors.xml"), encoding="utf-8").read()).group(1).lower()
    seiten = [x.lower() for x in re.findall(r"--seite: #([0-9a-f]{6});", css)]
    ok(farbe("values") == seiten[0] and farbe("values-night") == seiten[1] and "Material.NoActionBar" in open(os.path.join(ROOT, "android/app/src/main/res/values-night/themes.xml"), encoding="utf-8").read(),
       "Handy: Startbild hell und dunkel in derselben Farbe wie die Seite (nichts blitzt auf)")
    ok(all(x in java for x in ("public void leisten(final String farbe, final boolean dunkel)", "tkSystemDunkel(", "tkSystemSchrift(", "fontScale", "onConfigurationChanged(")),
       "Handy: Leisten folgen dem Aussehen, Nachtmodus und Schriftgröße werden gemeldet")
    app._finish_close() if hasattr(app, "_finish_close") else app.destroy()

print(f"\n{'ALLE OK' if not fails else f'{fails} FEHLER'}  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
