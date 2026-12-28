"""Selbsttest für Tropfen-Laufwerke unter Windows – NUR mit Testdateien, nie mit echten Laufwerken.

  python -m tropfen laufwerk-selbsttest [Ordner]     (mit Administratorrechten; tools/laufwerk_selbsttest.bat)

Ablauf (alles im Ordner, Standard: Desktop\\Tropfen-Laufwerk-Selbsttest):
  1. Container 256 MiB anlegen (S1 → S2 → S3 mit einem Test-Schlüsselbund), einbinden, NTFS, Dateien schreiben/lesen,
     trennen, falscher Schlüsselbund wird abgelehnt, mit dem Schlüsselbund wieder einbinden
  2. Tropfen UNTER BitLocker: BitLocker auf dem Container-Laufwerk einschalten, trennen, wieder einbinden,
     BitLocker entsperren, Dateien prüfen (nur wenn diese Windows-Ausgabe BitLocker hat)
  3. Test-VHD (320 MiB, NTFS, Testdateien) OHNE Datenverlust verschlüsseln wie BitLocker: zuerst „wird benutzt“
     (eine offene Datei, ein Explorer-Fenster – erkennen, Explorer-Fenster schließen, „Trotzdem übernehmen“ wie
     chkdsk /X), im Betrieb prüfen, mit dem Wiederherstellungsschlüssel (512 Zeichen) öffnen, Tropfen wieder entfernen,
     Dateien direkt prüfen
  4. Zwei gleich große Test-Platten: eine auswählen, dann beide mit vertauschten Nummern wieder anschließen – verschlüsselt wird
     trotzdem die gewählte, die andere bleibt, wie sie ist. Sperren, während ein fremdes Programm die Platte offen hält
  5. Partition und ganzen Datenträger neu einrichten (Test-VHD, alles darauf wird gelöscht), wiederfinden, entsperren
  6. Ordner wie BitLocker (auf einer Test-VHD): Ordner mit Testdateien an seinem Platz verschlüsseln, ist ein
     Bereitstellungspunkt, sperren (Ordner leer bis auf Hinweis, Schreiben verboten), entsperren, Ordnerschutz entfernen
  7. Eine 24-TB-Platte (Test-VHD, belegt nur, was wirklich geschrieben wird) ganz umwandeln und zurück, mit Dateien über 2 und
     16 TiB hinweg – dort würden 32-Bit-Zahlen überlaufen
Danach wird alles wieder entfernt (nur was der Test selbst angelegt hat). Protokoll: selbsttest-protokoll.txt"""
import hashlib, os, platform, struct, subprocess, sys, time, traceback

from tropfen.laufwerk import windows as W
from tropfen.laufwerk.ablage import Ablage
from tropfen.laufwerk.dienst import IQN_PREFIX, Verwaltung, cfg_laden, cfg_speichern
from tropfen.version import VERSION

def _test_bund() -> dict:
    """Zufälliger Test-Schlüsselbund (nur für die Testlaufwerke, die am Ende wieder gelöscht werden)."""
    from tropfen.core.keys import parse_extra
    zusatz = "hex:" + os.urandom(64).hex()
    return {"s1_master": "T1-" + os.urandom(9).hex(), "s2_master": "T2-" + os.urandom(9).hex(),
            "s3_master": "T3-" + os.urandom(9).hex(), "extra_text": zusatz, "extra": parse_extra(zusatz)}


BUND = _test_bund()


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
        e, wh = v.neu_container(pfad, 256 << 20, "TTEST-C", BUND, gruendlich=False, fs="NTFS")
        L.ok(bool(e.buchstabe) and e.lw.format == 3,
             f"Container (S1 → S2 → S3) angelegt und als {e.buchstabe}: eingebunden ({time.time() - t0:.1f} s)")
        root = e.buchstabe + ":\\"
        soll = _dateien(os.path.join(root, "daten"))
        L.ok(_pruefen(os.path.join(root, "daten"), soll), "Dateien auf dem Container-Laufwerk geschrieben und gelesen")
        test_vergleich(L, root, soll)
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
        falsch = dict(BUND, s3_master=BUND["s3_master"] + "x")
        L.ok(not v.entsperren(e, falsch) and not v.entsperren(e, "irgendein Passwort"),
             "falscher Schlüsselbund (nur Master S3 anders) und ein einzelnes Passwort werden abgelehnt")
        l2 = v.einbinden(e, BUND)
        root = l2 + ":\\"
        ok = _pruefen(os.path.join(root, "daten"), soll)
        with open(os.path.join(root, "gross.bin"), "rb") as f:
            ok = ok and f.read() == big
        L.ok(ok, f"mit dem Schlüsselbund wieder eingebunden ({l2}:) – alle Daten heil")
        v.auto_an(e)
        _trennen(L, v, e)
        geheim = v.auto_geheimnis(e)
        L.ok(isinstance(geheim, bytes) and v.auto_hat(e) and v.entsperren(e, geheim), "automatisch entsperren mit dem Windows-Konto (DPAPI)")
        root = v.einbinden(e) + ":\\"
        v.auto_aus(e)
        L.ok(_pruefen(os.path.join(root, "daten"), soll) and not v.auto_hat(e) and v.auto_geheimnis(e) is None, "… und wieder abgeschaltet")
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


