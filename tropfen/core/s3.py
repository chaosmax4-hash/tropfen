"""Krypto-Schicht: S3 = SHAKE256 -> XChaCha20-Poly1305 -> AES-256-CTR, HMAC-SHA-512, Salt dreifach. Auf Wunsch vier Zusatz-Schichten darüber."""
import hashlib, hmac, secrets
from typing import Optional, Tuple
from tropfen.core import merkzeichen, zusatz as Z
from tropfen.core.backends import _NPUBBYTES, _need_x, _xdec, _xenc, aes256_ctr
from tropfen.core.kdf import KDF_S3_A2, KDF_S3_SCRYPT, _kdf_chain
from tropfen.core.primitives import _secret_cache, _xor, hkdf_sha512
from tropfen.errors import CryptoError, DecodeError
from tropfen.legacy.legacy2x import alt_s6_format


@_secret_cache(maxsize=160)                    # eine Datei kann für 128 Schlüsselbunde sein (core/filecrypt.py)
def kdf_s3(secret: bytes, salt: bytes) -> Tuple[bytes, bytes, bytes, bytes, bytes]:
    """S3-Schlüssel pro Nachricht: (k_aead, k_shake, k_aes, k_mac, k_zusatz) – unabhängig per HKDF.
       Nur innerhalb eines Auftrags zwischengespeichert: Selbsttest und Auto-Korrektur rechnen Argon2id nicht neu."""
    okm = _kdf_chain(secret, salt, b"Tropfen3/S3", KDF_S3_A2, KDF_S3_SCRYPT)
    k = lambda lab, n: hkdf_sha512(okm, salt, S3_CONTEXT + b"|" + lab, n)
    return k(b"aead", 32), k(b"shake", 32), k(b"aes", 32), k(b"mac", 64), k(b"zusatz", 64)


# =====================================================================================================
# S3 – Hochsicherheit (Kaskade aus drei Chiffren-Familien)
# =====================================================================================================
# Geheimnis  = s3_secret(Master S3, Zusatzschlüssel)
# Schlüssel  = kdf_s3(Geheimnis, Salt 32 B zufällig): Argon2id 320 MiB -> scrypt 128 MiB -> HKDF -> 4 Teilschlüssel
# Klartext   = "T3" | Länge(4) | S2-Bytes | Nullen bis Vielfaches von 256 B
# Schicht 1  = XOR SHAKE256(k_shake | Nonce)                     Keccak / SHA-3     (Schwamm-Konstruktion)
# Schicht 2  = XChaCha20-Poly1305(k_aead, Nonce, AAD=Kontext|Salt) ChaCha            (ARX)
# Schicht 3  = AES-256-CTR(k_aes, IV = Nonce[0:16])               AES / Rijndael     (SPN)  – NEU „oben drauf“
# Tag        = HMAC-SHA-512(k_mac, Kontext|Salt|Nonce|Chiffre)[0:32]   (zweiter MAC + Key-Commitment)
# Ausgabe    = QWERTZ32( Salt | Salt | Salt | Nonce | Tag | Chiffre )
# Zusatz-Schichten (3.9.7, nur wenn eingeschaltet; core/zusatz.py): Kalyna, Kuznyechik, SM4 und ARIA über der Chiffre von Schicht 3 (Satz 1),
#              auf Wunsch dazu Camellia, SEED, LEA, Serpent und Twofish (Satz 2); der Tag geht über das Ergebnis und benutzt den Kontext
#              des Satzes. Länge und Aussehen bleiben gleich: Von außen ist nicht zu sehen, ob sie an sind. Wer öffnet, probiert alle drei
#              Tags (billig, Argon2id läuft nur einmal).
# Der Salt steht dreimal da: Bitfehler darin werden per Mehrheitsentscheid behoben, ohne Argon2 neu zu rechnen.
S3_CONTEXT = (b"Tropfen3/S3|Argon2id(t=4,m=320MiB,p=4)+scrypt(N=2^17,r=8)|HKDF-SHA512|"
              b"SHAKE256>XChaCha20-Poly1305>AES-256-CTR|HMAC-SHA512-256")
