"""Direktverbindung 3.8: Tempo je Richtung (A hört gut, sendet schlecht – B umgekehrt), Tempo von Hand (eigenes Senden
   und Vorgabe für die Gegenstelle, sofort wirksam), Qualitätstest auf Anforderung (auch mitten in einer Datei, wird nie
   abgelehnt), verlorene Quittungen auf dem Rückweg (erst gleich schnell wiederholen, Quittungen werden robuster).
   Aufruf: python3 test_link38.py ..  [schnell]"""
import sys, os, time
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


class Chan:
    def __init__(self, cnr, ppm, seed):
        self.cnr, self.ppm, self.r = cnr, ppm, np.random.default_rng(seed)

    def __call__(self, x):
        return fs_.soundcard(fs_.fm_channel(x, FS, self.cnr, rng=self.r), FS, ppm=self.ppm, rng=self.r)


def ev(st, kind):
    return [d for _t, (k, d) in st.events if k == kind]


def link_texts(st):
    return [d["text"] for d in ev(st, "link")]


K = N.LinkKeys("m1-38", "m2-38", "m3-38", b"\x07" * 16, N.bundle_fingerprint("m1-38", "m2-38", "m3-38", b"\x07" * 16))
rng = np.random.default_rng(3801)


def pair(**kw):
    return (live_sim.SimStation("A", N.LinkEngine(FS, K, stufen="walkie", **kw)),
            live_sim.SimStation("B", N.LinkEngine(FS, K, stufen="walkie", **kw)))


def connect(A, B, ab, ba):
    A.eng.connect()
    return live_sim.run(A, B, ab, ba, 120, until=lambda: A.eng.connected and B.eng.connected)


def until_files(A, B, ab, ba, secs, n_a, n_b, **kw):
    live_sim.run(A, B, ab, ba, secs, until=lambda: len(ev(B, "link_datei")) >= n_a and len(ev(A, "link_datei")) >= n_b, **kw)


# ---------------------------------------------------------------- 1. ungleiche Richtungen: jede Seite ihr eigenes Tempo
A, B = pair()
ab, ba = Chan(15, 40, 1), Chan(34, -40, 2)          # A → B schlecht (A sendet schlecht), B → A gut (A hört gut)
connect(A, B, ab, ba)
ok(A.eng.connected and B.eng.connected, "verbunden (A→B schlecht, B→A gut)")
da, db = rng.bytes(8000 if QUICK else 20000), rng.bytes(30000 if QUICK else 80000)
A.eng.send_file("von_a.bin", da); B.eng.send_file("von_b.bin", db)
until_files(A, B, ab, ba, 900, 1, 1)
ka, kb = N.link_mode_kbps(A.eng.tx_mode), N.link_mode_kbps(B.eng.tx_mode)
fa, fb = ev(B, "link_datei"), ev(A, "link_datei")
ok(fa and fa[0]["data"] == da and fb and fb[0]["data"] == db, "beide Dateien vollständig, in beide Richtungen")
ok(kb > ka * 1.5, f"Auto je Richtung: B sendet mit {kb:.1f} kbit/s, A nur mit {ka:.1f} kbit/s – nicht beide gleich")
st = A.eng.status()
ok(st["senden"] != st["empfangen"] and st["empfangen"] is not None, "Anzeige: „Senden“ und „Empfangen“ getrennt")

# ---------------------------------------------------------------- 2. Tempo von Hand – sofort, je Richtung
lad = N.FUNK_LEITERN["walkie"]
A.events.clear(); B.events.clear()
A.eng.set_options(tx_fix=lad[1])                    # A sendet fest mit Stufe 2
ok((A.eng.tx_mode["pid"], A.eng.tx_mode["b"], A.eng.tx_mode["ri"]) == lad[1] and any(d.get("hand") for d in ev(A, "link_tempo"))
   or (A.eng.tx_mode["pid"], A.eng.tx_mode["b"], A.eng.tx_mode["ri"]) == lad[1],
   "„Tempo senden“ von Hand gilt sofort")
