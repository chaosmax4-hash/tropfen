"""Merkzeichen (3.9.7): Welcher meiner Schlüsselbunde gehört zu dieser Nachricht oder Datei? – sofort statt durch Probieren.

   Jeder Versuch mit einem falschen Schlüsselbund kostet die absichtlich langsame Ableitung (1 bis 2 s); bei 100 gespeicherten waren das Minuten. Darum
   bekommt jeder neue Schlüsselbund 16 Zufallsbytes dazu, den Merkschlüssel (Feld „merkzeichen“). Wer verschlüsselt, macht die letzten 4 Bytes der
   öffentlichen Zufalls-Nonce zu HMAC-SHA-512(Merkschlüssel, Art | Anfang der Nonce | Salt). Wer denselben Schlüsselbund hat, rechnet das für alle
   seine Schlüsselbunde nach (Mikrosekunden) und nimmt den passenden zuerst.

   Für alle anderen sind diese 4 Bytes Zufall wie der Rest: Man sieht nicht, ob ein Merkzeichen darin steckt, von wem es ist und ob zwei Nachrichten
   zusammengehören. Der Merkschlüssel ist gewürfelt und hat mit den Mastern nichts zu tun – beim Raten von Passwörtern hilft er niemandem.
   Er ist nur ein Hinweis: Passt keiner (Schlüsselbund auf beiden Seiten von Hand eingetippt, Störung beim Funken, Datei für mehrere Personen),
   probiert Tropfen wie immer alle der Reihe nach. Das Format ändert sich nicht. Gleich in discord/src/core.js; docs/SPEC.md 2.5."""
import contextlib, hashlib, hmac, os, re, secrets, threading

LAENGE, ZEICHEN = 16, 4
S2, S3, DATEI = b"S2", b"S3", b"Datei"
_JETZT, _LOCK, _BEKANNT, _ZUFALL = threading.local(), threading.Lock(), {}, os.urandom(32)


def neu() -> str: return secrets.token_hex(LAENGE)


def lesen(x) -> bytes:
    """Feld „merkzeichen“ → Merkschlüssel; b"" bei allem, was keiner ist (dann fehlt nur der Hinweis)"""
    return bytes.fromhex(x) if isinstance(x, str) and re.fullmatch(r"[0-9a-f]{%d}" % (2 * LAENGE), x) else b""


def _kennung(m1, m2, m3, extra) -> bytes:
    from tropfen.core.primitives import _lp, nfkc
    try: return hmac.new(_ZUFALL, _lp(nfkc(m1 or ""), nfkc(m2 or ""), nfkc(m3 or ""), extra or b""), hashlib.sha256).digest()
    except ValueError: return b""


def lernen(m1, m2, m3, extra, feld):
    """Zu diesen Mastern gehört dieser Merkschlüssel (nur im Arbeitsspeicher; data/bundle.py ruft das bei jedem gelesenen Schlüsselbund)"""
    k = lesen(feld)
    if k:
        with _LOCK: _BEKANNT[_kennung(m1, m2, m3, extra)] = k


def fuer(m1, m2, m3, extra) -> bytes:
    with _LOCK: return _BEKANNT.get(_kennung(m1, m2, m3, extra), b"")


def vergessen():
    with _LOCK: _BEKANNT.clear()


@contextlib.contextmanager
def benutzen(merk: bytes):
    """Nonces, die in diesem Thread hier drin entstehen, tragen das Merkzeichen"""
    vorher, _JETZT.merk = getattr(_JETZT, "merk", b""), merk
    try: yield
    finally: _JETZT.merk = vorher


def _zeichen(merk: bytes, art: bytes, vorn: bytes, salz: bytes) -> bytes:
    return hmac.new(merk, b"Tropfen/Merkzeichen|" + art + b"|" + vorn + salz, hashlib.sha512).digest()[:ZEICHEN]


def nonce(n: int, art: bytes, salz: bytes = b"") -> bytes:
    """n Bytes für eine Nonce: Zufall, am Ende das Merkzeichen des Schlüsselbunds, mit dem gerade verschlüsselt wird (sonst auch dort Zufall)"""
    merk, b = getattr(_JETZT, "merk", b""), secrets.token_bytes(n)
    return b[:-ZEICHEN] + _zeichen(merk, art, b[:-ZEICHEN], salz) if merk else b


def passt(merk: bytes, art: bytes, b: bytes, salz: bytes = b"") -> bool:
    return bool(merk) and hmac.compare_digest(b[-ZEICHEN:], _zeichen(merk, art, b[:-ZEICHEN], salz))


def treffer(bunde: list, art: bytes, b: bytes, salz: bytes = b""):
    """Der aus bunde [(Name, S1, S2, S3, Zusatz-Bytes), …], dessen Merkzeichen in dieser Nonce steht, oder None. Ein Treffer ist sicher (Zufall: 1 zu 4 Milliarden)"""
    return next((x for x in bunde if passt(fuer(*x[1:5]), art, b, salz)), None) if b else None
