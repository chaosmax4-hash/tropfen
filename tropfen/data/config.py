"""Daten-Schicht: Einstellungen merken (NUR Unkritisches: Audio, OFDM, Sitzung, Live-Geräte, Ordner, Fenster).

   Geheimnisse (Master S1/S2/S3, Zusatzschlüssel) werden NIE hier gespeichert – dafür gibt es den Schlüsselbund.
   Ort: Windows %APPDATA%\\Tropfen\\einstellungen.json, sonst ~/.config/tropfen/einstellungen.json (bzw.
   $XDG_CONFIG_HOME). Kaputte oder fremde Einträge werden still verworfen (Standardwerte)."""
import json, math, os, sys

from tropfen.data.fileio import write_private_file

CONFIG_NAME = "einstellungen.json"
CONFIG_VERSION = 1
MAX_CONFIG_BYTES = 64 << 10
SECRET_KEYS = {"master1", "master2", "master3", "extra3", "s1_master", "s2_master", "s3_master", "extra_text"}

# erlaubte Schlüssel mit Typprüfung (alles andere wird ignoriert)
_NUM = lambda lo, hi: (lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                       and lo <= v <= hi)
_STR = lambda n=300: (lambda v: isinstance(v, str) and len(v) <= n)
_BOOL = lambda v: isinstance(v, bool)
_ONE = lambda *opts: (lambda v: any(type(v) is type(o) and v == o for o in opts))   # True ist nicht 1
SCHEMA = {
    "sr": _NUM(8000, 384000), "bps": _NUM(1, 100000), "f0": _NUM(1, 100000), "f1": _NUM(1, 100000),
    "audio_mode": _ONE("bfsk", "ofdm"), "auto_fix": _BOOL, "until": _ONE(1, 2, 3), "out_fmt": _ONE("text", "bin", "wav"),
    "ofdm_pid": _ONE(0, 1, 2), "ofdm_b": _ONE(1, 2, 4, 6, 8, 10), "ofdm_ri": _ONE(0, 1, 2, 3),
    "ofdm_level_db": _NUM(-40, 0), "ofdm_lead_s": _NUM(0, 10), "frame_s": _NUM(2, 120), "max_wav_s": _NUM(0, 3600),
    "extra_pct": _NUM(0, 200), "decoder": _ONE("sp", "layered"), "spitze": _ONE("leistung", "sauber"),
    "live_in": _STR(), "live_out": _STR(), "live_fs": _NUM(8000, 384000), "ptt_mode": _ONE("vox", "rts", "dtr", "rigctld"),
    "ptt_port": _STR(), "ptt_invert": _BOOL, "ptt_pre_s": _NUM(0, 5), "ptt_post_s": _NUM(0, 5), "guard_s": _NUM(0.2, 10),
    "auto_reply": _BOOL, "live_probe": _BOOL, "live_max_tx_s": _NUM(0, 3600),
    "last_dir": _STR(1000), "geometry": _STR(40), "file_stage": _ONE(2, 3),
    "link_dir": _STR(1000),                                          # 3.5: Ordner für Dateien aus der Direktverbindung
    # 3.6: Direktverbindung; s_* und „ansicht“: einfache Ansicht von 3.6 (nur noch geduldet)
    "link_stufen": _ONE("frei", "walkie", "fm", "am", "chat"), "link_duplex": _BOOL, "link_kex": _BOOL,
    "ansicht": _ONE("einfach", "erweitert"), "s_schutz": _ONE(1, 2, 3), "s_schluessel": _ONE("auto", "datei", "hand"),
    "s_bund_datei": _STR(1000), "s_ausgabe": _ONE("text", "bin", "ton"), "s_ton": _ONE("wav", "live"),
    "s_funk": _ONE("walkie", "fm", "am"), "s_tempo": _ONE("robust", "normal", "schnell"), "s_duplex": _BOOL,
    # 3.7: eine Ansicht – Funkgerät/Tempo statt Einzelwerten, Live-Leiste im Hauptfenster
    "funk": _ONE("walkie", "fm", "am", "chat", "eigen"), "tempo": _ONE("robust", "normal", "schnell", *(f"Stufe {i}" for i in range(1, 11))), "ton_details": _BOOL,
    "quick_card": _STR(), "quick_in": _STR(), "quick_out": _STR(), "funk_live": _ONE("walkie", "fm", "am", "chat"),
    # 3.8.5: Ton-Datei = Tempo-Stufe + Fehlerschutz; Standard S3 (einmalig übernommen)
    "wav_stufe": _ONE(*range(1, 14)), "wav_cr": _ONE(0, 1, 2, 3), "s3_standard": _BOOL,
    "bund_name": _STR(80),                                           # 3.8.6: zuletzt benutzter gespeicherter Schlüsselbund
    "hinweis_gesehen": _BOOL,                                        # 3.9: Hinweise beim ersten Start bestätigt
    "updates": _ONE("auto", "hinweis", "aus"), "update_geprueft": _NUM(0, 1e11),       # 3.9: Updates
    "sprache": _STR(12),                                             # 3.9: Sprache ("auto", "de", "en", …)
    "ui_modus": _ONE("system", "hell", "dunkel"), "ui_scale": _NUM(0.8, 2.5), "ui_kontrast": _BOOL,   # 3.9: Aussehen
    "explorer_dateien": _BOOL, "explorer_laufwerke": _BOOL,           # 3.9.7: Explorer-Rechtsklick (Windows)
}


def config_dir() -> str:
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "Tropfen")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "tropfen")


def config_path() -> str:
    return os.environ.get("TROPFEN_CONFIG") or os.path.join(config_dir(), CONFIG_NAME)


def clean(d) -> dict:
    """Nur bekannte Schlüssel mit gültigen Werten; Geheimnisse werden grundsätzlich entfernt."""
    if not isinstance(d, dict): return {}
    return {k: v for k, v in d.items() if k in SCHEMA and k not in SECRET_KEYS and SCHEMA[k](v)}


def load_config(path: str = None) -> dict:
    path = path or config_path()
    try:
        if os.path.getsize(path) > MAX_CONFIG_BYTES: return {}
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict) or d.get("version") != CONFIG_VERSION: return {}
    return clean(d.get("werte"))


def save_config(values: dict, path: str = None) -> str:
    path = path or config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = json.dumps({"version": CONFIG_VERSION, "hinweis": "Tropfen-Einstellungen – enthält KEINE Schlüssel.",
                       "werte": clean(values)}, ensure_ascii=False, indent=1).encode("utf-8")
    write_private_file(path, data)
    return path
