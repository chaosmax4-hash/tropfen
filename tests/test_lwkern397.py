"""3.9.7: schnelle Laufwerks-Verschlüsselung in C (laufwerk/kern) – muss auf jedes Byte dasselbe rechnen wie Python (xts.Kaskade,
   core/s1daten.py). Verglichen mit Zufallsschlüsseln, allen Sektorgrößen, Nummern hinter 2^32 und 2^63, mit und ohne AVX2; dazu verworfene
   Zufallszahlen (kommen sonst praktisch nie vor), Fäden, falsche Angaben, Rückfall auf Python und eine Speicherprüfung (ASan/UBSan).
   Gebaut wird hier frisch mit gcc, clang oder zig (alle, die da sind); ohne Übersetzer wird die vorhandene Bibliothek geprüft oder übersprungen."""
import ctypes, os, random, shutil, struct, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import kern_bauen as B
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
TMP = tempfile.mkdtemp(prefix="lwkern-"); LIB = os.path.join(TMP, "lwkern.dll" if sys.platform.startswith("win") else "lwkern.so.1")
grund = B.bauen(LIB)
if grund:
    LIB = os.path.join(B.KERN, os.path.basename(LIB)); print(f"({grund})")
    if not os.path.exists(LIB): print("(keine Bibliothek – übersprungen, es rechnet Python)\nALLE OK"); shutil.rmtree(TMP, ignore_errors=True); sys.exit(0)
os.environ["TROPFEN_LWKERN"] = LIB
from tropfen.core.s1daten import S1Daten, GRENZE, MIN_SPALTEN, MAX_SPALTEN
from tropfen.laufwerk import kern as C, xts as X
d = C.bibliothek()
ok(d is not None and not C.GRUND, f"Bibliothek geladen und gleich wie Python {C.GRUND}")
if d is None: print("\n1 FEHLER"); sys.exit(1)
kann = d.kann
if sys.platform == "linux":                             # sagt die Bibliothek das Richtige über den Prozessor?
    f = open("/proc/cpuinfo").read(); f = set(f[f.index("flags"):].split("\n")[0].split())
    ok(kann == (C.AES if {"aes", "sse4_1"} <= f else 0) | (C.AVX2 if "avx2" in f else 0), f"Prozessor richtig erkannt ({kann}): AES und AVX2 wie im System")
for i, cc in enumerate(B.uebersetzer()):                # jeder Übersetzer, der da ist: gleiche Antwort, gleiche Probe
    l = os.path.join(TMP, str(i), os.path.basename(LIB)); os.makedirs(os.path.dirname(l)); g = B.bauen(l, [cc])
    x = subprocess.run([sys.executable, "-c", "from tropfen.laufwerk import kern as C; d = C.bibliothek(); print(d.kann if d else C.GRUND)"], cwd=ROOT, capture_output=True, text=True,
                       env={**os.environ, "TROPFEN_LWKERN": l}) if not g else None
    ok(not g and x.stdout.strip() == str(kann) and os.listdir(os.path.dirname(l)) == [os.path.basename(LIB)], f"gebaut mit {' '.join(os.path.basename(z) for z in cc)}: rechnet wie Python, sonst keine Dateien {g or x.stdout.strip()}")
if not B.WIN and B.uebersetzer(True):                   # zig auf einem Linux: dieselbe Bibliothek für die Windows-Pakete (packaging/pakete.py windows)
    sys.path.insert(0, os.path.join(ROOT, "packaging")); import pakete as P
    l = os.path.join(TMP, "lwkern.dll"); g = B.bauen(l, windows=True); m, dll = P.pe_lesen(open(l, "rb").read()) if not g else (0, [])
    ok(m == 0x8664 and not [x for x in dll if x.removesuffix(".dll") not in P.WIN_SYSTEM and not x.startswith("api-ms-win-crt-")], f"lwkern.dll für Windows auf Linux gebaut, braucht nur Windows selbst {g or dll}")

