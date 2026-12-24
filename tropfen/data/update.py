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
     mac       macOS, Tropfen.app (Zip mit der App)                               → beim Beenden die App tauschen (3.9.7)
     None      Git-Arbeitskopien, das ausgepackte Linux-tar.gz und eine Mac-App, die nicht ersetzt werden darf: nur Hinweis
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
import hashlib, json, os, platform, re, secrets, shutil, stat, subprocess, sys, tempfile, time, urllib.request, zipfile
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


def mac_app() -> str:
    """Ordner der laufenden Mac-App (…/Tropfen.app), wenn sie sich ersetzen lässt. Nicht, solange macOS sie aus einem versteckten,
       schreibgeschützten Ordner startet: So macht es das mit frisch geladenen Apps, bis man sie nach „Programme“ zieht."""
    app = os.path.dirname(os.path.dirname(program_dir()))
    ok = sys.platform == "darwin" and app.endswith(".app") and "/AppTranslocation/" not in app and os.access(os.path.dirname(app), os.W_OK) and os.access(app, os.W_OK)
    return app if ok else ""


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
    if getattr(sys, "frozen", False): return "mac" if mac_app() else None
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
    if k == "mac" or k is None and sys.platform == "darwin" and getattr(sys, "frozen", False):      # None: nur Hinweis – aber mit dem richtigen Stand
        return f"Tropfen-{ver}-macos-{'arm64' if platform.machine() == 'arm64' else 'x64'}.zip"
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
    state["angebot"] = sha or ""                          # ein schon geladenes, dort ersetztes Paket wird nicht mehr eingespielt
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


def zustand(c: dict) -> dict:
    """Gemerktes aus den Einstellungen für check()/holen()."""
    m = re.fullmatch(r"([0-9a-f]{64}) (\d{1,3})", str(c.get("update_paket") or ""))
    return {"geprueft": c.get("update_geprueft", 0), "paket": [m.group(1), int(m.group(2))] if m else None,
            "unterschrieben": c.get("update_unterschrieben") is True}


def zustand_merken(c: dict, st: dict) -> None:
    c["update_geprueft"] = st.get("geprueft", 0)
    if st.get("paket"): c["update_paket"] = f"{st['paket'][0]} {min(st['paket'][1], 999)}"
    if st.get("unterschrieben"): c["update_unterschrieben"] = True


def holen(st: dict, k: Optional[str], gehabt: Optional[tuple] = None, sha: Optional[str] = None, laden: bool = True,
          ordner: Optional[str] = None) -> tuple:
    """Nachsehen und, wenn es etwas Neueres gibt, laden, prüfen, vorbereiten und aufschreiben. Ohne Oberfläche: das Hauptfenster und das
       Fenster „Laufwerke“ benutzen es im Hintergrund. gehabt: (Nummer, Stand), was schon geladen ist, sha: seine Prüfsumme.
       → (info oder None, Pfad oder None, wurde das schon Geladene verworfen?)"""
    info, pfad, weg = check(st, force=True), None, False
    if sha and st.get("angebot", sha) != sha:                 # im Release ersetzt oder zurückgezogen
        verwerfen(); weg, gehabt = True, None
    if info and gehabt == (info["version"], info.get("stand", 0)): return None, None, weg
    if info and laden and can_auto() and info.get("asset") and info.get("sha256"):
        pfad = download(info, folder=ordner)
        if k == "android": apk_stand_merken(pfad, info)
        pfad = prepare(pfad, k); eingespielt(st, info)
        if pfad and k != "android": merken(info, pfad, k)     # gilt auch nach einem Neustart noch
    return info, pfad, weg


def aufraeumen(stunden: float = 24) -> int:
    """(Grok C-21) Alte Update-Ordner „tropfen-update-*“ entfernen: im Temp-Ordner und (portable Windows-Fassung) neben dem
       Programm. Nur ältere als `stunden`; das aufgeschriebene, noch nicht eingespielte Update (merken) bleibt. Rückgabe: Anzahl."""
    n, grenze = 0, time.time() - stunden * 3600
    behalten = os.path.normcase((_lesen(BEREIT) or _lesen(LAEUFT) or {}).get("ordner", ""))
    for wo in (tempfile.gettempdir(), program_dir()):
        try:
            namen = os.listdir(wo)
        except OSError:
            continue
        for name in namen:
            p = os.path.join(wo, name)
            try:
                if _update_ordner(p) and os.path.normcase(p) != behalten and os.path.getmtime(p) < grenze:
                    shutil.rmtree(p, ignore_errors=True); n += 1
            except OSError:
                pass
    return n


