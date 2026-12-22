"""3.9.7 (Grok C-17): Tropfen-Muster – eigene Mustersprache in linearer Zeit (tropfen/data/muster.py).

1. Vergleich mit Pythons „re“ als Orakel: 3000 Zufallsmuster × Texte, in dem Bereich, in dem beide dasselbe bedeuten
   (ASCII-Text ohne Zeilenumbruch, keine leer-wiederholbaren Gruppen): erster Treffer ab jeder Stelle + alle Gruppen.
2. Feste Fälle mit erwartetem Ergebnis: Unicode (Umlaute, ß/ẞ, Emoji als EIN Zeichen), \\b mit Umlauten, groß/klein,
   „so wenig wie möglich“, leere Treffer beim Ersetzen (wie JavaScript), $ nur am Textende, Fehlermeldungen.
3. Kein Einfrieren: „\\s+$“, „(a+)+$“, „(a|aa)*b“ … auf 200 000 Zeichen – linear; die Schrittgrenze greift
   (gleiche Stelle wie in JavaScript).
4. Schreibt die gemeinsamen Prüfwerte tests/vectors/muster.json (JavaScript prüft sie in discord/test/muster397.mjs);
   TROPFEN_VEKTOREN_NEU=1 erzeugt sie neu, sonst müssen sie gleich bleiben."""
import json, os, random, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from tropfen.data.muster import Muster, MusterFehler, MusterZuAufwendig, SCHRITTE_JE_ANWENDUNG
fails = 0
T0 = time.time()


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n + f"   [{time.time() - T0:.1f}s]", flush=True)
    fails += not c


# ---------------------------------------------------------------- 1. Orakel: Pythons re
rnd = random.Random(397)
ZEICHEN = "abc1 _"


def atom(tiefe):
    w = rnd.random()
    if tiefe < 2 and w < 0.18:
        inner = muster(tiefe + 1)
        return ("(?:" if rnd.random() < 0.4 else "(") + inner + ")"
    if w < 0.30: return rnd.choice(["[ab]", "[^a]", "[a-c1]", "[^ _]", "[_1]"])
    if w < 0.40: return rnd.choice(["\\d", "\\w", "\\s", "\\D", "\\W", "\\S", "."])
    if w < 0.46: return rnd.choice(["^", "$", "\\b", "\\B"])
    return rnd.choice("abc1_") if rnd.random() < 0.9 else "\\ "


def _leer(n):
    """Kann der Knoten irgendwo leer passen? Anker (^ $ \\b \\B) zählen als leer."""
    art = n[0]
    if art in ("zeichen", "kurz", "klasse", "beliebig"): return False
    if art == "pruefe": return True
    if art == "folge": return all(_leer(t) for t in n[1])
    if art == "oder": return any(_leer(t) for t in n[1])
    if art == "gruppe": return _leer(n[2])
    if art == "wdh": return n[2] == 0 or _leer(n[1])
    raise AssertionError(art)


def nullbar(a):
    """Kann das Atom (an irgendeiner Stelle) leer passen? Dann nicht wiederholen: bei leeren Wiederholungen merkt sich
       Pythons re die Gruppe, JavaScript und Tropfen nicht – das ist kein gemeinsamer Bereich fürs Orakel."""
    from tropfen.data.muster import _Zerleger
    try:
        return _leer(_Zerleger(a).ganz())
    except MusterFehler:
        return True


def stueck(tiefe):
    a = atom(tiefe)
    if a in ("^", "$", "\\b", "\\B") or nullbar(a) or rnd.random() < 0.55: return a
    q = rnd.choice(["*", "+", "?", "{2}", "{1,3}", "{0,2}", "{2,}"])
    return a + q + ("?" if rnd.random() < 0.3 else "")


def muster(tiefe=0):
    teile = ["".join(stueck(tiefe) for _ in range(rnd.randint(1, 4))) for _ in range(rnd.randint(1, 3 if tiefe < 2 else 1))]
    return "|".join(teile)


