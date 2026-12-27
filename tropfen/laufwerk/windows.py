"""Windows-Anbindung für Tropfen-Laufwerke: nur eingebaute Windows-Teile (PowerShell-Speicher- und iSCSI-Befehle,
DeviceIoControl). Braucht Administratorrechte (wie BitLocker auch).

Was hier passiert:
  • Datenträger, Partitionen, Laufwerke und BitLocker-Zustand auslesen
  • iSCSI-Dienst starten, Tropfen-Platte verbinden/trennen (Initiator → unser Ziel auf 127.0.0.1)
  • Laufwerksbuchstaben setzen, neu formatieren
  • ohne Datenverlust umwandeln: Dateisystem um 32 MiB verkleinern (Resize-Partition), Partition wieder auf die
    alte Größe bringen (IOCTL_DISK_GROW_PARTITION), Laufwerk sperren/abmelden, Partitionstyp „Tropfen“ setzen
  • BitLocker-Assistent für „BitLocker auf dem Tropfen-Laufwerk“ öffnen
Alle Werte gehen über Umgebungsvariablen in PowerShell (nie in den Befehlstext) – kein Einschleusen möglich."""
import json, os, struct, subprocess, sys, time, uuid as _uuid

from tropfen.laufwerk import kopf as K

MiB = 1 << 20
WIN = sys.platform.startswith("win")
CREATE_NO_WINDOW = 0x08000000


class WinFehler(RuntimeError):
    pass


class ZielWeg(WinFehler):
    """(3.9.7) Das gewählte Laufwerk ist nicht mehr da oder nicht mehr dasselbe – dann wird nichts angefasst."""


class Angefangen(WinFehler):
    """(3.9.7) Danach ging etwas schief, aber es ist schon ein Tropfen-Laufwerk: Es steht in der Liste (eintrag) und macht beim Entsperren dort
       weiter. Den Wiederherstellungsschlüssel muss das Fenster trotz des Fehlers zeigen."""
    def __init__(self, text: str, eintrag=None):
        super().__init__(text)
        self.eintrag = eintrag


class LaufwerkBenutzt(WinFehler):
    """(3.9.7) Das Laufwerk ließ sich nicht exklusiv sperren – irgendein Programm (oft der Explorer, der Virenscanner
       oder ein Programm, das von dort läuft) hat dort noch etwas offen. pfad: das Laufwerk (z. B. „D:“)."""
    def __init__(self, msg: str, pfad: str = ""):
        super().__init__(msg)
        self.pfad = pfad


def arbeitsordner_sichern():
    """(3.9.7) Tropfen selbst darf auf dem Laufwerk, das es sperren will, nichts offen halten. Der Arbeitsordner des
       Prozesses ist ein offener Griff: läuft Tropfen z. B. nach einem Rechtsklick auf D: oder nach einem Dateidialog
       mit D:\\… als Arbeitsordner, scheitert FSCTL_LOCK_VOLUME auf D: JEDES Mal. Darum vorher in den Windows-Ordner
       wechseln (liegt immer auf dem Systemlaufwerk, das Tropfen nie sperrt). Tropfen braucht seinen Arbeitsordner nicht."""
    if not WIN:
        return
    try:
        os.chdir(os.environ.get("SystemRoot") or "C:\\Windows")
    except OSError:
        pass


# ======================================================================================================
# Rechte
# ======================================================================================================
def ist_admin() -> bool:
    if not WIN:
        return hasattr(os, "geteuid") and os.geteuid() == 0
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def als_admin_starten(args: list) -> bool:
    """Startet Tropfen mit Administratorrechten (Windows fragt per Benutzerkontensteuerung). True = gestartet."""
    import ctypes
    exe = sys.executable
    if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
        exe = exe[:-10] + "pythonw.exe"
    if getattr(sys, "frozen", False):
        params = subprocess.list2cmdline(list(args))
    else:
        params = subprocess.list2cmdline(["-m", "tropfen"] + list(args))
    cwd = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    r = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, params, cwd, 1)
    return int(r) > 32


# ======================================================================================================
# PowerShell
# ======================================================================================================
def ps_voll(script: str) -> str:
    """Das Skript so, wie PowerShell es bekommt (auch für die Windows-Prüfung in CI: tools/ps_skripte.py)."""
    return ("$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; "
            "[Console]::OutputEncoding=[Text.Encoding]::UTF8\ntry {\n" + script +
            "\n} catch { [Console]::Error.WriteLine($_.Exception.Message); exit 1 }\nexit 0")


# Das Skript steht im Klartext in der Befehlszeile. Als „-EncodedCommand“ mit „Bypass“ sah es für Virenscanner aus wie Schadsoftware, die
# etwas verbirgt (24.12.2026: Windows Defender hat Tropfen mitten im Verschlüsseln beendet).
PS_START = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned", "-Command"]
PS_MAX = 30000                                             # Windows erlaubt 32 767 Zeichen je Befehlszeile


def ps(script: str, env: dict = None, timeout: int = 180) -> str:
    """Führt ein PowerShell-Skript aus. Werte nur über env (als $env:NAME lesen). Fehler → WinFehler mit Text."""
    e = dict(os.environ)
    for k, v in (env or {}).items():
        e[k] = str(v)
    voll = ps_voll(script)
    if len(subprocess.list2cmdline([voll])) > PS_MAX: raise WinFehler("PowerShell-Skript zu lang")
    r = subprocess.run(PS_START + [voll], stdin=subprocess.DEVNULL, capture_output=True, env=e, timeout=timeout,
                       creationflags=CREATE_NO_WINDOW if WIN else 0)
    out = r.stdout.decode("utf-8", "replace")
    if r.returncode != 0:
        msg = r.stderr.decode("utf-8", "replace").strip() or out.strip() or f"PowerShell-Fehler {r.returncode}"
        msg = msg.splitlines()[-1] if len(msg) > 600 else msg
        raise WinFehler(MELDUNGEN.get(msg.strip(), msg))
    return out


def _m(text: str) -> str:
    """Markiert Klartext-Meldungen für die Sprachdateien (tools/i18n_extract.py sammelt _m(…))."""
    return text


# Kennungen, die die PowerShell-Skripte werfen (nur ASCII: PowerShell hält „“ für Anführungszeichen) → Klartext
MELDUNGEN = {
    "MSISCSI_DEAKTIVIERT": _m("Der Windows-Dienst „Microsoft iSCSI-Initiator-Dienst“ ist ausgeschaltet (deaktiviert). Tropfen "
                           "braucht ihn zum Einbinden: Windows-Taste → „Dienste“ → Doppelklick auf „Microsoft "
                           "iSCSI-Initiator-Dienst“ → Starttyp „Manuell“ → OK. Danach nochmal versuchen."),
    "MSISCSI_FEHLT": _m("Auf diesem PC fehlt der iSCSI-Initiator von Windows (Dienst MSiSCSI) – ohne ihn kann Tropfen "
                        "keine Laufwerke einbinden."),
    "ZIEL_WEG": _m("Das gewählte Laufwerk ist nicht mehr da oder hat sich seit dem Auswählen geändert. Tropfen hat nichts angefasst. Bitte "
                   "„Liste neu einlesen“ und noch einmal auswählen."),
}
# startet den iSCSI-Dienst von Windows (wenn nötig) oder wirft eine Kennung aus MELDUNGEN
_DIENST = r"""
$s = Get-Service MSiSCSI -ErrorAction SilentlyContinue
if (-not $s) { throw 'MSISCSI_FEHLT' }
if ([string]$s.StartType -eq 'Disabled') { throw 'MSISCSI_DEAKTIVIERT' }
if ($s.Status -ne 'Running') { Start-Service MSiSCSI; Start-Sleep -Milliseconds 800 }
"""


def ps_json(script: str, env: dict = None, timeout: int = 180):
    out = ps(script, env, timeout).strip()
    starts = [i for i in (out.find("{"), out.find("[")) if i >= 0]
    if not starts:
        return None
    try:
        return json.loads(out[min(starts):])
    except ValueError as e:
        raise WinFehler(f"Antwort von PowerShell nicht lesbar: {out[:200]}") from e


