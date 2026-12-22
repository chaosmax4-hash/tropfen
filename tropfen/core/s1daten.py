"""Krypto-Schicht (3.9.7): S1 für DATEN – dieselben vier Schritte wie S1 für Text, mit dem Alphabet von Tropfen.

S1 kommt in Tropfen überall zuerst. Früher (bis 3.9.7 vom 22.12.) war „S1“ bei Dateien und in
der Direktverbindung nur ein Schlüsselstrom und auf Laufwerken eine XTS-Schicht – also S1 nur dem Namen nach. Jetzt
laufen auch dort die echten Schritte von S1 (früher S1–S4, heute 1a–1d):

  1a Lexikon      jedes Byte ist EIN Zeichen aus dem Datenalphabet von Tropfen (256 Zeichen: die 40 S1-Symbole,
                  QWERTZ, Tropfens Würfel-Alphabet, QWERTZ32, Hiragana, Katakana, Kyrillisch, Chinesisch …); das
                  Lexikon ordnet jedem Zeichen seine feste Nummer zu (wie beim Text: Buchstabe → Symbol).
  1b Permutation  die 256 Zeichen werden mit dem S1-Schlüssel vertauscht (Text: die 40 Symbole).
  1c Digraph      jedes Zeichen wird zu einem Digraph aus zwei Buchstaben des QWERTZ-Halbalphabets
                  „qwertzuiopasdfgh“ (Text: zwei Buchstaben des ganzen QWERTZ-Alphabets) – Zuordnung mit Schlüssel.
  1d Feistel      10 Runden über Z16 je Digraph (Text: über Z26), dann Spalten-Transposition (5–12 Spalten, je
     Transposition/Maske  Abschnitt eigener Schlüssel) und Maske (je Abschnitt neu) – genau wie beim Text.

Unterschiede zum Text, alle wegen „gleiche Größe“: Ein Laufwerks-Sektor hat immer genau 512/4096 Byte, ein Funk-Block
und ein QR-Code haben feste Grenzen. Darum (1) passt jeder Digraph in ein Byte (16 × 16 = 256), (2) gibt es KEINE
Füllpaare (beim Text machen sie ihn 2–3-mal länger) und (3) keinen Kalender. Wie beim Text hat S1 keine eigene
Prüfsumme: geschützt wird danach durch S2 und S3.

Gleich in Python (diese Datei) und JavaScript (Klasse S1Daten in discord/src/core.js) – Prüfwerte in
tests/vectors/s1daten.json (geprüft von tests/test_s1daten397.py und discord/test/s1daten397.mjs).
Benutzt von: .trpf-Dateien (Version 3), der Direktverbindung, Tropfen-Laufwerken (ab Format 3, je Sektor), dem
Geräte-Sync-Tresor (Version 2) und dem Einmal-QR (Version 2).
Schnell ohne numpy: Tabelle (bytes.translate), Spalten als Slices, Maske als Rechnung auf großen Ganzzahlen. Laufwerke:
alle Sektoren einer Anfrage zusammen (eine Tabelle, eine Addition), mit numpy noch einmal schneller."""
import functools, hashlib, struct

from tropfen.core.primitives import KeyStream, _lp, hkdf_sha512

try:
    import numpy as _np
except ImportError:                          # geht auch ohne, nur langsamer
    _np = None

S1D_CONTEXT = b"Tropfen3.9.7/S1-Daten"
FEISTEL_RUNDEN = 10                          # wie Text-S1
MIN_SPALTEN, MAX_SPALTEN = 5, 12             # wie Text-S1
HALB = "qwertzuiopasdfgh"                    # QWERTZ-Halbalphabet: zwei Buchstaben = ein Byte

