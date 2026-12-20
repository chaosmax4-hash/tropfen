"""Ein Tropfen-Laufwerk: entsperren, virtuelle Platte lesen/schreiben, absturzsicher umwandeln, Schlüssel verwalten.

Zustände (im Kopf):
  fertig          alles verschlüsselt
  verschluesseln  Umwandlung läuft von vorn nach hinten: Sektoren < Grenze verschlüsselt, ab Grenze noch Klartext
  entschluesseln  Rückwandlung läuft von hinten nach vorn: Sektoren < Grenze noch verschlüsselt, ab Grenze Klartext
  klar            alles Klartext (Tropfen kann entfernt werden)
Beim Verschlüsseln kommt der Anfang (mit dem NTFS-Bootsektor) ZUERST dran, beim Entschlüsseln ZULETZT – so sieht
Windows auf der Partition selbst nie ein halb verschlüsseltes NTFS (es könnte es sonst einhängen).

Während der Umwandlung bleibt das Laufwerk benutzbar (wie bei BitLocker). Jeder Schritt (16 MiB) ist
absturzsicher: erst wird der alte Inhalt verschlüsselt ins Journal geschrieben und gesichert, dann der Schritt
als „offen“ vermerkt, dann umgewandelt, dann als erledigt vermerkt. Bricht der Strom mitten drin ab, wird der
offene Schritt beim nächsten Entsperren aus dem Journal wiederholt."""
import os, threading, time, uuid as _uuid

from tropfen.laufwerk import kopf as K
from tropfen.laufwerk.xts import XTS


