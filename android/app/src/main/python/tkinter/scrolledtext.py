"""tkinter.scrolledtext für Android/WebView (tkweb)."""
from tkweb.widgets import Text, Frame


class ScrolledText(Text):
    def __init__(self, master=None, **kw):
        self.frame = Frame(master)
        super().__init__(self.frame, **kw)
        self.pack(side="left", fill="both", expand=True)
        for m in ("pack", "grid", "place", "pack_forget", "grid_forget", "place_forget"):
            setattr(self, m, getattr(self.frame, m))
