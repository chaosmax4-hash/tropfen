# Minimaler Tk-Ersatz für einen GUI-Rauchtest ohne Display (nur Logik, kein Zeichnen).
import time

class TclError(Exception): pass


class _Var:
    def __init__(self, master=None, value=None): self._v = value; self._cb = []
    def get(self): return self._v
    def set(self, v):
        self._v = v
        for cb in self._cb: cb("", "", "write")
    def trace_add(self, mode, cb): self._cb.append(cb)
class StringVar(_Var):
    def __init__(self, master=None, value=""): super().__init__(master, value)
class BooleanVar(_Var):
    def __init__(self, master=None, value=False): super().__init__(master, value)
class IntVar(_Var):
    def __init__(self, master=None, value=0): super().__init__(master, value)
    def get(self): return int(self._v)
class DoubleVar(_Var): pass

class Widget:
    def __init__(self, *a, **kw): self.kw = dict(kw); self.master = a[0] if a and isinstance(a[0], Widget) else None
    def pack_slaves(self): return []
    def winfo_children(self): return []
    def configure(self, **kw): self.kw.update(kw)
    config = configure
    def cget(self, k): return self.kw.get(k)
    def pack(self, *a, **k): self.packed = True; self.packung = dict(dict(side="top", fill="none", expand=0, padx=0, pady=0, anchor="center"), **k)
    def pack_info(self): return self.packung
    def pack_forget(self): self.packed = False
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return lambda *a, **k: None

class Text(Widget):
    def __init__(self, *a, **kw): super().__init__(*a, **kw); self.s = ""
    def get(self, a, b): return self.s if b == "end-1c" else self.s + "\n"
    def insert(self, idx, s, *tags): self.s = s + self.s if idx == "1.0" else self.s + s
    def delete(self, a, b): self.s = ""

class Canvas(Widget): pass
class Toplevel(Widget):
    _st = "normal"
    def withdraw(self): self._st = "withdrawn"
    def deiconify(self): self._st = "normal"
    def state(self): return self._st

class Tk(Widget):
    def __init__(self): super().__init__(); self._clip = ""
    def after(self, ms, fn):
        if getattr(fn, "__name__", "") in ("_takt", "_holen"): return      # laufen immer weiter (gui/wache.py, gui/leiste.py): hier nie
        time.sleep(ms / 1000); fn()
    def clipboard_clear(self): self._clip = ""
    def clipboard_append(self, s): self._clip += s
    def winfo_containing(self, x, y): return None

TkVersion = 8.6
