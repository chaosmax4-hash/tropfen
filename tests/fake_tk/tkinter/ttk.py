from . import Widget
class Frame(Widget): pass
class LabelFrame(Widget): pass
class Label(Widget): pass
class Button(Widget):
    def invoke(self): return self.kw["command"]()
class Entry(Widget): pass
class Checkbutton(Widget): pass
class Radiobutton(Widget): pass
class Combobox(Widget): pass
class Scrollbar(Widget): pass
class Treeview(Widget):
    def __init__(self, *a, **kw): super().__init__(*a, **kw); self.rows = []
    def insert(self, parent, index, values=(), **kw): self.rows.append(tuple(values)); return str(len(self.rows))
    def get_children(self, *a): return [str(i + 1) for i in range(len(self.rows))]
    def delete(self, *items): self.rows = []
class Progressbar(Widget): pass
class Notebook(Widget): pass
class Separator(Widget): pass
