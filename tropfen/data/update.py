"""Daten-Schicht: Updates (Punkt 56, 3.9.4 „immer aktuell“). Schaut beim Start und dann alle 6 Stunden bei GitHub nach
   dem neuesten Release, lädt das passende Paket im Hintergrund, prüft es gegen SHA256SUMS.txt desselben Releases und
   spielt es still ein (Einstellung „automatisch“) – sonst nur ein Hinweis mit Link.

   Welches Paket? (kind)
     msi       Windows, installiert (MSI unter %LOCALAPPDATA%\\Programs\\Tropfen)   → beim Beenden still installieren
     portable  Windows, portable Zip (Tropfen.exe in einem beliebigen Ordner)      → beim Beenden Ordner ersetzen
     appimage  Linux-AppImage                                                     → Datei sofort ersetzen (gilt ab dem nächsten Start)
     quelle    Python-Fassung (Ordner mit Tropfen.pyw und tropfen/, ohne .git)    → beim Beenden Dateien ersetzen
     android   Android-App (APK auf dem PC gebaut, eigener Schlüssel)             → beim nächsten Start installieren
               (3.9.7) 32-Bit-Handys laden Tropfen-<Version>-android-32bit.apk, alle anderen …-android.apk
     None      macOS (.dmg) und Git-Arbeitskopien: nur Hinweis
   (3.9.6) Dazu ein fester Ordner „Browser-Erweiterung“ (entpackt, für Chrome/Edge): wird bei jeder Prüfung auf die
   neueste Erweiterung aus dem Release gebracht – Chrome lädt ihn beim nächsten Start neu (dort einmal „Entpackte
   Erweiterung laden“ → diesen Ordner).
   Nur HTTPS zu GitHub; nichts wird ohne passende Prüfsumme eingespielt.
   (3.9.7, Grok C-21) Härter: nur DIESES Repository (Besitzer/Name fest, nicht nur der Rechner), jede Weiterleitung wird
   VOR dem Folgen geprüft, die Versionsnummer muss eine Zahlenfolge sein, Pakete werden in Stücken in eine Datei geladen
   (statt bis zu 600 MB in den Speicher), alte Update-Ordner werden aufgeräumt, und die Python-Fassung wird beim
   Beenden erst vollständig daneben gelegt und dann umbenannt (nie halb kopiert, keine alten Dateien bleiben übrig).
   (3.9.7) Stand: Werden Dateien mit GLEICHER Versionsnummer neu veröffentlicht, steht in SHA256SUMS.txt je Datei ein
   neuerer Stand (tools/release_pruefsummen.py). Ist das eigene Paket dort neuer als dieses Programm (version.STAND), kommt
   es genauso von selbst – ohne neue Versionsnummer. Ältere Tropfen-Versionen überlesen diese Zeilen.
   (3.9.7) Unterschrift: Liegt im Release UNTERSCHRIFT.txt (data/unterschrift.py), zählen nur die dort unterschriebenen
   Prüfsummen. Wer einmal eine gültige gesehen hat, spielt nichts ohne Unterschrift mehr von selbst ein."""
import hashlib, json, os, platform, re, secrets, shutil, subprocess, sys, tempfile, time, urllib.request, zipfile
from typing import Optional

from tropfen.data import unterschrift
from tropfen.version import STAND, VERSION

REPO = "chaosmax4-hash/tropfen"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
# erste Adresse: nur dieses Repository; Weiterleitung: dieses Repository oder GitHubs Download-Server
ALLOWED = re.compile(rf"^https://(api\.github\.com/repos/{re.escape(REPO)}/|github\.com/{re.escape(REPO)}/releases/download/)")
ALLOWED_WEITER = re.compile(rf"^https://(github\.com/{re.escape(REPO)}/releases/download/|objects\.githubusercontent\.com/"
                            r"|release-assets\.githubusercontent\.com/)")
