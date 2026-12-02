# -*- coding: utf-8 -*-
"""
Tropfen 2.1 — S1–S6 + Binär & WAV (BFSK)

Schichten
- S1–S4: Master S1–S4 -> intern abgeleitete Langseeds für S2/S3/S4 (werden NICHT angezeigt)
- S5:    eigener Master -> langer S5-Seed -> Argon2id -> XChaCha20-Poly1305 (Ausgabe QWERTZ32)
- S6:    optional, Hochsicherheit (v2, „quantenfest“ ausgelegt):
         Passphrase (+ Schlüsseldatei) -> Argon2id 256 MiB mit Zufalls-Salt (32 B) -> HKDF-SHA-512 ->
         Kaskade XChaCha20-Poly1305 ∘ SHAKE256-Strom, HMAC-SHA-512-Tag (256 Bit, zugleich Key-Commitment),
         Längen-Padding, kein Header. Alte S6-v1-Nachrichten werden weiterhin entschlüsselt.
- WAV:   BFSK, automatische Anpassung (Töne, Bitrate, Takt, Tempo, Format) für Stufe 4/5

Defaults (gewünscht): S1–S4 Master=A1B2C3D4, S5 Master=DULLUNGEN, Kalender AUS,
Audio: f0=750, f1=2500, bps=1000, sr=48000   (Standard-Master sind öffentlich -> bitte ändern)

Änderungen 2.0 -> 2.1 (S1–S5 bleiben bit-kompatibel: alte Nachrichten lassen sich weiter entschlüsseln,
neue S1–S5-Nachrichten kann 2.0 entschlüsseln):
- S2/S3/S4 nutzen einen eigenen, versionsunabhängigen Mersenne-Twister (bit-identisch zu random.Random).
  Vorher hing das Entschlüsseln davon ab, dass künftige Python-Versionen shuffle()/randrange() nie ändern.
- Kalender aktiv + leeres Datum beim DECODIEREN = Fehler (vorher stilles Fallback auf „heute“).
- S1: Zeichen, die nicht exakt umkehrbar sind (z. B. Kelvin-Zeichen K, das „ẞ“->„SS“-Problem), werden
  korrekt behandelt; reservierte Symbole im Klartext werden gemeldet statt still verfälscht.
- S3/S4 erkennen Buchstaben nur noch als ASCII (vorher: K/ſ wurden über .lower() fälschlich zu k/s).
- Nach jedem Encodieren läuft ein Selbsttest (Rückwärts-Decodieren + Vergleich).
- Beim Decodieren wird geprüft, ob S1–S4 zum Master/Datum passen (strukturelle Prüfung) -> Hinweis statt
  stillem Datenmüll.
- S4: Rundenfunktion vorberechnet (vorher: 8 SHA-256 über den ganzen Langseed PRO Buchstabenpaar) -> S1–S4 ~4× schneller.
- S5: Padding-Länge gleichverteilt (vorher stark auf 8 verzerrt); Schlüssel einmal ableiten statt Cache-Trick.
- Auto-Fehlerkorrektur: Kandidaten werden vorgefiltert (nur gültige QWERTZ32-Bytes); zweite Stufe findet auch
  einen „unsichtbaren“ Bitfehler (Alphabet-Byte -> anderes Alphabet-Byte), den 2.0 nie korrigieren konnte.
- Audio-Einstellungen werden geprüft (f0≠f1, < sr/2, ≥ 4 Samples/Bit) statt still falsche WAVs zu erzeugen.
- Krypto-Backend: PyNaCl/argon2-cffi, ersatzweise das Paket „cryptography“ (mit Testvektor-geprüftem HChaCha20).
- GUI: Rechnen im Hintergrund (Fenster friert nicht ein), Eingabe-Format wählbar (Auto/Text/Binär),
  Leerzeichen/Zeilenumbrüche am Ende bleiben erhalten, Mausrad unter Linux, Passphrasen-Stärke-Anzeige.
"""

import datetime, hashlib, hmac, os, sys, math, cmath, struct, array, secrets, unicodedata, itertools, string
import threading, time
from functools import lru_cache
from typing import List, Optional, Tuple

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    _HAS_TK = True
except ImportError:          # Kern bleibt ohne GUI benutzbar (Tests, Skripte)
    tk = ttk = filedialog = messagebox = None
    _HAS_TK = False


# =====================================================================================================
# Krypto-Backends
# =====================================================================================================
class CryptoError(ValueError):
    """Authentifizierung/Entschlüsselung fehlgeschlagen (einheitlich, unabhängig vom Backend)."""


def _rotl32(v: int, c: int) -> int:
    return ((v << c) & 0xFFFFFFFF) | (v >> (32 - c))


def _hchacha20(key: bytes, nonce16: bytes) -> bytes:
    """HChaCha20 (draft-irtf-cfrg-xchacha-03, 2.2). Nur für das Ersatz-Backend; per Testvektor geprüft."""
    if len(key) != 32 or len(nonce16) != 16:
        raise ValueError("HChaCha20: Schlüssel 32 B, Nonce 16 B")
    s = [0x61707865, 0x3320646E, 0x79622D32, 0x6B206574]
    s += list(struct.unpack("<8I", key)) + list(struct.unpack("<4I", nonce16))

    def qr(a, b, c, d):
        s[a] = (s[a] + s[b]) & 0xFFFFFFFF; s[d] = _rotl32(s[d] ^ s[a], 16)
        s[c] = (s[c] + s[d]) & 0xFFFFFFFF; s[b] = _rotl32(s[b] ^ s[c], 12)
        s[a] = (s[a] + s[b]) & 0xFFFFFFFF; s[d] = _rotl32(s[d] ^ s[a], 8)
        s[c] = (s[c] + s[d]) & 0xFFFFFFFF; s[b] = _rotl32(s[b] ^ s[c], 7)

    for _ in range(10):
        qr(0, 4, 8, 12); qr(1, 5, 9, 13); qr(2, 6, 10, 14); qr(3, 7, 11, 15)
        qr(0, 5, 10, 15); qr(1, 6, 11, 12); qr(2, 7, 8, 13); qr(3, 4, 9, 14)
    return struct.pack("<8I", *(s[0:4] + s[12:16]))


_KEYBYTES, _NPUBBYTES = 32, 24
_HAS_X = True
try:
    from nacl.bindings import (
        crypto_aead_xchacha20poly1305_ietf_encrypt as _nacl_xenc,
        crypto_aead_xchacha20poly1305_ietf_decrypt as _nacl_xdec,
    )
    _X_BACKEND = "PyNaCl"

    def _xenc(msg: bytes, aad: bytes, nonce: bytes, key: bytes) -> bytes:
        return _nacl_xenc(msg, aad, nonce, key)

    def _xdec(ct: bytes, aad: bytes, nonce: bytes, key: bytes) -> bytes:
        try:
            return _nacl_xdec(ct, aad, nonce, key)
        except Exception:
            raise CryptoError("Authentifizierung fehlgeschlagen") from None
except Exception:
    try:
        from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305 as _CCP
        _X_BACKEND = "cryptography"

        def _xenc(msg: bytes, aad: bytes, nonce: bytes, key: bytes) -> bytes:
            sub = _hchacha20(key, nonce[:16])
            return _CCP(sub).encrypt(b"\x00\x00\x00\x00" + nonce[16:24], msg, aad or None)

        def _xdec(ct: bytes, aad: bytes, nonce: bytes, key: bytes) -> bytes:
            sub = _hchacha20(key, nonce[:16])
            try:
                return _CCP(sub).decrypt(b"\x00\x00\x00\x00" + nonce[16:24], ct, aad or None)
            except Exception:
                raise CryptoError("Authentifizierung fehlgeschlagen") from None
    except Exception:
        _HAS_X = False
        _X_BACKEND = None

_HAS_ARGON2 = True
try:
    from argon2.low_level import hash_secret_raw as _a2_raw, Type as _A2Type
    _A2_BACKEND = "argon2-cffi"

    def _argon2id_raw(pw: bytes, salt: bytes, t: int, m: int, p: int, length: int, *, secret=None, ad=None) -> bytes:
        if secret or ad:
            raise NotImplementedError("secret/ad nur im cryptography-Backend")
        return _a2_raw(pw, salt, time_cost=t, memory_cost=m, parallelism=p, hash_len=length, type=_A2Type.ID)
except Exception:
    try:
        from cryptography.hazmat.primitives.kdf.argon2 import Argon2id as _CA2
        _A2_BACKEND = "cryptography"

        def _argon2id_raw(pw: bytes, salt: bytes, t: int, m: int, p: int, length: int, *, secret=None, ad=None) -> bytes:
            return _CA2(salt=salt, length=length, iterations=t, lanes=p, memory_cost=m,
                        ad=ad, secret=secret).derive(pw)
    except Exception:
        _HAS_ARGON2 = False
        _A2_BACKEND = None

CRYPTO_BACKEND = f"AEAD={_X_BACKEND or '–'}, Argon2id={_A2_BACKEND or '–'}"


@lru_cache(maxsize=16)
def kdf_argon2(secret: bytes, salt: bytes, length: int,
               time_cost: int = 2, memory_cost: int = 102400, parallelism: int = 8) -> bytes:
    """Argon2id für S1–S5 (feste Salts, daher deterministisch -> Cache spart Zeit bei wiederholtem Klicken)."""
    if not _HAS_ARGON2:
        raise RuntimeError("Argon2id benötigt: pip install argon2-cffi")
    return _argon2id_raw(secret, salt, time_cost, memory_cost, parallelism, length)


def sha256(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def sha_int(s: str) -> int:
    return int.from_bytes(sha256(s.encode("utf-8")), "big")


# =====================================================================================================
# Deterministischer Zufall für S2/S3/S4: MT19937, bit-identisch zu random.Random(int)
# =====================================================================================================
@lru_cache(maxsize=64)
def _mt_initial_state(seed: int) -> tuple:
    """Exakt init_by_array() aus CPython (_randommodule.c) mit den 32-Bit-Wörtern von abs(seed)."""
    n = abs(seed)
    key = []
    while n:
        key.append(n & 0xFFFFFFFF); n >>= 32
    if not key:
        key = [0]
    mt = [0] * 624
    mt[0] = 19650218
    for i in range(1, 624):
        mt[i] = (1812433253 * (mt[i - 1] ^ (mt[i - 1] >> 30)) + i) & 0xFFFFFFFF
    i, j = 1, 0
    for _ in range(max(624, len(key))):
        mt[i] = ((mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1664525)) + key[j] + j) & 0xFFFFFFFF
        i += 1; j += 1
        if i >= 624: mt[0] = mt[623]; i = 1
        if j >= len(key): j = 0
    for _ in range(623):
        mt[i] = ((mt[i] ^ ((mt[i - 1] ^ (mt[i - 1] >> 30)) * 1566083941)) - i) & 0xFFFFFFFF
        i += 1
        if i >= 624: mt[0] = mt[623]; i = 1
    mt[0] = 0x80000000
    return tuple(mt)


@lru_cache(maxsize=64)
def _mt_first_block(seed: int) -> tuple:
    mt = list(_mt_initial_state(seed)); DetRandom._twist_list(mt)
    return tuple(mt)


