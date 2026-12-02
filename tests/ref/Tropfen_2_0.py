# -*- coding: utf-8 -*-
"""
Tropfen 2.0 — S1–S6 + Binär & WAV (BFSK)
- S1–S4: nur Master-Seed (intern werden S2/S3/S4-Long-Seeds erzeugt; NICHT angezeigt)
- S6 (optional): Hochsicherheit – eigene Passphrase (+Schlüsseldatei), Argon2id 256 MiB, XChaCha20-Poly1305, STRIKT
- WAV: automatische Anpassung (Töne, Bitrate, Takt, Tempo, Format) für Stufe 4/5
- S5: eigener Master-Seed -> langer S5-Seed (64 Zeichen pro Master-Zeichen; NICHT angezeigt)
- Seed-Pools: Deutsch, Russisch, Japanisch, Mandarin, Hebräisch, Hindi (Devanagari), Arabisch
- Argon2id-KDF (argon2-cffi), S5 XChaCha20-Poly1305 (PyNaCl)
- Audio Auto-Decode-Fix: testet invert/reverse + 8 Bit-Offsets
- Defaults (gewünscht): S1–S4 Master=A1B2C3D4, S5 Master=DULLUNGEN, Kalender AUS,
  Audio: f0=750, f1=2500, bps=1000, sr=48000

Korrekturen gegenüber der Vorversion:
- Kalender-Shift ist jetzt wirklich AUS, wenn er aus ist (S4 hat vorher heimlich das heutige
  Datum eingemischt -> Decodieren an einem anderen Tag ging nie).
- Aktiver Kalender: Datum wird geprüft (kein stilles Fallback auf "heute") und beim Encodieren
  ins Feld eingetragen, damit Decodieren dasselbe Datum nutzt.
- Seed-Ableitung nutzt einen deterministischen Hash-Strom statt Mersenne-Twister mit 63 Bit.
- Bit-Erkennung strikt (nur 0/1/Leerraum), Bit-Optionen wirken beim Encodieren nur auf die Ausgabe.
- Goertzel mit exakter Frequenz, WAV-Chunk-Padding, Argon2-Key-Cache (Auto-Decode nicht mehr 32x Argon2).
- NEU: WAV-Auto-Anpassung, MAC-gestützte Bitfehler-Korrektur, S6.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import datetime, hashlib, hmac, os, sys, random, math, cmath, struct, array, secrets, unicodedata, itertools
from functools import lru_cache
from typing import List, Optional

# ===== S5 (PyNaCl / XChaCha20-Poly1305) =====
_HAS_X = True
try:
    from nacl.bindings import (
        crypto_aead_xchacha20poly1305_ietf_encrypt as _xenc,
        crypto_aead_xchacha20poly1305_ietf_decrypt as _xdec,
        crypto_aead_xchacha20poly1305_ietf_KEYBYTES as _KEYBYTES,
        crypto_aead_xchacha20poly1305_ietf_NPUBBYTES as _NPUBBYTES,
    )
except Exception:
    _HAS_X = False

# ===== Argon2id (Seeds/KDF) =====
_HAS_ARGON2 = True
try:
    from argon2.low_level import hash_secret_raw, Type as Argon2Type
except Exception:
    _HAS_ARGON2 = False

@lru_cache(maxsize=64)
def kdf_argon2(secret: bytes, salt: bytes, length: int,
               time_cost: int = 2, memory_cost: int = 102400, parallelism: int = 8) -> bytes:
    if not _HAS_ARGON2:
        raise RuntimeError("Argon2id benötigt: pip install argon2-cffi")
    return hash_secret_raw(secret, salt,
                           time_cost=time_cost, memory_cost=memory_cost,
                           parallelism=parallelism, hash_len=length,
                           type=Argon2Type.ID)

def sha256(b: bytes) -> bytes: return hashlib.sha256(b).digest()
def sha_int(s: str) -> int: return int.from_bytes(sha256(s.encode("utf-8")), "big")

# ===== Seed-Pools (DE/JP/RU/中文/HE/HI/AR) =====
GERMAN_LOWER = "abcdefghijklmnopqrstuvwxyzäöüß"
GERMAN_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ"
HIRAGANA = "ぁあぃいぅうぇえぉおかがきぎくぐけげこごさざしじすずせぜそぞただちぢつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもゃやゅゆょよらりるれろわをん"
KATAKANA = "ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロワヲン"
RUS_LOWER   = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
RUS_UPPER   = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
MANDARIN_COMMON = ("的一是在不了有和人这中大为上个国我以要他时来用们生到作地于出就分"
                   "对成会可主年动同工也能下过子说产种面而方后多定行学法所民得经十三之进等部度家电力"
                   "里如水化高自二理起小物现实加量都两体制机当使点从业本去把性好应开它合还因由其些然前外天"
                   "政四日那社义事平形相全表间样与关各重新线内数正心反你明看原又么利比或但质气第向道命此变条"
                   "只没结解问意建月公无系军很情者最立代想已通并提直题党程展五果料象员革位入常文总次品式活设及管特件")
HEBREW = "אבגדהוזחטיכךלמםנןסעפףצץקרשת"
DEVANAGARI = "अआइईउऊऋएऐओऔकखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह"
ARABIC = "ابتثجحخدذرزسشصضطظعغفقكلمنهوي"

def _uniq(x: str) -> str:
    return "".join(dict.fromkeys(x))

POOL_DE  = GERMAN_LOWER + GERMAN_UPPER
POOL_JP  = HIRAGANA + KATAKANA
POOL_RU  = RUS_LOWER + RUS_UPPER
POOL_ZH  = _uniq(MANDARIN_COMMON)
POOL_HE  = HEBREW
POOL_HI  = DEVANAGARI
POOL_AR  = ARABIC

POOL_ALL_S14 = POOL_DE + POOL_JP + POOL_RU + POOL_ZH
POOL_ALL_S5  = POOL_DE + POOL_JP + POOL_RU + POOL_ZH + POOL_HE + POOL_HI + POOL_AR

def seed_blocks_s14(s: str) -> int: return max(1, len(s)//6)     # S1–S4: 256 je 6
def seed_len_s5(master_len: int) -> int: return max(1, master_len) * 64  # S5: 64 je 1

class _HashStream:
    """Deterministischer Zufallsstrom aus SHA-256(seed || zähler). Nutzt den vollen Argon2-Output."""
    def __init__(self, seed: bytes):
        self.seed = seed; self.ctr = 0; self.buf = b""
    def _bytes(self, n: int) -> bytes:
        while len(self.buf) < n:
            self.buf += hashlib.sha256(self.seed + self.ctr.to_bytes(8, "big")).digest()
            self.ctr += 1
        out, self.buf = self.buf[:n], self.buf[n:]
        return out
    def randbelow(self, n: int) -> int:
        # Rejection Sampling -> kein Modulo-Bias
        limit = (1 << 32) - ((1 << 32) % n)
        while True:
            v = int.from_bytes(self._bytes(4), "big")
            if v < limit: return v % n
    def shuffle(self, lst: list):
        for i in range(len(lst) - 1, 0, -1):
            j = self.randbelow(i + 1)
            lst[i], lst[j] = lst[j], lst[i]

def derive_long_seed_generic(master: str, label: str, length: int, pool_all: str,
                             guarantees: List[tuple]) -> str:
    rnd = _HashStream(kdf_argon2((label + "|" + master).encode("utf-8"), b"seed-rng", 64))
    def pick(pool, k):
        if k <= 0: return []
        return [pool[rnd.randbelow(len(pool))] for _ in range(k)]
    guaranteed = []
    for pool, k_each in guarantees:
        guaranteed += pick(pool, k_each)
    remain = max(0, length - len(guaranteed))
    rest = pick(pool_all, remain)
    full = guaranteed + rest
    rnd.shuffle(full)
    return "".join(full)

def derive_long_seed_s14(master: str, label: str) -> str:
    blocks = seed_blocks_s14(master)
    length = 256 * blocks
    g_each = 24 * blocks
    return derive_long_seed_generic(
        master, label, length, POOL_ALL_S14,
        guarantees=[(POOL_DE, g_each), (POOL_JP, g_each), (POOL_RU, g_each), (POOL_ZH, g_each)]
    )

def derive_long_seed_s5(master_s5: str, label: str) -> str:
    length = seed_len_s5(len(master_s5))
    k_each = max(1, length // 14)
    return derive_long_seed_generic(
        master_s5, label, length, POOL_ALL_S5,
        guarantees=[(POOL_DE, k_each), (POOL_JP, k_each), (POOL_RU, k_each),
                    (POOL_ZH, k_each), (POOL_HE, k_each), (POOL_HI, k_each), (POOL_AR, k_each)]
    )

# ===== QWERTZ32 =====
QWERTZ32_ALPHABET = "qwertzuiopasdfghjklyxcvbnm234567"
_MAP32_ENC = {i: QWERTZ32_ALPHABET[i] for i in range(32)}
_MAP32_DEC = {ch: i for i, ch in enumerate(QWERTZ32_ALPHABET)}

def b32_qwertz_encode(data: bytes) -> str:
    bits = "".join(f"{b:08b}" for b in data)
    out = []
    for i in range(0, len(bits), 5):
        out.append(_MAP32_ENC[int(bits[i:i+5].ljust(5,"0"), 2)])
    return "".join(out)

def b32_qwertz_decode(s: str, *, strip_foreign: bool=False) -> bytes:
    if strip_foreign:
        s = "".join(ch for ch in s if ch in _MAP32_DEC)
    bits = ""
    for ch in s:
        if ch.isspace():
            continue
        v = _MAP32_DEC.get(ch)
        if v is None:
            raise ValueError(f"Ungültiges QWERTZ32-Zeichen: {ch!r}")
        bits += f"{v:05b}"
    if len(bits) % 8 != 0:
        bits = bits[: len(bits) - (len(bits) % 8)]
    return bytes(int(bits[i:i+8], 2) for i in range(0, len(bits), 8))

# ===== S1 (Lexikon) =====
SHIFT = '⇧'
LOWER_MAP = {
    'a':'⚘','b':'⚱','c':'⚚','d':'⚗','e':'⚓','f':'⚿','g':'⚖','h':'⚛',
    'i':'✧','j':'✲','k':'⚑','l':'✶','m':'⚡','n':'✷','o':'⟁','p':'✺',
    'q':'✹','r':'✵','s':'𓂀','t':'◇','u':'✦','v':'⬤','w':'⬥','x':'⬣',
    'y':'◌','z':'◆'
}
EXTRA_MAP  = {'ä':'🜁','ö':'🜄','ü':'🜆','ß':'𝔖'}
DIGIT_MAP  = {'0':'⓿','1':'①','2':'②','3':'③','4':'④','5':'⑤','6':'⑥','7':'⑦','8':'⑧','9':'⑨'}
ENCODE_LET = {**LOWER_MAP, **EXTRA_MAP}
DECODE_LET = {v:k for k,v in ENCODE_LET.items()}
DECODE_DIG = {v:k for k,v in DIGIT_MAP.items()}

LETTER_ALPHA = list(ENCODE_LET.values())
DIGIT_ALPHA  = list(DIGIT_MAP.values())
QWERTZ = list("qwertzuiopasdfghjklyxcvbnm")

def s1_encode(text: str) -> str:
    out = []
    for ch in text:
        if ch.isalpha() and ch.lower() in ENCODE_LET:
            sym = ENCODE_LET[ch.lower()]
            out.append(SHIFT + sym if ch.isupper() else sym)
        elif ch in DIGIT_MAP:
            out.append(DIGIT_MAP[ch])
        else:
            out.append(ch)
    return "".join(out)

def s1_decode(code: str) -> str:
    i = 0; out = []
    while i < len(code):
        c = code[i]
        if c == SHIFT and i+1 < len(code):
            sym = code[i+1]; out.append(DECODE_LET.get(sym, sym).upper()); i += 2; continue
        if c in DECODE_LET: out.append(DECODE_LET[c]); i += 1; continue
        if c in DECODE_DIG: out.append(DECODE_DIG[c]); i += 1; continue
        out.append(c); i += 1
    return "".join(out)

# ===== S2 =====
def s2_tables(seed: str):
    rnd = random.Random(sha_int("S2|" + seed))
    L = LETTER_ALPHA[:]; rnd.shuffle(L)
    D = DIGIT_ALPHA[:];  rnd.shuffle(D)
    encL = {o:s for o,s in zip(LETTER_ALPHA, L)}
    decL = {v:k for k,v in encL.items()}
    encD = {o:s for o,s in zip(DIGIT_ALPHA, D)}
    decD = {v:k for k,v in encD.items()}
    return encL, decL, encD, decD

def s2_apply(code: str, seed: str) -> str:
    encL, _, encD, _ = s2_tables(seed)
    out = []; i = 0
    while i < len(code):
        c = code[i]
        if c == SHIFT: out.append(c); i += 1; continue
        if c in encL: out.append(encL[c]); i += 1; continue
        if c in encD: out.append(encD[c]); i += 1; continue
        out.append(c); i += 1
    return "".join(out)

def s2_revert(code: str, seed: str) -> str:
    _, decL, _, decD = s2_tables(seed)
    out = []; i = 0
    while i < len(code):
        c = code[i]
        if c == SHIFT: out.append(c); i += 1; continue
        if c in decL: out.append(decL[c]); i += 1; continue
        if c in decD: out.append(decD[c]); i += 1; continue
        out.append(c); i += 1
    return "".join(out)

# ===== S3 (QWERTZ-Digraph + Kalender) =====
_DATE_FMTS = ["%Y-%m-%d", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S",
              "%d.%m.%Y", "%d.%m.%Y %H:%M", "%d.%m.%Y %H:%M:%S"]

def parse_human_date(s: str) -> Optional[int]:
    """Gibt UTC-Timestamp zurück; None bei leerem Text; ValueError bei ungültigem Text."""
    s = (s or "").strip()
    if not s: return None
    for f in _DATE_FMTS:
        try:
            dt = datetime.datetime.strptime(s, f)
            return int(dt.replace(tzinfo=datetime.timezone.utc).timestamp())
        except ValueError:
            pass
    raise ValueError(f"Datum nicht lesbar: {s!r}\nErlaubt: YYYY-MM-DD oder DD.MM.YYYY (optional HH:MM[:SS])")

def cal_date(active: bool, ts64: Optional[int]) -> Optional[datetime.date]:
    """None = Kalender AUS. Sonst das gewählte Datum (leer -> heute)."""
    if not active: return None
    if ts64 is None: return datetime.date.today()
    return datetime.datetime.fromtimestamp(int(ts64), tz=datetime.timezone.utc).date()

def cal_doy(active: bool, ts64: Optional[int]) -> int:
    """Tag im Jahr (1..366) oder 0 wenn Kalender aus."""
    d = cal_date(active, ts64)
    return 0 if d is None else d.timetuple().tm_yday

def rotated_qwertz(active: bool, ts64: Optional[int]) -> List[str]:
    base = QWERTZ[:]
    shift = cal_doy(active, ts64) % 26   # aus -> 0 -> keine Rotation
    return base[shift:] + base[:shift]

def s3_tables(seed3: str, active: bool, ts64: Optional[int]):
    letters = rotated_qwertz(active, ts64)
    digraphs = [a+b for a in letters for b in letters]
    rnd = random.Random(sha_int("S3|" + seed3))
    rnd.shuffle(digraphs)
    sym_alpha = LETTER_ALPHA + DIGIT_ALPHA
    enc = {sym: digraphs[i] for i, sym in enumerate(sym_alpha)}  # FIX
    dec = {v:k for k, v in enc.items()}
    return enc, dec

def s3_apply(code: str, seed3: str, active: bool, ts64: Optional[int]) -> str:
    enc, _ = s3_tables(seed3, active, ts64)
    out = []; i = 0; shift_next = False
    while i < len(code):
        c = code[i]
        if c == SHIFT: shift_next = True; i += 1; continue
        if c in enc:
            pair = enc[c]
            if shift_next: pair = pair[0].upper() + pair[1]; shift_next = False
            out.append(pair); i += 1; continue
        out.append(c); i += 1
    return "".join(out)

def s3_revert(text: str, seed3: str, active: bool, ts64: Optional[int]) -> str:
    _, dec = s3_tables(seed3, active, ts64)
    out = []; i = 0
    while i < len(text):
        ch = text[i]
        if ch.lower() in QWERTZ:
            if i+1 >= len(text): out.append(ch); i += 1; continue
            pair = text[i:i+2]
            shift = pair[0].isupper()
            key = pair[0].lower() + pair[1].lower()
            if key in dec:
                sym = dec[key]
                if shift: out.append(SHIFT)
                out.append(sym)
                i += 2; continue
            out.append(ch); i += 1; continue
        else:
            out.append(ch); i += 1
    return "".join(out)

# ===== S4 (PRP + Transpo + Expansion/Mask) =====
def feistel_indices(active: bool, ts64: Optional[int]):
    alph = rotated_qwertz(active, ts64)
    L2I = {ch:i for i,ch in enumerate(alph)}
    I2L = {i:ch for i,ch in enumerate(alph)}
    return L2I, I2L

def f_round(r_idx: int, rnd_const: int) -> int:
    return sha256(f"{r_idx}|{rnd_const}".encode("utf-8"))[0] % 26

def split_letter_chunks(text: str):
    letters = set(QWERTZ)
    buf = []; is_letters = None
    for ch in text:
        cur = ch.lower() in letters
        if is_letters is None: is_letters = cur
        if cur == is_letters: buf.append(ch)
        else:
            yield (is_letters, "".join(buf)); buf = [ch]; is_letters = cur
    if buf: yield (is_letters, "".join(buf))

def chunk_to_pairs(seg: str):
    res = []; i = 0
    while i+1 <= len(seg)-1:
        a = seg[i]; b = seg[i+1]
        res.append({'a':a.lower(), 'b':b.lower(), 'shift':a.isupper(), 'b_upper': b.isupper()})
        i += 2
    if i < len(seg):
        res.append({'a':seg[i].lower(), 'b':None, 'shift':seg[i].isupper(), 'b_upper':False})
    return res

def pairs_to_text(pairs):
    out = []
    for p in pairs:
        if p['b'] is None:
            out.append(p['a'].upper() if p['shift'] else p['a'])
        else:
            a = p['a'].upper() if p['shift'] else p['a']
            b = p['b'].upper() if p.get('b_upper') else p['b']
            out.append(a+b)
    return "".join(out)

def s4_apply(text: str, seed4: str, active: bool, ts64: Optional[int]) -> str:
    if not text: return text
    seedA, seedB, seedC = ("A|"+seed4, "B|"+seed4, "C|"+seed4)
    L2I, I2L = feistel_indices(active, ts64)
    doy = cal_doy(active, ts64)   # 0 wenn Kalender AUS
    out_chunks = []
    for is_letters, seg in split_letter_chunks(text):
        if not is_letters: out_chunks.append(seg); continue
        pairs = chunk_to_pairs(seg)
        # PRP
        prp = []
        for p in pairs:
            if p['b'] is None: prp.append(p); continue
            A = L2I[p['a']]; B = L2I[p['b']]
            L, R = A, B
            for r in range(8):
                F = f_round(R, sha_int(f"S4A|{seedA}|{r}"))
                L, R = R, (L + F) % 26
            prp.append({'a': I2L[L], 'b': I2L[R], 'shift': p['shift'], 'b_upper': p['b_upper']})
        # Transpo
        real = [p for p in prp if p['b'] is not None]
        tail = [p for p in prp if p['b'] is None]
        n = len(real)
        if n > 0:
            rndB = random.Random(sha_int(f"S4B|{seedB}|n={n}|doy={doy}"))
            cols = 5 + rndB.randint(0,4)
            rows = (n + cols - 1) // cols
            full_cols = n % cols or cols
            perm = list(range(cols)); rndB.shuffle(perm)
            grid = [real[r*cols:(r+1)*cols] for r in range(rows)]
            out_real = []
            for c in perm:
                height = rows if c < full_cols else rows-1
                for r in range(height):
                    if c < len(grid[r]): out_real.append(grid[r][c])
            prp = out_real + tail
        # Expansion/Mask
        rndC = random.Random(sha_int(f"S4C|{seedC}|doy={doy}"))
        expanded = []
        for p in prp:
            if p['b'] is None: expanded.append(p); continue
            k = 3 if rndC.random() >= 0.5 else 2
            maskA = rndC.randrange(26); maskB = rndC.randrange(26)
            a0 = I2L[(L2I[p['a']] + maskA) % 26]
            b0 = I2L[(L2I[p['b']] + maskB) % 26]
            expanded.append({'a': a0, 'b': b0, 'shift': p['shift'], 'b_upper': (k==3)})
            for _ in range(1, k):
                expanded.append({'a': I2L[rndC.randrange(26)], 'b': I2L[rndC.randrange(26)], 'shift': False, 'b_upper': False})
        out_chunks.append(pairs_to_text(expanded))
    return "".join(out_chunks)

def s4_revert(text: str, seed4: str, active: bool, ts64: Optional[int]) -> str:
    if not text: return text
    seedA, seedB, seedC = ("A|"+seed4, "B|"+seed4, "C|"+seed4)
    L2I, I2L = feistel_indices(active, ts64)
    doy = cal_doy(active, ts64)   # 0 wenn Kalender AUS
    out_chunks = []
    for is_letters, seg in split_letter_chunks(text):
        if not is_letters: out_chunks.append(seg); continue
        pairs = chunk_to_pairs(seg)
        # Expansion invert
        rndC = random.Random(sha_int(f"S4C|{seedC}|doy={doy}"))
        rec = []; i = 0
        while i < len(pairs):
            p0 = pairs[i]
            if p0['b'] is None: rec.append(p0); i += 1; continue
            _ = rndC.random()
            k = 3 if p0.get('b_upper') else 2
            maskA = rndC.randrange(26); maskB = rndC.randrange(26)
            a_orig = I2L[(L2I[p0['a']] - maskA) % 26]
            b_orig = I2L[(L2I[p0['b']] - maskB) % 26]
            rec.append({'a': a_orig, 'b': b_orig, 'shift': p0['shift'], 'b_upper': False})
            for _ in range(1, k): _ = rndC.randrange(26); _ = rndC.randrange(26)
            i += k
        # Transpo invert
        real = [p for p in rec if p['b'] is not None]
        tail = [p for p in rec if p['b'] is None]
        n = len(real)
        if n > 0:
            rndB = random.Random(sha_int(f"S4B|{seedB}|n={n}|doy={doy}"))
            cols = 5 + rndB.randint(0,4)
            rows = (n + cols - 1) // cols
            full_cols = n % cols or cols
            perm = list(range(cols)); rndB.shuffle(perm)
            heights = [rows if c < full_cols else rows-1 for c in range(cols)]
            pos = 0; columns = [ [] for _ in range(cols) ]
            for c in perm:
                h = heights[c]; columns[c] = real[pos:pos+h]; pos += h
            restored = []
            for r in range(rows):
                width = cols if r < rows-1 else full_cols
                for c in range(width): restored.append(columns[c][r])
            rec = restored + tail
        # PRP invert
        final_pairs = []
        for p in rec:
            if p['b'] is None: final_pairs.append(p); continue
            L = L2I[p['a']]; R = L2I[p['b']]
            for r in reversed(range(8)):
                F = f_round(L, sha_int(f"S4A|{seedA}|{r}"))
                L, R = (R - F) % 26, L
            final_pairs.append({'a': I2L[L], 'b': I2L[R], 'shift': p['shift'], 'b_upper': False})
        out_chunks.append(pairs_to_text(final_pairs))
    return "".join(out_chunks)

# ===== S5 (XChaCha20-Poly1305) mit Padding =====
def derive_xchacha_key(long_seed5: str) -> bytes:
    return kdf_argon2(long_seed5.encode("utf-8"), b"xchacha-key-s5", _KEYBYTES)

def s5_pack_payload(plain_utf8: bytes) -> bytes:
    pad_len = max(8, min(64, os.urandom(1)[0] % 65))  # 8..64
    pad = os.urandom(pad_len)
    return bytes([1, pad_len]) + pad + plain_utf8

def s5_unpack_payload(p: bytes) -> bytes:
    if len(p) < 2: raise ValueError("S5-Payload zu kurz")
    ver = p[0]; pad_len = p[1]
    if ver != 1: raise ValueError("S5-Version unbekannt")
    if len(p) < 2 + pad_len: raise ValueError("S5-Padding fehlerhaft")
    return p[2+pad_len:]

def s5_encrypt_qwertz32(s4_text: str, long_seed5: str) -> str:
    if not _HAS_X: raise RuntimeError("XChaCha20 benötigt: pip install pynacl")
    key = derive_xchacha_key(long_seed5)
    nonce = os.urandom(_NPUBBYTES)
    msg = s5_pack_payload(s4_text[::-1].encode("utf-8"))
    ct  = _xenc(msg, b"", nonce, key)
    return b32_qwertz_encode(nonce + ct)

def s5_decrypt_qwertz32(qw32: str, long_seed5: str, *, strip_foreign: bool=True) -> str:
    if not _HAS_X: raise RuntimeError("XChaCha20 benötigt: pip install pynacl")
    raw = b32_qwertz_decode(qw32.lower(), strip_foreign=strip_foreign)
    if len(raw) <= _NPUBBYTES: raise ValueError("Ciphertext zu kurz.")
    nonce, ct = raw[:_NPUBBYTES], raw[_NPUBBYTES:]
    key = derive_xchacha_key(long_seed5)
    msg = _xdec(ct, b"", nonce, key)
    plain_utf8 = s5_unpack_payload(msg)
    return plain_utf8.decode("utf-8")[::-1]

# ===== Strikter QWERTZ32-Decoder (für S6: kein Filtern, kein Kleinschreiben, Padding-Bits müssen 0 sein) =====
def b32_qwertz_decode_strict(s: str) -> bytes:
    bits = []
    for ch in s:
        if ch.isspace():
            continue
        v = _MAP32_DEC.get(ch)
        if v is None:
            raise ValueError("ungültiges Zeichen")
        bits.append(f"{v:05b}")
    bits = "".join(bits)
    n = len(bits) // 8
    left = bits[n*8:]
    if len(left) >= 5 or "1" in left:
        raise ValueError("nicht kanonisch")
    return bytes(int(bits[i:i+8], 2) for i in range(0, n*8, 8))

# ===== S6 (Hochsicherheit, optional, STRIKT) =====
# Aufbau (alles hinter S5; S5-Ausgabe ist der Klartext von S6):
#   Geheimnis  = Passphrase (NFKC) [+ Schlüsseldatei-SHA-512]  -> SHA-512 (längenpräfigiert, domain-getrennt)
#   Argon2id   = (Geheimnis, ZUFALLS-Salt 16 B pro Nachricht; t=4, 256 MiB, p=4) -> 64 B
#   Schlüssel  = HMAC-SHA512(okm, Kontext|"enc") -> Verschlüsselung;  HMAC-SHA512(okm, Kontext|"commit") -> Key-Commitment
#   Klartext   = 0x06 | Länge(4 B) | S5-Bytes | Nullen bis Vielfaches von 256 B   (versteckt die Nachrichtenlänge)
#   Chiffre    = XChaCha20-Poly1305(Klartext, AAD = Kontext|Salt, Zufalls-Nonce 24 B)
#   Ausgabe    = QWERTZ32( Salt | Nonce | Commit(16 B) | Chiffre )   – keine Magic Bytes, kein Header
# Entschlüsseln: Commit prüfen -> AEAD prüfen -> Format prüfen. Jeder Fehler = EINE Meldung (kein Orakel).
S6_CONTEXT = b"Tropfen2.0/S6/v1"
S6_ARGON_T = 4            # Durchläufe
S6_ARGON_M = 262144       # KiB = 256 MiB
S6_ARGON_P = 4            # Lanes
S6_SALT_LEN = 16
S6_COMMIT_LEN = 16
S6_BUCKET = 256
S6_FAIL_MSG = ("S6: Entschlüsselung fehlgeschlagen.\n"
               "(Falsche Passphrase/Schlüsseldatei, veränderte oder beschädigte Daten, oder Bits/Audio nicht exakt wie beim "
               "Encodieren. Im Hochsicherheitsmodus gibt es bewusst keine Auto-Korrektur und keine genaueren Hinweise.)")

def s6_generate_passphrase(groups: int = 5, size: int = 5) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"   # 57 Zeichen, ohne I/O/l/0/1
    return "-".join("".join(secrets.choice(alphabet) for _ in range(size)) for _ in range(groups))

def s6_passphrase_bits(pw: str) -> float:
    """Grobe, eher OPTIMISTISCHE Schätzung (Menschen wählen nicht zufällig)."""
    if not pw: return 0.0
    pool = 0
    if any(c.islower() for c in pw): pool += 26
    if any(c.isupper() for c in pw): pool += 26
    if any(c.isdigit() for c in pw): pool += 10
    if any((not c.isalnum()) and ord(c) < 128 for c in pw): pool += 33
    if any(ord(c) >= 128 for c in pw): pool += 200
    eff = len(set(pw)) + 0.5 * (len(pw) - len(set(pw)))
    return eff * math.log2(max(pool, 2))

def s6_check_passphrase(pw: str, has_keyfile: bool, forbidden: List[str]) -> Optional[str]:
    p = unicodedata.normalize("NFKC", pw)
    for f in forbidden:
        if f and p == unicodedata.normalize("NFKC", f):
            return "S6: Die Passphrase darf nicht gleich einem Master S1–S5 sein."
    if has_keyfile:
        if len(p) < 8 or len(set(p)) < 5:
            return "S6: Mit Schlüsseldatei mindestens 8 Zeichen (mind. 5 verschiedene)."
        return None
    if len(p) < 16:
        return "S6: Passphrase zu kurz (mind. 16 Zeichen, oder zusätzlich eine Schlüsseldatei). „Zufällig erzeugen“ hilft."
    if len(set(p)) < 8:
        return "S6: Passphrase hat zu wenig verschiedene Zeichen (mind. 8)."
    if s6_passphrase_bits(p) < 80:
        return "S6: Passphrase zu schwach (Schätzung < 80 Bit). Länger/zufälliger wählen oder „Zufällig erzeugen“."
    return None

def s6_keyfile_digest(path: str) -> bytes:
    h = hashlib.sha512(); h.update(b"Tropfen2.0/S6/keyfile/v1"); size = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk: break
            size += len(chunk); h.update(chunk)
    if size < 32:
        raise ValueError("S6: Schlüsseldatei zu klein (mind. 32 Byte).")
    return h.digest()

def s6_make_keyfile(path: str) -> None:
    with open(path, "wb") as f:
        f.write(os.urandom(64))
    try: os.chmod(path, 0o600)
    except Exception: pass

def s6_composite_secret(passphrase: str, keyfile_digest: Optional[bytes]) -> bytes:
    pw = unicodedata.normalize("NFKC", passphrase).encode("utf-8")
    h = hashlib.sha512()
    h.update(b"Tropfen2.0/S6/composite/v1")
    h.update(len(pw).to_bytes(4, "big")); h.update(pw)
    if keyfile_digest: h.update(b"\x01"); h.update(keyfile_digest)
    else: h.update(b"\x00")
    return h.digest()

def _s6_kdf(secret: bytes, salt: bytes):
    if not _HAS_ARGON2:
        raise RuntimeError("Argon2id benötigt: pip install argon2-cffi")
    try:
        okm = hash_secret_raw(secret, salt, time_cost=S6_ARGON_T, memory_cost=S6_ARGON_M,
                              parallelism=S6_ARGON_P, hash_len=64, type=Argon2Type.ID)
    except Exception:
        raise RuntimeError("S6: Argon2id (256 MiB) konnte nicht ausgeführt werden – zu wenig Arbeitsspeicher?") from None
    k_enc = hmac.new(okm, S6_CONTEXT + b"/enc", hashlib.sha512).digest()[:32]
    k_com = hmac.new(okm, S6_CONTEXT + b"/commit", hashlib.sha512).digest()
    return k_enc, k_com

def s6_encrypt(s5_text: str, secret: bytes) -> str:
    if not _HAS_X: raise RuntimeError("XChaCha20 benötigt: pip install pynacl")
    inner = b32_qwertz_decode_strict(s5_text)
    salt = os.urandom(S6_SALT_LEN); nonce = os.urandom(_NPUBBYTES)
    k_enc, k_com = _s6_kdf(secret, salt)
    body = bytes([6]) + len(inner).to_bytes(4, "big") + inner
    body += b"\x00" * ((-len(body)) % S6_BUCKET)
    ct = _xenc(body, S6_CONTEXT + salt, nonce, k_enc)
    commit = hmac.new(k_com, salt + nonce + ct, hashlib.sha256).digest()[:S6_COMMIT_LEN]
    return b32_qwertz_encode(salt + nonce + commit + ct)

def s6_decrypt(text: str, secret: bytes) -> str:
    if not _HAS_X: raise RuntimeError("XChaCha20 benötigt: pip install pynacl")
    try:
        raw = b32_qwertz_decode_strict(text)
        head = S6_SALT_LEN + _NPUBBYTES + S6_COMMIT_LEN
        if len(raw) < head + 16 + S6_BUCKET: raise ValueError
        salt = raw[:S6_SALT_LEN]; nonce = raw[S6_SALT_LEN:S6_SALT_LEN+_NPUBBYTES]
        commit = raw[S6_SALT_LEN+_NPUBBYTES:head]; ct = raw[head:]
    except Exception:
        raise ValueError(S6_FAIL_MSG) from None
    k_enc, k_com = _s6_kdf(secret, salt)          # RuntimeError (Speicher) darf durch – hängt nicht vom Geheimnis ab
    try:
        exp = hmac.new(k_com, salt + nonce + ct, hashlib.sha256).digest()[:S6_COMMIT_LEN]
        if not hmac.compare_digest(exp, commit): raise ValueError
        body = _xdec(ct, S6_CONTEXT + salt, nonce, k_enc)
        if len(body) % S6_BUCKET or body[0] != 6: raise ValueError
        n = int.from_bytes(body[1:5], "big")
        if 5 + n > len(body) or any(body[5+n:]): raise ValueError
        return b32_qwertz_encode(body[5:5+n])
    except Exception:
        raise ValueError(S6_FAIL_MSG) from None

# ===== Chain =====
def encode_chain(text: str, seed2: str, seed3: str, seed4: str,
                 cal_active=True, cal_ts64: Optional[int]=None,
                 until=5, long_seed5: Optional[str]=None, s6_secret: Optional[bytes]=None) -> str:
    c1 = s1_encode(text)
    c2 = s2_apply(c1, seed2)
    c3 = s3_apply(c2, seed3, cal_active, cal_ts64)
    c4 = s4_apply(c3, seed4, cal_active, cal_ts64)
    if until == 4: return c4
    if until not in (5, 6): raise ValueError("Bis Stufe muss 4, 5 oder 6 sein.")
    if long_seed5 is None: raise ValueError("S5-Seed fehlt.")
    c5 = s5_encrypt_qwertz32(c4, long_seed5)
    if until == 5: return c5
    if s6_secret is None: raise ValueError("S6-Geheimnis fehlt.")
    return s6_encrypt(c5, s6_secret)

def decode_chain(code: str, seed2: str, seed3: str, seed4: str,
                 cal_active=True, cal_ts64: Optional[int]=None,
                 until=5, long_seed5: Optional[str]=None, s6_secret: Optional[bytes]=None) -> str:
    if until == 6:
        if long_seed5 is None: raise ValueError("S5-Seed fehlt.")
        if s6_secret is None: raise ValueError("S6-Geheimnis fehlt.")
        c5 = s6_decrypt(code, s6_secret)
        try:
            c4 = s5_decrypt_qwertz32(c5, long_seed5, strip_foreign=False)
        except Exception:
            raise ValueError("S6 war korrekt, aber S5 passt nicht (Master S5 prüfen).") from None
    elif until == 5:
        if long_seed5 is None: raise ValueError("S5-Seed fehlt.")
        c4 = s5_decrypt_qwertz32(code, long_seed5, strip_foreign=True)
    elif until == 4:
        c4 = code
    else:
        raise ValueError("Bis Stufe muss 4, 5 oder 6 sein.")
    c3 = s4_revert(c4, seed4, cal_active, cal_ts64)
    c2 = s3_revert(c3, seed3, cal_active, cal_ts64)
    c1 = s2_revert(c2, seed2)
    return s1_decode(c1)

# ===== Binär & WAV =====
def looks_like_bits(s: str) -> bool:
    """Nur 0/1 und Leerraum, mindestens 8 Bits."""
    t = "".join(s.split())
    return len(t) >= 8 and all(ch in "01" for ch in t)
def clean_bits(s: str) -> str:
    return "".join(ch for ch in s if ch in "01")
def to_binary(text: str) -> str:
    return "".join(f"{b:08b}" for b in text.encode("utf-8"))
def bits_to_bytes(bits: str) -> bytes:
    b = clean_bits(bits)
    b = b[:len(b) - (len(b) % 8)]
    return bytes(int(b[i:i+8], 2) for i in range(0, len(b), 8))
def from_binary_ascii(bits: str) -> str:
    return bits_to_bytes(bits).decode("utf-8", errors="replace")
def bit_invert(bits: str) -> str:
    return "".join('1' if ch == '0' else '0' for ch in clean_bits(bits))
def apply_bit_ops(bits: str, inv: bool, rev: bool) -> str:
    out = clean_bits(bits)
    if inv: out = bit_invert(out)
    if rev: out = out[::-1]
    return out

_TC32 = "i" if array.array("i").itemsize == 4 else "l"

def binary_to_wav(bits: str, sr: int, bps: int, f0: float, f1: float) -> bytes:
    if sr <= 0 or bps <= 0: raise ValueError("sr und bps müssen > 0 sein.")
    if max(f0, f1) >= sr / 2: raise ValueError("Frequenzen müssen unter sr/2 liegen.")
    bit_samples = max(1, int(sr / bps))
    pre = int(sr*0.1); post = int(sr*0.1)
    frames = [0.0]*pre
    phase = 0.0
    for ch in bits:
        freq = f1 if ch == '1' else f0
        step = 2.0*math.pi*freq/sr
        for _ in range(bit_samples):
            phase += step
            frames.append(math.sin(phase)*0.5)
        phase %= 2.0*math.pi
    frames += [0.0]*post
    pcm = array.array("h", (int(max(-1.0, min(1.0, x))*32767) for x in frames))
    if sys.byteorder == "big": pcm.byteswap()
    pcm = pcm.tobytes()
    def u32(x): return x.to_bytes(4, 'little')
    def u16(x): return x.to_bytes(2, 'little')
    byte_rate = sr*2; block_align = 2
    riff = b"RIFF"+u32(36+len(pcm))+b"WAVE"
    fmt  = b"fmt "+u32(16)+u16(1)+u16(1)+u32(sr)+u32(byte_rate)+u16(block_align)+u16(16)
    data = b"data"+u32(len(pcm))+pcm
    return riff+fmt+data

# ---------- WAV lesen: PCM 8/16/24/32, Float 32/64, Extensible, Mono/Stereo/Mehrkanal ----------
def read_wav_mono(path: str, strict: bool = False):
    with open(path, "rb") as f: data = f.read()
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("Keine gültige WAV-Datei (RIFF/WAVE).")
    pos = 12; fmt = None; pcm = None
    while pos + 8 <= len(data):
        cid = data[pos:pos+4]
        size = int.from_bytes(data[pos+4:pos+8], "little")
        body = pos + 8
        if cid == b"fmt ":
            if size < 16: raise ValueError("WAV: fmt-Chunk defekt.")
            tag, ch, sr, _br, _ba, bits = struct.unpack("<HHIIHH", data[body:body+16])
            if tag == 0xFFFE and size >= 26:
                tag = int.from_bytes(data[body+24:body+26], "little")
            fmt = (tag, ch, sr, bits)
        elif cid == b"data":
            end = body + size
            if size == 0xFFFFFFFF or end > len(data): end = len(data)
            pcm = data[body:end]
            break
        pos = body + size + (size & 1)      # Chunks sind auf gerade Länge aufgefüllt
    if fmt is None or pcm is None: raise ValueError("WAV: fmt- oder data-Chunk fehlt.")
    tag, ch, sr, bits = fmt
    if ch < 1 or sr < 1000 or bits == 0 or bits % 8: raise ValueError("WAV: ungültige Formatangaben.")
    if strict and not (tag == 1 and bits == 16 and ch == 1):
        raise ValueError("WAV: strikt nur PCM 16-bit Mono.")
    frame = (bits // 8) * ch
    pcm = pcm[:len(pcm) - len(pcm) % frame]
    little = (sys.byteorder == "little")
    if tag == 1 and bits == 8:
        raw = array.array("d", ((v - 128) / 128.0 for v in pcm))
    elif tag == 1 and bits == 16:
        a = array.array("h"); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = array.array("d", (v / 32768.0 for v in a))
    elif tag == 1 and bits == 24:
        n = len(pcm) // 3
        buf = bytearray(n * 4)
        buf[1::4] = pcm[0:n*3:3]; buf[2::4] = pcm[1:n*3:3]; buf[3::4] = pcm[2:n*3:3]
        a = array.array(_TC32); a.frombytes(bytes(buf))
        if not little: a.byteswap()
        raw = array.array("d", (v / 2147483648.0 for v in a))
    elif tag == 1 and bits == 32:
        a = array.array(_TC32); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = array.array("d", (v / 2147483648.0 for v in a))
    elif tag == 3 and bits == 32:
        a = array.array("f"); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = array.array("d", a)
    elif tag == 3 and bits == 64:
        a = array.array("d"); a.frombytes(pcm)
        if not little: a.byteswap()
        raw = a
    else:
        raise ValueError(f"WAV: nicht unterstütztes Format (Tag {tag}, {bits} Bit).")
    if ch == 1:
        x = raw
    else:   # lautesten Kanal nehmen (Mitteln würde bei gegenphasigen Kanälen auslöschen)
        chans = [raw[c::ch] for c in range(ch)]
        x = max(chans, key=lambda c: sum(v*v for v in c[:200000]))
    return x, sr

def _goertzel_power(win, freq: float, sr: int) -> float:
    N = len(win)
    if N <= 1: return 0.0
    coeff = 2*math.cos(2*math.pi*freq/sr)      # exakte Frequenz (kein Runden auf ganze Bins)
    s1 = s2 = 0.0
    for v in win:
        s0 = v + coeff*s1 - s2; s2 = s1; s1 = s0
    return (s1*s1 + s2*s2 - coeff*s1*s2) / N

def wav_to_binary_strict(path: str, sr_expected: Optional[int], bps: int, f0: float, f1: float,
                         exact: bool = False) -> str:
    """Exakt die Rahmung von binary_to_wav (0,1 s Stille vorn/hinten). KEINE Anpassung.
       exact=True (S6): Dateilänge muss exakt passen, Abtastrate muss mit den Einstellungen übereinstimmen."""
    x, sr = read_wav_mono(path, strict=True)
    if sr_expected is not None and sr != sr_expected:
        raise ValueError("WAV: Abtastrate passt nicht zu den Einstellungen (strikter Modus).")
    if bps <= 0: raise ValueError("bps muss > 0 sein.")
    bit_samples = max(1, int(sr / bps))
    pre = int(sr*0.1); post = int(sr*0.1)
    body = len(x) - pre - post
    if body < bit_samples * 8: raise ValueError("WAV zu kurz.")
    if exact and body % bit_samples: raise ValueError("WAV: Länge passt nicht zu den Einstellungen (strikter Modus).")
    nbits = body // bit_samples
    out = []
    for i in range(nbits):
        win = x[pre + i*bit_samples: pre + (i+1)*bit_samples]
        out.append('1' if _goertzel_power(win, f1, sr) > _goertzel_power(win, f0, sr) else '0')
    return "".join(out)

# ---------- WAV automatisch anpassen ----------
def _fft(a: list) -> list:
    n = len(a); j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit; bit >>= 1
        j ^= bit
        if i < j: a[i], a[j] = a[j], a[i]
    length = 2
    while length <= n:
        half = length >> 1
        tw = [cmath.exp(-2j*math.pi*k/length) for k in range(half)]
        for i in range(0, n, length):
            for k in range(half):
                u = a[i+k]; v = a[i+k+half]*tw[k]
                a[i+k] = u+v; a[i+k+half] = u-v
        length <<= 1
    return a

def _active_range(x, sr):
    n = len(x); B = max(4, int(sr*0.002)); nb = n // B
    if nb < 8: raise ValueError("WAV zu kurz.")
    bm = [max(map(abs, x[i*B:(i+1)*B])) for i in range(nb)]
    srt = sorted(bm)
    peak = srt[int(0.99*(nb-1))]; floor = srt[int(0.05*(nb-1))]
    if peak <= 1e-4: raise ValueError("WAV ist (fast) still.")
    thr = floor + 0.25*(peak - floor)
    idx = [i for i, v in enumerate(bm) if v >= thr]
    a = idx[0]*B; b = (idx[-1]+1)*B
    fine = 0.4*thr
    while a < b and abs(x[a]) < fine: a += 1
    while b > a and abs(x[b-1]) < fine: b -= 1
    if b - a < 64: raise ValueError("Kein Signal gefunden.")
    return a, b

def _estimate_tones(x, a, b, sr):
    L = b - a
    if L < 512: return None
    N = 1 << (min(L, 32768).bit_length() - 1)
    s0 = a + (L - N)//2
    seg = x[s0:s0+N]
    mean = sum(seg)/N
    z = [complex((v-mean)*(0.5-0.5*math.cos(2*math.pi*i/(N-1))), 0.0) for i, v in enumerate(seg)]
    F = _fft(z)
    half = N // 2
    P = [F[k].real**2 + F[k].imag**2 for k in range(half)]
    for k in range(min(3, half)): P[k] = 0.0
    pmax = max(P)
    if pmax <= 0: return None
    med = sorted(P)[half//2]
    thr = max(0.01*pmax, 4*med)
    w = [p if p >= thr else 0.0 for p in P]
    tot = sum(w)
    k1 = max(range(half), key=lambda k: w[k])
    k2 = max(range(half), key=lambda k: w[k]*abs(k-k1))      # starker UND weit weg -> zweiter Ton
    c1, c2 = float(min(k1, k2)), float(max(k1, k2))
    if c1 == c2: return None
    s1 = s2 = 0.0
    for _ in range(40):
        mid = (c1+c2)/2
        s1 = m1 = s2 = m2 = 0.0
        for k, p in enumerate(w):
            if p:
                if k < mid: s1 += p; m1 += p*k
                else: s2 += p; m2 += p*k
        if s1 == 0 or s2 == 0: return None
        n1, n2 = m1/s1, m2/s2
        done = abs(n1-c1) < 1e-3 and abs(n2-c2) < 1e-3
        c1, c2 = n1, n2
        if done: break
    df = sr / N
    if (c2-c1) < 6 or min(s1, s2) < 0.03*tot: return None
    return c1*df, c2*df

class _Bank:
    """Präfixsummen von x[n]*exp(-j*2*pi*f*n/sr) über [lo,hi) -> Fensterenergie bei Frequenz f in O(1)."""
    def __init__(self, x, lo, hi, freq, sr):
        self.lo, self.hi = lo, hi
        w = 2.0*math.pi*freq/sr
        step = cmath.exp(-1j*w)
        re = array.array("d", [0.0]); im = array.array("d", [0.0])
        rapp, iapp = re.append, im.append
        c = 0j
        CH = 1 << 16
        for s in range(lo, hi, CH):
            e = min(hi, s+CH)
            z = cmath.exp(-1j*w*s)
            for v in x[s:e]:
                c += v*z; z *= step
                rapp(c.real); iapp(c.imag)
        self.re, self.im = re, im
    def energy(self, s, e):
        i0 = s - self.lo; i1 = e - self.lo
        dr = self.re[i1] - self.re[i0]; di = self.im[i1] - self.im[i0]
        return dr*dr + di*di

def _transitions(bl, bh, a, b, W, stride):
    half = W // 2; lo = bl.lo
    rl, il, rh, ih = bl.re, bl.im, bh.re, bh.im
    cs = []; ds = []
    for c in range(a+half, b-half+1, stride):
        i0 = c-half-lo; i1 = c+half-lo
        x1 = rl[i1]-rl[i0]; y1 = il[i1]-il[i0]; x2 = rh[i1]-rh[i0]; y2 = ih[i1]-ih[i0]
        el = x1*x1 + y1*y1; eh = x2*x2 + y2*y2
        cs.append(c); ds.append((eh-el)/(eh+el+1e-18))
    if len(ds) < 8: return [], []
    ad = sorted(abs(v) for v in ds)
    h = 0.35*ad[len(ad)//2]
    if h < 0.02: return [], []
    tr = []; dr = []; state = 0; last_zero = None
    pc, pd = cs[0], ds[0]
    for c, d in zip(cs[1:], ds[1:]):
        if (pd < 0) != (d < 0) and pd != d:
            last_zero = pc + (c-pc)*pd/(pd-d)
        if d > h and state != 1:
            if state == -1: tr.append(last_zero if last_zero is not None else c); dr.append(1)
            state = 1
        elif d < -h and state != -1:
            if state == 1: tr.append(last_zero if last_zero is not None else c); dr.append(-1)
            state = -1
        pc, pd = c, d
    return tr, dr

def _fit_clock(tr, dr):
    """Bit-Takt T und Raster g0 aus den Wechselzeiten. Startet an der kohärentesten Stelle (nicht am Anfang, dort
       kann Rauschen liegen) und erweitert nach beiden Seiten; Wechsel pro Rasterplatz: der mit dem kleinsten Fehler."""
    n = len(tr)
    if n < 8: return None
    dif = sorted(tr[i+1]-tr[i] for i in range(n-1))
    low = dif[:max(3, int(len(dif)*0.4))]
    T0 = low[len(low)//2]
    if T0 < 3: return None
    M = min(n, 48); twopi = 2*math.pi
    def coh(seg, Ta, Tb, step):
        best = (-1.0, Ta); T = Ta
        while T <= Tb:
            sc = ss = 0.0
            for t in seg:
                ang = twopi*t/T; sc += math.cos(ang); ss += math.sin(ang)
            r = math.hypot(sc, ss)/len(seg)
            if r > best[0]: best = (r, T)
            T += step
        return best
    best = (-1.0, T0, 0)
    for s0 in range(0, n-M+1, max(1, M//2)):
        seg = tr[s0:s0+M]
        span = (seg[-1]-seg[0]) / T0
        r, T = coh(seg, 0.85*T0, 1.15*T0, T0/(4.0*max(span, 8.0)))
        if r > best[0]: best = (r, T, s0)
    _, T, s0 = best
    ref = tr[s0]; lo_i, hi_i = s0, min(n, s0+M)
    t0 = ref; grow = M; final = False; ks = ts = ds_ = None
    while True:
        lo_i = max(0, lo_i - grow); hi_i = min(n, hi_i + grow)
        cand = {}
        for j in range(lo_i, hi_i):
            k = round((tr[j]-t0)/T); r_ = abs(tr[j]-(t0+k*T))
            if r_ > 0.3*T: continue
            if k not in cand or r_ < cand[k][0]: cand[k] = (r_, tr[j], dr[j])
        if len(cand) < 6: return None
        ks = sorted(cand); ts = [cand[k][1] for k in ks]; ds_ = [cand[k][2] for k in ks]
        mk = sum(ks)/len(ks); mt = sum(ts)/len(ts)
        var = sum((k-mk)**2 for k in ks)
        if var == 0: return None
        T = sum((k-mk)*(t-mt) for k, t in zip(ks, ts))/var
        t0 = mt - T*mk
        grow *= 2
        if lo_i == 0 and hi_i == n:
            if final: break
            final = True
    res = [t - (t0 + k*T) for k, t in zip(ks, ts)]
    rms = math.sqrt(sum(r*r for r in res)/len(res))
    up = [r for r, d in zip(res, ds_) if d > 0]; dn = [r for r, d in zip(res, ds_) if d < 0]
    g0 = t0 + ((sum(up)/len(up) + sum(dn)/len(dn))/2 if up and dn else 0.0)
    return {"T": T, "g0": g0, "rms": rms/T, "used": len(ks), "total": n}

def _demod_bits(bl, bh, g0, T, i0, i1):
    bits = []; conf = []
    lo, hi = bl.lo, bl.hi; margin = 0.06*T
    for i in range(i0, i1):
        s = int(round(g0 + i*T + margin)); e = int(round(g0 + (i+1)*T - margin))
        if e - s < 3 or s < lo or e > hi:
            bits.append('0'); conf.append(0.0); continue
        el = bl.energy(s, e); eh = bh.energy(s, e)
        d = (eh-el)/(eh+el+1e-18)
        bits.append('1' if d > 0 else '0'); conf.append(abs(d))
    return bits, conf

def _energy_region(bl, bh, Wact):
    """Signal-Bereich über die Energie BEIDER Töne (rauschfest; die reine Amplitude täuscht bei Rauschen)."""
    lo, hi = bl.lo, bl.hi; half = Wact // 2; st = max(1, Wact // 4)
    cs = list(range(lo+half, hi-half, st))
    if len(cs) < 8: return None
    q = [bl.energy(c-half, c+half) + bh.energy(c-half, c+half) for c in cs]
    ref = sorted(q)[int(0.9*(len(q)-1))]
    if ref <= 0: return None
    thr = 0.15*ref
    idx = [i for i, v in enumerate(q) if v >= thr]
    if not idx: return None
    return cs[idx[0]] - half, cs[idx[-1]] + half

def wav_auto_candidates(path: str, hint_f0: Optional[float] = None, hint_f1: Optional[float] = None):
    """Misst Abtastrate, Töne, Bitrate, Takt/Versatz/Tempo direkt aus der Datei.
       Gibt (Kandidaten, Bericht) zurück; Kandidat = (Label, Bits, Konfidenzliste)."""
    x, sr = read_wav_mono(path)
    mean = sum(x)/len(x)
    x = array.array("d", (v-mean for v in x))
    a, b = _active_range(x, sr)
    tones = _estimate_tones(x, a, b, sr)
    if tones is None: raise ValueError("Keine zwei getrennten Töne gefunden.")
    flo, fhi = tones
    pad = int(0.1*sr)
    lo = max(0, a-pad); hi = min(len(x), b+pad)
    bl = _Bank(x, lo, hi, flo, sr); bh = _Bank(x, lo, hi, fhi, sr)
    Wact = max(8, int(0.003*sr))
    reg = _energy_region(bl, bh, Wact)
    if reg is None: raise ValueError("Kein Signal gefunden.")
    a2, b2 = reg
    ta, tb = a2 + Wact, b2 - Wact                       # innen, ohne Randeffekte
    if tb - ta < 200: ta, tb = a2, b2
    W0 = max(6, int(round(0.75*sr/(fhi-flo))))
    fit = None; W = W0
    for mult in (1.0, 1.5, 2.2, 3.2):                    # bei starkem Rauschen auch breitere Fenster probieren; beste Anpassung gewinnt
        Wm = max(6, int(W0*mult))
        tr, dr = _transitions(bl, bh, ta, tb, Wm, max(1, Wm//4))
        f2 = _fit_clock(tr, dr)
        if f2 is not None and f2["rms"] <= 0.2 and (fit is None or f2["rms"] < fit["rms"]):
            fit = f2; W = Wm
        if fit is not None and fit["rms"] <= 0.06: break
    if fit is not None:
        for _ in range(3):                                # Fenster verbreitern, sobald T bekannt ist (weniger Rauschen)
            Wn = max(W0, int(0.85*fit["T"]))
            if Wn <= W * 1.05: break
            W = Wn
            tr, dr = _transitions(bl, bh, ta, tb, W, max(1, W//4))
            f2 = _fit_clock(tr, dr)
            if f2 is None or f2["rms"] > fit["rms"]*1.2 + 0.01: break
            fit = f2
    if fit is None: raise ValueError("Bit-Takt nicht erkennbar (zu wenige/zu unklare Wechsel).")
    T, g0 = fit["T"], fit["g0"]
    if fit["rms"] > 0.2: raise ValueError("Bit-Takt unsicher (Signal zu verrauscht/unregelmäßig).")
    # erstes/letztes Bit über die Bit-Energie bestimmen
    mc = round((a2 - g0)/T); nc = round((b2 - (g0 + mc*T))/T)
    if nc < 16: raise ValueError("Zu wenige Bits erkannt.")
    margin = 0.06*T
    def ebit(i):
        s_ = int(round(g0 + i*T + margin)); e_ = int(round(g0 + (i+1)*T - margin))
        if e_ - s_ < 3 or s_ < lo or e_ > hi: return 0.0
        return bl.energy(s_, e_) + bh.energy(s_, e_)
    es = {i: ebit(i) for i in range(mc-8, mc+nc+9)}
    mid = sorted(es[i] for i in range(mc+2, mc+nc-2))
    ref = mid[len(mid)//2] if mid else 0.0
    if ref <= 0: raise ValueError("Kein Signal gefunden.")
    inside = [i for i in range(mc-8, mc+nc+8) if es[i] >= 0.15*ref and es[i+1] >= 0.15*ref]
    if not inside: raise ValueError("Kein Signal gefunden.")
    m0 = inside[0]
    last = [i for i in range(mc-8, mc+nc+9) if es[i] >= 0.15*ref and es.get(i-1, 0) >= 0.15*ref][-1]
    nb = last - m0 + 1
    if nb < 16: raise ValueError("Zu wenige Bits erkannt.")
    bits, conf = _demod_bits(bl, bh, g0, T, m0-2, m0+nb+2)
    if hint_f0 is not None and hint_f1 is not None and hint_f0 > hint_f1:
        bits = ['1' if c == '0' else '0' for c in bits]          # f0 ist der höhere Ton
    S = "".join(bits)
    n0 = 2
    cands = [
        ("Auto", S[n0:n0+nb], conf[n0:n0+nb]),
        ("Auto +2 vorn", S[:n0+nb], conf[:n0+nb]),
        ("Auto +2 vorn,+1 hinten", S[:n0+nb+1], conf[:n0+nb+1]),
        ("Auto +2 vorn,+2 hinten", S[:n0+nb+2], conf[:n0+nb+2]),
    ]
    q = sum(conf[n0:n0+nb])/nb
    if q < 0.45: raise ValueError(f"Signalqualität zu niedrig ({q:.2f})")
    rep = {"sr": sr, "bps": sr/T, "f_lo": flo, "f_hi": fhi, "bits": nb, "quality": q,
           "clock": fit["rms"], "edges": f'{fit["used"]}/{fit["total"]}'}
    B = max(1, int(round(T)))                       # bps-Feld so setzen, dass int(sr/bps) dieselben Samples/Bit ergibt
    bf = int(round(sr/T))
    if abs(T - B) <= 0.01*B and sr // B >= 1 and int(sr / (sr // B)) == B: bf = int(sr // B)
    rep["bps_field"] = bf
    return cands, rep

def wav_report_text(rep: dict) -> str:
    return (f'Auto: sr={rep["sr"]}, {rep["bps"]:.1f} bps, Töne {rep["f_lo"]:.0f}/{rep["f_hi"]:.0f} Hz, '
            f'{rep["bits"]} Bits, Qualität {rep["quality"]:.2f}')

def wav_load(path: str, auto: bool, sr_expected: Optional[int], bps: int, f0: float, f1: float, strict_exact: bool = False):
    """Gibt (Kandidaten, Info, Bericht|None) zurück. Kandidat = (Label, Bits, Konfidenz|None)."""
    if not auto:
        bits = wav_to_binary_strict(path, sr_expected, bps, f0, f1, exact=strict_exact)
        return [("Einstellungen", bits, None)], "Strikt (Einstellungen)", None
    try:
        cands, rep = wav_auto_candidates(path, f0, f1)
        try:
            cands.append(("Einstellungen", wav_to_binary_strict(path, None, bps, f0, f1), None))
        except Exception:
            pass
        return cands, wav_report_text(rep), rep
    except Exception as e_auto:
        bits = wav_to_binary_strict(path, None, bps, f0, f1)
        return [("Einstellungen", bits, None)], f"Auto nicht möglich ({e_auto}) – Einstellungen benutzt", None

# ===== Auto-Erkennung (Bit-Varianten, Offsets, Fehlerkorrektur per MAC) =====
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

def _finish_s5(by: bytes, seed2, seed3, seed4, long_seed5, cal_active, cal_ts64) -> str:
    c4 = s5_decrypt_qwertz32(by.decode("latin1"), long_seed5, strip_foreign=True)
    c3 = s4_revert(c4, seed4, cal_active, cal_ts64)
    c2 = s3_revert(c3, seed3, cal_active, cal_ts64)
    c1 = s2_revert(c2, seed2)
    return s1_decode(c1)

def auto_decode_s5(cands, seed2, seed3, seed4, long_seed5, cal_active, cal_ts64, try_flips=True):
    """cands: [(label, bits, conf|None)]. Probiert Kandidaten × Invertieren × Rückwärts × 8 Bit-Offsets;
       die Poly1305-Prüfsumme von S5 entscheidet. Danach: wahrscheinlichste Bitfehler (kleinste Konfidenz) umdrehen."""
    if not _HAS_X: raise RuntimeError("S5 nicht verfügbar (pip install pynacl)")
    last_err = None; ranked = []
    for label, bits, conf in cands:
        b = clean_bits(bits)
        if len(b) < 8: continue
        for inv, rev in _COMBOS:
            for off in range(8):
                tb, tc = _transform_bits(b, conf, inv, rev, off)
                if len(tb) < 8*40: continue
                by = bits_to_bytes(tb)
                frac = _alpha_fraction(by)
                if conf is not None: ranked.append((frac, label, inv, rev, off, tb, tc))
                if frac < 0.5: continue
                try:
                    plain = _finish_s5(by, seed2, seed3, seed4, long_seed5, cal_active, cal_ts64)
                    return plain, f"{label}: invert={inv}, rückwärts={rev}, offset={off}"
                except Exception as e:
                    last_err = e
    if try_flips:
        ranked.sort(key=lambda r: -r[0])
        for frac, label, inv, rev, off, tb, tc in ranked[:3]:
            if frac < 0.6: break
            by = bytearray(bits_to_bytes(tb))
            order = sorted(range(len(tb)), key=lambda i: tc[i])[:14]
            extra = []
            for bi, v in enumerate(by):
                if v not in _ALPHA_BYTES:
                    extra += sorted(range(bi*8, bi*8+8), key=lambda i: tc[i])[:2]
            for i in extra:
                if i not in order and len(order) < 20: order.append(i)
            tries = 0
            for k in (1, 2, 3):
                for combo in sorted(itertools.combinations(order, k), key=lambda cb: sum(tc[i] for i in cb)):
                    tries += 1
                    if tries > 1500: break
                    for j in combo: by[j >> 3] ^= (0x80 >> (j & 7))
                    try:
                        plain = _finish_s5(bytes(by), seed2, seed3, seed4, long_seed5, cal_active, cal_ts64)
                        return plain, f"{label}: invert={inv}, rückwärts={rev}, offset={off}, {k} Bitfehler korrigiert"
                    except Exception as e:
                        last_err = e
                    for j in combo: by[j >> 3] ^= (0x80 >> (j & 7))
    raise ValueError("S5-Decode fehlgeschlagen (Auto: alle Bit-Varianten, Offsets, Fehlerkorrektur). "
                     "Master S5/Datum/Stufe prüfen oder Audio zu stark gestört. Letzter Fehler: " + str(last_err))

def _s4_plausibility(by: bytes) -> float:
    try: t = by.decode("utf-8")
    except UnicodeDecodeError: return 0.0
    if not t: return 0.0
    letters = sum(1 for ch in t if ("a" <= ch <= "z") or ("A" <= ch <= "Z"))
    ok = sum(1 for ch in t if ch.isprintable() or ch in "\n\r\t")
    return 0.7*letters/len(t) + 0.3*ok/len(t)

def pick_s4_text(cands, man_inv: bool, man_rev: bool, auto: bool):
    """Bis Stufe 4 gibt es keine Prüfsumme -> Wahl nach Plausibilität (Buchstabenanteil, gültiges UTF-8)."""
    best = None
    order = [(man_inv, man_rev)] + [c for c in _COMBOS if c != (man_inv, man_rev)]
    for label, bits, conf in cands:
        b = clean_bits(bits)
        for ci, (inv, rev) in enumerate(order):
            if ci > 0 and not auto: break
            for off in (range(8) if auto else range(1)):
                tb, _ = _transform_bits(b, None, inv, rev, off)
                by = bits_to_bytes(tb)
                sc = _s4_plausibility(by)
                if best is None or sc > best[0]:
                    best = (sc, by, f"{label}: invert={inv}, rückwärts={rev}, offset={off}")
                if sc >= 0.9 and ci == 0 and off == 0: return by.decode("utf-8"), best[2]
    if best is None: raise ValueError("Zu wenige Bits.")
    sc, by, info = best
    return by.decode("utf-8", errors="replace"), info

# ===== GUI =====
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Tropfen 2.0 — S1–S6 + Binär & WAV")
        self.geometry("1100x800"); self.minsize(900, 560)
        self._wav_state = None            # {"primary": bits, "cands": [...]} nach WAV-Laden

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

        top = ttk.Frame(main); top.pack(fill="x")
        s5txt = "S5/S6 (XChaCha20) verfügbar ✅" if _HAS_X else "S5/S6 (XChaCha20) NICHT verfügbar ❌  (pip install pynacl)"
        a2txt = "Argon2id verfügbar ✅" if _HAS_ARGON2 else "Argon2id NICHT verfügbar ❌  (pip install argon2-cffi)"
        ttk.Label(top, text=f"{s5txt}   |   {a2txt}").pack(side="left")
        ttk.Button(top, text="Hilfe", command=self.show_help).pack(side="right")

        ttk.Label(main, text="Eingabe (Text/Code ODER Binär 0/1; WAV über „Laden…“):").pack(anchor="w")
        self.input = tk.Text(main, height=6, wrap="word", font=("Segoe UI Emoji", 12))
        self.input.pack(fill="x", pady=6)

        s14 = ttk.LabelFrame(main, text="Kette S1→S2→S3→S4 (nur Master; interne Ableitung)")
        s14.pack(fill="x", pady=4)
        ttk.Label(s14, text="Master S1–S4:").grid(row=0, column=0, sticky="e", padx=6, pady=4)
        self.master4 = tk.StringVar(value="A1B2C3D4")
        tk.Entry(s14, textvariable=self.master4, width=24).grid(row=0, column=1, sticky="w")
        ttk.Label(s14, text="Seeds S2/S3/S4 werden intern erzeugt und NICHT angezeigt.").grid(row=0, column=2, columnspan=2, sticky="w", padx=8)

        s5f = ttk.LabelFrame(main, text="S5 (XChaCha20) – separater Master (langer Seed intern)")
        s5f.pack(fill="x", pady=4)
        ttk.Label(s5f, text="Master S5:").grid(row=0, column=0, sticky="e", padx=6, pady=4)
        self.master5 = tk.StringVar(value="DULLUNGEN")
        tk.Entry(s5f, textvariable=self.master5, width=24).grid(row=0, column=1, sticky="w")
        ttk.Label(s5f, text="Langer S5-Seed wird intern erzeugt und NICHT angezeigt.").grid(row=0, column=2, columnspan=2, sticky="w", padx=8)

        # ---- S6 ----
        s6f = ttk.LabelFrame(main, text="S6 – Hochsicherheit (optional, „Bis Stufe“ = 6): eigenes Geheimnis, STRIKT, keine Auto-Korrektur")
        s6f.pack(fill="x", pady=4)
        self.s6_pass = tk.StringVar(value=""); self.s6_pass2 = tk.StringVar(value="")
        self.s6_show = tk.BooleanVar(value=False); self.s6_keyfile = tk.StringVar(value="")
        self._s6_widgets = []
        ttk.Label(s6f, text="Passphrase S6:").grid(row=0, column=0, sticky="e", padx=6, pady=3)
        self.e_s6a = ttk.Entry(s6f, textvariable=self.s6_pass, width=42, show="•")
        self.e_s6a.grid(row=0, column=1, sticky="w")
        cb = ttk.Checkbutton(s6f, text="anzeigen", variable=self.s6_show, command=self._toggle_s6_show)
        cb.grid(row=0, column=2, padx=6)
        b_gen = ttk.Button(s6f, text="Zufällig erzeugen", command=self.s6_generate)
        b_gen.grid(row=0, column=3, padx=6)
        ttk.Label(s6f, text="Bestätigen:").grid(row=1, column=0, sticky="e", padx=6, pady=3)
        self.e_s6b = ttk.Entry(s6f, textvariable=self.s6_pass2, width=42, show="•")
        self.e_s6b.grid(row=1, column=1, sticky="w")
        ttk.Label(s6f, text="(nur beim Encodieren nötig)").grid(row=1, column=2, columnspan=2, sticky="w", padx=6)
        ttk.Label(s6f, text="Schlüsseldatei (optional):").grid(row=2, column=0, sticky="e", padx=6, pady=3)
        self.e_kf = ttk.Entry(s6f, textvariable=self.s6_keyfile, width=42, state="readonly")
        self.e_kf.grid(row=2, column=1, sticky="w")
        kfb = ttk.Frame(s6f); kfb.grid(row=2, column=2, columnspan=2, sticky="w")
        b_kf1 = ttk.Button(kfb, text="Wählen…", command=self.s6_pick_keyfile); b_kf1.pack(side="left", padx=4)
        b_kf2 = ttk.Button(kfb, text="Neu erzeugen…", command=self.s6_new_keyfile); b_kf2.pack(side="left", padx=4)
        b_kf3 = ttk.Button(kfb, text="Entfernen", command=lambda: self.s6_keyfile.set("")); b_kf3.pack(side="left", padx=4)
        ttk.Label(s6f, text="Argon2id 256 MiB · Zufalls-Salt/Nonce · XChaCha20-Poly1305 · Längen-Padding · Key-Commitment. "
                            "Ohne Passphrase (und Schlüsseldatei) ist NICHTS wiederherstellbar.").grid(
            row=3, column=0, columnspan=4, sticky="w", padx=6, pady=2)
        self._s6_widgets = [self.e_s6a, self.e_s6b, cb, b_gen, b_kf1, b_kf2, b_kf3]

        sel = ttk.Frame(main); sel.pack(fill="x", pady=4)
        ttk.Label(sel, text="Bis Stufe:").pack(side="left")
        self.until = tk.IntVar(value=5)
        ttk.Combobox(sel, textvariable=self.until, values=[4, 5, 6], state="readonly", width=6).pack(side="left", padx=6)
        self.mode_note = tk.StringVar(value="")
        ttk.Label(sel, textvariable=self.mode_note, foreground="#a00000").pack(side="left", padx=10)

        calf = ttk.LabelFrame(main, text="Kalender-Shift (S3/S4)")
        calf.pack(fill="x", pady=4)
        self.cal_active = tk.BooleanVar(value=False)
        ttk.Checkbutton(calf, text="Aktiv", variable=self.cal_active).pack(side="left", padx=6)
        ttk.Label(calf, text="Datum (YYYY-MM-DD oder DD.MM.YYYY; leer = heute, wird beim Encodieren eingetragen; ignoriert wenn nicht aktiv):")\
            .pack(side="left", padx=6)
        self.cal_human = tk.StringVar(value="")
        tk.Entry(calf, textvariable=self.cal_human, width=28).pack(side="left")

        fmt = ttk.LabelFrame(main, text="Ausgabe-Format"); fmt.pack(fill="x", pady=4)
        self.outFormat = tk.StringVar(value="text")
        for key, lab in [("text", "Text/Code"), ("bin", "Binär (0/1)"), ("wav", "Audio WAV")]:
            ttk.Radiobutton(fmt, text=lab, value=key, variable=self.outFormat).pack(side="left", padx=6)

        audio = ttk.LabelFrame(main, text="Audio (BFSK) & Bit-Optionen"); audio.pack(fill="x", pady=4)
        self.sr  = tk.IntVar(value=48000)
        self.bps = tk.IntVar(value=1000)
        self.f0  = tk.DoubleVar(value=750.0)
        self.f1  = tk.DoubleVar(value=2500.0)
        def nb(label, var, w=90):
            frm = ttk.Frame(audio); frm.pack(side="left", padx=6)
            ttk.Label(frm, text=label).pack(anchor="w"); tk.Entry(frm, textvariable=var, width=int(w/9)).pack()
        nb("sr", self.sr); nb("bps", self.bps); nb("f0(0)", self.f0); nb("f1(1)", self.f1)
        self.auto_wav = tk.BooleanVar(value=True)
        self.chk_auto = ttk.Checkbutton(audio, text="WAV automatisch anpassen (Töne, Bitrate, Takt, Tempo, Format)", variable=self.auto_wav)
        self.chk_auto.pack(side="left", padx=14)

        opts = ttk.Frame(main); opts.pack(fill="x", pady=2)
        self.bitInvert  = tk.BooleanVar(value=False)
        self.bitReverse = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="Invertieren (1↔0)", variable=self.bitInvert).pack(side="left", padx=6)
        ttk.Checkbutton(opts, text="Rückwärts (Bits umkehren)", variable=self.bitReverse).pack(side="left", padx=6)

        btns = ttk.Frame(main); btns.pack(fill="x", pady=6)
        ttk.Button(btns, text="Encodieren", command=self.on_encode).pack(side="left", padx=6)
        ttk.Button(btns, text="Decodieren", command=self.on_decode).pack(side="left", padx=6)
        ttk.Button(btns, text="Kopieren Ausgabe", command=self.copy_out).pack(side="left", padx=6)
        ttk.Button(btns, text="Speichern…", command=self.save_out).pack(side="left", padx=6)
        ttk.Button(btns, text="Laden… (Text/WAV)", command=self.load_in).pack(side="left", padx=6)

        ttk.Label(main, text="Ausgabe:").pack(anchor="w")
        self.output = tk.Text(main, height=8, wrap="word", font=("Segoe UI Emoji", 12))
        self.output.pack(fill="x", pady=6)

        ttk.Label(main, text="Binärpuffer (nach Bit-Optionen):").pack(anchor="w")
        self.binbuf = tk.Text(main, height=4, wrap="none", font=("Consolas", 10))
        self.binbuf.pack(fill="x")

        self.status = tk.StringVar(value="Bereit.")
        ttk.Label(main, textvariable=self.status).pack(anchor="w", pady=4)

        self.until.trace_add("write", lambda *a: self._on_until())
        self._on_until()

    # ---- GUI-Helfer ----
    def _on_wheel(self, e):
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except Exception:
            w = None
        if isinstance(w, tk.Text): return
        self._canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def _until_val(self) -> int:
        try: return int(self.until.get())
        except Exception: return 5

    def _on_until(self):
        s6 = (self._until_val() == 6)
        for w in self._s6_widgets:
            try: w.configure(state=("normal" if s6 else "disabled"))
            except Exception: pass
        try: self.e_kf.configure(state=("readonly" if s6 else "disabled"))
        except Exception: pass
        try: self.chk_auto.configure(state=("disabled" if s6 else "normal"))
        except Exception: pass
        self.mode_note.set("S6 aktiv: STRIKTER Modus – keine Auto-Korrektur (Bits/Audio müssen exakt stimmen)." if s6 else "")

    def _toggle_s6_show(self):
        ch = "" if self.s6_show.get() else "•"
        self.e_s6a.configure(show=ch); self.e_s6b.configure(show=ch)

    def s6_generate(self):
        pw = s6_generate_passphrase()
        self.s6_pass.set(pw); self.s6_pass2.set(pw)
        self.s6_show.set(True); self._toggle_s6_show()
        self.status.set("S6-Passphrase erzeugt – JETZT sicher notieren (ohne sie ist nichts mehr lesbar).")

    def s6_pick_keyfile(self):
        fp = filedialog.askopenfilename(title="Schlüsseldatei wählen")
        if fp: self.s6_keyfile.set(fp)

    def s6_new_keyfile(self):
        fp = filedialog.asksaveasfilename(title="Neue Schlüsseldatei speichern", defaultextension=".key",
                                          filetypes=[("Schlüsseldatei", ".key"), ("Alle Dateien", "*.*")])
        if not fp: return
        s6_make_keyfile(fp)
        self.s6_keyfile.set(fp)
        messagebox.showinfo("Schlüsseldatei", "Neue Schlüsseldatei (64 Zufallsbytes) gespeichert.\n\n"
                            "Sicher und GETRENNT von den Nachrichten aufbewahren. Ohne sie ist alles unwiederbringlich verloren.")

    def get_s6_secret(self, encode: bool) -> bytes:
        pw = self.s6_pass.get()
        kf = (self.s6_keyfile.get() or "").strip()
        digest = s6_keyfile_digest(kf) if kf else None
        if encode:
            if pw != self.s6_pass2.get():
                raise ValueError("S6: Passphrase und Bestätigung stimmen nicht überein.")
            err = s6_check_passphrase(pw, digest is not None, [self.master4.get(), self.master5.get()])
            if err: raise ValueError(err)
        elif not pw and digest is None:
            raise ValueError("S6: Passphrase und/oder Schlüsseldatei fehlt.")
        return s6_composite_secret(pw, digest)

    def check_libs(self, u: int):
        if u >= 5 and not _HAS_X:
            raise RuntimeError("S5/S6 nicht verfügbar. Installiere: pip install pynacl")
        if not _HAS_ARGON2:
            raise RuntimeError("Argon2 fehlt. Installiere: pip install argon2-cffi")

    # ---- intern: Seeds aus Mastern ableiten (NICHT anzeigen) ----
    def derive_s14_triplet(self):
        if not _HAS_ARGON2:
            raise RuntimeError("Argon2 fehlt (pip install argon2-cffi).")
        m = self.master4.get()
        return (derive_long_seed_s14(m, "S2-seed"), derive_long_seed_s14(m, "S3-seed"), derive_long_seed_s14(m, "S4-seed"))

    def derive_s5_long(self):
        if not _HAS_ARGON2:
            raise RuntimeError("Argon2 fehlt (pip install argon2-cffi).")
        return derive_long_seed_s5(self.master5.get(), "S5-seed")

    def parse_ts64(self) -> Optional[int]:
        """None = Kalender aus ODER Datum leer (-> heute). Ungültiges Datum -> Fehlermeldung."""
        if not self.cal_active.get():
            return None
        return parse_human_date(self.cal_human.get())

    def prepare_calendar_for_encode(self):
        if self.cal_active.get() and not (self.cal_human.get() or "").strip():
            self.cal_human.set(datetime.date.today().strftime("%Y-%m-%d"))

    def make_bits_buf(self, s: str):
        self.binbuf.delete("1.0", "end")
        self.binbuf.insert("1.0", s)

    def _busy(self, msg):
        self.status.set(msg); self.update_idletasks()

    def _cands_for(self, raw: str):
        base = clean_bits(raw)
        st = self._wav_state
        if st and st["primary"] == base:
            return st["cands"]
        return [("Eingabe", base, None)]

    # ---- actions ----
    def on_encode(self):
        try:
            t = self.input.get("1.0", "end").rstrip("\n")
            if not t: messagebox.showwarning("Hinweis", "Eingabe ist leer."); return
            if looks_like_bits(t):          # reine Bits -> als UTF-8-Bytes lesen; Bit-Optionen gelten nur für die AUSGABE
                t = bits_to_bytes(t).decode("utf-8", errors="strict")
                if not t: messagebox.showwarning("Hinweis", "Eingabe ist leer."); return
            u = self._until_val()
            self.check_libs(u)
            s6_secret = self.get_s6_secret(True) if u == 6 else None
            self.prepare_calendar_for_encode()
            cal_ts = self.parse_ts64()
            self._busy("Rechne (Argon2) …")

            s2, s3, s4 = self.derive_s14_triplet()
            long_s5 = self.derive_s5_long() if u >= 5 else None
            code = encode_chain(text=t, seed2=s2, seed3=s3, seed4=s4,
                                cal_active=self.cal_active.get(), cal_ts64=cal_ts,
                                until=u, long_seed5=long_s5, s6_secret=s6_secret)
            bits = apply_bit_ops(to_binary(code), self.bitInvert.get(), self.bitReverse.get())
            self.make_bits_buf(bits)
            self._wav_state = None
            fmt = self.outFormat.get()
            if fmt == "text":
                self.output.delete("1.0", "end"); self.output.insert("1.0", code); self.status.set("Encodiert (Text).")
            elif fmt == "bin":
                self.output.delete("1.0", "end"); self.output.insert("1.0", bits); self.status.set("Encodiert (Binär).")
            else:
                data = binary_to_wav(bits, self.sr.get(), self.bps.get(), self.f0.get(), self.f1.get())
                self.output.delete("1.0", "end"); self.output.insert("1.0", code)
                fp = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV", ".wav")])
                if not fp: self.status.set("Encodiert – WAV nicht gespeichert (abgebrochen)."); return
                with open(fp, "wb") as f: f.write(data)
                self.status.set("WAV gespeichert.")
        except Exception as e:
            messagebox.showerror("Fehler (Encodieren)", str(e))

    def on_decode(self):
        try:
            raw = self.input.get("1.0", "end").rstrip("\n")
            if not raw.strip(): messagebox.showwarning("Hinweis", "Eingabe ist leer."); return
            u = self._until_val()
            self.check_libs(u)
            cal_ts = self.parse_ts64()
            s6_secret = self.get_s6_secret(False) if u == 6 else None
            self._busy("Rechne (Argon2) …")
            s2, s3, s4 = self.derive_s14_triplet()
            long_s5 = self.derive_s5_long() if u >= 5 else None
            cal = self.cal_active.get()

            if u == 6:      # STRIKT: genau die eingestellten Bit-Optionen, kein Raten, keine Offsets, keine Filter
                if looks_like_bits(raw):
                    bits = apply_bit_ops(raw, self.bitInvert.get(), self.bitReverse.get())
                    self.make_bits_buf(bits)
                    if len(bits) % 8: raise ValueError(S6_FAIL_MSG)
                    try: text = bits_to_bytes(bits).decode("ascii")
                    except UnicodeDecodeError: raise ValueError(S6_FAIL_MSG) from None
                else:
                    text = raw
                plain = decode_chain(code=text, seed2=s2, seed3=s3, seed4=s4, cal_active=cal, cal_ts64=cal_ts,
                                     until=6, long_seed5=long_s5, s6_secret=s6_secret)
                self.output.delete("1.0", "end"); self.output.insert("1.0", plain)
                self.status.set("Decodiert (S6, strikt).")
                return

            if looks_like_bits(raw):
                cands = self._cands_for(raw)
                self.make_bits_buf(clean_bits(raw))
                if u == 5:
                    self._busy("Rechne (Auto-Anpassung / Fehlerkorrektur) …")
                    plain, info = auto_decode_s5(cands, s2, s3, s4, long_s5, cal, cal_ts)
                    self.output.delete("1.0", "end"); self.output.insert("1.0", plain)
                    self.status.set(f"Decodiert (Auto-Bit: {info}).")
                    return
                text, info = pick_s4_text(cands, self.bitInvert.get(), self.bitReverse.get(), self.auto_wav.get())
            else:
                text, info = raw, ""

            plain = decode_chain(code=text, seed2=s2, seed3=s3, seed4=s4, cal_active=cal, cal_ts64=cal_ts,
                                 until=u, long_seed5=long_s5)
            self.output.delete("1.0", "end"); self.output.insert("1.0", plain)
            self.status.set("Decodiert." + (f" ({info})" if info else ""))
        except Exception as e:
            messagebox.showerror("Fehler (Decodieren)", str(e))

    def copy_out(self):
        s = self.output.get("1.0", "end").strip()
        if not s: return
        self.clipboard_clear(); self.clipboard_append(s); self.update()
        self.status.set("Ausgabe kopiert.")

    def save_out(self):
        s = self.output.get("1.0", "end").strip()
        if not s: messagebox.showwarning("Hinweis", "Keine Ausgabe zum Speichern."); return
        fp = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text", ".txt")])
        if not fp: return
        with open(fp, "w", encoding="utf-8") as f: f.write(s)
        self.status.set("Gespeichert.")

    def load_in(self):
        fp = filedialog.askopenfilename(filetypes=[("Text/WAV", ".txt .wav"), ("Alle Dateien", "*.*")])
        if not fp: return
        try:
            if fp.lower().endswith(".wav"):
                strict = (self._until_val() == 6)
                auto = self.auto_wav.get() and not strict
                self._busy("Analysiere Audio …")
                cands, info, rep = wav_load(fp, auto, self.sr.get() if strict else None,
                                            self.bps.get(), self.f0.get(), self.f1.get(), strict_exact=strict)
                bits = clean_bits(cands[0][1])
                self.input.delete("1.0", "end"); self.input.insert("1.0", bits)
                self.make_bits_buf(bits)
                self._wav_state = {"primary": bits, "cands": cands}
                if rep:      # gemessene Werte in die Felder übernehmen
                    try:
                        self.sr.set(int(rep["sr"])); self.bps.set(int(rep.get("bps_field", round(rep["bps"]))))
                        lo_, hi_ = rep["f_lo"], rep["f_hi"]
                        if self.f0.get() <= self.f1.get(): self.f0.set(round(lo_, 1)); self.f1.set(round(hi_, 1))
                        else: self.f0.set(round(hi_, 1)); self.f1.set(round(lo_, 1))
                    except Exception: pass
                self.status.set("WAV→Binär geladen. " + info)
            else:
                with open(fp, "r", encoding="utf-8-sig") as f: txt = f.read()
                self.input.delete("1.0", "end"); self.input.insert("1.0", txt)
                self._wav_state = None
                self.status.set("Text geladen.")
        except Exception as e:
            messagebox.showerror("Laden fehlgeschlagen", str(e))

    def show_help(self):
        t = tk.Toplevel(self); t.title("Hilfe — Tropfen 2.0"); t.geometry("920x780")
        txt = tk.Text(t, wrap="word"); txt.pack(fill="both", expand=True)
        helptext = r"""
