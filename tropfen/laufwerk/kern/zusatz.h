/* Zusatz-Schichten über S3 (3.9.7): vier Blockchiffren aus vier Ländern, jede mit eigenem Schlüssel, im Zählermodus.

     Kalyna-256/512   Ukraine     DSTU 7624:2014                  Block 256 Bit, Schlüssel 512 Bit, 18 Runden
     Kuznyechik       Russland    GOST R 34.12-2015, RFC 7801     Block 128 Bit, Schlüssel 256 Bit,  9 Runden
     SM4              China       GB/T 32907-2016                 Block 128 Bit, Schlüssel 128 Bit, 32 Runden
     ARIA-256         Südkorea    KS X 1213, RFC 5794             Block 128 Bit, Schlüssel 256 Bit, 16 Runden

   Dasselbe in Python: core/zusatz.py; tests/test_zusatz397.py prüft die amtlichen Testwerte und vergleicht beide. Diese Datei steckt in
   zwei Programmen: discord/wasm/tcore.c (Browser, Discord) und lwkern.c (Windows, Linux). Sie braucht von dort u8, u32, u64, size_t und
   IMMER und läuft nur auf Geräten mit Little-Endian (x86, ARM, WebAssembly).
   Als Zahlen stehen hier nur die S-Boxen der Normen; die großen Tabellen rechnet zusatz_tabellen() daraus. Tabellen heißt aber auch: Ein
   anderes Programm auf demselben Gerät könnte aus Zugriffszeiten etwas über diese vier Schlüssel lernen. S1, S2 und S3 darunter
   betrifft das nicht – sie haben eigene Schlüssel. */

enum { ZUSATZ_LAENGE = 192 };      /* Kalyna 64 + 24, Kuznyechik 32 + 8, SM4 16 + 8, ARIA 32 + 8: Schlüssel, dann Anfang des Zählers */

