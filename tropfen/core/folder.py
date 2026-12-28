"""Krypto-Schicht (3.9): ganze Ordner verschlüsseln – beliebig groß (auch viele TB), mit gleichbleibend wenig Speicher.

   Datenstrom (Standard): Der Ordner wird als tar (POSIX/PAX, UTF-8-Namen) Block für Block erzeugt und direkt in einen
   normalen .trpf-Container verschlüsselt – keine Zwischendatei. Die Größe des tar wird vorher exakt berechnet (Kopf-
   zeilen + Daten + Auffüllung), damit die Metadaten wie bei jeder Datei die Gesamtgröße nennen. Metadaten zusätzlich
   „ordner“: true – Tropfen 3.9 entpackt beim Entschlüsseln direkt wieder in einen Ordner (ebenfalls im Strom, in einen
   Temp-Ordner, der erst nach vollständiger Prüfung umbenannt wird). Ältere Tropfen-Versionen, das Discord-Plugin und
   die Web-App liefern die .tar-Datei – mit jedem Packprogramm (7-Zip, tar) zu öffnen.
   Einzeln: jede Datei des Ordners wird für sich zu .trpf (gleiche Ordnerstruktur im Ziel)."""
import collections, os, queue, shutil, stat, tarfile, threading, time

from tropfen.errors import klartext
from tropfen import resources
from tropfen.resources import geduldig

BLOCK = 512


class FolderError(ValueError):
    pass


def _rel(root: str, path: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def lesbar(pfad: str) -> bool:
    try:
        with open(pfad, "rb"): return True
    except OSError: return False


def plan(folder: str):
    """([(TarInfo, Pfad|None)], Gesamtgröße des tar-Stroms, Anzahl Übersprungener, Name, Gesperrte). Nur Ordner und normale Dateien (Verknüpfungen,
       Geräte usw. werden übersprungen und gezählt). Gesperrte: Dateien, die sich gerade nicht öffnen lassen – ein Programm hält sie fest oder das
       Benutzerkonto darf sie nicht lesen. Sie kommen nicht mit, statt den ganzen Ordner aufzuhalten."""
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder): raise FolderError(f"Kein Ordner: {folder}")
    top = os.path.basename(folder.rstrip("/\\")) or "Ordner"
    entries, skipped, total, gesperrt = [], 0, 0, []
    for dirpath, dirnames, filenames in os.walk(folder, followlinks=False):
        dirnames.sort(); filenames.sort()
        keep = []
        for d in dirnames:
            if os.path.islink(os.path.join(dirpath, d)): skipped += 1
            else: keep.append(d)
        dirnames[:] = keep
        rel = _rel(folder, dirpath)
        ti = tarfile.TarInfo(top if rel == "." else f"{top}/{rel}")
        ti.type = tarfile.DIRTYPE; ti.mode = 0o755
        try: ti.mtime = int(os.stat(dirpath).st_mtime)
        except OSError: ti.mtime = int(time.time())
        entries.append((ti, None))
        for fn in filenames:
            p = os.path.join(dirpath, fn)
            try: st = os.lstat(p)
            except OSError: skipped += 1; continue
            if not stat.S_ISREG(st.st_mode): skipped += 1; continue
            if not lesbar(p): gesperrt.append(_rel(folder, p)); continue
            ti = tarfile.TarInfo(f"{top}/{_rel(folder, p)}")
            ti.size = st.st_size; ti.mtime = int(st.st_mtime); ti.mode = 0o644
            entries.append((ti, p))
    for ti, _p in entries:
        total += len(ti.tobuf(tarfile.PAX_FORMAT, "utf-8", "surrogateescape")) + ti.size + (-ti.size % BLOCK)
    total += 2 * BLOCK
    return entries, total, skipped, top, gesperrt


