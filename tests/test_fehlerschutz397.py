"""Fehlerschutz für Dateien (.trpf Version 4): hin und zurück, Löcher, Reparieren ohne Schlüssel, Ordner, Kommandozeile, alte Dateien."""
import io, os, random, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
T = tempfile.mkdtemp(); os.environ["TROPFEN_CONFIG"] = os.path.join(T, "cfg", "e.json"); os.environ["HOME"] = T
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(1, os.path.join(HERE, "stubs_nacl"))
from tropfen.core import fehlerschutz as F, filecheck, filecrypt, folder
from tropfen.errors import DecodeError
fails = 0
def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name, flush=True); fails += not c
M = ("Fs-M1", "Fs-M2", "Fs-M3"); X = b"x" * 16; random.seed(397)
def huelle(d, st):
    o = io.BytesIO(); w = F.Schreiber(o, st)
    for i in range(0, len(d), 1000003): w.write(d[i:i + 1000003])
    w.fertig(); return o.getvalue()
def kaputt(b, stellen):
    b = bytearray(b)
    for a, n in stellen: b[a:a + n] = bytes(x ^ 0x5A for x in b[a:a + n])
    return bytes(b)

# ---- die Hülle allein
gut = groesse = True
for n in (0, 1, 29, 30, 31, 300, 122760, 122761, 245521):
    d = random.randbytes(n)
    for st in F.STUFEN:
        b = huelle(d, st); r = F.Leser(io.BytesIO(b))
        gut &= r.read() == d and r.kaputt == 0 and F.erkennen(io.BytesIO(b)); groesse &= len(b) == F.groesse_mit(n, st)
ok(gut, "jede Stufe, Größen von 0 bis 245 521 Byte: hin und zurück"); ok(groesse, "die vorhergesagte Größe stimmt genau")
import hashlib, json
vek = json.load(open(os.path.join(HERE, "vectors", "fehlerschutz.json"), encoding="utf-8"))["cases"]
ok(len(vek) == 40 and all(hashlib.sha256(huelle(hashlib.shake_256(b"Tropfen/Fehlerschutz/Vektor").digest(v["length"]), v["rate"])).hexdigest() == v["sha256"] for v in vek),
   "40 feste Prüfwerte (tests/vectors/fehlerschutz.json)")
