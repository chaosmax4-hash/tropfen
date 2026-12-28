"""(3.9.7) Schnelle Sektor-Verschlüsselung für Laufwerke: S1 → S2 → S3 aus lwkern.c, je nach Rechner 5- bis 40-mal so schnell wie Python.

Das Verfahren ist genau dasselbe (xts.Kaskade); die Bibliothek (lwkern.dll/lwkern.so.1 neben dieser Datei) baut
tools/kern_bauen.py. Fehlt sie, passt sie nicht zum Rechner oder weicht sie bei der Probe von Python ab, rechnet Python – alles
geht dann genauso, nur langsamer. Große Anfragen laufen auf mehreren Prozessorkernen (die C-Aufrufe geben den GIL frei).
Dieselbe Bibliothek rechnet auch die Zusatz-Schichten für Nachrichten und Dateien (zusatz.h; in Python core/zusatz.py)."""
import ctypes, os, sys, threading
from concurrent.futures import ThreadPoolExecutor

from tropfen.speicherschutz import Fest

ABI, AES, AVX2 = 3, 1, 2
NAME = "lwkern.dll" if sys.platform.startswith("win") else "lwkern.so.1"        # nicht „.so“: das hielte Python für ein Modul
STUECK = 128 << 10                        # kleinster Teil, den ein eigener Faden bekommt
FAEDEN = max(1, min(8, (os.cpu_count() or 1) - 1))        # einer bleibt für alles andere frei
_sperre, _zustand = threading.Lock(), {}
GRUND = ""                                # warum Python rechnet (für das Protokoll)
FADEN = threading.local()                 # FADEN.allein = True: Dieser Faden rechnet alles selbst, ohne Helfer (schonendes Umwandeln)


def pfad() -> str:
    """Immer die Datei neben diesem Modul. Eine andere (Umgebungsvariable, für Prüfungen) nimmt nur der Quelltext: Das fertige Programm läuft
       hier mit Administratorrechten und darf sich keine fremde Bibliothek unterschieben lassen."""
    eigene = os.path.join(os.path.dirname(os.path.abspath(__file__)), NAME)
    return eigene if getattr(sys, "frozen", False) else os.environ.get("TROPFEN_LWKERN") or eigene


def _laden():
    """Bibliothek laden und gegen Python prüfen. None = es rechnet Python."""
    global GRUND
    p = pfad()
    if p == "aus" or not os.path.isfile(p):
        GRUND = "nicht dabei"
        return None
    try:
        d = ctypes.CDLL(p)                                   # voller Pfad: nichts anderes kann sich unterschieben
        d.lwk_sektoren.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint32,
                                   ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
        d.lwk_ziehen.argtypes = [ctypes.c_char_p, ctypes.c_uint32, ctypes.c_char_p]
        if d.lwk_abi() != ABI:
            GRUND = "andere Fassung"
            return None
        d.lwk_zusatz.argtypes, d.lwk_zusatz.restype = [ctypes.c_char_p, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint64], None
        d.lwk_zusatz2.argtypes, d.lwk_zusatz2.restype = d.lwk_zusatz.argtypes, None
        d.lwk_zusatz_tabellen()
        d.lwk_zxts.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_int]
        d.kann = d.lwk_kann()
        if not d.kann & AES:
            GRUND = "Prozessor ohne AES-Befehle"
            return None
        _probe(d)
        return d
    except Exception as ex:                                  # falsche Bitzahl, gesperrt, Probe misslungen …
        GRUND = str(ex) or type(ex).__name__
        return None


def _probe(d):
    """Bei jedem Start: neue Zufallsschlüssel und -daten, beide Sektorgrößen, beide Richtungen, auch hinter 2^32 – gleich wie Python?"""
    from tropfen.laufwerk import zusatzxts as ZX
    from tropfen.laufwerk.xts import Kaskade
    for bs, n in ((512, 9), (4096, 5)):
        schluessel, daten, erster = os.urandom(192), os.urandom(n * bs), int.from_bytes(os.urandom(5), "big")
        py = Kaskade(schluessel, bs, schnell=False)
        c = Kern(d, py.s1, schluessel[64:], bs); zmat = os.urandom(ZX.LAENGE)
        geheim = py.encrypt(daten, erster)
        if c.rechnen(daten, erster, False) != geheim or c.rechnen(geheim, erster, True) != daten or py.decrypt(geheim, erster) != daten:
            raise ValueError("rechnet anders als Python")
        mit = Kern(d, py.s1, schluessel[64:], bs, zmat); geheim2 = ZX.rechnen(zmat, erster, bs, geheim, False)
        if mit.rechnen(daten, erster, False) != geheim2 or mit.rechnen(geheim2, erster, True) != daten:
            raise ValueError("Zusatz-Schichten für Laufwerke rechnen anders als Python")
    from tropfen.core import zusatz as Z
    mat, daten, ab = os.urandom(Z.LAENGE), os.urandom(77), int.from_bytes(os.urandom(8), "big")
    if zusatz(d, mat, ab, daten) != Z.mit_python(mat, ab, daten):
        raise ValueError("Zusatz-Schichten rechnen anders als Python")
    from tropfen.core import zusatz2 as Z2
    mat = os.urandom(Z2.LAENGE)
    if zusatz(d, mat, ab, daten, zweiter=True) != Z2.mit_python(mat, ab, daten):
        raise ValueError("Zusatz-Schichten (zweiter Satz) rechnen anders als Python")


