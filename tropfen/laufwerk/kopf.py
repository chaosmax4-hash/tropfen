"""Tropfen-Laufwerk: Aufbau auf dem Träger, Kopf (Header) mit Schlüsselplätzen, Wiederherstellungsschlüssel, GPT.

Aufbau eines Trägers (Partition, ganzer Datenträger oder Container-Datei), S Byte groß:

    [ Datenbereich D ........................................ ][ Verwaltung, 32 MiB ]
      verschlüsselt mit XTS-AES-256 (Tweak = Sektornummer)       Kopf A · GPT-Anfang · GPT-Ende ·
                                                                  Journal · … · Kopf B (ganz am Ende)

Der Datenbereich beginnt bei Sektor 0 – so kann ein vorhandenes NTFS ohne Datenverlust umgewandelt werden
(wie BitLocker): Windows verkleinert das Dateisystem um 32 MiB, dort liegt dann die Verwaltung.
Windows sieht später eine virtuelle Platte:  [GPT-Anfang 1 MiB][Datenbereich][GPT-Ende 1 MiB]
mit EINER normalen Partition genau über dem Datenbereich.

Der Kopf (zwei Kopien, je 64 KiB) ist JSON. Der Hauptschlüssel liegt darin nur verpackt (AES-256-GCM) in
Schlüsselplätzen. Nach dem Entsperren wird der ganze Kopf mit HMAC-SHA-256 geprüft.

Format 3 (seit 3.9.7, neue Laufwerke): wie bei Nachrichten und Dateien S1 → S2 → S3. Jeder Sektor geht durch das
ECHTE S1 (1a–1d mit Tropfens Alphabet, core/s1daten.py, je Sektor eigener Abschnitt) und danach durch zwei
XTS-AES-256-Schichten (S2, S3) – drei unabhängige Zufallsschlüssel (Hauptschlüssel = 3 × 64 Byte). Aufgehen tut er nur
mit dem GANZEN Schlüsselbund: Master S1, Master S2, Master S3 + Zusatzschlüssel – kein einzelnes Passwort.
  Schlüsselplatz „bund“: k1 = Argon2id + scrypt(Master S1), k2 = … (Master S2), k3 = Argon2id 320 MiB + scrypt
  (S3-Geheimnis aus Master S3 + Zusatzschlüssel) – jede Ableitung mit eigenem Salz aus dem Zufalls-Salz des Platzes;
  KEK = HKDF(k1 | k2 | k3). EIN Schlüssel aus ALLEN drei: wer rät, muss alle drei Geheimnisse ZUSAMMEN raten (getrennt
  verpackte Schichten ließen sich einzeln knacken – dann zählte nur das schwächste Geheimnis).
  Dazu: Wiederherstellungsschlüssel „wiederherstellung2“ – 512 Zeichen aus allen Tropfen-Alphabeten (639 Zeichen,
  ≈ 4 772 Bit) oder gar keiner, „auto“ (Windows DPAPI, nur wenn
  gewünscht) und Schlüsseldatei. Ein Passwort-Platz und der 48-Ziffern-Schlüssel gehen ab Format 2 nicht.
Format 6 (3.9.7, auf Wunsch): Format 3 und darüber die vier Zusatz-Schichten Kalyna-128/256 → Kuznyechik → SM4 → ARIA-256, jede als XTS
  mit eigenen Schlüsseln (zusatzxts.py; Hauptschlüssel = 7 × 64 Byte). Diese Nummer bleibt auch während einer Umwandlung und mit unlesbaren
  Stellen stehen: Schon sie hält ältere Fassungen fern, und die Felder dafür sind dieselben wie bei Format 4 und 5.
Format 4 gibt es nur WÄHREND einer Umwandlung (verschlüsseln oder entschlüsseln); danach steht wieder das eigentliche Format
(Feld „v_fertig“) im Kopf. Es sagt älteren Fassungen: Hände weg. Neu daran (seit 23.12.2026): die Belegungskarte und das
Journal mit dem fertigen Geheimtext.
  Belegungskarte: ein Bit je 16-MiB-Stück, 1 = hier kann etwas liegen. Leere Stücke müssen nicht gelesen, ins Journal und
  zurück geschrieben werden – bei einer großen, halb leeren Platte sind das Tage. Woher die Bits kommen: aus der
  Belegungstabelle des NTFS, unter exklusiver Sperre (ntfs.py). Schreibt Windows später in ein leeres Stück, das noch nicht
  dran war, kommt sein Bit ZUERST fest auf die Platte, dann die Daten. So stimmt die Karte auch nach einem Stromausfall.
  Jede Seite (4 KiB) hat ein HMAC; ist eine kaputt, gilt dort alles als belegt.
Format 5 heißt: Die Festplatte hat Stellen, die sich beim Umwandeln nicht lesen ließen (Feld „stellen“: Sektor, Anzahl, was dort auf der
Platte steht: 0 Klartext, 1 Geheimtext). Dort ist es umgekehrt wie ringsum. Eine solche Stelle meldet weiter einen Lesefehler, oder sie
liefert den richtigen Inhalt, falls die Platte ihn doch noch hergibt – nie Datensalat. 3 heißt „unbekannt“: Die Platte hat bei einem
Stromausfall das Journal verloren, obwohl sie es als gesichert gemeldet hatte; dort kommt immer ein Lesefehler. Neu beschrieben ist jede
Stelle wieder ganz normal; dafür gibt es ein eigenes kleines Journal (OFF_NACHTRAG, Kopf-Feld „nachtrag“). Ohne solche Stellen steht
wieder Format 3 (bzw. 4) da.
Format 2 (nur am 22.12.2026) gab es unter EINER Nummer in zwei Fassungen: bis zum Vormittag drei XTS-Schichten (CIPHER2),
danach schon wie Format 3. Das war ein Fehler (Grok R-1): mit falschem Verfahren geöffnet, zeigt ein Laufwerk Datensalat,
und Schreiben zerstört es. Darum entscheidet überall das mit HMAC geprüfte Feld „chiffre“ (verfahren), nie die Nummer
allein – und jede Änderung am Sektor-Verfahren bekommt eine neue Nummer. Beide Fassungen gehen weiter auf.
Format 1 (3.9.7 vom 21.12.): EINE XTS-Schicht, Passwort-Plätze – wird weiter geöffnet, neu angelegt nur noch für Tests."""
import base64, binascii, datetime, hashlib, hmac, json, os, struct, unicodedata, uuid as _uuid

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MiB = 1 << 20
MAGIC = b"TROPFEN-LAUFWERK"                 # 16 Byte
JMAGIC = b"TROPFEN-JOURNAL\x00"            # 16 Byte
FORMAT = 3                                  # neue Laufwerke: echtes S1 → S2 → S3 mit Schlüsselbund
FORMAT_MEHR = 6                             # dazu die vier Zusatz-Schichten (zusatzxts.py)
FORMATE = (1, 2, 3, FORMAT_MEHR)            # lesbar
FORMAT_WANDELT = 4                          # nur während einer Umwandlung (Belegungskarte, Journal mit Geheimtext)
FORMAT_STELLEN = 5                          # solange es unlesbare Stellen gibt, während und nach einer Umwandlung
STELLEN_MAX = 1000                          # mehr davon: die Platte geht kaputt, da hilft kein Weitermachen
ALTFORMAT_ANLEGEN = False                   # (Grok B10/L-01) ältere Formate (1: ein Passwort, eine Schicht; 2) NEU anlegen: nur in
                                            # Tests, die das alte Format prüfen – sonst nie (S1 → S2 → S3 immer)
