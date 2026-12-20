#!/usr/bin/env python3
"""(3.9.7) PowerShell-Bausteine der Laufwerk-Funktion statisch prüfen – hier gibt es kein Windows-PowerShell.

Fängt Tippfehler ab, bevor ein Skript erst auf dem PC scheitert:
  • Klammern (), {}, [] passen zusammen, Zeichenketten ('…', "…" mit `-Escapes und $( … )) und Kommentare sind zu;
  • jede Umgebungsvariable $env:T_… im Skript wird beim Aufruf von ps()/ps_json() auch wirklich übergeben;
  • die Bausteine _ABMELDEN und _BUCHSTABE stehen dort, wo ihre Funktionen bzw. Variablen gebraucht werden."""
import ast, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATEIEN = ["tropfen/laufwerk/windows.py", "tropfen/laufwerk/selbsttest.py", "tropfen/laufwerk/dienst.py"]
# Variablen, die Windows selbst setzt (nicht von Tropfen übergeben)
SYSTEM = {"TEMP", "TMP", "USERPROFILE", "SystemRoot", "windir", "ProgramFiles", "LOCALAPPDATA", "APPDATA",
          "COMPUTERNAME", "USERNAME", "SystemDrive", "ProgramData"}
fails = 0


def ok(c, m):
    global fails
    print(("PASS " if c else "FAIL ") + m)
    if not c:
        fails += 1


class PsFehler(Exception):
    pass


# PowerShell hält auch typografische Anführungszeichen für Zeichenketten-Grenzen: “ ” „ wie ", ‘ ’ ‚ ‛ wie '
TYPO = {ord(c): '"' for c in "“”„"} | {ord(c): "'" for c in "‘’‚‛"}


def pruefen(src: str):
    """Kleiner PowerShell-Lexer. Wirft PsFehler mit Zeilennummer, wenn etwas nicht zusammenpasst."""
    src = src.translate(TYPO)
    n = len(src)
    paar = {")": "(", "}": "{", "]": "["}

    def zeile(k):
        return src.count("\n", 0, k) + 1

    def dq(i, start):                      # nach dem öffnenden "
        while i < n:
            c = src[i]
            if c == "`":
                i += 2
                continue
            if c == '"':
                if src[i + 1:i + 2] == '"':
                    i += 2
                    continue
                return i + 1
            if c == "$" and src[i + 1:i + 2] == "(":
                i = code(i + 2, ")")
                continue
            i += 1
        raise PsFehler(f'Zeichenkette " nicht geschlossen (Zeile {zeile(start)})')

    def code(i, schluss=None):
        st = []
        anfang = i
        while i < n:
            c = src[i]
            if c == "`":
                i += 2
                continue
            if c == "<" and src.startswith("<#", i):
                j = src.find("#>", i + 2)
                if j < 0:
                    raise PsFehler(f"Blockkommentar <# nicht geschlossen (Zeile {zeile(i)})")
                i = j + 2
                continue
            if c == "#" and (i == 0 or src[i - 1] in " \t\r\n;({"):
                j = src.find("\n", i)
                i = n if j < 0 else j
                continue
            if c == "@" and src[i + 1:i + 2] in ('"', "'") and src[i + 2:i + 3] in ("\n", "\r"):
                q = src[i + 1]
                j = src.find("\n" + q + "@", i + 2)
                if j < 0:
                    raise PsFehler(f"Here-String nicht geschlossen (Zeile {zeile(i)})")
                i = j + 3
                continue
            if c == "'":
                j = i + 1
                while True:
                    k = src.find("'", j)
                    if k < 0:
                        raise PsFehler(f"Zeichenkette ' nicht geschlossen (Zeile {zeile(i)})")
                    if src[k + 1:k + 2] == "'":
                        j = k + 2
                        continue
                    break
                i = k + 1
                continue
            if c == '"':
                i = dq(i + 1, i)
                continue
            if c in "({[":
                st.append((c, i))
            elif c in ")}]":
                if not st:
                    if schluss == c:
                        return i + 1
                    raise PsFehler(f"„{c}“ ohne Gegenstück (Zeile {zeile(i)})")
                o, _ = st.pop()
                if o != paar[c]:
                    raise PsFehler(f"„{o}“ wird mit „{c}“ geschlossen (Zeile {zeile(i)})")
            i += 1
        if st:
            raise PsFehler(f"„{st[-1][0]}“ nicht geschlossen (Zeile {zeile(st[-1][1])})")
        if schluss:
            raise PsFehler(f"$( … ) ab Zeile {zeile(anfang)} nicht geschlossen")
        return i

    code(0)


def typografisch(src: str) -> str:
    """Typografische Anführungszeichen im Skript (Kommentare ausgenommen)? PowerShell nimmt sie als Grenzen von
       Zeichenketten – deutscher Text mit „…“ zerreißt das Skript. Kennungen werfen, Klartext macht Python."""
    ohne = re.sub(r"(?m)(^|[ \t;({])#[^\n]*", r"\1", src)
    m = re.search("[“”„‘’‚‛]", ohne)
    return "" if not m else ohne[max(0, m.start() - 30):m.start() + 10].replace("\n", " ")


