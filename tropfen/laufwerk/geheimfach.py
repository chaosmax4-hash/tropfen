"""(3.9.7) Geheimfach: ein zweites, verstecktes Laufwerk im freien Platz eines Tropfen-Laufwerks (wie das „Hidden Volume“ von VeraCrypt).

    äußeres Laufwerk (exFAT oder FAT32):   [ Dateien, die jeder sehen darf ][ freier Platz ............... ]
    darin, ganz am Ende:                                                    [ Geheimfach, eigener Schlüsselbund ]

Entsperrt wird immer dasselbe Laufwerk. Welcher Schlüsselbund eingegeben wird, entscheidet: Der eine öffnet den äußeren Teil, der andere das
Geheimfach. Wer nur den ersten kennt, sieht ein gewöhnliches Laufwerk mit freiem Platz, und dort steht Zufall. Das Geheimfach sieht genauso aus:

  • Vor dem Anlegen füllt Tropfen den ganzen freien Platz mit Zufall (wenn dort nicht schon überall welcher steht). Sonst fiele es auf.
  • Der Kopf des Geheimfachs hat keine Kennung und keine lesbare Stelle. Er steht zweimal an festen Orten (die letzten 64 KiB des Datenbereichs und
    32 MiB vor dessen Ende), jedes Mal anders verschlüsselt, damit nicht zwei gleiche Blöcke auffallen. Tropfen probiert den eingegebenen Schlüsselbund
    dort bei JEDEM Laufwerk, wenn er außen nicht passt, und sagt danach immer nur „stimmt nicht“.
  • Nichts davon steht in den Einstellungen, im Protokoll oder im Kopf des äußeren Laufwerks. Beide zeigen Windows dieselbe Kennung.

Aufbau des Geheimfachs: Es ist ein ganz normales Tropfen-Laufwerk (volume.py, Format 3 oder 6) auf einem Ausschnitt des Trägers. Nur der Kopf ist anders:
    Salz 32 | 4 Plätze zu 512 (Nonce 12 | AES-256-GCM(Schlüssel aus Salz und Schlüsselbund; Länge 2 | Hauptschlüssel, aufgefüllt auf 448) | Zufall) | Zufall
    bis 4096 | Nonce 12 | AES-256-GCM(Schlüssel aus dem Hauptschlüssel; Länge 4 | Kopf wie sonst als JSON | Nullen); das Salz und die Plätze sind mit
    gesichert (AAD). Leere Plätze sind Zufall. Die Werte der langsamen Ableitung stehen nicht dabei (das wäre lesbar): Es sind immer die üblichen.

Was ein Geheimfach nicht kann: Es verbirgt nicht, dass Tropfen benutzt wird. Und wer das Laufwerk mehrmals kopieren konnte (Sicherungen, Schnappschüsse),
sieht, dass sich im freien Platz etwas ändert. Windows merkt sich zuletzt geöffnete Dateien, egal wo sie lagen.

Der äußere Teil weiß nichts von seinem Geheimfach. Wer dort viel Neues speichert, überschreibt es irgendwann. Darum gibt es beim Entsperren „Geheimfach
schützen“: Mit beiden Schlüsselbunden weiß Tropfen, wo es liegt, und lässt dort nichts schreiben (Laufwerk.schutz in volume.py)."""
import os, struct

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from tropfen.laufwerk import kopf as K, traeger as T
from tropfen.laufwerk.volume import Laufwerk, sektor_verfahren

PLATZ, PLAETZE, RUMPF = 512, 4, 4096                       # Bytes je Schlüsselplatz, so viele Plätze, Anfang des verschlüsselten Kopfes
MASTER_MAX = max(K.MASTER_BUND)
AAD_PLATZ, AAD_KOPF = b"Tropfen-LW/geheimfach/platz", b"Tropfen-LW/geheimfach/kopf"
MIN_GROESSE = 64 << 20                                     # 32 MiB Verwaltung und etwas Platz
KLEIN = 4096


class FachFehler(K.KopfFehler):
    pass


