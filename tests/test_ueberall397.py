"""3.9.7: von überall sperren (data/ueberall.py, gui/leiste.py) – „tropfen sperren“ aus einem anderen Prozess, die Taste, die in jedem Programm gilt (X11: mit xdotool gedrückt; Windows:
WM_HOTKEY), unter Windows das Symbol neben der Uhr und das Weiterlaufen beim Schließen. Braucht einen Bildschirm (xvfb-run)."""
import os, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); WURZEL = os.path.join(HERE, ".."); sys.path.insert(0, WURZEL)
D = tempfile.mkdtemp(prefix="ue397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
if os.name != "nt": os.environ["XDG_RUNTIME_DIR"] = os.path.join(D, "lauf"); os.mkdir(os.environ["XDG_RUNTIME_DIR"], 0o700)
for k in ("WAYLAND_DISPLAY", "XDG_SESSION_TYPE"): os.environ.pop(k, None)
from tropfen.data import ueberall as U
from tropfen.data.config import load_config, save_config
WIN, fails = os.name == "nt", 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
save_config({"hinweis_gesehen": True, "updates": "aus", "schutz_gefragt": True, "sprache": "de"}); ok(U.melden() == 0 and not U.andere(), "es läuft kein Tropfen: nichts zu sperren, kein Fehler")
from tropfen.gui import app as M
a = M.App(); a.update()
def warten(bis, zeit=15):
    t = time.time() + zeit
    while time.time() < t and not bis(): a.update(); time.sleep(0.02)
    return bis()
def befehl(*args): return subprocess.run([sys.executable, "-m", "tropfen", *args], cwd=WURZEL, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
def auf(): a.wache.entsperren(); warten(lambda: not a.wache.zu); return not a.wache.zu
warten(lambda: False, 0.4); t = time.time(); n = U.melden(); ok(n == 1 and warten(lambda: a.wache.zu, 5) and time.time() - t < (4 if WIN else 1), f"Bescheid gesagt: nach {time.time() - t:.2f} s gesperrt"); ok(auf(), "wieder offen")
r = befehl("sperren"); ok(r.returncode == 0 and "Gesperrt." in r.stderr and warten(lambda: a.wache.zu, 5), "„tropfen sperren“ aus einem anderen Prozess sperrt dieses Fenster"); auf()
if not WIN:
    p = os.path.join(os.environ["XDG_RUNTIME_DIR"], "tropfen"); ok(oct(os.stat(p).st_mode)[-3:] == "700" and oct(os.stat(os.path.join(p, f"{os.getpid()}.sock")).st_mode)[-3:] == "600", "der Weg dorthin gehört nur diesem Benutzer")
    import socket; s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM); s.bind(os.path.join(p, "999999.sock")); s.close(); ok(U.melden() == 1 and not os.path.exists(os.path.join(p, "999999.sock")), "Rest eines abgestürzten Tropfen: aufgeräumt"); warten(lambda: a.wache.zu); auf()
    s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM); s.sendto(b"loeschen", os.path.join(p, f"{os.getpid()}.sock")); s.sendto(b"\xff" * 60, os.path.join(p, f"{os.getpid()}.sock")); s.close(); warten(lambda: False, 0.5); ok(not a.wache.zu, "Unbekanntes wird überhört")
# die Taste
druck = (lambda: subprocess.run(["xdotool", "key", "ctrl+shift+F11"], check=True)) if not WIN else (lambda: a.ueberall.teil.u.PostMessageW(a.ueberall.teil.hwnd, 0x312, 1, 0))
if not WIN and not shutil.which("xdotool"): print("SKIP Taste: xdotool fehlt")
else:
    if not WIN: druck(); warten(lambda: False, 0.5); ok(not a.wache.zu, "ohne Auswahl gilt keine Taste")
    a._config["sperr_taste"] = "su-f11"; a.save_settings(); a._ueberall_stellen(); warten(lambda: (a.ueberall.teil.ist.get("sperren") if WIN else "sperren" in a.ueberall.teil.tasten) and False, 2.5); druck(); ok(warten(lambda: a.wache.zu, 5) and (not WIN or a.ueberall.teil.ist[1] == "su-f11"), "Taste gedrückt: gesperrt"); ok(load_config().get("sperr_taste") == "su-f11", "die Wahl ist gemerkt"); auf()
    if not WIN: subprocess.run(["xdotool", "key", "Num_Lock"]); druck(); ok(warten(lambda: a.wache.zu, 5), "auch mit eingeschalteter Num-Taste"); auf(); subprocess.run(["xdotool", "key", "Num_Lock"])
    # ein zweites Tropfen mit derselben Taste: keine Meldung „belegt“, und es sperrt mit
    prog = ("import os, sys, time, tkinter as tk; sys.path.insert(0, %r)\nfrom tropfen.gui.leiste import Ueberall\nfrom tropfen.data.config import load_config\nw = tk.Tk(); aus = []\n"
            "u = Ueberall(w, lambda: aus.append('zu'), melden=lambda s: aus.append(s)); u.einstellen(False, 'su-f11'); t = time.time(); print('da', flush=True)\nwhile time.time() < t + 25 and 'zu' not in aus: w.update(); time.sleep(0.02)\nu.ende(); print(aus, flush=True)") % WURZEL
    z = subprocess.Popen([sys.executable, "-c", prog], stdout=subprocess.PIPE, text=True, encoding="utf-8"); z.stdout.readline(); warten(lambda: False, 3); druck(); ok(warten(lambda: a.wache.zu, 5), "zwei Tropfen-Programme: dieses ist zu"); aus = z.communicate(timeout=40)[0]; ok(aus.strip() == "['zu']", f"das andere auch, ohne „belegt“ zu melden {aus.strip()}"); auf()
    a._config["sperr_taste"] = ""; a._ueberall_stellen(); warten(lambda: False, 1.0)
    if not WIN: druck(); warten(lambda: False, 0.6); ok(not a.wache.zu, "ausgeschaltet: Die Taste gehört wieder anderen")
