"""(3.9.7) Ein ganzer USB-Stick oder eine USB-Festplatte ohne Einbinden: die Laufwerke darauf finden, die Tropfen am PC verschlüsselt hat, und sie in Tropfen
selbst öffnen (datei.py, gui/inhaltdlg.py). Das ist für die Geräte, auf denen Programme keine eigenen Laufwerke einbinden dürfen:

   Android   über den USB-Anschluss, Sektor für Sektor (UsbPlatte.java, tropfen_android/usbplatte.py). Android fragt vorher nach der Erlaubnis.
   Mac       über das Gerät /dev/rdiskN (mac.py). macOS gibt es nach dem Passwort heraus.

Windows und Linux binden solche Laufwerke richtig ein (dienst.py)."""
import os, struct, sys, uuid

from tropfen.laufwerk import kopf as K, traeger as T
from tropfen.laufwerk.volume import Laufwerk


class Abschnitt(T.Traeger):
    """Ein Teil eines anderen Trägers: eine Partition"""

    def __init__(self, t, ab: int, groesse: int, name: str = ""):
        self.t, self.ab, self.bs, self.size, self.name, self.nur_lesen = t, ab, t.bs, groesse - groesse % t.bs, name or t.name, t.nur_lesen
        if ab % t.bs or ab < 0 or ab + self.size > t.size: raise T.TraegerFehler("Die Partition ragt über den Datenträger hinaus")

    @property
    def fd(self): return getattr(self.t, "fd", None)                       # für traeger.allein

    def _read(self, off, n): return self.t.read(self.ab + off, n)
    def _write(self, off, data): self.t.write(self.ab + off, data)
    def flush(self): self.t.flush()
    def close(self): self.t.close()


# ---------------------------------------------------------------- Aufteilung des Datenträgers
def _gpt(t, sektor: int) -> list:
    """Partitionen aus dem GPT-Kopf in diesem Sektor; None: Dort steht kein gültiger"""
    try: h = t.read(sektor * t.bs, t.bs)
    except OSError: return None
    if h[:8] != b"EFI PART": return None
    lang, summe = struct.unpack_from("<II", h, 12); tabelle, anzahl, je, tsumme = struct.unpack_from("<QIII", h, 72)
    if not 92 <= lang <= t.bs or K._crc(h[:16] + bytes(4) + h[20:lang]) != summe or not 0 < anzahl <= 1024 or je % 128 or not 128 <= je <= 4096: return None
    n = anzahl * je
    try: e = t.read(tabelle * t.bs, -(-n // t.bs) * t.bs)[:n]
    except OSError: return None
    if K._crc(e) != tsumme: return None
    aus = []
    for i in range(0, n, je):
        if any(e[i:i + 16]): von, bis = struct.unpack_from("<QQ", e, i + 32); aus.append((str(uuid.UUID(bytes_le=e[i:i + 16])), von * t.bs, (bis - von + 1) * t.bs))
    return aus


def _mbr(t, sektor: int = 0) -> list:
    """Einträge einer klassischen Tabelle: [(Typ, erster Sektor, Sektoren)], None: keine da"""
    b = t.read(sektor * t.bs, max(512, t.bs))
    if b[510:512] != b"\x55\xaa": return None
    e = [(b[i + 4], *struct.unpack_from("<II", b, i + 8)) for i in range(446, 510, 16) if b[i + 4]]
    # ein Dateisystem ohne Tabelle endet auch mit 55 AA; dort stehen an dieser Stelle Programmcode oder Nullen
    return e if all(b[i] in (0, 0x80) for i in range(446, 510, 16)) and all(0 < ab and n and (ab + n) * t.bs <= t.size + (1 << 32) for _a, ab, n in e) else None


def partitionen(t) -> list:
    """[(Typ, ab, Größe)] – Typ: GUID (GPT) oder Zahl (MBR). Ohne Tabelle: der ganze Datenträger, Typ „“"""
    m = _mbr(t)
    if m is None: return [("", 0, t.size)]
    if any(a == 0xEE for a, _ab, _n in m):
        g = _gpt(t, 1)
        if g is None: g = _gpt(t, t.size // t.bs - 1)                      # die zweite Fassung am Ende
        return g or []
    aus = []
    for art, ab, n in m:
        if art not in (5, 0x0F, 0x85): aus.append((art, ab * t.bs, n * t.bs)); continue
        kette, weiter = set(), ab                                          # erweiterte Partition: eine Kette aus kleinen Tabellen
        while weiter not in kette and len(kette) < 64:
            kette.add(weiter); teil = _mbr(t, weiter) or []; naechste = 0
            for a, x, y in teil:
                if a in (5, 0x0F, 0x85): naechste = ab + x
                else: aus.append((a, (weiter + x) * t.bs, y * t.bs))
            if not naechste: break
            weiter = naechste
    return aus


def laufwerke(t) -> list:
    """Die mit Tropfen verschlüsselten Partitionen dieses Datenträgers, jede als eigener Träger. Zuerst die, die auch so gekennzeichnet sind"""
    aus = []
    for _typ, ab, groesse in sorted(partitionen(t), key=lambda p: p[0] not in (K.GPT_TROPFEN, K.MBR_TROPFEN)):
        try:
            a = Abschnitt(t, ab, groesse, t.name)
            if Laufwerk.erkennen(a) is not None or Laufwerk.zu_neu(a): aus.append(a)
        except (K.KopfFehler, OSError, ValueError): pass                   # zu klein oder unlesbar: kein Tropfen-Laufwerk
    return aus


# ---------------------------------------------------------------- welche Datenträger es gerade gibt
def _handy():
    if "ANDROID_ROOT" not in os.environ: return None
    from tkweb.core import RT
    return RT.platform if hasattr(RT.platform, "usb_sticks") else None


def geht() -> bool:
    """Öffnet Tropfen hier ganze USB-Sticks selbst?"""
    return sys.platform == "darwin" or _handy() is not None


def sticks() -> list:
    """[(Kennung, Aufschrift)] der angeschlossenen USB-Sticks und -Festplatten"""
    h = _handy()
    if h is not None: return h.usb_sticks()
    from tropfen.laufwerk import mac
    return mac.sticks()


def oeffnen(kennung: str) -> T.Traeger:
    """Den ganzen Datenträger öffnen. Das System fragt dabei nach – darum im Hintergrund aufrufen. PermissionError: nicht erlaubt"""
    h = _handy()
    if h is not None: return h.usb_oeffnen(kennung)
    from tropfen.laufwerk import mac
    return mac.oeffnen(kennung)
