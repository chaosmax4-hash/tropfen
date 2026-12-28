"""Anwendungs-Schicht: Encodieren/Decodieren als Aufträge (ohne GUI, testbar)."""
import array, re
from typing import Optional, Tuple
from tropfen import deps
from tropfen.deps import NUMPY_HINT
from tropfen.i18n import N_, t as _t
from tropfen.app.ofdm_settings import message_payload, ofdm_message_wavs
from tropfen.audio.autofix import auto_search, pick_s1_text
from tropfen.audio.bfsk import binary_to_wav, wav_load
from tropfen.audio.bits import apply_bit_ops, bits_as_text, clean_bits, looks_like_bits, to_binary
from tropfen.audio.channeltest import ofdm_test_rx
from tropfen.audio.ofdm import PTYPE_TEST, ofdm_rx
from tropfen.audio.wavio import read_wav_mono, read_wav_np
from tropfen.core import zusatz as Z
from tropfen.core.backends import _AES_BACKEND, _HAS_SCRYPT, _NPUBBYTES, _need_argon2, _need_x, _scrypt
from tropfen.core.codec import _MAP32_DEC, b32_qwertz_decode, b32_qwertz_encode
from tropfen.core.kdf import kdf_root, kdf_root2
from tropfen.core.keys import s3_secret
from tropfen.core.primitives import clear_secret_caches
from tropfen.core.s1 import RESERVED_CHARS, S1Keys, cal_day, s1_decode, s1_encode, s1_keys
from tropfen.core.primitives import ohne_ersatzzeichen
from tropfen.core import angaben, merkzeichen, signatur
from tropfen.core.s2 import s2_neu, s2_oeffnen, s2_open3, s2_seal
from tropfen.core.s3 import S3_SALT_DIFF_MAX, S3_SALT_LEN, s3_format, s3_oeffnen, s3_salt, s3_seal
from tropfen.errors import CryptoError, DecodeError, IntegrityError, OFDMNotFound, Verfallen
from tropfen.legacy.legacy2x import (ALT_S6V1_SALT_LEN, ALT_S6V2_SALT_LEN, alt_derive_s14_seeds, alt_derive_s5_seed,
    alt_s14_decode, alt_s5_key, alt_s5_open, alt_s6_open, alt_s6_secret)
from tropfen import resources


def load_audio_message(path: str, auto: bool, bps: int, f0: float, f1: float):
    """WAV fürs Decodieren laden: zuerst OFDM (wenn numpy da ist), sonst BFSK.
       Rückgabe ("ofdm", Ergebnis) | ("test", Kanaltest-Messung) | ("bfsk", (Kandidaten, Info, Bericht)).
       Ist ein OFDM-Kopf lesbar, die Nutzdaten aber nicht, kommt OFDMError (BFSK zu probieren wäre sinnlos)."""
    quelle = path
    if deps.HAS_NP:
        x, sr = read_wav_np(path)
        try:
            r = ofdm_rx(x, sr)
        except OFDMNotFound:
            r = None
        if r is not None:
            return ("test", ofdm_test_rx(x, sr)) if r["ptype"] == PTYPE_TEST else ("ofdm", r)
        quelle = array.array("d", x.tobytes()), sr; del x         # große Aufnahmen nicht noch einmal lesen und umrechnen
    try:
        cands, info, rep = wav_load(quelle, auto, bps, f0, f1)
    except ValueError as e:
        if not deps.HAS_NP:
            raise ValueError(f"{e} – Falls die WAV mit dem OFDM-Funkmodem erstellt wurde: {NUMPY_HINT}") from None
        raise
    if not deps.HAS_NP and auto and (_bfsk_poor(rep) or looks_like_ofdm(path)):    # vermutlich OFDM
        if rep is not None: rep["ofdm_like"] = True
        info += f" – Achtung: kein lesbares BFSK; falls die WAV mit dem OFDM-Funkmodem erstellt wurde: {NUMPY_HINT}"
    return "bfsk", (cands, info, rep)


def looks_like_ofdm(path: str) -> bool:
    """Ohne numpy: sieht die Aufnahme nach OFDM aus? BFSK besteht aus reinen Tönen (Wölbung/Kurtosis ≈ 1,5, Spitze ≈ 1,4 ×
       Effektivwert), OFDM ist rauschartig (Kurtosis ≈ 2,3–3, hohe Spitzen). Blöcke zu 0,1 s, höchstens 20 s, reines
       Python. Ein Fehlalarm kostet nur einen zusätzlichen Hinweis."""
    try:
        x, sr = read_wav_mono(path)
    except (OSError, ValueError):
        return False
    n = max(64, int(0.1 * sr))
    stats = []
    for a in range(0, min(len(x), 20 * sr) - n + 1, n):
        seg = x[a:a + n]
        m2 = sum(v * v for v in seg) / n
        if m2 <= 0: continue
        m4 = sum((v * v) ** 2 for v in seg) / n
        stats.append((m2, m4 / (m2 * m2)))
    if not stats: return False
    top = max(m2 for m2, _k in stats)
    loud = [k for m2, k in stats if m2 > 0.01 * top]                 # Stille/Rauschen dazwischen nicht zählen
    hits = sum(1 for k in loud if k > 2.2)
    return hits >= 2 and hits >= 0.25 * len(loud)


