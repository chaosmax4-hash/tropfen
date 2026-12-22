"""Krypto-Schicht: Schlüssel der Direktverbindung (Tropfen 3.6).

   Zwei Wege zu einer gemeinsamen, geheimen Sitzung:
     • GLEICHER SCHLÜSSELBUND („psk“): Wurzel = HKDF( Wurzel_S1 | Wurzel_S2 | S3-Geheimnis ) (Argon2id + scrypt wie bei
       S1/S2). (3.9.7, Prüfung E2) Erkannt wird der gemeinsame Schlüsselbund mit CPace (IETF draft-irtf-cfrg-cpace,
       X25519 + Elligator 2): beide rechnen aus der Wurzel einen geheimen Kurvenpunkt G und tauschen nur y·G mit
       frischen Zufallszahlen y. Nur wer dieselbe Wurzel hat, kommt auf dasselbe K = ya·yb·G. Über die Luft geht
       NICHTS, womit ein Mithörer Passwörter offline durchprobieren könnte – keine Kennung, kein Prüfwert aus dem
       Schlüsselbund (bis 3.9.6 gingen Kennung + statischer HMAC mit: ein Mitschnitt reichte zum Raten). Wer aktiv
       ruft, kann pro Ruf genau EIN Passwort testen (Eigenschaft eines PAKE).
     • SCHLÜSSELTAUSCH („kex“, ohne gemeinsamen Schlüsselbund): X25519 + ML-KEM-768 (hybrid wie TLS X25519MLKEM768;
       ohne ML-KEM nur X25519). Gegen einen Angreifer in der Mitte vergleichen beide Seiten einen 6-stelligen Code
       (Verfahren wie Bluetooth „Numeric Comparison“: die annehmende Seite legt sich mit einem Hash auf ihre Zufallszahl
       fest, BEVOR sie die der rufenden Seite kennt – so kann niemand den Code passend „würfeln“). Aus dem Tausch entsteht
       ein neuer gemeinsamer Schlüsselbund (Master S1/S2/S3 + Zusatzschlüssel), den beide nach „Code stimmt“ merken.
   In BEIDEN Fällen hängt die Sitzung an frischen X25519-Zufallszahlen (CPace bzw. Tausch): ein später gestohlener
   Schlüsselbund entschlüsselt aufgezeichnete Verbindungen nicht (Vorwärts-Sicherheit).

   Sitzung = HKDF-SHA-512(…, Salt = Hash des Verbindungsaufbaus) -> je Richtung ein HMAC-Schlüssel (jeder Funkrahmen)
   und die Schlüssel für die Inhalte (in Blöcken; Nonce aus Übertragung und Blocknummer). Eigene Richtung und
   Gegenrichtung haben verschiedene Schlüssel: zurückgespielte (eigene) Rahmen werden nie angenommen.

   Inhalte (3.9.7) – wie überall in Tropfen IMMER zuerst S1 und S2, dann S3, jede Schicht mit eigenem Schlüssel aus
   der Sitzung (die von allen drei Mastern und dem frischen X25519-/ML-KEM-Tausch abhängt):
       S1:  b = S1-Daten(k1)(Klartext, Abschnitt = Nonce) – das echte S1 mit 1a–1d und Tropfens Alphabet
            (core/s1daten.py; bis 22.12. war es nur ein Schlüsselstrom)
       S2:  c = XChaCha20-Poly1305(k2, Nonce, AAD)(b)
       S3:  d = AES-256-CTR(k3, SHA-256(„…/S3|“ | Nonce)[0:16])(c)
   Drei verschiedene Verfahren (S1: Ersetzen/Vertauschen mit Tropfens Alphabet, S2: ChaCha, S3: AES): eine Schwäche in
   einem allein hilft niemandem."""
import functools, hashlib, hmac, os

from tropfen.core.backends import _AES_BACKEND, _need_x, _xdec, _xenc, aes256_ctr
from tropfen.core.kdf import kdf_root, kdf_root2
from tropfen.core.keys import GEN_ALPHABET, GEN_GROUPS, GEN_SIZE, s3_secret
from tropfen.core.s1daten import S1Daten
from tropfen.core.primitives import hkdf_sha512