class DetRandom:
    """Mersenne-Twister wie random.Random(seed:int) – random(), randrange(n), randint(a,b), shuffle()
    liefern dieselben Werte (per Test gegen random.Random geprüft), hängen aber nicht von der Python-Version ab.
    NICHT kryptographisch – wird nur für die (kompatiblen) Tabellen von S2–S4 benutzt."""
    __slots__ = ("mt", "idx")

    def __init__(self, seed: int):
        self.mt = list(_mt_first_block(seed)); self.idx = 0      # erster Block vorberechnet & gecacht

    @staticmethod
    def _twist_list(mt: list):
        for k in range(624):
            y = (mt[k] & 0x80000000) | (mt[(k + 1) % 624] & 0x7FFFFFFF)
            mt[k] = mt[(k + 397) % 624] ^ (y >> 1) ^ (0x9908B0DF if y & 1 else 0)

    def _twist(self):
        self._twist_list(self.mt); self.idx = 0

    def _u32(self) -> int:
        if self.idx >= 624: self._twist()
        y = self.mt[self.idx]; self.idx += 1
        y ^= y >> 11
        y ^= (y << 7) & 0x9D2C5680
        y ^= (y << 15) & 0xEFC60000
        return y ^ (y >> 18)

    def random(self) -> float:
        a = self._u32() >> 5; b = self._u32() >> 6
        return (a * 67108864.0 + b) * (1.0 / 9007199254740992.0)

    def _randbelow(self, n: int) -> int:
        k = n.bit_length()
        if not 0 < k <= 32: raise ValueError("DetRandom: n außerhalb 1..2^32")
        r = self._u32() >> (32 - k)
        while r >= n:
            r = self._u32() >> (32 - k)
        return r

    def randrange(self, n: int) -> int:
        return self._randbelow(n)

    def randint(self, a: int, b: int) -> int:
        return a + self._randbelow(b - a + 1)

    def shuffle(self, x: list):
        for i in range(len(x) - 1, 0, -1):
            j = self._randbelow(i + 1)
            x[i], x[j] = x[j], x[i]


# =====================================================================================================
# Seed-Pools (DE/JP/RU/中文/HE/HI/AR) und Langseed-Ableitung
# =====================================================================================================
GERMAN_LOWER = "abcdefghijklmnopqrstuvwxyzäöüß"
GERMAN_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ"
HIRAGANA = "ぁあぃいぅうぇえぉおかがきぎくぐけげこごさざしじすずせぜそぞただちぢつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもゃやゅゆょよらりるれろわをん"
KATAKANA = "ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロワヲン"
RUS_LOWER = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
RUS_UPPER = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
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


POOL_DE = GERMAN_LOWER + GERMAN_UPPER
POOL_JP = HIRAGANA + KATAKANA
POOL_RU = RUS_LOWER + RUS_UPPER
POOL_ZH = _uniq(MANDARIN_COMMON)
POOL_HE = HEBREW
POOL_HI = DEVANAGARI
POOL_AR = ARABIC
POOL_ALL_S14 = POOL_DE + POOL_JP + POOL_RU + POOL_ZH
POOL_ALL_S5 = POOL_DE + POOL_JP + POOL_RU + POOL_ZH + POOL_HE + POOL_HI + POOL_AR