def test_geheimfach(L: Lauf, v: Verwaltung):
    """(3.9.7) Zusatz-Schichten (Format 6), exFAT und darin ein Geheimfach: beide Schlüsselbunde, echte Dateien, Schutz beim Vollschreiben."""
    pfad, e, innen = os.path.join(L.ordner, "selbsttest-fach.tlw"), None, dict(_test_bund(), name="")
    try:
        t0 = time.time()
        e, _wh = v.neu_container(pfad, 320 << 20, "TTEST-F", BUND, fs="exFAT", mit_wh=False, zusatz=True)
        root = e.buchstabe + ":\\"
        L.ok(bool(e.buchstabe) and e.lw.format == 6 and W.dateisystem_von(root)[0].upper() == "EXFAT", f"Container mit Zusatz-Schichten und exFAT als {e.buchstabe}: ({time.time() - t0:.1f} s)")
        soll = _dateien(os.path.join(root, "daten"), n=3, mib=9)
        platz, t0 = v.fach_platz(e), time.time()
        L.ok(200 << 20 < platz < 288 << 20 and not e.eingebunden, f"Platz für ein Geheimfach: {platz >> 20} MiB")
        v.fach_anlegen(e, 160 << 20, innen, mit_wh=False, fs="NTFS")
        root = e.buchstabe + ":\\"
        L.ok(e.fach and W.dateisystem_von(root)[0].upper() == "NTFS" and not os.path.exists(root + "daten"), f"Geheimfach angelegt und als {e.buchstabe}: offen ({time.time() - t0:.1f} s)")
        geheim = _dateien(os.path.join(root, "geheim"), n=4, mib=20)
        _trennen(L, v, e)
        root = v.einbinden(e, BUND) + ":\\"
        L.ok(not e.fach and _pruefen(os.path.join(root, "daten"), soll) and not os.path.exists(root + "geheim"), "mit dem Schlüsselbund für außen: nur die äußeren Dateien, alle heil")
        _trennen(L, v, e)
        root = v.einbinden(e, innen) + ":\\"
        L.ok(e.fach and _pruefen(os.path.join(root, "geheim"), geheim) and not os.path.exists(root + "daten"), "mit dem anderen: das Geheimfach, alles da")
        _trennen(L, v, e)
        L.ok(v.entsperren(e, BUND, innen) and e.lw.schutz is not None, "außen entsperrt, Geheimfach geschützt")
        root = v.einbinden(e) + ":\\"
        try:
            with open(root + "voll.bin", "wb", buffering=0) as f:
                for _ in range(260):
                    f.write(os.urandom(1 << 20))
                os.fsync(f.fileno())
            geschrieben = "ohne Fehler"
        except OSError as ex:
            geschrieben = str(ex)
        for _ in range(60):                                   # Windows schreibt manches erst später weg
            if e.lw.schutz_an: break
            time.sleep(0.5)
        L.ok(e.lw.schutz_an, f"außen vollgeschrieben: Tropfen hält vor dem Geheimfach an ({geschrieben[:80]})")
        try:
            v.trennen(e, erzwingen=True)
        except Exception as ex:
            L.log(f"Trennen nach dem Schutz: {ex}")
            v.trennen(e, erzwingen=True)
        root = v.einbinden(e, innen) + ":\\"
        L.ok(e.fach and _pruefen(os.path.join(root, "geheim"), geheim), "das Geheimfach ist danach noch ganz heil")
        _trennen(L, v, e)
        v.entsperren(e, innen)
        v.fach_loeschen(e)
        L.ok(not v.entsperren(e, innen) and not v.entsperren(e, innen) and v.entsperren(e, BUND), "Geheimfach gelöscht: nur noch der äußere Teil geht auf")
        v.zusperren(e)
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


def test_gesundheit(L: Lauf, v: Verwaltung):
    """(3.9.7) Zustand der Festplatten lesen. Virtuelle Platten sagen oft nichts – dann muss es ehrlich „unbekannt“ heißen."""
    from tropfen.laufwerk import gesundheit as H
    for d in W.inventar()["disks"]:
        t0, roh = time.time(), H.roh(d["Number"])
        x = H.lesen(d["Number"])
        L.log(f"Datenträger {d['Number']} ({d['Name']}): {roh}")
        L.ok(isinstance(roh, dict) and x["stand"] in (H.GUT, H.ACHTUNG, H.SCHLECHT, H.UNBEKANNT), f"Zustand von Datenträger {d['Number']}: {H.satz(x)[0]} ({time.time() - t0:.1f} s)")


