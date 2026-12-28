"""Krypto-Schicht: der zweite Satz Zusatz-Schichten (3.9.7) – fünf weitere Blockchiffren über den vier aus zusatz.py, zusammen neun.

   Camellia-256 (Japan, RFC 3713) → SEED (Südkorea, RFC 4269) → LEA-256 (Südkorea, KS X 3246, ISO/IEC 29192-2) → Serpent-256 (Großbritannien, Israel,
   Norwegen; Zweiter im AES-Wettbewerb) → Twofish-256 (USA; Endrunde im AES-Wettbewerb).

   Betriebsart wie dort: Zählermodus, jede Chiffre mit eigenem Schlüssel und Zähler-Anfang, die Prüfsumme von S3 geht über das fertige Ergebnis.
   Gerechnet wird in C (laufwerk/kern/zusatz2.h, dieselbe Datei steckt in der WebAssembly des Browsers), sonst mit numpy, zur Not in reinem Python.
   Alle fünf haben 128-Bit-Blöcke. Die Formeln stehen so in den Normen; als Zahlen kommen nur S-Boxen und Festwerte vor, der Rest wird gerechnet.
   tests/test_zusatz2_397.py: amtliche Testwerte, alle drei Umsetzungen gegeneinander, fremde Programme als Gegenprobe."""
import struct
from tropfen.core.primitives import _xor
from tropfen import deps
from tropfen.deps import np

NAME = "Camellia-256 > SEED > LEA-256 > Serpent-256 > Twofish-256"
CHIFFREN = (("Camellia", 32), ("SEED", 16), ("LEA", 32), ("Serpent", 32), ("Twofish", 32))       # Name, Schlüssel (Byte); Block immer 16
LAENGE = sum(k + 8 for _n, k in CHIFFREN)                                                         # 184
_CAM = bytes.fromhex(
    "70822cecb327c0e5e4855735ea0cae4123ef6b934519a521ed0e4f4e1d6592bd86b8af8f7ceb1fce3e30dc5f5ec50b1aa6e139cad5475d3dd9015ad651566c4d"
    "8b0d9a66fbccb02d74122b20f0b18499df4ccbc2347e76056db7a931d11704d714583a61de1b111c320f9c165318f222fe44cfb2c3b57a912408e8a860fc6950"
    "aad0a07da1896297545b1e95e0ff64d210c40048a3f775db8a03e6da093fdd94875c8302cd4a90337367f6f39d7fbfe2529bd826c837c63b81966f4b13be632e"
    "e979a78c9f6ebc8e29f5f9b62ffdb4597898066ae74671bad425ab4288a28dfa7207b955f8eeac0a36492a683c38f1a44028d37bbbc943c115e3adf477c7809e")
_SEED1 = bytes.fromhex(
    "a985d6d3541dac255d43181e51fcca632844209de0e2c817a58f037bbb13d2ee708c3fa832ddf674ec950b575c5bbd01241c739810ccf2d92ce772839bd186c9"
    "6050a3eb0db69e4fb75ac678a612afd561c3b441527d8d081f9900190453f7e1fd762f27b08b0eaba26e934d697c090abfeff3c58714fe64de2e4b1a06216b66"
    "02f5928a0cb37ed07a4796e52680addfa13037ae36152238f4a7454c81e9849735cbce3c7111c78975fbdaf8945982c4ff493967c0cfd7b80f8e4223916cdba4"
    "34f148c26f3d2d40be3ebcc1aaba4e553bdc687f9cd84a5677a0ed46b52b65fae3b9b19f5ef9e6b231ea6d5fe4f0cd88163a58d462290733e81b0579906a2a9a")
_SEED2 = bytes.fromhex(
    "38e82da6cfdeb3b8af6055c7446f6b5bc36233b529a0e2a7d39111061cbc364bef886ca817c416f4c245e1d63f3d8e98284ef63ea5f90ddfd82b667a272ff172"
    "42d441c07367ac8bf7ad801fca2caa34d20beee95d9418f857ae08c513cd86b9ff7dc131f58a6ab1d120d7022204687107db9d9961bee659dd5190dc9aa3abd0"
    "810f471ae3ec8dbf967b5ca2a163234dc89e9c3a0c2eba6e9f5af292f34978cc15fb70757f351003646dc674d5b4ea097619fe4012e0bd05fa01f02a5ea95643"
    "8514899bb0e5487997fc1e82218c1b5f7754b21d254f0046ed5852eb7edac9fd3095653cb6e4bb7c0e5039263284699337e724a4cb530a87d94c838fce3b4ab7")
