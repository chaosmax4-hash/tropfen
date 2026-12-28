"""Daten-Schicht (3.9): Geräte-Sync der gespeicherten Schlüsselbunde (PC ⇄ Handy ⇄ Discord-Plugin ⇄ Web).

   Alle Geräte teilen EINEN verschlüsselten „Tresor“ (Datei „tropfen-sync.trps“). Er liegt dort, wo du willst:
     • in einem Ordner, den ein Cloud-Dienst abgleicht (OneDrive, Dropbox, Google Drive, Nextcloud, USB-Stick …),
     • in einem privaten GitHub-Gist oder einem privaten GitHub-Repository,
     • auf einem eigenen kleinen Sync-Server (tools/sync_server.py),
     • oder er wird direkt von Gerät zu Gerät übergeben (Datei, Live-Link, Einmal-QR).
   Der Ablageort sieht NUR verschlüsselte Daten: Argon2id(Sync-Passwort) → S1 (das echte, für Daten) → XChaCha20-Poly1305.

   Format (JSON, eine Zeile):
     {"format":"tropfen-sync","v":2,"kdf":"argon2id","t":3,"m":262144,"p":1,"salt":B64,"nonce":B64,"ct":B64}
     (3.9.7: 256 MiB statt 64; gelesen werden nur Werte bis t 6, m 512 MiB, p 4 und t*m bis 3 x 256 MiB)
     K = Argon2id(NFKC(Passwort), salt, t, m KiB, p, 32 Byte);  k2 = HKDF(K, salt, "Tropfen/sync2/S2"),
     k1 = HKDF(K, salt, "Tropfen/sync2/S1")
     ct = XChaCha20-Poly1305(k2, nonce, S1-Daten(k1)(zlib(Inhalt), Abschnitt = nonce), AAD = kanonisches JSON der
          Kopffelder ohne nonce/ct)  – wie überall zuerst S1, dann S2 (seit 22.12.; Version 1 ohne S1 wird noch gelesen)
     Inhalt = {"items": {ID: {"k":"bund","name":…,"bund":{Schlüsselbund-JSON},"t":ms,"dev":Gerät,"del":false}}}
              dazu {"k":"unterschrift","name":…,"wert":{"geheim","seit"} oder {"pk","verglichen"},"t","dev","del"} – data/signaturen.py
   Zusammenführen: je Eintrag gewinnt die jüngere Änderung (t, bei Gleichstand die größere Geräte-ID) – auch
   Löschungen („del“: true) wandern so mit. Dasselbe Verfahren steckt im Discord-Plugin (src/sync.js)."""
import base64, hashlib, json, os, re, secrets, time, unicodedata, urllib.error, urllib.request, zlib
from typing import Callable, List

from tropfen import resources
from tropfen.core.backends import _argon2id_raw, _xdec, _xenc
from tropfen.core.primitives import hkdf_sha512
from tropfen.core.s1daten import S1Daten
from tropfen.data import kontakte, papierkorb, protokoll, signaturen, tresor
from tropfen.data.bundle import bundle_parse, bundle_to_json
from tropfen.data.fileio import same_file, write_private_file
from tropfen.errors import klartext
from tropfen.i18n import t as _t

FORMAT, VERSION = "tropfen-sync", 2                     # 2 = S1 → S2 (22.12.); 1 (ohne S1) nur noch lesen
KDF_T, KDF_M, KDF_P = 3, 256 * 1024, 1                 # (3.9.7) 256 MiB (vorher 64): alte Tresore öffnen weiter und
                                                        # bekommen beim nächsten Speichern die neuen Werte
# (3.9.7) Obergrenzen für die Werte AUS der Datei, geprüft VOR der Schlüsselableitung: eine manipulierte Tresor-Datei kann ein
# Handy nicht mehr mit 1 GiB und 10 Durchgängen lahmlegen. Mehr Arbeit als unser eigener Standard (3 x 256 MiB) gibt es nie.
KDF_MAX_T, KDF_MAX_M, KDF_MAX_P, KDF_MAX_ARBEIT = 6, 512 * 1024, 4, 3 * 256 * 1024
MIN_SYNC_BITS = 50                                      # (3.9.7) neue Tresore nur mit starkem Sync-Passwort
MAX_BLOB = 8 << 20
FILE_NAME = "tropfen-sync.trps"
STATE_NAME = "sync.json"
SKIP_FIELDS = {"erstellt", "pruefsumme", "herkunft", "name"}


class SyncError(Exception):
    pass


# ---------------------------------------------------------------- Tresor ver-/entschlüsseln
def _b64(b: bytes) -> str: return base64.b64encode(b).decode("ascii")


def _unb64(s, n=None) -> bytes:
    try:
        b = base64.b64decode(s, validate=True)
    except Exception:
        raise SyncError("Sync-Datei beschädigt (Base64).") from None
    if n is not None and len(b) != n: raise SyncError("Sync-Datei beschädigt (Länge).")
    return b


def canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def check_new_password(password: str) -> None:
    """(3.9.7) Ein NEUER Tresor (am Ablageort liegt noch keiner, oder Export) braucht ein starkes Sync-Passwort: Er enthält
       alle Schlüsselbunde und liegt oft in einer Cloud, wo jemand in Ruhe raten kann. Bestehende Tresore gehen weiter."""
    from tropfen.core.staerke import schaetzen
    bits = schaetzen(password or "")
    if bits < MIN_SYNC_BITS:
        raise SyncError(f"Sync-Passwort zu schwach (geschätzt {int(bits)} Bit). Für einen neuen Tresor braucht es mindestens "
                        f"{MIN_SYNC_BITS} Bit – z. B. 5 zufällige Wörter oder 14 zufällige Zeichen.")


def _key(password: str, salt: bytes, t: int, m: int, p: int) -> bytes:
    if not password: raise SyncError("Bitte ein Sync-Passwort angeben (auf allen Geräten dasselbe).")
    return _argon2id_raw(unicodedata.normalize("NFKC", password).encode("utf-8"), salt, t, m, p, 32)


def _keys2(password: str, salt: bytes, t: int, m: int, p: int):
    """Version 2: (k2 für S2, k1 für S1) aus EINER Argon2id-Ableitung."""
    k = _key(password, salt, t, m, p)
    return hkdf_sha512(k, salt, b"Tropfen/sync2/S2", 32), hkdf_sha512(k, salt, b"Tropfen/sync2/S1", 32)


def seal(state: dict, password: str, *, salt: bytes = None, nonce: bytes = None,
         t: int = KDF_T, m: int = KDF_M, p: int = KDF_P) -> bytes:
    salt = salt or secrets.token_bytes(16)
    nonce = nonce or secrets.token_bytes(24)
    head = {"format": FORMAT, "v": VERSION, "kdf": "argon2id", "t": t, "m": m, "p": p, "salt": _b64(salt)}
    k2, k1 = _keys2(password, salt, t, m, p)
    inner = S1Daten(k1, b"Tropfen/sync2").verschluesseln(zlib.compress(canon(state), 9), nonce)       # S1
    ct = _xenc(inner, canon(head), nonce, k2)                                                         # S2
    return canon(dict(head, nonce=_b64(nonce), ct=_b64(ct))) + b"\n"


