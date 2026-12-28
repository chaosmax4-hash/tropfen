"""Daten-Schicht: sicheres (atomares, privates) Schreiben von Dateien."""
import os, re, secrets, subprocess, sys

from tropfen.resources import geduldig

WIN = sys.platform.startswith("win")
CREATE_NO_WINDOW = 0x08000000
PRIVAT_MARKE = "zugriff-nur-du.txt"           # (3.9.7) Windows: Ordnerrechte sind schon gesetzt (siehe ordner_privat)
_SID = None                                   # Windows: SID des angemeldeten Benutzers ("" = unbekannt)
_ORDNER_OK = {}                               # Ordner -> True/False (je Programmlauf nur einmal versuchen)


OHNE_RECHTE = ("Auf diesem Laufwerk gibt es keine Zugriffsrechte (z. B. ein USB-Stick mit FAT32 oder exFAT): "
               "Jeder, der an das Laufwerk kommt, kann die Datei lesen.")


def write_private_file(path: str, data: bytes) -> bool:
    """Schreibt ATOMAR und nur für den eigenen Benutzer lesbar: erst in eine temporäre Datei im selben Ordner, auf die
       Platte zwingen, dann in einem Schritt umbenennen. Bricht etwas ab (Absturz, Strom weg), bleibt die alte Datei
       unverändert erhalten. „Nur für dich“: Linux/macOS Rechte 600 (Tropfens eigener Ordner 700); Windows kennt diese
       Rechte nicht (Grok C-32) – dort setzt privat_machen die Zugriffsliste: nur du, SYSTEM, Administratoren.
       Rückgabe: False, wenn das Laufwerk keine Rechte kennt (Hinweis OHNE_RECHTE)."""
    tmp = temp_name(path)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        privat = privat_machen(tmp, ziel=path)  # VOR den Daten: die Datei ist nie für andere lesbar
        with os.fdopen(fd, "wb") as f:
            fd = None
            f.write(data); f.flush(); os.fsync(f.fileno())
        geduldig(os.replace, tmp, path)
        return privat
    except BaseException:
        if fd is not None:
            try: os.close(fd)
            except OSError: pass
        try: os.remove(tmp)
        except OSError: pass
        raise


def profil_ordner() -> str:
    """Tropfens eigener Ordner (Einstellungen, Schlüsselbunde, automatischer Schlüsselbund, Sync-Stand …) – nur der
       Standard-Ordner. "" bei eigenem Ort (TROPFEN_CONFIG): das kann jeder Ordner sein (Persönlicher Ordner, Desktop),
       dessen Rechte Tropfen nicht ändern darf – dann bekommt jede Datei ihre eigenen Rechte."""
    if os.environ.get("TROPFEN_CONFIG"): return ""
    from tropfen.data.config import config_dir                # (spät: config benutzt dieses Modul)
    return os.path.abspath(config_dir())


def _im_ordner(pfad: str, ordner: str) -> bool:
    try:
        a, o = os.path.normcase(os.path.realpath(pfad)), os.path.normcase(os.path.realpath(ordner))
        return os.path.commonpath([a, o]) == o
    except ValueError:                                         # andere Laufwerke unter Windows
        return False


def privat_machen(pfad: str, ziel: str = None) -> bool:
    """(3.9.7, Grok C-32) Datei pfad (eine Temp-Datei, die nach ziel umbenannt wird) nur für den eigenen Benutzer.
       Linux/macOS: Rechte 600 hat os.open schon gesetzt; liegt sie in Tropfens Ordner, wird der Ordner 700 (andere
       sehen dann auch die Namen der Schlüsselbunde nicht – das sind oft Personennamen). Windows: liegt sie in Tropfens
       Ordner, genügen dessen Rechte (ordner_privat, einmal); sonst bekommt die Datei selbst eigene Rechte. Gibt False
       zurück, wenn es nicht ging (z. B. FAT32/exFAT-Stick ohne Rechte) – nie eine Ausnahme."""
    ziel = ziel or pfad
    profil = profil_ordner()
    if profil and _im_ordner(ziel, profil):
        return ordner_privat(profil)
    if not WIN:
        try: return not os.stat(pfad).st_mode & 0o077        # FAT/exFAT-Sticks melden für alle Dateien dieselben Rechte
        except OSError: return False
    return _icacls(pfad, ordner=False)


