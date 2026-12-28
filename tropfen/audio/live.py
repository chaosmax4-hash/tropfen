"""Übertragungs-Schicht: Live-Funk – direkt über die Soundkarte senden (Sendetaste über die serielle Schnittstelle
   oder VOX) und laufend empfangen; dazu Auto-Rate und automatische Bestätigung:

       Absender A                                   Empfänger B („automatisch antworten“ an)
       Ruf + Probe (Testrahmen P0/P1/P2)  ───────►  misst die Strecke A→B
                                          ◄───────  Bericht: schnellste sichere Einstellung
       Daten-Ankündigung + Sitzungsrahmen ───────►  sammelt Pakete (Fountain-Code)
                                          ◄───────  OK  – oder Nachschub: „es fehlen n Pakete“
       Zusatzpakete                       ───────►  …bis OK (höchstens einige Runden)

   Aufbau: StreamReceiver (laufende Aufnahme -> vollständige Rahmen), LiveEngine (Protokoll, ohne Geräte – deshalb
   mit simulierter Funkstrecke testbar), LiveSender (Ablauf beim Absender), LiveRunner (sounddevice + PTT, Thread).
   numpy, sounddevice und pyserial sind optional und werden erst bei Bedarf geladen."""
import collections, math, os, queue, random, threading, time
from tropfen.i18n import Text, anzeige, t as _t, zahl

from tropfen import deps
from tropfen.deps import np, SOUNDDEVICE_HINT, SERIAL_HINT
from tropfen.errors import OFDMError
from tropfen.audio.ofdm import PTYPE_CTRL, PTYPE_FOUNTAIN, PTYPE_LINK, PTYPE_TEST, ofdm_frame_seconds, ofdm_rx, ofdm_scan
from tropfen.audio.channeltest import (TEST_PLAN, _test_payload, ctrl_signal, ofdm_recommend, ofdm_test_rx,
                                       ofdm_test_tx, parse_ctrl, report_from, report_rec)
from tropfen.audio.session import ITYPE_NAMES, OutSession, SessionCollector
from tropfen.audio.presets import stufe_text

PROBE_TIDS = (0, 2, 3, 6)         # Auto-Rate-Probe: P0 bei 0 und −12 dB (rauschbegrenzt?), P1 und P2 bei 0 dB
ROBUST_MODE = (0, 2, 0)           # P0, QPSK 1/2 – so werden auch die Steuerrahmen gesendet
LIVE_FS = (48000, 44100, 32000, 24000, 16000)


def probe_seconds(tids=PROBE_TIDS) -> float:
    return sum(ofdm_frame_seconds(TEST_PLAN[t][0], 2, 0, len(_test_payload(TEST_PLAN[t][0]))) for t in tids)


