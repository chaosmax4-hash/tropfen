"""Übertragungs-Schicht: BFSK-Audio (zwei Töne) – Erzeugen und automatische Messung beim Lesen."""
import array, cmath, math, sys
from typing import Optional
from tropfen.audio.bits import clean_bits
from tropfen.audio.wavio import read_wav_mono
from tropfen import resources


def effective_bps(sr: int, bps: int) -> float:
    """Tatsächliche Bitrate: jedes Bit bekommt int(sr/bps) Samples (z. B. 44100/1000 -> 44 Samples = 1002,3 bps)."""
    return sr / int(sr / bps)


def check_audio_params(sr: int, bps: int, f0: float, f1: float) -> int:
    """Prüft die Audio-Einstellungen und gibt Samples pro Bit zurück."""
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (sr, bps, f0, f1)):
        raise ValueError("Audio: sr, bps, f0 und f1 müssen endliche Zahlen sein.")
    if not 1000 <= sr <= resources.MAX_SR or bps <= 0: raise ValueError(f"Audio: sr muss zwischen 1000 und {resources.MAX_SR} liegen, bps > 0.")
    if min(f0, f1) <= 0: raise ValueError("Audio: f0 und f1 müssen > 0 sein.")
    if max(f0, f1) >= sr / 2: raise ValueError("Audio: Frequenzen müssen unter sr/2 liegen.")
    if f0 == f1: raise ValueError("Audio: f0 und f1 müssen verschieden sein.")
    bit_samples = int(sr / bps)
    if bit_samples < 4: raise ValueError(f"Audio: bps zu hoch für sr={sr} (mind. 4 Samples pro Bit).")
    return bit_samples


def check_audio_encodable(sr: int, bps: int, f0: float, f1: float) -> int:
    """Strengere Regel fürs ERZEUGEN von Audio: Innerhalb eines Bits (1/bps Sekunden) lassen sich zwei Töne nur
       trennen, wenn sie mindestens bps Hz auseinanderliegen. Sonst entsteht eine WAV, die niemand lesen kann
       (Beispiel: 2400 bps mit 750/2500 Hz -> rund 400 Bitfehler in einer S3-Nachricht)."""
    bit_samples = check_audio_params(sr, bps, f0, f1)
    if abs(f1 - f0) < bps:
        need = int(math.ceil(bps))
        raise ValueError(f"Audio: Bei {bps} bps müssen f0 und f1 mindestens {need} Hz auseinanderliegen "
                         f"(jetzt {abs(f1 - f0):.0f} Hz) – sonst ist die WAV nicht lesbar. Kleinere Bitrate wählen "
                         f"(höchstens {int(abs(f1 - f0))} bps) oder die Töne weiter auseinander legen "
                         f"(z. B. f0 {min(f0, f1):.0f}, f1 {min(f0, f1) + 2 * bps:.0f} – beide unter sr/2 = {sr // 2}).")
    return bit_samples


def binary_to_wav(bits: str, sr: int, bps: int, f0: float, f1: float) -> bytes:
    bit_samples = check_audio_encodable(sr, bps, f0, f1)
    bits = clean_bits(bits)
    if not bits: raise ValueError("Audio: keine Bits.")
    pre = int(sr*0.1); post = int(sr*0.1)
    pcm = array.array("h", bytes(2 * pre))
    phase = 0.0; twopi = 2.0*math.pi; sin = math.sin
    for ch in bits:
        step = twopi*(f1 if ch == '1' else f0)/sr
        pcm.extend(int(sin(phase + step*(k+1))*16383.5) for k in range(bit_samples))
        phase = (phase + step*bit_samples) % twopi                # Phase läuft stetig weiter (kein Knacken)
    pcm.extend([0]*post)
    if sys.byteorder == "big": pcm.byteswap()
    pcm = pcm.tobytes()
    def u32(x): return x.to_bytes(4, 'little')
    def u16(x): return x.to_bytes(2, 'little')
    byte_rate = sr*2; block_align = 2
    riff = b"RIFF"+u32(36+len(pcm))+b"WAVE"
    fmt  = b"fmt "+u32(16)+u16(1)+u16(1)+u32(sr)+u32(byte_rate)+u16(block_align)+u16(16)
    data = b"data"+u32(len(pcm))+pcm
    return riff+fmt+data

def _goertzel_power(win, freq: float, sr: int) -> float:
    N = len(win)
    if N <= 1: return 0.0
    coeff = 2*math.cos(2*math.pi*freq/sr)      # exakte Frequenz (kein Runden auf ganze Bins)
    s1 = s2 = 0.0
    for v in win:
        s0 = v + coeff*s1 - s2; s2 = s1; s1 = s0
    return (s1*s1 + s2*s2 - coeff*s1*s2) / N

