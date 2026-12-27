"""3.9.7: Ordner sperren wie BitLocker – der Ordner bleibt an seinem Platz.

Ablauf mit einer Windows-Attrappe: „im Ordner bereitstellen“ = der Inhalt der Tropfen-Platte erscheint im Ordner,
„Bereitstellung aufheben“ = er verschwindet wieder dorthin (echtes iSCSI-Ziel, echter Container mit S1 → S2 → S3).
Geprüft: Prüfungen (Links, System-/Programmordner, schon gesperrt), kopieren + JEDE Datei vergleichen + nur unveränderte
Originale löschen, Fehler beim Vergleichen (nichts gelöscht, Container wieder weg), Rest-Fall (verändert/neu) und
„fertig sperren“, sperren (Ordner leer bis auf den Hinweis), entsperren nur mit dem ganzen Schlüsselbund, fremde Datei im
gesperrten Ordner, Absturz (verwaister Bereitstellungspunkt), Ordnerschutz entfernen, Linux-Befehle.
Die echten Windows-Teile (NTFS-Bereitstellungspunkt, robocopy, Schreibschutz, Schloss-Symbol) prüft der
Laufwerk-Selbsttest unter Windows."""
import hashlib, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
if sys.platform.startswith("win"):
    print("(unter Windows prüft das der Laufwerk-Selbsttest mit echten Laufwerken – übersprungen)\nALLE OK"); sys.exit(0)
TMP = tempfile.mkdtemp(prefix="ordner397-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "cfg")
from tropfen.laufwerk import kopf as K, windows as W, dienst as D, ordner as O
D.Verwaltung._linux_geht = staticmethod(lambda: False)      # hier geht es um Windows (Attrappe) und die Befehle; Linux: test_laufwerk_linux397.py
from tropfen.core.keys import parse_extra
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
KDF = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}
def bund(m1, m2, m3, ex):
    return {"s1_master": m1, "s2_master": m2, "s3_master": m3, "extra_text": ex, "extra": parse_extra(ex)}
BUND = bund("Ox4#Pk9!Lm", "Qz7$Wr2@Vn", "Yt5%Hb8&Jc", "Zusatz-Gf3?Kd6")

# ---------------------------------------------------------------- Windows-Attrappe
VOL, IM_ORDNER, VERWAIST, CALLS, INODE = {}, {}, set(), [], {}

def _umziehen(von, nach):
    for n in os.listdir(von):
        os.rename(os.path.join(von, n), os.path.join(nach, n))

class Fake:
    WinFehler, LaufwerkBenutzt = W.WinFehler, W.LaufwerkBenutzt
    WIN = True
    CREATE_NO_WINDOW = 0
    _l = staticmethod(W._l)
    @staticmethod
    def einbinden_windows(port, iqn, user, chap, ser, wunsch="", fs="", label="", timeout=60, ordner="", wecken=False, nur_lesen=False):
        d = VOL.setdefault(iqn, tempfile.mkdtemp(dir=TMP, prefix="platte-"))
        if fs:                                              # „formatieren“: leeres Dateisystem
            shutil.rmtree(d); os.makedirs(d)
        CALLS.append(("ein", "ordner" if ordner else "buchstabe"))
        if ordner:
            if os.listdir(ordner):
                raise W.WinFehler("Der Ordner ist nicht leer: " + ordner)
            _umziehen(d, ordner); IM_ORDNER[ordner] = iqn; INODE[iqn[-8:]] = os.stat(ordner).st_ino
            return {"Disk": 9, "Part": 1, "Letter": "", "FS": "NTFS", "Pfad": "\\\\?\\Volume{" + iqn[-8:] + "}\\"}
        return {"Disk": 9, "Part": 1, "Letter": "T", "FS": "NTFS", "Pfad": "\\\\?\\Volume{" + iqn[-8:] + "}\\"}
    @staticmethod
    def zugriffspfad_weg(disk, part, pfad):
        CALLS.append(("weg", pfad))
        iqn = IM_ORDNER.pop(pfad)
        _umziehen(pfad, VOL[iqn])
    @staticmethod
    def zugriffspfad_dazu(disk, part, pfad): CALLS.append(("dazu", pfad))
    @staticmethod
    def bereitstellung_weg(ordner):
        if ordner in VERWAIST:
            VERWAIST.discard(ordner); CALLS.append(("verwaist-weg", ordner)); return True
        for alt, iqn in list(IM_ORDNER.items()):               # umbenannt: Windows kennt nur den alten Namen
            if not os.path.exists(alt) and os.path.isdir(ordner) and INODE[iqn[-8:]] == os.stat(ordner).st_ino:
                _umziehen(ordner, VOL[iqn]); IM_ORDNER.pop(alt); CALLS.append(("umbenannt-weg", ordner)); return True
        return False
    @staticmethod
    def bereitstellung_suchen(eltern, volume):
        return next((p for p in (os.path.join(eltern, n) for n in os.listdir(eltern)) if os.stat(p).st_ino == INODE.get(volume[-10:-2])), "")
    @staticmethod
    def trennen(port, iqn, ser="", zeit=12):
        CALLS.append(("trennen", iqn))
        for o, i in list(IM_ORDNER.items()):                   # Platte weg, ohne Aufheben: Inhalt verschwindet
            if i == iqn:
                _umziehen(o, VOL[iqn]); IM_ORDNER.pop(o)
        return {"weg": True, "offline": True, "bericht": "abgemeldet"}
    class Gesperrt:
        versuche, gesperrt, h, erzwungen = 1, True, None, False
        def __init__(self, pfad, erzwingen=False, muss_sperren=False): pass
        def dasd(self): return True
        def close(self): pass
    @staticmethod
    def attribute(pfad, setzen=0, loeschen=0): pass
    @staticmethod
    def schreibschutz(ordner, an): CALLS.append(("schutz", an))
    @staticmethod
    def shell_aktualisieren(pfad): pass
    @staticmethod
    def dateisystem_von(pfad): return "exFAT" if "stick" in pfad else "NTFS", "fest"
    @staticmethod
    def ist_admin(): return True
