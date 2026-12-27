"""Oberfläche mit ECHTEM Tk (Tropfen 3.8): EINE Ansicht ohne Startauswahl (Aufbau wie 3.5, Live-Leiste und Ton-Wahl
   vollständig sichtbar, „Details“ ein-/ausblenden), Encodieren/Decodieren (auch als OFDM-WAV) über die echte Ereignisschleife,
   Kanaltest-Auswertung, Fenster „Live-Funk“ mit Direktverbindung (Zustände, Chat, Tempo, Vergleichscode, empfangene
   Datei), Hilfe, und die Live-Leiste im Hauptfenster (Vergleichscode, „Code stimmt“, Senden, Empfangenes in der
   Ausgabe). Dateidialoge und Rückfragen werden ersetzt (sie würden warten), alles andere ist echt; jeder
   Tk-Fehler (ungültige Option, falsche Geometrie …) lässt den Test scheitern.
   Braucht tkinter und einen Bildschirm (Windows/macOS: einfach starten; Linux ohne Bildschirm: xvfb-run).
   Mit ImageMagick („import“) und dem 2. Argument „bilder“ entstehen Bildschirmfotos in tests/_bilder.
   Aufruf: python test_tk36.py ..  [bilder]"""
import os, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk
    tk.Tk().destroy()
except Exception as e:                                  # kein tkinter oder kein Bildschirm
    print(f"ÜBERSPRUNGEN: echtes Tk nicht nutzbar ({type(e).__name__}: {e})")
    sys.exit(0)
D = tempfile.mkdtemp(prefix="tropfen36tk_")
os.environ["TROPFEN_CONFIG"] = os.path.join(D, "einstellungen.json")
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
SHOTS = len(sys.argv) > 2 and sys.argv[2] == "bilder" and shutil.which("import") and os.environ.get("DISPLAY")
OUT = os.path.join(HERE, "_bilder")
LOG, NEXT, errors = [], {}, []
messagebox.showerror = lambda t, m, **k: LOG.append(("error", t, m))
messagebox.showwarning = lambda t, m, **k: LOG.append(("warn", t, m))
messagebox.showinfo = lambda t, m, **k: LOG.append(("info", t, m))
messagebox.askyesno = lambda t, m, **k: (LOG.append(("ask", t, m)), True)[1]
filedialog.asksaveasfilename = lambda **k: NEXT.get("save", "")
filedialog.askopenfilename = lambda **k: NEXT.get("open", "")
filedialog.askopenfilenames = lambda **k: tuple(NEXT.get("opens") or ([NEXT["open"]] if NEXT.get("open") else ()))      # Datei(en) wählen: eine oder mehrere
filedialog.askdirectory = lambda **k: NEXT.get("dir", "")
simpledialog.askinteger = lambda *a, **k: NEXT.get("int")
fails = 0
T0 = time.time()
P = lambda n: os.path.join(D, n)


