"""3.9.7: Das richtige Laufwerk, und nur das. Zwei genau gleiche Festplatten (D: und Y:), eine Windows-Attrappe, die ihre Nummern vertauschen
   kann, und das echte Fenster: Nichts ist vorgewählt, jede Wahl bleibt, die andere Platte bleibt Byte für Byte gleich. Dazu: Der
   Wiederherstellungsschlüssel liegt am gewählten Ort, bevor etwas verschlüsselt wird; Sperren hängt nicht, wenn ein fremdes Programm die
   Platte festhält; ein Plattenfehler im ersten Schritt macht aus halb Verschlüsseltem nie wieder ein „normales“ Laufwerk."""
import atexit, hashlib, os, re, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
TMP = tempfile.mkdtemp(prefix="lwwahl-"); atexit.register(shutil.rmtree, TMP, True)
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "cfg")
os.makedirs(os.path.join(TMP, "cfg")); os.makedirs(os.path.join(TMP, "Dokumente"))
with open(os.path.join(TMP, "cfg", "user-dirs.dirs"), "w") as f: f.write(f'XDG_DOCUMENTS_DIR="{TMP}/Dokumente"\nXDG_DESKTOP_DIR="{TMP}"\n')
from tropfen.core.keys import parse_extra
from tropfen.laufwerk import ablage as A, dienst as D, iscsi as I, kopf as K, ntfs as N, traeger as T, windows as W
D.Verwaltung._linux_geht = staticmethod(lambda: False)
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
KDF, MiB = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}, 1 << 20
EXTRA = "hex:" + "3c" * 64
BUND = {"s1_master": "Gm4!Vk8#Qs-lang", "s2_master": "Np2@Xe6$Lw-lang", "s3_master": "Tj9%Bd3&Rh-lang", "extra_text": EXTRA, "extra": parse_extra(EXTRA)}

# ---------------------------------------------------------------- Bestand: was steht in der Liste, was geht nicht und warum
def platte(nr, uid, *teile, name="ST24000NM002H-3KS133", **kw):
    return dict({"Number": nr, "Name": name, "Serial": "SN-" + uid, "Uid": uid, "Guid": "{" + uid + "}", "Sig": "", "Bus": "SATA", "Stil": "GPT",
                 "Size": 22 << 40, "LBS": 512, "IsBoot": False, "IsSystem": False, "Offline": False, "ReadOnly": False, "Teile": list(teile)}, **kw)
def teil(nr, lw, fs="NTFS", name="", off=MiB, gr=21 << 40, frei=16 << 40, typ="Basic", **kw):
    return dict({"Nr": nr, "Offset": off, "Size": gr, "Letter": lw, "Gpt": "", "Mbr": 0, "Typ": typ, "Guid": "", "FS": fs, "Label": name, "Frei": frei,
                 "VolPfad": f"\\\\?\\Volume{{{lw or nr}}}\\", "BitLocker": None, "Tropfen": False, "System": False, "Auslagerung": False}, **kw)
def pc(y=0, d=1):
    """Wie Tengs PC: Y: und D: auf zwei genau gleichen Platten, dazu Windows und ein paar andere."""
    return {"sys": "C", "bitlocker": True, "iscsi": "Running", "disks": sorted([
        platte(y, "AAAA", teil(2, "Y", name="Daten")), platte(d, "BBBB", teil(2, "D", name="")),
        platte(2, "CCCC", teil(1, "", "", typ="Reserved"), teil(3, "C", name="Windows", System=True), teil(4, "F", name="Arbeit", off=1 << 40),
               name="Samsung SSD 990", IsBoot=True),
        platte(3, "DDDD", teil(1, "E", "exFAT", "Stick", gr=1 << 36, frei=1 << 35), name="SanDisk Ultra", Bus="USB"),
        platte(4, "EEEE", teil(1, "G", name="Geheim", BitLocker={"an": True}), teil(2, "", "", off=1 << 44), name="WD Red"),
        platte(5, "FFFF", teil(1, "H", name="Auslager", Auslagerung=True), name="Kingston")], key=lambda x: x["Number"])}
inv = pc()
zz = {z["lw"]: z for z in W.ziele(inv, "umwandeln", (), set())}
ok(list(zz) == ["C:", "D:", "E:", "F:", "G:", "H:", "Y:", ""], "Liste „Wo?“: alle Laufwerke des PCs, nach Buchstaben sortiert, ohne Buchstaben zuletzt")
ok(sorted(k for k, z in zz.items() if not z["grund"]) == ["D:", "F:", "Y:"], "ohne Datenverlust gehen genau die NTFS-Laufwerke ohne BitLocker und ohne Windows")
ok("Windows-Laufwerk" in zz["C:"]["grund"] and "exFAT" in zz["E:"]["grund"] and "BitLocker" in zz["G:"]["grund"] and "Auslagerungsdatei" in zz["H:"]["grund"]
   and "ohne Dateisystem" in zz[""]["grund"] and all(zz[k]["container"] for k in ("C:", "E:", "G:")) and not zz[""]["container"],
   "die anderen stehen mit Grund da, und wo eine Container-Datei darauf ginge")
