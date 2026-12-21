"""Anwendungs-Schicht: Fenster „Live-Funk“ (erweiterte Ansicht) – Soundkarte + Sendetaste, laufender Empfang, Senden
   mit Auto-Rate UND die Direktverbindung (Programm zu Programm: Chat und Dateien in beide Richtungen, auch mit
   Schlüsseltausch und Vollduplex) – alles in EINEM Fenster mit EINER Engine (seit 3.6; in 3.5 zwei Fenster).

   Alles Rechnen läuft im Empfangs-Thread des LiveRunner (bzw. für Verschlüsselung im Hintergrund-Auftrag des
   Hauptfensters); dieses Fenster liest nur dessen Ereignis-Warteschlange (alle 150 ms). Der Inhalt ist scrollbar
   (kleine Bildschirme)."""
from tropfen.i18n import anzeige, t as _t
import os, queue, time

from tropfen import deps
from tropfen.deps import SOUNDDEVICE_HINT
from tropfen.app.jobs import encode_job
from tropfen.app.ofdm_settings import check_ofdm_settings, message_payload
from tropfen.app.radio import file_radio_payload
from tropfen.audio.channeltest import TEST_PLAN, ofdm_test_tx, report_rec, report_text
from tropfen.audio.presets import FUNK_LEITERN
from tropfen.audio.ofdm import ofdm_net_bps
from tropfen.audio.live import LIVE_FS, PTT, LiveRunner, LiveSender, list_devices
from tropfen.audio.session import ITYPE_FILE, ITYPE_NAMES
from tropfen.data.filetypes import human_size
from tropfen.gui.linkchat import (LEGAL, MIN_TX_S, LinkChat, default_recv_dir, derive_link_keys, kex_note,
                                  graceful_close, link_available)
from tropfen.textutil import _de

# Steuerrahmen der Gegenstelle (Protokoll-Wörter bleiben im Rahmen deutsch) – Anzeige im Protokoll
STEUER_NAMEN = {"ok": "vollständig angekommen (Bestätigung)", "nachschub": "Nachschub angefordert", "ruf": "Ruf (Probe)",
                "daten": "Daten angekündigt"}

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
except ImportError:                     # nur mit GUI benutzt
    tk = ttk = filedialog = messagebox = None

_PTT_LABELS = {k: v for k, v in PTT.MODES.items()}
_LINK_BUSY = ("ruft", "antwortet", "verbindet", "verbunden")


def check_live_settings(st: dict):
    """Gemeinsame Prüfungen vor dem Start."""
    if "guard_s" not in st: raise ValueError("„Wartezeit vor dem Senden“ muss zwischen 0,2 und 10 Sekunden liegen.")
    if "live_max_tx_s" not in st or 0 < st["live_max_tx_s"] < MIN_TX_S:
        raise ValueError(f"„längste Sendung“ muss 0 (frei) oder mindestens {MIN_TX_S:.0f} Sekunden sein – der "
                         "Verbindungsaufbau der Direktverbindung dauert bis zu 11 Sekunden am Stück.")
    for k, name in (("ptt_pre_s", "Vorlauf der Taste"), ("ptt_post_s", "Nachlauf der Taste")):
        if k not in st: raise ValueError(f"„{name}“ muss zwischen 0 und 5 Sekunden liegen.")


def scroll_area(top, app):
    """Scrollbarer Inhalt für ein Fenster (Mausrad: siehe App._on_wheel)."""
    canvas = tk.Canvas(top, highlightthickness=0)
    vsb = ttk.Scrollbar(top, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=vsb.set)
    vsb.pack(side="right", fill="y"); canvas.pack(side="left", fill="both", expand=True)
    body = ttk.Frame(canvas)
    wid = canvas.create_window((0, 0), window=body, anchor="nw")
    body.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Configure>", lambda e: canvas.itemconfigure(wid, width=e.width))
    try:
        app._scrollers[str(top)] = canvas
    except Exception:
        pass
    return body, canvas