class Laufwerk:
    def __init__(self, traeger):
        self.t = traeger
        self.bs = traeger.bs
        self.lay = K.aufteilung(traeger.size, self.bs)
        self.meta_off = self.lay["meta_start"] * self.bs
        self.meta_sec = self.lay["meta_start"]
        self.kopien = self._kopien_lesen()
        if not self.kopien:
            raise K.KopfFehler("Kein Tropfen-Laufwerk (kein gültiger Kopf gefunden)")
        self.kopf = max(self.kopien, key=lambda pd: pd[1].get("seq", 0))[1]
        if self.kopf.get("sektoren") != self.lay["sektoren"] or self.kopf.get("bs") != self.bs:
            raise K.KopfFehler("Größe oder Sektorgröße passt nicht zum Kopf")
        self.master = None
        self.xts = None
        self.grenze = 0
        self.jseq = 0
        self._cv = threading.Condition()
        self._busy = None
        self._aktiv = {}
        self._ioid = 0
        self.stat = {"gelesen": 0, "geschrieben": 0, "letzte_io": 0.0}

    # ------------------------------------------------------------------ Kopf
    def _kopien_lesen(self):
        out = []
        for pos in (self.meta_off, self.t.size - K.HDR):
            try:
                d = K.kopf_parsen(self.t.read(pos, K.HDR))
            except OSError:
                d = None
            if d:
                out.append((pos, d))
        return out

    @staticmethod
    def erkennen(traeger):
        """Kopf-Infos ohne Entsperren (oder None, wenn kein Tropfen-Laufwerk)."""
        try:
            lw = Laufwerk(traeger)
        except (K.KopfFehler, OSError, ValueError):
            return None
        return lw.info()

    def info(self) -> dict:
        k = self.kopf
        return {"uuid": k["uuid"], "name": k.get("name", ""), "zustand": k.get("zustand"), "bs": self.bs,
                "groesse": self.lay["daten"] * self.bs, "art": k.get("art", ""), "erstellt": k.get("erstellt", ""),
                "buchstabe": k.get("buchstabe", ""), "fortschritt": self.fortschritt() if self.offen else None,
                "slots": [{"id": s["id"], "art": s["art"], "name": s.get("name", ""), "zeit": s.get("zeit", "")}
                          for s in k.get("slots", [])],
                "offen": self.offen}

    @property
    def offen(self) -> bool:
        return self.master is not None

    @property
    def vid(self) -> bytes:
        return bytes.fromhex(self.kopf["uuid"])

    def _kopf_schreiben(self):
        # unter der (wiedereintrittsfähigen) Sperre: Umwandlung, Schlüssel-Fenster und Einbinden schreiben den Kopf
        # auch gleichzeitig – keine Änderung darf eine andere überschreiben
        with self._cv:
            self.kopf["seq"] = int(self.kopf.get("seq", 0)) + 1
            blob = K.kopf_bytes(self.kopf, self.master)
            self.t.write(self.meta_off, blob)
            self.t.flush()
            self.t.write(self.t.size - K.HDR, blob)
            self.t.flush()
            d = K.kopf_parsen(blob)
            self.kopf = d
            self.kopien = [(self.meta_off, d), (self.t.size - K.HDR, d)]

    # ------------------------------------------------------------------ Entsperren
    def entsperren(self, geheimnis) -> bool:
        """Passwort, Wiederherstellungsschlüssel (Text) oder Schlüssel-Bytes (auto/datei). True = offen."""
        if self.offen:
            return True
        if isinstance(geheimnis, (bytes, bytearray)):
            arten = ("auto", "datei")
        elif K.wh_aussehen(geheimnis):
            arten = ("wiederherstellung",)
        else:
            arten = ("passwort",)
        gesehen = set()                       # beide Kopien haben meist dieselben Plätze: jeden nur einmal probieren
        for _pos, d in sorted(self.kopien, key=lambda pd: -pd[1].get("seq", 0)):
            for s in d.get("slots", []):
                key = (s.get("id"), s.get("salz"))
                if s.get("art") in arten and key not in gesehen:
                    gesehen.add(key)
                    m = K.slot_oeffnen(bytes.fromhex(d["uuid"]), s, geheimnis)
                    if m:
                        self._mit_master(m)
                        return True
        return False

    def _mit_master(self, m: bytes):
        echt = [(p, d) for p, d in self.kopien if K.kopf_echt(d, m)]
        if not echt:
            raise K.KopfFehler("Kopf ist nicht echt (wurde verändert oder ist beschädigt)")
        self.kopf = max(echt, key=lambda pd: pd[1].get("seq", 0))[1]
        self.master = m
        self.xts = XTS(m, self.bs)
        self._journal_laden()

    def mit_schluessel(self, master: bytes):
        """Mit einem schon bekannten Hauptschlüssel öffnen (z. B. nach der Einrichtung über einen anderen Griff)."""
        self._mit_master(master)

    def sperren(self):
        """Schlüssel vergessen (nach dem Trennen)."""
        self.master = None
        self.xts = None

    # ------------------------------------------------------------------ Journal
    def _jslot(self, i: int) -> int:
        return self.meta_off + K.OFF_JHDR + i * K.JSLOT

    def _journal_laden(self):
        z = self.kopf.get("zustand")
        if z == "fertig":
            self.grenze = self.lay["daten"]
        elif z == "klar":
            self.grenze = 0
        elif z in ("verschluesseln", "entschluesseln"):
            best = None
            for i in (0, 1):
                j = K.journal_parsen(self.t.read(self._jslot(i), K.JSLOT), self.master)
                if j and j.get("modus") == z and (best is None or j["seq"] > best["seq"]):
                    best = j
            if best is None:
                raise K.KopfFehler("Journal fehlt oder ist beschädigt – Umwandlung kann nicht fortgesetzt werden")
            self.grenze, self.jseq = int(best["grenze"]), int(best["seq"])
            if best.get("offen"):
                self._wiederholen(best["offen"])
        else:
            raise K.KopfFehler(f"Unbekannter Zustand: {z}")

    def _journal_schreiben(self, offen):
        self.jseq += 1
        body = {"seq": self.jseq, "modus": self.kopf["zustand"], "grenze": self.grenze, "offen": offen}
        self.t.write(self._jslot(self.jseq % 2), K.journal_bytes(body, self.master))
        self.t.flush()

    def _wiederholen(self, offen: dict):
        """Offenen Schritt aus dem Journal wiederholen (nach Absturz/Stromausfall)."""
        cs, n = int(offen["start"]), int(offen["anzahl"])
        vor = self.kopf["zustand"] == "verschluesseln"
        if (cs != self.grenze if vor else cs + n != self.grenze) or n <= 0 or n * self.bs > K.CHUNK \
                or cs < 0 or cs + n > self.lay["daten"]:
            raise K.KopfFehler("Journal-Eintrag passt nicht")
        jd = self.t.read(self.meta_off + K.OFF_JDATA, n * self.bs)
        plain = self.xts.decrypt(jd, self.meta_sec + K.OFF_JDATA // self.bs)
        if K.daten_mac(self.master, plain) != offen.get("mac"):
            raise K.KopfFehler("Journal-Daten passen nicht – Umwandlung angehalten, damit nichts verloren geht")
        ziel = self.xts.encrypt(plain, cs) if vor else plain
        self.t.write(cs * self.bs, ziel)
        self.t.flush()
        self.grenze = cs + n if vor else cs
        self._journal_schreiben(None)

    # ------------------------------------------------------------------ Anlegen
    @classmethod
    def anlegen(cls, traeger, name: str, schutz, zustand: str = "fertig", extra: dict = None, kdf: dict = None):
        """Neues Tropfen-Laufwerk auf dem Träger. schutz = [(art, geheimnis, bezeichnung), …].
           zustand „fertig“ (Inhalt egal, z. B. neuer Container) oder „verschluesseln“ (vorhandene Daten bleiben,
           werden im Hintergrund verschlüsselt). Gibt (Laufwerk, Wiederherstellungsschlüssel-Text) zurück.
           Schreibt NUR in den Verwaltungsbereich (letzte 32 MiB) – der Datenbereich bleibt unberührt."""
        if zustand not in ("fertig", "verschluesseln"):
            raise ValueError(zustand)
        bs = traeger.bs
        lay = K.aufteilung(traeger.size, bs)
        meta_off, meta_sec = lay["meta_start"] * bs, lay["meta_start"]
        master, vid = os.urandom(64), os.urandom(16)
        while master[:32] == master[32:]:
            master = os.urandom(64)
        wh_raw, wh_txt = K.wh_neu()
        slots = [K.slot_neu(vid, master, art, g, bez, kdf) for art, g, bez in schutz]
        wh = K.slot_neu(vid, master, "wiederherstellung", wh_raw, "Wiederherstellungsschlüssel")
        slots.append(wh)
        body = {"v": K.FORMAT, "uuid": vid.hex(), "name": str(name)[:60] or "Tropfen", "bs": bs,
                "sektoren": lay["sektoren"], "daten": lay["daten"], "meta": K.META, "chiffre": K.CIPHER,
                "zustand": zustand, "seq": 0, "erstellt": K.jetzt(), "slots": slots,
                "disk_guid": str(_uuid.uuid4()), "part_guid": str(_uuid.uuid4())}
        body.update(extra or {})
        x = XTS(master, bs)
        head, tail = K.gpt_bauen(bs, lay["virt"], lay["pad"], lay["pad"] + lay["daten"] - 1,
                                 body["disk_guid"], body["part_guid"], body["name"])
        traeger.write(meta_off + K.OFF_HEAD, x.encrypt(head, meta_sec + K.OFF_HEAD // bs))
        traeger.write(meta_off + K.OFF_TAIL, x.encrypt(tail, meta_sec + K.OFF_TAIL // bs))
        traeger.write(meta_off + K.OFF_JHDR, bytes(2 * K.JSLOT))
        if zustand == "verschluesseln":
            j = {"seq": 1, "modus": zustand, "grenze": 0, "offen": None}
            traeger.write(meta_off + K.OFF_JHDR + K.JSLOT, K.journal_bytes(j, master))
        traeger.flush()
        blob = K.kopf_bytes(body, master)
        traeger.write(meta_off, blob)
        traeger.flush()
        traeger.write(traeger.size - K.HDR, blob)
        traeger.flush()
        lw = cls(traeger)
        lw._mit_master(master)
        return lw, wh_txt

    # ------------------------------------------------------------------ Virtuelle Platte
    @property
    def virt_sektoren(self) -> int:
        return self.lay["virt"]

    def _segmente(self, lba: int, n: int):
        pad, d = self.lay["pad"], self.lay["daten"]
        if lba < 0 or n < 0 or lba + n > self.lay["virt"]:
            raise ValueError("Sektor außerhalb der Platte")
        out, v, end = [], lba, lba + n
        while v < end:
            if v < pad:
                k = min(end, pad) - v
                out.append(("meta", self.meta_sec + K.OFF_HEAD // self.bs + v, k))
            elif v < pad + d:
                k = min(end, pad + d) - v
                out.append(("daten", v - pad, k))
            else:
                k = end - v
                out.append(("meta", self.meta_sec + K.OFF_TAIL // self.bs + (v - pad - d), k))
            v += k
        return out

    def _io_beginnen(self, s: int, n: int):
        with self._cv:
            while self._busy and s < self._busy[1] and self._busy[0] < s + n:
                self._cv.wait()
            self._ioid += 1
            self._aktiv[self._ioid] = (s, s + n)
            return self._ioid, self.grenze, self.kopf["zustand"]

    def _io_ende(self, tok):
        with self._cv:
            self._aktiv.pop(tok[0], None)
            self._cv.notify_all()

    @staticmethod
    def _teile(s: int, n: int, g: int, z: str):
        """[(start, anzahl, verschlüsselt?)] für den Datenbereich [s, s+n) bei Grenze g im Zustand z.
           Während einer Umwandlung (beide Richtungen) gilt: vor der Grenze verschlüsselt, ab der Grenze Klartext."""
        if z == "fertig":
            return [(s, n, True)]
        if z == "klar":
            return [(s, n, False)]
        if s + n <= g:
            return [(s, n, True)]
        if s >= g:
            return [(s, n, False)]
        return [(s, g - s, True), (g, s + n - g, False)]

    def _daten(self, s: int, n: int, data=None):
        bs = self.bs
        tok = self._io_beginnen(s, n)
        try:
            _id, g, z = tok
            if data is None:
                raw = self.t.read(s * bs, n * bs)
                parts = []
                for a, k, enc in self._teile(s, n, g, z):
                    chunk = raw[(a - s) * bs:(a - s + k) * bs]
                    parts.append(self.xts.decrypt(chunk, a) if enc else chunk)
                return parts[0] if len(parts) == 1 else b"".join(parts)
            mv, parts = memoryview(data), []
            for a, k, enc in self._teile(s, n, g, z):
                chunk = mv[(a - s) * bs:(a - s + k) * bs]
                parts.append(self.xts.encrypt(chunk, a) if enc else bytes(chunk))
            self.t.write(s * bs, parts[0] if len(parts) == 1 else b"".join(parts))
        finally:
            self._io_ende(tok)

    def lesen(self, lba: int, n: int) -> bytes:
        if not self.offen:
            raise PermissionError("Laufwerk ist gesperrt")
        out = []
        for art, a, k in self._segmente(lba, n):
            if art == "meta":
                out.append(self.xts.decrypt(self.t.read(a * self.bs, k * self.bs), a))
            else:
                out.append(self._daten(a, k))
        self.stat["gelesen"] += n * self.bs
        self.stat["letzte_io"] = time.monotonic()
        return out[0] if len(out) == 1 else b"".join(out)

    def schreiben(self, lba: int, data) -> None:
        if not self.offen:
            raise PermissionError("Laufwerk ist gesperrt")
        if self.t.nur_lesen:
            raise PermissionError("Laufwerk ist schreibgeschützt")
        bs, n = self.bs, len(data) // self.bs
        if len(data) % bs:
            raise ValueError("Nur ganze Sektoren")
        mv, v = memoryview(data), lba
        for art, a, k in self._segmente(lba, n):
            chunk = mv[(v - lba) * bs:(v - lba + k) * bs]
            if art == "meta":
                self.t.write(a * bs, self.xts.encrypt(chunk, a))
            else:
                self._daten(a, k, chunk)
            v += k
        self.stat["geschrieben"] += len(data)
        self.stat["letzte_io"] = time.monotonic()

    def flush(self):
        self.t.flush()

    # ------------------------------------------------------------------ Umwandlung
    def fortschritt(self) -> float:
        """Anteil verschlüsselt (0 … 1)."""
        z, d = self.kopf.get("zustand"), self.lay["daten"]
        if z == "fertig":
            return 1.0
        if z == "klar":
            return 0.0
        return self.grenze / d

    @property
    def erster_schritt(self) -> int:
        """Sektoren des ersten Schritts (mit dem Bootsektor) – beim Entschlüsseln kommt er erst ganz am Ende dran."""
        return min(self.lay["daten"], K.CHUNK // self.bs)

    @property
    def wandelt(self) -> bool:
        return self.kopf.get("zustand") in ("verschluesseln", "entschluesseln")

    def entschluesseln_starten(self):
        """Tropfen entfernen: alles zurück in Klartext (im Hintergrund, Laufwerk bleibt nutzbar)."""
        if self.kopf.get("zustand") != "fertig":
            raise K.KopfFehler("Rückwandlung geht nur, wenn das Laufwerk fertig verschlüsselt ist")
        self._umwandlung_beginnen("entschluesseln")

    def verschluesseln_starten(self):
        if self.kopf.get("zustand") != "klar":
            raise K.KopfFehler("Verschlüsseln geht nur aus dem Zustand „klar“")
        self._umwandlung_beginnen("verschluesseln")

    def _umwandlung_beginnen(self, z: str):
        with self._cv:
            self._busy = (0, self.lay["daten"])
            while self._aktiv:
                self._cv.wait()
            try:
                self.grenze, self.jseq = (0 if z == "verschluesseln" else self.lay["daten"]), 0
                self.kopf["zustand"] = z
                self.t.write(self.meta_off + K.OFF_JHDR, bytes(2 * K.JSLOT))
                self._journal_schreiben(None)
                self._kopf_schreiben()
            finally:
                self._busy = None
                self._cv.notify_all()

    def schritt(self, untergrenze: int = 0) -> bool:
        """Einen Umwandlungsschritt (bis 16 MiB). False = nichts (mehr) zu tun.
           Verschlüsseln geht von vorn nach hinten, Entschlüsseln von hinten nach vorn; untergrenze hält das
           Entschlüsseln vor dem Anfang an (den Bootsektor macht Tropfen erst, wenn das Laufwerk getrennt ist)."""
        z = self.kopf.get("zustand")
        d, bs = self.lay["daten"], self.bs
        if z not in ("verschluesseln", "entschluesseln"):
            return False
        g = self.grenze
        if z == "verschluesseln":
            if g >= d:
                self._umwandlung_ende()
                return False
            cs, n = g, min(K.CHUNK // bs, d - g)
            neu = cs + n
        else:
            if g <= 0:
                self._umwandlung_ende()
                return False
            if g <= untergrenze:
                return False
            cs = max(untergrenze, g - K.CHUNK // bs)
            n, neu = g - cs, cs
        with self._cv:
            self._busy = (cs, cs + n)
            while any(a < cs + n and cs < b for a, b in self._aktiv.values()):
                self._cv.wait()
        try:
            raw = self.t.read(cs * bs, n * bs)
            plain = raw if z == "verschluesseln" else self.xts.decrypt(raw, cs)
            jpos = self.meta_off + K.OFF_JDATA
            self.t.write(jpos, self.xts.encrypt(plain, jpos // bs))
            self.t.flush()
            self._journal_schreiben({"start": cs, "anzahl": n, "mac": K.daten_mac(self.master, plain)})
            self.t.write(cs * bs, self.xts.encrypt(plain, cs) if z == "verschluesseln" else plain)
            self.t.flush()
            with self._cv:
                self.grenze = neu
            self._journal_schreiben(None)
        finally:
            with self._cv:
                self._busy = None
                self._cv.notify_all()
        if (z == "verschluesseln" and self.grenze >= d) or (z == "entschluesseln" and self.grenze <= 0):
            self._umwandlung_ende()
        return True

    def _umwandlung_ende(self):
        with self._cv:
            z = self.kopf["zustand"]
            self.kopf["zustand"] = "fertig" if z == "verschluesseln" else "klar"
            self.grenze = self.lay["daten"] if z == "verschluesseln" else 0
            self._kopf_schreiben()

    # ------------------------------------------------------------------ Schlüssel
    def _offen_pruefen(self):
        if not self.offen:
            raise PermissionError("Erst entsperren")

    def slot_hinzufuegen(self, art: str, geheimnis, name: str = "", kdf: dict = None) -> str:
        self._offen_pruefen()
        s = K.slot_neu(self.vid, self.master, art, geheimnis, name, kdf)      # langsam (KDF) – vor der Sperre
        with self._cv:
            self.kopf["slots"].append(s)
            self._kopf_schreiben()
        return s["id"]

    def slot_entfernen(self, sid: str):
        self._offen_pruefen()
        with self._cv:
            rest = [s for s in self.kopf["slots"] if s["id"] != sid]
            if len(rest) == len(self.kopf["slots"]):
                raise K.KopfFehler("Schlüsselplatz nicht gefunden")
            if not any(s["art"] in ("passwort", "wiederherstellung") for s in rest):
                raise K.KopfFehler("Mindestens ein Passwort oder Wiederherstellungsschlüssel muss bleiben")
            self.kopf["slots"] = rest
            self._kopf_schreiben()

    def passwort_pruefen(self, pw: str) -> bool:
        self._offen_pruefen()
        return any(K.slot_oeffnen(self.vid, s, pw) == self.master for s in self.kopf["slots"] if s["art"] == "passwort")

    def passwort_aendern(self, alt: str, neu: str, kdf: dict = None):
        """Ersetzt den Passwort-Platz, der zum alten Passwort passt."""
        self._offen_pruefen()
        for s in list(self.kopf["slots"]):
            if s["art"] == "passwort" and K.slot_oeffnen(self.vid, s, alt) == self.master:
                neu_s = K.slot_neu(self.vid, self.master, "passwort", neu, s.get("name", "Passwort"), kdf)
                with self._cv:
                    self.kopf["slots"] = [neu_s if x["id"] == s["id"] else x for x in self.kopf["slots"]]
                    self._kopf_schreiben()
                return
        raise K.KopfFehler("Altes Passwort stimmt nicht")

    def wh_erneuern(self) -> str:
        """Neuen Wiederherstellungsschlüssel erzeugen (der alte gilt danach nicht mehr)."""
        self._offen_pruefen()
        raw, txt = K.wh_neu()
        s = K.slot_neu(self.vid, self.master, "wiederherstellung", raw, "Wiederherstellungsschlüssel")
        with self._cv:
            self.kopf["slots"] = [x for x in self.kopf["slots"] if x["art"] != "wiederherstellung"] + [s]
            self._kopf_schreiben()
        return txt

    def umbenennen(self, name: str):
        self._offen_pruefen()
        with self._cv:
            self.kopf["name"] = str(name).strip()[:60] or "Tropfen"
            self._kopf_schreiben()

    def kopf_setzen(self, **kw):
        """Zusatzangaben im Kopf (z. B. Laufwerksbuchstabe) speichern."""
        self._offen_pruefen()
        with self._cv:
            self.kopf.update(kw)
            self._kopf_schreiben()

    def kopf_sichern(self) -> bytes:
        """64-KiB-Sicherung des Kopfes (enthält nur verpackte Schlüssel – ohne Passwort nutzlos). Geht auch gesperrt:
           dann wird die neueste gültige Kopf-Kopie vom Träger genommen (sie trägt ihr HMAC schon; geprüft wird es
           beim Einspielen mit dem Hauptschlüssel)."""
        if self.offen:
            return K.kopf_bytes(self.kopf, self.master)
        neu = []
        for pos in (self.meta_off, self.t.size - K.HDR):
            try:
                blob = self.t.read(pos, K.HDR)
            except OSError:
                continue
            d = K.kopf_parsen(blob)
            if d and d.get("uuid") == self.kopf["uuid"]:
                neu.append((d.get("seq", 0), blob))
        if not neu:
            raise K.KopfFehler("Kein lesbarer Kopf zum Sichern")
        return max(neu, key=lambda x: x[0])[1]

    def verwaltung_loeschen(self):
        """Nach vollständiger Rückwandlung: Verwaltungsbereich mit Nullen überschreiben (Schlüssel weg)."""
        self._offen_pruefen()
        if self.kopf.get("zustand") != "klar":
            raise K.KopfFehler("Erst vollständig entschlüsseln")
        z = bytes(1 << 20)
        for off in range(0, K.META, len(z)):
            self.t.write(self.meta_off + off, z)
        self.t.flush()
        self.sperren()


def kopf_einspielen(traeger, blob: bytes, geheimnis) -> bool:
    """Kopf-Sicherung zurückschreiben (wenn beide Kopf-Kopien kaputt sind). Prüft vorher, dass die Sicherung
       mit dem Geheimnis aufgeht und zur Größe passt."""
    d = K.kopf_parsen(blob)
    if not d:
        raise K.KopfFehler("Keine gültige Kopf-Sicherung")
    lay = K.aufteilung(traeger.size, traeger.bs)
    if d.get("sektoren") != lay["sektoren"] or d.get("bs") != traeger.bs:
        raise K.KopfFehler("Sicherung gehört zu einem anderen Laufwerk (Größe passt nicht)")
    vorhanden = Laufwerk.erkennen(traeger)
    if vorhanden and vorhanden["uuid"] != d["uuid"]:
        raise K.KopfFehler("Auf dem Träger liegt ein anderes Tropfen-Laufwerk")
    vid = bytes.fromhex(d["uuid"])
    m = None
    for s in d.get("slots", []):
        art_ok = (isinstance(geheimnis, (bytes, bytearray)) and s["art"] in ("auto", "datei")) or \
                 (not isinstance(geheimnis, (bytes, bytearray)) and
                  s["art"] == ("wiederherstellung" if K.wh_aussehen(geheimnis) else "passwort"))
        if art_ok:
            m = K.slot_oeffnen(vid, s, geheimnis)
            if m:
                break
    if not m or not K.kopf_echt(d, m):
        return False
    meta_off = lay["meta_start"] * traeger.bs
    # Passt die Sicherung noch zum Laufwerk? Hat danach „Tropfen entfernen“ begonnen, steht im Journal (mit demselben
    # Hauptschlüssel gesichert) ein Entschlüsseln-Eintrag. Eine ältere Sicherung („verschlüsselt“) würde den schon
    # entschlüsselten Teil dann als Geheimtext lesen – das darf nie passieren.
    if d.get("zustand") != "klar":
        # Steht am Anfang unverschlüsselt ein Dateisystem, ist das Laufwerk schon (ganz) entschlüsselt – eine Sicherung
        # mit „verschlüsselt“ würde den Klartext als Geheimtext lesen und beim Schreiben zerstören
        try:
            fs = K.dateisystem(traeger.read(0, 4096))
        except OSError:
            fs = ""
        if fs:
            raise K.KopfFehler(f"Am Anfang steht unverschlüsselt {fs} – das Laufwerk ist schon entschlüsselt, die "
                               "Sicherung passt nicht mehr. Nichts verändert.")
    if d.get("zustand") != "entschluesseln":
        for i in (0, 1):
            try:
                j = K.journal_parsen(traeger.read(meta_off + K.OFF_JHDR + i * K.JSLOT, K.JSLOT), m)
            except OSError:
                j = None
            if j and j.get("modus") == "entschluesseln":
                raise K.KopfFehler("Die Sicherung ist älter als das Entschlüsseln („Tropfen entfernen“) auf diesem "
                                   "Laufwerk und passt nicht mehr – nichts verändert.")
    traeger.write(meta_off, blob[:K.HDR])
    traeger.flush()
    traeger.write(traeger.size - K.HDR, blob[:K.HDR])
    traeger.flush()
    return True
