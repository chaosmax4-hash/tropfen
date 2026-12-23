"""(3.9.7) Welche Teile eines NTFS-Laufwerks sind belegt? Gelesen wird die Belegungstabelle ($Bitmap) direkt vom Datenträger.

Wofür: Beim Umwandeln müssen leere Stücke (16 MiB) nicht gerettet werden (volume.py, Belegungskarte). Ein Fehler hier würde Daten
kosten – darum gilt: Passt irgendetwas nicht genau, kommt Unklar, und Tropfen wandelt einfach alles um. Unter Windows wird
zusätzlich Windows selbst gefragt (windows.belegung); leer ist nur, was beide leer nennen.

Aufbau, so weit er hier gebraucht wird: Der Bootsektor nennt Cluster-Größe, Anzahl der Sektoren und den Anfang der Dateitabelle
(MFT). Eintrag 6 der MFT ist immer $Bitmap: ein Bit je Cluster, 1 = belegt, das niedrigste Bit zuerst."""
import struct


class Unklar(ValueError):
    pass


def _groesse(b: int, cluster: int) -> int:
    """Größe eines MFT-Eintrags: positiv = Anzahl Cluster, negativ = Zweierpotenz in Byte."""
    return b * cluster if b < 0x80 else 1 << (256 - b)


