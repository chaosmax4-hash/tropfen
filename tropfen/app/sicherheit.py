"""Sicherheits-Übersicht (3.9.7): schaut nach, was an DIESEM Tropfen schon sicher ist und was noch offen – ohne etwas zu ändern
   oder ins Internet zu gehen. Dieselbe Liste zeigen die Seite „Einstellungen“ (PC und Handy), „tropfen sicherheit“ in der
   Kommandozeile und – für ihre eigenen Einstellungen – das Discord-Plugin, die Web-App und die Browser-Erweiterung.

   punkte(…) → [Punkt, …]; Punkt = {"stufe": "ok" | "warn" | "err" | "info", "titel": …, "text": …, "tat": Name einer Aktion oder ""}.
   „info“ ist kein Mangel (zum Beispiel: Geräte-Sync nicht eingerichtet)."""
from tropfen.app.jobs import DEFAULT_EXTRA3, DEFAULT_MASTER1, DEFAULT_MASTER2, DEFAULT_MASTER3
from tropfen.core.backends import _AES_BACKEND, _HAS_ARGON2, _HAS_SCRYPT, _HAS_X
from tropfen.core.keys import MITTEL, SCHWACH, estimate_bits, s3_bits
from tropfen.core.linkkeys import HAS_KEM
from tropfen.core.primitives import nfkc
from tropfen.data import kontakte, sync, systemplatte, tresor
from tropfen.i18n import N_, t as _t


def _punkt(stufe, titel, text, tat=""):
    return {"stufe": stufe, "titel": _t(titel), "text": _t(text), "tat": tat}


def _schluessel(m1, m2, m3, extra, gewuerfelt=frozenset()):
    if m2 == DEFAULT_MASTER2 and m3 == DEFAULT_MASTER3 and extra in ("", DEFAULT_EXTRA3):
        return _punkt("err", "Schlüssel", "Das sind die Standard-Schlüssel. Sie stehen öffentlich im Programm: Jeder mit Tropfen kann mitlesen.",
                      "bund_neu")
    werte = [(n, b) for n, b in (("Master S1", estimate_bits(m1, m1 in gewuerfelt)), ("Master S2", estimate_bits(m2, m2 in gewuerfelt)),
                                 ("Master S3", s3_bits(m3, extra, m3 in gewuerfelt, extra in gewuerfelt)[0]))]
    offen = [n for (n, _b), std in zip(werte, (m1 == DEFAULT_MASTER1, m2 == DEFAULT_MASTER2, m3 == DEFAULT_MASTER3 and extra in ("", DEFAULT_EXTRA3))) if std]
    if offen: return _punkt("err", "Schlüssel", _t(f"{', '.join(offen)}: noch der öffentliche Standard-Wert."), "schluessel")
    name, bit = min(werte, key=lambda x: x[1])
    if bit < SCHWACH: return _punkt("err", "Schlüssel", _t(f"{name} ist leicht zu erraten (≈ {bit:.0f} Bit). Würfeln ist viel besser als Ausdenken."), "schluessel")
    if bit < MITTEL: return _punkt("warn", "Schlüssel", _t(f"{name} könnte stärker sein (≈ {bit:.0f} Bit). Am besten würfeln."), "schluessel")
    return _punkt("ok", "Schlüssel", _t(f"Stark – der schwächste hat ≈ {bit:.0f} Bit."))


_MASTER = ("Master S1", "Master S2", "Master S3")


def _werte(*master) -> list:
    """Wie Tropfen sie benutzt (Unicode-Regel NFKC); None = leer oder unbrauchbar (halbe Zeichen)."""
    aus = []
    for x in master:
        try: aus.append(nfkc(x) if x else None)
        except ValueError: aus.append(None)
    return aus


def gleich_in_sich(m1: str, m2: str, m3: str) -> str:
    """Steht derselbe Schlüssel in zwei Feldern? Satz oder „“."""
    w = _werte(m1, m2, m3)
    gleiche = [n for i, n in enumerate(_MASTER) if w[i] is not None and w.count(w[i]) > 1]
    if not gleiche: return ""
    namen = "Master S1, S2 und S3" if len(gleiche) == 3 else " und ".join(gleiche)
    return _t(f"{namen} sind gleich. Jede Schicht braucht ihren eigenen Schlüssel – am besten würfeln.")


