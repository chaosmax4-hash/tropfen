"""Schleifentest für die Live-Einrichtung (Punkt 43) – gleich in App und Discord-Plugin (discord/src/looptest.js).

Tropfen spielt ein festes Prüfsignal auf dem Ausgang („Senden an“, z. B. CABLE Input) und nimmt gleichzeitig den
Eingang („Hören von“, z. B. CABLE Output) auf. Die Auswertung sagt, ob der Weg funktioniert und was zu tun ist.

Prüfsignal (fs beliebig): 0,30 s Stille, dann 4 Töne je 0,40 s (700, 1100, 1700, 2600 Hz, −12 dBFS, 10 ms Rampen),
0,30 s Stille. Auswertung: Einsatz über Energie, je Ton Goertzel-Leistung gegen die Leistung bei den anderen drei
Frequenzen (SNR), Pegel (dBFS Spitze/RMS), Verzögerung, Frequenzgang (Ton-Pegel untereinander)."""
import math

TONES = (700.0, 1100.0, 1700.0, 2600.0)
PRE, SEG, POST, RAMP, AMP = 0.30, 0.40, 0.30, 0.010, 10 ** (-12 / 20)


def signal(fs: int) -> list:
    n_pre, n_seg, n_post, n_r = int(PRE * fs), int(SEG * fs), int(POST * fs), max(1, int(RAMP * fs))
    out = [0.0] * n_pre
    for f in TONES:
        w = 2 * math.pi * f / fs
        for i in range(n_seg):
            g = min(1.0, i / n_r, (n_seg - 1 - i) / n_r)
            out.append(AMP * g * math.sin(w * i))
    out += [0.0] * n_post
    return out


def duration(fs: int) -> float:
    return len(signal(fs)) / fs


def _goertzel(x, start, n, f, fs):
    w = 2 * math.pi * f / fs; c = 2 * math.cos(w); s1 = s2 = 0.0
    for i in range(start, start + n):
        s0 = x[i] + c * s1 - s2; s2, s1 = s1, s0
    p = s1 * s1 + s2 * s2 - c * s1 * s2
    return max(p, 1e-30) / (n * n)


def _db(p): return 10 * math.log10(max(p, 1e-30))


def analyze(rec, fs: int) -> dict:
    """rec: Folge von Samples (float, −1…1). Rückgabe: {ok, stufe: 'gut'|'mittel'|'schlecht'|'nichts', pegel_db, spitze_db,
       snr_db, verzoegerung_ms, gang_db, tipps: [..]}"""
    x = [float(v) for v in rec]
    n = len(x)
    res = {"ok": False, "stufe": "nichts", "pegel_db": -120.0, "spitze_db": -120.0, "snr_db": 0.0, "verzoegerung_ms": None,
           "gang_db": 0.0, "tipps": []}
    if n < int(0.5 * fs):
        res["tipps"].append("Aufnahme zu kurz."); return res
    peak = max(abs(v) for v in x) or 1e-9
    res["spitze_db"] = round(20 * math.log10(peak), 1)
    # Einsatz: erstes 10-ms-Fenster, in dem der erste Ton (700 Hz) klar über dem Grund liegt (schmalbandig -> robust)
    win = max(1, int(0.010 * fs)); en = []
    for i in range(0, n - win, win):
        en.append(_goertzel(x, i, win, TONES[0], fs))
    if not en:
        res["tipps"].append("Aufnahme zu kurz."); return res
    floor = sorted(en)[len(en) // 2]
    thr = max(10 ** (-75 / 10), floor * 10 ** 1.2)
    onset = next((k for k, e in enumerate(en) if e > thr and k + 2 < len(en) and en[k + 1] > thr and en[k + 2] > thr), None)
    seg = int(SEG * fs)
    if onset is None or peak < 10 ** (-60 / 20):
        res["tipps"] += ["Nichts empfangen: „Hören von“ ist nicht das Gegenstück zu „Senden an“ (bei VB-CABLE: Senden an „CABLE Input“, Hören von „CABLE Output“) oder das Kabel ist nicht installiert.",
                         "Windows: Einstellungen → Datenschutz → Mikrofon: Zugriff für Apps erlauben."]
        return res
    start = onset * win
    res["verzoegerung_ms"] = round(max(0.0, start / fs - PRE) * 1000)
    if start + 4 * seg > n:
        res["tipps"].append("Aufnahme endet zu früh (Verzögerung zu groß?)."); return res
    snrs, levels = [], []
    m = int(seg * 0.6); off = int(seg * 0.2)
    for k, f in enumerate(TONES):
        s0 = start + k * seg + off
        p = _goertzel(x, s0, m, f, fs)
        other = sum(_goertzel(x, s0, m, g, fs) for g in TONES if g != f) / 3
        tot = sum(v * v for v in x[s0:s0 + m]) / m
        noise = max(other, tot - 2 * p, 1e-12)
        snrs.append(max(-30.0, _db(2 * p / noise))); levels.append(_db(2 * p))
    rms = sum(v * v for v in x[start:start + 4 * seg]) / (4 * seg)
    res["pegel_db"] = round(_db(rms), 1)
    res["snr_db"] = round(min(snrs), 1)
    res["gang_db"] = round(max(levels) - min(levels), 1)
    if res["spitze_db"] > -0.5: res["tipps"].append("Übersteuert: Pegel am Ausgang oder Eingang verringern.")
    if res["pegel_db"] < -45: res["tipps"].append("Sehr leise: Lautstärke von „Senden an“ und Aufnahmepegel von „Hören von“ (Windows-Sound) erhöhen.")
    if res["gang_db"] > 12: res["tipps"].append("Töne sehr ungleich laut: Klangverbesserungen/Equalizer am Gerät ausschalten (Windows-Sound → Eigenschaften → Erweitert).")
    if res["snr_db"] < 15: res["tipps"].append("Viel Störung: Rauschunterdrückung/Echo-Unterdrückung aus, keine anderen Programme auf diesem Kabel.")
    snr = res["snr_db"]
    res["stufe"] = "gut" if snr >= 30 and -40 <= res["pegel_db"] and res["spitze_db"] <= -0.5 else "mittel" if snr >= 15 else "schlecht"
    res["ok"] = res["stufe"] in ("gut", "mittel")
    return res


LABELS = {"gut": "Gut", "mittel": "Mittel", "schlecht": "Schlecht"}


def summary(r: dict) -> str:
    """Kurzfassung (übersetzt, falls eine andere Sprache gewählt ist)."""
    from tropfen.i18n import t
    if r["stufe"] == "nichts": return t("✗ Schleifentest: nichts empfangen.")
    icon = {"gut": "✓", "mittel": "◐", "schlecht": "✗"}[r["stufe"]]
    return t(f"{icon} Schleifentest: {t(LABELS[r['stufe']])} – Pegel {r['pegel_db']:.0f} dBFS, Störabstand {r['snr_db']:.0f} dB, "
             f"Verzögerung {r['verzoegerung_ms']} ms.")


def run_sounddevice(out_dev, in_dev, fs: int = 48000):
    """Echt: abspielen + aufnehmen (sounddevice). Rückgabe: analyze()-Ergebnis."""
    import numpy as np, sounddevice as sd
    sig = np.asarray(signal(fs), dtype=np.float32)
    tail = int(0.8 * fs)
    rec = sd.playrec(np.concatenate([sig, np.zeros(tail, np.float32)]).reshape(-1, 1), samplerate=fs, channels=1,
                     device=(in_dev, out_dev), dtype="float32", blocking=True)
    return analyze(rec[:, 0].tolist(), fs)
