/* Tropfen-Laufwerke: die Sektor-Verschlüsselung S1 -> S2 -> S3 in C (3.9.7).

   Genau dasselbe wie in Python (core/s1daten.py: S1 für Daten mit den Schritten 1a-1d, laufwerk/xts.py: XTS-AES-256), nur viel
   schneller: Python schafft 40-80 MB/s, eine Festplatte 250 MB/s, eine SSD ein Mehrfaches. Das Verfahren steht in Python; hier
   wird nichts Neues erfunden. laufwerk/kern.py vergleicht beide bei jedem Start und nimmt bei der kleinsten Abweichung Python;
   tests/test_lwkern397.py vergleicht sie gründlich. Fehlt diese Bibliothek, geht alles auch ohne - nur langsamer.

   Dazu die Zusatz-Schichten für Nachrichten und Dateien (zusatz.h und zusatz2.h, in Python core/zusatz.py und zusatz2.py) und für Laufwerke (zusatzxts.h, in Python
   laufwerk/zusatzxts.py).

   Keine fremden Bibliotheken, kein Speicher vom System, keine Dateien: Jeder Aufruf arbeitet nur auf den übergebenen Puffern und darf
   deshalb gleichzeitig aus mehreren Fäden kommen. Einzige Ausnahme sind die Tabellen der Zusatz-Schichten: lwk_zusatz_tabellen() rechnet
   sie einmal beim Laden aus, danach liest sie jeder nur noch. Nur 64-Bit-Intel/AMD (dort gibt es Tropfen-Laufwerke).
   Bauen: python tools/kern_bauen.py */
#include <cpuid.h>
#include <immintrin.h>
#include <stdint.h>
#include <string.h>

typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;
typedef u64 v4 __attribute__((vector_size(32)));       /* vier Keccak-Zustände nebeneinander (AVX2) */

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif
#define IMMER static inline __attribute__((always_inline))
#define AVX2 __attribute__((target("avx2")))
#define AESNI __attribute__((target("aes,sse4.1")))

enum { ABI = 3, KANN_AES = 1, KANN_AVX2 = 2 };
enum { RATE = 136, STUECK = 272, MIN_SPALTEN = 5, MAX_SPALTEN = 12, MAX_BS = 4096, VIER = 4 };
enum { E_BS = -1, E_AES = -2, E_LAENGE = -3 };

/* ---------------------------------------------------------------- SHAKE256 (FIPS 202) für kurze Eingaben: ein Block hinein */
static const u64 RC[24] = {
    0x0000000000000001ULL, 0x0000000000008082ULL, 0x800000000000808aULL, 0x8000000080008000ULL, 0x000000000000808bULL,
    0x0000000080000001ULL, 0x8000000080008081ULL, 0x8000000000008009ULL, 0x000000000000008aULL, 0x0000000000000088ULL,
    0x0000000080008009ULL, 0x000000008000000aULL, 0x000000008000808bULL, 0x800000000000008bULL, 0x8000000000008089ULL,
    0x8000000000008003ULL, 0x8000000000008002ULL, 0x8000000000000080ULL, 0x000000000000800aULL, 0x800000008000000aULL,
    0x8000000080008081ULL, 0x8000000000008080ULL, 0x0000000080000001ULL, 0x8000000080008008ULL};