# ein fremdes Programm hat die Taste schon
fremd = subprocess.Popen([sys.executable, "-c", "import ctypes, time; print(ctypes.windll.user32.RegisterHotKey(None, 7, 6, 0x78), flush=True); time.sleep(30)"] if WIN else [sys.executable, "-m", "tropfen", "--taste-hoeren", "su-f9"], cwd=WURZEL, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
if WIN or shutil.which("xdotool"):
    fremd.stdout.readline(); a._config["sperr_taste"] = "su-f9"; a._ueberall_stellen(); ok(warten(lambda: "benutzt schon ein anderes Programm" in a.status.get(), 20), "Taste gehört schon einem anderen Programm: Tropfen sagt es"); a._config["sperr_taste"] = ""; a._ueberall_stellen()
fremd.kill(); fremd.communicate()
gerufen = []; echt = a.wache._laufwerke; a.wache._laufwerke = lambda: gerufen.append(1) or True; a._config["sperren_laufwerke"] = False; U.melden(); warten(lambda: a.wache.zu); ok(gerufen == [1], "alles heißt alles: Laufwerke auch dann, wenn der Knopf „Sperren“ sie offen lässt"); a.wache._laufwerke = echt; auf()
taten = []; a.file_encrypt = lambda: taten.append("datei"); a.wache.sperren(); a._aus_der_leiste(a.file_encrypt); ok(not taten, "gesperrt: vom Symbol aus geht nichts"); auf(); warten(lambda: taten); ok(taten == ["datei"], "nach dem Entsperren geht es damit weiter")
if WIN:
    w = a.ueberall.teil; ok(warten(lambda: w.hwnd and w.bild, 10), "Symbol: Fenster und Bild sind da"); print("     Symbol neben der Uhr:", w.da)
    if w.da:
        c = w.menue[:]; ok([x[0] for x in c][:2] == ["zeigen", "sperren"] and c[-1] == ("ende", "Beenden"), "Menü: zeigen, alles sperren … beenden"); a._config["leiste_bleiben"] = True; import tkinter as tk; h = tk.Toplevel(a); a.update(); a._on_close(); warten(lambda: False, 0.5); ok(a.state() == "withdrawn" and len(U.fenster(True)) == 1 and h.state() == "withdrawn", "Schließen: läuft neben der Uhr weiter, auch das Hilfefenster ist weg")
        r = befehl(); ok(r.returncode == 0 and warten(lambda: a.state() == "normal", 10), "Tropfen noch einmal gestartet: holt dieses Fenster nach vorn, kein zweites"); ok(h.state() == "normal", "und das Hilfefenster dazu"); h.destroy(); a._config["leiste"] = False; a._ueberall_stellen(); ok(warten(lambda: not w.da, 5), "Haken weg: Symbol weg"); a._config["leiste"] = True; a._ueberall_stellen(); warten(lambda: w.da, 5)
        w.u.PostMessageW(w.hwnd, w.LEISTE, 0, 0x400); a.withdraw(); ok(warten(lambda: a.state() == "normal", 5), "Klick auf das Symbol zeigt das Fenster")
    a.ueberall.post.put("ende"); zu = []; a._finish_close, fertig = lambda: zu.append(1), a._finish_close; warten(lambda: zu, 5); ok(zu, "„Beenden“ beendet wirklich"); a._closing = False; a._finish_close = fertig
a._config["leiste_bleiben"] = False; a._on_close(); ok(U.melden() == 0, "nach dem Beenden hört niemand mehr zu")
shutil.rmtree(D, ignore_errors=True); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
