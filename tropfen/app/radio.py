"""Anwendungs-Schicht: Funk-Aufträge ohne GUI (testbar).

   * Nachricht/Datei/Schlüsselbund als OFDM: kurz = EIN Rahmen (lesbar auch mit Tropfen 3.3), lang = Sitzung über
     viele Rahmen mit Fountain-Code, auf eine oder mehrere WAV-Dateien verteilt („WAV max.“ gegen die
     Sendezeitbegrenzung der Funkgeräte), dazu beliebig viele Nachschub-Pakete.
   * Mehrere Aufnahmen auf einmal laden: alle Rahmen finden und sortieren (Nachrichten, Sitzungspakete, Kanaltest,
     Berichte der Gegenstelle); Sitzungen sammeln über mehrere Ladevorgänge hinweg.
   * Kanaltest-Antwort: Ergebnis als Bericht-Rahmen (+ auf Wunsch gleich der Gegentest)."""
import math, os, tempfile

from tropfen import deps, resources
from tropfen.deps import NUMPY_HINT, _need_numpy, np
from tropfen.audio.channeltest import (ctrl_signal, ofdm_recommend, ofdm_test_rx, ofdm_test_tx, parse_ctrl,
                                       report_from)
from tropfen.audio.ofdm import (OFDM_MAX_PAYLOAD, PTYPE_BUNDLE, PTYPE_CTRL, PTYPE_FOUNTAIN, PTYPE_LINK, PTYPE_RAW,
                                PTYPE_TEST, PTYPE_TEXT, ofdm_net_bps, ofdm_rx_all, ofdm_tx)
from tropfen.audio.session import (ITYPE_BUNDLE, ITYPE_FILE, ITYPE_NAMES, ITYPE_RAW, ITYPE_TEXT, OutSession,
                                   SessionCollector, frame_capacity)
from tropfen.audio.wavio import read_wav_np, to_wav_bytes
from tropfen.core.filecrypt import FILE_EXT, decrypt_file, encrypt_file
from tropfen.data.filetypes import detect_file, human_size

PTYPE_OF_ITYPE = {ITYPE_RAW: PTYPE_RAW, ITYPE_TEXT: PTYPE_TEXT, ITYPE_BUNDLE: PTYPE_BUNDLE}
ITYPE_OF_PTYPE = {v: k for k, v in PTYPE_OF_ITYPE.items()}
SESSION_DEFAULTS = {"frame_s": 12.0, "max_wav_s": 0.0, "extra_pct": 10.0, "decoder": "sp", "spitze": "leistung"}


def radio_opts(o: dict) -> dict:
    """OFDM-Einstellungen + Sitzungs-Einstellungen mit Vorgaben; prüft die Wertebereiche."""
    r = dict(SESSION_DEFAULTS, **{k: v for k, v in o.items() if v is not None})
    if not (math.isfinite(r["frame_s"]) and 2 <= r["frame_s"] <= 120):
        raise ValueError("Rahmenlänge muss zwischen 2 und 120 Sekunden liegen.")
    if not (math.isfinite(r["max_wav_s"]) and (r["max_wav_s"] == 0 or 5 <= r["max_wav_s"] <= 3600)):
        raise ValueError("„WAV max.“ muss 0 (keine Grenze) oder 5 … 3600 Sekunden sein.")
    if not (math.isfinite(r["extra_pct"]) and 0 <= r["extra_pct"] <= 200):
        raise ValueError("Zusatzpakete müssen zwischen 0 und 200 % liegen.")
    if r["decoder"] not in ("sp", "layered"):
        raise ValueError("Decoder: unbekannte Auswahl.")
    if r["spitze"] not in ("leistung", "sauber"):
        raise ValueError("Spitzenbegrenzung: unbekannte Auswahl.")
    return r


def needs_session(n_bytes: int, o: dict) -> bool:
    """Ein Rahmen genügt, solange er nicht länger als die Rahmenlänge wird (und unter der Rahmen-Höchstgröße bleibt)."""
    cap = frame_capacity(o["pid"], o["b"], o["ri"], o["frame_s"]) + 24          # + Sitzungskopf, den ein Rahmen nicht hat
    return n_bytes > min(cap, OFDM_MAX_PAYLOAD)


def message_signals(payload: bytes, itype: int, sr: int, o: dict, check: bool = True):
    """Nutzlast als Audio: Rückgabe (Liste von Signalen, Info-dict, OutSession|None). Kurze Nutzlast = ein Rahmen
       (kompatibel mit 3.3), lange = Sitzung. check: Selbsttest (alle Signale empfangen und zusammensetzen)."""
    _need_numpy()
    o = radio_opts(o)
    if itype != ITYPE_FILE and not needs_session(len(payload), o):      # Dateien immer als Sitzung (Inhaltstyp)
        resources.stage("ofdm-tx", "OFDM: Rahmen erzeugen", 0.3 + len(payload) / 40000)
        x = ofdm_tx(payload, PTYPE_OF_ITYPE[itype], o["pid"], o["b"], o["ri"], fs_out=sr, lead_s=o["lead_s"],
                    level_db=o["level_db"], spitze=o["spitze"])
        sigs, sess = [x], None
    else:
        sess = OutSession(payload, itype, o["pid"], o["b"], o["ri"], o["frame_s"], o["spitze"])
        sigs = sess.signals(sess.first_batch(o["extra_pct"]), sr, o["lead_s"], o["level_db"], o["max_wav_s"])
    if check:
        resources.stage("selftest", "Selbsttest: alles wieder empfangen", 0.3 + 0.25 * len(sigs))
        _selftest(sigs, sr, payload, itype, sess)
    secs = [len(s) / sr for s in sigs]
    info = dict(o, seconds=sum(secs), parts=len(sigs), part_seconds=secs, bytes=len(payload),
                kbps=ofdm_net_bps(o["pid"], o["b"], o["ri"]) / 1000, session=sess is not None,
                K=sess.K if sess else 1, packets=(sess.next_esi if sess else 1))
    return sigs, info, sess


