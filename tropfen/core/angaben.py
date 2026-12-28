"""Krypto-Schicht (3.9.7): Angaben, die verschlüsselt mit in einer Nachricht oder Datei stecken – Ablauf, „nur einmal öffnen“ und Notiz.

   bis      Zeitpunkt in ms (UTC): Danach öffnet Tropfen sie nicht mehr.
   einmal   Tropfen öffnet sie auf jedem Gerät nur ein einziges Mal. Merken muss es sich dafür nur eine Kennung (data/einmal.py), keinen Inhalt.
   notiz    Text für den Empfänger (nur Dateien), zu sehen nach dem Entschlüsseln und beim Prüfen.

   In Dateien stehen sie bei Name und Größe in den Metadaten. In Nachrichten sind es 8 Byte im S2-Umschlag (core/s2.py), vorher durch S1 geschickt:
   Schalter u16 (Bit 0: einmal) | bis u48 (0 = ohne Ablauf). Beides gehört zu dem, was eine Unterschrift unterschreibt.

   Ehrliche Grenzen: Wer den Inhalt gesehen hat, kann ihn abschreiben oder fotografieren. Und nur Tropfen hält sich an die Frist: Wer den Schlüsselbund
   hat und ein eigenes Programm schreibt, kommt weiter an den Inhalt. Es ist eine Absprache unter Leuten, die einander trauen, kein Schloss."""
import hashlib, struct, time

from tropfen.core.primitives import hkdf_sha512
from tropfen.core.s1daten import S1Daten
from tropfen.errors import DecodeError, Verfallen

LAENGE = 8
NOTIZ_MAX = 2000                               # Zeichen
EINMAL = 1
_CTX = b"Tropfen-Angaben/1/"
STUNDE, TAG = 3600, 86400
# Auswahl in allen Oberflächen: Name -> Sekunden (0 = ohne, -1 = nur einmal)
GUELTIG = {"immer": 0, "1 Stunde": STUNDE, "1 Tag": TAG, "1 Woche": 7 * TAG, "30 Tage": 30 * TAG, "nur einmal öffnen": -1}


def neu(bis_ms: int = 0, einmal: bool = False, notiz: str = "", jetzt: float = None) -> dict:
    """Geprüfte Angaben ({} = keine). Wirft ValueError, wenn sie so keinen Sinn ergeben."""
    aus, notiz = {}, (notiz or "").strip()
    if bis_ms:
        if not isinstance(bis_ms, int) or bis_ms < 0 or bis_ms >= 1 << 48: raise ValueError("Dieses Ablaufdatum geht nicht.")
        if bis_ms <= (time.time() if jetzt is None else jetzt) * 1000: raise ValueError("Das Ablaufdatum ist schon vorbei – bitte ein späteres nehmen.")
        aus["bis"] = bis_ms
    if einmal: aus["einmal"] = 1
    if len(notiz) > NOTIZ_MAX: raise ValueError(f"Die Notiz ist zu lang (höchstens {NOTIZ_MAX} Zeichen).")
    if notiz: aus["notiz"] = notiz
    return aus


def aus_wahl(name: str, notiz: str = "", jetzt: float = None) -> dict:
    """Angaben zu einem Eintrag aus GUELTIG."""
    t = time.time() if jetzt is None else jetzt; s = GUELTIG.get(name, 0)
    return neu(int((t + s) * 1000) if s > 0 else 0, s < 0, notiz, t)


# ---------------------------------------------------------------- in Dateien
def aus_meta(meta: dict) -> dict:
    """Angaben aus den Metadaten einer Datei. Unbrauchbares gilt als nicht da."""
    aus, bis = {}, meta.get("bis")
    if isinstance(bis, int) and not isinstance(bis, bool) and 0 < bis < 1 << 48: aus["bis"] = bis
    if meta.get("einmal") == 1: aus["einmal"] = 1
    if isinstance(meta.get("notiz"), str) and meta["notiz"].strip(): aus["notiz"] = meta["notiz"].strip()[:NOTIZ_MAX]
    return aus


