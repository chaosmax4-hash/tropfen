"""Übertragungs-Schicht: OFDM-Funkmodem (Profile, QAM, Rahmen, Sender, Empfänger)."""
import binascii, hashlib, math, zlib
from functools import lru_cache
from tropfen import resources
from tropfen.deps import _need_numpy, np
from tropfen.audio.ldpc import ldpc_code
from tropfen.errors import OFDMError, OFDMNotFound


# ---------- Profile, Modulationen, Coderaten ----------
PILOT_SPACING, PILOT_SHIFT, PILOT_PERIOD, PILOT_BOOST = 12, 3, 4, 4 / 3
OFDM_PROFILE_DEFS = {         # pid: (Name, Beschreibung, fs, N, cp, k_lo, k_hi) – Träger k·31,25 Hz
    0: ("Funk 3 kHz", "Walkie-Talkie / FM / AM über Mikrofon und Lautsprecher", 8000, 256, 32, 13, 92),
    1: ("Funk schmal", "schmale oder alte Funkgeräte, starke Rand-Dämpfung", 8000, 256, 32, 19, 83),
    2: ("Breit 5 kHz", "Datenbuchse/9600-Port, Kabel, PC – Funk nur mit ≥ 5 kHz NF-Bandbreite", 12000, 384, 48, 13, 152),
}
OFDM_MODS = [1, 2, 4, 6, 8, 10]                                # Bits pro Träger-Symbol
OFDM_MOD_NAMES = {1: "BPSK", 2: "QPSK", 4: "16-QAM", 6: "64-QAM", 8: "256-QAM", 10: "1024-QAM"}
# (3.9.1) Rate-Index 4 = 1/3: noch robuster als 1/2 (≈ 2,2 dB weniger SNR nötig, ⅔ des Tempos). Im Kopf als
# Version 2 + Rate-Feld 0 (das 2-Bit-Feld war voll) – ältere Versionen ignorieren solche Rahmen einfach.
OFDM_RATES = [(1, 2), (2, 3), (3, 4), (5, 6), (1, 3)]
OFDM_RATE_NAMES = ["1/2", "2/3", "3/4", "5/6", "1/3"]
LDPC_N = 2304
HDR_N, HDR_K = 256, 64
OFDM_VERSION = 1
PTYPE_RAW, PTYPE_TEXT, PTYPE_BUNDLE, PTYPE_TEST, PTYPE_FOUNTAIN, PTYPE_CTRL, PTYPE_LINK = 1, 2, 3, 4, 5, 6, 7
PTYPE_NAMES = {1: "Stufe-2/3-Nachricht", 2: "Stufe-1-Text", 3: "Schlüsselbund", 4: "Kanaltest", 5: "Sitzungspaket",
               6: "Steuer-/Berichtsrahmen", 7: "Direktverbindung"}
# Spitze/Effektivwert nach der Begrenzung je Modulation und Coderate (3.4: fein abgestimmt – Hilfe, Kapitel 13).
# Weniger = mehr mittlere Leistung bei gleicher Spitze (Funkgeräte begrenzen die Spitze: Hub bzw. Modulationsgrad),
# aber mehr Eigenverzerrung. Gemessen wurde der nötige Spitzen-Rausch-Abstand bei absolutem Rauschen, ≥ 23/24 Rahmen.
CLIP_TABLE = {1: (1.5, 1.5, 1.5, 1.5), 2: (1.6, 1.6, 1.6, 1.6), 4: (1.7, 1.8, 1.9, 2.1),
              6: (2.1, 2.3, 2.4, 2.5), 8: (2.4, 2.6, 2.8, 3.0), 10: (2.6, 3.0, 3.2, 3.4)}
CLIP_TABLE = {b: v + (v[0],) for b, v in CLIP_TABLE.items()}   # 1/3 wie 1/2
# „sauber“ = die vorsichtigere Begrenzung aus 3.3: besser bei sehr gutem, nicht rauschbegrenztem Signal (wenig
# Eigenverzerrung für 64- bis 1024-QAM). Welche Variante besser ist, entscheidet der Kanaltest je Strecke.
CLIP_CLEAN = {1: 2.2, 2: 2.4, 4: 2.8, 6: 3.2, 8: 3.6, 10: 3.6}
CLIP_RATIO = CLIP_CLEAN                                        # (3.3-Name)
SPITZE_NAMES = {"leistung": "Leistung (Standard)", "sauber": "Sauber (sehr gutes Signal)"}


def clip_ratio(b: int, ri: int, spitze: str = "leistung") -> float:
    return CLIP_CLEAN[b] if spitze == "sauber" else CLIP_TABLE[b][ri]
OFDM_PEAK = 0.89                                               # Spitzenpegel der WAV bei „Pegel 0 dB“ (−1 dBFS)
OFDM_MAX_PAYLOAD = 512 << 10
OFDM_LEVELS_DB = [0, -3, -6, -9, -12, -15, -18]


def _n_pilots(Nc: int, s: int) -> int:
    first = PILOT_SHIFT * (s % PILOT_PERIOD) % PILOT_SPACING
    return 0 if first >= Nc else (Nc - 1 - first) // PILOT_SPACING + 1


def _prof_geom(pid: int):
    _n, _d, fs, N, cp, klo, khi = OFDM_PROFILE_DEFS[pid]
    return fs, N, cp, klo, khi, khi - klo + 1


def ofdm_profile_label(pid: int) -> str:
    name, desc, fs, N, _cp, klo, khi = OFDM_PROFILE_DEFS[pid]
    return f"P{pid} · {name} ({klo * fs / N:.0f}–{khi * fs / N:.0f} Hz)"


def ofdm_net_bps(pid: int, b: int, ri: int) -> float:
    """Netto-Bitrate im Datenteil (ohne Präambel/Kopf/Vorlauf)."""
    fs, N, cp, _klo, _khi, Nc = _prof_geom(pid)
    n, d = OFDM_RATES[ri]
    avg = sum(Nc - _n_pilots(Nc, s) for s in range(PILOT_PERIOD)) / PILOT_PERIOD
    return avg * b * n / d * fs / (N + cp)


