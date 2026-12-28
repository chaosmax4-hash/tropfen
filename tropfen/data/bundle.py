"""Daten-Schicht: Schlüsselbund (JSON, BFSK-WAV, OFDM-WAV)."""
import collections, datetime, hashlib, json, math, os, threading, zlib
from typing import Optional, Tuple
from tropfen import deps
from tropfen.deps import NUMPY_HINT, _need_numpy, np
from tropfen.audio.autofix import _COMBOS, _transform_bits
from tropfen.audio.bfsk import binary_to_wav, check_audio_params, wav_load
from tropfen.audio.bits import bits_to_bytes, clean_bits
from tropfen.audio.ofdm import (OFDM_MOD_NAMES, OFDM_PROFILE_DEFS, OFDM_RATE_NAMES, PTYPE_BUNDLE, ofdm_info_text,
    ofdm_rx, ofdm_tx)
from tropfen.audio.wavio import read_wav_np, to_wav_bytes
from tropfen.core import merkzeichen
from tropfen.core.keys import EXTRA_PREFIX_HEX, parse_extra
from tropfen.core.primitives import _lp, nfkc, sha256
from tropfen.core.s1 import parse_human_date
from tropfen.core.s3 import _majority3
from tropfen.errors import OFDMError, OFDMNotFound
from tropfen import resources


# =====================================================================================================
# Schlüsselbund: alle Geheimnisse (+ Kalender, Audio) in EINER Datei – als .json (Text) oder .wav (Audio)
# =====================================================================================================
BUNDLE_FORMAT = "Tropfen-Schluesselbund"
BUNDLE_VERSION = 4                # 4: Master S3 + Zusatzschlüssel als Text;  3 (Tropfen 3.0): Passphrase + Hex
BUNDLE_WAV_MAGIC = b"TRSB"
BUNDLE_WAV_VERSION = 1
BUNDLE_WAV_COPIES = 3


def bundle_pruefwert(m1: str, m2: str, m3: str, extra: Optional[bytes]) -> str:
    """NUR INTERN (3.9.7, Prüfung E4): schneller Prüfwert der Geheimnisse (SHA-256, Formel wie seit 3.0). Erkennt
       Änderungen, steht als Feld „fingerabdruck“ in Schlüsselbund-Dateien (dort neben den Geheimnissen selbst – verrät
       also nichts zusätzlich) und prüft sie beim Laden. NIE anzeigen oder vorlesen: wer ihn kennt, könnte schwache
       Passwörter in Milliarden Versuchen pro Sekunde raten. Zum Vergleichen gibt es bundle_fingerprint()."""
    h = hashlib.sha256(b"Tropfen3/fingerprint|" + _lp(nfkc(m1), nfkc(m2), nfkc(m3), extra or b"")).hexdigest()
    return "-".join(h[i:i + 4].upper() for i in range(0, 16, 4))


_FP_CACHE: "collections.OrderedDict[str, str]" = collections.OrderedDict()
_FP_LOCK = threading.Lock()


def fingerprint_known(pruefwert: str) -> Optional[str]:
    """Schon berechneter Fingerabdruck zu diesem Prüfwert (sonst None) – sofort, ohne zu rechnen."""
    with _FP_LOCK:
        return _FP_CACHE.get(pruefwert)


def bundle_fingerprint(m1: str, m2: str, m3: str, extra: Optional[bytes]) -> str:
    """Fingerabdruck zum Vergleichen mit dem Gegenüber (vorlesen, Bildschirmfoto): (3.9.7, E4) aus der LANGSAMEN
       Ableitung (Argon2id + scrypt wie S1/S2 – derselbe Wert wie die Wurzel der Direktverbindung). Wer ihn hört, kann
       Passwörter damit nur so langsam raten wie gegen eine Nachricht. Dauert ≈ 0,5–2 s (die letzten 16 bleiben im
       Speicher): Oberflächen rechnen ihn im Hintergrund. Bis 3.9.6 war es ein schneller Hash – die Werte ändern sich."""
    pw = bundle_pruefwert(m1, m2, m3, extra)
    fp = fingerprint_known(pw)
    if fp: return fp
    from tropfen.core.linkkeys import fingerprint_text, link_root, root_fingerprint
    fp = fingerprint_text(root_fingerprint(link_root(m1, m2, m3, extra, use_cache=False)))
    with _FP_LOCK:
        _FP_CACHE[pw] = fp
        while len(_FP_CACHE) > 16: _FP_CACHE.popitem(last=False)
    return fp


