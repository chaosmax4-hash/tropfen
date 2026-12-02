"""tkweb – die Widgets (tk und ttk teilen sich die Umsetzung, nur der Klassenname unterscheidet sich)."""
from tkweb import core
from tkweb.core import RT, TclError, call, jsonable, mark, queue_msg
from tkweb.base import (BaseWidget, BooleanVar, DoubleVar, Event, IntVar, Misc, StringVar, Variable, Wm, _var_of,
                        getboolean)
from tkweb.textmodel import TextModel


def _tclstr(v) -> str:
    if isinstance(v, bool): return "1" if v else "0"
    if isinstance(v, float) and v.is_integer(): return str(v)
    return "" if v is None else str(v)


# ================================================================ Fenster
class Tk(Wm, BaseWidget):
    _tkclass = "Tk"; _rcls = "Tk"; _defaults = {}

    def __init__(self, screenName=None, baseName=None, className="Tk", useTk=True, sync=False, use=None):
        self.master = None
        self._id = next(RT.ids)
        self._o = {}; self._binds = {}; self._geo = {"m": "root"}; self._packlist = []
        self._gcols = {}; self._grows = {}; self._grid_saved = None; self._flags = set(); self.children = {}
        self.widgetName = "tk"
        first = RT.root is None or not RT.root._alive()
        self._name = "." if first else f"tk{self._id}"
        self._w = "." if first else f".{self._name}"
        self._wm_init()
        self._win["title"] = (baseName or "tk")
        RT.widgets[self._id] = self
        RT.paths[self._w] = self
        if first: RT.root = self
        mark(self)

    def destroy(self):
        if not self._alive(): return
        BaseWidget.destroy(self)
        if RT.root is self:
            RT.root = None
            others = [w for w in RT.widgets.values() if isinstance(w, Tk)]
            if others: RT.root = others[0]
            else:
                RT.quit_flag = True
                if RT.platform is not None and hasattr(RT.platform, "on_root_destroyed"):
                    try: RT.platform.on_root_destroyed()
                    except Exception: pass
        core.flush(); core.wake()

    def report_callback_exception(self, exc, val, tb):
        core.report(exc, val, tb)

    def readprofile(self, baseName, className):
        pass

    def loadtk(self):
        pass


class Toplevel(Wm, BaseWidget):
    _tkclass = "Toplevel"; _rcls = "Toplevel"

    def __init__(self, master=None, cnf=None, **kw):
        kw = {**(cnf or {}), **kw}
        for k in ("class_", "screen", "use", "container", "colormap", "visual"): kw.pop(k, None)
        BaseWidget.__init__(self, master, **kw)
        self._wm_init()
        self._win["title"] = self._name.lstrip("!")
        self._geo = {"m": "toplevel"}
        mark(self)


# ================================================================ einfache Widgets
class Frame(BaseWidget):
    _tkclass = "Frame"; _rcls = "Frame"


class TFrame(Frame):
    _tkclass = "TFrame"


class LabelFrame(BaseWidget):
    _tkclass = "Labelframe"; _rcls = "LabelFrame"

    def _ropts(self):
        r = super()._ropts(); r["text"] = _tclstr(self._o.get("text", "")); return r


class TLabelframe(LabelFrame):
    _tkclass = "TLabelframe"


class Label(BaseWidget):
    _tkclass = "Label"; _rcls = "Label"

    def _ropts(self):
        r = super()._ropts()
        var = self._o.get("textvariable")
        r["text"] = var.get() if isinstance(var, Variable) else _tclstr(self._o.get("text", ""))
        if not isinstance(r["text"], str): r["text"] = _tclstr(r["text"])
        return r


class TLabel(Label):
    _tkclass = "TLabel"


class Message(Label):
    _tkclass = "Message"

    def _ropts(self):
        r = super()._ropts()
        if "width" in r: r["wraplength"] = r.pop("width")
        return r


class Button(BaseWidget):
    _tkclass = "Button"; _rcls = "Button"

    def invoke(self):
        if self._disabled(): return ""
        cmd = self._o.get("command")
        return cmd() if callable(cmd) else ""

    def flash(self):
        pass

    def _ropts(self):
        r = super()._ropts()
        var = self._o.get("textvariable")
        r["text"] = var.get() if isinstance(var, Variable) else _tclstr(self._o.get("text", ""))
        if "default" in self._o: r["default"] = str(self._o["default"])
        return r

    def _client_event(self, msg):
        if msg.get("k") == "invoke":
            call(self.invoke)
        else:
            super()._client_event(msg)


class TButton(Button):
    _tkclass = "TButton"


