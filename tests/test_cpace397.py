"""3.9.7 (Sicherheitsprüfung E2): die Direktverbindung erkennt den gemeinsamen Schlüsselbund mit CPace.

   1) CPace-Bausteine gegen den offiziellen Testvektor (IETF draft-irtf-cfrg-cpace, Anhang B.1: X25519 + SHA-512):
      generator_string, Generator G, ya·G, yb·G, K, lv_cat. Elligator 2 gegen die Kurvengleichung (beide Zweige) und –
      falls PyNaCl da ist – gegen libsodium (crypto_core_ed25519_from_uniform).
   2) Über die Luft: der Ruf trägt weder die Kennung noch einen Prüfwert aus dem Schlüsselbund (Prüfsumme = Nullen),
      die Annahme keine Kennung; zwei Rufe mit demselben Schlüsselbund sehen völlig verschieden aus (nichts Festes zum
      Wiedererkennen oder Raten). Der Mitschnitt eines erfolgreichen Aufbaus enthält nichts, was aus der Wurzel allein
      folgt (Kennung, CPace-Passwort, Generator, statischer HMAC).
   3) Ein falscher Rufer (anderes Passwort) bekommt zwar eine Annahme, aber keine Verbindung; die annehmende Seite
      verbindet nie mit ihm."""
import hashlib, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
try:
    import nacl.bindings as _nb
    ECHT_SODIUM = hasattr(_nb, "crypto_core_ed25519_from_uniform")
except ImportError:                                            # wie die anderen Tests: Ersatz für XChaCha (nur Testlauf)
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl")); ECHT_SODIUM = False
from tropfen.core import linkkeys as L

fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True)
    if not c: fails += 1


P, A = 2 ** 255 - 19, 486662

# ---------------------------------------------------------------- 1) offizieller Testvektor
CI = bytes.fromhex("0b415f696e69746961746f720b425f726573706f6e646572")
SID = bytes.fromhex("7e4b4791d6a8ef019b936c79fb7f2c57")
gs = L.cpace_generator_string(b"Password", CI, SID)
ok(len(gs) == 170 and gs[:9] == b"\x08CPace255" and gs[9:18] == b"\x08Password" and gs[18] == 109 and gs[19:128] == bytes(109),
   "generator_string: DSI, PRS, 109 Füllbytes, CI, sid (Anhang B.1.1)")
g = L.cpace_generator(b"Password", CI, SID)
ok(g.hex() == "d04bf6d41f6a289632a2e929fa29bebd51092512a7829fdde7d314b62f05a73f", "Generator G wie im Entwurf")
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey as XP
ya = XP.from_private_bytes(bytes.fromhex("21b4f4bd9e64ed355c3eb676a28ebedaf6d8f17bdc365995b319097153044080"))
yb = XP.from_private_bytes(bytes.fromhex("848b0779ff415f0af4ea14df9dd1d3c29ac41d836c7808896c4eba19c51ac40a"))
Ya, Yb = L.x25519_shared(ya, g), L.x25519_shared(yb, g)
ok(Ya.hex() == "1d13c89278cdadd826f6d8d7f887701430f8380ddc17611cdd6dc989ce0c9f32"
   and Yb.hex() == "248cccf6d5cdc3646f0ad593f9e6cef4e69d4945f8372e623512ecea32185623", "ya·G und yb·G wie im Entwurf")
ok(L.x25519_shared(ya, Yb) == L.x25519_shared(yb, Ya)
   and L.x25519_shared(ya, Yb).hex() == "5b067effbdc0b2a0e1d907b21ebb25cfedb96a852179a847c37e43ee71322c6b", "K wie im Entwurf (beide Seiten)")
ok(L.cpace_lv_cat(b"1234", b"5", b"", b"678").hex() == "043132333401350003363738", "lv_cat wie im Entwurf (Anhang A.1.4)")
long_prs = bytes(range(200))                                   # Länge ≥ 128: zweibytiges LEB128, keine Füllbytes
gl = L.cpace_generator_string(long_prs, CI, SID)
ok(gl[9:11] == b"\xc8\x01" and gl[11:211] == long_prs and gl[211] == 0, "lange PRS: Länge als LEB128 (2 Byte), keine Füllbytes")


