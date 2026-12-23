"""3.9.7: Umwandeln, wenn etwas dazwischenkommt (volume.py): die Festplatte hat unlesbare Stellen, sie nimmt eine Weile nichts an (Wackelkontakt),
   man überlegt es sich mitten im Verschlüsseln anders („Tropfen entfernen“) – einzeln und alles durcheinander, mit Stromausfällen und
   gleichzeitigem Schreiben. Nie darf still etwas Falsches dastehen, und das Laufwerk muss danach immer zu Ende umwandelbar sein.
   Aufruf mit Zahl: so viele Durchläufe (Standard 250), zweite Zahl: ab welchem."""
import os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path[:0] = [ROOT, HERE]
from laufwerk_sim import B, BUND, K, KDF, KiB, MiB, Platte, Soll, Strom, bloecke, karte_wuerfeln, unbekannt
from tropfen.laufwerk import volume as V
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c

def neu(D, bs=512, karte=None, gr=True, saat=1):
    alt = random.Random(saat).randbytes(D); t = Platte(D + K.META, bs, alt)
    return alt, t, V.Laufwerk.anlegen(t, "S", [("bund", BUND, "x")], "verschluesseln", kdf=KDF, karte=karte and bytes(karte), gruendlich=gr)[0]

# ---------------------------------------------------------------- unlesbare Stellen
for bs in (512, 4096):
    for gr in (False, True):
        D = 2 * MiB; je = K.CHUNK // B; karte = bytearray(D // K.CHUNK); karte[0] = karte[-1] = 1
        for i in (3, 4, 9, 20): karte[i] = 1
        alt, t, lw = neu(D, bs, karte, gr); soll = Soll(alt, karte, K.CHUNK)
        belegt, leer = {3 * je + 1, 3 * je + 2, 9 * je, 20 * je + 15}, {6 * je + 5, 30 * je + 1}; t.defekt = belegt | leer
        while lw.schritt(): pass
        b = bloecke(lw, D // B)
        ok(lw.kopf["zustand"] == "fertig" and soll.passt(lw) and {i for i in range(D // B) if b[i] is None} == t.defekt == (belegt if gr else belegt | leer) and lw.stat["unlesbar"] == 4 * B,
           f"{bs}, gründlich={gr}: 4 unlesbare Stellen halten nichts auf, alles andere ist da, dort kommt weiter ein Lesefehler" + (" (leere Stücke sind durch das Überschreiben wieder heil)" if gr else ""))
        ok(lw.kopf["v"] == 5 and lw.format == 3 and K.kopf_bytes(lw.kopf, lw.master)[16] == 5 and sum(k for _a, k, _w in lw.kopf["stellen"]) * bs == 4 * B, f"{bs}: die Stellen stehen im Kopf (Format 5: ältere Fassungen fassen das Laufwerk nicht an)")
        t.defekt.discard(20 * je + 15); w = V.Laufwerk(t); w.entsperren(BUND)
        ok(w.lesen(w.lay["pad"] + (20 * je + 15) * B // bs, B // bs) == alt[(20 * je + 15) * B:][:B], f"{bs}: gibt die Platte eine Stelle später doch noch her, steht dort das Richtige"); t.defekt.add(20 * je + 15)
        x = os.urandom(B); lw.schreiben(lw.lay["pad"] + 9 * je * B // bs, x); lw.flush(); w = V.Laufwerk(t); w.entsperren(BUND)
        ok(w.lesen(w.lay["pad"] + 9 * je * B // bs, B // bs) == x and t._read(9 * je * B, B) != x and len(w.kopf["stellen"]) == 2, f"{bs}: neu beschrieben ist die Stelle wieder heil und verschlüsselt")
        w.karte_aufnehmen(); w.entschluesseln_starten(bytes(karte))
        while w.schritt(): pass
        soll.jetzt[9 * je] = {x}; ok(w.kopf["zustand"] == "klar" and soll.passt(w) and t.defekt >= {3 * je + 1, 3 * je + 2, 20 * je + 15}, f"{bs}: auch der Rückweg kommt daran vorbei")
alt, t, lw = neu(1 * MiB); t.defekt = {17, 40}
while lw.grenze < lw.lay["daten"]: lw.schritt()
drin = len(lw.kopf["stellen"]); t.defekt = {40}              # der Wackelkontakt ist inzwischen weg, die andere Stelle ist wirklich hin
while lw.schritt(): pass
ok(drin == 2 and lw.kopf["stellen"] == [[320, 8, 0]] and lw.kopf["zustand"] == "fertig" and lw.lesen(lw.lay["pad"] + 136, 8) == alt[17 * B:][:B] != t._read(17 * B, B), "ganz am Ende noch ein Versuch: Was jetzt lesbar ist, wird doch noch verschlüsselt")
alt, t, w = neu(1 * MiB); t.defekt = {16, 17, 18, 40, 41, 42}
while w.grenze < w.lay["daten"]: w.schritt()
t.defekt = {17, 40}; fertig = [*iter(w.schritt, False)]
ok(w.kopf["stellen"] == [[136, 8, 0], [320, 8, 0]] and w.kopf["zustand"] == "fertig" and [i for i, b in enumerate(bloecke(w, MiB // B)) if b != alt[i * B:(i + 1) * B]] == [17, 40], "… auch wenn von mehreren Blöcken nebeneinander nur einzelne wieder gehen")
lw.schreiben(lw.lay["pad"] + 320, bytes(B)); ok("stellen" not in lw.kopf and lw.kopf["v"] == 3 and "v_fertig" not in lw.kopf, "alle Stellen neu beschrieben: wieder ganz normales Format 3")
alt, t, lw = neu(1 * MiB); lw.schritt(); t.defekt = set(range(20, 30)); stand = bytes(t.fest)
try: lw.schritt(); weiter = True
except OSError: weiter = False
ok(not weiter and lw._haengt is None and bytes(t.fest) == stand and lw.grenze == lw.stueck, "zu viel unlesbar (die Platte fällt aus): angehalten, nichts verändert")
t.defekt = set()
while lw.schritt(): pass
ok(lw.lesen(lw.lay["pad"], 2048) == alt, "… geht sie wieder, läuft es weiter, alles da")

# ---------------------------------------------------------------- die Platte nimmt eine Weile nichts an
for ab in range(8):                                          # bei jedem einzelnen Zugriff eines Schritts: Journal-Daten, flush, Eintrag, flush, Stück, flush, Vermerk, flush
    alt, t, lw = neu(1 * MiB, saat=ab); lw.schritt(); cs = lw.grenze; t.streik(ab, 1)
    try: lw.schritt(); fehler = False
    except OSError: fehler = True
    pos, wert = lw.lay["pad"] + cs, os.urandom(B)
    def geht(f):
        try: return f()
        except OSError: return None
    gelesen, geschrieben = geht(lambda: lw.lesen(pos, 8)), geht(lambda: lw.schreiben(pos, wert) or True)
    rest = lw.lesen(lw.lay["pad"], cs) == alt[:cs * 512] and lw.lesen(pos + lw.stueck, 64) == alt[(cs + lw.stueck) * 512:][:64 * 512]
    lw.flush(); w = V.Laufwerk(t); w.entsperren(BUND)         # Kabel ab, neu entsperrt
    da = w.lesen(pos, 8); soll = wert if geschrieben else alt[cs * 512:][:B]
    gut = fehler and gelesen in (None, alt[cs * 512:][:B]) and rest and da == soll
    while lw.schritt(): pass                                  # … oder einfach „Umwandlung fortsetzen“
    ganz = bytearray(alt); ganz[cs * 512:cs * 512 + B] = soll
    ok(gut and lw.lesen(lw.lay["pad"], 2048) == ganz and lw.kopf["zustand"] == "fertig",
       f"Aussetzer beim {ab + 1}. Zugriff: " + ("Bereich wartet" if gelesen is None else "Bereich geht weiter") + ", nie etwas Falsches gelesen, danach fertig")
alt, t, lw = neu(1 * MiB); lw.schritt(); t.streik(4, 1)
try: lw.schritt()
except OSError: pass
t.streik(0, 10 ** 9); w = V.Laufwerk(t); w.entsperren(BUND)
ok(w.offen and w._haengt and w.lesen(w.lay["pad"], w.grenze) == alt[:w.grenze * 512] and w.lesen(w.lay["pad"] + w.grenze + w.stueck, 64) == alt[(w.grenze + w.stueck) * 512:][:64 * 512],
   "die Platte nimmt gar nichts mehr an: Das Laufwerk geht trotzdem auf, alles außer diesem Stück ist lesbar (Daten retten)")

# zwei Stromausfälle hintereinander, beide beim Schreiben des Kopfes: Danach gilt der neueste Stand, nie einer von davor
gut = 0
for saat in range(60):
    rnd = random.Random(saat); alt, t, lw = neu(1 * MiB, saat=saat); lang = lambda w: w + rnd.randbytes(5000).hex()       # über mehrere 4-KiB-Blöcke
    lw.kopf_setzen(ordner=lang("eins")); t.bis = 1
    try: lw.kopf_setzen(ordner=lang("zwei"))                        # eine der beiden Kopien ist schon neu, dann ist der Strom weg
    except Strom: pass
    t.aus(rnd); lw = V.Laufwerk(t); lw.entsperren(BUND); erst = lw.kopf["ordner"][:4]
    def weg(): raise Strom()
    t.flush = weg
    try: lw.kopf_setzen(ordner=lang("drei"))                       # die nächste Kopie kommt nur zum Teil auf der Platte an
    except Strom: pass
    del t.flush; t.aus(rnd); lw = V.Laufwerk(t); gut += lw.entsperren(BUND) and erst == "zwei" and lw.kopf["ordner"][:4] in ("zwei", "drei")
ok(gut == 60, f"zwei Stromausfälle hintereinander beim Schreiben des Kopfes: nie zurück auf einen alten Stand ({gut} von 60)")

# ---------------------------------------------------------------- Strom weg, und die Platte hat danach auch Kaputtes in der Verwaltung
def oeffnen(t):
    w = V.Laufwerk(t); assert w.entsperren(BUND); return w
def fertig(w):
    while w.schritt(): pass
    return w
alles = lambda w: w.lesen(w.lay["pad"], w.lay["daten"])
for vor in (True, False):
    wie = "Verschlüsseln" if vor else "Entschlüsseln"
    def mitten(schritte=3, **kw):
        alt, t, lw = neu(1 * MiB, **kw)
        if not vor: fertig(lw).entschluesseln_starten()
        for _ in range(schritte): lw.schritt()
        return alt, t, lw
    for was in ("unlesbar", "zerrissen"):
        alt, t, lw = mitten(); g, platz = lw.grenze, lw._jslot((lw.jseq + 1) % 2)      # dort wird gerade geschrieben (der nächste Eintrag), da fällt der Strom aus
        if was == "unlesbar": t.defekt.add(platz // B)
        else: t.fest[platz + 100:platz + 2000] = os.urandom(1900)
        w = oeffnen(t); ok(w.grenze == g and alles(w) == alt and alles(fertig(w)) == alt and platz // B not in t.defekt, f"{wie}: Journal-Platz {was} (Strom weg beim Schreiben): geht auf, alles da, läuft zu Ende")
    alt, t, lw = mitten(); t.streik(4, 1)                     # Eintrag steht, dann hängt es: Das Stück ist halb umgewandelt
    try: lw.schritt()
    except OSError: pass
    t.streik(0, 0); lw.flush(); cs, j = lw._haengt["start"], (t.size - K.META + K.OFF_JDATA) // B
    t.fest[(j + 3) * B:(j + 5) * B] = os.urandom(2 * B); t.defekt.add(j + 9)        # drei Blöcke des Journals sind weg, obwohl die Platte sie bestätigt hatte
    stand = bytes(t.fest); w = oeffnen(t); weg = {cs // 8 + 3, cs // 8 + 4, cs // 8 + 9}; b = bloecke(w, MiB // B)
    ok({i for i in range(MiB // B) if b[i] is None} == weg == unbekannt(w) and all(b[i] in (None, alt[i * B:(i + 1) * B]) for i in range(MiB // B)) and w.stat["unbekannt"] == 3 * B == w.unklar() and w._haengt is None,
       f"{wie}: 3 Blöcke des Journals verloren: geht trotzdem auf, nur genau diese 3 melden einen Lesefehler, alles andere ist da")
    ok(all(t.fest[i * B:(i + 1) * B] == stand[i * B:(i + 1) * B] for i in weg), f"{wie}: an den unklaren Stellen wurde nichts verändert")
    w = oeffnen(t); fertig(w); b = bloecke(w, MiB // B); ok(w.kopf["zustand"] == ("fertig" if vor else "klar") and [i for i in range(MiB // B) if b[i] != alt[i * B:(i + 1) * B]] == sorted(weg) and unbekannt(w) == weg, f"{wie}: … und läuft zu Ende")
    x = os.urandom(3 * B); i = min(weg)
    for q, z in enumerate(sorted(weg)): w.schreiben(w.lay["pad"] + z * 8, x[q * B:(q + 1) * B])
    ok("stellen" not in w.kopf and w.kopf["v"] == 3 and [w.lesen(w.lay["pad"] + z * 8, 8) for z in sorted(weg)] == [x[q * B:(q + 1) * B] for q in range(3)], f"{wie}: neu beschrieben sind sie wieder ganz normal")
    alt, t, lw = mitten(); t.streik(4, 1)
    try: lw.schritt()
    except OSError: pass
    t.streik(0, 0); lw.flush(); cs = lw._haengt["start"] // 8; t.fest[j * B:(j + 16) * B] = os.urandom(16 * B); w = oeffnen(t); b = bloecke(w, MiB // B)
    ok({i for i in range(MiB // B) if b[i] is None} == set(range(cs, cs + 16)) and all(b[i] in (None, alt[i * B:(i + 1) * B]) for i in range(MiB // B)), f"{wie}: das ganze Journal weg: nur dieses eine Stück ist gesperrt")
alt, t, lw = neu(1 * MiB, karte=b"\1" * 3 + bytes(12) + b"\1"); lw.schritt(); seite = (t.size - K.META + K.OFF_KARTE) // B; t.defekt.add(seite)
w = oeffnen(t); ok(w.karte == b"\1" * 16 and alles(fertig(w)) == alt, "Seite der Belegungskarte unlesbar: dann gilt alles als belegt")
for weg in ("alt", "kaputt", "unlesbar"):                     # eine der beiden Kopf-Kopien
    alt, t, lw = neu(1 * MiB); erste = t.size - K.META; davor = bytes(t.fest[erste:][:K.HDR]); fertig(lw)
    if weg == "unlesbar": t.defekt.add(erste // B)
    else: t.fest[erste:erste + K.HDR] = davor if weg == "alt" else os.urandom(K.HDR)
    w = oeffnen(t); t.fest[-K.HDR:] = bytes(K.HDR)            # später geht auch noch die andere kaputt
    w = oeffnen(t); ok(w.kopf["zustand"] == "fertig" and alles(w) == alt, f"eine Kopf-Kopie {weg}: beim Öffnen gibt es gleich wieder zwei gute")

# ---------------------------------------------------------------- Neues an unlesbaren Stellen, und mittendrin klemmt die Platte
for art in ("am Ende noch ein Versuch", "Entschlüsseln geht darüber", "Journal dafür weg"):
    gut = n = 0
    for ab in range(12):
        for saat in range(3):
            alt, t, lw = neu(1 * MiB, saat=saat); t.rnd = random.Random(saat); t.defekt = {17, 40}; n += 1
            while lw.grenze < lw.lay["daten"]: lw.schritt()
            if art[0] == "E": fertig(lw).entschluesseln_starten()
            t.streik(ab, 1); x = os.urandom(B); da = {x}
            try: lw.schreiben(lw.lay["pad"] + 40 * 8, x)
            except OSError: da |= {alt[40 * B:41 * B], None}
            t.streik(0, 0)
            if art[0] == "a": t.defekt.discard(17)            # die eine Stelle geht wieder, das Schreiben der anderen ist noch nicht fertig
            if art[0] == "J": lw.flush(); t.fest[t.size - K.META + K.OFF_NACHTRAG:][:B] = os.urandom(B); p = t.size - K.META + K.OFF_NACHTRAG; t.fest[p:p + B] = os.urandom(B); lw = oeffnen(t)
            fertig(lw); w = oeffnen(t); b, c = bloecke(lw, MiB // B), bloecke(w, MiB // B)
            gut += b == c and b[40] in da and all(b[i] == alt[i * B:(i + 1) * B] or i == 17 and b[i] is None and art[0] != "a" for i in range(MiB // B) if i != 40)
    ok(gut == n, f"Schreiben auf eine unlesbare Stelle klemmt mittendrin, {art}: nie etwas Falsches ({gut} von {n})")

# ---------------------------------------------------------------- sehr viele einzelne Stellen
K.CHUNK, chunk = 4 * MiB, K.CHUNK; alt, t, lw = neu(8 * MiB); t.defekt = set(range(1, 383, 2)) | set(range(1024 + 1, 1024 + 383, 2)); fertig(lw)
e = lw.kopf["stellen"]; b = bloecke(lw, 8 * MiB // B); ok(len(e) == 382 and all((b[i] is None) == (i in t.defekt) for i in range(len(b))), "191 einzelne unlesbare Stellen in einem Stück")
zusatz = set(range(600, 980, 2)); t.defekt |= zusatz; w = oeffnen(t); w.entschluesseln_starten(); fertig(w); b = bloecke(w, 8 * MiB // B)
ok(w.kopf["zustand"] == "klar" and all(b[i] == (None if i in t.defekt else alt[i * B:(i + 1) * B]) for i in range(len(b))), "… und zurück: Passen sie nicht in einen Journal-Eintrag, wird der Schritt kleiner"); K.CHUNK = chunk

# ---------------------------------------------------------------- Kopf-Sicherung
alt, t, lw = neu(1 * MiB); t.defekt = {17, 40}; fertig(lw); sicherung = lw.kopf_sichern(); x = os.urandom(B); lw.schreiben(lw.lay["pad"] + 17 * 8, x); lw.flush()
ok(V.kopf_einspielen(t, sicherung, BUND), "Sicherung von vorher eingespielt"); w = oeffnen(t); ok(w.lesen(w.lay["pad"] + 17 * 8, 8) == x and unbekannt(w) == set() and len(w.kopf["stellen"]) == 1, "… welche Stellen unlesbar sind, sagt der Kopf auf dem Laufwerk")
t.fest[t.size - K.META:][:0]; t.fest[t.size - K.META:t.size - K.META + K.HDR] = bytes(K.HDR); t.fest[-K.HDR:] = bytes(K.HDR); V.kopf_einspielen(t, sicherung, BUND); w = oeffnen(t); b = bloecke(w, MiB // B)
ok({i for i in range(MiB // B) if b[i] is None} == {17, 40} == unbekannt(w), "… beide Kopien kaputt: Diese Stellen sind dann unklar, also ein Lesefehler")

# ---------------------------------------------------------------- mitten im Verschlüsseln umkehren
for bs in (512, 4096):
    rnd = random.Random(bs); D = 3 * MiB + 5 * B; n = -(-D // K.CHUNK); karte = karte_wuerfeln(rnd, n, 0.4); alt, t, lw = neu(D, bs, karte, False); soll = Soll(alt, karte, K.CHUNK)
    while lw.grenze < lw.lay["daten"] // 2: lw.schritt()
    g = lw.grenze; f = lw.fortschritt(); lw.karte_aufnehmen(); frei = [i for i in range(1, n - 1) if not karte[i]]
    for wo in (frei[0], frei[-1]):                            # Windows schreibt noch schnell in zwei leere Stücke: vor und hinter der Grenze
        x = rnd.randbytes(B); lw.schreiben(lw.lay["pad"] + wo * K.CHUNK // bs, x); soll.schreiben(wo * K.CHUNK // B, x)
    lw.entschluesseln_starten(bytes(karte))
    ok(lw.kopf["zustand"] == "entschluesseln" and lw.grenze == g and soll.passt(lw) and 0 < f < 1 and lw.fortschritt() < 0.75, f"{bs}: nach der Hälfte umgekehrt, alles lesbar")
    w = V.Laufwerk(t); ok(w.entsperren(BUND) and w.grenze == g and soll.passt(w), f"{bs}: … auch neu geöffnet"); t.schreibt = 0
    while w.schritt(): pass
    ok(w.kopf["zustand"] == "klar" and soll.passt(w) and t.schreibt < 2 * g * bs + 40 * n * KiB, f"{bs}: wieder Klartext, nur der schon verschlüsselte Teil wurde angefasst")

# ---------------------------------------------------------------- alles durcheinander
N, AB = [int(x) for x in sys.argv[1:3]] + [250, 0][len(sys.argv[1:3]):]; gut, t0, zahl = 0, time.time(), dict(strom=0, nein=0, abgelehnt=0, umgekehrt=0, defekt=0, geheilt=0, verloren=0)
for lauf in range(AB, AB + N):
    rnd = random.Random(5000 + lauf); bs = rnd.choice((512, 4096)); D = rnd.choice((1 * MiB, 1536 * KiB, 2 * MiB + 3 * B)); n = -(-D // K.CHUNK); karte = karte_wuerfeln(rnd, n)
    alt, t, lw = neu(D, bs, karte if rnd.random() < 0.8 else None, rnd.random() < 0.5, lauf); soll = Soll(alt, karte if lw.karte else b"\1" * n, K.CHUNK); t.rnd = rnd
    kaputt, meta = rnd.choice((0, 0.1)), t.size - K.META      # jede dritte Platte bestätigt das Sichern des Journals, obwohl es bei einem Stromausfall noch weg sein kann
    if rnd.random() < 0.33: t.luegt = ((meta + K.OFF_JDATA, meta + K.OFF_JDATA + K.CHUNK), (meta + K.OFF_NACHTRAG, meta + K.OFF_NACHTRAG + K.NACHTRAG))
    if rnd.random() < 0.5: t.defekt = set(rnd.sample(range(D // B), rnd.randrange(1, 5))); zahl["defekt"] += len(t.defekt)
    umkehren = rnd.randrange(1, 2 * n) if rnd.random() < 0.5 else None; heil = True
    for runde in range(12 * n):
        if not lw.wandelt: break
        try:
            if rnd.random() < 0.12: t.streik(rnd.randrange(0, 14), rnd.randrange(1, 7))
            if t.bis is None and rnd.random() < 0.06: t.bis = rnd.randrange(1, 30)
            if t.defekt and rnd.random() < 0.05: t.defekt.discard(rnd.choice(sorted(t.defekt))); zahl["geheilt"] += 1      # Wackelkontakt: auf einmal geht die Stelle wieder
            elif rnd.random() < 0.03 and len(t.defekt) < 8: t.defekt.add(rnd.randrange(D // B)); zahl["defekt"] += 1
            if bs == 512 and rnd.random() < 0.3:              # nur ein Sektor eines 4-KiB-Blocks
                i, j = rnd.randrange(D // B), rnd.randrange(8)
                if soll.jetzt[i] is not None and len(soll.jetzt[i]) == 1:
                    alt4, = soll.jetzt[i]; b = rnd.randbytes(512); neu4 = alt4[:j * 512] + b + alt4[(j + 1) * 512:]
                    try: lw.schreiben(lw.lay["pad"] + i * 8 + j, b); soll.schreiben(i, neu4)
                    except OSError: soll.abgelehnt(i, neu4); zahl["abgelehnt"] += 1
                    except Strom: soll.abgelehnt(i, neu4); raise
            for _ in range(rnd.randrange(0, 4)):              # Windows schreibt dazwischen
                i = rnd.randrange(D // B); m = min(rnd.randrange(1, 5), D // B - i); b = rnd.randbytes(m * B); wie = soll.schreiben
                try: lw.schreiben(lw.lay["pad"] + i * B // bs, b)
                except OSError: wie = soll.abgelehnt; zahl["abgelehnt"] += 1
                except Strom:
                    for q in range(m): soll.abgelehnt(i + q, b[q * B:(q + 1) * B])
                    raise
                for q in range(m): wie(i + q, b[q * B:(q + 1) * B])
            if rnd.random() < 0.3:
                try: lw.flush(); soll.gesichert()
                except OSError: pass
            try:
                if umkehren is not None and runde >= umkehren and lw.kopf["zustand"] == "verschluesseln":
                    lw.karte_aufnehmen(); lw.entschluesseln_starten(soll.belegt(K.CHUNK, n) if rnd.random() < 0.8 else None); zahl["umgekehrt"] += 1
                elif rnd.random() < 0.8: lw.schritt()
            except OSError: zahl["nein"] += 1
            if rnd.random() < 0.3 and not soll.passt(lw): heil = False; break
        except Strom:
            zahl["strom"] += 1; t.aus(rnd, kaputt, 0.2 if t.luegt else 0); soll.abgestuerzt(); lw = V.Laufwerk(t)
            if not lw.entsperren(BUND) or not soll.passt(lw): heil = False; break
            soll.lesen_festlegen(lw); zahl["verloren"] += lw.stat["unbekannt"] // B
            if unbekannt(lw) and not t.luegt: heil = False; break      # eine ehrliche Platte verliert nie etwas
    t.bis = None; t.streik(0, 0)
    if heil:
        while lw.schritt(): pass
        heil = soll.passt(lw, streng=True) and lw._haengt is None and lw.kopf["zustand"] in ("fertig", "klar"); w = V.Laufwerk(t); heil = heil and w.entsperren(BUND) and soll.passt(w, streng=True)
        t.defekt = set(); heil = heil and soll.passt(w, streng=True) and all(b is not None or i in unbekannt(w) for i, b in enumerate(bloecke(w, D // B)))      # gäbe die Platte jetzt alles her, wäre alles richtig
    if heil: gut += 1
    else: print(f"   Lauf {lauf}: {lw.kopf['zustand']}, Grenze {lw.grenze}, wartet {lw._haengt and lw._haengt['start']}, defekt {sorted(t.defekt)}")
ok(gut == N and min(zahl.values()) > N // 5, f"{N} Umwandlungen mit {zahl['strom']} Stromausfällen, {zahl['nein']} abgelehnten Schritten, {zahl['abgelehnt']} abgelehnten Schreibzugriffen, "
   f"{zahl['defekt']} defekten Stellen ({zahl['geheilt']} gehen später doch wieder), {zahl['umgekehrt']}-mal umgekehrt, {zahl['verloren']} Blöcke von der Platte verloren: nie steht etwas Falsches da ({time.time() - t0:.0f} s)")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
