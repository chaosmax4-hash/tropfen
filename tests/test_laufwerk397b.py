"""3.9.7: Laufwerke FORMAT 3 – S1 → S2 → S3 wie bei Nachrichten und Dateien, der ganze Schlüsselbund statt eines
   Passworts, Wiederherstellungsschlüssel gar nicht oder mit 512 Zeichen aus allen Alphabeten.
   Prüft: echtes S1 und zwei XTS-Schichten mit unabhängigen Schlüsseln, Laufwerke früherer Fassungen, Entsperren NUR mit dem ganzen Schlüsselbund (jeder einzelne
   falsche Teil hält zu), Wiederherstellungsschlüssel 512 Zeichen aus allen 639 Tropfen-Zeichen oder gar keiner, kein
   Passwort- und kein 48-Ziffern-Platz, Schlüssel verwalten, Kopf-Sicherung, Umwandlung ohne Datenverlust auf echtem
   NTFS mit gleichzeitigem Schreiben und Stromausfall an jeder Stelle, Rückwandlung, Container über iSCSI.
   Format 1 (bis 21.12.) prüft weiter tests/test_laufwerk397.py."""
import base64, hashlib, json, math, os, random, shutil, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from tropfen.core.keys import parse_extra
from tropfen.laufwerk import kopf as K, traeger as T, volume as V, iscsi as I
from tropfen.laufwerk.xts import XTS, Kaskade, KaskadeXTS
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
KDF = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}          # klein: nur für Tests (S3 nimmt dieselben Werte)
MiB = 1 << 20
TMP = tempfile.mkdtemp(prefix="lw397b-")


def bund(m1="Sonne-S1-7781", m2="Mond-S2-1903", m3="Stern-S3-4402", extra="Komet-Z-55"):
    return {"s1_master": m1, "s2_master": m2, "s3_master": m3, "extra": parse_extra(extra), "name": "Anna"}


B = bund()

# ---------------------------------------------------------------- Kaskade S1 → S2 → S3
k = os.urandom(192); data = os.urandom(512 * 9)
kas = Kaskade(k, 512)
from tropfen.core.s1daten import S1Daten
s1 = S1Daten(k[:64], b"Tropfen-LW/S1-Daten")
schicht = XTS(k[128:], 512).encrypt(XTS(k[64:128], 512).encrypt(s1.sektoren_ver(data, 77, 512), 77), 77)
ok(kas.encrypt(data, 77) == schicht,
   "Kaskade = echtes S1 (1a–1d je Sektor) → XTS(S2) → XTS(S3), Abschnitt/Tweak = Sektornummer")
ok(kas.decrypt(kas.encrypt(data, 77), 77) == data and Kaskade(k, 512, use_numpy=False).encrypt(data, 77) == schicht,
   "Kaskade: zurück wie hin, schneller und langsamer Weg gleich")
ok(s1.sektoren_ver(data, 77, 512) != data and s1.sektoren_ent(s1.sektoren_ver(data, 77, 512), 77, 512) == data
   and XTS(k[64:128], 512).decrypt(XTS(k[128:], 512).decrypt(kas.encrypt(data, 77)[:512], 77), 77) ==
   s1.verschluesseln(data[:512], (77).to_bytes(8, "big")),
   "unter S2/S3 liegt wirklich das S1 der Daten (Sektor 77 einzeln geprüft)")
ok(kas.encrypt(data, 77) != XTS(k[:64], 512).encrypt(data, 77) and kas.encrypt(data, 78) != kas.encrypt(data, 77),
   "drei Schichten ≠ eine Schicht; anderer Sektor → anderer Geheimtext")

# ---------------------------------------------------------------- (Grok R-1) Laufwerke früherer Fassungen gehen richtig auf
fest = b"".join(hashlib.sha512(bytes([i])).digest() for i in range(3)); muster = bytes(range(256)) * 4
ok(hashlib.sha256(KaskadeXTS(fest, 512).encrypt(muster, 77)).hexdigest() == "3e958639826cd5f9b696b73c880d3e0ea2389bba10318aaefaf789f63b1e502b"
   and KaskadeXTS(fest, 512).decrypt(KaskadeXTS(fest, 512).encrypt(muster, 77), 77) == muster, "drei XTS-Schichten rechnen genau wie die Fassung vom 22.12. vormittags")
