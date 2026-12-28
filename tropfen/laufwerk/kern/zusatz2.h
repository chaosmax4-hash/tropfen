/* Der zweite Satz Zusatz-Schichten (3.9.7): fünf weitere Blockchiffren über den vier aus zusatz.h, jede mit eigenem Schlüssel, im Zählermodus.

     Camellia-256   Japan                                RFC 3713                  24 Runden
     SEED           Südkorea                             RFC 4269                  16 Runden, Schlüssel 128 Bit
     LEA-256        Südkorea                             KS X 3246, ISO 29192-2    32 Runden
     Serpent-256    Großbritannien, Israel, Norwegen     AES-Wettbewerb, Platz 2   32 Runden
     Twofish-256    USA                                  AES-Wettbewerb, Endrunde  16 Runden

   Alle haben 128-Bit-Blöcke. Dasselbe in Python: core/zusatz2.py; tests/test_zusatz2_397.py prüft die amtlichen Testwerte und vergleicht. Steckt in
   denselben zwei Programmen wie zusatz.h und braucht dessen Hilfsfunktionen. Gerechnet werden immer vier Blöcke nebeneinander. LEA und Serpent
   kommen ohne Tabellen aus; für die anderen gilt derselbe Hinweis zu Zugriffszeiten wie dort. */

enum { ZUSATZ2_LAENGE = 184 };     /* Camellia 32 + 8, SEED 16 + 8, LEA 32 + 8, Serpent 32 + 8, Twofish 32 + 8: Schlüssel, dann Anfang des Zählers */

static const u8 ZZ_CAM_S[256] = {
     112, 130, 44, 236, 179, 39, 192, 229, 228, 133, 87, 53, 234, 12, 174, 65, 35, 239, 107, 147, 69, 25, 165, 33, 237, 14, 79, 78, 29, 101, 146, 189,
     134, 184, 175, 143, 124, 235, 31, 206, 62, 48, 220, 95, 94, 197, 11, 26, 166, 225, 57, 202, 213, 71, 93, 61, 217, 1, 90, 214, 81, 86, 108, 77,
     139, 13, 154, 102, 251, 204, 176, 45, 116, 18, 43, 32, 240, 177, 132, 153, 223, 76, 203, 194, 52, 126, 118, 5, 109, 183, 169, 49, 209, 23, 4, 215,
     20, 88, 58, 97, 222, 27, 17, 28, 50, 15, 156, 22, 83, 24, 242, 34, 254, 68, 207, 178, 195, 181, 122, 145, 36, 8, 232, 168, 96, 252, 105, 80,
     170, 208, 160, 125, 161, 137, 98, 151, 84, 91, 30, 149, 224, 255, 100, 210, 16, 196, 0, 72, 163, 247, 117, 219, 138, 3, 230, 218, 9, 63, 221, 148,
     135, 92, 131, 2, 205, 74, 144, 51, 115, 103, 246, 243, 157, 127, 191, 226, 82, 155, 216, 38, 200, 55, 198, 59, 129, 150, 111, 75, 19, 190, 99, 46,
     233, 121, 167, 140, 159, 110, 188, 142, 41, 245, 249, 182, 47, 253, 180, 89, 120, 152, 6, 106, 231, 70, 113, 186, 212, 37, 171, 66, 136, 162, 141, 250,
     114, 7, 185, 85, 248, 238, 172, 10, 54, 73, 42, 104, 60, 56, 241, 164, 64, 40, 211, 123, 187, 201, 67, 193, 21, 227, 173, 244, 119, 199, 128, 158};