# ---------- Laufender Empfang ----------
class StreamReceiver:
    """Puffert eine laufende Aufnahme und decodiert jeden Rahmen, sobald er vollständig da ist. Ausgewertetes wird
       verworfen (der Speicher bleibt klein). Testrahmen werden gemessen statt decodiert."""

    def __init__(self, fs: int, decoder: str = "sp", max_frame_s: float = 300.0):
        deps._need_numpy()
        self.fs, self.decoder, self.max_frame_s = int(fs), decoder, float(max_frame_s)
        self.buf = np.zeros(0, dtype=np.float32); self.chunks = []
        self.base = 0              # absolute Sample-Nummer von buf[0]
        self.cursor = 0            # bis hierher ist alles ausgewertet
        self.total = 0             # insgesamt empfangene Samples (= Uhr)
        self.mute_until = 0; self.pending_end = None
        self.levels = collections.deque()  # (Sample-Nummer, Leistung in dB) je Block – für die Belegt-Erkennung

    def now(self) -> float:
        return self.total / self.fs

    def feed(self, block):
        block = np.asarray(block, dtype=np.float32).reshape(-1)
        if not block.size: return
        muted = self.mute_until > self.total
        if muted:                                             # eigene Sendung: Eingang verwerfen (Halbduplex)
            k = min(len(block), self.mute_until - self.total); block = block.copy(); block[:k] = 0.0
        else:
            p = float(np.mean(block.astype(np.float64) ** 2))
            self.levels.append((self.total, 10 * math.log10(p + 1e-14)))
            while self.levels and self.levels[0][0] < self.total - 30 * self.fs: self.levels.popleft()
        self.chunks.append(block); self.total += len(block)

    def mute(self, seconds: float):
        self.mute_until = max(self.mute_until, self.total + int(seconds * self.fs))

    def busy(self) -> bool:
        """Läuft gerade ein Rahmen ein (Kopf gelesen, Ende noch nicht da)? Dann nicht dazwischen senden."""
        return self.pending_end is not None and self.total < self.pending_end

    def carrier(self) -> bool:
        """Ist gerade etwas auf dem Kanal (Pegel der letzten 0,3 s deutlich über dem Grundrauschen der letzten 30 s)?
           Mit Rauschsperre zuverlässig; bei offener Rauschsperre wirkungslos (dann zählt nur busy())."""
        lv = [l for s, l in self.levels if s >= self.total - int(0.3 * self.fs)]
        if len(self.levels) < 20 or not lv: return False
        floor = float(np.percentile([l for _s, l in self.levels], 10))
        now = 10 * math.log10(np.mean([10 ** (l / 10) for l in lv]))
        return now > floor + 10.0 and now > -55.0

    def channel_busy(self) -> bool:
        return self.busy() or self.carrier()

    def level_db(self) -> float:
        """Eingangspegel der letzten 0,3 s in dBFS (für die Pegelanzeige)."""
        n = int(0.3 * self.fs); parts, have = [], 0
        for c in reversed(self.chunks + [self.buf]):
            parts.append(c[-(n - have):]); have += len(parts[-1])
            if have >= n: break
        tail = np.concatenate(parts[::-1]) if parts else np.zeros(0)
        r = float(np.sqrt(np.mean(tail.astype(np.float64) ** 2))) if tail.size else 0.0
        return 20 * math.log10(max(r, 1e-6))

    def poll(self) -> list:
        """Neue vollständige Rahmen auswerten. Rückgabe: Liste von dicts (wie ofdm_rx, Zeiten absolut in Sekunden;
           Testrahmen mit "test", Fehler mit "error")."""
        fs, end = self.fs, self.total
        if self.pending_end is not None and end < self.pending_end: return []
        if end - self.cursor < int(0.4 * fs): return []
        if self.chunks:
            self.buf = np.concatenate([self.buf] + self.chunks); self.chunks = []
        a = max(self.base, self.cursor - int(0.3 * fs))
        heads = ofdm_scan(self.buf[a - self.base:], fs)
        out = []
        new_cursor = max(self.cursor, end - int(0.8 * fs))      # Überlappung: ein gerade beginnender Rahmen
        self.pending_end = None
        for h in heads:
            s_abs = a + int(h["t_start"] * fs); e_abs = a + int(math.ceil(h["t_end"] * fs))
            if e_abs <= self.cursor + int(0.05 * fs): continue   # schon ausgewertet
            item = dict(t_start=s_abs / fs, t_end=e_abs / fs, hdr=h["hdr"], pid=h["pid"])
            if (e_abs - s_abs) / fs > self.max_frame_s:
                item["error"] = (f"Rahmen zu lang für den Live-Empfang ({(e_abs - s_abs) / fs:.0f} s) – die Sendung als "
                                 "WAV aufnehmen und mit „Laden…“ auswerten.")
                out.append(item); new_cursor = max(new_cursor, s_abs + int(0.1 * fs)); continue
            if e_abs + int(0.15 * fs) > end:                     # noch nicht vollständig -> darauf warten
                new_cursor = max(self.cursor, s_abs - int(0.25 * fs))
                self.pending_end = e_abs + int(0.15 * fs)
                break
            lo = max(self.base, s_abs - int(0.3 * fs)); hi = min(end, e_abs + int(0.15 * fs))
            region = self.buf[lo - self.base:hi - self.base].astype(np.float64)
            try:
                if h["hdr"]["ptype"] == PTYPE_TEST:
                    item["test"] = ofdm_test_rx(region, fs)
                else:
                    r = ofdm_rx(region, fs, self.decoder)
                    r.pop("t_start", None); r.pop("t_end", None); item.update(r)
            except (ValueError, OFDMError) as e:
                item["error"] = str(e)
            out.append(item)
            new_cursor = max(new_cursor, e_abs)
        self.cursor = new_cursor
        drop = (self.cursor - int(1.0 * fs)) - self.base
        if drop > 0:
            self.buf = self.buf[drop:]; self.base += drop
        return out