# ---------------------------------------------------------------- Kopf, der wie Zufall aussieht
def _kek(geheimnis, salz: bytes, kdf: dict = None) -> bytes:
    """Schlüssel eines Platzes aus dem Schlüsselbund oder dem Wiederherstellungsschlüssel – mit eigener Bezeichnung, nie derselbe wie außen."""
    if isinstance(geheimnis, dict):
        kek = K._bund_kek(geheimnis, salz, K._bund_kdf(kdf))
    else:
        kek = K._kek("wiederherstellung2", geheimnis, salz, {})
    return K.hkdf(kek, salz, b"Tropfen-LW/geheimfach/kek")


def _platz(kek: bytes, master: bytes) -> bytes:
    nonce = os.urandom(12)
    b = nonce + AESGCM(kek).encrypt(nonce, struct.pack("<H", len(master)) + master.ljust(MASTER_MAX, b"\0"), AAD_PLATZ)
    return b + os.urandom(PLATZ - len(b))


def _platz_auf(kek: bytes, platz: bytes):
    try:
        x = AESGCM(kek).decrypt(platz[:12], platz[12:12 + 2 + MASTER_MAX + 16], AAD_PLATZ)
    except Exception:
        return None
    n = struct.unpack_from("<H", x)[0]
    return x[2:2 + n] if n in K.MASTER_BUND else None


def _packen(vorn: bytes, koerper: dict, master: bytes) -> bytes:
    """vorn: Salz und Plätze (RUMPF Byte, bleiben beim Umschreiben gleich); koerper: Kopf mit HMAC"""
    roh, platz = K.canon(koerper), K.HDR - RUMPF - 12 - 16
    if len(roh) > platz - 4: raise K.KopfFehler("Kopf zu groß (zu viele Schlüsselplätze)")
    nonce = os.urandom(12)
    return vorn + nonce + AESGCM(K.hkdf(master, b"", AAD_KOPF)).encrypt(nonce, (struct.pack("<I", len(roh)) + roh).ljust(platz, b"\0"), AAD_KOPF + vorn)


def _auspacken(blob: bytes, master: bytes):
    """→ Kopf (dict) oder None"""
    try:
        x = AESGCM(K.hkdf(master, b"", AAD_KOPF)).decrypt(blob[RUMPF:RUMPF + 12], blob[RUMPF + 12:K.HDR], AAD_KOPF + blob[:RUMPF])
    except Exception:
        return None
    n = struct.unpack_from("<I", x)[0]
    d = K.kopf_aus_json(x[4:4 + n])
    return d if d is not None and K.kopf_echt(d, master) else None


def _vorn(plaetze: list, salz: bytes) -> bytes:
    """Salz und Plätze; was fehlt, ist Zufall"""
    b = salz + b"".join(p or os.urandom(PLATZ) for p in (plaetze + [None] * PLAETZE)[:PLAETZE])
    return b + os.urandom(RUMPF - len(b))


# ---------------------------------------------------------------- Ausschnitt und Laufwerk darauf
class Ausschnitt(T.Traeger):
    """Ein Stück eines Trägers als eigener Träger"""

    def __init__(self, t, ab: int, size: int):
        self.t, self.ab, self.size, self.bs, self.name = t, ab, size, t.bs, t.name

    @property
    def nur_lesen(self) -> bool:
        return self.t.nur_lesen

    def _read(self, off, n):
        return self.t.read(self.ab + off, n)

    def _write(self, off, data):
        self.t.write(self.ab + off, data)

    def flush(self):
        self.t.flush()


