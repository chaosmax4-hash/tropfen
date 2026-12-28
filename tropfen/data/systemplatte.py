"""Ist die Festplatte mit dem System verschlüsselt? (3.9.7) – für die Sicherheits-Übersicht (app/sicherheit.py). Nur nachsehen, ohne Administratorrechte.

   Das Laufwerk, von dem das System startet, kann kein Programm im laufenden Betrieb selbst übernehmen – dafür gibt es BitLocker und die Geräteverschlüsselung
   (Windows), FileVault (Mac), LUKS (Linux) und die eingebaute Verschlüsselung der Handys. Tropfen sagt, ob sie an ist, und öffnet die richtige Einstellung."""
import os, subprocess, sys, time

from tropfen.i18n import N_

_HANDY = lambda: hasattr(sys, "getandroidapilevel") or "ANDROID_ROOT" in os.environ
_WERT, _HALTBAR = [0.0, None, False], 60.0                         # Zeitpunkt, Ergebnis, schon einmal nachgesehen


# ---------------------------------------------------------------- Windows
def bitlocker(laufwerk: str = "C:"):
    """Zahl, die der Explorer in der Spalte „BitLocker-Status“ zeigt (System.Volume.BitLockerProtection), oder None. Das geht als einziger Weg ohne
       Administratorrechte: 1 an · 2 aus · 3 wird verschlüsselt · 4 wird entschlüsselt · 5 angehalten · 6 gesperrt · 8 verschlüsselt, aber Schutz noch nicht aktiv"""
    import ctypes
    from ctypes import wintypes as W

    class GUID(ctypes.Structure): _fields_ = [("a", W.DWORD), ("b", W.WORD), ("c", W.WORD), ("d", ctypes.c_ubyte * 8)]
    class PKEY(ctypes.Structure): _fields_ = [("fmtid", GUID), ("pid", W.DWORD)]
    ole, shell, props = ctypes.WinDLL("ole32"), ctypes.WinDLL("shell32"), ctypes.WinDLL("propsys")
    ole.CoInitializeEx.argtypes, ole.CoInitializeEx.restype = [ctypes.c_void_p, W.DWORD], ctypes.c_long
    props.PSGetPropertyKeyFromName.argtypes, props.PSGetPropertyKeyFromName.restype = [W.LPCWSTR, ctypes.POINTER(PKEY)], ctypes.c_long
    f = shell.SHCreateItemFromParsingName; f.argtypes, f.restype = [W.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)], ctypes.c_long
    angemeldet, ding, key, wert = ole.CoInitializeEx(None, 2) in (0, 1), ctypes.c_void_p(), PKEY(), ctypes.c_int(0)
    try:
        if props.PSGetPropertyKeyFromName("System.Volume.BitLockerProtection", ctypes.byref(key)) < 0: return None
        IShellItem2 = GUID(0x7E9FB0D3, 0x919F, 0x4307, (ctypes.c_ubyte * 8)(0xAB, 0x2E, 0x9B, 0x18, 0x60, 0x31, 0x0C, 0x93))
        if f(laufwerk + "\\", None, ctypes.byref(IShellItem2), ctypes.byref(ding)) < 0 or not ding: return None
        tafel = ctypes.cast(ding, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        hole = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PKEY), ctypes.POINTER(ctypes.c_int))(tafel[16])      # IShellItem2::GetInt32
        try: return wert.value if hole(ding, ctypes.byref(key), ctypes.byref(wert)) >= 0 else None
        finally: ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(tafel[2])(ding)                                                  # Release
    finally:
        if angemeldet: ole.CoUninitialize()


_BITLOCKER = {
    1: ("ok", N_("Das Windows-Laufwerk ist verschlüsselt (BitLocker oder Geräteverschlüsselung).")),
    2: ("warn", N_("Das Windows-Laufwerk ist nicht verschlüsselt: Wer den PC mitnimmt oder die Festplatte ausbaut, kann alles darauf lesen. Das kann nur Windows selbst übernehmen, mit BitLocker oder der Geräteverschlüsselung.")),
    3: ("info", N_("Windows verschlüsselt das Windows-Laufwerk gerade.")),
    4: ("warn", N_("Windows entschlüsselt das Windows-Laufwerk gerade. Danach ist es nicht mehr geschützt.")),
    5: ("warn", N_("BitLocker ist angehalten: Das Windows-Laufwerk ist verschlüsselt, aber der Schlüssel liegt offen daneben.")),
    8: ("warn", N_("Das Windows-Laufwerk ist schon verschlüsselt, der Schutz ist aber noch nicht eingeschaltet: Der Schlüssel liegt offen daneben."))}


# ---------------------------------------------------------------- Linux
def _verschluesselt(knoten: str, tiefe: int = 0) -> bool:
    """Liegt dieses Blockgerät (/sys/dev/block/…) auf LUKS oder dm-crypt? Geht alle Geräte darunter durch (LVM, RAID)."""
    if tiefe > 8: return False
    try:
        with open(os.path.join(knoten, "dm", "uuid")) as f:
            if f.read().startswith("CRYPT-"): return True
    except OSError: pass
    try: unten = os.listdir(os.path.join(knoten, "slaves"))
    except OSError: unten = []
    if not unten and os.path.exists(os.path.join(knoten, "partition")): return False
    return bool(unten) and all(_verschluesselt(os.path.realpath(os.path.join(knoten, "slaves", u)), tiefe + 1) for u in unten)


