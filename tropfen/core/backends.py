"""Krypto-Schicht: Anbindung geprüfter Bibliotheken (PyNaCl, cryptography, argon2-cffi, hashlib-scrypt)."""
import hashlib
from tropfen.errors import CryptoError


_KEYBYTES, _NPUBBYTES = 32, 24
_HAS_X = True
try:
    from nacl.bindings import (
        crypto_aead_xchacha20poly1305_ietf_encrypt as _nacl_xenc,
        crypto_aead_xchacha20poly1305_ietf_decrypt as _nacl_xdec,
    )
    from nacl.exceptions import CryptoError as _NaclCryptoError
    _X_BACKEND = "PyNaCl"

    def _xenc(msg: bytes, aad: bytes, nonce: bytes, key: bytes) -> bytes:
        return _nacl_xenc(msg, aad, nonce, key)

    def _xdec(ct: bytes, aad: bytes, nonce: bytes, key: bytes) -> bytes:
        try:
            return _nacl_xdec(ct, aad, nonce, key)
        except _NaclCryptoError:
            raise CryptoError("Authentifizierung fehlgeschlagen") from None
except (ImportError, OSError):
    # XChaCha20-Poly1305 nur aus libsodium (PyNaCl) – keine selbstgeschriebene HChaCha20-Ersatzlösung mehr.
    _HAS_X = False
    _X_BACKEND = None
    def _xenc(msg, aad, nonce, key):
        raise RuntimeError("XChaCha20-Poly1305 benötigt PyNaCl (libsodium): pip install pynacl")
    def _xdec(ct, aad, nonce, key):
        raise RuntimeError("XChaCha20-Poly1305 benötigt PyNaCl (libsodium): pip install pynacl")

_HAS_ARGON2 = True
try:
    from argon2.exceptions import HashingError as _A2Fehler
    from argon2.low_level import hash_secret_raw as _a2_raw, Type as _A2Type
    _A2_BACKEND = "argon2-cffi"

    def _argon2id_raw(pw: bytes, salt: bytes, t: int, m: int, p: int, length: int, *, secret=None, ad=None) -> bytes:
        if secret or ad:
            raise NotImplementedError("secret/ad nur im cryptography-Backend")
        try: return _a2_raw(pw, salt, time_cost=t, memory_cost=m, parallelism=p, hash_len=length, type=_A2Type.ID)
        except _A2Fehler as e:                 # (3.9.7) alte 32-Bit-Handys: genug Speicher frei, aber keine Lücke dieser Größe – dann in Stücken
            if "emory" not in str(e): raise
            from tropfen.core import argonteile
            return argonteile.rechnen(pw, salt, t, m, p, length)
except (ImportError, OSError):
    try:
        from cryptography.hazmat.primitives.kdf.argon2 import Argon2id as _CA2
        _A2_BACKEND = "cryptography"

        def _argon2id_raw(pw: bytes, salt: bytes, t: int, m: int, p: int, length: int, *, secret=None, ad=None) -> bytes:
            return _CA2(salt=salt, length=length, iterations=t, lanes=p, memory_cost=m,
                        ad=ad, secret=secret).derive(pw)
    except (ImportError, OSError):
        _HAS_ARGON2 = False
        _A2_BACKEND = None

        def _argon2id_raw(pw: bytes, salt: bytes, t: int, m: int, p: int, length: int, *, secret=None, ad=None) -> bytes:
            _need_argon2()                     # klare Meldung statt ImportError beim Programmstart (Pakete fehlen)




def _need_x():
    if not _HAS_X:
        raise RuntimeError("Stufe 2 und 3 brauchen XChaCha20-Poly1305 aus libsodium: pip install pynacl")


def _need_argon2():
    if not _HAS_ARGON2: raise RuntimeError("Argon2id benötigt: pip install argon2-cffi  (oder: pip install cryptography)")


# ---------- scrypt (Standardbibliothek, ersatzweise „cryptography“) ----------
if hasattr(hashlib, "scrypt"):
    _SCRYPT_BACKEND = "hashlib"

    def _scrypt(pw: bytes, salt: bytes, n: int, r: int, p: int, dklen: int) -> bytes:
        return hashlib.scrypt(pw, salt=salt, n=n, r=r, p=p, dklen=dklen, maxmem=2 * 128 * r * n * p + (32 << 20))
else:
    try:
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt as _CScrypt
        _SCRYPT_BACKEND = "cryptography"

        def _scrypt(pw: bytes, salt: bytes, n: int, r: int, p: int, dklen: int) -> bytes:
            return _CScrypt(salt=salt, length=dklen, n=n, r=r, p=p).derive(pw)
    except (ImportError, OSError):
        _SCRYPT_BACKEND = None

        def _scrypt(pw, salt, n, r, p, dklen):
            raise RuntimeError("scrypt fehlt (Python mit OpenSSL ≥ 1.1 oder: pip install cryptography)")
_HAS_SCRYPT = _SCRYPT_BACKEND is not None


# ---------- AES-256 (für die zusätzliche S3-Schicht) ----------
# AES-256-CTR nur aus „cryptography“ (OpenSSL, mit AES-NI). Eine Python-AES mit Tabellen wäre anfällig für
# Cache-Timing-Angriffe und langsam – deshalb keine Ersatzlösung.
try:
    from cryptography.hazmat.primitives.ciphers import Cipher as _Cipher, algorithms as _alg, modes as _modes
    _AES_BACKEND = "cryptography"

    def aes256_ctr(key: bytes, iv16: bytes, data: bytes) -> bytes:
        if len(key) != 32 or len(iv16) != 16:
            raise ValueError("AES-256-CTR: Schlüssel muss 32 Byte, IV 16 Byte lang sein.")
        enc = _Cipher(_alg.AES(key), _modes.CTR(iv16)).encryptor()
        return enc.update(data) + enc.finalize()
except (ImportError, OSError):
    _AES_BACKEND = None
    def aes256_ctr(key: bytes, iv16: bytes, data: bytes) -> bytes:
        raise RuntimeError("AES-256-CTR (Stufe 3) benötigt: pip install cryptography")

CRYPTO_BACKEND = (f"AEAD={_X_BACKEND or '–'}, Argon2id={_A2_BACKEND or '–'}, scrypt={_SCRYPT_BACKEND or '–'}, "
                  f"AES={_AES_BACKEND or 'MISSING'}")