class Geheimfach(Laufwerk):
    """Wie Laufwerk, nur mit dem Kopf von oben. Entsteht immer schon offen (oeffnen, anlegen); gesperrt gibt es nur noch das äußere Laufwerk."""
    fach = True

    def __init__(self, traeger, gefunden: dict, master: bytes):
        """gefunden: Stelle → (Kopf, Salz und Plätze)"""
        self._gefunden = gefunden
        super().__init__(traeger)
        self._mit_master(master)

    def _kopien_lesen(self):
        return [(p, d) for p, (d, _v) in self._gefunden.items()]

    def _kopf_blob(self, stelle: int, blob: bytes) -> bytes:
        return _packen(self._gefunden[stelle][1], K.kopf_parsen(blob), self.master)

    # Schlüssel: Plätze stehen verschlüsselt im Kopf („slots“ mit ihrer Nummer), der Inhalt liegt vorn
    def _plaetze_schreiben(self, nr: int, platz_von):
        """Platz nr in beiden Kopien neu: platz_von(Salz) → 512 Byte"""
        for p, (d, v) in list(self._gefunden.items()):
            ab = 32 + nr * PLATZ
            self._gefunden[p] = (d, v[:ab] + platz_von(v[:32]) + v[ab + PLATZ:])

    def slot_hinzufuegen(self, art: str, geheimnis, name: str = "", kdf: dict = None) -> str:
        self._offen_pruefen()
        if art not in ("bund", "wiederherstellung2"): raise K.KopfFehler("Für ein Geheimfach gibt es nur Schlüsselbunde und den Wiederherstellungsschlüssel")
        frei = next((i for i in range(PLAETZE) if i not in {s.get("platz") for s in self.kopf["slots"]}), None)
        if frei is None: raise K.KopfFehler("Kopf zu groß (zu viele Schlüsselplätze)")
        self._plaetze_schreiben(frei, lambda salz: _platz(_kek(geheimnis, salz, kdf), self.master))
        s = {"id": os.urandom(4).hex(), "art": art, "name": str(name)[:60], "zeit": K.jetzt(), "platz": frei}
        with self._cv:
            self.kopf["slots"].append(s); self._kopf_schreiben()
        return s["id"]

    def slot_entfernen(self, sid: str):
        weg = [s for s in self.kopf["slots"] if s["id"] == sid]
        super().slot_entfernen(sid)
        for s in weg: self._plaetze_schreiben(s["platz"], lambda _salz: os.urandom(PLATZ))
        with self._cv: self._kopf_schreiben()

    def wh_erneuern(self, txt: str = "") -> str:
        txt = txt or K.wh2_neu(); alt = [s["id"] for s in self.kopf["slots"] if s["art"] == "wiederherstellung2"]
        self.slot_hinzufuegen("wiederherstellung2", txt, "Wiederherstellungsschlüssel")
        for sid in alt: self.slot_entfernen(sid)
        return txt

    def wh_entfernen(self):
        if not any(s["art"] == "bund" for s in self.kopf["slots"]): raise K.KopfFehler("Ohne Wiederherstellungsschlüssel muss ein Schlüsselbund bleiben")
        for s in [s for s in self.kopf["slots"] if s["art"] == "wiederherstellung2"]: self.slot_entfernen(s["id"])

    def passt(self, slot: dict, geheimnis, kdf: dict = None) -> bool:
        """Geht dieser Platz mit diesem Geheimnis auf?"""
        v = next(iter(self._gefunden.values()))[1]; ab = 32 + slot["platz"] * PLATZ
        return _platz_auf(_kek(geheimnis, v[:32], kdf), v[ab:ab + PLATZ]) == self.master

    def loeschen(self):
        """Für immer weg: beide Köpfe mit Zufall überschreiben. Der Platz gehört wieder dem äußeren Laufwerk."""
        for p in (self.meta_off, self.t.size - K.HDR): self.t.write(p, os.urandom(K.HDR))
        self.t.flush(); self.sperren()


def stellen(aussen: Laufwerk) -> tuple:
    """Wo die beiden Köpfe eines Geheimfachs stünden (Byte im Träger des äußeren Laufwerks): (hinten, vorn)"""
    ende = aussen.lay["daten"] * aussen.bs
    return ende - K.HDR, ende - K.META


def geht(aussen: Laufwerk) -> bool:
    return aussen.kopf.get("zustand") == "fertig" and aussen.format >= 2 and aussen.lay["daten"] * aussen.bs >= 2 * MIN_GROESSE


