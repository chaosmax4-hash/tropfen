"""Krypto-Schicht: Zusatz-Schichten über S3 (3.9.7) – vier Blockchiffren aus vier Ländern, jede mit eigenem Schlüssel.

   Kalyna-256/512 (Ukraine, DSTU 7624:2014) → Kuznyechik (Russland, GOST R 34.12-2015, RFC 7801) → SM4 (China, GB/T 32907-2016)
   → ARIA-256 (Südkorea, KS X 1213, RFC 5794). Sie liegen immer ÜBER S1 → S2 → S3, nie an deren Stelle, und nur wenn man sie einschaltet:
   Hätte eines der Verfahren darunter eine Hintertür, müsste ein Angreifer trotzdem noch diese vier brechen (und umgekehrt).
   Gegen eine Hintertür im Zufallsgenerator, in der Schlüsselableitung oder im Programm selbst helfen sie nicht.

   Betriebsart: Zählermodus. Aus dem S3-Schlüssel (Argon2id + scrypt) kommt je Nachricht bzw. Datei ein eigener Hauptschlüssel, daraus per
   HKDF für jede Chiffre ein eigener Schlüssel und Zähler-Anfang. Die Prüfsumme von S3 (HMAC-SHA-512) geht über das fertige Ergebnis.
   Vier unabhängige Schlüsselströme übereinander sind mindestens so stark wie der stärkste.

   Satz 2 legt über diese vier noch fünf weitere (zusatz2.py: Camellia, SEED, LEA, Serpent, Twofish) – zusammen neun, jede mit eigenem Schlüssel.

   Gerechnet wird in C (laufwerk/kern/zusatz.h, dieselbe Datei steckt in der WebAssembly des Browsers), sonst mit numpy, zur Not in reinem
   Python (Blockchiffre, langsam). tests/test_zusatz397.py: amtliche Testwerte und alle drei gegeneinander."""
import struct
from tropfen.core.primitives import _xor, hkdf_sha512
from tropfen import deps
from tropfen.deps import np

SATZ_MAX = 2                                   # Nummern (stehen im Kopf von Dateien): 0 = ohne, 1 = diese vier, 2 = dazu die fünf aus zusatz2.py
NAME = "Kalyna-256/512 > Kuznyechik > SM4 > ARIA-256"
CHIFFREN = (("Kalyna", 64, 32), ("Kuznyechik", 32, 16), ("SM4", 16, 16), ("ARIA", 32, 16))       # Name, Schlüssel, Block (Byte)
LAENGE = sum(k + b - 8 for _n, k, b in CHIFFREN)                                                 # 192
WAHL = {0: "keine", 1: "vier: Kalyna, Kuznyechik, SM4, ARIA", 2: "alle neun: dazu Camellia, SEED, LEA, Serpent, Twofish"}      # für die Fenster
GRENZE_PYTHON = 256 << 10                      # so viel höchstens ohne C und ohne numpy (dauert dann schon Sekunden)

