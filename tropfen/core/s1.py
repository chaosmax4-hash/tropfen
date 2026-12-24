"""Krypto-Schicht: S1-Verschleierung (1a Lexikon, 1b Permutation, 1c Digraph/Kalender, 1d Feistel/Transposition/Maske)."""
import datetime, string
from typing import Optional
from tropfen import resources
from tropfen.core.primitives import KeyStream, _lp, _secret_cache, hkdf_sha512
from tropfen.errors import IntegrityError


TAKT = 4096                   # (3.9.7, Grok C-23) nach so vielen Schritten prüft jede Schleife, ob abgebrochen wurde


def _geprueft(folge):
    """Reicht folge durch und meldet alle TAKT Elemente resources.checkpoint(): „Abbrechen“ wirkt auch mitten in einem
       langen Text (16 Mio. Zeichen rechnen Minuten) innerhalb von Bruchteilen einer Sekunde."""
    for i, x in enumerate(folge):
        if not i % TAKT: resources.checkpoint()
        yield x


# =====================================================================================================
# 1a – Lexikon (gemeinsam für v3 und Altformat)
# =====================================================================================================
SHIFT = '⇧'
LOWER_MAP = {
    'a': '⚘', 'b': '⚱', 'c': '⚚', 'd': '⚗', 'e': '⚓', 'f': '⚿', 'g': '⚖', 'h': '⚛',
    'i': '✧', 'j': '✲', 'k': '⚑', 'l': '✶', 'm': '⚡', 'n': '✷', 'o': '⟁', 'p': '✺',
    'q': '✹', 'r': '✵', 's': '𓂀', 't': '◇', 'u': '✦', 'v': '⬤', 'w': '⬥', 'x': '⬣',
    'y': '◌', 'z': '◆'
}
EXTRA_MAP = {'ä': '🜁', 'ö': '🜄', 'ü': '🜆', 'ß': '𝔖'}
DIGIT_MAP = {'0': '⓿', '1': '①', '2': '②', '3': '③', '4': '④', '5': '⑤', '6': '⑥', '7': '⑦', '8': '⑧', '9': '⑨'}
ENCODE_LET = {**LOWER_MAP, **EXTRA_MAP}
DECODE_LET = {v: k for k, v in ENCODE_LET.items()}
DECODE_DIG = {v: k for k, v in DIGIT_MAP.items()}
LETTER_ALPHA = list(ENCODE_LET.values())
DIGIT_ALPHA = list(DIGIT_MAP.values())
QWERTZ = list("qwertzuiopasdfghjklyxcvbnm")
RESERVED_CHARS = frozenset(SHIFT) | frozenset(DECODE_LET) | frozenset(DECODE_DIG)
_ASCII_LETTERS = frozenset(string.ascii_letters)
_UPPER_SPECIAL = {'ß': 'ẞ'}          # 'ß'.upper() == 'SS' wäre nicht umkehrbar


def _upper1(c: str) -> str:
    return _UPPER_SPECIAL.get(c, c.upper())


def lex_encode(text: str) -> str:
    bad = sorted({ch for ch in text if ch in RESERVED_CHARS})
    if bad:
        raise ValueError(f"Der Text enthält reservierte Tropfen-Symbole, die beim Entschlüsseln nicht von "
                         f"verschlüsselten Zeichen unterscheidbar wären: {' '.join(bad)}")
    out = []
    for ch in _geprueft(text):
        lo = ch.lower()
        if lo in ENCODE_LET:
            if ch == lo:
                out.append(ENCODE_LET[lo])
            elif ch == _upper1(lo):
                out.append(SHIFT + ENCODE_LET[lo])
            else:                       # z. B. KELVIN SIGN 'K' -> 'k': nicht exakt umkehrbar, daher unverändert
                out.append(ch)
        elif ch in DIGIT_MAP:
            out.append(DIGIT_MAP[ch])
        else:
            out.append(ch)
    return "".join(out)


