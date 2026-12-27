"""Einmal-QR mit Schlüsselbund (Punkt 34): ein ruhender (nicht animierter) QR-Code, der einen Schlüsselbund enthält,
nur kurz gültig ist (Standard 15 Minuten) und auf jedem Gerät nur EINMAL angenommen wird. IMMER mit einem Code
geschützt (12 Zeichen, wird mündlich weitergegeben) – ein abfotografierter QR allein nützt nichts. (3.9.7, Groks
Prüfung A8: ohne Code stand der ganze Schlüsselbund lesbar im QR – das gibt es nicht mehr. P-1: 12 statt 8 Zeichen, also
2^60 Möglichkeiten – ein Foto des QR bleibt ja länger als die angezeigte Zeit, und beim Koppeln steckt das Sync-Passwort darin.)

Inhalt (gleich in App, Plugin, Web): Link  https://chaosmax4-hash.github.io/tropfen/#qr1=<B64URL>
  B64URL = base64url(zlib(canon({"v":2,"id":hex24,"exp":Unix-Sekunden,"s":B64(salt16),"n":B64(nonce24),"c":B64(ct)})))
  K = Argon2id(Code, salt, t3, m64MiB, p1);  k2 = HKDF(K, salt, "Tropfen/qr2/S2"), k1 = HKDF(K, salt, "Tropfen/qr2/S1")
  ct = XChaCha20-Poly1305(k2, nonce, aad "Tropfen/qr2|"+id+"|"+exp)( S1-Daten(k1)(zlib(canon(b)), Abschnitt = nonce) )
  – wie überall zuerst S1 (das echte, core/s1daten.py), dann S2. Version 1 (bis 22.12.) wird nicht mehr gelesen.
Eine Handy-Kamera öffnet den Link in Tropfen Web (der Teil nach # geht nie an einen Server); in der App und im
Plugin den Text einfügen. Grenzen: „einmal“ gilt je Gerät (ein QR-Code ist kopierbar) – deshalb kurze Gültigkeit."""
import base64, json, os, secrets, time, unicodedata, zlib

from tropfen.core.backends import _argon2id_raw, _xdec, _xenc
from tropfen.core.primitives import hkdf_sha512
from tropfen.core.s1daten import S1Daten
from tropfen.resources import geduldig

URL_PREFIX = "https://chaosmax4-hash.github.io/tropfen/#qr1="
MARK = "#qr1="
CODE_ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"            # ohne 0/O/1/I – gut vorzulesen
CODE_LEN = 12
KDF = (3, 64 * 1024, 1)
MAX_MIN = 24 * 60
USED_FILE = "qr-benutzt.json"


class QRError(ValueError):
    def __init__(self, msg, kind="qr"):
        super().__init__(msg); self.kind = kind


def canon(o) -> bytes:
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _b64u(b: bytes) -> str: return base64.urlsafe_b64encode(b).decode("ascii").rstrip("=")


def _unb64u(s: str) -> bytes:
    s = "".join(s.split())
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def new_code() -> str:
    c = "".join(secrets.choice(CODE_ALPHA) for _ in range(CODE_LEN))
    return "-".join(c[i:i + 4] for i in range(0, CODE_LEN, 4))


def norm_code(code: str) -> str:
    """Großschreibung, Leerzeichen/Striche weg. (Grok C-09) Andere Zeichen als A–Z/0–9 sind ein Fehler – früher fielen
       sie still weg, dann gaben verschiedene Codes denselben Schlüssel."""
    c = "".join(ch for ch in unicodedata.normalize("NFKC", code or "").upper() if not ch.isspace() and ch not in "-_.")
    if any(not ("A" <= ch <= "Z" or "0" <= ch <= "9") for ch in c):
        raise QRError("Der Code besteht nur aus Buchstaben A–Z und Ziffern – bitte genau so eingeben, wie er beim "
                      "Absender steht.", "code")
    return c


def _keys(code: str, salt: bytes):
    """(k2 für S2, k1 für S1) aus dem Code."""
    c = norm_code(code)
    if len(c) != CODE_LEN: raise QRError("Der Code zum QR hat 12 Zeichen – bitte ganz eingeben.", "code")
    k = _argon2id_raw(c.encode("ascii"), salt, *KDF, 32)
    return hkdf_sha512(k, salt, b"Tropfen/qr2/S2", 32), hkdf_sha512(k, salt, b"Tropfen/qr2/S1", 32)


def make(bundle_obj: dict, minutes: float = 15, code: str = None, now: float = None) -> dict:
    """-> {"text": Link, "id", "exp", "code"} – bundle_obj = Schlüsselbund wie in der .json-Datei"""
    now = time.time() if now is None else now
    minutes = max(1, min(MAX_MIN, minutes))
    qid, exp = secrets.token_hex(12), int(now + minutes * 60)
    code = code or new_code()                       # (Grok A8) nie ohne Code – sonst stünde der Schlüsselbund lesbar da
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(24)
    k2, k1 = _keys(code, salt)
    aad = f"Tropfen/qr2|{qid}|{exp}".encode()
    inner = S1Daten(k1, b"Tropfen/qr2").verschluesseln(zlib.compress(canon(bundle_obj), 9), nonce)     # S1
    ct = _xenc(inner, aad, nonce, k2)                                                                 # S2
    body = {"v": 2, "id": qid, "exp": exp, "s": _b64u(salt), "n": _b64u(nonce), "c": _b64u(ct)}
    return {"text": URL_PREFIX + _b64u(zlib.compress(canon(body), 9)), "id": qid, "exp": exp, "code": code}


