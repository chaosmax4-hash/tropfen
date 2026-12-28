"""Träger = wo die verschlüsselten Sektoren liegen: Container-Datei, Partition oder ganzer Datenträger.

Alle Zugriffe sind „positionell“ (Lesen/Schreiben an Byte-Position X), damit mehrere Threads gleichzeitig
arbeiten können: unter Linux/macOS mit os.pread/os.pwrite, unter Windows mit ReadFile/WriteFile + OVERLAPPED
(ctypes, kein Zusatzpaket). Eine Partition ist ein Ausschnitt (base, size) aus \\\\.\\PhysicalDriveN."""
import errno, os, shutil, sys, threading

from tropfen.data.fileio import sperren

WIN = sys.platform.startswith("win")


class TraegerFehler(OSError):
    pass


class Traeger:
    """Grundklasse. bs = Sektorgröße, size = Größe in Byte (Vielfaches von bs)."""
    name = "?"
    bs = 512
    size = 0
    nur_lesen = False

    def _check(self, off: int, n: int):
        if off < 0 or n < 0 or off + n > self.size or off % self.bs or n % self.bs:
            raise TraegerFehler(f"Zugriff außerhalb des Trägers ({off}+{n} von {self.size})")

    def read(self, off: int, n: int) -> bytes:
        self._check(off, n)
        return self._read(off, n)

    def write(self, off: int, data) -> None:
        if self.nur_lesen:
            raise TraegerFehler("Träger ist schreibgeschützt")
        self._check(off, len(data))
        self._write(off, data)

    def flush(self):
        pass

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class SpeicherTraeger(Traeger):
    """Im Arbeitsspeicher – nur für Tests."""

    def __init__(self, size: int, bs: int = 512, name: str = "Speicher"):
        self.buf, self.bs, self.size, self.name = bytearray(size), bs, size, name
        self.lock = threading.Lock()
        self.writes = 0

    def _read(self, off, n):
        with self.lock:
            return bytes(self.buf[off:off + n])

    def _write(self, off, data):
        with self.lock:
            self.buf[off:off + len(data)] = data
            self.writes += 1


# ======================================================================================================
# Linux / macOS
# ======================================================================================================
class PosixTraeger(Traeger):
    def __init__(self, path: str, bs: int = 512, base: int = 0, size: int = None, nur_lesen: bool = False):
        self.name, self.bs, self.base, self.nur_lesen = path, bs, base, nur_lesen
        self.fd = os.open(path, (os.O_RDONLY if nur_lesen else os.O_RDWR) | getattr(os, "O_CLOEXEC", 0))
        total = os.lseek(self.fd, 0, os.SEEK_END)
        self.size = (total - base) if size is None else size
        self.size -= self.size % bs

    def _read(self, off, n):
        out, pos = bytearray(), self.base + off
        while len(out) < n:
            b = os.pread(self.fd, n - len(out), pos + len(out))
            if not b:
                raise TraegerFehler("Unerwartetes Dateiende")
            out += b
        return bytes(out)

    def _write(self, off, data):
        mv, done = memoryview(data), 0
        while done < len(data):
            done += os.pwrite(self.fd, mv[done:], self.base + off + done)

    def flush(self):
        if not self.nur_lesen:
            os.fsync(self.fd)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


