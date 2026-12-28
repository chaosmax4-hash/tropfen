/* Zusatz-Schichten für Laufwerke (3.9.7, Laufwerk-Format 6): über S1 -> S2 -> S3 noch vier XTS-Schichten mit den Chiffren aus zusatz.h,

     Kalyna-128/256 -> Kuznyechik -> SM4 -> ARIA-256,   je zwei eigene Schlüssel (Daten, Sektornummer).

   Dasselbe in Python: laufwerk/zusatzxts.py; tests/test_lwzusatz397.py prüft die amtlichen Testwerte in beide Richtungen und vergleicht. Hier
   stehen nur die Umkehrungen der Blockchiffren, die Kalyna-Fassung mit 128-Bit-Blöcken und das XTS drumherum (IEEE 1619). Die Tabellen rechnet
   zxts_tabellen() einmal beim Laden (nach zusatz_tabellen()). Für sie gilt dasselbe wie dort: Ein Programm auf demselben Rechner könnte aus
   Zugriffszeiten etwas über diese vier Schlüssel lernen, nicht aber über S2 und S3 (AES-Befehle). */

enum { ZXTS_LAENGE = 256 };        /* je Chiffre 32 Byte K1 und 32 Byte K2; SM4 benutzt davon je die ersten 16 */

static u64 zx_kal_m[8][256], zx_kal_d[8][256];                   /* Kalyna: Matrix rückwärts; S-Box und Matrix rückwärts */
static u8 zx_kal_s[4][256], zx_kuz_s[256];                       /* Umkehrung der S-Boxen */
static z16 zx_kuz_d[16][256];                                    /* Kuznyechik: S-Box und L rückwärts */

static void zx_kuz_l_um(u8 *m) {                                 /* L rückwärts: 16-mal das Schieberegister zurück */
    static const u8 F[15] = {148, 32, 133, 16, 194, 192, 1, 251, 1, 192, 194, 16, 133, 32, 148};
    for (int k = 0; k < 16; k++) {
        u8 x = m[0];
        for (int i = 0; i < 15; i++) { m[i] = m[i + 1]; x ^= z_mal(m[i], F[i], 0x1c3); }
        m[15] = x;
    }
}

static void zxts_tabellen(void) {
    static const u8 MDS[8] = {0xad, 0x95, 0x76, 0xa8, 0x2f, 0x49, 0xd7, 0xca};               /* erste Zeile der Umkehrmatrix, DSTU 7624 */
    for (int x = 0; x < 256; x++) {
        for (int r = 0; r < 4; r++) zx_kal_s[r][Z_KAL_S[r][x]] = (u8)x;
        zx_kuz_s[Z_KUZ_S[x]] = (u8)x;
    }
    for (int x = 0; x < 256; x++) {
        for (int r = 0; r < 8; r++) {
            u64 v = 0;
            for (int i = 0; i < 8; i++) v |= (u64)z_mal((u32)x, MDS[(r - i) & 7], 0x11d) << (8 * i);
            zx_kal_m[r][x] = v;
        }
        for (int i = 0; i < 16; i++) {
            u8 m[16] = {0};
            m[i] = zx_kuz_s[x]; zx_kuz_l_um(m);
            __builtin_memcpy(&zx_kuz_d[i][x], m, 16);
        }
    }
    for (int r = 0; r < 8; r++)
        for (int x = 0; x < 256; x++) zx_kal_d[r][x] = zx_kal_m[r][zx_kal_s[r & 3][x]];
}

/* ---- Kalyna-128/256: zwei Wörter, 14 Runden; Zeilen 0-3 bleiben, 4-7 kommen aus dem anderen Wort */
#define ZX_W(T, a, b) (T[0][Z_B(a, 0)] ^ T[1][Z_B(a, 1)] ^ T[2][Z_B(a, 2)] ^ T[3][Z_B(a, 3)] ^ T[4][Z_B(b, 4)] ^ T[5][Z_B(b, 5)] ^ T[6][Z_B(b, 6)] ^ T[7][Z_B(b, 7)])
IMMER void zx_kal_runde(u64 *s) { u64 a = ZX_W(z_kal, s[0], s[1]), b = ZX_W(z_kal, s[1], s[0]); s[0] = a; s[1] = b; }

