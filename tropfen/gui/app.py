"""Anwendungs-Schicht: Tk-Oberfläche."""
import datetime, math, os, re, sys, threading, time
from typing import Optional
from tropfen import deps
from tropfen.deps import NUMPY_HINT
from tropfen.app.jobs import (DEFAULT_EXTRA3, DEFAULT_MASTER1, DEFAULT_MASTER2, DEFAULT_MASTER3, decode_job,
    encode_job, file_plan, load_audio_message, text_plan)
from tropfen.app.ofdm_settings import (DECODER_LABELS, OFDM_DEFAULT, OFDM_LEVEL_LABELS, OFDM_MOD_LABELS,
    OFDM_PROF_LABELS, check_ofdm_settings, ofdm_wav_text)
from tropfen.app.radio import (file_radio_payload, load_recordings, load_summary, message_signals, more_signals,
    save_received_file, test_reply_wav, wav_names)
from tropfen.audio.presets import HAND_STUFEN, hand_text
from tropfen.audio.session import ITYPE_BUNDLE, ITYPE_FILE, ITYPE_RAW, ITYPE_TEXT, SessionCollector
from tropfen.audio.channeltest import report_rec, report_text
from tropfen.core.filecrypt import FILE_EXT, decrypt_file, encrypt_file, peek_file
from tropfen.data import kontakte, tresor
from tropfen.gui import syncdlg, tresordlg
from tropfen.data.config import SCHEMA, load_config, save_config
from tropfen.data.filetypes import detect_file, human_size, typ_text
from tropfen.errors import Cancelled
from tropfen.audio.bfsk import check_audio_encodable, effective_bps, wav_load
from tropfen.audio.bits import clean_bits, to_binary
from tropfen.audio.channeltest import (TEST_PLAN, ofdm_rec_text, ofdm_recommend, ofdm_test_notes,
    ofdm_test_rx, ofdm_test_tx, req_snr)
from tropfen.audio.ofdm import (OFDM_LEVELS_DB, OFDM_MODS, OFDM_MOD_NAMES, OFDM_PROFILE_DEFS, OFDM_RATE_NAMES,
    PTYPE_BUNDLE, PTYPE_RAW, PTYPE_TEXT, SPITZE_NAMES, ofdm_info_text, ofdm_net_bps, ofdm_profile_label)
from tropfen.audio.wavio import read_wav_np, to_wav_bytes
from tropfen.core.backends import CRYPTO_BACKEND, _AES_BACKEND, _HAS_ARGON2, _HAS_SCRYPT, _HAS_X
from tropfen.core.codec import b32_qwertz_encode
from tropfen.core.keys import (EXTRA_PREFIX_FILE, GEN_GROUPS, estimate_bits, generate_secret, generated_bits,
    keyfile_digest, parse_extra, s3_bits, strength_text)
from tropfen.core.s1 import parse_human_date
from tropfen.data.bundle import (bundle_audio_json, bundle_fingerprint, bundle_pruefwert, fingerprint_known, bundle_from_ofdm_payload, bundle_load,
    bundle_make, bundle_to_json, bundle_to_ofdm_wav, bundle_to_wav)
from tropfen.data.fileio import write_private_file
from tropfen.gui.help import HELP_TEXT, reflow as help_reflow
from tropfen import resources
from tropfen.textutil import _de, fmt_level
from tropfen.version import VERSION, stand_text
from tropfen import i18n
from tropfen.i18n import t as _t


try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog
    _HAS_TK = True
except ImportError:          # Kern bleibt ohne GUI benutzbar (Tests, Skripte)
    tk = ttk = filedialog = messagebox = simpledialog = None
    _HAS_TK = False


# =====================================================================================================
# GUI
# =====================================================================================================
_TkBase = tk.Tk if _HAS_TK else object
TEMPO_EIGEN = "eigene Einstellung (Details)"
WAV_CR = ("1/2 (Standard)", "2/3", "3/4", "5/6", "1/3 (am robustesten)")   # Reihenfolge = Rate-Index


def _wav_tempi(ri: int) -> list:
    return [hand_text(k, ri) for k in range(1, len(HAND_STUFEN) + 1)]
_LEVEL_COLORS = {"ok": "#1d6b2a", "warn": "#b35900", "err": "#a00000", "": ""}


