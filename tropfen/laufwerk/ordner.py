"""(3.9.7) Ordner sperren wie BitLocker – der Ordner bleibt, wo er ist.

So geht es:
  • Neben dem Ordner liegt (versteckt) ein Tropfen-Container „<Name>.tropfen.tlw“ – mit dem ganzen Schlüsselbund
    (S1 → S2 → S3), genau wie ein Tropfen-Laufwerk.
  • ENTSPERRT: die Tropfen-Platte ist eingebunden und ihr NTFS-Laufwerk ist genau IN dem Ordner bereitgestellt
    (NTFS-Bereitstellungspunkt – wie in der Datenträgerverwaltung „In folgendem leeren NTFS-Ordner bereitstellen“).
    Explorer und alle Programme sehen ganz normal D:\\Privat\\…
  • GESPERRT: die Platte ist getrennt. Im Ordner liegt nur ein Hinweis (GESPERRT … .txt) und ein Schloss-Symbol;
    Schreiben ist dort verboten, damit nichts Unverschlüsseltes hineingerät.
  • UMWANDELN: Inhalt in den Container kopieren, JEDE Datei vergleichen (SHA-256), erst dann die Originale löschen –
    und nur die, die sich seit dem Kopieren nicht verändert haben. Danach liegen die alten Daten nur noch als „freier
    Platz“ auf dem Laufwerk; auf Wunsch überschreibt „cipher /w“ diesen Platz.

Linux: genauso, nur mit ext4 statt NTFS – das Dateisystem wird genau IN dem Ordner eingehängt (linux.py). Rechte, Zeiten und
Links bleiben erhalten. Nur wo Tropfen nicht selbst einhängen kann (kein pkexec), zeigt es Befehle. Diese Datei enthält
die Teile, die überall gleich sind (prüfen, Bestand, kopieren, vergleichen, Originale löschen, Hinweis setzen); alles
Windows-Eigene steht in windows.py."""
import hashlib, os, re, shutil, stat, sys, time

from tropfen import resources

WIN = sys.platform.startswith("win")
ENDUNG = ".tropfen.tlw"
HINWEIS = "GESPERRT - mit Tropfen entsperren.txt"
DESKTOP_INI = "desktop.ini"
MARKE = "[Tropfen-Ordner]"                     # steht in beiden Hinweis-Dateien: nur EIGENE Dateien werden gelöscht
MIN_GROESSE = 256 << 20
FA_READONLY, FA_HIDDEN, FA_SYSTEM = 0x1, 0x2, 0x4
FA_REPARSE, FA_OFFLINE = 0x400, 0x1000
FA_RECALL = 0x40000 | 0x400000                  # OneDrive & Co.: Datei liegt nur in der Cloud (Platzhalter)


class OrdnerFehler(Exception):
    """Verständliche Meldung, warum es (noch) nicht geht. liste: betroffene Dateien/Ordner (relativ), höchstens 50."""
    def __init__(self, msg: str, liste=None):
        super().__init__(msg)
        self.liste = list(liste or [])[:50]


class OrdnerRest(OrdnerFehler):
    """Alles ist sicher im Container – nur ein paar Originale ließen sich (noch) nicht löschen."""


def normal(pfad: str) -> str:
    """Absoluter Pfad ohne Schrägstrich am Ende (das Laufwerk selbst bleibt „D:\\“)."""
    p = os.path.abspath(str(pfad))
    while len(p) > 3 and p[-1] in "\\/":
        p = p[:-1]
    return p


def _lang(p: str) -> str:
    """Windows: Pfade über 260 Zeichen gehen nur mit „\\\\?\\“ davor."""
    if WIN and not p.startswith("\\\\?\\"):
        return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p
    return p


def container_fuer(ordner: str) -> str:
    o = normal(ordner)
    return os.path.join(os.path.dirname(o), os.path.basename(o) + ENDUNG)