def _gleiche(m1: str, m2: str, m3: str, bunde: list):
    """Derselbe Schlüssel an zwei Stellen: Wird er an einer bekannt, ist auch die andere offen. bunde: [(Name, S1, S2, S3, Zusatz)]. None = alles
       verschieden (dann braucht die Übersicht dafür keine Zeile)."""
    satz = gleich_in_sich(m1, m2, m3)
    if satz: return _punkt("warn", "Gleiche Schlüssel", satz, "schluessel")
    werte, paare = [(b[0], _werte(*b[1:4]) + [b[4] or ""]) for b in bunde], []
    for i, (a, x) in enumerate(werte):
        for b, y in werte[i + 1:]:
            gemeinsam = [n for n, u, v in zip(_MASTER, x, y) if u is not None and u == v]
            if len(gemeinsam) == 3 and x[3] == y[3]: paare.append(_t(f"„{a}“ und „{b}“ sind derselbe Schlüsselbund."))
            elif gemeinsam: paare.append(_t(f"„{a}“ und „{b}“ haben denselben {gemeinsam[0]}. Wer den einen Schlüsselbund bekommt, kennt damit einen Teil des anderen."))
    if not paare: return None
    return _punkt("warn", "Gleiche Schlüssel", paare[0] + (" " + _t(f"Dazu {len(paare) - 1} weitere.") if len(paare) > 1 else ""), "schluessel")


def _alle(kontakt_ordner: str) -> list:
    try: return [(name, d["s1_master"], d["s2_master"], d["s3_master"], d["extra_text"]) for name, d in kontakte.alle(kontakt_ordner)]
    except (OSError, ValueError): return []


ALT_MONATE, SEHR_ALT = 12, 24


def _alter(kontakt_ordner: str):
    """Wie lange gibt es den ältesten gespeicherten Schlüsselbund schon? None, solange keiner ein Jahr alt ist."""
    alt = (0, "")
    try:
        for name, _pw, pfad in kontakte.list_all(kontakt_ordner): alt = max(alt, (kontakte.monate_alt(kontakte.erstellt(pfad)), name))
    except (OSError, ValueError): return None
    if alt[0] < ALT_MONATE: return None
    return _punkt("warn" if alt[0] >= SEHR_ALT else "info", "Alter der Schlüssel", _t(
        f"„{alt[1]}“ ist seit {alt[0]} Monaten derselbe. Ein neuer begrenzt den Schaden, falls ihn doch einmal jemand bekommen hat."), "schluessel")


def _stufe(until: int):
    return {1: _punkt("err", "Schutz", "Eingestellt ist nur S1. Das tarnt, verschlüsselt aber nicht wirklich.", "stufe3"),
            2: _punkt("ok", "Schutz", "S1 + S2: sicher verschlüsselt. Noch stärker wäre S3.", "stufe3"),
            3: _punkt("ok", "Schutz", "S1 + S2 + S3: die höchste Stufe.")}[until]


def _gespeicherte(ordner: str, kontakt_ordner: str):
    try: z = tresor.zustand(ordner)
    except ValueError as e: return _punkt("err", "Gespeicherte Schlüsselbunde", str(e), "schuetzen")
    if z == "offen": return _punkt("ok", "Gespeicherte Schlüsselbunde", "Auf diesem Gerät verschlüsselt.")
    if z == "zu": return _punkt("ok", "Gespeicherte Schlüsselbunde", "Verschlüsselt und im Moment gesperrt.", "schuetzen")
    try: n = len(kontakte.list_all(kontakt_ordner))
    except (OSError, ValueError): n = 0
    if not n: return _punkt("info", "Gespeicherte Schlüsselbunde", "Noch keiner gespeichert.")
    return _punkt("warn", "Gespeicherte Schlüsselbunde", "Sie liegen lesbar auf diesem Gerät. Wer an deine Dateien kommt, hat deine Schlüssel.",
                  "schuetzen")


