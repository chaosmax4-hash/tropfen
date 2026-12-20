"""Tropfen-Laufwerk: Aufbau auf dem Träger, Kopf (Header) mit Schlüsselplätzen, Wiederherstellungsschlüssel, GPT.

Aufbau eines Trägers (Partition, ganzer Datenträger oder Container-Datei), S Byte groß:

    [ Datenbereich D ........................................ ][ Verwaltung, 32 MiB ]
      verschlüsselt mit XTS-AES-256 (Tweak = Sektornummer)       Kopf A · GPT-Anfang · GPT-Ende ·
                                                                  Journal · … · Kopf B (ganz am Ende)

Der Datenbereich beginnt bei Sektor 0 – so kann ein vorhandenes NTFS ohne Datenverlust umgewandelt werden
(wie BitLocker): Windows verkleinert das Dateisystem um 32 MiB, dort liegt dann die Verwaltung.
Windows sieht später eine virtuelle Platte:  [GPT-Anfang 1 MiB][Datenbereich][GPT-Ende 1 MiB]
mit EINER normalen Partition genau über dem Datenbereich.

Der Kopf (zwei Kopien, je 64 KiB) ist JSON. Der Hauptschlüssel (64 Byte) liegt darin nur verpackt
(AES-256-GCM) in Schlüsselplätzen: Passwort (Argon2id + scrypt wie Tropfen S1/S2), Wiederherstellungs-
schlüssel (48 Ziffern wie bei BitLocker) oder „auto“ (Geheimnis vom PC, Windows DPAPI). Nach dem Entsperren
wird der ganze Kopf mit HMAC-SHA-256 geprüft."""
import base64, binascii, datetime, hashlib, hmac, json, os, struct, unicodedata, uuid as _uuid

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MiB = 1 << 20
MAGIC = b"TROPFEN-LAUFWERK"                 # 16 Byte
JMAGIC = b"TROPFEN-JOURNAL\x00"            # 16 Byte
FORMAT = 1
META = 32 * MiB                             # Verwaltungsbereich am Ende des Trägers
HDR = 64 << 10                              # eine Kopf-Kopie
OFF_HEAD = 1 * MiB                          # virtueller GPT-Anfang (1 MiB, verschlüsselt)
OFF_TAIL = 2 * MiB                          # virtuelles GPT-Ende (1 MiB, verschlüsselt)
OFF_JHDR = 3 * MiB                          # Journal-Kopf: 2 Plätze × 4 KiB
JSLOT = 4096
OFF_JDATA = 4 * MiB                         # Journal-Daten (ein Umwandlungsschritt)
CHUNK = 16 * MiB                            # so viel wird pro Schritt umgewandelt
VIRT_PAD = 1 * MiB                          # GPT-Anfang und -Ende der virtuellen Platte
MIN_DATA = 16 * MiB
CIPHER = "aes-256-xts"

# Partitionstyp „Tropfen-Laufwerk“: Windows bindet ihn nicht ein (kein „Datenträger formatieren?“).
GPT_TROPFEN = "045826eb-5fc4-44b8-b2ca-223fc7fb4a7b"
GPT_BASIC = "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7"
MBR_TROPFEN = 0x7F                          # „für eigene/experimentelle Nutzung reserviert“
MBR_NTFS = 0x07

ZUSTAENDE = ("fertig", "verschluesseln", "entschluesseln", "klar")

# Schlüsselableitung für Passwörter (wie Tropfen S1/S2: Argon2id 125 MiB, dann scrypt 128 MiB)
KDF_A2 = (2, 128000, 4)
KDF_SC = (1 << 17, 8, 1)


class KopfFehler(Exception):
    pass


def b64(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")


def unb64(s: str) -> bytes:
    return base64.b64decode(s.encode("ascii"), validate=True)


def jetzt() -> str:
    return datetime.datetime.now().replace(microsecond=0).isoformat()


def hkdf(ikm: bytes, salt: bytes, info: bytes, n: int = 32) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=n, salt=salt, info=info).derive(ikm)