static const u8 ZZ_SEED_S[2][256] = {
    {169, 133, 214, 211, 84, 29, 172, 37, 93, 67, 24, 30, 81, 252, 202, 99, 40, 68, 32, 157, 224, 226, 200, 23, 165, 143, 3, 123, 187, 19, 210, 238,
     112, 140, 63, 168, 50, 221, 246, 116, 236, 149, 11, 87, 92, 91, 189, 1, 36, 28, 115, 152, 16, 204, 242, 217, 44, 231, 114, 131, 155, 209, 134, 201,
     96, 80, 163, 235, 13, 182, 158, 79, 183, 90, 198, 120, 166, 18, 175, 213, 97, 195, 180, 65, 82, 125, 141, 8, 31, 153, 0, 25, 4, 83, 247, 225,
     253, 118, 47, 39, 176, 139, 14, 171, 162, 110, 147, 77, 105, 124, 9, 10, 191, 239, 243, 197, 135, 20, 254, 100, 222, 46, 75, 26, 6, 33, 107, 102,
     2, 245, 146, 138, 12, 179, 126, 208, 122, 71, 150, 229, 38, 128, 173, 223, 161, 48, 55, 174, 54, 21, 34, 56, 244, 167, 69, 76, 129, 233, 132, 151,
     53, 203, 206, 60, 113, 17, 199, 137, 117, 251, 218, 248, 148, 89, 130, 196, 255, 73, 57, 103, 192, 207, 215, 184, 15, 142, 66, 35, 145, 108, 219, 164,
     52, 241, 72, 194, 111, 61, 45, 64, 190, 62, 188, 193, 170, 186, 78, 85, 59, 220, 104, 127, 156, 216, 74, 86, 119, 160, 237, 70, 181, 43, 101, 250,
     227, 185, 177, 159, 94, 249, 230, 178, 49, 234, 109, 95, 228, 240, 205, 136, 22, 58, 88, 212, 98, 41, 7, 51, 232, 27, 5, 121, 144, 106, 42, 154},
    {56, 232, 45, 166, 207, 222, 179, 184, 175, 96, 85, 199, 68, 111, 107, 91, 195, 98, 51, 181, 41, 160, 226, 167, 211, 145, 17, 6, 28, 188, 54, 75,
     239, 136, 108, 168, 23, 196, 22, 244, 194, 69, 225, 214, 63, 61, 142, 152, 40, 78, 246, 62, 165, 249, 13, 223, 216, 43, 102, 122, 39, 47, 241, 114,
     66, 212, 65, 192, 115, 103, 172, 139, 247, 173, 128, 31, 202, 44, 170, 52, 210, 11, 238, 233, 93, 148, 24, 248, 87, 174, 8, 197, 19, 205, 134, 185,
     255, 125, 193, 49, 245, 138, 106, 177, 209, 32, 215, 2, 34, 4, 104, 113, 7, 219, 157, 153, 97, 190, 230, 89, 221, 81, 144, 220, 154, 163, 171, 208,
     129, 15, 71, 26, 227, 236, 141, 191, 150, 123, 92, 162, 161, 99, 35, 77, 200, 158, 156, 58, 12, 46, 186, 110, 159, 90, 242, 146, 243, 73, 120, 204,
     21, 251, 112, 117, 127, 53, 16, 3, 100, 109, 198, 116, 213, 180, 234, 9, 118, 25, 254, 64, 18, 224, 189, 5, 250, 1, 240, 42, 94, 169, 86, 67,
     133, 20, 137, 155, 176, 229, 72, 121, 151, 252, 30, 130, 33, 140, 27, 95, 119, 84, 178, 29, 37, 79, 0, 70, 237, 88, 82, 235, 126, 218, 201, 253,
     48, 149, 101, 60, 182, 228, 187, 124, 14, 80, 57, 38, 50, 132, 105, 147, 55, 231, 36, 164, 203, 83, 10, 135, 217, 76, 131, 143, 206, 59, 74, 183}};

typedef u32 z4 __attribute__((vector_size(16)));                 /* dasselbe Wort aus vier Blöcken */
#define ZZ_ROL(x, n) ((x) << (n) | (x) >> (32 - (n)))
static u64 zz_cam[8][256];
static u32 zz_seed[4][256], zz_mds[4][256];
static u8 zz_q[2][256];