def _sync(kontakt_ordner: str, geschuetzt: bool):
    try: d = sync.load_device(kontakt_ordner)
    except (OSError, ValueError): d = {}
    pw = d.get("pw") or ""
    if not (pw or any((d.get("ziele") or {}).values())):
        return _punkt("info", "Geräte-Sync", "Nicht eingerichtet. Damit bleiben deine Schlüsselbunde auf allen Geräten gleich.", "sync")
    if pw and estimate_bits(pw) < SCHWACH:
        return _punkt("err", "Geräte-Sync", "Das Sync-Passwort ist leicht zu erraten – damit ließe sich der ganze Tresor öffnen.", "sync")
    if pw and not geschuetzt:
        return _punkt("warn", "Geräte-Sync", "Eingerichtet, aber das gemerkte Sync-Passwort liegt lesbar auf diesem Gerät.", "schuetzen")
    return _punkt("ok", "Geräte-Sync", "Eingerichtet; am Ablageort liegen nur verschlüsselte Daten.")


def _platte(nachsehen: bool):
    """Festplatte mit dem System (data/systemplatte.py). None: Dieses Gerät verrät es nicht"""
    x = systemplatte.lage() if nachsehen else systemplatte.zuletzt()
    return x and _punkt(x[0], N_("Speicher dieses Geräts") if systemplatte._HANDY() else N_("Festplatte dieses Geräts"), x[1], "festplatte" if x[2] else "")


def _updates(c: dict):
    wahl = c.get("updates", "auto")
    if wahl == "aus": return _punkt("warn", "Updates", "Ausgeschaltet. Sicherheits-Verbesserungen kommen so nicht bei dir an.", "updates")
    if wahl == "hinweis": return _punkt("ok", "Updates", "Tropfen sagt Bescheid; eingespielt wird erst, wenn du es willst.")
    return _punkt("ok", "Updates", "Kommen von selbst, aber nur mit der echten Tropfen-Unterschrift.")


def _bausteine():
    fehlt = [n for n, da in (("Argon2id", _HAS_ARGON2), ("scrypt", _HAS_SCRYPT), ("XChaCha20-Poly1305", _HAS_X), ("AES-256", _AES_BACKEND is not None)) if not da]
    if fehlt: return _punkt("err", "Verschlüsselungs-Bausteine", _t(f"Es fehlt: {', '.join(fehlt)}. Siehe Hilfe: „Häufige Fragen“."))
    if not HAS_KEM:
        return _punkt("warn", "Verschlüsselungs-Bausteine", "Alles da – nur der quantensichere Teil des Schlüsseltauschs (ML-KEM) fehlt auf diesem Gerät.")
    return _punkt("ok", "Verschlüsselungs-Bausteine", "Alles da, auch der quantensichere Schlüsseltausch für die Direktverbindung.")


def punkte(m1: str, m2: str, m3: str, extra: str, until: int, einstellungen: dict, ordner: str, gewuerfelt=frozenset(), platte: bool = True) -> list:
    """Alle Prüfpunkte. ordner = Einstellungsordner (dort liegen die gespeicherten Schlüsselbunde). platte: nach der Festplatte sehen (kann kurz dauern) – sonst gilt, was zuletzt herauskam"""
    import os
    kd = os.path.join(ordner, kontakte.DIR_NAME)
    try: geschuetzt = tresor.zustand(ordner) != "aus"
    except ValueError: geschuetzt = False
    return [p for p in (_schluessel(m1, m2, m3, extra, gewuerfelt), _gleiche(m1, m2, m3, _alle(kd)), _alter(kd), _stufe(until), _gespeicherte(ordner, kd),
                        _platte(platte), _sync(kd, geschuetzt), _updates(einstellungen), _bausteine()) if p]


def fazit(liste: list) -> tuple:
    """(Stufe, Satz) über alle Punkte."""
    schlimm, offen = sum(p["stufe"] == "err" for p in liste), sum(p["stufe"] == "warn" for p in liste)
    if schlimm: return "err", _t("Wichtig: ein Punkt ist noch unsicher.") if schlimm == 1 else _t(f"Wichtig: {schlimm} Punkte sind noch unsicher.")
    if offen: return "warn", _t("Fast alles sicher – ein Punkt lässt sich noch verbessern.") if offen == 1 else _t(f"Fast alles sicher – {offen} Punkte lassen sich noch verbessern.")
    return "ok", _t("Alles in Ordnung.")
