"""Anwendungs-Schicht: Bedienteil „Direktverbindung“ – Verbinden/Trennen, Vergleichscode beim Schlüsseltausch, Chat,
   Dateien (beliebig groß, direkt in den Empfangsordner), Fortschritt, Tempo-Anzeige. Wird im Fenster „Live-Funk“ der
   Fenster Live-Funk benutzt (bedient auch über die Live-Leiste des Hauptfensters) (dieselbe Engine wie Live-Funk).

   Das Bedienteil rechnet nichts selbst: Befehle gehen über runner.call() an die Engine im Empfangs-Thread, Ereignisse
   kommen über das Fenster (host._poll -> chat.event). Die Schlüssel der Verbindung werden einmal je Schlüsselbund im
   Hintergrund abgeleitet (derive_link_keys)."""
from tropfen.i18n import anzeige, t as _t, zitat
import datetime, os, re, subprocess, sys, threading, time

from tropfen import deps, resources
from tropfen.deps import SOUNDDEVICE_HINT
from tropfen.app.jobs import DEFAULT_EXTRA3, DEFAULT_MASTER1, DEFAULT_MASTER2, DEFAULT_MASTER3
from tropfen.audio.link import mode_text
from tropfen.audio.presets import CR_NAMEN, HAND_STUFEN, STUFEN_NAMEN, hand_mode, hand_text
from tropfen.core.keys import parse_extra
from tropfen.core.linkkeys import HAS_KEM, HAS_X25519, KEM_BACKEND, LinkKeys
from tropfen.core.primitives import clear_secret_caches
from tropfen.data.bundle import bundle_fingerprint, bundle_pruefwert
from tropfen.data import tresor
from tropfen.data.fileio import write_private_file
from tropfen.data.filetypes import detect_file, human_size, typ_text
from tropfen.textutil import _de

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
except ImportError:                     # nur mit GUI benutzt
    tk = ttk = filedialog = messagebox = None

LEGAL = ("Rechtlicher Hinweis: Im Amateurfunk sind verschlüsselte Aussendungen verboten; auf PMR446, Freenet und CB "
         "sind Datenaussendungen je nach Land eingeschränkt (Hilfe, Kapitel 23).")
STATE_TEXT = {"aus": "aus", "startet": "startet …", "frei": "Empfang läuft – bereit, nicht verbunden",
              "getrennt": "Empfang läuft – nicht verbunden", "ruft": "ruft die Gegenstelle …",
              "antwortet": "Verbindungsaufbau …", "verbindet": "Verbindungsaufbau …", "verbunden": "VERBUNDEN"}
COLORS = {"ok": "#1d6b2a", "warn": "#b35900", "err": "#a00000", "": ""}
MIN_TX_S = 15.0                         # kürzeste erlaubte „längste Sendung“ (Verbindungsaufbau mit Tausch ≈ 11 s am Stück)
STUFEN_LABELS = {k: STUFEN_NAMEN[k] for k in ("frei", "walkie", "fm", "am", "chat")}
TEMPO_AUTO = "Auto (misst selbst)"


CR_CHOICES = ("1/2 (Standard)", "2/3", "3/4", "5/6", "1/3 (am robustesten)", "Auto")


def cr_index(label):
    """Fehlerschutz-Beschriftung -> Rate-Index 0 … 3 bzw. None (= automatisch)."""
    first = (label or "").split(" ")[0]
    return CR_NAMEN.index(first) if first in CR_NAMEN else None


def tempo_choices(ri=0) -> list:
    """(3.8.5) Tempo von Hand: Auto + Stufe 1 … 13 (Band × Modulation), kbit/s beim gewählten Fehlerschutz."""
    return [TEMPO_AUTO] + [hand_text(k, ri or 0) for k in range(1, len(HAND_STUFEN) + 1)]


def tempo_stufe(label):
    m = re.match(r"Stufe (\d+):", label or "")
    k = int(m.group(1)) if m else 0
    return k if 1 <= k <= len(HAND_STUFEN) else None


def tempo_fix(label: str, cr_label: str = CR_CHOICES[0]):
    """Beschriftungen -> "auto" oder (Band, Bit/Symbol, Rate-Index) für die Engine."""
    k = tempo_stufe(label)
    if k is None: return "auto"
    return hand_mode(k, cr_index(cr_label) or 0)


def tempo_vars(app):
    """Gemeinsame Tempo-Auswahl (Live-Leiste und Fenster Live-Funk): je Richtung Tempo + Fehlerschutz."""
    if "live_tx_lbl" in vars(app): return
    app.live_tx_lbl = tk.StringVar(value=TEMPO_AUTO); app.live_rx_lbl = tk.StringVar(value=TEMPO_AUTO)
    app.live_tx_cr = tk.StringVar(value=CR_CHOICES[0]); app.live_rx_cr = tk.StringVar(value=CR_CHOICES[0])
    app._tempo_boxes = []
    for crv in (app.live_tx_cr, app.live_rx_cr): crv.trace_add("write", lambda *a: _relabel(app))


def _relabel(app):
    """Fehlerschutz geändert: die kbit/s-Angaben der Stufen passen sich an (gewählte Stufe bleibt)."""
    for cb, tvar, crvar in app._tempo_boxes:
        vals = tempo_choices(cr_index(crvar.get()))
        try: cb.configure(values=vals)
        except Exception: pass
    for tvar, crvar in ((app.live_tx_lbl, app.live_tx_cr), (app.live_rx_lbl, app.live_rx_cr)):
        k = tempo_stufe(tvar.get())
        if k is not None:
            new = tempo_choices(cr_index(crvar.get()))[k]
            if new != tvar.get(): tvar.set(new)


