"""Krypto-Schicht: Geheimnisse würfeln, Stärke schätzen, Zusatzschlüssel (Text/hex:/datei:), S3-Geheimnis."""
import hashlib, math, secrets, string, unicodedata
from typing import Optional, Tuple
from tropfen.core.primitives import _lp, nfkc


# =====================================================================================================
# Geheimnisse erzeugen / Stärke schätzen (keine Mindestlängen mehr – nur Hinweise)
# =====================================================================================================
GEN_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"   # 57 Zeichen, ohne I/O/l/0/1
GEN_SIZE = 5
GEN_GROUPS = {"S1": 6, "S2": 6, "S3": 9}        # ≈175 / 175 / 262 Bit


def generate_secret(groups: int) -> str:
    return "-".join("".join(secrets.choice(GEN_ALPHABET) for _ in range(GEN_SIZE)) for _ in range(groups))


def generated_bits(groups: int) -> float:
    return groups * GEN_SIZE * math.log2(len(GEN_ALPHABET))


def estimate_bits(pw: str, generated: bool = False) -> float:
    """generated=True NUR, wenn Tropfen den Wert selbst gewürfelt hat: dann exakt. Sonst grobe, eher optimistische
       Schätzung – sie kennt weder Wörterbücher noch Muster wie Geburtstage. Ein Text, der nur so AUSSIEHT wie ein
       erzeugtes Geheimnis (z. B. „AAAAA-AAAAA“), wird ganz normal geschätzt."""
    pw = unicodedata.normalize("NFKC", pw or "")
    if not pw: return 0.0
    parts = pw.split("-")
    if generated and len(parts) >= 1 and all(len(p) == GEN_SIZE and all(c in GEN_ALPHABET for c in p) for p in parts):
        return generated_bits(len(parts))
    pool = 0
    if any(c.islower() for c in pw): pool += 26
    if any(c.isupper() for c in pw): pool += 26
    if any(c.isdigit() for c in pw): pool += 10
    if any((not c.isalnum()) and ord(c) < 128 for c in pw): pool += 33
    if any(ord(c) >= 128 for c in pw): pool += 30          # Umlaute/Akzente: kleine Zusatzmenge, nicht „200 Zeichen“
    eff = len(set(pw)) + 0.5 * (len(pw) - len(set(pw)))
    eff -= 0.5 * sum(1 for a, b in zip(pw, pw[1:]) if abs(ord(a) - ord(b)) <= 1)   # „abcd“, „1111“ zählen wenig
    return max(0.0, eff) * math.log2(max(pool, 2))


def strength_text(b: float) -> Tuple[str, str]:
    """(Text, Stufe 'ok'|'warn'|'err') für die Stärkeanzeige; b = geschätzte Bit."""
    if b < 40: return f"≈{b:.0f} Bit – sehr schwach (erlaubt, aber leicht zu erraten)", "err"
    if b < 80: return f"≈{b:.0f} Bit – schwach (erlaubt)", "warn"
    if b < 128: return f"≈{b:.0f} Bit – mittel", "ok"
    if b < 256: return f"≈{b:.0f} Bit – stark", "ok"
    return f"≈{b:.0f} Bit – sehr stark (auch nach Grover noch ≥128 Bit)", "ok"


def keyfile_digest(path: str) -> bytes:
    """Zusatzschlüssel aus einer beliebigen Datei (kompatibel zur 2.x-Schlüsseldatei)."""
    h = hashlib.sha512(); h.update(b"Tropfen2.0/S6/keyfile/v1"); size = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            size += len(chunk); h.update(chunk)
    if size == 0:
        raise ValueError("Die gewählte Datei ist leer – als Zusatzschlüssel ungeeignet.")
    return h.digest()


EXTRA_PREFIX_HEX = "hex:"         # genau diese 64 Byte (zufällig erzeugt oder aus einem 3.0-Schlüsselbund)
EXTRA_PREFIX_FILE = "datei:"      # SHA-512-Wert einer Datei (kompatibel zur Schlüsseldatei aus Tropfen 2.x)


def parse_extra(text: str) -> Optional[bytes]:
    """Zusatzschlüssel-Feld -> 64 Byte, oder None wenn leer.
       „hex:…“ / „datei:…“ mit 128 Hex-Zeichen = genau diese Bytes; jeder andere Text = SHA-512(Domain | NFKC(Text))."""
    if not text: return None
    t = text.strip()
    for pre in (EXTRA_PREFIX_HEX, EXTRA_PREFIX_FILE):
        if t.lower().startswith(pre):
            body = "".join(t[len(pre):].split())
            if any(c not in string.hexdigits for c in body):
                raise ValueError(f"Zusatzschlüssel: nach „{pre}“ dürfen nur Hex-Zeichen (0–9, a–f) folgen.")
            if len(body) != 128:
                raise ValueError(f"Zusatzschlüssel: nach „{pre}“ müssen genau 128 Hex-Zeichen (64 Byte) folgen, "
                                 f"gefunden: {len(body)}.")
            return bytes.fromhex(body)
    return hashlib.sha512(b"Tropfen3/S3/zusatz|" + nfkc(text)).digest()


def extra_bits(text: str, generated: bool = False) -> Optional[float]:
    """Geschätzte Stärke des Zusatzschlüssels; None = nicht schätzbar. Ein datei:-Wert ist nur so geheim wie die
       Datei (der Hash eines öffentlichen Dokuments ist öffentlich), ein hex:-Wert nur so zufällig wie seine Quelle."""
    if not text: return 0.0
    if text.strip().lower().startswith((EXTRA_PREFIX_HEX, EXTRA_PREFIX_FILE)): return None
    return estimate_bits(text, generated)


def s3_bits(master3: str, extra_text: str, gen_master: bool = False, gen_extra: bool = False) -> Tuple[float, bool]:
    """(geschätzte Bit für Master S3 + Zusatzschlüssel, Zusatzschlüssel schätzbar?). Gleiche oder ineinander
       enthaltene Texte zählen nur einmal – sonst würde „Hund“ + „Hund“ doppelt gezählt."""
    bm = estimate_bits(master3, gen_master)
    be = extra_bits(extra_text, gen_extra)
    if be is None: return bm, False
    a, b = (unicodedata.normalize("NFKC", x or "").casefold() for x in (master3, extra_text))
    if a and b and (a in b or b in a): return max(bm, be), True
    return bm + be, True


def s3_secret(master3: str, extra: Optional[bytes]) -> bytes:
    """S3-Geheimnis = SHA-512 über (Domain | Master S3 NFKC | Zusatzschlüssel-Bytes?) – längenpräfigiert.
       (Identisch zu 3.0, wo Master S3 noch „Passphrase“ hieß – 3.0-Nachrichten bleiben lesbar.)"""
    return hashlib.sha512(b"Tropfen3/S3/secret|" + _lp(nfkc(master3), b"\x01" + extra if extra else b"\x00")).digest()