static const u8 Z_KAL_S[4][256] = {
    {168, 67, 95, 6, 107, 117, 108, 89, 113, 223, 135, 149, 23, 240, 216, 9, 109, 243, 29, 203, 201, 77, 44, 175, 121, 224, 151, 253, 111, 75, 69, 57,
     62, 221, 163, 79, 180, 182, 154, 14, 31, 191, 21, 225, 73, 210, 147, 198, 146, 114, 158, 97, 209, 99, 250, 238, 244, 25, 213, 173, 88, 164, 187, 161,
     220, 242, 131, 55, 66, 228, 122, 50, 156, 204, 171, 74, 143, 110, 4, 39, 46, 231, 226, 90, 150, 22, 35, 43, 194, 101, 102, 15, 188, 169, 71, 65,
     52, 72, 252, 183, 106, 136, 165, 83, 134, 249, 91, 219, 56, 123, 195, 30, 34, 51, 36, 40, 54, 199, 178, 59, 142, 119, 186, 245, 20, 159, 8, 85,
     155, 76, 254, 96, 92, 218, 24, 70, 205, 125, 33, 176, 63, 27, 137, 255, 235, 132, 105, 58, 157, 215, 211, 112, 103, 64, 181, 222, 93, 48, 145, 177,
     120, 17, 1, 229, 0, 104, 152, 160, 197, 2, 166, 116, 45, 11, 162, 118, 179, 190, 206, 189, 174, 233, 138, 49, 28, 236, 241, 153, 148, 170, 246, 38,
     47, 239, 232, 140, 53, 3, 212, 127, 251, 5, 193, 94, 144, 32, 61, 130, 247, 234, 10, 13, 126, 248, 80, 26, 196, 7, 87, 184, 60, 98, 227, 200,
     172, 82, 100, 16, 208, 217, 19, 12, 18, 41, 81, 185, 207, 214, 115, 141, 129, 84, 192, 237, 78, 68, 167, 42, 133, 37, 230, 202, 124, 139, 86, 128},
    {206, 187, 235, 146, 234, 203, 19, 193, 233, 58, 214, 178, 210, 144, 23, 248, 66, 21, 86, 180, 101, 28, 136, 67, 197, 92, 54, 186, 245, 87, 103, 141,
     49, 246, 100, 88, 158, 244, 34, 170, 117, 15, 2, 177, 223, 109, 115, 77, 124, 38, 46, 247, 8, 93, 68, 62, 159, 20, 200, 174, 84, 16, 216, 188,
     26, 107, 105, 243, 189, 51, 171, 250, 209, 155, 104, 78, 22, 149, 145, 238, 76, 99, 142, 91, 204, 60, 25, 161, 129, 73, 123, 217, 111, 55, 96, 202,
     231, 43, 72, 253, 150, 69, 252, 65, 18, 13, 121, 229, 137, 140, 227, 32, 48, 220, 183, 108, 74, 181, 63, 151, 212, 98, 45, 6, 164, 165, 131, 95,
     42, 218, 201, 0, 126, 162, 85, 191, 17, 213, 156, 207, 14, 10, 61, 81, 125, 147, 27, 254, 196, 71, 9, 134, 11, 143, 157, 106, 7, 185, 176, 152,
     24, 50, 113, 75, 239, 59, 112, 160, 228, 64, 255, 195, 169, 230, 120, 249, 139, 70, 128, 30, 56, 225, 184, 168, 224, 12, 35, 118, 29, 37, 36, 5,
     241, 110, 148, 40, 154, 132, 232, 163, 79, 119, 211, 133, 226, 82, 242, 130, 80, 122, 47, 116, 83, 179, 97, 175, 57, 53, 222, 205, 31, 153, 172, 173,
     114, 44, 221, 208, 135, 190, 94, 166, 236, 4, 198, 3, 52, 251, 219, 89, 182, 194, 1, 240, 90, 237, 167, 102, 33, 127, 138, 39, 199, 192, 41, 215},
    {147, 217, 154, 181, 152, 34, 69, 252, 186, 106, 223, 2, 159, 220, 81, 89, 74, 23, 43, 194, 148, 244, 187, 163, 98, 228, 113, 212, 205, 112, 22, 225,
     73, 60, 192, 216, 92, 155, 173, 133, 83, 161, 122, 200, 45, 224, 209, 114, 166, 44, 196, 227, 118, 120, 183, 180, 9, 59, 14, 65, 76, 222, 178, 144,
     37, 165, 215, 3, 17, 0, 195, 46, 146, 239, 78, 18, 157, 125, 203, 53, 16, 213, 79, 158, 77, 169, 85, 198, 208, 123, 24, 151, 211, 54, 230, 72,
     86, 129, 143, 119, 204, 156, 185, 226, 172, 184, 47, 21, 164, 124, 218, 56, 30, 11, 5, 214, 20, 110, 108, 126, 102, 253, 177, 229, 96, 175, 94, 51,
     135, 201, 240, 93, 109, 63, 136, 141, 199, 247, 29, 233, 236, 237, 128, 41, 39, 207, 153, 168, 80, 15, 55, 36, 40, 48, 149, 210, 62, 91, 64, 131,
     179, 105, 87, 31, 7, 28, 138, 188, 32, 235, 206, 142, 171, 238, 49, 162, 115, 249, 202, 58, 26, 251, 13, 193, 254, 250, 242, 111, 189, 150, 221, 67,
     82, 182, 8, 243, 174, 190, 25, 137, 50, 38, 176, 234, 75, 100, 132, 130, 107, 245, 121, 191, 1, 95, 117, 99, 27, 35, 61, 104, 42, 101, 232, 145,
     246, 255, 19, 88, 241, 71, 10, 127, 197, 167, 231, 97, 90, 6, 70, 68, 66, 4, 160, 219, 57, 134, 84, 170, 140, 52, 33, 139, 248, 12, 116, 103},
    {104, 141, 202, 77, 115, 75, 78, 42, 212, 82, 38, 179, 84, 30, 25, 31, 34, 3, 70, 61, 45, 74, 83, 131, 19, 138, 183, 213, 37, 121, 245, 189,
     88, 47, 13, 2, 237, 81, 158, 17, 242, 62, 85, 94, 209, 22, 60, 102, 112, 93, 243, 69, 64, 204, 232, 148, 86, 8, 206, 26, 58, 210, 225, 223,
     181, 56, 110, 14, 229, 244, 249, 134, 233, 79, 214, 133, 35, 207, 50, 153, 49, 20, 174, 238, 200, 72, 211, 48, 161, 146, 65, 177, 24, 196, 44, 113,
     114, 68, 21, 253, 55, 190, 95, 170, 155, 136, 216, 171, 137, 156, 250, 96, 234, 188, 98, 12, 36, 166, 168, 236, 103, 32, 219, 124, 40, 221, 172, 91,
     52, 126, 16, 241, 123, 143, 99, 160, 5, 154, 67, 119, 33, 191, 39, 9, 195, 159, 182, 215, 41, 194, 235, 192, 164, 139, 140, 29, 251, 255, 193, 178,
     151, 46, 248, 101, 246, 117, 7, 4, 73, 51, 228, 217, 185, 208, 66, 199, 108, 144, 0, 142, 111, 80, 1, 197, 218, 71, 63, 205, 105, 162, 226, 122,
     167, 198, 147, 15, 10, 6, 230, 43, 150, 163, 28, 175, 106, 18, 132, 57, 231, 176, 130, 247, 254, 157, 135, 92, 129, 53, 222, 180, 165, 252, 128, 239,
     203, 187, 107, 118, 186, 90, 125, 120, 11, 149, 227, 173, 116, 152, 59, 54, 100, 109, 220, 240, 89, 169, 76, 23, 127, 145, 184, 201, 87, 27, 224, 97}};
