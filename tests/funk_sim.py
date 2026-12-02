"""Funkstrecken-Simulator für die Tests (nur numpy): Walkie-Talkie-FM (NFM) mit Mikrofonfilter, Vorverzerrung,
   Hubbegrenzer, ZF-Rauschen (Knackser an der FM-Schwelle entstehen von selbst), Nachentzerrung und NF-Filter;
   breites FM über die Datenbuchse; AM mit Hüllkurvendemodulator, Pegelregelung und Fading; Soundkarten-Takt.
   Filter = exakte analoge Butterworth-Frequenzgänge (mit Phase/Gruppenlaufzeit), im FFT-Bereich angewandt.
   absolute=True: der Pegel der WAV zählt (wie am echten Gerät) – sonst wird auf die Spitze normiert."""
import math
import numpy as np


def _resample(x, fs_in, fs_out):
    g = math.gcd(int(fs_in), int(fs_out)); up, down = int(fs_out) // g, int(fs_in) // g
    L = len(x); Lp = -(-L // down) * down
    X = np.fft.rfft(x, n=Lp); Lo = Lp // down * up
    Xo = np.zeros(Lo // 2 + 1, dtype=complex); m = min(len(X), len(Xo)) - (1 if up < down else 0); Xo[:m] = X[:m]
    return (np.fft.irfft(Xo, n=Lo) * (Lo / Lp))[: int(round(L * up / down))]


def _poles(order):
    k = np.arange(1, order + 1)
    return np.exp(1j * np.pi * (2 * k + order - 1) / (2 * order))


def bw_lp(f, fc, order):
    return 1 / np.prod((1j * f / fc)[:, None] - _poles(order)[None, :], axis=1)


def bw_hp(f, fc, order):
    f = np.where(f == 0, 1e-9, f)
    return 1 / np.prod((fc / (1j * f))[:, None] - _poles(order)[None, :], axis=1)


def apply(x, fs, H):
    return np.fft.irfft(np.fft.rfft(x) * H(np.fft.rfftfreq(len(x), 1 / fs)), n=len(x))


def preemph(f, f1=300.0, ref=1000.0):
    return (1 + 1j * f / f1) / abs(1 + 1j * ref / f1)


def fm_channel(audio, fs, cnr_db, *, dev=2500.0, a_lo=300.0, a_hi=3000.0, emph=True, drive=0.9, if_bw=11000.0,
               lo_order=4, hi_order=6, rng=None, absolute=False):
    rng = rng or np.random.default_rng(0)
    a = apply(audio, fs, lambda f: bw_hp(f, a_lo, 2) * bw_lp(f, a_hi * 1.15, lo_order))       # Mikrofonzweig
    if emph: a = apply(a, fs, preemph)
    a = a * drive if absolute else a / np.max(np.abs(a)) * drive
    a = np.clip(a, -1, 1)                                                                      # Hubbegrenzer
    a = apply(a, fs, lambda f: bw_lp(f, a_hi * 1.1, 4))                                        # Splatter-Filter
    z = np.exp(1j * 2 * np.pi * dev * np.cumsum(a) / fs)
    s2 = fs / (if_bw * 10 ** (cnr_db / 10))
    z = z + rng.normal(0, math.sqrt(s2 / 2), z.shape) + 1j * rng.normal(0, math.sqrt(s2 / 2), z.shape)
    Z = np.fft.fft(z); Z[np.abs(np.fft.fftfreq(len(z), 1 / fs)) > if_bw / 2] = 0; z = np.fft.ifft(Z)
    d = np.concatenate([[0.0], np.angle(z[1:] * np.conj(z[:-1])) * fs / (2 * np.pi * dev)])
    if emph: d = apply(d, fs, lambda f: 1 / preemph(f))
    d = apply(d, fs, lambda f: bw_hp(f, a_lo, hi_order) * bw_lp(f, a_hi, lo_order))           # NF-Ausgang
    return d / (np.max(np.abs(d)) + 1e-12) * 0.5


def wfm_dataport(audio, fs, cnr_db, *, drive=1.0, rng=None, absolute=True):
    """Breites FM (25-kHz-Kanal) über die Datenbuchse: linear bis ~5 kHz, keine Vor-/Nachentzerrung."""
    return fm_channel(audio, fs, cnr_db, dev=3000.0, a_hi=5000.0, emph=False, drive=drive, if_bw=16000.0, lo_order=6,
                      rng=rng, absolute=absolute)


def am_channel(audio, fs, cnr_db, *, m=0.85, a_lo=300.0, a_hi=3000.0, rng=None, fade_db=0.0, fade_hz=0.3, agc=True,
               absolute=False, fade_phase=0.0):
    rng = rng or np.random.default_rng(0)
    a = apply(audio, fs, lambda f: bw_hp(f, a_lo, 2) * bw_lp(f, a_hi, 4))
    a = a if absolute else a / np.max(np.abs(a))
    env = np.maximum(1 + m * a, 0)                                                            # Übermodulation
    if fade_db:
        env = env * 10 ** (fade_db / 20 * np.sin(2 * np.pi * fade_hz * np.arange(len(env)) / fs + fade_phase))
    B = 2 * a_hi; s2 = fs / (B * 10 ** (cnr_db / 10))
    s = env + rng.normal(0, math.sqrt(s2 / 2), env.shape) + 1j * rng.normal(0, math.sqrt(s2 / 2), env.shape)
    S = np.fft.fft(s); S[np.abs(np.fft.fftfreq(len(s), 1 / fs)) > B / 2 * 1.1] = 0
    e = np.abs(np.fft.ifft(S))
    if agc:
        w = int(0.2 * fs); e = e / (np.convolve(e, np.ones(w) / w, mode="same") + 1e-9)
    d = apply(e, fs, lambda f: bw_hp(f, a_lo, 4) * bw_lp(f, a_hi, 4))
    return d / (np.max(np.abs(d)) + 1e-12) * 0.5


def soundcard(x, fs, ppm=0.0, noise_db=-80.0, rng=None):
    """Aufnahme mit abweichendem Takt (ppm) + Grundrauschen."""
    rng = rng or np.random.default_rng(1)
    if ppm: x = _resample(x, fs, int(round(fs * (1 + ppm * 1e-6))))
    return x + rng.normal(0, 10 ** (noise_db / 20), x.shape)


def awgn(x, snr_db, f_lo, f_hi, fs, rng=None):
    """Weißes Rauschen; SNR bezogen auf die Signalleistung im Band [f_lo, f_hi]."""
    rng = rng or np.random.default_rng(2)
    p = np.mean(x[np.abs(x) > 1e-6] ** 2)
    return x + rng.normal(0, 1, x.shape) * math.sqrt(p / 10 ** (snr_db / 10) / ((f_hi - f_lo) / (fs / 2)))