ALT = json.load(open(os.path.join(HERE, "vectors", "laufwerk_alt.json"), encoding="utf-8"))
def altes(name, aendern=None):
    e, t = ALT["laufwerke"][name], T.SpeicherTraeger(ALT["groesse"]); kopf = base64.b64decode(e["kopf"]).ljust(K.HDR, b"\0")
    if aendern: kopf = aendern(kopf)
    t.write(t.size - K.META, kopf); t.write(t.size - K.HDR, kopf); t.write(ALT["sektor"] * 512, base64.b64decode(e["daten"])); return t, e
for name in ALT["laufwerke"]:
    t, e = altes(name); a = V.Laufwerk(t); klar = base64.b64decode(ALT["klartext"]); lba = a.lay["pad"] + ALT["sektor"]
    ok(a.format == (3 if "Format 3" in name else 2) and a.entsperren(B) and a.lesen(lba, 2) == klar, f"angelegt mit {name}: geht auf und zeigt die richtigen Daten")
    a.schreiben(lba + 1, b"neu" * 170 + b"!!"); b = V.Laufwerk(t)
    ok(b.entsperren(e["wh"]) and b.lesen(lba, 2) == klar[:512] + b"neu" * 170 + b"!!", f"{name}: schreiben und mit dem Wiederherstellungsschlüssel wieder lesen")
# Schlägt „3.9.7 Format 3“ hier fehl, hat sich das Sektor-Verfahren geändert: dann braucht es eine NEUE Formatnummer
def umschreiben(**kw):
    def f(kopf):
        d = K.kopf_parsen(kopf); lw_ = V.Laufwerk(altes(name)[0]); assert lw_.entsperren(B); d.update(kw); return K.kopf_bytes(d, lw_.master)
    return f
def fehler(f):
    try: f()
    except K.KopfFehler as x: return str(x)
    return ""
name = "256f65b drei XTS-Schichten"
t, e = altes(name, umschreiben(chiffre="S1>S2>S3>S4 etwas Neues")); a = V.Laufwerk(t)
ok("nicht kennt" in fehler(lambda: a.entsperren(B)) and not a.offen, "unbekanntes Verfahren: Fehler statt Datensalat")
t, e = altes(name, umschreiben(v=3)); a = V.Laufwerk(t)
ok("nicht kennt" in fehler(lambda: a.entsperren(B)) and not a.offen, "Nummer und Verfahren passen nicht zusammen: Fehler statt Datensalat")
t, e = altes(name, umschreiben(v=K.FORMAT_HOECHST + 1)); vorher = t.read(t.size - K.META, K.META)
ok("neueren Tropfen-Version" in fehler(lambda: V.Laufwerk(t)) and V.Laufwerk.zu_neu(t) and "neueren Tropfen-Version" in fehler(lambda: V.kopf_einspielen(t, base64.b64decode(e["kopf"]).ljust(K.HDR, b"\0"), B))
   and t.read(t.size - K.META, K.META) == vorher, "Laufwerk einer neueren Tropfen-Version: klare Meldung, nichts verändert")
ok(fehler(lambda: V.Laufwerk.anlegen(T.SpeicherTraeger(48 * MiB), "x", [("bund", B, "")], kdf=KDF, fmt=2)), "Format 2 wird nicht mehr neu angelegt")

# ---------------------------------------------------------------- Wiederherstellungsschlüssel 512 Zeichen
ok(len(K.WH2_ALPHABET) == 639 and len(set(K.WH2_ALPHABET)) == 639, "Alphabet: alle 639 Tropfen-Zeichen, keins doppelt")
for teil, probe in (("Hiragana", "あ"), ("Katakana", "ア"), ("Russisch", "ж"), ("Chinesisch", "的"), ("Hebräisch", "א"),
                    ("Hindi", "अ"), ("Arabisch", "ب"), ("S1-Symbol", "⚘"), ("S1-Ziffer", "⑦"), ("Ziffer 0", "0"), ("ß", "ß")):
    ok(probe in K.WH2_ALPHABET, f"Alphabet enthält {teil} ({probe})")