def _update_ordner(p: str) -> bool:
    """Von Tropfen angelegter Update-Ordner (nur solche werden je gelöscht)."""
    return os.path.basename(p).startswith("tropfen-update-") and os.path.isdir(p) and not os.path.islink(p)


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
    return kind() in ("msi", "portable", "appimage", "quelle", "mac", "android")


# ------------------------------------------------------------------ Einspielen
def _safe_extract(zf: zipfile.ZipFile, dest: str):
    root = os.path.realpath(dest)
    for m in zf.infolist():
        target = os.path.realpath(os.path.join(dest, m.filename))
        if not (target == root or target.startswith(root + os.sep)): raise ValueError("Update: ungültiger Pfad im Paket")
    zf.extractall(dest)


def _mit_rechten(zf: zipfile.ZipFile, dest: str):
    """Wie _safe_extract, aber mit Verweisen und Ausführ-Rechten (die lässt Python weg – eine Mac-App startet ohne sie nicht)."""
    root, verweise = os.path.realpath(dest), []
    innen = lambda x: os.path.realpath(x).startswith(root + os.sep)
    for m in zf.infolist():
        art, p = m.external_attr >> 16, os.path.join(root, *m.filename.split("/"))
        if m.is_dir(): continue
        if ".." in m.filename.split("/") or m.filename.startswith("/") or not innen(os.path.dirname(os.path.join(p, "x"))): raise ValueError("Update: ungültiger Pfad im Paket")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if stat.S_ISLNK(art):
            z = zf.read(m).decode("utf-8")
            if os.path.isabs(z) or not innen(os.path.join(os.path.dirname(p), z)): raise ValueError("Update: ungültiger Pfad im Paket")
            os.symlink(z, p); verweise.append(p); continue
        with zf.open(m) as von, open(p, "xb") as nach: shutil.copyfileobj(von, nach, 1 << 20)
        os.chmod(p, 0o755 if art & 0o111 else 0o644)
    # (Grok N-3) Ein später angelegter Verweis kann das Ziel eines früheren verschieben. Geschrieben wird dadurch nie nach draußen (jeder Ordner
    # wird vor dem Schreiben aufgelöst), aber auch ein Verweis, der am Ende hinauszeigt, gehört in keine App.
    if not all(innen(p) for p in verweise): raise ValueError("Update: ungültiger Pfad im Paket")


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
    if k == "mac":
        out = os.path.join(os.path.dirname(path), "neu"); app = os.path.join(out, "Tropfen.app")
        if os.path.islink(out): os.remove(out)                    # Rest eines abgebrochenen Versuchs: ganz neu anfangen
        shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
        try:
            with zipfile.ZipFile(path) as zf: _mit_rechten(zf, out)
            if not os.access(os.path.join(app, "Contents", "MacOS", "Tropfen"), os.X_OK): raise ValueError("Update: Paket hat nicht den erwarteten Inhalt.")
        except BaseException:
            shutil.rmtree(out, ignore_errors=True); raise
        os.remove(path)                                           # das Zip ist ausgepackt
        return app
    if k in ("portable", "quelle"):
        out = os.path.join(os.path.dirname(path), "neu")
        if k == "portable": out = os.path.join(_daneben(), "neu")
        try:
            with zipfile.ZipFile(path) as zf: _safe_extract(zf, out)
            subs = [os.path.join(out, x) for x in os.listdir(out)]
            src = subs[0] if len(subs) == 1 and os.path.isdir(subs[0]) else out      # Zip mit EINEM Hauptordner
            marker = "Tropfen.exe" if k == "portable" else "Tropfen.pyw"
            if not os.path.isfile(os.path.join(src, marker)): raise ValueError("Update: Paket hat nicht den erwarteten Inhalt.")
        except BaseException:
            if k == "portable": shutil.rmtree(os.path.dirname(out), ignore_errors=True)
            raise
        if k == "portable" and _update_ordner(os.path.dirname(path)): shutil.rmtree(os.path.dirname(path), ignore_errors=True)   # das Zip ist ausgepackt
        return src
    return path


