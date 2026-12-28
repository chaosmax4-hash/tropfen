"""(3.9.7) Argon2id, wenn 320 MiB nicht mehr am Stück frei sind: dieselbe Rechnung, der Speicher in Stücken von einem MiB.

Ein 32-Bit-Programm (alte Handys) hat höchstens 3 GB Adressraum, und Android belegt davon beim Start schon viel. Dann ist zwar genug Speicher frei,
aber keine Lücke von 320 MiB – die übliche Bibliothek meldet „Memory allocation error“, und S3 ging gar nicht. Den Kern rechnet eine kleine
C-Bibliothek (android/argon/argonteile.c, in der APK für 32 Bit), Anfang und Ende stehen hier. Aufgerufen wird es nur, wenn der normale Weg
scheitert (core/backends.py). Das Ergebnis ist Bit für Bit gleich."""
import concurrent.futures, ctypes, hashlib, mmap, os, struct, threading

BITS = 10                                                  # 1024 Blöcke zu 1 KiB = 1 MiB je Stück
_sperre, _bib = threading.Lock(), [None, False]


def bibliothek():
    """Die C-Bibliothek oder None. Es gibt sie nur in der App für 32-Bit-Handys (TROPFEN_ARGON: Pfad für Tests)."""
    with _sperre:
        if not _bib[1]:
            _bib[1] = True; ort = os.environ.get("TROPFEN_ARGON") or ("libtropfenargon.so" if os.environ.get("ANDROID_ROOT") else "")
            try:
                if not ort: return None
                b = ctypes.CDLL(ort)
                b.argon_abschnitt.argtypes, b.argon_abschnitt.restype = [ctypes.POINTER(ctypes.c_void_p)] + [ctypes.c_uint32] * 8, None
                b.argon_leeren.argtypes, b.argon_leeren.restype = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint32, ctypes.c_uint32], None
                _bib[0] = b
            except (OSError, AttributeError): pass
        return _bib[0]


def _le(*n) -> bytes: return struct.pack(f"<{len(n)}I", *n)


def _lang(daten: bytes, laenge: int) -> bytes:
    """H′ aus RFC 9106: Blake2b mit beliebig langem Ergebnis"""
    if laenge <= 64: return hashlib.blake2b(_le(laenge) + daten, digest_size=laenge).digest()
    v = hashlib.blake2b(_le(laenge) + daten).digest(); aus, rest = [v[:32]], laenge - 32
    while rest > 64: v = hashlib.blake2b(v).digest(); aus.append(v[:32]); rest -= 32
    return b"".join(aus) + hashlib.blake2b(v, digest_size=rest).digest()


def rechnen(pw: bytes, salz: bytes, t: int, m: int, p: int, laenge: int, *, geheim: bytes = b"", dazu: bytes = b"", art: int = 2) -> bytes:
    """Wie argon2.low_level.hash_secret_raw. t: Durchgänge, m: KiB, p: Bahnen. MemoryError, wenn auch in Stücken nicht genug frei ist."""
    b = bibliothek()
    if b is None: raise MemoryError                        # den Satz dazu sagt core/kdf.py
    h0 = hashlib.blake2b(_le(p, laenge, m, t, 0x13, art, len(pw)) + pw + _le(len(salz)) + salz + _le(len(geheim)) + geheim + _le(len(dazu)) + dazu).digest()
    bloecke = 4 * p * (max(m, 8 * p) // (4 * p)); ganz, je = bloecke // p, 1 << BITS; anzahl = (bloecke + je - 1) // je; stuecke, sichten = [], []
    try:
        try:
            for _ in range(anzahl): stuecke.append(mmap.mmap(-1, je << 10, **({} if os.name == "nt" else {"flags": mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS})))
        except (OSError, ValueError, MemoryError): raise MemoryError from None
        sichten = [ctypes.c_char.from_buffer(s) for s in stuecke]; zeiger = (ctypes.c_void_p * anzahl)(*[ctypes.addressof(x) for x in sichten])

        def block(n: int) -> tuple: return stuecke[n >> BITS], (n & je - 1) << 10
        for bahn in range(p):
            for i in (0, 1): s, ort = block(bahn * ganz + i); s[ort:ort + 1024] = _lang(h0 + _le(i, bahn), 1024)
        with concurrent.futures.ThreadPoolExecutor(p) as faeden:                       # ctypes gibt Python frei, die Bahnen rechnen gleichzeitig
            for durchgang in range(t):
                for viertel in range(4):
                    list(faeden.map(lambda bahn, d=durchgang, v=viertel: b.argon_abschnitt(zeiger, BITS, ganz // 4, p, t, art, d, v, bahn), range(p)))
        summe = 0
        for bahn in range(p): s, ort = block(bahn * ganz + ganz - 1); summe ^= int.from_bytes(s[ort:ort + 1024], "little")
        b.argon_leeren(zeiger, anzahl, je)
        return _lang(summe.to_bytes(1024, "little"), laenge)
    finally:
        sichten.clear()
        for s in stuecke:
            try: s.close()
            except BufferError: pass                       # noch benutzt (nur nach einem Abbruch): Python gibt es später frei