def oeffnen(aussen: Laufwerk, geheimnis, kdf: dict = None, beide: bool = False):
    """Passt das Geheimnis zu einem Geheimfach in diesem Laufwerk? → Geheimfach (offen) oder None. beide: auch die zweite Kopie des Kopfes probieren, wenn
       die erste nicht aufgeht (kostet noch einmal die langsame Ableitung)."""
    if not geht(aussen) or not (isinstance(geheimnis, dict) or isinstance(geheimnis, str) and K.wh2_lesen(geheimnis)): return None
    t, ende, orte = aussen.t, aussen.lay["daten"] * aussen.bs, stellen(aussen)
    roh = {}
    for p in orte:
        try: roh[p] = t.read(p, K.HDR)
        except OSError: pass
    for p in [p for p in orte if p in roh][:2 if beide or len(roh) < 2 else 1]:
        try: kek = _kek(geheimnis, roh[p][:32], kdf)
        except K.KopfFehler: return None
        master = next((m for m in (_platz_auf(kek, roh[p][32 + i * PLATZ:32 + (i + 1) * PLATZ]) for i in range(PLAETZE)) if m), None)
        if not master: continue
        koepfe = {q: _auspacken(b, master) for q, b in roh.items()}
        gut = [d for d in koepfe.values() if d]
        if not gut: raise FachFehler("Kopf ist nicht echt (wurde verändert oder ist beschädigt)")
        d = max(gut, key=lambda x: x.get("seq", 0)); groesse = d["sektoren"] * aussen.bs; ab = ende - groesse
        if not MIN_GROESSE <= groesse <= ende or d["bs"] != aussen.bs: raise FachFehler("Größe oder Sektorgröße passt nicht zum Kopf")
        gefunden = {}
        for q in orte:
            if koepfe.get(q): gefunden[q - ab] = (koepfe[q], roh[q][:RUMPF]); continue
            # Diese Kopie ist kaputt (überschrieben): neu anlegen, solange das Geheimnis da ist. Andere Schlüssel stehen dann nur noch in der heilen.
            salz = os.urandom(32); nr = next((i for i in range(PLAETZE) if _platz_auf(kek, roh[p][32 + i * PLATZ:32 + (i + 1) * PLATZ])), 0)
            gefunden[q - ab] = (dict(d, seq=0), _vorn([_platz(_kek(geheimnis, salz, kdf), master) if i == nr else None for i in range(PLAETZE)], salz))
        return Geheimfach(Ausschnitt(t, ab, groesse), gefunden, master)
    return None


def sicherung(aussen: Laufwerk) -> bytes:
    """Kopf-Sicherung: der Kopf des Laufwerks und dahinter, was an den beiden Stellen für ein Geheimfach steht. Immer alle drei Teile (je 64 KiB), sonst
       verriete die Datei etwas. Solange noch umgewandelt wird, steht dort vielleicht Klartext: dann Zufall."""
    b = [aussen.kopf_sichern()]
    for p in stellen(aussen):
        try: b.append(aussen.t.read(p, K.HDR) if aussen.kopf.get("zustand") == "fertig" else os.urandom(K.HDR))
        except OSError: b.append(os.urandom(K.HDR))
    return b"".join(b)


def einspielen(traeger, blob: bytes, geheimnis, kdf: dict = None) -> bool:
    """Den Kopf eines Geheimfachs aus einer Kopf-Sicherung zurückschreiben. False: Das Geheimnis passt zu keinem darin."""
    if len(blob) < 3 * K.HDR or not (isinstance(geheimnis, dict) or isinstance(geheimnis, str) and K.wh2_lesen(geheimnis)): return False
    bs = traeger.bs; ende = K.aufteilung(traeger.size, bs)["daten"] * bs
    teile = [blob[K.HDR:2 * K.HDR], blob[2 * K.HDR:3 * K.HDR]]
    for b in teile:
        kek = _kek(geheimnis, b[:32], kdf)
        master = next((m for m in (_platz_auf(kek, b[32 + i * PLATZ:32 + (i + 1) * PLATZ]) for i in range(PLAETZE)) if m), None)
        if master: break
    else: return False
    gut = False
    for p, b in zip((ende - K.HDR, ende - K.META), teile):
        d = _auspacken(b, master)
        if d is None: continue
        if d["bs"] != bs or not MIN_GROESSE <= d["sektoren"] * bs <= ende: raise FachFehler("Sicherung gehört zu einem anderen Laufwerk (Größe passt nicht)")
        traeger.write(p, b); traeger.flush(); gut = True
    return gut


