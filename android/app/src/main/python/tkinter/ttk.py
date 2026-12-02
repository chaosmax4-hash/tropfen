"""tkinter.ttk für Android/WebView (tkweb)."""
from tkweb.base import BaseWidget as Widget
from tkweb.widgets import (TFrame as Frame, TLabel as Label, TButton as Button, TCheckbutton as Checkbutton,
                           TRadiobutton as Radiobutton, TEntry as Entry, Combobox, TSpinbox as Spinbox,
                           TScale as Scale, Progressbar, Scrollbar, Separator, Sizegrip, Notebook, Panedwindow,
                           Treeview, TLabelframe as Labelframe, Menubutton, OptionMenu, Style)

LabelFrame = Labelframe
PanedWindow = Panedwindow
__version__ = "0.3.1"


class LabeledScale(Frame):
    def __init__(self, master=None, variable=None, from_=0, to=10, **kw):
        super().__init__(master, **kw)
        self.scale = Scale(self, variable=variable, from_=from_, to=to); self.scale.pack(fill="x")
        self.label = Label(self); self.variable = variable


def setup_master(master=None):
    from tkweb.core import RT
    return master or RT.root


def tclobjs_to_py(adict):
    return adict
