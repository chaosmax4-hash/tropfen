"""Anwendungs-Schicht: Tk-Oberfläche."""
import datetime, math, os, sys, threading, time
from typing import Optional
from tropfen import deps
from tropfen.deps import NUMPY_HINT
from tropfen.app.jobs import (DEFAULT_EXTRA3, DEFAULT_MASTER1, DEFAULT_MASTER2, DEFAULT_MASTER3, sieht_nach_code, unter_vielen,
    encode_job, file_plan, load_audio_message, text_plan)
from tropfen.app.ofdm_settings import (DECODER_LABELS, OFDM_DEFAULT, OFDM_LEVEL_LABELS, OFDM_MOD_LABELS,
    OFDM_PROF_LABELS, check_ofdm_settings, ofdm_wav_text)
from tropfen.app.radio import (file_radio_payload, load_recordings, load_summary, message_signals, more_signals,
    save_received_file, test_reply_wav, wav_names)
from tropfen.audio.presets import HAND_STUFEN, hand_text
from tropfen.audio.session import ITYPE_BUNDLE, ITYPE_FILE, ITYPE_RAW, ITYPE_TEXT, SessionCollector
from tropfen.audio.channeltest import report_rec, report_text
from tropfen.core.fehlerschutz import STANDARD as FEHLERSCHUTZ
from tropfen.core.filecrypt import FILE_EXT, decrypt_file, encrypt_file, peek_file
from tropfen.core import angaben, signatur, zusatz
from tropfen.data import kontakte, lwbunde, protokoll, reise, signaturen, tresor
from tropfen.gui import bausteine as B, mass, protokolldlg, signdlg, syncdlg, theme, tresordlg
from tropfen.data.config import SCHEMA, load_config, save_config
from tropfen.data.filetypes import detect_file, human_size, typ_text
from tropfen.errors import Cancelled, DecodeError, Verfallen, klartext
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
from tropfen.data.fileio import OHNE_RECHTE, write_private_file
from tropfen import resources
from tropfen.textutil import _de, fmt_level
from tropfen.version import VERSION, stand_text, STAND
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
STUFEN = {3: "S1 + S2 + S3 – höchste Sicherheit", 2: "S1 + S2 – schnell und stark", 1: "S1 – nur Tarnung"}
FARBEN = {"system": "Wie Windows / System", "hell": "Hell", "dunkel": "Dunkel"}
# Seite „Dateien“: Stufen aus core/fehlerschutz.py, die gleichen wie beim Ton
DATEI_SCHUTZ = {0: "aus", 1: "5/6 – 20 % größer (Standard)", 2: "3/4 – 33 % größer", 3: "2/3 – 50 % größer", 4: "1/2 – doppelt so groß", 5: "1/3 – dreimal so groß"}
DATEI_TEILE = {0: "nein", 18: "je 18 MB (E-Mail)", 20: "je 20 MB (Discord)", 50: "je 50 MB (Discord mit Nitro Basic)", 100: "je 100 MB",
               1000: "je 1000 MB (Discord mit Nitro)", 4000: "je 4 GB (USB-Stick mit FAT32)"}
GUELTIG = tuple(angaben.GUELTIG)                              # wie lange sich eine Nachricht oder Datei öffnen lässt (core/angaben.py)
DATEI_STUFE = {0: "S1 + S2 + S3 – bei Dateien immer", 1: "S1 + S2 + S3 + Zusatz-Schichten", 2: "S1 + S2 + S3 + neun Zusatz-Schichten"}
ANSICHT = ("alle Funktionen", "einfach: nur Nachrichten, Dateien und Laufwerke")       # (3.9.7) Nummer = einfach an?
UPDATES = {"auto": "von selbst laden und einspielen", "hinweis": "nur Bescheid sagen", "aus": "aus"}


def _wav_tempi(ri: int) -> list:
    return [hand_text(k, ri) for k in range(1, len(HAND_STUFEN) + 1)]


BUND_STANDARD, BUND_EIGEN = "Standard (öffentlich bekannt)", "eigene Eingabe (nicht gespeichert)"


# Fehlermeldung -> Kapitel der Hilfe: das erste Wort, das im Satz oder im Titel vorkommt; sonst „Meldungen und was sie bedeuten“
_KAPITEL_SATZ = ((23, "numpy"), (20, "Schlüsselbund passt"), (20, "Prüfsumme"), (20, "Unterschrift"), (20, "Es fehl"), (7, "beschädigt"))
_KAPITEL_TITEL = ((9, "QR"), (11, "koppeln"), (11, "Sync"), (9, "aufteilen"), (9, "Schlüsselbund"), (9, "Zusatzschlüssel"), (7, "prüfen"), (7, "Reparieren"),
                  (7, "Retten"), (8, "Laufwerk"), (14, "Kanaltest"), (14, "WAV"), (12, "Funk"), (12, "Live"), (17, "Rechtsklick"), (6, "Datei"), (6, "Ordner"),
                  (6, "Bild"), (5, "schlüsseln"))


def hilfe_kapitel(titel: str, satz: str) -> int:
    """Welches Kapitel der Hilfe zu dieser Fehlermeldung passt (deutscher Titel und deutscher Satz, vor dem Übersetzen)."""
    return next((k for text, liste in ((satz, _KAPITEL_SATZ), (titel, _KAPITEL_TITEL)) for k, wort in liste if wort in text), 20)


