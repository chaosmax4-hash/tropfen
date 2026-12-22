"""(3.9.7) Referenz für tcore_kat397.mjs: dieselben Rechnungen mit unabhängigen Bibliotheken (hashlib/OpenSSL, hmac,
   argon2-cffi bzw. cryptography, PyNaCl bzw. libsodium). Liest JSON-Aufträge von stdin, gibt die Ergebnisse (hex) aus."""
import ctypes, hashlib, hmac, json, os, sys


def _xchacha():
    try:
        from nacl.bindings import crypto_aead_xchacha20poly1305_ietf_encrypt as f
        return f
    except ImportError:
        pass
    try:
        sod = ctypes.CDLL("libsodium.so.23"); sod.sodium_init()

        def f(m, aad, nonce, key):
            c = ctypes.create_string_buffer(len(m) + 16); cl = ctypes.c_ulonglong()
            sod.crypto_aead_xchacha20poly1305_ietf_encrypt(c, ctypes.byref(cl), m, ctypes.c_ulonglong(len(m)), aad,
                                                           ctypes.c_ulonglong(len(aad)), None, nonce, key)
            return c.raw[:cl.value]
        return f
    except OSError:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tests", "stubs_full"))
        from nacl.bindings import crypto_aead_xchacha20poly1305_ietf_encrypt as f
        return f


def argon2id(pw, salt, t, m, p, n):
    try:
        from argon2.low_level import hash_secret_raw, Type
        return hash_secret_raw(pw, salt, t, m, p, n, Type.ID)
    except ImportError:
        from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
        return Argon2id(salt=salt, length=n, iterations=t, lanes=p, memory_cost=m).derive(pw)


def hkdf512(ikm, salt, info, n):
    prk, out, t, i = hmac.new(salt, ikm, hashlib.sha512).digest(), b"", b"", 1
    while len(out) < n:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha512).digest(); out += t; i += 1
    return out[:n]


XC = _xchacha()
OPS = {
    "sha256": lambda a: hashlib.sha256(a["d"]).digest(), "sha512": lambda a: hashlib.sha512(a["d"]).digest(),
    "sha3_256": lambda a: hashlib.sha3_256(a["d"]).digest(), "sha3_512": lambda a: hashlib.sha3_512(a["d"]).digest(),
    "shake128": lambda a: hashlib.shake_128(a["d"]).digest(a["n"]), "shake256": lambda a: hashlib.shake_256(a["d"]).digest(a["n"]),
    "hmac256": lambda a: hmac.new(a["k"], a["d"], hashlib.sha256).digest(), "hmac512": lambda a: hmac.new(a["k"], a["d"], hashlib.sha512).digest(),
    "hkdf512": lambda a: hkdf512(a["ikm"], a["salt"], a["info"], a["n"]),
    "xc": lambda a: XC(a["m"], a["aad"], a["nonce"], a["key"]),
    "argon2id": lambda a: argon2id(a["pw"], a["salt"], a["t"], a["m"], a["p"], a["n"]),
    "scrypt": lambda a: hashlib.scrypt(a["pw"], salt=a["salt"], n=a["N"], r=a["r"], p=a["p"], dklen=a["n"]),
}
res = []
for j in json.load(sys.stdin):
    a = {k: (bytes.fromhex(v) if isinstance(v, str) else v) for k, v in j.items() if k != "op"}
    res.append(OPS[j["op"]](a).hex())
print(json.dumps(res))