ok("SSD 990" in zz["F:"]["platte"] and "(Datenträger 2)" in zz["F:"]["platte"] and zz["Y:"]["belegt"] == 5 << 40, "Festplatte, Datenträger-Nummer und belegter Platz stimmen")
pp = {z["lw"]: z["grund"] for z in W.ziele(inv, "partition", (), {"F"})}
ok(not pp["E:"] and not pp["G:"] and not pp[""] and "Windows" in pp["C:"] and "läuft Tropfen" in pp["F:"], "„Partition neu einrichten“: auch exFAT, BitLocker und leer – nie Windows und nie das Laufwerk, von dem Tropfen läuft")
gg = {z["disk"]["Number"]: z for z in W.ziele(inv, "datentraeger", (), set())}
ok("Windows" in gg[2]["grund"] and not gg[0]["grund"] and gg[4]["lw"] == "G:" and gg[0]["teil"] is None, "„Ganzer Datenträger“: der mit Windows geht nicht")
class E_:
    eingebunden, quelle, disk, part, vdisk, name, pfad = True, "partition", 1, 2, 9, "Daten D", ""
class C_:
    eingebunden, quelle, disk, part, vdisk, name, pfad = True, "container", None, None, 8, "Box", "F:\\x.tlw"
mit = dict(inv, disks=inv["disks"] + [platte(9, "V", teil(1, "T"), name="TROPFEN Tropfen-Laufwerk"), platte(8, "U", teil(1, "S"), name="TROPFEN Tropfen-Laufwerk")])
oo = {z["lw"]: z for z in W.ziele(mit, "umwandeln", (E_, C_), set())}
ok(oo["T:"]["tropfen"] and "schon ein Tropfen" in oo["T:"]["grund"] and "Box" in oo["F:"]["grund"]
   and "Daten D" in {z["disk"]["Number"]: z for z in W.ziele(mit, "datentraeger", (E_,), set())}[1]["grund"],
   "offene Tropfen-Laufwerke, das Laufwerk eines offenen Containers und ihr Datenträger sind geschützt")
ken_d = zz["D:"]["ken"]
ok(W.finden(ken_d, pc(y=1, d=0))[0]["Number"] == 0, "Windows hat die Datenträger umnummeriert: D: wird an seiner Kennung wiedererkannt")
for was, neu in (("Buchstabe jetzt an einer anderen Platte", dict(inv, disks=[platte(0, "AAAA", teil(2, "D")), platte(1, "BBBB", teil(2, "Y"))])),
                 ("Platte weg", dict(inv, disks=[x for x in inv["disks"] if x["Number"] != 1])),
                 ("Partition anders groß", dict(inv, disks=[platte(1, "BBBB", teil(2, "D", gr=1 << 40))])),
                 ("zwei, die gleich aussehen", dict(inv, disks=inv["disks"] + [platte(7, "BBBB", teil(2, "D"))]))):
    try: W.finden(ken_d, neu); ok(False, was)
    except W.ZielWeg: ok(True, f"{was}: Tropfen fasst nichts an")

# ---------------------------------------------------------------- Ort des Wiederherstellungsschlüssels
wh = K.wh2_neu(); dok = os.path.join(TMP, "Dokumente")
ok(A.orte()[:2] == [dok, TMP] if os.name != "nt" else A.orte() and all(os.path.isdir(o) for o in A.orte()), f"Vorschläge: Dokumente und Schreibtisch, wo sie wirklich liegen {A.orte()}")
def nur_du(p):                                               # Linux/macOS: Rechte 600 · Windows: Zugriffsliste ohne andere Benutzer
    if os.name != "nt": return os.stat(p).st_mode & 0o77 == 0
    liste = subprocess.run(["icacls", p], capture_output=True, text=True).stdout
    return "SYSTEM" in liste and not re.search(r"Users:|Everyone|Authenticated", liste)
p1 = A.vorschlag(dok, 'Da/ten: "Y"'); A.schreiben(p1, "Daten", "Y:, 22 TB", wh)
ok(os.path.basename(p1).endswith("-Da-ten- -Y.txt") and K.wh2_aus_text(open(p1, encoding="utf-8").read()) == K.wh2_lesen(wh) and nur_du(p1),
   "Datei: erlaubter Name, Schlüssel daraus wieder lesbar, nur für dich")
vorher = open(p1, "rb").read(); p2 = A.vorschlag(dok, 'Da/ten: "Y"')
try: A.schreiben(p1, "x", "", K.wh2_neu()); ok(False, "überschrieben")
except OSError: ok(open(p1, "rb").read() == vorher and p2 != p1 and p2.endswith("-2.txt"), "der Schlüssel eines anderen Laufwerks wird nie überschrieben, der nächste Vorschlag ist frei")
ok("Bitte wählen" in A.pruefen("")[0] and "gibt es nicht" in A.pruefen(os.path.join(TMP, "weg", "a.txt"))[0] and "gibt es schon" in A.pruefen(p1)[0]
   and "in dem Ordner" in A.pruefen(p2, (), dok)[0] and A.pruefen(p2) == ("", ""), "unpassende Orte werden mit Grund abgelehnt")
