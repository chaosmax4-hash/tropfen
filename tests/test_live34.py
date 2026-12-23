"""Live-Funk (Tropfen 3.4): laufender Empfang in beliebigen Blockgrößen, Stummschaltung beim Senden, Auto-Rate
   (Ruf + Probe -> Bericht -> Daten), Bestätigung und Nachschub, verlorene Rahmen und verlorenes OK, Gegenstelle ohne
   Antwort, Taktabweichung beider Soundkarten, Steuerrahmen mit Unsinn, PTT über serielle Leitungen (Ersatz-Modul) und
   der LiveRunner-Thread mit einer Ersatz-Soundkarte (beschleunigte Zeit).
   Aufruf: python3 test_live34.py ..  [schnell]"""
import sys, os, time, threading, types
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
import numpy as np
from loadmod import load
import funk_sim as fs_
import live_sim
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
QUICK = len(sys.argv) > 2 and sys.argv[2] == "schnell"
fails = 0
T0 = time.time()
FS = 24000


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c: fails += 1


rng = np.random.default_rng(34)


def nfm(cnr, ppm=0.0, seed=0):
    r = np.random.default_rng(seed)
    return lambda x: fs_.soundcard(fs_.fm_channel(x, FS, cnr, rng=r), FS, ppm=ppm, rng=r)


def pair(decoder="layered"):
    A = live_sim.SimStation("A", N.LiveEngine(FS, decoder=decoder))
    B = live_sim.SimStation("B", N.LiveEngine(FS, decoder=decoder)); B.eng.auto_reply = True
    return A, B


def logs(st):
    return [d for d in live_sim.kinds(st, "log")]


def session_payloads(st):
    return [d["payload"] for d in live_sim.kinds(st, "sitzung")]


# ---------------------------------------------------------------- 1. StreamReceiver: Blockgrößen, Speicher, Stummschaltung
pl = [rng.bytes(n) for n in (300, 2500, 40)]
parts = [np.zeros(int(0.7 * FS))]
parts.append(N.ofdm_tx(pl[0], N.PTYPE_RAW, 0, 4, 1, fs_out=FS, lead_s=0.3))
parts.append(np.zeros(int(1.3 * FS)))
parts.append(N.ofdm_tx(pl[1], N.PTYPE_TEXT, 2, 6, 2, fs_out=FS, lead_s=0.3))
parts.append(N.ctrl_signal({"typ": "ok", "sid": "abc"}, FS, 0.3))
parts.append(N.ofdm_test_tx(FS, 0.3, tids=[3]))
parts.append(N.ofdm_tx(pl[2], N.PTYPE_BUNDLE, 1, 2, 0, fs_out=FS, lead_s=0.0))
parts.append(np.zeros(int(1.0 * FS)))
rec = np.concatenate(parts) * 0.6 + rng.normal(0, 1e-3, sum(len(p) for p in parts))
rx = N.StreamReceiver(FS, "layered")
items, i, maxbuf = [], 0, 0
while i < len(rec):
    n = int(rng.integers(50, 9000)); rx.feed(rec[i:i + n]); i += n
    items += rx.poll(); maxbuf = max(maxbuf, len(rx.buf))
items += rx.poll()
got = [(it.get("ptype"), it.get("payload")) for it in items if "payload" in it]
ok(got[:2] == [(N.PTYPE_RAW, pl[0]), (N.PTYPE_TEXT, pl[1])] and (N.PTYPE_BUNDLE, pl[2]) in got
   and any(N.parse_ctrl(p)["typ"] == "ok" for t, p in got if t == N.PTYPE_CTRL),
   f"laufender Empfang in zufälligen Blöcken: alle Rahmen in Reihenfolge ({len(got)} Rahmen)")
ok(any("test" in it and 3 in it["test"]["frames"] for it in items), "Testrahmen wird live gemessen (P1, Index 3)")
ok(not any("error" in it for it in items), "keine Fehlmeldungen")
ok(maxbuf < 6.5 * FS, f"Puffer bleibt klein (höchstens {maxbuf / FS:.1f} s, Aufnahme {len(rec) / FS:.1f} s)")
lv = rx.level_db(); ok(-75 < lv < -50, f"Pegelanzeige am Ende (Rauschen) {lv:.0f} dBFS")
rx2 = N.StreamReceiver(FS)
rx2.mute(len(parts[0]) / FS + len(parts[1]) / FS)
rx2.feed(rec[:len(parts[0]) + len(parts[1]) + int(1.0 * FS)])
rx2.feed(np.zeros(FS)); r2 = rx2.poll()
ok(not any("payload" in it for it in r2), "stummgeschaltet (eigene Sendung): nichts empfangen")