# =====================================================================================================
# Aufträge (ohne GUI – testbar, laufen im Hintergrund-Thread)
# =====================================================================================================
DEFAULT_MASTER1 = "A1B2C3D4"
DEFAULT_MASTER2 = "DULLUNGEN"
DEFAULT_MASTER3 = "DACHADUS"
DEFAULT_EXTRA3 = "ÖLLERS55"
STAGE_NAMES = {1: "S1 (Verschleierung)", 2: "S1+S2 (XChaCha20)", 3: "S1+S2+S3 (Hochsicherheit)"}
S1_MISMATCH_MSG = ("Prüfung S1 fehlgeschlagen: Master S1 oder Kalender (an/aus, Datum) passt nicht zum Verschlüsseln, "
                   "oder der Text ist beschädigt.")
S1_MISMATCH_AFTER_MAC = ("S2/S3 sind korrekt entschlüsselt (Prüfsumme stimmt), aber S1 passt nicht: "
                         "Master S1 oder Kalender (an/aus, Datum) ist anders als beim Verschlüsseln.")
S1_KALENDER = ("S2/S3 sind korrekt entschlüsselt (Prüfsumme stimmt), aber S1 passt nicht: "
               "Kalender (an/aus, Datum) ist anders als beim Verschlüsseln.")       # ab S2 Generation 4: Master S1 ist sicher richtig


# (3.9.7, Grok C-23) lange Texte: S1 arbeitet Zeichen für Zeichen (gemessen ≈ 16 µs je Zeichen mit Selbsttest, beim
# Entschlüsseln ≈ 2 µs je Geheimtext-Zeichen) – ab LANG_S1 ein eigener Abschnitt im Fortschritt, ab LANG_TEXT der
# Hinweis auf den Datei-Weg (dort bleibt die Größe gleich; als Text wird es 4- bis 7-mal so lang)
LANG_S1, LANG_TEXT = 20_000, 100_000
S1_SCHRITT = "Langen Text umformen (S1)"


def s1_dauer(zeichen: int, verschluesseln: bool) -> float:
    return zeichen * (16e-6 if verschluesseln else 2.3e-6)


def text_plan(until: int, zeichen: int, verschluesseln: bool, extra=()) -> list:
    """kdf_plan, bei langen Texten mit dem Abschnitt für S1 (sonst käme er ungeplant dazu und der Balken spränge).
       zeichen: Länge der Eingabe (beim Entschlüsseln des Geheimtexts – 4-mal so lang wie der Text)."""
    lang = [("s1", s1_dauer(zeichen, verschluesseln), S1_SCHRITT)] if zeichen > LANG_S1 * (1 if verschluesseln else 4) else []
    return kdf_plan(until, lang + list(extra))


def lang_hinweis(zeichen: int, geheim: int) -> list:
    """Hinweis für sehr lange Texte: als Datei geht es schneller und bleibt gleich groß."""
    if zeichen < LANG_TEXT: return []
    return [f"Langer Text ({zeichen} Zeichen): der Geheimtext ist {round(geheim / zeichen)}-mal so lang. Als Datei verschlüsselt "
            "bleibt er gleich groß und es geht schneller."]


def kdf_plan(until: int, extra=()) -> list:
    """Fortschritts-Plan (Abschnitt, erwartete Sekunden, Text) für Encodieren/Decodieren – für Restzeit-Anzeigen."""
    T = resources.KDF_TIMES
    plan = [("kdf:S1", T["chain_root"], "Schlüssel berechnen (S1)")]
    if until >= 2: plan.append(("kdf:S2", T["chain_root"], "Schlüssel berechnen (S2)"))
    if until == 3: plan.append(("kdf:S3", T["chain_s3"], "Schlüssel berechnen (S3)"))
    return plan + list(extra)


