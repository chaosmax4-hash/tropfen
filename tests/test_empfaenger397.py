"""3.9.7: eine Datei für mehrere Schlüsselbunde, Größe verbergen, Ablauf, „nur einmal öffnen“, Notiz (core/filecrypt.py, core/angaben.py, data/einmal.py).
Mit --vektoren neu schreibt es tests/vectors/angaben.json (discord/test/empfaenger397.mjs prüft dieselben Werte in JavaScript)."""
import base64, json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W = tempfile.mkdtemp(prefix="trpf_empf_"); os.environ["TROPFEN_CONFIG"] = os.path.join(W, "cfg", "einstellungen.json")
from tropfen.app import jobs, stapel, umschluesseln as U
from tropfen.core import angaben as A, filecheck as C, filecrypt as F, folder as O, signatur as S
from tropfen.core import kdf, s3 as S3
from tropfen.core.kdf import kdf_root
from tropfen.core.primitives import clear_secret_caches
from tropfen.data import einmal
from tropfen.errors import DecodeError, Verfallen

n = fehler = 0
VEK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vectors", "angaben.json")


def ok(c, was):
    global n, fehler
    n += 1; print(("PASS " if c else "FAIL ") + was, flush=True)
    if not c: fehler += 1


def wirft(f, *arten):
    try: f()
    except arten or (ValueError,) as e: return str(e) or type(e).__name__
    return ""


ICH, ANNA, BEN, FREMD = ("ich-S1", "ich-S2", "ich-S3", None), ("anna-S1", "anna-S2", "anna-S3", b"x" * 16), ("ben-S1", "ben-S2", "ben-S3", None), ("f1", "f2", "f3", None)
G, FERN = bytes(range(32)), 4102444800000                     # 1.1.2100
B = lambda k: dict(master1=k[0], master2=k[1], master3=k[2], extra3=k[3], cal_active=False, cal_ts=None, inv=False, rev=False)
enc = lambda text, k, stufe=3, a=None, g=None, z=0: jobs.encode_job(dict(B(k), raw=text, until=stufe, angaben=a, unterschrift=g, zusatz=z))["code"]
dec = lambda code, k: jobs.decode_auto(dict(B(k), raw=code))
p = lambda *x: os.path.join(W, *x)


def neu(name, daten):
    with open(p(name), "wb") as f: f.write(daten)
    return p(name)


def auf(trpf, k, **kw):
    ziel = p("raus"); os.makedirs(ziel, exist_ok=True); i = F.decrypt_file(trpf, ziel, k[1], k[2], k[3], master1=k[0], **kw)
    if os.path.isdir(i["path"]): return i, i["path"]
    with open(i["path"], "rb") as f: d = f.read()
    os.remove(i["path"]); return i, d


if "--vektoren" in sys.argv:
    root1 = kdf_root("S1", ICH[0]); c1 = "Tropfen-S1-Text äöü"; a = {"bis": FERN, "einmal": 1}; offen, zu = A.in_nachricht(a, c1, root1)
    q = neu("vek.txt", "Hallo Anna, hallo Ben.\n".encode() * 9); dat = {}
    for name, kw in (("mehrere", dict(mehr=[ANNA, BEN], unterschrift=G)), ("alles", dict(mehr=[ANNA], fuellen=True, zusatz=1, angaben={"bis": FERN, "einmal": 1, "notiz": "Grüße ✓"}, unterschrift=G)), ("groesse", dict(fuellen=True))):
        with open(F.encrypt_file(q, p("v.trpf"), *ICH, **kw)["path"], "rb") as f: dat[name] = base64.b64encode(f.read()).decode(); os.remove(p("v.trpf"))
    v = dict(root1=root1.hex(), c1=c1, angaben=a, offen=offen.hex(), zu=zu.hex(), nonce=bytes(range(24)).hex(), kennung=A.kennung(bytes(range(24))), pk=S.oeffentlich(G).hex(),
             bunde={x: dict(s1_master=k[0], s2_master=k[1], s3_master=k[2], s3_zusatzschluessel="") for x, k in (("ich", ICH), ("ben", BEN))}, inhalt=base64.b64encode(open(q, "rb").read()).decode(), dateien=dat,
             nachrichten=[dict(code=enc("Läuft ab ✓", ICH, s, x, g, z), text="Läuft ab ✓", angaben=x, sig=bool(g)) for s, x, g, z in ((2, {"bis": FERN}, None, 0), (3, {"einmal": 1}, G, 0), (3, a, G, 1))],
             stufen=[[x, F.groessenstufe(x)] for x in (0, 1, 4096, 4097, 5000, 65535, 65537, 1048576, 1048577, 5 * 10 ** 9, 2 ** 40 + 1)])
    with open(VEK, "w", encoding="utf-8") as f: json.dump(v, f, ensure_ascii=False, indent=1)
    print("geschrieben:", VEK); sys.exit(0)