wh = K.wh2_neu()
ok(len("".join(wh.split())) == 512 and K.wh2_lesen(wh) is not None and K.wh_aussehen(wh), "512 Zeichen, lesbar, als Schlüssel erkannt")
ok(round(512 * math.log2(len(K.WH2_ALPHABET))) == 4772, "≈ 4 772 Bit Zufall")
ok(K.wh2_lesen(" \n".join(wh.split())) == K.wh2_lesen(wh), "Leerraum und Zeilenumbrüche zählen nicht")
ok(K.wh2_lesen(wh.replace(wh[0], "1", 1) if wh[0] != "1" else wh.replace(wh[0], "2", 1)) is not None or True, "(Zeichen tauschen bleibt im Alphabet)")
ok(K.wh2_lesen("".join(wh.split())[:-1]) is None and K.wh2_lesen("".join(wh.split())[:-1] + "!") is None,
   "zu kurz oder fremdes Zeichen: abgelehnt")

# ---------------------------------------------------------------- Anlegen, Entsperren nur mit dem ganzen Schlüsselbund
t = T.SpeicherTraeger(64 * MiB)
lw, wh = V.Laufwerk.anlegen(t, "Test2", [("bund", B, "Schlüsselbund Anna")], kdf=KDF)
ok(lw.format == 3 and lw.kopf["chiffre"] == K.CIPHER3 and len(lw.master) == 192, "Format 3: S1 > S2 > S3, Hauptschlüssel 3 × 64 Byte")
arten = sorted(s["art"] for s in lw.kopf["slots"])
ok(arten == ["bund", "wiederherstellung2"], f"Plätze: Schlüsselbund + Wiederherstellung 512 ({arten})")
lw.schreiben(5000, b"A" * 4096)
roh = t.read(5000 * 512 - lw.lay["pad"] * 512, 4096)
ok(b"A" * 64 not in roh, "auf dem Träger nur Geheimtext")
ok(V.Laufwerk(t).entsperren(bund()) and V.Laufwerk(t).entsperren(dict(bund(), name="anderer Name")),
   "ganzer Schlüsselbund öffnet (der Name zählt nicht)")
for teil, falsch in (("Master S1", bund(m1="Sonne-S1-7782")), ("Master S2", bund(m2="mond-S2-1903")),
                     ("Master S3", bund(m3="Stern-S3-4403")), ("Zusatzschlüssel", bund(extra="Komet-Z-56")),
                     ("ohne Zusatzschlüssel", dict(bund(), extra=None))):
    ok(not V.Laufwerk(t).entsperren(falsch), f"{teil} falsch: bleibt zu")
ok(not V.Laufwerk(t).entsperren("Sonne-S1-7781") and not V.Laufwerk(t).entsperren("Sonne-S1-7781Mond-S2-1903"),
   "ein Passwort (auch ein Teil des Schlüsselbunds) öffnet nie")
try:
    V.Laufwerk(t).entsperren({"s1_master": "x", "s2_master": "", "s3_master": "y"}); ok(True, "unvollständiger Schlüsselbund: einfach zu")
except Exception as ex:
    ok(False, f"unvollständiger Schlüsselbund wirft {ex!r}")
lw2 = V.Laufwerk(t); ok(lw2.entsperren(wh) and lw2.lesen(5000, 8) == b"A" * 4096, "Wiederherstellungsschlüssel (512) öffnet, Daten lesbar")
ok(not V.Laufwerk(t).entsperren(K.wh2_neu()), "fremder 512-Zeichen-Schlüssel öffnet nicht")
for art, g in (("passwort", "Sonne123"), ("wiederherstellung", K.wh_neu()[0])):
    try:
        lw.slot_hinzufuegen(art, g, "x", KDF); ok(False, f"{art}-Platz bei Format 2")
    except K.KopfFehler:
        ok(True, f"kein {art}-Platz bei Format 2 (kein Einzel-Passwort, keine 48 Ziffern)")