FORMAT_HOECHST = 6                          # größte Nummer, die diese Fassung kennt
MASTER_LEN = {1: 64, 2: 192, 3: 192, 6: 448}         # Format 1: eine Schicht, ab Format 2: drei (S1, S2, S3), Format 6: sieben
MASTER_BUND = (192, 448)                    # Hauptschlüssel, die nur mit dem ganzen Schlüsselbund aufgehen
META = 32 * MiB                             # Verwaltungsbereich am Ende des Trägers
HDR = 64 << 10                              # eine Kopf-Kopie
OFF_HEAD = 1 * MiB                          # virtueller GPT-Anfang (1 MiB, verschlüsselt)
OFF_TAIL = 2 * MiB                          # virtuelles GPT-Ende (1 MiB, verschlüsselt)
OFF_JHDR = 3 * MiB                          # Journal-Kopf: 2 Plätze × 4 KiB
OFF_NACHTRAG = 3 * MiB + (64 << 10)         # kleines Journal für unlesbare Stellen, die neu beschrieben werden (höchstens NACHTRAG)
NACHTRAG = 256 << 10
JSLOT = 4096
OFF_JDATA = 4 * MiB                         # Journal-Daten (ein Umwandlungsschritt)
CHUNK = 16 * MiB                            # so viel wird pro Schritt umgewandelt
OFF_KARTE = 20 * MiB                        # Belegungskarte: Seiten zu 4 KiB
KARTE_ENDE = 31 * MiB
KSEITE, KNUTZ = 4096, 4048                  # je Seite: Kennung 8 | Nummer 4 | frei 4 | 4048 Byte Karte | HMAC 32
KSTUECKE = KNUTZ * 8                        # so viele Stücke beschreibt eine Seite (506 GB)
VIRT_PAD = 1 * MiB                          # GPT-Anfang und -Ende der virtuellen Platte
MIN_DATA = 16 * MiB
CIPHER = "aes-256-xts"
CIPHER2 = "S1>S2>S3 aes-256-xts"            # Format 2 bis zum 22.12. vormittags: drei XTS-Schichten
CIPHER3 = "S1(1a-1d, Daten)>S2 aes-256-xts>S3 aes-256-xts"
CIPHER6 = CIPHER3 + ">kalyna-128/256-xts>kuznyechik-xts>sm4-xts>aria-256-xts"
VERFAHREN = {(1, CIPHER): "eine", (2, CIPHER2): "drei", (2, CIPHER3): "s1", (3, CIPHER3): "s1", (6, CIPHER6): "mehr"}
CHIFFRE = {1: CIPHER, 2: CIPHER2, 3: CIPHER3, 6: CIPHER6}

