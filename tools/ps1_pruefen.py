#!/usr/bin/env python3
"""(3.9.7) PowerShell-Dateien (.ps1) ohne Windows prüfen – bevor jemand sie auf einem PC doppelklickt.

Anlass: In pc_bauen.ps1 fehlte ein einziges " – Windows PowerShell las den Rest der Datei falsch und brach mit
Dutzenden Folgefehlern ab, erst auf Tengs PC. Diese Prüfung findet so etwas vorher:
  1. Ohne PowerShell: typografische Anführungszeichen („ “ ” ‚ ‘ ’) im Code. PowerShell behandelt sie WIE " bzw. ' –
     mitten in einem Text beenden sie ihn still. In Kommentaren sind sie harmlos.
  2. Ohne PowerShell: Datei mit Umlauten o. Ä. braucht ein UTF-8-BOM, sonst liest Windows PowerShell 5.1 sie als ANSI.
  3. Mit tree-sitter (pip install tree-sitter-language-pack, falls vorhanden): ein echter PowerShell-Syntaxbaum –
     findet offene Texte, Klammern und Blöcke. Ohne das Paket wird dieser Teil übersprungen (Hinweis).
  Die endgültige Prüfung mit dem ECHTEN Parser von Windows PowerShell 5.1 macht GitHub (tests.yml, Windows-Job).
Aufruf: python tools/ps1_pruefen.py [datei.ps1 …]   (ohne Dateien: alle .ps1 im Repository)   → Rückgabe 0 = gut"""
import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUOTES = "„“”‚‘’"


def quotes_in_code(text):
    """(zeile, spalte, zeichen) für typografische Anführungszeichen außerhalb von Kommentaren."""
    bad = []
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        st = None                                          # None oder das öffnende ' bzw. "
        for j, ch in enumerate(line):
            if st is None and ch == "#" and (j == 0 or line[j - 1] in " \t;{(|"):
                break                                      # Kommentar bis Zeilenende
            if ch in QUOTES:
                bad.append((i, j + 1, ch))
            if st is None and ch in "\"'":
                st = ch
            elif st == "'" and ch == "'":
                st = None
            elif st == '"' and ch == '"' and (j == 0 or line[j - 1] != "`"):
                st = None
    return bad


def tree_errors(raw):
    """[(zeile, spalte)] aus dem tree-sitter-Syntaxbaum – oder None, wenn tree-sitter fehlt."""
    try:
        import tree_sitter_language_pack as tslp
        from tree_sitter import Parser
        parser = Parser(tslp.get_language("powershell"))
    except Exception:
        return None
    out, stack = [], [parser.parse(raw).root_node]
    while stack:
        n = stack.pop()
        if n.type == "ERROR" or n.is_missing:
            out.append((n.start_point[0] + 1, n.start_point[1] + 1))
        stack.extend(n.children)
    return sorted(out)


def check(path):
    """→ Liste von Fehlertexten (leer = gut) und ob tree-sitter mitgeprüft hat."""
    raw = open(path, "rb").read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    body = raw[3:] if bom else raw
    text = body.decode("utf-8")
    msgs = []
    if not bom and any(ord(c) > 127 for c in text):
        msgs.append("Umlaute o. Ä., aber kein UTF-8-BOM – Windows PowerShell 5.1 liest die Datei dann als ANSI")
    for (z, s, ch) in quotes_in_code(text):
        msgs.append(f"{z}:{s} typografisches Anführungszeichen {ch} im Code – PowerShell nimmt es als Anführungszeichen")
    errs = tree_errors(body)
    if errs:
        lines = text.splitlines()
        for (z, s) in errs[:10]:
            msgs.append(f"{z}:{s} Syntaxfehler (tree-sitter): {lines[z - 1].strip()[:90] if z <= len(lines) else ''}")
    return msgs, errs is not None


def main(argv):
    files = argv or [os.path.join(ROOT, f) for f in
                     subprocess.check_output(["git", "ls-files", "*.ps1"], cwd=ROOT, text=True).split()]
    bad, ts = 0, True
    for f in files:
        msgs, used = check(f)
        ts = ts and used
        rel = os.path.relpath(f, ROOT)
        print(("FEHLER " if msgs else "OK     ") + rel)
        for m in msgs:
            print("   " + m)
        bad += bool(msgs)
    if not ts:
        print("Hinweis: tree-sitter fehlt – nur Anführungszeichen und BOM geprüft (pip install tree-sitter-language-pack)")
    print(f"{len(files) - bad}/{len(files)} PowerShell-Dateien in Ordnung")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