static const u8 Z_KUZ_S[256] = {
     252, 238, 221, 17, 207, 110, 49, 22, 251, 196, 250, 218, 35, 197, 4, 77, 233, 119, 240, 219, 147, 46, 153, 186, 23, 54, 241, 187, 20, 205, 95, 193,
     249, 24, 101, 90, 226, 92, 239, 33, 129, 28, 60, 66, 139, 1, 142, 79, 5, 132, 2, 174, 227, 106, 143, 160, 6, 11, 237, 152, 127, 212, 211, 31,
     235, 52, 44, 81, 234, 200, 72, 171, 242, 42, 104, 162, 253, 58, 206, 204, 181, 112, 14, 86, 8, 12, 118, 18, 191, 114, 19, 71, 156, 183, 93, 135,
     21, 161, 150, 41, 16, 123, 154, 199, 243, 145, 120, 111, 157, 158, 178, 177, 50, 117, 25, 61, 255, 53, 138, 126, 109, 84, 198, 128, 195, 189, 13, 87,
     223, 245, 36, 169, 62, 168, 67, 201, 215, 121, 214, 246, 124, 34, 185, 3, 224, 15, 236, 222, 122, 148, 176, 188, 220, 232, 40, 80, 78, 51, 10, 74,
     167, 151, 96, 115, 30, 0, 98, 68, 26, 184, 56, 130, 100, 159, 38, 65, 173, 69, 70, 146, 39, 94, 85, 47, 140, 163, 165, 125, 105, 213, 149, 59,
     7, 88, 179, 64, 134, 172, 29, 247, 48, 55, 107, 228, 136, 217, 231, 137, 225, 27, 131, 73, 76, 63, 248, 254, 141, 83, 170, 144, 202, 216, 133, 97,
     32, 113, 103, 164, 45, 43, 9, 91, 203, 155, 37, 208, 190, 229, 108, 82, 89, 166, 116, 210, 230, 244, 180, 192, 209, 102, 175, 194, 57, 75, 99, 182};
static const u8 Z_SM4_S[256] = {
     214, 144, 233, 254, 204, 225, 61, 183, 22, 182, 20, 194, 40, 251, 44, 5, 43, 103, 154, 118, 42, 190, 4, 195, 170, 68, 19, 38, 73, 134, 6, 153,
     156, 66, 80, 244, 145, 239, 152, 122, 51, 84, 11, 67, 237, 207, 172, 98, 228, 179, 28, 169, 201, 8, 232, 149, 128, 223, 148, 250, 117, 143, 63, 166,
     71, 7, 167, 252, 243, 115, 23, 186, 131, 89, 60, 25, 230, 133, 79, 168, 104, 107, 129, 178, 113, 100, 218, 139, 248, 235, 15, 75, 112, 86, 157, 53,
     30, 36, 14, 94, 99, 88, 209, 162, 37, 34, 124, 59, 1, 33, 120, 135, 212, 0, 70, 87, 159, 211, 39, 82, 76, 54, 2, 231, 160, 196, 200, 158,
     234, 191, 138, 210, 64, 199, 56, 181, 163, 247, 242, 206, 249, 97, 21, 161, 224, 174, 93, 164, 155, 52, 26, 85, 173, 147, 50, 48, 245, 140, 177, 227,
     29, 246, 226, 46, 130, 102, 202, 96, 192, 41, 35, 171, 13, 83, 78, 111, 213, 219, 55, 69, 222, 253, 142, 47, 3, 255, 106, 114, 109, 108, 91, 81,
     141, 27, 175, 146, 187, 221, 188, 127, 17, 217, 92, 65, 31, 16, 90, 216, 10, 193, 49, 136, 165, 205, 123, 189, 45, 116, 208, 18, 184, 229, 180, 176,
     137, 105, 151, 74, 12, 150, 119, 126, 101, 185, 241, 9, 197, 110, 198, 132, 24, 240, 125, 236, 58, 220, 77, 32, 121, 238, 95, 62, 215, 203, 57, 72};