def file_plan(stage: int, size: int, verb: str, zusatz: int = 0, mehr: int = 0) -> list:
    """Plan für Datei-Aufträge (verb: "enc" | "dec"). zusatz: mit Zusatz-Schichten (core/zusatz.py); mehr: für so viele weitere Schlüsselbunde –
       jeder braucht seine eigenen drei Ableitungen."""
    T = resources.KDF_TIMES
    # (3.9.7) S1 kommt immer zuerst – seine Ableitung gehört in den Plan; sonst kam sie als ungeplanter Schritt dazu,
    # die Summe wuchs und der Balken sprang zurück
    from tropfen.core.filecrypt import SUMME_BIS
    vorher = [("file-summe", max(0.05, size / 800e6), "Prüfsumme des Originals")] if verb == "enc" and size <= SUMME_BIS else []
    plan = vorher + [("file-kdf", 0.05, "Schlüssel berechnen"), ("kdf:S1", T["chain_root"], "Schlüssel berechnen (S1)"),
            ("kdf:S2", T["chain_root"], "Schlüssel berechnen (S2)")]
    if stage == 3: plan.append(("kdf:S3", T["chain_s3"], "Schlüssel berechnen (S3)"))
    for n in range(2, mehr + 2): plan += [(f"kdf:{x}#{n}", T["chain_s3" if x == "S3" else "chain_root"], f"Schlüssel berechnen ({x})") for x in ("S1", "S2", "S3")]
    plan.append((f"file-{verb}", max(1.0, size / 60e6 * (2 if stage == 3 else 1) + (Z.dauer(size, zusatz) if zusatz else 0)), "Datei verschlüsseln" if verb == "enc" else "Datei entschlüsseln"))
    return plan


def check_libs(until: int):
    _need_argon2()
    if not _HAS_SCRYPT: _scrypt(b"", b"", 2, 1, 1, 1)
    if until >= 2: _need_x()
    if until == 3 and _AES_BACKEND is None:
        raise RuntimeError("Stufe 3 braucht AES-256: pip install cryptography")


def resolve_plaintext(raw: str, in_fmt: str) -> Tuple[str, str]:
    """Klartext fürs Encodieren bestimmen. in_fmt: 'auto' | 'text' | 'bin'. Rückgabe (Text, Hinweis).
       (3.9.7, Grok C-08) „Auto“ verschlüsselt IMMER den Text, wie er dasteht: vorher wurde „01000001“ still zu „A“ –
       nach dem Entschlüsseln stand dann etwas anderes da, als man geschrieben hatte. Bits als Eingabe gibt es mit
       „Binär“ (ausdrücklich gewählt). Beim DECODIEREN bleibt Auto-Erkennung von Bits (Geheimtext ist nie Klartext)."""
    if in_fmt == "text":
        return raw, ""
    t = bits_as_text(raw) if looks_like_bits(raw) else None
    if in_fmt == "bin":
        if not looks_like_bits(raw):
            raise ValueError("Eingabe-Format „Binär“: nur 0/1 und Leerraum erlaubt (mind. 8 Bits).")
        if not t:
            raise ValueError("Eingabe-Format „Binär“: Bits ergeben keinen gültigen UTF-8-Text "
                             "(Anzahl muss ein Vielfaches von 8 sein).")
        return t, "Eingabe als Binär (UTF-8) gelesen"
    if t:
        return raw, "Eingabe besteht nur aus 0 und 1 – als Text verschlüsselt (sind es Bits, „Binär“ wählen)"
    return raw, ""


def encode_job(p: dict) -> dict:
    try:
        with merkzeichen.benutzen(merkzeichen.fuer(p.get("master1"), p.get("master2"), p.get("master3"), p.get("extra3"))): return _encode_job(p)
    finally:
        clear_secret_caches()


def _encode_job(p: dict) -> dict:
    raw = p["raw"]
    if len(raw) > resources.MAX_INPUT_CHARS: raise ValueError("Eingabe zu groß (über 16 Mio. Zeichen).")
    if not raw: raise ValueError("Eingabe ist leer.")
    text, note = resolve_plaintext(raw, p.get("in_fmt", "auto"))
    if not text: raise ValueError("Eingabe ist leer.")
    ohne_ersatzzeichen(text, "Eingabe")                       # (Grok C-12) klare Meldung statt UnicodeEncodeError
    u = p["until"]; check_libs(u)
    if p.get("angaben") and u < 2: raise ValueError("Ablauf und „nur einmal öffnen“ gibt es erst ab S1 + S2 – stelle den Schutz höher.")
    K1 = s1_keys(kdf_root("S1", p["master1"]), cal_day(p["cal_active"], p["cal_ts"]))
    if len(text) > LANG_S1: resources.stage("s1", S1_SCHRITT, s1_dauer(len(text), True))
    code = s1_encode(text, K1)
    if s1_decode(code, K1, strict=True) != text:
        raise RuntimeError("Selbsttest S1 fehlgeschlagen – der Text wäre nicht exakt wiederherstellbar.")
    if u >= 2:
        root2 = kdf_root2(p["master2"], p["master1"])
        geheim3 = s3_secret(p.get("master3", ""), p.get("extra3")) if u == 3 else None
        root1 = kdf_root("S1", p["master1"]); offen, ang = angaben.in_nachricht(p.get("angaben"), code, root1)
        mit = signatur.in_nachricht(p["unterschrift"], code, root1, signatur.bindung(root2, geheim3), angaben=offen) if p.get("unterschrift") else b""
        raw2 = s2_seal(code, root2, mit, ang)
        if s2_oeffnen(raw2, root2) != (code, mit, ang): raise RuntimeError("Selbsttest S2 fehlgeschlagen.")
        raw_out = s3_seal(raw2, geheim3, p.get("zusatz", 0)) if u == 3 else raw2
        code = b32_qwertz_encode(raw_out)
    hinweise = lang_hinweis(len(text), len(code))
    bits = apply_bit_ops(to_binary(code), p["inv"], p["rev"])
    wav = wav_info = sess = None; wavs = []
    if p.get("out_fmt") == "wav":
        if p.get("audio_mode") == "ofdm":
            payload, itype = message_payload(code, u)
            wavs, wav_info, sess = ofdm_message_wavs(payload, itype, p["sr"], p["ofdm"])
            wav = wavs[0]
        else:
            resources.stage("bfsk", "Ton erzeugen (BFSK)", 0.2 + len(bits) / 400000)
            wav = binary_to_wav(bits, p["sr"], p["bps"], p["f0"], p["f1"]); wavs = [wav]
    return {"code": code, "bits": bits, "wav": wav, "wavs": wavs, "wav_info": wav_info, "session": sess, "note": note,
            "hinweise": hinweise}