sys.modules["tropfen.laufwerk.windows"] = Fake
import tropfen.laufwerk as pkg; pkg.windows = Fake

def hashes(wurzel):
    out = {}
    for d, _dirs, files in os.walk(wurzel):
        for n in files:
            p = os.path.join(d, n)
            out[os.path.relpath(p, wurzel)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out

def anlegen(wurzel, n=6):
    os.makedirs(os.path.join(wurzel, "Unterordner", "tief", "tiefer"), exist_ok=True)
    os.makedirs(os.path.join(wurzel, "leerer Ordner"), exist_ok=True)
    for i in range(n):
        sub = ("", "Unterordner", os.path.join("Unterordner", "tief", "tiefer"))[i % 3]
        with open(os.path.join(wurzel, sub, f"Datei {i} äöü 中文 हिन्दी.bin"), "wb") as f:
            f.write(os.urandom(1000 * (i + 1) + 77))
    with open(os.path.join(wurzel, "gross.bin"), "wb") as f:
        f.write(os.urandom(3 << 20))
    return hashes(wurzel)

v = D.Verwaltung(log=lambda m: None, kdf=KDF); v.anbinden = True
v.ordner_wurzel = lambda e: VOL[e.ziel.iqn]

# ---------------------------------------------------------------- Prüfungen
privat = os.path.join(TMP, "daten", "Privat")
soll = anlegen(privat)
for pfad, wort in ((os.path.join(TMP, "gibt-es-nicht"), "gibt es nicht"), ("/", "ganzes Laufwerk"),
                   (os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(O.__file__)))), "Tropfen selbst")):
    try:
        O.pruefen(pfad); ok(False, f"pruefen: {pfad} hätte abgelehnt werden müssen")
    except O.OrdnerFehler as ex:
        ok(wort in str(ex), f"pruefen lehnt ab: {wort}")
wolke = os.path.join(TMP, "OneDrive - Firma", "Fotos"); os.makedirs(wolke)
try:
    O.pruefen(wolke); ok(False, "Cloud-Ordner")
except O.OrdnerFehler as ex:
    ok("Cloud" in str(ex), "pruefen lehnt Ordner in OneDrive & Co. ab (die Cloud würde die Dateien beim Sperren löschen)")
mitlink = os.path.join(TMP, "mitlink"); os.makedirs(mitlink)
os.symlink(privat, os.path.join(mitlink, "verweis"))
try:
    O.pruefen(mitlink); ok(False, "Link im Ordner")
except O.OrdnerFehler as ex:
    ok("Verknüpfungen" in str(ex) and ex.liste == ["verweis"], "pruefen lehnt Ordner mit Links/Junctions ab (nennt sie)")
