"""Steganografie (Punkt 32): eine verschlüsselte Tropfen-Datei (.trpf) unsichtbar in einem PNG-Bild verstecken.
Gleiches Verfahren in App (Python) und Plugin/Web (discord/src/stego.js).

Einbettung: Nutzlast = "TRSG" ‖ u32_be(n) ‖ Daten(n) ‖ u32_be(CRC-32(Daten)); jedes Bit (MSB zuerst) ersetzt das
niedrigste Bit von R, G, B (Alpha bleibt) der Pixel zeilenweise von links oben. Kapazität = Breite·Höhe·3/8 − 12 Byte.
Ergebnis ist immer ein 8-Bit-RGBA-PNG (verlustfrei – Discord/Mail liefern die Originaldatei aus, Vorschaubilder
dürfen umgerechnet werden). Die Daten sind bereits mit Tropfen verschlüsselt; das Bild verbirgt nur, DASS es sie gibt.
PNG-Lesen/-Schreiben ohne Fremdbibliothek (8 Bit, Graustufen/RGB/Palette/±Alpha, alle Filter, ohne Interlace)."""
import math, struct, sys, zlib
from array import array
from itertools import accumulate

try:                                                       # optional: nur noch für Fotos mit den Filtern Average/Paeth
    import numpy as _np
except Exception:
    _np = None

MAGIC = b"TRSG"
MAX_PIXELS = 3_000_000                                     # größere Fotos werden vorher verkleinert (schneller, reicht)
PNG_SIG = b"\x89PNG\r\n\x1a\n"


class StegoError(ValueError):
    pass


# ---------------------------------------------------------------- PNG
def _paeth(a, b, c):
    p = a + b - c; pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def png_read(data: bytes):
    """-> (breite, höhe, bytearray RGBA). (3.9.7, Grok C-18/C-19) Jede Unstimmigkeit gibt eine klare StegoError statt
       IndexError/struct.error/zlib.error, und entpackt wird höchstens so viel, wie das Bild laut Kopf braucht (eine
       255-KB-„Bombe“ entpackte vorher 557 MiB)."""
    try:
        return _png_read(data)
    except StegoError:
        raise
    except (IndexError, KeyError, struct.error, zlib.error, ValueError, OverflowError, MemoryError):
        raise StegoError("Kein gültiges PNG (Datei beschädigt).") from None


def _png_read(data: bytes):
    if not data.startswith(PNG_SIG): raise StegoError("Kein PNG-Bild.")
    pos, idat, plte, trns, hdr = 8, [], None, None, None
    while pos + 8 <= len(data):
        n, typ = struct.unpack(">I4s", data[pos:pos + 8]); body = data[pos + 8:pos + 8 + n]; pos += 12 + n
        if typ == b"IHDR":
            if len(body) != 13: raise StegoError("PNG beschädigt (Kopf).")
            hdr = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT": idat.append(body)
        elif typ == b"PLTE": plte = body
        elif typ == b"tRNS": trns = body
        elif typ == b"IEND": break
    if not hdr: raise StegoError("PNG beschädigt.")
    w, h, depth, ctype, _c, _f, inter = hdr
    if depth != 8 or inter != 0 or ctype not in (0, 2, 3, 4, 6):
        raise StegoError("Dieses PNG-Format wird nicht unterstützt (nur 8 Bit, ohne Interlace).")
    if w < 1 or h < 1: raise StegoError("PNG beschädigt (Größe 0).")
    if w * h > MAX_BILDPUNKTE: raise StegoError("Bild zu groß.")
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    if ctype == 3 and (plte is None or not 3 <= len(plte) <= 768 or len(plte) % 3):
        raise StegoError("PNG beschädigt (Palette fehlt oder ungültig).")
    stride = w * ch
    soll = h * (stride + 1)                                 # so viele Bytes braucht das Bild – mehr wird nie entpackt
    try:
        raw = zlib.decompressobj().decompress(b"".join(idat), soll)
    except zlib.error:
        raise StegoError("PNG beschädigt (Bilddaten).") from None
    if len(raw) < soll: raise StegoError("PNG beschädigt (zu wenig Bilddaten).")
    return w, h, _rgba(_entfiltern(raw, w, h, ch), w, h, ctype, plte, trns)


