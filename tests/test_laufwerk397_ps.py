#!/usr/bin/env python3
"""(3.9.7) PowerShell-Bausteine der Laufwerk-Funktion statisch prüfen – hier gibt es kein Windows-PowerShell.

Fängt Tippfehler ab, bevor ein Skript erst auf dem PC scheitert:
  • Klammern (), {}, [] passen zusammen, Zeichenketten ('…', "…" mit `-Escapes und $( … )) und Kommentare sind zu;
  • jede Umgebungsvariable $env:T_… im Skript wird beim Aufruf von ps()/ps_json() auch wirklich übergeben;
  • die Bausteine _ABMELDEN und _BUCHSTABE stehen dort, wo ihre Funktionen bzw. Variablen gebraucht werden."""
import ast, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from ps_skripte import skripte as alle_skripte          # dieselben Skripte prüft CI mit dem echten Windows-Parser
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


def entrollt(src: str) -> str:
    """„$x = Funktion“ (ohne @(…)) und später $x.Count? Eine PowerShell-Funktion gibt ein Feld mit EINEM Element als
       einzelnes Objekt zurück, und ein einzelnes CIM-Objekt hat in Windows PowerShell 5.1 kein .Count – dann gilt
       „eine Sitzung übrig“ als „keine“ (Selbsttest-Lauf 4: „Sitzungen vorher: “ war leer)."""
    for f in re.findall(r"(?mi)^\s*function\s+([\w-]+)", src):
        for m in re.finditer(r"\$(\w+)\s*=\s*" + re.escape(f) + r"\b", src):
            if re.search(r"\$" + m.group(1) + r"\.Count\b", src[m.end():]):
                return m.group(0)
    return ""


def trennen_falsch(src: str) -> str:
    """Disconnect-IscsiTarget richtig benutzt? In der Pipeline nimmt es nur Ziele (Get-IscsiTarget), keine Sitzungen;
       -SessionIdentifier ohne -NodeAddress ruft „Disconnect“ bei JEDEM bekannten Ziel auf („Falscher Parameter“)."""
    for zeile in src.splitlines():
        if "Disconnect-IscsiTarget" not in zeile:
            continue
        vor = zeile.split("Disconnect-IscsiTarget")[0]
        if "|" in vor and "Get-IscsiTarget" not in vor:
            return zeile.strip()
        if "-SessionIdentifier" in zeile and "-NodeAddress" not in zeile:
            return zeile.strip()
    return ""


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
ok(entrollt("function Sitzungen { @(Get-X) }\n$v = Sitzungen\nif ($v.Count) { }") == "$v = Sitzungen"
   and not entrollt("function Sitzungen { @(Get-X) }\n$v = @(Sitzungen)\nif ($v.Count) { }"),
   "Prüfung erkennt „$x = Funktion“ ohne @(…) vor $x.Count (Windows PowerShell 5.1)")
ok(trennen_falsch("$s | Disconnect-IscsiTarget -Confirm:$false") and trennen_falsch("Disconnect-IscsiTarget -SessionIdentifier $id")
   and not trennen_falsch("Get-IscsiTarget -NodeAddress $z | Disconnect-IscsiTarget -Confirm:$false")
   and not trennen_falsch("Disconnect-IscsiTarget -NodeAddress $z -SessionIdentifier $id -Confirm:$false"),
   "Prüfung erkennt falsch benutztes Disconnect-IscsiTarget (Sitzung in der Pipeline, Sitzung ohne Ziel)")

# ---------------------------------------------------------------- 2. Alle Skripte der Laufwerk-Funktion
skripte = 0
if True:
    for eintrag in alle_skripte(ROOT):
        name, skript, wo, env = eintrag["name"], eintrag["skript"], eintrag["wo"], eintrag["env"]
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
        ent = entrollt(skript)
        ok(not ent, f"{wo}: Funktionsergebnisse vor .Count mit @(…) umschlossen" + (f" – bei: {ent!r}" if ent else ""))
        tf = trennen_falsch(skript)
        ok(not tf, f"{wo}: Disconnect-IscsiTarget nur mit Ziel" + (f" – bei: {tf!r}" if tf else ""))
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

# So startet Tropfen sie: im Klartext in der Befehlszeile, nichts verkodet oder an Regeln vorbei (Virenscanner), und Windows zerlegt die Zeile
# wieder in genau dasselbe Skript
sys.path.insert(0, ROOT)
import subprocess
from tropfen.laufwerk import windows as W


def zerlegt(zeile):
    """Eine Befehlszeile nach den Regeln von CommandLineToArgvW."""
    aus, i, n = [], 0, len(zeile)
    while i < n:
        while i < n and zeile[i] in " \t": i += 1
        if i >= n: break
        arg, innen = "", False
        while i < n and (innen or zeile[i] not in " \t"):
            k = i
            while k < n and zeile[k] == "\\": k += 1
            if k < n and zeile[k] == '"':
                arg += "\\" * ((k - i) // 2)
                if (k - i) % 2: arg += '"'
                else: innen = not innen
                i = k + 1
            elif k > i: arg += zeile[i:k]; i = k
            else: arg += zeile[i]; i += 1
        aus.append(arg)
    return aus


ruf, echt = [], subprocess.run
subprocess.run = lambda a, **k: ruf.append((a, k)) or subprocess.CompletedProcess(a, 0, b"", b"")
try:
    for s in alle_skripte(ROOT):
        if s["skript"] is not None: W.ps(s["skript"])
finally: subprocess.run = echt
ok(len(ruf) >= 20 and all(zerlegt(subprocess.list2cmdline(a)) == a and a[-1] == a[-1].strip() for a, _k in ruf), f"{len(ruf)} Befehlszeilen kommen unverändert an")
ok(all(len(subprocess.list2cmdline(a)) < 32000 for a, _k in ruf), f"längste Befehlszeile: {max(len(subprocess.list2cmdline(a)) for a, _k in ruf)} Zeichen (erlaubt 32 767)")
ok(not any(re.search(r"(?i)-enc(odedcommand)?\b|bypass|windowstyle|\biex\b|invoke-expression|frombase64", " ".join(a)) for a, _k in ruf) and all(k.get("stdin") == subprocess.DEVNULL for _a, k in ruf), "nichts verkodet, nichts versteckt")

print("\nALLE OK" if not fails else f"\n{fails} FEHLER")
sys.exit(1 if fails else 0)