def luks(pfad: str = "/", wurzel: str = ""):
    """True/False, None = nicht zu erkennen (Netzlaufwerk, Container, ZFS). wurzel: für Prüfungen"""
    try:
        with open(wurzel + "/proc/self/mountinfo") as f: zeilen = [z.split() for z in f]
    except OSError: return None
    beste, pfad = None, os.path.realpath(pfad) if not wurzel else pfad
    for z in zeilen:
        ziel = z[4].replace("\\040", " ")
        if (pfad == ziel or pfad.startswith(ziel.rstrip("/") + "/")) and (beste is None or len(ziel) >= len(beste[0])): beste = (ziel, z[2], z[z.index("-") + 2])
    if beste is None: return None
    nummer = beste[1]
    if nummer.startswith("0:"):                                    # btrfs meldet eine Ersatz-Nummer: das Gerät steht als Quelle dabei
        try: st = os.stat(wurzel + beste[2]).st_rdev if not wurzel else int(open(wurzel + beste[2]).read())
        except (OSError, ValueError): return None
        if not st: return None
        nummer = f"{os.major(st)}:{os.minor(st)}"
    knoten = f"{wurzel}/sys/dev/block/{nummer}"
    return _verschluesselt(os.path.realpath(knoten)) if os.path.exists(knoten) else None


# ---------------------------------------------------------------- alle zusammen
def nachsehen():
    """(Stufe, Satz, lässt sich hier einstellen?) oder None, wenn das Gerät es nicht verrät"""
    if _HANDY():
        from tkweb.core import RT
        s = RT.platform.speicher_schutz()                          # (verschlüsselt, Bildschirmsperre)
        if s is None or not s[0]: return None
        return ("ok", N_("Der Speicher dieses Handys ist verschlüsselt, und eine Bildschirmsperre ist eingerichtet."), False) if s[1] else \
            ("warn", N_("Dieses Handy hat keine Bildschirmsperre. Damit nützt auch die eingebaute Verschlüsselung seines Speichers nichts."), True)
    if sys.platform.startswith("win"):
        x = _BITLOCKER.get(bitlocker(os.environ.get("SystemDrive", "C:")))
        return x and (*x, x[0] == "warn")
    if sys.platform == "darwin":
        r = subprocess.run(["/usr/bin/fdesetup", "status"], stdin=subprocess.DEVNULL, capture_output=True, timeout=15).stdout.decode("utf-8", "replace")
        if "FileVault is On" in r: return "ok", N_("Die Festplatte dieses Macs ist verschlüsselt (FileVault)."), False
        if "FileVault is Off" in r: return "warn", N_("FileVault ist ausgeschaltet. Wer diesen Mac mitnimmt, kommt leichter an alles, was darauf liegt."), True
        return None
    if sys.platform.startswith("linux"):
        from tropfen.data.config import benutzer_dir
        system = luks("/")
        if system: return "ok", N_("Die Festplatte mit dem System ist verschlüsselt (LUKS)."), False
        hier = benutzer_dir()
        while not os.path.exists(hier) and os.path.dirname(hier) != hier: hier = os.path.dirname(hier)
        if luks(hier): return "ok", N_("Dein persönlicher Ordner liegt auf einer verschlüsselten Festplatte (LUKS)."), False
        if system is False: return "warn", N_("Die Festplatte mit dem System ist nicht verschlüsselt: Wer den PC mitnimmt oder sie ausbaut, kann alles darauf lesen. Bei Linux stellt man das meist beim Installieren ein (LUKS)."), False
    return None


def lage():
    """nachsehen(), eine Minute lang gemerkt. Wirft nie."""
    if frisch(): return _WERT[1]
    try: x = nachsehen()
    except Exception: x = None                                     # nur eine Auskunft: Fehlt sie, fehlt die Zeile in der Übersicht
    _WERT[:] = [time.monotonic(), x, True]
    return x


def frisch() -> bool: return _WERT[2] and time.monotonic() - _WERT[0] < _HALTBAR
def bekannt() -> bool: return _WERT[2]
def zuletzt():
    """Was lage() zuletzt sagte, ohne nachzusehen (None: noch nichts) – für die Oberfläche, die nicht warten darf"""
    return _WERT[1]


def einstellung_oeffnen():
    """Die passende Seite der Systemeinstellungen zeigen"""
    if _HANDY():
        from tkweb.core import RT
        RT.platform.sicherheit_oeffnen(); return
    if sys.platform.startswith("win"):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k: home = str(winreg.QueryValueEx(k, "EditionID")[0]).startswith("Core")
        except OSError: home = True
        if home: os.startfile("ms-settings:deviceencryption")      # Windows Home kennt nur die Geräteverschlüsselung
        else: subprocess.Popen([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "control.exe"), "/name", "Microsoft.BitLockerDriveEncryption"])
    elif sys.platform == "darwin":
        subprocess.Popen(["/usr/bin/open", "x-apple.systempreferences:com.apple.preference.security?FDE"])
