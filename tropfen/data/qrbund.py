"""Einmal-QR mit Schlüsselbund (Punkt 34): ein ruhender (nicht animierter) QR-Code, der einen Schlüsselbund enthält,
nur kurz gültig ist (Standard 15 Minuten) und auf jedem Gerät nur EINMAL angenommen wird. Optional zusätzlich mit
einem Code geschützt (8 Zeichen, wird mündlich weitergegeben) – dann nützt ein abfotografierter QR allein nichts.

Inhalt (gleich in App, Plugin, Web): Link  https://chaosmax4-hash.github.io/tropfen/#qr1=<B64URL>
  B64URL = base64url(zlib(canon({"v":1,"id":hex24,"exp":Unix-Sekunden,"b":<Schlüsselbund-JSON-Objekt>})))
  mit Code: canon({"v":1,"id","exp","s":B64(salt16),"n":B64(nonce24),"c":B64(ct)})
            ct = XChaCha20-Poly1305(Argon2id(Code, salt, t3, m64MiB, p1), nonce, aad "Tropfen/qr1|"+id+"|"+exp)(zlib(canon(b)))
Eine Handy-Kamera öffnet den Link in Tropfen Web (der Teil nach # geht nie an einen Server); in der App und im
Plugin den Text einfügen. Grenzen: „einmal“ gilt je Gerät (ein QR-Code ist kopierbar) – deshalb kurze Gültigkeit."""
import base64, json, os, secrets, time, unicodedata, zlib

from tropfen.core.backends import _argon2id_raw, _xdec, _xenc

URL_PREFIX = "https://chaosmax4-hash.github.io/tropfen/#qr1="
MARK = "#qr1="
CODE_ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"            # ohne 0/O/1/I – gut vorzulesen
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
    c = "".join(secrets.choice(CODE_ALPHA) for _ in range(8))
    return c[:4] + "-" + c[4:]


def norm_code(code: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKC", code or "").upper() if ch.isalnum())


def _key(code: str, salt: bytes) -> bytes:
    c = norm_code(code)
    if len(c) < 6: raise QRError("Bitte den Code zum QR eingeben (8 Zeichen).", "code")
    return _argon2id_raw(c.encode("ascii", "ignore"), salt, *KDF, 32)


def make(bundle_obj: dict, minutes: float = 15, code: str = None, now: float = None) -> dict:
    """-> {"text": Link, "id", "exp", "code"} – bundle_obj = Schlüsselbund wie in der .json-Datei"""
    now = time.time() if now is None else now
    minutes = max(1, min(MAX_MIN, minutes))
    qid, exp = secrets.token_hex(12), int(now + minutes * 60)
    if code:
        salt, nonce = secrets.token_bytes(16), secrets.token_bytes(24)
        aad = f"Tropfen/qr1|{qid}|{exp}".encode()
        ct = _xenc(zlib.compress(canon(bundle_obj), 9), aad, nonce, _key(code, salt))
        body = {"v": 1, "id": qid, "exp": exp, "s": _b64u(salt), "n": _b64u(nonce), "c": _b64u(ct)}
    else:
        body = {"v": 1, "id": qid, "exp": exp, "b": bundle_obj}
    return {"text": URL_PREFIX + _b64u(zlib.compress(canon(body), 9)), "id": qid, "exp": exp, "code": code or ""}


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
    if not isinstance(body, dict) or body.get("v") != 1 or not isinstance(body.get("id"), str) or not isinstance(body.get("exp"), int):
        raise QRError("Tropfen-QR: unbekannte Version – Tropfen aktualisieren.")
    return {"id": body["id"], "exp": body["exp"], "needs_code": "c" in body, "_body": body}


def open_qr(text: str, code: str = None, used=(), now: float = None) -> dict:
    """-> Schlüsselbund-Objekt. Fehlerarten: code (Code nötig/falsch), expired, used, qr"""
    h = peek(text); body = h["_body"]
    now = time.time() if now is None else now
    if h["id"] in set(used): raise QRError("Dieser QR wurde auf diesem Gerät schon benutzt (jeder Einmal-QR gilt nur einmal).", "used")
    if now > h["exp"]: raise QRError("Dieser QR ist abgelaufen – bitte beim Absender einen neuen zeigen lassen.", "expired")
    if h["needs_code"]:
        if not code: raise QRError("Dieser QR ist mit einem Code geschützt – bitte den Code eingeben.", "code")
        try:
            aad = f"Tropfen/qr1|{body['id']}|{body['exp']}".encode()
            pt = _xdec(_unb64u(body["c"]), aad, _unb64u(body["n"]), _key(code, _unb64u(body["s"])))
        except QRError:
            raise
        except Exception:
            pt = None
        if pt is None: raise QRError("Code falsch (oder der QR wurde verändert).", "code")
        try: b = json.loads(zlib.decompress(pt).decode("utf-8"))
        except Exception: raise QRError("Tropfen-QR: Inhalt ungültig.") from None
    else:
        b = body.get("b")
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


def mark_used(qid: str):
    lst = [x for x in load_used() if x != qid] + [qid]
    p = _used_path(); os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(lst[-500:], f)
    os.replace(tmp, p)