typedef struct { u64 v[15][2], e[15][2]; } ZxKal;                /* v: verschlüsseln; e: entschlüsseln (innere durch die Matrix rückwärts) */
static void zx_kal_schluessel(const u8 *key, ZxKal *K) {
    u64 k[4], kt[2] = {2 + 4 + 1, 0}, tmv = 0x0001000100010001ULL;
    for (int i = 0; i < 4; i++) k[i] = z_le(key + 8 * i);
    kt[0] += k[0]; kt[1] += k[1]; zx_kal_runde(kt); kt[0] ^= k[2]; kt[1] ^= k[3]; zx_kal_runde(kt); kt[0] += k[0]; kt[1] += k[1]; zx_kal_runde(kt);
    for (int r = 0; r <= 14; r += 2, tmv <<= 1) {
        u64 t[2] = {kt[0] + tmv, kt[1] + tmv}, *s = K->v[r];
        int z = r >> 1 & 1;
        s[0] = k[2 * z] + t[0]; s[1] = k[2 * z + 1] + t[1];
        zx_kal_runde(s); s[0] ^= t[0]; s[1] ^= t[1]; zx_kal_runde(s); s[0] += t[0]; s[1] += t[1];
        if (z) { u64 e = k[0]; k[0] = k[1]; k[1] = k[2]; k[2] = k[3]; k[3] = e; }
    }
    for (int r = 1; r < 14; r += 2)                              /* ungerade: der davor, um 7 Byte gedreht */
        for (int i = 0; i < 16; i++) ((u8 *)K->v[r])[i] = ((const u8 *)K->v[r - 1])[(i + 7) & 15];
    for (int r = 0; r < 15; r++)
        for (int i = 0; i < 2; i++) { u64 x = K->v[r][i]; K->e[r][i] = r && r < 14 ? ZX_W(zx_kal_m, x, x) : x; }
}
IMMER void zx_kal_ver(const ZxKal *K, u64 *s) {
    u64 a = s[0] + K->v[0][0], b = s[1] + K->v[0][1];
    for (int r = 1; r < 14; r++) { u64 c = ZX_W(z_kal, a, b) ^ K->v[r][0], d = ZX_W(z_kal, b, a) ^ K->v[r][1]; a = c; b = d; }
    s[0] = ZX_W(z_kal, a, b) + K->v[14][0]; s[1] = ZX_W(z_kal, b, a) + K->v[14][1];
}
IMMER u64 zx_kal_s_um(u64 a, u64 b) {
    u64 v = 0;
    for (int i = 0; i < 8; i++) v |= (u64)zx_kal_s[i & 3][Z_B(i < 4 ? a : b, i)] << (8 * i);
    return v;
}
IMMER void zx_kal_ent(const ZxKal *K, u64 *s) {
    u64 a = s[0] - K->e[14][0], b = s[1] - K->e[14][1];
    a = ZX_W(zx_kal_m, a, a); b = ZX_W(zx_kal_m, b, b);
    for (int r = 13; r; r--) { u64 c = ZX_W(zx_kal_d, a, b) ^ K->e[r][0], d = ZX_W(zx_kal_d, b, a) ^ K->e[r][1]; a = c; b = d; }
    s[0] = zx_kal_s_um(a, b) - K->e[0][0]; s[1] = zx_kal_s_um(b, a) - K->e[0][1];
}

/* ---- Kuznyechik rückwärts */
typedef struct { z16 v[10], e[10]; } ZxKuz;                      /* e: die inneren durch L rückwärts */
static void zx_kuz_schluessel(const u8 *key, ZxKuz *K) {
    z_kuz_schluessel(key, K->v);
    for (int r = 0; r < 10; r++) {
        u8 m[16];
        __builtin_memcpy(m, &K->v[r], 16);
        if (r && r < 9) zx_kuz_l_um(m);
        __builtin_memcpy(&K->e[r], m, 16);
    }
}
IMMER z16 zx_kuz_um(z16 s) {
    u64 x = s[0], y = s[1];
    z16 r = zx_kuz_d[0][Z_B(x, 0)] ^ zx_kuz_d[8][Z_B(y, 0)];
    for (int i = 1; i < 8; i++) r ^= zx_kuz_d[i][Z_B(x, i)] ^ zx_kuz_d[i + 8][Z_B(y, i)];
    return r;
}
IMMER z16 zx_bytes(z16 s, const u8 *t) {
    u8 m[16];
    __builtin_memcpy(m, &s, 16);
    for (int i = 0; i < 16; i++) m[i] = t[m[i]];
    return z_16(m);
}
IMMER z16 zx_kuz_ent(const ZxKuz *K, z16 s) {
    s = zx_kuz_um(zx_bytes(s ^ K->e[9], Z_KUZ_S));               /* S davor hebt die S-Box in der Tabelle auf: nur L rückwärts */
    for (int r = 8; r; r--) s = zx_kuz_um(s) ^ K->e[r];
    return zx_bytes(s, zx_kuz_s) ^ K->e[0];
}

/* ---- SM4 und ARIA rückwärts: dieselbe Rechnung mit anderen Rundenschlüsseln */
typedef struct { u32 v[32], e[32]; } ZxSm4;
static void zx_sm4_schluessel(const u8 *key, ZxSm4 *K) { z_sm4_schluessel(key, K->v); for (int i = 0; i < 32; i++) K->e[i] = K->v[31 - i]; }

