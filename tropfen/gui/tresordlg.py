"""Oberfläche (3.9.7): gespeicherte Schlüsselbunde auf diesem Gerät verschlüsseln und beim Start entsperren.
   Logik und Aufbau: tropfen/data/tresor.py. Gleiche Fenster am PC und (über tkweb) auf dem Handy."""
import os, threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tropfen.data import tresor
from tropfen.i18n import t as _t

GRUEN, ORANGE, GRAU = "#1d6b2a", "#b35900", "#555555"


def konto_name() -> str:
    d = tresor.konto_dienst()
    return _t(tresor.KONTO_NAMEN[d]) if d else ""


def _bg(win, fn, done):
    """fn() im Hintergrund (Argon2id dauert etwa eine Sekunde), done(ergebnis, fehler) im Oberflächen-Thread. Der
       Oberflächen-Thread fragt nach, ob es fertig ist – aus einem fremden Thread darf man Tk nicht anfassen."""
    box = {}

    def lauf():
        try: box["r"] = fn()
        except Exception as x: box["e"] = x
    th = threading.Thread(target=lauf, name="Tropfen-Schutz", daemon=True); th.start()

    def fertig():
        if th.is_alive(): win.after(40, fertig)
        else: done(box.get("r"), box.get("e"))
    win.after(20, fertig)


def beim_start(app, ordner: str, danach=None) -> None:
    """Beim Programmstart: über das Benutzerkonto öffnen (ohne Eingabe); geht das nicht, nach dem Passwort fragen."""
    try: z = tresor.zustand(ordner)
    except ValueError as e:
        app._set_status(str(e), "err"); return
    if z != "zu":
        if danach: danach()
        return

    def fertig(offen, _e):
        app.kontakte_refresh(select=app._config.get("bund_name", ""))
        if offen:
            if danach: danach()
        else: OeffnenDialog(app, ordner, danach)
    _bg(app, lambda: tresor.oeffnen_konto(ordner), fertig)


def zustand_text(ordner: str) -> str:
    """Kurzer Zusatz für die Zeile unter den gespeicherten Schlüsselbunden."""
    try: z = tresor.zustand(ordner)
    except ValueError as e: return str(e)
    return {"aus": _t("auf diesem Gerät lesbar – „Schützen…“ verschlüsselt sie"), "zu": _t("gesperrt – „Schützen…“ zum Entsperren"),
            "offen": _t("auf diesem Gerät verschlüsselt")}[z]


class OeffnenDialog:
    def __init__(self, app, ordner: str, danach=None):
        self.app, self.ordner, self.danach = app, ordner, danach
        arten = tresor.arten(ordner)
        t = self.win = tk.Toplevel(app); t.title("Gespeicherte Schlüsselbunde entsperren"); t.geometry("620x260")
        f = ttk.Frame(t, padding=12); f.pack(fill="both", expand=True)
        ttk.Label(f, wraplength=580, justify="left", text=_t(
            "Deine gespeicherten Schlüsselbunde sind verschlüsselt. Passwort eingeben – es gilt, bis Tropfen beendet wird.")
            if "passwort" in arten else _t(
            "Deine gespeicherten Schlüsselbunde sind mit dem Benutzerkonto verschlüsselt, unter dem sie angelegt wurden. "
            "Hier passt es nicht (anderes Konto, neu installiertes System?). Mit der Wiederherstellungsdatei gehen sie auf.")).pack(fill="x")
        self.pw = tk.StringVar()
        if "passwort" in arten:
            r = ttk.Frame(f); r.pack(fill="x", pady=8)
            ttk.Label(r, text="Passwort:", width=12).pack(side="left")
            e = ttk.Entry(r, textvariable=self.pw, width=44, show="•"); e.pack(side="left", fill="x", expand=True)
            e.bind("<Return>", lambda _e: self.auf()); e.focus_set()
        self.info = tk.StringVar(); self.info_lbl = ttk.Label(f, textvariable=self.info, wraplength=580, justify="left"); self.info_lbl.pack(fill="x")
        b = ttk.Frame(f); b.pack(fill="x", pady=(10, 0))
        if "passwort" in arten: ttk.Button(b, text="Entsperren", command=self.auf).pack(side="left")
        if "wiederherstellung" in arten: ttk.Button(b, text="Wiederherstellungsdatei…", command=self.datei).pack(side="left", padx=6)
        ttk.Button(b, text="Später", command=t.destroy).pack(side="right")

    def _versuch(self, geheim: str, falsch: str):
        self.info.set(_t("Prüfe …")); self.info_lbl.configure(foreground=GRAU)

        def done(ok, err):
            if not self.win.winfo_exists(): return
            if err is None and ok:
                self.win.destroy(); self.app.kontakte_refresh(select=self.app._config.get("bund_name", ""))
                self.app._set_status("Gespeicherte Schlüsselbunde entsperrt.", "ok")
                if self.danach: self.danach()
                return
            self.info.set(_t(str(err)) if err else _t(falsch)); self.info_lbl.configure(foreground=ORANGE)
        _bg(self.win, lambda: tresor.oeffnen(geheim, self.ordner), done)

    def auf(self):
        if self.pw.get(): self._versuch(self.pw.get(), "Das Passwort stimmt nicht.")

    def datei(self):
        k = wieder_laden(self.win)
        if k: self._versuch(k, "Dieser Wiederherstellungsschlüssel gehört nicht zu diesen Schlüsselbunden.")


