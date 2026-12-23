"""3.9.7: Belegung eines NTFS lesen (laufwerk/ntfs.py) und damit eine 24-TB-Platte wirklich ganz umwandeln – hin und zurück, Dateien
   an den Übergängen von 2 und 16 TiB. Vergleich mit den NTFS-Werkzeugen (mkntfs, ntfsinfo, ntfscluster, ntfsfallocate, ntfscat);
   die „Platte“ ist eine Datei voller Löcher im Arbeitsspeicher. Ohne diese Werkzeuge (Windows, macOS) laufen nur die ersten Prüfungen –
   unter Windows prüft der Laufwerk-Selbsttest dasselbe mit dem echten NTFS."""
import hashlib, os, random, re, shutil, struct, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from tropfen.core.keys import parse_extra
from tropfen.laufwerk import kopf as K, ntfs as N, traeger as T, volume as V
KDF = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}
BUND = {"s1_master": "Ox4#Pk9!Lm", "s2_master": "Qz7$Wr2@Vn", "s3_master": "Yt5%Hb8&Jc", "extra": parse_extra("Zusatz-Gf3?Kd6")}
MiB, TiB, ST = 1 << 20, 1 << 40, 16 << 20
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
def unklar(f):
    try: f()
    except N.Unklar as x: return str(x) or "?"
    return ""

