"""Übertragungs-Schicht: Kanaltest, Transinformation (MIESM) und Empfehlung."""
import hashlib, json, math, warnings, zlib
from functools import lru_cache
from typing import List, Optional
from tropfen import resources
from tropfen.deps import _need_numpy, np
from tropfen.audio.ofdm import (LDPC_N, OFDM_MODS, OFDM_MOD_NAMES, OFDM_PEAK, OFDM_PROFILE_DEFS, OFDM_RATES,
    OFDM_RATE_NAMES, PTYPE_CTRL, PTYPE_TEST, _candidates, _check_complete, _check_fs_out, _decode_payload, _frame_body,
    _frame_demod, _frame_symbols, _lead_tone, _ofdm_streams, _parabolic, _qam_axis, _read_header, _sync,
    ofdm_net_bps, ofdm_profile, ofdm_profile_label, resample_fft)
from tropfen.errors import OFDMError
from tropfen.i18n import t as _t
from tropfen.textutil import _de, fmt_level


# ---------- Kanaltest ----------
TEST_LEVELS_DB = (0, -6, -12)
TEST_PLAN = [(pid, lvl) for pid in (0, 1, 2) for lvl in TEST_LEVELS_DB] + [(0, 0)]
# Index = tidx im Kopf. Der letzte Rahmen wiederholt P0 bei 0 dB rund 14 s nach dem ersten: der Vergleich zeigt
# langsame Schwankungen (Fading, Drift), die ein einzelner Rahmen nicht sehen kann.
TEST_NCW = {0: 2, 1: 2, 2: 4}
TEST_CLIP = 3.6                                                              # wie 256-/1024-QAM (vorsichtig)
FLUCT_CAP_DB = 33.0          # Schwankungen oberhalb davon sind für jede Einstellung belanglos (Spitzenbegrenzung u. ä.)