def wieder_laden(parent) -> str:
    p = filedialog.askopenfilename(parent=parent, title=_t("Wiederherstellungsschlüssel laden"),
                                   filetypes=[(_t("Textdatei"), "*.txt"), (_t("Alle Dateien"), "*.*")])
    if not p: return ""
    from tropfen.laufwerk.kopf import wh2_aus_text
    try:
        with open(p, encoding="utf-8") as f: k = wh2_aus_text(f.read(1 << 16))
    except (OSError, UnicodeDecodeError) as e:
        messagebox.showerror(_t("Wiederherstellungsschlüssel"), str(e), parent=parent); return ""
    if not k: messagebox.showerror(_t("Wiederherstellungsschlüssel"), _t("In der Datei steht kein Wiederherstellungsschlüssel mit 512 Zeichen."), parent=parent)
    return k


def wieder_speichern(parent, ordner: str) -> str:
    """Neuen 512-Zeichen-Schlüssel würfeln und als Datei speichern lassen. Rückgabe: der Schlüssel – oder "" (abgebrochen)."""
    from tropfen.laufwerk.kopf import wh2_aus_text, wh2_neu
    wh = wh2_neu()
    p = filedialog.asksaveasfilename(parent=parent, title=_t("Wiederherstellungsschlüssel speichern"), defaultextension=".txt",
                                     initialfile="Tropfen-Schluesselbunde-Wiederherstellung.txt")
    if not p: return ""
    if os.path.normcase(os.path.realpath(p)).startswith(os.path.normcase(os.path.realpath(tresor.tresor_ordner(ordner))) + os.sep):
        messagebox.showerror(_t("Wiederherstellungsschlüssel"), _t(
            "Das ist der Ordner mit den Schlüsselbunden selbst – dort wäre der Schlüssel genau dann weg, wenn du ihn brauchst. "
            "Bitte woanders speichern (z. B. USB-Stick)."), parent=parent)
        return ""
    try:
        with open(p, "w", encoding="utf-8") as f:
            f.write(_t("Tropfen – Wiederherstellungsschlüssel für die gespeicherten Schlüsselbunde (512 Zeichen):") + f"\n{wh}\n\n"
                    + _t("Sicher aufheben (z. B. USB-Stick). Wer diese Datei UND den Tropfen-Ordner hat, kann die Schlüsselbunde öffnen.") + "\n")
        with open(p, encoding="utf-8") as f: gut = wh2_aus_text(f.read()) == "".join(wh.split())
    except (OSError, UnicodeDecodeError) as e:
        messagebox.showerror(_t("Wiederherstellungsschlüssel"), str(e), parent=parent); return ""
    if not gut: messagebox.showerror(_t("Wiederherstellungsschlüssel"), _t("Die Datei ließ sich nicht richtig speichern."), parent=parent); return ""
    return wh