def ordner_fuer(container: str) -> str:
    """Gegenstück dazu: der Ordner zu „<Name>.tropfen.tlw“ – er liegt immer direkt daneben. Leer, wenn die Datei anders heißt."""
    p = normal(container)
    n = os.path.basename(p)
    return p[:-len(ENDUNG)] if n.lower().endswith(ENDUNG) and len(n) > len(ENDUNG) else ""


def container_von(ordner: str) -> str:
    """Der Container zu einem gesperrten Ordner (leer = keiner). Normalerweise liegt er daneben. Wurde nur der Ordner umbenannt
       oder verschoben, nennt der Hinweis darin den alten Ort – der gilt, solange dort kein Ordner mehr steht (sonst ist dieser
       hier bloß eine Kopie)."""
    o = normal(ordner)
    c, h = container_fuer(o), os.path.join(o, HINWEIS)
    if os.path.isfile(_lang(c)):
        return c
    if not eigene_datei(h):
        return ""
    with open(_lang(h), encoding="utf-8-sig", errors="replace") as f:
        m = re.search(r"^Die Daten liegen verschlüsselt in: (.+?)\s*$", f.read(), re.M)
    alt = m.group(1) if m else ""
    for k in (alt, os.path.join(os.path.dirname(o), re.split(r"[\\/]", alt)[-1])):      # am alten Ort – oder hier daneben
        if os.path.isabs(k) and ordner_fuer(k) and os.path.isfile(_lang(k)) and not os.path.lexists(_lang(ordner_fuer(k))):
            return normal(k)
    return ""


def umbenannt_zu(container: str) -> str:
    """Der Ordner zu diesem Container ist weg: Heißt er daneben jetzt nur anders? (Der Hinweis darin nennt den Container.)
       Leer = nicht gefunden oder nicht eindeutig."""
    nc, c = os.path.normcase, normal(container)
    try:
        with os.scandir(_lang(os.path.dirname(c))) as it:
            da = [os.path.join(os.path.dirname(c), d.name) for d in it if d.is_dir(follow_symlinks=False)]
    except OSError:
        return ""
    treffer = [o for o in da if nc(container_von(o)) == nc(c)]
    return treffer[0] if len(treffer) == 1 else ""


def _win() -> bool:
    """Windows-Teile (NTFS-Prüfung, Schloss-Symbol, Schreibschutz) – so, wie das Windows-Modul es meldet."""
    from tropfen.laufwerk import windows as W
    return bool(W.WIN)


def _attr(st) -> int:
    return getattr(st, "st_file_attributes", 0) or 0


SYSTEM_POSIX = ("/bin", "/boot", "/dev", "/etc", "/gnu", "/lib", "/lib32", "/lib64", "/nix", "/ostree", "/proc", "/run", "/sbin", "/snap",
                "/sys", "/usr", "/var", "/System", "/Library")
EIGENES_POSIX = ("/run/media", "/var/home", "/var/mnt", "/var/media", "/var/roothome", "/var/tmp", "/var/folders")      # hier liegen eigene Dateien