try:
    O.pruefen(os.path.join(privat, "Unterordner"), [privat]); ok(False, "verschachtelt")
except O.OrdnerFehler as ex:
    ok("schon einen Tropfen-Ordner" in str(ex), "pruefen: kein Tropfen-Ordner in einem Tropfen-Ordner")
info = O.pruefen(privat)
ok(info["dateien"] == len(soll) and info["container"] == privat + O.ENDUNG and O.vorschlag_groesse(info) >= O.MIN_GROESSE,
   "pruefen: Dateien gezählt, Container liegt neben dem Ordner, Größe vorgeschlagen")

# ---------------------------------------------------------------- Vergleich schlägt fehl: nichts gelöscht, Container weg
echt_kopieren = O.kopieren
def kopieren_und_aendern(q, z, say=print):
    echt_kopieren(q, z, say)
    with open(os.path.join(q, "gross.bin"), "r+b") as f:        # Original ändert sich nach dem Kopieren
        f.seek(100); f.write(b"anders")
O.kopieren = kopieren_und_aendern
try:
    v.ordner_verschluesseln(privat, "Privat", BUND); ok(False, "Vergleich hätte scheitern müssen")
except O.OrdnerFehler as ex:
    ok("NICHTS gelöscht" in str(ex) and any("gross.bin" in x for x in ex.liste), "Datei beim Vergleichen anders: Abbruch")
O.kopieren = echt_kopieren
neu_soll = hashes(privat)
ok(neu_soll.keys() == soll.keys() and not os.path.exists(privat + O.ENDUNG) and not v.eintraege
   and not any(e for e in D.cfg_laden().get("container", [])),
   "nach dem Abbruch: alle Originale da, der neue Container ist wieder weg (auch aus der Liste)")
soll = neu_soll

# ---------------------------------------------------------------- Umwandeln
def merken(name):
    echt = getattr(O, name)
    setattr(O, name, lambda *a, **k: (CALLS.append((name, os.path.exists(privat + O.ENDUNG))), echt(*a, **k))[1])
for name in ("kopieren", "vergleichen", "sichern"): merken(name)
del CALLS[:]
e, wh = v.ordner_verschluesseln(privat, "Privat", BUND)
folge = [c[0] for c in CALLS]
ok(folge[folge.index("kopieren") + 1:folge.index("vergleichen")] == ["trennen", "ein"],
   "vor dem Vergleichen einmal ab- und wieder angemeldet: verglichen wird mit dem verschlüsselten Container, nicht mit dem Zwischenspeicher")
ok(e.lw.format == 3 and K.wh2_lesen(wh) is not None and e.ordner == privat and e.vordner == privat and not e.buchstabe,
   "Ordner verschlüsselt (S1 → S2 → S3, Wiederherstellungsschlüssel 512 Zeichen) und gleich im Ordner entsperrt")
ok(hashes(privat) == soll and os.path.isdir(os.path.join(privat, "leerer Ordner")),
   "entsperrt: alle Dateien und Ordner am alten Platz, Inhalt gleich")
ok(e.lw.kopf.get("ordner_zustand") == "fertig" and os.path.exists(privat + O.ENDUNG) and e.quelle == "container",
   "Zustand „fertig“, Container liegt neben dem Ordner")
with open(os.path.join(privat, "neu-entsperrt.txt"), "w") as f:
    f.write("im entsperrten Ordner gespeichert")
soll = hashes(privat)

# ---------------------------------------------------------------- sperren / entsperren
v.trennen(e)
GESPERRT = sorted([O.HINWEIS, O.DESKTOP_INI])
inhalt = sorted(os.listdir(privat))
ok(inhalt == GESPERRT and all(O.eigene_datei(os.path.join(privat, n)) for n in inhalt) and not e.lw.offen,
   "gesperrt: im Ordner liegen nur noch der Hinweis und das Schloss-Symbol (desktop.ini), Schlüssel vergessen")
ini = open(os.path.join(privat, O.DESKTOP_INI), encoding="utf-16").read()
ok("IconResource=" in ini and "shell32.dll,47" in ini, "Schloss-Symbol: desktop.ini als UTF-16 mit IconResource")
ok(hashes(VOL[next(iter(VOL))]) == soll if len(VOL) == 1 else
   any(hashes(d) == soll for d in VOL.values()), "gesperrt: die Daten sind in der Tropfen-Platte")
