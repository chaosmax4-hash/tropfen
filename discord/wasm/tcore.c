/* Tropfen-Kern für Discord (WebAssembly): SHA-256/512, HMAC, HKDF, SHAKE256, XChaCha20-Poly1305,
   Argon2id (v1.3, RFC 9106), scrypt (RFC 7914), Ed25519 (RFC 8032), Zusatz-Schichten (zusatz.h, zusatz2.h),
   Laufwerk-Sektoren (sektor.h, zusatzxts.h).
   Ohne libc; Speicher = einfacher Stapel-Allokator. */
typedef unsigned char u8;
typedef unsigned int u32;
typedef unsigned long long u64;
typedef unsigned long size_t;

extern unsigned char __heap_base;
static size_t heap_top = 0;

void *memcpy(void *d, const void *s, size_t n) { __builtin_memcpy(d, s, n); return d; }
void *memset(void *d, int c, size_t n) { __builtin_memset(d, c, n); return d; }

__attribute__((export_name("tmark"))) size_t tmark(void) {
    if (!heap_top) heap_top = ((size_t)&__heap_base + 15) & ~(size_t)15;
    return heap_top;
}
__attribute__((export_name("treset"))) void treset(size_t m) { heap_top = m; }
__attribute__((export_name("talloc"))) u8 *talloc(size_t n) {
    size_t p = tmark();
    size_t end = p + ((n + 15) & ~(size_t)15);
    size_t have = __builtin_wasm_memory_size(0) * 65536UL;
    if (end > have) {
        size_t need = (end - have + 65535) / 65536;
        if (__builtin_wasm_memory_grow(0, need) == (size_t)-1) return 0;
    }
    heap_top = end;
    return (u8 *)p;
}

static void wipe(void *p, size_t n) { volatile u8 *v = (volatile u8 *)p; while (n--) *v++ = 0; }
static u32 ld32be(const u8 *p) { return ((u32)p[0] << 24) | ((u32)p[1] << 16) | ((u32)p[2] << 8) | p[3]; }
static void st32be(u8 *p, u32 v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }
static u32 ld32le(const u8 *p) { return p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) | ((u32)p[3] << 24); }
static void st32le(u8 *p, u32 v) { p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24; }
static u64 ld64le(const u8 *p) { return (u64)ld32le(p) | ((u64)ld32le(p + 4) << 32); }
static void st64le(u8 *p, u64 v) { st32le(p, (u32)v); st32le(p + 4, (u32)(v >> 32)); }
static u64 ld64be(const u8 *p) { return ((u64)ld32be(p) << 32) | ld32be(p + 4); }
static void st64be(u8 *p, u64 v) { st32be(p, (u32)(v >> 32)); st32be(p + 4, (u32)v); }
static u32 rotr32(u32 x, int n) { return (x >> n) | (x << (32 - n)); }
static u32 rotl32(u32 x, int n) { return (x << n) | (x >> (32 - n)); }
static u64 rotr64(u64 x, int n) { return (x >> n) | (x << (64 - n)); }

