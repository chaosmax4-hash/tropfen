"""Für die Prüfungen der Updates: ein Schlüssel nur für Tests (er öffnet nichts und unterschreibt nichts Echtes) und Listen damit wie
   android/selbst-bauen/Unterschreiben.java. einsetzen() lässt Tropfen diesen Schlüssel statt des echten benutzen."""
import base64, functools, hashlib
from tropfen.data import unterschrift as U

P = int("ccc671e80565623a1e71458fabfcf8b4a8f5ba5a3ea4db3b2f2ddaabd7234ff635897e65a8472cb6ed59b24d90a4cb13a5b0abe7f879d63533325f1057f683b4"
        "507c04cf5ed6d62f7b8c2b52260c298dfe50e449400c795f420ebd6b18f8f10d51dc13e3298be60bfae5e0a63d74be2a22c8dced16cbba3d61b44c7f55a6b98c"
        "747bf884afcdb2aac3da1e822767dfffc95f66008cb41deb7a0ef119a854b4464708f67135a851b651de196a574051cb54fb6ef98167bac2eebe0346817c07d9", 16)
Q = int("e764cd964482926c0541977329fed9ea05e5d199eab4c2dae4eaf0014a7904bda4549f6debf15f531c7831c57e61d5261f59a2160e58be855529ac7ce7d3d622"
        "7e8bedf68541d80468082aab77376d7ff8c380b3752edaa64da257df6bb673cbbf385329c7deae97d2e9f9d03700c37cf13e46f3d9e28a336372b1bb96c44a9c"
        "579fb8cabb96ee6feb2662e44d2478bb58f0b01eaa57ea797574fed853dbd196082ccd8db13dd51e77551a82876bea0125a9b15a1dbe76396665ed2d353f8a1f", 16)
N, D = P * Q, pow(U.E, -1, (P - 1) * (Q - 1))


def liste(version: str, dateien: dict, staende: dict = None, zeilen: str = None) -> bytes:
    """UNTERSCHRIFT.txt für {Name: Inhalt} (oder Prüfsumme als Text), staende: {Name: Stand}, zeilen: eigener Text statt der erzeugten."""
    if zeilen is None:
        staende = {n: 2026122214 for n in dateien} if staende is None else staende
        zeilen = "".join(f"# Stand {s}  {n}\n" for n, s in staende.items()) + \
            "".join(f"{b if isinstance(b, str) else hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in dateien.items())
    text = f"# Tropfen-Unterschrift v1\n# Version {version}\n# Commit {'0' * 40}\n{zeilen}".encode()
    t = U._SHA256_INFO + hashlib.sha256(text).digest()
    sig = pow(int.from_bytes(b"\x00\x01" + b"\xff" * (384 - 3 - len(t)) + b"\x00" + t, "big"), D, N).to_bytes(384, "big")
    return text + b"# Unterschrift RSA-3072 SHA-256\n" + base64.b64encode(sig) + b"\n"


def einsetzen():
    U.lesen = functools.partial(U.lesen, n=N)