def looks_like_s1_text(s: str) -> bool:
    """S2/S3-Texte bestehen nur aus qwertz…234567 in EINER Schreibweise. Gemischte Groß-/Kleinschreibung oder
       fremde Zeichen (Satzzeichen, 0/1/8/9, Umlaute) sprechen für einen S1-Text. Nur für Hinweise benutzt."""
    t = s.strip()
    foreign = any(not (c.lower() in _MAP32_DEC or c.isspace()) for c in t)
    return foreign or (any(c.isupper() for c in t) and any(c.islower() for c in t))


def looks_like_qwertz32(s: str) -> bool:
    """Nur QWERTZ32-Zeichen (+ Leerraum), mindestens eine Ziffer 2–7 und keine Großbuchstaben: typisch S2/S3."""
    t = s.strip()
    return bool(t) and all(c in _MAP32_DEC or c.isspace() for c in t) and any(c in "234567" for c in t)


# Hinweise stehen in einer eigenen Zeile unter der Meldung: so übersetzt die Oberfläche beide Teile einzeln
QWERTZ32_HINT = "\n" + N_("Hinweis: Der Text besteht nur aus Kleinbuchstaben und den Ziffern 2–7 – das ist vermutlich ein S2- oder S3-Text.")
S1_HINT = "\n" + N_("Hinweis: Mit Großbuchstaben und Satzzeichen sieht der Text nach einem S1-Text aus.")