_SERPENT = tuple(tuple(int(c, 16) for c in z) for z in ("38f1a65bed42709c", "fc27905a1be86d34", "86793cafd1e40b52", "0fb8c963d124a75e",
                                                        "1f83c0b6254a9e7d", "f52b4a9c03e8d671", "72c5846be91fd3a0", "1df0e82b74ca9356"))
_Q = tuple(tuple(tuple(int(c, 16) for c in z) for z in q) for q in (("817d6f320b59eca4", "ecb81235f4a6709d", "ba5e6d90c8f32471", "d7f4126e9b3085ca"),
                                                                    ("28bdf76e31940ac5", "1e2b4c376da5f908", "4c75169a0ed82b3f", "b951c3de647f208a")))
_32, _64 = 0xFFFFFFFF, (1 << 64) - 1
_rol = lambda x, n: (x << n | x >> 32 - n) & _32
_ror = lambda x, n: (x >> n | x << 32 - n) & _32


def _mal(a: int, b: int, poly: int) -> int:
    r = 0
    while b:
        if b & 1: r ^= a
        a <<= 1
        if a & 256: a ^= poly
        b >>= 1
    return r


_TAB = {}


def _tabellen() -> dict:
    """camellia: acht Tabellen zu 256 (64 Bit: S-Box und P-Funktion); seed: vier zu 256 (32 Bit, Funktion G); mds: vier zu 256 für Twofish; q: seine zwei
       Permutationen; anf: je Serpent-S-Box und Ausgangsbit die Produkte der Eingangsbits, deren Summe es ist"""
    if _TAB: return _TAB
    s1 = _CAM; s2 = bytes((x << 1 | x >> 7) & 255 for x in s1); s3 = bytes((x << 7 | x >> 1) & 255 for x in s1); s4 = bytes(s1[(x << 1 | x >> 7) & 255] for x in range(256))
    # P-Funktion (RFC 3713, 2.4.2): Welche der acht Ausgangsbytes y1 … y8 das Eingangsbyte z1 … z8 enthalten
    p = ((1, 2, 3, 5, 8), (2, 3, 4, 5, 6), (1, 3, 4, 6, 7), (1, 2, 4, 7, 8), (2, 3, 4, 6, 7, 8), (1, 3, 4, 5, 7, 8), (1, 2, 4, 5, 6, 8), (1, 2, 3, 5, 6, 7))
    cam = [[sum(s[x] << 8 * (8 - y) for y in ys) for x in range(256)] for s, ys in zip((s1, s2, s3, s4, s2, s3, s4, s1), p)]
    m = (0xFC, 0xF3, 0xCF, 0x3F)
    seed = [[sum((s[x] & m[(j + d) % 4]) << 8 * j for j in range(4)) for x in range(256)] for d, s in ((0, _SEED1), (1, _SEED2), (2, _SEED1), (3, _SEED2))]

    def q(t, x):
        a, b = x >> 4, x & 15
        for i in (0, 2):
            a, b = a ^ b, a ^ (b >> 1 | b << 3 & 8) ^ a << 3 & 8; a, b = t[i][a], t[i + 1][b]
        return b << 4 | a
    qs = tuple(bytes(q(t, x) for x in range(256)) for t in _Q)
    spalten = ((0x01, 0x5B, 0xEF, 0xEF), (0xEF, 0xEF, 0x5B, 0x01), (0x5B, 0xEF, 0x01, 0xEF), (0x5B, 0x01, 0xEF, 0x5B))
    mds = [[sum(_mal(x, c, 0x169) << 8 * i for i, c in enumerate(sp)) for x in range(256)] for sp in spalten]
    anf = []                                               # algebraische Normalform (Möbius-Transformation der Wahrheitstafel)
    for box in _SERPENT:
        aus = []
        for bit in range(4):
            f = [box[x] >> bit & 1 for x in range(16)]
            for i in range(4):
                for x in range(16):
                    if x >> i & 1: f[x] ^= f[x ^ 1 << i]
            aus.append([x for x in range(16) if f[x]])
        anf.append(aus)
    _TAB.update(cam=cam, seed=seed, mds=mds, q=qs, anf=anf)
    return _TAB


