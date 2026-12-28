"""Krypto-Schicht (3.9.7): Unterschriften für Nachrichten und Dateien (Ed25519). Der gemeinsame Schlüsselbund beweist nur, dass jemand aus der Runde
   geschrieben hat. Eine Unterschrift beweist, WER es war – auch in einer Gruppe, in der alle denselben Schlüsselbund haben.

   Unterschrift (102 Byte) = Zeit in ms (6) | öffentlicher Teil (32) | Ed25519-Signatur (64)
     signiert wird  "Tropfen-Unterschrift/1/" Art | 0 | Bindung (32) | Zeit (6) | Inhalt
       Art „Nachricht“: Inhalt = SHA-512(S1-Text) [| Angaben (8): Ablauf, core/angaben.py]       Art „Datei“: Inhalt = SHA-512(Metadaten) | SHA-512(Daten)
     Bindung = HKDF-SHA-512(Wurzel S2 [| S3-Geheimnis], "Tropfen-Unterschrift/1/Bindung|" Stufe): Die Unterschrift gilt nur in diesem Schlüsselbund und
       dieser Stufe. Sonst könnte ein Empfänger eine unterschriebene Nachricht neu verschlüsseln und jemand anderem schicken, als wäre sie für ihn.
   Sie steckt mit im Verschlüsselten: Von außen sieht niemand, ob und von wem etwas unterschrieben ist (core/s2.py, core/filecrypt.py).

   Ehrliche Grenzen: Die Zeit behauptet der Absender selbst. Ed25519 hält keinem großen Quantencomputer stand – wer eines Tages einen hat, könnte ab
   dann Unterschriften fälschen. Der Inhalt bleibt davon unberührt, für ihn gelten S1 bis S3."""
import hashlib, secrets, time

from tropfen.core.primitives import hkdf_sha512
from tropfen.core.s1daten import S1Daten
from tropfen.errors import CryptoError

try:
    from nacl.bindings import crypto_sign as _sign, crypto_sign_open as _open, crypto_sign_seed_keypair as _paar
except (ImportError, OSError):
    def _paar(seed): raise RuntimeError("Unterschriften brauchen PyNaCl (libsodium): pip install pynacl")
    _sign = _open = lambda *_a: _paar(b"")

CTX = b"Tropfen-Unterschrift/1/"
LAENGE = 6 + 32 + 64
NACHRICHT, DATEI = b"Nachricht", b"Datei"
_KLEIN = {bytes.fromhex(x) for x in (                       # Punkte kleiner Ordnung: mit ihnen gälte eine Unterschrift für alles Mögliche
    "0100000000000000000000000000000000000000000000000000000000000000", "ecffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff7f",
    "0000000000000000000000000000000000000000000000000000000000000080", "0000000000000000000000000000000000000000000000000000000000000000",
    "c7176a703d4dd84fba3c0b760d10670f2a2053fa2c39ccc64ec7fd7792ac037a", "c7176a703d4dd84fba3c0b760d10670f2a2053fa2c39ccc64ec7fd7792ac03fa",
    "26e8958fc2b227b045c3f489f2ef98f0d5dfac05d3c63339b13802886d53fc05", "26e8958fc2b227b045c3f489f2ef98f0d5dfac05d3c63339b13802886d53fc85")}


def neu() -> bytes:
    """Neue Unterschrift: 32 Zufallsbytes, die niemand sehen darf."""
    return secrets.token_bytes(32)


def oeffentlich(geheim: bytes) -> bytes: return _paar(geheim)[0]


def kennung(pk) -> str:
    """Zum Vergleichen am Telefon: 24 Zeichen in Vierergruppen (96 Bit)."""
    b = hashlib.sha512(CTX + b"Kennung|" + (bytes.fromhex(pk) if isinstance(pk, str) else pk)).digest()[:12].hex().upper()
    return "-".join(b[i:i + 4] for i in range(0, 24, 4))


def bindung(root2: bytes, s3_geheim: bytes = None) -> bytes:
    """root2: Wurzel S2 (kdf_root2, langsam gerechnet, hängt an Master S1 und S2); s3_geheim: nur bei Stufe 3 und Dateien."""
    return hkdf_sha512(root2 + (s3_geheim or b""), b"", CTX + b"Bindung|" + (b"3" if s3_geheim else b"2"), 32)


def _satz(art: bytes, bind: bytes, zeit: bytes, inhalt: bytes) -> bytes: return CTX + art + b"\0" + bind + zeit + inhalt


def unterschreiben(geheim: bytes, art: bytes, bind: bytes, inhalt: bytes, zeit_ms: int = None) -> bytes:
    zeit = min(max(0, int(time.time() * 1000) if zeit_ms is None else zeit_ms), 2 ** 48 - 1).to_bytes(6, "big")
    pk, sk = _paar(geheim)
    return zeit + pk + _sign(_satz(art, bind, zeit, inhalt), sk)[:64]


def pruefen(block: bytes, art: bytes, bind: bytes, inhalt: bytes) -> dict:
    """-> {pk (hex), zeit (ms), ok}. ok False: verändert, von einem anderen Schlüsselbund übernommen oder nicht von diesem Absender."""
    if len(block) != LAENGE: raise CryptoError("Unterschrift: Länge stimmt nicht")
    zeit, pk, sig = block[:6], block[6:38], block[38:]
    ok = pk not in _KLEIN and sig[:32] not in _KLEIN
    if ok:
        try: _open(sig + _satz(art, bind, zeit, inhalt), pk)
        except Exception as e:                              # nacl.exceptions.BadSignatureError (auch ein ungültiger Punkt)
            if isinstance(e, RuntimeError) and "PyNaCl" in str(e): raise
            ok = False
    return {"pk": pk.hex(), "zeit": int.from_bytes(zeit, "big"), "ok": ok}


# ---------------------------------------------------------------- in Nachrichten
def _nachricht(root1: bytes, c1: str):
    h = hashlib.sha512(c1.encode("utf-8")).digest()
    return h, S1Daten(hkdf_sha512(root1, h, CTX + b"S1", 32), CTX + b"S1")


def in_nachricht(geheim: bytes, c1: str, root1: bytes, bind: bytes, zeit_ms: int = None, angaben: bytes = b"") -> bytes:
    """Unterschrift zu einem S1-Text (und seinen Angaben im Klartext), schon durch S1 geschickt – so kommt sie mit in den S2-Umschlag (core/s2.py)."""
    h, s1 = _nachricht(root1, c1)
    return s1.verschluesseln(unterschreiben(geheim, NACHRICHT, bind, h + angaben, zeit_ms), h[:16])


def aus_nachricht(block: bytes, c1: str, root1: bytes, bind: bytes, angaben: bytes = b"") -> dict:
    h, s1 = _nachricht(root1, c1)
    return pruefen(s1.entschluesseln(block, h[:16]), NACHRICHT, bind, h + angaben)