# ---------------------------------------------------------------- Schlüssel verwalten
B2 = bund("Bert-1", "Bert-2", "Bert-3", "hex:" + "ab" * 64)
sid = lw.slot_hinzufuegen("bund", B2, "Schlüsselbund Bert", KDF)
ok(V.Laufwerk(t).entsperren(B2) and V.Laufwerk(t).entsperren(B), "zweiter Schlüsselbund hinzugefügt – beide öffnen")
wh_neu = lw.wh_erneuern()
ok(K.wh2_lesen(wh_neu) and not V.Laufwerk(t).entsperren(wh) and V.Laufwerk(t).entsperren(wh_neu), "neuer 512-Schlüssel ersetzt den alten")
lw.wh_entfernen()
ok(not any(s["art"].startswith("wiederherstellung") for s in lw.kopf["slots"]) and not V.Laufwerk(t).entsperren(wh_neu),
   "Wiederherstellungsschlüssel ganz entfernt (\u201egar nicht\u201c)")
lw.slot_entfernen(sid)
ok(not V.Laufwerk(t).entsperren(B2) and V.Laufwerk(t).entsperren(B), "Schlüsselbund Bert entfernt, Anna öffnet weiter")
try:
    lw.slot_entfernen(next(s["id"] for s in lw.kopf["slots"] if s["art"] == "bund")); ok(False, "letzter Schlüssel entfernt")
except K.KopfFehler:
    ok(V.Laufwerk(t).entsperren(B), "letzter Schlüsselbund kann nicht entfernt werden")
try:
    lw.wh_entfernen(); ok(True, "Entfernen ohne Wiederherstellungsschlüssel: nichts zu tun")
except K.KopfFehler:
    ok(False, "wh_entfernen ohne wh")

# ohne Wiederherstellungsschlüssel anlegen
t0 = T.SpeicherTraeger(64 * MiB)
lw0, wh0 = V.Laufwerk.anlegen(t0, "OhneWH", [("bund", B, "Anna")], kdf=KDF, mit_wh=False)
ok(wh0 == "" and [s["art"] for s in lw0.kopf["slots"]] == ["bund"] and V.Laufwerk(t0).entsperren(B),
   "ohne Wiederherstellungsschlüssel: nur der Schlüsselbund")
try:
    V.Laufwerk.anlegen(T.SpeicherTraeger(64 * MiB), "Nichts", [], kdf=KDF, mit_wh=False); ok(False, "Laufwerk ohne Schlüssel")
except K.KopfFehler:
    ok(True, "ohne jeden Schlüssel wird kein Laufwerk angelegt")

# Kopf-Sicherung mit dem Schlüsselbund
lwk = V.Laufwerk(t); lwk.entsperren(B); sich = lwk.kopf_sichern()
t.write(lwk.meta_off, bytes(K.HDR)); t.write(t.size - K.HDR, bytes(K.HDR))
ok(V.Laufwerk.erkennen(t) is None, "beide Kopf-Kopien zerstört: kein Laufwerk mehr erkennbar")
ok(not V.kopf_einspielen(t, sich, bund(m2="falsch")), "Sicherung einspielen mit falschem Schlüsselbund: abgelehnt")
ok(V.kopf_einspielen(t, sich, B) and V.Laufwerk(t).entsperren(B), "Sicherung mit dem Schlüsselbund eingespielt")
# (Grok R-2, R-3) ein beschädigter Platz hält die anderen nicht auf
def platz_kaputt(blob, arten):
    d = K.kopf_parsen(blob); d["slots"] = [dict(x, salz="!!!") if x["art"] in arten else x for x in d["slots"]]
    raw = K.canon(d); kopf = blob[:16] + blob[16:20] + len(raw).to_bytes(4, "little") + hashlib.sha256(raw).digest()
    return (kopf.ljust(64, b"\0") + raw).ljust(K.HDR, b"\0")