def seed_blocks_s14(s: str) -> int: return max(1, len(s) // 6)             # S1–S4: 256 Zeichen je 6
def seed_len_s5(master_len: int) -> int: return max(1, master_len) * 64     # S5: 64 Zeichen je 1


class _HashStream:
    """Deterministischer Zufallsstrom aus SHA-256(seed || zähler)."""
    def __init__(self, seed: bytes):
        self.seed = seed; self.ctr = 0; self.buf = bytearray()

    def _bytes(self, n: int) -> bytes:
        while len(self.buf) < n:
            self.buf += hashlib.sha256(self.seed + self.ctr.to_bytes(8, "big")).digest()
            self.ctr += 1
        out = bytes(self.buf[:n]); del self.buf[:n]
        return out

    def randbelow(self, n: int) -> int:
        limit = (1 << 32) - ((1 << 32) % n)          # Rejection Sampling -> kein Modulo-Bias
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
    pick = lambda pool, k: [pool[rnd.randbelow(len(pool))] for _ in range(max(0, k))]
    full = []
    for pool, k_each in guarantees:
        full += pick(pool, k_each)
    full += pick(pool_all, length - len(full))
    rnd.shuffle(full)
    return "".join(full)


def derive_long_seed_s14(master: str, label: str) -> str:
    blocks = seed_blocks_s14(master)
    g = 24 * blocks
    return derive_long_seed_generic(master, label, 256 * blocks, POOL_ALL_S14,
                                    [(POOL_DE, g), (POOL_JP, g), (POOL_RU, g), (POOL_ZH, g)])


def derive_long_seed_s5(master_s5: str, label: str) -> str:
    length = seed_len_s5(len(master_s5))
    k = max(1, length // 14)
    return derive_long_seed_generic(master_s5, label, length, POOL_ALL_S5,
                                    [(p, k) for p in (POOL_DE, POOL_JP, POOL_RU, POOL_ZH, POOL_HE, POOL_HI, POOL_AR)])


def derive_s14_seeds(master4: str) -> Tuple[str, str, str]:
    if not master4:
        raise ValueError("Master S1–S4 darf nicht leer sein.")
    return tuple(derive_long_seed_s14(master4, lab) for lab in ("S2-seed", "S3-seed", "S4-seed"))


def derive_s5_seed(master5: str) -> str:
    if not master5:
        raise ValueError("Master S5 darf nicht leer sein.")
    return derive_long_seed_s5(master5, "S5-seed")


# =====================================================================================================
# QWERTZ32 (Base32 mit eigenem Alphabet, ohne Padding-Zeichen)
# =====================================================================================================
QWERTZ32_ALPHABET = "qwertzuiopasdfghjklyxcvbnm234567"
_MAP32_DEC = {ch: i for i, ch in enumerate(QWERTZ32_ALPHABET)}


def b32_qwertz_encode(data: bytes) -> str:
    n = len(data) * 8
    if n == 0: return ""
    nchars = (n + 4) // 5
    v = int.from_bytes(data, "big") << (nchars * 5 - n)       # mit Null-Bits auf volle 5er-Gruppen
    return "".join(QWERTZ32_ALPHABET[(v >> (5 * (nchars - 1 - i))) & 31] for i in range(nchars))


def _b32_values(s: str, strip_foreign: bool) -> List[int]:
    vals = []
    for ch in s:
        v = _MAP32_DEC.get(ch)
        if v is not None:
            vals.append(v)
        elif ch.isspace() or strip_foreign:
            continue
        else:
            raise ValueError(f"Ungültiges QWERTZ32-Zeichen: {ch!r}")
    return vals


def _b32_unpack(vals: List[int]) -> Tuple[bytes, int, int]:
    nbits = 5 * len(vals); nbytes = nbits // 8; rest = nbits - 8 * nbytes
    v = 0
    for x in vals: v = (v << 5) | x
    data = (v >> rest).to_bytes(nbytes, "big") if nbytes else b""
    return data, rest, v & ((1 << rest) - 1)


def b32_qwertz_decode(s: str, *, strip_foreign: bool = False) -> bytes:
    """Tolerant: überzählige Rest-Bits werden verworfen."""
    return _b32_unpack(_b32_values(s, strip_foreign))[0]


def b32_qwertz_decode_strict(s: str) -> bytes:
    """Strikt (S6): nur Alphabet/Leerraum, kanonisch (Rest < 5 Bit und alle Rest-Bits 0)."""
    data, rest, restval = _b32_unpack(_b32_values(s, False))
    if rest >= 5 or restval:
        raise ValueError("nicht kanonisch")
    return data


# =====================================================================================================
# S1 (Lexikon)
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


def s1_encode(text: str) -> str:
    bad = sorted({ch for ch in text if ch in RESERVED_CHARS})
    if bad:
        raise ValueError("Der Text enthält reservierte Tropfen-Symbole, die beim Decodieren nicht von "
                         "verschlüsselten Zeichen unterscheidbar wären: " + " ".join(bad))
    out = []
    for ch in text:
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


def s1_decode(code: str) -> str:
    out = []; i = 0; n = len(code)
    while i < n:
        c = code[i]
        if c == SHIFT and i + 1 < n and code[i + 1] in DECODE_LET:
            out.append(_upper1(DECODE_LET[code[i + 1]])); i += 2; continue
        out.append(DECODE_LET.get(c) or DECODE_DIG.get(c) or c); i += 1
    return "".join(out)


# =====================================================================================================
# S2 (Symbol-Permutation)
# =====================================================================================================
@lru_cache(maxsize=8)
def s2_tables(seed: str):
    rnd = DetRandom(sha_int("S2|" + seed))
    L = LETTER_ALPHA[:]; rnd.shuffle(L)
    D = DIGIT_ALPHA[:]; rnd.shuffle(D)
    enc = {**dict(zip(LETTER_ALPHA, L)), **dict(zip(DIGIT_ALPHA, D))}
    dec = {v: k for k, v in enc.items()}
    return enc, dec


def s2_apply(code: str, seed: str) -> str:
    enc = s2_tables(seed)[0]
    return "".join(enc.get(c, c) for c in code)


def s2_revert(code: str, seed: str) -> str:
    dec = s2_tables(seed)[1]
    return "".join(dec.get(c, c) for c in code)


# =====================================================================================================
# Kalender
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


def cal_doy(active: bool, ts64: Optional[int]) -> int:
    """Tag im Jahr (1..366) oder 0, wenn der Kalender aus ist. Aktiv ohne Datum = Fehler (kein „heute“-Raten)."""
    if not active: return 0
    if ts64 is None:
        raise ValueError("Kalender ist aktiv, aber es ist kein Datum eingetragen.")
    return datetime.datetime.fromtimestamp(int(ts64), tz=datetime.timezone.utc).timetuple().tm_yday


def rotated_qwertz(active: bool, ts64: Optional[int]) -> List[str]:
    shift = cal_doy(active, ts64) % 26
    return QWERTZ[shift:] + QWERTZ[:shift]


# =====================================================================================================
# S3 (Symbol -> QWERTZ-Digraph, Kalender-Rotation)
# =====================================================================================================
_LETTER_SYMS = frozenset(LETTER_ALPHA)


class IntegrityError(ValueError):
    """Struktur passt nicht zu Master/Datum (oder Daten beschädigt)."""


@lru_cache(maxsize=16)
def _s3_tables_doy(seed3: str, doy: int):
    shift = doy % 26
    letters = QWERTZ[shift:] + QWERTZ[:shift]
    digraphs = [a + b for a in letters for b in letters]
    DetRandom(sha_int("S3|" + seed3)).shuffle(digraphs)
    enc = {sym: digraphs[i] for i, sym in enumerate(LETTER_ALPHA + DIGIT_ALPHA)}
    return enc, {v: k for k, v in enc.items()}


def s3_tables(seed3: str, active: bool, ts64: Optional[int]):
    return _s3_tables_doy(seed3, cal_doy(active, ts64))


def s3_apply(code: str, seed3: str, active: bool, ts64: Optional[int]) -> str:
    enc, _ = s3_tables(seed3, active, ts64)
    out = []; i = 0; n = len(code)
    while i < n:
        c = code[i]
        if c == SHIFT and i + 1 < n and code[i + 1] in _LETTER_SYMS:
            pair = enc[code[i + 1]]
            out.append(pair[0].upper() + pair[1]); i += 2; continue
        out.append(enc.get(c, c)); i += 1
    return "".join(out)


def s3_revert(text: str, seed3: str, active: bool, ts64: Optional[int], *, strict: bool = False) -> str:
    """strict=True: jede Buchstabenfolge muss vollständig aus gültigen Digraphen bestehen (sonst IntegrityError)."""
    _, dec = s3_tables(seed3, active, ts64)
    out = []; i = 0; n = len(text)
    while i < n:
        ch = text[i]
        if ch in _ASCII_LETTERS:
            if i + 1 < n and text[i + 1] in _ASCII_LETTERS:
                sym = dec.get((ch + text[i + 1]).lower())
                if sym is not None and not text[i + 1].isupper() and not (ch.isupper() and sym not in _LETTER_SYMS):
                    if ch.isupper(): out.append(SHIFT)
                    out.append(sym); i += 2; continue
            if strict:
                raise IntegrityError("S3: ungültiger Digraph")
        out.append(ch); i += 1
    return "".join(out)


# =====================================================================================================
# S4 (Feistel-PRP auf Buchstabenpaaren + Spaltentransposition + Maskierung/Expansion)
# =====================================================================================================
@lru_cache(maxsize=8)
def _s4_round_table(seed4: str) -> tuple:
    """F[r][R] = SHA-256(f"{R}|{c_r}")[0] mod 26 mit c_r = sha_int("S4A|A|seed4|r") – einmal statt pro Paar."""
    tab = []
    for r in range(8):
        c = sha_int(f"S4A|A|{seed4}|{r}")
        tab.append(tuple(sha256(f"{R}|{c}".encode("utf-8"))[0] % 26 for R in range(26)))
    return tuple(tab)


def split_letter_chunks(text: str):
    """Zerlegt in (ist_buchstabenfolge, segment); Buchstaben = nur ASCII a–z/A–Z."""
    buf = []; is_letters = None
    for ch in text:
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
           for i in range(0, len(seg) - 1, 2)]
    if len(seg) % 2:
        res.append((seg[-1].lower(), None, seg[-1].isupper(), False))
    return res


def pairs_to_text(pairs) -> str:
    out = []
    for a, b, au, bu in pairs:
        out.append(a.upper() if au else a)
        if b is not None: out.append(b.upper() if bu else b)
    return "".join(out)


def _s4_transpo_layout(n: int, seed4: str, doy: int):
    rnd = DetRandom(sha_int(f"S4B|B|{seed4}|n={n}|doy={doy}"))
    cols = 5 + rnd.randint(0, 4)
    rows = (n + cols - 1) // cols
    full_cols = n % cols or cols
    perm = list(range(cols)); rnd.shuffle(perm)
    heights = [rows if c < full_cols else rows - 1 for c in range(cols)]
    return cols, rows, full_cols, perm, heights


def _s4_transpose(real: list, seed4: str, doy: int) -> list:
    cols, rows, full_cols, perm, heights = _s4_transpo_layout(len(real), seed4, doy)
    return [real[r * cols + c] for c in perm for r in range(heights[c])]


def _s4_untranspose(real: list, seed4: str, doy: int) -> list:
    n = len(real)
    cols, rows, full_cols, perm, heights = _s4_transpo_layout(n, seed4, doy)
    columns = [None] * cols; pos = 0
    for c in perm:
        columns[c] = real[pos:pos + heights[c]]; pos += heights[c]
    return [columns[c][r] for r in range(rows) for c in range(cols if r < rows - 1 else full_cols)]


def s4_apply(text: str, seed4: str, active: bool, ts64: Optional[int]) -> str:
    if not text: return text
    alph = rotated_qwertz(active, ts64)
    L2I = {ch: i for i, ch in enumerate(alph)}
    doy = cal_doy(active, ts64)
    F = _s4_round_table(seed4)
    out_chunks = []
    for is_letters, seg in split_letter_chunks(text):
        if not is_letters: out_chunks.append(seg); continue
        pairs = chunk_to_pairs(seg)
        real = []; tail = []
        for a, b, au, bu in pairs:                                   # PRP (8 Feistel-Runden über Z_26)
            if b is None: tail.append((a, b, au, bu)); continue
            L, R = L2I[a], L2I[b]
            for r in range(8):
                L, R = R, (L + F[r][R]) % 26
            real.append((alph[L], alph[R], au, bu))
        if real:                                                     # Spaltentransposition
            real = _s4_transpose(real, seed4, doy)
        rndC = DetRandom(sha_int(f"S4C|C|{seed4}|doy={doy}"))        # Maske + Füllpaare
        expanded = []
        for a, b, au, _bu in real:
            k = 3 if rndC.random() >= 0.5 else 2
            mA = rndC.randrange(26); mB = rndC.randrange(26)
            expanded.append((alph[(L2I[a] + mA) % 26], alph[(L2I[b] + mB) % 26], au, k == 3))
            for _ in range(1, k):
                expanded.append((alph[rndC.randrange(26)], alph[rndC.randrange(26)], False, False))
        out_chunks.append(pairs_to_text(expanded + tail))
    return "".join(out_chunks)


def s4_revert(text: str, seed4: str, active: bool, ts64: Optional[int], *, strict: bool = False) -> str:
    """strict=True prüft alle Merkmale, die der Encoder deterministisch erzeugt (Füllpaar-Anzahl, Großschreibung
       der Füllpaare, kein Restzeichen) -> falscher Master/Datum fällt fast immer auf (IntegrityError)."""
    if not text: return text
    alph = rotated_qwertz(active, ts64)
    L2I = {ch: i for i, ch in enumerate(alph)}
    doy = cal_doy(active, ts64)
    F = _s4_round_table(seed4)
    out_chunks = []
    for is_letters, seg in split_letter_chunks(text):
        if not is_letters: out_chunks.append(seg); continue
        pairs = chunk_to_pairs(seg)
        rndC = DetRandom(sha_int(f"S4C|C|{seed4}|doy={doy}"))
        rec = []; tail = []; i = 0
        while i < len(pairs):
            a, b, au, bu = pairs[i]
            if b is None: tail.append(pairs[i]); i += 1; continue
            k_rnd = 3 if rndC.random() >= 0.5 else 2
            k = 3 if bu else 2
            mA = rndC.randrange(26); mB = rndC.randrange(26)
            rec.append((alph[(L2I[a] - mA) % 26], alph[(L2I[b] - mB) % 26], au, False))
            if strict:
                fill = pairs[i + 1:i + k]
                if k != k_rnd or len(fill) != k - 1 or any(p[1] is None or p[2] or p[3] for p in fill):
                    raise IntegrityError("S4: Struktur passt nicht")
            for _ in range(1, k): rndC.randrange(26); rndC.randrange(26)
            i += k
        if strict and tail:
            raise IntegrityError("S4: unerwartetes Restzeichen")
        if rec:
            rec = _s4_untranspose(rec, seed4, doy)
        final = []
        for a, b, au, bu in rec:
            L, R = L2I[a], L2I[b]
            for r in range(7, -1, -1):
                L, R = (R - F[r][L]) % 26, L
            final.append((alph[L], alph[R], au, False))
        out_chunks.append(pairs_to_text(final + tail))
    return "".join(out_chunks)


# =====================================================================================================
# S5 (XChaCha20-Poly1305, Schlüssel aus Master S5) – Format unverändert zu 2.0
# =====================================================================================================
S5_FAIL_MSG = "S5: Entschlüsselung fehlgeschlagen – Master S5 falsch oder Daten beschädigt."


def derive_xchacha_key(long_seed5: str) -> bytes:
    return kdf_argon2(long_seed5.encode("utf-8"), b"xchacha-key-s5", _KEYBYTES)


def _need_x():
    if not _HAS_X: raise RuntimeError("XChaCha20 benötigt: pip install pynacl  (oder: pip install cryptography)")


def s5_pack_payload(plain_utf8: bytes) -> bytes:
    pad_len = 8 + secrets.randbelow(57)              # gleichverteilt 8..64 (vorher ~1/8 aller Fälle exakt 8)
    return bytes([1, pad_len]) + secrets.token_bytes(pad_len) + plain_utf8


def s5_unpack_payload(p: bytes) -> bytes:
    if len(p) < 2: raise ValueError("S5-Payload zu kurz")
    if p[0] != 1: raise ValueError("S5-Version unbekannt")
    if len(p) < 2 + p[1]: raise ValueError("S5-Padding fehlerhaft")
    return p[2 + p[1]:]


def s5_encrypt_qwertz32(s4_text: str, long_seed5: Optional[str] = None, *, key: Optional[bytes] = None) -> str:
    _need_x()
    key = key or derive_xchacha_key(long_seed5)
    nonce = secrets.token_bytes(_NPUBBYTES)
    msg = s5_pack_payload(s4_text[::-1].encode("utf-8"))
    return b32_qwertz_encode(nonce + _xenc(msg, b"", nonce, key))


def s5_decrypt_qwertz32(qw32: str, long_seed5: Optional[str] = None, *, key: Optional[bytes] = None,
                        strip_foreign: bool = True) -> str:
    _need_x()
    raw = b32_qwertz_decode(qw32.lower(), strip_foreign=strip_foreign)
    if len(raw) <= _NPUBBYTES + 16: raise CryptoError("S5: Ciphertext zu kurz.")
    key = key or derive_xchacha_key(long_seed5)
    try:
        msg = _xdec(raw[_NPUBBYTES:], b"", raw[:_NPUBBYTES], key)
    except CryptoError:
        raise CryptoError(S5_FAIL_MSG) from None
    return s5_unpack_payload(msg).decode("utf-8")[::-1]


# =====================================================================================================
# S6 (Hochsicherheit, optional, STRIKT)
# =====================================================================================================
# v2 (Tropfen 2.1, wird geschrieben):
#   Geheimnis = SHA-512( Domain | len(NFKC-Passphrase) | Passphrase | [Schlüsseldatei-SHA-512] )
#   okm       = Argon2id(Geheimnis, Salt 32 B zufällig pro Nachricht; t=4, m=256 MiB, p=4) -> 64 B
#   Schlüssel = HKDF-SHA-512(okm, Kontext): k_aead (256 Bit), k_strom (256 Bit), k_mac (512 Bit) – unabhängig
#   Klartext  = 06 02 | Länge (4 B) | S5-Bytes | Nullen bis Vielfaches von 256 B (verbirgt die Länge)
#   Schicht 1 = Klartext XOR SHAKE256(k_strom | Nonce)                      (Keccak/SHA-3-Familie)
#   Schicht 2 = XChaCha20-Poly1305(Schicht 1, AAD = Kontext | Salt, Nonce 24 B zufällig)   (ARX-Familie)
#   Tag       = HMAC-SHA-512(k_mac, Kontext | Salt | Nonce | Chiffre), 32 B -> zweiter MAC + Key-Commitment
#   Ausgabe   = QWERTZ32( Salt | Nonce | Tag | Chiffre ) – keine Magic Bytes, kein Header
# Vertraulichkeit hält, solange EINE der beiden Chiffren hält; Integrität, solange Poly1305 ODER HMAC hält.
# Kein Public-Key-Verfahren -> Shor-Algorithmus nicht anwendbar; Grover halbiert die Bits: 256 -> 128 Bit.
# v1 (Tropfen 2.0) wird an der Länge erkannt ((len-72) mod 256 = 0 vs. (len-104) mod 256 = 0) und nur noch gelesen.
S6_ARGON_T = 4
S6_ARGON_M = 262144            # KiB = 256 MiB
S6_ARGON_P = 4
S6_BUCKET = 256
S6_SALT_LEN = 32
S6_TAG_LEN = 32
S6_CONTEXT = (b"Tropfen2.1/S6/v2|Argon2id;t=4;m=262144;p=4|HKDF-SHA512|"
              b"SHAKE256+XChaCha20-Poly1305|HMAC-SHA512-256")
_S6_HEAD = S6_SALT_LEN + _NPUBBYTES + S6_TAG_LEN                 # 88
S6V1_CONTEXT = b"Tropfen2.0/S6/v1"
S6V1_SALT_LEN = 16
S6V1_COMMIT_LEN = 16
_S6V1_HEAD = S6V1_SALT_LEN + _NPUBBYTES + S6V1_COMMIT_LEN       # 56
S6_MIN_BITS_NO_KEYFILE = 128
S6_FAIL_MSG = ("S6: Entschlüsselung fehlgeschlagen.\n"
               "(Falsche Passphrase/Schlüsseldatei, veränderte oder beschädigte Daten, oder Bits/Audio nicht exakt wie beim "
               "Encodieren. Im Hochsicherheitsmodus gibt es bewusst keine Auto-Korrektur und keine genaueren Hinweise.)")
S6_GEN_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"   # 57 Zeichen, ohne I/O/l/0/1
S6_GEN_GROUPS, S6_GEN_SIZE = 9, 5                                   # 45 Zeichen ≈ 262 Bit


def s6_generate_passphrase(groups: int = S6_GEN_GROUPS, size: int = S6_GEN_SIZE) -> str:
    return "-".join("".join(secrets.choice(S6_GEN_ALPHABET) for _ in range(size)) for _ in range(groups))


def s6_generated_bits(groups: int = S6_GEN_GROUPS, size: int = S6_GEN_SIZE) -> float:
    return groups * size * math.log2(len(S6_GEN_ALPHABET))


def s6_passphrase_bits(pw: str) -> float:
    """Exakt für erzeugte Passphrasen; sonst grobe, eher OPTIMISTISCHE Schätzung (Menschen wählen nicht zufällig)."""
    if not pw: return 0.0
    parts = pw.split("-")
    if len(parts) >= 2 and all(len(p) == S6_GEN_SIZE and all(c in S6_GEN_ALPHABET for c in p) for p in parts):
        return s6_generated_bits(len(parts))
    pool = 0
    if any(c.islower() for c in pw): pool += 26
    if any(c.isupper() for c in pw): pool += 26
    if any(c.isdigit() for c in pw): pool += 10
    if any((not c.isalnum()) and ord(c) < 128 for c in pw): pool += 33
    if any(ord(c) >= 128 for c in pw): pool += 200
    eff = len(set(pw)) + 0.5 * (len(pw) - len(set(pw)))
    runs = sum(1 for a, b in zip(pw, pw[1:]) if abs(ord(a) - ord(b)) <= 1)   # „abcd“, „1234“, „aaaa“ zählen wenig
    eff -= 0.5 * runs
    return max(0.0, eff) * math.log2(max(pool, 2))


def s6_check_passphrase(pw: str, has_keyfile: bool, forbidden: List[str]) -> Optional[str]:
    p = unicodedata.normalize("NFKC", pw)
    for f in forbidden:
        if f and p.casefold() == unicodedata.normalize("NFKC", f).casefold():
            return "S6: Die Passphrase darf nicht gleich einem Master S1–S5 sein."
    if has_keyfile:
        if len(p) < 8 or len(set(p)) < 5:
            return "S6: Mit Schlüsseldatei mindestens 8 Zeichen (mind. 5 verschiedene)."
        return None
    if len(p) < 20:
        return "S6: Passphrase zu kurz (mind. 20 Zeichen, oder zusätzlich eine Schlüsseldatei). „Zufällig erzeugen“ hilft."
    if len(set(p)) < 10:
        return "S6: Passphrase hat zu wenig verschiedene Zeichen (mind. 10)."
    if s6_passphrase_bits(p) < S6_MIN_BITS_NO_KEYFILE:
        return (f"S6: Passphrase zu schwach (Schätzung < {S6_MIN_BITS_NO_KEYFILE} Bit; für Quantenreserve nötig). "
                "Länger/zufälliger wählen, Schlüsseldatei benutzen oder „Zufällig erzeugen“.")
    return None


def s6_keyfile_digest(path: str) -> bytes:
    h = hashlib.sha512(); h.update(b"Tropfen2.0/S6/keyfile/v1"); size = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            size += len(chunk); h.update(chunk)
    if size < 32:
        raise ValueError("S6: Schlüsseldatei zu klein (mind. 32 Byte = 256 Bit).")
    return h.digest()


def s6_make_keyfile(path: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)   # gleich mit restriktiven Rechten anlegen
    with os.fdopen(fd, "wb") as f:
        f.write(secrets.token_bytes(64))


def s6_composite_secret(passphrase: str, keyfile_digest: Optional[bytes]) -> bytes:
    pw = unicodedata.normalize("NFKC", passphrase).encode("utf-8")
    h = hashlib.sha512()
    h.update(b"Tropfen2.0/S6/composite/v1")
    h.update(len(pw).to_bytes(4, "big")); h.update(pw)
    if keyfile_digest: h.update(b"\x01"); h.update(keyfile_digest)
    else: h.update(b"\x00")
    return h.digest()


def _s6_argon(secret: bytes, salt: bytes) -> bytes:
    if not _HAS_ARGON2:
        raise RuntimeError("Argon2id benötigt: pip install argon2-cffi  (oder: pip install cryptography)")
    try:
        return _argon2id_raw(secret, salt, S6_ARGON_T, S6_ARGON_M, S6_ARGON_P, 64)
    except Exception:
        raise RuntimeError("S6: Argon2id (256 MiB) konnte nicht ausgeführt werden – zu wenig Arbeitsspeicher?") from None


def hkdf_sha512(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    """HKDF nach RFC 5869 mit SHA-512."""
    prk = hmac.new(salt, ikm, hashlib.sha512).digest()
    out = b""; t = b""; i = 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha512).digest(); out += t; i += 1
    return out[:length]


def _s6v2_keys(secret: bytes, salt: bytes) -> Tuple[bytes, bytes, bytes]:
    okm = _s6_argon(secret, salt)
    k = lambda label, n: hkdf_sha512(okm, S6_CONTEXT, S6_CONTEXT + b"|" + label, n)
    return k(b"aead", 32), k(b"stream", 32), k(b"mac", 64)


def _xor(a: bytes, b: bytes) -> bytes:
    return (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(len(a), "big")


def _s6v2_stream(k_stream: bytes, nonce: bytes, n: int) -> bytes:
    return hashlib.shake_256(b"Tropfen2.1/S6/v2/shake-stream|" + k_stream + nonce).digest(n)


def _s6v2_seal(body: bytes, salt: bytes, nonce: bytes, keys) -> bytes:
    k_aead, k_stream, k_mac = keys
    c1 = _xor(body, _s6v2_stream(k_stream, nonce, len(body)))
    ct = _xenc(c1, S6_CONTEXT + salt, nonce, k_aead)
    tag = hmac.new(k_mac, S6_CONTEXT + salt + nonce + ct, hashlib.sha512).digest()[:S6_TAG_LEN]
    return salt + nonce + tag + ct


def _s6v2_open(raw: bytes, keys) -> bytes:
    """Liefert die inneren S5-Bytes oder wirft (ohne Details)."""
    k_aead, k_stream, k_mac = keys
    salt = raw[:S6_SALT_LEN]; nonce = raw[S6_SALT_LEN:S6_SALT_LEN + _NPUBBYTES]
    tag = raw[S6_SALT_LEN + _NPUBBYTES:_S6_HEAD]; ct = raw[_S6_HEAD:]
    exp = hmac.new(k_mac, S6_CONTEXT + salt + nonce + ct, hashlib.sha512).digest()[:S6_TAG_LEN]
    if not hmac.compare_digest(exp, tag): raise ValueError
    c1 = _xdec(ct, S6_CONTEXT + salt, nonce, k_aead)
    body = _xor(c1, _s6v2_stream(k_stream, nonce, len(c1)))
    if len(body) % S6_BUCKET or body[:2] != b"\x06\x02": raise ValueError
    n = int.from_bytes(body[2:6], "big")
    if 6 + n > len(body) or any(body[6 + n:]): raise ValueError
    return body[6:6 + n]


def s6_encrypt(s5_text: str, secret: bytes) -> str:
    _need_x()
    inner = b32_qwertz_decode_strict(s5_text)
    salt = secrets.token_bytes(S6_SALT_LEN); nonce = secrets.token_bytes(_NPUBBYTES)
    keys = _s6v2_keys(secret, salt)
    body = b"\x06\x02" + len(inner).to_bytes(4, "big") + inner
    body += b"\x00" * ((-len(body)) % S6_BUCKET)
    raw = _s6v2_seal(body, salt, nonce, keys)
    if _s6v2_open(raw, keys) != inner:                     # Selbsttest mit denselben Schlüsseln (kein 2. Argon2)
        raise RuntimeError("S6: interner Selbsttest fehlgeschlagen.")
    return b32_qwertz_encode(raw)


def _s6v1_open(raw: bytes, secret: bytes) -> bytes:
    salt = raw[:S6V1_SALT_LEN]; nonce = raw[S6V1_SALT_LEN:S6V1_SALT_LEN + _NPUBBYTES]
    commit = raw[S6V1_SALT_LEN + _NPUBBYTES:_S6V1_HEAD]; ct = raw[_S6V1_HEAD:]
    okm = _s6_argon(secret, salt)
    k_enc = hmac.new(okm, S6V1_CONTEXT + b"/enc", hashlib.sha512).digest()[:32]
    k_com = hmac.new(okm, S6V1_CONTEXT + b"/commit", hashlib.sha512).digest()
    try:
        exp = hmac.new(k_com, salt + nonce + ct, hashlib.sha256).digest()[:S6V1_COMMIT_LEN]
        if not hmac.compare_digest(exp, commit): raise ValueError
        body = _xdec(ct, S6V1_CONTEXT + salt, nonce, k_enc)
        if len(body) % S6_BUCKET or body[0] != 6: raise ValueError
        n = int.from_bytes(body[1:5], "big")
        if 5 + n > len(body) or any(body[5 + n:]): raise ValueError
        return body[5:5 + n]
    except Exception:
        raise ValueError(S6_FAIL_MSG) from None


def s6_format_version(raw_len: int) -> Optional[int]:
    if raw_len >= _S6_HEAD + 16 + S6_BUCKET and (raw_len - _S6_HEAD - 16) % S6_BUCKET == 0: return 2
    if raw_len >= _S6V1_HEAD + 16 + S6_BUCKET and (raw_len - _S6V1_HEAD - 16) % S6_BUCKET == 0: return 1
    return None


def s6_decrypt(text: str, secret: bytes) -> str:
    _need_x()
    try:
        raw = b32_qwertz_decode_strict(text)
        ver = s6_format_version(len(raw))
        if ver is None: raise ValueError
    except Exception:
        raise ValueError(S6_FAIL_MSG) from None
    if ver == 1:
        return b32_qwertz_encode(_s6v1_open(raw, secret))
    keys = _s6v2_keys(secret, raw[:S6_SALT_LEN])      # RuntimeError (Speicher) darf durch – hängt nicht vom Geheimnis ab
    try:
        return b32_qwertz_encode(_s6v2_open(raw, keys))
    except Exception:
        raise ValueError(S6_FAIL_MSG) from None


# =====================================================================================================
# Kette
# =====================================================================================================
def s14_encode(text: str, seed2: str, seed3: str, seed4: str, cal_active: bool, cal_ts64: Optional[int]) -> str:
    return s4_apply(s3_apply(s2_apply(s1_encode(text), seed2), seed3, cal_active, cal_ts64),
                    seed4, cal_active, cal_ts64)


def s14_decode(c4: str, seed2: str, seed3: str, seed4: str, cal_active: bool, cal_ts64: Optional[int],
               *, strict: bool = False) -> str:
    c3 = s4_revert(c4, seed4, cal_active, cal_ts64, strict=strict)
    c2 = s3_revert(c3, seed3, cal_active, cal_ts64, strict=strict)
    return s1_decode(s2_revert(c2, seed2))


S14_MISMATCH_MSG = ("S5/S6 sind korrekt entschlüsselt, aber S1–S4 passen nicht: "
                    "Master S1–S4 oder Kalender (an/aus, Datum) stimmt nicht mit dem Encodieren überein.")


def encode_chain(text: str, seed2: str, seed3: str, seed4: str,
                 cal_active: bool = False, cal_ts64: Optional[int] = None,
                 until: int = 5, long_seed5: Optional[str] = None, s6_secret: Optional[bytes] = None,
                 *, verify: bool = True) -> str:
    if until not in (4, 5, 6): raise ValueError("Bis Stufe muss 4, 5 oder 6 sein.")
    c4 = s14_encode(text, seed2, seed3, seed4, cal_active, cal_ts64)
    if verify and s14_decode(c4, seed2, seed3, seed4, cal_active, cal_ts64, strict=True) != text:
        raise RuntimeError("Selbsttest S1–S4 fehlgeschlagen – der Text wäre nicht exakt wiederherstellbar.")
    if until == 4: return c4
    if long_seed5 is None: raise ValueError("S5-Seed fehlt.")
    key5 = derive_xchacha_key(long_seed5)
    c5 = s5_encrypt_qwertz32(c4, key=key5)
    if verify and s5_decrypt_qwertz32(c5, key=key5, strip_foreign=False) != c4:
        raise RuntimeError("Selbsttest S5 fehlgeschlagen.")
    if until == 5: return c5
    if s6_secret is None: raise ValueError("S6-Geheimnis fehlt.")
    return s6_encrypt(c5, s6_secret)                      # prüft sich selbst


def decode_chain_ex(code: str, seed2: str, seed3: str, seed4: str,
                    cal_active: bool = False, cal_ts64: Optional[int] = None,
                    until: int = 5, long_seed5: Optional[str] = None, s6_secret: Optional[bytes] = None
                    ) -> Tuple[str, Optional[str]]:
    """Gibt (Klartext, Warnung|None) zurück. Passt die S1–S4-Struktur nicht, wird trotzdem (tolerant) decodiert
       und eine Warnung geliefert – so geht bei Grenzfällen nichts verloren und S6 muss nicht neu rechnen."""
    if until == 6:
        if long_seed5 is None: raise ValueError("S5-Seed fehlt.")
        if s6_secret is None: raise ValueError("S6-Geheimnis fehlt.")
        c5 = s6_decrypt(code, s6_secret)
        try:
            c4 = s5_decrypt_qwertz32(c5, long_seed5, strip_foreign=False)
        except CryptoError:
            raise ValueError("S6 war korrekt, aber S5 passt nicht (Master S5 prüfen).") from None
        mismatch = S14_MISMATCH_MSG
    elif until == 5:
        if long_seed5 is None: raise ValueError("S5-Seed fehlt.")
        c4 = s5_decrypt_qwertz32(code, long_seed5, strip_foreign=True)
        mismatch = S14_MISMATCH_MSG
    elif until == 4:
        c4 = code
        mismatch = ("Prüfung S1–S4 fehlgeschlagen: Master S1–S4/Kalender falsch oder Text beschädigt – "
                    "das Ergebnis ist vermutlich unbrauchbar.")
    else:
        raise ValueError("Bis Stufe muss 4, 5 oder 6 sein.")
    try:
        return s14_decode(c4, seed2, seed3, seed4, cal_active, cal_ts64, strict=True), None
    except IntegrityError:
        return s14_decode(c4, seed2, seed3, seed4, cal_active, cal_ts64, strict=False), mismatch


def decode_chain(code: str, seed2: str, seed3: str, seed4: str,
                 cal_active: bool = False, cal_ts64: Optional[int] = None,
                 until: int = 5, long_seed5: Optional[str] = None, s6_secret: Optional[bytes] = None,
                 *, strict: bool = True) -> str:
    """strict=True: IntegrityError, wenn S1–S4 nicht zu Master/Datum passen; sonst tolerant (wie 2.0)."""
    plain, warn = decode_chain_ex(code, seed2, seed3, seed4, cal_active, cal_ts64, until, long_seed5, s6_secret)
    if warn and strict: raise IntegrityError(warn)
    return plain


# =====================================================================================================
# Binär & WAV
# =====================================================================================================
_INV_TABLE = str.maketrans("01", "10")


def looks_like_bits(s: str) -> bool:
    """Nur 0/1 und Leerraum, mindestens 8 Bits."""
    t = "".join(s.split())
    return len(t) >= 8 and not t.strip("01")


def clean_bits(s: str) -> str:
    return "".join(ch for ch in s if ch in "01")


def to_binary(text: str) -> str:
    return "".join(f"{b:08b}" for b in text.encode("utf-8"))


def bits_to_bytes(bits: str) -> bytes:
    b = clean_bits(bits)
    n = len(b) // 8
    return int(b[:8 * n], 2).to_bytes(n, "big") if n else b""


def bit_invert(bits: str) -> str:
    return clean_bits(bits).translate(_INV_TABLE)


def apply_bit_ops(bits: str, inv: bool, rev: bool) -> str:
    """Invertieren und Umkehren vertauschen miteinander und sind selbstinvers -> dieselbe Funktion decodiert."""
    out = clean_bits(bits)
    if inv: out = out.translate(_INV_TABLE)
    if rev: out = out[::-1]
    return out


def bits_as_text(bits: str) -> Optional[str]:
    """Bits -> UTF-8-Text, wenn das exakt aufgeht (Länge Vielfaches von 8, gültiges UTF-8), sonst None."""
    b = clean_bits(bits)
    if not b or len(b) % 8: return None
    try:
        return bits_to_bytes(b).decode("utf-8")
    except UnicodeDecodeError:
        return None

_TC32 = "i" if array.array("i").itemsize == 4 else "l"

def check_audio_params(sr: int, bps: int, f0: float, f1: float) -> int:
    """Prüft die Audio-Einstellungen und gibt Samples pro Bit zurück."""
    if sr < 1000 or bps <= 0: raise ValueError("Audio: sr muss ≥ 1000 und bps > 0 sein.")
    if min(f0, f1) <= 0: raise ValueError("Audio: f0 und f1 müssen > 0 sein.")
    if max(f0, f1) >= sr / 2: raise ValueError("Audio: Frequenzen müssen unter sr/2 liegen.")
    if f0 == f1: raise ValueError("Audio: f0 und f1 müssen verschieden sein.")
    bit_samples = int(sr / bps)
    if bit_samples < 4: raise ValueError(f"Audio: bps zu hoch für sr={sr} (mind. 4 Samples pro Bit).")
    return bit_samples


def binary_to_wav(bits: str, sr: int, bps: int, f0: float, f1: float) -> bytes:
    bit_samples = check_audio_params(sr, bps, f0, f1)
    bits = clean_bits(bits)
    if not bits: raise ValueError("Audio: keine Bits.")
    pre = int(sr*0.1); post = int(sr*0.1)
    pcm = array.array("h", bytes(2 * pre))
    phase = 0.0; twopi = 2.0*math.pi; sin = math.sin
    for ch in bits:
        step = twopi*(f1 if ch == '1' else f0)/sr
        pcm.extend(int(sin(phase + step*(k+1))*16383.5) for k in range(bit_samples))
        phase = (phase + step*bit_samples) % twopi                # Phase läuft stetig weiter (kein Knacken)
    pcm.extend([0]*post)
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
    """Liest eine WAV als Mono-Folge (float, -1..1). strict=True: nur PCM 16 Bit Mono (S6)."""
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
    if not pcm: raise ValueError("WAV enthält keine Samples.")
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
    x, sr = read_wav_mono(path, strict=exact)          # Format-Strenge nur im exakten (S6-)Modus
    if sr_expected is not None and sr != sr_expected:
        raise ValueError("WAV: Abtastrate passt nicht zu den Einstellungen (strikter Modus).")
    bit_samples = check_audio_params(sr, bps, f0, f1)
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
    if len(x) < 1024: raise ValueError("WAV zu kurz.")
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

# =====================================================================================================
# Auto-Erkennung (Bit-Varianten, Offsets, Fehlerkorrektur per MAC)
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

def _s14_finish(c4: str, seed2, seed3, seed4, cal_active, cal_ts64) -> Tuple[str, Optional[str]]:
    try:
        return s14_decode(c4, seed2, seed3, seed4, cal_active, cal_ts64, strict=True), None
    except IntegrityError:
        return s14_decode(c4, seed2, seed3, seed4, cal_active, cal_ts64, strict=False), S14_MISMATCH_MSG


def _flip_candidates(by: bytes, tc, max_flips: int = 3, base: int = 18, limit: int = 40000):
    """Erzeugt Bitfehler-Korrekturen (Bytes), die NUR gültige QWERTZ32-Bytes ergeben, wahrscheinlichste zuerst.
       Ein gültiger S5-Text besteht ausschließlich aus Alphabet-Bytes -> billige Vorprüfung vor der MAC-Prüfung."""
    bad = [i for i, v in enumerate(by) if v not in _ALPHA_BYTES]
    if len(bad) > max_flips: return
    order = sorted(range(len(tc)), key=lambda i: tc[i])[:base]
    for bi in bad:                                       # alle Bits der kaputten Bytes sind Kandidaten
        order += [j for j in range(bi * 8, bi * 8 + 8) if j not in order]
    bad_set = set(bad); seen = 0
    for k in range(1, max_flips + 1):
        combos = sorted(itertools.combinations(order, k), key=lambda cb: sum(tc[i] for i in cb))
        for combo in combos:
            seen += 1
            if seen > limit: return
            touched = {j >> 3 for j in combo}
            if not bad_set <= touched: continue
            out = bytearray(by)
            for j in combo: out[j >> 3] ^= (0x80 >> (j & 7))
            if all(out[t] in _ALPHA_BYTES for t in touched):
                yield k, bytes(out)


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


def auto_decode_s5(cands, seed2, seed3, seed4, long_seed5, cal_active, cal_ts64, try_flips: bool = True,
                   max_seconds: float = 20.0):
    """cands: [(label, bits, conf|None)]. Probiert Kandidaten × Invertieren × Rückwärts × 8 Bit-Offsets;
       die Poly1305-Prüfsumme von S5 entscheidet. Danach: wahrscheinlichste Bitfehler (kleinste Konfidenz) umdrehen.
       Rückgabe: (Klartext, Info, Warnung|None)."""
    _need_x()
    key = derive_xchacha_key(long_seed5)                  # EINMAL ableiten (statt pro Versuch über einen Cache)

    def attempt(by: bytes) -> Optional[str]:
        try:
            return s5_decrypt_qwertz32(by.decode("latin1"), key=key, strip_foreign=True)
        except ValueError:                                # CryptoError, Payload-/UTF-8-Fehler
            return None

    ranked = []
    for label, bits, conf in cands:
        b = clean_bits(bits)
        for inv, rev in _COMBOS:
            for off in range(8):
                tb, tc = _transform_bits(b, conf, inv, rev, off)
                if len(tb) < 8 * 40: continue
                by = bits_to_bytes(tb)
                frac = _alpha_fraction(by)
                if conf is not None: ranked.append((frac, label, inv, rev, off, by, tc))
                if frac < 0.5: continue
                c4 = attempt(by)
                if c4 is not None:
                    plain, warn = _s14_finish(c4, seed2, seed3, seed4, cal_active, cal_ts64)
                    return plain, f"{label}: invert={inv}, rückwärts={rev}, offset={off}", warn
    if try_flips:
        ranked.sort(key=lambda r: -r[0])
        top, seen_bytes = [], set()
        for r in ranked:                                   # gleiche Bytes aus verschiedenen Kandidaten nur einmal
            if r[0] < 0.6 or len(top) == 3: break
            if r[5] not in seen_bytes: seen_bytes.add(r[5]); top.append(r)
        deadline = time.monotonic() + max_seconds
        for stage in (_flip_candidates, _flip_exhaustive):
            for frac, label, inv, rev, off, by, tc in top:
                for k, fixed in stage(by, tc):
                    if time.monotonic() > deadline: break
                    c4 = attempt(fixed)
                    if c4 is not None:
                        plain, warn = _s14_finish(c4, seed2, seed3, seed4, cal_active, cal_ts64)
                        return plain, f"{label}: invert={inv}, rückwärts={rev}, offset={off}, {k} Bitfehler korrigiert", warn
    raise ValueError("S5-Decode fehlgeschlagen (Auto: alle Bit-Varianten, Offsets, Fehlerkorrektur). "
                     "Master S5 / Stufe prüfen oder Audio zu stark gestört.")


def _s4_plausibility(by: bytes) -> float:
    try: t = by.decode("utf-8")
    except UnicodeDecodeError: return 0.0
    if not t: return 0.0
    letters = sum(1 for ch in t if ch in _ASCII_LETTERS)
    ok = sum(1 for ch in t if ch.isprintable() or ch in "\n\r\t")
    return 0.7*letters/len(t) + 0.3*ok/len(t)


def pick_s4_text(cands, man_inv: bool, man_rev: bool, auto: bool, validate=None):
    """Bis Stufe 4 gibt es keine Prüfsumme. Kandidaten werden nach Plausibilität sortiert; ist `validate`
       gegeben (strukturelle S1–S4-Prüfung mit Master/Datum), gewinnt der plausibelste GÜLTIGE Kandidat.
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
                found.append((_s4_plausibility(by), ci == 0 and off == 0, by, f"{label}: invert={inv}, rückwärts={rev}, offset={off}"))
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


# =====================================================================================================
# Aufträge (ohne GUI – testbar, laufen im Hintergrund-Thread)
# =====================================================================================================
DEFAULT_MASTER4 = "A1B2C3D4"
DEFAULT_MASTER5 = "DULLUNGEN"


def check_libs(until: int):
    if not _HAS_ARGON2:
        raise RuntimeError("Argon2id fehlt. Installiere: pip install argon2-cffi  (oder: pip install cryptography)")
    if until >= 5 and not _HAS_X:
        raise RuntimeError("S5/S6 nicht verfügbar. Installiere: pip install pynacl  (oder: pip install cryptography)")


def resolve_plaintext(raw: str, in_fmt: str) -> Tuple[str, str]:
    """Klartext fürs Encodieren bestimmen. in_fmt: 'auto' | 'text' | 'bin'. Rückgabe (Text, Hinweis)."""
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
        return t, "Eingabe sah nach Bits aus und wurde als Binär (UTF-8) gelesen – sonst Eingabe-Format „Text“ wählen"
    return raw, ""


def encode_job(p: dict) -> dict:
    raw = p["raw"]
    if not raw: raise ValueError("Eingabe ist leer.")
    text, note = resolve_plaintext(raw, p.get("in_fmt", "auto"))
    if not text: raise ValueError("Eingabe ist leer.")
    u = p["until"]; check_libs(u)
    s2, s3, s4 = derive_s14_seeds(p["master4"])
    long_s5 = derive_s5_seed(p["master5"]) if u >= 5 else None
    code = encode_chain(text, s2, s3, s4, p["cal_active"], p["cal_ts"], u, long_s5, p.get("s6_secret"))
    bits = apply_bit_ops(to_binary(code), p["inv"], p["rev"])
    wav = binary_to_wav(bits, p["sr"], p["bps"], p["f0"], p["f1"]) if p.get("out_fmt") == "wav" else None
    return {"code": code, "bits": bits, "wav": wav, "note": note}


def decode_job(p: dict) -> dict:
    raw = p["raw"]
    if not raw.strip(): raise ValueError("Eingabe ist leer.")
    u = p["until"]; check_libs(u)
    in_fmt = p.get("in_fmt", "auto")
    if in_fmt == "bin" and not looks_like_bits(raw):
        raise ValueError("Eingabe-Format „Binär“: nur 0/1 und Leerraum erlaubt (mind. 8 Bits).")
    is_bits = in_fmt == "bin" or (in_fmt == "auto" and looks_like_bits(raw))
    s2, s3, s4 = derive_s14_seeds(p["master4"])
    long_s5 = derive_s5_seed(p["master5"]) if u >= 5 else None
    cal, cal_ts = p["cal_active"], p["cal_ts"]
    res = {"bits": None, "info": "", "warn": None}

    if u == 6:              # STRIKT: genau die eingestellten Bit-Optionen, kein Raten, keine Offsets, keine Filter
        text = raw
        if is_bits:
            bits = apply_bit_ops(raw, p["inv"], p["rev"]); res["bits"] = bits
            if len(bits) % 8: raise ValueError(S6_FAIL_MSG)
            try: text = bits_to_bytes(bits).decode("ascii")
            except UnicodeDecodeError: raise ValueError(S6_FAIL_MSG) from None
        res["plain"], res["warn"] = decode_chain_ex(text, s2, s3, s4, cal, cal_ts, 6, long_s5, p["s6_secret"])
        res["info"] = "S6, strikt"
        return res

    if is_bits:
        cands = p.get("wav_cands") or [("Eingabe", clean_bits(raw), None)]
        res["bits"] = clean_bits(raw)
        if u == 5:
            res["plain"], info, res["warn"] = auto_decode_s5(cands, s2, s3, s4, long_s5, cal, cal_ts)
            res["info"] = "Auto-Bit: " + info
            return res
        validate = lambda t: s14_decode(t, s2, s3, s4, cal, cal_ts, strict=True)
        text, info, _ok = pick_s4_text(cands, p["inv"], p["rev"], p.get("auto_wav", True), validate=validate)
        res["info"] = info
    else:
        text = raw
    res["plain"], res["warn"] = decode_chain_ex(text, s2, s3, s4, cal, cal_ts, u, long_s5)
    return res


# =====================================================================================================
# GUI
# =====================================================================================================
_TkBase = tk.Tk if _HAS_TK else object


class App(_TkBase):
    def __init__(self):
        super().__init__()
        self.title("Tropfen 2.1 — S1–S6 + Binär & WAV")
        self.geometry("1100x820"); self.minsize(900, 560)
        self._wav_state = None            # {"primary": bits, "cands": [...]} nach WAV-Laden
        self._busy_flag = False
        self._buttons = []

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
        s5txt = f"S5/S6 (XChaCha20) ✅ [{_X_BACKEND}]" if _HAS_X else "S5/S6 (XChaCha20) ❌  (pip install pynacl)"
        a2txt = f"Argon2id ✅ [{_A2_BACKEND}]" if _HAS_ARGON2 else "Argon2id ❌  (pip install argon2-cffi)"
        ttk.Label(top, text=f"{s5txt}   |   {a2txt}").pack(side="left")
        ttk.Button(top, text="Hilfe", command=self.show_help).pack(side="right")

        inl = ttk.Frame(main); inl.pack(fill="x")
        ttk.Label(inl, text="Eingabe (Text/Code ODER Binär 0/1; WAV über „Laden…“):").pack(side="left")
        self.inFormat = tk.StringVar(value="auto")
        for key, lab in [("bin", "Binär"), ("text", "Text"), ("auto", "Auto")]:
            ttk.Radiobutton(inl, text=lab, value=key, variable=self.inFormat).pack(side="right", padx=4)
        ttk.Label(inl, text="Eingabe-Format:").pack(side="right", padx=4)
        self.input = tk.Text(main, height=6, wrap="word", font=("Segoe UI Emoji", 12), undo=True)
        self.input.pack(fill="x", pady=6)

        s14 = ttk.LabelFrame(main, text="Kette S1→S2→S3→S4 (nur Master; interne Ableitung)")
        s14.pack(fill="x", pady=4)
        ttk.Label(s14, text="Master S1–S4:").grid(row=0, column=0, sticky="e", padx=6, pady=4)
        self.master4 = tk.StringVar(value=DEFAULT_MASTER4)
        ttk.Entry(s14, textvariable=self.master4, width=24).grid(row=0, column=1, sticky="w")
        ttk.Label(s14, text="Seeds S2/S3/S4 werden intern erzeugt und NICHT angezeigt.").grid(row=0, column=2, columnspan=2, sticky="w", padx=8)

        s5f = ttk.LabelFrame(main, text="S5 (XChaCha20) – separater Master (langer Seed intern)")
        s5f.pack(fill="x", pady=4)
        ttk.Label(s5f, text="Master S5:").grid(row=0, column=0, sticky="e", padx=6, pady=4)
        self.master5 = tk.StringVar(value=DEFAULT_MASTER5)
        ttk.Entry(s5f, textvariable=self.master5, width=24).grid(row=0, column=1, sticky="w")
        ttk.Label(s5f, text="Langer S5-Seed wird intern erzeugt und NICHT angezeigt.").grid(row=0, column=2, columnspan=2, sticky="w", padx=8)

        # ---- S6 ----
        s6f = ttk.LabelFrame(main, text="S6 – Hochsicherheit v2 (optional, „Bis Stufe“ = 6): eigenes Geheimnis, STRIKT, quantenfest ausgelegt")
        s6f.pack(fill="x", pady=4)
        self.s6_pass = tk.StringVar(value=""); self.s6_pass2 = tk.StringVar(value="")
        self.s6_show = tk.BooleanVar(value=False); self.s6_keyfile = tk.StringVar(value="")
        self.s6_strength = tk.StringVar(value="")
        ttk.Label(s6f, text="Passphrase S6:").grid(row=0, column=0, sticky="e", padx=6, pady=3)
        self.e_s6a = ttk.Entry(s6f, textvariable=self.s6_pass, width=56, show="•")
        self.e_s6a.grid(row=0, column=1, sticky="w")
        cb = ttk.Checkbutton(s6f, text="anzeigen", variable=self.s6_show, command=self._toggle_s6_show)
        cb.grid(row=0, column=2, padx=6)
        b_gen = ttk.Button(s6f, text="Zufällig erzeugen", command=self.s6_generate)
        b_gen.grid(row=0, column=3, padx=6)
        ttk.Label(s6f, text="Bestätigen:").grid(row=1, column=0, sticky="e", padx=6, pady=3)
        self.e_s6b = ttk.Entry(s6f, textvariable=self.s6_pass2, width=56, show="•")
        self.e_s6b.grid(row=1, column=1, sticky="w")
        ttk.Label(s6f, textvariable=self.s6_strength).grid(row=1, column=2, columnspan=2, sticky="w", padx=6)
        ttk.Label(s6f, text="Schlüsseldatei (optional):").grid(row=2, column=0, sticky="e", padx=6, pady=3)
        self.e_kf = ttk.Entry(s6f, textvariable=self.s6_keyfile, width=56, state="readonly")
        self.e_kf.grid(row=2, column=1, sticky="w")
        kfb = ttk.Frame(s6f); kfb.grid(row=2, column=2, columnspan=2, sticky="w")
        b_kf1 = ttk.Button(kfb, text="Wählen…", command=self.s6_pick_keyfile); b_kf1.pack(side="left", padx=4)
        b_kf2 = ttk.Button(kfb, text="Neu erzeugen…", command=self.s6_new_keyfile); b_kf2.pack(side="left", padx=4)
        b_kf3 = ttk.Button(kfb, text="Entfernen", command=lambda: self.s6_keyfile.set("")); b_kf3.pack(side="left", padx=4)
        ttk.Label(s6f, text="Argon2id 256 MiB · Salt 256 Bit · Kaskade SHAKE256 + XChaCha20-Poly1305 · HMAC-SHA-512 · "
                            "Längen-Padding. Ohne Passphrase (und Schlüsseldatei) ist NICHTS wiederherstellbar.").grid(
            row=3, column=0, columnspan=4, sticky="w", padx=6, pady=2)
        self._s6_widgets = [self.e_s6a, self.e_s6b, cb, b_gen, b_kf1, b_kf2, b_kf3]
        self.s6_pass.trace_add("write", lambda *a: self._update_strength())
        self.s6_keyfile.trace_add("write", lambda *a: self._update_strength())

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
        ttk.Label(calf, text="Datum (YYYY-MM-DD oder DD.MM.YYYY; leer = heute beim Encodieren; beim Decodieren Pflicht):")\
            .pack(side="left", padx=6)
        self.cal_human = tk.StringVar(value="")
        ttk.Entry(calf, textvariable=self.cal_human, width=20).pack(side="left")

        fmt = ttk.LabelFrame(main, text="Ausgabe-Format"); fmt.pack(fill="x", pady=4)
        self.outFormat = tk.StringVar(value="text")
        for key, lab in [("text", "Text/Code"), ("bin", "Binär (0/1)"), ("wav", "Audio WAV")]:
            ttk.Radiobutton(fmt, text=lab, value=key, variable=self.outFormat).pack(side="left", padx=6)

        audio = ttk.LabelFrame(main, text="Audio (BFSK) & Bit-Optionen"); audio.pack(fill="x", pady=4)
        self.sr = tk.StringVar(value="48000")
        self.bps = tk.StringVar(value="1000")
        self.f0 = tk.StringVar(value="750")
        self.f1 = tk.StringVar(value="2500")
        for label, var in (("sr", self.sr), ("bps", self.bps), ("f0(0)", self.f0), ("f1(1)", self.f1)):
            frm = ttk.Frame(audio); frm.pack(side="left", padx=6)
            ttk.Label(frm, text=label).pack(anchor="w"); ttk.Entry(frm, textvariable=var, width=9).pack()
        self.auto_wav = tk.BooleanVar(value=True)
        self.chk_auto = ttk.Checkbutton(audio, text="WAV automatisch anpassen (Töne, Bitrate, Takt, Tempo, Format)", variable=self.auto_wav)
        self.chk_auto.pack(side="left", padx=14)

        opts = ttk.Frame(main); opts.pack(fill="x", pady=2)
        self.bitInvert = tk.BooleanVar(value=False)
        self.bitReverse = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text="Invertieren (1↔0)", variable=self.bitInvert).pack(side="left", padx=6)
        ttk.Checkbutton(opts, text="Rückwärts (Bits umkehren)", variable=self.bitReverse).pack(side="left", padx=6)

        btns = ttk.Frame(main); btns.pack(fill="x", pady=6)
        for txt, cmd in (("Encodieren", self.on_encode), ("Decodieren", self.on_decode),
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
        self.status_lbl = ttk.Label(main, textvariable=self.status, wraplength=1000, justify="left")
        self.status_lbl.pack(anchor="w", pady=4)

        self.until.trace_add("write", lambda *a: self._on_until())
        self._on_until(); self._update_strength()

    # ---- GUI-Helfer ----
    def _on_wheel(self, e):
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except Exception:
            w = None
        if isinstance(w, tk.Text): return
        up = (getattr(e, "num", None) == 4) or (getattr(e, "delta", 0) > 0)
        self._canvas.yview_scroll(-1 if up else 1, "units")

    def _until_val(self) -> int:
        try: return int(self.until.get())
        except Exception: return 5

    def _on_until(self):
        s6 = (self._until_val() == 6)
        for w in self._s6_widgets:
            w.configure(state=("normal" if s6 else "disabled"))
        self.e_kf.configure(state=("readonly" if s6 else "disabled"))
        self.chk_auto.configure(state=("disabled" if s6 else "normal"))
        self.mode_note.set("S6 aktiv: STRIKTER Modus – keine Auto-Korrektur (Bits/Audio müssen exakt stimmen)." if s6 else "")

    def _toggle_s6_show(self):
        ch = "" if self.s6_show.get() else "•"
        self.e_s6a.configure(show=ch); self.e_s6b.configure(show=ch)

    def _update_strength(self):
        pw = self.s6_pass.get()
        if not pw:
            self.s6_strength.set("(Bestätigung nur beim Encodieren nötig)"); return
        bits = s6_passphrase_bits(unicodedata.normalize("NFKC", pw))
        kf = " + Schlüsseldatei" if self.s6_keyfile.get().strip() else ""
        self.s6_strength.set(f"Stärke (Schätzung): ≈{bits:.0f} Bit{kf}")

    def s6_generate(self):
        pw = s6_generate_passphrase()
        self.s6_pass.set(pw); self.s6_pass2.set(pw)
        self.s6_show.set(True); self._toggle_s6_show()
        self._set_status(f"S6-Passphrase erzeugt (≈{s6_generated_bits():.0f} Bit) – JETZT sicher notieren "
                         "(ohne sie ist nichts mehr lesbar).")

    def s6_pick_keyfile(self):
        fp = filedialog.askopenfilename(title="Schlüsseldatei wählen")
        if fp: self.s6_keyfile.set(fp)

    def s6_new_keyfile(self):
        fp = filedialog.asksaveasfilename(title="Neue Schlüsseldatei speichern", defaultextension=".key",
                                          filetypes=[("Schlüsseldatei", ".key"), ("Alle Dateien", "*.*")])
        if not fp: return
        try:
            s6_make_keyfile(fp)
        except OSError as e:
            messagebox.showerror("Schlüsseldatei", f"Konnte nicht gespeichert werden:\n{e}"); return
        self.s6_keyfile.set(fp)
        messagebox.showinfo("Schlüsseldatei", "Neue Schlüsseldatei (64 Zufallsbytes = 512 Bit) gespeichert.\n\n"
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

    def _num(self, var, name: str, typ):
        try:
            v = typ(str(var.get()).strip().replace(",", "."))
        except ValueError:
            raise ValueError(f"Audio: „{name}“ ist keine gültige Zahl.") from None
        return v

    def _collect(self, encode: bool) -> dict:
        """Liest ALLE Eingaben im GUI-Thread und prüft sie (der Hintergrund-Thread fasst Tk nicht an)."""
        u = self._until_val()
        cal_active = self.cal_active.get()
        if cal_active and encode and not self.cal_human.get().strip():
            self.cal_human.set(datetime.date.today().strftime("%Y-%m-%d"))
        cal_ts = parse_human_date(self.cal_human.get()) if cal_active else None
        if cal_active and cal_ts is None:
            raise ValueError("Kalender ist aktiv: bitte dasselbe Datum eintragen, das beim Encodieren benutzt wurde.")
        p = {
            "raw": self.input.get("1.0", "end-1c"), "in_fmt": self.inFormat.get(), "until": u,
            "master4": self.master4.get(), "master5": self.master5.get(),
            "cal_active": cal_active, "cal_ts": cal_ts,
            "inv": self.bitInvert.get(), "rev": self.bitReverse.get(),
            "out_fmt": self.outFormat.get(), "auto_wav": self.auto_wav.get() and u != 6,
            "sr": self._num(self.sr, "sr", int), "bps": self._num(self.bps, "bps", int),
            "f0": self._num(self.f0, "f0", float), "f1": self._num(self.f1, "f1", float),
        }
        if not p["master4"]: raise ValueError("Master S1–S4 darf nicht leer sein.")
        if u >= 5 and not p["master5"]: raise ValueError("Master S5 darf nicht leer sein.")
        if encode and p["out_fmt"] == "wav":
            check_audio_params(p["sr"], p["bps"], p["f0"], p["f1"])
        p["s6_secret"] = self.get_s6_secret(encode) if u == 6 else None
        st = self._wav_state
        p["wav_cands"] = st["cands"] if (st and not encode and st["primary"] == clean_bits(p["raw"])) else None
        return p

    def _default_master_hint(self, p: dict) -> str:
        weak = []
        if p["master4"] == DEFAULT_MASTER4: weak.append("S1–S4")
        if p["until"] >= 5 and p["master5"] == DEFAULT_MASTER5: weak.append("S5")
        return (f"  ⚠ Standard-Master {'/'.join(weak)} aktiv – öffentlich bekannt, schützt nicht." if weak else "")

    def _set_status(self, msg: str, level: str = "ok"):
        self.status.set(msg)
        try: self.status_lbl.configure(foreground={"ok": "", "warn": "#b35900", "err": "#a00000"}[level])
        except Exception: pass

    def _set_text(self, widget, s: str):
        widget.delete("1.0", "end"); widget.insert("1.0", s)

    def _run_bg(self, busy_msg: str, work, done):
        """work() läuft im Hintergrund (rechnet nur), done(result, error) danach im GUI-Thread."""
        if self._busy_flag: return
        self._busy_flag = True
        for b in self._buttons: b.configure(state="disabled")
        self._set_status(busy_msg)
        self.configure(cursor="watch")
        box = {}

        def runner():
            try: box["ok"] = work()
            except Exception as e: box["err"] = e
        th = threading.Thread(target=runner, daemon=True); th.start()

        def poll():
            if th.is_alive():
                self.after(40, poll); return
            self._busy_flag = False
            for b in self._buttons: b.configure(state="normal")
            self.configure(cursor="")
            done(box.get("ok"), box.get("err"))
        self.after(40, poll)

    # ---- Aktionen ----
    def on_encode(self):
        try:
            p = self._collect(encode=True)
        except Exception as e:
            messagebox.showerror("Fehler (Encodieren)", str(e)); return

        def done(res, err):
            if err is not None:
                self._set_status("Encodieren fehlgeschlagen.", "err")
                messagebox.showerror("Fehler (Encodieren)", str(err)); return
            self._wav_state = None
            self._set_text(self.binbuf, res["bits"])
            fmt = p["out_fmt"]
            self._set_text(self.output, res["bits"] if fmt == "bin" else res["code"])
            note = (f" ({res['note']})" if res["note"] else "") + self._default_master_hint(p)
            if fmt == "wav":
                fp = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV", ".wav")])
                if not fp:
                    self._set_status("Encodiert – WAV nicht gespeichert (abgebrochen)." + note, "warn"); return
                try:
                    with open(fp, "wb") as f: f.write(res["wav"])
                except OSError as e:
                    messagebox.showerror("WAV speichern", str(e)); return
                self._set_status("Encodiert, Selbsttest OK, WAV gespeichert." + note, "warn" if "⚠" in note else "ok")
            else:
                self._set_status(f"Encodiert ({'Binär' if fmt == 'bin' else 'Text'}), Selbsttest OK." + note,
                                 "warn" if "⚠" in note else "ok")
        self._run_bg("Rechne (Argon2" + (", S6 256 MiB" if p["until"] == 6 else "") + ") …",
                     lambda: encode_job(p), done)

    def on_decode(self):
        try:
            p = self._collect(encode=False)
        except Exception as e:
            messagebox.showerror("Fehler (Decodieren)", str(e)); return

        def done(res, err):
            if err is not None:
                self._set_status("Decodieren fehlgeschlagen.", "err")
                messagebox.showerror("Fehler (Decodieren)", str(err)); return
            if res["bits"] is not None: self._set_text(self.binbuf, res["bits"])
            self._set_text(self.output, res["plain"])
            info = f" ({res['info']})" if res["info"] else ""
            if res["warn"]:
                self._set_status("⚠ " + res["warn"] + info, "warn")
                messagebox.showwarning("Decodiert – Prüfung fehlgeschlagen", res["warn"])
            else:
                self._set_status("Decodiert, Prüfung OK." + info + self._default_master_hint(p))
        self._run_bg("Rechne (Argon2 / Auto-Anpassung) …", lambda: decode_job(p), done)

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
            with open(fp, "w", encoding="utf-8", newline="") as f: f.write(s)
        except OSError as e:
            messagebox.showerror("Speichern", str(e)); return
        self._set_status("Gespeichert.")

    def load_in(self):
        fp = filedialog.askopenfilename(filetypes=[("Text/WAV", ".txt .wav"), ("Alle Dateien", "*.*")])
        if not fp: return
        if not fp.lower().endswith(".wav"):
            try:
                with open(fp, "r", encoding="utf-8-sig", newline="") as f: txt = f.read()
            except (OSError, UnicodeDecodeError) as e:
                messagebox.showerror("Laden fehlgeschlagen", str(e)); return
            self._set_text(self.input, txt); self._wav_state = None
            self._set_status("Text geladen."); return
        strict = (self._until_val() == 6)
        auto = self.auto_wav.get() and not strict
        try:
            sr, bps = self._num(self.sr, "sr", int), self._num(self.bps, "bps", int)
            f0, f1 = self._num(self.f0, "f0", float), self._num(self.f1, "f1", float)
        except ValueError as e:
            messagebox.showerror("Laden fehlgeschlagen", str(e)); return

        def done(res, err):
            if err is not None:
                self._set_status("WAV laden fehlgeschlagen.", "err")
                messagebox.showerror("Laden fehlgeschlagen", str(err)); return
            cands, info, rep = res
            bits = clean_bits(cands[0][1])
            self._set_text(self.input, bits); self._set_text(self.binbuf, bits)
            self.inFormat.set("auto")
            self._wav_state = {"primary": bits, "cands": cands}
            if rep:      # gemessene Werte in die Felder übernehmen
                self.sr.set(str(int(rep["sr"]))); self.bps.set(str(int(rep.get("bps_field", round(rep["bps"])))))
                lo_, hi_ = rep["f_lo"], rep["f_hi"]
                if f0 <= f1: self.f0.set(f"{lo_:.1f}"); self.f1.set(f"{hi_:.1f}")
                else: self.f0.set(f"{hi_:.1f}"); self.f1.set(f"{lo_:.1f}")
            self._set_status("WAV→Binär geladen. " + info)
        self._run_bg("Analysiere Audio …",
                     lambda: wav_load(fp, auto, sr if strict else None, bps, f0, f1, strict_exact=strict), done)

    def show_help(self):
        t = tk.Toplevel(self); t.title("Hilfe — Tropfen 2.1"); t.geometry("940x800")
        txt = tk.Text(t, wrap="word"); txt.pack(fill="both", expand=True)
        txt.insert("1.0", HELP_TEXT); txt.configure(state="disabled")


HELP_TEXT = r"""
TROPFEN 2.1 – HILFE

1) Was ist das?
   • Eine Geheim-Schreibmaschine. Sie macht aus normalem Text mehrere Schichten Geheimtext (S1–S6).
   • Sie kann als normale Zeichen, als 0/1-Bits oder als Ton (WAV) arbeiten.

2) Die Schichten
   • S1: Buchstaben/Ziffern → Symbole.   • S2: Symbole werden gemischt (nach Seed).
   • S3: Symbole → QWERTZ-Doppelbuchstaben; Kalender-Shift kann verschieben.
   • S4: Feistel-Mischung der Buchstabenpaare, Spaltentausch, Maske + Füllpaare.
     S1–S4 sind Verschleierung, KEINE moderne Verschlüsselung – die Sicherheit kommt von S5/S6.
   • S5: XChaCha20-Poly1305 (Schlüssel aus Master S5). Ergebnis: QWERTZ32-Kette (qwertz… und 234567).
   • S6 (optional, „Bis Stufe“ = 6): Hochsicherheit, siehe unten.
   • Kalender AUS = Datum spielt keine Rolle. AN = Encodieren und Decodieren brauchen dasselbe Datum
     (beim Encodieren wird bei leerem Feld das heutige Datum eingetragen; beim Decodieren ist es Pflicht).
   • Nach jedem Encodieren läuft ein Selbsttest. Beim Decodieren wird geprüft, ob S1–S4 zu Master/Datum
     passen – sonst kommt eine Warnung statt stillem Zeichensalat.