/* Alle Tabellen rechnen: einmal, nach zusatz_tabellen(), nicht aus zwei Fäden zugleich. */
static void zusatz2_tabellen(void) {
    static const u8 P[8] = {0x97, 0x3e, 0x6d, 0xcb, 0xee, 0xdd, 0xbb, 0x77};       /* P-Funktion: Bit y-1 = Ausgangsbyte y enthält dieses Eingangsbyte */
    static const u8 M[4] = {0xfc, 0xf3, 0xcf, 0x3f}, MDS[4][4] = {{0x01, 0x5b, 0xef, 0xef}, {0xef, 0xef, 0x5b, 0x01}, {0x5b, 0xef, 0x01, 0xef}, {0x5b, 0x01, 0xef, 0x5b}};
    static const u8 Q[2][4][16] = {{{8, 1, 7, 13, 6, 15, 3, 2, 0, 11, 5, 9, 14, 12, 10, 4}, {14, 12, 11, 8, 1, 2, 3, 5, 15, 4, 10, 6, 7, 0, 9, 13},
                                    {11, 10, 5, 14, 6, 13, 9, 0, 12, 8, 15, 3, 2, 4, 7, 1}, {13, 7, 15, 4, 1, 2, 6, 14, 9, 11, 3, 0, 8, 5, 12, 10}},
                                   {{2, 8, 11, 13, 15, 7, 6, 14, 3, 1, 9, 4, 0, 10, 12, 5}, {1, 14, 2, 11, 4, 12, 3, 7, 6, 13, 10, 5, 15, 9, 0, 8},
                                    {4, 12, 7, 5, 1, 6, 9, 10, 0, 14, 13, 8, 2, 11, 3, 15}, {11, 9, 5, 1, 12, 3, 13, 14, 6, 4, 7, 15, 2, 0, 8, 10}}};
    for (int x = 0; x < 256; x++) {
        u8 a = ZZ_CAM_S[x], s[4] = {a, (u8)(a << 1 | a >> 7), (u8)(a << 7 | a >> 1), ZZ_CAM_S[(u8)(x << 1 | x >> 7)]};
        static const u8 WELCHE[8] = {0, 1, 2, 3, 1, 2, 3, 0};
        for (int i = 0; i < 8; i++) {
            u64 v = 0;
            for (int y = 0; y < 8; y++) if (P[i] >> y & 1) v |= (u64)s[WELCHE[i]] << (8 * (7 - y));
            zz_cam[i][x] = v;
        }
        for (int d = 0; d < 4; d++) {
            u32 v = 0;
            for (int j = 0; j < 4; j++) v |= (u32)(ZZ_SEED_S[d & 1][x] & M[(j + d) & 3]) << (8 * j);
            zz_seed[d][x] = v; v = 0;
            for (int i = 0; i < 4; i++) v |= (u32)z_mal((u32)x, MDS[d][i], 0x169) << (8 * i);
            zz_mds[d][x] = v;
        }
        for (int q = 0; q < 2; q++) {
            int g = x >> 4, h = x & 15;
            for (int i = 0; i < 4; i += 2) { int u = g ^ h, v = g ^ (h >> 1 | (h << 3 & 8)) ^ (g << 3 & 8); g = Q[q][i][u]; h = Q[q][i + 1][v]; }
            zz_q[q][x] = (u8)(h << 4 | g);
        }
    }
}