_KAL = tuple(bytes.fromhex(h) for h in (
    "a8435f066b756c5971df879517f0d8096df31dcbc94d2caf79e097fd6f4b45393edda34fb4b69a0e1fbf15e149d293c692729e61d163faeef419d5ad58a4bba1"
    "dcf2833742e47a329cccab4a8f6e04272ee7e25a9616232bc265660fbca947413448fcb76a88a55386f95bdb387bc31e2233242836c7b23b8e77baf5149f0855"
    "9b4cfe605cda1846cd7d21b03f1b89ffeb84693a9dd7d3706740b5de5d3091b1781101e5006898a0c502a6742d0ba276b3becebdaee98a311cecf19994aaf626"
    "2fefe88c3503d47ffb05c15e90203d82f7ea0a0d7ef8501ac40757b83c62e3c8ac526410d0d9130c122951b9cfd6738d8154c0ed4e44a72a8525e6ca7c8b5680",
    "cebbeb92eacb13c1e93ad6b2d29017f8421556b4651c8843c55c36baf557678d31f664589ef422aa750f02b1df6d734d7c262ef7085d443e9f14c8ae5410d8bc"
    "1a6b69f3bd33abfad19b684e169591ee4c638e5bcc3c19a181497bd96f3760cae72b48fd9645fc41120d79e5898ce32030dcb76c4ab53f97d4622d06a4a5835f"
    "2adac9007ea255bf11d59ccf0e0a3d517d931bfec44709860b8f9d6a07b9b0981832714bef3b70a0e440ffc3a9e678f98b46801e38e1b8a8e00c23761d252405"
    "f16e94289a84e8a34f77d385e252f282507a2f7453b361af3935decd1f99acad722cddd087be5ea6ec04c60334fbdb59b6c201f05aeda766217f8a27c7c029d7",
    "93d99ab5982245fcba6adf029fdc51594a172bc294f4bba362e471d4cd7016e1493cc0d85c9bad8553a17ac82de0d172a62cc4e37678b7b4093b0e414cdeb290"
    "25a5d7031100c32e92ef4e129d7dcb3510d54f9e4da955c6d07b1897d336e64856818f77cc9cb9e2acb82f15a47cda381e0b05d6146e6c7e66fdb1e560af5e33"
    "87c9f05d6d3f888dc7f71de9eced802927cf99a8500f3724283095d23e5b4083b369571f071c8abc20ebce8eabee31a273f9ca3a1afb0dc1fefaf26fbd96dd43"
    "52b608f3aebe19893226b0ea4b6484826bf579bf015f75631b233d682a65e891f6ff1358f1470a7fc5a7e7615a0646444204a0db398654aa8c34218bf80c7467",
    "688dca4d734b4e2ad45226b3541e191f2203463d2d4a5383138ab7d52579f5bd582f0d02ed519e11f23e555ed1163c66705df34540cce8945608ce1a3ad2e1df"
    "b5386e0ee5f4f986e94fd68523cf32993114aeeec848d330a19241b118c42c71724415fd37be5faa9b88d8ab899cfa60eabc620c24a6a8ec6720db7c28ddac5b"
    "347e10f17b8f63a0059a437721bf2709c39fb6d729c2ebc0a48b8c1dfbffc1b2972ef865f67507044933e4d9b9d042c76c90008e6f5001c5da473fcd69a2e27a"
    "a7c6930f0a06e62b96a31caf6a128439e7b082f7fe9d875c8135deb4a5fc80efcbbb6b76ba5a7d780b95e3ad74983b36646ddcf059a94c177f91b8c9571be061"))
_KUZ = bytes.fromhex(
    "fceedd11cf6e3116fbc4fada23c5044de977f0db932e99ba1736f1bb14cd5fc1f918655ae25cef21811c3c428b018e4f058402aee36a8fa0060bed987fd4d31f"
    "eb342c51eac848abf22a68a2fd3aceccb5700e56080c7612bf7213479cb75d8715a19629107b9ac7f391786f9d9eb2b13275193dff358a7e6d54c680c3bd0d57"
    "dff524a93ea843c9d779d6f67c22b903e00fecde7a94b0bcdce828504e330a4aa79760731e0062441ab83882649f2641ad454692275e552f8ca3a57d69d5953b"
    "0758b34086ac1df730376be488d9e789e11b83494c3ff8fe8d53aa90cad88561207167a42d2b095bcb9b25d0bee56c5259a674d2e6f4b4c0d166afc2394b63b6")
_SM4 = bytes.fromhex(
    "d690e9fecce13db716b614c228fb2c052b679a762abe04c3aa441326498606999c4250f491ef987a33540b43edcfac62e4b31ca9c908e89580df94fa758f3fa6"
    "4707a7fcf37317ba83593c19e6854fa8686b81b27164da8bf8eb0f4b70569d351e240e5e6358d1a225227c3b01217887d40046579fd327524c3602e7a0c4c89e"
    "eabf8ad240c738b5a3f7f2cef96115a1e0ae5da49b341a55ad933230f58cb1e31df6e22e8266ca60c02923ab0d534e6fd5db3745defd8e2f03ff6a726d6c5b51"
    "8d1baf92bbddbc7f11d95c411f105ad80ac13188a5cd7bbd2d74d012b8e5b4b08969974a0c96777e65b9f109c56ec68418f07dec3adc4d2079ee5f3ed7cb3948")
