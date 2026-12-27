"""(3.9.7) Windows: Welche Programme haben auf einem Laufwerk Dateien oder Ordner offen?

Windows hat dafür keinen fertigen Befehl. Tropfen macht es wie „handle.exe“ von Microsoft oder „File Locksmith“ der PowerToys: die Liste
aller offenen Griffe holen, die auf Dateien heraussuchen, von jedem kurz eine Kopie anlegen und Windows nach dem Pfad fragen. Es
wird nichts geschlossen und nichts verändert. Dafür sind Administratorrechte nötig – die hat das Fenster „Laufwerke“ ohnehin.

Manche Griffe (Leitungen zwischen Programmen) antworten nie. Darum fragt ein eigener Faden; bleibt er hängen, macht ein neuer hinter
dieser Stelle weiter. Was der Kern von Windows selbst offen hält (Prozess 4, z. B. eingebundene VHD-Dateien von virtuellen
Maschinen, WSL, Docker), nennt Windows nicht – dann steht hier nichts."""
import os, struct, sys, threading, time

WIN = sys.platform.startswith("win")
LISTE, ZU_KLEIN = 64, 0xC0000004              # SystemExtendedHandleInformation, STATUS_INFO_LENGTH_MISMATCH


def _api():
    import ctypes
    from ctypes import wintypes as wt
    k, nt, adv = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("ntdll"), ctypes.WinDLL("advapi32", use_last_error=True)
    k.GetCurrentProcess.restype = wt.HANDLE
    k.OpenProcess.argtypes, k.OpenProcess.restype = [wt.DWORD, wt.BOOL, wt.DWORD], wt.HANDLE
    k.DuplicateHandle.argtypes = [wt.HANDLE, wt.HANDLE, wt.HANDLE, ctypes.POINTER(wt.HANDLE), wt.DWORD, wt.BOOL, wt.DWORD]
    k.CloseHandle.argtypes = k.GetFileType.argtypes = [wt.HANDLE]
    k.GetFinalPathNameByHandleW.argtypes = [wt.HANDLE, wt.LPWSTR, wt.DWORD, wt.DWORD]
    k.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    k.QueryDosDeviceW.argtypes = [wt.LPCWSTR, wt.LPWSTR, wt.DWORD]
    nt.NtQuerySystemInformation.argtypes = [wt.ULONG, ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG)]
    nt.NtQuerySystemInformation.restype = nt.NtQueryObject.restype = wt.ULONG
    nt.NtQueryObject.argtypes = [wt.HANDLE, wt.ULONG, ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG)]
    adv.OpenProcessToken.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE)]
    adv.LookupPrivilegeValueW.argtypes = [wt.LPCWSTR, wt.LPCWSTR, ctypes.c_void_p]
    adv.AdjustTokenPrivileges.argtypes = [wt.HANDLE, wt.BOOL, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    return ctypes, wt, k, nt, adv


def _debugrecht(ctypes, wt, k, adv):
    """SeDebugPrivilege einschalten (Administratoren haben es, aber ausgeschaltet) – sonst fehlen Dienste und andere Benutzer."""
    tok = wt.HANDLE()
    if not adv.OpenProcessToken(k.GetCurrentProcess(), 0x28, ctypes.byref(tok)):
        return
    luid = ctypes.create_string_buffer(8)
    if adv.LookupPrivilegeValueW(None, "SeDebugPrivilege", luid):
        adv.AdjustTokenPrivileges(tok, False, struct.pack("<I8sI", 1, luid.raw, 2), 0, None, None)
    k.CloseHandle(tok)


def _griffe(ctypes, wt, nt) -> list:
    """[(Prozess, Griff, Art-Nummer)] aller offenen Griffe des Systems."""
    n = 4 << 20
    while True:
        buf, brauch = ctypes.create_string_buffer(n), wt.ULONG(0)
        st = nt.NtQuerySystemInformation(LISTE, buf, n, ctypes.byref(brauch))
        if st != ZU_KLEIN or n >= 1 << 30:
            break
        n = max(2 * n, brauch.value + (1 << 20))
    if st:
        raise OSError(f"Windows gibt die Liste der offenen Dateien nicht her (0x{st:08X})")
    z = "Q" if ctypes.sizeof(ctypes.c_void_p) == 8 else "I"      # Object, Prozess, Griff | Zugriff | Rückverfolgung, Art | Attribute, frei
    s = struct.Struct(f"<{z}{z}{z}IHHII")
    zahl = struct.unpack_from("<" + z, buf, 0)[0]
    ab = 2 * struct.calcsize("<" + z)
    return [(e[1], e[2], e[5]) for e in s.iter_unpack(memoryview(buf)[ab:ab + zahl * s.size])]


def _durchsuchen(ist, zeit: float) -> list:
    """[(Prozess, Programm, Zahl, längster Pfad)]: Prozesse mit offenen Griffen, zu denen ist(api, Griff-Kopie, Textpuffer) einen Pfad nennt."""
    api = ctypes, wt, k, nt, adv = _api()
    _debugrecht(ctypes, wt, k, adv)
    selbst = k.GetCurrentProcess()
    with open("NUL", "rb") as f:                                  # welche Nummer hat die Art „Datei“? Am eigenen Griff ablesen
        import msvcrt
        meiner = msvcrt.get_osfhandle(f.fileno())
        alle = _griffe(ctypes, wt, nt)
    art = next((a for p, g, a in alle if p == os.getpid() and g == meiner), None)
    liste = sorted((p, g) for p, g, a in alle if a == art and p not in (0, 4, os.getpid()))
    funde, prozesse = {}, {}

    def prozess(pid):
        if pid not in prozesse:
            prozesse[pid] = k.OpenProcess(0x1040, False, pid) or None      # Griffe kopieren, Namen lesen
        return prozesse[pid]

    class Faden(threading.Thread):
        def __init__(self, ab):
            super().__init__(name="tropfen-offen", daemon=True)
            self.i, self.seit, self.weg = ab, time.monotonic(), False

        def run(self):
            text = ctypes.create_unicode_buffer(4096)
            while self.i < len(liste) and not self.weg:
                self.seit = time.monotonic()
                pid, griff = liste[self.i]
                h, kopie = prozess(pid), wt.HANDLE()
                if h and k.DuplicateHandle(h, griff, selbst, ctypes.byref(kopie), 0, False, 2):
                    if k.GetFileType(kopie) == 1:                       # Datenträger (keine Leitung, keine Konsole)
                        p = ist(api, kopie, text)
                        if p:
                            e = funde.setdefault(pid, [0, ""])
                            e[0] += 1
                            if len(p) > len(e[1]):
                                e[1] = p                                # der längste Pfad sagt am meisten
                    k.CloseHandle(kopie)
                self.i += 1

    ende, faden = time.monotonic() + zeit, Faden(0)
    faden.start()
    while faden.is_alive() and time.monotonic() < ende:
        faden.join(0.05)
        if faden.is_alive() and time.monotonic() - faden.seit > 0.7:    # dieser Griff antwortet nicht: überspringen
            faden.weg = True
            faden = Faden(faden.i + 1)
            faden.start()
    faden.weg = True
    out = []
    for pid, (n, p) in funde.items():
        text, laenge = ctypes.create_unicode_buffer(4096), wt.DWORD(4096)
        name = os.path.basename(text.value) if prozesse.get(pid) and k.QueryFullProcessImageNameW(prozesse[pid], 0, text, ctypes.byref(laenge)) else ""
        out.append((pid, name or "?", n, p))
    if not faden.is_alive():
        for h in prozesse.values():
            if h:
                k.CloseHandle(h)
    return sorted(out, key=lambda x: -x[2])


def offene_dateien(laufwerk: str, zeit: float = 15.0) -> list:
    """[{art: „offen“, name, pid, pfad (Beispiel), anzahl}] für ein Laufwerk wie „Y:“, die meisten zuerst."""
    lw = (laufwerk or "").strip()[:2].upper()
    if not WIN or len(lw) != 2 or lw[1] != ":":
        return []
    ctypes, _wt, k, _nt, _adv = _api()
    buf = ctypes.create_unicode_buffer(1024)
    if not k.QueryDosDeviceW(lw, buf, 1024):
        return []
    geraet = buf.value.lower()                                    # \device\harddiskvolume7

    def ist(api, griff, text):
        n = api[2].GetFinalPathNameByHandleW(griff, text, 4096, 2)
        p = text.value if 0 < n < 4096 else ""
        return p if p.lower() == geraet or p.lower().startswith(geraet + "\\") else ""
    return [{"art": "offen", "name": name, "pid": pid, "pfad": lw + p[len(geraet):], "anzahl": n} for pid, name, n, p in _durchsuchen(ist, zeit)]


def wer_haelt_platte(nr: int, zeit: float = 8.0) -> list:
    """Namen der Programme, die den Datenträger selbst offen halten (\\\\.\\PhysicalDriveN), nicht nur Dateien darauf. So eine Platte kann Windows
       nicht abmelden. Meistens sind es Programme, die Festplatten überwachen."""
    if not WIN:
        return []
    ordner = f"\\device\\harddisk{int(nr)}\\"

    def ist(api, griff, _text):
        ctypes, wt, _k, nt, _adv = api
        buf, n = ctypes.create_string_buffer(2048), wt.ULONG(0)
        if nt.NtQueryObject(griff, 1, buf, len(buf), ctypes.byref(n)):          # 1 = Name des Objekts
            return ""
        kopf = 2 * ctypes.sizeof(ctypes.c_void_p)                               # UNICODE_STRING: Länge, Platz, Zeiger, dann der Text
        p = buf.raw[kopf:kopf + struct.unpack_from("<H", buf, 0)[0]].decode("utf-16-le", "replace")
        return p if p.lower().startswith(ordner) else ""
    return [name for _pid, name, _n, _p in _durchsuchen(ist, zeit)]