def bootsektor(b: bytes) -> dict:
    """Cluster-Größe (Byte), Anzahl Cluster, MFT-Anfang (Byte), Größe eines MFT-Eintrags – oder Unklar."""
    if len(b) < 512 or b[3:11] != b"NTFS    " or b[510:512] != b"\x55\xaa":
        raise Unklar("kein NTFS")
    bps, spc, sektoren, mft = struct.unpack_from("<H", b, 11)[0], b[13], *struct.unpack_from("<QQ", b, 0x28)
    spc = spc if spc <= 0x80 else 1 << (256 - spc)               # über 64 KiB je Cluster: Zweierpotenz wie beim MFT-Eintrag
    cluster = bps * spc
    if bps not in (512, 1024, 2048, 4096) or not cluster or cluster & (cluster - 1) or cluster > 2 << 20 or not sektoren:
        raise Unklar("Bootsektor")
    d = {"cluster": cluster, "anzahl": sektoren // spc, "mft": mft * cluster, "eintrag": _groesse(b[0x40], cluster)}
    if d["eintrag"] not in (1024, 2048, 4096) or not 0 < mft < d["anzahl"]:
        raise Unklar("Dateitabelle")
    return d


def _laeufe(b: bytes):
    """„Data runs“: [(erster Cluster, Anzahl), …]"""
    out, p, lcn = [], 0, 0
    while p < len(b) and b[p]:
        n, o = b[p] & 15, b[p] >> 4
        if not n or n > 8 or not o or o > 8 or p + 1 + n + o > len(b):   # o = 0 wäre ein Loch: gibt es in $Bitmap nicht
            raise Unklar("Läufe")
        anzahl = int.from_bytes(b[p + 1:p + 1 + n], "little")
        lcn += int.from_bytes(b[p + 1 + n:p + 1 + n + o], "little", signed=True)
        out.append((lcn, anzahl))
        p += 1 + n + o
    return out


def _bitmap_laeufe(e: bytes, cluster: int) -> tuple:
    """MFT-Eintrag 6 → (Läufe, gültige Länge in Byte)"""
    if e[:4] != b"FILE":
        raise Unklar("MFT-Eintrag")
    e, (stelle, zahl) = bytearray(e), struct.unpack_from("<HH", e, 4)
    if zahl != len(e) // 512 + 1 or stelle + 2 * zahl > len(e):
        raise Unklar("MFT-Eintrag")
    nr = e[stelle:stelle + 2]                                    # die letzten 2 Byte jedes 512-Byte-Teils stehen woanders
    for i in range(1, zahl):
        if e[512 * i - 2:512 * i] != nr:
            raise Unklar("MFT-Eintrag nur halb geschrieben")
        e[512 * i - 2:512 * i] = e[stelle + 2 * i:stelle + 2 * i + 2]
    p, kennzeichen, belegt, name, daten = *struct.unpack_from("<HHI", e, 0x14), "", None
    if not kennzeichen & 1:
        raise Unklar("MFT-Eintrag unbenutzt")
    while p + 16 <= min(belegt, len(e)):
        art, laenge = struct.unpack_from("<II", e, p)
        if art == 0xFFFFFFFF:
            break
        if laenge < 16 or p + laenge > len(e):
            raise Unklar("MFT-Eintrag")
        a = bytes(e[p:p + laenge])
        if art == 0x20:                                          # Liste: Teile stehen in anderen Einträgen
            raise Unklar("Belegungstabelle in vielen Teilen")
        if art == 0x30 and not a[8]:
            w = a[struct.unpack_from("<H", a, 0x14)[0]:]
            name = w[0x42:0x42 + 2 * w[0x40]].decode("utf-16-le", "replace")
        if art == 0x80 and not a[9]:                             # der Inhalt (Strom ohne Namen)
            if daten is not None or not a[8]:
                raise Unklar("Belegungstabelle")
            erster, letzter, ab, _einheit = struct.unpack_from("<QQHH", a, 0x10)
            _platz, groesse, gueltig = struct.unpack_from("<QQQ", a, 0x28)
            laeufe = _laeufe(a[ab:])
            if erster or sum(n for _l, n in laeufe) != letzter + 1 or gueltig > groesse or groesse > (letzter + 1) * cluster \
                    or struct.unpack_from("<H", a, 12)[0]:       # gepackt/verschlüsselt/mit Löchern: nie
                raise Unklar("Belegungstabelle")
            daten = laeufe, gueltig
        p += laenge
    if name != "$Bitmap" or daten is None:
        raise Unklar("Belegungstabelle nicht gefunden")
    return daten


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


def belegung(traeger, daten: int, stueck: int) -> bytearray:
    """1 Byte je Stück (Größe stueck, ab Anfang des Trägers) in den ersten daten Byte: 1 = belegt, 0 = leer. Unklar, wenn etwas nicht
       passt. Das Dateisystem muss dabei abgemeldet oder gesperrt sein, sonst fehlt, was Windows noch nicht geschrieben hat."""
    bs = traeger.bs

    def lesen(ab: int, n: int) -> bytes:
        a, e = ab // bs * bs, -(-(ab + n) // bs) * bs
        return traeger.read(a, e - a)[ab - a:ab - a + n]

    try:
        k = bootsektor(lesen(0, 512))
        cluster, anzahl = k["cluster"], k["anzahl"]
        if anzahl * cluster > daten:
            raise Unklar("Dateisystem ragt über den Bereich hinaus")
        laeufe, gueltig = _bitmap_laeufe(lesen(k["mft"] + 6 * k["eintrag"], k["eintrag"]), cluster)
        if gueltig * 8 < anzahl or any(l < 0 or l + n > anzahl for l, n in laeufe):
            raise Unklar("Belegungstabelle passt nicht zur Größe")

        def teile():
            offen = -(-anzahl // 8)
            for lcn, n in laeufe:
                p, laenge = lcn * cluster, min(offen, n * cluster)
                while laenge:
                    m = min(laenge, 4 << 20)
                    yield lesen(p, m)
                    p, laenge, offen = p + m, laenge - m, offen - m

        karte = stuecke_aus_bits(teile(), cluster, anzahl, daten, stueck)
    except (OSError, struct.error, IndexError) as ex:
        raise Unklar(str(ex) or "nicht lesbar") from None
    # Probe: Wo die Tabelle selbst und die Dateitabelle liegen, muss „belegt“ stehen
    for p in [k["mft"]] + [l * cluster for l, _n in laeufe] + [(l + n) * cluster - 1 for l, n in laeufe]:
        if not karte[p // stueck]:
            raise Unklar("Belegungstabelle widerspricht sich")
    return karte
