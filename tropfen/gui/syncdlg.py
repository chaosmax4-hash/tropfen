"""Oberfläche (3.9): Geräte-Sync der gespeicherten Schlüsselbunde – PC, Handy (gleiche Oberfläche über tkweb) und
   Discord-Plugin teilen einen verschlüsselten Tresor. Logik: tropfen/data/sync.py."""
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tropfen.data import koppeln, sync, tresor
from tropfen.data.fileio import write_private_file
from tropfen.gui import bausteine as B, mass
from tropfen.i18n import t as _t
from tropfen.errors import klartext

ARTEN = [("ordner", "Ordner (OneDrive, Dropbox, Google Drive, USB …)"), ("gist", "Privater GitHub-Gist"),
         ("repo", "Privates GitHub-Repository"), ("server", "Eigener Sync-Server")]
HANDY = [("dokument", "Datei in einer Cloud-App (Google Drive, OneDrive …)"), ("ordner", "Ordner auf dem Handy (zum Beispiel mit Syncthing)")]


def arten() -> list:
    """Auf dem Handy geben die Cloud-Apps keinen Ordner her, nur eine einzelne Datei."""
    return HANDY + ARTEN[1:] if mass.web() else ARTEN


class SyncDialog:
    def __init__(self, app, folder: str):
        self.app, self.folder = app, folder
        self.dev = sync.load_device(folder)
        z = self.dev["ziele"]
        t, f = B.fenster(app, "Geräte-Sync – auf allen Geräten dieselben Schlüsselbunde", 680); self.win = t
        B.text(f, "Deine Geräte (PC, Handy, Discord-Plugin, Browser) teilen sich einen verschlüsselten Tresor mit allen gespeicherten "
                  "Schlüsselbunden. Du bestimmst, wo er liegt; dort sieht man nur verschlüsselte Daten. Gib auf jedem Gerät dasselbe "
                  "Sync-Passwort ein – Änderungen und Löschungen wandern dann mit.").pack(fill="x", pady=(0, 10))
        r = B.Fluss(f); r.pack(fill="x", pady=3)
        r.dazu(ttk.Label(r, text="Ablageort:", width=16), mit=True)
        self.arten = arten(); self.art = tk.StringVar(value=dict(self.arten).get(z.get("art"), self.arten[0][1]))
        cb = r.dazu(ttk.Combobox(r, textvariable=self.art, state="readonly", values=[a[1] for a in self.arten], width=46), links=0)
        cb.bind("<<ComboboxSelected>>", lambda e: self._show())

        self.v = {k: tk.StringVar(value=str(z.get(k, ""))) for k in ("ordner", "token", "gist_id", "repo", "url", "pfad", "dokument", "dokument_name")}
        self.rows = {}
        self.box = ttk.Frame(f); self.box.pack(fill="x")

        def row(key, label, var, browse=False, secret=False):
            fr = B.Fluss(self.box)
            fr.dazu(ttk.Label(fr, text=label, width=16), mit=True)
            fr.dazu(ttk.Entry(fr, textvariable=var, width=30, show="•" if secret else ""), links=0, dehnen=True)
            if browse: fr.dazu(ttk.Button(fr, text="Wählen…", command=self._pick_dir))
            self.rows.setdefault(key, []).append(fr)
        row("ordner", "Ordner:", self.v["ordner"], browse=True)
        if mass.web():
            fr = B.Fluss(self.box); fr.dazu(ttk.Label(fr, text="Datei:", width=16), mit=True); fr.dazu(B.text(fr, textvariable=self.v["dokument_name"], art="fett"), links=0)
            fr2 = B.Fluss(self.box); fr2.dazu(ttk.Button(fr2, text="Vorhandene wählen…", command=lambda: self._pick_doc(False)), links=0)
            fr2.dazu(ttk.Button(fr2, text="Neu anlegen…", command=lambda: self._pick_doc(True))); self.rows["dokument"] = [fr, fr2]
        for k in ("gist", "repo"): row(k, "GitHub-Token:", self.v["token"], secret=True)
        row("gist", "Gist-ID:", self.v["gist_id"])
        row("repo", "Repository:", self.v["repo"])
        row("server", "Server-Adresse:", self.v["url"])
        row("server", "Token:", self.v["token"], secret=True)
        fr = B.Fluss(self.box); fr.dazu(ttk.Label(fr, text="", width=16), mit=True)
        fr.dazu(ttk.Button(fr, text="Server auf diesem Handy…" if mass.web() else "Server auf diesem PC…", command=self.server), links=0); self.rows["server"].append(fr)
        self.hint = tk.StringVar(); self.hint_lbl = B.hinweis(f, textvariable=self.hint, pady=(2, 8))

        self.pw = tk.StringVar(value=self.dev.get("pw", ""))
        r, _e = B.feldzeile(f, "Sync-Passwort:", self.pw, 30, 16, geheim=True, dehnen=False)
        self.keep = tk.BooleanVar(value=bool(self.dev.get("pw")))
        r.dazu(ttk.Checkbutton(r, text="auf diesem Gerät merken", variable=self.keep), links=14)
        if tresor.zustand(folder) != "offen":
            B.hinweis(f, "Ein gemerktes Sync-Passwort liegt nur dann verschlüsselt auf diesem Gerät, wenn auf der Seite „Schlüssel“ der Schutz "
                         "(„Schützen…“) eingeschaltet ist.", pady=(2, 8))
        self.auto = tk.BooleanVar(value=bool(self.dev.get("auto")))
        ttk.Checkbutton(f, text="Beim Start und nach jeder Änderung von selbst abgleichen", variable=self.auto).pack(anchor="w", pady=(4, 0))
        self.status = tk.StringVar(value=self._last())
        B.text(f, textvariable=self.status, art="fett").pack(fill="x", pady=(10, 0))
        B.knopfzeile(f, ("Jetzt abgleichen", self.run, "haupt"), ("Weiteres Gerät koppeln (QR)…", self.koppeln), ("Schließen", self.close, "rechts"), pady=(8, 0))
        B.hinweis(f, "Ohne Ablageort geht es auch: den Tresor als Datei speichern, von Hand hinüberbringen und dort laden.", pady=(12, 4))
        B.knopfzeile(f, ("Tresor in Datei speichern…", self.export), ("Tresor aus Datei laden…", self.import_), ("Ältere Fassungen…", self.fassungen), pady=(0, 0))
        self._show()
        t.protocol("WM_DELETE_WINDOW", self.close)

    # ---------------------------------------------------------------- Anzeige
    def _kind(self):
        return next((k for k, lbl in self.arten if lbl == self.art.get()), self.arten[0][0])

    def _show(self):
        k = self._kind()
        for key, frs in self.rows.items():
            for fr in frs: fr.pack_forget()
        for fr in self.rows.get(k, []): fr.pack(fill="x", pady=3)
        if self.win.winfo_ismapped(): B.anpassen(self.win)
        self.hint.set({
            "ordner": "Nimm einen Ordner, den dein Cloud-Programm auf allen Geräten abgleicht (z. B. OneDrive\\Tropfen) – oder einen "
                      "USB-Stick. Tropfen legt dort die Datei „tropfen-sync.trps“ an.",
            "dokument": "Gleicht dein PC schon über einen Cloud-Ordner ab? Dann wähle hier die Datei „tropfen-sync.trps“ aus diesem Ordner. Sonst lege sie neu an "
                        "und nimm am PC den Ordner, in dem sie liegt. Tropfen sieht nur diese eine Datei.",
            "gist": "Lass die Gist-ID beim ersten Gerät leer: Tropfen legt einen privaten Gist an. Trage seine ID dann auf den anderen "
                    "Geräten ein. Den Token gibt es auf github.com unter Settings → Developer settings → Personal access tokens (Recht „gist“).",
            "repo": "Als „besitzer/name“, zum Beispiel „anna/tropfen-sync“. Den Token gibt es auf github.com unter Settings → Developer "
                    "settings → Personal access tokens (feingranular, nur dieses Repository, „Contents: read & write“).",
            "server": "„Server auf diesem PC…“ startet einen eigenen Server mit einem Klick und trägt hier alles ein." if not mass.web() else
                      "Am besten läuft der Server am PC: dort Geräte-Sync, „Eigener Sync-Server“, „Server auf diesem PC…“. Im selben WLAN geht es auch über dieses Handy, "
                      "solange Tropfen offen ist."}[k])

    def server(self):
        """(3.9.7) Eigener Server mit einem Klick: läuft in diesem Tropfen (gui/serverdlg.py)."""
        from tropfen.gui import serverdlg

        def nehmen(url, token): self.v["url"].set(url); self.v["token"].set(token)
        serverdlg.oeffnen(self.app, self.folder, nehmen)

    def _last(self):
        s = self.dev.get("letzter", "")
        return f"Letzter Abgleich: {s}" if s else "Noch nie abgeglichen."

    def _pick_dir(self):
        d = filedialog.askdirectory(title="Sync-Ordner wählen", initialdir=self.v["ordner"].get() or None)
        if d: self.v["ordner"].set(d)

    def _pick_doc(self, neu: bool):
        """Handy: die Auswahl des Systems, in der auch Google Drive, OneDrive, Dropbox … stehen"""
        d = filedialog.askdocument(neu, sync.FILE_NAME)
        if d: self.v["dokument"].set(d[0]); self.v["dokument_name"].set(d[1])

    # ---------------------------------------------------------------- Speichern / Ziel
    def _config(self) -> dict:
        k = self._kind()
        z = {"art": k}
        for key in {"ordner": ("ordner",), "dokument": ("dokument", "dokument_name"), "gist": ("token", "gist_id"), "repo": ("token", "repo"),
                    "server": ("url", "token")}[k]:
            z[key] = self.v[key].get().strip()
        return z

    def _merken(self, gist_id: str = "", pw: str = ""):
        """Nach einem gelungenen Abgleich: Ort, Passwort und „von selbst“ gehören zusammen und werden nur gemeinsam gemerkt. (3.9.7) Vorher
           merkte sich das Fenster jedes eingetippte Passwort, auch das einmalige für „Tresor in Datei speichern…“ und ein vertipptes –
           der Abgleich von selbst ging danach nicht mehr."""
        import datetime
        self.dev = sync.load_device(self.folder)
        z = self._config()
        if gist_id: z["gist_id"] = gist_id; self.v["gist_id"].set(gist_id)
        self.dev.update(ziele=z, auto=bool(self.auto.get()), letzter=datetime.datetime.now().strftime("%d.%m.%Y %H:%M"))
        if self.keep.get(): self.dev["pw"] = pw
        else: self.dev.pop("pw", None)
        sync.save_device(self.dev, self.folder)

    def _wahl_merken(self):
        """Ohne Abgleich nur, was für sich steht: die Haken – und bei der ersten Einrichtung den Ort, damit man ihn nicht zweimal eintippt."""
        self.dev = sync.load_device(self.folder)
        if not self.dev.get("letzter"): self.dev["ziele"] = self._config()
        if not self.keep.get(): self.dev.pop("pw", None)
        self.dev["auto"] = bool(self.auto.get())
        sync.save_device(self.dev, self.folder)

    def _nichts(self, grund):
        """Abgebrochen oder gar nicht begonnen – vorher blieb „Gleiche ab …“ stehen."""
        self.status.set("Abgebrochen." if grund == "abgebrochen" else "Tropfen arbeitet noch an etwas anderem. Versuche es danach noch einmal.")

    def _done(self, stats, err, pw: str = ""):
        """pw: Sync-Passwort dieses Abgleichs – leer beim Laden aus einer Datei (die hat vielleicht ein eigenes)."""
        if err is not None:
            satz = klartext(err); self.status.set(f"Achtung: {satz}"); self.app._set_status(f"Sync: {satz}", "warn"); return
        if pw: self._merken(stats.get("gist_id") or "", pw)
        msg = (f"Abgeglichen: {stats['neu']} neu, {stats['geaendert']} geändert, {stats['geloescht']} gelöscht – "
               f"{stats.get('eintraege', '?')} Schlüsselbunde auf allen Geräten.")
        satz = sync.beide_satz(stats)
        if satz: msg = _t(msg) + " " + _t(satz)
        self.status.set(msg); self.app._set_status(msg, "warn" if satz else "ok")
        try: self.app.kontakte_refresh()
        except Exception: pass

    def run(self):
        try:
            target = sync.target_from_config(self._config())
        except (sync.SyncError, KeyError) as e:
            self.status.set(f"Achtung: {e}"); return
        pw = self.pw.get()
        if not pw: self.status.set("Achtung: Bitte erst das Sync-Passwort eingeben."); return
        self._wahl_merken()
        self.status.set("Gleiche ab …")
        self.app._run_bg("Geräte-Sync …", lambda: sync.sync_once(target, pw, self.folder), lambda st, e: self._done(st, e, pw), sonst=self._nichts, pause=False)

    def koppeln(self):
        """(3.9.7) QR-Code, mit dem ein weiteres Gerät ohne Eintippen in diesen Geräte-Sync kommt."""
        from tropfen.gui import qrdlg
        def inhalt(): return koppeln.paket(self._config(), self.pw.get(), bool(self.auto.get()))
        try: inhalt()
        except koppeln.KoppelnFehler as e: self.status.set(f"Achtung: {e}"); return
        return qrdlg.QRDialog(self.app, inhalt)

    def export(self):
        pw = self.pw.get()
        if not pw: self.status.set("Achtung: Bitte erst das Sync-Passwort eingeben."); return
        p = filedialog.asksaveasfilename(title="Tresor in Datei speichern", initialfile=sync.FILE_NAME, defaultextension=".trps",
                                         filetypes=[("Tropfen-Sync", ".trps")])
        if not p: return
        def work():
            data = sync.export_blob(pw, self.folder)
            write_private_file(p, data)                    # ganz oder gar nicht
            return {"neu": 0, "geaendert": 0, "geloescht": 0, "eintraege": "alle"}
        self.app._run_bg("Speichere Tresor …", work, lambda r, e: self.status.set(f"Achtung: {klartext(e)}" if e else f"Gespeichert: {p}"), sonst=self._nichts)

    def import_(self):
        pw = self.pw.get()
        if not pw: self.status.set("Achtung: Bitte das Sync-Passwort des anderen Geräts eingeben."); return
        p = filedialog.askopenfilename(title="Tresor aus Datei laden", filetypes=[("Tropfen-Sync", ".trps"), ("Alle", "*.*")])
        if not p: return
        def work():
            with open(p, "rb") as fh: return sync.import_blob(fh.read(), pw, self.folder)
        self.app._run_bg("Lade Tresor …", work, self._done, sonst=self._nichts)

    def fassungen(self):
        """(3.9.7) die letzten fünf überschriebenen Tresore"""
        from tropfen.gui import korbdlg
        return korbdlg.FassungenDialog(self.app, self.folder, self.pw.get())

    def close(self):
        try: self._wahl_merken()
        except (OSError, sync.SyncError): pass
        self.win.destroy()