def _test_payload(pid: int) -> bytes:
    return hashlib.shake_256(f"Tropfen/OFDM/Kanaltest/v1|{pid}".encode()).digest(TEST_NCW[pid] * (LDPC_N // 2 // 8) - 4)


def ofdm_test_tx(fs_out: int = 48000, lead_s: float = 0.5, report: Optional[dict] = None, tids=None,
                 level_db: float = 0.0):
    """Kanaltest: Vorlauf-Ton, dann je Profil P0/P1/P2 ein QPSK-Rahmen mit bekanntem Inhalt bei 0/−6/−12 dB (+ P0 bei
       0 dB am Ende). report: davor ein Berichtsrahmen (Ergebnis des Gegentests = „Antwort“). tids: nur diese
       Testrahmen (Auto-Rate-Probe). level_db: Gesamtpegel."""
    _need_numpy()
    segs = []
    if report is not None:
        segs.append(ctrl_signal(report, fs_out))
    for i, (pid, lvl) in enumerate(TEST_PLAN):
        if tids is not None and i not in tids: continue
        P = ofdm_profile(pid)
        _check_fs_out(P, fs_out)
        X, _d, _tag = _frame_symbols(P, _test_payload(pid), PTYPE_TEST, 2, 0, tidx=i)
        y = resample_fft(_frame_body(P, X, TEST_CLIP), P.fs, fs_out)
        segs.append(y * (OFDM_PEAK * 10 ** (lvl / 20) / np.max(np.abs(y))))
    P0 = ofdm_profile(0)
    lead = _lead_tone(fs_out, (P0.k_lo + P0.k_hi) // 2 * P0.df, math.sqrt(np.mean(segs[-1] ** 2)), lead_s)
    sil = np.zeros(int(0.05 * fs_out))
    return np.concatenate([sil, lead] + segs + [np.zeros(int(0.03 * fs_out)), sil]) * 10 ** (level_db / 20)


# ---------- Steuer- und Berichtsrahmen (Kanaltest-Antwort, Auto-Rate) ----------
CTRL_MAGIC = b"TC\x01"
CTRL_TYPES = ("bericht", "ruf", "daten", "nachschub", "ok")


def make_ctrl(obj: dict) -> bytes:
    if obj.get("typ") not in CTRL_TYPES: raise ValueError("Steuerrahmen: unbekannter Typ")
    raw = CTRL_MAGIC + zlib.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)
    if len(raw) > resources.MAX_CTRL_BYTES: raise ValueError("Steuerrahmen zu groß")
    return raw


def parse_ctrl(payload: bytes) -> dict:
    """Streng: nur gültige Steuerrahmen (sonst ValueError)."""
    if len(payload) > resources.MAX_CTRL_BYTES or payload[:3] != CTRL_MAGIC: raise ValueError("kein Steuerrahmen")
    z = zlib.decompressobj()
    try:
        raw = z.decompress(payload[3:], 64 << 10)
        if z.unconsumed_tail or not z.eof: raise ValueError("Steuerrahmen: entpackt zu groß/unvollständig")
        obj = json.loads(raw.decode("utf-8"))
    except (zlib.error, UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("Steuerrahmen unlesbar") from None
    if not isinstance(obj, dict) or obj.get("typ") not in CTRL_TYPES: raise ValueError("Steuerrahmen: unbekannter Typ")
    return obj


def ctrl_signal(obj: dict, fs_out: int, lead_s: float = 0.0, level_db: float = 0.0):
    """Steuerrahmen als Audio: QPSK 1/2 im 3-kHz-Band (P0) – sehr robust (ab ≈ 2 dB SNR)."""
    from tropfen.audio.ofdm import ofdm_tx
    return ofdm_tx(make_ctrl(obj), PTYPE_CTRL, 0, 2, 0, fs_out=fs_out, lead_s=lead_s, level_db=level_db)


def report_from(meas: dict, rec: dict) -> dict:
    """Bericht für die Gegenstelle: was SIE senden soll (ihre Senderichtung zu uns)."""
    b = rec["best"]
    return {"typ": "bericht", "v": 1, "margin": rec["margin"], "fluct": round(rec.get("fluct", 0.0), 2),
            "empf": None if b is None else {"pid": b["pid"], "b": b["b"], "ri": b["ri"], "level_db": b["level_db"],
                                            "kbps": round(b["kbps"], 2), "reserve": round(b["reserve"], 2),
                                            "spitze": b.get("spitze", "leistung")},
            "zeilen": [[r["pid"], r["level_db"], round(r["snr_db"], 1), r["b"], r["ri"], round(r["kbps"], 2)]
                       for r in rec["rows"]]}


def report_rec(rep: dict):
    """Empfehlung aus einem Bericht prüfen -> dict(pid, b, ri, level_db, kbps, reserve) oder None."""
    e = rep.get("empf")
    if not isinstance(e, dict): return None
    try:
        out = dict(pid=int(e["pid"]), b=int(e["b"]), ri=int(e["ri"]), level_db=float(e["level_db"]),
                   kbps=float(e.get("kbps", 0)), reserve=float(e.get("reserve", 0)),
                   spitze=e.get("spitze") if e.get("spitze") in ("leistung", "sauber") else "leistung")
    except (KeyError, TypeError, ValueError):
        return None
    if out["pid"] not in OFDM_PROFILE_DEFS or out["b"] not in OFDM_MODS or not 0 <= out["ri"] < len(OFDM_RATES) \
            or not -40 <= out["level_db"] <= 0:
        return None
    return out


def report_text(rep: dict, ihre: bool = False) -> str:
    """Bericht der Gegenstelle als Satz (in der Sprache der Oberfläche). ihre=True: der Bericht, den WIR für die
       Senderichtung der Gegenstelle erstellt haben (Antwort-WAV)."""
    r = report_rec(rep)
    if r is None:
        if ihre: return _t("Auf der Senderichtung der Gegenstelle ist keine OFDM-Einstellung sicher möglich.")
        return _t("Die Gegenstelle meldet: auf deiner Senderichtung ist keine OFDM-Einstellung sicher möglich.")
    p, m, lvl = _t(ofdm_profile_label(r["pid"])), f"{OFDM_MOD_NAMES[r['b']]} {OFDM_RATE_NAMES[r['ri']]}", fmt_level(r["level_db"])
    kb, res = _de(r["kbps"]), _de(r["reserve"])
    if ihre:
        s = _t(f"Empfehlung für die Senderichtung der Gegenstelle: {p} · {m} · Pegel {lvl} → {kb} kbit/s netto (Reserve {res} dB)")
    else:
        s = _t(f"Die Gegenstelle empfiehlt für DEINE Senderichtung: {p} · {m} · Pegel {lvl} → {kb} kbit/s netto (Reserve {res} dB)")
    return s + (" · " + _t("Spitzenbegrenzung „sauber“") if r["spitze"] == "sauber" else "")


def _measure_test_frame(y, P, t0: float, nc, hdr: dict) -> dict:
    """Misst einen Testrahmen: Inhalt ist bekannt, also wird jeder Träger zum Piloten. Die Rauschmessung benutzt
       aber – wie der echte Empfänger im ersten Durchgang – nur Piloten+Kopf für die Kanalschätzung: so enthält
       das Ergebnis auch den Schätzfehler (wichtig bei schwankendem Kanal)."""
    payload = _test_payload(P.pid)
    X, dims, tag = _frame_symbols(P, payload, PTYPE_TEST, 2, 0, tidx=hdr["tidx"])
    _check_complete(y, P, t0, dims["S"])
    y2, t2, rho = _sync(y, P, t0, nc, dims["S"])
    dm = _frame_demod(y2, P, t2, hdr, dims, tag)
    H, S = dims["H"], dims["S"]
    dmask = P.data_mask(S, H)
    G = dm.H[None, :] * dm.C
    err = np.abs(dm.Y - G * X) ** 2                                           # echter Fehler mit bekanntem Inhalt
    e = np.where(dmask, err, np.nan)[H:]
    sig2 = np.nanmean(e, axis=0)
    sig2 = np.convolve(np.pad(sig2, 3, mode="edge"), np.ones(7) / 7, mode="valid")
    sig2 = np.maximum(sig2, 1e-12 * np.mean(np.abs(dm.H) ** 2))
    eta = np.nanmean(e / sig2[None, :], axis=1)
    eta = eta / np.mean(eta)
    snr = np.abs(G[H:]) ** 2 / (sig2[None, :] * eta[:, None])                 # (Symbole, Träger), linear
    if not np.all(np.isfinite(snr)): raise OFDMError("Messung unbrauchbar")
    # langsamer Verlauf der SNR je Symbol: quadratischer Trend über den Rahmen. Zählt nur, soweit er deutlich über dem
    # liegt, was zufällige Schwankungen von Symbol zu Symbol (Knackser, Begrenzer-Verzerrung) vortäuschen könnten.
    ps = np.minimum(10 * np.log10(np.mean(snr, axis=1)), FLUCT_CAP_DB)        # SNR je Symbol (oberhalb belanglos)
    xs = np.linspace(-1.0, 1.0, len(ps))
    trend = np.polyval(np.polyfit(xs, ps, 2), xs) if len(ps) >= 8 else np.full(len(ps), np.median(ps))
    dip = (trend.max() - trend.min()) / 2 - 2 * np.std(ps - trend) * math.sqrt(3.0 / max(len(ps), 1))
    out = dict(pid=P.pid, level_db=TEST_PLAN[hdr["tidx"]][1], tidx=hdr["tidx"], snr=snr,
               snr_carrier_db=10 * np.log10(np.abs(dm.H) ** 2 / sig2), freqs=P.k * P.df,
               snr_db=float(10 * np.log10(np.median(snr))), sco_ppm=(rho - 1) * 1e6,
               clicks=float(np.mean(eta > 3)), decoded=True, sym_db=ps, dip=max(0.0, float(dip)))
    try:
        _decode_payload(dm, P, hdr, dims, tag)                                   # Gegenprobe: Testrahmen lesbar?
    except OFDMError:
        out["decoded"] = False
    return out


def ofdm_test_rx(x, fs_in: int) -> dict:
    """Wertet eine Kanaltest-Aufnahme aus. Rückgabe {"frames": {tidx: Messung}, "clipped": Anteil, "fs": Rate}
       (mindestens ein Rahmen, sonst ValueError)."""
    _need_numpy()
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)          # z. B. „Mean of empty slice“ bei kaputten Rahmen
        return _ofdm_test_rx(x, fs_in)


def _ofdm_test_rx(x, fs_in: int) -> dict:
    xa = np.asarray(x, dtype=np.float64)
    if not xa.size: raise ValueError("Aufnahme ist leer.")
    clipped = float(np.mean((np.abs(xa[1:]) >= 0.98) & (xa[1:] == xa[:-1]))) if xa.size > 1 else 0.0   # übersteuert?
    streams = _ofdm_streams(xa, fs_in)
    res = {}
    for _tt, _met, pid, i, nc in _candidates(streams, maxc=8, thr=0.3):
        P = ofdm_profile(pid); y = streams[P.fs]
        t0 = _parabolic(nc, i)
        hdr = _read_header(y, P, t0)
        if (hdr is None or hdr["ptype"] != PTYPE_TEST or hdr["tidx"] >= len(TEST_PLAN) or TEST_PLAN[hdr["tidx"]][0] != pid
                or hdr["b"] != 2 or hdr["ri"] != 0 or hdr["length"] != len(_test_payload(pid)) or hdr["tidx"] in res):
            continue
        try:
            res[hdr["tidx"]] = _measure_test_frame(y, P, t0, nc, hdr)
        except (OFDMError, ValueError, FloatingPointError):
            continue
    if not res:
        raise ValueError("In der Aufnahme wurde kein Kanaltest-Rahmen gefunden (Aufnahme zu leise/gestört, "
                         "abgeschnitten oder keine Kanaltest-WAV).")
    return {"frames": res, "clipped": clipped, "fs": fs_in}


# ---------- Transinformation (BICM) und Empfehlung ----------
@lru_cache(maxsize=8)
def _mi_table(b: int):
    """BICM-Transinformation je Bit (0…1) über SNR −10…50 dB (0,25-dB-Raster), exakte LLR, Gauß-Hermite-Quadratur."""
    lv, pat = _qam_axis(b)
    h = 1 if b == 1 else b // 2
    xs, ws = np.polynomial.hermite.hermgauss(48)
    grid = np.arange(-10.0, 50.01, 0.25)
    sd = np.sqrt(1 / (2 * 10 ** (grid / 10)))                                   # Rauschen je Achse (Es = 1)
    mi = np.zeros(grid.size)
    for j in range(h):
        acc = np.zeros(grid.size)
        for l in range(len(lv)):
            y = lv[l] + math.sqrt(2) * sd[:, None] * xs[None, :]                # (G, Knoten)
            d = -((y[:, :, None] - lv[None, None, :]) ** 2) / (2 * (sd ** 2)[:, None, None])
            def lse(a):
                mx = a.max(-1)
                return mx + np.log(np.exp(a - mx[..., None]).sum(-1))
            llr = lse(d[:, :, pat[:, j] == 0]) - lse(d[:, :, pat[:, j] == 1])
            sgn = 1.0 if pat[l, j] == 0 else -1.0
            acc += (ws[None, :] * np.logaddexp(0, -sgn * llr) / math.log(2)).sum(1) / math.sqrt(math.pi)
        mi += 1 - acc / len(lv)
    return grid, np.clip(mi / h, 0.0, 1.0)


def bicm_mi(b: int, snr_db):
    g, m = _mi_table(b)
    return np.interp(snr_db, g, m)


def bicm_snr_for_mi(b: int, mi):
    g, m = _mi_table(b)
    m = np.maximum.accumulate(m + np.arange(m.size) * 1e-12)                   # streng monoton für die Umkehrung
    return np.interp(mi, m, g)


# Kalibriert (3.4, Spitzenbegrenzung „leistung“ = CLIP_TABLE): nötige effektive Träger-SNR (gemessen mit genau diesem
# Kanaltest-Schätzer) in dB, bei der ≥ 23 von 24 Rahmen à 1000 Byte fehlerfrei ankommen (AWGN relativ zum Effektivwert,
# 0,5-dB-Raster) – je Modulation für Coderate 1/2, 2/3, 3/4, 5/6 (und 1/3, siehe unten).
OFDM_REQ_SNR = {1: (-0.7, 1.1, 1.9, 3.3), 2: (2.0, 3.7, 4.9, 6.1), 4: (7.4, 9.7, 10.7, 12.3),
                6: (11.5, 14.4, 15.9, 17.4), 8: (15.9, 19.5, 20.8, 23.0), 10: (20.3, 23.7, 26.2, 28.2)}
# Eigenverzerrung durch die Spitzenbegrenzung des Senders je (Modulation, Rate): Träger-SNR über einen idealen Kanal
# (harmonisches Mittel, gemessen mit dem Kanaltest-Schätzer)
OFDM_CLIP_FLOOR = {1: (13.4, 13.4, 13.4, 13.4), 2: (14.3, 14.3, 14.3, 14.3), 4: (15.3, 16.3, 17.3, 19.5),
                   6: (19.5, 21.9, 23.2, 24.5), 8: (23.2, 25.8, 28.5, 31.2), 10: (25.8, 31.2, 33.9, 36.6)}
# So viel mehr mittlere Leistung haben die Datenrahmen bei gleicher Spitze als die (vorsichtig begrenzten) Testrahmen
# (dB, gemessen an fertigen 48-kHz-Signalen). Zählt nur auf rauschbegrenzten Strecken – siehe noise_slope().
OFDM_PAPR_GAIN = {1: (3.2, 3.2, 3.2, 3.3), 2: (3.0, 3.0, 3.0, 3.0), 4: (2.7, 2.5, 2.4, 1.9),
                  6: (1.9, 1.6, 1.3, 1.1), 8: (1.2, 1.0, 0.7, 0.5), 10: (1.0, 0.7, 0.4, 0.2)}
# Variante „sauber“ (Begrenzung wie 3.3, CLIP_CLEAN): Kalibrierung aus 3.3
OFDM_REQ_SNR_SAUBER = {1: (-0.5, 0.8, 1.8, 3.1), 2: (1.9, 3.8, 4.5, 6.1), 4: (7.4, 9.7, 10.7, 12.2),
                       6: (11.8, 14.7, 16.2, 17.7), 8: (15.7, 19.6, 21.2, 23.1), 10: (20.2, 24.4, 26.4, 28.5)}
OFDM_CLIP_FLOOR_SAUBER = {1: (21.0,) * 4, 2: (23.9,) * 4, 4: (29.6,) * 4, 6: (35.8,) * 4, 8: (39.0,) * 4, 10: (39.2,) * 4}
OFDM_PAPR_GAIN_SAUBER = {1: (1.6,) * 4, 2: (1.2,) * 4, 4: (0.6,) * 4, 6: (0.2,) * 4, 8: (0.0,) * 4, 10: (0.0,) * 4}
# (3.9.1) Coderate 1/3 (Rate-Index 4): gemessen ≈ 2,2 dB weniger nötige SNR als 1/2 (LDPC 2304/768 gegen 2304/1152,
# gleiche Rahmen); Begrenzung, Eigenverzerrung und Leistungsvorteil wie bei 1/2.
for _tab in (OFDM_REQ_SNR, OFDM_REQ_SNR_SAUBER):          # (nicht „_t“ – das ist die Übersetzung)
    for _b in list(_tab): _tab[_b] = tuple(_tab[_b]) + (round(_tab[_b][0] - 2.2, 1),)
for _tab in (OFDM_CLIP_FLOOR, OFDM_PAPR_GAIN, OFDM_CLIP_FLOOR_SAUBER, OFDM_PAPR_GAIN_SAUBER):
    for _b in list(_tab): _tab[_b] = tuple(_tab[_b])[:4] + (_tab[_b][0],)
VARIANTS = {"leistung": (OFDM_REQ_SNR, OFDM_CLIP_FLOOR, OFDM_PAPR_GAIN),
            "sauber": (OFDM_REQ_SNR_SAUBER, OFDM_CLIP_FLOOR_SAUBER, OFDM_PAPR_GAIN_SAUBER)}
GAIN_CAP_DB = 4.0


def req_snr(b: int, ri: int, spitze: str = "leistung") -> float:
    return VARIANTS[spitze][0][b][ri]


def ofdm_eff_snr(snr_lin, b: int, ri: int = 0, gain_db: float = 0.0, spitze: str = "leistung") -> float:
    """Effektive SNR (MIESM) eines Datenrahmens (Modulation b, Rate ri, Begrenzung spitze): gemessene Träger-SNR
       (+ Leistungsvorteil gain_db) mit der Eigenverzerrung kombiniert, Mittelwert der Transinformation, in dB."""
    with np.errstate(divide="ignore"):
        x = np.maximum(np.asarray(snr_lin, dtype=float), 1e-12) * 10 ** (gain_db / 10)
        s = 1.0 / (1.0 / x + 10 ** (-VARIANTS[spitze][1][b][ri] / 10))
    return float(bicm_snr_for_mi(b, float(np.mean(bicm_mi(b, 10 * np.log10(np.maximum(s, 1e-6)))))))


def noise_slope(meas: dict, pid: int) -> float:
    """0 … 1: wie stark die SNR dieses Bandes mit dem Pegel fällt (1 = rein rauschbegrenzt: −12 dB Pegel = −12 dB SNR).
       Nur dann bringt mehr mittlere Leistung (schwächere Spitzenbegrenzung der Daten) auch mehr SNR. Ohne Messung bei
       0 und −12 dB gilt der Wert von P0 (Auto-Rate-Probe), sonst 0 (vorsichtig)."""
    lv = {}
    for m in meas["frames"].values():
        if m["pid"] == pid: lv.setdefault(m["level_db"], []).append(min(m["snr_db"], 35.0))
    if 0 in lv and -12 in lv:
        return float(min(1.0, max(0.0, (min(lv[0]) - min(lv[-12])) / 12.0)))
    return noise_slope(meas, 0) if pid != 0 else 0.0


def _gain_factor(slope: float) -> float:
    return float(min(1.0, max(0.0, (slope - 0.25) / 0.65)))


def ofdm_fluctuation(meas: dict) -> float:
    """Wie stark schwankte der Empfang während des Tests (dB, 0 … 6)? Aus dem langsamen Trend der SNR je Symbol
       innerhalb der Rahmen (einzelne Knackser zählen nicht, die fängt der Empfänger ab) und aus dem Vergleich der beiden
       P0-Rahmen bei 0 dB am Anfang und am Ende des Tests (langsames Fading, Drift)."""
    fr = list(meas["frames"].values())
    dips = [m["dip"] for m in fr if m["snr_db"] >= 10]
    f = max(dips) if dips else 0.0
    same = [m for m in fr if (m["pid"], m["level_db"]) == TEST_PLAN[0]]
    if len(same) >= 2:
        f = max(f, abs(min(same[0]["snr_db"], FLUCT_CAP_DB) - min(same[-1]["snr_db"], FLUCT_CAP_DB)) - 1.0)
    return float(min(6.0, max(0.0, f)))


def ofdm_recommend(meas: dict, margin_db: float = 2.0, slopes=None, fluct=None, allowed=None) -> dict:
    """Schnellste sichere Einstellung je Band/Pegel und insgesamt. Gefordert: effektive SNR ≥ Schwelle + Sicherheits-
       abstand + gemessene Schwankung. Wiederholte Rahmen (gleiches Band/gleicher Pegel) zählen mit dem schlechteren.
       Auf rauschbegrenzten Strecken zählt der Leistungsvorteil der Datenrahmen mit (OFDM_PAPR_GAIN × Anteil, ≤ 4 dB).
       allowed: nur diese (Profil, Bit/Symbol, Rate-Index) empfehlen (die 10 Stufen einer Funk-Art), None = alle.
       Rückgabe {"rows": [...], "best": row|None, "margin": …, "fluct": …, "slopes": {pid: …}}; row = dict(tidx, pid,
       level_db, eff{(b, ri): dB}, snr_db, decoded, b, ri, kbps, reserve, gain) – b/ri None, wenn nichts reicht."""
    fluct = ofdm_fluctuation(meas) if fluct is None else float(fluct)
    need = margin_db + fluct
    groups = {}
    for tidx in sorted(meas["frames"]):
        m = meas["frames"][tidx]
        groups.setdefault((m["pid"], m["level_db"]), []).append(m)
    given = slopes or {}
    slopes = {pid: given[pid] if pid in given else noise_slope(meas, pid) for pid in {k[0] for k in groups}}
    rows = []
    for (pid, lvl), ms in sorted(groups.items(), key=lambda kv: (kv[0][0], -kv[0][1])):
        gf = _gain_factor(slopes[pid])
        eff, best = {}, None
        for b in OFDM_MODS:
            for ri in range(len(OFDM_RATES)):
                kb = ofdm_net_bps(pid, b, ri) / 1000
                for spitze, (req, _fl, gain) in VARIANTS.items():
                    g = min(gain[b][ri], GAIN_CAP_DB) * gf
                    e = min(ofdm_eff_snr(m["snr"], b, ri, g, spitze) for m in ms)
                    res = e - req[b][ri]
                    if (b, ri) not in eff or res > eff[(b, ri)][1]: eff[(b, ri)] = (e, res, spitze)
                    if res >= need and (allowed is None or (pid, b, ri) in allowed) and (best is None or kb > best["kbps"] + 1e-9
                                        or (abs(kb - best["kbps"]) <= 1e-9 and res > best["reserve"])):
                        best = dict(b=b, ri=ri, kbps=kb, reserve=res, gain=g, spitze=spitze)
        row = dict(tidx=ms[0]["tidx"], pid=pid, level_db=lvl, eff={k: v[0] for k, v in eff.items()},
                   snr_db=min(m["snr_db"] for m in ms), decoded=all(m["decoded"] for m in ms), b=None, ri=None,
                   kbps=0.0, reserve=None, gain=0.0, spitze="leistung")
        if best: row.update(best)
        rows.append(row)
    ok = [r for r in rows if r["b"] is not None]
    # gleiche Bitrate: mehr Reserve gewinnt; bei fast gleicher Reserve (±0,25 dB) der höhere Pegel
    best = max(ok, key=lambda r: (round(r["kbps"], 6), round(r["reserve"] * 2), r["level_db"])) if ok else None
    return {"rows": rows, "best": best, "margin": margin_db, "fluct": fluct, "slopes": slopes}


def ofdm_rec_text(rec: dict) -> str:
    """Empfehlung aus dem Kanaltest als Satz (in der Sprache der Oberfläche; jeder Teil einzeln übersetzt)."""
    b = rec["best"]
    if b is None:
        return _t("Keine OFDM-Einstellung ist auf dieser Strecke sicher möglich (auch BPSK 1/2 nicht): Signal zu schwach "
                  "oder zu gestört. Pegel, Antenne, Abstand und Rauschsperre prüfen – oder BFSK benutzen.")
    need = f"{_de(rec['margin'], 0)} dB"
    if rec.get("fluct", 0) >= 0.05: need += " + " + _t(f"{_de(rec['fluct'])} dB Schwankung")
    kopf = _t(f"Empfehlung: {_t(ofdm_profile_label(b['pid']))} · {OFDM_MOD_NAMES[b['b']]} {OFDM_RATE_NAMES[b['ri']]} · "
              f"Pegel {fmt_level(b['level_db'])}")
    spitze = " · " + _t("Spitzen „sauber“") if b.get("spitze") == "sauber" else ""
    return kopf + spitze + "  →  " + _t(f"{_de(b['kbps'])} kbit/s netto (Reserve {_de(b['reserve'])} dB, gefordert {need})")


def ofdm_test_notes(meas: dict, rec: dict) -> List[str]:
    """Hinweise zur Messung in Klartext (Übersteuerung, fehlende Rahmen, Pegel, Takt, Knackser, 15-kbit/s-Ziel)."""
    fr, notes = meas["frames"], []
    if meas["clipped"] > 1e-4:
        notes.append(_t(f"Achtung: Aufnahme übersteuert ({_de(meas['clipped'] * 100, 2)} % der Samples am Anschlag): "
                        "Aufnahmepegel am Empfänger senken und den Test wiederholen."))
    missing = list(dict.fromkeys(f"P{pid} {fmt_level(lvl)}" for i, (pid, lvl) in enumerate(TEST_PLAN) if i not in fr))
    if missing:
        p2_only = all(i in fr for i, (pid, _l) in enumerate(TEST_PLAN) if pid != 2)
        liste = ", ".join(missing)
        if p2_only and meas["fs"] < 2 * (OFDM_PROFILE_DEFS[2][6] * OFDM_PROFILE_DEFS[2][2] / OFDM_PROFILE_DEFS[2][3] + 100):
            notes.append(_t(f"Nicht lesbar: {liste} – die Aufnahme hat nur {meas['fs']} Hz Abtastrate; für P2 (bis "
                            f"{_de(4.75, 2)} kHz) mindestens 12000 Hz aufnehmen."))
        elif p2_only:
            notes.append(_t(f"Nicht lesbar: {liste} – die Strecke überträgt offenbar nicht bis {_de(4.75, 2)} kHz (typisch für "
                            "Walkie-Talkies)."))
        else:
            notes.append(_t(f"Nicht lesbar: {liste} – zu leise, zu gestört oder die Aufnahme ist abgeschnitten."))
    best = rec["best"]
    if best is not None:
        lv = {r["level_db"]: r["snr_db"] for r in rec["rows"] if r["pid"] == best["pid"]}
        if len(lv) == len(TEST_LEVELS_DB):
            top = max(lv, key=lv.get)
            if top == 0 and lv[0] > lv[-6] + 3:
                notes.append(_t("Pegel: 0 dB (am lautesten) war klar am besten – etwas mehr PC-Lautstärke bzw. Mikrofonpegel "
                                "könnte noch mehr bringen (Test wiederholen)."))
            elif top == -12:
                notes.append(_t("Pegel: −12 dB war am besten – die Strecke wird bei voller Lautstärke übersteuert. "
                                "PC-Lautstärke/Mikrofonpegel senken und den Test wiederholen."))
    if best is not None and best.get("gain", 0) >= 0.3:
        notes.append(_t(f"Die Strecke ist rauschbegrenzt (die SNR fällt mit dem Pegel): die Datenrahmen sind schwächer "
                        f"spitzenbegrenzt als die Testrahmen und kommen deshalb mit ≈ {_de(best['gain'])} dB mehr Leistung an "
                        "– das ist in der Empfehlung eingerechnet."))
    if rec.get("fluct", 0) >= 0.5:
        notes.append(_t(f"Der Empfang schwankte während des Tests um etwa {_de(rec['fluct'])} dB (Fading, Bewegung, wechselnde "
                        "Störungen) – das ist in der Empfehlung zusätzlich als Reserve eingerechnet."))
    ppm = [m["sco_ppm"] for m in fr.values()]
    notes.append(_t(f"Takt-Abweichung Sender/Empfänger: {int(round(float(np.median(ppm)))):+d} ppm (wird beim Empfang exakt "
                    "herausgerechnet)."))
    noisy = [m for m in fr.values() if m["snr_db"] < 30]
    if noisy and max(m["clicks"] for m in noisy) > 0.05:
        notes.append(_t(f"Störimpulse/Knackser in bis zu {max(m['clicks'] for m in noisy) * 100:.0f} % der Symbole – werden beim "
                        "Empfang abgeschwächt; Signalstärke und Rauschsperre prüfen."))
    if any(not m["decoded"] for m in fr.values()):
        notes.append(_t("Einzelne Testrahmen ließen sich selbst mit QPSK 1/2 nicht fehlerfrei lesen (siehe Tabelle: dort ist "
                        "die Strecke zu schlecht)."))
    fast = [r for r in rec["rows"] if r["kbps"] >= 15]
    if fast:
        f = max(fast, key=lambda r: (r["kbps"], r["reserve"]))
        notes.append(_t(f"Ziel ≥ 15 kbit/s: auf dieser Strecke erreichbar ({_t(ofdm_profile_label(f['pid']))}, "
                        f"{OFDM_MOD_NAMES[f['b']]} {OFDM_RATE_NAMES[f['ri']]}, Pegel {fmt_level(f['level_db'])})."))
    else:
        m = rec["margin"]
        notes.append(_t(f"Ziel ≥ 15 kbit/s: auf dieser Strecke NICHT sicher erreichbar. Möglich wäre es mit P2 (406–4750 Hz) "
                        f"ab 64-QAM 3/4 – dafür braucht es etwa {_de(OFDM_REQ_SNR[6][2] + m, 0)} dB SNR über das ganze "
                        f"5-kHz-Band (Datenbuchse/9600-Port, Kabel, AM mit 5 kHz NF) – oder im 3-kHz-Band (P0) nur mit 1024-QAM 3/4 "
                        f"bei etwa {_de(OFDM_REQ_SNR[10][2] + m, 0)} dB SNR; das schaffen Handfunkgeräte über Mikrofon und "
                        "Lautsprecher wegen Rauschen und Verzerrung nur selten."))
    return notes