# Partitionstyp „Tropfen-Laufwerk“: Windows bindet ihn nicht ein (kein „Datenträger formatieren?“).
GPT_TROPFEN = "045826eb-5fc4-44b8-b2ca-223fc7fb4a7b"
GPT_BASIC = "ebd0a0a2-b9e5-4433-87c0-68b6b72699c7"
MBR_TROPFEN = 0x7F                          # „für eigene/experimentelle Nutzung reserviert“
MBR_NTFS = 0x07

ZUSTAENDE = ("fertig", "verschluesseln", "entschluesseln", "klar")

# Schlüsselableitung für Passwörter (wie Tropfen S1/S2: Argon2id 125 MiB, dann scrypt 128 MiB)
KDF_A2 = (2, 128000, 4)
KDF_SC = (1 << 17, 8, 1)
KDF_A2_S3 = (4, 327680, 4)                  # (Format 2) S3-Geheimnis wie S3-Nachrichten: Argon2id 320 MiB
STUFEN = ("S1", "S2", "S3")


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


def format_von(kopf: dict) -> int:
    """Das eigentliche Format – im Kopf kann FORMAT_WANDELT oder FORMAT_STELLEN stehen (stempeln)."""
    v = kopf.get("v", 1)
    return kopf.get("v_fertig") if v in (FORMAT_WANDELT, FORMAT_STELLEN) else v


def stempeln(kopf: dict):
    """Die Nummer im Kopf passend zum Inhalt setzen – sie hält ältere Fassungen fern, die ihn falsch verstünden."""
    fmt = format_von(kopf)
    v = fmt if fmt >= FORMAT_MEHR else FORMAT_STELLEN if kopf.get("stellen") else FORMAT_WANDELT if kopf["zustand"] in ("verschluesseln", "entschluesseln") else fmt
    kopf["v"] = v
    if v == fmt:
        kopf.pop("v_fertig", None)
    else:
        kopf["v_fertig"] = fmt


def verfahren(kopf: dict) -> str:
    """Sektor-Verfahren eines Laufwerks: „eine“ XTS-Schicht, „drei“ XTS-Schichten, „s1“ (echtes S1, dann zwei
       XTS-Schichten) oder „mehr“ (wie „s1“, darüber die vier Zusatz-Schichten). Unbekannte Kombination → KopfFehler: lieber gar nicht öffnen als mit dem falschen Verfahren."""
    v = VERFAHREN.get((format_von(kopf), kopf.get("chiffre")))
    if not v:
        raise KopfFehler("Dieses Laufwerk benutzt ein Verfahren, das diese Tropfen-Version nicht kennt – bitte Tropfen "
                         "aktualisieren. Es wurde nichts verändert.")
    return v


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
    """Sieht die Eingabe nach einem Wiederherstellungsschlüssel aus (48 Ziffern – Format 1 – oder 512 Zeichen)?"""
    s = str(text).strip()
    return (sum(ch.isdigit() for ch in s) == 48 and all(ch.isdigit() or ch in "- " for ch in s)) or wh2_lesen(s) is not None