static const u8 Z_ARI_S1[256] = {
     99, 124, 119, 123, 242, 107, 111, 197, 48, 1, 103, 43, 254, 215, 171, 118, 202, 130, 201, 125, 250, 89, 71, 240, 173, 212, 162, 175, 156, 164, 114, 192,
     183, 253, 147, 38, 54, 63, 247, 204, 52, 165, 229, 241, 113, 216, 49, 21, 4, 199, 35, 195, 24, 150, 5, 154, 7, 18, 128, 226, 235, 39, 178, 117,
     9, 131, 44, 26, 27, 110, 90, 160, 82, 59, 214, 179, 41, 227, 47, 132, 83, 209, 0, 237, 32, 252, 177, 91, 106, 203, 190, 57, 74, 76, 88, 207,
     208, 239, 170, 251, 67, 77, 51, 133, 69, 249, 2, 127, 80, 60, 159, 168, 81, 163, 64, 143, 146, 157, 56, 245, 188, 182, 218, 33, 16, 255, 243, 210,
     205, 12, 19, 236, 95, 151, 68, 23, 196, 167, 126, 61, 100, 93, 25, 115, 96, 129, 79, 220, 34, 42, 144, 136, 70, 238, 184, 20, 222, 94, 11, 219,
     224, 50, 58, 10, 73, 6, 36, 92, 194, 211, 172, 98, 145, 149, 228, 121, 231, 200, 55, 109, 141, 213, 78, 169, 108, 86, 244, 234, 101, 122, 174, 8,
     186, 120, 37, 46, 28, 166, 180, 198, 232, 221, 116, 31, 75, 189, 139, 138, 112, 62, 181, 102, 72, 3, 246, 14, 97, 53, 87, 185, 134, 193, 29, 158,
     225, 248, 152, 17, 105, 217, 142, 148, 155, 30, 135, 233, 206, 85, 40, 223, 140, 161, 137, 13, 191, 230, 66, 104, 65, 153, 45, 15, 176, 84, 187, 22};
static const u8 Z_ARI_S2[256] = {
     226, 78, 84, 252, 148, 194, 74, 204, 98, 13, 106, 70, 60, 77, 139, 209, 94, 250, 100, 203, 180, 151, 190, 43, 188, 119, 46, 3, 211, 25, 89, 193,
     29, 6, 65, 107, 85, 240, 153, 105, 234, 156, 24, 174, 99, 223, 231, 187, 0, 115, 102, 251, 150, 76, 133, 228, 58, 9, 69, 170, 15, 238, 16, 235,
     45, 127, 244, 41, 172, 207, 173, 145, 141, 120, 200, 149, 249, 47, 206, 205, 8, 122, 136, 56, 92, 131, 42, 40, 71, 219, 184, 199, 147, 164, 18, 83,
     255, 135, 14, 49, 54, 33, 88, 72, 1, 142, 55, 116, 50, 202, 233, 177, 183, 171, 12, 215, 196, 86, 66, 38, 7, 152, 96, 217, 182, 185, 17, 64,
     236, 32, 140, 189, 160, 201, 132, 4, 73, 35, 241, 79, 80, 31, 19, 220, 216, 192, 158, 87, 227, 195, 123, 101, 59, 2, 143, 62, 232, 37, 146, 229,
     21, 221, 253, 23, 169, 191, 212, 154, 126, 197, 57, 103, 254, 118, 157, 67, 167, 225, 208, 245, 104, 242, 27, 52, 112, 5, 163, 138, 213, 121, 134, 168,
     48, 198, 81, 75, 30, 166, 39, 246, 53, 210, 110, 36, 22, 130, 95, 218, 230, 117, 162, 239, 44, 178, 28, 159, 93, 111, 128, 10, 114, 68, 155, 108,
     144, 11, 91, 51, 125, 90, 82, 243, 97, 161, 247, 176, 214, 63, 124, 109, 237, 20, 224, 165, 61, 34, 179, 248, 137, 222, 113, 26, 175, 186, 181, 129};

typedef u64 z16 __attribute__((vector_size(16)));               /* 16 Byte auf einmal, wo der Prozessor das kann */
static u64 z_kal[8][256];
static z16 z_kuz[16][256];
static u32 z_sm4[4][256], z_ari[4][256];
static u8 z_x1[256], z_x2[256];                                  /* ARIA: Umkehrung von S1 und S2 */

#define Z_ROL(x, n) (((x) << (n)) | ((x) >> (32 - (n))))
#define Z_B(w, r) ((u8)((w) >> (8 * (r))))                       /* Byte r, 0 = unterstes */
IMMER u64 z_le(const u8 *p) { u64 v; __builtin_memcpy(&v, p, 8); return v; }
IMMER u32 z_be(const u8 *p) { u32 v; __builtin_memcpy(&v, p, 4); return __builtin_bswap32(v); }
IMMER void z_mit(u8 *p, u64 v) { v ^= z_le(p); __builtin_memcpy(p, &v, 8); }

