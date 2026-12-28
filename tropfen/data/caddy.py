"""HTTPS für den eigenen Sync-Server (3.9.7): Caddy ist ein bekannter, freier Webserver, der sich sein Zertifikat selbst holt und erneuert.

   Tropfen lädt genau eine Fassung von der offiziellen Seite (GitHub-Release von caddyserver) und prüft sie gegen die hier festgeschriebene SHA-512 –
   ein anderes oder verändertes Programm wird nicht gestartet. Caddy läuft nur, solange der Server läuft, und bekommt nur die Aufgabe, die
   Internet-Adresse auf den Server an diesem Rechner weiterzureichen. Nötig sind eine eigene Adresse (Domain oder DynDNS), die auf den Anschluss
   zeigt, und im Router die Weiterleitung der Ports 80 und 443 auf diesen PC."""
import hashlib, os, platform, re, shutil, subprocess, sys, tarfile, tempfile, time, urllib.request, zipfile

VERSION = "2.11.9"
SUMMEN = {                                                  # aus caddy_2.11.9_checksums.txt
    "linux_amd64.tar.gz": "0e85544340290a16ce4bfb76fe7d65e9de1bf3a6e67f5ccfff30b30d27ea4c73e078077b7bf3e58ae60b6b12e44327705287059c775bca5782e8ee85ea7edd75",
    "linux_arm64.tar.gz": "9e5e76d7888542924de2c25353ae87c5f77e2a22c5b1198633cae13688922282e05383d142599205c88d8d80eee5e967d291214d7abce4835329a191b20dd6e0",
    "mac_amd64.tar.gz": "c36155058098d916a2f3049be3ade6ccb0a1cb0cf3cb50ee8806ea67d5249e567cf053024a5a4d2d50df5ec338c84c52aae1dfb147dfc62cabe1574a36d39282",
    "mac_arm64.tar.gz": "166a8fdd183dc597ebe3a12d71e2e8eb313ab673ae8d3e286cb92bb0078d04233c23347543f7d7e8285b44136416e6718b0d106afe973de8ede4d81b6809c6bb",
    "windows_amd64.zip": "98753d5d42650383d00619ac70917a217141f9e92314185bf6c1b8b439cfcfdf8393da0ebb4675c8cb3b23d29a19aabe99dc5aca64fa1bfc3a1ba22509b06871",
    "windows_arm64.zip": "db5993910787c83ddb4b42b39c01d987b929f25bbf3b9a497090f2722ec96d140203c17ae8bbaceef2528195c31ebe8a52e043d25448e453b8e98153670eb9c8"}
HOECHSTENS = 60 << 20
WIN = sys.platform.startswith("win")
_ADRESSE = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}")


def paket() -> str:
    """Endung des passenden Pakets oder „“."""
    system = "windows" if WIN else "mac" if sys.platform == "darwin" else "linux" if sys.platform.startswith("linux") else "?"
    teil = {"amd64": "amd64", "x86_64": "amd64", "arm64": "arm64", "aarch64": "arm64"}.get(platform.machine().lower(), "?")
    n = f"{system}_{teil}." + ("zip" if system == "windows" else "tar.gz")
    return n if n in SUMMEN else ""


def standard_ordner() -> str:
    from tropfen.data.config import config_path
    return os.path.join(os.path.dirname(os.path.abspath(config_path())), "caddy")


def adresse_pruefen(text: str) -> str:
    """Eingabe → reine Adresse wie „sync.example.org“ (ohne https:// und Pfad); ValueError, wenn sie nicht stimmt."""
    a = re.sub(r"^https?://", "", (text or "").strip().lower()).split("/")[0].rstrip(".")
    try: a = a.encode("idna").decode("ascii")
    except UnicodeError: pass
    if not _ADRESSE.fullmatch(a): raise ValueError("Das ist keine Internet-Adresse. Gemeint ist zum Beispiel „sync.example.org“ – ohne https:// und ohne Schrägstrich.")
    return a


def _programm(ordner: str) -> str: return os.path.join(ordner, f"caddy-{VERSION}" + (".exe" if WIN else ""))


def da(ordner: str) -> str:
    p = _programm(ordner); return p if os.path.isfile(p) else ""