# (3.9.7, Grok C-25) Bilder rechnen in ganzen Zeilen statt Byte für Byte in Python-Schleifen: Python-Ganzzahlen beliebiger
# Länge, Byte-Tabellen und Scheiben mit Schrittweite laufen in C – auf jeder Plattform gleich schnell, auch ohne numpy.
def _plus(a, b) -> bytes:
    """Byteweise a + b (mod 256): die oberen Bits getrennt, damit kein Übertrag ins Nachbar-Byte läuft."""
    n = len(a); m7, m8 = int.from_bytes(b"\x7f" * n, "big"), int.from_bytes(b"\x80" * n, "big")
    x, y = int.from_bytes(a, "big"), int.from_bytes(b, "big")
    return (((x & m7) + (y & m7)) ^ ((x ^ y) & m8)).to_bytes(n, "big")


def _minus(a, b) -> bytes:
    """Byteweise a − b (mod 256)."""
    n = len(a); m7, m8 = int.from_bytes(b"\x7f" * n, "big"), int.from_bytes(b"\x80" * n, "big")
    x, y = int.from_bytes(a, "big"), int.from_bytes(b, "big")
    return (((x | m8) - (y & m7)) ^ ((x ^ y ^ m8) & m8)).to_bytes(n, "big")


def _entfiltern(raw: bytes, w: int, h: int, ch: int):
    """PNG-Zeilenfilter zurückrechnen -> h·w·ch Bytes."""
    stride = w * ch; arten = raw[0::stride + 1]
    if max(arten) > 4: raise StegoError("PNG beschädigt (Filter).")
    if _np is not None and (3 in arten or 4 in arten): return _diagonal(raw, w, h, ch)
    out = bytearray(); prev = bytes(stride); k = 0; unten = 0 if sys.byteorder == "little" else 7
    for f in arten:
        line = bytearray(raw[k + 1:k + 1 + stride]); k += stride + 1
        if f == 1:                                         # Sub: laufende Summe je Farbe, davon das unterste Byte
            for c in range(ch): line[c::ch] = array("Q", accumulate(line[c::ch])).tobytes()[unten::8]
        elif f == 2: line = _plus(line, prev)              # Up
        elif f == 3:                                       # Average (ohne numpy bleibt nur die Schleife: jedes Byte
            for i in range(stride):                        # hängt vom gerade berechneten linken ab)
                line[i] = (line[i] + ((line[i - ch] if i >= ch else 0) + prev[i]) // 2) & 255
        elif f == 4:                                       # Paeth
            for i in range(stride):
                line[i] = (line[i] + _paeth(line[i - ch] if i >= ch else 0, prev[i], prev[i - ch] if i >= ch else 0)) & 255
        out += line; prev = line
    return out


BAND = 1024                                                # so viele Zeilen auf einmal (Speicher bleibt klein)


def _diagonal(raw: bytes, w: int, h: int, ch: int) -> bytes:
    """Alle Filter mit numpy: ein Bildpunkt hängt nur von links, oben und links oben ab – auf einer Diagonale (x + y
       gleich) also von keinem anderen dieser Diagonale. Darum lassen sich ganze Diagonalen auf einmal rechnen."""
    stride, W = w * ch, w + 1
    alles = _np.frombuffer(raw, _np.uint8, h * (stride + 1)).reshape(h, stride + 1)
    out = _np.empty((h, stride), _np.uint8); oben = _np.zeros((w, ch), _np.int16)
    for y0 in range(0, h, BAND):
        n = min(BAND, h - y0); art = alles[y0:y0 + n, :1]
        ist = [None] + [art == f if (art == f).any() else None for f in (1, 2, 3, 4)]
        roh = _np.zeros(((n + 1) * W, ch), _np.int16)      # mit einer Null-Spalte links und der Zeile darüber
        roh.reshape(n + 1, W, ch)[1:, 1:] = alles[y0:y0 + n, 1:].reshape(n, w, ch)
        D = _np.zeros_like(roh); D[1:W] = oben
        for d in range(n + w - 1):
            ya, ye = max(0, d - w + 1), min(n - 1, d)      # Zeilen dieser Diagonale; x = d − y, Abstand im Feld: w
            s, e = (ya + 1) * W + d - ya + 1, (ye + 1) * W + d - ye + 2
            a, b, c = D[s - 1:e - 1:w], D[s - W:e - W:w], D[s - W - 1:e - W - 1:w]
            wert = roh[s:e:w].copy()
            for f, m in enumerate(ist):
                if m is None: continue
                if f == 1: v = a
                elif f == 2: v = b
                elif f == 3: v = (a + b) >> 1
                else:
                    pa, pb, pc = _np.abs(b - c), _np.abs(a - c), _np.abs(a + b - 2 * c)
                    v = _np.where((pa <= pb) & (pa <= pc), a, _np.where(pb <= pc, b, c))
                _np.add(wert, v, out=wert, where=m[ya:ye + 1])
            D[s:e:w] = wert & 255
        out[y0:y0 + n] = D.reshape(n + 1, W, ch)[1:, 1:].reshape(n, stride)
        oben = D[n * W + 1:(n + 1) * W].copy()
    return out.tobytes()


def _rgba(b, w: int, h: int, ctype: int, plte, trns) -> bytearray:
    """Farbwerte in RGBA umlegen (ganze Farbkanäle auf einmal)."""
    if ctype == 6: return bytearray(b)
    n = w * h; out = bytearray(n * 4); out[3::4] = b"\xff" * n
    if ctype == 2: out[0::4], out[1::4], out[2::4] = b[0::3], b[1::3], b[2::3]
    elif ctype == 0: out[0::4] = out[1::4] = out[2::4] = b
    elif ctype == 4: out[0::4] = out[1::4] = out[2::4] = b[0::2]; out[3::4] = b[1::2]
    else:
        if max(b) * 3 + 2 >= len(plte): raise StegoError("PNG beschädigt (Farbe außerhalb der Palette).")
        for c in range(3): out[c::4] = b.translate(plte[c::3].ljust(256, b"\0"))
        if trns is not None: out[3::4] = b.translate(trns[:256].ljust(256, b"\xff"))
    return out


def png_write(w: int, h: int, rgba, verlauf: bool = False) -> bytes:
    """RGBA -> PNG (Filter „Up“ – kompakt und schnell). verlauf: das erzeugte Farbbild mit zufälligen untersten Bits –
       Wiederholungen suchen bringt dort fast nichts und kostete die ganze Zeit (300 KiB: 1,9 s, 14 MB: über eine
       Minute); „nur Huffman“ wird 5 % größer und braucht 1/100. Eigene Fotos weiter mit der besten Stufe."""
    stride = w * 4; rgba = bytes(rgba); teile = []; prev = bytes(stride)
    z = zlib.compressobj(9, zlib.DEFLATED, 15, 9, zlib.Z_HUFFMAN_ONLY if verlauf else zlib.Z_DEFAULT_STRATEGY)
    for y in range(h):
        line = rgba[y * stride:(y + 1) * stride]
        teile.append(z.compress(b"\x02" + _minus(line, prev))); prev = line
    teile.append(z.flush())
    def chunk(t, b): return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xFFFFFFFF)
    return PNG_SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", b"".join(teile)) + chunk(b"IEND", b"")