static u8 z_mal(u32 a, u32 b, u32 poly) {                        /* malnehmen im Körper GF(2^8) */
    u32 r = 0;
    for (; b; b >>= 1) { if (b & 1) r ^= a; a <<= 1; if (a & 256) a ^= poly; }
    return (u8)r;
}

static void z_kuz_l(u8 *m) {                                     /* L von Kuznyechik: 16-mal das Schieberegister R */
    static const u8 F[16] = {148, 32, 133, 16, 194, 192, 1, 251, 1, 192, 194, 16, 133, 32, 148, 1};
    for (int k = 0; k < 16; k++) {
        u8 x = 0;
        for (int i = 0; i < 16; i++) x ^= z_mal(m[i], F[i], 0x1c3);
        for (int i = 15; i; i--) m[i] = m[i - 1];
        m[0] = x;
    }
}

/* Alle Tabellen rechnen: einmal vor dem ersten zusatz(), nicht aus zwei Fäden zugleich. */
static void zusatz_tabellen(void) {
    static const u8 MDS[8] = {1, 1, 5, 1, 8, 6, 7, 4};
    for (int x = 0; x < 256; x++) {
        for (int r = 0; r < 8; r++) {                            /* Kalyna: S-Box der Zeile r, dann Spalte r der Matrix */
            u64 v = 0;
            for (int i = 0; i < 8; i++) v |= (u64)z_mal(Z_KAL_S[r & 3][x], MDS[(r - i) & 7], 0x11d) << (8 * i);
            z_kal[r][x] = v;
        }
        for (int i = 0; i < 16; i++) {                           /* Kuznyechik: S-Box, dann L */
            u8 m[16] = {0};
            m[i] = Z_KUZ_S[x]; z_kuz_l(m);
            __builtin_memcpy(&z_kuz[i][x], m, 16);
        }
        u32 b = Z_SM4_S[x], t = b ^ Z_ROL(b, 2) ^ Z_ROL(b, 10) ^ Z_ROL(b, 18) ^ Z_ROL(b, 24);
        z_sm4[3][x] = t; z_sm4[2][x] = Z_ROL(t, 8); z_sm4[1][x] = Z_ROL(t, 16); z_sm4[0][x] = Z_ROL(t, 24);
        z_x1[Z_ARI_S1[x]] = (u8)x; z_x2[Z_ARI_S2[x]] = (u8)x;
    }
    for (int x = 0; x < 256; x++) {
        z_ari[0][x] = Z_ARI_S1[x] * 0x00010101u; z_ari[1][x] = Z_ARI_S2[x] * 0x01000101u;
        z_ari[2][x] = z_x1[x] * 0x01010001u; z_ari[3][x] = z_x2[x] * 0x01010100u;
    }
}

/* ---- Kalyna: vier Wörter, unterstes Byte zuerst. Runde = S-Boxen, Zeilen verschieben, Matrix */
#define Z_KAL_W(s, c)                                                                                                             \
    (z_kal[0][Z_B(s[c], 0)] ^ z_kal[1][Z_B(s[c], 1)] ^ z_kal[2][Z_B(s[(c + 3) & 3], 2)] ^ z_kal[3][Z_B(s[(c + 3) & 3], 3)] ^          \
     z_kal[4][Z_B(s[(c + 2) & 3], 4)] ^ z_kal[5][Z_B(s[(c + 2) & 3], 5)] ^ z_kal[6][Z_B(s[(c + 1) & 3], 6)] ^ z_kal[7][Z_B(s[(c + 1) & 3], 7)])
IMMER void z_kal_runde(u64 *s) {
    u64 a = Z_KAL_W(s, 0), b = Z_KAL_W(s, 1), c = Z_KAL_W(s, 2), d = Z_KAL_W(s, 3);
    s[0] = a; s[1] = b; s[2] = c; s[3] = d;
}
IMMER void z_kal_plus(u64 *s, const u64 *k) { for (int i = 0; i < 4; i++) s[i] += k[i]; }
IMMER void z_kal_oder(u64 *s, const u64 *k) { for (int i = 0; i < 4; i++) s[i] ^= k[i]; }