LINK_CTX = b"Tropfen3.5/Direktverbindung"        # Wurzel, Kennung (unverändert seit 3.5)
LINK_CTX2 = b"Tropfen3.6/Direktverbindung"       # Sitzungen, Vergleichscode, getauschter Schlüsselbund
LINK_CTX3 = b"Tropfen3.9.7/Direktverbindung"     # Schichten S1 → S2 → S3 für Inhalte
SCHICHTEN = 2                                    # 2 = echtes S1 (1a–1d) → S2 → S3; andere Zahl: Gegenstelle zu alt
PAKE = 1                                         # (3.9.7, E2) gleicher Schlüsselbund per CPace; ohne: Gegenstelle zu alt
CPACE_DSI = b"CPace255"                          # CPace-Gruppe X25519 mit SHA-512 (draft-irtf-cfrg-cpace, Anhang B.1)
CPACE_CI = LINK_CTX3 + b"/CPace"                 # Kanal-Kennzeichen (CI); sid = Verbindungsnummer | Zufall des Rufs
TAG_LEN = 16
X25519_LEN = 32
COMMIT_LEN = 32

try:                                              # X25519: „cryptography“, sonst libsodium (PyNaCl)
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey as _XPriv, X25519PublicKey as _XPub
    from cryptography.hazmat.primitives import serialization as _ser
    _X_BACKEND = "cryptography"
except ImportError:
    try:
        from nacl.bindings import crypto_scalarmult as _nacl_mult, crypto_scalarmult_base as _nacl_base
        _X_BACKEND = "libsodium"
    except ImportError:
        _X_BACKEND = None
try:                                              # ML-KEM-768 (Post-Quanten): cryptography ≥ 46 mit OpenSSL 3.5
    from cryptography.hazmat.primitives.asymmetric import mlkem as _mlkem
    _mlkem.MLKEM768PrivateKey.generate()
    KEM_BACKEND = "cryptography"
except Exception:                                 # ältere Bibliotheken (z. B. Android): ML-KEM in reinem Python
    from tropfen.core import mlkem_py as _mlkem   # (FIPS 203, gegen cryptography kreuzgeprüft)
    KEM_BACKEND = "Python"
HAS_KEM = True
HAS_X25519 = _X_BACKEND is not None
KEM_EK_LEN, KEM_CT_LEN = 1184, 1088
KEM1024_EK_LEN, KEM1024_CT_LEN = 1568, 1568                  # (3.9.2) ML-KEM-1024
KEX_HINT = ("Schlüsseltausch braucht X25519: pip install cryptography" if not HAS_X25519 else
            "" if HAS_KEM else "ohne Post-Quanten-Schutz (ML-KEM fehlt – pip install -U cryptography)")


def _tag(key: bytes, data: bytes) -> bytes:
    return hmac.new(key, data, hashlib.sha256).digest()[:TAG_LEN]


def fingerprint_text(fp8: bytes) -> str:
    h = fp8.hex().upper()
    return "-".join(h[i:i + 4] for i in range(0, len(h), 4))


def link_root(master1: str, master2: str, master3: str, extra, use_cache: bool = True) -> bytes:
    """Wurzel aus dem ganzen Schlüsselbund: HKDF( Wurzel_S1 | Wurzel_S2 | S3-Geheimnis ) – Argon2id + scrypt, ≈ 0,5–2 s.
       use_cache=False: rechnet an den Zwischenspeichern der Aufträge vorbei (Fingerabdruck im Hintergrund – ein
       laufender Auftrag behält so seine eigenen)."""
    k1, k2 = (kdf_root, kdf_root2) if use_cache else (kdf_root.__wrapped__, kdf_root2.__wrapped__)
    ikm = k1("S1", master1) + k2(master2, master1) + s3_secret(master3, extra)
    return hkdf_sha512(ikm, LINK_CTX, LINK_CTX + b"|root", 64)


def root_fingerprint(root: bytes) -> bytes:
    """8 Byte aus der langsam abgeleiteten Wurzel: der Fingerabdruck (3.9.7, E4) – früher „Kennung“ der Direktverbindung."""
    return hkdf_sha512(root, b"", LINK_CTX + b"|kennung", 8)


