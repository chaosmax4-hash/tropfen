"""Fenster „Reisemodus“ (3.9.7): Einstellungen und Schlüsselbunde neben dem Programm statt auf dem PC (data/reise.py)."""
import os

from tropfen.data import reise, tresor
from tropfen.data.config import benutzer_dir
from tropfen.errors import klartext
from tropfen.gui import bausteine as B
from tropfen.i18n import t as _t


class ReiseDialog:
    def __init__(self, app):
        self.app = app
        self.win, f = B.fenster(app, "Reisemodus", 620)
        an = reise.an()
        B.text(f, "Der Reisemodus ist an." if an else "Der Reisemodus ist aus.", art="fett").pack(fill="x", pady=(0, 6))
        B.text(f, "Im Reisemodus liegt alles in einem Ordner „Tropfen-Daten“ neben dem Programm, zum Beispiel auf deinem USB-Stick: Einstellungen, "
                  "Schlüsselbunde und Updates. An einem fremden PC bleibt von Tropfen nichts zurück, auch kein Eintrag im Rechtsklick.").pack(fill="x")
        B.hinweis(f, "Das Betriebssystem merkt sich trotzdem manches selbst, zum Beispiel zuletzt geöffnete Dateien. Und an einem fremden PC kann jemand "
                     "mitlesen: Gib dort nur ein, was er sehen darf.", pady=(8, 0))
        if an:
            B.text(f, _t("Ordner:") + " " + reise.ordner(), "mut").pack(fill="x", pady=(8, 0))
            B.knopfzeile(f, ("Ausschalten und neu starten", self.aus, "haupt"), ("Abbrechen", self.win.destroy, "rechts")); return
        grund, schutz = reise.hindernis(), self._schutz()
        if grund or schutz: B.text(f, grund or schutz, "warn").pack(fill="x", pady=(10, 0))
        knoepfe = [] if grund else [("Schlüsselbunde schützen…", self.schuetzen, "haupt")] if schutz else [("Einschalten und neu starten", self.ein, "haupt")]
        B.knopfzeile(f, *knoepfe, ("Abbrechen", self.win.destroy, "rechts"))

    def _schutz(self) -> str:
        """Auf dem Stick müssen die Schlüsselbunde mit einem Passwort geschützt sein: Er geht leicht verloren, und ein Benutzerkonto gibt es nur daheim."""
        o = self.app._auto_dir
        try: z, arten = tresor.zustand(o), tresor.arten(o)
        except ValueError as e: return klartext(e)
        if "passwort" in arten: return ""
        if z == "aus": return "Geht der Stick verloren, hat der Finder deine Schlüssel. Schütze deine Schlüsselbunde darum zuerst mit einem Passwort."
        return "Deine Schlüsselbunde sind mit deinem Benutzerkonto verschlüsselt und gingen an einem anderen PC nicht auf. Richte zuerst ein Passwort ein."

    def schuetzen(self): self.win.destroy(); self.app.schutz_open()

    def ein(self):
        try: self.app.save_settings(); reise.einschalten(self.app._auto_dir)
        except (OSError, ValueError) as e: self.app._fail("Reisemodus", e); return
        self.win.destroy(); self.app.neustart()

    def aus(self):
        try: self.app.save_settings(); liegt = reise.ausschalten(benutzer_dir())
        except (OSError, ValueError) as e: self.app._fail("Reisemodus", e); return
        self.win.destroy()
        if liegt:
            from tkinter import messagebox
            messagebox.showinfo("Reisemodus", _t("Auf diesem PC gab es schon Einstellungen, die gelten jetzt wieder. Deine Reise-Daten liegen noch hier:") + "\n" + os.path.normpath(liegt), parent=self.app)
        self.app.neustart()