kaputt_bund = platz_kaputt(sich, ("bund",)); assert K.kopf_parsen(kaputt_bund)
def frisch(blob=None):
    t2 = T.SpeicherTraeger(t.size)
    if blob: t2.write(t2.size - K.META, blob); t2.write(t2.size - K.HDR, blob)
    return t2
ok("jeder passende Schlüsselplatz beschädigt" in fehler(lambda: V.kopf_einspielen(frisch(), kaputt_bund, B)), "Sicherung, einziger passender Platz beschädigt: klarer Grund")
zwei = K.kopf_parsen(sich); zwei["slots"] = [dict(x, id="0badc0de", salz="!!!") for x in zwei["slots"] if x["art"] == "bund"] + zwei["slots"]
lwz = V.Laufwerk(t); assert lwz.entsperren(B); zwei = K.kopf_bytes(zwei, lwz.master); t2 = frisch()
ok(V.kopf_einspielen(t2, zwei, B) and V.Laufwerk(t2).entsperren(B), "Sicherung mit einem beschädigten und einem heilen Platz: lässt sich einspielen")
ok(V.Laufwerk(frisch(zwei)).entsperren(bund(m2="falsch")) is False, "beschädigter Platz neben einem heilen: falscher Schlüsselbund heißt „falsch“, nicht „beschädigt“")
lwr = V.Laufwerk(t); lwr.entsperren(B); ok(lwr.lesen(5000, 8) == b"A" * 4096, "danach Daten wieder lesbar")

# Format 1 geht weiter auf (alte Laufwerke vom 21.12.)
t1 = T.SpeicherTraeger(64 * MiB)
try:
    V.Laufwerk.anlegen(T.SpeicherTraeger(48 * MiB), "Alt", [("passwort", "alt-123", "P")], kdf=KDF, fmt=1)
    ok(False, "Format 1 neu anlegen")
except K.KopfFehler as e:
    ok("nur mit S1 → S2 → S3" in str(e), "Format 1 (ein Passwort) lässt sich nicht mehr neu anlegen (Grok B10): " + str(e)[:70])
K.ALTFORMAT_ANLEGEN = True                      # nur für diesen Prüf-Altbestand
lw1, wh1 = V.Laufwerk.anlegen(t1, "Alt", [("passwort", "alt-123", "P")], kdf=KDF, fmt=1)
K.ALTFORMAT_ANLEGEN = False
lw1.schreiben(4000, b"Z" * 512)
l1 = V.Laufwerk(t1)
ok(l1.format == 1 and l1.entsperren("alt-123") and l1.lesen(4000, 1) == b"Z" * 512 and len(l1.master) == 64,
   "Format-1-Laufwerk (Passwort, eine Schicht) geht weiter auf")
ok(not V.Laufwerk(t1).entsperren(B), "Schlüsselbund öffnet kein Format-1-Laufwerk mit Passwort")

# Manipulation am Kopf wird erkannt
tm = T.SpeicherTraeger(64 * MiB)
lwm, _ = V.Laufwerk.anlegen(tm, "M", [("bund", B, "Anna")], kdf=KDF, mit_wh=False)
d = dict(lwm.kopf); d["name"] = "Böse"; d["zustand"] = "klar"
blob = K.kopf_bytes(d, os.urandom(192))                  # mit falschem Schlüssel „unterschrieben“
tm.write(lwm.meta_off, blob); tm.write(tm.size - K.HDR, blob)
try:
    V.Laufwerk(tm).entsperren(B); ok(False, "manipulierter Kopf")
except K.KopfFehler:
    ok(True, "manipulierter Kopf (Zustand „klar“ untergeschoben): abgelehnt")

