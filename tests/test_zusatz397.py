"""Zusatz-Schichten über S3 (core/zusatz.py, laufwerk/kern/zusatz.h): amtliche Testwerte der vier Normen, die drei Umsetzungen (reines Python, numpy, C)
gegeneinander, fremde Programme als Gegenprobe, dann Nachrichten und Dateien damit – auch: verändert, falscher Schlüssel, unbekannte Schichten.
Schreibt mit --vektoren tests/vectors/zusatz.json neu (dieselbe Datei prüft discord/test/zusatz397.mjs)."""
import json, os, shutil, struct, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from tropfen import deps
from tropfen.app import jobs as J
from tropfen.core import filecheck as FC, filecrypt as F, folder as O, s3 as S3, zusatz as Z
from tropfen.core.primitives import clear_secret_caches
from tropfen.errors import DecodeError
from tropfen.laufwerk import kern

n = [0, 0]
def ok(x, was):
    n[0] += 1; n[1] += not x; print(("PASS " if x else "FAIL ") + was, flush=True)
h = bytes.fromhex
VEKTOREN = os.path.join(HERE, "vectors", "zusatz.json")

# ---------------------------------------------------------------- amtliche Testwerte
klein = lambda *w: struct.pack("<%dQ" % len(w), *w)
rk = Z.kalyna_schluessel(bytes(range(64)))
ok(Z.kalyna_block(rk, bytes(range(0x40, 0x60))) == klein(0x7ab6b7e6e9906960, 0xb76822d793d8d64b, 0x02e1d73c3cc8028e, 0xd95dfefda8742efd),
   "Kalyna-256/512: Testwert aus DSTU 7624:2014 (Referenz der Verfasser)")
rk = Z.kalyna_schluessel(klein(0x38393a3b3c3d3e3f, 0x3031323334353637, 0x28292a2b2c2d2e2f, 0x2021222324252627, 0x18191a1b1c1d1e1f, 0x1011121314151617, 0x08090a0b0c0d0e0f, 0x0001020304050607))
ok(Z.kalyna_block(rk, klein(0x82d4da67277a3118, 0x078d78a1b907cdbc, 0x97845f9e1898705e, 0xe06aba796d910b2d)) == klein(0x58595a5b5c5d5e5f, 0x5051525354555657, 0x48494a4b4c4d4e4f, 0x4041424344454647),
   "Kalyna-256/512: der zweite Testwert (dort fürs Entschlüsseln)")
rk = Z.kuznyechik_schluessel(h("8899aabbccddeeff0011223344556677fedcba98765432100123456789abcdef"))
ok([k.to_bytes(16, "big").hex() for k in rk[2:4] + rk[8:]] == ["db31485315694343228d6aef8cc78c44", "3d4553d8e9cfec6815ebadc40a9ffd04", "bb44e25378c73123a5f32f73cdb6e517",
                                                             "72e9dd7416bcf45b755dbaa88e4a4043"], "Kuznyechik: Rundenschlüssel aus RFC 7801")
ok(Z.kuznyechik_block(rk, h("1122334455667700ffeeddccbbaa9988")) == h("7f679d90bebc24305a468d42b9d4edcd"), "Kuznyechik: Testwert aus RFC 7801")
strom = b"".join(Z.kuznyechik_block(rk, h("1234567890abcef0") + struct.pack(">Q", i)) for i in range(4))
klar = h("1122334455667700ffeeddccbbaa9988" "00112233445566778899aabbcceeff0a" "112233445566778899aabbcceeff0a00" "2233445566778899aabbcceeff0a0011")
ok(Z._xor(klar, strom).hex() == "f195d8bec10ed1dbd57b5fa240bda1b8" "85eee733f6a13e5df33ce4b33c45dee4" "a5eae88be6356ed3d5e877f13564a3a5" "cb91fab1f20cbab6d1c6d15820bdba73",
   "Kuznyechik im Zählermodus: vier Blöcke aus GOST R 34.13-2015")