/* ---- Camellia: 34 Werte in der Reihenfolge des Gebrauchs */
IMMER u64 zz_cam_f(u64 x) {
    return zz_cam[0][x >> 56] ^ zz_cam[1][x >> 48 & 255] ^ zz_cam[2][x >> 40 & 255] ^ zz_cam[3][x >> 32 & 255] ^ zz_cam[4][x >> 24 & 255] ^ zz_cam[5][x >> 16 & 255] ^ zz_cam[6][x >> 8 & 255] ^ zz_cam[7][x & 255];
}
static void zz_cam_schluessel(const u8 *key, u64 rk[34]) {
    static const u64 S[6] = {0xa09e667f3bcc908bULL, 0xb67ae8584caa73b2ULL, 0xc6ef372fe94f82beULL, 0x54ff53a5f1d36f1cULL, 0x10e527fade682d1dULL, 0xb05688c2b3e6c1fdULL};
    static const u8 WAHL[17][2] = {{0, 0}, {3, 0}, {1, 15}, {2, 15}, {1, 30}, {3, 30}, {0, 45}, {2, 45}, {0, 60}, {1, 60}, {3, 60}, {0, 77}, {2, 77}, {1, 94}, {2, 94}, {0, 111}, {3, 111}};
    u64 K[4][2];                                                 /* KL, KR, KA, KB */
    for (int i = 0; i < 4; i++) K[i / 2][i & 1] = __builtin_bswap64(z_le(key + 8 * i));
    u64 a = K[0][0] ^ K[1][0], b = K[0][1] ^ K[1][1];
    b ^= zz_cam_f(a ^ S[0]); a ^= zz_cam_f(b ^ S[1]); a ^= K[0][0]; b ^= K[0][1]; b ^= zz_cam_f(a ^ S[2]); a ^= zz_cam_f(b ^ S[3]);
    K[2][0] = a; K[2][1] = b; a ^= K[1][0]; b ^= K[1][1]; b ^= zz_cam_f(a ^ S[4]); a ^= zz_cam_f(b ^ S[5]); K[3][0] = a; K[3][1] = b;
    for (int i = 0; i < 17; i++) {
        const u64 *k = K[WAHL[i][0]]; int n = WAHL[i][1]; u64 h = k[0], t = k[1];
        if (n >= 64) { u64 e = h; h = t; t = e; n -= 64; }
        rk[2 * i] = n ? h << n | t >> (64 - n) : h; rk[2 * i + 1] = n ? t << n | h >> (64 - n) : t;
    }
}
static void zz_cam_vier(const u64 rk[34], const u64 anfang, u64 nr, u64 s[4][2]) {
    u64 a[4], b[4]; int i = 2;
    Z_4 { a[j] = __builtin_bswap64(anfang) ^ rk[0]; b[j] = (nr + (u64)j) ^ rk[1]; }
    for (int t = 0; t < 4; t++) {
        for (int r = 0; r < 3; r++, i += 2) { Z_4 b[j] ^= zz_cam_f(a[j] ^ rk[i]); Z_4 a[j] ^= zz_cam_f(b[j] ^ rk[i + 1]); }
        if (t < 3) {
            u32 k0 = (u32)(rk[i] >> 32), k1 = (u32)rk[i], k2 = (u32)(rk[i + 1] >> 32), k3 = (u32)rk[i + 1];
            Z_4 {
                u32 u = (u32)(a[j] >> 32), v = (u32)a[j], e = u & k0;
                v ^= ZZ_ROL(e, 1); u ^= v | k1; a[j] = (u64)u << 32 | v;
                u = (u32)(b[j] >> 32); v = (u32)b[j]; u ^= v | k3; e = u & k2; v ^= ZZ_ROL(e, 1); b[j] = (u64)u << 32 | v;
            }
            i += 2;
        }
    }
    Z_4 { s[j][0] = __builtin_bswap64(b[j] ^ rk[32]); s[j][1] = __builtin_bswap64(a[j] ^ rk[33]); }
}

/* ---- SEED */
IMMER u32 zz_seed_g(u32 x) { return zz_seed[0][x & 255] ^ zz_seed[1][x >> 8 & 255] ^ zz_seed[2][x >> 16 & 255] ^ zz_seed[3][x >> 24]; }
static void zz_seed_schluessel(const u8 *key, u32 rk[32]) {
    u32 a = z_be(key), b = z_be(key + 4), c = z_be(key + 8), d = z_be(key + 12), kc = 0x9e3779b9u, e;
    for (int i = 0; i < 16; i++, kc = ZZ_ROL(kc, 1)) {
        rk[2 * i] = zz_seed_g(a + c - kc); rk[2 * i + 1] = zz_seed_g(b - d + kc);
        if (i & 1) { e = c; c = c << 8 | d >> 24; d = d << 8 | e >> 24; } else { e = a; a = a >> 8 | b << 24; b = b >> 8 | e << 24; }
    }
}
static void zz_seed_vier(const u32 rk[32], const u8 *anfang, u64 nr, u32 s[4][4]) {
    u32 w[4][4], x[4], y[4];
    Z_4 { w[j][0] = z_be(anfang); w[j][1] = z_be(anfang + 4); w[j][2] = (u32)((nr + (u64)j) >> 32); w[j][3] = (u32)(nr + (u64)j); }
#define ZZ_RUNDE(a, b, c, d, k)                                                                                                       \
    Z_4 { x[j] = w[j][c] ^ rk[2 * (k)]; y[j] = zz_seed_g(w[j][d] ^ rk[2 * (k) + 1] ^ x[j]); }                                         \
    Z_4 x[j] = zz_seed_g(x[j] + y[j]);                                                                                                \
    Z_4 { y[j] = zz_seed_g(y[j] + x[j]); w[j][a] ^= x[j] + y[j]; w[j][b] ^= y[j]; }
    for (int r = 0; r < 16; r += 2) { ZZ_RUNDE(0, 1, 2, 3, r) ZZ_RUNDE(2, 3, 0, 1, r + 1) }
#undef ZZ_RUNDE
    Z_4 { s[j][0] = __builtin_bswap32(w[j][2]); s[j][1] = __builtin_bswap32(w[j][3]); s[j][2] = __builtin_bswap32(w[j][0]); s[j][3] = __builtin_bswap32(w[j][1]); }
}