# ---------------------------------------------------------------- Camellia
_SIGMA = (0xA09E667F3BCC908B, 0xB67AE8584CAA73B2, 0xC6EF372FE94F82BE, 0x54FF53A5F1D36F1C, 0x10E527FADE682D1D, 0xB05688C2B3E6C1FD)


def _cam_f(x: int, k: int) -> int:
    T = _tabellen()["cam"]; x ^= k; r = 0
    for i in range(8): r ^= T[i][x >> 56 - 8 * i & 255]
    return r


def camellia_schluessel(key: bytes) -> list:
    """26 Werte in der Reihenfolge des Gebrauchs: kw1 kw2, 6 Runden, ke ke, 6 Runden, ke ke, 6 Runden, ke ke, 6 Runden, kw3 kw4"""
    KL, KR = int.from_bytes(key[:16], "big"), int.from_bytes(key[16:], "big"); a, b = (KL ^ KR) >> 64, (KL ^ KR) & _64
    b ^= _cam_f(a, _SIGMA[0]); a ^= _cam_f(b, _SIGMA[1]); a ^= KL >> 64; b ^= KL & _64; b ^= _cam_f(a, _SIGMA[2]); a ^= _cam_f(b, _SIGMA[3]); KA = a << 64 | b
    a, b = (KA ^ KR) >> 64, (KA ^ KR) & _64; b ^= _cam_f(a, _SIGMA[4]); a ^= _cam_f(b, _SIGMA[5]); KB = a << 64 | b
    aus = []
    for K, n in ((KL, 0), (KB, 0), (KR, 15), (KA, 15), (KR, 30), (KB, 30), (KL, 45), (KA, 45), (KL, 60), (KR, 60), (KB, 60), (KL, 77), (KA, 77), (KR, 94), (KA, 94), (KL, 111), (KB, 111)):
        x = (K << n | K >> 128 - n) & (1 << 128) - 1; aus += [x >> 64, x & _64]
    return aus


def _cam_fl(x: int, k: int) -> int:
    a, b = x >> 32, x & _32; b ^= _rol(a & k >> 32, 1); return (a ^ (b | k & _32)) << 32 | b


def _cam_fl_um(y: int, k: int) -> int:
    a, b = y >> 32, y & _32; a ^= b | k & _32; return a << 32 | b ^ _rol(a & k >> 32, 1)


def camellia_block(rk: list, block: bytes) -> bytes:
    a, b = struct.unpack(">2Q", block); a ^= rk[0]; b ^= rk[1]; i = 2
    for teil in range(4):
        for _ in range(3): b ^= _cam_f(a, rk[i]); a ^= _cam_f(b, rk[i + 1]); i += 2
        if teil < 3: a, b = _cam_fl(a, rk[i]), _cam_fl_um(b, rk[i + 1]); i += 2
    return struct.pack(">2Q", b ^ rk[32], a ^ rk[33])


# ---------------------------------------------------------------- SEED
def _seed_g(x: int) -> int:
    T = _tabellen()["seed"]; return T[0][x & 255] ^ T[1][x >> 8 & 255] ^ T[2][x >> 16 & 255] ^ T[3][x >> 24]


def seed_schluessel(key: bytes) -> list:
    a, b, c, d = struct.unpack(">4I", key); rk, kc = [], 0x9E3779B9
    for i in range(16):
        rk.append((_seed_g((a + c - kc) & _32), _seed_g((b - d + kc) & _32)))
        if i & 1: x = (c << 32 | d) << 8 | c >> 24; c, d = x >> 32 & _32, x & _32
        else: x = a << 32 | b; x = x >> 8 | (b & 255) << 56; a, b = x >> 32, x & _32
        kc = _rol(kc, 1)
    return rk


def seed_block(rk: list, block: bytes) -> bytes:
    a, b, c, d = struct.unpack(">4I", block)
    for k0, k1 in rk:
        x = c ^ k0; y = _seed_g(d ^ k1 ^ x); x = _seed_g((x + y) & _32); y = _seed_g((y + x) & _32); a, b, c, d = c, d, a ^ (x + y & _32), b ^ y
    return struct.pack(">4I", c, d, a, b)


# ---------------------------------------------------------------- LEA
_DELTA = (0xC3EFE9DB, 0x44626B02, 0x79E27C8A, 0x78DF30EC, 0x715EA49E, 0xC785DA0A, 0xE04EF22A, 0xE5C40957)


