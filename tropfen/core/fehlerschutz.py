"""Fehlerschutz für Dateien (.trpf Version 4): Zusatzdaten, aus denen sich kaputte Stellen WIEDERHERSTELLEN lassen – wie der
   Fehlerschutz beim Ton, nur für USB-Sticks, alte Festplatten und abgebrochene Downloads.

   Er liegt ganz außen, um die fertig verschlüsselte Datei (Version 3: S1 → S2 → S3) herum. An der Verschlüsselung ändert er
   nichts, er kennt keinen Schlüssel, und Reparieren geht ohne Schlüssel.

   Aufbau: Abschnitte hintereinander, jeder mit höchstens 64 · 30 · 4092 Byte Inhalt; alle außer dem letzten sind voll.
       Abschnitt = Kopf (32) | Teile | Kopf noch einmal (32)
       Kopf      = "TRPF" | 4 | Stufe 1–5 | 1 beim letzten Abschnitt | 0 | Nummer u64 | Länge des Inhalts u32 | 0 (8) | CRC-32 über alles davor
       Teile     = Der Inhalt (hinten mit Nullen aufgefüllt) steht in k = 30 Reihen, dazu kommen m Reihen Zusatz. Jede Reihe besteht aus D Teilen
                   zu n Byte (n höchstens 4092), hinter jedem Teil seine CRC-32 (gestartet mit Abschnitt und Platz: Ein Teil gilt nur dort,
                   wo er hingehört).            D = ⌈Länge / (30 · 4092)⌉, n = ⌈Länge / (30 · D)⌉
       Zusatz    = Reed-Solomon über GF(2^8) (Polynom 0x11D, Cauchy-Matrix 1 / ((30 + j) ⊕ i)): Aus beliebigen 30 der 30 + m Reihen entsteht der
                   ganze Inhalt wieder. Das gilt für jede der D Spalten einzeln. Benachbarte Teile gehören zu verschiedenen Spalten; darum
                   übersteht die Datei auch ein großes Loch am Stück.

   Stufen wie beim Ton: 5/6 (m = 6, Datei + 20 %), 3/4 (10, + 33 %), 2/3 (15, + 50 %), 1/2 (30, doppelt), 1/3 (60, dreifach)."""
import io, struct, zlib

from tropfen.errors import DecodeError

MAGIC, VERSION = b"TRPF", 4
K, TEIL, SPALTEN = 30, 4092, 64
VOLL = K * TEIL * SPALTEN                                  # Inhalt eines vollen Abschnitts (7 856 640 Byte)
KOPF = 32
STUFEN = {1: ("5/6", 6), 2: ("3/4", 10), 3: ("2/3", 15), 4: ("1/2", 30), 5: ("1/3", 60)}
STANDARD = 1                                               # App, Web-App und Kommandozeile fangen damit an; „aus“ (0) ist wählbar

# ---------------------------------------------------------------- Rechnen in GF(2^8)
_EXP, _LOG = [0] * 510, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _EXP[_i + 255] = _x; _LOG[_x] = _i
    _x = (_x << 1) ^ (0x11D if _x & 0x80 else 0)
_MAL = {}                                                  # Faktor → Tabelle für bytes.translate


def _mal(a: int, b: int) -> int:
    return _EXP[_LOG[a] + _LOG[b]] if a and b else 0


def _kehrwert(a: int) -> int:
    return _EXP[255 - _LOG[a]]


def _tabelle(c: int) -> bytes:
    t = _MAL.get(c)
    if t is None: t = _MAL[c] = bytes(_mal(c, x) for x in range(256))
    return t


def _faktor(j: int, i: int) -> int:
    """Anteil der Datenreihe i an der Zusatzreihe j."""
    return _kehrwert((K + j) ^ i)


