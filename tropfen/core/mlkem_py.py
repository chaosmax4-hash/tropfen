"""ML-KEM-768 und ML-KEM-1024 (FIPS 203) in reinem Python – Ersatz, wenn „cryptography“ kein ML-KEM hat (z. B. Android/Chaquopy
   mit cryptography 42). Nur für den Schlüsseltausch der Direktverbindung (eine Kapselung pro Verbindung), daher
   ist die Geschwindigkeit unkritisch (einige Millisekunden). Gegen „cryptography“ (OpenSSL) kreuzgeprüft:
   gleiche Schlüssel aus demselben Seed, Kapseln in beide Richtungen, implizite Zurückweisung.

   Schnittstelle wie cryptography.hazmat.primitives.asymmetric.mlkem:
       sk = MLKEM768PrivateKey.generate();  ek = sk.public_key().public_bytes_raw()
       ss, ct = MLKEM768PublicKey.from_public_bytes(ek).encapsulate();  ss == sk.decapsulate(ct)"""
import hashlib, os

N, Q, K = 256, 3329, 3
ETA1 = ETA2 = 2
DU, DV = 10, 4
EK_LEN = 384 * K + 32                       # 1184
DK_LEN = 768 * K + 96                       # 2400
CT_LEN = 32 * (DU * K + DV)                 # 1088


def _brv7(i: int) -> int:
    return int(f"{i:07b}"[::-1], 2)


_ZETAS = [pow(17, _brv7(i), Q) for i in range(128)]
_GAMMAS = [pow(17, 2 * _brv7(i) + 1, Q) for i in range(128)]
_N_INV = pow(128, -1, Q)                     # 3303


def _ntt(f):
    f = list(f); i = 1; ln = 128
    while ln >= 2:
        for start in range(0, 256, 2 * ln):
            z = _ZETAS[i]; i += 1
            for j in range(start, start + ln):
                t = z * f[j + ln] % Q
                f[j + ln] = (f[j] - t) % Q
                f[j] = (f[j] + t) % Q
        ln >>= 1
    return f


def _intt(f):
    f = list(f); i = 127; ln = 2
    while ln <= 128:
        for start in range(0, 256, 2 * ln):
            z = _ZETAS[i]; i -= 1
            for j in range(start, start + ln):
                t = f[j]
                f[j] = (t + f[j + ln]) % Q
                f[j + ln] = z * (f[j + ln] - t) % Q
        ln <<= 1
    return [x * _N_INV % Q for x in f]


def _mul(f, g):
    h = [0] * 256
    for i in range(128):
        a0, a1, b0, b1 = f[2 * i], f[2 * i + 1], g[2 * i], g[2 * i + 1]
        h[2 * i] = (a0 * b0 + a1 * b1 % Q * _GAMMAS[i]) % Q
        h[2 * i + 1] = (a0 * b1 + a1 * b0) % Q
    return h


def _add(f, g):
    return [(a + b) % Q for a, b in zip(f, g)]


def _sub(f, g):
    return [(a - b) % Q for a, b in zip(f, g)]


def _enc(f, d: int) -> bytes:
    v = 0
    for i, x in enumerate(f): v |= x << (i * d)
    return v.to_bytes(32 * d, "little")


def _dec(b: bytes, d: int):
    v = int.from_bytes(b, "little"); m = (1 << d) - 1
    out = [(v >> (i * d)) & m for i in range(256)]
    return [x % Q for x in out] if d == 12 else out


