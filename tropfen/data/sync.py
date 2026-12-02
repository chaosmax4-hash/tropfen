"""Daten-Schicht (3.9): Geräte-Sync der gespeicherten Schlüsselbunde (PC ⇄ Handy ⇄ Discord-Plugin ⇄ Web).

   Alle Geräte teilen EINEN verschlüsselten „Tresor“ (Datei „tropfen-sync.trps“). Er liegt dort, wo du willst:
     • in einem Ordner, den ein Cloud-Dienst abgleicht (OneDrive, Dropbox, Google Drive, Nextcloud, USB-Stick …),
     • in einem privaten GitHub-Gist oder einem privaten GitHub-Repository,
     • auf einem eigenen kleinen Sync-Server (tools/sync_server.py),
     • oder er wird direkt von Gerät zu Gerät übergeben (Datei, Live-Link, Einmal-QR).
   Der Ablageort sieht NUR verschlüsselte Daten: Argon2id(Sync-Passwort) → XChaCha20-Poly1305 (wie Stufe 2/3).

   Format (JSON, eine Zeile):
     {"format":"tropfen-sync","v":1,"kdf":"argon2id","t":3,"m":65536,"p":1,"salt":B64,"nonce":B64,"ct":B64}
     Schlüssel = Argon2id(NFKC(Passwort), salt, t, m KiB, p, 32 Byte)
     ct = XChaCha20-Poly1305(Schlüssel, nonce, zlib(Inhalt), AAD = kanonisches JSON der Kopffelder ohne nonce/ct)
     Inhalt = {"items": {ID: {"k":"bund","name":…,"bund":{Schlüsselbund-JSON},"t":ms,"dev":Gerät,"del":false}}}
   Zusammenführen: je Eintrag gewinnt die jüngere Änderung (t, bei Gleichstand die größere Geräte-ID) – auch
   Löschungen („del“: true) wandern so mit. Dasselbe Verfahren steckt im Discord-Plugin (src/sync.js)."""
import base64, hashlib, json, os, re, secrets, time, unicodedata, urllib.error, urllib.request, zlib
from typing import Callable, List, Optional

from tropfen.core.backends import _argon2id_raw, _xdec, _xenc
from tropfen.data import kontakte
from tropfen.data.bundle import bundle_parse, bundle_to_json
from tropfen.data.fileio import write_private_file

FORMAT, VERSION = "tropfen-sync", 1
KDF_T, KDF_M, KDF_P = 3, 64 * 1024, 1                  # 64 MiB: auch auf alten Handys und im Browser machbar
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


def _key(password: str, salt: bytes, t: int, m: int, p: int) -> bytes:
    if not password: raise SyncError("Bitte ein Sync-Passwort angeben (auf allen Geräten dasselbe).")
    return _argon2id_raw(unicodedata.normalize("NFKC", password).encode("utf-8"), salt, t, m, p, 32)


def seal(state: dict, password: str, *, salt: bytes = None, nonce: bytes = None,
         t: int = KDF_T, m: int = KDF_M, p: int = KDF_P) -> bytes:
    salt = salt or secrets.token_bytes(16)
    nonce = nonce or secrets.token_bytes(24)
    head = {"format": FORMAT, "v": VERSION, "kdf": "argon2id", "t": t, "m": m, "p": p, "salt": _b64(salt)}
    ct = _xenc(zlib.compress(canon(state), 9), canon(head), nonce, _key(password, salt, t, m, p))
    return canon(dict(head, nonce=_b64(nonce), ct=_b64(ct))) + b"\n"


