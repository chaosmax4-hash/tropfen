"""Tropfen-Muster: eigene, kleine Mustersprache (reguläre Ausdrücke) für Erweiterungen – in linearer Zeit.

Warum nicht einfach Pythons „re“ und JavaScripts RegExp? (Grok-Prüfung C-17, 22.12.)
  • Beide probieren zurück („Backtracking“). Schon ein harmloses Muster wie „\\s+$“ (Leerzeichen am Ende weg) braucht
    für 20 000 Leerzeichen 2,5 s und für 200 000 Zeichen mehrere Minuten – und der Text nach dem Entschlüsseln kommt von
    der Gegenstelle. Ein Angreifer könnte Tropfen also mit EINER Nachricht einfrieren. Ein Zeitlimit gibt es in „re“
    nicht, und ein Thread lässt sich nicht abbrechen.
  • Python und JavaScript lesen dasselbe Muster an mehreren Stellen verschieden („$“ vor einem Zeilenende, „\\w“ mit
    oder ohne Umlaute, „\\s“, leere Treffer beim Ersetzen). Erweiterungen sollen aber überall GLEICH wirken.
Darum führt Tropfen Muster selbst aus: Thompson-NFA mit „Pike-VM“ (wie RE2/Go/Rust). Jede Stelle des Textes wird genau
einmal gelesen, alle Möglichkeiten laufen gleichzeitig: Aufwand höchstens Textlänge × Programmlänge, nie exponentiell,
nie quadratisch. Dazu eine feste Obergrenze an Schritten – wird sie erreicht, bleibt der Text unverändert und Tropfen
sagt es (statt einzufrieren). Gleich in Python (diese Datei) und JavaScript (discord/src/muster.js), geprüft mit
gemeinsamen Prüfwerten (tests/vectors/muster.json) und gegen Pythons „re“ als Vergleich.

Sprache (Untermenge der üblichen regulären Ausdrücke):
  Zeichen        jedes Zeichen außer  \\ . [ ] ( ) | * + ? { } ^ $   – diese mit \\ davor
  .              jedes Zeichen außer Zeilenumbruch \\n
  \\d \\D          Ziffer 0–9 / keine
  \\w \\W          Wortzeichen: Buchstabe (jede Schrift, auch ä ö ü ß), Ziffer (jede Schrift) oder _ / keines
  \\s \\S          Leerraum (feste Liste LEERRAUM unten) / keiner
  \\b \\B          Wortgrenze / keine Wortgrenze
  \\n \\t \\r \\f \\v  Steuerzeichen;  \\xHH, \\uHHHH  Zeichen nach Nummer
  [abc] [^abc] [a-z]   Zeichenklasse (\\d \\w \\s auch darin; „]“ darin als \\]; „-“ am Anfang/Ende wörtlich)
  ( … )          Gruppe (höchstens 9 – im Ersatztext \\1 … \\9; \\0 = ganzer Treffer);  (?: … ) ohne Nummer
  a|b            oder
  * + ? {m} {m,} {m,n}   wiederholen (m, n ≤ 1000), mit ? dahinter „so wenig wie möglich“
  ^ $            Anfang / Ende des GANZEN Textes (nie Zeilenanfang/-ende)
  Nicht erlaubt (Fehlermeldung statt stiller Abweichung): Rückverweise im Muster (\\1), Vorschau/Rückschau (?= (?<=,
  benannte Gruppen, eingebettete Schalter (?i), \\A \\Z \\p{…}.
Groß/klein egal: ein Zeichen passt, wenn es selbst, sein Klein- oder sein Großbuchstabe passt (je ein Zeichen; „ß“
bleibt „ß“). Ersetzen: alle Treffer von links nach rechts ohne Überlappung; nach einem leeren Treffer geht es ein
Zeichen weiter (wie JavaScript)."""

MAX_PROGRAMM = 4000          # Befehle je Muster (Wiederholungen {m,n} werden ausgeschrieben)
MAX_ZAHL = 1000              # größtes m, n in {m,n}
MAX_GRUPPEN = 9
SCHRITTE_JE_ANWENDUNG = 3_000_000      # Obergrenze je Ersetzen (Thread-Schritte); danach Text unverändert

# \s – feste Liste (gleich in JavaScript): ECMAScript WhiteSpace + LineTerminator
LEERRAUM = frozenset("\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
                     "\u2028\u2029\u202f\u205f\u3000\ufeff")

# Befehle des Programms
_ZEICHEN, _KLASSE, _BELIEBIG, _TEILE, _SPRUNG, _MERKE, _PRUEFE, _TREFFER = range(8)
# Prüfungen (Anker)
_ANFANG, _ENDE, _GRENZE, _KEINE_GRENZE = range(4)


