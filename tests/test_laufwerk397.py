"""3.9.7: Laufwerke verschlüsseln (wie BitLocker) – Kern ohne Windows. FORMAT 1 (eine XTS-Schicht, Passwort-Plätze):
   so wurden Laufwerke bis zum 21.12. angelegt – sie müssen weiter aufgehen. Format 2 (S1 → S2 → S3 mit dem
   Schlüsselbund, Wiederherstellungsschlüssel 512 Zeichen) prüft tests/test_laufwerk397b.py.
   XTS-Prüfvektor, Kopf/Schlüsselplätze, Wiederherstellungsschlüssel, virtuelle GPT (sgdisk), Umwandlung ohne
   Datenverlust auf einem echten NTFS-Abbild (ntfsprogs), Absturz an JEDER Stelle eines Umwandlungsschritts,
   gleichzeitiges Schreiben während der Umwandlung, Rückwandlung, Kopf-Sicherung, iSCSI-Ziel (libiscsi/qemu)."""
import hashlib, os, random, re, shutil, struct, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from tropfen.laufwerk import kopf as K, traeger as T, volume as V, iscsi as I
K.ALTFORMAT_ANLEGEN = True                     # dieser Test prüft das alte Format 1 – nur hier darf es neu entstehen
from tropfen.laufwerk.xts import XTS
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
KDF = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}          # klein: nur für Tests
MiB = 1 << 20
TMP = tempfile.mkdtemp(prefix="lw397-")

# ---------------------------------------------------------------- XTS
k1 = bytes.fromhex("2718281828459045235360287471352662497757247093699959574966967627")
k2 = bytes.fromhex("3141592653589793238462643383279502884197169399375105820974944592")
ok(XTS(k1 + k2, 512).encrypt(bytes(range(256)) * 2, 0xff)[:16].hex() == "1c3b3a102f770386e4836c99e370cf9b",
   "XTS-AES-256: IEEE-1619-Prüfvektor 10")
k = os.urandom(64); d = os.urandom(4096 * 3)
ok(all(XTS(k, bs).encrypt(d, 2 ** 40 + 3) == XTS(k, bs, use_numpy=False).encrypt(d, 2 ** 40 + 3) for bs in (512, 4096)),
   "XTS schnell (numpy) == XTS über cryptography, 512 und 4096 Byte")

# ---------------------------------------------------------------- Mehrweg (Windows erlaubt Schreiben nur auf einem Weg)
class _Gesperrt(T.Traeger):
    def __init__(self, inner): self.i, self.bs, self.size, self.name = inner, inner.bs, inner.size, "gesperrt"
    def _read(self, off, n): return self.i._read(off, n)
    def _write(self, off, data): raise T.TraegerFehler(5, "Zugriff verweigert")
mem = T.SpeicherTraeger(1 << 20); wechsel = []
mw = T.Mehrweg([_Gesperrt(mem), mem], log=wechsel.append)
mw.write(4096, b"x" * 512)
ok(mw.aktiv == 1 and bytes(mem.buf[4096:4608]) == b"x" * 512 and mw.read(4096, 512) == b"x" * 512 and wechsel,
   "Mehrweg: abgelehntes Schreiben geht über den nächsten Weg (und merkt ihn sich)")

# ---------------------------------------------------------------- Wiederherstellungsschlüssel
raw, txt = K.wh_neu()
ok(len(txt) == 55 and K.wh_lesen(txt) == raw and K.wh_lesen(txt.replace("-", " ")) == raw, "Wiederherstellungsschlüssel 48 Ziffern, lesbar")
bad = txt[:3] + str((int(txt[3]) + 1) % 10) + txt[4:]
ok(K.wh_lesen(bad) is None, "Tippfehler im Wiederherstellungsschlüssel wird erkannt")
ok(K.wh_aussehen(txt) and not K.wh_aussehen("mein passwort 123"), "Eingabe als Schlüssel/Passwort erkannt")