# ---------------------------------------------------------------- Einbetten / Auslesen
def capacity(w: int, h: int) -> int:
    return max(0, w * h * 3 // 8 - 12)


def bildpunkte(n_bytes: int) -> int:
    """So viele Bildpunkte brauchen n_bytes (3 Bit je Punkt, aufgerundet) – genau passend zu capacity."""
    return ((n_bytes + 12) * 8 + 2) // 3


MAX_BILDPUNKTE = 40_000_000
MAX_DATEN = capacity(MAX_BILDPUNKTE, 1)                  # (3.9.7, Grok C-14) mehr fasst kein Bild: ≈ 14,3 MiB verschlüsselt


_BIT0 = bytes(48 + (x & 1) for x in range(256))           # Byte -> „0“/„1“ (sein niedrigstes Bit)
_OHNE = bytes(x & 0xFE for x in range(256))               # niedrigstes Bit löschen
_WERT = bytes(x & 1 for x in range(256))                  # „0“/„1“ -> 0/1
TEIL = 3 << 14                                            # 48 KiB = 131 072 Bildpunkte; durch 3 teilbar = ganze Bildpunkte


def _bits_setzen(px: bytearray, pay: bytes):
    """Jedes Bit von pay (MSB zuerst) ins niedrigste Bit von R, G, B der Bildpunkte der Reihe nach."""
    for j in range(0, len(pay), TEIL):
        st = pay[j:j + TEIL]; p0 = j * 8 // 3
        bits = format(int.from_bytes(st, "big"), f"0{8 * len(st)}b").encode("ascii")
        for c in range(3):                                 # Farbkanal c bekommt jedes dritte Bit ab c
            b = bits[c::3]; wo = slice(4 * p0 + c, 4 * (p0 + len(b)), 4)
            if b: px[wo] = (int.from_bytes(px[wo].translate(_OHNE), "big") | int.from_bytes(b.translate(_WERT), "big")).to_bytes(len(b), "big")


def _bits_lesen(px, start_bit: int, n: int) -> bytes:
    """n Bytes ab Bit start_bit auslesen (Gegenstück zu _bits_setzen)."""
    out = bytearray()
    for j in range(0, n, TEIL):
        m = min(TEIL, n - j); b0 = start_bit + 8 * j; p0, p1 = b0 // 3, (b0 + 8 * m + 2) // 3
        bits = bytearray(3 * (p1 - p0))
        for c in range(3): bits[c::3] = px[4 * p0 + c:4 * p1:4].translate(_BIT0)
        k = b0 - 3 * p0
        out += int(bits[k:k + 8 * m], 2).to_bytes(m, "big")
    return bytes(out)


def _target(w, h, n_bytes):
    """Zielgröße für große Fotos: höchstens MAX_PIXELS (bzw. so viel, wie die Daten brauchen)."""
    lim = max(MAX_PIXELS, bildpunkte(n_bytes))
    if w * h <= lim: return w, h
    f = math.sqrt(lim / (w * h))
    return max(1, int(w * f)), max(1, int(h * f))


def image_read(data: bytes, n_bytes: int = 0):
    """Beliebiges Bild -> (breite, höhe, bytearray RGBA). PNG liest Tropfen selbst (exakt); JPG/WebP/BMP/GIF …
       über Pillow (am PC), auf Android über den eingebauten Bild-Decoder des Systems."""
    if data.startswith(PNG_SIG):
        try:
            return png_read(data)
        except StegoError:
            pass                                           # z. B. 16-Bit-PNG: unten über Pillow/Android
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(data)); im.load()
        try:
            from PIL import ImageOps
            im = ImageOps.exif_transpose(im)                  # Handyfotos richtig herum
        except Exception:
            pass
        im = im.convert("RGB")
        tw, th = _target(im.size[0], im.size[1], n_bytes)
        if (tw, th) != im.size: im = im.resize((tw, th), Image.LANCZOS)
        w, h = im.size
        if w * h > MAX_BILDPUNKTE: raise StegoError("Bild zu groß.")
        rgb = im.tobytes(); px = bytearray(w * h * 4)
        px[0::4] = rgb[0::3]; px[1::4] = rgb[1::3]; px[2::4] = rgb[2::3]; px[3::4] = b"\xff" * (w * h)
        return w, h, px
    except ImportError:
        pass
    except StegoError:
        raise
    except Exception as e:
        raise StegoError(f"Dieses Bild lässt sich nicht lesen ({e}).") from None
    try:                                                   # Android: BitmapFactory (JPG, PNG, WebP, HEIF …)
        from java import jclass
        BF = jclass("android.graphics.BitmapFactory"); BM = jclass("android.graphics.Bitmap")
        opt = BF.Options(); opt.inPreferredConfig = jclass("android.graphics.Bitmap$Config").ARGB_8888
        bmp = BF.decodeByteArray(data, 0, len(data), opt)
        if bmp is None: raise StegoError("Dieses Bild lässt sich nicht lesen.")
        tw, th = _target(bmp.getWidth(), bmp.getHeight(), n_bytes)
        if (tw, th) != (bmp.getWidth(), bmp.getHeight()): bmp = BM.createScaledBitmap(bmp, tw, th, True)
        w, h = bmp.getWidth(), bmp.getHeight()
        buf = jclass("java.nio.ByteBuffer").allocate(w * h * 4)
        bmp.copyPixelsToBuffer(buf)                            # ARGB_8888 liegt als R, G, B, A im Speicher
        px = bytearray(bytes(buf.array()))
        px[3::4] = b"\xff" * (w * h)
        return w, h, px
    except ImportError:
        pass
    raise StegoError("Dieses Bildformat kann Tropfen hier nicht lesen – bitte ein PNG-Bild wählen "
                     "(oder ohne eigenes Bild: dann nimmt Tropfen ein schlichtes Farbbild).")