class SchutzDialog:
    def __init__(self, app, ordner: str):
        self.app, self.ordner = app, ordner
        if tresor.zustand(ordner) == "zu": OeffnenDialog(app, ordner); return
        t = self.win = tk.Toplevel(app); t.title("Gespeicherte Schlüsselbunde schützen"); t.geometry("740x520")
        self.f = ttk.Frame(t, padding=12); self.f.pack(fill="both", expand=True)
        self.info = tk.StringVar(); self.zeigen()

    def zeigen(self):
        for w in self.f.winfo_children(): w.destroy()
        (self._aus if tresor.zustand(self.ordner) == "aus" else self._an)()
        self.info_lbl = ttk.Label(self.f, textvariable=self.info, wraplength=700, justify="left"); self.info_lbl.pack(fill="x", pady=(8, 0))
        ttk.Button(self.f, text="Schließen", command=self.win.destroy).pack(anchor="e", pady=(8, 0))

    def _text(self, s, **kw): ttk.Label(self.f, text=_t(s), wraplength=700, justify="left", **kw).pack(fill="x", pady=(0, 8))

    def _aus(self):
        self._text("Deine gespeicherten Schlüsselbunde liegen im Moment lesbar auf diesem Gerät. Wer an den Ordner kommt, kann damit "
                   "alles entschlüsseln. Tropfen kann sie verschlüsseln (wie immer erst S1, dann S2) und beim Start wieder öffnen:")
        k = konto_name(); self.art = tk.StringVar(value="konto" if k else "passwort")
        if k:
            ttk.Radiobutton(self.f, variable=self.art, value="konto", command=self._felder,
                            text=_t(f"Mit dem {k} – nichts eintippen")).pack(anchor="w")
            self._text("Schützt vor anderen Benutzern und wenn jemand die Platte ausbaut oder den Ordner kopiert – nicht vor einem "
                       "Schadprogramm unter deinem eigenen Konto.", foreground=GRAU)
        ttk.Radiobutton(self.f, variable=self.art, value="passwort", command=self._felder,
                        text=_t("Mit einem Passwort – einmal bei jedem Start eingeben")).pack(anchor="w")
        self._text("Der stärkere Schutz: Solange Tropfen nicht entsperrt ist, kommt niemand an die Schlüsselbunde.", foreground=GRAU)
        self.p1, self.p2, self.staerke = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.pwf = ttk.Frame(self.f); self.pwf.pack(fill="x")
        for lbl, var in (("Passwort:", self.p1), ("Wiederholen:", self.p2)):
            r = ttk.Frame(self.pwf); r.pack(fill="x", pady=2)
            ttk.Label(r, text=lbl, width=14).pack(side="left"); ttk.Entry(r, textvariable=var, width=44, show="•").pack(side="left")
            if var is self.p1: ttk.Label(r, textvariable=self.staerke, foreground=GRAU).pack(side="left", padx=8)
        self.p1.trace_add("write", lambda *_a: self._staerke())
        self.wieder = tk.BooleanVar(value=True)
        ttk.Checkbutton(self.f, variable=self.wieder, text="Wiederherstellungsschlüssel als Datei sichern (512 Zeichen) – dringend empfohlen").pack(anchor="w", pady=(10, 0))
        self._text("Er öffnet die Schlüsselbunde, wenn das System neu installiert wird oder du das Passwort vergisst. Ohne ihn wären "
                   "sie dann verloren.", foreground=GRAU)
        self.ein = ttk.Button(self.f, text="Jetzt verschlüsseln", command=self.einschalten); self.ein.pack(anchor="w", pady=(4, 0))
        self._felder()

    def _felder(self):
        for r in self.pwf.winfo_children():
            for w in r.winfo_children():
                if isinstance(w, ttk.Entry): w.configure(state="normal" if self.art.get() == "passwort" else "disabled")

    def _staerke(self):
        from tropfen.core.staerke import schaetzen
        self.staerke.set(_t(f"etwa {int(schaetzen(self.p1.get()))} Bit (nötig: {tresor.MIN_BITS})") if self.p1.get() else "")

    def _melden(self, text, farbe=ORANGE):
        self.info.set(_t(text)); self.info_lbl.configure(foreground=farbe)

    def einschalten(self):
        pw = self.p1.get() if self.art.get() == "passwort" else None
        try:
            if pw is not None:
                tresor.pruefe_passwort(pw)
                if pw != self.p2.get(): raise ValueError("Die beiden Passwörter sind verschieden.")
        except ValueError as e: self._melden(str(e)); return
        wh = None
        if self.wieder.get():
            wh = wieder_speichern(self.win, self.ordner)
            if not wh: self._melden("Nicht verschlüsselt: erst den Wiederherstellungsschlüssel speichern (oder das Häkchen wegnehmen)."); return
        elif not messagebox.askyesno(_t("Ohne Wiederherstellungsschlüssel"), _t(
                "Ohne Wiederherstellungsschlüssel sind die Schlüsselbunde verloren, wenn das System neu installiert wird oder du das "
                "Passwort vergisst. Trotzdem ohne einschalten?"), parent=self.win): return
        konto = self.art.get() == "konto"                 # hier lesen: im Hintergrund darf man Tk nicht anfassen
        self._arbeit(lambda: tresor.einrichten(self.ordner, konto=konto, passwort=pw, wieder=wh),
                     lambda n: f"Verschlüsselt: {n} Dateien. Jede wurde zurückgelesen und verglichen, bevor die lesbare gelöscht wurde.")

    def _arbeit(self, fn, text):
        self._melden("Arbeitet …", GRAU)

        def done(r, e):
            if not self.win.winfo_exists(): return
            self.zeigen(); self.app.kontakte_refresh()
            self._melden(str(e) if e else text(r), ORANGE if e else GRUEN)
        _bg(self.win, fn, done)

    def _an(self):
        arten = tresor.arten(self.ordner); k = konto_name()
        namen = [n for a, n in (("konto", k or _t("Benutzerkonto")), ("passwort", _t("Passwort")), ("wiederherstellung", _t("Wiederherstellungsschlüssel (512 Zeichen)"))) if a in arten]
        self._text("Deine gespeicherten Schlüsselbunde sind auf diesem Gerät verschlüsselt. Es öffnet sie eines davon:")
        self._text(" · ".join(namen), foreground=GRUEN)
        if "wiederherstellung" not in arten:
            self._text("Achtung: Es gibt keinen Wiederherstellungsschlüssel. Wird das System neu installiert oder das Passwort vergessen, "
                       "sind die Schlüsselbunde verloren.", foreground=ORANGE)
        kn = [("Passwort ändern…" if "passwort" in arten else "Passwort dazunehmen…", self.passwort),
              ("Neuer Wiederherstellungsschlüssel…", self.wieder_neu)]
        if k: kn.append((_t(f"{k} nicht mehr benutzen") if "konto" in arten else _t(f"{k} dazunehmen"), self.konto))
        if "passwort" in arten: kn.append(("Jetzt sperren", self.sperren))
        kn.append(("Schutz ausschalten…", self.ausschalten))
        for txt, cmd in kn: ttk.Button(self.f, text=txt, command=cmd).pack(anchor="w", pady=2)

    def passwort(self): PasswortDialog(self)

    def wieder_neu(self):
        wh = wieder_speichern(self.win, self.ordner)
        if wh: self._arbeit(lambda: tresor.schloss_setzen("wiederherstellung", wh, self.ordner), lambda _r: "Neuer Wiederherstellungsschlüssel gilt – der alte nicht mehr.")

    def konto(self):
        weg = "konto" in tresor.arten(self.ordner)
        self._arbeit(lambda: tresor.schloss_setzen("konto", None if weg else "an", self.ordner), lambda _r: "Gespeichert.")

    def sperren(self):
        tresor.sperren(self.ordner); self.win.destroy(); self.app.kontakte_refresh(select="")
        self.app._set_status("Gespeicherte Schlüsselbunde gesperrt.", "ok")

    def ausschalten(self):
        if messagebox.askyesno(_t("Schutz ausschalten"), _t("Danach liegen die Schlüsselbunde wieder lesbar auf diesem Gerät. Wirklich ausschalten?"), parent=self.win):
            self._arbeit(lambda: tresor.ausschalten(self.ordner), lambda n: f"Ausgeschaltet: {n} Dateien sind wieder lesbar.")


