"""GUI-Rauchtest 3.3 (OFDM): echte App-Klasse und Callbacks, Hintergrund-Thread – nur Tk ist ersetzt (fake_tk)."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_tk")); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), ".."), "NEW")
from tkinter import filedialog, messagebox
app = N.App()
btn = {b.kw.get("text"): b for b in app._buttons}
fails = 0
def check(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name)
    if not c: fails += 1; print("   status:", app.status.get(), "\n   msgs:", messagebox.LOG[-2:])
def out(): return app.output.get("1.0", "end-1c")
def inp(): return app.input.get("1.0", "end-1c")
P = lambda n: os.path.join(HERE, n)

check("Kanaltest-WAV erzeugen…" in btn and "Kanaltest auswerten…" in btn, "Kanaltest-Knöpfe vorhanden")
import re as _re
check(app.audio_mode.get() == "ofdm" and _re.match(r"≈ \d+,\d kbit/s netto · braucht ≈ \d+ dB SNR je Träger", app.ofdm_rate_lbl.kw["text"]),
      f"Standard BFSK, OFDM-Anzeige mit Netto-Rate und nötiger SNR (Dezimalkomma): {app.ofdm_rate_lbl.kw['text']}")
app.ofdm_mod.set(N.OFDM_MOD_LABELS[4]); app.ofdm_rate.set("5/6")
check("13,6 kbit/s" in app.ofdm_rate_lbl.kw["text"] and N.OFDM_MOD_LABELS[4] == "256-QAM (8 Bit/Symbol)", "256-QAM (8 Bit/Symbol) 5/6 -> 13,6 kbit/s")
app.ofdm_mod.set(N.OFDM_MOD_LABELS[5]); app.ofdm_rate.set("3/4")
check("15,3 kbit/s" in app.ofdm_rate_lbl.kw["text"] and "28 dB" in app.ofdm_rate_lbl.kw["text"], f"1024-QAM 3/4 im 3-kHz-Band -> 15,3 kbit/s, braucht ≈ 28 dB ({app.ofdm_rate_lbl.kw['text']})")
app.ofdm_mod.set(N.OFDM_MOD_LABELS[4]); app.ofdm_rate.set("5/6"); app.ofdm_prof.set(N.OFDM_PROF_LABELS[2])
check("23,8 kbit/s" in app.ofdm_rate_lbl.kw["text"] and "5 kHz" in app.ofdm_rate_lbl.kw["text"], "P2 -> 23,8 kbit/s mit Hinweis auf 5 kHz")
app.ofdm_lead.set("abc"); check("keine gültige Zahl" in app.ofdm_rate_lbl.kw["text"], "ungültiger Vorlauf wird angezeigt")
app.ofdm_lead.set("0.5"); app.ofdm_prof.set(N.OFDM_PROF_LABELS[0]); app.ofdm_mod.set(N.OFDM_MOD_LABELS[3]); app.ofdm_rate.set("3/4")

# Encodieren als OFDM-WAV, Laden, Decodieren – Stufen 3 und 1
app.audio_mode.set("ofdm"); app.outFormat.set("wav")
for u, msg in ((3, "Über Funk mit 64-QAM 3/4! Grüße 😀"), (1, "Stufe eins über OFDM")):
    app.until.set(u); app._set_text(app.input, msg)
    wp = P(f"_gui_ofdm{u}.wav"); filedialog.NEXT["save"] = wp; btn["Verschlüsseln"].invoke()
    check(os.path.exists(wp) and "OFDM P0" in app.status.get() and "zur Probe wieder entschlüsselt" in app.status.get(), f"Stufe {u}: OFDM-WAV gespeichert – {app.status.get()[:120]}…")
    app.until.set(2 if u == 1 else 1); app._set_text(app.input, "")
    filedialog.NEXT["open"] = wp; btn["Laden…"].invoke()
    check("Aufnahme fehlerfrei gelesen: OFDM" in app.status.get() and app._until_val() == (2 if u == 1 else 1), f"Stufe {u}: Laden erkennt OFDM; der eingestellte Schutz bleibt, wie er ist ({app._until_val()})")
    btn["Entschlüsseln"].invoke(); check(out() == msg, f"Stufe {u}: decodiert")
# Kanaltest
tp = P("_gui_test.wav"); filedialog.NEXT["save"] = tp; btn["Kanaltest-WAV erzeugen…"].invoke()
check(os.path.exists(tp) and "Kanaltest-WAV gespeichert" in app.status.get(), "Kanaltest-WAV erzeugt")
filedialog.NEXT["open"] = tp; btn["Kanaltest auswerten…"].invoke()
st = getattr(app, "_test_view", None)
check(st is not None and st["rec"]["best"]["pid"] == 2 and st["rec"]["best"]["b"] == 10 and len(st["tree"].rows) == 9,
      "Kanaltest ausgewertet: 9 Zeilen (Band × Pegel), Empfehlung P2 1024-QAM 5/6")
st["margin"].set("6 dB"); check(st["rec"]["margin"] == 6.0 and st["rec"]["best"]["reserve"] >= 6, "Sicherheitsabstand 6 dB wird neu berechnet")
st["margin"].set("2 dB")
app.audio_mode.set("bfsk"); app.outFormat.set("text")
app._apply_test_rec(st["rec"])
check(app.audio_mode.get() == "ofdm" and app.outFormat.get() == "wav" and app.ofdm_prof.get() == N.OFDM_PROF_LABELS[2]
      and app.ofdm_mod.get() == "1024-QAM (10 Bit/Symbol)" and app.ofdm_rate.get() == "5/6" and app.ofdm_level.get() == "0 dB",
      "„Empfehlung übernehmen“ stellt Verfahren, Band, Modulation, Rate, Pegel und Ausgabe-Format ein")
app._test_view = None; filedialog.NEXT["open"] = tp; btn["Laden…"].invoke()
check(app._test_view is not None and len(app._test_view["rec"]["rows"]) == 9, "Kanaltest-WAV über „Laden…“ öffnet die Auswertung")
# Schlüsselbund als OFDM-WAV mit OFDM-Einstellungen
app.ofdm_prof.set(N.OFDM_PROF_LABELS[1]); app.ofdm_mod.set(N.OFDM_MOD_LABELS[2]); app.ofdm_rate.set("2/3"); app.ofdm_level.set("−9 dB"); app.ofdm_lead.set("1.5")
fp1 = app.fingerprint.get(); m3 = app.master3.get()
bw = P("_gui_bund_ofdm.wav"); filedialog.NEXT["save"] = bw; btn["In Datei speichern…"].invoke()
check(os.path.exists(bw) and "gespeichert" in app.status.get(), "Schlüsselbund als OFDM-WAV gespeichert")
app.master3.set("weg"); app.audio_mode.set("bfsk"); app.ofdm_mod.set(N.OFDM_MOD_LABELS[0]); app.ofdm_lead.set("0.5")
filedialog.NEXT["open"] = bw; btn["Aus Datei laden…"].invoke()
check(app.master3.get() == m3 and app.fingerprint.get() == fp1 and app.audio_mode.get() == "ofdm" and app.ofdm_mod.get() == N.OFDM_MOD_LABELS[2]
      and app.ofdm_rate.get() == "2/3" and app.ofdm_level.get() == "−9 dB" and app.ofdm_lead.get() == "1.5" and "OFDM" in app.status.get(),
      "Schlüsselbund-WAV (OFDM) geladen: Geheimnisse + OFDM-Einstellungen zurück")
app.master3.set("weg2"); messagebox.ANSWER["yesno"] = True; filedialog.NEXT["open"] = bw; btn["Laden…"].invoke()
check(app.master3.get() == m3 and any(l[0] == "ask" for l in messagebox.LOG[-3:]), "Bund-WAV über „Laden…“: Nachfrage, dann geladen")
# Fehlerfälle
app.sr.set("8000"); app.ofdm_prof.set(N.OFDM_PROF_LABELS[2]); app.audio_mode.set("ofdm"); app.outFormat.set("wav"); app._set_text(app.input, "x")
n = len(messagebox.LOG); btn["Verschlüsseln"].invoke()
check(len(messagebox.LOG) > n and "12000" in messagebox.LOG[-1][2], "P2 mit sr 8000 -> verständliche Meldung")
app.sr.set("48000")
N.deps.HAS_NP = False
try:
    n = len(messagebox.LOG); btn["Verschlüsseln"].invoke(); check(len(messagebox.LOG) > n and "numpy" in messagebox.LOG[-1][2], "ohne numpy: Meldung „pip install numpy“")
    n = len(messagebox.LOG); btn["Kanaltest-WAV erzeugen…"].invoke(); check(len(messagebox.LOG) > n and "numpy" in messagebox.LOG[-1][2], "ohne numpy: Kanaltest meldet numpy")
finally:
    N.deps.HAS_NP = True
app.show_help(); check("14. Ton-Dateien und Kanaltest" in N.HELP_TEXT and "OFDM" in N.HELP_TEXT and "Kanaltest-WAV erzeugen…" in N.HELP_TEXT,
                      "Hilfe erklärt Ton-Dateien und Kanaltest (Kapitel 14)")
print("\nGUI 3.3:", "ALLE OK" if not fails else f"{fails} FEHLER")
for f in ("_gui_ofdm3.wav", "_gui_ofdm1.wav", "_gui_test.wav", "_gui_bund_ofdm.wav"):
    try: os.remove(P(f))
    except OSError: pass
sys.exit(1 if fails else 0)