def text(node, konst):
    """Zeichenketten-Ausdruck aus Konstanten, Modul-Konstanten und + zusammensetzen (sonst None)."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name) and node.id in konst:
        return konst[node.id]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = text(node.left, konst), text(node.right, konst)
        return None if a is None or b is None else a + b
    if isinstance(node, ast.JoinedStr):                  # f"…": eingesetzte Werte durch 0 ersetzen
        return "".join(str(v.value) if isinstance(v, ast.Constant) else "0" for v in node.values)
    return None


# ---------------------------------------------------------------- 1. Der Lexer selbst
for gut in ("$a = @{ x = 'a''b'; y = \"q`\"$($b.c)\" }\n# Kommentar mit ( und '\nif ($x) { [int]$y }",
            "Get-X | Where-Object { $_.N -eq 'TUV' } | ForEach-Object { \"$($_.A) ok\" }",
            "<# Block ( #>\n$s = \"a\"\"b\"\n$t = 'x # kein Kommentar'"):
    try:
        pruefen(gut)
        ok(True, f"Lexer: richtiges Skript angenommen ({gut[:28]!r}…)")
    except PsFehler as ex:
        ok(False, f"Lexer: richtiges Skript abgelehnt: {ex}")
for schlecht, was in (("if ($x) { $y ", "{"), ("$a = 'offen", "'"), ("$a = \"x $(1 + (2) \"", "nicht geschlossen"),
                      ("foreach ($s in $l) { Abmelden $s )", "geschlossen"), ("[string]($x", "(")):
    try:
        pruefen(schlecht)
        ok(False, f"Lexer: Fehler nicht erkannt ({schlecht!r})")
    except PsFehler as ex:
        ok(was in str(ex), f"Lexer: Fehler erkannt – {ex}")

ok(typografisch('throw "Dienst „MSiSCSI“ ist aus"') and not typografisch("# Kommentar: „ok“\n$a = 1"),
   "typografische Anführungszeichen im Skript werden erkannt (im Kommentar erlaubt)")

# ---------------------------------------------------------------- 2. Alle Skripte der Laufwerk-Funktion
skripte = 0
for rel in DATEIEN:
    src = open(os.path.join(ROOT, rel), encoding="utf-8").read()
    baum = ast.parse(src)
    konst = {}
    for st in baum.body:                                   # Modul-Konstanten wie _ABMELDEN, _BUCHSTABE
        if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
            v = text(st.value, konst)
            if v is not None:
                konst[st.targets[0].id] = v
    for knoten in ast.walk(baum):
        if not isinstance(knoten, ast.Call):
            continue
        f = knoten.func
        name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
        if name not in ("ps", "ps_json") or not knoten.args:
            continue
        if isinstance(knoten.args[0], ast.Name) and knoten.args[0].id == "script":
            continue                                       # ps_json() reicht nur an ps() weiter
        skript = text(knoten.args[0], konst)
        wo = f"{rel}:{knoten.lineno}"
        if skript is None:
            ok(False, f"{wo}: Skript lässt sich nicht statisch lesen")
            continue
        skripte += 1
        try:
            pruefen(skript)
            fehler = ""
        except PsFehler as ex:
            fehler = str(ex)
        ok(not fehler, f"{wo}: {name}() – Klammern und Zeichenketten stimmen" + (f" – {fehler}" if fehler else ""))
        typo = typografisch(skript)
        ok(not typo, f"{wo}: keine typografischen Anführungszeichen im Skript" + (f" – bei: {typo!r}" if typo else ""))
        env = knoten.args[1] if len(knoten.args) > 1 else next((k.value for k in knoten.keywords if k.arg == "env"), None)
        gegeben = set()
        if isinstance(env, ast.Dict):
            gegeben = {k.value for k in env.keys if isinstance(k, ast.Constant)}
        elif env is not None:
            ok(False, f"{wo}: env ist kein fester Dict – Prüfung unmöglich")
            continue
        gebraucht = set(re.findall(r"\$env:(\w+)", skript)) - SYSTEM
        fehlt = sorted(gebraucht - gegeben)
        ok(not fehlt, f"{wo}: alle $env-Werte werden übergeben" + (f" – fehlt: {', '.join(fehlt)}" if fehlt else ""))
        if "Abmelden " in skript or "Abmelden $" in skript:
            ok("function Abmelden" in skript, f"{wo}: Funktion Abmelden ist im Skript definiert")
        if "$belegt" in skript:
            ok("$p = " in skript.split("$belegt")[0], f"{wo}: $p ist gesetzt, bevor der Buchstaben-Baustein läuft")
ok(skripte >= 20, f"{skripte} PowerShell-Skripte geprüft")

print("\nALLE OK" if not fails else f"\n{fails} FEHLER")
sys.exit(1 if fails else 0)