def _geschuetzt(o: str) -> str:
    """Ordner, die das System selbst oder Tropfen braucht – nie sperren. Rückgabe: Grund oder ""."""
    nc = os.path.normcase
    tests = []
    if not _win() and not WIN:
        tests += [(g, not any(o.startswith(x + "/") for x in EIGENES_POSIX)) for g in SYSTEM_POSIX]
    for var in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData", "APPDATA",
                "LOCALAPPDATA"):
        v = os.environ.get(var)
        if v:
            tests.append((normal(v), True))
    home = os.path.expanduser("~")
    if home and home != "~":
        tests.append((normal(home), False))                # das Benutzerprofil selbst (nicht seine Unterordner)
    try:
        from tropfen.data.config import config_dir
        tests.append((normal(config_dir()), True))
    except Exception:
        pass
    prog = normal(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    tests.append((prog, True))
    for g, unter in tests:
        if nc(o) == nc(g) or (unter and nc(o).startswith(nc(g) + os.sep)) or nc(g).startswith(nc(o) + os.sep):
            return g
    return ""


def _wolke(o: str) -> str:
    """Liegt der Ordner in einem Cloud-Sync-Ordner (OneDrive, Dropbox, Google Drive, iCloud …)? Rückgabe: dieser."""
    nc = os.path.normcase
    for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        v = os.environ.get(var)
        if v and (nc(o) == nc(normal(v)) or nc(o).startswith(nc(normal(v)) + os.sep)):
            return normal(v)
    teile = normal(o).split(os.sep)
    for i, t in enumerate(teile[:-1] if len(teile) > 1 else []):
        x = t.lower()
        if x.startswith("onedrive") or x in ("dropbox", "google drive", "googledrive", "icloud drive", "iclouddrive",
                                              "box", "pcloud drive", "megasync", "nextcloud", "owncloud"):
            return os.sep.join(teile[:i + 1])
    return ""


def pruefen(ordner: str, bekannte=()) -> dict:
    """Geht dieser Ordner? Wirft OrdnerFehler mit Grund. Rückgabe: {"pfad", "container", "dateien", "ordner",
       "bytes"}. bekannte: Ordner, die schon Tropfen-Ordner sind."""
    o = normal(ordner)
    if not os.path.isdir(o):
        raise OrdnerFehler("Diesen Ordner gibt es nicht.")
    if os.path.dirname(o) == o:
        raise OrdnerFehler("Ein ganzes Laufwerk geht hier nicht – dafür „Laufwerk verschlüsseln“ nehmen.")
    st = os.lstat(o)
    if os.path.islink(o) or _attr(st) & FA_REPARSE or (hasattr(os.path, "isjunction") and os.path.isjunction(o)):
        raise OrdnerFehler("Dieser Ordner ist eine Verknüpfung (Junction, Link oder Bereitstellungspunkt) – bitte den "
                           "echten Ordner wählen.")
    g = _geschuetzt(o)
    if g:
        raise OrdnerFehler(f"Diesen Ordner braucht das System oder Tropfen selbst ({g}) – er kann nicht gesperrt werden.")
    w = _wolke(o)
    if w:
        raise OrdnerFehler(f"Der Ordner liegt in einem Cloud-Ordner ({w}). Beim Sperren sähe der Cloud-Dienst die Dateien "
                           "verschwinden und würde sie auch in der Cloud löschen – bitte einen Ordner außerhalb nehmen "
                           "(oder einen Tropfen-Container dort ablegen).")
    nc = os.path.normcase
    for b in bekannte:
        b = normal(b)
        if nc(b) == nc(o) or nc(o).startswith(nc(b) + os.sep) or nc(b).startswith(nc(o) + os.sep):
            raise OrdnerFehler(f"Hier gibt es schon einen Tropfen-Ordner: {b}")
    c = container_fuer(o)
    if os.path.exists(c):
        raise OrdnerFehler(f"Neben dem Ordner liegt schon {os.path.basename(c)} – der Ordner ist wohl schon gesperrt "
                           "(im Fenster „Laufwerke“ mit „Container hinzufügen…“ einbinden).")
    if _win():
        from tropfen.laufwerk import windows as W
        fs, typ = W.dateisystem_von(o)
        if typ not in ("fest", "wechsel"):
            raise OrdnerFehler("Das geht nur auf Laufwerken in diesem PC (Festplatte, SSD, USB) – nicht im Netzwerk.")
        if fs.upper() != "NTFS":
            raise OrdnerFehler(f"Das geht nur auf NTFS-Laufwerken (hier: {fs or 'unbekannt'}). Für FAT32/exFAT "
                               "einen Container nehmen.")
    n_dat, n_ord, groesse, links, wolke, unlesbar = 0, 0, 0, [], [], []
    posix, fremd, sonder = not _win() and hasattr(os, "getuid"), [], []
    if posix:
        from tropfen.laufwerk import linux as X
        if os.path.ismount(o):
            raise OrdnerFehler("Hier ist ein ganzes Laufwerk eingehängt – bitte einen Ordner darauf wählen.")
        if X.im_netz(o):
            raise OrdnerFehler("Das geht nur auf Laufwerken in diesem PC (Festplatte, SSD, USB) – nicht im Netzwerk.")
        if st.st_uid != os.getuid():
            raise OrdnerFehler("Dieser Ordner gehört einem anderen Benutzer – Tropfen kann nur eigene Ordner sperren.")

    def fehler(ex):
        unlesbar.append(_rel(o, getattr(ex, "filename", "") or ""))
    for wurzel, dirs, files in os.walk(_lang(o), onerror=fehler, followlinks=False):
        for name in list(dirs):
            p = os.path.join(wurzel, name)
            try:
                a = os.lstat(p)
            except OSError:
                unlesbar.append(_rel(o, p)); dirs.remove(name); continue
            if posix and stat.S_ISLNK(a.st_mode):          # Linux/ext4: Links ziehen als Links mit um
                n_dat += 1; dirs.remove(name); continue
            if os.path.islink(p) or _attr(a) & FA_REPARSE:
                links.append(_rel(o, p)); dirs.remove(name); continue
            if posix and a.st_dev != st.st_dev:
                raise OrdnerFehler(f"Im Ordner ist ein anderes Laufwerk eingehängt ({_rel(o, p)}) – bitte erst aushängen.")
            if posix and a.st_uid != st.st_uid:
                fremd.append(_rel(o, p))
            n_ord += 1
        for name in files:
            p = os.path.join(wurzel, name)
            try:
                a = os.lstat(p)
            except OSError:
                unlesbar.append(_rel(o, p)); continue
            if posix:
                if stat.S_ISLNK(a.st_mode):
                    n_dat += 1; continue
                if not stat.S_ISREG(a.st_mode):
                    sonder.append(_rel(o, p)); continue
                if a.st_uid != st.st_uid:
                    fremd.append(_rel(o, p)); continue
                if not os.access(p, os.R_OK):
                    unlesbar.append(_rel(o, p)); continue
            if os.path.islink(p) or _attr(a) & FA_REPARSE:
                links.append(_rel(o, p)); continue
            if _attr(a) & (FA_RECALL | FA_OFFLINE):
                wolke.append(_rel(o, p)); continue
            n_dat += 1
            groesse += a.st_size
    if links:
        raise OrdnerFehler("Im Ordner liegen Verknüpfungen (Links/Junctions) – die könnten auf andere Orte zeigen. Bitte "
                           "erst entfernen:", links)
    if wolke:
        raise OrdnerFehler("Im Ordner liegen Dateien, die nur in der Cloud sind (z. B. OneDrive „nur online“). Bitte "
                           "erst „Immer auf diesem Gerät behalten“ wählen:", wolke)
    if sonder:
        raise OrdnerFehler("Im Ordner liegen Gerätedateien, Pipes oder Sockets – die lassen sich nicht kopieren. Bitte das Programm "
                           "beenden, das sie angelegt hat, oder sie entfernen:", sonder)
    if fremd:
        raise OrdnerFehler("Diese Dateien/Ordner gehören einem anderen Benutzer – Tropfen kann sie nicht mitnehmen:", fremd)
    if unlesbar:
        raise OrdnerFehler("Diese Dateien/Ordner kann Tropfen nicht lesen (keine Rechte?):", unlesbar)
    return {"pfad": o, "container": c, "dateien": n_dat, "ordner": n_ord, "bytes": groesse}


def _rel(wurzel: str, p: str) -> str:
    """Pfad relativ zum Ordner (auch mit „\\\\?\\“ davor und bei einem ganzen Laufwerk „T:\\“)."""
    w, p = normal(wurzel), str(p)
    for x in (_lang(w), w):
        davor = x if x.endswith(os.sep) else x + os.sep      # „T:\\“ endet schon mit dem Schrägstrich
        if p == x:
            return ""
        if p.startswith(davor):
            return p[len(davor):]
    return p


def vorschlag_groesse(info: dict) -> int:
    """Platz für den Inhalt + NTFS-Verwaltung + Luft für Neues (ein Container wächst nicht von selbst)."""
    g = int(info["bytes"] * 1.25) + info["dateien"] * 8192 + info["ordner"] * 4096 + (128 << 20)
    g = max(MIN_GROESSE, g)
    return (g + (1 << 20) - 1) // (1 << 20) * (1 << 20)


def system_ordner(wurzel: str) -> set:
    """Ordner, die Windows selbst auf jedem Laufwerk anlegt (Verwaltung – gesperrt auch für Administratoren – und Papierkorb).
       Sie gehören nicht zum Inhalt. Nur ganz oben auf einem Laufwerk; in einem normalen Ordner ist nichts davon besonders."""
    try:
        if not os.path.ismount(wurzel):
            return set()
        return {n for n in os.listdir(_lang(wurzel)) if n.lower() in ("system volume information", "$recycle.bin")}
    except OSError:
        return set()


def bestand(wurzel: str) -> tuple:
    """({rel_datei: (größe, mtime_ns)}, {rel_ordner}) – ohne Tropfens eigene Hinweis-Dateien. Links (nur Linux) zählen als
       Dateien, auch wenn sie auf einen Ordner zeigen."""
    w = normal(wurzel)
    dateien, ordner = {}, set()
    system = system_ordner(w)
    for d, dirs, files in os.walk(_lang(w), followlinks=False):
        if system and not _rel(w, d):
            dirs[:] = [x for x in dirs if x not in system]
        for name in dirs:
            p = os.path.join(d, name)
            if os.path.islink(p):
                s = os.lstat(p)
                dateien[_rel(w, p)] = (s.st_size, s.st_mtime_ns)
                continue
            ordner.add(_rel(w, p))
        for name in files:
            p = os.path.join(d, name)
            r = _rel(w, p)
            if os.sep not in r and name in (HINWEIS, DESKTOP_INI) and eigene_datei(p):
                continue
            s = os.lstat(p)
            dateien[r] = (s.st_size, s.st_mtime_ns)
    return dateien, ordner


def _hash(p: str) -> str:
    """SHA-256 des Inhalts; bei einem Link (nur Linux) zählt, wohin er zeigt."""
    if os.path.islink(_lang(p)):
        return "Link: " + os.readlink(_lang(p))
    h = hashlib.sha256()
    with open(_lang(p), "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def kopieren(quelle: str, ziel: str, say=print):
    """Alles aus quelle nach ziel (vorhandene, gleiche Dateien bleiben). Windows: robocopy (lange Pfade, Attribute,
       Zeiten, Datenströme); sonst Python. Prüfen tut danach vergleichen()."""
    q, z = normal(quelle), normal(ziel)
    if WIN:
        from tropfen.laufwerk import windows as W
        W.robocopy(q, z, say, ohne=[os.path.join(q, x) for x in sorted(system_ordner(q))])
        return
    paare, doppelt, system = [], {}, system_ordner(q)
    for d, dirs, files in os.walk(q, followlinks=False):
        r = _rel(q, d)
        if system and not r:
            dirs[:] = [x for x in dirs if x not in system]
        zd = os.path.join(z, r) if r else z
        os.makedirs(zd, exist_ok=True)
        os.chmod(zd, 0o700)                                  # erst beschreibbar, die echten Rechte kommen am Ende
        paare.append((d, zd))
        for name in files + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
            if not r and name in (HINWEIS, DESKTOP_INI) and eigene_datei(os.path.join(d, name)):
                continue
            src, dst = os.path.join(d, name), os.path.join(zd, name)
            s = os.lstat(src)
            erste = doppelt.setdefault((s.st_dev, s.st_ino), dst) if s.st_nlink > 1 else dst
            if os.path.lexists(dst):
                t = os.lstat(dst)
                if (t.st_size, t.st_mtime_ns, stat.S_IFMT(t.st_mode)) == (s.st_size, s.st_mtime_ns, stat.S_IFMT(s.st_mode)):
                    continue
                os.remove(dst)
            if erste != dst:                                 # dieselbe Datei unter zwei Namen: bleibt eine Datei
                try:
                    os.link(erste, dst, follow_symlinks=False)
                    continue
                except OSError:                              # z. B. exFAT kennt das nicht: zwei Dateien
                    pass
            shutil.copy2(src, dst, follow_symlinks=False)    # Links bleiben Links; Rechte, Zeiten, Attribute bleiben
    for d, zd in reversed(paare):                            # innere Ordner zuerst: sonst ändert sich die Zeit der äußeren
        shutil.copystat(d, zd)


def vergleichen(quelle: str, ziel: str, dateien: dict, ordner=(), say=None) -> list:
    """Jede Datei aus dem Bestand: gibt es sie im Ziel, gleich groß, gleicher SHA-256? Rückgabe: [(rel, Grund)]."""
    q, z = normal(quelle), normal(ziel)
    if any(os.path.isabs(r) for r in (*dateien, *ordner)):       # sonst würde jede Datei mit sich selbst verglichen
        raise OrdnerFehler("Interner Fehler beim Vergleichen – es wurde nichts gelöscht.")
    falsch, n, gesamt = [], 0, max(1, sum(g for g, _m in dateien.values()))
    fertig = 0
    for r in sorted(ordner):
        if not os.path.isdir(_lang(os.path.join(z, r))):
            falsch.append((r, "Ordner fehlt"))
    for r, (g, _m) in sorted(dateien.items()):
        dst = os.path.join(z, r)
        try:
            if os.lstat(_lang(dst)).st_size != g:
                falsch.append((r, "Größe anders"))
            elif _hash(os.path.join(q, r)) != _hash(dst):
                falsch.append((r, "Inhalt anders"))
        except OSError as ex:
            falsch.append((r, f"nicht lesbar ({ex.strerror or ex})"))
        n += 1
        fertig += g
        if say and n % 200 == 0:
            say(f"Vergleichen … {n}/{len(dateien)} Dateien ({100 * fertig // gesamt} %)")
    return falsch


def sichern(pfad: str):
    """Alles, was für das Laufwerk von pfad noch im Zwischenspeicher liegt, wirklich auf den Datenträger schreiben. Erst danach
       darf die Vorlage gelöscht werden – sonst wären bei einem Stromausfall beide weg."""
    if WIN:
        from tropfen.laufwerk import windows as W
        W.volume_sichern(pfad)
        return
    import ctypes
    f = getattr(ctypes.CDLL(None, use_errno=True), "syncfs", None)
    if f is None:                                            # macOS
        os.sync()
        return
    fd = os.open(pfad, os.O_RDONLY)
    try:
        if f(fd):
            nr = ctypes.get_errno()
            raise OSError(nr, os.strerror(nr), pfad)
    finally:
        os.close(fd)


def originale_loeschen(wurzel: str, dateien: dict, say=None) -> list:
    """Originale löschen – NUR Dateien, die noch genau so sind wie beim Kopieren (Größe + Änderungszeit). Neue oder
       geänderte Dateien bleiben liegen. Rückgabe: was übrig blieb [(rel, Grund)]."""
    w = normal(wurzel)
    rest, gehalten = [], []
    for r, (g, m) in sorted(dateien.items()):
        p = _lang(os.path.join(w, r))
        try:
            s = os.lstat(p)
        except FileNotFoundError:
            continue
        except OSError as ex:
            rest.append((r, f"nicht lesbar ({ex.strerror or ex})")); continue
        if (s.st_size, s.st_mtime_ns) != (g, m):
            rest.append((r, "seit dem Kopieren verändert")); continue
        try:
            if WIN and not s.st_mode & stat.S_IWRITE:        # Windows: schreibgeschützte Dateien lassen sich nicht löschen
                os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
            elif not WIN and not os.access(os.path.dirname(p), os.W_OK):   # Linux: dafür zählt der Ordner darüber
                os.chmod(os.path.dirname(p), 0o700)
            os.remove(p)
        except PermissionError as ex:
            gehalten.append((r, p, ex))
        except OSError as ex:
            rest.append((r, f"nicht löschbar ({ex.strerror or ex})"))
    # Virenscanner und Suchdienst halten Dateien oft nur für einen Augenblick fest: alle zusammen noch ein paar Mal versuchen
    for warte in resources.GEDULD if resources.GEDULDIG else ():
        if not gehalten:
            break
        time.sleep(warte); offen = []
        for r, p, ex in gehalten:
            try: os.remove(p)
            except FileNotFoundError: pass
            except OSError as e2: offen.append((r, p, e2))
        gehalten = offen
    rest += [(r, f"nicht löschbar ({ex.strerror or ex})") for r, _p, ex in gehalten]
    vorhanden, _o = bestand(w)                               # neu Hinzugekommenes bleibt ebenfalls
    rest += [(r, "neu seit dem Kopieren") for r in sorted(vorhanden) if r not in dateien]
    for d, dirs, _files in sorted(os.walk(_lang(w), topdown=False, followlinks=False), key=lambda x: -len(x[0])):
        for name in dirs:
            p = os.path.join(d, name)
            try:
                os.rmdir(p)
            except OSError:
                pass                                         # nicht leer: darin ist etwas übrig (steht schon in rest)
    if say:
        say(f"Originale gelöscht – übrig: {len(rest)}")
    return rest


def ist_leer(ordner: str) -> bool:
    try:
        return not os.listdir(_lang(normal(ordner)))
    except FileNotFoundError:
        return True


def eigene_datei(p: str) -> bool:
    """Ist das eine Hinweis-Datei von Tropfen (und nicht zufällig eine gleich benannte Datei der Person)?"""
    try:
        if os.path.getsize(p) > 8192:
            return False
        with open(_lang(p), "rb") as f:
            raw = f.read()
        for enc in ("utf-16", "utf-8-sig"):
            try:
                if MARKE in raw.decode(enc):
                    return True
            except UnicodeDecodeError:
                pass
    except OSError:
        pass
    return False


def _hinweis_text(container: str) -> str:
    klick = _win()                                            # Rechtsklick auf Ordner gibt es im Windows-Explorer
    return (f"{MARKE}\r\n"
            "Dieser Ordner ist mit Tropfen gesperrt (verschlüsselt mit S1 → S2 → S3).\r\n"
            "Zum Öffnen: " + ("Rechtsklick auf den Ordner → „Tropfen“ → „Ordner entsperren“ – oder " if klick else "") +
            "im Tropfen-Fenster „Laufwerke“ auf „Entsperren“. Dazu braucht es den Schlüsselbund oder den "
            "Wiederherstellungsschlüssel.\r\n"
            f"Die Daten liegen verschlüsselt in: {container}\r\n"
            "Diese Datei NICHT verschieben – solange der Ordner gesperrt ist, kann hier nichts gespeichert werden.\r\n\r\n"
            "This folder is locked with Tropfen (encrypted S1 → S2 → S3). To open it: " +
            ("right-click the folder → “Tropfen” → “Unlock folder”, or " if klick else "") +
            "“Unlock” in the Tropfen “Drives” window.\r\n"
            f"The data is stored encrypted in: {container}\r\n")


def _nur_lesen(ordner: str, an: bool):
    """Linux/macOS: gesperrter Ordner lässt sich nur ansehen (0500), entsperrt gehört er wieder ganz dem Benutzer (0700).
       Seine eigentlichen Rechte liegen im Container: Dort ist die Wurzel des Dateisystems der Ordner."""
    try:
        os.chmod(ordner, 0o500 if an else 0o700)
    except OSError:
        pass


def hinweis_setzen(ordner: str, container: str):
    """Gesperrt: Hinweis-Datei + (Windows) Schloss-Symbol, Ordner schreibgeschützt. Den Ordner gibt es danach sicher."""
    o = normal(ordner)
    os.makedirs(_lang(o), exist_ok=True)
    if not _win() and not WIN:
        _nur_lesen(o, False)
    h = os.path.join(o, HINWEIS)
    if not os.path.exists(h) or eigene_datei(h):
        with open(_lang(h), "w", encoding="utf-8-sig", newline="") as f:
            f.write(_hinweis_text(container))
    if not _win():
        if not WIN:
            _nur_lesen(o, True)                             # damit nichts Unverschlüsseltes hineingerät
        return
    from tropfen.laufwerk import windows as W
    ini = os.path.join(o, DESKTOP_INI)
    if not os.path.exists(ini) or eigene_datei(ini):
        try:
            W.attribute(ini, loeschen=FA_HIDDEN | FA_SYSTEM | FA_READONLY)
        except OSError:
            pass
        with open(_lang(ini), "w", encoding="utf-16", newline="") as f:     # desktop.ini: Unicode = UTF-16
            f.write(f"; {MARKE}\r\n[.ShellClassInfo]\r\nIconResource=%SystemRoot%\\System32\\shell32.dll,47\r\n"
                    "InfoTip=Mit Tropfen gesperrt – Rechtsklick → Tropfen → Ordner entsperren\r\n")
        W.attribute(ini, setzen=FA_HIDDEN | FA_SYSTEM)
    W.attribute(o, setzen=FA_READONLY)                      # Ordner: „angepasst“ (Explorer liest dann desktop.ini)
    W.schreibschutz(o, True)
    W.shell_aktualisieren(o)


def hinweis_entfernen(ordner: str):
    """Vor dem Entsperren: Schreibschutz, Schloss-Symbol und eigene Hinweis-Dateien weg (fremde Dateien bleiben)."""
    o = normal(ordner)
    if not os.path.isdir(_lang(o)):
        return
    if not _win() and not WIN:
        _nur_lesen(o, False)
    if _win():
        from tropfen.laufwerk import windows as W
        W.schreibschutz(o, False)
        try:
            W.attribute(o, loeschen=FA_READONLY)
        except OSError:
            pass
    for name in (HINWEIS, DESKTOP_INI):
        p = os.path.join(o, name)
        if os.path.exists(_lang(p)) and eigene_datei(p):
            if _win():
                from tropfen.laufwerk import windows as W
                try:
                    W.attribute(p, loeschen=FA_HIDDEN | FA_SYSTEM | FA_READONLY)
                except OSError:
                    pass
            os.remove(_lang(p))
    if _win():
        from tropfen.laufwerk import windows as W
        W.shell_aktualisieren(o)


def linux_befehle(ordner: str, teil: str, n: str, neu: bool, t=lambda s: s) -> list:
    """Linux-Zeilen zum Einhängen IM Ordner (statt /mnt/tropfen). neu=True: erst den Inhalt hineinkopieren, vergleichen,
       und nur wenn alles gleich ist, die Originale löschen (&& – bricht beim ersten Fehler ab)."""
    q = "'" + normal(ordner).replace("'", "'\\''") + "'"
    zeilen = []
    if neu:
        zeilen += [t("# Inhalt in den Tropfen-Ordner bringen – Originale werden NUR gelöscht, wenn alles gleich ist:"),
                   f"mkdir -p /mnt/tropfen-neu && mount {teil} /mnt/tropfen-neu",
                   f"rsync -a {q}/ /mnt/tropfen-neu/ && diff -r -q {q} /mnt/tropfen-neu && "
                   f"find {q} -mindepth 1 -delete && umount /mnt/tropfen-neu"]
    zeilen += [t("# Im Ordner einhängen (entsperrt):"), f"mount {teil} {q}", "",
               t("# Sperren – zuerst hier, danach in Tropfen auf „Trennen“ klicken:"),
               f"umount {q}", f"{n} --logout && {n} -o delete"]
    return zeilen
