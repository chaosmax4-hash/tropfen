"""GUI 3.4 (fake_tk, echte App-Klasse, echte Hintergrund-Threads): Fortschritt und Abbrechen, Dateien ver-/
   entschlüsseln, Datei per Funk, lange Nachricht als Sitzung über mehrere WAVs + Nachschub, Zweiwege-Kanaltest
   (Antwort-WAV -> Bericht übernehmen), Einstellungen merken (ohne Geheimnisse), Live-Funk-Fenster ohne Soundkarte.
   Aufruf: python3 test_gui34.py .."""
import sys, os, time, shutil, tempfile, threading
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_tk")); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
D = tempfile.mkdtemp(prefix="tropfen34g_")
os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json")
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
from tkinter import filedialog, messagebox, simpledialog
import numpy as np
app = N.App()
btn = {b.kw.get("text"): b for b in app._buttons}
fails = 0
T0 = time.time()


def check(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c:
        fails += 1; print("   status:", app.status.get()[:300], "\n   msgs:", messagebox.LOG[-2:])


def inp(): return app.input.get("1.0", "end-1c")
def out(): return app.output.get("1.0", "end-1c")
P = lambda n: os.path.join(D, n)
rng = np.random.default_rng(3403)

need = ("Datei verschlüsseln…", "Datei entschlüsseln…", "Als Ton-Datei für Funk…", "Nachschub-WAV…", "Dateien prüfen…")
check(all(k in btn for k in need) and app.quick.connect_btn is not None, f"neue Knöpfe: Dateien, Nachschub, Live-Funk (3.7: Live-Leiste) {[k for k in need if k not in btn]}")

# ---------------------------------------------------------------- 1. Fortschritt und Abbrechen
seen = []
orig_set = app.progress.set
app.progress.set = lambda v: (seen.append(v), orig_set(v))
app.until.set(3); app.outFormat.set("text"); app._set_text(app.input, "Abbruch-Test")
N.clear_secret_caches()
threading.Timer(0.4, app.cancel_job).start()
btn["Verschlüsseln"].invoke()
check("Abgebrochen" in app.status.get() and out() == "", f"Abbrechen während Argon2id: „{app.status.get()[:50]}…“, keine Ausgabe")
check(any(0 < v < 1 for v in seen), f"Fortschrittsbalken bewegt sich ({len(seen)} Aktualisierungen, max {max(seen):.2f})")
seen.clear()
btn["Verschlüsseln"].invoke()
check("Verschlüsselt (Stufe 3)" in app.status.get() and out() and seen and max(seen) == 1.0 and app.cancel_btn.kw.get("state") == "disabled",
      "danach normal encodiert, Balken voll, „Abbrechen“ wieder aus")
app.progress.set = orig_set

# ---------------------------------------------------------------- 2. Dateien
src = P("Film.mkv")
with open(src, "wb") as f: f.write(b"\x1a\x45\xdf\xa3V_AV1A_OPUS" + rng.bytes(3 << 20))
app.until.set(3)
filedialog.NEXT.update(open=src, save=src + ".trpf"); btn["Datei verschlüsseln…"].invoke()
from tropfen.core.filecrypt import peek_file as _kopf
check(os.path.exists(src + ".trpf") and _kopf(src + ".trpf")["stage"] == 3 and "AV1" in app.status.get(),
      f"Datei verschlüsseln (Stufe 3, Typ erkannt): {app.status.get()[:110]}…")
check("Standard" in app.status.get() or "Achtung" in app.status.get(), "Warnung bei Standard-Geheimnissen")
outd = P("aus"); os.makedirs(outd)
filedialog.NEXT.update(open=src + ".trpf", dir=outd); btn["Datei entschlüsseln…"].invoke()
check(os.path.exists(os.path.join(outd, "Film.mkv")) and open(os.path.join(outd, "Film.mkv"), "rb").read() == open(src, "rb").read()
      and "geprüft" in app.status.get(), "Datei entschlüsseln: Originalname, identisch")
app.master2.set("anders")
n = len(messagebox.LOG); btn["Datei entschlüsseln…"].invoke()
check(len(messagebox.LOG) > n and "Prüfung fehlgeschlagen" in messagebox.LOG[-1][2], "falscher Schlüssel: klare Fehlermeldung")
app.master2.set(N.DEFAULT_MASTER2)

# ---------------------------------------------------------------- 3. Datei per Funk
foto = P("Foto.jpg")
with open(foto, "wb") as f: f.write(b"\xff\xd8\xff\xe0" + rng.bytes(15000))
app.audio_mode.set("ofdm"); app.ofdm_prof.set(N.OFDM_PROF_LABELS[0]); app.ofdm_mod.set(N.OFDM_MOD_LABELS[3])
app.ofdm_rate.set("3/4"); app.max_wav_s.set("0"); app.frame_s.set("8")
filedialog.NEXT.update(open=foto, save=P("foto_funk.wav")); btn["Als Ton-Datei für Funk…"].invoke()
check(os.path.exists(P("foto_funk.wav")) and "Datei per Funk vorbereitet" in app.status.get() and app._last_session is not None,
      f"Datei per Funk: {app.status.get()[:100]}…")
# (seit 3.9.1) empfangene Dateien werden still mit den eingestellten Schlüsseln in den Empfangsordner entschlüsselt
emp = P("empfang"); os.makedirs(emp); app._config["link_dir"] = emp
messagebox.ANSWER["yesno"] = True
filedialog.NEXT.update(opens=[P("foto_funk.wav")], dir=emp); btn["Laden…"].invoke()
check(os.path.exists(os.path.join(emp, "Foto.jpg")) and open(os.path.join(emp, "Foto.jpg"), "rb").read() == open(foto, "rb").read(),
      f"Empfang: ohne Nachfrage entschlüsselt, als Foto.jpg im Empfangsordner ({app.status.get()[:80]}…)")
filedialog.NEXT["opens"] = None

# ---------------------------------------------------------------- 4. lange Nachricht: Sitzung, mehrere WAVs, Nachschub
msg = "Lange Funknachricht – Grüße! " * 400
app.until.set(2); app.outFormat.set("wav"); app._set_text(app.input, msg)
app.frame_s.set("4"); app.max_wav_s.set("12"); app.extra_pct.set("0")
filedialog.NEXT["save"] = P("lang.wav"); btn["Verschlüsseln"].invoke()
parts = sorted(f for f in os.listdir(D) if f.startswith("lang_") and f.endswith(".wav"))
check(len(parts) >= 3 and "WAVs gespeichert" in app.status.get() and "Sitzung" in app.status.get(),
      f"lange Nachricht -> {len(parts)} WAVs: {app.status.get()[:120]}…")
app._set_text(app.input, ""); app.until.set(1)
filedialog.NEXT["opens"] = [P(f) for f in parts[1:]]; btn["Laden…"].invoke()
check("es fehlen noch" in app.status.get() and inp() == "", f"eine WAV fehlt: „{app.status.get()[:90]}…“")
simpledialog.ANSWER["int"] = 3
filedialog.NEXT["save"] = P("nachschub.wav"); btn["Nachschub-WAV…"].invoke()
nparts = sorted(f for f in os.listdir(D) if f.startswith("nachschub") and f.endswith(".wav"))
check(nparts and "Nachschub gespeichert: 3 Pakete" in app.status.get(), "Nachschub-WAV: 3 neue Pakete")
filedialog.NEXT["opens"] = [P(f) for f in nparts]; btn["Laden…"].invoke()
check("Sitzung aus" in app.status.get() and inp(), f"mit Nachschub vollständig: {app.status.get()[:110]}…")
app.outFormat.set("text"); btn["Entschlüsseln"].invoke()
check(out() == msg, "lange Nachricht decodiert – identisch")
filedialog.NEXT["opens"] = None

# ---------------------------------------------------------------- 5. Zweiwege-Kanaltest
app.max_wav_s.set("0"); app.extra_pct.set("10"); app.frame_s.set("12")
tp = P("test.wav"); filedialog.NEXT["save"] = tp; btn["Kanaltest-WAV erzeugen…"].invoke()
filedialog.NEXT["open"] = tp; btn["Kanaltest auswerten…"].invoke()
st = app._test_view
filedialog.NEXT["save"] = P("antwort.wav"); st["reply_btns"][0].invoke()
check(os.path.exists(P("antwort.wav")) and "Antwort-WAV gespeichert" in app.status.get() and "Gegentest" in app.status.get(),
      "Antwort-WAV (Ergebnis + Gegentest) erzeugt")
app.ofdm_mod.set(N.OFDM_MOD_LABELS[0]); app.ofdm_prof.set(N.OFDM_PROF_LABELS[0]); app._test_view = None
messagebox.ANSWER["yesno"] = True
filedialog.NEXT.update(open=P("antwort.wav")); btn["Laden…"].invoke()
best = st["rec"]["best"]
check(app._test_view is not None and app.ofdm_prof.get() == N.OFDM_PROF_LABELS[best["pid"]]
      and app.ofdm_mod.get() == N.OFDM_MOD_LABELS[N.OFDM_MODS.index(best["b"])] and any(l[1] == "Bericht der Gegenstelle" for l in messagebox.LOG[-4:]),
      "Antwort laden: Bericht wird angezeigt und übernommen, Gegentest-Auswertung öffnet sich")

# ---------------------------------------------------------------- 6. Einstellungen merken – ohne Geheimnisse
app.sr.set("44100"); app.frame_s.set("7"); app.ofdm_decoder.set(N.DECODER_LABELS["layered"])
app.master1.set("GEHEIM-S1-xyz"); app.spitze.set(N.SPITZE_NAMES["sauber"])
app.save_settings()
raw = open(os.environ["TROPFEN_CONFIG"], encoding="utf-8").read()
app2 = N.App()
check(app2.sr.get() == "44100" and app2.frame_s.get() == "7" and app2._decoder() == "layered"
      and app2.spitze.get() == N.SPITZE_NAMES["sauber"] and app2.master1.get() == N.DEFAULT_MASTER1 and "GEHEIM" not in raw,
      "Einstellungen beim nächsten Start zurück, Geheimnisse NICHT gespeichert")
# (3.9.7, Grok C-03) die robusteste Coderate 1/3 (Index 4) bleibt – für OFDM und Ton-Datei; und fehlt ein OFDM-Wert in der
# Datei (alte/fremde Version), bleiben die anderen trotzdem erhalten
import json as _j
import tropfen.gui.app as _GA
from tropfen.audio.ofdm import OFDM_RATE_NAMES as _RN
app.ofdm_rate.set(_RN[4]); app.wav_cr.set(_GA.WAV_CR[4]); app.ofdm_mod.set(N.OFDM_MOD_LABELS[N.OFDM_MODS.index(2)])
app.save_settings()
app3 = N.App()
check(app3.ofdm_rate.get() == _RN[4] and app3.wav_cr.get() == _GA.WAV_CR[4],
      "Coderate 1/3 (OFDM und Ton-Datei) bleibt nach Neustart (Grok C-03)")
cj = _j.load(open(os.environ["TROPFEN_CONFIG"], encoding="utf-8")); cj["werte"].pop("ofdm_level_db", None)
open(os.environ["TROPFEN_CONFIG"], "w", encoding="utf-8").write(_j.dumps(cj))
app4 = N.App()
check(app4.ofdm_rate.get() == _RN[4] and app4.ofdm_mod.get() == N.OFDM_MOD_LABELS[N.OFDM_MODS.index(2)],
      "fehlt ein OFDM-Wert in der Datei, bleiben die anderen (Coderate, Modulation) erhalten (Grok C-03)")

# ---------------------------------------------------------------- 7. Live-Funk-Fenster ohne Soundkarte / ohne Sitzung
app.quick.more_btn.invoke()
lw = app._live
check(lw is not None and lw.alive(), "Live-Funk-Fenster öffnet sich")
n = len(messagebox.LOG); lw.start()
check(lw.runner is None and (len(messagebox.LOG) > n or any("fehlgeschlagen" in l for l in lw.lines)),
      f"ohne nutzbare Soundkarte: klare Meldung statt Absturz ({(messagebox.LOG[-1][2] if len(messagebox.LOG) > n else lw.lines[-1])[:80]}…)")
n = len(messagebox.LOG); lw.send_test()
check(len(messagebox.LOG) > n and "Empfang starten" in messagebox.LOG[-1][2], "Senden ohne laufenden Empfang: Hinweis")
lw.close()
check(app._live is None, "Live-Fenster schließt sauber")
app._last_session = None
n = len(messagebox.LOG); btn["Nachschub-WAV…"].invoke()
check(len(messagebox.LOG) > n and messagebox.LOG[-1][0] == "info", "Nachschub ohne Sitzung: Erklärung")
check("12. Live-Funk" in N.HELP_TEXT and "6. Dateien" in N.HELP_TEXT and "Amateurfunk ist Verschlüsseln verboten" in N.HELP_TEXT,
      "Hilfe: Live-Funk, Dateien und der Hinweis zum Recht")

shutil.rmtree(D, ignore_errors=True)
print("\nGUI 3.4: " + ("ALLE OK" if not fails else f"{fails} FEHLER") + f"  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