def tempo_row(parent, app, test_cmd=None):
    """Zeile „Tempo senden [Stufe] Fehlerschutz [1/2] · empfangen [Stufe] Fehlerschutz [1/2] [Qualitätstest]“."""
    tempo_vars(app)
    r = ttk.Frame(parent)
    btn = None
    for i, (txt, tvar, crvar) in enumerate((("Tempo senden:", app.live_tx_lbl, app.live_tx_cr),
                                            ("Tempo empfangen:", app.live_rx_lbl, app.live_rx_cr))):
        line = ttk.Frame(r); line.pack(fill="x", pady=1)
        ttk.Label(line, text=txt, width=17).pack(side="left", padx=(0, 4))
        cb = ttk.Combobox(line, textvariable=tvar, values=tempo_choices(cr_index(crvar.get())), state="readonly", width=34)
        cb.pack(side="left")
        app._tempo_boxes.append((cb, tvar, crvar))
        ttk.Label(line, text="Fehlerschutz:").pack(side="left", padx=(10, 4))
        ttk.Combobox(line, textvariable=crvar, values=list(CR_CHOICES), state="readonly", width=14).pack(side="left")
        if i == 0:
            ttk.Label(line, text="(Auto = misst selbst, je Richtung)", foreground="#555555").pack(side="left", padx=8)
        if i == 1 and test_cmd is not None:
            btn = ttk.Button(line, text="Qualitätstest", command=test_cmd); btn.pack(side="left", padx=10)
    return r, btn


def default_recv_dir() -> str:
    shared = os.environ.get("TROPFEN_DOWNLOAD_DIR")       # Android: gemeinsamer Download-Ordner (privat ist ~)
    if shared and os.path.isdir(shared) and os.access(shared, os.W_OK): return os.path.join(shared, "Tropfen-Empfang")
    app = os.environ.get("TROPFEN_APP_DIR")               # Android ohne Dateizugriff: Ordner der App
    if app: return os.path.join(app, "Tropfen-Empfang")
    home = os.path.expanduser("~")
    dl = os.path.join(home, "Downloads")
    return os.path.join(dl if os.path.isdir(dl) else home, "Tropfen-Empfang")


def link_available() -> str:
    """Leer, wenn Live-Funk/Direktverbindung möglich ist – sonst der Hinweis, was fehlt."""
    if not deps.HAS_NP: return deps.NUMPY_HINT
    try:
        deps.optional("sounddevice", SOUNDDEVICE_HINT)
    except RuntimeError as e:
        return str(e)
    return ""


def dur_text(secs: float) -> str:
    if secs < 90: return f"{secs:.0f} s"
    if secs < 5400: return f"{secs / 60:.0f} min"
    if secs < 172800: return _t(f"{secs / 3600:.0f} Stunden")
    return _t(f"{secs / 86400:.0f} Tage")


def is_public(app) -> bool:
    return (app.master1.get() == DEFAULT_MASTER1 and app.master2.get() == DEFAULT_MASTER2
            and app.master3.get() == DEFAULT_MASTER3 and app.extra3.get() in ("", DEFAULT_EXTRA3))


def derive_link_keys(app, cache, done):
    """Schlüssel der Verbindung für den Schlüsselbund im Hauptfenster: aus cache (gleicher Schlüsselbund – erkannt am
       internen Prüfwert) oder im Hintergrund neu (≈ 1,5 s). done(keys, err) läuft im GUI-Thread."""
    try:
        m1, m2, m3, extra = app.master1.get(), app.master2.get(), app.master3.get(), app._extra_bytes()
    except ValueError as e:
        done(None, e); return
    pw = bundle_pruefwert(m1, m2, m3, extra)
    if cache is not None and cache.pruefwert == pw:
        done(cache, None); return
    pub = is_public(app)
    box = {}

    def work():
        try:
            box["k"] = LinkKeys(m1, m2, m3, extra, pw, public=pub)
        except Exception as e:
            box["e"] = e
        finally:
            clear_secret_caches()
    th = threading.Thread(target=work, name="Tropfen-Direktschluessel", daemon=True); th.start()

    def wait():
        if th.is_alive():
            app.after(100, wait); return
        done(box.get("k"), box.get("e"))
    app.after(100, wait)


class VoiceKey:
    """(3.9.1) Sprechtaste: gedrückt halten = aufnehmen, loslassen = als Sprachnachricht senden. Kurz antippen = Aufnahme
       an, noch einmal antippen = senden (so auch am Handy). Aufgenommen wird vom Standard-Mikrofon; gesendet wird
       über send(wav_bytes) (verschlüsselt über die Direktverbindung bzw. den Live-Funk)."""
    IDLE = "Sprechen (halten)"

    def __init__(self, parent, app, send, note=None):
        self.app, self.send, self.note = app, send, note or (lambda t, tag="sys": None)
        self.rec = None; self.t_down = 0.0; self.hold = False; self._tick = None
        self.btn = ttk.Button(parent, text=self.IDLE)
        self.btn.bind("<ButtonPress-1>", self._down)
        self.btn.bind("<ButtonRelease-1>", self._up)

    def _down(self, e=None):
        if self.rec is None:
            self.t_down = time.monotonic(); self.hold = True; self._start()
        else:
            self.hold = False; self._finish()

    def _up(self, e=None):
        if self.rec is None: return
        if self.hold and time.monotonic() - self.t_down >= 0.6:
            self._finish()
        else:
            self.hold = False
            self.btn.configure(text="Senden (antippen)")

    def _start(self):
        from tropfen.audio.voice import Recorder
        try:
            r = Recorder(); r.start(); self.rec = r
        except Exception as e:
            self.rec = None
            self.note(f"Achtung: Mikrofon: {e}", "err"); return
        self.btn.configure(text="● Aufnahme … (loslassen = senden)")
        self._tick = self.app.after(250, self._run)

    def _run(self):
        from tropfen.audio.voice import MAX_VOICE_S
        if self.rec is None: return
        s = self.rec.seconds()
        self.btn.configure(text=f"● {s:.0f} s – " + (_t("loslassen = senden") if self.hold else _t("antippen = senden")))
        if s >= MAX_VOICE_S: self._finish(); return
        self._tick = self.app.after(250, self._run)

    def _finish(self):
        r, self.rec = self.rec, None
        if self._tick is not None:
            try: self.app.after_cancel(self._tick)
            except Exception: pass
            self._tick = None
        self.btn.configure(text=self.IDLE)
        if r is None: return
        try:
            wav = r.stop()
        except Exception as e:
            self.note(f"Achtung: Sprachnachricht: {e}", "err"); return
        if not wav:
            self.note("Sprachnachricht zu kurz (mindestens ½ Sekunde sprechen) – nichts gesendet.", "sys"); return
        self.send(wav)

    def cancel(self):
        if self.rec is not None:
            self.rec.cancel(); self.rec = None
        self.btn.configure(text=self.IDLE)


