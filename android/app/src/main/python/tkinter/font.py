"""tkinter.font für Android/WebView (tkweb) – Schriften werden in der Oberfläche als CSS umgesetzt."""
NORMAL, ROMAN, BOLD, ITALIC = "normal", "roman", "bold", "italic"
_NAMED = {}


class Font:
    def __init__(self, root=None, font=None, name=None, exists=False, **options):
        from tkweb.core import font_spec
        spec = font_spec(font) if font is not None else None
        self.options = {"family": "Segoe UI", "size": 10, "weight": NORMAL, "slant": ROMAN, "underline": 0,
                        "overstrike": 0}
        if spec:
            self.options.update(family=spec["family"], size=spec["size"], weight=BOLD if spec["bold"] else NORMAL,
                                slant=ITALIC if spec["italic"] else ROMAN)
        self.options.update(options)
        self.name = name or f"font{id(self)}"
        _NAMED[self.name] = self

    def _spec(self):
        fam = str(self.options.get("family", ""))
        mono = any(k in fam.lower() for k in ("consolas", "courier", "mono", "fixed"))
        return {"family": fam, "size": abs(int(self.options.get("size", 10) or 10)),
                "bold": self.options.get("weight") == BOLD, "italic": self.options.get("slant") == ITALIC,
                "mono": mono}

    def __str__(self):
        return self.name

    def actual(self, option=None, displayof=None):
        return self.options.get(option) if option else dict(self.options)

    def cget(self, option):
        return self.options.get(option)

    def config(self, **options):
        if not options: return dict(self.options)
        self.options.update(options)

    configure = config

    def copy(self):
        return Font(**self.options)

    def measure(self, text, displayof=None):
        return int(len(str(text)) * abs(int(self.options.get("size", 10) or 10)) * 0.75)

    def metrics(self, *options, **kw):
        size = abs(int(self.options.get("size", 10) or 10))
        m = {"ascent": int(size * 1.1), "descent": int(size * 0.3), "linespace": int(size * 1.5), "fixed": 0}
        if options: return m.get(options[0].lstrip("-"))
        return m


def families(root=None, displayof=None):
    return ("Segoe UI", "Consolas", "Arial", "Courier New")


def names(root=None):
    return tuple(_NAMED)


def nametofont(name, root=None):
    if name in _NAMED: return _NAMED[name]
    return Font(name=name, font=name)