_ARIA1 = bytes.fromhex(
    "637c777bf26b6fc53001672bfed7ab76ca82c97dfa5947f0add4a2af9ca472c0b7fd9326363ff7cc34a5e5f171d8311504c723c31896059a071280e2eb27b275"
    "09832c1a1b6e5aa0523bd6b329e32f8453d100ed20fcb15b6acbbe394a4c58cfd0efaafb434d338545f9027f503c9fa851a3408f929d38f5bcb6da2110fff3d2"
    "cd0c13ec5f974417c4a77e3d645d197360814fdc222a908846eeb814de5e0bdbe0323a0a4906245cc2d3ac629195e479e7c8376d8dd54ea96c56f4ea657aae08"
    "ba78252e1ca6b4c6e8dd741f4bbd8b8a703eb5664803f60e613557b986c11d9ee1f8981169d98e949b1e87e9ce5528df8ca1890dbfe6426841992d0fb054bb16")
_ARIA2 = bytes.fromhex(
    "e24e54fc94c24acc620d6a463c4d8bd15efa64cbb497be2bbc772e03d31959c11d06416b55f09969ea9c18ae63dfe7bb007366fb964c85e43a0945aa0fee10eb"
    "2d7ff429accfad918d78c895f92fcecd087a88385c832a2847dbb8c793a41253ff870e3136215848018e377432cae9b1b7ab0cd7c4564226079860d9b6b91140"
    "ec208cbda0c984044923f14f501f13dcd8c09e57e3c37b653b028f3ee82592e515ddfd17a9bfd49a7ec53967fe769d43a7e1d0f568f21b347005a38ad57986a8"
    "30c6514b1ea627f635d26e2416825fdae675a2ef2cb21c9f5d6f800a72449b6c900b5b337d5a52f361a1f7b0d63f7c6ded14e0a53d22b3f889de711aafbab581")


def satz(x) -> int:
    """Einstellung oder Angabe (auch True/False von früher) → 0, 1 oder 2"""
    try: return min(SATZ_MAX, max(0, int(x)))
    except (TypeError, ValueError): return 0


def name(nr: int) -> str:
    from tropfen.core import zusatz2
    return NAME if nr == 1 else NAME + " > " + zusatz2.NAME


def material(haupt: bytes, nr: int = 1) -> bytes:
    """Schlüssel und Zähler-Anfänge aller Chiffren dieses Satzes hintereinander aus dem Hauptschlüssel (64 Byte)."""
    from tropfen.core import zusatz2
    teile = [(n, k + b - 8) for n, k, b in CHIFFREN] + ([(n, k + 8) for n, k in zusatz2.CHIFFREN] if nr == 2 else [])
    return b"".join(hkdf_sha512(haupt, b"", b"Tropfen/extra/" + n.encode("ascii"), laenge) for n, laenge in teile)


def auflegen(mat: bytes, zaehler: int, daten: bytes) -> bytes:
    """Alle Schlüsselströme auf daten (Verschlüsseln und Entschlüsseln sind dasselbe). Zähler jeder Chiffre = ihr Anfang aus mat |
       zaehler + Blocknummer (8 Byte). Mit demselben mat nie zweimal denselben Zählerbereich benutzen."""
    from tropfen.core import zusatz2
    if len(mat) not in (LAENGE, LAENGE + zusatz2.LAENGE): raise ValueError("Zusatz-Schichten: Schlüssel hat die falsche Länge")
    if not daten: return b""
    if len(mat) > LAENGE: daten = zusatz2.auflegen(mat[LAENGE:], zaehler, daten); mat = mat[:LAENGE]      # ein Schlüsselstrom nach dem anderen: Die Reihenfolge ist egal
    from tropfen.laufwerk import kern
    d = kern.bibliothek()
    if d is not None: return kern.zusatz(d, mat, zaehler, daten)
    return mit_numpy(mat, zaehler, daten) if deps.HAS_NP else mit_python(mat, zaehler, daten)