# ---------------------------------------------------------------- freier Platz im äußeren Laufwerk (exFAT, FAT32, FAT16)
class Belegung:
    """anfang: Byte des ersten Clusters im Datenbereich; cluster: Byte je Cluster; belegt: je Cluster 1 oder 0; art: Dateisystem"""

    def __init__(self, art: str, anfang: int, cluster: int, belegt: bytearray, ende: int):
        self.art, self.anfang, self.cluster, self.belegt, self.ende = art, anfang, cluster, belegt, ende

    @property
    def letztes(self) -> int:
        """Ab diesem Byte ist bis zum Ende nichts belegt"""
        return self.anfang + (self.belegt.rfind(1) + 1) * self.cluster

    @property
    def hoechstens(self) -> int:
        """Größtes Geheimfach (Byte), auf ganze MiB"""
        return max(0, self.ende - -(-self.letztes >> 20 << 20))

    def freie(self):
        """(erstes Byte, Länge) jedes freien Stücks – auch der Rest hinter dem letzten Cluster"""
        i, n = 0, len(self.belegt)
        while i < n:
            a = self.belegt.find(0, i)
            if a < 0: break
            b = self.belegt.find(1, a); b = n if b < 0 else b; i = b
            yield self.anfang + a * self.cluster, (b - a) * self.cluster
        rest = self.anfang + n * self.cluster
        if rest < self.ende: yield rest, self.ende - rest


def _bits(roh: bytes, n: int) -> bytearray:
    """Belegungstabelle (ein Bit je Cluster, unterstes zuerst) → ein Byte je Cluster"""
    from tropfen.deps import HAS_NP, np
    if HAS_NP: return bytearray(np.unpackbits(np.frombuffer(roh, np.uint8), bitorder="little")[:n].tobytes())
    return bytearray(b"".join(bytes(x >> i & 1 for i in range(8)) for x in roh))[:n]


