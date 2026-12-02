"""Daten-Schicht (3.9): Updates (Punkt 56). Schaut höchstens einmal am Tag bei GitHub nach dem neuesten Release.
   Installierte Windows-Version (MSI): lädt das passende MSI, prüft es gegen SHA256SUMS.txt desselben Releases und
   installiert es still beim Beenden (Einstellung „automatisch“) – sonst nur ein Hinweis mit Link.
   Nur HTTPS zu github.com / api.github.com / objects.githubusercontent.com; nichts wird ohne Prüfsumme ausgeführt."""
import hashlib, json, os, platform, re, subprocess, sys, tempfile, time, urllib.request
from typing import Optional

from tropfen.version import VERSION

API = "https://api.github.com/repos/chaosmax4-hash/tropfen/releases/latest"
ALLOWED = re.compile(r"^https://(api\.github\.com|github\.com|objects\.githubusercontent\.com|release-assets\.githubusercontent\.com)/")
DAY = 24 * 3600


def vtuple(v: str):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4]) or (0,)


def asset_name(ver: str) -> Optional[str]:
    """Name des passenden Installationspakets dieses Rechners (oder None, wenn es keins gibt)."""
    if sys.platform.startswith("win"):
        arch = "x86" if platform.architecture()[0] == "32bit" else "x64"
        return f"Tropfen-{ver}-windows-{arch}.msi"
    return None


def _get(url: str, timeout: float = 20, limit: int = 600 << 20) -> bytes:
    if not ALLOWED.match(url): raise ValueError("Update: unerwartete Adresse " + url)
    req = urllib.request.Request(url, headers={"User-Agent": f"Tropfen/{VERSION}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if not ALLOWED.match(r.geturl()): raise ValueError("Update: unerwartete Weiterleitung")
        data = r.read(limit + 1)
    if len(data) > limit: raise ValueError("Update: Datei zu groß")
    return data


def check(state: dict, force: bool = False, get=_get) -> Optional[dict]:
    """→ {"version", "url" (Release-Seite), "asset": {name, url}|None, "sha256": str|None} wenn neuer, sonst None."""
    now = time.time()
    if not force and now - state.get("geprueft", 0) < DAY: return None
    state["geprueft"] = now
    rel = json.loads(get(API))
    tag = str(rel.get("tag_name", "")); ver = tag.lstrip("vV")
    if not ver or vtuple(ver) <= vtuple(VERSION) or rel.get("draft") or rel.get("prerelease"): return None
    assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", []) if "name" in a}
    want = asset_name(ver)
    sha = None
    if want in assets and "SHA256SUMS.txt" in assets:
        sums = get(assets["SHA256SUMS.txt"], limit=1 << 20).decode("utf-8", "replace")
        for line in sums.splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1].lstrip("*") == want: sha = parts[0].lower()
    return {"version": ver, "url": rel.get("html_url", "https://github.com/chaosmax4-hash/tropfen/releases"),
            "asset": {"name": want, "url": assets[want]} if want in assets else None, "sha256": sha}


def download(info: dict, get=_get) -> str:
    """Lädt das Installationspaket in einen Temp-Ordner und prüft SHA-256. Rückgabe: Pfad."""
    if not info.get("asset") or not info.get("sha256"): raise ValueError("Update: kein passendes Paket mit Prüfsumme.")
    data = get(info["asset"]["url"])
    if hashlib.sha256(data).hexdigest() != info["sha256"]: raise ValueError("Update: Prüfsumme stimmt nicht – nicht installiert.")
    p = os.path.join(tempfile.mkdtemp(prefix="tropfen-update-"), info["asset"]["name"])
    with open(p, "wb") as f: f.write(data)
    return p


def installed_via_msi() -> bool:
    return sys.platform.startswith("win") and bool(getattr(sys, "frozen", False))


def install_on_exit(path: str) -> None:
    """Windows: msiexec still (benutzerweit, ohne Neustart) starten, nachdem Tropfen beendet ist."""
    if not sys.platform.startswith("win"): return
    flags = 0x00000008 | 0x00000200                          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(["msiexec", "/i", path, "/passive", "/norestart"], creationflags=flags, close_fds=True)
