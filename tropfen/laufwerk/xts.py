"""AES-256-XTS (IEEE 1619) für Sektoren – dasselbe Verfahren wie BitLocker (XTS-AES-256) und VeraCrypt.

Ein Datenblock ist genau ein Sektor (512 oder 4096 Byte). Der „Tweak“ ist die Nummer des Sektors im Träger
(Partition oder Container-Datei, 64 Bit, little endian). Dadurch sieht jeder Sektor anders aus, auch bei gleichem
Inhalt, und Sektoren lassen sich nicht unbemerkt vertauschen.

Schnell: Mit numpy werden alle Tweaks einer Anfrage auf einmal berechnet; AES läuft dann als EIN großer
ECB-Aufruf über OpenSSL (AES-NI). Ohne numpy wird pro Sektor ein XTS-Aufruf von „cryptography“ gemacht –
gleiches Ergebnis (die Tests vergleichen beide Wege), nur langsamer."""
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

try:
    import numpy as np
except ImportError:                     # Laufwerke gehen auch ohne numpy, nur langsamer
    np = None

KEY_LEN = 64                            # 2 × 256 Bit (Datenschlüssel + Tweak-Schlüssel)
STUECK = 128 << 10
if np is not None:
    _J = np.arange(32, dtype=np.uint64)                     # α^0 … α^31
    _J32 = np.uint64(32)
    _ONE, _SH, _B2, _B7 = np.uint64(1), np.uint64(63), np.uint64(2), np.uint64(7)


def _mul_alpha(lo, hi, j):
    """(lo, hi) · α^j in GF(2^128) nach IEEE 1619 (little endian), für 0 ≤ j ≤ 56, elementweise.
       Herausgeschobene Bits c = obere j Bits von hi werden mit x^128 ≡ x^7 + x^2 + x + 1 zurückgefaltet."""
    c = (hi >> _ONE) >> (_SH - j)
    return ((lo << j) ^ c ^ (c << _ONE) ^ (c << _B2) ^ (c << _B7),
            (hi << j) | ((lo >> _ONE) >> (_SH - j)))