class Checkbutton(BaseWidget):
    _tkclass = "Checkbutton"; _rcls = "Checkbutton"

    def __init__(self, master=None, cnf=None, **kw):
        kw = {**(cnf or {}), **kw}
        if kw.get("variable") in (None, ""): kw["variable"] = IntVar(value=0)
        super().__init__(master, **kw)

    def _onoff(self):
        return self._o.get("onvalue", 1), self._o.get("offvalue", 0)

    def _checked(self):
        var = self._o.get("variable")
        if not isinstance(var, Variable): return False
        on, _off = self._onoff()
        return _tclstr(var._raw()) == _tclstr(on) or (isinstance(var, BooleanVar) and bool(var._raw()) and _tclstr(on) == "1")

    def _set_checked(self, on: bool):
        var = self._o.get("variable")
        onv, offv = self._onoff()
        if isinstance(var, Variable): var.set(onv if on else offv)
        mark(self)

    def invoke(self):
        if self._disabled(): return ""
        self._set_checked(not self._checked())
        cmd = self._o.get("command")
        return cmd() if callable(cmd) else ""

    def select(self):
        self._set_checked(True)

    def deselect(self):
        self._set_checked(False)

    def toggle(self):
        self._set_checked(not self._checked())

    def _ropts(self):
        r = super()._ropts()
        r["text"] = _tclstr(self._o.get("text", "")); r["checked"] = self._checked()
        return r

    def _client_event(self, msg):
        if msg.get("k") == "check":
            if self._disabled(): mark(self); return
            self._set_checked(bool(msg.get("v")))
            cmd = self._o.get("command")
            if callable(cmd): call(cmd)
        else:
            super()._client_event(msg)

    def state(self, statespec=None):
        if statespec is None:
            fl = set(self._flags)
            if self._checked(): fl.add("selected")
            return tuple(sorted(fl))
        if isinstance(statespec, str): statespec = statespec.split()
        rest = []
        for s in statespec:
            if s == "selected": self._set_checked(True)
            elif s == "!selected": self._set_checked(False)
            else: rest.append(s)
        return super().state(rest)

    def instate(self, statespec, callback=None, *args, **kw):
        if isinstance(statespec, str): statespec = statespec.split()
        sel = self._checked(); ok = True; rest = []
        for s in statespec:
            if s == "selected": ok = ok and sel
            elif s == "!selected": ok = ok and not sel
            else: rest.append(s)
        ok = ok and super().instate(rest)
        if ok and callback is not None: return callback(*args, **kw)
        return ok


class TCheckbutton(Checkbutton):
    _tkclass = "TCheckbutton"


class Radiobutton(BaseWidget):
    _tkclass = "Radiobutton"; _rcls = "Radiobutton"

    def _checked(self):
        var = self._o.get("variable")
        if not isinstance(var, Variable): return False
        return _tclstr(var._raw()) == _tclstr(self._o.get("value", ""))

    def invoke(self):
        if self._disabled(): return ""
        var = self._o.get("variable")
        if isinstance(var, Variable): var.set(self._o.get("value", ""))
        cmd = self._o.get("command")
        return cmd() if callable(cmd) else ""

    def select(self):
        var = self._o.get("variable")
        if isinstance(var, Variable): var.set(self._o.get("value", ""))

    def deselect(self):
        var = self._o.get("variable")
        if isinstance(var, Variable) and self._checked(): var.set("")

    def _ropts(self):
        r = super()._ropts()
        r["text"] = _tclstr(self._o.get("text", "")); r["checked"] = self._checked()
        var = self._o.get("variable")
        r["group"] = str(var) if isinstance(var, Variable) else ""
        return r

    def _client_event(self, msg):
        if msg.get("k") == "radio":
            if self._disabled(): mark(self); return
            call(self.invoke)
            mark(self)
        else:
            super()._client_event(msg)


class TRadiobutton(Radiobutton):
    _tkclass = "TRadiobutton"


# ================================================================ Eingabefelder
class Entry(BaseWidget):
    _tkclass = "Entry"; _rcls = "Entry"

    def __init__(self, master=None, cnf=None, **kw):
        self._val = ""; self._seq = 0
        super().__init__(master, cnf, **kw)

    def get(self):
        var = self._o.get("textvariable")
        if isinstance(var, Variable):
            v = var._raw()
            return v if isinstance(v, str) else _tclstr(v)
        return self._val

    def _set_value(self, s):
        var = self._o.get("textvariable")
        if isinstance(var, Variable): var.set(s)
        else: self._val = s
        mark(self)

    def _pos(self, index):
        s = self.get()
        if index in ("end", "END"): return len(s)
        if index in ("insert", "anchor", "sel.first", "sel.last"): return len(s)
        try: return max(0, min(len(s), int(index)))
        except (TypeError, ValueError): return len(s)

    def insert(self, index, string):
        if self._disabled() or "readonly" in self._flags: return
        s = self.get(); p = self._pos(index)
        self._set_value(s[:p] + str(string) + s[p:])

    def delete(self, first, last=None):
        if self._disabled() or "readonly" in self._flags: return
        s = self.get(); a = self._pos(first); b = a + 1 if last is None else self._pos(last)
        if b > a: self._set_value(s[:a] + s[b:])

    def index(self, index):
        return self._pos(index)

    def icursor(self, index): pass
    def select_range(self, start, end): pass
    selection_range = select_range
    def select_clear(self): pass
    selection_clear = select_clear
    def select_present(self): return False
    selection_present = select_present
    def select_adjust(self, index): pass
    def select_from(self, index): pass
    def select_to(self, index): pass
    def xview(self, *args): return (0.0, 1.0) if not args else None
    def xview_moveto(self, fraction): pass
    def xview_scroll(self, number, what): pass
    def scan_mark(self, x): pass
    def scan_dragto(self, x): pass
    def validate(self): return True
    def identify(self, x, y): return ""
    def bbox(self, index): return (0, 0, 0, 0)

    def _ropts(self):
        r = super()._ropts()
        r["value"] = self.get(); r["seq"] = self._seq
        if "show" in self._o: r["show"] = str(self._o["show"])
        return r

    def _client_event(self, msg):
        if msg.get("k") == "input":
            if self._disabled() or ("readonly" in self._flags and self._rcls == "Entry"):
                mark(self); return
            self._seq = max(self._seq, int(msg.get("seq") or 0))
            self._set_value(str(msg.get("v", "")))
            if any(k.startswith("KeyRelease") for k in self._binds) or self._binds.get("Key:"):
                self._fire("<KeyRelease>", Event(self, keysym="", char=""))
        else:
            super()._client_event(msg)