d = random.randbytes(F.VOLL + 500_000); b1 = huelle(d, 1)
r = F.Leser(io.BytesIO(b1)); r.seek(F.VOLL - 7); ok(r.read(20) == d[F.VOLL - 7:F.VOLL + 13] and r.laenge == len(d), "zwei Abschnitte: Lesen mitten hinein, über die Grenze")
ok([round(len(huelle(d[:3_000_000], s)) / 3e6, 2) for s in F.STUFEN] == [1.2, 1.33, 1.5, 2.0, 3.0], "Größen: 20 %, 33 %, 50 % mehr, doppelt, dreimal so groß")
m = F.STUFEN[1][1]; loch = (m - 1) * F.SPALTEN * (F.TEIL + 4)
r = F.Leser(io.BytesIO(kaputt(b1, [(100_000, loch)]))); ok(r.read() == d and r.kaputt > 300 and not r.offen, f"Stufe 5/6: ein Loch von {loch / 1e6:.1f} MB am Stück wird wieder ganz")
streu = [(random.randrange(len(b1) - 9), 9) for _ in range(60)]
r = F.Leser(io.BytesIO(kaputt(b1, streu))); ok(r.read() == d and r.kaputt, "60 kaputte Stellen überall verstreut: repariert")
r = F.Leser(io.BytesIO(kaputt(b1, [(0, 40)]))); ok(r.read() == d, "der Anfang der Datei ist kaputt: trotzdem lesbar")
r = F.Leser(io.BytesIO(kaputt(b1, [(0, 40), (len(b1) - 40, 40)]))); ok(r.read() == d, "Anfang und Ende kaputt: trotzdem lesbar")
klein = huelle(d[:200_000], 1)
r = F.Leser(io.BytesIO(kaputt(klein, [(0, 32), (len(klein) - 32, 32)]) if False else klein[:-20_000])); ok(r.read() == d[:200_000], "abgebrochener Download (das Ende fehlt): wieder ganz")
b3 = huelle(d[:1_000_000], 5); r = F.Leser(io.BytesIO(kaputt(b3, [(len(b3) // 6, len(b3) * 62 // 100)]))); ok(r.read() == d[:1_000_000], "Stufe 1/3: fast zwei Drittel der Datei zerstört und alles wieder da")
r = F.Leser(io.BytesIO(kaputt(b1, [(200_000, 3 * loch)]))); x = r.read(); ok(len(x) == len(d) and x != d and r.offen > 0, "zu viel kaputt: ehrlich gezählt, der Rest bleibt an seinem Platz")

# ---- als Tropfen-Datei
q = os.path.join(T, "Foto äöü.jpg"); inhalt = random.randbytes(2_500_000)
with open(q, "wb") as f: f.write(inhalt)
z = q + ".trpf"; info = filecrypt.encrypt_file(q, z, *M, X, schutz=1)
roh = open(z, "rb").read()
ok(roh[:5] == b"TRPF\x04" and info["schutz"] == 1 and info["out_size"] == len(roh), "Datei mit Fehlerschutz: Version 4, Stufe steht in den Angaben")
with filecrypt.lesen(z) as f: innen = f.read()
ok(innen[:6] == b"TRPF\x03\x03" and len(roh) == F.groesse_mit(len(innen), 1), "innen steckt unverändert die normale Datei: S1, S2 und S3")
p = filecrypt.peek_file(z); ok(p["stage"] == 3 and p["schutz"] == 1, "Kopf lesen ohne Schlüssel")
aus = os.path.join(T, "aus"); os.mkdir(aus)
r = filecrypt.decrypt_file(z, aus, M[1], M[2], X, master1=M[0]); ok(open(r["path"], "rb").read() == inhalt and r["repariert"] == 0, "entschlüsselt, nichts zu reparieren")
with open(z, "wb") as f: f.write(kaputt(roh, [(0, 20), (900_000, 150_000), (len(roh) - 5000, 3000)]))
r = filecrypt.decrypt_file(z, aus, M[1], M[2], X, master1=M[0]); ok(open(r["path"], "rb").read() == inhalt and r["repariert"] > 0, f"beschädigte Datei öffnet sich ganz normal ({r['repariert']} Stellen repariert)")
bund = [("falsch", "a", "b", "c", None), ("Anna", *M, X)]
c = filecheck.pruefen(z, bund); ok(c["zustand"] == "reparierbar" and c["bund"] == "Anna" and c["repariert"] and not c["offen"] and not c["verloren"], "Prüfen: „reparierbar“, der passende Schlüsselbund steht dabei")
c = filecheck.pruefen(z, bund[:1]); ok(c["zustand"] == "schluessel" and c["repariert"] > 0, "Prüfen ohne passenden Schlüssel: die kaputten Stellen werden trotzdem gezählt")
heil = os.path.join(T, "heil.trpf"); r = filecheck.reparieren(z, heil)
ok(open(heil, "rb").read() == roh and r["repariert"] > 0, "Reparieren ohne Schlüssel: Byte für Byte wieder die ursprüngliche Datei"); ok(filecheck.pruefen(heil, bund)["zustand"] == "ok", "… und sie ist in Ordnung")
with open(z, "wb") as f: f.write(kaputt(roh, [(700_000, 1_300_000)]))
try: filecheck.reparieren(z, heil + "2"); x = ""
except DecodeError as e: x = str(e)
ok("mehr kaputt" in x and not os.path.exists(heil + "2"), "zu viel kaputt: klare Meldung, keine halbe Datei")
c = filecheck.pruefen(z, bund); r = filecheck.retten(z, aus, bund[1]); g = open(r["path"], "rb").read()
ok(c["zustand"] == "beschaedigt" and len(g) == len(inhalt) and 0 < r["verloren"] < len(inhalt) and g[-100_000:] == inhalt[-100_000:], "dann hilft „Retten“ wie bei jeder anderen Datei")
ohne = q + ".ohne.trpf"; filecrypt.encrypt_file(q, ohne, *M, X)
try: filecheck.reparieren(ohne, heil + "3"); x = ""
except DecodeError as e: x = str(e)
ok(open(ohne, "rb").read(5) == b"TRPF\x03" and "keinen Fehlerschutz" in x, "ohne Fehlerschutz: die Datei ist wie bisher, Reparieren sagt klar warum nicht")
b = filecrypt.encrypt_bytes(b"kurz", "k.txt", *M, X, schutz=2); k = os.path.join(T, "k.trpf"); open(k, "wb").write(b)
ok(open(filecrypt.decrypt_file(k, aus, M[1], M[2], X, master1=M[0])["path"], "rb").read() == b"kurz" and len(b) < 1200, f"winzige Datei: nur {len(b)} Byte")

# ---- Ordner
o = os.path.join(T, "Ordner"); os.makedirs(os.path.join(o, "sub"))
for n, s in (("a.txt", b"eins"), ("sub/b.bin", random.randbytes(300_000))):
    with open(os.path.join(o, n), "wb") as f: f.write(s)
zo = os.path.join(T, "Ordner.trpf"); folder.encrypt_folder(o, zo, *M, X, schutz=4); roh = open(zo, "rb").read()
with open(zo, "wb") as f: f.write(kaputt(roh, [(50_000, 200_000)]))
r = filecrypt.decrypt_file(zo, aus, M[1], M[2], X, master1=M[0]); ok(open(os.path.join(r["path"], "sub", "b.bin"), "rb").read() == open(os.path.join(o, "sub", "b.bin"), "rb").read() and r["repariert"], "Ordner mit 1/2: beschädigt und trotzdem vollständig ausgepackt")

# ---- Kommandozeile
from tropfen import cli
def ruf(*a):
    alt = sys.stdout, sys.stderr; sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
    try:
        try: r = cli.main(list(a))
        except SystemExit as e: r = e.code
        return r, sys.stdout.getvalue(), sys.stderr.getvalue()
    finally: sys.stdout, sys.stderr = alt
K = ("--master1", M[0], "--master2", M[1], "--master3", M[2])
zc = os.path.join(T, "cli.trpf"); r = ruf("datei-verschluesseln", q, "--ziel", zc, "--unsicher", *K); ok(r[0] == 0 and open(zc, "rb").read(6) == b"TRPF\x04\x01" and "Fehlerschutz 5/6" in r[2], "Kommandozeile: von selbst mit 5/6")
r = ruf("datei-verschluesseln", q, "--ziel", zc + "2", "--fehlerschutz", "aus", "--unsicher", *K); ok(open(zc + "2", "rb").read(5) == b"TRPF\x03", "--fehlerschutz aus")
roh = open(zc, "rb").read(); open(zc, "wb").write(kaputt(roh, [(4000, 90_000)]))
r = ruf("pruefen", zc, *K); ok(r[0] == 1 and "REPARIERBAR" in r[1], "pruefen: „BESCHÄDIGT, ABER REPARIERBAR“")
r = ruf("reparieren", zc); p = r[1].strip(); ok(r[0] == 0 and p.endswith("cli (repariert).trpf") and open(p, "rb").read() == roh, "reparieren: heile Kopie daneben, ohne Schlüssel")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