class TarStream:
    """Liest den Ordner als tar-Strom (read(n)) – ohne Zwischendatei, Speicher ~ ein Block. geplant: Ergebnis von plan(), wenn es das schon gibt.
       geaendert: Dateien, in die während des Lesens ein Programm geschrieben hat (davon ist nur drin, was vorher da war)."""

    def __init__(self, folder: str, geplant: tuple = None):
        self.entries, self.size, self.skipped, top, self.gesperrt = geplant or plan(folder)
        self.geaendert = []
        self.name = top + ".tar"
        try: self.mtime = int(os.stat(folder).st_mtime)
        except OSError: self.mtime = int(time.time())
        self.files = sum(1 for _t, p in self.entries if p)
        self._gen = self._produce(); self._teile, self._da = collections.deque(), 0; self._sent = 0

    def _produce(self):
        for ti, p in self.entries:
            yield ti.tobuf(tarfile.PAX_FORMAT, "utf-8", "surrogateescape")
            if p is None: continue
            left = ti.size
            with open(p, "rb") as f:
                vorher = os.fstat(f.fileno())
                while left:
                    b = f.read(min(1 << 20, left))
                    if not b: raise FolderError(f"„{p}“ wurde während des Verschlüsselns kleiner – bitte erneut versuchen.")
                    left -= len(b); yield b
                nachher = os.fstat(f.fileno())
                if nachher.st_size != ti.size or nachher.st_mtime_ns != vorher.st_mtime_ns: self.geaendert.append(ti.name)
            if ti.size % BLOCK: yield b"\0" * (BLOCK - ti.size % BLOCK)
        yield b"\0" * (2 * BLOCK)

    def read(self, n: int) -> bytes:
        while self._da < n:                                     # Stücke sammeln und einmal zusammensetzen (viele kleine Dateien)
            try: b = next(self._gen)
            except StopIteration: break
            self._teile.append(b); self._da += len(b)
        out, k = [], min(n, self._da)
        while k:
            b = self._teile.popleft()
            if len(b) > k: self._teile.appendleft(b[k:]); b = b[:k]
            out.append(b); k -= len(b)
        out = b"".join(out); self._da -= len(out)
        self._sent += len(out)
        if self._sent > self.size: raise FolderError("Ordner hat sich während des Verschlüsselns verändert.")
        return out


class _Pipe:
    """Brücke: Entschlüsseln schreibt Blöcke hinein, ein zweiter Faden liest sie als Datei (tarfile „r|“)."""

    def __init__(self): self.q = queue.Queue(maxsize=8); self.buf = b""; self.eof = False

    def put(self, b): self.q.put(b)

    def read(self, n=-1):
        while not self.eof and (n < 0 or len(self.buf) < n):
            b = self.q.get()
            if b is None: self.eof = True; break
            self.buf += b
        if n < 0: n = len(self.buf)
        out, self.buf = self.buf[:n], self.buf[n:]
        return out


_WIN = os.name == "nt"
_WIN_RESERVIERT = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def _teile(member: tarfile.TarInfo):
    """Pfad-Teile eines Archiv-Eintrags. „..“ und absolute Pfade werden abgelehnt (sie zeigen aus dem Ziel heraus)."""
    name = member.name.replace("\\", "/")
    parts = [x for x in name.split("/") if x not in ("", ".")]
    if not parts or any(x == ".." for x in parts) or name.startswith("/"):
        raise FolderError(f"Unsicherer Pfad im Ordner-Archiv: {member.name!r}")
    return parts


def _name_fuer_hier(x: str, win: bool = None) -> str:
    """(3.9.7, Grok C-07) Ein Namens-Teil so, dass er auf DIESEM System genau so entsteht: Steuerzeichen -> „_“; unter
       Windows außerdem < > : " | ? * -> „_“, Gerätenamen (CON, NUL, COM1 …, auch mit Endung) bekommen „_“ davor,
       Punkte/Leerzeichen am Ende fallen weg (Windows würde sie still entfernen). Vorher wurde ein Ordner „a:b“ von
       Linux überall abgelehnt und „NUL“ unter Windows still verschluckt."""
    win = _WIN if win is None else win
    x = "".join("_" if (ord(c) < 32 or (win and c in '<>:"|?*')) else c for c in x)
    if win:
        x = x.rstrip(". ") or "_"
        if x.split(".")[0].upper() in _WIN_RESERVIERT: x = "_" + x
    return x


