import json, sys, hashlib, hmac, ctypes
sys.path.insert(0, (__import__("os").path.abspath(__file__ + "/../../..") + "/tests/stubs_full"))
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
L = open(sys.argv[1]).read().strip().splitlines()
js = json.loads(L[-1])
msg = b"abc"*100
def hk(ikm,salt,info,n):
    prk = hmac.new(salt, ikm, hashlib.sha512).digest(); out=b""; t=b""; i=1
    while len(out)<n: t=hmac.new(prk,t+info+bytes([i]),hashlib.sha512).digest(); out+=t; i+=1
    return out[:n]
sod = ctypes.CDLL("libsodium.so.23"); sod.sodium_init()
key = bytes(range(32)); nonce = bytes(100+i for i in range(24)); pt = ("Hallo Welt! "*20).encode(); aad=b"aad-data"
c = ctypes.create_string_buffer(len(pt)+16); cl = ctypes.c_ulonglong()
sod.crypto_aead_xchacha20poly1305_ietf_encrypt(c, ctypes.byref(cl), pt, ctypes.c_ulonglong(len(pt)), aad, ctypes.c_ulonglong(len(aad)), None, nonce, key)
exp = dict(sha256=hashlib.sha256(msg).hexdigest(), sha512=hashlib.sha512(msg).hexdigest(),
  hmac=hmac.new(b"key", msg, hashlib.sha512).hexdigest(), hkdf=hk(b"ikm",b"salt",b"info",150).hex(),
  shake=hashlib.shake_256(msg).digest(544).hex(), xc=c.raw[:cl.value].hex(), xcdec=True,
  a2small=Argon2id(salt=b"somesalt12345678", length=64, iterations=3, lanes=4, memory_cost=4096).derive(b"pw").hex(),
  scrypt=hashlib.scrypt(b"pw", salt=b"salt", n=1024, r=8, p=2, dklen=64).hex())
for k,v in exp.items(): print("OK " if js.get(k)==v else "FAIL", k)
print("a2 big", Argon2id(salt=b"somesalt12345678", length=64, iterations=4, lanes=4, memory_cost=327680).derive(b"pw").hex()[:32])
print("scrypt big", hashlib.scrypt(b"pw", salt=b"salt", n=1<<17, r=8, p=1, dklen=64, maxmem=1<<28).hex()[:32])
