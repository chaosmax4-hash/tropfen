"""Übertragungs-Schicht: Voreinstellungen („Funkgerät“ × „Tempo“ im Hauptfenster) und die Direktverbindung.

   Drei Funk-Arten mit je 10 Stufen (Band, Modulation, Coderate – von robust nach schnell, nach nötiger SNR geordnet):
     • walkie – Walkie-Talkie (PMR446/Freenet): Mikrofon/Lautsprecher oder Kabel, ≈ 300–3000 Hz (Profile P0/P1)
     • fm     – FM-Funkgerät über die Datenbuchse oder ein Kabel: ≈ 5 kHz NF-Bandbreite (Profil P2, Einstieg P0)
     • am     – AM (Kurzwelle, CB-AM, Flugfunk): schwankende Pegel, eher wenig SNR (P0/P1, vorsichtig)
     • chat   – (3.8) Sprach-Chat eines Spiels/Discord über ein virtuelles Kabel: Sprach-Codec (Opus u. ä.) verzerrt,
                daher nur robuste Modulationen (bis 16-QAM), P2 nur, wenn der Chat breitbandig überträgt
   Für Ton-Dateien (WAV) gibt es je Funk-Art drei feste Stufen („robust“, „normal“, „schnell“) – ohne Rückkanal kann
   nichts nachgeregelt werden. Die Direktverbindung misst laufend und wählt selbst unter allen 10 Stufen.
   „frei“ (erweiterte Ansicht): jede Einstellung ist erlaubt (wie Tropfen 3.5)."""
from tropfen.audio.ofdm import OFDM_MOD_NAMES, OFDM_RATE_NAMES, ofdm_net_bps

FUNK_ARTEN = {"walkie": "Walkie-Talkie / Handfunk", "fm": "Kabel, Datenbuchse, virtuelles Kabel",
              "am": "Kurzwelle / CB (AM)", "chat": "Sprach-Chat (Spiel, Discord …)"}
FUNK_HINWEIS = {"walkie": "Handfunkgerät über Mikrofon/Lautsprecher oder Kabel (≈ 300–3000 Hz) – bis ≈ 12 kbit/s",
                "fm": "sauberer, breiter Weg: Audiokabel, Datenbuchse eines FM-Funkgeräts oder virtuelles Kabel am PC "
                      "(≈ 5 kHz) – bis ≈ 21 kbit/s",
                "am": "Kurzwelle/CB-AM: Schwund und Störungen – bis ≈ 8 kbit/s",
                "chat": "Sprach-Chat eines Spiels oder Discord (Sprach-Codec): dort Rauschunterdrückung, Echo-Unterdrückung "
                        "und automatische Lautstärke AUSschalten – bis ≈ 7 kbit/s"}
STUFEN_NAMEN = dict(FUNK_ARTEN, frei="frei (alle Einstellungen)")
#                 (Profil, Bit/Symbol, Rate-Index)
FUNK_LEITERN = {
    "walkie": [(1, 1, 0), (0, 1, 1), (0, 2, 0), (0, 2, 2), (0, 4, 0), (0, 4, 2), (0, 6, 1), (0, 6, 2), (0, 8, 1), (0, 8, 2)],
    "fm":     [(0, 1, 1), (0, 2, 0), (2, 2, 0), (2, 2, 2), (2, 4, 0), (2, 4, 2), (2, 6, 1), (2, 6, 2), (2, 8, 1), (2, 8, 2)],
    "am":     [(1, 1, 0), (0, 1, 0), (0, 1, 2), (0, 2, 0), (0, 2, 1), (0, 2, 2), (0, 4, 0), (0, 4, 1), (0, 4, 2), (0, 6, 1)],
    "chat":   [(1, 1, 0), (0, 1, 0), (0, 1, 2), (0, 2, 0), (0, 2, 2), (2, 2, 0), (0, 4, 0), (2, 2, 2), (0, 4, 2), (2, 4, 0)],
}
TEMPI = ("robust", "normal", "schnell")
TEMPO_STUFE = {"walkie": {"robust": 3, "normal": 6, "schnell": 8},          # Stufen 1 … 10
               "fm": {"robust": 4, "normal": 6, "schnell": 8},
               "am": {"robust": 4, "normal": 7, "schnell": 9},
               "chat": {"robust": 3, "normal": 5, "schnell": 7}}
PRESET_OFDM = {"level_db": 0.0, "lead_s": 0.5, "frame_s": 8.0, "max_wav_s": 0.0, "extra_pct": 15.0, "decoder": "sp",
               "spitze": "leistung"}


