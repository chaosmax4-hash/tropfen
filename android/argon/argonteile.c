/* (3.9.7) Argon2 (RFC 9106) mit dem Speicher in vielen kleinen Stücken statt in einem großen.

   Wozu: Der stärkste Schutz (S3) rechnet Argon2id mit 320 MiB, und die übliche Bibliothek braucht sie am Stück. In einem 32-Bit-Programm gibt es
   oft keine so große Lücke mehr, obwohl genug Speicher frei ist – auf einem Handy mit Android 8 scheiterte S3 deshalb ganz. Hier darf jedes
   Stück (ein MiB) woanders liegen. Das Ergebnis ist Bit für Bit dasselbe (tests/test_argonteile397.py vergleicht mit der Bibliothek).

   Die Datei braucht nichts vom System, auch keine C-Bibliothek. Vorn (H0, erste Blöcke) und hinten (Ergebnis) rechnet Python
   (tropfen/core/argonteile.py), es ruft argon_abschnitt() für jede Bahn in einem eigenen Faden auf.
   Bauen: python tools/argon_bauen.py */
typedef unsigned long long u64;
typedef unsigned int u32;
typedef struct { u64 v[128]; } Block;                          /* 1 KiB */

static inline u64 rechts(u64 x, int n) { return (x >> n) | (x << (64 - n)); }
static inline u64 mal(u64 a, u64 b) { return a + b + 2 * (u64)(u32)a * (u32)b; }        /* BlaMka: Blake2b mit einer Multiplikation */

static inline __attribute__((always_inline)) void viertel(u64 *a, u64 *b, u64 *c, u64 *d) {
    *a = mal(*a, *b); *d = rechts(*d ^ *a, 32); *c = mal(*c, *d); *b = rechts(*b ^ *c, 24);
    *a = mal(*a, *b); *d = rechts(*d ^ *a, 16); *c = mal(*c, *d); *b = rechts(*b ^ *c, 63);
}

/* eine Runde über 16 Wörter: v[z], v[z + 1], v[z + s], v[z + s + 1], v[z + 2s] … */
static inline __attribute__((always_inline)) void runde(u64 *v, int s) {
    u64 x[16]; int i;
    for (i = 0; i < 8; i++) { x[2 * i] = v[i * s]; x[2 * i + 1] = v[i * s + 1]; }
    viertel(&x[0], &x[4], &x[8], &x[12]); viertel(&x[1], &x[5], &x[9], &x[13]); viertel(&x[2], &x[6], &x[10], &x[14]); viertel(&x[3], &x[7], &x[11], &x[15]);
    viertel(&x[0], &x[5], &x[10], &x[15]); viertel(&x[1], &x[6], &x[11], &x[12]); viertel(&x[2], &x[7], &x[8], &x[13]); viertel(&x[3], &x[4], &x[9], &x[14]);
    for (i = 0; i < 8; i++) { v[i * s] = x[2 * i]; v[i * s + 1] = x[2 * i + 1]; }
}

/* neu = G(vorher, bezug), beim zweiten Durchgang zusätzlich mit dem alten Inhalt verknüpft */
static void mischen(const Block *vorher, const Block *bezug, Block *neu, int dazu) {
    Block r, z; int i;
    for (i = 0; i < 128; i++) { r.v[i] = vorher->v[i] ^ bezug->v[i]; z.v[i] = dazu ? r.v[i] ^ neu->v[i] : r.v[i]; }
    for (i = 0; i < 8; i++) runde(r.v + 16 * i, 2);            /* acht Zeilen */
    for (i = 0; i < 8; i++) runde(r.v + 2 * i, 16);            /* acht Spalten */
    for (i = 0; i < 128; i++) neu->v[i] = z.v[i] ^ r.v[i];
}

/* a % b ohne Teilen: Alte Handy-Prozessoren haben keinen Befehl dafür, und die Hilfsfunktion des Übersetzers gibt es auf dem Handy nicht */
static u32 rest(u32 a, u32 b) {
    u32 r = 0; int i;
    if (!(b & (b - 1))) return a & (b - 1);
    for (i = 31; i >= 0; i--) { r = r << 1 | (a >> i & 1); if (r >= b) r -= b; }
    return r;
}

static void null(Block *b) { int i; for (i = 0; i < 128; i++) ((volatile u64 *)b->v)[i] = 0; }

/* Einen Abschnitt (ein Viertel) einer Bahn füllen, er hat „laenge“ Blöcke.  teile: Zeiger auf die Stücke zu je 2^bits Blöcken.  art: 0 = d, 1 = i, 2 = id */
__attribute__((visibility("default")))
void argon_abschnitt(Block *const *teile, u32 bits, u32 laenge, u32 bahnen, u32 durchgaenge, u32 art, u32 durchgang, u32 viertel_nr, u32 bahn) {
    const u32 ganz = 4 * laenge, maske = (1u << bits) - 1;
    const int fest = art == 1 || (art == 2 && durchgang == 0 && viertel_nr < 2);        /* Reihenfolge unabhängig vom Geheimnis */
    Block eingabe, adressen, leer; u32 i = 0, j;
#define B(n) (&teile[(n) >> bits][(n) & maske])
    if (fest) {
        null(&eingabe); null(&leer); null(&adressen);
        eingabe.v[0] = durchgang; eingabe.v[1] = bahn; eingabe.v[2] = viertel_nr; eingabe.v[3] = ganz * bahnen; eingabe.v[4] = durchgaenge; eingabe.v[5] = art;
    }
    if (durchgang == 0 && viertel_nr == 0) i = 2;                       /* die ersten beiden Blöcke stehen schon da */
    for (j = i; j < laenge; j++) {
        const u32 ort = viertel_nr * laenge + j, vor = ort ? ort - 1 : ganz - 1; u64 zufall; u32 bezug_bahn, flaeche, x;
        Block *neu = B(bahn * ganz + ort); const Block *vorher = B(bahn * ganz + vor);
        if (fest) {
            if (j % 128 == 0 || j == i) { eingabe.v[6]++; mischen(&leer, &eingabe, &adressen, 0); mischen(&leer, &adressen, &adressen, 0); }
            zufall = adressen.v[j % 128];
        } else zufall = vorher->v[0];
        bezug_bahn = durchgang == 0 && viertel_nr == 0 ? bahn : rest((u32)(zufall >> 32), bahnen);
        /* so viele Blöcke sind schon fertig und dürfen benutzt werden */
        flaeche = (durchgang == 0 ? viertel_nr : 3) * laenge;
        if (bezug_bahn == bahn) flaeche += j - 1; else if (j == 0) flaeche -= 1;
        x = (u32)(((u64)(u32)zufall * (u32)zufall) >> 32); x = flaeche - 1 - (u32)(((u64)flaeche * x) >> 32);
        if (durchgang) { x += (viertel_nr + 1) % 4 * laenge; if (x >= ganz) x -= ganz; }
        mischen(vorher, B(bezug_bahn * ganz + x), neu, durchgang != 0);
    }
    if (fest) { null(&adressen); null(&eingabe); }
#undef B
}

/* Stücke überschreiben, bevor sie zurückgegeben werden */
__attribute__((visibility("default")))
void argon_leeren(Block *const *teile, u32 anzahl, u32 je_teil) {
    u32 i, j; for (i = 0; i < anzahl; i++) for (j = 0; j < je_teil; j++) null(&teile[i][j]);
}