# ---- Vektoren (dieselben prüft JavaScript)
V = json.load(open(VEK, encoding="utf-8")); r1 = bytes.fromhex(V["root1"])
ok(A.in_nachricht(V["angaben"], V["c1"], r1) == (bytes.fromhex(V["offen"]), bytes.fromhex(V["zu"])) and A.aus_nachricht(bytes.fromhex(V["zu"]), V["c1"], r1) == (bytes.fromhex(V["offen"]), V["angaben"])
   and A.kennung(bytes.fromhex(V["nonce"])) == V["kennung"], "Vektoren: 8 Byte Angaben durch S1, Kennung")
ok(all(F.groessenstufe(a) == b for a, b in V["stufen"]) and all(F.groessenstufe(x) >= x and F.groessenstufe(F.groessenstufe(x)) == F.groessenstufe(x) and F.groessenstufe(x) <= max(4096, x * 1.07) for x in range(1, 300000, 77)),
   "Größenstufen: nie kleiner, höchstens 7 % mehr, einmal erreicht bleibt sie")
inhalt = base64.b64decode(V["inhalt"])
for name, t in V["dateien"].items():
    q = neu(f"vek_{name}.trpf", base64.b64decode(t)); i, d = auf(q, ICH); ok(d == inhalt and i["version"] == 6 and (name == "groesse" or i["unterschrift"]["ok"]), f"Vektor-Datei „{name}“ geht auf")
    einmal.vergessen(A.kennung(F.read_header(open(q, "rb")).n2))
i, d = auf(p("vek_mehrere.trpf"), BEN); ok(d == inhalt and i["mehrere"] == 4, "… auch für Ben")
for m in V["nachrichten"]:
    r = dec(m["code"], ICH); ok(r["plain"] == m["text"] and r["angaben"] == m["angaben"] and bool(r["unterschrift"] and r["unterschrift"]["ok"]) == m["sig"], f"Vektor-Nachricht mit {m['angaben']}")

# ---- eine Datei für mehrere (ab hier mit leichter Schlüsselableitung; die echte steckt in den Vektoren und anderen Tests)
kdf.KDF_ROOT_A2, kdf.KDF_ROOT_SCRYPT, S3.KDF_S3_A2, S3.KDF_S3_SCRYPT = ((1, 8192, 1), (1 << 10, 8, 1)) * 2; clear_secret_caches()
daten = os.urandom(2_300_000); q = neu("bild.bin", daten)
i = F.encrypt_file(q, p("m.trpf"), *ICH, mehr=[ANNA, BEN, ANNA, ICH], unterschrift=G, schutz=1); roh = os.path.getsize(p("m.trpf"))
ok(i["mehrere"] == 2 and i["version"] == 6 and i["out_size"] == roh, "für drei Schlüsselbunde, doppelte zählen nicht")
for name, k in (("ich", ICH), ("Anna", ANNA), ("Ben", BEN)):
    i, d = auf(p("m.trpf"), k); ok(d == daten and i["unterschrift"]["ok"] and i["unterschrift"]["pk"] == S.oeffentlich(G).hex(), f"{name} öffnet sie, Unterschrift stimmt")