def lex_decode(code: str) -> str:
    out = []; i = 0; n = len(code); pruefen = 0
    while i < n:
        if i >= pruefen: resources.checkpoint(); pruefen = i + TAKT
        c = code[i]
        if c == SHIFT and i + 1 < n and code[i + 1] in DECODE_LET:
            out.append(_upper1(DECODE_LET[code[i + 1]])); i += 2; continue
        out.append(DECODE_LET.get(c) or DECODE_DIG.get(c) or c); i += 1
    return "".join(out)




# =====================================================================================================
# Gemeinsame Bausteine: Kalender, Integritätsfehler, Buchstabenpaare
# =====================================================================================================
_DATE_FMTS = ["%Y-%m-%d", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S",
              "%d.%m.%Y", "%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S"]


def parse_human_date(s: str) -> Optional[int]:
    """UTC-Timestamp; None bei leerem Text; ValueError bei ungültigem Text."""
    s = (s or "").strip()
    if not s: return None
    for f in _DATE_FMTS:
        try:
            dt = datetime.datetime.strptime(s, f)
            return int(dt.replace(tzinfo=datetime.timezone.utc).timestamp())
        except ValueError:
            pass
    raise ValueError(f"Datum nicht lesbar: {s!r}\nErlaubt: YYYY-MM-DD oder DD.MM.YYYY (optional HH:MM[:SS])")


def cal_day(active: bool, ts64: Optional[int]) -> int:
    """v3: fortlaufende Tagesnummer des Datums (inkl. Jahr) oder 0 = Kalender aus. Aktiv ohne Datum = Fehler."""
    if not active: return 0
    if ts64 is None:
        raise ValueError("Kalender ist aktiv, aber es ist kein Datum eingetragen.")
    # (3.9.7, Grok C-04) reine Rechnung statt datetime.fromtimestamp: das wirft unter Windows für Daten vor 1970
    # (OSError) – ein Text mit so einem Kalender ließ sich auf dem Handy schreiben, am PC aber nicht lesen.
    # Ergebnis für alle Daten, die schon gingen, unverändert (719163 = Tagesnummer des 1.1.1970).
    tag = _EPOCHE_TAG + int(ts64) // 86400
    if not 1 <= tag <= _LETZTER_TAG:
        raise ValueError("Kalender: Datum außerhalb von Jahr 1 bis 9999.")
    return tag


_EPOCHE_TAG = datetime.date(1970, 1, 1).toordinal()            # 719163
_LETZTER_TAG = datetime.date(9999, 12, 31).toordinal()


_LETTER_SYMS = frozenset(LETTER_ALPHA)


def split_letter_chunks(text: str):
    """Zerlegt in (ist_buchstabenfolge, segment); Buchstaben = nur ASCII a–z/A–Z."""
    buf = []; is_letters = None
    for ch in _geprueft(text):
        cur = ch in _ASCII_LETTERS
        if is_letters is None: is_letters = cur
        if cur == is_letters:
            buf.append(ch)
        else:
            yield is_letters, "".join(buf); buf = [ch]; is_letters = cur
    if buf: yield is_letters, "".join(buf)


def chunk_to_pairs(seg: str):
    """[(a, b|None, a_upper, b_upper)] – b None = einzelnes Restzeichen."""
    res = [(seg[i].lower(), seg[i + 1].lower(), seg[i].isupper(), seg[i + 1].isupper())
           for i in _geprueft(range(0, len(seg) - 1, 2))]
    if len(seg) % 2:
        res.append((seg[-1].lower(), None, seg[-1].isupper(), False))
    return res


def pairs_to_text(pairs) -> str:
    out = []
    for a, b, au, bu in _geprueft(pairs):
        out.append(a.upper() if au else a)
        if b is not None: out.append(b.upper() if bu else b)
    return "".join(out)


# =====================================================================================================
# S1 – Verschleierung, intern 1a → 1b → 1c → 1d (getrennte Schritte, gemeinsam „S1“)
# =====================================================================================================
S1_CONTEXT = b"Tropfen3/S1"
S1_FEISTEL_ROUNDS = 10            # 2.x: 8 Runden (+25 %)
S1_MIN_COLS, S1_MAX_COLS = 5, 12  # 2.x: 5..9 Spalten