/* ================= SHA-256 ================= */
typedef struct { u32 h[8]; u8 buf[64]; u64 len; u32 n; } sha256_ctx;
static const u32 K256[64] = {
0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,
0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,
0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,
0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
static void sha256_block(sha256_ctx *c, const u8 *p) {
    u32 w[64], a, b, cc, d, e, f, g, h, i;
    for (i = 0; i < 16; i++) w[i] = ld32be(p + 4 * i);
    for (i = 16; i < 64; i++) {
        u32 s0 = rotr32(w[i-15], 7) ^ rotr32(w[i-15], 18) ^ (w[i-15] >> 3);
        u32 s1 = rotr32(w[i-2], 17) ^ rotr32(w[i-2], 19) ^ (w[i-2] >> 10);
        w[i] = w[i-16] + s0 + w[i-7] + s1;
    }
    a = c->h[0]; b = c->h[1]; cc = c->h[2]; d = c->h[3]; e = c->h[4]; f = c->h[5]; g = c->h[6]; h = c->h[7];
    for (i = 0; i < 64; i++) {
        u32 S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
        u32 ch = (e & f) ^ (~e & g);
        u32 t1 = h + S1 + ch + K256[i] + w[i];
        u32 S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
        u32 mj = (a & b) ^ (a & cc) ^ (b & cc);
        u32 t2 = S0 + mj;
        h = g; g = f; f = e; e = d + t1; d = cc; cc = b; b = a; a = t1 + t2;
    }
    c->h[0] += a; c->h[1] += b; c->h[2] += cc; c->h[3] += d; c->h[4] += e; c->h[5] += f; c->h[6] += g; c->h[7] += h;
}
static void sha256_init(sha256_ctx *c) {
    static const u32 iv[8] = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
    for (int i = 0; i < 8; i++) c->h[i] = iv[i];
    c->len = 0; c->n = 0;
}
static void sha256_update(sha256_ctx *c, const u8 *p, size_t n) {
    c->len += n;
    while (n) {
        if (c->n == 0 && n >= 64) { sha256_block(c, p); p += 64; n -= 64; continue; }
        u32 k = 64 - c->n; if (k > n) k = n;
        memcpy(c->buf + c->n, p, k); c->n += k; p += k; n -= k;
        if (c->n == 64) { sha256_block(c, c->buf); c->n = 0; }
    }
}
static void sha256_final(sha256_ctx *c, u8 *out) {
    u64 bits = c->len * 8;
    u8 pad = 0x80, z = 0, lb[8];
    sha256_update(c, &pad, 1);
    while (c->n != 56) sha256_update(c, &z, 1);
    st64be(lb, bits); sha256_update(c, lb, 8);
    for (int i = 0; i < 8; i++) st32be(out + 4 * i, c->h[i]);
}
__attribute__((export_name("sha256"))) void sha256(const u8 *in, size_t n, u8 *out) {
    sha256_ctx c; sha256_init(&c); sha256_update(&c, in, n); sha256_final(&c, out);
}
/* dasselbe in Stuecken (Pruefsumme des Originals, aufgeteilte Dateien jeder Groesse) */
__attribute__((export_name("sha256_size"))) u32 sha256_size(void) { return sizeof(sha256_ctx); }
__attribute__((export_name("sha256_start"))) void sha256_start(sha256_ctx *c) { sha256_init(c); }
__attribute__((export_name("sha256_weiter"))) void sha256_weiter(sha256_ctx *c, const u8 *p, size_t n) { sha256_update(c, p, n); }
__attribute__((export_name("sha256_ende"))) void sha256_ende(sha256_ctx *c, u8 *o) { sha256_final(c, o); }
typedef struct { sha256_ctx i, o; } hmac256_ctx;
static void hmac256_init(hmac256_ctx *h, const u8 *key, size_t kn) {
    u8 k[64], t[64]; int i;
    memset(k, 0, 64);
    if (kn > 64) sha256(key, kn, k); else memcpy(k, key, kn);
    for (i = 0; i < 64; i++) t[i] = k[i] ^ 0x36;
    sha256_init(&h->i); sha256_update(&h->i, t, 64);
    for (i = 0; i < 64; i++) t[i] = k[i] ^ 0x5c;
    sha256_init(&h->o); sha256_update(&h->o, t, 64);
    wipe(k, 64); wipe(t, 64);
}
static void hmac256_final(hmac256_ctx *h, u8 *out) {
    u8 d[32]; sha256_final(&h->i, d); sha256_update(&h->o, d, 32); sha256_final(&h->o, out); wipe(d, 32);
}
__attribute__((export_name("hmac_sha256"))) void hmac_sha256(const u8 *key, size_t kn, const u8 *m, size_t mn, u8 *out) {
    hmac256_ctx h; hmac256_init(&h, key, kn); sha256_update(&h.i, m, mn); hmac256_final(&h, out); wipe(&h, sizeof h);
}
/* PBKDF2-HMAC-SHA256, c = 1 (genügt für scrypt) */
static void pbkdf2_256_1(const u8 *pw, size_t pn, const u8 *salt, size_t sn, u8 *out, size_t dk) {
    hmac256_ctx base, h; u32 i = 1; u8 cnt[4], t[32];
    hmac256_init(&base, pw, pn);
    while (dk) {
        h = base; sha256_update(&h.i, salt, sn); st32be(cnt, i); sha256_update(&h.i, cnt, 4); hmac256_final(&h, t);
        size_t k = dk < 32 ? dk : 32; memcpy(out, t, k); out += k; dk -= k; i++;
    }
    wipe(&base, sizeof base); wipe(&h, sizeof h); wipe(t, 32);
}

/* ================= SHA-512 ================= */
typedef struct { u64 h[8]; u8 buf[128]; u64 len; u32 n; } sha512_ctx;
static const u64 K512[80] = {
0x428a2f98d728ae22ULL,0x7137449123ef65cdULL,0xb5c0fbcfec4d3b2fULL,0xe9b5dba58189dbbcULL,0x3956c25bf348b538ULL,0x59f111f1b605d019ULL,
0x923f82a4af194f9bULL,0xab1c5ed5da6d8118ULL,0xd807aa98a3030242ULL,0x12835b0145706fbeULL,0x243185be4ee4b28cULL,0x550c7dc3d5ffb4e2ULL,
0x72be5d74f27b896fULL,0x80deb1fe3b1696b1ULL,0x9bdc06a725c71235ULL,0xc19bf174cf692694ULL,0xe49b69c19ef14ad2ULL,0xefbe4786384f25e3ULL,
0x0fc19dc68b8cd5b5ULL,0x240ca1cc77ac9c65ULL,0x2de92c6f592b0275ULL,0x4a7484aa6ea6e483ULL,0x5cb0a9dcbd41fbd4ULL,0x76f988da831153b5ULL,
0x983e5152ee66dfabULL,0xa831c66d2db43210ULL,0xb00327c898fb213fULL,0xbf597fc7beef0ee4ULL,0xc6e00bf33da88fc2ULL,0xd5a79147930aa725ULL,
0x06ca6351e003826fULL,0x142929670a0e6e70ULL,0x27b70a8546d22ffcULL,0x2e1b21385c26c926ULL,0x4d2c6dfc5ac42aedULL,0x53380d139d95b3dfULL,
0x650a73548baf63deULL,0x766a0abb3c77b2a8ULL,0x81c2c92e47edaee6ULL,0x92722c851482353bULL,0xa2bfe8a14cf10364ULL,0xa81a664bbc423001ULL,
0xc24b8b70d0f89791ULL,0xc76c51a30654be30ULL,0xd192e819d6ef5218ULL,0xd69906245565a910ULL,0xf40e35855771202aULL,0x106aa07032bbd1b8ULL,
0x19a4c116b8d2d0c8ULL,0x1e376c085141ab53ULL,0x2748774cdf8eeb99ULL,0x34b0bcb5e19b48a8ULL,0x391c0cb3c5c95a63ULL,0x4ed8aa4ae3418acbULL,
0x5b9cca4f7763e373ULL,0x682e6ff3d6b2b8a3ULL,0x748f82ee5defb2fcULL,0x78a5636f43172f60ULL,0x84c87814a1f0ab72ULL,0x8cc702081a6439ecULL,
0x90befffa23631e28ULL,0xa4506cebde82bde9ULL,0xbef9a3f7b2c67915ULL,0xc67178f2e372532bULL,0xca273eceea26619cULL,0xd186b8c721c0c207ULL,
0xeada7dd6cde0eb1eULL,0xf57d4f7fee6ed178ULL,0x06f067aa72176fbaULL,0x0a637dc5a2c898a6ULL,0x113f9804bef90daeULL,0x1b710b35131c471bULL,
0x28db77f523047d84ULL,0x32caab7b40c72493ULL,0x3c9ebe0a15c9bebcULL,0x431d67c49c100d4cULL,0x4cc5d4becb3e42b6ULL,0x597f299cfc657e2aULL,
0x5fcb6fab3ad6faecULL,0x6c44198c4a475817ULL};
static void sha512_block(sha512_ctx *c, const u8 *p) {
    u64 w[80], a, b, cc, d, e, f, g, h; int i;
    for (i = 0; i < 16; i++) w[i] = ld64be(p + 8 * i);
    for (i = 16; i < 80; i++) {
        u64 s0 = rotr64(w[i-15], 1) ^ rotr64(w[i-15], 8) ^ (w[i-15] >> 7);
        u64 s1 = rotr64(w[i-2], 19) ^ rotr64(w[i-2], 61) ^ (w[i-2] >> 6);
        w[i] = w[i-16] + s0 + w[i-7] + s1;
    }
    a = c->h[0]; b = c->h[1]; cc = c->h[2]; d = c->h[3]; e = c->h[4]; f = c->h[5]; g = c->h[6]; h = c->h[7];
    for (i = 0; i < 80; i++) {
        u64 S1 = rotr64(e, 14) ^ rotr64(e, 18) ^ rotr64(e, 41);
        u64 ch = (e & f) ^ (~e & g);
        u64 t1 = h + S1 + ch + K512[i] + w[i];
        u64 S0 = rotr64(a, 28) ^ rotr64(a, 34) ^ rotr64(a, 39);
        u64 mj = (a & b) ^ (a & cc) ^ (b & cc);
        u64 t2 = S0 + mj;
        h = g; g = f; f = e; e = d + t1; d = cc; cc = b; b = a; a = t1 + t2;
    }
    c->h[0] += a; c->h[1] += b; c->h[2] += cc; c->h[3] += d; c->h[4] += e; c->h[5] += f; c->h[6] += g; c->h[7] += h;
}
static void sha512_init(sha512_ctx *c) {
    static const u64 iv[8] = {0x6a09e667f3bcc908ULL,0xbb67ae8584caa73bULL,0x3c6ef372fe94f82bULL,0xa54ff53a5f1d36f1ULL,
                              0x510e527fade682d1ULL,0x9b05688c2b3e6c1fULL,0x1f83d9abfb41bd6bULL,0x5be0cd19137e2179ULL};
    for (int i = 0; i < 8; i++) c->h[i] = iv[i];
    c->len = 0; c->n = 0;
}
static void sha512_update(sha512_ctx *c, const u8 *p, size_t n) {
    c->len += n;
    while (n) {
        if (c->n == 0 && n >= 128) { sha512_block(c, p); p += 128; n -= 128; continue; }
        u32 k = 128 - c->n; if (k > n) k = n;
        memcpy(c->buf + c->n, p, k); c->n += k; p += k; n -= k;
        if (c->n == 128) { sha512_block(c, c->buf); c->n = 0; }
    }
}
static void sha512_final(sha512_ctx *c, u8 *out) {
    u64 bits = c->len * 8; u8 pad = 0x80, z = 0, lb[16];
    sha512_update(c, &pad, 1);
    while (c->n != 112) sha512_update(c, &z, 1);
    memset(lb, 0, 8); st64be(lb + 8, bits); sha512_update(c, lb, 16);
    for (int i = 0; i < 8; i++) st64be(out + 8 * i, c->h[i]);
}
__attribute__((export_name("sha512"))) void sha512(const u8 *in, size_t n, u8 *out) {
    sha512_ctx c; sha512_init(&c); sha512_update(&c, in, n); sha512_final(&c, out);
}
__attribute__((export_name("sha512_size"))) size_t sha512_size(void) { return sizeof(sha512_ctx); }
__attribute__((export_name("sha512_start"))) void sha512_start(sha512_ctx *c) { sha512_init(c); }
__attribute__((export_name("sha512_weiter"))) void sha512_weiter(sha512_ctx *c, const u8 *p, size_t n) { sha512_update(c, p, n); }
__attribute__((export_name("sha512_ende"))) void sha512_ende(sha512_ctx *c, u8 *out) { sha512_final(c, out); wipe(c, sizeof *c); }
typedef struct { sha512_ctx i, o; } hmac512_ctx;
__attribute__((export_name("hmac512_size"))) size_t hmac512_size(void) { return sizeof(hmac512_ctx); }
__attribute__((export_name("hmac512_init"))) void hmac512_init(hmac512_ctx *h, const u8 *key, size_t kn) {
    u8 k[128], t[128]; int i;
    memset(k, 0, 128);
    if (kn > 128) sha512(key, kn, k); else memcpy(k, key, kn);
    for (i = 0; i < 128; i++) t[i] = k[i] ^ 0x36;
    sha512_init(&h->i); sha512_update(&h->i, t, 128);
    for (i = 0; i < 128; i++) t[i] = k[i] ^ 0x5c;
    sha512_init(&h->o); sha512_update(&h->o, t, 128);
    wipe(k, 128); wipe(t, 128);
}
__attribute__((export_name("hmac512_update"))) void hmac512_update(hmac512_ctx *h, const u8 *p, size_t n) { sha512_update(&h->i, p, n); }
__attribute__((export_name("hmac512_final"))) void hmac512_final(hmac512_ctx *h, u8 *out) {
    u8 d[64]; sha512_final(&h->i, d); sha512_update(&h->o, d, 64); sha512_final(&h->o, out); wipe(d, 64); wipe(h, sizeof *h);
}
__attribute__((export_name("hmac_sha512"))) void hmac_sha512(const u8 *key, size_t kn, const u8 *m, size_t mn, u8 *out) {
    hmac512_ctx h; hmac512_init(&h, key, kn); hmac512_update(&h, m, mn); hmac512_final(&h, out);
}
/* HKDF-SHA-512 (RFC 5869), length <= 255*64 */
__attribute__((export_name("hkdf_sha512"))) void hkdf_sha512(const u8 *ikm, size_t in, const u8 *salt, size_t sn,
                                                            const u8 *info, size_t fn, u8 *out, size_t len) {
    u8 prk[64], t[64]; hmac512_ctx base, h; size_t tl = 0; u8 i = 1;
    hmac_sha512(salt, sn, ikm, in, prk);
    hmac512_init(&base, prk, 64);
    while (len) {
        h = base; hmac512_update(&h, t, tl); hmac512_update(&h, info, fn); hmac512_update(&h, &i, 1); hmac512_final(&h, t);
        tl = 64; size_t k = len < 64 ? len : 64; memcpy(out, t, k); out += k; len -= k; i++;
    }
    wipe(prk, 64); wipe(t, 64); wipe(&base, sizeof base);
}

/* ================= SHAKE256 ================= */
static const u64 RC[24] = {
0x0000000000000001ULL,0x0000000000008082ULL,0x800000000000808aULL,0x8000000080008000ULL,0x000000000000808bULL,0x0000000080000001ULL,
0x8000000080008081ULL,0x8000000000008009ULL,0x000000000000008aULL,0x0000000000000088ULL,0x0000000080008009ULL,0x000000008000000aULL,
0x000000008000808bULL,0x800000000000008bULL,0x8000000000008089ULL,0x8000000000008003ULL,0x8000000000008002ULL,0x8000000000000080ULL,
0x000000000000800aULL,0x800000008000000aULL,0x8000000080008081ULL,0x8000000000008080ULL,0x0000000080000001ULL,0x8000000080008008ULL};
static const int ROTC[24] = {1,3,6,10,15,21,28,36,45,55,2,14,27,41,56,8,25,43,62,18,39,61,20,44};
static const int PILN[24] = {10,7,11,17,18,3,5,16,8,21,24,4,15,23,19,13,12,2,20,14,22,9,6,1};
static void keccakf(u64 st[25]) {
    u64 t, bc[5]; int i, j, r;
    for (r = 0; r < 24; r++) {
        for (i = 0; i < 5; i++) bc[i] = st[i] ^ st[i+5] ^ st[i+10] ^ st[i+15] ^ st[i+20];
        for (i = 0; i < 5; i++) { t = bc[(i+4)%5] ^ ((bc[(i+1)%5] << 1) | (bc[(i+1)%5] >> 63)); for (j = 0; j < 25; j += 5) st[j+i] ^= t; }
        t = st[1];
        for (i = 0; i < 24; i++) { j = PILN[i]; bc[0] = st[j]; st[j] = (t << ROTC[i]) | (t >> (64 - ROTC[i])); t = bc[0]; }
        for (j = 0; j < 25; j += 5) {
            for (i = 0; i < 5; i++) bc[i] = st[j+i];
            for (i = 0; i < 5; i++) st[j+i] ^= (~bc[(i+1)%5]) & bc[(i+2)%5];
        }
        st[0] ^= RC[r];
    }
}
static void sponge(size_t R, u8 pad, const u8 *in, size_t n, u8 *out, size_t outlen) {
    u64 st[25]; u8 blk[168]; size_t i;
    memset(st, 0, sizeof st);
    while (n >= R) { for (i = 0; i < R / 8; i++) st[i] ^= ld64le(in + 8 * i); keccakf(st); in += R; n -= R; }
    memset(blk, 0, R); memcpy(blk, in, n); blk[n] ^= pad; blk[R - 1] ^= 0x80;
    for (i = 0; i < R / 8; i++) st[i] ^= ld64le(blk + 8 * i);
    keccakf(st);
    while (outlen) {
        for (i = 0; i < R / 8; i++) st64le(blk + 8 * i, st[i]);
        size_t k = outlen < R ? outlen : R; memcpy(out, blk, k); out += k; outlen -= k;
        if (outlen) keccakf(st);
    }
    wipe(st, sizeof st); wipe(blk, R);
}
__attribute__((export_name("shake256"))) void shake256(const u8 *in, size_t n, u8 *out, size_t outlen) { sponge(136, 0x1F, in, n, out, outlen); }
__attribute__((export_name("shake128"))) void shake128(const u8 *in, size_t n, u8 *out, size_t outlen) { sponge(168, 0x1F, in, n, out, outlen); }
__attribute__((export_name("sha3_256"))) void sha3_256(const u8 *in, size_t n, u8 *out) { sponge(136, 0x06, in, n, out, 32); }
__attribute__((export_name("sha3_512"))) void sha3_512(const u8 *in, size_t n, u8 *out) { sponge(72, 0x06, in, n, out, 64); }

/* ================= ChaCha20 / XChaCha20-Poly1305 ================= */
#define QR(a,b,c,d) a+=b; d^=a; d=rotl32(d,16); c+=d; b^=c; b=rotl32(b,12); a+=b; d^=a; d=rotl32(d,8); c+=d; b^=c; b=rotl32(b,7);
static void chacha_core(u32 x[16]) {
    for (int i = 0; i < 10; i++) {
        QR(x[0],x[4],x[8],x[12]) QR(x[1],x[5],x[9],x[13]) QR(x[2],x[6],x[10],x[14]) QR(x[3],x[7],x[11],x[15])
        QR(x[0],x[5],x[10],x[15]) QR(x[1],x[6],x[11],x[12]) QR(x[2],x[7],x[8],x[13]) QR(x[3],x[4],x[9],x[14])
    }
}
static void chacha_init(u32 s[16], const u8 key[32], const u8 *n12, u32 ctr) {
    s[0] = 0x61707865; s[1] = 0x3320646e; s[2] = 0x79622d32; s[3] = 0x6b206574;
    for (int i = 0; i < 8; i++) s[4+i] = ld32le(key + 4*i);
    s[12] = ctr; s[13] = ld32le(n12); s[14] = ld32le(n12 + 4); s[15] = ld32le(n12 + 8);
}
static void hchacha20(const u8 key[32], const u8 n16[16], u8 out[32]) {
    u32 s[16]; int i;
    s[0] = 0x61707865; s[1] = 0x3320646e; s[2] = 0x79622d32; s[3] = 0x6b206574;
    for (i = 0; i < 8; i++) s[4+i] = ld32le(key + 4*i);
    for (i = 0; i < 4; i++) s[12+i] = ld32le(n16 + 4*i);
    chacha_core(s);
    for (i = 0; i < 4; i++) { st32le(out + 4*i, s[i]); st32le(out + 16 + 4*i, s[12+i]); }
    wipe(s, sizeof s);
}
static void chacha_xor(const u8 key[32], const u8 *n12, u32 ctr, const u8 *in, u8 *out, size_t n) {
    u32 s[16], x[16]; u8 ks[64]; int i;
    chacha_init(s, key, n12, ctr);
    while (n) {
        for (i = 0; i < 16; i++) x[i] = s[i];
        chacha_core(x);
        for (i = 0; i < 16; i++) st32le(ks + 4*i, x[i] + s[i]);
        size_t k = n < 64 ? n : 64;
        for (size_t j = 0; j < k; j++) out[j] = in[j] ^ ks[j];
        in += k; out += k; n -= k; s[12]++;
    }
    wipe(s, sizeof s); wipe(x, sizeof x); wipe(ks, 64);
}
/* Poly1305 (donna, 26-Bit-Limbs) */
typedef struct { u32 r[5], h[5], pad[4]; u8 buf[16]; size_t left; } poly_ctx;
static void poly_init(poly_ctx *p, const u8 key[32]) {
    p->r[0] = (ld32le(key)) & 0x3ffffff;
    p->r[1] = (ld32le(key + 3) >> 2) & 0x3ffff03;
    p->r[2] = (ld32le(key + 6) >> 4) & 0x3ffc0ff;
    p->r[3] = (ld32le(key + 9) >> 6) & 0x3f03fff;
    p->r[4] = (ld32le(key + 12) >> 8) & 0x00fffff;
    for (int i = 0; i < 5; i++) p->h[i] = 0;
    for (int i = 0; i < 4; i++) p->pad[i] = ld32le(key + 16 + 4*i);
    p->left = 0;
}
static void poly_blocks(poly_ctx *p, const u8 *m, size_t n, u32 hibit) {
    u32 r0 = p->r[0], r1 = p->r[1], r2 = p->r[2], r3 = p->r[3], r4 = p->r[4];
    u32 s1 = r1 * 5, s2 = r2 * 5, s3 = r3 * 5, s4 = r4 * 5;
    u32 h0 = p->h[0], h1 = p->h[1], h2 = p->h[2], h3 = p->h[3], h4 = p->h[4];
    while (n >= 16) {
        h0 += (ld32le(m)) & 0x3ffffff;
        h1 += (ld32le(m + 3) >> 2) & 0x3ffffff;
        h2 += (ld32le(m + 6) >> 4) & 0x3ffffff;
        h3 += (ld32le(m + 9) >> 6) & 0x3ffffff;
        h4 += (ld32le(m + 12) >> 8) | hibit;
        u64 d0 = (u64)h0*r0 + (u64)h1*s4 + (u64)h2*s3 + (u64)h3*s2 + (u64)h4*s1;
        u64 d1 = (u64)h0*r1 + (u64)h1*r0 + (u64)h2*s4 + (u64)h3*s3 + (u64)h4*s2;
        u64 d2 = (u64)h0*r2 + (u64)h1*r1 + (u64)h2*r0 + (u64)h3*s4 + (u64)h4*s3;
        u64 d3 = (u64)h0*r3 + (u64)h1*r2 + (u64)h2*r1 + (u64)h3*r0 + (u64)h4*s4;
        u64 d4 = (u64)h0*r4 + (u64)h1*r3 + (u64)h2*r2 + (u64)h3*r1 + (u64)h4*r0;
        u32 c;
        c = (u32)(d0 >> 26); h0 = (u32)d0 & 0x3ffffff; d1 += c;
        c = (u32)(d1 >> 26); h1 = (u32)d1 & 0x3ffffff; d2 += c;
        c = (u32)(d2 >> 26); h2 = (u32)d2 & 0x3ffffff; d3 += c;
        c = (u32)(d3 >> 26); h3 = (u32)d3 & 0x3ffffff; d4 += c;
        c = (u32)(d4 >> 26); h4 = (u32)d4 & 0x3ffffff; h0 += c * 5;
        c = h0 >> 26; h0 &= 0x3ffffff; h1 += c;
        m += 16; n -= 16;
    }
    p->h[0] = h0; p->h[1] = h1; p->h[2] = h2; p->h[3] = h3; p->h[4] = h4;
}
static void poly_update(poly_ctx *p, const u8 *m, size_t n) {
    if (p->left) {
        size_t k = 16 - p->left; if (k > n) k = n;
        memcpy(p->buf + p->left, m, k); p->left += k; m += k; n -= k;
        if (p->left < 16) return;
        poly_blocks(p, p->buf, 16, 1 << 24); p->left = 0;
    }
    if (n >= 16) { size_t k = n & ~(size_t)15; poly_blocks(p, m, k, 1 << 24); m += k; n -= k; }
    if (n) { memcpy(p->buf, m, n); p->left = n; }
}
static void poly_final(poly_ctx *p, u8 mac[16]) {
    if (p->left) {
        p->buf[p->left] = 1; for (size_t i = p->left + 1; i < 16; i++) p->buf[i] = 0;
        poly_blocks(p, p->buf, 16, 0);
    }
    u32 h0 = p->h[0], h1 = p->h[1], h2 = p->h[2], h3 = p->h[3], h4 = p->h[4], c, g0, g1, g2, g3, g4, mask;
    c = h1 >> 26; h1 &= 0x3ffffff; h2 += c;
    c = h2 >> 26; h2 &= 0x3ffffff; h3 += c;
    c = h3 >> 26; h3 &= 0x3ffffff; h4 += c;
    c = h4 >> 26; h4 &= 0x3ffffff; h0 += c * 5;
    c = h0 >> 26; h0 &= 0x3ffffff; h1 += c;
    g0 = h0 + 5; c = g0 >> 26; g0 &= 0x3ffffff;
    g1 = h1 + c; c = g1 >> 26; g1 &= 0x3ffffff;
    g2 = h2 + c; c = g2 >> 26; g2 &= 0x3ffffff;
    g3 = h3 + c; c = g3 >> 26; g3 &= 0x3ffffff;
    g4 = h4 + c - (1 << 26);
    mask = (g4 >> 31) - 1;
    g0 &= mask; g1 &= mask; g2 &= mask; g3 &= mask; g4 &= mask; mask = ~mask;
    h0 = (h0 & mask) | g0; h1 = (h1 & mask) | g1; h2 = (h2 & mask) | g2; h3 = (h3 & mask) | g3; h4 = (h4 & mask) | g4;
    h0 = (h0 | (h1 << 26)); h1 = ((h1 >> 6) | (h2 << 20)); h2 = ((h2 >> 12) | (h3 << 14)); h3 = ((h3 >> 18) | (h4 << 8));
    u64 f;
    f = (u64)h0 + p->pad[0]; h0 = (u32)f;
    f = (u64)h1 + p->pad[1] + (f >> 32); h1 = (u32)f;
    f = (u64)h2 + p->pad[2] + (f >> 32); h2 = (u32)f;
    f = (u64)h3 + p->pad[3] + (f >> 32); h3 = (u32)f;
    st32le(mac, h0); st32le(mac + 4, h1); st32le(mac + 8, h2); st32le(mac + 12, h3);
    wipe(p, sizeof *p);
}
static void aead_mac(const u8 key[32], const u8 *n12, const u8 *aad, size_t an, const u8 *c, size_t cn, u8 tag[16]) {
    u8 pk[64], zero[64], lens[16]; poly_ctx p;
    memset(zero, 0, 64);
    chacha_xor(key, n12, 0, zero, pk, 64);
    poly_init(&p, pk);
    poly_update(&p, aad, an); if (an % 16) poly_update(&p, zero, 16 - an % 16);
    poly_update(&p, c, cn); if (cn % 16) poly_update(&p, zero, 16 - cn % 16);
    st64le(lens, an); st64le(lens + 8, cn); poly_update(&p, lens, 16);
    poly_final(&p, tag);
    wipe(pk, 64);
}
/* out = Chiffrat || Tag (n+16 Byte) */
__attribute__((export_name("xc_enc"))) void xc_enc(const u8 *m, size_t n, const u8 *aad, size_t an, const u8 *nonce, const u8 *key, u8 *out) {
    u8 sk[32], n12[12];
    hchacha20(key, nonce, sk);
    memset(n12, 0, 4); memcpy(n12 + 4, nonce + 16, 8);
    chacha_xor(sk, n12, 1, m, out, n);
    aead_mac(sk, n12, aad, an, out, n, out + n);
    wipe(sk, 32);
}
/* 0 = ok (out = n-16 Byte Klartext), -1 = Prüfung fehlgeschlagen */
__attribute__((export_name("xc_dec"))) int xc_dec(const u8 *c, size_t n, const u8 *aad, size_t an, const u8 *nonce, const u8 *key, u8 *out) {
    u8 sk[32], n12[12], tag[16]; u32 d = 0;
    if (n < 16) return -1;
    hchacha20(key, nonce, sk);
    memset(n12, 0, 4); memcpy(n12 + 4, nonce + 16, 8);
    aead_mac(sk, n12, aad, an, c, n - 16, tag);
    for (int i = 0; i < 16; i++) d |= tag[i] ^ c[n - 16 + i];
    if (d) { wipe(sk, 32); return -1; }
    chacha_xor(sk, n12, 1, c, out, n - 16);
    wipe(sk, 32);
    return 0;
}

/* ================= BLAKE2b + Argon2id ================= */
typedef struct { u64 h[8], t; u8 buf[128]; size_t n, outlen; } b2_ctx;
static const u64 B2IV[8] = {0x6a09e667f3bcc908ULL,0xbb67ae8584caa73bULL,0x3c6ef372fe94f82bULL,0xa54ff53a5f1d36f1ULL,
                            0x510e527fade682d1ULL,0x9b05688c2b3e6c1fULL,0x1f83d9abfb41bd6bULL,0x5be0cd19137e2179ULL};
static const u8 SIG[12][16] = {
{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15},{14,10,4,8,9,15,13,6,1,12,0,2,11,7,5,3},{11,8,12,0,5,2,15,13,10,14,3,6,7,1,9,4},
{7,9,3,1,13,12,11,14,2,6,5,10,4,0,15,8},{9,0,5,7,2,4,10,15,14,1,11,12,6,8,3,13},{2,12,6,10,0,11,8,3,4,13,7,5,15,14,1,9},
{12,5,1,15,14,13,4,10,0,7,6,3,9,2,8,11},{13,11,7,14,12,1,3,9,5,0,15,4,8,6,2,10},{6,15,14,9,11,3,0,8,12,2,13,7,1,4,10,5},
{10,2,8,4,7,6,1,5,15,11,9,14,3,12,13,0},{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15},{14,10,4,8,9,15,13,6,1,12,0,2,11,7,5,3}};
#define B2G(a,b,c,d,x,y) a=a+b+x; d=rotr64(d^a,32); c=c+d; b=rotr64(b^c,24); a=a+b+y; d=rotr64(d^a,16); c=c+d; b=rotr64(b^c,63);
static void b2_compress(b2_ctx *c, const u8 *blk, int last) {
    u64 v[16], m[16]; int i;
    for (i = 0; i < 16; i++) m[i] = ld64le(blk + 8*i);
    for (i = 0; i < 8; i++) { v[i] = c->h[i]; v[i+8] = B2IV[i]; }
    v[12] ^= c->t; if (last) v[14] = ~v[14];
    for (i = 0; i < 12; i++) {
        const u8 *s = SIG[i];
        B2G(v[0],v[4],v[8],v[12],m[s[0]],m[s[1]]) B2G(v[1],v[5],v[9],v[13],m[s[2]],m[s[3]])
        B2G(v[2],v[6],v[10],v[14],m[s[4]],m[s[5]]) B2G(v[3],v[7],v[11],v[15],m[s[6]],m[s[7]])
        B2G(v[0],v[5],v[10],v[15],m[s[8]],m[s[9]]) B2G(v[1],v[6],v[11],v[12],m[s[10]],m[s[11]])
        B2G(v[2],v[7],v[8],v[13],m[s[12]],m[s[13]]) B2G(v[3],v[4],v[9],v[14],m[s[14]],m[s[15]])
    }
    for (i = 0; i < 8; i++) c->h[i] ^= v[i] ^ v[i+8];
}
static void b2_init(b2_ctx *c, size_t outlen) {
    for (int i = 0; i < 8; i++) c->h[i] = B2IV[i];
    c->h[0] ^= 0x01010000ULL ^ outlen; c->t = 0; c->n = 0; c->outlen = outlen;
}
static void b2_update(b2_ctx *c, const u8 *p, size_t n) {
    while (n) {
        if (c->n == 128) { c->t += 128; b2_compress(c, c->buf, 0); c->n = 0; }
        size_t k = 128 - c->n; if (k > n) k = n;
        memcpy(c->buf + c->n, p, k); c->n += k; p += k; n -= k;
    }
}
static void b2_final(b2_ctx *c, u8 *out) {
    u8 full[64];
    c->t += c->n; memset(c->buf + c->n, 0, 128 - c->n); b2_compress(c, c->buf, 1);
    for (int i = 0; i < 8; i++) st64le(full + 8*i, c->h[i]);
    memcpy(out, full, c->outlen);
}
static void b2_u32(b2_ctx *c, u32 v) { u8 b[4]; st32le(b, v); b2_update(c, b, 4); }
/* H' (variable Länge) */
static void blake2b_long(u8 *out, u32 outlen, const u8 *in, size_t n) {
    b2_ctx c;
    if (outlen <= 64) { b2_init(&c, outlen); b2_u32(&c, outlen); b2_update(&c, in, n); b2_final(&c, out); return; }
    u8 v[64]; u32 toprod = outlen - 32;
    b2_init(&c, 64); b2_u32(&c, outlen); b2_update(&c, in, n); b2_final(&c, v);
    memcpy(out, v, 32); out += 32;
    while (toprod > 64) { b2_init(&c, 64); b2_update(&c, v, 64); b2_final(&c, v); memcpy(out, v, 32); out += 32; toprod -= 32; }
    b2_init(&c, toprod); b2_update(&c, v, 64); b2_final(&c, out);
}
typedef struct { u64 v[128]; } block;
static u64 fBlaMka(u64 x, u64 y) { return x + y + 2 * (u64)(u32)x * (u64)(u32)y; }
#define AG(a,b,c,d) a=fBlaMka(a,b); d=rotr64(d^a,32); c=fBlaMka(c,d); b=rotr64(b^c,24); a=fBlaMka(a,b); d=rotr64(d^a,16); c=fBlaMka(c,d); b=rotr64(b^c,63);
#define AROUND(v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,v10,v11,v12,v13,v14,v15) \
    AG(v0,v4,v8,v12) AG(v1,v5,v9,v13) AG(v2,v6,v10,v14) AG(v3,v7,v11,v15) \
    AG(v0,v5,v10,v15) AG(v1,v6,v11,v12) AG(v2,v7,v8,v13) AG(v3,v4,v9,v14)
static void fill_block(const block *prev, const block *ref, block *next, int with_xor) {
    block R, T; int i;
    for (i = 0; i < 128; i++) R.v[i] = ref->v[i] ^ prev->v[i];
    for (i = 0; i < 128; i++) T.v[i] = R.v[i];
    if (with_xor) for (i = 0; i < 128; i++) T.v[i] ^= next->v[i];
    for (i = 0; i < 8; i++) {
        u64 *v = R.v + 16 * i;
        AROUND(v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7],v[8],v[9],v[10],v[11],v[12],v[13],v[14],v[15])
    }
    for (i = 0; i < 8; i++) {
        u64 *v = R.v + 2 * i;
        AROUND(v[0],v[1],v[16],v[17],v[32],v[33],v[48],v[49],v[64],v[65],v[80],v[81],v[96],v[97],v[112],v[113])
    }
    for (i = 0; i < 128; i++) next->v[i] = T.v[i] ^ R.v[i];
}
static void next_addresses(block *addr, block *input, const block *zero) {
    input->v[6]++;
    fill_block(zero, input, addr, 0);
    fill_block(zero, addr, addr, 0);
}
__attribute__((export_name("argon2id"))) int argon2id(const u8 *pw, size_t pn, const u8 *salt, size_t sn,
                                                    u32 t, u32 m, u32 p, u8 *out, u32 outlen) {
    if (p < 1 || t < 1 || m < 8 * p) return -2;
    u32 mm = (m / (4 * p)) * 4 * p, lane_len = mm / p, seg_len = lane_len / 4;
    size_t mark = tmark();
    block *B = (block *)talloc((size_t)mm * sizeof(block));
    if (!B) { treset(mark); return -1; }
    u8 h0[72], tmp[1024]; b2_ctx c; u32 l, pass, sl, i;
    b2_init(&c, 64);
    b2_u32(&c, p); b2_u32(&c, outlen); b2_u32(&c, m); b2_u32(&c, t); b2_u32(&c, 0x13); b2_u32(&c, 2);
    b2_u32(&c, pn); b2_update(&c, pw, pn); b2_u32(&c, sn); b2_update(&c, salt, sn); b2_u32(&c, 0); b2_u32(&c, 0);
    b2_final(&c, h0);
    for (l = 0; l < p; l++) {
        for (i = 0; i < 2; i++) {
            st32le(h0 + 64, i); st32le(h0 + 68, l);
            blake2b_long(tmp, 1024, h0, 72);
            block *b = &B[(size_t)l * lane_len + i];
            for (int k = 0; k < 128; k++) b->v[k] = ld64le(tmp + 8 * k);
        }
    }
    block zero, input, addr;
    for (pass = 0; pass < t; pass++) {
        for (sl = 0; sl < 4; sl++) {
            for (l = 0; l < p; l++) {
                int indep = (pass == 0 && sl < 2);
                u32 start = 0;
                if (indep) {
                    memset(&zero, 0, sizeof zero); memset(&input, 0, sizeof input);
                    input.v[0] = pass; input.v[1] = l; input.v[2] = sl; input.v[3] = mm; input.v[4] = t; input.v[5] = 2;
                }
                if (pass == 0 && sl == 0) { start = 2; if (indep) next_addresses(&addr, &input, &zero); }
                size_t cur = (size_t)l * lane_len + (size_t)sl * seg_len + start;
                size_t prev = (cur % lane_len == 0) ? cur + lane_len - 1 : cur - 1;
                for (i = start; i < seg_len; i++, cur++, prev++) {
                    if (cur % lane_len == 1) prev = cur - 1;
                    u64 rnd;
                    if (indep) { if (i % 128 == 0) next_addresses(&addr, &input, &zero); rnd = addr.v[i % 128]; }
                    else rnd = B[prev].v[0];
                    u64 ref_lane = (rnd >> 32) % p;
                    if (pass == 0 && sl == 0) ref_lane = l;
                    int same = (ref_lane == l);
                    u32 area;
                    if (pass == 0) {
                        if (sl == 0) area = i - 1;
                        else area = same ? sl * seg_len + i - 1 : sl * seg_len + (i == 0 ? (u32)-1 : 0);
                    } else {
                        area = same ? lane_len - seg_len + i - 1 : lane_len - seg_len + (i == 0 ? (u32)-1 : 0);
                    }
                    u64 rp = rnd & 0xffffffffULL;
                    rp = (rp * rp) >> 32;
                    rp = area - 1 - (((u64)area * rp) >> 32);
                    u32 startpos = 0;
                    if (pass != 0) startpos = (sl == 3) ? 0 : (sl + 1) * seg_len;
                    u32 ref_index = (u32)((startpos + rp) % lane_len);
                    block *ref = &B[(size_t)ref_lane * lane_len + ref_index];
                    fill_block(&B[prev], ref, &B[cur], pass != 0);
                }
            }
        }
    }
    block fin = B[lane_len - 1];
    for (l = 1; l < p; l++) for (int k = 0; k < 128; k++) fin.v[k] ^= B[(size_t)l * lane_len + lane_len - 1].v[k];
    for (int k = 0; k < 128; k++) st64le(tmp + 8 * k, fin.v[k]);
    blake2b_long(out, outlen, tmp, 1024);
    wipe(B, (size_t)mm * sizeof(block)); wipe(tmp, 1024); wipe(&fin, sizeof fin); wipe(h0, 72);
    treset(mark);
    return 0;
}