def _summe(faktoren, reihen, n: int) -> bytes:
    """Σ Faktor · Reihe, alles in GF(2^8). bytes.translate rechnet eine ganze Reihe auf einmal, die Summe ist ein XOR großer Zahlen."""
    s = 0
    for c, r in zip(faktoren, reihen):
        if c: s ^= int.from_bytes(r if c == 1 else r.translate(_tabelle(c)), "little")
    return s.to_bytes(n, "little")


def _loesen(a):
    """Kehrmatrix (Gauß–Jordan) – die Matrizen hier sind Ausschnitte einer Cauchy-Matrix und immer umkehrbar."""
    n = len(a); m = [list(z) + [int(i == j) for j in range(n)] for i, z in enumerate(a)]
    for s in range(n):
        p = next(z for z in range(s, n) if m[z][s]); m[s], m[p] = m[p], m[s]
        f = _kehrwert(m[s][s]); m[s] = [_mal(f, x) for x in m[s]]
        for z in range(n):
            f = m[z][s]
            if z != s and f: m[z] = [x ^ _mal(f, y) for x, y in zip(m[z], m[s])]
    return [z[n:] for z in m]


# ---------------------------------------------------------------- Maße
def masse(laenge: int) -> tuple:
    """(D Spalten, n Byte je Teil) für den Inhalt eines Abschnitts."""
    d = max(1, -(-laenge // (K * TEIL)))
    return d, -(-laenge // (K * d))


def abschnitt_groesse(laenge: int, stufe: int) -> int:
    d, n = masse(laenge)
    return 2 * KOPF + (K + STUFEN[stufe][1]) * d * (n + 4)


def groesse_mit(inhalt: int, stufe: int) -> int:
    """So groß wird eine Datei mit diesem Inhalt (für die Anzeige vorher)."""
    if not stufe: return inhalt
    voll, rest = divmod(inhalt, VOLL)
    return voll * abschnitt_groesse(VOLL, stufe) + (abschnitt_groesse(rest, stufe) if rest or not voll else 0)


def _kopf(stufe: int, nr: int, laenge: int, letzter: bool) -> bytes:
    h = MAGIC + bytes([VERSION, stufe, 1 if letzter else 0, 0]) + struct.pack(">QI", nr, laenge) + bytes(8)
    return h + struct.pack(">I", zlib.crc32(h))


def _kopf_lesen(b: bytes):
    """(Stufe, Nummer, Länge, letzter?) oder None, wenn der Kopf beschädigt ist."""
    if len(b) != KOPF or b[:5] != MAGIC + bytes([VERSION]) or struct.unpack(">I", b[28:])[0] != zlib.crc32(b[:28]): return None
    nr, laenge = struct.unpack(">QI", b[8:20])
    return (b[5], nr, laenge, b[6] == 1) if b[5] in STUFEN and laenge <= VOLL else None


def _start(nr: int, platz: int) -> int:
    """Startwert der CRC-32 eines Teils: So gilt es nur an seinem Platz (nicht ein alter Sektor von anderswo)."""
    return zlib.crc32(struct.pack(">QI", nr, platz))


# ---------------------------------------------------------------- Schreiben
class Schreiber:
    """Datenstrom mit Fehlerschutz: write(…) wie bei einer Datei, am Ende fertig()."""

    def __init__(self, ziel, stufe: int, nr: int = 0):
        """nr: So viele volle Abschnitte stehen schon da (core/fortsetzen.py)"""
        if stufe not in STUFEN: raise ValueError("Fehlerschutz: diese Stufe gibt es nicht.")
        self.ziel, self.stufe, self.m, self.nr, self.puffer = ziel, stufe, STUFEN[stufe][1], nr, bytearray()

    def write(self, b) -> int:
        self.puffer += b
        while len(self.puffer) > VOLL:                     # (genau voll: bleibt liegen, es könnte der letzte sein)
            self._abschnitt(bytes(self.puffer[:VOLL]), False); del self.puffer[:VOLL]
        return len(b)

    def fertig(self):
        self._abschnitt(bytes(self.puffer), True); self.puffer.clear()

    def _abschnitt(self, inhalt: bytes, letzter: bool):
        d, n = masse(len(inhalt)); reihe = d * n
        voll = inhalt + bytes(K * reihe - len(inhalt))
        daten = [voll[i * reihe:(i + 1) * reihe] for i in range(K)]
        kopf = _kopf(self.stufe, self.nr, len(inhalt), letzter)
        self.ziel.write(kopf)
        for j in range(K + self.m):
            r = daten[j] if j < K else _summe([_faktor(j - K, i) for i in range(K)], daten, reihe)
            aus = bytearray()
            for s in range(d):
                t = r[s * n:(s + 1) * n]
                aus += t; aus += struct.pack(">I", zlib.crc32(t, _start(self.nr, j * d + s)))
            self.ziel.write(aus)
        self.ziel.write(kopf); self.nr += 1


# ---------------------------------------------------------------- Lesen
class Leser(io.RawIOBase):
    """Eine Datei mit Fehlerschutz lesen, als stünde nur der Inhalt darin (read, seek, tell). Kaputte Teile werden dabei wiederhergestellt.
       kaputt: so viele Teile waren beschädigt, offen: so viele davon ließen sich nicht mehr herstellen (dort stehen dann Nullen)."""

    def __init__(self, f, groesse: int = None):
        super().__init__()
        self.f = f
        self.groesse = f.seek(0, 2) if groesse is None else groesse
        self.stufe = self._stufe_finden()
        self.m, self.voll = STUFEN[self.stufe][1], abschnitt_groesse(VOLL, self.stufe)
        self.kaputt = self.offen = self.pos = 0
        self._nr, self._inhalt, self._geprueft = -1, b"", {}
        letzter = max(0, -(-self.groesse // self.voll) - 1)
        self.abschnitte = letzter + 1
        self.laenge = letzter * VOLL + len(self._laden(letzter))

    # ---- Köpfe
    def _lies(self, wo: int, n: int) -> bytes:
        if wo < 0 or wo >= self.groesse: return b""
        self.f.seek(wo); return self.f.read(n)

    def _stufe_finden(self) -> int:
        """Aus dem ersten Kopf, dem letzten – oder dem zweiten Abschnitt, falls Anfang und Ende kaputt sind."""
        for wo in [0, self.groesse - KOPF] + [abschnitt_groesse(VOLL, s) + v for s in STUFEN for v in (0, -KOPF)]:
            k = _kopf_lesen(self._lies(wo, KOPF))
            if k: return k[0]
        raise DecodeError("Tropfen-Datei: Der Fehlerschutz ist nicht mehr lesbar (Anfang und Ende beschädigt).")

    def _laenge_von(self, nr: int, da: int) -> int:
        """Länge des Inhalts im Abschnitt: aus einem der beiden Köpfe, sonst aus der Größe (alle außer dem letzten sind voll)."""
        k = _kopf_lesen(self._lies(nr * self.voll, KOPF))
        if k and k[1] == nr: return k[2]
        if nr < self.abschnitte_schaetzung() - 1: return VOLL
        k = _kopf_lesen(self._lies(self.groesse - KOPF, KOPF))
        if k and k[1] == nr: return k[2]
        for d in range(1, SPALTEN + 1):                        # beide Köpfe kaputt: Welche Maße ergeben genau diese Größe?
            n, rest = divmod(da - 2 * KOPF, (K + self.m) * d)
            if not rest and 4 < n <= TEIL + 4 and masse(K * d * (n - 4)) == (d, n - 4): return K * d * (n - 4)
        raise DecodeError("Tropfen-Datei: Der Fehlerschutz ist nicht mehr lesbar (Anfang und Ende beschädigt).")

    def abschnitte_schaetzung(self) -> int: return max(1, -(-self.groesse // self.voll))

    # ---- ein Abschnitt
    def _laden(self, nr: int) -> bytes:
        if nr == self._nr: return self._inhalt
        wo = nr * self.voll; da = min(self.voll, self.groesse - wo)
        laenge = self._laenge_von(nr, da); d, n = masse(laenge); reihe = d * n
        roh = self._lies(wo + KOPF, (K + self.m) * d * (n + 4))
        heil, daten = [], []
        for j in range(K + self.m):
            zeile, gut = bytearray(reihe), []
            for s in range(d):
                p = (j * d + s) * (n + 4); t = roh[p:p + n]; c = roh[p + n:p + n + 4]
                g = len(c) == 4 and struct.unpack(">I", c)[0] == zlib.crc32(t, _start(nr, j * d + s))
                gut.append(g)
                if g: zeile[s * n:(s + 1) * n] = t
            heil.append(gut); daten.append(bytes(zeile))
        kaputt = sum(not g for z in heil for g in z); offen = 0
        if kaputt and n:
            muster = {}                                        # gleiche Lücken → gleiche Rechnung für alle diese Spalten
            for s in range(d):
                fehlt = tuple(i for i in range(K) if not heil[i][s])
                if fehlt: muster.setdefault((fehlt, tuple(j for j in range(self.m) if heil[K + j][s])[:len(fehlt)]), []).append(s)
            neu = {}
            for (fehlt, zusatz), spalten in muster.items():
                if len(zusatz) < len(fehlt): offen += len(fehlt) * len(spalten); continue
                sp = lambda j: b"".join(daten[j][s * n:(s + 1) * n] for s in spalten)
                da_, w = [i for i in range(K) if i not in fehlt], len(spalten) * n
                gut = [sp(i) for i in da_]
                rest = [_summe([1] + [_faktor(j, i) for i in da_], [sp(K + j)] + gut, w) for j in zusatz]
                for i, z in zip(fehlt, _loesen([[_faktor(j, i) for i in fehlt] for j in zusatz])):
                    r = _summe(z, rest, w)
                    for q, s in enumerate(spalten): neu.setdefault(i, []).append((s, r[q * n:(q + 1) * n]))
            for i, teile in neu.items():
                z = bytearray(daten[i])
                for s, t in teile: z[s * n:(s + 1) * n] = t
                daten[i] = bytes(z)
        if nr not in self._geprueft: self._geprueft[nr] = (kaputt, offen); self.kaputt += kaputt; self.offen += offen
        self._nr, self._inhalt = nr, b"".join(daten[:K])[:laenge]
        return self._inhalt

    def alles_pruefen(self):
        for nr in range(self.abschnitte): self._laden(nr)

    # ---- wie eine Datei
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos

    def seek(self, wo, woher=0):
        self.pos = max(0, wo + (0 if woher == 0 else self.pos if woher == 1 else self.laenge)); return self.pos

    def read(self, n=-1):
        ende = self.laenge if n is None or n < 0 else min(self.laenge, self.pos + n)
        aus = []
        while self.pos < ende:
            nr, ab = divmod(self.pos, VOLL); t = self._laden(nr)[ab:ab + ende - self.pos]
            if not t: break
            aus.append(t); self.pos += len(t)
        return b"".join(aus)

    def readinto(self, b):
        t = self.read(len(b)); b[:len(t)] = t; return len(t)


def erkennen(f) -> bool:
    """Hat diese Datei Fehlerschutz? (Auch, wenn ihr Anfang kaputt ist.) Die Stelle in der Datei bleibt, wo sie war."""
    wo = f.tell()
    try:
        f.seek(0); kopf = f.read(KOPF)
        if kopf[:5] == MAGIC + bytes([VERSION]): return True
        if kopf[:4] == MAGIC and len(kopf) > 4 and kopf[4] in (1, 2, 3, 5): return False
        n = f.seek(0, 2)
        for ab in [n - KOPF] + [abschnitt_groesse(VOLL, s) + v for s in STUFEN for v in (0, -KOPF)]:
            if 0 <= ab <= n - KOPF:
                f.seek(ab)
                if _kopf_lesen(f.read(KOPF)): return True
        return False
    finally:
        f.seek(wo)