class MusterFehler(ValueError):
    """Muster ungültig – Meldung auf Deutsch (wird übersetzt)."""


class MusterZuAufwendig(Exception):
    """Obergrenze an Schritten erreicht (Text unverändert lassen und es sagen)."""


def ist_wortzeichen(c: str) -> bool:
    """Buchstabe oder Ziffer jeder Schrift (Unicode-Klassen L und N, = JavaScript /[\\p{L}\\p{N}_]/u) oder _.
       str.isalnum() ist genau L ∪ N (für alle Zeichen geprüft); nur Zeichen aus einer neueren Unicode-Version
       als der von Python können sich von JavaScript unterscheiden."""
    return c == "_" or c.isalnum()


def _klein1(c: str) -> str:
    k = c.lower()
    return k if len(k) == 1 else c


def _gross1(c: str) -> str:
    g = c.upper()
    return g if len(g) == 1 else c


def _kanon(c: str) -> str:
    """Vergleichsform für „groß/klein egal“ (symmetrisch): Kleinbuchstabe des Großbuchstabens, je ein Zeichen."""
    return _klein1(_gross1(c))


# ---------------------------------------------------------------- Zeichenklassen
class _Klasse:
    """Menge aus Einzelzeichen, Bereichen und den Kurzklassen \\d \\w \\s (auch verneint)."""
    __slots__ = ("zeichen", "bereiche", "kurz", "nicht", "ic")

    def __init__(self, nicht=False):
        self.zeichen, self.bereiche, self.kurz, self.nicht, self.ic = set(), [], [], nicht, False

    def _roh(self, c: str) -> bool:
        if c in self.zeichen: return True
        o = ord(c)
        for a, b in self.bereiche:
            if a <= o <= b: return True
        for k in self.kurz:
            if _kurz(k, c): return True
        return False

    def passt(self, c: str) -> bool:
        t = self._roh(c)
        if not t and self.ic:
            t = self._roh(_klein1(c)) or self._roh(_gross1(c)) or self._roh(_kanon(c))
        return t != self.nicht


def _kurz(k: str, c: str) -> bool:
    if k == "d": return "0" <= c <= "9"
    if k == "D": return not ("0" <= c <= "9")
    if k == "w": return ist_wortzeichen(c)
    if k == "W": return not ist_wortzeichen(c)
    if k == "s": return c in LEERRAUM
    if k == "S": return c not in LEERRAUM
    raise AssertionError(k)


# ---------------------------------------------------------------- Zerlegen (Muster → Baum)
_META = set("\\.[]()|*+?{}^$")
_STEUER = {"n": "\n", "t": "\t", "r": "\r", "f": "\f", "v": "\v"}


