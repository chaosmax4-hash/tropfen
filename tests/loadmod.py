import importlib, importlib.machinery, importlib.util, os, sys


def load(path, name="T"):
    """Lädt Tropfen für die Tests: ein Programmordner (mit Paket „tropfen/“) bzw. dessen Tropfen.pyw wird als
       Paket importiert (flacher Namensraum tropfen.flat); einzelne ältere .pyw-Dateien (ref/) direkt."""
    p = os.path.abspath(path)
    root = p if os.path.isdir(p) else os.path.dirname(p)
    if os.path.isdir(os.path.join(root, "tropfen")) and (os.path.isdir(p) or os.path.basename(p).lower() == "tropfen.pyw"):
        if root not in sys.path: sys.path.insert(0, root)
        m = importlib.import_module("tropfen.flat"); sys.modules[name] = m
        if "fake_tk" in (getattr(sys.modules.get("tkinter"), "__file__", "") or ""):      # nachgebautes Tk: Fehler zählt dort das Meldungsfenster mit
            from tkinter import messagebox
            from tropfen.gui import bausteine
            bausteine.fehler = lambda app, titel, satz, kapitel=None, eltern=None: messagebox.showerror(titel, satz)
        return m
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    m = importlib.util.module_from_spec(spec); sys.modules[name] = m; loader.exec_module(m); return m
