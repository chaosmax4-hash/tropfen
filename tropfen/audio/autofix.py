"""Übertragungs-Schicht: Auto-Suche über Bit-Varianten und Bitfehler-Korrektur (für Bits/BFSK)."""
import itertools, time
from tropfen import resources
from typing import Callable
from tropfen.audio.bits import apply_bit_ops, bits_to_bytes, clean_bits
from tropfen.core.codec import QWERTZ32_ALPHABET
from tropfen.core.s1 import _ASCII_LETTERS
from tropfen.errors import DecodeError
from tropfen.i18n import N_


# =====================================================================================================
# Auto-Erkennung für Bits/Audio (gemeinsam für S2 und S3): Varianten, Offsets, Bitfehler-Korrektur
# =====================================================================================================
_ALPHA_BYTES = frozenset(QWERTZ32_ALPHABET.encode("ascii"))
_COMBOS = [(False, False), (True, False), (False, True), (True, True)]


def _transform_bits(bits: str, conf, inv: bool, rev: bool, off: int):
    b = apply_bit_ops(bits, inv, False)
    c = conf
    if rev:
        b = b[::-1]; c = c[::-1] if c is not None else None
    b = b[off:]; c = c[off:] if c is not None else None
    cut = len(b) - len(b) % 8
    return b[:cut], (c[:cut] if c is not None else None)


def _alpha_fraction(by: bytes) -> float:
    return (sum(1 for v in by if v in _ALPHA_BYTES) / len(by)) if by else 0.0


def _flip_candidates(by: bytes, tc, max_flips: int = 4, base: int = 24, limit: int = 80000):
    """Stufe 1 der Bitfehler-Korrektur, wahrscheinlichste Korrektur zuerst (kleinste Summe der Bit-Konfidenzen).
       • Jedes kaputte Byte (kein QWERTZ32-Zeichen) wird durch 1–2 Flips IN diesem Byte gültig gemacht.
       • Bis zur Grenze max_flips kommen Flips an den `base` unsichersten übrigen Bits dazu.
       • Nur Ergebnisse aus lauter gültigen Bytes werden geliefert (billige Vorprüfung vor der MAC-Prüfung).
       Die Kandidaten werden gezielt aufgebaut statt alle Kombinationen aus bis zu 56 Bits aufzuzählen und zu
       sortieren (das wären bei 4 kaputten Bytes über 367 000 Tupel)."""
    A = _ALPHA_BYTES
    bad = [i for i, v in enumerate(by) if v not in A]
    if len(bad) > max_flips: return
    mask = lambda j: 0x80 >> (j & 7)
    per_bad = []
    for bi in bad:
        js = range(bi * 8, bi * 8 + 8)
        opts = [(j,) for j in js if by[bi] ^ mask(j) in A]
        opts += [(a, b) for a, b in itertools.combinations(js, 2) if by[bi] ^ mask(a) ^ mask(b) in A]
        if not opts: return
        per_bad.append(opts)
    bad_set = set(bad)
    extras = sorted((j for j in range(len(by) * 8) if (j >> 3) not in bad_set), key=lambda j: tc[j])[:base]
    cands = []
    for fix in itertools.product(*per_bad):
        fixed = tuple(j for f in fix for j in f)
        room = max_flips - len(fixed)
        for k in range(0 if fixed else 1, max(room, -1) + 1):
            for ex in itertools.combinations(extras, k):
                cands.append((sum(tc[j] for j in fixed + ex), fixed + ex))
            if len(cands) >= limit: break
        if len(cands) >= limit: break
    cands.sort()
    for _score, combo in cands:
        out = bytearray(by)
        for j in combo: out[j >> 3] ^= mask(j)
        if all(out[j >> 3] in A for j in combo):
            yield len(combo), bytes(out)


def _flip_exhaustive(by: bytes, tc):
    """Stufe 2: Bitfehler, die ein Alphabet-Byte in ein ANDERES Alphabet-Byte verwandeln, sind strukturell
       unsichtbar. Hier: alle kaputten Bytes reparieren (je 1–2 Bit) + GENAU EIN beliebiges unsichtbares Bit
       (sortiert nach Konfidenz). Aufwand ~ (Optionen) × (Anzahl Bits) – nur MAC-Prüfungen, keine Schätzung."""
    bad = [i for i, v in enumerate(by) if v not in _ALPHA_BYTES]
    if len(bad) > 2: return
    masks1 = [1 << j for j in range(8)]
    masks2 = [a | b for a, b in itertools.combinations(masks1, 2)]
    per_bad = [[m for m in masks1 + masks2 if by[bi] ^ m in _ALPHA_BYTES] for bi in bad]
    bad_set = set(bad)
    silent = sorted((j for j in range(len(by) * 8)
                     if (j >> 3) not in bad_set and by[j >> 3] ^ (0x80 >> (j & 7)) in _ALPHA_BYTES),
                    key=lambda j: tc[j])
    for fix in itertools.product(*per_bad):
        base = bytearray(by)
        for bi, m in zip(bad, fix): base[bi] ^= m
        k0 = sum(bin(m).count("1") for m in fix)
        for j in silent:
            out = bytearray(base); out[j >> 3] ^= (0x80 >> (j & 7))
            yield k0 + 1, bytes(out)


