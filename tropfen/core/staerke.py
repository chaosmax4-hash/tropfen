"""Krypto-Schicht (3.9.7): Stärke eines selbst gewählten Geheimnisses VORSICHTIG schätzen.

   Früher: Länge × log2(Zeichenvorrat) – „Passwort1!“ ergab so ≈65 Bit. Ein Angreifer probiert aber zuerst häufige
   Passwörter, Wörter, Jahreszahlen, Tastatur-Reihen und Ersetzungen wie 0→o. Darum zählt hier jeder Teil (Buchstaben,
   Ziffern, Zeichen) nur so viel, wie ein Angreifer mit diesen Tricks noch raten müsste:
     • häufiges Passwort ≈ 6 Bit, häufiges Wort ≈ 9 Bit, sonstiges Wort ≤ 15 Bit (+1,5 je Buchstabe über 8)
     • Tastatur-Reihe (qwertz, asdf …) ≈ 8 Bit, Wiederholung/Folge (aaaa, abcd, 1234) ≈ 1 Zeichen + log2(Länge)
     • Jahr ≈ 7 Bit, Datum ≈ 9–16 Bit, ein Satzzeichen am Rand ≈ 2,5 Bit, Trennzeichen in der Mitte ≈ 1 Bit
     • Großschreibung: nur der erste Buchstabe oder alles = 1 Bit, sonst 1 Bit je Großbuchstabe
     • Leetspeak (Tr0pfen, p@ssw0rd): es zählt die kleinere Schätzung (+1 Bit je Ersetzung)
     • nie mehr als „alles durchprobieren“ (Länge × log2(Zeichenvorrat))
   Von Tropfen gewürfelte Geheimnisse werden weiter exakt gerechnet (keys.generated_bits).
   Dieselbe Rechnung gibt es in JS (discord/src/staerke.js) – beide ergeben dieselben Zahlen (tests/test_staerke397.py).
   Die Listen stehen in staerke_listen.json (JS-Fassung: tools/staerke_js.py)."""
import json, math, os, unicodedata

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "staerke_listen.json"), encoding="utf-8") as _f:
    _L = json.load(_f)
PASSWOERTER = frozenset(_L["passwoerter"])
WOERTER = frozenset(_L["woerter"])
TASTATUR = tuple(_L["tastatur"])
LEET = dict(_L["leet"])
VOKALE = frozenset("aeiouyäöüéèêáàâíìîóòôúùû")
TRENNER = frozenset("-_./,:;+")
RAND = frozenset("!?.#*+-_@$%&=~")
BIT_BUCHSTABE, BIT_ZIFFER, BIT_ZEICHEN = 4.70, 3.32, 5.0


def _art(c: str) -> str:
    k = unicodedata.category(c)
    if k[0] == "L": return "L"
    if k == "Nd": return "D"
    if k == "Zs" or c in "\t\n\r": return "W"
    return "S"


def _teile(s: str):
    """[(Art, Text)] – Buchstaben, Ziffern, Leerraum und Zeichen getrennt."""
    out = []
    for c in s:
        a = _art(c)
        if out and out[-1][0] == a: out[-1][1].append(c)
        else: out.append((a, [c]))
    return [(a, "".join(t)) for a, t in out]


def _folgen(x: str, je: float) -> float:
    """Bit für eine Zeichenkette, in der Wiederholungen (aaa) und Folgen (abc, 321) wenig zählen."""
    b, i, n = 0.0, 0, len(x)
    while i < n:
        j = i
        while j + 1 < n and x[j + 1] == x[i]: j += 1
        if j - i + 1 >= 3:
            b += je + math.log2(j - i + 1); i = j + 1; continue
        if i + 2 < n:
            d = ord(x[i + 1]) - ord(x[i])
            if d in (1, -1):
                j = i + 1
                while j + 1 < n and ord(x[j + 1]) - ord(x[j]) == d: j += 1
                if j - i + 1 >= 3:
                    b += je + math.log2(j - i + 1) + 1; i = j + 1; continue
        b += je; i += 1
    return b


LAUTE = ("sch", "ch", "ck", "ph", "th", "qu")              # zählen als EIN Konsonant (deutsche Wörter)


def _wortartig(x: str) -> bool:
    """Sieht wie ein Wort aus (auch lange deutsche Zusammensetzungen) – nicht wie zufällige Buchstaben?"""
    if len(x) < 4: return False
    v = sum(1 for c in x if c in VOKALE)
    if not 0.2 <= v / len(x) <= 0.65: return False
    lauf, i = 0, 0
    while i < len(x):
        if x[i] in VOKALE: lauf = 0; i += 1; continue
        k = next((len(g) for g in LAUTE if x.startswith(g, i)), 1)
        lauf += 1; i += k
        if lauf >= 7: return False
    return True


