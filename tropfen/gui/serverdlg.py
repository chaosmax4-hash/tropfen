"""Fenster „Sync-Server auf diesem PC“ (3.9.7): Der Geräte-Sync läuft dann über deinen eigenen Rechner statt über eine Cloud. Ein Klick startet ihn,
   das Zugangs-Token würfelt Tropfen. Für unterwegs setzt Tropfen auf Wunsch HTTPS davor (Caddy, data/caddy.py). Auf dem Handy geht dasselbe im WLAN,
   solange Tropfen offen ist: Handys halten Programme im Hintergrund an, darum bleibt dabei der Bildschirm an.

   Die Angaben stehen bei den Sync-Einstellungen (sync_geraet.json) – mit „Schützen…“ liegen sie verschlüsselt."""
import os, secrets
import tkinter as tk
from tkinter import messagebox, ttk

from tropfen.data import caddy, sync, syncserver, tresor
from tropfen.errors import klartext
from tropfen.gui import bausteine as B, mass
from tropfen.i18n import t as _t

PORT, NAME = 8765, "tropfen"


def _handy(an: bool):
    """Handy: Bildschirm anlassen, solange der Server läuft, und vorher die Erlaubnis für das Heimnetz holen (tropfen_android/platform.py)."""
    if not mass.web(): return
    from tkweb.core import RT
    if hasattr(RT.platform, "server_an"): RT.platform.server_an(an)


class Dienst:
    """Was gerade läuft: der Server und vielleicht Caddy davor. Gehört zum Hauptfenster (app.sync_server) und endet mit ihm."""
    server = caddy = None

    def starten(self, folder: str, d: dict):
        """Rechnet und lädt – nicht im Fenster-Thread aufrufen. d: {"port", "token", "https"}"""
        self.ende()
        if d.get("https"): programm = caddy.holen(caddy.standard_ordner()); adresse = caddy.adresse_pruefen(d["https"])
        _handy(True)
        self.server = syncserver.Server(os.path.join(os.path.dirname(sync.state_path(folder)), "sync-server"), d["token"], int(d["port"]), nur_hier=bool(d.get("https")))
        if d.get("https"):
            try: self.caddy = caddy.Caddy(programm, adresse, self.server.port)
            except BaseException: self.ende(); raise

    def url(self) -> str:
        """Adresse für die anderen Geräte."""
        if self.server is None: return ""
        if self.caddy is not None: return f"{self.caddy.adresse}/{NAME}"
        return f"http://{(syncserver.adressen() or ['127.0.0.1'])[0]}:{self.server.port}/{NAME}"

    def ende(self):
        c, s, self.caddy, self.server = self.caddy, self.server, None, None
        if s is not None: _handy(False)
        for x in (c, s):
            try:
                if x is not None: x.ende()
            except Exception: pass                                # beim Beenden nie hängen bleiben


def autostart(app, folder: str, danach):
    """Beim Start von Tropfen: Server wieder anschalten, wenn er zuletzt an war (still im Hintergrund). danach(): immer, der Abgleich."""
    import threading
    try: d = sync.load_device(folder).get("server") or {}
    except ValueError: d = {}
    if not (d.get("an") and d.get("token")) or app.sync_server.server is not None: danach(); return

    def bg():
        try: app.sync_server.starten(folder, d); m = ("Der eigene Sync-Server läuft.", "ok")
        except Exception as e: m = (_t("Der eigene Sync-Server startet nicht:") + " " + _t(klartext(e)), "warn")
        try: app.after(0, lambda: (app._set_status(*m), danach()))
        except Exception: pass
    threading.Thread(target=bg, daemon=True).start()


