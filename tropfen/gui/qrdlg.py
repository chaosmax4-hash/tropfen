"""Einmal-QR (Punkt 34): aktuellen Schlüsselbund als ruhenden QR-Code zeigen (kurz gültig, je Gerät nur einmal
annehmbar, immer mit Code) – und einen QR-Link (aus der Handy-Kamera kopiert) übernehmen. (3.9.7) Derselbe QR koppelt auch ein
weiteres Gerät mit dem Geräte-Sync (data/koppeln.py)."""
import json, time
import tkinter as tk
from tkinter import ttk, simpledialog

from tropfen.data import koppeln, qrbund, qr
from tropfen.gui import bausteine as B, mass, theme
from tropfen.data.bundle import bundle_make, bundle_parse, bundle_to_json
from tropfen.i18n import t as _t

MINUTES = {"5 Minuten": 5, "15 Minuten": 15, "1 Stunde": 60}


def import_text(app, text: str) -> bool:
    """QR-Link/-Text übernehmen: Code abfragen (falls nötig), Schlüsselbund einsetzen und gleich speichern."""
    try:
        head = qrbund.peek(text)
        code = None
        if head["needs_code"]:
            code = simpledialog.askstring("Einmal-QR", "Dieser QR ist mit einem Code geschützt.\nCode (12 Zeichen, steht beim Absender unter dem QR):", parent=app)
            if not code: return False
        b = qrbund.open_qr(text, code, qrbund.load_used())
        paket = koppeln.lesen(b) if koppeln.ist_paket(b) else None
        if paket is None:
            d, warn = bundle_parse(b)
            if not app._trotzdem(warn): return False    # (C-30) „Nein“: nichts übernehmen – der QR gilt dann weiter
        qrbund.mark_used(head["id"])               # (Grok C-22) erst vermerken – geht das nicht, nicht übernehmen
    except (qrbund.QRError, ValueError) as e:
        app._fail("Einmal-QR", e); return False
    if paket is not None:                          # (3.9.7) kein Schlüsselbund, sondern: dieses Gerät mit dem Geräte-Sync verbinden
        from tropfen.gui import syncdlg
        return syncdlg.koppeln_annehmen(app, paket)
    app._apply_bundle(d, warn, "Einmal-QR", gefragt=True)
    name = simpledialog.askstring("Einmal-QR", "Schlüsselbund übernommen. Unter welchem Namen speichern?",
                                  initialvalue=str(b.get("name") or ""), parent=app)
    if name: app.kontakt_save(name)
    return True


