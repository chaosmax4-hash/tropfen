"""3.9.7: Laufwerk-Verwaltung (dienst.py) mit einer Windows-Attrappe: ganzer Ablauf „ohne Datenverlust umwandeln“
   (NTFS verkleinern wie Resize-Partition, Partition wachsen, Typ setzen, einbinden, Hintergrund-Verschlüsselung,
   trennen, mit Wiederherstellungsschlüssel öffnen, Tropfen entfernen) auf einem echten NTFS-Abbild.
   Dazu Container anlegen/einbinden/trennen (iSCSI-Ziel echt, Windows-Teil als Attrappe), GUI-Fenster unter Xvfb."""
import hashlib, os, shutil, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
TMP = tempfile.mkdtemp(prefix="lw397d-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "cfg")
from tropfen.laufwerk import kopf as K, traeger as T, windows as W, dienst as D
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
KDF = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}
MiB = 1 << 20
if not all(shutil.which(x) for x in ("mkntfs", "ntfscp", "ntfsresize", "ntfscat")):
    print("(ntfsprogs fehlen – übersprungen)\nALLE OK"); sys.exit(0)

# ---------------------------------------------------------------- Windows-Attrappe
DISK = os.path.join(TMP, "disk0.img"); POFF, PSIZE = 1 * MiB, 200 * MiB
with open(DISK, "wb") as f: f.truncate(POFF + PSIZE + MiB)
part = os.path.join(TMP, "p.img")
with open(part, "wb") as f: f.truncate(PSIZE)
subprocess.run(["mkntfs", "-F", "-Q", "-q", "-L", "DATEN", part], check=True, capture_output=True)
files = {}
for i in range(5):
    p = os.path.join(TMP, f"f{i}.bin"); data = os.urandom((i + 1) * 3 * MiB + 1234)
    open(p, "wb").write(data); files[f"f{i}.bin"] = hashlib.sha256(data).hexdigest()
    subprocess.run(["ntfscp", "-f", part, p, f"f{i}.bin"], check=True, capture_output=True)
with open(DISK, "r+b") as f: f.seek(POFF); f.write(open(part, "rb").read())
STATE = {"typ": W.K.GPT_BASIC, "size": PSIZE, "letter": "E", "calls": []}

def part_file_roundtrip(fn):
    with open(DISK, "r+b") as f:
        f.seek(POFF); open(part, "wb").write(f.read(STATE["size"]))
    fn(part)
    with open(DISK, "r+b") as f:
        f.seek(POFF); f.write(open(part, "rb").read())

