"""Der zweite Satz Zusatz-Schichten (core/zusatz2.py, laufwerk/kern/zusatz2.h): amtliche Testwerte von Camellia, SEED, LEA, Serpent und Twofish, die drei
Umsetzungen (reines Python, numpy, C) gegeneinander, OpenSSL und libgcrypt als Gegenprobe, dann Nachrichten und Dateien damit.
Schreibt mit --vektoren tests/vectors/zusatz2.json neu (dieselbe Datei prüft discord/test/zusatz397.mjs)."""
import ctypes, ctypes.util, json, os, shutil, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from tropfen import deps
from tropfen.app import jobs as J
from tropfen.core import filecrypt as F, s3 as S3, zusatz as Z1, zusatz2 as Z
from tropfen.core.primitives import clear_secret_caches
from tropfen.errors import DecodeError
from tropfen.laufwerk import kern

n = [0, 0]
def ok(x, was): n[0] += 1; n[1] += not x; print(("PASS " if x else "FAIL ") + was, flush=True)
h, VEKTOREN = bytes.fromhex, os.path.join(HERE, "vectors", "zusatz2.json")

# ---------------------------------------------------------------- amtliche Testwerte
K, P = h("0123456789abcdeffedcba987654321000112233445566778899aabbccddeeff"), h("0123456789abcdeffedcba9876543210")
ok(Z.camellia_block(Z.camellia_schluessel(K), P) == h("9acc237dff16d76c20ef7c919e3a7509"), "Camellia-256: Testwert aus RFC 3713")
ok(all(Z.seed_block(Z.seed_schluessel(h(k)), h(p)) == h(c) for k, p, c in (
    ("00" * 16, "000102030405060708090a0b0c0d0e0f", "5ebac6e0054e166819aff1cc6d346cdb"), ("000102030405060708090a0b0c0d0e0f", "00" * 16, "c11f22f20140505084483597e4370f43"),
    ("4706480851e61be85d74bfb3fd956185", "83a2f8a288641fb9a4e9a5cc2f131c7d", "ee54d13ebcae706d226bc3142cd40d4a"), ("28dbc3bc49ffd87dcfa509b11d422be7", "b41e6be2eba84a148e2eed84593c5ec7", "9b9b7bfcd1813cb95d0b3618f40f5122"))),
   "SEED: alle vier Testwerte aus RFC 4269")
ok(Z.lea_block(Z.lea_schluessel(h("0f1e2d3c4b5a69788796a5b4c3d2e1f0f0e1d2c3b4a5968778695a4b3c2d1e0f")), h("303132333435363738393a3b3c3d3e3f")) == h("d651aff647b189c13a8900ca27f9e197"), "LEA-256: Testwert aus KS X 3246")
ok(Z.serpent_block(Z.serpent_schluessel(h("80" + "00" * 31)), bytes(16)) == h("a223aa1288463c0e2be38ebd825616c0"), "Serpent-256: Testwert aus NESSIE (Satz 1, Nummer 0)")
ok(Z.twofish_block(Z.twofish_schluessel(bytes(32)), bytes(16)) == h("57ff739d4dc92c1bd7fc01700cc8216f") and Z.twofish_block(Z.twofish_schluessel(K), bytes(16)) == h("37527be0052334b89f0cfccae87cfa20"),
   "Twofish-256: Testwerte der Verfasser")
ok(all(sorted(x) == list(range(256)) for x in (Z._CAM, Z._SEED1, Z._SEED2, *Z._tabellen()["q"])) and all(sorted(x) == list(range(16)) for x in Z._SERPENT), "alle S-Boxen sind umkehrbar (kein Tippfehler)")
def anf(nr, x): w = Z._serpent_s(nr, [x & 1, x >> 1 & 1, x >> 2 & 1, x >> 3 & 1], 0, 1); return w[0] | w[1] << 1 | w[2] << 2 | w[3] << 3
ok(all(anf(i, x) == Z._SERPENT[i][x] for i in range(8) for x in range(16)), "Serpent: Rechnen auf Bitebenen gibt genau die acht S-Boxen")

