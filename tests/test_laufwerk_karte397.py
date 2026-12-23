"""3.9.7: Belegungskarte beim Umwandeln (volume.py, kopf.py Format 4) – leere Stücke werden übersprungen oder mit Zufall
   überschrieben, belegte und währenddessen beschriebene nie. Mit nachgemachtem Stromausfall an beliebiger Stelle: Alles, was noch
   nicht mit „flush“ gesichert war, kommt nur teilweise und in beliebiger Reihenfolge auf der Platte an (wie ein Schreibpuffer).
   Aufruf mit Zahl: so viele Stromausfälle (Standard 160)."""
import os, random, struct, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT)
from tropfen.core.keys import parse_extra
from tropfen.laufwerk import kopf as K, traeger as T, volume as V
KDF = {"a2": [1, 8, 1], "sc": [16, 8, 1]}
BUND = {"s1_master": "Ox4#Pk9!Lm", "s2_master": "Qz7$Wr2@Vn", "s3_master": "Yt5%Hb8&Jc", "extra": parse_extra("Zusatz-Gf3?Kd6")}
K.slot_pruefen = lambda s: ""                                 # winzige Schlüsselableitung: hier geht es um die Umwandlung, nicht um Passwörter
KiB, MiB = 1 << 10, 1 << 20
K.CHUNK, K.MIN_DATA = 64 * KiB, 1 * MiB                       # kleine Stücke: viele Übergänge in kurzer Zeit
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c

class Strom(Exception): pass

class Platte(T.Traeger):
    """Platte mit flüchtigem Schreibpuffer. aus(): Strom weg – von allem seit dem letzten flush kommt je 4-KiB-Block an oder nicht."""
    B = 4096
    def __init__(self, size, bs, daten): self.size, self.bs, self.name = size, bs, "Test"; self.fest, self.puffer, self.bis, self.schreibt = bytearray(daten).ljust(size, b"\0"), {}, None, 0; self.lock = threading.Lock()
    def _read(self, off, n):
        with self.lock:
            a, e = off // self.B, -(-(off + n) // self.B)
            return b"".join(self.puffer.get(i) or bytes(self.fest[i * self.B:(i + 1) * self.B]) for i in range(a, e))[off - a * self.B:][:n]
    def _write(self, off, data):
        with self.lock:
            if self.bis is not None:
                self.bis -= 1
                if self.bis < 0: raise Strom()
            self.schreibt += len(data); mv, p = memoryview(data), 0
            while p < len(data):
                i, a = divmod(off + p, self.B); k = min(self.B - a, len(data) - p)
                b = bytearray(self.puffer.get(i) or self.fest[i * self.B:(i + 1) * self.B]); b[a:a + k] = mv[p:p + k]; self.puffer[i] = bytes(b); p += k
    def flush(self):
        with self.lock:
            if self.bis is not None and self.bis < 0: raise Strom()
            for i, b in self.puffer.items(): self.fest[i * self.B:(i + 1) * self.B] = b
            self.puffer = {}
    def aus(self, rnd):
        for i, b in self.puffer.items():
            if rnd.random() < 0.5: self.fest[i * self.B:(i + 1) * self.B] = b
        self.puffer, self.bis = {}, None

def karte_wuerfeln(rnd, n, p=0):
    """Mal fast leer, mal fast voll, in Läufen (wie ein echtes Dateisystem); Anfang und Ende sind immer belegt."""
    p, k, wert = p or rnd.choice((0.03, 0.2, 0.5, 0.95)), bytearray(), 1
    while len(k) < n: k += bytes([wert]) * rnd.randrange(1, 12); wert = 1 if rnd.random() < p else 0
    k = k[:n]; k[0] = k[-1] = 1
    return k

