"""Optionale Abhängigkeiten an EINER Stelle.
   numpy (OFDM-Funkmodem), sounddevice (Live-Audio), pyserial (PTT über die serielle Schnittstelle).
   Alles andere läuft ohne sie. Tests können die Flags umschalten (z. B. deps.HAS_NP = False)."""
import importlib, sys

try:
    import numpy as np
    HAS_NP = True
except ImportError:          # BFSK, Krypto und GUI funktionieren ohne numpy
    np = None
    HAS_NP = False

NUMPY_HINT = "Das OFDM-Funkmodem braucht numpy:  python -m pip install numpy"
SOUNDDEVICE_HINT = "Für Live-Funk fehlt das Paket sounddevice:  python -m pip install sounddevice"
SERIAL_HINT = "Für die Sendetaste über die serielle Schnittstelle fehlt pyserial:  python -m pip install pyserial"
if getattr(sys, "frozen", False):          # fertiges Programm (MSI, portabel, AppImage): die Pakete sind drin, pip gibt es nicht
    NUMPY_HINT = "Das OFDM-Funkmodem startet nicht: numpy lässt sich nicht laden. Bitte Tropfen neu installieren."
    SOUNDDEVICE_HINT = "Der Ton lässt sich nicht öffnen. Bitte Tropfen neu installieren oder den PC neu starten."
    SERIAL_HINT = "Die serielle Schnittstelle lässt sich nicht öffnen. Bitte Tropfen neu installieren."


def _need_numpy():
    if not HAS_NP:
        raise RuntimeError(NUMPY_HINT)


def _portaudio_mitgebracht():
    """Fertiges Linux-Programm: sounddevice fragt nur das System nach PortAudio und übersah die mitgebrachte Bibliothek – ohne „apt install“
       ging kein Live-Funk. Gibt es im System keine, bekommt es jetzt die aus dem Paket."""
    import ctypes.util, os
    pfad, suchen = os.path.join(getattr(sys, "_MEIPASS", ""), "libportaudio.so.2"), ctypes.util.find_library
    if not sys.platform.startswith("linux") or not os.path.isfile(pfad) or getattr(suchen, "mitgebracht", False): return
    def finden(name): return suchen(name) or (pfad if name == "portaudio" else None)
    finden.mitgebracht = True; ctypes.util.find_library = finden


def optional(module: str, hint: str):
    """Importiert ein optionales Modul erst bei Bedarf; fehlt es, gibt es eine klare Meldung mit pip-Befehl."""
    if module == "sounddevice": _portaudio_mitgebracht()
    try:
        return importlib.import_module(module)
    except ImportError:
        raise RuntimeError(hint) from None
    except OSError as e:                   # z. B. sounddevice ohne PortAudio-Bibliothek
        if "portaudio" in str(e).lower() and sys.platform.startswith("linux"):
            raise RuntimeError("Für Live-Funk fehlt die Bibliothek PortAudio:  sudo apt install libportaudio2  (Fedora: portaudio, Arch: "
                               "portaudio)") from None
        raise RuntimeError(f"{hint}  ({e})") from None
