"""Daten-Schicht (3.9.7): die eigene Unterschrift und die der anderen (Rechenteil: core/signatur.py).

   Datei „unterschriften.json“ neben „schluesselbuende“, mit eingeschaltetem Schutz (data/tresor.py) verschlüsselt (Art „unterschrift“):
     {"format":"tropfen-unterschriften","v":1,"ich":{"geheim":B64(32),"seit":ms}|null,"bekannt":{öffentlicher Teil (hex):{"name":…,"verglichen":bool}}}
   Der Geräte-Sync überträgt beides (data/sync.py). „verglichen“ heißt: Ihr habt die Kennung am Telefon oder nebeneinander verglichen – erst dann ist
   sicher, dass sie wirklich dieser Person gehört."""
import base64, json, os, re, time

from tropfen.core import signatur
from tropfen.data import kontakte, tresor
from tropfen.i18n import t as _t

FORMAT, DATEI, ART = "tropfen-unterschriften", "unterschriften.json", "unterschrift"
MAX = 500
_PK = re.compile(r"[0-9a-f]{64}")


def _pfad(folder: str = None) -> str: return os.path.join(os.path.dirname(kontakte.store_dir(folder)), DATEI)


def saubere(d: dict) -> dict:
    """Geprüfter Inhalt {"ich": {"geheim": bytes, "seit": ms}|None, "bekannt": {pk: {"name","verglichen"}}} – ValueError bei Unsinn."""
    if not isinstance(d, dict) or d.get("format") != FORMAT or not isinstance(d.get("bekannt"), dict): raise ValueError("Die Datei mit den Unterschriften ist beschädigt.")
    ich = d.get("ich")
    if ich is not None:
        try: g = base64.b64decode(ich["geheim"], validate=True)
        except (KeyError, TypeError, ValueError): g = b""
        if len(g) != 32: raise ValueError("Die Datei mit den Unterschriften ist beschädigt.")
        ich = {"geheim": g, "seit": int(ich.get("seit") or 0)}
    bek = {pk: {"name": kontakte.clean_name(str(x.get("name") or "?")), "verglichen": x.get("verglichen") is True}
           for pk, x in list(d["bekannt"].items())[:MAX] if _PK.fullmatch(str(pk)) and isinstance(x, dict)}
    return {"ich": ich, "bekannt": bek}


