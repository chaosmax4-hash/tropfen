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
import base64, json, os, struct, subprocess, sys, time, uuid as _uuid

from tropfen.laufwerk import kopf as K

WIN = sys.platform.startswith("win")
CREATE_NO_WINDOW = 0x08000000


class WinFehler(RuntimeError):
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


def ps(script: str, env: dict = None, timeout: int = 180) -> str:
    """Führt ein PowerShell-Skript aus. Werte nur über env (als $env:NAME lesen). Fehler → WinFehler mit Text."""
    full = ps_voll(script)
    enc = base64.b64encode(full.encode("utf-16-le")).decode("ascii")
    e = dict(os.environ)
    for k, v in (env or {}).items():
        e[k] = str(v)
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-EncodedCommand", enc], capture_output=True, env=e, timeout=timeout,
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
  Offline=[bool]$_.IsOffline; ReadOnly=[bool]$_.IsReadOnly } })
$parts = @(Get-Partition | ForEach-Object { [pscustomobject]@{ Disk=$_.DiskNumber; Nr=$_.PartitionNumber;
  Offset=[int64]$_.Offset; Size=[int64]$_.Size; Letter=[string]$_.DriveLetter; Gpt=[string]$_.GptType;
  Mbr=[int]$_.MbrType; IsBoot=[bool]$_.IsBoot; IsSystem=[bool]$_.IsSystem; Typ=[string]$_.Type;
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
$svc = Get-Service MSiSCSI -ErrorAction SilentlyContinue
$iscsi = if (-not $svc) { 'Missing' } elseif ([string]$svc.StartType -eq 'Disabled') { 'Disabled' } else { [string]$svc.Status }
[pscustomobject]@{disks=$disks; parts=$parts; vols=$vols; bl=$bl; bitlocker=$bitlocker; iscsi=$iscsi; sysdrive=$env:SystemDrive} |
  ConvertTo-Json -Depth 5 -Compress
"""


def inventar() -> dict:
    """Alle Datenträger mit Partitionen, Dateisystem, BitLocker- und Tropfen-Erkennung."""
    d = ps_json(_INVENTAR) or {}
    vols = {v["Pfad"].lower(): v for v in _liste(d.get("vols")) if v.get("Pfad")}
    bl = {b["Pfad"].lower(): b for b in _liste(d.get("bl")) if b.get("Pfad")}
    sysl = _l(d.get("sysdrive", "C"))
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
        if p.get("Disk") in by_nr:
            by_nr[p["Disk"]]["Teile"].append(p)
    return {"disks": disks, "bitlocker": bool(d.get("bitlocker")), "iscsi": d.get("iscsi", ""), "sys": sysl}


# ======================================================================================================
# Rohzugriff (DeviceIoControl)
# ======================================================================================================
IOCTL_DISK_GET_PARTITION_INFO_EX = 0x00070048
IOCTL_DISK_SET_PARTITION_INFO_EX = 0x0007C04C
IOCTL_DISK_GROW_PARTITION = 0x0007C0D0
IOCTL_DISK_UPDATE_PROPERTIES = 0x00070140
FSCTL_LOCK_VOLUME = 0x00090018
FSCTL_UNLOCK_VOLUME = 0x0009001C
FSCTL_DISMOUNT_VOLUME = 0x00090020
FSCTL_EXTEND_VOLUME = 0x000900F0
FSCTL_ALLOW_EXTENDED_DASD_IO = 0x00090083


def disk_pfad(nr: int) -> str:
    return f"\\\\.\\PhysicalDrive{int(nr)}"


def part_pfad(disk: int, part: int) -> str:
    return f"\\\\?\\GLOBALROOT\\Device\\Harddisk{int(disk)}\\Partition{int(part)}"


class Gesperrt:
    """Ein Laufwerk exklusiv sperren und abmelden (Windows lässt dann niemanden sonst darauf zugreifen)."""

    def __init__(self, pfad: str, erzwingen: bool = False):
        from tropfen.laufwerk import traeger as T
        self.T = T
        p = pfad.rstrip("\\")
        if len(p) == 2 and p[1] == ":":
            p = "\\\\.\\" + p
        self.h = T.win_open(p, write=True)
        self.gesperrt = False
        self.versuche = 0
        for _ in range(48):                    # bis 12 s: Virenscanner/Indexer lassen Dateien meist bald los
            self.versuche += 1
            try:
                T.ioctl(self.h, FSCTL_LOCK_VOLUME)
                self.gesperrt = True
                break
            except OSError:
                time.sleep(0.25)
        if not self.gesperrt and not erzwingen:
            T.k32.CloseHandle(self.h)
            raise WinFehler("Das Laufwerk wird gerade benutzt (offene Dateien oder Fenster). Bitte Programme, "
                            "Explorer-Fenster usw. auf diesem Laufwerk schließen und nochmal versuchen.")
        try:
            T.ioctl(self.h, FSCTL_DISMOUNT_VOLUME)
        except OSError:
            self.close()                       # Sperre nie offen liegen lassen
            raise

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


def verkleinern(disk: int, part: int, neue_groesse: int):
    ps("Resize-Partition -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART) -Size ([int64]$env:T_SIZE)",
       {"T_DISK": disk, "T_PART": part, "T_SIZE": neue_groesse}, timeout=3600)


def groesse_moeglich(disk: int, part: int) -> dict:
    return ps_json("Get-PartitionSupportedSize -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART) | "
                   "Select-Object SizeMin, SizeMax | ConvertTo-Json -Compress", {"T_DISK": disk, "T_PART": part})


def buchstabe_entfernen(disk: int, part: int, letter: str):
    if letter:
        ps("Remove-PartitionAccessPath -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART) "
           "-AccessPath ($env:T_L + ':\\')", {"T_DISK": disk, "T_PART": part, "T_L": letter})


def datentraeger_leeren(disk: int, stil: str = "GPT") -> int:
    """Ganzen Datenträger löschen, neu einrichten, eine Partition anlegen. Gibt die Partitionsnummer zurück."""
    out = ps("Clear-Disk -Number ([int]$env:T_DISK) -RemoveData -RemoveOEM -Confirm:$false -ErrorAction SilentlyContinue\n"
             "Initialize-Disk -Number ([int]$env:T_DISK) -PartitionStyle $env:T_STIL -ErrorAction SilentlyContinue\n"
             "$p = New-Partition -DiskNumber ([int]$env:T_DISK) -UseMaximumSize\n"
             "[string]$p.PartitionNumber", {"T_DISK": disk, "T_STIL": stil}, timeout=600)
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
# Wichtig für alle Skripte hier: eine Funktion gibt ein Feld mit EINEM Element als einzelnes Objekt zurück, und in
# Windows PowerShell 5.1 hat ein einzelnes CIM-Objekt kein .Count – deshalb beim Aufruf immer @(Funktion) schreiben.
_ABMELDEN = r"""
$script:fehler = @(); $script:trotzdem = @()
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
    try { & $w[1]; return } catch { $m = ($_.Exception.Message -replace '\s+', ' ').Trim() }
    Start-Sleep -Milliseconds 300
    if (-not (SitzungDa $id)) { $script:trotzdem += ($w[0] + ' ' + $m); return }
    $script:fehler += ($w[0] + ' ' + $m)
  }
}
"""


def iscsi_bereit():
    ps(_DIENST)


def verbinden(port: int, iqn: str, chap_name: str, chap_geheimnis: str, seriennr: str, timeout: int = 60) -> int:
    """Windows verbindet sich mit unserem Ziel. Gibt die Datenträgernummer der neuen Platte zurück."""
    out = ps(_ABMELDEN + _DIENST + r"""
Get-IscsiSession -ErrorAction SilentlyContinue | Where-Object { $_.TargetNodeAddress -eq $env:T_IQN } | ForEach-Object { Abmelden $_ }
try { New-IscsiTargetPortal -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) | Out-Null }
catch { Update-IscsiTargetPortal -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) | Out-Null }
Connect-IscsiTarget -NodeAddress $env:T_IQN -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) `
  -AuthenticationType ONEWAYCHAP -ChapUsername $env:T_USER -ChapSecret $env:T_CHAP -IsPersistent $false | Out-Null
$d = $null
for ($i = 0; $i -lt [int]$env:T_WAIT * 2; $i++) {
  $d = Get-Disk | Where-Object { ([string]$_.SerialNumber).Trim() -eq $env:T_SER } | Select-Object -First 1
  if ($d) { break }
  Start-Sleep -Milliseconds 500
  if ($i % 6 -eq 5) { Update-HostStorageCache }
}
if (-not $d) { throw "Die Tropfen-Platte ist in Windows nicht erschienen." }
if ($d.IsOffline) { Set-Disk -Number $d.Number -IsOffline $false }
if ($d.IsReadOnly) { Set-Disk -Number $d.Number -IsReadOnly $false }
[string]$d.Number
""", {"T_PORT": port, "T_IQN": iqn, "T_USER": chap_name, "T_CHAP": chap_geheimnis, "T_SER": seriennr,
      "T_WAIT": timeout}, timeout=timeout + 60)
    return int(out.strip().splitlines()[-1])


def trennen(port: int, iqn: str, seriennr: str = "") -> str:
    """Tropfen-Platte sauber abmelden: Sitzung merken, Platte offline (Windows schreibt alles weg, nichts kann neu
       einhängen), Sitzung auf mehreren Wegen abmelden und prüfen, dass sie DAUERHAFT weg ist (Windows zeigt eine
       Sitzung beim Offline-Setzen kurz nicht an). Wirft WinFehler, wenn Windows sie behält. Gibt einen Bericht zurück."""
    out = ps(_ABMELDEN + r"""
function Sitzungen { @(Get-IscsiSession -ErrorAction SilentlyContinue | Where-Object { $_.TargetNodeAddress -eq $env:T_IQN }) }
$vorher = @()
for ($i = 0; $i -lt 10 -and -not $vorher.Count; $i++) { $vorher = @(Sitzungen); if (-not $vorher.Count) { Start-Sleep -Milliseconds 200 } }
if ($env:T_SER) {
  $d = Get-Disk | Where-Object { ([string]$_.SerialNumber).Trim() -eq $env:T_SER } | Select-Object -First 1
  if ($d -and -not $d.IsOffline) { Set-Disk -Number $d.Number -IsOffline $true }
}
foreach ($s in $vorher) { Abmelden $s }
$leer = 0
for ($i = 0; $i -lt 50 -and $leer -lt 4; $i++) {
  Start-Sleep -Milliseconds 400
  $jetzt = @(Sitzungen)
  if ($jetzt.Count) { $leer = 0; if ($i % 8 -eq 7) { foreach ($s in $jetzt) { Abmelden $s } } } else { $leer++ }
}
if ($leer -lt 4) { throw ("Windows hat die Tropfen-Platte nicht abgemeldet. " + ($script:fehler -join ' | ')) }
Get-IscsiTargetPortal -ErrorAction SilentlyContinue | Where-Object { $_.TargetPortalAddress -eq '127.0.0.1' -and
  $_.TargetPortalPortNumber -eq [int]$env:T_PORT } | ForEach-Object {
  try { Remove-IscsiTargetPortal -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) -Confirm:$false } catch { } }
"$($vorher.Count)`t$($script:fehler -join ' | ')`t$($script:trotzdem -join ' | ')"
""", {"T_IQN": iqn, "T_PORT": port, "T_SER": seriennr}, timeout=240)
    n, fehler, trotzdem = ((out.strip().splitlines() or [""])[-1].split("\t") + ["", ""])[:3]
    return "\n".join([f"abgemeldet (Sitzungen vorher: {n})"] + _wege_zeilen(fehler, trotzdem))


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


def buchstabe_setzen(disk: int, part: int, wunsch: str = "") -> str:
    out = ps("$p = Get-Partition -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART)\n" + _BUCHSTABE +
             "[string](Get-Partition -DiskNumber ([int]$env:T_DISK) -PartitionNumber ([int]$env:T_PART)).DriveLetter",
             {"T_DISK": disk, "T_PART": part, "T_WUNSCH": (wunsch or "")[:1].upper()})
    return _l(out.strip().splitlines()[-1] if out.strip() else "")


def einbinden_windows(port: int, iqn: str, chap_name: str, chap_geheimnis: str, seriennr: str, wunsch: str = "",
                      fs: str = "", label: str = "", timeout: int = 60) -> dict:
    """Alles in EINEM PowerShell-Lauf (schneller): Dienst starten, alte Sitzung weg, verbinden, Platte über die
       Sitzung finden, online schalten, Partition abwarten, auf Wunsch formatieren, Buchstaben setzen.
       Gibt {"Disk", "Part", "Letter", "FS", "Pfad"} zurück (Pfad = \\\\?\\Volume{…}\\ zum Sperren beim Trennen)."""
    d = ps_json(_ABMELDEN + _DIENST + r"""
Get-IscsiSession -ErrorAction SilentlyContinue | Where-Object { $_.TargetNodeAddress -eq $env:T_IQN } | ForEach-Object { Abmelden $_ }
try { New-IscsiTargetPortal -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) | Out-Null }
catch { Update-IscsiTargetPortal -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) | Out-Null }
$sess = Connect-IscsiTarget -NodeAddress $env:T_IQN -TargetPortalAddress 127.0.0.1 -TargetPortalPortNumber ([int]$env:T_PORT) `
  -AuthenticationType ONEWAYCHAP -ChapUsername $env:T_USER -ChapSecret $env:T_CHAP -IsPersistent $false