os.makedirs(os.path.join(TMP, "Dropbox", "a")); ok("Cloud" in A.pruefen(os.path.join(TMP, "Dropbox", "a", "s.txt"))[1], "Ordner in der Cloud: Hinweis, aber erlaubt")
ab = A.Ablage("datei", p2, "Daten", ""); ab.sichern(wh); da = os.path.exists(p2); ab.zurueck()
ok(da and not os.path.exists(p2) and not ab.text, "doch nichts verschlüsselt: die Datei ist wieder weg")

if not all(shutil.which(x) for x in ("mkntfs", "ntfscp", "ntfsresize", "ntfscat")):
    print("(ntfsprogs fehlen – Rest übersprungen)\n" + (f"{fails} FEHLER" if fails else "ALLE OK")); sys.exit(1 if fails else 0)

# ---------------------------------------------------------------- Windows-Attrappe mit zwei gleichen Platten, deren Nummern sich vertauschen lassen
POFF, PSIZE = MiB, 200 * MiB
class Platte:
    def __init__(self, uid, lw):
        self.uid, self.lw, self.typ, self.size, self.img = uid, lw, K.GPT_BASIC, PSIZE, os.path.join(TMP, uid + ".img")
        with open(self.img, "wb") as f: f.truncate(POFF + PSIZE + MiB)
        p = os.path.join(TMP, "p.img")
        with open(p, "wb") as f: f.truncate(PSIZE)
        subprocess.run(["mkntfs", "-F", "-Q", "-q", "-L", "DATEN", p], check=True, capture_output=True)      # beide heißen gleich
        q = os.path.join(TMP, "q.bin"); open(q, "wb").write(hashlib.sha256(uid.encode()).digest() * 100_000)
        subprocess.run(["ntfscp", "-f", p, q, "datei.bin"], check=True, capture_output=True)
        with open(self.img, "r+b") as f: f.seek(POFF); f.write(open(p, "rb").read())
    def hash(self): return hashlib.sha256(open(self.img, "rb").read()).hexdigest()
    def heil(self):
        p = os.path.join(TMP, "h.img")
        with open(self.img, "rb") as f: f.seek(POFF); open(p, "wb").write(f.read(self.size))
        return subprocess.run(["ntfscat", "-f", p, "datei.bin"], capture_output=True).stdout == hashlib.sha256(self.uid.encode()).digest() * 100_000
S = {}
def frisch():
    S.clear(); S.update(nr=[Platte("AAAA", "Y"), Platte("BBBB", "D")], calls=[], halten=0, vertauschen=0, geraet=None, griff={})
class Griff:                                                       # ein gesperrtes Laufwerk zeigt immer auf seine Platte
    versuche, gesperrt, erzwungen = 1, True, False
    def __init__(self, pfad, erzwingen=False, muss_sperren=False):
        self.h = next(p for p in S["nr"] if p.uid in pfad) if "Volume{virt" not in pfad else None
        S["calls"].append("gesperrt"); S["griff"]["h"] = self.h
        if S["vertauschen"] == 2: S["nr"].reverse(); S["vertauschen"] = 0
    def dasd(self): return True
    def close(self): pass