def test_vergleich(L: Lauf, root: str, soll: dict):
    """(3.9.7) Ordnerschutz entfernen: Bestand und Vergleich mit einem ganzen Laufwerk als Quelle. Davon hängt ab, ob der Container
       gelöscht wird – der Vergleich muss eine andere Datei wirklich finden."""
    from tropfen.laufwerk import ordner as O
    ziel = os.path.join(L.ordner, "vergleich")
    try:
        dateien, ordner = O.bestand(root)
        L.ok(set(dateien) == {"daten\\" + n for n in soll} and ordner == {"daten"},
             f"Bestand eines Laufwerks: nur die eigenen Dateien, ohne Laufwerk davor ({sorted(dateien)[:2]}, {sorted(ordner)})")
        O.kopieren(root, ziel, L.log)
        L.ok(O.vergleichen(root, ziel, dateien, ordner) == [] and not os.stat(ziel).st_file_attributes & 0x6,
             "vom Laufwerk in einen Ordner kopiert: alles gleich, der Ordner ist sichtbar")
        with open(os.path.join(ziel, "daten", "test1.bin"), "r+b") as f:
            f.seek(1000)
            f.write(b"anders")
        L.ok([r for r, _g in O.vergleichen(root, ziel, dateien, ordner)] == ["daten\\test1.bin"], "eine veränderte Datei fällt beim Vergleichen auf")
        O.sichern(ziel)
    except Exception as ex:
        L.ok(False, f"Kopieren und Vergleichen: {ex}")
        L.log(traceback.format_exc())
    finally:
        import shutil
        shutil.rmtree(ziel, ignore_errors=True)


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
        l2 = v.einbinden(e, BUND)
        W.ps(r"""
for ($i = 0; $i -lt 20; $i++) { $b = Get-BitLockerVolume -MountPoint ($env:T_L + ':') -ErrorAction SilentlyContinue; if ($b) { break }; Start-Sleep 1 }
if ($b.LockStatus -eq 'Locked') { Unlock-BitLocker -MountPoint ($env:T_L + ':') -RecoveryPassword $env:T_RP | Out-Null }
""", {"T_L": l2, "T_RP": rp}, timeout=120)
        L.ok(_pruefen(os.path.join(l2 + ":\\", "daten"), soll),
             f"Tropfen UNTER BitLocker: getrennt, wieder eingebunden ({l2}:), BitLocker entsperrt, Daten heil")
        e.buchstabe = l2
    except Exception as ex:
        L.ok(False, f"BitLocker auf dem Tropfen-Laufwerk: {ex}")


def test_fat32(L: Lauf, v: Verwaltung):
    """(3.9.7) Viele USB-Sticks haben FAT32: dort geht kein Container ab 4 GB – mit einer Meldung, die man versteht."""
    from tropfen.laufwerk import traeger as T
    pfad = os.path.join(L.ordner, "selbsttest-fat32.vhdx")
    try:
        d = _vhd(L, pfad, 5000, fs="fat32")
        c = d["Letter"] + ":\\gross.tlw"
        try:
            T.container_anlegen(c, (4 << 30) + (64 << 20))
            L.ok(False, "FAT32: Container über 4 GB hätte abgelehnt werden müssen")
        except T.TraegerFehler as ex:
            L.ok("FAT32" in str(ex) and not os.path.exists(c), f"FAT32: Container über 4 GB wird verständlich abgelehnt ({str(ex)[:60]} …)")
    finally:
        _vhd_weg(L, pfad)


def test_neu(L: Lauf, v: Verwaltung):
    """(3.9.7) Neu einrichten – alles darauf wird gelöscht: zuerst nur die Partition, dann der ganze Datenträger (Test-VHD)."""
    pfad = os.path.join(L.ordner, "selbsttest-neu.vhdx")
    e = None
    try:
        d = _vhd(L, pfad, 260)
        with open(d["Letter"] + ":\\alt.txt", "w") as f:
            f.write("wird geloescht")
        for ganz, was in ((False, "Partition"), (True, "ganzer Datenträger")):
            t0 = time.time()
            v.schonend_setzen(ganz)                       # beim zweiten Mal im Hintergrund-Modus von Windows
            e, wh = v.neu_partition(_ken(d, ganz), "TTEST-N", BUND, gruendlich=ganz, fortschritt=L.log, zusatz=ganz)
            root = e.buchstabe + ":\\"
            L.ok(bool(e.buchstabe) and os.path.isdir(root) and not os.path.exists(root + "alt.txt") and not os.path.exists(root + "daten"),
                 f"{was} neu eingerichtet, leer, als {e.buchstabe}: eingebunden ({time.time() - t0:.1f} s)")
            soll = _dateien(os.path.join(root, "daten"), n=3, mib=6)
            if ganz:
                L.ok(_warten(e, "fertig"), "gründlich und schonend: auch der freie Platz ist verschlüsselt")
                v.schonend_setzen(False)
            _trennen(L, v, e)
            nr = e.disk
            e.schliessen()
            e = next((x for x in v.suchen(W.inventar()) if x.quelle == "partition" and x.disk == nr and x.lw is not None), None)
            if not L.ok(e is not None, f"{was}: nach dem Trennen am Partitionstyp wiedergefunden"):
                return
            l = v.einbinden(e, wh if ganz else BUND)
            L.ok(_pruefen(os.path.join(l + ":\\", "daten"), soll), f"{was}: wieder entsperrt, alle Dateien da")
            _trennen(L, v, e)
            e.schliessen()
            v.eintraege.remove(e)
            e = None
    finally:
        if e is not None:
            try:
                v.trennen(e, erzwingen=True)
            except Exception as ex:
                L.log(f"Aufräumen (trennen): {ex}")
            e.schliessen()
        _vhd_weg(L, pfad)