VERSION_RX = re.compile(r"^\d+(\.\d+){1,3}$")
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
    bits32 = platform.architecture()[0] == "32bit"
    arch = "x86" if bits32 else "x64"
    if k == "msi": return f"Tropfen-{ver}-windows-{arch}.msi"
    if k == "portable": return f"Tropfen-{ver}-windows-{arch}-portable.zip"
    if k == "appimage": return f"Tropfen-{ver}-linux-x64.AppImage"
    if k == "android": return f"Tropfen-{ver}-android-32bit.apk" if bits32 else f"Tropfen-{ver}-android.apk"   # (3.9.7) eigene 32-Bit-APK
    if k == "quelle": return f"Tropfen_{ver.replace('.', '_')}.zip"
    if k is None and sys.platform == "darwin" and getattr(sys, "frozen", False):      # nur Hinweis – aber mit dem richtigen Stand
        return f"Tropfen-{ver}-macos-{'arm64' if platform.machine() == 'arm64' else 'x64'}.dmg"
    return None


def stand_aus(sums: str, name: Optional[str]) -> int:
    """Stand (JJJJMMTThh) einer Datei aus SHA256SUMS.txt – Zeile „# Stand 2026122213  Name“; 0 = nicht angegeben."""
    m = re.search(r"^# Stand (\d{10}) [ *]" + re.escape(name or "?") + r"[ \t\r]*$", sums or "", re.M)
    return int(m.group(1)) if m else 0


def summe_aus(sums: str, name: Optional[str]) -> Optional[str]:
    """SHA-256 einer Datei aus SHA256SUMS.txt (oder None)."""
    sha = None
    for line in (sums or "").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == name: sha = parts[0].lower()
    return sha


def angaben(assets: dict, name: str, ver: str, state: dict, get) -> tuple:
    """(sha256 oder None, Stand) eines Pakets im Release `ver`; None = nicht von selbst einspielen.
       Mit Unterschrift, sobald das Release eine hat; hatte diese Installation schon einmal eine gültige gesehen
       (state["unterschrieben"]), reicht SHA256SUMS.txt allein nicht mehr. Eine falsche Unterschrift wirft
       UnterschriftFalsch. Die APK ist ausgenommen: Android lässt nur dieselbe App-Unterschrift über die alte App."""
    sums = get(assets["SHA256SUMS.txt"], limit=1 << 20).decode("utf-8", "replace") if "SHA256SUMS.txt" in assets else ""
    frei = (summe_aus(sums, name), stand_aus(sums, name))
    if name.endswith(".apk"): return frei
    if unterschrift.NAME in assets:
        liste = unterschrift.lesen(get(assets[unterschrift.NAME], limit=unterschrift.HOECHSTENS), ver)
        state["unterschrieben"] = True
        sha, stand = liste.get(name, (None, 0))
        # Datei nach dem Unterschreiben neu gebaut: warten, bis auch sie unterschrieben ist (nicht erst laden und dann ablehnen)
        return (None, frei[1]) if sha and frei[0] and frei[0] != sha else (sha, stand)
    return (None, frei[1]) if state.get("unterschrieben") else frei