class PasswortDialog:
    def __init__(self, sd: SchutzDialog):
        self.sd = sd
        t = self.win = tk.Toplevel(sd.win); t.title("Passwort für die gespeicherten Schlüsselbunde"); t.geometry("560x190")
        f = ttk.Frame(t, padding=12); f.pack(fill="both", expand=True)
        self.p1, self.p2, self.info = tk.StringVar(), tk.StringVar(), tk.StringVar()
        for lbl, var in (("Neues Passwort:", self.p1), ("Wiederholen:", self.p2)):
            r = ttk.Frame(f); r.pack(fill="x", pady=2)
            ttk.Label(r, text=lbl, width=16).pack(side="left"); ttk.Entry(r, textvariable=var, width=40, show="•").pack(side="left")
        ttk.Label(f, textvariable=self.info, foreground=ORANGE, wraplength=520, justify="left").pack(fill="x", pady=4)
        b = ttk.Frame(f); b.pack(fill="x")
        ttk.Button(b, text="Speichern", command=self.ok).pack(side="left"); ttk.Button(b, text="Abbrechen", command=t.destroy).pack(side="left", padx=6)

    def ok(self):
        try:
            tresor.pruefe_passwort(self.p1.get())
            if self.p1.get() != self.p2.get(): raise ValueError("Die beiden Passwörter sind verschieden.")
        except ValueError as e: self.info.set(_t(str(e))); return
        pw = self.p1.get(); self.win.destroy()
        self.sd._arbeit(lambda: tresor.schloss_setzen("passwort", pw, self.sd.ordner), lambda _r: "Das neue Passwort gilt ab sofort.")