static void z_kal_schluessel(const u8 *key, u64 rk[19][4]) {
    u64 k[8], kt[4] = {4 + 8 + 1, 0, 0, 0}, tmv = 0x0001000100010001ULL;
    for (int i = 0; i < 8; i++) k[i] = z_le(key + 8 * i);
    z_kal_plus(kt, k); z_kal_runde(kt); z_kal_oder(kt, k + 4); z_kal_runde(kt); z_kal_plus(kt, k); z_kal_runde(kt);
    for (int r = 0; r <= 18; r += 2, tmv <<= 1) {                /* gerade Rundenschlüssel: abwechselnd aus der ersten und der zweiten Hälfte */
        u64 t[4], *s = rk[r];
        int zweite = r >> 1 & 1;
        for (int i = 0; i < 4; i++) { t[i] = kt[i] + tmv; s[i] = k[4 * zweite + i] + t[i]; }
        z_kal_runde(s); z_kal_oder(s, t); z_kal_runde(s); z_kal_plus(s, t);
        if (zweite) { u64 e = k[0]; for (int i = 0; i < 7; i++) k[i] = k[i + 1]; k[7] = e; }
    }
    for (int r = 1; r < 18; r += 2)                              /* ungerade: der davor, um 11 Byte gedreht */
        for (int i = 0; i < 32; i++) ((u8 *)rk[r])[i] = ((const u8 *)rk[r - 1])[(i + 11) & 31];
}

IMMER void z_kal_block(const u64 rk[19][4], u64 *s) {
    z_kal_plus(s, rk[0]);
    for (int r = 1; r < 18; r++) { z_kal_runde(s); z_kal_oder(s, rk[r]); }
    z_kal_runde(s); z_kal_plus(s, rk[18]);
}

/* ---- Kuznyechik: ein Wert aus 16 Byte, Byte 0 des Speichers = a15 der Norm */
IMMER z16 z_16(const u8 *p) { z16 v; __builtin_memcpy(&v, p, 16); return v; }
IMMER z16 z_kuz_runde(z16 s) {
    u64 x = s[0], y = s[1];
    z16 r = z_kuz[0][Z_B(x, 0)] ^ z_kuz[8][Z_B(y, 0)];
    for (int i = 1; i < 8; i++) r ^= z_kuz[i][Z_B(x, i)] ^ z_kuz[i + 8][Z_B(y, i)];
    return r;
}

static void z_kuz_schluessel(const u8 *key, z16 rk[10]) {
    z16 a = z_16(key), b = z_16(key + 16);
    rk[0] = a; rk[1] = b;
    for (int i = 1; i <= 32; i++) {                              /* 32 Feistel-Runden, nach je acht zwei neue Rundenschlüssel */
        u8 c[16] = {0};
        c[15] = (u8)i; z_kuz_l(c);
        z16 t = z_kuz_runde(a ^ z_16(c)) ^ b;
        b = a; a = t;
        if (!(i & 7)) { rk[i / 4] = a; rk[i / 4 + 1] = b; }
    }
}

IMMER z16 z_kuz_block(const z16 rk[10], z16 s) {
    for (int r = 0; r < 9; r++) s = z_kuz_runde(s ^ rk[r]);
    return s ^ rk[9];
}

/* ---- SM4: vier Wörter, oberstes Byte zuerst */
IMMER u32 z_sm4_t(u32 x) { return z_sm4[0][x >> 24] ^ z_sm4[1][x >> 16 & 255] ^ z_sm4[2][x >> 8 & 255] ^ z_sm4[3][x & 255]; }

static void z_sm4_schluessel(const u8 *key, u32 rk[32]) {
    static const u32 FK[4] = {0xa3b1bac6u, 0x56aa3350u, 0x677d9197u, 0xb27022dcu};
    u32 k[4];
    for (int i = 0; i < 4; i++) k[i] = z_be(key + 4 * i) ^ FK[i];
    for (int i = 0; i < 32; i++) {
        u32 x = k[1] ^ k[2] ^ k[3], b = 0;
        for (int j = 0; j < 4; j++) x ^= ((u32)(4 * i + j) * 7 & 255) << (24 - 8 * j);
        for (int j = 0; j < 4; j++) b |= (u32)Z_SM4_S[x >> (8 * j) & 255] << (8 * j);
        x = k[0] ^ b ^ Z_ROL(b, 13) ^ Z_ROL(b, 23);
        k[0] = k[1]; k[1] = k[2]; k[2] = k[3]; k[3] = rk[i] = x;
    }
}

IMMER void z_sm4_block(const u32 rk[32], u32 *s) {
    u32 a = s[0], b = s[1], c = s[2], d = s[3];
    for (int i = 0; i < 32; i += 4) {
        a ^= z_sm4_t(b ^ c ^ d ^ rk[i]); b ^= z_sm4_t(c ^ d ^ a ^ rk[i + 1]);
        c ^= z_sm4_t(d ^ a ^ b ^ rk[i + 2]); d ^= z_sm4_t(a ^ b ^ c ^ rk[i + 3]);
    }
    s[0] = d; s[1] = c; s[2] = b; s[3] = a;
}

/* ---- ARIA: vier Wörter, oberstes Byte zuerst. Die 16x16-Matrix A ist zerlegt: innerhalb jedes Wortes (steckt in den Tabellen),
        zwischen den Wörtern, Bytes tauschen, noch einmal zwischen den Wörtern. Gerade Runden nehmen die S-Boxen in der Reihenfolge
        X1 X2 S1 S2; mit denselben Tabellen kommt jedes Wort um 16 Bit gedreht heraus – das gleicht dort das Tauschen aus. */
