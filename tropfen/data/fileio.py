"""Daten-Schicht: sicheres (atomares, privates) Schreiben von Dateien."""
import os, secrets


def write_private_file(path: str, data: bytes) -> None:
    """Schreibt ATOMAR und nur für den eigenen Benutzer lesbar (Linux/macOS: Rechte 600; unter Windows gelten die
       Rechte des Ordners): erst in eine temporäre Datei im selben Ordner, auf die Platte zwingen, dann in einem
       Schritt umbenennen. Bricht etwas ab (Absturz, Strom weg), bleibt die alte Datei unverändert erhalten."""
    folder = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(folder, f".{os.path.basename(path)}.{secrets.token_hex(4)}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try: os.remove(tmp)
        except OSError: pass
        raise
