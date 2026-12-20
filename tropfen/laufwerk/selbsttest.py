"""Selbsttest für Tropfen-Laufwerke unter Windows – NUR mit Testdateien, nie mit echten Laufwerken.

  python -m tropfen laufwerk-selbsttest [Ordner]     (mit Administratorrechten; tools/laufwerk_selbsttest.bat)

Ablauf (alles im Ordner, Standard: Desktop\\Tropfen-Laufwerk-Selbsttest):
  1. Container 256 MiB anlegen, einbinden, NTFS, Dateien schreiben/lesen, trennen, mit Passwort wieder einbinden
  2. Tropfen UNTER BitLocker: BitLocker auf dem Container-Laufwerk einschalten, trennen, wieder einbinden,
     BitLocker entsperren, Dateien prüfen (nur wenn diese Windows-Ausgabe BitLocker hat)
  3. Test-VHD (320 MiB, NTFS, Testdateien) OHNE Datenverlust verschlüsseln wie BitLocker, im Betrieb prüfen,
     mit Wiederherstellungsschlüssel öffnen, Tropfen wieder entfernen, Dateien direkt prüfen
Danach wird alles wieder entfernt (nur was der Test selbst angelegt hat). Protokoll: selbsttest-protokoll.txt"""
import hashlib, os, platform, sys, time, traceback

from tropfen.laufwerk import kopf as K, windows as W
from tropfen.laufwerk.dienst import IQN_PREFIX, Verwaltung, cfg_laden, cfg_speichern
from tropfen.version import VERSION

PW = "Selbsttest-Passwort-397"


class Lauf:
    def __init__(self, ordner: str):
        self.ordner = ordner
        os.makedirs(ordner, exist_ok=True)
        self.log_pfad = os.path.join(ordner, "selbsttest-protokoll.txt")
        self.f = open(self.log_pfad, "w", encoding="utf-8")
        self.ergebnisse = []

    def log(self, msg: str):
        line = f"{time.strftime('%H:%M:%S')}  {msg}"
        print(line, flush=True)
        self.f.write(line + "\n")
        self.f.flush()

    def ok(self, cond: bool, text: str):
        self.ergebnisse.append((bool(cond), text))
        self.log(("OK     " if cond else "FEHLER ") + text)
        return cond