faelle = abweichungen = 0
beispiel = None
for _ in range(3000):
    m = muster()
    try:
        tm = Muster(m)
    except MusterFehler:
        continue
    rx = re.compile(m)
    for _ in range(3):
        t = "".join(rnd.choice(ZEICHEN) for _ in range(rnd.randint(0, 14)))
        if not t and "\\B" in m: continue                  # Python bis 3.13: \B passt nie im leeren Text (Sonderfall);
                                                            # Tropfen wie JavaScript und Python 3.14: passt (fester Fall unten)
        for pos in range(len(t) + 1):
            faelle += 1
            r = rx.search(t, pos)
            g = tm.suche(t, pos)
            erw = None if r is None else [x for i in range(rx.groups + 1) for x in r.span(i)]
            if erw != g:
                abweichungen += 1
                if beispiel is None: beispiel = (m, t, pos, erw, g)
ok(abweichungen == 0 and faelle > 20000, f"Orakel: {faelle} Suchen gleich wie Pythons re (Treffer + alle Gruppen)"
   + (f" – erste Abweichung {beispiel}" if beispiel else ""))

# ---------------------------------------------------------------- 2. feste Fälle (auch für JavaScript)
F = [  # (muster, groß/klein egal, text, vorlage, ergebnis)
    (r"\s+$", False, "Hallo   ", "", "Hallo"),
    (r"\s+$", False, "a \n", "", "a"),
    ("$", False, "a\n", "-", "a\n-"),                                  # $ nur am Textende (Python re: auch vor \n)
    ("x*", False, "abxd", "-", "-a-b--d-"),
    ("|b", False, "b", "-", "-b-"),                                    # leere Treffer wie JavaScript
    ("a*?", False, "aa", "-", "-a-a-"),
    (r"\bfoo\b", False, "foo foobar Füße foo", "[\\0]", "[foo] foobar Füße [foo]"),
    (r"\b\w+\b", False, "Grüße aus Köln", "<\\0>", "<Grüße> <aus> <Köln>"),   # Umlaute sind Wortzeichen
    (r"(\w+) (\w+)", False, "hallo welt grüße dich", r"\2 \1", "welt hallo dich grüße"),
    ("straße", True, "STRASSE Straße STRAẞE", "X", "STRASSE X X"),        # ß = ẞ, aber nicht SS
    ("[a-z]+", True, "ÄBC abc ABC", "_", "Ä_ _ _"),
    (".", False, "a😀b", "<\\0>", "<a><😀><b>"),                         # Emoji = EIN Zeichen
    ("😀+", False, "x😀😀y", "!", "x!y"),
    (r"\d{2,3}", False, "1 12 1234 98765", "#", "1 # #4 ##"),
    (r"(a)|(b)", False, "ab", r"[\1|\2]", "[a|][|b]"),
    (r"(?:(a)|b)+", False, "ab", r"<\1>", "<a>"),
    (r"\u00e4\x41", False, "äA ä", "ok", "ok ä"),
    (r"\B", False, "", "!", "!"),                                    # leerer Text: keine Wortgrenze, also \B
    (r"\B", False, "ab", "|", "a|b"),
    (r"[\]\-]+", False, "a]-]b", "_", "a_b"),
    (r"\.\*\(\)\[\]\{\}\|\?\+\^\$\\", False, r"x.*()[]{}|?+^$\y", "!", "x!y"),
    (r"[\s\d]+", False, "a 1\u00a0\u20032b", "_", "a_b"),
    (r"\S+", False, "\u3000eins\u2003zwei\ufeff", "<\\0>", "\u3000<eins>\u2003<zwei>\ufeff"),
    ("(dl|do|db)(\\d)([a-z]{2,3})\\b", True, "Gruß an DL1ABC und do2xy, nicht db3abcd", r"\1\2\3 (Rufzeichen)",
     "Gruß an DL1ABC (Rufzeichen) und do2xy (Rufzeichen), nicht db3abcd"),
]
for m, ic, t, v, erw in F:
    r = Muster(m, ic).ersetze(v, t)
    ok(r == erw, f"fest: {m!r} auf {t!r} -> {r!r}")