class DecodeContext:
    """Leitet Schlüssel erst bei Bedarf ab (neu und Altformat getrennt) und kennt alle Prüfungen."""
    MAX_KDF_SALTS = 3              # so viele verschiedene S3-Salts darf die Auto-Suche teuer durchrechnen
    # (3.9.7, Grok C-31) Die Ableitung des Altformats 2.x wächst mit der Länge des Masters (S5: 64 Zeichen Tabelle je
    # Master-Zeichen; gemessen 100 000 Zeichen = 12 s und 470 MiB – bei JEDEM fehlgeschlagenen Entschlüsseln). Bis 4096
    # Zeichen bleibt es unter 2 s; echte Master haben höchstens 512.
    ALT_MAX_MASTER = 4096

    def __init__(self, p: dict):
        self.p = p
        self._alt_seeds = self._alt_key5 = None
        self._alt_tried = set()
        self._salts = set()
        self.zusatz = 0                                       # Zusatz-Schichten der zuletzt geöffneten S3-Nachricht
        self.unterschrift = self.angaben = self.nonce = b""   # aus dem S2-Umschlag; die ersten beiden noch durch S1 verschlüsselt

    # ---- Schlüssel ----
    def K1(self) -> S1Keys:
        return s1_keys(kdf_root("S1", self.p["master1"]), cal_day(self.p["cal_active"], self.p["cal_ts"]))

    def root2(self) -> bytes:
        return kdf_root2(self.p["master2"], self.p["master1"])

    def root2_alt(self) -> bytes:                              # Generation 3 (bis 3.9.6): fester Salt
        return kdf_root("S2", self.p["master2"])

    def alt_seeds(self):
        if "seeds" not in self._alt_tried:
            self._alt_tried.add("seeds")
            if len(self.p["master1"]) <= self.ALT_MAX_MASTER:
                try: self._alt_seeds = alt_derive_s14_seeds(self.p["master1"])
                except ValueError: self._alt_seeds = None        # leerer Master war in 2.x unmöglich
        return self._alt_seeds

    def alt_key5(self):
        if "key5" not in self._alt_tried:
            self._alt_tried.add("key5")
            if len(self.p["master2"]) <= self.ALT_MAX_MASTER:
                try: self._alt_key5 = alt_s5_key(alt_derive_s5_seed(self.p["master2"]))
                except ValueError: self._alt_key5 = None
        return self._alt_key5

    def open_s3(self, data, *, auto: bool = False) -> Tuple[bytes, int]:
        """data: QWERTZ32 als str oder ASCII-Bytes. Rückgabe (innere S2-Bytes, Format 3|2|1).
           auto=True: billige Plausibilitätsprüfungen VOR Argon2 und ein Budget für teure Salt-Varianten."""
        s = data.decode("latin1") if isinstance(data, (bytes, bytearray)) else data
        raw = b32_qwertz_decode(s.lower(), strip_foreign=True)
        fmt = s3_format(len(raw))
        if fmt is None:
            raise DecodeError("S3: Die Länge passt zu keinem S3-Format – vermutlich ein S2- oder S1-Text, "
                              "oder der Text ist unvollständig.")
        if fmt == 3:
            salt, diff = s3_salt(raw)
            if auto and diff > S3_SALT_DIFF_MAX:
                raise DecodeError("S3: Salt-Kopien widersprechen sich (kein S3-Text oder stark beschädigt).")
        else:
            salt = raw[:ALT_S6V1_SALT_LEN if fmt == 1 else ALT_S6V2_SALT_LEN]
        if auto and salt not in self._salts:
            if len(self._salts) >= self.MAX_KDF_SALTS:
                raise DecodeError("S3: Auto-Suche – Rechenbudget für weitere Salt-Varianten erschöpft.")
            self._salts.add(salt)
        if fmt == 3:
            innen, self.zusatz = s3_oeffnen(raw, s3_secret(self.p.get("master3", ""), self.p.get("extra3")))
            return innen, 3
        try:
            return alt_s6_open(raw, alt_s6_secret(self.p.get("master3", ""), self.p.get("extra3"))), fmt
        except CryptoError:
            raise DecodeError(f"S3 (Altformat Tropfen 2.x, S6 v{fmt}): Prüfung fehlgeschlagen – Master S3 (alte Passphrase)/"
                              "Zusatzschlüssel (alte Schlüsseldatei) falsch oder der Text wurde verändert/beschädigt.") from None

    # ---- S2 ----
    def open_s2_raw(self, raw2: bytes, nur: Optional[int] = None) -> Tuple[str, int]:
        """Rückgabe (S1-Text, Format 4|3|2). Das Kennzeichen in der Nonce sagt, ob Generation 4 möglich ist (sonst wird
           ihre Wurzel gar nicht erst gerechnet); die Prüfsumme entscheidet. nur=3: neues S3 – innen 4 oder 3; nur=2:
           Altformat. (S3 schon mit stimmender Prüfsumme geöffnet: Tropfen verpackt nie S2 von 2.x in neues S3.)"""
        neu = s2_neu(raw2)

        def v4():
            try: c1, self.unterschrift, self.angaben = s2_oeffnen(raw2, self.root2())
            except CryptoError: return None
            self.nonce = raw2[:_NPUBBYTES]
            return c1, 4

        def v3():
            try: return s2_open3(raw2, self.root2_alt()), 3
            except CryptoError: return None

        def alt():
            k = self.alt_key5()
            if k is None: return None
            try: return alt_s5_open(raw2, k), 2
            except (CryptoError, ValueError, UnicodeDecodeError): return None
        for f in ((v4,) if neu and nur != 2 else ()) + {None: (v3, alt), 3: (v3,), 2: (alt,)}[nur]:
            r = f()
            if r is not None: return r
        if nur is not None and not (nur == 2 and len(self.p["master2"]) > self.ALT_MAX_MASTER):
            raise DecodeError("S3 stimmt, aber S2 passt nicht – Master S1 oder Master S2 falsch." if neu else
                              "S3 stimmt, aber S2 passt nicht – Master S2 falsch.")
        hint = ""
        if s3_format(len(raw2)) == 3 and s3_salt(raw2)[1] <= 48:
            hint = "\n" + N_("Hinweis: Der Text sieht nach einem S3-Text aus.")
        if neu:
            raise DecodeError("S2: Prüfsumme (Poly1305) passt nicht – Master S1 oder Master S2 falsch oder Text beschädigt." + hint)
        if len(self.p["master2"]) > self.ALT_MAX_MASTER:
            raise DecodeError(f"S2: Prüfsumme (Poly1305) passt nicht – Master S2 falsch oder Text beschädigt (nur das neue "
                              f"Format geprüft; Altformat 2.x geht bis {self.ALT_MAX_MASTER} Zeichen Master)." + hint)
        raise DecodeError("S2: Prüfsumme (Poly1305) passt nicht – Master S2 falsch oder Text beschädigt "
                          "(neues Format und Altformat 2.x geprüft)." + hint)

    def open_s2(self, data) -> Tuple[str, int]:
        s = data.decode("latin1") if isinstance(data, (bytes, bytearray)) else data
        raw = b32_qwertz_decode(s.lower(), strip_foreign=True)
        if len(raw) < _NPUBBYTES + 18:
            raise DecodeError("S2: Text zu kurz (falsche Stufe gewählt oder unvollständig).")
        return self.open_s2_raw(raw)

    # ---- S1 ----
    def _s1_strict(self, text: str, fmt: int) -> str:
        if fmt == 3:
            return s1_decode(text, self.K1(), strict=True)
        seeds = self.alt_seeds()
        if seeds is None: raise IntegrityError("kein Altformat-Master")
        return alt_s14_decode(text, *seeds, self.p["cal_active"], self.p["cal_ts"], strict=True)

    def validate_s1(self, text: str) -> str:
        for fmt in (3, 2):
            try:
                return self._s1_strict(text, fmt)
            except IntegrityError:
                continue
        raise IntegrityError("S1 passt weder im neuen noch im Altformat")

    def decode_s1(self, text: str, hint: Optional[int], after_mac: bool) -> Tuple[str, int]:
        """Rückgabe (Klartext, Format 3|2). Passt die S1-Struktur weder im neuen noch im Altformat, gibt es eine
           harte DecodeError-Meldung – nie einen „decodierten“ Zeichensalat."""
        # S2 mit stimmender Prüfsumme geöffnet: S1 hat sicher dieselbe Generation (nichts Altes zusätzlich ableiten)
        order = ({4: 3}.get(hint, hint),) if after_mac and hint in (2, 3, 4) else (3, 2)      # S1 selbst ist seit 3.0 gleich
        if len(text) > 4 * LANG_S1: resources.stage("s1", S1_SCHRITT, s1_dauer(len(text), False))
        for fmt in order:
            try:
                return self._s1_strict(text, fmt), fmt
            except IntegrityError:
                continue
        if after_mac:
            raise DecodeError(S1_KALENDER if hint == 4 else S1_MISMATCH_AFTER_MAC)
        raise DecodeError(S1_MISMATCH_MSG + (QWERTZ32_HINT if looks_like_qwertz32(text) else ""))