def lea_schluessel(key: bytes) -> list:
    t, rk = list(struct.unpack("<8I", key)), []
    for i in range(32):
        for j, n in enumerate((1, 3, 6, 11, 13, 17)): k = (6 * i + j) % 8; t[k] = _rol((t[k] + _rol(_DELTA[i % 8], (i + j) % 32 or 32)) & _32, n)
        rk.append(tuple(t[(6 * i + j) % 8] for j in range(6)))
    return rk


def lea_block(rk: list, block: bytes) -> bytes:
    a, b, c, d = struct.unpack("<4I", block)
    for k in rk: a, b, c, d = _rol((a ^ k[0]) + (b ^ k[1]) & _32, 9), _ror((b ^ k[2]) + (c ^ k[3]) & _32, 5), _ror((c ^ k[4]) + (d ^ k[5]) & _32, 3), a
    return struct.pack("<4I", a, b, c, d)


# ---------------------------------------------------------------- Serpent (32 Runden, S-Boxen auf Bitebenen: geht genauso mit Zahlen und mit numpy-Feldern)
def _serpent_s(nr: int, w: list, null, eins) -> list:
    p = [eins]                                             # Produkte aller Teilmengen der vier Eingänge
    for x in range(1, 16): u = x & -x; p.append(w[u.bit_length() - 1] if x == u else p[x ^ u] & w[u.bit_length() - 1])
    aus = []
    for terme in _tabellen()["anf"][nr]:
        y = null
        for t in terme: y = y ^ p[t]
        aus.append(y)
    return aus


def _serpent_mischen(w, rol, shl):
    a, b, c, d = w; a, c = rol(a, 13), rol(c, 3); b, d = b ^ a ^ c, d ^ c ^ shl(a, 3); b, d = rol(b, 1), rol(d, 7); a, c = a ^ b ^ d, c ^ d ^ shl(b, 7); return [rol(a, 5), b, rol(c, 22), d]


def serpent_schluessel(key: bytes) -> list:
    w = list(struct.unpack("<8I", key))
    for i in range(132): w.append(_rol(w[i] ^ w[i + 3] ^ w[i + 5] ^ w[i + 7] ^ 0x9E3779B9 ^ i, 11))
    return [tuple(_serpent_s((3 - i) % 8, w[8 + 4 * i:12 + 4 * i], 0, _32)) for i in range(33)]


def serpent_block(rk: list, block: bytes) -> bytes:
    w = list(struct.unpack("<4I", block))
    for r in range(32):
        w = _serpent_s(r % 8, [x ^ k for x, k in zip(w, rk[r])], 0, _32)
        w = _serpent_mischen(w, _rol, lambda x, n: x << n & _32) if r < 31 else [x ^ k for x, k in zip(w, rk[32])]
    return struct.pack("<4I", *w)


# ---------------------------------------------------------------- Twofish (Vier-Tabellen-Fassung: die S-Boxen hängen vom Schlüssel ab)
_RS = ((0x01, 0xA4, 0x55, 0x87, 0x5A, 0x58, 0xDB, 0x9E), (0xA4, 0x56, 0x82, 0xF3, 0x1E, 0xC6, 0x68, 0xE5), (0x02, 0xA1, 0xFC, 0xC1, 0x47, 0xAE, 0x3D, 0x19), (0xA4, 0x55, 0x87, 0x5A, 0x58, 0xDB, 0x9E, 0x03))
_WEG = ((1, 1, 0, 0, 1), (0, 1, 1, 0, 0), (0, 0, 0, 1, 1), (1, 0, 1, 1, 0))      # je Byte: q0 oder q1 in den fünf Stufen


def _twofish_boxen(l: list) -> list:
    """h-Funktion je Byte als Tabelle; l: vier Schlüsselwörter zu 4 Byte, das zuletzt benutzte zuerst"""
    T = _tabellen(); aus = []
    for i in range(4):
        q = [T["q"][n] for n in _WEG[i]]
        aus.append([T["mds"][i][q[4][q[3][q[2][q[1][q[0][x] ^ l[3][i]] ^ l[2][i]] ^ l[1][i]] ^ l[0][i]]] for x in range(256)])
    return aus


