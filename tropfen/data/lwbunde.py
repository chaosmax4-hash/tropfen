"""Welcher gespeicherte Schlüsselbund öffnet welches Laufwerk? (3.9.7)

   Damit Tropfen warnen kann, bevor jemand einen Schlüsselbund löscht oder ersetzt, an dem noch ein Laufwerk oder ein verschlüsselter Ordner
   hängt. Gemerkt werden nur Namen und die Kennung des Laufwerks (die steht auch lesbar in seinem Kopf) – nichts Geheimes und kein Prüfwert der
   Schlüssel. Die Liste kennt nur Laufwerke, die an diesem PC schon einmal mit einem gespeicherten Schlüsselbund offen waren."""
import json, os, time

from tropfen.data.config import config_path
from tropfen.data.fileio import write_private_file
from tropfen.i18n import N_

MAX = 200


def pfad() -> str: return os.path.join(os.path.dirname(os.path.abspath(config_path())), "laufwerke-bunde.json")


def alle() -> dict:
    """{Kennung: {"laufwerk": Name, "bund": Name, "zeit": s}}"""
    try:
        with open(pfad(), encoding="utf-8") as f: d = json.load(f)
    except (OSError, ValueError): return {}
    return {k: v for k, v in d.items() if isinstance(v, dict) and all(isinstance(v.get(x), str) for x in ("laufwerk", "bund"))} if isinstance(d, dict) else {}


def _schreiben(d: dict):
    if len(d) > MAX: d = dict(sorted(d.items(), key=lambda x: x[1].get("zeit", 0), reverse=True)[:MAX])
    try: os.makedirs(os.path.dirname(pfad()), exist_ok=True); write_private_file(pfad(), json.dumps(d, ensure_ascii=False, indent=1).encode("utf-8"))
    except OSError: pass                                         # nur ein Komfort – das Laufwerk geht trotzdem auf


def merken(kennung: str, laufwerk: str, schutz):
    """Nach dem Anlegen oder Entsperren. schutz: Schlüsselbund als dict (mit „name“) – alles andere zählt nicht."""
    name = str(schutz.get("name") or "").strip() if isinstance(schutz, dict) else ""
    if kennung and name: _schreiben({**alle(), kennung: {"laufwerk": str(laufwerk or "")[:200], "bund": name, "zeit": int(time.time())}})


def vergessen(kennung: str):
    d = alle()
    if d.pop(kennung, None): _schreiben(d)


def umbenennen(alt: str, neu: str):
    """Der Schlüsselbund heißt jetzt anders."""
    d, f = alle(), alt.casefold()
    if any(v["bund"].casefold() == f for v in d.values()):
        _schreiben({k: dict(v, bund=neu) if v["bund"].casefold() == f else v for k, v in d.items()})


def mit(bund: str) -> list:
    """Namen der Laufwerke und Ordner, die mit diesem Schlüsselbund aufgehen – neueste zuerst."""
    n = (bund or "").strip().casefold()
    return [v["laufwerk"] or "?" for v in sorted(alle().values(), key=lambda v: v.get("zeit", 0), reverse=True) if v["bund"].casefold() == n]


def warnung(bund: str) -> str:
    """Satz für die Rückfrage vor dem Löschen oder Ersetzen, sonst „“."""
    n = mit(bund)
    if not n: return ""
    was = "„" + "“, „".join(n[:5]) + "“" + (" …" if len(n) > 5 else "")
    return N_(f"Achtung: Dieser Schlüsselbund öffnet {was}. Ohne ihn kommst du nur noch mit dem Wiederherstellungsschlüssel an diese Daten.")