def fit(w: int, h: int, px, n_bytes: int):
    """Zu kleines Bild ganzzahlig vergrößern (jeder Bildpunkt k×k – gleiches Bild, nur größer). Gleich im Plugin."""
    need = bildpunkte(n_bytes)
    if w * h >= need: return w, h, px
    k = math.ceil(math.sqrt(need / (w * h)))
    if w * h * k * k > MAX_BILDPUNKTE: raise StegoError(f"Datei zu groß für ein Bild ({n_bytes} Byte) – lieber „Datei verschlüsseln…“.")
    q = array("I", bytes(px)); out = bytearray()                              # ein Element = ein Bildpunkt (4 Byte)
    for y in range(h):
        row = q[w * y:w * (y + 1)]; big = array("I", bytes(4 * w * k))
        for i in range(k): big[i::k] = row
        out += big.tobytes() * k
    return w * k, h * k, out


def embed(cover_img: bytes, data: bytes, strict: bool = False) -> bytes:
    """Daten in ein Bild (PNG/JPG/… oder None = Farbbild) einbauen -> PNG. Zu kleine Bilder werden vergrößert
       (strict=True: stattdessen Fehlermeldung)."""
    if len(data) > MAX_DATEN:
        raise StegoError(f"Zu groß zum Verstecken: verschlüsselt {len(data)} Byte, ein Bild fasst höchstens {MAX_DATEN} – "
                         "größere Dateien mit „Datei verschlüsseln…“.")
    w, h, px = image_read(cover_img, len(data)) if cover_img else cover(len(data))
    if not strict: w, h, px = fit(w, h, px, len(data))
    if len(data) > capacity(w, h):
        raise StegoError(f"Bild zu klein: {w}×{h} fasst {capacity(w, h)} Byte, gebraucht {len(data)} – mindestens {bildpunkte(len(data))} Pixel.")
    pay = MAGIC + struct.pack(">I", len(data)) + data + struct.pack(">I", zlib.crc32(data) & 0xFFFFFFFF)
    _bits_setzen(px, pay)
    return png_write(w, h, px, verlauf=not cover_img)


