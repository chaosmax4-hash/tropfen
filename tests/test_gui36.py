"""GUI 3.6/3.7 (fake_tk, echte App-Klasse, echte Threads):
   • EINE Ansicht (3.7: keine einfache Ansicht, keine Startauswahl); „Mehr…“ der Live-Leiste öffnet das Fenster Live-Funk; das Fenster
     enthält Live-Funk UND Direktverbindung (eine Engine): Prüfungen vor dem Start, Einstellungen merken, zwei
     Programme verbinden sich über eine Ersatz-Soundkarte (Chat, Datei, Trennen, neu verbinden, Schließen trennt
     ordentlich), Live-Funk-Senden ist während einer Verbindung gesperrt, Schlüsseltausch mit Vergleichscode ->
     gemeinsamer Schlüsselbund -> nächste Verbindung ohne Code;
   • 3.7 Ton: „Funkgerät“ × „Tempo“ setzt Band/Modulation/Coderate, Einzelwerte unter „Details“, Einstellungen gemerkt;
   • 3.7 Live-Leiste im Hauptfenster: zwei Programme mit VERSCHIEDENEN Schlüsseln – je „Live verbinden“, „Code stimmt“,
     „Senden“ (höchstens 3 Klicks), Empfangenes in der Ausgabe, danach Verbindung ohne Code, Programmende trennt.
   Aufruf: python3 test_gui36.py ..  [schnell]"""
import sys, os, time, shutil, tempfile, types
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_tk")); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
D = tempfile.mkdtemp(prefix="tropfen36g_")
os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json")
os.environ["HOME"] = D
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
QUICK = len(sys.argv) > 2 and sys.argv[2] == "schnell"
from tkinter import filedialog, messagebox
import numpy as np
from fake_air import Air, FakeSD

fails = 0
T0 = time.time()
rng = np.random.default_rng(3606)
P = lambda n: os.path.join(D, n)
FS = 24000


