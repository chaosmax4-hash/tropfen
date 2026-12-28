"""Notfallkarten drucken und wieder einlesen (3.9.7). Inhalt und Aussehen: app/notfallkarte.py, Lesen der Bilder: data/qrlesen.py."""
import os, secrets, tempfile, threading, time
from tkinter import filedialog, messagebox

from tropfen import deps, i18n
from tropfen.app import notfallkarte
from tropfen.data import loeschen
from tropfen.data.fileio import write_private_file
from tropfen.errors import klartext
from tropfen.gui import bausteine as B, mass
from tropfen.i18n import t as _t

NAME = "Tropfen-Notfallkarte"


def _ablage() -> str:
    """Wohin die Seite für die Zeit des Druckens kommt. Linux: nicht nach /tmp – Browser aus Snap oder Flatpak sehen dort nichts."""
    d = tempfile.gettempdir() if os.name == "nt" else os.path.expanduser("~")
    return os.path.join(d, f"{NAME}-{secrets.token_hex(3)}.html")


def drucken(parent, karten: list):
    """Karten im Browser zeigen, dort wird gedruckt. Danach löscht Tropfen die Seite wieder (mit den Schlüsseln darin)."""
    daten = notfallkarte.seite(karten, i18n.LANG).encode("utf-8")
    if mass.web():                                                     # Handy: Drucken geht dort aus der Datei-Ansicht oder nach dem Teilen
        p = filedialog.asksaveasfilename(title="Notfallkarte speichern", initialfile=NAME + ".html", defaultextension=".html", parent=parent)
        if p:
            try: write_private_file(p, daten)
            except OSError as e: messagebox.showerror("Notfallkarte", klartext(e), parent=parent); return
            messagebox.showinfo("Notfallkarte", "Gespeichert. Öffne die Datei im Browser und drucke sie dort. Lösche sie danach wieder: Wer sie hat, hat den Schlüssel.", parent=parent)
        return
    p = _ablage()
    try: write_private_file(p, daten)
    except OSError as e: messagebox.showerror("Notfallkarte", klartext(e), parent=parent); return
    d = B.Fenster(parent, "Notfallkarte drucken", 560, spaeter=True)
    B.text(d.innen, "Die Karte ist jetzt in deinem Browser offen. Drucke sie dort mit Strg + P.").pack(fill="x")
    B.text(d.innen, "Klicke danach hier auf „Fertig“: Tropfen löscht die Seite dann wieder von diesem Rechner. Schließe auch die Seite im Browser.").pack(fill="x", pady=(8, 0))
    B.hinweis(d.innen, "Manche Drucker merken sich die letzten Aufträge. Nimm deshalb einen eigenen, keinen im Büro oder Copyshop.", pady=(8, 0))

    def zeigen():
        if not B.oeffnen(p, d): messagebox.showerror("Notfallkarte", _t("Der Browser ließ sich nicht öffnen. Die Seite liegt hier:") + "\n" + p, parent=d)
    B.knopfzeile(d.innen, ("Fertig", d.destroy, "haupt"), ("Seite noch einmal öffnen", zeigen))
    d.modal(); zeigen(); d.warten()
    if not loeschen.weg(p): messagebox.showwarning("Notfallkarte", _t("Die Seite ließ sich nicht löschen. Lösche sie bitte selbst:") + "\n" + p, parent=parent)


def aus_bild(parent) -> str:
    """Foto oder Scan wählen (auch mehrere) → Text aus den QR-Codes darauf. „“ = abgebrochen oder nichts zu lesen (das ist dann schon gesagt)."""
    t = "Aus Foto oder Scan"
    if not deps.HAS_NP: messagebox.showerror(t, deps.NUMPY_HINT, parent=parent); return ""
    wege = [p for p in filedialog.askopenfilenames(parent=parent, title="Foto oder Scan der Karte wählen", filetypes=[
        ("Bilder", "*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff"), ("Alle Dateien", "*.*")]) or () if p]
    if not wege: return ""
    box = {}

    def lesen():
        from tropfen.data import qrlesen
        try: box["r"] = [x for p in wege for x in qrlesen.aus_datei(p)]
        except Exception as e: box["e"] = e
    d = B.Fenster(parent, t, 420, spaeter=True); B.text(d.innen, "Tropfen sucht den QR-Code auf dem Bild …").pack(fill="x")
    f = threading.Thread(target=lesen, name="Tropfen-QR-lesen", daemon=True); f.start(); d.modal()
    while f.is_alive():
        try: d.update()
        except Exception: break                                         # Fenster zu: fertig rechnen lassen, Ergebnis verwerfen
        time.sleep(0.02)
    if not d.winfo_exists(): return ""
    d.destroy()
    if "e" in box: messagebox.showerror(t, klartext(box["e"]), parent=parent); return ""
    if not box["r"]:
        messagebox.showerror(t, "Auf dem Bild ist kein QR-Code zu erkennen. Fotografiere die Karte gerade von oben, bei gutem Licht und so nah, dass die Codes fast "
                                "das ganze Bild füllen – oder scanne sie.", parent=parent); return ""
    text, fehlt = notfallkarte.zusammen(box["r"])
    if fehlt:
        messagebox.showerror(t, _t(f"Es fehlt noch QR-Code {', '.join(map(str, fehlt))}. Wähle alle Bilder der Karte auf einmal aus."), parent=parent); return ""
    return text


class KartenDialog:
    """Seite „Schlüssel“ → „Notfallkarte…“: was soll auf die Karte?"""

    def __init__(self, app):
        self.app = app
        self.win, f = B.fenster(app, "Notfallkarte", 620)
        B.text(f, "Eine Notfallkarte aus Papier hilft, wenn der PC kaputt oder ein Passwort vergessen ist. Der Schlüssel steht darauf als QR-Code: Ein Foto davon "
                  "genügt, und Tropfen liest ihn wieder ein.").pack(fill="x", pady=(0, 10))
        k = B.karte(f, "Wiederherstellungsschlüssel")
        B.text(k, "Für ein Laufwerk, einen verschlüsselten Ordner oder deine gespeicherten Schlüsselbunde. Wähle die Textdatei, die du beim Einrichten gespeichert "
                  "hast.").pack(fill="x", pady=(0, 6))
        B.knopfzeile(k, ("Aus Datei drucken…", self.wieder, "haupt"), pady=(0, 0))
        k = B.karte(f, "Schlüsselbund auf mehrere Karten verteilen")
        B.text(k, "Zum Beispiel fünf Karten, von denen drei genügen. Eine allein verrät nichts – gut für Familie, Freunde oder verschiedene Orte.").pack(fill="x", pady=(0, 6))
        B.knopfzeile(k, ("Aufteilen…", self.teilen), pady=(0, 0))
        B.knopfzeile(f, ("Schließen", self.win.destroy, "rechts"))

    def wieder(self):
        from tropfen.gui.tresordlg import wieder_datei
        k, name = wieder_datei(self.win)
        if k: drucken(self.win, [notfallkarte.wieder_karte(k, name)])

    def teilen(self): self.win.destroy(); self.app.teile_open()