def _tastatur(x: str) -> bool:
    return len(x) >= 4 and any(x in r or x in r[::-1] for r in TASTATUR)


def _buchstaben(t: str) -> float:
    lw, n = t.lower(), len(t)
    if lw in PASSWOERTER: b = 6.0
    elif lw in WOERTER: b = 9.0
    elif _tastatur(lw): b = 8.0 + math.log2(n)
    else:
        b = _folgen(lw, BIT_BUCHSTABE)
        if _wortartig(lw): b = min(b, 15.0 + max(0, n - 8) * 1.5)
    gross = sum(1 for c in t if c != c.lower())
    if gross == 0: return b
    if gross == n or (gross == 1 and t[0] != t[0].lower()): return b + 1.0
    return b + min(gross, n)


def _datum(t: str) -> bool:
    def ok(d, m): return 1 <= d <= 31 and 1 <= m <= 12
    if len(t) == 8:
        return (ok(int(t[:2]), int(t[2:4])) and 1900 <= int(t[4:]) <= 2099) or \
               (1900 <= int(t[:4]) <= 2099 and ok(int(t[6:]), int(t[4:6])))
    if len(t) == 6: return ok(int(t[:2]), int(t[2:4]))
    if len(t) == 4: return ok(int(t[:2]), int(t[2:])) or ok(int(t[2:]), int(t[:2]))
    return False


def _ziffern(t: str) -> float:
    n = len(t)
    if t in PASSWOERTER: return 6.0
    if n == 4 and t[:2] in ("19", "20"): return 7.0
    if n in (4, 6, 8) and _datum(t): return {4: 9.0, 6: 15.0, 8: 16.0}[n]
    return _folgen(t, BIT_ZIFFER)


def _zeichen(t: str, erst: bool, letzt: bool) -> float:
    if len(t) == 1:
        if t in TRENNER and not erst and not letzt: return 1.0
        if (erst or letzt) and t in RAND: return 2.5
        return BIT_ZEICHEN
    return _folgen(t, BIT_ZEICHEN)


def _vorrat(s: str) -> int:
    p = 0
    if any(c != c.upper() for c in s): p += 26                # Kleinbuchstaben
    if any(c != c.lower() for c in s): p += 26                # Großbuchstaben
    if any(_art(c) == "D" for c in s): p += 10
    if any(_art(c) == "S" and ord(c) < 128 for c in s): p += 33
    if any(ord(c) >= 128 for c in s): p += 30
    if any(_art(c) == "W" for c in s): p += 1
    return max(p, 2)


def _ganzes_datum(s: str) -> bool:
    """„24.12.1990“, „1.5.26“, „2026-12-24“ …"""
    for tr in "./-":
        t = s.split(tr)
        if len(t) == 3 and all(x.isascii() and x.isdigit() for x in t):
            if len(t[0]) == 4: t = [t[2], t[1], t[0]]
            d, m, j = t
            if 1 <= len(d) <= 2 and 1 <= len(m) <= 2 and len(j) in (2, 4) and 1 <= int(d) <= 31 and 1 <= int(m) <= 12:
                return True
    return False


def _schaetzen(s: str) -> float:
    if s.lower() in PASSWOERTER: return 6.0
    if _ganzes_datum(s.strip()): return 16.0
    teile = _teile(s)
    b = 0.0
    for i, (a, t) in enumerate(teile):
        if a == "L": b += _buchstaben(t)
        elif a == "D": b += _ziffern(t)
        elif a == "S": b += _zeichen(t, i == 0, i == len(teile) - 1)
    b += sum(1.0 for (a1, _x), (a2, _y) in zip(teile, teile[1:]) if a1 != "W" and a2 != "W")      # Wechsel
    return min(b, len(s) * math.log2(_vorrat(s)))


def _entleet(s: str):
    z = list(s)
    k = 0
    for i, c in enumerate(z):
        if c in LEET and 0 < i < len(z) - 1 and _art(z[i - 1]) == "L" and _art(z[i + 1]) == "L":
            z[i] = LEET[c]; k += 1
    return "".join(z), k


def schaetzen(pw: str) -> float:
    """Vorsichtige Schätzung in Bit (auf 0,01 gerundet) für ein selbst gewähltes Geheimnis."""
    pw = unicodedata.normalize("NFKC", pw or "")
    if not pw: return 0.0
    b = _schaetzen(pw)
    ent, k = _entleet(pw)
    if k: b = min(b, _schaetzen(ent) + k)
    return round(max(0.0, b), 2)
