"""3.9.7: kopierter Text am PC (gui/kopiertdlg.py) – das kleine Fenster für jedes Programm: über die Taste (X11: mit xdotool gedrückt; Windows: WM_HOTKEY), das Symbol
neben der Uhr und „tropfen kopiert“ aus einem anderen Prozess. Braucht einen Bildschirm (xvfb-run)."""
import os, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); WURZEL = os.path.join(HERE, ".."); sys.path.insert(0, WURZEL)
D = tempfile.mkdtemp(prefix="ko397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
if os.name != "nt": os.environ["XDG_RUNTIME_DIR"] = os.path.join(D, "lauf"); os.mkdir(os.environ["XDG_RUNTIME_DIR"], 0o700)
for k in ("WAYLAND_DISPLAY", "XDG_SESSION_TYPE"): os.environ.pop(k, None)
import tkinter as tk
from tkinter import ttk
from tropfen.app.jobs import sieht_nach_code
from tropfen.data import kontakte, tresor, ueberall as U
from tropfen.data.config import load_config, save_config
WIN, fails = os.name == "nt", 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
save_config({"hinweis_gesehen": True, "updates": "aus", "schutz_gefragt": True, "sprache": "de", "ablage_leeren": 40})
from tropfen.gui import app as M, kopiertdlg
a = M.App(); M.CURRENT = a; a.update()
def warten(bis, zeit=15):
    t = time.time() + zeit
    while time.time() < t and not bis(): a.update(); time.sleep(0.02)
    return bis()
def alle(w, art): return [x for k in w.winfo_children() for x in ([k] if isinstance(k, art) else []) + alle(k, art)]
def fen(): f = getattr(a, "_kopiert", None); return f if f is not None and f.winfo_exists() else None
def texte(): return " | ".join(str(x.cget("text")) for x in alle(fen(), ttk.Label)) if fen() else ""
def knopf(name): return next((x for x in alle(fen(), ttk.Button) if x.cget("text") == name), None) if fen() else None
def legen(t): a.clipboard_clear(); a.clipboard_append(t); a.update()
def holen():
    try: return a.clipboard_get()
    except tk.TclError: return ""
warten(lambda: False, 0.5); legen(" "); a.kopiert_zeigen(); ok(warten(lambda: "kein Text" in texte()), "nichts kopiert: sagt es"); ok(knopf("Schließen") is not None, "mit „Schließen“")
fen().event_generate("<Escape>"); ok(warten(lambda: fen() is None, 3), "Esc schließt es")
legen("Bis morgen um acht!"); a.kopiert_zeigen(); ok(warten(lambda: "noch keinen eigenen Schlüsselbund" in texte()), "noch kein Schlüsselbund: sagt, wo man einen anlegt")
W = lambda n: (f"Anfang-{n}-Qz7!kT2#vLp9", f"Mitte-{n}-Rw4$hN8%xJd3", f"Ende-{n}-Mb6&yC1*sGf5", f"Zusatz-{n}-Vt0?zK9+aHe2")
kontakte.save("Anna", *W("a")); kontakte.save("Ben", *W("b")); kontakte.save("Schwach", "hallo", "hallo1", "hallo2", ""); c = load_config(); c["bund_name"] = "Ben"; save_config(c)
# verschlüsseln, während das Hauptfenster versteckt ist
a.withdraw(); a.update(); TEXT = "Bis morgen um acht!\nÄÖÜ 😀 " + "lang " * 60; legen(TEXT); a.kopiert_zeigen(); alt = fen()
ok(warten(lambda: knopf("Verschlüsseln") is not None and fen().winfo_viewable()) and a.state() == "withdrawn", "das kleine Fenster steht allein da, das Hauptfenster bleibt weg")
ok("Bis morgen um acht! ÄÖÜ" in texte() and "…“" in texte() and len(texte()) < 400, "zeigt den Anfang des Textes, der verschlüsselt wird"); w = fen().wahl; ok(w.get() == "Ben", "der zuletzt benutzte Schlüsselbund ist gewählt")
w.current(w.cget("values").index("Schwach")); w.event_generate("<<ComboboxSelected>>"); a.update(); ok(any("leicht zu erraten" in str(x.cget("text")) and x.winfo_manager() for x in alle(fen(), ttk.Label)), "warnt bei einem schwachen"); w.current(w.cget("values").index("Anna")); w.event_generate("<<ComboboxSelected>>"); a.update(); ok(not any("leicht zu erraten" in str(x.cget("text")) and x.winfo_manager() for x in alle(fen(), ttk.Label)), "und sonst nicht")
x, y = a.winfo_pointerxy(); b = fen(); warten(lambda: False, 0.3); ok(b.winfo_rootx() - 60 <= x <= b.winfo_rootx() + b.winfo_width() + 60 and b.winfo_rooty() - 90 <= y <= b.winfo_rooty() + b.winfo_height() + 60, "erscheint beim Mauszeiger")
knopf("Verschlüsseln").invoke(); ok(warten(lambda: "Verschlüsselt und kopiert" in texte(), 30), "verschlüsselt und kopiert"); code = holen(); ok(sieht_nach_code(code) and "morgen" not in code, f"in der Zwischenablage liegt der Code ({len(code)} Zeichen)")
ok(warten(lambda: fen() is None, 6) and a.state() == "withdrawn", "dann schließt es sich von selbst"); ok(holen() == code, "der Code bleibt liegen")
# lesen
a.kopiert_zeigen(); ok(warten(lambda: alle(fen(), tk.Text), 30) and alle(fen(), tk.Text)[0].get("1.0", "end-1c") == TEXT, "derselbe Code: liest ihn gleich"); ok("Anna" in texte() and "Einen Moment" not in texte(), "und sagt, wessen Schlüsselbund es war")
k = knopf("Kopieren"); k.invoke(); a.update(); ok(k.cget("text") == "Kopiert." and holen().replace("\r\n", "\n") == TEXT, "„Kopieren“ legt den Klartext in die Zwischenablage")
from tropfen.gui import ablage
ok(bool(ablage._da), "von dort verschwindet er nach der eingestellten Zeit wieder"); legen(code[:-9]); a.kopiert_zeigen(); ok(warten(lambda: knopf("Schließen") is not None and "Einen Moment" not in texte(), 30) and not alle(fen(), tk.Text) and "Traceback" not in texte(), f"abgeschnittener Code: {texte()[:70]}")
n = len([t for t in a.winfo_children() if isinstance(t, kopiertdlg.KopiertFenster)]); ok(n == 1, "nie zwei davon"); fen().destroy()
# gesperrt
PW = "Vx7-qLm2-Tz9k-Rw4p-Hb6s"; tresor.einrichten(passwort=PW); a.deiconify(); a.update(); a.wache.sperren(); legen(code); a.kopiert_zeigen(); ok(warten(lambda: knopf("Tropfen öffnen") is not None) and "gesperrt" in texte() and not alle(fen(), tk.Text), "gesperrt: zeigt nichts und führt zum Entsperren")
knopf("Tropfen öffnen").invoke(); a.update(); ok(fen() is None and a.wache.zu, "das Hauptfenster kommt, noch gesperrt"); tresor.oeffnen(PW); a.wache._auf(); ok(warten(lambda: fen() and alle(fen(), tk.Text), 30) and alle(fen(), tk.Text)[0].get("1.0", "end-1c") == TEXT, "nach dem Entsperren geht es von selbst weiter")
a.wache.sperren(); a.update(); ok(fen() is None or not fen().winfo_viewable(), "Sperren deckt auch dieses Fenster zu"); tresor.oeffnen(PW); a.wache._auf(); a.update()
if fen(): fen().destroy()
# Taste, Symbol, Befehl
ok([x[0] for x in a.ueberall.teil.menue].count("kopiert") == 1 and "kopiert" in a.ueberall.taten, "steht auch im Menü des Symbols neben der Uhr")
druck = (lambda t: subprocess.run(["xdotool", "key", "ctrl+shift+" + t], check=True)) if not WIN else (lambda t: a.ueberall.teil.u.PostMessageW(a.ueberall.teil.hwnd, 0x312, next(n for n, x in enumerate(U.MIT_TASTE, 1) if a.ueberall.teil.ist.get(x, "").endswith(t.lower())), 0))
bereit = lambda: warten(lambda: False, 2.5)                        # das Hilfsprogramm für die Taste startet
if not WIN and not shutil.which("xdotool"): print("SKIP Taste: xdotool fehlt")
else:
    a._config.update(sperr_taste="su-f11", kopiert_taste="su-f10"); a.save_settings(); a._ueberall_stellen(); bereit(); legen("Hallo du"); druck("F10"); ok(warten(lambda: "Hallo du" in texte(), 10) and not a.wache.zu, "die Taste öffnet es in jedem Programm, ohne zu sperren")
    fen().destroy(); druck("F11"); ok(warten(lambda: a.wache.zu, 5) and fen() is None, "die andere Taste sperrt weiterhin"); tresor.oeffnen(PW); a.wache._auf()
    a._config.update(sperr_taste="su-f10", kopiert_taste="su-f11"); a._ueberall_stellen(); bereit(); druck("F11"); ok(warten(lambda: "Hallo du" in texte(), 10) and not a.wache.zu, "vertauscht: beide Tasten gelten gleich wieder"); fen().destroy()
    druck("F10"); ok(warten(lambda: a.wache.zu, 5), "auch die zum Sperren"); tresor.oeffnen(PW); a.wache._auf(); ok("belegt" not in a.status.get() and "anderes Programm" not in a.status.get(), "keine Meldung „schon belegt“")
    a._config.update(sperr_taste="su-f9", kopiert_taste="su-f9"); a._ueberall_stellen(); ok(a.ueberall.wunsch[1] == {"sperren": "su-f9", "kopiert": ""}, "dieselbe Taste für beides: sperren geht vor"); a._config.update(sperr_taste="", kopiert_taste=""); a._ueberall_stellen(); warten(lambda: False, 1.0)
# ein zweites Tropfen-Programm ohne Hauptfenster (wie „Laufwerke“) und „tropfen kopiert“ aus einem dritten
prog = ("import os, sys, time, tkinter as tk; sys.path.insert(0, %r)\nfrom tropfen.gui.leiste import Ueberall\nw = tk.Tk(); aus = []\nu = Ueberall(w, lambda: aus.append('zu')); print('da', flush=True); t = time.time()\n"
        "while time.time() < t + 20 and 'zu' not in aus: w.update(); time.sleep(0.02)\nu.ende(); print(aus, flush=True)" % WURZEL)
z = subprocess.Popen([sys.executable, "-c", prog], stdout=subprocess.PIPE, text=True, encoding="utf-8"); z.stdout.readline(); a.withdraw(); legen(code); a.update()
r = subprocess.Popen([sys.executable, "-m", "tropfen", "kopiert"], cwd=WURZEL, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
ok(warten(lambda: fen() and alle(fen(), tk.Text), 40) and warten(lambda: r.poll() is not None, 20) and r.returncode == 0, "„tropfen kopiert“ aus einem anderen Prozess öffnet es hier und startet kein zweites Tropfen"); ok(a.state() == "withdrawn", "das Hauptfenster bleibt dabei weg")
U.melden(); warten(lambda: z.poll() is not None, 25); ok("zu" in z.stdout.read(), "das andere Programm hört nur auf „sperren“"); r.stdout.close(); z.stdout.close()
a.ueberall.ende(); a.ueberall = None; ok(U.melden("kopiert") == 0, "ist kein Tropfen mehr da, sagt der Befehl es"); a.destroy()
shutil.rmtree(D, ignore_errors=True); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