# ---------- Protokoll-Kern (ohne Geräte) ----------
class LiveEngine:
    """Bekommt Audio (feed) und liefert Ereignisse (step) und Sendeaufträge (self.tx). Zeit = Aufnahmezeit in s.
       Ereignisse: ("log", Text), ("nachricht", Rahmen-dict), ("sitzung", dict(itype, payload, sid, …)),
       ("sitzung_teil", Text), ("test", Rahmen-dict), ("steuer", dict), ("fehler", dict mit "error")."""

    def __init__(self, fs: int = 48000, decoder: str = "sp", lead_s: float = 0.5, level_db: float = 0.0,
                 guard_s: float = 1.0, max_frame_s: float = 300.0):
        self.fs = int(fs)
        self.rx = StreamReceiver(fs, decoder, max_frame_s)
        self.collector = SessionCollector()
        self.lead_s, self.level_db, self.guard_s = lead_s, level_db, guard_s
        self.auto_reply = False
        self.sender = None
        self.tx = []                 # [(Signal, Beschreibung)] – wartet aufs Senden
        self.events = []
        self.probe = None            # Antwortseite: laufende Probe
        self.incoming = {}           # Antwortseite: Sitzungen sid_hex -> Zustand

    def now(self) -> float:
        return self.rx.now()

    def feed(self, block):
        self.rx.feed(block)

    def send(self, signal, what: str):
        self.tx.append((signal, what))

    def log(self, text: str):
        self.events.append(("log", _t(text)))                # (38) in der gewählten Sprache

    def _jitter(self) -> float:
        """(50) einer→viele: jeder Empfänger antwortet etwas versetzt (0 … 1,75 s), damit sich Antworten nicht überlagern."""
        st = getattr(self, "station", None)
        if st is None: st = self.station = os.urandom(2).hex()
        return (int(st, 16) % 8) * 0.25

    def idle(self, t: float, after: float) -> bool:
        return t >= after + self.guard_s and not self.rx.channel_busy()

    def channel_busy(self) -> bool:
        return self.rx.channel_busy()

    def start_sender(self, sender):
        self.sender = sender
        sender.start()

    def step(self) -> list:
        for it in self.rx.poll():
            self._handle(it)
        t = self.now()
        if self.sender is not None:
            self.sender.tick(t)
        if self.auto_reply:
            self._responder_tick(t)
        out, self.events = self.events, []
        return out

    # ----- Empfang -----
    def _handle(self, it):
        if "error" in it:
            self.events.append(("fehler", it)); return
        if "test" in it:
            self.events.append(("test", it)); self._probe_add(it); return
        pt = it["ptype"]
        if pt == PTYPE_CTRL:
            try:
                obj = parse_ctrl(it["payload"])
            except ValueError as e:
                self.events.append(("fehler", dict(it, error=str(e)))); return
            self.events.append(("steuer", obj))
            if self.sender is not None: self.sender.on_ctrl(obj, it["t_end"])
            if self.auto_reply: self._responder_ctrl(obj, it)
        elif pt == PTYPE_FOUNTAIN:
            try:
                done, st = self.collector.add(it["payload"])
            except ValueError as e:
                self.events.append(("fehler", dict(it, error=str(e)))); return
            sid = st["sid"].hex()
            inc = self.incoming.setdefault(sid, dict(end=None, last_end=0.0, done=False, replied=False))
            inc["last_end"] = max(inc["last_end"], it["t_end"])
            if done:
                if inc["done"]: inc["replied"] = False          # Absender sendet weiter: OK ging wohl verloren
                else:
                    inc["done"] = True; inc["replied"] = False
                    self.events.append(("sitzung", dict(itype=st["itype"], payload=self.collector.payload(st), sid=sid,
                                                        pakete=st["dec"].have, K=st["K"], info=it)))
            else:
                self.events.append(("sitzung_teil", self.collector.missing_text(st)))
        elif pt == PTYPE_LINK:
            return                       # Rahmen einer Direktverbindung: liest nur die LinkEngine (audio/link.py)
        else:
            self.events.append(("nachricht", it))

    # ----- Antwortseite („automatisch antworten“) -----
    def _send_ctrl(self, obj: dict, what: str):
        self.send(ctrl_signal(obj, self.fs, self.lead_s, self.level_db), what)

    def _responder_ctrl(self, obj, it):
        if obj["typ"] == "ruf":
            tids = [t for t in obj.get("probe", []) if isinstance(t, int) and not isinstance(t, bool)
                    and 0 <= t < len(TEST_PLAN)][:len(TEST_PLAN)]
            self.probe = dict(sid=str(obj.get("sid", ""))[:32], tids=set(tids), meas={}, last_end=it["t_end"],
                              deadline=it["t_end"] + probe_seconds(tids) + 2.5)
            self.log(f"Ruf empfangen – messe die Probe ({len(tids)} Testrahmen).")
        elif obj["typ"] == "daten":
            sid = str(obj.get("sid", ""))[:32]
            dauer = obj.get("dauer")
            if not (isinstance(dauer, (int, float)) and not isinstance(dauer, bool) and 0 <= dauer < 3600): return
            inc = self.incoming.setdefault(sid, dict(end=None, last_end=0.0, done=False, replied=False))
            inc["end"] = it["t_end"] + float(dauer); inc["last_end"] = max(inc["last_end"], it["t_end"])
            inc["replied"] = False

    def _probe_add(self, it):
        p = self.probe
        if not p: return
        for tidx, m in it["test"]["frames"].items():
            if tidx in p["tids"]: p["meas"][tidx] = m
        p["last_end"] = max(p["last_end"], it["t_end"])

    def _responder_tick(self, t):
        p = self.probe
        if p is not None and not self.rx.channel_busy() and (
                (set(p["meas"]) >= p["tids"] and self.idle(t, p["last_end"])) or t > p["deadline"]):
            self.probe = None
            meas = {"frames": p["meas"], "clipped": 0.0, "fs": self.fs}
            if p["meas"]:
                rep = report_from(meas, ofdm_recommend(meas))
            else:
                rep = {"typ": "bericht", "v": 1, "empf": None, "zeilen": [], "margin": 2.0, "fluct": 0.0}
            rep["sid"] = p["sid"]
            r = report_rec(rep)
            if r: self.log(f"Tempo-Messung beantwortet: {stufe_text(r['pid'], r['b'], r['ri'])} empfohlen.")
            else: self.log("Tempo-Messung beantwortet: keine Einstellung ist sicher.")
            self._send_ctrl(rep, "Antwort: Bericht zur Probe")
        for sid, inc in self.incoming.items():
            if inc["replied"]: continue
            ref = max(inc["end"] or 0.0, inc["last_end"])
            if inc["done"]:
                if self.idle(t, ref + self._jitter()):            # (50) mehrere Empfänger: versetzt antworten
                    inc["replied"] = True; self._send_ctrl({"typ": "ok", "sid": sid, "von": self.station}, "Antwort: OK (vollständig)")
            elif t >= ref + self._jitter() + (self.guard_s + 1.0 if inc["end"] is not None else 3.0) and not self.rx.channel_busy():
                sess = next((s for s in self.collector.sessions.values() if s["sid"].hex() == sid), None)
                fehlen = sess["dec"].missing() if sess else -1
                inc["replied"] = True
                if fehlen >= 0: self.log(f"Nachschub angefordert: es fehlen {fehlen} Pakete.")
                else: self.log("Nachschub angefordert: es fehlen alle Pakete.")
                self._send_ctrl({"typ": "nachschub", "sid": sid, "fehlen": fehlen, "von": self.station}, "Antwort: Nachschub anfordern")


