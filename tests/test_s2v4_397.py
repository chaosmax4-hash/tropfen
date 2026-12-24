"""3.9.7 S2 Generation 4 (Grok E1, E5, E6): Salt der S2-Wurzel je Schlüsselbund, Schlüssel-Bindung, Länge in 64er-Schritten.
   Geprüft: Wurzel hängt an Master S1 UND S2; Kennzeichen spart die zweite Ableitung; alte Nachrichten bleiben lesbar;
   der ANGRIFF, vor dem die Bindung schützt, wird wirklich gebaut (eine Nachricht, deren Poly1305 mit zwei Schlüsselbunden
   stimmt) und abgewiesen; Dateien (.trpf v3) genauso; klare Meldungen; unter S3 verrät die Datei nichts über S1/S2.
   Aufruf: python3 tests/test_s2v4_397.py"""
import json, os, secrets, struct, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
import altdatei
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(1, os.path.join(HERE, "stubs_nacl"))
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
from tropfen.app import jobs
from tropfen.core import filecrypt as F, kdf, s2
from tropfen.core.backends import _xdec, _xenc
from tropfen.core.codec import b32_qwertz_decode
from tropfen.core.primitives import clear_secret_caches
from tropfen.errors import CryptoError, DecodeError
fails = 0; T0 = time.time()


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n + f"   [{time.time() - T0:.0f}s]", flush=True); fails += not c


P = lambda text, u, m1="Anna-S1", m2="Kätzchen 2", m3="drei", **kw: dict(dict(raw=text, until=u, master1=m1, master2=m2, master3=m3, extra3=None,
                                                                            cal_active=False, cal_ts=None, inv=False, rev=False, in_fmt="text"), **kw)


def fehler(fn):
    try: fn(); return ""
    except Exception as e: return f"{type(e).__name__}: {e}"


# ---------------------------------------------------------------- Wurzel: Salt je Schlüsselbund
a = kdf.kdf_root2("Kätzchen 2", "Anna-S1"); b = kdf.kdf_root2("Kätzchen 2", "Bert-S1"); alt = kdf.kdf_root("S2", "Kätzchen 2")
ok(len({a, b, alt}) == 3 and len(a) == 64, "gleicher Master S2, anderer Master S1 -> andere Wurzel (eine Liste häufiger Passwörter passt nicht mehr für alle)")
ok(kdf.kdf_root2("Ka\u0308tzchen 2", "Anna\u2010S1") != a and kdf.kdf_root2("Ka\u0308tzchen 2", "Anna-S1") == a, "Schreibweise mit zusammengesetzten Zeichen ergibt dieselbe Wurzel (NFKC)")
clear_secret_caches()

# ---------------------------------------------------------------- Kennzeichen: nur so viele Ableitungen wie nötig
zahl = {"neu": 0, "alt": 0}
r2, r1 = kdf.kdf_root2, kdf.kdf_root
jobs.kdf_root2 = lambda *x: (zahl.__setitem__("neu", zahl["neu"] + 1), r2(*x))[1]
jobs.kdf_root = lambda st, m: (zahl.__setitem__("alt", zahl["alt"] + (st == "S2")), r1(st, m))[1]
code = jobs.encode_job(P("Treffen um 8", 2))["code"]; roh = b32_qwertz_decode(code)
ok(s2.s2_neu(roh) and zahl == {"neu": 1, "alt": 0}, "neue Nachricht: Generation 4 mit Kennzeichen")
zahl.update(neu=0, alt=0); r = jobs.decode_job(P(code, 2))
ok(r["plain"] == "Treffen um 8" and "S2 v4" in r["info"] and zahl == {"neu": 1, "alt": 0}, f"… Entschlüsseln rechnet nur die neue Wurzel ({r['info']})")
ok(sum(s2.s2_neu(secrets.token_bytes(24)) for _ in range(60000)) < 12, "zufällige Nonces (alte Nachrichten) tragen das Kennzeichen praktisch nie")
V = json.load(open(os.path.join(HERE, "vectors", "tropfen-vectors.json"), encoding="utf-8"))
kr = V["keyrings"]["default"]; t3 = next(t for t in V["text"] if t.get("generation") == 3 and t["keyring"] == "default" and t["stage"] == 2)
zahl.update(neu=0, alt=0); r = jobs.decode_job(P(t3["code"], 2, kr["s1_master"], kr["s2_master"]))
ok(r["plain"] == t3["plain"] and "S2 v3" in r["info"] and zahl == {"neu": 0, "alt": 1}, "Nachricht aus Tropfen 3.0 bis 3.9.6 bleibt lesbar, ohne die neue Wurzel zu rechnen")