def ordner_privat(ordner: str) -> bool:
    """Tropfens Ordner nur für den eigenen Benutzer: Linux/macOS Rechte 700; Windows Zugriffsliste nur du, SYSTEM,
       Administratoren, ohne geerbte Einträge (wie 700). Unter Windows einmal je Ordner – die Datei PRIVAT_MARKE merkt
       sich Benutzer und Ort; wird der Ordner verschoben oder von einem anderen Benutzer benutzt, wird neu gesetzt."""
    ordner = os.path.abspath(ordner)
    if ordner in _ORDNER_OK: return _ORDNER_OK[ordner]
    ok = False
    try:
        if not WIN:
            st = os.stat(ordner)
            if st.st_mode & 0o077: os.chmod(ordner, 0o700)
            ok = True
        else:
            sid = _benutzer_sid()
            marke = os.path.join(ordner, PRIVAT_MARKE)
            soll = f"{sid}|{os.path.normcase(ordner)}"
            try:
                with open(marke, "r", encoding="utf-8") as f: ok = bool(sid) and f.readline().strip() == soll
            except OSError:
                ok = False
            if not ok and sid and _icacls(ordner, ordner=True):
                with open(marke, "w", encoding="utf-8") as f:
                    f.write(soll + "\nTropfen hat die Zugriffsrechte dieses Ordners auf dich, SYSTEM und Administratoren "
                                   "beschränkt (wie Rechte 700 unter Linux/macOS). Diese Datei merkt sich das.\n")
                ok = True
    except OSError:
        ok = False
    _ORDNER_OK[ordner] = ok
    return ok


def _benutzer_sid() -> str:
    """SID des angemeldeten Windows-Benutzers (whoami gibt es in jedem Windows; SIDs sind nicht übersetzt – Namen wie
       „Administratoren“ schon). "" wenn unbekannt; das Ergebnis gilt für den ganzen Programmlauf."""
    global _SID
    if _SID is None:
        _SID = ""
        try:
            exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "whoami.exe")
            r = subprocess.run([exe, "/user", "/fo", "csv", "/nh"], capture_output=True, timeout=30,
                               creationflags=CREATE_NO_WINDOW if WIN else 0)
            m = re.search(rb'"(S-1-[0-9]+(?:-[0-9]+)+)"', r.stdout or b"")
            if r.returncode == 0 and m: _SID = m.group(1).decode("ascii")
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    return _SID


def _icacls(pfad: str, ordner: bool) -> bool:
    """Zugriffsliste ersetzen: geerbte Einträge weg (/inheritance:r), Vollzugriff nur für den Benutzer, SYSTEM
       (S-1-5-18) und Administratoren (S-1-5-32-544); bei Ordnern auch für alles darin (OI)(CI)."""
    sid = _benutzer_sid()
    if not sid: return False
    v = "(OI)(CI)F" if ordner else "F"
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "icacls.exe")
    try:
        r = subprocess.run([exe, pfad, "/inheritance:r", "/grant:r", f"*{sid}:{v}", f"*S-1-5-18:{v}", f"*S-1-5-32-544:{v}",
                            "/Q"], capture_output=True, timeout=60, creationflags=CREATE_NO_WINDOW if WIN else 0)
        gut = r.returncode == 0
        if not _zugriff_da(pfad, ordner):                  # Sicherheitsnetz: nie sich selbst aussperren – dann lieber die
            subprocess.run([exe, pfad, "/reset", "/Q"], capture_output=True, timeout=60,      # normalen, geerbten Rechte
                           creationflags=CREATE_NO_WINDOW if WIN else 0)
            gut = False
        return gut
    except (OSError, subprocess.SubprocessError):
        return False


def _zugriff_da(pfad: str, ordner: bool) -> bool:
    """Kommt dieses Programm noch heran? (Datei lesen bzw. im Ordner eine Probe-Datei anlegen und löschen)"""
    try:
        if not ordner:
            with open(pfad, "rb"): return True
        probe = os.path.join(pfad, ".probe-" + secrets.token_hex(4))
        with open(probe, "wb"): pass
        os.remove(probe)
        return True
    except OSError:
        return False