def laden(folder: str = None) -> dict:
    """TresorZu, wenn gesperrt. Es gibt noch keine Datei: leer."""
    p = tresor.vorhanden(_pfad(folder))
    if not p:
        if tresor.zustand(os.path.dirname(_pfad(folder))) == "zu": raise tresor.TresorZu()
        return {"ich": None, "bekannt": {}}
    try: return saubere(json.loads(tresor.lesen(p, ART, os.path.dirname(p)).decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError): raise ValueError("Die Datei mit den Unterschriften ist beschädigt.") from None


def speichern(d: dict, folder: str = None) -> None:
    p = _pfad(folder); os.makedirs(os.path.dirname(p), exist_ok=True)
    ich = d["ich"] and {"geheim": base64.b64encode(d["ich"]["geheim"]).decode("ascii"), "seit": d["ich"]["seit"]}
    tresor.schreiben(p, (json.dumps({"format": FORMAT, "v": 1, "ich": ich, "bekannt": d["bekannt"]}, ensure_ascii=False, indent=1) + "\n").encode("utf-8"),
                     ART, os.path.dirname(p))


def vorhanden(folder: str = None) -> bool:
    """Gibt es überhaupt eine Datei mit Unterschriften? Geht auch, wenn sie gesperrt ist."""
    return bool(tresor.vorhanden(_pfad(folder)))


def geheim(folder: str = None):
    """Geheimer Teil der eigenen Unterschrift (32 Byte) – None, wenn es noch keine gibt."""
    ich = laden(folder)["ich"]
    return ich["geheim"] if ich else None


def anlegen(folder: str = None) -> str:
    """Neue eigene Unterschrift (ersetzt eine vorhandene). Rückgabe: öffentlicher Teil (hex)."""
    d = laden(folder); d["ich"] = {"geheim": signatur.neu(), "seit": int(time.time() * 1000)}
    speichern(d, folder)
    return signatur.oeffentlich(d["ich"]["geheim"]).hex()


def loeschen(folder: str = None) -> None:
    d = laden(folder); d["ich"] = None; speichern(d, folder)


def merken(pk: str, name: str, verglichen: bool = None, folder: str = None) -> str:
    """Unterschrift eines anderen unter einem Namen merken oder ändern. Rückgabe: der bereinigte Name."""
    if not _PK.fullmatch(pk): raise ValueError("Das ist keine Unterschrift.")
    d = laden(folder); name = kontakte.clean_name(name); alt = d["bekannt"].get(pk)
    if d["ich"] and signatur.oeffentlich(d["ich"]["geheim"]).hex() == pk: raise ValueError("Das ist deine eigene Unterschrift.")
    if any(x["name"].casefold() == name.casefold() for p, x in d["bekannt"].items() if p != pk):
        raise ValueError(f"„{name}“ heißt schon eine andere Unterschrift. Ist sie neu, entferne zuerst die alte – oder nimm einen anderen Namen.")
    if alt is None and len(d["bekannt"]) >= MAX: raise ValueError("Mehr Unterschriften kann sich Tropfen nicht merken.")
    d["bekannt"][pk] = {"name": name, "verglichen": alt["verglichen"] if verglichen is None and alt else bool(verglichen)}
    speichern(d, folder)
    return name


def vergessen(pk: str, folder: str = None) -> None:
    d = laden(folder)
    if d["bekannt"].pop(pk, None): speichern(d, folder)


def zeile(erg: dict, folder: str = None) -> tuple:
    """Ergebnis von signatur.pruefen als Satz: (Text, "ok"|"warn"|"err"). ("", "") ohne Unterschrift."""
    if not erg: return "", ""
    try: d = laden(folder)
    except (ValueError, OSError): d = {"ich": None, "bekannt": {}}
    wer, k = d["bekannt"].get(erg["pk"]), signatur.kennung(erg["pk"])
    if not erg["ok"]: return _t(f"Die Unterschrift stimmt nicht (angeblich {wer['name'] if wer else k}). Jemand hat sie von woanders übernommen oder etwas verändert."), "err"
    wann = time.strftime("%d.%m.%Y %H:%M", time.localtime(min(erg["zeit"] / 1000, 253402214400)))
    if d["ich"] and signatur.oeffentlich(d["ich"]["geheim"]).hex() == erg["pk"]: return _t(f"Von dir unterschrieben, {wann}."), "ok"
    if wer: return _t(f"Unterschrieben von {wer['name']}, {wann}.") if wer["verglichen"] else _t(f"Unterschrieben von {wer['name']}, {wann}. Vergleicht noch die Kennung: {k}"), "ok" if wer["verglichen"] else "warn"
    return _t(f"Unterschrieben am {wann}, aber diese Unterschrift kennst du noch nicht: {k}"), "warn"


def zusammen(ergebnisse: list, von: int, folder: str = None) -> tuple:
    """Satz für viele Dateien auf einmal (ergebnisse: nur die unterschriebenen, von: alle): (Text, Art)."""
    if not ergebnisse: return "", ""
    if von == 1: return zeile(ergebnisse[0], folder)
    try: d = laden(folder)
    except (ValueError, OSError): d = {"ich": None, "bekannt": {}}
    ich = d["ich"] and signatur.oeffentlich(d["ich"]["geheim"]).hex(); zahl, falsch = {}, sum(not e["ok"] for e in ergebnisse)
    for e in ergebnisse:
        if not e["ok"]: continue
        x = d["bekannt"].get(e["pk"]); n = _t("dir") if e["pk"] == ich else x["name"] if x else signatur.kennung(e["pk"]) + " (" + _t("unbekannt") + ")"
        zahl[n] = zahl.get(n, 0) + 1
    satz = _t(f"{len(ergebnisse)} von {von} Dateien sind unterschrieben.")
    if zahl: satz += " " + _t("Von:") + " " + ", ".join(f"{n} ({i})" for n, i in zahl.items()) + "."
    if falsch: satz += " " + _t(f"Bei {falsch} stimmt die Unterschrift nicht.")
    alle_gut = all(e["pk"] == ich or (d["bekannt"].get(e["pk"]) or {}).get("verglichen") for e in ergebnisse)
    return satz, "err" if falsch else "ok" if alle_gut else "warn"
