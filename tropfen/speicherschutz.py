"""Schlüssel im Arbeitsspeicher (3.9.7).

   start(): Stürzt Tropfen ab, schreibt das System kein Speicherabbild (darin stünden Schlüssel und Klartext). Das Fenster „Laufwerke“ sperrt unter
   Linux außerdem andere Programme desselben Kontos aus seinem Speicher aus. Das Hauptfenster tut das nicht: Tonserver (PipeWire) schauen beim
   Verbinden nach, wem ein Programm gehört, und könnten dann den Ton verweigern.
   Fest: Speicher für Laufwerk-Schlüssel, der nie in die Auslagerungsdatei kommt und beim Freigeben überschrieben wird.

   Was das nicht kann: Python legt Texte und Zwischenergebnisse in eigenem Speicher ab, der sich nicht festhalten oder sicher überschreiben lässt –
   auch der Klartext, den man gerade liest, steht dort. Gegen ein Schadprogramm mit Administratorrechten hilft nichts davon; beim Ruhezustand
   schreibt Windows den ganzen Speicher auf die Festplatte (dagegen hilft BitLocker oder Ausschalten)."""
import ctypes, mmap, sys

WIN = sys.platform.startswith("win")
_GESTARTET = []


def start(streng: bool = False) -> list:
    """Beim Programmstart einmal aufrufen. streng: Fenster „Laufwerke“. Rückgabe: was geklappt hat (für Prüfungen). Wirft nie."""
    if _GESTARTET or getattr(sys, "gettrace", lambda: None)(): return list(_GESTARTET)      # unter einem Fehlersucher nicht stören
    try: _windows() if WIN else _posix(streng)
    except Exception: pass                                                                  # nur zusätzlicher Schutz – nie den Start verhindern
    return list(_GESTARTET)


def _windows():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.SetErrorMode.argtypes, k.SetErrorMode.restype = [ctypes.c_uint32], ctypes.c_uint32
    alt = k.SetErrorMode(0x8003); k.SetErrorMode(alt | 0x8003)                      # keine Absturz- und Laufwerksmeldungen von Windows, damit auch kein Bericht
    _GESTARTET.append("fehlermodus")
    k.WerSetFlags.argtypes, k.WerSetFlags.restype = [ctypes.c_uint32], ctypes.c_long
    if k.WerSetFlags(1 | 64 | 128 | 256) == 0: _GESTARTET.append("wer")             # Windows-Fehlerberichte: nie mit Speicherinhalt, keine Momentaufnahme


def _posix(streng: bool):
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0)); _GESTARTET.append("core")     # kein Speicherabbild
    if streng and sys.platform.startswith("linux"):
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes, libc.prctl.restype = [ctypes.c_int] + [ctypes.c_ulong] * 4, ctypes.c_int
        if libc.prctl(4, 0, 0, 0, 0) == 0: _GESTARTET.append("prctl")               # PR_SET_DUMPABLE: auch systemd-coredump und ptrace bleiben draußen


class Fest:
    """Unveränderlicher Speicherbereich mit einer Kopie von daten: eigene Seiten, nie ausgelagert (wo das System es erlaubt), nicht im Abbild, am Ende
       mit Nullen überschrieben. adresse für C-Aufrufe; bytes(…) gibt eine gewöhnliche Kopie."""

    def __init__(self, daten: bytes):
        self.n, self.gesperrt = len(daten), False
        self.karte = mmap.mmap(-1, max(1, self.n))
        self._sicht = (ctypes.c_char * max(1, self.n)).from_buffer(self.karte)
        self.adresse = ctypes.addressof(self._sicht)
        try: self.gesperrt = self._sperren()
        except Exception: pass                                                      # Grenze des Kontos erreicht: geht auch so
        ctypes.memmove(self.adresse, bytes(daten), self.n)

    def _sperren(self) -> bool:
        if WIN:
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.VirtualLock.argtypes, k.VirtualLock.restype = [ctypes.c_void_p, ctypes.c_size_t], ctypes.c_int
            return bool(k.VirtualLock(self.adresse, max(1, self.n)))
        libc = ctypes.CDLL(None, use_errno=True)
        libc.mlock.argtypes, libc.mlock.restype = [ctypes.c_void_p, ctypes.c_size_t], ctypes.c_int
        if hasattr(mmap, "MADV_DONTDUMP"): self.karte.madvise(mmap.MADV_DONTDUMP)
        return libc.mlock(self.adresse, max(1, self.n)) == 0

    def __bytes__(self) -> bytes: return ctypes.string_at(self.adresse, self.n) if self.adresse else b""
    def __len__(self) -> int: return self.n

    def weg(self):
        """Mit Nullen überschreiben und freigeben (macht auch das Aufräumen von Python)."""
        if not self.adresse: return
        ctypes.memset(self.adresse, 0, max(1, self.n)); self.adresse = 0
        self._sicht = None
        try: self.karte.close()
        except BufferError: pass

    def __del__(self):
        try: self.weg()
        except Exception: pass