def belegung(aussen: Laufwerk) -> Belegung:
    """Liest das Dateisystem des offenen äußeren Laufwerks. Wirft FachFehler, wenn es dafür nicht geeignet ist."""
    bs, pad, ende = aussen.bs, aussen.lay["pad"], aussen.lay["daten"] * aussen.bs

    def lesen(ab: int, n: int) -> bytes:
        if ab < 0 or n < 0 or ab + n > ende: raise FachFehler("Das Dateisystem auf diesem Laufwerk ist beschädigt. Bitte zuerst prüfen lassen (chkdsk).")
        a, b, aus = ab // bs, -(-(ab + n) // bs), []
        for i in range(a, b, (4 << 20) // bs): aus.append(aussen.lesen(pad + i, min((4 << 20) // bs, b - i)))
        return b"".join(aus)[ab - a * bs:ab - a * bs + n]
    boot = lesen(0, 512); art = K.dateisystem(lesen(0, 4096))
    if art == "exFAT":
        fat, _fl, haufen, anzahl, wurzel = struct.unpack_from("<5I", boot, 80); s, c = 1 << boot[108], 1 << boot[108] + boot[109]
        if not (9 <= boot[108] <= 12 and boot[109] <= 25 - boot[108] and anzahl): raise FachFehler("Das Dateisystem auf diesem Laufwerk ist beschädigt. Bitte zuerst prüfen lassen (chkdsk).")
        aktiv = fat * s + (_fl * s if boot[110] == 2 and boot[106] & 1 else 0)

        def kette(nr: int, laenge: int, ohne_fat: bool) -> bytes:
            aus, zahl = [], 0
            while 2 <= nr < anzahl + 2 and zahl * c < laenge:
                aus.append(lesen(haufen * s + (nr - 2) * c, c)); zahl += 1
                nr = nr + 1 if ohne_fat else struct.unpack("<I", lesen(aktiv + 4 * nr, 4))[0]
            return b"".join(aus)[:laenge]
        karte = None; verzeichnis = kette(wurzel, 1 << 20, False)
        for i in range(0, len(verzeichnis), 32):                 # Eintrag 0x81: die Belegungstabelle
            if verzeichnis[i] == 0x81 and karte is None: karte = struct.unpack_from("<IQ", verzeichnis, i + 20)
            elif verzeichnis[i] == 0: break
        if karte is None or karte[1] < (anzahl + 7) // 8: raise FachFehler("Das Dateisystem auf diesem Laufwerk ist beschädigt. Bitte zuerst prüfen lassen (chkdsk).")
        # Die Tabelle liegt immer am Stück? Üblich, aber nicht vorgeschrieben: der Kette nach, falls dort eine steht
        naechster = struct.unpack("<I", lesen(aktiv + 4 * karte[0], 4))[0]
        return Belegung(art, haufen * s, c, _bits(kette(karte[0], (anzahl + 7) // 8, naechster == 0), anzahl), ende)
    if art == "FAT":
        s, sc, res, zahl, wz, t16 = struct.unpack_from("<HBHBHH", boot, 11); f16 = struct.unpack_from("<H", boot, 22)[0]
        t32, f32 = struct.unpack_from("<II", boot, 32); je = f16 or f32
        if s not in (512, 1024, 2048, 4096) or not sc or sc & sc - 1 or not zahl or not je: raise FachFehler("Das Dateisystem auf diesem Laufwerk ist beschädigt. Bitte zuerst prüfen lassen (chkdsk).")
        daten = res + zahl * je + (wz * 32 + s - 1) // s; anzahl = ((t16 or t32) - daten) // sc
        breit = 4 if not f16 else 2
        if anzahl < 4085: raise FachFehler("Dieses Laufwerk ist zu klein dafür.")
        roh = lesen(res * s, (anzahl + 2) * breit); from tropfen.deps import HAS_NP, np
        if HAS_NP: x = np.frombuffer(roh, "<u4" if breit == 4 else "<u2")[2:]; belegt = bytearray(((x & 0x0FFFFFFF if breit == 4 else x) != 0).astype(np.uint8).tobytes())
        else: belegt = bytearray(int((v & 0x0FFFFFFF if breit == 4 else v) != 0) for v, in struct.iter_unpack("<I" if breit == 4 else "<H", roh))[2:]
        return Belegung("FAT32" if breit == 4 else "FAT16", daten * s, sc * s, belegt, ende)
    raise FachFehler("Ein Geheimfach geht nur in einem Laufwerk mit exFAT oder FAT32: NTFS und ext4 schreiben auch ans Ende, dort läge es. Bitte ein neues "
                     "Tropfen-Laufwerk mit exFAT anlegen.")


def _wie_zufall(b: bytes) -> bool:
    """4 KiB: Könnte das Geheimtext sein? (Chi-Quadrat der Byte-Häufigkeit; echter Zufall fällt hier seltener als einmal unter einer Million durch)"""
    zahl = [0] * 256
    for x in b: zahl[x] += 1
    e = len(b) / 256
    return 120 < sum((z - e) ** 2 for z in zahl) / e < 400


def freier_platz_zufall(aussen: Laufwerk, bel: Belegung, proben: int = 1500) -> bool:
    """Steht im freien Platz schon überall Zufall (roh auf dem Träger)? An vielen Stellen nachgesehen, gleichmäßig verteilt."""
    stuecke = list(bel.freie()); gesamt = sum(n for _a, n in stuecke)
    if gesamt < KLEIN: return True
    abstand, naechste, vor = max(KLEIN, gesamt // proben), 0, 0
    for a, n in stuecke:
        while naechste < vor + n:
            p = min(a + (naechste - vor) // KLEIN * KLEIN, a + n - KLEIN)
            if n >= KLEIN and not _wie_zufall(aussen.t.read(p, KLEIN)): return False
            naechste += abstand
        vor += n
    return True


def freien_platz_fuellen(aussen: Laufwerk, bel: Belegung, fortschritt=None, abbruch=None):
    """Zufall in jeden freien Cluster, roh auf den Träger (sieht aus wie Geheimtext). fortschritt(erledigt, gesamt) in Byte."""
    gesamt, fertig = sum(n for _a, n in bel.freie()), 0
    for a, n in bel.freie():
        for ab in range(a, a + n, 4 << 20):
            if abbruch is not None and abbruch(): raise InterruptedError("Abgebrochen")
            k = min(4 << 20, a + n - ab); aussen.t.write(ab, os.urandom(k)); fertig += k
            if fortschritt: fortschritt(fertig, gesamt)
    aussen.t.flush()


# ---------------------------------------------------------------- anlegen
def anlegen(aussen: Laufwerk, groesse: int, bund: dict, kdf: dict = None, zusatz: bool = False, wh: str = "", fuellen: bool = True, fortschritt=None, abbruch=None,
            fs: str = "", name: str = "") -> Geheimfach:
    """Geheimfach in ein offenes, gerade nicht eingebundenes Tropfen-Laufwerk. groesse: Byte (auf ganze MiB gerundet). wh: Text des
       Wiederherstellungsschlüssels (kopf.wh2_neu) oder leer. Dateien im äußeren Teil bleiben unberührt."""
    if not aussen.offen or not geht(aussen): raise FachFehler("In diesem Laufwerk geht kein Geheimfach (es muss offen und fertig verschlüsselt sein).")
    if aussen.kopf.get("stellen"): raise FachFehler("Die Festplatte hat unlesbare Stellen – dort bitte kein Geheimfach anlegen.")
    bel = belegung(aussen); ende = aussen.lay["daten"] * aussen.bs
    ab = (ende - groesse) >> 20 << 20                              # ganze MiB: passt zu jeder Festplatte
    if groesse < MIN_GROESSE or ab < bel.letztes: raise FachFehler("So viel Platz ist am Ende des Laufwerks nicht frei.")
    slots, schloesser = [s for s in aussen.kopf.get("slots", []) if s["art"] == "bund"], [("bund", bund, "Schlüsselbund")] + ([("wiederherstellung2", wh, "Wiederherstellungsschlüssel")] if wh else [])
    for s in slots:
        try: gleich = K.slot_oeffnen(aussen.vid, s, bund) is not None
        except K.KopfFehler: gleich = False
        if gleich: raise FachFehler("Dieser Schlüsselbund öffnet schon den äußeren Teil. Das Geheimfach braucht einen anderen.")
    if fuellen and not freier_platz_zufall(aussen, bel): freien_platz_fuellen(aussen, bel, fortschritt, abbruch)
    fmt = K.FORMAT_MEHR if zusatz else K.FORMAT; bs, size = aussen.bs, ende - ab; t = Ausschnitt(aussen.t, ab, size); lay = K.aufteilung(size, bs); master = K.master_neu(fmt)
    d = {"v": fmt, "uuid": aussen.kopf["uuid"], "name": name or aussen.kopf.get("name", "Tropfen"), "bs": bs, "sektoren": lay["sektoren"], "daten": lay["daten"], "meta": K.META,
         "chiffre": K.CHIFFRE[fmt], "zustand": "fertig", "seq": 0, "erstellt": K.jetzt(), "art": aussen.kopf.get("art", ""), "fs": fs, "buchstabe": aussen.kopf.get("buchstabe", ""),
         "disk_guid": aussen.kopf["disk_guid"], "part_guid": aussen.kopf["part_guid"],
         "slots": [{"id": os.urandom(4).hex(), "art": art, "name": nm, "zeit": K.jetzt(), "platz": i} for i, (art, _g, nm) in enumerate(schloesser)]}
    x, off, sec = sektor_verfahren(d, master, bs), lay["meta_start"] * bs, lay["meta_start"]
    kopf, schwanz = K.gpt_bauen(bs, lay["virt"], lay["pad"], lay["pad"] + lay["daten"] - 1, d["disk_guid"], d["part_guid"], "Tropfen")
    t.write(0, x.encrypt(bytes(1 << 20), 0))                       # der Anfang ist leer: Das System bietet dann von selbst an, zu formatieren
    t.write(off + K.OFF_HEAD, x.encrypt(kopf, sec + K.OFF_HEAD // bs)); t.write(off + K.OFF_TAIL, x.encrypt(schwanz, sec + K.OFF_TAIL // bs))
    t.write(off + K.OFF_JHDR, os.urandom(2 * K.JSLOT)); t.flush()
    gefunden = {}
    for p in (size - K.HDR, off):
        salz = os.urandom(32); vorn = _vorn([_platz(_kek(g, salz, kdf), master) for _a, g, _n in schloesser], salz)
        gefunden[p] = (K.kopf_mit_mac(d, master), vorn)
    fach = Geheimfach(t, gefunden, master); fach._kopf_schreiben(); fach.sperren()
    for _a, g, _n in schloesser:                                   # gleich die Probe, so wie später
        probe = oeffnen(aussen, g, kdf)
        if probe is None or probe.master != master or probe.t.ab != ab: raise FachFehler("Das Geheimfach ging bei der Probe nicht wieder auf.")
    return probe