def canon(d: dict) -> bytes:
    return json.dumps(d, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


# ======================================================================================================
# Wiederherstellungsschlüssel: 48 Ziffern in 8 Blöcken, jeder Block durch 11 teilbar (wie BitLocker).
# 8 × 16 Bit = 128 Bit Zufall. Tippfehler fallen fast immer auf (Block nicht durch 11 teilbar).
# ======================================================================================================
def wh_neu() -> tuple:
    raw = os.urandom(16)
    blocks = [struct.unpack_from("<H", raw, 2 * i)[0] * 11 for i in range(8)]
    return raw, "-".join(f"{b:06d}" for b in blocks)


def wh_lesen(text: str):
    """Text → 16 Byte oder None (falsch eingegeben). Leerzeichen, Bindestriche usw. sind egal."""
    digits = "".join(ch for ch in str(text) if ch.isdigit())
    if len(digits) != 48:
        return None
    out = b""
    for i in range(8):
        v = int(digits[6 * i:6 * i + 6])
        if v % 11 or v // 11 > 0xFFFF:
            return None
        out += struct.pack("<H", v // 11)
    return out


def wh_aussehen(text: str) -> bool:
    """Sieht die Eingabe nach einem Wiederherstellungsschlüssel aus (48 Ziffern)?"""
    s = str(text).strip()
    return sum(ch.isdigit() for ch in s) == 48 and all(ch.isdigit() or ch in "- " for ch in s)


# ======================================================================================================
# Schlüsselplätze
# ======================================================================================================
def _aad(vid: bytes, sid: str, art: str) -> bytes:
    return b"Tropfen-LW|" + vid + b"|" + sid.encode() + b"|" + art.encode()


def _kek(art: str, secret, salt: bytes, kdf: dict) -> bytes:
    if art == "passwort":
        from tropfen.core.kdf import _kdf_chain
        pw = unicodedata.normalize("NFKC", str(secret)).encode("utf-8")
        if not pw:
            raise KopfFehler("Leeres Passwort")
        return _kdf_chain(pw, salt, b"Tropfen-LW/passwort", tuple(kdf["a2"]), tuple(kdf["sc"]))[:32]
    if art == "wiederherstellung":
        raw = secret if isinstance(secret, (bytes, bytearray)) else wh_lesen(secret)
        if not raw or len(raw) != 16:
            raise KopfFehler("Wiederherstellungsschlüssel falsch eingegeben")
        return hkdf(bytes(raw), salt, b"Tropfen-LW/wiederherstellung")
    if art in ("auto", "datei"):
        if not isinstance(secret, (bytes, bytearray)) or len(secret) < 16:
            raise KopfFehler("Schlüssel ungültig")
        return hkdf(bytes(secret), salt, b"Tropfen-LW/" + art.encode())
    raise KopfFehler(f"Unbekannte Schlüsselart: {art}")


def slot_neu(vid: bytes, master: bytes, art: str, secret, name: str = "", kdf: dict = None) -> dict:
    sid = os.urandom(4).hex()
    salt = os.urandom(32)
    kdf = dict(kdf or {"a2": list(KDF_A2), "sc": list(KDF_SC)}) if art == "passwort" else {}
    kek = _kek(art, secret, salt, kdf)
    nonce = os.urandom(12)
    ct = AESGCM(kek).encrypt(nonce, master, _aad(vid, sid, art))
    s = {"id": sid, "art": art, "name": str(name)[:60], "zeit": jetzt(), "salz": b64(salt),
         "nonce": b64(nonce), "ct": b64(ct)}
    if kdf:
        s["kdf"] = kdf
    return s


def slot_oeffnen(vid: bytes, slot: dict, secret):
    """Hauptschlüssel oder None (falsches Geheimnis). Wirft nur bei kaputtem Platz."""
    try:
        kek = _kek(slot["art"], secret, unb64(slot["salz"]), slot.get("kdf") or {})
    except KopfFehler:
        return None
    try:
        m = AESGCM(kek).decrypt(unb64(slot["nonce"]), unb64(slot["ct"]), _aad(vid, slot["id"], slot["art"]))
    except Exception:
        return None
    return m if len(m) == 64 else None


# ======================================================================================================
# Kopf lesen/schreiben (je Kopie 64 KiB: MAGIC | Format | Länge | SHA-256 | JSON)
# ======================================================================================================
def mac_key(master: bytes) -> bytes:
    return hkdf(master, b"", b"Tropfen-LW/kopf-mac")


def kopf_bytes(body: dict, master: bytes) -> bytes:
    b = dict(body)
    b.pop("mac", None)
    b["mac"] = hmac.new(mac_key(master), canon(b), hashlib.sha256).hexdigest()
    raw = canon(b)
    if len(raw) > HDR - 64:
        raise KopfFehler("Kopf zu groß (zu viele Schlüsselplätze)")
    head = MAGIC + struct.pack("<HHI", FORMAT, 0, len(raw)) + hashlib.sha256(raw).digest()
    return (head + b"\x00" * (64 - len(head)) + raw).ljust(HDR, b"\x00")


def kopf_parsen(blob: bytes):
    """64-KiB-Block → dict oder None (kein/kaputter Kopf). Prüft nur die Prüfsumme (Echtheit erst mit HMAC)."""
    if len(blob) < 64 or blob[:16] != MAGIC:
        return None
    fmt, _flags, n = struct.unpack_from("<HHI", blob, 16)
    if fmt != FORMAT or n > HDR - 64 or 64 + n > len(blob):
        return None
    raw = blob[64:64 + n]
    if hashlib.sha256(raw).digest() != blob[24:56]:
        return None
    try:
        d = json.loads(raw.decode("utf-8"))
    except Exception:
        return None
    return d if isinstance(d, dict) and d.get("v") == FORMAT else None


def kopf_echt(body: dict, master: bytes) -> bool:
    b = dict(body)
    mac = b.pop("mac", "")
    want = hmac.new(mac_key(master), canon(b), hashlib.sha256).hexdigest()
    return hmac.compare_digest(str(mac), want)


# ---- Journal-Kopf (2 Plätze × 4 KiB, abwechselnd beschrieben, mit HMAC) ----
def journal_bytes(body: dict, master: bytes) -> bytes:
    raw = canon(body)
    tag = hmac.new(mac_key(master), b"journal|" + raw, hashlib.sha256).digest()
    blob = JMAGIC + struct.pack("<I", len(raw)) + tag + raw
    if len(blob) > JSLOT:
        raise KopfFehler("Journal-Eintrag zu groß")
    return blob.ljust(JSLOT, b"\x00")


def journal_parsen(blob: bytes, master: bytes):
    if blob[:16] != JMAGIC:
        return None
    n = struct.unpack_from("<I", blob, 16)[0]
    if n > JSLOT - 52:
        return None
    raw, tag = blob[52:52 + n], blob[20:52]
    if not hmac.compare_digest(tag, hmac.new(mac_key(master), b"journal|" + raw, hashlib.sha256).digest()):
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return None


def daten_mac(master: bytes, data: bytes) -> str:
    return hmac.new(mac_key(master), b"daten|" + hashlib.sha256(data).digest(), hashlib.sha256).hexdigest()


# ======================================================================================================
# Virtuelle GPT-Platte: Schutz-MBR + GPT mit EINER Partition (Basisdaten) genau über dem Datenbereich
# ======================================================================================================
def dateisystem(anfang: bytes) -> str:
    """Welches Dateisystem steht im Klartext am Anfang (mindestens 4 KiB übergeben)? "" = keins erkannt
       (z. B. Geheimtext oder leer). Zufälliger Geheimtext trifft diese Muster praktisch nie (≥ 2⁻⁴⁰)."""
    if anfang[3:11] == b"NTFS    ":
        return "NTFS"
    if anfang[3:11] == b"EXFAT   ":
        return "exFAT"
    if anfang[82:87] == b"FAT32" or anfang[54:59] in (b"FAT12", b"FAT16"):
        return "FAT"
    if len(anfang) >= 1082 and anfang[1080:1082] == b"\x53\xef" and anfang[1024 + 76:1024 + 80] in (b"\0\0\0\0", b"\1\0\0\0"):
        return "ext"
    return ""


def _crc(b: bytes) -> int:
    return binascii.crc32(b) & 0xFFFFFFFF


GPT_NO_DRIVE_LETTER = 0x8000000000000000   # Windows vergibt keinen Buchstaben von selbst (Tropfen setzt ihn gezielt)


def gpt_bauen(bs: int, total: int, first: int, last: int, disk_guid: str, part_guid: str,
              name: str = "Tropfen", typ: str = GPT_BASIC, attribute: int = GPT_NO_DRIVE_LETTER) -> tuple:
    """Gibt (anfang, ende) zurück: Bytes für die ersten/letzten VIRT_PAD Byte der virtuellen Platte.
       total = Sektoren der Platte, first/last = erster/letzter Sektor der Partition (einschließlich)."""
    pad = VIRT_PAD // bs
    nent, esz = 128, 128
    esec = nent * esz // bs
    if first < 2 + esec or last > total - 2 - esec or first > last:
        raise KopfFehler("GPT passt nicht")
    ent = bytearray(nent * esz)
    nm = name.encode("utf-16-le")[:72]
    struct.pack_into("<16s16sQQQ72s", ent, 0, _uuid.UUID(typ).bytes_le, _uuid.UUID(part_guid).bytes_le,
                     first, last, attribute, nm)
    ecrc = _crc(bytes(ent))

    def header(cur: int, backup: int, ent_lba: int) -> bytes:
        h = bytearray(92)
        struct.pack_into("<8sIIIIQQQQ16sQIII", h, 0, b"EFI PART", 0x00010000, 92, 0, 0, cur, backup,
                         2 + esec, total - 2 - esec, _uuid.UUID(disk_guid).bytes_le, ent_lba, nent, esz, ecrc)
        struct.pack_into("<I", h, 16, _crc(bytes(h)))
        return bytes(h).ljust(bs, b"\x00")

    mbr = bytearray(bs)
    struct.pack_into("<B3sB3sII", mbr, 446, 0, b"\x00\x02\x00", 0xEE, b"\xff\xff\xff", 1, min(total - 1, 0xFFFFFFFF))
    mbr[510:512] = b"\x55\xaa"
    head = bytes(mbr) + header(1, total - 1, 2) + bytes(ent)
    head = head.ljust(pad * bs, b"\x00")
    tail = bytes(ent) + header(total - 1, 1, total - 1 - esec)
    tail = tail.rjust(pad * bs, b"\x00")
    return head, tail


# ======================================================================================================
# Größen
# ======================================================================================================
def aufteilung(size: int, bs: int) -> dict:
    """Träger mit size Byte → Sektoren für Datenbereich, Verwaltung, virtuelle Platte."""
    if bs not in (512, 1024, 2048, 4096) or size % bs:
        raise KopfFehler("Sektorgröße passt nicht")
    total = size // bs
    meta = META // bs
    data = total - meta
    if data * bs < MIN_DATA:
        raise KopfFehler("Zu klein – ein Tropfen-Laufwerk braucht mindestens 48 MiB")
    pad = VIRT_PAD // bs
    return {"sektoren": total, "daten": data, "meta_start": data, "pad": pad, "virt": pad + data + pad}