class Fake:
    WinFehler = W.WinFehler
    WIN = True
    CREATE_NO_WINDOW = 0
    _l = staticmethod(W._l)
    ntfs_sektoren = staticmethod(W.ntfs_sektoren)
    @staticmethod
    def disk_pfad(n): return DISK
    @staticmethod
    def part_pfad(d, p): return os.path.join(TMP, "gibt-es-nicht")
    @staticmethod
    def inventar():
        fs = ""
        with open(DISK, "rb") as f:
            f.seek(POFF); fs = "NTFS" if f.read(512)[3:11] == b"NTFS    " and STATE["typ"] == K.GPT_BASIC else ""
        p = {"Disk": 0, "Nr": 2, "Offset": POFF, "Size": STATE["size"], "Letter": STATE["letter"] if fs else "",
             "Gpt": "{" + STATE["typ"] + "}", "Mbr": 0, "Typ": "Basic", "FS": fs, "Label": "DATEN", "Frei": 150 * MiB,
             "VolPfad": "\\\\?\\Volume{fake}\\" if fs else "", "BitLocker": None, "System": False,
             "Tropfen": STATE["typ"] == K.GPT_TROPFEN}
        return {"disks": [{"Number": 0, "Name": "Testplatte", "Bus": "SATA", "Stil": "GPT", "Size": POFF + PSIZE + MiB,
                           "LBS": 512, "IsBoot": False, "IsSystem": False, "Teile": [p]}], "bitlocker": True, "iscsi": "Running"}
    @staticmethod
    def verkleinern(disk, prt, size):
        STATE["calls"].append("verkleinern")
        part_file_roundtrip(lambda p: subprocess.run(["ntfsresize", "-f", "-f", "-s", str(size), p], check=True,
                                                     capture_output=True, input=b"y\n"))
        STATE["size"] = size
    @staticmethod
    def partition_info(disk, prt): return {"stil": "GPT", "offset": POFF, "laenge": STATE["size"], "nr": prt, "typ": STATE["typ"]}
    @staticmethod
    def partition_wachsen(disk, prt, n): STATE["calls"].append("wachsen"); STATE["size"] += n
    @staticmethod
    def partition_typ_setzen(disk, prt, typ, alt=None, attr=None):
        alt = {"stil": "GPT", "typ": STATE["typ"], "offset": POFF, "laenge": STATE["size"], "attr": STATE.get("attr", 0)}
        STATE["typ"] = str(typ); STATE["calls"].append("typ:" + str(typ)[:8])
        if attr is not None: STATE["attr"] = attr
        return alt
    @staticmethod
    def buchstabe_entfernen(disk, prt, letter): STATE["calls"].append("buchstabe-weg")
    @staticmethod
    def tropfen_typ(disk, prt, alt=None):
        return Fake.partition_typ_setzen(disk, prt, K.GPT_TROPFEN, alt, 0xC000000000000000)
    @staticmethod
    def wiederherstellen(disk, prt, alt):
        Fake.partition_typ_setzen(disk, prt, alt["typ"], None, alt.get("attr", 0))
    @staticmethod
    def volume_pfad(disk, prt): return "\\\\?\\Volume{fake}\\" if STATE["typ"] == K.GPT_BASIC else ""
    class Gesperrt:
        versuche, gesperrt, h = 1, True, None
        def __init__(self, pfad, erzwingen=False): STATE["calls"].append("gesperrt")
        def dasd(self): return True
        def close(self): pass
    @staticmethod
    def verbinden(port, iqn, user, chap, ser): STATE["calls"].append("verbinden"); STATE["vport"] = (port, chap, iqn); return 9
    @staticmethod
    def trennen(port, iqn, ser=""): STATE["calls"].append("trennen")
    @staticmethod
    def platte_partition(disk): return {"Nr": 1, "Letter": "", "FS": "NTFS", "Pfad": "\\\\?\\Volume{virt}\\"}
    @staticmethod
    def buchstabe_setzen(disk, prt, wunsch=""): return wunsch or "T"
    @staticmethod
    def formatieren(*a): STATE["calls"].append("formatieren")
    @staticmethod
    def dateisystem_erweitern(letter): STATE["calls"].append("erweitern")
    @staticmethod
    def ist_admin(): return True
sys.modules["tropfen.laufwerk.windows"] = Fake
# Einrichtung schreibt unter Windows über den gesperrten Volume-Griff – hier: dieselbe Partition über die Abbild-Datei
T.GriffTraeger = lambda h, bs, size: T.PosixTraeger(DISK, bs, base=POFF, size=size)
import tropfen.laufwerk as pkg; pkg.windows = Fake

v = D.Verwaltung(log=lambda m: None, kdf=KDF); v.anbinden = True
inv = Fake.inventar()
ok(inv["disks"][0]["Teile"][0]["FS"] == "NTFS", "Attrappe: NTFS-Partition E: mit Testdateien")
e, wh = v.umwandeln(0, 2, "DATEN", "Geheim-123", inventar=inv)
ok(STATE["calls"][:5] == ["verkleinern", "wachsen", "gesperrt", "buchstabe-weg", "typ:045826eb"] and STATE["size"] == PSIZE
   and STATE["attr"] == 0xC000000000000000,
   "Ablauf: NTFS verkleinern → Partition wachsen → sperren → Buchstabe weg → Typ „Tropfen“ + versteckt")