def dauer(byte: float, nr: int = 1) -> float:
    """Ungefähre Sekunden für so viele Byte (nur für die Anzeige der Restzeit)"""
    byte *= 1.9 if nr == 2 else 1
    from tropfen.laufwerk import kern
    return byte / (45e6 * min(kern.FAEDEN, 8) if kern.bibliothek() is not None else 9e6 if deps.HAS_NP else 1e5)


# ---------------------------------------------------------------- Tabellen (aus den S-Boxen der Normen gerechnet)
def _mal(a: int, b: int, poly: int) -> int:
    r = 0
    while b:
        if b & 1: r ^= a
        a <<= 1
        if a & 256: a ^= poly
        b >>= 1
    return r


def _l(m: bytes) -> bytes:
    """L von Kuznyechik: 16-mal das Schieberegister R (Byte 0 = a15)"""
    m = list(m)
    for _ in range(16):
        x = 0
        for a, f in zip(m, (148, 32, 133, 16, 194, 192, 1, 251, 1, 192, 194, 16, 133, 32, 148, 1)): x ^= _mal(a, f, 0x1C3)
        m = [x] + m[:15]
    return bytes(m)


_rol = lambda x, n: (x << n | x >> 32 - n) & 0xFFFFFFFF
_TAB = {}


def _tabellen() -> dict:
    """Listen aus Ganzzahlen: kal[8][256] (64 Bit), kuz[16][256] (128 Bit, oberstes Byte = a15), sm4[4][256] und aria[4][256] (32 Bit)"""
    if _TAB: return _TAB
    mds = (1, 1, 5, 1, 8, 6, 7, 4)
    m = {c: [_mal(y, c, 0x11D) for y in range(256)] for c in set(mds)}
    kal = [[sum(m[mds[(r - i) & 7]][_KAL[r & 3][x]] << 8 * i for i in range(8)) for x in range(256)] for r in range(8)]
    kuz = []
    for i in range(16):                                    # L ist linear: L(y an Stelle i) = y mal L(1 an Stelle i)
        spalte = _l(bytes(1 if j == i else 0 for j in range(16)))
        teile = [[_mal(y, c, 0x1C3) << 8 * (15 - j) for y in range(256)] for j, c in enumerate(spalte)]
        kuz.append([sum(t[_KUZ[x]] for t in teile) for x in range(256)])
    t = [b ^ _rol(b, 2) ^ _rol(b, 10) ^ _rol(b, 18) ^ _rol(b, 24) for b in _SM4]
    x1, x2 = bytearray(256), bytearray(256)
    for x in range(256): x1[_ARIA1[x]], x2[_ARIA2[x]] = x, x
    aria = [[s[x] * f for x in range(256)] for s, f in ((_ARIA1, 0x00010101), (_ARIA2, 0x01000101), (x1, 0x01010001), (x2, 0x01010100))]
    _TAB.update(kal=kal, kuz=kuz, sm4=[[_rol(v, n) for v in t] for n in (24, 16, 8, 0)], aria=aria, x1=bytes(x1), x2=bytes(x2))
    return _TAB


# ---------------------------------------------------------------- Rundenschlüssel und einzelne Blöcke (so stehen sie in den Normen)
_64 = (1 << 64) - 1
_plus = lambda s, k: [(a + b) & _64 for a, b in zip(s, k)]
_oder = lambda s, k: [a ^ b for a, b in zip(s, k)]


def _kal_runde(s):
    T = _tabellen()["kal"]
    return [T[0][s[c] & 255] ^ T[1][s[c] >> 8 & 255] ^ T[2][s[c - 1] >> 16 & 255] ^ T[3][s[c - 1] >> 24 & 255] ^ T[4][s[c - 2] >> 32 & 255]
            ^ T[5][s[c - 2] >> 40 & 255] ^ T[6][s[c - 3] >> 48 & 255] ^ T[7][s[c - 3] >> 56] for c in range(4)]


