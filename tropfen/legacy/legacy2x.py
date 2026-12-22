"""Daten-Schicht (Altformate): NUR LESEN von Tropfen-2.0/2.1-Nachrichten (alte Stufen S1–S6)."""
import datetime, hashlib, hmac, unicodedata
from typing import List, Optional, Tuple
from tropfen import resources
from tropfen.core.backends import _HAS_ARGON2, _KEYBYTES, _NPUBBYTES, _argon2id_raw, _xdec
from tropfen.core.kdf import _argon2id
from tropfen.core.primitives import _secret_cache, _xor, hkdf_sha512, sha256, sha_int
from tropfen.core.s1 import (DIGIT_ALPHA, LETTER_ALPHA, QWERTZ, SHIFT, _ASCII_LETTERS, _LETTER_SYMS, chunk_to_pairs,
    lex_decode, pairs_to_text, split_letter_chunks)
from tropfen.errors import CryptoError, IntegrityError


# =====================================================================================================
# ALTFORMAT Tropfen 2.0 / 2.1 – NUR LESEN, VOM NEUEN CODE GETRENNT
#   alte Stufe 4 (S1–S4) -> heute S1, alte Stufe 5 -> heute S2, alte Stufe 6 (v1/v2) -> heute S3.
#   Unveränderter, getesteter 2.1-Code (bit-identisch zu 2.0); er wird nur zum Entschlüsseln alter Nachrichten
#   benutzt und automatisch gewählt, wenn das neue Format nicht passt. Neue Nachrichten entstehen nie in diesem Format.
#   ACHTUNG: enthält den Mersenne-Twister (aus 624 Ausgaben vollständig rekonstruierbar) und ältere Argon2-Werte.
#   Wird NIE zum Verschlüsseln benutzt – nur, um alte Nachrichten weiter lesen zu können.
# =====================================================================================================
@_secret_cache(maxsize=16)
def alt_kdf_argon2(secret: bytes, salt: bytes, length: int,
               time_cost: int = 2, memory_cost: int = 102400, parallelism: int = 8) -> bytes:
    """Altformat: Argon2id der alten Stufen 1–5 (feste Salts, deterministisch, gecacht)."""
    if not _HAS_ARGON2:
        raise RuntimeError("Argon2id benötigt: pip install argon2-cffi")
    with resources.kdf_slot("chain_alt", "kdf:alt", f"Altformat-Ableitung (Argon2id {memory_cost >> 10} MiB)",
                            memory_cost << 10):
        return _argon2id_raw(secret, salt, time_cost, memory_cost, parallelism, length)


@_secret_cache(maxsize=64)
def _alt_mt_initial_state(seed: int) -> tuple:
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


@_secret_cache(maxsize=64)
def _alt_mt_first_block(seed: int) -> tuple:
    mt = list(_alt_mt_initial_state(seed)); AltDetRandom._twist_list(mt)
    return tuple(mt)


class AltDetRandom:
    """Mersenne-Twister wie random.Random(seed:int) – random(), randrange(n), randint(a,b), shuffle()
    liefern dieselben Werte (per Test gegen random.Random geprüft), hängen aber nicht von der Python-Version ab.
    NICHT kryptographisch – wird nur für die (kompatiblen) Tabellen von S2–S4 benutzt."""
    __slots__ = ("mt", "idx")

    def __init__(self, seed: int):
        self.mt = list(_alt_mt_first_block(seed)); self.idx = 0      # erster Block vorberechnet & gecacht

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
        if not 0 < k <= 32: raise ValueError("AltDetRandom: n außerhalb 1..2^32")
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