ok("mehrere Schlüsselbunde" in wirft(lambda: auf(p("m.trpf"), FREMD), DecodeError), "ein anderer kommt nicht hinein, und die Meldung sagt warum")
b = C.pruefen(p("m.trpf"), [("fremd", *FREMD), ("Ben", *BEN)]); ok(b["zustand"] == "ok" and b["bund"] == "Ben" and b["mehrere"] == 4 and b["unterschrift"]["ok"] and C.welcher_bund(p("m.trpf"), [("f", *FREMD), ("A", *ANNA)]) == "A", "Prüfen findet den passenden")
k5 = [(f"p{j}-1", f"p{j}-2", f"p{j}-3", None) for j in range(4)]; q2 = neu("k.txt", b"kurz"); F.encrypt_file(q2, p("5.trpf"), *ICH, mehr=k5)
ok(F.peek_file(p("5.trpf"))["mehrere"] == 8 and auf(p("5.trpf"), k5[3])[1] == b"kurz", "fünf Schlüsselbunde: acht Plätze – die genaue Zahl bleibt verborgen")
h1, h2 = (open(p(x), "rb").read() for x in ("m.trpf", "5.trpf"))
kopf = F.read_header(open(p("5.trpf"), "rb")); ok(len(set(kopf.umschlaege)) == 8 and all(len(u) == 128 for u in kopf.umschlaege), "alle Umschläge sind gleich lang und verschieden")
# ein Empfänger tauscht die Umschläge aus und will die unterschriebene Datei jemand anderem unterschieben
F.encrypt_file(q2, p("s.trpf"), *ICH, mehr=[ANNA], unterschrift=G); f = open(p("s.trpf"), "rb"); k = F.read_header(f); rest = f.read(); f.close()
K = F._Keys(3, ANNA[1], ANNA[2], ANNA[3], k.n2, k.salt3, k.n3, master1=ANNA[0], n1=k.n1, ver=6); g = F._aus_umschlag(k, K); neuer = F._umschlaege([ANNA, FREMD], g, k.basis, k.n2, k.n1, k.salt3, k.n3, 0)
neu("t.trpf", k.basis + neuer + rest); ok(bool(wirft(lambda: auf(p("t.trpf"), FREMD), DecodeError)), "Umschläge ausgetauscht: Die Datei geht nicht mehr auf (sie gehören zum geprüften Kopf)")
hh = F._kopf_summe(k.basis + neuer); K2 = F._Keys.aus_geheimnis(g, hh, k.n2, k.n1, k.n3); K1 = F._Keys.aus_geheimnis(g, F._kopf_summe(k.head), k.n2, k.n1, k.n3)
ok(K1.siegel != K2.siegel and K1.k2 == K2.k2, "die Unterschrift hängt am ganzen Kopf: neu verpackt gälte sie nicht mehr")
kaputt = bytearray(h2); kaputt[116 + 5] ^= 1; neu("u.trpf", bytes(kaputt)); ok(bool(wirft(lambda: auf(p("u.trpf"), ICH), DecodeError)), "ein verändertes Byte im Kopf fällt auf")
ok("höchstens 128" in wirft(lambda: F.empfaenger(*ICH, [(f"{j}", "x", "y", None) for j in range(130)])) and "fehlt ein Master" in wirft(lambda: F.empfaenger(*ICH, [("a", "", "c", None)])), "zu viele oder ein leerer Schlüsselbund: klare Meldung")

# ---- Größe verbergen
gr = {}
for x in (0, 1, 3000, 4000, 1_000_000, 1_010_000, 1_048_576, 2_097_153):
    d = os.urandom(x); F.encrypt_file(neu("g.bin", d), p("g.trpf"), *ICH, fuellen=True); s = os.path.getsize(p("g.trpf")); gr[x] = s; i, r = auf(p("g.trpf"), ICH)
    if not (r == d and s == F.groessenstufe(s) and C.pruefen(p("g.trpf"), [("i", *ICH)])["zustand"] == "ok"): ok(False, f"Größe verbergen {x}"); break