# ---------------------------------------------------------------- Anlegen, Entsperren, Schlüssel
t = T.SpeicherTraeger(80 * MiB)
lw, wh = V.Laufwerk.anlegen(t, "Test", [("passwort", "Sonne123", "Passwort")], kdf=KDF, fmt=1)
ok(lw.offen and lw.kopf["zustand"] == "fertig" and lw.virt_sektoren == (80 * MiB - K.META + 2 * MiB) // 512, "neues Laufwerk angelegt")
ok(bytes(t.buf[:48 * MiB]) == bytes(48 * MiB), "Anlegen schreibt NICHT in den Datenbereich")
lw.schreiben(5000, b"A" * 4096); lw.schreiben(0, b"B" * 512)
lw2 = V.Laufwerk(t)
ok(not lw2.offen and not lw2.entsperren("falsch"), "falsches Passwort: bleibt zu")
ok(lw2.entsperren("Sonne123") and lw2.lesen(5000, 8) == b"A" * 4096, "richtiges Passwort: Daten lesbar")
lw3 = V.Laufwerk(t)
ok(lw3.entsperren(wh) and lw3.lesen(5000, 8) == b"A" * 4096, "Wiederherstellungsschlüssel öffnet")
ok(b"A" * 64 not in bytes(t.buf), "auf dem Träger steht nur Geheimtext")
lw3.slot_hinzufuegen("passwort", "Mond456", "Zweitpasswort", kdf=KDF)
ok(V.Laufwerk(t).entsperren("Mond456"), "zweites Passwort hinzugefügt")
lw3.passwort_aendern("Sonne123", "Stern789", kdf=KDF)
ok(not V.Laufwerk(t).entsperren("Sonne123") and V.Laufwerk(t).entsperren("Stern789"), "Passwort geändert (altes gilt nicht mehr)")
wh2 = lw3.wh_erneuern()
ok(not V.Laufwerk(t).entsperren(wh) and V.Laufwerk(t).entsperren(wh2), "neuer Wiederherstellungsschlüssel ersetzt den alten")
sid = next(s["id"] for s in lw3.kopf["slots"] if s["name"] == "Zweitpasswort")
lw3.slot_entfernen(sid)
ok(not V.Laufwerk(t).entsperren("Mond456"), "Schlüsselplatz entfernt")
try:
    for s in list(lw3.kopf["slots"]):
        lw3.slot_entfernen(s["id"])
    ok(False, "letzter Schlüssel darf nicht weg")
except K.KopfFehler:
    ok(V.Laufwerk(t).entsperren("Stern789") or V.Laufwerk(t).entsperren(wh2), "letzter Schlüssel kann nicht entfernt werden")
# Kopf beschädigt: Kopie B kaputt -> Kopie A trägt; beide kaputt -> Sicherung einspielen
lwk = V.Laufwerk(t); lwk.entsperren(wh2); backup = lwk.kopf_sichern()
t.buf[t.size - K.HDR + 100] ^= 0xFF
ok(len(V.Laufwerk(t).kopien) == 1 and V.Laufwerk(t).entsperren(wh2), "Kopf-Kopie B beschädigt: Kopie A reicht")
ok(len(V.Laufwerk(t).kopien) == 2, "… und beim Entsperren gibt es gleich wieder zwei gute")
t.buf[lw.meta_off + 100] ^= 0xFF; t.buf[t.size - K.HDR + 100] ^= 0xFF
ok(V.Laufwerk.erkennen(t) is None, "beide Kopien kaputt: kein Laufwerk erkennbar")
ok(not V.kopf_einspielen(t, backup, "falsch") and V.kopf_einspielen(t, backup, wh2), "Kopf-Sicherung einspielen (nur mit richtigem Schlüssel)")
lwr = V.Laufwerk(t)
ok(lwr.entsperren(wh2) and lwr.lesen(5000, 8) == b"A" * 4096, "nach Einspielen der Sicherung wieder lesbar")
# Kopf-Sicherung geht auch gesperrt (neueste gültige Kopie vom Träger) – und lässt sich einspielen
gesperrt_backup = V.Laufwerk(t).kopf_sichern()
ok(K.kopf_parsen(gesperrt_backup) is not None and K.kopf_parsen(gesperrt_backup)["uuid"] == lwr.kopf["uuid"],
   "Kopf sichern geht auch gesperrt (ohne Passwort)")
t.buf[lw.meta_off + 100] ^= 0xFF; t.buf[t.size - K.HDR + 100] ^= 0xFF
ok(V.kopf_einspielen(t, gesperrt_backup, wh2) and V.Laufwerk(t).entsperren(wh2), "gesperrt gemachte Sicherung lässt sich einspielen")
# veraltete Sicherung: nach dem Beginn von „Tropfen entfernen“ passt eine „verschlüsselt“-Sicherung nicht mehr
ta = T.SpeicherTraeger(96 * MiB)
lwa, wha = V.Laufwerk.anlegen(ta, "Alt", [("passwort", "alt-123", "P")], kdf=KDF, fmt=1)
lwa.schreiben(lwa.lay["pad"] + 100, b"Z" * 4096)
alt_backup = lwa.kopf_sichern()                          # Zustand „fertig“
lwa.entschluesseln_starten()
lwa.schritt(); lwa.schritt()                             # hinterer Teil ist schon Klartext
for pos in (lwa.meta_off, ta.size - K.HDR):
    ta.buf[pos + 100] ^= 0xFF
try:
    V.kopf_einspielen(ta, alt_backup, "alt-123"); ok(False, "veraltete Sicherung abgelehnt")
except K.KopfFehler as ex:
    ok("älter" in str(ex), "veraltete Sicherung (vor „Tropfen entfernen“) wird abgelehnt – nichts verändert")
ok(V.Laufwerk.erkennen(ta) is None, "nach der Ablehnung ist der Träger unverändert (Kopf weiterhin kaputt)")
# gleichzeitige Kopf-Änderungen (Umbenennen, Buchstabe, Schlüssel) gehen nicht verloren – mit langsamem Schreiben
# wie auf einer echten Platte (ohne Sperre gingen hier etwa 18 von 30 Änderungen verloren)
class _Langsam(T.SpeicherTraeger):
    def _write(self, off, data):
        time.sleep(0.002)
        return super()._write(off, data)
tc = _Langsam(80 * MiB)
lwc, _whc = V.Laufwerk.anlegen(tc, "C", [("passwort", "c-123456", "P")], kdf=KDF, fmt=1)
fehler_c = []
def _laeufer(i):
    try:
        for j in range(10):
            lwc.kopf_setzen(**{f"feld{i}_{j}": j})
    except Exception as ex:
        fehler_c.append(ex)
ths = [threading.Thread(target=_laeufer, args=(i,)) for i in range(3)]
for th in ths: th.start()
sid_c = lwc.slot_hinzufuegen("passwort", "zweit-123", "Zweit", kdf=KDF)
for th in ths: th.join()
lwc2 = V.Laufwerk(tc)
ok(not fehler_c and lwc2.entsperren("zweit-123") and all(lwc2.kopf.get(f"feld{i}_{j}") == j for i in range(3) for j in range(10)),
   "gleichzeitige Kopf-Änderungen aus mehreren Threads: keine geht verloren")
# Manipulation am Kopf wird bemerkt
t2 = T.SpeicherTraeger(80 * MiB)
lwm, whm = V.Laufwerk.anlegen(t2, "M", [("passwort", "x1y2z3", "P")], kdf=KDF, fmt=1)
blob = bytes(t2.buf[lwm.meta_off:lwm.meta_off + K.HDR]); dd = K.kopf_parsen(blob); dd["name"] = "geändert"
raw2 = K.canon(dd); fake = (K.MAGIC + __import__("struct").pack("<HHI", 1, 0, len(raw2)) + hashlib.sha256(raw2).digest()).ljust(64, b"\0") + raw2
for pos in (lwm.meta_off, t2.size - K.HDR):
    t2.buf[pos:pos + K.HDR] = fake.ljust(K.HDR, b"\0")
try:
    V.Laufwerk(t2).entsperren("x1y2z3"); ok(False, "Manipulation")
except K.KopfFehler:
    ok(True, "veränderter Kopf (ohne Schlüssel neu berechnet) wird abgelehnt")

# ---------------------------------------------------------------- Virtuelle GPT
tg = T.SpeicherTraeger(96 * MiB)
lwg, _ = V.Laufwerk.anlegen(tg, "GPT-Test", [("passwort", "abc123", "P")], kdf=KDF, fmt=1)
img = os.path.join(TMP, "virt.img")
with open(img, "wb") as f:
    for lba in range(0, lwg.virt_sektoren, 4096):
        f.write(lwg.lesen(lba, min(4096, lwg.virt_sektoren - lba)))
if shutil.which("sgdisk"):
    r = subprocess.run(["sgdisk", "-v", img], capture_output=True, text=True)
    p = subprocess.run(["sgdisk", "-i", "1", img], capture_output=True, text=True).stdout
    ok("No problems found" in r.stdout and "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7" in p and "First sector: 2048 " in p,
       "virtuelle Platte: gültige GPT mit Basisdaten-Partition ab 1 MiB (sgdisk)")
    ok("Attribute flags: 8000000000000000" in p, "GPT-Attribut „kein Buchstabe von selbst“ (kein „Datenträger formatieren?“)")
else:
    print("(sgdisk fehlt – GPT-Prüfung übersprungen)")
t4 = T.SpeicherTraeger(96 * MiB, bs=4096)
lw4, _ = V.Laufwerk.anlegen(t4, "4K", [("passwort", "abc123", "P")], kdf=KDF, fmt=1)
lw4.schreiben(300, os.urandom(4096 * 3))
ok(lw4.virt_sektoren == (96 * MiB - K.META + 2 * MiB) // 4096 and lw4.lesen(0, 1)[510:512] == b"\x55\xaa", "4096-Byte-Sektoren gehen auch")

# ---------------------------------------------------------------- Umwandlung ohne Datenverlust (echtes NTFS)
have_ntfs = all(shutil.which(x) for x in ("mkntfs", "ntfscp", "ntfsresize", "ntfscat"))
if have_ntfs:
    S = 160 * MiB
    nimg = os.path.join(TMP, "ntfs.img")
    with open(nimg, "wb") as f: f.truncate(S)
    subprocess.run(["mkntfs", "-F", "-Q", "-q", "-L", "DATEN", nimg], check=True, capture_output=True)
    files = {}
    for i in range(6):
        p = os.path.join(TMP, f"datei{i}.bin"); data = os.urandom(random.randint(1, 9) * MiB + random.randint(0, 4000))
        open(p, "wb").write(data); files[f"datei{i}.bin"] = hashlib.sha256(data).hexdigest()
        subprocess.run(["ntfscp", "-f", nimg, p, f"datei{i}.bin"], check=True, capture_output=True)
    # wie Windows: Dateisystem um 32 MiB verkleinern (Partition bleibt gleich groß)
    r = subprocess.run(["ntfsresize", "-f", "-f", "-s", str(S - K.META), nimg], capture_output=True, text=True, input="y\n")
    info = subprocess.run(["ntfsinfo", "-m", "-f", nimg], capture_output=True, text=True).stdout
    ok(r.returncode == 0 and f"Volume Size in Clusters: {(S - K.META) // 4096 - 1}" in info, "NTFS-Abbild wie unter Windows um 32 MiB verkleinert")
    orig = open(nimg, "rb").read()
    tn = T.oeffnen(nimg)
    lwn, whn = V.Laufwerk.anlegen(tn, "DATEN", [("passwort", "NtfsTest1", "P")], zustand="verschluesseln", kdf=KDF, fmt=1)
    ok(open(nimg, "rb").read(S - K.META) == orig[:S - K.META], "Umwandeln anlegen: NTFS-Daten unberührt (nur Verwaltung am Ende)")
    D = lwn.lay["daten"]; pad = lwn.lay["pad"]
    def part_bytes(lwx):
        return b"".join(lwx.lesen(pad + s, min(8192, D - s)) for s in range(0, D, 8192))
    ok(part_bytes(lwn) == orig[:D * 512], "vor der Umwandlung: virtuelle Partition = original NTFS")
    # gleichzeitig schreiben während der Umwandlung (wie Windows im Betrieb)
    shadow = bytearray(orig[:D * 512]); stop = threading.Event(); errs = []
    def writer():
        rnd = random.Random(7)
        while not stop.is_set():
            s = rnd.randrange(0, D - 64); n = rnd.randrange(1, 64); blob = os.urandom(n * 512)
            try:
                lwn.schreiben(pad + s, blob); shadow[s * 512:(s + n) * 512] = blob
                if lwn.lesen(pad + s, n) != blob: errs.append(s)
            except Exception as e:
                errs.append(repr(e))
            time.sleep(0.001)
    th = threading.Thread(target=writer); th.start()
    steps = 0
    while lwn.schritt(): steps += 1
    stop.set(); th.join()
    ok(lwn.kopf["zustand"] == "fertig" and not errs, f"Umwandlung fertig ({steps} Schritte), gleichzeitiges Schreiben ohne Fehler")
    ok(part_bytes(lwn) == bytes(shadow), "nach der Umwandlung: alles lesbar, inkl. der Änderungen während der Umwandlung")
    phys = open(nimg, "rb").read(D * 512)
    ok(b"NTFS    " not in phys[:4096] and phys[:1 << 20] != bytes(shadow[:1 << 20]), "auf dem Träger: Geheimtext (kein NTFS mehr erkennbar)")
    # echtes NTFS über die virtuelle Platte prüfen (Dateien vergleichen)
    stop.clear(); shadow2 = part_bytes(V.Laufwerk(tn) if False else lwn)
    # (Schreibtest hat zufällige Sektoren überschrieben – für den NTFS-Vergleich ein frisches Abbild ohne Zufallsschreiber)
    tn.close()
    # --- Zweiter Lauf: ohne Zufallsschreiber, dafür Absturz an jeder Stelle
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
    for after in range(1, 14):
        for half in (False, True):
            base = T.SpeicherTraeger(S); base.buf[:] = orig
            lwc, _ = V.Laufwerk.anlegen(base, "C", [("passwort", "pw123456", "P")], zustand="verschluesseln", kdf=KDF, fmt=1)
            ct = CrashTraeger(base, after, half)
            lwx = V.Laufwerk(ct); lwx.entsperren("pw123456")
            try:
                while lwx.schritt(): pass
            except Crash:
                crashes += 1
            lwy = V.Laufwerk(base); lwy.entsperren("pw123456")        # „Neustart“: Journal wird abgearbeitet
            while lwy.schritt(): pass
            if lwy.kopf["zustand"] != "fertig" or part_bytes(lwy) != orig[:D * 512]:
                total_ok = False; print("  Absturz bei Schreibvorgang", after, "halb" if half else "", "-> Daten falsch")
    ok(total_ok and crashes >= 20, f"Stromausfall an jeder Stelle eines Schritts ({crashes} Abstürze): nach Neustart alles heil")
    # NTFS selbst prüfen: Dateien über die virtuelle Partition auslesen
    base = T.SpeicherTraeger(S); base.buf[:] = orig
    lwf, whf = V.Laufwerk.anlegen(base, "F", [("passwort", "pw123456", "P")], zustand="verschluesseln", kdf=KDF, fmt=1)
    while lwf.schritt(): pass
    pimg = os.path.join(TMP, "part.img"); open(pimg, "wb").write(part_bytes(lwf))
    good = all(hashlib.sha256(subprocess.run(["ntfscat", "-f", pimg, n], capture_output=True).stdout).hexdigest() == h for n, h in files.items())
    ok(good, "NTFS über die virtuelle Partition: alle Dateien unverändert (ntfscat, SHA-256)")
    # Rückwandlung mit gleichzeitigem Schreiben und Absturz an jeder Stelle (Entschlüsseln läuft von hinten nach vorn)
    total_ok = True
    for after in (1, 2, 3, 4, 5, 7, 9):
        for half in (False, True):
            b2 = T.SpeicherTraeger(S); b2.buf[:] = base.buf
            l2 = V.Laufwerk(b2); l2.entsperren("pw123456"); l2.entschluesseln_starten()
            lx = V.Laufwerk(CrashTraeger(b2, after, half)); lx.entsperren("pw123456")
            try:
                while lx.schritt(): pass
            except Crash:
                pass
            ly = V.Laufwerk(b2); ly.entsperren("pw123456")
            while ly.schritt(): pass
            if ly.kopf["zustand"] != "klar" or bytes(b2.buf[:D * 512]) != orig[:D * 512]:
                total_ok = False; print("  Rückwandlung: Absturz bei", after, half)
    ok(total_ok, "Rückwandlung: Stromausfall an jeder Stelle – danach wieder original NTFS")
    b3 = T.SpeicherTraeger(S); b3.buf[:] = base.buf
    l3 = V.Laufwerk(b3); l3.entsperren("pw123456"); l3.entschluesseln_starten()
    shadow = bytearray(part_bytes(l3)); stop = threading.Event(); errs = []
    def writer2():
        rnd = random.Random(9)
        while not stop.is_set():
            s = rnd.randrange(0, D - 64); n = rnd.randrange(1, 64); blob = os.urandom(n * 512)
            try:
                l3.schreiben(pad + s, blob); shadow[s * 512:(s + n) * 512] = blob
            except Exception as ex:
                errs.append(repr(ex))
            time.sleep(0.001)
    th = threading.Thread(target=writer2); th.start()
    halt = l3.erster_schritt
    while l3.schritt(untergrenze=halt): pass
    boot_enc = bytes(b3.buf[:512])[3:11] != b"NTFS    "
    stop.set(); th.join()
    while l3.schritt(): pass
    ok(boot_enc and not errs and l3.kopf["zustand"] == "klar" and bytes(b3.buf[:D * 512]) == bytes(shadow),
       "Rückwandlung im Betrieb: Anfang bleibt bis zuletzt verschlüsselt, alle Änderungen landen im Klartext")
    # Rückwandlung (Tropfen entfernen)
    lwf.entschluesseln_starten()
    half_way = 0
    while lwf.schritt():
        half_way += 1
        if half_way == 2:                                              # mittendrin neu öffnen
            lwf = V.Laufwerk(base); lwf.entsperren(whf)
    ok(lwf.kopf["zustand"] == "klar" and bytes(base.buf[:D * 512]) == orig[:D * 512], "Rückwandlung: Träger wieder original NTFS (auch nach Neu-Öffnen mittendrin)")
    lwf.verwaltung_loeschen()
    ok(V.Laufwerk.erkennen(base) is None and bytes(base.buf[S - K.META:]) == bytes(K.META), "Verwaltung gelöscht: keine Schlüssel mehr auf dem Träger")
else:
    print("(ntfsprogs fehlen – NTFS-Umwandlung übersprungen)")

# ---------------------------------------------------------------- Container-Datei + iSCSI
cpath = os.path.join(TMP, "c.tlw")
T.container_anlegen(cpath, 72 * MiB)
tc = T.oeffnen(cpath)
lwc, whc = V.Laufwerk.anlegen(tc, "Container", [("passwort", "Container1", "P")], kdf=KDF, fmt=1)
ok(os.path.getsize(cpath) == 72 * MiB, "Container-Datei angelegt")
z = I.Ziel(lwc, "iqn.2026-12.de.tropfen:t", "tropfen", I.zufalls_geheimnis(), lwc.kopf["uuid"]).start()
url = f"iscsi://tropfen%{z.chap_geheimnis}@127.0.0.1:{z.port}/{z.iqn}/0"
if shutil.which("qemu-img") and shutil.which("iscsi-inq"):
    env = dict(os.environ)
    rnd = os.urandom(lwc.virt_sektoren * 512); src = os.path.join(TMP, "rnd.img"); open(src, "wb").write(rnd)
    w = subprocess.run(["qemu-img", "convert", "-n", "-f", "raw", "-O", "raw", src, url], capture_output=True, text=True)
    back = os.path.join(TMP, "back.img")
    r = subprocess.run(["qemu-img", "convert", "-f", "raw", "-O", "raw", url, back], capture_output=True, text=True)
    ok(w.returncode == 0 and r.returncode == 0 and open(back, "rb").read() == rnd, "iSCSI: ganze Platte schreiben und lesen (qemu/libiscsi)")
    ok(lwc.lesen(4096, 16) == rnd[4096 * 512:4112 * 512], "iSCSI-Schreiben landet verschlüsselt im Container")
    wrong = subprocess.run(["iscsi-inq", url.replace(z.chap_geheimnis, "Falsch1234567890")], capture_output=True, text=True)
    ok(wrong.returncode != 0, "iSCSI: falsches CHAP-Geheimnis wird abgewiesen")
    if shutil.which("iscsi-test-cu"):
        # restore_signals=False: Manche Prüfungen melden sich ein zweites Mal an. Tropfen lässt nur eine Sitzung zu, die erste endet dann –
        # daran soll das Prüfprogramm nicht sterben (SIGPIPE)
        r = subprocess.run(["iscsi-test-cu", "--dataloss", "--test=ALL", url], capture_output=True, text=True, timeout=1200, restore_signals=False)
        zeilen = [l.strip() for l in r.stdout.splitlines()]
        parts = next((l for l in zeilen if l.startswith("tests ")), "").split()
        schlecht = [l for l in zeilen if l.endswith("FAILED") or re.match(r"\d+\. \S+\.c:\d+", l)]
        ok(len(parts) >= 5 and parts[4] == "0" and int(parts[3]) > 100,
           f"libiscsi-Prüfsuite: {' '.join(parts[1:5])} (gesamt/gelaufen/bestanden/fehler) {schlecht[:12] or ''}")
else:
    print("(qemu-img/libiscsi fehlen – iSCSI-Test übersprungen)")
# Zwei Randfälle, die erst die Prüfsuite ab 1.20 kennt – hier auch ohne sie (Antworten abgefangen statt gesendet)
v, antworten = I._Verbindung(z, type("Stumm", (), {"setsockopt": lambda *a: None})()), []
v._send = lambda bhs, data=b"", status=False: antworten.append((bytes(bhs), bytes(data)))
vorher, b = lwc.lesen(4096, 1), bytearray(48)
b[0], b[1], b[20:24], b[32:48] = 0x01, 0xA0, struct.pack(">I", 200), struct.pack(">BBIBHB", 0x2A, 0, 4096, 0, 1, 0).ljust(16, b"\0")
v._scsi(bytes(b), b"x" * 200)                                          # ein Sektor, aber nur 200 Byte angekündigt
(a, d), = antworten
ok(a[3] == 2 and a[1] & 4 and a[44:48] == struct.pack(">I", 312) and d[4] & 15 == 5 and d[14:16] == b"\x0e\x03" and lwc.lesen(4096, 1) == vorher,
   "iSCSI: Schreiben mit einem halben Sektor wird abgelehnt (nicht still übergangen)")
arten = []
for frage in (b"SendTargetsPlease=All\0", b"SendTargets=Alle\0", b"sENDtARGETS=aLL\0", b"SendTargets=All\0Neu=1\0", b"SendTargets=iqn.fremd\0"):
    v._text(bytes(48), frage)
    arten.append((antworten[-1][0][0], antworten[-1][1]))
ok([x for x, _d in arten] == [0x3F, 0x3F, 0x3F, 0x24, 0x24] and z.iqn.encode() in arten[3][1] and b"Neu=NotUnderstood\0" in arten[3][1]
   and arten[4][1] == b"", "iSCSI: Fragen nach den Zielen – ungültige werden abgelehnt, fremde bekommen eine leere Liste")
z.stop(); tc.close()
shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