TROPFEN 2.0 – HILFE (ganz einfach)

1) Was ist das?
   • Eine Geheim-Schreibmaschine. Sie macht aus normalem Text viele Schichten Geheimtext (S1–S6).
   • Sie kann als normale Zeichen, als 0/1-Bits oder als Ton (WAV) arbeiten.

2) Die Schichten
   • S1: Buchstaben → besondere Symbole.   • S2: Symbole werden gemischt (nach Seed).
   • S3: Symbole als QWERTZ-Doppelbuchstaben; Kalender-Shift kann verschieben.
   • S4: Noch mehr Mischen (Tausch + extra Zeichen).
   • S5: XChaCha20-Poly1305. Ergebnis: Kette aus qwertz… und 234567 (QWERTZ32).
   • S6 (optional, „Bis Stufe“ = 6): Hochsicherheit, siehe unten.
   • Kalender AUS = das Datum spielt gar keine Rolle. AN = Encodieren und Decodieren brauchen dasselbe Datum
     (bleibt das Feld leer, wird beim Encodieren das heutige Datum eingetragen).

3) S6 – Hochsicherheit
   • Eigene Passphrase (mind. 16 Zeichen, oder kürzer MIT Schlüsseldatei). „Zufällig erzeugen“ macht eine
     sehr starke (ca. 145 Bit). Optional zusätzlich eine Schlüsseldatei (64 Zufallsbytes, „Neu erzeugen…“).
   • Argon2id mit 256 MiB (4 Durchläufe) und ZUFÄLLIGEM Salt pro Nachricht → jede Ausgabe sieht anders aus,
     Vorberechnung/Wörterbuch-Tabellen helfen Angreifern nichts. Dauer: ca. 1–3 Sekunden.
   • XChaCha20-Poly1305 mit Zufalls-Nonce, Längen-Padding (auf 256-Byte-Stufen), Key-Commitment, kein Header.
   • STRIKT: Bei S6 gibt es KEINE Auto-Korrektur. Bit-Optionen, Abtastrate, bps, f0/f1 müssen exakt wie beim
     Encodieren sein; bei jedem Fehler kommt nur eine allgemeine Meldung (kein Hinweis, was falsch war).
   • Passphrase/Schlüsseldatei vergessen oder verloren = Daten für immer weg. Es gibt keine Hintertür.
   • Grenze: Python kann den Arbeitsspeicher nicht sicher löschen; gegen Schadsoftware auf dem PC hilft keine Verschlüsselung.

