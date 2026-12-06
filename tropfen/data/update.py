"""Daten-Schicht: Updates (Punkt 56, 3.9.4 „immer aktuell“). Schaut beim Start und dann alle 6 Stunden bei GitHub nach
   dem neuesten Release, lädt das passende Paket im Hintergrund, prüft es gegen SHA256SUMS.txt desselben Releases und
   spielt es still ein (Einstellung „automatisch“) – sonst nur ein Hinweis mit Link.

   Welches Paket? (kind)
     msi       Windows, installiert (MSI unter %LOCALAPPDATA%\\Programs\\Tropfen)   → beim Beenden still installieren
     portable  Windows, portable Zip (Tropfen.exe in einem beliebigen Ordner)      → beim Beenden Ordner ersetzen
     appimage  Linux-AppImage                                                     → Datei sofort ersetzen (gilt ab dem nächsten Start)
     quelle    Python-Fassung (Ordner mit Tropfen.pyw und tropfen/, ohne .git)    → beim Beenden Dateien ersetzen
     android   Android-App (APK auf dem PC gebaut, eigener Schlüssel)             → beim nächsten Start installieren
     None      macOS (.dmg) und Git-Arbeitskopien: nur Hinweis
   (3.9.6) Dazu ein fester Ordner „Browser-Erweiterung“ (entpackt, für Chrome/Edge): wird bei jeder Prüfung auf die
   neueste Erweiterung aus dem Release gebracht – Chrome lädt ihn beim nächsten Start neu (dort einmal „Entpackte
   Erweiterung laden“ → diesen Ordner).
   Nur HTTPS zu GitHub; nichts wird ohne passende Prüfsumme eingespielt."""
import hashlib, json, os, platform, re, shutil, subprocess, sys, tempfile, time, urllib.request, zipfile
from typing import Optional

from tropfen.version import VERSION

API = "https://api.github.com/repos/chaosmax4-hash/tropfen/releases/latest"
ALLOWED = re.compile(r"^https://(api\.github\.com|github\.com|objects\.githubusercontent\.com|release-assets\.githubusercontent\.com)/")
INTERVAL = 6 * 3600                                       # (3.9.4) alle 6 Stunden statt einmal am Tag
DAY = INTERVAL                                            # alter Name


def vtuple(v: str):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:4]) or (0,)


def program_dir() -> str:
    """Ordner des laufenden Programms (frozen: neben Tropfen.exe; Python: Ordner mit Tropfen.pyw)."""
    if getattr(sys, "frozen", False): return os.path.dirname(os.path.abspath(getattr(sys, "executable", "") or "."))
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def is_android() -> bool:
    return bool(os.environ.get("ANDROID_DATA") and os.environ.get("ANDROID_ROOT"))


def kind() -> Optional[str]:
    """Art der Installation – bestimmt, welches Paket geladen wird und wie es eingespielt wird."""
    if is_android(): return "android"
    if sys.platform.startswith("win") and getattr(sys, "frozen", False):
        la = os.environ.get("LOCALAPPDATA", "")
        msi_dir = os.path.normcase(os.path.join(la, "Programs", "Tropfen")) if la else ""
        return "msi" if msi_dir and os.path.normcase(program_dir()) == msi_dir else "portable"
    if sys.platform.startswith("linux") and os.environ.get("APPIMAGE"): return "appimage"
    if getattr(sys, "frozen", False): return None                      # macOS-App: nur Hinweis
    d = program_dir()
    if os.path.isfile(os.path.join(d, "Tropfen.pyw")) and os.path.isdir(os.path.join(d, "tropfen")) \
            and not os.path.exists(os.path.join(d, ".git")) and os.access(d, os.W_OK):
        return "quelle"
    return None


def asset_name(ver: str, k: Optional[str] = "auto") -> Optional[str]:
    """Name des passenden Pakets im Release (oder None, wenn es keins gibt)."""
    if k == "auto": k = kind()
    if k is None and sys.platform.startswith("win") and getattr(sys, "frozen", False): k = "msi"
    arch = "x86" if platform.architecture()[0] == "32bit" else "x64"
    if k == "msi": return f"Tropfen-{ver}-windows-{arch}.msi"
    if k == "portable": return f"Tropfen-{ver}-windows-{arch}-portable.zip"
    if k == "appimage": return f"Tropfen-{ver}-linux-x64.AppImage"
    if k == "android": return f"Tropfen-{ver}-android.apk"
    if k == "quelle": return f"Tropfen_{ver.replace('.', '_')}.zip"
    return None