class _Zerleger:
    def __init__(self, muster: str):
        self.m, self.i, self.gruppen = muster, 0, 0

    def fehler(self, text):
        raise MusterFehler(f"Muster ungültig an Stelle {self.i + 1}: {text}")

    def ende(self): return self.i >= len(self.m)

    def sieh(self): return self.m[self.i] if self.i < len(self.m) else ""

    def nimm(self):
        c = self.m[self.i]; self.i += 1
        return c

    def ganz(self):
        baum = self.oder()
        if not self.ende():
            self.fehler("„)“ ohne „(“")
        return baum

    def oder(self):
        teile = [self.folge()]
        while self.sieh() == "|":
            self.nimm(); teile.append(self.folge())
        return teile[0] if len(teile) == 1 else ("oder", teile)

    def folge(self):
        teile = []
        while not self.ende() and self.sieh() not in "|)":
            teile.append(self.wiederholung())
        return ("folge", teile)

    def wiederholung(self):
        atom = self.atom()
        c = self.sieh()
        if c in ("*", "+", "?", "{"):
            if atom[0] == "pruefe":
                self.fehler("ein Anker (^ $ \\b \\B) lässt sich nicht wiederholen")
            if c == "*": self.nimm(); lo, hi = 0, None
            elif c == "+": self.nimm(); lo, hi = 1, None
            elif c == "?": self.nimm(); lo, hi = 0, 1
            else: lo, hi = self.zahlen()
            gierig = True
            if self.sieh() == "?": self.nimm(); gierig = False
            if self.sieh() in ("*", "+", "?", "{"):
                self.fehler("zwei Wiederholungen hintereinander – bitte mit (?: … ) klammern")
            return ("wdh", atom, lo, hi, gierig)
        return atom

    def zahlen(self):
        start = self.i
        self.nimm()                                            # {
        def zahl():
            j = self.i
            while self.sieh() and self.sieh() in "0123456789": self.nimm()
            return int(self.m[j:self.i]) if self.i > j else None
        lo = zahl()
        hi = lo
        if lo is None:
            self.i = start; self.fehler("„{“ ohne Zahl – ein wörtliches { bitte als \\{ schreiben")
        if self.sieh() == ",":
            self.nimm(); hi = zahl()
        if self.sieh() != "}":
            self.i = start; self.fehler("„{“ ohne passendes „}“ – ein wörtliches { bitte als \\{ schreiben")
        self.nimm()
        if lo > MAX_ZAHL or (hi is not None and hi > MAX_ZAHL):
            self.fehler(f"Wiederholung höchstens {MAX_ZAHL}")
        if hi is not None and hi < lo:
            self.fehler("{m,n} mit n kleiner als m")
        return lo, hi

    def atom(self):
        c = self.nimm()
        if c == "(":
            if self.m.startswith("?:", self.i):
                self.i += 2; nr = None
            elif self.sieh() == "?":
                self.fehler("(? … ) gibt es hier nur als (?: … ) – keine Vorschau/Rückschau, keine Namen, keine Schalter")
            else:
                self.gruppen += 1
                if self.gruppen > MAX_GRUPPEN: self.fehler(f"höchstens {MAX_GRUPPEN} Gruppen")
                nr = self.gruppen
            inner = self.oder()
            if self.sieh() != ")": self.fehler("„(“ ohne „)“")
            self.nimm()
            return ("gruppe", nr, inner)
        if c == ")": self.i -= 1; self.fehler("„)“ ohne „(“")
        if c == "[": return self.klasse()
        if c == "]": self.i -= 1; self.fehler("„]“ ohne „[“ – ein wörtliches ] bitte als \\] schreiben")
        if c == "}": self.i -= 1; self.fehler("„}“ ohne „{“ – ein wörtliches } bitte als \\} schreiben")
        if c in "*+?{": self.i -= 1; self.fehler("nichts zum Wiederholen davor")
        if c == ".": return ("beliebig",)
        if c == "^": return ("pruefe", _ANFANG)
        if c == "$": return ("pruefe", _ENDE)
        if c == "\\": return self.flucht(in_klasse=False)
        return ("zeichen", c)

    def flucht(self, in_klasse: bool):
        if self.ende(): self.fehler("„\\“ am Ende")
        c = self.nimm()
        if c in "dDwWsS": return ("kurz", c)
        if c in "bB" and not in_klasse: return ("pruefe", _GRENZE if c == "b" else _KEINE_GRENZE)
        if c in _STEUER: return ("zeichen", _STEUER[c])
        if c in "xu":
            n = 2 if c == "x" else 4
            h = self.m[self.i:self.i + n]
            if len(h) != n or any(x not in "0123456789abcdefABCDEF" for x in h):
                self.fehler(f"\\{c} braucht {n} Hex-Ziffern")
            self.i += n
            cp = int(h, 16)
            if 0xD800 <= cp <= 0xDFFF: self.fehler("Ersatzzeichen (Surrogat) nicht erlaubt")
            return ("zeichen", chr(cp))
        if c in "0123456789":
            self.fehler("Rückverweise (\\1 …) gibt es im Muster nicht – nur im Ersatztext")
        if ist_wortzeichen(c):
            self.fehler(f"unbekanntes Zeichen \\{c}")
        return ("zeichen", c)                                   # \. \* \( \\ \/ \- …

    def klasse(self):
        k = _Klasse(nicht=False)
        if self.sieh() == "^": self.nimm(); k.nicht = True
        erst = True
        while True:
            if self.ende(): self.fehler("„[“ ohne „]“")
            c = self.sieh()
            if c == "]":
                if erst: self.fehler("leere Zeichenklasse [] – ein wörtliches ] bitte als \\] schreiben")
                self.nimm(); break
            erst = False
            a = self._klassen_zeichen()
            if a[0] == "kurz":
                k.kurz.append(a[1]); continue
            if self.sieh() == "-" and self.m[self.i + 1:self.i + 2] not in ("]", ""):
                self.nimm()
                b = self._klassen_zeichen()
                if b[0] == "kurz": self.fehler("Bereich mit \\d/\\w/\\s geht nicht")
                if ord(b[1]) < ord(a[1]): self.fehler("Bereich rückwärts (z. B. z-a)")
                k.bereiche.append((ord(a[1]), ord(b[1])))
            else:
                k.zeichen.add(a[1])
        return ("klasse", k)

    def _klassen_zeichen(self):
        c = self.nimm()
        if c == "\\": return self.flucht(in_klasse=True)
        return ("zeichen", c)