ok(("schutz", True) in CALLS, "gesperrt: Schreibschutz auf dem Ordner")
falsch = dict(BUND, s1_master=BUND["s1_master"][:-1] + "X")
ok(not v.entsperren(e, falsch) and not v.entsperren(e, "irgendwas"), "falscher Schlüsselbund / Passwort: bleibt zu")
v.einbinden(e, BUND)
ok(hashes(privat) == soll and not set(GESPERRT) & set(os.listdir(privat)) and ("schutz", False) in CALLS,
   "entsperrt mit dem Schlüsselbund: Schreibschutz und Hinweis weg, alle Dateien wieder da")
v.trennen(e)
v.einbinden(e, wh)
ok(hashes(privat) == soll, "entsperrt mit dem Wiederherstellungsschlüssel (512 Zeichen)")

# fremde Datei im gesperrten Ordner: nicht anfassen, verständlich ablehnen
v.trennen(e)
with open(os.path.join(privat, "fremd.txt"), "w") as f:
    f.write("da gehöre ich nicht hin")
try:
    v.einbinden(e, BUND); ok(False, "fremde Datei")
except O.OrdnerFehler as ex:
    ok(ex.liste == ["fremd.txt"] and sorted(os.listdir(privat)) == sorted(["fremd.txt"] + GESPERRT) and not e.eingebunden,
       "fremde Datei im gesperrten Ordner: abgelehnt, Datei bleibt, Hinweis wieder da")
os.remove(os.path.join(privat, "fremd.txt"))
v.einbinden(e, BUND)
ok(hashes(privat) == soll, "nach dem Wegräumen: entsperrt")

# ---------------------------------------------------------------- Absturz: Tropfen weg, Bereitstellungspunkt verwaist
e.ziel.stop(); e.ziel = None
iqn_alt = IM_ORDNER.pop(privat); _umziehen(privat, VOL[iqn_alt]); VERWAIST.add(privat)
e.vdisk = e.vpart = None; e.vordner = ""; e.schliessen()
v2 = D.Verwaltung(log=lambda m: None, kdf=KDF); v2.anbinden = True
v2.ordner_wurzel = lambda x: VOL[x.ziel.iqn]
e2 = next((x for x in v2.suchen(None) if x.ordner == privat), None)
ok(e2 is not None and e2.lw is not None and not e2.eingebunden, "nach dem Absturz: Tropfen-Ordner wird wiedergefunden")
v2.ordner_aufraeumen()
ok(("verwaist-weg", privat) in CALLS and sorted(os.listdir(privat)) == GESPERRT,
   "beim Start: verwaister Bereitstellungspunkt entfernt, Hinweis gesetzt")
v2.einbinden(e2, BUND)
ok(hashes(privat) == soll, "nach dem Absturz: wieder entsperrt, alle Daten da")

# ---------------------------------------------------------------- Rest-Fall: Datei verändert/neu während des Löschens
arbeit = os.path.join(TMP, "daten", "Arbeit")
soll_a = anlegen(arbeit, 4)
echt_loeschen = O.originale_loeschen
def loeschen_mit_aenderung(w, dateien, say=None):
    p = os.path.join(w, "gross.bin")
    with open(p, "ab") as f:
        f.write(b"noch schnell gespeichert")
    with open(os.path.join(w, "neu waehrenddessen.txt"), "w") as f:
        f.write("neu")
    return echt_loeschen(w, dateien, say)
O.originale_loeschen = loeschen_mit_aenderung
try:
    v2.ordner_verschluesseln(arbeit, "Arbeit", BUND); ok(False, "Rest-Fall")
except O.OrdnerRest as ex:
    ok(sorted(os.listdir(arbeit)) == ["gross.bin", "neu waehrenddessen.txt"] and len(ex.liste) == 2,
       "Rest-Fall: nur die veränderte und die neue Datei bleiben liegen (nichts verloren), Rest gelöscht")
O.originale_loeschen = echt_loeschen
ea = next(x for x in v2.eintraege if x.ordner == arbeit)
ok(ea.lw.kopf.get("ordner_zustand") == "kopiert" and os.path.exists(arbeit + O.ENDUNG) and not ea.eingebunden,
   "Rest-Fall: Container bleibt (Zustand „kopiert“), nicht im Ordner eingebunden")