class ServerDialog:
    def __init__(self, app, folder: str, uebernehmen):
        """uebernehmen(url, token): trägt den Server als Ablageort ein."""
        self.app, self.folder, self.uebernehmen = app, folder, uebernehmen
        d = sync.load_device(folder).get("server") or {}
        self.token = d.get("token") or secrets.token_urlsafe(24)
        self.titel = "Sync-Server auf diesem Handy" if mass.web() else "Sync-Server auf diesem PC"; self.win, f = B.fenster(app, self.titel, 660)
        B.text(f, "Deine Geräte gleichen sich dann über dieses Handy ab, ohne Cloud. Das klappt im selben WLAN, solange Tropfen hier offen ist; der Bildschirm bleibt "
                  "dafür an. Auf dem Server liegt nur der verschlüsselte Tresor; das Zugangs-Token würfelt Tropfen." if mass.web() else
                  "Deine Geräte gleichen sich dann über diesen PC ab, ohne Cloud. Das klappt, solange Tropfen hier läuft. Auf dem Server liegt nur der "
                  "verschlüsselte Tresor; das Zugangs-Token würfelt Tropfen.").pack(fill="x", pady=(0, 10))
        self.port = tk.StringVar(value=str(d.get("port", PORT)))
        self.weg = tk.StringVar(value="https" if d.get("https") else "netz"); self.https = tk.StringVar(value=d.get("https", "")); self.feld = None
        if not mass.web(): self._wege(f)
        self.auto = tk.BooleanVar(value=bool(d.get("an", True)))
        ttk.Checkbutton(f, text="Mit Tropfen zusammen starten", variable=self.auto, command=self._merken).pack(anchor="w", pady=(10, 0))
        self.stand = tk.StringVar(); self.stand_lbl = B.text(f, textvariable=self.stand, art="fett"); self.stand_lbl.pack(fill="x", pady=(10, 0))
        self.adr = tk.StringVar(); B.meldung(f, self.adr, pady=(4, 0))
        k = B.knopfzeile(f, ("Starten", self.start, "haupt"), ("Anhalten", self.stopp), ("Für den Geräte-Sync benutzen", self.nehmen), ("Schließen", self.win.destroy, "rechts"))
        self.k_start, self.k_stopp, self.k_nehmen = k["Starten"], k["Anhalten"], k["Für den Geräte-Sync benutzen"]
        self._felder(); self.zeigen()

    def _wege(self, f):
        k = B.karte(f, "Von wo sollen die Geräte ihn erreichen?")
        ttk.Radiobutton(k, text="Nur zu Hause, im selben Netz (WLAN)", variable=self.weg, value="netz", command=self._felder).pack(anchor="w")
        B.hinweis(k, "Windows fragt beim ersten Mal nach der Firewall – erlaube „Private Netzwerke“. Gib diesem PC im Router am besten eine feste Adresse.", pady=(0, 8))
        ttk.Radiobutton(k, text="Auch von unterwegs, mit HTTPS", variable=self.weg, value="https", command=self._felder).pack(anchor="w")
        _z, self.feld = B.feldzeile(k, "Internet-Adresse:", self.https, 34, 18)
        B.hinweis(k, "Dafür brauchst du eine eigene Internet-Adresse, die auf deinen Anschluss zeigt (Domain oder DynDNS, zum Beispiel sync.example.org), und im "
                     "Router die Weiterleitung der Ports 80 und 443 auf diesen PC. Das Zertifikat holt sich Caddy selbst. Tropfen lädt dieses freie "
                     "Programm einmal von GitHub (18 MB) und prüft es.")

    def _felder(self):
        if self.feld: self.feld.configure(state="normal" if self.weg.get() == "https" else "disabled")

    def _angaben(self) -> dict:
        p = self.port.get().strip()
        if not (p.isdigit() and 1024 <= int(p) <= 65535): raise ValueError("Der Port muss eine Zahl zwischen 1024 und 65535 sein.")
        return {"port": int(p), "token": self.token, "https": caddy.adresse_pruefen(self.https.get()) if self.weg.get() == "https" else ""}

    def _merken(self, an=None):
        try:
            dev = sync.load_device(self.folder)
            dev["server"] = dict(self._angaben(), an=bool(self.auto.get()) if an is None else an)
            sync.save_device(dev, self.folder)
        except (OSError, ValueError): pass

    def zeigen(self, fehler: str = ""):
        if not self.win.winfo_exists(): return
        s = self.app.sync_server; an = s.server is not None
        self.stand.set(_t("Der Server startet nicht:") + " " + _t(fehler) if fehler else "Der Server läuft." if an else "Der Server ist aus.")
        self.stand_lbl.configure(foreground=B.theme.farbe("err" if fehler else "ok" if an else ""))
        self.adr.set(_t("Adresse für die anderen Geräte:") + " " + s.url() if an else "")
        self.k_start.configure(state="disabled" if an else "normal")
        for x in (self.k_stopp, self.k_nehmen): x.configure(state="normal" if an else "disabled")
        if self.win.winfo_ismapped(): B.anpassen(self.win)
        if s.caddy is not None: self.win.after(4000, self._https_pruefen)

    def _https_pruefen(self):
        """Caddy meldet erst nach ein paar Sekunden, ob das Zertifikat kam."""
        c = self.app.sync_server.caddy
        if c is None or not self.win.winfo_exists(): return
        m = c.meldung() or ("" if c.laeuft() else _t("Caddy ist beendet."))
        if m: self.adr.set(_t("Adresse für die anderen Geräte:") + " " + self.app.sync_server.url() + "\n" + _t("Caddy meldet:") + " " + m)
        self.win.after(6000, self._https_pruefen)

    def start(self):
        try: d = self._angaben()
        except ValueError as e: self.zeigen(str(e)); return
        self.stand.set("Der Server startet …"); self.k_start.configure(state="disabled")

        def fertig(_r, e):
            if e is None: self._merken()
            self.zeigen(klartext(e) if e is not None else "")
        self.app._run_bg("Sync-Server …", lambda: self.app.sync_server.starten(self.folder, d), fertig, sonst=lambda _g: self.zeigen(), pause=False)

    def stopp(self):
        self.app.sync_server.ende(); self._merken(an=False); self.zeigen()

    def nehmen(self):
        self._merken(); self.uebernehmen(self.app.sync_server.url(), self.token); self.win.destroy()
        messagebox.showinfo(self.titel, "Der Server ist jetzt dein Ablageort. Gib noch ein Sync-Passwort ein und klicke auf „Jetzt abgleichen“. "
                            "Mit „Weiteres Gerät koppeln (QR)…“ holst du danach Handy, Browser und Discord dazu.", parent=self.app)


def oeffnen(app, folder: str, uebernehmen):
    if tresor.zustand(os.path.dirname(sync.state_path(folder))) == "zu": raise tresor.TresorZu()
    return ServerDialog(app, folder, uebernehmen)
