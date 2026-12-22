"""3.9.7: S1 für Daten (tropfen/core/s1daten.py) – die echten vier S1-Schritte (1a–1d) mit Tropfens Alphabet.

Prüft gegen eine LANGSAME Nachbildung, die jeden Schritt einzeln so rechnet wie Text-S1 (Lexikon, Permutation,
Digraph, Feistel je Digraph, Spalten-Transposition wie _1d_apply, Maske je Paar) – so ist sicher, dass die schnelle
Fassung (Tabelle, Slices, Ganzzahl-Rechnung) genau dasselbe tut. Dazu Hin-und-zurück, gleiche Länge, Abhängigkeit von
Schlüssel/Kontext/Abschnitt, Laufwerks-Sektoren und feste Prüfwerte (tests/vectors/s1daten.json, auch für JS)."""
import hashlib, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from tropfen.core import s1daten as S
from tropfen.core.primitives import KeyStream, _lp, hkdf_sha512
from tropfen.core.s1 import DIGIT_ALPHA, LETTER_ALPHA, QWERTZ
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c

A = S.ALPHABET_DATEN
ok(len(A) == 256 and len(set(A)) == 256 and A[:40] == "".join(LETTER_ALPHA) + "".join(DIGIT_ALPHA)
   and A[40:66] == "".join(QWERTZ) and "अ" in A and "的" in A and "ア" in A and "а" in A and "א" in A and "ا" in A,
   "Datenalphabet: 256 Zeichen – zuerst die 40 S1-Symbole und QWERTZ, dann Hiragana, Katakana, Kyrillisch, Hebräisch, "
   "Hindi, Arabisch, Chinesisch")
ok(sorted(S.LEXIKON) == list(range(256)) and S.LEXIKON != bytes(range(256)), "1a Lexikon: feste Zuordnung Zeichen → Nummer")


def langsam_ver(root, kontext, data, abschnitt):
    """Jeder Schritt einzeln, wie Text-S1 (nur Alphabet 256/16 statt 40/26, ohne Füllpaare)."""
    sub = lambda lab: hkdf_sha512(root, S.S1D_CONTEXT, _lp(S.S1D_CONTEXT, lab, kontext), 32)
    perm = list(range(256)); KeyStream(sub(b"1b-perm")).shuffle(perm)
    dg = list(range(256)); KeyStream(sub(b"1c-digraph")).shuffle(dg)
    kf = KeyStream(sub(b"1d-feistel")); F = [[kf.randbelow(16) for _ in range(16)] for _ in range(10)]
    zeichen = [A[b] for b in data]                                         # Daten als Zeichen des Alphabets
    lex = [S.LEXIKON[A.index(ch)] for ch in zeichen]                        # 1a
    p = [perm[x] for x in lex]                                              # 1b
    paare = [(S.HALB[dg[x] >> 4], S.HALB[dg[x] & 15]) for x in p]           # 1c: Digraph aus dem Halbalphabet
    real = []
    for a, b in paare:                                                      # 1d Feistel über Z16
        L, R = S.HALB.index(a), S.HALB.index(b)
        for Fr in F:
            L, R = R, (L + Fr[R]) % 16
        real.append((L, R))
    n = len(real)
    ks = KeyStream(sub(b"1d-transpo"), f"abschnitt={abschnitt.hex()}|n={n}")
    cols = 5 + ks.randbelow(8); rows = (n + cols - 1) // cols; full = n % cols or cols
    pm = list(range(cols)); ks.shuffle(pm)
    heights = [rows if c < full else rows - 1 for c in range(cols)]
    real = [real[r * cols + c] for c in pm for r in range(heights[c])]       # wie _1d_apply
    mk = KeyStream(sub(b"1d-mask"), f"abschnitt={abschnitt.hex()}").take(n)
    return bytes((((L + (m >> 4)) % 16) << 4) | ((R + (m & 15)) % 16) for (L, R), m in zip(real, mk))


root, kontext = bytes(range(32)), b"test-kontext"
X = S.S1Daten(root, kontext)
gleich = True
for n in list(range(0, 70)) + [127, 128, 255, 256, 511, 512, 1000, 4096]:
    d = hashlib.shake_256(b"daten%d" % n).digest(n) if n else b""
    ab = (n * 7919).to_bytes(8, "big")
    if X.verschluesseln(d, ab) != langsam_ver(root, kontext, d, ab) or X.entschluesseln(X.verschluesseln(d, ab), ab) != d:
        gleich = False; print("  abweichend bei n =", n); break
ok(gleich, "schnelle Fassung = langsame Schritt-für-Schritt-Fassung (1a–1d) und hin und zurück, Längen 0–69 … 4096")
d = bytes(4096)
c = X.verschluesseln(d, b"\0" * 8)
ok(len(c) == 4096 and c != d and len(set(c)) > 8, "gleiche Länge; Nullen werden zu gemischten Bytes (Maske je Abschnitt)")
ok(X.verschluesseln(d, b"\0" * 7 + b"\1") != c and S.S1Daten(root, b"anders").verschluesseln(d, b"\0" * 8) != c
   and S.S1Daten(bytes(range(1, 33)), kontext).verschluesseln(d, b"\0" * 8) != c,
   "anderer Abschnitt, Kontext oder Schlüssel → anderes Ergebnis")
