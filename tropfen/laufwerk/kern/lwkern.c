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
#include "sektor.h"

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

/* dasselbe ohne besondere Befehle des Prozessors (sektor.h), an Ort und Stelle - so rechnet es im Browser; hier für die Prüfung */
EXPORT int lwk_weich(const u8 *tab, const u8 *xts, u64 erster, u64 anzahl, u32 bs, u8 *daten, int ent) { return sk_sektoren(tab, xts, erster, anzahl, bs, daten, ent); }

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