with open(DISK, "rb") as f:
    f.seek(POFF); ok(f.read(512)[3:11] != b"NTFS    ", "Bootsektor schon verschlüsselt, bevor Windows die Platte sieht")
ok(e.eingebunden and e.buchstabe == "E" and e.lw.wandelt, "sofort wieder eingebunden als E:, Verschlüsselung läuft")
lw = e.lw
D_ = lw.lay["daten"]; pad = lw.lay["pad"]
def virt_part(lwx):
    return b"".join(lwx.lesen(pad + s, min(8192, D_ - s)) for s in range(0, D_, 8192))
for _ in range(600):
    if lw.kopf["zustand"] == "fertig": break
    time.sleep(0.1)
ok(lw.kopf["zustand"] == "fertig" and not e.fehler, "Hintergrund-Verschlüsselung (Thread) fertig")
pimg = os.path.join(TMP, "virt-part.img"); open(pimg, "wb").write(virt_part(lw))
good = all(hashlib.sha256(subprocess.run(["ntfscat", "-f", pimg, n], capture_output=True).stdout).hexdigest() == h for n, h in files.items())
ok(good, "alle Dateien über die virtuelle Platte unverändert (ntfscat)")
with open(DISK, "rb") as f:
    f.seek(POFF); ok(f.read(512)[3:11] != b"NTFS    ", "auf der Platte: kein NTFS mehr sichtbar (Geheimtext)")
# über iSCSI lesen wie Windows (libiscsi/qemu), wenn vorhanden
if shutil.which("qemu-img"):
    port, chap, iqn = STATE["vport"]
    out = os.path.join(TMP, "iscsi.img")
    r = subprocess.run(["qemu-img", "convert", "-f", "raw", "-O", "raw", f"iscsi://tropfen%{chap}@127.0.0.1:{port}/{iqn}/0", out], capture_output=True)
    ok(r.returncode == 0 and open(out, "rb").read()[pad * 512:(pad + D_) * 512] == open(pimg, "rb").read(), "iSCSI liefert dieselbe Platte (GPT + NTFS)")
v.trennen(e)
ok(not e.eingebunden and not e.lw.offen and "trennen" in STATE["calls"], "getrennt und Schlüssel vergessen")
v2 = D.Verwaltung(log=lambda m: None, kdf=KDF); v2.anbinden = True
found = v2.suchen(Fake.inventar())
ok(len(found) == 1 and found[0].quelle == "partition" and found[0].info["zustand"] == "fertig", "Tropfen-Partition wird gefunden (gesperrt)")
e2 = found[0]
ok(not v2.entsperren(e2, "falsch") and v2.einbinden(e2, wh) == "E", "mit Wiederherstellungsschlüssel eingebunden")
v2.entfernen_starten(e2)
for _ in range(600):
    if e2.meldung == "entschluesselt": break
    time.sleep(0.1)
with open(DISK, "rb") as f:
    f.seek(POFF); boot = f.read(512)
ok(e2.meldung == "entschluesselt" and e2.lw.kopf["zustand"] == "entschluesseln" and boot[3:11] != b"NTFS    ",
   "Tropfen entfernen: im Betrieb entschlüsselt – der Anfang (Bootsektor) bleibt bis zum Trennen verschlüsselt")
v2.entfernen_abschliessen(e2)
ok(STATE["typ"] == K.GPT_BASIC and STATE["attr"] == 0 and STATE["calls"][-1] == "erweitern",
   "alter Partitionstyp und alte Attribute zurück, NTFS wird wieder vergrößert")
with open(DISK, "rb") as f:
    f.seek(POFF); raw = f.read(STATE["size"])
open(part, "wb").write(raw)
good = all(hashlib.sha256(subprocess.run(["ntfscat", "-f", part, n], capture_output=True).stdout).hexdigest() == h for n, h in files.items())
ok(good and raw[-K.META:] == bytes(K.META), "normales NTFS mit allen Dateien, Verwaltung (Schlüssel) gelöscht")