A.eng.set_options(rx_fix=lad[2])                    # B soll fest mit Stufe 3 senden (Vorgabe von A)
d2 = rng.bytes(6000)
A.eng.send_file("hand_a.bin", d2); B.eng.send_file("hand_b.bin", d2)
until_files(A, B, ab, ba, 600, 1, 1)
mb = (B.eng.tx_mode["pid"], B.eng.tx_mode["b"], B.eng.tx_mode["ri"])
ma = (A.eng.tx_mode["pid"], A.eng.tx_mode["b"], A.eng.tx_mode["ri"])
ok(ma == lad[1], f"A bleibt bei Stufe 2, auch nach Empfehlungen der Gegenstelle ({N.link_mode_text(A.eng.tx_mode)})")
ok(mb == lad[2], f"B sendet mit der Vorgabe von A: Stufe 3 ({N.link_mode_text(B.eng.tx_mode)})")
ok(ev(B, "link_datei") and ev(A, "link_datei"), "Übertragung mit Tempo von Hand klappt")
st = A.eng.status()
ok(st["hand_senden"] and st["hand_empfangen"], "Status zeigt „von Hand“ je Richtung")
A.eng.set_options(tx_fix="auto", rx_fix="auto")
ok(A.eng.tx_fix is None and A.eng.rx_fix is None, "zurück auf Auto")

# ---------------------------------------------------------------- 3. Qualitätstest mitten in einer Datei
A.events.clear(); B.events.clear()
big = rng.bytes(40000 if QUICK else 90000)
B.eng.send_file("gross.bin", big)
live_sim.run(A, B, ab, ba, 40)
ok(not ev(A, "link_datei"), "B sendet gerade eine Datei")
ab.cnr = 30                                          # A → B ist inzwischen gut geworden
t_req = A.clock / FS
ok(A.eng.request_test(), "Qualitätstest angefordert (mitten in der Datei)")
live_sim.run(A, B, ab, ba, 120, until=lambda: any("Qualitätstest angefordert" in t for t in link_texts(B))
             and not B.eng.peer_test and not A.eng.test_req and any("Qualitätstest" in w for _t, w, _d in B.sent if _t > t_req))
ok(any("Gegenstelle hat einen Qualitätstest angefordert" in t for t in link_texts(B)), "B nimmt den Test automatisch an (keine Rückfrage)")
probes_a = [w for t, w, _d in A.sent if t >= t_req and ("Probe" in w or "Qualitätstest" in w)]
probes_b = [w for t, w, _d in B.sent if t >= t_req and ("Probe" in w or "Qualitätstest" in w)]
ok(probes_a and probes_b, f"beide Seiten senden Proben: A {probes_a[:1]}, B {probes_b[:1]}")
fresh = {k for k, (t0, _m) in B.eng.meas.items() if t0 >= t_req}
ok(len(fresh) >= 2, f"B misst alle Bänder der Funk-Art neu ({sorted(fresh)})")
until_files(A, B, ab, ba, 900, 0, 1)
ok(ev(A, "link_datei") and ev(A, "link_datei")[0]["data"] == big, "die Datei läuft nach dem Test weiter und kommt vollständig an")
ka2 = N.link_mode_kbps(A.eng.tx_mode)
d3 = rng.bytes(5000); A.eng.send_file("danach.bin", d3)
until_files(A, B, ab, ba, 300, 1, 1)
ka2 = N.link_mode_kbps(A.eng.tx_mode)
ok(ka2 > ka * 1.3, f"nach dem Test sendet A schneller ({ka:.1f} → {ka2:.1f} kbit/s), weil die Strecke jetzt gut ist")
ok(not ev(A, "fehler") and not ev(B, "fehler"), "keine Fehlermeldungen")

# ---------------------------------------------------------------- 4. Quittungen gehen auf dem Rückweg verloren
A2, B2 = pair()
ab2, ba2 = Chan(30, 30, 5), Chan(30, -30, 6)
connect(A2, B2, ab2, ba2)
live_sim.run(A2, B2, ab2, ba2, 30)
A2.events.clear(); B2.events.clear()
d4 = rng.bytes(12000)
A2.eng.send_file("rueckweg.bin", d4)
live_sim.run(A2, B2, ab2, ba2, 20, until=lambda: A2.eng.waiting)
m0 = dict(A2.eng.tx_mode)
lost = {"n": 0}


def drop(name, nr, what):                            # die ersten zwei Quittungen von B gehen verloren
    if name == "B" and "Quittung" in what and lost["n"] < 2:
        lost["n"] += 1; return True
    return False


live_sim.run(A2, B2, ab2, ba2, 60, until=lambda: A2.eng.retries >= 1, drop=drop)
m1 = dict(A2.eng.tx_mode)
ok(A2.eng.retries == 1 and (m1["pid"], m1["b"], m1["ri"]) == (m0["pid"], m0["b"], m0["ri"]),
   f"1. Wiederholung gleich schnell ({N.link_mode_text(m1)}) – es fehlte nur die Quittung")
