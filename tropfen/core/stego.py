"""Steganografie (Punkt 32): eine verschlüsselte Tropfen-Datei (.trpf) unsichtbar in einem PNG-Bild verstecken.
Gleiches Verfahren in App (Python) und Plugin/Web (discord/src/stego.js).

Einbettung: Nutzlast = "TRSG" ‖ u32_be(n) ‖ Daten(n) ‖ u32_be(CRC-32(Daten)); jedes Bit (MSB zuerst) ersetzt das
niedrigste Bit von R, G, B (Alpha bleibt) der Pixel zeilenweise von links oben. Kapazität = Breite·Höhe·3/8 − 12 Byte.
Ergebnis ist immer ein 8-Bit-RGBA-PNG (verlustfrei – Discord/Mail liefern die Originaldatei aus, Vorschaubilder
dürfen umgerechnet werden). Die Daten sind bereits mit Tropfen verschlüsselt; das Bild verbirgt nur, DASS es sie gibt.
PNG-Lesen/-Schreiben ohne Fremdbibliothek (8 Bit, Graustufen/RGB/Palette/±Alpha, alle Filter, ohne Interlace)."""
import math, struct, zlib

try:                                                       # optional: macht große Bilder schnell (sonst reines Python)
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
    """-> (breite, höhe, bytearray RGBA)"""
    if not data.startswith(PNG_SIG): raise StegoError("Kein PNG-Bild.")
    pos, idat, plte, trns, hdr = 8, [], None, None, None
    while pos + 8 <= len(data):
        n, typ = struct.unpack(">I4s", data[pos:pos + 8]); body = data[pos + 8:pos + 8 + n]; pos += 12 + n
        if typ == b"IHDR": hdr = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT": idat.append(body)
        elif typ == b"PLTE": plte = body
        elif typ == b"tRNS": trns = body
        elif typ == b"IEND": break
    if not hdr: raise StegoError("PNG beschädigt.")
    w, h, depth, ctype, _c, _f, inter = hdr
    if depth != 8 or inter != 0 or ctype not in (0, 2, 3, 4, 6):
        raise StegoError("Dieses PNG-Format wird nicht unterstützt (nur 8 Bit, ohne Interlace).")
    if w * h > 40_000_000: raise StegoError("Bild zu groß.")
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(b"".join(idat))
    stride = w * ch
    if len(raw) < h * (stride + 1): raise StegoError("PNG beschädigt (zu wenig Bilddaten).")
    out = bytearray(w * h * 4); prev = bytearray(stride); k = 0
    for y in range(h):
        f = raw[k]; line = bytearray(raw[k + 1:k + 1 + stride]); k += stride + 1
        if f == 2 and _np is not None:
            line = bytearray(((_np.frombuffer(bytes(line), _np.uint8).astype(_np.uint16)
                               + _np.frombuffer(bytes(prev), _np.uint8)) & 255).astype(_np.uint8).tobytes())
        elif f == 1:
            for i in range(ch, stride): line[i] = (line[i] + line[i - ch]) & 255
        elif f == 2:
            for i in range(stride): line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride): line[i] = (line[i] + ((line[i - ch] if i >= ch else 0) + prev[i]) // 2) & 255
        elif f == 4:
            for i in range(stride): line[i] = (line[i] + _paeth(line[i - ch] if i >= ch else 0, prev[i], prev[i - ch] if i >= ch else 0)) & 255
        elif f != 0: raise StegoError("PNG beschädigt (Filter).")
        o = y * w * 4
        if ctype == 6: out[o:o + w * 4] = line
        elif ctype == 2 and _np is not None:
            q = _np.full((w, 4), 255, _np.uint8); q[:, :3] = _np.frombuffer(bytes(line), _np.uint8).reshape(w, 3)
            out[o:o + w * 4] = q.tobytes()
        elif ctype == 2:
            for x in range(w): out[o + 4 * x:o + 4 * x + 4] = bytes((line[3 * x], line[3 * x + 1], line[3 * x + 2], 255))
        elif ctype == 0:
            for x in range(w): v = line[x]; out[o + 4 * x:o + 4 * x + 4] = bytes((v, v, v, 255))
        elif ctype == 4:
            for x in range(w): v = line[2 * x]; out[o + 4 * x:o + 4 * x + 4] = bytes((v, v, v, line[2 * x + 1]))
        else:
            if plte is None: raise StegoError("PNG beschädigt (Palette fehlt).")
            for x in range(w):
                i = line[x]; a = trns[i] if trns is not None and i < len(trns) else 255
                out[o + 4 * x:o + 4 * x + 4] = bytes((plte[3 * i], plte[3 * i + 1], plte[3 * i + 2], a))
        prev = line
    return w, h, out


def png_write(w: int, h: int, rgba) -> bytes:
    """RGBA -> PNG (Filter „Up“ – kompakt und schnell)"""
    stride = w * 4
    if _np is not None:
        a = _np.frombuffer(bytes(rgba), _np.uint8).reshape(h, stride)
        d = _np.empty((h, stride + 1), _np.uint8); d[:, 0] = 2
        d[0, 1:] = a[0]; d[1:, 1:] = (a[1:].astype(_np.int16) - a[:-1]) & 255
        raw = d.tobytes()
        def chunk(t, b): return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xFFFFFFFF)
        return PNG_SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    raw = bytearray(); prev = bytes(stride)
    for y in range(h):
        line = bytes(rgba[y * stride:(y + 1) * stride])
        raw.append(2); raw += bytes((a - b) & 255 for a, b in zip(line, prev)); prev = line
    def chunk(t, b): return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xFFFFFFFF)
    return PNG_SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")


