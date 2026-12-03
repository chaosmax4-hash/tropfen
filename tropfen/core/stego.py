"""Steganografie (Punkt 32): eine verschlüsselte Tropfen-Datei (.trpf) unsichtbar in einem PNG-Bild verstecken.
Gleiches Verfahren in App (Python) und Plugin/Web (discord/src/stego.js).

Einbettung: Nutzlast = "TRSG" ‖ u32_be(n) ‖ Daten(n) ‖ u32_be(CRC-32(Daten)); jedes Bit (MSB zuerst) ersetzt das
niedrigste Bit von R, G, B (Alpha bleibt) der Pixel zeilenweise von links oben. Kapazität = Breite·Höhe·3/8 − 12 Byte.
Ergebnis ist immer ein 8-Bit-RGBA-PNG (verlustfrei – Discord/Mail liefern die Originaldatei aus, Vorschaubilder
dürfen umgerechnet werden). Die Daten sind bereits mit Tropfen verschlüsselt; das Bild verbirgt nur, DASS es sie gibt.
PNG-Lesen/-Schreiben ohne Fremdbibliothek (8 Bit, Graustufen/RGB/Palette/±Alpha, alle Filter, ohne Interlace)."""
import struct, zlib

MAGIC = b"TRSG"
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
        if f == 1:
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
    stride = w * 4; raw = bytearray(); prev = bytes(stride)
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


def embed(cover_png: bytes, data: bytes) -> bytes:
    w, h, px = png_read(cover_png) if cover_png else cover(len(data))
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
