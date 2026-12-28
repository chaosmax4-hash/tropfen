"""3.9.7: Ist die Festplatte mit dem System verschlüsselt? (data/systemplatte.py) – an nachgebauten Linux-Bäumen; auf echtem Windows und Mac wird wirklich nachgesehen."""
import os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="platte397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
from tropfen.data import systemplatte as P
fails = 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
def baum(name, mounts, geraete):
    """geraete: {"8:2": {"partition": True}, "253:0": {"uuid": "CRYPT-LUKS2-…", "auf": ["8:2"]}}"""
    w = os.path.join(D, name); os.makedirs(w + "/proc/self"); os.makedirs(w + "/sys/dev/block")
    open(w + "/proc/self/mountinfo", "w").write("".join(f"{i} 1 {nr} / {ziel} rw,relatime shared:1 - {art} {quelle} rw\n" for i, (ziel, nr, art, quelle) in enumerate(mounts)))
    for nr, g in geraete.items():
        k = f"{w}/sys/dev/block/{nr}"; os.makedirs(k)
        if g.get("partition"): open(k + "/partition", "w").write("1")
        if g.get("uuid"): os.makedirs(k + "/dm"); open(k + "/dm/uuid", "w").write(g["uuid"] + "\n")
        os.makedirs(k + "/slaves")
        for u in g.get("auf", []): os.symlink(f"../../{u}", f"{k}/slaves/{u}")
    return w
if os.name != "nt":
    ohne = baum("ohne", [("/", "8:2", "ext4", "/dev/sda2")], {"8:2": {"partition": True}}); ok(P.luks("/", ohne) is False, "Linux: gewöhnliche Partition → nicht verschlüsselt")
    mit = baum("mit", [("/", "253:1", "ext4", "/dev/mapper/vg-root"), ("/boot", "8:1", "ext4", "/dev/sda1")], {"8:1": {"partition": True}, "8:3": {"partition": True}, "253:0": {"uuid": "CRYPT-LUKS2-abc-sda3_crypt", "auf": ["8:3"]}, "253:1": {"uuid": "LVM-xyz", "auf": ["253:0"]}})
    ok(P.luks("/", mit) is True and P.luks("/boot", mit) is False, "Linux: LVM auf LUKS → verschlüsselt, /boot daneben nicht")
    halb = baum("halb", [("/", "9:0", "ext4", "/dev/md0")], {"8:3": {"partition": True}, "253:0": {"uuid": "CRYPT-LUKS2-a", "auf": ["8:3"]}, "8:19": {"partition": True}, "9:0": {"auf": ["253:0", "8:19"]}}); ok(P.luks("/", halb) is False, "Linux: RAID, nur eine Hälfte verschlüsselt → nein")
    heim = baum("heim", [("/", "8:2", "ext4", "/dev/sda2"), ("/home", "253:0", "ext4", "/dev/mapper/home")], {"8:2": {"partition": True}, "8:4": {"partition": True}, "253:0": {"uuid": "CRYPT-LUKS1-h", "auf": ["8:4"]}}); ok(P.luks("/", heim) is False and P.luks("/home/anna/.config", heim) is True, "Linux: nur /home verschlüsselt")
    btr = baum("btr", [("/", "0:30", "btrfs", "/dev/root")], {"253:0": {"uuid": "CRYPT-LUKS2-b", "auf": []}}); os.makedirs(btr + "/dev"); open(btr + "/dev/root", "w").write(str(os.makedev(253, 0))); ok(P.luks("/", btr) is True, "Linux: btrfs auf LUKS (eigene Gerätenummer)")
    ok(P.luks("/", baum("netz", [("/", "0:50", "overlay", "overlay")], {})) is None, "Container oder Netzlaufwerk: nicht zu erkennen, keine Behauptung")
if sys.platform.startswith("win"):
    import ctypes; wine = hasattr(ctypes.WinDLL("ntdll"), "wine_get_version")      # Wine kennt diese Eigenschaft nicht
    n = P.bitlocker(os.environ.get("SystemDrive", "C:")); print("     System.Volume.BitLockerProtection =", n); ok(n in (0, 1, 2, 3, 4, 5, 6, 8) or wine and n is None, "echtes Windows: Der Explorer-Wert für C: lässt sich ohne Administratorrechte lesen"); ok(P.bitlocker("Q:") is None, "Laufwerk, das es nicht gibt: kein Absturz")
ok(all(len(x) == 2 and x[0] in ("ok", "warn", "info") for x in P._BITLOCKER.values()), "jeder Zustand hat einen Satz")
x = P.lage(); print("     hier:", x); ok(P.bekannt() and (x is None or len(x) == 3) and P.lage() is x, "nachgesehen und eine Minute lang gemerkt")
from tropfen.app import sicherheit as S
echt = P.nachsehen; P._WERT[2] = False; P.nachsehen = lambda: ("warn", "Das Windows-Laufwerk ist nicht verschlüsselt.", True); l = S.punkte("a", "b", "c", "", 3, {}, D); y = [p for p in l if p["titel"] == "Festplatte dieses Geräts"]; ok(len(y) == 1 and y[0]["tat"] == "festplatte" and y[0]["stufe"] == "warn", "Übersicht: eigene Zeile mit Knopf")
P._WERT[2] = False; P.nachsehen = lambda: 1 / 0; ok(not [p for p in S.punkte("a", "b", "c", "", 3, {}, D) if p["titel"] == "Festplatte dieses Geräts"], "geht das Nachsehen schief, fehlt nur die Zeile"); P.nachsehen = echt
shutil.rmtree(D, ignore_errors=True); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
