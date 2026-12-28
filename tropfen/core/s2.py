"""Krypto-Schicht: S2 = XChaCha20-Poly1305 mit Schlüssel je Nachricht."""
import hmac, secrets
from tropfen.core import merkzeichen
from tropfen.core.backends import _NPUBBYTES, _need_x, _xdec, _xenc
from tropfen.core.primitives import hkdf_sha512, sha256
from tropfen.errors import CryptoError, DecodeError


# =====================================================================================================
# S2 – XChaCha20-Poly1305, Schlüssel pro Nachricht
# =====================================================================================================
# Generation 4 (3.9.7, wird geschrieben):
#   Wurzel = kdf_root2(Master S2, Master S1)  (Argon2id 125 MiB -> scrypt 128 MiB -> HKDF; Salt je Schlüsselbund)
#   Nonce  = 22 Zufallsbytes | Kennzeichen (2): SHA-256("Tropfen4/S2|Nonce|" | Zufall)[0:2] – so erkennt der Leser die
#            Generation, ohne erst beide Wurzeln auszurechnen (alte Nachrichten tragen es nur in 1 von 65 536 Fällen)
#   Schlüssel = HKDF-SHA-512(Wurzel, Salt = Nonce)   -> jede Nachricht hat ihren eigenen
#   Bindung   = HKDF-SHA-512(Wurzel, Nonce, "|bindung") steht INNEN vor dem Text (Grok E5): Poly1305 allein legt den
#            Schlüssel nicht fest – wer zwei Schlüsselbunde kennt, könnte EINE Nachricht bauen, die mit jedem etwas
#            anderes ergibt. Mit der Bindung passt sie nur zu einem. Innen, damit sie unter S3 verborgen bleibt.
#   Polster   auf volle 64 Byte (Grok E6): die Länge verrät nur noch Schritte von 64 statt fast jedes Byte
#   Ausgabe = QWERTZ32( Nonce(24) | XChaCha20-Poly1305( 04 | Bindung(32) | pad_len | pad | S1-Text , AAD = Kontext ) )
#   Die erste Zahl sagt, was zwischen Polster und S1-Text noch steht: 04 nichts, +1 eine Unterschrift (102 Byte, core/signatur.py), +2 Angaben
#   (8 Byte: Ablauf und „nur einmal öffnen“, core/angaben.py) – beides durch S1 geschickt, die Unterschrift zuerst. Von außen sieht man es nicht.
# Generation 3 (Tropfen 3.0 bis 3.9.6, nur noch lesen): Wurzel = kdf_root("S2", Master S2) mit festem Salt,
#   innen 03 | pad_len (8–64, zufällig) | pad | S1-Text, ohne Kennzeichen und Bindung.
S2_CONTEXT = b"Tropfen4/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)|Bindung"
S2_CONTEXT3 = b"Tropfen3/S2|XChaCha20-Poly1305|HKDF-SHA512(Wurzel,Nonce)"
S2_BLOCK = 64                                     # Länge des Innenteils: immer ein Vielfaches davon
S2_KOPF = 1 + 32 + 1                              # Generation, Bindung, Polster-Länge
S2_UNTERSCHRIFT, S2_ANGABEN = 102, 8


def _s2_msg_key(root2: bytes, nonce: bytes, context: bytes = S2_CONTEXT) -> bytes:
    return hkdf_sha512(root2, nonce, context + b"|msg", 32)


def _s2_bindung(root2: bytes, nonce: bytes) -> bytes:
    return hkdf_sha512(root2, nonce, S2_CONTEXT + b"|bindung", 32)


def _kennzeichen(zufall: bytes) -> bytes:
    return sha256(b"Tropfen4/S2|Nonce|" + zufall)[:2]


def s2_neu(raw: bytes) -> bool:
    """Trägt die Nonce das Kennzeichen von Generation 4? (Fehlt es, ist es sicher Generation 3 oder 2.x.)"""
    n = _NPUBBYTES - 2
    return len(raw) >= _NPUBBYTES and raw[n:n + 2] == _kennzeichen(raw[:n])


def s2_seal(c1: str, root2: bytes, unterschrift: bytes = b"", angaben: bytes = b"") -> bytes:
    """root2 = kdf_root2(Master S2, Master S1); unterschrift: aus signatur.in_nachricht, angaben: aus angaben.in_nachricht, leer = ohne"""
    _need_x()
    z = merkzeichen.nonce(_NPUBBYTES - 2, merkzeichen.S2)              # Zufall; hinten steht auf Wunsch das Merkzeichen
    nonce = z + _kennzeichen(z)
    text = c1.encode("utf-8")
    if len(unterschrift) not in (0, S2_UNTERSCHRIFT) or len(angaben) not in (0, S2_ANGABEN): raise ValueError("S2: Unterschrift oder Angaben haben die falsche Länge")
    mit = unterschrift + angaben
    pad = -(S2_KOPF + len(mit) + len(text)) % S2_BLOCK
    payload = bytes([4 | (1 if unterschrift else 0) | (2 if angaben else 0)]) + _s2_bindung(root2, nonce) + bytes([pad]) + secrets.token_bytes(pad) + mit + text
    return nonce + _xenc(payload, S2_CONTEXT, nonce, _s2_msg_key(root2, nonce))


def s2_open(raw: bytes, root2: bytes) -> str: return s2_oeffnen(raw, root2)[0]


def s2_oeffnen(raw: bytes, root2: bytes) -> tuple:
    """Generation 4: (S1-Text, Unterschrift oder b"", Angaben oder b""). Wirft CryptoError (falscher Master S1/S2 / beschädigt) oder DecodeError (Format)."""
    _need_x()
    if len(raw) < _NPUBBYTES + 16 + S2_KOPF: raise CryptoError("S2: zu kurz")
    nonce = raw[:_NPUBBYTES]
    msg = _xdec(raw[_NPUBBYTES:], S2_CONTEXT, nonce, _s2_msg_key(root2, nonce))
    if not hmac.compare_digest(msg[1:33], _s2_bindung(root2, nonce)): raise CryptoError("S2: Schlüssel-Bindung passt nicht")
    if not 4 <= msg[0] <= 7: raise DecodeError("S2: unbekanntes Innenformat")
    ab = S2_KOPF + msg[33]; sig = ab + (S2_UNTERSCHRIFT if msg[0] & 1 else 0); ang = sig + (S2_ANGABEN if msg[0] & 2 else 0)
    if len(msg) < ang: raise DecodeError("S2: unbekanntes Innenformat")
    return msg[ang:].decode("utf-8"), msg[ab:sig], msg[sig:ang]


def s2_open3(raw: bytes, root3: bytes) -> str:
    """Generation 3 (Tropfen 3.0 bis 3.9.6), nur lesen. root3 = kdf_root("S2", Master S2)"""
    _need_x()
    if len(raw) < _NPUBBYTES + 16 + 2: raise CryptoError("S2: zu kurz")
    nonce = raw[:_NPUBBYTES]
    msg = _xdec(raw[_NPUBBYTES:], S2_CONTEXT3, nonce, _s2_msg_key(root3, nonce, S2_CONTEXT3))
    if msg[0] != 3 or len(msg) < 2 + msg[1]: raise DecodeError("S2: unbekanntes Innenformat")
    return msg[2 + msg[1]:].decode("utf-8")