3) S6 – Hochsicherheit v2 („quantenfest“ ausgelegt)
   • Eigene Passphrase (mind. 20 Zeichen und ≈128 Bit Schätzung, oder kürzer MIT Schlüsseldatei).
     „Zufällig erzeugen“ macht eine mit ≈262 Bit. Schlüsseldatei („Neu erzeugen…“) = 512 Bit Zufall.
   • Argon2id 256 MiB (4 Durchläufe), ZUFÄLLIGES 256-Bit-Salt pro Nachricht → jede Ausgabe sieht anders aus.
   • Zwei unabhängige Chiffren hintereinander: SHAKE256 (SHA-3/Keccak) und XChaCha20-Poly1305,
     dazu HMAC-SHA-512 (256-Bit-Tag, Key-Commitment). Bricht eine Familie, schützt die andere.
   • Quantencomputer: Shor (bricht RSA/ECC) ist hier nicht anwendbar – S6 hat keinen Public-Key-Teil.
     Grover halbiert die Schlüsselstärke: 256 Bit → 128 Bit, das gilt als sicher. Die Schwachstelle ist eine
     schwache Passphrase – darum die strengeren Regeln.
   • STRIKT: keine Auto-Korrektur. Bit-Optionen, Abtastrate, bps, f0/f1 müssen exakt wie beim Encodieren
     sein; bei jedem Fehler kommt nur eine allgemeine Meldung.
   • Alte S6-Nachrichten (Tropfen 2.0, v1) werden automatisch erkannt und weiterhin entschlüsselt.
   • Passphrase/Schlüsseldatei verloren = Daten für immer weg. Es gibt keine Hintertür.
   • Grenzen: Python kann den Arbeitsspeicher nicht sicher löschen; gegen Schadsoftware auf dem PC hilft
     keine Verschlüsselung.