IMMER u32 z_ari_halb(u32 x) { return (x << 8 & 0xff00ff00u) | (x >> 8 & 0x00ff00ffu); }
IMMER void z_ari_worte(u32 *s) { s[1] ^= s[2]; s[2] ^= s[3]; s[0] ^= s[1]; s[3] ^= s[1]; s[2] ^= s[0]; s[1] ^= s[2]; }
IMMER void z_ari_runde(u32 *s, const u32 *k, int gerade) {
    int g = gerade ? 2 : 0;
    for (int i = 0; i < 4; i++) {
        u32 x = s[i] ^ k[i];
        s[i] = z_ari[g][x >> 24] ^ z_ari[g + 1][x >> 16 & 255] ^ z_ari[2 - g][x >> 8 & 255] ^ z_ari[3 - g][x & 255];
    }
    z_ari_worte(s);
    if (gerade) { s[3] = z_ari_halb(s[3]); s[0] = Z_ROL(s[0], 16); s[1] = __builtin_bswap32(s[1]); }
    else { s[1] = z_ari_halb(s[1]); s[2] = Z_ROL(s[2], 16); s[3] = __builtin_bswap32(s[3]); }
    z_ari_worte(s);
}

static void z_ari_schluessel(const u8 *key, u32 rk[17][4]) {
    static const u32 CK[3][4] = {{0xdb92371du, 0x2126e970u, 0x03249775u, 0x04e8c90eu},          /* für 256 Bit: C3, C1, C2 */
                                 {0x517cc1b7u, 0x27220a94u, 0xfe13abe8u, 0xfa9a6ee0u}, {0x6db14accu, 0x9e21c820u, 0xff28b1d5u, 0xef5de2b0u}};
    static const u8 DREH[5] = {19, 31, 128 - 61, 128 - 31, 128 - 19};                            /* nach rechts */
    u32 w[4][4];
    for (int i = 0; i < 4; i++) { w[0][i] = z_be(key + 4 * i); w[1][i] = z_be(key + 16 + 4 * i); }
    for (int j = 1; j < 4; j++) {
        u32 t[4];
        for (int i = 0; i < 4; i++) t[i] = w[j - 1][i];
        z_ari_runde(t, CK[j - 1], j == 2);
        for (int i = 0; i < 4; i++) w[j][i] = t[i] ^ (j == 1 ? w[1][i] : w[j - 2][i]);
    }
    for (int r = 0; r < 17; r++) {
        const u32 *a = w[r & 3], *b = w[(r + 1) & 3];            /* a ^ (b nach rechts gedreht); jeder vierte dreht W0 */
        int d = DREH[r / 4], g = d / 32, n = d & 31;
        for (int i = 0; i < 4; i++) rk[r][i] = a[i] ^ (b[(i - g) & 3] >> n | b[(i - g - 1) & 3] << (32 - n));
    }
}

IMMER void z_ari_block(const u32 rk[17][4], u32 *s) {
    for (int r = 0; r < 15; r++) z_ari_runde(s, rk[r], r & 1);
    for (int i = 0; i < 4; i++) {
        u32 x = s[i] ^ rk[15][i];
        s[i] = ((u32)z_x1[x >> 24] << 24 | (u32)z_x2[x >> 16 & 255] << 16 | (u32)Z_ARI_S1[x >> 8 & 255] << 8 | Z_ARI_S2[x & 255]) ^ rk[16][i];
    }
}