class Fake:
    WinFehler, LaufwerkBenutzt, ZielWeg, Angefangen = W.WinFehler, W.LaufwerkBenutzt, W.ZielWeg, W.Angefangen
    kennung, finden, ziele = staticmethod(W.kennung), staticmethod(W.finden), staticmethod(lambda inv, art, e=(), eigene=None: W.ziele(inv, art, e, set()))
    WIN, Gesperrt, ntfs_sektoren, _l = True, Griff, staticmethod(W.ntfs_sektoren), staticmethod(W._l)
    disk_pfad = staticmethod(lambda n: S["nr"][n].img)
    part_pfad = staticmethod(lambda d, p: os.path.join(TMP, "gibt-es-nicht"))
    geraet_von = staticmethod(lambda h: S["geraet"] or ((S["nr"].index(h), 2) if h in S["nr"] else (9, 1)))
    schattenkopien = staticmethod(lambda p: 0); fehlerhaft = staticmethod(lambda p: False)
    ist_admin = staticmethod(lambda: True); autostart_an = staticmethod(lambda: False); aufraeumen = staticmethod(lambda **k: "alte Tropfen-Sitzungen: 0,")
    arbeitsordner_sichern = staticmethod(lambda: None); tempo_messen = staticmethod(lambda d, a, l: (200e6, 0.012))
    volume_pfad = staticmethod(lambda d, p: f"\\\\?\\Volume{{{S['nr'][d].uid}}}\\"); wer_benutzt = staticmethod(lambda lw: [])
    explorer = staticmethod(lambda b: S["calls"].append("explorer:" + b))
    @staticmethod
    def inventar():
        if S["vertauschen"] == 1: S["nr"].reverse(); S["vertauschen"] = 0          # genau zwischen Auswählen und Anfangen
        out = []
        for n, p in enumerate(S["nr"]):
            with open(p.img, "rb") as f: f.seek(POFF); fs = "NTFS" if f.read(512)[3:11] == b"NTFS    " and p.typ == K.GPT_BASIC else ""
            out.append(platte(n, p.uid, teil(2, p.lw if fs else "", fs, "DATEN" if fs else "", gr=p.size, frei=150 * MiB, VolPfad=f"\\\\?\\Volume{{{p.uid}}}\\" if p.typ == K.GPT_BASIC else "",
                                             Tropfen=p.typ == K.GPT_TROPFEN), Size=POFF + PSIZE + MiB))
        if S.get("virt"): out.append(platte(9, "virt", teil(1, S["virt"], name="DATEN"), name="TROPFEN Tropfen-Laufwerk", Bus="iSCSI"))
        return {"disks": out, "bitlocker": True, "iscsi": "Running", "sys": "C"}
    @staticmethod
    def verkleinern(d, p, size):
        x = S["nr"][d]; q = os.path.join(TMP, "v.img")
        with open(x.img, "rb") as f: f.seek(POFF); open(q, "wb").write(f.read(x.size))
        subprocess.run(["ntfsresize", "-f", "-f", "-s", str(size), q], check=True, capture_output=True, input=b"y\n"); subprocess.run(["ntfsfix", "-d", q], check=True, capture_output=True)
        with open(x.img, "r+b") as f: f.seek(POFF); f.write(open(q, "rb").read())
        x.size = size
    @staticmethod
    def partition_info(d, p): x = S["nr"][d]; return {"stil": "GPT", "offset": POFF, "laenge": x.size, "nr": p, "typ": x.typ}
    @staticmethod
    def partition_wachsen(d, p, n): S["nr"][d].size += n
    @staticmethod
    def tropfen_typ(d, p, alt=None): S["nr"][d].typ = K.GPT_TROPFEN; S["calls"].append(f"typ:{S['nr'][d].uid}"); return alt
    @staticmethod
    def buchstabe_entfernen(d, p, l): S["calls"].append(f"weg:{S['nr'][d].uid}")
    @staticmethod
    def buchstabe_setzen(d, p, l=""): S["calls"].append(f"setzen:{d}:{l}"); return l or "T"
    @staticmethod
    def belegung_eingehaengt(pfad, daten, stueck):
        x = next(p for p in S["nr"] if p.uid in pfad)
        with T.PosixTraeger(x.img, 512, base=POFF, size=x.size, nur_lesen=True) as t: return N.belegung(t, daten, stueck)[0]
    @staticmethod
    def dateisystem_erweitern(l): S["calls"].append("erweitern:" + l)
    @staticmethod
    def datentraeger_leeren(dk, stil="GPT"):
        x = S["nr"][dk["Number"]]; assert x.uid == dk["Uid"]; S["calls"].append("geleert:" + x.uid)
        with open(x.img, "r+b") as f: f.seek(POFF); f.write(bytes(PSIZE))
        return 2
    @staticmethod
    def einbinden_windows(port, iqn, user, chap, ser, wunsch="", fs="", label="", timeout=60, ordner="", wecken=False, nur_lesen=False):
        S["calls"].append("einbinden" + (":geweckt" if wecken else "")); S["port"] = port
        if S.get("bindet_nicht"): raise W.WinFehler("Die Tropfen-Platte ist in Windows nicht erschienen.")
        S["virt"] = (wunsch or "T")[:1]
        return {"Disk": 9, "Part": 1, "Letter": S["virt"], "FS": fs or "NTFS", "Pfad": "\\\\?\\Volume{virt}\\"}
    @staticmethod
    def trennen(port, iqn, ser="", zeit=12):
        S["calls"].append("trennen")
        if S["halten"]: return {"weg": False, "offline": S.get("offline", True), "bericht": "Ein Programm hält die Tropfen-Platte noch offen\n(0xefff0040)"}
        S["virt"] = ""; return {"weg": True, "offline": True, "bericht": "abgemeldet"}
    @staticmethod
    def platte_einschalten(d): S["calls"].append(f"ein:{d}")
sys.modules["tropfen.laufwerk.windows"] = Fake
import tropfen.laufwerk as pkg; pkg.windows = Fake
T.GriffTraeger = lambda h, bs, size: T.PosixTraeger(h.img, bs, base=POFF, size=size)          # schreibt dorthin, wohin der gesperrte Griff zeigt
def dienst():
    m = []; v = D.Verwaltung(log=m.append, kdf=KDF); v.anbinden = True; v.meld = m; return v