/* Vier Zähler-Blöcke als vier Felder mit je einem Wort (unterstes Byte zuerst) und zurück */
IMMER void zz_zaehler(const u8 *anfang, u64 nr, z4 w[4]) {
    u32 t[2][4];
    Z_4 { u64 v = nr + (u64)j; t[0][j] = __builtin_bswap32((u32)(v >> 32)); t[1][j] = __builtin_bswap32((u32)v); }
    u64 a = z_le(anfang);
    w[0] = (z4){(u32)a, (u32)a, (u32)a, (u32)a}; a >>= 32; w[1] = (z4){(u32)a, (u32)a, (u32)a, (u32)a};
    __builtin_memcpy(&w[2], t[0], 16); __builtin_memcpy(&w[3], t[1], 16);
}
IMMER void zz_zurueck(const z4 w[4], u32 s[4][4]) { for (int i = 0; i < 4; i++) Z_4 s[j][i] = w[i][j]; }

/* ---- LEA: nur Addieren, Drehen, Verknüpfen */
static void zz_lea_schluessel(const u8 *key, u32 rk[32][6]) {
    static const u32 D[8] = {0xc3efe9dbu, 0x44626b02u, 0x79e27c8au, 0x78df30ecu, 0x715ea49eu, 0xc785da0au, 0xe04ef22au, 0xe5c40957u};
    static const u8 N[6] = {1, 3, 6, 11, 13, 17};
    u32 t[8];
    __builtin_memcpy(t, key, 32);
    for (int i = 0; i < 32; i++)
        for (int j = 0; j < 6; j++) {
            int k = (6 * i + j) & 7, n = (i + j) & 31; u32 d = n ? ZZ_ROL(D[i & 7], n) : D[i & 7], v = t[k] + d;
            t[k] = rk[i][j] = ZZ_ROL(v, N[j]);
        }
}
static void zz_lea_vier(const u32 rk[32][6], const u8 *anfang, u64 nr, u32 s[4][4]) {
    z4 w[4];
    zz_zaehler(anfang, nr, w);
    for (int r = 0; r < 32; r++) {
        const u32 *k = rk[r];
        z4 a = (w[0] ^ k[0]) + (w[1] ^ k[1]), b = (w[1] ^ k[2]) + (w[2] ^ k[3]), c = (w[2] ^ k[4]) + (w[3] ^ k[5]);
        w[3] = w[0]; w[0] = ZZ_ROL(a, 9); w[1] = ZZ_ROL(b, 27); w[2] = ZZ_ROL(c, 29);
    }
    zz_zurueck(w, s);
}

