"""(3.9.7) Wie geht es der Festplatte? Vor dem Verschlüsseln eines Laufwerks liest Tropfen die Selbstüberwachung (SMART) des Datenträgers: Beim Umwandeln
wird jede belegte Stelle gelesen und neu geschrieben. Eine Platte, die gerade kaputtgeht, übersteht das vielleicht nicht – dann zuerst sichern.

Windows: Get-PhysicalDisk (Gesamturteil von Windows), Get-StorageReliabilityCounter (Fehler, Verschleiß, Stunden, Temperatur) und die Ausfall-Vorhersage
MSStorageDriver_FailurePredictStatus. Linux: udisksctl (liest SMART ohne Administratorrechte), sonst smartctl. Viele USB-Gehäuse geben nichts davon
weiter: Dann heißt es ehrlich „unbekannt“. Hier wird nur gelesen, nie etwas verändert."""
import json, os, re, shutil, subprocess, sys

WIN = sys.platform.startswith("win")
GUT, ACHTUNG, SCHLECHT, UNBEKANNT = "gut", "achtung", "schlecht", "unbekannt"

_SKRIPT = r"""
$nr = [int]$env:T_DISK
$d = Get-PhysicalDisk | Where-Object { $_.DeviceId -eq [string]$nr } | Select-Object -First 1
$r = $null; if ($d) { try { $r = $d | Get-StorageReliabilityCounter -ErrorAction Stop } catch { } }
$v = $null
try {
  $pnp = [string](Get-CimInstance Win32_DiskDrive -Filter "Index=$nr" -ErrorAction Stop).PNPDeviceID
  $v = Get-CimInstance -Namespace root/wmi -ClassName MSStorageDriver_FailurePredictStatus -ErrorAction Stop |
    Where-Object { $pnp -and ([string]$_.InstanceName).StartsWith($pnp, [StringComparison]::OrdinalIgnoreCase) } | Select-Object -First 1
} catch { }
[pscustomobject]@{ da=[bool]$d; urteil=[string]$d.HealthStatus; betrieb=[string]($d.OperationalStatus -join ', '); art=[string]$d.MediaType;
  stunden=$r.PowerOnHours; temperatur=$r.Temperature; grenze=$r.TemperatureMax; verschleiss=$r.Wear; lesen=$r.ReadErrorsUncorrected; schreiben=$r.WriteErrorsUncorrected;
  vorhersage=$(if ($v) { [bool]$v.PredictFailure } else { $null }) } | ConvertTo-Json -Compress"""


def _t(text: str) -> str:
    """Nur ein Zeichen für tools/i18n_extract.py: Diesen Text übersetzt erst das Fenster."""
    return text


HEISS = _t("Sie ist gerade {0} °C heiß.")


