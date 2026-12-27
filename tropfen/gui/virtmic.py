"""(3.8.5) „Als Spiel-Mikrofon“: ein virtuelles Mikrofon, damit Spiele/Discord Tropfen als Mikrofon wählen können.

   Windows: Tropfen selbst kann keinen Audiotreiber mitbringen (Windows lädt nur von Microsoft signierte Treiber).
   Darum lädt Tropfen auf Wunsch VB-CABLE (VB-Audio, Donationware) direkt vom Hersteller, prüft die digitale Signatur
   des Installers (muss gültig und von VB-Audio/Vincent Burel sein) und startet ihn mit Administratorrechten – die
   Windows-Rückfrage bestätigt der Benutzer, im Installer „Install Driver“. Danach: „Senden an“ = „CABLE Input“,
   im Spiel als Mikrofon „CABLE Output“.
   Linux (PulseAudio/PipeWire): ohne Treiber – ein virtueller Ausgang „Tropfen“ und eine Quelle „Tropfen-Mikrofon“
   werden per pactl angelegt (bis zum Neustart des Tonsystems).
   Android/macOS: nicht möglich bzw. nur mit Fremdsoftware (macOS: BlackHole) – es gibt einen Hinweis."""
import os, platform, re, subprocess, sys, tempfile, threading, urllib.request, zipfile

VENDOR_PAGE = "https://vb-audio.com/Cable/"
PACK_URLS = ("https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack46.zip",
             "https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack45.zip",
             "https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack43.zip")
MAX_ZIP = 20 << 20                       # das Paket hat ≈ 1,3 MB – alles Größere ist nicht das Paket
SIGNER = re.compile(r'(?:^|,\s*)(?:CN|O)="?(?:vincent burel|vb-audio)\b', re.I)      # Inhaber des Zertifikats, nicht irgendwo im Text
DONATION = "VB-CABLE ist Donationware von VB-Audio (vb-audio.com) – Beteiligungen sind willkommen."
LINUX_SINK = "Tropfen"
LINUX_SOURCE = "Tropfen-Mikrofon"


def platform_kind() -> str:
    if os.environ.get("TROPFEN_APP_DIR") or hasattr(sys, "getandroidapilevel"): return "android"
    if sys.platform.startswith("win"): return "windows"
    if sys.platform == "darwin": return "mac"
    return "linux"


def pick_setup(names, machine: str = None):
    """Passenden Installer aus dem Paket wählen: x64 bzw. ARM64, sonst 32 Bit."""
    m = (machine or platform.machine() or "").lower()
    exes = [n for n in names if n.lower().endswith(".exe") and "setup" in os.path.basename(n).lower()]
    if not exes: return None
    def has(n, *keys): return any(k in os.path.basename(n).lower() for k in keys)
    if "arm" in m:
        for n in exes:
            if has(n, "arm64", "arm"): return n
    if m.endswith("64") or "amd64" in m or "x86_64" in m:
        for n in exes:
            if has(n, "x64", "64") and not has(n, "arm"): return n
    plain = [n for n in exes if not has(n, "x64", "arm", "64")]
    return plain[0] if plain else exes[0]


def download_pack(dest_dir: str, urls=PACK_URLS, opener=None) -> str:
    """Paket vom Hersteller laden und prüfen (Zip, Größe). Rückgabe: Pfad der Zip-Datei."""
    os.makedirs(dest_dir, exist_ok=True)
    opener = opener or urllib.request.urlopen
    last = None
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Tropfen"})
            with opener(req, timeout=40) as r:
                data = r.read(MAX_ZIP + 1)
            if len(data) > MAX_ZIP: raise ValueError("Datei zu groß")
            path = os.path.join(dest_dir, os.path.basename(url))
            with open(path, "wb") as f: f.write(data)
            with zipfile.ZipFile(path) as z:
                if z.testzip() is not None: raise ValueError("Zip beschädigt")
            return path
        except Exception as e:              # nächste Adresse versuchen
            last = e
    raise RuntimeError(f"VB-CABLE ließ sich nicht laden ({last}). Bitte die Herstellerseite öffnen: {VENDOR_PAGE}")


