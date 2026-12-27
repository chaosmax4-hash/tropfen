"""Kleine Bilder der Oberfläche (3.9.7) – im Programm gezeichnet statt als Dateien: abgerundete Knöpfe und Felder, Haken,
Radiopunkt, Pfeil, Bildlaufschieber. So passen sie zu jeder Farbe und jeder Bildschirm-Skalierung und bleiben scharf.

Alles entsteht aus Abständen zur Kante (Kantenglättung = Anteil des Pixels, der innen liegt). Ausgabe: PNG-Bytes mit
Transparenz, die Tk ohne Zusatzpakete liest. „neun“-Bilder teilt ttk in 3 × 3 Felder: die Ecken bleiben, die Mitte wird gekachelt.
Tempo: Windows braucht für jede Kachel mit halb durchsichtigen Pixeln rund hundertmal so lang wie für eine deckende – eine Seite baute sich dadurch
sichtbar langsam auf. Darum sind Knöpfe, Felder und Karten ganz deckend (Ecken in der Farbe dahinter) und ihre Mitte ist groß."""
import struct, zlib
from math import hypot


def rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mischen(a: str, b: str, t: float) -> str:
    """Farbe zwischen a (t = 0) und b (t = 1)."""
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(rgb(a), rgb(b)))


def png(b: int, h: int, zeilen) -> bytes:
    """RGBA-Zeilen (bytes, je 4·b lang) → PNG-Datei."""
    def teil(art, d): return struct.pack(">I", len(d)) + art + d + struct.pack(">I", zlib.crc32(art + d))
    return (b"\x89PNG\r\n\x1a\n" + teil(b"IHDR", struct.pack(">IIBBBBB", b, h, 8, 6, 0, 0, 0))
            + teil(b"IDAT", zlib.compress(b"".join(b"\0" + z for z in zeilen), 6)) + teil(b"IEND", b""))


def _anteil(d: float) -> float:
    """Wie viel vom Pixel liegt innen? d = Abstand der Pixelmitte zur Kante (innen negativ)."""
    return 0.0 if d >= 0.5 else 1.0 if d <= -0.5 else 0.5 - d


def _pixel(schichten) -> bytes:
    """Schichten [(Farbe, Deckung), …] von unten nach oben übereinander → 4 Byte RGBA."""
    r = g = b = a = 0.0
    for (fr, fg, fb), k in schichten:
        if k <= 0: continue
        r, g, b, a = fr * k + r * (1 - k), fg * k + g * (1 - k), fb * k + b * (1 - k), k + a * (1 - k)
    if a <= 0: return b"\0\0\0\0"
    return bytes((min(255, round(r / a)), min(255, round(g / a)), min(255, round(b / a)), min(255, round(a * 255))))


def neun(r: int, mitte, fuell, rand: str, dicke: float, grund: str) -> bytes:
    """Abgerundetes Rechteck zum Kacheln: Eckradius r, dazwischen „mitte“ = (Breite, Höhe) in Pixeln, außerhalb der Ecken die Farbe „grund“."""
    n = r + 1                                                     # eine Ecke (gespiegelt für die anderen drei)
    ff, fr, fg = rgb(fuell), rgb(rand), rgb(grund)

    def punkt(x, y):
        d = hypot(r - x - 0.5, r - y - 0.5) - r if x < r and y < r else -min(x, y) - 0.5
        return _pixel([(fg, 1.0), (fr, _anteil(d)), (ff, _anteil(d + dicke))])
    ecke = [[punkt(x, y) for x in range(n)] for y in range(n)]
    ganz = [b"".join(z) + z[-1] * mitte[0] + b"".join(reversed(z)) for z in ecke]
    return png(2 * n + mitte[0], 2 * n + mitte[1], ganz + [ganz[-1]] * mitte[1] + ganz[::-1])


def _strecke(px, py, ax, ay, bx, by) -> float:
    """Abstand eines Punktes zu einer Strecke."""
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return hypot(px - ax - t * dx, py - ay - t * dy)


def _bild(b: int, h: int, schichten) -> bytes:
    return png(b, h, [b"".join(_pixel(schichten(x + 0.5, y + 0.5)) for x in range(b)) for y in range(h)])


def pille(dick: int, lang: int, r: float, luft: float, fuell: str, grund: str, senkrecht: bool) -> bytes:
    """Schieber einer Bildlaufleiste: dick × lang, rundum „luft“ Abstand zur Rinne (Farbe grund). Die Mitte wird gekachelt und ist darum lang."""
    n, f, g = dick | 1, rgb(fuell), rgb(grund); m = n / 2

    def punkt(x, y):
        qx, qy = abs(x + 0.5 - m) - (m - luft) + r, abs(y + 0.5 - m) - (m - luft) + r
        return _pixel([(g, 1.0), (f, _anteil(min(max(qx, qy), 0.0) + hypot(max(qx, 0.0), max(qy, 0.0)) - r))])
    reihen = [[punkt(x, y) for x in range(n)] for y in range(n)]; k, mehr = n // 2, max(0, lang - n)
    if senkrecht:
        z = [b"".join(r_) for r_ in reihen]; return png(n, n + mehr, z[:k] + [z[k]] * (mehr + 1) + z[k + 1:])
    return png(n + mehr, n, [b"".join(r_[:k]) + r_[k] * (mehr + 1) + b"".join(r_[k + 1:]) for r_ in reihen])


def haken(g: int, luft: int, fuell, rand, zeichen=None, dicke: float = 1.0) -> bytes:
    """Kästchen g × g (abgerundet), mit zeichen=Farbe angekreuzt; rechts bleibt „luft“ frei (Abstand zur Schrift)."""
    r, f, k, z = g * 0.22, rgb(fuell), rgb(rand), rgb(zeichen) if zeichen else None
    m, s = g / 2, max(1.0, g * 0.065)

    def schichten(x, y):
        qx, qy = abs(x - m) - m + r, abs(y - m) - m + r
        d = min(max(qx, qy), 0.0) + hypot(max(qx, 0.0), max(qy, 0.0)) - r
        aus = [(k, _anteil(d)), (f, _anteil(d + dicke))]
        if z: aus.append((z, _anteil(min(_strecke(x, y, g * 0.26, g * 0.52, g * 0.43, g * 0.69),
                                         _strecke(x, y, g * 0.43, g * 0.69, g * 0.75, g * 0.33)) - s)))
        return aus
    return _bild(g + luft, g, schichten)


def punkt(g: int, luft: int, fuell, rand, zeichen=None, dicke: float = 1.0) -> bytes:
    """Radioknopf: Kreis, mit zeichen=Farbe ausgewählt."""
    f, k, z, m = rgb(fuell), rgb(rand), rgb(zeichen) if zeichen else None, g / 2

    def schichten(x, y):
        d = hypot(x - m, y - m)
        aus = [(k, _anteil(d - m)), (f, _anteil(d - m + dicke))]
        if z: aus.append((z, _anteil(d - g * 0.21)))
        return aus
    return _bild(g + luft, g, schichten)


def pfeil(b: int, h: int, farbe, auf: bool = False) -> bytes:
    """Offener Pfeil nach unten (Auswahlliste) oder oben, in der Mitte von b × h."""
    f, w, m, n = rgb(farbe), min(b, h) * 0.24, b / 2, h / 2
    o, u = (n + w / 2, n - w / 2) if auf else (n - w / 2, n + w / 2)
    s = max(0.6, min(b, h) * 0.055)
    return _bild(b, h, lambda x, y: [(f, _anteil(min(_strecke(x, y, m - w, o, m, u), _strecke(x, y, m, u, m + w, o)) - s))])