class QRDialog(B.Fenster):
    """inhalt=None: der Schlüsselbund im Hauptfenster. Sonst eine Funktion, die den Inhalt liefert (Gerät koppeln)."""

    def __init__(self, app, inhalt=None):
        super().__init__(app, "Weiteres Gerät koppeln" if inhalt else "Einmal-QR – Schlüsselbund auf ein anderes Gerät bringen", 560, geheim=True)
        self.app, self.after_id, self.exp, self.inhalt = app, None, 0, inhalt
        f = self.innen
        k = B.karte(f, "Auf ein anderes Gerät bringen")
        B.text(k, "Das andere Gerät scannt den QR-Code mit der Kamera (es öffnet sich Tropfen im Browser) oder du fügst den Link dort in Tropfen ein. "
                  "Es übernimmt Ablageort, Token und Sync-Passwort und gleicht sofort ab." if inhalt else
                  "Das andere Gerät scannt den Code mit der Kamera – es öffnet sich Tropfen im Browser – oder du fügst den Link dort in Tropfen "
                  "ein. Jedes Gerät nimmt ihn nur einmal an.").pack(fill="x", pady=(0, 8))
        row = B.Fluss(k); row.pack(fill="x")
        row.dazu(ttk.Label(row, text="Gültig:"), mit=True)
        self.minutes = tk.StringVar(value=_t("15 Minuten"))
        self._min_map = {_t(k_): v for k_, v in MINUTES.items()}
        row.dazu(ttk.Combobox(row, textvariable=self.minutes, values=list(self._min_map), state="readonly", width=14))
        row.dazu(ttk.Button(row, text="QR zeigen", command=self.make, style="Haupt.TButton"))
        self.kopier_btn = row.dazu(ttk.Button(row, text="Link kopieren", command=self.kopieren, state="disabled"))
        # (3.9.7, Grok A8) immer mit Code – ohne Code stünde der ganze Schlüsselbund lesbar im QR
        self.seite = mass.px(360)
        self.canvas = tk.Canvas(k, width=self.seite, height=self.seite, background="#ffffff", highlightthickness=0)
        self.canvas._tropfen_fest = True
        self.info = tk.StringVar(value="Zum QR gehört ein Code mit 12 Zeichen. Sag ihn der anderen Person am besten am Telefon oder persönlich.")
        self.info_lbl = B.text(k, textvariable=self.info, rolle="mut"); self.info_lbl.pack(fill="x", pady=(8, 0))
        if inhalt and inhalt()["ziele"]["art"] in ("gist", "repo"):        # (Grok P-1) was tun, wenn jemand mitgelesen hat
            B.hinweis(k, koppeln.TOKEN_HINWEIS, pady=(8, 4))
            ttk.Button(k, text="GitHub-Token erneuern…", command=lambda: B.webseite(koppeln.TOKEN_SEITE, self)).pack(anchor="w")
        if not inhalt:
            k = B.karte(f, "Von einem anderen Gerät übernehmen", pady=(0, 0))
            B.text(k, "Den Link aus der Handy-Kamera hier einfügen:").pack(fill="x", pady=(0, 4))
            row2 = B.Fluss(k); row2.pack(fill="x")
            self.paste = row2.dazu(ttk.Entry(row2, width=30), dehnen=True)
            row2.dazu(ttk.Button(row2, text="Übernehmen", command=self.take))
            row2.dazu(ttk.Button(row2, text="Aus Foto oder Scan…", command=self.bild))
        B.knopfzeile(f, ("Schließen", self.close, "rechts"))
        self.protocol("WM_DELETE_WINDOW", self.close)

    def kopieren(self):
        if B.kopieren(self.app, self.text, geheim=True): self.app._set_status("QR-Link kopiert. Den Code schickst du besser auf einem anderen Weg.", "ok")
        else: self.app._set_status(B.KOPIEREN_GEHT_NICHT, "err")

    def _bund(self) -> dict:
        a = self.app
        a._extra_bytes()
        obj = json.loads(bundle_to_json(bundle_make(a.master1.get(), a.master2.get(), a.master3.get(), a.extra3.get())))
        if a._bund_name(): obj["name"] = a._bund_name()
        return obj

    def make(self):
        a = self.app
        try:
            obj = (self.inhalt or self._bund)()
            r = qrbund.make(obj, self._min_map.get(self.minutes.get(), 15), qrbund.new_code())
            m = qr.encode(r["text"])
        except (ValueError, qrbund.QRError) as e:
            a._fail("Einmal-QR", e); return
        self.text, self.code, self.exp = r["text"], r["code"], r["exp"]
        if self.after_id:                                          # zweiter Klick: nur eine Uhr laufen lassen
            try: self.after_cancel(self.after_id)
            except Exception: pass
        self.canvas.pack(pady=(10, 0), before=self.info_lbl); self.kopier_btn.configure(state="normal")
        self.info_lbl.configure(font=theme.schrift("gross"), foreground=theme.farbe(""), anchor="center")
        self.draw(m)
        self.tick()
        B.anpassen(self)

    def draw(self, m):
        c = self.canvas; c.delete("all")
        n = len(m) + 8; px = max(3, round(mass.px(400) / n)); s = self.seite = px * n; off = 4 * px     # ganze Pixel je Feld: gut zu scannen
        c.configure(width=s, height=s)
        c.create_rectangle(0, 0, s, s, fill="#ffffff", outline="")
        for y, row in enumerate(m):
            x0 = None
            for x, v in enumerate(row + [False]):                   # dunkle Läufe als ein Rechteck (schneller)
                if v and x0 is None: x0 = x
                elif not v and x0 is not None:
                    c.create_rectangle(off + x0 * px, off + y * px, off + x * px, off + (y + 1) * px, fill="#000000", outline="")
                    x0 = None

    def tick(self):
        left = int(self.exp - time.time())
        if left <= 0:
            self.after_id = None; self.text = ""; self.kopier_btn.configure(state="disabled")
            self.canvas.delete("all"); self.info.set(_t("Abgelaufen – bei Bedarf einen neuen QR zeigen.")); return
        code = (_t("Code: ") + self.code + "   ") if self.code else ""
        self.info.set(code + _t("noch {0}:{1}").replace("{0}", str(left // 60)).replace("{1}", f"{left % 60:02d}"))
        self.after_id = self.after(1000, self.tick)

    def bild(self):
        """(3.9.7) QR-Code aus einem Bild lesen, z. B. einem Bildschirmfoto"""
        from tropfen.gui.kartendlg import aus_bild
        t = aus_bild(self).strip()
        if t: self.paste.delete(0, "end"); self.paste.insert(0, t); self.take()

    def take(self):
        t = self.paste.get().strip()
        if not t: return
        if import_text(self.app, t): self.close()

    def close(self):
        if self.after_id:
            try: self.after_cancel(self.after_id)
            except Exception: pass
        self.destroy()


def open_dialog(app):
    return QRDialog(app)