def same_file(a: str, b: str) -> bool:
    """(3.9.7, Grok C-13) Meinen a und b dieselbe Datei? Gibt es beide, entscheidet das Dateisystem selbst
       (os.path.samefile: auch bei anderer Groß-/Kleinschreibung unter Windows/macOS, über Verknüpfungen, 8.3-Kurznamen
       oder ein zweites Laufwerk auf denselben Ordner). Sonst werden die vollständigen, aufgelösten Pfade verglichen
       (unter Windows ohne Unterschied Groß/klein). Früher wurden nur die Texte verglichen: „Bericht.docx“ nach
       „bericht.DOCX“ verschlüsselt hätte unter Windows das Original überschrieben."""
    try:
        if os.path.exists(a) and os.path.exists(b):
            return os.path.samefile(a, b)
    except OSError:
        pass
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def utf8_kuerzen(text: str, max_bytes: int) -> str:
    """Höchstens max_bytes UTF-8-Bytes, ohne ein Zeichen zu zerschneiden."""
    b = text.encode("utf-8", "surrogatepass")
    if len(b) <= max_bytes: return text
    return b[:max_bytes].decode("utf-8", "ignore")


def name_kuerzen(name: str, max_bytes: int = 200) -> str:
    """(3.9.7, Grok C-10) Dateiname auf max_bytes UTF-8-Bytes kürzen und dabei die Endung behalten („….pdf“ bleibt
       eine PDF). Dateisysteme erlauben 255 Bytes (ext4) bzw. 255 Zeichen (NTFS); 200 lässt Platz für „ (2)“ und
       „ (entschlüsselt)“. Vorher wurde nach 200 ZEICHEN abgeschnitten: Endung weg, und 200 chinesische Zeichen sind
       600 Bytes – zu lang für Linux/Android."""
    if len(name.encode("utf-8", "surrogatepass")) <= max_bytes: return name
    stamm, ext = os.path.splitext(name)
    if not ext or len(ext.encode("utf-8", "surrogatepass")) > 24: stamm, ext = name, ""
    return (utf8_kuerzen(stamm, max_bytes - len(ext.encode("utf-8", "surrogatepass"))) or "_") + ext


def sperren(griff: int, geteilt: bool = False) -> bool:
    """Eine offene Datei für dieses Programm reservieren, bis sie geschlossen wird. griff: unter Windows ihr HANDLE, sonst der Dateideskriptor. geteilt: mit anderen,
       die auch nur lesen. False: Ein anderer hat sie schon. Kennt der Ort keine Sperren (manche Netzlaufwerke), geht es ohne."""
    if WIN:
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.LockFileEx.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
        ov = ctypes.create_string_buffer(2 * ctypes.sizeof(ctypes.c_size_t) + 8 + ctypes.sizeof(ctypes.c_void_p))          # OVERLAPPED
        ov[2 * ctypes.sizeof(ctypes.c_size_t) + 4:2 * ctypes.sizeof(ctypes.c_size_t) + 8] = (0x7FFFFFF0).to_bytes(4, "little")   # ein Byte weit hinter dem Ende: hält niemanden vom Lesen ab
        if k32.LockFileEx(griff, 0x1 | (0 if geteilt else 0x2), 0, 1, 0, ov): return True
        return ctypes.get_last_error() not in (32, 33)     # „wird verwendet“, „gesperrt“
    try:
        import fcntl
        fcntl.flock(griff, (fcntl.LOCK_SH if geteilt else fcntl.LOCK_EX) | fcntl.LOCK_NB)
    except (BlockingIOError, PermissionError): return False
    except (ImportError, AttributeError, OSError, TypeError): pass
    return True


def allein(f) -> bool:
    """sperren() für ein Datei-Objekt"""
    if WIN:
        import msvcrt
        return sperren(msvcrt.get_osfhandle(f.fileno()))
    return sperren(f.fileno())


def temp_name(path: str) -> str:
    """Name einer Temp-Datei neben path: kurz genug für jedes Dateisystem, auch bei sehr langen Namen."""
    return os.path.join(os.path.dirname(os.path.abspath(path)),
                        f".{utf8_kuerzen(os.path.basename(path), 60)}.{secrets.token_hex(4)}.tmp")
