"""3.9.7 (Grok C-24): Übersetzen mit Vorlagen („Partition {0} auf {1}“) durch Textsuche statt 630 regulärer Ausdrücke.

Nachweis: für ALLE Vorlagen der Sprachdatei und Tausende erzeugte Texte (gefüllt, abgeschnitten, verlängert, mit den
festen Teilen selbst als Wert, mit Zeilenumbrüchen und Emoji) kommt dieselbe Zerlegung heraus wie mit dem Ausdruck
muster(k); lange Texte kosten Millisekunden statt Sekunden und füllen den Zwischenspeicher nicht.
Mit --json gibt das Skript [[Text, Übersetzung], …] für den Vergleich mit JavaScript aus (discord/test/vorlagen397.mjs).
Aufruf: python3 tests/test_vorlagen397.py"""
import json, os, random, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
import tropfen.i18n as I
TEXTE = json.load(open(os.path.join(HERE, "..", "tropfen", "i18n", "en.json"), encoding="utf-8"))["texte"]
VOR = [k for k, v in TEXTE.items() if re.search(r"\{\d+\}", k) and v]
ANF = [k for k, v in TEXTE.items() if v and "{" not in k and k.endswith((" ", ":"))]
WERTE = ["x", "7", "Anna", "C:\\Ordner\\datei.txt", "12,5", "a b", "Datei nicht gefunden: x", "😀", "zwei\nZeilen", " ", "{0}", "", "ß–„“",
         "Schlüsselbund ist kein gültiges JSON."]


def texte(r, je):
    """Je Vorlage einige Texte – auch solche, in denen die festen Teile mehrfach vorkommen oder fehlen."""
    for k in VOR:
        teile = [t for t in re.split(r"\{\d+\}", k) if t]
        for _ in range(je):
            w = {}
            s = re.sub(r"\{(\d+)\}", lambda m: w.setdefault(m.group(1), r.choice(WERTE + teile) + r.choice(["", r.choice(teile), " z"])), k)
            art = r.randrange(6)
            if art == 1: s = s[:r.randrange(len(s) + 1)]
            elif art == 2: s += r.choice([" ", ".", "\n", "x"] + teile)
            elif art == 3: s = r.choice(teile) + s
            elif art == 4 and len(s) > 4:
                i = r.randrange(len(s)); s = s[:i] + r.choice(teile) + s[i:]
            yield s
    for k in ANF:                                            # bekannte Anfänge: mit Wert, mit Meldung, mehrzeilig
        for _ in range(je): yield k + r.choice(WERTE + VOR) + r.choice(["", "", "\n" + r.choice(VOR), " z"])


if __name__ == "__main__" and "--json" in sys.argv:
    I.set_language("en")
    print(json.dumps([[s, I.t(s)] for s in texte(random.Random(24), 3)], ensure_ascii=False)); sys.exit(0)

fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


r = random.Random(397)
alt = [(I.Vorlage(k, TEXTE[k]), re.compile(I.muster(k), re.S), k) for k in VOR]
proben = list(texte(r, 7)); n = treffer = 0; falsch = []
for s in proben:
    for vl, rx, k in r.sample(alt, 25) + [a for a in alt if s.startswith(a[0].teile[0]) and s.endswith(a[0].teile[-1])][:25]:
        m = rx.fullmatch(s)
        soll = {a[1:]: b for a, b in m.groupdict().items()} if m else None
        ist = vl.passt(s); n += 1; treffer += soll is not None
        if ist != soll: falsch.append((k[:60], s[:80], soll, ist))
ok(not falsch and treffer > 2000, f"{n} Vergleiche ({len(VOR)} Vorlagen, {treffer} Treffer): Zerlegung genau wie der reguläre Ausdruck {falsch[:2] or ''}")
v2 = I.Vorlage("{0}: geht, auf {0}: auch", "x")
ok(v2.passt("D: geht, auf D: auch") == {"0": "D"} and v2.passt("D: geht, auf E: auch") is None, "derselbe Platzhalter zweimal: beide Stellen müssen gleich sein")
v3 = I.Vorlage("{0}{1}!", "x")
ok(v3.passt("ab!") == {"0": "a", "1": "b"} and v3.passt("a!") is None and v3.passt("!") is None, "zwei Platzhalter direkt nebeneinander, zu kurze Texte")

I.set_language("en")
for laenge in (20_000, 200_000):
    s = "".join(r.choice("abcdefgh ijklmnop.,–:„“") for _ in range(laenge))
    vor = len(I._CACHE); t = time.perf_counter(); I.t(s); dt = time.perf_counter() - t
    ok(dt < 0.5 and len(I._CACHE) == vor, f"{laenge} Zeichen: {dt * 1000:.0f} ms (vorher 20 000 Zeichen = 2,2 s), nicht im Zwischenspeicher")
lang = max((k for k in VOR), key=len)
s = re.sub(r"\{\d+\}", "17", lang)
ok(I.t(s) == re.sub(r"\{\d+\}", "17", TEXTE[lang]) != s, f"auch die längste echte Vorlage ({len(lang)} Zeichen) wird übersetzt (eine Grenze bei 300 hätte sie verloren)")
k = next(k for k in VOR if re.fullmatch(r"[^{}\n]+\{0\}[^{}\n]+", k))
s = k.replace("{0}", "7") + "\n"
ok(I.t(s) == TEXTE[k].replace("{0}", "7") + "\n", "Zeilenende am Schluss bleibt erhalten (der alte Ausdruck verschluckte es)")
# in beiden Sprachen gleiche Vorlagen: die Werte darin werden trotzdem übersetzt, genauere Treffer aber nie verdeckt
ok(TEXTE.get("Tropfen S{0} · {1}") == "Tropfen S{0} · {1}" and I.t("Tropfen S2 · Standard (öffentlich)") == "Tropfen S2 · Default (public)"
   and I.t(" Tropfen S2 · Standard (öffentlich)\n") == " Tropfen S2 · Default (public)\n",
   "gleichlautende Vorlage „Tropfen S{0} · {1}“: der Name darin wird übersetzt (auch mit Leerraum außen)")
ok(I.t("Tropfen 3.9.7 ist aktuell (Stand 1).") == "Tropfen 3.9.7 is up to date (build 1)." and I.t("Tropfen S2 · Anna & Bert") == "Tropfen S2 · Anna & Bert"
   and I.t("Tropfen 3.9.7\nSchlüsselbund ist kein gültiges JSON.") == "Tropfen 3.9.7\n" + TEXTE["Schlüsselbund ist kein gültiges JSON."],
   "… und verdeckt weder genauere Vorlagen noch die Zeilen einer mehrzeiligen Meldung")
m = "Schlüsselbund ist kein gültiges JSON."
ok(I.t(m) == TEXTE[m] and I.t(m + "\n" + m) == TEXTE[m] + "\n" + TEXTE[m] and I.t("Stufe 3") == "Level 3",
   "bloßes Wort als Anfang („Schlüsselbund “, „Stufe “) zerreißt keine mehrzeilige Meldung")
_tab, pat, _pref, _wort, gleich = I._compile({"{0}": "{0}", "{0}{1}": "x{0}{1}", "Zwei {0}": "Two {0}"})
ok(len(pat) == 1 and not gleich, "Vorlagen nur aus Platzhaltern (kaputte Sprachdatei) werden übergangen – sonst endlose Schleife")
I.set_language("de")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