else: ok(gr[0] == gr[1] == gr[3000] == 4096 and gr[1_000_000] == gr[1_010_000], f"Größe verbergen: verschiedene Dateien sehen gleich groß aus {gr}")
text = b"Zeile mit Text\n" * 200000; F.encrypt_file(neu("t.txt", text), p("g2.trpf"), *ICH, fuellen=True, unterschrift=G, mehr=[ANNA], schutz=2, teile=70_000)
i = F.decrypt_file(p("g2.teil1von" + str(len([x for x in os.listdir(W) if x.startswith("g2")])) + ".trpf") if not os.path.exists(p("g2.trpf")) else p("g2.trpf"), p("raus"), ANNA[1], ANNA[2], ANNA[3], master1=ANNA[0])
ok(i["komprimiert"] and i["unterschrift"]["ok"] and i["schutz"] == 2, "gepackt, unterschrieben, Fehlerschutz, aufgeteilt und Größe verborgen – alles zusammen"); os.remove(i["path"])
F.encrypt_file(neu("g.bin", daten), p("g.trpf"), *ICH, fuellen=True); roh = bytearray(open(p("g.trpf"), "rb").read()); roh[-60] ^= 1; neu("f.trpf", bytes(roh)); b = C.pruefen(p("f.trpf"), [("i", *ICH)])
r = C.retten(p("f.trpf"), p("raus"), ("i", *ICH)); ok(b["zustand"] == "beschaedigt" and "Füllung" in b["grund"] and b["verloren"] == 0 and r["verloren"] == 0 and open(r["path"], "rb").read() == daten, "nur die Füllung kaputt: Prüfen sagt es, Retten holt alles")
roh = bytearray(open(p("g.trpf"), "rb").read()); roh[1_500_000] ^= 1; neu("f.trpf", bytes(roh)); r = C.retten(p("f.trpf"), p("raus"), ("i", *ICH)); d = open(r["path"], "rb").read()
ok(len(d) == len(daten) and r["verloren"] == 1 << 20 and d[:1 << 20] == daten[:1 << 20] and d[2 << 20:] == daten[2 << 20:], "ein Datenblock kaputt: Der Rest kommt heil heraus, ohne Füllung")

# ---- Ablauf, einmal, Notiz
jetzt = time.time(); ok(A.aus_wahl("1 Tag", jetzt=jetzt)["bis"] == int((jetzt + 86400) * 1000) and A.aus_wahl("immer") == {} and A.aus_wahl("nur einmal öffnen", " Hallo ") == {"einmal": 1, "notiz": "Hallo"}, "Auswahl → Angaben")
ok("schon vorbei" in wirft(lambda: A.neu(int(jetzt * 1000) - 5)) and "zu lang" in wirft(lambda: A.neu(notiz="x" * 2001)), "Unsinn wird abgelehnt")
ang = A.neu(int((time.time() + 3600) * 1000), True, "Bitte bis Montag"); F.encrypt_file(q2, p("a.trpf"), *ICH, mehr=[BEN], angaben=ang); b = C.pruefen(p("a.trpf"), [("i", *ICH)])
ok(b["angaben"] == ang and b["zustand"] == "ok", "Prüfen zeigt Ablauf, einmal und Notiz und zählt nicht als Öffnen")
i, d = auf(p("a.trpf"), ICH); ok(d == b"kurz" and i["angaben"] == ang, "einmal geöffnet"); ok("nur einmal" in wirft(lambda: auf(p("a.trpf"), BEN), Verfallen) and "nur einmal" in wirft(lambda: C.retten(p("a.trpf"), p("raus"), ("i", *ICH)), Verfallen), "ein zweites Mal nicht, auch nicht über „Retten“")
einmal.vergessen(A.kennung(F.read_header(open(p("a.trpf"), "rb")).n2)); uhr, A.time.time = A.time.time, lambda: ang["bis"] / 1000 + 1
try: ok("abgelaufen" in wirft(lambda: auf(p("a.trpf"), ICH), Verfallen) and C.pruefen(p("a.trpf"), [("i", *ICH)])["zustand"] == "ok", "nach der Frist geht sie nicht mehr auf")
finally: A.time.time = uhr
echt = F._finish_temp
def voll(tmp, f, path, gut): echt(tmp, f, path, False); raise OSError(28, "No space left on device")
F._finish_temp = voll
try: wirft(lambda: auf(p("a.trpf"), ICH), OSError)
finally: F._finish_temp = echt
ok(auf(p("a.trpf"), ICH)[1] == b"kurz", "Platte voll beim Speichern: Die Einmal-Datei gilt nicht als geöffnet")
c = enc("Geheim", ICH, 3, A.neu(0, True), G); r = dec(c, ICH); ok(r["plain"] == "Geheim" and r["unterschrift"]["ok"] and "nur einmal" in wirft(lambda: dec(c, ICH), Verfallen), "Nachricht: genau einmal")
c = enc("Bald weg", ICH, 2, A.neu(int((time.time() + 3600) * 1000)), G); ok(dec(c, ICH)["angaben"]["bis"] and dec(c, ICH)["unterschrift"]["ok"], "Nachricht mit Frist: geht auf")
A.time.time = lambda: uhr() + 7200
try: ok("abgelaufen" in wirft(lambda: dec(c, ICH), Verfallen), "… danach nicht mehr")
finally: A.time.time = uhr
ok("ab S1 + S2" in wirft(lambda: enc("x", ICH, 1, {"einmal": 1})), "nur getarnt (S1): kein Ablauf möglich")
from tropfen.core import s2
from tropfen.core.codec import b32_qwertz_decode, b32_qwertz_encode
from tropfen.core.kdf import kdf_root2
w = kdf_root2(ICH[1], ICH[0]); t, sig, _a = s2.s2_oeffnen(b32_qwertz_decode(c), w); ohne = b32_qwertz_encode(s2.s2_seal(t, w, sig))
r = dec(ohne, ICH); ok(r["plain"] == "Bald weg" and r["unterschrift"]["ok"] is False, "Frist entfernt: Die Unterschrift stimmt dann nicht mehr")
ok(len(enc("x" * 40, ICH, 2)) == len(enc("x" * 40, ICH, 2, {"bis": FERN})), "von außen sieht man die Frist nicht")
with open(einmal.pfad(), "w") as f: f.write("kaputt")
ok("beschädigt" in wirft(lambda: dec(enc("y", ICH, 2, {"einmal": 1}), ICH)), "Merkliste beschädigt: lieber gar nicht öffnen als zweimal"); os.remove(einmal.pfad())
einmal.merken("a" * 32, 5); einmal.merken("b" * 32); ok(not einmal.schon("a" * 32) or len(einmal._lesen()) == 1, "abgelaufene Einträge fallen heraus")