def wav_to_binary_settings(path, bps: int, f0: float, f1: float) -> str:
    """Liest genau mit den eingestellten Werten (Rahmung wie binary_to_wav: 0,1 s Stille vorn/hinten)."""
    x, sr = read_wav_mono(path)
    bit_samples = check_audio_params(sr, bps, f0, f1)
    pre = int(sr*0.1); post = int(sr*0.1)
    body = len(x) - pre - post
    if body < bit_samples * 8: raise ValueError("WAV zu kurz für diese Einstellungen.")
    return "".join('1' if _goertzel_power(x[pre + i*bit_samples: pre + (i+1)*bit_samples], f1, sr)
                   > _goertzel_power(x[pre + i*bit_samples: pre + (i+1)*bit_samples], f0, sr) else '0'
                   for i in range(body // bit_samples))


# ---------- WAV automatisch anpassen ----------
def _fft(a: list) -> list:
    n = len(a); j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit; bit >>= 1
        j ^= bit
        if i < j: a[i], a[j] = a[j], a[i]
    length = 2
    while length <= n:
        half = length >> 1
        tw = [cmath.exp(-2j*math.pi*k/length) for k in range(half)]
        for i in range(0, n, length):
            for k in range(half):
                u = a[i+k]; v = a[i+k+half]*tw[k]
                a[i+k] = u+v; a[i+k+half] = u-v
        length <<= 1
    return a

def _active_range(x, sr):
    n = len(x); B = max(4, int(sr*0.002)); nb = n // B
    if nb < 8: raise ValueError("WAV zu kurz.")
    bm = [max(map(abs, x[i*B:(i+1)*B])) for i in range(nb)]
    srt = sorted(bm)
    peak = srt[int(0.99*(nb-1))]; floor = srt[int(0.05*(nb-1))]
    if peak <= 1e-4: raise ValueError("WAV ist (fast) still.")
    thr = floor + 0.25*(peak - floor)
    idx = [i for i, v in enumerate(bm) if v >= thr]
    a = idx[0]*B; b = (idx[-1]+1)*B
    fine = 0.4*thr
    while a < b and abs(x[a]) < fine: a += 1
    while b > a and abs(x[b-1]) < fine: b -= 1
    if b - a < 64: raise ValueError("Kein Signal gefunden.")
    return a, b

def _estimate_tones(x, a, b, sr):
    L = b - a
    if L < 512: return None
    N = 1 << (min(L, 32768).bit_length() - 1)
    s0 = a + (L - N)//2
    seg = x[s0:s0+N]
    mean = sum(seg)/N
    z = [complex((v-mean)*(0.5-0.5*math.cos(2*math.pi*i/(N-1))), 0.0) for i, v in enumerate(seg)]
    F = _fft(z)
    half = N // 2
    P = [F[k].real**2 + F[k].imag**2 for k in range(half)]
    for k in range(min(3, half)): P[k] = 0.0
    pmax = max(P)
    if pmax <= 0: return None
    med = sorted(P)[half//2]
    thr = max(0.01*pmax, 4*med)
    w = [p if p >= thr else 0.0 for p in P]
    tot = sum(w)
    k1 = max(range(half), key=lambda k: w[k])
    k2 = max(range(half), key=lambda k: w[k]*abs(k-k1))      # starker UND weit weg -> zweiter Ton
    c1, c2 = float(min(k1, k2)), float(max(k1, k2))
    if c1 == c2: return None
    s1 = s2 = 0.0
    for _ in range(40):
        mid = (c1+c2)/2
        s1 = m1 = s2 = m2 = 0.0
        for k, p in enumerate(w):
            if p:
                if k < mid: s1 += p; m1 += p*k
                else: s2 += p; m2 += p*k
        if s1 == 0 or s2 == 0: return None
        n1, n2 = m1/s1, m2/s2
        done = abs(n1-c1) < 1e-3 and abs(n2-c2) < 1e-3
        c1, c2 = n1, n2
        if done: break
    df = sr / N
    if (c2-c1) < 6 or min(s1, s2) < 0.03*tot: return None
    return c1*df, c2*df

class _Bank:
    """Präfixsummen von x[n]*exp(-j*2*pi*f*n/sr) über [lo,hi) -> Fensterenergie bei Frequenz f in O(1)."""
    def __init__(self, x, lo, hi, freq, sr):
        self.lo, self.hi = lo, hi
        w = 2.0*math.pi*freq/sr
        step = cmath.exp(-1j*w)
        re = array.array("d", [0.0]); im = array.array("d", [0.0])
        rapp, iapp = re.append, im.append
        c = 0j
        CH = 1 << 16
        for s in range(lo, hi, CH):
            e = min(hi, s+CH)
            z = cmath.exp(-1j*w*s)
            for v in x[s:e]:
                c += v*z; z *= step
                rapp(c.real); iapp(c.imag)
        self.re, self.im = re, im
    def energy(self, s, e):
        i0 = s - self.lo; i1 = e - self.lo
        dr = self.re[i1] - self.re[i0]; di = self.im[i1] - self.im[i0]
        return dr*dr + di*di

def _transitions(bl, bh, a, b, W, stride):
    half = W // 2; lo = bl.lo
    rl, il, rh, ih = bl.re, bl.im, bh.re, bh.im
    cs = []; ds = []
    for c in range(a+half, b-half+1, stride):
        i0 = c-half-lo; i1 = c+half-lo
        x1 = rl[i1]-rl[i0]; y1 = il[i1]-il[i0]; x2 = rh[i1]-rh[i0]; y2 = ih[i1]-ih[i0]
        el = x1*x1 + y1*y1; eh = x2*x2 + y2*y2
        cs.append(c); ds.append((eh-el)/(eh+el+1e-18))
    if len(ds) < 8: return [], []
    ad = sorted(abs(v) for v in ds)
    h = 0.35*ad[len(ad)//2]
    if h < 0.02: return [], []
    tr = []; dr = []; state = 0; last_zero = None
    pc, pd = cs[0], ds[0]
    for c, d in zip(cs[1:], ds[1:]):
        if (pd < 0) != (d < 0) and pd != d:
            last_zero = pc + (c-pc)*pd/(pd-d)
        if d > h and state != 1:
            if state == -1: tr.append(last_zero if last_zero is not None else c); dr.append(1)
            state = 1
        elif d < -h and state != -1:
            if state == 1: tr.append(last_zero if last_zero is not None else c); dr.append(-1)
            state = -1
        pc, pd = c, d
    return tr, dr

def _fit_clock(tr, dr):
    """Bit-Takt T und Raster g0 aus den Wechselzeiten. Startet an der kohärentesten Stelle (nicht am Anfang, dort
       kann Rauschen liegen) und erweitert nach beiden Seiten; Wechsel pro Rasterplatz: der mit dem kleinsten Fehler."""
    n = len(tr)
    if n < 8: return None
    dif = sorted(tr[i+1]-tr[i] for i in range(n-1))
    low = dif[:max(3, int(len(dif)*0.4))]
    T0 = low[len(low)//2]
    if T0 < 3: return None
    M = min(n, 48); twopi = 2*math.pi
    def coh(seg, Ta, Tb, step):
        best = (-1.0, Ta); T = Ta
        while T <= Tb:
            sc = ss = 0.0
            for t in seg:
                ang = twopi*t/T; sc += math.cos(ang); ss += math.sin(ang)
            r = math.hypot(sc, ss)/len(seg)
            if r > best[0]: best = (r, T)
            T += step
        return best
    best = (-1.0, T0, 0)
    for s0 in range(0, n-M+1, max(1, M//2)):
        seg = tr[s0:s0+M]
        span = (seg[-1]-seg[0]) / T0
        r, T = coh(seg, 0.85*T0, 1.15*T0, T0/(4.0*max(span, 8.0)))
        if r > best[0]: best = (r, T, s0)
    _, T, s0 = best
    ref = tr[s0]; lo_i, hi_i = s0, min(n, s0+M)
    t0 = ref; grow = M; final = False; ks = ts = ds_ = None
    while True:
        lo_i = max(0, lo_i - grow); hi_i = min(n, hi_i + grow)
        cand = {}
        for j in range(lo_i, hi_i):
            k = round((tr[j]-t0)/T); r_ = abs(tr[j]-(t0+k*T))
            if r_ > 0.3*T: continue
            if k not in cand or r_ < cand[k][0]: cand[k] = (r_, tr[j], dr[j])
        if len(cand) < 6: return None
        ks = sorted(cand); ts = [cand[k][1] for k in ks]; ds_ = [cand[k][2] for k in ks]
        mk = sum(ks)/len(ks); mt = sum(ts)/len(ts)
        var = sum((k-mk)**2 for k in ks)
        if var == 0: return None
        T = sum((k-mk)*(t-mt) for k, t in zip(ks, ts))/var
        t0 = mt - T*mk
        grow *= 2
        if lo_i == 0 and hi_i == n:
            if final: break
            final = True
    res = [t - (t0 + k*T) for k, t in zip(ks, ts)]
    rms = math.sqrt(sum(r*r for r in res)/len(res))
    up = [r for r, d in zip(res, ds_) if d > 0]; dn = [r for r, d in zip(res, ds_) if d < 0]
    g0 = t0 + ((sum(up)/len(up) + sum(dn)/len(dn))/2 if up and dn else 0.0)
    return {"T": T, "g0": g0, "rms": rms/T, "used": len(ks), "total": n}

def _demod_bits(bl, bh, g0, T, i0, i1):
    bits = []; conf = []
    lo, hi = bl.lo, bl.hi; margin = 0.06*T
    for i in range(i0, i1):
        s = int(round(g0 + i*T + margin)); e = int(round(g0 + (i+1)*T - margin))
        if e - s < 3 or s < lo or e > hi:
            bits.append('0'); conf.append(0.0); continue
        el = bl.energy(s, e); eh = bh.energy(s, e)
        d = (eh-el)/(eh+el+1e-18)
        bits.append('1' if d > 0 else '0'); conf.append(abs(d))
    return bits, conf

def _energy_region(bl, bh, Wact):
    """Signal-Bereich über die Energie BEIDER Töne (rauschfest; die reine Amplitude täuscht bei Rauschen)."""
    lo, hi = bl.lo, bl.hi; half = Wact // 2; st = max(1, Wact // 4)
    cs = list(range(lo+half, hi-half, st))
    if len(cs) < 8: return None
    q = [bl.energy(c-half, c+half) + bh.energy(c-half, c+half) for c in cs]
    ref = sorted(q)[int(0.9*(len(q)-1))]
    if ref <= 0: return None
    thr = 0.15*ref
    idx = [i for i, v in enumerate(q) if v >= thr]
    if not idx: return None
    return cs[idx[0]] - half, cs[idx[-1]] + half

def wav_auto_candidates(path, hint_f0: Optional[float] = None, hint_f1: Optional[float] = None):
    """Misst Abtastrate, Töne, Bitrate, Takt/Versatz/Tempo direkt aus der Datei.
       Gibt (Kandidaten, Bericht) zurück; Kandidat = (Label, Bits, Konfidenzliste)."""
    x, sr = read_wav_mono(path)
    if len(x) < 1024: raise ValueError("WAV zu kurz.")
    mean = sum(x)/len(x)
    x = array.array("d", (v-mean for v in x))
    a, b = _active_range(x, sr)
    tones = _estimate_tones(x, a, b, sr)
    if tones is None: raise ValueError("Keine zwei getrennten Töne gefunden.")
    flo, fhi = tones
    pad = int(0.1*sr)
    lo = max(0, a-pad); hi = min(len(x), b+pad)
    bl = _Bank(x, lo, hi, flo, sr); bh = _Bank(x, lo, hi, fhi, sr)
    Wact = max(8, int(0.003*sr))
    reg = _energy_region(bl, bh, Wact)
    if reg is None: raise ValueError("Kein Signal gefunden.")
    a2, b2 = reg
    ta, tb = a2 + Wact, b2 - Wact                       # innen, ohne Randeffekte
    if tb - ta < 200: ta, tb = a2, b2
    W0 = max(6, int(round(0.75*sr/(fhi-flo))))
    fit = None; W = W0
    for mult in (1.0, 1.5, 2.2, 3.2):                    # bei starkem Rauschen auch breitere Fenster probieren; beste Anpassung gewinnt
        Wm = max(6, int(W0*mult))
        tr, dr = _transitions(bl, bh, ta, tb, Wm, max(1, Wm//4))
        f2 = _fit_clock(tr, dr)
        if f2 is not None and f2["rms"] <= 0.2 and (fit is None or f2["rms"] < fit["rms"]):
            fit = f2; W = Wm
        if fit is not None and fit["rms"] <= 0.06: break
    if fit is not None:
        for _ in range(3):                                # Fenster verbreitern, sobald T bekannt ist (weniger Rauschen)
            Wn = max(W0, int(0.85*fit["T"]))
            if Wn <= W * 1.05: break
            W = Wn
            tr, dr = _transitions(bl, bh, ta, tb, W, max(1, W//4))
            f2 = _fit_clock(tr, dr)
            if f2 is None or f2["rms"] > fit["rms"]*1.2 + 0.01: break
            fit = f2
    if fit is None: raise ValueError("Bit-Takt nicht erkennbar (zu wenige/zu unklare Wechsel).")
    T, g0 = fit["T"], fit["g0"]
    if fit["rms"] > 0.2: raise ValueError("Bit-Takt unsicher (Signal zu verrauscht/unregelmäßig).")
    # erstes/letztes Bit über die Bit-Energie bestimmen
    mc = round((a2 - g0)/T); nc = round((b2 - (g0 + mc*T))/T)
    if nc < 16: raise ValueError("Zu wenige Bits erkannt.")
    margin = 0.06*T
    def ebit(i):
        s_ = int(round(g0 + i*T + margin)); e_ = int(round(g0 + (i+1)*T - margin))
        if e_ - s_ < 3 or s_ < lo or e_ > hi: return 0.0
        return bl.energy(s_, e_) + bh.energy(s_, e_)
    es = {i: ebit(i) for i in range(mc-8, mc+nc+9)}
    mid = sorted(es[i] for i in range(mc+2, mc+nc-2))
    ref = mid[len(mid)//2] if mid else 0.0
    if ref <= 0: raise ValueError("Kein Signal gefunden.")
    inside = [i for i in range(mc-8, mc+nc+8) if es[i] >= 0.15*ref and es[i+1] >= 0.15*ref]
    if not inside: raise ValueError("Kein Signal gefunden.")
    m0 = inside[0]
    last = [i for i in range(mc-8, mc+nc+9) if es[i] >= 0.15*ref and es.get(i-1, 0) >= 0.15*ref][-1]
    nb = last - m0 + 1
    if nb < 16: raise ValueError("Zu wenige Bits erkannt.")
    bits, conf = _demod_bits(bl, bh, g0, T, m0-2, m0+nb+2)
    if hint_f0 is not None and hint_f1 is not None and hint_f0 > hint_f1:
        bits = ['1' if c == '0' else '0' for c in bits]          # f0 ist der höhere Ton
    S = "".join(bits)
    n0 = 2
    cands = [
        ("Auto", S[n0:n0+nb], conf[n0:n0+nb]),
        ("Auto +2 vorn", S[:n0+nb], conf[:n0+nb]),
        ("Auto +2 vorn,+1 hinten", S[:n0+nb+1], conf[:n0+nb+1]),
        ("Auto +2 vorn,+2 hinten", S[:n0+nb+2], conf[:n0+nb+2]),
    ]
    q = sum(conf[n0:n0+nb])/nb
    if q < 0.45: raise ValueError(f"Signalqualität zu niedrig ({q:.2f})")
    rep = {"sr": sr, "bps": sr/T, "f_lo": flo, "f_hi": fhi, "bits": nb, "quality": q,
           "clock": fit["rms"], "edges": f'{fit["used"]}/{fit["total"]}'}
    B = max(1, int(round(T)))                       # bps-Feld so setzen, dass int(sr/bps) dieselben Samples/Bit ergibt
    bf = int(round(sr/T))
    if abs(T - B) <= 0.01*B and sr // B >= 1 and int(sr / (sr // B)) == B: bf = int(sr // B)
    rep["bps_field"] = bf
    return cands, rep

def wav_report_text(rep: dict) -> str:
    return (f'Auto: sr={rep["sr"]}, {rep["bps"]:.1f} bps, Töne {rep["f_lo"]:.0f}/{rep["f_hi"]:.0f} Hz, '
            f'{rep["bits"]} Bits, Qualität {rep["quality"]:.2f}')

def wav_load(path, auto: bool, bps: int, f0: float, f1: float):
    """Gibt (Kandidaten, Info, Bericht|None) zurück. Kandidat = (Label, Bits, Konfidenz|None).
       auto=True: gemessene Werte + zusätzlich die Einstellungen als Kandidat; auto=False: nur Einstellungen."""
    path = read_wav_mono(path)                                    # nur einmal lesen und umrechnen
    if not auto:
        return [("Einstellungen", wav_to_binary_settings(path, bps, f0, f1), None)], "Einstellungen (ohne Auto)", None
    try:
        cands, rep = wav_auto_candidates(path, f0, f1)
    except (ValueError, ArithmeticError, IndexError) as e_auto:     # Analyse scheitert an diesem Signal
        bits = wav_to_binary_settings(path, bps, f0, f1)
        return [("Einstellungen", bits, None)], f"Auto nicht möglich ({e_auto}) – Einstellungen benutzt", None
    info = wav_report_text(rep)
    try:
        cands.append(("Einstellungen", wav_to_binary_settings(path, bps, f0, f1), None))
    except ValueError as e_set:
        info += f" (Einstellungs-Kandidat entfällt: {e_set})"
    return cands, info, rep