class Soll:
    """Was in jedem 4-KiB-Block der Laufwerksdaten stehen darf: None = egal (leer), sonst die Menge erlaubter Inhalte."""
    def __init__(self, daten, karte, je): self.w = [({daten[i * 4096:(i + 1) * 4096]} if karte[i * 4096 // je] else None) for i in range(len(daten) // 4096)]; self.offen, self.lose = {}, {}
    def schreiben(self, i, b): self.offen.setdefault(i, []).append(b)
    def gesichert(self):
        for i, l in self.offen.items(): self.w[i] = {l[-1]}
        self.offen = {}
    def abgestuerzt(self):
        for i, l in self.offen.items():
            if self.w[i] is None: self.lose[i] = set(l)     # nie gesichert, vorher leer: darf fehlen …
            else: self.w[i] = self.w[i] | set(l)
        self.offen = {}
    def passt(self, lw):
        d = lw.lesen(lw.lay["pad"], len(self.w) * 4096 // lw.bs)
        for i, w in enumerate(self.w):
            b = d[i * 4096:(i + 1) * 4096]
            if i in self.offen: gut = b == self.offen[i][-1]
            else: gut = w is None or b in w
            if not gut: return False
        return True
    def lesen_festlegen(self, lw):
        """Nach dem Absturz: Was jetzt dasteht, gilt ab hier – auch, was nie gesichert war, aber angekommen ist (Windows hat es dann
           vielleicht schon wieder gelesen und verlässt sich darauf)."""
        d = lw.lesen(lw.lay["pad"], len(self.w) * 4096 // lw.bs)
        for i, w in enumerate(self.w):
            b = d[i * 4096:(i + 1) * 4096]
            if w is not None or b in self.lose.get(i, ()): self.w[i] = {b}
        self.lose = {}

# ---------------------------------------------------------------- Seiten der Karte
n = 3 * K.KSTUECKE + 77; r = random.Random(1); k = bytearray(r.getrandbits(1) for _ in range(n)); s = os.urandom(32)
seiten = [K.karte_seite(b"KENNUNG1", i, k[i * K.KSTUECKE:(i + 1) * K.KSTUECKE], s) for i in range(4)]
ok(b"".join(K.karte_lesen(b, b"KENNUNG1", i, s) for i, b in enumerate(seiten))[:n] == k and all(len(b) == 4096 for b in seiten), "Karte: schreiben und lesen über Seitengrenzen")
ok(all(x.count(1) == K.KSTUECKE for x in (K.karte_lesen(seiten[1], b"KENNUNG1", 2, s), K.karte_lesen(seiten[1], b"KENNUNG2", 1, s), K.karte_lesen(seiten[1], b"KENNUNG1", 1, os.urandom(32)),
   K.karte_lesen(seiten[1][:99] + b"x" + seiten[1][100:], b"KENNUNG1", 1, s), K.karte_lesen(bytes(4096), b"KENNUNG1", 1, s))), "falsche, fremde, veränderte oder leere Seite: dort gilt alles als belegt")
ok(K.OFF_KARTE >= K.OFF_JDATA + 16 * MiB and K.KARTE_ENDE <= K.META - K.HDR and (K.KARTE_ENDE - K.OFF_KARTE) // K.KSEITE * K.KSTUECKE * 16 * MiB >= 1 << 50, "Platz für Laufwerke bis 1 PiB, ohne Journal oder Kopf zu berühren")

# ---------------------------------------------------------------- ohne Störung
for bs in (512, 4096):
    rnd = random.Random(bs); D = 4 * MiB + 5 * 4096; alt = rnd.randbytes(D); je = K.CHUNK; n = -(-D // je); karte = karte_wuerfeln(rnd, n, 0.4)
    for gr in (False, True):
        t = Platte(D + K.META, bs, alt); lw, wh = V.Laufwerk.anlegen(t, "K", [("bund", BUND, "x")], "verschluesseln", kdf=KDF, karte=bytes(karte), gruendlich=gr)
        ok(lw.kopf["v"] == 4 and lw.format == 3 and lw.karte == karte and t.fest[:D] == alt, f"{bs}, gründlich={gr}: angelegt, Karte sitzt, Daten unberührt")
        t.schreibt = 0; soll = Soll(alt, karte, je); letzter = -1.0; steigt = True
        while lw.schritt(): f = lw.fortschritt(); steigt &= f >= letzter; letzter = f
        belegt = karte.count(1)
        ok(lw.kopf["zustand"] == "fertig" and lw.kopf["v"] == 3 and "karte" not in lw.kopf and lw.karte is None and soll.passt(lw) and steigt and letzter == 1.0,
           f"{bs}, gründlich={gr}: fertig ({belegt} von {n} Stücken belegt), jeder belegte Inhalt da, Fortschritt steigt bis 100 %")
        klar = [i for i in range(n) if bytes(t.fest[i * je:min(D, (i + 1) * je)]) == alt[i * je:(i + 1) * je]]
        ok(klar == ([] if gr else [i for i in range(n) if not karte[i]]) and t.schreibt < (2 * belegt + (n - belegt if gr else 0)) * je + 40 * n * KiB,
           f"{bs}, gründlich={gr}: " + ("auch in leeren Stücken steht nichts Altes mehr" if gr else "leere Stücke übersprungen") + f", geschrieben {t.schreibt / D:.2f}-mal die Größe")
        neu = V.Laufwerk(t); ok(neu.entsperren(BUND) and neu.format == 3 and soll.passt(neu), f"{bs}: neu geöffnet, alles da")
        # zurück: Karte aus dem Dateisystem (hier: die alte) und was seit „karte_aufnehmen“ geschrieben wurde
        neu.karte_aufnehmen(); frei = [i for i in range(1, n - 1) if not karte[i]]; w = rnd.randbytes(8192); wo = frei[len(frei) // 2]
        neu.schreiben(neu.lay["pad"] + wo * je // bs, w); neu.entschluesseln_starten(bytes(karte)); t.schreibt = 0
        for i in (0, 1): soll.schreiben(wo * je // 4096 + i, w[i * 4096:(i + 1) * 4096])
        ok(neu.kopf["v"] == 4 and neu.karte[wo] == 1 and soll.passt(neu), f"{bs}: Rückwandlung beginnt, das eben beschriebene leere Stück zählt mit")
        while neu.schritt(neu.erster_schritt): pass
        ok(neu.grenze == neu.erster_schritt and soll.passt(neu), f"{bs}: bis auf den Anfang zurückgewandelt"); neu.schritt()
        soll.gesichert(); ok(neu.kopf["zustand"] == "klar" and soll.passt(neu) and all(w is None or bytes(t._read(i * 4096, 4096)) in w for i, w in enumerate(soll.w)) and t.schreibt < 3 * D, f"{bs}: wieder Klartext auf der Platte, leere Stücke nicht angefasst")

# ---------------------------------------------------------------- Stromausfälle
N = int(sys.argv[1]) if len(sys.argv) > 1 else 160; gut, ausfaelle, t0 = 0, 0, time.time()
for lauf in range(N):
    rnd = random.Random(1000 + lauf); bs = rnd.choice((512, 4096)); D = rnd.choice((1 * MiB, 1536 * KiB, 2 * MiB + 3 * 4096)); alt = rnd.randbytes(D); je = K.CHUNK; n = -(-D // je)
    karte = karte_wuerfeln(rnd, n); zurueck = rnd.random() < 0.4; gr = rnd.random() < 0.5; t = Platte(D + K.META, bs, alt); soll = Soll(alt, karte, je)
    lw, _ = V.Laufwerk.anlegen(t, "K", [("bund", BUND, "x")], "verschluesseln", kdf=KDF, karte=bytes(karte), gruendlich=gr); soll_gut = True
    if zurueck:                                               # erst ganz verschlüsseln, dann zurück
        while lw.schritt(): pass
        lw.karte_aufnehmen(); lw.entschluesseln_starten(bytes(karte))
    for ausfall in range(4):
        t.bis = rnd.randrange(1, 60)
        try:
            while lw.wandelt:
                for _ in range(rnd.randrange(0, 4)):          # Windows schreibt dazwischen: belegt oder leer, vor und hinter der Grenze
                    i = rnd.randrange(D // 4096); m = min(rnd.randrange(1, 5), D // 4096 - i); b = rnd.randbytes(m * 4096)
                    for q in range(m): soll.schreiben(i + q, b[q * 4096:(q + 1) * 4096])
                    lw.schreiben(lw.lay["pad"] + i * 4096 // bs, b)
                    if rnd.random() < 0.3: lw.flush(); soll.gesichert()
                if rnd.random() < 0.8: lw.schritt()
            t.bis = None; soll_gut &= soll.passt(lw); break
        except Strom:
            ausfaelle += 1; t.aus(rnd); soll.abgestuerzt(); lw = V.Laufwerk(t)
            if not lw.entsperren(BUND) or not soll.passt(lw): soll_gut = False; break
            soll.lesen_festlegen(lw)
    else:
        t.bis = None
        while lw.schritt(): pass
        soll_gut &= soll.passt(lw) and not lw.wandelt
    if soll_gut: gut += 1
    else: print(f"   Lauf {lauf}: bs {bs}, gründlich {gr}, zurück {zurueck}, Karte {karte.hex()}")
ok(gut == N and ausfaelle > N, f"{ausfaelle} Stromausfälle in {N} Umwandlungen (hin und zurück, mit gleichzeitigem Schreiben): nie ist etwas verloren ({time.time() - t0:.0f} s)")

# ---------------------------------------------------------------- mehrere Fäden schreiben und lesen gleichzeitig
for gr in (False, True):
    rnd = random.Random(7); bs, D = 512, 6 * MiB; alt = rnd.randbytes(D); je = K.CHUNK; n = D // je; karte = karte_wuerfeln(rnd, n)
    t = Platte(D + K.META, bs, alt); lw, _ = V.Laufwerk.anlegen(t, "F", [("bund", BUND, "x")], "verschluesseln", kdf=KDF, karte=bytes(karte), gruendlich=gr)
    fehler, stand, ende = [], {}, threading.Event()
    def schreiber(nr):
        r = random.Random(nr); meine = [i for i in range(D // 4096) if i % 4 == nr]
        try:
            while not ende.is_set():
                i = r.choice(meine); b = r.randbytes(4096); lw.schreiben(lw.lay["pad"] + i * 8, b); stand[i] = b
                j = r.choice(meine)
                if j in stand and lw.lesen(lw.lay["pad"] + j * 8, 8) != stand[j]: fehler.append(j)
        except Exception as ex: fehler.append(repr(ex))
    f = [threading.Thread(target=schreiber, args=(i,)) for i in range(4)]; [x.start() for x in f]
    while lw.schritt(): time.sleep(0.001)
    ende.set(); [x.join() for x in f]
    voll = lw.lesen(lw.lay["pad"], D // bs); heil = all(voll[i * 4096:(i + 1) * 4096] == (stand.get(i) or alt[i * 4096:(i + 1) * 4096]) for i in range(D // 4096) if i in stand or karte[i * 4096 // je])
    ok(not fehler and heil and lw.kopf["zustand"] == "fertig" and len(stand) > 50, f"gründlich={gr}: vier Fäden schreiben und lesen während der Umwandlung ({len(stand)} Stellen), alles richtig")

# genau in dem Augenblick, in dem ein leeres Stück drankommt, schreibt Windows hinein: Das Stück ist dann nicht mehr leer
for zurueck in (False, True):
    D = 2 * MiB; alt = os.urandom(D); je = K.CHUNK; karte = bytearray(32); karte[0] = karte[31] = 1; t = Platte(D + K.META, 512, alt)
    lw, _ = V.Laufwerk.anlegen(t, "G", [("bund", BUND, "x")], "verschluesseln", kdf=KDF, karte=bytes(karte), gruendlich=False)
    if zurueck:
        while lw.schritt(): pass
        lw.karte_aufnehmen(); lw.entschluesseln_starten(bytes(karte))
    lw.schritt(); wo, neu, echt, drin = 10, os.urandom(4096), lw._belegen, threading.Event()
    def spaet(*a):                                            # der Schreiber ist angemeldet, die Umwandlung will das Stück schon haben
        drin.set(); bis = time.time() + 5
        while lw._busy is None and time.time() < bis: time.sleep(0.001)
        echt(*a)
    lw._belegen = spaet; f = threading.Thread(target=lw.schreiben, args=(lw.lay["pad"] + wo * je // 512, neu)); f.start(); drin.wait(5)
    lw.schritt(); f.join(); lw._belegen = echt
    while lw.schritt(): pass
    ok(lw.lesen(lw.lay["pad"] + wo * je // 512, 8) == neu, f"{'Entschlüsseln' if zurueck else 'Verschlüsseln'}: Schreiben in ein leeres Stück, das gerade übersprungen werden soll – die Daten bleiben")

# verrechnet (übertakteter Prozessor, kaputter Speicher): fällt bei der Gegenprobe auf, bevor etwas überschrieben ist
D = 1 * MiB; alt = os.urandom(D); t = Platte(D + K.META, 512, alt); lw, _ = V.Laufwerk.anlegen(t, "V", [("bund", BUND, "x")], "verschluesseln", kdf=KDF); lw.schritt()
stand, echt = bytes(t.fest), lw.xts.encrypt; lw.xts.encrypt = lambda d, s: (lambda b: b[:777] + bytes([b[777] ^ 4]) + b[778:])(echt(d, s))
try: lw.schritt(); gemerkt = ""
except K.KopfFehler as x: gemerkt = str(x)
lw.xts.encrypt = echt; ok("verrechnet" in gemerkt and bytes(t.fest) == stand and lw._busy is None and lw.lesen(lw.lay["pad"], D // 512) == alt, "verrechnet: angehalten, nichts verändert")
while lw.schritt(): pass
ok(lw.lesen(lw.lay["pad"], D // 512) == alt and lw.kopf["zustand"] == "fertig", "… danach geht es normal weiter")

# ---------------------------------------------------------------- Fassungen
t = Platte(2 * MiB + K.META, 512, os.urandom(2 * MiB)); lw, _ = V.Laufwerk.anlegen(t, "A", [("bund", BUND, "x")], "verschluesseln", kdf=KDF, karte=bytes([1] * 32))
b = K.kopf_bytes(lw.kopf, lw.master)
ok(struct.unpack_from("<H", b, 16)[0] == 4 and lw.kopf["v_fertig"] == 3, "während der Umwandlung steht Format 4 im Kopf: ältere Fassungen fassen das Laufwerk nicht an")
# begonnen mit der Fassung von gestern (Format 3 im Kopf, Journal ohne „art“, Klartext für die Stelle im Journal verschlüsselt), Strom weg im offenen Schritt
for vor in (True, False):
    D = 1 * MiB; alt = os.urandom(D); t = Platte(D + K.META, 512, alt); lw, _ = V.Laufwerk.anlegen(t, "A", [("bund", BUND, "x")], "verschluesseln", kdf=KDF)
    lw.kopf.pop("v_fertig"); lw.kopf["v"] = 3; lw._kopf_schreiben(); je = lw.stueck
    if vor: lw.schritt(); lw.kopf.pop("v_fertig"); lw.kopf["v"] = 3; lw._kopf_schreiben(); cs = lw.grenze
    else:
        while lw.schritt(): pass
        lw.entschluesseln_starten(); lw.kopf.pop("v_fertig"); lw.kopf["v"] = 3; lw._kopf_schreiben(); cs = lw.grenze - je
    raw = t.read(cs * 512, je * 512); plain = raw if vor else lw.xts.decrypt(raw, cs); jpos = lw.meta_off + K.OFF_JDATA
    t.write(jpos, lw.xts.encrypt(plain, jpos // 512)); lw._journal_schreiben({"start": cs, "anzahl": je, "mac": K.daten_mac(lw.master, plain)})
    t.write(cs * 512, os.urandom(20000 // 512 * 512)); t.flush()
    neu = V.Laufwerk(t); ok(neu.entsperren(BUND) and neu.format == 3 and neu.lesen(neu.lay["pad"], D // 512) == alt, f"{'Verschlüsseln' if vor else 'Entschlüsseln'}, mit der vorigen Fassung begonnen: der offene Schritt wird richtig wiederholt")
    neu.schritt(); ok(neu.kopf["v"] == 4, "… und ab dem nächsten Schritt gilt Format 4")
    while neu.schritt(): pass
    ok(neu.kopf["v"] == 3 and neu.lesen(neu.lay["pad"], D // 512) == alt, "… bis zum Ende, alle Daten da")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