class TEntry(Entry):
    _tkclass = "TEntry"


class Combobox(Entry):
    _tkclass = "TCombobox"; _rcls = "Combobox"

    def current(self, newindex=None):
        vals = [_tclstr(v) for v in self._values()]
        if newindex is None:
            try: return vals.index(self.get())
            except ValueError: return -1
        i = int(newindex)
        if not 0 <= i < len(vals): raise TclError(f'index "{newindex}" out of range')
        self._set_value(vals[i])
        return None

    def set(self, value):
        self._set_value(_tclstr(value))

    def _values(self):
        v = self._o.get("values", ())
        if isinstance(v, str): v = v.split()
        return list(v or ())

    def _ropts(self):
        r = super()._ropts(); r["values"] = [_tclstr(v) for v in self._values()]; return r

    def _client_event(self, msg):
        k = msg.get("k")
        if k == "select":
            if self._disabled(): mark(self); return
            self._seq = max(self._seq, int(msg.get("seq") or 0))
            self._set_value(str(msg.get("v", "")))
            self._fire("<<ComboboxSelected>>", Event(self))
        elif k == "input":
            if "readonly" in self._flags: mark(self); return
            super()._client_event(msg)
        elif k == "focus":
            pc = self._o.get("postcommand")
            if callable(pc): call(pc)
            super()._client_event(msg)
        else:
            super()._client_event(msg)


class Spinbox(Entry):
    _tkclass = "Spinbox"; _rcls = "Spinbox"

    def _ropts(self):
        r = super()._ropts()
        for k in ("from_", "to", "increment"):
            if k in self._o: r[k.rstrip("_")] = core._num(self._o[k])
        if "values" in self._o:
            v = self._o["values"]; r["values"] = [_tclstr(x) for x in (v.split() if isinstance(v, str) else v)]
        return r

    def set(self, value):
        self._set_value(_tclstr(value))

    def _client_event(self, msg):
        super()._client_event(msg)
        if msg.get("k") == "input":
            cmd = self._o.get("command")
            if callable(cmd): call(cmd)


class TSpinbox(Spinbox):
    _tkclass = "TSpinbox"


class Scale(BaseWidget):
    _tkclass = "Scale"; _rcls = "Scale"

    def __init__(self, master=None, cnf=None, **kw):
        self._val = 0.0
        super().__init__(master, cnf, **kw)

    def get(self):
        var = self._o.get("variable")
        if isinstance(var, Variable):
            try: return float(var.get())
            except (TypeError, ValueError, TclError): return 0.0
        return self._val

    def set(self, value):
        var = self._o.get("variable")
        if isinstance(var, Variable): var.set(value)
        else: self._val = float(value)
        mark(self)

    def _ropts(self):
        r = super()._ropts()
        r["from"] = core._num(self._o.get("from_", 0)); r["to"] = core._num(self._o.get("to", 100))
        r["value"] = self.get(); r["resolution"] = core._num(self._o.get("resolution", 0)) or None
        return r

    def _client_event(self, msg):
        if msg.get("k") == "input":
            self.set(float(msg.get("v", 0)))
            cmd = self._o.get("command")
            if callable(cmd): call(cmd, str(self.get()))
        else:
            super()._client_event(msg)


class TScale(Scale):
    _tkclass = "TScale"


class Progressbar(BaseWidget):
    _tkclass = "TProgressbar"; _rcls = "Progressbar"

    def __init__(self, master=None, cnf=None, **kw):
        self._val = 0.0; self._running = False
        super().__init__(master, cnf, **kw)

    def _value(self):
        var = self._o.get("variable")
        if isinstance(var, Variable):
            try: return float(var.get())
            except (TypeError, ValueError, TclError): return 0.0
        return float(self._o.get("value", self._val) or 0)

    def start(self, interval=None):
        self._running = True; mark(self)

    def stop(self):
        self._running = False; mark(self)

    def step(self, amount=None):
        v = self._value() + (1.0 if amount is None else float(amount))
        mx = float(self._o.get("maximum", 100) or 100)
        if v >= mx: v = v - mx
        var = self._o.get("variable")
        if isinstance(var, Variable): var.set(v)
        else: self._o["value"] = v
        mark(self)

    def _ropts(self):
        r = super()._ropts()
        r["value"] = self._value(); r["maximum"] = float(self._o.get("maximum", 100) or 100)
        r["mode"] = str(self._o.get("mode", "determinate")); r["running"] = self._running
        return r


class Scrollbar(BaseWidget):
    _tkclass = "TScrollbar"; _rcls = "Scrollbar"

    def set(self, first, last=None):
        pass

    def get(self):
        return (0.0, 1.0)

    def activate(self, index=None): return None
    def delta(self, deltax, deltay): return 0.0
    def fraction(self, x, y): return 0.0
    def identify(self, x, y): return ""


class Separator(BaseWidget):
    _tkclass = "TSeparator"; _rcls = "Separator"


class Sizegrip(BaseWidget):
    _tkclass = "TSizegrip"; _rcls = "Separator"


