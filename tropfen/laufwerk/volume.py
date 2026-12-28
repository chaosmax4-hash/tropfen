"""Ein Tropfen-Laufwerk: entsperren, virtuelle Platte lesen/schreiben, absturzsicher umwandeln, Schlüssel verwalten.

Zustände (im Kopf):
  fertig          alles verschlüsselt
  verschluesseln  Umwandlung läuft von vorn nach hinten: Sektoren < Grenze verschlüsselt, ab Grenze noch Klartext
  entschluesseln  Rückwandlung läuft von hinten nach vorn: Sektoren < Grenze noch verschlüsselt, ab Grenze Klartext
  klar            alles Klartext (Tropfen kann entfernt werden)
Beim Verschlüsseln kommt der Anfang (mit dem NTFS-Bootsektor) ZUERST dran, beim Entschlüsseln ZULETZT – so sieht
Windows auf der Partition selbst nie ein halb verschlüsseltes NTFS (es könnte es sonst einhängen).

Während der Umwandlung bleibt das Laufwerk benutzbar (wie bei BitLocker). Jeder Schritt (16 MiB) ist
absturzsicher: erst kommt der Geheimtext des Stücks ins Journal und wird gesichert, dann wird der Schritt
als „offen“ vermerkt, dann umgewandelt, dann als erledigt vermerkt. Bricht der Strom mitten drin ab, wird der
offene Schritt beim nächsten Entsperren aus dem Journal wiederholt.

(3.9.7) Leere Stücke gehen schneller: Ist bekannt, wo das Dateisystem gar nichts liegen hat (Belegungskarte, kopf.py), gibt
es dort nichts zu retten. „Gründlich“ überschreibt sie mit Zufall (alte Reste sind dann weg), sonst werden sie
übersprungen. Schreibt Windows in ein leeres Stück, das noch nicht dran war, steht es ab da als belegt in der Karte –
und zwar fest auf der Platte, BEVOR die Daten geschrieben werden (_belegen).

(3.9.7) Wenn die Platte nicht mitspielt: Einzelne unlesbare Stellen (_vorsichtig_lesen) bleiben, wie sie sind, und stehen im Kopf
(„stellen“, kopf.py Format 5): Dort kommt weiter ein Lesefehler oder, falls die Platte sie doch noch hergibt, der richtige Inhalt – nie
still etwas Falsches. Nimmt sie mitten in einem Schritt nichts mehr an, wartet nur dieses Stück (_haengt): Zugriffe darauf melden einen
Fehler, alles andere geht weiter, und der nächste Schritt holt es aus dem Journal nach. Verliert sie bei einem Stromausfall sogar, was sie
schon als gesichert gemeldet hatte (manche USB-Gehäuse tun das), geht das Laufwerk trotzdem auf: _retten bringt zu Ende, was sicher stimmt,
und sperrt den unklaren Rest."""
import errno, os, threading, time, uuid as _uuid

from tropfen.laufwerk import kopf as K
from tropfen.laufwerk.xts import XTS, Kaskade, KaskadeXTS


KLEIN, GROB = 4 << 10, 64 << 10      # um defekte Stellen herum: erst in Teilen zu 64 KiB lesen, dort, wo es klemmt, zu 4 KiB
DEFEKT_MAX = 768 << 10               # mehr davon in einem Stück sind keine einzelnen Stellen mehr – da fällt die Platte (oder ihr Kabel) aus
KLARTEXT, GEHEIM, NORMAL, UNBEKANNT = 0, 1, 2, 3     # was an einer ausgelassenen Stelle auf der Platte steht (NORMAL: wie ringsum, kein Eintrag
                                                     # nötig; UNBEKANNT: das Journal dafür ist weg – dort kommt immer ein Lesefehler)


def sektor_verfahren(kopf: dict, master: bytes, bs: int):
    """Das Verfahren, mit dem GENAU dieses Laufwerk verschlüsselt ist (Feld „chiffre“, siehe kopf.verfahren)."""
    return {"eine": XTS, "drei": KaskadeXTS, "s1": Kaskade, "mehr": Kaskade}[K.verfahren(kopf)](master, bs)


class Geschuetzt(PermissionError):
    """Dorthin darf nicht geschrieben werden: Dort liegt ein Geheimfach (geheimfach.py)."""