def _get(url: str, timeout: float = 30, limit: int = 600 << 20) -> bytes:
    if not ALLOWED.match(url): raise ValueError("Update: unerwartete Adresse " + url)
    req = urllib.request.Request(url, headers={"User-Agent": f"Tropfen/{VERSION}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if not ALLOWED.match(r.geturl()): raise ValueError("Update: unerwartete Weiterleitung")
        data = r.read(limit + 1)
    if len(data) > limit: raise ValueError("Update: Datei zu groß")
    return data


def check(state: dict, force: bool = False, get=_get, k: Optional[str] = "auto") -> Optional[dict]:
    """→ {"version", "url" (Release-Seite), "kind", "asset": {name, url}|None, "sha256": str|None} wenn neuer, sonst None."""
    now = time.time()
    if not force and now - state.get("geprueft", 0) < INTERVAL: return None
    state["geprueft"] = now
    rel = json.loads(get(API))
    state["rel"] = rel                                    # (3.9.6) für sync_extension
    tag = str(rel.get("tag_name", "")); ver = tag.lstrip("vV")
    if not ver or vtuple(ver) <= vtuple(VERSION) or rel.get("draft") or rel.get("prerelease"): return None
    if k == "auto": k = kind()
    assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", []) if "name" in a}
    want = asset_name(ver, k)
    sha = None
    if want in assets and "SHA256SUMS.txt" in assets:
        sums = get(assets["SHA256SUMS.txt"], limit=1 << 20).decode("utf-8", "replace")
        for line in sums.splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[1].lstrip("*") == want: sha = parts[0].lower()
    return {"version": ver, "url": rel.get("html_url", "https://github.com/chaosmax4-hash/tropfen/releases"), "kind": k,
            "asset": {"name": want, "url": assets[want]} if want in assets else None, "sha256": sha}


def download(info: dict, get=_get, folder: Optional[str] = None) -> str:
    """Lädt das Paket (Temp-Ordner oder `folder`) und prüft SHA-256. Rückgabe: Pfad."""
    if not info.get("asset") or not info.get("sha256"): raise ValueError("Update: kein passendes Paket mit Prüfsumme.")
    data = get(info["asset"]["url"])
    if hashlib.sha256(data).hexdigest() != info["sha256"]: raise ValueError("Update: Prüfsumme stimmt nicht – nicht installiert.")
    d = folder or tempfile.mkdtemp(prefix="tropfen-update-")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, info["asset"]["name"])
    with open(p + ".part", "wb") as f: f.write(data)
    os.replace(p + ".part", p)
    return p


def installed_via_msi() -> bool:
    return kind() == "msi"


def can_auto() -> bool:
    """Kann diese Installation Updates selbst einspielen?"""
    return kind() in ("msi", "portable", "appimage", "quelle", "android")


# ------------------------------------------------------------------ Einspielen
def _detached(args, **kw):
    if sys.platform.startswith("win"):
        kw["creationflags"] = 0x00000008 | 0x00000200            # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    return subprocess.Popen(args, close_fds=True, **kw)


def install_on_exit(path: str) -> None:
    """Windows-MSI: msiexec still (benutzerweit, ohne Neustart) starten, nachdem Tropfen beendet ist."""
    if not sys.platform.startswith("win"): return
    _detached(["msiexec", "/i", path, "/passive", "/norestart"])


def _safe_extract(zf: zipfile.ZipFile, dest: str):
    root = os.path.realpath(dest)
    for m in zf.infolist():
        target = os.path.realpath(os.path.join(dest, m.filename))
        if not (target == root or target.startswith(root + os.sep)): raise ValueError("Update: ungültiger Pfad im Paket")
    zf.extractall(dest)


def prepare(path: str, k: Optional[str]) -> Optional[str]:
    """Vorbereiten (sofort, im Hintergrund): Zip entpacken bzw. AppImage ersetzen. Rückgabe: was beim Beenden zu tun ist
       (Pfad) oder None, wenn schon fertig."""
    if k == "appimage":
        target = os.environ.get("APPIMAGE", "")
        if not target: return None
        tmp = target + ".neu"
        shutil.copyfile(path, tmp); os.chmod(tmp, 0o755)
        os.replace(tmp, target)                                   # läuft weiter aus dem eingehängten alten Abbild
        return None
    if k in ("portable", "quelle"):
        out = os.path.join(os.path.dirname(path), "neu")
        with zipfile.ZipFile(path) as zf: _safe_extract(zf, out)
        subs = [os.path.join(out, x) for x in os.listdir(out)]
        src = subs[0] if len(subs) == 1 and os.path.isdir(subs[0]) else out          # Zip mit EINEM Hauptordner
        marker = "Tropfen.exe" if k == "portable" else "Tropfen.pyw"
        if not os.path.isfile(os.path.join(src, marker)): raise ValueError("Update: Paket hat nicht den erwarteten Inhalt.")
        return src
    return path


def apply_on_exit(prepared: str, k: Optional[str]) -> None:
    """Beim Beenden einspielen. MSI: msiexec; portable: kleines Skript wartet, kopiert, startet nichts neu;
       quelle: Dateien direkt ersetzen (Tropfen läuft gerade aus – alle Module sind geladen)."""
    if not prepared: return
    if k == "msi": install_on_exit(prepared); return
    dest = program_dir()
    if k == "quelle":
        for name in ("tropfen", "tools", "docs"):
            s = os.path.join(prepared, name)
            if os.path.isdir(s): shutil.copytree(s, os.path.join(dest, name), dirs_exist_ok=True)
        for name in ("Tropfen.pyw", "LIESMICH.txt", "pyproject.toml", "LICENSE"):
            s = os.path.join(prepared, name)
            if os.path.isfile(s): shutil.copy2(s, os.path.join(dest, name))
        return
    if k == "portable" and sys.platform.startswith("win"):
        pid = os.getpid()
        bat = os.path.join(os.path.dirname(prepared), "tropfen-update.cmd")
        with open(bat, "w", encoding="utf-8") as f:
            f.write("@echo off\r\nchcp 65001 >nul\r\n"
                    f':warte\r\ntasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul && (timeout /t 1 /nobreak >nul & goto warte)\r\n'
                    f'robocopy "{prepared}" "{dest}" /E /R:3 /W:1 /NFL /NDL /NJH /NJS /NP >nul\r\n')
        _detached(["cmd", "/c", bat])


def apk_pending(folder: str) -> Optional[str]:
    """Android: geprüfte APK einer NEUEREN Version, die beim letzten Mal geladen wurde (wird jetzt installiert)."""
    try:
        for n in sorted(os.listdir(folder)):
            m = re.match(r"Tropfen-([\d.]+)-android\.apk$", n)
            p = os.path.join(folder, n)
            if m and vtuple(m.group(1)) > vtuple(VERSION): return p
            if m: os.remove(p)                                    # alte, schon installierte APK aufräumen
    except OSError:
        pass
    return None


# ------------------------------------------------------------------ (3.9.6) Browser-Erweiterung immer aktuell
EXT_RX = re.compile(r"^Tropfen-Browser-Erweiterung-([\d.]+)-chrome-edge\.zip$")


def extension_dir() -> str:
    """Fester Ordner der entpackten Erweiterung (in Chrome/Edge einmal „Entpackte Erweiterung laden“)."""
    if kind() == "quelle": return os.path.join(program_dir(), "Browser-Erweiterung")
    if sys.platform.startswith("win"):
        return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Tropfen", "Browser-Erweiterung")
    if sys.platform == "darwin": return os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Tropfen", "Browser-Erweiterung")
    return os.path.join(os.path.expanduser("~"), ".local", "share", "tropfen", "Browser-Erweiterung")


def extension_version(folder: str) -> Optional[str]:
    try:
        with open(os.path.join(folder, "manifest.json"), encoding="utf-8") as f: return str(json.load(f).get("version") or "") or None
    except (OSError, ValueError):
        return None


def sync_extension(rel: Optional[dict], folder: Optional[str] = None, get=_get) -> Optional[str]:
    """Neuere Erweiterung aus dem Release (geprüft gegen SHA256SUMS) in den festen Ordner bringen. Rückgabe: neue Version."""
    if not rel or is_android() or rel.get("draft") or rel.get("prerelease"): return None
    folder = folder or extension_dir()
    assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", []) if "name" in a}
    name = next((n for n in sorted(assets) if EXT_RX.match(n)), None)
    if not name or "SHA256SUMS.txt" not in assets: return None
    ver = EXT_RX.match(name).group(1)
    have = extension_version(folder)
    if have and vtuple(ver) <= vtuple(have): return None
    sha = None
    for line in get(assets["SHA256SUMS.txt"], limit=1 << 20).decode("utf-8", "replace").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == name: sha = parts[0].lower()
    if not sha: return None
    data = get(assets[name], limit=64 << 20)
    if hashlib.sha256(data).hexdigest() != sha: raise ValueError("Erweiterung: Prüfsumme stimmt nicht – nicht übernommen.")
    parent = os.path.dirname(folder) or "."
    os.makedirs(parent, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".erweiterung-", dir=parent)
    try:
        zp = os.path.join(tmp, "e.zip")
        with open(zp, "wb") as f: f.write(data)
        new = os.path.join(tmp, "neu")
        with zipfile.ZipFile(zp) as zf: _safe_extract(zf, new)
        if extension_version(new) != ver: raise ValueError("Erweiterung: Paket hat nicht den erwarteten Inhalt.")
        os.makedirs(folder, exist_ok=True)
        for n in os.listdir(folder):                                   # alte Dateien weg (die Erweiterung gehört Tropfen)
            p = os.path.join(folder, n)
            try: shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
            except OSError: pass
        shutil.copytree(new, folder, dirs_exist_ok=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return ver