k = h("0123456789abcdeffedcba9876543210"); ok(Z.sm4_block(Z.sm4_schluessel(k), k) == h("681edf34d206965e86b3e94f536e4246"), "SM4: Testwert aus GB/T 32907-2016")
b, rk = k, Z.sm4_schluessel(k)
for _ in range(1000): b = Z.sm4_block(rk, b)
ok(b != k and len(b) == 16, "SM4: tausendmal hintereinander bleibt es stabil")
ok(Z.aria_block(Z.aria_schluessel(bytes(range(32))), h("00112233445566778899aabbccddeeff")) == h("f92bd7c79fb72e2f2b8f80c1972d24fc"), "ARIA-256: Testwert aus RFC 5794")
ok(all(sorted(x) == list(range(256)) for x in (*Z._KAL, Z._KUZ, Z._SM4, Z._ARIA1, Z._ARIA2)), "alle S-Boxen sind umkehrbar (kein Tippfehler)")

# ---------------------------------------------------------------- Gegenprobe mit fremden Programmen, wo es sie gibt
def openssl(art, key, iv, daten):
    p = shutil.which("openssl")
    if not p: return None
    r = subprocess.run([p, "enc", "-" + art, "-K", key.hex(), "-iv", iv.hex()], input=daten, capture_output=True)
    return r.stdout if r.returncode == 0 and len(r.stdout) == len(daten) else None
for name, art, sch, block, laenge in (("ARIA-256", "aria-256-ctr", Z.aria_schluessel, Z.aria_block, 32), ("SM4", "sm4-ctr", Z.sm4_schluessel, Z.sm4_block, 16)):
    key, iv, daten = os.urandom(laenge), os.urandom(8) + bytes(8), os.urandom(1000)
    fremd = openssl(art, key, iv, daten)
    if fremd is None: print(f"     ({name}: kein passendes OpenSSL hier)"); continue
    r = sch(key); strom = b"".join(block(r, iv[:8] + struct.pack(">Q", i)) for i in range(63))
    ok(Z._xor(daten, strom[:1000]) == fremd, f"{name}: Zählermodus gleich wie OpenSSL (Zufallsschlüssel, 1000 Byte)")

# ---------------------------------------------------------------- drei Umsetzungen
d = kern.bibliothek(); print("     C:", "ja" if d else kern.GRUND, "· numpy:", deps.HAS_NP)
gleich = True
for laenge in (1, 7, 8, 15, 16, 17, 31, 32, 33, 63, 64, 100, 4095, 4096, 4097, 20000):
    mat, ab, daten = os.urandom(Z.LAENGE), int.from_bytes(os.urandom(8), "big"), os.urandom(laenge); p = Z.mit_python(mat, ab, daten)
    gleich &= (not deps.HAS_NP or Z.mit_numpy(mat, ab, daten) == p) and (d is None or kern.zusatz(d, mat, ab, daten) == p) and Z.auflegen(mat, ab, p) == daten
ok(gleich, "reines Python, numpy und C: gleich bei 16 Längen, zweimal auflegen = Original")
if deps.HAS_NP and d is not None:
    faeden, kern.FAEDEN = kern.FAEDEN, 4; mat, daten = os.urandom(Z.LAENGE), os.urandom((1 << 20) + 77)
    ok(kern.zusatz(d, mat, (1 << 64) - 9, daten) == Z.mit_numpy(mat, (1 << 64) - 9, daten), "große Daten auf mehreren Kernen, Zähler läuft über 2^64: gleich"); kern.FAEDEN = faeden