def test_ordner(L: Lauf, v: Verwaltung):
    """(3.9.7) Ordner wie BitLocker – echtes NTFS, echter Bereitstellungspunkt, echter Schreibschutz."""
    from tropfen.laufwerk import ordner as O, traeger as T
    pfad = os.path.join(L.ordner, "selbsttest-ordner.vhdx")
    e = None
    try:
        d = _vhd(L, pfad, 400)
        o = os.path.join(d["Letter"] + ":\\", "Mein Ordner")
        soll = _dateien(os.path.join(o, "unter"), n=5, mib=12)
        with open(os.path.join(o, "ä ö ü 中文.txt"), "w", encoding="utf-8") as f:
            f.write("Umlaute und andere Schriften im Namen")
        t0 = time.time()
        e, wh = v.ordner_verschluesseln(o, "TTEST-O", BUND, fortschritt=L.log)
        L.ok(e.vordner == o and os.path.ismount(o) and _pruefen(os.path.join(o, "unter"), soll)
             and os.path.exists(os.path.join(o, "ä ö ü 中文.txt")),
             f"Ordner an seinem Platz verschlüsselt und entsperrt (Bereitstellungspunkt, {time.time() - t0:.1f} s)")
        with open(os.path.join(o, "neu.txt"), "w", encoding="utf-8") as f:
            f.write("im entsperrten Tropfen-Ordner gespeichert")
        _trennen(L, v, e)
        inhalt = sorted(os.listdir(o))
        L.ok(inhalt == sorted([O.HINWEIS, O.DESKTOP_INI]) and not os.path.ismount(o),
             f"gesperrt: im Ordner nur Hinweis + Schloss-Symbol ({inhalt})")
        try:
            with open(os.path.join(o, "darf-nicht.txt"), "w") as f:
                f.write("x")
            L.ok(False, "gesperrter Ordner: Schreiben hätte verboten sein müssen")
            os.remove(os.path.join(o, "darf-nicht.txt"))
        except PermissionError:
            L.ok(True, "gesperrter Ordner: Schreiben verboten (auch für Administratoren)")
        L.ok(not v.entsperren(e, dict(BUND, s2_master=BUND["s2_master"] + "x")), "falscher Schlüsselbund wird abgelehnt")
        v.einbinden(e, BUND)
        L.ok(os.path.ismount(o) and _pruefen(os.path.join(o, "unter"), soll) and os.path.exists(os.path.join(o, "neu.txt")),
             "mit dem Schlüsselbund entsperrt: alle Dateien wieder im Ordner")
        L.ok(0 < T.belegt(e.pfad) < e.t.size and not v.platz_knapp(), f"belegter Platz des Containers: {T.belegt(e.pfad) >> 20} von {e.t.size >> 20} MiB")
        _trennen(L, v, e)
        o2 = os.path.join(os.path.dirname(o), "Umbenannt")
        os.rename(o, o2)
        e2 = v.ordner_finden(o2)
        L.ok(e2 is not None and e2.ordner == o2 and os.path.exists(O.container_fuer(o2)) and not os.path.exists(O.container_fuer(o)),
             "gesperrter Ordner umbenannt: gefunden, sein Container kommt mit")
        if e2 is not None:
            e, o = e2, o2
        v.einbinden(e, BUND)
        L.ok(os.path.ismount(o) and _pruefen(os.path.join(o, "unter"), soll), "… und geht unter dem neuen Namen auf")
        o3 = os.path.join(os.path.dirname(o), "Offen umbenannt")
        os.rename(o, o3)
        _trennen(L, v, e)
        L.ok(e.ordner == o3 and sorted(os.listdir(o3)) == sorted([O.HINWEIS, O.DESKTOP_INI]) and not os.path.lexists(o)
             and os.path.exists(O.container_fuer(o3)) and not os.path.exists(O.container_fuer(o)),
             f"entsperrten Ordner umbenannt: beim Sperren kommt der Container mit ({sorted(os.listdir(os.path.dirname(o)))})")
        v.einbinden(e, BUND)
        o = o3
        L.ok(os.path.ismount(o) and _pruefen(os.path.join(o, "unter"), soll), "… und alle Dateien sind da")
        v.ordner_zurueck(e, L.log)
        L.ok(not os.path.ismount(o) and _pruefen(os.path.join(o, "unter"), soll) and os.path.exists(os.path.join(o, "neu.txt"))
             and not os.path.exists(O.container_fuer(o)),
             "Ordnerschutz entfernt: normaler Ordner mit allen Dateien, Container gelöscht")
        L.ok(not os.stat(o).st_file_attributes & 0x6 and sorted(os.listdir(o)) == sorted(["unter", "ä ö ü 中文.txt", "neu.txt"]),
             f"… sichtbar und ohne die Systemordner des Laufwerks ({sorted(os.listdir(o))})")
        e = None
    except Exception as ex:
        L.ok(False, f"Ordner wie BitLocker: {ex} {getattr(ex, 'liste', '')}")
        L.log(traceback.format_exc())
    finally:
        if e is not None:
            try:
                v.trennen(e, erzwingen=True)
            except Exception as ex:
                L.log(f"Aufräumen (trennen): {ex}")
            e.schliessen()
            v.container_merken(e.pfad, False)
        _vhd_weg(L, pfad)


