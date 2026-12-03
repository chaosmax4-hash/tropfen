"""Punkt 50: einer → viele. Ein Absender funkt (Live, ohne Verbindung) an drei Empfänger; die Empfänger antworten
versetzt, der Absender sammelt alle Bestätigungen und schickt Nachschub, solange einer etwas meldet."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try: import nacl.bindings  # noqa: F401
except ImportError: sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
import numpy as np
from loadmod import load
import funk_sim as fs_
import live_sim
N = load(os.path.join(HERE, ".."), "NEW")
FS = 24000; T0 = time.time(); fails = 0
def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c: fails += 1
def chan(cnr, seed): r = np.random.default_rng(seed); return lambda x: fs_.soundcard(fs_.fm_channel(x, FS, cnr, rng=r), FS, rng=r)


def run_many(stations, chans, seconds, until, block_s=0.1, noise_db=-65.0):
    """Gemeinsames Funkmedium: jede Sendung kommt bei allen anderen an (über chans[(sender, empfänger)])."""
    rng = np.random.default_rng(5); n = int(block_s * FS); t = 0
    for _ in range(int(seconds / block_s)):
        for S in stations:
            while S.eng.tx:
                sig, what = S.eng.tx.pop(0)
                start = max(t, S.busy_until); S.busy_until = start + len(sig) + int(0.3 * FS)
                S.eng.rx.mute((S.busy_until - t) / FS + 0.3); S.sent.append((start / FS, what, len(sig) / FS))
                for R in stations:
                    if R is S: continue
                    y = np.asarray(chans[(S.name, R.name)](sig), dtype=np.float64).copy(); y[:int(0.15 * FS)] = 0
                    R.incoming.append((start, y))
        for S in stations:
            blk = rng.normal(0, 10 ** (noise_db / 20), n)
            for st, y in S.incoming:
                a, b = max(st, t), min(st + len(y), t + n)
                if a < b: blk[a - t:b - t] += y[a - st:b - st]
            S.incoming = [(st, y) for st, y in S.incoming if st + len(y) > t + n]
            S.eng.feed(blk)
        t += n
        for S in stations:
            for ev in S.eng.step(): S.events.append((t / FS, ev))
        if until(): break
    return t / FS


A = live_sim.SimStation("A", N.LiveEngine(FS, decoder="layered"))
recv = []
for i, name in enumerate("BCD"):
    st = live_sim.SimStation(name, N.LiveEngine(FS, decoder="layered")); st.eng.auto_reply = True
    st.eng.station = f"{i * 3 + 1:04x}"                        # verschiedene Antwort-Versätze
    recv.append(st)
names = [s.name for s in [A] + recv]
chans = {(a, b): chan(32 if "C" not in (a, b) else 22, hash((a, b)) % 1000) for a in names for b in names if a != b}
payload = np.random.default_rng(50).bytes(6000)
s = N.LiveSender(A.eng, payload, N.ITYPE_RAW, mode=(0, 4, 1), probe=False, extra_pct=10, frame_s=6)
A.eng.start_sender(s)
T = run_many([A] + recv, chans, 400, until=lambda: s.finished)
got = [[d["payload"] for _t, (k, d) in st.events if k == "sitzung"] for st in recv]
ok(s.state == "fertig" and all(g == [payload] for g in got), f"alle drei Empfänger haben die Nachricht vollständig ({T:.0f} s)")
ok(len(s.oks) == 3, f"Absender hat {len(s.oks)} Bestätigungen gesammelt: {sorted(s.oks)}")
logs = [d for _t, (k, d) in A.events if k == "log"]
ok(any("3 Empfänger haben bestätigt" in str(x) for x in logs), "Meldung „3 Empfänger haben bestätigt“")
print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
