"""(3.9.7) Welche Teile eines NTFS-Laufwerks sind belegt? Gelesen wird direkt vom Datenträger, unter exklusiver Sperre.

Wofür: Beim Umwandeln müssen leere Stücke (16 MiB) nicht gerettet werden (volume.py, Belegungskarte). Ein Fehler hier würde Daten
kosten. Darum gilt ein Stück nur als leer, wenn es ZWEI Stellen auf der Platte leer nennen:
  1. die Belegungstabelle ($Bitmap): ein Bit je Cluster,
  2. die Dateitabelle ($MFT): Jeder einzelne Eintrag wird gelesen, und wo irgendeine Datei liegt, ist belegt – auch wenn die
     Belegungstabelle nach einem Dateisystem-Fehler etwas anderes behauptet.
Dazu kommt als drittes, was Windows selbst kurz vorher sagte (windows.belegung, dienst.umwandeln). Und beides zählt nur, wenn das
Dateisystem in Ordnung ist: Protokoll ($LogFile) abgeschlossen, nicht als fehlerhaft markiert. Passt irgendetwas nicht genau, kommt
Unklar, und Tropfen wandelt einfach alles um – das dauert nur länger.

Aufbau, so weit er hier gebraucht wird: Der Bootsektor nennt Cluster-Größe, Anzahl der Sektoren und den Anfang der MFT. Jeder
MFT-Eintrag hat Attribute; größere liegen in „Läufen“ (erster Cluster, Anzahl). Feste Einträge: 0 $MFT, 2 $LogFile, 3 $Volume, 6 $Bitmap."""
import struct

LISTE, NAME, INFO, DATEN, ENDE = 0x20, 0x30, 0x70, 0x80, 0xFFFFFFFF      # Attribut-Arten
BLOCK = 4 << 20


class Unklar(ValueError):
    pass