ok(sorted(X.T) == list(range(256)) and X.T != bytes(range(256)), "Tabelle 1a–1d ist eine echte Vertauschung der 256 Zeichen")
probe = bytes(range(256)) * 2
c1 = X.verschluesseln(probe, b"x")
ok(sorted(c1) != sorted(probe), "Maske verändert die Häufigkeiten (nicht nur eine Vertauschung)")
bs = 512
lw = hashlib.shake_256(b"laufwerk").digest(bs * 9)
enc = X.sektoren_ver(lw, 1000, bs)
ok(X.sektoren_ent(enc, 1000, bs) == lw and enc[:bs] == X.verschluesseln(lw[:bs], (1000).to_bytes(8, "big"))
   and enc[bs:2 * bs] != X.verschluesseln(lw[bs:2 * bs], (1000).to_bytes(8, "big")),
   "Laufwerk: jeder Sektor eigener Abschnitt (Sektornummer), hin und zurück")
# feste Prüfwerte (Python = JS)
vp = os.path.join(HERE, "vectors", "s1daten.json")
faelle = [{"root": root.hex(), "kontext": kontext.hex(), "abschnitt": ab.hex(), "klar": hashlib.shake_256(b"v%d" % n).digest(n).hex()}
          for n, ab in ((0, b"a"), (1, b"b"), (5, b"c"), (13, b"\0" * 8), (64, b"\1" * 8), (300, b"d"), (4096, (7).to_bytes(8, "big")))]
for f in faelle:
    f["geheim"] = S.S1Daten(bytes.fromhex(f["root"]), bytes.fromhex(f["kontext"])).verschluesseln(
        bytes.fromhex(f["klar"]), bytes.fromhex(f["abschnitt"])).hex()
if os.environ.get("TROPFEN_VEKTOREN_NEU") or not os.path.exists(vp):
    os.makedirs(os.path.dirname(vp), exist_ok=True)
    json.dump({"was": "S1 für Daten (3.9.7) – Prüfwerte", "lexikon": S.LEXIKON.hex(), "faelle": faelle}, open(vp, "w"), indent=1)
alt = json.load(open(vp))
ok(alt["faelle"] == faelle and alt["lexikon"] == S.LEXIKON.hex(), "feste Prüfwerte unverändert (tests/vectors/s1daten.json)")
t0 = time.time(); big = os.urandom(4 << 20)
e = b"".join(X.verschluesseln(big[i:i + 65536], i.to_bytes(8, "big")) for i in range(0, len(big), 65536))
t1 = time.time()
r = b"".join(X.entschluesseln(e[i:i + 65536], i.to_bytes(8, "big")) for i in range(0, len(e), 65536))
t2 = time.time()
ok(r == big, f"4 MiB in 64-KiB-Blöcken: {4 / (t1 - t0):.0f} MB/s ver, {4 / (t2 - t1):.0f} MB/s ent")
# mehrere Threads gleichzeitig mit verschiedenen Längen (Direktverbindung + Datei-Auftrag + Laufwerk in einem Programm):
# jedes Ergebnis muss stimmen – die Masken-Zwischenablage darf nie die Länge eines anderen Threads liefern
import threading
fehler_threads = []
def _arbeit(laenge, runden=150):
    d = os.urandom(laenge)
    soll = X.verschluesseln(d, b"thread")
    for _ in range(runden):
        if X.verschluesseln(d, b"thread") != soll or X.entschluesseln(soll, b"thread") != d:
            fehler_threads.append(laenge); return
th = [threading.Thread(target=_arbeit, args=(n,)) for n in (512, 4096, 32768, 1000, 77, 65536)]
for t in th: t.start()
for t in th: t.join()
ok(not fehler_threads, "6 Threads gleichzeitig mit verschiedenen Längen: alle Ergebnisse richtig " + str(fehler_threads))
# (Grok L-08) viele Sektoren zusammen = Sektor für Sektor, mit und ohne numpy; Spalten direkt = über den Strom
import random as _rd, struct as _st
from tropfen.core import s1daten as _M
from tropfen.core.primitives import KeyStream as _KS
_r, _gut, _np_alt = _rd.Random(8), True, _M._np
for _ in range(60):
    _bs = _r.choice([16, 32, 512, 4096, 700]); _s = _r.choice([0, _r.randrange(1 << 40), (1 << 64) - 9])
    _d = _r.randbytes(_bs * _r.randrange(1, 8) + (_r.randrange(_bs) if _r.random() < .2 else 0)); _M._np = _r.choice([None, _np_alt])
    _y = _M.S1Daten(_r.randbytes(32), b"x"); _c = _y.sektoren_ver(_d, _s, _bs)
    _gut &= _c == b"".join(_y.verschluesseln(_d[i:i + _bs], _st.pack(">Q", _s + i // _bs)) for i in range(0, len(_d), _bs))
    _gut &= _y.sektoren_ent(_c, _s, _bs) == _d and _y._spalten(_bs, b"ab") == _y._spalten_strom(_bs, f"abschnitt={b'ab'.hex()}|n={_bs}")
    _a, _b, _n = _KS(b"k" * 32, "l"), _KS(b"k" * 32, "l"), [_r.randrange(0, 700) for _ in range(5)]
    _gut &= b"".join(_a.take(m) for m in _n) == _b.take(sum(_n))
_M._np = _np_alt
ok(_gut, "Laufwerke: alle Sektoren einer Anfrage zusammen gerechnet = Sektor für Sektor (mit und ohne numpy)")
t0 = time.time(); X.sektoren_ver(big[:1 << 20], 0, 4096); t1 = time.time()
print(f"  Laufwerk (4096er-Sektoren): {1 / (t1 - t0):.0f} MB/s")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