# ---------------------------------------------------------------- 2. Auto-Rate über Walkie-Talkie-FM, verschiedene Takte
A, B = pair()
payload = rng.bytes(20000)
s = N.LiveSender(A.eng, payload, N.ITYPE_RAW, mode=(0, 4, 1), probe=True, extra_pct=10, frame_s=6)
A.eng.start_sender(s)
T = live_sim.run(A, B, nfm(25, ppm=+150, seed=1), nfm(25, ppm=-150, seed=2), 200, until=lambda: s.finished)
rep = [d for d in live_sim.kinds(A, "steuer") if d["typ"] == "bericht"]
ok(s.state == "fertig" and session_payloads(B) == [payload],
   f"Auto-Rate NFM 25 dB, ±150 ppm: 20 KB angekommen und bestätigt ({T:.0f} s simuliert)")
ok(bool(rep) and N.report_rec(rep[0]) is not None and (s.sess.pid, s.sess.b, s.sess.ri) == tuple(
    N.report_rec(rep[0])[k] for k in ("pid", "b", "ri")) and s.sess.b >= 4,
   f"gesendet mit der Empfehlung der Gegenstelle (P{s.sess.pid}, {s.sess.b} Bit/Symbol, Rate-Index {s.sess.ri})")
ok([w for _t, w, _d in B.sent] == ["Antwort: Bericht zur Probe", "Antwort: OK (vollständig)"],
   "Gegenstelle sendet genau: Bericht, OK")
gaps = []
for tb, wb, db in B.sent:
    for ta, wa, da in A.sent:
        if ta < tb + db and tb < ta + da: gaps.append((wa, wb))
ok(not gaps, f"keine Überschneidung der Sendungen (Halbduplex) {gaps}")

# ---------------------------------------------------------------- 3. zwei Rahmen gehen verloren -> Nachschub
A, B = pair()
payload = rng.bytes(20000)
calls = {"n": 0}
base = nfm(30, seed=3)


def lossy(x):
    calls["n"] += 1
    y = base(x)
    if calls["n"] == 1:                                   # die erste Datensendung: Rahmen 3 bis 6 zerstören
        y = y.copy(); y[int(0.40 * len(y)):int(0.75 * len(y))] = 0
    return y


s = N.LiveSender(A.eng, payload, N.ITYPE_RAW, mode=(0, 4, 1), probe=False, extra_pct=10, frame_s=6)
A.eng.start_sender(s)
T = live_sim.run(A, B, lossy, nfm(30, seed=4), 300, until=lambda: s.finished)
nach = [d for d in live_sim.kinds(A, "steuer") if d["typ"] == "nachschub"]
ok(s.state == "fertig" and session_payloads(B) == [payload] and s.rounds == 1 and nach and nach[0]["fehlen"] >= 1,
   f"verlorene Rahmen: Nachschub angefordert (fehlen {nach[0]['fehlen'] if nach else '?'}), eine Runde, dann vollständig "
   f"({s.sent_packets} Pakete für K={s.sess.K}, {T:.0f} s)")

# ---------------------------------------------------------------- 4. das OK geht verloren -> Absender sendet weiter, OK kommt erneut
A, B = pair()
payload = rng.bytes(9000)
s = N.LiveSender(A.eng, payload, N.ITYPE_TEXT, mode=(0, 4, 1), probe=False, extra_pct=0, frame_s=6, timeout_s=4)
A.eng.start_sender(s)
T = live_sim.run(A, B, nfm(30, seed=5), nfm(30, seed=6), 300, until=lambda: s.finished,
                 drop=lambda name, nr, what: name == "B" and nr == 1)
oks = [w for _t, w, _d in B.sent if w.startswith("Antwort: OK")]
ok(s.state == "fertig" and len(oks) == 2 and s.rounds == 1 and len(session_payloads(B)) == 1,
   f"verlorenes OK: Absender schickt nach Zeitablauf weitere Pakete, OK kommt erneut ({T:.0f} s)")