# ---- Ordner: gesperrte Dateien; Stapel und Umschlüsseln für mehrere
os.makedirs(p("o", "u"), exist_ok=True); neu("o/a.txt", b"A"); neu("o/u/b.txt", b"B"); neu("o/zu.txt", b"Z"); lesbar = O.lesbar; O.lesbar = lambda x: not x.endswith("zu.txt") and lesbar(x)
try: i = O.encrypt_folder(p("o"), p("o.trpf"), *ICH, mehr=[ANNA], fuellen=True); r = stapel.verschluesseln([p("o"), q2], W, *ICH, mehr=[BEN], angaben={"notiz": "beide"})
finally: O.lesbar = lesbar
ok(i["gesperrt"] == ["zu.txt"] and i["dateien"] == 2, "Ordner: Eine gesperrte Datei wird genannt, der Rest ist dabei")
_i, d = auf(p("o.trpf"), ANNA); ok(sorted(os.listdir(d)) == ["a.txt", "u"] and open(os.path.join(d, "u", "b.txt")).read() == "B", "… und Anna bekommt den Ordner heraus")
ok(len(r["fertig"]) == 2 and [x[0] for x in r["fehler"]] == [os.path.join(p("o"), "zu.txt")], "viele auf einmal: dasselbe")
i, d = auf(r["fertig"][1][1], BEN); ok(d == b"kurz" and i["angaben"]["notiz"] == "beide", "viele auf einmal: für mehrere, mit Notiz")
r = U.umschluesseln([p("5.trpf"), p("g.trpf")], ("neu", *FREMD), [("ich", *ICH), ("neu", *FREMD)], mehr=[ANNA]); g = os.path.getsize(p("g.trpf"))
ok(len(r["fertig"]) == 2 and auf(p("5.trpf"), ANNA)[1] == b"kurz" and auf(p("5.trpf"), FREMD)[1] == b"kurz" and bool(wirft(lambda: auf(p("5.trpf"), ICH), DecodeError)) and g == F.groessenstufe(g), "Umschlüsseln: neu für mehrere, die verborgene Größe bleibt")
echt = F.encrypt_file


def gesperrt(src, dst, *a, **k):
    if src and src.endswith("zu.txt"): raise PermissionError(13, "gesperrt", src)
    return echt(src, dst, *a, **k)


F.encrypt_file = gesperrt
try: r = O.encrypt_folder_each(p("o"), p("einzeln"), *ICH)
finally: F.encrypt_file = echt
ok(r["dateien"] == 2 and [os.path.basename(x) for x, _g in r["fehler"]] == ["zu.txt"], "jede einzeln: Eine gesperrte hält die anderen nicht auf")
print(f"\n{n - fehler}/{n} bestanden"); sys.exit(1 if fehler else 0)