def ken(lw): return next(z["ken"] for z in Fake.ziele(Fake.inventar(), "umwandeln") if z["lw"] == lw)
def fertig(e):
    for _ in range(900):
        if e.lw.kopf["zustand"] == "fertig" or e.fehler: break
        time.sleep(0.05)
    return e.lw.kopf["zustand"] == "fertig"

# D: verschlüsseln, während Y: gleich aussieht – auch wenn Windows die Nummern genau zwischen Auswahl und Start vertauscht
for tausch in (0, 1):
    frisch(); y, d = S["nr"]; vor = y.hash(); v = dienst(); k_ = ken("D:"); S["vertauschen"] = tausch
    e, _wh = v.umwandeln(k_, "D", BUND)
    ok(fertig(e) and y.hash() == vor and d.typ == K.GPT_TROPFEN and y.typ == K.GPT_BASIC and not d.heil() and S["nr"].index(d) == e.disk,
       "D: verschlüsselt, Y: Byte für Byte unverändert" + (" – obwohl Windows die Nummern gerade vertauscht hat" if tausch else ""))
    v.trennen(e); e.schliessen()
frisch(); y, d = S["nr"]; vor = y.hash(), d.hash(); v = dienst(); k_ = ken("D:"); S["vertauschen"] = 2; S["calls"].clear()
v.umwandeln_absagen = lambda k: S["calls"].append("absagen")
try: v.umwandeln(k_, "D", BUND); ok(False, "falsche Platte nicht bemerkt")
except W.ZielWeg: ok(y.hash() == vor[0] and d.heil() and d.typ == K.GPT_BASIC and "absagen" in S["calls"] and not v.eintraege, "Nummern erst nach dem Sperren vertauscht: Der gesperrte Griff zeigt es, nichts wird angefasst")

# Wiederherstellungsschlüssel: erst gespeichert, dann verschlüsselt. Geht das Speichern nicht, bleibt das Laufwerk, wie es war
frisch(); y, d = S["nr"]; v = dienst(); gesehen = []
def sichern(text): gesehen.append((d.typ, d.heil(), len(K.wh2_lesen(text))))
e, wh_d = v.umwandeln(ken("D:"), "D", BUND, sichern=sichern)
ok(gesehen == [(K.GPT_BASIC, True, 512)] and K.wh2_lesen(wh_d) and fertig(e), "der Schlüssel ist gesichert, bevor das erste Byte verschlüsselt wird")
v.trennen(e); ok(v.einbinden(e, wh_d) == "D" and e.eingebunden, "… und er öffnet das Laufwerk"); v.trennen(e); e.schliessen()
frisch(); y, d = S["nr"]; v = dienst(); vor = y.hash()
def voll(text): raise OSError("Stick ist voll")
for art, tun in (("umwandeln", lambda: v.umwandeln(ken("D:"), "D", BUND, sichern=voll)),
                 ("partition", lambda: v.neu_partition(ken("D:"), "D", BUND, sichern=voll)),
                 ("datenträger", lambda: v.neu_partition(W.kennung(Fake.inventar()["disks"][1]), "D", BUND, sichern=voll))):
    try: tun(); ok(False, art)
    except OSError as ex: ok("Stick" in str(ex) and d.heil() and d.typ == K.GPT_BASIC and y.hash() == vor and not v.eintraege and not any("geleert" in c for c in S["calls"]),
                             f"Schlüssel lässt sich nicht speichern ({art}): nichts verschlüsselt, nichts gelöscht")
e, _ = v.neu_partition(W.kennung(Fake.inventar()["disks"][1]), "Neu", BUND)
ok(S["calls"].count("geleert:BBBB") == 1 and y.hash() == vor and e.eingebunden and e.buchstabe == "D" and e.lw.kopf["zustand"] == "fertig", "ganzer Datenträger neu: nur der gewählte wird geleert, gleich fertig, behält seinen Buchstaben")
v.trennen(e); e.schliessen()

# Die Platte streikt im ersten Schritt: Ab da darf nie wieder ein „normales“ Laufwerk daraus werden (Windows böte an, es zu formatieren)
frisch(); y, d = S["nr"]; v = dienst(); echt = D.Laufwerk.schritt
def streik(self, *a): self.t.write(self.lay.get("j", 0) or self.t.size - K.META, self.t.read(self.t.size - K.META, 4096)); raise OSError(5, "E/A-Fehler")
D.Laufwerk.schritt = streik
try: v.umwandeln(ken("D:"), "D", BUND, sichern=lambda t: gesehen.append(t)); ok(False, "Fehler verschluckt")
except W.Angefangen as ex:
    D.Laufwerk.schritt = echt
    ok(ex.eintrag in v.eintraege and not ex.eintrag.eingebunden and d.typ == K.GPT_TROPFEN and not any(c.startswith(("setzen", "erweitern")) for c in S["calls"]) and "nichts verloren" in str(ex),
       "Plattenfehler im ersten Schritt: steht gesperrt in der Liste, kein Buchstabe, NTFS wird nicht darübergelegt")
    e = ex.eintrag; ok(v.einbinden(e, gesehen[-1]) == "D" and fertig(e), "… nach dem Entsperren macht Tropfen dort weiter, mit dem gesicherten Schlüssel")
    q = os.path.join(TMP, "virt.img"); lw = e.lw; open(q, "wb").write(b"".join(lw.lesen(lw.lay["pad"] + s, min(8192, lw.lay["daten"] - s)) for s in range(0, lw.lay["daten"], 8192)))
    ok(subprocess.run(["ntfscat", "-f", q, "datei.bin"], capture_output=True).stdout == hashlib.sha256(b"BBBB").digest() * 100_000, "… alle Daten sind da")
    v.trennen(e); e.schliessen()