def koppeln_annehmen(app, paket: dict) -> bool:
    """(3.9.7) Inhalt eines Koppel-QR übernehmen: Ablageort und Sync-Passwort merken, dann gleich abgleichen."""
    folder, z = app._kontakt_dir(), dict(paket["ziele"])
    if not app._entsperrt(lambda: koppeln_annehmen(app, paket)): return False
    try: alt = sync.load_device(folder)
    except ValueError as e: app._fail("Gerät koppeln", e); return False
    ort = _t(koppeln.NAMEN[z["art"]])
    frage = _t("Dieses Gerät mit dem Geräte-Sync verbinden?") + "\n\n" + _t("Ablageort:") + " " + ort
    if paket["auto"]: frage += "\n" + _t("Danach gleicht Tropfen beim Start und nach jeder Änderung von selbst ab.")
    if any((alt["ziele"] or {}).values()) and alt.get("pw"): frage += "\n\n" + _t("Der bisherige Geräte-Sync auf diesem Gerät wird dadurch ersetzt. Deine Schlüsselbunde bleiben.")
    if not messagebox.askyesno("Gerät koppeln", frage, parent=app): return False
    if z["art"] == "ordner" and mass.web():                # Handy: die Datei in der Cloud-App
        d = filedialog.askdocument(False, sync.FILE_NAME)
        if not d: return False
        z = {"art": "dokument", "dokument": d[0], "dokument_name": d[1]}
    elif z["art"] == "ordner":                             # liegt auf jedem Gerät woanders
        z["ordner"] = filedialog.askdirectory(title="Den gemeinsamen Sync-Ordner auf diesem Gerät wählen", parent=app)
        if not z["ordner"]: return False
    alt.update(ziele=z, pw=paket["pw"], auto=paket["auto"])
    sync.save_device(alt, folder)

    def fertig(st, err):
        if err is not None: app._fail("Gerät koppeln", err); return
        app.kontakte_refresh()
        app._set_status(f"Gerät gekoppelt: {st['eintraege']} Schlüsselbunde sind jetzt auch hier.", "ok")
    app._run_bg("Gleiche ab …", lambda: sync.sync_once(sync.target_from_config(z), paket["pw"], folder), fertig, pause=False)
    return True


def auto_sync(app, folder: str):
    """Beim Start: still im Hintergrund abgleichen, wenn eingerichtet (Passwort gemerkt + „automatisch“)."""
    try: dev = sync.load_device(folder)
    except ValueError: return                              # Schlüsselbunde gesperrt: erst nach dem Entsperren
    if not (dev.get("auto") and dev.get("pw") and dev.get("ziele")): return
    def bg():
        try:
            st = sync.sync_once(sync.target_from_config(dev["ziele"]), dev["pw"], folder)
            msg = (f"Geräte-Sync: {st['neu']} neu, {st['geaendert']} geändert, {st['geloescht']} gelöscht.", "ok"); satz = sync.beide_satz(st)
            if satz: msg = (_t(msg[0]) + " " + _t(satz), "warn")
        except Exception as e:                                   # nie den Start stören
            msg = (f"Geräte-Sync nicht möglich: {klartext(e)}", "warn"); st = None
        def ui():
            app._set_status(*msg)
            if st: app.kontakte_refresh()
        try: app.after(0, ui)
        except Exception: pass
    threading.Thread(target=bg, daemon=True).start()