#define ROL(x, n) (((x) << (n)) | ((x) >> (64 - (n))))
/* 24 Runden Keccak-f[1600]; W ist u64 (ein Zustand) oder v4 (vier auf einmal) */
#define KECCAK(W, s)                                                                                                         \
    for (int r = 0; r < 24; r++) {                                                                                           \
        W c0 = s[0] ^ s[5] ^ s[10] ^ s[15] ^ s[20], c1 = s[1] ^ s[6] ^ s[11] ^ s[16] ^ s[21];                                 \
        W c2 = s[2] ^ s[7] ^ s[12] ^ s[17] ^ s[22], c3 = s[3] ^ s[8] ^ s[13] ^ s[18] ^ s[23];                                 \
        W c4 = s[4] ^ s[9] ^ s[14] ^ s[19] ^ s[24];                                                                           \
        W d0 = c4 ^ ROL(c1, 1), d1 = c0 ^ ROL(c2, 1), d2 = c1 ^ ROL(c3, 1), d3 = c2 ^ ROL(c4, 1), d4 = c3 ^ ROL(c0, 1);       \
        W b00 = s[0] ^ d0, b01 = ROL(s[6] ^ d1, 44), b02 = ROL(s[12] ^ d2, 43), b03 = ROL(s[18] ^ d3, 21), b04 = ROL(s[24] ^ d4, 14); \
        W b05 = ROL(s[3] ^ d3, 28), b06 = ROL(s[9] ^ d4, 20), b07 = ROL(s[10] ^ d0, 3), b08 = ROL(s[16] ^ d1, 45), b09 = ROL(s[22] ^ d2, 61); \
        W b10 = ROL(s[1] ^ d1, 1), b11 = ROL(s[7] ^ d2, 6), b12 = ROL(s[13] ^ d3, 25), b13 = ROL(s[19] ^ d4, 8), b14 = ROL(s[20] ^ d0, 18); \
        W b15 = ROL(s[4] ^ d4, 27), b16 = ROL(s[5] ^ d0, 36), b17 = ROL(s[11] ^ d1, 10), b18 = ROL(s[17] ^ d2, 15), b19 = ROL(s[23] ^ d3, 56); \
        W b20 = ROL(s[2] ^ d2, 62), b21 = ROL(s[8] ^ d3, 55), b22 = ROL(s[14] ^ d4, 39), b23 = ROL(s[15] ^ d0, 41), b24 = ROL(s[21] ^ d1, 2); \
        s[0] = b00 ^ (~b01 & b02) ^ RC[r]; s[1] = b01 ^ (~b02 & b03); s[2] = b02 ^ (~b03 & b04); s[3] = b03 ^ (~b04 & b00); s[4] = b04 ^ (~b00 & b01); \
        s[5] = b05 ^ (~b06 & b07); s[6] = b06 ^ (~b07 & b08); s[7] = b07 ^ (~b08 & b09); s[8] = b08 ^ (~b09 & b05); s[9] = b09 ^ (~b05 & b06); \
        s[10] = b10 ^ (~b11 & b12); s[11] = b11 ^ (~b12 & b13); s[12] = b12 ^ (~b13 & b14); s[13] = b13 ^ (~b14 & b10); s[14] = b14 ^ (~b10 & b11); \
        s[15] = b15 ^ (~b16 & b17); s[16] = b16 ^ (~b17 & b18); s[17] = b17 ^ (~b18 & b19); s[18] = b18 ^ (~b19 & b15); s[19] = b19 ^ (~b15 & b16); \
        s[20] = b20 ^ (~b21 & b22); s[21] = b21 ^ (~b22 & b23); s[22] = b22 ^ (~b23 & b24); s[23] = b23 ^ (~b24 & b20); s[24] = b24 ^ (~b20 & b21); \
    }

/* vier Eingabeblöcke (je RATE Byte, schon aufgefüllt) -> je n <= STUECK Byte Ausgabe */
static void shake4_einzeln(const u8 ein[VIER][RATE], u8 *const aus[VIER], u32 n) {
    for (int l = 0; l < VIER; l++) {
        u64 s[25] = {0};
        memcpy(s, ein[l], RATE);
        KECCAK(u64, s)
        memcpy(aus[l], s, n < RATE ? n : RATE);
        if (n > RATE) {
            KECCAK(u64, s)
            memcpy(aus[l] + RATE, s, n - RATE);
        }
    }
}

AVX2 static void shake4_avx2(const u8 ein[VIER][RATE], u8 *const aus[VIER], u32 n) {
    v4 s[25];
    u64 q[VIER][RATE / 8];
    memcpy(q, ein, sizeof q);
    for (int i = 0; i < RATE / 8; i++) s[i] = (v4){q[0][i], q[1][i], q[2][i], q[3][i]};
    for (int i = RATE / 8; i < 25; i++) s[i] = (v4){0, 0, 0, 0};
    for (u32 pos = 0; pos < n; pos += RATE) {
        KECCAK(v4, s)
        for (int i = 0; i < RATE / 8; i++)
            for (int l = 0; l < VIER; l++) q[l][i] = s[i][l];
        for (int l = 0; l < VIER; l++) memcpy(aus[l] + pos, q[l], n - pos < RATE ? n - pos : RATE);
    }
}

typedef void (*shake4_fn)(const u8 ein[VIER][RATE], u8 *const aus[VIER], u32 n);