finally: D.Laufwerk.schritt = echt
frisch(); y, d = S["nr"]; v = dienst(); S["bindet_nicht"] = True
try: v.umwandeln(ken("D:"), "D", BUND); ok(False, "Einbinden ging nicht: verschluckt")
except W.Angefangen as ex: ok(ex.eintrag in v.eintraege and not ex.eintrag.lw.offen and d.typ == K.GPT_TROPFEN and "Entsperren" in str(ex), "nur das Einbinden ging schief: das Laufwerk steht gesperrt in der Liste")
S["bindet_nicht"] = False; v.eintraege[0].schliessen()

# Sperren, während ein fremdes Programm die Platte festhält
frisch(); y, d = S["nr"]; v = dienst(); e, _ = v.umwandeln(ken("D:"), "D", BUND); fertig(e); D.Verwaltung._nachraeumen.__defaults__ = (0.2,)
S["halten"] = 1; ziel = e.ziel; t0 = time.time(); v.trennen(e, erzwingen=True)
ok(time.time() - t0 < 5 and not e.eingebunden and not e.lw.offen and e.ziel is None and v.ruhend == {ziel.seriennr: ziel}, "Sperren klappt sofort, die Schlüssel sind weg – auch wenn Windows die Platte noch nicht loslässt")
try: ziel.p.lesen(0, 1); ok(False, "liest noch")
except I.SenseFehler as ex: ok(ex.key == 2, "die ruhende Platte gibt nichts mehr her („nicht bereit“)")
ok(v.einbinden(e, BUND) == "D" and e.ziel is ziel and not v.ruhend and "einbinden:geweckt" in S["calls"] and ziel.p is e.lw, "gleich wieder entsperrt: dieselbe Verbindung geht weiter")
v.trennen(e, erzwingen=True); S["halten"] = 0
for _ in range(100):
    if not v.ruhend: break
    time.sleep(0.05)
ok(not v.ruhend and any("losgelassen" in m for m in v.meld), "lässt das Programm los, meldet Tropfen die Platte im Hintergrund ab")
v.einbinden(e, BUND); S.update(halten=1, offline=False)
try: v.trennen(e, erzwingen=True); ok(False, "nicht offline, trotzdem als gesperrt gemeldet")
except W.WinFehler as ex: ok("lässt die Tropfen-Platte nicht los" in str(ex) and e.eingebunden and e.lw.offen and "ein:9" in S["calls"] and any(c.startswith("setzen:9:D") for c in S["calls"]),
                             "lässt sich die Platte nicht einmal abschalten: Laufwerk bleibt offen und bekommt seinen Buchstaben zurück")
S.update(halten=0, offline=True); v.trennen(e, erzwingen=True); e.schliessen()

# ---------------------------------------------------------------- das Fenster
try:
    import tkinter as tk
    root = tk.Tk()
except Exception as ex:
    print("(kein Bildschirm – Fenster-Test übersprungen)", ex); print(f"{fails} FEHLER" if fails else "ALLE OK"); sys.exit(1 if fails else 0)
from tropfen.gui import laufwerke as G
G.WIN = True; G.A.WIN = False
frisch(); y, d = S["nr"]
gesagt, antwort = [], [True]
for n_ in ("showerror", "showwarning", "showinfo"): setattr(G.messagebox, n_, lambda titel, text, _n=n_, **k: gesagt.append((_n, text)))
G.messagebox.askyesno = lambda titel, text, **k: gesagt.append(("frage", text)) or antwort[0]
w = G.Fenster(root); w.v.kdf = KDF; w.v.anbinden = True
def warte(bis=lambda: not w.busy, s=20):
    t0 = time.time()
    while time.time() - t0 < s:
        root.update(); time.sleep(0.01)
        if bis(): root.update(); return True
    return False
warte(lambda: not w.busy and w.normale)
def auftrag(art, ziel=""):                                                  # wie vom Explorer; den Ordner legt sonst auftrag_geben an
    os.makedirs(os.path.dirname(G._auftrag_pfad()), exist_ok=True)
    G.auftrag_zurueck({"art": art, "ziel": ziel, "zeit": time.time()}); w._auftrag_pruefen(); root.update()
