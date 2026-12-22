"""3.9.7 (Grok C-25): Bilder verstecken – schnelle Zeilen-Rechnung statt Byte-Schleifen, Byte für Byte dasselbe Ergebnis.

Maßstab ist die alte, einfache Rechnung (hier als Schleifen nachgebaut): PNG lesen mit allen Filtern und Farbarten, Bits
setzen/lesen, Vergrößern, Farbbild. Dazu die größte Datei (14,3 MiB): vorher konnte das erzeugte Bild über 40 Mio.
Bildpunkte haben – Tropfen schrieb es, las es aber nicht mehr („kein Versteck“).   Aufruf: python3 tests/test_stego397.py"""
import os, random, struct, sys, time, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from tropfen.core import stego as S
fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


CH = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def png(w, h, ctype, raw, plte=None, trns=None):
    c = lambda t, b: struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    return (S.PNG_SIG + c(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0)) + (c(b"PLTE", plte) if plte else b"")
            + (c(b"tRNS", trns) if trns else b"") + c(b"IDAT", zlib.compress(raw, 1)) + c(b"IEND", b""))


def alt_lesen(raw, w, h, ctype, plte, trns):
    """die alte Rechnung (3.9.6), Byte für Byte"""
    ch = CH[ctype]; stride = w * ch; out = bytearray(w * h * 4); prev = bytearray(stride); k = 0
    for y in range(h):
        f = raw[k]; line = bytearray(raw[k + 1:k + 1 + stride]); k += stride + 1
        for i in range(stride):
            a, b, c = line[i - ch] if i >= ch else 0, prev[i], prev[i - ch] if i >= ch else 0
            line[i] = (line[i] + (0, a, b, (a + b) // 2, S._paeth(a, b, c))[f]) & 255
        for x in range(w):
            if ctype == 6: q = line[4 * x:4 * x + 4]
            elif ctype == 2: q = line[3 * x:3 * x + 3] + b"\xff"
            elif ctype == 0: q = bytes((line[x],) * 3) + b"\xff"
            elif ctype == 4: q = bytes((line[2 * x],) * 3 + (line[2 * x + 1],))
            else: i = line[x]; q = bytes(plte[3 * i:3 * i + 3]) + bytes((trns[i] if trns and i < len(trns) else 255,))
            out[4 * (y * w + x):4 * (y * w + x) + 4] = q
        prev = line
    return out


r = random.Random(25); n = 0; falsch = []; alt_np, alt_band = S._np, S.BAND
for lauf in range(260):
    w, h, ctype = r.choice([1, 2, 3, r.randrange(1, 40)]), r.choice([1, 2, r.randrange(1, 30)]), r.choice([0, 2, 3, 4, 6])
    S.BAND = r.choice([1, 2, 7, 1024])                                     # auch viele kleine Bänder (Übergang der Zeilen)
    farben = r.randrange(1, 257); plte = r.randbytes(3 * farben) if ctype == 3 else None
    trns = r.randbytes(r.randrange(1, farben + 1)) if ctype == 3 and r.random() < .5 else None
    if ctype == 3: roh = b"".join(b"\0" + bytes(r.randrange(farben) for _ in range(w)) for _ in range(h))
    else: roh = b"".join(bytes((r.randrange(5),)) + r.randbytes(w * CH[ctype]) for _ in range(h))
    soll = alt_lesen(roh, w, h, ctype, plte, trns)
    for np_ in (alt_np, None):                                             # mit und ohne numpy (Android, schlanke Installation)
        S._np = np_; n += 1
        g = S.png_read(png(w, h, ctype, roh, plte, trns))
        if g != (w, h, soll): falsch.append((w, h, ctype, np_ is None))
S._np, S.BAND = alt_np, alt_band
ok(not falsch, f"PNG lesen: {n} Bilder (alle Filter und Farbarten, mit und ohne numpy) genau wie die alte Rechnung {falsch[:3] or ''}")

gut = True
for lauf in range(60):
    w, h = r.randrange(1, 60), r.randrange(1, 60); px = bytearray(r.randbytes(4 * w * h)); alt = bytearray(px)
    pay = r.randbytes(r.randrange(0, w * h * 3 // 8 + 1)); bit = 0
    S.TEIL = r.choice([3, 48, 3 << 14])                                    # auch viele kleine Stücke
    for byte in pay:
        for k in range(7, -1, -1): i = 4 * (bit // 3) + bit % 3; alt[i] = (alt[i] & 0xFE) | ((byte >> k) & 1); bit += 1
    S._bits_setzen(px, pay); a = r.randrange(0, 70)
    m = r.randrange(0, max(1, (w * h * 3 - a) // 8 + 1)) if w * h * 3 > a else 0
    alt_l = bytes(sum((px[4 * ((a + 8 * j + b) // 3) + (a + 8 * j + b) % 3] & 1) << (7 - b) for b in range(8)) for j in range(m))
    gut &= px == alt and S._bits_lesen(px, 0, len(pay)) == pay and S._bits_lesen(px, a, m) == alt_l
S.TEIL = 3 << 14
ok(gut, "Bits setzen und lesen (jede Startstelle, jede Länge): genau wie die alte Rechnung")
gut = True
for lauf in range(30):
    w, h = r.randrange(1, 12), r.randrange(1, 12); px = r.randbytes(4 * w * h); need = r.randrange(1, 900)
    W, H, neu = S.fit(w, h, bytearray(px), need); k = W // w
    gut &= bytes(neu) == b"".join(px[4 * (y // k * w + x // k):4 * (y // k * w + x // k) + 4] for y in range(H) for x in range(W)) and S.capacity(W, H) >= need
w, h, px = S.cover(1000)
gut &= bytes(px) == b"".join(bytes((40 + 120 * x // w, 90 + 100 * y // h, 200 - 80 * x // w, 255)) for y in range(h) for x in range(w))
ok(gut, "kleines Bild vergrößern und Farbbild: genau wie die alte Rechnung")
ok(all(S.capacity(S.bildpunkte(x), 1) >= x > S.capacity(S.bildpunkte(x) - 1, 1) for x in list(range(1, 500)) + [S.MAX_DATEN]),
   "Bedarf an Bildpunkten passt genau zur Kapazität (vorher bei jeder dritten Größe einer zu viel)")

t = time.time(); d = os.urandom(300 << 10); p = S.embed(None, d); a = time.time(); x = S.extract(p); b = time.time()
ok(x == d and a - t < 1 and b - a < 1, f"300 KiB: verstecken {a - t:.2f} s (vorher 2,5 s), auslesen {b - a:.2f} s")
for n in (12_000_000, S.MAX_DATEN):                                        # vorher: Bild mit über 40 Mio. Punkten
    d = os.urandom(n); t = time.time(); p = S.embed(None, d); a = time.time()
    w, h = struct.unpack(">II", p[16:24]); x = S.extract(p)
    ok(x == d and w * h <= S.MAX_BILDPUNKTE, f"{n} Byte ohne eigenes Bild: {w}×{h}, wieder vollständig ausgelesen ({a - t:.1f} s)")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