# ---------------------------------------------------------------- gleich wie Python
r = random.Random(397); n = 0
for lauf in range(240):
    bs = r.choice((512, 1024, 2048, 4096)); schluessel = r.randbytes(192); anzahl = r.choice((1, 2, 3, 4, 5, 7, 8, 9, 17)); daten = r.randbytes(anzahl * bs)
    erster = r.choice((0, 1, 5, (1 << 32) - 3, (1 << 32) + r.randrange(1 << 20), (1 << 63) - 2, (1 << 64) - anzahl, r.randrange(1 << 45)))
    p = X.Kaskade(schluessel, bs, use_numpy=lauf % 3 != 0, schnell=False); k = X.Kaskade(schluessel, bs); d.kann = kann if lauf % 2 else C.AES
    a = p.encrypt(daten, erster)
    n += k.kern is not None and k.encrypt(daten, erster) == a and k.decrypt(a, erster) == daten and p.decrypt(a, erster) == daten and k.encrypt(memoryview(bytearray(daten)), erster) == a
ok(n == 240, f"{n} von 240: Python und C gleich (512 bis 4096 Byte, bis Sektor 2^64, mit und ohne AVX2), hin und zurück"); d.kann = kann
weich = ctypes.CDLL(LIB).lwk_weich; weich.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_char_p, ctypes.c_int]; n = 0
for bs in (512, 1024, 2048, 4096):
    for erster in (0, 7, (1 << 32) - 2, 1 << 45):
        for anzahl in (1, 3, 4, 5, 9):
            key = r.randbytes(192); p = X.Kaskade(key, bs, schnell=False); daten = r.randbytes(anzahl * bs); b = ctypes.create_string_buffer(daten, len(daten)); tab = bytes(p.s1.T) + bytes(p.s1.T_inv) + bytes(p.s1.k_trans) + bytes(p.s1.k_mask)
            a = weich(tab, key[64:], erster, anzahl, bs, b, 0) == 0 and b.raw == p.encrypt(daten, erster); n += a and weich(tab, key[64:], erster, anzahl, bs, b, 1) == 0 and b.raw == daten
ok(n == 80, f"{n} von 80: auch ohne besondere Prozessor-Befehle gleich (sektor.h – so rechnet der Browser)")
s1 = S1Daten(b"\x07" * 64, b"Tropfen-LW/S1-Daten"); daten = r.randbytes(9 * 4096); nur = C.Kern(d, s1, b"", 4096); eine = C.Kern(d, s1, bytes(range(64)), 4096)
ok(nur.rechnen(daten, 77, False) == s1.sektoren_ver(daten, 77, 4096) and nur.rechnen(s1.sektoren_ver(daten, 77, 4096), 77, True) == daten, "nur S1 (1a–1d): gleich")
ok(eine.rechnen(daten, 77, False) == X.XTS(bytes(range(64)), 4096).encrypt(s1.sektoren_ver(daten, 77, 4096), 77), "S1 und eine XTS-Schicht: gleich")
# IEEE 1619, Vektor 10 (AES-256-XTS, Sektor 0xff, 512 Byte): allein die XTS-Schicht, S1 wieder herausgerechnet
key = bytes.fromhex("2718281828459045235360287471352662497757247093699959574966967627" "3141592653589793238462643383279502884197169399375105820974944592")
k1 = C.Kern(d, s1, key, 512); klar = bytes(range(256)) * 2; c = k1.rechnen(C.Kern(d, s1, b"", 512).rechnen(klar, 0xFF, True), 0xFF, False)
ok(c[:32].hex() == "1c3b3a102f770386e4836c99e370cf9bea00803f5e482357a4ae12d414a3e63b" and k1.rechnen(c, 0xFF, True) == C.Kern(d, s1, b"", 512).rechnen(klar, 0xFF, True), "XTS-AES-256: Vektor 10 aus IEEE 1619")

# ---------------------------------------------------------------- Spalten ziehen: auch verworfene Zahlen
def ziehen(zahlen):
    i, m, perm = 0, MAX_SPALTEN - MIN_SPALTEN + 1, None
    while True:
        while True:
            if i >= len(zahlen): return 0, None
            v = zahlen[i]; i += 1
            if v < GRENZE[m]: break
        if perm is None: perm = list(range(MIN_SPALTEN + v % m)); m = len(perm)
        else:
            j = v % m; perm[m - 1], perm[j] = perm[j], perm[m - 1]; m -= 1
            if m < 2: return len(perm), perm
