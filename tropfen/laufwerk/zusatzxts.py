"""Zusatz-Schichten für Laufwerke (3.9.7, Laufwerk-Format 6): Über S1 → S2 → S3 kommen vier weitere Schichten, jede mit eigenen Schlüsseln:

     Kalyna-128/256 (Ukraine) → Kuznyechik (Russland) → SM4 (China) → ARIA-256 (Südkorea)

   Dieselben Verfahren wie bei Nachrichten und Dateien (core/zusatz.py), aber in einer anderen Betriebsart: Eine Platte braucht ein Verfahren, das die
   Länge behält und denselben Sektor beliebig oft neu schreiben darf. Ein Zählermodus dürfte das nicht (zweimal derselbe Schlüsselstrom). Darum
   XTS wie bei S2 und S3 (IEEE 1619): Schlüssel K1 für die Daten, K2 für die Sektornummer. Kalyna nimmt hier 128-Bit-Blöcke, dafür ist XTS genormt.
   Zum Entschlüsseln braucht XTS die Umkehrung der Blockchiffren; sie steht nur hier und in kern/zusatzxts.h.

   Gerechnet wird in C (laufwerk/kern), sonst mit numpy (deutlich langsamer), zur Not in reinem Python (nur für Prüfungen).
   tests/test_geheimfach397.py: amtliche Testwerte in beide Richtungen, die Norm-Vektoren für XTS und alle drei Umsetzungen gegeneinander."""
import struct

from tropfen import deps
from tropfen.core import zusatz as Z
from tropfen.deps import np

LAENGE = 256                                                  # 4 × 64 Byte: je Chiffre K1 (32 Byte) und K2 (32 Byte); SM4 benutzt davon je die ersten 16
NAMEN = ("Kalyna-128/256", "Kuznyechik", "SM4", "ARIA-256")
_64 = (1 << 64) - 1
_TAB = {}


def _tabellen() -> dict:
    """Umkehr-Tabellen, aus denen von core/zusatz.py gerechnet: kal_m = Matrix rückwärts, kal_d = S-Box und Matrix rückwärts (64 Bit); kuz_d (128 Bit)"""
    if _TAB: return _TAB
    mds = (0xAD, 0x95, 0x76, 0xA8, 0x2F, 0x49, 0xD7, 0xCA)     # DSTU 7624: erste Zeile der Umkehrmatrix
    m = {c: [Z._mal(y, c, 0x11D) for y in range(256)] for c in set(mds)}
    um = [bytearray(256) for _ in range(4)]
    for i, s in enumerate(Z._KAL):
        for x, y in enumerate(s): um[i][y] = x
    kal_m = [[sum(m[mds[(r - i) & 7]][x] << 8 * i for i in range(8)) for x in range(256)] for r in range(8)]
    kal_d = [[kal_m[r][um[r & 3][x]] for x in range(256)] for r in range(8)]
    ks = bytearray(256)
    for x, y in enumerate(Z._KUZ): ks[y] = x
    kuz = []
    for i in range(16):
        spalte = _l_um(bytes(1 if j == i else 0 for j in range(16)))
        teile = [[Z._mal(y, c, 0x1C3) << 8 * (15 - j) for y in range(256)] for j, c in enumerate(spalte)]
        kuz.append([sum(t[ks[x]] for t in teile) for x in range(256)])
    _TAB.update(kal_m=kal_m, kal_d=kal_d, kal_s=[bytes(x) for x in um], kuz_d=kuz, kuz_s=bytes(ks))
    return _TAB


def _l_um(m: bytes) -> bytes:
    """Umkehrung von L (Kuznyechik): 16-mal das Schieberegister rückwärts"""
    m = list(m)
    for _ in range(16):
        x, m = m[0], m[1:]                                     # R setzte vorn die gewichtete Summe aller ein und schob das letzte (Gewicht 1) hinaus
        for a, f in zip(m, (148, 32, 133, 16, 194, 192, 1, 251, 1, 192, 194, 16, 133, 32, 148)): x ^= Z._mal(a, f, 0x1C3)
        m.append(x)
    return bytes(m)