def unseal(blob: bytes, password: str) -> dict:
    if len(blob) > MAX_BLOB: raise SyncError("Sync-Datei ist zu groß.")
    try:
        o = json.loads(blob.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        raise SyncError("Das ist keine Tropfen-Sync-Datei.") from None
    if not isinstance(o, dict) or o.get("format") != FORMAT: raise SyncError("Das ist keine Tropfen-Sync-Datei.")
    if o.get("v") != VERSION or o.get("kdf") != "argon2id":
        raise SyncError(f"Sync-Datei-Version {o.get('v')!r} wird nicht unterstützt – Tropfen aktualisieren.")
    t, m, p = o.get("t"), o.get("m"), o.get("p")
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in (t, m, p)) \
            or not (1 <= t <= 10 and 8192 <= m <= 1 << 20 and 1 <= p <= 8):
        raise SyncError("Sync-Datei: ungültige Schlüssel-Parameter.")
    head = {k: o[k] for k in ("format", "v", "kdf", "t", "m", "p", "salt")}
    salt, nonce, ct = _unb64(o.get("salt"), 16), _unb64(o.get("nonce"), 24), _unb64(o.get("ct"))
    try:
        raw = _xdec(ct, canon(head), nonce, _key(password, salt, t, m, p))
    except SyncError:
        raise
    except Exception:
        raw = None
    if raw is None: raise SyncError("Falsches Sync-Passwort (oder die Sync-Datei wurde verändert).")
    try:
        state = json.loads(zlib.decompress(raw, bufsize=1 << 16).decode("utf-8"))
    except (zlib.error, UnicodeDecodeError, ValueError):
        raise SyncError("Sync-Inhalt beschädigt.") from None
    return check_state(state)


# ---------------------------------------------------------------- Inhalt
def empty() -> dict: return {"items": {}}


def item_id(name: str) -> str:
    return "bund:" + hashlib.sha256(kontakte.clean_name(name).lower().encode("utf-8")).hexdigest()[:16]    # .lower() wie JS toLowerCase


def content_hash(bund: dict) -> str:
    return hashlib.sha256(canon({k: v for k, v in bund.items() if k not in SKIP_FIELDS})).hexdigest()[:16]


def check_state(state) -> dict:
    if not isinstance(state, dict) or not isinstance(state.get("items"), dict): raise SyncError("Sync-Inhalt ungültig.")
    out = {}
    for iid, it in state["items"].items():
        if not (isinstance(iid, str) and isinstance(it, dict) and it.get("k") == "bund"): continue      # unbekannt: weglassen
        if not (isinstance(it.get("t"), int) and isinstance(it.get("dev"), str) and isinstance(it.get("name"), str)): continue
        if it.get("del") is True:
            out[iid] = {"k": "bund", "name": it["name"], "t": it["t"], "dev": it["dev"], "del": True}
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
    """Je Eintrag gewinnt die jüngste Änderung – Reihenfolge der Zustände egal (kommutativ, idempotent)."""
    out = {}
    for st in states:
        for iid, it in st["items"].items():
            if iid not in out or _newer(it, out[iid]): out[iid] = it
    return {"items": out}


# ---------------------------------------------------------------- Gerätezustand (was wurde zuletzt abgeglichen?)
def state_path(folder: str = None) -> str:
    return os.path.join(os.path.dirname(kontakte.store_dir(folder)), STATE_NAME)


def load_device(folder: str = None) -> dict:
    try:
        with open(state_path(folder), "r", encoding="utf-8") as f: d = json.load(f)
        if not isinstance(d, dict): raise ValueError
    except (OSError, ValueError):
        d = {}
    if not (isinstance(d.get("dev"), str) and re.fullmatch(r"[0-9a-f]{16}", d["dev"])): d["dev"] = secrets.token_hex(8)
    if not isinstance(d.get("known"), dict): d["known"] = {}
    if not isinstance(d.get("ziele"), dict): d["ziele"] = {}
    return d