/* ================= scrypt ================= */
static void salsa8(u32 B[16]) {
    u32 x[16]; int i;
    for (i = 0; i < 16; i++) x[i] = B[i];
    for (i = 0; i < 8; i += 2) {
        x[4] ^= rotl32(x[0]+x[12],7); x[8] ^= rotl32(x[4]+x[0],9); x[12] ^= rotl32(x[8]+x[4],13); x[0] ^= rotl32(x[12]+x[8],18);
        x[9] ^= rotl32(x[5]+x[1],7); x[13] ^= rotl32(x[9]+x[5],9); x[1] ^= rotl32(x[13]+x[9],13); x[5] ^= rotl32(x[1]+x[13],18);
        x[14] ^= rotl32(x[10]+x[6],7); x[2] ^= rotl32(x[14]+x[10],9); x[6] ^= rotl32(x[2]+x[14],13); x[10] ^= rotl32(x[6]+x[2],18);
        x[3] ^= rotl32(x[15]+x[11],7); x[7] ^= rotl32(x[3]+x[15],9); x[11] ^= rotl32(x[7]+x[3],13); x[15] ^= rotl32(x[11]+x[7],18);
        x[1] ^= rotl32(x[0]+x[3],7); x[2] ^= rotl32(x[1]+x[0],9); x[3] ^= rotl32(x[2]+x[1],13); x[0] ^= rotl32(x[3]+x[2],18);
        x[6] ^= rotl32(x[5]+x[4],7); x[7] ^= rotl32(x[6]+x[5],9); x[4] ^= rotl32(x[7]+x[6],13); x[5] ^= rotl32(x[4]+x[7],18);
        x[11] ^= rotl32(x[10]+x[9],7); x[8] ^= rotl32(x[11]+x[10],9); x[9] ^= rotl32(x[8]+x[11],13); x[10] ^= rotl32(x[9]+x[8],18);
        x[12] ^= rotl32(x[15]+x[14],7); x[13] ^= rotl32(x[12]+x[15],9); x[14] ^= rotl32(x[13]+x[12],13); x[15] ^= rotl32(x[14]+x[13],18);
    }
    for (i = 0; i < 16; i++) B[i] += x[i];
}
static void blockmix(const u32 *Bin, u32 *Bout, u32 r) {
    u32 X[16]; u32 i, k;
    for (k = 0; k < 16; k++) X[k] = Bin[(2 * r - 1) * 16 + k];
    for (i = 0; i < 2 * r; i++) {
        for (k = 0; k < 16; k++) X[k] ^= Bin[i * 16 + k];
        salsa8(X);
        u32 *dst = Bout + ((i & 1) ? (r + i / 2) : (i / 2)) * 16;
        for (k = 0; k < 16; k++) dst[k] = X[k];
    }
}
__attribute__((export_name("scrypt"))) int scrypt(const u8 *pw, size_t pn, const u8 *salt, size_t sn,
                                                u32 N, u32 r, u32 p, u8 *out, size_t dk) {
    if (N < 2 || (N & (N - 1)) || r < 1 || p < 1) return -2;
    size_t mark = tmark();
    size_t bl = 128 * (size_t)r;
    u8 *B = talloc(bl * p);
    u32 *V = (u32 *)talloc(bl * N);
    u32 *X = (u32 *)talloc(bl), *Y = (u32 *)talloc(bl);
    if (!B || !V || !X || !Y) { treset(mark); return -1; }
    pbkdf2_256_1(pw, pn, salt, sn, B, bl * p);
    size_t words = bl / 4, i, k;
    for (u32 q = 0; q < p; q++) {
        u8 *Bq = B + q * bl;
        for (k = 0; k < words; k++) X[k] = ld32le(Bq + 4 * k);
        for (i = 0; i < N; i++) {
            memcpy(V + i * words, X, bl);
            blockmix(X, Y, r); memcpy(X, Y, bl);
        }
        for (i = 0; i < N; i++) {
            u32 j = X[(2 * r - 1) * 16] & (N - 1);
            u32 *Vj = V + (size_t)j * words;
            for (k = 0; k < words; k++) X[k] ^= Vj[k];
            blockmix(X, Y, r); memcpy(X, Y, bl);
        }
        for (k = 0; k < words; k++) st32le(Bq + 4 * k, X[k]);
    }
    pbkdf2_256_1(pw, pn, B, bl * p, out, dk);
    wipe(B, bl * p); wipe(V, bl * N); wipe(X, bl); wipe(Y, bl);
    treset(mark);
    return 0;
}