def looks_like(text: str) -> bool:
    return isinstance(text, str) and (MARK in text or text.strip().lower().startswith("tropfen-qr1:"))


def peek(text: str) -> dict:
    """Kopf lesen (ohne Code): {"id", "exp", "needs_code"}"""
    t = (text or "").strip()
    if MARK in t: t = t.split(MARK, 1)[1]
    elif t.lower().startswith("tropfen-qr1:"): t = t.split(":", 1)[1]
    else: raise QRError("Das ist kein Tropfen-QR.")
    t = t.split("&", 1)[0]
    try:
        raw = _unb64u(t)
        if len(raw) > 64 << 10: raise ValueError
        d = zlib.decompressobj(); body = json.loads(d.decompress(raw, 256 << 10).decode("utf-8"))
        if d.unconsumed_tail: raise ValueError
    except Exception:
        raise QRError("Tropfen-QR beschädigt oder unvollständig.") from None
    if isinstance(body, dict) and body.get("v") == 1:
        raise QRError("Dieser QR kommt von einer älteren Tropfen-Version – beim Absender Tropfen aktualisieren und "
                      "einen neuen QR zeigen lassen.")
    if not isinstance(body, dict) or body.get("v") != 2 or not isinstance(body.get("id"), str) \
            or not isinstance(body.get("exp"), int) or not all(isinstance(body.get(k), str) for k in ("s", "n", "c")):
        raise QRError("Tropfen-QR: unbekannte Version – Tropfen aktualisieren.")
    return {"id": body["id"], "exp": body["exp"], "needs_code": True, "_body": body}


def open_qr(text: str, code: str = None, used=(), now: float = None) -> dict:
    """-> Schlüsselbund-Objekt. Fehlerarten: code (Code nötig/falsch), expired, used, qr"""
    h = peek(text); body = h["_body"]
    now = time.time() if now is None else now
    if h["id"] in set(used): raise QRError(SCHON_BENUTZT, "used")
    if now > h["exp"]: raise QRError("Dieser QR ist abgelaufen – bitte beim Absender einen neuen zeigen lassen.", "expired")
    if not code: raise QRError("Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.", "code")
    try:
        aad = f"Tropfen/qr2|{body['id']}|{body['exp']}".encode()
        salt, nonce = _unb64u(body["s"]), _unb64u(body["n"])
        k2, k1 = _keys(code, salt)
        pt = _xdec(_unb64u(body["c"]), aad, nonce, k2)                                         # S2
        if pt is not None:
            pt = S1Daten(k1, b"Tropfen/qr2").entschluesseln(pt, nonce)                          # S1
    except QRError:
        raise
    except Exception:
        pt = None
    if pt is None: raise QRError("Code falsch (oder der QR wurde verändert).", "code")
    try:
        d = zlib.decompressobj(); b = json.loads(d.decompress(pt, 256 << 10).decode("utf-8"))
        if d.unconsumed_tail: raise ValueError
    except Exception:
        raise QRError("Tropfen-QR: Inhalt ungültig.") from None
    if not isinstance(b, dict): raise QRError("Tropfen-QR: Inhalt ungültig.")
    return b


# ---------- „schon benutzt“ je Gerät ----------
def _used_path():
    from tropfen.data.config import config_dir
    return os.path.join(config_dir(), USED_FILE)


def load_used() -> list:
    try:
        with open(_used_path(), encoding="utf-8") as f: v = json.load(f)
        return [x for x in v if isinstance(x, str)][-500:] if isinstance(v, list) else []
    except Exception:
        return []


SCHON_BENUTZT = "Dieser QR wurde auf diesem Gerät schon benutzt (jeder Einmal-QR gilt nur einmal)."


def mark_used(qid: str):
    """Vermerken, dass dieser QR hier benutzt wurde. (Grok C-22) Geht das nicht, wirft es QRError – dann darf der
       Schlüsselbund NICHT übernommen werden (sonst ginge derselbe Einmal-QR zweimal). Auch, wenn ihn inzwischen ein
       zweites Tropfen-Fenster benutzt hat: Gelesen wird hier noch einmal, direkt vor dem Vermerken."""
    lst = load_used(); p = _used_path()
    if qid in lst: raise QRError(SCHON_BENUTZT, "used")
    lst.append(qid)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(lst[-500:], f)
        geduldig(os.replace, tmp, p)
    except (OSError, ValueError) as e:
        raise QRError(f"Der Einmal-QR konnte nicht als benutzt vermerkt werden ({getattr(e, 'strerror', None) or e}) – "
                      "aus Sicherheit nicht übernommen.", "used") from None
    if qid not in load_used():
        raise QRError("Der Einmal-QR konnte nicht als benutzt vermerkt werden – aus Sicherheit nicht übernommen.", "used")