S3_KONTEXTE = (S3_CONTEXT, *(b"Tropfen3.9.7/S3+Zusatz|" + Z.name(n).encode("ascii") + b"|CTR|HMAC-SHA512-256" for n in (1, 2)))
S3_SALT_LEN, S3_SALT_COPIES, S3_TAG_LEN, S3_BUCKET = 32, 3, 32, 256
# Summe der abweichenden Bits über die drei Kopienpaare. Zufälliger Müll liegt bei ≈384 (±15), ein echter S3-Text
# mit k gestörten Salt-Bits bei 2·k. 96 trennt beides sicher und erlaubt ≈48 gestörte Salt-Bits.
# Hinweis: Keine Schwelle verhindert, dass dasselbe Bit in zwei Kopien kippt (Abweichung nur 2) – dann wählt die
# Mehrheit falsch und der HMAC schlägt fehl. Pro Nachricht einmal Argon2id ist bei passwortbasierter
# Verschlüsselung unvermeidbar; die Auto-Suche begrenzt die Zahl verschiedener Salts (DecodeContext).
S3_SALT_DIFF_MAX = 96
_S3_HEAD = S3_SALT_LEN * S3_SALT_COPIES + _NPUBBYTES + S3_TAG_LEN          # 152


def _majority3(a: bytes, b: bytes, c: bytes) -> bytes:
    x, y, z = (int.from_bytes(v, "big") for v in (a, b, c))
    return ((x & y) | (x & z) | (y & z)).to_bytes(len(a), "big")


def s3_format(raw_len: int) -> Optional[int]:
    """3 = Tropfen 3.0, 1/2 = Altformat (2.0/2.1), None = keine passende Länge."""
    if raw_len >= _S3_HEAD + 16 + S3_BUCKET and (raw_len - _S3_HEAD - 16) % S3_BUCKET == 0: return 3
    return alt_s6_format(raw_len)


def s3_salt(raw: bytes) -> Tuple[bytes, int]:
    """(Mehrheits-Salt, Anzahl abweichender Bits zwischen den Kopien)."""
    L = S3_SALT_LEN
    a, b, c = raw[:L], raw[L:2 * L], raw[2 * L:3 * L]
    diff = sum(bin(int.from_bytes(_xor(u, v), "big")).count("1") for u, v in ((a, b), (a, c), (b, c)))
    return _majority3(a, b, c), diff


def _s3_stream(k_shake: bytes, nonce: bytes, n: int) -> bytes:
    return hashlib.shake_256(b"Tropfen3/S3/shake|" + k_shake + nonce).digest(n)


def _tag(k_mac: bytes, satz: int, salt: bytes, nonce: bytes, c: bytes) -> bytes:
    return hmac.new(k_mac, S3_KONTEXTE[satz] + salt + nonce + c, hashlib.sha512).digest()[:S3_TAG_LEN]


def _zusatz(k_zusatz: bytes, nonce: bytes, c: bytes, satz: int) -> bytes:
    """Zusatz-Schichten auflegen oder abnehmen (dasselbe); eigene Schlüssel je Nachricht (Salt und Nonce)"""
    return Z.auflegen(Z.material(hkdf_sha512(k_zusatz, nonce, b"Tropfen/extra|Nachricht", 64), satz), 0, c)


