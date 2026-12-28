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
from tropfen.app.jobs import encode_job, text_plan
from tropfen.app.ofdm_settings import check_ofdm_settings, message_payload
from tropfen.app.radio import file_radio_payload
from tropfen.audio.channeltest import TEST_PLAN, ofdm_test_tx, report_rec, report_text
from tropfen.audio.live import LIVE_FS, PTT, LiveRunner, LiveSender, list_devices
from tropfen.audio.session import ITYPE_FILE, ITYPE_NAMES
from tropfen.data.filetypes import human_size
from tropfen.gui import bausteine as B, theme
from tropfen.gui.linkchat import (LEGAL, MIN_TX_S, LinkChat, default_recv_dir, derive_link_keys, kex_note,
                                  graceful_close, link_available)
from tropfen.textutil import _de
from tropfen.errors import klartext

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
    if "guard_s" not in st: raise ValueError("„Pause vor dem Senden“ muss zwischen 0,2 und 10 Sekunden liegen.")
    if "live_max_tx_s" not in st or 0 < st["live_max_tx_s"] < MIN_TX_S:
        raise ValueError(f"„Längste Sendung am Stück“ muss 0 (frei) oder mindestens {MIN_TX_S:.0f} Sekunden sein – der "
                         "Verbindungsaufbau dauert bis zu 11 Sekunden am Stück.")
    for k, name in (("ptt_pre_s", "Vorlauf der Taste"), ("ptt_post_s", "Nachlauf der Taste")):
        if k not in st: raise ValueError(f"„{name}“ muss zwischen 0 und 5 Sekunden liegen.")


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
        t = self.win = B.Fenster(app, "Live-Funk – Chat, Dateien und Sprache über die Soundkarte", 1000, 880, rollen=True, mindest=(520, 420),
                                spaeter=True)              # bleibt unsichtbar (Live-Leiste im Hauptfenster), bis raise_() es zeigt
        self._gezeigt = False
        t.protocol("WM_DELETE_WINDOW", self._on_x)
        body, self.canvas = t.innen, t.leinwand
        q = getattr(app, "quick", None)

        # ---- An/aus, Pegel, Zustand
        z = B.Fluss(body); z.pack(fill="x")
        self.start_btn = z.dazu(ttk.Button(z, text="Empfang starten", command=self.start, style="Haupt.TButton"))
        self.stop_btn = z.dazu(ttk.Button(z, text="Stopp", command=self.stop, state="disabled"))
        self.level = tk.DoubleVar(value=0.0)
        z.dazu(ttk.Progressbar(z, variable=self.level, maximum=60.0, length=180), links=16, mit=True)
        self.level_txt = tk.StringVar(value="Pegel: –")
        z.dazu(ttk.Label(z, textvariable=self.level_txt, width=22))
        self.state_txt = tk.StringVar(value="aus")
        z.dazu(ttk.Label(z, textvariable=self.state_txt, font=theme.schrift("fett")))

        # ---- Direktverbindung (Chat)
        self.stufen = tk.StringVar(value=c.get("link_stufen", "frei"))
        self.duplex = tk.BooleanVar(value=c.get("link_duplex", False))
        self.kex = tk.BooleanVar(value=c.get("link_kex", False))
        self.chat = LinkChat(self, body, self.stufen, self.duplex, self.kex, c.get("link_dir") or default_recv_dir(), options=True)
        self.chat.frame.pack(fill="x", pady=(12, 12))

        # ---- Rundruf: an alle, die zuhören
        s = B.karte(body, "An alle senden – ohne feste Verbindung")
        # Eingabefeld direkt hier (gleicher Text wie das Eingabefeld des Hauptfensters – beide bleiben gleich)
        self.msg = tk.StringVar(value="")
        _z, self.msg_entry = B.feldzeile(s, "Nachricht:", self.msg, 60, 12)
        self.msg_entry.bind("<Return>", lambda e: (self.send_message(True), "break")[1])
        self._msg_pull()
        sr = B.Fluss(s); sr.pack(fill="x", pady=(6, 0))
        self.send_btns = [sr.dazu(ttk.Button(sr, text=txt, command=cmd)) for txt, cmd in (
            ("Senden (Tempo selbst messen)", lambda: self.send_message(True)), ("Senden (eingestelltes Tempo)", lambda: self.send_message(False)),
            ("Datei senden…", self.send_file), ("Qualitätstest", self._test_button), ("Senden abbrechen", self.cancel_send))]
        self.auto_reply = tk.BooleanVar(value=c.get("auto_reply", True))
        ttk.Checkbutton(s, text="Von selbst antworten: Empfang bestätigen und fehlende Teile nachfordern", variable=self.auto_reply,
                        command=self._push_options).pack(anchor="w", pady=(6, 0))
        # (3.8.5) Bit-Optionen wie im Hauptfenster (dieselben Schalter): gelten für Rundrufe ohne Verbindung und für
        # Binär-Ein-/Ausgabe – beide Seiten gleich einstellen
        if hasattr(app, "bitInvert"):
            bo = B.Fluss(s); bo.pack(fill="x")
            bo.dazu(ttk.Checkbutton(bo, text="Invertieren (0 und 1 tauschen)", variable=app.bitInvert))
            bo.dazu(ttk.Checkbutton(bo, text="Rückwärts (Bits umkehren)", variable=app.bitReverse), links=16)
        B.hinweis(s, "Verschlüsselt wird mit dem Schlüsselbund und der Schutz-Stufe aus dem Hauptfenster; „Invertieren“ und „Rückwärts“ müssen "
                     "bei beiden gleich sein.", pady=(6, 0))

        # ---- Geräte und Feinheiten
        g = B.karte(body, "Geräte")
        self.devices = []
        self.dev_err = tk.StringVar(value="")
        if q is not None:                       # (3.8.5) dieselben Geräte (und Variablen) wie die Live-Leiste
            self.in_dev, self.out_dev = q.in_name, q.out_name
        else:
            self.in_dev = tk.StringVar(value=c.get("live_in", "")); self.out_dev = tk.StringVar(value=c.get("live_out", ""))
        self.fs = tk.StringVar(value=str(int(c.get("live_fs", 48000))))
        self.guard = tk.StringVar(value=f"{c.get('guard_s', 0.6):g}")
        self.max_tx = tk.StringVar(value=f"{c.get('live_max_tx_s', 0):g}")
        z = B.Fluss(g); z.pack(fill="x", pady=(0, 6))
        namen = [z.dazu(ttk.Label(z, text="Hören von:"), mit=True)]
        self.in_box = z.dazu(ttk.Combobox(z, textvariable=self.in_dev, width=38, state="readonly"))
        z = B.Fluss(g); z.pack(fill="x")
        namen.append(z.dazu(ttk.Label(z, text="Senden an:"), mit=True)); B.gleich_breit(namen)
        self.out_box = z.dazu(ttk.Combobox(z, textvariable=self.out_dev, width=38, state="readonly"))
        z.dazu(ttk.Button(z, text="Geräte neu suchen", command=lambda: self.refresh_devices(rescan=True), style="Klein.TButton"))
        self.dev_info = tk.StringVar(value="")
        B.meldung(g, self.dev_err, "err"); B.meldung(g, self.dev_info, "mut")
        z = B.Fluss(g); z.pack(fill="x", pady=(4, 0))
        z.dazu(ttk.Label(z, text="Abtastrate (Hz):"), mit=True)
        z.dazu(ttk.Combobox(z, textvariable=self.fs, values=[str(f) for f in LIVE_FS], width=9))
        z.dazu(ttk.Label(z, text="Pause vor dem Senden (s):"), links=14, mit=True)
        z.dazu(ttk.Entry(z, textvariable=self.guard, width=6))
        z.dazu(ttk.Label(z, text="Längste Sendung am Stück (s, 0 = frei):"), links=14, mit=True)
        z.dazu(ttk.Entry(z, textvariable=self.max_tx, width=6))
        # (3.8.5) keine Sendetaste mehr in der Oberfläche: am PC/Handy/Spiel wird nichts geschaltet; ein Funkgerät mit
        # VOX öffnet sich durch den Vorlauf-Ton. (Kommandozeile/Einstellungsdatei können PTT weiterhin setzen.)
        self.ptt_mode = tk.StringVar(value=_PTT_LABELS["vox"])
        self.ptt_port = tk.StringVar(value=""); self.ptt_invert = tk.BooleanVar(value=False)
        self.ptt_pre = tk.StringVar(value=f"{c.get('ptt_pre_s', 0.15):g}"); self.ptt_post = tk.StringVar(value=f"{c.get('ptt_post_s', 0.15):g}")

        # ---- Protokoll
        lf = B.karte(body, "Protokoll")
        z = B.Fluss(lf); z.pack(fill="x", pady=(0, 6))
        self.schnitt_txt = tk.StringVar(value=_t("Ton mitschneiden…"))
        z.dazu(ttk.Button(z, textvariable=self.schnitt_txt, command=self.mitschneiden))
        z.dazu(B.text(z, "Zur Fehlersuche: eine WAV-Datei, links das Gehörte, rechts das Gesendete. Darauf ist auch, was das Mikrofon sonst hört.", "mut", breite=520), links=10)
        self.log_w = B.mit_leiste(tk.Text(lf, height=8, wrap="word", font=theme.schrift("mono")))
        self.log_w.tag_configure("err", foreground=theme.farbe("err")); self.log_w.tag_configure("ok", foreground=theme.farbe("ok"))
        self.lines = []
        B.hinweis(body, LEGAL)
        self.refresh_devices()
        why = link_available()
        self.log(_t("So geht es: Eine Seite drückt „Empfang starten“, die andere „Verbinden“ – dann könnt ihr schreiben, Dateien schicken und "
                    "sprechen. Nachrichten ohne feste Verbindung stehen entschlüsselt im Hauptfenster unter „Ergebnis“.")
                 + (" " + _t(kex_note()) if kex_note() else ""))
        if why: self.log(_t("Achtung:") + " " + _t(why), "err")

    # ---- Hilfen ----
    def alive(self) -> bool:
        return self.win is not None

    def raise_(self):
        try:
            if not self._gezeigt: self._gezeigt = True; B.zeigen(self.win, *self.win._masse)
            self.win.deiconify(); self.win.lift()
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

    def mitschneiden(self):
        """(3.9.7) Ton in eine WAV-Datei schreiben, bis man es beendet (audio/mitschnitt.py)."""
        r = self.runner
        if r is None: self.log("Mitschneiden geht, sobald der Empfang läuft. Drücke zuerst „Empfang starten“.", "err"); return
        if r.mitschnitt is not None: self._schnitt_ende(r); return
        p = filedialog.asksaveasfilename(title=_t("Ton mitschneiden"), initialfile=time.strftime("Tropfen-Mitschnitt-%Y-%m-%d-%H%M.wav"), defaultextension=".wav",
                                         initialdir=self.app._dir(), filetypes=[(_t("WAV-Datei"), "*.wav")], parent=self.dialog_parent())
        if not p or self.runner is not r: return
        try: r.mitschneiden(p)
        except OSError as e: self.log(klartext(e), "err"); return
        self.schnitt_txt.set(_t("Mitschnitt beenden")); self.log("Mitschnitt läuft.", "ok")

    def _schnitt_ende(self, r):
        m = r.mitschnitt_ende(); self.schnitt_txt.set(_t("Ton mitschneiden…"))
        if m is None: return
        if m.fehler: self.log(_t("Der Mitschnitt ist abgebrochen:") + " " + m.fehler, "err")
        else: self.log(_t("Mitschnitt gespeichert: {0} ({1} s)").replace("{0}", os.path.basename(m.pfad)).replace("{1}", f"{m.sekunden:.0f}"), "ok")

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
            self.dev_err.set(q.dev_txt.get() if q.dev_fehler else "")
            if rescan: self.dev_info.set(q.dev_txt.get())
            return
        try:
            self.devices = list_devices(rescan=rescan and self.runner is None and not self.starting); self.dev_err.set("")
        except Exception as e:                  # sounddevice fehlt, PortAudio fehlt oder meldet einen Fehler
            self.devices = []; self.dev_err.set(klartext(e) if isinstance(e, (RuntimeError, OSError)) else f"{type(e).__name__}: {e}")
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

    def keys_changed(self, pw: str):
        """Vom Hauptfenster bei jeder Schlüsseländerung (pw = interner Prüfwert): läuft die Verbindung noch mit dem
           alten Schlüsselbund?"""
        if self._applying: return                            # getauschter Schlüsselbund wird gerade eingesetzt
        if self.runner is not None and self.keys is not None and pw != self.keys.pruefwert:
            if not self._warned_keys:
                self.chat.log("Achtung: Schlüsselbund geändert – der laufende Empfang benutzt für die Direktverbindung noch den "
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
        msg = klartext(e) if isinstance(e, (ValueError, RuntimeError, OSError)) else f"{type(e).__name__}: {e}"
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
        if self.keys is None or self.keys.pruefwert != self.app.pruefwert():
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
            self.chat.log("Achtung: Standard-Schlüssel: jeder mit Tropfen kann mitlesen und sich verbinden – außer beide Seiten "
                          "erlauben den Schlüsseltausch.", "err")
        self._schedule_poll()
        if then is not None: then()

    def stop(self):
        self.starting = False
        r, self.runner = self.runner, None
        if r is not None:
            if r.mitschnitt is not None and self.win is not None: self._schnitt_ende(r)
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
        if r.mitschnitt is not None and not r.mitschnitt.offen: self._schnitt_ende(r)      # Grenze erreicht oder Platte voll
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
                if hasattr(a, "_schluessel_setzen"):
                    a._schluessel_setzen(m1, m2, m3, x)
                    a._bund_pw = a.pruefwert(); a.kontakte_refresh(select=a._config.get("bund_name", ""))
                else: a.master1.set(m1); a.master2.set(m2); a.master3.set(m3); a.extra3.set(x)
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
            self.level.set(max(0.0, 60.0 + d)); self.level_txt.set(_t(f"Pegel: {d:.0f} dBFS") + (_t(" – zu laut!") if d > -3 else ""))
        elif kind == "log":
            self.log(d)
        elif kind == "senden":
            self.log(f"→ sende: {anzeige(d)}"); self.state_txt.set(f"SENDET: {anzeige(d)}")
        elif kind == "gesendet":
            self.state_txt.set("Empfang läuft")
        elif kind == "fehler":
            self.log(f"Achtung: {d.get('error')}", "err")
        elif kind == "steuer":
            if d.get("typ") == "bericht":
                self.log(f"← Bericht: {report_text(d)}")
                if d.get("sid") and d.get("sid") == getattr(self, "_test_sid", None) and not getattr(self, "quick", False):
                    self._test_sid = None; self.apply_report(d)
            else:
                typ = d.get("typ")
                self.log(_t(f"← Steuerrahmen: {_t(STEUER_NAMEN.get(typ, str(typ)))}")
                         + (_t(f" (fehlen {d.get('fehlen')})") if typ == "nachschub" else ""))
        elif kind == "test":
            for tidx, m in d["test"]["frames"].items():
                if (self.runner is None or self.runner.eng.probe is None) and 0 <= tidx < len(TEST_PLAN):
                    self.test_meas[tidx] = m; self.test_last = self.runner.eng.now() if self.runner else None
                self.log(f"← Testrahmen P{m['pid']} {m['level_db']:g} dB: SNR {_de(m['snr_db'])} dB")
        elif kind == "sitzung_teil":
            self.log("← " + d)
        elif kind == "sitzung":
            pakete = _t("1 Paket") if d["pakete"] == 1 else _t(f"{d['pakete']} Pakete")
            self.log(_t(f"← vollständig empfangen: {_t(ITYPE_NAMES.get(d['itype'], '?'))} ({human_size(len(d['payload']))}, {pakete})"), "ok")
            fr = {k: v for k, v in (d.get("info") or {}).items() if k != "payload"}
            pl = d["payload"] if d["itype"] == ITYPE_FILE else self._twist(d["payload"])
            a._handle_session(dict(itype=d["itype"], payload=pl, have=d["pakete"], K=d["K"], frame=fr))
            if d["itype"] != ITYPE_FILE: self._auto_decode()
        elif kind == "nachricht":
            self.log(f"← Nachricht ({len(d['payload'])} Byte, SNR {_de(d.get('snr_db', 0))} dB)", "ok")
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
        """(3.8) Live-Funk-Nachricht gleich entschlüsseln (Ergebnis in der Ausgabe) – „Entschlüsseln“ von Hand entfällt."""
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
                self.log("Gesendet über die Direktverbindung (verschlüsselt, mit Bestätigung).", "ok")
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
            self.log(_t(f"Nachricht verschlüsselt (Stufe {p['until']}, {len(payload)} Byte).") + " "
                     + _t("Zuerst misst Tropfen das Tempo …" if probe else "Sie geht mit dem eingestellten Tempo raus …"))
            self._start_sender(payload, itype, probe, mode)
        a._run_bg("Verschlüssele für Live-Funk …", lambda: encode_job(p), done,
                  plan=text_plan(p["until"], len(p["raw"]), True))
        return True

    def send_file(self, path: str = None):
        if self.chat.connected():                             # (3.9.5) verbunden: über die Direktverbindung
            if self.chat.send_file(path): self.log("Die Datei geht über die Direktverbindung – der Fortschritt steht im Chat.", "ok")
            return
        if not self._need_runner(): return
        a = self.app
        src = path or filedialog.askopenfilename(title="Datei für den Live-Funk", initialdir=a._dir(), parent=self.dialog_parent())
        if not src or not a._unterschrift_bereit(lambda: self.send_file(src)): return
        try:
            (m1, m2, m3, extra), wahl = a._file_keys(), dict(zusatz=int(a.zusatz.get()), unterschrift=a._unterschrift())
        except ValueError as e:
            a._fail("Live-Funk", e); return

        def done(res, err):
            if err is not None: a._fail("Live-Funk (Datei)", err); return
            if self.runner is None: return
            data, info = res
            self.log(_t(f"Datei {info['name']} verschlüsselt ({human_size(len(data))}).") + " " + _t("Zuerst misst Tropfen das Tempo …"))
            self._start_sender(data, ITYPE_FILE, True)
        a._run_bg("Verschlüssele Datei für Live-Funk …", lambda: file_radio_payload(src, m1, m2, m3, extra, **wahl), done)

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
        msg = (f"Qualitätstest: die Gegenstelle empfiehlt {mode_text({'pid': key[0], 'b': key[1], 'ri': key[2]})} "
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