def bibliothek():
    with _sperre:
        if "d" not in _zustand:
            _zustand["d"] = _laden()
        return _zustand["d"]


def _pool() -> ThreadPoolExecutor:
    with _sperre:
        if "pool" not in _zustand:
            _zustand["pool"] = ThreadPoolExecutor(FAEDEN, thread_name_prefix="tropfen-kern")
        return _zustand["pool"]


class Kern:
    """S1 (Tabellen aus core.s1daten.S1Daten), dahinter XTS-Schichten (je 64 Byte Schlüssel) und vielleicht die Zusatz-Schichten (zusatzxts.py)
       für Sektoren der Größe bs."""

    def __init__(self, d, s1, xts: bytes, bs: int, mehr: bytes = b""):
        self.d, self.bs, self.n = d, bs, len(xts) // 64
        tab = s1.T + s1.T_inv + s1.k_trans + s1.k_mask
        if len(tab) != 576 or len(xts) % 64 or self.n > 2 or bs % 128 or not 512 <= bs <= 4096:
            raise ValueError("Sektorgröße passt nicht")
        if len(mehr) not in (0, 256): raise ValueError("Zusatz-Schichten: Schlüssel hat die falsche Länge")
        self.tab, self.xts, self.mehr = Fest(tab), Fest(xts), Fest(mehr) if mehr else None      # nie ausgelagert, am Ende überschrieben (speicherschutz.py)

    def rechnen(self, daten, erster: int, ent: bool) -> bytes:
        bs, daten = self.bs, daten if isinstance(daten, bytes) else bytes(daten)
        n = len(daten) // bs
        if len(daten) % bs:
            raise ValueError("XTS: Länge ist kein Vielfaches der Sektorgröße")
        if erster < 0 or erster + n > 1 << 64:
            raise ValueError("XTS: Sektornummer außerhalb des Bereichs")
        if not n:
            return b""
        aus = bytearray(len(daten))
        von = ctypes.cast(ctypes.c_char_p(daten), ctypes.c_void_p).value
        nach = ctypes.addressof((ctypes.c_char * len(aus)).from_buffer(aus))

        def teil(a: int, k: int):
            q, r = von + a * bs, 0
            if self.mehr is not None and ent:                # rückwärts: zuerst die Zusatz-Schichten ab, im Ausgabe-Puffer
                q = nach + a * bs; ctypes.memmove(q, von + a * bs, k * bs); r = self.d.lwk_zxts(self.mehr.adresse, erster + a, k, bs, q, 1)
            r = r or self.d.lwk_sektoren(self.tab.adresse, self.xts.adresse, self.n, erster + a, k, bs, q, nach + a * bs, int(ent), self.d.kann)
            if self.mehr is not None and not ent: r = r or self.d.lwk_zxts(self.mehr.adresse, erster + a, k, bs, nach + a * bs, 0)
            if r:
                raise RuntimeError(f"Sektor-Verschlüsselung: Fehler {r}")

        je = n if getattr(FADEN, "allein", False) else max(STUECK // bs, -(-n // FAEDEN))
        je += -je % 4                                        # der Kern rechnet immer vier Sektoren zusammen
        if n <= je:
            teil(0, n)
        else:
            weitere = [_pool().submit(teil, a, min(je, n - a)) for a in range(je, n, je)]
            try:
                teil(0, je)
            finally:
                fehler = [x.exception() for x in weitere]    # immer auf alle warten: sie schreiben in „aus“
            for x in fehler:
                if x:
                    raise x
        return bytes(aus)


def fuer(s1, xts: bytes, bs: int, mehr: bytes = b""):
    """Kern für dieses Laufwerk oder None (dann rechnet Python). mehr: Schlüssel der Zusatz-Schichten (Format 6)."""
    d = bibliothek()
    return Kern(d, s1, xts, bs, mehr) if d is not None and bs % 128 == 0 and 512 <= bs <= 4096 else None


def zusatz(d, mat: bytes, zaehler: int, daten: bytes, zweiter: bool = False) -> bytes:
    """Zusatz-Schichten (core/zusatz.py: auflegen; zweiter: core/zusatz2.py), große Mengen auf mehreren Kernen."""
    tu = d.lwk_zusatz2 if zweiter else d.lwk_zusatz
    n, aus = len(daten), bytearray(daten)
    puffer = (ctypes.c_char * n).from_buffer(aus)
    ort = ctypes.addressof(puffer)
    je = max(STUECK, -(-n // FAEDEN) + 31 & ~31)             # jeder Teil fängt bei einem Vielfachen von 32 Byte an
    if n <= je:
        tu(mat, zaehler, ort, 0, n)
    else:
        for x in [_pool().submit(tu, mat, zaehler, ort, a, min(a + je, n)) for a in range(0, n, je)]: x.result()
    return bytes(aus)