# ---------------------------------------------------------------- Meldungen
e = fehler(lambda: jobs.decode_job(P(code, 2, m1="falsch"))); ok("Master S1 oder Master S2 falsch" in e, "falscher Master S1 -> " + e[:110])
e = fehler(lambda: jobs.decode_job(P(code, 2, m2="falsch"))); ok("Master S1 oder Master S2 falsch" in e, "falscher Master S2 -> gleiche Meldung (mehr lässt sich nicht wissen)")
e = fehler(lambda: jobs.decode_job(P(code, 2, cal_active=True, cal_ts=0))); ok("Kalender" in e and "Master S1" not in e, "nur der Kalender falsch -> genau das gesagt: " + e[13:120])
c3 = jobs.encode_job(P("Treffen um 8", 3))["code"]
e = fehler(lambda: jobs.decode_job(P(c3, 3, m1="falsch"))); ok("S3 stimmt, aber S2 passt nicht – Master S1 oder Master S2 falsch" in e, "Stufe 3, Master S1 falsch -> S3 stimmt, S1 oder S2 nicht")
jobs.kdf_root2, jobs.kdf_root = r2, r1

# ---------------------------------------------------------------- Länge: nur noch 64er-Schritte
w = secrets.token_bytes(64)
laengen = [len(s2.s2_seal("x" * n, w)) for n in range(1, 400)]
ok(all((x - 24 - 16) % 64 == 0 for x in laengen) and len(set(laengen)) == 7 and all(s2.s2_open(s2.s2_seal("ä" * n, w), w) == "ä" * n for n in (0, 1, 15, 47, 63, 64, 500)),
   f"Länge verrät nur Schritte von 64 Byte ({len(set(laengen))} Längen für 1 bis 399 Byte Text; vorher war fast jedes Byte sichtbar)")


# ---------------------------------------------------------------- Der Angriff: EINE Nachricht, gültig unter ZWEI Schlüsseln
def hchacha20(key, n16):
    st = list(struct.unpack("<4I", b"expand 32-byte k") + struct.unpack("<8I", key) + struct.unpack("<4I", n16)); M = 0xFFFFFFFF
    rot = lambda v, c: ((v << c) & M) | (v >> (32 - c))
    def q(i, j, k, l):
        st[i] = (st[i] + st[j]) & M; st[l] = rot(st[l] ^ st[i], 16); st[k] = (st[k] + st[l]) & M; st[j] = rot(st[j] ^ st[k], 12)
        st[i] = (st[i] + st[j]) & M; st[l] = rot(st[l] ^ st[i], 8); st[k] = (st[k] + st[l]) & M; st[j] = rot(st[j] ^ st[k], 7)
    for _ in range(10):
        for x in ((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15), (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)): q(*x)
    return struct.pack("<8I", *(st[i] for i in (0, 1, 2, 3, 12, 13, 14, 15)))


def strom(key, nonce, n):
    """XChaCha20-Schlüsselstrom ab Block 0: die ersten 32 Byte sind der Poly1305-Schlüssel (r, s), ab Byte 64 der Text"""
    sub = hchacha20(key, nonce[:16])
    return Cipher(algorithms.ChaCha20(sub, struct.pack("<I", 0) + b"\0" * 4 + nonce[16:]), None).encryptor().update(bytes(n))


PRIM = (1 << 130) - 5


def poly(rs, daten):
    r = int.from_bytes(rs[:16], "little") & 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF; h = 0
    for i in range(0, len(daten), 16): h = (h + int.from_bytes(daten[i:i + 16] + b"\1", "little")) * r % PRIM
    return h, r


def doppelt(k1, k2, nonce, aad, anfang1):
    """Chiffrat (Länge Vielfaches von 16), das unter k1 UND k2 einen gültigen Poly1305-Wert hat. anfang1: so beginnt der
       Klartext unter k1. Ein 16-Byte-Block wird so gewählt, dass beide Prüfsummen gleich werden (lineare Gleichung mod p)."""
    pad = lambda b: b + bytes(-len(b) % 16)
    s1, s2_ = strom(k1, nonce, 64 + 4096), strom(k2, nonce, 64 + 4096)
    vorn = bytes(x ^ y for x, y in zip(anfang1, s1[64:]))
    for versuch in range(4000):
        c = vorn + struct.pack("<QQ", versuch, 7)                  # fester Teil + Zähler (mischt neu, falls die Lösung nicht passt)
        lang = len(c) + 16
        kopf, ende = pad(aad) + c, struct.pack("<QQ", len(aad), lang)
        h1, r1_ = poly(s1[:32], kopf); h2, r2_ = poly(s2_[:32], kopf); e = int.from_bytes(ende + b"\1", "little")
        # t_i = ((h_i + X) * r_i + e) * r_i + s_i, X = 2^128 + x   ->   t_1 = t_2 (mod 2^128)
        a1, a2 = r1_ * r1_ % PRIM, r2_ * r2_ % PRIM
        b1, b2 = (h1 * a1 + e * r1_) % PRIM, (h2 * a2 + e * r2_) % PRIM
        z1, z2 = int.from_bytes(s1[16:32], "little"), int.from_bytes(s2_[16:32], "little")
        inv = pow((a1 - a2) % PRIM, PRIM - 2, PRIM)
        for d in range(-4, 5):                                      # Unterschied der gekürzten Werte: ein Vielfaches von 2^128
            X = (b2 - b1 + z2 - z1 + d * (1 << 128)) * inv % PRIM
            x = X - (1 << 128)
            if not 0 <= x < 1 << 128: continue
            ct = c + x.to_bytes(16, "little")
            t1 = ((X * a1 + b1) % PRIM + z1) % (1 << 128); t2 = ((X * a2 + b2) % PRIM + z2) % (1 << 128)
            if t1 == t2: return ct + t1.to_bytes(16, "little")
    return None


