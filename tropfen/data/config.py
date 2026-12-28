"""Daten-Schicht: Einstellungen merken (NUR Unkritisches: Audio, OFDM, Sitzung, Live-Geräte, Ordner, Fenster).

   Geheimnisse (Master S1/S2/S3, Zusatzschlüssel) werden NIE hier gespeichert – dafür gibt es den Schlüsselbund.
   Ort: Windows %APPDATA%\\Tropfen\\einstellungen.json, sonst ~/.config/tropfen/einstellungen.json (bzw.
   $XDG_CONFIG_HOME). Kaputte oder fremde Einträge werden still verworfen (Standardwerte)."""
import json, math, os, sys

from tropfen.data import reise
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
# (3.9.7, Grok C-03) Anzahl der Coderaten = len(audio.ofdm.OFDM_RATES) = len(gui.app.WAV_CR) – tests/test_grok397.py
# prüft das. Vorher standen hier 0…3: die robusteste Rate 1/3 (Index 4) fiel beim Speichern weg – und mit ihr alle
# anderen OFDM-Einstellungen, weil die Oberfläche sie nur gemeinsam übernahm.
CODERATEN = 5
SCHEMA = {
    "sr": _NUM(8000, 384000), "bps": _NUM(1, 100000), "f0": _NUM(1, 100000), "f1": _NUM(1, 100000),
    "audio_mode": _ONE("bfsk", "ofdm"), "auto_fix": _BOOL, "until": _ONE(1, 2, 3), "out_fmt": _ONE("text", "bin", "wav"),
    "ofdm_pid": _ONE(0, 1, 2), "ofdm_b": _ONE(1, 2, 4, 6, 8, 10), "ofdm_ri": _ONE(*range(CODERATEN)),
    "ofdm_level_db": _NUM(-40, 0), "ofdm_lead_s": _NUM(0, 10), "frame_s": _NUM(2, 120), "max_wav_s": _NUM(0, 3600),
    "extra_pct": _NUM(0, 200), "decoder": _ONE("sp", "layered"), "spitze": _ONE("leistung", "sauber"),
    "live_in": _STR(), "live_out": _STR(), "live_fs": _NUM(8000, 384000), "ptt_mode": _ONE("vox", "rts", "dtr", "rigctld"),
    "ptt_port": _STR(), "ptt_invert": _BOOL, "ptt_pre_s": _NUM(0, 5), "ptt_post_s": _NUM(0, 5), "guard_s": _NUM(0.2, 10),
    "auto_reply": _BOOL, "live_probe": _BOOL, "live_max_tx_s": _NUM(0, 3600),
    "last_dir": _STR(1000), "geometry": _STR(40), "lw_geometry": _STR(40),           # Fenstergröße und -lage (gui/mass.py); Dateien gehen
                                                                     # immer durch S1, S2 und S3 – dafür ist nichts zu speichern
    "datei_schutz": _ONE(0, 1, 2, 3, 4, 5),                          # Fehlerschutz neuer .trpf-Dateien (core/fehlerschutz.py), 0 = aus
    "datei_teile": _ONE(0, 18, 20, 50, 100, 1000, 4000),             # neue .trpf-Dateien in Teile dieser Größe (MB) aufteilen (core/teile.py), 0 = nein
    "datei_fuellen": _BOOL,                                          # 3.9.7: Größe neuer .trpf-Dateien verbergen (core/filecrypt.py)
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
    "wav_stufe": _ONE(*range(1, 14)), "wav_cr": _ONE(*range(CODERATEN)), "s3_standard": _BOOL, "ofdm_standard": _BOOL,
    "bund_name": _STR(80),                                           # 3.8.6: zuletzt benutzter gespeicherter Schlüsselbund
    "hinweis_gesehen": _BOOL,                                        # 3.9: Hinweise beim ersten Start bestätigt
    "updates": _ONE("auto", "hinweis", "aus"), "update_geprueft": _NUM(0, 1e11),       # 3.9: Updates
    "schutz_gefragt": _BOOL,                                  # (3.9.7) einmal gefragt: Schlüsselbunde auf dem Gerät verschlüsseln?
    "update_paket": _STR(80),                                 # (3.9.7) zuletzt eingespieltes Paket gleicher Nummer: „sha256 Anzahl“
    "sprache": _STR(12),                                             # 3.9: Sprache ("auto", "de", "en", …)
    "ui_modus": _ONE("system", "hell", "dunkel"), "ui_scale": _NUM(0.8, 2.5), "ui_kontrast": _BOOL,   # 3.9: Aussehen
    "explorer_dateien": _BOOL, "explorer_laufwerke": _BOOL,           # 3.9.7: Explorer-Rechtsklick (Windows)
    "unterschreiben": _BOOL,                                         # 3.9.7: Nachrichten und Dateien unterschreiben, sobald es eine Unterschrift gibt
    "zusatz_schichten": lambda v: isinstance(v, int) and 0 <= v <= 2,         # 3.9.7: Zusatz-Schichten über S3, 0 = ohne, 1 = vier, 2 = neun (core/zusatz.py); früher True/False
    "ablage_leeren": _ONE(0, 20, 40, 120),                           # 3.9.7: kopierte Texte und Schlüssel nach n s löschen (gui/ablage.py)
    "kein_foto": _BOOL,                                              # 3.9.7: Fenster mit Schlüsseln fehlen auf Bildschirmfotos (gui/wache.py)
    "sperren_nach": _ONE(0, 2, 5, 10, 30, 60), "sperren_bildschirm": _BOOL, "sperren_laufwerke": _BOOL,       # 3.9.7: von selbst sperren
    "lw_sperren_nach": _ONE(0, 2, 5, 10, 30, 60), "lw_sperren_bildschirm": _BOOL,       # 3.9.7: dasselbe für offene Laufwerke (gui/lwschutz.py)
    "stand": _NUM(0, 1e11), "protokoll": _BOOL, "protokoll_dateien": _BOOL,                   # 3.9.7: mitschreiben, was geschah (data/protokoll.py), nur mit „Schützen…“
    "einfach": _BOOL,                                                 # 3.9.7: einfache Ansicht – nur Nachrichten, Dateien, Laufwerke und Schlüsselbunde (gui/bausteine.py Ansicht)
    "leiste": _BOOL, "leiste_bleiben": _BOOL, "sperr_taste": _STR(12), "kopiert_taste": _STR(12),   # 3.9.7: Symbol neben der Uhr, dort weiterlaufen, Tasten von überall (data/ueberall.py)
    "schluessel_zeigen": _BOOL,                                       # 3.9.7: Schlüssel im Klartext oder als Punkte
}


