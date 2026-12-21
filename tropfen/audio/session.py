"""Übertragungs-Schicht: Funk-Sitzungen – lange Nachrichten, Dateien und Schlüsselbunde über VIELE OFDM-Rahmen.

   Die Nutzlast wird in K Quellpakete geteilt (je ein Rahmen von etwa „Rahmenlänge“ Sekunden), dazu kommen
   Zusatzpakete aus dem Fountain-Code. Jeder Rahmen trägt ein Sitzungspaket (Rahmentyp 5):
       "TF" | Version 1 | Inhaltstyp | Sitzung 8 | Gesamtlänge 4 | K 2 | T 3 | Paketnummer 3 | T Datenbytes
   Die Rahmen werden auf eine oder mehrere WAV-Dateien (bzw. Sendungen) verteilt, jede höchstens „WAV max.“
   Sekunden lang – gegen die Sendezeitbegrenzung (TOT) der Funkgeräte. Der Empfänger sammelt die Pakete aus
   beliebig vielen Aufnahmen und setzt die Nutzlast zusammen, sobald genug da sind."""
import math, os, struct, time

from tropfen import resources
from tropfen.deps import np, _need_numpy
from tropfen.audio.fountain import FountainDecoder, encode_symbol
from tropfen.audio.ofdm import (LDPC_N, OFDM_RATES, PTYPE_FOUNTAIN, _frame_dims, _prof_geom, ofdm_frame_seconds,
                                ofdm_tx_frames)

SESSION_MAGIC = b"TF"
SESSION_VERSION = 1
SESSION_HEAD = 24
ITYPE_RAW, ITYPE_TEXT, ITYPE_BUNDLE, ITYPE_FILE = 1, 2, 3, 8
ITYPE_NAMES = {1: "Stufe-2/3-Nachricht", 2: "Stufe-1-Text", 3: "Schlüsselbund", 8: "Datei"}


def pack_packet(itype: int, sid: bytes, total: int, K: int, T: int, esi: int, data: bytes) -> bytes:
    return (SESSION_MAGIC + bytes([SESSION_VERSION, itype]) + sid + struct.pack(">IH", total, K)
            + T.to_bytes(3, "big") + esi.to_bytes(3, "big") + data)


def unpack_packet(p: bytes) -> dict:
    """Prüft ein Sitzungspaket streng (fremde/kaputte Daten -> ValueError)."""
    if len(p) < SESSION_HEAD or p[:2] != SESSION_MAGIC or p[2] != SESSION_VERSION:
        raise ValueError("Sitzungspaket: unbekanntes Format")
    itype, sid = p[3], p[4:12]
    total, K = struct.unpack(">IH", p[12:18])
    T = int.from_bytes(p[18:21], "big"); esi = int.from_bytes(p[21:24], "big")
    if itype not in ITYPE_NAMES or not 1 <= K <= resources.MAX_FOUNTAIN_K or T < 1 or len(p) != SESSION_HEAD + T:
        raise ValueError("Sitzungspaket: ungültige Kopfdaten")
    if total > K * T or total > resources.MAX_SESSION_BYTES or (K - 1) * T >= max(total, 1) and K > 1:
        raise ValueError("Sitzungspaket: Längenangaben widersprüchlich")
    return dict(itype=itype, sid=sid, total=total, K=K, T=T, esi=esi, data=p[SESSION_HEAD:])