gut = 0
for lauf in range(4000):
    z = [r.choice((r.randrange(1 << 32), (1 << 32) - 1 - r.randrange(12))) for _ in range(r.choice((34, 68, 9, 14)))]; aus = ctypes.create_string_buffer(12)
    cols = d.lwk_ziehen(struct.pack(f">{len(z)}I", *z), len(z), aus); soll = ziehen(z); gut += cols == soll[0] and (not cols or list(aus.raw[:cols]) == soll[1])
ok(gut == 4000, f"Spalten: {gut} von 4000 gleich, auch mit vielen verworfenen Zahlen und wenn die Zahlen nicht reichen")

# ---------------------------------------------------------------- Fäden, falsche Angaben, Rückfall
alt = C.FAEDEN; C.FAEDEN = 4; C._zustand.pop("pool", None); schl = r.randbytes(192); gross = r.randbytes(5 * 1024 * 1024 + 512); k = X.Kaskade(schl, 512); p = X.Kaskade(schl, 512, schnell=False)
c = k.encrypt(gross, 1 << 33); ok(c == p.encrypt(gross, 1 << 33) and k.decrypt(c, 1 << 33) == gross, "große Anfrage auf vier Fäden: gleich")
falsch = []
def viele(i):
    q = random.Random(i)
    for _ in range(30):
        a = q.randrange(0, 9000) * 512; m = q.randrange(1, 900) * 512; m = min(m, len(gross) - a)
        if k.decrypt(k.encrypt(gross[a:a + m], a // 512), a // 512) != gross[a:a + m] or k.encrypt(gross[a:a + m], (1 << 33) + a // 512) != c[a:a + m]: falsch.append((a, m))
f = [threading.Thread(target=viele, args=(i,)) for i in range(6)]; [x.start() for x in f]; [x.join() for x in f]; ok(not falsch, "sechs Fäden gleichzeitig: alles richtig"); C.FAEDEN = alt; C._zustand.pop("pool", None)
def wirft(fn, art):
    try: fn()
    except art: return True
    return False
ein, aus = ctypes.create_string_buffer(8192), ctypes.create_string_buffer(8192); T = nur.tab.adresse; ruf = lambda bs, nr, m, art=0: d.lwk_sektoren(T, bytes(192), nr, 0, 2, bs, ctypes.addressof(ein), ctypes.addressof(aus), art, m)
ok(ruf(256, 2, 3) < 0 and ruf(8192, 2, 3) < 0 and ruf(600, 2, 3) < 0 and ruf(512, 3, 3) < 0 and ruf(512, -1, 3) < 0 and ruf(512, 2, 0) < 0 and aus.raw == bytes(8192) and ruf(512, 0, 0) == 0, "falsche Sektorgröße, zu viele Schichten oder kein AES: Fehler, nichts geschrieben")
ok(wirft(lambda: k.encrypt(b"x" * 513, 0), ValueError) and wirft(lambda: k.encrypt(bytes(1024), (1 << 64) - 1), ValueError) and k.encrypt(b"", 0) == b"" and wirft(lambda: C.Kern(d, s1, bytes(65), 512), ValueError), "krumme Länge, Nummer zu groß: Fehler")
def neu_laden(pfad):
    C._zustand.clear(); C.GRUND = ""; os.environ["TROPFEN_LWKERN"] = pfad; x = C.bibliothek(); return x, C.GRUND
kaputt = os.path.join(TMP, "kaputt.so"); open(kaputt, "wb").write(b"\x7fELF" + os.urandom(3000)); erg = [neu_laden("aus"), neu_laden(kaputt)]
echt, C._probe = C._probe, lambda d: (_ for _ in ()).throw(ValueError("rechnet anders als Python")); erg.append(neu_laden(LIB)); C._probe = echt
ok(all(x is None and g for x, g in erg) and X.Kaskade(schl, 512).kern is None and X.Kaskade(schl, 512).encrypt(gross[:4096], 9) == p.encrypt(gross[:4096], 9), "abgeschaltet, kaputt oder anderes Ergebnis: Python rechnet weiter (" + "; ".join(g[:40] for _x, g in erg) + ")")
falsche = type("D", (), {"kann": 3, "lwk_sektoren": lambda self, tab, xts, n, a, k, bs, e, aus, ent, m: ctypes.memmove(aus, e, k * bs) and 0})()
ok(wirft(lambda: C._probe(falsche), ValueError), "die Probe beim Start merkt eine falsch rechnende Bibliothek"); neu_laden(LIB)

# ---------------------------------------------------------------- Speicherprüfung
if sys.platform == "linux" and B.uebersetzer():
    haupt = os.path.join(TMP, "haupt.c"); open(haupt, "w").write('''#include "%s"
#include <stdio.h>
#include <stdlib.h>
int main(void) {
    int mit = lwk_kann(); unsigned z = 1;
    for (int lauf = 0; lauf < 600; lauf++) {
        u32 bs = 512u << (lauf %% 4); u64 n = 1 + (u64)(lauf %% 9), e = lauf %% 5 ? (u64)lauf * 0x123456789abULL : ~0ULL - n + 1; int schichten = lauf %% 3;
        u8 *tab = malloc(576), *xts = malloc(64 * (size_t)schichten + 1), *a = malloc(n * bs), *b = malloc(n * bs), *c = malloc(n * bs);
        for (int i = 0; i < 256; i++) { tab[i] = (u8)(i * 7 + 3); tab[256 + (u8)(i * 7 + 3)] = (u8)i; }
        for (int i = 512; i < 576; i++) tab[i] = (u8)(z = z * 1103515245u + 12345u);
        for (int i = 0; i < 64 * schichten; i++) xts[i] = (u8)((z = z * 1103515245u + 12345u) >> 16);
        for (u64 i = 0; i < n * bs; i++) a[i] = (u8)((z = z * 1103515245u + 12345u) >> 16);
        int m = lauf & 1 ? mit : mit & KANN_AES;
        if (lwk_sektoren(tab, xts, schichten, e, n, bs, a, b, 0, m) || lwk_sektoren(tab, xts, schichten, e, n, bs, b, c, 1, m) || memcmp(a, c, n * bs)) return printf("Fehler %%d\\n", lauf), 1;
        memcpy(c, a, n * bs);
        if (lwk_sektoren(tab, xts, schichten, e, n, bs, c, c, 0, m) || memcmp(b, c, n * bs)) return printf("an Ort und Stelle %%d\\n", lauf), 1;
        free(tab); free(xts); free(a); free(b); free(c);
    }
    return puts("gut"), 0;
}
''' % os.path.join(B.KERN, "lwkern.c").replace("\\", "/"))
    erg = ""
    for cc in (c for c in B.uebersetzer() if "ziglang" not in c):     # zig bringt kein ASan mit
        prg = os.path.join(TMP, "haupt"); x = subprocess.run([*cc, "-std=gnu11", "-O1", "-g", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-o", prg, haupt], capture_output=True, text=True)
        if x.returncode == 0: y = subprocess.run([prg], capture_output=True, text=True, timeout=300); erg = (y.stdout + y.stderr)[-600:]; break
    if erg: ok(erg.strip() == "gut", "ASan und UBSan: 600 Läufe mit genau passenden Puffern, kein Zugriff daneben " + (erg if erg.strip() != "gut" else ""))
    else: print("(kein ASan – Speicherprüfung übersprungen)")

gross = os.urandom(32 << 20); k = X.Kaskade(schl, 512); t = time.perf_counter(); c = k.encrypt(gross, 0); a = time.perf_counter(); k.decrypt(c, 0); b = time.perf_counter(); t2 = time.perf_counter(); p.encrypt(gross[:4 << 20], 0); e = time.perf_counter() - t2
print(f"  Tempo (512-Byte-Sektoren, {C.FAEDEN} Fäden): {33.6 / (a - t):.0f} MB/s ver, {33.6 / (b - a):.0f} MB/s ent – Python {4.19 / e:.0f} MB/s")
shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