# ================================================================ Text
class Text(TextModel, BaseWidget):
    _tkclass = "Text"; _rcls = "Text"

    def __init__(self, master=None, cnf=None, **kw):
        self._text_init()
        BaseWidget.__init__(self, master, cnf, **kw)

    def _ropts(self):
        r = BaseWidget._ropts(self)
        r["wrap"] = str(self._o.get("wrap", "char"))
        for k in ("spacing1", "spacing2", "spacing3"):
            if k in self._o: r[k] = core._num(self._o[k])
        r["tags"] = self._tag_ropts()
        return r

    def _client_event(self, msg):
        if msg.get("k") == "text":
            self._client_text(msg.get("v", ""), msg.get("seq"))
            if self._binds.get("<<Modified>>"): self._fire("<<Modified>>", Event(self))
        else:
            BaseWidget._client_event(self, msg)


# ================================================================ Canvas
class Canvas(BaseWidget):
    _tkclass = "Canvas"; _rcls = "Canvas"

    def __init__(self, master=None, cnf=None, **kw):
        self._items = {}; self._order = []; self._next_item = 1
        BaseWidget.__init__(self, master, cnf, **kw)

    @staticmethod
    def _flat(args):
        out = []
        for a in args:
            if isinstance(a, (list, tuple)): out.extend(Canvas._flat(a))
            else: out.append(float(a))
        return out

    def _create(self, kind, args, kw):
        iid = self._next_item; self._next_item += 1
        tags = kw.pop("tags", ())
        if isinstance(tags, str): tags = tags.split()
        it = {"type": kind, "coords": self._flat(args), "opts": dict(kw), "tags": list(tags)}
        self._items[iid] = it; self._order.append(iid)
        if kind == "window":
            w = kw.get("window")
            if w is not None:
                if w._geo is not None: w._ungeo()
                w._geo = {"m": "canvas", "canvas": self._id, "item": iid}
                mark(w)
        mark(self)
        return iid

    def create_line(self, *args, **kw): return self._create("line", args, kw)
    def create_rectangle(self, *args, **kw): return self._create("rectangle", args, kw)
    def create_oval(self, *args, **kw): return self._create("oval", args, kw)
    def create_polygon(self, *args, **kw): return self._create("polygon", args, kw)
    def create_arc(self, *args, **kw): return self._create("arc", args, kw)
    def create_text(self, *args, **kw): return self._create("text", args, kw)
    def create_window(self, *args, **kw): return self._create("window", args, kw)
    def create_image(self, *args, **kw): return self._create("image", args, kw)
    def create_bitmap(self, *args, **kw): return self._create("image", args, kw)

    def _find(self, tagOrId):
        if tagOrId is None: return []
        if isinstance(tagOrId, int) or (isinstance(tagOrId, str) and tagOrId.isdigit()):
            i = int(tagOrId); return [i] if i in self._items else []
        t = str(tagOrId)
        if t == "all": return list(self._order)
        return [i for i in self._order if t in self._items[i]["tags"]]

    def find_all(self): return tuple(self._order)
    def find_withtag(self, tagOrId): return tuple(self._find(tagOrId))
    def find_overlapping(self, x1, y1, x2, y2): return tuple(self._order)
    def find_enclosed(self, x1, y1, x2, y2): return ()
    def find_closest(self, x, y, halo=None, start=None): return tuple(self._order[-1:])

    def type(self, tagOrId):
        ids = self._find(tagOrId)
        return self._items[ids[0]]["type"] if ids else None

    def gettags(self, tagOrId):
        ids = self._find(tagOrId)
        return tuple(self._items[ids[0]]["tags"]) if ids else ()

    def addtag_withtag(self, newtag, tagOrId):
        for i in self._find(tagOrId):
            if newtag not in self._items[i]["tags"]: self._items[i]["tags"].append(newtag)

    def dtag(self, tagOrId, tagToDelete=None):
        for i in self._find(tagOrId):
            t = tagToDelete or tagOrId
            if t in self._items[i]["tags"]: self._items[i]["tags"].remove(t)

    def coords(self, tagOrId, *args):
        ids = self._find(tagOrId)
        if not ids: return []
        if not args: return list(self._items[ids[0]]["coords"])
        self._items[ids[0]]["coords"] = self._flat(args); mark(self)
        return None

    def move(self, tagOrId, xAmount, yAmount):
        for i in self._find(tagOrId):
            c = self._items[i]["coords"]
            self._items[i]["coords"] = [v + (xAmount if k % 2 == 0 else yAmount) for k, v in enumerate(c)]
        mark(self)

    def moveto(self, tagOrId, x="", y=""):
        for i in self._find(tagOrId):
            c = self._items[i]["coords"]
            if not c: continue
            dx = (float(x) - c[0]) if x != "" else 0.0; dy = (float(y) - c[1]) if y != "" else 0.0
            self._items[i]["coords"] = [v + (dx if k % 2 == 0 else dy) for k, v in enumerate(c)]
        mark(self)

    def itemconfigure(self, tagOrId, cnf=None, **kw):
        kw = {**(cnf or {}), **kw}
        ids = self._find(tagOrId)
        if not kw:
            return {k: (k, "", "", "", v) for k, v in (self._items[ids[0]]["opts"].items() if ids else [])}
        for i in ids:
            if "tags" in kw:
                t = kw.pop("tags"); self._items[i]["tags"] = t.split() if isinstance(t, str) else list(t)
            self._items[i]["opts"].update(kw)
        mark(self)
        return None

    itemconfig = itemconfigure

    def itemcget(self, tagOrId, option):
        ids = self._find(tagOrId)
        return self._items[ids[0]]["opts"].get(option, "") if ids else ""

    def delete(self, *args):
        for a in args:
            for i in self._find(a):
                it = self._items.pop(i, None)
                if i in self._order: self._order.remove(i)
                if it and it["type"] == "window":
                    w = it["opts"].get("window")
                    if w is not None and w._geo and w._geo.get("m") == "canvas":
                        w._geo = None; mark(w)
        mark(self)

    def _drop_window(self, w):
        for i in list(self._order):
            it = self._items[i]
            if it["type"] == "window" and it["opts"].get("window") is w:
                self._order.remove(i); self._items.pop(i, None)
        mark(self)

    def tag_raise(self, tagOrId, aboveThis=None):
        for i in self._find(tagOrId):
            self._order.remove(i); self._order.append(i)
        mark(self)

    def tag_lower(self, tagOrId, belowThis=None):
        for i in reversed(self._find(tagOrId)):
            self._order.remove(i); self._order.insert(0, i)
        mark(self)

    def lift(self, *args):
        if args: self.tag_raise(*args)

    tkraise = lift

    def lower(self, *args):
        if args: self.tag_lower(*args)

    def tag_bind(self, tagOrId, sequence=None, func=None, add=None):
        return f"tag{id(func)}"

    def tag_unbind(self, tagOrId, sequence, funcid=None):
        pass

    def bbox(self, *args):
        ids = []
        for a in args or ("all",): ids.extend(self._find(a))
        if not ids: return None
        xs, ys = [], []
        for i in ids:
            it = self._items[i]; c = it["coords"]
            if it["type"] == "window":
                w = it["opts"].get("window")
                ww = core._num(it["opts"].get("width", 0)) or float(self._client_size()[0])
                hh = core._num(it["opts"].get("height", 0)) or 2000.0
                if c: xs += [c[0], c[0] + ww]; ys += [c[1], c[1] + hh]
                continue
            if it["type"] == "text" and c:
                txt = str(it["opts"].get("text", "")); xs += [c[0] - 3 * len(txt), c[0] + 3 * len(txt)]
                ys += [c[1] - 8, c[1] + 8]; continue
            xs += c[0::2]; ys += c[1::2]
        if not xs: return None
        return (int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys)))

    def canvasx(self, screenx, gridspacing=None): return float(screenx)
    def canvasy(self, screeny, gridspacing=None): return float(screeny)

    def xview(self, *args): return (0.0, 1.0) if not args else None

    def yview(self, *args):
        if not args: return (0.0, 1.0)
        if args[0] == "moveto": self.yview_moveto(args[1])
        elif args[0] == "scroll": self.yview_scroll(args[1], args[2] if len(args) > 2 else "units")
        return None

    def xview_moveto(self, fraction): pass
    def xview_scroll(self, number, what): pass

    def yview_moveto(self, fraction):
        queue_msg({"op": "yview", "id": self._id, "f": float(fraction)})

    def yview_scroll(self, number, what="units"):
        queue_msg({"op": "yscroll", "id": self._id, "n": int(number), "what": str(what)})

    def scan_mark(self, x, y): pass
    def scan_dragto(self, x, y, gain=10): pass
    def postscript(self, cnf=None, **kw): return ""
    def select_clear(self): pass
    def focus(self, *args): return ""
    def icursor(self, *args): pass
    def index(self, tagOrId, index): return 0
    def insert(self, *args): pass
    def dchars(self, *args): pass

    def _ropts(self):
        r = super()._ropts()
        items = []
        for i in self._order:
            it = self._items[i]; o = {}
            for k, v in it["opts"].items():
                if k == "window": o["window"] = getattr(v, "_id", None)
                elif k == "font":
                    f = core.font_spec(v)
                    if f: o["font"] = f
                elif k in ("image", "bitmap"): continue
                else: o[k] = jsonable(v)
            items.append([i, it["type"], it["coords"], o])
        r["items"] = items
        if "scrollregion" in self._o: r["scrollregion"] = jsonable(self._o["scrollregion"])
        return r


