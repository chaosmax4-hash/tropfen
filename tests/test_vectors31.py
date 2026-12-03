"""Krypto-Bausteine von Tropfen 3.1 gegen offizielle Testvektoren.
   XChaCha20 kommt in 3.1 nur noch aus PyNaCl; ohne PyNaCl wird hier stubs_nacl/ benutzt (bildet die PyNaCl-API
   über „cryptography“ nach) – der Test prüft dann genau diese Nachbildung gegen den offiziellen Vektor."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
from loadmod import load
T = load(sys.argv[1] if len(sys.argv) > 1 else __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), ".."))
ok = True
def check(name, got, exp):
    global ok
    r = (got.hex() if isinstance(got, bytes) else got) == exp
    ok &= r
    print(("PASS " if r else "FAIL ") + name + ("" if r else f"\n  got {got.hex() if isinstance(got, bytes) else got}\n  exp {exp}"))
print("Backends:", T.CRYPTO_BACKEND)
pt = b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, sunscreen would be it."
aad, nonce, key = bytes.fromhex("50515253c0c1c2c3c4c5c6c7"), bytes(range(0x40, 0x58)), bytes(range(0x80, 0xa0))
ct = T._xenc(pt, aad, nonce, key)
check("XChaCha20-Poly1305 Tag (draft-xchacha A.3.1)", ct[-16:], "c0875924c1c7987947deafd8780acf49")
check("XChaCha20-Poly1305 CT[0:32]", ct[:32], "bd6d179d3e83d43b9576579493c0e939572a1700252bfaccbed2902c21396cbb")
try:
    T._xdec(ct[:-1] + bytes([ct[-1] ^ 1]), aad, nonce, key); check("Manipulation erkannt", "nein", "ja")
except T.CryptoError:
    check("Manipulation erkannt -> CryptoError", "ja", "ja")
if T._A2_BACKEND == "cryptography":
    check("Argon2id (RFC 9106 5.3)", T._argon2id_raw(b"\x01"*32, b"\x02"*16, 3, 32, 4, 32, secret=b"\x03"*8, ad=b"\x04"*12),
          "0d640df58d78766c08c037a34a8b53c9d01ef0452d75b65eb52520e96b01e659")
check("scrypt (RFC 7914, N=1024)", T._scrypt(b"password", b"NaCl", 1024, 8, 16, 64),
      "fdbabe1c9d3472007856e7190d01e9fe7c6ad7cbc8237830e77376634b3731622eaf30d92e22a3886ff109279d9830dac727afb94a83ee6d8360cbdfa2cc0640")
k = bytes.fromhex("603deb1015ca71be2b73aef0857d77811f352c073b6108d72d9810a30914dff4")
iv = bytes.fromhex("f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff")
p4 = bytes.fromhex("6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e5130c81c46a35ce411e5fbc1191a0a52eff69f2445df4f9b17ad2b417be66c3710")
check("AES-256-CTR (SP 800-38A F.5.5)", T.aes256_ctr(k, iv, p4),
      "601ec313775789a5b7a7f504bbf3d228f443e3ca4d62b59aca84e990cacaf5c52b0930daa23de94ce87017ba2d84988ddfc9c58db67aada613c2dd08457941a6")
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
import random
R = random.Random(5)
same = all(T.hkdf_sha512(i, s, inf, L) == HKDF(hashes.SHA512(), L, s, inf).derive(i)
           for i, s, inf, L in [(os.urandom(R.randrange(1, 90)), os.urandom(R.randrange(1, 40)), os.urandom(R.randrange(0, 50)),
                                 R.randrange(1, 300)) for _ in range(100)])
check("HKDF-SHA512 == cryptography (100 Zufallsfälle)", "ok" if same else "diff", "ok")
print("ALLE OK" if ok else "FEHLER"); sys.exit(0 if ok else 1)