FEHLER = ["(a", "a)", "[", "[]", "a**", "*a", "(?=a)", "(?<=a)b", "(?P<n>a)", "(?i)a", r"\1", "a{3,2}", "a{", r"\q", r"\p{L}",
          "a{1001}", "x{1000}{2}", "^*", r"\xZZ", r"\ud800", "(" * 10 + ")" * 10, "a" * 0 + "(a)(b)(c)(d)(e)(f)(g)(h)(i)(j)",
          "[z-a]", r"[a-\d]", "]", "}", "a{2,1001}", "(?:a{1000}){5}", "b" * 1 + "\\"]
for m in FEHLER:
    try:
        Muster(m); r = "kein Fehler"
    except MusterFehler as e:
        r = str(e)
    ok(r.startswith("Muster"), f"Fehler erkannt: {m!r} -> {r}")

# ---------------------------------------------------------------- 3. kein Einfrieren
for m, t in ((r"\s+$", " " * 200_000 + "x"), ("(a+)+$", "a" * 200_000 + "!"), ("(a|aa)*b", "a" * 200_000),
             (r"(\w+\s?)+$", "wort " * 40_000 + "!"), ("a+b", "a" * 200_000)):
    t0 = time.time()
    try:
        r = Muster(m).ersetze("", t); was = f"{len(r)} Zeichen"
    except MusterZuAufwendig:
        was = "Schrittgrenze"
    dt = time.time() - t0
    ok(dt < 15, f"linear: {m!r} auf {len(t)} Zeichen in {dt:.2f} s ({was})")
t0 = time.time()
try:
    Muster("[ab]{0,1000}c").ersetze("", "ab" * 5000); r = "durch"
except MusterZuAufwendig:
    r = "Schrittgrenze"
ok(r == "Schrittgrenze" and time.time() - t0 < 20, f"Schrittgrenze ({SCHRITTE_JE_ANWENDUNG} Schritte) greift bei 1000 gleichzeitigen "
   f"Möglichkeiten je Zeichen ({time.time() - t0:.1f} s) – nie endlos")
GRENZE = [("[ab]{0,40}c", "ab" * 300, 20000), ("(a|b|ab)*c", "ab" * 3000, 50000), ("x*y", "x" * 1000, 50000)]
for m, t, b in GRENZE:
    budget = [b]
    try:
        Muster(m).ersetze("", t, budget); r = ("durch", budget[0])
    except MusterZuAufwendig:
        r = ("Schrittgrenze", budget[0])
    ok(True, f"Schrittgrenze {b} bei {m!r}: {r}")

# ---------------------------------------------------------------- 4. gemeinsame Prüfwerte für JavaScript
def grenz_fall(m, t, b):
    budget = [b]
    try:
        r = Muster(m).ersetze("", t, budget); return {"ergebnis": r, "rest": budget[0]}
    except MusterZuAufwendig:
        return {"zu_aufwendig": True}


vek = {"format": "tropfen-muster-vektoren", "v": 1,
       "faelle": [{"muster": m, "ic": ic, "text": t, "vorlage": v, "ergebnis": e} for m, ic, t, v, e in F],
       "fehler": FEHLER,
       "grenze": [dict({"muster": m, "text": t, "budget": b}, **grenz_fall(m, t, b)) for m, t, b in GRENZE]}
rnd2 = random.Random(9397)
zufall = []
for _ in range(400):
    m = muster()
    try: tm = Muster(m, rnd2.random() < 0.3)
    except MusterFehler: continue
    t = "".join(rnd2.choice("abcABC1 _äÄßẞ😀\u00a0") for _ in range(rnd2.randint(0, 16)))
    zufall.append({"muster": m, "ic": tm.ic, "text": t, "vorlage": "<\\0|\\1>", "ergebnis": tm.ersetze("<\\0|\\1>", t)})
vek["zufall"] = zufall
vp = os.path.join(HERE, "vectors", "muster.json")
if os.environ.get("TROPFEN_VEKTOREN_NEU") or not os.path.exists(vp):
    json.dump(vek, open(vp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("  Prüfwerte geschrieben:", vp)
alt = json.load(open(vp, encoding="utf-8"))
ok(alt == json.loads(json.dumps(vek, ensure_ascii=False)), f"Prüfwerte unverändert (tests/vectors/muster.json: {len(F)} feste, "
   f"{len(zufall)} zufällige, {len(GRENZE)} Schrittgrenzen)")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