def check(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c:
        fails += 1; print("   msgs:", messagebox.LOG[-2:])


def buttons(a): return {b.kw.get("text"): b for b in a._buttons}


class Sched:
    """Ersatz für Tk.after: Rückrufe laufen erst, wenn der Test pumpt (wie die echte Ereignisschleife)."""

    def __init__(self): self.q = []

    def after(self, ms, fn): self.q.append((time.time() + ms / 1000, fn))

    def pump(self, until, limit_s):
        end = time.time() + limit_s
        while time.time() < end:
            now = time.time()
            due = [x for x in self.q if x[0] <= now]; self.q = [x for x in self.q if x[0] > now]
            for _t, fn in due: fn()
            if until(): return True
            time.sleep(0.01)
        return False


S = Sched()


def new_app(name="haupt"):
    """Jede „Station“ bekommt ihren eigenen Einstellungsordner (dort liegt auch ihr automatischer Schlüsselbund)."""
    os.environ["TROPFEN_CONFIG"] = os.path.join(D, f"cfg_{name}", "einstellungen.json")
    a = N.App(); a.after = S.after
    return a


def idle(a, t=120):
    S.pump(lambda: False, 0.05)
    return S.pump(lambda: not a._busy_flag, t)


def fp_fertig(*apps, t=90):
    """(3.9.7, E4) Der Fingerabdruck kommt aus der langsamen Ableitung und wird im Hintergrund berechnet – warten, bis
       alle Fenster ihn zeigen (statt „wird berechnet …“)."""
    return S.pump(lambda: all(not a.fingerprint.get().endswith("…") for a in apps), t)


def out(w): return w.output.get("1.0", "end-1c")


# ---------------------------------------------------------------- 0. erweiterte Ansicht
N.App.title = lambda self, t=None: self.kw.__setitem__("title", t) if t is not None else self.kw.get("title")
app = new_app()
names = [b.kw.get("text") for b in app._buttons]
check("Erweiterte Ansicht" not in (app.kw.get("title") or "") and not hasattr(N.App, "show_simple")
      and not hasattr(N.App, "choose_view") and not hasattr(N.App, "start_view"), f"eine Ansicht, keine Startauswahl – Titel: „{app.kw.get('title')}“")
check("Live-Funk…" not in names and "Direktverbindung…" not in names and app.quick.connect_btn is not None
      and all(k in names for k in ("Verschlüsseln", "Entschlüsseln", "Laden…", "Kanaltest-WAV erzeugen…",
                                   "Datei verschlüsseln…", "Als Ton-Datei für Funk…", "Nachschub-WAV…")),
      "Hauptfenster: Live-Leiste statt Knopf „Live-Funk…“, alles andere wie bisher")
check(app.open_link == app.open_live, "alter Aufruf open_link öffnet dasselbe Fenster")

# ---------------------------------------------------------------- 1. Fenster Live-Funk mit Direktverbindung
app.open_live(); lw = app._live
check(lw is not None and len(lw.send_btns) == 5 and lw.start_btn and lw.chat.connect_btn and lw.chat.sas_ok_btn
      and lw.chat.send_btn.kw.get("state") == "disabled", "ein Fenster: Live-Funk-Teil wie bisher + Direktverbindung (Chat, Dateien, Vergleichscode)")
check(not hasattr(lw, "ptt_frame") and lw.ptt_mode.get() == N.PTT.MODES["vox"] and lw.in_dev is app.quick.in_name
      and app.bitInvert in (lw.app.bitInvert,), "(3.8.5) keine Sendetaste mehr; Geräte = dieselben wie die Live-Leiste")
lw.guard.set("2.5"); lw.duplex.set(True); lw.kex.set(True); lw.chat.recv_dir = P("empf_x")
lw.close()
check(app._live is None and app._config.get("guard_s") == 2.5
      and app._config.get("link_duplex") is True and app._config.get("link_kex") is True and app._config.get("link_dir") == P("empf_x"),
      "Schließen: Geräte- und Verbindungs-Einstellungen gehen ans Hauptfenster")
app.open_live(); lw = app._live
check(lw.guard.get() == "2.5" and lw.duplex.get() and lw.kex.get()
      and lw.chat.recv_dir == P("empf_x"), "… und kommen beim nächsten Öffnen wieder")
n = len(messagebox.LOG); lw.start()
check(len(messagebox.LOG) > n and any(x in messagebox.LOG[-1][2] for x in ("sounddevice", "libportaudio2")) and lw.runner is None,
      "ohne sounddevice/PortAudio: klare Meldung statt Absturz")
fake = types.ModuleType("sounddevice")


class _Stream:
    def start(self): pass

    def stop(self): pass

    def close(self): pass


fake.InputStream = lambda **kw: _Stream()
fake.query_devices = lambda: []
fake.play = lambda *a, **k: None
fake.wait = lambda: None
sys.modules["sounddevice"] = fake
lw.ptt_mode.set(N.PTT.MODES["vox"])
lw.max_tx.set("5"); n = len(messagebox.LOG); lw.start()
check(len(messagebox.LOG) > n and "15" in messagebox.LOG[-1][2] and lw.runner is None, "„längste Sendung“ 5 s: Meldung")
lw.max_tx.set("0"); lw.guard.set("abc"); n = len(messagebox.LOG); lw.start()
check(len(messagebox.LOG) > n and "Pause vor dem Senden" in messagebox.LOG[-1][2] and lw.runner is None, "ungültige Pause vor dem Senden: Meldung")
lw.guard.set("1")
n = len(messagebox.LOG); lw.chat.msg.set("hallo"); lw.chat.send_text()
check(len(messagebox.LOG) > n and "verbinden" in messagebox.LOG[-1][2].lower(), "Chat ohne Verbindung: Hinweis")
lw.start()
check(S.pump(lambda: lw.runner is not None, 30) and lw.chat.state == "frei", "Empfang läuft (Ersatz-Soundkarte), Direktverbindung bereit")
lw.stop(); lw.close()

# ---------------------------------------------------------------- 2. Rahmen einer Direktverbindung stören Live-Funk und „Laden…“ nicht
pkt = N.link_pack(N.K_CONNECT, N.FL_INIT, b"\x01\x02\x03\x04", 1, os.urandom(90), 0.0, None)    # (3.9.7) Ruf ohne Prüfwert
sig = N.ofdm_tx_frames([(pkt, N.PTYPE_LINK)], 0, 2, 0, FS, 0.5, 0.0)
eng = N.LiveEngine(FS, "layered")
evs = []
x = np.concatenate([np.zeros(FS // 2), sig, np.zeros(FS)])
for i in range(0, len(x), FS // 10):
    eng.feed(x[i:i + FS // 10]); evs += eng.step()
check(not any(k == "nachricht" for k, _d in evs), "Live-Funk ignoriert Rahmen einer Direktverbindung")
with open(P("link_aufnahme.wav"), "wb") as f: f.write(N.to_wav_bytes(np.concatenate([sig, np.zeros(FS // 2)]), FS))
filedialog.NEXT["opens"] = [P("link_aufnahme.wav")]; n = len(messagebox.LOG)
buttons(app)["Laden…"].invoke(); idle(app, 60)
check(len(messagebox.LOG) > n and "Direktverbindung" in messagebox.LOG[-1][2] and "nur live lesen" in messagebox.LOG[-1][2],
      f"Laden einer Direktverbindungs-Aufnahme: verständliche Meldung („{messagebox.LOG[-1][2][:80]}…“)")
filedialog.NEXT["opens"] = None

# ---------------------------------------------------------------- 3. zwei Programme (erweiterte Ansicht) verbinden sich
air = Air(FS)
buttons(app)["Alle neu würfeln…"].invoke(); idle(app, 30); filedialog.NEXT["save"] = P("bund.json"); buttons(app)["In Datei speichern…"].invoke(); idle(app, 30); fp_fertig(app)
fp_bund = app.fingerprint.get()


def station(name, bund=P("bund.json")):
    a = new_app(name)
    if bund:
        filedialog.NEXT["open"] = bund; buttons(a)["Aus Datei laden…"].invoke(); idle(a, 30); fp_fertig(a)
    a.sr.set(str(FS)); a.ofdm_lead.set("0.5")
    a.open_live()
    w = a._live
    w.fs.set(str(FS)); w.ptt_pre.set("0"); w.ptt_post.set("0"); w.guard.set("1"); w.max_tx.set("0")
    w.ptt_mode.set(N.PTT.MODES["vox"]); w.ptt_port.set(""); w.kex.set(False); w.duplex.set(False); w.stufen.set("frei")
    w.chat.recv_dir = P(f"empfang_{name}")
    attach(w, name)
    return a, w


def attach(w, name):
    def mk(eng, in_dev, out_dev, ptt, pre_s, post_s, max_tx_s, _n=name):
        r = N.LiveRunner(eng, in_dev, out_dev, ptt, pre_s, post_s, max_tx_s)
        r.sd = FakeSD(air, _n); air.attach(_n, eng)
        return r
    w.make_runner = mk


(aA, A_), (aB, B_) = station("A"), station("B")
check(aA.fingerprint.get() == aB.fingerprint.get() == fp_bund, "beide Hauptfenster: derselbe Schlüsselbund")
B_.start()
ok = S.pump(lambda: B_.chat.state == "frei", 60)
check(ok and B_.runner is not None and B_.start_btn.kw.get("state") == "disabled", "B: Empfang gestartet (Schlüssel abgeleitet)")
A_.chat.connect()                                  # startet den Empfang selbst und ruft
ok = S.pump(lambda: A_.chat.state == "verbunden" and B_.chat.state == "verbunden", 240)
check(ok and A_.chat.send_btn.kw.get("state") == "normal" and A_.chat.disconnect_btn.kw.get("state") == "normal"
      and A_.chat.connect_btn.kw.get("state") == "disabled" and any("gleicher Schlüsselbund" in l for l in A_.chat.lines),
      f"A ruft, B nimmt an: verbunden, gleicher Schlüsselbund ({air.t / FS:.0f} s Funkzeit)")
A_.chat.msg.set("Hallo B, hörst du mich?"); A_.chat.send_text()
B_.chat.msg.set("Laut und deutlich!"); B_.chat.send_text()
ok = S.pump(lambda: any("Gegenstelle: Hallo B" in l for l in B_.chat.lines) and any("Gegenstelle: Laut und deutlich" in l for l in A_.chat.lines)
            and sum("angekommen" in l for l in A_.chat.lines + B_.chat.lines) >= 2, 240)
check(ok, f"Chat in beide Richtungen, beide zugestellt ({air.t / FS:.0f} s Funkzeit)")
bild = P("bild.png")
with open(bild, "wb") as f: f.write(b"\x89PNG\r\n\x1a\n" + rng.bytes(6000 if QUICK else 24000))
B_.chat.send_file(bild)
ok = S.pump(lambda: A_.chat.received and any("angekommen: Datei" in l for l in B_.chat.lines), 400)
got = A_.chat.received[0] if A_.chat.received else ""
check(ok and os.path.basename(got) == "bild.png" and os.path.dirname(got) == P("empfang_A")
      and open(got, "rb").read() == open(bild, "rb").read(),
      f"Datei B -> A direkt im Empfangsordner, identisch ({air.t / FS:.0f} s Funkzeit)")
check("kbit/s" in A_.chat.tempo_txt.get() and "Senden:" in A_.chat.tempo_txt.get(), f"Tempo-Anzeige: {A_.chat.tempo_txt.get()[:90]}")
A_.msg.set("Oben getippt, über die Verbindung")      # (3.9.5) obere „Nachricht senden“ geht während der Verbindung direkt
n = len(messagebox.LOG); A_.send_message(True)
ok = S.pump(lambda: any("Gegenstelle: Oben getippt, über die Verbindung" in l for l in B_.chat.lines), 240)
check(ok and len(messagebox.LOG) == n and A_.msg.get() == "", "obere „Nachricht senden“ während der Verbindung: geht über die Direktverbindung, kommt an")
A_.send_test()                                     # (3.8) Qualitätstest während der Verbindung = Test der Verbindung
ok = S.pump(lambda: any("Qualitätstest fertig" in l for l in A_.chat.lines), 240)
check(ok, "„Qualitätstest“ im Fenster während der Verbindung: misst beide Richtungen, Ergebnis im Verlauf")
A_.chat.disconnect()
ok = S.pump(lambda: A_.chat.state == "getrennt" and B_.chat.state == "getrennt", 90)
check(ok and A_.chat.send_btn.kw.get("state") == "disabled" and A_.chat.connect_btn.kw.get("state") == "normal",
      "Trennen: beide Seiten getrennt, Senden gesperrt")
B_.chat.connect()
ok = S.pump(lambda: A_.chat.state == "verbunden" and B_.chat.state == "verbunden", 240)
check(ok, f"erneut verbunden (B ruft) ({air.t / FS:.0f} s Funkzeit)")
A_.close()                                         # Fenster schließen während der Verbindung
ok = S.pump(lambda: B_.chat.state == "getrennt" and any("Gegenstelle hat die Verbindung getrennt" in l for l in B_.chat.lines)
            and aA._live is None, 60)
check(ok, "Fenster schließen trennt ordentlich – die Gegenstelle erfährt es sofort")

# ---------------------------------------------------------------- 4. Schlüsseltausch in der erweiterten Ansicht
aA.master2.set("NUR-A-WEISS-DAS")
aA.open_live(); A_ = aA._live
A_.fs.set(str(FS)); A_.ptt_pre.set("0"); A_.ptt_post.set("0"); A_.ptt_mode.set(N.PTT.MODES["vox"]); A_.ptt_port.set("")
A_.guard.set("1"); A_.max_tx.set("0"); A_.kex.set(False); A_.duplex.set(False); A_.stufen.set("frei"); attach(A_, "A")
A_.chat.connect()
ok = S.pump(lambda: A_.chat.state == "getrennt" and any("ANDEREN Schlüsselbund" in l for l in A_.chat.lines)
            and any("ANDEREN Schlüsselbund" in l for l in B_.chat.lines), 240)     # (E2) B erfährt es von A
check(ok and B_.chat.state != "verbunden" and any("abgelehnt" in l.lower() for l in B_.chat.lines),
      "anderer Schlüsselbund, Tausch aus: abgelehnt, beide Seiten sagen es klar")
A_.kex.set(True); B_.kex.set(True)
messagebox.ANSWER["yesno"] = True
A_.chat.connect()
ok = S.pump(lambda: A_.chat.sas and B_.chat.sas, 300)
check(ok and A_.chat.sas == B_.chat.sas and A_.chat.sas_ok_btn.kw.get("state") == "normal"
      and "Vergleichscode" in A_.chat.sas_txt.get(), f"Schlüsseltausch: beide zeigen den Vergleichscode „{A_.chat.sas}“")
A_.chat.sas_ok(); B_.chat.sas_ok()
S.pump(lambda: False, 3)
S.pump(lambda: aA.fingerprint.get() != fp_bund and aB.fingerprint.get() != fp_bund, 90); fp_fertig(aA, aB)
check(aA.fingerprint.get() == aB.fingerprint.get() != fp_bund and "gemerkt" in A_.chat.sas_txt.get(),
      "„Stimmt – Schlüssel merken“: beide Hauptfenster haben jetzt denselben NEUEN Schlüsselbund")
adA, adB = N.auto_load(aA._auto_dir), N.auto_load(aB._auto_dir)
check(adA and adB and adA[0]["pruefwert"] == adB[0]["pruefwert"]
      and N.bundle_fingerprint(adA[0]["s1_master"], adA[0]["s2_master"], adA[0]["s3_master"], adA[0]["extra"])
      == aA.fingerprint.get().split(": ")[1]
      and "Schlüsseltausch" in adA[1], "… und als automatischen Schlüsselbund gespeichert (für die einfache Ansicht)")
ok = S.pump(lambda: A_.keys is not None and A_.keys.fingerprint == aA.fingerprint.get().split(": ")[1]
            and B_.keys is not None and B_.keys.fingerprint == aB.fingerprint.get().split(": ")[1], 60)
check(ok and not any("Schlüsselbund geändert" in l for l in A_.chat.lines[-5:]),
      "laufende Verbindung bekommt die neuen Schlüssel für das nächste Mal (keine falsche Warnung)")
A_.chat.disconnect()
S.pump(lambda: A_.chat.state == "getrennt" and B_.chat.state == "getrennt", 90)
nl = len(A_.chat.lines)
A_.chat.connect()
ok = S.pump(lambda: A_.chat.state == "verbunden" and B_.chat.state == "verbunden", 240)
check(ok and A_.chat.sas is None and any("gleicher Schlüsselbund" in l for l in A_.chat.lines[nl:]),
      "nächste Verbindung: gleicher Schlüsselbund – ohne Vergleichscode")
A_.close(); S.pump(lambda: B_.chat.state == "getrennt" and aA._live is None, 60)
B_.stop(); B_.close()

# ---------------------------------------------------------------- 5. Ton: Tempo-Stufe × Fehlerschutz (3.8.5)
a1 = new_app("ton1")
check(a1.show_details.get() is False and getattr(a1._details, "packed", False) is False and a1.until.get() == 3,
      "Einzelwerte standardmäßig unter „Details“ versteckt; „Bis Stufe“ steht auf S3")
for k, cr in ((4, "1/2 (Standard)"), (8, "2/3"), (13, "5/6")):
    a1.wav_cr.set(cr); a1.tempo.set(N._wav_tempi(N.CR_NAMEN.index(cr.split()[0]))[k - 1])
    cur = a1._ofdm_settings(); p_, b_ = N.HAND_STUFEN[k - 1]
    check((cur["pid"], cur["b"], cur["ri"]) == (p_, b_, N.CR_NAMEN.index(cr.split()[0])) and a1.audio_mode.get() == "ofdm"
          and a1.tempo.get().startswith(f"Stufe {k}:"), f"Tempo {a1.tempo.get()} / Fehlerschutz {cr}")
    a1.input.delete("1.0", "end"); a1.input.insert("1.0", "Grüße 😀"); a1.outFormat.set("wav")
    filedialog.NEXT["save"] = P(f"ton_{k}.wav"); buttons(a1)["Verschlüsseln"].invoke(); idle(a1)
    filedialog.NEXT["opens"] = [P(f"ton_{k}.wav")]; buttons(a1)["Laden…"].invoke(); idle(a1)
    a1.output.delete("1.0", "end"); a1.outFormat.set("text"); buttons(a1)["Entschlüsseln"].invoke(); idle(a1)
    check(out(a1) == "Grüße 😀", f"… WAV encodieren, laden, decodieren (Stufe {k}, {cr})")
    filedialog.NEXT["opens"] = None
check("29,7 kbit/s" in a1.tempo.get(), f"höchste Stufe mit 5/6: knapp 30 kbit/s („{a1.tempo.get()}“)")
a1.ofdm_mod.set(N.OFDM_MOD_LABELS[2]); a1.ofdm_prof.set(N.OFDM_PROF_LABELS[1])
check(a1.tempo.get() == N.TEMPO_EIGEN and "Eigene" in a1.preset_lbl.kw.get("text", ""),
      "Einzelwert unter „Details“ geändert: Anzeige „eigene Einstellung“")
a1.wav_cr.set("2/3"); a1.tempo.set(N._wav_tempi(1)[6]); a1.show_details.set(True); a1._toggle_details()
os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg_ton1", "einstellungen.json"); a1.save_settings()
a2 = new_app("ton1")
check(a2.tempo.get().startswith("Stufe 7:") and a2.wav_cr.get() == "2/3" and a2.show_details.get() is True,
      "Tempo, Fehlerschutz und „Details“ werden gemerkt")

# ---------------------------------------------------------------- 6. Live-Leiste: Fremde verbinden sich in höchstens 3 Klicks
air.run = False
air = Air(FS)


def quick_station(name):
    a = new_app("quick" + name)
    a._config.update(live_fs=FS, guard_s=1.0, live_max_tx_s=0.0, ptt_pre_s=0.0, ptt_post_s=0.0, ptt_mode="vox")
    a.sr.set(str(FS)); a.ofdm_lead.set("0.5")
    q = a.quick
    w = q._ensure()                                   # (Test: Ersatz-Soundkarte einhängen – „Live verbinden“ nimmt dieses Fenster)
    w.chat.recv_dir = P(f"quick_{name}"); attach(w, name)
    return a, q


(xa, QA), (xb, QB) = quick_station("A"), quick_station("B")
xb.master2.set("NUR-B-KENNT-DAS")
check(xa.fingerprint.get() != xb.fingerprint.get() and xa._live.win.state() == "withdrawn",
      "zwei Programme mit VERSCHIEDENEN Schlüsseln; das Fenster Live-Funk bleibt versteckt")
check(QA.send_btn.kw.get("state") == "disabled" and QA.stop_btn.kw.get("state") == "disabled", "vor dem Verbinden: Senden gesperrt")
nmsg = len(messagebox.LOG)
QB.connect_btn.invoke(); QA.connect_btn.invoke()                           # Klick 1 auf beiden Seiten
ok = S.pump(lambda: QA.lw.chat.sas and QB.lw.chat.sas, 300)
check(ok and QA.lw.chat.sas == QB.lw.chat.sas and str(QA.lw.chat.sas) in QA.state_txt.get()
      and getattr(QA.sas_btn, "packed", False),
      f"„Live verbinden“ (1 Klick): Schlüsseltausch automatisch, Vergleichscode „{QA.lw.chat.sas}“ in der Leiste")
QA.sas_btn.invoke(); QB.sas_btn.invoke()                                   # Klick 2
S.pump(lambda: False, 2)
S.pump(lambda: xa.fingerprint.get() == xb.fingerprint.get() and not xa.fingerprint.get().endswith("…"), 90)   # (E4)
check(xa.fingerprint.get() == xb.fingerprint.get() and len(messagebox.LOG) == nmsg,
      "„Code stimmt“ (2. Klick): beide haben denselben Schlüsselbund – ohne jede Rückfrage")
check(any(v.startswith("Tausch ") for v in xa.kontakt_box.kw.get("values") or []) and xa.kontakt.get().startswith("Tausch "),
      "(3.8.6) getauschter Schlüsselbund steht automatisch unter „Gespeicherte Schlüsselbunde“")
ok = S.pump(lambda: QA.lw.chat.state == "verbunden" and QB.lw.chat.state == "verbunden", 240)
check(ok and QA.send_btn.kw.get("state") == "normal" and "Verbunden" in QA.state_txt.get(), "verbunden, Senden frei")
xa.input.delete("1.0", "end"); xa.input.insert("1.0", "Hallo aus dem Hauptfenster!")
QA.send_btn.invoke()                                                       # Klick 3
ok = S.pump(lambda: "Gegenstelle: Hallo aus dem Hauptfenster!" in out(xb), 240)
check(ok, "„Senden“ (3. Klick): Text aus dem Eingabefeld kommt bei der Gegenstelle in der AUSGABE an")
n = len(messagebox.LOG); xb.input.delete("1.0", "end"); QB.send_btn.invoke()
check(len(messagebox.LOG) > n and "Text schreiben" in messagebox.LOG[-1][2], "leeres Eingabefeld: Hinweis")
xb.input.insert("1.0", "Antwort von B"); QB.send_btn.invoke()
ok = S.pump(lambda: "Gegenstelle: Antwort von B" in out(xa), 240)
check(ok, "Antwort zurück, ebenfalls in der Ausgabe")
# (3.8) Tempo von Hand und Qualitätstest aus der Live-Leiste
lbl = N.tempo_choices(0)[3]
xa.live_tx_lbl.set(lbl)
ok = S.pump(lambda: QA.lw.runner is not None and getattr(QA.lw.runner, "eng", None) is not None
            and QA.lw.runner.eng.tx_fix == N.hand_mode(3, 0), 20)
check(ok, f"Live-Leiste „Tempo senden“ von Hand: gilt sofort in der laufenden Verbindung („{lbl}“)")
xa.live_tx_lbl.set(N.TEMPO_AUTO)
S.pump(lambda: QA.lw.runner.eng.tx_fix is None, 10)
check(QA.test_btn.kw.get("state") == "normal", "Knopf „Qualitätstest“ ist bei bestehender Verbindung frei")
QA.test_btn.invoke()
ok = S.pump(lambda: any("Qualitätstest angefordert" in l for l in QB.lw.chat.lines), 240)
check(ok, "„Qualitätstest“: die Gegenstelle nimmt ihn automatisch an")
QA.more()
check(xa._live.win.state() != "withdrawn", "„Mehr…“ zeigt das Fenster Live-Funk mit allen Einstellungen")
xa._live._on_x()
check(xa._live is not None and xa._live.win.state() == "withdrawn" and QA.lw.chat.state == "verbunden",
      "„X“ am Fenster: nur ausgeblendet, die Verbindung bleibt")
QA.stop_btn.invoke()
ok = S.pump(lambda: QA.lw.chat.state in ("getrennt", "aus") and QB.lw.chat.state == "getrennt", 90)
check(ok, "„Trennen“: beide Seiten getrennt")
ok = S.pump(lambda: not QA.lw.running(), 60)
check(ok and QA.send_btn.kw.get("state") == "disabled", "… danach ist Live aus (Trenn-Sendung zweimal raus), Senden gesperrt")
S.pump(lambda: not QA.lw.running(), 10)
QA.connect_btn.invoke()
ok = S.pump(lambda: QA.lw.chat.state == "verbunden" and QB.lw.chat.state == "verbunden", 240)
check(ok and QA.lw.chat.sas is None and "Code" not in QA.state_txt.get(), "nächstes Mal: 1 Klick, kein Code mehr")
xa._on_close()
ok = S.pump(lambda: xa._live is None, 60)
check(ok and any("trennen" in l.lower() for l in QA.lw.lines[-6:]), "Programm beenden: Trenn-Sendung geht raus, dann endet das Programm")
ok = S.pump(lambda: QB.lw.chat.state == "getrennt", 240)       # Halbduplex: sendet B gerade selbst, merkt B es am Ausbleiben
check(ok, "… und die Gegenstelle steht danach auf „getrennt“")
QB.lw.stop(); air.run = False

# ---------------------------------------------------------------- 7. (3.8) ohne Verbindung: Qualitätstest und Rundruf
air = Air(FS)
(ya, QC), (yb, QD) = quick_station("C"), quick_station("D")
air_names = {"C": "A", "D": "B"}
attach(QC.lw, "A"); attach(QD.lw, "B")
QC._start(lambda: None); QD._start(lambda: None)
ok = S.pump(lambda: QC.lw.runner is not None and QD.lw.runner is not None and QC.lw.chat.state == "frei", 60)
check(ok and QC.send_btn.kw.get("state") == "normal" and "an alle" in QC.state_txt.get(),
      "Live an ohne Verbindung: „Senden“ ist frei (Rundruf an alle, die zuhören)")
ya.audio_mode.set("bfsk")
QC.test_btn.invoke()
ok = S.pump(lambda: "empfiehlt" in QC.last_txt.get(), 120)
o = ya._ofdm_settings()
check(ok and ya.audio_mode.get() == "ofdm" and o["pid"] in (0, 1, 2),
      f"„Qualitätstest“ ohne Verbindung: die Gegenstelle antwortet automatisch, die Empfehlung ist übernommen "
      f"({QC.last_txt.get()[:90]}…)")
ya.input.delete("1.0", "end"); ya.input.insert("1.0", "Rundruf an alle")
yb.output.delete("1.0", "end")
QC.send_btn.invoke()
ok = S.pump(lambda: out(yb) == "Rundruf an alle", 240)
check(ok and "Nachricht empfangen" in QD.last_txt.get(),
      "Rundruf ohne Verbindung: kommt an und wird beim Empfänger gleich entschlüsselt (Ausgabe)")
ya.bitInvert.set(True); ya.bitReverse.set(True); yb.bitInvert.set(True); yb.bitReverse.set(True)
ya.input.delete("1.0", "end"); ya.input.insert("1.0", "Rundruf verdreht"); yb.output.delete("1.0", "end")
S.pump(lambda: QC.lw.sender is None or QC.lw.sender.finished, 120)
QC.send_btn.invoke()
ok = S.pump(lambda: out(yb) == "Rundruf verdreht", 240)
check(ok, "(3.8.5) „Invertieren“ + „Rückwärts“ auf beiden Seiten: Rundruf kommt trotzdem richtig an")
QC.lw.stop(); QD.lw.stop(); air.run = False
del sys.modules["sounddevice"]

shutil.rmtree(D, ignore_errors=True)
print("\nGUI 3.6/3.7: " + ("ALLE OK" if not fails else f"{fails} FEHLER") + f"  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