def frame_capacity(pid: int, b: int, ri: int, frame_s: float) -> int:
    """Nutzbytes je Sitzungsrahmen, so dass ein Rahmen etwa frame_s Sekunden dauert (ganze Codewörter)."""
    fs, N, cp, _klo, _khi, _Nc = _prof_geom(pid)
    n, d = OFDM_RATES[ri]; k = LDPC_N * n // d
    per_cw = ofdm_frame_seconds(pid, b, ri, k * 3 // 8) - ofdm_frame_seconds(pid, b, ri, k * 2 // 8)
    ncw = max(1, int(round(max(frame_s - 0.25, 0.5) / max(per_cw, 1e-3))))
    return ncw * k // 8 - 4 - SESSION_HEAD


class OutSession:
    """Sendeseite einer Sitzung: kennt die Quellpakete und erzeugt beliebig viele weitere Pakete (Nachschub)."""

    def __init__(self, payload: bytes, itype: int, pid: int, b: int, ri: int, frame_s: float = 12.0,
                 spitze: str = "leistung"):
        _need_numpy()
        if not payload: raise ValueError("Sitzung: leere Nutzlast")
        if len(payload) > resources.MAX_SESSION_BYTES:
            raise ValueError(f"Sitzung: zu groß ({len(payload) >> 10} KiB, Grenze {resources.MAX_SESSION_BYTES >> 20} MiB) – "
                             "über Funk wären das Stunden. Große Dateien besser als .trpf-Datei weitergeben.")
        self.payload, self.itype, self.pid, self.b, self.ri, self.spitze = payload, itype, pid, b, ri, spitze
        cap = frame_capacity(pid, b, ri, frame_s)
        K = max(1, math.ceil(len(payload) / cap))
        if K > resources.MAX_FOUNTAIN_K:
            K = resources.MAX_FOUNTAIN_K                       # größere Rahmen statt mehr Pakete
        T = math.ceil(len(payload) / K)
        self.K, self.T = K, T
        self.sid = os.urandom(8)
        buf = np.zeros(K * T, dtype=np.uint8); buf[:len(payload)] = np.frombuffer(payload, dtype=np.uint8)
        self.source = buf.reshape(K, T)
        self.next_esi = K
        self.created = time.time()

    def packet(self, esi: int) -> bytes:
        return pack_packet(self.itype, self.sid, len(self.payload), self.K, self.T, esi,
                           encode_symbol(self.source, self.sid, esi))

    def first_batch(self, extra_pct: float) -> list:
        """Paketnummern der ersten Sendung: alle Quellpakete + extra_pct % Zusatzpakete (mind. 1, wenn > 0)."""
        n_extra = 0 if extra_pct <= 0 else max(1, math.ceil(self.K * extra_pct / 100.0))
        return list(range(self.K)) + self.more(n_extra)

    def more(self, n: int) -> list:
        esis = list(range(self.next_esi, self.next_esi + max(0, n)))
        self.next_esi += max(0, n)
        return esis

    def frame_seconds(self) -> float:
        return ofdm_frame_seconds(self.pid, self.b, self.ri, SESSION_HEAD + self.T)

    def signals(self, esis, fs_out: int, lead_s: float, level_db: float, max_wav_s: float = 0.0,
                first_lead_s=None, first_extra_s: float = 0.0):
        """Audiosignale (eins je WAV/Sendung). max_wav_s > 0: höchstens so lange (mind. ein Rahmen je Sendung).
           first_lead_s: abweichender Vorlauf der ersten Sendung (z. B. 0, wenn ein Steuerrahmen davor kommt);
           first_extra_s: so viel Zeit der ersten Sendung ist schon belegt (der vorangestellte Steuerrahmen)."""
        per = self.frame_seconds()
        if max_wav_s and max_wav_s > 0:
            lead0 = lead_s if first_lead_s is None else first_lead_s
            n_first = max(1, int((max_wav_s - lead0 - first_extra_s - 0.15) // per))
            n_per = max(1, int((max_wav_s - lead_s - 0.15) // per))
        else:
            n_first = n_per = max(1, len(esis))
        groups = [esis[:n_first]] + [esis[i:i + n_per] for i in range(n_first, len(esis), n_per)]
        out = []
        for gi, g in enumerate(groups):
            resources.stage(f"sess-tx{gi}", f"Sitzung: Sendung {gi + 1} von {len(groups)} erzeugen",
                            0.15 * len(g) + 0.2)
            lead = first_lead_s if gi == 0 and first_lead_s is not None else lead_s
            out.append(ofdm_tx_frames([(self.packet(e), PTYPE_FOUNTAIN) for e in g], self.pid, self.b, self.ri,
                                      fs_out, lead, level_db, spitze=self.spitze))
        return out


class SessionCollector:
    """Empfangsseite: sammelt Sitzungspakete aus beliebig vielen Aufnahmen; fertige Sitzungen liefern die Nutzlast."""

    def __init__(self):
        self.sessions = {}            # sid -> dict(dec, itype, total, K, T, first, last, done)

    def add(self, packet: bytes):
        """Rückgabe (fertig?, Sitzungs-Info-dict). Fremde/kaputte Pakete -> ValueError."""
        p = unpack_packet(packet)
        st = self.sessions.get(p["sid"])
        if st is None:
            st = dict(dec=FountainDecoder(p["K"], p["T"], p["sid"]), itype=p["itype"], total=p["total"], K=p["K"],
                      T=p["T"], first=time.time(), sid=p["sid"])
            self.sessions[p["sid"]] = st
        elif (st["K"], st["T"], st["total"], st["itype"]) != (p["K"], p["T"], p["total"], p["itype"]):
            raise ValueError("Sitzungspaket widerspricht früheren Paketen derselben Sitzung")
        st["last"] = time.time()
        done = st["dec"].add(p["esi"], p["data"])
        return done, st

    def payload(self, st) -> bytes:
        return st["dec"].result[:st["total"]]

    def status(self):
        """[(Sitzung-Kennung, Inhaltstyp, vorhanden, benötigt, fertig)]"""
        return [(sid.hex()[:8], ITYPE_NAMES.get(st["itype"], "?"), st["dec"].have, st["K"], st["dec"].result is not None)
                for sid, st in self.sessions.items()]

    def missing_text(self, st) -> str:
        """Stand einer unvollständigen Sitzung (in der Sprache der Oberfläche)."""
        from tropfen.i18n import t as _t
        n = st["dec"].missing()
        return _t(f"Sitzung {st['sid'].hex()[:8]} ({_t(ITYPE_NAMES.get(st['itype'], '?'))}): {st['dec'].have} von {st['K']} "
                  f"nötigen Paketen – es fehlen noch {n}. Weitere Aufnahmen laden oder beim Absender Nachschub anfordern.")