def _frei(pfad: str) -> str:
    """Freier Name neben pfad: „name (2).ext“, „name (3).ext“ … – wenn das Dateisystem schon etwas dort hat (bei
       Windows/macOS auch, wenn sich nur Groß/klein unterscheidet: „File.txt“ und „file.txt“ wären dieselbe Datei)."""
    if not os.path.lexists(pfad): return pfad
    stamm, ext = os.path.splitext(pfad)
    n = 2
    while os.path.lexists(f"{stamm} ({n}){ext}"): n += 1
    return f"{stamm} ({n}){ext}"


class FolderSink:
    """Wird von decrypt_file wie eine Datei beschrieben (write) und entpackt den tar-Strom in einen Temp-Ordner;
       finish(ok) benennt ihn um – oder löscht ihn bei jedem Fehler (nichts Halbes bleibt liegen)."""

    def __init__(self, dst: str):
        self.dst = dst
        from tropfen.data.fileio import temp_name
        self.tmp = temp_name(dst)                             # (Grok C-10) kurz – auch bei sehr langen Namen
        os.makedirs(self.tmp)
        self.rechte = stat.S_IMODE(os.stat(self.tmp).st_mode)
        if not _WIN: os.chmod(self.tmp, 0o700)                # solange noch nicht alles geprüft ist, sieht niemand sonst hinein
        self.pipe, self.err, self.count = _Pipe(), None, 0
        self.umbenannt = []                                   # (Archiv-Name, tatsächlicher Name) bei Namens-Doppeln
        self.th = threading.Thread(target=self._run, daemon=True); self.th.start()

    def _ordner(self, teile) -> str:
        """Tatsächlicher Ordner für die Archiv-Ordner teile (umbenannt, wenn dort schon eine DATEI gleichen Namens liegt)."""
        aktuell = self.tmp
        for i in range(1, len(teile) + 1):
            key = tuple(teile[:i])
            if key in self._ordnerkarte:
                aktuell = self._ordnerkarte[key]; continue
            ziel = os.path.join(aktuell, _name_fuer_hier(teile[i - 1]))
            if os.path.lexists(ziel) and not os.path.isdir(ziel): ziel = _frei(ziel)
            os.makedirs(ziel, exist_ok=True)
            self._ordnerkarte[key] = aktuell = ziel
        return aktuell

    def _run(self):
        try:
            self._ordnerkarte = {}
            with tarfile.open(fileobj=self.pipe, mode="r|", encoding="utf-8", errors="surrogateescape") as tf:
                for m in tf:
                    teile = _teile(m)[1:]                     # erster Teil = Name des verschlüsselten Ordners
                    if m.isdir():
                        self._ordner(teile)
                    elif m.isreg():
                        if not teile: raise FolderError(f"Unsicherer Pfad im Ordner-Archiv: {m.name!r}")
                        # (Grok C-07) nie still überschreiben: gibt es den Namen schon (auch nur in anderer Groß-/
                        # Kleinschreibung auf Windows/macOS), bekommt die zweite Datei „ (2)“
                        wunsch = os.path.join(self._ordner(teile[:-1]), _name_fuer_hier(teile[-1]))
                        path = _frei(wunsch)
                        if path != wunsch or os.path.basename(wunsch) != teile[-1]:
                            self.umbenannt.append((m.name, os.path.relpath(path, self.tmp)))
                        src = tf.extractfile(m)
                        with open(path, "xb") as out:
                            shutil.copyfileobj(src, out, 1 << 20)
                        try: os.utime(path, (time.time(), m.mtime))
                        except (OSError, OverflowError, ValueError): pass     # (Grok C-11) unmögliche Zeit: Datei bleibt
                        self.count += 1
            while self.pipe.read(1 << 20): pass                 # Rest (Auffüllung) verbrauchen
        except BaseException as e:
            self.err = e
            try:
                while not self.pipe.eof: self.pipe.read(1 << 20)
            except Exception: pass

    def write(self, b: bytes):
        if self.err: raise FolderError(f"Ordner entpacken: {self.err}")
        self.pipe.put(bytes(b))

    def finish(self, ok: bool):
        self.pipe.put(None); self.th.join()
        if ok and self.err is None:
            try:
                if not _WIN: os.chmod(self.tmp, self.rechte)
                geduldig(os.replace, self.tmp, self.dst)
                return
            except OSError as e:
                # (3.9.7, Grok C-06) Ziel gibt es inzwischen (nicht leer), keine Rechte …: der entpackte KLARTEXT-Ordner
                # darf nicht liegen bleiben – entfernen, dann klar melden
                shutil.rmtree(self.tmp, ignore_errors=True)
                raise FolderError(f"Der Ordner konnte nicht an seinen Platz ({self.dst}): {getattr(e, 'strerror', None) or e} – "
                                  "nichts gespeichert, der entpackte Inhalt wurde wieder entfernt.") from None
        shutil.rmtree(self.tmp, ignore_errors=True)
        if ok and self.err: raise FolderError(f"Ordner entpacken: {self.err}")