def _frame_dims(pid: int, b: int, ri: int, length: int) -> dict:
    """Rahmenaufbau (rein rechnerisch, ohne numpy): Kopf-Symbole H, Daten-Symbole D, Codewörter ncw …"""
    fs, N, cp, _klo, _khi, Nc = _prof_geom(pid)
    n, d = OFDM_RATES[ri]; k = LDPC_N * n // d
    Lb = 8 * (length + 4)                                     # Nutzdaten + CRC-32
    ncw = max(1, -(-Lb // k))
    H = cap = 0
    while cap < HDR_N:
        cap += Nc - _n_pilots(Nc, H); H += 1
    nq = -(-ncw * LDPC_N // b)                                # QAM-Symbole
    D = cap = 0
    while cap < nq:
        cap += Nc - _n_pilots(Nc, H + D); D += 1
    return dict(k=k, Lb=Lb, ncw=ncw, H=H, nq=nq, D=D, S=H + D)


def ofdm_duration(pid: int, b: int, ri: int, length: int, lead_s: float = 0.5) -> float:
    """Dauer der WAV in Sekunden."""
    fs, N, cp, *_ = _prof_geom(pid)
    S = _frame_dims(pid, b, ri, length)["S"]
    return lead_s + (2 * cp + 2 * N + S * (N + cp) + cp + N) / fs + 0.03 + 0.1


class OFDMProfile:
    def __init__(self, pid: int):
        self.pid = pid
        self.name, self.desc, fs, N, cp, k_lo, k_hi = OFDM_PROFILE_DEFS[pid]
        self.fs, self.N, self.cp, self.k_lo, self.k_hi = fs, N, cp, k_lo, k_hi
        self.Nc = k_hi - k_lo + 1
        self.Ns = N + cp
        self.df = fs / N
        self.k = np.arange(k_lo, k_hi + 1)
        self.f_lo, self.f_hi = k_lo * self.df, k_hi * self.df
        self.backoff = cp // 4                                   # FFT-Fenster etwas früher (Schutz vor Nachläufern)
        seed = f"Tropfen/OFDM/v1/profile{pid}".encode()
        q = np.frombuffer(hashlib.shake_256(seed + b"/lts").digest(self.Nc), dtype=np.uint8) & 3
        self.lts = np.exp(1j * (np.pi / 4 + np.pi / 2 * q))     # Trainingssymbol: QPSK, Betrag 1
        pv = np.frombuffer(hashlib.shake_256(seed + b"/pilot").digest(self.Nc), dtype=np.uint8) & 1
        self.pilot_val = (1.0 - 2.0 * pv) * PILOT_BOOST          # Piloten: BPSK, angehoben
        self.lts_time = self.ifft(self.lts[None, :])[0]
        self.sym_rate = fs / self.Ns

    def ifft(self, X):
        F = np.zeros((X.shape[0], self.N // 2 + 1), dtype=complex)
        F[:, self.k_lo:self.k_hi + 1] = X
        return np.fft.irfft(F, n=self.N, axis=1) * (self.N / math.sqrt(2 * self.Nc))

    def fft(self, x):
        return np.fft.rfft(x, n=self.N)[self.k_lo:self.k_hi + 1] * (math.sqrt(2 * self.Nc) / self.N)

    def pilot_mask(self, s: int):
        c = np.arange(self.Nc)
        return ((c - PILOT_SHIFT * (s % PILOT_PERIOD)) % PILOT_SPACING) == 0

    def data_mask(self, S: int, first: int = 0):
        """(S, Nc): True an Datenträgern der Symbole first … S−1."""
        m = np.zeros((S, self.Nc), dtype=bool)
        for s in range(first, S):
            m[s] = ~self.pilot_mask(s)
        return m


@lru_cache(maxsize=4)
def ofdm_profile(pid: int) -> OFDMProfile:
    _need_numpy()
    return OFDMProfile(pid)


# ---------- Hilfen: Resampling, Bandfilter, Bits ----------
def resample_fft(x, fs_in: int, fs_out: int):
    """Abtastratenwandlung über die FFT (exakt bandbegrenzt, beliebige ganzzahlige Raten)."""
    x = np.asarray(x, dtype=np.float64)
    if fs_in == fs_out: return x.copy()
    g = math.gcd(int(fs_in), int(fs_out)); up, down = int(fs_out) // g, int(fs_in) // g
    L = len(x); Lp = -(-L // down) * down
    X = np.fft.rfft(x, n=Lp)
    Lo = Lp // down * up
    Xo = np.zeros(Lo // 2 + 1, dtype=complex)
    m = min(len(X), len(Xo)) - (1 if up < down else 0)
    Xo[:m] = X[:m]
    y = np.fft.irfft(Xo, n=Lo) * (Lo / Lp)
    return y[: int(round(L * up / down))]


def band_filter(x, fs: int, f_lo: float, f_hi: float, trans: float = 100.0):
    """Nullphasiges FFT-Bandfilter mit Kosinus-Übergängen (Breite trans)."""
    L = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(L, 1 / fs)
    g = np.ones_like(f)
    lo = f < f_lo
    g[lo] = 0.5 * (1 + np.cos(np.pi * np.clip((f_lo - f[lo]) / trans, 0, 1)))
    hi = f > f_hi
    g[hi] = 0.5 * (1 + np.cos(np.pi * np.clip((f[hi] - f_hi) / trans, 0, 1)))
    return np.fft.irfft(X * g, n=L)


def _prbs_bits(tag: bytes, n: int):
    return np.unpackbits(np.frombuffer(hashlib.shake_256(b"Tropfen/OFDM/prbs|" + tag).digest((n + 7) // 8),
                                       dtype=np.uint8))[:n]


@lru_cache(maxsize=1)
def _hdr_scrambler():
    """Feste Verwürfelung der 256 Kopf-Codebits (der Empfänger kennt beim Kopf noch nichts vom Rahmen)."""
    return _prbs_bits(b"hdr-scr", HDR_N)


def _interleaver(tag: bytes, n: int):
    """Zufällige (SHAKE256-)Permutation über ALLE Codebits des Rahmens: jedes Codewort verteilt sich über alle
       Symbole und Träger – Knackser und schwache Träger treffen viele Codewörter nur ein wenig."""
    keys = np.frombuffer(hashlib.shake_256(b"Tropfen/OFDM/il|" + tag).digest(8 * n), dtype=">u8")
    return np.argsort(keys, kind="stable")


# ---------- QAM (Gray) und weiche Entscheidung ----------
@lru_cache(maxsize=8)
def _qam_axis(b: int):
    """Pegel und Gray-Bitmuster einer Achse. b = Bits pro Symbol (1 = BPSK). Mittlere Symbolenergie 1."""
    if b == 1:
        return np.array([1.0, -1.0]), np.array([[0], [1]], dtype=np.uint8)
    h = b // 2; L = 1 << h
    levels = np.arange(L) * 2.0 - (L - 1)
    gray = np.arange(L) ^ (np.arange(L) >> 1)
    bits = ((gray[:, None] >> np.arange(h - 1, -1, -1)) & 1).astype(np.uint8)
    return levels / math.sqrt(2 * (L * L - 1) / 3), bits


def qam_map(bits, b: int):
    bits = np.asarray(bits, dtype=np.uint8).reshape(-1, b)
    lv, pat = _qam_axis(b)
    if b == 1:
        return lv[bits[:, 0]].astype(complex)
    h = b // 2
    w = 1 << np.arange(h - 1, -1, -1)
    lut = np.zeros(1 << h, dtype=np.int64)
    lut[(pat * w).sum(1)] = np.arange(1 << h)
    return lv[lut[(bits[:, :h] * w).sum(1)]] + 1j * lv[lut[(bits[:, h:] * w).sum(1)]]


def qam_llr(y, var, b: int):
    """Max-Log-LLR (positiv = Bit 0). y: (M,), var: komplexe Rauschvarianz je Symbol (M,). -> (M, b)."""
    lv, pat = _qam_axis(b)
    var = np.maximum(var, 1e-12)

    def axis(v, h):
        d = (v[:, None] - lv[None, :]) ** 2
        out = np.empty((len(v), h))
        for j in range(h):
            one = pat[:, j] == 1
            out[:, j] = d[:, one].min(1) - d[:, ~one].min(1)
        return out
    if b == 1:
        return axis(y.real, 1) / var[:, None]
    h = b // 2
    return np.concatenate([axis(y.real, h), axis(y.imag, h)], axis=1) / var[:, None]


# ---------- Kopf: 64 Bit, LDPC (256, 64), BPSK ----------
def _hdr_pack(pid, mi, ri, ptype, length, tidx=0):
    ver, rf = (OFDM_VERSION, ri) if ri < 4 else (OFDM_VERSION + 1, ri - 4)     # Rate 1/3: Version 2
    v = (ver << 44) | (pid << 41) | (mi << 38) | (rf << 36) | (ptype << 33) | (length << 9) | (tidx & 0x1FF)
    b6 = v.to_bytes(6, "big")
    return np.unpackbits(np.frombuffer(b6 + binascii.crc_hqx(b6, 0xFFFF).to_bytes(2, "big"), dtype=np.uint8))


def _hdr_unpack(bits):
    by = np.packbits(bits.astype(np.uint8)).tobytes()
    if binascii.crc_hqx(by[:6], 0xFFFF) != int.from_bytes(by[6:8], "big"): return None
    v = int.from_bytes(by[:6], "big")
    ver, pid, mi, ri = v >> 44, (v >> 41) & 7, (v >> 38) & 7, (v >> 36) & 3
    ptype, length, tidx = (v >> 33) & 7, (v >> 9) & 0xFFFFFF, v & 0x1FF
    if ver not in (OFDM_VERSION, OFDM_VERSION + 1) or pid not in OFDM_PROFILE_DEFS or mi >= len(OFDM_MODS) or not 1 <= ptype <= 7:
        return None
    if ver == OFDM_VERSION + 1:
        if ri != 0: return None
        ri = 4
    return dict(pid=pid, mi=mi, b=OFDM_MODS[mi], ri=ri, ptype=ptype, length=length, tidx=tidx)


# ---------- Sender ----------
def _frame_symbols(P, payload: bytes, ptype: int, b: int, ri: int, tidx: int = 0):
    """Alle Träger-Symbole eines Rahmens: (S, Nc) komplex, dazu Rahmenmaße und Kennung (tag)."""
    dims = _frame_dims(P.pid, b, ri, len(payload))
    tag = f"{P.pid}|{b}|{ri}|{dims['ncw']}".encode()
    hbits = ldpc_code(HDR_N, HDR_K, 5).encode(_hdr_pack(P.pid, OFDM_MODS.index(b), ri, ptype, len(payload), tidx)[None, :])[0]
    hbits = hbits ^ _hdr_scrambler()                         # verwürfeln: keine langen Gleich-Folgen auf den Trägern
    pb = np.unpackbits(np.frombuffer(payload + zlib.crc32(payload).to_bytes(4, "big"), dtype=np.uint8))
    info = np.zeros(dims["ncw"] * dims["k"], dtype=np.uint8); info[:pb.size] = pb
    cw = ldpc_code(LDPC_N, dims["k"]).encode(info.reshape(dims["ncw"], dims["k"])).reshape(-1)
    # verwürfeln (XOR mit SHAKE-Folge): sonst ergäben die vielen bekannten Nullen kurzer Nachrichten (verkürzter Code)
    # immer denselben QAM-Punkt auf vielen Trägern -> riesige Signalspitzen -> starke Verzerrung durch die Begrenzung
    chan = cw[_interleaver(tag, cw.size)] ^ _prbs_bits(tag + b"/scr", cw.size)
    pad = _prbs_bits(tag + b"/pad", dims["nq"] * b - chan.size)
    qsym = qam_map(np.concatenate([chan, pad]), b)
    S, H = dims["S"], dims["H"]
    X = np.zeros((S, P.Nc), dtype=complex)
    hpos = qpos = 0
    for s in range(S):
        pm = P.pilot_mask(s); X[s, pm] = P.pilot_val[pm]
        dc = np.flatnonzero(~pm)
        if s < H:
            take = min(len(dc), HDR_N - hpos)
            X[s, dc] = np.concatenate([1.0 - 2.0 * hbits[hpos:hpos + take],
                                       1.0 - 2.0 * _prbs_bits(tag + b"/hfill" + bytes([s]), len(dc) - take)])
            hpos += take
        else:
            take = min(len(dc), dims["nq"] - qpos)
            vals = qsym[qpos:qpos + take]; qpos += take
            if take < len(dc):
                vals = np.concatenate([vals, qam_map(_prbs_bits(tag + b"/tail", (len(dc) - take) * b), b)])
            X[s, dc] = vals
    return X, dims, tag


def _frame_body(P, X, clip: float):
    """Zeitsignal (Abtastrate des Profils): Präambel (2× Training) | Symbole mit Schutzintervall | Postambel,
       Spitzen begrenzt (Clip & Filter, 3 Durchgänge)."""
    lts = P.lts_time
    syms = P.ifft(X)
    body = np.concatenate([lts[-2 * P.cp:], lts, lts,
                           np.concatenate([syms[:, -P.cp:], syms], axis=1).reshape(-1),
                           lts[-P.cp:], lts])
    A = clip * math.sqrt(np.mean(body ** 2))
    for _ in range(3):
        body = band_filter(np.clip(body, -A, A), P.fs, P.f_lo - 60, P.f_hi + 60)
    return body


def _lead_tone(fs: int, freq: float, rms: float, seconds: float):
    n = int(round(seconds * fs))
    t = np.arange(n) / fs
    lead = math.sqrt(2) * rms * np.sin(2 * np.pi * freq * t)
    nr = min(n, int(0.02 * fs))
    if nr:
        lead[:nr] *= 0.5 * (1 - np.cos(np.pi * np.arange(nr) / nr))
    return lead


def _check_fs_out(P, fs_out: int):
    if not isinstance(fs_out, int) or isinstance(fs_out, bool) or not 8000 <= fs_out <= 384000:
        raise ValueError("OFDM: Abtastrate sr muss eine ganze Zahl zwischen 8000 und 384000 sein.")
    if fs_out < P.fs:
        raise ValueError(f"OFDM: Profil P{P.pid} braucht mindestens sr = {P.fs} (jetzt {fs_out}).")


def ofdm_tx(payload: bytes, ptype: int, pid: int, b: int, ri: int, fs_out: int = 48000, lead_s: float = 0.5,
            level_db: float = 0.0, clip=None, tidx: int = 0, spitze: str = "leistung"):
    """Ein OFDM-Rahmen als Audiosignal (float, Spitze = OFDM_PEAK · 10^(Pegel/20))."""
    return ofdm_tx_frames([(payload, ptype, tidx)], pid, b, ri, fs_out, lead_s, level_db, clip, spitze)


def ofdm_tx_frames(frames, pid: int, b: int, ri: int, fs_out: int = 48000, lead_s: float = 0.5,
                   level_db: float = 0.0, clip=None, spitze: str = "leistung"):
    """Mehrere Rahmen in EINER Sendung: Vorlauf-Ton, dann die Rahmen direkt hintereinander (jeder mit eigener
       Präambel/Postambel, also einzeln auffindbar). frames: Liste (Nutzlast, Typ[, Testindex])."""
    _need_numpy()
    if not frames: raise ValueError("OFDM: keine Rahmen.")
    for fr in frames:
        if len(fr[0]) > OFDM_MAX_PAYLOAD:
            raise ValueError(f"OFDM: Rahmen zu groß ({len(fr[0])} Byte, Grenze {OFDM_MAX_PAYLOAD >> 10} KiB) – "
                             "längere Nachrichten werden über eine Sitzung (mehrere Rahmen) gesendet.")
    if b not in OFDM_MODS or not 0 <= ri < len(OFDM_RATES) or pid not in OFDM_PROFILE_DEFS:
        raise ValueError("OFDM: unbekanntes Profil, Modulation oder Coderate.")
    if not (math.isfinite(lead_s) and 0 <= lead_s <= 10):
        raise ValueError("OFDM: Vorlauf muss zwischen 0 und 10 Sekunden liegen.")
    if not (math.isfinite(level_db) and -40 <= level_db <= 0):
        raise ValueError("OFDM: Pegel muss zwischen −40 und 0 dB liegen.")
    P = ofdm_profile(pid)
    _check_fs_out(P, fs_out)
    bodies = []
    for i, fr in enumerate(frames):
        resources.progress(i / len(frames), f"OFDM: Rahmen {i + 1} von {len(frames)} erzeugen")
        X, _dims, _tag = _frame_symbols(P, fr[0], fr[1], b, ri, fr[2] if len(fr) > 2 else 0)
        bodies.append(_frame_body(P, X, clip_ratio(b, ri, spitze) if clip is None else clip))
    rms = math.sqrt(np.mean(bodies[0] ** 2))
    x = np.concatenate([_lead_tone(P.fs, (P.k_lo + P.k_hi) // 2 * P.df, rms, lead_s)] + bodies
                       + [np.zeros(int(0.03 * P.fs))])
    x = resample_fft(band_filter(x, P.fs, P.f_lo - 60, P.f_hi + 60), P.fs, fs_out)
    sil = np.zeros(int(0.05 * fs_out))
    x = np.concatenate([sil, x, sil])
    return x * (OFDM_PEAK * 10 ** (level_db / 20) / np.max(np.abs(x)))


def ofdm_frame_seconds(pid: int, b: int, ri: int, length: int) -> float:
    """Dauer EINES Rahmens (ohne Vorlauf) in Sekunden."""
    fs, N, cp, *_ = _prof_geom(pid)
    S = _frame_dims(pid, b, ri, length)["S"]
    return (2 * cp + 2 * N + S * (N + cp) + cp + N) / fs


# ---------- Empfänger ----------
def _ncorr(y, tmpl):
    """Normierte Kreuzkorrelation (−1 … 1) für jede Startposition."""
    N = len(tmpl); L = len(y)
    if L < N + 1: return np.zeros(1)
    nfft = 1 << (L + N - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(y, nfft) * np.conj(np.fft.rfft(tmpl, nfft)), nfft)[:L - N + 1]
    cs = np.concatenate([[0.0], np.cumsum(y * y)])
    e = cs[N:] - cs[:-N]
    return c / np.sqrt(np.maximum(e, 1e-20) * np.sum(tmpl * tmpl))


def _find_preambles(y, P, thr: float = 0.35, maxc: int = 64):
    """Kandidaten für Rahmenanfänge: zwei gleiche Trainingssymbole im Abstand N (Vorzeichen egal: auch ein
       verpoltes Funkgerät wird erkannt). Rückgabe [(Güte, Position)], Korrelation."""
    nc = _ncorr(y, P.lts_time)
    if len(nc) <= P.N: return [], nc
    a, bb = nc[:-P.N], nc[P.N:]
    met = np.where(np.sign(a) == np.sign(bb), np.minimum(np.abs(a), np.abs(bb)), 0.0)
    idx = np.flatnonzero(met >= thr)                           # nur nahe echter Präambeln über der Schwelle
    if not idx.size: return [], nc
    out = []
    for g in np.split(idx, np.flatnonzero(np.diff(idx) > 2 * P.N) + 1):
        i = int(g[np.argmax(met[g])]); out.append((float(met[i]), i))
    out.sort(key=lambda c: -c[0])
    return out[:maxc], nc


def _parabolic(v, i: int) -> float:
    if 0 < i < len(v) - 1:
        a, b_, c = abs(v[i - 1]), abs(v[i]), abs(v[i + 1])
        den = a - 2 * b_ + c
        if den != 0: return i + 0.5 * (a - c) / den
    return float(i)


def frac_resample(y, start: float, step: float, count: int, taps: int = 48):
    """Liest y an den Stellen start + j·step (Kaiser-gefensterte Sinc-Interpolation): rechnet eine abweichende
       Soundkarten-Abtastrate exakt heraus (kein Zeitdrift, keine Störung zwischen den Trägern)."""
    half = taps // 2
    m = np.arange(-half + 1, half + 1)
    out = np.empty(count)
    ypad = np.concatenate([np.zeros(taps), y, np.zeros(taps)])
    for c0 in range(0, count, 16384):
        j = np.arange(c0, min(count, c0 + 16384))
        pos = start + j * step
        i0 = np.floor(pos).astype(np.int64); fr = pos - i0
        d = m[None, :] - fr[:, None]
        x = 1 - (d / (half + 0.5)) ** 2
        kw = np.where(x > 0, np.i0(8.0 * np.sqrt(np.clip(x, 0, 1))) / np.i0(8.0), 0.0)
        idx = np.clip(i0[:, None] + m[None, :] + taps, 0, len(ypad) - 1)
        out[j] = np.sum(ypad[idx] * np.sinc(d) * kw, axis=1)
    return out


def _precise_rho(y, P, t0: float, tp: float, D_nom: float) -> float:
    """Abtastratenverhältnis aus Präambel und Postambel: Phasenanstieg des Kreuzspektrums (der Kanal kürzt sich
       heraus) liefert den Abstand auf ~1/100 Sample genau."""
    N, b0 = P.N, P.backoff
    a, c = int(round(t0)) - b0, int(round(tp)) - b0
    if a < 0 or c + N > len(y): return (tp - t0) / D_nom
    cr = P.fft(y[c:c + N]) * np.conj(P.fft(y[a:a + N]))
    frac = -np.angle(np.sum(cr[1:] * np.conj(cr[:-1]))) * N / (2 * np.pi)
    D = (c - a) + frac
    if abs(D - (tp - t0)) > 2.0: return (tp - t0) / D_nom
    return D / D_nom


def _drift_from_pilots(y, P, t0: float, S: int):
    """Abtastratenverhältnis OHNE Postambel (Aufnahme zu früh beendet): Laufzeit je Symbol aus der Phasensteigung
       benachbarter Piloten (Mehrdeutigkeit N/12 per Unwrap über die Symbole aufgelöst), Geradenanpassung."""
    N, b0 = P.N, P.backoff

    def win(st):
        i = int(math.floor(st)); fr = st - i
        if i < 0 or i + N > len(y): return None
        return P.fft(y[i:i + N]) * np.exp(2j * np.pi * P.k * fr / N)
    A, B = win(t0 - b0), win(t0 + N - b0)
    if A is None or B is None: return None
    Hc = (A + B) / (2 * P.lts)
    ph, wt = [], []
    for s in range(S):
        Y = win(t0 + 2 * N + s * P.Ns + P.cp - b0)
        if Y is None: break
        pm = np.flatnonzero(P.pilot_mask(s))
        Z = Y[pm] / (Hc[pm] * P.pilot_val[pm])
        w = np.abs(Hc[pm]) ** 2
        d = np.sum(Z[1:] * np.conj(Z[:-1]) * np.sqrt(w[1:] * w[:-1]))
        ph.append(np.angle(d)); wt.append(abs(d))
    if len(ph) < 8: return None
    delay = -np.unwrap(np.array(ph)) * N / (2 * np.pi * PILOT_SPACING)       # Verspätung in Samples
    sl = np.polyfit(np.arange(len(delay)) * P.Ns, delay, 1, w=np.sqrt(np.array(wt) + 1e-12))[0]
    if not np.isfinite(sl) or abs(sl) > 600e-6: return None
    return 1.0 + sl


def _smooth_freq(H, w: int = 9, wt=None):
    """Glättet einen Kanalverlauf über die Frequenz: lineare Phase abziehen, gewichtete lokale quadratische
       Regression, lineare Phase wieder aufprägen."""
    n = len(H)
    wt = np.ones(n) if wt is None else np.asarray(wt, dtype=float)
    lin = np.exp(1j * np.angle(np.sum(H[1:] * np.conj(H[:-1]) * np.sqrt(wt[1:] * wt[:-1]))) * np.arange(n))
    G = H / lin
    out = np.empty(n, dtype=complex)
    h = w // 2
    x = np.arange(n)
    for i in range(n):
        lo, hi = max(0, i - h), min(n, i + h + 1)
        xs = (x[lo:hi] - i).astype(float); ww = np.sqrt(wt[lo:hi])
        A = np.vstack([np.ones_like(xs), xs, xs * xs]).T if hi - lo >= 5 else np.ones((hi - lo, 1))
        coef = np.linalg.lstsq(A * ww[:, None], G[lo:hi] * ww, rcond=None)[0]
        out[i] = coef[0]
    return out * lin


def _smooth_time(v, w: int = 9):
    """Lokale lineare Regression über w Symbole (vektorisiert über Summenreihen)."""
    v = np.asarray(v, dtype=float)
    n = len(v)
    if w <= 1 or n < 3: return v.copy()
    h = w // 2
    x = np.arange(n, dtype=float)

    def csum(a): return np.concatenate([[0.0], np.cumsum(a)])
    S0, S1, S2, T0, T1 = csum(np.ones(n)), csum(x), csum(x * x), csum(v), csum(x * v)
    lo = np.maximum(0, np.arange(n) - h); hi = np.minimum(n, np.arange(n) + h + 1)
    n0 = S0[hi] - S0[lo]; sx = S1[hi] - S1[lo]; sxx = S2[hi] - S2[lo]; sy = T0[hi] - T0[lo]; sxy = T1[hi] - T1[lo]
    den = n0 * sxx - sx * sx
    slope = np.where(den > 1e-9, (n0 * sxy - sx * sy) / np.where(den > 1e-9, den, 1), 0.0)
    return (sy - slope * sx) / n0 + slope * x


class _Demod:
    """FFT aller Symbole eines Rahmens + Kanal-/Rauschschätzung: statischer Kanal H (Training + bekannte Träger),
       je Symbol Gewinn und Zeitversatz (ML-Suche über die bekannten Träger), Rauschen je Träger, Störfaktor je
       Symbol (Knackser)."""

    def __init__(self, y, P, t0: float, S: int, span: float = 4.0):
        self.P = P; N, b0 = P.N, P.backoff; self.span = span

        def win(st):
            i = int(math.floor(st)); fr = st - i
            seg = y[max(i, 0):i + N]
            if i < 0: seg = np.concatenate([np.zeros(-i), seg])
            if len(seg) < N: seg = np.concatenate([seg, np.zeros(N - len(seg))])
            return P.fft(seg) * np.exp(2j * np.pi * P.k * fr / N)
        self.L1 = win(t0 - b0); self.L2 = win(t0 + N - b0)
        self.Y = np.array([win(t0 + 2 * N + s * P.Ns + P.cp - b0) for s in range(S)])
        self.S = S
        self.ref = np.zeros((S, P.Nc), dtype=complex)          # bekannte Symbole (Piloten, Kopf, Entscheidungen)
        self.rel = np.zeros((S, P.Nc), dtype=bool)
        for s in range(S):
            pm = P.pilot_mask(s); self.ref[s, pm] = P.pilot_val[pm]; self.rel[s, pm] = True
        self.estimate()

    def estimate(self, iters: int = 3):
        P = self.P; N = P.N
        H = _smooth_freq((self.L1 + self.L2) / (2 * P.lts))
        kk = P.k
        span = self.span
        grid = np.linspace(-span, span, int(span * 20) + 1)
        E = np.exp(-2j * np.pi * kk[:, None] * grid[None, :] / N)
        dense = self.rel.mean() > 0.5
        tw = 3 if dense else 9                                  # viele bekannte Träger -> wenig glätten
        rows = np.arange(self.S)
        for _ in range(iters):
            W = np.where(self.rel, np.abs(H[None, :] * self.ref) ** 2, 0.0)
            Z = np.where(self.rel, self.Y / np.where(self.rel, H[None, :] * self.ref, 1), 0)
            F = (W * Z) @ E
            jj = np.clip(np.argmax(np.abs(F), axis=1), 1, len(grid) - 2)
            a, b_, c = np.abs(F[rows, jj - 1]), np.abs(F[rows, jj]), np.abs(F[rows, jj + 1])
            den = a - 2 * b_ + c
            off = np.where(den != 0, 0.5 * (a - c) / np.where(den != 0, den, 1), 0)
            tau = grid[jj] + off * (grid[1] - grid[0])
            g = np.sum(W * Z * np.exp(-2j * np.pi * kk[None, :] * tau[:, None] / N), axis=1) / np.maximum(W.sum(1), 1e-12)
            g = _smooth_time(np.abs(g), tw) * np.exp(1j * _smooth_time(np.unwrap(np.angle(g)), tw))
            g = np.where(np.abs(g) > 1e-6, g, 1e-6)                    # stumme Symbole (Aufnahme zu Ende) abfangen
            tau = _smooth_time(tau, tw)
            C = g[:, None] * np.exp(2j * np.pi * kk[None, :] * tau[:, None] / N)
            num = (self.L1 + self.L2) / P.lts
            den_ = np.full(P.Nc, 2.0)
            Z = np.where(self.rel, self.Y / np.where(self.rel, C * self.ref, 1), 0)
            Wt = np.where(self.rel, np.abs(self.ref) ** 2, 0)
            num = num + (Z * Wt).sum(0); den_ = den_ + Wt.sum(0)
            H = _smooth_freq(num / den_, 3 if dense else 9, den_)
        self.H, self.C, self.tau = H, C, tau
        r_l = np.abs(self.L1 - self.L2) ** 2 / 2
        R = np.where(self.rel, np.abs(self.Y - H[None, :] * C * self.ref) ** 2, 0)
        sig2 = (R.sum(0) + r_l) / (self.rel.sum(0) + 1)
        sig2 = np.convolve(np.pad(sig2, 3, mode="edge"), np.ones(7) / 7, mode="valid")
        self.sig2 = np.maximum(sig2, 1e-9 * np.mean(np.abs(H) ** 2))
        cnt = self.rel.sum(1)
        self.eta = np.maximum(1.0, np.where(cnt > 0, (R / self.sig2[None, :]).sum(1) / np.maximum(cnt, 1), 1.0))

    def equalize(self, mask):
        """Entzerrte Werte und Rauschvarianz für alle Träger in mask (zeilenweise, wie der Sender sie füllt)."""
        G = (self.H[None, :] * self.C)[mask]
        G = np.where(np.abs(G) > 1e-12, G, 1e-12)
        var = (self.sig2[None, :] * self.eta[:, None])[mask] / np.abs(G) ** 2
        return self.Y[mask] / G, var

    def snr_db(self):
        return 10 * np.log10(np.abs(self.H) ** 2 / self.sig2)


def _read_header(y, P, t0: float):
    """Kopf lesen (vor der Taktkorrektur – der Kopf ist kurz). Rückgabe dict oder None."""
    H = _frame_dims(P.pid, 1, 0, 0)["H"]
    dm = _Demod(y, P, t0, H)
    hm = P.data_mask(H)
    x, v = dm.equalize(hm)
    llr = np.nan_to_num(qam_llr(x, v, 1).reshape(-1)[:HDR_N], nan=0.0, posinf=30.0, neginf=-30.0)
    llr = llr * (1.0 - 2.0 * _hdr_scrambler())                  # Verwürfelung rückgängig (im LLR-Bereich)
    hard, ok, _post = ldpc_code(HDR_N, HDR_K, 5).decode(llr[None, :])
    if not ok[0]: return None
    hdr = _hdr_unpack(hard[0, :HDR_K])
    if hdr is None or hdr["pid"] != P.pid: return None
    hdr["cw"] = hard[0]
    return hdr


def _sync(y, P, t0: float, nc, S: int):
    """Abtasttakt aus Postambel (sonst aus den Piloten) bestimmen und exakt herausrechnen. -> (y, t0, rho)."""
    N = P.N
    t_post = t0 + 2 * N + S * P.Ns + P.cp
    D = t_post - t0
    span = int(500e-6 * D) + 6
    lo, hi = int(t_post) - span, int(t_post) + span
    rho = 1.0
    if 0 <= lo and hi < len(nc):
        seg = np.abs(nc[lo:hi + 1]); j = int(np.argmax(seg))
        if seg[j] > 0.25:
            rho = _precise_rho(y, P, t0, _parabolic(nc, lo + j), D)
            if abs(rho - 1) > 600e-6: rho = 1.0
    margin = 4 * N
    cnt = int(math.ceil(t_post + N + 2 * margin - t0)) + N
    if rho == 1.0 and S >= 8:
        r1 = _drift_from_pilots(y, P, t0, S)
        if r1 is not None and abs(r1 - 1) > 2e-6:
            r2 = _drift_from_pilots(frac_resample(y, t0 - margin * r1, r1, cnt), P, float(margin), S)
            rho = r1 * (r2 if r2 is not None and abs(r2 - 1) < 50e-6 else 1.0)
    if abs(rho - 1) > 1e-6:
        return frac_resample(y, t0 - margin * rho, rho, cnt), float(margin), rho
    return y, t0, rho


def _missing_tail(y, P, t0: float, S: int):
    """Wie viele Datensymbole liegen nicht vollständig in der Aufnahme, und wie viele Sekunden fehlen?"""
    end = t0 + 2 * P.N + np.arange(S) * P.Ns + P.cp - P.backoff + P.N
    return int(np.sum(end > len(y) + 0.5)), max(0.0, (t0 + 2 * P.N + S * P.Ns - len(y)) / P.fs)


def _truncated_msg(secs: float) -> str:
    from tropfen.i18n import N_, zahl
    return N_(f"Die Aufnahme endet mitten im Rahmen (es fehlen ≈ {zahl(max(secs, 0.05))} s) – Aufnahme länger laufen lassen "
              "bzw. die Sendung nicht zu früh abbrechen")


def _check_complete(y, P, t0: float, S: int):
    """Für Messungen (Kanaltest): die Aufnahme muss alle Datensymbole enthalten (die Postambel darf fehlen)."""
    n, secs = _missing_tail(y, P, t0, S)
    if n: raise OFDMError(_truncated_msg(secs))


def _frame_demod(y, P, t0: float, hdr: dict, dims: dict, tag: bytes):
    """Demodulator für den Datenteil; Kopf-Symbole sind ab jetzt bekannt (zusätzliche Piloten)."""
    H = dims["H"]
    dm = _Demod(y, P, t0, dims["S"])
    hb = 1.0 - 2.0 * (hdr["cw"] ^ _hdr_scrambler())
    hpos = 0
    for s in range(H):
        dc = np.flatnonzero(~P.pilot_mask(s)); take = min(len(dc), HDR_N - hpos)
        dm.ref[s, dc] = np.concatenate([hb[hpos:hpos + take], 1.0 - 2.0 * _prbs_bits(tag + b"/hfill" + bytes([s]), len(dc) - take)])
        dm.rel[s, dc] = True; hpos += take
    dm.estimate()
    return dm


def _decode_payload(dm, P, hdr: dict, dims: dict, tag: bytes, decoder: str = "sp"):
    """LLR -> Entschachteln -> LDPC -> CRC-32, bis zu 3 Durchgänge mit entscheidungsgestützter Nachschätzung."""
    b, ri, k, ncw, H, S = hdr["b"], hdr["ri"], dims["k"], dims["ncw"], dims["H"], dims["S"]
    code = ldpc_code(LDPC_N, k)
    nbits = ncw * LDPC_N
    perm = _interleaver(tag, nbits)
    scr = _prbs_bits(tag + b"/scr", nbits)
    scr_sign = 1.0 - 2.0 * scr
    pad_bits = _prbs_bits(tag + b"/pad", dims["nq"] * b - nbits)
    tail_n = int(P.data_mask(S, H).sum()) - dims["nq"]
    tail = qam_map(_prbs_bits(tag + b"/tail", tail_n * b), b) if tail_n else np.zeros(0, complex)
    known = np.zeros(ncw * k, dtype=bool); known[dims["Lb"]:] = True       # Auffüllung des letzten Codeworts
    known = known.reshape(ncw, k)
    dmask = P.data_mask(S, H)
    for it in range(3):
        xq, v = dm.equalize(dmask)
        L = np.nan_to_num(qam_llr(xq[:dims["nq"]], v[:dims["nq"]], b).reshape(-1)[:nbits], nan=0.0, posinf=30.0, neginf=-30.0)
        cw_llr = np.empty(nbits); cw_llr[perm] = L * scr_sign
        cw_llr = cw_llr.reshape(ncw, LDPC_N)
        cw_llr[:, :k][known] = 30.0
        hard, ok, post = code.decode(np.clip(cw_llr, -30, 30), method=decoder)
        if ok.all():
            by = np.packbits(hard[:, :k].reshape(-1)[:dims["Lb"]]).tobytes()
            data, crc = by[:-4], by[-4:]
            if zlib.crc32(data).to_bytes(4, "big") != crc:
                raise OFDMError("CRC-32 der Nutzdaten falsch (sehr unwahrscheinlich – Aufnahme stark gestört)")
            return data, it + 1, int(np.sum((cw_llr < 0) != hard.astype(bool)))
        # entscheidungsgestützt nachschätzen: sichere Bits werden zu weiteren „Piloten“
        bits = (post < 0).astype(np.uint8).reshape(-1)[perm] ^ scr
        rel = (np.abs(post) > 6).reshape(-1)[perm]
        q = qam_map(np.concatenate([bits, pad_bits]), b)
        qrel = np.concatenate([rel, np.ones(pad_bits.size, bool)]).reshape(-1, b).all(1)
        dm.ref[dmask] = np.concatenate([q, tail]); dm.rel[dmask] = np.concatenate([qrel, np.ones(tail_n, bool)])
        dm.estimate()
    raise OFDMError(f"LDPC: {int((~ok).sum())} von {len(ok)} Codewörtern nicht korrigierbar – Signal zu schwach/gestört "
                    "für diese Modulation/Coderate (Kanaltest machen, kleinere Stufe wählen, Pegel prüfen)")


def _ofdm_streams(x, fs_in: int):
    """Aufnahme je benötigter Profil-Abtastrate umrechnen und bandbegrenzen."""
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x) if x.size else x
    out = {}
    for pid in OFDM_PROFILE_DEFS:
        P = ofdm_profile(pid)
        if fs_in < 2 * (P.f_hi + 100): continue                 # Aufnahme kann dieses Profil nicht enthalten
        if P.fs not in out:
            out[P.fs] = band_filter(resample_fft(x, fs_in, P.fs), P.fs, 150.0, P.fs / 2 - 150, 80.0)
    return out


def _candidates(streams, maxc: int = 4000, thr: float = 0.35):
    cands = []
    for pid in OFDM_PROFILE_DEFS:
        P = ofdm_profile(pid)
        if P.fs not in streams: continue
        found, nc = _find_preambles(streams[P.fs], P, thr, maxc)
        cands += [(i / P.fs, met, pid, i, nc) for met, i in found]
    cands.sort(key=lambda c: (c[0], -c[1]))                       # zeitlich zuerst; gleiche Stelle: stärkster zuerst
    return cands


def ofdm_rx(x, fs_in: int, decoder: str = "sp") -> dict:
    """Sucht und decodiert den ersten lesbaren OFDM-Rahmen. Wirft OFDMNotFound (kein lesbarer Kopf) oder OFDMError.
       decoder: "sp" (genau) oder "layered" (schneller, mit Genau-Nachlauf)."""
    _need_numpy()
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        frames, errs = _ofdm_rx(x, fs_in, decoder, first_only=True)
    if frames: return frames[0]
    if errs: raise OFDMError(f"OFDM-Rahmen erkannt, aber nicht decodierbar: {errs[-1]}")
    raise OFDMNotFound("Kein OFDM-Rahmen gefunden.")


def ofdm_rx_all(x, fs_in: int, decoder: str = "sp"):
    """ALLE lesbaren Rahmen einer Aufnahme in zeitlicher Reihenfolge (Sitzungen, mehrere Sendungen, Wiederholungen).
       Rückgabe (Rahmenliste, Fehlerliste) – Fehler = Rahmen mit lesbarem Kopf, aber nicht korrigierbaren Daten."""
    _need_numpy()
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        return _ofdm_rx(x, fs_in, decoder, first_only=False)


def _ofdm_rx(x, fs_in: int, decoder: str, first_only: bool):
    resources.stage("ofdm-rx", "OFDM: Rahmen suchen", 0.5)
    streams = _ofdm_streams(x, fs_in)
    cands = _candidates(streams)
    resources.stage("ofdm-dec", "OFDM: decodieren", max(1.0, 0.4 * len(cands)))
    frames, errs, busy = [], [], []
    for ci, (_t, met, pid, i, nc) in enumerate(cands):        # zeitlich der Reihe nach; gestörte Kopie -> nächste
        resources.progress(ci / max(len(cands), 1), f"OFDM: Kandidat {ci + 1} von {len(cands)}")
        if any(a - 0.01 <= _t < e for a, e in busy): continue  # liegt in einem bereits gelesenen Rahmen
        P = ofdm_profile(pid); y = streams[P.fs]
        t0 = _parabolic(nc, i)
        hdr = _read_header(y, P, t0)
        if hdr is None: continue
        if hdr["length"] > OFDM_MAX_PAYLOAD:
            errs.append(OFDMError("Kopf meldet eine unzulässige Länge")); continue
        dims = _frame_dims(pid, hdr["b"], hdr["ri"], hdr["length"])
        tag = f"{pid}|{hdr['b']}|{hdr['ri']}|{dims['ncw']}".encode()
        t_end = _t + (2 * P.N + dims["S"] * P.Ns + P.cp + P.N) / P.fs
        try:
            n_cut, secs = _missing_tail(y, P, t0, dims["S"])
            if n_cut > max(2, dims["D"] // 4):                 # zu viel fehlt: gar nicht erst versuchen
                raise OFDMError(_truncated_msg(secs))
            y2, t2, rho = _sync(y, P, t0, nc, dims["S"])
            dm = _frame_demod(y2, P, t2, hdr, dims, tag)
            try:
                data, passes, corrected = _decode_payload(dm, P, hdr, dims, tag, decoder)  # Fehlendes = Auslöschung
            except OFDMError as e:
                if n_cut: raise OFDMError(f"{e}.\n{_truncated_msg(secs)}") from None
                raise
        except OFDMError as e:
            errs.append(e); continue
        snr = dm.snr_db()
        frames.append(dict(payload=data, ptype=hdr["ptype"], pid=pid, b=hdr["b"], ri=hdr["ri"], tidx=hdr["tidx"],
                           passes=passes, corrected=corrected, snr_db=float(np.median(snr)), snr_carriers=snr,
                           sco_ppm=(rho - 1) * 1e6, metric=met, symbols=dims["S"], t_start=_t, t_end=t_end))
        busy.append((_t, t_end))
        if first_only: break
    return frames, errs


def ofdm_info_text(r: dict) -> str:
    """Empfangsbericht eines OFDM-Rahmens – in der Sprache der Oberfläche (jeder Teil einzeln übersetzt)."""
    from tropfen.i18n import t as _t, zahl
    return (_t(f"OFDM {_t(ofdm_profile_label(r['pid']))}, {OFDM_MOD_NAMES[r['b']]} {OFDM_RATE_NAMES[r['ri']]} "
               f"({zahl(ofdm_net_bps(r['pid'], r['b'], r['ri']) / 1000)} kbit/s), SNR {zahl(r['snr_db'])} dB, "
               f"Takt {int(round(r['sco_ppm'])):+d} ppm, {r['corrected']} Bitfehler korrigiert")
            + (_t(f", {r['passes']} Durchgänge") if r["passes"] > 1 else ""))


def ofdm_scan(x, fs_in: int):
    """Nur Rahmenköpfe finden (ohne Nutzdaten zu decodieren) – für den Live-Empfang: wo beginnt/endet welcher Rahmen?
       Rückgabe [dict(t_start, t_end, pid, hdr)] zeitlich sortiert, überlappende Kandidaten zusammengefasst."""
    _need_numpy()
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        streams = _ofdm_streams(x, fs_in)
        out = []
        for _t, met, pid, i, nc in _candidates(streams):
            if any(o["t_start"] - 0.01 <= _t < o["t_end"] for o in out): continue
            P = ofdm_profile(pid); y = streams[P.fs]
            t0 = _parabolic(nc, i)
            hdr = _read_header(y, P, t0)
            if hdr is None or hdr["length"] > OFDM_MAX_PAYLOAD: continue
            dims = _frame_dims(pid, hdr["b"], hdr["ri"], hdr["length"])
            out.append(dict(t_start=_t, t_end=_t + (2 * P.N + dims["S"] * P.Ns + P.cp + P.N) / P.fs, pid=pid, hdr=hdr))
        return out
