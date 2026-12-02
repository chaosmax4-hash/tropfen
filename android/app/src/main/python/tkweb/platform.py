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

    def open_path(self, path):
        self.opened.append(("open", path)); return True

    def share_path(self, path):
        self.opened.append(("share", path)); return True

    def on_root_destroyed(self):
        pass