# ---------------------------------------------------------------- Container über die Verwaltung
STATE["calls"].clear()
cp = os.path.join(TMP, "c.tlw")
e3, wh3 = v.neu_container(cp, 90 * MiB, "Box", "Box-Passwort1", gruendlich=True)
ok(e3.eingebunden and "formatieren" in STATE["calls"] and os.path.getsize(cp) == 90 * MiB, "Container angelegt, eingebunden, formatiert")
for _ in range(600):
    if e3.lw.kopf["zustand"] == "fertig": break
    time.sleep(0.1)
ok(e3.lw.kopf["zustand"] == "fertig", "gründlich: Container ganz verschlüsselt gefüllt")
with open(cp, "rb") as f:
    blob = f.read(32 * MiB)
ok(blob.count(0) < len(blob) // 100, "Container-Datei sieht nach Zufall aus (keine Null-Bereiche)")
v.trennen(e3)
cfg = D.cfg_laden()
ok(cp in cfg.get("container", []), "Container ist gemerkt")
v4 = D.Verwaltung(log=lambda m: None, kdf=KDF); lst = v4.suchen(None)
ok(any(x.pfad == cp for x in lst), "Container wird beim nächsten Start gefunden")

# ---------------------------------------------------------------- Fenster (Xvfb)
try:
    import tkinter as tk
    root = tk.Tk()
except Exception as ex:
    root = None; print("(kein Bildschirm – Fenster-Test übersprungen)", ex)
if root is not None:
    from tropfen.gui import laufwerke as G
    G.WIN = False
    w = G.Fenster(root)
    for _ in range(80):
        root.update(); time.sleep(0.05)
        if not w.busy and w.tree.get_children(): break
    ok(len(w.tree.get_children()) >= 1 and "Box" in str(w.tree.item(w.tree.get_children()[0], "values")), "Fenster listet den Container")
    w.tree.selection_set(w.tree.get_children()[0]); root.update()
    ok("disabled" not in w.btn["ein"].state() and "disabled" in w.btn["aus"].state(), "Knöpfe passen zum Zustand (gesperrt)")
    d = G.NeuDialog(w); root.update()
    ok(d.art.get() == "container", "Neu-Dialog: ohne Windows nur Container")
    w.v.kdf = KDF
    gp = os.path.join(TMP, "gui.tlw")
    d.c_pfad.set(gp); d.c_groesse.set("0,1"); d.name.set("GuiBox"); d.pw1.set("Gui-Passwort1"); d.pw2.set("Gui-Passwort1")
    seen = {}
    def close_wh():
        for t in root.winfo_children():
            if isinstance(t, tk.Toplevel) and t.winfo_exists() and "Wiederherstellungs" in t.title():
                ents = [c for c in t.winfo_children() if c.winfo_class() == "TEntry"]
                seen["wh"] = ents[0].get() if ents else "?"
                t.destroy(); return
        root.after(150, close_wh)
    root.after(150, close_wh)
    d._los()
    for _ in range(400):
        root.update(); time.sleep(0.03)
        if seen.get("wh") and not w.busy: break
    from tropfen.laufwerk import kopf as KK
    ok(os.path.getsize(gp) == int(0.1 * (1 << 30)) // MiB * MiB and KK.wh_lesen(seen.get("wh", "")) is not None,
       "Neu-Dialog: Container angelegt, gültiger Wiederherstellungsschlüssel wird gezeigt")
    for _ in range(100):
        root.update(); time.sleep(0.03)
        if not w.busy and any("GuiBox" in str(w.tree.item(i, "values")) for i in w.tree.get_children()): break
    rows = [w.tree.item(i, "values") for i in w.tree.get_children()]
    ok(any("GuiBox" in str(r) for r in rows), "neuer Container steht in der Liste")
    e5 = next(x for x in w.v.eintraege if x.name == "GuiBox")
    sd = G.SchluesselDialog(w, e5); root.update()
    ok(len(sd.tree.get_children()) == 2, "Schlüssel-Fenster: Passwort + Wiederherstellungsschlüssel")
    sd.destroy()
    w.v.trennen(e5)
    root.destroy()
shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