/* ---------------------------------------------------------------- KeyStream (core/primitives.py)
   SHAKE256("Tropfen3/KeyStream|" | lp(Etikett) | lp(Schlüssel) | Zähler); Etikett = "abschnitt=" + Sektornummer als 16 Hex-Zeichen
   (für die Spalten noch "|n=" + Sektorgröße). lp = Länge (4 Byte, big endian) und Inhalt. */
typedef struct {
    u8 block[RATE];
    u32 nummer, zaehler;                               /* Stellen der Sektornummer und des Zählers im Block */
} Muster;

static u32 anhaengen(u8 *b, u32 p, const void *d, u32 n) { memcpy(b + p, d, n); return p + n; }

static void muster(Muster *m, const u8 schluessel[32], u32 bs, int spalten) {
    char ende[8] = "|n=";
    u32 e = 3, p, len;
    if (spalten) {                                     /* bs als Dezimalzahl: 512 ... 4096 */
        char z[5];
        int k = 0;
        for (u32 v = bs; v; v /= 10) z[k++] = (char)('0' + v % 10);
        while (k) ende[e++] = z[--k];
    } else {
        e = 0;
    }
    len = 10 + 16 + e;
    memset(m->block, 0, RATE);
    p = anhaengen(m->block, 0, "Tropfen3/KeyStream|", 19);
    p = anhaengen(m->block, p, (const u8[4]){0, 0, 0, (u8)len}, 4);
    p = anhaengen(m->block, p, "abschnitt=", 10);
    m->nummer = p;
    p = anhaengen(m->block, p + 16, ende, e);
    p = anhaengen(m->block, p, (const u8[4]){0, 0, 0, 32}, 4);
    p = anhaengen(m->block, p, schluessel, 32);
    m->zaehler = p;
    m->block[p + 8] = 0x1f;                            /* SHAKE-Kennung und Füllung */
    m->block[RATE - 1] |= 0x80;
}

IMMER void nummer_setzen(u8 *block, const Muster *m, u64 sektor) {
    for (u32 i = 0; i < 16; i++) block[m->nummer + i] = (u8)"0123456789abcdef"[(sektor >> (60 - 4 * i)) & 15];
}

IMMER void zaehler_setzen(u8 *block, const Muster *m, u64 z) {
    for (u32 i = 0; i < 8; i++) block[m->zaehler + i] = (u8)(z >> (56 - 8 * i));
}

/* ---------------------------------------------------------------- 1d: Spaltenzahl 5-12 und Reihenfolge (KeyStream.shuffle) */
/* aus n Zahlen (big endian) ziehen; 0 = die Zahlen reichen nicht (verworfene Werte) */
static int ziehen(const u8 *zahlen, u32 n, u8 perm[MAX_SPALTEN]) {
    u32 i = 0, m = MAX_SPALTEN - MIN_SPALTEN + 1, cols = 0;
    for (;;) {
        u64 v, grenze = (1ULL << 32) - ((1ULL << 32) % m);
        do {
            if (i >= n) return 0;
            v = ((u64)zahlen[4 * i] << 24) | ((u32)zahlen[4 * i + 1] << 16) | ((u32)zahlen[4 * i + 2] << 8) | zahlen[4 * i + 3];
            i++;
        } while (v >= grenze);
        if (!cols) {
            cols = MIN_SPALTEN + (u32)(v % m);
            for (u32 k = 0; k < cols; k++) perm[k] = (u8)k;
            m = cols;                                  /* Fisher-Yates von hinten: k = cols-1 ... 1, Zufallszahl unter k + 1 */
        } else {
            u32 k = m - 1, j = (u32)(v % m);
            u8 t = perm[k];
            perm[k] = perm[j];
            perm[j] = t;
            if (--m < 2) return (int)cols;
        }
    }
}

/* ---------------------------------------------------------------- AES-256 und XTS (IEEE 1619), Datenblock = Sektor */
AESNI IMMER __m128i ek_a(__m128i k, __m128i a) {
    a = _mm_shuffle_epi32(a, 0xff);
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4));
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4));
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4));
    return _mm_xor_si128(k, a);
}

AESNI IMMER __m128i ek_b(__m128i k, __m128i vor) {
    __m128i a = _mm_shuffle_epi32(_mm_aeskeygenassist_si128(vor, 0), 0xaa);
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4));
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4));
    k = _mm_xor_si128(k, _mm_slli_si128(k, 4));
    return _mm_xor_si128(k, a);
}

