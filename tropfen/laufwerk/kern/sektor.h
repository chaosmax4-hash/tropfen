/* Der gemeinsame Teil der Sektor-Verschlüsselung S1 -> S2 -> S3 (3.9.7): S1 für Daten (core/s1daten.py) und XTS-AES-256 (laufwerk/xts.py) in reinem C.

   Benutzt von lwkern.c (Laufwerke am PC; dort dazu die schnellen Fassungen mit AES- und AVX2-Befehlen) und von discord/wasm/tcore.c (Laufwerk-Dateien in
   Web-App, Browser-Erweiterung und Discord). Wer es einbindet, gibt u8, u32, u64, IMMER, memcpy und memset vor. Keine Bibliotheken, kein eigener
   Speicher, nichts Veränderliches außerhalb der Aufrufe.

   AES ohne Tabellen: Vier Blöcke liegen Bit für Bit nebeneinander in acht 64-Bit-Zahlen, die S-Box ist eine Schaltung aus UND und XOR (Boyar und
   Peralta, "A new combinational logic minimization technique with applications to cryptology", 2009). So hängt keine Zeit und kein Speicherzugriff von
   Schlüssel oder Daten ab - im Browser wichtig, wo andere Seiten auf demselben Prozessor rechnen. */
#ifndef TROPFEN_SEKTOR_H
#define TROPFEN_SEKTOR_H

enum { RATE = 136, STUECK = 272, MIN_SPALTEN = 5, MAX_SPALTEN = 12, MAX_BS = 4096, VIER = 4 };
enum { E_BS = -1, E_AES = -2, E_LAENGE = -3 };