live_sim.run(A2, B2, ab2, ba2, 300, until=lambda: ev(A2, "link_gesendet"), drop=drop)
ok(ev(B2, "link_datei") and ev(B2, "link_datei")[0]["data"] == d4 and ev(A2, "link_gesendet"), "Datei trotz verlorener Quittungen zugestellt")
ok(B2.eng.ctrl_robust >= 1, f"B quittiert jetzt robuster (Stufe {B2.eng.ctrl_robust} von 2)")
ok(any("Qualitätstest" in t for t in link_texts(A2)), "bei der Wiederholung wird automatisch ein Qualitätstest mitgeschickt")
ok(len(ev(B2, "link_datei")) == 1, "keine doppelte Zustellung")

# ---------------------------------------------------------------- 5. (3.8.5) Fehlerschutz (Coderate) von Hand, je Richtung
A3, B3 = (live_sim.SimStation("A", N.LinkEngine(FS, K)), live_sim.SimStation("B", N.LinkEngine(FS, K)))
ab3, ba3 = Chan(30, 30, 7), Chan(30, -30, 8)
A3.eng.connect(); live_sim.run(A3, B3, ab3, ba3, 120, until=lambda: A3.eng.connected and B3.eng.connected)
A3.eng.set_options(tx_cr=0, rx_cr=3)                 # A sendet nur mit 1/2, B soll mit 5/6 senden
d5 = rng.bytes(8000)
A3.eng.send_file("cr_a.bin", d5); B3.eng.send_file("cr_b.bin", d5)
until_files(A3, B3, ab3, ba3, 400, 1, 1)
ok(A3.eng.tx_mode["ri"] == 0 and B3.eng.tx_mode["ri"] == 3,
   f"Fehlerschutz von Hand: A sendet {N.link_mode_text(A3.eng.tx_mode)}, B {N.link_mode_text(B3.eng.tx_mode)}")
ok(ev(B3, "link_datei") and ev(A3, "link_datei"), "Übertragung mit festem Fehlerschutz klappt in beide Richtungen")
m = N.with_rate({"pid": 0, "b": 8, "ri": 2}, 0)
ok(m["ri"] == 0 and N.OFDM_REQ_SNR[m["b"]][0] <= N.OFDM_REQ_SNR[8][2], f"Umrechnung auf 1/2 braucht nie mehr Signal ({m})")

# ---------------------------------------------------------------- 6. (3.8.5) Vollduplex ein/aus während der Verbindung
A4, B4 = (live_sim.SimStation("A", N.LinkEngine(FS, K)), live_sim.SimStation("B", N.LinkEngine(FS, K)))
ab4, ba4 = Chan(32, 30, 9), Chan(32, -30, 10)
A4.eng.connect(); live_sim.run(A4, B4, ab4, ba4, 120, until=lambda: A4.eng.connected and B4.eng.connected)
ok(not A4.eng.duplex and not B4.eng.duplex, "verbunden, abwechselnd (Halbduplex, Standard)")
A4.eng.set_options(duplex=True); B4.eng.set_options(duplex=True)
live_sim.run(A4, B4, ab4, ba4, 60, until=lambda: A4.eng.duplex and B4.eng.duplex)
ok(A4.eng.duplex and B4.eng.duplex and any("Vollduplex an" in t for t in link_texts(A4)),
   "„Vollduplex“ eingeschaltet: gilt sofort auf beiden Seiten (ohne neue Verbindung)")
d6 = rng.bytes(30000)
A4.eng.send_file("dx_a.bin", d6); B4.eng.send_file("dx_b.bin", d6)
t0 = A4.clock / FS
live_sim.run(A4, B4, ab4, ba4, 400, duplex=True, until=lambda: ev(B4, "link_datei") and ev(A4, "link_datei"))
over = [1 for ta, _w, da in A4.sent for tb, _w2, db in B4.sent if ta >= t0 and tb >= t0 and ta < tb + db and tb < ta + da]
ok(ev(B4, "link_datei") and ev(A4, "link_datei") and over,
   f"Vollduplex: beide senden gleichzeitig ({len(over)} Überlappungen), beide Dateien vollständig")
A4.eng.set_options(duplex=False)
live_sim.run(A4, B4, ab4, ba4, 60, duplex=True, until=lambda: not A4.eng.duplex and not B4.eng.duplex)
ok(not A4.eng.duplex and not B4.eng.duplex, "„Vollduplex“ aus: beide wieder abwechselnd")
A4.eng.send_text("wieder abwechselnd")
live_sim.run(A4, B4, ab4, ba4, 120, until=lambda: any(d["text"] == "wieder abwechselnd" for d in ev(B4, "link_text")))
ok(any(d["text"] == "wieder abwechselnd" for d in ev(B4, "link_text")), "danach geht es abwechselnd weiter")

print(f"\nDirektverbindung 3.8: {'ALLE OK' if not fails else f'{fails} FEHLER'}  ({time.time() - T0:.0f} s)")
sys.exit(1 if fails else 0)