# ================================================================ Treeview
class Treeview(BaseWidget):
    _tkclass = "Treeview"; _rcls = "Treeview"

    def __init__(self, master=None, cnf=None, **kw):
        self._items = {"": {"text": "", "values": [], "tags": [], "open": True, "children": [], "parent": None}}
        self._sel = []; self._focus = ""; self._heads = {}; self._colconf = {}; self._tagconf = {}; self._iid = 0
        BaseWidget.__init__(self, master, cnf, **kw)

    def _columns(self):
        c = self._o.get("columns", ())
        if isinstance(c, str): c = c.split()
        return [str(x) for x in c]

    def insert(self, parent, index, iid=None, **kw):
        parent = str(parent or "")
        if parent not in self._items: raise TclError(f'Item {parent} not found')
        if iid is None or iid == "":
            self._iid += 1; iid = f"I{self._iid:03X}"
            while iid in self._items: self._iid += 1; iid = f"I{self._iid:03X}"
        iid = str(iid)
        if iid in self._items: raise TclError(f'Item {iid} already exists')
        vals = kw.get("values", [])
        if isinstance(vals, str): vals = vals.split()
        tags = kw.get("tags", [])
        if isinstance(tags, str): tags = tags.split()
        self._items[iid] = {"text": _tclstr(kw.get("text", "")), "values": [_tclstr(v) for v in vals],
                            "tags": list(tags), "open": bool(kw.get("open", False)), "children": [],
                            "parent": parent}
        kids = self._items[parent]["children"]
        if index in ("end", "END") or not str(index).lstrip("-").isdigit() or int(index) >= len(kids):
            kids.append(iid)
        else:
            kids.insert(max(0, int(index)), iid)
        mark(self)
        return iid

    def _drop(self, iid):
        it = self._items.pop(iid, None)
        if it is None: return
        for c in list(it["children"]): self._drop(c)
        if iid in self._sel: self._sel.remove(iid)

    def delete(self, *items):
        for iid in items:
            if isinstance(iid, (list, tuple)): self.delete(*iid); continue
            iid = str(iid)
            if iid not in self._items or iid == "": continue
            p = self._items[iid]["parent"]
            if p in self._items and iid in self._items[p]["children"]: self._items[p]["children"].remove(iid)
            self._drop(iid)
        mark(self)

    def detach(self, *items):
        for iid in items:
            iid = str(iid); p = self._items.get(iid, {}).get("parent")
            if p in self._items and iid in self._items[p]["children"]: self._items[p]["children"].remove(iid)
        mark(self)

    def move(self, item, parent, index):
        item = str(item); self.detach(item)
        kids = self._items[str(parent)]["children"]
        if index in ("end",) or int(index) >= len(kids): kids.append(item)
        else: kids.insert(int(index), item)
        self._items[item]["parent"] = str(parent); mark(self)

    reattach = move

    def exists(self, item):
        return str(item) in self._items

    def get_children(self, item=None):
        return tuple(self._items.get(str(item or ""), {"children": []})["children"])

    def set_children(self, item, *newchildren):
        self._items[str(item)]["children"] = [str(c) for c in newchildren]; mark(self)

    def parent(self, item):
        return self._items[str(item)]["parent"] or ""

    def index(self, item):
        p = self.parent(item); return self._items[p]["children"].index(str(item))

    def next(self, item):
        p = self.parent(item); kids = self._items[p]["children"]; i = kids.index(str(item))
        return kids[i + 1] if i + 1 < len(kids) else ""

    def prev(self, item):
        p = self.parent(item); kids = self._items[p]["children"]; i = kids.index(str(item))
        return kids[i - 1] if i > 0 else ""

    def item(self, item, option=None, **kw):
        it = self._items.get(str(item))
        if it is None: raise TclError(f'Item {item} not found')
        if option is not None and not kw:
            return {"text": it["text"], "values": tuple(it["values"]), "tags": tuple(it["tags"]),
                    "open": it["open"], "image": ""}.get(option, "")
        if not kw:
            return {"text": it["text"], "image": "", "values": tuple(it["values"]) if it["values"] else "",
                    "open": int(it["open"]), "tags": tuple(it["tags"]) if it["tags"] else ""}
        for k, v in kw.items():
            if k == "values": it["values"] = [_tclstr(x) for x in (v.split() if isinstance(v, str) else v)]
            elif k == "tags": it["tags"] = v.split() if isinstance(v, str) else list(v)
            elif k == "text": it["text"] = _tclstr(v)
            elif k == "open": it["open"] = bool(v)
        mark(self)
        return None

    def set(self, item, column=None, value=None):
        it = self._items[str(item)]; cols = self._columns()
        if column is None:
            return {c: (it["values"][k] if k < len(it["values"]) else "") for k, c in enumerate(cols)}
        col = str(column)
        k = int(col[1:]) - 1 if col.startswith("#") else cols.index(col)
        if value is None: return it["values"][k] if k < len(it["values"]) else ""
        while len(it["values"]) <= k: it["values"].append("")
        it["values"][k] = _tclstr(value); mark(self)
        return None

    def heading(self, column, option=None, **kw):
        h = self._heads.setdefault(str(column), {"text": "", "anchor": "center"})
        if option is not None and not kw: return h.get(option, "")
        if not kw: return dict(h)
        h.update(kw); mark(self)
        return None

    def column(self, column, option=None, **kw):
        c = self._colconf.setdefault(str(column), {"width": 200, "anchor": "w", "stretch": True, "minwidth": 20})
        if option is not None and not kw: return c.get(option, "")
        if not kw: return dict(c, id=str(column))
        c.update(kw); mark(self)
        return None

    def tag_configure(self, tagname, option=None, **kw):
        t = self._tagconf.setdefault(str(tagname), {})
        if option is not None and not kw: return t.get(option, "")
        if not kw: return dict(t)
        t.update(kw); mark(self)
        return None

    def tag_has(self, tagname, item=None):
        if item is None: return tuple(i for i, it in self._items.items() if tagname in it["tags"])
        return tagname in self._items[str(item)]["tags"]

    def tag_bind(self, tagname, sequence=None, callback=None):
        return f"tag{id(callback)}"

    def selection(self, selop=None, items=None):
        if selop is None: return tuple(self._sel)
        return None

    def _sel_items(self, items):
        out = []
        for i in items:
            if isinstance(i, (list, tuple)): out.extend(str(x) for x in i)
            elif isinstance(i, str) and " " in i: out.extend(i.split())
            else: out.append(str(i))
        return [i for i in out if i in self._items and i != ""]

    def selection_set(self, *items):
        self._sel = self._sel_items(items); mark(self); self.event_generate("<<TreeviewSelect>>", when="tail")

    def selection_add(self, *items):
        for i in self._sel_items(items):
            if i not in self._sel: self._sel.append(i)
        mark(self); self.event_generate("<<TreeviewSelect>>", when="tail")

    def selection_remove(self, *items):
        rm = set(self._sel_items(items)); self._sel = [i for i in self._sel if i not in rm]
        mark(self); self.event_generate("<<TreeviewSelect>>", when="tail")

    def selection_toggle(self, *items):
        for i in self._sel_items(items):
            if i in self._sel: self._sel.remove(i)
            else: self._sel.append(i)
        mark(self); self.event_generate("<<TreeviewSelect>>", when="tail")

    def focus(self, item=None):
        if item is None: return self._focus
        self._focus = str(item); return None

    def see(self, item):
        queue_msg({"op": "treesee", "id": self._id, "iid": str(item)})

    def identify_row(self, y): return ""
    def identify_column(self, x): return "#0"
    def identify_region(self, x, y): return "nothing"
    def identify_element(self, x, y): return ""
    def identify(self, component, x, y): return ""
    def bbox(self, item, column=None): return ""

    def _rows(self, parent="", depth=0, out=None):
        out = [] if out is None else out
        for iid in self._items[parent]["children"]:
            it = self._items[iid]
            out.append([iid, depth, it["text"], it["values"], it["tags"], bool(it["children"]), it["open"]])
            if it["open"] and it["children"]: self._rows(iid, depth + 1, out)
        return out

    def _ropts(self):
        r = super()._ropts()
        show = self._o.get("show", "tree headings")
        if isinstance(show, (list, tuple)): show = " ".join(show)
        cols = self._columns()
        disp = self._o.get("displaycolumns", "#all")
        if disp not in ("#all", ("#all",), ["#all"]):
            cols = [c for c in (disp.split() if isinstance(disp, str) else disp) if c in cols] or cols
        r["show"] = str(show)
        r["cols"] = [[c, str(self._heads.get(c, {}).get("text", c)), str(self._colconf.get(c, {}).get("anchor", "w")),
                      core._num(self._colconf.get(c, {}).get("width", 0))] for c in cols]
        allcols = self._columns()
        r["colidx"] = [allcols.index(c) for c in cols]
        r["tree"] = [str(self._heads.get("#0", {}).get("text", "")), core._num(self._colconf.get("#0", {}).get("width", 0))]
        r["rows"] = self._rows()
        r["sel"] = list(self._sel)
        r["tagconf"] = {t: {k: (core.font_spec(v) if k == "font" else jsonable(v)) for k, v in c.items()}
                        for t, c in self._tagconf.items()}
        r["selectmode"] = str(self._o.get("selectmode", "extended"))
        return r

    def _client_event(self, msg):
        k = msg.get("k")
        if k == "tree_select":
            self._sel = self._sel_items(msg.get("sel", []))
            if self._sel: self._focus = self._sel[-1]
            self._fire("<<TreeviewSelect>>", Event(self))
        elif k == "tree_open":
            iid = str(msg.get("iid"))
            if iid in self._items:
                self._items[iid]["open"] = bool(msg.get("v")); mark(self)
                self._fire("<<TreeviewOpen>>" if msg.get("v") else "<<TreeviewClose>>", Event(self))
        elif k == "dblclick" and msg.get("iid"):
            self._focus = str(msg.get("iid"))
            self._fire("<Double-Button-1>", Event(self, num=1))
        else:
            super()._client_event(msg)