# ---------------------------------------------------------------- Bits → Stücke
r = random.Random(3)
for cluster in (512, 4096, 8192, 65536, 2 * MiB):
    anzahl = 9 * ST // cluster + 5 * max(1, 65536 // cluster); daten = anzahl * cluster + 3 * ST // 2; belegt = sorted(r.sample(range(anzahl), 4)); b = bytearray(-(-anzahl // 8))
    for c in belegt: b[c // 8] |= 1 << c % 8
    b += bytes(4096); schnitt = r.randrange(1, len(b)); k = N.stuecke_aus_bits(iter((bytes(b[:schnitt]), bytes(b[schnitt:]))), cluster, anzahl, daten, ST)
    soll = {0} | {c * cluster // ST for c in belegt} | set(range(anzahl * cluster // ST, len(k)))
    ok(len(k) == -(-daten // ST) and {i for i, x in enumerate(k) if x} == soll, f"Cluster {cluster}: 4 belegte Cluster in {len(k)} Stücken gefunden, das Ende gilt als belegt")
ok("kurz" in unklar(lambda: N.stuecke_aus_bits(iter((bytes(100),)), 4096, 1 << 20, 1 << 32, ST)), "Tabelle zu kurz: Unklar")
ok(N._laeufe(bytes.fromhex("21100010 110130 1101d0 00")) == [(4096, 16), (4144, 1), (4096, 1)] and all(unklar(lambda: N._laeufe(bytes.fromhex(x))) for x in ("0110", "21", "9101", "2110")), "Läufe lesen (auch rückwärts); Löcher und Bruchstücke: Unklar")
ok(all(unklar(lambda: N.bootsektor(b)) for b in (b"", bytes(512), b"\xeb\x52\x90NTFS    " + bytes(499), b"\xeb\x52\x90EXFAT   " + bytes(499) + b"\x55\xaa")), "kein NTFS oder kaputter Bootsektor: Unklar")

W = {w: shutil.which(w, path=os.environ.get("PATH", "") + ":/usr/sbin:/sbin") for w in ("mkntfs", "ntfsinfo", "ntfscluster", "ntfscat", "ntfscp", "ntfsfallocate", "ntfstruncate", "ntfsfix")}
SHM = "/dev/shm"
if not all(W[w] for w in ("mkntfs", "ntfsinfo", "ntfscat", "ntfscp")) or not os.path.isdir(SHM) or shutil.disk_usage(SHM).free < 3 << 30:
    print("(NTFS-Werkzeuge oder /dev/shm fehlen – Prüfung mit echtem NTFS übersprungen)"); print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
TMP = os.path.join(SHM, f"tropfen-ntfs-{os.getpid()}"); os.makedirs(TMP)
def sh(*a, **k):
    x = subprocess.run([W[a[0]], *map(str, a[1:])], capture_output=True, timeout=600, **k)
    if x.returncode: raise RuntimeError(f"{a[0]}: {(x.stderr or x.stdout).decode(errors='replace')[-300:]}")
    return x.stdout

try:
    # ---------------------------------------------------------------- viele Arten von NTFS
    for groesse, cluster, bs in ((200 * MiB, 512, 512), (300 * MiB, 1024, 512), (1 << 30, 4096, 512), (1 << 30, 4096, 4096), (5 << 30, 65536, 512), (3 * TiB, 4096, 512), (20 * TiB, 8192, 4096)):
        p = os.path.join(TMP, "n.img")
        with open(p, "wb") as f: f.truncate(groesse)
        sh("mkntfs", "-Q", "-F", "-q", "-c", cluster, "-s", bs, "-p", 0, "-H", 16, "-S", 63, p)
        open(p + ".q", "wb").write(os.urandom(3 * MiB))
        for i in range(3): sh("ntfscp", "-f", p, p + ".q", f"/datei{i}")
        t = T.PosixTraeger(p, bs=bs, nur_lesen=True); k = N.belegung(t, t.size, ST); t.close()
        frei = int(re.search(rb"Free Clusters: (\d+)", sh("ntfsinfo", "-m", "-f", p))[1]) if b"Free Clusters" in sh("ntfsinfo", "-m", "-f", p) else None
        # Gegenprobe: jedes Stück, in dem auf der (vorher leeren) Platte etwas steht, muss belegt sein
        steht, fd, pos = set(), os.open(p, os.O_RDONLY), 0
        while True:
            try: a = os.lseek(fd, pos, os.SEEK_DATA)
            except OSError: break
            pos = os.lseek(fd, a, os.SEEK_HOLE); steht |= set(range(a // ST, (pos - 1) // ST + 1))
        os.close(fd)
        ok(all(k[i] for i in steht if i < len(k)) and len(k) == -(-groesse // ST) and k.count(1) <= len(steht) + 3 + (64 * MiB + groesse // 1000) // ST, f"{groesse / (1 << 30):.1f} GiB, Cluster {cluster}, Sektor {bs}: {k.count(1)} von {len(k)} Stücken belegt, jedes beschriebene ist dabei")
        os.remove(p); os.remove(p + ".q")

    # ---------------------------------------------------------------- eine 24-TB-Platte ganz umwandeln, hin und zurück
    for bs, cluster in ((512, 8192), (4096, 65536)):
        GROSS = 24_000_277_250_048; GROSS -= GROSS % 4096; p = os.path.join(TMP, "gross.img"); lay = K.aufteilung(GROSS, bs); fs = lay["daten"] * bs
        with open(p, "wb") as f: f.truncate(GROSS)
        sh("mkntfs", "-Q", "-F", "-q", "-L", "GROSS", "-c", cluster, "-s", bs, "-p", 0, "-H", 16, "-S", 63, p, fs // bs - 1)
        dateien = {}
        def datei(name, mib):
            d = os.urandom(mib * MiB + 12345); q = os.path.join(TMP, "q"); open(q, "wb").write(d); sh("ntfscp", "-f", p, q, "/" + name); os.remove(q); dateien[name] = hashlib.sha256(d).hexdigest()
        datei("vorne.bin", 20)
        hoch = bool(W["ntfsfallocate"] and W["ntfstruncate"])
        if hoch:                                              # Platz belegen, Datei dahinter schreiben, Platz wieder frei geben: so liegt sie weit hinten
            for name, bis in (("hinter-2-TiB.bin", 2 * TiB), ("hinter-16-TiB.bin", 14 * TiB)):
                open(os.path.join(TMP, "leer"), "wb").close(); sh("ntfscp", "-f", p, os.path.join(TMP, "leer"), "/platzhalter-" + name)
                sh("ntfsfallocate", "-f", "-l", bis, p, "/platzhalter-" + name); datei(name, 9)
            for name in ("hinter-2-TiB.bin", "hinter-16-TiB.bin"): sh("ntfstruncate", "-f", p, re.search(rb"Inode (\d+)", sh("ntfsinfo", "-f", "-F", "/platzhalter-" + name, p))[1].decode(), 0)
        vorher = subprocess.run([W["ntfsfix"], "-n", p], capture_output=True, text=True) if W["ntfsfix"] else None
        t = T.PosixTraeger(p, bs=bs); t0 = time.time(); karte = N.belegung(t, fs, ST); dt = time.time() - t0
        wo = sorted(i * ST / TiB for i, x in enumerate(karte) if x)
        ok(karte.count(1) < 60 and (not hoch or any(2 < x < 4 for x in wo) and any(16 < x < 20 for x in wo)), f"24 TB, Sektor {bs}, Cluster {cluster}: Belegung in {dt:.1f} s gelesen, {karte.count(1)} von {len(karte)} Stücken belegt, auch bei {', '.join(f'{x:.1f}' for x in sorted({round(x, 1) for x in wo}))} TiB")
        lw, wh = V.Laufwerk.anlegen(t, "Gross", [("bund", BUND, "x")], "verschluesseln", {"art": "partition", "fs": "NTFS"}, kdf=KDF, karte=karte, gruendlich=False)
        t0, schritte = time.time(), 0
        while lw.schritt(): schritte += 1
        ok(lw.kopf["zustand"] == "fertig" and lw.kopf["v"] == 3, f"… ganz verschlüsselt in {schritte} Schritten und {time.time() - t0:.1f} s")
        ok(t.read(0, 4096)[3:11] != b"NTFS    " and not any(h in open(p, "rb").read(64) for h in (b"NTFS",)), "… der Anfang ist kein NTFS mehr"); t.close()
        t = T.PosixTraeger(p, bs=bs); lw = V.Laufwerk(t); ok(lw.entsperren(wh), "… mit dem Wiederherstellungsschlüssel geöffnet")
        class Sicht(T.Traeger):                               # so sieht Windows das Laufwerk
            def __init__(self): self.bs, self.size, self.name = bs, fs, "Sicht"
            def _read(self, off, n): return lw.lesen(lay["pad"] + off // bs, n // bs)
        ok(N.belegung(Sicht(), fs, ST) == karte, "… die Belegung ist durch Tropfen hindurch dieselbe")
        lw.karte_aufnehmen(); lw.entschluesseln_starten(N.belegung(Sicht(), fs, ST))
        while lw.schritt(): pass
        ok(lw.kopf["zustand"] == "klar", "… wieder ganz entschlüsselt"); lw.verwaltung_loeschen(); t.close()
        nachher = subprocess.run([W["ntfsfix"], "-n", p], capture_output=True, text=True) if W["ntfsfix"] else None
        gut = {n: hashlib.sha256(sh("ntfscat", "-f", p, "/" + n)).hexdigest() == h for n, h in dateien.items()}
        ok(all(gut.values()) and (vorher is None or (vorher.stdout, vorher.stderr) == (nachher.stdout, nachher.stderr) and "$MFTMirr completed successfully" in nachher.stdout), f"… alle Dateien sind heil ({', '.join(gut)}) und das Dateisystem auch")
        os.remove(p)
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