def voice_temp(wav: bytes) -> str:
    """Sprachnachricht als Datei mit Erkennungsnamen ablegen (zum Senden) -> Pfad."""
    import tempfile
    from tropfen.audio.voice import voice_name
    path = os.path.join(tempfile.mkdtemp(prefix="tropfen_sprache_"), voice_name())
    write_private_file(path, wav)
    return path


def play_voice(path_or_bytes, log=None):
    """Empfangene Sprachnachricht sofort abspielen (Fehler nur melden)."""
    try:
        from tropfen.audio.voice import play
        data = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else open(path_or_bytes, "rb").read()
        play(bytes(data))
        return True
    except Exception as e:
        if log: log(f"Achtung: Sprachnachricht ließ sich nicht abspielen: {e}", "err")
        return False


class LinkChat:
    """host: Fenster mit .app, .runner (LiveRunner|None), .start(then=None), .log(Text, Tag) (Technisches) und
       .on_link_state(Zustand). stufen/duplex/kex: tk-Variablen (gehören dem Fenster);
       options=True zeigt die Schalter hier (erweiterte Ansicht)."""

    def __init__(self, host, parent, stufen, duplex, kex, recv_dir: str, options: bool = True, log_height: int = 9):
        self.host, self.app = host, host.app
        self.stufen, self.duplex, self.kex = stufen, duplex, kex
        self.state = "aus"
        self.pending = {}                      # tid -> Beschriftung (gesendet, Quittung steht aus)
        self.kbps = None
        self.lines = []                        # Klartext des Verlaufs
        self.received = []                     # gespeicherte Dateien
        self.out_tids = []                     # laufende eigene Übertragungen (für „Senden abbrechen“)
        self.sas = None; self.sas_bund = None
        self.bye_state = ""                    # beim Schließen: "warten" auf die Trenn-Sendung, dann "fertig"
        self._recv_dir = recv_dir
        v = self.frame = ttk.LabelFrame(parent, text="Direktverbindung – Programm zu Programm: Chat und Dateien in "
                                                      "beide Richtungen (verschlüsselt)")
        r = ttk.Frame(v); r.pack(fill="x", padx=6, pady=(4, 2))
        self.connect_btn = ttk.Button(r, text="Verbinden", command=self.connect); self.connect_btn.pack(side="left", padx=(0, 6))
        self.disconnect_btn = ttk.Button(r, text="Trennen", command=self.disconnect, state="disabled")
        self.disconnect_btn.pack(side="left", padx=6)
        if options:
            ttk.Checkbutton(r, text="Vollduplex: gleichzeitig senden und hören (getrennte Wege, z. B. Kabel; gilt sofort)",
                            variable=duplex).pack(side="left", padx=10)
            ttk.Checkbutton(r, text="Schlüssel beim Verbinden tauschen", variable=kex).pack(side="left", padx=4)
            if getattr(self.app, "_config", None) is not None and tk is not None:
                row, self.test_btn = tempo_row(v, self.app, self._test_any)
                row.pack(fill="x", padx=6, pady=(0, 2))
        for var in (stufen, duplex, kex): var.trace_add("write", lambda *a: self._push_options())
        self.state_txt = tk.StringVar(value=STATE_TEXT["aus"])
        self.state_lbl = ttk.Label(v, textvariable=self.state_txt, font=("Segoe UI", 10, "bold"))
        self.state_lbl.pack(anchor="w", padx=6)
        self.tempo_txt = tk.StringVar(value="")
        ttk.Label(v, textvariable=self.tempo_txt, wraplength=920, justify="left").pack(anchor="w", padx=6)
        sf = ttk.Frame(v); sf.pack(fill="x", padx=6, pady=2)
        self.sas_txt = tk.StringVar(value="")
        self.sas_lbl = ttk.Label(sf, textvariable=self.sas_txt, font=("Segoe UI", 12, "bold"))
        self.sas_lbl.pack(side="left")
        self.sas_ok_btn = ttk.Button(sf, text="Stimmt – Schlüssel merken", command=self.sas_ok, state="disabled")
        self.sas_bad_btn = ttk.Button(sf, text="Stimmt nicht – trennen", command=self.sas_bad, state="disabled")
        self.tx_txt = tk.StringVar(value="")
        ttk.Label(v, textvariable=self.tx_txt).pack(anchor="w", padx=6)
        lf = ttk.Frame(v); lf.pack(fill="both", expand=True, padx=6, pady=4)
        sb = ttk.Scrollbar(lf, orient="vertical")
        self.log_w = tk.Text(lf, height=log_height, wrap="word", font=("Consolas", 9), yscrollcommand=sb.set)
        sb.configure(command=self.log_w.yview); sb.pack(side="right", fill="y"); self.log_w.pack(fill="both", expand=True)
        for tag, col in (("me", "#1f4fa0"), ("peer", "#1d6b2a"), ("err", "#a00000"), ("ok", "#1d6b2a"), ("sys", "#555555")):
            self.log_w.tag_configure(tag, foreground=col)
        r = ttk.Frame(v); r.pack(fill="x", padx=6, pady=2)
        self.msg = tk.StringVar(value="")
        self.entry = ttk.Entry(r, textvariable=self.msg)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", lambda e: self.send_text())
        self.send_btn = ttk.Button(r, text="Senden", command=self.send_text, state="disabled"); self.send_btn.pack(side="left", padx=6)
        self.file_btn = ttk.Button(r, text="Datei senden…", command=self.send_file, state="disabled"); self.file_btn.pack(side="left")
        self.cancel_btn = ttk.Button(r, text="Übertragung abbrechen", command=self.cancel_send, state="disabled")
        self.cancel_btn.pack(side="left", padx=6)
        self.voice = VoiceKey(r, self.app, self.send_voice, self.log)       # (3.9.1) Sprechtaste
        self.voice.btn.pack(side="left", padx=(0, 6))
        r = ttk.Frame(v); r.pack(fill="x", padx=6, pady=2)
        self.xfer = tk.DoubleVar(value=0.0)
        ttk.Progressbar(r, variable=self.xfer, maximum=1.0, length=220).pack(side="left")
        self.xfer_txt = tk.StringVar(value="")
        ttk.Label(r, textvariable=self.xfer_txt).pack(side="left", padx=8)
        self.verbose = tk.BooleanVar(value=False)
        ttk.Checkbutton(r, text="technische Details im Verlauf", variable=self.verbose).pack(side="right")
        r = ttk.Frame(v); r.pack(fill="x", padx=6, pady=(2, 6))
        ttk.Label(r, text="Empfangene Dateien:").pack(side="left")
        self.dir_txt = tk.StringVar(value=self._recv_dir)
        ttk.Label(r, textvariable=self.dir_txt).pack(side="left", padx=6)
        ttk.Button(r, text="Ordner wählen…", command=self.choose_dir).pack(side="left", padx=6)
        ttk.Button(r, text="Öffnen", command=self.open_dir).pack(side="left")
        self.buttons = {"Verbinden": self.connect_btn, "Trennen": self.disconnect_btn, "Senden": self.send_btn,
                        "Datei senden…": self.file_btn, "Übertragung abbrechen": self.cancel_btn}

    # ---------------------------------------------------------------- Hilfen
    @property
    def recv_dir(self) -> str:
        return self._recv_dir

    @recv_dir.setter
    def recv_dir(self, d: str):
        self._recv_dir = d
        self.dir_txt.set(d)
        r = self.host.runner
        if r is not None: r.call(lambda eng, _d=d: setattr(eng, "recv_dir", _d))

    def opts(self) -> dict:
        # (3.8.5) keine Funk-Arten mehr: die Verbindung misst alle Bänder und passt sich selbst an („frei“)
        o = {"kex": bool(self.kex.get()), "duplex": bool(self.duplex.get()), "stufen": "frei"}
        for side in ("tx", "rx"):                                  # Tempo und Fehlerschutz von Hand, je Richtung
            d = vars(self.app) if hasattr(self.app, "__dict__") else {}
            tv, cv = d.get(f"live_{side}_lbl"), d.get(f"live_{side}_cr")
            if tv is None or cv is None:
                o[f"{side}_fix"] = "auto"; o[f"{side}_cr"] = "auto"; continue
            o[f"{side}_fix"] = tempo_fix(tv.get(), cv.get())
            ci = cr_index(cv.get())
            o[f"{side}_cr"] = ci if ci is not None else "auto"
        return o

    def request_test(self) -> bool:
        """(3.8) Qualitätstest anfordern – die Gegenstelle lehnt ihn nie ab; geht auch während einer Datei."""
        if not self.connected():
            self._info("Qualitätstest", "Erst verbinden – der Qualitätstest misst eine bestehende Verbindung neu."); return False
        self.host.runner.call(lambda eng: eng.request_test())
        return True

    def _test_any(self):
        q = getattr(self.app, "quick", None)
        if q is not None: q.test()
        else: self.request_test()

    def _push_options(self):
        r = self.host.runner
        if r is not None:
            o = self.opts()
            r.call(lambda eng: eng.set_options(**o))

    def settings(self) -> dict:
        return {"link_dir": self.recv_dir, "link_stufen": self.opts()["stufen"], "link_duplex": self.opts()["duplex"],
                "link_kex": self.opts()["kex"]}

    def log(self, text: str, tag: str = "sys", who: str = ""):
        if not who: text = _t(text)                            # (3.9.5) Systemmeldungen übersetzen, Nachrichten nie
        else: who = _t(who)
        line = f"[{datetime.datetime.now().strftime('%H:%M')}] {who + ': ' if who else ''}{text}"
        self.lines.append(line)
        if len(self.lines) > 5000: del self.lines[:1000]
        try:
            self.log_w.insert("end", line + "\n", tag)
            self.log_w.see("end")
        except Exception:
            pass

    def _par(self):
        f = getattr(self.host, "dialog_parent", None)
        return f() if f is not None else self.host.win

    def _ask(self, title: str, text: str) -> bool:
        return messagebox.askyesno(title, text, parent=self._par()) if self.host.win is not None else False

    def _info(self, title: str, text: str):
        messagebox.showinfo(title, text, parent=self._par())

    def connected(self) -> bool:
        return self.host.runner is not None and self.state == "verbunden"

    def set_state(self, st: str):
        self.state = st
        self.state_txt.set(STATE_TEXT.get(st, st))
        self.state_lbl.configure(foreground=COLORS["ok" if st == "verbunden" else "warn" if st in ("ruft", "antwortet", "verbindet", "startet") else ""])
        busy = st in ("ruft", "antwortet", "verbindet", "verbunden")
        self.connect_btn.configure(state="disabled" if busy or st == "startet" else "normal")
        self.disconnect_btn.configure(state="normal" if busy else "disabled")
        for b in (self.send_btn, self.file_btn): b.configure(state="normal" if st == "verbunden" else "disabled")
        if st != "verbunden":
            self.tempo_txt.set(""); self.kbps = None; self.out_tids = []
            self.cancel_btn.configure(state="disabled")
        if st in ("aus", "getrennt", "frei", "ruft"):
            self._sas_reset()
        try: self.host.on_link_state(st)
        except Exception: pass

    def _sas_buttons(self, show: bool):
        for b in (self.sas_ok_btn, self.sas_bad_btn):
            b.configure(state="normal" if show else "disabled")
            if show: b.pack(side="left", padx=(8, 0))
            else: b.pack_forget()

    def _sas_reset(self):
        if self.sas is None and not self.sas_txt.get(): return
        self.sas = None; self.sas_bund = None
        self.sas_txt.set(""); self._sas_buttons(False)

    # ---------------------------------------------------------------- Ordner
    def choose_dir(self):
        d = filedialog.askdirectory(title="Ordner für empfangene Dateien", parent=self._par(),
                                    initialdir=self.recv_dir if os.path.isdir(self.recv_dir) else os.path.expanduser("~"))
        if d: self.recv_dir = d

    def open_dir(self):
        d = self.recv_dir
        try:
            os.makedirs(d, exist_ok=True)
            if sys.platform.startswith("win"): os.startfile(d)
            elif hasattr(filedialog, "browse"): filedialog.browse(d, parent=self._par())   # Android: Dateiansicht
            elif sys.platform == "darwin": subprocess.Popen(["open", d])
            else: subprocess.Popen(["xdg-open", d])
        except Exception as e:
            self._info("Empfangene Dateien", f"{d}\n\n(Ordner ließ sich nicht öffnen: {e})")

    # ---------------------------------------------------------------- Verbinden / Senden
    def connect(self):
        if self.state in ("ruft", "antwortet", "verbindet", "verbunden", "startet"): return
        if self.host.runner is None:
            self.host.start(then=self._connect_now); return
        self._connect_now()

    def _connect_now(self):
        r = self.host.runner
        if r is None: return
        o = self.opts()
        r.call(lambda eng: (eng.set_options(**o), eng.connect()))
        self.log(_t("Verbinde …") + (_t(" (Schlüsseltausch erlaubt)") if o["kex"] else ""), "sys")

    def disconnect(self):
        r = self.host.runner
        if r is not None: r.call(lambda eng: eng.disconnect())

    def send_text(self, text: str = None):
        text = (self.msg.get() if text is None else text).strip()
        if not text: return False
        if not self.connected():
            self._info("Direktverbindung", "Erst verbinden („Verbinden“ – die Gegenstelle braucht laufenden Empfang "
                                           "und denselben Schlüsselbund oder den erlaubten Schlüsseltausch).")
            return False
        self.msg.set("")
        label = f"„{text[:40]}{'…' if len(text) > 40 else ''}“"

        def go(eng):
            try:
                tid = eng.send_text(text)
                eng.events.append(("link_eingereiht", {"tid": tid, "label": label, "art": "text"}))
            except ValueError as e:
                eng.events.append(("fehler", {"error": str(e)}))
        self.host.runner.call(go)
        self.log(text, "me", who="Ich")
        return True

    def send_file(self, path: str = None) -> bool:
        if not self.connected():
            self._info("Direktverbindung", "Erst verbinden."); return False
        src = path or filedialog.askopenfilename(title="Datei über die Direktverbindung senden", parent=self._par(),
                                                 initialdir=self.app._dir())
        if not src: return False
        if path is None: self.app._remember_dir(src)
        name = os.path.basename(src)
        try:
            size = os.path.getsize(src)
            if size > resources.MAX_LINK_BYTES:
                raise ValueError(f"zu groß ({human_size(size)}, Grenze {resources.MAX_LINK_BYTES >> 30} GiB)")
            kind = detect_file(src)
        except (OSError, ValueError) as e:
            messagebox.showerror("Direktverbindung", f"Datei „{name}“: {e}", parent=self._par())
            self.log(f"Datei „{name}“: {e}", "err"); return False
        kb = self.kbps or 2.0
        secs = size * 8 / (kb * 1000) / 0.7                        # ≈ 70 % Nutzanteil (Quittungen, Proben)
        if secs > 600 and not self._ask("Datei senden", f"„{name}“ ({human_size(size)}) braucht beim jetzigen Tempo "
                                                        f"(≈ {_de(kb)} kbit/s) etwa {dur_text(secs)}. Trotzdem senden?"
                                                        + ("\n\nTipp: so große Dateien besser mit „Verschlüsseln“ als "
                                                           ".trpf-Datei auf anderem Weg weitergeben." if secs > 86400 else "")):
            return False
        label = f"Datei „{name}“"

        def go(eng):
            try:
                tid = eng.send_file(name, path=src, typ=kind["desc"], compress=kind["compressible"])
                eng.events.append(("link_eingereiht", {"tid": tid, "label": label, "art": "datei"}))
            except (ValueError, OSError) as e:
                eng.events.append(("fehler", {"error": f"Datei „{name}“: {e}"}))
        self.host.runner.call(go)
        self.log(_t(f"sende {label} ({human_size(size)}, {typ_text(kind['desc'])}) – geschätzt {dur_text(secs)} …"), "me", who="Ich")
        return True

    def send_voice(self, wav: bytes) -> bool:
        """(3.9.1) Sprachnachricht senden: verbunden -> über die Direktverbindung; sonst über den Live-Funk an alle, die
           zuhören (Live muss laufen)."""
        from tropfen.audio.voice import VOICE_FS
        secs = max(0.0, (len(wav) - 60) * 2 / VOICE_FS)
        try:
            path = voice_temp(wav)
        except OSError as e:
            self.log(f"Achtung: Sprachnachricht: {e}", "err"); return False
        if self.connected():
            ok = self.send_file(path)
            if ok: self.log(f"Sprachnachricht ({secs:.0f} s, {human_size(len(wav))}) wird gesendet …", "me", who="Ich")
            return ok
        f = getattr(self.host, "send_file", None)
        if self.host.runner is not None and self.state not in ("ruft", "antwortet", "verbindet") and f is not None:
            f(path)
            self.log(f"Sprachnachricht ({secs:.0f} s) geht über den Live-Funk an alle, die zuhören …", "me", who="Ich")
            return True
        self._info("Sprachnachricht", "Erst Live einschalten („Empfang starten“) oder verbinden – dann sprechen.")
        return False

    def cancel_send(self):
        r = self.host.runner
        if r is None or not self.out_tids: return
        tid = self.out_tids[-1]
        r.call(lambda eng: eng.cancel(tid))

    # ---------------------------------------------------------------- Vergleichscode (Schlüsseltausch)
    def sas_ok(self):
        if not self.sas_bund: return
        m1, m2, m3, x = self.sas_bund
        try:
            from tropfen.data.autobund import auto_save
            herkunft = (f"Schlüsseltausch über die Direktverbindung am {datetime.date.today().strftime('%d.%m.%Y')} "
                        f"(Vergleichscode {self.sas})")
            path = auto_save(m1, m2, m3, x, herkunft, folder=getattr(self.app, "_auto_dir", None))
        except tresor.TresorZu:                            # (3.9.7) gesperrt: erst entsperren, dann weiter – nichts geht verloren
            from tropfen.gui.tresordlg import OeffnenDialog
            OeffnenDialog(self.app, getattr(self.app, "_auto_dir", None), self.sas_ok); return
        except (OSError, ValueError) as e:
            messagebox.showerror("Schlüssel merken", str(e), parent=self._par()); return
        kname = None
        if hasattr(self.app, "kontakte_refresh"):          # (3.8.6) auch unter den gespeicherten Schlüsselbunden
            try:
                from tropfen.data import kontakte
                kname = f"Tausch {self.sas} ({datetime.date.today().strftime('%d.%m.%Y')})"     # (E2) beide Seiten gleich
                kontakte.save(kname, m1, m2, m3, x, herkunft, folder=self.app._kontakt_dir())
                self.app._config["bund_name"] = kname
            except (OSError, ValueError) as e:
                self.log(f"Achtung: Gespeicherte Schlüsselbunde: {e}", "err"); kname = None
        self.sas_txt.set("✓ Schlüsselbund gemerkt – nächstes Mal ohne Code")
        self._sas_buttons(False)
        self.log(f"Vergleichscode bestätigt – der getauschte Schlüsselbund ist gespeichert ({path}). Er gilt ab jetzt für "
                 "„Schlüssel: Automatisch“ und die nächste Verbindung.", "ok")
        self.sas_bund = None
        box = {}

        def work():                                         # (3.9.7, E4) Fingerabdruck aus der langsamen Ableitung
            try: box["fp"] = bundle_fingerprint(m1, m2, m3, parse_extra(x))
            except Exception as e: box["e"] = e
        th = threading.Thread(target=work, name="Tropfen-Fingerabdruck", daemon=True); th.start()

        def wait():
            if th.is_alive():
                self.app.after(80, wait); return
            fp = box.get("fp", "?")
            if "fp" in box: self.sas_txt.set(f"✓ Schlüsselbund gemerkt (Fingerabdruck {fp}) – nächstes Mal ohne Code")
            try:
                self.host.on_bundle_exchanged(m1, m2, m3, x, fp)
            except Exception as e:
                self.log(f"Achtung: {e}", "err")
        self.app.after(80, wait)
        if kname:
            self.log(f"Unter „Gespeicherte Schlüsselbunde“ als „{kname}“ abgelegt (umbenennen: einsetzen und unter neuem "
                     "Namen speichern).", "ok")
            try: self.app.kontakte_refresh(select=kname)
            except Exception: pass

    def sas_bad(self):
        self.log("Achtung: Vergleichscode stimmt NICHT – möglicherweise hört jemand dazwischen (Angriff in der Mitte). "
                 "Verbindung getrennt, nichts gespeichert.", "err")
        self._sas_reset()
        self.disconnect()

    # ---------------------------------------------------------------- Ereignisse
    def event(self, kind: str, d) -> bool:
        """True = erledigt (nur Direktverbindung)."""
        v = bool(self.verbose.get())
        if kind == "link":
            st = d.get("zustand", self.state)
            bad = st == "getrennt" and any(w in d["text"] for w in ("Abgelehnt", "verloren", "antwortet nicht",
                                                                     "nicht bestätigt", "Angriff", "Achtung"))
            self.set_state(st)
            self.log(d["text"], "err" if bad or "Achtung" in d["text"] else ("ok" if st == "verbunden" else "sys"))
        elif kind == "link_sas":
            self.sas, self.sas_bund = d["code"], tuple(d["bund"])
            self.sas_txt.set(f"Vergleichscode: {d['code']}   – bei beiden gleich? Vorlesen und vergleichen!")
            self._sas_buttons(True)
            verfahren = (f"X25519 + ML-KEM-{d.get('kem', 768)}, auch gegen Quantenrechner" if d.get('pq')
                         else "X25519 – ohne Post-Quanten-Schutz")       # (3.9.7) eigene Zeile: läuft so auch mit Python 3.11 (32-Bit-Android)
            self.log(f"Schlüsseltausch fertig ({verfahren}). "
                     f"Vergleichscode {d['code']}: mit der Gegenstelle vergleichen (vorlesen). Erst danach „Stimmt – "
                     "Schlüssel merken“.", "ok")
        elif kind == "link_text":
            self.log(d["text"], "peer", who="Gegenstelle")
        elif kind == "link_datei":
            self._file_in(d)
        elif kind == "link_eingereiht":
            self.pending[d["tid"]] = d["label"]
            if d.get("art") == "datei":
                self.out_tids.append(d["tid"]); self.cancel_btn.configure(state="normal")
        elif kind == "link_gesendet":
            label = self.pending.pop(d["tid"], None) or (f"Datei „{d.get('name')}“" if d.get("art") == "datei" else _t("Nachricht"))
            self.log(f"✓ angekommen: {label}", "ok")
            self._out_done(d["tid"])
            if d.get("art") == "datei": self.xfer.set(1.0); self.xfer_txt.set(f"gesendet: {label}")
        elif kind == "link_abgebrochen":
            label = self.pending.pop(d["tid"], None) or zitat(d.get("name"))
            self.log(f"Übertragung abgebrochen: {label}", "err")
            self._out_done(d["tid"]); self.xfer.set(0.0); self.xfer_txt.set("")
        elif kind == "link_fortschritt":
            self._progress(d)
        elif kind == "link_test":
            snr = d.get("empfangen_snr") or {}
            s_txt = ", ".join(f"P{p} {_de(v, 0)} dB" for p, v in sorted(snr.items()))
            msg = _t(f"Qualitätstest fertig: ich sende jetzt mit {mode_text(d['senden'])}")
            if d.get("stufe"): msg += " " + _t(f"(Stufe {d['stufe']}/10)")
            if d.get("hand"): msg += _t(" – von Hand festgelegt")
            if s_txt: msg += "; " + _t(f"Signal der Gegenstelle bei mir: {s_txt}")
            self.log(msg + ".", "ok")
        elif kind == "link_tempo" and d.get("hand"):
            self.log(f"Tempo von Hand: ich sende jetzt mit {mode_text(d['senden'])}.", "sys")
        elif kind == "link_tempo":
            if v: self.log(_t(f"Tempo: {mode_text(d['vorher'])} → {mode_text(d['senden'])}")
                           + (" " + _t(f"(Stufe {d['stufe']} von 10)") if d.get("stufe") else ""), "sys")
        elif kind == "link_status":
            self._status(d)
        elif kind == "link_rahmen":
            if v: self.log(f"Rahmen nicht lesbar ({d.get('fehler')}) – wird wiederholt, Tempo sinkt.", "sys")
        elif kind == "link_trennen":
            if not d.get("bye"): self.bye_state = "fertig"         # nichts zu senden (Verbindung war noch im Aufbau)
        else:
            if kind == "gesendet" and "trennen" in str(d).lower() and self.bye_state == "warten":
                self.bye_n = getattr(self, "bye_n", 0) + 1
                if self.bye_n >= 2: self.bye_state = "fertig"          # beide Trenn-Sendungen sind draußen
            if kind == "senden" and self.state in ("ruft", "antwortet", "verbindet", "verbunden"):
                self.tx_txt.set(_t("sendet: ") + anzeige(d).replace(_t("Direktverbindung: "), ""))
            elif kind == "gesendet":
                self.tx_txt.set("")
            return False
        return True

    def _out_done(self, tid):
        if tid in self.out_tids: self.out_tids.remove(tid)
        if not self.out_tids: self.cancel_btn.configure(state="disabled")

    def _status(self, d: dict):
        if d.get("zustand") != "verbunden":
            self.tempo_txt.set(""); return
        self.kbps = float(d.get("kbps") or 0) or None
        s = _t(f"Senden: {mode_text(d['senden'])}")             # jeder Teil einzeln übersetzt (Zusätze sind optional)
        if d.get("stufe"): s += " " + _t(f"(Stufe {d['stufe']}/10)")
        if d.get("hand_senden"): s += _t(" – von Hand")
        parts = [s]
        if d.get("empfangen"): parts.append(_t(f"Empfangen: {mode_text(d['empfangen'])}")
                                            + (_t(" – von Hand vorgegeben") if d.get("hand_empfangen") else ""))
        elif d.get("hand_empfangen"): parts.append(_t("Empfangen: von Hand vorgegeben"))
        if d.get("test"): parts.append(_t("Qualitätstest läuft"))
        if d.get("snr_db") is not None:                       # (3.9) gut/mittel/schwach wie im Discord-Plugin
            snr = float(d["snr_db"])
            parts.append(_t("Signal gut" if snr >= 15 else "Signal mittel" if snr >= 8 else "Signal schwach") + f" ({_de(d['snr_db'], 0)} dB)")
        parts.append(_t(f"Reserve {_de(d.get('reserve', 0), 0)} dB"))
        parts.append(_t("Vollduplex") if d.get("duplex") else _t("abwechselnd"))
        if d.get("modus") == "kex": parts.append(_t("getauschte Schlüssel") + (" (PQ)" if d.get("pq") else ""))
        self.tempo_txt.set("   ·   ".join(parts))

    def _progress(self, d: dict):
        tot = max(1, int(d.get("gesamt") or 1)); done = min(tot, int(d.get("fertig") or 0))
        self.xfer.set(done / tot)
        size = int(d.get("groesse") or 0)
        amount = (f"{human_size(int(size * done / tot))} / {human_size(size)}" if size > 4096
                  else _t(f"{done}/{tot} Teile"))
        # (3.9) Tempo und Restzeit aus den letzten Meldungen dieser Übertragung
        hist = self.__dict__.setdefault("_xhist", {}).setdefault((d.get("richtung"), d.get("tid")), [])
        hist.append((time.monotonic(), done)); del hist[:-8]
        if len(hist) >= 2 and hist[-1][0] > hist[0][0] and hist[-1][1] > hist[0][1]:
            rate = (hist[-1][1] - hist[0][1]) / (hist[-1][0] - hist[0][0])
            eta = (tot - done) / rate
            eta_txt = f"{int(eta // 60)} min {int(eta % 60)} s" if eta >= 60 else f"{max(1, int(eta))} s"
            amount += (_t(f", {human_size(int(rate * size / tot))}/s, noch {eta_txt}") if size > 4096
                       else _t(f", noch {eta_txt}"))
        if done >= tot: self.__dict__.get("_xhist", {}).pop((d.get("richtung"), d.get("tid")), None)
        if d.get("richtung") == "aus":
            if d.get("art") != "datei": return
            self.xfer_txt.set(_t(f"senden: „{d.get('name')}“ {amount} ({100 * done // tot} %)"))
        else:
            what = zitat(d.get("name")) if d.get("name") else (_t("Datei") if d.get("datei") else _t("Nachricht"))
            if not d.get("datei"): return
            self.xfer_txt.set(_t(f"empfangen: {what} {amount} ({100 * done // tot} %)"))

    def _file_in(self, d: dict):
        name = d.get("name") or "datei.bin"
        path = d.get("path")
        if path is None:                                  # (Engine ohne Empfangsordner) – jetzt speichern
            from tropfen.audio.link import free_name, safe_name
            try:
                os.makedirs(self.recv_dir, exist_ok=True)
                path = free_name(os.path.join(self.recv_dir, safe_name(name)))
                write_private_file(path, d["data"])
            except OSError as e:
                self.log(f"Achtung: Datei „{name}“ empfangen, aber nicht gespeichert: {e}", "err"); return
        self.received.append(path)
        groesse = human_size(int(d.get("groesse") or 0))
        if d.get("typ"):           # Typ kommt von der Gegenstelle (immer deutsch) – hier in der eigenen Sprache zeigen
            msg = _t(f"Datei „{name}“ empfangen ({groesse}, {typ_text(str(d['typ']))}) → gespeichert: {path}")
        else:
            msg = _t(f"Datei „{name}“ empfangen ({groesse}) → gespeichert: {path}")
        self.log(msg, "peer", who="Gegenstelle")                 # Systemtext: übersetzt; Chat-Nachrichten nie
        self.xfer.set(1.0); self.xfer_txt.set(_t(f"empfangen: {os.path.basename(path)} vollständig"))
        from tropfen.audio.voice import is_voice
        if is_voice(name) or is_voice(path):                  # (3.9.1) Sprachnachricht: gleich abspielen
            if play_voice(path, self.log): self.log(_t("Sprachnachricht wird abgespielt."), "peer", who="Gegenstelle")
        try: self.host.on_file_received(path)
        except Exception: pass