class Laufwerk:
    fach = False                          # True: ein Geheimfach (geheimfach.py)

    def __init__(self, traeger):
        self.t = traeger
        self.bs = traeger.bs
        self.lay = K.aufteilung(traeger.size, self.bs)
        self.meta_off = self.lay["meta_start"] * self.bs
        self.meta_sec = self.lay["meta_start"]
        self.kopien = self._kopien_lesen()
        if not self.kopien:
            if self.zu_neu(traeger):
                raise K.KopfFehler("Dieses Laufwerk stammt von einer neueren Tropfen-Version – bitte Tropfen aktualisieren. "
                                   "Es wurde nichts verändert.")
            raise K.KopfFehler("Kein Tropfen-Laufwerk (kein gültiger Kopf gefunden)")
        self.kopf = max(self.kopien, key=lambda pd: pd[1].get("seq", 0))[1]
        if self.kopf.get("sektoren") != self.lay["sektoren"] or self.kopf.get("bs") != self.bs:
            raise K.KopfFehler("Größe oder Sektorgröße passt nicht zum Kopf")
        self.master = None
        self.xts = None
        self.grenze = 0
        self.schutz = None                         # (Sektor, Anzahl): Hier liegt ein Geheimfach, das geschützt werden soll – nichts schreiben
        self.schutz_an = False                     # True: Jemand wollte dorthin. Ab da nimmt das Laufwerk gar nichts mehr an (bis zum Sperren)
        self.nur_lesen = traeger.nur_lesen         # True: Tropfen schreibt nichts, das System sieht eine schreibgeschützte Platte
        self.jseq = 0
        self.karte = None                 # je 16-MiB-Stück 1 = belegt, 0 = leer; None = unbekannt: alles gilt als belegt
        self.gruendlich = True            # leere Stücke mit Zufall überschreiben statt überspringen
        self._kennung = b""               # dieser Umwandlung
        self._aufnahme = None             # je Stück 1 = beschrieben seit karte_aufnehmen (nur im Speicher)
        self._haengt = None               # Schritt, den die Platte nicht ganz annahm (Eintrag wie im Journal): Sein Bereich wartet
        self._versucht = 0                # unlesbare Stellen, bei denen es am Ende noch einmal versucht wurde
        self._kopf_an = None              # Stelle der neuesten sicher geschriebenen Kopf-Kopie
        self._kopf_fest = True            # False: Der Kopf auf der Platte ist vielleicht noch der alte – vor dem nächsten Schritt schreiben
        self._karte_sperre = threading.Lock()
        self._schritt_sperre = threading.RLock()      # nie zwei Umwandlungsschritte gleichzeitig, auch nicht aus verschiedenen Fäden
        self._cv = threading.Condition()
        self._busy = None
        self._aktiv = {}
        self._ioid = 0
        self.stat = {"gelesen": 0, "geschrieben": 0, "letzte_io": 0.0, "umgewandelt": 0, "unlesbar": 0, "unbekannt": 0}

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
    def zu_neu(traeger) -> bool:
        """Liegt an einer der beiden Stellen ein Kopf einer neueren Tropfen-Version?"""
        for pos in (K.aufteilung(traeger.size, traeger.bs)["meta_start"] * traeger.bs, traeger.size - K.HDR):
            try:
                if K.kopf_zu_neu(traeger.read(pos, K.HDR)):
                    return True
            except OSError:
                pass
        return False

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
                "ordner": k.get("ordner", ""), "ordner_zustand": k.get("ordner_zustand", ""),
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
            self._kopf_fest = False
            self.kopf["seq"] = int(self.kopf.get("seq", 0)) + 1
            blob = K.kopf_bytes(self.kopf, self.master)
            d = K.kopf_parsen(blob)
            if d is None:                            # nie etwas schreiben, das sich danach nicht mehr lesen ließe
                raise K.KopfFehler("Der neue Kopf ist nicht lesbar – nichts verändert")
            # Zuerst über die ältere (oder kaputte) der beiden Kopien, nie über die einzige neueste: Fällt dabei der Strom aus, bliebe sonst nur
            # ein Kopf von früher übrig – und der passt vielleicht nicht mehr zu dem, was schon umgewandelt ist.
            for pos in sorted((self.meta_off, self.t.size - K.HDR), key=lambda p: p == self._kopf_an):
                self.t.write(pos, self._kopf_blob(pos, blob))
                self.t.flush()
                self._kopf_an = pos
            self.kopf = d
            self.kopien = [(self.meta_off, d), (self.t.size - K.HDR, d)]
            self._kopf_fest = True

    def _kopf_blob(self, _stelle: int, blob: bytes) -> bytes:
        """So steht der Kopf an dieser Stelle auf dem Träger (ein Geheimfach verschlüsselt ihn ganz)."""
        return blob

    # ------------------------------------------------------------------ Entsperren
    @property
    def format(self) -> int:
        return int(K.format_von(self.kopf))

    def entsperren(self, geheimnis) -> bool:
        """Schlüsselbund (dict, ab Format 2), Wiederherstellungsschlüssel (Text: 512 Zeichen bzw. 48 Ziffern bei
           Format 1), Schlüssel-Bytes (auto/datei) oder – nur Format 1 – Passwort. True = offen."""
        if self.offen:
            return True
        if isinstance(geheimnis, dict):
            arten = ("bund",)
        elif isinstance(geheimnis, (bytes, bytearray)):
            arten = ("auto", "datei")
        elif K.wh2_lesen(geheimnis) is not None:
            arten = ("wiederherstellung2",)
        elif K.wh_aussehen(geheimnis):
            arten = ("wiederherstellung",)
        else:
            arten = ("passwort",)
        gesehen, heil = set(), 0              # beide Kopien haben meist dieselben Plätze: jeden nur einmal probieren
        kaputt = []                           # (Grok A7) beschädigte Plätze überspringen – die anderen gehen weiter
        for _pos, d in sorted(self.kopien, key=lambda pd: -pd[1].get("seq", 0)):
            for s in d.get("slots", []):
                key = K.canon(s) if isinstance(s, dict) else repr(s)   # ganzer Inhalt: ein beschädigter Platz in Kopie A
                                                                        # darf den heilen gleichen Platz in Kopie B nicht verdecken
                if s.get("art") in arten and key not in gesehen:
                    gesehen.add(key)
                    try:
                        m = K.slot_oeffnen(bytes.fromhex(d["uuid"]), s, geheimnis)
                    except K.KopfFehler as e:
                        kaputt.append(str(e)); continue
                    if m:
                        self._mit_master(m)
                        return True
                    heil += 1
        # (Grok R-3) Ein heiler Platz, der nicht aufging, heißt: falscher Schlüssel – auch wenn daneben einer beschädigt ist
        if kaputt and not heil:
            raise K.KopfFehler(f"Kein passender Schlüsselplatz – {len(kaputt)} Platz/Plätze dafür sind beschädigt und wurden "
                               f"übersprungen ({kaputt[0]}). Mit einem anderen Schlüssel (z. B. dem Wiederherstellungsschlüssel) "
                               "versuchen.")
        return False

    def _mit_master(self, m: bytes):
        echt = [(p, d) for p, d in self.kopien if K.kopf_echt(d, m)]
        if not echt:
            raise K.KopfFehler("Kopf ist nicht echt (wurde verändert oder ist beschädigt)")
        self._kopf_an, kopf = max(echt, key=lambda pd: pd[1].get("seq", 0))
        fmt = int(K.format_von(kopf))
        if len(m) != K.MASTER_LEN.get(fmt, -1):          # ab Format 2 drei Schichten (S1, S2, S3), Format 6 sieben, Format 1 = eine
            raise K.KopfFehler("Hauptschlüssel passt nicht zum Laufwerk-Format")
        xts = sektor_verfahren(kopf, m, self.bs)         # unbekanntes Verfahren: Fehler, bevor irgendetwas offen ist
        self.kopf = kopf
        self.master = m
        self.xts = xts
        self._journal_laden()
        if self.kopf.get("nachtrag"):
            try:
                self._nachtrag()
            except OSError:                          # dann beim nächsten Zugriff darauf
                pass
        if not self.t.nur_lesen and (len(self.kopien) < 2 or self.kopien[0][1] != self.kopien[1][1]):
            try:                                     # eine Kopie ist alt oder kaputt (Stromausfall): gleich wieder zwei gleiche
                self._kopf_schreiben()
            except OSError:
                pass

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
        z, self._haengt = self.kopf.get("zustand"), None
        if z == "fertig":
            self.grenze = self.lay["daten"]
        elif z == "klar":
            self.grenze = 0
        elif z in ("verschluesseln", "entschluesseln"):
            best = fehler = None
            for i in (0, 1):
                try:
                    j = K.journal_parsen(self.t.read(self._jslot(i), K.JSLOT), self.master)
                except OSError as ex:                # Strom weg, genau während dieser Platz geschrieben wurde: dann gilt der andere
                    fehler = ex
                    continue
                if j and j.get("modus") == z and (best is None or j["seq"] > best["seq"]):
                    best = j
            if best is None:
                raise fehler or K.KopfFehler("Journal fehlt oder ist beschädigt – Umwandlung kann nicht fortgesetzt werden")
            self.grenze, self.jseq = int(best["grenze"]), int(best["seq"])
            self._karte_laden()
            self._haengt = best.get("offen")
            if self._haengt:
                try:
                    self._wiederholen(im_journal=True)
                except OSError:                      # nimmt die Platte gerade nichts an: Alles andere bleibt lesbar, dieses Stück wartet
                    pass
        else:
            raise K.KopfFehler(f"Unbekannter Zustand: {z}")

    def _journal_schreiben(self, offen):
        nr = self.jseq + 1
        body = {"seq": nr, "modus": self.kopf["zustand"], "grenze": self.grenze, "offen": offen}
        self.t.write(self._jslot(nr % 2), K.journal_bytes(body, self.master))
        self.t.flush()
        self.jseq = nr                               # erst jetzt: Schlägt es fehl, geht der nächste Versuch an dieselbe Stelle, nie über den
                                                     # letzten heilen Eintrag
    def _wiederholen(self, im_journal: bool = False):
        """Offenen Schritt zu Ende bringen (nach Absturz, Stromausfall oder wenn die Platte ihn nicht annahm). im_journal: Der Eintrag kommt
           gerade von dort. Sonst ist nicht sicher, ob er auf der Platte steht – ohne ihn darf an dem Stück nichts verändert werden."""
        offen = self._haengt
        cs, n, ohne = int(offen["start"]), int(offen["anzahl"]), offen.get("ohne") or []       # ohne: [[Sektor ab cs, Anzahl, was danach dort steht], …]
        vor = self.kopf["zustand"] == "verschluesseln"
        if (cs != self.grenze if vor else cs + n != self.grenze) or n <= 0 or n * self.bs > K.CHUNK and not offen.get("leer") \
                or cs < 0 or cs + n > self.lay["daten"] or any(a < 0 or k <= 0 or a + k > n for a, k, _w in ohne):
            raise K.KopfFehler("Journal-Eintrag passt nicht")
        if offen.get("leer"):                        # hier gab es nichts zu retten, nur der Vermerk fehlt
            self._schritt_fertig(offen)
            return
        def klar(roh):                               # Umwandlung, die vor dem 23.12.2026 begann: für die Stelle im Journal verschlüsselt
            return self.xts.decrypt(roh, self.meta_sec + K.OFF_JDATA // self.bs)
        gleich = offen.get("art") == "geheim"        # der Geheimtext, wie er an seine Stelle gehört
        roh, weg, heil = self._journal_lesen(self.meta_off + K.OFF_JDATA, n, lambda b: K.daten_mac(self.master, b if gleich else klar(b)) == offen.get("mac"))
        geheim = roh if gleich else self.xts.encrypt(klar(roh), cs)
        if not im_journal:
            self._journal_schreiben(offen)
        if heil:
            alle = ohne
            self._schreiben_ohne(cs, geheim if vor else self.xts.decrypt(geheim, cs), ohne)
        else:
            alle = self._retten(cs, n, geheim, weg, ohne, vor)
        self._schritt_fertig(dict(offen, ohne=alle))
        self.stat["unbekannt"] += (sum(k for _a, k, _w in alle) - sum(k for _a, k, _w in ohne)) * self.bs

    def _journal_lesen(self, pos: int, n: int, echt) -> tuple:
        """n Sektoren aus dem Journal → (Bytes, unlesbare Stellen darin, stimmt alles?). Stimmt es nicht, noch zwei Versuche: Vielleicht hat sich nur
           das Kabel verschluckt."""
        for _ in range(3):
            roh, weg = self._vorsichtig_lesen(pos // self.bs, n)
            if not weg and echt(roh):
                return roh, weg, True
        if not self._kopien_lesen():                 # nicht nur das Journal, die ganze Platte antwortet gerade nicht: später noch einmal
            raise OSError(errno.EIO, "Die Festplatte antwortet nicht")
        return roh, weg, False

    def _retten(self, cs: int, n: int, geheim: bytes, weg: list, ohne: list, vor: bool) -> list:
        """Das Journal des offenen Schritts stimmt nicht: Die Platte hatte es als gesichert gemeldet und dann doch verloren, oder sie kann es nicht mehr
           lesen. Sicher ist trotzdem das meiste, Sektor für Sektor: Steht dort genau das, was im Journal steht, ist es schon Geheimtext. Ergibt
           das Journal entschlüsselt genau das, was dort steht, ist es noch Klartext. Zufällig passt beides nie. Was danach unklar bleibt,
           gilt als UNBEKANNT und wird nicht angefasst. → alle ausgelassenen Stellen (wie im Journal)"""
        bs, je = self.bs, KLEIN // self.bs
        da, defekt = self._vorsichtig_lesen(cs, n, [[cs + a, k] for a, k, _w in ohne])
        klar, menge = self.xts.decrypt(geheim, cs), lambda st: {i for x in st for i in range(x[0], x[0] + x[1])}
        fehlt, schon = menge([*weg, *defekt]), menge(ohne)
        def sicher(i):
            x = slice(i * bs, (i + 1) * bs)
            return i not in fehlt and da[x] in (geheim[x], klar[x])
        frei = [a for a in range(0, n, je) if a not in schon]
        unklar = [a for a in frei if not all(sicher(i) for i in range(a, min(a + je, n)))]
        def stellen(einheiten):
            out = []
            for a in einheiten:
                k = min(je, n - a)
                if out and out[-1][0] + out[-1][1] == a:
                    out[-1][1] += k
                else:
                    out.append([a, k, UNBEKANNT])
            return out
        neu = stellen(unklar)
        if len(self.kopf.get("stellen") or ()) + len(ohne) + len(neu) > K.STELLEN_MAX:      # völlig durcheinander: lieber zu viel sperren
            neu = stellen([a for a in frei if unklar[0] <= a <= unklar[-1]])
        neu = sorted([*ohne, *neu])
        self._schreiben_ohne(cs, geheim if vor else klar, neu)
        return neu

    def _schritt_fertig(self, eintrag: dict):
        """Das Stück steht an seiner Stelle: sichern, ausgelassene Stellen in den Kopf, Grenze weiter, im Journal als erledigt vermerken.
           Klappt etwas davon nicht, gilt der Schritt weiter als offen – sonst schriebe ihn das Journal später über neuere Daten."""
        self.t.flush()
        cs, n = eintrag["start"], eintrag["anzahl"]
        neu = [[cs + a, k, was] for a, k, was in eintrag.get("ohne") or () if was != NORMAL]
        with self._cv:
            if neu or self._stellen_in(cs, n):
                self._stellen_ersetzen(cs, n, neu)
                self._kopf_schreiben()
            alt, self.grenze = self.grenze, cs + n if self.kopf["zustand"] == "verschluesseln" else cs
        try:
            self._journal_schreiben(None)
        except BaseException:
            with self._cv:
                self.grenze = alt
            raise
        self._haengt = None
        self.stat["unlesbar"] += sum(k for _a, k, was in neu if was != UNBEKANNT) * self.bs

    # ------------------------------------------------------------------ Defekte Stellen
    def _vorsichtig_lesen(self, cs: int, n: int, bekannt=()) -> tuple:
        """n Sektoren ab cs → (Bytes, unlesbare Stellen [[Sektor ab cs, Anzahl], …]; dort Nullen). Sonst käme eine Umwandlung an einer
           einzigen defekten Stelle nie vorbei. bekannt: Stellen [[Sektor, Anzahl, …], …], die gar nicht erst gelesen werden (dort Nullen) – an jeder
           defekten versucht es die Platte sonst wieder sekundenlang."""
        weglassen, fehler = {(a + i - cs) * self.bs for a, k, *_ in bekannt for i in range(0, k, KLEIN // self.bs)}, None
        if not weglassen:
            try:
                return self.t.read(cs * self.bs, n * self.bs), []
            except OSError as ex:
                fehler = ex
        raus, ohne, menge, ab = bytearray(n * self.bs), [], 0, cs * self.bs
        for a in range(0, len(raus), GROB):
            b = min(a + GROB, len(raus))
            if weglassen.isdisjoint(range(a, b, KLEIN)):
                try:
                    raus[a:b] = self.t.read(ab + a, b - a)
                    continue
                except OSError:
                    pass
            for c in range(a, b, KLEIN):
                d = min(c + KLEIN, b)
                if c in weglassen:
                    continue
                try:
                    raus[c:d] = self.t.read(ab + c, d - c)
                except OSError as ex:
                    menge += d - c
                    if menge > min(DEFEKT_MAX, K.CHUNK // 4):
                        raise (fehler or ex) from None
                    ohne.append([c // self.bs, (d - c) // self.bs])
        return bytes(raus), ohne

    def _auslassen(self, cs: int, n: int, unlesbar: list, vor: bool) -> list:
        """Was in diesem Stück unverändert bleibt: [[Sektor ab cs, Anzahl, was danach dort steht], …]. Unlesbar: beim Verschlüsseln noch Klartext, beim
           Entschlüsseln noch Geheimtext. Beim Entschlüsseln außerdem, was schon seit dem Verschlüsseln Klartext ist – das ist danach NORMAL."""
        je, was, out = KLEIN // self.bs, {}, []
        for a, k, art in self._stellen_in(cs, n):
            e = min(a + k, cs + n)
            for i in range(max(a, cs), e, je):
                was[i - cs] = (min(e - i, je), UNBEKANNT if art == UNBEKANNT else KLARTEXT if vor else NORMAL)
        for a, k in unlesbar:
            was.setdefault(a, (k, KLARTEXT if vor else GEHEIM))
        for a, (k, w) in sorted(was.items()):
            if out and out[-1][0] + out[-1][1] == a and out[-1][2] == w:
                out[-1][1] += k
            else:
                out.append([a, k, w])
        sonst = len(self.kopf.get("stellen") or ()) - len(self._stellen_in(cs, n))
        if unlesbar and sonst + sum(w != NORMAL for _a, _k, w in out) > K.STELLEN_MAX:
            raise OSError(errno.EIO, "Die Festplatte hat zu viele unlesbare Stellen")
        return out

    def _schreiben_ohne(self, cs: int, daten: bytes, ohne: list):
        """Ein Stück an seine Stelle schreiben, die unlesbaren Stellen auslassen."""
        mv, p = memoryview(daten), 0
        for a, k, _w in [*ohne, (len(daten) // self.bs, 0, 0)]:
            if a > p:
                self.t.write((cs + p) * self.bs, mv[p * self.bs:a * self.bs])
            p = a + k

    def _stellen_in(self, s: int, n: int) -> list:
        """Unlesbare Stellen im Bereich [s, s+n): [[Sektor, Anzahl, was dort steht], …]"""
        return [x for x in self.kopf.get("stellen") or () if x[0] < s + n and s < x[0] + x[1]]

    def _stellen_ersetzen(self, s: int, n: int, neu: list):
        """Einträge im Bereich durch neue ersetzen. Den Kopf schreibt der Aufrufer."""
        rest = list(neu)
        for a, k, was in self.kopf.get("stellen") or ():
            e = a + k
            rest += [[x, y - x, was] for x, y in ((a, min(e, s)), (max(a, s + n), e)) if x < y]
        kopf = dict(self.kopf, stellen=sorted(rest))
        if not rest:
            del kopf["stellen"]
        K.stempeln(kopf)
        self.kopf = kopf

    def _mit_stellen(self, s: int, n: int, data, g: int, z: str):
        """Lesen oder Schreiben über unlesbare Stellen hinweg (selten, darf langsam sein). Gelesen wird, was dort wirklich steht – meist kommt
           ein Lesefehler. Neu beschrieben ist die Stelle wieder normal."""
        bs, je = self.bs, KLEIN // self.bs
        with self._cv:
            if self._nachtrag_in(s, n):
                self._nachtrag()
            stellen = self._stellen_in(s, n)
            if data is None:
                raus, p = [], s
                for a, k, was in stellen + [[s + n, 0, NORMAL]]:
                    x, y = max(a, s), min(a + k, s + n)
                    if x > p:
                        raus.append(self._lesen_wie(p, x - p, g, z))
                    if y > x:
                        if was == UNBEKANNT:
                            raise OSError(errno.EIO, "Was hier stand, ist verloren (Stromausfall beim Umwandeln)")
                        roh = self.t.read(x * bs, (y - x) * bs)
                        raus.append(roh if was == KLARTEXT else self.xts.decrypt(roh, x))
                    p = max(p, y)
                return b"".join(raus)
            mv, p, einheiten = memoryview(data), s, []
            for a, k, _was in stellen:
                for u in range(max(a, s) // je * je, min(a + k, s + n), je):       # ganze Einheiten zu 4 KiB, so stehen sie auch in der Liste
                    e = min(u + je, self.lay["daten"])
                    x, y = max(u, s), min(e, s + n)
                    alt = bytearray((e - u) * bs) if x == u and y == e else bytearray(self._mit_stellen(u, e - u, None, g, z))
                    alt[(x - u) * bs:(y - u) * bs] = mv[(x - s) * bs:(y - s) * bs]
                    einheiten.append((u, bytes(alt)))
                    if x > p:
                        self._schreiben_wie(p, mv[(p - s) * bs:(x - s) * bs], g, z)
                    p = y
            if s + n > p:
                self._schreiben_wie(p, mv[(p - s) * bs:], g, z)
            self._stellen_schreiben(einheiten, g, z)

    def _stellen_schreiben(self, einheiten: list, g: int, z: str):
        """Unlesbare Stellen neu beschreiben: [(Sektor, Klartext), …]. Danach steht dort dasselbe wie ringsum, und der Eintrag im Kopf fällt weg. Beides
           geht nicht auf einmal – darum zuerst ins kleine Journal."""
        hoechstens = K.NACHTRAG // KLEIN
        for i in range(0, len(einheiten), hoechstens):
            if self.kopf.get("nachtrag"):            # ein früherer wartet noch: Erst wenn der erledigt ist, wird sein Journal frei
                self._nachtrag()
            teil = einheiten[i:i + hoechstens]
            neu = b"".join(self.xts.encrypt(d, u) if self._teile(u, 1, g, z)[0][2] else d for u, d in teil)
            self.t.write(self.meta_off + K.OFF_NACHTRAG, neu)
            self.t.flush()
            self.kopf = dict(self.kopf, nachtrag={"wo": [[u, len(d) // self.bs] for u, d in teil], "mac": K.daten_mac(self.master, neu)})
            self._kopf_schreiben()
            self._nachtrag(neu)

    def _nachtrag_in(self, s: int, n: int) -> bool:
        """Wartet im Bereich [s, s+n) noch ein angefangenes Beschreiben?"""
        return any(u < s + n and s < u + k for u, k in (self.kopf.get("nachtrag") or {"wo": ()})["wo"])

    def _nachtrag(self, neu: bytes = None):
        """Angefangenes Beschreiben unlesbarer Stellen zu Ende bringen (auch nach einem Stromausfall)."""
        with self._cv:
            nt, heil, p = self.kopf.get("nachtrag"), True, 0
            if not nt:                               # ein anderer Faden war schneller
                return
            if not self._kopf_fest:                  # erst wenn der Vermerk sicher steht, darf an den Stellen etwas verändert werden
                self._kopf_schreiben()
            if neu is None:
                neu, _weg, heil = self._journal_lesen(self.meta_off + K.OFF_NACHTRAG, sum(k for _u, k in nt["wo"]), lambda b: K.daten_mac(self.master, b) == nt["mac"])
            for u, k in nt["wo"] if heil else ():
                self.t.write(u * self.bs, neu[p:p + k * self.bs])
                p += k * self.bs
            self.t.flush()
            alt = self.kopf
            for u, k in nt["wo"]:                    # Ist das Journal kaputt, weiß niemand, ob dort das Alte oder das Neue steht
                self._stellen_ersetzen(u, k, [] if heil else [[u, k, UNBEKANNT]])
            self.kopf.pop("nachtrag")
            try:
                self._kopf_schreiben()
            except BaseException:                    # gilt weiter – sonst schriebe ihn der alte Vermerk später über neuere Daten
                self.kopf = dict(alt, seq=self.kopf["seq"])
                raise
            if not heil:
                self.stat["unbekannt"] += sum(k for _u, k in nt["wo"]) * self.bs

    def _zufall(self, a: int, m: int):
        """Leeres Stück mit Zufall überschreiben. Einzelne Stellen, die die Platte nicht beschreibt, sind egal: Dort lag nichts mehr."""
        try:
            self.t.write(a * self.bs, os.urandom(m * self.bs))
            return
        except OSError as ex:
            fehler = ex
        menge = 0
        for c in range(0, m * self.bs, KLEIN):
            d = min(KLEIN, m * self.bs - c)
            try:
                self.t.write(a * self.bs + c, os.urandom(d))
            except OSError:
                menge += d
                if menge > min(DEFEKT_MAX, K.CHUNK // 4):
                    raise fehler from None

    # ------------------------------------------------------------------ Belegungskarte (kopf.py, Format 4)
    @property
    def stueck(self) -> int:
        """Sektoren eines Stücks der Karte (= ein Umwandlungsschritt)."""
        return K.CHUNK // self.bs

    def stuecke(self) -> int:
        return -(-self.lay["daten"] // self.stueck)

    def _karte_laden(self):
        k = self.kopf.get("karte")
        self.karte, self._kennung = None, b""
        if not k:
            return
        self._kennung, self.gruendlich = bytes.fromhex(k["id"]), k["gruendlich"]
        schluessel, karte, n = K.mac_key(self.master), bytearray(), self.stuecke()
        for nr in range(-(-n // K.KSTUECKE)):
            try:
                seite = self.t.read(self.meta_off + K.OFF_KARTE + nr * K.KSEITE, K.KSEITE)
            except OSError:                          # wie eine kaputte Seite: alles belegt
                seite = b""
            karte += K.karte_lesen(seite, self._kennung, nr, schluessel)
        self.karte = karte[:n]

    @staticmethod
    def _karte_schreiben(traeger, meta_off: int, karte, kennung: bytes, schluessel: bytes, von: int = 0, bis: int = None):
        """Die Seiten mit den Stücken von ... bis (ohne Leeren der Puffer)."""
        bis = len(karte) if bis is None else bis
        for nr in range(von // K.KSTUECKE, (bis - 1) // K.KSTUECKE + 1):
            a = nr * K.KSTUECKE
            traeger.write(meta_off + K.OFF_KARTE + nr * K.KSEITE, K.karte_seite(kennung, nr, karte[a:a + K.KSTUECKE], schluessel))

    def _belegen(self, s: int, n: int, g: int, z: str):
        """Windows schreibt gleich in [s, s+n): Leere Stücke, die noch nicht dran waren, gelten ab jetzt als belegt – erst fest auf der
           Platte vermerkt, dann kommen die Daten (nach einem Stromausfall würde das Stück sonst übersprungen). Gleich ein paar
           Stücke im Voraus, damit eine große Datei nicht für alle 16 MiB einmal warten muss."""
        if self._aufnahme is not None:
            von, bis = s // self.stueck, (s + n - 1) // self.stueck + 1
            self._aufnahme[von:bis] = b"\x01" * (bis - von)
        a, b = (max(s, g), s + n) if z == "verschluesseln" else (s, min(s + n, g))
        if self.karte is None or a >= b:             # schon umgewandelter Teil: die Karte zählt dort nicht mehr
            return
        von, bis = a // self.stueck, (b - 1) // self.stueck + 1
        with self._karte_sperre:                     # wer hier wartet, geht erst weiter, wenn der Vermerk fest auf der Platte ist
            karte = self.karte
            if karte is None or 0 not in karte[von:bis]:
                return
            bis = min(bis + 7, len(karte))
            neu = karte[:]                           # gilt erst, wenn es auf der Platte steht (schlägt das fehl, wird auch nicht geschrieben)
            neu[von:bis] = b"\x01" * (bis - von)
            self._karte_schreiben(self.t, self.meta_off, neu, self._kennung, K.mac_key(self.master), von, bis)
            self.t.flush()
            karte[von:bis] = neu[von:bis]

    def karte_aufnehmen(self):
        """Ab jetzt merken, wohin geschrieben wird (nur im Speicher). Danach das Dateisystem fragen, was belegt ist, und beides an
           entschluesseln_starten geben – so fehlt nichts, was währenddessen dazukommt."""
        with self._cv:
            self._aufnahme = bytearray(self.stuecke())

    # ------------------------------------------------------------------ Anlegen
    @classmethod
    def anlegen(cls, traeger, name: str, schutz, zustand: str = "fertig", extra: dict = None, kdf: dict = None,
                mit_wh: bool = True, fmt: int = K.FORMAT, karte=None, gruendlich: bool = True):
        """Neues Tropfen-Laufwerk auf dem Träger. schutz = [(art, geheimnis, bezeichnung), …] – ab Format 2
           („bund“, Schlüsselbund S1/S2/S3 + Zusatzschlüssel). zustand „fertig“ (Inhalt egal, z. B. neuer Container)
           oder „verschluesseln“ (vorhandene Daten bleiben, werden im Hintergrund verschlüsselt).
           mit_wh: Wiederherstellungsschlüssel anlegen (ab Format 2: 512 Zeichen, Format 1: 48 Ziffern) – oder gleich der fertige Text
           (kopf.wh2_neu), wenn er schon vorher gesichert wurde.
           karte (nur „verschluesseln“): je 16-MiB-Stück 1 = belegt, 0 = leer; None = alles umwandeln. gruendlich: leere Stücke mit
           Zufall überschreiben, sonst überspringen.
           Gibt (Laufwerk, Wiederherstellungsschlüssel-Text oder "") zurück.
           Schreibt NUR in den Verwaltungsbereich (letzte 32 MiB) – der Datenbereich bleibt unberührt."""
        if zustand not in ("fertig", "verschluesseln"):
            raise ValueError(zustand)
        if fmt not in K.FORMATE:
            raise ValueError(fmt)
        if fmt not in (K.FORMAT, K.FORMAT_MEHR) and not K.ALTFORMAT_ANLEGEN:
            raise K.KopfFehler("Neue Laufwerke gibt es nur mit S1 → S2 → S3 und dem ganzen Schlüsselbund. Das alte Format "
                               "(ein Passwort, eine Schicht) wird nur noch geöffnet, nicht mehr angelegt.")
        if not schutz and not mit_wh:
            raise K.KopfFehler("Ohne Schlüssel ginge das Laufwerk nie wieder auf")
        bs = traeger.bs
        lay = K.aufteilung(traeger.size, bs)
        meta_off, meta_sec = lay["meta_start"] * bs, lay["meta_start"]
        master, vid = K.master_neu(fmt), os.urandom(16)
        slots = [K.slot_neu(vid, master, art, g, bez, kdf) for art, g, bez in schutz]
        wh_txt = ""
        if mit_wh and fmt >= 2:
            wh_txt = mit_wh if isinstance(mit_wh, str) else K.wh2_neu()
            slots.append(K.slot_neu(vid, master, "wiederherstellung2", wh_txt, "Wiederherstellungsschlüssel"))
        elif mit_wh:
            wh_raw, wh_txt = K.wh_neu()
            slots.append(K.slot_neu(vid, master, "wiederherstellung", wh_raw, "Wiederherstellungsschlüssel"))
        body = {"v": fmt, "uuid": vid.hex(), "name": str(name)[:60] or "Tropfen", "bs": bs,
                "sektoren": lay["sektoren"], "daten": lay["daten"], "meta": K.META,
                "chiffre": K.CHIFFRE[fmt],
                "zustand": zustand, "seq": 0, "erstellt": K.jetzt(), "slots": slots,
                "disk_guid": str(_uuid.uuid4()), "part_guid": str(_uuid.uuid4())}
        body.update(extra or {})
        x = sektor_verfahren(body, master, bs)
        head, tail = K.gpt_bauen(bs, lay["virt"], lay["pad"], lay["pad"] + lay["daten"] - 1,
                                 body["disk_guid"], body["part_guid"], body["name"])
        traeger.write(meta_off + K.OFF_HEAD, x.encrypt(head, meta_sec + K.OFF_HEAD // bs))
        traeger.write(meta_off + K.OFF_TAIL, x.encrypt(tail, meta_sec + K.OFF_TAIL // bs))
        traeger.write(meta_off + K.OFF_JHDR, bytes(2 * K.JSLOT))
        if zustand == "verschluesseln":
            j = {"seq": 1, "modus": zustand, "grenze": 0, "offen": None}
            traeger.write(meta_off + K.OFF_JHDR + K.JSLOT, K.journal_bytes(j, master))
            K.stempeln(body)
            if karte is not None:
                if len(karte) != -(-lay["daten"] // (K.CHUNK // bs)):
                    raise ValueError("Belegungskarte passt nicht zur Größe")
                kennung = os.urandom(8)
                body["karte"] = {"id": kennung.hex(), "gruendlich": bool(gruendlich)}
                cls._karte_schreiben(traeger, meta_off, karte, kennung, K.mac_key(master))
        traeger.flush()
        blob = K.kopf_bytes(body, master)
        traeger.write(meta_off, blob)
        traeger.flush()
        traeger.write(traeger.size - K.HDR, blob)
        traeger.flush()
        # Gleich die Probe, so wie später: Kopf vom Datenträger lesen und mit jedem einzelnen Schlüssel öffnen. Erst danach wird
        # etwas verschlüsselt oder ein Original gelöscht.
        for g in [g for _art, g, _bez in schutz] + ([wh_txt] if wh_txt else []):
            probe = cls(traeger)
            if not probe.entsperren(g) or probe.master != master:
                raise K.KopfFehler("Das neue Laufwerk ging bei der Probe nicht wieder auf – es wurde nichts verschlüsselt und "
                                   "nichts gelöscht.")
            probe.sperren()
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
            h = self._haengt
            if h and s < h["start"] + h["anzahl"] and h["start"] < s + n:      # halb umgewandelt: weder das eine noch das andere wäre richtig
                raise OSError(errno.EIO, "Dieser Teil wartet auf die Platte (die Umwandlung ist dort angehalten)")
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

    def _lesen_wie(self, s: int, n: int, g: int, z: str) -> bytes:
        """[s, s+n) von der Platte lesen und entschlüsseln, was bei Grenze g im Zustand z verschlüsselt ist"""
        bs, raw, parts = self.bs, self.t.read(s * self.bs, n * self.bs), []
        for a, k, enc in self._teile(s, n, g, z):
            chunk = raw[(a - s) * bs:(a - s + k) * bs]
            parts.append(self.xts.decrypt(chunk, a) if enc else chunk)
        return parts[0] if len(parts) == 1 else b"".join(parts)

    def _schreiben_wie(self, s: int, data, g: int, z: str):
        bs, mv, parts = self.bs, memoryview(data), []
        for a, k, enc in self._teile(s, len(data) // bs, g, z):
            chunk = mv[(a - s) * bs:(a - s + k) * bs]
            parts.append(self.xts.encrypt(chunk, a) if enc else bytes(chunk))
        self.t.write(s * bs, parts[0] if len(parts) == 1 else b"".join(parts))

    def _daten(self, s: int, n: int, data=None):
        tok = self._io_beginnen(s, n)
        try:
            _id, g, z = tok
            if data is not None and (self.karte is not None or self._aufnahme is not None):
                self._belegen(s, n, g, z)
            if self.kopf.get("stellen") and self._stellen_in(s, n):
                return self._mit_stellen(s, n, data, g, z)
            if data is None:
                return self._lesen_wie(s, n, g, z)
            self._schreiben_wie(s, data, g, z)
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
        if self.nur_lesen or self.t.nur_lesen:
            raise PermissionError("Laufwerk ist schreibgeschützt")
        if self.schutz_an:
            raise Geschuetzt("Schreibgeschützt bis zum Sperren (Geheimfach)")
        bs, n = self.bs, len(data) // self.bs
        if len(data) % bs:
            raise ValueError("Nur ganze Sektoren")
        mv, v = memoryview(data), lba
        if self.schutz and any(art == "daten" and a < sum(self.schutz) and self.schutz[0] < a + k for art, a, k in self._segmente(lba, n)):
            self.schutz_an = True                    # Das Dateisystem hält das jetzt für geschrieben. Weiter geschrieben würde es nur durcheinander
            raise Geschuetzt("Dort liegt das Geheimfach")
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
    def arbeit(self) -> tuple:
        """(erledigt, gesamt) der laufenden Umwandlung in Byte Lesen und Schreiben: Ein belegtes Stück wird gelesen, ins Journal und an
           seine Stelle geschrieben (dreimal), ein leeres bei „gründlich“ nur überschrieben (einmal), sonst übersprungen."""
        z, je, karte = self.kopf.get("zustand"), self.stueck, self.karte
        n, g = self.stuecke(), self.grenze
        if z not in ("verschluesseln", "entschluesseln"):
            return 1, 1
        von, bis = (0, g // je) if z == "verschluesseln" else (-(-g // je), n)      # fertige Stücke
        leer = 1 if self.gruendlich and z == "verschluesseln" else 0
        def last(a, b):
            k = b - a if karte is None else karte.count(1, a, b)
            return (3 * k + leer * (b - a - k)) * K.CHUNK
        return last(von, bis), max(1, last(0, n))

    def fortschritt(self) -> float:
        """Anteil verschlüsselt (0 … 1) – während einer Umwandlung gemessen an der Arbeit (leere Stücke zählen wenig)."""
        z = self.kopf.get("zustand")
        if z == "fertig":
            return 1.0
        if z == "klar":
            return 0.0
        fertig, gesamt = self.arbeit()
        return fertig / gesamt if z == "verschluesseln" else 1.0 - fertig / gesamt

    @property
    def erster_schritt(self) -> int:
        """Sektoren des ersten Schritts (mit dem Bootsektor) – beim Entschlüsseln kommt er erst ganz am Ende dran."""
        return min(self.lay["daten"], self.stueck)

    @property
    def wandelt(self) -> bool:
        return self.kopf.get("zustand") in ("verschluesseln", "entschluesseln")

    def entschluesseln_starten(self, belegt=None):
        """Tropfen entfernen: alles zurück in Klartext (im Hintergrund, Laufwerk bleibt nutzbar). Geht auch, wenn erst ein Teil verschlüsselt
           ist – dann von dort aus zurück. belegt (nach karte_aufnehmen): was laut Dateisystem
           belegt ist, 1 je Stück – leere Stücke bleiben dann einfach stehen (dort liegt nur noch Zufall)."""
        if self.kopf.get("zustand") not in ("fertig", "verschluesseln"):
            raise K.KopfFehler("Das Laufwerk ist nicht verschlüsselt")
        with self._schritt_sperre, self._cv:
            self._busy = (0, self.lay["daten"])
            try:
                while self._aktiv:
                    self._cv.wait()
                if not self._kopf_fest:
                    self._kopf_schreiben()
                if self._haengt:                         # erst muss dieser Schritt zu Ende
                    self._wiederholen()
                if self.kopf.get("nachtrag"):
                    self._nachtrag()
                aufnahme, self._aufnahme = self._aufnahme, None
                karte = None                             # belegt laut Dateisystem ODER seit karte_aufnehmen beschrieben
                if belegt is not None and aufnahme is not None and len(belegt) == len(aufnahme):
                    karte = bytearray(a | b for a, b in zip(aufnahme, belegt))
                    karte[0] = karte[-1] = 1             # Bootsektor und sein Ersatz ganz am Ende
                if self.kopf["zustand"] == "fertig":
                    self.grenze, self.jseq = self.lay["daten"], 0
                    self.t.write(self.meta_off + K.OFF_JHDR, bytes(2 * K.JSLOT))
                # Mitten im Verschlüsseln bleibt dessen letzter Journal-Eintrag stehen, bis der Kopf umgeschaltet ist: Fällt vorher der Strom
                # aus, geht das Verschlüsseln dort weiter. (Seine Karte ist dann vielleicht schon überschrieben – das heißt: alles belegt.)
                kopf = dict(self.kopf, zustand="entschluesseln")
                kopf.pop("karte", None)
                K.stempeln(kopf)
                kennung = b""
                if karte is not None:
                    kennung = os.urandom(8)
                    kopf["karte"] = {"id": kennung.hex(), "gruendlich": False}
                    self._karte_schreiben(self.t, self.meta_off, karte, kennung, K.mac_key(self.master))
                alt, self.kopf = self.kopf, kopf
                try:
                    self._journal_schreiben(None)
                except BaseException:
                    self.kopf = alt
                    raise
                # Ab hier gilt der neue Stand, auch wenn der Kopf nicht ankommt: Vor und hinter der Grenze bedeutet beides dasselbe, und die
                # alte Karte passt nicht mehr zum alten Kopf (= alles belegt). schritt() schreibt ihn dann zuerst.
                self.karte, self._kennung, self.gruendlich, self._versucht = karte, kennung, False, 0
                self._kopf_schreiben()
            finally:
                self._busy = None
                self._cv.notify_all()

    def _leere(self, i: int, vor: bool, unten: int) -> int:
        """Wie viele Stücke ab i (in Laufrichtung, i eingeschlossen) nacheinander leer sind. Gründlich: höchstens vier auf einmal, damit
           Windows nicht lange auf eine Antwort aus diesem Bereich wartet."""
        if self.karte is None:
            return 0
        if vor:
            bis = min(len(self.karte), i + 4) if self.gruendlich else len(self.karte)
            j = self.karte.find(1, i, bis)
            return (bis if j < 0 else j) - i
        return i - max(self.karte.rfind(1, unten, i + 1), unten - 1)

    def schritt(self, untergrenze: int = 0) -> bool:
        """Einen Umwandlungsschritt: ein belegtes Stück (16 MiB) oder mehrere leere. False = nichts (mehr) zu tun.
           Verschlüsseln geht von vorn nach hinten, Entschlüsseln von hinten nach vorn; untergrenze hält das
           Entschlüsseln vor dem Anfang an (den Bootsektor macht Tropfen erst, wenn das Laufwerk getrennt ist)."""
        with self._schritt_sperre:
            return self._schritt(untergrenze)

    def _schritt(self, untergrenze: int) -> bool:
        z = self.kopf.get("zustand")
        d, bs, je = self.lay["daten"], self.bs, self.stueck
        if z not in ("verschluesseln", "entschluesseln"):
            return False
        vor, g = z == "verschluesseln", self.grenze
        if not self._kopf_fest:
            self._kopf_schreiben()
        if g >= d if vor else g <= 0:
            if self._noch_ein_versuch():
                return True
            self._umwandlung_ende()
            return False
        if not vor and g <= untergrenze:
            return False
        if self._haengt:                                 # die Platte nahm diesen Schritt nicht an: zuerst den
            self._haengt_nachholen()
            return True
        if self.kopf["v"] in (1, 2, 3):                  # vor dem 23.12.2026 begonnen: ab hier mit dem neuen Journal
            with self._cv:
                K.stempeln(self.kopf)
                self._kopf_schreiben()
        i, unten = (g if vor else g - 1) // je, -(-untergrenze // je)
        def bereich(k):                                  # k Stücke ab i in Laufrichtung → (erster Sektor, Anzahl)
            a, b = (g, min(d, (i + k) * je)) if vor else (max(untergrenze, (i - k + 1) * je), g)
            return a, b - a
        with self._cv:
            cs, n = bereich(max(1, self._leere(i, vor, unten)))
            self._busy = (cs, cs + n)
            while any(a < cs + n and cs < b for a, b in self._aktiv.values()):
                self._cv.wait()
            # erst jetzt zählt die Karte: Wer hier noch geschrieben hat, hat sein Stück vorher als belegt vermerkt
            leer = self._leere(i, vor, unten)
            cs, n = bereich(max(1, leer))
            self._busy = (cs, cs + n)
            self._cv.notify_all()
        try:
            if self._nachtrag_in(cs, n):                 # sonst käme er später über das, was gleich hier steht
                self._nachtrag()
            if leer:
                if vor and self.gruendlich:
                    for a in range(cs, cs + n, je):
                        self._zufall(a, min(je, cs + n - a))
                    self.stat["umgewandelt"] += n * bs
                self._haengt = {"start": cs, "anzahl": n, "leer": True}     # bis der Vermerk sicher steht
            else:
                while True:
                    raw, unlesbar = self._vorsichtig_lesen(cs, n, self._stellen_in(cs, n))
                    ohne = self._auslassen(cs, n, unlesbar, vor)
                    if len(K.canon(ohne)) < K.JSLOT - 512:
                        break
                    halb = n // 2 // (KLEIN // bs) * (KLEIN // bs)       # so viele einzelne Stellen passen nicht in einen Eintrag: kleinerer Schritt
                    cs, n = (cs, halb) if vor else (cs + halb, n - halb)
                hin, zurueck = (self.xts.encrypt, self.xts.decrypt) if vor else (self.xts.decrypt, self.xts.encrypt)
                neu = hin(raw, cs)
                if zurueck(neu, cs) != raw:              # gleich gibt es den alten Inhalt nur noch so – also vorher nachrechnen
                    raise K.KopfFehler("Der Prozessor hat sich verrechnet (die Gegenprobe stimmt nicht). An dieser Stelle wurde nichts "
                                       "verändert. Bitte den PC prüfen (Übertaktung, Arbeitsspeicher).")
                geheim = neu if vor else raw
                self.t.write(self.meta_off + K.OFF_JDATA, geheim)
                self.t.flush()
                eintrag = {"start": cs, "anzahl": n, "art": "geheim", "mac": K.daten_mac(self.master, geheim)}
                if ohne:
                    eintrag["ohne"] = ohne
                self._haengt = eintrag                   # ab hier kann das Journal den Schritt als offen führen
                self._journal_schreiben(eintrag)
                self._schreiben_ohne(cs, neu, ohne)
                self.stat["umgewandelt"] += n * bs
            self._schritt_fertig(self._haengt)
        finally:
            with self._cv:
                self._busy = None
                self._cv.notify_all()
        if (self.grenze >= d if vor else self.grenze <= 0) and not self.kopf.get("stellen"):
            self._umwandlung_ende()
        return True

    def _noch_ein_versuch(self) -> bool:
        """Ganz am Ende noch einmal die nächste unlesbare Stelle, Block für Block: Vielleicht gibt die Platte sie jetzt her (es war nur ein
           Wackelkontakt). False = alle versucht. Was übrig ist, bleibt im Kopf stehen."""
        stellen = self.kopf.get("stellen") or []
        if self._versucht >= len(stellen):
            return False
        (s, n, _was), je, da = stellen[self._versucht], KLEIN // self.bs, []
        with self._cv:
            self._busy = (s, s + n)
            while any(a < s + n and s < b for a, b in self._aktiv.values()):
                self._cv.wait()
            try:
                g, z = self.grenze, self.kopf["zustand"]
                for u in range(s, s + n, je):
                    try:
                        da.append((u, self._mit_stellen(u, min(je, s + n - u), None, g, z)))
                    except OSError:
                        pass
                self._stellen_schreiben(da, g, z)
            except OSError:
                pass
            finally:
                self._versucht = sum(x[0] < s + n for x in self.kopf.get("stellen") or ())      # was davon noch da ist, war jetzt dran
                self._busy = None
                self._cv.notify_all()
        return True

    def _haengt_nachholen(self):
        h = self._haengt
        with self._cv:
            self._busy = (h["start"], h["start"] + h["anzahl"])
        try:
            self._wiederholen()
        finally:
            with self._cv:
                self._busy = None
                self._cv.notify_all()

    def _umwandlung_ende(self):
        with self._cv:
            z = self.kopf["zustand"]
            self.kopf["zustand"] = "fertig" if z == "verschluesseln" else "klar"
            self.kopf.pop("karte", None)                 # die Karte wird nicht mehr gebraucht
            K.stempeln(self.kopf)
            self.grenze = self.lay["daten"] if z == "verschluesseln" else 0
            self._kopf_schreiben()
            self.karte = None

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
            if not any(s["art"] in ("passwort", "wiederherstellung", "wiederherstellung2", "bund") for s in rest):
                raise K.KopfFehler("Mindestens ein Schlüsselbund (bzw. Passwort) oder Wiederherstellungsschlüssel muss "
                                   "bleiben – sonst ginge das Laufwerk nie wieder auf")
            self.kopf["slots"] = rest
            self._kopf_schreiben()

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

    def wh_erneuern(self, txt: str = "") -> str:
        """Neuen Wiederherstellungsschlüssel erzeugen (der alte gilt danach nicht mehr). Ab Format 2: 512 Zeichen, auf Wunsch schon fertig
           und gesichert (txt aus kopf.wh2_neu)."""
        self._offen_pruefen()
        if self.format >= 2:
            txt = txt or K.wh2_neu()
            s = K.slot_neu(self.vid, self.master, "wiederherstellung2", txt, "Wiederherstellungsschlüssel")
        else:
            raw, txt = K.wh_neu()
            s = K.slot_neu(self.vid, self.master, "wiederherstellung", raw, "Wiederherstellungsschlüssel")
        with self._cv:
            self.kopf["slots"] = [x for x in self.kopf["slots"]
                                  if x["art"] not in ("wiederherstellung", "wiederherstellung2")] + [s]
            self._kopf_schreiben()
        return txt

    def wh_entfernen(self):
        """(3.9.7) Wiederherstellungsschlüssel ganz abschaffen (entweder keiner oder 512 Zeichen) – geht nur,
           wenn ein Schlüsselbund-Platz bleibt."""
        self._offen_pruefen()
        with self._cv:
            rest = [x for x in self.kopf["slots"] if x["art"] not in ("wiederherstellung", "wiederherstellung2")]
            if not any(x["art"] in ("bund", "passwort") for x in rest):
                raise K.KopfFehler("Ohne Wiederherstellungsschlüssel muss ein Schlüsselbund bleiben")
            self.kopf["slots"] = rest
            self._kopf_schreiben()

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

    def unklar(self) -> int:
        """So viele Byte sind verloren: Dort kommt ein Lesefehler, solange Tropfen da ist (UNBEKANNT)."""
        return sum(k for _a, k, was in self.kopf.get("stellen") or () if was == UNBEKANNT) * self.bs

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
    if Laufwerk.zu_neu(traeger):
        raise K.KopfFehler("Auf dem Laufwerk liegt ein Kopf einer neueren Tropfen-Version – bitte Tropfen aktualisieren. "
                           "Es wurde nichts verändert.")
    vorhanden = Laufwerk.erkennen(traeger)
    if vorhanden and vorhanden["uuid"] != d["uuid"]:
        raise K.KopfFehler("Auf dem Träger liegt ein anderes Tropfen-Laufwerk")
    vid = bytes.fromhex(d["uuid"])
    m, kaputt, heil = None, [], 0
    for s in d.get("slots", []):
        if isinstance(geheimnis, dict):
            art_ok = s["art"] == "bund"
        elif isinstance(geheimnis, (bytes, bytearray)):
            art_ok = s["art"] in ("auto", "datei")
        elif K.wh2_lesen(geheimnis) is not None:
            art_ok = s["art"] == "wiederherstellung2"
        else:
            art_ok = s["art"] == ("wiederherstellung" if K.wh_aussehen(geheimnis) else "passwort")
        if art_ok:
            try:                              # (Grok R-2) ein beschädigter Platz hält die anderen nicht auf – wie beim Entsperren
                m = K.slot_oeffnen(vid, s, geheimnis)
            except K.KopfFehler as e:
                kaputt.append(str(e)); continue
            if m:
                break
            heil += 1
    if not m and kaputt and not heil:
        raise K.KopfFehler(f"In der Sicherung ist jeder passende Schlüsselplatz beschädigt ({kaputt[0]}). Mit einem anderen "
                           "Schlüssel (z. B. dem Wiederherstellungsschlüssel) versuchen. Es wurde nichts verändert.")
    if not m or not K.kopf_echt(d, m):
        return False
    K.verfahren(d)                            # unbekanntes Verfahren: gar nicht erst zurückschreiben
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
    # Unlesbare Stellen: Es zählt, was der Kopf auf dem Laufwerk sagt, nicht der alte Stand aus der Sicherung (inzwischen kann dort Neues
    # stehen). Ist er kaputt, weiß es niemand mehr: Dann kommt an diesen Stellen ein Lesefehler, nie etwas Falsches.
    try:
        da = max((k for _p, k in Laufwerk(traeger).kopien if K.kopf_echt(k, m)), key=lambda k: k.get("seq", 0), default=None)
    except (K.KopfFehler, OSError):
        da = None
    felder = {k: da[k] for k in ("stellen", "nachtrag") if k in da} if da else \
        {"stellen": [[a, k, UNBEKANNT] for a, k, _was in d["stellen"]]} if d.get("stellen") else {}
    if felder != {k: d[k] for k in ("stellen", "nachtrag") if k in d}:
        d = {**{k: x for k, x in d.items() if k not in ("stellen", "nachtrag")}, **felder}
        K.stempeln(d)
        blob = K.kopf_bytes(d, m)
    traeger.write(meta_off, blob[:K.HDR])
    traeger.flush()
    traeger.write(traeger.size - K.HDR, blob[:K.HDR])
    traeger.flush()
    return True