def _daneben() -> str:
    """Portable Fassung: Ordner für die neue Fassung DIREKT neben der alten (gleiches Laufwerk). Dorthin wird entpackt, solange
       Tropfen noch läuft; beim Beenden wird nur noch umbenannt. Wer dabei den USB-Stick zieht oder den PC ausschaltet, hat
       weiter die ganze alte Fassung – früher wurde beim Beenden sekundenlang darüber kopiert.
       Nicht mit tempfile.mkdtemp: Python erlaubt solche Ordner unter Windows nur dem eigenen Konto, und beim Umbenennen nehmen die
       Dateien diese Rechte mit. Auf einem Stick käme dann an einem anderen PC niemand mehr an sie heran."""
    d = os.path.join(program_dir(), "tropfen-update-" + secrets.token_hex(4)); os.mkdir(d)
    if sys.platform.startswith("win"):
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(d, 2)           # versteckt
    return d


# (3.9.7) Ein geladenes, geprüftes Update steht in einer kleinen Datei neben den Einstellungen, bis es eingespielt ist. So
# muss es nach einem Neustart nicht noch einmal geladen werden, und das Fenster „Laufwerke“ (eigener Prozess, dieselben
# Programmdateien) weiß auch davon. Das Windows-Skript benennt BEREIT in LAEUFT um, sobald es wirklich anfängt: Das kann nur
# einem Skript gelingen, und der nächste Start sieht, ob ein Versuch danebenging.
BEREIT, LAEUFT, VERSUCHE = "update-bereit.json", "update-laeuft.json", 3


def _merkdatei(name: str) -> str:
    from tropfen.data.config import config_path
    return os.path.join(os.path.dirname(config_path()), name)


def _lesen(name: str) -> Optional[dict]:
    try:
        with open(_merkdatei(name), encoding="utf-8") as f: d = json.loads(f.read(4096))
        return d if isinstance(d, dict) and all(isinstance(d.get(x), str) for x in ("art", "pfad", "ordner", "programm", "version", "sha256")) \
            and all(isinstance(d.get(x), int) for x in ("stand", "versuche")) else None
    except (OSError, ValueError):
        return None


def _schreiben(d: dict) -> None:
    from tropfen.data.fileio import write_private_file
    write_private_file(_merkdatei(BEREIT), json.dumps(d, ensure_ascii=False).encode("utf-8"))


def merken(info: dict, pfad: str, k: str) -> dict:
    """Vorbereitetes Update (Rückgabe von prepare) aufschreiben. Ein älteres, nie eingespieltes wird dabei entfernt."""
    ordner = pfad
    while not os.path.basename(ordner).startswith("tropfen-update-") and os.path.dirname(ordner) != ordner: ordner = os.path.dirname(ordner)
    d = {"art": k, "pfad": pfad, "ordner": ordner, "programm": program_dir(), "version": info["version"],
         "stand": int(info.get("stand") or 0), "sha256": info["sha256"], "versuche": 0}
    verwerfen(ausser=ordner); _schreiben(d)
    return d


def verwerfen(ausser: str = "") -> None:
    """Aufgeschriebenes Update vergessen und seine Dateien löschen."""
    for name in (BEREIT, LAEUFT):
        d = _lesen(name)
        if d and d["ordner"] != ausser and _update_ordner(d["ordner"]): shutil.rmtree(d["ordner"], ignore_errors=True)
        _weg(_merkdatei(name))


def bereit() -> Optional[dict]:
    """Das aufgeschriebene Update, wenn es zu diesem Programm gehört und noch nicht eingespielt ist (sonst None; Erledigtes
       wird aufgeräumt). Nach drei misslungenen Versuchen wird es vergessen."""
    laeuft = _lesen(LAEUFT); d = laeuft or _lesen(BEREIT)
    if not d or os.path.normcase(d["programm"]) != os.path.normcase(program_dir()): return None     # z. B. MSI und portable Fassung auf einem PC
    if (vtuple(d["version"]), d["stand"]) <= (vtuple(VERSION), STAND) or not os.path.exists(d["pfad"]):
        verwerfen(); return None                              # angekommen (oder die Dateien sind weg)
    if laeuft:
        if wird_eingespielt(): return None
        d["versuche"] += 1
        if d["versuche"] >= VERSUCHE: verwerfen(); return None
        _schreiben(d); _weg(_merkdatei(LAEUFT))
    return d