ok(_xenc(b"probe" * 9, b"A", bytes(24), bytes(32))[:45] == bytes(x ^ y for x, y in zip(b"probe" * 9, strom(bytes(32), bytes(24), 200)[64:])), "Nachbau des Schlüsselstroms stimmt mit libsodium überein")
wa, wb = secrets.token_bytes(64), secrets.token_bytes(64)            # zwei Schlüsselbunde, beide dem Angreifer bekannt
z = secrets.token_bytes(22); nonce = z + s2._kennzeichen(z)
# --- wie S2 der Generation 3 (ohne Bindung): die Nachricht geht mit BEIDEN auf
k1, k2 = s2._s2_msg_key(wa, nonce, s2.S2_CONTEXT3), s2._s2_msg_key(wb, nonce, s2.S2_CONTEXT3)
böse = doppelt(k1, k2, nonce, s2.S2_CONTEXT3, bytes([3, 8]) + bytes(8) + b"Treffen um 8 Uhr morgen".ljust(38))
beide = [fehler(lambda k=k: _xdec(böse, s2.S2_CONTEXT3, nonce, k)) for k in (k1, k2)] if böse else ["-"]
ok(böse is not None and beide == ["", ""], "Angriff nachgebaut: EIN Chiffrat, das XChaCha20-Poly1305 mit zwei verschiedenen Schlüsseln annimmt")
# --- Generation 4: derselbe Angriff scheitert an der Bindung
k1, k2 = s2._s2_msg_key(wa, nonce), s2._s2_msg_key(wb, nonce)
anf = b"\4" + s2._s2_bindung(wa, nonce) + bytes([14]) + bytes(14)
böse = doppelt(k1, k2, nonce, s2.S2_CONTEXT, anf)
ok(böse is not None and [fehler(lambda k=k: _xdec(böse, s2.S2_CONTEXT, nonce, k)) for k in (k1, k2)] == ["", ""], "auch mit Generation 4 stimmt Poly1305 unter beiden …")
e1, e2 = fehler(lambda: s2.s2_open(nonce + böse, wa)), fehler(lambda: s2.s2_open(nonce + böse, wb))
ok("Bindung" not in e1 and "Bindung passt nicht" in e2, "… aber S2 nimmt sie nur mit EINEM Schlüsselbund an (Bindung)")

# ---------------------------------------------------------------- Dateien (.trpf Version 3)
d = tempfile.mkdtemp(); q = os.path.join(d, "a.txt"); open(q, "wb").write(b"Geheimer Brief\n" * 9000)
for stufe in (2, 3):
    z_ = os.path.join(d, f"a{stufe}.trpf")
    with altdatei.stufe(stufe): F.encrypt_file(q, z_, "Anna-S1", "Kätzchen 2", "drei")
    i = F.decrypt_file(z_, None, "Kätzchen 2", "drei", None, dst=os.path.join(d, "x"), master1="Anna-S1")
    ok(open(os.path.join(d, "x"), "rb").read() == open(q, "rb").read(), f"Datei Stufe {stufe}: hin und zurück"); os.remove(os.path.join(d, "x"))
    e = fehler(lambda: F.decrypt_file(z_, None, "Kätzchen 2", "drei", None, dst=os.path.join(d, "x"), master1="falsch"))
    ok("Master S1" in e and "Master S2" in e and not os.path.exists(os.path.join(d, "x")), f"Datei Stufe {stufe}, Master S1 falsch -> {e[13:110]}")
z2 = os.path.join(d, "a2.trpf"); echt = F._Keys.__init__


def fremd(self, *x, **kw): echt(self, *x, **kw); self.bindung = bytes(32)


F._Keys.__init__ = fremd
e = fehler(lambda: F.decrypt_file(z2, None, "Kätzchen 2", "drei", None, dst=os.path.join(d, "x"), master1="Anna-S1")); F._Keys.__init__ = echt
ok("Prüfung fehlgeschlagen" in e, "Datei: passt nur die Bindung nicht, wird sie abgelehnt")
kopf = open(os.path.join(d, "a3.trpf"), "rb").read(); K = F._Keys(3, "Kätzchen 2", "drei", None, kopf[12:36], kopf[60:92], kopf[92:116], master1="Anna-S1", n1=kopf[36:60])
ok(K.bindung not in kopf and K.bindung[:8] not in kopf, "Stufe 3: die Bindung steht nirgends lesbar in der Datei (Master S1/S2 sind erst prüfbar, wenn S3 geöffnet ist)")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