AESNI static void aes_schluessel(__m128i rk[15], const u8 key[32]) {
    rk[0] = _mm_loadu_si128((const __m128i *)key);
    rk[1] = _mm_loadu_si128((const __m128i *)(key + 16));
#define PAAR(i, rc)                                                                                                          \
    rk[i] = ek_a(rk[i - 2], _mm_aeskeygenassist_si128(rk[i - 1], rc));                                                       \
    rk[i + 1] = ek_b(rk[i - 1], rk[i])
    PAAR(2, 0x01); PAAR(4, 0x02); PAAR(6, 0x04); PAAR(8, 0x08); PAAR(10, 0x10); PAAR(12, 0x20);
    rk[14] = ek_a(rk[12], _mm_aeskeygenassist_si128(rk[13], 0x40));
#undef PAAR
}

typedef struct { __m128i daten[15], tweak[15]; } XtsSchluessel;

AESNI static void xts_schluessel(XtsSchluessel *x, const u8 key[64], int ent) {
    __m128i d[15];
    aes_schluessel(d, key);
    aes_schluessel(x->tweak, key + 32);
    if (!ent) {
        memcpy(x->daten, d, sizeof d);
    } else {
        x->daten[0] = d[14];
        for (int i = 1; i < 14; i++) x->daten[i] = _mm_aesimc_si128(d[14 - i]);
        x->daten[14] = d[0];
    }
}

/* ein Sektor (Vielfaches von 128 Byte) an Ort und Stelle */
AESNI static void xts_sektor(const XtsSchluessel *x, u64 sektor, u8 *d, u32 bs, int ent) {
    __m128i t = _mm_xor_si128(_mm_set_epi64x(0, (long long)sektor), x->tweak[0]);
    u64 w[2];
    for (int r = 1; r < 14; r++) t = _mm_aesenc_si128(t, x->tweak[r]);
    t = _mm_aesenclast_si128(t, x->tweak[14]);
    _mm_storeu_si128((__m128i *)w, t);
    for (u32 p = 0; p < bs; p += 128) {
        __m128i b[8], tw[8];
        for (int i = 0; i < 8; i++) {                  /* Tweak mal alpha in GF(2^128) */
            u64 ueber = w[1] >> 63;
            tw[i] = _mm_set_epi64x((long long)w[1], (long long)w[0]);
            w[1] = (w[1] << 1) | (w[0] >> 63);
            w[0] = (w[0] << 1) ^ (ueber * 0x87);
        }
        for (int i = 0; i < 8; i++) b[i] = _mm_xor_si128(_mm_xor_si128(_mm_loadu_si128((const __m128i *)(d + p + 16 * i)), tw[i]), x->daten[0]);
        if (!ent) {
            for (int r = 1; r < 14; r++)
                for (int i = 0; i < 8; i++) b[i] = _mm_aesenc_si128(b[i], x->daten[r]);
            for (int i = 0; i < 8; i++) b[i] = _mm_aesenclast_si128(b[i], x->daten[14]);
        } else {
            for (int r = 1; r < 14; r++)
                for (int i = 0; i < 8; i++) b[i] = _mm_aesdec_si128(b[i], x->daten[r]);
            for (int i = 0; i < 8; i++) b[i] = _mm_aesdeclast_si128(b[i], x->daten[14]);
        }
        for (int i = 0; i < 8; i++) _mm_storeu_si128((__m128i *)(d + p + 16 * i), _mm_xor_si128(b[i], tw[i]));
    }
}

/* ---------------------------------------------------------------- S1 für bis zu vier Sektoren auf einmal */
typedef struct {
    const u8 *T, *Ti;
    Muster spalten, maske;
    shake4_fn shake4;
    u32 bs;
} S1;

