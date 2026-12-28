"""Protokoll und zuletzt benutzte Dateien (3.9.7, Grok 11 und 40) – beides nur auf Wunsch, von sich aus schreibt Tropfen nichts mit.

   Eingetragen wird, WAS geschah und WANN: entsperrt und womit, gesperrt, falsche Versuche, Geräte-Sync, Schlüsselbunde angelegt oder gelöscht, Updates – und, wenn
   man auch das möchte, welche Dateien man mit welchem Schlüsselbund ver- oder entschlüsselt hat. Nie eingetragen werden Schlüssel, Passwörter und Texte.

   Weil auch das etwas über einen verrät, geht es nur, wenn die gespeicherten Schlüsselbunde geschützt sind („Schützen…“): Das Protokoll liegt dann genauso
   verschlüsselt da (data/tresor.py). Was geschieht, während alles gesperrt ist, wartet im Arbeitsspeicher bis zum Entsperren. Schaltet man den Schutz aus,
   wird es gelöscht. Discord, Web-App und Erweiterung machen es genauso (discord/src/protokoll.js)."""
import json, os, threading, time

from tropfen.data.fileio import write_private_file
from tropfen.i18n import N_

NAME, ART, MAX = "protokoll.trpk", "protokoll", 1000
# Art → Aufschrift. Die Arten der zweiten Zeile sind Dateien und brauchen den zweiten Haken
WAS = {"auf": N_("Entsperrt"), "zu": N_("Gesperrt"), "falsch": N_("Falsche Versuche"), "sync": N_("Geräte-Sync"), "bund_neu": N_("Schlüsselbund gespeichert"), "bund_weg": N_("Schlüsselbund gelöscht"),
       "update": N_("Update eingespielt"), "leer": N_("Protokoll geleert"), "ver": N_("Verschlüsselt"), "ent": N_("Entschlüsselt")}
DATEI = ("ver", "ent")
_LOCK, _WARTEN = threading.Lock(), []


def _pfad(ordner: str = None) -> str:
    from tropfen.data import tresor
    return os.path.join(tresor.tresor_ordner(ordner), NAME)


def an(art: str = "auf") -> bool:
    """Soll das eingetragen werden? (Einstellungen „protokoll“ und „protokoll_dateien“)"""
    from tropfen.data.config import load_config
    c = load_config(); return bool(c.get("protokoll")) and (art not in DATEI or bool(c.get("protokoll_dateien")))


def eintragen(art: str, text: str = "", ordner: str = None, **mehr):
    """text: ein Name oder ein Satz von Tropfen (wird beim Anzeigen übersetzt). mehr: pfad und bund bei Dateien. Wirft nie: Das Protokoll hält nichts auf."""
    from tropfen.data import tresor
    try:
        if art not in WAS or not an(art): return
        with _LOCK:
            _WARTEN.append(dict({k: str(v)[:1000] for k, v in mehr.items() if v}, t=int(time.time()), art=art, text=str(text)[:300])); del _WARTEN[:-200]
            z = tresor.zustand(ordner)
            if z == "aus": _WARTEN.clear()                                   # ohne Schutz wird nichts mitgeschrieben
            if z != "offen": return
            alles = _laden(ordner) + _WARTEN; _speichern(alles[-MAX:], ordner); _WARTEN.clear()
    except (OSError, ValueError): pass


def _laden(ordner) -> list:
    from tropfen.data import tresor
    try:
        with open(_pfad(ordner), "rb") as f: b = f.read(8 << 20)
        l = json.loads(tresor.auspacken(b, ART, ordner))
    except (OSError, ValueError): return []                   # noch keins, beschädigt oder von einem früheren Schutz
    return [e for e in l if isinstance(e, dict) and e.get("art") in WAS and isinstance(e.get("t"), int)] if isinstance(l, list) else []


def _speichern(l: list, ordner):
    from tropfen.data import tresor
    write_private_file(_pfad(ordner), tresor.verpacken(json.dumps(l, ensure_ascii=False).encode("utf-8"), ART, ordner))


def lesen(ordner: str = None) -> list:
    """Neueste zuerst. TresorZu, solange gesperrt ist."""
    from tropfen.data import tresor
    if tresor.zustand(ordner) == "zu": raise tresor.TresorZu()
    with _LOCK: return list(reversed(_laden(ordner)))


def zuletzt(n: int = 8, ordner: str = None) -> list:
    """Die letzten Dateien, jede nur einmal."""
    aus, da = [], set()
    try: l = lesen(ordner)
    except ValueError: return []
    for e in l:
        if e["art"] in DATEI and e.get("pfad") and (e["art"], e["pfad"]) not in da: da.add((e["art"], e["pfad"])); aus.append(e)
        if len(aus) == n: break
    return aus


def leeren(ordner: str = None, ganz: bool = False):
    """ganz: auch ohne den Eintrag, dass es geleert wurde (Protokoll oder Schutz ausgeschaltet)"""
    with _LOCK:
        _WARTEN.clear()
        try: os.remove(_pfad(ordner))
        except OSError: pass
    if not ganz: eintragen("leer", ordner=ordner)