def _benutzt_pruefen(L: Lauf, v: Verwaltung, d: dict, root: str):
    """(3.9.7) „Das Laufwerk wird benutzt“: eine offene Datei und ein Explorer-Fenster auf dem Laufwerk.
       1) Umwandeln ohne Erzwingen → LaufwerkBenutzt, nichts kaputt; 2) Explorer-Fenster wird erkannt und geschlossen;
       3) „Trotzdem übernehmen“ (wie chkdsk /X) mit der noch offenen Datei → klappt. Rückgabe wie umwandeln."""
    lw, fest = d["Letter"] + ":", os.path.join(root, "daten", "test0.bin")
    prog = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "$f = [IO.File]::OpenRead($env:T_D); 'da'; Start-Sleep 600"],
                            env=dict(os.environ, T_D=fest), stdout=subprocess.PIPE, creationflags=W.CREATE_NO_WINDOW)     # ein Programm mit offener Datei
    prog.stdout.readline()
    try:
        t0 = time.time()
        wer = [x for x in W.wer_benutzt(lw) if x.get("art") == "offen"]
        L.ok(any(x["pid"] == prog.pid and x["pfad"].lower() == fest.lower() for x in wer),
             f"gefunden, wer die Datei offen hat ({time.time() - t0:.1f} s): {[(x['name'], x['pid'], x['pfad'], x['anzahl']) for x in wer][:4]}")
        t0 = time.time()
        try:
            v.umwandeln(_ken(d), "TTEST-U", BUND, fortschritt=L.log)
            L.ok(False, "offene Datei: Umwandeln hätte „wird benutzt“ melden müssen")
        except W.LaufwerkBenutzt as ex:
            L.ok(ex.pfad.upper() == lw.upper(), f"offene Datei: „wird benutzt“ für {ex.pfad} nach {time.time() - t0:.1f} s")
        typ = W.partition_info(d["Disk"], d["Part"]).get("typ", "")
        L.ok(typ.lower() == W.K.GPT_BASIC.lower() and _pruefen(os.path.join(root, "daten"), _soll_cache.get(root, {})),
             "nach „wird benutzt“: Partition unverändert normal, Daten lesbar")
        try:                                       # Explorer-Fenster auf dem Laufwerk öffnen, erkennen, schließen
            if os.environ.get("GITHUB_ACTIONS"):
                raise NotImplementedError
            os.startfile(root)
            gefunden = []
            for _ in range(20):
                time.sleep(0.5)
                gefunden = [x for x in W.wer_benutzt(lw) if x.get("art") == "explorer"]
                if gefunden:
                    break
            L.ok(bool(gefunden), f"Explorer-Fenster auf {lw} wird erkannt ({len(gefunden)})")
            n = W.explorer_schliessen(lw)
            time.sleep(1)
            L.ok(n >= 1 and not [x for x in W.wer_benutzt(lw) if x.get("art") == "explorer"],
                 f"Explorer-Fenster auf {lw} geschlossen ({n})")
        except NotImplementedError:
            L.log("GitHub-Rechner haben keinen Desktop – Prüfung mit dem Explorer-Fenster übersprungen")
        except Exception as ex:
            L.ok(False, f"Explorer-Fenster erkennen/schließen: {ex}")
        t0 = time.time()
        ab = Ablage("datei", os.path.join(L.ordner, "wiederherstellung.txt"), "TTEST-U")
        e, wh = v.umwandeln(_ken(d), "TTEST-U", BUND, fortschritt=L.log, erzwingen=True, sichern=ab.sichern)
        L.ok(True, f"„Trotzdem übernehmen“ (wie chkdsk /X) trotz offener Datei: umgewandelt ({time.time() - t0:.1f} s)")
        with open(ab.pfad, encoding="utf-8") as f:
            L.ok(W.K.wh2_aus_text(f.read()) == W.K.wh2_lesen(wh), "der Wiederherstellungsschlüssel liegt als Datei am gewählten Ort")
        ab.zurueck()
        L.ok("karte" in e.lw.kopf or not e.lw.wandelt, "… und auch dann ist bekannt, was belegt ist (Windows, Belegungstabelle und Dateitabelle)")
        return e, wh
    finally:
        prog.kill()
        prog.wait(30)


_soll_cache = {}


def _vhd(L: Lauf, pfad: str, mib: int, fs: str = "ntfs", einheit: int = 0) -> dict:
    import tempfile
    script = (f'create vdisk file="{pfad}" maximum={mib} type=expandable\n'
              f'select vdisk file="{pfad}"\nattach vdisk\nconvert gpt\ncreate partition primary\n'
              f'format fs={fs} quick label=TTEST{f" unit={einheit}" if einheit else ""}\nassign\n')
    fd, sp = tempfile.mkstemp(suffix=".txt")
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(script)
    try:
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