# ---------------------------------------------------------------- in Nachrichten
def _s1(root1: bytes, c1: str):
    h = hashlib.sha512(c1.encode("utf-8")).digest()
    return S1Daten(hkdf_sha512(root1, h, _CTX + b"S1", 32), _CTX + b"S1"), h[:16]


def in_nachricht(angaben: dict, c1: str, root1: bytes) -> tuple:
    """(Klartext der 8 Byte für die Unterschrift, dieselben durch S1 geschickt) – beides leer, wenn es keine Angaben gibt."""
    if not angaben or not (angaben.get("bis") or angaben.get("einmal")): return b"", b""
    roh = struct.pack(">H", EINMAL if angaben.get("einmal") else 0) + int(angaben.get("bis") or 0).to_bytes(6, "big")
    s1, ab = _s1(root1, c1)
    return roh, s1.verschluesseln(roh, ab)


def aus_nachricht(block: bytes, c1: str, root1: bytes) -> tuple:
    """(Klartext der 8 Byte, Angaben)"""
    s1, ab = _s1(root1, c1); roh = s1.entschluesseln(block, ab)
    schalter, bis = struct.unpack(">H", roh[:2])[0], int.from_bytes(roh[2:], "big")
    if schalter & ~EINMAL: raise DecodeError("Diese Nachricht hat Angaben, die dieses Tropfen nicht kennt (neueres Tropfen nötig).")
    return roh, dict({"bis": bis} if bis else {}, **({"einmal": 1} if schalter & EINMAL else {}))


# ---------------------------------------------------------------- gilt es noch?
def kennung(nonce: bytes) -> str:
    """Woran Tropfen eine Einmal-Nachricht oder -Datei wiedererkennt. Verrät nichts über den Inhalt."""
    return hashlib.sha256(_CTX + b"Kennung|" + nonce).hexdigest()[:32]


def datum(ms: int) -> str: return time.strftime("%d.%m.%Y %H:%M", time.localtime(ms / 1000))


def pruefen(angaben: dict, nonce: bytes, datei: bool = False, jetzt: float = None):
    """Wirft Verfallen, wenn die Frist vorbei ist oder sie hier schon einmal geöffnet wurde."""
    if angaben.get("bis") and (time.time() if jetzt is None else jetzt) * 1000 >= angaben["bis"]:
        am = datum(angaben["bis"])                            # ganze Sätze, damit sie sich übersetzen lassen
        raise Verfallen(f"Diese Datei ist am {am} abgelaufen. Tropfen öffnet sie nicht mehr." if datei else f"Diese Nachricht ist am {am} abgelaufen. Tropfen öffnet sie nicht mehr.")
    if angaben.get("einmal"):
        from tropfen.data import einmal
        if einmal.schon(kennung(nonce)):
            raise Verfallen("Diese Datei ließ sich nur einmal öffnen, und das ist auf diesem Gerät schon geschehen." if datei else
                            "Diese Nachricht ließ sich nur einmal öffnen, und das ist auf diesem Gerät schon geschehen.")


def geoeffnet(angaben: dict, nonce: bytes):
    """Nach dem Öffnen: eine Einmal-Nachricht oder -Datei abhaken. Geht das nicht, darf ihr Inhalt nicht herausgegeben werden."""
    if angaben.get("einmal"):
        from tropfen.data import einmal
        einmal.merken(kennung(nonce), angaben.get("bis") or 0)


def zurueck(angaben: dict, nonce: bytes):
    """Das Abhaken zurücknehmen: Der Inhalt ist doch nicht angekommen (zum Beispiel, weil der Platz nicht reicht)."""
    if angaben.get("einmal"):
        from tropfen.data import einmal
        einmal.vergessen(kennung(nonce))