/* ================= Ed25519 (RFC 8032) – Unterschriften (core/signatur.py) =================
   Feld-Elemente wie in TweetNaCl (gemeinfrei): 16 Stellen zu 16 Bit. Klein und ohne Verzweigung nach Geheimem; für eine Unterschrift je Nachricht
   oder Datei ist das schnell genug. Beim Prüfen gelten dieselben strengen Regeln wie in libsodium (PC-App): S < L, kanonischer
   Schlüssel, kein Punkt kleiner Ordnung. */
typedef long long i64; typedef i64 gf[16];
static const gf ED_D = {0x78a3,0x1359,0x4dca,0x75eb,0xd8ab,0x4141,0xa4d,0x70,0xe898,0x7779,0x4079,0x8cc7,0xfe73,0x2b6f,0x6cee,0x5203}, ED_D2 = {0xf159,0x26b2,0x9b94,0xebd6,0xb156,0x8283,0x149a,0xe0,0xd130,0xeef3,0x80f2,0x198e,0xfce7,0x56df,0xd9dc,0x2406},
    ED_X = {0xd51a,0x8f25,0x2d60,0xc956,0xa7b2,0x9525,0xc760,0x692c,0xdc5c,0xfdd6,0xe231,0xc0a4,0x53fe,0xcd6e,0x36d3,0x2169}, ED_Y = {0x6658,0x6666,0x6666,0x6666,0x6666,0x6666,0x6666,0x6666,0x6666,0x6666,0x6666,0x6666,0x6666,0x6666,0x6666,0x6666},
    ED_I = {0xa0b0,0x4a0e,0x1b27,0xc4ee,0xe478,0xad2f,0x1806,0x2f43,0xd7a7,0x3dfb,0x99,0x2b4d,0xdf0b,0x4fc1,0x2480,0x2b83};