def kalyna_schluessel(key: bytes) -> list:
    k = list(struct.unpack("<8Q", key))
    kt = _kal_runde(_plus([4 + 8 + 1, 0, 0, 0], k))
    kt = _kal_runde(_plus(_kal_runde(_oder(kt, k[4:])), k))
    rk = [None] * 19
    for r in range(0, 19, 2):                              # gerade: abwechselnd aus der ersten und der zweiten Hälfte
        t = [(x + (0x0001000100010001 << r // 2)) & _64 for x in kt]
        zweite = r // 2 & 1
        rk[r] = _plus(_kal_runde(_oder(_kal_runde(_plus(k[4 * zweite:], t)), t)), t)
        if zweite: k = k[1:] + k[:1]
    for r in range(1, 18, 2):                              # ungerade: der davor, um 11 Byte gedreht
        b = struct.pack("<4Q", *rk[r - 1])
        rk[r] = list(struct.unpack("<4Q", b[11:] + b[:11]))
    return rk


def kalyna_block(rk: list, block: bytes) -> bytes:
    s = _plus(struct.unpack("<4Q", block), rk[0])
    for r in range(1, 18): s = _oder(_kal_runde(s), rk[r])
    return struct.pack("<4Q", *_plus(_kal_runde(s), rk[18]))


def _kuz_runde(s: int) -> int:
    r = 0
    for t, b in zip(_tabellen()["kuz"], s.to_bytes(16, "big")): r ^= t[b]
    return r


def kuznyechik_schluessel(key: bytes) -> list:
    a, b = int.from_bytes(key[:16], "big"), int.from_bytes(key[16:], "big")
    rk = [a, b]
    for i in range(1, 33):                                 # 32 Feistel-Runden, nach je acht zwei neue Rundenschlüssel
        a, b = _kuz_runde(a ^ int.from_bytes(_l(bytes(15) + bytes([i])), "big")) ^ b, a
        if not i % 8: rk += [a, b]
    return rk


def kuznyechik_block(rk: list, block: bytes) -> bytes:
    s = int.from_bytes(block, "big")
    for k in rk[:9]: s = _kuz_runde(s ^ k)
    return (s ^ rk[9]).to_bytes(16, "big")


def sm4_schluessel(key: bytes) -> list:
    k = [a ^ b for a, b in zip(struct.unpack(">4I", key), (0xA3B1BAC6, 0x56AA3350, 0x677D9197, 0xB27022DC))]
    for i in range(32):
        x = k[i + 1] ^ k[i + 2] ^ k[i + 3] ^ int.from_bytes(bytes((4 * i + j) * 7 & 255 for j in range(4)), "big")
        b = int.from_bytes(x.to_bytes(4, "big").translate(_SM4), "big")
        k.append(k[i] ^ b ^ _rol(b, 13) ^ _rol(b, 23))
    return k[4:]


def sm4_block(rk: list, block: bytes) -> bytes:
    T = _tabellen()["sm4"]
    a, b, c, d = struct.unpack(">4I", block)
    for k in rk:
        x = b ^ c ^ d ^ k
        a, b, c, d = b, c, d, a ^ T[0][x >> 24] ^ T[1][x >> 16 & 255] ^ T[2][x >> 8 & 255] ^ T[3][x & 255]
    return struct.pack(">4I", d, c, b, a)


def _aria_worte(a, b, c, d):
    """Mischen zwischen den vier Wörtern (für Zahlen und für numpy-Felder)"""
    b = b ^ c; c = c ^ d; a = a ^ b; d = d ^ b; c = c ^ a; b = b ^ c
    return a, b, c, d


def _aria_runde(s, k, gerade: bool):
    """Die 16x16-Matrix A der Norm zerlegt: innerhalb jedes Wortes (steckt in den Tabellen), zwischen den Wörtern, Bytes tauschen, noch
       einmal zwischen den Wörtern. Gerade Runden nehmen die S-Boxen in der Reihenfolge X1 X2 S1 S2; mit denselben Tabellen kommt jedes Wort
       um 16 Bit gedreht heraus – das gleicht dort das Tauschen aus."""
    T = _tabellen()["aria"]
    if gerade: T = T[2:] + T[:2]
    a, b, c, d = _aria_worte(*(T[0][x >> 24] ^ T[1][x >> 16 & 255] ^ T[2][x >> 8 & 255] ^ T[3][x & 255] for x in _oder(s, k)))
    halb = lambda x: x << 8 & 0xFF00FF00 | x >> 8 & 0x00FF00FF
    if gerade: a, b, d = _rol(a, 16), _rol(halb(b), 16), halb(d)
    else: b, c, d = halb(b), _rol(c, 16), _rol(halb(d), 16)
    return _aria_worte(a, b, c, d)


def aria_schluessel(key: bytes) -> list:
    ck = ((0xDB92371D, 0x2126E970, 0x03249775, 0x04E8C90E), (0x517CC1B7, 0x27220A94, 0xFE13ABE8, 0xFA9A6EE0),
          (0x6DB14ACC, 0x9E21C820, 0xFF28B1D5, 0xEF5DE2B0))                                      # für 256 Bit: C3, C1, C2
    w = [list(struct.unpack(">4I", key[:16]))]
    w.append(_oder(_aria_runde(w[0], ck[0], False), struct.unpack(">4I", key[16:])))
    w.append(_oder(_aria_runde(w[1], ck[1], True), w[0]))
    w.append(_oder(_aria_runde(w[2], ck[2], False), w[1]))
    z = [int.from_bytes(struct.pack(">4I", *x), "big") for x in w]
    rk = []
    for r in range(17):                                    # W ^ (nächstes W, nach rechts gedreht)
        n, y = (19, 31, 67, 97, 109)[r // 4], z[(r + 1) % 4]
        rk.append(struct.unpack(">4I", (z[r % 4] ^ (y >> n | y << 128 - n & (1 << 128) - 1)).to_bytes(16, "big")))
    return rk


def aria_block(rk: list, block: bytes) -> bytes:
    T, s = _tabellen(), struct.unpack(">4I", block)
    for r in range(15): s = _aria_runde(s, rk[r], bool(r & 1))
    b = struct.pack(">4I", *_oder(s, rk[15]))
    t = b"".join(bytes(b[i::4]).translate(x) for i, x in enumerate((T["x1"], T["x2"], _ARIA1, _ARIA2)))
    return _xor(bytes(t[4 * (i % 4) + i // 4] for i in range(16)), struct.pack(">4I", *rk[16]))


VERFAHREN = ((kalyna_schluessel, kalyna_block), (kuznyechik_schluessel, kuznyechik_block), (sm4_schluessel, sm4_block), (aria_schluessel, aria_block))


def _teile(mat: bytes):
    """mat zerlegen: je Chiffre (Rundenschlüssel, Zähler-Anfang, Block-Funktion, Blockgröße)"""
    p = 0
    for (_n, k, b), (schluessel, block) in zip(CHIFFREN, VERFAHREN):
        yield schluessel(mat[p:p + k]), mat[p + k:p + k + b - 8], block, b
        p += k + b - 8


def mit_python(mat: bytes, zaehler: int, daten: bytes) -> bytes:
    if len(daten) > GRENZE_PYTHON: raise RuntimeError("Zusatz-Schichten brauchen bei so vielen Daten numpy:  python -m pip install numpy")
    n = len(daten)
    for rk, anfang, block, b in _teile(mat):
        strom = b"".join(block(rk, anfang + struct.pack(">Q", (zaehler + i) & _64)) for i in range((n + b - 1) // b))
        daten = _xor(daten, strom[:n])
    return daten


# ---------------------------------------------------------------- numpy: viele Blöcke auf einmal
STUECK = 64 << 10                              # Byte je Durchgang – so bleibt alles im schnellen Speicher


def _np_tabellen() -> dict:
    T = _tabellen()
    if "np" not in T:
        kuz = np.array([[struct.unpack("<2Q", v.to_bytes(16, "big")) for v in t] for t in T["kuz"]], np.uint64)
        T["np"] = dict(kal=np.array(T["kal"], np.uint64), kuz=kuz, sm4=np.array(T["sm4"], np.uint32), aria=np.array(T["aria"], np.uint32),
                       ende=[np.array([v << s for v in t], np.uint32) for t, s in ((T["x1"], 24), (T["x2"], 16), (_ARIA1, 8), (_ARIA2, 0))])
    return T["np"]


def _byte(x, r: int):
    """Byte r (0 = unterstes) jedes Wertes – ohne Rechnen, das Feld wird nur anders gelesen"""
    return x.view(np.uint8)[r::x.itemsize]


def _np_kalyna(rk, anfang, z):
    T, rk = _np_tabellen()["kal"], np.array(rk, np.uint64)
    s = [np.full(len(z), v, np.uint64) for v in struct.unpack("<3Q", anfang)] + [z.byteswap()]
    s = [x + k for x, k in zip(s, rk[0])]
    for r in range(1, 19):
        n = []
        for c in range(4):
            w = T[0].take(_byte(s[c], 0))
            for i in range(1, 8): w ^= T[i].take(_byte(s[c - i // 2], i))
            n.append(w)
        s = [x + k for x, k in zip(n, rk[r])] if r == 18 else [np.bitwise_xor(x, k, x) for x, k in zip(n, rk[r])]
    return np.stack(s, 1).view(np.uint8).reshape(-1)


def _np_kuznyechik(rk, anfang, z):
    T, rk = _np_tabellen()["kuz"], np.array([struct.unpack("<2Q", k.to_bytes(16, "big")) for k in rk], np.uint64)
    s = np.empty((len(z), 2), np.uint64)
    s[:, 0], s[:, 1] = struct.unpack("<Q", anfang)[0], z.byteswap()
    for r in range(9):
        s ^= rk[r]
        b = s.view(np.uint8)
        n = T[0].take(b[:, 0], 0)
        for i in range(1, 16): n ^= T[i].take(b[:, i], 0)
        s = n
    return (s ^ rk[9]).view(np.uint8).reshape(-1)


def _np_worte(anfang, z):
    return [np.full(len(z), v, np.uint32) for v in struct.unpack(">2I", anfang)] + [(z >> np.uint64(32)).astype(np.uint32), z.astype(np.uint32)]


def _np_ausgabe(s):
    return np.stack(s, 1).byteswap().view(np.uint8).reshape(-1)


def _np_t(T, x):
    w = T[0].take(_byte(x, 3))
    for i in (1, 2, 3): w ^= T[i].take(_byte(x, 3 - i))
    return w


def _np_sm4(rk, anfang, z):
    T, (a, b, c, d) = _np_tabellen()["sm4"], _np_worte(anfang, z)
    for k in rk: a, b, c, d = b, c, d, a ^ _np_t(T, b ^ c ^ d ^ np.uint32(k))
    return _np_ausgabe([d, c, b, a])


def _np_aria(rk, anfang, z):
    N, s = _np_tabellen(), _np_worte(anfang, z)
    halb = lambda x: (x << np.uint32(8)) & np.uint32(0xFF00FF00) | (x >> np.uint32(8)) & np.uint32(0x00FF00FF)
    dreh = lambda x: x << np.uint32(16) | x >> np.uint32(16)
    for r in range(15):
        T = np.roll(N["aria"], 2, 0) if r & 1 else N["aria"]
        a, b, c, d = _aria_worte(*(_np_t(T, x ^ np.uint32(k)) for x, k in zip(s, rk[r])))
        if r & 1: a, b, d = dreh(a), b.byteswap(), halb(d)
        else: b, c, d = halb(b), dreh(c), d.byteswap()
        s = _aria_worte(a, b, c, d)
    return _np_ausgabe([_np_t(N["ende"], x ^ np.uint32(k)) ^ np.uint32(e) for x, k, e in zip(s, rk[15], rk[16])])


def mit_numpy(mat: bytes, zaehler: int, daten: bytes) -> bytes:
    teile = [(rk, anfang, f, b) for (rk, anfang, _p, b), f in zip(_teile(mat), (_np_kalyna, _np_kuznyechik, _np_sm4, _np_aria))]
    aus = np.frombuffer(daten, np.uint8).copy()
    for ab in range(0, len(aus), STUECK):
        teil = aus[ab:ab + STUECK]
        for rk, anfang, f, b in teile:
            z = np.arange((len(teil) + b - 1) // b, dtype=np.uint64) + np.uint64((zaehler + ab // b) & _64)
            teil ^= f(rk, anfang, z)[:len(teil)]
    return aus.tobytes()