def wird_eingespielt() -> bool:
    """Hat ein Skript in den letzten fünf Minuten angefangen? Dann nichts anfassen und nichts noch einmal laden."""
    try:
        return 0 <= time.time() - os.path.getmtime(_merkdatei(LAEUFT)) < 300
    except OSError:
        return False


def beim_beenden(neustart: Optional[list] = None) -> bool:
    """Aufgeschriebenes Update einspielen, sobald dieses Tropfen zu ist. Python-Fassung: gleich hier (alle Module sind geladen);
       Windows-Programm: ein kleines Skript wartet, bis keine Tropfen.exe mehr läuft. neustart: danach wieder starten, mit diesen
       Angaben. Rückgabe: etwas zu tun?"""
    d = bereit()
    if not d: return False
    if d["art"] == "quelle":
        os.replace(_merkdatei(BEREIT), _merkdatei(LAEUFT))
        _tauschen(d["pfad"], d["programm"], ("tropfen", "tools", "docs", "Tropfen.pyw", "LIESMICH.txt", "pyproject.toml", "LICENSE"))
        verwerfen(); return True
    if d["art"] == "mac":
        ziel = mac_app()
        if not ziel: return False
        os.replace(_merkdatei(BEREIT), _merkdatei(LAEUFT))
        app_tauschen(d["pfad"], ziel); verwerfen(); return True
    if d["art"] not in ("msi", "portable") or not sys.platform.startswith("win"): return False
    if d["art"] == "msi" and _summe(d["pfad"]) != d["sha256"]: verwerfen(); return False       # liegt vielleicht seit Tagen im Temp-Ordner
    bat = os.path.join(tempfile.mkdtemp(prefix="tropfen-update-"), "tropfen-update.cmd")
    with open(bat, "w", encoding="utf-8", newline="") as f: f.write(win_skript(d, os.path.dirname(_merkdatei(BEREIT)), neustart))
    # /s und doppelte Anführungszeichen: so bleibt auch ein Pfad mit & oder Klammern heil. Eigene, unsichtbare Konsole: ohne
    # Konsole (DETACHED) ginge für jeden Befehl kurz ein schwarzes Fenster auf. Arbeitsordner: keiner, der ersetzt wird.
    cmd = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "cmd.exe")
    subprocess.Popen(f'"{cmd}" /d /s /c ""{bat}""', close_fds=True, cwd=tempfile.gettempdir(), creationflags=0x08000000 | 0x00000200)
    return True


def app_tauschen(neu: str, app: str) -> None:
    """Mac: die alte App zur Seite, die neue an ihren Platz, dann die alte weg. Klappt etwas nicht, steht die alte wieder da."""
    alt = os.path.join(os.path.dirname(app), "." + os.path.basename(app) + "-alt-" + secrets.token_hex(4))
    os.rename(app, alt)
    try:
        shutil.move(neu, app)                                         # anderes Laufwerk: kopieren (mit Rechten und Verweisen)
    except BaseException:
        shutil.rmtree(app, ignore_errors=True); os.rename(alt, app); raise
    shutil.rmtree(alt, ignore_errors=True)


def vor_dem_start(neustart: list) -> bool:
    """Fenster „Laufwerke“ beim Anmelden (Windows): Es läuft meist bis zum Herunterfahren, „beim Beenden“ käme also nie. Darum wird
       hier zuerst eingespielt; das Skript startet Tropfen danach wieder. True: dieses Tropfen soll sich gleich beenden."""
    if os.environ.pop("TROPFEN_NACH_UPDATE", ""): return False          # kommt gerade vom Skript – nie im Kreis
    return kind() in ("msi", "portable") and beim_beenden(neustart)


def _summe(pfad: str) -> str:
    h = hashlib.sha256()
    try:
        with open(pfad, "rb") as f:
            for stueck in iter(lambda: f.read(1 << 20), b""): h.update(stueck)
    except OSError:
        return ""
    return h.hexdigest()