class XTS:
    """XTS-AES-256 mit Datenblock = Sektor. encrypt/decrypt(data, erster_sektor) für ganze Sektoren."""

    def __init__(self, key: bytes, bs: int, use_numpy: bool = True):
        if len(key) != KEY_LEN:
            raise ValueError("XTS braucht 64 Byte Schlüssel")
        if key[:32] == key[32:]:
            raise ValueError("XTS: beide Schlüsselhälften gleich")
        if bs < 16 or bs % 16:
            raise ValueError("Sektorgröße muss ein Vielfaches von 16 sein")
        self.bs = bs
        self._key = bytes(key)
        self._c1 = Cipher(algorithms.AES(self._key[:32]), modes.ECB())
        self._c2 = Cipher(algorithms.AES(self._key[32:]), modes.ECB())
        self.fast = bool(use_numpy and np is not None)

    # ---- schneller Weg (numpy + ein ECB-Aufruf) ----
    def _tweaks(self, first: int, n: int):
        """Alle Tweak-Werte T(sektor, j) = E_k2(sektor) · α^j als uint64-Folge (lo, hi je 16-Byte-Block).
           α^j wird für j < 32 in EINEM Schritt gerechnet (Verschiebung + Reduktion mit 0x87), größere j gruppenweise."""
        t = np.zeros((n, 2), dtype="<u8")
        t[:, 0] = np.arange(first, first + n, dtype=np.uint64)
        enc = self._c2.encryptor()
        t0 = np.frombuffer(enc.update(t.tobytes()), dtype="<u8").reshape(n, 2)
        m = self.bs // 16
        g = (m + 31) // 32
        lo, hi = np.empty((n, g), dtype="<u8"), np.empty((n, g), dtype="<u8")
        lo[:, 0], hi[:, 0] = t0[:, 0], t0[:, 1]
        for k in range(1, g):                                     # Gruppenanfang: · α^32
            lo[:, k], hi[:, k] = _mul_alpha(lo[:, k - 1], hi[:, k - 1], _J32)
        jl, jh = _mul_alpha(lo[:, :, None], hi[:, :, None], _J)  # (n, g, 32)
        return np.stack((jl, jh), axis=-1).reshape(n, g * 32, 2)[:, :m].reshape(-1)

    def _run(self, data, first: int, decrypt: bool) -> bytes:
        bs = self.bs
        if len(data) % bs:
            raise ValueError("XTS: Länge ist kein Vielfaches der Sektorgröße")
        n = len(data) // bs
        if n == 0:
            return b""
        if first < 0 or first + n > (1 << 64):
            raise ValueError("XTS: Sektornummer außerhalb des Bereichs")
        if not self.fast:
            return self._slow(data, first, decrypt)
        if len(data) > STUECK:                                    # große Anfragen in Stücken, die in den Zwischenspeicher
            mv, k = memoryview(data), STUECK // bs                # des Prozessors passen (gemessen 1,5- bis 2-mal schneller)
            return b"".join(self._run(mv[i * bs:(i + k) * bs], first + i, decrypt) for i in range(0, n, k))
        tw = self._tweaks(first, n)
        x = np.frombuffer(data, dtype="<u8") ^ tw
        c = (self._c1.decryptor() if decrypt else self._c1.encryptor())
        y = np.frombuffer(c.update(x.tobytes()), dtype="<u8") ^ tw
        return y.tobytes()

    # ---- langsamer Weg (cryptography XTS je Sektor) ----
    def _slow(self, data, first: int, decrypt: bool) -> bytes:
        bs, out, mv = self.bs, bytearray(len(data)), memoryview(data)
        alg = algorithms.AES(self._key)
        for i in range(len(data) // bs):
            c = Cipher(alg, modes.XTS((first + i).to_bytes(16, "little")))
            c = c.decryptor() if decrypt else c.encryptor()
            out[i * bs:(i + 1) * bs] = c.update(mv[i * bs:(i + 1) * bs]) + c.finalize()
        return bytes(out)

    def encrypt(self, data, first_sector: int) -> bytes:
        return self._run(data, first_sector, False)

    def decrypt(self, data, first_sector: int) -> bytes:
        return self._run(data, first_sector, True)


class KaskadeXTS:
    """Laufwerk-Format 2 bis zum 22.12.2026 vormittags: DREI XTS-AES-256-Schichten mit unabhängigen Schlüsseln (S1 nur dem
       Namen nach). Nur noch für vorhandene Laufwerke – neue bekommen Kaskade. Entschlüsselt wird rückwärts."""

    def __init__(self, key: bytes, bs: int, use_numpy: bool = True):
        if len(key) != 3 * KEY_LEN:
            raise ValueError("Kaskade S1 → S2 → S3 braucht 3 × 64 Byte Schlüssel")
        self.bs = bs
        self.schichten = [XTS(key[i * KEY_LEN:(i + 1) * KEY_LEN], bs, use_numpy) for i in range(3)]
        self.fast = all(x.fast for x in self.schichten)

    def encrypt(self, data, first_sector: int) -> bytes:
        for x in self.schichten:
            data = x.encrypt(data, first_sector)
        return data

    def decrypt(self, data, first_sector: int) -> bytes:
        for x in reversed(self.schichten):
            data = x.decrypt(data, first_sector)
        return data


class Kaskade:
    """(3.9.7, Laufwerk-Format 3) S1 → S2 → S3 wie bei Nachrichten und Dateien. S1 ist das ECHTE S1 mit seinen vier
       Schritten 1a–1d und Tropfens Alphabet (core/s1daten.py) – je Sektor ein eigener Abschnitt (Sektornummer), so
       hat jede Stelle eigene Transposition und Maske. S2 und S3 sind je eine XTS-AES-256-Schicht. Drei unabhängige
       Schlüssel (3 × 64 Byte). Entschlüsselt wird rückwärts (S3 → S2 → S1). Gleiche Schnittstelle wie XTS.
       (Anfangs war die erste Schicht nur eine weitere XTS-Schicht, siehe KaskadeXTS.)
       Warum S2/S3 XTS und nicht XChaCha wie bei Nachrichten? Eine Platte braucht ein Verfahren, das die Länge behält
       und denselben Sektor beliebig oft neu schreiben darf; ein Stromverfahren würde dabei den Schlüsselstrom
       wiederverwenden. S1 für Daten behält die Länge ebenfalls (keine Füllpaare).
       Mit 7 × 64 Byte Schlüssel (Laufwerk-Format 6) kommen darüber noch die vier Zusatz-Schichten, siehe zusatzxts.py."""

    def __init__(self, key: bytes, bs: int, use_numpy: bool = True, schnell: bool = True):
        if len(key) not in (3 * KEY_LEN, 7 * KEY_LEN):
            raise ValueError("Kaskade S1 → S2 → S3 braucht 3 × 64 Byte Schlüssel (mit Zusatz-Schichten 7 × 64)")
        from tropfen.core.s1daten import S1Daten
        self.bs, self.mehr, key = bs, key[3 * KEY_LEN:], key[:3 * KEY_LEN]
        self.s1 = S1Daten(key[:KEY_LEN], b"Tropfen-LW/S1-Daten")
        self.schichten = [XTS(key[i * KEY_LEN:(i + 1) * KEY_LEN], bs, use_numpy) for i in (1, 2)]
        self.fast = all(x.fast for x in self.schichten)
        self.kern = None
        if schnell:                                                        # (3.9.7) dasselbe in C, siehe laufwerk/kern
            from tropfen.laufwerk import kern
            self.kern = kern.fuer(self.s1, key[KEY_LEN:], bs, self.mehr)
            if self.kern is not None: self.s1 = self.schichten = self.mehr = None      # dann keine zweite Kopie der Schlüssel in gewöhnlichem Speicher

    def encrypt(self, data, first_sector: int) -> bytes:
        if self.kern is not None:
            return self.kern.rechnen(data, first_sector, False)
        data = self.s1.sektoren_ver(bytes(data), first_sector, self.bs)     # S1 (1a–1d) je Sektor
        for x in self.schichten:                                           # dann S2, dann S3
            data = x.encrypt(data, first_sector)
        return self._zusatz(data, first_sector, False)                     # auf Wunsch vier Schichten darüber

    def _zusatz(self, data, first_sector: int, ent: bool) -> bytes:
        if not self.mehr:
            return data
        from tropfen.laufwerk import zusatzxts
        return zusatzxts.rechnen(self.mehr, first_sector, self.bs, bytes(data), ent)

    def decrypt(self, data, first_sector: int) -> bytes:
        if self.kern is not None:
            return self.kern.rechnen(data, first_sector, True)
        data = self._zusatz(data, first_sector, True)
        for x in reversed(self.schichten):                                 # S3, dann S2
            data = x.decrypt(data, first_sector)
        return self.s1.sektoren_ent(bytes(data), first_sector, self.bs)    # zuletzt S1
