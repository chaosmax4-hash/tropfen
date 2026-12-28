"""3.9.7: Die Handy-App läuft auch auf alten Handys. (1) Ihre Seite (android/…/web) benutzt nur, was eine „Android System WebView“ ab 58 kennt – was neuer ist, muss
nachgerüstet sein (tk.js, tk.css „ohne-gap“). Gefunden im Emulator mit Android 11: „replaceChildren is not a function“, das Fenster blieb leer. (2) numpy bekommt
Platznummern als intp: Auf 32-Bit-Handys (numpy 1) scheiterte sonst der Funk-Dekodierer und mit ihm Ton-Dateien und Live-Funk. (3) Meldet sich die Seite beim Start
mehrmals, schickt Python trotzdem nur ein Bild.  Aufruf: python tests/test_altehandys397.py"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, ".."); sys.path.insert(0, ROOT)
WEB = os.path.join(ROOT, "android", "app", "src", "main", "assets", "web"); fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


lies = lambda *t: open(os.path.join(*t), encoding="utf-8").read()
js = re.sub(r"/\*.*?\*/", "", lies(WEB, "tk.js"), flags=re.S); js = "\n".join(re.sub(r"(^|\s)//.*$", "", z) for z in js.split("\n"))
NEU = {r"\?\?": "80", r"\?\.(?!\d)": "80", r"\|\|=|&&=|\?\?=": "85", r"\bcatch\s*\{": "66", r"\basync\b|\bawait\b": "55", r"\{\s*\.\.\.|,\s*\.\.\.\w+\s*\}": "60", r"\(\?<": "62",
       r"\.(replaceAll|at|flat|flatMap|matchAll|findLast|findLastIndex|toSorted|toReversed|toSpliced|with)\(": "69–110", r"Object\.(fromEntries|hasOwn|groupBy)": "73",
       r"\b(structuredClone|queueMicrotask|globalThis|AbortSignal|IntersectionObserver)\b": "58–98", r"\.(padStart|padEnd|trimStart|trimEnd)\(": "57–66", r"\bimport\s*\(|\bexport\b": "61",
       r"\d_\d": "75", r"\.(allSettled|any|finally)\(": "63–85", r"\.(showPicker|checkVisibility|toggleAttribute|requestSubmit)\(": "69–121"}
da = [(m[0], js[:m.start()].count("\n") + 1, v) for x, v in NEU.items() for m in re.finditer(x, js)]
ok(not da, f"tk.js: nichts, was erst neuere Handys kennen (Fundstelle, Zeile, ab WebView) {da[:5]}")
ok(js.count("replaceChildren") > 1 and "if (!Element.prototype.replaceChildren)" in js, "tk.js: replaceChildren (erst ab 86) ist nachgerüstet")
css = re.sub(r"/\*.*?\*/", "", lies(WEB, "tk.css"), flags=re.S); regeln = [(a.strip(), b) for a, b in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]
schlecht = [a[-60:] for a, b in regeln if re.search(r"\binset\s*:|aspect-ratio|\b\d+(?:dvh|svh|lvh|cqw)\b|color-mix|(?<![a-z-])(?:width|height|max-width|margin|padding)\s*:[^;]*\b(?:min|max|clamp)\(", b) or re.search(r":(?:is|where|has)\(|@layer|@container", a)]
ok(not schlecht, f"tk.css: keine Angaben, ohne die ein altes Handy die Seite falsch zeigt {schlecht[:4]}")
abstand = {x for a, b in regeln if re.search(r"(?<!row-)(?<!column-)\bgap\s*:", b) and "grid" not in a for x in re.findall(r"[.#][\w-]+", a.split(",")[0])[:1]}
ersatz = " ".join(a for a, _b in regeln if ".ohne-gap" in a) + " .k-Fluss .k-Reiter .tknb-tabs"                                      # die beiden macht tk.js; Reiter eines Notebooks haben eigenen Rand
ok(abstand and not [x for x in abstand if x not in ersatz], f"tk.css: jeder Abstand in einer Zeile hat einen Ersatz für WebViews vor 84 {[x for x in abstand if x not in ersatz]}")
start = lies(WEB, "index.html"); teil = re.search(r"<script>(.*?)</script>", start, re.S)
ok(teil and start.index("<script>") < start.index('src="tk.js"') and not re.search(r"=>|\blet\b|\bconst\b|`", teil[1]) and all(f"{s}: [" in teil[1] for s in ("de", "en", "zh", "ja")), "Startseite: der Satz für viel zu alte Anzeigen, in alter Schreibweise und vier Sprachen")
java = lies(ROOT, "android", "app", "src", "main", "java", "de", "tropfen", "app", "MainActivity.java")
ok(len(re.findall(r'evaluateJavascript\("(?!window\.\w+ (?:&&|\?) )', java)) == 0, "Java ruft nur auf, was die Seite schon kennt")

# ---------------------------------------------------------------- 32 Bit
# Auf 64 Bit sind int64 und intp dasselbe – hier hilft nur der Blick in den Quelltext. Gerechnet wird es mit echtem 32-Bit-Python (numpy 1.26 für win32).
quelle = lies(ROOT, "tropfen", "audio", "ldpc.py")
ok("ev = np.array(ev, dtype=np.intp); ec = np.array(ec, dtype=np.intp)" in quelle, "Funk-Dekodierer: Platznummern als intp")

# ---------------------------------------------------------------- Start
sys.path.insert(0, os.path.join(ROOT, "android", "app", "src", "main", "python"))
from tkweb import core                                                                         # noqa: E402
bilder = []; core.reset() if hasattr(core, "reset") else None
core.RT.transport = type("T", (), {"send": lambda _s, t: bilder.append(t)})(); gemeldet = []; core.RT.on_hello = lambda: gemeldet.append(1)
core.RT.incoming.extend(['{"t":"hello","w":1,"h":1}', '{"t":"wach"}', '{"t":"hello","w":2,"h":2}', "kaputt", '{"t":"hello","w":412,"h":915}'])
import contextlib, io                                                                          # noqa: E402
with contextlib.redirect_stderr(io.StringIO()): core.step(0)
ok(len(gemeldet) == 1 and sum('"op":"reset"' in b for b in bilder) == 1 and core.RT.client["w"] == 412, f"drei Meldungen der Seite: ein Bild, mit den letzten Maßen ({len(gemeldet)}, {len(bilder)})")
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