static const i64 ED_L[32] = {0xed,0xd3,0xf5,0x5c,0x1a,0x63,0x12,0x58,0xd6,0x9c,0xf7,0xa2,0xde,0xf9,0xde,0x14,0x0,0x0,0x0,0x0,0x0,0x0,0x0,0x0,0x0,0x0,0x0,0x0,0x0,0x0,0x0,0x10};
#define GF(i) for (int i = 0; i < 16; i++)
static void g_ist(gf r, const gf a) { GF(i) r[i] = a[i]; }
static void g_zahl(gf r, i64 a) { GF(i) r[i] = 0; r[0] = a; }
static void g_plus(gf o, const gf a, const gf b) { GF(i) o[i] = a[i] + b[i]; }
static void g_minus(gf o, const gf a, const gf b) { GF(i) o[i] = a[i] - b[i]; }
static void g_tragen(gf o) { GF(i) { o[i] += 65536; i64 c = o[i] >> 16; if (i < 15) o[i + 1] += c - 1; else o[0] += 38 * (c - 1); o[i] -= c * 65536; } }
static void g_mal(gf o, const gf a, const gf b) {
    i64 t[31]; for (int i = 0; i < 31; i++) t[i] = 0;
    GF(i) GF(j) t[i + j] += a[i] * b[j];
    for (int i = 0; i < 15; i++) t[i] += 38 * t[i + 16];
    GF(i) o[i] = t[i];
    g_tragen(o); g_tragen(o);
}
static void g_tausch(gf p, gf q, i64 b) { GF(i) { i64 t = -b & (p[i] ^ q[i]); p[i] ^= t; q[i] ^= t; } }
static void g_packen(u8 *o, const gf n) {
    gf m, t; g_ist(t, n); g_tragen(t); g_tragen(t); g_tragen(t);
    for (int j = 0; j < 2; j++) {                               /* zweimal p abziehen, wenn es geht */
        m[0] = t[0] - 0xffed;
        for (int i = 1; i < 15; i++) { m[i] = t[i] - 0xffff - ((m[i-1] >> 16) & 1); m[i-1] &= 0xffff; }
        m[15] = t[15] - 0x7fff - ((m[14] >> 16) & 1); i64 b = (m[15] >> 16) & 1; m[14] &= 0xffff;
        g_tausch(t, m, 1 - b);
    }
    GF(i) { o[2 * i] = (u8)t[i]; o[2 * i + 1] = (u8)(t[i] >> 8); }
}
static void g_lesen(gf o, const u8 *n) { GF(i) o[i] = n[2 * i] + ((i64)n[2 * i + 1] << 8); o[15] &= 0x7fff; }
static int gleich32(const u8 *a, const u8 *b) { u8 d = 0; for (int i = 0; i < 32; i++) d |= a[i] ^ b[i]; return d == 0; }
static int g_ungleich(const gf a, const gf b) { u8 c[32], d[32]; g_packen(c, a); g_packen(d, b); return !gleich32(c, d); }
static int g_ungerade(const gf a) { u8 d[32]; g_packen(d, a); return d[0] & 1; }
static void g_kehrwert(gf o, const gf a) { gf c; g_ist(c, a); for (int i = 253; i >= 0; i--) { g_mal(c, c, c); if (i != 2 && i != 4) g_mal(c, c, a); } g_ist(o, c); }
static void g_hoch(gf o, const gf a) { gf c; g_ist(c, a); for (int i = 250; i >= 0; i--) { g_mal(c, c, c); if (i != 1) g_mal(c, c, a); } g_ist(o, c); }      /* (p-5)/8 */
static void p_plus(gf p[4], gf q[4]) {
    gf a, b, c, d, t, e, f, g, h;
    g_minus(a, p[1], p[0]); g_minus(t, q[1], q[0]); g_mal(a, a, t); g_plus(b, p[0], p[1]); g_plus(t, q[0], q[1]); g_mal(b, b, t);
    g_mal(c, p[3], q[3]); g_mal(c, c, ED_D2); g_mal(d, p[2], q[2]); g_plus(d, d, d);
    g_minus(e, b, a); g_minus(f, d, c); g_plus(g, d, c); g_plus(h, b, a);
    g_mal(p[0], e, f); g_mal(p[1], h, g); g_mal(p[2], g, f); g_mal(p[3], e, h);
}
static void p_packen(u8 *r, gf p[4]) { gf x, y, z; g_kehrwert(z, p[2]); g_mal(x, p[0], z); g_mal(y, p[1], z); g_packen(r, y); r[31] ^= (u8)(g_ungerade(x) << 7); }
static void p_mal(gf p[4], gf q[4], const u8 *s) {                 /* p = s * q, immer gleich viele Schritte */
    g_zahl(p[0], 0); g_zahl(p[1], 1); g_zahl(p[2], 1); g_zahl(p[3], 0);
    for (int i = 255; i >= 0; i--) {
        i64 b = (s[i / 8] >> (i & 7)) & 1;
        for (int j = 0; j < 4; j++) g_tausch(p[j], q[j], b);
        p_plus(q, p); p_plus(p, p);
        for (int j = 0; j < 4; j++) g_tausch(p[j], q[j], b);
    }
}
static void p_basis(gf p[4], const u8 *s) { gf q[4]; g_ist(q[0], ED_X); g_ist(q[1], ED_Y); g_zahl(q[2], 1); g_mal(q[3], ED_X, ED_Y); p_mal(p, q, s); }
static int p_lesen_neg(gf r[4], const u8 *p) {                      /* Punkt lesen und umkehren; 0 = kein (kanonischer) Punkt */
    gf t, chk, num, den, den2, den4; u8 b[32];
    g_zahl(r[2], 1); g_lesen(r[1], p); g_packen(b, r[1]); b[31] |= p[31] & 0x80; if (!gleich32(b, p)) return 0;
    g_mal(num, r[1], r[1]); g_mal(den, num, ED_D); g_minus(num, num, r[2]); g_plus(den, r[2], den);
    g_mal(den2, den, den); g_mal(den4, den2, den2); g_mal(t, den4, den2); g_mal(t, t, num); g_mal(t, t, den); g_hoch(t, t);
    g_mal(t, t, num); g_mal(t, t, den); g_mal(t, t, den); g_mal(r[0], t, den);
    g_mal(chk, r[0], r[0]); g_mal(chk, chk, den); if (g_ungleich(chk, num)) g_mal(r[0], r[0], ED_I);
    g_mal(chk, r[0], r[0]); g_mal(chk, chk, den); if (g_ungleich(chk, num)) return 0;
    if (g_ungerade(r[0]) == (p[31] >> 7)) { g_zahl(t, 0); g_minus(r[0], t, r[0]); }
    g_mal(r[3], r[0], r[1]); return 1;
}
static int p_klein(gf q[4]) {                                       /* 8 * q = Null? */
    static const u8 null[32] = {1}; gf p[4]; u8 b[32]; for (int j = 0; j < 4; j++) g_ist(p[j], q[j]);
    p_plus(p, p); p_plus(p, p); p_plus(p, p); p_packen(b, p); return gleich32(b, null);
}
static void z_modL(u8 *r, i64 x[64]) {                              /* 64 Stellen zu 8 Bit modulo der Gruppenordnung L */
    i64 c; int i, j;
    for (i = 63; i >= 32; i--) {
        c = 0;
        for (j = i - 32; j < i - 12; j++) { x[j] += c - 16 * x[i] * ED_L[j - (i - 32)]; c = (x[j] + 128) >> 8; x[j] -= c * 256; }
        x[j] += c; x[i] = 0;
    }
    c = 0;
    for (j = 0; j < 32; j++) { x[j] += c - (x[31] >> 4) * ED_L[j]; c = x[j] >> 8; x[j] &= 255; }
    for (j = 0; j < 32; j++) x[j] -= c * ED_L[j];
    for (i = 0; i < 32; i++) { x[i + 1] += x[i] >> 8; r[i] = (u8)x[i]; }
}
static void z_kuerzen(u8 *r) { i64 x[64]; for (int i = 0; i < 64; i++) x[i] = r[i]; for (int i = 0; i < 64; i++) r[i] = 0; z_modL(r, x); }
static void ed_schluessel(const u8 *geheim, u8 *d) { sha512(geheim, 32, d); d[0] &= 248; d[31] &= 127; d[31] |= 64; }
static void ed_hash(u8 *aus, const u8 *a, const u8 *b, const u8 *m, size_t n) {
    sha512_ctx c; sha512_init(&c); sha512_update(&c, a, 32); if (b) sha512_update(&c, b, 32); sha512_update(&c, m, n); sha512_final(&c, aus); wipe(&c, sizeof c);
}
__attribute__((export_name("ed25519_pk"))) void ed25519_pk(const u8 *geheim, u8 *pk) { u8 d[64]; gf p[4]; ed_schluessel(geheim, d); p_basis(p, d); p_packen(pk, p); wipe(d, 64); }
__attribute__((export_name("ed25519_sign"))) void ed25519_sign(const u8 *m, size_t n, const u8 *geheim, u8 *sig) {
    u8 d[64], r[64], h[64], pk[32]; i64 x[64]; gf p[4]; int i, j;
    ed_schluessel(geheim, d); p_basis(p, d); p_packen(pk, p);
    ed_hash(r, d + 32, 0, m, n); z_kuerzen(r); p_basis(p, r); p_packen(sig, p);
    ed_hash(h, sig, pk, m, n); z_kuerzen(h);
    for (i = 0; i < 64; i++) x[i] = i < 32 ? r[i] : 0;
    for (i = 0; i < 32; i++) for (j = 0; j < 32; j++) x[i + j] += (i64)h[i] * d[j];
    z_modL(sig + 32, x); wipe(d, 64); wipe(r, 64); wipe(x, sizeof x); wipe(p, sizeof p);
}
/* 1 = richtig, 0 = falsch */
__attribute__((export_name("ed25519_verify"))) int ed25519_verify(const u8 *m, size_t n, const u8 *pk, const u8 *sig) {
    u8 h[64], t[32]; gf p[4], q[4], r[4]; int i;
    for (i = 31; i >= 0 && sig[32 + i] == ED_L[i]; i--) ;
    if (i < 0 || sig[32 + i] > ED_L[i]) return 0;                    /* S muss kleiner als L sein */
    if (!p_lesen_neg(q, pk) || p_klein(q) || !p_lesen_neg(r, sig) || p_klein(r)) return 0;
    ed_hash(h, sig, pk, m, n); z_kuerzen(h);
    p_mal(p, q, h); p_basis(q, sig + 32); p_plus(p, q); p_packen(t, p);
    return gleich32(t, sig);
}