def encrypt_folder(folder: str, dst: str, master1: str, master2: str, master3: str, extra=None, geplant: tuple = None, **wahl) -> dict:
    """wahl: alles, was encrypt_file sonst noch kann (schutz, zusatz, teile, unterschrift, mehr, fuellen, angaben)."""
    from tropfen.core.filecrypt import encrypt_file
    src = TarStream(folder, geplant)
    info = encrypt_file(None, dst, master1, master2, master3, extra, compress=False, file_type={"desc": "Ordner (tar)", "compressible": False}, source=src,
                        meta_extra={"ordner": True, "dateien": src.files}, **wahl)
    return dict(info, dateien=src.files, uebersprungen=src.skipped, geaendert=src.geaendert, gesperrt=src.gesperrt)


def encrypt_folder_each(folder: str, out_folder: str, master1: str, master2: str, master3: str, extra=None, log=None, ueberschreiben: bool = False,
                        **wahl) -> dict:
    """Jede Datei einzeln zu .trpf – gleiche Unterordner im Ziel. Alle teilen sich ein S3-Salz: Die langsame Ableitung läuft einmal
       je Ordner statt einmal je Datei (1000 Dateien: Sekunden statt einer halben Stunde). Eine Datei, die sich nicht lesen lässt, hält die anderen
       nicht auf: Sie steht danach in „fehler“ [(Pfad, Grund)]."""
    from tropfen.core.filecrypt import encrypt_file, FILE_EXT
    from tropfen.data.fileio import _im_ordner
    folder = os.path.abspath(folder); out_folder = os.path.abspath(out_folder)
    if _im_ordner(out_folder, folder):                        # auch über eine Verknüpfung oder in anderer Groß-/Kleinschreibung
        raise FolderError("Zielordner darf nicht im Quellordner liegen.")
    if os.path.isdir(out_folder) and os.listdir(out_folder) and not ueberschreiben:
        raise FolderError(f"Im Zielordner liegt schon etwas: {out_folder}. Bitte einen neuen oder leeren Ordner nehmen.")
    n, skipped, salz, pfade, fehler = 0, 0, os.urandom(32), {}, []
    for dirpath, dirnames, filenames in os.walk(folder, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if not os.path.islink(os.path.join(dirpath, d)))
        tgt = os.path.join(out_folder, os.path.relpath(dirpath, folder))
        os.makedirs(tgt, exist_ok=True)
        for fn in sorted(filenames):
            p = os.path.join(dirpath, fn)
            if not os.path.isfile(p) or os.path.islink(p): skipped += 1; continue
            try:
                with resources.bleibt(lambda: n): pfade[p] = encrypt_file(p, os.path.join(tgt, fn + FILE_EXT), master1, master2, master3, extra, salt3=salz, **wahl)["path"]
            except (PermissionError, FileNotFoundError) as e: fehler.append((p, klartext(e))); continue      # gesperrt, nicht lesbar oder gerade gelöscht
            except ValueError as e:                             # ein Programm schreibt gerade hinein; alles andere betrifft jede Datei
                if "während des Verschlüsselns" not in str(e): raise
                fehler.append((p, klartext(e))); continue
            n += 1
            if log: log(f"{n}: {os.path.relpath(p, folder)}")
    if fehler and not n: raise FolderError(fehler[0][1])
    return {"dateien": n, "uebersprungen": skipped, "ziel": out_folder, "pfade": pfade, "fehler": fehler}