def _dateien(root: str, n: int = 4, mib: int = 6) -> dict:
    out = {}
    os.makedirs(root, exist_ok=True)
    for i in range(n):
        data = os.urandom((i + 1) * mib * (1 << 20) // n + 777 * i)
        p = os.path.join(root, f"test{i}.bin")
        with open(p, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        out[f"test{i}.bin"] = hashlib.sha256(data).hexdigest()
    return out


def _pruefen(root: str, soll: dict) -> bool:
    for n, h in soll.items():
        try:
            with open(os.path.join(root, n), "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() != h:
                    return False
        except OSError:
            return False
    return True


def _trennen(L: Lauf, v: Verwaltung, e):
    """Normal trennen; hält z. B. der Virenscanner noch eine Testdatei offen, erzwingen (nur Testlaufwerke)."""
    iqn = IQN_PREFIX + e.uuid[:16]
    try:
        v.trennen(e)
    except W.WinFehler as ex:
        L.log(f"Hinweis: normales Trennen ging nicht ({ex}) – Testlaufwerk wird erzwungen getrennt")
        v.trennen(e, erzwingen=True)
    try:
        rest = W.ps("$n = 0; for ($i = 0; $i -lt 5; $i++) { $n = [Math]::Max($n, @(Get-IscsiSession -ErrorAction "
                    "SilentlyContinue | Where-Object { $_.TargetNodeAddress -eq $env:T_IQN }).Count); Start-Sleep "
                    "-Milliseconds 300 }; $n", {"T_IQN": iqn}).strip()
        L.ok(rest == "0", "Windows hat die Tropfen-Platte sauber abgemeldet (keine iSCSI-Sitzung mehr)")
    except W.WinFehler as ex:
        L.log(f"Sitzungen prüfen: {ex}")


def _warten(e, ziel: str, t: int = 900) -> bool:
    end = time.time() + t
    while time.time() < end:
        if e.lw.kopf.get("zustand") == ziel:
            return True
        if e.fehler:
            return False
        time.sleep(1)
    return False


def test_container(L: Lauf, v: Verwaltung):
    pfad = os.path.join(L.ordner, "selbsttest-container.tlw")
    e = None
    try:
        t0 = time.time()
        e, wh = v.neu_container(pfad, 256 << 20, "TTEST-C", PW, gruendlich=False, fs="NTFS")
        L.ok(bool(e.buchstabe), f"Container angelegt und als {e.buchstabe}: eingebunden ({time.time() - t0:.1f} s)")
        root = e.buchstabe + ":\\"
        soll = _dateien(os.path.join(root, "daten"))
        L.ok(_pruefen(os.path.join(root, "daten"), soll), "Dateien auf dem Container-Laufwerk geschrieben und gelesen")
        t0 = time.time()
        big = os.urandom(64 << 20)
        with open(os.path.join(root, "gross.bin"), "wb") as f:
            f.write(big)
            f.flush()
            os.fsync(f.fileno())
        dt = time.time() - t0
        L.log(f"Schreiben 64 MiB: {64 / max(dt, 0.001):.0f} MiB/s")
        _trennen(L, v, e)
        L.ok(not e.eingebunden and not os.path.exists(root + "daten"), "getrennt – Laufwerk ist weg")
        L.ok(not v.entsperren(e, "falsches Passwort"), "falsches Passwort wird abgelehnt")
        l2 = v.einbinden(e, PW)
        root = l2 + ":\\"
        ok = _pruefen(os.path.join(root, "daten"), soll)
        with open(os.path.join(root, "gross.bin"), "rb") as f:
            ok = ok and f.read() == big
        L.ok(ok, f"mit Passwort wieder eingebunden ({l2}:) – alle Daten heil")
        test_bitlocker_darauf(L, v, e, soll)
    finally:
        if e is not None:
            try:
                v.trennen(e, erzwingen=True)
            except Exception as ex:
                L.log(f"Aufräumen (trennen): {ex}")
            e.schliessen()
            v.container_merken(pfad, False)
        try:
            if os.path.exists(pfad):
                os.remove(pfad)
        except OSError as ex:
            L.log(f"Aufräumen: Container-Datei bleibt liegen: {ex}")


def test_bitlocker_darauf(L: Lauf, v: Verwaltung, e, soll: dict):
    """Tropfen UNTER BitLocker: BitLocker auf dem Tropfen-Laufwerk."""
    try:
        hat = W.ps("[string][bool](Get-Command Enable-BitLocker -ErrorAction SilentlyContinue)").strip() == "True"
    except W.WinFehler:
        hat = False
    if not hat:
        L.log("BitLocker gibt es auf dieser Windows-Ausgabe nicht – Test „unter BitLocker“ übersprungen")
        return
    l = e.buchstabe
    try:
        W.ps(r"""
Enable-BitLocker -MountPoint ($env:T_L + ':') -RecoveryPasswordProtector -EncryptionMethod XtsAes256 -UsedSpaceOnly -WarningAction SilentlyContinue | Out-Null
for ($i = 0; $i -lt 240; $i++) { $b = Get-BitLockerVolume -MountPoint ($env:T_L + ':'); if ($b.VolumeStatus -eq 'FullyEncrypted' -or $b.EncryptionPercentage -ge 100) { break }; Start-Sleep 1 }
""", {"T_L": l}, timeout=400)
        st = W.ps_json("Get-BitLockerVolume -MountPoint ($env:T_L + ':') | Select-Object @{n='S';e={[string]$_.VolumeStatus}},"
                       "EncryptionPercentage | ConvertTo-Json -Compress", {"T_L": l})
        L.ok(st and st.get("EncryptionPercentage", 0) >= 100, f"BitLocker auf dem Tropfen-Laufwerk eingeschaltet ({st})")
        rp = W.ps("((Get-BitLockerVolume -MountPoint ($env:T_L + ':')).KeyProtector | Where-Object { $_.KeyProtectorType "
                  "-eq 'RecoveryPassword' } | Select-Object -First 1).RecoveryPassword", {"T_L": l}).strip()   # nicht ins Protokoll
        _trennen(L, v, e)
        l2 = v.einbinden(e, PW)
        W.ps(r"""
for ($i = 0; $i -lt 20; $i++) { $b = Get-BitLockerVolume -MountPoint ($env:T_L + ':') -ErrorAction SilentlyContinue; if ($b) { break }; Start-Sleep 1 }
if ($b.LockStatus -eq 'Locked') { Unlock-BitLocker -MountPoint ($env:T_L + ':') -RecoveryPassword $env:T_RP | Out-Null }
""", {"T_L": l2, "T_RP": rp}, timeout=120)
        L.ok(_pruefen(os.path.join(l2 + ":\\", "daten"), soll),
             f"Tropfen UNTER BitLocker: getrennt, wieder eingebunden ({l2}:), BitLocker entsperrt, Daten heil")
        e.buchstabe = l2
    except Exception as ex:
        L.ok(False, f"BitLocker auf dem Tropfen-Laufwerk: {ex}")


def _vhd(L: Lauf, pfad: str, mib: int) -> dict:
    import tempfile
    script = (f'create vdisk file="{pfad}" maximum={mib} type=expandable\n'
              f'select vdisk file="{pfad}"\nattach vdisk\nconvert gpt\ncreate partition primary\n'
              f'format fs=ntfs quick label=TTEST\nassign\n')
    fd, sp = tempfile.mkstemp(suffix=".txt")
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(script)
    try:
        import subprocess
        r = subprocess.run(["diskpart.exe", "/s", sp], capture_output=True, timeout=300, creationflags=W.CREATE_NO_WINDOW)
        L.log("diskpart: " + r.stdout.decode("cp850", "replace").strip().replace("\r", "").replace("\n\n", "\n")[-500:])
    finally:
        os.remove(sp)
    time.sleep(2)
    d = W.ps_json(r"""
$d = Get-DiskImage -ImagePath $env:T_P | Get-Disk
$p = Get-Partition -DiskNumber $d.Number | Where-Object { $_.Type -eq 'Basic' } | Select-Object -First 1
[pscustomobject]@{ Disk=$d.Number; Part=$p.PartitionNumber; Letter=[string]$p.DriveLetter } | ConvertTo-Json -Compress
""", {"T_P": pfad})
    d["Letter"] = W._l(d.get("Letter"))
    return d


def _vhd_weg(L: Lauf, pfad: str):
    try:
        W.ps("Dismount-DiskImage -ImagePath $env:T_P | Out-Null", {"T_P": pfad})
    except W.WinFehler as ex:
        L.log(f"Aufräumen (VHD abmelden): {ex}")
    time.sleep(1)
    try:
        if os.path.exists(pfad):
            os.remove(pfad)
    except OSError as ex:
        L.log(f"Aufräumen: VHD bleibt liegen: {ex}")


def test_umwandeln(L: Lauf, v: Verwaltung):
    pfad = os.path.join(L.ordner, "selbsttest-laufwerk.vhdx")
    e = None
    try:
        d = _vhd(L, pfad, 320)
        L.ok(d.get("Letter"), f"Test-VHD angelegt: Datenträger {d['Disk']}, Partition {d['Part']}, {d.get('Letter')}:")
        root = d["Letter"] + ":\\"
        soll = _dateien(os.path.join(root, "daten"), n=6, mib=48)
        L.ok(_pruefen(os.path.join(root, "daten"), soll), "Testdateien (48 MiB) auf die normale NTFS-Partition geschrieben")
        time.sleep(3)                                   # Virenscanner die frischen Testdateien prüfen lassen
        inv = W.inventar()
        t0 = time.time()
        e, wh = v.umwandeln(d["Disk"], d["Part"], "TTEST-U", PW, inventar=inv, fortschritt=L.log)
        L.ok(e.buchstabe == d["Letter"], f"umgewandelt und sofort wieder da als {e.buchstabe}: ({time.time() - t0:.1f} s)")
        root = e.buchstabe + ":\\"
        L.ok(_pruefen(os.path.join(root, "daten"), soll), "Dateien gleich nach dem Umwandeln lesbar (Verschlüsselung läuft)")
        neu = os.urandom(5 << 20)
        with open(os.path.join(root, "waehrend.bin"), "wb") as f:
            f.write(neu)
        t0 = time.time()
        L.ok(_warten(e, "fertig"), f"Hintergrund-Verschlüsselung fertig ({time.time() - t0:.1f} s)")
        with open(os.path.join(root, "waehrend.bin"), "rb") as f:
            ok = f.read() == neu
        L.ok(ok and _pruefen(os.path.join(root, "daten"), soll), "nach der Verschlüsselung: alle Daten heil")
        from tropfen.laufwerk import traeger as T
        with T.oeffnen(W.disk_pfad(e.disk), bs=e.bs, base=e.offset, size=e.groesse, nur_lesen=True) as tr:
            roh = tr.read(0, 1 << 20)
        L.ok(b"NTFS    " not in roh[:512] and roh.count(0) < len(roh) // 2, "auf der Partition steht nur noch Geheimtext")
        try:
            L.log(f"Volume-Pfad der verschlüsselten Partition: {W.volume_pfad(e.disk, e.part) or 'keiner (versteckt)'}")
        except W.WinFehler as ex:
            L.log(f"Volume prüfen: {ex}")
        _trennen(L, v, e)
        part_ok = not any(p.get("Letter") == d["Letter"] for dk in W.inventar()["disks"] for p in dk["Teile"])
        L.ok(part_ok, "getrennt: Windows zeigt die verschlüsselte Partition nicht als Laufwerk")
        l2 = v.einbinden(e, wh)
        L.ok(_pruefen(os.path.join(l2 + ":\\", "daten"), soll), f"mit dem Wiederherstellungsschlüssel geöffnet ({l2}:)")
        v.entfernen_starten(e)
        t0 = time.time()
        while time.time() - t0 < 900 and not e.fehler and e.meldung != "entschluesselt":
            time.sleep(1)
        L.ok(e.meldung == "entschluesselt", f"Tropfen entfernen: im Betrieb entschlüsselt ({time.time() - t0:.1f} s)")
        e.meldung = ""
        l3 = v.entfernen_abschliessen(e)
        time.sleep(2)
        root = (l3 or d["Letter"]) + ":\\"
        ok = _pruefen(os.path.join(root, "daten"), soll)
        with open(os.path.join(root, "waehrend.bin"), "rb") as f:
            ok = ok and f.read() == neu
        L.ok(ok, f"Tropfen entfernt: normales NTFS-Laufwerk {l3}: mit allen Daten")
        e = None
        # Notfall-Weg: steht der Typ (wie nach einem gescheiterten Abschluss) noch auf „Tropfen“, zeigt Tropfen die
        # Partition als „schon entschlüsselt“ und macht sie auf Wunsch wieder sichtbar – ohne die Daten anzufassen
        try:
            vp = W.volume_pfad(d["Disk"], d["Part"])
            if vp:
                W.Gesperrt(vp, erzwingen=True).close()
            W.buchstabe_entfernen(d["Disk"], d["Part"], l3 or d["Letter"])
            W.tropfen_typ(d["Disk"], d["Part"], W.partition_info(d["Disk"], d["Part"]))
            time.sleep(2)
            ek = next((x for x in v.suchen(W.inventar()) if x.quelle == "partition" and x.disk == d["Disk"]
                       and x.part == d["Part"]), None)
            L.ok(ek is not None and ek.fehler_art == "klartext",
                 "Notfall: versteckte, schon entschlüsselte Partition wird erkannt")
            if ek is not None and ek.fehler_art == "klartext":
                l4 = v.sichtbar_machen(ek)
                time.sleep(2)
                L.ok(bool(l4) and _pruefen(os.path.join(l4 + ":\\", "daten"), soll),
                     f"Notfall: „Wieder als normales Laufwerk zeigen“ – {l4}: mit allen Daten")
        except Exception as ex:
            L.ok(False, f"Notfall-Weg „wieder sichtbar“: {ex}")
    finally:
        if e is not None:
            try:
                v.trennen(e, erzwingen=True)
            except Exception as ex:
                L.log(f"Aufräumen (trennen): {ex}")
            e.schliessen()
        _vhd_weg(L, pfad)


def main(argv=None) -> int:
    argv = argv or []
    ordner = argv[0] if argv else os.path.join(os.path.expanduser("~"), "Desktop", "Tropfen-Laufwerk-Selbsttest")
    L = Lauf(os.path.abspath(ordner))
    L.log(f"Tropfen {VERSION} – Laufwerk-Selbsttest")
    L.log(f"Windows {platform.version()} {platform.machine()}, Python {sys.version.split()[0]}")
    if not W.WIN:
        L.log("Nur unter Windows.")
        return 2
    if not L.ok(W.ist_admin(), "Administratorrechte"):
        return 1
    try:
        from tropfen.laufwerk import xts
        L.log(f"numpy: {'ja' if xts.np is not None else 'nein (langsamer)'}")
        inv = W.inventar()
        L.log(f"iSCSI-Dienst: {inv.get('iscsi')}, BitLocker: {inv.get('bitlocker')}, Datenträger: {len(inv['disks'])}")
        L.log("Aufräumen vorher: " + W.aufraeumen(nur_tote=True))
    except Exception as ex:
        L.ok(False, f"Bestandsaufnahme: {ex}")
    cfg_alt = cfg_laden()
    try:
        iscsi_vorher = W.ps("[string](Get-Service MSiSCSI).Status").strip()
    except W.WinFehler:
        iscsi_vorher = ""
    v = Verwaltung(log=L.log)
    for name, fn in (("Container", test_container), ("Umwandeln wie BitLocker", test_umwandeln)):
        L.log(f"--- {name} ---")
        try:
            fn(L, v)
        except Exception as ex:
            L.ok(False, f"{name}: {ex}")
            L.log(traceback.format_exc())
    L.log("--- Nur ein Laufwerke-Fenster ---")
    try:
        from tropfen.gui import laufwerke as G
        if G.einzig():
            import subprocess
            wurzel = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            r = subprocess.run([sys.executable, "-c", "from tropfen.gui import laufwerke as G; print(G.einzig())"],
                               capture_output=True, text=True, timeout=120, cwd=wurzel,
                               creationflags=W.CREATE_NO_WINDOW)
            L.ok(r.stdout.strip() == "False", "nur ein Laufwerke-Fenster: ein zweiter Start wird erkannt"
                 + ("" if r.stdout.strip() == "False" else f" ({(r.stdout + r.stderr).strip()[-200:]})"))
            G.einzig_freigeben()                    # das echte Fenster darf danach wieder starten
        else:
            L.log("Ein Laufwerke-Fenster ist gerade offen – diese Prüfung wird übersprungen")
    except Exception as ex:
        L.ok(False, f"Nur ein Laufwerke-Fenster: {ex}")
    L.log("--- Autostart beim Anmelden ---")
    try:
        vorher = W.autostart_an()
        W.autostart_setzen(True)
        an = W.autostart_an()
        if not vorher:
            W.autostart_setzen(False)
        L.ok(an and (vorher or not W.autostart_an()), "Aufgabe „Tropfen Laufwerke“ anlegen und wieder entfernen")
    except Exception as ex:
        L.ok(False, f"Autostart: {ex}")
    try:
        cfg_speichern(cfg_alt)
        L.log("Aufräumen am Ende: " + W.aufraeumen(nur_tote=True))
        if iscsi_vorher == "Stopped":                      # Dienst wieder so wie vorher
            W.ps("Stop-Service MSiSCSI -ErrorAction SilentlyContinue")
    except Exception:
        pass
    bad = [t for ok, t in L.ergebnisse if not ok]
    L.log(f"=== {len(L.ergebnisse) - len(bad)}/{len(L.ergebnisse)} OK" + (" – FEHLER: " + "; ".join(bad) if bad else " – ALLES OK"))
    L.f.close()
    return 1 if bad else 0