/* ---- Serpent: die S-Boxen als Summe von Produkten der vier Eingangsbits (algebraische Normalform, aus den Tabellen der Verfasser gerechnet) */
IMMER void zz_serpent_s(int nr, z4 w[4]) {
    z4 a = w[0], b = w[1], c = w[2], d = w[3];
    switch (nr) {
    case 0: { z4 p3 = a & b; z4 p5 = a & c; z4 p6 = b & c; z4 p9 = a & d; z4 p10 = b & d; z4 p7 = p3 & c; z4 p13 = p5 & d; z4 p14 = p6 & d; w[0] = ~(a ^ p3 ^ c ^ p5 ^ p6 ^ p7 ^ d ^ p13 ^ p14); w[1] = ~(a ^ p5 ^ p6 ^ p7 ^ p10 ^ p13 ^ p14); w[2] = b ^ p3 ^ p5 ^ p7 ^ d ^ p10 ^ p14; w[3] = a ^ b ^ c ^ d ^ p9; break; }
    case 1: { z4 p3 = a & b; z4 p5 = a & c; z4 p6 = b & c; z4 p9 = a & d; z4 p10 = b & d; z4 p12 = c & d; z4 p11 = p3 & d; z4 p13 = p5 & d; z4 p14 = p6 & d; w[0] = ~(a ^ b ^ p6 ^ p9 ^ p12 ^ p13 ^ p14); w[1] = ~(a ^ p3 ^ c ^ p5 ^ d ^ p10 ^ p11 ^ p13 ^ p14); w[2] = ~(b ^ p3 ^ c ^ d); w[3] = ~(b ^ p5 ^ d ^ p9 ^ p11 ^ p13 ^ p14); break; }
    case 2: { z4 p3 = a & b; z4 p5 = a & c; z4 p6 = b & c; z4 p9 = a & d; z4 p10 = b & d; z4 p12 = c & d; z4 p7 = p3 & c; z4 p11 = p3 & d; z4 p13 = p5 & d; w[0] = b ^ c ^ p5 ^ d; w[1] = a ^ b ^ c ^ p6 ^ p7 ^ p9 ^ p11 ^ p12 ^ p13; w[2] = a ^ b ^ p6 ^ d ^ p10 ^ p11 ^ p12 ^ p13; w[3] = ~(a ^ b ^ c ^ p7 ^ p10); break; }
    case 3: { z4 p3 = a & b; z4 p5 = a & c; z4 p6 = b & c; z4 p9 = a & d; z4 p10 = b & d; z4 p12 = c & d; z4 p7 = p3 & c; z4 p11 = p3 & d; z4 p13 = p5 & d; z4 p14 = p6 & d; w[0] = a ^ b ^ p6 ^ d ^ p9 ^ p12 ^ p13 ^ p14; w[1] = a ^ b ^ p5 ^ p9 ^ p11 ^ p12 ^ p13; w[2] = a ^ p3 ^ c ^ p7 ^ d ^ p10 ^ p11; w[3] = a ^ b ^ p3 ^ c ^ p5 ^ p7 ^ d ^ p12 ^ p13; break; }
    case 4: { z4 p3 = a & b; z4 p5 = a & c; z4 p6 = b & c; z4 p9 = a & d; z4 p10 = b & d; z4 p12 = c & d; z4 p7 = p3 & c; z4 p11 = p3 & d; z4 p13 = p5 & d; z4 p14 = p6 & d; w[0] = ~(b ^ p3 ^ c ^ d ^ p9 ^ p10); w[1] = a ^ p5 ^ p6 ^ d ^ p10 ^ p12 ^ p13 ^ p14; w[2] = a ^ p3 ^ c ^ p6 ^ p7 ^ p10 ^ p11 ^ p12 ^ p14; w[3] = a ^ b ^ c ^ p6 ^ p9 ^ p10 ^ p11; break; }
    case 5: { z4 p3 = a & b; z4 p5 = a & c; z4 p6 = b & c; z4 p9 = a & d; z4 p10 = b & d; z4 p12 = c & d; z4 p7 = p3 & c; z4 p11 = p3 & d; z4 p13 = p5 & d; z4 p14 = p6 & d; w[0] = ~(b ^ p3 ^ c ^ d ^ p9 ^ p10); w[1] = ~(a ^ p3 ^ c ^ d ^ p10 ^ p11 ^ p12); w[2] = ~(b ^ p5 ^ d ^ p11 ^ p12 ^ p13 ^ p14); w[3] = ~(a ^ b ^ c ^ p7 ^ d ^ p9 ^ p13); break; }
    case 6: { z4 p3 = a & b; z4 p5 = a & c; z4 p6 = b & c; z4 p9 = a & d; z4 p10 = b & d; z4 p12 = c & d; z4 p7 = p3 & c; z4 p11 = p3 & d; z4 p14 = p6 & d; w[0] = ~(a ^ b ^ c ^ p5 ^ p6 ^ p7 ^ d ^ p11 ^ p14); w[1] = ~(b ^ c ^ p9); w[2] = ~(a ^ p3 ^ c ^ p6 ^ p7 ^ p10 ^ p11 ^ p12 ^ p14); w[3] = b ^ p3 ^ c ^ p5 ^ p7 ^ d ^ p12 ^ p14; break; }
    case 7: { z4 p3 = a & b; z4 p5 = a & c; z4 p6 = b & c; z4 p9 = a & d; z4 p10 = b & d; z4 p12 = c & d; z4 p7 = p3 & c; z4 p11 = p3 & d; z4 p13 = p5 & d; z4 p14 = p6 & d; w[0] = ~(p3 ^ c ^ p9 ^ p10 ^ p12 ^ p13 ^ p14); w[1] = b ^ p3 ^ c ^ p5 ^ p6 ^ d ^ p9 ^ p11 ^ p13; w[2] = a ^ b ^ c ^ p7 ^ d ^ p9 ^ p10 ^ p11 ^ p14; w[3] = a ^ b ^ c ^ p5 ^ p7 ^ p9; break; }
    }
}
static void zz_serpent_schluessel(const u8 *key, u32 rk[33][4]) {
    u32 w[140];
    __builtin_memcpy(w, key, 32);
    for (int i = 0; i < 132; i++) { u32 x = w[i] ^ w[i + 3] ^ w[i + 5] ^ w[i + 7] ^ 0x9e3779b9u ^ (u32)i; w[i + 8] = ZZ_ROL(x, 11); }
    for (int i = 0; i < 33; i++) {
        z4 v[4];
        for (int k = 0; k < 4; k++) { u32 x = w[8 + 4 * i + k]; v[k] = (z4){x, x, x, x}; }
        zz_serpent_s((3 - i) & 7, v);
        for (int k = 0; k < 4; k++) rk[i][k] = v[k][0];
    }
}
IMMER void zz_serpent_l(z4 w[4]) {
    z4 a = ZZ_ROL(w[0], 13), c = ZZ_ROL(w[2], 3), b = w[1] ^ a ^ c, d = w[3] ^ c ^ (a << 3);
    b = ZZ_ROL(b, 1); d = ZZ_ROL(d, 7); a ^= b ^ d; c ^= d ^ (b << 7);
    w[0] = ZZ_ROL(a, 5); w[1] = b; w[2] = ZZ_ROL(c, 22); w[3] = d;
}
static void zz_serpent_vier(const u32 rk[33][4], const u8 *anfang, u64 nr, u32 s[4][4]) {
    z4 w[4];
    zz_zaehler(anfang, nr, w);
#define ZZ_R(n) for (int i = 0; i < 4; i++) w[i] ^= rk[r + n][i]; zz_serpent_s(n, w); if (r + n < 31) zz_serpent_l(w)
    for (int r = 0; r < 32; r += 8) { ZZ_R(0); ZZ_R(1); ZZ_R(2); ZZ_R(3); ZZ_R(4); ZZ_R(5); ZZ_R(6); ZZ_R(7); }
#undef ZZ_R
    for (int i = 0; i < 4; i++) w[i] ^= rk[32][i];
    zz_zurueck(w, s);
}

