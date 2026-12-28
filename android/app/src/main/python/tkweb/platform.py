"""tkweb – Plattform-Anbindung (Zwischenablage, Ordner, Berechtigungen). Android ersetzt sie durch
   tropfen_android.platform.AndroidPlatform; hier die Fassung für Tests am PC/im Browser."""
import os


class DesktopPlatform:
    name = "desktop"

    def __init__(self, home=None):
        self._clip = ""
        self.home = home or os.path.expanduser("~")
        self.opened = []

    def clipboard_set(self, text):
        self._clip = str(text)

    def clipboard_get(self):
        return self._clip

    def roots(self):
        return [["Persönlicher Ordner", self.home], ["Dateisystem", "/"]]

    def default_dir(self):
        return self.home

    def is_visible(self, path):
        return True

    def storage_ok(self):
        return True

    def request_storage(self):
        return True

    def dokument_waehlen(self, neu, name):
        """Für Tests am PC: Diesen Pfad sucht „der Benutzer“ aus („“ = abgebrochen)"""
        from tkweb.core import RT
        p = os.environ.get("TROPFEN_DOKUMENT", "")
        if neu and p: open(p, "wb").close()
        RT.dokument = (p, os.path.basename(p)); return True

    def dokument_lesen(self, adresse, hoechstens):
        with open(adresse, "rb") as f: return f.read(hoechstens + 1)

    def dokument_schreiben(self, adresse, inhalt):
        with open(adresse, "wb") as f: f.write(inhalt)

    def speicher_schutz(self):
        """Für Tests am PC: TROPFEN_SPEICHER = „1,0“ (verschlüsselt, Bildschirmsperre)"""
        w = os.environ.get("TROPFEN_SPEICHER", "1,1")
        return tuple(x == "1" for x in w.split(","))

    def kachel_anbieten(self, text=False):
        self.opened.append(("kachel", "text" if text else "")); return os.environ.get("TROPFEN_KACHEL", "1") == "1"

    def sicherheit_oeffnen(self):
        self.opened.append(("sicherheit", ""))

    def open_path(self, path):
        self.opened.append(("open", path)); return True

    def share_path(self, path):
        self.opened.append(("share", path)); return True

    def on_root_destroyed(self):
        pass
