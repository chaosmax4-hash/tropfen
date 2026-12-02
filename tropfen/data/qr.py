"""QR-Code-Erzeuger (Punkt 34) ohne Fremdbibliothek: Byte-Modus, Fehlerkorrektur M, Versionen 1–40.
Nach ISO/IEC 18004 (Aufbau wie Nayuki „QR Code generator“, MIT). discord/src/qr.js erzeugt dieselbe Matrix.

  m = encode(b"Hallo")      -> Liste von Zeilen (True = dunkel), Größe 17 + 4·Version
"""

# Fehlerkorrektur-Stufe M: Prüfbytes je Block und Anzahl Blöcke je Version (Index = Version)
ECC_PER_BLOCK = [-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28, 28, 28,
                 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28]
NUM_BLOCKS = [-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26, 28, 29,
              31, 33, 35, 37, 38, 40, 43, 45, 47, 49]
FORMAT_M = 0


def raw_modules(ver: int) -> int:
    r = (16 * ver + 128) * ver + 64
    if ver >= 2:
        n = ver // 7 + 2
        r -= (25 * n - 10) * n - 55
        if ver >= 7: r -= 36
    return r


def data_codewords(ver: int) -> int:
    return raw_modules(ver) // 8 - ECC_PER_BLOCK[ver] * NUM_BLOCKS[ver]


def capacity(ver: int) -> int:
    """Nutzbytes im Byte-Modus"""
    return (data_codewords(ver) * 8 - 4 - (8 if ver <= 9 else 16)) // 8


def _mul(x: int, y: int) -> int:
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _divisor(degree: int):
    r = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            r[j] = _mul(r[j], root)
            if j + 1 < degree: r[j] ^= r[j + 1]
        root = _mul(root, 2)
    return r


def _remainder(data, div):
    r = [0] * len(div)
    for b in data:
        f = b ^ r.pop(0)
        r.append(0)
        for i, c in enumerate(div): r[i] ^= _mul(c, f)
    return r


def align_positions(ver: int):
    if ver == 1: return []
    n = ver // 7 + 2
    step = (ver * 8 + n * 3 + 5) // (n * 4 - 4) * 2
    size = ver * 4 + 17
    return list(reversed([size - 7 - i * step for i in range(n - 1)] + [6]))


def _codewords(data: bytes, ver: int):
    bits = []
    def put(v, n):
        for i in range(n - 1, -1, -1): bits.append((v >> i) & 1)
    put(4, 4); put(len(data), 8 if ver <= 9 else 16)
    for b in data: put(b, 8)
    cap = data_codewords(ver) * 8
    put(0, min(4, cap - len(bits)))
    put(0, (-len(bits)) % 8)
    pad = 0xEC
    while len(bits) < cap: put(pad, 8); pad ^= 0xEC ^ 0x11
    dc = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    nb, ecl = NUM_BLOCKS[ver], ECC_PER_BLOCK[ver]
    raw = raw_modules(ver) // 8
    nshort, slen = nb - raw % nb, raw // nb
    div, blocks, k = _divisor(ecl), [], 0
    for i in range(nb):
        d = dc[k:k + slen - ecl + (0 if i < nshort else 1)]; k += len(d)
        e = _remainder(d, div)
        if i < nshort: d = d + [0]
        blocks.append(d + e)
    out = []
    for i in range(len(blocks[0])):
        for j, b in enumerate(blocks):
            if i != slen - ecl or j >= nshort: out.append(b[i])
    return out


MASKS = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0, lambda x, y: (x + y) % 3 == 0,
         lambda x, y: (x // 3 + y // 2) % 2 == 0, lambda x, y: x * y % 2 + x * y % 3 == 0,
         lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0, lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]