def auto_search(cands, attempt: Callable[[bytes], object], *, min_frac: float = 0.5, try_flips: bool = True,
                max_seconds: float = 45.0):
    """Sucht den gültigen QWERTZ32-Text in Bit-Kandidaten: Kandidat × Invertieren × Rückwärts × 8 Offsets, danach
       Bitfehler-Korrektur (Stufe 1: sichtbare Fehler + Konfidenz, Stufe 2: zusätzlich ein unsichtbarer Fehler).
       attempt(bytes) liefert das Ergebnis oder wirft; die Prüfsumme (MAC) entscheidet, nicht eine Schätzung.
       Rückgabe (Ergebnis, Info). Scheitert alles: DecodeError mit der Ursache der plausibelsten Variante.
       Zeitlimit 45 s. Zwei oder mehr unsichtbare Bitfehler bleiben ohne Fehlerkorrektur-Code unbehebbar."""
    t_start = time.monotonic()
    deadline = t_start + max_seconds                     # gilt für die GANZE Suche (eine laufende Ableitung
    ranked = []; best_err = None                         # wird nicht unterbrochen, danach wird abgebrochen)

    def tick(what):                                      # Abbruch prüfen, Fortschritt nach verbrauchtem Zeitbudget
        resources.progress(min(0.99, (time.monotonic() - t_start) / max(max_seconds, 1e-3)), "Auto-Suche: " + what)
    resources.stage("search", "Auto-Suche: Varianten", 2.0)
    for label, bits, conf in cands:
        b = clean_bits(bits)
        for inv, rev in _COMBOS:
            for off in range(8):
                tb, tc = _transform_bits(b, conf, inv, rev, off)
                if len(tb) < 8 * 40: continue
                by = bits_to_bytes(tb)
                frac = _alpha_fraction(by)
                ranked.append((frac, label, inv, rev, off, by, tc if tc is not None else [1.0] * len(tb)))
                if frac < min_frac or time.monotonic() > deadline: continue
                tick(f"{label}, invert={inv}, rückwärts={rev}, offset={off}")
                try:
                    return attempt(by), f"{label}: invert={inv}, rückwärts={rev}, offset={off}"
                except (ValueError, UnicodeDecodeError) as e:        # CryptoError/DecodeError sind ValueErrors
                    if best_err is None or frac > best_err[0]: best_err = (frac, e)
    if try_flips:
        ranked.sort(key=lambda r: -r[0])
        top, seen_bytes = [], set()
        for r in ranked:                                   # gleiche Bytes aus verschiedenen Kandidaten nur einmal
            if r[0] < 0.6 or len(top) == 3: break
            if r[5] not in seen_bytes: seen_bytes.add(r[5]); top.append(r)
        for stage in (_flip_candidates, _flip_exhaustive):
            for frac, label, inv, rev, off, by, tc in top:
                if time.monotonic() > deadline: break
                for k, fixed in stage(by, tc):
                    if time.monotonic() > deadline: break
                    tick(f"Bitfehler-Korrektur ({label})")
                    try:
                        res = attempt(fixed)
                    except (ValueError, UnicodeDecodeError):
                        continue
                    return res, f"{label}: invert={inv}, rückwärts={rev}, offset={off}, {k} Bitfehler korrigiert"
    if not ranked:
        raise DecodeError("Zu wenige Bits für einen S2/S3-Text.")
    # jeder Satz in eigener Zeile: die Oberfläche übersetzt zeilenweise
    why = (N_(f"Ursache bei der plausibelsten Variante: {best_err[1]}") if best_err
           else N_("Keine Variante sah nach QWERTZ32-Text aus."))
    if time.monotonic() > deadline:
        raise DecodeError("Auto-Suche erfolglos (Bit-Varianten, Offsets und Fehlerkorrekturen geprüft, Zeitlimit erreicht)."
                          + "\n" + why)
    raise DecodeError("Auto-Suche erfolglos (Bit-Varianten, Offsets und Fehlerkorrekturen geprüft)." + "\n" + why)


def _s1_plausibility(by: bytes) -> float:
    try: t = by.decode("utf-8")
    except UnicodeDecodeError: return 0.0
    if not t: return 0.0
    letters = sum(1 for ch in t if ch in _ASCII_LETTERS)
    ok = sum(1 for ch in t if ch.isprintable() or ch in "\n\r\t")
    return 0.7*letters/len(t) + 0.3*ok/len(t)


def pick_s1_text(cands, man_inv: bool, man_rev: bool, auto: bool, validate=None):
    """Bei Stufe 1 gibt es keine Prüfsumme. Kandidaten werden nach Plausibilität sortiert; ist `validate`
       gegeben (strukturelle S1-Prüfung mit Master/Datum), gewinnt der plausibelste GÜLTIGE Kandidat.
       Rückgabe: (Text, Info, geprüft: bool)."""
    found = []
    order = [(man_inv, man_rev)] + [c for c in _COMBOS if c != (man_inv, man_rev)]
    for label, bits, conf in cands:
        b = clean_bits(bits)
        for ci, (inv, rev) in enumerate(order):
            if ci > 0 and not auto: break
            for off in (range(8) if auto else range(1)):
                tb, _ = _transform_bits(b, None, inv, rev, off)
                by = bits_to_bytes(tb)
                if not by: continue
                found.append((_s1_plausibility(by), ci == 0 and off == 0, by, f"{label}: invert={inv}, rückwärts={rev}, offset={off}"))
    if not found: raise ValueError("Zu wenige Bits.")
    found.sort(key=lambda f: (-f[0], not f[1]))
    if validate is not None:
        for sc, _m, by, info in found[:24]:
            if sc < 0.3: break
            try:
                t = by.decode("utf-8"); validate(t)
                return t, info, True
            except ValueError:
                continue
    sc, _m, by, info = found[0]
    return by.decode("utf-8", errors="replace"), info, False