# ---------------------------------------------------------------- Kalyna-128/256: zwei Wörter, 14 Runden
_plus = lambda s, k: [(a + b) & _64 for a, b in zip(s, k)]
_minus = lambda s, k: [(a - b) & _64 for a, b in zip(s, k)]
_oder = lambda s, k: [a ^ b for a, b in zip(s, k)]


def _kal_runde(s):                                              # Zeilen 0–3 bleiben, 4–7 kommen aus dem anderen Wort
    T = Z._tabellen()["kal"]
    return [T[0][s[c] & 255] ^ T[1][s[c] >> 8 & 255] ^ T[2][s[c] >> 16 & 255] ^ T[3][s[c] >> 24 & 255] ^ T[4][s[1 - c] >> 32 & 255]
            ^ T[5][s[1 - c] >> 40 & 255] ^ T[6][s[1 - c] >> 48 & 255] ^ T[7][s[1 - c] >> 56] for c in (0, 1)]


def _kal_um(s, T):
    return [T[0][s[c] & 255] ^ T[1][s[c] >> 8 & 255] ^ T[2][s[c] >> 16 & 255] ^ T[3][s[c] >> 24 & 255] ^ T[4][s[1 - c] >> 32 & 255]
            ^ T[5][s[1 - c] >> 40 & 255] ^ T[6][s[1 - c] >> 48 & 255] ^ T[7][s[1 - c] >> 56] for c in (0, 1)]


def _kal_matrix_um(s):
    T = _tabellen()["kal_m"]
    return [T[0][x & 255] ^ T[1][x >> 8 & 255] ^ T[2][x >> 16 & 255] ^ T[3][x >> 24 & 255] ^ T[4][x >> 32 & 255] ^ T[5][x >> 40 & 255] ^ T[6][x >> 48 & 255] ^ T[7][x >> 56] for x in s]


