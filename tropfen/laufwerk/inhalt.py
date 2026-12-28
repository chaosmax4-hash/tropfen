"""(3.9.7) In ein offenes Tropfen-Laufwerk hineinsehen, ohne es einzuhängen: Dateien ansehen, herausholen, hineinlegen, umbenennen, löschen.

Einhängen (dienst.py) braucht einen Treiber des Systems. Den gibt es für Tropfen nur unter Windows (mit Administratorrechten) und Linux. Hier liest
und schreibt Tropfen das Dateisystem selbst – das geht überall gleich: am Handy, auf dem Mac, am fremden PC ohne Administratorrechte. In Browser und
Discord macht discord/src/inhalt.js dasselbe; tests/test_inhalt397.py und discord/test/inhalt397.mjs prüfen beide an denselben Laufwerken.

  exFAT, FAT32, FAT16, FAT12   lesen und schreiben. Neue Laufwerk-Dateien bekommen hier exFAT: Das kennen Windows, macOS, Linux und Android.
  NTFS, ext2/3/4 (fremde.py)   nur lesen. Beide führen Buch über jede Änderung; wer daran vorbei schreibt, macht sie leicht kaputt.

Der Inhalt kann aus fremder Hand sein und absichtlich falsch: Jede Zahl wird geprüft, bevor damit gerechnet wird, Ketten haben ein Ende (nie mehr
Cluster, als es gibt), und kein Name führt aus dem Zielordner heraus (name_heraus).

Reihenfolge beim Schreiben, damit auch ein Absturz mittendrin nichts Vorhandenes kaputt macht:
  hineinlegen   Platz vormerken → Inhalt → alles auf die Platte → erst dann der Eintrag im Ordner
  löschen       zuerst der Eintrag, dann der Platz
Schlimmstenfalls bleibt danach Platz belegt, der keiner Datei gehört; den räumt chkdsk oder fsck auf. Solange geschrieben wird, trägt das Dateisystem
das Zeichen „nicht sauber getrennt“ – genau wie unter Windows."""
import base64, binascii, calendar, math, os, struct, time, zlib
from collections import OrderedDict

from tropfen import resources
from tropfen.laufwerk import kopf as K

KAPUTT = "Das Dateisystem auf diesem Laufwerk ist beschädigt. Bitte zuerst prüfen lassen (chkdsk)."
ORDNER_MAX = 64 << 20                      # so lang darf die Liste EINES Ordners sein (über eine halbe Million Dateien)
TIEFE_MAX = 100                            # so tief dürfen Ordner ineinander liegen
BLOCK = 4 << 20                            # Stücke beim Lesen und Schreiben von Dateien
VERBOTEN = '"*/:<>?\\|'                    # in Namen unter FAT, exFAT und Windows
SYSTEMORDNER = {"$recycle.bin", "system volume information", ".trashes", ".spotlight-v100", ".fseventsd", "lost+found", "found.000"}


class InhaltFehler(ValueError):
    """Mit einem Satz, den man dem Benutzer zeigen kann"""