def _ken(d: dict, ganz: bool = False) -> dict:
    """Kennung der Test-Partition (oder des ganzen Test-Datenträgers), wie das Fenster sie beim Auswählen bekommt."""
    dk = next(x for x in W.inventar()["disks"] if x["Number"] == d["Disk"])
    return W.kennung(dk, None if ganz else next(p for p in dk["Teile"] if p["Nr"] == d["Part"]))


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
        _soll_cache[root] = soll
        L.ok(_pruefen(os.path.join(root, "daten"), soll), "Testdateien (48 MiB) auf die normale NTFS-Partition geschrieben")
        time.sleep(3)                                   # Virenscanner die frischen Testdateien prüfen lassen
        e, wh = _benutzt_pruefen(L, v, d, root)
        L.ok(e.buchstabe == d["Letter"] and e.lw.format == 3 and len("".join(wh.split())) == 512,
             f"umgewandelt (S1 → S2 → S3, Wiederherstellungsschlüssel 512 Zeichen) und sofort wieder da als {e.buchstabe}:")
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
        L.ok(e.lw.karte is not None or not e.lw.wandelt, "Tropfen entfernen: Windows nennt im Betrieb, was belegt ist")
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
        # noch einmal verschlüsseln und mittendrin umkehren („Tropfen entfernen“, während es noch läuft)
        time.sleep(2)
        from tropfen.laufwerk.volume import Laufwerk
        schritt = Laufwerk.schritt
        def langsam(lw, untergrenze=0):                 # sonst ist eine schnelle Platte fertig, bevor es umkehrt
            time.sleep(1)
            return schritt(lw, untergrenze)
        Laufwerk.schritt = langsam
        try:
            e, _wh = v.umwandeln(_ken(d), "TTEST-H", BUND, fortschritt=L.log, erzwingen=True, gruendlich=True)
            e.pause.set()
            time.sleep(3)
        finally:
            Laufwerk.schritt = schritt
        halb, daten = e.lw.grenze, e.lw.lay["daten"]
        root = e.buchstabe + ":\\"
        with open(os.path.join(root, "halb.bin"), "wb") as f:
            f.write(neu)
        v.entfernen_starten(e)
        L.ok(0 < halb < daten and e.lw.karte is not None and _pruefen(os.path.join(root, "daten"), soll), f"bei {halb * 100 // daten} % umgekehrt: alle Dateien lesbar")
        t0 = time.time()
        while time.time() - t0 < 900 and not e.fehler and e.meldung != "entschluesselt":
            time.sleep(1)
        e.meldung = ""
        l3 = v.entfernen_abschliessen(e)
        e = None
        time.sleep(2)
        root = (l3 or d["Letter"]) + ":\\"
        with open(os.path.join(root, "halb.bin"), "rb") as f:
            L.ok(f.read() == neu and _pruefen(os.path.join(root, "daten"), soll), f"… wieder ein normales Laufwerk {l3}: mit allen Daten ({time.time() - t0:.0f} s)")
        r = subprocess.run(["chkdsk.exe", root[:2]], capture_output=True, timeout=600, stdin=subprocess.DEVNULL, creationflags=W.CREATE_NO_WINDOW)
        L.ok(r.returncode == 0, f"… und chkdsk findet keinen Fehler (Ergebnis {r.returncode})")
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


_HALTER = r"""
$k = Add-Type -PassThru -Name K -Namespace T -MemberDefinition '[DllImport("kernel32.dll", CharSet=CharSet.Unicode)]
  public static extern IntPtr CreateFileW(string n, uint a, uint s, IntPtr p, uint c, uint f, IntPtr t);'
"griff " + $k::CreateFileW($env:T_D, [uint32]2147483648, 3, [IntPtr]::Zero, 3, 0, [IntPtr]::Zero)
Start-Sleep 600
"""