teile = Z.material(bytes(64)); ok(len(teile) == 192 and len({teile[a:b] for a, b in ((0, 32), (32, 64), (88, 120), (128, 144), (152, 184))}) == 5, "jede Chiffre hat einen eigenen Schlüssel")
alt = kern._zustand.get("d"), deps.HAS_NP
kern._zustand["d"], deps.HAS_NP = None, False
try: Z.auflegen(bytes(192), 0, bytes(Z.GRENZE_PYTHON + 1)); meldung = ""
except RuntimeError as e: meldung = str(e)
ok("numpy" in meldung and Z.auflegen(bytes(192), 0, bytes(40)) == Z.mit_python(bytes(192), 0, bytes(40)), "ohne C und numpy: Kleines geht, bei Großem eine klare Meldung"); kern._zustand["d"], deps.HAS_NP = alt

# ---------------------------------------------------------------- Nachrichten
P = dict(raw="Hallo Teng – geheim! äöü", until=3, master1="Kx7#mQ2vT9", master2="Yb3&fH6jD1", master3="Pq9!sW2eN4", extra3=None, cal_active=False, cal_ts=None, inv=False, rev=False)
mit, ohne = J.encode_job(dict(P, zusatz=1))["code"], J.encode_job(dict(P, zusatz=0))["code"]
r1, r0 = J.decode_auto(dict(P, raw=mit)), J.decode_auto(dict(P, raw=ohne))
ok(r1["plain"] == P["raw"] and r1["zusatz"] == 1 and "Zusatz-Schichten" in r1["info"], f"Nachricht mit Zusatz-Schichten: {r1['info']}")
ok(r0["plain"] == P["raw"] and r0["zusatz"] == 0 and "Zusatz" not in r0["info"], "ohne sie bleibt alles wie bisher")
ok(len(mit) == len(ohne), "gleich lang: von außen ist nicht zu sehen, ob sie an sind")
try: J.decode_auto(dict(P, raw=mit, master3="falsch")); m = ""
except DecodeError as e: m = str(e)
ok("Prüfsumme" in m, "falscher Schlüssel: dieselbe klare Meldung wie sonst")
i = len(mit) - 40; kaputt = mit[:i] + ("q" if mit[i] != "q" else "w") + mit[i + 1:]
try: J.decode_auto(dict(P, raw=kaputt)); m = ""
except DecodeError as e: m = str(e)
ok("Prüfsumme" in m, "ein verändertes Zeichen: abgelehnt (der HMAC geht über das Ergebnis der Zusatz-Schichten)")
ok(J.decode_auto(dict(P, raw=J.encode_job(dict(P, until=2, zusatz=1))["code"]))["zusatz"] == 0, "nur S1 + S2: die Zusatz-Schichten gehören zu S3 und bleiben weg")
roh = os.urandom(300); s = S3.s3_seal(roh, b"x" * 64, 1); ok(S3.s3_oeffnen(s, b"x" * 64) == (roh, 1) and S3.s3_open(s, b"x" * 64) == roh, "S3 direkt: Inhalt und Kennzeichen")

# ---------------------------------------------------------------- Dateien
T = tempfile.mkdtemp(prefix="zusatz397-"); p = lambda x: os.path.join(T, x)
inhalt = os.urandom((2 << 20) + 12345); open(p("a.bin"), "wb").write(inhalt); K = (P["master1"], P["master2"], P["master3"])
for schutz in (0, 1):
    info = F.encrypt_file(p("a.bin"), p("a.trpf"), *K, schutz=schutz, zusatz=1); kopf = F.peek_file(p("a.trpf"))
    F.decrypt_file(p("a.trpf"), None, K[1], K[2], dst=p("a.zur"), master1=K[0])
    ok(open(p("a.zur"), "rb").read() == inhalt and kopf["version"] == info["version"] == 5 and kopf["zusatz"] == 1 and kopf["schutz"] == schutz, f"Datei mit Zusatz-Schichten (Version 5, Fehlerschutz {schutz})")
b0 = F.encrypt_bytes(inhalt, "a.bin", *K); ok(b0[4] == 3 and b0[7] == 0, "ohne Zusatz-Schichten bleibt es Version 3")
b = bytearray(F.encrypt_bytes(inhalt[:5000], "a.bin", *K, zusatz=1)); ok(b[4:8] == bytes([5, 3, 1 if b[6] else 0, 1]), "im Kopf steht, welche Schichten es sind")
def auf(daten):
    open(p("x.trpf"), "wb").write(bytes(daten))
    try: F.decrypt_file(p("x.trpf"), None, K[1], K[2], dst=p("x.zur"), master1=K[0]); return ""
    except DecodeError as e: return str(e)