# ======================================================================================================
# (Format 2) Wiederherstellungsschlüssel mit 512 Zeichen aus ALLEN Alphabeten, die Tropfen hat: die Zeichen für erzeugte Geheimnisse, QWERTZ32, die S1-Symbole
# (30 Buchstaben- und 10 Ziffern-Symbole), die Ziffern und die Zeichen-Vorräte der alten Stufen S1–S5 (Tropfen 2.x:
# Deutsch, Hiragana, Katakana, Russisch, Chinesisch, Hebräisch, Hindi/Devanagari, Arabisch) – zusammen 639 Zeichen,
# 512 × log2(639) ≈ 4 772 Bit Zufall. Keine kombinierenden oder unsichtbaren Zeichen; eingelesen wird NFC (nie NFKC:
# das machte aus ① eine 1). Abtippen ist nicht gedacht: als Datei speichern, zum Entsperren laden oder einfügen.
# Die Reihenfolge des Alphabets ist FEST (neue Zeichen nur hinten anhängen – sonst gelten alte Schlüssel als ungültig).
# ======================================================================================================
def _wh2_alphabet() -> str:
    from tropfen.core.codec import QWERTZ32_ALPHABET
    from tropfen.core.keys import GEN_ALPHABET
    from tropfen.core.s1 import DIGIT_ALPHA, DIGIT_MAP, LETTER_ALPHA
    from tropfen.legacy.legacy2x import POOL_ALL_S5
    out, seen = [], set()
    for ch in (GEN_ALPHABET + QWERTZ32_ALPHABET + "".join(LETTER_ALPHA) + "".join(DIGIT_ALPHA) + "".join(DIGIT_MAP)
               + POOL_ALL_S5):
        if ch not in seen:
            seen.add(ch)
            out.append(ch)
    return "".join(out)


WH2_ALPHABET = _wh2_alphabet()
_WH2_SET = frozenset(WH2_ALPHABET)
WH2_LAENGE = 512


def wh2_neu() -> str:
    """Neuer 512-Zeichen-Schlüssel, zum Lesen in 8 Zeilen à 64 Zeichen (Leerraum zählt beim Einlesen nicht)."""
    import secrets as _sec
    k = "".join(_sec.choice(WH2_ALPHABET) for _ in range(WH2_LAENGE))
    return "\n".join(k[i:i + 64] for i in range(0, WH2_LAENGE, 64))


def wh2_lesen(text: str):
    """Text → die 512 Zeichen ohne Leerraum, oder None (falsche Länge oder fremde Zeichen)."""
    k = "".join(ch for ch in unicodedata.normalize("NFC", str(text)) if not ch.isspace())
    if len(k) != WH2_LAENGE or any(ch not in _WH2_SET for ch in k):
        return None
    return k


def wh2_aus_text(text: str) -> str:
    """Aus einer gespeicherten Datei (mit Überschrift und Hinweisen) die 512 Zeichen herausholen – oder ""."""
    zeilen = [z.strip() for z in str(text).splitlines() if z.strip()]
    for a in range(len(zeilen)):                      # die Schlüssel-Zeilen stehen zusammen (8 Zeilen à 64 Zeichen)
        for b in range(a + 1, min(len(zeilen), a + 12) + 1):
            k = wh2_lesen("".join(zeilen[a:b]))
            if k:
                return k
    return ""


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
    if art == "wiederherstellung2":                 # (Format 2) 512 Zeichen ≈ 4 772 Bit – keine langsame Ableitung nötig
        k = wh2_lesen(secret)
        if k is None:
            raise KopfFehler("Wiederherstellungsschlüssel falsch eingegeben (512 Zeichen erwartet)")
        return hkdf(hashlib.sha512(k.encode("utf-8")).digest(), salt, b"Tropfen-LW/wiederherstellung2")
    if art in ("auto", "datei"):
        if not isinstance(secret, (bytes, bytearray)) or len(secret) < 16:
            raise KopfFehler("Schlüssel ungültig")
        return hkdf(bytes(secret), salt, b"Tropfen-LW/" + art.encode())
    raise KopfFehler(f"Unbekannte Schlüsselart: {art}")