def test_zwei_gleiche(L: Lauf, v: Verwaltung):
    """(3.9.7) Das gewählte Laufwerk und nur das (24.12.2026 wurde einmal die falsche von zwei gleichen Festplatten gelöscht): zwei gleich
       große Test-Platten, zwischen Auswählen und Anfangen bekommen sie vertauschte Nummern. Danach Sperren, während ein fremdes Programm die
       Platte offen hält – das ging vorher erst nach drei Minuten und dann gar nicht."""
    from tropfen.laufwerk import offen
    pfade, e, halter = [os.path.join(L.ordner, f"selbsttest-zwei{i}.vhdx") for i in (1, 2)], None, None
    try:
        a, b = (_vhd(L, p, 200) for p in pfade)
        soll = [_dateien(os.path.join(x["Letter"] + ":\\", "daten"), n=3, mib=9) for x in (a, b)]
        ken = _ken(b)
        L.ok(ken != _ken(a), f"zwei gleich große Platten ({a['Letter']}: Datenträger {a['Disk']}, {b['Letter']}: Datenträger {b['Disk']}) werden unterschieden")
        for p in pfade:
            W.ps("Dismount-DiskImage -ImagePath $env:T_P | Out-Null", {"T_P": p})
        for p in reversed(pfade):                             # andersherum anschließen: jetzt haben sie die Nummern der anderen
            W.ps("Mount-DiskImage -ImagePath $env:T_P | Out-Null", {"T_P": p})
            time.sleep(2)
        inv = W.inventar()
        nr = {p.get("Letter"): dk["Number"] for dk in inv["disks"] for p in dk["Teile"]}
        L.ok(nr.get(a["Letter"]) == b["Disk"] and nr.get(b["Letter"]) == a["Disk"],
             f"Nummern vertauscht: {a['Letter']}: ist jetzt Datenträger {nr.get(a['Letter'])}, {b['Letter']}: Datenträger {nr.get(b['Letter'])}")
        liste = {z["lw"]: z["grund"] for z in W.ziele(inv, "umwandeln", v.eintraege)}
        L.ok(liste.get(a["Letter"] + ":") == liste.get(b["Letter"] + ":") == "" and liste.get("C:"), f"Liste „Wo?“: {liste}")
        e, _wh = v.umwandeln(ken, "TTEST-Z", BUND, fortschritt=L.log, erzwingen=True)
        L.ok(e.disk == a["Disk"] and e.buchstabe == b["Letter"] and _warten(e, "fertig") and _pruefen(os.path.join(e.buchstabe + ":\\", "daten"), soll[1]),
             f"verschlüsselt wurde {b['Letter']}: (jetzt Datenträger {e.disk}), alle Dateien da")
        typ = W.partition_info(b["Disk"], a["Part"])["typ"]
        L.ok(typ.lower() == W.K.GPT_BASIC.lower() and _pruefen(os.path.join(a["Letter"] + ":\\", "daten"), soll[0]),
             f"… und {a['Letter']}: ist nicht angefasst (normaler Partitionstyp, alle Dateien da)")
        halter = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _HALTER], env=dict(os.environ, T_D=W.disk_pfad(e.vdisk)),
                                  stdout=subprocess.PIPE, creationflags=W.CREATE_NO_WINDOW)      # ein Programm, das Festplatten überwacht
        L.log("fremdes Programm: " + halter.stdout.readline().decode("ascii", "replace").strip())
        t0 = time.time()
        wer = offen.wer_haelt_platte(e.vdisk)
        L.ok(any("powershell" in n.lower() for n in wer), f"gefunden, wer die Platte offen hält ({time.time() - t0:.1f} s): {wer}")
        t0 = time.time()
        v.trennen(e, erzwingen=True)
        L.ok(time.time() - t0 < 40 and not e.eingebunden and not e.lw.offen and not os.path.exists(b["Letter"] + ":\\daten"),
             f"trotzdem in {time.time() - t0:.1f} s gesperrt, das Laufwerk ist weg ({'Windows hält die Platte noch' if v.ruhend else 'Windows hat sie losgelassen'})")
        t0 = time.time()
        l2 = v.einbinden(e, BUND)
        L.ok(l2 == b["Letter"] and _pruefen(os.path.join(l2 + ":\\", "daten"), soll[1]), f"… und gleich wieder entsperrt ({time.time() - t0:.1f} s), alle Dateien da")
        v.trennen(e, erzwingen=True)
        halter.kill()
        t0 = time.time()
        while v.ruhend and time.time() - t0 < 90:
            time.sleep(1)
        L.ok(not v.ruhend, f"Programm beendet: Windows hat die Platte losgelassen ({time.time() - t0:.0f} s)")
    finally:
        if halter is not None:
            halter.kill()
            halter.wait(30)
        if e is not None:
            try:
                v.trennen(e, erzwingen=True)
            except Exception as ex:
                L.log(f"Aufräumen (trennen): {ex}")
            e.schliessen()
        for p in pfade:
            _vhd_weg(L, p)


