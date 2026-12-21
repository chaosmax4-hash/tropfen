"""Anwendungs-Schicht: OFDM-Einstellungen (Beschriftungen, Prüfung, Nachricht als OFDM-WAV)."""
import math
from tropfen import deps
from tropfen.deps import NUMPY_HINT, _need_numpy, np
from tropfen.audio.ofdm import (OFDM_LEVELS_DB, OFDM_MODS, OFDM_MOD_NAMES, OFDM_PROFILE_DEFS, OFDM_RATES,
    OFDM_RATE_NAMES, PTYPE_RAW, PTYPE_TEXT, ofdm_net_bps, ofdm_profile_label, ofdm_rx, ofdm_tx)
from tropfen.audio.wavio import to_wav_bytes
from tropfen.core.codec import b32_qwertz_decode
from tropfen import resources
from tropfen.i18n import t as _t
from tropfen.textutil import _de, fmt_level


OFDM_PROF_LABELS = [ofdm_profile_label(p) for p in sorted(OFDM_PROFILE_DEFS)]
OFDM_MOD_LABELS = [f"{OFDM_MOD_NAMES[b]} ({b} Bit/Symbol)" for b in OFDM_MODS]
OFDM_LEVEL_LABELS = [fmt_level(d) for d in OFDM_LEVELS_DB]
OFDM_DEFAULT = {"pid": 0, "b": 6, "ri": 2, "level_db": 0.0, "lead_s": 0.5,       # 64-QAM 3/4 im 3-kHz-Band: 9,2 kbit/s
                "frame_s": 12.0, "max_wav_s": 0.0, "extra_pct": 10.0, "decoder": "sp", "spitze": "leistung"}
DECODER_LABELS = {"sp": "Genau (Sum-Product)", "layered": "Schnell (Layered + Genau-Nachlauf)"}


def check_ofdm_settings(sr, o: dict) -> None:
    """Prüft OFDM-Einstellungen + Abtastrate (schnell, im GUI-Thread)."""
    if not deps.HAS_NP: raise ValueError(NUMPY_HINT)
    if (o.get("pid") not in OFDM_PROFILE_DEFS or o.get("b") not in OFDM_MODS
            or o.get("ri") not in range(len(OFDM_RATES))):
        raise ValueError("OFDM: unbekanntes Profil, Modulation oder Coderate.")
    if not (math.isfinite(o["lead_s"]) and 0 <= o["lead_s"] <= 10):
        raise ValueError("OFDM: Vorlauf muss zwischen 0 und 10 Sekunden liegen.")
    if not (math.isfinite(o["level_db"]) and -40 <= o["level_db"] <= 0):
        raise ValueError("OFDM: Pegel muss zwischen −40 und 0 dB liegen.")
    from tropfen.app.radio import radio_opts
    radio_opts(o)                                                  # Rahmenlänge, WAV max., Zusatzpakete, Decoder
    need = OFDM_PROFILE_DEFS[o["pid"]][2]
    if not isinstance(sr, int) or not need <= sr <= resources.MAX_SR:
        raise ValueError(f"OFDM: Abtastrate sr muss für Profil P{o['pid']} zwischen {need} und {resources.MAX_SR} liegen "
                         f"(jetzt {sr}) – üblich: 48000.")


def ofdm_message_wav(code: str, until: int, sr: int, o: dict):
    """Nachricht als OFDM-WAV: Stufe 2/3 als Rohbytes (QWERTZ32 zurückgerechnet – 5 statt 8 Bit je Zeichen),
       Stufe 1 als UTF-8. Selbsttest: die fertige 16-Bit-WAV wird empfangen und muss exakt dieselben Bytes liefern."""
    _need_numpy()
    payload, ptype = (b32_qwertz_decode(code), PTYPE_RAW) if until >= 2 else (code.encode("utf-8"), PTYPE_TEXT)
    x = ofdm_tx(payload, ptype, o["pid"], o["b"], o["ri"], fs_out=sr, lead_s=o["lead_s"], level_db=o["level_db"],
                spitze=o.get("spitze", "leistung"))
    wav = to_wav_bytes(x, sr)
    r = ofdm_rx(np.frombuffer(wav, dtype="<i2", offset=44) / 32768.0, sr)
    if r["payload"] != payload or r["ptype"] != ptype:
        raise RuntimeError("Selbsttest OFDM fehlgeschlagen – die WAV wäre nicht exakt lesbar.")
    return wav, dict(o, seconds=len(x) / sr, bytes=len(payload), kbps=ofdm_net_bps(o["pid"], o["b"], o["ri"]) / 1000)


def ofdm_message_wavs(payload: bytes, itype: int, sr: int, o: dict):
    """Nutzlast als OFDM-WAV(s): kurz = ein Rahmen (wie 3.3), lang = Sitzung (Fountain-Code, ggf. mehrere WAVs).
       Rückgabe (Liste WAV-Bytes, Info, OutSession|None). Selbsttest inklusive."""
    from tropfen.app.radio import message_signals
    sigs, info, sess = message_signals(payload, itype, sr, o)
    return [to_wav_bytes(x, sr) for x in sigs], info, sess


def message_payload(code: str, until: int):
    """Stufe 2/3 als Rohbytes (QWERTZ32 zurückgerechnet – 5 statt 8 Bit je Zeichen), Stufe 1 als UTF-8."""
    from tropfen.audio.session import ITYPE_RAW, ITYPE_TEXT
    return (b32_qwertz_decode(code), ITYPE_RAW) if until >= 2 else (code.encode("utf-8"), ITYPE_TEXT)


def ofdm_wav_text(w: dict) -> str:
    """Beschreibung einer erzeugten OFDM-WAV – in der Sprache der Oberfläche (jeder Teil einzeln übersetzt)."""
    t = _t(f"OFDM {_t(ofdm_profile_label(w['pid']))}, {OFDM_MOD_NAMES[w['b']]} {OFDM_RATE_NAMES[w['ri']]}, "
           f"{_de(w['kbps'])} kbit/s netto, Pegel {fmt_level(w['level_db'])}: {w['bytes']} Byte in {_de(w['seconds'])} s "
           f"(inkl. {_de(w['lead_s'])} s Vorlauf)")
    if w.get("session"):
        k, z = w["K"], w["packets"] - w["K"]
        pk = _t("1 Paket") if k == 1 else _t(f"{k} Pakete")
        zp = _t("1 Zusatzpaket") if z == 1 else _t(f"{z} Zusatzpakete")
        t += " – " + _t(f"als Sitzung: {pk} + {zp}")
        if w["parts"] > 1: t += ", " + _t(f"verteilt auf {w['parts']} WAV-Dateien (je ≤ {_de(max(w['part_seconds']))} s)")
        t += "; " + _t("Empfang braucht Tropfen 3.4")
    longest = max(w.get("part_seconds") or [w["seconds"]])
    if longest > 60:
        t += " – " + _t("⚠ länger als 60 s am Stück: viele Funkgeräte beenden das Senden nach 60–180 s (Sendezeitbegrenzung/"
                        "TOT) – „WAV max.“ setzen, dann wird auf mehrere WAVs verteilt")
    return t
