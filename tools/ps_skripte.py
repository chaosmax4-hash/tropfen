#!/usr/bin/env python3
"""PowerShell-Skripte der Laufwerk-Funktion aus dem Quelltext lesen – statisch, ohne Windows.

Gebraucht von tests/test_laufwerk397_ps.py (eigene Prüfungen) und von der Windows-Prüfung in CI, die jedes Skript mit
dem ECHTEN Parser von Windows PowerShell 5.1 liest (so, wie ps() es ausführt):
    python tools/ps_skripte.py AUSGABE.json   →   [{"wo": "datei:zeile", "skript": "…", "voll": "…"}, …]"""
import ast, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATEIEN = ["tropfen/laufwerk/windows.py", "tropfen/laufwerk/gesundheit.py", "tropfen/laufwerk/selbsttest.py", "tropfen/laufwerk/dienst.py"]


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


def skripte(root: str = ROOT):
    """Jeder ps()/ps_json()-Aufruf: {"wo", "name", "skript" (None: nicht statisch lesbar), "env" (Knoten oder None)}."""
    for rel in DATEIEN:
        src = open(os.path.join(root, rel), encoding="utf-8").read()
        baum = ast.parse(src)
        konst = {}
        for st in baum.body:                               # Modul-Konstanten wie _ABMELDEN, _BUCHSTABE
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
                continue                                   # ps_json() reicht nur an ps() weiter
            env = knoten.args[1] if len(knoten.args) > 1 else next((k.value for k in knoten.keywords if k.arg == "env"), None)
            yield {"wo": f"{rel}:{knoten.lineno}", "name": name, "skript": text(knoten.args[0], konst), "env": env}


def main(argv):
    if len(argv) != 1:
        print(__doc__); return 2
    sys.path.insert(0, ROOT)
    from tropfen.laufwerk.windows import ps_voll
    alle = [{"wo": s["wo"], "skript": s["skript"], "voll": ps_voll(s["skript"])} for s in skripte() if s["skript"] is not None]
    with open(argv[0], "w", encoding="utf-8") as f:
        json.dump(alle, f, ensure_ascii=False, indent=1)
    print(f"{len(alle)} PowerShell-Skripte -> {argv[0]}")            # nur ASCII: Windows-Konsole (cp1252) in CI
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