def kalyna_schluessel(key: bytes) -> list:
    k = list(struct.unpack("<4Q", key))
    kt = _kal_runde(_plus([2 + 4 + 1, 0], k))
    kt = _kal_runde(_plus(_kal_runde(_oder(kt, k[2:])), k))
    rk = [None] * 15
    for r in range(0, 15, 2):                                   # gerade: abwechselnd aus der ersten und der zweiten Hälfte
        t = [(x + (0x0001000100010001 << r // 2)) & _64 for x in kt]; zweite = r // 2 & 1
        rk[r] = _plus(_kal_runde(_oder(_kal_runde(_plus(k[2 * zweite:], t)), t)), t)
        if zweite: k = k[1:] + k[:1]
    for r in range(1, 14, 2):                                   # ungerade: der davor, um 7 Byte gedreht
        b = struct.pack("<2Q", *rk[r - 1]); rk[r] = list(struct.unpack("<2Q", b[7:] + b[:7]))
    return rk


def kalyna_ver(rk: list, block: bytes) -> bytes:
    s = _plus(struct.unpack("<2Q", block), rk[0])
    for r in range(1, 14): s = _oder(_kal_runde(s), rk[r])
    return struct.pack("<2Q", *_plus(_kal_runde(s), rk[14]))


def kalyna_ent(rk: list, block: bytes) -> bytes:
    T = _tabellen(); s = _kal_matrix_um(_minus(struct.unpack("<2Q", block), rk[14]))
    for r in range(13, 0, -1): s = _oder(_kal_um(s, T["kal_d"]), _kal_matrix_um(rk[r]))
    b, u = struct.pack("<2Q", *s), T["kal_s"]
    b = bytes(u[i & 3][b[i if i % 8 < 4 else i ^ 8]] for i in range(16))
    return struct.pack("<2Q", *_minus(struct.unpack("<2Q", b), rk[0]))


# ---------------------------------------------------------------- Kuznyechik, SM4 und ARIA rückwärts
def _kuz_um(s: int) -> int:
    r = 0
    for t, b in zip(_tabellen()["kuz_d"], s.to_bytes(16, "big")): r ^= t[b]
    return r


def kuznyechik_ent(rk: list, block: bytes) -> bytes:
    L = lambda x: int.from_bytes(_l_um(x.to_bytes(16, "big")), "big")
    s = L(int.from_bytes(block, "big") ^ rk[9])
    for r in range(8, 0, -1): s = _kuz_um(s) ^ L(rk[r])
    return (int.from_bytes(s.to_bytes(16, "big").translate(_tabellen()["kuz_s"]), "big") ^ rk[0]).to_bytes(16, "big")


def aria_rueck(rk: list) -> list:
    """Rundenschlüssel zum Entschlüsseln: umgekehrte Reihenfolge, die inneren durch die Matrix A. A allein = Runde mit der Umkehrung der S-Boxen davor."""
    T = Z._tabellen()

    def a(w):
        b = struct.pack(">4I", *w); b = b"".join(bytes([t[x]]) for x, t in zip(b, (T["x1"], T["x2"], Z._ARIA1, Z._ARIA2) * 4))      # S1⁻¹ S2⁻¹ X1⁻¹ X2⁻¹
        return tuple(Z._aria_runde(struct.unpack(">4I", b), (0, 0, 0, 0), False))
    return [rk[16]] + [a(rk[16 - i]) for i in range(1, 16)] + [rk[0]]


#   (Schlüssel → Rundenschlüssel, Block verschlüsseln, Rundenschlüssel zum Entschlüsseln, Block entschlüsseln, Schlüssellänge)
CHIFFREN = ((kalyna_schluessel, kalyna_ver, lambda rk: rk, kalyna_ent, 32), (Z.kuznyechik_schluessel, Z.kuznyechik_block, lambda rk: rk, kuznyechik_ent, 32),
            (Z.sm4_schluessel, Z.sm4_block, lambda rk: rk[::-1], Z.sm4_block, 16), (Z.aria_schluessel, Z.aria_block, aria_rueck, Z.aria_block, 32))


def tweaks(t: bytes, n: int) -> list:
    """T, T·α, T·α² … (IEEE 1619): 128-Bit-Zahl mit dem untersten Byte zuerst, Überlauf ^ 0x87"""
    x, aus = int.from_bytes(t, "little"), []
    for _ in range(n):
        aus.append(x.to_bytes(16, "little")); x <<= 1
        if x >> 128: x ^= (1 << 128) | 0x87
    return aus


def xts_python(block, block_tweak, daten: bytes, sektor: int) -> bytes:
    """Ein Sektor XTS mit beliebiger Blockchiffre: block(16 Byte) für die Daten, block_tweak für die Sektornummer (immer verschlüsseln)"""
    t = b"".join(tweaks(block_tweak(sektor.to_bytes(16, "little")), len(daten) // 16)); x = Z._xor(daten, t)
    return Z._xor(b"".join(block(x[i:i + 16]) for i in range(0, len(x), 16)), t)


def schluessel(mat: bytes) -> list:
    """Material → je Chiffre (Rundenschlüssel K1, K1 rückwärts, K2)"""
    if len(mat) != LAENGE: raise ValueError("Zusatz-Schichten: Schlüssel hat die falsche Länge")
    aus = []
    for i, (neu, _v, rueck, _e, k) in enumerate(CHIFFREN):
        rk = neu(mat[64 * i:64 * i + k]); aus.append((rk, rueck(rk), neu(mat[64 * i + 32:64 * i + 32 + k])))
    return aus


def mit_python(mat: bytes, erster: int, bs: int, daten: bytes, ent: bool) -> bytes:
    ks, aus = list(zip(CHIFFREN, schluessel(mat))), []
    for nr in range(len(daten) // bs):
        s = daten[nr * bs:(nr + 1) * bs]
        for (_n, ver, _r, rueck, _k), (rk, rr, rt) in reversed(ks) if ent else ks:
            s = xts_python((lambda b, f=rueck, k=rr: f(k, b)) if ent else (lambda b, f=ver, k=rk: f(k, b)), lambda b, f=ver, k=rt: f(k, b), s, erster + nr)
        aus.append(s)
    return b"".join(aus)


# ---------------------------------------------------------------- numpy: viele Blöcke auf einmal, Eingabe und Ausgabe (n, 16) uint8
def _np_tab() -> dict:
    T = _tabellen()
    if "np" not in T:
        zwei = lambda t: np.array([[struct.unpack("<2Q", v.to_bytes(16, "big")) for v in z] for z in t], np.uint64)
        T["np"] = dict(kal=np.array(Z._tabellen()["kal"], np.uint64), kal_m=np.array(T["kal_m"], np.uint64), kal_d=np.array(T["kal_d"], np.uint64), kal_s=[np.frombuffer(x, np.uint8) for x in T["kal_s"]],
                       kuz=zwei(Z._tabellen()["kuz"]), kuz_d=zwei(T["kuz_d"]), kuz_s=np.frombuffer(T["kuz_s"], np.uint8))
    return T["np"]


def _np_kal(T, a, b):
    """Zeilen 0–3 aus a, 4–7 aus b durch die Tabellen T"""
    w = T[0].take(Z._byte(a, 0))
    for i in range(1, 8): w ^= T[i].take(Z._byte(a if i < 4 else b, i))
    return w


def _np_kal_ver(rk, x):
    T, k = _np_tab()["kal"], np.array(rk, np.uint64); s = x.view(np.uint64); a, b = s[:, 0] + k[0, 0], s[:, 1] + k[0, 1]
    for r in range(1, 14): a, b = _np_kal(T, a, b) ^ k[r, 0], _np_kal(T, b, a) ^ k[r, 1]
    return np.stack([_np_kal(T, a, b) + k[14, 0], _np_kal(T, b, a) + k[14, 1]], 1).view(np.uint8)


def _np_kal_ent(rk, x):
    N, k = _np_tab(), np.array([_kal_matrix_um(z) if 0 < i < 14 else z for i, z in enumerate(rk)], np.uint64); s = x.view(np.uint64); a, b = s[:, 0] - k[14, 0], s[:, 1] - k[14, 1]
    a, b = _np_kal(N["kal_m"], a, a), _np_kal(N["kal_m"], b, b)
    for r in range(13, 0, -1): a, b = _np_kal(N["kal_d"], a, b) ^ k[r, 0], _np_kal(N["kal_d"], b, a) ^ k[r, 1]
    q, aus = np.stack([a, b], 1).view(np.uint8), np.empty((len(x), 16), np.uint8)
    for i in range(16): aus[:, i] = N["kal_s"][i & 3].take(q[:, i if i % 8 < 4 else i ^ 8])
    return (aus.view(np.uint64) - k[0]).view(np.uint8)


def _np_kuz(T, s):
    b = s.view(np.uint8); n = T[0].take(b[:, 0], 0)
    for i in range(1, 16): n ^= T[i].take(b[:, i], 0)
    return n


def _np_kuz_ver(rk, x):
    T, k = _np_tab()["kuz"], np.array([struct.unpack("<2Q", z.to_bytes(16, "big")) for z in rk], np.uint64); s = x.view(np.uint64)
    for r in range(9): s = _np_kuz(T, s ^ k[r])
    return (s ^ k[9]).view(np.uint8)


def _np_kuz_ent(rk, x):
    N = _np_tab(); worte = lambda b: struct.unpack("<2Q", b)
    k = np.array([worte(_l_um(z.to_bytes(16, "big")) if 0 < i < 9 else z.to_bytes(16, "big")) for i, z in enumerate(rk)], np.uint64)
    vor = np.frombuffer(Z._KUZ, np.uint8); s = _np_kuz(N["kuz_d"], vor[(x.view(np.uint64) ^ k[9]).view(np.uint8)].view(np.uint64))      # S davor hebt die S-Box in der Tabelle auf: nur L rückwärts
    for r in range(8, 0, -1): s = _np_kuz(N["kuz_d"], s) ^ k[r]
    return (N["kuz_s"][s.view(np.uint8)].view(np.uint64) ^ k[0]).view(np.uint8)


def _np_sm4(rk, x):
    T = Z._np_tabellen()["sm4"]; a, b, c, d = (x.view(np.uint32)[:, i].byteswap() for i in range(4))
    for k in rk: a, b, c, d = b, c, d, a ^ Z._np_t(T, b ^ c ^ d ^ np.uint32(k))
    return Z._np_ausgabe([d, c, b, a]).reshape(-1, 16)


def _np_aria(rk, x):
    N = Z._np_tabellen(); s = [x.view(np.uint32)[:, i].byteswap() for i in range(4)]
    halb = lambda y: (y << np.uint32(8)) & np.uint32(0xFF00FF00) | (y >> np.uint32(8)) & np.uint32(0x00FF00FF)
    dreh = lambda y: y << np.uint32(16) | y >> np.uint32(16)
    for r in range(15):
        T = np.roll(N["aria"], 2, 0) if r & 1 else N["aria"]; a, b, c, d = Z._aria_worte(*(Z._np_t(T, y ^ np.uint32(k)) for y, k in zip(s, rk[r])))
        if r & 1: a, b, d = dreh(a), b.byteswap(), halb(d)
        else: b, c, d = halb(b), dreh(c), d.byteswap()
        s = Z._aria_worte(a, b, c, d)
    return Z._np_ausgabe([Z._np_t(N["ende"], y ^ np.uint32(k)) ^ np.uint32(e) for y, k, e in zip(s, rk[15], rk[16])]).reshape(-1, 16)


NUMPY = ((_np_kal_ver, _np_kal_ent), (_np_kuz_ver, _np_kuz_ent), (_np_sm4, _np_sm4), (_np_aria, _np_aria))


def _np_tweaks(t: np.ndarray, je: int) -> np.ndarray:
    """(Sektoren, 16) verschlüsselte Sektornummern → (Sektoren · je, 16) Tweaks, Block für Block mal α"""
    w = t.copy().view(np.uint64); lo, hi = w[:, 0].copy(), w[:, 1].copy(); aus = np.empty((len(t), je, 2), np.uint64); eins, oben, f = np.uint64(1), np.uint64(63), np.uint64(0x87)
    for j in range(je):
        aus[:, j, 0], aus[:, j, 1] = lo, hi; u = hi >> oben
        hi, lo = hi << eins | lo >> oben, lo << eins ^ u * f
    return aus.reshape(-1, 2)


def mit_numpy(mat: bytes, erster: int, bs: int, daten: bytes, ent: bool) -> bytes:
    ks = list(zip(NUMPY, schluessel(mat))); aus = np.frombuffer(daten, np.uint8).copy(); je = bs // 16
    for ab in range(0, len(aus), 256 << 10):                    # Stücke, die in den schnellen Speicher passen
        x = aus[ab:ab + (256 << 10)].reshape(-1, 16); n = len(x) // je; nr = np.zeros((n, 2), np.uint64); nr[:, 0] = np.arange(n, dtype=np.uint64) + np.uint64(erster + ab // bs)
        for (ver, rueck), (rk, rr, rt) in reversed(ks) if ent else ks:
            t = _np_tweaks(ver(rt, nr.view(np.uint8)), je); y = (x.reshape(-1, 16).view(np.uint64) ^ t).view(np.uint8)
            x = ((rueck(rr, y) if ent else ver(rk, y)).reshape(-1, 16).view(np.uint64) ^ t).view(np.uint8)
        aus[ab:ab + (256 << 10)] = x.reshape(-1)
    return aus.tobytes()


def rechnen(mat: bytes, erster: int, bs: int, daten: bytes, ent: bool) -> bytes:
    """Alle vier Schichten auf Sektoren der Größe bs; ent: entschlüsseln (rückwärts)"""
    if len(daten) % bs or bs % 16 or not 0 <= erster <= _64 - len(daten) // bs: raise ValueError("XTS: Länge oder Sektornummer passt nicht")
    if not daten: return b""
    return mit_numpy(mat, erster, bs, daten, ent) if deps.HAS_NP else mit_python(mat, erster, bs, daten, ent)
