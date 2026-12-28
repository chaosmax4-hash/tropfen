"""QR-Codes aus einem Foto oder Scan lesen (3.9.7) – für Notfallkarten und Einmal-QRs, ohne fremde Bibliothek. Gegenstück zu data/qr.py.

   Gelesen wird, was Tropfen druckt: Fehlerkorrektur M, Byte-Modus, Versionen 1–40; mehrere Codes auf einem Bild; gedreht, schräg fotografiert,
   ungleich beleuchtet und leicht gewelltes Papier.
   Ablauf: Graustufen → Schwarz/Weiß (gegen die Helligkeit der Umgebung) → die drei großen Quadrate finden (1:1:3:1:1) → die Fläche entzerren, mit
   den kleinen Quadraten nachgezogen → Felder ablesen → Reed-Solomon. discord/src/qrlesen.js rechnet genauso."""
import itertools, math, time

import numpy as np

from tropfen.data.qr import ECC_PER_BLOCK, MASKS, NUM_BLOCKS, _Q, align_positions, raw_modules

HOECHSTENS_S = 20                                               # auf Bildern voller Kästchen nicht ewig suchen

# ---------------------------------------------------------------- Reed-Solomon über GF(256), Polynom 0x11D
_E, _L = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _E[_i] = _E[_i + 255] = _x; _L[_x] = _i
    _x = _x << 1 ^ (0x11D if _x & 0x80 else 0)


def _mal(a: int, b: int) -> int: return _E[_L[a] + _L[b]] if a and b else 0


def _wert(p: list, x: int) -> int:
    """Polynom (höchste Potenz zuerst) an der Stelle x"""
    y = 0
    for c in p: y = _mal(y, x) ^ c
    return y


def reparieren(block: list, ecc: int):
    """Codewörter eines Blocks berichtigen – None, wenn mehr als ecc/2 falsch sind."""
    s = [_wert(block, _E[i]) for i in range(ecc)]
    if not any(s): return block
    c, b, l, m, bb = [1], [1], 0, 1, 1                          # Berlekamp–Massey; Polynome mit der kleinsten Potenz zuerst
    for n in range(ecc):
        d = s[n]
        for i in range(1, l + 1):
            if i < len(c): d ^= _mal(c[i], s[n - i])
        if not d: m += 1; continue
        f = _E[(_L[d] - _L[bb]) % 255]; neu = c + [0] * max(0, len(b) + m - len(c))
        for i, x in enumerate(b): neu[i + m] ^= _mal(f, x)
        if 2 * l <= n: l, b, bb, m = n + 1 - l, c, d, 1
        else: m += 1
        c = neu
    while c and not c[-1]: c.pop()
    if len(c) - 1 != l or 2 * l > ecc: return None
    n = len(block); wo = [i for i in range(n) if not _wert(c[::-1], _E[(255 - i) % 255])]      # Fehlerstelle i von hinten
    if len(wo) != l: return None
    om = [0] * ecc                                              # Forney
    for i, x in enumerate(s):
        for j, y in enumerate(c):
            if i + j < ecc: om[i + j] ^= _mal(x, y)
    aus = list(block)
    for i in wo:
        xi = _E[(255 - i) % 255]; oben = _wert(om[::-1], xi); unten = 0
        for j in range(1, len(c), 2): unten ^= _mal(c[j], _E[_L[xi] * (j - 1) % 255])
        if not unten: return None
        aus[n - 1 - i] ^= _mal(_mal(oben, _E[(255 - _L[unten]) % 255]), _E[i % 255])
    return None if any(_wert(aus, _E[i]) for i in range(ecc)) else aus


# ---------------------------------------------------------------- Schwarz/Weiß
def _mittel(g: np.ndarray, r: int) -> np.ndarray:
    """Mittelwert im Quadrat ± r um jeden Bildpunkt (Summentabelle)"""
    h, w = g.shape; s = np.zeros((h + 1, w + 1), np.float64); s[1:, 1:] = np.cumsum(np.cumsum(g, 0, dtype=np.float64), 1)
    y0, y1 = np.clip(np.arange(h) - r, 0, h), np.clip(np.arange(h) + r + 1, 0, h); x0, x1 = np.clip(np.arange(w) - r, 0, w), np.clip(np.arange(w) + r + 1, 0, w)
    summe = s[y1][:, x1] - s[y0][:, x1] - s[y1][:, x0] + s[y0][:, x0]
    return summe / ((y1 - y0)[:, None] * (x1 - x0)[None, :])