4) WAV: automatische Anpassung (Stufe 4 und 5)
   • Beim Laden einer WAV misst Tropfen selbst: Abtastrate, die beiden Töne, Bits pro Sekunde, Takt-Versatz und
     leichte Tempo-Abweichung, Lautstärke/Stille, Mono/Stereo, 8/16/24/32-Bit/Float. Die Felder sr/bps/f0/f1
     müssen NICHT mehr passen; gemessene Werte werden in die Felder eingetragen.
   • Beim Decodieren werden Invertierung, Rückwärts, Bit-Versatz und mehrere Rasterungen automatisch probiert;
     bei S5 entscheidet die Prüfsumme. Einzelne Bitfehler durch Rauschen werden (wenn möglich) korrigiert.
   • Abschaltbar mit dem Haken „WAV automatisch anpassen“ (dann gelten genau die Einstellungen). Bei S6 immer aus.

5) Zum Laufen bringen
   • Python (Windows): python.org, „Add Python to PATH“ ankreuzen.
   • Pakete:  python -m pip install pynacl argon2-cffi

6) Standard-Werte
   • Master S1–S4: A1B2C3D4, Master S5: DULLUNGEN (bitte ändern!), Kalender AUS.
   • Audio: sr=48000, bps=1000, f0=750, f1=2500.
"""
        txt.insert("1.0", helptext); txt.configure(state="disabled")

if __name__ == "__main__":
    try:
        App().mainloop()
    except Exception as e:
        import traceback
        tk.Tk().withdraw()
        messagebox.showerror("Startfehler", traceback.format_exc())