def _selftest(sigs, sr, payload, itype, sess):
    """Die fertigen 16-Bit-WAVs werden empfangen und müssen exakt die Nutzlast liefern."""
    col = SessionCollector()
    for s in sigs:
        y = np.frombuffer(to_wav_bytes(s, sr), dtype="<i2", offset=44) / 32768.0
        frames, _errs = ofdm_rx_all(y, sr, "layered")
        for fr in frames:
            if sess is None:
                if fr["payload"] == payload and fr["ptype"] == PTYPE_OF_ITYPE[itype]: return
            elif fr["ptype"] == PTYPE_FOUNTAIN:
                done, st = col.add(fr["payload"])
                if done and col.payload(st) == payload: return
    raise RuntimeError("Selbsttest OFDM fehlgeschlagen – die WAV wäre nicht exakt lesbar.")


def more_signals(sess: OutSession, n: int, sr: int, o: dict):
    """Nachschub: n weitere Pakete derselben Sitzung (neue Paketnummern – jedes hilft, egal welche fehlen)."""
    o = radio_opts(o)
    if not 1 <= n <= 4 * resources.MAX_FOUNTAIN_K: raise ValueError("Nachschub: Anzahl Pakete ungültig.")
    esis = sess.more(n)
    sigs = sess.signals(esis, sr, o["lead_s"], o["level_db"], o["max_wav_s"])
    return sigs, dict(packets=n, first=esis[0], last=esis[-1], seconds=sum(len(s) for s in sigs) / sr, parts=len(sigs))


def wav_names(path: str, n: int) -> list:
    """Dateinamen für n WAV-Teile: name.wav bzw. name_1von3.wav, name_2von3.wav, …"""
    if n == 1: return [path]
    stem, ext = os.path.splitext(path)
    return [f"{stem}_{i + 1}von{n}{ext or '.wav'}" for i in range(n)]


# ---------- Dateien ----------
def file_radio_payload(src: str, stage: int, master2: str, master3: str, extra, master1: str = None) -> tuple:
    """Datei für den Funk: als .trpf-Container verschlüsseln (Stufe 2/3) und die Bytes liefern."""
    size = os.path.getsize(src)
    if size > resources.MAX_SESSION_BYTES:
        raise ValueError(f"Datei zu groß für den Funk ({human_size(size)}, Grenze {human_size(resources.MAX_SESSION_BYTES)}) – "
                         "lieber als .trpf-Datei verschlüsseln und anders weitergeben.")
    kind = detect_file(src)
    d = tempfile.mkdtemp(prefix="tropfen_")
    q = os.path.join(d, "funk" + FILE_EXT)
    try:
        info = encrypt_file(src, q, stage, master2, master3, extra, file_type=kind, master1=master1)
        with open(q, "rb") as f: data = f.read()
    finally:
        try: os.remove(q)
        except OSError: pass
        os.rmdir(d)
    if len(data) > resources.MAX_SESSION_BYTES:
        raise ValueError("Verschlüsselte Datei zu groß für den Funk.")
    return data, dict(info, kind=kind)


def save_received_file(data: bytes, out_dir: str, master2: str, master3: str, extra, decrypt: bool = True,
                       master1: str = None) -> dict:
    """Per Funk empfangene Datei (.trpf-Bytes): entschlüsseln und unter dem Originalnamen speichern – oder (decrypt=False)
       als .trpf ablegen."""
    fd, tmp = tempfile.mkstemp(prefix="tropfen_", suffix=FILE_EXT, dir=out_dir)
    with os.fdopen(fd, "wb") as f: f.write(data)
    if not decrypt:
        from tropfen.core.filecrypt import _free_name
        dst = _free_name(os.path.join(out_dir, "Funk-Datei" + FILE_EXT))
        os.replace(tmp, dst)
        return {"path": dst, "name": os.path.basename(dst), "size": len(data), "encrypted": True}
    try:
        return decrypt_file(tmp, out_dir, master2, master3, extra, master1=master1)
    finally:
        try: os.remove(tmp)
        except OSError: pass