# ================================================================ Notebook / Panedwindow
class Notebook(BaseWidget):
    _tkclass = "TNotebook"; _rcls = "Notebook"

    def __init__(self, master=None, cnf=None, **kw):
        self._tabs = []; self._tabconf = {}; self._cur = None
        BaseWidget.__init__(self, master, cnf, **kw)

    def add(self, child, **kw):
        if child not in self._tabs: self._tabs.append(child)
        self._tabconf.setdefault(child._id, {"text": "", "state": "normal"}).update(kw)
        child._geo = {"m": "tab", "nb": self._id}; mark(child)
        if self._cur is None: self._cur = child
        mark(self)

    def insert(self, pos, child, **kw):
        if child in self._tabs: self._tabs.remove(child)
        i = len(self._tabs) if pos == "end" else int(pos)
        self._tabs.insert(i, child); self.add(child, **kw)

    def forget(self, tab_id):
        w = self._tab_widget(tab_id)
        if w in self._tabs: self._tabs.remove(w)
        if w is not None: w._geo = None; mark(w)
        if self._cur is w: self._cur = self._tabs[0] if self._tabs else None
        mark(self)

    def hide(self, tab_id):
        w = self._tab_widget(tab_id)
        if w is not None: self._tabconf[w._id]["state"] = "hidden"; mark(self)

    def _tab_widget(self, tab_id):
        if isinstance(tab_id, BaseWidget): return tab_id
        if tab_id == "current": return self._cur
        try: return self._tabs[int(tab_id)]
        except (ValueError, IndexError, TypeError): return RT.paths.get(str(tab_id))

    def select(self, tab_id=None):
        if tab_id is None: return str(self._cur) if self._cur is not None else ""
        self._cur = self._tab_widget(tab_id); mark(self)
        self.event_generate("<<NotebookTabChanged>>", when="tail")
        return None

    def tab(self, tab_id, option=None, **kw):
        w = self._tab_widget(tab_id)
        conf = self._tabconf.setdefault(w._id, {})
        if option is not None and not kw: return conf.get(option, "")
        if not kw: return dict(conf)
        conf.update(kw); mark(self)
        return None

    def tabs(self):
        return tuple(str(t) for t in self._tabs)

    def index(self, tab_id):
        if tab_id == "end": return len(self._tabs)
        w = self._tab_widget(tab_id)
        return self._tabs.index(w) if w in self._tabs else -1

    def enable_traversal(self): pass

    def _ropts(self):
        r = super()._ropts()
        r["tabs"] = [[t._id, _tclstr(self._tabconf.get(t._id, {}).get("text", "")),
                      str(self._tabconf.get(t._id, {}).get("state", "normal"))] for t in self._tabs if t._alive()]
        r["cur"] = self._cur._id if self._cur is not None and self._cur._alive() else None
        return r

    def _client_event(self, msg):
        if msg.get("k") == "tab":
            w = RT.widgets.get(msg.get("tab"))
            if w in self._tabs:
                self._cur = w; mark(self); self._fire("<<NotebookTabChanged>>", Event(self))
        else:
            super()._client_event(msg)