# ---------------------------------------------------------------- 5. Gegenstelle antwortet nicht
A, B = pair(); B.eng.auto_reply = False
payload = rng.bytes(3000)
s = N.LiveSender(A.eng, payload, N.ITYPE_RAW, mode=(0, 2, 1), probe=True, frame_s=6, timeout_s=3, max_rounds=1)
A.eng.start_sender(s)
T = live_sim.run(A, B, nfm(30, seed=7), nfm(30, seed=8), 300, until=lambda: s.finished)
L = logs(A)
ok(s.state == "fehler" and s.probes == 2 and any("eingestellten Tempo" in x for x in L)
   and any("Zu viele Runden" in x for x in L),
   "ohne Antwort: Probe zweimal, dann eingestelltes Tempo, dann Abbruch nach den erlaubten Runden")
ok(session_payloads(B) == [payload] and not B.sent, "die Gegenstelle hat trotzdem alles (ohne selbst zu senden)")

# ---------------------------------------------------------------- 6. einzelne Nachricht live + Sendung in mehreren Teilen (TOT)
A, B = pair()
msg = "Hallo über Funk – äöü ß".encode()
A.eng.send(N.ofdm_tx(msg, N.PTYPE_TEXT, 0, 6, 2, fs_out=FS, lead_s=0.5), "Text")
payload = rng.bytes(30000)
s = N.LiveSender(A.eng, payload, N.ITYPE_FILE, mode=(2, 6, 2), probe=False, frame_s=5, max_wav_s=14)
A.eng.start_sender(s)
T = live_sim.run(A, B, nfm(32, seed=9), nfm(32, seed=10), 300, until=lambda: s.finished)
nm = [d for d in live_sim.kinds(B, "nachricht")]
ok(bool(nm) and nm[0]["payload"] == msg and nm[0]["ptype"] == N.PTYPE_TEXT, "einzelner Textrahmen live empfangen")
parts_ = [w for _t, w, _d in A.sent if w.startswith("Daten")]
ok(s.state == "fertig" and session_payloads(B) == [payload] and len(parts_) >= 2
   and max(d for _t, w, d in A.sent if w.startswith("Daten")) <= 14.0,
   f"Sitzung in {len(parts_)} Sendungen, jede ≤ 14 s (mit Ankündigung) gegen die Sendezeitbegrenzung "
   f"({', '.join(f'{d:.1f} s' for _t, w, d in A.sent if w.startswith('Daten'))})")

# ---------------------------------------------------------------- 7. Steuerrahmen mit Unsinn
bad = 0
for _ in range(400):
    p = N.CTRL_MAGIC + rng.bytes(int(rng.integers(0, 200))) if rng.random() < 0.5 else rng.bytes(int(rng.integers(0, 200)))
    try:
        N.parse_ctrl(p)
    except ValueError:
        pass
    except Exception:
        bad += 1
E = N.LiveEngine(FS); E.auto_reply = True
S_ = N.LiveSender(E, b"x" * 100, N.ITYPE_RAW, mode=(0, 2, 0), probe=True); E.sender = S_; S_.state = "probe"
weird = [{"typ": "ruf", "probe": "xx"}, {"typ": "ruf", "probe": [True, -1, 99, 2.5, "3"]}, {"typ": "daten", "dauer": "lang"},
         {"typ": "daten", "dauer": 1e9}, {"typ": "daten", "sid": ["x"], "dauer": 2}, {"typ": "bericht", "empf": {"pid": 9, "b": 6, "ri": 0, "level_db": 0}},
         {"typ": "bericht", "empf": [1, 2], "sid": S_.sid}, {"typ": "bericht", "sid": S_.sid, "empf": {"pid": 0}}, {"typ": "nachschub", "fehlen": "viele"},
         {"typ": "ok", "sid": None}]
for w in weird:
    try:
        raw = N.make_ctrl(w); obj = N.parse_ctrl(raw)
        E._handle(dict(ptype=N.PTYPE_CTRL, payload=raw, t_start=0.0, t_end=1.0))
        N.report_rec(obj)
    except Exception as e:
        bad += 1; print("   ", w, type(e).__name__, e)
E.feed(np.zeros(3 * FS))
for _ in range(30):
    E.step()
ok(bad == 0, "Steuerrahmen: Zufallsdaten und unsinnige Felder -> nur saubere Ablehnung, kein Absturz")
ok(S_.state == "daten" and (S_.sess.pid, S_.sess.b, S_.sess.ri) == N.ROBUST_MODE,
   "Bericht ohne gültige Empfehlung -> robusteste Einstellung (P0, QPSK 1/2)")

