"""Hilfe-Fenster (3.9.7): links die Kapitel zum Anklicken, rechts der Text, oben die Suche mit allen Treffern.
   Der Text kommt aus help*.py (je Sprache einer) und bricht an der Fensterbreite um – auch mit großer Schrift.
   Am Handy steht statt der Spalte links das Inhaltsverzeichnis im Text; „Kapitel 8“ im Text führt überall dorthin."""
import importlib, re, tkinter as tk
from tkinter import ttk

from tropfen import i18n
from tropfen.gui import bausteine as B, mass, theme
from tropfen.gui.help import HELP_TEXT, art, stuecke
from tropfen.i18n import t as _t
from tropfen.version import VERSION, stand_text


def hilfe_text() -> str:
    """Hilfe in der gewählten Sprache (andere Sprachen: Englisch)."""
    if i18n.LANG == "de": return HELP_TEXT
    for sprache in (i18n.LANG, "en"):
        try: return importlib.import_module(f"tropfen.gui.help_{sprache}").HELP_TEXT
        except (ImportError, AttributeError): pass
    return HELP_TEXT


class HilfeFenster(B.Fenster):
    def __init__(self, app, kapitel=None):
        super().__init__(app, _t(f"Hilfe – Tropfen {VERSION} (Stand {stand_text()})"), 1140, 860, polster=(12, 10), mindest=(420, 360))
        f, web = self.innen, mass.web()
        zeilen = hilfe_text().strip("\n").split("\n")
        if not web:                                                # am PC stehen die Kapitel links, im Text wären sie doppelt
            erste = next(i for i, z in enumerate(zeilen) if art(z) == "part"); zeilen = zeilen[:1] + zeilen[erste:]
        koepfe = [(z, i, art(z)) for i, z in enumerate(zeilen, start=1) if art(z) in ("part", "h2")]
        self.kapitel = {z.split(".")[0]: i for z, i, a in koepfe if a == "h2"}
        # ---- Suche
        k = B.Fluss(f); k.pack(fill="x", pady=(0, 8))
        self.q = tk.StringVar(value="")
        if not web: k.dazu(ttk.Label(k, text="Suchen:"), mit=True)
        e = k.dazu(ttk.Entry(k, textvariable=self.q, width=20 if web else 28)); e.bind("<Return>", lambda _e: self.suchen())
        k.dazu(ttk.Button(k, text="Suchen", command=self.suchen, style="Haupt.TButton"))
        self.gefunden = tk.StringVar(value="")
        k.dazu(ttk.Label(k, textvariable=self.gefunden, foreground=theme.farbe("mut")))
        if not web: k.dazu(ttk.Button(k, text="Schließen", command=self.destroy), rechts=True)       # (am Handy: „×“ oben)
        if web:                                                    # Handy: Auswahlliste statt Spalte links
            self.wahl = tk.StringVar(value="Kapitel wählen…")
            box = ttk.Combobox(f, textvariable=self.wahl, state="readonly", values=[i18n.Text(z, z) for z, _i, a in koepfe if a == "h2"])
            box.pack(fill="x", pady=(0, 6)); box.bind("<<ComboboxSelected>>", lambda _e: self.springen(self.wahl.get().split(".")[0]))
        body = ttk.Frame(f); body.pack(fill="both", expand=True)
        self.baum = None
        if not web:
            links = ttk.Frame(body); links.pack(side="left", fill="y", padx=(0, 10))
            self.baum = b = ttk.Treeview(links, show="tree", selectmode="browse")
            b.column("#0", width=min(max(theme.breite(z) for z, _i, _a in koepfe) + mass.px(52), mass.px(430)), stretch=False)
            B.mit_leiste(b)
            teil = ""
            for z, i, a in koepfe:
                if a == "part": teil = b.insert("", "end", iid=f"t{i}", text=z, open=True, tags=("teil",))
                else: b.insert(teil, "end", iid=f"k{z.split('.')[0]}", text=z)
            b.tag_configure("teil", font=theme.schrift("fett"))
            b.bind("<<TreeviewSelect>>", self._gewaehlt)
        # Chinesisch und Japanisch kennen keine Leerzeichen zwischen Wörtern: dort nach jedem Zeichen umbrechen
        self.txt = t = tk.Text(body, wrap="char" if i18n.LANG in ("zh", "ja") else "word", padx=mass.px(16), pady=mass.px(10), font=theme.schrift("text"))
        B.mit_leiste(t)
        t.tag_configure("h1", font=theme.schrift("titel"), spacing1=mass.px(4), spacing3=mass.px(6))
        t.tag_configure("part", font=theme.schrift("gross"), foreground=theme.farbe("blau"), spacing1=mass.px(14), spacing3=mass.px(4))
        t.tag_configure("h2", font=theme.schrift("gross"), spacing1=mass.px(12), spacing3=mass.px(5))
        t.tag_configure("leer", font=(theme.schrift("klein") if web else ("Segoe UI", 4)))
        t.tag_configure("code", font=theme.schrift("mono"), lmargin1=mass.px(16), lmargin2=mass.px(34), spacing3=mass.px(2))
        for n in range(0, 13):                                     # Einzug: „e“ Absatz, „p“ Aufzählung (Folgezeilen hinter dem Punkt)
            t.tag_configure(f"e{n}", lmargin1=mass.px(n * 5), lmargin2=mass.px(n * 5), spacing3=mass.px(3))
            t.tag_configure(f"p{n}", lmargin1=mass.px(n * 5), lmargin2=mass.px(n * 5 + 12), spacing3=mass.px(3))
        t.tag_configure("fett", font=theme.schrift("fett"))
        t.tag_configure("ziel", foreground=theme.farbe("blau"))
        t.tag_configure("link", foreground=theme.farbe("blau"), underline=True)
        for nr in self.kapitel: t.tag_bind("zu" + nr, "<Button-1>", lambda _e, nr=nr: self.springen(nr))
        t.tag_bind("link", "<Enter>", lambda _e: t.configure(cursor="hand2"))
        t.tag_bind("link", "<Leave>", lambda _e: t.configure(cursor=""))
        t.tag_configure("treffer", background="#ffe066", foreground="#1d2130")
        t.tag_configure("hier", background="#ff9f43", foreground="#1d2130")
        for z in zeilen:
            a = art(z)
            if not z: t.insert("end", "\n", "leer")
            elif a == "code": t.insert("end", z.lstrip(" |") + "\n", a)
            elif a in ("h1", "part", "h2"): t.insert("end", z + "\n", a)
            else:
                kern = z.lstrip(" "); e_ = f"{'p' if re.match(r'• |[0-9]+[.)] ', kern) else 'e'}{min(12, len(z) - len(kern))}"
                if a == "inhalt": a = art(kern)
                if a == "h2": t.insert("end", kern, (e_, "ziel", "zu" + kern.split(".")[0]))
                elif a == "part": t.insert("end", kern, (e_, "fett"))
                else:
                    for text, fett, kap in stuecke(z): t.insert("end", text, (e_, "link", "zu" + kap) if kap else (e_, "fett") if fett else e_)
                t.insert("end", "\n", e_)
        t.configure(state="disabled")
        t.bind("<Button-1>", lambda _e: t.focus_set())             # markieren und kopieren geht, ändern nicht
        self.treffer, self.nr, self.letzte = [], -1, None
        if kapitel: self.after(150, lambda: self.springen(str(kapitel)))
        if not web: self.after(200, e.focus_set)

    def springen(self, nr: str):
        i = self.kapitel.get(nr)
        if i is None: return
        t = self.txt; t.see(f"{i}.0")
        if not mass.web():                                         # Kapitel ganz nach oben (am Handy macht das see() selbst)
            t.update_idletasks(); z = t.dlineinfo(f"{i}.0")
            if z: t.yview_scroll(z[1] - mass.px(8), "pixels")
        if self.baum is not None and self.baum.selection() != (f"k{nr}",): self.baum.selection_set(f"k{nr}"); self.baum.see(f"k{nr}")

    def _gewaehlt(self, _e):
        s = self.baum.selection()
        if s and s[0].startswith("k"): self.springen(s[0][1:])

    def suchen(self):
        """Alle Treffer markieren; noch einmal „Suchen“ oder Enter = nächster."""
        s, t = self.q.get().strip(), self.txt
        if s != self.letzte:
            self.letzte, self.treffer, self.nr = s, [], -1
            t.tag_remove("treffer", "1.0", "end"); t.tag_remove("hier", "1.0", "end")
            pos = "1.0"
            while s:
                pos = t.search(s, pos, stopindex="end", nocase=True)
                if not pos: break
                ende = f"{pos}+{len(s)}c"
                self.treffer.append((str(pos), ende)); t.tag_add("treffer", pos, ende); pos = ende
        if not s: self.gefunden.set(""); return
        if not self.treffer: self.gefunden.set("nichts gefunden"); return
        self.nr = (self.nr + 1) % len(self.treffer)
        t.tag_remove("hier", "1.0", "end")
        a, e = self.treffer[self.nr]; t.tag_add("hier", a, e); t.see(a)
        self.gefunden.set(_t(f"Treffer {self.nr + 1} von {len(self.treffer)}"))