def _otsu(g: np.ndarray) -> float:
    h = np.bincount(g.astype(np.uint8).ravel(), minlength=256).astype(np.float64); n = np.cumsum(h); s = np.cumsum(h * np.arange(256)); mit = n[-1]
    with np.errstate(divide="ignore", invalid="ignore"): v = (s[-1] * n / mit - s) ** 2 / (n * (mit - n))
    return float(np.nanargmax(np.where(np.isfinite(v), v, -1)))


# ---------------------------------------------------------------- die großen Quadrate
def _passt(l) -> bool:
    e = sum(l) / 7
    return e >= 1 and all(abs(x - f * e) <= (0.55 if f == 1 else 0.9) * e + 0.5 for x, f in zip(l, (1, 1, 3, 1, 1)))


def _laeufe(z: np.ndarray, m: int):
    """Von der Mitte m aus die fünf Längen 1:1:3:1:1 entlang einer Zeile: (Mitte, Längen) oder None"""
    n = len(z)
    if not (0 <= m < n and z[m]): return None
    a = m
    while a > 0 and z[a - 1]: a -= 1
    b = m
    while b < n - 1 and z[b + 1]: b += 1
    l = [0, 0, b - a + 1, 0, 0]; p = a - 1
    for k, dunkel in ((1, False), (0, True)):
        while p >= 0 and bool(z[p]) == dunkel and l[k] <= 2 * l[2]: l[k] += 1; p -= 1
    p = b + 1
    for k, dunkel in ((3, False), (4, True)):
        while p < n and bool(z[p]) == dunkel and l[k] <= 2 * l[2]: l[k] += 1; p += 1
    return ((a + b) / 2, l) if all(l) and _passt(l) else None


