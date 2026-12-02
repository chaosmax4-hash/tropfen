"""Findet in jedem Modul globale Namen, die weder definiert, importiert noch eingebaut sind (wie pyflakes)."""
import symtable, builtins, os, sys, ast
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tropfen")
bi = set(dir(builtins)) | {"__file__", "__name__", "__path__", "__spec__"}
bad = 0
for dp, dn, fn in os.walk(ROOT):
    for f in fn:
        if not f.endswith(".py"): continue
        p = os.path.join(dp, f); src = open(p, encoding="utf-8").read()
        tree = ast.parse(src)
        defined = set()
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n in tree.body: defined.add(n.name)
        for n in tree.body:
            for e in ast.walk(n):
                if isinstance(e, ast.Name) and isinstance(e.ctx, ast.Store): defined.add(e.id)
                if isinstance(e, ast.alias): defined.add((e.asname or e.name).split(".")[0])
                if isinstance(e, (ast.FunctionDef, ast.ClassDef)): defined.add(e.name)
        st = symtable.symtable(src, p, "exec")
        miss = set()
        def walk(t):
            for s in t.get_symbols():
                nm = s.get_name()
                if t.get_type() == "module":
                    if s.is_referenced() and not s.is_assigned() and not s.is_imported() and nm not in defined and nm not in bi: miss.add(nm)
                elif s.is_global() and s.is_referenced() and nm not in defined and nm not in bi: miss.add(nm)
            for c in t.get_children(): walk(c)
        walk(st)
        if miss:
            bad += 1; print(os.path.relpath(p, ROOT), sorted(miss))
print("Module mit unbekannten Namen:", bad)