# ---------------------------------------------------------------- 8. PTT über serielle Leitungen (Ersatz für pyserial)
log_ = []


class FakeSerial:
    def __init__(self):
        object.__setattr__(self, "is_open", False); object.__setattr__(self, "port", None)

    def __setattr__(self, k, v):
        log_.append((k, v, self.is_open)); object.__setattr__(self, k, v)

    def open(self):
        object.__setattr__(self, "is_open", True); log_.append(("open", True, True))

    def close(self):
        object.__setattr__(self, "is_open", False); log_.append(("close", True, False))


fake = types.ModuleType("serial"); fake.Serial = FakeSerial
sys.modules["serial"] = fake
p = N.PTT("rts", "COM7"); p.open()
before = [(k, v) for k, v, o in log_ if not o and k in ("rts", "dtr")]
p.key(True); on = p.ser.rts; p.key(False); off = p.ser.rts; p.close()
ok(("rts", False) in before and ("dtr", False) in before and on is True and off is False and log_[-1][0] == "close",
   "PTT RTS: Leitung schon VOR dem Öffnen auf „aus“ (sonst sendet das Funkgerät beim Start), an/aus, Schließen")
log_.clear()
p = N.PTT("dtr", "COM7", invert=True); p.open()
before = [(k, v) for k, v, o in log_ if not o and k in ("rts", "dtr")]
p.key(True); on = p.ser.dtr; p.close()
ok(("dtr", True) in before and on is False, "PTT DTR invertiert: Ruhe = High, Senden = Low")
e = None
try:
    N.PTT("rts", "").open()
except ValueError as ex:
    e = ex
ok(e is not None and "Schnittstelle" in str(e), "PTT ohne Schnittstelle: klare Meldung")
del sys.modules["serial"]
import socketserver
cmds_ = []


