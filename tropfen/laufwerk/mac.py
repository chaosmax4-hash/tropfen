"""(3.9.7) Mac: einen ganzen USB-Stick öffnen (platte.py). Ein Gerät unter /dev darf auf dem Mac nur root öffnen. „authopen“ gehört zum System: Es fragt nach
dem Passwort oder dem Finger und gibt dann genau dieses eine geöffnete Gerät an Tropfen weiter. Tropfen selbst läuft dabei nie mit mehr Rechten."""
import array, os, plistlib, re, socket, subprocess

from tropfen.laufwerk import traeger as T

AUTHOPEN, DISKUTIL, GERAET = "/usr/libexec/authopen", "/usr/sbin/diskutil", "/dev/r"


def _frage(*was) -> dict:
    r = subprocess.run([DISKUTIL, *was], capture_output=True, timeout=60)
    return plistlib.loads(r.stdout) if r.returncode == 0 and r.stdout else {}


def sticks(art: tuple = ("external", "physical")) -> list:
    aus = []
    for d in _frage("list", "-plist", *art).get("WholeDisks", []):
        i = _frage("info", "-plist", d); name = str(i.get("MediaName") or i.get("IORegistryEntryName") or d).strip()
        aus.append((d, f"{name} ({int(i.get('Size') or i.get('TotalSize') or 0) / 1e9:.0f} GB)"))
    return aus


class Geraet(T.PosixTraeger):
    """Ein Gerät, das schon offen ist (fd). Wie groß es ist, sagt es auf dem Mac nicht selbst"""

    def __init__(self, fd: int, name: str, bs: int, size: int, nur_lesen: bool = False):
        self.fd, self.name, self.bs, self.base, self.size, self.nur_lesen = fd, name, bs, 0, size - size % bs, nur_lesen

    def flush(self):
        try: super().flush()
        except OSError: pass                                               # ein Gerät ohne Zwischenspeicher (/dev/rdisk) kennt das nicht


def _authopen(pfad: str, schreiben: bool) -> int:
    """→ das geöffnete Gerät. PermissionError: abgelehnt oder abgebrochen"""
    hier, dort = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    with hier:
        with dort: p = subprocess.Popen([AUTHOPEN, "-stdoutpipe", "-o", str(os.O_RDWR if schreiben else os.O_RDONLY), pfad], stdin=subprocess.DEVNULL, stdout=dort, stderr=subprocess.DEVNULL)
        zahl = array.array("i"); _b, dazu, _f, _a = hier.recvmsg(64, socket.CMSG_LEN(zahl.itemsize)); p.wait(60)
    for ebene, typ, daten in dazu:
        if ebene == socket.SOL_SOCKET and typ == socket.SCM_RIGHTS and len(daten) >= zahl.itemsize: zahl.frombytes(daten[:zahl.itemsize]); return zahl[0]
    raise PermissionError("macOS hat den Zugriff auf den USB-Stick nicht erlaubt.")


def oeffnen(kennung: str) -> T.Traeger:
    if not re.fullmatch(r"disk\d{1,4}", kennung): raise ValueError(kennung)
    i = _frage("info", "-plist", kennung); groesse, bs = int(i.get("Size") or i.get("TotalSize") or 0), int(i.get("DeviceBlockSize") or 512)
    if not groesse: raise T.TraegerFehler("Der USB-Stick ist nicht mehr da.")
    subprocess.run([DISKUTIL, "unmountDisk", kennung], capture_output=True, timeout=60)      # andere Partitionen darauf: Zwei dürfen nicht gleichzeitig schreiben
    pfad, schreiben = GERAET + kennung, bool(i.get("WritableMedia", True))
    try: fd = os.open(pfad, (os.O_RDWR if schreiben else os.O_RDONLY) | getattr(os, "O_CLOEXEC", 0))
    except PermissionError: fd = _authopen(pfad, schreiben)
    return Geraet(fd, i.get("MediaName") or kennung, bs, groesse, not schreiben)
