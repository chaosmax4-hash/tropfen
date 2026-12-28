/* Für tests/test_argonteile397.py: lädt die fertige libtropfenargon.so (32 Bit) wie Android und rechnet damit – unter qemu-arm oder direkt als i386-Programm.
   Aufruf: argon_lader <bibliothek> <bahnen> <laenge> <durchgaenge> <art>    Eingabe: je Bahn die ersten zwei Blöcke.  Ausgabe: je Bahn der letzte Block. */
#include <elf.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
typedef void (*Abschnitt)(void *const *, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned);
typedef void (*Leeren)(void *const *, unsigned, unsigned);
int main(int n, char **a) {
    static char d[1 << 20]; FILE *f; Elf32_Ehdr *e = (void *)d; Elf32_Phdr *p; char *basis; unsigned i, bahnen, laenge, t, art, ganz, anzahl, v, w; void *ab = 0, *le = 0, **teile;
    if (n != 6 || !(f = fopen(a[1], "rb")) || fread(d, 1, sizeof d, f) < 100) return 2;
    basis = mmap(0, 1 << 20, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); p = (void *)(d + e->e_phoff);
    for (i = 0; i < e->e_phnum; i++) if (p[i].p_type == PT_LOAD) memcpy(basis + p[i].p_vaddr, d + p[i].p_offset, p[i].p_filesz);
    for (i = 0; i < e->e_phnum; i++) if (p[i].p_type == PT_DYNAMIC) {
        Elf32_Dyn *y = (void *)(basis + p[i].p_vaddr); Elf32_Sym *s = 0; char *txt = 0; Elf32_Word *h = 0; Elf32_Rel *r = 0; unsigned rn = 0;
        for (; y->d_tag; y++) switch (y->d_tag) { case DT_SYMTAB: s = (void *)(basis + y->d_un.d_ptr); break; case DT_STRTAB: txt = basis + y->d_un.d_ptr; break;
            case DT_HASH: h = (void *)(basis + y->d_un.d_ptr); break; case DT_REL: r = (void *)(basis + y->d_un.d_ptr); break; case DT_RELSZ: rn = y->d_un.d_val / sizeof *r; break;
            case DT_NEEDED: case DT_TEXTREL: case DT_JMPREL: return 3; }
        for (w = 0; w < rn; w++) { if (ELF32_R_TYPE(r[w].r_info) != 23 && ELF32_R_TYPE(r[w].r_info) != 8) return 4; *(unsigned *)(basis + r[w].r_offset) += (unsigned)basis; }   /* nur RELATIVE */
        for (w = 1; h && w < h[1]; w++) { if (!s[w].st_shndx) return 5; if (!strcmp(txt + s[w].st_name, "argon_abschnitt")) ab = basis + s[w].st_value; if (!strcmp(txt + s[w].st_name, "argon_leeren")) le = basis + s[w].st_value; }
    }
    if (!ab || !le) return 6;
    __builtin___clear_cache(basis, basis + (1 << 20));
    bahnen = atoi(a[2]); laenge = atoi(a[3]); t = atoi(a[4]); art = atoi(a[5]); ganz = 4 * laenge; anzahl = (bahnen * ganz + 1023) / 1024; teile = malloc(anzahl * sizeof *teile);
    for (i = 0; i < anzahl; i++) if (!(teile[i] = calloc(1024, 1024))) return 7;
#define ORT(k) ((char *)teile[(k) / 1024] + (k) % 1024 * 1024)
    for (w = 0; w < bahnen; w++) for (i = 0; i < 2; i++) if (fread(ORT(w * ganz + i), 1024, 1, stdin) != 1) return 8;
    for (i = 0; i < t; i++) for (v = 0; v < 4; v++) for (w = 0; w < bahnen; w++) ((Abschnitt)ab)(teile, 10, laenge, bahnen, t, art, i, v, w);
    for (w = 0; w < bahnen; w++) fwrite(ORT(w * ganz + ganz - 1), 1024, 1, stdout);
    ((Leeren)le)(teile, anzahl, 1024);
    for (i = 0; i < anzahl; i++) for (w = 0; w < 1 << 20; w++) if (((char *)teile[i])[w]) return 9;
    return 0;
}