def _quadrate(bw: np.ndarray) -> list:
    """Mitten der großen Quadrate: [(x, y, Feldgröße, Treffer)]"""
    h, w = bw.shape; funde = []
    for y in range(0, h, max(1, h // 1100)):
        z = bw[y]; k = np.flatnonzero(z[1:] != z[:-1]) + 1
        if len(k) < 6: continue
        k = np.concatenate(([0], k, [w])); l = np.diff(k).astype(np.float64); d0 = 0 if z[0] else 1
        if len(l) < 5: continue
        s = l[:-4] + l[1:-3] + l[2:-2] + l[3:-1] + l[4:]; e = s / 7; t = 0.55 * e + 0.5
        gut = (e >= 1) & (abs(l[:-4] - e) <= t) & (abs(l[1:-3] - e) <= t) & (abs(l[2:-2] - 3 * e) <= 0.9 * e + 0.5) & (abs(l[3:-1] - e) <= t) & (abs(l[4:] - e) <= t)
        for i in np.flatnonzero(gut):
            if (i & 1) != d0: continue                                  # muss mit Schwarz anfangen
            cx = int((k[i + 2] + k[i + 3]) // 2); v = _laeufe(bw[:, cx], y)
            if not v: continue
            cy = v[0]; q = _laeufe(bw[int(round(cy))], cx)
            if not q: continue
            cx2, mo = q[0], (sum(v[1]) + sum(q[1])) / 14
            if not 0.5 < sum(v[1]) / sum(q[1]) < 2: continue
            for f in funde:
                if abs(f[0] - cx2) < 2 * mo and abs(f[1] - cy) < 2 * mo:
                    n = f[3]; f[0] = (f[0] * n + cx2) / (n + 1); f[1] = (f[1] * n + cy) / (n + 1); f[2] = (f[2] * n + mo) / (n + 1); f[3] += 1; break
            else: funde.append([cx2, cy, mo, 1])
    return sorted(([x, y, m, n] for x, y, m, n in funde if n >= 2), key=lambda f: -f[3])[:24]


# ---------------------------------------------------------------- entzerren und ablesen
def _abbildung(von, nach) -> np.ndarray:
    """Projektive Abbildung (3×3) aus Punktpaaren: drei → ohne Fluchtpunkt, ab vier mit; mehr → kleinster Fehler"""
    a, b = [], []
    for (x, y), (u, v) in zip(von, nach):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]; b += [u, v]
    a, b = np.array(a, np.float64), np.array(b, np.float64)
    if len(von) == 3: return np.append(np.append(np.linalg.solve(a[:, :6], b), [0, 0]), 1).reshape(3, 3)
    return np.append(np.linalg.lstsq(a, b, rcond=None)[0], 1).reshape(3, 3)


def _hin(m: np.ndarray, x, y):
    n = m[2, 0] * x + m[2, 1] * y + m[2, 2]
    return (m[0, 0] * x + m[0, 1] * y + m[0, 2]) / n, (m[1, 0] * x + m[1, 1] * y + m[1, 2]) / n


def _lesen(bw: np.ndarray, x, y) -> np.ndarray:
    h, w = bw.shape; xi, yi = (np.floor(np.clip(np.nan_to_num(k, nan=-1.0), -1, 1e6)).astype(int) for k in (x, y)); drin = (xi >= 0) & (yi >= 0) & (xi < w) & (yi < h)
    return np.where(drin, bw[np.clip(yi, 0, h - 1), np.clip(xi, 0, w - 1)], False)


_FX, _FY = (k.ravel() for k in np.meshgrid(np.arange(-2, 3), np.arange(-2, 3)))
_KLEIN = np.maximum(abs(_FX), abs(_FY)) != 1


def _klein_suchen(bw, m, u, v, weit: float):
    """Das kleine Quadrat (5 × 5 Felder) nahe der erwarteten Stelle (u, v): seine Mitte im Bild oder None"""
    def treffer(du, dv):                                       # alle Verschiebungen auf einmal
        x, y = _hin(m, u + du[:, None] + _FX, v + dv[:, None] + _FY)
        return (_lesen(bw, x, y) == _KLEIN).sum(1)
    n = int(math.ceil(weit * 3)); du, dv = (k.ravel() / 3 for k in np.meshgrid(np.arange(-n, n + 1), np.arange(-n, n + 1)))
    p = treffer(du, dv) - 0.1 * np.hypot(du, dv) / max(1, weit); k = int(np.argmax(p))
    if p[k] < 21.5: return None                                        # höchstens drei der 25 Felder falsch
    fu, fv = (z.ravel() / 8 for z in np.meshgrid(np.arange(-5, 6), np.arange(-5, 6))); fu, fv = fu + du[k], fv + dv[k]
    q = treffer(fu, fv); gut = q >= q.max() - 1                        # genauer: Mitte aller Stellen in der Nähe, die genauso gut passen
    return tuple(float(z) for z in _hin(m, u + fu[gut].mean(), v + fv[gut].mean()))


def _formatzahl(maske: int) -> int:
    d = maske; r = d                                            # Fehlerkorrektur M = 00
    for _ in range(10): r = (r << 1) ^ ((r >> 9) * 0x537)
    return (d << 10 | r) ^ 0x5412


_FORMATE = [_formatzahl(k) for k in range(8)]
_FEST = {}


def _felder(ver: int):
    if ver not in _FEST: q = _Q(ver); q.functions(); _FEST[ver] = np.array(q.f)
    return _FEST[ver]


def _entziffern(m: np.ndarray, ver: int):
    """Matrix der dunklen Felder → Bytes oder None"""
    s = len(m); g = lambda x, y: int(m[y][x])
    a = [g(8, i) for i in range(6)] + [g(8, 7), g(8, 8), g(7, 8)] + [g(14 - i, 8) for i in range(9, 15)]
    b = [g(s - 1 - i, 8) for i in range(8)] + [g(8, s - 15 + i) for i in range(8, 15)]
    za, zb = (sum(x << i for i, x in enumerate(l)) for l in (a, b))
    abstand = [min(bin(za ^ f).count("1"), bin(zb ^ f).count("1")) for f in _FORMATE]; maske = min(range(8), key=lambda k: abstand[k])
    if abstand[maske] > 3: return None
    fest, fn, bits, rechts = _felder(ver), MASKS[maske], [], s - 1
    while rechts >= 1:
        if rechts == 6: rechts = 5
        for vert in range(s):
            for j in (0, 1):
                x = rechts - j; y = s - 1 - vert if (rechts + 1) & 2 == 0 else vert
                if not fest[y][x]: bits.append(bool(m[y][x]) ^ fn(x, y))
        rechts -= 2
    n = raw_modules(ver) // 8; cw = [int("".join("1" if x else "0" for x in bits[i:i + 8]), 2) for i in range(0, n * 8, 8)]
    nb, ecl = NUM_BLOCKS[ver], ECC_PER_BLOCK[ver]; kurz, lang = nb - n % nb, n // nb; bloecke = [[] for _ in range(nb)]; p = 0
    for i in range(lang + 1):
        for j in range(nb):
            if i == lang - ecl and j < kurz: continue                  # die kurzen Blöcke haben ein Datenwort weniger
            bloecke[j].append(cw[p]); p += 1
    daten = []
    for b_ in bloecke:
        r = reparieren(b_, ecl)
        if r is None: return None
        daten += r[:-ecl]
    z = "".join(f"{x:08b}" for x in daten); aus, p = b"", 0
    while p + 4 <= len(z):
        art = int(z[p:p + 4], 2); p += 4
        if art == 0: break
        if art != 4: return None                                       # nur Byte-Modus (so schreibt ihn data/qr.py)
        k = 8 if ver <= 9 else 16; menge = int(z[p:p + k] or "0", 2); p += k
        if p + 8 * menge > len(z): return None
        aus += bytes(int(z[p + 8 * i:p + 8 * i + 8], 2) for i in range(menge)); p += 8 * menge
    return aus or None


def _code(bw: np.ndarray, a, b, c):
    """a links oben, b rechts oben, c links unten → Bytes oder None"""
    def laenge(p, q):                                          # in Feldern; gemessen wurde waagerecht und senkrecht, bei gedrehten Codes also zu lang
        x, y = abs(p[0] - q[0]), abs(p[1] - q[1]); l = math.hypot(x, y); return l / ((p[2] + q[2]) / 2 * max(x, y) / l)
    roh = (laenge(a, b) + laenge(a, c)) / 2 + 7; v0 = round((roh - 17) / 4)
    for ver in sorted({v for v in range(v0 - 3, v0 + 4) if 1 <= v <= 40}, key=lambda v: abs(17 + 4 * v - roh)):
        s = 17 + 4 * ver; vier = [(3.5, 3.5), (s - 3.5, 3.5), (3.5, s - 3.5)]; m = _abbildung(vier, [a[:2], b[:2], c[:2]])
        stellen = align_positions(ver); wege = []
        if len(stellen) == 2:
            p = _klein_suchen(bw, m, s - 6.5, s - 6.5, 3 + s / 25)
            if p: wege = [(_abbildung([*vier, (s - 6.5, s - 6.5)], [a[:2], b[:2], c[:2], p]), None)]
        elif stellen:
            wege = [_nachziehen(bw, vier, [a[:2], b[:2], c[:2]], stellen, s)]
            if wege[0][0] is None: continue
        if len(stellen) < 3: wege += [(x, None) for x in _vierte_ecke(bw, vier, (a, b, c), ver, s)]
        for m, schub in wege:
            takt = np.arange(8, s - 8); soll = takt % 2 == 0                # Taktlinien: abwechselnd dunkel und hell – stimmt die Version?
            if max((_lesen(bw, *_hin(m, *q)) == soll).mean() for q in ((takt + 0.5, np.full(len(takt), 6.5)), (np.full(len(takt), 6.5), takt + 0.5))) < 0.65: continue
            x, y = np.meshgrid(np.arange(s) + 0.5, np.arange(s) + 0.5); mehr = np.zeros((s, s))
            for du, dv, g in ((0, 0, 2.0), (-0.22, 0, 1), (0.22, 0, 1), (0, -0.22, 1), (0, 0.22, 1)):
                px, py = _hin(m, x + du, y + dv)
                if schub is not None: px, py = px + schub[0], py + schub[1]
                mehr += g * _lesen(bw, px, py)
            aus = _entziffern(mehr > 3, ver)
            if aus: return aus
    return None


def _vierte_ecke(bw, vier, drei, ver, s) -> list:
    """Kleine Codes haben kein (oder ein verdecktes) kleines Quadrat, an dem man die Schräge sieht: verschiedene vierte Ecken probieren und an den
       festen Feldern messen, wie gut sie passen → die besten Abbildungen"""
    a, b, c = drei; ex, ey = ((b[0] - a[0]) / (s - 7), (b[1] - a[1]) / (s - 7)), ((c[0] - a[0]) / (s - 7), (c[1] - a[1]) / (s - 7)); q = _Q(ver); q.functions()
    fest = np.array(q.f); fest[8, :], fest[:, 8] = False, False; vv, uu = np.nonzero(fest); soll = np.array(q.m)[vv, uu]; aus = {}

    def messen(i, j):
        if (i, j) in aus: return
        du, dv = i * s / 60, j * s / 60; d = (b[0] + c[0] - a[0] + du * ex[0] + dv * ey[0], b[1] + c[1] - a[1] + du * ex[1] + dv * ey[1])
        m = _abbildung([*vier, (s - 3.5, s - 3.5)], [a[:2], b[:2], c[:2], d]); aus[i, j] = ((_lesen(bw, *_hin(m, uu + 0.5, vv + 0.5)) == soll).mean() - 1e-4 * math.hypot(du, dv), m)
    for i in range(-8, 9, 4):                                          # erst grob, dann um die besten Stellen herum genauer
        for j in range(-8, 9, 4): messen(i, j)
    for schritt in (2, 1):
        for i, j in sorted(aus, key=lambda k: -aus[k][0])[:3]:
            for di in (-schritt, 0, schritt):
                for dj in (-schritt, 0, schritt): messen(i + di, j + dj)
    return [m for p, m in sorted(aus.values(), key=lambda x: -x[0])[:8] if p > 0.8]


def _nachziehen(bw, von, nach, stellen, s):
    """Die kleinen Quadrate der Reihe nach suchen, von den großen aus nach innen: Jedes gefundene sagt genauer voraus, wo das nächste liegt. So
       kommt auch ein schräg fotografierter Code heraus, bei dem man die vierte Ecke nicht raten kann.
       Rückgabe: Abbildung und – für gewelltes Papier – die Verschiebung (x, y) jedes Feldes, zwischen den Quadraten gerade verbunden."""
    n = len(stellen); wo = {}; von, nach = list(von), list(nach)
    offen = [(i, j) for i in range(n) for j in range(n) if (i, j) not in ((0, 0), (n - 1, 0), (0, n - 1))]
    fest = [(3.5, 3.5), (s - 3.5, 3.5), (3.5, s - 3.5)]
    while offen:
        nah = lambda q: min(math.hypot(stellen[q[0]] + 0.5 - x, stellen[q[1]] + 0.5 - y) for x, y in fest)
        q = min(offen, key=nah); offen.remove(q); u, v = stellen[q[0]] + 0.5, stellen[q[1]] + 0.5; m = _abbildung(von, nach)
        p = _klein_suchen(bw, m, u, v, 1.3 + 0.07 * nah(q))
        if p: wo[q] = p; von.append((u, v)); nach.append(p); fest.append((u, v))
        elif not wo and n * n - 3 - len(offen) >= 4: return None, None      # die vier nächsten fehlen alle: falsche Version oder gar kein Code
    m = _abbildung(von, nach); dx, dy, da = np.zeros((n, n)), np.zeros((n, n)), np.zeros((n, n), bool)
    for (i, j), p in wo.items(): ex, ey = _hin(m, stellen[i] + 0.5, stellen[j] + 0.5); dx[j, i], dy[j, i], da[j, i] = p[0] - ex, p[1] - ey, True
    for (i, j), k in (((0, 0), 0), ((n - 1, 0), 1), ((0, n - 1), 2)):
        ex, ey = _hin(m, *von[k]); dx[j, i], dy[j, i], da[j, i] = nach[k][0] - ex, nach[k][1] - ey, True
    for j, i in zip(*np.nonzero(~da)):                                 # nicht gefunden: Mittel der Nachbarn
        nb = [(b, a) for b, a in ((j - 1, i), (j + 1, i), (j, i - 1), (j, i + 1)) if 0 <= a < n and 0 <= b < n and da[b, a]]
        if nb: dx[j, i], dy[j, i] = np.mean([dx[k] for k in nb]), np.mean([dy[k] for k in nb])
    felder, st = np.arange(s) + 0.5, np.array(stellen) + 0.5
    flaeche = lambda d: np.array([np.interp(felder, st, spalte) for spalte in np.array([np.interp(felder, st, z) for z in d]).T]).T
    return m, (flaeche(dx), flaeche(dy))


@np.errstate(all="ignore")
def finden(grau: np.ndarray) -> list:
    """Alle QR-Codes in einem Graustufenbild (0 schwarz … 255 weiß): [bytes], von oben nach unten, dann von links nach rechts"""
    g = np.asarray(grau, np.float64); h, w = g.shape; funde = {}
    if min(h, w) < 21: return []
    ende = time.monotonic() + HOECHSTENS_S
    versuche = [lambda: g <= _otsu(g)] + [lambda r=r, t=t: g < _mittel(g, r) * t for r, t in ((max(8, min(h, w) // 16), 0.92), (max(6, min(h, w) // 40), 0.94), (max(10, min(h, w) // 8), 0.88))]
    for schwelle in versuche:
        bw = schwelle(); q = _quadrate(bw); belegt = set(); drei = []
        for t in itertools.combinations(range(len(q)), 3):
            p = [q[i] for i in t]; mo = [x[2] for x in p]
            if max(mo) > 1.8 * min(mo): continue
            ab = lambda i, j: math.hypot(p[i][0] - p[j][0], p[i][1] - p[j][1])
            k = max(range(3), key=lambda i: ab((i + 1) % 3, (i + 2) % 3)); a, b, c = p[k], p[(k + 1) % 3], p[(k + 2) % 3]      # der Ecke liegt die längste Seite gegenüber
            l1, l2, l3 = ab(k, (k + 1) % 3), ab(k, (k + 2) % 3), ab((k + 1) % 3, (k + 2) % 3)
            if not 0.6 < l1 / l2 < 1.7 or l1 < 10 * min(mo) or not 0.75 < l3 / math.hypot(l1, l2) < 1.3: continue
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0: b, c = c, b
            schief = abs(math.log(l1 / l2)) + abs(l3 / math.hypot(l1, l2) - 1) + max(mo) / min(mo) - 1 + 6 / min(x[3] for x in p)
            drei.append((schief, t, a, b, c))
        for _s, t, a, b, c in sorted(drei, key=lambda x: x[0])[:60]:           # die geradesten Dreiecke zuerst
            if belegt & set(t): continue
            if time.monotonic() > ende: break
            try: x = _code(bw, a, b, c)
            except (np.linalg.LinAlgError, ValueError, OverflowError): x = None                        # Zufallsfund, kein Code
            if x: belegt |= set(t); funde.setdefault(x, (a[1], a[0]))
        if funde and len(q) - len(belegt) < 3: break
    return [t for t, _wo in sorted(funde.items(), key=lambda x: (round(x[1][0] / max(1, h) * 12), x[1][1]))]


def aus_datei(pfad: str) -> list:
    """Texte aller QR-Codes in einer Bilddatei (PNG, JPG …)"""
    from tropfen.core.stego import image_read
    with open(pfad, "rb") as f: b, h, px = image_read(f.read(64 << 20), 6_000_000)
    a = np.frombuffer(bytes(px), np.uint8).reshape(h, b, 4).astype(np.float64)
    grau = (a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114) * (a[..., 3] / 255) + 255 - a[..., 3]        # durchsichtig = weiß
    aus = []
    for t in finden(grau):
        try: aus.append(t.decode("utf-8"))
        except UnicodeDecodeError: pass
    return aus
