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
    def einbinden_windows(port, iqn, user, chap, ser, wunsch="", fs="", label="", timeout=60):
        # wie Windows: verbinden, Platte finden, ggf. formatieren, Buchstabe (Wunsch, sonst frei gewählt)
        STATE["calls"].append("verbinden"); STATE["vport"] = (port, chap, iqn)
        if fs: STATE["calls"].append("formatieren"); STATE["label"] = label
        return {"Disk": 9, "Part": 1, "Letter": (wunsch or "T")[:1].upper(), "FS": fs or "NTFS",
                "Pfad": "\\\\?\\Volume{virt}\\"}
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
ok(D.Verwaltung.dateisystem_da(e), "umgewandeltes Laufwerk: NTFS wird durch die Verschlüsselung hindurch erkannt")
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
alte_sicherung = e2.lw.kopf_sichern()                   # Stand „verschlüsselt“ – für die Prüfung weiter unten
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
# Falls beim Abschluss das Zurücksetzen des Typs scheitert: Partition ist entschlüsselt, aber noch „Tropfen“ (versteckt)
STATE["typ"], STATE["attr"] = K.GPT_TROPFEN, 0xC000000000000000
v3 = D.Verwaltung(log=lambda m: None, kdf=KDF); v3.anbinden = True
e_kl = next((x for x in v3.suchen(Fake.inventar()) if x.quelle == "partition"), None)
ok(e_kl is not None and e_kl.fehler_art == "klartext", "entschlüsselte, aber versteckte Partition wird erkannt (⚠ schon entschlüsselt)")
try:
    V_ = __import__("tropfen.laufwerk.volume", fromlist=["x"])
    tt = T.PosixTraeger(DISK, 512, base=POFF, size=STATE["size"])
    V_.kopf_einspielen(tt, alte_sicherung, "Geheim-123"); ok(False, "Einspielen auf Klartext")
except K.KopfFehler as ex:
    ok("unverschlüsselt" in str(ex), "alte Kopf-Sicherung auf schon entschlüsselte Partition: abgelehnt (Daten bleiben heil)")
l_kl = v3.sichtbar_machen(e_kl)
ok(STATE["typ"] == K.GPT_BASIC and STATE["attr"] == 0 and e_kl not in v3.eintraege,
   "„Wieder als normales Laufwerk zeigen“: Typ normal, Attribute weg – Daten unverändert")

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
n0 = STATE["calls"].count("gesperrt")
ok(e3.vpfad.startswith("\\\\?\\Volume{"), "Einbinden merkt sich den Volume-Pfad der Tropfen-Platte")
v.trennen(e3)
ok(STATE["calls"].count("gesperrt") == n0 + 1 and e3.vpfad == "" and not e3.eingebunden,
   "Trennen sperrt über den gemerkten Volume-Pfad (kein eigener PowerShell-Lauf)")
cfg = D.cfg_laden()
ok(cp in cfg.get("container", []), "Container ist gemerkt")
v4 = D.Verwaltung(log=lambda m: None, kdf=KDF); lst = v4.suchen(None)
ok(any(x.pfad == cp for x in lst), "Container wird beim nächsten Start gefunden")
# gemerkter Container, dessen Datei fehlt (USB-Stick ab): bleibt sichtbar, lässt sich aus der Liste nehmen
weg = os.path.join(TMP, "nicht-da.tlw")
D.cfg_speichern(dict(D.cfg_laden(), container=D.cfg_laden().get("container", []) + [weg]))
e_weg = next((x for x in v4.suchen(None) if x.pfad == weg), None)
ok(e_weg is not None and e_weg.lw is None and e_weg.fehler_art == "fehlt",
   "fehlende Container-Datei: bleibt in der Liste (⚠ nicht gefunden) statt still zu verschwinden")
v4.container_vergessen(e_weg)
ok(weg not in D.cfg_laden().get("container", []) and e_weg not in v4.eintraege and os.path.exists(cp),
   "„Aus der Liste nehmen“: nur vergessen, keine Datei angefasst")
# beide Kopf-Kopien kaputt: Container wird als „Kopf beschädigt“ gezeigt; Sicherung (gesperrt gemacht) einspielen
e_box = next(x for x in v4.eintraege if x.pfad == cp)
sicherung = e_box.lw.kopf_sichern()
groesse_c = os.path.getsize(cp)
with open(cp, "r+b") as f:
    for pos in (groesse_c - K.META, groesse_c - K.HDR):
        f.seek(pos + 200); f.write(b"kaputt" * 10)