def unseal(blob: bytes, password: str) -> dict:
    if len(blob) > MAX_BLOB: raise SyncError("Sync-Datei ist zu groß.")
    try:
        o = json.loads(blob.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        raise SyncError("Das ist keine Tropfen-Sync-Datei.") from None
    if not isinstance(o, dict) or o.get("format") != FORMAT: raise SyncError("Das ist keine Tropfen-Sync-Datei.")
    if o.get("v") not in (1, VERSION) or o.get("kdf") != "argon2id":
        raise SyncError(f"Sync-Datei-Version {o.get('v')!r} wird nicht unterstützt – Tropfen aktualisieren.")
    t, m, p = o.get("t"), o.get("m"), o.get("p")
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in (t, m, p)) \
            or not (1 <= t <= KDF_MAX_T and 8192 <= m <= KDF_MAX_M and 1 <= p <= KDF_MAX_P and t * m <= KDF_MAX_ARBEIT):
        raise SyncError("Sync-Datei: ungültige Schlüssel-Parameter.")
    head = {k: o[k] for k in ("format", "v", "kdf", "t", "m", "p", "salt")}
    salt, nonce, ct = _unb64(o.get("salt"), 16), _unb64(o.get("nonce"), 24), _unb64(o.get("ct"))
    try:
        if o["v"] == 1:                                   # alt: nur S2
            raw = _xdec(ct, canon(head), nonce, _key(password, salt, t, m, p))
        else:                                             # S2, dann S1
            k2, k1 = _keys2(password, salt, t, m, p)
            raw = _xdec(ct, canon(head), nonce, k2)
            if raw is not None:
                raw = S1Daten(k1, b"Tropfen/sync2").entschluesseln(raw, nonce)
    except SyncError:
        raise
    except Exception:
        raw = None
    if raw is None: raise SyncError("Falsches Sync-Passwort (oder die Sync-Datei wurde verändert).")
    try:
        state = json.loads(resources.entpacken(raw, 8 * MAX_BLOB).decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise SyncError("Sync-Inhalt beschädigt.") from None
    return check_state(state)


# ---------------------------------------------------------------- Inhalt
T_MAX = 253402300799999                                  # 9999-12-31 23:59:59.999 UTC in ms (in JS noch genau)


def empty() -> dict: return {"items": {}}


def item_id(name: str) -> str:
    return "bund:" + hashlib.sha256(kontakte.clean_name(name).lower().encode("utf-8")).hexdigest()[:16]    # .lower() wie JS toLowerCase


def content_hash(bund: dict) -> str:
    return hashlib.sha256(canon({k: v for k, v in bund.items() if k not in SKIP_FIELDS})).hexdigest()[:16]


U_ICH = "unterschrift:ich"


def _u_id(pk: str) -> str: return "unterschrift:" + hashlib.sha256(pk.encode("ascii")).hexdigest()[:16]


def _u_wert(iid: str, name: str, w):
    """Geprüfter Wert eines Unterschrift-Eintrags – None, wenn er keinen Sinn ergibt."""
    try:
        if iid == U_ICH:
            if len(base64.b64decode(w["geheim"], validate=True)) != 32 or type(w["seit"]) is not int or not 0 <= w["seit"] <= T_MAX: return None
            return {"geheim": w["geheim"], "seit": w["seit"]}
        if not re.fullmatch(r"[0-9a-f]{64}", w["pk"]) or _u_id(w["pk"]) != iid or kontakte.clean_name(name) != name or type(w["verglichen"]) is not bool: return None
        return {"pk": w["pk"], "verglichen": w["verglichen"]}
    except (KeyError, TypeError, ValueError): return None


def _u_eintraege(folder) -> dict:
    """{ID: {"name","wert"}} der Unterschriften dieses Geräts. ValueError, wenn die Datei unlesbar ist – dann gilt nichts davon als gelöscht."""
    d = signaturen.laden(folder)
    aus = {_u_id(pk): {"name": x["name"], "wert": {"pk": pk, "verglichen": x["verglichen"]}} for pk, x in d["bekannt"].items()}
    if d["ich"]: aus[U_ICH] = {"name": "ich", "wert": {"geheim": _b64(d["ich"]["geheim"]), "seit": d["ich"]["seit"]}}
    return aus


def _u_anwenden(state: dict, dev: dict, folder) -> None:
    neu = {iid: it for iid, it in state["items"].items() if it["k"] == "unterschrift"}
    if not neu: return
    try: d = signaturen.laden(folder)
    except tresor.TresorZu: raise
    except (OSError, ValueError): return                  # unlesbar: nichts überschreiben
    vorher = json.dumps(d, default=_b64, sort_keys=True)
    for iid, it in neu.items():
        if iid == U_ICH: d["ich"] = None if it["del"] else {"geheim": _unb64(it["wert"]["geheim"], 32), "seit": it["wert"]["seit"]}
        elif it["del"]: d["bekannt"] = {pk: x for pk, x in d["bekannt"].items() if _u_id(pk) != iid}
        else: d["bekannt"][it["wert"]["pk"]] = {"name": it["name"], "verglichen": it["wert"]["verglichen"]}
        dev["known"][iid] = {"t": it["t"], "dev": it["dev"], "h": None if it["del"] else _u_hash(it), "name": it["name"], "del": bool(it["del"])}
    if json.dumps(d, default=_b64, sort_keys=True) != vorher: signaturen.speichern(d, folder)


def _u_hash(it: dict) -> str: return hashlib.sha256(canon({"name": it["name"], "wert": it["wert"]})).hexdigest()[:16]


def check_state(state) -> dict:
    if not isinstance(state, dict) or not isinstance(state.get("items"), dict): raise SyncError("Sync-Inhalt ungültig.")
    out = {}
    for iid, it in state["items"].items():
        if not (isinstance(iid, str) and isinstance(it, dict) and it.get("k") in ("bund", "unterschrift")): continue      # unbekannt: weglassen
        if (it["k"] == "unterschrift") != iid.startswith("unterschrift:"): continue
        t = it.get("t")                                   # (C-30) ganze Zahl (nicht true/false – wie JS), Jahr 1970 … 9999
        if not (isinstance(t, int) and not isinstance(t, bool) and 0 <= t <= T_MAX): continue
        if not (isinstance(it.get("dev"), str) and isinstance(it.get("name"), str)): continue
        if it.get("del") is True:
            out[iid] = {"k": it["k"], "name": it["name"], "t": it["t"], "dev": it["dev"], "del": True}
            continue
        if it["k"] == "unterschrift":
            w = _u_wert(iid, it["name"], it.get("wert"))
            if w: out[iid] = {"k": "unterschrift", "name": it["name"], "wert": w, "t": it["t"], "dev": it["dev"], "del": False}
            continue
        try:
            bundle_parse(it.get("bund"))
        except (ValueError, TypeError):
            continue
        out[iid] = {"k": "bund", "name": it["name"], "bund": it["bund"], "t": it["t"], "dev": it["dev"], "del": False}
    return {"items": out}


def _newer(a: dict, b: dict) -> bool:
    return (a["t"], a["dev"]) > (b["t"], b["dev"])


def merge(*states: dict) -> dict:
    """Je Eintrag gewinnt die jüngste Änderung – Reihenfolge der Zustände egal (kommutativ, idempotent).
       Falsche Uhren: siehe _zeit_nach – eine Änderung ist immer jünger als die Fassung, die das Gerät vorher kannte."""
    out = {}
    for st in states:
        for iid, it in st["items"].items():
            if iid not in out or _newer(it, out[iid]): out[iid] = it
    return {"items": out}


def konflikte(local: dict, remote: list, dev: dict) -> list:
    """(3.9.7) Schlüsselbunde, die seit dem letzten Abgleich hier UND auf einem anderen Gerät geändert wurden: [(Name, unterlegene fremde Fassung
       oder None, wenn die hiesige unterliegt)]. merge nimmt die jüngere; die andere soll aber nicht still verschwinden."""
    aus = []
    for iid, hier in local["items"].items():
        if hier["k"] != "bund" or hier["del"]: continue
        k = dev["known"].get(iid)
        if k and hier["t"] == k.get("t") and hier["dev"] == k.get("dev"): continue         # hier nichts geändert
        dort = None
        for st in remote:
            it = st["items"].get(iid)
            if it and not it["del"] and not (k and it["t"] == k.get("t") and it["dev"] == k.get("dev")) and (dort is None or _newer(it, dort)): dort = it
        if dort is None or content_hash(dort["bund"]) == content_hash(hier["bund"]): continue
        aus.append((hier["name"], None if not _newer(hier, dort) else dict(dort["bund"], name=dort["name"])))
    return aus


def _zeit_nach(now: int, k) -> int:
    """(3.9.7, Grok C-30) Zeit für eine eigene Änderung (oder Löschung) eines Eintrags, dessen zuletzt abgeglichene
       Fassung k war: mindestens k.t + 1 („hybride Uhr“). Sonst gewann ein Gerät mit vorgehender Uhr (z. B. Jahr 2099)
       JEDEN Abgleich, auch gegen Änderungen, die andere NACH dem Lesen seiner Fassung machten – und ein Gerät mit
       nachgehender Uhr verlor mit seinen eigenen neuen Änderungen. Eine feste Grenze („jetzt + 1 Tag“) hilft dagegen
       nicht: das Gerät mit der falschen Uhr schickt seine alte Zeit immer wieder, und jede Grenze rückt mit der Uhr
       des Empfängers mit – die alte Fassung läge immer „morgen“. Gleichzeitige Änderungen ohne Abgleich dazwischen
       entscheidet weiter die Zeit (das geht nicht anders)."""
    t = now
    if k and isinstance(k.get("t"), int) and not isinstance(k.get("t"), bool): t = max(t, k["t"] + 1)
    return min(t, T_MAX)


# ---------------------------------------------------------------- Gerätezustand (was wurde zuletzt abgeglichen?)
def state_path(folder: str = None) -> str:
    return os.path.join(os.path.dirname(kontakte.store_dir(folder)), STATE_NAME)


def load_device(folder: str = None) -> dict:
    p = tresor.vorhanden(state_path(folder))              # im Tresor verschlüsselt (kann Token und Passwort enthalten)
    try:
        d = json.loads(tresor.lesen(p, "sync", os.path.dirname(p)).decode("utf-8")) if p else {}
        if not isinstance(d, dict): raise ValueError
    except tresor.TresorZu:
        raise                                             # gesperrt ist nicht „leer“: sonst entstünde ein neues Gerät
    except (OSError, ValueError):
        d = {}
    if not (isinstance(d.get("dev"), str) and re.fullmatch(r"[0-9a-f]{16}", d["dev"])): d["dev"] = secrets.token_hex(8)
    if not isinstance(d.get("known"), dict): d["known"] = {}
    if not isinstance(d.get("ziele"), dict): d["ziele"] = {}
    return d


def save_device(d: dict, folder: str = None) -> None:
    p = state_path(folder)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tresor.schreiben(p, (json.dumps(d, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), "sync", os.path.dirname(p))


def _now_ms() -> int: return int(time.time() * 1000)


def local_state(dev: dict, folder: str = None, now: int = None) -> dict:
    """Die Schlüsselbunde dieses Geräts als Sync-Zustand. Geändert oder neu seit dem letzten Abgleich = Zeit jetzt;
       seit dem letzten Abgleich gelöscht = Löschvermerk."""
    if tresor.zustand(os.path.dirname(kontakte.store_dir(folder))) == "zu": raise tresor.TresorZu()     # nichts als gelöscht melden
    now = now or _now_ms()
    items, seen = {}, set()
    # (3.9.7) Dateien, die da sind, aber gerade nicht lesbar (beschädigt, von Hand verändert, strengere Prüfung): NIE als
    # „gelöscht“ melden – sonst löschte der Abgleich diesen Schlüsselbund auf allen anderen Geräten.
    kaputt = set()
    for _fn, _grund, nm in kontakte.kaputte(folder):
        try: kaputt.add(item_id(nm))
        except ValueError: pass
    for name, _fp, path in kontakte.list_all(folder):
        try:
            obj = json.loads(kontakte.text_lesen(path))
            bundle_parse(obj)
        except (OSError, ValueError, TypeError):
            continue
        obj = dict(obj, name=name)
        iid, h = item_id(name), content_hash(obj)
        seen.add(iid)
        k = dev["known"].get(iid)
        if k and k.get("h") == h and not k.get("del"):
            items[iid] = {"k": "bund", "name": name, "bund": obj, "t": k["t"], "dev": k["dev"], "del": False}
        else:
            items[iid] = {"k": "bund", "name": name, "bund": obj, "t": _zeit_nach(now, k), "dev": dev["dev"], "del": False}
    try: unter = _u_eintraege(folder)
    except tresor.TresorZu: raise
    except (OSError, ValueError): unter = None            # unlesbar: weder melden noch als gelöscht melden
    for iid, x in (unter or {}).items():
        k = dev["known"].get(iid)
        gleich = k and not k.get("del") and k.get("h") == _u_hash(x)
        items[iid] = dict({"k": "unterschrift", **x}, t=k["t"] if gleich else _zeit_nach(now, k), dev=k["dev"] if gleich else dev["dev"], **{"del": False})
        seen.add(iid)
    for iid, k in dev["known"].items():
        if iid in seen: continue
        if iid.startswith("unterschrift:"):
            if unter is None: continue
            items[iid] = {"k": "unterschrift", "name": k.get("name", "?"), "t": k["t"] if k.get("del") else _zeit_nach(now, k), "dev": k["dev"] if k.get("del") else dev["dev"], "del": True}
            continue
        if k.get("del"):
            items[iid] = {"k": "bund", "name": k.get("name", "?"), "t": k["t"], "dev": k["dev"], "del": True}
        elif iid in kaputt or _datei_da(k.get("name"), folder):
            continue                                      # Datei da, aber nicht lesbar: nicht löschen (s. o.)
        else:
            items[iid] = {"k": "bund", "name": k.get("name", "?"), "t": _zeit_nach(now, k), "dev": dev["dev"], "del": True}
    return {"items": items}


def _datei_da(name, folder) -> bool:
    try:
        n = kontakte.clean_name(name)
        return os.path.exists(kontakte._file_for(n, folder)) or os.path.exists(kontakte.datei_klar(n, folder))
    except (ValueError, TypeError, AttributeError):
        return False


def apply_state(state: dict, dev: dict, folder: str = None) -> dict:
    """Zusammengeführten Zustand auf dieses Gerät schreiben. Was dabei gelöscht oder ersetzt wird, kommt hier in den Papierkorb.
       Rückgabe: {"neu": n, "geaendert": n, "geloescht": n}."""
    have = {item_id(n): (n, p) for n, _fp, p in kontakte.list_all(folder)}
    stats = {"neu": 0, "geaendert": 0, "geloescht": 0}
    _u_anwenden(state, dev, folder)
    for iid, it in state["items"].items():
        if it["k"] != "bund": continue
        cur = have.get(iid)
        if it["del"]:
            if cur:
                kontakte.delete(cur[0], folder, "sync"); stats["geloescht"] += 1
        else:
            obj = dict(it["bund"], name=kontakte.clean_name(it["name"]))
            h = content_hash(obj)
            if cur:
                try: old = dict(json.loads(kontakte.text_lesen(cur[1])), name=cur[0])
                except (OSError, ValueError): old = None
                if old is not None and content_hash(old) == h:
                    if cur[0] == obj["name"]:
                        dev["known"][iid] = {"t": it["t"], "dev": it["dev"], "h": h, "name": it["name"]}
                        continue
                elif old is not None: papierkorb.hinein(old, "sync-ersetzt", folder)
            body = {k: v for k, v in obj.items() if k != "pruefsumme"}
            p = kontakte._file_for(obj["name"], folder)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if not cur and os.path.exists(p):              # (3.9.7) nicht lesbare eigene Datei: aufheben, nicht überschreiben
                stats["gesichert"] = stats.get("gesichert", 0) + 1
                os.replace(p, p + time.strftime(".beschaedigt-%Y%m%d-%H%M%S-") + secrets.token_hex(2))
            p = kontakte.schreiben(p, bundle_to_json(body))
            if cur and os.path.exists(cur[1]) and not same_file(cur[1], p): resources.geduldig(os.remove, cur[1])     # lag unter einem anderen Dateinamen
            stats["geaendert" if cur else "neu"] += 1
            h = content_hash(dict(body))
        dev["known"][iid] = {"t": it["t"], "dev": it["dev"], "h": None if it["del"] else h, "name": it["name"],
                             "del": bool(it["del"])}
    return stats


# ---------------------------------------------------------------- Ablageorte (Transporte)
class FolderTarget:
    """Ordner, den ein Cloud-Programm abgleicht. Liest auch Konfliktkopien („tropfen-sync (1).trps“,
       „tropfen-sync-PC.trps“ …) und räumt sie nach erfolgreichem Zusammenführen weg."""
    kind = "ordner"

    def __init__(self, folder: str):
        self.folder = os.path.abspath(os.path.expanduser(folder))

    def read(self) -> List[bytes]:
        out, self._extra = [], []
        try:
            names = os.listdir(self.folder)
        except OSError:
            raise SyncError(f"Sync-Ordner nicht erreichbar: {self.folder}") from None
        for fn in sorted(names):
            if fn.lower().startswith("tropfen-sync") and fn.lower().endswith(".trps"):
                p = os.path.join(self.folder, fn)
                with open(p, "rb") as f: b = f.read(MAX_BLOB + 1)
                if len(b) > MAX_BLOB: continue
                out.append(b)
                if fn != FILE_NAME: self._extra.append(p)
        return out

    def write(self, blob: bytes) -> None:
        write_private_file(os.path.join(self.folder, FILE_NAME), blob)
        for p in getattr(self, "_extra", []):
            try: os.remove(p)
            except OSError: pass


def _http(method: str, url: str, headers: dict, body: bytes = None, timeout: float = 30):
    req = urllib.request.Request(url, data=body, method=method, headers=dict({"User-Agent": "Tropfen-Sync"}, **headers))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read(MAX_BLOB + 1)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read(MAX_BLOB + 1)
    except (urllib.error.URLError, OSError) as e:
        raise SyncError(f"{url.split('/')[2] if '//' in url else url}: {_t(klartext(e))}") from None


class GistTarget:
    """Privater („secret“) GitHub-Gist. Braucht ein GitHub-Token mit Recht „gist“. Ohne gist_id wird einer angelegt."""
    kind = "gist"
    API = "https://api.github.com"

    def __init__(self, token: str, gist_id: str = ""):
        self.token, self.gist_id = token.strip(), (gist_id or "").strip()

    def _h(self):
        return {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28"}

    def read(self) -> List[bytes]:
        if not self.gist_id: return []
        st, _h, body = _http("GET", f"{self.API}/gists/{self.gist_id}", self._h())
        if st == 404: return []
        if st != 200: raise SyncError(f"GitHub-Gist: Fehler {st} (Token/Gist-ID prüfen).")
        f = json.loads(body).get("files", {}).get(FILE_NAME)
        if not f: return []
        if f.get("truncated"):
            st, _h, raw = _http("GET", f["raw_url"], {"Authorization": f"Bearer {self.token}"})
            return [raw] if st == 200 else []
        return [f["content"].encode("utf-8")]

    def write(self, blob: bytes) -> None:
        payload = {"files": {FILE_NAME: {"content": blob.decode("utf-8")}}}
        if self.gist_id:
            st, _h, body = _http("PATCH", f"{self.API}/gists/{self.gist_id}", dict(self._h(), **{"Content-Type": "application/json"}),
                                 json.dumps(payload).encode())
        else:
            payload.update(description="Tropfen-Sync (verschlüsselt)", public=False)
            st, _h, body = _http("POST", f"{self.API}/gists", dict(self._h(), **{"Content-Type": "application/json"}),
                                 json.dumps(payload).encode())
            if st == 201: self.gist_id = json.loads(body)["id"]
        if st not in (200, 201): raise SyncError(f"GitHub-Gist: Speichern fehlgeschlagen ({st}).")


class RepoTarget:
    """Datei in einem (privaten) GitHub-Repository – Token mit Recht „contents: write“ auf dieses Repo."""
    kind = "repo"
    API = "https://api.github.com"

    def __init__(self, token: str, repo: str, path: str = FILE_NAME, branch: str = ""):
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo or ""): raise SyncError("Repository bitte als „besitzer/name“ angeben.")
        self.token, self.repo, self.path, self.branch, self.sha = token.strip(), repo, path.strip("/"), branch, None

    def _h(self):
        return {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28"}

    def read(self) -> List[bytes]:
        q = f"?ref={self.branch}" if self.branch else ""
        st, _h, body = _http("GET", f"{self.API}/repos/{self.repo}/contents/{self.path}{q}", self._h())
        if st == 404: self.sha = None; return []
        if st != 200: raise SyncError(f"GitHub-Repository: Fehler {st} (Token/Name prüfen).")
        o = json.loads(body); self.sha = o.get("sha")
        return [base64.b64decode(o.get("content", ""))]

    def write(self, blob: bytes) -> None:
        payload = {"message": "Tropfen-Sync", "content": _b64(blob)}
        if self.sha: payload["sha"] = self.sha
        if self.branch: payload["branch"] = self.branch
        st, _h, body = _http("PUT", f"{self.API}/repos/{self.repo}/contents/{self.path}",
                             dict(self._h(), **{"Content-Type": "application/json"}), json.dumps(payload).encode())
        if st == 409: raise ConflictError()
        if st not in (200, 201): raise SyncError(f"GitHub-Repository: Speichern fehlgeschlagen ({st}).")
        self.sha = json.loads(body).get("content", {}).get("sha")


class ConflictError(SyncError):
    def __init__(self): super().__init__("Ein anderes Gerät hat gleichzeitig gespeichert – bitte erneut abgleichen.")


class ServerTarget:
    """Eigener Sync-Server (tools/sync_server.py oder jeder Server mit GET/PUT + ETag/If-Match)."""
    kind = "server"

    def __init__(self, url: str, token: str = ""):
        if not re.match(r"https?://", url or ""): raise SyncError("Server-Adresse muss mit http:// oder https:// beginnen.")
        self.url, self.token, self.etag = url, token.strip(), None

    def _h(self):
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def read(self) -> List[bytes]:
        st, h, body = _http("GET", self.url, self._h())
        if st == 404: self.etag = "*new"; return []
        if st != 200: raise SyncError(f"Sync-Server: Fehler {st}.")
        self.etag = h.get("ETag") or h.get("Etag")
        return [body]

    def write(self, blob: bytes) -> None:
        h = dict(self._h(), **{"Content-Type": "application/octet-stream"})
        if self.etag == "*new": h["If-None-Match"] = "*"
        elif self.etag: h["If-Match"] = self.etag
        st, rh, _b = _http("PUT", self.url, h, blob)
        if st == 412: raise ConflictError()
        if st not in (200, 201, 204): raise SyncError(f"Sync-Server: Speichern fehlgeschlagen ({st}).")
        self.etag = rh.get("ETag") or rh.get("Etag")


class DokumentTarget:
    """Eine einzelne Datei in einer Cloud-App auf dem Handy (Google Drive, OneDrive, Dropbox, Nextcloud …). Diese Apps geben keinen Ordner her, aber über die
       Auswahl des Systems genau diese eine Datei – dieselbe, die FolderTarget am PC in den Cloud-Ordner legt. zugriff: Objekt mit dokument_lesen(Adresse,
       höchstens) und dokument_schreiben(Adresse, Bytes), nur auf dem Handy da (tropfen_android/platform.py)."""
    kind, zugriff = "dokument", None

    def __init__(self, adresse: str):
        if self.zugriff is None: raise SyncError("Eine Datei in einer Cloud-App als Ablageort gibt es nur auf dem Handy.")
        if not adresse: raise SyncError("Wähle zuerst die Datei in deiner Cloud-App.")
        self.adresse = adresse

    def _ruf(self, name, *a):
        try: return getattr(self.zugriff, name)(self.adresse, *a)
        except Exception: raise SyncError("Die Datei in der Cloud-App ist gerade nicht erreichbar. Gibt es sie noch? Sonst wähle sie neu.") from None      # Java-Fehler haben keinen Satz für Menschen

    def read(self) -> List[bytes]:
        b = self._ruf("dokument_lesen", MAX_BLOB)
        if len(b) > MAX_BLOB: raise SyncError("Das ist kein Tropfen-Tresor: Die Datei ist viel zu groß.")
        return [b] if b else []                            # frisch angelegt: noch leer

    def write(self, blob: bytes) -> None:
        self._ruf("dokument_schreiben", blob)
        if self._ruf("dokument_lesen", MAX_BLOB) != blob: raise SyncError("Die Cloud-App hat die Datei nicht richtig gespeichert. Versuche es noch einmal.")


def target_from_config(z: dict):
    k = z.get("art")
    if k == "ordner": return FolderTarget(z["ordner"])
    if k == "dokument": return DokumentTarget(z.get("dokument", ""))
    if k == "gist": return GistTarget(z["token"], z.get("gist_id", ""))
    if k == "repo": return RepoTarget(z["token"], z["repo"], z.get("pfad", FILE_NAME), z.get("branch", ""))
    if k == "server": return ServerTarget(z["url"], z.get("token", ""))
    raise SyncError(f"Unbekannter Sync-Ort {k!r}.")


# ---------------------------------------------------------------- ältere Fassungen
FASSUNGEN, FASSUNGEN_MAX = "sync-fassungen", 5


def fassungen(folder: str = None) -> list:
    """(3.9.7) Die letzten 5 Tresore, die dieses Gerät am Ablageort überschrieben hat, neueste zuerst: [{id, zeit (ms), pfad}]. Sie liegen genau so
       verschlüsselt da wie am Ablageort (Sync-Passwort)."""
    d, aus = os.path.join(os.path.dirname(kontakte.store_dir(folder)), FASSUNGEN), []
    try: namen = os.listdir(d)
    except OSError: return []
    for n in namen:
        m = re.fullmatch(r"(\d{13,15})-([0-9a-f]{16})\.trps", n)
        if m: aus.append({"id": n[:-5], "zeit": int(m[1]), "pfad": os.path.join(d, n)})
    return sorted(aus, key=lambda x: x["id"], reverse=True)


def fassung_merken(blob: bytes, folder: str = None, now: int = None) -> None:
    """Vor dem Überschreiben aufheben – jede Fassung nur einmal, die ältesten über 5 hinaus verschwinden."""
    h, da = hashlib.sha256(blob).hexdigest()[:16], fassungen(folder)
    if any(x["id"].endswith(h) for x in da): return
    d = os.path.join(os.path.dirname(kontakte.store_dir(folder)), FASSUNGEN); os.makedirs(d, exist_ok=True)
    write_private_file(os.path.join(d, f"{now or _now_ms()}-{h}.trps"), blob)
    for x in fassungen(folder)[FASSUNGEN_MAX:]:
        try: os.remove(x["pfad"])
        except OSError: pass


def fassung_vergleich(kennung: str, password: str, folder: str = None) -> dict:
    """Was brächte diese Fassung zurück? {"fehlt": [Namen], "anders": [Namen], "gleich": n}. SyncError bei falschem Passwort."""
    return _fassung(kennung, password, folder, False)


def fassung_zurueck(kennung: str, password: str, folder: str = None) -> dict:
    """Fehlende und geänderte Schlüsselbunde aus dieser Fassung zurückholen (die jetzigen kommen in den Papierkorb, neuere bleiben). Beim nächsten
       Abgleich gelten sie als Änderung von heute und wandern zu allen Geräten."""
    return _fassung(kennung, password, folder, True)


def _fassung(kennung: str, password: str, folder, holen: bool) -> dict:
    x = next((x for x in fassungen(folder) if x["id"] == kennung), None)
    if not x: raise SyncError("Diese Fassung gibt es nicht mehr.")
    with open(x["pfad"], "rb") as f: st = unseal(f.read(MAX_BLOB + 1), password)
    if tresor.zustand(os.path.dirname(kontakte.store_dir(folder))) == "zu": raise tresor.TresorZu()
    hier, aus = {item_id(n): p for n, _pw, p in kontakte.list_all(folder)}, {"fehlt": [], "anders": [], "gleich": 0}
    for iid, it in sorted(st["items"].items(), key=lambda kv: kv[1]["name"].casefold()):
        if it["del"] or it["k"] != "bund": continue
        b, name = {k: v for k, v in it["bund"].items() if k != "pruefsumme"}, kontakte.clean_name(it["name"])
        if iid in hier and content_hash(json.loads(kontakte.text_lesen(hier[iid]))) == content_hash(b): aus["gleich"] += 1; continue
        aus["anders" if iid in hier else "fehlt"].append(name)
        if not holen: continue
        if iid in hier: kontakte.delete(name, folder, "ersetzt")
        ziel = kontakte._file_for(name, folder); os.makedirs(os.path.dirname(ziel), exist_ok=True)
        kontakte.schreiben(ziel, bundle_to_json(dict(b, name=name)))
    return aus


# ---------------------------------------------------------------- ein Abgleich
def sync_once(target, password: str, folder: str = None, log: Callable[[str], None] = None, tries: int = 3) -> dict:
    """Liest den Tresor am Ablageort, führt ihn mit diesem Gerät zusammen, schreibt beides zurück."""
    log = log or (lambda s: None)
    dev, doppelt = load_device(folder), []
    for attempt in range(tries):
        roh = target.read(); remote = [unseal(b, password) for b in roh]
        if not remote: check_new_password(password)          # (3.9.7) hier entsteht ein neuer Tresor
        local = local_state(dev, folder)
        beide = konflikte(local, remote, dev)
        merged = merge(*remote, local)                       # gleich alt: die Fassung vom Ablageort bleibt (App und Browser schreiben Nebenfelder
                                                             # wie die Prüfsumme verschieden – sonst lüden zwei Geräte abwechselnd immer wieder hoch)
        stats = apply_state(merged, dev, folder)
        for name, weg in beide:                              # die eigene Fassung gewinnt: die fremde in den Papierkorb (sonst legt apply_state die eigene hinein)
            if weg: papierkorb.hinein(weg, "sync-ersetzt", folder)
            if name not in doppelt: doppelt.append(name)
        stats["beide"] = doppelt
        changed_remote = not remote or any(canon(r) != canon(merged) for r in remote) or len(remote) > 1
        if changed_remote:                                   # (3.9.7) die letzten 5 Fassungen aufheben
            for b in roh:
                try: fassung_merken(b, folder)
                except OSError as e: log(f"Die bisherige Fassung ließ sich nicht aufheben: {klartext(e)}")
        try:
            if changed_remote: target.write(seal(merged, password))
        except ConflictError:
            if attempt + 1 < tries:
                log("Gleichzeitige Änderung – nochmal …"); continue
            raise
        if getattr(target, "kind", "") == "gist" and getattr(target, "gist_id", ""):
            stats["gist_id"] = target.gist_id
        save_device(dev, folder)
        stats["hochgeladen"] = bool(changed_remote)
        stats["eintraege"] = sum(1 for it in merged["items"].values() if it["k"] == "bund" and not it["del"])
        if any(stats[k] for k in ("neu", "geaendert", "geloescht")): protokoll.eintragen("sync", f"{stats['neu']} neu, {stats['geaendert']} geändert, {stats['geloescht']} gelöscht", os.path.dirname(kontakte.store_dir(folder)))
        log(f"Sync fertig: {stats['neu']} neu, {stats['geaendert']} geändert, {stats['geloescht']} gelöscht, "
            f"{stats['eintraege']} Schlüsselbunde insgesamt.")
        return stats
    raise SyncError("Abgleich nicht möglich.")


def beide_satz(stats: dict) -> str:
    """Satz für die Oberfläche, wenn derselbe Schlüsselbund auf zwei Geräten geändert wurde – sonst „“."""
    n = stats.get("beide") or []
    if not n: return ""
    wer = "„" + "“, „".join(n[:5]) + "“" + (" …" if len(n) > 5 else "")
    return (f"{wer} wurde auf zwei Geräten geändert. Es gilt die neuere Fassung, die andere liegt noch 30 Tage im Papierkorb." if len(n) == 1 else
            f"{wer} wurden auf zwei Geräten geändert. Es gilt jeweils die neuere Fassung, die anderen liegen noch 30 Tage im Papierkorb.")


# ---------------------------------------------------------------- direkt von Gerät zu Gerät (Datei / Live-Link / QR)
def export_blob(password: str, folder: str = None) -> bytes:
    """Kompletter Tresor dieses Geräts als Datei/Bytes – zum Mitnehmen (USB, Live-Link, Einmal-QR)."""
    check_new_password(password)                          # (3.9.7) ein neuer Tresor
    dev = load_device(folder)
    st = local_state(dev, folder)
    apply_state(st, dev, folder)                       # Zeitstempel merken – sonst gälte alles beim nächsten Mal als neu
    save_device(dev, folder)
    return seal(st, password)


def import_blob(blob: bytes, password: str, folder: str = None) -> dict:
    """Tresor eines anderen Geräts übernehmen (zusammenführen, nichts geht verloren)."""
    dev = load_device(folder)
    local, fremd = local_state(dev, folder), unseal(blob, password)
    beide = konflikte(local, [fremd], dev); merged = merge(local, fremd)
    stats = apply_state(merged, dev, folder)
    for _name, weg in beide:
        if weg: papierkorb.hinein(weg, "sync-ersetzt", folder)
    stats["beide"] = [name for name, _weg in beide]
    save_device(dev, folder)
    return stats