def twofish_schluessel(key: bytes) -> tuple:
    gerade, ungerade = [key[8 * i:8 * i + 4] for i in range(4)], [key[8 * i + 4:8 * i + 8] for i in range(4)]
    s = []
    for i in range(4):
        teil = key[8 * i:8 * i + 8]; z = []
        for zeile in _RS:
            r = 0
            for f, x in zip(zeile, teil): r ^= _mal(x, f, 0x14D)
            z.append(r)
        s.insert(0, bytes(z))
    A, B, k = _twofish_boxen(gerade), _twofish_boxen(ungerade), []
    for i in range(20):
        a = A[0][2 * i] ^ A[1][2 * i] ^ A[2][2 * i] ^ A[3][2 * i]; b = _rol(B[0][2 * i + 1] ^ B[1][2 * i + 1] ^ B[2][2 * i + 1] ^ B[3][2 * i + 1], 8); k += [a + b & _32, _rol(a + 2 * b & _32, 9)]
    return k, _twofish_boxen(s)


def twofish_block(rk: tuple, block: bytes) -> bytes:
    k, S = rk; a, b, c, d = (x ^ y for x, y in zip(struct.unpack("<4I", block), k))
    for r in range(16):
        t0 = S[0][a & 255] ^ S[1][a >> 8 & 255] ^ S[2][a >> 16 & 255] ^ S[3][a >> 24]; t1 = S[0][b >> 24] ^ S[1][b & 255] ^ S[2][b >> 8 & 255] ^ S[3][b >> 16 & 255]
        a, b, c, d = _ror(c ^ (t0 + t1 + k[8 + 2 * r] & _32), 1), _rol(d, 1) ^ (t0 + 2 * t1 + k[9 + 2 * r] & _32), a, b
    return struct.pack("<4I", c ^ k[4], d ^ k[5], a ^ k[6], b ^ k[7])


VERFAHREN = ((camellia_schluessel, camellia_block), (seed_schluessel, seed_block), (lea_schluessel, lea_block), (serpent_schluessel, serpent_block), (twofish_schluessel, twofish_block))


def _teile(mat: bytes):
    p = 0
    for (_n, k), (schluessel, block) in zip(CHIFFREN, VERFAHREN): yield schluessel(mat[p:p + k]), mat[p + k:p + k + 8], block; p += k + 8