def mit_byte(stelle, wert): c = bytearray(b); c[stelle] = wert; return c
ok("nicht kennt" in auf(mit_byte(7, 3)), "unbekannte Schichten (Nummer 3): sagt, dass ein neueres Tropfen nötig ist")
ok("beschädigt" in auf(mit_byte(7, 0)) and auf(mit_byte(4, 3)) and auf(mit_byte(-60, b[-60] ^ 1)), "Kopf oder Inhalt verändert: abgelehnt")
ok(auf(b) == "", "die unveränderte geht auf")
open(p("k.trpf"), "wb").write(bytes(b[:len(b) - 40])); x = FC.pruefen(p("k.trpf"), [("Ich", *K, None)]); ok(x["zustand"] == "abgeschnitten", f"Datei-Prüfung liest auch Version 5: {x['zustand']}")
os.makedirs(p("ordner/tief")); open(p("ordner/tief/x.txt"), "w").write("x" * 3000)
O.encrypt_folder(p("ordner"), p("o.trpf"), *K, zusatz=1); F.decrypt_file(p("o.trpf"), None, K[1], K[2], dst=p("o"), master1=K[0]); ok(open(p("o/tief/x.txt")).read() == "x" * 3000, "Ordner mit Zusatz-Schichten: hin und zurück")

# ---------------------------------------------------------------- gemeinsame Vektoren mit JavaScript
if "--vektoren" in sys.argv:
    mat, daten = bytes(i * 7 & 255 for i in range(192)), bytes(range(100))
    json.dump({"auflegen": [dict(mat=mat.hex(), zaehler=str(z), daten=daten.hex(), aus=Z.mit_python(mat, z, daten).hex()) for z in (0, 5, 3 << 24, (1 << 64) - 2)],
               "material": dict(haupt=bytes(range(64)).hex(), aus=Z.material(bytes(range(64))).hex()),
               "nachricht": dict(s1=P["master1"], s2=P["master2"], s3=P["master3"], klar=P["raw"], code=mit),
               "datei": dict(name="gruß.txt", inhalt=("Zusatz-Schichten " * 400).encode().hex(), trpf=F.encrypt_bytes(("Zusatz-Schichten " * 400).encode(), "gruß.txt", *K, mtime=1798372800, zusatz=1).hex())},
              open(VEKTOREN, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
V = json.load(open(VEKTOREN, encoding="utf-8"))
ok(all(Z.auflegen(h(v["mat"]), int(v["zaehler"]), h(v["daten"])).hex() == v["aus"] for v in V["auflegen"]) and Z.material(h(V["material"]["haupt"])).hex() == V["material"]["aus"], "gespeicherte Vektoren: Schlüsselströme und Schlüssel")
ok(J.decode_auto(dict(P, raw=V["nachricht"]["code"]))["plain"] == V["nachricht"]["klar"], "gespeicherte Vektoren: Nachricht")
open(p("v.trpf"), "wb").write(h(V["datei"]["trpf"])); F.decrypt_file(p("v.trpf"), None, K[1], K[2], dst=p("v"), master1=K[0]); ok(open(p("v"), "rb").read().hex() == V["datei"]["inhalt"], "gespeicherte Vektoren: Datei")
t = time.monotonic(); Z.auflegen(bytes(192), 0, bytes(4 << 20)); print(f"     Tempo hier: {4 / (time.monotonic() - t):.0f} MB/s")
clear_secret_caches(); shutil.rmtree(T)
print(f"\n{n[1]} FEHLER" if n[1] else f"\nALLE {n[0]} OK"); sys.exit(1 if n[1] else 0)
