"""Zwei Live-Stationen über eine simulierte Funkstrecke (Halbduplex, Rauschsperre/VOX schluckt den Anfang jeder
   Sendung, getrennte Soundkarten-Takte). Treibt LiveEngine/LiveSender genau wie LiveRunner – nur ohne Geräte.
   duplex=True: getrennte Hin- und Rückwege (Kabel, zwei Frequenzen) – beide senden gleichzeitig, der eigene Empfang
   bleibt dabei offen (wie LiveRunner im Vollduplex)."""
import numpy as np


class SimStation:
    def __init__(self, name, eng):
        self.name, self.eng = name, eng
        self.busy_until = 0          # Sample-Nummer, bis zu der diese Station sendet
        self.incoming = []           # [(Start-Sample, Audio)] – was bei dieser Station ankommt
        self.events = []             # [(Zeit, Ereignis)]
        self.sent = []               # [(Zeit, Beschreibung, Dauer)]


def run(A, B, chan_ab, chan_ba, seconds, block_s=0.1, noise_db=-65.0, squelch_s=0.15, seed=0, until=None,
        drop=None, duplex=False):
    """chan_xy(audio) -> Audio am Empfänger. drop(station_name, nr, what) -> True: diese Sendung geht verloren.
       until() -> True: vorzeitig aufhören. Rückgabe: simulierte Zeit in s."""
    rng = np.random.default_rng(seed + getattr(A, "clock", 0))
    fs = A.eng.fs; n = int(block_s * fs); t = getattr(A, "clock", 0)     # Uhr läuft über mehrere Aufrufe weiter
    counter = {A.name: 0, B.name: 0}
    for _ in range(int(seconds / block_s)):
        for S, R, ch in ((A, B, chan_ab), (B, A, chan_ba)):
            while S.eng.tx:
                sig, what = S.eng.tx.pop(0)
                start = max(t, S.busy_until)
                S.busy_until = start + len(sig) + int(0.3 * fs)          # PTT-Pause zwischen Sendungen
                if not duplex: S.eng.rx.mute((S.busy_until - t) / fs + 0.3)
                S.sent.append((start / fs, what, len(sig) / fs))
                counter[S.name] += 1
                if drop is not None and drop(S.name, counter[S.name], what):
                    continue
                y = np.asarray(ch(sig), dtype=np.float64).copy()
                y[:int(squelch_s * fs)] = 0.0
                R.incoming.append((start, y))
        for S in (A, B):
            blk = rng.normal(0, 10 ** (noise_db / 20), n)
            for st, y in S.incoming:
                a, b = max(st, t), min(st + len(y), t + n)
                if a < b: blk[a - t:b - t] += y[a - st:b - st]
            S.incoming = [(st, y) for st, y in S.incoming if st + len(y) > t + n]
            S.eng.feed(blk)
        t += n
        for S in (A, B):
            for ev in S.eng.step():
                S.events.append((t / fs, ev))
        if until is not None and until():
            break
    A.clock = B.clock = t
    return t / fs


def kinds(st, kind):
    return [d for _t, (k, d) in st.events if k == kind]