/* Spalten (perm, cols) und Masken der Sektoren erster ... erster + n - 1 (n <= 4; die übrigen Bahnen rechnen umsonst mit) */
static void s1_vorbereiten(const S1 *s, u64 erster, int n, u8 perm[VIER][MAX_SPALTEN], int cols[VIER], u8 *maske) {
    u8 block[VIER][RATE], ab[VIER][STUECK];
    u8 *aus[VIER];
    for (int l = 0; l < VIER; l++) {
        memcpy(block[l], s->spalten.block, RATE);
        nummer_setzen(block[l], &s->spalten, erster + (u64)l);
        aus[l] = ab[l];
    }
    s->shake4((const u8(*)[RATE])block, aus, RATE);    /* 34 Zahlen; gebraucht werden höchstens 12 */
    for (int l = 0; l < n; l++) {
        cols[l] = ziehen(ab[l], RATE / 4, perm[l]);
        if (!cols[l]) {                                /* so viele verworfene Zahlen: praktisch nie - dann alle 68 des ersten Stücks */
            s->shake4((const u8(*)[RATE])block, aus, STUECK);
            cols[l] = ziehen(ab[l], STUECK / 4, perm[l]);
        }
    }
    for (int l = 0; l < VIER; l++) {
        memcpy(block[l], s->maske.block, RATE);
        nummer_setzen(block[l], &s->maske, erster + (u64)l);
    }
    for (u32 z = 0, pos = 0; pos < s->bs; z++, pos += STUECK) {
        for (int l = 0; l < VIER; l++) {
            zaehler_setzen(block[l], &s->maske, z);
            aus[l] = maske + (size_t)l * s->bs + pos;
        }
        s->shake4((const u8(*)[RATE])block, aus, s->bs - pos < STUECK ? s->bs - pos : STUECK);
    }
}

IMMER void s1_ver(const S1 *s, const u8 *ein, u8 *aus, const u8 *perm, u32 cols, const u8 *maske) {
    u8 y[MAX_BS];
    u32 p = 0, bs = s->bs;
    for (u32 k = 0; k < cols; k++)                     /* 1a-1c und Feistel als Tabelle, dann Spalte für Spalte */
        for (u32 i = perm[k]; i < bs; i += cols) y[p++] = s->T[ein[i]];
    for (u32 i = 0; i < bs; i++)                       /* Maske: je Halbbyte mod 16 */
        aus[i] = (u8)((((y[i] & 15) + (maske[i] & 15)) & 15) | (((y[i] & 240) + (maske[i] & 240)) & 240));
}

IMMER void s1_ent(const S1 *s, const u8 *ein, u8 *aus, const u8 *perm, u32 cols, const u8 *maske) {
    u8 y[MAX_BS];
    u32 p = 0, bs = s->bs;
    for (u32 i = 0; i < bs; i++)
        y[i] = (u8)((((ein[i] & 15) - (maske[i] & 15)) & 15) | (((ein[i] & 240) - (maske[i] & 240)) & 240));
    for (u32 k = 0; k < cols; k++)
        for (u32 i = perm[k]; i < bs; i += cols) aus[i] = s->Ti[y[p++]];
}

/* ---------------------------------------------------------------- nach außen */
EXPORT int lwk_abi(void) { return ABI; }

/* Was dieser Prozessor kann. Selbst gefragt (CPUID) statt mit __builtin_cpu_supports: Das braucht ein Stück aus der Bibliothek des
   Übersetzers, das nicht überall dabei ist (zig meldet damit immer "kann nichts"). AVX2 zählt nur, wenn auch das Betriebssystem die
   breiten Register beim Wechsel zwischen Programmen sichert (OSXSAVE, dann Bit 1 und 2 in XCR0). */
EXPORT int lwk_kann(void) {
    enum { C1_SSE41 = 1 << 19, C1_AES = 1 << 25, C1_OSXSAVE = 1 << 27, C1_AVX = 1 << 28, B7_AVX2 = 1 << 5 };
    unsigned a, b, c, d, xl, xh;
    int kann = 0;
    if (!__get_cpuid(1, &a, &b, &c, &d)) return 0;
    if ((c & C1_AES) && (c & C1_SSE41)) kann |= KANN_AES;
    if ((c & C1_OSXSAVE) && (c & C1_AVX)) {
        __asm__ volatile("xgetbv" : "=a"(xl), "=d"(xh) : "c"(0));
        if ((xl & 6) == 6 && __get_cpuid_count(7, 0, &a, &b, &c, &d) && (b & B7_AVX2)) kann |= KANN_AVX2;
    }
    return kann;
}

/* nur für die Prüfung: aus vorgegebenen Zahlen ziehen (verworfene Zahlen kommen sonst praktisch nie vor) */
EXPORT int lwk_ziehen(const u8 *zahlen, u32 n, u8 *perm) { return ziehen(zahlen, n, perm); }