def bundle_make(m1: str, m2: str, m3: str, extra_text: str, *, cal_active: Optional[bool] = None,
                cal_date: str = "", audio: Optional[dict] = None) -> dict:
    """cal_active=None bzw. audio=None: Kalender bzw. Audio werden NICHT gespeichert (beim Laden bleibt die
       aktuelle Einstellung stehen)."""
    if cal_active and not (cal_date or "").strip():                       # (Grok C-30) gar nicht erst so speichern
        raise ValueError(KAL_OHNE_DATUM)
    ex = parse_extra(extra_text); merk = merkzeichen.fuer(m1, m2, m3, ex)          # (3.9.7) reist mit, damit die andere Seite ihn sofort erkennt
    return {
        "format": BUNDLE_FORMAT, "version": BUNDLE_VERSION, **({"merkzeichen": merk.hex()} if merk else {}),
        "erstellt": datetime.datetime.now().replace(microsecond=0).isoformat(),
        "s1_master": m1, "s2_master": m2, "s3_master": m3, "s3_zusatzschluessel": extra_text or "",
        "kalender": None if cal_active is None else {"aktiv": bool(cal_active), "datum": cal_date or ""},
        "audio": audio,
        "fingerabdruck": bundle_pruefwert(m1, m2, m3, ex),   # Feldname seit 3.0 (E4: nur Prüfwert)
    }


KAL_OHNE_DATUM = ("Schlüsselbund: Kalender ist aktiv, aber ohne Datum – bitte ein Datum eintragen oder den Kalender "
                  "ausschalten.")


def _bundle_checksum(d: dict) -> str:
    body = {k: v for k, v in d.items() if k != "pruefsumme"}
    canon = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(b"Tropfen3/bundle|" + canon).hexdigest()[:16]


def bundle_to_json(d: dict) -> str:
    out = dict(d); out["pruefsumme"] = _bundle_checksum(d)
    return json.dumps(out, ensure_ascii=False, indent=2) + "\n"


def _bundle_text(obj: dict, key: str, allow_null: bool = False) -> str:
    """Pflichtfeld: muss vorhanden und Text sein (leerer Text ist erlaubt). Ein fehlendes Feld würde sonst still
       einen Master durch „“ ersetzen – dann wären alle damit verschlüsselten Nachrichten scheinbar verloren."""
    if key not in obj:
        raise ValueError(f"Schlüsselbund unvollständig: Feld „{key}“ fehlt. Es wurde nichts übernommen.")
    v = obj[key]
    if v is None and allow_null: return ""
    if not isinstance(v, str):
        raise ValueError(f"Schlüsselbund: Feld „{key}“ muss Text sein. Es wurde nichts übernommen.")
    return v


def _halbes_zeichen(obj) -> Optional[str]:
    """Erstes einzelnes Ersatzzeichen (Surrogat, U+D800–U+DFFF) irgendwo im geladenen JSON (Schlüssel und Werte) als
       „D800“ – oder None. (json.loads setzt gültige Paare „\\ud83d\\ude00“ schon zu einem Zeichen zusammen.)"""
    stapel = [obj]
    while stapel:
        x = stapel.pop()
        if isinstance(x, str):
            for c in x:
                if 0xD800 <= ord(c) <= 0xDFFF: return f"{ord(c):04X}"
        elif isinstance(x, dict):
            stapel.extend(x.keys()); stapel.extend(x.values())
        elif isinstance(x, list):
            stapel.extend(x)
    return None