def alt_seed_blocks_s14(s: str) -> int: return max(1, len(s) // 6)             # S1–S4: 256 Zeichen je 6


def alt_seed_len_s5(master_len: int) -> int: return max(1, master_len) * 64     # S5: 64 Zeichen je 1


class _AltHashStream:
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


def alt_derive_long_seed_generic(master: str, label: str, length: int, pool_all: str,
                             guarantees: List[tuple]) -> str:
    rnd = _AltHashStream(alt_kdf_argon2((label + "|" + master).encode("utf-8"), b"seed-rng", 64))
    pick = lambda pool, k: [pool[rnd.randbelow(len(pool))] for _ in range(max(0, k))]
    full = []
    for pool, k_each in guarantees:
        full += pick(pool, k_each)
    full += pick(pool_all, length - len(full))
    rnd.shuffle(full)
    return "".join(full)


def alt_derive_long_seed_s14(master: str, label: str) -> str:
    blocks = alt_seed_blocks_s14(master)
    g = 24 * blocks
    return alt_derive_long_seed_generic(master, label, 256 * blocks, POOL_ALL_S14,
                                    [(POOL_DE, g), (POOL_JP, g), (POOL_RU, g), (POOL_ZH, g)])


def alt_derive_long_seed_s5(master_s5: str, label: str) -> str:
    length = alt_seed_len_s5(len(master_s5))
    k = max(1, length // 14)
    return alt_derive_long_seed_generic(master_s5, label, length, POOL_ALL_S5,
                                    [(p, k) for p in (POOL_DE, POOL_JP, POOL_RU, POOL_ZH, POOL_HE, POOL_HI, POOL_AR)])


def alt_derive_s14_seeds(master4: str) -> Tuple[str, str, str]:
    if not master4:
        raise ValueError("Master S1–S4 darf nicht leer sein.")
    return tuple(alt_derive_long_seed_s14(master4, lab) for lab in ("S2-seed", "S3-seed", "S4-seed"))


def alt_derive_s5_seed(master5: str) -> str:
    if not master5:
        raise ValueError("Master S5 darf nicht leer sein.")
    return alt_derive_long_seed_s5(master5, "S5-seed")


@_secret_cache(maxsize=8)
def alt_s2_tables(seed: str):
    rnd = AltDetRandom(sha_int("S2|" + seed))
    L = LETTER_ALPHA[:]; rnd.shuffle(L)
    D = DIGIT_ALPHA[:]; rnd.shuffle(D)
    enc = {**dict(zip(LETTER_ALPHA, L)), **dict(zip(DIGIT_ALPHA, D))}
    dec = {v: k for k, v in enc.items()}
    return enc, dec


def alt_s2_revert(code: str, seed: str) -> str:
    dec = alt_s2_tables(seed)[1]
    return "".join(dec.get(c, c) for c in code)


def alt_cal_doy(active: bool, ts64: Optional[int]) -> int:
    """Tag im Jahr (1..366) oder 0, wenn der Kalender aus ist. Aktiv ohne Datum = Fehler (kein „heute“-Raten)."""
    if not active: return 0
    if ts64 is None:
        raise ValueError("Kalender ist aktiv, aber es ist kein Datum eingetragen.")
    tag = datetime.date(1970, 1, 1).toordinal() + int(ts64) // 86400       # (3.9.7) wie s1.cal_day: auch vor 1970 unter Windows
    if not 1 <= tag <= datetime.date(9999, 12, 31).toordinal():
        raise ValueError("Kalender: Datum außerhalb von Jahr 1 bis 9999.")
    return datetime.date.fromordinal(tag).timetuple().tm_yday


def alt_rotated_qwertz(active: bool, ts64: Optional[int]) -> List[str]:
    shift = alt_cal_doy(active, ts64) % 26
    return QWERTZ[shift:] + QWERTZ[:shift]


@_secret_cache(maxsize=16)
def _alt_s3_tables_doy(seed3: str, doy: int):
    shift = doy % 26
    letters = QWERTZ[shift:] + QWERTZ[:shift]
    digraphs = [a + b for a in letters for b in letters]
    AltDetRandom(sha_int("S3|" + seed3)).shuffle(digraphs)
    enc = {sym: digraphs[i] for i, sym in enumerate(LETTER_ALPHA + DIGIT_ALPHA)}
    return enc, {v: k for k, v in enc.items()}


def alt_s3_tables(seed3: str, active: bool, ts64: Optional[int]):
    return _alt_s3_tables_doy(seed3, alt_cal_doy(active, ts64))


def alt_s3_revert(text: str, seed3: str, active: bool, ts64: Optional[int], *, strict: bool = False) -> str:
    """strict=True: jede Buchstabenfolge muss vollständig aus gültigen Digraphen bestehen (sonst IntegrityError)."""
    _, dec = alt_s3_tables(seed3, active, ts64)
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


@_secret_cache(maxsize=8)
def _alt_s4_round_table(seed4: str) -> tuple:
    """F[r][R] = SHA-256(f"{R}|{c_r}")[0] mod 26 mit c_r = sha_int("S4A|A|seed4|r") – einmal statt pro Paar."""
    tab = []
    for r in range(8):
        c = sha_int(f"S4A|A|{seed4}|{r}")
        tab.append(tuple(sha256(f"{R}|{c}".encode("utf-8"))[0] % 26 for R in range(26)))
    return tuple(tab)


def _alt_s4_transpo_layout(n: int, seed4: str, doy: int):
    rnd = AltDetRandom(sha_int(f"S4B|B|{seed4}|n={n}|doy={doy}"))
    cols = 5 + rnd.randint(0, 4)
    rows = (n + cols - 1) // cols
    full_cols = n % cols or cols
    perm = list(range(cols)); rnd.shuffle(perm)
    heights = [rows if c < full_cols else rows - 1 for c in range(cols)]
    return cols, rows, full_cols, perm, heights


def _alt_s4_untranspose(real: list, seed4: str, doy: int) -> list:
    n = len(real)
    cols, rows, full_cols, perm, heights = _alt_s4_transpo_layout(n, seed4, doy)
    columns = [None] * cols; pos = 0
    for c in perm:
        columns[c] = real[pos:pos + heights[c]]; pos += heights[c]
    return [columns[c][r] for r in range(rows) for c in range(cols if r < rows - 1 else full_cols)]


def alt_s4_revert(text: str, seed4: str, active: bool, ts64: Optional[int], *, strict: bool = False) -> str:
    """strict=True prüft alle Merkmale, die der Encoder deterministisch erzeugt (Füllpaar-Anzahl, Großschreibung
       der Füllpaare, kein Restzeichen) -> falscher Master/Datum fällt fast immer auf (IntegrityError)."""
    if not text: return text
    alph = alt_rotated_qwertz(active, ts64)
    L2I = {ch: i for i, ch in enumerate(alph)}
    doy = alt_cal_doy(active, ts64)
    F = _alt_s4_round_table(seed4)
    out_chunks = []
    for is_letters, seg in split_letter_chunks(text):
        if not is_letters: out_chunks.append(seg); continue
        pairs = chunk_to_pairs(seg)
        rndC = AltDetRandom(sha_int(f"S4C|C|{seed4}|doy={doy}"))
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
            rec = _alt_s4_untranspose(rec, seed4, doy)
        final = []
        for a, b, au, bu in rec:
            L, R = L2I[a], L2I[b]
            for r in range(7, -1, -1):
                L, R = (R - F[r][L]) % 26, L
            final.append((alph[L], alph[R], au, False))
        out_chunks.append(pairs_to_text(final + tail))
    return "".join(out_chunks)


def alt_s5_key(long_seed5: str) -> bytes:
    return alt_kdf_argon2(long_seed5.encode("utf-8"), b"xchacha-key-s5", _KEYBYTES)


def alt_s5_unpack(p: bytes) -> bytes:
    if len(p) < 2: raise ValueError("S5-Payload zu kurz")
    if p[0] != 1: raise ValueError("S5-Version unbekannt")
    if len(p) < 2 + p[1]: raise ValueError("S5-Padding fehlerhaft")
    return p[2 + p[1]:]


ALT_S6V1_CONTEXT = b"Tropfen2.0/S6/v1"


ALT_S6V1_SALT_LEN = 16


ALT_S6V1_COMMIT_LEN = 16


_ALT_S6V1_HEAD = ALT_S6V1_SALT_LEN + _NPUBBYTES + ALT_S6V1_COMMIT_LEN       # 56


ALT_S6V2_CONTEXT = (b"Tropfen2.1/S6/v2|Argon2id;t=4;m=262144;p=4|HKDF-SHA512|"
              b"SHAKE256+XChaCha20-Poly1305|HMAC-SHA512-256")


ALT_S6V2_SALT_LEN = 32


ALT_S6V2_TAG_LEN = 32


_ALT_S6V2_HEAD = ALT_S6V2_SALT_LEN + _NPUBBYTES + ALT_S6V2_TAG_LEN                 # 88


ALT_S6_BUCKET = 256


def alt_s6_secret(passphrase: str, keyfile_digest: Optional[bytes]) -> bytes:
    pw = unicodedata.normalize("NFKC", passphrase).encode("utf-8")
    h = hashlib.sha512()
    h.update(b"Tropfen2.0/S6/composite/v1")
    h.update(len(pw).to_bytes(4, "big")); h.update(pw)
    if keyfile_digest: h.update(b"\x01"); h.update(keyfile_digest)
    else: h.update(b"\x00")
    return h.digest()


def _alt_s6v2_keys(secret: bytes, salt: bytes) -> Tuple[bytes, bytes, bytes]:
    okm = _alt_s6_argon(secret, salt)
    k = lambda label, n: hkdf_sha512(okm, ALT_S6V2_CONTEXT, ALT_S6V2_CONTEXT + b"|" + label, n)
    return k(b"aead", 32), k(b"stream", 32), k(b"mac", 64)


def _alt_s6v2_stream(k_stream: bytes, nonce: bytes, n: int) -> bytes:
    return hashlib.shake_256(b"Tropfen2.1/S6/v2/shake-stream|" + k_stream + nonce).digest(n)


def _alt_s6v2_open(raw: bytes, keys) -> bytes:
    """Liefert die inneren S5-Bytes oder wirft (ohne Details)."""
    k_aead, k_stream, k_mac = keys
    salt = raw[:ALT_S6V2_SALT_LEN]; nonce = raw[ALT_S6V2_SALT_LEN:ALT_S6V2_SALT_LEN + _NPUBBYTES]
    tag = raw[ALT_S6V2_SALT_LEN + _NPUBBYTES:_ALT_S6V2_HEAD]; ct = raw[_ALT_S6V2_HEAD:]
    exp = hmac.new(k_mac, ALT_S6V2_CONTEXT + salt + nonce + ct, hashlib.sha512).digest()[:ALT_S6V2_TAG_LEN]
    if not hmac.compare_digest(exp, tag): raise ValueError
    c1 = _xdec(ct, ALT_S6V2_CONTEXT + salt, nonce, k_aead)
    body = _xor(c1, _alt_s6v2_stream(k_stream, nonce, len(c1)))
    if len(body) % ALT_S6_BUCKET or body[:2] != b"\x06\x02": raise ValueError
    n = int.from_bytes(body[2:6], "big")
    if 6 + n > len(body) or any(body[6 + n:]): raise ValueError
    return body[6:6 + n]


def _alt_s6v1_open(raw: bytes, secret: bytes) -> bytes:
    salt = raw[:ALT_S6V1_SALT_LEN]; nonce = raw[ALT_S6V1_SALT_LEN:ALT_S6V1_SALT_LEN + _NPUBBYTES]
    commit = raw[ALT_S6V1_SALT_LEN + _NPUBBYTES:_ALT_S6V1_HEAD]; ct = raw[_ALT_S6V1_HEAD:]
    okm = _alt_s6_argon(secret, salt)
    k_enc = hmac.new(okm, ALT_S6V1_CONTEXT + b"/enc", hashlib.sha512).digest()[:32]
    k_com = hmac.new(okm, ALT_S6V1_CONTEXT + b"/commit", hashlib.sha512).digest()
    try:
        exp = hmac.new(k_com, salt + nonce + ct, hashlib.sha256).digest()[:ALT_S6V1_COMMIT_LEN]
        if not hmac.compare_digest(exp, commit): raise ValueError
        body = _xdec(ct, ALT_S6V1_CONTEXT + salt, nonce, k_enc)
        if len(body) % ALT_S6_BUCKET or body[0] != 6: raise ValueError
        n = int.from_bytes(body[1:5], "big")
        if 5 + n > len(body) or any(body[5 + n:]): raise ValueError
        return body[5:5 + n]
    except (ValueError, IndexError):
        raise CryptoError("Alt-S6 v1: Prüfung fehlgeschlagen") from None


def alt_s14_decode(c4: str, seed2: str, seed3: str, seed4: str, cal_active: bool, cal_ts64: Optional[int],
               *, strict: bool = False) -> str:
    c3 = alt_s4_revert(c4, seed4, cal_active, cal_ts64, strict=strict)
    c2 = alt_s3_revert(c3, seed3, cal_active, cal_ts64, strict=strict)
    return lex_decode(alt_s2_revert(c2, seed2))


ALT_S6_ARGON = (4, 262144, 4)


@_secret_cache(maxsize=4)
def _alt_s6_argon(secret: bytes, salt: bytes) -> bytes:
    with resources.kdf_slot("chain_alt", "kdf:alt-s6", "Altformat-Ableitung S6 (Argon2id 256 MiB)", ALT_S6_ARGON[1] << 10):
        return _argon2id(secret, salt, ALT_S6_ARGON, 64)


def alt_s5_open(raw: bytes, key: bytes) -> str:
    """Alte Stufe 5: Nonce(24) | XChaCha20-Poly1305(01 | pad_len | pad | umgedrehter S4-Text)."""
    if len(raw) <= _NPUBBYTES + 16: raise CryptoError("zu kurz")
    msg = _xdec(raw[_NPUBBYTES:], b"", raw[:_NPUBBYTES], key)
    return alt_s5_unpack(msg).decode("utf-8")[::-1]


def alt_s6_format(raw_len: int) -> Optional[int]:
    if raw_len >= _ALT_S6V2_HEAD + 16 + ALT_S6_BUCKET and (raw_len - _ALT_S6V2_HEAD - 16) % ALT_S6_BUCKET == 0: return 2
    if raw_len >= _ALT_S6V1_HEAD + 16 + ALT_S6_BUCKET and (raw_len - _ALT_S6V1_HEAD - 16) % ALT_S6_BUCKET == 0: return 1
    return None


def alt_s6_open(raw: bytes, alt_secret: bytes) -> bytes:
    """Alte Stufe 6 (v1 oder v2, an der Länge erkannt) -> innere Bytes der alten Stufe 5. Wirft CryptoError."""
    ver = alt_s6_format(len(raw))
    if ver == 1:
        return _alt_s6v1_open(raw, alt_secret)
    if ver == 2:
        try:
            return _alt_s6v2_open(raw, _alt_s6v2_keys(alt_secret, raw[:ALT_S6V2_SALT_LEN]))
        except (ValueError, IndexError):          # CryptoError ist ein ValueError
            raise CryptoError("Alt-S6 v2: Prüfung fehlgeschlagen") from None
    raise CryptoError("keine Alt-S6-Länge")
