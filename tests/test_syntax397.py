#!/usr/bin/env python3
"""(3.9.7) Der Quelltext muss auch mit Python 3.9 bis 3.11 laufen: pyproject verlangt >= 3.9, und die 32-Bit-Android-App hat
   Python 3.11. f-Strings, die erst ab 3.12 gehen (gleiche Anführungszeichen innen, Backslash oder Kommentar im {...}-Teil),
   wären dort ein SyntaxError beim Import - so war es in gui/linkchat.py (Live-Chat auf 32-Bit-Handys). Ab Python 3.12 prüft
   das hier der Tokenizer, unter älteren Pythons compile()."""
import io, os, sys, tokenize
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


# Der Prüfer erkennt die drei Fälle und lässt Gültiges durch
ok(nur_ab_312('x = f"a{f"b"}c"\n') != [], "erkennt: f-String im f-String mit gleichen Anführungszeichen")
ok(nur_ab_312("x = f\"{'\\\\n'.join(y)}\"\n") != [], "erkennt: Backslash im {...}-Teil")
ok(nur_ab_312('x = f"a{d["k"]}"\n') != [], "erkennt: gleiche Anführungszeichen im {...}-Teil")
ok(nur_ab_312('x = f"a{d[\'k\']}{f\'{y:>{w}}\'}" + f"""{d["k"]}"""\n') == [], "lässt gültige f-Strings (3.9) durch")
gefunden, n = [], 0
for p in quelle():
    n += 1
    with open(p, encoding="utf-8") as fh:
        gefunden += nur_ab_312(fh.read(), os.path.relpath(p, ROOT))
ok(not gefunden, f"{n} Python-Dateien laufen auch mit Python 3.9 bis 3.11" + (": " + "; ".join(gefunden[:5]) if gefunden else ""))
print("ALLES OK" if not fails else f"{fails} FEHLER")
sys.exit(1 if fails else 0)
