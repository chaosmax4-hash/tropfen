"""Oberfläche (3.9): Geräte-Sync der gespeicherten Schlüsselbunde – PC, Handy (gleiche Oberfläche über tkweb) und
   Discord-Plugin teilen einen verschlüsselten Tresor. Logik: tropfen/data/sync.py."""
import threading
import tkinter as tk
from tkinter import filedialog, ttk

from tropfen.data import sync

ARTEN = [("ordner", "Ordner (OneDrive, Dropbox, Google Drive, USB …)"), ("gist", "Privater GitHub-Gist"),
         ("repo", "Privates GitHub-Repository"), ("server", "Eigener Sync-Server")]


class SyncDialog:
    def __init__(self, app, folder: str):
        self.app, self.folder = app, folder
        self.dev = sync.load_device(folder)
        z = self.dev["ziele"]
        t = self.win = tk.Toplevel(app); t.title("Geräte-Sync – Schlüsselbunde auf allen Geräten gleich")
        t.geometry("760x560")
        f = ttk.Frame(t, padding=10); f.pack(fill="both", expand=True)
        ttk.Label(f, wraplength=720, justify="left", text=(
            "Alle deine Geräte (PC, Handy, Discord-Plugin) teilen einen verschlüsselten Tresor mit deinen gespeicherten "
            "Schlüsselbunden. Wo er liegt, wählst du hier – dort sieht man nur verschlüsselte Daten. Auf jedem Gerät "
            "dasselbe Sync-Passwort eingeben. Änderungen und Löschungen wandern mit.")).pack(fill="x", pady=(0, 8))

        r = ttk.Frame(f); r.pack(fill="x", pady=3)
        ttk.Label(r, text="Ablageort:", width=16).pack(side="left")
        self.art = tk.StringVar(value=dict(ARTEN).get(z.get("art", "ordner"), ARTEN[0][1]))
        cb = ttk.Combobox(r, textvariable=self.art, state="readonly", values=[a[1] for a in ARTEN], width=52)
        cb.pack(side="left"); cb.bind("<<ComboboxSelected>>", lambda e: self._show())

        self.v = {k: tk.StringVar(value=str(z.get(k, ""))) for k in ("ordner", "token", "gist_id", "repo", "url", "pfad")}
        self.rows = {}
        self.box = ttk.Frame(f); self.box.pack(fill="x")
        def row(key, label, var, browse=False, secret=False):
            fr = ttk.Frame(self.box)
            ttk.Label(fr, text=label, width=16).pack(side="left")
            ttk.Entry(fr, textvariable=var, width=56, show="•" if secret else "").pack(side="left", fill="x", expand=True)
            if browse: ttk.Button(fr, text="Wählen…", command=self._pick_dir).pack(side="left", padx=4)
            self.rows.setdefault(key, []).append(fr)
        row("ordner", "Ordner:", self.v["ordner"], browse=True)
        for k in ("gist", "repo"): row(k, "GitHub-Token:", self.v["token"], secret=True)
        row("gist", "Gist-ID:", self.v["gist_id"])
        row("repo", "Repository:", self.v["repo"])
        row("server", "Server-Adresse:", self.v["url"])
        row("server", "Token:", self.v["token"], secret=True)
        self.hint = tk.StringVar(); self.hint_lbl = ttk.Label(f, textvariable=self.hint, foreground="#555555", wraplength=720,
                                                              justify="left")
        self.hint_lbl.pack(fill="x", pady=(2, 8))

        r = ttk.Frame(f); r.pack(fill="x", pady=3)
        ttk.Label(r, text="Sync-Passwort:", width=16).pack(side="left")
        self.pw = tk.StringVar(value=self.dev.get("pw", ""))
        ttk.Entry(r, textvariable=self.pw, width=40, show="•").pack(side="left")
        self.keep = tk.BooleanVar(value=bool(self.dev.get("pw")))
        ttk.Checkbutton(r, text="auf diesem Gerät merken", variable=self.keep).pack(side="left", padx=8)
        self.auto = tk.BooleanVar(value=bool(self.dev.get("auto")))
        ttk.Checkbutton(f, text="Beim Start und nach jeder Änderung automatisch abgleichen", variable=self.auto).pack(anchor="w")

        b = ttk.Frame(f); b.pack(fill="x", pady=10)
        ttk.Button(b, text="⟳ Jetzt abgleichen", command=self.run).pack(side="left")
        ttk.Button(b, text="Tresor exportieren…", command=self.export).pack(side="left", padx=6)
        ttk.Button(b, text="Tresor importieren…", command=self.import_).pack(side="left")
        ttk.Button(b, text="Schließen", command=self.close).pack(side="right")
        self.status = tk.StringVar(value=self._last())
        ttk.Label(f, textvariable=self.status, wraplength=720, justify="left").pack(fill="x")
        ttk.Label(f, foreground="#777777", wraplength=720, justify="left", text=(
            "Hinweis: Wie die Schlüsselbunde selbst ist ein gemerktes Sync-Passwort auf diesem Gerät nur verschlüsselt, wenn "
            "„Schützen…“ im Hauptfenster eingeschaltet ist. "
            "GitHub-Token: github.com → Settings → Developer settings → Personal access tokens (Gist: Recht „gist“; "
            "Repository: feingranular, nur dieses Repo, „Contents: read & write“). Eigener Server: tools/sync_server.py.")
                  ).pack(fill="x", pady=(10, 0))
        self._show()
        t.protocol("WM_DELETE_WINDOW", self.close)

    # ---------------------------------------------------------------- Anzeige
    def _kind(self):
        return next((k for k, lbl in ARTEN if lbl == self.art.get()), "ordner")

    def _show(self):
        k = self._kind()
        for key, frs in self.rows.items():
            for fr in frs: fr.pack_forget()
        for fr in self.rows.get(k, []): fr.pack(fill="x", pady=3)
        self.hint.set({
            "ordner": "Einen Ordner wählen, den dein Cloud-Programm auf allen Geräten abgleicht (z. B. OneDrive\\Tropfen). "
                      "Tropfen legt dort „tropfen-sync.trps“ an und liest auch Konfliktkopien des Cloud-Dienstes.",
            "gist": "Gist-ID leer lassen: beim ersten Abgleich wird ein privater Gist angelegt – die ID dann auf den anderen "
                    "Geräten eintragen.",
            "repo": "Als „besitzer/name“, z. B. chaosmax4-hash/tropfen-sync (privates Repository).",
            "server": "z. B. http://192.168.1.10:8765/derk – Server starten mit: python tools/sync_server.py --token GEHEIM"}[k])

    def _last(self):
        s = self.dev.get("letzter", "")
        return f"Letzter Abgleich: {s}" if s else "Noch nie abgeglichen."

    def _pick_dir(self):
        d = filedialog.askdirectory(title="Sync-Ordner wählen", initialdir=self.v["ordner"].get() or None)
        if d: self.v["ordner"].set(d)

    # ---------------------------------------------------------------- Speichern / Ziel
    def _config(self) -> dict:
        k = self._kind()
        z = {"art": k}
        for key in {"ordner": ("ordner",), "gist": ("token", "gist_id"), "repo": ("token", "repo"),
                    "server": ("url", "token")}[k]:
            z[key] = self.v[key].get().strip()
        return z

    def _remember(self, gist_id=None):
        self.dev = sync.load_device(self.folder)
        z = self._config()
        if gist_id: z["gist_id"] = gist_id; self.v["gist_id"].set(gist_id)
        self.dev["ziele"] = z
        if self.keep.get() and self.pw.get(): self.dev["pw"] = self.pw.get()
        else: self.dev.pop("pw", None)
        self.dev["auto"] = bool(self.auto.get())
        sync.save_device(self.dev, self.folder)

    def _done(self, stats, err):
        if err is not None:
            self.status.set(f"Achtung: {err}"); self.app._set_status(f"Sync: {err}", "warn"); return
        import datetime
        self.dev = sync.load_device(self.folder)
        self.dev["letzter"] = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
        sync.save_device(self.dev, self.folder)
        if stats.get("gist_id"): self._remember(stats["gist_id"])
        msg = (f"✓ Abgeglichen: {stats['neu']} neu, {stats['geaendert']} geändert, {stats['geloescht']} gelöscht – "
               f"{stats.get('eintraege', '?')} Schlüsselbunde auf allen Geräten.")
        self.status.set(msg); self.app._set_status(msg, "ok")
        try: self.app.kontakte_refresh()
        except Exception: pass

    def run(self):
        try:
            target = sync.target_from_config(self._config())
        except (sync.SyncError, KeyError) as e:
            self.status.set(f"Achtung: {e}"); return
        pw = self.pw.get()
        if not pw: self.status.set("Achtung: Bitte das Sync-Passwort eingeben."); return
        self._remember()
        self.status.set("Gleiche ab … (Schlüssel aus dem Passwort ableiten, Ablage lesen und schreiben)")
        self.app._run_bg("Geräte-Sync …", lambda: sync.sync_once(target, pw, self.folder), self._done)

    def export(self):
        pw = self.pw.get()
        if not pw: self.status.set("Achtung: Bitte das Sync-Passwort eingeben."); return
        p = filedialog.asksaveasfilename(title="Tresor exportieren", initialfile=sync.FILE_NAME, defaultextension=".trps",
                                         filetypes=[("Tropfen-Sync", ".trps")])
        if not p: return
        def work():
            data = sync.export_blob(pw, self.folder)
            with open(p, "wb") as fh: fh.write(data)
            return {"neu": 0, "geaendert": 0, "geloescht": 0, "eintraege": "alle"}
        self.app._run_bg("Exportiere Tresor …", work, lambda r, e: self.status.set(f"Achtung: {e}" if e else f"✓ Gespeichert: {p}"))

    def import_(self):
        pw = self.pw.get()
        if not pw: self.status.set("Achtung: Bitte das Sync-Passwort des anderen Geräts eingeben."); return
        p = filedialog.askopenfilename(title="Tresor importieren", filetypes=[("Tropfen-Sync", ".trps"), ("Alle", "*.*")])
        if not p: return
        def work():
            with open(p, "rb") as fh: return sync.import_blob(fh.read(), pw, self.folder)
        self.app._run_bg("Importiere Tresor …", work, self._done)

    def close(self):
        try: self._remember()
        except (OSError, sync.SyncError): pass
        self.win.destroy()


def auto_sync(app, folder: str):
    """Beim Start: still im Hintergrund abgleichen, wenn eingerichtet (Passwort gemerkt + „automatisch“)."""
    try: dev = sync.load_device(folder)
    except ValueError: return                              # Schlüsselbunde gesperrt: erst nach dem Entsperren
    if not (dev.get("auto") and dev.get("pw") and dev.get("ziele")): return
    def bg():
        try:
            st = sync.sync_once(sync.target_from_config(dev["ziele"]), dev["pw"], folder)
            msg = (f"Geräte-Sync: {st['neu']} neu, {st['geaendert']} geändert, {st['geloescht']} gelöscht.", "ok")
        except Exception as e:                                   # nie den Start stören
            msg = (f"Geräte-Sync nicht möglich: {e}", "warn"); st = None
        def ui():
            app._set_status(*msg)
            if st: app.kontakte_refresh()
        try: app.after(0, ui)
        except Exception: pass
    threading.Thread(target=bg, daemon=True).start()
