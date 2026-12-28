"""Android-Anbindung für tkweb: Zwischenablage, Speicherorte, Dateizugriff, Öffnen/Teilen."""
import json, os

# Texte, die Android selbst zeigt (MainActivity.text): Benachrichtigung bei Live-Funk, Titel der App-Auswahl
JAVA_TEXTE = ("Live-Funk", "Empfang und Senden laufen", "Teilen", "Öffnen mit")
KARTEN = ("SD-Karte", "SD-Karte {0}")                      # so nennt MainActivity.buildArgs die Speicherkarten (übersetzt beim Anzeigen)


class AndroidPlatform:
    name = "android"

    def __init__(self, args: dict):
        self.args = args
        self.shared = args.get("storage") or "/storage/emulated/0"
        self.download = args.get("download") or os.path.join(self.shared, "Download")
        self.documents = args.get("documents") or os.path.join(self.shared, "Documents")
        self.appdir = args.get("appfiles") or ""
        self.private = args.get("files") or os.path.expanduser("~")
        self.volumes = [tuple(v) for v in args.get("volumes", []) if len(v) == 2]
        self._clip = ""
        self._ohne_foto = set()                       # Fenster, die gerade Schlüssel zeigen

    @staticmethod
    def _act():
        from tropfen_android import main
        return main.ACT

    # ---- Zwischenablage
    def clipboard_set(self, text):
        self._clip = str(text)
        a = self._act()
        if a is not None:
            try: a.setClipboard(self._clip)
            except Exception: pass

    def clipboard_geheim(self, text, sekunden):
        """Klartext oder Schlüssel: Android löscht ihn nach der Zeit wieder (MainActivity.setClipboardGeheim)."""
        self._clip = str(text)
        a = self._act()
        if a is not None: a.setClipboardGeheim(self._clip, int(sekunden))

    def clipboard_leeren(self):
        self._clip = ""
        a = self._act()
        if a is not None: a.leereClipboard()

    # ---- Bildschirmfotos: die ganze App, solange irgendein Fenster Schlüssel zeigt
    def kein_foto(self, fenster, an):
        vorher = bool(self._ohne_foto)
        (self._ohne_foto.add if an else self._ohne_foto.discard)(fenster)
        self._foto(vorher)

    def fenster_weg(self, fenster):
        vorher = bool(self._ohne_foto); self._ohne_foto.discard(fenster); self._foto(vorher)

    def _foto(self, vorher):
        a = self._act()
        if a is not None and bool(self._ohne_foto) != vorher: a.setSecure(bool(self._ohne_foto))

    def clipboard_get(self):
        a = self._act()
        if a is not None:
            try:
                v = a.getClipboard()
                if v is not None: return str(v)
            except Exception:
                pass
        return self._clip

    # ---- Sprache
    def texte(self, uebersetzer):
        a = self._act()
        if a is not None:
            try: a.texte(json.dumps({s: uebersetzer(s) for s in JAVA_TEXTE}, ensure_ascii=False))
            except Exception: pass

    # ---- Speicherorte
    def storage_ok(self) -> bool:
        a = self._act()
        try:
            return bool(a.hasAllFilesAccess()) if a is not None else False
        except Exception:
            return False

    def request_storage(self):
        a = self._act()
        if a is not None: a.requestAllFilesAccess()
        return True

    def roots(self):
        ok = self.storage_ok()
        r = []
        if ok:
            r += [["Download", self.download], ["Dokumente", self.documents], ["Interner Speicher", self.shared]]
            r += [[label, path] for label, path in self.volumes]
        if self.appdir: r.append(["App-Ordner (immer erlaubt)", self.appdir])
        return [x for x in r if x[1] and os.path.isdir(x[1])]

    def default_dir(self):
        if self.storage_ok() and os.path.isdir(self.download): return self.download
        if self.appdir:
            os.makedirs(self.appdir, exist_ok=True)
            return self.appdir
        return self.private

    def is_visible(self, path) -> bool:
        """Private App-Daten (Einstellungen) nicht als Startordner anbieten."""
        p = os.path.abspath(str(path))
        if p.startswith("/data/") or p.startswith(os.path.abspath(self.private)): return False
        return True

    def resumed(self):
        pass

    # ---- eine einzelne Datei in einer Cloud-App (Geräte-Sync, data/sync.py DokumentTarget)
    def dokument_waehlen(self, neu, name) -> bool:
        """Auswahl des Systems zeigen – die Antwort kommt über main.on_dokument."""
        a = self._act()
        if a is not None: a.waehleDokument(bool(neu), str(name))
        return a is not None

    def dokument_lesen(self, adresse, hoechstens) -> bytes:
        return bytes(self._act().liesDokument(str(adresse), int(hoechstens)))

    def dokument_schreiben(self, adresse, inhalt):
        self._act().schreibDokument(str(adresse), bytes(inhalt))

    # ---- eigener Sync-Server im WLAN (gui/serverdlg.py): Bildschirm an, sonst hält Android die App an
    def server_an(self, an):
        from tropfen_android import main
        if an and main.sdk() >= 37: main.need_permission("android.permission.ACCESS_LOCAL_NETWORK")
        a = self._act()
        if a is not None: a.keepScreenOn(bool(an))

    # ---- Sicherheits-Übersicht (data/systemplatte.py)
    def speicher_schutz(self):
        a = self._act()
        return tuple(bool(x) for x in a.speicherSchutz()) if a is not None else None

    def kachel_anbieten(self, text: bool = False) -> bool:
        """Kachel „Tropfen sperren“ (text: „Kopierter Text“) in die Schnelleinstellungen – Android fragt nach (ab 13). False: muss man selbst tun"""
        from tropfen_android import main
        a = self._act()
        if a is None or main.sdk() < 33: return False
        a.kachelAnbieten(bool(text)); return True

    # ---- ganze USB-Sticks, die am PC verschlüsselt wurden (laufwerk/platte.py)
    def usb_sticks(self) -> list:
        from tropfen_android import usbplatte
        a = self._act(); return usbplatte.sticks(a) if a is not None else []

    def usb_oeffnen(self, kennung):
        from tropfen_android import usbplatte
        return usbplatte.UsbTraeger(self._act(), str(kennung), dict(self.usb_sticks()).get(str(kennung), ""))

    def sicherheit_oeffnen(self):
        a = self._act()
        if a is not None: a.sicherheitOeffnen()

    # ---- Öffnen / Teilen
    def open_path(self, path) -> bool:
        a = self._act()
        return bool(a.openFile(str(path))) if a is not None else False

    def share_path(self, path) -> bool:
        a = self._act()
        return bool(a.shareFile(str(path))) if a is not None else False

    def on_root_destroyed(self):
        pass