def mit_python(mat: bytes, zaehler: int, daten: bytes) -> bytes:
    n = len(daten)
    for rk, anfang, block in _teile(mat): daten = _xor(daten, b"".join(block(rk, anfang + struct.pack(">Q", (zaehler + i) & _64)) for i in range((n + 15) // 16))[:n])
    return daten


# ---------------------------------------------------------------- numpy: viele Blöcke auf einmal (Eingabe: Zähler-Blöcke als (n, 16) uint8)
STUECK = 64 << 10


def _np_tab() -> dict:
    T = _tabellen()
    if "np" not in T: T["np"] = {"cam": np.array(T["cam"], np.uint64), "seed": np.array(T["seed"], np.uint32)}
    return T["np"]


def _np_cam_f(T, x):
    b = x.view(np.uint8); r = T[0].take(b[7::8])
    for i in range(1, 8): r ^= T[i].take(b[7 - i::8])
    return r


def _np_camellia(rk, x):
    T = _np_tab()["cam"]; K = [np.uint64(k) for k in rk]; w = x.view(np.uint64); a, b = w[:, 0].byteswap() ^ K[0], w[:, 1].byteswap() ^ K[1]; i = 2; h, eins, ein = np.uint64(32), np.uint64(_32), np.uint64(1)
    rol1 = lambda y: (y << ein | y >> np.uint64(31)) & eins
    for teil in range(4):
        for _ in range(3): b = b ^ _np_cam_f(T, a ^ K[i]); a = a ^ _np_cam_f(T, b ^ K[i + 1]); i += 2
        if teil < 3:
            u, v = a >> h, a & eins; v = v ^ rol1(u & K[i] >> h); a = (u ^ (v | K[i] & eins)) << h | v
            u, v = b >> h, b & eins; u = u ^ (v | K[i + 1] & eins); b = u << h | v ^ rol1(u & K[i + 1] >> h); i += 2
    return np.stack([(b ^ K[32]).byteswap(), (a ^ K[33]).byteswap()], 1).view(np.uint8)


def _np_seed(rk, x):
    T = _np_tab()["seed"]; w = x.view(np.uint32); a, b, c, d = (w[:, i].byteswap() for i in range(4))

    def g(y): v = y.view(np.uint8); return T[0].take(v[0::4]) ^ T[1].take(v[1::4]) ^ T[2].take(v[2::4]) ^ T[3].take(v[3::4])
    for k0, k1 in rk: u = c ^ np.uint32(k0); v = g(d ^ np.uint32(k1) ^ u); u = g(u + v); v = g(v + u); a, b, c, d = c, d, a ^ (u + v), b ^ v
    return np.stack([c.byteswap(), d.byteswap(), a.byteswap(), b.byteswap()], 1).view(np.uint8)


_np_rol = lambda x, n: x << np.uint32(n) | x >> np.uint32(32 - n)


def _np_lea(rk, x):
    w = x.view(np.uint32); a, b, c, d = (w[:, i] for i in range(4))
    for r in rk: k = [np.uint32(v) for v in r]; a, b, c, d = _np_rol((a ^ k[0]) + (b ^ k[1]), 9), _np_rol((b ^ k[2]) + (c ^ k[3]), 27), _np_rol((c ^ k[4]) + (d ^ k[5]), 29), a
    return np.stack([a, b, c, d], 1).view(np.uint8)


def _np_serpent(rk, x):
    w = x.view(np.uint32); w = [w[:, i] for i in range(4)]; null, eins = np.zeros(len(x), np.uint32), np.full(len(x), _32, np.uint32)
    for r in range(32):
        w = _serpent_s(r % 8, [y ^ np.uint32(k) for y, k in zip(w, rk[r])], null, eins)
        w = _serpent_mischen(w, _np_rol, lambda y, n: y << np.uint32(n)) if r < 31 else [y ^ np.uint32(k) for y, k in zip(w, rk[32])]
    return np.stack(w, 1).view(np.uint8)


def _np_twofish(rk, x):
    k, S = [np.uint32(v) for v in rk[0]], np.array(rk[1], np.uint32); w = x.view(np.uint32); a, b, c, d = (w[:, i] ^ k[i] for i in range(4))
    for r in range(16):
        u, v = a.view(np.uint8), b.view(np.uint8); t0 = S[0].take(u[0::4]) ^ S[1].take(u[1::4]) ^ S[2].take(u[2::4]) ^ S[3].take(u[3::4]); t1 = S[0].take(v[3::4]) ^ S[1].take(v[0::4]) ^ S[2].take(v[1::4]) ^ S[3].take(v[2::4])
        s = t0 + t1; a, b, c, d = _np_rol(c ^ (s + k[8 + 2 * r]), 31), _np_rol(d, 1) ^ (s + t1 + k[9 + 2 * r]), a, b
    return np.stack([c ^ k[4], d ^ k[5], a ^ k[6], b ^ k[7]], 1).view(np.uint8)


NUMPY = (_np_camellia, _np_seed, _np_lea, _np_serpent, _np_twofish)


def mit_numpy(mat: bytes, zaehler: int, daten: bytes) -> bytes:
    teile, aus = [(rk, anfang, f) for (rk, anfang, _b), f in zip(_teile(mat), NUMPY)], np.frombuffer(daten, np.uint8).copy()
    for ab in range(0, len(aus), STUECK):
        teil = aus[ab:ab + STUECK]; n = (len(teil) + 15) // 16; z = np.empty((n, 2), np.uint64); z[:, 1] = (np.arange(n, dtype=np.uint64) + np.uint64((zaehler + ab // 16) & _64)).byteswap()
        for rk, anfang, f in teile: z[:, 0] = struct.unpack("<Q", anfang)[0]; teil ^= f(rk, z.view(np.uint8)).reshape(-1)[:len(teil)]
    return aus.tobytes()


def auflegen(mat: bytes, zaehler: int, daten: bytes) -> bytes:
    """Alle fünf Schlüsselströme auf daten (Ver- und Entschlüsseln sind dasselbe), wie in zusatz.py"""
    if len(mat) != LAENGE: raise ValueError("Zusatz-Schichten: Schlüssel hat die falsche Länge")
    if not daten: return b""
    from tropfen.laufwerk import kern
    d = kern.bibliothek()
    if d is not None: return kern.zusatz(d, mat, zaehler, daten, zweiter=True)
    return mit_numpy(mat, zaehler, daten) if deps.HAS_NP else mit_python(mat, zaehler, daten)