4) WAV: automatische Anpassung (Stufe 4 und 5)
   • Beim Laden misst Tropfen selbst: Abtastrate, beide Töne, Bitrate, Takt-Versatz, leichte Tempo-Abweichung,
     Lautstärke/Stille, Mono/Stereo, 8/16/24/32-Bit/Float. Gemessene Werte werden in die Felder eingetragen.
   • Beim Decodieren werden Invertierung, Rückwärts, Bit-Versatz und mehrere Rasterungen automatisch probiert;
     bei S5 entscheidet die Prüfsumme. Bis zu 3 Bitfehler durch Rauschen werden (wenn möglich) korrigiert.
   • Abschaltbar mit dem Haken „WAV automatisch anpassen“. Bei S6 immer aus.

5) Eingabe-Format
   • Auto: reine 0/1-Folgen (Vielfaches von 8, gültiges UTF-8) gelten als Bits, alles andere als Text.
   • Text / Binär: erzwingt die Deutung (z. B. um den Text „01000001“ selbst zu verschlüsseln).

6) Zum Laufen bringen
   • Python (Windows): python.org, „Add Python to PATH“ ankreuzen.
   • Pakete:  python -m pip install pynacl argon2-cffi      (alternativ reicht: pip install cryptography)

7) Standard-Werte
   • Master S1–S4: A1B2C3D4, Master S5: DULLUNGEN (öffentlich bekannt – bitte ändern!), Kalender AUS.
   • Audio: sr=48000, bps=1000, f0=750, f1=2500.
"""


if __name__ == "__main__":
    if not _HAS_TK:
        sys.exit("tkinter fehlt – unter Linux z. B.: sudo apt install python3-tk")
    try:
        App().mainloop()
    except Exception:
        import traceback
        root = tk.Tk(); root.withdraw()
        messagebox.showerror("Startfehler", traceback.format_exc())
