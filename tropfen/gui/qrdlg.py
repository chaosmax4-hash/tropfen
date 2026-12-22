"""Einmal-QR (Punkt 34): aktuellen Schlüsselbund als ruhenden QR-Code zeigen (kurz gültig, je Gerät nur einmal
annehmbar, optional mit Code) – und einen QR-Link (aus der Handy-Kamera kopiert) übernehmen."""
import json, time
import tkinter as tk
from tkinter import ttk, simpledialog

from tropfen.data import qrbund, qr
from tropfen.data.bundle import bundle_make, bundle_parse, bundle_to_json
from tropfen.i18n import t as _t

MINUTES = {"5 Minuten": 5, "15 Minuten": 15, "1 Stunde": 60}


def import_text(app, text: str) -> bool:
    """QR-Link/-Text übernehmen: Code abfragen (falls nötig), Schlüsselbund einsetzen und gleich speichern."""
    try:
        head = qrbund.peek(text)
        code = None
        if head["needs_code"]:
            code = simpledialog.askstring("Einmal-QR", "Dieser QR ist mit einem Code geschützt.\nCode (8 Zeichen, steht beim Absender unter dem QR):", parent=app)
            if not code: return False
        b = qrbund.open_qr(text, code, qrbund.load_used())
        d, warn = bundle_parse(b)
        qrbund.mark_used(head["id"])               # (Grok C-22) erst vermerken – geht das nicht, nicht übernehmen
    except (qrbund.QRError, ValueError) as e:
        app._fail("Einmal-QR", e); return False
    if not app._apply_bundle(d, warn, "Einmal-QR"): return False      # (C-30) „Nein“: nichts übernehmen, nichts speichern
    name = simpledialog.askstring("Einmal-QR", "Schlüsselbund übernommen. Unter welchem Namen speichern?",
                                  initialvalue=str(b.get("name") or ""), parent=app)
    if name: app.kontakt_save(name)
    return True


class QRDialog(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app, self.after_id, self.exp = app, None, 0
        self.title("Einmal-QR – Schlüsselbund übertragen")
        f = ttk.Frame(self, padding=10); f.pack(fill="both", expand=True)
        ttk.Label(f, text="Zeigt den aktuellen Schlüsselbund (Master S1/S2/S3 + Zusatzschlüssel) als QR-Code. Das andere Gerät "
                          "scannt ihn mit der Kamera (öffnet Tropfen Web) oder fügt den Link in Tropfen ein. Jedes Gerät nimmt ihn "
                          "nur einmal an; nach Ablauf ist er ungültig.", wraplength=520, justify="left").pack(anchor="w")
        row = ttk.Frame(f); row.pack(fill="x", pady=6)
        ttk.Label(row, text="Gültig:").pack(side="left")
        self.minutes = tk.StringVar(value=_t("15 Minuten"))
        self._min_map = {_t(k): v for k, v in MINUTES.items()}
        ttk.Combobox(row, textvariable=self.minutes, values=list(self._min_map), state="readonly", width=12).pack(side="left", padx=4)
        # (3.9.7, Grok A8) immer mit Code – ohne Code stünde der ganze Schlüsselbund lesbar im QR
        ttk.Label(row, text="geschützt mit Code (Code mündlich sagen)").pack(side="left", padx=8)
        ttk.Button(row, text="QR zeigen", command=self.make).pack(side="right")
        self.canvas = tk.Canvas(f, width=360, height=360, background="#ffffff", highlightthickness=0)
        self.canvas.pack(pady=4)
        self.info = tk.StringVar(value="")
        ttk.Label(f, textvariable=self.info, font=("Consolas", 12), justify="center").pack()
        ttk.Separator(f).pack(fill="x", pady=8)
        ttk.Label(f, text="Empfangen: Link aus der Handy-Kamera hier einfügen").pack(anchor="w")
        row2 = ttk.Frame(f); row2.pack(fill="x")
        self.paste = ttk.Entry(row2); self.paste.pack(side="left", fill="x", expand=True)
        ttk.Button(row2, text="Übernehmen", command=self.take).pack(side="left", padx=4)
        ttk.Button(f, text="Schließen", command=self.close).pack(anchor="e", pady=(8, 0))
        self.protocol("WM_DELETE_WINDOW", self.close)

    def make(self):
        a = self.app
        try:
            a._extra_bytes()
            b = bundle_make(a.master1.get(), a.master2.get(), a.master3.get(), a.extra3.get())
            obj = json.loads(bundle_to_json(b))
            from tropfen.data import kontakte
            nm = kontakte.name_from_label(a.kontakt.get()) if hasattr(a, "kontakt") else ""
            if nm: obj["name"] = nm
            r = qrbund.make(obj, self._min_map.get(self.minutes.get(), 15), qrbund.new_code())
            m = qr.encode(r["text"])
        except (ValueError, qrbund.QRError) as e:
            a._fail("Einmal-QR", e); return
        self.text, self.code, self.exp = r["text"], r["code"], r["exp"]
        self.draw(m)
        self.tick()

    def draw(self, m):
        c = self.canvas; c.delete("all")
        n = len(m) + 8; px = max(2, 360 // n); off = (360 - px * n) // 2 + 4 * px
        c.create_rectangle(0, 0, 360, 360, fill="#ffffff", outline="")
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
            self.canvas.delete("all"); self.info.set(_t("Abgelaufen – bei Bedarf einen neuen QR zeigen.")); return
        code = (_t("Code: ") + self.code + "   ") if self.code else ""
        self.info.set(code + _t("noch {0}:{1}").replace("{0}", str(left // 60)).replace("{1}", f"{left % 60:02d}"))
        self.after_id = self.after(1000, self.tick)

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