def on_curve(x):                                               # x³ + A·x² + x ist ein Quadrat -> Punkt auf der Kurve
    v = (x * x * x + A * x * x + x) % P
    return v == 0 or pow(v, (P - 1) // 2, P) == 1


zweige, bad = [0, 0], 0
for i in range(400):
    u = int.from_bytes(hashlib.sha256(b"e2-%d" % i).digest(), "little") & ((1 << 255) - 1)
    x = L.elligator2_curve25519(u)
    x1 = (-A) * pow(2 * u * u + 1, P - 2, P) % P
    zweige[x != x1] += 1
    if not on_curve(x) or not (x == x1 or x == (-x1 - A) % P): bad += 1
ok(bad == 0 and min(zweige) > 100, f"Elligator 2: 400 Werte auf der Kurve, beide Zweige ({zweige[0]}/{zweige[1]})")
if ECHT_SODIUM:
    def _xdbl(x):
        return (x * x - 1) ** 2 % P * pow(4 * x * (x * x + A * x + 1) % P, P - 2, P) % P
    diff = 0
    for i in range(300):
        r = bytearray(hashlib.sha256(b"sodium-%d" % i).digest()); r[31] &= 0x7F
        e = _nb.crypto_core_ed25519_from_uniform(bytes(r))
        y = int.from_bytes(e, "little") & ((1 << 255) - 1)
        if (1 + y) * pow((1 - y) % P, P - 2, P) % P != _xdbl(_xdbl(_xdbl(L.elligator2_curve25519(int.from_bytes(bytes(r), "little"))))):
            diff += 1
    ok(diff == 0, "Elligator 2 wie libsodium (300 Werte, Vergleich nach dem Kofaktor 8)")
else:
    print("INFO PyNaCl fehlt – Vergleich mit libsodium übersprungen (der offizielle Testvektor oben prüft den Weg ganz)")

# ---------------------------------------------------------------- 2) über die Luft: nichts zum Wiedererkennen oder Raten
import tropfen.audio.link as LM
FS = 24000


def keys(m2="Master-2", public=False):
    x = b"\x05" * 16
    return L.LinkKeys("Master-1", m2, "Master-3", x, "AAAA-BBBB-CCCC-DDDD", public=public)


KA = keys()
sent = []


class Eng(LM.LinkEngine):
    def send(self, sig, what=""):
        sent.append(what)


rufe = []
for _ in range(2):
    e = Eng(FS, KA)
    seen = []
    e._frames = lambda pkts, mode, lead, _s=seen: _s.extend(pkts) or __import__("numpy").zeros(10)
    e.connect()
    rufe.append(seen[0])
pk1, pk2 = LM.unpack(rufe[0]), LM.unpack(rufe[1])
geheim = [KA.fp, KA.prs, KA.root[:16], KA.cpace_generator(pk1["link_id"] + pk1["body"][:16])]
ok(all(x not in rufe[0] for x in geheim) and pk1["tag"] == bytes(L.TAG_LEN),
   "Ruf: keine Kennung, kein CPace-Passwort, kein Generator, keine Prüfsumme aus dem Schlüsselbund (Nullen)")
ok(pk1["body"][16:48] != pk2["body"][16:48] and pk1["body"][:16] != pk2["body"][:16] and pk1["link_id"] != pk2["link_id"],
   "zwei Rufe mit demselben Schlüsselbund: CPace-Wert, Zufall und Nummer verschieden (nichts Festes)")
meta = LM._safe_js(pk1["body"][80:])
ok(meta.get("pake") == L.PAKE and meta.get("schichten") == L.SCHICHTEN and "modus" not in meta,
   "Ruf kündigt CPace an (pake) und verlangt keinen Tausch")

# ---------------------------------------------------------------- 3) vollständiger Aufbau ohne Funk: richtig / falsch
def handshake(ka, kb, kex_a=False, kex_b=False):
    """A ruft, B nimmt an (Rahmen direkt übergeben, ohne Ton). Rückgabe (A, B, Ruf-Rahmen, Annahme-Rahmen)."""
    a, b = LM.LinkEngine(FS, ka, kex=kex_a), LM.LinkEngine(FS, kb, kex=kex_b)
    box = []
    for eng in (a, b):
        eng.send = lambda sig, what="": None
        eng._frames = lambda pkts, mode, lead, _b=box: _b.extend(pkts) or __import__("numpy").zeros(10)
    a.connect()
    ruf = box[-1]
    it = {"payload": ruf, "t_end": 0.0, "pid": 0, "b": 2, "ri": 0, "snr_db": 20.0}
    b._on_link(it)
    if b.handshake is None: return a, b, ruf, None
    b._send_accept(1.0)
    ann = box[-1]
    a._on_link({"payload": ann, "t_end": 2.0, "pid": 0, "b": 2, "ri": 0, "snr_db": 20.0})
    return a, b, ruf, ann


a, b, ruf, ann = handshake(KA, keys())
ok(a.state == "verbindet" and a.modus == "psk" and a.sess is not None and b.sess is not None
   and a.sess.mac_tx == b.sess.mac_rx and a.sess.enc_tx == b.sess.enc_rx,
   "gleicher Schlüsselbund: CPace ergibt auf beiden Seiten dieselben Sitzungsschlüssel")
ok(all(x not in ann for x in (KA.fp, KA.prs)) and LM.unpack(ann)["body"][16:48] != LM.unpack(ruf)["body"][16:48],
   "Annahme: ohne Kennung, eigener CPace-Wert")
a, b, ruf, ann = handshake(keys(m2="FALSCH"), keys())
ok(a.state == "getrennt" and b.state == "antwortet" and not a.connected and not b.connected
   and any("ANDEREN Schlüsselbund" in d["text"] for k, d in a.events if k == "link"),
   "falsches Passwort beim Rufer: Annahme passt nicht -> getrennt (Tausch aus), B verbindet nicht")
ok(a.later and "abgelehnt" in a.later[0][2], "der Rufer schickt der Gegenstelle die Ablehnung (nach deren Probe)")
a, b, ruf, ann = handshake(keys(m2="FALSCH"), keys(), kex_a=True, kex_b=True)
ok(a.state == "ruft" and a.force_kex and a.t_connect is not None and not a.connected,
   "falsches Passwort, Tausch erlaubt: kein Verbinden, sondern neuer Ruf mit Schlüsseltausch (Vergleichscode)")

print(f"\nCPace (E2): {'ALLE OK' if not fails else f'{fails} FEHLER'}")
sys.exit(1 if fails else 0)
