"""Daten-Schicht: Originale nach dem Verschlüsseln löschen (3.9.7) – überschreiben, umbenennen, entfernen.

   Ehrlich dazu: Auf einer Festplatte mit Scheiben ist der alte Inhalt nach dem Überschreiben weg. SSDs, USB-Sticks und Speicherkarten schreiben
   neue Daten an eine andere Stelle – dort können Reste bleiben, ebenso in Sicherungen, Schattenkopien und Cloud-Ordnern. Das sagt Tropfen auch,
   und zwar vorher. Gelöscht wird erst, wenn die verschlüsselte Datei Byte für Byte mit dem Original verglichen ist (app/stapel.py)."""
import os, stat, sys

from tropfen.resources import geduldig

STUECK = 1 << 20
FEST = {}                                      # Datenträger → dreht sich dort etwas? (True Festplatte, False SSD/USB, None unbekannt)


def dreht(pfad: str):
    """True = Festplatte mit Scheiben, False = SSD, USB-Stick, Speicherkarte, None = nicht festzustellen."""
    try: nr = os.stat(pfad).st_dev
    except OSError: return None
    if nr not in FEST: FEST[nr] = _win(pfad) if sys.platform.startswith("win") else _linux(nr) if sys.platform.startswith("linux") else None
    return FEST[nr]


def _linux(nr: int):
    ort = os.path.realpath(f"/sys/dev/block/{os.major(nr)}:{os.minor(nr)}")
    for o in (ort, os.path.dirname(ort)):                  # Partition: die Angabe steht bei der ganzen Platte
        try:
            with open(os.path.join(o, "queue", "rotational")) as f: return f.read().strip() == "1"
        except OSError: pass
    return None


def _win(pfad: str):
    """Windows fragt den Datenträger, ob ein Sprung Zeit kostet (IOCTL_STORAGE_QUERY_PROPERTY, StorageDeviceSeekPenaltyProperty)."""
    import ctypes
    from ctypes import wintypes as W
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.argtypes, k.CreateFileW.restype = [W.LPCWSTR, W.DWORD, W.DWORD, ctypes.c_void_p, W.DWORD, W.DWORD, W.HANDLE], W.HANDLE
    k.DeviceIoControl.argtypes = [W.HANDLE, W.DWORD, ctypes.c_void_p, W.DWORD, ctypes.c_void_p, W.DWORD, ctypes.POINTER(W.DWORD), ctypes.c_void_p]
    k.CloseHandle.argtypes = [W.HANDLE]
    lw = os.path.splitdrive(os.path.abspath(pfad))[0]
    if len(lw) != 2: return None                           # Netzwerk
    h = k.CreateFileW("\\\\.\\" + lw, 0, 3, None, 3, 0, None)
    if h in (None, W.HANDLE(-1).value): return None
    try:
        frage, aus, n = (W.DWORD * 3)(7, 0, 0), ctypes.create_string_buffer(12), W.DWORD()
        if not k.DeviceIoControl(h, 0x2D1400, frage, 12, aus, 12, ctypes.byref(n), None) or n.value < 9: return None
        return aus.raw[8] != 0
    finally: k.CloseHandle(h)


def weg(pfad: str) -> bool:
    """Eine Datei überschreiben und löschen. Rückgabe: True = überschrieben (False: nur gelöscht, weil sie noch unter einem zweiten Namen
       existiert – Überschreiben träfe auch den). Verknüpfungen werden nicht angefasst (ValueError)."""
    st = os.lstat(pfad)
    if not stat.S_ISREG(st.st_mode): raise ValueError(f"{os.path.basename(pfad)}: keine normale Datei – nicht gelöscht.")
    if not st.st_mode & stat.S_IWUSR: os.chmod(pfad, st.st_mode | stat.S_IWUSR)
    allein = st.st_nlink <= 1
    if allein and st.st_size:
        with open(pfad, "r+b", buffering=0) as f:
            rest = st.st_size
            while rest:
                rest -= f.write(os.urandom(min(rest, STUECK)))
            os.fsync(f.fileno())
    neu = os.path.join(os.path.dirname(os.path.abspath(pfad)), os.urandom(8).hex() + ".tmp")      # auch der Name soll nicht im Verzeichnis bleiben
    try: geduldig(os.rename, pfad, neu)
    except OSError: neu = pfad
    try: geduldig(os.remove, neu)
    except OSError:
        if neu != pfad:
            try: os.rename(neu, pfad)
            except OSError: pass
        raise
    return allein