# ======================================================================================================
# Windows (ctypes)
# ======================================================================================================
if WIN:
    import ctypes
    from ctypes import wintypes as wt

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class OVERLAPPED(ctypes.Structure):
        _fields_ = [("Internal", ctypes.c_size_t), ("InternalHigh", ctypes.c_size_t),
                    ("Offset", wt.DWORD), ("OffsetHigh", wt.DWORD), ("hEvent", wt.HANDLE)]

    k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE]
    k32.CreateFileW.restype = wt.HANDLE
    k32.ReadFile.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.POINTER(OVERLAPPED)]
    k32.ReadFile.restype = wt.BOOL
    k32.WriteFile.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.POINTER(OVERLAPPED)]
    k32.WriteFile.restype = wt.BOOL
    k32.FlushFileBuffers.argtypes = [wt.HANDLE]
    k32.FlushFileBuffers.restype = wt.BOOL
    k32.CloseHandle.argtypes = [wt.HANDLE]
    k32.CloseHandle.restype = wt.BOOL
    k32.DeviceIoControl.argtypes = [wt.HANDLE, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, wt.DWORD,
                                    ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
    k32.DeviceIoControl.restype = wt.BOOL
    k32.GetFileSizeEx.argtypes = [wt.HANDLE, ctypes.POINTER(ctypes.c_longlong)]
    k32.GetFileSizeEx.restype = wt.BOOL
    k32.SetFilePointerEx.argtypes = [wt.HANDLE, ctypes.c_longlong, ctypes.POINTER(ctypes.c_longlong), wt.DWORD]
    k32.SetFilePointerEx.restype = wt.BOOL
    k32.SetEndOfFile.argtypes = [wt.HANDLE]
    k32.SetEndOfFile.restype = wt.BOOL
    k32.UnlockFileEx.argtypes = [wt.HANDLE, wt.DWORD, wt.DWORD, wt.DWORD, ctypes.POINTER(OVERLAPPED)]
    k32.UnlockFileEx.restype = wt.BOOL
    INVALID = wt.HANDLE(-1).value

    GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
    SHARE_RW = 0x1 | 0x2
    OPEN_EXISTING, CREATE_NEW = 3, 1
    FILE_FLAG_WRITE_THROUGH = 0x80000000
    IOCTL_DISK_GET_DRIVE_GEOMETRY_EX = 0x000700A0
    IOCTL_DISK_GET_LENGTH_INFO = 0x0007405C
    FSCTL_SET_SPARSE = 0x000900C4

    def _err(what: str):
        e = ctypes.get_last_error()
        return TraegerFehler(e, f"{what}: {ctypes.FormatError(e).strip()} (Fehler {e})")

    def win_open(path: str, write: bool = True, create: bool = False):
        acc = GENERIC_READ | (GENERIC_WRITE if write else 0)
        h = k32.CreateFileW(path, acc, SHARE_RW, None, CREATE_NEW if create else OPEN_EXISTING, 0, None)
        if h in (None, INVALID):
            raise _err(f"Öffnen von {path}")
        return h

    def ioctl(h, code: int, inbuf: bytes = b"", outlen: int = 0) -> bytes:
        ib = ctypes.create_string_buffer(inbuf, len(inbuf)) if inbuf else None
        ob = ctypes.create_string_buffer(outlen) if outlen else None
        ret = wt.DWORD(0)
        if not k32.DeviceIoControl(h, code, ib, len(inbuf), ob, outlen, ctypes.byref(ret), None):
            raise _err(f"DeviceIoControl 0x{code:08X}")
        return ob.raw[:ret.value] if ob is not None else b""

    class WinTraeger(Traeger):
        """Datei oder Gerät (\\\\.\\PhysicalDriveN) unter Windows; base/size schneiden eine Partition aus."""

        def __init__(self, path: str, bs: int = None, base: int = 0, size: int = None, nur_lesen: bool = False):
            self.name, self.base, self.nur_lesen = path, base, nur_lesen
            self.h = win_open(path, write=not nur_lesen)
            dev = path.startswith("\\\\.\\") or path.startswith("\\\\?\\GLOBALROOT")
            total = None
            if dev:
                try:                                   # Länge des Geräts (Datenträger ODER Partition)
                    total = int.from_bytes(ioctl(self.h, IOCTL_DISK_GET_LENGTH_INFO, outlen=8), "little")
                except OSError:
                    total = None
                try:
                    g = ioctl(self.h, IOCTL_DISK_GET_DRIVE_GEOMETRY_EX, outlen=256)
                    bs = bs or int.from_bytes(g[20:24], "little")
                    total = total or int.from_bytes(g[24:32], "little")
                except OSError:
                    if total is None:
                        raise
            else:
                v = ctypes.c_longlong(0)
                if not k32.GetFileSizeEx(self.h, ctypes.byref(v)):
                    raise _err("Dateigröße")
                total = v.value
            self.bs = bs or 512
            self.size = (total - base) if size is None else size
            self.size -= self.size % self.bs
            self._lock = threading.Lock()
            self.notgriff = None          # gesperrtes Volume derselben Partition: Schreibweg, falls Windows den
            self.notgriff_benutzt = False # Datenträger-Weg ablehnt (Schutz eingehängter Laufwerke)

        def _ov(self, pos: int) -> OVERLAPPED:
            ov = OVERLAPPED()
            ov.Offset, ov.OffsetHigh = pos & 0xFFFFFFFF, pos >> 32
            return ov

        def _read(self, off, n):
            buf = ctypes.create_string_buffer(n)
            got, pos = wt.DWORD(0), self.base + off
            done, addr = 0, ctypes.addressof(buf)
            while done < n:
                step = min(n - done, 1 << 26)
                ov = self._ov(pos + done)
                if not k32.ReadFile(self.h, ctypes.c_void_p(addr + done), step, ctypes.byref(got), ctypes.byref(ov)):
                    raise _err("Lesen")
                if got.value == 0:
                    raise TraegerFehler("Unerwartetes Ende beim Lesen")
                done += got.value
            return buf.raw

        def _write(self, off, data):
            data = bytes(data)
            buf = ctypes.c_char_p(data)
            put, pos, done = wt.DWORD(0), self.base + off, 0
            base_addr = ctypes.cast(buf, ctypes.c_void_p).value
            while done < len(data):
                step = min(len(data) - done, 1 << 26)
                ov = self._ov(pos + done)
                if not k32.WriteFile(self.h, ctypes.c_void_p(base_addr + done), step, ctypes.byref(put), ctypes.byref(ov)):
                    err = _err("Schreiben")
                    if err.errno != 5 or self.notgriff is None:
                        raise err
                    ov = self._ov(off + done)           # über das gesperrte Volume (Versatz ab Partitionsanfang)
                    if not k32.WriteFile(self.notgriff, ctypes.c_void_p(base_addr + done), step, ctypes.byref(put),
                                         ctypes.byref(ov)):
                        raise _err("Schreiben (über das gesperrte Laufwerk)")
                    self.notgriff_benutzt = True
                done += put.value

        def flush(self):
            if not self.nur_lesen and not k32.FlushFileBuffers(self.h):
                raise _err("Leeren des Schreibpuffers")

        def close(self):
            if self.h is not None:
                k32.CloseHandle(self.h)
                self.h = None


if WIN:
    class GriffTraeger(WinTraeger):
        """Träger über einen schon offenen, GESPERRTEN Volume-Griff (Einrichtung einer Partition). Über diesen Griff
           darf Tropfen schreiben, obwohl Windows das Laufwerk kennt; der Griff gehört der Sperre (close tut nichts)."""

        def __init__(self, h, bs: int, size: int, name: str = "gesperrtes Laufwerk"):
            self.name, self.base, self.nur_lesen, self.h = name, 0, False, h
            self.bs, self.size = bs, size - size % bs
            self._lock = threading.Lock()
            self.notgriff = None
            self.notgriff_benutzt = False

        def close(self):
            pass


class Mehrweg(Traeger):
    """Derselbe Speicher über mehrere Wege (z. B. gesperrtes Laufwerk, Datenträger, Partition). Windows erlaubt das
       Schreiben je nach Lage nur auf einem davon – der erste, der klappt, wird gemerkt. log meldet den Wechsel."""

    def __init__(self, wege: list, log=None):
        self.wege = [w for w in wege if w is not None]
        if not self.wege:
            raise TraegerFehler("Kein Zugriffsweg")
        self.bs, self.name = self.wege[0].bs, self.wege[0].name
        self.size = min(w.size for w in self.wege)
        self.nur_lesen = all(w.nur_lesen for w in self.wege)
        self.aktiv = 0
        self.log = log or (lambda *a: None)

    def _probieren(self, fn):
        reihenfolge = [self.aktiv] + [i for i in range(len(self.wege)) if i != self.aktiv]
        erster = None
        for i in reihenfolge:
            try:
                r = fn(self.wege[i])
            except OSError as ex:
                erster = erster or ex
                continue
            if i != self.aktiv:
                self.log(f"Schreib-/Leseweg: {self.wege[i].name}")
                self.aktiv = i
            return r
        raise erster

    def _read(self, off, n):
        return self._probieren(lambda w: w.read(off, n))

    def _write(self, off, data):
        self._probieren(lambda w: w.write(off, data))

    def flush(self):
        self._probieren(lambda w: w.flush())

    def close(self):
        for w in self.wege:
            try:
                w.close()
            except OSError:
                pass


def oeffnen(path: str, bs: int = None, base: int = 0, size: int = None, nur_lesen: bool = False) -> Traeger:
    if WIN:
        return WinTraeger(path, bs=bs, base=base, size=size, nur_lesen=nur_lesen)
    return PosixTraeger(path, bs=bs or 512, base=base, size=size, nur_lesen=nur_lesen)


def allein(t) -> bool:
    """Diese Container-Datei nur für dieses Programm reservieren, bis sie geschlossen wird. False: Ein anderes hat sie schon offen. Zwei Programme, die
       gleichzeitig in dasselbe Dateisystem schreiben, machen es kaputt. Kennt der Ort keine Sperren (manche Netzlaufwerke), geht es ohne."""
    griff = getattr(t, "h" if WIN else "fd", None)
    return sperren(griff, t.nur_lesen) if isinstance(griff, int) and griff else True


def freigeben(t) -> None:
    """Die Reservierung von allein() aufheben, ohne die Datei zu schließen"""
    try:
        if WIN:
            if isinstance(t, WinTraeger) and t.h:
                ov = OVERLAPPED(); ov.Offset, ov.OffsetHigh = 0, 0x7FFFFFF0
                k32.UnlockFileEx(t.h, 0, 1, 0, ctypes.byref(ov))
        else:
            import fcntl
            fcntl.flock(t.fd, fcntl.LOCK_UN)
    except (AttributeError, OSError, TypeError): pass


def container_anlegen(path: str, size: int) -> None:
    """Neue Container-Datei (darf noch nicht existieren). Unter Windows „sparse“: sofort fertig, Platz wird beim
       Schreiben belegt (bei „gründlich“ füllt Tropfen danach alles mit verschlüsselten Daten). Linux: gleich fest belegt."""
    if os.path.exists(path):
        raise TraegerFehler(f"Datei gibt es schon: {path}")
    frei = shutil.disk_usage(os.path.dirname(os.path.abspath(path))).free
    if frei < size:                                          # sonst fehlte der Platz später mitten im Schreiben
        raise TraegerFehler(f"Zu wenig freier Platz: Der Container braucht {size >> 20} MiB, frei sind {frei >> 20} MiB.")
    if WIN:
        h = win_open(path, write=True, create=True)
        try:
            try:
                ioctl(h, FSCTL_SET_SPARSE)
            except OSError:                                  # exFAT, FAT32: kennt das nicht
                pass
            # Das Ende über den Griff setzen: truncate() von Python schriebe unter Windows die ganze Datei voll Nullen – das
            # dauerte bei großen Containern lange und belegte doch den ganzen Platz
            if not k32.SetFilePointerEx(h, size, None, 0) or not k32.SetEndOfFile(h):
                raise _err(f"Anlegen von {path}")
        except OSError as ex:
            k32.CloseHandle(h)
            os.remove(path)
            _zu_gross(ex, size)
            raise
        k32.CloseHandle(h)
    else:
        with open(path, "xb", opener=lambda p, art: os.open(p, art, 0o600)) as f:      # nur für diesen Benutzer
            try:
                f.truncate(size)
                _platz_belegen(f.fileno(), size)
            except OSError as ex:
                os.remove(path)
                _zu_gross(ex, size)
                raise


def _zu_gross(ex: OSError, size: int):
    """FAT32 (viele USB-Sticks) kennt keine Dateien ab 4 GB: verständlich sagen. Windows meldet dann „Datenträger voll“ (112), obwohl
       genug frei ist (das ist hier schon geprüft), oder 87/223."""
    if size >= 1 << 32 and ex.errno in ((87, 112, 223) if WIN else (errno.EFBIG, errno.EINVAL)):
        raise TraegerFehler("Dieser Datenträger kann keine so große Datei speichern (FAT32: höchstens 4 GB). Bitte kleiner wählen oder "
                            "den Datenträger mit NTFS oder exFAT formatieren.") from ex


def _platz_belegen(fd: int, size: int):
    """Linux: den ganzen Platz gleich fest belegen (fallocate – auf ext4, btrfs, xfs in einem Augenblick fertig). Sonst fehlte
       er, wenn der Datenträger später voll wird: mitten im Schreiben auf das Tropfen-Laufwerk. Kann das Dateisystem das nicht,
       wächst die Datei wie unter Windows beim Schreiben."""
    import ctypes
    lib = ctypes.CDLL(None, use_errno=True)
    f = getattr(lib, "fallocate64", None) or getattr(lib, "fallocate", None)
    if f is None:                                            # macOS
        return
    f.argtypes = (ctypes.c_int, ctypes.c_int, ctypes.c_int64, ctypes.c_int64)
    if f(fd, 0, 0, size) and ctypes.get_errno() in (errno.ENOSPC, errno.EDQUOT):
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))


def belegt(path: str) -> int:
    """So viel Platz belegt eine Datei wirklich – ein Container kann „sparse“ sein und beim Schreiben noch wachsen."""
    if not WIN:
        return os.stat(path).st_blocks * 512
    f = k32.GetCompressedFileSizeW
    f.restype, f.argtypes = wt.DWORD, (wt.LPCWSTR, ctypes.POINTER(wt.DWORD))
    hoch = wt.DWORD(0)
    ctypes.set_last_error(0)
    tief = f(path, ctypes.byref(hoch))
    if tief == 0xFFFFFFFF and ctypes.get_last_error():
        raise _err(f"Größe von {path}")
    return (hoch.value << 32) + tief