class LinkKeys:
    """Statische Schlüssel aus dem Schlüsselbund (die Ableitung dauert ≈ 1,5 s: zweimal Argon2id + scrypt).
       public=True: der Schlüsselbund ist öffentlich bekannt (Standardwerte) – dann wird, wenn beide Seiten es
       erlauben, trotzdem ein Schlüsseltausch gemacht. pruefwert: schneller Prüfwert des Schlüsselbunds (nur intern:
       erkennt, ob sich der Schlüsselbund geändert hat – wird nie angezeigt oder gesendet)."""

    def __init__(self, master1: str, master2: str, master3: str, extra, pruefwert: str = "", public: bool = False):
        _need_x()
        if not _AES_BACKEND: raise RuntimeError(LINK_HINT)    # S3-Schicht: lieber gleich sagen als mitten im Senden
        self.root = link_root(master1, master2, master3, extra)
        self.prs = hkdf_sha512(self.root, b"", LINK_CTX3 + b"|cpace-prs", 32)   # CPace-Passwort (geht nie über die Luft)
        self.pruefwert = pruefwert
        self.fp = root_fingerprint(self.root)             # nur zur Anzeige (wird nie gesendet)
        self.kennung = self.fingerprint = fingerprint_text(self.fp)    # (E4) Fingerabdruck = langsame Ableitung
        self.public = bool(public)

    def cpace_generator(self, sid: bytes) -> bytes:
        return cpace_generator(self.prs, CPACE_CI, sid)


# ---------- CPace (draft-irtf-cfrg-cpace, Gruppe X25519, Hash SHA-512) ----------
# Geprüft gegen den offiziellen Testvektor (Anhang B.1: Generator, ya·G, yb·G, K) und Elligator 2 gegen libsodium
# (tests/test_cpace397.py, discord/test/lk_compat.mjs). Nur der Generator ist neu – die Multiplikation y·G ist dieselbe
# X25519-Funktion wie beim Schlüsseltausch (sie rechnet mit jedem Punkt, nicht nur mit dem Basispunkt 9).
_P25519 = 2 ** 255 - 19
_A25519 = 486662


def _leb128(n: int) -> bytes:
    out = bytearray()
    while True:
        b, n = n & 0x7F, n >> 7
        out.append(b | 0x80 if n else b)
        if not n: return bytes(out)


def cpace_lv_cat(*parts: bytes) -> bytes:
    """lv_cat aus dem Entwurf: jedes Teil mit vorangestellter Länge (LEB128)."""
    return b"".join(_leb128(len(p)) + p for p in parts)


def cpace_generator_string(prs: bytes, ci: bytes, sid: bytes) -> bytes:
    len_zpad = max(0, 128 - len(_leb128(len(prs))) - len(prs) - len(_leb128(len(CPACE_DSI))) - len(CPACE_DSI) - 1)
    return cpace_lv_cat(CPACE_DSI, prs, bytes(len_zpad), ci, sid)