def save_device(d: dict, folder: str = None) -> None:
    p = state_path(folder)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    write_private_file(p, (json.dumps(d, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def _now_ms() -> int: return int(time.time() * 1000)


def local_state(dev: dict, folder: str = None, now: int = None) -> dict:
    """Die Schlüsselbunde dieses Geräts als Sync-Zustand. Geändert oder neu seit dem letzten Abgleich = Zeit jetzt;
       seit dem letzten Abgleich gelöscht = Löschvermerk."""
    now = now or _now_ms()
    items, seen = {}, set()
    for name, _fp, path in kontakte.list_all(folder):
        try:
            with open(path, "r", encoding="utf-8-sig") as f: obj = json.load(f)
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
            items[iid] = {"k": "bund", "name": name, "bund": obj, "t": now, "dev": dev["dev"], "del": False}
    for iid, k in dev["known"].items():
        if iid in seen: continue
        if k.get("del"):
            items[iid] = {"k": "bund", "name": k.get("name", "?"), "t": k["t"], "dev": k["dev"], "del": True}
        else:
            items[iid] = {"k": "bund", "name": k.get("name", "?"), "t": now, "dev": dev["dev"], "del": True}
    return {"items": items}


def apply_state(state: dict, dev: dict, folder: str = None) -> dict:
    """Zusammengeführten Zustand auf dieses Gerät schreiben. Rückgabe: {"neu": n, "geaendert": n, "geloescht": n}."""
    have = {item_id(n): (n, p) for n, _fp, p in kontakte.list_all(folder)}
    stats = {"neu": 0, "geaendert": 0, "geloescht": 0}
    for iid, it in state["items"].items():
        cur = have.get(iid)
        if it["del"]:
            if cur:
                kontakte.delete(cur[0], folder); stats["geloescht"] += 1
        else:
            obj = dict(it["bund"], name=kontakte.clean_name(it["name"]))
            h = content_hash(obj)
            if cur:
                try:
                    with open(cur[1], "r", encoding="utf-8-sig") as f: old = dict(json.load(f), name=cur[0])
                    if content_hash(old) == h and cur[0] == obj["name"]:
                        dev["known"][iid] = {"t": it["t"], "dev": it["dev"], "h": h, "name": it["name"]}
                        continue
                except (OSError, ValueError):
                    pass
                if cur[0] != obj["name"]: kontakte.delete(cur[0], folder)
            body = {k: v for k, v in obj.items() if k != "pruefsumme"}
            p = kontakte._file_for(obj["name"], folder)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            write_private_file(p, bundle_to_json(body).encode("utf-8"))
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
                if os.path.getsize(p) > MAX_BLOB: continue
                with open(p, "rb") as f: out.append(f.read())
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
        raise SyncError(f"Keine Verbindung zu {url.split('/')[2] if '//' in url else url}: {e}") from None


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


def target_from_config(z: dict):
    k = z.get("art")
    if k == "ordner": return FolderTarget(z["ordner"])
    if k == "gist": return GistTarget(z["token"], z.get("gist_id", ""))
    if k == "repo": return RepoTarget(z["token"], z["repo"], z.get("pfad", FILE_NAME), z.get("branch", ""))
    if k == "server": return ServerTarget(z["url"], z.get("token", ""))
    raise SyncError(f"Unbekannter Sync-Ort {k!r}.")


# ---------------------------------------------------------------- ein Abgleich
def sync_once(target, password: str, folder: str = None, log: Callable[[str], None] = None, tries: int = 3) -> dict:
    """Liest den Tresor am Ablageort, führt ihn mit diesem Gerät zusammen, schreibt beides zurück."""
    log = log or (lambda s: None)
    dev = load_device(folder)
    for attempt in range(tries):
        remote = [unseal(b, password) for b in target.read()]
        local = local_state(dev, folder)
        merged = merge(local, *remote)
        stats = apply_state(merged, dev, folder)
        changed_remote = not remote or any(canon(r) != canon(merged) for r in remote) or len(remote) > 1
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
        stats["eintraege"] = sum(1 for it in merged["items"].values() if not it["del"])
        log(f"Sync fertig: {stats['neu']} neu, {stats['geaendert']} geändert, {stats['geloescht']} gelöscht, "
            f"{stats['eintraege']} Schlüsselbunde insgesamt.")
        return stats
    raise SyncError("Abgleich nicht möglich.")


# ---------------------------------------------------------------- direkt von Gerät zu Gerät (Datei / Live-Link / QR)
def export_blob(password: str, folder: str = None) -> bytes:
    """Kompletter Tresor dieses Geräts als Datei/Bytes – zum Mitnehmen (USB, Live-Link, Einmal-QR)."""
    dev = load_device(folder)
    st = local_state(dev, folder)
    apply_state(st, dev, folder)                       # Zeitstempel merken – sonst gälte alles beim nächsten Mal als neu
    save_device(dev, folder)
    return seal(st, password)


def import_blob(blob: bytes, password: str, folder: str = None) -> dict:
    """Tresor eines anderen Geräts übernehmen (zusammenführen, nichts geht verloren)."""
    dev = load_device(folder)
    merged = merge(local_state(dev, folder), unseal(blob, password))
    stats = apply_state(merged, dev, folder)
    save_device(dev, folder)
    return stats