def check(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c:
        fails += 1; print("   status:", app.status.get()[:200], LOG[-2:], errors[:1])


def pump(t=0.3):
    end = time.time() + t
    while time.time() < end:
        app.update(); time.sleep(0.02)


def wait_idle(t=120):
    end = time.time() + t
    pump(0.1)
    while time.time() < end:
        app.update()
        if not app._busy_flag:
            pump(0.2); return True
        time.sleep(0.02)
    return False


def shot(name):
    pump(0.4)
    if SHOTS:
        os.makedirs(OUT, exist_ok=True)
        subprocess.run(["import", "-window", "root", os.path.join(OUT, name + ".png")], check=False)


def find(widget, text, cls=None):
    """Widget mit dieser Beschriftung irgendwo darunter."""
    for w in widget.winfo_children():
        try:
            if (cls is None or isinstance(w, cls)) and str(w.cget("text")) == text: return w
        except tk.TclError:
            pass
        r = find(w, text, cls)
        if r is not None: return r
    return None


def fully_visible(w, top):
    """Knopf sichtbar und nicht rechts abgeschnitten (innerhalb des Fensters)."""
    return bool(w.winfo_ismapped()) and w.winfo_rootx() + w.winfo_width() <= top.winfo_rootx() + top.winfo_width() + 1


app = N.App()
app.report_callback_exception = lambda exc, val, tb: errors.append(f"{exc.__name__}: {val}")

# ---------------------------------------------------------------- eine Ansicht (3.7)
app.geometry("1120x860+0+0"); pump(1.0)
check(not errors and "Erweiterte Ansicht" not in app.title() and app.state() == "normal" and not hasattr(N.App, "choose_view"),
      "eine Ansicht, sofort sichtbar, keine Startauswahl (echtes Tk)")
btn = {b.cget("text"): b for b in app._buttons}
Q = app.quick
vis = {k: fully_visible(btn[k], app) for k in ("Verschlüsseln",)}
app.reiter.zeige("ton"); pump(0.3); vis["Qualitätstest (live)"] = fully_visible(app.live_test_btn, app)
check(not btn["Nachschub-WAV…"].winfo_ismapped() and not app.ofdm_rate_lbl.winfo_ismapped() and app.preset_lbl.winfo_ismapped(),
      "Seite Ton: nur Verfahren, Tempo, Fehlerschutz, Qualitätstest – Einzelwerte versteckt")
for seite in app.reiter.seiten:                                   # jede Seite: kein Knopf ragt rechts aus dem Fenster, auch nicht im schmalen
    for b_ in (1120, 600):
        app.geometry(f"{b_}x860+0+0"); app.reiter.zeige(seite); pump(0.35)
        raus = [k for k, w in btn.items() if w.winfo_ismapped() and not fully_visible(w, app)]
        check(not raus, f"Seite „{seite}“ bei {b_} Pixeln Breite: alle Knöpfe ganz zu sehen {raus}")
app.geometry("1120x860+0+0"); app.reiter.zeige("text"); pump(0.3)
vis.update({k: fully_visible(w, app) for k, w in (("Live verbinden", Q.connect_btn), ("Mehr…", Q.more_btn), ("Senden", Q.send_btn))})
check(all(vis.values()) and find(app, "Einfache Ansicht", ttk.Button) is None and "Live-Funk…" not in btn
      and "Direktverbindung…" not in btn, f"Knöpfe vollständig sichtbar, Live-Leiste statt „Live-Funk…“: {vis}")
shot("00_haupt")
app.reiter.zeige("ton"); app.show_details.set(True); app._toggle_details(); pump(0.5)
check(fully_visible(btn["Nachschub-WAV…"], app) and fully_visible(btn["Kanaltest auswerten…"], app)
      and app.ofdm_rate_lbl.winfo_ismapped() and not errors,
      "„Details zeigen“: alle Einzelwerte wie bisher, vollständig sichtbar")
shot("01_erweitert")
app._canvas.yview_moveto(1.0); shot("02_erweitert_unten"); app._canvas.yview_moveto(0.0); app.reiter.zeige("text")

text = "Hallo echtes Tk – Grüße!"
for u in (1, 2, 3):
    app.until.set(u); app.outFormat.set("text"); app._set_text(app.input, text)
    btn["Verschlüsseln"].invoke(); wait_idle()
    app._set_text(app.input, app.output.get("1.0", "end-1c")); btn["Entschlüsseln"].invoke(); wait_idle()
    check(app.output.get("1.0", "end-1c") == text, f"Stufe {u}: Encodieren/Decodieren über die echte Ereignisschleife")
if N.deps.HAS_NP:
    app.until.set(2); app.wav_cr.set("1/2 (Standard)"); app.tempo.set(N._wav_tempi(0)[4]); pump(0.1)
    check(app.audio_mode.get() == "ofdm" and "breit" in str(app.preset_lbl.cget("text")) and app._ofdm_settings()["pid"] == 2,
          f"Tempo Stufe 5 (QPSK breit) + Fehlerschutz 1/2: OFDM ({app.tempo.get()})")
    app.outFormat.set("wav"); app._set_text(app.input, "OFDM im echten Tk")
    NEXT["save"] = P("msg.wav"); btn["Verschlüsseln"].invoke(); wait_idle()
    NEXT["opens"] = [P("msg.wav")]; app._set_text(app.input, ""); btn["Laden…"].invoke(); wait_idle()
    btn["Entschlüsseln"].invoke(); wait_idle()
    check(app.output.get("1.0", "end-1c") == "OFDM im echten Tk", "OFDM-WAV speichern, laden, decodieren")
    app.outFormat.set("text")
    NEXT["save"] = P("test.wav"); btn["Kanaltest-WAV erzeugen…"].invoke(); wait_idle()
    NEXT["open"] = P("test.wav"); btn["Kanaltest auswerten…"].invoke(); wait_idle()
    check(app._test_view is not None and app._test_view["rec"]["best"] is not None, "Kanaltest-Auswertung (Tabelle, Grafik)")
    shot("03_kanaltest")
    app._test_view["win"].destroy(); pump()

# ---------------------------------------------------------------- Live-Funk mit Direktverbindung
Q.more_btn.invoke(); pump(0.6)
L = app._live
check(L is not None and L.alive() and not errors, "Fenster Live-Funk (mit Direktverbindung, scrollbar)")
L.win.geometry("1080x900+20+0"); pump(0.5)
shot("04_live_funk_oben")
c = L.chat
for st in ("startet", "frei", "ruft", "verbindet", "verbunden"):
    c.set_state(st); pump(0.05)
c.recv_dir = P("empfang")
os.makedirs(P("empfang"), exist_ok=True)
foto = P("empfang/foto.jpg")
with open(foto, "wb") as f: f.write(b"\xff\xd8\xff" + os.urandom(3000))
bund = ("aaaaa-bbbbb-ccccc-ddddd-eeeee-fffff",) * 2 + ("aaaaa-bbbbb-ccccc-ddddd-eeeee-fffff-ggggg-hhhhh-iiiii",) * 2
for kind, d in (("pegel", -22.0),
                ("link", {"zustand": "verbunden", "text": "Verbunden – Schlüssel getauscht (X25519 + ML-KEM-768). Vergleichscode folgt – vorlesen und vergleichen!"}),
                ("link_sas", {"code": "482 913", "pq": True, "bund": bund, "kennung": "A1B2-C3D4-E5F6-0718"}),
                ("link_text", {"text": "Laut und deutlich – schick die Karte!", "tid": 1}),
                ("link_eingereiht", {"tid": 2, "label": "Datei „karte.pdf“", "art": "datei"}),
                ("link_fortschritt", {"richtung": "aus", "tid": 2, "fertig": 31, "gesamt": 84, "name": "karte.pdf", "art": "datei",
                                      "groesse": 20000}),
                ("link_status", {"zustand": "verbunden", "senden": {"pid": 0, "b": 6, "ri": 2}, "kbps": 9.2, "stufe": 8,
                                 "empfangen": {"pid": 0, "b": 8, "ri": 1}, "reserve": 3.0, "snr_db": 24.6, "duplex": False,
                                 "modus": "kex", "pq": True}),
                ("senden", "Direktverbindung: Quittung, 42 Segmente + Probe"),
                ("link_datei", {"name": "foto.jpg", "path": foto, "typ": "Bild: JPEG", "tid": 3, "groesse": 3003}),
                ("link_gesendet", {"tid": 2, "art": "datei", "name": "karte.pdf", "groesse": 20000})):
    L._event(kind, d)
c.log("Hallo, hörst du mich?", "me", who="Ich")
L.canvas.yview_moveto(1.0); shot("05_live_direktverbindung")
check(str(c.send_btn.cget("state")) == "normal" and c.received == [foto] and "482 913" in c.sas_txt.get()
      and str(c.sas_ok_btn.cget("state")) == "normal" and "Stufe 8/10" in c.tempo_txt.get() and not errors,
      "Direktverbindung: Zustände, Chat, Tempo (Stufe), Vergleichscode, empfangene Datei")
c.set_state("aus"); L.close(); pump()
check(app._live is None, "Fenster Live-Funk schließt sauber")
# ---------------------------------------------------------------- Live-Leiste im Hauptfenster
import types
L = Q._ensure(); pump(0.3)
check(L.win.state() == "withdrawn" and not errors, "Live-Leiste: Fenster Live-Funk läuft versteckt im Hintergrund")
L.runner = types.SimpleNamespace(call=lambda f: None, stop=lambda: None)          # (ohne Soundkarte: nur die Anzeige)
for st in ("startet", "frei", "ruft", "verbindet"):
    L.chat.set_state(st); pump(0.05)
check(str(Q.connect_btn.cget("state")) == "disabled" and str(Q.stop_btn.cget("state")) == "normal", "verbindet: „Live verbinden“ gesperrt, „Trennen“ frei")
L._event("link", {"zustand": "verbunden", "text": "Verbunden – Schlüssel getauscht."})
L._event("link_sas", {"code": "205 771", "pq": True, "bund": bund, "kennung": "0000-1111-2222-3333"}); pump(0.3)
app.show_details.set(False); app._toggle_details(); app._canvas.yview_moveto(0.0); pump(0.3)
check("205 771" in Q.state_txt.get() and Q.sas_btn.winfo_ismapped() and fully_visible(Q.sas_btn, app),
      "Vergleichscode steht in der Leiste, Knopf „Code stimmt“ erscheint")
shot("07_live_leiste_code")
L.chat.sas_bund = None; Q.update(); pump(0.2)
check(not Q.sas_btn.winfo_ismapped() and str(Q.send_btn.cget("state")) == "normal" and "Verbunden" in Q.state_txt.get(),
      "nach „Code stimmt“: Code weg, Senden frei")
app._set_text(app.output, "")
L._event("link_text", {"text": "Code stimmt bei mir: 205 771", "tid": 4}); pump(0.2)
check(app.output.get("1.0", "end-1c") == "Gegenstelle: Code stimmt bei mir: 205 771" and "205 771" in Q.last_txt.get() and not errors,
      "Nachricht der Gegenstelle steht in der Ausgabe")
shot("08_live_leiste_verbunden")
L.runner = None; L.chat.set_state("aus"); pump(0.1)
check(str(Q.connect_btn.cget("state")) == "normal" and str(Q.send_btn.cget("state")) == "disabled", "aus: wieder „Live verbinden“")
app.show_help(); pump(); shot("06_hilfe")
for t in app.winfo_children():
    if isinstance(t, tk.Toplevel) and (app._live is None or t is not app._live.win): t.destroy()
pump()

app.save_settings()
check(not errors, "keine Tk-Fehler" + ("" if not errors else ": " + errors[0]))
app._on_close()
shutil.rmtree(D, ignore_errors=True)
print("\nTk: " + ("ALLE OK" if not fails else f"{fails} FEHLER") + f"  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