class App(_TkBase):
    def __init__(self):
        super().__init__()
        self.title(f"Tropfen {VERSION} — S1 · S2 · S3 · Dateien · BFSK/OFDM-Funk · Live-Funk mit "
                   "Direktverbindung · Schlüsselbund")
        self.geometry("1120x860"); self.minsize(900, 560)
        self._wav_state = None            # {"primary": bits, "cands": [...]} nach WAV-Laden
        self._busy_flag = False
        self._buttons = []
        self._generated = set()           # nur diese Werte hat Tropfen selbst gewürfelt -> exakte Stärkeangabe
        self._job = None                  # laufender Auftrag (Fortschritt, Abbruch)
        self._collector = SessionCollector()   # Funk-Sitzungen: Pakete sammeln über mehrere Ladevorgänge
        self._last_session = None         # (OutSession, Einstellungen) der letzten gesendeten Sitzung -> Nachschub
        self._config = load_config()
        from tropfen.data.autobund import auto_dir
        self._auto_dir = auto_dir()          # (3.6) Ordner des automatischen Schlüsselbunds (= Einstellungsordner)
        self._live = None                 # Fenster Live-Funk (mit Direktverbindung, seit 3.6 ein Fenster)
        self._fp_want = None              # (3.9.7, E4) Prüfwert, dessen Fingerabdruck gerade angezeigt werden soll
        self._fp_job = None; self._fp_busy = False
        self._scrollers = {}              # Fenster -> scrollbarer Canvas (Mausrad)
        self._closing = False             # (3.6) Programmende läuft (Verbindungen werden noch ordentlich getrennt)
        self._busy_hooks = []             # Zusatz-Anzeigen: Knöpfe sperren, solange ein Auftrag läuft
        self._status_hooks = []           # Zusatz-Anzeigen: Farbe der Statuszeile

        # scrollbarer Inhalt (kleine Bildschirme)
        self._canvas = tk.Canvas(self, highlightthickness=0)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y"); self._canvas.pack(side="left", fill="both", expand=True)
        main = ttk.Frame(self._canvas, padding=10)
        win = self._canvas.create_window((0, 0), window=main, anchor="nw")
        main.bind("<Configure>", lambda e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>", lambda e: self._canvas.itemconfigure(win, width=e.width))
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.bind_all("<Button-4>", self._on_wheel)          # Linux/X11
        self.bind_all("<Button-5>", self._on_wheel)

        top = ttk.Frame(main); top.pack(fill="x")
        s1_ok = _HAS_ARGON2 and _HAS_SCRYPT; s2_ok = s1_ok and _HAS_X; s3_ok = s2_ok and _AES_BACKEND is not None
        ready = " ".join(f"S{i} {'✓' if ok else '✗'}" for i, ok in ((1, s1_ok), (2, s2_ok), (3, s3_ok)))
        ttk.Label(top, text=f"Tropfen {VERSION}", font=("Segoe UI", 11, "bold")).pack(side="left", padx=(0, 14))
        ttk.Label(top, text=f"Bereit: {ready}   [{CRYPTO_BACKEND}]")\
            .pack(side="left")
        ttk.Button(top, text="Hilfe / Dokumentation", command=self.show_help).pack(side="right")
        # (3.9) Aussehen & Barrierefreiheit: Hell/Dunkel/System, Schriftgröße (auch Strg +/−/0), hoher Kontrast
        self._ui = {"mode": self._config.get("ui_modus", "system"), "scale": float(self._config.get("ui_scale", 1.0)),
                    "contrast": bool(self._config.get("ui_kontrast", False))}
        modes = {"system": _t("Wie System"), "hell": _t("Hell"), "dunkel": _t("Dunkel")}
        self.ui_mode = tk.StringVar(value=modes[self._ui["mode"]])
        cb = ttk.Combobox(top, textvariable=self.ui_mode, state="readonly", width=11, values=list(modes.values()))
        cb.pack(side="right", padx=4); cb.bind("<<ComboboxSelected>>", lambda e: self._ui_set(mode={v: k for k, v in modes.items()}[self.ui_mode.get()]))
        # (3.9) Sprache: automatisch wie das System, Deutsch, Englisch oder eigene Sprachdatei (gilt nach Neustart)
        langs = i18n.available()
        self._lang_names = {"auto": i18n.t("Sprache: automatisch")} | {c: n for c, n in langs.items()}
        self.ui_lang = tk.StringVar(value=self._lang_names.get(self._config.get("sprache", "auto"), self._lang_names["auto"]))
        lcb = ttk.Combobox(top, textvariable=self.ui_lang, state="readonly", width=16, values=list(self._lang_names.values()))
        lcb.pack(side="right", padx=4); lcb.bind("<<ComboboxSelected>>", lambda e: self._lang_set())
        self.ui_contrast = tk.BooleanVar(value=self._ui["contrast"])
        ttk.Checkbutton(top, text="Kontrast", variable=self.ui_contrast, command=lambda: self._ui_set(contrast=bool(self.ui_contrast.get()))).pack(side="right", padx=4)
        # (3.9.7) Schnellzugriff – immer sichtbar (das Fenster ist länger als der Bildschirm; der Rest kommt beim Scrollen)
        schnell = ttk.Frame(main); schnell.pack(fill="x", pady=(6, 0))
        if self._laufwerke_da(): ttk.Button(schnell, text="Laufwerke verschlüsseln…", command=self.laufwerke_open).pack(side="left")
        if not getattr(tk, "TKWEB", False):                    # Android hat dafür „Teilen → Tropfen“
            ttk.Button(schnell, text="Explorer / Rechtsklick…" if sys.platform.startswith("win") else "Rechtsklick…", command=self.explorer_dialog).pack(side="left", padx=6)
        ttk.Label(schnell, text="Dateien, Ordner, Bild-Versteck und mehr: weiter unten (Mausrad oder Leiste rechts)")\
            .pack(side="left", padx=8)
        ttk.Button(schnell, text="A+", width=3, command=lambda: self._ui_set(scale=min(2.5, round(self._ui["scale"] + 0.1, 2)))).pack(side="right")
        ttk.Button(schnell, text="A−", width=3, command=lambda: self._ui_set(scale=max(0.8, round(self._ui["scale"] - 0.1, 2)))).pack(side="right", padx=(8, 0))

        inl = ttk.Frame(main); inl.pack(fill="x", pady=(6, 0))
        ttk.Label(inl, text="Eingabe (Text/Code ODER Binär 0/1; WAV über „Laden…“):").pack(side="left")
        self.inFormat = tk.StringVar(value="auto")
        for key, lab in [("bin", "Binär"), ("text", "Text"), ("auto", "Auto")]:
            ttk.Radiobutton(inl, text=lab, value=key, variable=self.inFormat).pack(side="right", padx=4)
        ttk.Label(inl, text="Eingabe-Format:").pack(side="right", padx=4)
        self.input = tk.Text(main, height=6, wrap="word", font=("Segoe UI Emoji", 12), undo=True)
        self.input.pack(fill="x", pady=6)
        # (3.8.5) Ton-Dateien: Tempo-Stufe (Band × Modulation) + Fehlerschutz (Coderate, Standard 1/2) – keine Funk-Arten
        ri0 = self._config.get("wav_cr", 0) if self._config.get("wav_cr") in range(len(WAV_CR)) else 0
        self.wav_cr = tk.StringVar(value=WAV_CR[ri0])
        k0 = self._config.get("wav_stufe", 6) if isinstance(self._config.get("wav_stufe"), int) else 6
        self.tempo = tk.StringVar(value=_wav_tempi(ri0)[max(1, min(len(HAND_STUFEN), k0)) - 1])
        from tropfen.gui.quicklive import QuickLive
        self.quick = QuickLive(self, main)                # (3.7) Live-Funk direkt im Hauptfenster, gleich unter der Eingabe
        self.quick.frame.pack(fill="x", pady=(0, 4))

        # ---- Schlüsselbund ----
        kb = ttk.LabelFrame(main, text="Schlüsselbund – Master S1/S2/S3 und Zusatzschlüssel in EINER Datei (.json oder .wav)")
        kb.pack(fill="x", pady=4)
        for txt, cmd in (("Alles neu erzeugen…", self.bundle_generate), ("Schlüsselbund speichern…", self.bundle_save),
                         ("Schlüsselbund laden…", self.bundle_load)):
            b = ttk.Button(kb, text=txt, command=cmd); b.pack(side="left", padx=6, pady=4); self._buttons.append(b)
        self.bundle_extras = tk.BooleanVar(value=True)
        ttk.Checkbutton(kb, text="Kalender & Audio mitspeichern", variable=self.bundle_extras).pack(side="left", padx=10)
        self.fingerprint = tk.StringVar(value="")
        ttk.Label(kb, textvariable=self.fingerprint, font=("Consolas", 10)).pack(side="right", padx=8)
        # (3.8.6) gespeicherte Schlüsselbunde verschiedener Personen – bleiben nach dem Beenden erhalten
        kc = ttk.LabelFrame(main, text="Gespeicherte Schlüsselbunde (Personen) – bleiben erhalten, auch nach dem Beenden")
        kc.pack(fill="x", pady=4)
        kco, kc = kc, ttk.Frame(kc); kc.pack(fill="x")
        ttk.Label(kc, text="Person:").pack(side="left", padx=(6, 4), pady=4)
        self.kontakt = tk.StringVar(value="")
        self.kontakt_box = ttk.Combobox(kc, textvariable=self.kontakt, state="readonly", width=44)
        self.kontakt_box.pack(side="left", padx=4)
        self.kontakt_box.bind("<<ComboboxSelected>>", lambda e: self.kontakt_use())
        for txt, cmd in (("Einsetzen", self.kontakt_use), ("Aktuellen speichern als…", self.kontakt_save),
                         ("Löschen…", self.kontakt_delete), ("⟳ Geräte-Sync…", self.sync_open), ("▦ Einmal-QR…", self.qr_open), ("Erweiterungen…", self.ext_open)):
            ttk.Button(kc, text=txt, command=cmd).pack(side="left", padx=4)
        self.kontakt_txt = tk.StringVar(value="")
        kz = ttk.Frame(kco); kz.pack(fill="x", padx=4, pady=(0, 4))        # (3.9.7) wie sie auf dem Gerät liegen, und der Knopf dazu
        ttk.Button(kz, text="Schützen…", command=self.schutz_open).pack(side="left", padx=4)
        ttk.Label(kz, textvariable=self.kontakt_txt, foreground="#555555").pack(side="left", padx=4)

        # ---- S1 / S2 / S3 ----
        self.master1 = tk.StringVar(value=DEFAULT_MASTER1)
        self.master2 = tk.StringVar(value=DEFAULT_MASTER2)
        self.master3 = tk.StringVar(value=DEFAULT_MASTER3)
        self.extra3 = tk.StringVar(value=DEFAULT_EXTRA3)
        self._strength_lbl = {}
        rows = (
            ("S1 – Verschleierung (intern getrennt: 1a Lexikon · 1b Permutation · 1c Digraph/Kalender · "
             "1d Feistel 10 Runden/Transposition/Maske)", "Master S1:", self.master1, "S1"),
            ("S2 – XChaCha20-Poly1305, eigener Schlüssel pro Nachricht (Argon2id + scrypt + HKDF)",
             "Master S2:", self.master2, "S2"),
            ("S3 – Hochsicherheit: SHAKE256 → XChaCha20-Poly1305 → AES-256 (Argon2id 320 MiB + scrypt, HMAC-SHA-512)",
             "Master S3:", self.master3, "S3"),
        )
        for title, label, var, key in rows:
            fr = ttk.LabelFrame(main, text=title); fr.pack(fill="x", pady=4)
            ttk.Label(fr, text=label, width=14, anchor="e").grid(row=0, column=0, padx=6, pady=4)
            ttk.Entry(fr, textvariable=var, width=60).grid(row=0, column=1, sticky="w")
            ttk.Button(fr, text="Würfeln", command=lambda v=var, k=key: self._roll(v, k)).grid(row=0, column=2, padx=6,
                                                                                            sticky="w")
            lbl = ttk.Label(fr, text=""); lbl.grid(row=0, column=3, sticky="w", padx=6)
            fr.columnconfigure(3, weight=1)                  # übriger Platz gehört dem Hinweis – so steht er in allen drei Kästen gleich
            self._strength_lbl[key] = (lbl, var)
            var.trace_add("write", lambda *a: self._refresh_secrets())
            if key == "S3":                                  # Zusatzschlüssel: frei eintippbar (Text, hex:…, datei:…)
                ttk.Label(fr, text="Zusatzschlüssel:", width=14, anchor="e").grid(row=1, column=0, padx=6, pady=4)
                ttk.Entry(fr, textvariable=self.extra3, width=60).grid(row=1, column=1, sticky="w")
                bx = ttk.Frame(fr); bx.grid(row=1, column=2, columnspan=2, sticky="w")
                ttk.Button(bx, text="Würfeln", command=lambda: self._roll(self.extra3, "S3", "Zusatzschlüssel"))\
                    .pack(side="left", padx=(6, 2))
                ttk.Button(bx, text="Aus Datei…", command=self.extra_from_file).pack(side="left", padx=2)
                ttk.Button(bx, text="Leeren", command=lambda: self.extra3.set("")).pack(side="left", padx=2)
                self.extra_lbl = ttk.Label(bx, text=""); self.extra_lbl.pack(side="left", padx=6)
                self.extra3.trace_add("write", lambda *a: self._refresh_secrets())

        sel = ttk.Frame(main); sel.pack(fill="x", pady=4)
        ttk.Label(sel, text="Bis Stufe:").pack(side="left")
        self.until = tk.IntVar(value=3)                  # (3.8.5) Standard: S3
        ttk.Combobox(sel, textvariable=self.until, values=[1, 2, 3], state="readonly", width=4).pack(side="left", padx=6)
        self.until_note = tk.StringVar(value="")
        ttk.Label(sel, textvariable=self.until_note).pack(side="left", padx=10)

        calf = ttk.LabelFrame(main, text="Kalender (wirkt auf S1)")
        calf.pack(fill="x", pady=4)
        self.cal_active = tk.BooleanVar(value=False)
        ttk.Checkbutton(calf, text="Aktiv", variable=self.cal_active).pack(side="left", padx=6)
        ttk.Label(calf, text="Datum (YYYY-MM-DD oder DD.MM.YYYY; leer = heute beim Encodieren; beim Decodieren Pflicht):")\
            .pack(side="left", padx=6)
        self.cal_human = tk.StringVar(value="")
        ttk.Entry(calf, textvariable=self.cal_human, width=20).pack(side="left")

        df = ttk.LabelFrame(main, text="Dateien – jede Größe und Art (Video wie AV1/MKV, Bilder, PDF, Archive …), "
                                       "verschlüsselt wie Nachrichten: S1 → S2 → S3 („Bis Stufe“ 2: S1 → S2)")
        df.pack(fill="x", pady=4)
        dfo, df = df, ttk.Frame(df); df.pack(fill="x")        # Knöpfe in einer Zeile, Hinweis darunter (passt auch schmal)
        for txt, cmd in (("Datei verschlüsseln…", self.file_encrypt), ("Ordner verschlüsseln…", self.folder_encrypt),
                         ("Datei entschlüsseln…", self.file_decrypt), ("Im Bild verstecken…", self.file_stego),
                         ("Datei per Funk (OFDM-WAV)…", self.file_radio)):
            b = ttk.Button(df, text=txt, command=cmd); b.pack(side="left", padx=6, pady=4); self._buttons.append(b)
        if sys.platform.startswith("win"):
            b = ttk.Button(df, text="Explorer / Rechtsklick…", command=self.explorer_dialog); b.pack(side="left", padx=6, pady=4)
        self.file_info = tk.StringVar(value="Ergebnis: Datei „name.ext.trpf“ – Name, Größe und Datum sind mitverschlüsselt. "
                                            "Tipp: Dateien/Ordner einfach aufs Fenster ziehen.")
        # (3.9, Punkt 62c) Ergebnis herausziehen bzw. im Ordner zeigen
        self.result_path = None
        self.result_btn = ttk.Button(df, text="Ergebnis zeigen", command=self.result_show, state="disabled")
        self.result_btn.pack(side="left", padx=6, pady=4)
        from tropfen.gui import winshell as _ws
        _ws.enable_drag_out(self.result_btn, lambda: self.result_path)
        ttk.Label(dfo, textvariable=self.file_info, wraplength=1100, justify="left").pack(anchor="w", padx=8, pady=(0, 4))

        # (3.9.7) ganze Laufwerke verschlüsseln – wie BitLocker, auch über oder unter BitLocker
        lwf = ttk.LabelFrame(main, text="Laufwerke – ganze Festplatten, USB-Sticks oder Container verschlüsseln (wie BitLocker)")
        lwf.pack(fill="x", pady=4)
        if self._laufwerke_da():                              # sonst (Handy, macOS) kein Knopf, der nur eine Meldung zeigen könnte
            b = ttk.Button(lwf, text="Laufwerke verschlüsseln…", command=self.laufwerke_open)
            b.pack(side="left", padx=6, pady=4); self._buttons.append(b)
        ttk.Label(lwf, wraplength=900, justify="left", text="Jeder Sektor geht durch S1 → S2 → S3, Daten bleiben erhalten, läuft im "
                  "Hintergrund. Auch zusammen mit BitLocker: Tropfen darüber (Container auf BitLocker-Laufwerk) oder darunter "
                  "(BitLocker auf dem Tropfen-Laufwerk)." if sys.platform.startswith("win") else
                  "Container und einzelne Ordner, jeder Sektor geht durch S1 → S2 → S3. Entsperrt sind sie ein ganz normales "
                  "Laufwerk – am PC mit Linux oder Windows." if self._laufwerke_da() else self._OHNE_LAUFWERKE).pack(side="left", padx=8, pady=4)

        fmt = ttk.LabelFrame(main, text="Ausgabe-Format"); fmt.pack(fill="x", pady=4)
        self.outFormat = tk.StringVar(value="text")
        for key, lab in [("text", "Text/Code"), ("bin", "Binär (0/1)"), ("wav", "Audio WAV")]:
            ttk.Radiobutton(fmt, text=lab, value=key, variable=self.outFormat).pack(side="left", padx=6)

        audio = ttk.LabelFrame(main, text="Ton (WAV und Live-Funk)"); audio.pack(fill="x", pady=4)
        self.audio_mode = tk.StringVar(value="bfsk")
        r0 = ttk.Frame(audio); r0.pack(fill="x", pady=2)
        ttk.Label(r0, text="Verfahren:").pack(side="left", padx=6)
        ttk.Radiobutton(r0, text="OFDM-Funkmodem (schnell, empfohlen)", value="ofdm",
                        variable=self.audio_mode).pack(side="left", padx=4)
        ttk.Radiobutton(r0, text="BFSK (einfach, ~1 kbit/s)", value="bfsk",
                        variable=self.audio_mode).pack(side="left", padx=4)
        if not deps.HAS_NP:
            ttk.Label(r0, text="numpy fehlt – " + NUMPY_HINT.split(":", 1)[1].strip(),
                      foreground=_LEVEL_COLORS["err"]).pack(side="left", padx=8)
        # (3.8.5) Tempo-Stufe + Fehlerschutz – setzt Band, Modulation und Coderate; alles Einzelne unter „Details“
        rp = ttk.Frame(audio); rp.pack(fill="x", pady=2)
        ttk.Label(rp, text="Tempo (Ton-Datei):").pack(side="left", padx=6)
        self.tempo_box = ttk.Combobox(rp, textvariable=self.tempo, values=_wav_tempi(WAV_CR.index(self.wav_cr.get())),
                                      state="readonly", width=34)
        self.tempo_box.pack(side="left", padx=4)
        ttk.Label(rp, text="Fehlerschutz:").pack(side="left", padx=(12, 4))
        ttk.Combobox(rp, textvariable=self.wav_cr, values=list(WAV_CR), state="readonly", width=14).pack(side="left", padx=4)
        self.show_details = tk.BooleanVar(value=bool(self._config.get("ton_details", False)))
        ttk.Checkbutton(rp, text="Details zeigen", variable=self.show_details,
                        command=self._toggle_details).pack(side="right", padx=6)
        self.preset_lbl = ttk.Label(audio, text="", foreground="#555555", wraplength=1040, justify="left")
        self.preset_lbl.pack(anchor="w", padx=12, pady=(0, 2))
        r4 = ttk.Frame(audio); r4.pack(fill="x", pady=2)
        self.live_test_btn = ttk.Button(r4, text="Qualitätstest (live, automatisch)", command=self.quick.test)
        self.live_test_btn.pack(side="left", padx=6)
        ttk.Label(r4, text="misst die Strecke über Live-Funk (die Gegenstelle hat Live an) und stellt das Tempo selbst ein")\
            .pack(side="left", padx=8)
        holder = ttk.Frame(audio); holder.pack(fill="x")
        det = self._details = ttk.Frame(holder)
        rk = ttk.Frame(det); rk.pack(fill="x", pady=2)
        ttk.Label(rk, text="Ohne Live:", width=10).pack(side="left", padx=6)
        for txt, cmd in (("Kanaltest-WAV erzeugen…", self.ofdm_test_save), ("Kanaltest auswerten…", self.ofdm_test_eval)):
            b = ttk.Button(rk, text=txt, command=cmd); b.pack(side="left", padx=6); self._buttons.append(b)
        ttk.Label(rk, text="(Test als Datei abspielen, beim Empfänger aufnehmen und auswerten – Hilfe, Kapitel 13)")\
            .pack(side="left", padx=8)
        r1 = ttk.Frame(det); r1.pack(fill="x", pady=2)
        ttk.Label(r1, text="BFSK:", width=6).pack(side="left", padx=6)
        self.sr, self.bps = tk.StringVar(value="48000"), tk.StringVar(value="1000")
        self.f0, self.f1 = tk.StringVar(value="750"), tk.StringVar(value="2500")
        for label, var in (("sr (beide)", self.sr), ("bps", self.bps), ("f0(0)", self.f0), ("f1(1)", self.f1)):
            frm = ttk.Frame(r1); frm.pack(side="left", padx=6)
            ttk.Label(frm, text=label).pack(anchor="w"); ttk.Entry(frm, textvariable=var, width=9).pack()
        self.auto_fix = tk.BooleanVar(value=True)
        ttk.Checkbutton(r1, text="Automatisch anpassen & Bitfehler korrigieren (WAV-Messung, Varianten, Fehlerkorrektur – alle Stufen)",
                        variable=self.auto_fix).pack(side="left", padx=14)
        r2 = ttk.Frame(det); r2.pack(fill="x", pady=2)
        ttk.Label(r2, text="OFDM:", width=6).pack(side="left", padx=6)
        self.ofdm_prof = tk.StringVar(value=OFDM_PROF_LABELS[OFDM_DEFAULT["pid"]])
        self.ofdm_mod = tk.StringVar(value=OFDM_MOD_LABELS[OFDM_MODS.index(OFDM_DEFAULT["b"])])
        self.ofdm_rate = tk.StringVar(value=OFDM_RATE_NAMES[OFDM_DEFAULT["ri"]])
        self.ofdm_level = tk.StringVar(value=fmt_level(OFDM_DEFAULT["level_db"]))
        self.ofdm_lead = tk.StringVar(value=str(OFDM_DEFAULT["lead_s"]))
        for label, var, vals, w in (("Band (Profil)", self.ofdm_prof, OFDM_PROF_LABELS, 30),
                                    ("Modulation", self.ofdm_mod, OFDM_MOD_LABELS, 22),
                                    ("Coderate", self.ofdm_rate, OFDM_RATE_NAMES, 5),
                                    ("Pegel", self.ofdm_level, OFDM_LEVEL_LABELS, 7)):
            frm = ttk.Frame(r2); frm.pack(side="left", padx=6)
            ttk.Label(frm, text=label).pack(anchor="w")
            ttk.Combobox(frm, textvariable=var, values=vals, state="readonly", width=w).pack()
        frm = ttk.Frame(r2); frm.pack(side="left", padx=6)
        ttk.Label(frm, text="Vorlauf (s)").pack(anchor="w"); ttk.Entry(frm, textvariable=self.ofdm_lead, width=5).pack()
        r3 = ttk.Frame(det); r3.pack(fill="x", pady=1)
        ttk.Label(r3, text="", width=6).pack(side="left", padx=6)
        self.ofdm_rate_lbl = ttk.Label(r3, text=""); self.ofdm_rate_lbl.pack(side="left", padx=6)
        r5 = ttk.Frame(det); r5.pack(fill="x", pady=(2, 4))
        ttk.Label(r5, text="", width=6).pack(side="left", padx=6)
        self.ofdm_decoder = tk.StringVar(value=DECODER_LABELS[OFDM_DEFAULT["decoder"]])
        self.frame_s = tk.StringVar(value=f"{OFDM_DEFAULT['frame_s']:g}")
        self.max_wav_s = tk.StringVar(value=f"{OFDM_DEFAULT['max_wav_s']:g}")
        self.extra_pct = tk.StringVar(value=f"{OFDM_DEFAULT['extra_pct']:g}")
        self.spitze = tk.StringVar(value=SPITZE_NAMES[OFDM_DEFAULT["spitze"]])
        frm = ttk.Frame(r5); frm.pack(side="left", padx=6)
        ttk.Label(frm, text="Spitzenbegrenzung").pack(anchor="w")
        ttk.Combobox(frm, textvariable=self.spitze, values=list(SPITZE_NAMES.values()), state="readonly",
                     width=24).pack()
        frm = ttk.Frame(r5); frm.pack(side="left", padx=6)
        ttk.Label(frm, text="Decoder (Empfang)").pack(anchor="w")
        ttk.Combobox(frm, textvariable=self.ofdm_decoder, values=list(DECODER_LABELS.values()), state="readonly",
                     width=30).pack()
        for label, var, w in (("Rahmenlänge (s)", self.frame_s, 6), ("WAV max. (s, 0 = frei)", self.max_wav_s, 8),
                              ("Zusatzpakete (%)", self.extra_pct, 6)):
            frm = ttk.Frame(r5); frm.pack(side="left", padx=6)
            ttk.Label(frm, text=label).pack(anchor="w"); ttk.Entry(frm, textvariable=var, width=w).pack()
        b = ttk.Button(r5, text="Nachschub-WAV…", command=self.more_wav); b.pack(side="left", padx=6); self._buttons.append(b)
        for var in (self.audio_mode, self.ofdm_prof, self.ofdm_mod, self.ofdm_rate, self.ofdm_level, self.ofdm_lead, self.sr,
                    self.frame_s, self.max_wav_s, self.extra_pct, self.spitze):
            var.trace_add("write", lambda *a: self._ofdm_refresh())
        self._preset_busy = False
        for var in (self.wav_cr, self.tempo): var.trace_add("write", lambda *a: self._apply_preset())

        opts = ttk.Frame(main); opts.pack(fill="x", pady=2)
        self.bitInvert = tk.BooleanVar(value=False)
        self.bitReverse = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="Invertieren (0 und 1 tauschen)", variable=self.bitInvert).pack(side="left", padx=6)
        ttk.Checkbutton(opts, text="Rückwärts (Bits umkehren)", variable=self.bitReverse).pack(side="left", padx=6)

        btns = ttk.Frame(main); btns.pack(fill="x", pady=6)
        for txt, cmd in (("Encodieren", self.on_encode), ("Decodieren", self.on_decode),
                         ("Aus Zwischenablage entschlüsseln", self.paste_decrypt),
                         ("Kopieren Ausgabe", self.copy_out), ("Speichern…", self.save_out),
                         ("Laden… (Text/WAV)", self.load_in)):
            b = ttk.Button(btns, text=txt, command=cmd); b.pack(side="left", padx=6); self._buttons.append(b)

        ttk.Label(main, text="Ausgabe:").pack(anchor="w")
        self.output = tk.Text(main, height=8, wrap="word", font=("Segoe UI Emoji", 12))
        self.output.pack(fill="x", pady=6)
        ttk.Label(main, text="Binärpuffer (nach Bit-Optionen):").pack(anchor="w")
        self.binbuf = tk.Text(main, height=4, wrap="none", font=("Consolas", 10))
        self.binbuf.pack(fill="x")

        self.status = tk.StringVar(value="Bereit.")
        self.status_lbl = ttk.Label(main, textvariable=self.status, wraplength=1040, justify="left")
        self.status_lbl.pack(anchor="w", pady=4)
        pr = ttk.Frame(main); pr.pack(fill="x", pady=(0, 4))
        self.progress = tk.DoubleVar(value=0.0)
        ttk.Progressbar(pr, variable=self.progress, maximum=1.0, length=420).pack(side="left", padx=(0, 8))
        self.progress_txt = tk.StringVar(value="")
        ttk.Label(pr, textvariable=self.progress_txt).pack(side="left")
        self.cancel_btn = ttk.Button(pr, text="Abbrechen", command=self.cancel_job, state="disabled")
        self.cancel_btn.pack(side="right")

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.until.trace_add("write", lambda *a: self._on_until())
        self._apply_config(self._config)
        self.kontakte_refresh(select=self._config.get("bund_name", ""))
        # (3.9.7) gespeicherte Schlüsselbunde entsperren, falls verschlüsselt; danach (3.9) der Geräte-Sync beim Start
        self.after(60, lambda: tresordlg.beim_start(self, self._auto_dir, danach=lambda: self.after(
            1400, lambda: syncdlg.auto_sync(self, self._kontakt_dir()))))
        if not self._config.get("hinweis_gesehen"): self.after(700, self._first_notice)
        from tropfen.gui import theme
        theme.bind_keys(self)
        try: self.bind_class("Toplevel", "<Map>", lambda e: self.after(30, self.apply_theme), add="+")
        except Exception: pass
        self.after(60, self.apply_theme)
        self.after(5000, self.update_check)                 # (3.9.4) Updates: beim Start, dann alle 6 Stunden
        self.after(2500, self._explorer_laufwerke)          # (3.9.7) Laufwerke im Explorer-Rechtsklick
        self.after(200, lambda: setattr(self, "_drop_ok", __import__("tropfen.gui.winshell", fromlist=["x"]).enable_drop(self, self.open_paths)))
        if self.kontakt.get():                              # (3.8.6) zuletzt benutzten Schlüsselbund wieder einsetzen
            self.kontakt_use()
        if "ofdm_pid" not in self._config:                 # (3.8.5) erster Start: OFDM nach „Tempo“ + Fehlerschutz 1/2
            k = self._wav_stufe() or 6
            p_, b_ = HAND_STUFEN[k - 1]
            self._set_ofdm_settings({"pid": p_, "b": b_, "ri": self._wav_ri(), "level_db": 0.0, "lead_s": None})
        self._on_until(); self._refresh_secrets(); self._ofdm_refresh(); self._toggle_details()
        if deps.HAS_NP:                                   # Tabellen für die Kanaltest-Empfehlung vorab (≈ 1 s)
            threading.Thread(target=_warm_up, name="Tropfen-Vorbereitung", daemon=True).start()

    # ---- Anzeige-Helfer ----
    def _on_wheel(self, e):
        w = self.winfo_containing(e.x_root, e.y_root)
        if isinstance(w, tk.Text): return                    # Textfelder scrollen selbst
        canvas = self._canvas
        if w is not None:                                    # (3.6) jedes Fenster scrollt seinen eigenen Inhalt
            try:
                top = w.winfo_toplevel()
                canvas = self._canvas if top is self else self._scrollers.get(str(top))
            except Exception:
                pass
        if canvas is None: return
        up = (getattr(e, "num", None) == 4) or (getattr(e, "delta", 0) > 0)
        canvas.yview_scroll(-1 if up else 1, "units")

    def _on_close(self):
        """Nicht schließen, solange gerechnet oder gespeichert wird (Hintergrund-Threads würden mitten im Schreiben
           beendet). Die Dateien selbst sind durch atomares Schreiben ohnehin geschützt."""
        if self._busy_flag:
            messagebox.showwarning("Bitte warten", "Tropfen rechnet oder speichert gerade. Bitte kurz warten (oder "
                                   "„Abbrechen“) und dann schließen.")
            return
        if self._closing: return
        self._closing = True
        holders = [h for h in (self._live,) if h is not None]
        if not holders:
            self._finish_close(); return
        try: self.withdraw()                              # Fenster verschwinden sofort; getrennt wird im Hintergrund
        except Exception: pass
        left = {"n": len(holders)}

        def one_done():
            left["n"] -= 1
            if left["n"] == 0: self._finish_close()
        for h in holders: h.begin_close(one_done)

    def _finish_close(self):
        self.save_settings()
        try:                                                    # (3.9.4) geprüftes Update still einspielen
            from tropfen.data import update
            if self._config.get("updates", "auto") == "auto" and update.bereit():
                from tropfen.gui.laufwerke import laeuft_schon
                if not laeuft_schon(): update.beim_beenden()    # sonst spielt es das Fenster „Laufwerke“ ein, wenn es zugeht
        except Exception:
            pass
        self.destroy()

    def _until_val(self) -> int:
        v = self.until.get()
        return v if v in (1, 2, 3) else 2

    def _on_until(self):
        self.until_note.set({1: "nur S1 – Verschleierung, KEIN kryptographischer Schutz",
                             2: "S1 + S2 – verschlüsselt mit Master S2",
                             3: "S1 + S2 + S3 – Hochsicherheit, braucht zusätzlich Master S3 und Zusatzschlüssel"}
                            [self._until_val()])

    _DEFAULTS = {"S1": DEFAULT_MASTER1, "S2": DEFAULT_MASTER2, "S3": DEFAULT_MASTER3}

    def _extra_bytes(self) -> Optional[bytes]:
        """Zusatzschlüssel-Bytes aus dem Feld (ValueError bei kaputtem hex:/datei:-Wert)."""
        return parse_extra(self.extra3.get())

    def _refresh_secrets(self):
        try:
            extra = self._extra_bytes(); extra_err = None
        except ValueError as e:
            extra, extra_err = None, str(e)
        gen = self._generated
        for key, (lbl, var) in self._strength_lbl.items():
            if key == "S3" and not extra_err:
                b, known = s3_bits(var.get(), self.extra3.get(), var.get() in gen, self.extra3.get() in gen)
                txt, lvl = strength_text(b)
                if self.extra3.get():
                    txt = txt.replace(" Bit", " Bit (mit Zusatzschlüssel)" if known else
                                      " Bit + Zusatzschlüssel (Stärke nicht schätzbar)", 1)
            else:
                txt, lvl = strength_text(estimate_bits(var.get(), var.get() in gen))
            if var.get() == self._DEFAULTS[key] and (key != "S3" or self.extra3.get() in ("", DEFAULT_EXTRA3)):
                txt, lvl = "Standardwerte – öffentlich bekannt, schützen nicht", "err"
            lbl.configure(text=txt, foreground=_LEVEL_COLORS[lvl])
        if extra_err:
            self.extra_lbl.configure(text="ungültig", foreground=_LEVEL_COLORS["err"])
            self.fingerprint.set(_t("Fingerabdruck: – (Zusatzschlüssel ungültig)"))
            return
        # (3.9.7, E4) kein Kurz-Hash des Zusatzschlüssels mehr anzeigen (wäre ein schneller Prüfwert zum Raten) –
        # verglichen wird alles zusammen über den Fingerabdruck
        self.extra_lbl.configure(text="— keiner —" if extra is None else "gesetzt", foreground="")
        pw = bundle_pruefwert(self.master1.get(), self.master2.get(), self.master3.get(), extra)
        self._fp_show(pw)
        if self._live is not None: self._live.keys_changed(pw)

    def pruefwert(self) -> Optional[str]:
        """Schneller, nur interner Prüfwert des Schlüsselbunds im Fenster (None bei ungültigem Zusatzschlüssel)."""
        try:
            return bundle_pruefwert(self.master1.get(), self.master2.get(), self.master3.get(), self._extra_bytes())
        except ValueError:
            return None

    def _fp_show(self, pw: str):
        """(3.9.7, E4) Fingerabdruck aus der langsamen Ableitung (≈ 0,5–2 s): sofort, wenn schon bekannt – sonst kurz nach
           der letzten Änderung im Hintergrund (immer nur eine Rechnung; danach gilt der neueste Stand)."""
        self._fp_want = pw
        fp = fingerprint_known(pw)
        if fp:
            self.fingerprint.set(_t("Fingerabdruck: ") + fp); return
        self.fingerprint.set(_t("Fingerabdruck: wird berechnet …"))
        if self._fp_job is not None:
            try: self.after_cancel(self._fp_job)
            except Exception: pass
        self._fp_job = self.after(350, self._fp_start)

    def _fp_start(self):
        self._fp_job = None
        if self._fp_busy: return                                 # läuft schon – danach wird der neueste Stand gerechnet
        try:
            m1, m2, m3, extra = self.master1.get(), self.master2.get(), self.master3.get(), self._extra_bytes()
        except ValueError:
            return
        pw = bundle_pruefwert(m1, m2, m3, extra)
        if pw != self._fp_want: return
        box = {}

        def work():
            try: box["fp"] = bundle_fingerprint(m1, m2, m3, extra)
            except Exception as e: box["e"] = e
        th = threading.Thread(target=work, name="Tropfen-Fingerabdruck", daemon=True)
        self._fp_busy = True; th.start()

        def wait():
            if th.is_alive():
                self.after(80, wait); return
            self._fp_busy = False
            if pw == self._fp_want:
                self.fingerprint.set(_t("Fingerabdruck: ") + box["fp"] if "fp" in box
                                     else _t("Fingerabdruck: – ({0})").replace("{0}", str(box.get("e"))))
            elif self._fp_want is not None:
                self._fp_start()                                 # inzwischen geändert: jetzt den neuesten Stand
        self.after(80, wait)

    def fingerprint_wait(self, timeout: float = 60.0) -> str:
        """Für Tests und Skripte: wartet (mit laufender Oberfläche), bis der Fingerabdruck berechnet ist."""
        t0 = time.monotonic()
        while self.fingerprint.get().endswith("…") and time.monotonic() - t0 < timeout:
            self.update(); time.sleep(0.02)
        return self.fingerprint.get()

    def _new_secret(self, key: str) -> str:
        v = generate_secret(GEN_GROUPS[key]); self._generated.add(v)
        return v

    def _roll(self, var, key, what: str = ""):
        var.set(self._new_secret(key))
        self._set_status(f"{what or 'Master ' + key}: neues Zufallsgeheimnis (≈{generated_bits(GEN_GROUPS[key]):.0f} Bit) – "
                         "im Schlüsselbund speichern oder notieren.", "warn")

    def extra_from_file(self):
        fp = filedialog.askopenfilename(title="Datei als Zusatzschlüssel wählen (Inhalt wird gehasht)")
        if not fp: return

        def done(digest, err):                             # große Dateien: Hashen im Hintergrund
            if err is not None: self._fail("Zusatzschlüssel", err); return
            self.extra3.set(EXTRA_PREFIX_FILE + digest.hex())
            self._set_status(f"Zusatzschlüssel aus „{os.path.basename(fp)}“ übernommen (SHA-512 der Datei).", "ok")
        self._run_bg(f"Hashe {os.path.basename(fp)} …", lambda: keyfile_digest(fp), done)

    def _set_status(self, msg: str, level: str = ""):
        self.status.set(_t(msg))
        self.status_lbl.configure(foreground=_LEVEL_COLORS.get(level, ""))
        for h in self._status_hooks: h(level)

    def _set_text(self, widget, s: str):
        widget.delete("1.0", "end"); widget.insert("1.0", s)

    def _num(self, var, name: str, typ):
        try:
            return typ(str(var.get()).strip().replace(",", "."))
        except ValueError:
            raise ValueError(f"Audio: „{name}“ ist keine gültige Zahl.") from None

    def _audio(self) -> dict:
        return {"sr": self._num(self.sr, "sr", int), "bps": self._num(self.bps, "bps", int),
                "f0": self._num(self.f0, "f0", float), "f1": self._num(self.f1, "f1", float)}

    def _ofdm_settings(self) -> dict:
        try:
            pid = OFDM_PROF_LABELS.index(self.ofdm_prof.get())
            b = OFDM_MODS[OFDM_MOD_LABELS.index(self.ofdm_mod.get())]
            ri = OFDM_RATE_NAMES.index(self.ofdm_rate.get())
            lvl = float(OFDM_LEVELS_DB[OFDM_LEVEL_LABELS.index(self.ofdm_level.get())])
        except ValueError:
            raise ValueError("OFDM: Band, Modulation, Coderate oder Pegel ungültig.") from None
        lead = self._num(self.ofdm_lead, "Vorlauf", float)
        if not (math.isfinite(lead) and 0 <= lead <= 10):
            raise ValueError("OFDM: Vorlauf muss zwischen 0 und 10 Sekunden liegen.")
        dec = next((k for k, v in DECODER_LABELS.items() if v == self.ofdm_decoder.get()), "sp")
        sp = next((k for k, v in SPITZE_NAMES.items() if v == self.spitze.get()), "leistung")
        o = {"pid": pid, "b": b, "ri": ri, "level_db": lvl, "lead_s": lead, "decoder": dec, "spitze": sp,
             "frame_s": self._num(self.frame_s, "Rahmenlänge", float), "max_wav_s": self._num(self.max_wav_s, "WAV max.", float),
             "extra_pct": self._num(self.extra_pct, "Zusatzpakete", float)}
        from tropfen.app.radio import radio_opts
        radio_opts(o)
        return o

    def _decoder(self) -> str:
        return next((k for k, v in DECODER_LABELS.items() if v == self.ofdm_decoder.get()), "sp")

    def _set_ofdm_settings(self, o: dict):
        """Setzt die Auswahlfelder (Pegel: nächster angebotener Wert; lead_s None = Vorlauf unverändert lassen)."""
        self.ofdm_prof.set(OFDM_PROF_LABELS[o["pid"]])
        self.ofdm_mod.set(OFDM_MOD_LABELS[OFDM_MODS.index(o["b"])])
        self.ofdm_rate.set(OFDM_RATE_NAMES[o["ri"]])
        self.ofdm_level.set(OFDM_LEVEL_LABELS[min(range(len(OFDM_LEVELS_DB)), key=lambda i: abs(OFDM_LEVELS_DB[i] - o["level_db"]))])
        if o.get("lead_s") is not None: self.ofdm_lead.set(f"{o['lead_s']:g}")
        if o.get("spitze") in SPITZE_NAMES: self.spitze.set(SPITZE_NAMES[o["spitze"]])

    def _ofdm_refresh(self):
        """Live-Anzeige der Netto-Bitrate und der nötigen SNR (inkl. 2 dB Reserve) für die OFDM-Auswahl."""
        try:
            o = self._ofdm_settings()
            kb = ofdm_net_bps(o["pid"], o["b"], o["ri"]) / 1000
            txt = _t(f"≈ {_de(kb)} kbit/s netto · braucht ≈ {_de(req_snr(o['b'], o['ri'], o['spitze']) + 2, 0)} dB SNR je Träger")
            if o["pid"] == 2: txt += _t(" · nur mit ≥ 5 kHz NF-Bandbreite (Datenbuchse/Kabel)")
            lvl = ""
        except ValueError as e:
            txt, lvl = _t(str(e)), "err"
        if not deps.HAS_NP:
            txt, lvl = txt + _t(" · numpy fehlt"), "err"
        self.ofdm_rate_lbl.configure(text=txt, foreground=_LEVEL_COLORS[lvl])
        if hasattr(self, "preset_lbl"): self._preset_show(txt, lvl)

    # ---- (3.8.5) Tempo-Stufe + Fehlerschutz statt Einzelwerten ----
    def _wav_ri(self) -> int:
        v = self.wav_cr.get()
        return WAV_CR.index(v) if v in WAV_CR else 0

    def _wav_stufe(self):
        t = self.tempo.get()
        if not t.startswith("Stufe "): return None
        try:
            k = int(t.split(":", 1)[0].split()[1])
        except (ValueError, IndexError):
            return None
        return k if 1 <= k <= len(HAND_STUFEN) else None

    def _apply_preset(self):
        """Tempo-Stufe/Fehlerschutz gewählt: Band, Modulation und Coderate setzen (Pegel und Vorlauf bleiben)."""
        if self._preset_busy: return
        ri = self._wav_ri()
        self._preset_busy = True
        try:
            vals = _wav_tempi(ri)
            self.tempo_box.configure(values=vals)
            k = self._wav_stufe()
            if k is not None and self.tempo.get() != vals[k - 1]: self.tempo.set(vals[k - 1])
        finally:
            self._preset_busy = False
        if k is None:                                      # eigene Einstellung: nur den Fehlerschutz übernehmen
            cur = self._ofdm_settings_loose()
            if cur and cur.get("ri") != ri:
                self._preset_busy = True
                try: self.ofdm_rate.set(OFDM_RATE_NAMES[ri])
                finally: self._preset_busy = False
            self._ofdm_refresh(); return
        p, b = HAND_STUFEN[k - 1]
        self._preset_busy = True
        try:
            cur = self._ofdm_settings_loose()
            self._set_ofdm_settings({"pid": p, "b": b, "ri": ri, "level_db": cur.get("level_db", 0.0), "lead_s": None})
            self.audio_mode.set("ofdm")
        finally:
            self._preset_busy = False
        self._ofdm_refresh()

    def _ofdm_settings_loose(self) -> dict:
        try: return self._ofdm_settings()
        except ValueError: return {}

    def _preset_show(self, rate_txt: str, lvl: str):
        """Zeigt, was Tempo/Fehlerschutz bedeuten; wurden die Einzelwerte von Hand geändert, passt die Auswahl sich an."""
        if self._preset_busy: return
        if self.audio_mode.get() != "ofdm":
            self.preset_lbl.configure(text="BFSK: feste Einstellungen unter „Details“ („Tempo“ und „Fehlerschutz“ gelten für "
                                           "OFDM).", foreground=""); return
        o = self._ofdm_settings_loose()
        key = (o.get("pid"), o.get("b"))
        ri = o.get("ri", 0)
        k = HAND_STUFEN.index(key) + 1 if key in HAND_STUFEN else None
        self._preset_busy = True
        try:
            if ri in range(len(WAV_CR)): self.wav_cr.set(WAV_CR[ri])
            vals = _wav_tempi(ri if ri in range(len(WAV_CR)) else 0)
            self.tempo_box.configure(values=vals)
            self.tempo.set(vals[k - 1] if k else TEMPO_EIGEN)
        finally:
            self._preset_busy = False
        band = {0: "schmal (≈ 400–2900 Hz: Mikrofon/Lautsprecher, Funkgerät)", 1: "sehr schmal (am robustesten)",
                2: "breit (≈ 400–4750 Hz: Kabel, PC, gute Lautsprecher)"}.get(o.get("pid"), "")
        if k:
            txt = f"Band {band} · {rate_txt}"
        else:
            txt = f"Eigene Einstellung (unter „Details“) – {rate_txt}"
        self.preset_lbl.configure(text=txt, foreground=_LEVEL_COLORS[lvl])

    def _toggle_details(self):
        if self.show_details.get(): self._details.pack(fill="x")
        else: self._details.pack_forget()

    def _collect(self, encode: bool) -> dict:
        """Liest ALLE Eingaben im GUI-Thread (der Hintergrund-Thread fasst Tk nicht an)."""
        cal_active = self.cal_active.get()
        if cal_active and encode and not self.cal_human.get().strip():
            self.cal_human.set(datetime.date.today().strftime("%Y-%m-%d"))
        cal_ts = parse_human_date(self.cal_human.get()) if cal_active else None
        if cal_active and cal_ts is None:
            raise ValueError("Kalender ist aktiv: bitte dasselbe Datum eintragen, das beim Encodieren benutzt wurde.")
        p = {"raw": self.input.get("1.0", "end-1c"), "in_fmt": self.inFormat.get(), "until": self._until_val(),
             "master1": self.master1.get(), "master2": self.master2.get(),
             "master3": self.master3.get(), "extra3": self._extra_bytes(),
             "cal_active": cal_active, "cal_ts": cal_ts,
             "inv": self.bitInvert.get(), "rev": self.bitReverse.get(),
             "out_fmt": self.outFormat.get(), "auto_fix": self.auto_fix.get(), **self._audio(),
             "audio_mode": self.audio_mode.get()}
        if encode and p["out_fmt"] == "wav":
            if p["audio_mode"] == "ofdm":
                p["ofdm"] = self._ofdm_settings(); check_ofdm_settings(p["sr"], p["ofdm"])
            else:
                check_audio_encodable(p["sr"], p["bps"], p["f0"], p["f1"])
        st = self._wav_state
        use = bool(st and not encode and st["primary"] == clean_bits(p["raw"]))
        p["wav_cands"] = st["cands"] if use else None
        p["wav_report"] = st.get("rep") if use else None
        return p

    def _weak_hint(self, p: dict) -> str:
        weak = []
        if p["master1"] == DEFAULT_MASTER1 or estimate_bits(p["master1"]) < 40: weak.append("S1")
        if p["until"] >= 2 and (p["master2"] == DEFAULT_MASTER2 or estimate_bits(p["master2"]) < 40): weak.append("S2")
        if p["until"] == 3 and s3_bits(p["master3"], self.extra3.get())[0] < 40: weak.append("S3")
        elif p["until"] == 3 and p["master3"] == DEFAULT_MASTER3 and self.extra3.get() in ("", DEFAULT_EXTRA3):
            weak.append("S3")
        return "  " + _t(f"Achtung: Schwaches/Standard-Geheimnis bei {', '.join(weak)}.") if weak else ""

    def _run_bg(self, busy_msg: str, work, done, plan=None):
        """work() läuft im Hintergrund (rechnet nur, fasst Tk nie an), done(result, error) danach im GUI-Thread.
           Fortschritt, Restzeit und „Abbrechen“ über resources.Job; ein Abbruch kommt als Cancelled an done()
           und wird hier schon als Status gemeldet (done bekommt dann err=Cancelled und kann es ignorieren)."""
        if self._busy_flag:
            self._set_status("Bitte warten – es läuft noch ein Vorgang (oder „Abbrechen“).", "warn"); return
        self._busy_flag = True
        for b in self._buttons: b.configure(state="disabled")
        for h in self._busy_hooks: h(True)
        self._set_status(busy_msg)
        self.configure(cursor="watch")
        job = self._job = resources.Job(plan, busy_msg)
        self.cancel_btn.configure(state="normal"); self.progress.set(0.0); self.progress_txt.set("")
        box = {}

        def runner():
            try:
                with resources.running(job):
                    box["ok"] = work()
            except Exception as e: box["err"] = e          # wird im GUI-Thread angezeigt, nie verschluckt
        th = threading.Thread(target=runner, daemon=True); th.start()

        def poll():
            f, text, eta, _el = job.snapshot()
            self.progress.set(f)
            self.progress_txt.set(f"{_t(text)}  {_t(resources.fmt_eta(eta))}".strip() if not job.cancelled else _t("Breche ab …"))
            if th.is_alive():
                self.after(100, poll); return
            self._busy_flag = False; self._job = None
            for b in self._buttons: b.configure(state="normal")
            for h in self._busy_hooks: h(False)
            self.cancel_btn.configure(state="disabled"); self.configure(cursor="")
            err = box.get("err")
            self.progress.set(0.0 if err is not None else 1.0); self.progress_txt.set("")
            if isinstance(err, Cancelled):
                self._set_status("Abgebrochen – es wurde nichts gespeichert oder verändert.", "warn"); return
            done(box.get("ok"), err)
        self.after(40, poll)

    def cancel_job(self):
        if self._job is not None:
            self._job.cancel(); self.cancel_btn.configure(state="disabled")
            self._set_status("Breche ab … (der laufende Rechenschritt endet gleich)", "warn")

    # ---- Einstellungen merken (nie Geheimnisse) ----
    def _settings_values(self) -> dict:
        # (3.9.7) Grundlage ist alles, was in self._config steht; die Bedienelemente überschreiben ihre Werte. Vorher wurde nur
        # eine feste Liste übernommen – neue Einstellungen (update_paket, schutz_gefragt) gingen beim Beenden still verloren.
        v = {k: x for k, x in self._config.items() if k in SCHEMA and k != "ansicht" and (k == "s3_standard" or not k.startswith("s_"))}
        v.update(audio_mode=self.audio_mode.get(), auto_fix=self.auto_fix.get(), until=self._until_val(),
                 out_fmt=self.outFormat.get(), decoder=self._decoder(),
                 spitze=next((k for k, x in SPITZE_NAMES.items() if x == self.spitze.get()), "leistung"))
        for k, var, typ in (("sr", self.sr, int), ("bps", self.bps, int), ("f0", self.f0, float), ("f1", self.f1, float)):
            try: v[k] = typ(str(var.get()).replace(",", "."))
            except ValueError: pass
        try:
            o = self._ofdm_settings()
            v.update(ofdm_pid=o["pid"], ofdm_b=o["b"], ofdm_ri=o["ri"], ofdm_level_db=o["level_db"],
                     ofdm_lead_s=o["lead_s"], frame_s=o["frame_s"], max_wav_s=o["max_wav_s"], extra_pct=o["extra_pct"])
        except ValueError:
            pass
        if self._live is not None: v.update(self._live.settings())
        v.update(self.quick.settings())
        k = self._wav_stufe()
        if k is not None: v["wav_stufe"] = k
        v["wav_cr"] = self._wav_ri(); v["ton_details"] = bool(self.show_details.get()); v["s3_standard"] = True
        return v

    def save_settings(self):
        try:
            save_config(self._settings_values())
        except OSError:
            pass                                             # Einstellungen sind Komfort – nie ein Grund zu scheitern

    def _apply_config(self, c: dict):
        for k, var in (("sr", self.sr), ("bps", self.bps), ("f0", self.f0), ("f1", self.f1)):
            if k in c: var.set(f"{c[k]:g}" if isinstance(c[k], float) else str(c[k]))
        if "audio_mode" in c: self.audio_mode.set(c["audio_mode"])
        if "auto_fix" in c: self.auto_fix.set(c["auto_fix"])
        if "until" in c and c.get("s3_standard"): self.until.set(c["until"])     # (3.8.5) einmalig: Standard S3
        if "out_fmt" in c: self.outFormat.set(c["out_fmt"])
        if "decoder" in c: self.ofdm_decoder.set(DECODER_LABELS[c["decoder"]])
        if "spitze" in c: self.spitze.set(SPITZE_NAMES[c["spitze"]])
        # (Grok C-03) jeden OFDM-Wert für sich übernehmen – fehlt einer (alte/fremde Datei), bleiben die anderen erhalten
        felder = (("ofdm_pid", "pid"), ("ofdm_b", "b"), ("ofdm_ri", "ri"), ("ofdm_level_db", "level_db"))
        if any(k in c for k, _ in felder) or "ofdm_lead_s" in c:
            o = {k: OFDM_DEFAULT[k] for _, k in felder}
            try:
                o.update({k: v for k, v in self._ofdm_settings().items() if k in o})
            except ValueError:
                pass
            o.update({k: c[ck] for ck, k in felder if ck in c})
            self._set_ofdm_settings(dict(o, lead_s=c.get("ofdm_lead_s")))
        for k, var in (("frame_s", self.frame_s), ("max_wav_s", self.max_wav_s), ("extra_pct", self.extra_pct)):
            if k in c: var.set(f"{c[k]:g}")

    def _dir(self) -> str:
        d = self._config.get("last_dir", "")
        return d if d and os.path.isdir(d) else ""

    def _remember_dir(self, path: str):
        if path: self._config["last_dir"] = os.path.dirname(os.path.abspath(path))

    def _fail(self, title: str, err: Exception):
        self._set_status(f"{title}: {err}", "err")
        messagebox.showerror(title, str(err))

    # ---- Schlüsselbund ----
    def bundle_generate(self):
        has = (self.master1.get() not in ("", DEFAULT_MASTER1) or self.master2.get() not in ("", DEFAULT_MASTER2)
               or self.master3.get() not in ("", DEFAULT_MASTER3) or self.extra3.get() not in ("", DEFAULT_EXTRA3))
        if has and not messagebox.askyesno("Alles neu erzeugen",
                                           "Master S1, S2, S3 und der Zusatzschlüssel werden ersetzt.\n"
                                           "Nachrichten, die damit verschlüsselt wurden, sind danach nur noch mit dem "
                                           "alten Schlüsselbund lesbar. Fortfahren?"):
            return
        self.master1.set(self._new_secret("S1")); self.master2.set(self._new_secret("S2"))
        self.master3.set(self._new_secret("S3")); self.extra3.set(self._new_secret("S3"))
        self._set_status("Neue Geheimnisse erzeugt (S1/S2 je ≈175 Bit, S3 ≈262 Bit + Zusatzschlüssel ≈262 Bit). "
                         "Jetzt als EINE Datei speichern.", "warn")
        self.bundle_save()

    def bundle_save(self):
        fp = filedialog.asksaveasfilename(title="Schlüsselbund speichern", defaultextension=".json",
                                          filetypes=[("Schlüsselbund (Text)", ".json"), ("Schlüsselbund (Audio)", ".wav"),
                                                     ("Alle Dateien", "*.*")])
        if not fp: return
        is_wav = fp.lower().endswith(".wav")
        use_ofdm = is_wav and self.audio_mode.get() == "ofdm"
        try:
            audio = self._audio()
            try:
                ofdm = self._ofdm_settings()
            except ValueError:
                if use_ofdm: raise
                ofdm = None                                    # BFSK-Nutzer: kaputtes OFDM-Feld nicht speichern
            if use_ofdm: check_ofdm_settings(audio["sr"], ofdm)
            elif is_wav: check_audio_encodable(**audio)
            b = bundle_make(self.master1.get(), self.master2.get(), self.master3.get(), self.extra3.get(),
                            cal_active=self.cal_active.get() if self.bundle_extras.get() else None,
                            cal_date=self.cal_human.get().strip() if self.bundle_extras.get() else "",
                            audio=bundle_audio_json(audio["sr"], audio["bps"], audio["f0"], audio["f1"],
                                                    self.audio_mode.get(), ofdm) if self.bundle_extras.get() else None)
        except ValueError as e:
            self._fail("Schlüsselbund speichern", e); return

        def work():
            if not is_wav: data = bundle_to_json(b).encode("utf-8")
            elif use_ofdm: data = bundle_to_ofdm_wav(b, audio["sr"], ofdm)
            else: data = bundle_to_wav(b, **audio)
            write_private_file(fp, data)
            return len(data), bundle_fingerprint(b["s1_master"], b["s2_master"], b["s3_master"],    # (E4) langsam,
                                                 parse_extra(b["s3_zusatzschluessel"]))             # hier im Hintergrund

        def done(r, err):
            if err is not None: self._fail("Schlüsselbund speichern", err); return
            n, fpr = r
            self._set_status(f"Schlüsselbund gespeichert: {os.path.basename(fp)} ({n // 1024 or 1} KiB) – "
                             f"Fingerabdruck {fpr}. Die Datei ist NICHT verschlüsselt: wer sie hat, kann alles lesen.",
                             "warn")
        self._run_bg("Speichere Schlüsselbund …", work, done)

    def bundle_load(self):
        fp = filedialog.askopenfilename(title="Schlüsselbund laden",
                                        filetypes=[("Schlüsselbund", ".json .wav .txt .trpk"), ("Alle Dateien", "*.*")])
        if not fp: return
        try:
            audio = self._audio()
        except ValueError as e:
            self._fail("Schlüsselbund laden", e); return

        def done(res, err):
            if err is not None: self._fail("Schlüsselbund laden", err); return
            self._apply_bundle(*res)
        self._run_bg("Lade Schlüsselbund …", lambda: bundle_load(fp, audio["bps"], audio["f0"], audio["f1"]), done)

    # ---- (3.8.6) gespeicherte Schlüsselbunde (Personen) ----
    def _kontakt_dir(self):
        return os.path.join(self._auto_dir, kontakte.DIR_NAME)

    def schutz_open(self):
        """(3.9.7) Gespeicherte Schlüsselbunde auf diesem Gerät verschlüsseln, entsperren, Passwort …"""
        try: tresordlg.SchutzDialog(self, self._auto_dir)
        except ValueError as e: self._fail("Gespeicherte Schlüsselbunde", e)

    def _entsperrt(self, danach) -> bool:
        """False = gesperrt: der Entsperren-Dialog ist offen, danach() läuft, sobald entsperrt ist."""
        try: zu = tresor.zustand(self._auto_dir) == "zu"
        except ValueError as e: self._fail("Gespeicherte Schlüsselbunde", e); return False
        if zu: tresordlg.OeffnenDialog(self, self._auto_dir, danach)
        return not zu

    def kontakte_refresh(self, select: str = None):
        items = kontakte.list_all(self._kontakt_dir())
        labels = [kontakte.label(n, fingerprint_known(pw)) for n, pw, _p in items]   # (E4) nur langsame, schon bekannte
        self.kontakt_box.configure(values=labels)
        want = select if select is not None else kontakte.name_from_label(self.kontakt.get())
        match = next((l for l in labels if kontakte.name_from_label(l).casefold() == (want or "").casefold()), "")
        self.kontakt.set(match)
        try: zu = tresor.zustand(self._auto_dir) == "zu"
        except ValueError: zu = True
        kaputt = [] if zu else kontakte.kaputte(self._kontakt_dir())
        schutz = tresordlg.zustand_text(self._auto_dir)
        if zu: self.kontakt_txt.set(schutz)
        elif kaputt:                                       # (3.9.7) nicht still verschwinden lassen
            namen = ", ".join(fn for fn, _g, _n in kaputt[:3]) + (" …" if len(kaputt) > 3 else "")
            self.kontakt_txt.set(f"{len(items)} gespeichert, {len(kaputt)} nicht lesbar: {namen} – Grund: {kaputt[0][1]}")
        else:
            self.kontakt_txt.set(_t(f"{len(items)} gespeichert") + ", " + schutz if items else "noch keine – „Aktuellen speichern als…“")
        return items

    def kontakt_use(self):
        name = kontakte.name_from_label(self.kontakt.get())
        if not name: return
        try:
            d, warn = kontakte.load(name, self._kontakt_dir())
        except (KeyError, ValueError, OSError) as e:
            self._fail("Gespeicherter Schlüsselbund", e if not isinstance(e, KeyError) else ValueError(f"„{name}“ fehlt."))
            self.kontakte_refresh(); return
        if self._apply_bundle(d, warn, f"„{name}“"):
            self._config["bund_name"] = name

    def kontakt_save(self, name: str = None):
        if not self._entsperrt(lambda: self.kontakt_save(name)): return
        if name is None:
            name = simpledialog.askstring("Schlüsselbund speichern", "Name der Person (oder Gruppe), z. B. „Anna“:",
                                          initialvalue=kontakte.name_from_label(self.kontakt.get()) or "")
            if name is None: return
        try:
            name = kontakte.clean_name(name)
            self._extra_bytes()                                  # Zusatzschlüssel gültig?
            if kontakte.exists(name, self._kontakt_dir()) and not messagebox.askyesno(
                    "Schlüsselbund speichern", f"„{name}“ gibt es schon – durch den aktuellen Schlüsselbund ersetzen?"):
                return
            kontakte.save(name, self.master1.get(), self.master2.get(), self.master3.get(), self.extra3.get(),
                          folder=self._kontakt_dir())
        except (ValueError, OSError) as e:
            self._fail("Schlüsselbund speichern", e); return
        self._config["bund_name"] = name
        self.kontakte_refresh(select=name)
        if tresor.zustand(self._auto_dir) == "offen":
            self._set_status(f"Schlüsselbund „{name}“ gespeichert ({self.fingerprint.get()}) – verschlüsselt, bleibt auch nach dem Beenden.", "ok")
        else:
            self._set_status(f"Schlüsselbund „{name}“ gespeichert ({self.fingerprint.get()}) – bleibt auch nach dem Beenden. "
                             "Die Datei ist NICHT verschlüsselt.", "ok")
        syncdlg.auto_sync(self, self._kontakt_dir())
        # (3.9.7) einmal anbieten – nur, wo es ohne Eintippen geht (Benutzerkonto)
        if tresor.zustand(self._auto_dir) == "aus" and not self._config.get("schutz_gefragt") and tresor.konto_dienst():
            self._config["schutz_gefragt"] = True
            if messagebox.askyesno("Schlüsselbunde schützen", "Deine gespeicherten Schlüsselbunde liegen im Moment lesbar auf diesem "
                                   "Gerät. Soll Tropfen sie verschlüsseln? (Lässt sich jederzeit unter „Schützen…“ ändern.)"):
                self.schutz_open()

    def kontakt_delete(self):
        name = kontakte.name_from_label(self.kontakt.get())
        if not name: return
        if not messagebox.askyesno("Schlüsselbund löschen", f"„{name}“ endgültig löschen?\nNachrichten, die damit "
                                   "verschlüsselt wurden, sind danach nur noch mit einer Kopie des Schlüsselbunds lesbar."):
            return
        try:
            kontakte.delete(name, self._kontakt_dir())
        except (ValueError, OSError) as e:
            self._fail("Schlüsselbund löschen", e); return
        if self._config.get("bund_name") == name: self._config.pop("bund_name", None)
        self.kontakte_refresh(select="")
        self._set_status(f"Schlüsselbund „{name}“ gelöscht.", "ok")
        syncdlg.auto_sync(self, self._kontakt_dir())

    def _result(self, path):
        """(3.9) Letztes Ergebnis merken: Knopf „Ergebnis zeigen“ (Klick = im Ordner zeigen, Ziehen = Datei herausziehen)."""
        self.result_path = path if path and os.path.exists(path) else None
        try: self.result_btn.configure(state="normal" if self.result_path else "disabled")
        except Exception: pass

    def result_show(self):
        from tropfen.gui import winshell
        if self.result_path: winshell.reveal(self.result_path)

    def qr_open(self):
        """(3.9) Einmal-QR: Schlüsselbund als QR zeigen bzw. QR-Link übernehmen."""
        from tropfen.gui import qrdlg
        qrdlg.open_dialog(self)

    def receive_shared(self, text: str, files):
        """(3.9) Geteilt aus einer anderen App (Android) bzw. eingefügt: Text → Eingabe (Tropfen-Code → gleich
           entschlüsseln), Dateien → wie Drag & Drop."""
        if text and _qr_link(text):
            from tropfen.gui import qrdlg
            qrdlg.import_text(self, text.strip()); text = ""
        if text:
            self.input.delete("1.0", "end"); self.input.insert("1.0", text)
            if _looks_like_code(text): self.on_decode()
            else: self._set_status("Geteilter Text steht in der Eingabe – „Encodieren“ verschlüsselt ihn.", "ok")
        if files: self.open_paths(files)

    def paste_decrypt(self):
        """(3.9) Entschlüsseln aus der Zwischenablage (ein Klick)."""
        try:
            t = self.clipboard_get()
        except Exception:
            t = ""
        if not t.strip():
            self._set_status("Zwischenablage ist leer.", "warn"); return
        if _qr_link(t):                                            # (3.9) Einmal-QR-Link aus der Handy-Kamera
            from tropfen.gui import qrdlg
            qrdlg.import_text(self, t.strip()); return
        self.input.delete("1.0", "end"); self.input.insert("1.0", t); self.on_decode()

    def open_paths(self, paths, verb: str = "--oeffnen"):
        """(3.9) Pfade aus Explorer, „Senden an“ oder Drag & Drop: .trpf → entschlüsseln, Ordner → Ordner verschlüsseln,
           sonst Datei verschlüsseln. Mehrere Pfade nacheinander (nach jedem Auftrag der nächste)."""
        paths = [p for p in (paths or []) if p and os.path.exists(p)]
        if not paths: return
        p, rest = paths[0], paths[1:]
        try: self.deiconify(); self.lift(); self.focus_force()
        except Exception: pass
        if os.path.isdir(p): self.folder_encrypt(p)
        elif p.lower().endswith(FILE_EXT) and verb != "--verschluesseln": self.file_decrypt(p)
        else: self.file_encrypt(p)
        if rest:
            def nxt():
                if self._busy_flag: self.after(500, nxt)
                else: self.open_paths(rest, verb)
            self.after(800, nxt)

    _OHNE_LAUFWERKE = ("Verschlüsselte Laufwerke gibt es am PC mit Windows und Linux. Handys und macOS lassen Programme keine eigenen "
                       "Laufwerke einbinden. Einzelne Dateien und Ordner verschlüsselt Tropfen überall – mit den Knöpfen im Kasten „Dateien“.")

    @staticmethod
    def _laufwerke_da() -> bool:
        """Nur Windows und Linux am PC (wie laufwerk/linux.py LINUX) – Android meldet sich auch als „linux“."""
        return sys.platform.startswith("win") or (sys.platform == "linux" and not hasattr(sys, "getandroidapilevel") and "ANDROID_ROOT" not in os.environ)

    def laufwerke_open(self):
        """(3.9.7) Fenster „Laufwerke verschlüsseln“ – eigener Prozess mit Administratorrechten (wie BitLocker)."""
        from tropfen.laufwerk import windows as lw_win
        if sys.platform.startswith("win"):
            if not lw_win.als_admin_starten(["laufwerke"]):
                messagebox.showerror("Laufwerke", "Ohne Administratorrechte geht es nicht (Windows hat abgelehnt).")
            return
        from tropfen.laufwerk import linux as lw_lin
        if not lw_lin.LINUX:
            messagebox.showinfo("Laufwerke", self._OHNE_LAUFWERKE)
        elif lw_lin.geht() or lw_win.ist_admin():                      # (3.9.7) Linux: per Klick, das System fragt beim Einbinden nach dem Passwort
            import subprocess
            from tropfen.gui import posixshell                         # AppImage: eigenes Exemplar – es überlebt, wenn dieses Fenster zugeht
            subprocess.Popen(posixshell.launch_command() + ["laufwerke"], start_new_session=True, env=lw_lin.umgebung(PYINSTALLER_RESET_ENVIRONMENT="1"))
        else:
            messagebox.showinfo("Laufwerke", "Zum Einbinden muss Linux nach dem Passwort fragen können. Dafür fehlt hier „pkexec“ "
                                "(Paket „polkit“, „policykit-1“ oder „pkexec“).\n\nOhne pkexec geht es im Terminal:\n\n"
                                "sudo python3 -m tropfen laufwerke")

    def _explorer_laufwerke(self):
        """(3.9.7) Windows: Laufwerke direkt im Explorer verschlüsseln/sperren (Rechtsklick auf ein Laufwerk →
           „Tropfen“) und .tlw-Container per Doppelklick – einmal eintragen (nur für diesen Benutzer, ohne
           Adminrechte), bei Sprachwechsel neu beschriftet. Aus: Einstellung „explorer_laufwerke“: false.
           Linux und macOS: Dateien und Ordner im Dateimanager (posixshell.py), Einstellung „explorer_dateien“."""
        if not sys.platform.startswith("win"):
            if getattr(tk, "TKWEB", False) or os.environ.get("TROPFEN_CONFIG"): return      # Handy; eigener Ort (Tests, tragbar): nichts eintragen
            try:
                from tropfen.gui import posixshell
                if self._config.get("explorer_dateien", True) is not False and not posixshell.files_installed(): posixshell.install_files()
            except Exception: pass                                # nie den Start stören
            return
        try:
            from tropfen.gui import winshell
            cmd = winshell.launch_command()
            if self._config.get("explorer_laufwerke", True) is not False and not winshell.drives_installed(i18n.LANG, cmd):
                winshell.install_drives(cmd)
            if self._config.get("explorer_dateien", True) is not False and not winshell.files_installed(cmd, i18n.LANG):
                winshell.install_files(cmd)              # Dateien/Ordner: „Mit Tropfen verschlüsseln“ (wie Laufwerke)
        except Exception:
            pass                                                  # nie den Start stören

    def explorer_dialog(self):
        """(3.9.7) Explorer-Rechtsklick einstellen: Dateien/Ordner, Laufwerke und (Windows 11) das ganze Menü."""
        if not sys.platform.startswith("win"): return self._rechtsklick_dialog()
        from tropfen.gui import winshell
        t = tk.Toplevel(self); t.title("Explorer / Rechtsklick"); t.transient(self)
        f = ttk.Frame(t, padding=12); f.pack(fill="both", expand=True)
        v_dat = tk.BooleanVar(value=winshell.files_installed())
        v_lw = tk.BooleanVar(value=winshell.drives_installed())
        v_ganz = tk.BooleanVar(value=winshell.classic_menu_on())
        ttk.Checkbutton(f, variable=v_dat, text="Dateien und Ordner: „Mit Tropfen verschlüsseln“, Doppelklick auf .trpf, "
                        "„Senden an → Tropfen“").pack(anchor="w", pady=2)
        ttk.Checkbutton(f, variable=v_lw, text="Laufwerke: Rechtsklick → „Tropfen“ (verschlüsseln, sperren, verwalten), "
                        "Doppelklick auf .tlw").pack(anchor="w", pady=2)
        if winshell.is_windows11():
            ttk.Checkbutton(f, variable=v_ganz, text="Windows 11: Tropfen direkt im Rechtsklick zeigen (ganzes Menü wie "
                            "Windows 10 statt „Weitere Optionen anzeigen“)").pack(anchor="w", pady=2)
        ttk.Label(f, wraplength=620, justify="left", foreground="#888",
                  text="Nur für diesen Benutzer, ohne Adminrechte, jederzeit wieder aus. Windows 11 zeigt Einträge anderer "
                       "Programme sonst erst unter „Weitere Optionen anzeigen“.").pack(anchor="w", pady=(8, 0))

        def uebernehmen():
            try:
                neu = self.explorer_apply(v_dat.get(), v_lw.get(), v_ganz.get() if winshell.is_windows11() else None)
                t.destroy()
                if neu and messagebox.askyesno("Explorer", "Das Rechtsklick-Menü ändert sich erst nach einem Neustart des "
                                               "Explorers. Jetzt neu starten? (Offene Explorer-Fenster gehen dabei zu.)", parent=self):
                    winshell.restart_explorer()
                self._set_status("Explorer / Rechtsklick: übernommen.", "ok")
            except Exception as e:
                self._fail("Explorer / Rechtsklick", e)
        z = ttk.Frame(f); z.pack(fill="x", pady=(10, 0))
        ttk.Button(z, text="Übernehmen", command=uebernehmen).pack(side="right")
        ttk.Button(z, text="Abbrechen", command=t.destroy).pack(side="right", padx=6)
        return t

    def _rechtsklick_dialog(self):
        """(3.9.7) Linux und macOS: Rechtsklick und Doppelklick im Dateimanager an- und abschalten (posixshell.py)."""
        from tropfen.gui import posixshell as px
        t = tk.Toplevel(self); t.title("Rechtsklick im Dateimanager"); t.transient(self)
        f = ttk.Frame(t, padding=12); f.pack(fill="both", expand=True)
        an = tk.BooleanVar(value=px.files_installed()); da = [n for _k, n in px.dateimanager()]
        ttk.Checkbutton(f, variable=an, text="Rechtsklick auf Dateien und Ordner: „Mit Tropfen verschlüsseln“, Doppelklick auf .trpf").pack(anchor="w", pady=2)
        ttk.Label(f, wraplength=620, justify="left", foreground="#888", text="Der Eintrag steht im Finder unter „Schnellaktionen“ bzw. „Dienste“."
                  if px.MAC else _t(f"Gefunden: {', '.join(da)}.") + " " + _t("In Dateien (GNOME) und Caja steht der Eintrag unter „Skripte“.") if da else
                  "Kein bekannter Dateimanager gefunden (Dolphin, Nemo, Thunar, Dateien/Nautilus, Caja) – der Doppelklick auf .trpf geht trotzdem.").pack(anchor="w", pady=(4, 0))
        ttk.Label(f, wraplength=620, justify="left", foreground="#888", text="Nur für diesen Benutzer, ohne Adminrechte, jederzeit wieder aus.").pack(anchor="w", pady=(4, 0))

        def uebernehmen():
            try:
                if an.get(): px.install_files()
                else: px.uninstall_files()
                self._config["explorer_dateien"] = bool(an.get()); self.save_settings(); t.destroy()
                self._set_status("Rechtsklick im Dateimanager: übernommen. Offene Fenster des Dateimanagers eventuell neu öffnen.", "ok")
            except Exception as e: self._fail("Rechtsklick im Dateimanager", e)
        z = ttk.Frame(f); z.pack(fill="x", pady=(10, 0))
        ttk.Button(z, text="Übernehmen", command=uebernehmen).pack(side="right")
        ttk.Button(z, text="Abbrechen", command=t.destroy).pack(side="right", padx=6)
        return t

    def explorer_apply(self, files: bool, drives: bool, classic=None) -> bool:
        """(3.9.7) Explorer-Rechtsklick übernehmen: Dateien/Ordner und Laufwerke an oder aus, auf Windows 11 auf Wunsch das
           ganze Menü (classic=None: nicht ändern). Die Wahl wird gespeichert. Rückgabe: muss der Explorer neu starten?"""
        from tropfen.gui import winshell
        cmd = winshell.launch_command()
        if files: winshell.install_files(cmd)
        else: winshell.uninstall_files()
        if drives: winshell.install_drives(cmd)
        else: winshell.uninstall_drives()
        self._config["explorer_dateien"], self._config["explorer_laufwerke"] = bool(files), bool(drives)
        self.save_settings()
        if classic is None or not winshell.is_windows11(): return False
        neu = bool(classic) != winshell.classic_menu_on()
        winshell.set_classic_menu(bool(classic))
        return neu

    def update_check(self, force: bool = False):
        """(3.9.4) Immer aktuell: beim Start und dann alle 6 Stunden bei GitHub nachsehen; ein neueres Release im
           Hintergrund laden, gegen SHA256SUMS prüfen und still einspielen (MSI/portabel/Python-Fassung beim Beenden,
           AppImage sofort für den nächsten Start, Android beim nächsten Start). Einstellung „updates“: auto | hinweis | aus."""
        mode = self._config.get("updates", "auto")
        if not force:                                                  # nächste Prüfung in 6 Stunden
            tm = threading.Timer(6 * 3600, lambda: self.after(0, self.update_check)); tm.daemon = True; tm.start()
        if mode == "aus" and not force: return
        from tropfen.data import update
        k = update.kind()
        if k == "android" and not self.__dict__.get("_apk_checked", False):    # beim Start: geladene APK jetzt installieren
            self._apk_checked = True
            apk = update.apk_pending(self._update_dir())
            if apk and mode == "auto":
                try:
                    from tropfen_android import main as am
                    if am.ACT is not None and am.ACT.installApk(apk):
                        self._set_status("Tropfen wird aktualisiert …", "ok"); return
                except Exception:
                    pass
        pend = self.__dict__.get("_pending_update")            # (Pfad, Art, (Nummer, Stand), Prüfsumme) – schon geladen
        d = None if pend else update.bereit()                          # räumt auch auf, was angekommen ist
        if update.wird_eingespielt():                                  # (3.9.7) jetzt gerade – nicht noch einmal laden
            self._set_status("Tropfen wird aktualisiert …", "ok"); return
        if d and mode == "auto":                                       # (3.9.7) beim letzten Mal geladen, noch nicht eingespielt
            self._pending_update = pend = (d["pfad"], d["art"], (d["version"], d["stand"]), d["sha256"])
            self._update_bereit(_t(f"{d['version']} (neuer Stand)") if update.vtuple(d["version"]) == update.vtuple(VERSION) else d["version"])
        st = update.zustand(self._config)
        kennung = lambda info: (info["version"], info.get("stand", 0))      # was schon geladen ist (Nummer + Stand)
        weg = []
        def bg():
            try:
                info, path, verworfen = update.holen(st, k, pend and pend[2], pend[3] if pend and pend[0] and len(pend) > 3 else None,
                                                     laden=mode == "auto", ordner=self._update_dir() if k == "android" else None)
                if verworfen: weg.append(1)
                ext = None
                if mode == "auto" and k != "android":                  # (3.9.6) Browser-Erweiterung im festen Ordner aktuell halten
                    try: ext = update.sync_extension(st.get("rel"), state=st)
                    except Exception: ext = None
                if ext: self._ext_updated = (ext, update.extension_dir())
                res = (info, path, None)
            except Exception as e:
                res = (None, None, e)
            try: self.after(0, lambda: done(*res))
            except Exception: pass
        def done(info, path, err):
            update.zustand_merken(self._config, st)
            if weg: self._pending_update = None
            if err is not None:
                if force or isinstance(err, update.unterschrift.UnterschriftFalsch): self._set_status(f"Update-Prüfung nicht möglich: {err}", "warn")
                return
            ext = self.__dict__.pop("_ext_updated", None)
            if ext and not info:
                self._set_status(f"Browser-Erweiterung {ext[0]} liegt in {ext[1]} – Chrome/Edge übernimmt sie beim nächsten Start.", "ok")
                return
            if not info:
                if force: self._set_status(f"Tropfen {VERSION} ist aktuell (Stand {stand_text()}).", "ok")
                return
            v = _t(f"{info['version']} (neuer Stand)") if info.get("gleich") else info["version"]
            if k == "appimage" and mode == "auto" and update.can_auto() and path is None and info.get("sha256"):
                self._pending_update = (None, k, kennung(info))      # in diesem Lauf nicht noch einmal laden
                self._set_status(f"Tropfen {v} ist installiert – gilt ab dem nächsten Start.", "ok")
            elif path and k == "android":
                self._pending_update = (None, k, kennung(info))
                self._set_status(f"Tropfen {v} ist geladen und geprüft – wird beim nächsten Start installiert.", "ok")
            elif path:
                self._pending_update = (path, k, kennung(info), info["sha256"])
                self._update_bereit(v)
            elif info.get("ohne_unterschrift"):
                self._set_status(f"Tropfen {v} ist da, aber noch nicht unterschrieben – wird nicht von selbst eingespielt: {info['url']}", "warn")
            else:
                self._set_status(f"Neue Version: Tropfen {v} – {info['url']}", "warn")
        threading.Thread(target=bg, daemon=True).start()

    def _update_bereit(self, v: str):
        from tropfen.gui.laufwerke import laeuft_schon
        if laeuft_schon():                                             # (3.9.7) eigenes Programm, benutzt dieselben Dateien
            self._set_status(f"Tropfen {v} ist geladen und geprüft – wird eingespielt, sobald auch das Fenster „Laufwerke“ zu ist.", "ok")
        else:
            self._set_status(f"Tropfen {v} ist geladen und geprüft – wird beim Beenden still eingespielt.", "ok")

    def _update_dir(self) -> str:
        return os.path.join(os.path.expanduser("~"), ".tropfen-updates") if not getattr(tk, "TKWEB", False) \
            else os.path.join(os.path.expanduser("~"), "updates")

    def apply_theme(self):
        from tropfen.gui import theme
        try: theme.apply(self, self._ui["mode"], self._ui["scale"], self._ui["contrast"])
        except Exception: pass

    def _lang_set(self):
        code = next((c for c, n in self._lang_names.items() if n == self.ui_lang.get()), "auto")
        self._config["sprache"] = code
        try: self.save_settings()
        except Exception: pass
        messagebox.showinfo("Sprache", "Die Sprache wechselt beim nächsten Start von Tropfen.\nThe language changes the next time Tropfen starts.\n语言将在下次启动 Tropfen 时更改。\n言語は次に Tropfen を起動したときに変わります。")

    def _ui_set(self, **kw):
        self._ui.update(kw)
        self._config.update(ui_modus=self._ui["mode"], ui_scale=self._ui["scale"], ui_kontrast=self._ui["contrast"])
        self.apply_theme()
        try: self.save_settings()
        except Exception: pass

    def _first_notice(self):
        """(3.9) Einmal beim ersten Start: Standard-Schlüssel, kein Audit, Funk-Regeln, Export."""
        messagebox.showinfo("Tropfen – bitte einmal lesen", (
            "• Die Standard-Schlüssel sind öffentlich (nur Tarnung). Für echte Geheimhaltung einen eigenen Schlüsselbund "
            "anlegen (bei S1/S2/S3 „Würfeln“, dann „Aktuellen speichern als…“) und nur persönlich oder über den Schlüsseltausch weitergeben.\n\n"
            "• Die Verschlüsselung ist gegen Testvektoren geprüft, aber nicht von unabhängiger Seite auditiert. "
            "Tropfen kommt ohne Gewähr (MIT-Lizenz).\n\n"
            "• Funk: Im Amateurfunk sind verschlüsselte Aussendungen verboten; PMR446, Freenet und CB sind je nach Land "
            "eingeschränkt.\n\n"
            "• Weitergabe/Nutzung in anderen Ländern: dort geltende Gesetze zu Verschlüsselung beachten.\n\n"
            "• Discord-Plugin: Client-Mods verstoßen gegen die Discord-Nutzungsbedingungen."), parent=self)
        self._config["hinweis_gesehen"] = True
        try: self.save_settings()
        except Exception: pass

    def sync_open(self):
        """(3.9) Geräte-Sync: Schlüsselbunde auf PC, Handy und im Discord-Plugin gleich halten."""
        if self._entsperrt(self.sync_open): syncdlg.SyncDialog(self, self._kontakt_dir())

    def _apply_bundle(self, d: dict, warn: Optional[str], how: str):
        # (3.9.7, Grok C-30) Prüfsumme/Prüfwert passen nicht: verändert oder beschädigt – mit falschen Schlüsseln wären
        # alle neuen Nachrichten für die Gegenstelle unlesbar. Darum nur nach ausdrücklichem „Ja“ übernehmen.
        if warn and not messagebox.askyesno("Schlüsselbund", _t(warn) + "\n\n" + _t("Trotzdem übernehmen? (Nein = nichts ändern)")):
            self._set_status(_t("Schlüsselbund nicht übernommen (Prüfsumme passt nicht).") + " " + _t(warn).replace("\n", " "), "warn")
            return False
        self.master1.set(d["s1_master"]); self.master2.set(d["s2_master"]); self.master3.set(d["s3_master"])
        self.extra3.set(d["extra_text"])
        if d["calendar"] is not None:
            self.cal_active.set(d["calendar"][0]); self.cal_human.set(d["calendar"][1])
        if d["audio"]:
            for var, k in ((self.sr, "sr"), (self.bps, "bps"), (self.f0, "f0"), (self.f1, "f1")):
                var.set(str(d["audio"][k]))
            self.audio_mode.set(d["audio"].get("verfahren", "bfsk"))
            if d["audio"].get("ofdm"): self._set_ofdm_settings(d["audio"]["ofdm"])
        msg = _t(f"Schlüsselbund geladen ({_t(how)}) – Fingerabdruck siehe oben.")     # (E4: wird im Hintergrund berechnet)
        if warn:
            self._set_status(msg + " Achtung: " + _t(warn).replace("\n", " "), "warn")
        else:
            self._set_status(msg, "ok")
        return True

    # ---- Aktionen ----
    def _exts(self):
        """(3.9, Punkt 118) Erweiterungen aus <Einstellungsordner>/erweiterungen (einmal je Start geladen)."""
        if self.__dict__.get("_ext_cache") is None:
            from tropfen.data import erweiterungen
            self._ext_cache = erweiterungen.load_all()
        return self._ext_cache[0]

    def ext_open(self):
        from tropfen.data import erweiterungen
        self._ext_cache = erweiterungen.load_all()
        exts, errs = self._ext_cache
        d = erweiterungen.folder(); os.makedirs(d, exist_ok=True)
        lines = [f"• {e['name']} {e['version']} – {e['beschreibung']}".rstrip(" –") for e in exts] or [_t("Keine Erweiterungen installiert.")]
        if errs: lines += ["", _t("Nicht geladen:")] + ["Achtung: " + x for x in errs]
        messagebox.showinfo("Erweiterungen", "\n".join(lines) + "\n\n" + _t("Ordner: {0}\nJSON-Dateien dort ablegen (Format: docs/ERWEITERUNGEN.md), dann Tropfen neu starten.").replace("{0}", d))
        try:
            if sys.platform.startswith("win"): os.startfile(d)
        except OSError: pass

    def on_encode(self):
        hinweise = []                                          # (Grok C-15) Erweiterungen sagen, wenn sie nichts tun konnten
        try:
            p = self._collect(encode=True)
            if p["in_fmt"] != "bin" and self._exts():
                from tropfen.data import erweiterungen
                p["raw"] = erweiterungen.before_encrypt(self._exts(), p["raw"], hinweise)
        except ValueError as e:
            self._fail("Fehler (Encodieren)", e); return

        def done(res, err):
            if err is not None: self._fail("Fehler (Encodieren)", err); return
            self._wav_state = None
            self._set_text(self.binbuf, res["bits"])
            fmt = p["out_fmt"]
            self._set_text(self.output, res["bits"] if fmt == "bin" else res["code"])
            schwach = self._weak_hint(p)
            note = (f" ({_t(res['note'])})" if res["note"] else "") + schwach
            lvl = "warn" if schwach or hinweise else "ok"
            note += "".join(" – " + _t(h) for h in hinweise + res["hinweise"])
            if fmt == "wav":
                fp = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV", ".wav")], initialdir=self._dir())
                if not fp:
                    self._set_status(_t("Encodiert – WAV nicht gespeichert (abgebrochen).") + note, "warn"); return
                self._remember_dir(fp)
                wavs = res.get("wavs") or [res["wav"]]
                paths = wav_names(fp, len(wavs))
                try:
                    for path, data in zip(paths, wavs): write_private_file(path, data)
                except OSError as e:
                    self._fail("WAV speichern", e); return
                if res.get("session") is not None:
                    self._last_session = (res["session"], p["sr"], p["ofdm"])
                if res.get("wav_info"):
                    w = res["wav_info"]
                    if max(w.get("part_seconds") or [w["seconds"]]) > 60: lvl = "warn"
                    where = (_t("WAV gespeichert") if len(paths) == 1 else
                             _t(f"{len(paths)} WAVs gespeichert ({os.path.basename(paths[0])} … {os.path.basename(paths[-1])}) – "
                                "nacheinander senden, die Sendetaste dazwischen kurz loslassen"))
                    self._set_status(_t(f"Bis Stufe {p['until']} encodiert, Selbsttest OK (auch der OFDM-Rückweg), {where}: "
                                        f"{ofdm_wav_text(w)}.") + note, lvl)
                    return
                eff = effective_bps(p["sr"], p["bps"])
                if abs(eff - p["bps"]) < 1e-9:
                    msg = _t(f"Bis Stufe {p['until']} encodiert, Selbsttest OK, WAV gespeichert.")
                else:
                    msg = _t(f"Bis Stufe {p['until']} encodiert, Selbsttest OK, WAV gespeichert (tatsächliche Bitrate "
                             f"{_de(eff, 2)} bps, da {int(p['sr'] / p['bps'])} Samples/Bit).")
                self._set_status(msg + note, lvl)
            elif fmt == "bin":
                self._set_status(_t(f"Bis Stufe {p['until']} encodiert (Binär), Selbsttest OK.") + note, lvl)
            else:
                self._set_status(_t(f"Bis Stufe {p['until']} encodiert (Text), Selbsttest OK.") + note, lvl)
        self._run_bg("Rechne (Argon2id + scrypt" + (", S3 320 MiB" if p["until"] == 3 else "")
                     + (", OFDM-Modem + Selbsttest" if p["out_fmt"] == "wav" and p["audio_mode"] == "ofdm" else "") + ") …",
                     lambda: encode_job(p), done, plan=text_plan(p["until"], len(p["raw"]), True))

    def on_decode(self):
        try:
            p = self._collect(encode=False)
        except ValueError as e:
            self._fail("Fehler (Decodieren)", e); return

        def done(res, err):
            if err is not None:
                self._set_text(self.output, "")              # kein altes Ergebnis stehen lassen
                self._fail("Fehler (Decodieren)", err); return
            if res["bits"] is not None: self._set_text(self.binbuf, res["bits"])
            plain = res["plain"]
            hinweise = []
            if self._exts() and isinstance(plain, str):
                from tropfen.data import erweiterungen
                plain = erweiterungen.after_decrypt(self._exts(), plain, hinweise)
            self._set_text(self.output, plain)
            self._set_status(_t(f"Decodiert, alle Prüfungen OK. [{res['info']}]") +
                             (_t("  (Altformat Tropfen 2.x erkannt – neu verschlüsseln empfohlen)") if res["legacy"] else "") +
                             "".join(" – " + _t(h) for h in hinweise), "warn" if hinweise else "ok")
        self._run_bg("Rechne (Argon2id + scrypt / Auto-Suche) …", lambda: decode_job(p), done,
                     plan=text_plan(p["until"], len(p["raw"]), False))

    def copy_out(self):
        s = self.output.get("1.0", "end-1c")
        if not s: return
        self.clipboard_clear(); self.clipboard_append(s); self.update()
        self._set_status("Ausgabe kopiert.")

    def save_out(self):
        s = self.output.get("1.0", "end-1c")
        if not s: messagebox.showwarning("Hinweis", "Keine Ausgabe zum Speichern."); return
        fp = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text", ".txt")])
        if not fp: return
        try:
            write_private_file(fp, s.encode("utf-8"))
        except OSError as e:
            self._fail("Speichern", e); return
        self._set_status("Gespeichert.")

    def load_in(self):
        fps = filedialog.askopenfilenames(filetypes=[("Text/WAV", ".txt .wav"), ("Alle Dateien", "*.*")],
                                          initialdir=self._dir())
        fps = [f for f in (fps or []) if f]
        if not fps: return
        self._remember_dir(fps[0])
        wavs = [f for f in fps if f.lower().endswith(".wav")]
        if not wavs:
            if len(fps) > 1:
                self._fail("Laden fehlgeschlagen", ValueError("Bitte nur EINE Textdatei laden (oder mehrere WAV-Aufnahmen).")); return
            fp = fps[0]
            try:
                if os.path.getsize(fp) > resources.MAX_TEXT_BYTES:
                    raise ValueError(f"Datei zu groß (Grenze {resources.MAX_TEXT_BYTES >> 20} MiB).")
                with open(fp, "r", encoding="utf-8-sig", newline="") as f: txt = f.read()
            except (OSError, UnicodeDecodeError, ValueError) as e:
                self._fail("Laden fehlgeschlagen", e); return
            self._set_text(self.input, txt); self._wav_state = None
            self._set_status("Text geladen."); return
        if len(wavs) != len(fps):
            self._fail("Laden fehlgeschlagen", ValueError("Bitte entweder WAV-Aufnahmen oder eine Textdatei laden – nicht gemischt.")); return
        try:
            a = self._audio()
        except ValueError as e:
            self._fail("Laden fehlgeschlagen", e); return
        auto = self.auto_fix.get()                 # im GUI-Thread lesen – der Hintergrund-Thread fasst Tk nie an
        dec = self._decoder()
        col = self._collector

        def work():
            if deps.HAS_NP:
                res = load_recordings(wavs, col, dec)
                if res["frames"] or res["errors"] or len(wavs) > 1:
                    return "ofdm", res
                return "bfsk", wav_load(wavs[0], auto, a["bps"], a["f0"], a["f1"])
            if len(wavs) > 1: raise ValueError(f"Mehrere Aufnahmen auf einmal gibt es nur mit dem OFDM-Funkmodem. {NUMPY_HINT}")
            return load_audio_message(wavs[0], auto, a["bps"], a["f0"], a["f1"])

        def done(res, err):
            if err is not None: self._fail("Laden fehlgeschlagen", err); return
            kind, val = res
            if kind == "ofdm": self._present_load(val); return
            if kind == "test": self._show_test_result(val, os.path.basename(wavs[0])); return
            cands, info, rep = val
            bits = clean_bits(cands[0][1])
            self._set_text(self.input, bits); self._set_text(self.binbuf, bits)
            self.inFormat.set("auto")
            self._wav_state = {"primary": bits, "cands": cands, "rep": rep}
            warn = ""
            if rep:      # gemessene Werte übernehmen: sr/bps sind exakt messbar, die Töne nur ungefähr
                self.sr.set(str(int(rep["sr"]))); self.bps.set(str(int(rep["bps_field"])))
                lo_, hi_ = rep["f_lo"], rep["f_hi"]
                cur_lo, cur_hi = sorted((a["f0"], a["f1"]))
                if abs(lo_ - cur_lo) > 0.2 * cur_lo or abs(hi_ - cur_hi) > 0.2 * cur_hi:   # andere Töne als eingestellt
                    if a["f0"] <= a["f1"]: self.f0.set(f"{lo_:.0f}"); self.f1.set(f"{hi_:.0f}")
                    else: self.f0.set(f"{hi_:.0f}"); self.f1.set(f"{lo_:.0f}")
                if hi_ - lo_ < rep["bps"] or rep["quality"] < 0.6:
                    warn = " " + _t(f"Achtung: Audio kaum lesbar: Töne {lo_:.0f}/{hi_:.0f} Hz liegen zu nah für {rep['bps']:.0f} bps "
                                    f"(Qualität {_de(rep['quality'], 2)}).")
            self.audio_mode.set("bfsk")
            self._set_status(_t("WAV→Binär geladen (BFSK).") + " " + _t(info) + _t(" – jetzt „Decodieren“.") + warn,
                             "warn" if warn or "kein lesbares BFSK" in info else "")
        what = "Analysiere Audio (OFDM, sonst BFSK) …" if len(wavs) == 1 else f"Analysiere {len(wavs)} Aufnahmen (OFDM) …"
        self._run_bg(what, work, done, plan=[(f"load{i}", 1.5, os.path.basename(w)) for i, w in enumerate(wavs)])

    def _present_load(self, res: dict):
        """Ergebnis von load_recordings anzeigen: Berichte, Kanaltests, fertige Sitzungen, Einzelnachrichten."""
        summary = load_summary(res)
        for name, rep in res["reports"]:
            self._show_report(name, rep)
        for name, meas in res["tests"]:
            self._show_test_result(meas, name)
        used = bool(res["reports"] or res["tests"])
        for sess in res["sessions"]:
            self._handle_session(sess); used = True
        if res["messages"]:
            self._apply_ofdm_message(res["messages"][0])
            if len(res["messages"]) > 1:
                self._set_status(self.status.get() + _t(f"  (Es waren {len(res['messages'])} Nachrichten – die erste steht im "
                                                        "Eingabefeld; die anderen einzeln laden.)"), "warn")
            return
        if used:
            if res["partial"] or res["errors"]:
                self._set_status(summary, "warn")
            return
        if res["partial"]:
            self._set_status(summary + _t(" – Weitere Aufnahmen laden oder beim Absender Nachschub anfordern "
                                          "(dort „Nachschub-WAV…“)."), "warn"); return
        if res["errors"]:
            self._fail("Laden fehlgeschlagen", ValueError(f"OFDM-Rahmen erkannt, aber nicht decodierbar: {res['errors'][0]}")); return
        many = len(res.get("none", [])) > 1
        self._fail("Laden fehlgeschlagen", ValueError("In den Aufnahmen wurde nichts Lesbares gefunden"
                                                      + (" (kein OFDM; BFSK-Aufnahmen bitte einzeln laden)." if many
                                                         else " (weder OFDM noch BFSK).")))

    def _handle_session(self, sess: dict):
        it = sess["itype"]
        if it == ITYPE_FILE:
            self._receive_file(sess["payload"]); return
        ptype = {ITYPE_RAW: PTYPE_RAW, ITYPE_TEXT: PTYPE_TEXT, ITYPE_BUNDLE: PTYPE_BUNDLE}[it]
        fr = dict(sess.get("frame") or {})
        fr.update(payload=sess["payload"], ptype=ptype)
        if "pid" in fr and "snr_db" in fr:
            self._apply_ofdm_message(fr, session=sess)
        else:
            self._apply_ofdm_message(dict(fr, pid=0, b=2, ri=0, snr_db=0.0, sco_ppm=0.0, corrected=0, passes=1), session=sess)

    def _receive_file(self, data: bytes, ask: bool = False):
        """Per Live-Funk/Ton empfangene Datei: (3.9.1) erst still mit den eingestellten Schlüsseln in den Empfangsordner
           entschlüsseln (Sprachnachrichten werden dabei sofort abgespielt); geht das nicht, wie früher nachfragen."""
        if not ask:
            try:
                from tropfen.gui.linkchat import default_recv_dir
                out = self._config.get("link_dir") or default_recv_dir()
                os.makedirs(out, exist_ok=True)
                extra = self._extra_bytes(); m1, m2, m3 = self.master1.get(), self.master2.get(), self.master3.get()
            except (ValueError, OSError):
                return self._receive_file(data, ask=True)

            def done(info, err):
                if err is not None: self._receive_file(data, ask=True); return
                from tropfen.audio.voice import is_voice
                if is_voice(info.get("path")):
                    from tropfen.gui.linkchat import play_voice
                    play_voice(info["path"])
                    self._set_status(f"Sprachnachricht empfangen – wird abgespielt (gespeichert: {info['path']}).", "ok")
                else:
                    self._set_status(f"Datei per Funk empfangen, entschlüsselt und geprüft: gespeichert als {info['path']} "
                                     f"({typ_text(info.get('typ') or 'Datei')}, {human_size(int(info.get('size', 0)))}).", "ok")
            self._run_bg("Entschlüssle empfangene Datei …", lambda: save_received_file(data, out, m2, m3, extra, master1=m1), done)
            return
        if not messagebox.askyesno("Datei per Funk empfangen",
                                   f"Eine verschlüsselte Datei ({human_size(len(data))}) ist vollständig angekommen.\n"
                                   "Jetzt mit den eingestellten Schlüsseln entschlüsseln, prüfen und speichern?\n"
                                   "(Nein = verschlüsselt als .trpf speichern)"):
            fp = filedialog.asksaveasfilename(title="Empfangene Datei (verschlüsselt) speichern", defaultextension=FILE_EXT,
                                              initialfile="Funk-Datei" + FILE_EXT, initialdir=self._dir())
            if not fp: return
            try:
                write_private_file(fp, data)
            except OSError as e:
                self._fail("Speichern", e); return
            self._set_status(f"Empfangene Datei verschlüsselt gespeichert: {os.path.basename(fp)} – später mit "
                             "„Datei entschlüsseln…“ öffnen.", "ok"); return
        out_dir = filedialog.askdirectory(title="Ordner für die empfangene Datei", initialdir=self._dir())
        if not out_dir: return
        try:
            extra = self._extra_bytes()
        except ValueError as e:
            self._fail("Datei per Funk", e); return
        m1, m2, m3 = self.master1.get(), self.master2.get(), self.master3.get()

        def done(info, err):
            if err is not None: self._fail("Datei per Funk entschlüsseln", err); return
            self._set_status(f"Datei per Funk empfangen, entschlüsselt und geprüft: gespeichert als {info['path']} "
                             f"({typ_text(info.get('typ') or 'Datei')}, {human_size(int(info.get('size', 0)))}).", "ok")
        self._run_bg("Entschlüssle empfangene Datei …", lambda: save_received_file(data, out_dir, m2, m3, extra, master1=m1), done)

    def _show_report(self, name: str, rep: dict):
        r = report_rec(rep)
        text = report_text(rep)
        if r is None:
            messagebox.showwarning("Bericht der Gegenstelle", f"{name}: {text}")
            self._set_status(f"Bericht der Gegenstelle ({name}): {text}", "warn"); return
        if messagebox.askyesno("Bericht der Gegenstelle", f"{name}:\n{text}\n\nDiese Einstellung jetzt übernehmen?"):
            self._set_ofdm_settings({"pid": r["pid"], "b": r["b"], "ri": r["ri"], "level_db": r["level_db"], "lead_s": None,
                                     "spitze": r["spitze"]})
            self.audio_mode.set("ofdm"); self.outFormat.set("wav")
            self._set_status(f"Bericht übernommen: {text}", "ok")
        else:
            self._set_status(f"Bericht der Gegenstelle ({name}): {text}", "")

    def _apply_ofdm_message(self, r: dict, session: Optional[dict] = None):
        """Fehlerfrei empfangener OFDM-Rahmen (oder fertige Sitzung) -> Eingabefeld (Stufe 2/3: QWERTZ32-Text,
           Stufe 1: S1-Text)."""
        if r["ptype"] == PTYPE_BUNDLE:
            if messagebox.askyesno("Schlüsselbund", "Diese WAV enthält einen Schlüsselbund (OFDM). Jetzt laden?\n"
                                   "Master S1, S2, S3 und der Zusatzschlüssel werden dadurch ersetzt."):
                try:
                    d, warn = bundle_from_ofdm_payload(r["payload"])
                except ValueError as e:
                    self._fail("Schlüsselbund laden", e); return
                self._apply_bundle(d, warn, f"Audio ({ofdm_info_text(r)})")
            else:
                self._set_status("Schlüsselbund-WAV erkannt, nicht geladen.", "warn")
            return
        note = ""
        if r["ptype"] == PTYPE_RAW:
            text = b32_qwertz_encode(r["payload"])
            if self._until_val() == 1:
                self.until.set(2); note = " " + _t("„Bis Stufe“ auf 2 gestellt – ob Stufe 2 oder 3, erkennt das Decodieren selbst.")
        else:
            try:
                text = r["payload"].decode("utf-8")
            except UnicodeDecodeError:
                self._fail("Laden fehlgeschlagen", ValueError("OFDM-Text ist kein gültiges UTF-8.")); return
            if self._until_val() != 1:
                self.until.set(1); note = " " + _t("„Bis Stufe“ auf 1 gestellt (die WAV enthält einen Stufe-1-Text).")
        self._set_text(self.input, text); self._set_text(self.binbuf, to_binary(text))
        self.inFormat.set("auto"); self._wav_state = None; self.audio_mode.set("ofdm")
        try:
            lvl = self._ofdm_settings()["level_db"]
        except ValueError:
            lvl = OFDM_DEFAULT["level_db"]
        self._set_ofdm_settings({"pid": r["pid"], "b": r["b"], "ri": r["ri"], "level_db": lvl, "lead_s": None})
        if session is not None:
            note = " " + _t(f"Sitzung aus {session['have']} Paketen zusammengesetzt (nötig {session['K']}, Fountain-Code).") + note
        self._set_status(_t(f"OFDM-WAV fehlerfrei empfangen (LDPC + CRC-32): {ofdm_info_text(r)}.") + note + " "
                         + _t("Band/Modulation/Coderate für die Antwort übernommen. – Jetzt „Decodieren“."), "ok")

    # ---- Kanaltest ----
    def ofdm_test_save(self):
        try:
            if not deps.HAS_NP: raise ValueError(NUMPY_HINT)
            sr = self._num(self.sr, "sr", int)
            lead = self._ofdm_settings()["lead_s"]
            check_ofdm_settings(sr, dict(OFDM_DEFAULT, pid=2, lead_s=lead))       # P2 braucht sr ≥ 12000
        except ValueError as e:
            self._fail("Kanaltest", e); return
        fp = filedialog.asksaveasfilename(title="Kanaltest-WAV speichern", defaultextension=".wav",
                                          initialfile="Tropfen_Kanaltest.wav", filetypes=[("WAV", ".wav")])
        if not fp: return

        def work():
            x = ofdm_test_tx(sr, lead)
            write_private_file(fp, to_wav_bytes(x, sr))
            return len(x) / sr

        def done(secs, err):
            if err is not None: self._fail("Kanaltest", err); return
            self._set_status(f"Kanaltest-WAV gespeichert ({_de(secs)} s): über die Funkstrecke senden – mit genau der "
                             "PC-Lautstärke und den Funkgerät-Einstellungen, die später benutzt werden – und beim Empfänger "
                             "als WAV aufnehmen (mind. 12 kHz, besser 48 kHz, 16 Bit). Dann „Kanaltest auswerten…“.", "ok")
        self._run_bg("Erzeuge Kanaltest-WAV …", work, done)

    def ofdm_test_eval(self):
        if not deps.HAS_NP:
            self._fail("Kanaltest", ValueError(NUMPY_HINT)); return
        fp = filedialog.askopenfilename(title="Aufnahme des Kanaltests wählen", filetypes=[("WAV", ".wav"), ("Alle Dateien", "*.*")])
        if not fp: return

        def work():
            x, sr = read_wav_np(fp)
            return ofdm_test_rx(x, sr)

        def done(meas, err):
            if err is not None: self._fail("Kanaltest auswerten", err); return
            self._show_test_result(meas, os.path.basename(fp))
        self._run_bg("Werte Kanaltest aus …", work, done)

    def _show_test_result(self, meas: dict, name: str):
        t = tk.Toplevel(self); t.title(f"Kanaltest – {name}"); t.geometry("1060x800")
        head = ttk.Frame(t, padding=8); head.pack(fill="x")
        summ = ttk.Label(head, text="", font=("Segoe UI", 11, "bold"), wraplength=1020, justify="left"); summ.pack(anchor="w")
        ctl = ttk.Frame(t, padding=(8, 0)); ctl.pack(fill="x")
        ttk.Label(ctl, text="Sicherheitsabstand:").pack(side="left")
        margin = tk.StringVar(value="2 dB")
        ttk.Combobox(ctl, textvariable=margin, values=["1 dB", "2 dB", "3 dB", "4 dB", "6 dB"], state="readonly",
                     width=6).pack(side="left", padx=6)
        ttk.Label(ctl, text="mehr = sicherer bei schwankendem Empfang (Bewegung, Fading), aber langsamer").pack(side="left", padx=4)
        state = {"rec": None, "win": t}
        ttk.Button(ctl, text="Schließen", command=t.destroy).pack(side="right", padx=4)
        apply_btn = ttk.Button(ctl, text="Empfehlung übernehmen", command=lambda: self._apply_test_rec(state["rec"], t))
        apply_btn.pack(side="right", padx=4)
        rep = ttk.Frame(t, padding=(8, 4)); rep.pack(fill="x")
        ttk.Label(rep, text="Antwort an die Gegenstelle (sie braucht DIESE Empfehlung – es ist ihre Senderichtung):")\
            .pack(side="left")
        state["reply_btns"] = []
        for txt, both in (("Antwort-WAV: Ergebnis + Gegentest…", True), ("Antwort-WAV: nur Ergebnis…", False)):
            b = ttk.Button(rep, text=txt, command=lambda w=both: self._test_reply(meas, state, w))
            b.pack(side="left", padx=4); state["reply_btns"].append(b)
        cols = (("prof", "Band (Profil)", 240), ("lvl", "Pegel", 70), ("snr", "SNR (Median)", 100), ("eff", "effektive SNR", 105),
                ("mode", "schnellste sichere Einstellung", 200), ("kbps", "kbit/s", 70), ("res", "Reserve", 80), ("ok", "Test gelesen", 90))
        tv = ttk.Treeview(t, columns=[c[0] for c in cols], show="headings", height=len(set(TEST_PLAN)))
        for key, title, w in cols:
            tv.heading(key, text=title); tv.column(key, width=w, anchor="center")
        tv.pack(fill="x", padx=8, pady=6)
        cv = tk.Canvas(t, width=1020, height=300, background="white", highlightthickness=0); cv.pack(padx=8)
        notes = tk.Text(t, height=9, wrap="word", font=("Segoe UI", 10)); notes.pack(fill="both", expand=True, padx=8, pady=6)

        def refresh(*_a):
            rec = ofdm_recommend(meas, float(margin.get().split()[0])); state["rec"] = rec
            summ.configure(text=ofdm_rec_text(rec))
            apply_btn.configure(state="normal" if rec["best"] else "disabled")
            for iid in tv.get_children(): tv.delete(iid)
            for r in rec["rows"]:
                eff = r["eff"][(r["b"], r["ri"])] if r["b"] else r["eff"][(1, 0)]
                tv.insert("", "end", values=(_t(ofdm_profile_label(r["pid"])), fmt_level(r["level_db"]), f"{_de(r['snr_db'])} dB",
                                             f"{_de(eff)} dB", f"{OFDM_MOD_NAMES[r['b']]} {OFDM_RATE_NAMES[r['ri']]}" if r["b"] else _t("– keine –"),
                                             _de(r["kbps"]) if r["b"] else "–", f"{_de(r['reserve'])} dB" if r["b"] else "–",
                                             _t("ja") if r["decoded"] else _t("nein")))
            self._plot_test(cv, meas, rec)
            notes.configure(state="normal"); notes.delete("1.0", "end")
            notes.insert("1.0", "\n".join("• " + n for n in ofdm_test_notes(meas, rec)))
            notes.configure(state="disabled")
        margin.trace_add("write", refresh)
        refresh()
        state.update(margin=margin, tree=tv)
        self._test_view = state                                    # (für Tests und spätere Abfragen)
        self._set_status(_t("Kanaltest ausgewertet: ") + ofdm_rec_text(state["rec"]), "ok" if state["rec"]["best"] else "warn")

    def _plot_test(self, cv, meas: dict, rec: dict):
        """SNR je Träger über der Frequenz – je Profil beim besten Pegel; rote Linie = nötig für die Empfehlung."""
        cv.delete("all")
        W, H, L, R, T, B = 1020, 300, 52, 16, 12, 34
        f_max, s_lo, s_hi = 5000.0, -5.0, 50.0
        X = lambda f: L + (W - L - R) * f / f_max
        Y = lambda s: T + (H - T - B) * (1 - (min(max(s, s_lo), s_hi) - s_lo) / (s_hi - s_lo))
        for f in range(0, 5001, 500):
            cv.create_line(X(f), T, X(f), H - B, fill="#e8e8e8")
            if f % 1000 == 0: cv.create_text(X(f), H - B + 11, text=f"{f // 1000} kHz", font=("Segoe UI", 8))
        for s in range(0, 51, 10):
            cv.create_line(L, Y(s), W - R, Y(s), fill="#e8e8e8")
            cv.create_text(L - 24, Y(s), text=f"{s} dB", font=("Segoe UI", 8))
        cv.create_rectangle(L, T, W - R, H - B, outline="#999999")
        best = rec["best"]
        if best:
            need = req_snr(best["b"], best["ri"], best.get("spitze", "leistung")) + rec["margin"]
            cv.create_line(L, Y(need), W - R, Y(need), fill="#a00000", dash=(4, 3))
            cv.create_text(W - R - 4, Y(need) - 8, anchor="e", fill="#a00000", font=("Segoe UI", 8),
                           text=f"nötig für {OFDM_MOD_NAMES[best['b']]} {OFDM_RATE_NAMES[best['ri']]} + Reserve")
        colors = {0: "#1f5fbf", 1: "#d07a00", 2: "#2a8a3a"}
        for pid in sorted(OFDM_PROFILE_DEFS):
            rows = [r for r in rec["rows"] if r["pid"] == pid]
            if not rows: continue
            r = max(rows, key=lambda r: (r["kbps"], r["snr_db"]))
            m = meas["frames"][r["tidx"]]
            pts = []
            for f, s in zip(m["freqs"], m["snr_carrier_db"]): pts += [X(float(f)), Y(float(s))]
            if len(pts) >= 4: cv.create_line(*pts, fill=colors[pid], width=2)
            cv.create_text(L + 8, T + 10 + 14 * pid, anchor="w", fill=colors[pid], font=("Segoe UI", 9, "bold"),
                           text=f"P{pid} bei Pegel {fmt_level(r['level_db'])}")
        cv.create_text(L + (W - L - R) / 2, H - 6, font=("Segoe UI", 8),
                       text="SNR je Träger (Median über die Zeit), je Profil beim besten Pegel")

    def _apply_test_rec(self, rec, win=None):
        b = rec["best"] if rec else None
        if not b: return
        self._set_ofdm_settings({"pid": b["pid"], "b": b["b"], "ri": b["ri"], "level_db": b["level_db"], "lead_s": None,
                                 "spitze": b.get("spitze", "leistung")})
        self.audio_mode.set("ofdm"); self.outFormat.set("wav")
        self._set_status(f"Kanaltest übernommen: {ofdm_profile_label(b['pid'])}, {OFDM_MOD_NAMES[b['b']]} "
                         f"{OFDM_RATE_NAMES[b['ri']]}, Pegel {fmt_level(b['level_db'])} → {_de(b['kbps'])} kbit/s netto. "
                         "Ausgabe-Format auf „Audio WAV“ gestellt. PC-Lautstärke und Funkgerät so lassen wie beim Test!", "ok")
        if win is not None: win.destroy()

    def _test_reply(self, meas: dict, state: dict, with_test: bool):
        """Antwort-WAV: Bericht (Empfehlung für die Senderichtung der Gegenstelle) – mit with_test gleich der Gegentest."""
        try:
            sr = self._num(self.sr, "sr", int)
            lead = self._ofdm_settings()["lead_s"]
            check_ofdm_settings(sr, dict(OFDM_DEFAULT, pid=2 if with_test else 0, lead_s=lead))
        except ValueError as e:
            self._fail("Kanaltest-Antwort", e); return
        fp = filedialog.asksaveasfilename(title="Antwort-WAV speichern", defaultextension=".wav", initialdir=self._dir(),
                                          initialfile="Tropfen_Kanaltest_Antwort.wav", filetypes=[("WAV", ".wav")])
        if not fp: return
        margin = state["rec"]["margin"] if state.get("rec") else 2.0

        def work():
            data, rep, secs = test_reply_wav(meas, margin, sr, lead, with_test)
            write_private_file(fp, data)
            return rep, secs

        def done(res, err):
            if err is not None: self._fail("Kanaltest-Antwort", err); return
            rep, secs = res
            self._set_status(_t(f"Antwort-WAV gespeichert ({_de(secs)} s): {report_text(rep, ihre=True)}")
                             + (_t(" – dahinter der Gegentest für die Rückrichtung.") if with_test else ".")
                             + " " + _t("Über Funk zurücksenden; die Gegenstelle lädt sie mit „Laden…“."), "ok")
        self._run_bg("Erzeuge Antwort-WAV …", work, done)

    # ---- Dateien ----
    def _file_stage(self) -> int:
        return 3 if self._until_val() == 3 else 2

    def _file_keys(self):
        """Schlüssel für Dateien: Master S1, S2, S3 und Zusatz – S1 und S2 kommen immer zuerst (3.9.7)."""
        return self.master1.get(), self.master2.get(), self.master3.get(), self._extra_bytes()

    def _file_plan(self, stage: int, size: int, verb: str):
        return file_plan(stage, size, verb)

    def _weak_file_hint(self, stage: int, m2: str, m3: str) -> str:
        weak = []
        if m2 == DEFAULT_MASTER2 or estimate_bits(m2) < 40: weak.append("S2")
        if stage == 3 and (s3_bits(m3, self.extra3.get())[0] < 40
                           or (m3 == DEFAULT_MASTER3 and self.extra3.get() in ("", DEFAULT_EXTRA3))):
            weak.append("S3")
        return "  " + _t(f"Achtung: Schwaches/Standard-Geheimnis bei {', '.join(weak)} – die Datei ist damit NICHT geschützt.") if weak else ""

    def file_encrypt(self, src: str = None):
        src = src or filedialog.askopenfilename(title="Datei zum Verschlüsseln wählen", initialdir=self._dir())
        if not src: return
        self._remember_dir(src)
        stage = self._file_stage()
        try:
            m1, m2, m3, extra = self._file_keys()
            size = os.path.getsize(src)
        except (ValueError, OSError) as e:
            self._fail("Datei verschlüsseln", e); return
        dst = filedialog.asksaveasfilename(title="Verschlüsselte Datei speichern als", defaultextension=FILE_EXT,
                                           initialfile=os.path.basename(src) + FILE_EXT, initialdir=os.path.dirname(src),
                                           filetypes=[("Tropfen-Datei", FILE_EXT), ("Alle Dateien", "*.*")])
        if not dst: return
        from tropfen.data.fileio import same_file
        if same_file(dst, src):
            self._fail("Datei verschlüsseln", ValueError("Ziel und Quelle sind dieselbe Datei.")); return

        def work():
            return encrypt_file(src, dst, stage, m2, m3, extra, file_type=detect_file(src), master1=m1)

        def done(info, err):
            if err is not None: self._fail("Datei verschlüsseln", err); return
            von, nach = human_size(info["size"]), human_size(info["out_size"])
            if info["komprimiert"]:
                kern = _t(f"Datei verschlüsselt (Stufe {stage}): {info['name']} – {typ_text(info['typ'])}, {von} → "
                          f"{os.path.basename(dst)} ({nach}, vorher komprimiert)")
            else:
                kern = _t(f"Datei verschlüsselt (Stufe {stage}): {info['name']} – {typ_text(info['typ'])}, {von} → "
                          f"{os.path.basename(dst)} ({nach})")
            schwach = self._weak_file_hint(stage, m2, m3)
            msg = kern + " " + _t(f"in {_de(info['seconds'])} s.") + schwach
            self.file_info.set(kern); self._set_status(msg, "warn" if schwach else "ok"); self._result(dst)
        self._run_bg(f"Verschlüssele {os.path.basename(src)} ({human_size(size)}) …", work, done,
                     plan=self._file_plan(stage, size, "enc"))

    def folder_encrypt(self, src: str = None, mode: str = None):
        """(3.9) Ganzer Ordner – als ein Archiv-Strom (beliebig groß, wenig Speicher) oder jede Datei einzeln."""
        from tropfen.core import folder as F
        src = src or filedialog.askdirectory(title="Ordner zum Verschlüsseln wählen", initialdir=self._dir())
        if not src: return
        stage = self._file_stage()
        try:
            m1, m2, m3, extra = self._file_keys()
        except ValueError as e:
            self._fail("Ordner verschlüsseln", e); return
        if mode is None:
            a = messagebox.askyesnocancel("Ordner verschlüsseln", (
                f"„{os.path.basename(src)}“ verschlüsseln:\n\nJa = als EINE Datei (Archiv-Strom .trpf – beliebig groß, auch viele TB; "
                "Tropfen packt sie beim Entschlüsseln wieder als Ordner aus)\n\nNein = jede Datei einzeln (.trpf je Datei, "
                "gleiche Unterordner im Ziel)"), parent=self)
            if a is None: return
            mode = "strom" if a else "einzeln"
        if mode == "strom":
            dst = filedialog.asksaveasfilename(title="Verschlüsselten Ordner speichern als", defaultextension=FILE_EXT,
                                               initialfile=os.path.basename(src.rstrip("/\\")) + FILE_EXT,
                                               initialdir=os.path.dirname(src), filetypes=[("Tropfen-Datei", FILE_EXT)])
            if not dst: return
            try:
                total = F.plan(src)[1]
            except (OSError, F.FolderError) as e:
                self._fail("Ordner verschlüsseln", e); return

            def done(info, err):
                if err is not None: self._fail("Ordner verschlüsseln", err); return
                msg = (_t(f"Ordner verschlüsselt (Stufe {stage}): {info['dateien']} Dateien, {human_size(info['size'])} → "
                          f"{os.path.basename(dst)}")
                       + (_t(f" – {info['uebersprungen']} Verknüpfungen o. Ä. übersprungen") if info["uebersprungen"] else "") + ".")
                self.file_info.set(msg); self._set_status(msg, "ok"); self._result(dst)
            self._run_bg(f"Verschlüssele Ordner {os.path.basename(src)} ({human_size(total)}) …",
                         lambda: F.encrypt_folder(src, dst, stage, m2, m3, extra, master1=m1), done, plan=self._file_plan(stage, total, "enc"))
        else:
            out = filedialog.askdirectory(title="Zielordner für die verschlüsselten Dateien (nicht im Quellordner)",
                                          initialdir=os.path.dirname(src))
            if not out: return

            def done(info, err):
                if err is not None: self._fail("Ordner verschlüsseln", err); return
                msg = f"{info['dateien']} Dateien einzeln verschlüsselt (Stufe {stage}) → {info['ziel']}."
                self.file_info.set(msg); self._set_status(msg, "ok"); self._result(info["ziel"])
            self._run_bg(f"Verschlüssele jede Datei in {os.path.basename(src)} …",
                         lambda: F.encrypt_folder_each(src, out, stage, m2, m3, extra, master1=m1), done)

    def file_decrypt(self, src: str = None):
        src = src or filedialog.askopenfilename(title="Tropfen-Datei (.trpf) wählen", initialdir=self._dir(),
                                                filetypes=[("Tropfen-Datei", FILE_EXT), ("Bild mit Versteck", "*.png"), ("Alle Dateien", "*.*")])
        if not src: return
        self._remember_dir(src)
        import shutil
        bild_tmp = None                                          # (Grok C-14) Temp-Ordner fürs Bild wird immer entfernt

        def aufraeumen():
            if bild_tmp: shutil.rmtree(bild_tmp, ignore_errors=True)
        ziel_start = os.path.dirname(src)                        # Zielordner-Vorschlag: neben dem Bild, nie der Temp-Ordner
        if src.lower().endswith(".png"):                          # (3.9, Punkt 32) Tropfen-Datei im Bild versteckt?
            try:
                from tropfen.core import stego
                with open(src, "rb") as f: hidden = stego.extract(f.read())
                if hidden is None: raise ValueError("In diesem Bild ist keine Tropfen-Datei versteckt.")
                import tempfile
                bild_tmp = tempfile.mkdtemp(prefix="tropfen_bild_")
                tmp = os.path.join(bild_tmp, os.path.splitext(os.path.basename(src))[0] + FILE_EXT)
                with open(tmp, "wb") as f: f.write(hidden)
                src = tmp
            except (ValueError, OSError) as e:
                aufraeumen(); self._fail("Datei entschlüsseln", e); return
        try:
            head = peek_file(src)
            m1, m2, m3, extra = self._file_keys()
        except (ValueError, OSError) as e:
            aufraeumen(); self._fail("Datei entschlüsseln", e); return
        out_dir = filedialog.askdirectory(title="Zielordner für die entschlüsselte Datei", initialdir=ziel_start)
        if not out_dir:
            aufraeumen(); return

        def done(info, err):
            aufraeumen()
            if err is not None: self._fail("Datei entschlüsseln", err); return
            msg = (f"Datei entschlüsselt und vollständig geprüft (Stufe {info['stage']}): gespeichert als {info['path']} "
                   f"({typ_text(info.get('typ') or 'Datei')}, {human_size(int(info.get('size', 0)))}).")
            self.file_info.set(msg); self._set_status(msg, "ok"); self._result(info["path"])
            self._preview(info["path"])
        self._run_bg(f"Entschlüssele {os.path.basename(src)} …", lambda: decrypt_file(src, out_dir, m2, m3, extra, master1=m1), done,
                     plan=self._file_plan(head["stage"], head["size"], "dec"))

    def _preview(self, path):
        """(3.9, Punkt 32) Vorschau für entschlüsselte Bilder (PNG/GIF direkt in Tk)."""
        if not path.lower().endswith((".png", ".gif")) or os.path.getsize(path) > 30 << 20: return
        try:
            img = tk.PhotoImage(file=path)
            k = max(1, (max(img.width(), img.height()) + 479) // 480)
            if k > 1: img = img.subsample(k)
            w = tk.Toplevel(self); w.title(os.path.basename(path))
            lab = ttk.Label(w, image=img); lab.image = img; lab.pack(padx=6, pady=6)
            ttk.Button(w, text="Schließen", command=w.destroy).pack(pady=(0, 6))
        except Exception:
            pass

    def file_stego(self):
        """(3.9, Punkt 32) Datei verschlüsseln und unsichtbar in einem Bild (PNG) verstecken."""
        from tropfen.core import stego
        from tropfen.core.filecrypt import encrypt_bytes
        src = filedialog.askopenfilename(title="Datei zum Verstecken wählen", initialdir=self._dir())
        if not src: return
        cov = filedialog.askopenfilename(title="Tarn-Bild wählen (Foto: JPG, PNG, WebP …) – Abbrechen = schlichtes Farbbild",
                                         initialdir=os.path.dirname(src),
                                         filetypes=[("Bilder", "*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff *.heic"),
                                                    ("Alle Dateien", "*.*")])
        dst = filedialog.asksaveasfilename(title="Bild speichern als", defaultextension=".png", filetypes=[("PNG-Bild", "*.png")],
                                           initialdir=os.path.dirname(cov or src),
                                           initialfile=(os.path.splitext(os.path.basename(cov))[0] + "_.png") if cov else "bild.png")
        if not dst: return
        stage = self._file_stage()
        try:
            m1, m2, m3, extra = self._file_keys()
            # (3.9.7, Grok C-14) echte Grenze eines Bildes statt pauschal 64 MiB (ein Bild fasst ≈ 14 MiB): gleich hier
            # ablehnen, nicht erst nach dem Verschlüsseln. Lässt sich die Datei packen, darf sie größer sein.
            size, kind = os.path.getsize(src), detect_file(src)
            grenze = stego.MAX_DATEN * (4 if kind.get("compressible") else 1)
            if size > grenze:
                raise ValueError(_t(f"Zu groß zum Verstecken ({human_size(size)}): ein Bild fasst höchstens "
                                    f"{human_size(stego.MAX_DATEN)} – größere Dateien mit „Datei verschlüsseln…“."))
        except (ValueError, OSError) as e:
            self._fail("Im Bild verstecken", e); return

        def work():
            with open(src, "rb") as f: data = f.read()
            enc = encrypt_bytes(data, os.path.basename(src), stage, m2, m3, extra, file_type=kind, master1=m1,
                                mtime=os.path.getmtime(src))
            cover = None
            if cov:
                with open(cov, "rb") as f: cover = f.read()
            png = stego.embed(cover, enc)
            write_private_file(dst, png)                   # ganz oder gar nicht (kein halbes Bild bei voller Platte)
            return {"size": len(data), "enc": len(enc), "png": len(png)}

        def done(info, err):
            if err is not None: self._fail("Im Bild verstecken", err); return
            msg = (f"Datei versteckt (Stufe {stage}): {os.path.basename(src)} ({human_size(info['size'])}) im Bild "
                   f"{os.path.basename(dst)} ({human_size(info['png'])}). Öffnen mit „Datei entschlüsseln…“ (Bild wählen).")
            self.file_info.set(msg); self._set_status(msg, "ok"); self._result(dst)
        self._run_bg(f"Verstecke {os.path.basename(src)} im Bild …", work, done)

    def file_radio(self):
        src = filedialog.askopenfilename(title="Datei für den Funk wählen (bis 4 MiB – je kleiner, desto besser)",
                                         initialdir=self._dir())
        if not src: return
        self._remember_dir(src)
        stage = self._file_stage()
        try:
            m1, m2, m3, extra = self._file_keys()
            sr = self._num(self.sr, "sr", int)
            o = self._ofdm_settings(); check_ofdm_settings(sr, o)
            size = os.path.getsize(src)
            if size > resources.MAX_SESSION_BYTES:
                raise ValueError(f"Datei zu groß für den Funk ({human_size(size)}, Grenze "
                                 f"{human_size(resources.MAX_SESSION_BYTES)}) – lieber „Datei verschlüsseln…“ und anders weitergeben.")
        except (ValueError, OSError) as e:
            self._fail("Datei per Funk", e); return
        est = size * 8 / ofdm_net_bps(o["pid"], o["b"], o["ri"]) * (1 + o["extra_pct"] / 100)
        if est > 600 and not messagebox.askyesno("Datei per Funk", f"Bei {_de(ofdm_net_bps(o['pid'], o['b'], o['ri']) / 1000)} "
                                                 f"kbit/s dauert das etwa {est / 60:.0f} Minuten Sendezeit. Trotzdem erzeugen?"):
            return
        fp = filedialog.asksaveasfilename(title="Funk-WAV(s) speichern", defaultextension=".wav", initialdir=os.path.dirname(src),
                                          initialfile=os.path.splitext(os.path.basename(src))[0] + "_funk.wav",
                                          filetypes=[("WAV", ".wav")])
        if not fp: return

        def work():
            data, info = file_radio_payload(src, stage, m2, m3, extra, master1=m1)
            sigs, winfo, sess = message_signals(data, ITYPE_FILE, sr, o)
            paths = wav_names(fp, len(sigs))
            for path, x in zip(paths, sigs): write_private_file(path, to_wav_bytes(x, sr))
            return info, winfo, sess, paths

        def done(res, err):
            if err is not None: self._fail("Datei per Funk", err); return
            info, w, sess, paths = res
            self._last_session = (sess, sr, o)
            self._set_status(f"Datei per Funk vorbereitet: {info['name']} ({typ_text(info['kind']['desc'])}, {human_size(info['size'])}, "
                             f"verschlüsselt Stufe {stage}) → {len(paths)} WAV-Datei(en) ab {os.path.basename(paths[0])}: "
                             f"{ofdm_wav_text(w)}. Fehlen beim Empfänger Pakete: „Nachschub-WAV…“.", "ok")
        self._run_bg(f"Bereite {os.path.basename(src)} für den Funk vor …", work, done,
                     plan=self._file_plan(stage, size, "enc") + [("selftest", 2.0, "Selbsttest")])

    def more_wav(self):
        if self._last_session is None:
            messagebox.showinfo("Nachschub-WAV", "Nachschub gibt es für die zuletzt erzeugte Sitzung (lange Nachricht oder "
                                "„Datei per Funk“), solange Tropfen läuft. Die Gegenstelle meldet beim Laden, wie viele "
                                "Pakete fehlen – jedes neue Paket hilft, egal welche verloren gingen.")
            return
        sess, sr, o = self._last_session
        n = simpledialog.askinteger("Nachschub-WAV", f"Wie viele weitere Pakete? (Sitzung {sess.sid.hex()[:8]}: {sess.K} nötig, "
                                    f"bisher {sess.next_esi} erzeugt; je Paket ≈ {_de(sess.frame_seconds())} s)",
                                    initialvalue=max(1, math.ceil(sess.K * 0.25)), minvalue=1,
                                    maxvalue=4 * resources.MAX_FOUNTAIN_K, parent=self)
        if not n: return
        fp = filedialog.asksaveasfilename(title="Nachschub-WAV speichern", defaultextension=".wav", initialdir=self._dir(),
                                          initialfile=f"Tropfen_Nachschub_{sess.sid.hex()[:8]}.wav", filetypes=[("WAV", ".wav")])
        if not fp: return

        def work():
            sigs, info = more_signals(sess, n, sr, o)
            paths = wav_names(fp, len(sigs))
            for path, x in zip(paths, sigs): write_private_file(path, to_wav_bytes(x, sr))
            return info, paths

        def done(res, err):
            if err is not None: self._fail("Nachschub-WAV", err); return
            info, paths = res
            self._set_status(f"Nachschub gespeichert: {info['packets']} Pakete (Nr. {info['first']}–{info['last']}), "
                             f"{_de(info['seconds'])} s in {len(paths)} WAV-Datei(en) ab {os.path.basename(paths[0])}.", "ok")
        self._run_bg("Erzeuge Nachschub …", work, done)

    # ---- Live-Funk (mit Direktverbindung) ----
    def open_live(self):
        """Fenster Live-Funk mit allen Einstellungen (= „Mehr…“ in der Live-Leiste des Hauptfensters)."""
        if not deps.HAS_NP:
            self._fail("Live-Funk", ValueError(NUMPY_HINT)); return
        self.quick.more()

    open_link = open_live                 # 3.5: eigenes Fenster „Direktverbindung“ – jetzt Teil von „Live-Funk“

    def _live_elsewhere(self, who) -> str:
        """Benutzt schon ein anderes Live-Fenster die Soundkarte?"""
        if who is not self._live and self._live is not None and self._live.running():
            return "Fenster „Live-Funk“"
        return ""

    def show_help(self, chapter: int = None):
        """Hilfe & Dokumentation: Kapitel-Auswahl, Suche, Teile (TEIL A–E) und Kapitel als Überschriften."""
        t = tk.Toplevel(self); t.title(f"Hilfe & Dokumentation — Tropfen {VERSION} (Stand {stand_text()})"); t.geometry("1020x840")
        text = HELP_TEXT
        if i18n.LANG != "de":                                     # (38) andere Sprache: englische Hilfe
            from tropfen.gui.help_en import HELP_TEXT_EN
            text = HELP_TEXT_EN
        lines = text.strip("\n").split("\n")
        if getattr(tk, "TKWEB", False): lines = help_reflow(lines)     # Android: Absätze statt fester Zeilen
        if i18n.LANG not in ("de", "en"):
            ttk.Label(t, text="Die Hilfe gibt es auf Deutsch und Englisch.").pack(anchor="w", padx=8, pady=(6, 0))
        # Kopfleiste: Kapitel springen, Suchen
        bar = ttk.Frame(t); bar.pack(fill="x", padx=8, pady=(6, 2))
        ttk.Label(bar, text="Kapitel:").pack(side="left")
        chap = tk.StringVar(value="")
        box = ttk.Combobox(bar, textvariable=chap, state="readonly", width=52)
        box.pack(side="left", padx=(4, 12))
        ttk.Label(bar, text="Suchen:").pack(side="left")
        q = tk.StringVar(value="")
        ent = ttk.Entry(bar, textvariable=q, width=22); ent.pack(side="left", padx=4)
        found = tk.StringVar(value="")
        body = ttk.Frame(t); body.pack(fill="both", expand=True)
        sb = ttk.Scrollbar(body, orient="vertical")
        txt = tk.Text(body, wrap="word", yscrollcommand=sb.set, padx=14, pady=8, font=("Segoe UI", 10))
        sb.configure(command=txt.yview); sb.pack(side="right", fill="y"); txt.pack(fill="both", expand=True)
        txt.tag_configure("h1", font=("Segoe UI", 16, "bold"), spacing1=6, spacing3=8)
        txt.tag_configure("part", font=("Segoe UI", 13, "bold"), foreground="#1f4fa0", spacing1=18, spacing3=4)
        txt.tag_configure("h2", font=("Segoe UI", 12, "bold"), spacing1=12, spacing3=3)
        txt.tag_configure("code", font=("Consolas", 9))
        txt.tag_configure("hit", background="#ffe066")
        heads = []                                               # (Beschriftung, Zeile)
        for i, line in enumerate(lines, start=1):
            num = line.partition(". ")[0]
            if line.startswith("TROPFEN"): tag = "h1"
            elif line.startswith(("TEIL ", "PART ")): tag = "part"; heads.append(("— " + line + " —", i))
            elif num.isdigit() and line[:1].isdigit(): tag = "h2"; heads.append((line, i))
            elif line.startswith("    |"): tag = "code"
            else: tag = None
            txt.insert("end", line + "\n", tag or ())
        txt.configure(state="disabled")
        box.configure(values=[h for h, _i in heads])

        def go(_e=None):
            for h, i in heads:
                if h == chap.get():
                    txt.see("end"); txt.see(f"{i}.0"); break
        box.bind("<<ComboboxSelected>>", go)
        pos = {"i": "1.0"}

        def find(_e=None):
            s = q.get().strip()
            txt.tag_remove("hit", "1.0", "end")
            if not s: found.set(""); return
            i = txt.search(s, pos["i"], stopindex="end", nocase=True)
            if not i:
                i = txt.search(s, "1.0", stopindex="end", nocase=True)
            if not i:
                found.set("nicht gefunden"); return
            end = f"{i}+{len(s)}c"
            txt.tag_add("hit", i, end); txt.see(i); pos["i"] = end
            n = len([1 for ln in lines if s.lower() in ln.lower()])
            found.set(f"{n} Zeilen – Enter = weiter")
        ent.bind("<Return>", find)
        ttk.Button(bar, text="Suchen", command=find).pack(side="left", padx=4)
        ttk.Label(bar, textvariable=found, foreground="#555555").pack(side="left", padx=6)
        ttk.Button(bar, text="↑ Inhalt", command=lambda: txt.see("1.0")).pack(side="right")
        if chapter:
            for h, i in heads:
                if h.startswith(f"{chapter}. "):
                    chap.set(h); t.after(100, go); break
        return t

def _warm_up():
    try:
        from tropfen.audio.live import warm_up
        warm_up()
    except Exception:
        pass                                              # nur eine Beschleunigung


def _looks_like_code(text: str) -> bool:
    """Tropfen-Geheimtext (S2/S3: QWERTZ32, lang) oder S1 (Symbol-Alphabet)?"""
    import re
    t = "".join(text.split())
    if len(t) >= 60 and re.fullmatch(r"[qwertzuiopasdfghjklyxcvbnm234567]+", t, re.I): return True
    from tropfen.core.s1 import RESERVED_CHARS
    return sum(1 for c in t if c in RESERVED_CHARS) >= max(3, len(t) // 3)


CURRENT = None


def _qr_link(text: str) -> bool:
    from tropfen.data import qrbund
    return qrbund.looks_like(text.strip()) and len(text) < 8000


def setup_language(code=None):
    """(3.9) Sprache vor dem Aufbau der Oberfläche setzen und an Tk hängen."""
    try:
        i18n.set_language(code or load_config().get("sprache", "auto"))
        i18n.install_tk(tk, ttk, messagebox, filedialog, simpledialog)
    except Exception:
        pass


def run(view=None, open_paths=None, verb="--oeffnen"):
    """Startet die Oberfläche (Doppelklick auf Tropfen.pyw oder python -m tropfen). Seit 3.7 gibt es nur noch eine
       Ansicht; view wird für alte Aufrufe (--einfach / --erweitert) angenommen und nicht mehr gebraucht."""
    if not _HAS_TK:
        sys.exit("tkinter fehlt – unter Linux z. B.: sudo apt install python3-tk")
    try:
        setup_language()
        app = App()
        global CURRENT
        CURRENT = app
        if open_paths: app.after(400, lambda: app.open_paths(open_paths, verb))
        if sys.platform == "darwin":                              # (3.9.7) Doppelklick auf .trpf oder aufs Dock-Symbol gezogen
            try: app.createcommand("::tk::mac::OpenDocument", lambda *p: app.after(200, lambda: app.open_paths(list(p))))
            except tk.TclError: pass
        app.mainloop()
    except Exception:
        import traceback
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("Startfehler", traceback.format_exc())
