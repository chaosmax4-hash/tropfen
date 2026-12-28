"""Ein Sicherheitsschlüssel aus Software – nur für Prüfungen (tests/test_schloss397.py). Kann das Nötigste von CTAP 2.1: getInfo, clientPIN (Protokoll 1 und
2, PIN prüfen und Token), makeCredential und getAssertion mit „hmac-secret“. Geheimnisse liegen offen im Speicher, sicher ist hier nichts."""
import hashlib, hmac, os, struct

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from fido2 import cbor
from fido2.ctap import CtapDevice, CtapError
from fido2.hid import CAPABILITY

E = CtapError.ERR


def _aes(key, iv, daten, ent):
    c = Cipher(algorithms.AES(key), modes.CBC(iv)); c = c.decryptor() if ent else c.encryptor()
    return c.update(daten) + c.finalize()


class SoftKey(CtapDevice):
    def __init__(self, pin="1234", hmac_secret=True):
        self.pin, self.kann, self.keys, self.beruehrt, self.versuche = pin, hmac_secret, {}, 0, 8
        self.ka, self.token = ec.generate_private_key(ec.SECP256R1()), os.urandom(32)

    capabilities = CAPABILITY.CBOR

    @classmethod
    def list_devices(cls): return iter(())

    def call(self, cmd, data=b"", event=None, on_keepalive=None):
        try: return b"\0" + self._los(data[0], cbor.decode(data[1:]) if len(data) > 1 else {}, on_keepalive)
        except CtapError as ex: return bytes([ex.code])

    def _los(self, was, a, beruehren):
        if was == 4:
            return cbor.encode({1: ["FIDO_2_0", "FIDO_2_1"], 2: ["hmac-secret"] if self.kann else [], 3: b"\7" * 16, 4: {"rk": True, "up": True, "plat": False, "clientPin": bool(self.pin), "pinUvAuthToken": True},
                                5: 1200, 6: [2, 1], 7: 8, 8: 64, 9: ["usb"], 10: [{"alg": -7, "type": "public-key"}]})
        if was == 6: return self._clientpin(a)
        if beruehren: beruehren(2)                             # „bitte berühren“
        self.beruehrt += 1
        return self._neu(a) if was == 1 else self._nachweis(a)

    # ---- PIN und gemeinsamer Schlüssel
    def _gemeinsam(self, prot, cose):
        z = self.ka.exchange(ec.ECDH(), ec.EllipticCurvePublicNumbers(int.from_bytes(cose[-2], "big"), int.from_bytes(cose[-3], "big"), ec.SECP256R1()).public_key())
        if prot == 1: return hashlib.sha256(z).digest(), hashlib.sha256(z).digest()
        prk = hmac.new(bytes(32), z, hashlib.sha256).digest()
        return tuple(hmac.new(prk, info + b"\1", hashlib.sha256).digest() for info in (b"CTAP2 HMAC key", b"CTAP2 AES key"))

    def _ver(self, prot, k, x):
        iv = bytes(16) if prot == 1 else os.urandom(16)
        return (b"" if prot == 1 else iv) + _aes(k, iv, x, False)

    def _ent(self, prot, k, x): return _aes(k, bytes(16), x, True) if prot == 1 else _aes(k, x[:16], x[16:], True)

    def _mac(self, prot, k, x): return hmac.new(k, x, hashlib.sha256).digest()[:16 if prot == 1 else 32]

    def _clientpin(self, a):
        prot, was = a.get(1), a[2]
        if was == 1: return cbor.encode({3: self.versuche})
        if was == 2:
            n = self.ka.public_key().public_numbers()
            return cbor.encode({1: {1: 2, 3: -25, -1: 1, -2: n.x.to_bytes(32, "big"), -3: n.y.to_bytes(32, "big")}})
        if was in (5, 9):
            _mk, ak = self._gemeinsam(prot, a[3])
            if self.versuche <= 0: raise CtapError(E.PIN_BLOCKED)
            if self._ent(prot, ak, a[6]) != hashlib.sha256(self.pin.encode()).digest()[:16]:
                self.versuche -= 1; self.ka = ec.generate_private_key(ec.SECP256R1()); raise CtapError(E.PIN_INVALID)
            self.versuche = 8
            return cbor.encode({2: self._ver(prot, ak, self.token)})
        raise CtapError(E.INVALID_COMMAND)

    def _uv(self, prot, tag, cdh):
        if not self.pin: return False
        if tag is None: raise CtapError(E.PUAT_REQUIRED)
        if not hmac.compare_digest(self._mac(prot, self.token, cdh), tag): raise CtapError(E.PIN_AUTH_INVALID)
        return True

    # ---- Einrichten und benutzen
    def _neu(self, a):
        cdh, rp = a[1], a[2]["id"]
        if any(x["id"] in self.keys for x in a.get(5) or []): raise CtapError(E.CREDENTIAL_EXCLUDED)
        uv, cid, k = self._uv(a.get(9), a.get(8), cdh), os.urandom(32), ec.generate_private_key(ec.SECP256R1())
        self.keys[cid] = (rp, k, os.urandom(32), os.urandom(32)); n = k.public_key().public_numbers()     # zwei Geheimnisse: mit und ohne PIN
        ext = cbor.encode({"hmac-secret": True}) if self.kann and (a.get(6) or {}).get("hmac-secret") else b""
        ad = hashlib.sha256(rp.encode()).digest() + bytes([1 | 4 * uv | 0x40 | 0x80 * bool(ext)]) + bytes(4) + b"\7" * 16 + struct.pack(">H", len(cid)) + cid + \
            cbor.encode({1: 2, 3: -7, -1: 1, -2: n.x.to_bytes(32, "big"), -3: n.y.to_bytes(32, "big")}) + ext
        return cbor.encode({1: "none", 2: ad, 3: {}})

    def _nachweis(self, a):
        rp, cdh, wahl = a[1], a[2], [x["id"] for x in a.get(3) or [] if x["id"] in self.keys and self.keys[x["id"]][0] == a[1]]
        if not wahl: self.beruehrt -= 1; raise CtapError(E.NO_CREDENTIALS)
        if (a.get(5) or {}).get("up") is False: self.beruehrt -= 1       # nur nachsehen, ob es ihn gibt
        uv = self._uv(a.get(7), a.get(6), cdh) if a.get(6) is not None else False
        cid = wahl[0]; _rp, k, ohne, mit = self.keys[cid]; ext = b""; hs = (a.get(4) or {}).get("hmac-secret")
        if hs:
            prot = hs.get(4, 1); mk, ak = self._gemeinsam(prot, hs[1])
            if not hmac.compare_digest(self._mac(prot, mk, hs[2]), hs[3]): raise CtapError(E.PIN_AUTH_INVALID)
            salz = self._ent(prot, ak, hs[2]); aus = b"".join(hmac.new(mit if uv else ohne, salz[i:i + 32], hashlib.sha256).digest() for i in range(0, len(salz), 32))
            ext = cbor.encode({"hmac-secret": self._ver(prot, ak, aus)})
        ad = hashlib.sha256(rp.encode()).digest() + bytes([1 | 4 * uv | 0x80 * bool(ext)]) + struct.pack(">I", 1) + ext
        return cbor.encode({1: {"id": cid, "type": "public-key"}, 2: ad, 3: k.sign(ad + cdh, ec.ECDSA(hashes.SHA256()))})


_ = serialization                                              # (cryptography lädt es sonst erst mitten in der Prüfung)