def win_skript(d: dict, ort: str, neustart: Optional[list] = None, runden: int = 120) -> str:
    """Windows-Skript: warten, bis sich Tropfen.exe zum Schreiben öffnen lässt – dann läuft keins mehr, auch kein Laufwerke-Fenster
       (dieselbe Datei). Vorher wird nichts angefasst; bleibt etwas länger als zwei Minuten offen, versucht es das nächste Beenden.
       ort: Ordner der Einstellungen, dort liegt BEREIT.
         msi       Windows Installer still aufrufen (er macht selbst alles rückgängig, wenn etwas schiefgeht)
         portable  Teil für Teil: alt -> „alt“, neu -> an seinen Platz. Nur Umbenennen auf demselben Laufwerk, das dauert
                   Millisekunden. Klemmt ein Teil (z. B. Virenscanner), geht alles zurück und beginnt von vorn, höchstens fünfmal.
                   Den Ordner mit den alten Teilen löscht es ganz zum Schluss, wenn nötig in mehreren Anläufen."""
    q = lambda p: '"' + p.replace("%", "%%") + '"'                      # im Skript beginnt mit % ein Platzhalter
    j = lambda *t: q("\\".join([t[0].rstrip("\\"), *t[1:]]))              # „E:\\“ (USB-Stick) + Name
    prog, neu, alt = d["programm"], d["pfad"], d["ordner"].rstrip("\\") + "\\alt"
    exe = j(prog, "Tropfen.exe")
    if neustart is not None: runden = min(runden, 20)                   # beim Anmelden nicht lange aufhalten
    s32 = '"%SystemRoot%\\System32\\'                                    # immer die Werkzeuge von Windows, egal was im PATH vorn steht
    z = ["@echo off", f'{s32}chcp.com" 65001 >nul', "set N=0", "set V=0", "set WEG=",
         ":warte", "set /a N+=1", f"if %N% gtr {runden} goto ende",
         f'{s32}ping.exe" -n 2 127.0.0.1 >nul',                         # eine Sekunde (timeout braucht eine Tastatur)
         f"if not exist {exe} goto ende",
         f"2>nul (>>{exe} (call )) || goto warte",
         f"ren {j(ort, BEREIT)} {q(LAEUFT)} 2>nul || goto ende",        # gelingt nur einem Skript
         f">>{j(ort, LAEUFT)} echo."]                                   # Uhrzeit der Datei = jetzt (siehe wird_eingespielt)
    if d["art"] == "msi":
        z += [f'start "" /wait {s32}msiexec.exe" /i {q(neu)} /passive /norestart']
    else:
        teile = sorted(os.listdir(neu), key=lambda n: (n == "Tropfen.exe", n))          # das Programm selbst zuletzt
        z += [":tausch", f"md {q(alt)} 2>nul"]
        for n in teile:
            z += [f"if exist {j(prog, n)} move /y {j(prog, n)} {q(alt)} >nul 2>nul || goto zurueck",
                  f"move /y {j(neu, n)} {j(prog, '')} >nul 2>nul || goto zurueck"]
        z += ["set WEG=20", "goto ende", ":zurueck"]
        for n in reversed(teile):
            z += [f"if not exist {j(neu, n)} move /y {j(prog, n)} {q(neu)} >nul 2>nul",
                  f"if exist {j(alt, n)} move /y {j(alt, n)} {j(prog, '')} >nul 2>nul"]
        z += ["set /a V+=1", "if %V% geq 5 goto ende", f'{s32}ping.exe" -n 4 127.0.0.1 >nul', "goto tausch"]
    z += [":ende"]
    if neustart is not None: z += ["set TROPFEN_NACH_UPDATE=1", f'if exist {exe} start "" {exe} ' + " ".join(neustart)]
    if d["art"] != "msi":
        z += [":weg", "if not defined WEG goto schluss", f"rd /s /q {q(d['ordner'])} 2>nul", f"if not exist {q(d['ordner'])} goto schluss",
              "set /a WEG-=1", "if %WEG% leq 0 goto schluss", f'{s32}ping.exe" -n 2 127.0.0.1 >nul', "goto weg", ":schluss"]
    z += ['(goto) 2>nul & rd /s /q "%~dp0"']                          # das Skript räumt sich selbst weg („(goto)“ beendet es, der Rest läuft noch)
    return "\r\n".join(z) + "\r\n"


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
