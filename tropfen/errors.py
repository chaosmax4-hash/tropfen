"""Gemeinsame Fehlerklassen aller Schichten."""


# =====================================================================================================
# Krypto-Backends
# =====================================================================================================
class CryptoError(ValueError):
    """Authentifizierung/Entschlüsselung fehlgeschlagen (einheitlich, unabhängig vom Backend)."""


class IntegrityError(ValueError):
    """Struktur passt nicht zu Master/Datum (oder Daten beschädigt)."""


class DecodeError(ValueError):
    """Entschlüsselung fehlgeschlagen – die Meldung sagt konkret, an welcher Stelle."""


class OFDMNotFound(ValueError):
    """Kein lesbarer OFDM-Rahmen im Audio (dann ist es vermutlich BFSK)."""


class Cancelled(Exception):
    """Vom Benutzer abgebrochen (kein Fehler – wird in der Oberfläche nur gemeldet)."""


class OFDMError(ValueError):
    """OFDM-Rahmen sicher erkannt (Kopf gelesen), Nutzdaten aber nicht fehlerfrei rekonstruierbar."""