# Datenalphabet: 256 Zeichen aus Tropfens Alphabeten, feste Reihenfolge (Teil des Formats – nie umsortieren)
ALPHABET_DATEN = (
    "⚘⚱⚚⚗⚓⚿⚖⚛✧✲⚑✶⚡✷⟁✺✹✵𓂀◇✦⬤⬥⬣◌◆🜁🜄🜆𝔖⓿①②③④⑤⑥⑦⑧⑨"     # 40 S1-Symbole (1a des Textes)
    "qwertzuiopasdfghjklyxcvbnm"                                      # QWERTZ (1c des Textes)
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"                            # Großbuchstaben, Ziffern
    "ぁァаאअا的あアбבआب一ぃィвגइت是いイгדईث在ぅゥдהउج不うウеוऊح了ぇェёזऋخ有えエжחएد和ぉォзטऐذ人おオиיओر这かカйכऔز中"
    "がガкךकس大きキлלखش为ぎギмמगص上くクнםघض个ぐグоנङط国けケпןचظ我げゲрסछع以こコсעजغ要ごゴтפझف他さサуףञق时ざザфצटك来"
    # ab Zeichen 103 reihum: Hiragana, Katakana, Kyrillisch, Hebräisch, Devanagari (Hindi), Arabisch, Chinesisch
)
# Ziehen ohne Schlagseite aus 32-Bit-Zahlen: Werte ab GRENZE[m] verwerfen (wie KeyStream.randbelow)
GRENZE = [0] + [(1 << 32) - ((1 << 32) % m) for m in range(1, MAX_SPALTEN + 1)]
_ZAEHLER = [i.to_bytes(8, "big") for i in range(64)]                  # reicht für Sektoren bis 17 KiB
assert len(ALPHABET_DATEN) == 256 and len(set(ALPHABET_DATEN)) == 256, "Datenalphabet: genau 256 verschiedene Zeichen"
# 1a – Lexikon: Byte b steht für das Zeichen ALPHABET_DATEN[b]; Lexikon-Nummer = Rang des Zeichens im Unicode
LEXIKON = bytes(sorted(range(256), key=lambda b: ALPHABET_DATEN[b]).index(b) for b in range(256))


