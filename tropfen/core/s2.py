"""Krypto-Schicht: S2 = XChaCha20-Poly1305 mit Schlüssel je Nachricht."""
import secrets
from tropfen.core.backends import _NPUBBYTES, _need_x, _xdec, _xenc
from tropfen.core.primitives import hkdf_sha512
from tropfen.errors import CryptoError, DecodeError


# =====================================================================================================
# S2 – XChaCha20-Poly1305, Schlüssel pro Nachricht
# =====================================================================================================
# Wurzel = kdf_root("S2", Master)  (Argon2id 125 MiB -> scrypt 128 MiB -> HKDF; gecacht)
# Nachrichtenschlüssel = HKDF-SHA-512(Wurzel, Salt = Nonce)   -> jede Nachricht hat ihren eigenen Schlüssel
# Ausgabe = QWERTZ32( Nonce(24) | XChaCha20-Poly1305( 03 | pad_len | pad | S1-Text , AAD = Kontext ) )
S2_CONTEXT = b"Tropfen3/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)"
S2_PAD_MIN, S2_PAD_MAX = 8, 64


def _s2_msg_key(root2: bytes, nonce: bytes) -> bytes:
    return hkdf_sha512(root2, nonce, S2_CONTEXT + b"|msg", 32)


def s2_seal(c1: str, root2: bytes) -> bytes:
    _need_x()
    nonce = secrets.token_bytes(_NPUBBYTES)
    pad = S2_PAD_MIN + secrets.randbelow(S2_PAD_MAX - S2_PAD_MIN + 1)
    payload = bytes([3, pad]) + secrets.token_bytes(pad) + c1.encode("utf-8")
    return nonce + _xenc(payload, S2_CONTEXT, nonce, _s2_msg_key(root2, nonce))


def s2_open(raw: bytes, root2: bytes) -> str:
    """Wirft CryptoError (falscher Master S2 / beschädigt) oder DecodeError (Format)."""
    _need_x()
    if len(raw) < _NPUBBYTES + 16 + 2: raise CryptoError("S2: zu kurz")
    nonce = raw[:_NPUBBYTES]
    msg = _xdec(raw[_NPUBBYTES:], S2_CONTEXT, nonce, _s2_msg_key(root2, nonce))
    if msg[0] != 3 or len(msg) < 2 + msg[1]: raise DecodeError("S2: unbekanntes Innenformat")
    return msg[2 + msg[1]:].decode("utf-8")