/* ---------------------------------------------------------------- SHAKE256 (FIPS 202) für kurze Eingaben: ein Block hinein */
static const u64 SK_RC[24] = {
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
        s[0] = b00 ^ (~b01 & b02) ^ SK_RC[r]; s[1] = b01 ^ (~b02 & b03); s[2] = b02 ^ (~b03 & b04); s[3] = b03 ^ (~b04 & b00); s[4] = b04 ^ (~b00 & b01); \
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

/* ---------------------------------------------------------------- AES-256 ohne Tabellen, vier Blöcke auf einmal */
#define SK_TAUSCH(m, s, x, y) { u64 a_ = (x), b_ = (y); (x) = (a_ & (m)) | ((b_ & (m)) << (s)); (y) = ((a_ >> (s)) & (m)) | (b_ & ~(u64)(m)); }

/* Bits umsortieren: aus je einem Byte pro Stelle wird je eine Bit-Ebene pro Zahl (und zurück) */
IMMER void sk_ebenen(u64 *q) {
    for (int i = 0; i < 8; i += 2) SK_TAUSCH(0x5555555555555555ULL, 1, q[i], q[i + 1])
    for (int i = 0; i < 8; i += 4) { SK_TAUSCH(0x3333333333333333ULL, 2, q[i], q[i + 2]) SK_TAUSCH(0x3333333333333333ULL, 2, q[i + 1], q[i + 3]) }
    for (int i = 0; i < 4; i++) SK_TAUSCH(0x0F0F0F0F0F0F0F0FULL, 4, q[i], q[i + 4])
}

IMMER u64 sk_weit(const u8 *b) {                       /* 4 Byte auf 64 Bit verteilen */
    u64 x = (u64)b[0] | (u64)b[1] << 8 | (u64)b[2] << 16 | (u64)b[3] << 24;
    x = (x | x << 16) & 0x0000FFFF0000FFFFULL;
    return (x | x << 8) & 0x00FF00FF00FF00FFULL;
}

IMMER void sk_eng(u8 *b, u64 x) {
    x &= 0x00FF00FF00FF00FFULL;
    x = (x | x >> 8) & 0x0000FFFF0000FFFFULL;
    x |= x >> 16;
    b[0] = (u8)x; b[1] = (u8)(x >> 8); b[2] = (u8)(x >> 16); b[3] = (u8)(x >> 24);
}

IMMER void sk_rein(u64 q[8], const u8 b[64]) {
    for (int i = 0; i < 4; i++) {
        q[i] = sk_weit(b + 16 * i) | sk_weit(b + 16 * i + 8) << 8;
        q[i + 4] = sk_weit(b + 16 * i + 4) | sk_weit(b + 16 * i + 12) << 8;
    }
    sk_ebenen(q);
}

IMMER void sk_raus(u8 b[64], u64 q[8]) {
    sk_ebenen(q);
    for (int i = 0; i < 4; i++) {
        sk_eng(b + 16 * i, q[i]); sk_eng(b + 16 * i + 8, q[i] >> 8);
        sk_eng(b + 16 * i + 4, q[i + 4]); sk_eng(b + 16 * i + 12, q[i + 4] >> 8);
    }
}

IMMER void sk_sbox(u64 *q) {
    u64 x0 = q[7], x1 = q[6], x2 = q[5], x3 = q[4], x4 = q[3], x5 = q[2], x6 = q[1], x7 = q[0];
    u64 y14 = x3 ^ x5, y13 = x0 ^ x6, y9 = x0 ^ x3, y8 = x0 ^ x5, t0 = x1 ^ x2, y1 = t0 ^ x7, y4 = y1 ^ x3, y12 = y13 ^ y14, y2 = y1 ^ x0, y5 = y1 ^ x6, y3 = y5 ^ y8;
    u64 t1 = x4 ^ y12, y15 = t1 ^ x5, y20 = t1 ^ x1, y6 = y15 ^ x7, y10 = y15 ^ t0, y11 = y20 ^ y9, y7 = x7 ^ y11, y17 = y10 ^ y11, y19 = y10 ^ y8, y16 = t0 ^ y11, y21 = y13 ^ y16, y18 = x0 ^ y16;
    u64 t2 = y12 & y15, t4 = (y3 & y6) ^ t2, t6 = (y4 & x7) ^ t2, t7 = y13 & y16, t9 = (y5 & y1) ^ t7, t11 = (y2 & y7) ^ t7, t12 = y9 & y11, t14 = (y14 & y17) ^ t12, t16 = (y8 & y10) ^ t12;
    u64 t21 = t4 ^ t14 ^ y20, t22 = t6 ^ t16 ^ y19, t23 = t9 ^ t14 ^ y21, t24 = t11 ^ t16 ^ y18;
    u64 t25 = t21 ^ t22, t26 = t21 & t23, t27 = t24 ^ t26, t29 = (t25 & t27) ^ t22, t30 = t23 ^ t24, t33 = ((t22 ^ t26) & t30) ^ t24, t34 = t23 ^ t33, t36 = t24 & (t27 ^ t33), t37 = t36 ^ t34;
    u64 t40 = t25 ^ (t29 & (t27 ^ t36)), t41 = t40 ^ t37, t42 = t29 ^ t33, t43 = t29 ^ t40, t44 = t33 ^ t37, t45 = t42 ^ t41;
    u64 z0 = t44 & y15, z1 = t37 & y6, z2 = t33 & x7, z3 = t43 & y16, z4 = t40 & y1, z5 = t29 & y7, z6 = t42 & y11, z7 = t45 & y17, z8 = t41 & y10;
    u64 z9 = t44 & y12, z10 = t37 & y3, z11 = t33 & y4, z12 = t43 & y13, z13 = t40 & y5, z14 = t29 & y2, z15 = t42 & y9, z16 = t45 & y14, z17 = t41 & y8;
    u64 t46 = z15 ^ z16, t47 = z10 ^ z11, t48 = z5 ^ z13, t49 = z9 ^ z10, t50 = z2 ^ z12, t51 = z2 ^ z5, t52 = z7 ^ z8, t53 = z0 ^ z3, t54 = z6 ^ z7, t55 = z16 ^ z17, t56 = z12 ^ t48;
    u64 t57 = t50 ^ t53, t58 = z4 ^ t46, t59 = z3 ^ t54, t60 = t46 ^ t57, t61 = z14 ^ t57, t62 = t52 ^ t58, t63 = t49 ^ t58, t64 = z4 ^ t59, t65 = t61 ^ t62, t66 = z1 ^ t63;
    u64 s0 = t59 ^ t63, s6 = t56 ^ ~t62, s7 = t48 ^ ~t60, t67 = t64 ^ t65, s3 = t53 ^ t66, s4 = t51 ^ t66, s5 = t47 ^ t65, s1 = t64 ^ ~s3, s2 = t55 ^ ~t67;
    q[7] = s0; q[6] = s1; q[5] = s2; q[4] = s3; q[3] = s4; q[2] = s5; q[1] = s6; q[0] = s7;
}

/* Umkehrung der affinen Abbildung der S-Box (mit dem Fehlbetrag 0x63) */
IMMER void sk_affin_um(u64 *q) {
    u64 a[8];
    for (int i = 0; i < 8; i++) a[i] = 0x63 >> i & 1 ? ~q[i] : q[i];
    for (int i = 0; i < 8; i++) q[i] = a[(i + 2) & 7] ^ a[(i + 5) & 7] ^ a[(i + 7) & 7];
}

/* S-Box = affin(Kehrwert), also Umkehrung = Kehrwert(affin rückwärts) = affin rückwärts(S-Box(affin rückwärts)) */
IMMER void sk_sbox_um(u64 *q) { sk_affin_um(q); sk_sbox(q); sk_affin_um(q); }

IMMER void sk_zeilen(u64 *q) {                         /* je 16 Bit eine Zeile, darin 4 Bit je Spalte: Zeile r um r Spalten drehen */
    for (int i = 0; i < 8; i++) {
        u64 x = q[i];
        q[i] = (x & 0x000000000000FFFFULL) | (x & 0x00000000FFF00000ULL) >> 4 | (x & 0x00000000000F0000ULL) << 12 | (x & 0x0000FF0000000000ULL) >> 8
             | (x & 0x000000FF00000000ULL) << 8 | (x & 0xF000000000000000ULL) >> 12 | (x & 0x0FFF000000000000ULL) << 4;
    }
}

IMMER void sk_zeilen_um(u64 *q) {
    for (int i = 0; i < 8; i++) {
        u64 x = q[i];
        q[i] = (x & 0x000000000000FFFFULL) | (x & 0x000000000FFF0000ULL) << 4 | (x & 0x00000000F0000000ULL) >> 12 | (x & 0x000000FF00000000ULL) << 8
             | (x & 0x0000FF0000000000ULL) >> 8 | (x & 0x000F000000000000ULL) << 12 | (x & 0xFFF0000000000000ULL) >> 4;
    }
}

#define SK_R(x, n) ((x) >> (n) | (x) << (64 - (n)))
/* mal 2 in GF(2^8), Bit-Ebenen von a nach b */
IMMER void sk_mal2(u64 *b, const u64 *a) { b[0] = a[7]; b[1] = a[0] ^ a[7]; b[2] = a[1]; b[3] = a[2] ^ a[7]; b[4] = a[3] ^ a[7]; b[5] = a[4]; b[6] = a[5]; b[7] = a[6]; }

IMMER void sk_spalten(u64 *q) {                        /* neu = 2 (a0 + a1) + a1 + a2 + a3 */
    u64 s[8], d[8];
    for (int i = 0; i < 8; i++) s[i] = q[i] ^ SK_R(q[i], 16);
    sk_mal2(d, s);
    for (int i = 0; i < 8; i++) q[i] = d[i] ^ SK_R(q[i], 16) ^ SK_R(s[i], 32);
}

IMMER void sk_spalten_um(u64 *q) {                     /* erst jedem Byte 4 (a0 + a2) dazu, dann wie vorwärts */
    u64 s[8], d[8];
    for (int i = 0; i < 8; i++) s[i] = q[i] ^ SK_R(q[i], 32);
    sk_mal2(d, s); sk_mal2(s, d);
    for (int i = 0; i < 8; i++) q[i] ^= s[i];
    sk_spalten(q);
}

typedef struct { u64 daten[15][8], tweak[15][8]; } XtsWeich;

static void sk_aes_schluessel(u64 rk[15][8], const u8 key[32]) {
    u8 w[240];
    u32 rcon = 1;
    memcpy(w, key, 32);
    for (int i = 32; i < 240; i += 4) {
        u8 t[4];
        memcpy(t, w + i - 4, 4);
        if (i % 16 == 0) {                             /* S-Box auf die vier Bytes, vor jedem zweiten Mal auch drehen und rcon */
            u64 q[8];
            u8 b[64] = {0};
            memcpy(b, t, 4); sk_rein(q, b); sk_sbox(q); sk_raus(b, q);
            if (i % 32 == 0) { t[0] = (u8)(b[1] ^ rcon); t[1] = b[2]; t[2] = b[3]; t[3] = b[0]; rcon <<= 1; } else memcpy(t, b, 4);
        }
        for (int k = 0; k < 4; k++) w[i + k] = w[i + k - 32] ^ t[k];
    }
    for (int r = 0; r < 15; r++) {
        u8 b[64];
        for (int k = 0; k < 4; k++) memcpy(b + 16 * k, w + 16 * r, 16);
        sk_rein(rk[r], b);
    }
}

IMMER void sk_dazu(u64 *q, const u64 *k) { for (int i = 0; i < 8; i++) q[i] ^= k[i]; }

static void sk_aes4(u64 q[8], const u64 rk[15][8], int ent) {
    if (!ent) {
        sk_dazu(q, rk[0]);
        for (int r = 1; r < 14; r++) { sk_sbox(q); sk_zeilen(q); sk_spalten(q); sk_dazu(q, rk[r]); }
        sk_sbox(q); sk_zeilen(q); sk_dazu(q, rk[14]);
    } else {
        sk_dazu(q, rk[14]);
        for (int r = 13; r > 0; r--) { sk_zeilen_um(q); sk_sbox_um(q); sk_dazu(q, rk[r]); sk_spalten_um(q); }
        sk_zeilen_um(q); sk_sbox_um(q); sk_dazu(q, rk[0]);
    }
}

static void sk_xts_schluessel(XtsWeich *x, const u8 key[64]) { sk_aes_schluessel(x->daten, key); sk_aes_schluessel(x->tweak, key + 32); }

/* n (1-4) Sektoren ab Nummer erster an Ort und Stelle; ihre Anfangs-Tweaks entstehen in einem Zug */
static void sk_xts(const XtsWeich *x, u64 erster, u32 n, u8 *d, u32 bs, int ent) {
    u8 anfang[64] = {0};
    u64 q[8];
    for (u32 l = 0; l < n; l++) for (int i = 0; i < 8; i++) anfang[16 * l + i] = (u8)((erster + l) >> (8 * i));
    sk_rein(q, anfang); sk_aes4(q, x->tweak, 0); sk_raus(anfang, q);
    for (u32 l = 0; l < n; l++) {
        u64 w[2] = {0, 0};
        for (int i = 0; i < 16; i++) w[i >> 3] |= (u64)anfang[16 * l + i] << (8 * (i & 7));
        for (u32 p = 0; p < bs; p += 64) {
            u8 b[64], t[64], *s = d + (size_t)l * bs + p;
            for (int k = 0; k < 4; k++) {
                u64 ueber = w[1] >> 63;
                for (int i = 0; i < 16; i++) t[16 * k + i] = (u8)(w[i >> 3] >> (8 * (i & 7)));
                w[1] = w[1] << 1 | w[0] >> 63; w[0] = w[0] << 1 ^ ueber * 0x87;
            }
            for (int i = 0; i < 64; i++) b[i] = s[i] ^ t[i];
            sk_rein(q, b); sk_aes4(q, x->daten, ent); sk_raus(b, q);
            for (int i = 0; i < 64; i++) s[i] = b[i] ^ t[i];
        }
    }
}

/* anzahl Sektoren ab Nummer erster ver- (ent = 0) oder entschlüsseln (ent = 1): S1 -> S2 -> S3 ganz in reinem C, an Ort und Stelle.
   tab: T, T_inv (je 256 Byte), k_trans, k_mask (je 32); xts: 2 x 64 Byte Schlüssel. 0 = gut. */
static int sk_sektoren(const u8 *tab, const u8 *xts, u64 erster, u64 anzahl, u32 bs, u8 *d, int ent) {
    S1 s;
    XtsWeich x[2];
    u8 maske[VIER * MAX_BS], perm[VIER][MAX_SPALTEN], z[VIER * MAX_BS];
    int cols[VIER];
    if (bs < 512 || bs > MAX_BS || bs % 128) return E_BS;
    s.T = tab; s.Ti = tab + 256; s.bs = bs; s.shake4 = shake4_einzeln;
    muster(&s.spalten, tab + 512, bs, 1); muster(&s.maske, tab + 544, bs, 0);
    for (int i = 0; i < 2; i++) sk_xts_schluessel(&x[i], xts + 64 * i);
    for (u64 i = 0; i < anzahl; i += VIER) {
        int n = anzahl - i < VIER ? (int)(anzahl - i) : VIER;
        u8 *a = d + (size_t)i * bs;
        s1_vorbereiten(&s, erster + i, n, perm, cols, maske);
        for (int l = 0; l < n; l++) if (!cols[l]) return E_LAENGE;
        memcpy(z, a, (size_t)n * bs);
        if (!ent) {
            for (int l = 0; l < n; l++) s1_ver(&s, z + (size_t)l * bs, a + (size_t)l * bs, perm[l], (u32)cols[l], maske + (size_t)l * bs);
            for (int k = 0; k < 2; k++) sk_xts(&x[k], erster + i, (u32)n, a, bs, 0);
        } else {
            for (int k = 1; k >= 0; k--) sk_xts(&x[k], erster + i, (u32)n, z, bs, 1);
            for (int l = 0; l < n; l++) s1_ent(&s, z + (size_t)l * bs, a + (size_t)l * bs, perm[l], (u32)cols[l], maske + (size_t)l * bs);
        }
    }
    return 0;
}

#endif
