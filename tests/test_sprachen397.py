"""(3.9.7) Hauptfenster, Live-Funk, Laufwerke und Hilfe in Englisch, Chinesisch und Japanisch: Es bleibt kein deutscher Text stehen,
die Auswahl der Sprache zeigt alle vier, und die Hinweise zur Stärke stehen untereinander (der zu Master S3 rutschte aus dem Bild).
Je Sprache ein eigener Prozess, weil die Übersetzung an Tk gehängt wird."""
import os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEUTSCH = re.compile(r"[äöüÄÖÜß„]|\b(der|die|das|und|nicht|ist|ein|eine|mit|für|von|zu|auf|bitte|noch|kein|keine|oder|wird|im|den|dem|des|aus|nur|"
                     r"alle|wie|als|bei|nach|Datei|Schlüssel|Fehler|Stufe|Ordner|Nachricht)\b")
ERLAUBT = re.compile(r"ÖLLERS55|Deutsch|Die Sprache wechselt")          # öffentlicher Standard-Schlüssel, Name der Sprache


def kind(code):
    sys.path.insert(0, ROOT)
    D = tempfile.mkdtemp(); os.environ.update(HOME=D, USERPROFILE=D, TROPFEN_CONFIG=os.path.join(D, "cfg", "einstellungen.json"), TROPFEN_NO_UPDATE="1")
    from tropfen.data.config import load_config, save_config
    c = load_config(); c["sprache"] = code; save_config(c)
    import tkinter as tk
    from tkinter import ttk, messagebox
    for n in ("showinfo", "showwarning", "showerror"): setattr(messagebox, n, lambda *a, **k: "ok")
    for n in ("askyesno", "askokcancel"): setattr(messagebox, n, lambda *a, **k: False)
    from tropfen.gui import app as A, laufwerke as L
    from tropfen import i18n
    A.setup_language(); a = A.App(); a.geometry("1200x860+0+0")
    def warten(n=15):
        for _ in range(n): a.update(); a.after(30)
    warten()
    funde, anzahl = [], 0
    def text(w):
        out = []
        try: out.append(str(w.cget("text")))
        except tk.TclError: pass
        if isinstance(w, ttk.Combobox):
            try: out += [str(x) for x in w.cget("values")] + [str(w._tropfen_spiegel.get() if hasattr(w, "_tropfen_spiegel") else w.get())]
            except (tk.TclError, TypeError): pass
        if isinstance(w, ttk.Treeview): out += [str(w.heading(s, "text")) for s in w["columns"]]
        if isinstance(w, (tk.Toplevel, tk.Tk)): out.append(w.title())
        return out
    def geh(w, wo):
        nonlocal anzahl
        for t in text(w):
            if not t.strip(): continue
            anzahl += 1
            if DEUTSCH.search(t) and not ERLAUBT.search(t): funde.append(f"{wo}: {t[:90]!r}")
        for k in w.winfo_children():
            if not isinstance(k, tk.Toplevel): geh(k, wo)
    geh(a, "Hauptfenster")
    wahl = list(a._lang_names.values())
    xs = [a._strength_lbl[k][0].winfo_x() for k in ("S1", "S2", "S3")]      # vorher schoben die Knöpfe der Zeile darunter den von S3 weit nach rechts
    im_bild = max(xs) - min(xs) < 60
    def fenster(name, fn):
        vor = set(a.winfo_children()); fn(); warten(8)
        neu = [w for w in a.winfo_children() if isinstance(w, tk.Toplevel) and w not in vor]
        if not neu: funde.append(f"{name}: kein Fenster")
        for w in neu: geh(w, name); w.destroy()
        warten(3)
    fenster("Hilfe", a.show_help); fenster("Live-Funk", a.open_live); fenster("Erweiterungen", a.extensions_dialog) if hasattr(a, "extensions_dialog") else None
    t = tk.Toplevel(a); w = L.Fenster(t) if hasattr(L, "Fenster") else None
    if w is not None: warten(8); geh(t, "Laufwerke")
    print("ERGEBNIS", repr((i18n.LANG, anzahl, wahl, im_bild, funde))); sys.stdout.flush(); os._exit(0)


if len(sys.argv) > 1: kind(sys.argv[1])
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True)
    if not c: fails += 1
try:
    import tkinter; tkinter.Tk().destroy()
except Exception as e:
    print("SKIP: keine Oberfläche hier:", e); print("ALLES OK"); sys.exit(0)
for code in ("en", "zh", "ja"):
    r = subprocess.run([sys.executable, os.path.abspath(__file__), code], capture_output=True, text=True, timeout=180, env=dict(os.environ, PYTHONUTF8="1"))
    z = [x for x in r.stdout.splitlines() if x.startswith("ERGEBNIS ")]
    if not z: ok(False, f"{code}: startet nicht – {r.stderr[-600:]}"); continue
    lang, anzahl, wahl, im_bild, funde = __import__("ast").literal_eval(z[0][9:])
    ok(lang == code and anzahl > 150 and not funde, f"{code}: {anzahl} Texte geprüft, nichts Deutsches übrig" + "".join("\n     " + f for f in funde[:12]))
    ok(wahl[1:] == ["Deutsch", "English", "日本語", "简体中文"], f"{code}: Sprachauswahl {wahl}")
    ok(im_bild, f"{code}: Hinweise zu Master S1, S2 und S3 stehen untereinander, gleich neben „Würfeln“")
print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
