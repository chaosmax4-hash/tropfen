"""Gemeinsame Fehlerklassen aller Schichten und verständliche Sätze für Fehler des Betriebssystems."""
import errno, os


# =====================================================================================================
# Krypto-Backends
# =====================================================================================================
class CryptoError(ValueError):
    """Authentifizierung/Entschlüsselung fehlgeschlagen (einheitlich, unabhängig vom Backend)."""


class IntegrityError(ValueError):
    """Struktur passt nicht zu Master/Datum (oder Daten beschädigt)."""


class DecodeError(ValueError):
    """Entschlüsselung fehlgeschlagen – die Meldung sagt konkret, an welcher Stelle."""


class Verfallen(DecodeError):
    """Richtig entschlüsselt, aber nicht mehr zu öffnen: Frist vorbei oder nur für einmal gedacht (core/angaben.py). Ein anderer Schlüsselbund hilft nicht."""


class OFDMNotFound(ValueError):
    """Kein lesbarer OFDM-Rahmen im Audio (dann ist es vermutlich BFSK)."""


class Cancelled(Exception):
    """Vom Benutzer abgebrochen (kein Fehler – wird in der Oberfläche nur gemeldet). Was bis dahin fertig war und bleibt: fertig (so viele Dateien), geloescht (so
       viele verglichene Originale), liegt (Pfad einer angefangenen Verschlüsselung, core/fortsetzen.py)."""
    fertig, geloescht, liegt = 0, 0, ""


class OFDMError(ValueError):
    """OFDM-Rahmen sicher erkannt (Kopf gelesen), Nutzdaten aber nicht fehlerfrei rekonstruierbar."""


# =====================================================================================================
# Meldungen des Betriebssystems in Klartext
# =====================================================================================================
_NETZ = "Keine Verbindung. Prüfe das Internet und die Adresse und versuche es noch einmal."
_STUMM = "Die Gegenseite antwortet nicht. Prüfe das Internet und versuche es noch einmal."
_FEHLT, _ZU, _BENUTZT, _VOLL, _GROSS, _SCHREIB, _PLATTE, _LANG, _NAME, _DA, _WEG = range(11)
_ERRNO = {errno.ENOENT: _FEHLT, errno.ENOTDIR: _FEHLT, errno.EACCES: _ZU, errno.EPERM: _ZU, errno.EBUSY: _BENUTZT, errno.ETXTBSY: _BENUTZT, errno.ENOSPC: _VOLL,
          errno.EFBIG: _GROSS, errno.EROFS: _SCHREIB, errno.EIO: _PLATTE, errno.ENAMETOOLONG: _LANG, errno.EEXIST: _DA, errno.ENODEV: _WEG, errno.ENXIO: _WEG}
_ERRNO.update({getattr(errno, "EDQUOT", -1): _VOLL, getattr(errno, "ESTALE", -2): _WEG})
_WIN = {2: _FEHLT, 3: _FEHLT, 5: _ZU, 1314: _ZU, 32: _BENUTZT, 33: _BENUTZT, 39: _VOLL, 112: _VOLL, 223: _GROSS, 19: _SCHREIB, 23: _PLATTE, 1117: _PLATTE, 1392: _PLATTE,
        206: _LANG, 123: _NAME, 80: _DA, 183: _DA, 15: _WEG, 21: _WEG, 53: _WEG, 55: _WEG, 67: _WEG, 1167: _WEG}


def klartext(e) -> str:
    """Fehler → Satz für Menschen. Das Betriebssystem meldet sich mit Nummern und oft auf Englisch („[Errno 13] Permission denied: …“);
       hier steht stattdessen, was los ist und was hilft. Tropfens eigene Meldungen bleiben, wie sie sind."""
    import socket, ssl
    grund = getattr(e, "reason", None)
    if isinstance(grund, BaseException) and not isinstance(e, UnicodeError): return klartext(grund)      # urllib: „<urlopen error …>“
    if isinstance(e, MemoryError): return "Zu wenig freier Arbeitsspeicher. Schließe andere Programme und versuche es noch einmal."
    if isinstance(e, ssl.SSLError): return "Die sichere Verbindung kam nicht zustande. Prüfe Datum und Uhrzeit dieses Geräts und versuche es noch einmal."
    if isinstance(e, socket.gaierror) or type(e).__name__ == "URLError": return _NETZ
    if isinstance(e, TimeoutError) and (e.errno is not None or str(e) in ("", "timed out", "The read operation timed out", "The write operation timed out")): return _STUMM
    if isinstance(e, ConnectionError) and e.errno is not None: return _NETZ
    nr, win = getattr(e, "errno", None), getattr(e, "winerror", None)
    if not isinstance(e, OSError) or (nr is None and win is None): return str(e) or type(e).__name__
    if nr in (errno.ENETUNREACH, errno.EHOSTUNREACH, errno.ENETDOWN): return _NETZ
    pfad = e.filename if isinstance(e.filename, str) else os.fsdecode(e.filename) if isinstance(e.filename, bytes) else ""
    name = os.path.basename(pfad.rstrip("/\\")) or pfad
    if name.endswith(".tmp"): name = os.path.basename(os.path.dirname(pfad)) or pfad      # Tropfens Zwischendatei: gemeint ist der Ordner
    art = _WIN.get(win, _ERRNO.get(nr))
    if nr == errno.EISDIR: return f"„{name}“ ist ein Ordner, keine Datei." if name else "Das ist ein Ordner, keine Datei."
    if art == _FEHLT: return f"„{name}“ gibt es nicht (mehr) – vielleicht verschoben, umbenannt oder gelöscht." if name else "Die Datei oder der Ordner fehlt."
    if art == _ZU:
        return (f"Kein Zugriff auf „{name}“. Vielleicht ist es schreibgeschützt oder gerade in einem anderen Programm offen, oder dein Benutzerkonto darf das hier nicht."
                if name else "Kein Zugriff: Dein Benutzerkonto darf das hier nicht.")
    if art == _BENUTZT: return f"„{name}“ ist gerade in einem anderen Programm geöffnet. Schließe es und versuche es noch einmal." if name else "Ein anderes Programm benutzt das gerade."
    if art == _VOLL: return "Der Speicherplatz reicht nicht. Schaffe Platz oder wähle ein anderes Laufwerk."
    if art == _GROSS: return "Die Datei ist zu groß für dieses Laufwerk. Viele USB-Sticks (FAT32) erlauben höchstens 4 GB je Datei."
    if art == _SCHREIB: return "Das Laufwerk ist schreibgeschützt."
    if art == _PLATTE: return "Das Laufwerk meldet einen Lese- oder Schreibfehler. Prüfe Kabel und Anschluss und sichere deine Daten."
    if art == _LANG: return "Der Name oder der Pfad ist zu lang. Wähle einen kürzeren Namen oder einen Ordner weiter oben."
    if art == _NAME: return f"„{name}“ ist hier kein erlaubter Name." if name else "Dieser Name ist hier nicht erlaubt."
    if art == _DA: return f"„{name}“ gibt es schon." if name else "Diesen Namen gibt es schon."
    if art == _WEG: return "Das Laufwerk oder der Netzwerkordner ist gerade nicht erreichbar."
    return f"Das System meldet: {e.strerror or e} („{name}“)" if name else f"Das System meldet: {e.strerror or e}"