class S1Daten:
    """Schlüssel und Tabellen von S1 für Daten. root = S1-Schlüssel (z. B. aus Master S1), kontext = wofür
       (Datei-Nonce, Sitzung, Laufwerk …) – jede Verwendung hat eigene Tabellen."""

    def __init__(self, root: bytes, kontext: bytes = b""):
        if len(root) < 16:
            raise ValueError("S1 (Daten): Schlüssel zu kurz")
        sub = lambda lab: hkdf_sha512(root, S1D_CONTEXT, _lp(S1D_CONTEXT, lab, kontext), 32)
        perm = list(range(256))
        KeyStream(sub(b"1b-perm")).shuffle(perm)                       # 1b
        digraph = list(range(256))
        KeyStream(sub(b"1c-digraph")).shuffle(digraph)                 # 1c: Zeichen → (Buchstabe, Buchstabe)
        kf = KeyStream(sub(b"1d-feistel"))
        F = [[kf.randbelow(16) for _ in range(16)] for _ in range(FEISTEL_RUNDEN)]
        T = bytearray(256)
        for b in range(256):
            d = digraph[perm[LEXIKON[b]]]                             # 1a → 1b → 1c
            L, R = d >> 4, d & 15
            for Fr in F:                                                # 1d Feistel über Z16
                L, R = R, (L + Fr[R]) % 16
            T[b] = (L << 4) | R
        self.T = bytes(T)
        inv = bytearray(256)
        for b in range(256):
            inv[T[b]] = b
        self.T_inv = bytes(inv)
        self.k_trans, self.k_mask = sub(b"1d-transpo"), sub(b"1d-mask")

    # ---- 1d: Spalten-Transposition und Maske, je Abschnitt (Datei-Block, Funk-Block, Sektor …) eigener Schlüssel
    def _spalten(self, n: int, abschnitt: bytes):
        """Spaltenzahl 5–12 und Reihenfolge: ks = KeyStream(k_trans, …); 5 + ks.randbelow(8); ks.shuffle(…). Der erste
           Block des Stroms (68 Zahlen) reicht praktisch immer – die direkte Rechnung ist dreimal so schnell; reicht er
           nicht (verworfene Zahlen, unter 1 zu 10^400), rechnet KeyStream."""
        label = f"abschnitt={abschnitt.hex()}|n={n}"
        zahlen = _SECHZIG8.unpack(hashlib.shake_256(b"Tropfen3/KeyStream|" + _lp(label.encode("ascii"), self.k_trans) + _ZAEHLER[0]).digest(272))
        i, m = 0, MAX_SPALTEN - MIN_SPALTEN + 1
        try:
            while zahlen[i] >= GRENZE[m]: i += 1
            cols = MIN_SPALTEN + zahlen[i] % m
            perm = list(range(cols))
            for k in range(cols - 1, 0, -1):                             # Fisher-Yates wie KeyStream.shuffle
                i += 1
                while zahlen[i] >= GRENZE[k + 1]: i += 1
                j = zahlen[i] % (k + 1)
                perm[k], perm[j] = perm[j], perm[k]
            return cols, perm
        except IndexError:
            return self._spalten_strom(n, label)

    def _spalten_strom(self, n: int, label: str):
        ks = KeyStream(self.k_trans, label)
        cols = MIN_SPALTEN + ks.randbelow(MAX_SPALTEN - MIN_SPALTEN + 1)
        perm = list(range(cols))
        ks.shuffle(perm)
        return cols, perm

    def _maske(self, n: int, abschnitt: bytes) -> int:
        return int.from_bytes(KeyStream(self.k_mask, f"abschnitt={abschnitt.hex()}").take(n), "big")

    def _masken_aller(self, erster: int, anzahl: int, bs: int) -> bytes:
        """Masken vieler Sektoren hintereinander – je Sektor wie _maske, nur ohne die Zwischenschritte."""
        etikett = b"abschnitt="                                        # dazu die Sektornummer als 16 Hex-Zeichen (_maske)
        davor, danach = b"Tropfen3/KeyStream|" + (len(etikett) + 16).to_bytes(4, "big") + etikett, _lp(self.k_mask)
        shake, k = hashlib.shake_256, (bs + 271) // 272
        rest = bs - 272 * (k - 1)
        zaehler = [danach + z for z in (_ZAEHLER[:k] if k <= 64 else [i.to_bytes(8, "big") for i in range(k)])]
        letzte = zaehler.pop()
        teile = []
        for s in range(erster, erster + anzahl):
            p = davor + b"%016x" % s
            teile += [shake(p + z).digest(272) for z in zaehler]
            teile.append(shake(p + letzte).digest(rest))
        return b"".join(teile)

    def verschluesseln(self, data: bytes, abschnitt: bytes) -> bytes:
        n = len(data)
        if not n:
            return b""
        y = bytes(data).translate(self.T)                              # 1a, 1b, 1c, 1d-Feistel
        cols, perm = self._spalten(n, abschnitt)
        z = b"".join(y[c::cols] for c in perm)                         # 1d Spalten-Transposition (Spalte für Spalte)
        return _addieren(z, self._maske(n, abschnitt), n)              # 1d Maske (je Halbbyte mod 16)

    def entschluesseln(self, data: bytes, abschnitt: bytes) -> bytes:
        n = len(data)
        if not n:
            return b""
        z = _abziehen(bytes(data), self._maske(n, abschnitt), n)
        cols, perm = self._spalten(n, abschnitt)
        y = bytearray(n)
        pos = 0
        for c in perm:
            h = len(range(c, n, cols))
            y[c::cols] = z[pos:pos + h]
            pos += h
        return bytes(y).translate(self.T_inv)

    # ---- Laufwerke: jeder Sektor ein eigener Abschnitt (Sektornummer)
    # (3.9.7, Grok L-08) alle Sektoren zusammen: eine Tabelle, eine Addition – gleiche Bytes wie Sektor für Sektor
    # (verschluesseln/entschluesseln mit der Sektornummer als Abschnitt; tests/test_s1daten397.py vergleicht beides)
    def sektoren_ver(self, data: bytes, erster: int, bs: int) -> bytes:
        n = len(data)
        if n % bs or not n:                                            # unvollständiger Sektor: einzeln
            return b"".join(self.verschluesseln(data[i:i + bs], struct.pack(">Q", erster + i // bs)) for i in range(0, n, bs))
        y, teile = bytes(data).translate(self.T), []
        for i in range(0, n, bs):
            cols, perm = self._spalten(bs, struct.pack(">Q", erster + i // bs))
            teile += [y[i + c:i + bs:cols] for c in perm]
        return _halbbytes(b"".join(teile), self._masken_aller(erster, n // bs, bs), False)

    def sektoren_ent(self, data: bytes, erster: int, bs: int) -> bytes:
        n = len(data)
        if n % bs or not n:
            return b"".join(self.entschluesseln(data[i:i + bs], struct.pack(">Q", erster + i // bs)) for i in range(0, n, bs))
        z = _halbbytes(bytes(data), self._masken_aller(erster, n // bs, bs), True)
        y, pos = bytearray(n), 0
        for i in range(0, n, bs):
            cols, perm = self._spalten(bs, struct.pack(">Q", erster + i // bs))
            for c in perm:
                h = (bs - c + cols - 1) // cols
                y[i + c:i + bs:cols] = z[pos:pos + h]
                pos += h
        return bytes(y).translate(self.T_inv)


_SECHZIG8 = struct.Struct(">68I")


def _halbbytes(z: bytes, m: bytes, minus: bool) -> bytes:
    """Je Halbbyte (z ± m) mod 16 für beliebig viele Bytes; mit numpy ohne Umweg über große Ganzzahlen."""
    if _np is None:
        return (_abziehen if minus else _addieren)(z, int.from_bytes(m, "big"), len(z))
    Z, M = _np.frombuffer(z, _np.uint8), _np.frombuffer(m, _np.uint8)
    lo, hi = _np.uint8(15), _np.uint8(240)
    f = _np.subtract if minus else _np.add                              # uint8 rechnet mod 256, das & 15 bzw. & 240 mod 16
    return ((f(Z & lo, M & lo) & lo) | (f(Z & hi, M & hi) & hi)).tobytes()


@functools.lru_cache(maxsize=4)
def _masken(n: int):
    """Halbbyte-Masken für n Byte. Zwischengespeichert für die letzten 4 Längen (Datei-Block 1 MiB, Sektor 512/4096,
       Funk-Block …). lru_cache ist sicher mit mehreren Threads (z. B. Direktverbindung und Datei-Auftrag
       gleichzeitig) – die frühere Einzel-Variable konnte zwischen Prüfen und Lesen von einem anderen Thread
       überschrieben werden und dann Masken der falschen Länge liefern."""
    lo = int.from_bytes(b"\x0f" * n, "big")
    return n, lo, lo << 4, int.from_bytes(b"\x11" * n, "big") & lo


def _addieren(z: bytes, m: int, n: int) -> bytes:
    """Je Halbbyte (z + m) mod 16 – ohne Übertrag ins Nachbar-Halbbyte."""
    _n, lo, hi, _eins = _masken(n)
    Z = int.from_bytes(z, "big")
    r = (((Z & lo) + (m & lo)) & lo) | (((Z & hi) + (m & hi)) & hi)
    return r.to_bytes(n, "big")


def _abziehen(z: bytes, m: int, n: int) -> bytes:
    """Je Halbbyte (z − m) mod 16 = z + (16 − m) mod 16."""
    _n, lo, hi, eins = _masken(n)
    neg_lo = ((~m & lo) + eins) & lo                                   # (16 − m) mod 16 für die unteren Halbbytes
    neg_hi = ((((~m & hi) >> 4) + eins) & lo) << 4                     # … und für die oberen
    Z = int.from_bytes(z, "big")
    r = (((Z & lo) + neg_lo) & lo) | (((Z & hi) + neg_hi) & hi)
    return r.to_bytes(n, "big")