class Panedwindow(BaseWidget):
    _tkclass = "TPanedwindow"; _rcls = "Frame"

    def add(self, child, **kw):
        side = "left" if str(self._o.get("orient", "vertical")) == "horizontal" else "top"
        child.pack(side=side, fill="both", expand=True)

    def forget(self, child):
        child.pack_forget()

    def panes(self):
        return tuple(str(c) for c in self._packlist)

    def sashpos(self, index, newpos=None): return 0


PanedWindow = Panedwindow


# ================================================================ Listbox (einfach)
class Listbox(BaseWidget):
    _tkclass = "Listbox"; _rcls = "Listbox"

    def __init__(self, master=None, cnf=None, **kw):
        self._items = []; self._lsel = []
        BaseWidget.__init__(self, master, cnf, **kw)

    def insert(self, index, *elements):
        i = len(self._items) if index in ("end", "END") else int(index)
        for k, e in enumerate(elements): self._items.insert(i + k, _tclstr(e))
        mark(self)

    def delete(self, first, last=None):
        a = len(self._items) - 1 if first in ("end", "END") else int(first)
        b = a if last is None else (len(self._items) - 1 if last in ("end", "END") else int(last))
        del self._items[a:b + 1]; self._lsel = [i for i in self._lsel if i < len(self._items)]; mark(self)

    def get(self, first, last=None):
        a = int(first) if first not in ("end", "END") else len(self._items) - 1
        if last is None: return self._items[a] if 0 <= a < len(self._items) else ""
        b = len(self._items) - 1 if last in ("end", "END") else int(last)
        return tuple(self._items[a:b + 1])

    def size(self): return len(self._items)
    def curselection(self): return tuple(self._lsel)

    def selection_set(self, first, last=None):
        b = first if last is None else last
        for i in range(int(first), int(b) + 1):
            if i not in self._lsel: self._lsel.append(i)
        mark(self)

    select_set = selection_set

    def selection_clear(self, first, last=None):
        self._lsel = []; mark(self)

    select_clear = selection_clear
    def see(self, index): pass
    def activate(self, index): pass
    def nearest(self, y): return 0

    def _ropts(self):
        r = super()._ropts(); r["items"] = list(self._items); r["sel"] = list(self._lsel); return r

    def _client_event(self, msg):
        if msg.get("k") == "list_select":
            self._lsel = [int(i) for i in msg.get("sel", [])]
            self._fire("<<ListboxSelect>>", Event(self))
        else:
            super()._client_event(msg)