/* ---------- Zusatz-Schichten über S3: dieselbe Datei wie in der Laufwerks-Bibliothek der App ---------- */
#define IMMER static inline __attribute__((always_inline))
#include "../../tropfen/laufwerk/kern/zusatz.h"
#include "../../tropfen/laufwerk/kern/zusatz2.h"

/* mat: 192 Byte Schlüssel und Zähler-Anfänge, beim zweiten Satz 184; zaehler in zwei Hälften (JavaScript-Zahlen gehen nur bis 2^53); auf der Stelle */
__attribute__((export_name("zusatz_auflegen"))) void zusatz_auflegen(const u8 *mat, u32 zaehler_hoch, u32 zaehler_tief, u8 *daten, size_t n, int zweiter) {
    static int da = 0;
    u64 z = (u64)zaehler_hoch << 32 | zaehler_tief;
    if (!da) { zusatz_tabellen(); zusatz2_tabellen(); da = 1; }
    if (zweiter) zusatz2(mat, z, daten, 0, n); else zusatz(mat, z, daten, 0, n);
}

/* ---------- Laufwerk-Dateien (.tlw): Sektoren mit S1 -> S2 -> S3, dieselben Dateien wie in der Laufwerks-Bibliothek der App ---------- */
#include "../../tropfen/laufwerk/kern/sektor.h"
#include "../../tropfen/laufwerk/kern/zusatzxts.h"