def extract(png: bytes):
    """-> versteckte Daten oder None (kein Tropfen-Bild)"""
    try:
        w, h, px = png_read(png)
    except (StegoError, zlib.error, struct.error):
        return None
    if w * h * 3 < 96: return None
    head = _bits_lesen(px, 0, 8)
    if head[:4] != MAGIC: return None
    n = struct.unpack(">I", head[4:8])[0]
    if n > capacity(w, h): raise StegoError("Verstecktes Bild beschädigt (Länge).")
    body = _bits_lesen(px, 64, n + 4)
    data, crc = body[:n], struct.unpack(">I", body[n:])[0]
    if zlib.crc32(data) & 0xFFFFFFFF != crc: raise StegoError("Verstecktes Bild beschädigt (Prüfsumme) – wurde das Bild verändert oder neu gespeichert?")
    return data


def cover(n_bytes: int):
    """Ohne eigenes Bild: ruhiges Farbverlauf-Bild in passender Größe (16:9, mind. 640×360) -> (w, h, rgba)"""
    need = bildpunkte(n_bytes)
    w, h = 640, 360
    while w * h < need: w, h = int(w * 1.25) + 1, int(h * 1.25) + 1
    # (3.9.7) der letzte Schritt konnte über 40 Mio. Bildpunkte kommen – so ein Bild liest Tropfen beim Empfänger gar nicht
    # erst („kein Versteck“): die Datei wäre verloren gewesen. 8000 × 5000 fasst genau MAX_DATEN.
    if w * h > MAX_BILDPUNKTE: w, h = 8000, 5000
    zeile = bytearray(4 * w); zeile[3::4] = b"\xff" * w; px = bytearray()      # Rot/Blau hängen nur von x ab, Grün von y
    zeile[0::4] = bytes(40 + 120 * x // w for x in range(w)); zeile[2::4] = bytes(200 - 80 * x // w for x in range(w))
    for y in range(h): zeile[1::4] = bytes((90 + 100 * y // h,)) * w; px += zeile
    return w, h, px