def funk_leiter(art: str):
    """Die 10 Stufen als Liste {pid, b, ri} – None für „frei“."""
    if art not in FUNK_LEITERN: return None
    return [{"pid": p, "b": b, "ri": ri} for p, b, ri in FUNK_LEITERN[art]]


def funk_erlaubt(art: str):
    """Menge der erlaubten (Profil, Bit/Symbol, Rate-Index) – None = alles erlaubt."""
    return set(FUNK_LEITERN[art]) if art in FUNK_LEITERN else None


def funk_profile(art: str):
    """Bänder (Profile), die eine Funk-Art benutzt (für die Proben der Direktverbindung)."""
    return sorted({p for p, _b, _r in FUNK_LEITERN[art]}) if art in FUNK_LEITERN else [0, 1, 2]


def preset_ofdm(art: str, tempo: str) -> dict:
    """Vollständige OFDM-Einstellungen für eine Ton-Datei („Funkgerät“ × „Tempo“)."""
    if art not in FUNK_LEITERN or tempo not in TEMPI: raise ValueError("Unbekannte Funk-Art oder Stufe.")
    p, b, ri = FUNK_LEITERN[art][TEMPO_STUFE[art][tempo] - 1]
    return dict(PRESET_OFDM, pid=p, b=b, ri=ri)


def stufe_text(pid: int, b: int, ri: int) -> str:
    from tropfen.i18n import zahl
    return f"{OFDM_MOD_NAMES[b]} {OFDM_RATE_NAMES[ri]} · P{pid} · {zahl(ofdm_net_bps(pid, b, ri) / 1000)} kbit/s"


def preset_text(art: str, tempo: str) -> str:
    o = preset_ofdm(art, tempo)
    return f"Stufe {TEMPO_STUFE[art][tempo]} von 10: " + stufe_text(o["pid"], o["b"], o["ri"])


# (3.8) Tempo von Hand auch für Ton-Dateien: neben robust/normal/schnell jede der 10 Stufen
TEMPO_STUFEN = tuple(f"Stufe {i}" for i in range(1, 11))
TEMPO_WAHL = TEMPI + TEMPO_STUFEN


def tempo_mode(art: str, tempo: str):
    """(Band, Bit/Symbol, Rate-Index) für Funk-Art × Tempo („robust“ … oder „Stufe 1“ … „Stufe 10“) – sonst None."""
    if art not in FUNK_LEITERN: return None
    if tempo in TEMPI:
        o = preset_ofdm(art, tempo); return (o["pid"], o["b"], o["ri"])
    if tempo in TEMPO_STUFEN:
        return FUNK_LEITERN[art][TEMPO_STUFEN.index(tempo)]
    return None


def tempo_text(art: str, tempo: str) -> str:
    if tempo in TEMPI: return preset_text(art, tempo)
    p, b, ri = tempo_mode(art, tempo)
    return f"{tempo} von 10: " + stufe_text(p, b, ri)


# (3.8.5) EINE Tempo-Leiter für Hand-Einstellungen (Live und Ton-Dateien) – Band × Modulation, nach Tempo geordnet;
# die Coderate (Fehlerschutz 1/2 … 5/6) wählt man getrennt daneben. Stufe 13 mit 5/6 = 29,7 kbit/s.
HAND_STUFEN = [(1, 1), (0, 1), (2, 1), (0, 2), (2, 2), (0, 4), (0, 6), (2, 4), (0, 8), (0, 10), (2, 6), (2, 8), (2, 10)]
BAND_NAMEN = {0: "schmal", 1: "sehr schmal", 2: "breit"}
CR_NAMEN = OFDM_RATE_NAMES                                  # 1/2, 2/3, 3/4, 5/6, 1/3


def hand_text(k: int, ri: int) -> str:
    """„Stufe k: 16-QAM · breit · 7,1 kbit/s“ (Tempo bei Coderate ri). Der Wert bleibt deutsch (das Programm liest die
       Stufe daraus); die Oberfläche zeigt ihn übersetzt. Nur das Dezimalzeichen folgt der Sprache (Englisch: 7.1)."""
    from tropfen.i18n import zahl
    p, b = HAND_STUFEN[k - 1]
    return f"Stufe {k}: {OFDM_MOD_NAMES[b]} · {BAND_NAMEN[p]} · {zahl(ofdm_net_bps(p, b, ri) / 1000)} kbit/s"


def hand_mode(k: int, ri: int):
    p, b = HAND_STUFEN[k - 1]
    return (p, b, ri)