def config_dir() -> str:
    return reise.ordner() or benutzer_dir()


def benutzer_dir() -> str:
    """Einstellungsordner im Benutzerordner (ohne Reisemodus)."""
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


def _fremde_werte(path: str) -> dict:
    """(3.9.7, Grok C-16) Einträge, die DIESE Version nicht kennt (z. B. von einer neueren Tropfen-Version auf demselben
       Gerät), bleiben beim Speichern unverändert erhalten – früher löschte eine ältere Version sie. Geheimnisse nie."""
    try:
        if os.path.getsize(path) > MAX_CONFIG_BYTES: return {}
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    w = d.get("werte") if isinstance(d, dict) and d.get("version") == CONFIG_VERSION else None
    if not isinstance(w, dict): return {}
    return {k: v for k, v in w.items() if isinstance(k, str) and k not in SCHEMA and k not in SECRET_KEYS
            and not any(t in k.lower() for t in ("master", "passwort", "password", "geheim", "secret", "schluessel_text"))}


def save_config(values: dict, path: str = None) -> str:
    path = path or config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    werte = dict(_fremde_werte(path), **clean(values))

    def bytes_(w):
        return json.dumps({"version": CONFIG_VERSION, "hinweis": "Tropfen-Einstellungen – enthält KEINE Schlüssel.",
                           "werte": w}, ensure_ascii=False, indent=1).encode("utf-8")
    data = bytes_(werte)
    if len(data) > MAX_CONFIG_BYTES:                       # nie größer als lesbar: dann nur die eigenen Werte
        data = bytes_(clean(values))
    write_private_file(path, data)
    return path
