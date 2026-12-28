"""3.9.7: Laufwerk-Verwaltung (dienst.py) mit einer Windows-Attrappe: ganzer Ablauf „ohne Datenverlust umwandeln“
   (NTFS verkleinern wie Resize-Partition, Partition wachsen, Typ setzen, einbinden, Hintergrund-Verschlüsselung,
   trennen, mit Wiederherstellungsschlüssel öffnen, Tropfen entfernen) auf einem echten NTFS-Abbild.
   Dazu Container anlegen/einbinden/trennen (iSCSI-Ziel echt, Windows-Teil als Attrappe), GUI-Fenster unter Xvfb."""
import base64, hashlib, os, shutil, subprocess, sys, tempfile, time, types
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
TMP = tempfile.mkdtemp(prefix="lw397d-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "cfg")
from tropfen.laufwerk import kopf as K, ntfs as N, traeger as T, windows as W, dienst as D
D.Verwaltung._linux_geht = staticmethod(lambda: False)      # hier geht es um Windows (Attrappe) und die Befehle; Linux: test_laufwerk_linux397.py
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
KDF = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}
MiB = 1 << 20
# (3.9.7) Format 2: der ganze Schlüsselbund (S1 + S2 + S3 + Zusatzschlüssel) statt eines Passworts
from tropfen.core.keys import parse_extra
def bund(m1, m2, m3, ex):
    return {"s1_master": m1, "s2_master": m2, "s3_master": m3, "extra_text": ex, "extra": parse_extra(ex)}