def _zahl(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0 else None


def zu_heiss(d: dict) -> bool:
    """Eine SSD wird beim Arbeiten viel wärmer als eine Festplatte mit Scheiben (70 °C sind bei ihr noch normal). Sagt der Datenträger
       selbst, dass er mehr verträgt, zählt das."""
    n, eigen = _zahl(d.get("temperatur")), _zahl(d.get("grenze"))
    grenze = {"hdd": 60, "ssd": 75}.get(str(d.get("art") or "").lower(), 70)
    return n is not None and n >= max(grenze, eigen if eigen is not None and eigen <= 110 else 0)


def urteil(d: dict) -> dict:
    """Aus den gelesenen Werten: {"stand": gut/achtung/schlecht/unbekannt, "gruende": [(Satz, Zahl oder None)], "stunden": …, "temperatur": …}"""
    gruende, stand = [], GUT if d.get("urteil") or d.get("vorhersage") is not None else UNBEKANNT

    def dazu(s: str, text: str, n=None):
        nonlocal stand
        gruende.append((text, n)); stand = s if s == SCHLECHT or stand != SCHLECHT else stand
    if d.get("vorhersage"): dazu(SCHLECHT, _t("Sie sagt selbst voraus, dass sie bald ausfällt."))
    u = str(d.get("urteil") or "").lower()
    if u in ("unhealthy", "2"): dazu(SCHLECHT, _t("Das System meldet sie als defekt."))
    elif u in ("warning", "1"): dazu(ACHTUNG, _t("Das System meldet eine Warnung für sie."))
    for feld, text in (("lesen", _t("Sie konnte schon {0} Stellen nicht mehr lesen.")), ("schreiben", _t("Sie konnte schon {0} Stellen nicht mehr beschreiben.")),
                       ("sektoren", _t("{0} Stellen sind defekt oder warten auf Ersatz."))):
        n = _zahl(d.get(feld))
        if n: dazu(ACHTUNG, text, int(n))
    n = _zahl(d.get("verschleiss"))
    if n is not None and n >= 90: dazu(SCHLECHT if n >= 100 else ACHTUNG, _t("Ihr Speicher ist zu {0} % abgenutzt."), int(n))
    if zu_heiss(d): dazu(ACHTUNG, HEISS, int(d["temperatur"]))
    return {"stand": stand, "gruende": gruende, "stunden": _zahl(d.get("stunden")), "temperatur": _zahl(d.get("temperatur")) or None}


def nur_heiss(x: dict) -> bool:
    """Ihr fehlt sonst nichts: Heiß ist nicht dasselbe wie krank."""
    return x["stand"] == ACHTUNG and [g for g, _n in x["gruende"]] == [HEISS]


def satz(x: dict) -> tuple:
    """Eine Zeile für das Fenster (übersetzt) und ihre Farbe"""
    from tropfen.i18n import t
    std = x.get("stunden")
    if x["stand"] == UNBEKANNT: return t("Zustand der Festplatte: Sie sagt nichts darüber (bei vielen USB-Gehäusen ist das so)."), "mut"
    if x["stand"] == GUT: return t("Zustand der Festplatte: gut.") + (" " + t("Sie lief bisher {0} Stunden.").replace("{0}", str(int(std))) if std else ""), "mut"
    if nur_heiss(x): return t("Achtung, die Festplatte ist gerade sehr heiß: {0} °C.").replace("{0}", str(x["gruende"][0][1])), "warn"
    return (t("Achtung, die Festplatte ist nicht mehr gesund.") if x["stand"] == ACHTUNG else t("Achtung, diese Festplatte geht kaputt.")) + " " + " ".join(t(g).replace("{0}", str(n)) for g, n in x["gruende"]), \
        "warn" if x["stand"] == ACHTUNG else "err"


# ---------------------------------------------------------------- Linux
def _aus_udisks(text: str) -> dict:
    """Ausgabe von „udisksctl info -d …“ → Werte (nur, was dort wirklich steht)"""
    f = {m[1]: m[2].strip() for m in re.finditer(r"^\s*([A-Za-z0-9]+):[ \t]*(.*)$", text, re.M)}
    d = {}

    def zahl(name):
        m = re.match(r"-?\d+(\.\d+)?", f.get(name, "")); return float(m[0]) if m else None
    if f.get("SmartSupported") == "true" and f.get("SmartUpdated", "0") != "0":
        d["vorhersage"] = f.get("SmartFailing") == "true"
        d["sektoren"], s, k = zahl("SmartNumBadSectors"), zahl("SmartPowerOnSeconds"), zahl("SmartTemperature")
        d["stunden"] = s // 3600 if s else None; d["temperatur"] = k - 273.15 if k else None
    if "SmartCriticalWarning" in f:                              # NVMe
        w = f["SmartCriticalWarning"].strip()
        d["vorhersage"] = w not in ("", "0", "[]")
        k = zahl("SmartTemperature"); d["stunden"] = zahl("SmartPowerOnHours"); d["temperatur"] = k - 273 if k else None
        if zahl("PercentUsed") is not None: d["verschleiss"] = zahl("PercentUsed")
    return d


def _aus_smartctl(text: str) -> dict:
    """Ausgabe von „smartctl -j -H -A“"""
    try: o = json.loads(text)
    except ValueError: return {}
    d = {}
    if isinstance(o.get("smart_status"), dict) and isinstance(o["smart_status"].get("passed"), bool): d["vorhersage"] = not o["smart_status"]["passed"]
    d["stunden"], d["temperatur"] = (o.get("power_on_time") or {}).get("hours"), (o.get("temperature") or {}).get("current")
    n = o.get("nvme_smart_health_information_log") or {}
    if n: d["verschleiss"], d["lesen"] = n.get("percentage_used"), n.get("media_errors")
    roh = {x.get("id"): (x.get("raw") or {}).get("value") for x in (o.get("ata_smart_attributes") or {}).get("table", [])}
    schlecht = [roh[i] for i in (5, 197, 198) if isinstance(roh.get(i), int)]
    if schlecht: d["sektoren"] = max(schlecht)
    return d


def _art(geraet: str) -> str:
    """Linux: „HDD“ (dreht sich) oder „SSD“, sonst leer"""
    try:
        with open(f"/sys/class/block/{os.path.basename(geraet)}/queue/rotational", encoding="ascii") as f: return {"1": "HDD", "0": "SSD"}.get(f.read().strip(), "")
    except OSError: return ""


def _linux(geraet: str) -> dict:
    u = dict(os.environ, LC_ALL="C")

    def lauf(*befehl):
        try: return subprocess.run(befehl, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", env=u, timeout=20).stdout
        except (OSError, subprocess.SubprocessError): return ""
    if shutil.which("udisksctl"):
        m = re.search(r"^\s*Drive:\s*'?(/org/freedesktop/UDisks2/drives/([^'\s]+))'?", lauf("udisksctl", "info", "-b", geraet), re.M)
        d = _aus_udisks(lauf("udisksctl", "info", "-d", m[2])) if m else {}
        if d: return {**d, "art": _art(geraet)}
    d = _aus_smartctl(lauf("smartctl", "-j", "-H", "-A", geraet)) if shutil.which("smartctl") else {}
    return {**d, "art": _art(geraet)} if d else {}


def geraet_von(pfad: str) -> str:
    """Linux: Datenträger, auf dem diese Datei oder dieser Ordner liegt (/dev/…), oder leer"""
    try:
        st = os.stat(pfad); ziel = os.path.realpath(f"/sys/dev/block/{os.major(st.st_dev)}:{os.minor(st.st_dev)}")
    except (OSError, AttributeError): return ""
    if not os.path.isdir(ziel): return ""
    if os.path.exists(os.path.join(ziel, "partition")): ziel = os.path.dirname(ziel)
    return "/dev/" + os.path.basename(ziel)


def roh(nr: int) -> dict:
    """Windows: was das System über diesen Datenträger weiß, ungedeutet"""
    from tropfen.laufwerk import windows as W
    return W.ps_json(_SKRIPT, {"T_DISK": int(nr)}, timeout=60) or {}


def lesen(ziel) -> dict:
    """ziel: Nummer des Datenträgers (Windows) oder Gerät, z. B. /dev/sda (Linux) → urteil(…). Wirft nie: Geht es nicht, ist der Stand „unbekannt“."""
    try:
        return urteil(roh(ziel) if WIN else _linux(str(ziel)) if ziel else {})
    except Exception:                                              # nur eine Hilfe: Sie darf nie das Verschlüsseln verhindern
        return urteil({})