def _compress(f, d: int):
    m = (1 << d) - 1
    return [(((x << (d + 1)) + Q) // (2 * Q)) & m for x in f]


def _decompress(f, d: int):
    return [(Q * y + (1 << (d - 1))) >> d for y in f]


def _sample_ntt(seed34: bytes):
    out = []; n = 504
    while True:
        buf = hashlib.shake_128(seed34).digest(n)
        out = []; p = 0
        while len(out) < 256 and p + 3 <= len(buf):
            c0, c1, c2 = buf[p], buf[p + 1], buf[p + 2]; p += 3
            d1 = c0 + 256 * (c1 & 15); d2 = (c1 >> 4) + 16 * c2
            if d1 < Q: out.append(d1)
            if d2 < Q and len(out) < 256: out.append(d2)
        if len(out) == 256: return out
        n += 168


def _cbd(b: bytes, eta: int):
    v = int.from_bytes(b, "little"); f = []
    for i in range(256):
        x = sum((v >> (2 * i * eta + j)) & 1 for j in range(eta))
        y = sum((v >> (2 * i * eta + eta + j)) & 1 for j in range(eta))
        f.append((x - y) % Q)
    return f


def _prf(eta: int, s: bytes, b: int) -> bytes:
    return hashlib.shake_256(s + bytes([b])).digest(64 * eta)


def _G(c: bytes):
    h = hashlib.sha3_512(c).digest()
    return h[:32], h[32:]


def _H(s: bytes) -> bytes:
    return hashlib.sha3_256(s).digest()


def _J(s: bytes) -> bytes:
    return hashlib.shake_256(s).digest(32)


# Parametersätze (FIPS 203, Tabelle 2): k, η1, η2, du, dv
PARAMS = {768: (3, 2, 2, 10, 4), 1024: (4, 2, 2, 11, 5)}


def sizes(level: int = 768):
    """(ek, dk, ct) in Byte: 768 -> (1184, 2400, 1088), 1024 -> (1568, 3168, 1568)."""
    k, _e1, _e2, du, dv = PARAMS[level]
    return 384 * k + 32, 768 * k + 96, 32 * (du * k + dv)


def _matrix(rho: bytes, k: int):
    return [[_sample_ntt(rho + bytes([j, i])) for j in range(k)] for i in range(k)]


def _pke_keygen(d: bytes, level: int):
    k, eta1, _eta2, _du, _dv = PARAMS[level]
    rho, sigma = _G(d + bytes([k]))
    a = _matrix(rho, k); n = 0; s = []; e = []
    for _ in range(k): s.append(_cbd(_prf(eta1, sigma, n), eta1)); n += 1
    for _ in range(k): e.append(_cbd(_prf(eta1, sigma, n), eta1)); n += 1
    s_hat = [_ntt(p) for p in s]; e_hat = [_ntt(p) for p in e]
    t_hat = []
    for i in range(k):
        acc = e_hat[i]
        for j in range(k): acc = _add(acc, _mul(a[i][j], s_hat[j]))
        t_hat.append(acc)
    ek = b"".join(_enc(p, 12) for p in t_hat) + rho
    dk = b"".join(_enc(p, 12) for p in s_hat)
    return ek, dk


def _pke_encrypt(ek: bytes, m: bytes, r: bytes, level: int) -> bytes:
    k, eta1, eta2, du, dv = PARAMS[level]
    t_hat = [_dec(ek[384 * i:384 * (i + 1)], 12) for i in range(k)]
    a = _matrix(ek[384 * k:384 * k + 32], k); n = 0; y = []; e1 = []
    for _ in range(k): y.append(_cbd(_prf(eta1, r, n), eta1)); n += 1
    for _ in range(k): e1.append(_cbd(_prf(eta2, r, n), eta2)); n += 1
    e2 = _cbd(_prf(eta2, r, n), eta2)
    y_hat = [_ntt(p) for p in y]
    u = []
    for i in range(k):
        acc = [0] * 256
        for j in range(k): acc = _add(acc, _mul(a[j][i], y_hat[j]))
        u.append(_add(_intt(acc), e1[i]))
    mu = _decompress(_dec(m, 1), 1)
    acc = [0] * 256
    for j in range(k): acc = _add(acc, _mul(t_hat[j], y_hat[j]))
    v = _add(_add(_intt(acc), e2), mu)
    return b"".join(_enc(_compress(p, du), du) for p in u) + _enc(_compress(v, dv), dv)


def _pke_decrypt(dk: bytes, c: bytes, level: int) -> bytes:
    k, _e1, _e2, du, dv = PARAMS[level]
    u = [_decompress(_dec(c[32 * du * i:32 * du * (i + 1)], du), du) for i in range(k)]
    v = _decompress(_dec(c[32 * du * k:32 * (du * k + dv)], dv), dv)
    s_hat = [_dec(dk[384 * i:384 * (i + 1)], 12) for i in range(k)]
    acc = [0] * 256
    for j in range(k): acc = _add(acc, _mul(s_hat[j], _ntt(u[j])))
    w = _sub(v, _intt(acc))
    return _enc(_compress(w, 1), 1)


def keygen_internal(d: bytes, z: bytes, level: int = 768):
    """(ek, dk) – deterministisch aus d und z (je 32 Byte); 768: 1184/2400 Byte, 1024: 1568/3168 Byte."""
    ek, dk_pke = _pke_keygen(d, level)
    return ek, dk_pke + ek + _H(ek) + z


def check_ek(ek: bytes, level: int = 768) -> None:
    """Eingangsprüfung nach FIPS 203 (Länge und Modulus-Test)."""
    k = PARAMS[level][0]
    if len(ek) != sizes(level)[0]: raise ValueError("ML-KEM: falsche Schlüssellänge")
    for i in range(k):
        blk = ek[384 * i:384 * (i + 1)]
        if _enc(_dec(blk, 12), 12) != blk: raise ValueError("ML-KEM: ungültiger Schlüssel")


def encaps_internal(ek: bytes, m: bytes, level: int = 768):
    """(Geheimnis 32 Byte, Kapsel) mit vorgegebenem m (für Tests)."""
    kk, r = _G(m + _H(ek))
    return kk, _pke_encrypt(ek, m, r, level)


def decaps(dk: bytes, c: bytes, level: int = 768) -> bytes:
    k = PARAMS[level][0]
    ek_len, dk_len, ct_len = sizes(level)
    if len(c) != ct_len: raise ValueError("ML-KEM: falsche Kapsellänge")
    if len(dk) != dk_len: raise ValueError("ML-KEM: falsche Länge des privaten Schlüssels")
    dk_pke, ek = dk[:384 * k], dk[384 * k:768 * k + 32]
    h, z = dk[768 * k + 32:768 * k + 64], dk[768 * k + 64:]
    if _H(ek) != h: raise ValueError("ML-KEM: privater Schlüssel beschädigt")
    m2 = _pke_decrypt(dk_pke, c, level)
    k2, r2 = _G(m2 + h)
    kbar = _J(z + c)
    c2 = _pke_encrypt(ek, m2, r2, level)
    diff = 0
    for a, b in zip(c, c2): diff |= a ^ b
    return k2 if diff == 0 else kbar


class _Pub:
    LEVEL = 768

    def __init__(self, ek: bytes):
        self._ek = bytes(ek)

    @classmethod
    def from_public_bytes(cls, data: bytes):
        check_ek(bytes(data), cls.LEVEL)
        return cls(data)

    def public_bytes_raw(self) -> bytes:
        return self._ek

    def encapsulate(self):
        return encaps_internal(self._ek, os.urandom(32), self.LEVEL)


class _Priv:
    LEVEL = 768
    PUB = _Pub

    def __init__(self, seed: bytes):
        if len(seed) != 64: raise ValueError("ML-KEM: Seed muss 64 Byte lang sein")
        self._seed = bytes(seed)
        self._ek, self._dk = keygen_internal(seed[:32], seed[32:], self.LEVEL)

    @classmethod
    def generate(cls):
        return cls(os.urandom(64))

    @classmethod
    def from_seed_bytes(cls, seed: bytes):
        return cls(seed)

    def private_bytes_raw(self) -> bytes:
        return self._seed

    def public_key(self):
        return self.PUB(self._ek)

    def decapsulate(self, ct: bytes) -> bytes:
        return decaps(self._dk, bytes(ct), self.LEVEL)


class MLKEM768PublicKey(_Pub):
    LEVEL = 768


class MLKEM768PrivateKey(_Priv):
    LEVEL = 768
    PUB = MLKEM768PublicKey


class MLKEM1024PublicKey(_Pub):
    LEVEL = 1024


class MLKEM1024PrivateKey(_Priv):
    LEVEL = 1024
    PUB = MLKEM1024PublicKey