def bund_teile(bund) -> list:
    """(Format 2) Schlüsselbund → die drei Geheimnisse für S1, S2 und S3 (bytes). bund wie bundle_parse/kontakte.load
       ihn liefern: s1_master, s2_master, s3_master (Text) und extra (Zusatzschlüssel als bytes oder None)."""
    from tropfen.core.keys import s3_secret
    from tropfen.core.primitives import nfkc
    if not isinstance(bund, dict):
        raise KopfFehler("Für dieses Laufwerk wird der Schlüsselbund gebraucht (Master S1, S2, S3 + Zusatzschlüssel)")
    m1, m2, m3 = (str(bund.get(k) or "") for k in ("s1_master", "s2_master", "s3_master"))
    if not (m1.strip() and m2.strip() and m3.strip()):
        raise KopfFehler("Schlüsselbund unvollständig: Master S1, Master S2 und Master S3 werden alle gebraucht")
    extra = bund.get("extra")
    if extra is not None and not isinstance(extra, (bytes, bytearray)):
        raise KopfFehler("Zusatzschlüssel ungültig")
    return [nfkc(m1), nfkc(m2), s3_secret(m3, bytes(extra) if extra else None)]


def _bund_kdf(kdf: dict = None) -> dict:
    """Parameter der drei Ableitungen. Eigene Werte (Tests) gelten auch für S3, wenn dort nichts Eigenes steht."""
    if not kdf:
        return {"a2": list(KDF_A2), "a2s3": list(KDF_A2_S3), "sc": list(KDF_SC)}
    k = {"a2": list(kdf["a2"]), "sc": list(kdf["sc"])}
    k["a2s3"] = list(kdf.get("a2s3") or kdf["a2"])
    return k


def _bund_kek(bund, salt: bytes, kdf: dict) -> bytes:
    """KEK aus ALLEN drei Geheimnissen: HKDF(k1 | k2 | k3). Jede Ableitung mit eigenem Salz (aus dem Platz-Salz) und
       eigener Bezeichnung – ein Laufwerk hat nichts mit den Schlüsseln von Nachrichten gemeinsam."""
    from tropfen.core.kdf import _kdf_chain
    ks = []
    for stufe, geheim in zip(STUFEN, bund_teile(bund)):
        a2 = tuple(kdf["a2s3"] if stufe == "S3" else kdf["a2"])
        s_i = hkdf(salt, b"", b"Tropfen-LW/bund/salz/" + stufe.encode())
        ks.append(_kdf_chain(geheim, s_i[:16], b"Tropfen-LW/bund/" + stufe.encode(), a2, tuple(kdf["sc"])))
    return hkdf(b"".join(ks), salt, b"Tropfen-LW/bund/kek")


def slot_neu(vid: bytes, master: bytes, art: str, secret, name: str = "", kdf: dict = None) -> dict:
    sid = os.urandom(4).hex()
    salt = os.urandom(32)
    if art == "passwort" and len(master) != MASTER_LEN[1]:
        raise KopfFehler("Dieses Laufwerk (S1 → S2 → S3) geht nur mit dem ganzen Schlüsselbund auf – ein einzelnes "
                         "Passwort gibt es dort nicht.")
    if art == "wiederherstellung" and len(master) != MASTER_LEN[1]:
        raise KopfFehler("Laufwerke mit S1 → S2 → S3 haben nur den Wiederherstellungsschlüssel mit 512 Zeichen")
    if art == "bund":
        if len(master) not in MASTER_BUND:
            raise KopfFehler("Schlüsselbund-Plätze gibt es nur bei Laufwerken mit S1 → S2 → S3")
        kdf = _bund_kdf(kdf)
        kek = _bund_kek(secret, salt, kdf)
    else:
        kdf = dict(kdf or {"a2": list(KDF_A2), "sc": list(KDF_SC)}) if art == "passwort" else {}
        kek = _kek(art, secret, salt, kdf)
    nonce = os.urandom(12)
    ct = AESGCM(kek).encrypt(nonce, master, _aad(vid, sid, art))
    s = {"id": sid, "art": art, "name": str(name)[:60], "zeit": jetzt(), "salz": b64(salt),
         "nonce": b64(nonce), "ct": b64(ct)}
    if kdf:
        s["kdf"] = kdf
    return s


