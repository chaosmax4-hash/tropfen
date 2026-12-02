"""Ersatz-Soundkarten für zwei (oder mehr) Tropfen-Stationen, die sich eine simulierte Funkstrecke teilen – für Tests
   mit den echten LiveRunner-Threads. Die „Luft“ läuft im Gleichschritt mit den Empfangs-Threads (kein Zeitsprung,
   auch wenn ein Empfangs-Thread selbst sendet), Halb- oder Vollduplex, Walkie-Talkie-FM mit Taktfehler."""
import threading, time
import numpy as np
import funk_sim as fs_


class Chan:
    def __init__(self, cnr, ppm, seed, fs):
        self.cnr, self.ppm, self.r, self.fs = cnr, ppm, np.random.default_rng(seed), fs

    def __call__(self, x):
        return fs_.soundcard(fs_.fm_channel(x, self.fs, self.cnr, rng=self.r), self.fs, ppm=self.ppm, rng=self.r)


class Air:
    def __init__(self, fs, names=("A", "B"), cnr=28):
        self.fs = fs
        self.t = 0; self.cbs = {}; self.inc = {n: [] for n in names}; self.lock = threading.Lock(); self.run = True
        self.chan = {n: Chan(cnr, 50 if i % 2 == 0 else -50, 11 + i, fs) for i, n in enumerate(names)}
        self.rng = np.random.default_rng(13); self.processed = {}; self.tx_active = {n: False for n in names}
        self.delivered = {n: 0 for n in names}; self.blocked = {n: False for n in names}; self.play_end = {n: 0 for n in names}
        self.peer = {names[0]: names[1], names[1]: names[0]}
        self.th = threading.Thread(target=self._loop, daemon=True); self.th.start()

    def attach(self, name, eng):
        orig = eng.step
        with self.lock:
            self.delivered[name] = 0; self.processed[name] = 0; self.inc[name] = []

        def step():
            r = orig(); self.processed[name] = eng.rx.total; return r
        eng.step = step

    def _ready(self, name):
        return (self.blocked[name] and self.t < self.play_end[name]) or self.processed.get(name, -1) >= self.delivered[name]

    def _loop(self):
        n = int(0.1 * self.fs)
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
        self.tx_active[src] = True
        self.blocked[src] = threading.current_thread().name == "Tropfen-Live"
        try:
            y = self.chan[src](np.asarray(sig, dtype=np.float64)); y[:int(0.15 * self.fs)] = 0
            with self.lock:
                self.inc[self.peer[src]].append((self.t, y)); end = self.t + len(sig)
                self.play_end[src] = end
            while self.run and self.t < end: time.sleep(0.0005)
        finally:
            self.tx_active[src] = False; self.blocked[src] = False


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
