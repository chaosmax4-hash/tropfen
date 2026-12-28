"""3.9.7: Jede Einstellung, die man auf der Seite „Einstellungen“ (und bei Dateien und Ton) wählen kann, übersteht einen Neustart. Vorher gingen die
Zusatz-Schichten beim Beenden still verloren: data/config.py ließ nur Ja/Nein durch, gespeichert wurde 0, 1 oder 2. Braucht einen Bildschirm (xvfb-run)."""
import os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="einst397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
from tkinter import messagebox, ttk
from tropfen.data.config import SCHEMA, load_config, save_config
save_config({"hinweis_gesehen": True, "updates": "aus", "schutz_gefragt": True, "sprache": "de"})
from tropfen.gui import app as M
fails = 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
a = M.App(); a.update(); messagebox.askyesno = lambda *x, **k: True; messagebox.showinfo = messagebox.showwarning = lambda *x, **k: "ok"; a._neustart = lambda *x, **k: None
def alle(w):
    yield w
    for k in w.winfo_children(): yield from alle(k)
def verloren():
    """Werte, die im Programm gelten, aber nicht so in der Datei stehen"""
    a.save_settings(); da = load_config(); hier = a._settings_values(); return {k: v for k, v in hier.items() if k in SCHEMA and da.get(k, "fehlt") != v and not (v is None)}
ok(not verloren(), "am Anfang steht alles in der Datei"); gezaehlt, schlecht = 0, {}
for seite in ("einstellungen", "datei", "ton", "text"):
    a.reiter.zeige(seite); a.update(); s = a.reiter.seiten[seite] if hasattr(a.reiter, "seiten") else a
    for w in list(alle(a)):
        if not isinstance(w, (ttk.Combobox, ttk.Checkbutton)) or not w.winfo_exists() or not w.winfo_ismapped() or str(w.winfo_toplevel()) != str(a) or w.instate(["disabled"]): continue
        if isinstance(w, ttk.Combobox):
            alt = w.get()
            if any(x in str(w.cget("values")) for x in ("Deutsch", "Dunkel")): continue            # Sprache und Farben bauen das Fenster neu (test_i18n39, test_neues397)
            for wert in list(w.cget("values"))[:12] + [alt]:
                if "Sprach" in str(wert) or "…" in str(wert): continue
                w.set(wert); w.event_generate("<<ComboboxSelected>>"); a.update(); gezaehlt += 1; schlecht.update({k: (v, str(wert)) for k, v in verloren().items()})
        elif isinstance(w, ttk.Checkbutton):
            for _ in range(2):
                if not w.winfo_exists(): break
                w.invoke(); a.update(); gezaehlt += 1; schlecht.update({k: (v, str(w.cget("text")) if w.winfo_exists() else "") for k, v in verloren().items()})
ok(gezaehlt > 60 and not schlecht, f"{gezaehlt} Änderungen auf den Seiten: Jede steht danach in der Datei {schlecht or ''}")
for n in (0, 1, 2):
    a._config["zusatz_schichten"] = n; a.save_settings(); ok(load_config().get("zusatz_schichten") == n, f"Zusatz-Schichten {n}: gemerkt")
a.destroy(); b = M.App(); ok(b.zusatz.get() == 2, "nach dem Neustart gelten die neun Zusatz-Schichten immer noch"); b.destroy()
shutil.rmtree(D, ignore_errors=True); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
