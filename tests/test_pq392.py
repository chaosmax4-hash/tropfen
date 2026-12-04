"""3.9.2: Schlüsseltausch der Direktverbindung mit ML-KEM-1024 (NIST-Stufe 5), wenn beide Seiten es können – sonst wie
   bisher ML-KEM-768 (ältere Gegenstellen). ML-KEM-1024 in reinem Python gegen „cryptography“ (OpenSSL) geprüft.
   Aufruf: python3 test_pq392.py [Tropfen-Ordner]"""
import sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
import numpy as np
from loadmod import load
import funk_sim as fs_
import live_sim
N = load(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".."), "NEW")
from tropfen.core import mlkem_py as P, linkkeys as LK
import tropfen.audio.link as LINK
fails = 0
T0 = time.time()
FS = 24000


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    if not c: fails += 1


# ---- ML-KEM-1024 in Python gegen OpenSSL ----
try:
    from cryptography.hazmat.primitives.asymmetric import mlkem as C
    C.MLKEM1024PrivateKey.generate()
    seed = bytes(range(64))
    c, p = C.MLKEM1024PrivateKey.from_seed_bytes(seed), P.MLKEM1024PrivateKey.from_seed_bytes(seed)
    ek = p.public_key().public_bytes_raw()
    ok(len(ek) == 1568 and ek == c.public_key().public_bytes_raw(), "ML-KEM-1024: Schlüssel aus Seed wie OpenSSL (1568 Byte)")
    ss, ct = P.MLKEM1024PublicKey.from_public_bytes(c.public_key().public_bytes_raw()).encapsulate()
    ok(len(ct) == 1568 and c.decapsulate(ct) == ss, "ML-KEM-1024: Python kapselt, OpenSSL entkapselt")
    ss2, ct2 = C.MLKEM1024PublicKey.from_public_bytes(ek).encapsulate()
    ok(p.decapsulate(ct2) == ss2, "ML-KEM-1024: OpenSSL kapselt, Python entkapselt")
    bad = bytearray(ct2); bad[3] ^= 1
    ok(p.decapsulate(bytes(bad)) == c.decapsulate(bytes(bad)) != ss2, "ML-KEM-1024: implizite Zurückweisung wie OpenSSL")
except Exception as e:
    print("SKIP OpenSSL-Vergleich:", e)
sk, ek = LK.kem_new(1024); ss, ct = LK.kem_encaps(ek)
ok(len(ek) == 1568 and LK.kem_level(len(ek)) == 1024 and LK.kem_decaps(sk, ct, 1024) == ss, "kem_new/kem_encaps/kem_decaps mit Stufe 1024")


# ---- Direktverbindung: Aushandlung ----
def keys(m1, m2):
    return N.LinkKeys(m1, m2, "m3", b"\x05" * 16, N.bundle_fingerprint(m1, m2, "m3", b"\x05" * 16))


class Chan:
    def __init__(self, seed): self.r = np.random.default_rng(seed)
    def __call__(self, x): return fs_.soundcard(fs_.fm_channel(x, FS, 32, rng=self.r), FS, ppm=20, rng=self.r)


def ev(st, kind):
    return [d for _t, (k, d) in st.events if k == kind]


def tausch(tag):
    A = live_sim.SimStation("A", N.LinkEngine(FS, keys("a" + tag, "a" + tag), kex=True))
    B = live_sim.SimStation("B", N.LinkEngine(FS, keys("b" + tag, "b" + tag), kex=True))
    A.eng.connect()
    live_sim.run(A, B, Chan(1), Chan(2), 200, until=lambda: A.eng.connected and B.eng.connected and A.eng.sas and B.eng.sas)
    return A, B


A, B = tausch("1")
sa, sb = ev(A, "link_sas"), ev(B, "link_sas")
ok(A.eng.connected and B.eng.connected and A.eng.kem_used and B.eng.kem_used and A.eng.kem_level == B.eng.kem_level == 1024
   and sa and sb and sa[0]["code"] == sb[0]["code"] and sa[0]["kem"] == 1024,
   f"beide 3.9.2: Tausch mit X25519 + ML-KEM-1024, gleicher Vergleichscode {A.eng.sas}")
ok(any("ML-KEM-1024" in d["text"] for d in ev(A, "link")), "Anzeige nennt ML-KEM-1024")

# ältere rufende Seite (kennt „kem1024“ nicht) -> annehmende Seite bleibt bei ML-KEM-768
orig = LINK._js
LINK._js = lambda obj: orig({k: v for k, v in obj.items() if k != "kem1024"})
try:
    A, B = tausch("2")
finally:
    LINK._js = orig
ok(A.eng.connected and B.eng.connected and A.eng.kem_used and A.eng.kem_level == B.eng.kem_level == 768 and A.eng.sas == B.eng.sas,
   "ältere Gegenstelle (ohne ML-KEM-1024): Tausch wie bisher mit ML-KEM-768")
print("ALLES OK" if not fails else f"{fails} FEHLER")
sys.exit(1 if fails else 0)
