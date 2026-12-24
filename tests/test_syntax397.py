#!/usr/bin/env python3
"""(3.9.7) Der Quelltext muss auch mit Python 3.9 bis 3.11 laufen: pyproject verlangt >= 3.9, und die 32-Bit-Android-App hat
   Python 3.11. f-Strings, die erst ab 3.12 gehen (gleiche Anführungszeichen innen, Backslash oder Kommentar im {...}-Teil),
   wären dort ein SyntaxError beim Import - so war es in gui/linkchat.py (Live-Chat auf 32-Bit-Handys). Ab Python 3.12 prüft
   das hier der Tokenizer, unter älteren Pythons compile().
   Dazu: kein Name, den es beim Ausführen gar nicht gibt (vergessener Import, Tippfehler) - auch in Zeilen, die selten laufen."""
import builtins, dis, io, os, sys, tokenize
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def ok(cond, msg):
    global fails
    print(("OK    " if cond else "FEHLER") + "  " + msg)
    fails += 0 if cond else 1


def quelle():
    yield os.path.join(ROOT, "Tropfen.pyw")
    for base in ("tropfen", "tests", "tools", "packaging", "android"):
        for dp, dns, fns in os.walk(os.path.join(ROOT, base)):
            dns[:] = [d for d in dns if d not in ("__pycache__", "ref", "node_modules", "build")]
            yield from (os.path.join(dp, f) for f in fns if f.endswith(".py"))


def nur_ab_312(src, name="<text>"):
    """Stellen, die erst ab Python 3.12 gültig sind."""
    if sys.version_info < (3, 12):
        try:
            compile(src, name, "exec")
            return []
        except SyntaxError as e:
            return [f"{name}:{e.lineno}: {e.msg}"]
    out, stack = [], []                                   # stack: [Anführungszeichen des f-Strings, Tiefe in {...}]
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.FSTRING_START:
            q = tok.string.lstrip("rRfFbBuU")
            q = q[:3] if q[:3] in ('"""', "'''") else q[:1]
            if stack and stack[-1][1] > 0 and (q == stack[-1][0] if len(stack[-1][0]) == 3 else q[0] == stack[-1][0]):
                out.append(f"{name}:{tok.start[0]}: f-String im f-String mit denselben Anführungszeichen")
            stack.append([q, 0])
        elif tok.type == tokenize.FSTRING_END:
            stack.pop()
        elif stack:
            st = stack[-1]
            if tok.type == tokenize.OP and tok.string == "{":
                st[1] += 1
            elif tok.type == tokenize.OP and tok.string == "}":
                st[1] = max(0, st[1] - 1)
            elif st[1] > 0 and tok.type == tokenize.STRING:
                body = tok.string.lstrip("rRbBuU")
                if (body.startswith(st[0]) if len(st[0]) == 3 else body[:1] == st[0]):
                    out.append(f"{name}:{tok.start[0]}: Text im f-String mit denselben Anführungszeichen")
                if "\\" in tok.string:
                    out.append(f"{name}:{tok.start[0]}: Backslash im {{...}}-Teil eines f-Strings")
            elif st[1] > 0 and tok.type == tokenize.COMMENT:
                out.append(f"{name}:{tok.start[0]}: Kommentar im {{...}}-Teil eines f-Strings")
    return out


def unbekannte_namen(src, name="<text>"):
    """Globale Namen, die benutzt werden, aber in der Datei nirgends entstehen (gelesen aus dem übersetzten Code)."""
    haupt = compile(src, name, "exec"); alle, stapel = [], [haupt]
    while stapel:
        c = stapel.pop(); alle.append((c, list(dis.get_instructions(c)))); stapel += [k for k in c.co_consts if isinstance(k, type(haupt))]
    da = set(dir(builtins)) | {"__file__", "__path__", "__annotations__", "WindowsError"}
    for c, befehle in alle:
        da |= {i.argval for i in befehle if i.opname == "STORE_GLOBAL" or c is haupt and i.opname == "STORE_NAME"}
    aus = []
    for c, befehle in alle:
        zeile = c.co_firstlineno
        for i in befehle:
            z = getattr(i, "line_number", None) or i.starts_line
            if z and z is not True: zeile = z
            if (i.opname == "LOAD_GLOBAL" or c is haupt and i.opname == "LOAD_NAME") and i.argval not in da: aus.append(f"{name}:{zeile}: {i.argval}")
    return sorted(set(aus))


# Der Prüfer erkennt die drei Fälle und lässt Gültiges durch
ok(nur_ab_312('x = f"a{f"b"}c"\n') != [], "erkennt: f-String im f-String mit gleichen Anführungszeichen")
ok(nur_ab_312("x = f\"{'\\\\n'.join(y)}\"\n") != [], "erkennt: Backslash im {...}-Teil")
ok(nur_ab_312('x = f"a{d["k"]}"\n') != [], "erkennt: gleiche Anführungszeichen im {...}-Teil")
ok(nur_ab_312('x = f"a{d[\'k\']}{f\'{y:>{w}}\'}" + f"""{d["k"]}"""\n') == [], "lässt gültige f-Strings (3.9) durch")
ok(unbekannte_namen("import os\ndef f():\n    return hasattr(sys, 'x')\n") == ["<text>:3: sys"], "erkennt: vergessener Import")
ok(unbekannte_namen("import os\ndef f(a):\n    global b\n    b = [os.path, a, len(a)]\n    return b\nclass K:\n    x = 1\n    y = x\n    def g(self): return K, __file__\n") == [],
   "lässt Gültiges durch: Import, global, eingebaute Namen, Klassen")
gefunden, fremd, n = [], [], 0
for p in quelle():
    n += 1
    with open(p, encoding="utf-8") as fh: text = fh.read()
    gefunden += nur_ab_312(text, os.path.relpath(p, ROOT))
    if "import *" not in text: fremd += unbekannte_namen(text, os.path.relpath(p, ROOT))
ok(not gefunden, f"{n} Python-Dateien laufen auch mit Python 3.9 bis 3.11" + (": " + "; ".join(gefunden[:5]) if gefunden else ""))
ok(not fremd, "kein Name, den es nicht gibt" + (": " + "; ".join(fremd[:8]) if fremd else ""))
print("ALLES OK" if not fails else f"{fails} FEHLER")
sys.exit(1 if fails else 0)