soll_a = dict(soll_a)
for n in ("gross.bin", "neu waehrenddessen.txt"):
    soll_a[n] = hashlib.sha256(open(os.path.join(arbeit, n), "rb").read()).hexdigest()
v2.ordner_fertig(ea)
ok(ea.vordner == arbeit and hashes(arbeit) == soll_a and ea.lw.kopf.get("ordner_zustand") == "fertig",
   "„Ordner fertig sperren“: neue Fassung übernommen, alles im Ordner, Zustand „fertig“")

# ---------------------------------------------------------------- Windows: ein Virenscanner hält eine Datei für einen Augenblick fest
from tropfen import resources
halt = os.path.join(TMP, "Halt"); os.makedirs(halt); versuche = {}
for n in ("frei", "kurz", "fest"): open(os.path.join(halt, n), "w").write(n)
def halten(p, _echt=os.remove):
    n = os.path.basename(p); versuche[n] = versuche.get(n, 0) + 1
    if n == "fest" or n == "kurz" and versuche[n] < 3: raise PermissionError(13, "wird benutzt")
    _echt(p)
war = resources.GEDULDIG, resources.GEDULD, os.remove; resources.GEDULDIG, resources.GEDULD, os.remove = True, (0.001,) * 7, halten
rest = O.originale_loeschen(halt, O.bestand(halt)[0]); resources.GEDULDIG, resources.GEDULD, os.remove = war
ok(rest == [("fest", "nicht löschbar (wird benutzt)")] and os.listdir(halt) == ["fest"] and versuche == {"frei": 1, "kurz": 3, "fest": 8},
   "eine kurz festgehaltene Datei wird beim nächsten Versuch gelöscht; eine wirklich benutzte bleibt und wird genannt")

# ---------------------------------------------------------------- gesperrt umgezogen, umbenannt, kopiert (USB-Stick, anderer PC)
v2.trennen(ea)
neu = os.path.join(TMP, "daten", "Umzug", "Arbeit"); os.makedirs(os.path.dirname(neu))
os.chmod(arbeit, 0o755); os.rename(arbeit, neu); os.rename(arbeit + O.ENDUNG, neu + O.ENDUNG)
en = v2.ordner_finden(neu)
ok(en is not None and en.ordner == neu, "Ordner und Container zusammen verschoben: am neuen Ort gefunden, auch wenn er nicht in der Liste steht")
v2.einbinden(en, BUND); ok(en.vordner == neu and hashes(neu) == soll_a and not os.path.exists(arbeit), "… und geht dort auf"); v2.trennen(en)
os.rename(neu, arbeit); en = v2.ordner_finden(arbeit)
ok(en is not None and en.ordner == arbeit and os.path.exists(arbeit + O.ENDUNG) and not os.path.exists(neu + O.ENDUNG), "nur der Ordner verschoben: sein Container kommt nach")
shutil.copytree(arbeit, neu); ok(v2.ordner_finden(neu) is None and os.path.exists(arbeit + O.ENDUNG), "bloß eine Kopie des gesperrten Ordners: der echte bleibt unberührt")
ok(v2.ordner_finden(os.path.dirname(neu)) is None, "ein ganz normaler Ordner: kein Tropfen-Ordner")
shutil.rmtree(neu)
anders = os.path.join(TMP, "daten", "Arbeit 2027"); os.rename(arbeit, anders)
v4 = D.Verwaltung(log=lambda m: None, kdf=KDF); v4.anbinden = True; v4.ordner_wurzel = lambda x: VOL[x.ziel.iqn]; v4.suchen(None); v4.ordner_aufraeumen()
ok(not os.path.lexists(arbeit) and v4.ordner_finden(anders) is not None and os.path.exists(anders + O.ENDUNG) and not os.path.exists(arbeit + O.ENDUNG)
   and sorted(os.listdir(anders)) == GESPERRT, "gesperrt umbenannt, dann Tropfen gestartet: der Container kommt mit, unter dem alten Namen entsteht nichts Neues")
