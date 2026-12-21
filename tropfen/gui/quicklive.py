"""Live-Leiste im Hauptfenster: Live-Funk mit Direktverbindung in 1–3 Klicks.

   Klick 1 „Live verbinden“: Empfang starten und die Gegenstelle rufen (Schlüssel werden bei Bedarf automatisch
   getauscht; mit gemerktem Schlüsselbund geht es ohne Rückfrage). Klick 2 (nur beim ersten Mal) „Code stimmt“.
   Klick 3 „Senden“: der Text aus dem Eingabefeld geht verschlüsselt zur Gegenstelle. Empfangenes erscheint in der
   Ausgabe. Ohne Verbindung (Live an, niemand verbunden) geht „Senden“ an alle, die zuhören (Live-Funk).
   (3.8) „Hören von“ / „Senden an“: Ein- und Ausgang getrennt – z. B. ein virtuelles Kabel als Mikrofon eines Spiels
   oder von Discord. Tempo je Richtung: „Auto“ (jede Seite misst, was SIE hört) oder von Hand eine der 10 Stufen;
   „Qualitätstest“ misst die Strecke und stellt das Tempo selbst ein (verbunden: beide Richtungen; sonst Live-Funk-
   Kanaltest, die Gegenstelle mit Live an antwortet automatisch). Die Sendetaste (PTT) eines Funkgeräts steht nur
   unter „Mehr…“ – am PC/im Spiel wird nichts geschaltet."""
import os

try:
    import tkinter as tk
    from tkinter import messagebox, ttk
except ImportError:                     # nur mit GUI benutzt (Kern und Tests laufen ohne tkinter)
    tk = ttk = messagebox = None

from tropfen import deps
from tropfen.audio.live import list_devices
from tropfen.gui.linkchat import tempo_fix, tempo_row, tempo_vars
from tropfen.i18n import roh, t as _t

STANDARD = "Standard"
BUSY = ("ruft", "antwortet", "verbindet", "verbunden")
CABLE_HINT = ("Spiel/Discord: „Als Spiel-Mikrofon“ – Tropfen sendet in ein virtuelles Kabel, das Spiel nimmt es als Mikrofon "
              "„CABLE Output“ (dort Rauschunterdrückung aus).")


def cable_devices(devices):
    """Virtuelles Kabel (VB-CABLE u. ä.): (Ausgang „CABLE Input“, Eingang „CABLE Output“) – Namen oder None."""
    outs = [n for _i, n, _ci, co, _sr in devices if co > 0 and "cable input" in n.lower()]
    ins = [n for _i, n, ci, _co, _sr in devices if ci > 0 and "cable output" in n.lower()]
    return (outs[0] if outs else None), (ins[0] if ins else None)


def _tokens(name: str) -> set:
    return {w for w in name.lower().replace("(", " ").replace(")", " ").replace("-", " ").split() if len(w) > 2}