class LiveWindow:
    def __init__(self, app):
        self.app = app
        c = app._config
        self.runner = None
        self.sender = None
        self.keys = None                       # LinkKeys des zuletzt benutzten Schlüsselbunds (nur im Speicher)
        self.starting = False; self._polling = False; self._last_status = 0.0; self._warned_keys = False
        self._applying = False; self._closing = False; self._close_cbs = []
        self.test_meas = {}; self.test_last = None
        t = self.win = tk.Toplevel(app); t.title("Live-Funk – direkt über die Soundkarte · mit Direktverbindung")
        t.geometry("1080x900")
        t.protocol("WM_DELETE_WINDOW", self._on_x)
        body, self.canvas = scroll_area(t, app)
        pad = dict(padx=6, pady=3)

        g = ttk.LabelFrame(body, text="Geräte: Eingang (hören) und Ausgang (senden) – Soundkarte, Funk-Interface oder virtuelles Kabel")
        g.pack(fill="x", padx=8, pady=4)
        self.devices = []
        self.dev_err = tk.StringVar(value="")
        q = getattr(app, "quick", None)
        if q is not None:                       # (3.8.5) dieselben Geräte (und Variablen) wie die Live-Leiste
            self.in_dev, self.out_dev = q.in_name, q.out_name
        else:
            self.in_dev = tk.StringVar(value=c.get("live_in", "")); self.out_dev = tk.StringVar(value=c.get("live_out", ""))
        self.fs = tk.StringVar(value=str(int(c.get("live_fs", 48000))))
        ttk.Label(g, text="Eingang (hören von):").grid(row=0, column=0, sticky="e", **pad)
        self.in_box = ttk.Combobox(g, textvariable=self.in_dev, width=46, state="readonly"); self.in_box.grid(row=0, column=1, **pad)
        ttk.Label(g, text="Ausgang (senden an):").grid(row=1, column=0, sticky="e", **pad)
        self.out_box = ttk.Combobox(g, textvariable=self.out_dev, width=46, state="readonly"); self.out_box.grid(row=1, column=1, **pad)
        ttk.Label(g, text="Abtastrate:").grid(row=0, column=2, sticky="e", **pad)
        ttk.Combobox(g, textvariable=self.fs, values=[str(f) for f in LIVE_FS], width=8).grid(row=0, column=3, **pad)
        ttk.Button(g, text="Geräte neu einlesen", command=lambda: self.refresh_devices(rescan=True))\
            .grid(row=1, column=2, columnspan=2, **pad)
        ttk.Label(g, textvariable=self.dev_err, foreground="#a00000").grid(row=2, column=0, columnspan=4, sticky="w", **pad)
        self.dev_info = tk.StringVar(value="")
        ttk.Label(g, textvariable=self.dev_info, foreground="#555555").grid(row=3, column=0, columnspan=4, sticky="w", **pad)

        # (3.8.5) keine Sendetaste mehr in der Oberfläche: am PC/Handy/Spiel wird nichts geschaltet; ein Funkgerät mit
        # VOX öffnet sich durch den Vorlauf-Ton. (Kommandozeile/Einstellungsdatei können PTT weiterhin setzen.)
        self.ptt_mode = tk.StringVar(value=_PTT_LABELS["vox"])
        self.ptt_port = tk.StringVar(value=""); self.ptt_invert = tk.BooleanVar(value=False)
        self.ptt_pre = tk.StringVar(value=f"{c.get('ptt_pre_s', 0.15):g}"); self.ptt_post = tk.StringVar(value=f"{c.get('ptt_post_s', 0.15):g}")

        o = ttk.LabelFrame(body, text="Betrieb"); o.pack(fill="x", padx=8, pady=4)
        self.auto_reply = tk.BooleanVar(value=c.get("auto_reply", True))
        self.guard = tk.StringVar(value=f"{c.get('guard_s', 0.6):g}")
        self.max_tx = tk.StringVar(value=f"{c.get('live_max_tx_s', 0):g}")
        ttk.Checkbutton(o, text="automatisch antworten (Bericht auf Probe, OK bzw. Nachschub auf Sitzungen)",
                        variable=self.auto_reply, command=self._push_options).grid(row=0, column=0, columnspan=3, sticky="w", **pad)
        ttk.Label(o, text="Wartezeit vor dem Senden (s):").grid(row=0, column=3, sticky="e", **pad)
        ttk.Entry(o, textvariable=self.guard, width=6).grid(row=0, column=4, sticky="w", **pad)
        ttk.Label(o, text="längste Sendung (s, 0 = frei):").grid(row=0, column=5, sticky="e", **pad)
        ttk.Entry(o, textvariable=self.max_tx, width=6).grid(row=0, column=6, sticky="w", **pad)
        self.start_btn = ttk.Button(o, text="Empfang starten", command=self.start); self.start_btn.grid(row=1, column=0, **pad)
        self.stop_btn = ttk.Button(o, text="Stopp", command=self.stop, state="disabled"); self.stop_btn.grid(row=1, column=1, **pad)
        self.level = tk.DoubleVar(value=0.0)
        ttk.Progressbar(o, variable=self.level, maximum=60.0, length=220).grid(row=1, column=2, **pad)
        self.level_txt = tk.StringVar(value="Pegel: –")
        ttk.Label(o, textvariable=self.level_txt, width=20).grid(row=1, column=3, sticky="w", **pad)
        self.state_txt = tk.StringVar(value="aus")
        ttk.Label(o, textvariable=self.state_txt).grid(row=1, column=4, columnspan=3, sticky="w", **pad)
        # (3.8.5) Bit-Optionen wie im Hauptfenster (dieselben Schalter): gelten für Rundrufe ohne Verbindung und für
        # Binär-Ein-/Ausgabe – beide Seiten gleich einstellen
        if hasattr(app, "bitInvert"):
            bo = ttk.Frame(o); bo.grid(row=2, column=0, columnspan=7, sticky="w", **pad)
            ttk.Checkbutton(bo, text="Invertieren (1↔0)", variable=app.bitInvert).pack(side="left", padx=(0, 10))
            ttk.Checkbutton(bo, text="Rückwärts (Bits umkehren)", variable=app.bitReverse).pack(side="left")
            ttk.Label(bo, text="– für Live-Funk ohne Verbindung (Rundruf) und Binär; beide Seiten gleich einstellen",
                      foreground="#555555").pack(side="left", padx=8)

        s = ttk.LabelFrame(body, text="Senden (Schlüssel und „Bis Stufe“ wie im Hauptfenster)")
        s.pack(fill="x", padx=8, pady=4)
        # Eingabefeld direkt hier (gleicher Text wie das Eingabefeld des Hauptfensters – beide bleiben gleich)
        mr = ttk.Frame(s); mr.pack(fill="x", padx=6, pady=(4, 0))
        ttk.Label(mr, text="Nachricht:").pack(side="left")
        self.msg = tk.StringVar(value="")
        self.msg_entry = ttk.Entry(mr, textvariable=self.msg)
        self.msg_entry.pack(side="left", fill="x", expand=True, padx=6)
        self.msg_entry.bind("<Return>", lambda e: (self.send_message(True), "break")[1])
        self._msg_pull()
        sr = ttk.Frame(s); sr.pack(fill="x")
        self.send_btns = []
        for txt, cmd in (("Nachricht senden (Auto-Rate)", lambda: self.send_message(True)),
                         ("Nachricht senden (eingestellt)", lambda: self.send_message(False)),
                         ("Datei senden (Auto-Rate)…", self.send_file), ("Qualitätstest (automatisch)", self._test_button),
                         ("Senden abbrechen", self.cancel_send)):
            b = ttk.Button(sr, text=txt, command=cmd); b.pack(side="left", padx=6, pady=4); self.send_btns.append(b)

        lf = ttk.Frame(body); lf.pack(fill="x", padx=8, pady=4)
        sb = ttk.Scrollbar(lf, orient="vertical")
        self.log_w = tk.Text(lf, height=10, wrap="word", font=("Consolas", 9), yscrollcommand=sb.set)
        sb.configure(command=self.log_w.yview); sb.pack(side="right", fill="y"); self.log_w.pack(fill="both", expand=True)
        self.log_w.tag_configure("err", foreground="#a00000"); self.log_w.tag_configure("ok", foreground="#1d6b2a")
        self.lines = []

        self.stufen = tk.StringVar(value=c.get("link_stufen", "frei"))
        self.duplex = tk.BooleanVar(value=c.get("link_duplex", False))
        self.kex = tk.BooleanVar(value=c.get("link_kex", False))
        self.chat = LinkChat(self, body, self.stufen, self.duplex, self.kex, c.get("link_dir") or default_recv_dir(),
                             options=True)
        self.chat.frame.pack(fill="both", expand=True, padx=8, pady=4)
        ttk.Label(body, text=LEGAL, foreground="#555555", wraplength=1000, justify="left").pack(anchor="w", padx=10, pady=(0, 6))
        self.refresh_devices()
        why = link_available()
        self.log(_t("Live-Funk: Geräte wählen, „Empfang starten“. Empfangene Nachrichten landen entschlüsselt in der Ausgabe "
                    "des Hauptfensters. Direktverbindung (unten): eine Seite „Empfang starten“, die andere „Verbinden“ – Chat und "
                    "Dateien in beide Richtungen. Verschlüsselte Funkübertragungen sind im Amateurfunk verboten – Hilfe, "
                    "Kapitel 23.") + (f"  ⚠ {_t(why)}" if why else "") + (f"  ({_t(kex_note())})" if kex_note() else ""))

    # ---- Hilfen ----
    def alive(self) -> bool:
        return self.win is not None

    def raise_(self):
        try: self.win.deiconify(); self.win.lift()
        except Exception: pass
        try:
            if self.app.input.get("1.0", "end-1c").strip(): self._msg_pull()
        except Exception:
            pass

    def _on_x(self):
        """„X“: kommt das Fenster von der Live-Leiste im Hauptfenster („Mehr…“) und läuft Live, nur ausblenden –
           die Verbindung bleibt, Bedienung weiter im Hauptfenster. Sonst wie bisher schließen."""
        if getattr(self, "quick", False) and self.running():
            try: self.win.withdraw(); return
            except Exception: pass
        self.close()

    def _test_button(self):
        q = getattr(self.app, "quick", None)
        if q is not None and getattr(q, "lw", None) is self: q.test()
        elif self.chat.connected(): self.chat.request_test()
        else: self.send_test()

    def dialog_parent(self):
        """Rückfragen: dieses Fenster – oder das Hauptfenster, wenn es (Live-Leiste im Hauptfenster) versteckt ist."""
        try:
            if self.win is not None and str(self.win.state()) != "withdrawn": return self.win
        except Exception:
            pass
        return self.app

    def running(self) -> bool:
        return self.runner is not None or self.starting

    def log(self, text: str, tag: str = ""):
        text = _t(text)                                         # (3.9.5) Meldungen in der gewählten Sprache
        self.lines.append(text)
        if self.win is None: return
        self.log_w.insert("end", text + "\n", tag) if tag else self.log_w.insert("end", text + "\n")
        try: self.log_w.see("end")
        except Exception: pass

    @property
    def link_lines(self):
        return self.chat.lines

    def settings(self) -> dict:
        mode = next((k for k, v in _PTT_LABELS.items() if v == self.ptt_mode.get()), "vox")
        out = {"live_in": self.in_dev.get(), "live_out": self.out_dev.get(), "ptt_mode": mode,
               "ptt_port": self.ptt_port.get().strip(), "ptt_invert": bool(self.ptt_invert.get()),
               "auto_reply": bool(self.auto_reply.get())}
        for k, var, lo, hi in (("live_fs", self.fs, 8000, 384000), ("ptt_pre_s", self.ptt_pre, 0, 5),
                               ("ptt_post_s", self.ptt_post, 0, 5), ("guard_s", self.guard, 0.2, 10),
                               ("live_max_tx_s", self.max_tx, 0, 3600)):
            try:
                v = float(str(var.get()).replace(",", "."))
                if lo <= v <= hi: out[k] = int(v) if k == "live_fs" else v
            except ValueError:
                pass
        out.update(self.chat.settings())
        return out

    def refresh_devices(self, rescan: bool = False):
        q = getattr(self.app, "quick", None)
        if q is not None and q.in_name is self.in_dev:     # gemeinsamer Pool mit der Live-Leiste
            if rescan or not q.devices: q.refresh(rescan=rescan)
            self.devices = q.devices
            self.in_box.configure(values=q.in_box.cget("values")); self.out_box.configure(values=q.out_box.cget("values"))
            self.dev_err.set(q.dev_txt.get() if q.dev_txt.get().startswith("⚠") else "")
            if rescan: self.dev_info.set(q.dev_txt.get())
            return
        try:
            self.devices = list_devices(rescan=rescan and self.runner is None and not self.starting); self.dev_err.set("")
        except Exception as e:                  # sounddevice fehlt, PortAudio fehlt oder meldet einen Fehler
            self.devices = []; self.dev_err.set(str(e) if isinstance(e, RuntimeError) else f"{type(e).__name__}: {e}")
        ins = [f"{i}: {n}" for i, n, ci, co, _sr in self.devices if ci > 0]
        outs = [f"{i}: {n}" for i, n, ci, co, _sr in self.devices if co > 0]
        self.in_box.configure(values=["(Standard)"] + ins); self.out_box.configure(values=["(Standard)"] + outs)
        for var, vals in ((self.in_dev, ins), (self.out_dev, outs)):
            name = var.get().split(": ", 1)[-1]
            match = next((v for v in vals if v.split(": ", 1)[-1] == name), None)
            var.set(match or "(Standard)")
        if rescan:
            self.dev_info.set(_t(f"Neu eingelesen: {len(ins)} Eingänge, {len(outs)} Ausgänge.")
                              + (_t(" (Während der Empfang läuft, werden neue Geräte erst nach „Stopp“ erkannt.)")
                                 if self.runner is not None else ""))

    def _dev_index(self, label: str, inp: bool = True):
        if not label or label in ("(Standard)", "Standard"): return None
        name = label.split(": ", 1)[-1] if label not in [n for _i, n, *_r in self.devices] else label
        for i, n, ci, co, _sr in self.devices:
            if n == name and (ci if inp else co) > 0: return i
        return None

    def _push_options(self):
        if self.runner is not None:
            ar = bool(self.auto_reply.get())
            self.runner.call(lambda eng: setattr(eng, "auto_reply", ar))

    def keys_changed(self, fp: str):
        """Vom Hauptfenster bei jeder Schlüsseländerung: läuft die Verbindung noch mit dem alten Schlüsselbund?"""
        if self._applying: return                            # getauschter Schlüsselbund wird gerade eingesetzt
        if self.runner is not None and self.keys is not None and fp != self.keys.fingerprint:
            if not self._warned_keys:
                self.chat.log("⚠ Schlüsselbund geändert – der laufende Empfang benutzt für die Direktverbindung noch den "
                              f"alten (Fingerabdruck {self.keys.fingerprint}). „Stopp“ und „Empfang starten“, damit der "
                              "neue gilt.", "err")
                self._warned_keys = True
        else:
            self._warned_keys = False

    # ---- Empfang ----
    def make_runner(self, eng, in_dev, out_dev, ptt, pre_s, post_s, max_tx_s):
        """Soundkarte + Sendetaste (für Tests ersetzbar)."""
        return LiveRunner(eng, in_dev, out_dev, ptt, pre_s, post_s, max_tx_s)

    def _fail_start(self, e):
        self.starting = False
        msg = str(e) if isinstance(e, (ValueError, RuntimeError, OSError)) else f"{type(e).__name__}: {e}"
        self.log(f"Start fehlgeschlagen: {msg}", "err"); messagebox.showerror("Live-Funk", msg, parent=self.dialog_parent())
        if self.win is not None:
            self.start_btn.configure(state="normal"); self.stop_btn.configure(state="disabled"); self.state_txt.set("aus")
            self.chat.set_state("aus")

    def start(self, then=None):
        if self.runner is not None or self.starting: return
        other = self.app._live_elsewhere(self)
        if other:
            messagebox.showwarning("Live-Funk", f"Die Soundkarte wird gerade benutzt ({other}) – dort erst „Stopp“.",
                                   parent=self.dialog_parent())
            return
        why = link_available()
        if why:
            self._fail_start(RuntimeError(why)); return
        st = self.settings()
        try:
            o = self.app._ofdm_settings()
            fs = int(st.get("live_fs", 48000))
            check_ofdm_settings(fs, dict(o, pid=0))
            check_live_settings(st)
        except ValueError as e:
            self._fail_start(e); return
        self.starting = True
        self.start_btn.configure(state="disabled"); self.stop_btn.configure(state="normal")
        self.state_txt.set("startet …"); self.chat.set_state("startet")

        def done(keys, err):
            if not self.starting or self.win is None: return              # inzwischen gestoppt/geschlossen
            if err is not None:
                self._fail_start(err); return
            self.keys = keys
            self._start_runner(keys, fs, o, st, then)
        if self.keys is None or self.keys.fingerprint != self.app.fingerprint.get().replace("Fingerabdruck: ", ""):
            self.log("Leite die Schlüssel der Direktverbindung aus dem Schlüsselbund ab (≈ 2 s) …")
        derive_link_keys(self.app, self.keys, done)

    def _start_runner(self, keys, fs, o, st, then=None):
        from tropfen.audio.link import LinkEngine
        try:
            eng = LinkEngine(fs, keys, decoder="layered", lead_s=o["lead_s"], level_db=o["level_db"],
                             guard_s=st.get("guard_s", 1.0), max_tx_s=st.get("live_max_tx_s", 0.0),
                             recv_dir=self.chat.recv_dir, **self.chat.opts())
            eng.auto_reply = st["auto_reply"]
            ptt = PTT(st["ptt_mode"], st["ptt_port"], st["ptt_invert"])
            r = self.make_runner(eng, self._dev_index(self.in_dev.get(), True), self._dev_index(self.out_dev.get(), False), ptt,
                                 st.get("ptt_pre_s", 0.15), st.get("ptt_post_s", 0.15), st.get("live_max_tx_s", 0.0))
            r.start()
        except Exception as e:                       # PortAudio-Fehler u. ä. (Gerät belegt, Abtastrate nicht möglich)
            self._fail_start(e); return
        self.starting = False
        self.runner = r; self._warned_keys = False
        self.start_btn.configure(state="disabled"); self.stop_btn.configure(state="normal")
        self.state_txt.set(f"Empfang läuft ({fs} Hz, PTT: {_PTT_LABELS[st['ptt_mode']]})")
        self.chat.set_state("frei")
        self.log(f"Empfang gestartet: {fs} Hz, Decoder Schnell (Layered + Genau-Nachlauf), Sendepegel {o['level_db']:g} dB. "
                 f"Direktverbindung bereit (Schlüsselbund {keys.fingerprint}).", "ok")
        if keys.public:
            self.chat.log("⚠ Standard-Schlüssel: jeder mit Tropfen kann mitlesen und sich verbinden – außer beide Seiten "
                          "erlauben den Schlüsseltausch.", "err")
        self._schedule_poll()
        if then is not None: then()

    def stop(self):
        self.starting = False
        r, self.runner = self.runner, None
        if r is not None:
            try:
                r.stop()
            except Exception as e:
                self.log(f"Beim Stoppen: {e}", "err")
            self.log("Empfang gestoppt.")
        if self.win is not None:
            self.start_btn.configure(state="normal"); self.stop_btn.configure(state="disabled")
            self.state_txt.set("aus"); self.level.set(0.0); self.level_txt.set("Pegel: –")
            self.chat.set_state("aus"); self.chat.tx_txt.set("")

    def close(self, then=None):
        """Fenster schließen: eine bestehende Direktverbindung ordentlich trennen (die Gegenstelle merkt es sofort –
           das Fenster verschwindet gleich, die Trenn-Sendung geht raus, sobald der Kanal frei ist), Empfang beenden,
           Einstellungen ins Hauptfenster übernehmen; danach then()."""
        if self.win is None and not self._closing:           # schon geschlossen
            if then is not None: then()
            return
        if then is not None: self._close_cbs.append(then)
        if self._closing: return                              # läuft schon (z. B. zweimal auf „X“ geklickt)
        self._closing = True
        try: self.app._config.update(self.settings())
        except Exception: pass
        if self.runner is not None and self.chat.state in _LINK_BUSY:
            try: self.win.withdraw()
            except Exception: pass

        def finish():
            self._close_now()
            self._closing = False
            cbs, self._close_cbs = self._close_cbs, []
            for cb in cbs: cb()
        graceful_close(self, finish)

    def begin_close(self, done):
        self.close(then=done)

    def _close_now(self):
        self.stop()
        try: self.app._config.update(self.settings())
        except Exception: pass
        if self.win is not None:
            try: self.app._scrollers.pop(str(self.win), None)
            except Exception: pass
            try: self.win.destroy()
            except Exception: pass
        self.win = None
        if getattr(self.app, "_live", None) is self: self.app._live = None

    def _schedule_poll(self):
        if self._polling: return
        self._polling = True
        self.app.after(150, self._poll)

    def _poll(self):
        r = self.runner
        if r is None or self.win is None:
            self._polling = False; return
        try:
            while True:
                kind, data = r.events.get_nowait()
                self._event(kind, data)
        except queue.Empty:
            pass
        if self.test_meas and self.test_last is not None and r.eng.now() - self.test_last > 3.0:
            meas = {"frames": self.test_meas, "clipped": 0.0, "fs": r.eng.fs}
            self.test_meas = {}; self.test_last = None
            if len(meas["frames"]) >= 3: self.app._show_test_result(meas, "Live-Kanaltest")
        if self.sender is not None and self.sender.finished:
            self.state_txt.set(f"Empfang läuft – Senden: {self.sender.state}"); self.sender = None
        now = time.monotonic()
        if now - self._last_status > 1.0:
            self._last_status = now
            r.call(lambda eng: eng.events.append(("link_status", eng.status())))
        self.app.after(150, self._poll)

    def on_link_state(self, st: str):
        pass

    def on_file_received(self, path: str):
        pass

    def on_bundle_exchanged(self, m1, m2, m3, x, fp):
        """Nach „Stimmt – Schlüssel merken“: auf Wunsch auch im Hauptfenster einsetzen; die Engine nimmt ihn für die
           nächste Verbindung."""
        a = self.app
        if getattr(self, "quick", False) or messagebox.askyesno("Schlüssel getauscht", "Den getauschten Schlüsselbund jetzt auch im Hauptfenster "
                               f"einsetzen (Fingerabdruck {fp})?\nMaster S1, S2, S3 und der Zusatzschlüssel werden dadurch "
                               "ersetzt (er liegt außerdem als automatischer Schlüsselbund gespeichert).", parent=self.dialog_parent()):
            self._applying = True
            try:
                a.master1.set(m1); a.master2.set(m2); a.master3.set(m3); a.extra3.set(x)
            finally:
                self._applying = False
            self._warned_keys = False
            a._set_status(f"Getauschter Schlüsselbund eingesetzt – Fingerabdruck {fp}.", "ok")

            def done(keys, err):
                if keys is not None and self.runner is not None:
                    self.keys = keys
                    self.runner.call(lambda eng: eng.set_keys(keys))
            derive_link_keys(a, None, done)

    def _event(self, kind: str, d):
        if self.chat.event(kind, d): return
        a = self.app
        if kind == "pegel":
            self.level.set(max(0.0, 60.0 + d)); self.level_txt.set(_t(f"Pegel: {d:.0f} dBFS") + (_t(" ⚠ zu laut") if d > -3 else ""))
        elif kind == "log":
            self.log(d)
        elif kind == "senden":
            self.log(f"▶ sende: {anzeige(d)}"); self.state_txt.set(f"SENDET: {anzeige(d)}")
        elif kind == "gesendet":
            self.state_txt.set("Empfang läuft")
        elif kind == "fehler":
            self.log(f"⚠ {d.get('error')}", "err")
        elif kind == "steuer":
            if d.get("typ") == "bericht":
                self.log(f"◀ Bericht: {report_text(d)}")
                if d.get("sid") and d.get("sid") == getattr(self, "_test_sid", None) and not getattr(self, "quick", False):
                    self._test_sid = None; self.apply_report(d)
            else:
                typ = d.get("typ")
                self.log(_t(f"◀ Steuerrahmen: {_t(STEUER_NAMEN.get(typ, str(typ)))}")
                         + (_t(f" (fehlen {d.get('fehlen')})") if typ == "nachschub" else ""))
        elif kind == "test":
            for tidx, m in d["test"]["frames"].items():
                if (self.runner is None or self.runner.eng.probe is None) and 0 <= tidx < len(TEST_PLAN):
                    self.test_meas[tidx] = m; self.test_last = self.runner.eng.now() if self.runner else None
                self.log(f"◀ Testrahmen P{m['pid']} {m['level_db']:g} dB: SNR {_de(m['snr_db'])} dB")
        elif kind == "sitzung_teil":
            self.log("◀ " + d)
        elif kind == "sitzung":
            self.log(f"◀ vollständig: {ITYPE_NAMES.get(d['itype'], '?')} ({human_size(len(d['payload']))}, "
                     f"{d['pakete']} Pakete, nötig {d['K']})", "ok")
            fr = {k: v for k, v in (d.get("info") or {}).items() if k != "payload"}
            pl = d["payload"] if d["itype"] == ITYPE_FILE else self._twist(d["payload"])
            a._handle_session(dict(itype=d["itype"], payload=pl, have=d["pakete"], K=d["K"], frame=fr))
            if d["itype"] != ITYPE_FILE: self._auto_decode()
        elif kind == "nachricht":
            self.log(f"◀ Nachricht ({len(d['payload'])} Byte, SNR {_de(d.get('snr_db', 0))} dB)", "ok")
            a._apply_ofdm_message(dict(d, payload=self._twist(d["payload"])))
            self._auto_decode()

    def _twist(self, data: bytes) -> bytes:
        """(3.8.5) „Invertieren“/„Rückwärts“ auch für Rundrufe: Bits der Nutzdaten umdrehen (selbst-invers)."""
        a = self.app
        inv = bool(getattr(a, "bitInvert", None) and a.bitInvert.get())
        rev = bool(getattr(a, "bitReverse", None) and a.bitReverse.get())
        if not (inv or rev) or not data: return data
        b = bytes(x ^ 0xFF for x in data) if inv else bytes(data)
        if rev: b = bytes(int(f"{x:08b}"[::-1], 2) for x in reversed(b))
        return b

    def _auto_decode(self):
        """(3.8) Live-Funk-Nachricht gleich entschlüsseln (Ergebnis in der Ausgabe) – „Decodieren“ von Hand entfällt."""
        a = self.app
        if not a._busy_flag and a.input.get("1.0", "end-1c").strip():
            try: a.on_decode()
            except Exception as e: self.log(f"Entschlüsseln: {e}", "err")

    # ---- Senden (Live-Funk) ----
    def _need_runner(self) -> bool:
        if self.runner is None:
            messagebox.showwarning("Live-Funk", "Erst „Empfang starten“ – gesendet wird über dieselbe Soundkarte.",
                                   parent=self.dialog_parent())
            return False
        if self.chat.state in _LINK_BUSY:                     # (3.9.5) verbunden: das erledigen die Aufrufer selbst
            messagebox.showwarning("Live-Funk", "Die Direktverbindung wird gerade aufgebaut – bitte einen Moment warten, "
                                   "dann noch einmal senden.", parent=self.dialog_parent())
            return False
        if self.sender is not None and not self.sender.finished:
            messagebox.showwarning("Live-Funk", "Es läuft schon eine Sendung (oder „Senden abbrechen“).", parent=self.dialog_parent())
            return False
        return True

    def _start_sender(self, payload: bytes, itype: int, probe: bool, fix=None):
        o = self.app._ofdm_settings()
        mode = (o["pid"], o["b"], o["ri"], o["spitze"]) if fix is None else (fix[0], fix[1], fix[2], "leistung")
        holder = {}

        def go(eng):
            s = LiveSender(eng, payload, itype, mode=mode, probe=probe, extra_pct=o["extra_pct"],
                           frame_s=min(o["frame_s"], 12.0), max_wav_s=o["max_wav_s"],
                           confirm=True)
            holder["s"] = s
            eng.start_sender(s)
        self.runner.call(go)
        self.state_txt.set("Empfang läuft – sendet …")

        def grab():
            if "s" in holder: self.sender = holder["s"]
            elif self.runner is not None: self.app.after(100, grab)
        self.app.after(100, grab)

    def _msg_pull(self):
        """Eingabefeld hier = Eingabefeld des Hauptfensters (Text von dort übernehmen)."""
        try:
            self.msg.set(self.app.input.get("1.0", "end-1c").replace("\n", " ") if hasattr(self.app, "input") else "")
        except Exception:
            pass

    def _msg_push(self):
        """Text aus dem Feld hier ins Eingabefeld des Hauptfensters schreiben (von dort wird verschlüsselt)."""
        a = self.app
        try:
            t = self.msg.get()
            if hasattr(a, "input") and t.strip() and t != a.input.get("1.0", "end-1c").replace("\n", " "):
                a.input.delete("1.0", "end"); a.input.insert("1.0", t)
        except Exception:
            pass

    def send_message(self, probe: bool, mode=None) -> bool:
        """Live-Funk ohne Verbindung (an alle, die zuhören). mode: feste (Band, Bit/Symbol, Rate-Index) statt der
           Einstellung im Hauptfenster."""
        a = self.app
        if self.chat.connected():                             # (3.9.5) verbunden: über die Direktverbindung
            text = self.msg.get().strip()
            if not text and hasattr(a, "input"): text = a.input.get("1.0", "end-1c").strip()
            if not text: return False
            ok = self.chat.send_text(text)
            if ok:
                self.msg.set("")
                try:
                    if hasattr(a, "input") and a.input.get("1.0", "end-1c").strip() == text: a.input.delete("1.0", "end")
                except Exception: pass
                self.log("Gesendet über die Direktverbindung (verschlüsselt, mit Quittung) – siehe Chat unten.", "ok")
            return ok
        if not self._need_runner(): return False
        self._msg_push()
        try:
            p = a._collect(encode=True)
        except ValueError as e:
            a._fail("Live-Funk", e); return False
        p = dict(p, out_fmt="text")

        def done(res, err):
            if err is not None: a._fail("Live-Funk (Verschlüsseln)", err); return
            if self.runner is None: return
            payload, itype = message_payload(res["code"], p["until"])
            payload = self._twist(payload)
            self.log(_t(f"Nachricht verschlüsselt (Stufe {p['until']}, {len(payload)} Byte) – sende ")
                     + (_t("mit Auto-Rate (erst Probe) …") if probe else _t("mit der eingestellten Einstellung …")))
            self._start_sender(payload, itype, probe, mode)
        a._run_bg("Verschlüssele für Live-Funk …", lambda: encode_job(p), done, plan=a._plan(p["until"]))
        return True

    def send_file(self, path: str = None):
        if self.chat.connected():                             # (3.9.5) verbunden: über die Direktverbindung
            if self.chat.send_file(path): self.log("Datei geht über die Direktverbindung – Fortschritt im Chat unten.", "ok")
            return
        if not self._need_runner(): return
        a = self.app
        src = path or filedialog.askopenfilename(title="Datei für den Live-Funk", initialdir=a._dir(), parent=self.dialog_parent())
        if not src: return
        stage = a._file_stage()
        try:
            m1, m2, m3, extra = a._file_keys()
        except ValueError as e:
            a._fail("Live-Funk", e); return

        def done(res, err):
            if err is not None: a._fail("Live-Funk (Datei)", err); return
            if self.runner is None: return
            data, info = res
            self.log(f"Datei {info['name']} verschlüsselt ({human_size(len(data))}) – sende mit Auto-Rate …")
            self._start_sender(data, ITYPE_FILE, True)
        a._run_bg("Verschlüssele Datei für Live-Funk …", lambda: file_radio_payload(src, stage, m2, m3, extra, master1=m1), done)

    def send_test(self):
        """(3.8) Qualitätstest ohne Verbindung: Kanaltest mit Ruf – die Gegenstelle (Live an, „automatisch antworten“)
           misst ihn und schickt einen Bericht zurück; apply_report() übernimmt die Empfehlung. Rückgabe: Kennung."""
        if self.chat.connected():
            self.chat.request_test(); return None
        if not self._need_runner(): return None
        lead = self.app._ofdm_settings()["lead_s"]
        sid = "qt" + os.urandom(3).hex()
        self._test_sid = sid
        tids = list(range(len(TEST_PLAN)))
        rep = {"typ": "ruf", "sid": sid, "probe": tids}
        self.runner.call(lambda eng: eng.send(ofdm_test_tx(eng.fs, lead, report=rep, tids=tids, level_db=eng.level_db),
                                              "Qualitätstest (Kanaltest)"))
        self.log("Qualitätstest wird gesendet – die Gegenstelle (Live an) misst ihn und antwortet automatisch; die "
                 "Empfehlung wird dann übernommen.")
        return sid

    def apply_report(self, rep: dict) -> str:
        """Bericht der Gegenstelle zum Qualitätstest -> Einstellungen im Hauptfenster (für Live-Funk ohne Verbindung und
           Ton-Dateien) – genau die Empfehlung (Band, Modulation, Coderate, Pegel)."""
        a = self.app
        r = report_rec(rep)
        if r is None:
            msg = "Qualitätstest: die Gegenstelle meldet, dass auf dieser Strecke keine Einstellung sicher ist."
            self.log(msg, "err"); return msg
        key = (r["pid"], r["b"], r["ri"])
        a._set_ofdm_settings({"pid": key[0], "b": key[1], "ri": key[2], "level_db": r["level_db"], "lead_s": None,
                              "spitze": r["spitze"]})
        a.audio_mode.set("ofdm")
        from tropfen.audio.link import mode_text
        msg = (f"✓ Qualitätstest: die Gegenstelle empfiehlt {mode_text({'pid': key[0], 'b': key[1], 'ri': key[2]})} "
               f"(Reserve {_de(r['reserve'])} dB) – übernommen für Live-Funk ohne Verbindung und Ton-Dateien.")
        self.log(msg, "ok"); a._set_status(msg, "ok")
        return msg

    def cancel_send(self):
        if self.runner is None: return
        if self.chat.connected():                             # (3.9.5) laufende Übertragung der Direktverbindung
            self.chat.cancel_send()

        def stop(eng):
            if eng.sender is not None: eng.sender.cancel()
            eng.tx.clear()
        self.runner.call(stop)
        self.log("Senden abgebrochen (bereits laufende Wiedergabe endet mit dem aktuellen Teil).")


def available() -> str:
    """Leer, wenn Live-Funk möglich ist – sonst der Hinweis, was fehlt."""
    if not deps.HAS_NP: return deps.NUMPY_HINT
    try:
        deps.optional("sounddevice", SOUNDDEVICE_HINT)
    except RuntimeError as e:
        return str(e)
    return ""
