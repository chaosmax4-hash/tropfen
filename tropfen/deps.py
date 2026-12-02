"""Optionale Abhängigkeiten an EINER Stelle.
   numpy (OFDM-Funkmodem), sounddevice (Live-Audio), pyserial (PTT über die serielle Schnittstelle).
   Alles andere läuft ohne sie. Tests können die Flags umschalten (z. B. deps.HAS_NP = False)."""
import importlib

try:
    import numpy as np
    HAS_NP = True
except ImportError:          # BFSK, Krypto und GUI funktionieren ohne numpy
    np = None
    HAS_NP = False

NUMPY_HINT = "Das OFDM-Funkmodem braucht numpy:  python -m pip install numpy"
SOUNDDEVICE_HINT = "Live-Audio braucht sounddevice:  python -m pip install sounddevice"
SERIAL_HINT = "PTT über die serielle Schnittstelle braucht pyserial:  python -m pip install pyserial"


def _need_numpy():
    if not HAS_NP:
        raise RuntimeError(NUMPY_HINT)


def optional(module: str, hint: str):
    """Importiert ein optionales Modul erst bei Bedarf; fehlt es, gibt es eine klare Meldung mit pip-Befehl."""
    try:
        return importlib.import_module(module)
    except ImportError:
        raise RuntimeError(hint) from None
    except OSError as e:                   # z. B. sounddevice ohne PortAudio-Bibliothek
        raise RuntimeError(f"{hint}  ({e})") from None
