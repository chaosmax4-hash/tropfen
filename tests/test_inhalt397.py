"""3.9.7: Laufwerk-Dateien (.tlw) ohne Einhängen – laufwerk/inhalt.py (exFAT, FAT12/16/32 lesen und schreiben), fremde.py (NTFS, ext2/3/4 lesen) und datei.py
(öffnen, neu, Geheimfach). Die Abbilder in vectors/dateisysteme.json haben die Treiber des Systems gefüllt
und gelesen, nicht Tropfen. Geschrieben wird gegen ein einfaches Modell; gibt es fsck.exfat und fsck.vfat, urteilen auch die."""
import base64, hashlib, io, json, os, random, shutil, subprocess, sys, tempfile, time, types, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
TMP = tempfile.mkdtemp(prefix="inhalt397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(TMP, "cfg", "einstellungen.json")
from tropfen.laufwerk import datei as D, geheimfach as G, inhalt as I
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
def wirft(tun, art=I.InhaltFehler):
    try: tun()
    except art as ex: return str(ex)
    return ""
KDF, MiB = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}, 1 << 20


class Roh:
    """Ein „Laufwerk“ ohne Verschlüsselung im Arbeitsspeicher"""
    def __init__(self, b, bs=512, nur_lesen=False): self.b, self.bs, self.lay, self.t = bytearray(b), bs, {"pad": 0, "daten": len(b) // bs}, types.SimpleNamespace(nur_lesen=nur_lesen)
    def lesen(self, s, n): return bytes(self.b[s * self.bs:(s + n) * self.bs])
    def schreiben(self, s, d): self.b[s * self.bs:s * self.bs + len(d)] = d
    def flush(self): pass


def baum(fs): return {e.pfad: None if e.ordner else [e.groesse, hashlib.sha256(b"".join(fs.strom(e))).hexdigest(), int(e.zeit)] for e in fs.baum(fs.wurzel) if e.eltern and not e.verweis and e.name != "lost+found"}


# ---------------------------------------------------------------- lesen, was andere geschrieben haben
V = json.load(open(os.path.join(HERE, "vectors", "dateisysteme.json"), encoding="utf-8")); ABBILD = {n: zlib.decompress(base64.b64decode(v["abbild"])) for n, v in V.items()}
for name, v in V.items():
    fs = I.oeffnen(Roh(ABBILD[name])); ist = baum(fs); soll = v["inhalt"]
    zeit = all(x is None or name.startswith("FAT") or abs(x[2] - soll[p][2]) <= 1 for p, x in ist.items())      # FAT kennt nur die Ortszeit ohne Zeitzone
    ok({p: x and x[:2] for p, x in ist.items()} == {p: x and x[:2] for p, x in soll.items()} and zeit, f"{name}: {len(ist)} Einträge wie im System, auch zerstückelte und gepackte")
    if name[:3] in ("NTF", "ext"): ok("eingebunden" in fs.nur_lesen_grund() and "eingebunden" in wirft(lambda: I.hineinlegen(fs, [__file__])), f"{name}: nur lesen, mit Begründung")
# kaputte Abbilder: immer ein klarer Satz oder ein Ergebnis, nie ein anderer Fehler und nie eine Endlosschleife
rnd, schlimm, t0 = random.Random(397), [], time.time()
for name, b in ABBILD.items():
    belegt = [i for i in range(0, len(b), 512) if b[i:i + 512].count(0) < 512]
    for _ in range(25):
        x = bytearray(b)
        for _i in range(rnd.choice((1, 3, 12, 60))): p = rnd.choice(belegt[:400]) + rnd.randrange(512); x[p] = rnd.choice((0, 1, 255, rnd.randrange(256)))
        try:
            fs = I.oeffnen(Roh(x)); n = 0
            for e in fs.baum(fs.wurzel):
                n += 1
                if not e.ordner and not e.verweis:
                    for s in fs.strom(e):
                        n += 1 + (len(s) >> 20)
                        if n > 3000: break                       # eine kaputte Größe darf riesig sein (lauter Nullen)
                if n > 3000: break
        except (I.InhaltFehler, OSError): pass
        except Exception as ex: schlimm.append(f"{name}: {type(ex).__name__} {ex}")
ok(not schlimm and time.time() - t0 < 240, f"beschädigte Dateisysteme: {25 * len(ABBILD)} Versuche, immer sauber beendet ({time.time() - t0:.0f} s) {schlimm[:3]}")


# ---------------------------------------------------------------- schreiben: gegen ein Modell
def fsck(art, b):
    prog = "fsck.exfat" if art == "exFAT" else "fsck.vfat"
    if not shutil.which(prog): return ""
    p = os.path.join(TMP, "f.img")
    with open(p, "wb") as f: f.write(b)
    r = subprocess.run([prog, "-n", p], capture_output=True, text=True); return "" if r.returncode == 0 else (r.stdout + r.stderr)[-300:]


def lauf(titel, lw, fs, seed, schritte):
    r, modell, ordner, voll = random.Random(seed), {}, [""], 0; eltern, ende = (lambda p: p.rpartition("/")[0]), (lambda p: p.rpartition("/")[2])
    if fs is None:
        fs = I.oeffnen(lw)
        for e in fs.liste(): fs.loeschen(e)
    def name(): return I.name_hinein("".join(r.choice("abcdefghijKLMNÄÖÜéß 你好абв-_.()😀") for _ in range(r.choice((1, 3, 8, 12, 30, 90, 240)))) + r.choice(("", ".txt", ".JPG", ".tar.gz")))
    def gibt(o, n): return any(fs.gleich(ende(k), n) for k in modell if eltern(k) == o)
    def um(p, q):
        nonlocal modell, ordner
        modell = {(q + k[len(p):] if k == p or k.startswith(p + "/") else k): v for k, v in modell.items()}; ordner = [q + x[len(p):] if x and (x == p or x.startswith(p + "/")) else x for x in ordner]
    def stimmt(): return {e.pfad: None if e.ordner else b"".join(fs.strom(e)) for e in fs.baum(fs.wurzel) if e.eltern is not None} == modell
    for i in range(schritte):
        op, o = r.random(), r.choice(ordner); eo, pf = fs.finden(o) if o else fs.wurzel, (lambda n, o=o: (o + "/" if o else "") + n); dateien, alle = sorted(p for p, v in modell.items() if v is not None), sorted(modell)
        try:
            if op < .42:
                n, b = name(), r.randbytes(r.choice((0, 1, 511, 512, 513, 4096, 5000, 70000, 300000)))
                if gibt(o, n): assert wirft(lambda: fs.datei_neu(eo, n, io.BytesIO(b), len(b)), FileExistsError); continue
                fs.datei_neu(eo, n, io.BytesIO(b), len(b)); modell[pf(n)] = b
            elif op < .50:
                n = name()
                if gibt(o, n) or len(ordner) > 25: continue
                fs.ordner_neu(eo, n); modell[pf(n)] = None; ordner.append(pf(n))
            elif op < .64 and alle:
                p = r.choice(alle); fs.loeschen(fs.finden(p)); modell = {k: v for k, v in modell.items() if k != p and not k.startswith(p + "/")}; ordner = [x for x in ordner if x != p and not x.startswith(p + "/")]
            elif op < .74 and alle:
                p = r.choice(alle); n = ende(p).upper() if r.random() < .3 else name()
                if n != I.name_hinein(n) or gibt(eltern(p), n) and not fs.gleich(n, ende(p)): continue
                fs.umbenennen(fs.finden(p), n); um(p, (eltern(p) + "/" if eltern(p) else "") + n)
            elif op < .82 and alle:
                p = r.choice(alle)
                if gibt(o, ende(p)) or o == eltern(p): continue
                if o == p or o.startswith(p + "/"): assert wirft(lambda: fs.verschieben(fs.finden(p), eo)); continue
                fs.verschieben(fs.finden(p), eo); um(p, pf(ende(p)))
            elif op < .92 and dateien:
                p = r.choice(dateien); b = r.randbytes(r.choice((0, 10, 100000, 400000))); e = fs.finden(p); fs.datei_neu(e.eltern, e.name, io.BytesIO(b), len(b), ersetzen=e); modell[p] = b
            elif op > .97: fs = I.oeffnen(lw); assert not fs.unsauber
        except I.InhaltFehler as ex:
            if "nicht genug Platz" not in str(ex) and "kein Platz mehr" not in str(ex): raise
            voll += 1
    war = bytes(fs.belegt), fs.frei; gut = stimmt(); fs = I.oeffnen(lw); gut = gut and stimmt() and (bytes(fs.belegt), fs.frei) == war; c = fsck(fs.art, lw.b)
    ok(gut and not c, f"{titel}: {schritte} zufällige Änderungen wie im Modell ({len(modell)} Einträge, {voll}-mal voll) {c}")


for seed in range(2):
    lw = Roh(bytes(20 * MiB)); lauf("exFAT, selbst angelegt", lw, I.formatieren(lw, "x"), seed, 400)
    for i, n in enumerate(("exFAT", "FAT12", "FAT16", "FAT32")): lauf(n, Roh(ABBILD[n]), None, seed + 10 * i, 250)
fs = I.formatieren(Roh(bytes(8 * MiB)), "Ä" * 20); ok(fs.name == "Ä" * 11 and fs.frei > 0 and not fs.liste(), "neues exFAT: Name auf 11 Zeichen gekürzt, leer")
class Halb(io.BytesIO):                                    # Quelle, die mitten drin aufhört
    def read(self, n=-1): return super().read(n) if self.tell() < 3 * MiB else b""
frei = fs.frei; satz = wirft(lambda: fs.datei_neu(fs.wurzel, "halb.bin", Halb(bytes(6 * MiB)), 6 * MiB), Exception); ok(bool(satz) and fs.frei == frei and not fs.liste(), "die Quelle ist kürzer als angesagt: nichts Halbes bleibt, der Platz ist wieder frei")
ok(bool(I.oeffnen(Roh(bytes(fs.p.lw.b), nur_lesen=True)).nur_lesen_grund()), "schreibgeschützte Datei: nur lesen, mit Begründung")
# Namen
ok(I.name_hinein('a<b>:c"/\\|?*.txt. ') == "a_b__c______.txt" and I.name_hinein("...") == "_" and len(I.name_hinein("ü" * 400 + ".jpeg")) == 255 and I.name_hinein("ü" * 400 + ".jpeg").endswith(".jpeg"), "Namen, die Windows nicht mag, werden passend gemacht")
ok(I.nummeriert("a.tar.gz", lambda n: n in ("a.tar.gz", "a.tar (2).gz")) == "a.tar (3).gz", "gibt es den Namen schon, kommt eine Nummer dazu")


# ---------------------------------------------------------------- die Laufwerk-Datei selbst
def bund(name, s1="Ein guter erster Teil"): return {"name": name, "s1_master": s1, "s2_master": "und der zweite", "s3_master": "sowie der dritte Teil", "extra": b""}
A, B = bund("Anna"), bund("Bert", "Bert fängt ganz anders an")
q = os.path.join(TMP, "quelle"); os.makedirs(os.path.join(q, "Ordner", "leer"))
for n, b in (("a.txt", b"eins"), ("Ordner/gross.bin", os.urandom(6 * MiB + 77))):
    with open(os.path.join(q, n), "wb") as f: f.write(b)
os.utime(os.path.join(q, "Ordner", "gross.bin"), (1.6e9, 1.6e9))
for zusatz in (False, True):
    p, wh = os.path.join(TMP, f"t{zusatz}.tlw"), []
    d = D.neu(p, 200 * MiB, "Mein Tresor", A, sichern=wh.append, zusatz=zusatz, kdf=KDF); r = I.hineinlegen(d.fs, [os.path.join(q, n) for n in os.listdir(q)]); d.schliessen()
    d = D.LaufwerkDatei(p, KDF); falsch = d.entsperren(B); name = d.probieren([B, A]); z = os.path.join(TMP, f"aus{zusatz}"); os.mkdir(z); I.herausholen(d.fs, [d.fs.wurzel], z)
    alt = {os.path.relpath(os.path.join(o, n), q): open(os.path.join(o, n), "rb").read() for o, _d, l in os.walk(q) for n in l}; wo = next(o for o, _d, l in os.walk(z) if "a.txt" in l); neu = {os.path.relpath(os.path.join(o, n), wo): open(os.path.join(o, n), "rb").read() for o, _d, l in os.walk(wo) for n in l}
    ok(not falsch and name == "Anna" and d.lw.format == (6 if zusatz else 3) and r["dateien"] == 2 and alt == neu and os.path.isdir(os.path.join(wo, "Ordner", "leer")) and int(os.stat(os.path.join(wo, "Ordner", "gross.bin")).st_mtime) == int(1.6e9),
       f"Laufwerk-Datei{' mit Zusatz-Schichten' if zusatz else ''}: anlegen, füllen, der richtige Schlüsselbund findet sich, alles kommt gleich heraus")
    ok(wirft(lambda: D.LaufwerkDatei(p, KDF)) == D.BELEGT, "zweimal gleichzeitig öffnen geht nicht: klarer Satz"); d.sperren(); ok(wirft(lambda: d.fs, PermissionError) != "" and d.entsperren(wh[0]) and len(d.fs.liste()) == 2, "sperren, dann mit dem Wiederherstellungsschlüssel wieder auf")
    # Geheimfach: anlegen, außen bis zum Rand füllen, innen bleibt alles heil
    platz = d.fach_platz(); ok(bool(wirft(lambda: d.fach_anlegen(100 * MiB, A), G.FachFehler)), "Geheimfach mit dem Schlüsselbund von außen: abgelehnt"); d.fach_anlegen(100 * MiB, B, zusatz); ok(platz > 150 * MiB and d.fach_platz() == 0 and d.fs.frei < 100 * MiB, "Geheimfach angelegt und gleich geschützt"); d.schliessen()
    d = D.LaufwerkDatei(p, KDF); ok(d.probieren([A, B]) == "Anna" and d.fs.frei > 150 * MiB, "außen ist nichts davon zu sehen"); d.sperren(); inhalt = os.urandom(3 * MiB); ok(d.probieren([B]) == "Bert" and d.fach, "der andere Schlüsselbund öffnet das Geheimfach"); d.fs.datei_neu(d.fs.wurzel, "geheim.bin", io.BytesIO(inhalt), len(inhalt)); d.sperren()
    d.entsperren(A); ok(not d.schuetzen(bund("Carl", "wieder anders")) and d.schuetzen(B), "schützen: nur mit seinem Schlüsselbund"); i = 0
    while d.fs.frei > 2 * d.fs.c: n = min(30 * MiB, d.fs.frei - d.fs.c); d.fs.datei_neu(d.fs.wurzel, f"voll{i}", io.BytesIO(bytes(n)), n); i += 1
    voll = wirft(lambda: d.fs.datei_neu(d.fs.wurzel, "zu viel", io.BytesIO(bytes(5 * MiB)), 5 * MiB)); prozent = d.lw.lesen(d.lw.lay["pad"], 1)[112]; d.schliessen()
    d = D.LaufwerkDatei(p, KDF); ok("nicht genug Platz" in voll and d.probieren([B]) == "Bert" and b"".join(d.fs.strom(d.fs.finden("geheim.bin"))) == inhalt and prozent < 70, "außen bis zum Rand gefüllt: Das Geheimfach ist heil, und auch das Feld „so voll ist es“ verrät nichts"); d.schliessen()
x = os.path.join(TMP, "x.tlw"); open(x, "wb").write(os.urandom(MiB)); ok("keine Laufwerk-Datei" in wirft(lambda: D.LaufwerkDatei(x)) and "mindestens 64 MB" in wirft(lambda: D.neu(os.path.join(TMP, "k.tlw"), 10 * MiB, "k", A)) and not os.path.exists(os.path.join(TMP, "k.tlw")), "andere Datei, zu kleine Datei: klare Sätze, nichts bleibt liegen")
ok(D.groesse_lesen("1,5 GB") == 1536 * MiB and D.groesse_lesen("700 mb") == 700 * MiB and D.groesse_lesen("2") == 2048 * MiB and bool(wirft(lambda: D.groesse_lesen("viel"), ValueError)), "Größen, wie man sie schreibt")

shutil.rmtree(TMP, ignore_errors=True)
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