# (3.9.7, Grok A7/L-05) Werte eines Schlüsselplatzes kommen vom Datenträger und sind vor dem Entsperren nicht
# geschützt (die Echtheit des Kopfes zeigt erst der Hauptschlüssel). Darum wird JEDER Platz geprüft, BEVOR eine
# Ableitung läuft: sonst ließe ein veränderter Kopf jedes Entsperren minutenlang rechnen oder Gigabytes belegen
# (Argon2id t=40, scrypt N=2^22 …) oder mit KeyError/binascii.Error/OverflowError abstürzen. Tropfen selbst schreibt
# immer Werte in diesen Grenzen – echte Laufwerke gehen also weiter auf.
ARTEN = ("passwort", "wiederherstellung", "wiederherstellung2", "auto", "datei", "bund")
A2_GRENZEN = {"t": (1, 10), "m": (8192, 1 << 20), "p": (1, 8)}      # Argon2id: Durchgänge, KiB, Fäden
SC_N = (1 << 10, 1 << 20)                                          # scrypt N (Zweierpotenz), r = 8, p = 1


def _ganz(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _a2_ok(v) -> bool:
    return (isinstance(v, (list, tuple)) and len(v) == 3 and all(_ganz(x) for x in v)
            and all(lo <= x <= hi for x, (lo, hi) in zip(v, A2_GRENZEN.values())))


def _sc_ok(v) -> bool:
    return (isinstance(v, (list, tuple)) and len(v) == 3 and all(_ganz(x) for x in v) and SC_N[0] <= v[0] <= SC_N[1]
            and v[0] & (v[0] - 1) == 0 and v[1] == 8 and v[2] == 1)


def slot_pruefen(slot) -> str:
    """Leerer Text = Platz in Ordnung, sonst der Grund, warum er beschädigt ist. Läuft ohne jede Ableitung."""
    if not isinstance(slot, dict): return "kein Eintrag"
    sid, art = slot.get("id"), slot.get("art")
    if not (isinstance(sid, str) and len(sid) == 8 and all(c in "0123456789abcdef" for c in sid)): return "Kennung ungültig"
    if art not in ARTEN: return "unbekannte Art"
    werte = {}
    for feld, laenge in (("salz", 32), ("nonce", 12), ("ct", None)):
        v = slot.get(feld)
        if not isinstance(v, str) or len(v) > 800: return f"{feld} fehlt"
        try:
            werte[feld] = unb64(v)
        except (binascii.Error, ValueError, UnicodeEncodeError):
            return f"{feld} ist kein Base64"
        if laenge is not None and len(werte[feld]) != laenge: return f"{feld} hat die falsche Länge"
    erlaubt = {"bund": MASTER_BUND, "passwort": (MASTER_LEN[1],), "wiederherstellung": (MASTER_LEN[1],),
               "wiederherstellung2": MASTER_BUND}.get(art, tuple(MASTER_LEN.values()))
    if len(werte["ct"]) - 16 not in erlaubt: return "verschlüsselter Schlüssel hat die falsche Länge"
    kdf = slot.get("kdf")
    if art == "passwort":
        if not (isinstance(kdf, dict) and set(kdf) == {"a2", "sc"} and _a2_ok(kdf["a2"]) and _sc_ok(kdf["sc"])):
            return "Ableitungs-Werte ungültig"
    elif art == "bund":
        if kdf is not None and not (isinstance(kdf, dict) and set(kdf) <= {"a2", "a2s3", "sc"} and {"a2", "sc"} <= set(kdf)
                                    and _a2_ok(kdf["a2"]) and _sc_ok(kdf["sc"]) and (kdf.get("a2s3") is None or _a2_ok(kdf["a2s3"]))):
            return "Ableitungs-Werte ungültig"
    elif kdf not in (None, {}):
        return "Ableitungs-Werte, wo keine hingehören"
    if not isinstance(slot.get("name", ""), str) or not isinstance(slot.get("zeit", ""), str): return "Name oder Zeit ungültig"
    return ""


def slot_oeffnen(vid: bytes, slot: dict, secret):
    """Hauptschlüssel oder None (falsches Geheimnis). Wirft KopfFehler bei beschädigtem Platz – geprüft, bevor eine
       Ableitung rechnet (slot_pruefen)."""
    grund = slot_pruefen(slot)
    if grund:
        raise KopfFehler(f"Schlüsselplatz beschädigt ({grund})")
    try:
        if slot["art"] == "bund":
            kek = _bund_kek(secret, unb64(slot["salz"]), _bund_kdf(slot.get("kdf")))
        else:
            kek = _kek(slot["art"], secret, unb64(slot["salz"]), slot.get("kdf") or {})
    except KopfFehler:
        return None
    try:
        m = AESGCM(kek).decrypt(unb64(slot["nonce"]), unb64(slot["ct"]), _aad(vid, slot["id"], slot["art"]))
    except Exception:
        return None
    return m if len(m) in MASTER_LEN.values() else None


def master_neu(fmt: int = FORMAT) -> bytes:
    """Zufälliger Hauptschlüssel: Format 1 = 64 Byte (eine XTS-Schicht), ab Format 2 = 3 × 64 Byte (S1, S2, S3), Format 6 = 7 × 64 Byte
       (dazu je Zusatz-Schicht eigene). XTS verlangt zwei verschiedene Hälften je Schicht."""
    teile = []
    for _ in range(MASTER_LEN[fmt] // 64):
        k = os.urandom(64)
        while k[:32] == k[32:]:
            k = os.urandom(64)
        teile.append(k)
    return b"".join(teile)


# ======================================================================================================
# Kopf lesen/schreiben (je Kopie 64 KiB: MAGIC | Format | Länge | SHA-256 | JSON)
# ======================================================================================================
def mac_key(master: bytes) -> bytes:
    return hkdf(master, b"", b"Tropfen-LW/kopf-mac")


def kopf_mit_mac(body: dict, master: bytes) -> dict:
    b = dict(body)
    b.pop("mac", None)
    b["mac"] = hmac.new(mac_key(master), canon(b), hashlib.sha256).hexdigest()
    return b


def kopf_bytes(body: dict, master: bytes) -> bytes:
    b = kopf_mit_mac(body, master)
    raw = canon(b)
    if len(raw) > HDR - 64:
        raise KopfFehler("Kopf zu groß (zu viele Schlüsselplätze)")
    head = MAGIC + struct.pack("<HHI", int(b.get("v", FORMAT)), 0, len(raw)) + hashlib.sha256(raw).digest()
    return (head + b"\x00" * (64 - len(head)) + raw).ljust(HDR, b"\x00")


def kopf_zu_neu(blob: bytes) -> bool:
    """Kopf einer NEUEREN Tropfen-Version? Der darf nie als „kein Tropfen-Laufwerk“ gelten – sonst würde angeboten, das
       Laufwerk neu zu verschlüsseln, und die Schlüssel wären weg."""
    return len(blob) >= 64 and blob[:16] == MAGIC and struct.unpack_from("<H", blob, 16)[0] > FORMAT_HOECHST


def kopf_parsen(blob: bytes):
    """64-KiB-Block → dict oder None (kein/kaputter Kopf). Prüft nur die Prüfsumme (Echtheit erst mit HMAC)."""
    if len(blob) < 64 or blob[:16] != MAGIC:
        return None
    fmt, _flags, n = struct.unpack_from("<HHI", blob, 16)
    if fmt not in FORMATE + (FORMAT_WANDELT, FORMAT_STELLEN) or n > HDR - 64 or 64 + n > len(blob):
        return None
    raw = blob[64:64 + n]
    if hashlib.sha256(raw).digest() != blob[24:56]:
        return None
    d = kopf_aus_json(raw)
    return d if d is not None and d["v"] == fmt else None


def kopf_aus_json(raw: bytes):
    """Der Kopf als dict, wenn alle Felder die richtige Art haben, sonst None."""
    try:
        d = json.loads(raw.decode("utf-8"))
    except Exception:
        return None
    return d if isinstance(d, dict) and _ganz(d.get("v")) and d["v"] in FORMATE + (FORMAT_WANDELT, FORMAT_STELLEN) and _kopf_felder_ok(d) else None


def _kopf_felder_ok(d: dict) -> bool:
    """(3.9.7, Grok B11/L-06) Felder, die vor dem Entsperren benutzt werden, müssen die richtige Art haben – sonst
       stürzten Aufrufer mit ValueError/TypeError/KeyError ab („Kein Tropfen-Laufwerk“ ist die richtige Antwort).
       Die einzelnen Schlüsselplätze prüft slot_pruefen (ein beschädigter Platz macht das Laufwerk nicht unlesbar)."""
    u = d.get("uuid")
    if not (isinstance(u, str) and len(u) == 32 and all(c in "0123456789abcdef" for c in u)): return False
    if not (_ganz(d.get("bs")) and d["bs"] in (512, 1024, 2048, 4096)): return False
    if not (_ganz(d.get("sektoren")) and d["sektoren"] >= 0): return False
    if not (_ganz(d.get("seq", 0)) and d.get("seq", 0) >= 0): return False
    if d.get("zustand") not in ZUSTAENDE: return False
    if d["v"] in (FORMAT_WANDELT, FORMAT_STELLEN, FORMAT_MEHR):
        k, st, nt = d.get("karte"), d.get("stellen", []), d.get("nachtrag")
        if d["v"] == FORMAT_WANDELT and d["zustand"] not in ("verschluesseln", "entschluesseln"): return False
        if d["v"] != FORMAT_MEHR and (not _ganz(d.get("v_fertig")) or d["v_fertig"] not in (1, 2, 3)): return False
        if not isinstance(st, list) or len(st) > 2 * STELLEN_MAX: return False
        if not all(isinstance(x, list) and len(x) == 3 and all(_ganz(y) and y >= 0 for y in x) and x[1] and x[2] in (0, 1, 3) for x in st): return False
        if nt is not None and not (isinstance(nt, dict) and isinstance(nt.get("mac"), str) and isinstance(nt.get("wo"), list) and nt["wo"]
                                   and all(isinstance(x, list) and len(x) == 2 and all(_ganz(y) and y >= 0 for y in x) for x in nt["wo"])): return False
        if k is not None and not (isinstance(k, dict) and isinstance(k.get("id"), str) and len(k["id"]) == 16
                                  and all(c in "0123456789abcdef" for c in k["id"]) and isinstance(k.get("gruendlich"), bool)): return False
    slots = d.get("slots", [])
    if not isinstance(slots, list) or len(slots) > 64: return False
    if not all(isinstance(x, dict) and isinstance(x.get("id"), str) and isinstance(x.get("art"), str) for x in slots): return False
    return all(isinstance(d.get(k, ""), str) for k in ("name", "art", "ordner", "ordner_zustand", "erstellt", "buchstabe"))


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


# ---- Belegungskarte (siehe oben, Format 4) ----
_AN_TEXT, _VON_TEXT = bytes.maketrans(b"\x00\x01", b"01"), bytes.maketrans(b"01", b"\x00\x01")


def karte_seite(kennung: bytes, nr: int, stuecke, schluessel: bytes) -> bytes:
    """stuecke: höchstens KSTUECKE Bytes 0/1 (1 = belegt). Bit 0 im ersten Byte ist das erste Stück."""
    z = int(bytes(stuecke)[::-1].translate(_AN_TEXT) or b"0", 2)
    rumpf = kennung + struct.pack("<II", nr, 0) + z.to_bytes(KNUTZ, "little")
    return rumpf + hmac.new(schluessel, b"karte|" + rumpf, hashlib.sha256).digest()


def karte_lesen(blob: bytes, kennung: bytes, nr: int, schluessel: bytes) -> bytearray:
    """KSTUECKE Bytes 0/1. Eine kaputte, fremde oder veraltete Seite heißt: alles belegt (kostet nur Zeit)."""
    rumpf, tag = blob[:16 + KNUTZ], blob[16 + KNUTZ:]
    if rumpf[:12] != kennung + struct.pack("<I", nr) or not hmac.compare_digest(tag, hmac.new(schluessel, b"karte|" + rumpf, hashlib.sha256).digest()):
        return bytearray(b"\x01") * KSTUECKE
    return bytearray(f"{int.from_bytes(rumpf[16:], 'little'):0{KSTUECKE}b}".encode("ascii").translate(_VON_TEXT)[::-1])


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