v4.suchen(None)
ok(e_box in v4.eintraege and e_box.lw is None and e_box.fehler_art == "kopf", "kaputter Kopf: Container bleibt sichtbar (Kopf beschädigt)")
try:
    v4.kopf_wiederherstellen(e_box, sicherung, "falsches-pw"); ok(False, "falsches Passwort beim Einspielen")
except PermissionError:
    ok(e_box.lw is None, "Einspielen mit falschem Passwort: abgelehnt, nichts verändert")
v4.kopf_wiederherstellen(e_box, sicherung, "Box-Passwort1")
ok(e_box.lw is not None and not e_box.fehler and v4.entsperren(e_box, "Box-Passwort1"),
   "Kopf-Sicherung eingespielt – Container lässt sich wieder entsperren")
try:
    e_box.lw.sperren(); v4.kopf_wiederherstellen(e_box, sicherung, "Box-Passwort1"); ok(False, "heiler Kopf")
except K.KopfFehler as ex:
    ok("in Ordnung" in str(ex), "Einspielen bei heilem Kopf: abgelehnt („nichts einzuspielen“)")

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
    root.update()
    # nur ein Laufwerke-Fenster gleichzeitig (ein zweites würde dieselben Laufwerke doppelt einbinden)
    ok(G.einzig() and subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); from tropfen.gui import "
                                      "laufwerke as G; print(G.einzig())" % os.path.join(HERE, "..")],
                                     capture_output=True, text=True).stdout.strip() == "False",
       "nur ein Laufwerke-Fenster: ein zweiter Start merkt, dass schon eins läuft")
    # (3.9.7) Explorer: Rechtsklick auf ein Laufwerk / Doppelklick auf .tlw → Auftrag an das laufende Fenster
    ok(G.laeuft_schon(), "Explorer-Auftrag: erkennt das schon laufende Laufwerke-Fenster")
    G.auftrag_geben("sperren", "g:\\")
    a = G.auftrag_holen()
    ok(a is not None and a["art"] == "sperren" and a["ziel"] == "G:" and G.auftrag_holen() is None,
       "Explorer-Auftrag: wird abgelegt (Buchstabe aus „g:\\“) und genau einmal abgeholt")
    ok(G.auftrag_geben("formatieren", "G:") == 2 and G.auftrag_holen() is None, "Explorer-Auftrag: unbekannte Art abgelehnt")
    G.auftrag_zurueck({"art": "sperren", "ziel": "G:", "zeit": time.time() - 3600})
    ok(G.auftrag_holen() is None, "Explorer-Auftrag: veralteter Auftrag verfällt (z. B. Windows-Nachfrage abgelehnt)")
    aufrufe = []
    alt_ein, alt_info = w.einbinden, G.messagebox.showinfo
    w.einbinden = lambda e=None, *a, **k: aufrufe.append(("ein", e.name if e else None))
    G.messagebox.showinfo = lambda *a, **k: aufrufe.append(("info", a[1] if len(a) > 1 else ""))
    G.auftrag_geben("oeffnen", e5.pfad); w._auftrag_pruefen(); root.update()
    ok(("ein", "GuiBox") in aufrufe and w._sel() is e5, "Doppelklick auf .tlw: Container gewählt und Entsperren gestartet")
    aufrufe.clear()
    G.auftrag_geben("sperren", "Q:"); w._auftrag_pruefen(); root.update()
    ok(aufrufe and aufrufe[0][0] == "info" and "Q:" in aufrufe[0][1], "Rechtsklick „sperren“ auf ein fremdes Laufwerk: verständlicher Hinweis")
    aufrufe.clear()
    G.auftrag_geben("verschluesseln", "Q:"); w._auftrag_pruefen(); root.update()
    nd = [t for t in root.winfo_children() if isinstance(t, G.NeuDialog)]
    ok(nd and nd[-1].vorwahl == "Q", "Rechtsklick „Mit Tropfen verschlüsseln…“: Neu-Dialog mit diesem Laufwerk vorgewählt")
    for _ in range(30):                                     # Prüfung des Laufwerks läuft kurz nach dem Öffnen
        root.update(); time.sleep(0.02)
    ok(any(a[0] == "info" and "Q:" in a[1] and "nicht gefunden" in a[1] for a in aufrufe),
       "Laufwerk, das es nicht gibt (Netz-/CD-Laufwerk): verständlicher Hinweis statt leerer Auswahl")
    # Windows-Laufwerk / BitLocker / FAT: sagen warum, und gleich einen Container auf dem Laufwerk vorschlagen
    for teil, wort in (({"Letter": "C", "System": True, "FS": "NTFS"}, "Windows-Laufwerk"),
                       ({"Letter": "E", "FS": "NTFS", "BitLocker": {"an": True}}, "BitLocker"),
                       ({"Letter": "F", "FS": "FAT32"}, "FAT32")):
        w.inv = {"disks": [{"Number": 9, "Name": "Test", "Bus": "USB", "Size": 1 << 34, "Teile": [dict(teil, Nr=1, Size=1 << 33)]}]}
        aufrufe.clear()
        lw = teil["Letter"]
        d2 = G.NeuDialog(w, vorwahl=lw); d2._vorwahl_pruefen(); root.update()
        ok(aufrufe and wort in aufrufe[0][1] and d2.art.get() == "container"
           and d2.c_pfad.get() == lw + ":\\" + G.standard_datei(), f"Rechtsklick auf {wort}: Hinweis und Container auf {lw}: vorgeschlagen")
        d2.destroy()
    w.inv = None
    for t in nd: t.destroy()
    w.einbinden, G.messagebox.showinfo = alt_ein, alt_info
    G.einzig_freigeben()
    ok(subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); from tropfen.gui import laufwerke as G; "
                       "print(G.einzig())" % os.path.join(HERE, "..")], capture_output=True, text=True).stdout.strip() == "True",
       "nach dem Freigeben darf wieder ein Fenster starten")
    # Kleinigkeiten der Oberfläche
    ok(G.schichten(True, False) == "Tropfen über BitLocker" and G.schichten(False, True) == "BitLocker über Tropfen"
       and G.schichten(False, False) == "nur Tropfen" and G.dauer(90) == "2 min" and G.dauer(3 * 3600 + 25 * 60) == "3 h 25 min"
       and G.buchstabe_von("C:\\Users\\x.tlw") == "C" and G.buchstabe_von("/home/x.tlw") == "",
       "Schichten in Worten, Restzeit lesbar, Laufwerksbuchstabe aus dem Pfad")
    # falsches Passwort: Tropfen fragt gleich nochmal (mit roter Zeile), das richtige bindet ein
    w._liste(); root.update()
    iid = next(i for i in w.tree.get_children() if "GuiBox" in str(w.tree.item(i, "values")))
    w.tree.selection_set(iid); root.update()
    antworten = ["falsch-falsch", "Gui-Passwort1"]
    gesehen = []
    def tippen():
        for t in root.winfo_children():
            if isinstance(t, tk.Toplevel) and t.winfo_exists() and "entsperren" in t.title():
                texte = [c.cget("text") for c in t.winfo_children() if c.winfo_class() == "TLabel"]
                gesehen.append(any("nicht richtig" in x for x in texte))
                t.var.set(antworten.pop(0)); t._ok()
                break
        if antworten:
            root.after(100, tippen)
    root.after(100, tippen)
    w.einbinden()
    for _ in range(600):
        root.update(); time.sleep(0.02)
        if e5.eingebunden and not w.busy: break
    ok(gesehen == [False, True] and e5.eingebunden,
       "falsches Passwort: gleich nochmal gefragt (rote Zeile), mit dem richtigen eingebunden")
    ok("disabled" in w.btn["ein"].state() and "disabled" not in w.btn["aus"].state(), "Knöpfe passen zum Zustand (offen)")
    # „Mehr ▾“ und Rechtsklick: nur, was gerade geht
    w._knoepfe()
    zust = {m[0]: w.mehr.entrycget(i, "state") for i, m in enumerate(w.MEHR) if m is not None}
    ok(zust["umbenennen"] == "normal" and zust["sichern"] == "normal" and zust["einspielen"] == "disabled"
       and zust["vergessen"] == "disabled", "„Mehr ▾“: eingebundener Container – Umbenennen/Kopf sichern ja, Einspielen/Vergessen nein")
    # Schlüssel-Fenster: „Dieser PC“ entfernen löscht auch das in Windows gemerkte Geheimnis
    G.WIN = True
    Fake.dpapi = staticmethod(lambda b, schuetzen: b)
    w.v.auto_an(e5)
    sd = G.SchluesselDialog(w, e5); root.update()
    auto_id = next(x["id"] for x in e5.lw.kopf["slots"] if x["art"] == "auto")
    ok(w.v.auto_hat(e5) and sd.auto.get(), "automatisch entsperren eingeschaltet (Platz + gemerktes Geheimnis)")
    sd.tree.selection_set(auto_id); root.update()
    alt_jn = G.messagebox.askyesno
    G.messagebox.askyesno = lambda *a, **k: True
    sd.weg()
    for _ in range(200):
        root.update(); time.sleep(0.02)
        if not w.busy: break
    G.messagebox.askyesno = alt_jn
    ok(not w.v.auto_hat(e5) and not any(x["art"] == "auto" for x in e5.lw.kopf["slots"]) and not sd.auto.get(),
       "„Dieser PC“ im Schlüssel-Fenster entfernt: Platz UND gemerktes Geheimnis weg, Haken aus")
    sd.destroy(); G.WIN = False
    # Linux: Tropfen stellt die Platte nur bereit – die Befehle für open-iscsi stimmen mit der laufenden Platte überein
    import re
    txt = w.v.linux_befehle(e5)
    m = re.search(r"-T (\S+) -p 127\.0\.0\.1:(\d+) -o update -n node\.session\.auth\.password -v (\S+)", txt)
    ok(m is not None and "mkfs.ntfs" in txt and "--login" in txt and "--logout" in txt and not D.Verwaltung.dateisystem_da(e5),
       "Linux: Befehle für open-iscsi (neuer Container ohne Dateisystem: mit mkfs)")
    ok(any(isinstance(t, tk.Toplevel) and "Linux" in t.title() for t in root.winfo_children()),
       "Linux: nach dem Einbinden zeigt das Fenster die Befehle")
    if m and shutil.which("qemu-img"):
        iqn5, port5, chap5 = m.groups()
        r5 = subprocess.run(["qemu-img", "info", f"iscsi://tropfen%{chap5}@127.0.0.1:{port5}/{iqn5}/0"],
                            capture_output=True, text=True)
        ok(r5.returncode == 0 and "virtual size" in r5.stdout,
           "Linux: mit den Angaben aus den Befehlen lässt sich die Platte wirklich öffnen (iSCSI mit CHAP)")
    # Schließen trennt im Hintergrund; was nicht getrennt werden kann, hält das Fenster offen
    import tkinter.messagebox as mb
    warnungen = []
    alt_ja, alt_warn = mb.askyesnocancel, mb.showwarning
    G.messagebox.askyesnocancel = lambda *a, **k: True
    G.messagebox.showwarning = lambda *a, **k: warnungen.append(a)
    echt = w.v.trennen
    def klemmt(e, erzwingen=False, schluessel_behalten=False):
        raise W.WinFehler("Windows hat die Tropfen-Platte nicht abgemeldet. B Falscher Parameter")
    w.v.trennen = klemmt
    w._schliessen()
    for _ in range(300):
        root.update(); time.sleep(0.02)
        if not w.busy: break
    ok(warnungen and "GuiBox" in str(warnungen[0]) and not w._zu and root.winfo_exists() and e5.eingebunden,
       "Schließen: Laufwerk, das Windows festhält, bleibt eingebunden – Fenster bleibt offen, Warnung")
    ok("Neustart" in G.festgehalten(W.WinFehler("Windows hat die Tropfen-Platte nicht abgemeldet. x")) or
       "neu starten" in G.festgehalten(W.WinFehler("Windows hat die Tropfen-Platte nicht abgemeldet. x")),
       "verständliche Meldung, wenn Windows die Platte festhält")
    w.v.trennen = echt
    w._schliessen()
    for _ in range(300):
        try:
            root.update()
        except tk.TclError:
            break
        time.sleep(0.02)
    ok(w._zu and not e5.eingebunden, "Schließen: alles sicher getrennt, Fenster zu")
    prot = open(G.protokoll_pfad(), encoding="utf-8").read() if os.path.exists(G.protokoll_pfad()) else ""
    ok("gestartet" in prot and "geschlossen" in prot and "Gui-Passwort1" not in prot and "Box-Passwort1" not in prot,
       "Protokoll steht auch in einer Datei (Start, Schließen) – ohne Passwörter")
    G.messagebox.askyesnocancel, G.messagebox.showwarning = alt_ja, alt_warn
shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