class _H(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            cmds_.append(line.strip().decode()); self.wfile.write(b"RPRT 0\n")


srv = socketserver.TCPServer(("127.0.0.1", 0), _H); threading.Thread(target=srv.serve_forever, daemon=True).start()
p = N.PTT("rigctld", f"127.0.0.1:{srv.server_address[1]}"); p.open(); p.key(True); p.key(False); p.close()
time.sleep(0.1); srv.shutdown(); srv.server_close()
ok(cmds_[:3] == ["T 0", "T 1", "T 0"], f"PTT über Hamlib rigctld (CAT): {cmds_}")
e = None
try:
    N.PTT("rigctld", "127.0.0.1:1").open()
except ValueError as ex:
    e = ex
ok(e is not None and "rigctld" in str(e), "rigctld nicht erreichbar: klare Meldung")

# ---------------------------------------------------------------- 9. LiveRunner-Thread mit Ersatz-Soundkarte (beschleunigt)


class Air:
    """Gemeinsame „Luft“: ein Taktgeber-Thread liefert beiden Stationen 0,1-s-Blöcke – im Gleichschritt: der nächste
       Block kommt erst, wenn jede Station den vorigen verarbeitet hat (oder gerade sendet). So entspricht die
       Simulation einem unendlich schnellen Rechner, prüft aber die echten Threads, Warteschlangen und Abläufe.
       (3.9.7) Die Zeit steht auch still, während der Funkkanal einer Sendung berechnet wird und am Ende der Sendung, bis
       der Thread weitermacht. Vorher lief sie dabei weiter: die Antwort kam für die Gegenstelle Sekunden „zu spät“ (je
       nach Auslastung des Rechners), und die Prüfung schlug manchmal fehl, obwohl das Programm richtig arbeitet."""

    def __init__(self):
        self.t = 0; self.cbs = {}; self.inc = {"A": [], "B": []}; self.lock = threading.Lock(); self.run = True
        self.chan = {"A": nfm(30, ppm=60, seed=11), "B": nfm(30, ppm=-60, seed=12)}
        self.rng = np.random.default_rng(13); self.processed = {}; self.tx_active = {"A": False, "B": False}
        self.tx_end = {"A": 0, "B": 0}
        self.delivered = {"A": 0, "B": 0}
        self.th = threading.Thread(target=self._loop, daemon=True); self.th.start()

    def attach(self, name, eng):
        orig = eng.step

        def step():
            r = orig(); self.processed[name] = eng.rx.total; return r
        eng.step = step

    def _ready(self, name):
        if self.tx_active[name]: return self.t < self.tx_end[name]
        return self.processed.get(name, -1) >= self.delivered[name]

    def _loop(self):
        n = int(0.1 * FS)
        while self.run:
            limit = time.time() + 10
            while self.run and time.time() < limit and not all(self._ready(nm) for nm in list(self.cbs)):
                time.sleep(0.0005)
            with self.lock:
                for name, cb in list(self.cbs.items()):
                    blk = self.rng.normal(0, 3e-4, n)
                    for st, y in self.inc[name]:
                        a, b = max(st, self.t), min(st + len(y), self.t + n)
                        if a < b: blk[a - self.t:b - self.t] += y[a - st:b - st]
                    self.inc[name] = [(st, y) for st, y in self.inc[name] if st + len(y) > self.t + n]
                    cb(blk.astype(np.float32)[:, None], n, None, None)
                    self.delivered[name] += n
                self.t += n
            time.sleep(0.0005)

    def play(self, src, sig):
        y = self.chan[src](np.asarray(sig, dtype=np.float64)); y[:int(0.15 * FS)] = 0      # zuerst rechnen, dann senden
        with self.lock:
            other = "B" if src == "A" else "A"; self.inc[other].append((self.t, y)); end = self.t + len(sig)
            self.tx_end[src] = end; self.tx_active[src] = True
        try:
            while self.run and self.t < end: time.sleep(0.0005)
        finally:
            self.tx_active[src] = False


class FakeSD:
    def __init__(self, air, name):
        self.air, self.name, self.pending = air, name, None

    def InputStream(self, samplerate, channels, device, dtype, blocksize, callback):
        sd = self

        class St:
            def start(self_): sd.air.cbs[sd.name] = callback

            def stop(self_): sd.air.cbs.pop(sd.name, None)

            def close(self_): pass
        return St()

    def play(self, data, fs, device=None):
        self.pending = data

    def wait(self):
        d, self.pending = self.pending, None
        if d is not None: self.air.play(self.name, d)


sys.modules.setdefault("sounddevice", types.ModuleType("sounddevice"))
air = Air()
runners = {}
for name in ("A", "B"):
    eng = N.LiveEngine(FS, decoder="layered"); eng.auto_reply = (name == "B")
    r = N.LiveRunner(eng, pre_s=0.0, post_s=0.0); r.sd = FakeSD(air, name); runners[name] = r
    air.attach(name, eng)
    r.start()
payload = rng.bytes(12000)
holder = {}
runners["A"].call(lambda eng: (holder.__setitem__("s", N.LiveSender(eng, payload, N.ITYPE_RAW, mode=(0, 2, 1), probe=True,
                                                                   frame_s=6)), eng.start_sender(holder["s"])))
t_end = time.time() + 240
while time.time() < t_end and not (holder.get("s") and holder["s"].finished):
    time.sleep(0.2)
for r in runners.values(): r.stop()
air.run = False
evB = []
while not runners["B"].events.empty(): evB.append(runners["B"].events.get())
evA = []
while not runners["A"].events.empty(): evA.append(runners["A"].events.get())
sess = [d for k, d in evB if k == "sitzung"]
ok(holder.get("s") is not None and holder["s"].state == "fertig" and sess and sess[0]["payload"] == payload,
   f"LiveRunner (Threads, Ersatz-Soundkarte, ±60 ppm): Auto-Rate bis zur Bestätigung ({air.t / FS:.0f} s Funkzeit)")
errs = [d.get("error") for k, d in evA + evB if k == "fehler"]
if errs: print("   Fehler:", errs[:5])
ok(any(k == "pegel" for k, _d in evA) and any(k == "senden" for k, _d in evA) and not errs,
   "Ereignisse für die Oberfläche: Pegel, Senden – keine Fehler")
del sys.modules["sounddevice"]

# ---------------------------------------------------------------- 10. ohne sounddevice/pyserial: klare Meldung
e = None
try:
    N.LiveRunner(N.LiveEngine(FS))
except RuntimeError as ex:
    e = ex
ok(e is not None and any(x in str(e) for x in ("pip install sounddevice", "apt install libportaudio2")), "ohne sounddevice/PortAudio: Hinweis mit dem passenden Befehl")
ok(N.PTT.ports() == [] or isinstance(N.PTT.ports(), list), "PTT.ports() ohne pyserial: leere Liste statt Absturz")

print(f"\n{'ALLE TESTS BESTANDEN' if not fails else f'{fails} FEHLER'}  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
