"""tkinter für Android/WebView (tkweb). Bildet die von Tropfen benutzte tkinter-API nach."""
from tkweb.core import RT, TclError
from tkweb.base import (Variable, StringVar, IntVar, DoubleVar, BooleanVar, Event, EventType, Misc, Wm,
                        BaseWidget, getboolean, getint, getdouble)
from tkweb.widgets import (Tk, Toplevel, Frame, LabelFrame, Label, Message, Button, Checkbutton, Radiobutton, Entry,
                           Spinbox, Scale, Scrollbar, Text, Canvas, Listbox, Menu, Menubutton, OptionMenu,
                           PhotoImage, BitmapImage, PanedWindow)
from tkinter.constants import *  # noqa: F401,F403
import tkweb.dialogs  # noqa: F401

Widget = BaseWidget
TKWEB = True                     # Kennzeichen: Oberfläche läuft über tkweb (Android/WebView)
TkVersion = 8.6
TclVersion = 8.6
wantobjects = 1
READABLE, WRITABLE, EXCEPTION = 2, 4, 8


def mainloop(n=0):
    if RT.root is not None: RT.root.mainloop(n)


def NoDefaultRoot():
    pass


def image_names():
    return ()


def image_types():
    return ("photo", "bitmap")


def Tcl(screenName=None, baseName=None, className="Tk", useTk=False):
    return Tk(screenName, baseName, className, useTk)


def __getattr__(name):
    if name == "_default_root": return RT.root
    raise AttributeError(f"module 'tkinter' has no attribute '{name}'")