# ---------- Absenderseite ----------
class LiveSender:
    """Ablauf beim Absender. probe=True (Auto-Rate): Probe -> Bericht -> Daten mit der empfohlenen Einstellung;
       probe=False: sofort mit `mode` = (Profil, Bit/Symbol, Rate-Index). Danach OK abwarten, sonst Nachschub."""

    def __init__(self, eng: LiveEngine, payload: bytes, itype: int, mode=None, probe: bool = True,
                 extra_pct: float = 10.0, frame_s: float = 8.0, max_rounds: int = 4, timeout_s: float = 10.0,
                 max_wav_s: float = 0.0, confirm: bool = True):
        if not probe and mode is None: raise ValueError("Live-Senden: ohne Probe wird eine Einstellung gebraucht.")
        self.eng, self.payload, self.itype, self.mode, self.probe = eng, payload, itype, mode, probe
        self.extra_pct, self.frame_s, self.max_rounds = extra_pct, frame_s, max_rounds
        self.timeout_s, self.max_wav_s, self.confirm = timeout_s, max_wav_s, confirm
        self.state = "neu"; self.rounds = 0; self.probes = 0; self.sess = None; self.t_wait = None
        self.todo = None             # (Aktion, frühestens) – nach einer Antwort erst die Umschaltzeit abwarten
        self.sid = os.urandom(4).hex()
        self.sent_packets = 0
        self.oks = set()

    @property
    def finished(self) -> bool:
        return self.state in ("fertig", "fehler", "abgebrochen")

    def _wait(self, seconds_on_air: float):
        # etwas Zufall: senden beide Seiten gleichzeitig, stoßen sie beim nächsten Versuch nicht wieder zusammen
        self.t_wait = self.eng.now() + seconds_on_air + self.timeout_s + random.uniform(0.0, 1.5)

    def start(self):
        if self.probe: self._send_probe()
        else: self._begin_data(self.mode, "eingestelltes Tempo")

    def cancel(self):
        if not self.finished:
            self.state = "abgebrochen"; self.eng.log("Live-Senden abgebrochen.")

    def _send_probe(self):
        e = self.eng
        self.probes += 1
        sig = ofdm_test_tx(e.fs, e.lead_s, report={"typ": "ruf", "sid": self.sid, "probe": list(PROBE_TIDS)},
                           tids=PROBE_TIDS, level_db=e.level_db)
        e.send(sig, "Tempo-Messung")
        self.state = "probe"; self._wait(len(sig) / e.fs)
        e.log("Tempo-Messung gesendet, warte auf die Antwort der Gegenstelle …")

    def _begin_data(self, mode, why: str):
        e = self.eng
        pid, b, ri = mode[:3]
        spitze = mode[3] if len(mode) > 3 else "leistung"
        self.sess = OutSession(self.payload, self.itype, pid, b, ri, self.frame_s, spitze)
        self.state = "daten"
        e.log(_t(f"Sende {_t(ITYPE_NAMES.get(self.itype, 'Daten'))} ({_t(f'{len(self.payload)} Byte')}, "
                 f"{_t('1 Paket') if self.sess.K == 1 else _t(f'{self.sess.K} Pakete')}): {stufe_text(pid, b, ri)} – {_t(why)}."))
        self._send_data(self.sess.first_batch(self.extra_pct), "Daten")

    def _announce(self, n: int, dauer: float):
        e = self.eng
        return ctrl_signal({"typ": "daten", "sid": self.sess.sid.hex(), "n": n, "dauer": round(dauer, 2),
                            "K": self.sess.K}, e.fs, e.lead_s, e.level_db)

    def _send_data(self, esis, label: str):
        e = self.eng
        ann_s = len(self._announce(len(esis), 9999.99)) / e.fs                 # Länge der Ankündigung (für „WAV max.“)
        sigs = self.sess.signals(esis, e.fs, e.lead_s, e.level_db, self.max_wav_s, first_lead_s=0.0,
                                 first_extra_s=ann_s)
        dauer = sum(len(s) for s in sigs) / e.fs + 1.0 * (len(sigs) - 1)       # + Pausen zwischen den Sendungen
        ann = self._announce(len(esis), dauer)
        for i, s in enumerate(sigs):
            teil = f", Teil {i + 1} von {len(sigs)}" if len(sigs) > 1 else ""
            e.send(np.concatenate([ann, s]) if i == 0 else s,
                   Text(f"{label} ({len(esis)} Pakete){teil}",
                        _t(f"{anzeige(label)} ({len(esis)} Pakete)") + (_t(teil) if teil else "")))
        self.sent_packets += len(esis)
        if self.confirm: self._wait(len(ann) / e.fs + dauer)
        else:
            self.state = "fertig"; e.log("Gesendet (ohne Bestätigung).")

    def _later(self, fn, t_end: float):
        self.todo = (fn, t_end + self.eng.guard_s)

    def on_ctrl(self, obj: dict, t_end: float):
        e = self.eng
        if self.state == "probe" and obj["typ"] == "bericht" and obj.get("sid") == self.sid:
            rec = report_rec(obj)
            self.state = "start"
            if rec is None:
                e.log("Tempo-Messung: Die Gegenstelle meldet, dass keine Einstellung sicher ist – ich nehme die robusteste.")
                self._later(lambda: self._begin_data(ROBUST_MODE, "robusteste Einstellung"), t_end)
            else:
                e.log(f"Tempo-Messung: {zahl(rec['kbps'])} kbit/s möglich, mit {zahl(rec['reserve'])} dB Reserve.")
                mode = (rec["pid"], rec["b"], rec["ri"], rec["spitze"])
                self._later(lambda: self._begin_data(mode, "von der Gegenstelle empfohlen"), t_end)
        elif self.state in ("daten", "sammeln") and self.sess is not None and obj.get("sid") == self.sess.sid.hex():
            if obj["typ"] == "ok":
                # (50) einer→viele: nach der ersten Bestätigung noch kurz weitere Empfänger sammeln
                who = str(obj.get("von") or "?")[:8]
                self.oks.add(who)
                if self.state == "daten":
                    self.state = "sammeln"; self.todo = None; self.t_wait = t_end + self.eng.guard_s + 3.0
                    e.log(f"Gegenstelle bestätigt: vollständig empfangen ({self.sent_packets} Pakete gesendet, nötig {self.sess.K}).")
                else:
                    self.t_wait = max(self.t_wait or 0.0, t_end + self.eng.guard_s + 2.0)
            elif obj["typ"] == "nachschub" and self.state == "sammeln" and self.todo is None:
                fehlen = obj.get("fehlen")
                self.state = "daten"; self._later(lambda: self._more(fehlen), t_end)
            elif obj["typ"] == "nachschub" and self.todo is None:
                fehlen = obj.get("fehlen")
                self._later(lambda: self._more(fehlen), t_end)

    def _more(self, fehlen):
        e = self.eng
        self.rounds += 1
        if self.rounds > self.max_rounds:
            self.state = "fehler"; e.log("Zu viele Runden ohne Bestätigung – abgebrochen."); return
        ok = isinstance(fehlen, int) and not isinstance(fehlen, bool) and 0 < fehlen <= self.sess.K
        n = fehlen if ok else max(1, math.ceil(self.sess.K * 0.25))
        n = n + max(1, n // 4)                       # etwas mehr als gemeldet: auch Nachschub-Rahmen können leiden
        e.log(f"Nachschub: sende {n} weitere Pakete (Runde {self.rounds} von {self.max_rounds}).")
        self._send_data(self.sess.more(n), Text(f"Nachschub, Runde {self.rounds}", _t(f"Nachschub, Runde {self.rounds}")))

    def tick(self, t: float):
        if self.finished: return
        if self.todo is not None:
            fn, not_before = self.todo
            if t >= not_before and not self.eng.channel_busy():
                self.todo = None; fn()
            return
        if self.t_wait is None or t < self.t_wait or self.eng.channel_busy(): return
        if self.state == "sammeln":
            self.state = "fertig"
            n = len(self.oks)
            if n > 1: self.eng.log(f"{n} Empfänger haben bestätigt ({', '.join(sorted(self.oks))}).")
            return
        if self.state == "probe":
            if self.probes >= 2:
                if self.mode is not None:
                    self.eng.log("Tempo-Messung: keine Antwort – ich sende mit dem eingestellten Tempo.")
                    self._begin_data(self.mode, "eingestelltes Tempo")
                else:
                    self.state = "fehler"; self.eng.log("Tempo-Messung: keine Antwort der Gegenstelle – abgebrochen.")
                return
            self.eng.log("Tempo-Messung: keine Antwort – ich messe noch einmal."); self._send_probe()
        elif self.state == "daten":
            self.eng.log("Keine Bestätigung erhalten.")
            self._more(None)


# ---------- Geräte: Sendetaste (PTT) und Soundkarte ----------
class PTT:
    """Sendetaste schalten:
         "vox"     – nichts schalten: der Vorlauf-Ton öffnet die VOX des Funkgeräts/Interfaces (oder Taste von Hand);
         "rts"/"dtr" – Leitung der seriellen Schnittstelle (Digirig, USB-Seriell-Adapter mit Transistor, viele
                     Selbstbau-Interfaces). Beim Öffnen sofort auf „aus“ – sonst schaltet Windows sie beim Öffnen ein;
         "rigctld" – CAT über Hamlib (rigctld läuft separat, z. B. „rigctld -m 1035 -r COM5“), Adresse host:port."""
    MODES = {"vox": "nichts schalten (PC, Spiel, Kabel, VOX)", "rts": "seriell RTS (z. B. Digirig)", "dtr": "seriell DTR",
             "rigctld": "CAT über Hamlib rigctld (host:port)"}

    def __init__(self, mode: str = "vox", port: str = "", invert: bool = False):
        if mode not in self.MODES: raise ValueError("PTT: unbekannte Betriebsart")
        self.mode, self.port, self.invert, self.ser, self.sock = mode, port, invert, None, None

    def open(self):
        if self.mode == "vox" or self.ser is not None or self.sock is not None: return
        if self.mode == "rigctld":
            import socket
            host, _, port = (self.port or "localhost:4532").rpartition(":")
            try:
                self.sock = socket.create_connection((host or "localhost", int(port or 4532)), timeout=3)
            except (OSError, ValueError) as e:
                raise ValueError(f"PTT: rigctld unter {self.port or 'localhost:4532'} nicht erreichbar ({e}). "
                                 "Läuft rigctld?") from None
            self.key(False)
            return
        serial = deps.optional("serial", SERIAL_HINT)
        if not self.port: raise ValueError("PTT: bitte die serielle Schnittstelle wählen (z. B. COM3 oder /dev/ttyUSB0).")
        ser = serial.Serial()
        ser.port = self.port
        off = bool(self.invert)
        ser.rts = off if self.mode == "rts" else False
        ser.dtr = off if self.mode == "dtr" else False
        try:
            ser.open()
        except Exception as e:
            raise ValueError(f"PTT: Schnittstelle {self.port} lässt sich nicht öffnen ({e}).") from None
        self.ser = ser
        self.key(False)

    def key(self, on: bool):
        if self.sock is not None:
            self.sock.sendall(b"T 1\n" if on else b"T 0\n")
            reply = b""
            while not reply.endswith(b"\n"):
                chunk = self.sock.recv(256)
                if not chunk: raise ValueError("PTT: rigctld hat die Verbindung beendet.")
                reply += chunk
            if not reply.strip().startswith(b"RPRT 0"):
                raise ValueError(f"PTT: rigctld meldet einen Fehler ({reply.strip().decode(errors='replace')}).")
            return
        if self.ser is None: return
        level = bool(on) != bool(self.invert)
        if self.mode == "rts": self.ser.rts = level
        else: self.ser.dtr = level

    def close(self):
        if self.ser is not None or self.sock is not None:
            try:
                self.key(False)
            except Exception:
                pass
            for h in (self.ser, self.sock):
                try:
                    if h is not None: h.close()
                except Exception:
                    pass
            self.ser = self.sock = None

    @staticmethod
    def ports() -> list:
        try:
            lp = deps.optional("serial.tools.list_ports", SERIAL_HINT)
            return [p.device for p in lp.comports()]
        except RuntimeError:
            return []


def warm_up():
    """Tabellen für die Empfehlung vorab berechnen (≈ 1 s), damit die erste Antwort auf eine Probe nicht wartet."""
    from tropfen.audio.channeltest import _mi_table
    from tropfen.audio.ofdm import OFDM_MODS
    for b in OFDM_MODS: _mi_table(b)


def list_devices(rescan: bool = False, one_api: bool = True):
    """[(Index, Name, Eingänge, Ausgänge, Standard-Abtastrate)] – braucht sounddevice.
       rescan: PortAudio neu starten, damit neu eingesteckte Geräte (USB-Soundkarte, virtuelles Kabel) erscheinen –
       nur aufrufen, solange kein Strom läuft. one_api: nur die Geräte der Standard-Schnittstelle (Windows listet
       jedes Gerät sonst bis zu viermal: MME, DirectSound, WASAPI, WDM-KS)."""
    sd = deps.optional("sounddevice", SOUNDDEVICE_HINT)
    if rescan:
        try:
            sd._terminate(); sd._initialize()
        except Exception:
            pass
    devs = list(enumerate(sd.query_devices()))
    if one_api:
        try:
            api = sd.default.hostapi
            if not isinstance(api, int) or api < 0:
                api = min(int(d.get("hostapi", 0)) for _i, d in devs) if devs else 0
            sel = [(i, d) for i, d in devs if int(d.get("hostapi", api)) == api]
            if sel: devs = sel
        except Exception:
            pass
    return [(i, d["name"], int(d["max_input_channels"]), int(d["max_output_channels"]), int(d["default_samplerate"]))
            for i, d in devs]


class LiveRunner:
    """Verbindet die LiveEngine mit echten Geräten: Eingang (sounddevice.InputStream) -> Engine; Sendeaufträge ->
       PTT an, Wiedergabe, PTT aus. Ereignisse landen in self.events (Queue) für die Oberfläche; Befehle der
       Oberfläche laufen über call() im Empfangs-Thread (die Engine ist nicht thread-sicher).
       Halbduplex (Normalfall): gesendet wird im Empfangs-Thread, der Eingang ist währenddessen stumm. Vollduplex
       (engine.duplex_active – eine Direktverbindung, bei der beide Seiten getrennte Hin- und Rückwege haben): ein
       eigener Sende-Thread spielt die Sendungen ab, der Empfang läuft ungestört weiter."""

    def __init__(self, engine: LiveEngine, in_dev=None, out_dev=None, ptt: PTT = None, pre_s: float = 0.15,
                 post_s: float = 0.15, max_tx_s: float = 0.0):
        self.sd = deps.optional("sounddevice", SOUNDDEVICE_HINT)
        self.eng, self.in_dev, self.out_dev = engine, in_dev, out_dev
        self.ptt = ptt or PTT("vox"); self.pre_s, self.post_s, self.max_tx_s = pre_s, post_s, max_tx_s
        self.q = queue.Queue(); self.events = queue.Queue(); self.cmds = queue.Queue()
        self.running = False; self.stream = None; self.thread = None; self.transmitting = False
        self.overflows = 0
        self.max_wait_s = 20.0; self.busy_since = time.monotonic(); self.waiting = False
        self.txq = queue.Queue(); self.tx_thread = None; self.tx_lock = threading.Lock()
        self.mitschnitt = None                              # audio/mitschnitt.py: Ton zur Fehlersuche in eine Datei

    def _hoeren(self, block):
        self.eng.feed(block); m = self.mitschnitt
        if m is not None: m.gehoert(block)

    def mitschneiden(self, pfad: str):
        """Ab jetzt alles Gehörte und Gesendete in diese WAV-Datei schreiben."""
        from tropfen.audio.mitschnitt import Mitschnitt
        self.mitschnitt_ende(); self.mitschnitt = Mitschnitt(pfad, self.eng.fs)

    def mitschnitt_ende(self):
        """Mitschnitt beenden – Rückgabe: der fertige Mitschnitt oder None."""
        m, self.mitschnitt = self.mitschnitt, None
        if m is not None: m.zu()
        return m

    def start(self):
        self.ptt.open()
        try:
            self.stream = self.sd.InputStream(samplerate=self.eng.fs, channels=1, device=self.in_dev, dtype="float32",
                                              blocksize=int(self.eng.fs * 0.1), callback=self._cb)
            self.running = True
            self.stream.start()
        except Exception:
            self.ptt.close(); self.running = False; raise
        self.thread = threading.Thread(target=self._loop, name="Tropfen-Live", daemon=True); self.thread.start()
        self.tx_thread = threading.Thread(target=self._tx_loop, name="Tropfen-Live-Senden", daemon=True)
        self.tx_thread.start()
        threading.Thread(target=warm_up, name="Tropfen-Live-Vorbereitung", daemon=True).start()

    def call(self, fn):
        """fn(engine) im Empfangs-Thread ausführen."""
        self.cmds.put(fn)

    def _cb(self, indata, frames, t, status):
        if status and status.input_overflow: self.overflows += 1
        self.q.put(indata[:, 0].copy())

    def _drain(self):
        while True:
            try:
                self._hoeren(self.q.get_nowait())
            except queue.Empty:
                return

    def _loop(self):
        last_level = 0.0
        while self.running:
            try:
                self._hoeren(self.q.get(timeout=0.2))
            except queue.Empty:
                pass
            try:
                self._drain()
                while not self.cmds.empty(): self.cmds.get_nowait()(self.eng)
                for ev in self.eng.step(): self.events.put(ev)
                if time.monotonic() - last_level > 0.25:
                    self.events.put(("pegel", self.eng.rx.level_db())); last_level = time.monotonic()
                while self.eng.tx and self.running:
                    if getattr(self.eng, "duplex_active", False):     # Vollduplex: Sende-Thread, Empfang läuft weiter
                        self.txq.put(self.eng.tx.pop(0)); continue
                    if self.eng.channel_busy() and time.monotonic() < self.busy_since + self.max_wait_s:
                        if not self.waiting:
                            self.events.put(("log", "Kanal belegt – warte mit dem Senden."))
                            self.waiting = True
                        break                                   # erst weiter zuhören („listen before talk“)
                    self.waiting = False
                    sig, what = self.eng.tx.pop(0)
                    self._transmit(sig, what)
                if not self.eng.tx or not self.eng.channel_busy():
                    self.busy_since = time.monotonic()
            except Exception as e:                          # nie still sterben: Fehler an die Oberfläche
                self.events.put(("fehler", {"error": f"{type(e).__name__}: {e}"}))

    def _too_long(self, sig, what: str) -> bool:
        dur = len(sig) / self.eng.fs
        if self.max_tx_s and dur > self.max_tx_s:
            self.events.put(("fehler", {"error": f"Sendung „{what}“ wäre {dur:.0f} s lang (Grenze {self.max_tx_s:.0f} s) – "
                                                  "nicht gesendet. „WAV max.“ kleiner einstellen."}))
            return True
        return False

    def _transmit(self, sig, what: str):
        """Halbduplex: im Empfangs-Thread senden, Eingang solange stumm."""
        if self._too_long(sig, what): return
        with self.tx_lock:                                   # (eine Vollduplex-Sendung läuft evtl. noch zu Ende)
            self._drain()
            self.eng.rx.mute(len(sig) / self.eng.fs + self.pre_s + self.post_s + 0.5)
            self._play(sig, what)

    def _tx_loop(self):
        """Vollduplex: Sendungen der Reihe nach abspielen, während der Empfangs-Thread weiter zuhört."""
        while self.running:
            try:
                sig, what = self.txq.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                if self._too_long(sig, what): continue
                with self.tx_lock:
                    self._play(sig, what)
            except Exception as e:                          # nie still sterben: Fehler an die Oberfläche
                self.events.put(("fehler", {"error": f"Senden: {type(e).__name__}: {e}"}))

    def _play(self, sig, what: str):
        dur = len(sig) / self.eng.fs
        self.events.put(("senden", Text(f"{what} ({dur:.1f} s)", f"{anzeige(what)} ({zahl(dur)} s)")))
        self.transmitting = True
        try:
            self.ptt.key(True); time.sleep(self.pre_s)
            m = self.mitschnitt
            if m is not None: m.gesendet(sig)
            self.sd.play(np.asarray(sig, dtype=np.float32), self.eng.fs, device=self.out_dev)
            self.sd.wait()
            time.sleep(self.post_s)
        finally:
            self.ptt.key(False); self.transmitting = False
        self.events.put(("gesendet", what))

    def stop(self):
        self.running = False
        try:
            if self.thread is not None: self.thread.join(timeout=3)
            if self.tx_thread is not None: self.tx_thread.join(timeout=3)
            if self.stream is not None: self.stream.stop(); self.stream.close()
        finally:
            self.stream = None; self.ptt.close(); self.mitschnitt_ende()
