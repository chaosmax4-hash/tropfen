"""Krypto-Schicht (3.9): ganze Ordner verschlüsseln – beliebig groß (auch viele TB), mit gleichbleibend wenig Speicher.

   Datenstrom (Standard): Der Ordner wird als tar (POSIX/PAX, UTF-8-Namen) Block für Block erzeugt und direkt in einen
   normalen .trpf-Container verschlüsselt – keine Zwischendatei. Die Größe des tar wird vorher exakt berechnet (Kopf-
   zeilen + Daten + Auffüllung), damit die Metadaten wie bei jeder Datei die Gesamtgröße nennen. Metadaten zusätzlich
   „ordner“: true – Tropfen 3.9 entpackt beim Entschlüsseln direkt wieder in einen Ordner (ebenfalls im Strom, in einen
   Temp-Ordner, der erst nach vollständiger Prüfung umbenannt wird). Ältere Tropfen-Versionen, das Discord-Plugin und
   die Web-App liefern die .tar-Datei – mit jedem Packprogramm (7-Zip, tar) zu öffnen.
   Einzeln: jede Datei des Ordners wird für sich zu .trpf (gleiche Ordnerstruktur im Ziel)."""
import os, queue, secrets, shutil, stat, tarfile, threading, time

BLOCK = 512


class FolderError(Exception):
    pass


def _rel(root: str, path: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def plan(folder: str):
    """[(TarInfo, Pfad|None)], Gesamtgröße des tar-Stroms. Nur Ordner und normale Dateien (Verknüpfungen,
       Geräte usw. werden übersprungen und gezählt)."""
    folder = os.path.abspath(folder)
    if not os.path.isdir(folder): raise FolderError(f"Kein Ordner: {folder}")
    top = os.path.basename(folder.rstrip("/\\")) or "Ordner"
    entries, skipped, total = [], 0, 0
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
            ti = tarfile.TarInfo(f"{top}/{_rel(folder, p)}")
            ti.size = st.st_size; ti.mtime = int(st.st_mtime); ti.mode = 0o644
            entries.append((ti, p))
    for ti, _p in entries:
        total += len(ti.tobuf(tarfile.PAX_FORMAT, "utf-8", "surrogateescape")) + ti.size + (-ti.size % BLOCK)
    total += 2 * BLOCK
    return entries, total, skipped, top


class TarStream:
    """Liest den Ordner als tar-Strom (read(n)) – ohne Zwischendatei, Speicher ~ ein Block."""

    def __init__(self, folder: str):
        self.entries, self.size, self.skipped, top = plan(folder)
        self.name = top + ".tar"
        try: self.mtime = int(os.stat(folder).st_mtime)
        except OSError: self.mtime = int(time.time())
        self.files = sum(1 for _t, p in self.entries if p)
        self._gen = self._produce(); self._buf = b""; self._sent = 0

    def _produce(self):
        for ti, p in self.entries:
            yield ti.tobuf(tarfile.PAX_FORMAT, "utf-8", "surrogateescape")
            if p is None: continue
            left = ti.size
            with open(p, "rb") as f:
                while left:
                    b = f.read(min(1 << 20, left))
                    if not b: raise FolderError(f"„{p}“ wurde während des Verschlüsselns kleiner – bitte erneut versuchen.")
                    left -= len(b); yield b
            if ti.size % BLOCK: yield b"\0" * (BLOCK - ti.size % BLOCK)
        yield b"\0" * (2 * BLOCK)

    def read(self, n: int) -> bytes:
        while len(self._buf) < n:
            try: self._buf += next(self._gen)
            except StopIteration: break
        out, self._buf = self._buf[:n], self._buf[n:]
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


def _safe(member: tarfile.TarInfo, top_dir: str) -> str:
    name = member.name.replace("\\", "/")
    parts = [x for x in name.split("/") if x not in ("", ".")]
    if not parts or any(x == ".." for x in parts) or name.startswith("/") or ":" in parts[0]:
        raise FolderError(f"Unsicherer Pfad im Ordner-Archiv: {member.name!r}")
    bad = '<>:"|?*' if os.name == "nt" else ""
    parts = ["".join("_" if (c in bad or ord(c) < 32) else c for c in x) for x in parts]
    return os.path.join(top_dir, *parts[1:]) if len(parts) > 1 else top_dir


class FolderSink:
    """Wird von decrypt_file wie eine Datei beschrieben (write) und entpackt den tar-Strom in einen Temp-Ordner;
       finish(ok) benennt ihn um – oder löscht ihn bei jedem Fehler (nichts Halbes bleibt liegen)."""

    def __init__(self, dst: str):
        self.dst = dst
        self.tmp = os.path.join(os.path.dirname(os.path.abspath(dst)), f".{os.path.basename(dst)}.{secrets.token_hex(4)}.tmp")
        os.makedirs(self.tmp)
        self.pipe, self.err, self.count = _Pipe(), None, 0
        self.th = threading.Thread(target=self._run, daemon=True); self.th.start()

    def _run(self):
        try:
            with tarfile.open(fileobj=self.pipe, mode="r|", encoding="utf-8", errors="surrogateescape") as tf:
                for m in tf:
                    path = _safe(m, self.tmp)
                    if m.isdir():
                        os.makedirs(path, exist_ok=True)
                    elif m.isreg():
                        os.makedirs(os.path.dirname(path), exist_ok=True)
                        src = tf.extractfile(m)
                        with open(path, "wb") as out:
                            shutil.copyfileobj(src, out, 1 << 20)
                        try: os.utime(path, (time.time(), m.mtime))
                        except OSError: pass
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
            os.replace(self.tmp, self.dst)
        else:
            shutil.rmtree(self.tmp, ignore_errors=True)
            if ok and self.err: raise FolderError(f"Ordner entpacken: {self.err}")


def encrypt_folder(folder: str, dst: str, stage: int, master2: str, master3: str = "", extra=None,
                   master1: str = None) -> dict:
    from tropfen.core.filecrypt import encrypt_file
    src = TarStream(folder)
    info = encrypt_file(None, dst, stage, master2, master3, extra, compress=False,
                        file_type={"desc": "Ordner (tar)", "compressible": False}, source=src,
                        meta_extra={"ordner": True, "dateien": src.files}, master1=master1)
    return dict(info, dateien=src.files, uebersprungen=src.skipped)


def encrypt_folder_each(folder: str, out_folder: str, stage: int, master2: str, master3: str = "", extra=None,
                        log=None, master1: str = None) -> dict:
    """Jede Datei einzeln zu .trpf – gleiche Unterordner im Ziel."""
    from tropfen.core.filecrypt import encrypt_file, FILE_EXT
    folder = os.path.abspath(folder); out_folder = os.path.abspath(out_folder)
    if out_folder == folder or out_folder.startswith(folder + os.sep):
        raise FolderError("Zielordner darf nicht im Quellordner liegen.")
    n = skipped = 0
    for dirpath, dirnames, filenames in os.walk(folder, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if not os.path.islink(os.path.join(dirpath, d)))
        tgt = os.path.join(out_folder, os.path.relpath(dirpath, folder))
        os.makedirs(tgt, exist_ok=True)
        for fn in sorted(filenames):
            p = os.path.join(dirpath, fn)
            if not os.path.isfile(p) or os.path.islink(p): skipped += 1; continue
            encrypt_file(p, os.path.join(tgt, fn + FILE_EXT), stage, master2, master3, extra, master1=master1)
            n += 1
            if log: log(f"{n}: {os.path.relpath(p, folder)}")
    return {"dateien": n, "uebersprungen": skipped, "ziel": out_folder}