def s3_seal(inner: bytes, secret: bytes, zusatz: int = 0) -> bytes:
    """zusatz: 1 = Kalyna, Kuznyechik, SM4 und ARIA kommen über S3 (core/zusatz.py), 2 = dazu noch fünf (zusatz2.py), 0 = ohne"""
    _need_x(); zusatz = Z.satz(zusatz)
    if len(inner) > 0xFFFFFFFF:                          # (3.9.7, Grok C-26) die Länge steht in 4 Byte
        raise ValueError("S3: Text zu groß (über 4 GiB) – bitte als Datei verschlüsseln.")
    salt = secrets.token_bytes(S3_SALT_LEN); nonce = merkzeichen.nonce(_NPUBBYTES, merkzeichen.S3, salt)
    k_aead, k_shake, k_aes, k_mac, k_zusatz = kdf_s3(secret, salt)
    body = b"T3" + len(inner).to_bytes(4, "big") + inner
    body += b"\x00" * ((-len(body)) % S3_BUCKET)
    c1 = _xor(body, _s3_stream(k_shake, nonce, len(body)))
    c2 = _xenc(c1, S3_CONTEXT + salt, nonce, k_aead)
    c3 = aes256_ctr(k_aes, nonce[:16], c2)
    if zusatz: c3 = _zusatz(k_zusatz, nonce, c3, zusatz)
    raw = salt * S3_SALT_COPIES + nonce + _tag(k_mac, zusatz, salt, nonce, c3) + c3
    if s3_oeffnen(raw, secret) != (inner, zusatz):                    # Selbsttest – kdf_s3 kommt aus dem Auftrags-Cache
        raise RuntimeError("S3: interner Selbsttest fehlgeschlagen.")
    return raw


def s3_open(raw: bytes, secret: bytes, *, max_salt_diff: Optional[int] = S3_SALT_DIFF_MAX) -> bytes:
    return s3_oeffnen(raw, secret, max_salt_diff=max_salt_diff)[0]


def s3_oeffnen(raw: bytes, secret: bytes, *, max_salt_diff: Optional[int] = S3_SALT_DIFF_MAX) -> Tuple[bytes, int]:
    """Nur Format 3. Rückgabe (innere Bytes, Zusatz-Schichten 0|1|2). Wirft DecodeError mit konkreter Ursache. Weichen die drei
       Salt-Kopien um mehr als max_salt_diff Bits ab, ist es kein S3-Text: Abbruch VOR Argon2id. None = keine Prüfung."""
    _need_x()
    if s3_format(len(raw)) != 3:
        raise DecodeError("S3: Die Länge passt zu keinem S3-Text (falsche Stufe gewählt oder Daten unvollständig).")
    salt, diff = s3_salt(raw)
    if max_salt_diff is not None and diff > max_salt_diff:
        raise DecodeError("S3: Salt-Kopien widersprechen sich (kein S3-Text oder stark beschädigt).")
    p = S3_SALT_LEN * S3_SALT_COPIES
    nonce, tag, c3 = raw[p:p + _NPUBBYTES], raw[p + _NPUBBYTES:_S3_HEAD], raw[_S3_HEAD:]
    k_aead, k_shake, k_aes, k_mac, k_zusatz = kdf_s3(secret, salt)
    satz = next((z for z in (0, 1, 2) if hmac.compare_digest(_tag(k_mac, z, salt, nonce, c3), tag)), None)
    if satz is None:
        raise DecodeError("S3: Prüfsumme (HMAC-SHA-512) passt nicht – Master S3 oder Zusatzschlüssel falsch, "
                          "oder der Text wurde verändert/beschädigt.")
    if satz: c3 = _zusatz(k_zusatz, nonce, c3, satz)
    try:
        c1 = _xdec(aes256_ctr(k_aes, nonce[:16], c3), S3_CONTEXT + salt, nonce, k_aead)
    except CryptoError:
        raise DecodeError("S3: HMAC stimmt, aber Poly1305 nicht – Daten gezielt manipuliert?") from None
    body = _xor(c1, _s3_stream(k_shake, nonce, len(c1)))
    n = int.from_bytes(body[2:6], "big")
    if body[:2] != b"T3" or 6 + n > len(body) or any(body[6 + n:]):
        raise DecodeError("S3: Innenformat ungültig.")
    return body[6:6 + n], satz