class S1Keys:
    """Alle Tabellen/Schlüssel von S1 für (Wurzelschlüssel, Kalendertag). Jeder Teilschritt hat einen eigenen,
       per HKDF getrennten Schlüssel; Zufall kommt aus SHAKE256 (KeyStream), nicht aus Python-random."""
    def __init__(self, root: bytes, day: int):
        sub = lambda lab: hkdf_sha512(root, S1_CONTEXT, _lp(S1_CONTEXT, lab, str(day).encode()), 32)
        self.day = day
        # 1b – Permutation der Buchstaben- und Ziffernsymbole
        ks = KeyStream(sub(b"1b-perm"))
        L = LETTER_ALPHA[:]; ks.shuffle(L); D = DIGIT_ALPHA[:]; ks.shuffle(D)
        self.perm_enc = {**dict(zip(LETTER_ALPHA, L)), **dict(zip(DIGIT_ALPHA, D))}
        self.perm_dec = {v: k for k, v in self.perm_enc.items()}
        # 1c – Symbol -> Digraph aus (kalender-rotiertem) QWERTZ
        shift = day % 26
        self.alph = QWERTZ[shift:] + QWERTZ[:shift]
        self.L2I = {ch: i for i, ch in enumerate(self.alph)}
        digraphs = [a + b for a in self.alph for b in self.alph]
        KeyStream(sub(b"1c-digraph")).shuffle(digraphs)
        self.dig_enc = {sym: digraphs[i] for i, sym in enumerate(LETTER_ALPHA + DIGIT_ALPHA)}
        self.dig_dec = {v: k for k, v in self.dig_enc.items()}
        # 1d – Feistel-Rundenfunktionen (gleichverteilte Zufallsfunktionen Z26 -> Z26), Transposition, Maske
        kf = KeyStream(sub(b"1d-feistel"))
        self.F = tuple(tuple(kf.randbelow(26) for _ in range(26)) for _ in range(S1_FEISTEL_ROUNDS))
        self.k_trans = sub(b"1d-transpo")
        self.k_mask = sub(b"1d-mask")


@_secret_cache(maxsize=16)
def s1_keys(root: bytes, day: int) -> S1Keys:
    return S1Keys(root, day)


def _digraph_apply(code: str, enc: dict) -> str:
    out = []; i = 0; n = len(code); pruefen = 0
    while i < n:
        if i >= pruefen: resources.checkpoint(); pruefen = i + TAKT
        c = code[i]
        if c == SHIFT and i + 1 < n and code[i + 1] in _LETTER_SYMS:
            pair = enc[code[i + 1]]
            out.append(pair[0].upper() + pair[1]); i += 2; continue
        out.append(enc.get(c, c)); i += 1
    return "".join(out)


def _digraph_revert(text: str, dec: dict, strict: bool) -> str:
    out = []; i = 0; n = len(text); pruefen = 0
    while i < n:
        if i >= pruefen: resources.checkpoint(); pruefen = i + TAKT
        ch = text[i]
        if ch in _ASCII_LETTERS:
            if i + 1 < n and text[i + 1] in _ASCII_LETTERS:
                sym = dec.get((ch + text[i + 1]).lower())
                if sym is not None and not text[i + 1].isupper() and not (ch.isupper() and sym not in _LETTER_SYMS):
                    if ch.isupper(): out.append(SHIFT)
                    out.append(sym); i += 2; continue
            if strict:
                raise IntegrityError("1c: ungültiger Digraph")
        out.append(ch); i += 1
    return "".join(out)


def _transpo_layout(n: int, ks: KeyStream):
    cols = S1_MIN_COLS + ks.randbelow(S1_MAX_COLS - S1_MIN_COLS + 1)
    rows = (n + cols - 1) // cols
    full_cols = n % cols or cols
    perm = list(range(cols)); ks.shuffle(perm)
    heights = [rows if c < full_cols else rows - 1 for c in range(cols)]
    return cols, rows, full_cols, perm, heights