# ================================================================ Platzhalter
class Menu(BaseWidget):
    _tkclass = "Menu"; _rcls = "Hidden"

    def _noop(self, *a, **kw): return None
    add_command = add_cascade = add_checkbutton = add_radiobutton = add_separator = add = _noop
    insert_command = insert_cascade = delete = entryconfigure = entryconfig = post = unpost = tk_popup = _noop

    def index(self, index): return None


class Menubutton(Button):
    _tkclass = "Menubutton"


class OptionMenu(Button):
    _tkclass = "Menubutton"

    def __init__(self, master, variable, value, *values, **kw):
        super().__init__(master, textvariable=variable)


class PhotoImage:
    def __init__(self, name=None, cnf=None, master=None, **kw):
        self.name = name or f"pyimage{id(self)}"; self._w = kw.get("width", 0); self._h = kw.get("height", 0)

    def __str__(self): return self.name
    def width(self): return int(self._w or 0)
    def height(self): return int(self._h or 0)
    def blank(self): pass
    def configure(self, **kw): pass
    config = configure
    def cget(self, option): return ""
    def copy(self): return PhotoImage()
    def zoom(self, x, y=""): return PhotoImage()
    def subsample(self, x, y=""): return PhotoImage()
    def put(self, data, to=None): pass
    def get(self, x, y): return (0, 0, 0)
    def write(self, filename, format=None, from_coords=None): pass
    def type(self): return "photo"


BitmapImage = PhotoImage


class Style:
    _store = {}

    def __init__(self, master=None):
        pass

    def configure(self, style, query_opt=None, **kw):
        d = Style._store.setdefault(style, {})
        if query_opt is not None: return d.get(query_opt, "")
        if not kw: return dict(d)
        d.update(kw)
        return None

    def map(self, style, query_opt=None, **kw):
        return {} if query_opt is None else []

    def lookup(self, style, option, state=None, default=None):
        return Style._store.get(style, {}).get(option, default if default is not None else "")

    def layout(self, style, layoutspec=None): return []
    def element_create(self, elementname, etype, *args, **kw): pass
    def element_names(self): return ()
    def element_options(self, elementname): return ()
    def theme_create(self, themename, parent=None, settings=None): pass
    def theme_settings(self, themename, settings): pass
    def theme_names(self): return ("default",)
    def theme_use(self, themename=None): return "default" if themename is None else None