/* S1 für Daten jeder Länge (core/s1daten.py). tab: 576 Byte (T, Ti, Schlüssel für Spalten und Maske); ab: Nummer des Abschnitts, höchstens 16 Byte.
   0 = gut; sonst rechnet JavaScript selbst */
typedef struct { u8 b[RATE]; u32 z; } Strom;
static void strom_anfang(Strom *s, const u8 *schluessel, const u8 *ab, u32 abn, u32 n, int spalten) {
    char l[64]; u32 e = 10, p;
    memcpy(l, "abschnitt=", 10);
    for (u32 i = 0; i < abn; i++) { l[e++] = "0123456789abcdef"[ab[i] >> 4]; l[e++] = "0123456789abcdef"[ab[i] & 15]; }
    if (spalten) { char z[10]; int k = 0; l[e++] = '|'; l[e++] = 'n'; l[e++] = '='; for (u32 v = n; v; v /= 10) z[k++] = (char)('0' + v % 10); while (k) l[e++] = z[--k]; }
    memset(s->b, 0, RATE);
    p = anhaengen(s->b, 0, "Tropfen3/KeyStream|", 19); p = anhaengen(s->b, p, (const u8[4]){0, 0, 0, (u8)e}, 4); p = anhaengen(s->b, p, l, e);
    p = anhaengen(s->b, p, (const u8[4]){0, 0, 0, 32}, 4); p = anhaengen(s->b, p, schluessel, 32);
    s->z = p; s->b[p + 8] = 0x1f; s->b[RATE - 1] |= 0x80;
}
static void strom_stueck(Strom *s, u64 nr, u8 *aus) {                    /* STUECK Byte */
    u64 k[25] = {0};
    for (u32 i = 0; i < 8; i++) s->b[s->z + i] = (u8)(nr >> (56 - 8 * i));
    memcpy(k, s->b, RATE); KECCAK(u64, k) memcpy(aus, k, RATE); KECCAK(u64, k) memcpy(aus + RATE, k, RATE);
}
__attribute__((export_name("s1_daten"))) int s1_daten(const u8 *tab, const u8 *ab, u32 abn, u32 n, const u8 *ein, u8 *aus, int ent) {
    const u8 *T = tab, *Ti = tab + 256; Strom s; u8 perm[MAX_SPALTEN], m[STUECK]; int cols; u32 k = 0, w = STUECK; u64 nr = 0;
    if (abn > 16 || !n) return -1;
    strom_anfang(&s, tab + 512, ab, abn, n, 1); strom_stueck(&s, 0, m);
    if (!(cols = ziehen(m, STUECK / 4, perm))) return -2;
    strom_anfang(&s, tab + 544, ab, abn, n, 0);
    for (int c = 0; c < cols; c++)
        for (u32 j = perm[c]; j < n; j += (u32)cols, k++, w++) {
            u32 z, x;
            if (w == STUECK) { strom_stueck(&s, nr++, m); w = 0; }
            x = m[w];
            if (!ent) { z = T[ein[j]]; aus[k] = (u8)((((z & 0xf0) + (x & 0xf0)) & 0xf0) | (((z & 15) + (x & 15)) & 15)); }
            else { z = ein[k]; aus[j] = Ti[(((z & 0xf0) - (x & 0xf0)) & 0xf0) | (((z & 15) - (x & 15)) & 15)]; }
        }
    wipe(&s, sizeof s); wipe(m, sizeof m);
    return 0;
}