def extract_setup(zip_path: str, dest_dir: str, machine: str = None) -> str:
    """Paket sicher entpacken (keine Pfade außerhalb von dest_dir) und den Installer zurückgeben."""
    os.makedirs(dest_dir, exist_ok=True)
    root = os.path.realpath(dest_dir)
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            target = os.path.realpath(os.path.join(root, info.filename))
            if not (target == root or target.startswith(root + os.sep)):
                raise ValueError("unsicherer Pfad im Paket")
        if sum(i.file_size for i in z.infolist()) > 8 * MAX_ZIP: raise ValueError("Datei zu groß")
        z.extractall(root)
        names = z.namelist()
    exe = pick_setup(names, machine)
    if exe is None: raise RuntimeError("Im Paket ist kein Installer (…Setup….exe).")
    return os.path.join(root, exe)


def check_signature(exe: str, runner=None):
    """Windows: Authenticode-Signatur prüfen. Rückgabe (ok, Text)."""
    runner = runner or subprocess.run
    ps = ("$s = Get-AuthenticodeSignature -LiteralPath $env:TROPFEN_EXE; "
          "Write-Output $s.Status; Write-Output $s.SignerCertificate.Subject")
    try:
        r = runner(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True,
                   timeout=60, env=dict(os.environ, TROPFEN_EXE=exe),
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:
        return False, f"Signatur nicht prüfbar ({e})"
    lines = [x.strip() for x in (r.stdout or "").splitlines() if x.strip()]
    status = lines[0] if lines else "?"
    subject = lines[1] if len(lines) > 1 else ""
    ok = status.lower() == "valid" and bool(SIGNER.search(subject))
    return ok, f"Signatur: {status}, {subject or 'kein Zertifikat'}"


def run_elevated(exe: str):
    """Installer mit Administratorrechten starten (Windows fragt nach). Rückgabe: True = gestartet."""
    import ctypes
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, None, os.path.dirname(exe), 1)
    return int(rc) > 32


def install_windows(work_dir: str, status=None) -> str:
    """Laden -> entpacken -> Signatur prüfen -> Installer starten. Läuft im Hintergrund-Thread; status(text)."""
    say = status or (lambda t: None)
    say("Lade VB-CABLE vom Hersteller …")
    z = download_pack(work_dir)
    say("Entpacke und prüfe die Signatur …")
    exe = extract_setup(z, os.path.join(work_dir, "vbcable"))
    ok, sig = check_signature(exe)
    if not ok:
        raise RuntimeError(f"Der Installer hat keine gültige Signatur von VB-Audio – nicht gestartet. {sig}")
    say("Starte den Installer (Windows fragt nach Administratorrechten; dort „Install Driver“) …")
    if not run_elevated(exe):
        raise RuntimeError("Der Installer wurde nicht gestartet (Administrator-Rückfrage abgelehnt?).")
    return sig


def install_linux(runner=None) -> str:
    """PulseAudio/PipeWire: virtuellen Ausgang + Mikrofon-Quelle anlegen (ohne Treiber)."""
    runner = runner or subprocess.run
    cmds = [["pactl", "load-module", "module-null-sink", f"sink_name={LINUX_SINK}",
             f"sink_properties=device.description={LINUX_SINK}"],
            ["pactl", "load-module", "module-remap-source", f"master={LINUX_SINK}.monitor",
             f"source_name={LINUX_SOURCE}", f"source_properties=device.description={LINUX_SOURCE}"]]
    for c in cmds:
        r = runner(c, capture_output=True, text=True, timeout=20)
        if r.returncode != 0:
            raise RuntimeError(f"pactl: {(r.stderr or r.stdout or '').strip()[:200]} (PulseAudio/PipeWire nötig)")
    return f"Virtueller Ausgang „{LINUX_SINK}“ und Mikrofon „{LINUX_SOURCE}“ angelegt."


def start_install(work_dir: str, done, status=None, kind: str = None):
    """Im Hintergrund installieren; done(text, fehler) – aus dem Hintergrund-Thread (Aufrufer reicht in die GUI)."""
    kind = kind or platform_kind()

    def work():
        try:
            if kind == "windows": done(install_windows(work_dir, status), None)
            elif kind == "linux": done(install_linux(), None)
            else: done(None, RuntimeError("Auf diesem System kann Tropfen kein virtuelles Mikrofon anlegen."))
        except Exception as e:
            done(None, e)
    th = threading.Thread(target=work, name="Tropfen-Spielmikrofon", daemon=True)
    th.start()
    return th


def default_work_dir() -> str:
    try:
        from tropfen.data.config import config_dir
        return os.path.join(config_dir(), "treiber")
    except Exception:
        return os.path.join(tempfile.gettempdir(), "tropfen-treiber")