zeile = lambda baum, lw: next(i for i in baum.get_children() if lw in baum.item(i, "values"))
ok({z["lw"] for z in w.normale.values()} == {"D:", "Y:"} and "nicht verschlüsselt" in str(w.tree.item(zeile(w.tree, "D:"), "values")), "Hauptfenster: D: und Y: stehen in der Liste, noch nicht verschlüsselt")
orte = [str(w.tree.item(zeile(w.tree, lw), "values")[1]) for lw in ("D:", "Y:")]
ok(orte[0] != orte[1] and all(o.startswith("Datenträger " + str(z["disk"]["Number"]) + ": ") for o, lw in zip(orte, ("D:", "Y:")) for z in w.normale.values() if z["lw"] == lw),
   f"zwei gleiche Festplatten: ihre Nummer steht vorn und wird nie abgeschnitten {orte}")
ok(w.btn["neu"].cget("text") == "Neu verschlüsseln…", "nichts gewählt: der Knopf nennt kein Laufwerk")
for lw in ("Y:", "D:", "Y:", "D:"):
    w.tree.selection_set(zeile(w.tree, lw)); root.update()
    ok(w.btn["neu"].cget("text") == lw + " verschlüsseln…", f"{lw} angeklickt: der Knopf heißt „{lw} verschlüsseln…“")
w.btn["neu"].invoke(); root.update(); dl = w.dialog
ok(dl.ziel and dl.ziel["lw"] == "D:" and dl.knopf.cget("text") == "D: verschlüsseln", "… und der Dialog geht mit genau diesem Laufwerk auf")
dl.destroy(); w.neu(); root.update(); dl = w.dialog
ok(dl.ziel is None and not dl.liste.selection() and "disabled" in dl.knopf.state() and "Klicke in der Liste" in dl.hinweis.cget("text"), "Dialog ohne Vorwahl: kein Laufwerk gewählt, der Knopf ist aus")
for lw in ("D:", "Y:", "D:", "Y:", "D:"):
    dl.liste.selection_set(zeile(dl.liste, lw)); root.update()
    ok(dl.ziel["lw"] == lw and dl.knopf.cget("text") == lw + " verschlüsseln", f"{lw} angeklickt: {lw} ist gewählt")
for art in ("partition", "umwandeln", "container", "umwandeln", "ordner", "umwandeln"):
    dl.art.set(art); dl._ziele(); root.update()
    if art in dl.LAUFWERK: ok(dl.ziel["lw"] == "D:" and dl.liste.item(dl.liste.selection()[0], "values")[0] == "D:", f"„Was?“ umgeschaltet ({art}): D: bleibt gewählt")
dl.art.set("datentraeger"); dl._ziele(); root.update()
ok(dl.ziel is None and "disabled" in dl.knopf.state(), "„Ganzer Datenträger“: eigene Wahl, nichts wird von selbst übernommen")
dl.liste.selection_set(zeile(dl.liste, "Y:")); root.update(); dl.art.set("umwandeln"); dl._ziele(); root.update()
ok(dl.ziel["lw"] == "D:", "… und zurück bei „Laufwerk“ ist wieder D: gewählt, nicht Y:")
S["nr"].reverse(); w.aktualisieren(); warte(); ok(dl.ziel and dl.ziel["lw"] == "D:" and dl.ziel["disk"]["Number"] == 0, "Liste neu eingelesen, Nummern vertauscht: D: bleibt D:")
auftrag("verschluesseln", "Y:")
ok(w.dialog is dl and dl.ziel["lw"] == "Y:" and len([t for t in root.winfo_children() if isinstance(t, G.NeuDialog)]) == 1, "Rechtsklick auf Y: im Explorer, während der Dialog offen ist: derselbe Dialog wechselt zu Y:")
auftrag("verschluesseln", "D:"); ok(w.dialog is dl and dl.ziel["lw"] == "D:", "… und mit Rechtsklick auf D: zu D:")
auftrag("verschluesseln", "X:"); ok(dl.ziel is None and "X:" in dl.hinweis.cget("text") and "disabled" in dl.knopf.state(), "Rechtsklick auf ein Laufwerk, das es nicht gibt: nichts gewählt statt des ersten in der Liste")
dl.liste.selection_set(zeile(dl.liste, "D:")); root.update()
warte(lambda: "ungefähr" in dl.viel[1][1].cget("text"), 10)
ok(dl.gruendlich.get() is False and "Nur was belegt ist, und alles Neue" in dl.viel[0][0].cget("text") and "ungefähr" in dl.viel[0][1].cget("text") and "ungefähr" in dl.viel[1][1].cget("text"),
   "„Wie viel?“: nur der belegte Platz und alles Neue ist vorgewählt, beide mit Dauer")