/* Fehlerschutz (fehlerschutz.js): m Reihen Zusatz aus 30 Reihen Inhalt zu n Byte, in GF(2^8) mit dem Polynom 0x11D. Acht Byte auf einmal: erst x, 2x, 4x ... 128x,
   dann je Reihe die, deren Bit im Faktor steht. faktoren: m mal 30 Byte */
__attribute__((export_name("rs_zusatz"))) void rs_zusatz(const u8 *daten, u32 n, u32 m, const u8 *faktoren, u8 *zusatz) {
    memset(zusatz, 0, (size_t)m * n);
    for (u32 ab = 0; ab < n; ab += 1024) {
        u32 bis = ab + 1024 < n ? ab + 1024 : n;
        for (u32 i = 0; i < 30; i++) {
            u64 maske[60][8];
            for (u32 j = 0; j < m; j++) for (int b = 0; b < 8; b++) maske[j][b] = 0 - (u64)(faktoren[j * 30 + i] >> b & 1);
            for (u32 x = ab; x < bis; x += 8) {
                u64 p[8]; u32 l = bis - x;
                if (l >= 8) memcpy(p, daten + (size_t)i * n + x, 8); else { p[0] = 0; for (u32 y = 0; y < l; y++) ((u8 *)p)[y] = daten[(size_t)i * n + x + y]; }
                for (int b = 1; b < 8; b++) { u64 v = p[b - 1], h = v >> 7 & 0x0101010101010101ULL; p[b] = (v & 0x7f7f7f7f7f7f7f7fULL) << 1 ^ h * 0x1d; }
                for (u32 j = 0; j < m; j++) {
                    const u64 *k = maske[j]; u8 *z = zusatz + (size_t)j * n + x;
                    u64 a = (p[0] & k[0]) ^ (p[1] & k[1]) ^ (p[2] & k[2]) ^ (p[3] & k[3]) ^ (p[4] & k[4]) ^ (p[5] & k[5]) ^ (p[6] & k[6]) ^ (p[7] & k[7]);
                    if (l >= 8) { u64 w; memcpy(&w, z, 8); w ^= a; memcpy(z, &w, 8); } else for (u32 y = 0; y < l; y++) z[y] ^= ((u8 *)&a)[y];
                }
            }
        }
    }
}

/* tab: 576 Byte (S1-Tabellen und -Schlüssel), xts: 128 Byte (S2, S3), mehr: 256 Byte für die Zusatz-Schichten oder 0; Sektornummer in zwei Hälften.
   Rechnet anzahl Sektoren zu bs Byte auf der Stelle. 0 = gut */
__attribute__((export_name("lw_sektoren"))) int lw_sektoren(const u8 *tab, const u8 *xts, const u8 *mehr, u32 hoch, u32 tief, u32 anzahl, u32 bs, u8 *daten, int ent) {
    static int da = 0;
    u64 erster = (u64)hoch << 32 | tief;
    int r;
    if (mehr && !da) { zusatz_tabellen(); zusatz2_tabellen(); zxts_tabellen(); da = 1; }
    if (mehr && ent) zxts(mehr, erster, anzahl, daten, bs, 1);
    r = sk_sektoren(tab, xts, erster, anzahl, bs, daten, ent);
    if (!r && mehr && !ent) zxts(mehr, erster, anzahl, daten, bs, 0);
    return r;
}