def bootsektor(b: bytes) -> dict:
    """Cluster-Größe (Byte), Anzahl Cluster, MFT-Anfang (Byte), Größe eines MFT-Eintrags – oder Unklar."""
    if len(b) < 512 or b[3:11] != b"NTFS    " or b[510:512] != b"\x55\xaa":
        raise Unklar("kein NTFS")
    bps, spc = struct.unpack_from("<H", b, 11)[0], b[13]
    sektoren, mft = struct.unpack_from("<QQ", b, 0x28)
    spc = spc if spc <= 0x80 else 1 << (256 - spc)               # über 64 KiB je Cluster: als Zweierpotenz
    cluster = bps * spc
    if bps not in (512, 1024, 2048, 4096) or not cluster or cluster & (cluster - 1) or cluster > 2 << 20 or not sektoren:
        raise Unklar("Bootsektor")
    eintrag = b[0x40] * cluster if b[0x40] < 0x80 else 1 << (256 - b[0x40])       # Anzahl Cluster oder Zweierpotenz in Byte
    if eintrag not in (1024, 2048, 4096) or not 0 < mft < sektoren // spc:
        raise Unklar("Dateitabelle")
    return {"cluster": cluster, "anzahl": sektoren // spc, "mft": mft * cluster, "eintrag": eintrag}


def _laeufe(b, p: int = 0) -> list:
    """„Data runs“ ab Stelle p: [(erster Cluster oder -1 für ein Loch, Anzahl), …]"""
    out, lcn, ende = [], 0, len(b)
    while p < ende and b[p]:
        n, o = b[p] & 15, b[p] >> 4
        if not n or n > 8 or o > 8 or p + 1 + n + o > ende:
            raise Unklar("Läufe")
        anzahl = int.from_bytes(b[p + 1:p + 1 + n], "little")
        if not anzahl:
            raise Unklar("Läufe")
        if o:
            lcn += int.from_bytes(b[p + 1 + n:p + 1 + n + o], "little", signed=True)
            out.append((lcn, anzahl))
        else:
            out.append((-1, anzahl))
        p += 1 + n + o
    return out


def _entpacken(e: bytearray, schritt: int = 512) -> bytearray:
    """Schutz gegen halb Geschriebenes: Die letzten 2 Byte jedes 512-Byte-Teils stehen am Anfang des Eintrags (an ihrer Stelle eine Nummer)."""
    stelle, zahl = struct.unpack_from("<HH", e, 4)
    if zahl != len(e) // schritt + 1 or stelle + 2 * zahl > schritt - 2:
        raise Unklar("MFT-Eintrag")
    nr = e[stelle:stelle + 2]
    for i in range(1, zahl):
        if e[schritt * i - 2:schritt * i] != nr:
            raise Unklar("MFT-Eintrag nur halb geschrieben")
        e[schritt * i - 2:schritt * i] = e[stelle + 2 * i:stelle + 2 * i + 2]
    return e


def _attribute(e) -> list:
    """[(Art, Name-Länge, liegt außerhalb?, Bytes)] eines entpackten Eintrags"""
    out, p, ende = [], *struct.unpack_from("<H2xI", e, 0x14)
    if ende > len(e):
        raise Unklar("MFT-Eintrag")
    while p + 8 <= ende:
        art, laenge = struct.unpack_from("<II", e, p)
        if art == ENDE:
            return out
        if laenge < 16 or p + laenge > ende:
            raise Unklar("MFT-Eintrag")
        out.append((art, e[p + 9], e[p + 8], e[p:p + laenge]))
        p += laenge
    raise Unklar("MFT-Eintrag")


def _inhalt(a) -> bytes:
    """Inhalt eines Attributs, das im Eintrag selbst steht"""
    n, ab = struct.unpack_from("<IH", a, 0x10)
    if ab + n > len(a):
        raise Unklar("MFT-Eintrag")
    return bytes(a[ab:ab + n])


class Ntfs:
    def __init__(self, traeger, groesse: int):
        self.t = traeger
        k = bootsektor(self.lesen(0, 512))
        self.cluster, self.anzahl, self.je, self.anfang = k["cluster"], k["anzahl"], k["eintrag"], k["mft"]
        if self.anzahl * self.cluster > groesse:
            raise Unklar("Dateisystem ragt über den Bereich hinaus")
        self.mft = [(self.anfang // self.cluster, -(-16 * self.je // self.cluster))]        # die ersten 16 Einträge liegen immer beisammen …
        self.mft, self.mft_laenge = self.daten(0)                                              # … und nennen den Rest

    def lesen(self, ab: int, n: int) -> bytes:
        bs = self.t.bs
        a, e = ab // bs * bs, -(-(ab + n) // bs) * bs
        return self.t.read(a, e - a)[ab - a:ab - a + n]

    def strom(self, laeufe, laenge: int, block: int = BLOCK):
        """Inhalt der Läufe nacheinander in Teilen (Löcher gibt es in den Tabellen des Dateisystems nicht)."""
        for lcn, n in laeufe:
            if lcn < 0 or lcn + n > self.anzahl:
                raise Unklar("Läufe")
            p, rest = lcn * self.cluster, min(laenge, n * self.cluster)
            laenge -= rest
            while rest:
                m = min(rest, block)
                yield self.lesen(p, m)
                p, rest = p + m, rest - m
            if not laenge:
                return
        if laenge:
            raise Unklar("Läufe")

    def eintrag(self, nr: int) -> bytearray:
        ab, b = nr * self.je, b""
        for lcn, n in self.mft:                                  # Stelle in der MFT suchen (ein Eintrag kann über zwei Läufe gehen)
            m = n * self.cluster
            if ab < m:
                b += self.lesen(lcn * self.cluster + ab, min(self.je - len(b), m - ab))
                if len(b) == self.je:
                    break
                ab = 0
            else:
                ab -= m
        if len(b) != self.je or b[:4] != b"FILE" or not b[0x16] & 1:
            raise Unklar("MFT-Eintrag")
        return _entpacken(bytearray(b))

    def daten(self, nr: int) -> tuple:
        """(alle Läufe, gültige Länge) des Inhalts (Strom ohne Namen) eines Eintrags, auch wenn er auf mehrere Einträge verteilt ist."""
        att = _attribute(self.eintrag(nr))
        teile = [a for art, name, _aussen, a in att if art == DATEN and not name]
        orte = []
        for art, _name, aussen, a in att:
            if art == LISTE:                                     # wo die übrigen Teile stehen: Art, Länge, …, erster Cluster des Teils, Eintrag
                if aussen:
                    l = _laeufe(a, struct.unpack_from("<H", a, 0x20)[0])
                    n = struct.unpack_from("<Q", a, 0x30)[0]
                    if n > 1 << 20:
                        raise Unklar("MFT-Eintrag")
                    b = b"".join(self.strom(l, n))
                else:
                    b = _inhalt(a)
                p = 0
                while p + 26 <= len(b):
                    a2, laenge, name = struct.unpack_from("<IHB", b, p)
                    if laenge < 26:
                        raise Unklar("MFT-Eintrag")
                    if a2 == DATEN and not name:
                        erster, wo = struct.unpack_from("<QQ", b, p + 8)
                        if wo & 0xFFFFFFFFFFFF != nr:
                            orte.append((erster, wo & 0xFFFFFFFFFFFF))
                    p += laenge
        laeufe, stelle, gueltig = [], 0, None
        for a in teile:                                          # der erste Teil nennt auch die Länge
            stelle, gueltig = self._anhaengen(laeufe, a, stelle, gueltig)
        for erster, wo in sorted(orte):                          # bei der MFT selbst: jeder Teil steht in dem, was schon bekannt ist
            if nr == 0:
                self.mft = laeufe
            a = [a for art, name, _aussen, a in _attribute(self.eintrag(wo)) if art == DATEN and not name]
            if erster != stelle or len(a) != 1:
                raise Unklar("MFT-Eintrag")
            stelle, gueltig = self._anhaengen(laeufe, a[0], stelle, gueltig)
        if gueltig is None or gueltig[0] > gueltig[1] or gueltig[1] > stelle * self.cluster:
            raise Unklar("MFT-Eintrag")
        return laeufe, gueltig[0]

    def _anhaengen(self, laeufe: list, a, stelle: int, gueltig) -> tuple:
        """Läufe eines Teils anhängen → (nächste Stelle in Clustern, (gültige Länge, Länge))"""
        if not a[8] or struct.unpack_from("<H", a, 12)[0]:       # klein im Eintrag, gepackt oder mit Löchern: gibt es bei diesen Dateien nicht
            raise Unklar("MFT-Eintrag")
        erster, letzter, ab = struct.unpack_from("<QQH", a, 0x10)
        neu = _laeufe(a, ab)
        if erster != stelle or sum(n for _l, n in neu) != letzter + 1 - erster or any(l < 0 or l + n > self.anzahl for l, n in neu):
            raise Unklar("MFT-Eintrag")
        laeufe += neu
        if not stelle:
            gueltig = struct.unpack_from("<Q", a, 0x38) + struct.unpack_from("<Q", a, 0x30)       # gültige Länge, Länge
        return letzter + 1, gueltig

    # ------------------------------------------------------------------ Ist das Dateisystem in Ordnung?
    def fehlerhaft(self) -> bool:
        """Hat Windows das Laufwerk als „chkdsk nötig“ markiert ($Volume)?"""
        for art, _name, aussen, a in _attribute(self.eintrag(3)):
            if art == INFO and not aussen:
                return bool(struct.unpack_from("<H", _inhalt(a), 10)[0] & 1)
        raise Unklar("MFT-Eintrag")

    def protokoll_sauber(self) -> bool:
        """Ist das Protokoll abgeschlossen? Sonst stünde darin noch etwas, was in den Tabellen auf der Platte fehlt."""
        laeufe, laenge = self.daten(2)
        b = b"".join(self.strom(laeufe, min(laenge, 128 << 10)))
        if b.count(0xFF) == len(b):                              # frisch angelegt, nie benutzt
            return True
        bester = None
        for ab in (0, struct.unpack_from("<I", b, 16)[0] if b[:4] == b"RSTR" else 4096):      # zwei Anfangsseiten, die neuere gilt
            seite = struct.unpack_from("<I", b, ab + 16)[0] if b[ab:ab + 4] == b"RSTR" else 0
            if seite not in (4096, 8192, 16384, 32768, 65536) or ab + seite > len(b):
                continue
            try:
                s = _entpacken(bytearray(b[ab:ab + seite]))
            except Unklar:
                continue
            p = struct.unpack_from("<H", s, 24)[0]
            if p + 16 > seite:
                continue
            lsn, _n, _frei, benutzt, kennzeichen = struct.unpack_from("<QHHHH", s, p)
            if bester is None or lsn > bester[0]:
                bester = lsn, benutzt == 0xFFFF or bool(kennzeichen & 2)
        return bester is not None and bester[1]

    # ------------------------------------------------------------------ Belegung
    def laut_tabelle(self, daten: int, stueck: int) -> bytearray:
        laeufe, gueltig = self.daten(6)
        n = -(-self.anzahl // 8)
        if gueltig < n:
            raise Unklar("Belegungstabelle passt nicht zur Größe")
        return stuecke_aus_bits(self.strom(laeufe, n), self.cluster, self.anzahl, daten, stueck)

    def laut_dateien(self, daten: int, stueck: int, melden=None) -> bytearray:
        """Jeden MFT-Eintrag lesen: Wo liegt etwas? (Auch Verzeichnisse, Nebenströme, Teile großer Dateien – alles, was Läufe hat.)"""
        karte, je, cluster, anzahl = bytearray(-(-daten // stueck)), self.je, self.cluster, self.anzahl
        rest, gelesen = b"", 0
        for b in self.strom(self.mft, self.mft_laenge // je * je):
            b = rest + b
            for p in range(0, len(b) // je * je, je):
                art = b[p:p + 4]
                if art == b"FILE":
                    if not b[p + 0x16] & 1:                      # gelöscht
                        continue
                    for _art, _name, aussen, a in _attribute(_entpacken(bytearray(b[p:p + je]))):
                        if aussen:
                            for lcn, n in _laeufe(a, a[0x20] | a[0x21] << 8):
                                if lcn < 0:
                                    continue
                                if lcn + n > anzahl:
                                    raise Unklar("Läufe")
                                von, bis = lcn * cluster // stueck, ((lcn + n) * cluster - 1) // stueck
                                if von == bis:
                                    karte[von] = 1
                                else:
                                    karte[von:bis + 1] = b"\x01" * (bis + 1 - von)
                elif art != b"\0\0\0\0":                         # „BAAD“ oder Unsinn
                    raise Unklar("MFT-Eintrag")
            rest = b[len(b) // je * je:]
            gelesen += len(b)
            if melden:
                melden(min(1.0, gelesen / max(1, self.mft_laenge)))
        return karte


def stuecke_aus_bits(teile, cluster: int, anzahl: int, daten: int, stueck: int) -> bytearray:
    """Bits je Cluster (als Folge von Bytes-Teilen) → 1 Byte je Stück (1 = belegt). daten: Länge des Bereichs in Byte. Alles, wofür es
       keine Bits gibt (Ersatz-Bootsektor, Rest hinter dem Dateisystem), gilt als belegt; Anfang und Ende immer."""
    je = stueck // cluster // 8                                  # Byte der Tabelle je Stück (Cluster gibt es bis 2 MiB)
    n, voll = -(-daten // stueck), min(anzahl * cluster, daten) // stueck
    karte, rest, leer = bytearray(), b"", bytes(je)
    for t in teile:
        t = rest + t
        ganz = len(t) // je * je
        karte += bytes(t[i:i + je] != leer for i in range(0, ganz, je))
        rest = t[ganz:]
        if len(karte) >= voll:
            break
    if len(karte) < voll:
        raise Unklar("Belegungstabelle zu kurz")
    karte = karte[:voll] + b"\x01" * (n - voll)
    karte[0] = karte[-1] = 1
    return karte


def belegung(traeger, daten: int, stueck: int, melden=None) -> tuple:
    """(1 Byte je Stück ab Anfang des Trägers: 1 = belegt, 0 = leer; so viele Stücke kannte nur die Dateitabelle). daten: Länge des
       Bereichs, in dem das Dateisystem liegt. melden(Anteil 0 … 1) beim Lesen der Dateitabelle. Unklar, wenn etwas nicht passt.
       Das Laufwerk muss gesperrt und abgemeldet sein, sonst fehlt, was Windows noch nicht geschrieben hat."""
    try:
        n = Ntfs(traeger, daten)
        if n.fehlerhaft():
            raise Unklar("Windows hält das Dateisystem für fehlerhaft – bitte einmal chkdsk /F laufen lassen")
        if not n.protokoll_sauber():
            raise Unklar("Protokoll des Dateisystems nicht abgeschlossen")
        tabelle, dateien = n.laut_tabelle(daten, stueck), n.laut_dateien(daten, stueck, melden)
    except (OSError, struct.error, IndexError) as ex:
        raise Unklar(str(ex) or "nicht lesbar") from None
    fehlten = sum(d > t for d, t in zip(dateien, tabelle))
    return bytearray(a | b for a, b in zip(tabelle, dateien)), fehlten