$d = $null
for ($i = 0; $i -lt [int]$env:T_WAIT * 4 -and -not $d; $i++) {
  try { $d = Get-Disk -iSCSISession $sess -ErrorAction Stop | Select-Object -First 1 } catch { $d = $null }
  if (-not $d) { $d = Get-Disk | Where-Object { ([string]$_.SerialNumber).Trim() -eq $env:T_SER } | Select-Object -First 1 }
  if (-not $d) { Start-Sleep -Milliseconds 250; if ($i % 8 -eq 7) { Update-HostStorageCache } }
}
if (-not $d) { throw "Die Tropfen-Platte ist in Windows nicht erschienen." }
if ($d.IsOffline) { Set-Disk -Number $d.Number -IsOffline $false }
if ($d.IsReadOnly) { Set-Disk -Number $d.Number -IsReadOnly $false }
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
""" + _BUCHSTABE + r"""
$p = Get-Partition -DiskNumber $d.Number -PartitionNumber $p.PartitionNumber
$v = $p | Get-Volume -ErrorAction SilentlyContinue
[pscustomobject]@{ Disk=$d.Number; Part=$p.PartitionNumber; Letter=[string]$p.DriveLetter; FS=[string]$v.FileSystem;
  Pfad=[string]$v.Path } | ConvertTo-Json -Compress
""", {"T_PORT": port, "T_IQN": iqn, "T_USER": chap_name, "T_CHAP": chap_geheimnis, "T_SER": seriennr,
      "T_WAIT": timeout, "T_WUNSCH": (wunsch or "")[:1].upper(), "T_FS": fs, "T_LABEL": (label or "Tropfen")[:32]},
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


def bitlocker_entsperren(letter: str):
    """Windows-Dialog zum Entsperren eines BitLocker-Laufwerks."""
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "bdeunlock.exe")
    if os.path.exists(exe):
        subprocess.Popen([exe, f"{letter}:\\"], creationflags=CREATE_NO_WINDOW)


def explorer(letter: str):
    try:
        os.startfile(f"{letter}:\\")
    except OSError:
        pass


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
def dpapi(data: bytes, schuetzen: bool) -> bytes:
    import ctypes
    from ctypes import wintypes as wt

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    c32 = ctypes.WinDLL("crypt32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    buf = ctypes.create_string_buffer(data, len(data))
    inb = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = BLOB()
    ent = b"Tropfen-Laufwerk"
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
