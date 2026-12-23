"""3.9.7: sehr große Laufwerke (22 TB, wie die größten Festplatten zu Hause) – alles jenseits von 2 TiB und 16 TiB, wo 32-Bit-Zahlen
   überlaufen würden. Der Datenträger ist nachgemacht: Er merkt sich nur, was wirklich geschrieben wurde, und zählt mit.
   Geprüft: Anlegen, Umwandeln an den Übergängen, Stromausfall dort, Rückwandlung, das Ende, die Platte über iSCSI (qemu-io)."""
import os, random, shutil, struct, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from tropfen.core.keys import parse_extra
from tropfen.laufwerk import iscsi as I, kopf as K, traeger as T, volume as V
KDF = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}
BUND = {"s1_master": "Ox4#Pk9!Lm", "s2_master": "Qz7$Wr2@Vn", "s3_master": "Yt5%Hb8&Jc", "extra": parse_extra("Zusatz-Gf3?Kd6")}
MiB, TiB = 1 << 20, 1 << 40
GROSS = 22_000_969_973_760                                    # eine Platte mit „22 TB“: 42 970 644 480 Sektoren zu 512 Byte
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c

class Loch(T.Traeger):
    """Merkt sich nur geschriebene 64-KiB-Stücke; alles andere ist das „alte“ Muster der Platte (aus der Stelle berechnet)."""
    S = 1 << 16
    def __init__(self, size, bs): self.size, self.bs, self.name, self.d, self.bis = size - size % bs, bs, "Loch", {}, None
    def alt(self, i): return struct.pack("<Q", i * 0x9E3779B97F4A7C15 & (1 << 64) - 1) * (self.S // 8)
    def _read(self, off, n):
        out = bytearray()
        while n:
            i, a = divmod(off, self.S); k = min(n, self.S - a); out += (self.d.get(i) or self.alt(i))[a:a + k]; off += k; n -= k
        return bytes(out)
    def _write(self, off, data):
        mv = memoryview(data)
        while len(mv):
            if self.bis is not None:                          # Stromausfall nach so vielen Stücken
                if self.bis <= 0: raise KeyboardInterrupt("Strom weg")
                self.bis -= 1
            i, a = divmod(off, self.S); k = min(len(mv), self.S - a); s = bytearray(self.d.get(i) or self.alt(i)); s[a:a + k] = mv[:k]; self.d[i] = bytes(s); off += k; mv = mv[k:]

for bs in (512, 4096):
    t = Loch(GROSS, bs); lay = K.aufteilung(t.size, bs); d = lay["daten"]; je = K.CHUNK // bs
    lw, wh = V.Laufwerk.anlegen(t, "Groß", [("bund", BUND, "x")], "verschluesseln", {"art": "partition"}, kdf=KDF)
    ok(lw.virt_sektoren == d + 2 * lay["pad"] and min(t.d) * t.S >= t.size - K.META - t.S, f"{bs}: angelegt, geschrieben wird nur in die letzten 32 MiB ({len(t.d)} Stücke)")
    kopf = lw.lesen(0, lay["pad"]); ende = lw.lesen(lw.virt_sektoren - lay["pad"], lay["pad"])
    h = kopf[bs:bs + 92]; cur, back, first, last = struct.unpack_from("<QQQQ", h, 24); a, b = struct.unpack_from("<QQ", kopf, 2 * bs + 32)
    ok((cur, back, a, b) == (1, lw.virt_sektoren - 1, lay["pad"], lay["pad"] + d - 1) and ende[-bs:][:8] == b"EFI PART" and struct.unpack_from("<I", kopf, 446 + 12)[0] == 0xFFFFFFFF or
       (cur, back, a, b) == (1, lw.virt_sektoren - 1, lay["pad"], lay["pad"] + d - 1) and bs == 4096, f"{bs}: GPT der Tropfen-Platte reicht bis zum Ende (Sektor {b})")
    # wichtige Stellen (Sektoren im Datenbereich): 2^31, 2^32 (2 TiB bzw. 16 TiB), 4 TiB, 16 TiB, das Ende
    stellen = sorted({s for s in (0, (1 << 31) - 5, (1 << 32) - 3, (4 * TiB) // bs + 7, (16 * TiB) // bs - 1, (1 << 35) - 2, d - 9) if 0 <= s <= d - 9})
    original = {s: t.read(s * bs, 9 * bs) for s in stellen}
    ok(all(lw.lesen(lay["pad"] + s, 9) == original[s] for s in stellen), f"{bs}: vor dem Umwandeln überall der alte Inhalt")
    def springen(g):
        """So tun, als sei bis g schon alles umgewandelt (22 TB wirklich umzuwandeln dauerte Tage)"""
        with lw._cv: lw.grenze = g
        lw._journal_schreiben(None)
    for s in stellen[1:]:
        g = max(0, s - s % je - je); springen(g); fest = {}
        for p in (g + 3, s + 2): lw.schreiben(lay["pad"] + p, os.urandom(3 * bs)); fest[p] = lw.lesen(lay["pad"] + p, 3)
        vorher = lw.lesen(lay["pad"] + s, 9) if s >= g else None
        while lw.grenze < min(d, s + 9) and lw.wandelt: lw.schritt()
        roh = t.read(s * bs, 9 * bs)
        ok(lw.lesen(lay["pad"] + s, 9) == vorher and all(lw.lesen(lay["pad"] + p, 3) == x for p, x in fest.items()) and roh != vorher and lw.xts.decrypt(roh, s) == vorher,
           f"{bs}: umgewandelt über {s * bs / TiB:.3f} TiB hinweg – gleicher Inhalt, auf der Platte Geheimtext mit der richtigen Sektornummer")
    ok(lw.kopf["zustand"] == "fertig" and lw.grenze == d, f"{bs}: am Ende angekommen, alles verschlüsselt")
    neu = V.Laufwerk(t); ok(neu.entsperren(BUND) and neu.lesen(lay["pad"] + d - 9, 9) == lw.lesen(lay["pad"] + d - 9, 9), f"{bs}: neu geöffnet, das Ende ist lesbar")
    # Stromausfall mitten in einem Schritt, jenseits von 2^32 Sektoren
    s = (1 << 32) + 12345 if bs == 512 else (17 * TiB) // bs; s -= s % je; r = random.Random(bs)
    for z in range(6):
        t2 = Loch(GROSS, bs); lw2, _ = V.Laufwerk.anlegen(t2, "Aus", [("bund", BUND, "x")], "verschluesseln", kdf=KDF)
        with lw2._cv: lw2.grenze = s
        lw2._journal_schreiben(None); soll = t2.read(s * bs, K.CHUNK); t2.bis = r.randrange(1, 2 * K.CHUNK // t2.S + 8)
        try: lw2.schritt(); fertig = True
        except KeyboardInterrupt: fertig = False
        t2.bis = None; lw3 = V.Laufwerk(t2); auf = lw3.entsperren(BUND)
        if not (auf and lw3.lesen(lay["pad"] + s, je) == soll and lw3.grenze in (s, s + je)): ok(False, f"{bs}: Stromausfall {z}: Daten falsch"); break
    else: ok(True, f"{bs}: sechsmal Strom weg mitten im Schritt bei {s * bs / TiB:.1f} TiB: nach dem Entsperren ist alles richtig")
    # Rückwandlung („Tropfen entfernen“) von hinten
    lw.entschluesseln_starten(); inhalt = lw.lesen(lay["pad"] + d - je - 5, 9)
    lw.schritt(); lw.schritt()
    ok(lw.lesen(lay["pad"] + d - je - 5, 9) == inhalt and t.read((d - je - 5) * bs, 9 * bs) == inhalt and lw.grenze == d - 2 * je, f"{bs}: Rückwandlung vom Ende her: wieder Klartext, gleicher Inhalt")

# ---------------------------------------------------------------- über iSCSI, wie Windows es benutzt
if not shutil.which("qemu-io"): print("(qemu-io fehlt – iSCSI übersprungen)")
else:
    for bs in (512, 4096):
        t = Loch(GROSS, bs); lw, _ = V.Laufwerk.anlegen(t, "iSCSI", [("bund", BUND, "x")], kdf=KDF)
        z = I.Ziel(lw, "iqn.2026-12.de.tropfen:gross", "tropfen", I.zufalls_geheimnis(), lw.kopf["uuid"]).start()
        url = f"iscsi://tropfen%{z.chap_geheimnis}@127.0.0.1:{z.port}/{z.iqn}/0"; g = lw.virt_sektoren * bs
        r = subprocess.run(["qemu-img", "info", "--output=json", url], capture_output=True, text=True, timeout=60)
        import json
        try: gr = json.loads(r.stdout)["virtual-size"]
        except (ValueError, KeyError): gr = r.stderr
        orte = [2 * TiB - 65536, 2 * TiB + 4096 * 50, 16 * TiB - 131072, 16 * TiB + 1048576, g - 262144]; befehle = []
        for i, o in enumerate(orte): befehle += ["-c", f"write -P {17 + i} {o} 128k"]
        befehle += ["-c", "flush"]
        for i, o in enumerate(orte): befehle += ["-c", f"read -P {17 + i} {o} 128k"]
        r = subprocess.run(["qemu-io", "-f", "raw", *befehle, url], capture_output=True, text=True, timeout=120); z.stop()
        ok(gr == g and r.returncode == 0 and "failed" not in r.stdout + r.stderr and r.stdout.count("read 131072/131072") == 5 and all(lw.lesen(o // bs, 1) == bytes([17 + i]) * bs for i, o in enumerate(orte)),
           f"{bs}: über iSCSI {gr} Byte, Schreiben und Lesen jenseits von 2 und 16 TiB {(r.stdout + r.stderr)[-200:] if r.returncode else ''}")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