/* anzahl Sektoren ab Nummer erster ver- (ent = 0) oder entschlüsseln (ent = 1).
   tab: T, T_inv (je 256 Byte), k_trans, k_mask (je 32); xts: schichten x 64 Byte Schlüssel (0 = nur S1).
   ein und aus sind verschieden oder genau derselbe Puffer. mit: Fähigkeiten, die benutzt werden dürfen (lwk_kann). 0 = gut. */
EXPORT int lwk_sektoren(const u8 *tab, const u8 *xts, int schichten, u64 erster, u64 anzahl, u32 bs, const u8 *ein, u8 *aus, int ent, int mit) {
    S1 s;
    XtsSchluessel x[2];
    u8 maske[VIER * MAX_BS], perm[VIER][MAX_SPALTEN];
    int cols[VIER];
    if (bs < 512 || bs > MAX_BS || bs % 128) return E_BS;
    if (schichten < 0 || schichten > 2) return E_LAENGE;
    if (schichten && !(mit & KANN_AES)) return E_AES;
    s.T = tab;
    s.Ti = tab + 256;
    s.bs = bs;
    s.shake4 = mit & KANN_AVX2 ? shake4_avx2 : shake4_einzeln;
    muster(&s.spalten, tab + 512, bs, 1);
    muster(&s.maske, tab + 544, bs, 0);
    for (int i = 0; i < schichten; i++) xts_schluessel(&x[i], xts + 64 * i, ent);
    for (u64 i = 0; i < anzahl; i += VIER) {
        int n = anzahl - i < VIER ? (int)(anzahl - i) : VIER;
        s1_vorbereiten(&s, erster + i, n, perm, cols, maske);
        for (int l = 0; l < n; l++) {
            u64 nr = erster + i + (u64)l;
            const u8 *e = ein + (i + (u64)l) * bs;
            u8 *a = aus + (i + (u64)l) * bs;
            if (!cols[l]) return E_LAENGE;             /* auch 68 Zahlen reichten nicht (unter 1 zu 10^400) */
            if (!ent) {
                s1_ver(&s, e, a, perm[l], (u32)cols[l], maske + (size_t)l * bs);
                for (int k = 0; k < schichten; k++) xts_sektor(&x[k], nr, a, bs, 0);
            } else {
                u8 z[MAX_BS];
                memcpy(z, e, bs);
                for (int k = schichten - 1; k >= 0; k--) xts_sektor(&x[k], nr, z, bs, 1);
                s1_ent(&s, z, a, perm[l], (u32)cols[l], maske + (size_t)l * bs);
            }
        }
    }
    return 0;
}

/* ---------------------------------------------------------------- Zusatz-Schichten über S3 (core/zusatz.py) */
#include "zusatz.h"
#include "zusatz2.h"
#include "zusatzxts.h"

/* Einmal gleich nach dem Laden, bevor ein zweiter Faden lwk_zusatz benutzt. */
EXPORT void lwk_zusatz_tabellen(void) { zusatz_tabellen(); zusatz2_tabellen(); zxts_tabellen(); }

/* mat: 192 Byte Schlüssel und Zähler-Anfänge; rechnet daten[von … bis) auf der Stelle (Ver- und Entschlüsseln sind dasselbe). */
EXPORT void lwk_zusatz(const u8 *mat, u64 zaehler, u8 *daten, u64 von, u64 bis) { zusatz(mat, zaehler, daten, (size_t)von, (size_t)bis); }

/* dasselbe mit dem zweiten Satz (fünf Chiffren, zusatz2.h). mat: 184 Byte */
EXPORT void lwk_zusatz2(const u8 *mat, u64 zaehler, u8 *daten, u64 von, u64 bis) { zusatz2(mat, zaehler, daten, (size_t)von, (size_t)bis); }

/* Laufwerk-Format 6: die vier Zusatz-Schichten (zusatzxts.h) auf anzahl Sektoren ab Nummer erster, an Ort und Stelle. mat: 256 Byte. 0 = gut. */
EXPORT int lwk_zxts(const u8 *mat, u64 erster, u64 anzahl, u32 bs, u8 *daten, int ent) {
    if (bs < 512 || bs > MAX_BS || bs % 128) return E_BS;
    zxts(mat, erster, anzahl, daten, bs, ent);
    return 0;
}
