"""Tastenkürzel des Hauptfensters (3.9.7) – eine Liste für die Tasten selbst, die Hilfe und die Prüfung.

   Sie gelten auch, während man in einem Textfeld steht: Dort hätte Tk für Strg + D, E, K, N … eigene, kaum bekannte Bedeutungen (Zeichen löschen,
   Zeilenende), die Tropfen ersetzt. Kopieren, Einfügen, Ausschneiden, Alles markieren und Rückgängig bleiben unangetastet. Auf dem Mac ist es die
   Befehlstaste. In anderen Tropfen-Fenstern gelten nur die mit überall=True; gesperrt (gui/wache.py) gilt keins außer der Schriftgröße."""
import sys

from tropfen.i18n import t as _t

MAC = sys.platform == "darwin"
STRG = "Command" if MAC else "Control"
SEITEN = ("text", "datei", "laufwerke", "schluessel", "ton", "einstellungen")

# (Taste, Umschalt, Anzeige, was sie tut, Name der Methode, (überall, auch während eines Auftrags))
LISTE = (
    ("Return", False, "Strg + Eingabe", "Nachricht verschlüsseln", "on_encode", (False, False)),
    ("Return", True, "Strg + Umschalt + Eingabe", "Nachricht entschlüsseln", "on_decode", (False, False)),
    ("v", True, "Strg + Umschalt + V", "Einfügen und entschlüsseln", "paste_decrypt", (False, False)),
    ("c", True, "Strg + Umschalt + C", "Ergebnis kopieren", "copy_out", (False, False)),
    ("e", False, "Strg + E", "Datei verschlüsseln", "file_encrypt", (False, False)),
    ("e", True, "Strg + Umschalt + E", "Ordner verschlüsseln", "folder_encrypt", (False, False)),
    ("d", False, "Strg + D", "Datei entschlüsseln", "file_decrypt", (False, False)),
    ("p", False, "Strg + P", "Dateien prüfen", "pruefen_open", (False, False)),
    ("n", False, "Strg + N", "Neuer Schlüsselbund", "bund_neu", (False, True)),
    ("k", False, "Strg + K", "Zur Auswahl des Schlüsselbunds springen", "bund_waehlen", (False, True)),
    *((str(i + 1), False, f"Strg + {i + 1}", "", f"seite:{s}", (False, True)) for i, s in enumerate(SEITEN)),
    ("l", False, "Strg + L", "Tropfen sperren", "sperren", (True, True)),
    ("l", True, "Strg + Umschalt + L", "Alle Tropfen-Laufwerke sperren", "laufwerke_sperren", (True, True)),
    ("F1", False, "F1", "Hilfe", "show_help", (True, True)),
)
ZOOM = ("Strg + Plus, Minus oder 0", "Schrift größer, kleiner oder normal")


def anzeige(text: str) -> str:
    """„Strg + E“, wie die Taste hier heißt (Mac: Befehl, Englisch: Ctrl)."""
    return _t(text).replace(_t("Strg"), _t("Befehl")) if MAC else _t(text)


def zeilen() -> list:
    """[(Tasten, was sie tun)] für die Hilfe – die sechs Seiten in einer Zeile."""
    aus = [(anz, was) for _k, _u, anz, was, tun, _wo in LISTE if not tun.startswith("seite:")]
    aus.insert(len(aus) - 3, ("Strg + 1 bis 6", "Seite wechseln: Nachricht, Dateien, Laufwerke, Schlüssel, Ton, Einstellungen"))
    return aus + [ZOOM]


def binden(app):
    """Alle Kürzel für app (Hauptfenster) anmelden. Rückgabe: die Funktion, die eine Taste ausführt (für Prüfungen)."""
    tabelle = {(k, u): (tun, wo) for k, u, _a, _w, tun, wo in LISTE}

    def taste(name: str, umschalt: bool, fenster=None):
        """→ "break", wenn das Kürzel Tropfen gehört (Tk macht dann nichts mehr damit)."""
        if (name, umschalt) not in tabelle: return None
        tun, (ueberall, immer) = tabelle[(name, umschalt)]
        if fenster is not None and fenster is not app and not ueberall: return None
        if app.wache.zu: return "break"
        if app._busy_flag and not immer: app._set_status("Bitte warten – es läuft noch ein Vorgang (oder „Abbrechen“).", "warn")
        elif tun.startswith("seite:"):
            if not app.ansicht.versteckt(app.reiter.knoepfe[tun[6:]]): app.reiter.zeige(tun[6:])          # die Seite „Ton“ fehlt in der einfachen Ansicht
        else: getattr(app, tun)()
        return "break"

    def ereignis(name):
        def lauf(e):
            try: fenster = e.widget.winfo_toplevel()
            except (AttributeError, KeyError): fenster = app       # aufgeklappte Liste einer Auswahl: gehört zu keinem Python-Objekt
            return taste(name, bool(e.state & 1), fenster)
        return lauf
    for name in {k for k, *_r in LISTE}:
        if name == "F1": app.bind_all("<F1>", ereignis(name)); continue
        folgen = [f"<{STRG}-Key-{name}>"] + ([f"<{STRG}-Key-{name.upper()}>"] if len(name) == 1 and name.isalpha() else [f"<{STRG}-Shift-{name}>"] if name == "Return" else [])
        for f in folgen:
            for klasse in ("Text", "Entry", "TEntry", "TCombobox", "Treeview"): app.bind_class(klasse, f, ereignis(name))
            app.bind_all(f, ereignis(name))
    return taste