def bundle_parse(obj) -> Tuple[dict, Optional[str]]:
    """Prüft und normalisiert einen geladenen Schlüsselbund (Version 3 aus Tropfen 3.0 oder 4).
       Rückgabe (Bund, Warnung|None); Bund-Felder: s1_master, s2_master, s3_master, extra_text, extra, …"""
    if not isinstance(obj, dict) or obj.get("format") != BUNDLE_FORMAT:
        raise ValueError("Das ist kein Tropfen-Schlüsselbund (Feld „format“ fehlt oder ist falsch).")
    u = _halbes_zeichen(obj)
    if u:                                              # (3.9.7) Tropfen schreibt so etwas nie – Python stürzte sonst ab,
        raise ValueError(f"Schlüsselbund: ungültiges Zeichen (ein einzelnes Ersatzzeichen U+{u}) – die Datei ist "   # JS
                         "beschädigt. Es wurde nichts übernommen.")                                # nähme still „�“
    ver = obj.get("version")
    if isinstance(ver, bool) or ver not in (3, 4):
        raise ValueError(f"Schlüsselbund-Version {ver!r} wird nicht unterstützt (3 oder 4).")
    d = {"s1_master": _bundle_text(obj, "s1_master"), "s2_master": _bundle_text(obj, "s2_master")}
    if ver == 3:                                       # Tropfen 3.0: „s3_passphrase“, Zusatzschlüssel als reines Hex
        d["s3_master"] = _bundle_text(obj, "s3_passphrase")
        ex = _bundle_text(obj, "s3_zusatzschluessel", allow_null=True)        # 3.0 schrieb null = keiner
        d["extra_text"] = EXTRA_PREFIX_HEX + ex if ex else ""
    else:
        d["s3_master"] = _bundle_text(obj, "s3_master")
        d["extra_text"] = _bundle_text(obj, "s3_zusatzschluessel")
    try:
        d["extra"] = parse_extra(d["extra_text"])
    except ValueError as e:
        raise ValueError(f"Schlüsselbund: {e}") from None
    cal = obj.get("kalender")
    d["calendar"] = None                                                   # None = nicht im Bund enthalten
    if cal is not None:
        if not (isinstance(cal, dict) and isinstance(cal.get("aktiv"), bool) and isinstance(cal.get("datum"), str)):
            raise ValueError("Schlüsselbund: „kalender“ muss {\"aktiv\": true/false, \"datum\": \"…\"} sein.")
        d["calendar"] = (cal["aktiv"], cal["datum"])
        if cal["aktiv"] and not cal["datum"].strip(): raise ValueError(KAL_OHNE_DATUM)   # (Grok C-30)
        if cal["datum"]: parse_human_date(cal["datum"])                    # früh melden, wenn unlesbar
    au = obj.get("audio")
    d["audio"] = None
    if au is not None:
        num = lambda v, kinds: isinstance(v, kinds) and not isinstance(v, bool)
        if not (isinstance(au, dict) and num(au.get("sr"), int) and num(au.get("bps"), int)
                and num(au.get("f0"), (int, float)) and num(au.get("f1"), (int, float))):
            raise ValueError("Schlüsselbund: „audio“ braucht ganze Zahlen sr/bps und Zahlen f0/f1.")
        d["audio"] = {"sr": au["sr"], "bps": au["bps"], "f0": float(au["f0"]), "f1": float(au["f1"])}
        try:
            check_audio_params(**d["audio"])
        except ValueError as e:
            raise ValueError(f"Schlüsselbund: Audio-Angaben ungültig ({e}).") from None
        meth = au.get("verfahren", "bfsk")                     # ab 3.3 (ältere Versionen ignorieren diese Felder)
        if meth not in ("bfsk", "ofdm"):
            raise ValueError("Schlüsselbund: „audio.verfahren“ muss \"bfsk\" oder \"ofdm\" sein.")
        d["audio"]["verfahren"] = meth
        d["audio"]["ofdm"] = _bundle_ofdm(au["ofdm"]) if au.get("ofdm") is not None else None
    warns = []
    if "pruefsumme" in obj and obj["pruefsumme"] != _bundle_checksum(obj):
        warns.append("Prüfsumme des Schlüsselbunds passt nicht – die Datei wurde verändert (von Hand?) oder ist beschädigt.")
    pw = bundle_pruefwert(d["s1_master"], d["s2_master"], d["s3_master"], d["extra"])
    if obj.get("fingerabdruck") and obj["fingerabdruck"] != pw:          # (Werte selbst nicht zeigen – E4)
        warns.append("Der gespeicherte Prüfwert passt nicht zu den Geheimnissen in der Datei – sie wurde verändert (von "
                     "Hand?) oder ist beschädigt.")
    d["pruefwert"] = pw; merkzeichen.lernen(d["s1_master"], d["s2_master"], d["s3_master"], d["extra"], obj.get("merkzeichen"))
    return d, ("\n".join(warns) or None)            # je Satz eine Zeile: so übersetzt die Sprachdatei beide