class _Weiterleitung(urllib.request.HTTPRedirectHandler):
    """Prüft jede Weiterleitung, BEVOR ihr gefolgt wird (vorher erst danach – die Anfrage war dann schon gestellt)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not ALLOWED_WEITER.match(newurl): raise ValueError("Update: unerwartete Weiterleitung " + newurl[:80])
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OEFFNER = urllib.request.build_opener(_Weiterleitung)


def _oeffnen(url: str, timeout: float):
    if not ALLOWED.match(url): raise ValueError("Update: unerwartete Adresse " + url[:80])
    req = urllib.request.Request(url, headers={"User-Agent": f"Tropfen/{VERSION}", "Accept": "application/vnd.github+json"})
    r = _OEFFNER.open(req, timeout=timeout)
    if not (ALLOWED.match(r.geturl()) or ALLOWED_WEITER.match(r.geturl())):
        r.close(); raise ValueError("Update: unerwartete Weiterleitung")
    return r


def _get(url: str, timeout: float = 30, limit: int = 1 << 20) -> bytes:
    """Kleine Antworten (Release-Liste, SHA256SUMS) in den Speicher – höchstens limit Byte."""
    with _oeffnen(url, timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit: raise ValueError("Update: Antwort zu groß")
    return data


def _laden_in_datei(url: str, ziel: str, timeout: float = 60, limit: int = 600 << 20) -> str:
    """Paket in 1-MiB-Stücken nach ziel laden (Speicher bleibt klein), dabei SHA-256 rechnen. Rückgabe: Prüfsumme."""
    h, n = hashlib.sha256(), 0
    with _oeffnen(url, timeout) as r, open(ziel, "wb") as f:
        for stueck in iter(lambda: r.read(1 << 20), b""):
            n += len(stueck)
            if n > limit: raise ValueError("Update: Datei zu groß")
            h.update(stueck); f.write(stueck)
    return h.hexdigest()


HOECHSTENS = 2                                             # so oft wird dasselbe Paket gleicher Nummer eingespielt


def check(state: dict, force: bool = False, get=_get, k: Optional[str] = "auto") -> Optional[dict]:
    """→ {"version", "url" (Release-Seite), "kind", "asset": {name, url}|None, "sha256": str|None, "stand": int, "gleich":
       bool} wenn neuer, sonst None. „gleich“: gleiche Versionsnummer, aber neuerer Stand (siehe oben).
       state["paket"] = [sha256, Anzahl] der zuletzt eingespielten Pakete gleicher Nummer: ändert ein Paket den Stand
       nicht (Einspielen gescheitert), wird es höchstens zweimal versucht – nie eine Endlosschleife."""
    now = time.time()
    if not force and now - state.get("geprueft", 0) < INTERVAL: return None
    aufraeumen()                                          # alte Update-Ordner (älter als ein Tag) weg
    rel = json.loads(get(API))
    if not isinstance(rel, dict): raise ValueError("Update: unerwartete Antwort")
    state["geprueft"] = now                               # (Grok C-21) erst nach einer gelungenen Abfrage
    state["rel"] = rel                                    # (3.9.6) für sync_extension
    tag = str(rel.get("tag_name", "")); ver = tag.lstrip("vV")
    if not VERSION_RX.match(ver) or vtuple(ver) < vtuple(VERSION) or rel.get("draft") or rel.get("prerelease"): return None
    gleich = vtuple(ver) == vtuple(VERSION)
    if k == "auto": k = kind()
    assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", []) if "name" in a}
    want = asset_name(ver, k)
    sha, stand = angaben(assets, want, ver, state, get) if want in assets else (None, 0)
    if gleich:
        if not sha or stand <= STAND: return None
        paket = state.get("paket") or ["", 0]
        if paket[0] == sha and paket[1] >= HOECHSTENS: return None
    return {"version": ver, "url": rel.get("html_url", "https://github.com/chaosmax4-hash/tropfen/releases"), "kind": k,
            "asset": {"name": want, "url": assets[want]} if want in assets else None, "sha256": sha, "stand": stand, "gleich": gleich,
            "ohne_unterschrift": bool(want in assets and not sha and state.get("unterschrieben"))}


def eingespielt(state: dict, info: dict) -> None:
    """Merken, welches Paket gleicher Nummer eingespielt wurde (siehe check)."""
    if not info.get("gleich"): return
    alt = state.get("paket") or ["", 0]
    state["paket"] = [info["sha256"], (alt[1] if alt[0] == info["sha256"] else 0) + 1]


def aufraeumen(stunden: float = 24) -> int:
    """(Grok C-21) Alte Update-Ordner „tropfen-update-*“ im Temp-Ordner entfernen (jede Prüfung legte einen neuen an).
       Nur ältere als `stunden` – ein gerade geladenes, noch nicht eingespieltes Paket bleibt. Rückgabe: Anzahl."""
    n, grenze, tmp = 0, time.time() - stunden * 3600, tempfile.gettempdir()
    try:
        namen = os.listdir(tmp)
    except OSError:
        return 0
    for name in namen:
        p = os.path.join(tmp, name)
        try:
            if name.startswith("tropfen-update-") and os.path.isdir(p) and not os.path.islink(p) and os.path.getmtime(p) < grenze:
                shutil.rmtree(p, ignore_errors=True); n += 1
        except OSError:
            pass
    return n


def download(info: dict, get=None, folder: Optional[str] = None) -> str:
    """Lädt das Paket (Temp-Ordner oder `folder`) und prüft SHA-256. Rückgabe: Pfad. get: nur für Tests (liefert Bytes);
       sonst wird in Stücken direkt in die Datei geladen."""
    if not info.get("asset") or not info.get("sha256"): raise ValueError("Update: kein passendes Paket mit Prüfsumme.")
    name = info["asset"]["name"]
    if not re.fullmatch(r"Tropfen[-_][\w.-]+", name or "") or ".." in name: raise ValueError("Update: ungültiger Paketname.")
    if folder is None: aufraeumen()
    d = folder or tempfile.mkdtemp(prefix="tropfen-update-")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    try:
        if get is None:
            sha = _laden_in_datei(info["asset"]["url"], p + ".part")
        else:
            data = get(info["asset"]["url"], limit=600 << 20)
            with open(p + ".part", "wb") as f: f.write(data)
            sha = hashlib.sha256(data).hexdigest()
        if sha != info["sha256"]: raise ValueError("Update: Prüfsumme stimmt nicht – nicht installiert.")
        os.replace(p + ".part", p)
    except BaseException:
        try: os.remove(p + ".part")
        except OSError: pass
        raise
    return p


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
        _tauschen(prepared, dest, ("tropfen", "tools", "docs", "Tropfen.pyw", "LIESMICH.txt", "pyproject.toml", "LICENSE"))
        return
    if k == "portable" and sys.platform.startswith("win"):
        bat = os.path.join(os.path.dirname(prepared), "tropfen-update.cmd")
        with open(bat, "w", encoding="utf-8", newline="") as f: f.write(portable_skript(prepared, dest, os.getpid()))
        # eigene, unsichtbare Konsole: ohne Konsole (DETACHED) ginge für jeden Befehl kurz ein schwarzes Fenster auf
        subprocess.Popen(["cmd", "/c", bat], close_fds=True, creationflags=0x08000000 | 0x00000200)


def portable_skript(prepared: str, dest: str, pid: int) -> str:
    """Windows, portable Fassung: warten, bis Tropfen zu ist – auch das Laufwerke-Fenster, das dieselbe Tropfen.exe benutzt. Erst wenn
       sich die Datei zum Schreiben öffnen lässt, wird kopiert, sonst entstünde eine Mischung aus alter und neuer Fassung. Bleibt
       etwas länger als zwei Minuten offen, passiert nichts – beim nächsten Beenden kommt der nächste Versuch."""
    q = lambda p: p.replace("%", "%%")                        # im Skript beginnt mit % ein Platzhalter
    dest = dest.rstrip("\\")                                  # „D:\\“ (USB-Stick): ein \\ vor dem Anführungszeichen verschluckte es
    ordner = dest + "\\." if dest.endswith(":") else dest
    zeilen = ["@echo off", "chcp 65001 >nul", "set N=0",
              ":warte", "set /a N+=1", "if %N% gtr 120 exit /b 1",
              "ping -n 2 127.0.0.1 >nul",                     # eine Sekunde warten (timeout braucht eine Tastatur)
              f'tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul && goto warte',
              f'if exist "{q(dest)}\\Tropfen.exe" 2>nul (>>"{q(dest)}\\Tropfen.exe" (call )) || goto warte',
              f'robocopy "{q(prepared)}" "{q(ordner)}" /E /R:3 /W:1 /NFL /NDL /NJH /NJS /NP >nul']
    return "\r\n".join(zeilen) + "\r\n"


def _tauschen(neu_ordner: str, dest: str, namen) -> None:
    """(Grok C-21) Python-Fassung einspielen: erst ALLES vollständig neben das Programm legen („….neu-xxxx“), dann nur
       noch umbenennen (alt -> „….alt-xxxx“, neu -> Name), am Ende die alten Teile löschen. Scheitert ein Schritt, wird
       zurückgetauscht – es bleibt nie eine halb kopierte Mischung. Vorher wurde darüber kopiert: alte, inzwischen
       entfernte Dateien blieben liegen, und ein Abbruch mitten im Kopieren hinterließ zwei halbe Versionen."""
    stamp = secrets.token_hex(3)
    vorbereitet = []                                          # (ziel, neu)
    try:
        for name in namen:
            s = os.path.join(neu_ordner, name)
            if not os.path.exists(s): continue
            ziel = os.path.join(dest, name); neu = f"{ziel}.neu-{stamp}"
            (shutil.copytree if os.path.isdir(s) else shutil.copy2)(s, neu)
            vorbereitet.append((ziel, neu))
    except BaseException:
        for _ziel, neu in vorbereitet:
            shutil.rmtree(neu, ignore_errors=True) if os.path.isdir(neu) else _weg(neu)
        raise
    getauscht = []                                            # (ziel, alt oder None)
    try:
        for ziel, neu in vorbereitet:
            alt = None
            if os.path.lexists(ziel):
                alt = f"{ziel}.alt-{stamp}"; os.replace(ziel, alt)
            getauscht.append((ziel, alt))
            os.replace(neu, ziel)
    except BaseException:
        for ziel, alt in reversed(getauscht):                 # zurück auf den alten Stand
            try:
                if os.path.lexists(ziel) and alt: shutil.rmtree(ziel, ignore_errors=True) if os.path.isdir(ziel) else _weg(ziel)
                if alt: os.replace(alt, ziel)
            except OSError:
                pass
        for _ziel, neu in vorbereitet:
            if os.path.lexists(neu): shutil.rmtree(neu, ignore_errors=True) if os.path.isdir(neu) else _weg(neu)
        raise
    for _ziel, alt in getauscht:
        if alt: shutil.rmtree(alt, ignore_errors=True) if os.path.isdir(alt) else _weg(alt)


def _weg(p: str) -> None:
    try: os.remove(p)
    except OSError: pass


def apk_stand_merken(path: str, info: dict) -> None:
    """Android: neben die geladene APK ihren Stand schreiben – im Dateinamen steht nur die Versionsnummer."""
    with open(path + ".stand", "w", encoding="ascii") as f: f.write(str(int(info.get("stand") or 0)))


def _apk_stand(path: str) -> int:
    try:
        with open(path + ".stand", encoding="ascii") as f: return int(f.read(12))
    except (OSError, ValueError):
        return 0


def apk_pending(folder: str) -> Optional[str]:
    """Android: geprüfte APK einer NEUEREN Version (oder gleicher Nummer mit neuerem Stand), die beim letzten Mal geladen
       wurde (wird jetzt installiert). (Grok C-21) Liegen mehrere, gewinnt die höchste Versionsnummer (als Zahlen
       verglichen); ältere werden aufgeräumt."""
    beste = None
    try:
        for n in os.listdir(folder):
            m = re.match(r"Tropfen-(\d+(?:\.\d+){1,3})-android(?:-32bit)?\.apk$", n)   # (3.9.7) auch die 32-Bit-APK
            if not m: continue
            p = os.path.join(folder, n); v = (vtuple(m.group(1)), _apk_stand(p))
            if v[0] < vtuple(VERSION) or (v[0] == vtuple(VERSION) and v[1] <= STAND):
                _weg(p); _weg(p + ".stand"); continue         # alte, schon installierte APK aufräumen
            if beste is None or v > beste[0]:
                if beste is not None: _weg(beste[1]); _weg(beste[1] + ".stand")
                beste = (v, p)
            else:
                _weg(p); _weg(p + ".stand")
    except OSError:
        pass
    return beste[1] if beste else None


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


def sync_extension(rel: Optional[dict], folder: Optional[str] = None, get=_get, state: Optional[dict] = None) -> Optional[str]:
    """Neuere Erweiterung aus dem Release (geprüft wie jedes Paket, siehe angaben) in den festen Ordner bringen. Rückgabe: neue Version."""
    if not rel or is_android() or rel.get("draft") or rel.get("prerelease"): return None
    folder = folder or extension_dir()
    assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", []) if "name" in a}
    name = next((n for n in sorted(assets) if EXT_RX.match(n)), None)
    if not name: return None
    ver = EXT_RX.match(name).group(1)
    have = extension_version(folder)
    if have and vtuple(ver) <= vtuple(have): return None
    sha = angaben(assets, name, str(rel.get("tag_name", "")).lstrip("vV"), {} if state is None else state, get)[0]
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
        # (Grok C-21) tauschen statt löschen-und-kopieren: der Ordner ist nie halb alt, halb neu. Hält Chrome/Edge gerade
        # Dateien darin fest (Windows), bleibt die alte Fassung ganz erhalten – beim nächsten Mal wieder versuchen.
        alt = None
        if os.path.lexists(folder):
            alt = os.path.join(tmp, "alt"); os.replace(folder, alt)
        try:
            os.replace(new, folder)
        except BaseException:
            if alt: os.replace(alt, folder)
            raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return ver