class _Q:
    def __init__(self, ver):
        self.ver, self.size = ver, ver * 4 + 17
        self.m = [[False] * self.size for _ in range(self.size)]
        self.f = [[False] * self.size for _ in range(self.size)]

    def setf(self, x, y, dark):
        self.m[y][x] = bool(dark); self.f[y][x] = True

    def functions(self):
        s = self.size
        for i in range(s): self.setf(6, i, i % 2 == 0); self.setf(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (s - 4, 3), (3, s - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    x, y = cx + dx, cy + dy
                    if 0 <= x < s and 0 <= y < s: self.setf(x, y, max(abs(dx), abs(dy)) not in (2, 4))
        al = align_positions(self.ver); n = len(al)
        for i in range(n):
            for j in range(n):
                if (i == 0 and j == 0) or (i == 0 and j == n - 1) or (i == n - 1 and j == 0): continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3): self.setf(al[i] + dx, al[j] + dy, max(abs(dx), abs(dy)) != 1)
        self.format_bits(0)
        if self.ver >= 7:
            r = self.ver
            for _ in range(12): r = (r << 1) ^ ((r >> 11) * 0x1F25)
            bits = self.ver << 12 | r
            for i in range(18):
                b = (bits >> i) & 1; a, c = s - 11 + i % 3, i // 3
                self.setf(a, c, b); self.setf(c, a, b)

    def format_bits(self, mask):
        d = FORMAT_M << 3 | mask
        r = d
        for _ in range(10): r = (r << 1) ^ ((r >> 9) * 0x537)
        bits = (d << 10 | r) ^ 0x5412
        g = lambda i: (bits >> i) & 1
        s = self.size
        for i in range(6): self.setf(8, i, g(i))
        self.setf(8, 7, g(6)); self.setf(8, 8, g(7)); self.setf(7, 8, g(8))
        for i in range(9, 15): self.setf(14 - i, 8, g(i))
        for i in range(8): self.setf(s - 1 - i, 8, g(i))
        for i in range(8, 15): self.setf(8, s - 15 + i, g(i))
        self.setf(8, s - 8, True)

    def place(self, cw):
        i, s, n = 0, self.size, len(cw) * 8
        right = s - 1
        while right >= 1:
            if right == 6: right = 5
            for vert in range(s):
                for j in range(2):
                    x = right - j
                    up = ((right + 1) & 2) == 0
                    y = s - 1 - vert if up else vert
                    if not self.f[y][x] and i < n:
                        self.m[y][x] = bool((cw[i >> 3] >> (7 - (i & 7))) & 1); i += 1
            right -= 2

    def mask(self, k):
        fn = MASKS[k]
        for y in range(self.size):
            for x in range(self.size):
                if not self.f[y][x] and fn(x, y): self.m[y][x] = not self.m[y][x]

    def penalty(self):
        """Strafpunkte wie in der Norm (vereinfacht bei Regel 3; Python und JavaScript rechnen identisch)."""
        s, m, p = self.size, self.m, 0
        for line in [m[y] for y in range(s)] + [[m[y][x] for y in range(s)] for x in range(s)]:
            run, prev = 0, None
            for v in line:
                if v == prev: run += 1
                else:
                    if run >= 5: p += 3 + run - 5
                    run, prev = 1, v
            if run >= 5: p += 3 + run - 5
            st = "".join("1" if v else "0" for v in line)
            for pat in ("10111010000", "00001011101"):
                i = st.find(pat)
                while i >= 0: p += 40; i = st.find(pat, i + 1)
        for y in range(s - 1):
            for x in range(s - 1):
                c = m[y][x]
                if c == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]: p += 3
        dark = sum(sum(1 for v in row if v) for row in m)
        total = s * s
        k = (abs(dark * 20 - total * 10) + total - 1) // total - 1
        return p + max(0, k) * 10


def encode(data, min_ver: int = 1):
    if isinstance(data, str): data = data.encode("utf-8")
    ver = next((v for v in range(max(1, min_ver), 41) if capacity(v) >= len(data)), None)
    if ver is None: raise ValueError(f"Zu viele Daten für einen QR-Code ({len(data)} Byte, höchstens {capacity(40)}).")
    cw = _codewords(bytes(data), ver)
    best = None
    for k in range(8):
        q = _Q(ver); q.functions(); q.place(cw); q.mask(k); q.format_bits(k)
        pen = q.penalty()
        if best is None or pen < best[0]: best = (pen, q)
    return best[1].m


def to_svg(m, scale: int = 6, border: int = 4) -> str:
    n = len(m) + 2 * border
    path = "".join(f"M{x + border},{y + border}h1v1h-1z" for y, row in enumerate(m) for x, v in enumerate(row) if v)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" width="{n * scale}" height="{n * scale}" '
            f'shape-rendering="crispEdges"><rect width="100%" height="100%" fill="#fff"/><path d="{path}" fill="#000"/></svg>')
