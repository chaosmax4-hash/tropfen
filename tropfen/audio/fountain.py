"""Übertragungs-Schicht: Fountain-Code (systematisch, zufällige Linearkombinationen über GF(256)).

   Eine Nutzlast wird in K gleich große Quellpakete geteilt. Gesendet werden zuerst die K Quellpakete selbst
   (ohne Störung muss nichts gerechnet werden), danach beliebig viele Zusatzpakete: jedes ist eine zufällige
   Linearkombination ALLER Quellpakete (Koeffizienten aus SHAKE256(Sitzung, Paketnummer)). Der Empfänger braucht
   IRGENDWELCHE K Pakete (mit sehr hoher Wahrscheinlichkeit; bei GF(256) fehlt mit K Paketen nur in ≈ 0,4 % der
   Fälle eines – dann reicht ein weiteres). Verlorene Rahmen müssen also nicht gezielt wiederholt werden: jedes
   neue Zusatzpaket hilft, auch aus anderen Aufnahmen oder späteren Sendungen („Nachschub“)."""
import hashlib
from functools import lru_cache

from tropfen import resources
from tropfen.deps import np, _need_numpy


@lru_cache(maxsize=1)
def _gf_tables():
    """Exp/Log-Tafeln und volle Multiplikationstafel 256×256 für GF(2^8) mit Polynom x^8+x^4+x^3+x^2+1 (0x11D)."""
    exp = np.zeros(512, dtype=np.int64); log = np.zeros(256, dtype=np.int64)
    x = 1
    for i in range(255):
        exp[i] = x; log[x] = i
        x <<= 1
        if x & 0x100: x ^= 0x11D
    exp[255:510] = exp[:255]
    a = np.arange(256)
    mul = exp[(log[a][:, None] + log[a][None, :]) % 255].astype(np.uint8)
    mul[0, :] = 0; mul[:, 0] = 0
    inv = np.zeros(256, dtype=np.uint8); inv[1:] = exp[(255 - log[a[1:]]) % 255]
    return mul, inv


def repair_coeffs(sid: bytes, esi: int, K: int):
    """Koeffizienten (K Bytes) des Zusatzpakets esi – nie alle null."""
    c = np.frombuffer(hashlib.shake_256(b"Tropfen/fountain/v1|" + sid + int(esi).to_bytes(4, "big")).digest(K),
                      dtype=np.uint8).copy()
    if not c.any(): c[esi % K] = 1
    return c


def encode_symbol(source, sid: bytes, esi: int):
    """Paketinhalt (T Bytes) für Paketnummer esi: < K = Quellpaket, sonst Linearkombination."""
    K = source.shape[0]
    if esi < K: return source[esi].tobytes()
    mul, _inv = _gf_tables()
    c = repair_coeffs(sid, esi, K)
    acc = np.zeros(source.shape[1], dtype=np.uint8)
    for j in np.flatnonzero(c):
        acc ^= mul[c[j], source[j]]
    return acc.tobytes()


def solve(A, B):
    """Löst A·X = B über GF(256) (A: r×m, B: r×T, r ≥ m) per Gauß-Elimination. Rückgabe X (m×T) oder None,
       wenn der Rang noch nicht reicht."""
    mul, inv = _gf_tables()
    r, m = A.shape
    M = np.concatenate([A, B], axis=1).astype(np.uint8)
    row = 0
    for col in range(m):
        if col % 16 == 0: resources.checkpoint()
        nz = np.flatnonzero(M[row:, col])
        if not nz.size: return None
        p = row + int(nz[0])
        if p != row: M[[row, p]] = M[[p, row]]
        M[row] = mul[inv[M[row, col]], M[row]]
        others = np.flatnonzero(M[:, col]); others = others[others != row]
        if others.size:
            M[others] ^= mul[M[others, col][:, None], M[row][None, :]]
        row += 1
    return M[:m, m:]


class FountainDecoder:
    """Sammelt Pakete EINER Sitzung (Quell- und Zusatzpakete in beliebiger Reihenfolge, Doppelte egal)."""

    def __init__(self, K: int, T: int, sid: bytes):
        _need_numpy()
        self.K, self.T, self.sid = K, T, sid
        self.src = {}; self.rep = {}
        self.result = None

    @property
    def have(self) -> int:
        return len(self.src) + len(self.rep)

    def missing(self) -> int:
        """Wie viele Pakete fehlen mindestens noch (0 = fertig; reicht der Rang trotz K Paketen nicht: 1)."""
        if self.result is not None: return 0
        return self.K - self.have if self.have < self.K else 1

    def add(self, esi: int, data: bytes) -> bool:
        if self.result is not None: return True
        if len(data) != self.T: raise ValueError("Fountain: Paketlänge passt nicht zur Sitzung")
        (self.src if esi < self.K else self.rep)[esi] = data
        return self._try()

    def _try(self) -> bool:
        if len(self.src) == self.K:
            self.result = b"".join(self.src[i] for i in range(self.K)); return True
        if self.have < self.K: return False
        miss = [i for i in range(self.K) if i not in self.src]
        mul, _inv = _gf_tables()
        reps = sorted(self.rep)
        A = np.zeros((len(reps), len(miss)), dtype=np.uint8)
        B = np.zeros((len(reps), self.T), dtype=np.uint8)
        known = {j: np.frombuffer(d, dtype=np.uint8) for j, d in self.src.items()}
        for ri, esi in enumerate(reps):
            c = repair_coeffs(self.sid, esi, self.K)
            acc = np.frombuffer(self.rep[esi], dtype=np.uint8).copy()
            for j, v in known.items():
                if c[j]: acc ^= mul[c[j], v]
            B[ri] = acc
            A[ri] = c[miss]
        X = solve(A, B)
        if X is None: return False
        out = dict(self.src)
        for k, j in enumerate(miss): out[j] = X[k].tobytes()
        self.result = b"".join(out[i] for i in range(self.K))
        return True