BUND = bund("Wq8#Lz2!pV", "Rk5$Ty9@mN", "Hf3%Jx7&cB", "Zusatz-Ub6?Ds4")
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
    WinFehler, LaufwerkBenutzt, ZielWeg, Angefangen = W.WinFehler, W.LaufwerkBenutzt, W.ZielWeg, W.Angefangen
    kennung, finden, ziele = staticmethod(W.kennung), staticmethod(W.finden), staticmethod(W.ziele)
    WIN = True
    CREATE_NO_WINDOW = 0
    _l = staticmethod(W._l)
    ntfs_sektoren = staticmethod(W.ntfs_sektoren)
    @staticmethod
    def geraet_von(h): return 0, 2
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
        part_file_roundtrip(lambda p: (subprocess.run(["ntfsresize", "-f", "-f", "-s", str(size), p], check=True, capture_output=True, input=b"y\n"),
                                       subprocess.run(["ntfsfix", "-d", p], check=True, capture_output=True)))       # Windows markiert danach nichts als fehlerhaft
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
        # wie windows.Gesperrt: STATE["benutzt"] > 0 = ein Programm hält das Laufwerk offen. Ohne erzwingen → LaufwerkBenutzt
        # (nichts verändert); mit erzwingen wie chkdsk /X: abmelden, dann gesperrt (erzwungen=True)
        versuche, gesperrt, h, erzwungen = 1, True, None, False
        def __init__(self, pfad, erzwingen=False, muss_sperren=False):
            if STATE.get("benutzt"):
                if not erzwingen:
                    STATE["benutzt"] -= 1; STATE["calls"].append("benutzt")
                    raise W.LaufwerkBenutzt("Das Laufwerk wird gerade benutzt (offene Dateien oder Fenster).", "E:")
                self.erzwungen = True; STATE["erzwungen"] = STATE.get("erzwungen", 0) + 1
            STATE["calls"].append("gesperrt")
        def dasd(self): return True
        def close(self): pass
    @staticmethod
    def schattenkopien(pfad): return STATE.get("schatten", 0)
    @staticmethod
    def fehlerhaft(pfad): return STATE.get("fehler", False)
    @staticmethod
    def belegung_eingehaengt(pfad, daten, stueck):
        if "fake" in pfad:                                   # vor dem Umwandeln: Eben wurde noch etwas gelöscht – Windows nennt ein Stück mehr
            with T.PosixTraeger(DISK, 512, base=POFF, size=STATE["size"], nur_lesen=True) as t: k = N.belegung(t, daten, stueck)[0]
            k[STATE.get("mehr", -1)] = 1
            if STATE.get("quer"): raise N.Unklar("Windows nennt die Belegung anders als erwartet")
            return k
        lw = STATE["lw"]                                     # das eingebundene Tropfen-Laufwerk, durch die Verschlüsselung hindurch
        class Sicht(T.Traeger):
            bs, size = 512, daten
            def _read(self, off, n): return lw.lesen(lw.lay["pad"] + off // 512, n // 512)
        return N.belegung(Sicht(), daten, stueck)[0]
    @staticmethod
    def tempo_messen(disk, ab, laenge): return 200e6, 0.012
    @staticmethod
    def arbeitsordner_sichern(): pass
    @staticmethod
    def dateisystem_von(pfad): return "NTFS", "fest"
    @staticmethod
    def wer_benutzt(laufwerk):
        STATE["calls"].append("wer:" + laufwerk)
        return [{"art": "offen", "name": "steam.exe", "pid": 1234, "pfad": laufwerk + "\\Spiele\\a.pak", "anzahl": 17},
                {"art": "explorer", "name": "Explorer", "pfad": laufwerk + "\\Fotos"},
                {"art": "programm", "name": "notepad", "pid": 4711, "pfad": laufwerk + "\\notiz.txt"}]
    @staticmethod
    def explorer_schliessen(laufwerk):
        STATE["calls"].append("explorer-zu:" + laufwerk); STATE["benutzt"] = max(0, STATE.get("benutzt", 0) - 1); return 1
    @staticmethod
    def trennen(port, iqn, ser="", zeit=12): STATE["calls"].append("trennen"); return {"weg": True, "offline": True, "bericht": "abgemeldet"}
    @staticmethod
    def platte_partition(disk): return {"Nr": 1, "Letter": "", "FS": "NTFS", "Pfad": "\\\\?\\Volume{virt}\\"}
    @staticmethod
    def buchstabe_setzen(disk, prt, wunsch=""): return wunsch or "T"
    @staticmethod
    def formatieren(*a): STATE["calls"].append("formatieren")
    @staticmethod
    def einbinden_windows(port, iqn, user, chap, ser, wunsch="", fs="", label="", timeout=60, ordner="", wecken=False, nur_lesen=False):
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
def KEN():                                                # die Partition E:, wie sie das Fenster beim Auswählen sieht
    d = Fake.inventar()["disks"][0]; return W.kennung(d, d["Teile"][0])
ok(inv["disks"][0]["Teile"][0]["FS"] == "NTFS", "Attrappe: NTFS-Partition E: mit Testdateien")

# ---------------------------------------------------------------- (3.9.7) „Laufwerk wird benutzt“ (ging nie)
def dateien_heil():
    with open(DISK, "rb") as f:
        f.seek(POFF); open(part, "wb").write(f.read(STATE["size"]))
    return all(hashlib.sha256(subprocess.run(["ntfscat", "-f", part, n], capture_output=True).stdout).hexdigest() == h
               for n, h in files.items())
vorher = DISK + ".vorher"; shutil.copyfile(DISK, vorher)
vb = D.Verwaltung(log=lambda m: None, kdf=KDF); vb.anbinden = True
STATE["benutzt"] = 1
try:
    vb.umwandeln(KEN(), "DATEN", BUND); ok(False, "belegtes Laufwerk umgewandelt")
except W.LaufwerkBenutzt as ex:
    ok(ex.pfad == "E:" and STATE["typ"] == K.GPT_BASIC and "buchstabe-weg" not in STATE["calls"] and dateien_heil(),
       "Laufwerk belegt: klare Meldung (LaufwerkBenutzt mit „E:“), Typ/Buchstabe/Daten unverändert")
ok(Fake.wer_benutzt("E:")[1]["art"] == "explorer", "Attrappe: zeigt, wer das Laufwerk offen hält")
STATE["benutzt"] = 99                                     # bleibt belegt – nur „Trotzdem übernehmen“ (wie chkdsk /X) hilft
eb, whb = vb.umwandeln(KEN(), "DATEN", BUND, erzwingen=True)
ok(eb.eingebunden and STATE.get("erzwungen") and eb.lw.format == 3 and K.wh2_lesen(whb) is not None,
   "nochmal (schon verkleinert) mit „Trotzdem übernehmen“: umgewandelt, Format 2 (S1 → S2 → S3), 512-Zeichen-Schlüssel")
vb.trennen(eb, erzwingen=True)
ok(not eb.eingebunden and not eb.lw.offen, "erzwungen umgewandeltes Laufwerk sicher getrennt (Umwandlung ruht)")
vb2 = D.Verwaltung(log=lambda m: None, kdf=KDF); vb2.anbinden = True
eb2 = next(x for x in vb2.suchen(Fake.inventar()) if x.quelle == "partition")
falsch = dict(BUND, s2_master=BUND["s2_master"] + "x")
ok(eb2.lw.format == 3 and not vb2.entsperren(eb2, falsch) and not vb2.entsperren(eb2, "Geheim-123")
   and vb2.entsperren(eb2, BUND), "wiedergefunden: nur mit dem ganzen Schlüsselbund offen (ein Teil falsch = zu)")
eb2.lw.sperren()
shutil.copyfile(vorher, DISK); os.remove(vorher)         # zurück auf den Anfang für den Hauptablauf (Format 2:
                                                         # seit Grok B10 entsteht kein Format-1-Laufwerk mehr neu)
STATE.update(typ=W.K.GPT_BASIC, size=PSIZE, calls=[], benutzt=0, attr=0, erzwungen=0)

e, wh = v.umwandeln(KEN(), "DATEN", BUND)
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
STATE["lw"] = e2.lw; v2.entfernen_starten(e2)
for _ in range(600):
    if e2.meldung == "entschluesselt": break
    time.sleep(0.1)
with open(DISK, "rb") as f:
    f.seek(POFF); boot = f.read(512)
ok(e2.meldung == "entschluesselt" and e2.lw.kopf["zustand"] == "entschluesseln" and boot[3:11] != b"NTFS    ",
   "Tropfen entfernen: im Betrieb entschlüsselt – der Anfang (Bootsektor) bleibt bis zum Trennen verschlüsselt")
c_ = D.cfg_laden(); c_.setdefault("auto", {}).update({e2.uuid: {"sid": "x", "v": 2, "blob": ""}, "0" * 32: {"sid": "y", "v": 2, "blob": ""}}); D.cfg_speichern(c_)
v2.entfernen_abschliessen(e2)
ok(list(D.cfg_laden()["auto"]) == ["0" * 32], "das gemerkte Geheimnis zum automatischen Entsperren ist mit weg, das eines anderen Laufwerks bleibt")
c_ = D.cfg_laden(); c_["auto"].clear(); D.cfg_speichern(c_)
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
ok(e_kl is not None and e_kl.fehler_art == "klartext", "entschlüsselte, aber versteckte Partition wird erkannt (Achtung: schon entschlüsselt)")
try:
    V_ = __import__("tropfen.laufwerk.volume", fromlist=["x"])
    tt = T.PosixTraeger(DISK, 512, base=POFF, size=STATE["size"])
    V_.kopf_einspielen(tt, alte_sicherung, BUND); ok(False, "Einspielen auf Klartext")
except K.KopfFehler as ex:
    ok("unverschlüsselt" in str(ex), "alte Kopf-Sicherung auf schon entschlüsselte Partition: abgelehnt (Daten bleiben heil)")
l_kl = v3.sichtbar_machen(e_kl)
ok(STATE["typ"] == K.GPT_BASIC and STATE["attr"] == 0 and e_kl not in v3.eintraege,
   "„Wieder als normales Laufwerk zeigen“: Typ normal, Attribute weg – Daten unverändert")

# ---------------------------------------------------------------- nur der belegte Platz („Gründlich“ aus), hin und zurück; Schattenkopien
STATE.update(calls=[], letter="E", attr=0)
def roh():
    with open(DISK, "rb") as f: f.seek(POFF); return f.read(STATE["size"])
def warten(e, gut):
    for _ in range(900):
        if gut() or e.fehler: break
        time.sleep(0.05)
    return gut() and not e.fehler
with T.PosixTraeger(DISK, 512, base=POFF, size=PSIZE, nur_lesen=True) as t: LEER, MEHR = [i for i, b in enumerate(N.belegung(t, PSIZE - K.META, K.CHUNK)[0]) if not b][:2]
with open(DISK, "r+b") as f:                                 # alte Reste gelöschter Dateien im freien Platz
    for i in (LEER, MEHR): f.seek(POFF + i * K.CHUNK); f.write((b"alter Rest einer Datei. " * (K.CHUNK // 24 + 1))[:K.CHUNK])
STATE["fehler"] = True
try: v.umwandeln(KEN(), "DATEN", BUND); ok(False, "fehlerhaftes Dateisystem umgewandelt")
except W.WinFehler as ex: ok("chkdsk" in str(ex) and not STATE["calls"] and dateien_heil(), "Dateisystem hat Fehler: erst reparieren – nichts verändert")
STATE["fehler"] = False
STATE["mehr"] = MEHR; meld = []; v5 = D.Verwaltung(log=meld.append, kdf=KDF); v5.anbinden = True; davor = roh(); inv5 = Fake.inventar()
x = v5.dauer_schaetzen(inv5["disks"][0], inv5["disks"][0]["Teile"][0])
ok(x["belegt"] == 50 * MiB and x["groesse"] == PSIZE and 0.5 < x["schnell"] < x["gruendlich"] < 20, f"Dauer geschätzt: {x['schnell']:.1f} s, gründlich {x['gruendlich']:.1f} s")
e5, wh5 = v5.umwandeln(KEN(), "DATEN", BUND, gruendlich=False)
ok(any(m.startswith("Belegt: ") for m in meld) and warten(e5, lambda: e5.lw.kopf["zustand"] == "fertig"), "nur belegt: umgewandelt" + "".join(" – " + m for m in meld if m.startswith("Belegt")))
j = roh(); stueck = lambda b, i: b[i * K.CHUNK:(i + 1) * K.CHUNK]
ok(stueck(j, LEER) == stueck(davor, LEER) and stueck(j, MEHR) != stueck(davor, MEHR) and stueck(j, 0) != stueck(davor, 0) and e5.tempo >= 0, "das leere Stück wurde übersprungen, das nur laut Windows belegte nicht")
STATE["lw"] = e5.lw; v5.entfernen_starten(e5)
ok(e5.lw.kopf["v"] == 4 and e5.lw.karte is not None and warten(e5, lambda: e5.meldung == "entschluesselt"), "Tropfen entfernen: Belegung vom eingebundenen Laufwerk, im Betrieb entschlüsselt"); v5.entfernen_abschliessen(e5)
j = roh(); ok(stueck(j, LEER) == stueck(davor, LEER) and dateien_heil() and STATE["typ"] == K.GPT_BASIC, "… wieder normales NTFS mit allen Dateien")
for gr, schatten, quer in ((True, 0, 0), (False, 2, 0), (False, 0, 1)):
    STATE.update(calls=[], attr=0, schatten=schatten, quer=quer); meld.clear(); davor = roh(); e5, _ = v5.umwandeln(KEN(), "DATEN", BUND, gruendlich=gr, fortschritt=meld.append)
    gut = warten(e5, lambda: e5.lw.kopf["zustand"] == "fertig"); j = roh()
    ok(gut and stueck(j, LEER) != stueck(davor, LEER) and b"alter Rest" not in j, "gründlich: auch der alte Rest im freien Platz ist weg" if gr else "Schattenkopien da: alles wird umgewandelt, auch ohne „Gründlich“" if schatten else "Windows nennt keine Belegung: alles wird umgewandelt")
    if schatten: ok(any("Schattenkopien" in m for m in meld) and stueck(j, LEER) == e5.lw.xts.encrypt(stueck(davor, LEER), LEER * K.CHUNK // 512), "… mit Hinweis, und der freie Platz behält seinen Inhalt (verschlüsselt)")
    STATE["lw"] = e5.lw; v5.entfernen_starten(e5); warten(e5, lambda: e5.meldung == "entschluesselt"); v5.entfernen_abschliessen(e5); ok(dateien_heil(), "… und zurück, alle Dateien da")
STATE.update(schatten=0, mehr=-1, quer=0)

# mitten im Verschlüsseln umgekehrt („Tropfen entfernen“), dabei fällt die Festplatte eine Weile aus und hat eine unlesbare Stelle
STATE.update(calls=[], attr=0); meld.clear(); e5, _ = v5.umwandeln(KEN(), "DATEN", BUND, gruendlich=True); e5.pause.set(); STATE["lw"] = lw5 = e5.lw
def ruhig(): return warten(e5, lambda: lw5._busy is None and lw5.wandelt)
echt = lw5.t.write
def aus(*a): raise OSError(5, "Gerät antwortet nicht")
ok(ruhig() and lw5.erster_schritt <= lw5.grenze < lw5.lay["daten"], f"angehalten bei {lw5.fortschritt() * 100:.0f} %"); lw5.t.write = aus; e5.pause.clear()
for _ in range(200):
    if e5.fehler and not e5.thread.is_alive(): break
    time.sleep(0.05)
ok("nichts verloren" in e5.fehler and lw5.wandelt and any("Gerät antwortet nicht" in m for m in meld), "Festplatte antwortet nicht: angehalten, verständlich gesagt")
lw5.t.write = echt; lesen, stelle = lw5.t.read, (lw5.grenze + 64) * 512                   # Kabel wieder dran – aber eine Stelle bleibt unlesbar
def loch(off, n):
    if off < stelle + 4096 and off + n > stelle: raise OSError(23, "Datenfehler (CRC-Prüfung)")
    return lesen(off, n)
lw5.t.read = loch; ziel = lw5.grenze + lw5.stueck; v5.wandler_start(e5)
while not e5.fehler and lw5.grenze < ziel: time.sleep(0.01)
for _ in range(500):                                             # gemeldet wird gleich nach dem Schritt
    if e5.fehler or any("4 KiB" in m for m in meld): break
    time.sleep(0.01)
e5.pause.set(); ok(not e5.fehler and lw5.stat["unlesbar"] == 4096 and "nicht lesen lassen" in e5.warnung and any("4 KiB" in m for m in meld), "„Umwandlung fortsetzen“: geht weiter, die unlesbare Stelle wird gemeldet und ausgelassen")
s5 = dict(lw5.stat); lw5.stat["unbekannt"] += 8192; v5._stellen_melden(e5, s5["unlesbar"], s5["unbekannt"]); lw5.stat["unbekannt"] = s5["unbekannt"]
ok("schon als gespeichert gemeldet" in e5.warnung and any("bleibt gesperrt: 8 KiB" in m for m in meld), "Journal beim Stromausfall verloren: wird gemeldet"); e5.warnung = ""
lw5.t.read = lesen; ruhig(); g = lw5.grenze; v5.entfernen_starten(e5)
ok(g < lw5.lay["daten"] and lw5.kopf["zustand"] == "entschluesseln" and lw5.karte is not None and warten(e5, lambda: e5.meldung == "entschluesselt"), "mitten im Verschlüsseln „Tropfen entfernen“: geht von dort aus zurück"); v5.entfernen_abschliessen(e5)
ok(dateien_heil() and STATE["typ"] == K.GPT_BASIC, "… wieder ein normales Laufwerk mit allen Dateien")

# ---------------------------------------------------------------- Container über die Verwaltung
STATE["calls"].clear()
cp = os.path.join(TMP, "c.tlw")
K.ALTFORMAT_ANLEGEN = True                    # Altbestand: ein Format-1-Container (Passwort) – prüft das Öffnen alter Laufwerke
e3, wh3 = v.neu_container(cp, 90 * MiB, "Box", "Box-Passwort1", gruendlich=True)
K.ALTFORMAT_ANLEGEN = False
ok(e3.eingebunden and "formatieren" in STATE["calls"] and os.path.getsize(cp) == 90 * MiB, "Container angelegt, eingebunden, formatiert")
for _ in range(600):
    if e3.lw.kopf["zustand"] == "fertig": break
    time.sleep(0.1)
ok(e3.lw.kopf["zustand"] == "fertig", "gründlich: Container ganz verschlüsselt gefüllt")
with open(cp, "rb") as f:
    blob = f.read(32 * MiB)
ok(blob.count(0) < len(blob) // 100, "Container-Datei sieht nach Zufall aus (keine Null-Bereiche)")
v.trennen(e3, schluessel_behalten=True); e3.lw.kopf["buchstabe"] = "Q"; e3.lw.kopf_setzen = aus; v.einbinden(e3)
ok(e3.eingebunden and e3.buchstabe, "der Kopf lässt sich gerade nicht schreiben (neuer Buchstabe): Das Laufwerk geht trotzdem auf"); del e3.lw.kopf_setzen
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
   "fehlende Container-Datei: bleibt in der Liste (Achtung: nicht gefunden) statt still zu verschwinden")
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
    for _n in ("showerror", "showwarning", "showinfo"):     # eine unerwartete Meldung darf den Test nicht anhalten – sie steht im Protokoll
        setattr(G.messagebox, _n, lambda *a, _n=_n, **k: print("   Meldung:", _n, *a[:2], flush=True))
    w = G.Fenster(root)
    w.schutz.erinnern = lambda *_a: None                    # Kopf-Sicherung anbieten: eigene Prüfung in test_schutz397 (hier stünde sonst eine Dateiauswahl offen)
    for _ in range(80):
        root.update(); time.sleep(0.05)
        if not w.busy and w.tree.get_children(): break
    ok(len(w.tree.get_children()) >= 1 and "Box" in str(w.tree.item(w.tree.get_children()[0], "values")), "Fenster listet den Container")
    w.tree.selection_set(w.tree.get_children()[0]); root.update()
    ok("disabled" not in w.btn["ein"].state() and "disabled" in w.btn["aus"].state(), "Knöpfe passen zum Zustand (gesperrt)")
    d = G.NeuDialog(w); root.update()
    ok(d.art.get() == "container", "Neu-Dialog: ohne Windows nur Container")
    w.v.kdf = KDF
    def alle(x):                                            # alle Bausteine eines Fensters (auch in Rahmen)
        for c in x.winfo_children():
            yield c
            yield from alle(c)
    def knopf(t, text):
        return next(c for c in alle(t) if c.winfo_class() == "TButton" and c.cget("text") == text)
    GUI_BUND = bund("Gm4!Vk8#Qs", "Np2@Xe6$Lw", "Tj9%Bd3&Rh", "hex:" + "3c" * 64)
    gp = os.path.join(TMP, "gui.tlw")
    d.c_pfad.set(gp); d.c_groesse.set("0,1"); d.name.set("GuiBox")
    ok(not hasattr(d, "pw1") and d.bundwahl.wahl.get() == G._t(G.BundWahl.VON_HAND) and d.wh.art.get() == "datei" and not d.gruendlich.get(),
       "Neu-Dialog: Schlüsselbund statt Passwort, Wiederherstellungsschlüssel als Datei und der schnelle Weg vorgewählt")
    d.wh.art.set("zeigen")
    # zu schwach / öffentlicher Standard-Schlüsselbund: wird abgelehnt, nichts angelegt
    from tropfen.app.jobs import DEFAULT_EXTRA3, DEFAULT_MASTER1, DEFAULT_MASTER2, DEFAULT_MASTER3
    fehler_txt = []
    alt_err = G.messagebox.showerror
    G.messagebox.showerror = lambda *a, **k: fehler_txt.append(a[1] if len(a) > 1 else "")
    for wert, (m1, m2, m3, ex) in (("Standard", (DEFAULT_MASTER1, DEFAULT_MASTER2, DEFAULT_MASTER3, DEFAULT_EXTRA3)),
                                   ("leer", ("abc", "", "x", ""))):
        for var, x in zip(d.bundwahl.vars, (m1, m2, m3, ex)): var.set(x)
        fehler_txt.clear(); d._los(); root.update()
        ok(fehler_txt and not os.path.exists(gp) and d.winfo_exists(), f"Neu-Dialog: Schlüsselbund „{wert}“ abgelehnt")
    G.messagebox.showerror = alt_err
    for var, x in zip(d.bundwahl.vars, (GUI_BUND["s1_master"], GUI_BUND["s2_master"], GUI_BUND["s3_master"], GUI_BUND["extra_text"])):
        var.set(x)
    root.update()
    ok(d.bundwahl.bits() >= G.MIN_BITS_LAUFWERK and "Bit" in d.bundwahl._info.get() and "zu schwach" not in d.bundwahl._info.get(),
       "Neu-Dialog: Stärke des ganzen Schlüsselbunds wird gezeigt (stark genug)")
    seen = {}
    def close_wh():
        for t in root.winfo_children():
            if isinstance(t, tk.Toplevel) and t.winfo_exists() and "Wiederherstellungs" in t.title():
                txt = [c for c in alle(t) if c.winfo_class() == "Text"]
                seen["wh"] = txt[0].get("1.0", "end").strip() if txt else "?"
                t.destroy(); return
        root.after(150, close_wh)
    root.after(150, close_wh)
    d._los()
    for _ in range(600):
        root.update(); time.sleep(0.03)
        if seen.get("wh") and not w.busy: break
    from tropfen.laufwerk import kopf as KK
    wh_gui = KK.wh2_lesen(seen.get("wh", ""))
    ok(os.path.getsize(gp) == int(0.1 * (1 << 30)) // MiB * MiB and wh_gui is not None and len(wh_gui) == 512,
       "Neu-Dialog: Container angelegt, Wiederherstellungsschlüssel mit 512 Zeichen wird gezeigt")
    datei_txt = f"Tropfen-Laufwerk: GuiBox\nWiederherstellungsschlüssel (512 Zeichen):\n{seen.get('wh', '')}\n\nZum Entsperren: …\n"      # so sahen sie bisher aus
    ok(G.wh_aus_text(datei_txt) == wh_gui and G.wh_aus_text("nichts") == "",
       "gespeicherte Datei des Wiederherstellungsschlüssels wird beim Entsperren wieder gelesen")
    for _ in range(100):
        root.update(); time.sleep(0.03)
        if not w.busy and any("GuiBox" in str(w.tree.item(i, "values")) for i in w.tree.get_children()): break
    rows = [w.tree.item(i, "values") for i in w.tree.get_children()]
    ok(any("GuiBox" in str(r) for r in rows), "neuer Container steht in der Liste")
    e5 = next(x for x in w.v.eintraege if x.name == "GuiBox")
    sd = G.SchluesselDialog(w, e5); root.update()
    arten = sorted(x["art"] for x in e5.lw.kopf["slots"])
    texte = {c.cget("text") for c in alle(sd) if c.winfo_class() == "TButton"}
    ok(len(sd.tree.get_children()) == 2 and arten == ["bund", "wiederherstellung2"] and e5.lw.format == 3
       and "Schlüsselbund hinzufügen…" in texte and "Passwort hinzufügen…" not in texte,
       "Schlüssel-Fenster: Schlüsselbund + Wiederherstellungsschlüssel (512), kein Passwort-Knopf")
    alt_jn = G.messagebox.askyesno
    G.messagebox.askyesno = lambda *a, **k: True
    sd.wh_weg()
    for _ in range(200):
        root.update(); time.sleep(0.02)
        if not w.busy: break
    ok([x["art"] for x in e5.lw.kopf["slots"]] == ["bund"] and len(sd.tree.get_children()) == 1,
       "„Wiederherstellungsschlüssel abschaffen“: nur noch der Schlüsselbund")
    neu_wh = []
    alt_zeigen = G.wh_zeigen
    G.wh_zeigen = lambda parent, name, wh, b="", datei="": neu_wh.extend((wh, datei))
    ziel_wh = os.path.join(TMP, "neuer-schluessel.txt")
    def erzeugen():                                          # Dialog: Ort eintragen und „Erzeugen“
        dlg = next((t for t in sd.winfo_children() if isinstance(t, tk.Toplevel) and t.winfo_exists()), None)
        wahl = dlg and next((c for c in alle(dlg) if isinstance(c, G.WhWahl)), None)
        if wahl is None: root.after(50, erzeugen); return
        G.roh(wahl.pfad, ziel_wh); knopf(dlg, "Erzeugen").invoke()
    root.after(50, erzeugen)
    sd.wh_neu()
    for _ in range(200):
        root.update(); time.sleep(0.02)
        if not w.busy and neu_wh: break
    G.wh_zeigen, G.messagebox.askyesno = alt_zeigen, alt_jn
    ok(neu_wh and KK.wh2_lesen(neu_wh[0]) and sorted(x["art"] for x in e5.lw.kopf["slots"]) == ["bund", "wiederherstellung2"]
       and neu_wh[1] == ziel_wh and G.wh_aus_text(open(ziel_wh, encoding="utf-8").read()) == KK.wh2_lesen(neu_wh[0]),
       "neuer Wiederherstellungsschlüssel (512 Zeichen) wieder da und am gewählten Ort gespeichert")
    wh_gui = neu_wh[0] if neu_wh else wh_gui
    sd.destroy()
    # Tropfen entfernen, aber an einer Stelle ging bei einem Stromausfall etwas verloren: vorher fragen
    e5.lw.kopf["stellen"] = [[800, 16, 3]]; gefragt, weg = [], []
    G.messagebox.askyesno, alt_ab, w.v.entfernen_abschliessen = lambda titel, text, **k: gefragt.append(text) or len(gefragt) > 1, w.v.entfernen_abschliessen, lambda e: weg.append(e) or "G"
    w._abschliessen(e5); nein = not weg and not w.busy; w._abschliessen(e5)
    ruhe = 0
    while ruhe < 25: root.update(); time.sleep(0.02); ruhe = 0 if w.busy or not weg else ruhe + 1      # danach liest das Fenster die Liste neu ein
    del e5.lw.kopf["stellen"]; G.messagebox.askyesno, w.v.entfernen_abschliessen = alt_jn, alt_ab
    ok(nein and weg == [e5] and "Bei 8 KiB weiß niemand mehr" in gefragt[0], "verlorene Stellen: „Tropfen entfernen“ fragt vor dem letzten Schritt noch einmal")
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
    ok(nd and nd[-1].ziel is None and "disabled" in nd[-1].knopf.state() and "Q:" in nd[-1].hinweis.cget("text") and "nicht gefunden" in nd[-1].hinweis.cget("text"),
       "Rechtsklick auf ein Laufwerk, das es nicht gibt (Netz-/CD-Laufwerk): verständlicher Hinweis, nichts anderes gewählt")
    # Windows-Laufwerk / BitLocker / FAT: sagen warum, und auf Knopfdruck einen Container auf dem Laufwerk vorbereiten
    for teil, wort in (({"Letter": "C", "System": True, "FS": "NTFS"}, "Windows-Laufwerk"),
                       ({"Letter": "E", "FS": "NTFS", "BitLocker": {"an": True}}, "BitLocker"),
                       ({"Letter": "F", "FS": "FAT32"}, "FAT32")):
        w.inv = {"disks": [{"Number": 9, "Name": "Test", "Bus": "USB", "Size": 1 << 34, "Teile": [dict(teil, Nr=1, Size=1 << 33)]}]}
        lw = teil["Letter"]
        w.neu(vorwahl=lw); root.update(); d2 = w.dialog
        gut = d2 is nd[-1] and d2.ziel is None and "disabled" in d2.knopf.state() and wort in d2.hinweis.cget("text") and d2.art.get() == "umwandeln"
        d2.k_zeile.winfo_children()[0].invoke(); root.update()
        ok(gut and d2.art.get() == "container" and d2.c_pfad.get() == lw + ":\\" + G.standard_datei() and "disabled" not in d2.knopf.state(),
           f"Rechtsklick auf {wort}: derselbe Dialog sagt warum, ein Knopf bereitet den Container auf {lw}: vor")
    w.inv = None
    for t in nd: t.destroy()
    w.einbinden, G.messagebox.showinfo = alt_ein, alt_info
    # (3.9.7) Ordner wie BitLocker: Rechtsklick auf einen Ordner → Neu-Dialog mit „Ordner“, Prüfung, Größe, Start
    gordner = os.path.join(TMP, "Mein Ordner")
    os.makedirs(os.path.join(gordner, "unter"))
    for i in range(3):
        open(os.path.join(gordner, "unter" if i else "", f"d{i}.txt"), "wb").write(os.urandom(5000))
    G.auftrag_geben("ordner", gordner); w._auftrag_pruefen(); root.update()
    od = [t for t in root.winfo_children() if isinstance(t, G.NeuDialog)]
    od = od[-1] if od else None
    ok(od is not None and od.art.get() == "ordner" and od.o_info and od.o_info["dateien"] == 3
       and od.name.get() == "Mein Ordner" and float(od.o_groesse.get().replace(",", ".")) > 0,
       "Rechtsklick auf einen Ordner: Neu-Dialog „Ordner verschlüsseln“, geprüft, 3 Dateien, Name und Platz vorgeschlagen")
    if od is not None:
        gestartet = []
        G.roh(od.wh.pfad, os.path.join(gordner, "schluessel.txt")); alt_err, fehler_txt = G.messagebox.showerror, []
        ok("in dem Ordner" in od.wh._info.get(), "Wiederherstellungsschlüssel in den Ordner selbst: geht nicht, und es steht dabei warum")
        G.roh(od.wh.pfad, os.path.join(TMP, "ordner-schluessel.txt"))
        alt_oa, alt_jn = w._ordner_anlegen, G.messagebox.askyesno
        w._ordner_anlegen = lambda *a, **k: gestartet.append(a)
        G.messagebox.askyesno = lambda *a, **k: True
        for var, x in zip(od.bundwahl.vars, (GUI_BUND["s1_master"], GUI_BUND["s2_master"], GUI_BUND["s3_master"],
                                             GUI_BUND["extra_text"])):
            var.set(x)
        od._los(); root.update()
        w._ordner_anlegen, G.messagebox.askyesno = alt_oa, alt_jn
        ok(gestartet and gestartet[0][0] == gordner and gestartet[0][2]["s3_master"] == GUI_BUND["s3_master"]
           and gestartet[0][3] > 0 and gestartet[0][4].pfad == os.path.join(TMP, "ordner-schluessel.txt"),
           "Ordner-Dialog startet das Verschlüsseln mit Ordner, Schlüsselbund, Größe und Wiederherstellungsschlüssel")
    meld = []
    alt_info = G.messagebox.showinfo
    G.messagebox.showinfo = lambda *a, **k: meld.append(a[1] if len(a) > 1 else "")
    G.auftrag_geben("ordner-auf", gordner); w._auftrag_pruefen(); root.update()
    G.messagebox.showinfo = alt_info
    ok(meld and "kein Tropfen-Ordner" in meld[0], "„Tropfen-Ordner entsperren“ auf einem normalen Ordner: verständlicher Hinweis")
    G.einzig_freigeben()
    ok(subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); from tropfen.gui import laufwerke as G; "
                       "print(G.einzig())" % os.path.join(HERE, "..")], capture_output=True, text=True).stdout.strip() == "True",
       "nach dem Freigeben darf wieder ein Fenster starten")
    # Kleinigkeiten der Oberfläche
    ok(G.schichten(True, False) == "Tropfen über BitLocker" and G.schichten(False, True) == "BitLocker über Tropfen"
       and G.schichten(False, False) == "nur Tropfen" and G.dauer(90) == "2 min" and G.dauer(3 * 3600 + 25 * 60) == "3 h 25 min"
       and G.buchstabe_von("C:\\Users\\x.tlw") == "C" and G.buchstabe_von("/home/x.tlw") == "",
       "Schichten in Worten, Restzeit lesbar, Laufwerksbuchstabe aus dem Pfad")
    # falscher Schlüsselbund: Tropfen fragt gleich nochmal (mit roter Zeile), der richtige bindet ein
    w._liste(); root.update()
    iid = next(i for i in w.tree.get_children() if "GuiBox" in str(w.tree.item(i, "values")))
    w.tree.selection_set(iid); root.update()
    richtig = (GUI_BUND["s1_master"], GUI_BUND["s2_master"], GUI_BUND["s3_master"], GUI_BUND["extra_text"])
    antworten = [richtig[:3] + ("hex:" + "3d" * 64,), richtig]           # 1. Zusatzschlüssel falsch, 2. richtig
    gesehen = []
    def tippen():
        for t in root.winfo_children():
            if isinstance(t, G.EntsperrDialog) and t.winfo_exists():
                texte = [c.cget("text") for c in alle(t) if c.winfo_class() == "TLabel"]
                gesehen.append(any("nicht richtig" in x for x in texte))
                t.bw.wahl.set(G._t(G.BundWahl.VON_HAND)); t.bw._gewaehlt()
                for var, x in zip(t.bw.vars, antworten.pop(0)): var.set(x)
                t._ok()
                break
        if antworten:
            root.after(100, tippen)
    root.after(100, tippen)
    w.einbinden()
    for _ in range(600):
        root.update(); time.sleep(0.02)
        if e5.eingebunden and not w.busy: break
    ok(gesehen == [False, True] and e5.eingebunden,
       "falscher Schlüsselbund (nur der Zusatzschlüssel falsch): gleich nochmal gefragt (rote Zeile), mit dem richtigen eingebunden")
    w.v.trennen(e5); root.update()
    # mit dem Wiederherstellungsschlüssel (512 Zeichen, eingefügt) statt des Schlüsselbunds
    def einfuegen():
        for t in root.winfo_children():
            if isinstance(t, G.EntsperrDialog) and t.winfo_exists():
                t.wh.insert("1.0", wh_gui); t._ok(); return
        root.after(100, einfuegen)
    root.after(100, einfuegen)
    w.einbinden()
    for _ in range(600):
        root.update(); time.sleep(0.02)
        if e5.eingebunden and not w.busy: break
    ok(e5.eingebunden, "mit dem Wiederherstellungsschlüssel (512 Zeichen) entsperrt und eingebunden")
    # alter Container (Format 1, Passwort): das Entsperr-Fenster fragt dort nach dem Passwort
    e_alt = next(x for x in w.v.eintraege if x.name == "Box")
    ed = G.EntsperrDialog(root, "Test", "x", w._fmt(e_alt)); root.update()
    ok(w._fmt(e_alt) == 1 and hasattr(ed, "pw") and not hasattr(ed, "bw") and w._fmt(e5) == 2,
       "alte Laufwerke (Format 1): Passwort-Feld – neue (Format 2): Schlüsselbund")
    ed.destroy()
    # „Laufwerk wird benutzt“ beim Umwandeln: zeigen, wer es offen hält – Explorer schließen, nochmal, übernehmen
    G.WIN = True
    STATE["calls"].clear()
    aufrufe_u, fertig_u, klicks = [], [], ["Explorer-Fenster schließen und nochmal", "Trotzdem übernehmen"]
    def umw(ken, name, schutz, fortschritt=None, mit_wh=True, erzwingen=False, gruendlich=False, sichern=None, zusatz=False):
        aufrufe_u.append((ken, erzwingen, gruendlich))
        if not erzwingen:
            raise W.LaufwerkBenutzt("Das Laufwerk wird gerade benutzt (offene Dateien oder Fenster).", "")
        sichern("WH"); return e5, "WH"
    alt_umw, alt_nach = w.v.umwandeln, w._nach_anlegen
    w.v.umwandeln = umw
    w._nach_anlegen = lambda e, ab, opts: fertig_u.append((e.name, ab.text, opts))
    gezeigt = []
    def klicken():
        for t in root.winfo_children():
            if isinstance(t, tk.Toplevel) and t.winfo_exists() and t.title() == G._t("Laufwerk wird benutzt"):
                gezeigt.append(" ".join(c.cget("text") for c in alle(t) if c.winfo_class() == "TLabel"))
                knopf(t, G._t(klicks.pop(0))).invoke(); break
        if klicks:
            root.after(100, klicken)
    root.after(100, klicken)
    w._umwandeln("KEN", "DATEN", GUI_BUND, G.A.Ablage(), "E:", {"auto": False, "bl": False}, gruendlich=False)
    for _ in range(600):
        root.update(); time.sleep(0.02)
        if fertig_u and not w.busy: break
    ok(aufrufe_u == [("KEN", False, False), ("KEN", False, False), ("KEN", True, False)] and fertig_u == [("GuiBox", "WH", {"auto": False, "bl": False})]
       and "explorer-zu:E:" in STATE["calls"] and gezeigt and "notepad" in gezeigt[0] and "PID 4711" in gezeigt[0]
       and "steam.exe (PID 1234): 17 offene Dateien oder Ordner, z. B. E:\\Spiele\\a.pak" in gezeigt[0]
       and "chkdsk /X" in gezeigt[0],
       "„wird benutzt“: zeigt Explorer-Fenster und Programme (mit PID), schließt Explorer-Fenster, dann „Trotzdem übernehmen“")
    w.v.umwandeln, w._nach_anlegen = alt_umw, alt_nach
    G.WIN = False
    ok("disabled" in w.btn["ein"].state() and "disabled" not in w.btn["aus"].state(), "Knöpfe passen zum Zustand (offen)")
    # „Mehr ▾“ und Rechtsklick: nur, was gerade geht
    w._knoepfe()
    zust = {m[0]: w.mehr.entrycget(i, "state") for i, m in enumerate(w.MEHR) if m is not None}
    ok(zust["umbenennen"] == "normal" and zust["sichern"] == "normal" and zust["einspielen"] == "disabled"
       and zust["vergessen"] == "disabled", "„Mehr ▾“: eingebundener Container – Umbenennen/Kopf sichern ja, Einspielen/Vergessen nein")
    # Schlüssel-Fenster: „Dieser PC“ entfernen löscht auch das in Windows gemerkte Geheimnis
    G.WIN = True
    def _dpapi(b, schuetzen, entropie=b"Tropfen-Laufwerk"):          # wie Windows: ohne dieselbe Entropie kein Öffnen
        if schuetzen: return entropie + b"\0" + b
        if not b.startswith(entropie + b"\0"): raise OSError("DPAPI-Fehler 13")
        return b[len(entropie) + 1:]
    Fake.dpapi = staticmethod(_dpapi)
    w.v.auto_an(e5)
    from tropfen.laufwerk import dienst as DI
    cfg_ = DI.cfg_laden(); a_ = cfg_["auto"][e5.uuid]; g_ = w.v.auto_geheimnis(e5)
    roh_ = base64.b64decode(a_["blob"])
    ok(g_ and len(g_) == 32 and roh_.startswith(b"Tropfen-Laufwerk|" + e5.uuid.encode()), "automatisch entsperren: der Windows-Schutz ist an dieses eine Laufwerk gebunden")
    cfg_["auto"]["f" * 32] = a_; cfg_["auto"]["e" * 32] = {"sid": "x", "blob": base64.b64encode(b"Tropfen-Laufwerk\0" + b"g" * 32).decode()}; DI.cfg_speichern(cfg_)
    andere = types.SimpleNamespace(uuid="f" * 32); frueher = types.SimpleNamespace(uuid="e" * 32)
    ok(w.v.auto_geheimnis(andere) is None and w.v.auto_geheimnis(frueher) == b"g" * 32, "… für ein anderes Laufwerk nicht brauchbar; Einträge von vorher gehen weiter")
    cfg_ = DI.cfg_laden(); cfg_["auto"].pop("f" * 32); cfg_["auto"].pop("e" * 32); DI.cfg_speichern(cfg_)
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
    fragen, alt_jn = [], G.messagebox.askyesno               # Linux: erst fragen, dann (nur bei Ja) erzwingen
    G.messagebox.askyesno = lambda *a, **k: (fragen.append(a), False)[1]
    w._schliessen()
    for _ in range(300):
        root.update(); time.sleep(0.02)
        if not w.busy: break
    ok(fragen and "GuiBox" in str(fragen[0]) and not warnungen and not w._zu and e5.eingebunden,
       "Schließen unter Linux: benutztes Laufwerk – es wird gefragt, bei Nein bleibt alles, wie es ist")
    G.messagebox.askyesno = alt_jn; G.WIN = True
    w._schliessen()
    for _ in range(300):
        root.update(); time.sleep(0.02)
        if not w.busy: break
    ok(warnungen and "GuiBox" in str(warnungen[0]) and not w._zu and root.winfo_exists() and e5.eingebunden,
       "Schließen: Laufwerk, das Windows festhält, bleibt eingebunden – Fenster bleibt offen, Warnung")
    ok("neu starten" in G.festgehalten(W.WinFehler("Windows lässt die Tropfen-Platte nicht los. x")),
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
    ok("gestartet" in prot and "geschlossen" in prot and "Box-Passwort1" not in prot
       and not any(x in prot for x in richtig) and wh_gui not in prot,
       "Protokoll steht auch in einer Datei (Start, Schließen) – ohne Passwörter, Schlüsselbund oder Wiederherstellungsschlüssel")
    G.messagebox.askyesnocancel, G.messagebox.showwarning = alt_ja, alt_warn
shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