def holen(ordner: str, melden=lambda s: None) -> str:
    """Programm laden, prüfen und auspacken – Rückgabe: Pfad. Ist es schon da, passiert nichts."""
    if da(ordner): return da(ordner)
    p = paket()
    if not p: raise ValueError("Für diesen Rechner gibt es kein fertiges Caddy.")
    url = f"https://github.com/caddyserver/caddy/releases/download/v{VERSION}/caddy_{VERSION}_{p}"
    melden("Lade Caddy (etwa 18 MB) …")
    os.makedirs(ordner, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ordner) as tmp:
        z, h, n = os.path.join(tmp, "paket"), hashlib.sha512(), 0
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Tropfen"}), timeout=30) as r, open(z, "wb") as f:
            for st in iter(lambda: r.read(1 << 20), b""):
                n += len(st); h.update(st); f.write(st)
                if n > HOECHSTENS: raise ValueError("Caddy: Das Paket ist größer als erwartet.")
        if h.hexdigest() != SUMMEN[p]: raise ValueError("Caddy: Die Prüfsumme stimmt nicht – das Paket wurde nicht benutzt.")
        neu, name = os.path.join(tmp, "programm"), "caddy.exe" if WIN else "caddy"
        if p.endswith(".zip"):
            with zipfile.ZipFile(z) as zf, zf.open(name) as q, open(neu, "wb") as f: shutil.copyfileobj(q, f)
        else:
            with tarfile.open(z) as tf, tf.extractfile(name) as q, open(neu, "wb") as f: shutil.copyfileobj(q, f)
        if not WIN: os.chmod(neu, 0o755)
        os.replace(neu, _programm(ordner))
    return _programm(ordner)


class Caddy:
    """Läuft bis ende(). adresse_intern: nur für Prüfungen (eigenes, lokales Zertifikat)."""

    def __init__(self, programm: str, adresse: str, port: int, adresse_intern: str = ""):
        a = adresse_intern or adresse_pruefen(adresse); self.adresse = "https://" + a
        self.protokoll = tempfile.TemporaryFile()
        weg = os.path.dirname(programm)
        umgebung = dict(os.environ, XDG_DATA_HOME=os.path.join(weg, "daten"), XDG_CONFIG_HOME=os.path.join(weg, "daten"))      # Zertifikate neben das Programm
        befehl = [programm, "reverse-proxy", "--from", a, "--to", f"127.0.0.1:{int(port)}"]
        self.p = subprocess.Popen(befehl, cwd=weg, env=umgebung, stdin=subprocess.DEVNULL, stdout=self.protokoll, stderr=subprocess.STDOUT,
                                  **({"creationflags": 0x08000000} if WIN else {}))
        self._halter = _mitsterben(self.p)
        time.sleep(1.0)
        if self.p.poll() is not None: raise ValueError("Caddy ließ sich nicht starten: " + self.meldung())

    def laeuft(self) -> bool: return self.p.poll() is None

    def meldung(self) -> str:
        """Letzte Fehlerzeile von Caddy (JSON-Protokoll) oder „“."""
        import json
        self.protokoll.seek(0); letzte = ""
        for z in self.protokoll.read()[-200_000:].decode("utf-8", "replace").splitlines():
            try: d = json.loads(z)
            except ValueError:
                if z.startswith("Error"): letzte = z[:300]
                continue
            if isinstance(d, dict) and d.get("level") in ("error", "fatal"): letzte = str(d.get("error") or d.get("msg"))[:300]
        return letzte

    def ende(self):
        if self.laeuft():
            self.p.terminate()
            try: self.p.wait(5)
            except subprocess.TimeoutExpired: self.p.kill(); self.p.wait(5)
        self.protokoll.close(); self._halter = None


def _mitsterben(p):
    """Windows: Endet Tropfen (auch durch einen Absturz), endet Caddy mit. Rückgabe muss aufgehoben werden. Sonst: nichts nötig, ende() genügt."""
    if not WIN: return None
    try:
        import ctypes
        from ctypes import wintypes as w
        k = ctypes.WinDLL("kernel32", use_last_error=True)

        class Grenzen(ctypes.Structure):                      # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", w.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", w.DWORD),
                        ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD), ("io", ctypes.c_uint64 * 6), ("i", ctypes.c_size_t * 4)]
        k.CreateJobObjectW.restype = w.HANDLE; k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
        k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
        k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]; k.CloseHandle.argtypes = [w.HANDLE]
        job, g = k.CreateJobObjectW(None, None), Grenzen(flags=0x2000)                       # KILL_ON_JOB_CLOSE
        if not job or not k.SetInformationJobObject(job, 9, ctypes.byref(g), ctypes.sizeof(g)) or not k.AssignProcessToJobObject(job, int(p._handle)): return None

        class Halter:
            def __del__(self, zu=k.CloseHandle, h=job): zu(h)
        return Halter()
    except Exception: return None                             # nur Komfort
