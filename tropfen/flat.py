"""Alle Namen aller Module in EINEM Namensraum (wie früher die Einzeldatei) – für Tests und Skripte.
   Achtung: Zuweisungen an diesen Namensraum ändern das Verhalten NICHT (dafür z. B. tropfen.deps.HAS_NP setzen)."""
import importlib as _il
import pkgutil as _pu
import tropfen as _pkg

_SKIP = {"tropfen.flat", "tropfen.__main__"}
for _m in sorted(m.name for m in _pu.walk_packages(_pkg.__path__, "tropfen.")):
    if _m in _SKIP: continue
    _mod = _il.import_module(_m)
    for _k, _v in vars(_mod).items():
        if not _k.startswith("__"):
            globals().setdefault(_k, _v)