class QuickLive:
    def __init__(self, app, parent):
        self.app = app
        c = app._config
        self.lw = None
        self.devices = []
        self._last = None
        f = self.frame = ttk.LabelFrame(parent, text="Live-Funk – direkt mit der Gegenstelle (Text oben eintippen, Dateien)")
        # Zeile 1: Geräte
        r = ttk.Frame(f); r.pack(fill="x", padx=6, pady=(4, 0))
        ttk.Label(r, text="Hören von:").pack(side="left")
        old = c.get("quick_card") or c.get("live_in", "").split(": ", 1)[-1]
        self.in_name = tk.StringVar(value=c.get("quick_in") or old or STANDARD)
        self.in_box = ttk.Combobox(r, textvariable=self.in_name, state="readonly", width=32)
        self.in_box.pack(side="left", padx=(4, 12))
        ttk.Label(r, text="Senden an:").pack(side="left")
        self.out_name = tk.StringVar(value=c.get("quick_out") or "")
        self.out_box = ttk.Combobox(r, textvariable=self.out_name, state="readonly", width=32)
        self.out_box.pack(side="left", padx=4)
        self.rescan_btn = ttk.Button(r, text="Geräte neu einlesen", command=lambda: self.refresh(rescan=True))
        self.rescan_btn.pack(side="left", padx=6)
        self.game_btn = ttk.Button(r, text="Als Spiel-Mikrofon…", command=self.game_mic)
        self.game_btn.pack(side="left", padx=2)
        ttk.Button(r, text="🧭 Einrichtungshilfe…", command=self.setup_help).pack(side="left", padx=2)
        self.dev_txt = tk.StringVar(value="")
        ttk.Label(f, textvariable=self.dev_txt, foreground="#555555", wraplength=1040, justify="left").pack(anchor="w", padx=6)
        ttk.Label(f, text=CABLE_HINT, foreground="#555555", wraplength=1040, justify="left").pack(anchor="w", padx=6)
        # Zeile 2: Tempo und Fehlerschutz je Richtung (gemeinsam mit dem Fenster Live-Funk); das Band (schmal/breit)
        # misst die Verbindung selbst – keine Funk-Arten mehr
        tempo_vars(app)
        row, _b = tempo_row(f, app)
        row.pack(fill="x", padx=6, pady=2)
        for var in (app.live_tx_lbl, app.live_rx_lbl, app.live_tx_cr, app.live_rx_cr):
            var.trace_add("write", lambda *a: self._tempo_changed())
        # Zeile 3: Bedienung
        r = ttk.Frame(f); r.pack(fill="x", padx=6, pady=2)
        self.connect_btn = ttk.Button(r, text="▶ Live verbinden", command=self.connect)
        self.connect_btn.pack(side="left")
        self.sas_btn = ttk.Button(r, text="✓ Code stimmt", command=self.sas_ok)
        self.send_btn = ttk.Button(r, text="Senden (Eingabefeld)", command=self.send, state="disabled")
        self.send_btn.pack(side="left", padx=6)
        self.file_btn = ttk.Button(r, text="Datei senden…", command=self.send_file, state="disabled")
        self.file_btn.pack(side="left")
        from tropfen.gui.linkchat import VoiceKey
        self.voice = VoiceKey(r, app, self.send_voice, lambda t, tag="sys": self.last_txt.set(t))   # (3.9.1) Sprechtaste
        self.voice.btn.pack(side="left", padx=(6, 0))
        self.test_btn = ttk.Button(r, text="Qualitätstest", command=self.test)
        self.test_btn.pack(side="left", padx=6)
        self.stop_btn = ttk.Button(r, text="■ Trennen / aus", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left")
        self.more_btn = ttk.Button(r, text="Mehr…", command=self.more); self.more_btn.pack(side="right")
        self.state_txt = tk.StringVar(value="aus – „Live verbinden“ auf beiden Seiten (oder eine Seite verbindet, "
                                            "die andere hat Live an)")
        self.state_lbl = ttk.Label(f, textvariable=self.state_txt, font=("Segoe UI", 10, "bold"), wraplength=1040,
                                   justify="left")
        self.state_lbl.pack(anchor="w", padx=6, pady=(2, 0))
        self.tempo_txt = tk.StringVar(value="")            # Senden: … · Empfangen: … (je Richtung)
        ttk.Label(f, textvariable=self.tempo_txt, wraplength=1040, justify="left").pack(anchor="w", padx=6)
        self.last_txt = tk.StringVar(value="")             # zuletzt Empfangenes / Testergebnis
        self.last_lbl = ttk.Label(f, textvariable=self.last_txt, wraplength=1040, justify="left")
        self.last_lbl.pack(anchor="w", padx=6, pady=(0, 4))
        self._pending_test = None                          # Live-Funk-Kanaltest: Kennung der laufenden Messung
        self._mic_busy = False
        self.refresh()

    def setup_help(self):
        """(3.9) Einrichtungshilfe mit Schleifentest (Punkt 43)"""
        from tropfen.gui import setupwiz
        setupwiz.open_wizard(self.app, self)

    # ---------------------------------------------------------------- Geräte
    def refresh(self, rescan: bool = False):
        running = self.lw is not None and self.lw.alive() and self.lw.runner is not None
        try:
            self.devices = list_devices(rescan=rescan and not running)
            err = ""
        except Exception as e:
            self.devices = []; err = str(e).split("\n")[0][:120]
        ins, outs = [], []
        for _i, n, ci, co, _sr in self.devices:
            if ci > 0 and n not in ins: ins.append(n)
            if co > 0 and n not in outs: outs.append(n)
        self.in_box.configure(values=[STANDARD] + ins); self.out_box.configure(values=[STANDARD] + outs)
        if self.in_name.get() not in [STANDARD] + ins: self.in_name.set(STANDARD)
        if self.out_name.get() not in [STANDARD] + outs:
            self.out_name.set(self._guess_out(self.in_name.get(), outs))
        if err: self.dev_txt.set(f"⚠ {err}")
        elif rescan:
            self.dev_txt.set(_t(f"{len(ins)} Eingänge, {len(outs)} Ausgänge gefunden")
                             + (_t(" (während Live läuft nicht neu – erst „Trennen / aus“)") if running else ""))
        else:
            self.dev_txt.set("")
        lw = self.lw
        if lw is not None and lw.alive() and getattr(lw, "in_box", None) is not None:
            lw.in_box.configure(values=self.in_box.cget("values")); lw.out_box.configure(values=self.out_box.cget("values"))
            lw.devices = self.devices

    @staticmethod
    def _guess_out(in_name: str, outs) -> str:
        """Passender Ausgang zum Eingang (gleiche Soundkarte, z. B. „Mikrofon (USB Audio CODEC)“ ↔ „Lautsprecher (…)“)."""
        if in_name == STANDARD or not outs: return STANDARD
        if in_name in outs: return in_name
        tk_ = _tokens(in_name)
        best = max(outs, key=lambda o: len(tk_ & _tokens(o)), default=None)
        return best if best is not None and len(tk_ & _tokens(best)) >= 1 else STANDARD

    def _label(self, name: str, inp: bool) -> str:
        """Gerätename -> Beschriftung „i: Name“ wie im Fenster Live-Funk."""
        if not name or name == STANDARD: return "(Standard)"
        for i, n, ci, co, _sr in self.devices:
            if n == name and (ci if inp else co) > 0: return f"{i}: {n}"
        return "(Standard)"

    # ---------------------------------------------------------------- Tempo (3.8)
    def _tempo_changed(self):
        lw = self.lw if self.lw is not None else getattr(self.app, "_live", None)
        if lw is not None and lw.alive() and lw.runner is not None:
            lw.chat._push_options()
            a = self.app
            lw.chat.log(f"Tempo: senden „{a.live_tx_lbl.get()}“ / {a.live_tx_cr.get()}, empfangen „{a.live_rx_lbl.get()}“ / "
                        f"{a.live_rx_cr.get()}.", "sys")

    def game_mic(self):
        """(3.8.5) Tropfen als Mikrofon in Spielen/Discord. Windows: VB-CABLE (virtuelles Kabel) – ist es da, wird
           „Senden an“ darauf gestellt; sonst lädt Tropfen es auf Wunsch vom Hersteller, prüft die Signatur und startet
           den Installer. Linux: virtuelles Mikrofon über PulseAudio/PipeWire. Android/macOS: Hinweis."""
        from tropfen.gui import virtmic
        if self._mic_busy: return
        if self._use_cable(): return
        kind = virtmic.platform_kind()
        if kind == "android":
            messagebox.showinfo("Als Spiel-Mikrofon", "Android erlaubt Apps nicht, anderen Apps ein Mikrofon anzubieten "
                                "(nur mit Root). Am Handy geht das leider nicht – am PC schon.", parent=self.app); return
        if kind == "mac":
            messagebox.showinfo("Als Spiel-Mikrofon", "macOS: ein virtuelles Kabel wie „BlackHole“ installieren und hier "
                                "bei „Senden an“ wählen; im Spiel als Mikrofon „BlackHole“.", parent=self.app); return
        if kind == "linux":
            q = ("Ein virtuelles Mikrofon über PulseAudio/PipeWire anlegen?\n\nTropfen sendet dann in den Ausgang "
                 f"„{virtmic.LINUX_SINK}“; im Spiel/Discord als Mikrofon „{virtmic.LINUX_SOURCE}“ wählen. Kein Treiber nötig; "
                 "gilt bis zum Neustart des Tonsystems.")
        else:
            q = ("Damit Spiele und Discord Tropfen als Mikrofon sehen, braucht Windows einen Audiotreiber – ein virtuelles "
                 "Kabel. Tropfen installiert dafür VB-CABLE:\n\n"
                 "1. lädt das Paket direkt vom Hersteller (vb-audio.com, ≈ 1,3 MB),\n"
                 "2. prüft die digitale Signatur (nur echt von VB-Audio wird gestartet),\n"
                 "3. startet den Installer – Windows fragt nach Administratorrechten (Ja), im Installer „Install Driver“.\n\n"
                 "Danach sucht Tropfen das Kabel selbst und stellt „Senden an“ darauf (manchmal erst nach einem "
                 f"Neustart des PCs).\n\n{virtmic.DONATION}\n\nJetzt installieren?")
        if not messagebox.askyesno("Als Spiel-Mikrofon", q, parent=self.app): return
        self._mic_busy = True
        self.game_btn.configure(state="disabled")
        box = {}

        def done(text, err):
            box["r"] = (text, err)

        def status(t):
            box["s"] = t
        virtmic.start_install(virtmic.default_work_dir(), done, status, kind)

        def poll():
            if "s" in box: self.last_txt.set(box.pop("s"))
            if "r" not in box:
                self.app.after(200, poll); return
            text, err = box["r"]
            self._mic_busy = False
            self.game_btn.configure(state="normal")
            if err is not None:
                self.last_txt.set(f"⚠ Spiel-Mikrofon: {err}")
                if kind == "windows" and messagebox.askyesno(
                        "Als Spiel-Mikrofon", f"{err}\n\nStattdessen die Herstellerseite öffnen und VB-CABLE von Hand "
                        "installieren (entpacken, Setup als Administrator starten, „Install Driver“)?", parent=self.app):
                    import webbrowser
                    try: webbrowser.open(virtmic.VENDOR_PAGE)
                    except Exception: pass
                    self._wait_cable(0)
                return
            if kind == "linux":
                os.environ["PULSE_SINK"] = virtmic.LINUX_SINK       # PortAudio „Standard“ -> virtueller Ausgang
                self.out_name.set(STANDARD)
                self.last_txt.set(f"✓ {text} Im Spiel/Discord als Mikrofon „{virtmic.LINUX_SOURCE}“ wählen.")
                return
            self.last_txt.set(f"Installer gestartet ({text}). Im Installer „Install Driver“ – Tropfen sucht das Kabel "
                              "danach selbst (bis 5 Minuten).")
            self._wait_cable(0)
        self.app.after(200, poll)

    def _use_cable(self) -> bool:
        self.refresh(rescan=True)
        out, inp = cable_devices(self.devices)
        if not out: return False
        self.out_name.set(out)
        self.last_txt.set(f"✓ Spiel-Mikrofon: Tropfen sendet an „{out}“. Im Spiel/Discord als Mikrofon "
                          f"„{inp or 'CABLE Output'}“ wählen, Rauschunterdrückung/Echo-Unterdrückung/automatische Lautstärke "
                          "aus, „immer senden“ statt Sprachaktivierung.")
        return True

    def _wait_cable(self, n: int):
        """Nach dem Installer: alle 5 s nach dem Kabel suchen (nur solange Live aus ist – PortAudio-Neustart)."""
        running = self.lw is not None and self.lw.alive() and self.lw.runner is not None
        if not running and self._use_cable(): return
        if n >= 60:
            self.last_txt.set("Kabel noch nicht gefunden – den PC neu starten, dann „Als Spiel-Mikrofon…“ nochmal.")
            return
        self.app.after(5000, lambda: self._wait_cable(n + 1))

    # ---------------------------------------------------------------- Live-Fenster im Hintergrund
    def _ensure(self):
        lw = self.app._live
        if lw is None or not lw.alive():
            from tropfen.gui.live_window import LiveWindow
            lw = self.app._live = LiveWindow(self.app)
            try: lw.win.withdraw()
            except Exception: pass
        lw.quick = True
        if not getattr(lw, "_quick_hooked", False):
            lw._quick_hooked = True
            orig = lw.chat.event

            def event(kind, d, _orig=orig):
                done = _orig(kind, d)
                try: self._event(kind, d)
                except Exception: pass
                return done
            lw.chat.event = event
            orig_ev = lw._event

            def lw_event(kind, d, _orig=orig_ev):
                _orig(kind, d)
                try: self._live_event(kind, d)
                except Exception: pass
            lw._event = lw_event
            lw.on_link_state = lambda st: self.update()
        self.lw = lw
        return lw

    def _apply(self, lw, connect=False):
        """Auswahl der Leiste ins Live-Fenster (Ein-/Ausgang); beim Verbinden auch Schlüsseltausch erlauben."""
        self._applying = True
        try:
            if not self.devices: self.refresh()
            lw.refresh_devices()                       # (dieselben Geräte und Variablen wie die Leiste)
            if connect: lw.kex.set(True)
            self.app._config.update({"quick_in": self.in_name.get(), "quick_out": self.out_name.get()})
        finally:
            self._applying = False

    def _start(self, then):
        """Empfang starten (falls aus) und dann then() – ohne zu rufen."""
        if not deps.HAS_NP:
            messagebox.showerror("Live-Funk", deps.NUMPY_HINT, parent=self.app); return
        lw = self._ensure()
        if lw.runner is not None: then(); return
        if lw.starting: return
        self._apply(lw)
        lw.start(then=then)
        self.update()

    # ---------------------------------------------------------------- Bedienung
    def connect(self):
        if not deps.HAS_NP:
            messagebox.showerror("Live-Funk", deps.NUMPY_HINT, parent=self.app); return
        lw = self._ensure()
        if lw.running() and lw.chat.state in BUSY: return
        if not lw.running(): self._apply(lw, connect=True)
        else: lw.kex.set(True)
        self.state_txt.set("startet … (Schlüssel werden vorbereitet)")
        lw.chat.connect()
        self.update()

    def stop(self):
        lw = self.lw
        if lw is None or not lw.alive(): return
        if lw.chat.state in BUSY:
            from tropfen.gui.linkchat import graceful_close
            graceful_close(lw, lw.stop)          # Trenn-Sendung abwarten (geht raus, sobald der Kanal frei ist), dann aus
        else:
            lw.stop()

    def sas_ok(self):
        if self.lw is not None: self.lw.chat.sas_ok()
        self.update()

    def send(self):
        lw = self.lw
        if lw is None or lw.runner is None: return
        text = self.app.input.get("1.0", "end-1c").strip()
        if not text:
            messagebox.showinfo("Live-Funk", "Erst oben ins Eingabefeld schreiben, dann „Senden“.", parent=self.app); return
        if lw.chat.connected():
            if lw.chat.send_text(text):
                kurz = text[:60] + ("…" if len(text) > 60 else "")      # eigener Text: nie übersetzen, nur der Rahmen
                self.app._set_status(_t("Live: gesendet „{0}“ – Bestätigung folgt.").replace("{0}", kurz))
            return
        if lw.chat.state in BUSY: return
        # ohne Verbindung: Live-Funk an alle, die zuhören (verschlüsselt mit dem Schlüsselbund und „Bis Stufe“)
        fix = tempo_fix(self.app.live_tx_lbl.get(), self.app.live_tx_cr.get())
        if lw.send_message(probe=fix == "auto", mode=None if fix == "auto" else fix):
            self.last_txt.set("Live-Funk (ohne Verbindung): die Nachricht geht an alle, die zuhören – wer Live an hat, "
                              "bestätigt.")

    def send_file(self):
        lw = self.lw
        if lw is None or lw.runner is None: return
        if lw.chat.connected(): lw.chat.send_file()
        elif lw.chat.state not in BUSY: lw.send_file()

    def send_voice(self, wav: bytes):
        """(3.9.1) Sprachnachricht von der Sprechtaste: verbunden -> Direktverbindung, sonst Live-Funk an alle."""
        lw = self.lw
        if lw is None or lw.runner is None:
            messagebox.showinfo("Sprachnachricht", "Erst „Live verbinden“ – dann sprechen.", parent=self.app); return
        if lw.chat.send_voice(wav):
            self.last_txt.set("🎙 Sprachnachricht wird gesendet – die Gegenstelle hört sie gleich automatisch.")

    def test(self):
        """Qualitätstest auf Knopfdruck: verbunden -> beide Richtungen neu messen; sonst Live-Funk-Kanaltest (startet Live
           bei Bedarf) – die Gegenstelle mit Live an antwortet automatisch, die Empfehlung wird übernommen."""
        lw = self.lw
        if lw is not None and lw.alive() and lw.chat.connected():
            if lw.chat.request_test():
                self.last_txt.set("Qualitätstest läuft – beide Seiten senden Proben und messen neu …")
                self.app._set_status("Live: Qualitätstest angefordert – beide Seiten senden Proben und passen das Tempo an.")
            return
        if lw is not None and lw.alive() and lw.chat.state in BUSY:
            self.last_txt.set("Qualitätstest: erst wenn die Verbindung steht."); return
        self._start(self._live_test)

    def _live_test(self):
        lw = self.lw
        if lw is None or lw.runner is None: return
        sid = lw.send_test()
        if sid:
            self._pending_test = sid
            self.last_txt.set("Qualitätstest (Live-Funk) gesendet – warte auf die Antwort der Gegenstelle (Live an) …")

    def more(self):
        lw = self._ensure()
        if not lw.running(): self._apply(lw)
        lw.raise_()

    # ---------------------------------------------------------------- Anzeige
    def _event(self, kind, d):
        a = self.app
        if kind == "link_text":
            a.output.insert("end", ("\n" if a.output.get("1.0", "end-1c") else "") + _t("Gegenstelle:") + " " + d["text"])
            a.output.see("end")
            t = d["text"]                                        # Nachricht der Gegenstelle: nie übersetzen
            roh(self.last_txt, _t("Gegenstelle: {0}   (alles in der Ausgabe)").replace("{0}", t[:300] + ("…" if len(t) > 300 else "")))
            a._set_status("Live: Nachricht der Gegenstelle empfangen (steht in der Ausgabe).", "ok")
        elif kind == "link_status":
            self.tempo_txt.set(self.lw.chat.tempo_txt.get() if self.lw is not None else "")
        elif kind == "link_test":
            from tropfen.audio.link import mode_text
            snr = d.get("empfangen_snr") or {}
            s_txt = ", ".join(f"Band P{p}: {v:.0f} dB" for p, v in sorted(snr.items()))
            msg = _t(f"✓ Qualitätstest fertig: ich sende jetzt mit {mode_text(d['senden'])}")
            if d.get("hand"): msg += _t(" (von Hand festgelegt)")
            if s_txt: msg += " · " + _t(f"Signal der Gegenstelle hier: {s_txt}")
            self.last_txt.set(msg + " · " + _t("die Gegenstelle stellt ihr Tempo nach meiner Messung ein."))
        elif kind == "link_datei" and d.get("path"):
            from tropfen.audio.voice import is_voice
            if is_voice(d["path"]):
                roh(self.last_txt, _t("🔊 Sprachnachricht der Gegenstelle – wird abgespielt (gespeichert: {0})").replace("{0}", d["path"]))
            else:
                self.last_txt.set(f"Datei empfangen: {d['path']}")
            a._set_status(f"Live: Datei empfangen – {d['path']}", "ok")
        if kind in ("link_sas", "link"): self.update()

    def _live_event(self, kind, d):
        """Ereignisse von Live-Funk ohne Verbindung (Kanaltest-Antwort, empfangene Nachrichten)."""
        if kind == "steuer" and d.get("typ") == "bericht" and self._pending_test and d.get("sid") == self._pending_test:
            self._pending_test = None
            self.last_txt.set(self.lw.apply_report(d))
        elif kind in ("nachricht", "sitzung"):
            self.last_txt.set("Live-Funk: Nachricht empfangen – entschlüsselt in der Ausgabe (sonst „Decodieren“).")

    def update(self):
        """Anzeige nach dem Zustand der Direktverbindung (bei jedem Zustandswechsel vom Live-Fenster gerufen)."""
        lw = self.lw
        if lw is None or not lw.alive():
            self._show("aus", "aus", None); return
        st = lw.chat.state if lw.running() else "aus"
        self._show(st, lw.chat.state_txt.get(), lw.chat.sas if lw.chat.sas_bund else None)

    def _show(self, st, text, sas):
        key = (st, text, sas)
        if key == self._last: return
        self._last = key
        conn = st == "verbunden"
        on = st in ("frei", "getrennt", "verbunden")             # Live läuft, der Kanal ist bereit
        if sas:
            self.state_txt.set(f"Vergleichscode {sas} – bei beiden gleich? Dann „Code stimmt“ (nur beim ersten Mal).")
            self.sas_btn.pack(side="left", padx=6, after=self.connect_btn)
        else:
            self.sas_btn.pack_forget()
            if st == "aus": self.state_txt.set("aus")
            elif st in ("frei", "getrennt"):
                self.state_txt.set((_t("Nicht verbunden.") + " " if st == "getrennt" else "")
                                   + _t("Live an: „Senden“ funkt an alle, die zuhören (ohne feste Verbindung) – "
                                        "„Live verbinden“ für eine feste Verbindung mit Bestätigung."))
            elif conn: self.state_txt.set("✓ verbunden – oben schreiben und „Senden“; Empfangenes erscheint in der Ausgabe.")
            else: self.state_txt.set(text or st)
        self.connect_btn.configure(state="disabled" if st in BUSY or st == "startet" else "normal")
        self.stop_btn.configure(state="normal" if st != "aus" else "disabled")
        for b in (self.send_btn, self.file_btn): b.configure(state="normal" if on else "disabled")
        self.test_btn.configure(state="disabled" if st in ("startet", "ruft", "antwortet", "verbindet") else "normal")
        if not conn: self.tempo_txt.set("")
        try:
            from tropfen.gui.app import _LEVEL_COLORS
            self.state_lbl.configure(foreground=_LEVEL_COLORS["ok" if conn else "warn" if sas or st in BUSY else ""])
        except Exception:
            pass

    def settings(self) -> dict:
        return {"quick_in": self.in_name.get(), "quick_out": self.out_name.get()}