typedef struct { u32 v[17][4], e[17][4]; } ZxAri;
static void zx_ari_schluessel(const u8 *key, ZxAri *K) {
    static const u32 NULL4[4] = {0, 0, 0, 0};
    z_ari_schluessel(key, K->v);
    for (int i = 0; i < 4; i++) { K->e[0][i] = K->v[16][i]; K->e[16][i] = K->v[0][i]; }
    for (int r = 1; r < 16; r++) {                               /* die Matrix A allein: eine Runde, davor die Umkehrung ihrer S-Boxen */
        for (int i = 0; i < 4; i++) {
            u32 x = K->v[16 - r][i];
            K->e[r][i] = (u32)z_x1[x >> 24] << 24 | (u32)z_x2[x >> 16 & 255] << 16 | (u32)Z_ARI_S1[x >> 8 & 255] << 8 | Z_ARI_S2[x & 255];
        }
        z_ari_runde(K->e[r], NULL4, 0);
    }
}

/* ---- XTS (IEEE 1619): Tweak = Sektornummer durch K2, je Block mal alpha; Block = E(Klartext ^ Tweak) ^ Tweak */
typedef struct { ZxKal kal[2]; ZxKuz kuz[2]; ZxSm4 sm4[2]; ZxAri ari[2]; } ZxSchluessel;     /* [0] Daten, [1] Sektornummer */
static void zxts_schluessel(const u8 *mat, ZxSchluessel *K) {
    for (int i = 0; i < 2; i++) {
        zx_kal_schluessel(mat + 32 * i, &K->kal[i]); zx_kuz_schluessel(mat + 64 + 32 * i, &K->kuz[i]);
        zx_sm4_schluessel(mat + 128 + 32 * i, &K->sm4[i]); zx_ari_schluessel(mat + 192 + 32 * i, &K->ari[i]);
    }
}

/* vier Blöcke durch Chiffre c; t: Schlüssel der Sektornummer (immer verschlüsseln) */
IMMER void zx_bloecke(const ZxSchluessel *K, int c, int t, int ent, u64 s[4][2]) {
    if (c == 0) Z_4 { if (ent) zx_kal_ent(&K->kal[t], s[j]); else zx_kal_ver(&K->kal[t], s[j]); }
    else if (c == 1) Z_4 {
        z16 x = {s[j][0], s[j][1]};
        x = ent ? zx_kuz_ent(&K->kuz[t], x) : z_kuz_block(K->kuz[t].v, x);
        s[j][0] = x[0]; s[j][1] = x[1];
    }
    else if (c == 2) z_sm4_vier(ent ? K->sm4[t].e : K->sm4[t].v, s);
    else z_ari_vier(ent ? K->ari[t].e : K->ari[t].v, s);
}
/* vier Sektoren (oder weniger) nacheinander, ihre Nummern auf einmal verschlüsselt; bs ist ein Vielfaches von 64 */
IMMER void zx_schicht(const ZxSchluessel *K, int c, u64 nr, u64 n, u8 *d, u32 bs, int ent) {
    u64 t[4][2];
    Z_4 { t[j][0] = nr + (u64)j; t[j][1] = 0; }
    zx_bloecke(K, c, 1, 0, t);
    for (u64 l = 0; l < n; l++, d += bs) {
        u64 lo = t[l][0], hi = t[l][1];
        for (u32 p = 0; p < bs; p += 64) {
            u64 s[4][2], w[4][2];
            Z_4 {
                u64 u = hi >> 63;
                w[j][0] = lo; w[j][1] = hi;
                s[j][0] = z_le(d + p + 16 * j) ^ lo; s[j][1] = z_le(d + p + 16 * j + 8) ^ hi;
                hi = hi << 1 | lo >> 63; lo = lo << 1 ^ u * 0x87;
            }
            zx_bloecke(K, c, 0, ent, s);
            Z_4 { s[j][0] ^= w[j][0]; s[j][1] ^= w[j][1]; }
            __builtin_memcpy(d + p, s, 64);
        }
    }
}
/* Chiffre für Chiffre über höchstens vier Sektoren: So bleiben die Tabellen der gerade rechnenden im schnellen Speicher des Prozessors. */
static void zxts_vier(const ZxSchluessel *K, u64 nr, u64 n, u8 *d, u32 bs, int ent) {
    if (!ent) { zx_schicht(K, 0, nr, n, d, bs, 0); zx_schicht(K, 1, nr, n, d, bs, 0); zx_schicht(K, 2, nr, n, d, bs, 0); zx_schicht(K, 3, nr, n, d, bs, 0); }
    else { zx_schicht(K, 3, nr, n, d, bs, 1); zx_schicht(K, 2, nr, n, d, bs, 1); zx_schicht(K, 1, nr, n, d, bs, 1); zx_schicht(K, 0, nr, n, d, bs, 1); }
}
static void zxts(const u8 *mat, u64 nr, u64 n, u8 *d, u32 bs, int ent) {
    ZxSchluessel K;
    zxts_schluessel(mat, &K);
    for (u64 i = 0; i < n; i += 4) zxts_vier(&K, nr + i, n - i < 4 ? n - i : 4, d + i * bs, bs, ent);
    for (volatile u8 *v = (volatile u8 *)&K, *e = v + sizeof K; v < e; v++) *v = 0;
}