def _bundle_ofdm(o) -> dict:
    """OFDM-Einstellungen aus dem Schlüsselbund (lesbare Namen) -> intern {pid, b, ri, level_db, lead_s}."""
    err = ValueError("Schlüsselbund: „audio.ofdm“ braucht profil (0–2), modulation (BPSK, QPSK, 16-QAM, 64-QAM, 256-QAM, 1024-QAM), "
                     "coderate (1/3, 1/2, 2/3, 3/4, 5/6), pegel_db (−40 … 0) und vorlauf_s (0 … 10).")
    if not isinstance(o, dict): raise err
    names = {v: k for k, v in OFDM_MOD_NAMES.items()}
    pid, mod, rate, lvl, lead = (o.get(k) for k in ("profil", "modulation", "coderate", "pegel_db", "vorlauf_s"))
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    if not (isinstance(pid, int) and not isinstance(pid, bool) and pid in OFDM_PROFILE_DEFS
            and isinstance(mod, str) and mod in names and isinstance(rate, str) and rate in OFDM_RATE_NAMES
            and num(lvl) and -40 <= lvl <= 0 and num(lead) and 0 <= lead <= 10):
        raise err
    out = {"pid": pid, "b": names[mod], "ri": OFDM_RATE_NAMES.index(rate), "level_db": float(lvl), "lead_s": float(lead)}
    if o.get("spitze") in ("leistung", "sauber"): out["spitze"] = o["spitze"]          # ab 3.4 (optional)
    return out


def bundle_audio_json(sr: int, bps: int, f0: float, f1: float, method: str, o: Optional[dict]) -> dict:
    """Audio-Teil des Schlüsselbunds (lesbar). 3.1/3.2 lesen davon nur sr/bps/f0/f1 und ignorieren den Rest."""
    a = {"sr": sr, "bps": bps, "f0": f0, "f1": f1, "verfahren": method}
    if o is not None:
        a["ofdm"] = {"profil": o["pid"], "modulation": OFDM_MOD_NAMES[o["b"]], "coderate": OFDM_RATE_NAMES[o["ri"]],
                     "pegel_db": o["level_db"], "vorlauf_s": o["lead_s"]}
        if o.get("spitze") in ("leistung", "sauber"): a["ofdm"]["spitze"] = o["spitze"]
    return a


def bundle_from_json_text(text: str) -> Tuple[dict, Optional[str]]:
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Schlüsselbund ist kein gültiges JSON (Zeile {e.lineno}, Spalte {e.colno}).") from None
    except RecursionError:                             # tausende [[[[ … – Python gäbe sonst keinen ValueError
        raise ValueError("Schlüsselbund ist kein gültiges JSON (zu tief verschachtelt).") from None
    return bundle_parse(obj)


def _bundle_frame(d: dict) -> bytes:
    payload = zlib.compress(bundle_to_json(d).encode("utf-8"), 9)
    if len(payload) > 0xFFFF: raise ValueError("Schlüsselbund zu groß für Audio.")
    head = BUNDLE_WAV_MAGIC + bytes([BUNDLE_WAV_VERSION]) + len(payload).to_bytes(2, "big")
    return head + payload + sha256(head + payload)[:8]