def _1d_apply(text: str, K: S1Keys) -> str:
    alph, L2I, F = K.alph, K.L2I, K.F
    out = []; ci = 0
    for is_letters, seg in split_letter_chunks(text):
        if not is_letters: out.append(seg); continue
        real = []; tail = []
        for a, b, au, bu in _geprueft(chunk_to_pairs(seg)):
            if b is None: tail.append((a, b, au, bu)); continue
            L, R = L2I[a], L2I[b]
            for Fr in F:                                         # Feistel über Z_26
                L, R = R, (L + Fr[R]) % 26
            real.append((alph[L], alph[R], au, bu))
        n = len(real)
        if n:                                                    # Spaltentransposition – pro Abschnitt eigener Schlüssel
            cols, rows, full_cols, perm, heights = _transpo_layout(n, KeyStream(K.k_trans, f"chunk={ci}|n={n}"))
            real = [real[r * cols + c] for c in perm for r in range(heights[c])]
        ks = KeyStream(K.k_mask, f"chunk={ci}")                  # Maske + Füllpaare – pro Abschnitt neu (2.x: wiederholt!)
        expanded = []
        for a, b, au, _bu in _geprueft(real):
            k = 3 if ks.randbelow(2) else 2
            mA = ks.randbelow(26); mB = ks.randbelow(26)
            expanded.append((alph[(L2I[a] + mA) % 26], alph[(L2I[b] + mB) % 26], au, k == 3))
            for _ in range(1, k):
                expanded.append((alph[ks.randbelow(26)], alph[ks.randbelow(26)], False, False))
        out.append(pairs_to_text(expanded + tail)); ci += 1
    return "".join(out)


def _1d_revert(text: str, K: S1Keys, strict: bool) -> str:
    alph, L2I, F = K.alph, K.L2I, K.F
    out = []; ci = 0
    for is_letters, seg in split_letter_chunks(text):
        if not is_letters: out.append(seg); continue
        pairs = chunk_to_pairs(seg)
        ks = KeyStream(K.k_mask, f"chunk={ci}")
        rec = []; tail = []; i = 0; pruefen = 0
        while i < len(pairs):
            if i >= pruefen: resources.checkpoint(); pruefen = i + TAKT
            a, b, au, bu = pairs[i]
            if b is None: tail.append(pairs[i]); i += 1; continue
            k_ks = 3 if ks.randbelow(2) else 2
            k = 3 if bu else 2
            mA = ks.randbelow(26); mB = ks.randbelow(26)
            rec.append((alph[(L2I[a] - mA) % 26], alph[(L2I[b] - mB) % 26], au, False))
            if strict:
                fill = pairs[i + 1:i + k]
                if k != k_ks or len(fill) != k - 1 or any(p[1] is None or p[2] or p[3] for p in fill):
                    raise IntegrityError("1d: Struktur passt nicht")
            for _ in range(1, k): ks.randbelow(26); ks.randbelow(26)
            i += k
        if strict and tail:
            raise IntegrityError("1d: unerwartetes Restzeichen")
        n = len(rec)
        if n:
            cols, rows, full_cols, perm, heights = _transpo_layout(n, KeyStream(K.k_trans, f"chunk={ci}|n={n}"))
            columns = [None] * cols; pos = 0
            for c in perm:
                columns[c] = rec[pos:pos + heights[c]]; pos += heights[c]
            rec = [columns[c][r] for r in range(rows) for c in range(cols if r < rows - 1 else full_cols)]
        final = []
        for a, b, au, bu in _geprueft(rec):
            L, R = L2I[a], L2I[b]
            for Fr in reversed(F):
                L, R = (R - Fr[L]) % 26, L
            final.append((alph[L], alph[R], au, False))
        out.append(pairs_to_text(final + tail)); ci += 1
    return "".join(out)


def s1_encode(text: str, K: S1Keys) -> str:
    c = lex_encode(text)                                            # 1a
    c = "".join(K.perm_enc.get(ch, ch) for ch in _geprueft(c))     # 1b
    c = _digraph_apply(c, K.dig_enc)                               # 1c
    return _1d_apply(c, K)                                         # 1d


def s1_decode(code: str, K: S1Keys, *, strict: bool = False) -> str:
    """strict=True: jede deterministische Eigenschaft wird geprüft -> IntegrityError bei falschem Master/Datum."""
    c = _1d_revert(code, K, strict)
    c = _digraph_revert(c, K.dig_dec, strict)
    c = "".join(K.perm_dec.get(ch, ch) for ch in _geprueft(c))
    return lex_decode(c)