/* Vier Blöcke im Gleichschritt: Bei SM4 und ARIA wartet jede Runde auf die vorige; nebeneinander hat der Prozessor in der Zeit etwas zu tun. */
#define Z_4 for (int j = 0; j < 4; j++)
IMMER void z_laden(u32 w[4][4], const u64 s[4][2]) { __builtin_memcpy(w, s, 64); Z_4 for (int i = 0; i < 4; i++) w[j][i] = __builtin_bswap32(w[j][i]); }
IMMER void z_ablegen(u64 s[4][2], u32 w[4][4]) { Z_4 for (int i = 0; i < 4; i++) w[j][i] = __builtin_bswap32(w[j][i]); __builtin_memcpy(s, w, 64); }
static void z_sm4_vier(const u32 *k, u64 s[4][2]) {
    u32 w[4][4];
    z_laden(w, s);
    for (int r = 0; r < 32; r += 4) {
        Z_4 w[j][0] ^= z_sm4_t(w[j][1] ^ w[j][2] ^ w[j][3] ^ k[r]);
        Z_4 w[j][1] ^= z_sm4_t(w[j][2] ^ w[j][3] ^ w[j][0] ^ k[r + 1]);
        Z_4 w[j][2] ^= z_sm4_t(w[j][3] ^ w[j][0] ^ w[j][1] ^ k[r + 2]);
        Z_4 w[j][3] ^= z_sm4_t(w[j][0] ^ w[j][1] ^ w[j][2] ^ k[r + 3]);
    }
    Z_4 { u32 x = w[j][0]; w[j][0] = w[j][3]; w[j][3] = x; x = w[j][1]; w[j][1] = w[j][2]; w[j][2] = x; }
    z_ablegen(s, w);
}
static void z_ari_vier(const u32 k[17][4], u64 s[4][2]) {
    u32 w[4][4];
    z_laden(w, s);
    for (int r = 0; r < 15; r++) Z_4 z_ari_runde(w[j], k[r], r & 1);
    Z_4 for (int i = 0; i < 4; i++) {
        u32 x = w[j][i] ^ k[15][i];
        w[j][i] = ((u32)z_x1[x >> 24] << 24 | (u32)z_x2[x >> 16 & 255] << 16 | (u32)Z_ARI_S1[x >> 8 & 255] << 8 | Z_ARI_S2[x & 255]) ^ k[16][i];
    }
    z_ablegen(s, w);
}

/* Alle vier Schlüsselströme auf data legen (Verschlüsseln und Entschlüsseln sind dasselbe). mat: ZUSATZ_LAENGE Byte. Zähler jeder Chiffre =
   ihr Anfang aus mat (Block ohne die letzten 8 Byte) | zaehler + Blocknummer (8 Byte, oberstes zuerst). Gerechnet wird data[von … bis),
   so können sich mehrere Fäden die Arbeit teilen (von: ein Vielfaches von 32). Chiffre für Chiffre in Stücken von 4 KiB: So bleiben die
   Tabellen der gerade rechnenden im schnellen Speicher des Prozessors. */
#define Z_BYTES(k) ((k) < 16 ? (k) : 16)
IMMER void z_auf(u8 *d, size_t n, const void *strom) {           /* n ≤ 32 Byte Schlüsselstrom auf die Daten */
    const u8 *s = (const u8 *)strom;
    size_t i = 0;
    for (; i + 8 <= n; i += 8) z_mit(d + i, z_le(s + i));
    for (; i < n; i++) d[i] ^= s[i];
}
static void zusatz(const u8 *mat, u64 zaehler, u8 *data, size_t von, size_t bis) {
    struct { z16 kuz[10]; u64 kal[19][4]; u32 sm4[32], ari[17][4]; } K;
    const u8 *p_kal = mat + 64, *p_kuz = mat + 88 + 32, *p_sm4 = mat + 128 + 16, *p_ari = mat + 152 + 32;
    z_kal_schluessel(mat, K.kal); z_kuz_schluessel(mat + 88, K.kuz); z_sm4_schluessel(mat + 128, K.sm4); z_ari_schluessel(mat + 152, K.ari);
    for (size_t ab = von; ab < bis; ab += 4096) {
        u8 *d = data + ab;
        size_t m = bis - ab < 4096 ? bis - ab : 4096;
        u64 b = zaehler + ab / 16;
        for (size_t i = 0; i < m; i += 32) {
            u64 s[4] = {z_le(p_kal), z_le(p_kal + 8), z_le(p_kal + 16), __builtin_bswap64(zaehler + (ab + i) / 32)};
            z_kal_block(K.kal, s); z_auf(d + i, m - i < 32 ? m - i : 32, s);
        }
        for (size_t i = 0; i < m; i += 16) {
            z16 s = z_kuz_block(K.kuz, (z16){z_le(p_kuz), __builtin_bswap64(b + i / 16)});
            z_auf(d + i, Z_BYTES(m - i), &s);
        }
        for (int c = 0; c < 2; c++) {                            /* SM4, dann ARIA: vier Blöcke auf einmal */
            u64 vorn = z_le(c ? p_ari : p_sm4);
            for (size_t i = 0; i < m; i += 64) {
                u64 s[4][2];
                Z_4 { s[j][0] = vorn; s[j][1] = __builtin_bswap64(b + i / 16 + (u64)j); }
                if (c) z_ari_vier((const u32(*)[4])K.ari, s); else z_sm4_vier(K.sm4, s);
                Z_4 if (m - i > (size_t)j * 16) z_auf(d + i + 16 * j, Z_BYTES(m - i - (size_t)j * 16), s[j]);
            }
        }
    }
    for (volatile u8 *v = (volatile u8 *)&K, *e = v + sizeof K; v < e; v++) *v = 0;
}