ok(dl.wh.art.get() == "datei" and dl.wh.pfad.get() == os.path.join(dok, "Tropfen-Wiederherstellungsschluessel-DATEN.txt") and not dl.wh._info.get(), "Wiederherstellungsschlüssel: Datei in „Dokumente“ vorgeschlagen, mit dem Namen des Laufwerks")
dl.name.set("Meine Daten"); root.update(); ok(dl.wh.pfad.get().endswith("-Meine Daten.txt"), "… der Name geht mit")
ort = os.path.join(TMP, "Mein Stick"); os.makedirs(ort); ort = os.path.join(ort, "schluessel D.txt")
G.filedialog.asksaveasfilename = lambda **k: ort
dl.wh.knopf.invoke(); dl.name.set("Daten D"); root.update(); ok(dl.wh.pfad.get() == ort, "… einen selbst gewählten Ort lässt Tropfen in Ruhe")
for var, x in zip(dl.bundwahl.vars, (BUND["s1_master"], BUND["s2_master"], BUND["s3_master"], EXTRA)): var.set(x)
vor = y.hash(); gesagt.clear(); antwort[0] = False; dl._los(); root.update()
frage = next((t for a, t in gesagt if a == "frage"), "")
ok(dl.winfo_exists() and all(x in frage for x in ("D: „DATEN“", "ST24000NM002H", "Datenträger 0", "SN-BBBB", "belegt: 50 MB", "Das dauert ungefähr")) and "Y:" not in frage,
   "Rückfrage nennt Buchstabe, Namen, Größe, belegten Platz, Festplatte und Seriennummer")
antwort[0] = True; gezeigt = []; G.wh_zeigen = lambda parent, name, wh, b="", datei="": gezeigt.append((name, K.wh2_lesen(wh), datei)); S["vertauschen"] = 1
dl._los(); warte(lambda: gezeigt and not w.busy, 60)
e = next((x for x in w.v.eintraege if x.name == "Daten D"), None)
ok(e is not None and fertig(e) and d.typ == K.GPT_TROPFEN and y.typ == K.GPT_BASIC and y.hash() == vor, "durch das Fenster verschlüsselt: D:, und Y: ist Byte für Byte wie vorher")
ok(gezeigt and gezeigt[0][2] == ort and K.wh2_aus_text(open(ort, encoding="utf-8").read()) == gezeigt[0][1] and "SN-BBBB" in open(ort, encoding="utf-8").read(), "der Wiederherstellungsschlüssel liegt am gewählten Ort und nennt das Laufwerk")
warte(); w.tree.selection_set(str(e.nr)); root.update()
ok(w._sel() is e and {z["lw"] for z in w.normale.values()} == {"Y:"}, "danach steht D: als Tropfen-Laufwerk in der Liste, Y: weiter als normales")
# Alles löschen: nur mit dem Buchstaben und dem Wort
w.neu(vorwahl="Y"); dl = w.dialog; dl.art.set("partition"); dl._ziele(); root.update(); dl.wh.art.set("keiner")
for var, x in zip(dl.bundwahl.vars, (BUND["s1_master"], BUND["s2_master"], BUND["s3_master"], EXTRA)): var.set(x)
ok(dl.ziel["lw"] == "Y:" and dl.knopf.cget("text") == "Y: löschen und neu einrichten", "„Partition neu einrichten“: der Knopf sagt, was passiert")
gefragt = []; alt_ein = G.Eingabe.fragen
for ein in ("LÖSCHEN", "D LÖSCHEN", "ja", None):
    G.Eingabe.fragen = classmethod(lambda cls, p, titel, text, **k: gefragt.append(text) or ein); dl._los(); root.update()
    ok(dl.winfo_exists() and y.hash() == vor and not w.busy, f"„{ein}“ eingetippt: nichts gelöscht")
ok("Y LÖSCHEN" in gefragt[0] and "belegt: 50 MB" in gefragt[0] and "SN-AAAA" in gefragt[0], "gefragt wird nach „Y LÖSCHEN“, mit allem, was auf dem Spiel steht")
G.Eingabe.fragen = alt_ein; dl.destroy()
# Tropfen geht zu, während Windows die gesperrte Platte noch hält: unsichtbar weiter, bis sie frei ist
S["halten"] = 1; w.tree.selection_set(str(e.nr)); w.trennen(); warte(lambda: not e.eingebunden and not w.busy)
w._schliessen(); warte(lambda: w._ende is not None, 5)
ok(root.state() == "withdrawn" and w.v.ruhend and not w._zu, "Fenster zu, aber Windows hält die gesperrte Platte noch: Tropfen läuft unsichtbar weiter")
auftrag("verwalten")
ok(root.state() == "normal" and w._ende is None, "noch einmal gestartet: das Fenster ist wieder da")
w._schliessen(); S["halten"] = 0
try:
    while not w._zu: root.update(); time.sleep(0.02)
except tk.TclError: pass
ok(w._zu and not w.v.ruhend, "Platte frei: Tropfen beendet sich")
print(f"{fails} FEHLER" if fails else "ALLE OK"); sys.exit(1 if fails else 0)