def kex_note() -> str:
    if not HAS_X25519: return "Schlüsseltausch nicht möglich: pip install cryptography"
    # (3.9.7, Grok C-27) nicht still: der Python-Ersatz rechnet dasselbe Verfahren, ist aber nicht gegen Zeitmessungen auf
    # demselben Rechner gehärtet. Auf Android gibt es kein pip – dort nur in der Hilfe
    if HAS_KEM and KEM_BACKEND == "Python" and not (os.environ.get("TROPFEN_APP_DIR") or hasattr(sys, "getandroidapilevel")):
        return ("Post-Quanten-Schutz (ML-KEM) läuft mit dem eingebauten Python-Ersatz: gleiches Verfahren, aber nicht gegen "
                "Zeitmessungen gehärtet – besser: pip install -U cryptography")
    return "" if HAS_KEM else "Schlüsseltausch ohne Post-Quanten-Schutz (ML-KEM fehlt: pip install -U cryptography)"


CLOSE_WAIT_S = 25.0                    # so lange darf die Trenn-Sendung auf einen freien Kanal warten (Halbduplex)


def graceful_close(host, finish):
    """Fenster schließen, ohne die Oberfläche anzuhalten: besteht eine Verbindung, zuerst nichts Neues mehr senden und
       die Trenn-Sendung abwarten (sie geht raus, sobald der Kanal frei ist – die Gegenstelle erfährt es dann sofort
       statt erst nach mehreren vergeblichen Versuchen), höchstens CLOSE_WAIT_S Sekunden; dann finish().
       host: Fenster mit .runner, .chat, .app und einer laufenden Ereignis-Abfrage (_poll)."""
    r, chat = host.runner, host.chat
    if r is None or chat.state not in ("ruft", "antwortet", "verbindet", "verbunden"):
        finish(); return
    chat.bye_state = "warten"; chat.bye_n = 0
    deadline = time.monotonic() + CLOSE_WAIT_S

    def cmd(eng):
        eng.tx.clear()                                    # eingereihte Datenblöcke nicht mehr senden
        eng.events.append(("link_trennen", {"bye": bool(eng.disconnect())}))
    r.call(cmd)
    host._schedule_poll()

    def wait():
        if chat.bye_state == "fertig" or host.runner is None or time.monotonic() > deadline:
            finish(); return
        host.app.after(150, wait)
    host.app.after(150, wait)
