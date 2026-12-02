# Test-Stub: PyNaCl-API über "cryptography" + HChaCha20 (Testvektor-geprüft)
import struct
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
def _rotl(v,c): return ((v<<c)&0xffffffff)|(v>>(32-c))
def _hchacha20(key, n16):
    s=[0x61707865,0x3320646e,0x79622d32,0x6b206574]+list(struct.unpack("<8I",key))+list(struct.unpack("<4I",n16))
    def qr(a,b,c,d):
        s[a]=(s[a]+s[b])&0xffffffff; s[d]=_rotl(s[d]^s[a],16)
        s[c]=(s[c]+s[d])&0xffffffff; s[b]=_rotl(s[b]^s[c],12)
        s[a]=(s[a]+s[b])&0xffffffff; s[d]=_rotl(s[d]^s[a],8)
        s[c]=(s[c]+s[d])&0xffffffff; s[b]=_rotl(s[b]^s[c],7)
    for _ in range(10):
        qr(0,4,8,12);qr(1,5,9,13);qr(2,6,10,14);qr(3,7,11,15);qr(0,5,10,15);qr(1,6,11,12);qr(2,7,8,13);qr(3,4,9,14)
    return struct.pack("<8I",*(s[0:4]+s[12:16]))
crypto_aead_xchacha20poly1305_ietf_KEYBYTES=32
crypto_aead_xchacha20poly1305_ietf_NPUBBYTES=24
def crypto_aead_xchacha20poly1305_ietf_encrypt(m,aad,nonce,key):
    return ChaCha20Poly1305(_hchacha20(key,nonce[:16])).encrypt(b"\0"*4+nonce[16:],m,aad or None)
def crypto_aead_xchacha20poly1305_ietf_decrypt(c,aad,nonce,key):
    from cryptography.exceptions import InvalidTag
    from nacl.exceptions import CryptoError
    try:
        return ChaCha20Poly1305(_hchacha20(key,nonce[:16])).decrypt(b"\0"*4+nonce[16:],c,aad or None)
    except InvalidTag:
        raise CryptoError("Decryption failed. Ciphertext failed verification")