# ---------------------------------------------------------------- Gegenprobe mit fremden Programmen, wo es sie gibt (Zählermodus, Zufallsschlüssel)
def strom(nr, key, iv, laenge): r = Z.VERFAHREN[nr][0](key); return b"".join(Z.VERFAHREN[nr][1](r, iv[:8] + struct.pack(">Q", i)) for i in range((laenge + 15) // 16))[:laenge]
def openssl(art, key, iv, daten, *mehr):
    p = shutil.which("openssl")
    r = subprocess.run([p, "enc", "-" + art, "-K", key.hex(), "-iv", iv.hex(), *mehr], input=daten, capture_output=True) if p else None
    return r.stdout if r and r.returncode == 0 and len(r.stdout) == len(daten) else None
key, iv = os.urandom(32), os.urandom(8) + bytes(8); fremd = openssl("camellia-256-ctr", key, iv, bytes(1000))
if fremd is None: print("     (Camellia: kein passendes OpenSSL hier)")
else: ok(strom(0, key, iv, 1000) == fremd, "Camellia-256: gleich wie OpenSSL (1000 Byte)")
try:
    gc = ctypes.CDLL(ctypes.util.find_library("gcrypt") or "libgcrypt.so.20"); gc.gcry_check_version.restype = ctypes.c_char_p; gc.gcry_check_version(None)
except (OSError, AttributeError): gc = None; print("     (kein libgcrypt hier)")
if gc:
    def gcrypt(art, key, iv, laenge):                         # GCRY_CIPHER_MODE_CTR = 6
        hd, aus = ctypes.c_void_p(), ctypes.create_string_buffer(laenge)
        if gc.gcry_cipher_open(ctypes.byref(hd), art, 6, 0): return None
        try: return aus.raw if not (gc.gcry_cipher_setkey(hd, key, ctypes.c_size_t(len(key))) or gc.gcry_cipher_setctr(hd, iv, ctypes.c_size_t(16)) or gc.gcry_cipher_encrypt(hd, aus, ctypes.c_size_t(laenge), bytes(laenge), ctypes.c_size_t(laenge))) else None
        finally: gc.gcry_cipher_close(hd)
    for nr, art, name, laenge in ((0, 312, "Camellia-256", 32), (1, 309, "SEED", 16), (3, 306, "Serpent-256", 32), (4, 10, "Twofish-256", 32)):
        gleich = True
        for _ in range(5): key, iv = os.urandom(laenge), os.urandom(8) + bytes(8); x = gcrypt(art, key, iv, 1000); gleich &= x is not None and strom(nr, key, iv, 1000) == x
        ok(gleich, f"{name}: gleich wie libgcrypt (fünf Zufallsschlüssel, je 1000 Byte)")

# ---------------------------------------------------------------- drei Umsetzungen
d = kern.bibliothek(); print("     C:", "ja" if d else kern.GRUND, "· numpy:", deps.HAS_NP); gleich = True
for laenge in (1, 7, 8, 15, 16, 17, 31, 33, 63, 64, 65, 100, 4095, 4096, 4097, 20000):
    mat, ab, daten = os.urandom(Z.LAENGE), int.from_bytes(os.urandom(8), "big"), os.urandom(laenge); p = Z.mit_python(mat, ab, daten)
    gleich &= (not deps.HAS_NP or Z.mit_numpy(mat, ab, daten) == p) and (d is None or kern.zusatz(d, mat, ab, daten, zweiter=True) == p) and Z.auflegen(mat, ab, p) == daten
ok(gleich, "reines Python, numpy und C rechnen gleich, auch über das Ende des Zählers hinweg"); haupt = os.urandom(64); m1, m2 = Z1.material(haupt), Z1.material(haupt, 2)
ok(len(m1) == 192 and len(m2) == 376 and m2[:192] == m1 and Z1.auflegen(m2, 5, daten) == Z1.auflegen(m1, 5, Z.auflegen(m2[192:], 5, daten)) and Z1.auflegen(m2, 5, Z1.auflegen(m2, 5, daten)) == daten, "Satz 2 = Satz 1 und die fünf neuen darüber")
gross = os.urandom((1 << 20) + 5); alle = kern.FAEDEN; kern.FAEDEN = 3; kern._zustand.pop("pool", None); a = Z1.auflegen(m2, 1 << 40, gross); kern.FAEDEN = 1; ok(Z1.auflegen(m2, 1 << 40, gross) == a, "auf mehreren Fäden dasselbe"); kern.FAEDEN = alle; kern._zustand.pop("pool", None)

# ---------------------------------------------------------------- Nachrichten und Dateien
geheim = os.urandom(32); raw = [S3.s3_seal(b"Hallo Welt", geheim, z) for z in (0, 1, 2)]; ok([S3.s3_oeffnen(r, geheim) for r in raw] == [(b"Hallo Welt", z) for z in (0, 1, 2)] and len({len(r) for r in raw}) == 1, "Nachrichten: ohne, mit vier und mit neun Schichten – gleich lang, jede geht auf")
def geht_nicht(f):
    try: f(); return False
    except DecodeError: return True
b = bytearray(raw[2]); b[-3] ^= 1; ok(geht_nicht(lambda: S3.s3_oeffnen(bytes(b), geheim)) and geht_nicht(lambda: S3.s3_oeffnen(raw[2], os.urandom(32))), "verändert oder falscher Schlüssel: geht nicht auf")
p = dict(raw="Grüße 新年 \U0001F600", in_fmt="auto", master1="eins eins", master2="zwei zwei", master3="drei drei", extra3=None, cal_active=False, cal_ts=None, inv=False, rev=False, until=3, out_fmt="text", zusatz=2, sr=48000, bps=1000, f0=750.0, f1=2500.0, audio_mode="bfsk")
code = J.encode_job(p)["code"]; r = J.decode_job(dict(p, raw=code)); ok(r["plain"] == p["raw"] and r["zusatz"] == 2, "ganze Nachricht hin und zurück, das Programm meldet neun Schichten")
T = tempfile.mkdtemp(); os.mkdir(os.path.join(T, "aus")); q = os.path.join(T, "q.bin"); inhalt = os.urandom(3 << 20 | 77); open(q, "wb").write(inhalt); M = ("eins", "zwei", "drei", None); clear_secret_caches()
for mehr in ((), [("a", "b", "c", None)]):
    z = os.path.join(T, "z.trpf"); info = F.encrypt_file(q, z, *M, zusatz=2, mehr=mehr); kopf = open(z, "rb").read(8); aus = F.decrypt_file(z, os.path.join(T, "aus"), "zwei", "drei", master1="eins")
    ok(kopf[7] == 2 and kopf[4] == (6 if mehr else 5) and info["zusatz"] == 2 and aus["zusatz"] == 2 and open(aus["path"], "rb").read() == inhalt, "Datei mit neun Schichten" + (", für zwei Schlüsselbunde" if mehr else "") + ": Inhalt gleich"); os.remove(aus["path"])
b = bytearray(open(z, "rb").read()); b[7] = 1; open(z, "wb").write(b); ok(geht_nicht(lambda: F.decrypt_file(z, os.path.join(T, "aus"), "zwei", "drei", master1="eins")), "Satz im Kopf verändert: geht nicht auf"); b[7] = 3; open(z, "wb").write(b)
try: F.decrypt_file(z, os.path.join(T, "aus"), "zwei", "drei", master1="eins"); ok(False, "Satz 3")
except DecodeError as ex: ok("neueres Tropfen" in str(ex), "unbekannter Satz: sagt, dass ein neueres Tropfen nötig ist")
F.encrypt_file(q, z, *M, zusatz=2); neu = os.path.join(T, "n.trpf"); F.umschluesseln(z, neu, M, ("x1", "x2", "x3", None), zusatz=0); ok(F.peek_file(neu)["zusatz"] == 2, "umschlüsseln behält die neun Schichten"); shutil.rmtree(T, ignore_errors=True)
ok([Z1.satz(x) for x in (None, False, True, 0, 1, 2, 7, "x")] == [0, 0, 1, 0, 1, 2, 2, 0], "alte Einstellung an/aus zählt weiter")

# ---------------------------------------------------------------- Vektoren für die Fassung im Browser
def fall(i, laenge): hp = bytes((i * 31 + j * 7) & 255 for j in range(64)); x = bytes((j * j + i) & 255 for j in range(laenge)); return {"haupt": hp.hex(), "zaehler": str((i * 0x123456789ABCDEF) & (1 << 64) - 1), "daten": x.hex(), "aus": Z1.auflegen(Z1.material(hp, 2), (i * 0x123456789ABCDEF) & (1 << 64) - 1, x).hex()}
faelle = [fall(i, x) for i, x in enumerate((1, 16, 33, 64, 100, 300))]
if "--vektoren" in sys.argv:                                   # Nachricht und Datei haben Zufalls-Salze: nur hier neu, sonst wird die alte geöffnet
    t = tempfile.mkdtemp(); q = os.path.join(t, "Übersicht.txt"); open(q, "wb").write(b"neun Schichten " * 40); F.encrypt_file(q, q + ".trpf", "s1 Übung", "s2 Übung", "s3 Übung", zusatz=2)
    code = J.encode_job(dict(p, raw="Neun Schichten – Grüße", master1="s1 Übung", master2="s2 Übung", master3="s3 Übung"))["code"]
    open(VEKTOREN, "w", encoding="utf-8").write(json.dumps({"auflegen": faelle, "nachricht": {"s1": "s1 Übung", "s2": "s2 Übung", "s3": "s3 Übung", "klar": "Neun Schichten – Grüße", "code": code},
                                                            "datei": {"name": "Übersicht.txt", "inhalt": (b"neun Schichten " * 40).hex(), "trpf": open(q + ".trpf", "rb").read().hex()}}, ensure_ascii=False, indent=1) + "\n"); shutil.rmtree(t)
V = json.load(open(VEKTOREN, encoding="utf-8")); N = V["nachricht"]; r = J.decode_job(dict(p, raw=N["code"], master1=N["s1"], master2=N["s2"], master3=N["s3"]))
ok(V["auflegen"] == faelle and r["plain"] == N["klar"] and r["zusatz"] == 2, "Vektoren-Datei stimmt")
print(f"\n{n[1]} FEHLER" if n[1] else f"\nALLE {n[0]} OK"); sys.exit(bool(n[1]))