# ---------------------------------------------------------------- Übersetzen (Baum → Programm)
class _Uebersetzer:
    def __init__(self, ic: bool):
        self.p, self.ic = [], ic

    def neu(self, *b):
        self.p.append(list(b))
        if len(self.p) > MAX_PROGRAMM:
            raise MusterFehler(f"Muster zu groß (mehr als {MAX_PROGRAMM} Schritte nach dem Ausschreiben der Wiederholungen)")
        return len(self.p) - 1

    def knoten(self, n):
        art = n[0]
        if art == "zeichen":
            self.neu(_ZEICHEN, _kanon(n[1]) if self.ic else n[1])
        elif art == "kurz":
            k = _Klasse(); k.kurz.append(n[1]); self.neu(_KLASSE, k)
        elif art == "klasse":
            n[1].ic = self.ic; self.neu(_KLASSE, n[1])
        elif art == "beliebig":
            self.neu(_BELIEBIG)
        elif art == "pruefe":
            self.neu(_PRUEFE, n[1])
        elif art == "folge":
            for t in n[1]: self.knoten(t)
        elif art == "oder":
            sprungstellen = []
            for j, t in enumerate(n[1]):
                if j < len(n[1]) - 1:
                    s = self.neu(_TEILE, 0, 0)
                    self.p[s][1] = len(self.p)
                    self.knoten(t)
                    sprungstellen.append(self.neu(_SPRUNG, 0))
                    self.p[s][2] = len(self.p)
                else:
                    self.knoten(t)
            for s in sprungstellen: self.p[s][1] = len(self.p)
        elif art == "gruppe":
            nr, inner = n[1], n[2]
            if nr is not None: self.neu(_MERKE, 2 * nr)
            self.knoten(inner)
            if nr is not None: self.neu(_MERKE, 2 * nr + 1)
        elif art == "wdh":
            _, atom, lo, hi, gierig = n
            for _ in range(lo): self.knoten(atom)
            if hi is None:                                      # atom*  (L1: TEILE L2, L3; L2: atom; SPRUNG L1; L3:)
                l1 = self.neu(_TEILE, 0, 0)
                self.knoten(atom)
                self.neu(_SPRUNG, l1)
                self._teile(l1, l1 + 1, len(self.p), gierig)
            else:                                               # (atom (atom (…)?)?)?  – geschachtelt, je ein TEILE
                offen = []
                for _ in range(hi - lo):
                    s = self.neu(_TEILE, 0, 0)
                    offen.append(s)
                    self.knoten(atom)
                ende = len(self.p)
                for s in offen: self._teile(s, s + 1, ende, gierig)
        else:
            raise AssertionError(art)

    def _teile(self, s, weiter, raus, gierig):
        self.p[s][1], self.p[s][2] = (weiter, raus) if gierig else (raus, weiter)