/* ---- Twofish: vier Tabellen, die vom Schlüssel abhängen */
typedef struct { u32 k[40], s[4][256]; } ZzTwo;
static u32 zz_two_h(int i, u8 x, const u8 l[4][4]) {             /* ein Byte durch q0/q1 und die Schlüsselbytes, dann Spalte i der Matrix */
    static const u8 WEG[4][5] = {{1, 1, 0, 0, 1}, {0, 1, 1, 0, 0}, {0, 0, 0, 1, 1}, {1, 0, 1, 1, 0}};
    for (int k = 0; k < 4; k++) x = zz_q[WEG[i][k]][x] ^ l[3 - k][i];
    return zz_mds[i][zz_q[WEG[i][4]][x]];
}
static void zz_two_schluessel(const u8 *key, ZzTwo *K) {
    static const u8 RS[4][8] = {{0x01, 0xa4, 0x55, 0x87, 0x5a, 0x58, 0xdb, 0x9e}, {0xa4, 0x56, 0x82, 0xf3, 0x1e, 0xc6, 0x68, 0xe5}, {0x02, 0xa1, 0xfc, 0xc1, 0x47, 0xae, 0x3d, 0x19}, {0xa4, 0x55, 0x87, 0x5a, 0x58, 0xdb, 0x9e, 0x03}};
    u8 me[4][4], mo[4][4], s[4][4];
    for (int i = 0; i < 4; i++) {
        for (int j = 0; j < 4; j++) {
            u8 r = 0;
            me[i][j] = key[8 * i + j]; mo[i][j] = key[8 * i + 4 + j];
            for (int k = 0; k < 8; k++) r ^= z_mal(key[8 * i + k], RS[j][k], 0x14d);
            s[3 - i][j] = r;
        }
    }
    for (int i = 0; i < 20; i++) {
        u32 a = 0, b = 0;
        for (int j = 0; j < 4; j++) { a ^= zz_two_h(j, (u8)(2 * i), (const u8(*)[4])me); b ^= zz_two_h(j, (u8)(2 * i + 1), (const u8(*)[4])mo); }
        b = ZZ_ROL(b, 8); a += b; K->k[2 * i] = a; a += b; K->k[2 * i + 1] = ZZ_ROL(a, 9);
    }
    for (int i = 0; i < 4; i++) for (int x = 0; x < 256; x++) K->s[i][x] = zz_two_h(i, (u8)x, (const u8(*)[4])s);
    for (volatile u8 *v = (volatile u8 *)s, *e = v + sizeof s; v < e; v++) *v = 0;
}
static void zz_two_vier(const ZzTwo *K, const u8 *anfang, u64 nr, u32 s[4][4]) {
    const u32 *k = K->k; u32 w[4][4];
    Z_4 { u64 v[2] = {z_le(anfang), __builtin_bswap64(nr + (u64)j)}; __builtin_memcpy(w[j], v, 16); for (int i = 0; i < 4; i++) w[j][i] ^= k[i]; }
#define ZZ_F(a, b, c, d, r)                                                                                                           \
    Z_4 {                                                                                                                             \
        u32 x = w[j][a], y = w[j][b], t0 = K->s[0][x & 255] ^ K->s[1][x >> 8 & 255] ^ K->s[2][x >> 16 & 255] ^ K->s[3][x >> 24],       \
            t1 = K->s[0][y >> 24] ^ K->s[1][y & 255] ^ K->s[2][y >> 8 & 255] ^ K->s[3][y >> 16 & 255];                                 \
        t0 += t1; x = w[j][c] ^ (t0 + k[8 + 2 * (r)]); w[j][c] = ZZ_ROL(x, 31); y = w[j][d]; w[j][d] = ZZ_ROL(y, 1) ^ (t0 + t1 + k[9 + 2 * (r)]); \
    }
    for (int r = 0; r < 16; r += 2) { ZZ_F(0, 1, 2, 3, r) ZZ_F(2, 3, 0, 1, r + 1) }
#undef ZZ_F
    Z_4 for (int i = 0; i < 4; i++) s[j][i] = w[j][(i + 2) & 3] ^ k[4 + i];
}