def _schieben(lw: str, datei: str, byte: int):
    """Eine Datei auf dem Laufwerk an eine bestimmte Stelle schieben (FSCTL_MOVE_FILE – so arbeitet auch die Defragmentierung)."""
    from tropfen.laufwerk import traeger as T
    v, f = T.win_open("\\\\.\\" + lw), T.win_open(datei, write=False)
    try:
        cluster = struct.unpack_from("<I", T.ioctl(v, W.FSCTL_GET_NTFS_VOLUME_DATA, outlen=96), 44)[0]
        n = -(-os.path.getsize(datei) // cluster)
        T.ioctl(v, 0x00090074, struct.pack("<QqqII", f, 0, byte // cluster, n, 0))
    finally:
        T.k32.CloseHandle(f)
        T.k32.CloseHandle(v)


def test_gross(L: Lauf, v: Verwaltung):
    """(3.9.7) So groß wie die größten Festplatten zu Hause – ganz umwandeln, nicht nur ein Stück: Leere Stücke werden übersprungen."""
    from tropfen.laufwerk import traeger as T
    pfad, tib = os.path.join(L.ordner, "selbsttest-gross.vhdx"), 1 << 40
    e = None
    try:
        t0 = time.time()
        d = _vhd(L, pfad, 24_000_277_250_048 >> 20, einheit=8192)            # 8 KiB je Cluster wie von Windows bei über 16 TB
        lw = d["Letter"] + ":"
        root = lw + "\\"
        p = next(p for dk in W.inventar()["disks"] if dk["Number"] == d["Disk"] for p in dk["Teile"] if p["Nr"] == d["Part"])
        L.ok(p["Size"] > 23 * 10 ** 12 and p["FS"] == "NTFS", f"24-TB-Platte angelegt ({p['Size'] / 1e12:.1f} TB, {time.time() - t0:.0f} s)")
        soll = _dateien(os.path.join(root, "daten"), n=4, mib=40)
        for name, wo in (("test1.bin", 2 * tib - (4 << 20)), ("test2.bin", 16 * tib - (4 << 20)), ("test3.bin", p["Size"] - (300 << 20))):
            _schieben(lw, os.path.join(root, "daten", name), wo)
        L.ok(_pruefen(os.path.join(root, "daten"), soll), "drei Dateien liegen jetzt über 2 TiB und 16 TiB hinweg und ganz am Ende")
        try:
            W.ps("Invoke-CimMethod -ClassName Win32_ShadowCopy -MethodName Create -Arguments @{ Volume = $env:T_V } | Out-Null", {"T_V": root}, timeout=180)
            n1 = W.schattenkopien(p["VolPfad"])
            W.ps("Get-CimInstance Win32_ShadowCopy | Where-Object { $_.VolumeName -eq $env:T_V } | Remove-CimInstance", {"T_V": p["VolPfad"]}, timeout=180)
            L.ok(n1 == 1 and W.schattenkopien(p["VolPfad"]) == 0, "Schattenkopien eines Laufwerks werden gezählt")
        except W.WinFehler as ex:
            L.log(f"Schattenkopie nicht möglich ({ex}) – Prüfung übersprungen")
        dk = next(dk for dk in W.inventar()["disks"] if dk["Number"] == d["Disk"])
        x = v.dauer_schaetzen(dk, p)
        L.log(f"Schätzung: belegt {x['belegt'] / 1e9:.1f} GB, {x['schnell']:.0f} s – gründlich {x['gruendlich'] / 3600:.0f} h")
        t0 = time.time()
        e, wh = v.umwandeln(_ken(d), "TTEST-G", BUND, fortschritt=L.log, erzwingen=True)
        karte = e.lw.karte
        L.ok(e.buchstabe == d["Letter"] and e.lw.kopf["v"] == 4 and karte is not None and karte.count(1) < 1000 and all(karte[w >> 24] for w in (2 * tib - 1, 2 * tib, 16 * tib - 1, 16 * tib)),
             f"umgewandelt und wieder da als {e.buchstabe}: ({time.time() - t0:.0f} s) – {karte.count(1) if karte else '?'} von {len(karte or b'')} Stücken belegt")
        neu = os.urandom(30 << 20)
        with open(root + "waehrend.bin", "wb") as f:
            f.write(neu)
        t0 = time.time()
        L.ok(_warten(e, "fertig"), f"die ganze Platte ist verschlüsselt ({time.time() - t0:.0f} s, {e.lw.stat['umgewandelt'] / 1e9:.1f} GB umgewandelt)")
        L.ok(_pruefen(os.path.join(root, "daten"), soll) and hashlib.sha256(open(root + "waehrend.bin", "rb").read()).digest() == hashlib.sha256(neu).digest(), "alle Dateien heil")
        with T.oeffnen(W.disk_pfad(e.disk), bs=e.bs, base=e.offset, size=e.groesse, nur_lesen=True) as tr:
            roh = tr.read(16 * tib, 1 << 20)
        klar = e.lw.xts.decrypt(roh, 16 * tib // e.bs)
        with open(os.path.join(root, "daten", "test2.bin"), "rb") as f:
            f.seek(4 << 20)
            L.ok(f.read(1 << 20) == klar != roh, "bei 16 TiB steht auf der Platte Geheimtext mit der richtigen Sektornummer")
        _trennen(L, v, e)
        l2 = v.einbinden(e, wh)
        root = l2 + ":\\"
        L.ok(_pruefen(os.path.join(root, "daten"), soll), f"mit dem Wiederherstellungsschlüssel wieder geöffnet ({l2}:)")
        t0 = time.time()
        v.entfernen_starten(e)
        L.ok(e.lw.karte is not None and e.lw.karte.count(1) < 1000, "Tropfen entfernen: Windows nennt die Belegung im Betrieb")
        with open(root + "zurueck.bin", "wb") as f:
            f.write(neu)
        while time.time() - t0 < 900 and not e.fehler and e.meldung != "entschluesselt":
            time.sleep(1)
        L.ok(e.meldung == "entschluesselt", f"… im Betrieb entschlüsselt ({time.time() - t0:.0f} s)")
        e.meldung = ""
        l3 = v.entfernen_abschliessen(e)
        e = None
        time.sleep(2)
        root = (l3 or d["Letter"]) + ":\\"
        L.ok(_pruefen(os.path.join(root, "daten"), soll) and all(open(root + n, "rb").read() == neu for n in ("waehrend.bin", "zurueck.bin")),
             f"Tropfen entfernt: normales 24-TB-Laufwerk {l3}: mit allen Dateien")
        r = subprocess.run(["chkdsk.exe", root[:2]], capture_output=True, timeout=600, stdin=subprocess.DEVNULL, creationflags=W.CREATE_NO_WINDOW)
        L.ok(r.returncode == 0, f"chkdsk findet keinen Fehler (Ergebnis {r.returncode}) {'' if r.returncode == 0 else r.stdout.decode('cp850', 'replace')[-600:]}")
    finally:
        if e is not None:
            try:
                v.trennen(e, erzwingen=True)
            except Exception as ex:
                L.log(f"Aufräumen (trennen): {ex}")
            e.schliessen()
        _vhd_weg(L, pfad)


def main(argv=None) -> int:
    from tropfen.cli import ausgabe_utf8
    ausgabe_utf8()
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
        from tropfen.laufwerk import kern
        L.log(f"numpy: {'ja' if xts.np is not None else 'nein (langsamer)'}; schnelle Verschlüsselung: "
              + (f"ja, {kern.FAEDEN} Fäden" if kern.bibliothek() is not None else f"nein ({kern.GRUND})"))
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
    for name, fn in (("Zustand der Festplatten", test_gesundheit), ("Container", test_container), ("Geheimfach", test_geheimfach), ("Umwandeln wie BitLocker", test_umwandeln), ("Zwei gleiche Platten", test_zwei_gleiche),
                     ("Neu einrichten", test_neu), ("Container auf FAT32", test_fat32),
                     ("Ordner wie BitLocker", test_ordner), ("Eine 24-TB-Platte", test_gross)):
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