class Muster:
    """Übersetztes Muster. Benutzung: Muster("\\\\s+$").ersetze("", text)."""

    def __init__(self, muster: str, gross_klein_egal: bool = False):
        if not isinstance(muster, str) or not muster:
            raise MusterFehler("Muster ist leer.")
        if any(0xD800 <= ord(c) <= 0xDFFF for c in muster):
            raise MusterFehler("Muster enthält ungültige Zeichen (Surrogate).")
        z = _Zerleger(muster)
        baum = z.ganz()
        u = _Uebersetzer(gross_klein_egal)
        u.knoten(baum)
        u.neu(_TREFFER)
        self.programm = [tuple(b) for b in u.p]
        self.gruppen = z.gruppen
        self.ic = gross_klein_egal
        self.muster = muster

    # -- Pike-VM: alle Fäden gleichzeitig, jede Textstelle einmal
    def suche(self, text: str, pos: int = 0, budget=None, _takt=None):
        """Erster Treffer ab pos (am weitesten links, dann nach Vorrang wie bei üblichen Mustern).
           Rückgabe: Liste der Grenzen [start0, ende0, start1, ende1, …] (-1 = Gruppe nicht beteiligt) oder None.
           budget: Liste [verbleibende Schritte] – wird heruntergezählt, bei 0 MusterZuAufwendig."""
        prog, n, ic = self.programm, len(text), self.ic
        anz = 2 * (self.gruppen + 1)
        if _takt is None: _takt = [[-1] * len(prog), 0]        # Stempel je Befehl + laufende Nummer (je Textstelle neu)
        stempel = _takt[0]
        treffer = None
        _takt[1] += 1; jetzt = _takt[1]                         # Nummer der aktuellen Textstelle
        aktuell = []                                            # Fäden (pc, grenzen), nach Vorrang geordnet
        sp = pos
        rest = budget[0] if budget is not None else None
        while True:
            if treffer is None:                                 # neuer Faden für einen Treffer ab sp (wenigster Vorrang)
                g0 = [-1] * anz; g0[0] = sp
                self._dazu(aktuell, 0, g0, sp, text, n, stempel, jetzt)
            elif not aktuell:
                break
            if rest is not None:
                rest -= len(aktuell) + 1
                if rest <= 0:
                    budget[0] = 0
                    raise MusterZuAufwendig()
            c = text[sp] if sp < n else None
            if ic and c is not None: ck = _kanon(c)
            naechste = []
            _takt[1] += 1; spaeter = _takt[1]                   # Nummer der nächsten Textstelle
            for pc, g in aktuell:
                b = prog[pc]
                op = b[0]
                if op == _TREFFER:
                    treffer = g
                    break                                       # Fäden mit weniger Vorrang fallen weg
                if c is None: continue
                if op == _ZEICHEN:
                    ok = (ck if ic else c) == b[1]
                elif op == _KLASSE:
                    ok = b[1].passt(c)
                elif op == _BELIEBIG:
                    ok = c != "\n"
                else:
                    ok = False
                if ok:
                    self._dazu(naechste, pc + 1, g, sp + 1, text, n, stempel, spaeter)
            if c is None:
                break
            aktuell, jetzt = naechste, spaeter
            sp += 1
        if rest is not None: budget[0] = rest
        return treffer

    def _dazu(self, liste, pc, g, sp, text, n, stempel, stamp):
        """Faden pc mit Grenzen g an Stelle sp einfügen und dabei Sprünge, Teilungen, Merken und Prüfungen gleich
           auflösen (epsilon-Hülle, Tiefe zuerst = Vorrang). stempel verhindert doppelte Fäden je Textstelle."""
        prog = self.programm
        stapel = [(pc, g)]
        while stapel:
            pc, g = stapel.pop()
            if stempel[pc] == stamp: continue
            stempel[pc] = stamp
            b = prog[pc]
            op = b[0]
            if op == _SPRUNG:
                stapel.append((b[1], g))
            elif op == _TEILE:
                stapel.append((b[2], g)); stapel.append((b[1], g))        # b[1] zuerst (höherer Vorrang)
            elif op == _MERKE:
                g2 = list(g); g2[b[1]] = sp
                stapel.append((pc + 1, g2))
            elif op == _PRUEFE:
                k = b[1]
                if k == _ANFANG: ok = sp == 0
                elif k == _ENDE: ok = sp == n
                else:
                    vor = sp > 0 and ist_wortzeichen(text[sp - 1])
                    nach = sp < n and ist_wortzeichen(text[sp])
                    ok = (vor != nach) == (k == _GRENZE)
                if ok: stapel.append((pc + 1, g))
            elif op == _TREFFER:
                g2 = list(g); g2[1] = sp
                liste.append((pc, g2))
            else:
                liste.append((pc, g))

    def ersetze(self, vorlage: str, text: str, budget=None) -> str:
        """Alle Treffer ersetzen. vorlage: \\0 … \\9 setzen Treffer/Gruppen ein (nicht beteiligt = leer).
           budget wie bei suche (eine Liste mit einer Zahl, gemeinsam für mehrere Regeln)."""
        if budget is None: budget = [SCHRITTE_JE_ANWENDUNG]
        aus, last, pos, n = [], 0, 0, len(text)
        takt = [[-1] * len(self.programm), 0]                  # einmal je Ersetzen, nicht je Treffer
        while pos <= n:
            g = self.suche(text, pos, budget, takt)
            if g is None: break
            s, e = g[0], g[1]
            aus.append(text[last:s]); aus.append(self._fuelle(vorlage, text, g)); last = e
            pos = e + 1 if e == s else e
        aus.append(text[last:])
        return "".join(aus)

    def _fuelle(self, vorlage: str, text: str, g) -> str:
        if "\\" not in vorlage: return vorlage
        aus, i = [], 0
        while i < len(vorlage):
            c = vorlage[i]
            if c == "\\" and i + 1 < len(vorlage) and vorlage[i + 1] in "0123456789":
                k = int(vorlage[i + 1])
                if k <= self.gruppen and g[2 * k] >= 0:
                    aus.append(text[g[2 * k]:g[2 * k + 1]])
                i += 2
            else:
                aus.append(c); i += 1
        return "".join(aus)