# ---------- Mehrere Aufnahmen laden ----------
def load_recordings(paths, collector: SessionCollector, decoder: str = "sp") -> dict:
    """Alle OFDM-Rahmen aus allen WAVs: Rückgabe dict(messages=[Rahmen], sessions=[fertig], partial=[Text],
       tests=[(Datei, Messung)], reports=[(Datei, Bericht)], errors=[Text], none=[Dateien ohne OFDM])."""
    _need_numpy()
    out = dict(messages=[], sessions=[], partial=[], tests=[], reports=[], errors=[], none=[], frames=0)
    touched = {}
    for k, path in enumerate(paths):
        name = os.path.basename(path)
        resources.stage(f"load{k}", f"Aufnahme {k + 1} von {len(paths)} lesen: {name}", 1.5)
        x, sr = read_wav_np(path)
        frames, errs = ofdm_rx_all(x, sr, decoder)
        out["frames"] += len(frames)
        out["errors"] += [f"{name}: {e}" for e in errs]
        if not frames:
            out["none"].append(path); continue
        has_test = link_seen = False
        for fr in frames:
            pt = fr["ptype"]
            fr["file"] = name
            if pt == PTYPE_LINK:                     # Direktverbindung: verschlüsselt mit Sitzungsschlüsseln, nur live lesbar
                if not link_seen:
                    link_seen = True
                    out["errors"].append(f"{name}: Rahmen einer Direktverbindung – nur live lesbar (Live-Funk: "
                                         "„Live verbinden“ im Hauptfenster)")
            elif pt == PTYPE_FOUNTAIN:
                try:
                    done, st = collector.add(fr["payload"])
                except ValueError as e:
                    out["errors"].append(f"{name}: {e}"); continue
                touched[st["sid"]] = st
                st["last_frame"] = {k: v for k, v in fr.items() if k != "payload"}
            elif pt == PTYPE_TEST:
                has_test = True
            elif pt == PTYPE_CTRL:
                try:
                    obj = parse_ctrl(fr["payload"])
                except ValueError as e:
                    out["errors"].append(f"{name}: {e}"); continue
                if obj["typ"] == "bericht": out["reports"].append((name, obj))
            else:
                out["messages"].append(fr)
        if has_test:
            try:
                out["tests"].append((name, ofdm_test_rx(x, sr)))
            except ValueError as e:
                out["errors"].append(f"{name}: {e}")
    for st in touched.values():
        if st["dec"].result is not None:
            if not st.get("geliefert"):
                st["geliefert"] = True
                out["sessions"].append(dict(itype=st["itype"], payload=collector.payload(st), sid=st["sid"].hex(),
                                            K=st["K"], have=st["dec"].have, frame=st.get("last_frame") or {}))
        else:
            out["partial"].append(collector.missing_text(st))
    return out


def load_summary(res: dict) -> str:
    """Was in den geladenen Aufnahmen steckte – in der Sprache der Oberfläche (jeder Teil einzeln übersetzt)."""
    from tropfen.i18n import t as _t
    parts = []
    n = len(res["messages"])
    if n: parts.append(_t("1 Nachricht") if n == 1 else _t(f"{n} Nachrichten"))
    for s in res["sessions"]:
        name, size = _t(ITYPE_NAMES.get(s["itype"], "?")), human_size(len(s["payload"]))
        parts.append(_t(f"{name} ({size}, aus 1 Paket)") if s["have"] == 1 else _t(f"{name} ({size}, aus {s['have']} Paketen)"))
    if res["tests"]: parts.append(_t("Kanaltest"))
    if res["reports"]: parts.append(_t("Bericht der Gegenstelle"))
    if parts: was = ", ".join(parts)
    else: was = _t("Teile einer Sitzung") if res["partial"] else _t("nichts Lesbares")
    txt = _t(f"Gefunden: {was}")
    if res["partial"]: txt += ". " + " ".join(res["partial"])
    if res["errors"]: txt += ". " + _t(f"⚠ {len(res['errors'])} Rahmen nicht lesbar ({_t(str(res['errors'][0]))})")
    return txt


# ---------- Kanaltest-Antwort ----------
def test_reply_signal(meas: dict, margin_db: float, sr: int, lead_s: float, with_test: bool):
    """Antwort auf einen Kanaltest: Bericht (was die Gegenstelle senden soll) – mit with_test gleich danach der
       Gegentest, damit die Gegenstelle auch die Rückrichtung messen kann."""
    rep = report_from(meas, ofdm_recommend(meas, margin_db))
    if with_test:
        return ofdm_test_tx(sr, lead_s, report=rep), rep
    return ctrl_signal(rep, sr, lead_s), rep


def test_reply_wav(meas: dict, margin_db: float, sr: int, lead_s: float, with_test: bool):
    x, rep = test_reply_signal(meas, margin_db, sr, lead_s, with_test)
    return to_wav_bytes(x, sr), rep, len(x) / sr


def payload_for_itype(itype: int, payload: bytes):
    """Fertige Sitzung -> wie ein einzelner Rahmen behandeln (ptype), Dateien gesondert."""
    if itype == ITYPE_FILE: return None
    return {"payload": payload, "ptype": PTYPE_OF_ITYPE[itype]}


def numpy_ready():
    if not deps.HAS_NP: raise ValueError(NUMPY_HINT)