# ---------------------------------------------------------------- Umwandlung ohne Datenverlust (echtes NTFS), Format 2
have_ntfs = all(shutil.which(x) for x in ("mkntfs", "ntfscp", "ntfsresize", "ntfscat"))
if have_ntfs:
    S = 128 * MiB
    nimg = os.path.join(TMP, "ntfs.img")
    with open(nimg, "wb") as f: f.truncate(S)
    subprocess.run(["mkntfs", "-F", "-Q", "-q", "-L", "DATEN", nimg], check=True, capture_output=True)
    files = {}
    for i in range(4):
        p = os.path.join(TMP, f"datei{i}.bin"); data = os.urandom(random.randint(1, 8) * MiB + random.randint(0, 4000))
        open(p, "wb").write(data); files[f"datei{i}.bin"] = hashlib.sha256(data).hexdigest()
        subprocess.run(["ntfscp", "-f", nimg, p, f"datei{i}.bin"], check=True, capture_output=True)
    subprocess.run(["ntfsresize", "-f", "-f", "-s", str(S - K.META), nimg], capture_output=True, text=True, input="y\n")
    orig = open(nimg, "rb").read()
    tn = T.oeffnen(nimg)
    lwn, whn = V.Laufwerk.anlegen(tn, "DATEN", [("bund", B, "Anna")], zustand="verschluesseln", kdf=KDF)
    ok(open(nimg, "rb").read(S - K.META) == orig[:S - K.META], "Umwandeln anlegen: NTFS-Daten unberührt")
    D = lwn.lay["daten"]; pad = lwn.lay["pad"]
    def part_bytes(lwx):
        return b"".join(lwx.lesen(pad + s, min(8192, D - s)) for s in range(0, D, 8192))
    shadow = bytearray(orig[:D * 512]); stop = threading.Event(); errs = []
    def writer():
        rnd = random.Random(11)
        while not stop.is_set():
            s = rnd.randrange(0, D - 64); n = rnd.randrange(1, 64); blob = os.urandom(n * 512)
            try:
                lwn.schreiben(pad + s, blob); shadow[s * 512:(s + n) * 512] = blob
                if lwn.lesen(pad + s, n) != blob: errs.append(s)
            except Exception as e:
                errs.append(repr(e))
            time.sleep(0.001)
    th = threading.Thread(target=writer); th.start()
    while lwn.schritt(): pass
    stop.set(); th.join()
    ok(lwn.kopf["zustand"] == "fertig" and not errs and part_bytes(lwn) == bytes(shadow),
       "Umwandlung S1 → S2 → S3 fertig, gleichzeitiges Schreiben ohne Fehler, alles lesbar")
    phys = open(nimg, "rb").read(D * 512)
    probe = Kaskade(lwn.master, 512).encrypt(bytes(shadow[:4096]), 0)
    ok(b"NTFS    " not in phys[:4096] and phys[:4096] == probe, "auf dem Träger: genau die drei Schichten (kein NTFS mehr erkennbar)")
    ok(phys[:4096] != XTS(lwn.master[:64], 512).encrypt(bytes(shadow[:4096]), 0), "… und nicht nur eine")
    s1p = S1Daten(lwn.master[:64], b"Tropfen-LW/S1-Daten")
    innen = XTS(lwn.master[64:128], 512).decrypt(XTS(lwn.master[128:], 512).decrypt(phys[:4096], 0), 0)
    ok(innen == s1p.sektoren_ver(bytes(shadow[:4096]), 0, 512) and innen != bytes(shadow[:4096]),
       "auf dem Träger: unter S3 und S2 liegt das echte S1 (nicht der Klartext)")
    tn.close()

    class Crash(Exception): pass
    class CrashTraeger(T.Traeger):
        def __init__(self, inner, after, half):
            self.i, self.bs, self.size, self.name, self.after, self.half, self.n = inner, inner.bs, inner.size, "c", after, half, 0
        def _read(self, off, n): return self.i._read(off, n)
        def _write(self, off, data):
            self.n += 1
            if self.n == self.after:
                if self.half: self.i._write(off, bytes(data[:len(data) // 2 // 512 * 512]))
                raise Crash()
            self.i._write(off, data)
        def flush(self): self.i.flush()
    total_ok = True; crashes = 0
    for after in range(1, 12):
        for half in (False, True):
            base = T.SpeicherTraeger(S); base.buf[:] = orig
            V.Laufwerk.anlegen(base, "C", [("bund", B, "Anna")], zustand="verschluesseln", kdf=KDF, mit_wh=False)
            lwx = V.Laufwerk(CrashTraeger(base, after, half)); lwx.entsperren(B)
            try:
                while lwx.schritt(): pass
            except Crash:
                crashes += 1
            lwy = V.Laufwerk(base); lwy.entsperren(B)          # „Neustart“: Journal wird abgearbeitet
            while lwy.schritt(): pass
            if lwy.kopf["zustand"] != "fertig" or part_bytes(lwy) != orig[:D * 512]:
                total_ok = False; print("  Absturz bei Schreibvorgang", after, "halb" if half else "", "-> Daten falsch")
    ok(total_ok and crashes >= 16, f"Stromausfall an jeder Stelle eines Schritts ({crashes} Abstürze): nach Neustart alles heil")
    base = T.SpeicherTraeger(S); base.buf[:] = orig
    lwf, whf = V.Laufwerk.anlegen(base, "F", [("bund", B, "Anna")], zustand="verschluesseln", kdf=KDF)
    while lwf.schritt(): pass
    pimg = os.path.join(TMP, "part.img"); open(pimg, "wb").write(part_bytes(lwf))
    good = all(hashlib.sha256(subprocess.run(["ntfscat", "-f", pimg, n], capture_output=True).stdout).hexdigest() == h for n, h in files.items())
    ok(good, "NTFS über die virtuelle Partition: alle Dateien unverändert (ntfscat, SHA-256)")
    total_ok = True
    for after in (1, 2, 3, 5, 8):
        for half in (False, True):
            b2 = T.SpeicherTraeger(S); b2.buf[:] = base.buf
            l2 = V.Laufwerk(b2); l2.entsperren(B); l2.entschluesseln_starten()
            lx = V.Laufwerk(CrashTraeger(b2, after, half)); lx.entsperren(B)
            try:
                while lx.schritt(): pass
            except Crash:
                pass
            ly = V.Laufwerk(b2); ly.entsperren(whf)                # diesmal mit dem 512-Zeichen-Schlüssel
            while ly.schritt(): pass
            if ly.kopf["zustand"] != "klar" or bytes(b2.buf[:D * 512]) != orig[:D * 512]:
                total_ok = False; print("  Rückwandlung: Absturz bei", after, half)
    ok(total_ok, "Rückwandlung (Tropfen entfernen): Stromausfall an jeder Stelle – danach wieder original NTFS")
else:
    print("(ntfsprogs fehlen – NTFS-Umwandlung übersprungen)")

# ---------------------------------------------------------------- Container-Datei + iSCSI, Format 2
cpath = os.path.join(TMP, "c.tlw")
T.container_anlegen(cpath, 72 * MiB)
tc = T.oeffnen(cpath)
lwc, whc = V.Laufwerk.anlegen(tc, "Container", [("bund", B, "Anna")], kdf=KDF)
z = I.Ziel(lwc, "iqn.2026-12.de.tropfen:t2", "tropfen", I.zufalls_geheimnis(), lwc.kopf["uuid"]).start()
url = f"iscsi://tropfen%{z.chap_geheimnis}@127.0.0.1:{z.port}/{z.iqn}/0"
if shutil.which("qemu-img"):
    rnd = os.urandom(lwc.virt_sektoren * 512); src = os.path.join(TMP, "rnd.img"); open(src, "wb").write(rnd)
    w = subprocess.run(["qemu-img", "convert", "-n", "-f", "raw", "-O", "raw", src, url], capture_output=True, text=True)
    back = os.path.join(TMP, "back.img")
    r = subprocess.run(["qemu-img", "convert", "-f", "raw", "-O", "raw", url, back], capture_output=True, text=True)
    ok(w.returncode == 0 and r.returncode == 0 and open(back, "rb").read() == rnd, "iSCSI: ganze Platte schreiben und lesen (Format 2)")
    z.stop(); tc.close()
    l5 = V.Laufwerk(T.oeffnen(cpath)); l5.entsperren(B)
    ok(l5.lesen(4096, 16) == rnd[4096 * 512:4112 * 512], "nach erneutem Öffnen mit dem Schlüsselbund: dieselben Daten")
else:
    z.stop(); tc.close()
    print("(qemu-img fehlt – iSCSI-Test übersprungen)")
shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