# ---------------------------------------------------------------- Einbetten / Auslesen
def capacity(w: int, h: int) -> int:
    return max(0, w * h * 3 // 8 - 12)


def _slots(n_pixels):
    for p in range(n_pixels):
        b = 4 * p
        yield b; yield b + 1; yield b + 2


def _target(w, h, n_bytes):
    """Zielgröße für große Fotos: höchstens MAX_PIXELS (bzw. so viel, wie die Daten brauchen)."""
    need = (n_bytes + 12) * 8 // 3 + 1
    lim = max(MAX_PIXELS, need)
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
        if w * h > 40_000_000: raise StegoError("Bild zu groß.")
        rgb = im.tobytes(); px = bytearray(w * h * 4)
        px[0::4] = rgb[0::3]; px[1::4] = rgb[1::3]; px[2::4] = rgb[2::3]; px[3::4] = b"\xff" * (w * h)
        return w, h, px
    except ImportError:
        pass
    except StegoError:
        raise
    except Exception as e:
        raise StegoError(f"Dieses Bild lässt sich nicht lesen ({e}).")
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
    need = (n_bytes + 12) * 8 // 3 + 1
    if w * h >= need: return w, h, px
    k = math.ceil(math.sqrt(need / (w * h)))
    if w * h * k * k > 40_000_000: raise StegoError(f"Datei zu groß für ein Bild ({n_bytes} Byte) – lieber „Datei verschlüsseln…“.")
    out = bytearray()
    for y in range(h):
        row = px[4 * w * y:4 * w * (y + 1)]
        big = b"".join(bytes(row[4 * x:4 * x + 4]) * k for x in range(w))
        out += big * k
    return w * k, h * k, out


def embed(cover_img: bytes, data: bytes, strict: bool = False) -> bytes:
    """Daten in ein Bild (PNG/JPG/… oder None = Farbbild) einbauen -> PNG. Zu kleine Bilder werden vergrößert
       (strict=True: stattdessen Fehlermeldung)."""
    w, h, px = image_read(cover_img, len(data)) if cover_img else cover(len(data))
    if not strict: w, h, px = fit(w, h, px, len(data))
    if len(data) > capacity(w, h):
        need = (len(data) + 12) * 8 // 3 + 1
        raise StegoError(f"Bild zu klein: {w}×{h} fasst {capacity(w, h)} Byte, gebraucht {len(data)} – mindestens {need} Pixel.")
    pay = MAGIC + struct.pack(">I", len(data)) + data + struct.pack(">I", zlib.crc32(data) & 0xFFFFFFFF)
    slots = _slots(w * h)
    for byte in pay:
        for k in range(7, -1, -1):
            i = next(slots); px[i] = (px[i] & 0xFE) | ((byte >> k) & 1)
    return png_write(w, h, px)


def _read_bytes(px, n_pixels, start_bit, n):
    out = bytearray(n); bit = start_bit
    for j in range(n):
        v = 0
        for _ in range(8):
            p, c = divmod(bit, 3); v = (v << 1) | (px[4 * p + c] & 1); bit += 1
        out[j] = v
    return out


def extract(png: bytes):
    """-> versteckte Daten oder None (kein Tropfen-Bild)"""
    try:
        w, h, px = png_read(png)
    except (StegoError, zlib.error, struct.error):
        return None
    if w * h * 3 < 96: return None
    head = _read_bytes(px, w * h, 0, 8)
    if head[:4] != MAGIC: return None
    n = struct.unpack(">I", bytes(head[4:8]))[0]
    if n > capacity(w, h): raise StegoError("Verstecktes Bild beschädigt (Länge).")
    body = _read_bytes(px, w * h, 64, n + 4)
    data, crc = bytes(body[:n]), struct.unpack(">I", bytes(body[n:]))[0]
    if zlib.crc32(data) & 0xFFFFFFFF != crc: raise StegoError("Verstecktes Bild beschädigt (Prüfsumme) – wurde das Bild verändert oder neu gespeichert?")
    return data


def is_stego(png: bytes) -> bool:
    try: return extract(png) is not None
    except StegoError: return True


def cover(n_bytes: int):
    """Ohne eigenes Bild: ruhiges Farbverlauf-Bild in passender Größe (16:9, mind. 640×360) -> (w, h, rgba)"""
    need = (n_bytes + 12) * 8 // 3 + 1
    w, h = 640, 360
    while w * h < need: w, h = int(w * 1.25) + 1, int(h * 1.25) + 1
    px = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            o = 4 * (y * w + x)
            px[o] = 40 + 120 * x // w; px[o + 1] = 90 + 100 * y // h; px[o + 2] = 200 - 80 * x // w; px[o + 3] = 255
    return w, h, px