def bundle_wav_bits(d: dict) -> str:
    """Rahmen = MAGIC | Version | Länge | zlib(JSON) | SHA-256[0:8], dreimal hintereinander (Mehrheitsentscheid)."""
    return "".join(f"{b:08b}" for b in _bundle_frame(d) * BUNDLE_WAV_COPIES)


def bundle_to_wav(d: dict, sr: int, bps: int, f0: float, f1: float) -> bytes:
    return binary_to_wav(bundle_wav_bits(d), sr, bps, f0, f1)


def _bundle_check_frame(fr: bytes) -> Optional[bytes]:
    if len(fr) < 15 or fr[:4] != BUNDLE_WAV_MAGIC or fr[4] != BUNDLE_WAV_VERSION: return None
    n = int.from_bytes(fr[5:7], "big")
    if len(fr) != 7 + n + 8 or sha256(fr[:7 + n])[:8] != fr[7 + n:]: return None
    return fr[7:7 + n]


def _bundle_scan(by: bytes):
    """Liefert NACHEINANDER alle Rahmen mit gültiger Prüfsumme (ohne Doppelte): über jede MAGIC-Stelle die drei
       Kopien per Mehrheit vereint oder einzeln, zusätzlich ohne MAGIC über die Drittelung der Gesamtlänge.
       Der Aufrufer prüft jeden einzeln – ein kaputter (oder absichtlich gebauter) Rahmen blockiert keinen guten."""
    seen = set()

    def emit(fr):
        p = _bundle_check_frame(fr)
        if p is not None and p not in seen:
            seen.add(p); return p
        return None
    starts = []
    i = by.find(BUNDLE_WAV_MAGIC)
    while i != -1 and len(starts) < 64:
        starts.append(i); i = by.find(BUNDLE_WAV_MAGIC, i + 1)
    for pos in starts:
        if pos + 7 > len(by): continue
        F = 7 + int.from_bytes(by[pos + 5:pos + 7], "big") + 8
        copies = [by[pos + k * F: pos + (k + 1) * F] for k in range(-2, 3)
                  if pos + k * F >= 0 and pos + (k + 1) * F <= len(by)]
        for fr in [_majority3(*copies[j:j + 3]) for j in range(len(copies) - 2)] + copies:
            p = emit(fr)
            if p is not None: yield p
    L = len(by) // BUNDLE_WAV_COPIES
    for start in range(0, min(9, len(by) - 3 * L + 1)):
        for LL in (L, L - 1):
            if LL < 15: continue
            p = emit(_majority3(by[start:start + LL], by[start + LL:start + 2 * LL], by[start + 2 * LL:start + 3 * LL]))
            if p is not None: yield p


def bundle_from_bits(cands) -> Tuple[dict, Optional[str], str]:
    last = None
    for label, bits, _conf in cands:
        b = clean_bits(bits)
        for inv, rev in _COMBOS:
            for off in range(8):
                tb, _ = _transform_bits(b, None, inv, rev, off)
                for payload in _bundle_scan(bits_to_bytes(tb)):
                    try:                           # jeder Kandidat einzeln: ein kaputter blockiert keinen guten
                        z = zlib.decompressobj()
                        raw = z.decompress(payload, resources.MAX_BUNDLE_JSON)
                        if z.unconsumed_tail: raise ValueError("entpackt zu groß")
                        d, warn = bundle_from_json_text(raw.decode("utf-8"))
                    except (zlib.error, UnicodeDecodeError, ValueError) as e:
                        last = e; continue
                    return d, warn, f"{label}: invert={inv}, rückwärts={rev}, offset={off}"
    if last:                                       # zweiter Satz in eigener Zeile (Oberfläche übersetzt zeilenweise)
        raise ValueError(f"Im Audio wurde kein gültiger Schlüsselbund gefunden (alle Varianten und Mehrheitsentscheid "
                         f"geprüft).\nLetzter gefundener Rahmen war ungültig: {last}")
    raise ValueError("Im Audio wurde kein gültiger Schlüsselbund gefunden (alle Varianten und Mehrheitsentscheid geprüft).")


