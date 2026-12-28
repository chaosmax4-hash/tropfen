"""Wartezeit nach falschen Versuchen (3.9.7, Grok 16): Dreimal darf man sich vertippen. Danach lässt Tropfen den nächsten Versuch erst nach 5 Sekunden zu und
   verdoppelt die Zeit mit jedem weiteren, bis zu 15 Minuten. Das gilt für das Passwort der gespeicherten Schlüsselbunde und für jedes Laufwerk einzeln.

   Ehrlich gesagt: Das bremst jemanden, der kurz an deinem Gerät sitzt und rät. Wer die Dateien mitnimmt, rechnet mit eigenen Programmen – dagegen helfen
   nur ein gutes Passwort und die absichtlich langsame Schlüsselableitung.

   Der Stand liegt im Einstellungsordner (versuche.json) und überlebt einen Neustart. Für Laufwerke steht dort nur eine Prüfsumme ihrer Kennung. Discord,
   Web-App und Erweiterung rechnen genauso (discord/src/bremse.js)."""
import hashlib, json, os, threading, time

FREI, ERSTE_S, HOECHSTENS_S, VERGESSEN_S = 3, 5, 900, 86400       # nach einem Tag ohne Versuch fängt alles von vorn an
NAME = "versuche.json"
_LOCK = threading.Lock()


class Bremst(ValueError):
    """Zu viele falsche Versuche: Erst warten."""


def _pfad() -> str:
    from tropfen.data.config import config_path
    return os.path.join(os.path.dirname(config_path()), NAME)


def _laden(jetzt: float) -> dict:
    """{Name: [Anzahl, Zeitpunkt des letzten]} – alles Unlesbare und Alte fehlt darin"""
    try:
        with open(_pfad(), encoding="utf-8") as f: d = json.load(f)
        return {k: [int(n), min(float(t), jetzt)] for k, (n, t) in d.items() if jetzt - float(t) < VERGESSEN_S}      # eine verstellte Uhr verlängert nichts
    except (OSError, ValueError, TypeError, AttributeError): return {}


def _speichern(d: dict):
    from tropfen.data.fileio import write_private_file
    try: os.makedirs(os.path.dirname(_pfad()), exist_ok=True); write_private_file(_pfad(), json.dumps(d).encode())
    except OSError: pass                                          # geht es hier nicht, gilt die Bremse eben nur in Gedanken nicht


def laufwerk(uuid: str) -> str: return "laufwerk:" + hashlib.sha256(b"Tropfen/Versuche|" + str(uuid).encode()).hexdigest()[:16]


def _zeit(n: int) -> float: return 0.0 if n < FREI else min(HOECHSTENS_S, ERSTE_S * 2.0 ** min(n - FREI, 20))


def anzahl(was: str) -> int:
    """So viele falsche Versuche seit dem letzten richtigen"""
    return _laden(time.time()).get(was, (0, 0))[0]


def rest(was: str) -> int:
    """So viele Sekunden muss man noch warten (0 = gleich)."""
    jetzt = time.time(); n, t = _laden(jetzt).get(was, (0, 0.0))
    return max(0, int(-(-(t + _zeit(n) - jetzt) // 1)))


def satz(was: str) -> str:
    """„Der nächste Versuch geht in …“ oder „“"""
    s = rest(was)
    return "" if not s else f"Der nächste Versuch geht in {s} Sekunden." if s < 90 else f"Der nächste Versuch geht in {-(-s // 60)} Minuten."


def pruefen(was: str):
    """Vor jedem Versuch von Hand. Wirft Bremst, solange man warten muss."""
    from tropfen.i18n import N_
    s = satz(was)
    if s: raise Bremst(N_("Zu viele falsche Versuche.") + "\n" + s)


def ergebnis(was: str, gut: bool):
    """Nach dem Versuch: Ein richtiger löscht den Zähler, ein falscher zählt."""
    with _LOCK:
        jetzt = time.time(); d = _laden(jetzt); alt = d.pop(was, None)
        if not gut: d[was] = [(alt[0] if alt else 0) + 1, jetzt]
        if d or alt: _speichern(d)