_S3_NAMES = {3: "S3 v3", 2: "S3 Altformat (2.1, S6 v2)", 1: "S3 Altformat (2.0, S6 v1)"}
_S2_NAMES = {4: "S2 v4", 3: "S2 v3", 2: "S2 Altformat (2.x, S5)"}
_S1_NAMES = {3: "S1 v3", 2: "S1 Altformat (2.x, S1–S4)"}


def sieht_nach_code(text: str) -> bool:
    """Tropfen-Geheimtext (S2/S3: QWERTZ32, lang) oder S1 (Symbol-Alphabet)?"""
    t = "".join(text.split())
    if len(t) >= 60 and re.fullmatch(r"[qwertzuiopasdfghjklyxcvbnm234567]+", t, re.I): return True
    return sum(1 for c in t if c in RESERVED_CHARS) >= max(3, len(t) // 3)


def decode_job(p: dict) -> dict:
    try:
        return _decode_job(p)
    finally:
        clear_secret_caches()


def guess_stage(raw: str) -> int:
    """Stufe fürs Entschlüsseln raten (ohne Auswahl in der Oberfläche): S2/S3-Texte bestehen nur aus QWERTZ32-Zeichen
       -> 2 (Stufe 3 erkennt das Entschlüsseln dann selbst), sonst 1. Bits werden erst in Text umgerechnet."""
    t = raw
    if looks_like_bits(raw):
        t = bits_as_text(clean_bits(raw)) or ""
        if not t: return 2
    return 1 if looks_like_s1_text(t) else 2


def _roh(text: str) -> tuple:
    """(Rohbytes, 3 | 2 | 0): Trägt der Text sicher das Kennzeichen von S3 (drei gleiche Salt-Kopien) oder S2 (in der Nonce)?"""
    if looks_like_bits(text): text = bits_as_text(clean_bits(text)) or ""
    if not text or looks_like_s1_text(text): return b"", 0
    try: raw = b32_qwertz_decode(text.lower(), strip_foreign=True)
    except ValueError: return b"", 0
    if s3_format(len(raw)) == 3 and s3_salt(raw)[1] <= S3_SALT_DIFF_MAX: return raw, 3
    return (raw, 2) if s2_neu(raw) else (raw, 0)


def treffer(text: str, bunde: list):
    """Der aus bunde [(Name, S1, S2, S3, Zusatz-Bytes), …], dessen Merkzeichen in dieser Nachricht steht (core/merkzeichen.py), oder None"""
    if len(text) > resources.MAX_INPUT_CHARS: return None
    raw, stufe = _roh(text)
    if stufe == 3: ab = 3 * S3_SALT_LEN; return merkzeichen.treffer(bunde, merkzeichen.S3, raw[ab:ab + _NPUBBYTES], s3_salt(raw)[0])
    return merkzeichen.treffer(bunde, merkzeichen.S2, raw[:_NPUBBYTES - 2]) if stufe == 2 else None


def unter_vielen(p: dict, bunde: list) -> dict:
    """decode_auto(p) mit dem passenden von bunde (der gerade gewählte steht vorn): dem, dessen Merkzeichen darin steht, sonst alle der Reihe nach. Ergebnis dazu
       „bund“: sein Name, None = der erste. Passt keiner, zählt die Fehlermeldung des ersten."""
    t, fehler = treffer(p["raw"], bunde), None; reihe = [t] if t else bunde
    for i, (name, m1, m2, m3, x) in enumerate(reihe):
        q, bund = dict(p, master1=m1, master2=m2, master3=m3, extra3=x), None if (t or reihe[i]) is bunde[0] else name
        try:
            if i == 0: return dict(decode_auto(q), bund=bund)
            with resources.teil(i / len(reihe), (i + 1) / len(reihe), _t(f"Schlüsselbund {i + 1} von {len(reihe)}")): return dict(decode_auto(q), bund=bund)
        except Verfallen: raise
        except DecodeError as e: fehler = fehler or e
    raise fehler


def decode_auto(p: dict) -> dict:
    """Entschlüsseln ohne Stufenwahl: zuerst die wahrscheinliche Stufe, passt sie nicht, die andere. Schlägt beides
       fehl, zählt die Fehlermeldung der wahrscheinlichen Stufe (sie nennt die eigentliche Ursache). Die Ableitung von
       Master S1 wird dabei nur einmal gerechnet. Trägt der Text das Kennzeichen von S3 oder S2, kann es kein S1-Text sein."""
    first = guess_stage(p["raw"])
    try:
        try:
            return _decode_job(dict(p, until=first, auto_stage=True))
        except Verfallen: raise                              # richtig geöffnet, nur nicht mehr gültig: Weitersuchen bringt nichts
        except DecodeError as e:
            err = e
        if first >= 2 and _roh(p["raw"])[1]: raise err
        try:
            return _decode_job(dict(p, until=1 if first >= 2 else 2, auto_stage=True))
        except DecodeError:
            raise err from None
    finally:
        clear_secret_caches()


def _bfsk_poor(rep) -> bool:
    """BFSK-Messung fehlgeschlagen oder kaum lesbar (Töne zu nah für die Bitrate, niedrige Qualität)?"""
    return rep is None or rep["f_hi"] - rep["f_lo"] < rep["bps"] or rep["quality"] < 0.6


def _audio_hint(p: dict) -> str:
    """Zusatzhinweis, wenn die Ursache sehr wahrscheinlich das Audio selbst ist (Töne zu nah für die Bitrate,
       oder ohne numpy: vermutlich eine OFDM-WAV)."""
    rep_ = p.get("wav_report")
    if not p.get("wav_cands"): return ""
    hint = ""
    if rep_ and _bfsk_poor(rep_):
        hint = "\n" + N_(f"Hinweis: Das Audio ist kaum lesbar (Qualität {rep_['quality']:.2f}, gemessene Töne "
                          f"{rep_['f_lo']:.0f}/{rep_['f_hi']:.0f} Hz bei {rep_['bps']:.0f} bps). Die beiden Töne müssen "
                          "mindestens so weit auseinanderliegen wie die Bitrate – neu verschlüsseln mit kleinerer Bitrate oder "
                          "weiter auseinanderliegenden Tönen (z. B. bps 1000, f0 750, f1 2500).")
    if not deps.HAS_NP and (_bfsk_poor(rep_) or (rep_ or {}).get("ofdm_like")):
        hint += "\n" + N_(f"Falls die WAV mit dem OFDM-Funkmodem erstellt wurde: {NUMPY_HINT}")
    return hint


def _decode_job(p: dict) -> dict:
    raw = p["raw"]
    if len(raw) > resources.MAX_INPUT_CHARS: raise ValueError("Eingabe zu groß (über 16 Mio. Zeichen).")
    if not raw.strip(): raise ValueError("Eingabe ist leer.")
    u = p["until"]; check_libs(u)
    in_fmt = p.get("in_fmt", "auto")
    if in_fmt == "bin" and not looks_like_bits(raw):
        raise ValueError("Eingabe-Format „Binär“: nur 0/1 und Leerraum erlaubt (mind. 8 Bits).")
    is_bits = in_fmt == "bin" or (in_fmt == "auto" and looks_like_bits(raw))
    cal_day(p["cal_active"], p["cal_ts"])                        # Kalenderfehler sofort melden
    ctx = DecodeContext(p)
    cands = (p.get("wav_cands") or [("Eingabe", clean_bits(raw), None)]) if is_bits else None
    res = {"bits": clean_bits(raw) if is_bits else None, "info": "", "unterschrift": None, "angaben": {}}
    path = []; how = ""

    if u >= 2:
        # Stufe 2 oder 3 ist eine Eigenschaft der Daten: beide werden erkannt, egal welche gewählt ist.
        # Passt die Länge zu S3, wird zuerst S3 versucht (MAC entscheidet), sonst bzw. danach S2.
        def attempt(data, auto=True):
            s_ = data.decode("latin1") if isinstance(data, (bytes, bytearray)) else data
            roh_ = b32_qwertz_decode(s_.lower(), strip_foreign=True)
            err3, inner, fmt, s2_fehler = None, None, s3_format(len(roh_)), None
            if fmt in (1, 2) and s2_neu(roh_):              # (27.12.) Die Länge passt zufällig zum Altformat, das Kennzeichen sagt aber S2:
                try: return None, ctx.open_s2(data)         # gleich S2 öffnen, statt erst die langsamen alten Schlüssel zu rechnen
                except DecodeError as e: s2_fehler = e
            if fmt is not None:
                try:
                    inner, f3 = ctx.open_s3(data, auto=auto)
                except DecodeError as e:
                    # (3.9.7, Grok C-31) drei gleiche Salt-Kopien = Kennzeichen des neuen S3 (Zufall läge bei ≈384
                    # abweichenden Bits): sicher S3 v3 – weder S2 noch das Altformat kommen in Frage
                    if fmt == 3 and s3_salt(roh_)[1] <= S3_SALT_DIFF_MAX: raise
                    if s2_fehler: raise s2_fehler from None
                    err3 = e
                if inner is not None:                       # S3-Prüfsumme stimmt: innen S2 derselben Generation
                    return f3, ctx.open_s2_raw(inner, nur=3 if f3 == 3 else 2)
            try:
                return None, ctx.open_s2(data)
            except DecodeError as e2:
                if err3 is not None: raise err3 from None   # Länge passte zu S3 -> dessen Ursache zählt
                if u == 3:
                    raise DecodeError(f"Weder S3 (die Länge passt zu keinem S3-Text) noch S2 ({e2})") from None
                raise
        try:
            if is_bits:
                (f3, (c1, f2)), how = auto_search(cands, attempt, min_frac=0.5, try_flips=p.get("auto_fix", True))
            else:
                try:
                    f3, (c1, f2) = attempt(raw, auto=False)
                except DecodeError as e:
                    raise DecodeError(str(e) + (S1_HINT if looks_like_s1_text(raw) else "")) from None
        except DecodeError as e:
            raise DecodeError(str(e) + _audio_hint(p)) from None
        if ctx.zusatz: path.append("Zusatz-Schichten" if ctx.zusatz == 1 else "neun Zusatz-Schichten")
        if f3 is not None: path.append(_S3_NAMES[f3])
        path.append(_S2_NAMES[f2])
        found = 3 if f3 is not None else 2
        if p.get("auto_stage"): path.insert(0, f"Stufe {found}")
        elif found != u: path.insert(0, f"Stufe {found} erkannt (gewählt war {u})")
        plain, f1 = ctx.decode_s1(c1, hint=f2, after_mac=True)
        offen = b""
        if f2 == 4 and ctx.angaben:
            offen, res["angaben"] = angaben.aus_nachricht(ctx.angaben, c1, kdf_root("S1", p["master1"]))
            angaben.pruefen(res["angaben"], ctx.nonce)
        if f2 == 4 and ctx.unterschrift:
            bind = signatur.bindung(ctx.root2(), s3_secret(p.get("master3", ""), p.get("extra3")) if f3 == 3 else None)
            res["unterschrift"] = signatur.aus_nachricht(ctx.unterschrift, c1, kdf_root("S1", p["master1"]), bind, offen)
        angaben.geoeffnet(res["angaben"], ctx.nonce)              # erst abhaken, wenn alles gestimmt hat
    else:
        if is_bits:
            text, how, _ok = pick_s1_text(cands, p["inv"], p["rev"], p.get("auto_fix", True), validate=ctx.validate_s1)
            try:
                plain, f1 = ctx.decode_s1(text, hint=None, after_mac=False)
            except DecodeError as e:
                raise DecodeError(str(e) + _audio_hint(p)) from None
        else:
            plain, f1 = ctx.decode_s1(raw, hint=None, after_mac=False)
        if p.get("auto_stage"): path.insert(0, "Stufe 1 (nur getarnt)")
    path.append(_S1_NAMES[f1])
    res["plain"] = plain
    res["zusatz"] = ctx.zusatz
    res["stufe"] = found if u >= 2 else 1                        # was wirklich darin steckte (für die Anzeige)
    res["info"] = " → ".join(path) + (f"; Bits: {how}" if how else "")
    res["legacy"] = any("Altformat" in x for x in path)
    return res