os.rename(anders, arbeit); em = next(x for x in v4.eintraege if x.ordner == anders); v4.einbinden(em, BUND)
ok(em.vordner == em.ordner == arbeit and hashes(arbeit) == soll_a and not os.path.lexists(anders), "… und auch beim Entsperren aus der Liste"); v4.trennen(em)
os.rename(arbeit, neu); v4.ordner_aufraeumen(); ok(not os.path.lexists(arbeit), "ganz woanders hin verschoben: beim Start entsteht kein zweiter Ordner")
os.rename(neu, arbeit); v4.ordner_finden(arbeit); [x.schliessen() for x in v4.eintraege]; en.schliessen(); v2.suchen(None); en = v2.ordner_finden(arbeit)
stick = os.path.join(TMP, "stick"); os.makedirs(stick); shutil.copy(arbeit + O.ENDUNG, stick); es = v2.container_hinzufuegen(os.path.join(stick, "Arbeit" + O.ENDUNG))
v2.einbinden(es, BUND); ok(es.ordner == os.path.join(stick, "Arbeit") and es.vordner == "" and es.buchstabe == "T" and not os.path.exists(es.ordner),
   "Sicherungskopie auf einem exFAT-Stick (dort geht kein Ordner): als normales Laufwerk, das Original bleibt gesperrt")
v2.trennen(es); v2.container_vergessen(es) if not es.ordner else v2.container_merken(es.pfad, merken=False); v2.eintraege.remove(es) if es in v2.eintraege else None; es.schliessen()
ea = en; v2.einbinden(ea, BUND)

# ---------------------------------------------------------------- der ENTSPERRTE Ordner wird umbenannt (Windows lässt das zu)
offen = os.path.join(TMP, "daten", "Offen umbenannt"); os.rename(arbeit, offen); v2.suchen(None)
ok(ea.vordner == offen and v2.ordner_finden(offen) is ea, "entsperrter Ordner umbenannt: unter dem neuen Namen gefunden")
v2.trennen(ea)
ok(sorted(os.listdir(offen)) == GESPERRT and not os.path.lexists(arbeit) and ea.pfad == offen + O.ENDUNG and os.path.exists(offen + O.ENDUNG)
   and not os.path.exists(arbeit + O.ENDUNG) and offen + O.ENDUNG in D.cfg_laden()["container"] and arbeit + O.ENDUNG not in D.cfg_laden()["container"]
   and offen + O.ENDUNG in open(os.path.join(offen, O.HINWEIS), encoding="utf-8-sig").read(), "… beim Sperren kommt der Container mit, Hinweis im neuen Ordner, kein Rest unter dem alten Namen")
v2.einbinden(ea, BUND); ok(hashes(offen) == soll_a, "… und geht wieder auf")
os.rename(offen, arbeit)                                       # gleich noch einmal, und dann den Ordnerschutz entfernen

# ---------------------------------------------------------------- Ordnerschutz entfernen
del CALLS[:]
v2.ordner_zurueck(ea)
ok([c for c in CALLS if c[0] in ("vergleichen", "sichern")] == [("vergleichen", True), ("sichern", True)] and CALLS.index(("sichern", True)) < len(CALLS) - 1,
   "zurückgeholt: erst vergleichen, dann alles fest auf den Datenträger schreiben, dann erst der Container weg")
ok(hashes(arbeit) == soll_a and not os.path.exists(arbeit + O.ENDUNG) and ea not in v2.eintraege
   and arbeit + O.ENDUNG not in D.cfg_laden().get("container", []),
   "Ordnerschutz entfernt: normale Dateien am alten Platz, Container gelöscht und vergessen")
v2.trennen(e2)
ok(sorted(os.listdir(privat)) == GESPERRT, "der andere Tropfen-Ordner ist davon unberührt (gesperrt)")

# ---------------------------------------------------------------- Linux: Container + Befehle
lin = os.path.join(TMP, "daten", "Linux Ordner")
anlegen(lin, 2)
v3 = D.Verwaltung(log=lambda m: None, kdf=KDF); v3.anbinden = False
el, whl = v3.ordner_verschluesseln(lin, "Linux", BUND)
txt = v3.linux_befehle(el)
zl = txt.splitlines()
ok(el.eingebunden and "rsync -a '" + lin + "'/ /mnt/tropfen-neu/" in txt and "diff -r -q" in txt and "&& find '" + lin in txt
   and any(z.startswith("mount ") and z.endswith(" '" + lin + "'") for z in zl) and "umount '" + lin + "'" in zl
   and "/mnt/tropfen " not in txt,
   "Linux: Befehle kopieren, vergleichen, löschen nur bei Gleichheit, im Ordner selbst einhängen")
ok(len(os.listdir(lin)) > 0, "Linux: Tropfen selbst löscht nichts (das machen erst die Befehle nach dem Vergleich)")
v3.trennen(el)

shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