# ======================================================================================================
# Zugriff auf den Datenbereich eines offenen Laufwerks
# ======================================================================================================
class Partition:
    """Der Datenbereich als Bytes, lesen und schreiben an jeder Stelle. Kleines (Ordner, Tabellen) bleibt kurz im Speicher."""
    STUECK, MERKEN = 64 << 10, 256

    def __init__(self, lw):
        self.lw, self.bs, self.pad = lw, lw.bs, lw.lay["pad"]
        self.groesse, self.nur_lesen = lw.lay["daten"] * lw.bs, bool(lw.t.nur_lesen)
        self._merk = OrderedDict()

    def roh(self, ab: int, n: int) -> bytes:
        """ohne Merken: für den Inhalt von Dateien"""
        if ab < 0 or n < 0 or ab + n > self.groesse: raise InhaltFehler(KAPUTT)
        if not n: return b""
        a, e = ab // self.bs, -(-(ab + n) // self.bs)
        b = self.lw.lesen(self.pad + a, e - a); v = ab - a * self.bs
        return b if not v and len(b) == n else b[v:v + n]

    def lesen(self, ab: int, n: int) -> bytes:
        if ab < 0 or n < 0 or ab + n > self.groesse: raise InhaltFehler(KAPUTT)
        s, aus = self.STUECK, []
        for i in range(ab // s, (ab + n - 1) // s + 1 if n else 0):
            b = self._merk.get(i)
            if b is None:
                b = self._merk[i] = self.roh(i * s, min(s, self.groesse - i * s))
                if len(self._merk) > self.MERKEN: self._merk.popitem(last=False)
            else: self._merk.move_to_end(i)
            aus.append(b[max(0, ab - i * s):min(s, ab + n - i * s)])
        return aus[0] if len(aus) == 1 else b"".join(aus)

    read = lesen                                                         # so heißt es bei einem Träger (ntfs.py liest darüber)

    def schreiben(self, ab: int, daten) -> None:
        n, bs = len(daten), self.bs
        if self.nur_lesen: raise InhaltFehler("Dieses Laufwerk ist nur zum Lesen geöffnet.")
        if ab < 0 or ab + n > self.groesse: raise InhaltFehler(KAPUTT)
        if not n: return
        a, e = ab // bs * bs, -(-(ab + n) // bs) * bs
        if a != ab or e != ab + n:                                      # angebrochene Sektoren am Rand: den Rest behalten
            vorn = self.roh(a, ab - a) if a != ab else b""
            hinten = self.roh(ab + n, e - ab - n) if e != ab + n else b""
            daten = b"".join((vorn, daten, hinten))
        self.lw.schreiben(self.pad + a // bs, daten)
        for i in range(a // self.STUECK, (e - 1) // self.STUECK + 1): self._merk.pop(i, None)

    def fertig(self):
        """Alles bis hierher liegt sicher auf der Platte"""
        self.lw.flush()


# ======================================================================================================
# Gemeinsames aller Dateisysteme
# ======================================================================================================
class Eintrag:
    """Eine Datei oder ein Ordner. nr, zusammen, gueltig, lagen, eltern, extra gehören dem Dateisystem."""
    __slots__ = ("name", "ordner", "groesse", "zeit", "verborgen", "verweis", "nr", "zusammen", "gueltig", "lagen", "eltern", "attribute", "extra")

    def __init__(self, name="", ordner=False, groesse=0, zeit=0.0, nr=0, **mehr):
        self.name, self.ordner, self.groesse, self.zeit, self.nr = name, ordner, groesse, zeit, nr
        self.verborgen = self.verweis = self.zusammen = False
        self.gueltig, self.lagen, self.eltern, self.attribute, self.extra = groesse, None, None, 0, None
        for k, v in mehr.items(): setattr(self, k, v)

    def __repr__(self): return f"<{'Ordner' if self.ordner else 'Datei'} {self.name!r} {self.groesse}>"

    @property
    def pfad(self) -> str:
        teile, e = [], self
        while e is not None and e.eltern is not None: teile.append(e.name); e = e.eltern
        return "/".join(reversed(teile))


class Dateisystem:
    art, schreibbar, gross_klein = "", False, False                     # gross_klein: „a“ und „A“ sind zwei verschiedene Namen
    warnung = ""                                                       # z. B. nicht sauber getrennt

    def __init__(self, p: Partition):
        self.p, self.name, self.kaputt = p, "", 0                       # kaputt: so viele Einträge waren unlesbar
        self.wurzel = Eintrag(ordner=True)

    def _lesen_ordner(self, o: Eintrag) -> list: raise NotImplementedError

    def _schluessel(self, name: str) -> str:
        """Zwei Namen meinen dasselbe, wenn das hier gleich ist"""
        return name if self.gross_klein else name.translate(_gross_standard()[1])

    def gleich(self, a: str, b: str) -> bool: return self._schluessel(a) == self._schluessel(b)

    def liste(self, o: Eintrag = None, alles: bool = False) -> list:
        """Inhalt eines Ordners, Ordner zuerst. alles: auch, was Windows, macOS und Linux für sich selbst dort ablegen"""
        o = o or self.wurzel
        if not o.ordner: raise InhaltFehler("Das ist kein Ordner.")
        e = [x for x in self._lesen_ordner(o) if alles or not x.verborgen]
        return sorted(e, key=lambda x: (not x.ordner, x.name.casefold(), x.name))

    def finden(self, pfad: str) -> Eintrag:
        """„Fotos/2024/Bild.jpg“ → Eintrag; „“ → der oberste Ordner. Fehlt etwas: FileNotFoundError"""
        e = self.wurzel
        for teil in [t for t in pfad.replace("\\", "/").split("/") if t and t != "."]:
            alle = self.liste(e, True) if e.ordner else []
            e = next((x for x in alle if x.name == teil), None) or next((x for x in alle if self.gleich(x.name, teil)), None)
            if e is None: raise FileNotFoundError(f"In diesem Laufwerk gibt es das nicht: {pfad}")
        return e

    def strom(self, e: Eintrag, ab: int = 0, laenge: int = None):
        """Inhalt einer Datei ab Byte ab in Stücken (höchstens BLOCK Byte)"""
        raise NotImplementedError

    def inhalt(self, e: Eintrag, hoechstens: int = 64 << 20) -> bytes:
        if e.groesse > hoechstens: raise InhaltFehler("Diese Datei ist zu groß dafür.")
        return b"".join(self.strom(e))

    def baum(self, e: Eintrag, tiefe: int = 0):
        """e und alles darunter, Ordner vor ihrem Inhalt"""
        yield e
        if not e.ordner or e.verweis: return
        if tiefe >= TIEFE_MAX: raise InhaltFehler("Hier liegen zu viele Ordner ineinander.")
        for x in self.liste(e, True): yield from self.baum(x, tiefe + 1)

    @property
    def frei(self) -> int: return 0

    def nur_lesen_grund(self) -> str:
        """Leer = hier darf geschrieben werden"""
        if self.p.nur_lesen: return "Dieses Laufwerk ist nur zum Lesen geöffnet."
        if not self.schreibbar: return f"In ein Laufwerk mit {self.art} schreibt Tropfen nur, wenn es eingebunden ist. Ansehen und Herausholen geht."
        return ""


# ======================================================================================================
# Zeit und Namen
# ======================================================================================================
def _aus_dos(w: int, hundertstel: int = 0, utc: int = 0) -> float:
    """Datum und Uhrzeit wie bei FAT (32 Bit) → Sekunden seit 1970, 0 = steht nicht da. utc (exFAT): Abstand zur Weltzeit in Viertelstunden"""
    if not w: return 0.0
    t = (1980 + (w >> 25), w >> 21 & 15, w >> 16 & 31, w >> 11 & 31, w >> 5 & 63, (w & 31) * 2)
    try:
        if utc & 0x80:
            v = utc & 0x7F
            return max(0.0, calendar.timegm(t) - (v - 128 if v & 0x40 else v) * 900 + hundertstel / 100)
        return max(0.0, time.mktime(t + (0, 0, -1)) + hundertstel / 100)
    except (ValueError, OverflowError): return 0.0


def _nach_dos(t: float) -> tuple:
    """→ (32 Bit, Hundertstel 0–199, Abstand zur Weltzeit wie bei exFAT)"""
    try: l = time.localtime(t)
    except (ValueError, OverflowError, OSError): l = time.localtime(0)
    if not 1980 <= l.tm_year <= 2107: l = time.struct_time((1980, 1, 1, 0, 0, 0, 0, 1, 0)); t = 0
    w = (l.tm_year - 1980) << 25 | l.tm_mon << 21 | l.tm_mday << 16 | l.tm_hour << 11 | l.tm_min << 5 | min(l.tm_sec, 59) // 2
    versatz = round((calendar.timegm(l) - int(t)) / 900) if t else 0
    return w, min(l.tm_sec, 59) % 2 * 100 + int(t % 1 * 100), 0x80 | versatz & 0x7F


def name_hinein(name: str) -> str:
    """So heißt eine Datei im Laufwerk: ohne Zeichen, die FAT, exFAT oder Windows nicht kennen, höchstens 255 Zeichen (die Endung bleibt)"""
    x = "".join("_" if ord(c) < 32 or c in VERBOTEN else c for c in name).rstrip(". ") or "_"
    if len(x.encode("utf-16-le", "surrogatepass")) > 510:
        stamm, ext = os.path.splitext(x)
        if len(ext) > 24: stamm, ext = x, ""
        while len((stamm + ext).encode("utf-16-le", "surrogatepass")) > 510: stamm = stamm[:-1]
        x = stamm.rstrip(". ") + ext
    return x


def name_heraus(name: str) -> str:
    """So heißt eine Datei draußen: nie ein Pfad, nie „..“, und auf diesem System erlaubt"""
    from tropfen.core.folder import _name_fuer_hier
    from tropfen.data.fileio import name_kuerzen
    x = _name_fuer_hier(name.replace("/", "_").replace("\\", "_").replace("\0", "_"))
    if x in ("", ".", ".."): return "_"
    if os.name != "nt": return name_kuerzen(x, 245)                     # 255 Byte sind erlaubt; Rest für „ (2)“
    stamm, ext = os.path.splitext(x)                                   # Windows zählt Zeichen (UTF-16)
    while stamm and len((stamm + ext).encode("utf-16-le", "surrogatepass")) > 490: stamm = stamm[:-1]
    return stamm + ext


def nummeriert(name: str, belegt) -> str:
    """„Bild.jpg“ → „Bild (2).jpg“, solange belegt(name) stimmt"""
    if not belegt(name): return name
    stamm, ext = os.path.splitext(name); n = 2
    while True:
        neu = f" ({n}){ext}"; x = stamm
        while len((x + neu).encode("utf-16-le", "surrogatepass")) > 510: x = x[:-1]
        if not belegt(x + neu): return x + neu
        n += 1


# ======================================================================================================
# FAT und exFAT: Der Platz ist in Cluster eingeteilt, eine Tabelle (FAT) nennt zu jedem den nächsten
# ======================================================================================================
class _Stand:
    """Ein gelesener Ordner: bleibt im Speicher, solange nur etwas dazukommt – sonst würde bei vielen Dateien jedes Mal alles neu gelesen"""

    def __init__(self, eintraege: list, schluessel, ende: int):
        self.eintraege, self.namen, self.ende = eintraege, {schluessel(e.name): e for e in eintraege}, ende      # ende: ab hier ist frei (None: es gibt Lücken)
        self.kurz = {e.extra for e in eintraege}


class _Cluster(Dateisystem):
    """Unterklassen setzen: haufen (Byte, wo Cluster 2 anfängt), c (Byte je Cluster), anzahl (Cluster)."""
    schreibbar = True

    def __init__(self, p):
        super().__init__(p)
        self.haufen = self.c = self.anzahl = 0
        self._belegt, self._freie, self._hinweis, self._offen, self._gesichert, self.unsauber = None, 0, 0, 0, 0.0, False
        self._staende, self._grenze = {}, None

    # ---- Tabelle (Unterklasse)
    def _naechster(self, nr: int) -> int: raise NotImplementedError             # 0 = Ende der Kette
    def _kette_setzen(self, laeufe: list, danach: int = 0): raise NotImplementedError
    def _belegung(self) -> bytearray: raise NotImplementedError                 # je Cluster ein Byte: 1 = belegt
    def _vormerken(self, laeufe: list, belegt: bool): raise NotImplementedError
    def _zeichen(self, sauber: bool): raise NotImplementedError                 # „sauber getrennt“ setzen oder wegnehmen

    @property
    def belegt(self) -> bytearray:
        if self._belegt is None: self._belegt = self._belegung(); self._freie = self._belegt.count(0)
        return self._belegt

    @property
    def frei(self) -> int: return (self._freie if self.belegt else 0) * self.c

    def schuetzen(self, ab: int):
        """Ab diesem Byte liegt ein Geheimfach (geheimfach.py): Dorthin kommt nichts Neues, und als frei zählt es auch nicht. Gemerkt nur im Arbeitsspeicher –
           auf dem Laufwerk steht davon nichts, auch nicht im Feld „so viel Prozent belegt“."""
        self._grenze = max(0, (ab - self.haufen) // self.c); self._sperren(self._grenze, len(self.belegt))

    def _sperren(self, a: int, e: int):
        b = self.belegt; self._freie -= b.count(0, a, e); b[a:e] = b[a:e].replace(b"\0", b"\x02")

    def _byte(self, nr: int) -> int: return self.haufen + (nr - 2) * self.c

    def _laeufe(self, nr: int, anzahl: int = None, zusammen: bool = False) -> list:
        """[[erster Cluster, Anzahl], …]; anzahl None: bis zum Ende der Kette"""
        if anzahl == 0: return []
        grenze = self.anzahl if anzahl is None else anzahl
        if grenze > self.anzahl or not 2 <= nr < self.anzahl + 2: raise InhaltFehler(KAPUTT)
        if zusammen:
            if nr + anzahl > self.anzahl + 2: raise InhaltFehler(KAPUTT)
            return [[nr, anzahl]]
        aus, da = [], 0
        while True:
            if aus and sum(aus[-1]) == nr: aus[-1][1] += 1
            else: aus.append([nr, 1])
            da += 1
            if da == anzahl: return aus
            nr = self._naechster(nr)
            if not nr and anzahl is None: return aus
            if da >= grenze or not 2 <= nr < self.anzahl + 2: raise InhaltFehler(KAPUTT)      # im Kreis, zu kurz oder daneben

    def _suchen(self, n: int, nach: int = 0) -> list:
        """n freie Cluster, möglichst am Stück und möglichst gleich hinter Cluster nach"""
        b, aus = self.belegt, []
        if n <= 0: return []
        if n > self._freie: raise InhaltFehler("In diesem Laufwerk ist nicht genug Platz.")
        if nach and b[nach - 1:nach - 1 + n] == bytes(n) and nach - 1 + n <= len(b): return [[nach + 1, n]]
        for start in (self._hinweis, 0):
            i = b.find(bytes(n), start)
            if i >= 0: self._hinweis = i + n; return [[i + 2, n]]
        i = 0
        while n:                                                        # zerstückelt: der Reihe nach, was da ist
            a = b.find(0, i); e = min((x for x in (b.find(1, a), b.find(2, a)) if x >= 0), default=len(b)); m = min(n, e - a)
            aus.append([a + 2, m]); n -= m; i = e
        return aus

    def _nehmen(self, laeufe: list, belegt: bool):
        b = self.belegt
        for nr, n in laeufe:
            war = b.count(1, nr - 2, nr - 2 + n); b[nr - 2:nr - 2 + n] = (b"\x01" if belegt else b"\0") * n
            self._freie += war - (n if belegt else 0)
            if not belegt and self._grenze is not None and nr - 2 + n > self._grenze: self._sperren(max(nr - 2, self._grenze), nr - 2 + n)
        if not belegt and laeufe: self._hinweis = min(self._hinweis, laeufe[0][0] - 2)
        self._vormerken(laeufe, belegt)

    # ---- Inhalt
    def _stuecke(self, laeufe: list, ab: int, laenge: int):
        """(Stelle, Länge) für die Bytes ab … ab + laenge einer Kette"""
        for nr, n in laeufe:
            m = n * self.c
            if ab < m:
                k = min(m - ab, laenge); yield self._byte(nr) + ab, k
                laenge -= k; ab = 0
                if not laenge: return
            else: ab -= m
        if laenge: raise InhaltFehler(KAPUTT)

    def _datei_laeufe(self, e: Eintrag) -> list: return self._laeufe(e.nr, -(-e.groesse // self.c), e.zusammen) if e.groesse else []

    def strom(self, e, ab=0, laenge=None):
        laenge = e.groesse - ab if laenge is None else min(laenge, e.groesse - ab)
        if laenge <= 0: return
        voll = max(0, min(laenge, e.gueltig - ab))                      # dahinter wurde nie etwas geschrieben: Nullen
        for wo, m in self._stuecke(self._datei_laeufe(e), ab, voll) if voll else ():
            for i in range(0, m, BLOCK): yield self.p.roh(wo + i, min(BLOCK, m - i))
        for i in range(voll, laenge, BLOCK): yield bytes(min(BLOCK, laenge - i))

    # ---- Ordner
    def _ordner_stuecke(self, o: Eintrag) -> list: raise NotImplementedError      # [(Stelle, Länge)]
    def _wachsen(self, o: Eintrag, byte: int): raise NotImplementedError

    def _ordner_bytes(self, o: Eintrag) -> tuple:
        st = self._ordner_stuecke(o)
        if sum(n for _a, n in st) > ORDNER_MAX: raise InhaltFehler("Dieser Ordner hat zu viele Einträge.")
        return b"".join(self.p.lesen(a, n) for a, n in st), st

    @staticmethod
    def _lage(st: list, i: int) -> int:
        """Stelle des i-ten 32-Byte-Eintrags"""
        ab = 32 * i
        for a, n in st:
            if ab < n: return a + ab
            ab -= n
        raise InhaltFehler(KAPUTT)

    def _art(self, b: int) -> int: raise NotImplementedError                   # erstes Byte eines Eintrags: 0 belegt, 1 frei, 2 frei bis zum Ende

    def _einfuegen(self, o: Eintrag, satz: bytes) -> list:
        """Zusammengehörige 32-Byte-Einträge in eine Lücke des Ordners schreiben, sonst ans Ende (dann wächst er) → Stellen"""
        k, stand = len(satz) // 32, self._stand(o); stelle = stand.ende
        if stelle is None:                                              # irgendwo wurde schon etwas gelöscht: die erste Lücke, die reicht
            b, st = self._ordner_bytes(o); n, frei = len(b) // 32, 0
            for i in range(n):
                art = self._art(b[32 * i])
                if art == 2: stelle = i - frei; break
                frei = frei + 1 if art else 0
                if frei == k: stelle = i - k + 1; break
            else: stelle = n - frei
        st = self._ordner_stuecke(o); n = sum(m for _a, m in st) // 32
        if stelle + k > n:
            self._wachsen(o, 32 * (stelle + k - n)); st = self._ordner_stuecke(o); n = sum(m for _a, m in st) // 32
        orte = [self._lage(st, stelle + i) for i in range(k)]
        if stand.ende is not None:
            if stelle + k < n and self.p.lesen(ort := self._lage(st, stelle + k), 1) != b"\0": self.p.schreiben(ort, bytes(32))      # hinter dem alten Ende lag Unsinn: neues Ende
            stand.ende += k
        self._an_orte(orte, satz)
        return orte

    def _stand(self, o: Eintrag) -> _Stand:
        wo = o.lagen[0] if o.lagen else -1; x = self._staende.get(wo)
        if x is None:
            eintraege = self._ordner_lesen(o); b, _st = self._ordner_bytes(o); ende = None
            for i in range(0, len(b), 32):
                art = self._art(b[i])
                if art == 2: ende = i // 32; break
                if art: break
            else: ende = len(b) // 32
            if len(self._staende) > 200: self._staende.clear()
            x = self._staende[wo] = _Stand(eintraege, self._schluessel, ende)
        return x

    def _lesen_ordner(self, o): return list(self._stand(o).eintraege)
    def _ordner_lesen(self, o: Eintrag) -> list: raise NotImplementedError         # wirklich lesen, ohne Gemerktes

    def darin(self, o: Eintrag, name: str):
        """Eintrag mit diesem Namen in einem Ordner oder None"""
        return self._stand(o).namen.get(self._schluessel(name))

    def _an_orte(self, orte: list, satz: bytes):
        i = 0
        while i < len(orte):                                            # was nebeneinander liegt, in einem Zug
            j = i + 1
            while j < len(orte) and orte[j] == orte[j - 1] + 32: j += 1
            self.p.schreiben(orte[i], satz[32 * i:32 * j]); i = j

    def _streichen(self, e: Eintrag): raise NotImplementedError
    def _satz(self, o: Eintrag, name: str, attribute: int, nr: int, groesse: int, zusammen: bool, zeit: float) -> bytes: raise NotImplementedError
    def _name_pruefen(self, o: Eintrag, name: str, ausser: Eintrag = None) -> str:
        if not name or name != name_hinein(name) or name in (".", ".."):
            raise InhaltFehler("Dieser Name geht nicht. Verboten sind die Zeichen \" * / : < > ? \\ | sowie ein Punkt oder Leerzeichen am Ende.")
        x = self.darin(o, name)
        if x is not None and (ausser is None or x.lagen != ausser.lagen):
            raise FileExistsError(f"Das gibt es hier schon: {name}")
        return name

    # ---- Ändern (alle Aufrufer: with fs.aendern(): …)
    def aendern(self): return _Aendern(self)

    def _anlegen(self, o: Eintrag, name: str, attribute: int, groesse: int, laeufe: list, zeit: float) -> Eintrag:
        zusammen = len(laeufe) == 1 and self.art == "exFAT"
        satz = self._satz(o, name, attribute, laeufe[0][0] if laeufe else 0, groesse, zusammen, zeit)
        e = Eintrag(name, bool(attribute & 0x10), groesse, zeit, laeufe[0][0] if laeufe else 0, zusammen=zusammen, attribute=attribute, eltern=o)
        stand = self._stand(o); e.lagen = self._einfuegen(o, satz); e.extra = self._kurz_gelesen(e)
        stand.eintraege.append(e); stand.namen[self._schluessel(name)] = e; stand.kurz.add(e.extra)
        return e

    def _kurz_gelesen(self, e: Eintrag): return None                               # FAT: der kurze Name des Eintrags

    def datei_neu(self, o: Eintrag, name: str, quelle, groesse: int, zeit: float = None, melden=None, ersetzen: Eintrag = None) -> Eintrag:
        """quelle.read(n) → groesse Byte. ersetzen: ein vorhandener Eintrag, der erst verschwindet, wenn der neue Inhalt sicher da ist."""
        self._name_pruefen(o, name, ersetzen); self._groesse_pruefen(groesse)
        zeit = time.time() if zeit is None else zeit
        with self.aendern():
            laeufe = self._suchen(-(-groesse // self.c)); self._nehmen(laeufe, True)
            try:
                if len(laeufe) > 1 or self.art != "exFAT": self._kette_setzen(laeufe)
                for wo, m in self._stuecke(laeufe, 0, groesse) if groesse else ():
                    for i in range(0, m, BLOCK):
                        resources.checkpoint(); n = min(BLOCK, m - i); b = self._genau(quelle, n)
                        self.p.schreiben(wo + i, b.ljust(min(-(-n // self.p.bs) * self.p.bs, -(-n // self.c) * self.c), b"\0"))
                        if melden: melden(n)
                if quelle is not None and quelle.read(1): raise InhaltFehler("Die Datei hat sich währenddessen geändert. Bitte noch einmal versuchen.")
                self._sichern()
                if ersetzen is not None: return self._austauschen(ersetzen, laeufe, groesse, zeit)
                return self._anlegen(o, name, 0x20, groesse, laeufe, zeit)
            except BaseException:
                self._nehmen(laeufe, False); raise

    def _sichern(self):
        """Zwischendurch auf die Platte – bei vielen kleinen Dateien höchstens zweimal je Sekunde, sonst dauerte das länger als das Schreiben"""
        if self._offen < 2 or time.monotonic() - self._gesichert > 0.5: self.p.fertig(); self._gesichert = time.monotonic()

    @staticmethod
    def _genau(quelle, n: int) -> bytes:
        teile = []
        while n:
            b = quelle.read(n)
            if not b: raise InhaltFehler("Die Datei hat sich währenddessen geändert. Bitte noch einmal versuchen.")
            teile.append(b); n -= len(b)
        return teile[0] if len(teile) == 1 else b"".join(teile)

    def _groesse_pruefen(self, n: int): pass
    def _austauschen(self, e: Eintrag, laeufe: list, groesse: int, zeit: float) -> Eintrag: raise NotImplementedError

    def ordner_neu(self, o: Eintrag, name: str, zeit: float = None) -> Eintrag:
        self._name_pruefen(o, name)
        with self.aendern():
            laeufe = self._suchen(1); self._nehmen(laeufe, True)
            try:
                if self.art != "exFAT": self._kette_setzen(laeufe)
                self.p.schreiben(self._byte(laeufe[0][0]), self._leerer_ordner(o, laeufe[0][0])); self._sichern()
                return self._anlegen(o, name, 0x10, self.c if self.art == "exFAT" else 0, laeufe, time.time() if zeit is None else zeit)
            except BaseException:
                self._nehmen(laeufe, False); raise

    def _leerer_ordner(self, o: Eintrag, nr: int) -> bytes: return bytes(self.c)

    def _alle_laeufe(self, e: Eintrag) -> list:
        if not e.ordner: return self._datei_laeufe(e)
        return self._laeufe(e.nr, -(-e.groesse // self.c) if self.art == "exFAT" else None, e.zusammen) if e.nr else []

    def loeschen(self, e: Eintrag):
        """Datei oder Ordner mit allem darin. Zuerst verschwindet der eine Eintrag, dann wird der Platz frei."""
        if e.eltern is None: raise InhaltFehler("Der oberste Ordner lässt sich nicht löschen.")
        with self.aendern():
            weg = []
            for x in self.baum(e): resources.checkpoint(); weg += self._alle_laeufe(x)
            self._staende.clear(); self._streichen(e); self.p.fertig(); self._nehmen(weg, False)

    def umbenennen(self, e: Eintrag, neu: str) -> Eintrag:
        if e.eltern is None: raise InhaltFehler("Der oberste Ordner lässt sich nicht umbenennen.")
        if neu == e.name: return e
        self._name_pruefen(e.eltern, neu, e)
        return self._umziehen(e, e.eltern, neu)

    def verschieben(self, e: Eintrag, ziel: Eintrag) -> Eintrag:
        x = ziel
        while x is not None:
            if x.lagen is not None and x.lagen == e.lagen: raise InhaltFehler("Ein Ordner passt nicht in sich selbst.")
            x = x.eltern
        self._name_pruefen(ziel, e.name)
        return self._umziehen(e, ziel, e.name)

    def _umziehen(self, e: Eintrag, o: Eintrag, name: str) -> Eintrag:
        """Neuer Eintrag mit demselben Inhalt, dann der alte weg"""
        with self.aendern():
            alt = Eintrag(e.name, lagen=e.lagen)
            lagen = self._einfuegen(o, self._satz_umbenannt(o, name, e)); self._staende.clear(); self.p.fertig(); self._streichen(alt)
            e.name, e.eltern, e.lagen, e.extra = name, o, lagen, None
            self._umgezogen(e, o)
        return e

    def _satz_umbenannt(self, o: Eintrag, name: str, e: Eintrag) -> bytes: raise NotImplementedError      # alles bleibt (Zeiten, Kennzeichen, Ort), nur der Name ist neu
    def _umgezogen(self, e: Eintrag, o: Eintrag): pass


class _Aendern:
    """Klammer um jede Änderung: vorher das Zeichen „nicht sauber getrennt“, nachher (wenn alles geklappt hat und es vorher sauber war) wieder weg"""

    def __init__(self, fs): self.fs = fs

    def __enter__(self):
        fs = self.fs; g = fs.nur_lesen_grund()
        if g: raise InhaltFehler(g)
        if not fs._offen and not fs.unsauber: fs._zeichen(False); fs.p.fertig()
        fs._offen += 1

    def __exit__(self, *_a):
        fs = self.fs; fs._offen -= 1
        if not fs._offen:
            fs.p.fertig()
            if not fs.unsauber: fs._zeichen(True); fs.p.fertig()


# ---------------------------------------------------------------- exFAT
def _summe(satz: bytes) -> int:
    """Prüfsumme über alle Einträge einer Datei (ohne ihr eigenes Feld)"""
    s = 0
    for i, v in enumerate(satz):
        if i != 2 and i != 3: s = ((s & 1) << 15 | s >> 1) + v & 0xFFFF
    return s


def _summe32(b: bytes, s: int = 0, ohne=()) -> int:
    for i, v in enumerate(b):
        if i not in ohne: s = ((s & 1) << 31 | s >> 1) + v & 0xFFFFFFFF
    return s


# Groß- und Kleinschreibung nach der exFAT-Beschreibung von Microsoft (Abschnitt 7.2.5.1, „Recommended Up-case Table“, Prüfsumme 0xE619D30D):
# genau diese Tabelle schreiben auch Windows, macOS und Linux auf jedes neue Laufwerk. Gepackt mit zlib.
GROSS_SUMME = 0xE619D30D
GROSS = ("c-pPlb<h^amIm;i?ipO(;MQ-Sh8J%%xVr}n5FCPq5FmsQLI}a#-QC@t5BP9*cR~mu1b09Cklos<d)cbHHoxjWo|-x{-P6@$LU=+7C43Qx7$T;KC1Q&>BCd!h;)?_#p$LgjL?V$`BoRqPGLc-Q5Gh3}"
         "ky@k?T7-oWB&<j)(us&jFEWUXB9q80vWTq0iEJXf$RToyTq3vlROAtPMLv;V6c7bPAyHTq5k*BYQCyS|B}FMwT9grGMLAJkR1g(KB~e*a5ub^wqME2KYKWTRb5Tpw7InlIqOPbX>Wc=Vp=cx;izcG!"
         "|Em6H(M|j!x{Ds7r|2bmi$0>S=qLJ%0b-ySBnFEiVyGA<hKmtmq!=Yei!oxX7$?Sy31Xs{Bqoa~Vyc)Xri&S3rkEvWi#cMhm?!3o1!AFCBo>P$VyRdrmWvf)rC23ai#1}cSSQwt4Pv9%BsPmJB1&u("
         "+r)MeEp~{VVwc!0_K3Y=pV%)Bh=bygI4q8cqvDu2E>4J(;*>Zo&WN+(oH#Eoh>PNqxGb)StK!=Ku>QqA)pzkQ{hkCLVn8g21MwgMgdh<lfn<;ZQb8IB13_AdKnBPJS-?Sd$m!+sazh@-2L-%>P#B6r"
         "aVQC;p)8b#ie4qC0#%_p)P!142kJt7Xb6p=DKvu?&<a{Z8)ysdp#yY;PS6>;ct63<@C)?tO3PkeZ|DpCy#X-D8|)2%Vcu|Wgg4R~1!KIi-g9rfH^G|-MdcK4syEFeIm4R?vtcgG_ZGk+Z?U(;TMEm)"
         "6|l-%?X7`zu)*61o4qYw6m0Wec+uVtZ>P7*+wJW^+vn{^JLnxkI|9ex1e}61a1JiOB^d5qh3jwwZo)0N4R_!!+=qwWBkwWVQ+ST^y@c2B7TyCEzx=TI5CdXC9Eb-AAOwjZ2_%CQkP6a37)V-~79x-V"
         "GC>w_kR5VDZpb6^%6u}vEFcTYmaecYEQ`ukuDC2AOG0T`MwXT3paN8aDo_=w%NnvK=BU3{TYi|Cx^je9Uyk$|%0{xWY$C^aU&>~3tk*)el&$1fasp<ljcn%H%6787oa%Lu-^pp-_p%e_s<Zr2c9B2H"
         "uJUKuO}22|We+*u>m_^3MP6UoPxhAs<Z`c!{4ir><uEy1j*uheD7nEKBge{da=e@%C(223vYaBP%4u@CoFQk*S#q|VBj?I_a=u(37s^F)v0NgT%4Kr7Tp?G=RdTglBiG7xa=qLjH_A<Nv)m%1<W{*&"
         "ZkN$=hukT5$=z~~+$;CV{qlf3C=bcQ@`yYtkICcmgghxv$<y+TJS)%1^YVhcC@;y&@`}7FugUB3S9wGJCU45$<t_P#ye<EfcjRC4uDmDj%LnqId?X*sC-SL$CZEd}@}+zwU&}Z0t$ZinOUA9=Q&K7A"
         "t3bt2F;y%TTg6dvRXi16B~S@fNPVIbsl+OYN~)5n<SK<qsZy!bDvi=Atc)UMRa%u!MO1o~L1k2#RA!Y$WmQgPQ`uDxl~d(Xxz(pCkIJj^sr;&dDyRyn!m5ZWs*0)Ns)Q=3N~zMSj4G?jsq(6Vs;DZd"
         "%BqU`OjT9YRCQHD)l{FWTB^3HqrOmeRXtT-HBb#zBh^?nQBBpCs+nr8TBw$)mHJAxR$r?&>KoNowNvfYx2l8sPIXk@t4`_%)mi<hx~QL2SM^T4SFF0L9;&D6rFyGAs;}y&`l|tIpc<qGt08Kr8m5M;"
         "5o)9wrADhUYOETk#;XZxqMD>8t0`)#nx>|!8EU4QrDm%+YOb26=Bov2p<1LCt0g$rzaMGkf1`fRe^Ed5@3S9M$JGgSQk_z#)fshGom1!GB3y>6a2;;IO}GWO;SSt|`|wabQm@n#^;A7m&(#ZfrC!6^"
         "|F{MMH-70W-}eJQh9A?9<;V8p_;LMsetbWHpU@BapZJOV#C{S#sh`YG?x*lm`l<ZXei~o<Vc+=VTR*Lz&X4%%{S1CaKa-!?&*EqGouAFm?&tVF*Z-^jHHBu-0$M?9XajAbJ#>JM&<Q$27w8JzpgZ)0"
         "-hLmyuiww_?+@??`h)zzFcgNvNEi)cVLVKP$uJeB!%UbBb74L#gvGEFmcvR|4QpXNY=q4a1=}Fn-vPT|5A1^ja0re-w0|5<!f7}Q=iwq;hO2NLZoo~r1-Ic2+=ct_5FW!*cn&Y&HN1uQfY-i20xoY5"
         "17blOhzAKE1c@L?kTggZBo9&qDT7o&>L5*^gK%I13T%)zNEbwc^g)IoV~{Dx9ApWy1}?}JWDjx#IfGn5?%>lPPmnjr7vv8L1O<aaLE)fCP&6nO6c0)SC4*8y>7YzdHYgXA4=Mx|gGxc=pi1yrP&KF)"
         "R1azdHG|KCT0!lgPVhxgH>elX4;lmwgGNE)ph?j5|MmFH&yzQI-E|M$Q}@!nbsybV_tX9L06kC-(u4I7JyZ|V!}SO~QjgN3^%y-?kJIDz1U*qt(v$TRJylQB)AbBJQ_s?~^&CA{&(rhu0=-Z#(u?&H"
         "y;LvL%k>JqQm@jh^%}iauhZ-G2E9>l(wp@b9i_MGZF;+o);si0y-V-bd-PttPw&?U^g(?{AJ#|oQGHAw*C+HzeM+C!XY^TpPM_Bo^hJG1U)ERjReeog*T3o;`Zs-3|E_Q8KlE+=r@o{A(s%VeeP2J&"
         "5A`GcSU=HE^)vlkztAuBEB#u((QoxT{a*8jm-`Qo_b?V|I0nRmI1mpKKnM~+5=aIqAQhy64;w*Rh(HF&1X;jAcE}02ArIt(0#FEwKrtu*rJxLyg9=aysz6n!4mF_`)PcHC9~weqXbR1s1+;?J&<5H<"
         "d*}cip%Zk5F3=UaL3ij0y`eAkhk-B{hQe?d38P^wj1Nx;PYh2APYzEBPYq8CPY=%s&xF}97v{r4SPV;HIjn@$uol+CM%WBdunnSNC+vp3upbV>VK@rM;Ut`fvv3|R!ezJ$*Wm`-gj;YM?!aBR4-ern"
         "JcZ}*5?+Vjgx`kWh2Muc9LvNuaZFqj&%`$gOhWU|IfY4SQkm2yjnO8VN&XKxY>dfdGMg+Wt8pfq$!>Cdlna=GrjRLYikPCNm?{2Iu3##fN~W@@Vm>qFO!<GvRZTTh-PAKRO#@TQG%|He6H^ztK5|3k"
         "#>lPB*QSm6#<Vr<OndX~M|rc^V)mN@=Ab!bE}Bc`rFmuUn7_<x^Tu>HJ<LEe$P6|^%uqAT3^yY_$`j2bGuccrQ_VCp-OTtXFEoqHVzb07HOtI$v*M$?(QGoSO_W({)|vHY!{7NspQ6lGv(0Qb(PoF)"
         "X?B_2W{=rx_WfsHcbOyRs5xfNn+xWoIb}|pGv=&0_jmp<j?3nXxoWPN+vZPm!~AA$n!Dzf`Qz{WVSIPZJ#*hYFb~Zm^VmEwPt7y)+`RaE{2#{t#Jn@_4dcTepEsn)r+{KmOo~OZDGtS@cod%!P(ljP"
         "CzOa1QxZx_$tXFcpp=w~Qd1hzSo(&DETyG%6ruE#fihAi%1l`(D>=$W*(nF*q+FDnKBYXAm-115DnJFP5EZ5(RFsNQaVkM2sT7r_GE|nzQF*FB6{!+crYiIqRi$cFooY}``kZP}ZK^|GP+h7=^{D|h"
         "q(;=3nov{vlA2L-YC$cj6@5jm>1%33-%wj>NA2lb>OkL7NBW*R(GS#_exxq+6LqDZsT=)5-Khulq+ZmU`cPl$NBwC44WvOdn1;|$8b-ru1dXIoG@8cHSQ<y;X#!28Ni><J&{Ud6(`g3Hq**kZ=FnW4"
         "NAqa`Eu=-Xn3m8|T1Lxh1+Ao2w3^n?T3SczX#;JfO|+S|P!w&YZM2=DX$S43U9_9_&|ca{`{@83q(gL=j?hs$M#t#{oupHAn$FN!I!EW}0$rp_beXQuRk}vk=~uczztK(loo>+|besO9JM<UbrF(Rr"
         "9?(O2M33nSJ*8*#oL<mNdPT444ZWpz^qv^Mbv!Grvc3&$3>(wNvaxL(8`s9O@ofT|(1z?MHjzzilh~v-nN4m}*pxPvO>NUyZNt`Bveu@x>1@QNw;60ko5^OjS!`D8Y&M(S=CC<!E}PqaYV+8<HlNLJ"
         "3)q6TkS%PB*rK+WEpAKLlD3pBZOhoQwwx_*E7*#*lC5m3*w0W`%~rQHY)$*Qtz~Q5I`#`&*VeQ3Z3ElTHnNRv6Wi2&X`9*RwuNnJTiLH{Yx}irW52O&Z9CiEe)})?_q4riZ`%i$E35U94UvtJO_9x!"
         "Es?0m*2uQV_DFPOM`UMYS7di&Ph@XoUu1veK;&TLP~>prNaSebScJJ;Oo87Z(kbV=z{PMeT`U*d#c^?6JQv?3a0y+=ec}?i#4d?T>XNzSE`>|!Qn}PFjnjBg8b{8$v@V^Cxb!ZA%jhz>%r1+|>YU5w"
         "vb!d(DKvA<T?^OJwQ^s<*YFLrbM4)?u7mr|b#&jmPVNWz(RFb@xvuVK*UkOny1O2(C-jEC&>sfEU>FL+VI+)(u`nJc!ep2V(_tpehPf~w7Q$j!3d><7tcJC)9yY>eh=Oep4Le~s?1lYs5DvppI1VS_"
         "G@OO=a1k!URk#i};HLZC-Ex1p+wM<y$NlB*x_j=vd*B|rNA9tE;-0!^?zwy6Ub<KAwR_{<x_9oqV>dH2D>OSaCp0%SFEl^2Aha;FD6}}VB(yZNEVMkdBD6BJDzrMZCbTxRF0?+hA+#~HDYQAXB@`9f"
         "8rl}x9*Pd_2<;5*3hfT<2{ETWX*n&Y;|Qnc44jcOac0iKS=n(m&dxbFC+Fha{3++*yqu5oa{(^Mg}4DX<VM_>n{ZS9lACdJZow_N6@SI8`D<>&-*8)Q$L;xB?!e!1NB*8W@ekaYf8;Lw6L;mGxf}n&"
         "-MI(%<X+sH`*2_G$NhN#59C2Sn1}FC9>&9Y1drrVJetSwSRTjYc>+)5Nj#aS@Km10(|HEZ<XJqM=kQ#f$MbmsFXTnMn3wQUUdGFL1+U~)yqeeWT3*NNc>{0cO}v@6a1?LlZM>bMc?a+0UA&w3@Lt}>"
         "`}qJL<U@RzkML1G#>e>tpX5_~n$PfAKF8<z0$=1ye3`HCRldg8`B%Qdzwu4}op13Ue4GE|JNy^l<$HXeAMitd#E<z2KjmlqoL}%ue#Ni(4Zr1g{GOTr4Oz}1Mg")


def grosstabelle() -> bytes: return zlib.decompress(base64.b85decode(GROSS))


def _gross_liste(roh: bytes) -> list:
    """Tabelle auspacken: 0xFFFF und eine Zahl heißen „so viele Zeichen bleiben, wie sie sind“ → 65536 Zahlen"""
    aus, i, w = [], 0, struct.unpack(f"<{len(roh) // 2}H", roh[:len(roh) // 2 * 2])
    while i < len(w) and len(aus) < 65536:
        if w[i] == 0xFFFF and i + 1 < len(w): aus.extend(range(len(aus), len(aus) + w[i + 1])); i += 2
        else: aus.append(w[i]); i += 1
    return (aus + list(range(len(aus), 65536)))[:65536]


_GROSS_FERTIG = None


def _gross_paar(liste: list) -> tuple: return liste, {i: v for i, v in enumerate(liste) if v != i}


def _gross_standard() -> tuple:
    """(Liste, Übersetzungstabelle für str.translate)"""
    global _GROSS_FERTIG
    if _GROSS_FERTIG is None: _GROSS_FERTIG = _gross_paar(_gross_liste(grosstabelle()))
    return _GROSS_FERTIG


class ExFat(_Cluster):
    art = "exFAT"

    def __init__(self, p):
        super().__init__(p); b = p.lesen(0, 512)
        fat, fat_l, haufen, anzahl, wurzel = struct.unpack_from("<5I", b, 80); ss, cs, zahl = b[108], b[109], b[110]
        if b[3:11] != b"EXFAT   " or b[510:512] != b"\x55\xaa" or not 9 <= ss <= 12 or cs > 25 - ss or zahl not in (1, 2) or not anzahl: raise InhaltFehler(KAPUTT)
        s = 1 << ss; self.c, self.anzahl, self.haufen = s << cs, anzahl, haufen * s
        self.fat_ab = fat * s + (fat_l * s if zahl == 2 and b[106] & 1 else 0); self.schalter = struct.unpack_from("<H", b, 106)[0]
        if self.haufen + anzahl * self.c > p.groesse or fat_l * s < 4 * (anzahl + 2) or fat < 24 or (fat + zahl * fat_l) * s > self.haufen or anzahl >= 0xFFFFFFF5:
            raise InhaltFehler(KAPUTT)
        self.unsauber = bool(self.schalter & 2)
        self.wurzel.nr, self.wurzel.groesse, self._karte, self._karte_st = wurzel, None, None, None; self.gross, self._gross = _gross_standard()
        for i, b in self._saetze(self._ordner_bytes(self.wurzel)[0]):
            if b[0] == 0x81 and self._karte_st is None and (b[1] & 1) == (self.schalter & 1 if zahl == 2 else 0): self._karte_st = struct.unpack_from("<IQ", b, 20)
            elif b[0] == 0x83: self.name = b[2:2 + 2 * min(b[1], 11)].decode("utf-16-le", "replace")
            elif b[0] == 0x82:
                nr, n = struct.unpack_from("<IQ", b, 20)
                if 0 < n <= 128 << 10 and 2 <= nr < anzahl + 2:         # eigene Tabelle des Laufwerks; ist sie kaputt, gilt die übliche
                    try: t = b"".join(self.p.lesen(a, m) for a, m in self._stuecke(self._laeufe(nr, -(-n // self.c), not self._naechster(nr)), 0, n))
                    except InhaltFehler: continue
                    if _summe32(t) == struct.unpack_from("<I", b, 4)[0] and t != grosstabelle(): self.gross, self._gross = _gross_paar(_gross_liste(t))
        if self._karte_st is None or self._karte_st[1] < -(-anzahl // 8): raise InhaltFehler(KAPUTT)

    @staticmethod
    def _saetze(b: bytes):
        """(Nummer, Bytes) jedes Eintrags bis zum Ende-Zeichen; bei Dateien gleich mit allen zugehörigen"""
        i, n = 0, len(b) // 32
        while i < n and b[32 * i]:
            k = 1 + b[32 * i + 1] if b[32 * i] == 0x85 and 2 <= b[32 * i + 1] <= 18 else 1
            yield i, b[32 * i:32 * (i + k)]
            heil = k == 1 or i + k <= n and all(b[32 * j] & 0xC0 == 0xC0 for j in range(i + 1, i + k))
            i += k if heil else 1

    def _schluessel(self, name): return name.translate(self._gross)

    # ---- Tabelle
    def _naechster(self, nr):
        w = struct.unpack("<I", self.p.lesen(self.fat_ab + 4 * nr, 4))[0]
        return 0 if w == 0xFFFFFFFF or not w else w                     # 0: nie eingetragen (die Datei liegt am Stück)

    def _kette_setzen(self, laeufe, danach=0):
        for i, (nr, n) in enumerate(laeufe):
            ziel = laeufe[i + 1][0] if i + 1 < len(laeufe) else danach or 0xFFFFFFFF
            self.p.schreiben(self.fat_ab + 4 * nr, struct.pack(f"<{n}I", *range(nr + 1, nr + n), ziel))

    def _karte_laeufe(self): return self._laeufe(self._karte_st[0], -(-self._karte_st[1] // self.c), not self._naechster(self._karte_st[0]))

    def _belegung(self):
        from tropfen.laufwerk.geheimfach import _bits
        n = -(-self.anzahl // 8); self._karte = bytearray(b"".join(self.p.roh(a, m) for a, m in self._stuecke(self._karte_laeufe(), 0, n)))
        return _bits(bytes(self._karte), self.anzahl)

    def _vormerken(self, laeufe, belegt):
        orte = self._karte_laeufe()
        for nr, n in laeufe:
            a, e = (nr - 2) // 8, (nr - 2 + n - 1) // 8 + 1
            for i in range(nr - 2, nr - 2 + n):
                if belegt: self._karte[i >> 3] |= 1 << (i & 7)
                else: self._karte[i >> 3] &= ~(1 << (i & 7))
            p = a
            for wo, m in self._stuecke(orte, a, e - a): self.p.schreiben(wo, bytes(self._karte[p:p + m])); p += m

    def _zeichen(self, sauber):
        self.p.schreiben(106, struct.pack("<H", self.schalter & ~2 | (0 if sauber else 2)))
        if sauber and self._belegt is not None: self.p.schreiben(112, bytes([self.belegt.count(1) * 100 // self.anzahl]))      # belegt in Prozent

    # ---- Ordner
    def _ordner_stuecke(self, o):
        if o.groesse is None: return [(self._byte(nr), n * self.c) for nr, n in self._laeufe(o.nr)]
        return [(self._byte(nr), n * self.c) for nr, n in self._laeufe(o.nr, -(-o.groesse // self.c), o.zusammen)] if o.groesse else []

    def _art(self, b): return 0 if b & 0x80 else 1 if b else 2

    def _ordner_lesen(self, o):
        b, st = self._ordner_bytes(o); aus = []
        for i, x in self._saetze(b):
            if x[0] != 0x85: continue
            k = len(x) // 32
            if k < 3 or x[32] != 0xC0 or struct.unpack_from("<H", x, 2)[0] != _summe(x): self.kaputt += 1; continue
            laenge, gueltig, nr, groesse = x[35], *struct.unpack_from("<Q4xIQ", x, 40)
            u = b"".join(x[32 * j + 2:32 * j + 32] for j in range(2, k) if x[32 * j] == 0xC1)[:2 * laenge]
            if not laenge or len(u) != 2 * laenge or gueltig > groesse or groesse > self.anzahl * self.c: self.kaputt += 1; continue
            attr = struct.unpack_from("<H", x, 4)[0]; name = u.decode("utf-16-le", "surrogatepass")
            e = Eintrag(name, bool(attr & 0x10), groesse, _aus_dos(struct.unpack_from("<I", x, 12)[0], x[21], x[23]), nr, zusammen=bool(x[33] & 2), gueltig=gueltig, attribute=attr, eltern=o)
            e.lagen = [self._lage(st, i + j) for j in range(k)]; e.verborgen = attr & 6 == 6 or name.lower() in SYSTEMORDNER
            aus.append(e)
        return aus

    def _satz(self, o, name, attribute, nr, groesse, zusammen, zeit):
        u = name.encode("utf-16-le", "surrogatepass"); k = -(-len(u) // 30); w, h, z = _nach_dos(zeit)
        g = b"".join(struct.pack("<H", self.gross[x]) for x in struct.unpack(f"<{len(u) // 2}H", u)); s = 0
        for v in g: s = ((s & 1) << 15 | s >> 1) + v & 0xFFFF
        satz = bytearray(struct.pack("<BBHHHIIIBBBBB7x", 0x85, k + 1, 0, attribute, 0, w, w, w, h, h, z, z, z)
                         + struct.pack("<BBBBHHQIIQ", 0xC0, 3 if zusammen and nr else 1, 0, len(u) // 2, s, 0, groesse, 0, nr, groesse)
                         + b"".join(b"\xc1\0" + u[i:i + 30].ljust(30, b"\0") for i in range(0, len(u), 30)))
        satz[2:4] = struct.pack("<H", _summe(satz))
        return bytes(satz)

    def _satz_umbenannt(self, o, name, e):
        neu = self._satz(o, name, 0, 0, 0, False, 0); x = bytearray(self.p.lesen(e.lagen[0], 32) + self.p.lesen(e.lagen[1], 32) + neu[64:])
        x[1], x[35], x[36:38] = neu[1], neu[35], neu[36:38]; x[2:4] = struct.pack("<H", _summe(x))
        return bytes(x)

    def _satz_aendern(self, e: Eintrag):
        """Länge, Anfang und „liegt am Stück“ eines vorhandenen Eintrags neu schreiben"""
        x = bytearray(b"".join(self.p.lesen(a, 32) for a in e.lagen))
        x[33] = x[33] & ~2 | (2 if e.zusammen and e.nr else 0); struct.pack_into("<Q4xIQ", x, 40, e.gueltig, e.nr, e.groesse)
        w, h, z = _nach_dos(e.zeit); struct.pack_into("<I", x, 12, w); x[21], x[23] = h, z
        x[2:4] = struct.pack("<H", _summe(x)); self._an_orte(e.lagen, bytes(x))

    def _wachsen(self, o, byte):
        laeufe = self._laeufe(o.nr) if o.groesse is None else self._laeufe(o.nr, -(-o.groesse // self.c), o.zusammen) if o.groesse else []
        letzter = laeufe[-1][0] + laeufe[-1][1] - 1 if laeufe else 0
        neu = self._suchen(-(-byte // self.c), letzter); self._nehmen(neu, True)
        for nr, n in neu: self.p.schreiben(self._byte(nr), bytes(n * self.c))
        if o.groesse is None: self._kette_setzen([[letzter, 1]] + neu); return
        zusammen = len(neu) == 1 and (not laeufe or len(laeufe) == 1 and o.zusammen and neu[0][0] == letzter + 1)
        if not zusammen: self._kette_setzen((laeufe if o.zusammen else [[letzter, 1]] if laeufe else []) + neu)
        self.p.fertig()
        o.nr, o.zusammen, o.groesse = o.nr or neu[0][0], zusammen, o.groesse + sum(n for _nr, n in neu) * self.c
        o.gueltig = o.groesse; self._satz_aendern(o)

    def _streichen(self, e):
        for a in e.lagen: self.p.schreiben(a, bytes([self.p.lesen(a, 1)[0] & 0x7F]))

    def _austauschen(self, e, laeufe, groesse, zeit):
        alt = self._datei_laeufe(e)
        e.nr, e.zusammen, e.groesse, e.gueltig, e.zeit = laeufe[0][0] if laeufe else 0, len(laeufe) == 1, groesse, groesse, zeit
        self._satz_aendern(e); self.p.fertig(); self._nehmen(alt, False)
        return e


# ---------------------------------------------------------------- FAT12, FAT16, FAT32
class Fat(_Cluster):
    art = "FAT32"

    def __init__(self, p):
        super().__init__(p); b = p.lesen(0, 512)
        s, sc, res, zahl, wz, t16, _m, f16 = struct.unpack_from("<HBHBHHBH", b, 11); t32, f32 = struct.unpack_from("<II", b, 32); je = f16 or f32; ganz = t16 or t32
        if b[510:512] != b"\x55\xaa" or s not in (512, 1024, 2048, 4096) or not sc or sc & sc - 1 or not res or zahl not in (1, 2) or not je or ganz * s > p.groesse: raise InhaltFehler(KAPUTT)
        self.wurzel_ab, self.wurzel_n = (res + zahl * je) * s, wz * 32; daten = res + zahl * je + -(-wz * 32 // s)
        if daten >= ganz: raise InhaltFehler(KAPUTT)
        self.c, self.haufen, self.anzahl = sc * s, daten * s, (ganz - daten) // sc
        self.bits = 32 if not f16 else 12 if self.anzahl < 4085 else 16
        if self.c > 256 << 10 or not self.anzahl or je * s < (self.anzahl + 2) * self.bits // 8: raise InhaltFehler(KAPUTT)
        self.art, self.s = f"FAT{self.bits}", s; self.ende = {12: 0xFFF, 16: 0xFFFF, 32: 0x0FFFFFFF}[self.bits]; alle = [res * s + i * je * s for i in range(zahl)]
        self.info = None
        if self.bits == 32:
            schalter, _v, self.wurzel.nr, info = struct.unpack_from("<HHIH", b, 40)
            if schalter & 0x80: alle = [alle[schalter & 15]] if schalter & 15 < zahl else alle[:1]      # nur eine der Tabellen wird benutzt
            if 0 < info < res and p.lesen(info * s, 4) == b"RRaA" and p.lesen(info * s + 484, 4) == b"rrAa": self.info = info * s
            if not 2 <= self.wurzel.nr < self.anzahl + 2: raise InhaltFehler(KAPUTT)
        self.fats = alle; self.unsauber = self.bits > 12 and not self._wert(1) & (1 << (27 if self.bits == 32 else 15))
        for i in range(0, len(r := self._ordner_bytes(self.wurzel)[0]), 32):
            if not r[i]: break
            if r[i] != 0xE5 and r[i + 11] & 0x18 == 8 and r[i + 11] != 15: self.name = r[i:i + 11].decode("cp850", "replace").rstrip(); break

    # ---- Tabelle
    def _wert(self, nr: int) -> int:
        a = self.fats[0]
        if self.bits == 32: return struct.unpack("<I", self.p.lesen(a + 4 * nr, 4))[0]
        if self.bits == 16: return struct.unpack("<H", self.p.lesen(a + 2 * nr, 2))[0]
        return struct.unpack("<H", self.p.lesen(a + nr + nr // 2, 2))[0] >> (4 if nr & 1 else 0) & 0xFFF

    def _naechster(self, nr):
        w = self._wert(nr) & (0x0FFFFFFF if self.bits == 32 else 0xFFFF)
        return 0 if w >= self.ende - 7 else w or -1                     # 0 mitten in einer Kette: kaputt

    def _werte(self, nr: int, werte: list):
        """Werte ab Eintrag nr in alle Tabellen schreiben"""
        for a in self.fats:
            if self.bits == 32:                                         # die obersten 4 Bit gehören dem Dateisystem und bleiben
                alt = struct.unpack(f"<{len(werte)}I", self.p.lesen(a + 4 * nr, 4 * len(werte)))
                self.p.schreiben(a + 4 * nr, struct.pack(f"<{len(werte)}I", *(w | v & 0xF0000000 for w, v in zip(werte, alt))))
            elif self.bits == 16: self.p.schreiben(a + 2 * nr, struct.pack(f"<{len(werte)}H", *werte))
            else:
                for i, w in enumerate(werte, nr):
                    ort = a + i + i // 2; v = struct.unpack("<H", self.p.lesen(ort, 2))[0]
                    self.p.schreiben(ort, struct.pack("<H", v & 0x000F | w << 4 if i & 1 else v & 0xF000 | w))

    def _kette_setzen(self, laeufe, danach=0):
        for i, (nr, n) in enumerate(laeufe): self._werte(nr, [*range(nr + 1, nr + n), laeufe[i + 1][0] if i + 1 < len(laeufe) else danach or self.ende])

    def _belegung(self):
        from tropfen.deps import HAS_NP, np
        if self.bits == 12: return bytearray(int(self._wert(i) != 0) for i in range(2, self.anzahl + 2))
        breit = self.bits // 8; roh = b"".join(self.p.roh(self.fats[0] + i, min(BLOCK, (self.anzahl + 2) * breit - i)) for i in range(0, (self.anzahl + 2) * breit, BLOCK))
        if HAS_NP: x = np.frombuffer(roh, "<u4" if breit == 4 else "<u2")[2:]; return bytearray(((x & self.ende) != 0).astype(np.uint8).tobytes())
        return bytearray(int(v & self.ende != 0) for v, in struct.iter_unpack("<I" if breit == 4 else "<H", roh))[2:]

    def _vormerken(self, laeufe, belegt):
        for nr, n in laeufe:                                            # belegt: ein vorläufiges Ende je Cluster, die Kette kommt gleich danach
            for i in range(0, n, 1 << 16): self._werte(nr + i, [self.ende if belegt else 0] * min(1 << 16, n - i))
        if self.info is not None: self.p.schreiben(self.info + 488, struct.pack("<II", self.belegt.count(0), min(self._hinweis + 2, self.anzahl + 1)))

    def _zeichen(self, sauber):
        if self.bits == 12: return
        bit = 1 << (27 if self.bits == 32 else 15); w = self._wert(1); w = w | bit if sauber else w & ~bit
        for a in self.fats: self.p.schreiben(a + self.bits // 8, struct.pack("<I" if self.bits == 32 else "<H", w))

    def _groesse_pruefen(self, n):
        if n >= 1 << 32: raise InhaltFehler("Dieses Laufwerk hat FAT32: Dort geht keine Datei ab 4 GB. Ein neues Laufwerk mit exFAT kann das.")

    # ---- Ordner
    def _ordner_stuecke(self, o):
        if o.eltern is None and self.bits != 32: return [(self.wurzel_ab, self.wurzel_n)]
        return [(self._byte(nr), n * self.c) for nr, n in self._laeufe(o.nr)]

    def _art(self, b): return 2 if not b else 1 if b == 0xE5 else 0

    @staticmethod
    def _kurzsumme(k: bytes) -> int:
        s = 0
        for v in k: s = ((s & 1) << 7 | s >> 1) + v & 0xFF
        return s

    def _ordner_lesen(self, o):
        b, st = self._ordner_bytes(o); aus, lang = [], []
        for i in range(len(b) // 32):
            x = b[32 * i:32 * i + 32]
            if not x[0]: break
            if x[0] == 0xE5: lang = []; continue
            if x[11] & 0x3F == 15: lang = [i] if x[0] & 0x40 else lang + [i]; continue
            alt, lang = lang, []
            if x[11] & 8 or x[:11] in (b".          ", b"..         "): continue
            kurz = x[:11]; name = ""; teile = [b[32 * j:32 * j + 32] for j in alt]
            if teile and [t[0] & 0x3F for t in teile] == list(range(len(teile), 0, -1)) and all(t[13] == self._kurzsumme(kurz) for t in teile):
                u = b"".join(t[1:11] + t[14:26] + t[28:32] for t in reversed(teile)); w = struct.unpack(f"<{len(u) // 2}H", u); n = w.index(0) if 0 in w else len(w)
                name = u[:2 * n].decode("utf-16-le", "surrogatepass")
            if not name:
                alt = []; v = (b"\xe5" + kurz[1:8] if kurz[0] == 5 else kurz[:8]).decode("cp850", "replace").rstrip(); h = kurz[8:].decode("cp850", "replace").rstrip()
                name = (v.lower() if x[12] & 8 else v) + ("." + (h.lower() if x[12] & 16 else h) if h else "")
            hoch, zeit, datum, tief, groesse = struct.unpack_from("<HHHHI", x, 20); nr = tief | hoch << 16 if self.bits == 32 else tief; ordner = bool(x[11] & 0x10)
            if not name or nr and not 2 <= nr < self.anzahl + 2 or not ordner and groesse > self.anzahl * self.c or ordner and not nr: self.kaputt += 1; continue
            e = Eintrag(name, ordner, 0 if ordner else groesse, _aus_dos(datum << 16 | zeit), nr, attribute=x[11], eltern=o, extra=kurz)
            e.lagen = [self._lage(st, j) for j in alt + [i]]; e.verborgen = x[11] & 6 == 6 or name.lower() in SYSTEMORDNER
            aus.append(e)
        return aus

    def _kurzname(self, o: Eintrag, name: str) -> tuple:
        """(11 Byte, reicht das allein?) – der Name für sehr alte Programme: BRIEF~1.TXT"""
        erlaubt = set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!#$%&'()-@^_`{}~")
        stamm, punkt, ext = name.rpartition("."); stamm, ext = (stamm, ext) if punkt and stamm else (name, "")
        def knapp(t): return bytes(v if v in erlaubt else 95 for v in t.upper().replace(" ", "").replace(".", "").encode("ascii", "replace"))
        a, e = knapp(stamm), knapp(ext)[:3]; voll = a.ljust(8) + e.ljust(3)
        if name == name.upper() and len(a) <= 8 and a and (a + (b"." + e if e else b"")).decode() == name: return voll, True
        da = self._stand(o).kurz; a = a or b"_"; z = binascii.crc32(name.encode("utf-8", "surrogatepass"))
        for i in range(1 << 16):                                        # ~1 bis ~9, dann mit einer Prüfsumme des Namens darin (wie Windows)
            k = (a[:6] + b"~%d" % (i + 1) if i < 9 else a[:2].ljust(2, b"_") + b"%04X~1" % (z + i & 0xFFFF)).ljust(8) + e.ljust(3)
            if k not in da: return k, False
        raise InhaltFehler("Dieser Ordner hat zu viele Einträge.")

    def _satz(self, o, name, attribute, nr, groesse, zusammen, zeit):
        kurz, reicht = self._kurzname(o, name); w, h, _z = _nach_dos(zeit); lang = b""
        if not reicht:
            u = name.encode("utf-16-le", "surrogatepass"); u += b"\0\0" if len(u) % 26 else b""; k = -(-len(u) // 26); u = u.ljust(26 * k, b"\xff"); s = self._kurzsumme(kurz)
            for i in range(k, 0, -1):
                t = u[26 * (i - 1):26 * i]
                lang += bytes([i | (0x40 if i == k else 0)]) + t[:10] + bytes([15, 0, s]) + t[10:22] + b"\0\0" + t[22:26]
        return lang + kurz + struct.pack("<BBBHHHHHHHI", attribute & 0x3F, 0, h, w & 0xFFFF, w >> 16, w >> 16, nr >> 16 if self.bits == 32 else 0, w & 0xFFFF, w >> 16, nr & 0xFFFF,
                                         0 if attribute & 0x10 else groesse)

    def _satz_umbenannt(self, o, name, e):
        neu = self._satz(o, name, 0, 0, 0, False, 0); alt = self.p.lesen(e.lagen[-1], 32)
        return neu[:-21] + bytes([alt[11], 0]) + alt[13:]

    def _kurz_gelesen(self, e): return self.p.lesen(e.lagen[-1], 11)

    def _wachsen(self, o, byte):
        if o.eltern is None and self.bits != 32: raise InhaltFehler("Im obersten Ordner dieses Laufwerks ist kein Platz mehr für weitere Namen. Bitte einen Unterordner benutzen.")
        laeufe = self._laeufe(o.nr); letzter = sum(laeufe[-1]) - 1
        if sum(n for _nr, n in laeufe) * self.c + byte > 65536 * 32: raise InhaltFehler("Dieser Ordner hat zu viele Einträge.")
        neu = self._suchen(-(-byte // self.c), letzter); self._nehmen(neu, True)
        for nr, n in neu: self.p.schreiben(self._byte(nr), bytes(n * self.c))
        self._kette_setzen(neu); self.p.fertig(); self._kette_setzen([[letzter, 1]], neu[0][0])

    def _leerer_ordner(self, o, nr):
        w, h, _z = _nach_dos(time.time()); eltern = 0 if o.eltern is None else o.nr
        def punkt(n, k): return n.ljust(11) + struct.pack("<BBBHHHHHHHI", 0x10, 0, h, w & 0xFFFF, w >> 16, w >> 16, k >> 16 if self.bits == 32 else 0, w & 0xFFFF, w >> 16, k & 0xFFFF, 0)
        return (punkt(b".", nr) + punkt(b"..", eltern)).ljust(self.c, b"\0")

    def _umgezogen(self, e, o):
        """„..“ eines verschobenen Ordners zeigt auf den neuen Ort"""
        e.extra = self.p.lesen(e.lagen[-1], 11)
        if not e.ordner: return
        a = self._byte(e.nr) + 32; nr = 0 if o.eltern is None else o.nr
        if self.p.lesen(a, 11) != b"..         ": return
        if self.bits == 32: self.p.schreiben(a + 20, struct.pack("<H", nr >> 16))
        self.p.schreiben(a + 26, struct.pack("<H", nr & 0xFFFF))

    def _streichen(self, e):
        for a in reversed(e.lagen): self.p.schreiben(a, b"\xe5")        # zuerst der eigentliche Eintrag, dann die Teile des langen Namens

    def _austauschen(self, e, laeufe, groesse, zeit):
        alt = self._datei_laeufe(e); nr = laeufe[0][0] if laeufe else 0; w, _h, _z = _nach_dos(zeit); a = e.lagen[-1]
        x = bytearray(self.p.lesen(a, 32)); struct.pack_into("<HHHHI", x, 20, nr >> 16 if self.bits == 32 else 0, w & 0xFFFF, w >> 16, nr & 0xFFFF, groesse)
        self.p.schreiben(a, bytes(x)); self.p.fertig(); self._nehmen(alt, False)
        e.nr, e.groesse, e.gueltig, e.zeit = nr, groesse, groesse, zeit
        return e


# ======================================================================================================
# Öffnen und neu anlegen
# ======================================================================================================
def oeffnen(lw) -> Dateisystem:
    """Das Dateisystem auf einem offenen (entsperrten) Tropfen-Laufwerk"""
    p = Partition(lw); art = K.dateisystem(p.lesen(0, 4096))
    if art == "exFAT": return ExFat(p)
    if art == "FAT": return Fat(p)
    if art in ("NTFS", "ext"):
        from tropfen.laufwerk import fremde
        return (fremde.Ntfs if art == "NTFS" else fremde.Ext)(p)
    raise InhaltFehler("Auf diesem Laufwerk ist kein Dateisystem, das Tropfen kennt (exFAT, FAT32, NTFS oder ext4).")


def formatieren(lw, name: str = "Tropfen") -> ExFat:
    """Leeres exFAT auf ein offenes, neues Laufwerk schreiben. Was vorher darin war, ist danach weg."""
    p = Partition(lw); s, g = lw.bs, p.groesse; ss = s.bit_length() - 1
    c = max(s, 4096 if g <= 256 << 20 else 32768 if g <= 32 << 30 else 131072 if g <= 16 << 40 else 1 << 20)       # wie Windows
    rund = 1 << 20 if g >= 1 << 30 else 64 << 10
    fat_ab = 64 << 10; anzahl = (g - fat_ab) // c; fat_n = -(-4 * (anzahl + 2) // s) * s
    haufen = -(-(fat_ab + fat_n) // rund) * rund; anzahl = min((g - haufen) // c, 0xFFFFFFF0)
    gross, karte_n = grosstabelle(), -(-anzahl // 8); kc, gc = -(-karte_n // c), -(-len(gross) // c); benutzt = kc + gc + 1
    karte = bytearray(karte_n)
    for i in range(benutzt): karte[i >> 3] |= 1 << (i & 7)
    for i in range(0, fat_n, BLOCK): resources.checkpoint(); p.schreiben(fat_ab + i, bytes(min(BLOCK, fat_n - i)))
    fat = [0xFFFFFFF8, 0xFFFFFFFF] + [i + 1 for i in range(2, 2 + benutzt)]
    for i in (1 + kc, 1 + kc + gc, 1 + benutzt): fat[i] = 0xFFFFFFFF    # Ende der drei Ketten: Belegung, Groß-Tabelle, oberster Ordner
    p.schreiben(fat_ab, struct.pack(f"<{len(fat)}I", *fat))
    def ort(nr): return haufen + (nr - 2) * c
    p.schreiben(ort(2), bytes(karte).ljust(kc * c, b"\0")); p.schreiben(ort(2 + kc), gross.ljust(gc * c, b"\0"))
    kurz = name[:11]
    while len(kurz.encode("utf-16-le", "surrogatepass")) > 22: kurz = kurz[:-1]
    u = kurz.encode("utf-16-le", "surrogatepass")
    wurzel = (struct.pack("<BB", 0x83, len(u) // 2) + u.ljust(30, b"\0") if u else b"\x03".ljust(32, b"\0"))
    wurzel += struct.pack("<BB18xIQ", 0x81, 0, 2, karte_n) + struct.pack("<B3xI12xIQ", 0x82, GROSS_SUMME, 2 + kc, len(gross))
    p.schreiben(ort(1 + benutzt), wurzel.ljust(c, b"\0"))
    boot = bytearray(s); boot[0:11] = b"\xeb\x76\x90EXFAT   "
    struct.pack_into("<QQIIIII4sHHBBBBB", boot, 64, lw.lay["pad"], g // s, fat_ab // s, fat_n // s, haufen // s, anzahl, 1 + benutzt, os.urandom(4), 0x0100, 0, ss,
                     (c // s).bit_length() - 1, 1, 0x80, benutzt * 100 // anzahl)
    boot[120:510] = b"\xf4" * 390; boot[510:512] = b"\x55\xaa"
    mehr = bytes(s - 4) + b"\0\0\x55\xaa"; region = bytes(boot) + mehr * 8 + bytes(2 * s)
    region += struct.pack("<I", _summe32(region, ohne=(106, 107, 112))) * (s // 4)
    p.schreiben(12 * s, region); p.schreiben(0, region); p.fertig()
    return ExFat(Partition(lw))


# ======================================================================================================
# Ganze Aufträge: herausholen und hineinlegen
# ======================================================================================================
def _melder(gesamt: int, text: str):
    stand = {"n": 0}

    def weiter(n: int):
        stand["n"] += n; resources.checkpoint(); resources.progress(stand["n"] / max(1, gesamt), text, stand["n"])
    return weiter


def herausholen(fs: Dateisystem, eintraege: list, ziel: str) -> dict:
    """Dateien und Ordner in einen Ordner draußen kopieren. Nichts wird überschrieben („(2)“). → {dateien, ordner, byte, ausgelassen: [(Pfad, Grund)], pfade}"""
    from tropfen.core.folder import _frei
    from tropfen.data import fileio
    aus = {"dateien": 0, "ordner": 0, "byte": 0, "ausgelassen": [], "pfade": []}
    resources.stage("lw-lesen", "Laufwerk lesen", None)
    plan = [(e, [x for x in fs.baum(e)]) for e in eintraege]; gesamt = sum(x.groesse or 0 for _e, l in plan for x in l if not x.ordner)
    os.makedirs(ziel, exist_ok=True); frei = _platz(ziel)
    if frei is not None and frei < gesamt: raise InhaltFehler("Im Zielordner ist nicht genug Platz.")
    resources.stage("lw-holen", "Dateien herausholen", max(0.5, gesamt / 80e6)); melden = _melder(gesamt, "Dateien herausholen")
    for e, alle in plan:
        orte = {id(fs.wurzel if e.eltern is None else e.eltern): ziel}; oben = None
        for x in alle:
            resources.checkpoint()
            if x.eltern is None: orte[id(x)] = ziel; aus["pfade"].append(ziel); continue      # der oberste Ordner selbst: nur sein Inhalt
            hier = orte.get(id(x.eltern))
            if hier is None: continue                                                         # der Ordner darüber ging schon nicht
            p = _frei(os.path.join(hier, name_heraus(x.name)))
            try:
                if x.verweis: raise InhaltFehler(x.verweis if isinstance(x.verweis, str) else "Verweis auf eine andere Datei")
                if x.ordner: os.mkdir(p); orte[id(x)] = p; aus["ordner"] += 1
                else:
                    t = fileio.temp_name(p)
                    try:
                        with open(t, "xb") as f:
                            for b in fs.strom(x): f.write(b); melden(len(b)); aus["byte"] += len(b)
                        if x.zeit > 0:
                            try: os.utime(t, (x.zeit, x.zeit))
                            except OSError: pass
                        os.rename(t, p)
                    except BaseException:
                        try: os.remove(t)
                        except OSError: pass
                        raise
                    aus["dateien"] += 1
                if oben is None: oben = p; aus["pfade"].append(p)
            except (InhaltFehler, ValueError, OSError) as ex:
                if isinstance(ex, OSError) and _voll(ex): raise
                aus["ausgelassen"].append((x.pfad, str(ex)))
        for x in reversed(alle):                                                              # Zeiten der Ordner erst, wenn nichts mehr hineinkommt
            if x.ordner and x.eltern is not None and x.zeit > 0 and id(x) in orte:
                try: os.utime(orte[id(x)], (x.zeit, x.zeit))
                except OSError: pass
    return aus


def _voll(ex: OSError) -> bool:
    import errno
    return ex.errno == errno.ENOSPC or getattr(ex, "winerror", 0) in (39, 112)


def _platz(ordner: str):
    import shutil
    try: return shutil.disk_usage(ordner).free
    except OSError: return None


def hineinlegen(fs: Dateisystem, pfade: list, ordner: Eintrag = None, ersetzen: bool = False) -> dict:
    """Dateien und Ordner von draußen in einen Ordner des Laufwerks kopieren. Gibt es den Namen schon: „(2)“, mit ersetzen die alte Datei austauschen
       (Ordner werden dann zusammengeführt). Verknüpfungen und Geräte bleiben draußen. → {dateien, ordner, byte, ausgelassen, eintraege}"""
    o = ordner or fs.wurzel; aus = {"dateien": 0, "ordner": 0, "byte": 0, "ausgelassen": [], "eintraege": []}; plan, gesamt = [], 0
    g = fs.nur_lesen_grund()
    if g: raise InhaltFehler(g)
    resources.stage("lw-zaehlen", "Dateien zählen", None)

    def sammeln(pfad, tiefe):
        nonlocal gesamt
        resources.checkpoint(); name = os.path.basename(os.path.normpath(pfad))
        try:
            if os.path.islink(pfad): raise InhaltFehler("Verknüpfung")
            if os.path.isdir(pfad):
                if tiefe > TIEFE_MAX: raise InhaltFehler("Hier liegen zu viele Ordner ineinander.")
                return [name, pfad, os.stat(pfad), [y for x in sorted(os.listdir(pfad)) if (y := sammeln(os.path.join(pfad, x), tiefe + 1))]]
            st = os.stat(pfad)
            if not os.path.isfile(pfad): raise InhaltFehler("keine gewöhnliche Datei")
            fs._groesse_pruefen(st.st_size); gesamt += -(-st.st_size // fs.c) * fs.c
            return [name, pfad, st, None]
        except (InhaltFehler, OSError) as ex: aus["ausgelassen"].append((pfad, str(ex))); return None
    plan = [x for p in pfade if (x := sammeln(p, 0))]
    if gesamt > fs.frei: raise InhaltFehler("In diesem Laufwerk ist nicht genug Platz.")
    resources.stage("lw-legen", "Dateien hineinlegen", max(0.5, gesamt / 60e6)); melden = _melder(gesamt, "Dateien hineinlegen")

    def legen(x, wohin):
        name, pfad, st, kinder = x; name = name_hinein(name); gleich = fs.darin(wohin, name)
        if gleich and not (ersetzen and gleich.ordner == (kinder is not None)):
            name = nummeriert(name, lambda n: fs.darin(wohin, n) is not None); gleich = None
        if kinder is not None:
            e = gleich or fs.ordner_neu(wohin, name, st.st_mtime); aus["ordner"] += not gleich
            for k in kinder: legen(k, e)
            return e
        try:
            with open(pfad, "rb") as f: e = fs.datei_neu(wohin, name if not gleich else gleich.name, f, st.st_size, st.st_mtime, melden, gleich)
        except (InhaltFehler, OSError) as ex:
            if isinstance(ex, OSError) and not isinstance(ex, (PermissionError, FileNotFoundError, FileExistsError)): raise
            aus["ausgelassen"].append((pfad, str(ex))); return None
        aus["dateien"] += 1; aus["byte"] += st.st_size
        return e
    with fs.aendern():
        for x in plan: aus["eintraege"].append(legen(x, o))
    aus["eintraege"] = [e for e in aus["eintraege"] if e]
    return aus


def groessen_text(fs: Dateisystem) -> tuple:
    """(belegt, gesamt) in Byte"""
    gesamt = fs.anzahl * fs.c if isinstance(fs, _Cluster) else fs.p.groesse
    return max(0, gesamt - fs.frei), gesamt


def empfohlene_groesse(byte: int) -> int:
    """So groß muss eine neue Laufwerk-Datei sein, damit byte Byte hineinpassen: 10 % Luft, Verwaltung, auf ganze MiB – mindestens 64 MiB"""
    return max(64 << 20, (math.ceil(byte * 1.1 / (1 << 20)) << 20) + K.META + (4 << 20))
