import sys, json
sys.path.insert(0, (__import__("os").path.abspath(__file__ + "/../../..") + "")); sys.path.insert(1, (__import__("os").path.abspath(__file__ + "/../../..") + "/tests/stubs_full"))
from tropfen.core import mlkem_py as M
from tropfen.core.linkkeys import LinkKeys, sas_code, exchanged_bundle, transcript, commit_hash, session_okm, cpace_generator, CPACE_CI
from tropfen.core.keys import parse_extra
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives import serialization as S
d = bytes(range(32)); z = bytes(range(32, 64)); m = bytes(range(64, 96))
ek, dk = M.keygen_internal(d, z); ss, ct = M.encaps_internal(ek, m)
ek4, dk4 = M.keygen_internal(d, z, 1024); ss4, ct4 = M.encaps_internal(ek4, m, 1024)
sk = X25519PrivateKey.from_private_bytes(bytes(range(100, 132)))
pub = sk.public_key().public_bytes(S.Encoding.Raw, S.PublicFormat.Raw)
peer = X25519PrivateKey.from_private_bytes(bytes(range(7, 39))).public_key().public_bytes(S.Encoding.Raw, S.PublicFormat.Raw)
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
sh = sk.exchange(X25519PublicKey.from_public_bytes(peer))
kr = json.loads(sys.argv[1])
lk = LinkKeys(kr["s1_master"], kr["s2_master"], kr["s3_master"], parse_extra(kr["s3_zusatzschluessel"]), "")
root = bytes(range(64))
print(json.dumps(dict(ek=ek.hex(), dk=dk.hex(), ss=ss.hex(), ct=ct.hex(), ek4=ek4.hex(), dk4=dk4.hex(), ss4=ss4.hex(), ct4=ct4.hex(), pub=pub.hex(), sh=sh.hex(), fp=lk.fp.hex(), prs=lk.prs.hex(), kennung=lk.kennung,
  sas=sas_code(root, b"a" * 16, b"b" * 16), bund=list(exchanged_bundle(root, b"a" * 16, b"b" * 16)), tr=transcript(b"abc", b"", b"x" * 300).hex(),
  ok=session_okm(b"ikm", b"tr").hex(), gen=lk.cpace_generator(bytes(range(20))).hex(),
  gens=[cpace_generator(bytes([i]) * (i % 70), CPACE_CI, bytes([255 - i]) * (i % 23)).hex() for i in range(64)])))