/* Alle fünf Schlüsselströme auf data[von … bis) legen, wie zusatz() in zusatz.h. mat: ZUSATZ2_LAENGE Byte; von: ein Vielfaches von 32. */
#define ZZ_STROM(aufruf)                                                                                                              \
    for (size_t i = 0; i < m; i += 64) {                                                                                               \
        u64 nr = zaehler + (ab + i) / 16; __typeof__(strom) *s = &strom;                                                               \
        aufruf;                                                                                                                        \
        if (m - i >= 64) for (int q = 0; q < 8; q++) z_mit(d + i + 8 * q, s->q[q]); else for (size_t q = 0; q < m - i; q++) d[i + q] ^= s->b[q];   \
    }
static void zusatz2(const u8 *mat, u64 zaehler, u8 *data, size_t von, size_t bis) {
    struct { u64 cam[34]; u32 seed[32], lea[32][6], serpent[33][4]; ZzTwo two; } K;
    union { u64 q[8]; u64 z[4][2]; u32 w[4][4]; u8 b[64]; } strom;
    zz_cam_schluessel(mat, K.cam); zz_seed_schluessel(mat + 40, K.seed); zz_lea_schluessel(mat + 64, K.lea); zz_serpent_schluessel(mat + 104, K.serpent); zz_two_schluessel(mat + 144, &K.two);
    for (size_t ab = von; ab < bis; ab += 4096) {
        u8 *d = data + ab;
        size_t m = bis - ab < 4096 ? bis - ab : 4096;
        ZZ_STROM(zz_cam_vier(K.cam, z_le(mat + 32), nr, s->z))
        ZZ_STROM(zz_seed_vier(K.seed, mat + 56, nr, s->w))
        ZZ_STROM(zz_lea_vier((const u32(*)[6])K.lea, mat + 96, nr, s->w))
        ZZ_STROM(zz_serpent_vier((const u32(*)[4])K.serpent, mat + 136, nr, s->w))
        ZZ_STROM(zz_two_vier(&K.two, mat + 176, nr, s->w))
    }
    for (volatile u8 *v = (volatile u8 *)&K, *e = v + sizeof K; v < e; v++) *v = 0;
    for (volatile u8 *v = (volatile u8 *)&strom, *e = v + sizeof strom; v < e; v++) *v = 0;
}