def elligator2_curve25519(u: int) -> int:
    """map_to_curve_elligator2 (RFC 9380, 6.7.1; Z = 2) – nur die Montgomery-u-Koordinate (mehr braucht X25519)."""
    p, a = _P25519, _A25519
    u %= p
    tv1 = 2 * u * u % p
    if tv1 == p - 1: tv1 = 0                              # Ausnahmefall 1 + 2u² = 0 wie im RFC
    x1 = (-a) * pow(tv1 + 1, p - 2, p) % p                 # x1 = -A / (1 + 2u²)
    gx1 = (x1 * x1 % p * x1 + a * x1 % p * x1 + x1) % p    # x1³ + A·x1² + x1
    if gx1 == 0 or pow(gx1, (p - 1) // 2, p) == 1:         # Quadrat: Punkt liegt auf der Kurve
        return x1
    return (-x1 - a) % p                                   # sonst der andere Punkt (Faktor 2u², ebenfalls auf der Kurve)


def cpace_generator(prs: bytes, ci: bytes, sid: bytes) -> bytes:
    """calculate_generator(SHA-512, PRS, CI, sid) -> 32 Byte (u-Koordinate, little-endian)."""
    h = bytearray(hashlib.sha512(cpace_generator_string(prs, ci, sid)).digest()[:32])
    h[31] &= 0x7F                                          # decodeUCoordinate (RFC 7748) für 255 Bit
    return elligator2_curve25519(int.from_bytes(bytes(h), "little")).to_bytes(32, "little")


def cpace_new(generator: bytes):
    """(privat, y·G). ValueError, falls y·G der neutrale Punkt wäre (praktisch unmöglich; dann abbrechen)."""
    priv, _pub = x25519_new()
    return priv, x25519_shared(priv, generator)


# ---------- Sitzung ----------
def session_okm(ikm: bytes, transcript: bytes) -> bytes:
    """192 Byte: Wurzel 64 | HMAC A→B | HMAC B→A | XChaCha A→B | XChaCha B→A (je 32)."""
    return hkdf_sha512(ikm, transcript, LINK_CTX2 + b"|session", 192)


class LinkSession:
    """Schlüssel einer Verbindung, aus Sicht einer Seite (initiator=True: die rufende Seite A)."""

    def __init__(self, okm: bytes, initiator: bool):
        if len(okm) != 192: raise ValueError("Sitzungsschlüssel: falsche Länge")
        self.root = okm[:64]
        mac_a, mac_b, enc_a, enc_b = okm[64:96], okm[96:128], okm[128:160], okm[160:192]
        self.initiator = bool(initiator)
        self.mac_tx, self.mac_rx = (mac_a, mac_b) if initiator else (mac_b, mac_a)
        self.enc_tx, self.enc_rx = (enc_a, enc_b) if initiator else (enc_b, enc_a)            # S2
        lk = hkdf_sha512(self.root, b"", LINK_CTX3 + b"|schichten", 128)
        s1_a, s1_b, s3_a, s3_b = lk[:32], lk[32:64], lk[64:96], lk[96:]
        self.s1_tx, self.s1_rx = (s1_a, s1_b) if initiator else (s1_b, s1_a)
        self.s1d_tx = S1Daten(self.s1_tx, LINK_CTX3 + b"/S1-Daten")      # Tabellen je Richtung, einmal je Sitzung
        self.s1d_rx = S1Daten(self.s1_rx, LINK_CTX3 + b"/S1-Daten")
        self.s3_tx, self.s3_rx = (s3_a, s3_b) if initiator else (s3_b, s3_a)

    def tag(self, data: bytes) -> bytes:
        """Prüfsumme für einen EIGENEN Rahmen."""
        return _tag(self.mac_tx, data)

    def check(self, data: bytes, tag: bytes) -> bool:
        """Prüfsumme eines Rahmens der GEGENSTELLE."""
        return hmac.compare_digest(_tag(self.mac_rx, data), tag)

    def seal(self, plain: bytes, aad: bytes, nonce: bytes) -> bytes:
        """Inhalt verschlüsseln: S1 → S2 → S3."""
        c = _xenc(self.s1d_tx.verschluesseln(plain, nonce), aad, nonce, self.enc_tx)
        return aes256_ctr(self.s3_tx, _s3_iv(nonce), c)

    def open(self, ct: bytes, aad: bytes, nonce: bytes) -> bytes:
        """Inhalt entschlüsseln: S3 → S2 → S1. CryptoError bei Manipulation oder falschem Schlüssel."""
        return self.s1d_rx.entschluesseln(_xdec(aes256_ctr(self.s3_rx, _s3_iv(nonce), ct), aad, nonce, self.enc_rx), nonce)


def _s3_iv(nonce: bytes) -> bytes:
    return hashlib.sha256(LINK_CTX3 + b"/S3|" + nonce).digest()[:16]


LINK_HINT = "" if _AES_BACKEND else "Direktverbindung braucht AES-256 (S3): pip install cryptography"


def transcript(*parts: bytes) -> bytes:
    h = hashlib.sha256(LINK_CTX2 + b"|transkript")
    for p in parts:
        h.update(len(p).to_bytes(4, "big")); h.update(p)
    return h.digest()


# ---------- Schlüsseltausch ----------
def x25519_new():
    """(privat, öffentlich 32 Byte)."""
    if _X_BACKEND == "cryptography":
        k = _XPriv.generate()
        return k, k.public_key().public_bytes(_ser.Encoding.Raw, _ser.PublicFormat.Raw)
    if _X_BACKEND == "libsodium":
        sk = os.urandom(32)
        return sk, _nacl_base(sk)
    raise RuntimeError(KEX_HINT)


def x25519_shared(priv, peer_pub: bytes) -> bytes:
    """Gemeinsames Geheimnis; ValueError bei ungültigem Punkt (Ergebnis 0 – Angriff oder Unsinn)."""
    if len(peer_pub) != X25519_LEN: raise ValueError("X25519: falsche Länge")
    try:
        if _X_BACKEND == "cryptography":
            s = priv.exchange(_XPub.from_public_bytes(peer_pub))
        else:
            s = _nacl_mult(priv, peer_pub)
    except Exception:
        raise ValueError("X25519: ungültiger öffentlicher Schlüssel") from None
    if not any(s): raise ValueError("X25519: ungültiger öffentlicher Schlüssel")
    return s


@functools.lru_cache(maxsize=4)
def _kem_classes(level: int):
    """(Privat, Öffentlich) für ML-KEM-768 bzw. -1024 – „cryptography“, sonst der Python-Ersatz. (3.9.7, Grok C-27)
       Einmal je Programmlauf geprüft, nicht bei jedem Schlüsseltausch."""
    from tropfen.core import mlkem_py
    for mod in (_mlkem, mlkem_py):
        try:
            priv, pub = getattr(mod, f"MLKEM{level}PrivateKey"), getattr(mod, f"MLKEM{level}PublicKey")
            if mod is not mlkem_py: priv.generate()
            return priv, pub
        except Exception:
            continue
    raise ValueError(f"ML-KEM-{level} nicht verfügbar")


def kem_level(n: int):
    """Stufe aus der Länge eines Kapselschlüssels (1184 -> 768, 1568 -> 1024) oder einer Kapsel."""
    return {KEM_EK_LEN: 768, KEM1024_EK_LEN: 1024}.get(n)


def kem_new(level: int = 768):
    """(privat, Kapselschlüssel 1184 bzw. 1568 Byte) – nur mit HAS_KEM. (3.9.2) level 1024 = ML-KEM-1024
       (NIST-Stufe 5, wie CNSA 2.0), wenn beide Seiten es können."""
    priv, _pub = _kem_classes(level)
    sk = priv.generate()
    return sk, sk.public_key().public_bytes_raw()


def kem_encaps(ek: bytes):
    """(Geheimnis 32 Byte, Kapsel 1088 bzw. 1568 Byte) – Stufe aus der Schlüssellänge; ValueError bei ungültigem
       Schlüssel."""
    level = kem_level(len(ek))
    if level is None: raise ValueError("ML-KEM: falsche Schlüssellänge")
    try:
        return _kem_classes(level)[1].from_public_bytes(ek).encapsulate()
    except Exception:
        raise ValueError("ML-KEM: ungültiger Schlüssel") from None


def kem_decaps(sk, ct: bytes, level: int = 768) -> bytes:
    if len(ct) != (KEM_CT_LEN if level == 768 else KEM1024_CT_LEN): raise ValueError("ML-KEM: falsche Kapsellänge")
    try:
        return sk.decapsulate(ct)
    except Exception:
        raise ValueError("ML-KEM: ungültige Kapsel") from None


def commit_hash(nb: bytes, xpub_b: bytes, ek_b: bytes) -> bytes:
    """Festlegung der annehmenden Seite auf ihre Zufallszahl (wird erst nach der Zahl der Gegenseite aufgedeckt)."""
    return hashlib.sha256(LINK_CTX2 + b"|festlegung" + nb + xpub_b + ek_b).digest()


def sas_code(root: bytes, na: bytes, nb: bytes) -> str:
    """6-stelliger Vergleichscode, z. B. „482 913“ (beide Seiten müssen denselben sehen)."""
    v = int.from_bytes(hkdf_sha512(root, na + nb, LINK_CTX2 + b"|vergleichscode", 8), "big") % 1_000_000
    s = f"{v:06d}"
    return s[:3] + " " + s[3:]


def _secret_text(seed: bytes, groups: int) -> str:
    """Geheimnis im Format der Würfel-Funktion (Gruppen à 5 Zeichen aus GEN_ALPHABET) aus 64 Zufallsbytes."""
    v = int.from_bytes(seed, "big"); n = len(GEN_ALPHABET); out = []
    for _ in range(groups * GEN_SIZE):
        v, r = divmod(v, n); out.append(GEN_ALPHABET[r])
    return "-".join("".join(out[i:i + GEN_SIZE]) for i in range(0, len(out), GEN_SIZE))


def exchanged_bundle(root: bytes, na: bytes, nb: bytes):
    """Der beim Schlüsseltausch vereinbarte Schlüsselbund: (Master S1, Master S2, Master S3, Zusatzschlüssel) – auf
       beiden Seiten identisch (S1/S2 ≈ 175 Bit, S3 und Zusatzschlüssel ≈ 262 Bit wie beim Würfeln)."""
    okm = hkdf_sha512(root, na + nb, LINK_CTX2 + b"|schluesselbund", 256)
    return tuple(_secret_text(okm[i * 64:(i + 1) * 64], GEN_GROUPS[g]) for i, g in enumerate(("S1", "S2", "S3", "S3")))