def _liste(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def _l(v) -> str:
    """Laufwerksbuchstabe aus PowerShell (char, '\\x00' = keiner)."""
    s = str(v or "").replace("\x00", "").strip()
    return s[:1].upper() if s and s[0].isalpha() else ""


# ======================================================================================================
# Bestandsaufnahme
# ======================================================================================================
_INVENTAR = r"""
$disks = @(Get-Disk | ForEach-Object { [pscustomobject]@{ Number=$_.Number; Name=[string]$_.FriendlyName;
  Serial=([string]$_.SerialNumber).Trim(); Bus=[string]$_.BusType; Stil=[string]$_.PartitionStyle; Size=[int64]$_.Size;
  LBS=[int]$_.LogicalSectorSize; PBS=[int]$_.PhysicalSectorSize; IsBoot=[bool]$_.IsBoot; IsSystem=[bool]$_.IsSystem;
  Offline=[bool]$_.IsOffline; ReadOnly=[bool]$_.IsReadOnly; Uid=([string]$_.UniqueId).Trim(); Guid=[string]$_.Guid;
  Sig=[string]$_.Signature } })
$parts = @(Get-Partition | ForEach-Object { [pscustomobject]@{ Disk=$_.DiskNumber; Nr=$_.PartitionNumber;
  Offset=[int64]$_.Offset; Size=[int64]$_.Size; Letter=[string]$_.DriveLetter; Gpt=[string]$_.GptType;
  Mbr=[int]$_.MbrType; IsBoot=[bool]$_.IsBoot; IsSystem=[bool]$_.IsSystem; Typ=[string]$_.Type; Guid=[string]$_.Guid;
  Pfade=@($_.AccessPaths | ForEach-Object { [string]$_ }) } })
$vols = @(Get-Volume | ForEach-Object { [pscustomobject]@{ Letter=[string]$_.DriveLetter; FS=[string]$_.FileSystem;
  Label=[string]$_.FileSystemLabel; Size=[int64]$_.Size; Frei=[int64]$_.SizeRemaining; Pfad=[string]$_.Path;
  Art=[string]$_.DriveType } })
$bl = @()
try {
  $bl = @(Get-CimInstance -Namespace root/cimv2/Security/MicrosoftVolumeEncryption -ClassName Win32_EncryptableVolume |
    ForEach-Object { $c = $_ | Invoke-CimMethod -MethodName GetConversionStatus; $l = $_ | Invoke-CimMethod -MethodName GetLockStatus;
      [pscustomobject]@{ Pfad=[string]$_.DeviceID; Letter=[string]$_.DriveLetter; Schutz=[int]$_.ProtectionStatus;
        Umw=[int]$c.ConversionStatus; Prozent=[int]$c.EncryptionPercentage; Gesperrt=[int]$l.LockStatus } })
} catch {}
$bitlocker = [bool](Get-Command Get-BitLockerVolume -ErrorAction SilentlyContinue)
$page = @(Get-CimInstance Win32_PageFileUsage -ErrorAction SilentlyContinue | ForEach-Object { [string]$_.Name })
$svc = Get-Service MSiSCSI -ErrorAction SilentlyContinue
$iscsi = if (-not $svc) { 'Missing' } elseif ([string]$svc.StartType -eq 'Disabled') { 'Disabled' } else { [string]$svc.Status }
[pscustomobject]@{disks=$disks; parts=$parts; vols=$vols; bl=$bl; bitlocker=$bitlocker; page=$page; iscsi=$iscsi; sysdrive=$env:SystemDrive} |
  ConvertTo-Json -Depth 5 -Compress
"""


def inventar() -> dict:
    """Alle Datenträger mit Partitionen, Dateisystem, BitLocker- und Tropfen-Erkennung."""
    d = ps_json(_INVENTAR) or {}
    vols = {v["Pfad"].lower(): v for v in _liste(d.get("vols")) if v.get("Pfad")}
    bl = {b["Pfad"].lower(): b for b in _liste(d.get("bl")) if b.get("Pfad")}
    sysl = _l(d.get("sysdrive", "C"))
    ausgelagert = {_l(x) for x in _liste(d.get("page"))}
    disks = []
    for dk in _liste(d.get("disks")):
        dk["Teile"] = []
        disks.append(dk)
    by_nr = {dk["Number"]: dk for dk in disks}
    for p in _liste(d.get("parts")):
        p["Letter"] = _l(p.get("Letter"))
        vpath = next((x for x in _liste(p.get("Pfade")) if x.lower().startswith("\\\\?\\volume")), "")
        v = vols.get(vpath.lower(), {})
        b = bl.get(vpath.lower())
        p["FS"], p["Label"], p["Frei"], p["VolPfad"] = v.get("FS", ""), v.get("Label", ""), v.get("Frei", 0), vpath
        p["BitLocker"] = None if not b else {"an": b["Umw"] != 0 or b["Schutz"] == 1, "gesperrt": b["Gesperrt"] == 1,
                                             "prozent": b["Prozent"], "schutz": b["Schutz"]}
        gpt = (p.get("Gpt") or "").strip("{}").lower()
        p["Tropfen"] = gpt == K.GPT_TROPFEN or p.get("Mbr") == K.MBR_TROPFEN
        p["System"] = bool(p.get("IsBoot") or p.get("IsSystem") or (p["Letter"] and p["Letter"] == sysl))
        p["Auslagerung"] = bool(p["Letter"]) and p["Letter"] in ausgelagert
        if p.get("Disk") in by_nr:
            by_nr[p["Disk"]]["Teile"].append(p)
    return {"disks": disks, "bitlocker": bool(d.get("bitlocker")), "iscsi": d.get("iscsi", ""), "sys": sysl}


def kennung(dk: dict, p: dict = None) -> dict:
    """Woran Tropfen genau dieses Laufwerk wiedererkennt – für die Auswahl und gleich noch einmal vor dem ersten Schreiben. Die Nummer des
       Datenträgers gehört nicht dazu: Windows vergibt sie neu, sobald eine Platte dazukommt oder verschwindet. p None = der ganze Datenträger."""
    teil = lambda x: (int(x.get("Offset") or 0), int(x.get("Size") or 0), (x.get("Guid") or "").lower(), (x.get("VolPfad") or "").lower(),
                      (x.get("Letter") or "").upper())
    return {"platte": (dk.get("Uid") or "", dk.get("Serial") or "", dk.get("Name") or "", int(dk.get("Size") or 0),
                       (dk.get("Guid") or "").lower(), str(dk.get("Sig") or "")),
            "teil": teil(p) if p is not None else None,
            "teile": sorted(teil(x) for x in dk.get("Teile") or []) if p is None else None}


def finden(ken: dict, inv: dict) -> tuple:
    """(Datenträger, Partition) zu einer kennung() im frisch gelesenen Bestand. Passt nicht genau eines: ZielWeg, nichts wird angefasst."""
    da = [(dk, p) for dk in inv["disks"] for p in ([None] if ken["teil"] is None else dk["Teile"]) if kennung(dk, p) == ken]
    if len(da) != 1:
        raise ZielWeg("Das gewählte Laufwerk ist nicht mehr da oder hat sich seit dem Auswählen geändert. Tropfen hat nichts angefasst. Bitte "
                      "„Liste neu einlesen“ und noch einmal auswählen.")
    return da[0]


def eigene_laufwerke() -> set:
    """Buchstaben, von denen Tropfen gerade selbst läuft (Programm, Python, Einstellungen, Zwischendateien): Verschwindet so ein Laufwerk
       mitten in der Arbeit, stürzt Tropfen dabei ab."""
    from tropfen.data.config import config_dir
    import tempfile
    return {p[0].upper() for p in (sys.executable, os.path.abspath(__file__), config_dir(), tempfile.gettempdir()) if p[1:2] == ":"}


def ziele(inv: dict, art: str, eintraege=(), eigene: set = None) -> list:
    """Alles, was der PC für „umwandeln“, „partition“ oder „datentraeger“ zur Auswahl hat – auch, was nicht geht, dann mit Grund. Sortiert nach
       Buchstaben. Je Zeile: id, ken (kennung), disk, teil (None = ganzer Datenträger), lw („Y:“, leer = keiner), name, groesse, belegt, platte,
       kurz und grund (beide "" = geht), container (eine Container-Datei darauf ginge), tropfen (ist schon eins)."""
    import hashlib
    eigene = eigene_laufwerke() if eigene is None else eigene
    virtuell = {e.vdisk for e in eintraege if e.eingebunden and e.vdisk is not None} | \
               {d["Number"] for d in inv["disks"] if (d.get("Name") or "").startswith("TROPFEN ")}       # (iscsi.py meldet diesen Namen)
    offen = {(e.disk, e.part): e.name for e in eintraege if e.eingebunden and e.quelle == "partition"}
    drin = {_l(e.pfad): e.name for e in eintraege if e.eingebunden and e.quelle == "container" and e.pfad[1:2] == ":"}
    out = []

    def zeile(ken, warum, **z):
        out.append(dict(z, ken=ken, kurz=warum[0], grund=warum[1], id="z" + hashlib.sha256(repr(ken).encode()).hexdigest()[:16]))
    geht = ("", "")
    selbst = _m("nein, Tropfen selbst"), _m("von hier läuft Tropfen selbst")
    zu = lambda name: (_m("nein, benutzt"), _m("hier liegt der offene Container „{0}“ – erst sperren").replace("{0}", name))
    for d in inv["disks"]:
        teile = [p for p in d["Teile"] if p.get("Letter") or p.get("Typ") not in ("Reserved", "Recovery", "System", "Unknown")]
        platte = _m("{0} (Datenträger {1})").replace("{0}", d.get("Name") or "?").replace("{1}", str(d["Number"]))
        if art == "datentraeger":
            if d["Number"] in virtuell: continue
            buchstaben = [p["Letter"] for p in teile if p.get("Letter")]
            auf, dort = next((n for (nr, _p), n in offen.items() if nr == d["Number"]), ""), next((drin[b] for b in buchstaben if b in drin), "")
            if d.get("IsBoot") or d.get("IsSystem") or any(p.get("System") for p in d["Teile"]): warum = _m("nein, Windows"), _m("darauf ist Windows")
            elif auf: warum = _m("nein, benutzt"), _m("darauf ist das Tropfen-Laufwerk „{0}“ offen – erst sperren").replace("{0}", auf)
            else: warum = zu(dort) if dort else selbst if eigene & set(buchstaben) else geht
            zeile(kennung(d), warum, disk=d, teil=None, lw=", ".join(b + ":" for b in sorted(buchstaben)), platte=platte, groesse=int(d["Size"]),
                  name=", ".join(p["Label"] for p in teile if p.get("Label")), container=False, tropfen=False,
                  belegt=sum(int(p["Size"]) - int(p.get("Frei") or 0) for p in teile if p.get("FS")))
            continue
        for p in teile:
            lw, fs, bl = p.get("Letter") or "", p.get("FS") or "", (p.get("BitLocker") or {}).get("an")
            tropfen, container = bool(p.get("Tropfen")) or d["Number"] in virtuell, bool(lw and fs)
            if tropfen:
                if not lw: continue                                    # gesperrt: steht in der Liste des Hauptfensters
                warum, container = (_m("schon Tropfen"), _m("ist schon ein Tropfen-Laufwerk")), False
            elif p.get("System"): warum = _m("nein, Windows"), _m("Windows-Laufwerk – das kann nur BitLocker ganz verschlüsseln")
            elif lw in eigene: warum = selbst
            elif lw in drin: warum = zu(drin[lw])
            elif p.get("Auslagerung"): warum = _m("nein, Windows"), _m("hier liegt die Auslagerungsdatei von Windows")
            elif d.get("Offline") or d.get("ReadOnly"): warum, container = (_m("nein, gesperrt"), _m("schreibgeschützt oder in Windows ausgeschaltet")), False
            elif art == "umwandeln" and bl: warum = _m("nein, BitLocker"), _m("mit BitLocker verschlüsselt")
            elif art == "umwandeln" and not fs: warum = _m("nein, leer"), _m("ohne Dateisystem – dafür „Partition neu einrichten“ nehmen")
            elif art == "umwandeln" and fs.upper() != "NTFS":
                warum = _m("nein, {0}").replace("{0}", fs), _m("Dateisystem {0} – ohne Löschen geht es nur mit NTFS").replace("{0}", fs)
            elif int(p["Size"]) < 2 * K.META + K.MIN_DATA: warum, container = (_m("nein, zu klein"), _m("zu klein")), False
            else: warum = geht
            zeile(kennung(d, p), warum, disk=d, teil=p, lw=lw and lw + ":", name=p.get("Label") or "", platte=platte, groesse=int(p["Size"]),
                  belegt=int(p["Size"]) - int(p.get("Frei") or 0) if fs else 0, container=container, tropfen=tropfen)
    return sorted(out, key=lambda z: (not z["lw"], z["lw"], z["disk"]["Number"], (z["teil"] or {}).get("Offset", 0)))


# ======================================================================================================
# Rohzugriff (DeviceIoControl)
# ======================================================================================================
IOCTL_STORAGE_GET_DEVICE_NUMBER = 0x002D1080
IOCTL_DISK_GET_PARTITION_INFO_EX = 0x00070048
IOCTL_DISK_SET_PARTITION_INFO_EX = 0x0007C04C
IOCTL_DISK_GROW_PARTITION = 0x0007C0D0
IOCTL_DISK_UPDATE_PROPERTIES = 0x00070140
FSCTL_LOCK_VOLUME = 0x00090018
FSCTL_UNLOCK_VOLUME = 0x0009001C
FSCTL_DISMOUNT_VOLUME = 0x00090020
FSCTL_EXTEND_VOLUME = 0x000900F0
FSCTL_ALLOW_EXTENDED_DASD_IO = 0x00090083
FSCTL_GET_NTFS_VOLUME_DATA = 0x00090064
FSCTL_GET_VOLUME_BITMAP = 0x0009006F
FSCTL_IS_VOLUME_DIRTY = 0x00090078


def disk_pfad(nr: int) -> str:
    return f"\\\\.\\PhysicalDrive{int(nr)}"


def part_pfad(disk: int, part: int) -> str:
    return f"\\\\?\\GLOBALROOT\\Device\\Harddisk{int(disk)}\\Partition{int(part)}"


class Gesperrt:
    """Ein Laufwerk exklusiv sperren und abmelden (Windows lässt dann niemanden sonst darauf zugreifen).

       erzwingen=True wie „chkdsk /X“: geht die Sperre nicht, meldet Windows das Laufwerk trotzdem ab – damit werden
       alle fremden Griffe ungültig – und DANACH wird nochmal gesperrt (das gelingt dann fast immer). Ungespeicherte
       Änderungen in Programmen, die dort gerade Dateien offen haben, gehen dabei verloren.
       muss_sperren=True (Umwandeln OHNE Datenverlust): ohne echte exklusive Sperre nie weitermachen – sonst könnte
       Windows das Laufwerk mitten in der Umwandlung wieder einhängen. Und es soll wirklich alles auf der Platte stehen: Beim
       Sperren schreibt Windows es weg – aber nur, wenn das Laufwerk da noch eingehängt war (siehe _uebernehmen)."""

    def __init__(self, pfad: str, erzwingen: bool = False, muss_sperren: bool = False):
        from tropfen.laufwerk import traeger as T
        self.T = T
        self.muss_sperren = muss_sperren
        p = pfad.rstrip("\\")
        anzeige = p if len(p) == 2 and p[1] == ":" else pfad
        if len(p) == 2 and p[1] == ":":
            p = "\\\\.\\" + p
        arbeitsordner_sichern()                # (3.9.7) nie selbst der Grund für „wird benutzt“ sein
        self.h = T.win_open(p, write=True)
        self.gesperrt = False
        self.erzwungen = False
        self.versuche = 0
        self._sperren(48)                      # bis 12 s: Virenscanner/Indexer lassen Dateien meist bald los
        if not self.gesperrt and not erzwingen:
            T.k32.CloseHandle(self.h)
            self.h = None
            raise LaufwerkBenutzt("Das Laufwerk wird gerade benutzt (offene Dateien oder Fenster). Bitte Programme, "
                                  "Explorer-Fenster usw. auf diesem Laufwerk schließen und nochmal versuchen.", anzeige)
        try:
            T.ioctl(self.h, FSCTL_DISMOUNT_VOLUME)
            if not self.gesperrt:
                self._uebernehmen(p)
        except OSError:
            self.close()                       # Sperre nie offen liegen lassen
            raise
        if not self.gesperrt and muss_sperren:
            self.close()
            raise LaufwerkBenutzt("Das Laufwerk ließ sich auch nach dem Abmelden nicht exklusiv sperren – ein "
                                  "Programm öffnet es sofort wieder (z. B. ein Programm, das von diesem Laufwerk "
                                  "läuft). Bitte dieses Programm beenden und nochmal versuchen.", anzeige)

    def _uebernehmen(self, p: str):
        """(3.9.7) Erzwungen abgemeldet: Fremde Griffe sind jetzt ungültig, also noch einmal sperren. Zuerst mit einem neuen Griff:
           Windows hängt das Laufwerk dafür frisch ein (und holt aus seinem Protokoll nach, was durch das Abmelden fehlte), wir sind der
           Erste darauf, und beim Sperren kommt alles auf die Platte. Ist ein Programm schneller, bleibt der Griff von eben: gleich nach
           dem Abmelden sperrt er meist auch (manche Fassungen, z. B. Server 2025, zählen aber alte offene Dateien weiter mit)."""
        T = self.T
        self.erzwungen = True
        for runde in range(20):
            T.k32.CloseHandle(self.h)
            self.h = None
            self.h = T.win_open(p, write=True)
            self._sperren(1)
            T.ioctl(self.h, FSCTL_DISMOUNT_VOLUME)       # gesperrt: Windows vergisst, was es davon noch im Speicher hat
            if self.gesperrt:
                return
            self._sperren(1)
            if self.gesperrt and (not self.muss_sperren or runde >= 9):
                return
            self.gesperrt = False                        # lieber noch einmal mit frisch eingehängtem Laufwerk (der Griff geht gleich zu)

    def _sperren(self, n: int):
        for _ in range(n):
            self.versuche += 1
            try:
                self.T.ioctl(self.h, FSCTL_LOCK_VOLUME)
                self.gesperrt = True
                return
            except OSError:
                time.sleep(0.25)

    def dasd(self) -> bool:
        """Zugriff auf die GANZE Partition über diesen Griff erlauben (auch hinter dem Ende des Dateisystems)."""
        try:
            self.T.ioctl(self.h, FSCTL_ALLOW_EXTENDED_DASD_IO)
            return True
        except OSError:
            return False

    def close(self):
        if self.h is not None:
            try:
                if self.gesperrt:
                    self.T.ioctl(self.h, FSCTL_UNLOCK_VOLUME)
            except OSError:
                pass
            self.T.k32.CloseHandle(self.h)
            self.h = None


def geraet_von(h) -> tuple:
    """(Datenträger, Partition), auf die dieser offene Griff wirklich zeigt – fragt den Treiber, nicht eine Liste von vorhin."""
    from tropfen.laufwerk import traeger as T
    _art, disk, part = struct.unpack_from("<III", T.ioctl(h, IOCTL_STORAGE_GET_DEVICE_NUMBER, outlen=12), 0)
    return disk, part


def partition_info(disk: int, part: int) -> dict:
    from tropfen.laufwerk import traeger as T
    h = T.win_open(part_pfad(disk, part), write=False)
    try:
        b = T.ioctl(h, IOCTL_DISK_GET_PARTITION_INFO_EX, outlen=144)
    finally:
        T.k32.CloseHandle(h)
    style, = struct.unpack_from("<I", b, 0)
    off, length, nr = struct.unpack_from("<qqI", b, 8)
    out = {"stil": ("MBR", "GPT", "RAW")[style] if style < 3 else str(style), "offset": off, "laenge": length, "nr": nr}
    if style == 0:
        out["typ"] = b[32]
    elif style == 1:
        out["typ"] = str(_uuid.UUID(bytes_le=bytes(b[32:48])))
        out["id"] = str(_uuid.UUID(bytes_le=bytes(b[48:64])))
        out["attr"] = struct.unpack_from("<Q", b, 64)[0]
        out["name"] = bytes(b[72:144]).decode("utf-16-le", "replace").rstrip("\x00")
    return out


GPT_ATTR_HIDDEN = 0x4000000000000000        # Bereitstellungs-Manager übersieht die Partition (keine Volume-GUID)
GPT_ATTR_NO_LETTER = 0x8000000000000000     # kein Laufwerksbuchstabe von selbst


def partition_typ_setzen(disk: int, part: int, typ, alt: dict = None, attr: int = None) -> dict:
    """Partitionstyp ändern (GPT: GUID-Text, MBR: Zahl), bei GPT auf Wunsch auch die Attribute. ID und Name bleiben.
       Gibt die alten Werte zurück (alt: vorher gelesene Werte, wichtig bei Wiederholung). Danach wird geprüft."""
    from tropfen.laufwerk import traeger as T
    alt = alt or partition_info(disk, part)
    buf = bytearray(120)
    if alt["stil"] == "GPT":
        struct.pack_into("<I", buf, 0, 1)
        buf[8:24] = _uuid.UUID(str(typ)).bytes_le
        buf[24:40] = _uuid.UUID(alt["id"]).bytes_le
        struct.pack_into("<Q", buf, 40, alt["attr"] if attr is None else int(attr))
        buf[48:120] = alt["name"].encode("utf-16-le")[:72].ljust(72, b"\x00")
    elif alt["stil"] == "MBR":
        struct.pack_into("<I", buf, 0, 0)
        buf[8] = int(typ) & 0xFF
    else:
        raise WinFehler("Unbekannte Partitionsart")
    h = T.win_open(part_pfad(disk, part), write=True)
    try:
        T.ioctl(h, IOCTL_DISK_SET_PARTITION_INFO_EX, bytes(buf))
    finally:
        T.k32.CloseHandle(h)
    _update_disk(disk)
    neu = partition_info(disk, part)
    want = str(typ).lower() if alt["stil"] == "GPT" else int(typ)
    if (neu["typ"].lower() if alt["stil"] == "GPT" else neu["typ"]) != want or neu["offset"] != alt["offset"] \
            or neu["laenge"] != alt["laenge"]:
        raise WinFehler("Partitionstyp konnte nicht sicher geändert werden")
    return alt


def tropfen_typ(disk: int, part: int, alt: dict = None) -> dict:
    """Partition als Tropfen-Laufwerk kennzeichnen: Typ „Tropfen“ und (GPT) die Attribute „versteckt“ + „kein
       Buchstabe“ – Windows bindet sie dann nicht mehr ein. Erst aufrufen, wenn der Anfang (Bootsektor) schon
       verschlüsselt ist und die Sperre wieder frei ist (unter Sperre lehnt Windows die Änderung ab)."""
    alt = alt or partition_info(disk, part)
    if alt["stil"] == "GPT":
        partition_typ_setzen(disk, part, K.GPT_TROPFEN, alt, alt.get("attr", 0) | GPT_ATTR_HIDDEN | GPT_ATTR_NO_LETTER)
    else:
        partition_typ_setzen(disk, part, K.MBR_TROPFEN, alt)
    return alt


def wiederherstellen(disk: int, part: int, alt: dict):
    """Alten Partitionstyp und alte Attribute zurück (Tropfen entfernen oder Abbruch beim Einrichten)."""
    partition_typ_setzen(disk, part, alt["typ"], None, alt.get("attr") if alt.get("stil") == "GPT" else None)


def volume_pfad(disk: int, part: int) -> str:
    out = ps("$p = Get-Partition -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART)\n"
             "@($p.AccessPaths) | Where-Object { $_ -like '\\\\?\\Volume*' } | Select-Object -First 1",
             {"T_DISK": disk, "T_PART": part})
    return out.strip().splitlines()[-1].strip() if out.strip() else ""


def _update_disk(disk: int):
    from tropfen.laufwerk import traeger as T
    try:
        h = T.win_open(disk_pfad(disk), write=True)
        try:
            T.ioctl(h, IOCTL_DISK_UPDATE_PROPERTIES)
        finally:
            T.k32.CloseHandle(h)
    except OSError:
        pass


def partition_wachsen(disk: int, part: int, bytes_mehr: int):
    """Partition um bytes_mehr vergrößern – NUR den Eintrag, das Dateisystem bleibt gleich groß."""
    from tropfen.laufwerk import traeger as T
    h = T.win_open(disk_pfad(disk), write=True)
    try:
        T.ioctl(h, IOCTL_DISK_GROW_PARTITION, struct.pack("<Iiq", int(part), 0, int(bytes_mehr)))
        try:
            T.ioctl(h, IOCTL_DISK_UPDATE_PROPERTIES)
        except OSError:
            pass
    finally:
        T.k32.CloseHandle(h)


def dateisystem_erweitern(laufwerk: str):
    """Nach dem Entfernen von Tropfen: NTFS wieder über die ganze Partition (diskpart „extend filesystem“)."""
    import tempfile
    l = laufwerk.rstrip(":\\")[:1].upper()
    if not l.isalpha():
        raise WinFehler("Laufwerksbuchstabe fehlt")
    fd, path = tempfile.mkstemp(suffix=".txt", prefix="tropfen-diskpart-")
    try:
        with os.fdopen(fd, "w", encoding="ascii") as f:
            f.write(f"select volume {l}\nextend filesystem\n")
        r = subprocess.run(["diskpart.exe", "/s", path], capture_output=True, timeout=600,
                           creationflags=CREATE_NO_WINDOW if WIN else 0)
        if r.returncode != 0:
            raise WinFehler("diskpart konnte das Dateisystem nicht vergrößern (es bleibt 32 MiB kleiner – kein Datenverlust)")
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def ntfs_sektoren(traeger) -> int:
    """Größe eines NTFS (Sektoren laut Bootsektor, inklusive Ersatz-Bootsektor) oder 0."""
    b = traeger.read(0, traeger.bs)
    if b[3:11] != b"NTFS    ":
        return 0
    bps = struct.unpack_from("<H", b, 11)[0]
    total = struct.unpack_from("<Q", b, 0x28)[0]
    return (total + 1) * bps // traeger.bs


def belegung(h, daten: int, stueck: int) -> bytearray:
    """Belegte 16-MiB-Stücke eines NTFS laut Windows (Griff auf das eingehängte Laufwerk): 1 Byte je Stück, wie in ntfs.py. ntfs.Unklar,
       wenn es kein NTFS ist oder Windows nicht antwortet – das tut es auch nicht mehr, sobald das Laufwerk gesperrt ist."""
    import ctypes
    from ctypes import wintypes as wt
    from tropfen.laufwerk import ntfs as N
    from tropfen.laufwerk import traeger as T
    try:
        v = T.ioctl(h, FSCTL_GET_NTFS_VOLUME_DATA, outlen=96)
    except OSError as ex:
        raise N.Unklar(f"kein NTFS ({ex})") from None
    anzahl, cluster = struct.unpack_from("<q", v, 16)[0], struct.unpack_from("<I", v, 44)[0]
    if anzahl * cluster > daten or not cluster:
        raise N.Unklar("Dateisystem ragt über den Bereich hinaus")

    def teile():
        von, puffer, zurueck = 0, ctypes.create_string_buffer(16 + (4 << 20)), wt.DWORD(0)
        while von < anzahl:
            ab = ctypes.c_longlong(von)
            gut = T.k32.DeviceIoControl(h, FSCTL_GET_VOLUME_BITMAP, ctypes.byref(ab), 8, puffer, len(puffer), ctypes.byref(zurueck), None)
            if not gut and ctypes.get_last_error() != 234:                     # 234: es kommt noch mehr
                raise N.Unklar(f"Windows nennt die Belegung nicht (Fehler {ctypes.get_last_error()})")
            erster, rest = struct.unpack_from("<qq", puffer, 0)
            n = zurueck.value - 16
            if erster != von or rest != anzahl - von or n <= 0:
                raise N.Unklar("Windows nennt die Belegung anders als erwartet")
            b = puffer.raw[16:16 + min(n, -(-rest // 8))]
            yield b
            von += len(b) * 8
    return N.stuecke_aus_bits(teile(), cluster, anzahl, daten, stueck)


def belegung_eingehaengt(pfad: str, daten: int, stueck: int) -> bytearray:
    """Dasselbe für ein Laufwerk, das gerade benutzt wird – vorher schreibt Windows alles weg, was es noch im Speicher hat."""
    from tropfen.laufwerk import traeger as T
    h = T.win_open(pfad.rstrip("\\"), write=True)
    try:
        T.k32.FlushFileBuffers(h)
        return belegung(h, daten, stueck)
    finally:
        T.k32.CloseHandle(h)


def fehlerhaft(pfad: str) -> bool:
    """Hat Windows das Laufwerk als „chkdsk nötig“ markiert? (wie „fsutil dirty query“)"""
    from tropfen.laufwerk import traeger as T
    h = T.win_open(pfad.rstrip("\\"), write=False)
    try:
        return bool(T.ioctl(h, FSCTL_IS_VOLUME_DIRTY, outlen=4)[0] & 1)
    finally:
        T.k32.CloseHandle(h)


def schattenkopien(pfad: str) -> int:
    """Wie viele Schattenkopien (Wiederherstellungspunkte, Sicherungen) Windows von diesem Laufwerk hält. Ihre alten Dateiinhalte
       liegen an Stellen, die das Dateisystem „leer“ nennt."""
    out = ps("@(Get-CimInstance Win32_ShadowCopy -ErrorAction Stop | Where-Object { $_.VolumeName -eq $env:T_PFAD }).Count",
             {"T_PFAD": pfad if pfad.endswith("\\") else pfad + "\\"}, timeout=60)
    return int(out.strip().splitlines()[-1])


def tempo_messen(disk: int, ab: int, laenge: int) -> tuple:
    """Kurz vom Datenträger lesen (nur lesen): (Byte je Sekunde am Stück, Sekunden je Sprung an eine andere Stelle)."""
    import random
    from tropfen.laufwerk import traeger as T
    t = T.oeffnen(disk_pfad(disk), base=ab, size=laenge, nur_lesen=True)
    try:
        def stelle(n):
            return random.randrange(0, max(1, (t.size - n) // MiB)) * MiB if t.size > n else 0
        block, ab, dauer, menge = 4 * MiB, stelle(64 * MiB), 0.0, 0
        t.read(ab, 1 * MiB)                                                    # hinspringen zählt nicht mit
        while menge < 60 * MiB and dauer < 1.5 and ab + MiB + menge + block <= t.size:
            t0 = time.perf_counter()
            t.read(ab + MiB + menge, block)
            dauer, menge = dauer + time.perf_counter() - t0, menge + block
        spruenge = []
        for _ in range(8):
            p, t0 = stelle(4096), time.perf_counter()
            t.read(p, 4096)
            spruenge.append(time.perf_counter() - t0)
        return (menge / dauer if dauer and menge else 100e6), sorted(spruenge)[len(spruenge) // 2]
    finally:
        t.close()


def verkleinern(disk: int, part: int, neue_groesse: int):
    ps("Resize-Partition -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART) -Size ([int64]$env:T_SIZE)",
       {"T_DISK": disk, "T_PART": part, "T_SIZE": neue_groesse}, timeout=3600)


def buchstabe_entfernen(disk: int, part: int, letter: str):
    if letter:
        ps("Remove-PartitionAccessPath -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART) "
           "-AccessPath ($env:T_L + ':\\')", {"T_DISK": disk, "T_PART": part, "T_L": letter})


def datentraeger_leeren(dk: dict, stil: str = "GPT") -> int:
    """Genau diesen Datenträger löschen, neu einrichten, eine Partition anlegen. Gibt die Partitionsnummer zurück. Das Skript vergleicht Kennung,
       Seriennummer und Größe noch einmal selbst und arbeitet dann nur mit dem gefundenen Datenträger, nicht mit seiner Nummer."""
    out = ps(r"""
$d = @(Get-Disk | Where-Object { $_.Number -eq [int]$env:T_DISK -and ([string]$_.UniqueId).Trim() -eq $env:T_UID -and
  ([string]$_.SerialNumber).Trim() -eq $env:T_SER -and [int64]$_.Size -eq [int64]$env:T_GROSS -and -not $_.IsBoot -and -not $_.IsSystem })
if ($d.Count -ne 1) { throw 'ZIEL_WEG' }
$d[0] | Clear-Disk -RemoveData -RemoveOEM -Confirm:$false -ErrorAction SilentlyContinue
$d[0] | Initialize-Disk -PartitionStyle $env:T_STIL -ErrorAction SilentlyContinue
$p = $d[0] | New-Partition -UseMaximumSize
[string]$p.PartitionNumber
""", {"T_DISK": dk["Number"], "T_UID": dk.get("Uid") or "", "T_SER": dk.get("Serial") or "", "T_GROSS": int(dk["Size"]), "T_STIL": stil}, timeout=600)
    return int(out.strip().splitlines()[-1])


# ======================================================================================================
# iSCSI-Initiator
# ======================================================================================================
# Eine iSCSI-Sitzung abmelden – vier Wege, der nächste nur, wenn die Sitzung danach noch da ist:
#   A  genau diese Sitzung dieses Ziels (-NodeAddress UND -SessionIdentifier: ohne -NodeAddress ruft Windows „Disconnect“
#      bei JEDEM bekannten Ziel auf, und alle fremden melden „Falscher Parameter“ – Selbsttest-Lauf 4)
#   B  alle Sitzungen dieses Ziels (es gibt nur unsere)
#   C  über das Ziel-Objekt (Disconnect-IscsiTarget nimmt in der Pipeline nur Ziele, keine Sitzungen)
#   D  iscsicli.exe, ganz ohne die PowerShell-Bausteine
# Hält irgendein Programm die Platte offen (Überwachungs-Programme von Festplatten tun das oft), sagt Windows bei jedem Weg nach
# mehreren Sekunden dasselbe (0xefff0040). Dann ist nach dem ersten Schluss – vorher stand das Fenster dabei drei Minuten still.
# Wichtig für alle Skripte hier: eine Funktion gibt ein Feld mit EINEM Element als einzelnes Objekt zurück, und in
# Windows PowerShell 5.1 hat ein einzelnes CIM-Objekt kein .Count – deshalb beim Aufruf immer @(Funktion) schreiben.
_ABMELDEN = r"""
$script:fehler = @(); $script:trotzdem = @(); $script:besetzt = $false
function SitzungDa($id) { [bool]@(Get-IscsiSession -ErrorAction SilentlyContinue | Where-Object { [string]$_.SessionIdentifier -eq $id }).Count }
function Abmelden($s) {
  $id = [string]$s.SessionIdentifier; $ziel = [string]$s.TargetNodeAddress
  $wege = @(
    @('A', { Disconnect-IscsiTarget -NodeAddress $ziel -SessionIdentifier $id -Confirm:$false -ErrorAction Stop | Out-Null }),
    @('B', { Disconnect-IscsiTarget -NodeAddress $ziel -Confirm:$false -ErrorAction Stop | Out-Null }),
    @('C', { Get-IscsiTarget -NodeAddress $ziel -ErrorAction Stop | Disconnect-IscsiTarget -Confirm:$false -ErrorAction Stop | Out-Null }),
    @('D', {
      $ErrorActionPreference = 'Continue'        # nur hier: Text auf stderr ist kein Abbruch
      $o = (& iscsicli.exe LogoutTarget $id 2>&1 | Out-String).Trim()
      if ($LASTEXITCODE -ne 0) { throw (($o -split "`n")[-1].Trim()) }
    }))
  foreach ($w in $wege) {
    try { & $w[1]; return } catch { $m = ($_.Exception.Message -replace '\s+', ' ').Trim(); $b = [string]$_.FullyQualifiedErrorId -match '0xefff0040' }
    Start-Sleep -Milliseconds 300
    if (-not (SitzungDa $id)) { $script:trotzdem += ($w[0] + ' ' + $m); return }
    $script:fehler += ($w[0] + ' ' + $m)
    if ($b) { $script:besetzt = $true; return }
  }
}
"""


def trennen(port: int, iqn: str, seriennr: str = "", zeit: int = 12) -> dict:
    """Tropfen-Platte sauber abmelden: Sitzung merken, Platte offline (Windows schreibt alles weg, nichts kann neu
       einhängen), Sitzung auf mehreren Wegen abmelden und prüfen, dass sie DAUERHAFT weg ist (Windows zeigt eine
       Sitzung beim Offline-Setzen kurz nicht an). Rückgabe: {"weg": Sitzung beendet, "offline": die Platte ist (oder war) abgeschaltet,
       "bericht": Text}. Nach zeit Sekunden ist Schluss: Hält ein Programm die Platte offen, hilft Warten nicht."""
    d = ps_json(_ABMELDEN + r"""
function Sitzungen { @(Get-IscsiSession -ErrorAction SilentlyContinue | Where-Object { $_.TargetNodeAddress -eq $env:T_IQN }) }
function Platte { Get-Disk -ErrorAction SilentlyContinue | Where-Object { ([string]$_.SerialNumber).Trim() -eq $env:T_SER } | Select-Object -First 1 }
$uhr = [Diagnostics.Stopwatch]::StartNew()
$vorher = @()
for ($i = 0; $i -lt 10 -and -not $vorher.Count; $i++) { $vorher = @(Sitzungen); if (-not $vorher.Count) { Start-Sleep -Milliseconds 200 } }
$offline = $true
if ($env:T_SER) {
  $d = Platte
  if ($d -and -not $d.IsOffline) {
    try { Set-Disk -Number $d.Number -IsOffline $true } catch { $script:fehler += ($_.Exception.Message -replace '\s+', ' ').Trim() }
    $d = Platte
    $offline = -not $d -or [bool]$d.IsOffline
  }
}
if ($offline) { foreach ($s in $vorher) { Abmelden $s } }
$leer = 0; $runde = 0
while ($offline -and $leer -lt 4 -and ($leer -or $uhr.Elapsed.TotalSeconds -lt [int]$env:T_ZEIT)) {
  Start-Sleep -Milliseconds 400
  $jetzt = @(Sitzungen); $runde++
  if ($jetzt.Count) { $leer = 0; if ($runde % 5 -eq 0) { foreach ($s in $jetzt) { Abmelden $s } } } else { $leer++ }
}
$weg = $leer -ge 4
if ($weg) {
  Get-IscsiTargetPortal -ErrorAction SilentlyContinue | Where-Object { $_.TargetPortalAddress -eq '127.0.0.1' -and
    $_.TargetPortalPortNumber -eq [int]$env:T_PORT } | ForEach-Object {
    try { Remove-IscsiTargetPortal -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) -Confirm:$false } catch { } }
}
[pscustomobject]@{ weg=$weg; offline=$offline; vorher=$vorher.Count; fehler=(@($script:fehler | Select-Object -Unique) -join ' | ');
  trotzdem=(@($script:trotzdem | Select-Object -Unique) -join ' | ') } | ConvertTo-Json -Compress
""", {"T_IQN": iqn, "T_PORT": port, "T_SER": seriennr, "T_ZEIT": int(zeit)}, timeout=zeit + 120) or {}
    weg, n = bool(d.get("weg")), d.get("vorher", 0)
    return {"weg": weg, "offline": bool(d.get("offline")), "bericht": "\n".join(
        [f"abgemeldet (Sitzungen vorher: {n})" if weg else "Ein Programm hält die Tropfen-Platte noch offen, sie lässt sich noch nicht abmelden"]
        + _wege_zeilen(str(d.get("fehler") or ""), str(d.get("trotzdem") or "")))}


def platte_einschalten(disk: int):
    """Trennen ging nicht: die abgeschaltete Tropfen-Platte wieder einschalten, damit das Laufwerk nicht verschwunden bleibt."""
    ps("$d = Get-Disk -Number ([int]$env:T_DISK)\n"
       "if ($d.IsOffline) { Set-Disk -Number $d.Number -IsOffline $false }\n"
       "if ($d.IsReadOnly) { Set-Disk -Number $d.Number -IsReadOnly $false }", {"T_DISK": disk}, timeout=60)


def _wege_zeilen(fehler: str, trotzdem: str) -> list:
    """Was beim Abmelden nicht auf Anhieb ging (Windows' eigene Meldungen, in der Sprache von Windows) – eigene Zeilen,
       damit die Sätze drumherum übersetzt werden können."""
    z = []
    if fehler.strip():
        z.append(f"Umwege (ging nicht): {fehler.strip()}")
    if trotzdem.strip():
        z.append(f"Windows meldete einen Fehler, die Sitzung war aber weg: {trotzdem.strip()}")
    return z


def aufraeumen(ausser: tuple = (), nur_tote: bool = False) -> str:
    """Übrig gebliebene Tropfen-Sitzungen im iSCSI-Initiator abmelden (z. B. nach einem Absturz – solche Sitzungen
       zeigen auf ein Ziel, das es nicht mehr gibt, und lassen Windows-Datenträgerbefehle lange hängen) und alte
       Portale auf 127.0.0.1 entfernen. ausser: IQNs, die gerade eingebunden sind. nur_tote: nur Sitzungen, hinter
       denen kein Ziel mehr lauscht (ein anderes Tropfen-Programm, z. B. der Selbsttest, bleibt unberührt).
       Portale werden nur entfernt, wenn dort niemand mehr lauscht. Gibt eine kurze Meldung zurück."""
    try:
        out = ps(_ABMELDEN + r"""
function Lebt($port) {
  $c = New-Object System.Net.Sockets.TcpClient
  try { return ($c.ConnectAsync('127.0.0.1', [int]$port).Wait(700) -and $c.Connected) } catch { return $false } finally { $c.Close() }
}
function Ports($s) { @($s | Get-IscsiConnection -ErrorAction SilentlyContinue | ForEach-Object { [int]$_.TargetPortNumber }) }
$ausser = @(($env:T_AUSSER -split ';') | Where-Object { $_ })
$alle = @(Get-IscsiSession -ErrorAction SilentlyContinue | Where-Object { $_.TargetNodeAddress -like 'iqn.2026-12.de.tropfen:*' -and
  $ausser -notcontains $_.TargetNodeAddress })
if ($env:T_NURTOTE -eq '1') { $alt = @($alle | Where-Object { -not @(Ports $_ | Where-Object { Lebt $_ }).Count }) } else { $alt = $alle }
foreach ($s in $alt) {
  try { $s | Get-Disk -ErrorAction SilentlyContinue | Where-Object { -not $_.IsOffline } | ForEach-Object { Set-Disk -Number $_.Number -IsOffline $true } } catch { }
  Abmelden $s
}
Start-Sleep -Milliseconds 800
$rest = @(Get-IscsiSession -ErrorAction SilentlyContinue | Where-Object { $_.TargetNodeAddress -like 'iqn.2026-12.de.tropfen:*' -and
  $ausser -notcontains $_.TargetNodeAddress })
$weg = $alt.Count - $rest.Count
$ports = @(Get-IscsiSession -ErrorAction SilentlyContinue | Where-Object { $ausser -contains $_.TargetNodeAddress } |
  ForEach-Object { $_ | Get-IscsiConnection } | ForEach-Object { [int]$_.TargetPortNumber })
Get-IscsiTargetPortal -ErrorAction SilentlyContinue | Where-Object { $_.TargetPortalAddress -eq '127.0.0.1' -and
  $ports -notcontains [int]$_.TargetPortalPortNumber -and -not (Lebt $_.TargetPortalPortNumber) } | ForEach-Object {
  try { Remove-IscsiTargetPortal -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$_.TargetPortalPortNumber) -Confirm:$false } catch { } }
"$($alt.Count)`t$weg`t$($script:fehler -join ' | ')`t$($script:trotzdem -join ' | ')"
""", {"T_AUSSER": ";".join(ausser), "T_NURTOTE": "1" if nur_tote else "0"}, timeout=180)
        alt, weg, fehler, trotzdem = ((out.strip().splitlines() or [""])[-1].split("\t") + ["", "", ""])[:4]
        return "\n".join([f"alte Tropfen-Sitzungen: {alt}, abgemeldet: {weg}"] + _wege_zeilen(fehler, trotzdem))
    except WinFehler as ex:
        return f"Aufräumen: {ex}"


def platte_partition(disk: int) -> dict:
    """Die (eine) Datenpartition auf der Tropfen-Platte: Nummer, Buchstabe, Dateisystem."""
    d = ps_json(r"""
$p = $null
for ($i = 0; $i -lt 40 -and -not $p; $i++) {
  $p = Get-Partition -DiskNumber ([int]$env:T_DISK) -ErrorAction SilentlyContinue |
    Where-Object { $_.Type -ne 'Reserved' -and $_.Type -ne 'Unknown' } | Sort-Object Size -Descending | Select-Object -First 1
  if (-not $p) { Start-Sleep -Milliseconds 500; if ($i % 6 -eq 5) { Update-HostStorageCache } }
}
if (-not $p) { '{}' ; return }
$v = $p | Get-Volume -ErrorAction SilentlyContinue
[pscustomobject]@{ Nr=$p.PartitionNumber; Letter=[string]$p.DriveLetter; FS=[string]$v.FileSystem; Label=[string]$v.FileSystemLabel;
  Pfad=[string]$v.Path } | ConvertTo-Json -Compress
""", {"T_DISK": disk})
    if d:
        d["Letter"] = _l(d.get("Letter"))
    return d or {}


_BUCHSTABE = r"""
$belegt = @((Get-Volume | ForEach-Object { [string]$_.DriveLetter }) + (Get-PSDrive -PSProvider FileSystem | ForEach-Object { $_.Name }))
$w = $env:T_WUNSCH
$frei = $w -and ($belegt -notcontains $w) -and -not (Test-Path ($w + ':\'))
if (-not $frei -and -not ([string]$p.DriveLetter -match '[A-Z]')) {
  # freien Buchstaben selbst wählen (die GPT der Tropfen-Platte verbietet die automatische Vergabe)
  $w = 'TUVWRSQPONMLKJIHGEFXYZ'.ToCharArray() | ForEach-Object { [string]$_ } |
    Where-Object { ($belegt -notcontains $_) -and -not (Test-Path ($_ + ':\')) } | Select-Object -First 1
  $frei = [bool]$w
}
if ($frei -and [string]$p.DriveLetter -ne $w) {
  if ([string]$p.DriveLetter -match '[A-Z]') { Remove-PartitionAccessPath -DiskNumber $p.DiskNumber -PartitionNumber $p.PartitionNumber -AccessPath ([string]$p.DriveLetter + ':\') }
  try { Set-Partition -DiskNumber $p.DiskNumber -PartitionNumber $p.PartitionNumber -NewDriveLetter $w }
  catch { Add-PartitionAccessPath -DiskNumber $p.DiskNumber -PartitionNumber $p.PartitionNumber -AccessPath ($w + ':\') }
} elseif (-not ([string]$p.DriveLetter -match '[A-Z]')) {
  Add-PartitionAccessPath -DiskNumber $p.DiskNumber -PartitionNumber $p.PartitionNumber -AssignDriveLetter
}
"""


# (3.9.7) Ordner wie BitLocker: Laufwerk IM Ordner bereitstellen (NTFS-Bereitstellungspunkt), kein Buchstabe
_ORDNER_PUNKT = r"""
$ziel = $env:T_ORDNER.TrimEnd('\') + '\'
if ([string]$p.DriveLetter -match '[A-Z]') {
  Remove-PartitionAccessPath -DiskNumber $p.DiskNumber -PartitionNumber $p.PartitionNumber -AccessPath ([string]$p.DriveLetter + ':\')
}
$schon = @($p.AccessPaths | Where-Object { $_ -and $_.TrimEnd('\') -eq $ziel.TrimEnd('\') })
if (-not $schon.Count) {
  if (@(Get-ChildItem -LiteralPath $ziel -Force -ErrorAction Stop).Count) { throw ('Der Ordner ist nicht leer: ' + $ziel) }
  Add-PartitionAccessPath -DiskNumber $p.DiskNumber -PartitionNumber $p.PartitionNumber -AccessPath $ziel
}
"""


def zugriffspfad_weg(disk: int, part: int, pfad: str):
    """Bereitstellung im Ordner aufheben (vor dem Trennen) – der Ordner ist danach wieder ein leerer Ordner."""
    ps("Remove-PartitionAccessPath -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART) "
       "-AccessPath ($env:T_PFAD.TrimEnd('\\') + '\\')", {"T_DISK": disk, "T_PART": part, "T_PFAD": pfad})


def zugriffspfad_dazu(disk: int, part: int, pfad: str):
    ps("Add-PartitionAccessPath -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART) "
       "-AccessPath ($env:T_PFAD.TrimEnd('\\') + '\\')", {"T_DISK": disk, "T_PART": part, "T_PFAD": pfad})


def bereitstellung_weg(ordner: str) -> bool:
    """Verwaister Bereitstellungspunkt (Tropfen wurde hart beendet, die Platte ist weg): Ordner wieder normal machen.
       True: es war einer da."""
    if not WIN:
        return False
    import ctypes
    p = ordner.rstrip("\\") + "\\"
    try:
        a = os.lstat(ordner).st_file_attributes
    except (OSError, AttributeError):
        return False
    if not a & 0x400:                                    # kein Analysepunkt
        return False
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    if not k32.DeleteVolumeMountPointW(ctypes.c_wchar_p(p)):
        raise WinFehler(f"Alter Bereitstellungspunkt in {ordner} ließ sich nicht entfernen ({ctypes.get_last_error()})")
    return True


def bereitstellung_suchen(eltern: str, volume: str) -> str:
    """Der entsperrte Ordner wurde umbenannt: Unter welchem Namen in eltern ist dieses Volume (\\\\?\\Volume{…}\\) jetzt
       bereitgestellt? Leer = nirgends."""
    try:
        for d in os.scandir(eltern):
            if getattr(d.stat(follow_symlinks=False), "st_file_attributes", 0) & 0x400:
                try:
                    if os.readlink(d.path).rstrip("\\").lower() == volume.rstrip("\\").lower() != "":
                        return d.path
                except OSError:
                    continue
    except OSError:
        pass
    return ""


def dateisystem_von(pfad: str) -> tuple:
    """(Dateisystem, Art) des Laufwerks, auf dem pfad liegt – Art: fest, wechsel, netz, cd, ram, unbekannt."""
    if not WIN:
        return "", "unbekannt"
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    wurzel = ctypes.create_unicode_buffer(1024)
    if not k32.GetVolumePathNameW(ctypes.c_wchar_p(os.path.abspath(pfad)), wurzel, 1024):
        return "", "unbekannt"
    fs = ctypes.create_unicode_buffer(64)
    ok = k32.GetVolumeInformationW(wurzel, None, 0, None, None, None, fs, 64)
    typ = {2: "wechsel", 3: "fest", 4: "netz", 5: "cd", 6: "ram"}.get(k32.GetDriveTypeW(wurzel), "unbekannt")
    return (fs.value if ok else ""), typ


def volume_sichern(pfad: str):
    """Alles, was Windows für dieses Laufwerk noch im Zwischenspeicher hat, wirklich auf den Datenträger schreiben. (Leeren über
       den Griff des ganzen Laufwerks – das braucht Adminrechte, und die hat das Laufwerke-Fenster.)"""
    if not WIN:
        return
    import ctypes
    from tropfen.laufwerk import traeger as T
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    wurzel, name = ctypes.create_unicode_buffer(1024), ctypes.create_unicode_buffer(64)
    if not k32.GetVolumePathNameW(ctypes.c_wchar_p(os.path.abspath(pfad)), wurzel, 1024) or \
            not k32.GetVolumeNameForVolumeMountPointW(wurzel, name, 64):
        raise WinFehler(f"Laufwerk zu {pfad} nicht gefunden ({ctypes.get_last_error()})")
    h = T.win_open(name.value.rstrip("\\"), write=True)
    try:
        if not T.k32.FlushFileBuffers(h):
            raise WinFehler(f"Windows konnte das Laufwerk zu {pfad} nicht fest speichern ({ctypes.get_last_error()})")
    finally:
        T.k32.CloseHandle(h)


def attribute(pfad: str, setzen: int = 0, loeschen: int = 0):
    """Datei-/Ordner-Attribute (versteckt, System, schreibgeschützt) ändern."""
    if not WIN:
        return
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetFileAttributesW.restype = ctypes.c_uint32
    a = k32.GetFileAttributesW(ctypes.c_wchar_p(pfad))
    if a == 0xFFFFFFFF:
        raise OSError(ctypes.get_last_error(), "Attribute nicht lesbar", pfad)
    neu = (a | setzen) & ~loeschen & 0xFFFF
    if neu != a and not k32.SetFileAttributesW(ctypes.c_wchar_p(pfad), ctypes.c_uint32(neu or 0x80)):
        raise OSError(ctypes.get_last_error(), "Attribute nicht setzbar", pfad)


def schreibschutz(ordner: str, an: bool):
    """Gesperrter Ordner: niemand darf dort Dateien/Ordner anlegen oder löschen (Verweigern für „Jeder“). Tropfen
       selbst nimmt das vor dem Entsperren wieder weg. icacls gibt es in jedem Windows."""
    if not WIN:
        return
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "icacls.exe")
    args = [exe, ordner, "/deny", "*S-1-1-0:(WD,AD,DC)"] if an else [exe, ordner, "/remove:d", "*S-1-1-0"]
    r = subprocess.run(args, capture_output=True, timeout=60, creationflags=CREATE_NO_WINDOW)
    if r.returncode != 0:
        info = r.stdout.decode("cp850", "replace").strip()[-300:]
        raise WinFehler(f"Schreibschutz für den Ordner ging nicht: {info}")


def shell_aktualisieren(pfad: str):
    """Explorer Bescheid geben (Symbol/Inhalt des Ordners neu zeigen)."""
    if not WIN:
        return
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x00001000, 0x0005, ctypes.c_wchar_p(pfad), None)   # UPDATEDIR, PATHW
    except Exception:
        pass


def robocopy(quelle: str, ziel: str, say=print, ohne=()):
    """Ordnerinhalt kopieren wie Windows selbst: lange Pfade, Attribute, Zeiten, Datenströme; Links werden nicht
       verfolgt (/XJ). ohne: Ordner, die nicht mitkommen (ganze Pfade). Exit 0–7 = gut, ab 8 = Fehler (robocopy-Doku)."""
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "Robocopy.exe")
    try:
        vorher = os.stat(ziel).st_file_attributes
    except (OSError, AttributeError):
        vorher = 0
    r = subprocess.run([exe, quelle, ziel, "/E", "/COPY:DAT", "/DCOPY:DAT", "/XJ", "/R:2", "/W:1", "/MT:8", "/NP",
                        "/NDL", "/NJH", "/BYTES"] + (["/XD", *ohne] if ohne else []), capture_output=True, timeout=7 * 24 * 3600,
                       creationflags=CREATE_NO_WINDOW)
    try:                                                    # Die Wurzel eines Laufwerks ist „versteckt“ und „System“: Das würde
        attribute(ziel, loeschen=0x6 & ~vorher)             # robocopy auf den Zielordner übertragen – er wäre unsichtbar
    except OSError as ex:
        say(f"Hinweis: {ex}")
    text = r.stdout.decode("cp850", "replace").replace("\r", "")
    if r.returncode >= 8:
        fehl = [z.strip() for z in text.splitlines() if "FEHLER" in z.upper() or "ERROR" in z.upper()][:20]
        info = " | ".join(fehl or [text[-400:]])
        raise WinFehler(f"Kopieren ging nicht vollständig (robocopy {r.returncode}): {info}")
    say(f"Kopiert (robocopy {r.returncode})")


def freien_platz_ueberschreiben(ordner: str, say=print) -> int:
    """cipher /w: überschreibt den FREIEN Platz des Laufwerks (dort lagen die gelöschten Originale) – dauert lange."""
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "cipher.exe")
    say("Freier Platz wird überschrieben (cipher /w) – das kann Stunden dauern …")
    r = subprocess.run([exe, "/w:" + ordner], capture_output=True, timeout=7 * 24 * 3600, creationflags=CREATE_NO_WINDOW)
    say("Freier Platz überschrieben" if r.returncode == 0 else f"cipher /w meldet {r.returncode}")
    return r.returncode


def buchstabe_setzen(disk: int, part: int, wunsch: str = "") -> str:
    out = ps("$p = Get-Partition -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART)\n" + _BUCHSTABE +
             "[string](Get-Partition -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART)).DriveLetter",
             {"T_DISK": disk, "T_PART": part, "T_WUNSCH": (wunsch or "")[:1].upper()})
    return _l(out.strip().splitlines()[-1] if out.strip() else "")


def einbinden_windows(port: int, iqn: str, chap_name: str, chap_geheimnis: str, seriennr: str, wunsch: str = "",
                      fs: str = "", label: str = "", timeout: int = 60, ordner: str = "", wecken: bool = False,
                      nur_lesen: bool = False) -> dict:
    """Alles in EINEM PowerShell-Lauf (schneller): Dienst starten, alte Sitzung weg, verbinden, Platte über die
       Sitzung finden, online schalten, Partition abwarten, auf Wunsch formatieren, Buchstaben setzen – oder (3.9.7,
       Ordner wie BitLocker) im leeren NTFS-Ordner „ordner“ bereitstellen, ohne Buchstaben. wecken: Windows hat die Platte seit dem
       Sperren noch nicht losgelassen – dieselbe Sitzung weiterbenutzen (iscsi.Ziel.wecken), falls es sie noch gibt.
       Gibt {"Disk", "Part", "Letter", "FS", "Pfad"} zurück (Pfad = \\\\?\\Volume{…}\\ zum Sperren beim Trennen)."""
    d = ps_json(_ABMELDEN + _DIENST + r"""
$sess = $null
if ($env:T_WECKEN -eq '1') {
  $sess = Get-IscsiSession -ErrorAction SilentlyContinue | Where-Object { $_.TargetNodeAddress -eq $env:T_IQN -and $_.IsConnected } | Select-Object -First 1
}
if (-not $sess) {
  Get-IscsiSession -ErrorAction SilentlyContinue | Where-Object { $_.TargetNodeAddress -eq $env:T_IQN } | ForEach-Object { Abmelden $_ }
  try { New-IscsiTargetPortal -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) | Out-Null }
  catch { Update-IscsiTargetPortal -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) | Out-Null }
  $sess = Connect-IscsiTarget -NodeAddress $env:T_IQN -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) `
    -AuthenticationType ONEWAYCHAP -ChapUsername $env:T_USER -ChapSecret $env:T_CHAP -IsPersistent $false
}
$d = $null
for ($i = 0; $i -lt [int]$env:T_WAIT * 4 -and -not $d; $i++) {
  try { $d = Get-Disk -iSCSISession $sess -ErrorAction Stop | Select-Object -First 1 } catch { $d = $null }
  if (-not $d) { $d = Get-Disk | Where-Object { ([string]$_.SerialNumber).Trim() -eq $env:T_SER } | Select-Object -First 1 }
  if (-not $d) { Start-Sleep -Milliseconds 250; if ($i % 8 -eq 7) { Update-HostStorageCache } }
}
if (-not $d) { throw "Die Tropfen-Platte ist in Windows nicht erschienen." }
if ($d.IsOffline) { Set-Disk -Number $d.Number -IsOffline $false }
if ($d.IsReadOnly -and $env:T_LESEN -ne '1') { Set-Disk -Number $d.Number -IsReadOnly $false }
$p = $null
for ($i = 0; $i -lt 80 -and -not $p; $i++) {
  $p = Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue |
    Where-Object { $_.Type -ne 'Reserved' -and $_.Type -ne 'Unknown' } | Sort-Object Size -Descending | Select-Object -First 1
  if (-not $p) { Start-Sleep -Milliseconds 250; if ($i % 8 -eq 7) { Update-HostStorageCache } }
}
if (-not $p) { throw "Auf der Tropfen-Platte ist keine Partition zu sehen" }
if ($env:T_FS) {
  Format-Volume -Partition $p -FileSystem $env:T_FS -NewFileSystemLabel $env:T_LABEL -Confirm:$false -Force | Out-Null
  $p = Get-Partition -DiskNumber $d.Number -PartitionNumber $p.PartitionNumber
}
if ($env:T_ORDNER) {
""" + _ORDNER_PUNKT + r"""
} else {
""" + _BUCHSTABE + r"""
}
$p = Get-Partition -DiskNumber $d.Number -PartitionNumber $p.PartitionNumber
$v = $p | Get-Volume -ErrorAction SilentlyContinue
[pscustomobject]@{ Disk=$d.Number; Part=$p.PartitionNumber; Letter=[string]$p.DriveLetter; FS=[string]$v.FileSystem;
  Pfad=[string]$v.Path } | ConvertTo-Json -Compress
""", {"T_PORT": port, "T_IQN": iqn, "T_USER": chap_name, "T_CHAP": chap_geheimnis, "T_SER": seriennr,
      "T_WAIT": timeout, "T_WUNSCH": (wunsch or "")[:1].upper(), "T_FS": fs, "T_LABEL": (label or "Tropfen")[:32],
      "T_ORDNER": ordner, "T_WECKEN": "1" if wecken else "0", "T_LESEN": "1" if nur_lesen else "0"},
        timeout=timeout + (1800 if fs else 120))
    d = d or {}
    d["Letter"] = _l(d.get("Letter"))
    return d


def formatieren(disk: int, part: int, fs: str = "NTFS", label: str = "Tropfen"):
    ps("$p = Get-Partition -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART)\n"
       "Format-Volume -Partition $p -FileSystem $env:T_FS -NewFileSystemLabel $env:T_LABEL -Confirm:$false -Force | Out-Null",
       {"T_DISK": disk, "T_PART": part, "T_FS": fs, "T_LABEL": (label or "Tropfen")[:32]}, timeout=1800)


def bitlocker_assistent(letter: str):
    """Windows-Assistent „BitLocker aktivieren“ für dieses Laufwerk (das Passwort tippt nur die Person selbst)."""
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "BitLockerWizardElev.exe")
    if not os.path.exists(exe):
        raise WinFehler("BitLocker gibt es auf dieser Windows-Ausgabe nicht (nur Pro, Enterprise, Education).")
    subprocess.Popen([exe, f"{letter}:\\", "T"], creationflags=CREATE_NO_WINDOW)


def explorer(letter: str):
    try:
        os.startfile(f"{letter}:\\")
    except OSError:
        pass


# (3.9.7) Wer hält ein Laufwerk offen? Windows sagt es nicht direkt (dafür bräuchte es einen Treiber wie bei
# „handle.exe“). Gefunden wird, was meistens schuld ist: Programme, die von dem Laufwerk laufen (ihre .exe/.dll liegt
# dort), Dienste von dort und Explorer-Fenster, die einen Ordner darauf zeigen. Offene Dateien eines Programms, das
# woanders liegt (z. B. ein Dokument in Word), findet das nicht – dafür bleibt „Trotzdem übernehmen“ (wie chkdsk /X).
_WER_BENUTZT = r"""
$lw = $env:TROPFEN_LW.TrimEnd('\') + '\'
$liste = New-Object System.Collections.ArrayList
foreach ($p in Get-Process) {
  $treffer = $null
  try {
    foreach ($m in $p.Modules) {
      if ($m.FileName -and $m.FileName.StartsWith($lw, [StringComparison]::OrdinalIgnoreCase)) { $treffer = $m.FileName; break }
    }
  } catch { }
  if ($treffer) { [void]$liste.Add([pscustomobject]@{ art = 'programm'; name = $p.ProcessName; pid = $p.Id; pfad = $treffer }) }
}
foreach ($d in (Get-CimInstance Win32_Service -ErrorAction SilentlyContinue)) {
  $pn = [string]$d.PathName
  if ($d.State -eq 'Running' -and $pn.TrimStart([char]34).StartsWith($lw, [StringComparison]::OrdinalIgnoreCase)) {
    [void]$liste.Add([pscustomobject]@{ art = 'dienst'; name = $d.Name; pid = [int]$d.ProcessId; pfad = $pn })
  }
}
try {
  $sh = New-Object -ComObject Shell.Application
  foreach ($w in @($sh.Windows())) {
    $ort = ''
    try { $ort = [string]$w.Document.Folder.Self.Path } catch { }
    if ($ort -and $ort.StartsWith($lw, [StringComparison]::OrdinalIgnoreCase)) {
      [void]$liste.Add([pscustomobject]@{ art = 'explorer'; name = 'Explorer'; pid = 0; pfad = $ort })
    }
  }
} catch { }
ConvertTo-Json -InputObject @($liste) -Compress -Depth 3
"""

_EXPLORER_ZU = r"""
$lw = $env:TROPFEN_LW.TrimEnd('\') + '\'
$n = 0
$sh = New-Object -ComObject Shell.Application
foreach ($w in @($sh.Windows())) {
  $ort = ''
  try { $ort = [string]$w.Document.Folder.Self.Path } catch { }
  if ($ort -and $ort.StartsWith($lw, [StringComparison]::OrdinalIgnoreCase)) { $w.Quit(); $n++ }
}
Write-Output $n
"""


def wer_benutzt(laufwerk: str) -> list:
    """[{art: programm|dienst|explorer|offen, name, pid, pfad, anzahl (nur offen)}] für ein Laufwerk wie „D:“ (beste Mühe, siehe oben).
       Zuerst, wer dort Dateien offen hat, dann, was von dort läuft oder dort ein Fenster zeigt."""
    from tropfen.laufwerk import offen
    lw = (laufwerk or "").strip()[:2]
    if len(lw) != 2 or lw[1] != ":":
        return []
    try:
        dateien = offen.offene_dateien(lw)
    except Exception:                                  # alte oder ungewöhnliche Windows-Fassung: der Rest hilft trotzdem
        dateien = []
    da = {x["pid"] for x in dateien}
    r = ps_json(_WER_BENUTZT, {"TROPFEN_LW": lw.upper()}, timeout=90)
    return dateien + [x for x in (r or []) if isinstance(x, dict) and not (x.get("art") == "programm" and x.get("pid") in da)]


def explorer_schliessen(laufwerk: str) -> int:
    """Explorer-Fenster schließen, die einen Ordner auf diesem Laufwerk zeigen. Rückgabe: so viele."""
    lw = (laufwerk or "").strip()[:2]
    if len(lw) != 2 or lw[1] != ":":
        return 0
    try:
        return int((ps(_EXPLORER_ZU, {"TROPFEN_LW": lw.upper()}, timeout=60) or "0").strip().splitlines()[-1])
    except (ValueError, IndexError):
        return 0


# ======================================================================================================
# Beim Anmelden starten (Aufgabenplanung) – für „automatisch entsperren“ ohne Klick
# ======================================================================================================
AUFGABE = "Tropfen Laufwerke"


def autostart_befehl() -> list:
    if getattr(sys, "frozen", False):
        return [sys.executable, "laufwerke", "--auto"]
    exe = sys.executable
    if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
        exe = exe[:-10] + "pythonw.exe"
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    starter = os.path.join(root, "Tropfen.pyw")
    if os.path.exists(starter):
        return [exe, starter, "laufwerke", "--auto"]
    return [exe, "-m", "tropfen", "laufwerke", "--auto"]


def _schtasks(args: list) -> subprocess.CompletedProcess:
    return subprocess.run(["schtasks.exe"] + args, capture_output=True, timeout=60,
                          creationflags=CREATE_NO_WINDOW if WIN else 0)


def autostart_an() -> bool:
    return WIN and _schtasks(["/Query", "/TN", AUFGABE]).returncode == 0


def autostart_setzen(an: bool):
    if an:
        r = _schtasks(["/Create", "/TN", AUFGABE, "/TR", subprocess.list2cmdline(autostart_befehl()),
                       "/SC", "ONLOGON", "/RL", "HIGHEST", "/F"])
    else:
        if not autostart_an():
            return
        r = _schtasks(["/Delete", "/TN", AUFGABE, "/F"])
    if r.returncode != 0:
        raise WinFehler("Aufgabenplanung: " + (r.stderr or r.stdout).decode("cp850", "replace").strip()[:300])


# ======================================================================================================
# DPAPI (automatisch entsperren auf diesem PC)
# ======================================================================================================
def dpapi(data: bytes, schuetzen: bool, entropie: bytes = b"Tropfen-Laufwerk") -> bytes:
    """Windows-Schutz für das angemeldete Benutzerkonto (DPAPI). entropie: Zusatz, der beim Öffnen gleich sein muss – je
       Laufwerk bzw. Tresor ein eigener (3.9.7, Grok E8): ein geschützter Wert lässt sich so nicht für ein anderes
       Laufwerk benutzen, und Werkzeuge, die pauschal alles eines Kontos entschlüsseln, scheitern ohne ihn."""
    import ctypes
    from ctypes import wintypes as wt

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    c32 = ctypes.WinDLL("crypt32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    buf = ctypes.create_string_buffer(data, len(data))
    inb = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = BLOB()
    ent = entropie
    eb = ctypes.create_string_buffer(ent, len(ent))
    entb = BLOB(len(ent), ctypes.cast(eb, ctypes.POINTER(ctypes.c_char)))
    fn = c32.CryptProtectData if schuetzen else c32.CryptUnprotectData
    if schuetzen:
        ok = fn(ctypes.byref(inb), "Tropfen", ctypes.byref(entb), None, None, 0x1, ctypes.byref(out))
    else:
        ok = fn(ctypes.byref(inb), None, ctypes.byref(entb), None, None, 0x1, ctypes.byref(out))
    if not ok:
        raise WinFehler(f"DPAPI-Fehler {ctypes.get_last_error()}")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        k32.LocalFree(out.pbData)