def bundle_to_ofdm_wav(d: dict, sr: int, o: dict) -> bytes:
    """Schlüsselbund als OFDM-WAV. Immer QPSK 1/2 (sehr robust – der Bund ist klein, das kostet nur Sekunden);
       Profil, Pegel und Vorlauf wie eingestellt. Selbsttest wie bei Nachrichten."""
    _need_numpy()
    payload = zlib.compress(bundle_to_json(d).encode("utf-8"), 9)
    x = ofdm_tx(payload, PTYPE_BUNDLE, o["pid"], 2, 0, fs_out=sr, lead_s=o["lead_s"], level_db=o["level_db"])
    wav = to_wav_bytes(x, sr)
    if ofdm_rx(np.frombuffer(wav, dtype="<i2", offset=44) / 32768.0, sr)["payload"] != payload:
        raise RuntimeError("Selbsttest OFDM (Schlüsselbund) fehlgeschlagen.")
    return wav


def bundle_from_ofdm_payload(payload: bytes) -> Tuple[dict, Optional[str]]:
    try:
        z = zlib.decompressobj()
        raw = z.decompress(payload, resources.MAX_BUNDLE_JSON)
        if z.unconsumed_tail or not z.eof: raise ValueError("entpackt zu groß oder unvollständig")
        text = raw.decode("utf-8")
    except (zlib.error, UnicodeDecodeError, ValueError) as e:
        raise ValueError(f"Schlüsselbund (OFDM): Inhalt ungültig ({e}).") from None
    return bundle_from_json_text(text)


def bundle_load(path: str, bps: int, f0: float, f1: float) -> Tuple[dict, Optional[str], str]:
    """Lädt .json/.txt oder .wav (OFDM zuerst, wenn numpy da ist, sonst BFSK). Rückgabe (Bund, Warnung|None, Info)."""
    if path.lower().endswith(".wav"):
        if deps.HAS_NP:
            x, sr = read_wav_np(path)
            try:
                r = ofdm_rx(x, sr)
            except OFDMNotFound:
                r = None
            except OFDMError as e:
                raise ValueError(f"Schlüsselbund-WAV: {e}") from None
            if r is not None:
                if r["ptype"] != PTYPE_BUNDLE:
                    raise ValueError("Diese WAV enthält eine OFDM-Nachricht oder einen Kanaltest, keinen Schlüsselbund – "
                                     "bitte über „Laden… (Text/WAV)“ bzw. „Kanaltest auswerten…“ öffnen.")
                d, warn = bundle_from_ofdm_payload(r["payload"])
                return d, warn, f"Audio ({ofdm_info_text(r)})"
        try:
            cands, info, _rep = wav_load(path, True, bps, f0, f1)
            d, warn, how = bundle_from_bits(cands)
        except ValueError as e:
            if not deps.HAS_NP:
                raise ValueError(f"{e} – Falls die WAV mit dem OFDM-Funkmodem erstellt wurde: {NUMPY_HINT}") from None
            raise
        return d, warn, f"Audio ({info}; {how})"
    if os.path.getsize(path) > resources.MAX_BUNDLE_BYTES:
        raise ValueError("Das ist kein Schlüsselbund (Datei viel zu groß).")
    if path.lower().endswith(".trpk"):                     # (3.9.7) von diesem Gerät verschlüsselt abgelegt (data/tresor.py)
        from tropfen.data import tresor
        o = os.path.dirname(os.path.abspath(path)); auto = os.path.basename(path).startswith("schluesselbund_auto")
        roh = tresor.lesen(path, "auto" if auto else "bund", o if auto else os.path.dirname(o))
        d, warn = bundle_from_json_text(roh.decode("utf-8-sig"))
        return d, warn, "Text (JSON)"
    with open(path, "r", encoding="utf-8-sig") as f:
        d, warn = bundle_from_json_text(f.read())
    return d, warn, "Text (JSON)"