class App(_TkBase):
    """Hauptfenster: oben die Reiter, in der Mitte die gewählte Seite, unten immer sichtbar Status, Fortschritt und „Abbrechen“."""

    def __init__(self):
        super().__init__()
        B.hauptfenster(self)
        self._config = load_config()
        self._ui = {"mode": self._config.get("ui_modus", "system"), "scale": float(self._config.get("ui_scale", 1.0)),
                    "contrast": bool(self._config.get("ui_kontrast", False))}
        theme.start(self, self._ui["mode"], self._ui["scale"], self._ui["contrast"])      # vor dem ersten Widget: nichts blitzt auf
        self.title(f"Tropfen {VERSION}")
        mass.groesse(self, 1120, 880, mindest=(560, 440))
        mass.wieder(self, self._config.get("geometry", "")); mass.beobachten(self)      # (3.9.7) Größe und Lage vom letzten Mal
        self._wav_state = None            # {"primary": bits, "cands": [...]} nach WAV-Laden
        self._busy_flag = False
        self._buttons = []                # gesperrt, solange ein Auftrag läuft
        self._generated = set()           # nur diese Werte hat Tropfen selbst gewürfelt -> exakte Stärkeangabe
        self._job = None                  # laufender Auftrag (Fortschritt, Abbruch)
        self._collector = SessionCollector()   # Funk-Sitzungen: Pakete sammeln über mehrere Ladevorgänge
        self._last_session = None         # (OutSession, Einstellungen) der letzten gesendeten Sitzung -> Nachschub
        from tropfen.data.autobund import auto_dir
        self._auto_dir = auto_dir()       # (3.6) Ordner des automatischen Schlüsselbunds (= Einstellungsordner)
        self._live = None                 # Fenster Live-Funk (mit Direktverbindung, seit 3.6 ein Fenster)
        self._fp_want = None              # (3.9.7, E4) Prüfwert, dessen Fingerabdruck gerade angezeigt werden soll
        self._fp_job = None; self._fp_busy = False
        self._scrollers = {}              # Fenster -> scrollbarer Canvas (Mausrad)
        self._closing = False             # (3.6) Programmende läuft (Verbindungen werden noch ordentlich getrennt)
        self._zu_danach = False           # der laufende Auftrag wird abgebrochen, dann schließt sich Tropfen
        self.ueberall, self._ganz_zu, self._neben_uhr = None, False, []      # (3.9.7) gui/leiste.py; „Beenden“ am Symbol: nicht nur verstecken; dabei versteckte Fenster
        self._busy_hooks = []             # Zusatz-Anzeigen: Knöpfe sperren, solange ein Auftrag läuft
        self._status_hooks = []           # Zusatz-Anzeigen: Farbe der Statuszeile
        self._bund_pw = None              # Prüfwert des eingesetzten gespeicherten Schlüsselbunds: von Hand geändert → Name weg
        self._setzt = False               # mehrere Schlüssel werden auf einmal eingesetzt (nur einmal auswerten)
        from tropfen.gui.serverdlg import Dienst
        self.sync_server = Dienst()       # (3.9.7) eigener Sync-Server auf diesem PC (gui/serverdlg.py)
        self.ansicht = B.Ansicht(self._config.get("einfach") is True)      # (3.9.7) einfache Ansicht: Was nur für Fortgeschrittene ist, meldet sich dort an
        self._variablen()
        self._bauen()
        self._starten()

    # ---------------------------------------------------------------- Aufbau
    def _variablen(self):
        """Alles, was sich mehrere Seiten teilen."""
        c = self._config
        self.master1, self.master2 = tk.StringVar(value=DEFAULT_MASTER1), tk.StringVar(value=DEFAULT_MASTER2)
        self.master3, self.extra3 = tk.StringVar(value=DEFAULT_MASTER3), tk.StringVar(value=DEFAULT_EXTRA3)
        self.fingerprint = tk.StringVar(value="")
        self.kontakt = tk.StringVar(value=""); self.kontakt_boxen = []
        self.kontakt_txt = tk.StringVar(value="")
        self.until = tk.IntVar(value=3)                            # (3.8.5) Standard: S3
        self.until_wahl = tk.StringVar(value=STUFEN[3])
        self.warnung = tk.StringVar(value="")                      # Schlüssel öffentlich/schwach, Stufe 1
        self.status = tk.StringVar(value="Bereit.")
        self.inFormat, self.outFormat = tk.StringVar(value="auto"), tk.StringVar(value="text")
        self.audio_mode = tk.StringVar(value="ofdm" if deps.HAS_NP else "bfsk")
        self.cal_active, self.cal_human = tk.BooleanVar(value=False), tk.StringVar(value="")
        self.bitInvert, self.bitReverse = tk.BooleanVar(value=False), tk.BooleanVar(value=False)
        self.auto_fix = tk.BooleanVar(value=True)
        self.zusatz = tk.IntVar(value=zusatz.satz(c.get("zusatz_schichten", 0)))        # Zusatz-Schichten über S3 (core/zusatz.py): 0, 1 oder 2
        self.datei_stufe = tk.StringVar(value=DATEI_STUFE[self.zusatz.get()])
        self._ergebnis_geheim = False                              # steht im Ergebnis-Feld Klartext (True) oder ein Code?
        self.bundle_extras = tk.BooleanVar(value=True)
        # (3.8.5) Ton-Dateien: Tempo-Stufe (Band × Modulation) + Fehlerschutz (Coderate, Standard 1/2) – keine Funk-Arten
        ri0 = c.get("wav_cr", 0) if c.get("wav_cr") in range(len(WAV_CR)) else 0
        self.wav_cr = tk.StringVar(value=WAV_CR[ri0])
        k0 = c.get("wav_stufe", 6) if isinstance(c.get("wav_stufe"), int) else 6
        self.tempo = tk.StringVar(value=_wav_tempi(ri0)[max(1, min(len(HAND_STUFEN), k0)) - 1])
        self.result_path = None

    def _bauen(self):
        kopf = ttk.Frame(self, style="Seite.TFrame", padding=(14, 10, 14, 6)); kopf.pack(fill="x")
        fuss = ttk.Frame(self, style="Seite.TFrame", padding=(16, 8, 16, 10)); fuss.pack(side="bottom", fill="x")
        mitte = ttk.Frame(self); mitte.pack(fill="both", expand=True)
        B.rad_binden(self, self._on_wheel)
        self._fuss(fuss)
        self._leinwaende, seiten = {}, []                          # am PC rollt jede Seite für sich, am Handy alle in derselben Fläche
        if not B.echt(): innen, self._canvas = B.roller(mitte, self, polster=(16, 14))
        for name, titel, bau in (
                ("text", "Nachricht", self._seite_text), ("datei", "Dateien", self._seite_datei), ("laufwerke", "Laufwerke", self._seite_laufwerke),
                ("schluessel", "Schlüssel", self._seite_schluessel), ("ton", "Ton", self._seite_ton), ("einstellungen", "Einstellungen", self._seite_einstellungen)):
            if B.echt():
                seite = ttk.Frame(mitte); inhalt, self._canvas = B.roller(seite, self, polster=(16, 14)); self._leinwaende[name] = self._canvas
            else: seite = inhalt = ttk.Frame(innen)
            bau(inhalt); seiten.append((name, titel, seite))
            if name != "ton":
                z = B.Fluss(inhalt); z.pack(fill="x", pady=(4, 0)); self.ansicht.nur_einfach(z); z.dazu(ttk.Label(z, text="Einfache Ansicht: Hier ist nicht alles zu sehen.", foreground=theme.farbe("mut")), mit=True)
                z.dazu(ttk.Button(z, text="Alle Funktionen zeigen", style="Still.TButton", command=lambda: self.ansicht_um(False)))
        self.reiter = r = B.Reiter(kopf, seiten, beim_wechsel=self._foto_schutz, vorher=self._seite_vorher, style="Seite.TFrame")
        r.pack(fill="x")
        r.dazu(ttk.Button(r, text="Sperren", style="Reiter.TButton", command=lambda: self.wache.sperren()), rechts=True)
        r.dazu(ttk.Button(r, text="Hilfe", style="Reiter.TButton", command=self.show_help), rechts=True)
        self.ansicht.nur_alles(r.knoepfe["ton"], zeile=r)
        r.zeige("text")

    def _seite_vorher(self, name: str):
        """Die Seite ist gleich zu sehen: nach oben rollen, Inhalt auffrischen, Schlüssel vor Bildschirmfotos schützen (danach macht es _foto_schutz)."""
        self._canvas = self._leinwaende.get(name, self._canvas)
        try: self._canvas.yview_moveto(0.0)
        except Exception: pass
        self.ansicht.setzen()                                      # was inzwischen benutzt wird, ist auch in der einfachen Ansicht zu sehen
        if name == "einstellungen": self._sicherheit_zeigen()
        if name == "schluessel": self._foto_schutz(name)

    def _foto_schutz(self, seite: str = None):
        """Hauptfenster auf Bildschirmfotos verbergen, solange darin Schlüssel lesbar sind (Seite „Schlüssel“)."""
        from tropfen.gui import wache
        an = (seite or self.reiter.offen) == "schluessel" and self.zeigen_an.get() and self._config.get("kein_foto", True)
        if an != getattr(self, "_foto_an", False): self._foto_an = an; wache.kein_foto(self, an)

    def _knopf(self, zeile, txt: str, cmd, stil: str = "TButton", sperren: bool = True, **kw):
        """Knopf in eine umbrechende Zeile setzen; sperren=True: während eines Auftrags nicht drückbar."""
        b = zeile.dazu(ttk.Button(zeile, text=txt, command=cmd, style=stil), **kw)
        if sperren: self._buttons.append(b)
        return b

    def _wahlen(self, zeile, var, paare):
        """Radioknöpfe [(Wert, Aufschrift), …]"""
        return [zeile.dazu(ttk.Radiobutton(zeile, text=txt, value=wert, variable=var), links=12) for wert, txt in paare]

    def _fuss(self, f):
        """Immer sichtbar: Status in Klartext, bei Aufträgen Fortschritt, Restzeit und „Abbrechen“."""
        self.status_lbl = B.text(f, textvariable=self.status, style="Seite.TLabel"); self.status_lbl.pack(fill="x")
        # (GPT/Grok UI) immer zu sehen: womit gerade verschlüsselt wird. Ein Klick führt zur Seite „Schlüssel“
        self.zustand_txt = tk.StringVar(value="")
        z = B.text(f, textvariable=self.zustand_txt, rolle="mut", style="Seite.TLabel", art="klein"); z.pack(side="bottom", fill="x", pady=(4, 0))
        z.bind("<Button-1>", lambda _e: self.reiter.zeige("schluessel"))
        for v in (self.kontakt, self.until_wahl): v.trace_add("write", lambda *_a: self._zustand_zeigen())
        self._lauf = l = ttk.Frame(f, style="Seite.TFrame")
        self.progress, self.progress_txt = tk.DoubleVar(value=0.0), tk.StringVar(value="")
        self.cancel_btn = ttk.Button(l, text="Abbrechen", command=self.cancel_job, state="disabled")
        self.cancel_btn.pack(side="right", padx=(6, 0))
        self.pause_btn = ttk.Button(l, text="Pause", command=self.pause_job, state="disabled"); self.pause_btn.pack(side="right", padx=(10, 0))
        ttk.Progressbar(l, variable=self.progress, maximum=1.0, length=240).pack(side="left", padx=(0, 10))
        ttk.Label(l, textvariable=self.progress_txt, style="Seite.TLabel").pack(side="left", fill="x", expand=True)

    def _zustand_zeigen(self):
        """Fußzeile: Schlüsselbund, Schutz und ob die gespeicherten Schlüsselbunde auf diesem Gerät geschützt sind."""
        try: schutz = {"aus": "nicht geschützt", "zu": "gesperrt", "offen": "geschützt, gerade offen"}[tresor.zustand(self._auto_dir)]
        except (ValueError, OSError): schutz = "nicht lesbar"
        name = self._bund_name() or _t(self.kontakt.get() or BUND_STANDARD)
        s = (f"{_t('Schlüsselbund:')} {name}  ·  {_t('Schutz:')} {' + '.join(('S1', 'S2', 'S3')[:self._until_val()])}  ·  "
             f"{_t('Schlüsselbunde auf diesem Gerät:')} {_t(schutz)}")
        if self.zustand_txt.get() != s: self.zustand_txt.set(i18n.Text(s, s))

    def _wahl_zeile(self, eltern, dateien: bool = False):
        """„Schlüsselbund … Schutz …“ – auf den Seiten Nachricht und Dateien. Die Stufe gilt nur für Nachrichten: Dateien gehen immer
           durch S1, S2 und S3 (Teng, 23.12.)."""
        z = B.Fluss(eltern); z.pack(fill="x")
        z.dazu(ttk.Label(z, text="Schlüsselbund:"), mit=True)
        self._kontakt_wahl(z, 26)
        l = z.dazu(ttk.Label(z, text="Schutz:"), links=16, mit=True)
        if dateien: z.dazu(ttk.Label(z, textvariable=self.datei_stufe))
        else:
            self.ansicht.nur_alles(l, z.dazu(ttk.Combobox(z, textvariable=self.until_wahl, values=list(STUFEN.values()), state="readonly", width=33)), zeile=z, aktiv=lambda: self._until_val() != 3)
            self.text_gueltig = tk.StringVar(value=GUELTIG[0]); self._gueltig_wahl(z, self.text_gueltig)
        B.meldung(eltern, self.warnung, "warn", pady=(6, 0))

    def _gueltig_wahl(self, z, var):
        """„Gültig: …“ – wird nie gemerkt: Eine Frist soll man jedes Mal bewusst wollen."""
        l = z.dazu(ttk.Label(z, text="Gültig:"), links=16, mit=True)
        self.ansicht.nur_alles(l, z.dazu(ttk.Combobox(z, textvariable=var, values=list(GUELTIG), state="readonly", width=17)), zeile=z, aktiv=lambda: var.get() != GUELTIG[0])

    def _kontakt_wahl(self, z, breite: int):
        box = z.dazu(ttk.Combobox(z, textvariable=self.kontakt, state="readonly", width=breite))
        box.bind("<<ComboboxSelected>>", lambda e: self.kontakt_use())
        self.kontakt_boxen.append(box); self.kontakt_box = box

    # ---- Seite „Nachricht“
    def _seite_text(self, s):
        self._wahl_zeile(s)
        ttk.Label(s, text="Dein Text – oder ein Tropfen-Code, den du entschlüsseln willst:").pack(anchor="w", pady=(10, 4))
        self.input = tk.Text(s, height=5, wrap="word", font=theme.schrift("eingabe"), undo=True); self.input.pack(fill="x")
        z = B.Fluss(s); z.pack(fill="x", pady=(8, 12))
        self._knopf(z, "Verschlüsseln", self.on_encode, "Haupt.TButton")
        self._knopf(z, "Entschlüsseln", self.on_decode)
        self._knopf(z, "Einfügen und entschlüsseln", self.paste_decrypt)
        self.ansicht.nur_alles(self._knopf(z, "Laden…", self.load_in), zeile=z)
        self._knopf(z, "Leeren", self.input_clear, "Still.TButton", rechts=True)
        ttk.Label(s, text="Ergebnis:").pack(anchor="w", pady=(0, 4))
        self.output = tk.Text(s, height=5, wrap="word", font=theme.schrift("eingabe")); self.output.pack(fill="x")
        r = ttk.Frame(s); r.pack(fill="x"); self.sig_text = signdlg.SigZeile(self, r)      # (3.9.7) von wem ist die Nachricht?
        z = B.Fluss(s); z.pack(fill="x", pady=(8, 14))
        self._knopf(z, "Kopieren", self.copy_out)
        self._knopf(z, "Speichern…", self.save_out)
        l = z.dazu(ttk.Label(z, text="Verschlüsseln als:"), links=20, mit=True)
        self.ansicht.nur_alles(l, *self._wahlen(z, self.outFormat, (("text", "Text"), ("wav", "Ton-Datei (WAV)"), ("bin", "Bits (0/1)"))), zeile=z, aktiv=lambda: self.outFormat.get() != "text")
        from tropfen.gui.quicklive import QuickLive
        self.quick = QuickLive(self, s)                            # (3.7) Live-Funk gleich unter der Nachricht
        self.quick.frame.pack(fill="x"); self.ansicht.nur_alles(self.quick.frame, aktiv=lambda: self._live is not None)

    # ---- Seite „Dateien“
    def _seite_datei(self, s):
        self._wahl_zeile(s, dateien=True)
        k = B.karte(s, "Verschlüsseln", pady=(12, 12))
        z = B.Fluss(k); z.pack(fill="x")
        self._knopf(z, "Datei verschlüsseln…", self.file_encrypt, "Haupt.TButton")
        self._knopf(z, "Ordner verschlüsseln…", self.folder_encrypt)
        B.hinweis(k, _t("Jede Art und Größe, auch viele Gigabyte. Heraus kommt eine Datei mit der Endung .trpf; Name, Größe und Datum stecken "
                        "verschlüsselt mit darin.") + " " + _t("Noch schneller: in einer anderen App auf „Teilen“ und dann auf „Tropfen“ tippen."
                                                                if mass.web() else "Noch schneller: Dateien oder Ordner auf dieses Fenster ziehen."), pady=(8, 0))
        nur, z = self.ansicht.nur_alles, B.Fluss(k); z.pack(fill="x", pady=(8, 0)); nur(z, aktiv=lambda: self.original_weg.get() or self.datei_teile.get() != DATEI_TEILE[0])
        z.dazu(ttk.Label(z, text="Fehlerschutz:"), mit=True)
        self.datei_schutz = tk.StringVar(value=DATEI_SCHUTZ[self._config.get("datei_schutz", FEHLERSCHUTZ)])
        cb = z.dazu(ttk.Combobox(z, textvariable=self.datei_schutz, values=list(DATEI_SCHUTZ.values()), state="readonly", width=30))
        cb.bind("<<ComboboxSelected>>", lambda _e: self._schutz_merken())
        z.dazu(ttk.Label(z, text="In Teile aufteilen:"), links=16, mit=True)
        self.datei_teile = tk.StringVar(value=DATEI_TEILE[self._config.get("datei_teile", 0)])
        cb = z.dazu(ttk.Combobox(z, textvariable=self.datei_teile, values=list(DATEI_TEILE.values()), state="readonly", width=32))
        cb.bind("<<ComboboxSelected>>", lambda _e: self._teile_merken())
        self.original_weg = tk.BooleanVar(value=False)             # nie gemerkt: Löschen soll man jedes Mal bewusst wollen
        z.dazu(ttk.Checkbutton(z, text="Originale danach löschen", variable=self.original_weg), links=16)
        nur(B.hinweis(k, "Mit Fehlerschutz repariert Tropfen kaputte Stellen beim Öffnen von selbst, zum Beispiel nach einem abgebrochenen Download oder "
                     "auf einem alten USB-Stick. Die Datei wird dafür größer. Aufgeteilte Dateien öffnest du mit irgendeinem Teil; die anderen "
                     "müssen im selben Ordner liegen.", pady=(6, 0)))
        z = B.Fluss(k); z.pack(fill="x", pady=(8, 0)); nur(z, aktiv=lambda: self.datei_mehr or self.datei_gueltig.get() != GUELTIG[0] or self.datei_fuellen.get())
        self.datei_mehr, self.mehr_txt = [], tk.StringVar(value=_t("Auch für andere…"))
        self._buttons.append(z.dazu(ttk.Button(z, textvariable=self.mehr_txt, command=self.mehr_open)))
        self.datei_gueltig = tk.StringVar(value=GUELTIG[0]); self._gueltig_wahl(z, self.datei_gueltig)
        self.datei_fuellen = tk.BooleanVar(value=self._config.get("datei_fuellen", False) is True)
        z.dazu(ttk.Checkbutton(z, text="Größe verbergen", variable=self.datei_fuellen, command=self._fuellen_merken), links=16)
        self.datei_notiz = tk.StringVar(value=""); nur(B.feldzeile(k, "Notiz dazu:", self.datei_notiz, 60, 11, pady=(8, 0))[0], aktiv=lambda: self.datei_notiz.get())
        nur(B.hinweis(k, "„Auch für andere…“: Mehrere Personen öffnen dieselbe Datei, jede mit ihrem eigenen Schlüsselbund. „Gültig“: Danach öffnet Tropfen sie "
                     "nicht mehr – wer den Inhalt gesehen hat, kann ihn aber behalten. „Größe verbergen“: Von außen sieht man nur noch ungefähr, wie groß "
                     "sie ist. Die Notiz liest der Empfänger nach dem Öffnen.", pady=(6, 0)))
        k = B.karte(s, "Entschlüsseln")
        z = B.Fluss(k); z.pack(fill="x")
        self._knopf(z, "Datei entschlüsseln…", self.file_decrypt, "Haupt.TButton")
        self._knopf(z, "Dateien prüfen…", self.pruefen_open)
        B.hinweis(k, "Öffnet .trpf-Dateien und Bilder, in denen eine Datei versteckt ist. „Dateien prüfen“ sagt dir, ob sie heil sind und welcher "
                     "Schlüsselbund passt – ohne etwas zu verändern.", pady=(8, 0))
        k = nur(B.karte(s, "Schlüsselbund wechseln"))
        z = B.Fluss(k); z.pack(fill="x")
        self._knopf(z, "Dateien umschlüsseln…", self.umschluesseln)
        self._knopf(z, "Ganzen Ordner umschlüsseln…", lambda: self.umschluesseln(True))
        B.hinweis(k, "Schon verschlüsselte Dateien bekommen den Schlüsselbund, der oben gewählt ist – zum Beispiel, wenn jemand den alten kennt, der ihn "
                     "nicht mehr haben soll. Der alte muss noch gespeichert sein. Auf die Platte kommt dabei nie Klartext.", pady=(8, 0))
        k = nur(B.karte(s, "Verstecken und senden"))
        z = B.Fluss(k); z.pack(fill="x")
        self._knopf(z, "Im Bild verstecken…", self.file_stego)
        self._knopf(z, "Als Ton-Datei für Funk…", self.file_radio)
        B.hinweis(k, "„Im Bild verstecken“ legt die verschlüsselte Datei unsichtbar in ein Foto (ein Fachprogramm kann merken, dass etwas darin "
                     "steckt). „Ton-Datei für Funk“ macht aus kleinen Dateien Töne zum Abspielen – die Gegenstelle nimmt sie auf und lädt sie.",
                  pady=(8, 0))
        self.verlauf = protokolldlg.Verlauf(self, s)
        k = B.karte(s, "Letztes Ergebnis")
        self.file_info = tk.StringVar(value="Noch keine Datei bearbeitet.")
        B.text(k, textvariable=self.file_info).pack(fill="x")
        r = ttk.Frame(k); r.pack(fill="x"); self.sig_datei = signdlg.SigZeile(self, r)
        z = B.Fluss(k); z.pack(fill="x", pady=(8, 0))
        self.result_btn = self._knopf(z, "Im Ordner zeigen", self.result_show, sperren=False)
        self.result_btn.configure(state="disabled")
        from tropfen.gui import winshell as _ws
        _ws.enable_drag_out(self.result_btn, lambda: self.result_path)       # (3.9) auch herausziehbar
        if not mass.web():                                         # Android hat dafür „Teilen → Tropfen“
            k = nur(B.karte(s, "Rechtsklick im Explorer" if sys.platform.startswith("win") else "Rechtsklick im Dateimanager"))
            z = B.Fluss(k); z.pack(fill="x")
            self._knopf(z, "Rechtsklick einstellen…", self.explorer_dialog, sperren=False)
            B.hinweis(k, "Dateien und Ordner mit der rechten Maustaste verschlüsseln, .trpf mit Doppelklick öffnen.", pady=(8, 0))

    # ---- Seite „Laufwerke“
    _OHNE_LAUFWERKE = "Ganze Festplatten und USB-Sticks verschlüsselt Tropfen am PC mit Windows. Handys und macOS lassen Programme keine eigenen Laufwerke einbinden."

    def _seite_laufwerke(self, s):
        if not self._laufwerke_da(): self._karte_laufwerkdatei(s)
        k = B.karte(s, "Laufwerke verschlüsseln – wie BitLocker")
        if not self._laufwerke_da():                               # Handy, macOS: kein Knopf, der nur eine Meldung zeigen könnte
            B.text(k, _t(self._OHNE_LAUFWERKE) + " " + _t("Öffnen kann Tropfen sie hier trotzdem: Stecke den USB-Stick ein. Tropfen zeigt dir dann, was darauf ist, wie bei einer Laufwerk-Datei.")).pack(fill="x")
            z = B.Fluss(k); z.pack(fill="x", pady=(10, 0)); self._knopf(z, "USB-Stick öffnen…", self.stick_open)
            B.hinweis(k, "Wichtig: Android kennt diese Verschlüsselung nicht und will den Stick vielleicht „einrichten“ oder formatieren. Lehne das ab, sonst ist alles darauf gelöscht." if mass.web() else
                         "Wichtig: macOS kennt diese Verschlüsselung nicht und sagt vielleicht, das Volume sei nicht lesbar. Wähle dann „Ignorieren“ oder „Auswerfen“, nie „Initialisieren“ – das löscht alles darauf.", pady=(8, 0)); return
        win = sys.platform.startswith("win")
        B.text(k, "Ganze Festplatten, USB-Sticks, einzelne Ordner oder eine Container-Datei: Jeder Sektor geht durch S1 → S2 → S3. "
                  "Deine Daten bleiben erhalten, das Laufwerk bleibt dabei benutzbar." if win else
                  "Container-Dateien und einzelne Ordner: Jeder Sektor geht durch S1 → S2 → S3. Entsperrt sind sie ein ganz normales "
                  "Laufwerk – am PC mit Linux oder Windows.").pack(fill="x")
        z = B.Fluss(k); z.pack(fill="x", pady=(10, 0))
        self._knopf(z, "Laufwerke öffnen…", self.laufwerke_open, "Haupt.TButton")
        B.hinweis(k, "Es öffnet sich ein eigenes Fenster; Windows fragt dabei nach Administratorrechten. Dort legst du Laufwerke an, "
                     "entsperrst und sperrst sie." if win else "Es öffnet sich ein eigenes Fenster. Beim Entsperren fragt Linux nach deinem "
                     "Passwort.", pady=(8, 0))
        self._karte_laufwerkdatei(s)
        if win:
            k = self.ansicht.nur_alles(B.karte(s, "Zusammen mit BitLocker"))
            B.text(k, "Beides geht: Tropfen über BitLocker (eine Container-Datei auf einem BitLocker-Laufwerk) oder BitLocker auf dem "
                      "Tropfen-Laufwerk. Das Windows-Laufwerk C: selbst kann nur BitLocker verschlüsseln – einzelne Ordner darauf auch "
                      "Tropfen.").pack(fill="x")
            k = self.ansicht.nur_alles(B.karte(s, "Direkt im Explorer"))
            B.text(k, "Rechtsklick auf ein Laufwerk oder einen Ordner → „Tropfen“; Container-Dateien (.tlw) öffnen per Doppelklick.").pack(fill="x")
            z = B.Fluss(k); z.pack(fill="x", pady=(8, 0))
            self._knopf(z, "Rechtsklick einstellen…", self.explorer_dialog, sperren=False)

    def _karte_laufwerkdatei(self, s):
        """(3.9.7) Laufwerk-Dateien ohne Einhängen: überall gleich, ohne Administratorrechte"""
        k = B.karte(s, "Laufwerk-Datei – ein Tresor in einer Datei")
        B.text(k, "Ordner und Dateien liegen zusammen in einer verschlüsselten Datei (.tlw). Tropfen öffnet sie auf jedem Gerät und zeigt, was darin ist: "
                  "ansehen, herausholen, hineinlegen. Am PC geht das auch ohne Administratorrechte.").pack(fill="x")
        z = B.Fluss(k); z.pack(fill="x", pady=(10, 0))
        self._knopf(z, "Laufwerk-Datei öffnen…", self.tlw_open, "Haupt.TButton")
        self._knopf(z, "Neue Laufwerk-Datei…", self.tlw_neu)

    def tlw_open(self, pfad: str = None):
        from tropfen.gui import inhaltdlg
        inhaltdlg.oeffnen(self, pfad)

    def stick_open(self):
        """(3.9.7) Handy und Mac: ganzen USB-Stick öffnen, den Tropfen am PC verschlüsselt hat"""
        from tropfen.gui import inhaltdlg
        inhaltdlg.stick(self)

    def tlw_neu(self):
        from tropfen.gui import inhaltdlg
        inhaltdlg.neu(self)

    # ---- Seite „Schlüssel“
    def _seite_schluessel(self, s):
        k = B.karte(s, "Gespeicherte Schlüsselbunde – einer je Person oder Gruppe")
        z = B.Fluss(k); z.pack(fill="x")
        self._kontakt_wahl(z, 34)
        self._knopf(z, "Neuer Schlüsselbund…", self.bund_neu, "Haupt.TButton", sperren=False)
        self._knopf(z, "Alle anzeigen…", self.bunde_open, sperren=False)
        nur = self.ansicht.nur_alles; eigen = lambda: self.kontakt.get() == BUND_EIGEN      # eigene, nicht gespeicherte Schlüssel: dann braucht man die Felder
        nur(self._knopf(z, "Speichern als…", self.kontakt_save, sperren=False), zeile=z, aktiv=eigen)
        nur(self._knopf(z, "Dateien dazu suchen…", self.zugehoerig_open, sperren=False), zeile=z)
        self._knopf(z, "Löschen…", self.kontakt_delete, sperren=False)
        self.korb_txt = tk.StringVar(value=_t("Papierkorb…"))
        self.korb_zeile, self.korb_btn = z, z.dazu(ttk.Button(z, textvariable=self.korb_txt, command=self.korb_open))
        z = B.Fluss(k); z.pack(fill="x", pady=(8, 0))
        z.dazu(ttk.Label(z, text="Weitergeben:"), mit=True)
        self._knopf(z, "Einmal-QR…", self.qr_open, sperren=False)
        self._knopf(z, "Geräte-Sync…", self.sync_open, sperren=False)
        self._knopf(z, "In Datei speichern…", self.bundle_save)
        self._knopf(z, "Aus Datei laden…", self.bundle_load)
        nur(z.dazu(ttk.Checkbutton(z, text="Kalender und Ton-Einstellungen mit in die Datei", variable=self.bundle_extras)), zeile=z, aktiv=self.cal_active.get)
        z = nur(B.Fluss(k)); z.pack(fill="x", pady=(8, 0))
        z.dazu(ttk.Label(z, text="Für den Notfall:"), mit=True)
        self._knopf(z, "Aufteilen…", self.teile_open, sperren=False)
        self._knopf(z, "Aus Teilen zusammensetzen…", self.zusammen_open, sperren=False)
        self._knopf(z, "Notfallkarte…", self.karte_open, sperren=False)
        nur(B.hinweis(k, "„Aufteilen…“ verteilt den Schlüsselbund auf mehrere Personen, zum Beispiel so, dass 3 von 5 zusammen ihn wiederherstellen können.", pady=(6, 0)))
        B.hinweis(k, "„In Datei speichern…“ schreibt alle Schlüssel lesbar in eine Datei: Wer sie bekommt, kann alles lesen. Sicherer sind "
                     "„Einmal-QR…“ und der Geräte-Sync.", pady=(6, 0))
        z = B.Fluss(k); z.pack(fill="x", pady=(8, 0))              # (3.9.7) wie sie auf dem Gerät liegen, und der Knopf dazu
        self._knopf(z, "Schützen…", self.schutz_open, sperren=False)
        l = z.dazu(ttk.Label(z, textvariable=self.kontakt_txt, foreground=theme.farbe("mut")))
        l.configure(wraplength=640, justify="left")

        k = nur(B.karte(s, "Die Schlüssel – bei beiden müssen alle vier gleich sein"), aktiv=eigen)
        self._strength_lbl, self._geheim_felder = {}, []
        zeilen = (("Master S1", self.master1, "S1", "S1: Tropfens eigenes Alphabet – Wörterbuch, Permutation, Digraphen, 10 Feistel-Runden. Tarnt, schützt "
                   "allein aber nicht."),
                  ("Master S2", self.master2, "S2", "S2: XChaCha20-Poly1305. Für jede Nachricht ein eigener Schlüssel (Argon2id + scrypt + HKDF)."),
                  ("Master S3", self.master3, "S3", "S3: noch einmal XChaCha20-Poly1305 und AES-256, mit einem viel teureren Schlüssel (Argon2id mit 320 MiB)."),
                  ("Zusatzschlüssel", self.extra3, "X", "Gehört zu S3: ein Wort, eine beliebige Datei (z. B. ein Foto) oder leer."))
        for name, var, key, erkl in zeilen:
            z = B.Fluss(k); z.pack(fill="x", pady=(0, 2))
            z.dazu(ttk.Label(z, text=name + ":", width=16), mit=True)
            e = z.dazu(ttk.Entry(z, textvariable=var, width=52), links=0); self._geheim_felder.append(e)
            if key == "X":
                self._knopf(z, "Würfeln", lambda: self._roll(self.extra3, "S3", "Zusatzschlüssel"), sperren=False)
                self._knopf(z, "Aus Datei…", self.extra_from_file, sperren=False)
                self._knopf(z, "Leeren", lambda: self.extra3.set(""), sperren=False)
                self.extra_lbl = z.dazu(ttk.Label(z, text=""))
            else:
                self._knopf(z, "Würfeln", lambda v=var, x=key: self._roll(v, x), sperren=False)
                self._strength_lbl[key] = (z.dazu(ttk.Label(z, text="")), var)
            B.hinweis(k, erkl, pady=(0, 10))
            var.trace_add("write", lambda *a: self._refresh_secrets())
        z = B.Fluss(k); z.pack(fill="x")
        self._knopf(z, "Alle neu würfeln…", self.bundle_generate)
        self.zeigen_an = tk.BooleanVar(value=self._config.get("schluessel_zeigen", True) is not False)
        z.dazu(ttk.Checkbutton(z, text="Schlüssel anzeigen", variable=self.zeigen_an, command=self._geheim_zeigen))
        z.dazu(ttk.Label(z, textvariable=self.fingerprint, font=theme.schrift("mono")), rechts=True)
        B.hinweis(k, "Der Fingerabdruck ist bei beiden gleich, wenn alle Schlüssel stimmen – am besten vorlesen und vergleichen.", pady=(8, 0))
        self._geheim_zeigen(speichern=False)

        k = nur(B.karte(s, "Unterschrift – zeigt, dass etwas wirklich von dir ist"))
        z = B.Fluss(k); z.pack(fill="x")
        self._knopf(z, "Unterschriften…", self.signatur_open, sperren=False)
        self.unterschreiben = tk.BooleanVar(value=self._config.get("unterschreiben", True) is not False)
        self.unterschreiben_btn = z.dazu(ttk.Checkbutton(z, text="Nachrichten und Dateien unterschreiben", variable=self.unterschreiben, command=self._unterschreiben_um))
        self.signatur_txt = tk.StringVar(value=""); l = ttk.Label(k, textvariable=self.signatur_txt, foreground=theme.farbe("mut"), wraplength=mass.px(640), justify="left")
        l.pack(anchor="w", pady=(8, 0))

        k = nur(B.karte(s, "Kalender (Zusatz für S1)"), aktiv=self.cal_active.get)
        z = B.Fluss(k); z.pack(fill="x")
        z.dazu(ttk.Checkbutton(z, text="Kalender benutzen", variable=self.cal_active))
        z.dazu(ttk.Label(z, text="Datum:"), links=16, mit=True)
        z.dazu(ttk.Entry(z, textvariable=self.cal_human, width=16))
        B.hinweis(k, "Das Datum wirkt als weiteres Geheimnis: Nur wer dasselbe Datum einträgt, kann die Nachricht lesen. Leer = heute (beim "
                     "Verschlüsseln). Beispiel: 2026-12-24 oder 24.12.2026.", pady=(8, 0))

    # ---- Seite „Ton“
    def _seite_ton(self, s):
        k = B.karte(s, "Ton-Dateien und Live-Funk")
        z = B.Fluss(k); z.pack(fill="x")
        z.dazu(ttk.Label(z, text="Verfahren:"), mit=True)
        self._wahlen(z, self.audio_mode, (("ofdm", "OFDM-Funkmodem (schnell, empfohlen)"), ("bfsk", "BFSK (einfach, etwa 1 kbit/s)")))
        if not deps.HAS_NP:
            B.text(k, _t("Für OFDM fehlt numpy:") + " " + NUMPY_HINT.split(":", 1)[1].strip(), "err").pack(fill="x")
        # (3.8.5) Tempo-Stufe + Fehlerschutz – setzt Band, Modulation und Coderate; alles Einzelne unter „Details“
        z = B.Fluss(k); z.pack(fill="x", pady=(8, 0))
        z.dazu(ttk.Label(z, text="Tempo der Ton-Datei:"), mit=True)
        self.tempo_box = z.dazu(ttk.Combobox(z, textvariable=self.tempo, values=_wav_tempi(WAV_CR.index(self.wav_cr.get())),
                                             state="readonly", width=36))
        z.dazu(ttk.Label(z, text="Fehlerschutz:"), links=16, mit=True)
        z.dazu(ttk.Combobox(z, textvariable=self.wav_cr, values=list(WAV_CR), state="readonly", width=20))
        self.preset_lbl = B.text(k, rolle="mut"); self.preset_lbl.pack(fill="x", pady=(6, 0))
        z = B.Fluss(k); z.pack(fill="x", pady=(10, 0))
        self.live_test_btn = self._knopf(z, "Qualitätstest (live)", self.quick.test, sperren=False)
        self.show_details = tk.BooleanVar(value=bool(self._config.get("ton_details", False)))
        z.dazu(ttk.Checkbutton(z, text="Alle Einzelwerte zeigen", variable=self.show_details, command=self._toggle_details), rechts=True)
        B.hinweis(k, "Der Qualitätstest misst die Strecke zur Gegenstelle (sie hat Live-Funk an) und stellt das passende Tempo selbst ein.",
                  pady=(6, 0))
        halter = ttk.Frame(s); halter.pack(fill="x")               # bleibt immer da, damit „Einzelwerte“ an ihrer Stelle erscheinen
        self._details = self._ton_details(halter)

        k = B.karte(s, "Bits (für Fortgeschrittene)")
        z = B.Fluss(k); z.pack(fill="x")
        z.dazu(ttk.Label(z, text="Eingabe lesen als:"), mit=True)
        self._wahlen(z, self.inFormat, (("auto", "Automatisch"), ("text", "Text"), ("bin", "Bits (0/1)")))
        z = B.Fluss(k); z.pack(fill="x", pady=(4, 0))
        z.dazu(ttk.Checkbutton(z, text="Invertieren (0 und 1 tauschen)", variable=self.bitInvert))
        z.dazu(ttk.Checkbutton(z, text="Rückwärts (Bits umkehren)", variable=self.bitReverse), links=16)
        ttk.Label(k, text="Die Bits der letzten Nachricht:").pack(anchor="w", pady=(8, 4))
        self.binbuf = tk.Text(k, height=4, wrap="char", font=theme.schrift("mono")); self.binbuf.pack(fill="x")

    def _ton_details(self, eltern):
        """Alle Einzelwerte von OFDM und BFSK, Kanaltest und Nachschub (Haken „Alle Einzelwerte zeigen“)."""
        k = ttk.LabelFrame(eltern, text="Einzelwerte")

        def feld(zeile, name, bau):
            """Beschriftung über dem Feld, beides zusammen umbrechend."""
            f = zeile.dazu(ttk.Frame(zeile), links=12)
            ttk.Label(f, text=name, foreground=theme.farbe("mut")).pack(anchor="w"); bau(f).pack(anchor="w")
        def eingabe(zeile, name, var, w): feld(zeile, name, lambda f: ttk.Entry(f, textvariable=var, width=w))
        def auswahl(zeile, name, var, werte, w): feld(zeile, name, lambda f: ttk.Combobox(f, textvariable=var, values=werte, state="readonly", width=w))
        self.sr, self.bps = tk.StringVar(value="48000"), tk.StringVar(value="1000")
        self.f0, self.f1 = tk.StringVar(value="750"), tk.StringVar(value="2500")
        self.ofdm_prof = tk.StringVar(value=OFDM_PROF_LABELS[OFDM_DEFAULT["pid"]])
        self.ofdm_mod = tk.StringVar(value=OFDM_MOD_LABELS[OFDM_MODS.index(OFDM_DEFAULT["b"])])
        self.ofdm_rate = tk.StringVar(value=OFDM_RATE_NAMES[OFDM_DEFAULT["ri"]])
        self.ofdm_level = tk.StringVar(value=fmt_level(OFDM_DEFAULT["level_db"]))
        self.ofdm_lead = tk.StringVar(value=str(OFDM_DEFAULT["lead_s"]))
        self.ofdm_decoder = tk.StringVar(value=DECODER_LABELS[OFDM_DEFAULT["decoder"]])
        self.frame_s = tk.StringVar(value=f"{OFDM_DEFAULT['frame_s']:g}")
        self.max_wav_s = tk.StringVar(value=f"{OFDM_DEFAULT['max_wav_s']:g}")
        self.extra_pct = tk.StringVar(value=f"{OFDM_DEFAULT['extra_pct']:g}")
        self.spitze = tk.StringVar(value=SPITZE_NAMES[OFDM_DEFAULT["spitze"]])
        ttk.Label(k, text="OFDM", font=theme.schrift("fett")).pack(anchor="w")
        z = B.Fluss(k); z.pack(fill="x")
        auswahl(z, "Band", self.ofdm_prof, OFDM_PROF_LABELS, 30)
        auswahl(z, "Modulation", self.ofdm_mod, OFDM_MOD_LABELS, 24)
        auswahl(z, "Fehlerschutz (Coderate)", self.ofdm_rate, OFDM_RATE_NAMES, 8)
        auswahl(z, "Pegel", self.ofdm_level, OFDM_LEVEL_LABELS, 9)
        eingabe(z, "Vorlauf (s)", self.ofdm_lead, 8)
        auswahl(z, "Spitzenbegrenzung", self.spitze, list(SPITZE_NAMES.values()), 26)
        auswahl(z, "Decoder (Empfang)", self.ofdm_decoder, list(DECODER_LABELS.values()), 32)
        eingabe(z, "Rahmenlänge (s)", self.frame_s, 10)
        eingabe(z, "Länge je WAV (s, 0 = frei)", self.max_wav_s, 14)
        eingabe(z, "Zusatzpakete (%)", self.extra_pct, 12)
        self.ofdm_rate_lbl = B.text(k, rolle="mut"); self.ofdm_rate_lbl.pack(fill="x", pady=(6, 0))
        ttk.Label(k, text="BFSK", font=theme.schrift("fett")).pack(anchor="w", pady=(12, 0))
        z = B.Fluss(k); z.pack(fill="x")
        for name, var in (("Abtastrate (Hz, auch OFDM)", self.sr), ("Bits je Sekunde", self.bps), ("Ton für 0 (Hz)", self.f0), ("Ton für 1 (Hz)", self.f1)):
            eingabe(z, name, var, 14)
        ttk.Checkbutton(k, text="Aufnahmen automatisch messen und Bitfehler korrigieren", variable=self.auto_fix).pack(anchor="w", pady=(6, 0))
        ttk.Label(k, text="Strecke messen ohne Live-Funk", font=theme.schrift("fett")).pack(anchor="w", pady=(12, 4))
        z = B.Fluss(k); z.pack(fill="x")
        self._knopf(z, "Kanaltest-WAV erzeugen…", self.ofdm_test_save)
        self._knopf(z, "Kanaltest auswerten…", self.ofdm_test_eval)
        self._knopf(z, "Nachschub-WAV…", self.more_wav)
        B.hinweis(k, "Die Test-Datei abspielen, beim Empfänger aufnehmen und dort auswerten (Hilfe: „Ton-Dateien“). „Nachschub“ schickt fehlende "
                     "Pakete einer langen Sendung nach.", pady=(6, 0))
        return k

    # ---- Seite „Einstellungen“
    def _seite_einstellungen(self, s):
        k = B.karte(s, "Sicherheit")
        self._sicher = ttk.Frame(k); self._sicher.pack(fill="x")   # gefüllt, sobald die Seite offen ist (_sicherheit_zeigen)

        self._karte_schutz(s)

        k = B.karte(s, "Aussehen und Sprache")
        modi = {m: _t("Wie das System" if m == "system" else n) for m, n in FARBEN.items()}
        self.ui_mode = tk.StringVar(value=modi[self._ui["mode"]])
        z = B.Fluss(k); z.pack(fill="x")
        z.dazu(ttk.Label(z, text="Farben:"), mit=True)
        cb = z.dazu(ttk.Combobox(z, textvariable=self.ui_mode, state="readonly", width=16, values=list(modi.values())))
        cb.bind("<<ComboboxSelected>>", lambda e: self._ui_set(mode={v: x for x, v in modi.items()}[self.ui_mode.get()]))
        z.dazu(ttk.Label(z, text="Schriftgröße:"), links=16, mit=True)
        self._knopf(z, "A−", lambda: self._ui_set(scale=max(0.8, round(self._ui["scale"] - 0.1, 2))), "Klein.TButton", sperren=False)
        self.ui_groesse = tk.StringVar(value=f"{self._ui['scale'] * 100:.0f} %")
        z.dazu(ttk.Label(z, textvariable=self.ui_groesse, width=6, anchor="center"))
        self._knopf(z, "A+", lambda: self._ui_set(scale=min(2.5, round(self._ui["scale"] + 0.1, 2))), "Klein.TButton", sperren=False)
        self.ui_contrast = tk.BooleanVar(value=self._ui["contrast"])
        z.dazu(ttk.Checkbutton(z, text="Hoher Kontrast", variable=self.ui_contrast,
                               command=lambda: self._ui_set(contrast=bool(self.ui_contrast.get()))), links=16)
        # (3.9) Sprache: wie das System, eingebaute Sprachen oder eigene Sprachdatei (gilt nach Neustart)
        self._lang_names = {"auto": _t("Wie das System")} | dict(i18n.available())
        self.ui_lang = tk.StringVar(value=self._lang_names.get(self._config.get("sprache", "auto"), self._lang_names["auto"]))
        z = B.Fluss(k); z.pack(fill="x", pady=(8, 0))
        z.dazu(ttk.Label(z, text=_t("Sprache") + ("" if i18n.LANG == "en" else " / Language") + ":"), mit=True)
        lcb = z.dazu(ttk.Combobox(z, textvariable=self.ui_lang, state="readonly", width=22, values=list(self._lang_names.values())))
        lcb.bind("<<ComboboxSelected>>", lambda e: self._lang_set())
        z = B.Fluss(k); z.pack(fill="x", pady=(8, 0))              # (3.9.7) einfache Ansicht
        z.dazu(ttk.Label(z, text="Ansicht:"), mit=True); self.ansicht_wahl = tk.StringVar(value=_t(ANSICHT[self.ansicht.an]))
        acb = z.dazu(ttk.Combobox(z, textvariable=self.ansicht_wahl, state="readonly", width=48, values=[_t(x) for x in ANSICHT]))
        acb.bind("<<ComboboxSelected>>", lambda e: self.ansicht_um(self.ansicht_wahl.get() == _t(ANSICHT[1])))
        B.hinweis(k, "Die einfache Ansicht versteckt nur Knöpfe und Felder für Fortgeschrittene. Was du dort eingestellt hast und noch gilt, bleibt sichtbar.", pady=(2, 0))

        k = B.karte(s, "Updates")
        z = B.Fluss(k); z.pack(fill="x")
        self.upd_wahl = tk.StringVar(value=UPDATES[self._config.get("updates", "auto")])
        z.dazu(ttk.Label(z, text="Neue Versionen:"), mit=True)
        ucb = z.dazu(ttk.Combobox(z, textvariable=self.upd_wahl, state="readonly", width=30, values=list(UPDATES.values())))
        ucb.bind("<<ComboboxSelected>>", lambda e: self._updates_set())
        self._knopf(z, "Jetzt nach Updates suchen", lambda: self.update_check(force=True), sperren=False)
        B.text(k, _t(f"Installiert: Tropfen {VERSION}, Stand {stand_text()}."), "mut").pack(fill="x", pady=(8, 0))

        k = self.ansicht.nur_alles(B.karte(s, "Erweiterungen und mehr"))
        z = B.Fluss(k); z.pack(fill="x")
        if not mass.web():
            self._knopf(z, "Browser-Erweiterung…", self.browser_dialog, sperren=False)
            self._knopf(z, "Rechtsklick einstellen…", self.explorer_dialog, sperren=False)
            self._knopf(z, "Reisemodus…", self.reise_open, sperren=False)
        self._knopf(z, "Erweiterungen…", self.ext_open, sperren=False)
        self._knopf(z, "Für andere Geräte…", lambda: B.webseite("https://chaosmax4-hash.github.io/tropfen/#einstellungen", self), sperren=False)
        self._knopf(z, "Hilfe öffnen", self.show_help, sperren=False)
        s1_ok = _HAS_ARGON2 and _HAS_SCRYPT; s2_ok = s1_ok and _HAS_X; s3_ok = s2_ok and _AES_BACKEND is not None
        bereit = " · ".join(f"S{i}" for i, ok in ((1, s1_ok), (2, s2_ok), (3, s3_ok)) if ok) or "–"
        B.text(k, _t("Verschlüsselung bereit:") + f" {bereit}  ({CRYPTO_BACKEND})", "mut").pack(fill="x", pady=(8, 0))

    def _karte_schutz(self, s):
        """Karte „Schutz beim Benutzen“: Zusatz-Schichten, Zwischenablage, Bildschirmfotos, von selbst sperren."""
        from tropfen.gui import ablage, wache

        def haken(name, text, erkl, vorgabe, danach=None):
            v = tk.BooleanVar(value=bool(self._config.get(name, vorgabe)))

            def um():
                self._config[name] = bool(v.get()); self.save_settings()
                if danach: danach()
            ttk.Checkbutton(k, text=text, variable=v, command=um).pack(anchor="w", pady=(10, 0))
            B.hinweis(k, erkl, pady=(2, 0))
            return v

        def wahl(z, name, werte, vorgabe):
            texte = {n: _t(t_) for n, t_ in werte.items()}
            v = tk.StringVar(value=texte.get(self._config.get(name, vorgabe), texte[vorgabe]))
            cb = z.dazu(ttk.Combobox(z, textvariable=v, state="readonly", width=20, values=list(texte.values())))
            cb.bind("<<ComboboxSelected>>", lambda _e: (self._config.update({name: next(n for n, t_ in texte.items() if t_ == v.get())}), self.save_settings()))
        k = B.karte(s, "Schutz beim Benutzen")
        z = B.Fluss(k); z.pack(fill="x")
        z.dazu(ttk.Label(z, text="Zusatz-Schichten über S3:"), mit=True)
        texte = {_t(t_): n for n, t_ in zusatz.WAHL.items()}; wahl_z = tk.StringVar(value=next(t_ for t_, n in texte.items() if n == self.zusatz.get()))
        cb = z.dazu(ttk.Combobox(z, textvariable=wahl_z, state="readonly", width=56, values=list(texte)))
        cb.bind("<<ComboboxSelected>>", lambda _e: (self.zusatz.set(texte[wahl_z.get()]), self._zusatz_um()))
        self.ansicht.nur_alles(z, B.hinweis(k, "Weitere Verfahren aus der Ukraine, Russland, China, Südkorea, Japan, Europa und den USA, jedes mit eigenem Schlüssel. Hätte eines der Verfahren eine "
                     "Hintertür, schützen die anderen weiter. Gilt für neue Nachrichten (S3) und Dateien; große Dateien dauern länger. Zum Öffnen "
                     "braucht auch die andere Seite ein aktuelles Tropfen.", pady=(2, 0)), aktiv=self.zusatz.get)
        z = B.Fluss(k); z.pack(fill="x", pady=(12, 0))
        z.dazu(ttk.Label(z, text="Kopierten Klartext und Schlüssel aus der Zwischenablage löschen:"), mit=True)
        wahl(z, "ablage_leeren", ablage.WAHL, ablage.STANDARD)
        z = B.Fluss(k); z.pack(fill="x", pady=(8, 0))
        z.dazu(ttk.Label(z, text="Tropfen von selbst sperren, wenn nichts eingegeben wird:"), mit=True)
        wahl(z, "sperren_nach", wache.NACH, 0)
        haken("sperren_bildschirm", "Auch sperren, wenn ich die App verlasse" if mass.web() else "Auch sperren, wenn der Bildschirm gesperrt wird oder der Rechner schläft",
              "Gesperrt sind Texte und Schlüssel verdeckt. Richtig sicher ist das mit einem Passwort: „Schlüssel → Schützen…“.", False)
        self._karte_ueberall(k, haken)
        self.protokoll_schalter = protokolldlg.Schalter(self, k)
        if self._laufwerke_da():
            haken("sperren_laufwerke", "Beim Sperren auch alle Tropfen-Laufwerke sperren", "Laufwerke mit offenen Dateien bleiben offen; Tropfen sagt dir, "
                  "welche das sind.", True)
        if wache.foto_schutz_da():
            haken("kein_foto", "Schlüssel nicht auf Bildschirmfotos und Übertragungen zeigen", "Die Seite „Schlüssel“ und Fenster mit QR-Codes oder "
                  "Wiederherstellungsschlüsseln fehlen dann auf Bildschirmfotos und wenn du deinen Bildschirm teilst.", True, self._foto_schutz)

    def _karte_ueberall(self, k, haken):
        """Symbol neben der Uhr (auf dem Mac: im Dock) und die Tasten, die in jedem Programm gelten"""
        from tropfen.data import ueberall as U
        from tropfen.gui import posixshell
        if mass.web():                                             # Handy: eine Kachel in der Leiste von oben (SperrKachel.java)
            def kachel(text=False):
                from tkweb.core import RT
                if not RT.platform.kachel_anbieten(text): self._set_status("Ziehe die Leiste von oben ganz herunter, tippe auf den Stift und ziehe „Kopierter Text“ nach oben." if text else "Ziehe die Leiste von oben ganz herunter, tippe auf den Stift und ziehe „Tropfen sperren“ nach oben.", "ok")
            z = B.Fluss(k); z.pack(fill="x", pady=(12, 0)); self._knopf(z, "Kachel „Tropfen sperren“ hinzufügen…", kachel, sperren=False)
            B.hinweis(k, "Sie liegt in der Leiste, die du von oben herunterziehst. Ein Tipp darauf sperrt Tropfen sofort, egal, welche App gerade vorn ist.", pady=(4, 0))
            z = B.Fluss(k); z.pack(fill="x", pady=(12, 0)); self._knopf(z, "Kachel „Kopierter Text“ hinzufügen…", lambda: kachel(True), sperren=False)
            B.hinweis(k, "Für jede App: Text kopieren, die Leiste herunterziehen und diese Kachel antippen. Einen Tropfen-Code liest sie gleich, anderen Text verschlüsselt sie und kopiert den Code. In vielen Apps steht „Tropfen“ auch direkt im Menü über markiertem Text.", pady=(4, 0)); return
        if U.MAC: haken("leiste_bleiben", "Beim Schließen im Dock weiterlaufen", "Dann gehen der Geräte-Sync, dein eigener Sync-Server und die Taste weiter. Ein Klick auf Tropfen im Dock holt das Fenster zurück. Ganz beenden: Cmd + Q.", False)
        else:
            haken("leiste", "Symbol neben der Uhr", "Ein Klick darauf holt Tropfen nach vorn. Rechtsklick: alles sperren, kopierten Text lesen oder verschlüsseln, Dateien, Laufwerke.", True, self._ueberall_stellen)
            haken("leiste_bleiben", "Beim Schließen neben der Uhr weiterlaufen", "Dann gehen der Geräte-Sync, dein eigener Sync-Server und die Taste weiter. Ganz beenden: Rechtsklick auf das Symbol.", False)
            if U.LINUX: B.hinweis(k, "Dein Desktop muss solche Symbole zeigen: KDE, Cinnamon, XFCE, MATE und Ubuntu tun das, GNOME mit der Erweiterung „AppIndicator“. Sonst beendet sich Tropfen beim Schließen wie gewohnt.", pady=(2, 0))
        texte, wahl = {n: _t(x) for n, x in U.tasten().items()}, {}

        def taste(name, aufschrift, satz, befehl):
            z = B.Fluss(k); z.pack(fill="x", pady=(12, 0)); z.dazu(ttk.Label(z, text=aufschrift), mit=True); v = wahl[name] = tk.StringVar(value=texte.get(self._config.get(name, ""), texte[""]))
            # eine Taste kann nur eins von beiden: Was die andere schon hat, steht hier nicht zur Wahl
            frei = lambda: [x for n, x in texte.items() if not n or x not in [w.get() for m, w in wahl.items() if m != name]]
            cb = z.dazu(ttk.Combobox(z, textvariable=v, state="readonly", width=26, values=list(texte.values()))); cb.configure(postcommand=lambda: cb.configure(values=frei()))
            cb.bind("<<ComboboxSelected>>", lambda _e: (self._config.update({name: next(n for n, x in texte.items() if x == v.get())}), self.save_settings(), self._ueberall_stellen()))
            B.hinweis(k, satz, pady=(2, 0))
            if U.wayland():
                z = B.Fluss(k); z.pack(fill="x", pady=(6, 0)); z.dazu(ttk.Label(z, text="Oder als eigenes Kürzel:"), mit=True)
                e = z.dazu(ttk.Entry(z, width=44)); e.insert(0, posixshell._exec(posixshell.launch_command(), befehl)); e.configure(state="readonly")
        taste("sperr_taste", "Taste, die in jedem Programm alles sperrt:", "Sie sperrt Tropfen und alle Tropfen-Laufwerke sofort, auch wenn gerade ein anderes Programm vorn ist.", "sperren")
        taste("kopiert_taste", "Taste für kopierten Text, in jedem Programm:", "Text kopieren und diese Taste drücken: Einen Tropfen-Code liest ein kleines Fenster gleich, anderen Text verschlüsselt es und kopiert den Code zum Einfügen.", "kopiert")
        if U.wayland():
            B.hinweis(k, "Dein Desktop fragt vielleicht nach, ob Tropfen die Taste bekommen soll. Vergibt er keine, lege in seinen Einstellungen unter „Tastatur“ ein eigenes Kürzel mit diesem Befehl an.", pady=(2, 0))

    def verlauf_zeigen(self):
        """Zuletzt benutzte Dateien neu zeichnen (nach dem Entsperren und nach jeder Datei)"""
        try: self.verlauf.zeigen()
        except (AttributeError, tk.TclError): pass

    def _merke_dateien(self, art: str, pfade, bund: str = None):
        """Ins Protokoll, wenn man das eingeschaltet hat (data/protokoll.py). art: „ver“ oder „ent“; pfade: was man gewählt hatte"""
        if not self._config.get("protokoll_dateien"): return
        for p in pfade: protokoll.eintragen(art, os.path.basename(str(p).rstrip("/\\")), self._auto_dir, pfad=os.path.abspath(p), bund=self._bund_name() if bund is None else bund)
        self.verlauf_zeigen()

    def ansicht_um(self, einfach: bool):
        """Einfache Ansicht ein- oder ausschalten (Einstellungen → Aussehen; „Alle Funktionen zeigen“ am Ende jeder Seite)"""
        self._config["einfach"] = einfach; self.save_settings(); self.ansicht_wahl.set(_t(ANSICHT[einfach])); self.ansicht.setzen(einfach)
        if einfach and self.reiter.offen == "ton": self.reiter.zeige("text")
        self._set_status("Einfache Ansicht: nur Nachrichten, Dateien, Laufwerke und Schlüsselbunde." if einfach else "Alle Funktionen sind zu sehen.", "ok")

    def _zusatz_um(self):
        self._config["zusatz_schichten"] = int(self.zusatz.get()); self.save_settings()
        self.datei_stufe.set(_t(DATEI_STUFE[self.zusatz.get()]))

    def _starten(self):
        """Nach dem Aufbau: Einstellungen übernehmen, Zeitgeber, Tastenkürzel."""
        for var in (self.audio_mode, self.ofdm_prof, self.ofdm_mod, self.ofdm_rate, self.ofdm_level, self.ofdm_lead, self.sr,
                    self.frame_s, self.max_wav_s, self.extra_pct, self.spitze):
            var.trace_add("write", lambda *a: self._ofdm_refresh())
        self._preset_busy = False
        for var in (self.wav_cr, self.tempo): var.trace_add("write", lambda *a: self._apply_preset())
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.until.trace_add("write", lambda *a: self._on_until())
        self.until_wahl.trace_add("write", lambda *a: self._until_gewaehlt())
        self._apply_config(self._config)
        if self._config.get("stand", STAND) != STAND: protokoll.eintragen("update", f"{VERSION} ({STAND})", self._auto_dir)
        self._config["stand"] = STAND
        self.kontakte_refresh(select=self._config.get("bund_name", ""))
        # (3.9.7) gespeicherte Schlüsselbunde entsperren, falls verschlüsselt; danach (3.9) der Geräte-Sync beim Start
        self.after(60, lambda: tresordlg.beim_start(self, self._auto_dir, danach=lambda: self.after(1400, self._sync_start)))
        if not self._config.get("hinweis_gesehen"): self.after(700, self._first_notice)
        from tropfen.gui.wache import Wache
        self.wache = Wache(self)                            # (3.9.7) Sperren: Knopf, Zeit ohne Eingabe, Bildschirmsperre
        if not mass.web():                                  # (3.9.7) von überall sperren, kopierten Text lesen: Symbol neben der Uhr, Tasten, „tropfen sperren“
            from tropfen.gui import leiste
            aus = lambda tun: lambda: self._aus_der_leiste(tun)
            self.ueberall = leiste.Ueberall(self, self.alles_sperren, {"zeigen": self.fenster_zeigen, "kopiert": self.kopiert_zeigen, "datei": aus(self.file_encrypt), "datei-auf": aus(self.file_decrypt), "laufwerke": aus(self.laufwerke_open), "ende": self._ganz_beenden},
                                            [("zeigen", "Tropfen zeigen"), ("sperren", "Alles sperren"), ("", ""), ("kopiert", "Kopierten Text lesen oder verschlüsseln…"), ("datei", "Datei verschlüsseln…"), ("datei-auf", "Datei entschlüsseln…"), ("laufwerke", "Laufwerke öffnen…"), ("", ""), ("ende", "Beenden")],
                                            melden=lambda s: self._set_status(s, "warn"))
            self._ueberall_stellen()
        theme.bind_keys(self); self._platte_nachsehen()
        self.after(5000, self.update_check)                 # (3.9.4) Updates: beim Start, dann alle 6 Stunden
        self.after(2500, self._explorer_laufwerke)          # (3.9.7) Laufwerke im Explorer-Rechtsklick
        self.after(4000, lambda: __import__("tropfen.gui.inhaltdlg", fromlist=["x"]).aufraeumen())      # Kopien zum Ansehen nach einem Absturz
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

    def _sync_start(self):
        """Eigener Sync-Server auf diesem PC (wenn eingerichtet), danach der Abgleich."""
        from tropfen.gui import serverdlg
        serverdlg.autostart(self, self._kontakt_dir(), danach=lambda: syncdlg.auto_sync(self, self._kontakt_dir()))

    # ---- Anzeige-Helfer ----
    def _on_wheel(self, e):
        w = self.winfo_containing(e.x_root, e.y_root)
        if isinstance(w, tk.Text):                           # Textfelder rollen selbst – sind sie am Ende (oder kurz), rollt die Seite
            try:
                oben, unten = w.yview()
                if (oben > 0.0 if B.hinauf(e) else unten < 1.0): return
            except (tk.TclError, TypeError, ValueError): return
        canvas = self._canvas
        if w is not None:                                    # (3.6) jedes Fenster scrollt seinen eigenen Inhalt
            try:
                top = w.winfo_toplevel()
                canvas = self._canvas if top is self else self._scrollers.get(str(top))
            except Exception:
                pass
        B.rad(canvas, e)

    def _on_close(self):
        """Nicht schließen, solange gerechnet oder gespeichert wird (Hintergrund-Threads würden mitten im Schreiben
           beendet). Die Dateien selbst sind durch atomares Schreiben ohnehin geschützt."""
        if self._config.get("leiste_bleiben") and not self._ganz_zu and self.ueberall is not None and self.ueberall.symbol_da:      # (3.9.7) neben der Uhr weiterlaufen,
            self._neben_uhr = [t for t in self.winfo_children() if isinstance(t, tk.Toplevel) and t.state() == "normal"]              # auch mit einem laufenden Auftrag
            for t in (self, *self._neben_uhr): t.withdraw()
            self.ueberall.versteckt(True); return
        if self._busy_flag:
            if self._zu_danach or self._job is None or not messagebox.askyesno("Noch nicht fertig", "Tropfen arbeitet gerade noch. Abbrechen und schließen?", parent=self): return
            if self._busy_flag: self._zu_danach = True; self.cancel_job(); return       # poll() schließt, sobald der Auftrag wirklich zu Ende ist
        if self._closing: return
        from tropfen.gui import inhaltdlg
        if not inhaltdlg.vor_ende(self): return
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
        from tropfen.gui import ablage, inhaltdlg
        inhaltdlg.alle_zu(self)
        if self.ueberall is not None: self.ueberall.ende()
        self.sync_server.ende()
        ablage.leeren()                                     # Geheimes nicht in der Zwischenablage zurücklassen
        lage = mass.merken(self)
        if lage: self._config["geometry"] = lage
        self.save_settings()
        try:                                                    # (3.9.4) geprüftes Update still einspielen
            from tropfen.data import update
            if self._config.get("updates", "auto") == "auto" and update.bereit():
                from tropfen.gui.laufwerke import laeuft_schon
                if not laeuft_schon(): update.beim_beenden()    # sonst spielt es das Fenster „Laufwerke“ ein, wenn es zugeht
        except Exception:
            pass
        self.destroy()
        neu = self.__dict__.get("_danach_starten")                  # nach dem Sprachwechsel: neues Exemplar (AppImage: siehe posixshell)
        if neu:
            import subprocess
            try: subprocess.Popen(neu, env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"), start_new_session=not sys.platform.startswith("win"))
            except OSError: pass

    # ---- von überall (gui/leiste.py)
    def alles_sperren(self):
        """Symbol neben der Uhr, Taste oder „tropfen sperren“: Tropfen und alle Tropfen-Laufwerke, egal, was gerade vorn ist"""
        from tropfen.gui import inhaltdlg
        self.wache.sperren("Du hast alles gesperrt."); self.wache._laufwerke(); inhaltdlg.alle_zu(self)

    def fenster_zeigen(self):
        if self.ueberall is not None: self.ueberall.versteckt(False)
        weitere, self._neben_uhr = self._neben_uhr, []
        for t in (self, *weitere):
            try: t.deiconify()
            except tk.TclError: pass
        try: self.lift(); self.focus_force()
        except tk.TclError: pass

    def _aus_der_leiste(self, tun):
        self.fenster_zeigen()
        if self.wache.spaeter(lambda: self._aus_der_leiste(tun)): return                 # gesperrt: erst entsperren, dann weiter
        if self._busy_flag: self._set_status("Bitte warten – es läuft noch ein Vorgang (oder „Abbrechen“).", "warn"); return
        tun()

    def kopiert_zeigen(self):
        """Taste, Symbol oder „tropfen kopiert“: kleines Fenster für den Text, den man gerade kopiert hat. Das Hauptfenster bleibt, wo es ist"""
        from tropfen.gui import kopiertdlg
        kopiertdlg.oeffnen(self)

    def _ganz_beenden(self): self._ganz_zu = True; self.fenster_zeigen(); self._on_close(); self._ganz_zu = self._zu_danach

    def _ueberall_stellen(self):
        if self.ueberall is not None: self.ueberall.einstellen(self._config.get("leiste", True), self._config.get("sperr_taste", ""), self._config.get("kopiert_taste", ""))

    def _until_val(self) -> int:
        v = self.until.get()
        return v if v in (1, 2, 3) else 2

    def _on_until(self):
        """Stufe geändert (Auswahl, geladene Datei, Einstellungen): Auswahlliste und Warnung nachziehen."""
        txt = STUFEN[self._until_val()]
        if self.until_wahl.get() != txt: self.until_wahl.set(txt)
        self._warnen()

    def _until_gewaehlt(self):
        k = next((k for k, v in STUFEN.items() if v == self.until_wahl.get()), None)
        if k is not None and k != self._until_val(): self.until.set(k)

    def _warnen(self):
        """Eine Zeile unter „Schlüsselbund/Schutz“, solange der Schutz nicht echt ist – sonst leer."""
        if self._standard_schluessel():
            w = "Achtung: Das sind die Standard-Schlüssel – jeder mit Tropfen kann mitlesen. Lege auf der Seite „Schlüssel“ einen eigenen an."
        elif self._until_val() == 1:
            w = "Achtung: Stufe S1 ist nur Tarnung, keine echte Verschlüsselung."
        else: w = ""
        if self.warnung.get() != _t(w): self.warnung.set(w)
        self._zustand_zeigen()

    def _standard_schluessel(self) -> bool:
        return (self.master2.get() == DEFAULT_MASTER2 and self.master3.get() == DEFAULT_MASTER3
                and self.extra3.get() in ("", DEFAULT_EXTRA3))

    _DEFAULTS = {"S1": DEFAULT_MASTER1, "S2": DEFAULT_MASTER2, "S3": DEFAULT_MASTER3}

    def _extra_bytes(self) -> Optional[bytes]:
        """Zusatzschlüssel-Bytes aus dem Feld (ValueError bei kaputtem hex:/datei:-Wert)."""
        return parse_extra(self.extra3.get())

    def _refresh_secrets(self):
        """Nach jeder Änderung an einem Schlüssel: Stärke, Name des Schlüsselbunds, Warnung und Fingerabdruck."""
        if self._setzt: return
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
                txt, lvl = "Standard – öffentlich bekannt", "err"
            lbl.configure(text=txt, foreground=theme.farbe(lvl))
        self._warnen()
        if extra_err:
            self.extra_lbl.configure(text="ungültig", foreground=theme.farbe("err"))
            self.fingerprint.set(_t("Fingerabdruck: – (Zusatzschlüssel ungültig)"))
            self._bund_anzeigen(None)
            return
        # (3.9.7, E4) kein Kurz-Hash des Zusatzschlüssels mehr anzeigen (wäre ein schneller Prüfwert zum Raten) –
        # verglichen wird alles zusammen über den Fingerabdruck
        self.extra_lbl.configure(text="leer" if extra is None else "gesetzt", foreground=theme.farbe("mut"))
        pw = bundle_pruefwert(self.master1.get(), self.master2.get(), self.master3.get(), extra)
        self._bund_anzeigen(pw)
        self._fp_show(pw)
        if self._live is not None: self._live.keys_changed(pw)

    def _bund_anzeigen(self, pw):
        """Der Name in der Auswahl muss zu den Schlüsseln passen: von Hand geändert → „eigene Eingabe“."""
        if self._bund_pw is not None and pw == self._bund_pw: return
        self._bund_pw = None
        soll = BUND_STANDARD if self._standard_schluessel() and self.master1.get() == DEFAULT_MASTER1 else BUND_EIGEN
        if self.kontakt.get() != soll: self.kontakt.set(soll)

    def _schluessel_setzen(self, m1: str, m2: str, m3: str, extra: str):
        """Alle vier auf einmal einsetzen (und nur einmal auswerten)."""
        self._setzt = True
        try:
            self.master1.set(m1); self.master2.set(m2); self.master3.set(m3); self.extra3.set(extra)
        finally:
            self._setzt = False
        self._refresh_secrets()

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

    def _geheim_zeigen(self, speichern: bool = True):
        """„Schlüssel anzeigen“: aus = Punkte statt Klartext (jemand schaut mit auf den Bildschirm)."""
        an = bool(self.zeigen_an.get())
        for e in self._geheim_felder: e.configure(show="" if an else "•")
        if speichern: self._config["schluessel_zeigen"] = an; self.save_settings(); self._foto_schutz()

    def _roll(self, var, key, what: str = ""):
        var.set(self._new_secret(key))
        self._set_status(f"{what or 'Master ' + key}: neu gewürfelt (≈{generated_bits(GEN_GROUPS[key]):.0f} Bit). Mit „Speichern als…“ "
                         "behalten – sonst ist er nach dem Beenden weg.", "warn")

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
        self.status_lbl.configure(foreground=theme.farbe(level))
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
        self.ofdm_rate_lbl.configure(text=txt, foreground=theme.farbe(lvl or "mut"))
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
            self.preset_lbl.configure(text="BFSK hat ein festes Tempo; „Tempo“ und „Fehlerschutz“ gelten nur für OFDM.",
                                      foreground=theme.farbe("mut")); return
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
            txt = f"Eigene Einstellung – {rate_txt}"
        self.preset_lbl.configure(text=txt, foreground=theme.farbe(lvl or "mut"))

    def _toggle_details(self):
        if self.show_details.get(): self._details.pack(fill="x", pady=(0, 12))
        else: self._details.pack_forget(); B.leer(self._details.master)

    def _collect(self, encode: bool) -> dict:
        """Liest ALLE Eingaben im GUI-Thread (der Hintergrund-Thread fasst Tk nicht an)."""
        cal_active = self.cal_active.get()
        if cal_active and encode and not self.cal_human.get().strip():
            self.cal_human.set(datetime.date.today().strftime("%Y-%m-%d"))
        cal_ts = parse_human_date(self.cal_human.get()) if cal_active else None
        if cal_active and cal_ts is None:
            raise ValueError("Der Kalender ist an: bitte auf der Seite „Schlüssel“ dasselbe Datum eintragen, das beim Verschlüsseln benutzt wurde.")
        p = {"raw": self.input.get("1.0", "end-1c"), "in_fmt": self.inFormat.get(), "until": self._until_val(),
             "master1": self.master1.get(), "master2": self.master2.get(),
             "master3": self.master3.get(), "extra3": self._extra_bytes(), "zusatz": int(self.zusatz.get()),
             "unterschrift": self._unterschrift() if encode and self._until_val() >= 2 else None,
             "angaben": angaben.aus_wahl(self.text_gueltig.get()) if encode else None,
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
        return "  " + _t(f"Achtung: Schwacher oder öffentlicher Schlüssel bei {', '.join(weak)}.") if weak else ""

    def _run_bg(self, busy_msg: str, work, done, plan=None, sonst=None, pause: bool = True) -> bool:
        """work() läuft im Hintergrund (rechnet nur, fasst Tk nie an), done(result, error) danach im GUI-Thread.
           Fortschritt, Restzeit und „Abbrechen“ über resources.Job; ein Abbruch kommt als Cancelled an done()
           und wird hier schon als Status gemeldet. done() kommt nur, wenn der Auftrag zu Ende gelaufen ist; sonst(grund) mit
           „laeuft“ (es läuft schon etwas, nichts begonnen) oder „abgebrochen“ räumt auf, was der Aufrufer vorbereitet hat.
           pause=False: Diesen Auftrag kann man nicht anhalten (am anderen Ende wartet ein Server).
           Rückgabe: Hat der Auftrag begonnen?"""
        if self._busy_flag:
            self._set_status("Bitte warten – es läuft noch ein Vorgang (oder „Abbrechen“).", "warn")
            if sonst: sonst("laeuft")
            return False
        self._busy_flag = True
        for b in self._buttons: b.configure(state="disabled")
        for h in self._busy_hooks: h(True)
        self._set_status(busy_msg)
        self.configure(cursor="watch")
        job = self._job = resources.Job(plan, busy_msg)
        self.cancel_btn.configure(state="normal"); self.pause_btn.configure(state="normal" if pause else "disabled", text="Pause"); self.progress.set(0.0); self.progress_txt.set("")
        self._lauf.pack(fill="x", pady=(6, 0))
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
            v = job.tempo(); tempo = f"  {human_size(int(v))}/s" if v and v >= 1 << 20 else ""
            self.progress_txt.set(_t("Breche ab …") if job.cancelled else f"{_t('Angehalten')} – {_t(text)}" if job.pausiert else f"{_t(text)}{tempo}  {_t(resources.fmt_eta(eta))}".strip())
            if th.is_alive():
                self.after(100, poll); return
            self._busy_flag = False; self._job = None
            for b in self._buttons: b.configure(state="normal")
            for h in self._busy_hooks: h(False)
            self.cancel_btn.configure(state="disabled"); self.pause_btn.configure(state="disabled"); self.configure(cursor="")
            self._lauf.pack_forget()
            if self._zu_danach: self._zu_danach = False; self.after(50, self._on_close)
            err = box.get("err")
            self.progress.set(0.0 if err is not None else 1.0); self.progress_txt.set("")
            if isinstance(err, Cancelled):
                self._set_status(self._abbruch_text(err), "warn")
                if sonst: sonst("abgebrochen")
                return
            done(box.get("ok"), err)
        self.after(40, poll)
        return True

    def cancel_job(self):
        if self._job is not None:
            self._job.cancel(); self.cancel_btn.configure(state="disabled"); self.pause_btn.configure(state="disabled")
            self._set_status("Breche ab … (der laufende Rechenschritt endet gleich)", "warn")

    def pause_job(self):
        """Anhalten und weiterlaufen lassen (zum Beispiel, wenn man den PC gerade für etwas anderes braucht)"""
        if self._job is None or self._job.cancelled: return
        an = not self._job.pausiert; self._job.pause(an); self.pause_btn.configure(text="Weiter" if an else "Pause")
        self._set_status("Angehalten. Mit „Weiter“ macht Tropfen genau dort weiter." if an else self._job.title)

    @staticmethod
    def _abbruch_text(e: BaseException) -> str:
        """Was nach „Abbrechen“ (oder einem Fehler) trotzdem da ist – ganz ehrlich: Nach einem Stapel stimmt „nichts gespeichert“ nicht."""
        n, weg, liegt = (getattr(e, k, getattr(Cancelled, k)) for k in ("fertig", "geloescht", "liegt")); aus = []
        if n: aus.append(_t(f"{n} Dateien waren schon fertig und bleiben.") if n > 1 else _t("Eine Datei war schon fertig und bleibt."))
        if weg: aus.append(_t(f"{weg} Originale sind schon verglichen und gelöscht.") if weg > 1 else _t("Ein Original ist schon verglichen und gelöscht."))
        if liegt:
            aus.append(_t("Angefangen liegt noch „{0}“ da. Verschlüsselst du dieselbe Datei wieder an denselben Ort, macht Tropfen dort weiter. Sonst kannst du sie löschen.")
                       .replace("{0}", os.path.basename(liegt)))
        return " ".join([_t("Abgebrochen.")] + aus) if aus else _t("Abgebrochen – es wurde nichts gespeichert oder verändert.")

    # ---- Einstellungen merken (nie Geheimnisse) ----
    def _settings_values(self) -> dict:
        # (3.9.7) Grundlage ist alles, was in self._config steht; die Bedienelemente überschreiben ihre Werte. Vorher wurde nur
        # eine feste Liste übernommen – neue Einstellungen (update_paket, schutz_gefragt) gingen beim Beenden still verloren.
        v = {k: x for k, x in self._config.items() if k in SCHEMA and k != "ansicht" and not k.startswith("lw_") and (k == "s3_standard" or not k.startswith("s_"))}
        v.update((k, x) for k, x in load_config().items() if k.startswith("lw_"))      # das Fenster „Laufwerke“ ist ein eigenes Programm: seine Werte gelten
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
        v["wav_cr"] = self._wav_ri(); v["ton_details"] = bool(self.show_details.get()); v["s3_standard"] = v["ofdm_standard"] = True
        return v

    def save_settings(self):
        try:
            save_config(self._settings_values())
        except OSError:
            pass                                             # Einstellungen sind Komfort – nie ein Grund zu scheitern

    def _apply_config(self, c: dict):
        for k, var in (("sr", self.sr), ("bps", self.bps), ("f0", self.f0), ("f1", self.f1)):
            if k in c: var.set(f"{c[k]:g}" if isinstance(c[k], float) else str(c[k]))
        if "audio_mode" in c and (c["audio_mode"] == "ofdm" or c.get("ofdm_standard")): self.audio_mode.set(c["audio_mode"])      # (3.9.7) einmalig: OFDM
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
        satz = klartext(err)
        self._set_status(f"{_t(title)}: {_t(satz)}", "err")
        B.fehler(self, title, satz, hilfe_kapitel(title, satz))

    # ---- Schlüsselbund ----
    def bundle_generate(self):
        has = (self.master1.get() not in ("", DEFAULT_MASTER1) or self.master2.get() not in ("", DEFAULT_MASTER2)
               or self.master3.get() not in ("", DEFAULT_MASTER3) or self.extra3.get() not in ("", DEFAULT_EXTRA3))
        if has and not messagebox.askyesno("Alles neu erzeugen",
                                           "Master S1, S2, S3 und der Zusatzschlüssel werden ersetzt.\n"
                                           "Nachrichten, die damit verschlüsselt wurden, sind danach nur noch mit dem "
                                           "alten Schlüsselbund lesbar. Fortfahren?"):
            return
        self._schluessel_setzen(*(self._new_secret(k) for k in ("S1", "S2", "S3", "S3")))
        self._set_status("Alle vier Schlüssel neu gewürfelt. Jetzt „Speichern als…“, sonst sind sie nach dem Beenden weg.", "warn")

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
            privat = write_private_file(fp, data)
            return len(data), bundle_fingerprint(b["s1_master"], b["s2_master"], b["s3_master"],    # (E4) langsam,
                                                 parse_extra(b["s3_zusatzschluessel"])), privat     # hier im Hintergrund

        def done(r, err):
            if err is not None: self._fail("Schlüsselbund speichern", err); return
            n, fpr, privat = r
            self._set_status(_t(f"Schlüsselbund gespeichert: {os.path.basename(fp)} ({n // 1024 or 1} KiB) – "
                                f"Fingerabdruck {fpr}. Die Datei ist NICHT verschlüsselt: wer sie hat, kann alles lesen.")
                             + ("" if privat else " " + _t(OHNE_RECHTE)), "warn")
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

    def alle_bunde(self) -> list:
        """(3.9.7) Alle Schlüsselbunde, die zum Entschlüsseln in Frage kommen: der gerade eingesetzte zuerst, dann die gespeicherten –
           [(Name, Master S1, S2, S3, Zusatz-Bytes|None), …]. Beim Entschlüsseln probiert Tropfen sie der Reihe nach."""
        aus = []
        try: aus.append((self._bund_name() or _t("eingesetzter Schlüsselbund"), self.master1.get(), self.master2.get(), self.master3.get(), self._extra_bytes()))
        except ValueError: pass
        da = {a[1:] for a in aus}
        for name, d in kontakte.alle(self._kontakt_dir()):
            neu = (name, d["s1_master"], d["s2_master"], d["s3_master"], d["extra"])
            if neu[1:] not in da: da.add(neu[1:]); aus.append(neu)
        return aus

    def _passt_zu(self, name: str) -> str:
        """Ein anderer gespeicherter Schlüsselbund hat gepasst: gleich auswählen (für die Antwort) – außer im Fenster stehen eigene,
           nicht gespeicherte Schlüssel. Rückgabe: Satz für die Statuszeile."""
        if self.kontakt.get() == BUND_EIGEN: return _t(f"Passt zum Schlüsselbund „{name}“.")
        self.kontakte_refresh(select=name); self.kontakt_use()
        return _t(f"Passt zum Schlüsselbund „{name}“ – er ist jetzt ausgewählt.")

    def _bund_name(self) -> str:
        """Name des gewählten gespeicherten Schlüsselbunds („“ = Standard oder eigene Eingabe)."""
        l = self.kontakt.get()
        return "" if l in (BUND_STANDARD, BUND_EIGEN) else kontakte.name_from_label(l)

    def kontakte_refresh(self, select: str = None):
        items = kontakte.list_all(self._kontakt_dir()); self.korb_anzahl(); self.signatur_neu()
        labels = [i18n.Text(l, l) for l in (kontakte.label(n, fingerprint_known(pw)) for n, pw, _p in items)]   # (E4) nur langsame,
        for box in self.kontakt_boxen: box.configure(values=[BUND_STANDARD] + labels)       # schon bekannte; Namen nie übersetzen
        want = select if select is not None else self._bund_name()
        match = next((l for l in labels if kontakte.name_from_label(l).casefold() == (want or "").casefold()), "")
        self.kontakt.set(match or (BUND_STANDARD if self._standard_schluessel() else BUND_EIGEN))
        try: zu = tresor.zustand(self._auto_dir) == "zu"
        except ValueError: zu = True
        kaputt = [] if zu else kontakte.kaputte(self._kontakt_dir())
        schutz = tresordlg.zustand_text(self._auto_dir)
        if zu: self.kontakt_txt.set(schutz)
        elif kaputt:                                       # (3.9.7) nicht still verschwinden lassen
            namen = ", ".join(fn for fn, _g, _n in kaputt[:3]) + (" …" if len(kaputt) > 3 else "")
            self.kontakt_txt.set(f"{len(items)} gespeichert, {len(kaputt)} nicht lesbar: {namen} – Grund: {kaputt[0][1]}")
        else:
            self.kontakt_txt.set(_t(f"{len(items)} gespeichert") + ", " + schutz if items else "noch keiner gespeichert – „Neuer Schlüsselbund…“ "
                                 "legt einen an")
        self._zustand_zeigen(); self.verlauf_zeigen()
        return items

    def kontakt_use(self):
        if self.kontakt.get() == BUND_STANDARD:
            self._bund_pw = None; self._config.pop("bund_name", None)
            self._schluessel_setzen(DEFAULT_MASTER1, DEFAULT_MASTER2, DEFAULT_MASTER3, DEFAULT_EXTRA3); return
        name = self._bund_name()
        if not name: return
        try:
            d, warn = kontakte.load(name, self._kontakt_dir())
        except (KeyError, ValueError, OSError) as e:
            self._fail("Gespeicherter Schlüsselbund", e if not isinstance(e, KeyError) else ValueError(f"„{name}“ fehlt."))
            self.kontakte_refresh(); return
        if self._apply_bundle(d, warn, f"„{name}“", name):
            self._config["bund_name"] = name

    def bund_neu(self):
        """(3.9.7) Eigener Schlüsselbund in einem Schritt: Name eintippen – alle vier Schlüssel werden gewürfelt und gespeichert."""
        if not self._entsperrt(self.bund_neu): return
        name = simpledialog.askstring("Neuer Schlüsselbund", "Für wen ist er? Name der Person oder Gruppe, z. B. „Anna“:", parent=self)
        if not name: return
        try:
            name = kontakte.clean_name(name)
            if kontakte.exists(name, self._kontakt_dir()):
                raise ValueError(f"„{name}“ gibt es schon – bitte einen anderen Namen nehmen.")
        except (ValueError, OSError) as e:
            self._fail("Neuer Schlüsselbund", e); return
        self._bund_pw = None
        self._schluessel_setzen(*(self._new_secret(k) for k in ("S1", "S2", "S3", "S3")))
        if self.kontakt_save(name):
            self._set_status(f"Schlüsselbund „{name}“ ist angelegt und wird benutzt. Gib ihn jetzt der anderen Seite: „Einmal-QR…“, "
                             "„Geräte-Sync…“ oder „In Datei speichern…“.", "ok")

    def kontakt_save(self, name: str = None):
        if not self._entsperrt(lambda: self.kontakt_save(name)): return
        if name is None:
            name = simpledialog.askstring("Schlüsselbund speichern", "Name der Person (oder Gruppe), z. B. „Anna“:",
                                          initialvalue=self._bund_name() or self._config.get("bund_name", ""), parent=self)
            if name is None: return
        try:
            name = kontakte.clean_name(name)
            self._extra_bytes()                                  # Zusatzschlüssel gültig?
            from tropfen.app.sicherheit import gleich_in_sich
            satz = gleich_in_sich(self.master1.get(), self.master2.get(), self.master3.get())
            if satz and not messagebox.askyesno("Gleiche Schlüssel", satz + "\n\n" + _t("Trotzdem speichern?")): return
            if kontakte.exists(name, self._kontakt_dir()):
                warnung = lwbunde.warnung(name)
                if not messagebox.askyesno("Schlüsselbund speichern", _t(f"„{name}“ gibt es schon – durch den aktuellen Schlüsselbund ersetzen?")
                                           + ("\n\n" + _t(warnung) if warnung else "")):
                    return
            kontakte.save(name, self.master1.get(), self.master2.get(), self.master3.get(), self.extra3.get(),
                          folder=self._kontakt_dir())
        except (ValueError, OSError) as e:
            self._fail("Schlüsselbund speichern", e); return
        self._config["bund_name"] = name; self._bund_pw = self.pruefwert()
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
        return True

    def bunde_open(self):
        """Fenster mit allen gespeicherten Schlüsselbunden: suchen, sortieren, umbenennen."""
        from tropfen.gui import bundliste
        if self._entsperrt(self.bunde_open): return bundliste.AlleDialog(self, self._kontakt_dir())

    def kontakt_delete(self, name: str = None, eltern=None):
        name = name or self._bund_name()
        if not name:
            self._set_status("Zum Löschen erst einen gespeicherten Schlüsselbund auswählen.", "warn"); return
        if not self._entsperrt(lambda: self.kontakt_delete(name)): return
        warnung = lwbunde.warnung(name)
        if not messagebox.askyesno("Schlüsselbund löschen", _t(f"„{name}“ löschen?\nEr bleibt noch 30 Tage im Papierkorb und lässt sich dort zurückholen.")
                                   + ("\n\n" + _t(warnung) if warnung else "") + "\n\n" + _t("Ob noch Dateien damit verschlüsselt sind, zeigt „Dateien dazu suchen…“ auf der Seite „Schlüssel“."), parent=eltern or self, **({"icon": "warning", "default": "no"} if warnung else {})):
            return
        try:
            kontakte.delete(name, self._kontakt_dir())
        except (ValueError, OSError) as e:
            self._fail("Schlüsselbund löschen", e); return
        if self._config.get("bund_name") == name: self._config.pop("bund_name", None)
        if self._bund_name() == name: self._bund_pw = None; self.kontakte_refresh(select="")
        else: self.kontakte_refresh()
        self._refresh_secrets()
        self._set_status(f"Schlüsselbund „{name}“ gelöscht. Er liegt noch 30 Tage im Papierkorb.", "ok")
        syncdlg.auto_sync(self, self._kontakt_dir())

    def zugehoerig_open(self):
        """Dateien und Laufwerk-Dateien suchen, die mit dem gewählten Schlüsselbund verschlüsselt sind (gui/pruefdlg.py)."""
        if not self._entsperrt(self.zugehoerig_open): return
        name = self._bund_name(); b = next((x for x in self.alle_bunde() if x[0] == name), None) if name else None
        if b is None: self._set_status("Wähle zuerst einen gespeicherten Schlüsselbund.", "warn"); return
        from tropfen.gui.pruefdlg import SuchDialog
        return SuchDialog(self, b)

    def bund_waehlen(self):
        """Strg + K: zur Auswahl des Schlüsselbunds – auf der offenen Seite, sonst auf „Schlüssel“."""
        if self.reiter.offen not in ("text", "datei", "schluessel"): self.reiter.zeige("schluessel")
        box = next((b for b in self.kontakt_boxen if b.winfo_ismapped()), self.kontakt_boxen[-1])
        box.focus_set(); box.event_generate("<Down>")                # klappt die Liste auf

    def sperren(self): self.wache.sperren()

    def laufwerke_sperren(self):
        """Strg + Umschalt + L: alle offenen Tropfen-Laufwerke sperren (das Fenster „Laufwerke“ macht es und meldet, was noch benutzt wird)."""
        if not self._laufwerke_da(): self._set_status(self._OHNE_LAUFWERKE, "warn"); return
        self._set_status("Die Laufwerke werden gesperrt." if self.wache._laufwerke() else "Es ist kein Tropfen-Laufwerk offen.", "ok")

    def korb_open(self):
        """(3.9.7) Papierkorb der Schlüsselbunde."""
        from tropfen.gui import korbdlg
        if self._entsperrt(self.korb_open): return korbdlg.KorbDialog(self, self._kontakt_dir())

    def korb_anzahl(self):
        """Wie viele liegen im Papierkorb? Steht auf dem Knopf; ohne Einträge gibt es ihn nicht."""
        from tropfen.data import papierkorb
        papierkorb.aufraeumen(self._kontakt_dir()); n = papierkorb.anzahl(self._kontakt_dir())
        self.korb_txt.set(_t(f"Papierkorb ({n})…"))
        (self.korb_zeile.zeigen if n else self.korb_zeile.weg)(self.korb_btn)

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

    def receive_shared(self, text: str, files, kopie: str = ""):
        """(3.9) Geteilt aus einer anderen App (Android) bzw. eingefügt: Text → Eingabe (Tropfen-Code → gleich
           entschlüsseln), Dateien → wie Drag & Drop. kopie: Eine Laufwerk-Datei ließ sich nicht an ihrem Platz öffnen und liegt jetzt hier."""
        if self.wache.spaeter(lambda: self.receive_shared(text, files, kopie)): return
        if kopie: messagebox.showinfo("Laufwerk-Datei", _t("Diese Laufwerk-Datei kommt aus einer anderen App. Tropfen hat sie kopiert und öffnet die Kopie – was du änderst, steht nur dort:") + "\n\n" + kopie)
        if text and _qr_link(text):
            from tropfen.gui import qrdlg
            qrdlg.import_text(self, text.strip()); text = ""
        if text:
            self.reiter.zeige("text")
            self.input.delete("1.0", "end"); self.input.insert("1.0", text)
            if sieht_nach_code(text): self.on_decode()
            else: self._set_status("Der geteilte Text steht im Eingabefeld – „Verschlüsseln“ macht einen Tropfen-Code daraus.", "ok")
        if files: self.open_paths(files)

    def paste_decrypt(self):
        """(3.9) Entschlüsseln aus der Zwischenablage (ein Klick)."""
        try:
            t = self.clipboard_get()
        except Exception:
            t = ""
        if not t.strip():
            self._set_status("In der Zwischenablage ist kein Text.", "warn"); return
        if _qr_link(t):                                            # (3.9) Einmal-QR-Link aus der Handy-Kamera
            from tropfen.gui import qrdlg
            qrdlg.import_text(self, t.strip()); return
        self.input.delete("1.0", "end"); self.input.insert("1.0", t); self.on_decode()

    def open_paths(self, paths, verb: str = "--oeffnen"):
        """(3.9) Pfade aus Explorer, „Senden an“ oder Drag & Drop: .trpf → entschlüsseln, Ordner → Ordner verschlüsseln,
           sonst Datei verschlüsseln. Mehrere Pfade nacheinander (nach jedem Auftrag der nächste)."""
        if self.wache.spaeter(lambda: self.open_paths(paths, verb)): return
        paths = [p for p in (paths or []) if p and os.path.exists(p)]
        if not paths: return
        p, rest = paths[0], paths[1:]
        try: self.deiconify(); self.lift(); self.focus_force(); self.reiter.zeige("datei")
        except Exception: pass
        if p.lower().endswith(".tlw") and not os.path.isdir(p) and verb != "--verschluesseln":      # (3.9.7) Laufwerk-Datei: ansehen, was darin ist
            self.reiter.zeige("laufwerke"); self.tlw_open(p)
            if rest: self.after(1500, lambda: self.open_paths(rest, verb))
            return
        trpf = [x for x in paths if x.lower().endswith(FILE_EXT) and not os.path.isdir(x) and verb != "--verschluesseln"]
        if rest and not self._busy_flag and verb != "--entschluesseln":       # (3.9.7) mehrere auf einmal: ein Ziel, ein Fortschritt
            if len(trpf) == len(paths): self.files_decrypt(paths); return
            if not trpf: self.files_encrypt(paths); return
        if verb == "--entschluesseln": self.file_decrypt(p)
        elif os.path.isdir(p): self.folder_encrypt(p)
        elif p in trpf: self.file_decrypt(p)
        else: self.file_encrypt(p)
        if rest:
            def nxt():
                if self._busy_flag: self.after(500, nxt)
                else: self.open_paths(rest, verb)
            self.after(800, nxt)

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
        if reise.an(): return                                       # auf dem fremden PC nichts eintragen
        if not sys.platform.startswith("win"):
            if getattr(tk, "TKWEB", False) or os.environ.get("TROPFEN_CONFIG"): return      # Handy; eigener Ort (Tests): nichts eintragen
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

    def reise_open(self):
        """(3.9.7) Einstellungen und Schlüsselbunde neben dem Programm, z. B. auf einem USB-Stick"""
        from tropfen.gui.reisedlg import ReiseDialog
        return ReiseDialog(self)

    def explorer_dialog(self):
        """(3.9.7) Explorer-Rechtsklick einstellen: Dateien/Ordner, Laufwerke und (Windows 11) das ganze Menü."""
        if not sys.platform.startswith("win"): return self._rechtsklick_dialog()
        from tropfen.gui import winshell
        t, f = B.fenster(self, "Rechtsklick im Explorer", 640)
        v_dat = tk.BooleanVar(value=winshell.files_installed())
        v_lw = tk.BooleanVar(value=winshell.drives_installed())
        v_ganz = tk.BooleanVar(value=winshell.classic_menu_on())
        self._haken(f, v_dat, "Dateien und Ordner", "Rechtsklick → „Mit Tropfen verschlüsseln“, Doppelklick auf .trpf, „Senden an → Tropfen“.")
        self._haken(f, v_lw, "Laufwerke", "Rechtsklick → „Tropfen“ (verschlüsseln, sperren, verwalten), Doppelklick auf .tlw.")
        if winshell.is_windows11():
            self._haken(f, v_ganz, "Windows 11: ganzes Menü gleich zeigen", "Wie bei Windows 10. Sonst stehen die Einträge erst unter „Weitere "
                        "Optionen anzeigen“.")
        B.hinweis(f, "Gilt nur für dich an diesem PC, ohne Administratorrechte, und lässt sich jederzeit wieder ausschalten.", pady=(6, 12))

        def uebernehmen():
            try:
                neu = self.explorer_apply(v_dat.get(), v_lw.get(), v_ganz.get() if winshell.is_windows11() else None)
                t.destroy()
                if neu and messagebox.askyesno("Explorer", "Das Rechtsklick-Menü ändert sich erst nach einem Neustart des "
                                               "Explorers. Jetzt neu starten? (Offene Explorer-Fenster gehen dabei zu.)", parent=self):
                    winshell.restart_explorer()
                self._set_status("Rechtsklick im Explorer: übernommen.", "ok")
            except Exception as e:
                self._fail("Rechtsklick im Explorer", e)
        self._ok_zeile(f, uebernehmen, t)
        return t

    @staticmethod
    def _haken(f, var, titel: str, text: str):
        """Haken mit Erklärung darunter."""
        ttk.Checkbutton(f, variable=var, text=titel).pack(anchor="w")
        B.hinweis(f, text, padx=(24, 0), pady=(0, 8))

    @staticmethod
    def _ok_zeile(f, tun, t, name: str = "Übernehmen"):
        z = B.Fluss(f); z.pack(fill="x")
        z.dazu(ttk.Button(z, text="Abbrechen", command=t.destroy), rechts=True)
        z.dazu(ttk.Button(z, text=name, style="Haupt.TButton", command=tun))

    def _rechtsklick_dialog(self):
        """(3.9.7) Linux und macOS: Rechtsklick und Doppelklick im Dateimanager an- und abschalten (posixshell.py)."""
        from tropfen.gui import posixshell as px
        t, f = B.fenster(self, "Rechtsklick im Dateimanager", 640)
        an = tk.BooleanVar(value=px.files_installed()); da = [n for _k, n in px.dateimanager()]
        self._haken(f, an, "Dateien und Ordner", "Rechtsklick → „Mit Tropfen verschlüsseln“, Doppelklick auf .trpf.")
        B.hinweis(f, "Der Eintrag steht im Finder unter „Schnellaktionen“ bzw. „Dienste“."
                  if px.MAC else _t(f"Gefunden: {', '.join(da)}.") + " " + _t("In Dateien (GNOME) und Caja steht der Eintrag unter „Skripte“.") if da else
                  "Kein bekannter Dateimanager gefunden (Dolphin, Nemo, Thunar, Dateien/Nautilus, Caja) – der Doppelklick auf .trpf geht trotzdem.")
        B.hinweis(f, "Gilt nur für dich an diesem Rechner, ohne Administratorrechte, und lässt sich jederzeit wieder ausschalten.", pady=(6, 12))

        def uebernehmen():
            try:
                if an.get(): px.install_files()
                else: px.uninstall_files()
                self._config["explorer_dateien"] = bool(an.get()); self.save_settings(); t.destroy()
                self._set_status("Rechtsklick im Dateimanager: übernommen. Offene Fenster des Dateimanagers eventuell neu öffnen.", "ok")
            except Exception as e: self._fail("Rechtsklick im Dateimanager", e)
        self._ok_zeile(f, uebernehmen, t)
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
                if mode == "auto" and k != "android":                  # (3.9.6) Browser-Erweiterung im festen Ordner aktuell halten, ganz still
                    try: update.sync_extension(st.get("rel"))
                    except Exception: pass
                res = (info, path, None)
            except Exception as e:
                res = (None, None, e)
            try: self.after(0, lambda: done(*res))
            except Exception: pass
        def done(info, path, err):
            update.zustand_merken(self._config, st)
            if weg: self._pending_update = None
            if err is not None:
                if force or isinstance(err, update.unterschrift.UnterschriftFalsch): self._set_status(f"Update-Prüfung nicht möglich: {klartext(err)}", "warn")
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
        if reise.an(): return os.path.join(reise.ordner(), "updates")
        return os.path.join(os.path.expanduser("~"), ".tropfen-updates") if not getattr(tk, "TKWEB", False) \
            else os.path.join(os.path.expanduser("~"), "updates")

    def apply_theme(self):
        try: theme.apply(self, self._ui["mode"], self._ui["scale"], self._ui["contrast"])
        except Exception: pass

    def _lang_set(self):
        code = next((c for c, n in self._lang_names.items() if n == self.ui_lang.get()), "auto")
        if code == self._config.get("sprache", "auto"): return
        self._config["sprache"] = code
        try: self.save_settings()
        except Exception: pass
        neu = lambda s: i18n.in_sprache(s, code)               # noqa: E731  (gefragt wird in der Sprache, die man gerade gewählt hat)
        if mass.web(): messagebox.showinfo(neu("Sprache"), neu("Die Sprache wechselt beim nächsten Start von Tropfen."))
        elif messagebox.askyesno(neu("Sprache"), neu("Tropfen jetzt neu starten, damit die Sprache wechselt?")): self.neustart()

    def neustart(self):
        """Tropfen schließen und gleich wieder öffnen (Verbindungen werden ordentlich getrennt)."""
        if sys.platform.startswith("win"):
            from tropfen.gui.winshell import launch_command
        else: from tropfen.gui.posixshell import launch_command
        self._danach_starten = launch_command()
        self._on_close()

    _URTEIL = {"ok": "gut", "warn": "verbessern", "err": "unsicher", "info": "–"}       # Wörter statt Zeichen – auch ohne Farbe verständlich

    def _sicherheit_zeigen(self):
        """Seite „Einstellungen“, Karte „Sicherheit“: Übersicht neu aufbauen (bei jedem Öffnen der Seite)."""
        from tropfen.app import sicherheit
        from tropfen.data import systemplatte
        self._platte_nachsehen()
        for w in self._sicher.winfo_children() or []: w.destroy()
        liste = sicherheit.punkte(self.master1.get(), self.master2.get(), self.master3.get(), self.extra3.get(), self._until_val(),
                                  self._config, self._auto_dir, self._generated, platte=False)
        stufe, satz = sicherheit.fazit(liste)
        B.text(self._sicher, satz, stufe, "fett").pack(fill="x", pady=(0, 6))
        taten = {"bund_neu": ("Neuer Schlüsselbund…", self.bund_neu), "schluessel": ("Schlüssel ansehen", lambda: self.reiter.zeige("schluessel")),
                 "stufe3": ("Auf S3 stellen", lambda: self.until.set(3)), "schuetzen": ("Schützen…", self.schutz_open),
                 "sync": ("Geräte-Sync…", self.sync_open), "updates": ("Updates einschalten", self._updates_an),
                 "festplatte": ("Einstellung öffnen…", systemplatte.einstellung_oeffnen)}
        fett, handy = theme.schrift("fett"), mass.web()
        for x in liste:
            urteil = dict(text=_t(self._URTEIL[x["stufe"]]), font=fett, foreground=theme.farbe("mut" if x["stufe"] == "info" else x["stufe"]))
            z = B.Fluss(self._sicher); z.pack(fill="x", pady=(12, 0) if handy else 1)
            if handy:                                              # schmal: worum es geht, daneben das Urteil, der Satz darunter
                z.dazu(ttk.Label(z, text=x["titel"], font=fett), mit=True); z.dazu(ttk.Label(z, **urteil))
                B.text(self._sicher, x["text"]).pack(fill="x")
                if x["tat"]: z = B.Fluss(self._sicher); z.pack(fill="x")
            else:
                z.dazu(ttk.Label(z, width=11, **urteil))
                z.dazu(ttk.Label(z, text=x["titel"], width=27, font=fett), links=0)
                z.dazu(ttk.Label(z, text=x["text"], wraplength=560, justify="left"), links=0)
            if x["tat"]:
                name, cmd = taten[x["tat"]]
                self._knopf(z, name, lambda c=cmd: (c(), self.after(200, self._sicherheit_zeigen)), "Klein.TButton", sperren=False)

    def _platte_nachsehen(self):
        """Ist die Festplatte des Geräts verschlüsselt? Im Hintergrund nachsehen, gleich beim Start; die Übersicht nur neu zeichnen, wenn sich etwas geändert hat"""
        from tropfen.data import systemplatte
        if systemplatte.frisch() or getattr(self, "_platte_lauf", False): return
        self._platte_lauf, vorher = True, systemplatte.zuletzt()

        def fertig():
            if t.is_alive(): self.after(60, fertig); return
            self._platte_lauf = False
            if self.reiter.offen == "einstellungen" and systemplatte.zuletzt() != vorher: self._sicherheit_zeigen()
        t = threading.Thread(target=systemplatte.lage, name="Tropfen-Festplatte", daemon=True); t.start(); self.after(60, fertig)

    def _updates_an(self):
        self.upd_wahl.set(UPDATES["auto"]); self._updates_set(); self.update_check()

    def _updates_set(self):
        self._config["updates"] = next((k for k, v in UPDATES.items() if v == self.upd_wahl.get()), "auto")
        try: self.save_settings()
        except Exception: pass

    def _ui_set(self, **kw):
        self._ui.update(kw)
        self._config.update(ui_modus=self._ui["mode"], ui_scale=self._ui["scale"], ui_kontrast=self._ui["contrast"])
        self.ui_groesse.set(f"{self._ui['scale'] * 100:.0f} %")
        self.apply_theme()
        try: self.save_settings()
        except Exception: pass

    def _first_notice(self):
        """(3.9) Einmal beim ersten Start: was man wissen muss – und der erste Schritt (eigener Schlüsselbund) mit einem Klick."""
        t, f = B.fenster(self, "Willkommen bei Tropfen", 640)
        B.text(f, "In drei Schritten sicher schreiben", art="gross").pack(fill="x", pady=(0, 8))
        for zeile in ("1.  Lege einen eigenen Schlüsselbund an – Tropfen würfelt ihn für dich.",
                      "2.  Gib ihn der anderen Person: als Einmal-QR, als Datei oder über den Geräte-Sync.",
                      "3.  Text eintippen, „Verschlüsseln“, verschicken. Die andere Seite drückt „Entschlüsseln“."):
            B.text(f, zeile).pack(fill="x", pady=2)
        B.text(f, "Gut zu wissen", art="fett").pack(fill="x", pady=(14, 4))
        for zeile in ("Bis dahin gelten die Standard-Schlüssel. Sie sind öffentlich: Jeder mit Tropfen kann sie benutzen.",
                      "Die Verschlüsselung ist gegen amtliche Testwerte geprüft, aber nicht von unabhängigen Fachleuten. Tropfen kommt ohne Gewähr (MIT-Lizenz).",
                      "Funk: Im Amateurfunk ist Verschlüsseln verboten; bei PMR446, Freenet und CB hängt es vom Land ab. Beachte auch die Gesetze "
                      "zu Verschlüsselung in deinem Land.",
                      "Discord-Plugin: Discord erlaubt veränderte Programme offiziell nicht."):
            B.hinweis(f, "•  " + _t(zeile), pady=(0, 4))
        einfach = tk.BooleanVar(value=self.ansicht.an); ttk.Checkbutton(f, text="Erst einmal einfach: nur Nachrichten, Dateien und Laufwerke zeigen", variable=einfach).pack(anchor="w", pady=(10, 0))

        def fertig(danach=None):
            t.destroy()
            if einfach.get() != self.ansicht.an: self.ansicht_um(einfach.get())
            if danach: danach()
        z = B.Fluss(f); z.pack(fill="x", pady=(14, 0))
        z.dazu(ttk.Button(z, text="Später", command=fertig), rechts=True)
        z.dazu(ttk.Button(z, text="Eigenen Schlüsselbund anlegen…", style="Haupt.TButton", command=lambda: fertig(self.bund_neu)))
        self._config["hinweis_gesehen"] = True
        try: self.save_settings()
        except Exception: pass

    def sync_open(self):
        """(3.9) Geräte-Sync: Schlüsselbunde auf PC, Handy und im Discord-Plugin gleich halten."""
        if self._entsperrt(self.sync_open): syncdlg.SyncDialog(self, self._kontakt_dir())

    def _trotzdem(self, warn: Optional[str]) -> bool:
        """(3.9.7, Grok C-30) Prüfsumme/Prüfwert passen nicht: verändert oder beschädigt – mit falschen Schlüsseln wären alle neuen
           Nachrichten für die Gegenstelle unlesbar. Darum nur nach ausdrücklichem „Ja“ übernehmen."""
        if not warn or messagebox.askyesno("Schlüsselbund", _t(warn) + "\n\n" + _t("Trotzdem übernehmen? (Nein = nichts ändern)")): return True
        self._set_status(_t("Schlüsselbund nicht übernommen (Prüfsumme passt nicht).") + " " + _t(warn).replace("\n", " "), "warn")
        return False

    def _apply_bundle(self, d: dict, warn: Optional[str], how: str, name: str = "", gefragt: bool = False):
        if not gefragt and not self._trotzdem(warn): return False
        try: self._bund_pw = bundle_pruefwert(d["s1_master"], d["s2_master"], d["s3_master"], parse_extra(d["extra_text"])) if name else None
        except ValueError: self._bund_pw = None
        self._schluessel_setzen(d["s1_master"], d["s2_master"], d["s3_master"], d["extra_text"])
        if d["calendar"] is not None:
            self.cal_active.set(d["calendar"][0]); self.cal_human.set(d["calendar"][1])
        if d["audio"]:
            for var, k in ((self.sr, "sr"), (self.bps, "bps"), (self.f0, "f0"), (self.f1, "f1")):
                var.set(str(d["audio"][k]))
            self.audio_mode.set(d["audio"].get("verfahren", "bfsk"))
            if d["audio"].get("ofdm"): self._set_ofdm_settings(d["audio"]["ofdm"])
        msg = _t(f"Schlüsselbund geladen: {_t(how)}.")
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
        t, f = B.fenster(self, "Erweiterungen", 640)
        B.hinweis(f, "Kleine JSON-Dateien ohne Programmcode: Textbausteine, Ersetzungen oder weitere Sprachen. Wie man sie schreibt, steht auf GitHub in "
                  "docs/ERWEITERUNGEN.md.", pady=(0, 10))
        if not exts: B.text(f, "Es ist keine Erweiterung da.").pack(fill="x", pady=2)
        for e in exts: B.text(f, "•  " + f"{e['name']} {e['version']} – {e['beschreibung']}".rstrip(" –")).pack(fill="x", pady=2)
        if errs: B.text(f, "Nicht geladen:", "warn", "fett").pack(fill="x", pady=(8, 2))
        for x in errs:                                         # „Datei: Meldung“
            datei, _p, grund = x.partition(": "); B.text(f, f"•  {datei}: {_t(grund)}", "warn").pack(fill="x", pady=2)
        B.text(f, "Neue Dateien in diesen Ordner legen und Tropfen neu starten:").pack(fill="x", pady=(12, 0))
        B.ordnerzeile(f, d, pady=(4, 0))
        B.knopfzeile(f, ("Schließen", t.destroy, "rechts"))
        return t

    def browser_dialog(self):
        """(3.9.7) Wo die Browser-Erweiterung liegt und wie sie in den Browser kommt. Den Ordner hält das Auto-Update still aktuell."""
        from tropfen.data import update
        d = update.extension_dir()
        t, f = B.fenster(self, "Browser-Erweiterung", 640)
        B.text(f, "Damit geht Tropfen direkt im Browser: auf discord.com von selbst, auf anderen Websites, sobald du sie erlaubst.").pack(fill="x")
        B.text(f, "So kommt sie in Chrome oder Edge", art="fett").pack(fill="x", pady=(14, 4))
        for zeile in ("1.  Im Browser diese Adresse öffnen: chrome://extensions (in Edge: edge://extensions).",
                      "2.  Den Schalter „Entwicklermodus“ einschalten.",
                      "3.  „Entpackte Erweiterung laden“ anklicken und diesen Ordner wählen:"):
            B.text(f, zeile).pack(fill="x", pady=2)
        z = B.ordnerzeile(f, d, pady=(4, 4))
        holen = z.dazu(ttk.Button(z, text="Neueste Version laden"))
        stand = tk.StringVar(); melden = B.meldung(f, stand)

        def zeigen(fehler=None):
            v = update.extension_version(d)
            if fehler is not None: text, rolle = _t(f"Laden hat nicht geklappt: {klartext(fehler)}"), "err"
            elif not v: text, rolle = _t("Der Ordner ist noch leer. „Neueste Version laden“ füllt ihn."), "warn"
            else:
                text, rolle = _t(f"Version {v} liegt bereit."), "ok"
                if self._config.get("updates", "auto") == "auto":
                    text += " " + _t("Tropfen hält sie von selbst aktuell. Der Browser übernimmt eine neue Version beim nächsten Start.")
            stand.set(text); melden.configure(foreground=theme.farbe(rolle))

        def laden():
            def work():
                st = update.zustand(self._config); update.check(st, force=True)
                update.sync_extension(st.get("rel")); return st

            def done(st, err):
                if st: update.zustand_merken(self._config, st)
                if t.winfo_exists(): zeigen(err); holen.configure(state="normal")
                self._set_status("Browser-Erweiterung: nicht geladen." if err else "Browser-Erweiterung: aktuell.", "warn" if err else "ok")
            holen.configure(state="disabled"); stand.set(_t("Wird geladen …")); melden.configure(foreground=theme.farbe("mut"))
            self._run_bg("Browser-Erweiterung wird geladen …", work, done, sonst=lambda _g: t.winfo_exists() and (zeigen(), holen.configure(state="normal")), pause=False)
        holen.configure(command=laden); zeigen()
        B.text(f, "Firefox (ab Version 128)", art="fett").pack(fill="x", pady=(14, 4))
        B.text(f, "Die Firefox-Zip von GitHub laden, about:debugging öffnen, „Dieser Firefox“ und „Temporäres Add-on laden“ wählen und die Zip angeben. "
               "Das gilt, bis Firefox neu startet.").pack(fill="x")
        B.knopfzeile(f, ("Schließen", t.destroy, "rechts"))
        return t

    def _ergebnis_weg(self):
        """Vor jedem neuen Versuch: kein altes Ergebnis stehen lassen, das man aus Versehen verschickt."""
        if not self._busy_flag: self._set_text(self.output, ""); self.sig_text.zeige()

    def on_encode(self):
        if not self._unterschrift_bereit(self.on_encode): return
        hinweise = []                                          # (Grok C-15) Erweiterungen sagen, wenn sie nichts tun konnten
        self._ergebnis_weg()
        try:
            p = self._collect(encode=True)
            if p["in_fmt"] != "bin" and self._exts():
                from tropfen.data import erweiterungen
                p["raw"] = erweiterungen.before_encrypt(self._exts(), p["raw"], hinweise)
        except ValueError as e:
            self._fail("Verschlüsseln", e); return

        def done(res, err):
            if err is not None: self._fail("Verschlüsseln", err); return
            self._wav_state = None
            self._set_text(self.binbuf, res["bits"])
            fmt = p["out_fmt"]
            self._set_text(self.output, res["bits"] if fmt == "bin" else res["code"]); self._ergebnis_geheim = False
            schwach = self._weak_hint(p)
            note = (f" ({_t(res['note'])})" if res["note"] else "") + schwach
            lvl = "warn" if schwach or hinweise else "ok"
            note += "".join(" – " + _t(h) for h in hinweise + res["hinweise"]) + self._wahl_text(dict(mehr=[], angaben=p["angaben"]))
            if p["unterschrift"]: self.sig_text.text(_t("Mit deiner Unterschrift."))
            elif p["until"] < 2 and self._soll_unterschreiben(): self.sig_text.text(_t("Ohne Unterschrift: Die gibt es erst ab S1 + S2."), "warn")
            if fmt == "wav":
                fp = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV", ".wav")], initialdir=self._dir())
                if not fp:
                    self._set_status(_t("Verschlüsselt – aber die WAV-Datei wurde nicht gespeichert (abgebrochen).") + note, "warn"); return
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
                    self._set_status(_t(f"Verschlüsselt (Stufe {p['until']}) und zur Probe wieder entschlüsselt – alles in Ordnung. {where}: "
                                        f"{ofdm_wav_text(w)}.") + note, lvl)
                    return
                eff = effective_bps(p["sr"], p["bps"])
                if abs(eff - p["bps"]) < 1e-9:
                    msg = _t(f"Verschlüsselt (Stufe {p['until']}) und zur Probe wieder entschlüsselt – alles in Ordnung. WAV gespeichert.")
                else:
                    msg = _t(f"Verschlüsselt (Stufe {p['until']}) und zur Probe wieder entschlüsselt – alles in Ordnung. WAV gespeichert "
                             f"(wirklich {_de(eff, 2)} Bit/s, da {int(p['sr'] / p['bps'])} Abtastwerte je Bit).")
                self._set_status(msg + note, lvl)
            else:
                self._set_status(_t(f"Verschlüsselt (Stufe {p['until']}) und zur Probe wieder entschlüsselt – alles in Ordnung.") + note, lvl)
        self._run_bg("Verschlüssele und prüfe …", lambda: encode_job(p), done, plan=text_plan(p["until"], len(p["raw"]), True))

    def on_decode(self):
        self._ergebnis_weg()
        try:
            p = self._collect(encode=False)
        except ValueError as e:
            self._fail("Entschlüsseln", e); return
        bunde = self.alle_bunde()

        def work():
            try: return unter_vielen(p, bunde)                 # welche Stufe es ist, erkennt Tropfen selbst; (3.9.7) auch die anderen gespeicherten Schlüsselbunde
            except Verfallen: raise
            except DecodeError as e:
                if len(bunde) > 1: raise DecodeError(_t(str(e)) + " " + _t("Auch kein anderer gespeicherter Schlüsselbund passt.")) from None
                raise

        def done(res, err):
            if err is not None: self._fail("Entschlüsseln", err); return
            satz = self._passt_zu(res["bund"]) + " " if res["bund"] else ""
            if res["bits"] is not None: self._set_text(self.binbuf, res["bits"])
            plain = res["plain"]
            hinweise = []
            if self._exts() and isinstance(plain, str):
                from tropfen.data import erweiterungen
                plain = erweiterungen.after_decrypt(self._exts(), plain, hinweise)
            self._set_text(self.output, plain); self._ergebnis_geheim = True; self.sig_text.zeige(res["unterschrift"])
            echt = res["stufe"] >= 2
            self._set_status(satz + _t(f"Entschlüsselt, alle Prüfungen in Ordnung (S{res['stufe']})." if echt else
                                       "Gelesen. Der Text war nur mit S1 getarnt, nicht wirklich verschlüsselt.") + self._angaben_text(res["angaben"], False) +
                             (_t("  (Altes Format von Tropfen 2.x – am besten neu verschlüsseln.)") if res["legacy"] else "") +
                             "".join(" – " + _t(h) for h in hinweise), "ok" if echt and not hinweise else "warn")
        self._run_bg("Entschlüssele …", work, done,
                     plan=text_plan(p["until"], len(p["raw"]), False))

    def input_clear(self):
        """Eingabe und Ergebnis leeren (nichts bleibt offen auf dem Bildschirm stehen)."""
        for w in (self.input, self.output, self.binbuf): self._set_text(w, "")
        self.sig_text.zeige()
        self._wav_state = None
        self._set_status("Eingabe und Ergebnis geleert.")

    def copy_out(self):
        s = self.output.get("1.0", "end-1c")
        if not s:
            self._set_status("Es gibt noch kein Ergebnis zum Kopieren.", "warn"); return
        if B.kopieren(self, s, geheim=self._ergebnis_geheim):
            from tropfen.gui import ablage
            self._set_status(_t("Ergebnis kopiert.") + (" " + _t(ablage.satz()) if self._ergebnis_geheim and ablage.satz() else ""), "ok")
        else: self._set_status(B.KOPIEREN_GEHT_NICHT, "err")

    def save_out(self):
        s = self.output.get("1.0", "end-1c")
        if not s:
            self._set_status("Es gibt noch kein Ergebnis zum Speichern.", "warn"); return
        fp = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text", ".txt")])
        if not fp: return
        try:
            write_private_file(fp, s.encode("utf-8"))
        except OSError as e:
            self._fail("Speichern", e); return
        self._set_status(f"Gespeichert: {os.path.basename(fp)}", "ok")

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
            self._set_status(_t("Aufnahme gelesen (BFSK).") + " " + _t(info) + _t(" – jetzt „Entschlüsseln“.") + warn,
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
            self._fail("Laden fehlgeschlagen", ValueError(f"OFDM-Rahmen erkannt, aber nicht lesbar: {res['errors'][0]}")); return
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

    def _empfangen(self, info: dict):
        """Meldung zu einer empfangenen und entschlüsselten Datei, mit Unterschrift."""
        satz, art = signaturen.zeile(info.get("unterschrift"), self._kontakt_dir())
        self._set_status(_t(f"Datei per Funk empfangen, entschlüsselt und geprüft: gespeichert als {info['path']} "
                            f"({typ_text(info.get('typ') or 'Datei')}, {human_size(int(info.get('size', 0)))}).") + (" " + satz if satz else ""), art or "ok")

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
                    self._empfangen(info)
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
            self._empfangen(info)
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
        note = ""                                                  # „Schutz“ bleibt, wie er ist: Entschlüsseln erkennt die Stufe selbst, und die
        if r["ptype"] == PTYPE_RAW:                                # nächste Nachricht geht nie schwächer raus, nur weil eine geladen wurde
            text = b32_qwertz_encode(r["payload"])
        else:
            try:
                text = r["payload"].decode("utf-8")
            except UnicodeDecodeError:
                self._fail("Laden fehlgeschlagen", ValueError("OFDM-Text ist kein gültiges UTF-8.")); return
        self._set_text(self.input, text); self._set_text(self.binbuf, to_binary(text))
        self.inFormat.set("auto"); self._wav_state = None; self.audio_mode.set("ofdm")
        try:
            lvl = self._ofdm_settings()["level_db"]
        except ValueError:
            lvl = OFDM_DEFAULT["level_db"]
        self._set_ofdm_settings({"pid": r["pid"], "b": r["b"], "ri": r["ri"], "level_db": lvl, "lead_s": None})
        if session is not None:
            note = " " + _t(f"Sitzung aus {session['have']} Paketen zusammengesetzt (nötig {session['K']}, Fountain-Code).") + note
        self._set_status(_t(f"Aufnahme fehlerfrei gelesen: {ofdm_info_text(r)}.") + note + " "
                         + _t("Einstellungen für die Antwort übernommen. – Jetzt „Entschlüsseln“."), "ok")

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
        t, f = B.fenster(self, _t("Kanaltest –") + " " + name, 1000, 800, rollen=True, mindest=(480, 400), app=self)
        summ = B.text(f, art="gross"); summ.pack(fill="x", pady=(0, 8))
        margin = tk.StringVar(value="2 dB")
        ctl = B.Fluss(f); ctl.pack(fill="x")
        state = {"rec": None, "win": t}
        apply_btn = ctl.dazu(ttk.Button(ctl, text="Empfehlung übernehmen", style="Haupt.TButton", command=lambda: self._apply_test_rec(state["rec"], t)))
        ctl.dazu(ttk.Label(ctl, text="Sicherheitsabstand:"), links=16, mit=True)
        ctl.dazu(ttk.Combobox(ctl, textvariable=margin, values=["1 dB", "2 dB", "3 dB", "4 dB", "6 dB"], state="readonly", width=7))
        ctl.dazu(ttk.Button(ctl, text="Schließen", command=t.destroy), rechts=True)
        B.hinweis(f, "Mehr Abstand ist sicherer bei schwankendem Empfang, aber langsamer.", pady=(4, 8))
        rep = B.Fluss(f); rep.pack(fill="x")
        rep.dazu(ttk.Label(rep, text="Antwort an die Gegenstelle – sie braucht diese Empfehlung für IHR Senden:"))
        state["reply_btns"] = []
        for txt, both in (("Antwort-WAV: Ergebnis + Gegentest…", True), ("Antwort-WAV: nur Ergebnis…", False)):
            state["reply_btns"].append(rep.dazu(ttk.Button(rep, text=txt, command=lambda w=both: self._test_reply(meas, state, w))))
        cols = (("prof", "Band (Profil)", 205), ("lvl", "Pegel", 60), ("snr", "SNR (Median)", 110), ("eff", "effektive SNR", 100),
                ("mode", "schnellste sichere Einstellung", 200), ("kbps", "kbit/s", 65), ("res", "Reserve", 70), ("ok", "Test gelesen", 95))
        tv = ttk.Treeview(f, columns=[c[0] for c in cols], show="headings", height=len(set(TEST_PLAN)))
        for key, title, w in cols:
            tv.heading(key, text=title); tv.column(key, width=mass.px(w), anchor="center")
        tv.pack(fill="x", pady=10)
        W, H = mass.px(940), mass.px(300)
        cv = tk.Canvas(f, width=W, height=H, background=theme.p("feld"), highlightthickness=0); cv.pack()
        cv._tropfen_grund = "feld"
        notes = tk.Text(f, height=9, wrap="word", font=theme.schrift("text")); notes.pack(fill="x", pady=(10, 0))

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
        """SNR je Träger über der Frequenz – je Profil beim besten Pegel; gestrichelt = nötig für die Empfehlung."""
        cv.delete("all")
        g = mass.px                                                # gezeichnet wie für 940 × 300, umgerechnet auf den Bildschirm
        W, H, L, R, T, B_ = g(940), g(300), g(52), g(24), g(12), g(38)
        klein, gitter, schrift = theme.schrift("klein"), theme.p("rand"), theme.p("mut")
        f_max, s_lo, s_hi = 5000.0, -5.0, 50.0
        X = lambda f: L + (W - L - R) * f / f_max
        Y = lambda s: T + (H - T - B_) * (1 - (min(max(s, s_lo), s_hi) - s_lo) / (s_hi - s_lo))
        for f in range(0, 5001, 500):
            cv.create_line(X(f), T, X(f), H - B_, fill=gitter)
            if f % 1000 == 0: cv.create_text(X(f), H - B_ + g(11), text=f"{f // 1000} kHz", font=klein, fill=schrift)
        for s in range(0, 51, 10):
            cv.create_line(L, Y(s), W - R, Y(s), fill=gitter)
            cv.create_text(L - g(24), Y(s), text=f"{s} dB", font=klein, fill=schrift)
        cv.create_rectangle(L, T, W - R, H - B_, outline=theme.p("feldrand"))
        best = rec["best"]
        if best:
            need = req_snr(best["b"], best["ri"], best.get("spitze", "leistung")) + rec["margin"]
            cv.create_line(L, Y(need), W - R, Y(need), fill=theme.p("err"), dash=(4, 3), width=g(1))
            cv.create_text(W - R - g(4), Y(need) - g(8), anchor="e", fill=theme.p("err"), font=klein,
                           text=f"nötig für {OFDM_MOD_NAMES[best['b']]} {OFDM_RATE_NAMES[best['ri']]} + Reserve")
        colors = {0: theme.p("blau"), 1: theme.p("warn"), 2: theme.p("ok")}
        for pid in sorted(OFDM_PROFILE_DEFS):
            rows = [r for r in rec["rows"] if r["pid"] == pid]
            if not rows: continue
            r = max(rows, key=lambda r: (r["kbps"], r["snr_db"]))
            m = meas["frames"][r["tidx"]]
            pts = []
            for f, s in zip(m["freqs"], m["snr_carrier_db"]): pts += [X(float(f)), Y(float(s))]
            if len(pts) >= 4: cv.create_line(*pts, fill=colors[pid], width=g(2))
            cv.create_text(L + g(8), T + g(12) + g(17) * pid, anchor="w", fill=colors[pid], font=theme.schrift("fett"),
                           text=f"P{pid} bei Pegel {fmt_level(r['level_db'])}")
        cv.create_text(L + (W - L - R) / 2, H - g(8), font=klein, fill=schrift,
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
    def _file_keys(self):
        """Schlüssel für Dateien: Master S1, S2, S3 und Zusatz. Jede Datei geht immer durch S1, dann S2, dann S3 (Teng, 23.12.) –
           fehlt ein Schlüssel, bricht das Verschlüsseln mit einer Meldung ab."""
        return self.master1.get(), self.master2.get(), self.master3.get(), self._extra_bytes()

    def _schutz(self) -> int:
        """Fehlerschutz-Stufe für neue Dateien (Seite „Dateien“), 0 = aus."""
        return next((k for k, v in DATEI_SCHUTZ.items() if v == self.datei_schutz.get()), FEHLERSCHUTZ)

    def _teile(self) -> int:
        """Größte Dateigröße in Byte (Seite „Dateien“), 0 = nicht aufteilen."""
        return next((k for k, v in DATEI_TEILE.items() if v == self.datei_teile.get()), 0) * 1_000_000

    def _teile_merken(self):
        self._config["datei_teile"] = self._teile() // 1_000_000; self.save_settings()

    @staticmethod
    def _teile_text(info: dict) -> str:
        return " " + _t(f"Aufgeteilt in {len(info['teile'])} Teile – zum Öffnen müssen alle im selben Ordner liegen.") if info.get("teile") else ""

    def _fuellen_merken(self):
        self._config["datei_fuellen"] = bool(self.datei_fuellen.get()); self.save_settings()

    def _mehr_zeigen(self, namen=None):
        """Aufschrift des Knopfs „Auch für andere…“"""
        if namen is not None: self.datei_mehr = list(namen)
        n = self.datei_mehr
        self.mehr_txt.set(_t("Auch für andere…") if not n else _t("Auch für: {0}").replace("{0}", ", ".join(n[:3]) + (f" (+{len(n) - 3})" if len(n) > 3 else "")))

    def mehr_open(self):
        from tropfen.gui import bundliste
        if self._entsperrt(self.mehr_open): return bundliste.WahlDialog(self, self._kontakt_dir(), self.datei_mehr, self._bund_name(), self._mehr_zeigen)

    def _mehr_bunde(self) -> list:
        """Schlüsselbunde der Personen, für die neue Dateien außerdem sein sollen: [(Master S1, S2, S3, Zusatz)]"""
        aus = []
        for name in self.datei_mehr:
            if name == self._bund_name(): continue
            try: d, _w = kontakte.load(name, self._kontakt_dir())
            except KeyError: raise ValueError(f"Den Schlüsselbund „{name}“ gibt es nicht mehr – wähle neu, für wen die Datei sein soll.") from None
            aus.append((d["s1_master"], d["s2_master"], d["s3_master"], parse_extra(d["extra_text"])))
        return aus

    def _datei_wahl(self) -> dict:
        """Alles, was auf der Seite „Dateien“ für neue Dateien eingestellt ist (die Namen wie bei core.filecrypt.encrypt_file)."""
        return dict(schutz=self._schutz(), zusatz=int(self.zusatz.get()), teile=self._teile(), unterschrift=self._unterschrift(), mehr=self._mehr_bunde(),
                    fuellen=bool(self.datei_fuellen.get()), angaben=angaben.aus_wahl(self.datei_gueltig.get(), self.datei_notiz.get()))

    def _klein_wahl(self) -> dict:
        """Dasselbe für Dateien im Bild und im Funk: Fehlerschutz und Aufteilen gibt es dort auf andere Weise."""
        return {k: v for k, v in self._datei_wahl().items() if k not in ("schutz", "teile")}

    def _wahl_text(self, wahl: dict) -> str:
        """Was an der neuen Datei besonders ist, für die Meldung danach."""
        aus, a = "", wahl["angaben"]
        if wahl["mehr"]: aus += " " + _t("Öffnen können sie du und: {0}.").replace("{0}", ", ".join(n for n in self.datei_mehr if n != self._bund_name()))
        if a.get("bis"): aus += " " + _t(f"Sie lässt sich bis {angaben.datum(a['bis'])} öffnen.")
        if a.get("einmal"): aus += " " + _t("Sie lässt sich auf jedem Gerät nur einmal öffnen.")
        return aus

    @staticmethod
    def _angaben_text(a: dict, datei: bool = True) -> str:
        """Ablauf und Notiz einer geöffneten Nachricht oder Datei."""
        aus = ""
        if a.get("bis"): aus += " " + (_t(f"Tropfen öffnet sie noch bis {angaben.datum(a['bis'])}."))
        if a.get("einmal"): aus += " " + (_t("Sie war nur für einmal gedacht: Noch einmal öffnet Tropfen sie hier nicht.") if datei else
                                          _t("Sie war nur für einmal gedacht: Noch einmal zeigt Tropfen sie hier nicht."))
        return aus

    def _schutz_merken(self):
        self._config["datei_schutz"] = self._schutz()
        try: self.save_settings()
        except Exception: pass

    def _weak_file_hint(self, m2: str, m3: str) -> str:
        weak = []
        if m2 == DEFAULT_MASTER2 or estimate_bits(m2) < 40: weak.append("S2")
        if s3_bits(m3, self.extra3.get())[0] < 40 or (m3 == DEFAULT_MASTER3 and self.extra3.get() in ("", DEFAULT_EXTRA3)): weak.append("S3")
        return "  " + _t(f"Achtung: Schwacher oder öffentlicher Schlüssel bei {', '.join(weak)} – die Datei ist damit NICHT geschützt.") if weak else ""

    # ---- Unterschriften (core/signatur.py, data/signaturen.py)
    def _soll_unterschreiben(self) -> bool:
        return self._config.get("unterschreiben", True) is not False and signaturen.vorhanden(self._kontakt_dir())

    def _unterschrift_bereit(self, nochmal) -> bool:
        """False = die Unterschrift ist noch gesperrt: Tropfen fragt danach, dann läuft nochmal()."""
        return not self._soll_unterschreiben() or self._entsperrt(nochmal)

    def _unterschrift(self):
        """Geheimer Teil der eigenen Unterschrift für diesen Auftrag – None: ohne."""
        return signaturen.geheim(self._kontakt_dir()) if self._soll_unterschreiben() else None

    def _unterschreiben_um(self):
        self._config["unterschreiben"] = bool(self.unterschreiben.get()); self.save_settings(); self.signatur_neu()

    def signatur_neu(self):
        """Zeile auf der Seite „Schlüssel“ (und den Haken) nach jeder Änderung neu schreiben."""
        try: d = signaturen.laden(self._kontakt_dir()); ich = d["ich"]
        except tresor.TresorZu: self.signatur_txt.set(_t("Gesperrt – sie erscheint nach dem Entsperren.")); return
        except (OSError, ValueError) as e: self.signatur_txt.set(_t(klartext(e))); return
        self.unterschreiben_btn.configure(state="normal" if ich else "disabled")
        self.signatur_txt.set((_t(f"Deine Kennung: {signatur.kennung(signatur.oeffentlich(ich['geheim']))}.") if ich else
                               _t("Du hast noch keine. Sie lohnt sich vor allem, wenn mehrere Leute denselben Schlüsselbund haben."))
                              + (" " + _t(f"Bekannt: {len(d['bekannt'])}.") if d["bekannt"] else ""))

    def signatur_open(self):
        if self._entsperrt(self.signatur_open): return signdlg.SignaturDialog(self, self._kontakt_dir())

    def teile_open(self):
        """Den eingesetzten Schlüsselbund auf mehrere Personen aufteilen."""
        from tropfen.gui import teildlg
        if self._standard_schluessel(): self._set_status("Die Standard-Schlüssel sind öffentlich, sie aufzuteilen bringt nichts. Wähle oben einen eigenen Schlüsselbund.", "warn"); return
        try: b = bundle_make(self.master1.get(), self.master2.get(), self.master3.get(), self.extra3.get(), cal_active=self.cal_active.get() or None, cal_date=self.cal_human.get().strip())
        except ValueError as e: self._fail("Schlüsselbund aufteilen", e); return
        return teildlg.AufteilenDialog(self, b, self._bund_name())

    def karte_open(self):
        """(3.9.7) Wiederherstellungsschlüssel oder Teile eines Schlüsselbunds auf Papier"""
        from tropfen.gui.kartendlg import KartenDialog
        return KartenDialog(self)

    def zusammen_open(self):
        from tropfen.gui import teildlg
        return teildlg.ZusammenDialog(self)

    def _loeschen_ok(self, pfade: list) -> bool:
        """Haken „Originale danach löschen“ an? Dann vorher ehrlich fragen. True = Tropfen soll löschen."""
        if not self.original_weg.get(): return False
        from tropfen.data import loeschen
        namen = [os.path.basename(p.rstrip("/\\")) for p in pfade]
        fest = all(loeschen.dreht(p) is True for p in pfade)
        return bool(messagebox.askyesno("Originale löschen", _t("Nach dem Verschlüsseln werden diese Originale gelöscht:") + "\n\n"
                                        + "\n".join("• " + n for n in namen[:8]) + (f"\n… (+{len(namen) - 8})" if len(namen) > 8 else "") + "\n\n"
                                        + _t("Vorher vergleicht Tropfen jedes Byte. Danach gibt es nur noch die verschlüsselte Fassung – ohne den Schlüsselbund ist sie nicht mehr zu öffnen.")
                                        + "\n" + _t("Der alte Inhalt wird überschrieben." if fest else "Der alte Inhalt wird überschrieben. Auf SSDs, USB-Sticks und Speicherkarten können "
                                                     "trotzdem Reste bleiben, ebenso in Sicherungen und Cloud-Ordnern.")
                                        + "\n\n" + _t("Wirklich löschen? „Nein“ verschlüsselt und behält die Originale."), parent=self))

    def _stapel(self, titel: str, text: str, work, satz):
        """Viele Dateien in einem Auftrag (app/stapel.py). satz(ergebnis) → Text für die Statuszeile."""
        def done(r, err):
            if err is not None: self._fail(titel, err); return
            msg = satz(r) if r["fertig"] else _t("Keine Datei hat geklappt.")
            self.file_info.set(msg); self._set_status(msg, "warn" if r["fehler"] else "ok")
            satz_, art = signaturen.zusammen(list((r.get("unterschriften") or {}).values()), len(r["fertig"]), self._kontakt_dir())
            self.sig_datei.text(satz_ or (_t("Mit deiner Unterschrift.") if r.get("mit") else ""), art or "mut")
            if r["fertig"]: self._result(r["fertig"][-1][1]); self._merke_dateien("ver" if "geloescht" in r else "ent", [q for q, _z in r["fertig"]], None if "geloescht" in r else "")
            if r["fehler"]:
                messagebox.showwarning(titel, _t(f"{len(r['fehler'])} Dateien gingen nicht:") + "\n\n" + "\n".join(
                    f"• {os.path.basename(p)}: {_t(g)}" for p, g in r["fehler"][:12]) + ("\n…" if len(r["fehler"]) > 12 else ""), parent=self)
        self._run_bg(text, work, done)

    def files_encrypt(self, pfade: list):
        """(3.9.7) Mehrere Dateien und Ordner auf einmal: ein Zielordner, ein Fortschritt."""
        from tropfen.app import stapel
        if not self._unterschrift_bereit(lambda: self.files_encrypt(pfade)): return
        try: (m1, m2, m3, extra), wahl = self._file_keys(), self._datei_wahl()
        except ValueError as e: self._fail("Dateien verschlüsseln", e); return
        self._remember_dir(pfade[0])
        ziel = filedialog.askdirectory(title="Wohin mit den verschlüsselten Dateien?", initialdir=os.path.dirname(pfade[0]))
        if not ziel: return
        loesche, schwach, dazu = self._loeschen_ok(pfade), self._weak_file_hint(m2, m3), self._wahl_text(wahl)
        self._stapel("Dateien verschlüsseln", f"Verschlüssele {len(pfade)} Dateien …",
                     lambda: dict(stapel.verschluesseln(pfade, ziel, m1, m2, m3, extra, loesche, **wahl), mit=bool(wahl["unterschrift"])),
                     lambda r: _t(f"{len(r['fertig'])} Dateien verschlüsselt → {ziel}.") + dazu + (" " + _t(f"{r['geloescht']} Originale verglichen und gelöscht.")
                                                                                           if loesche else "") + schwach)

    def files_decrypt(self, pfade: list):
        from tropfen.app import stapel
        from tropfen.core.teile import nur_erste
        pfade = nur_erste(pfade)                             # alle Teile einer aufgeteilten Datei gewählt: einer genügt
        if len(pfade) == 1: self.file_decrypt(pfade[0]); return
        self._remember_dir(pfade[0])
        ziel = filedialog.askdirectory(title="Zielordner für die entschlüsselten Dateien", initialdir=os.path.dirname(pfade[0]))
        if not ziel: return
        bunde = self.alle_bunde()
        self._stapel("Dateien entschlüsseln", f"Entschlüssele {len(pfade)} Dateien …", lambda: stapel.entschluesseln(pfade, ziel, bunde),
                     lambda r: _t(f"{len(r['fertig'])} Dateien entschlüsselt und vollständig geprüft → {ziel}.") + (" " + _t(
                         f"{r['repariert']} beschädigte Stellen hat der Fehlerschutz repariert.") if r["repariert"] else ""))

    def umschluesseln(self, ordner: bool = False):
        """(3.9.7) Vorhandene .trpf-Dateien bekommen den gewählten Schlüsselbund (app/umschluesseln.py)."""
        from tropfen.app import umschluesseln as U
        titel = "Schlüsselbund wechseln"
        if not self._entsperrt(lambda: self.umschluesseln(ordner)): return
        try: neu, mehr = (self._bund_name(), *self._file_keys()), self._mehr_bunde()
        except ValueError as e: self._fail(titel, e); return
        if self._standard_schluessel():
            messagebox.showwarning(titel, "Wähle oben zuerst den neuen Schlüsselbund. Die Standard-Schlüssel sind öffentlich und schützen nichts.", parent=self); return
        if ordner: wahl = [filedialog.askdirectory(title="Ordner wählen – alle .trpf-Dateien darin bekommen den neuen Schlüsselbund", initialdir=self._dir())]
        else: wahl = list(filedialog.askopenfilenames(title="Verschlüsselte Dateien wählen", initialdir=self._dir(), filetypes=[("Tropfen-Datei", FILE_EXT)]) or ())
        wahl = [p for p in wahl if p]
        if not wahl: return
        self._remember_dir(wahl[0]); pfade = U.dateien(wahl)
        if not pfade: messagebox.showinfo(titel, "Dort liegen keine .trpf-Dateien.", parent=self); return
        if not messagebox.askyesno(titel, _t(f"{len(pfade)} Dateien auf den Schlüsselbund „{neu[0] or _t('eingesetzter Schlüsselbund')}“ umstellen?") + (
                "\n" + _t("Öffnen können sie du und: {0}.").replace("{0}", ", ".join(n for n in self.datei_mehr if n != self._bund_name())) if mehr else "") + "\n\n" + _t(
                "Tropfen liest jede neue Datei ganz und vergleicht sie, bevor sie die alte ersetzt. Die alte Fassung wird überschrieben und gelöscht.") + "\n" + _t(
                "Kopien an anderen Orten (Sicherungen, Cloud, schon verschickt) behalten den alten Schlüsselbund."), parent=self): return
        bunde, zusatz = self.alle_bunde(), int(self.zusatz.get())
        try: unter = signaturen.geheim(self._kontakt_dir())       # eigene Unterschriften gelten danach weiter, auch wenn der Haken gerade aus ist
        except (OSError, ValueError): unter = None

        def done(r, err):
            if err is not None: self._fail(titel, err); return
            msg = _t(f"{len(r['fertig'])} Dateien haben jetzt den neuen Schlüsselbund.") + (" " + _t(f"{len(r['schon'])} hatten ihn schon.") if r["schon"] else "")
            if r["ohne"]: msg += " " + _t(f"Bei {len(r['ohne'])} fiel die Unterschrift eines anderen weg: Sie galt nur mit dem alten Schlüsselbund.")
            self.file_info.set(msg); self._set_status(msg, "warn" if r["fehler"] else "ok")
            if r["fehler"]:
                messagebox.showwarning(titel, _t(f"{len(r['fehler'])} Dateien gingen nicht (sie sind unverändert):") + "\n\n" + "\n".join(
                    f"• {os.path.basename(p)}: {_t(g)}" for p, g in r["fehler"][:12]) + ("\n…" if len(r["fehler"]) > 12 else ""), parent=self)
        self._run_bg(f"Schlüssele {len(pfade)} Dateien um …", lambda: U.umschluesseln(pfade, neu, bunde, zusatz, unter, mehr), done)

    def file_encrypt(self, src: str = None):
        if not src:
            wahl = [p for p in filedialog.askopenfilenames(title="Dateien zum Verschlüsseln wählen", initialdir=self._dir()) or () if p]
            if len(wahl) > 1: self.files_encrypt(wahl); return
            src = wahl[0] if wahl else None
        if not src or not self._unterschrift_bereit(lambda: self.file_encrypt(src)): return
        self._remember_dir(src)
        try:
            (m1, m2, m3, extra), wahl = self._file_keys(), self._datei_wahl()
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

        loesche, dazu = self._loeschen_ok([src]), self._wahl_text(wahl)

        def work():
            info = encrypt_file(src, dst, m1, m2, m3, extra, file_type=detect_file(src), merken=True, **wahl)
            if loesche:
                from tropfen.app.stapel import original_loeschen
                with resources.bleibt(): original_loeschen(src, info["path"], m1, m2, m3, extra)
            return info

        def done(info, err):
            if err is not None:
                self._fail("Datei verschlüsseln", err)
                if getattr(err, "liegt", ""): self.file_info.set(self._abbruch_text(err))
                return
            von, nach, wo = human_size(info["size"]), human_size(info["out_size"]), os.path.basename(info["path"])
            if info["komprimiert"]:
                kern = _t(f"Datei verschlüsselt: {info['name']} – {typ_text(info['typ'])}, {von} → {wo} ({nach}, vorher komprimiert)")
            else:
                kern = _t(f"Datei verschlüsselt: {info['name']} – {typ_text(info['typ'])}, {von} → {wo} ({nach})")
            if info["fortgesetzt"]: kern += " " + _t(f"Die ersten {info['fortgesetzt'] * 100 // max(1, info['size'])} % waren vom letzten Mal schon da.")
            kern += self._teile_text(info) + dazu; schwach = self._weak_file_hint(m2, m3)
            msg = kern + " " + _t(f"in {_de(info['seconds'])} s.") + (" " + _t("Das Original ist verglichen und gelöscht.") if loesche else "") + schwach
            self.file_info.set(kern + "\n" + self._summe_text(info)); self._set_status(msg, "warn" if schwach else "ok"); self._result(info["path"]); self._merke_dateien("ver", [src])
            self.sig_datei.text(_t("Mit deiner Unterschrift.") if wahl["unterschrift"] else "")
        self._run_bg(f"Verschlüssele {os.path.basename(src)} ({human_size(size)}) …", work, done, plan=self._datei_plan(size, wahl, loesche))

    @staticmethod
    def _summe_text(info: dict) -> str:
        """„SHA-256 des Originals: …“ – daran sieht man später oder am anderen Gerät, dass es wirklich dieselbe Datei ist"""
        return _t("SHA-256 des Originals: {0}").replace("{0}", info["sha256"]) if info.get("sha256") else ""

    @staticmethod
    def _datei_plan(size: int, wahl: dict, loesche: bool) -> list:
        return file_plan(3, size, "enc", wahl["zusatz"], len(wahl["mehr"])) + (file_plan(3, size, "dec", wahl["zusatz"])[-1:] if loesche else [])

    def folder_encrypt(self, src: str = None, mode: str = None):
        """(3.9) Ganzer Ordner – als ein Archiv-Strom (beliebig groß, wenig Speicher) oder jede Datei einzeln."""
        from tropfen.core import folder as F
        src = src or filedialog.askdirectory(title="Ordner zum Verschlüsseln wählen", initialdir=self._dir())
        if not src or not self._unterschrift_bereit(lambda: self.folder_encrypt(src, mode)): return
        try:
            (m1, m2, m3, extra), wahl = self._file_keys(), self._datei_wahl()
        except ValueError as e:
            self._fail("Ordner verschlüsseln", e); return
        from tropfen.app import stapel
        dazu = self._wahl_text(wahl); mit = _t("Mit deiner Unterschrift.") if wahl["unterschrift"] else ""
        name = os.path.basename(src.rstrip("/\\")) or _t("Ordner")
        mode = mode or self._ordner_wie(name, src)
        if mode is None: return
        loesche = False
        geloescht = lambda i: " " + _t(f"{i['weg']['geloescht']} Originale verglichen und gelöscht.") + (
            " " + _t(f"{i['weg']['geblieben']} blieben, weil sie sich gerade geändert haben oder gesperrt sind.") if i["weg"]["geblieben"] else "") if i.get("weg") else ""
        if mode == "strom":
            dst = filedialog.asksaveasfilename(title="Verschlüsselten Ordner speichern als", defaultextension=FILE_EXT,
                                               initialfile=name + FILE_EXT, initialdir=os.path.dirname(src), filetypes=[("Tropfen-Datei", FILE_EXT)])
            if not dst: return
            loesche = self._loeschen_ok([src])

            def work(p):
                info = F.encrypt_folder(src, dst, m1, m2, m3, extra, geplant=p, **wahl)
                if loesche and not info["geaendert"]:
                    with resources.bleibt(): info["weg"] = stapel.ordner_loeschen(src, p, info["path"], m1, m2, m3, extra)
                return info

            def gelesen(p, err):
                if err is not None: self._fail("Ordner verschlüsseln", err); return
                self._run_bg(f"Verschlüssele Ordner {name} ({human_size(p[1])}) …", lambda: work(p), done, plan=self._datei_plan(p[1], wahl, loesche))

            def done(info, err):
                if err is not None: self._fail("Ordner verschlüsseln", err); return
                msg = (_t(f"Ordner verschlüsselt: {info['dateien']} Dateien, {human_size(info['size'])} → {os.path.basename(info['path'])}")
                       + (_t(f" – {info['uebersprungen']} Verknüpfungen o. Ä. übersprungen") if info["uebersprungen"] else "") + "." + self._teile_text(info) + dazu + geloescht(info))
                self.file_info.set(msg); self._set_status(msg, "warn" if info["geaendert"] or info["gesperrt"] else "ok"); self._result(info["path"]); self._merke_dateien("ver", [src])
                self.sig_datei.text(mit); self._gesperrt_zeigen(info["gesperrt"])
                if info["geaendert"]:
                    messagebox.showwarning("Ordner verschlüsseln", _t(
                        "Während des Verschlüsselns hat ein Programm in diese Dateien geschrieben. Das Neueste davon fehlt in der verschlüsselten Datei:")
                        + "\n\n" + "\n".join("• " + n for n in info["geaendert"][:15]) + ("\n…" if len(info["geaendert"]) > 15 else ""), parent=self)
            self._run_bg(f"Lese Ordner {name} …", lambda: F.plan(src), gelesen)          # große Ordner: nicht im Fenster zählen, sonst steht es still
        else:
            out = filedialog.askdirectory(title="Wohin? Tropfen legt dort einen neuen Ordner mit den verschlüsselten Dateien an", initialdir=os.path.dirname(src))
            if not out: return
            out = F._frei(os.path.join(out, name + " (" + _t("verschlüsselt") + ")")); loesche = self._loeschen_ok([src])

            def einzeln():
                info = F.encrypt_folder_each(src, out, m1, m2, m3, extra, **wahl)
                if loesche:
                    with resources.bleibt(info["dateien"]): info["weg"] = stapel.einzeln_loeschen(src, info["pfade"], m1, m2, m3, extra)
                return info

            def done(info, err):
                if err is not None: self._fail("Ordner verschlüsseln", err); return
                msg = _t(f"{info['dateien']} Dateien einzeln verschlüsselt → {info['ziel']}.") + dazu + geloescht(info); self._merke_dateien("ver", [src])
                self.file_info.set(msg); self._set_status(msg, "warn" if info["fehler"] else "ok"); self._result(info["ziel"])
                self.sig_datei.text(mit); self._gesperrt_zeigen([os.path.relpath(p, src) for p, _g in info["fehler"]])
            self._run_bg(f"Verschlüssele jede Datei in {name} …", einzeln, done)

    def _gesperrt_zeigen(self, namen: list):
        if namen:
            messagebox.showwarning("Ordner verschlüsseln", _t(
                "Diese Dateien sind nicht dabei. Ein anderes Programm hält sie gerade fest, oder dein Benutzerkonto darf sie nicht lesen:")
                + "\n\n" + "\n".join("• " + n for n in namen[:15]) + (f"\n… (+{len(namen) - 15})" if len(namen) > 15 else ""), parent=self)

    def _ordner_wie(self, name: str, src: str):
        """Als eine Datei („strom“) oder jede einzeln („einzeln“)? None: abgebrochen. Nebenbei zählt Tropfen, was in dem Ordner ist."""
        wahl, zahl = [None], []
        d = B.Fenster(self, "Ordner verschlüsseln", 560, spaeter=True)
        B.text(d.innen, _t("Wie soll „{0}“ verschlüsselt werden?").replace("{0}", name), art="fett").pack(fill="x")
        inhalt = tk.StringVar(value=_t("Tropfen zählt, was darin ist …")); B.text(d.innen, textvariable=inhalt, rolle="mut").pack(fill="x", pady=(6, 0))

        def zaehlen():
            from tropfen.core.folder import plan
            try: p = plan(src); zahl.append((sum(1 for _ti, x in p[0] if x), sum(ti.size for ti, x in p[0] if x), len(p[4])))
            except (OSError, ValueError) as e: zahl.append(klartext(e))

        def zeigen():
            if not d.winfo_exists(): return
            if not zahl: d.after(150, zeigen); return
            z = zahl[0]
            if isinstance(z, str): inhalt.set(_t(z)); return
            s = sum(x[1] for x in file_plan(3, z[1], "enc", int(self.zusatz.get()), len(self.datei_mehr)))
            dauer = _t("ein paar Sekunden") if s < 15 else _t(f"{max(1, round(s / 60))} Minuten") if s >= 90 else _t("eine Minute") if s >= 40 else _t("eine halbe Minute")
            inhalt.set(_t(f"{z[0]} Dateien, zusammen {human_size(z[1])}. Das dauert ungefähr {dauer}.") + (" " + _t(
                f"{z[2]} davon hält gerade ein anderes Programm fest, die kommen nicht mit.") if z[2] else ""))
        threading.Thread(target=zaehlen, daemon=True).start(); d.after(150, zeigen)

        def nimm(w): wahl[0] = w; d.destroy()
        for w, titel, was, stil in (
                ("strom", "Als eine Datei (empfohlen)", "Eine .trpf-Datei, beliebig groß. Von außen sieht man nicht, was darin ist. Beim Entschlüsseln wird wieder "
                 "ein Ordner daraus.", "Haupt.TButton"),
                ("einzeln", "Jede Datei einzeln", "Ein neuer Ordner mit einer .trpf für jede Datei. Gut für Cloud-Ordner. Die Dateinamen bleiben sichtbar.", "TButton")):
            ttk.Button(d.innen, text=titel, style=stil, command=lambda w=w: nimm(w)).pack(anchor="w", pady=(14, 2))
            B.text(d.innen, was, "mut").pack(fill="x")
        B.knopfzeile(d.innen, ("Abbrechen", d.destroy, "rechts"))
        d.modal(); d.warten()
        return wahl[0]

    def file_decrypt(self, src: str = None):
        if not src:
            wahl = [p for p in filedialog.askopenfilenames(title="Tropfen-Dateien (.trpf) wählen", initialdir=self._dir(), filetypes=[
                ("Tropfen-Datei", FILE_EXT), ("Bild mit Versteck", "*.png"), ("Alle Dateien", "*.*")]) or () if p]
            if len(wahl) > 1 and all(p.lower().endswith(FILE_EXT) for p in wahl): self.files_decrypt(wahl); return
            if len(wahl) > 1: self.open_paths(wahl, "--entschluesseln"); return          # Bilder dabei: eins nach dem anderen
            src = wahl[0] if wahl else None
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

        bunde = [("", m1, m2, m3, extra)] + self.alle_bunde()[1:]

        def work():
            from tropfen.core import filecheck                    # (3.9.7) passt ein anderer gespeicherter Schlüsselbund, nimmt Tropfen den
            return filecheck.oeffnen(src, bunde, lambda b: decrypt_file(src, out_dir, b[2], b[3], b[4], master1=b[1]))

        def done(info, err):
            aufraeumen()
            if err is not None: self._fail("Datei entschlüsseln", err); return
            satz = self._passt_zu(info["bund"]) + " " if info["bund"] else ""
            msg = _t(f"Datei entschlüsselt und vollständig geprüft: gespeichert als {info['path']} "
                     f"({typ_text(info.get('typ') or 'Datei')}, {human_size(int(info.get('size', 0)))}).")
            if info["repariert"]:                                 # der Fehlerschutz hat geholfen – die Quelle ist aber beschädigt
                msg += " " + _t(f"{info['repariert']} beschädigte Stellen hat der Fehlerschutz repariert. Mache am besten eine neue Kopie "
                                         "der verschlüsselten Datei („Dateien prüfen…“ → „Reparieren…“).")
            msg += self._angaben_text(info["angaben"])
            self.file_info.set(msg + ("\n" + self._summe_text(info) if info.get("sha256") else "") + ("\n\n" + _t("Notiz:") + " " + info["angaben"]["notiz"] if info["angaben"].get("notiz") else ""))
            self._set_status(satz + msg, "warn" if info["repariert"] else "ok"); self._result(info["path"])
            if not bild_tmp: self._merke_dateien("ent", [src], info["bund"])
            self.sig_datei.zeige(info["unterschrift"])
            self._preview(info["path"])
        self._run_bg(f"Entschlüssele {os.path.basename(src)} …", work, done, plan=file_plan(head["stage"], head["size"], "dec"),
                     sonst=lambda _g: aufraeumen())

    def pruefen_open(self, pfade=None):
        """(3.9.7) Fenster „Dateien prüfen“: heil oder beschädigt, welcher Schlüsselbund passt, retten, was noch geht."""
        from tropfen.gui import pruefdlg
        if self._entsperrt(lambda: self.pruefen_open(pfade)): return pruefdlg.PruefDialog(self, self._kontakt_dir(), pfade)

    def _preview(self, path):
        """(3.9, Punkt 32) Vorschau für entschlüsselte Bilder (PNG/GIF direkt in Tk)."""
        if not path.lower().endswith((".png", ".gif")) or os.path.getsize(path) > 30 << 20: return
        try:
            img = tk.PhotoImage(file=path)
            gross = mass.px(480); k = max(1, (max(img.width(), img.height()) + gross - 1) // gross)
            if k > 1: img = img.subsample(k)
            w, f = B.fenster(self, os.path.basename(path))
            lab = ttk.Label(f, image=img); lab.image = img; lab.pack()
            B.knopfzeile(f, ("Schließen", w.destroy, "rechts"))
        except Exception:
            pass

    def file_stego(self):
        """(3.9, Punkt 32) Datei verschlüsseln und unsichtbar in einem Bild (PNG) verstecken."""
        from tropfen.core import stego
        from tropfen.core.filecrypt import encrypt_bytes
        src = filedialog.askopenfilename(title="Datei zum Verstecken wählen", initialdir=self._dir())
        if not src or not self._unterschrift_bereit(self.file_stego): return
        cov = filedialog.askopenfilename(title="Tarn-Bild wählen (Foto: JPG, PNG, WebP …) – Abbrechen = schlichtes Farbbild",
                                         initialdir=os.path.dirname(src),
                                         filetypes=[("Bilder", "*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff *.heic"),
                                                    ("Alle Dateien", "*.*")])
        dst = filedialog.asksaveasfilename(title="Bild speichern als", defaultextension=".png", filetypes=[("PNG-Bild", "*.png")],
                                           initialdir=os.path.dirname(cov or src),
                                           initialfile=(os.path.splitext(os.path.basename(cov))[0] + "_.png") if cov else "bild.png")
        if not dst: return
        try:
            (m1, m2, m3, extra), wahl = self._file_keys(), self._klein_wahl()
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
            enc = encrypt_bytes(data, os.path.basename(src), m1, m2, m3, extra, file_type=kind, mtime=os.path.getmtime(src), **wahl)
            cover = None
            if cov:
                with open(cov, "rb") as f: cover = f.read()
            png = stego.embed(cover, enc)
            write_private_file(dst, png)                   # ganz oder gar nicht (kein halbes Bild bei voller Platte)
            return {"size": len(data), "enc": len(enc), "png": len(png)}

        def done(info, err):
            if err is not None: self._fail("Im Bild verstecken", err); return
            msg = (f"Datei versteckt: {os.path.basename(src)} ({human_size(info['size'])}) im Bild "
                   f"{os.path.basename(dst)} ({human_size(info['png'])}). Öffnen mit „Datei entschlüsseln…“ (Bild wählen).")
            msg = _t(msg) + self._wahl_text(wahl)
            self.file_info.set(msg); self._set_status(msg, "ok"); self._result(dst); self.sig_datei.text(_t("Mit deiner Unterschrift.") if wahl["unterschrift"] else "")
        self._run_bg(f"Verstecke {os.path.basename(src)} im Bild …", work, done)

    def file_radio(self):
        src = filedialog.askopenfilename(title="Datei für den Funk wählen (bis 4 MiB – je kleiner, desto besser)",
                                         initialdir=self._dir())
        if not src or not self._unterschrift_bereit(self.file_radio): return
        self._remember_dir(src)
        try:
            (m1, m2, m3, extra), wahl = self._file_keys(), self._klein_wahl()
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
            data, info = file_radio_payload(src, m1, m2, m3, extra, **wahl)
            sigs, winfo, sess = message_signals(data, ITYPE_FILE, sr, o)
            paths = wav_names(fp, len(sigs))
            for path, x in zip(paths, sigs): write_private_file(path, to_wav_bytes(x, sr))
            return info, winfo, sess, paths

        def done(res, err):
            if err is not None: self._fail("Datei per Funk", err); return
            info, w, sess, paths = res
            self._last_session = (sess, sr, o)
            self._set_status(f"Datei per Funk vorbereitet: {info['name']} ({typ_text(info['kind']['desc'])}, {human_size(info['size'])}) "
                             f"→ {len(paths)} WAV-Datei(en) ab {os.path.basename(paths[0])}: "
                             f"{ofdm_wav_text(w)}. Fehlen beim Empfänger Pakete: „Nachschub-WAV…“.", "ok")
        self._run_bg(f"Bereite {os.path.basename(src)} für den Funk vor …", work, done,
                     plan=self._datei_plan(size, wahl, False) + [("selftest", 2.0, "Selbsttest")])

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
        """Hilfe öffnen (Kapitel-Liste, Suche) – ein schon offenes Fenster kommt nach vorn."""
        from tropfen.gui.hilfefenster import HilfeFenster
        h = self.__dict__.get("_hilfe")
        try:
            if h is not None and h.winfo_exists():
                h.deiconify(); h.lift(); h.focus_set()
                if chapter: h.springen(str(chapter))
                return h
        except Exception: pass
        self._hilfe = HilfeFenster(self, chapter)
        return self._hilfe


def _warm_up():
    try:
        from tropfen.audio.live import warm_up
        warm_up()
    except Exception:
        pass                                              # nur eine Beschleunigung


CURRENT = None


def _qr_link(text: str) -> bool:
    from tropfen.data import qrbund
    return qrbund.looks_like(text.strip()) and len(text) < 8000


def setup_language(code=None):
    """(3.9) Sprache vor dem Aufbau der Oberfläche setzen und an Tk hängen."""
    try:
        i18n.set_language(code or load_config().get("sprache", "auto"))
        i18n.install_tk(tk, ttk, messagebox, filedialog, simpledialog)
        from tropfen.core import teile
        teile.WORTE = ("teil", "von") if i18n.LANG == "de" else ("part", "of")
        if mass.web():                                            # Android: auch „Ja/Nein“, Dateiauswahl und Fensterknöpfe der Seite
            from tkweb import core
            core.sprache(_t, i18n.LANG)
    except Exception:
        pass


def run(view=None, open_paths=None, verb="--oeffnen", kopiert=False):
    """Startet die Oberfläche (Doppelklick auf Tropfen.pyw oder python -m tropfen). Seit 3.7 gibt es nur noch eine
       Ansicht; view wird für alte Aufrufe (--einfach / --erweitert) angenommen und nicht mehr gebraucht."""
    if not _HAS_TK:
        sys.exit("tkinter fehlt – unter Linux z. B.: sudo apt install python3-tk")
    try:
        from tropfen.data import ueberall
        if "ANDROID_ROOT" not in os.environ and not open_paths and ueberall.melden("zeigen", nur_versteckt=True): return      # (3.9.7) läuft schon neben der Uhr: dieses Fenster holen
        mass.scharf()                                             # vor dem ersten Fenster: scharf auf 4K-Bildschirmen
        setup_language()
        app = App()
        global CURRENT
        CURRENT = app
        if open_paths: app.after(400, lambda: app.open_paths(open_paths, verb))
        if kopiert: app.after(1200, app.kopiert_zeigen)
        if sys.platform == "darwin":                              # (3.9.7) Doppelklick auf .trpf oder aufs Dock-Symbol gezogen
            try:
                app.createcommand("::tk::mac::OpenDocument", lambda *p: app.after(200, lambda: app.open_paths(list(p))))
                app.createcommand("::tk::mac::ReopenApplication", app.fenster_zeigen); app.createcommand("::tk::mac::Quit", app._ganz_beenden)      # Klick im Dock; Cmd + Q
            except tk.TclError: pass
        app.mainloop()
    except Exception:
        import traceback
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("Startfehler", traceback.format_exc())
