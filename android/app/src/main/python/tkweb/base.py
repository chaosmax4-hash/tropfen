"""tkweb – Variablen, Ereignisse, Misc/Wm/Widget-Grundklassen mit pack/grid/place."""
import sys, time
from tkweb import core
from tkweb.core import RT, TclError, call, jsonable, mark, pad2, pad4, queue_msg


# ================================================================ Variablen
class Variable:
    _default = ""

    def __init__(self, master=None, value=None, name=None):
        self._name = name or f"PY_VAR{next(RT.var_ids)}"
        self._tk = master
        self._value = self._default if value is None else value
        self._traces = []                      # (modes, cbname, callback)
        self._widgets = set()
        self._cbn = 0
        RT.vars[self._name] = self

    def __str__(self):
        return self._name

    def __eq__(self, other):
        return isinstance(other, Variable) and other.__class__ is self.__class__ and other._name == self._name

    def __hash__(self):
        return hash(self._name)

    def set(self, value):
        self._value = value
        for wid in list(self._widgets):
            w = RT.widgets.get(wid)
            if w is None: self._widgets.discard(wid)
            else: w._var_changed(self)
        self._fire("write")

    initialize = set

    def _raw(self):
        return self._value

    def get(self):
        self._fire("read")
        return self._value

    def _fire(self, mode):
        for modes, _n, cb in list(self._traces):
            if mode in modes: call(cb, self._name, "", mode)

    def trace_add(self, mode, callback):
        modes = (mode,) if isinstance(mode, str) else tuple(mode)
        self._cbn += 1; cbname = f"{self._cbn}{id(callback)}{callback.__name__ if hasattr(callback, '__name__') else ''}"
        self._traces.append((modes, cbname, callback))
        return cbname

    def trace_remove(self, mode, cbname):
        self._traces = [t for t in self._traces if t[1] != cbname]

    def trace_info(self):
        return [(t[0], t[1]) for t in self._traces]

    _legacy = {"w": "write", "r": "read", "u": "unset", "a": "array"}

    def trace_variable(self, mode, callback):
        return self.trace_add([self._legacy.get(m, m) for m in mode], callback)

    trace = trace_variable

    def trace_vdelete(self, mode, cbname):
        self.trace_remove(mode, cbname)

    def trace_vinfo(self):
        return [("".join(m[0] for m in t[0]), t[1]) for t in self._traces]


class StringVar(Variable):
    _default = ""

    def get(self):
        v = super().get()
        return v if isinstance(v, str) else str(v)


class IntVar(Variable):
    _default = 0

    def get(self):
        v = super().get()
        if isinstance(v, bool): return int(v)
        if isinstance(v, int): return v
        try:
            return int(v)
        except (TypeError, ValueError):
            try:
                return int(float(v))
            except (TypeError, ValueError):
                raise TclError(f'expected integer but got "{v}"') from None


class DoubleVar(Variable):
    _default = 0.0

    def get(self):
        v = super().get()
        try:
            return float(v)
        except (TypeError, ValueError):
            raise TclError(f'expected floating-point number but got "{v}"') from None


class BooleanVar(Variable):
    _default = False

    def set(self, value):
        super().set(bool(getboolean(value)) if isinstance(value, str) else bool(value))

    initialize = set

    def get(self):
        v = super().get()
        if isinstance(v, str): return bool(getboolean(v))
        return bool(v)


def getboolean(s):
    if isinstance(s, (bool, int, float)): return bool(s)
    t = str(s).strip().lower()
    if t in ("1", "true", "yes", "on", "t", "y"): return True
    if t in ("0", "false", "no", "off", "f", "n", ""): return False
    raise TclError(f'expected boolean value but got "{s}"')


def getint(s):
    return int(s)


def getdouble(s):
    return float(s)


def _var_of(v):
    """textvariable/variable: Variable-Objekt oder Name (str)."""
    if v is None or v == "": return None
    if isinstance(v, Variable): return v
    name = str(v)
    var = RT.vars.get(name)
    if var is None: var = StringVar(name=name)
    return var


# ================================================================ Ereignisse
class EventType(str):
    pass


class Event:
    def __init__(self, widget=None, **kw):
        self.widget = widget
        self.x = self.y = self.x_root = self.y_root = 0
        self.width = self.height = 0
        self.keysym = self.char = ""
        self.keycode = self.num = self.delta = self.state = 0
        self.type = EventType("")
        self.time = int(time.monotonic() * 1000)
        self.serial = 0
        self.__dict__.update(kw)

    def __repr__(self):
        return f"<Event {self.type} widget={self.widget}>"


def norm_seq(seq: str) -> str:
    """Bindungsfolgen vereinheitlichen: <Return> = <Key-Return> = <KeyPress-Return>; <1> = <Button-1> …"""
    s = str(seq).strip()
    if s.startswith("<<") and s.endswith(">>"): return s
    if not (s.startswith("<") and s.endswith(">")):
        return "Key:" + s if len(s) == 1 else s
    parts = [p for p in s[1:-1].split("-") if p]
    mods = []
    while parts and parts[0] in ("Double", "Triple", "Control", "Shift", "Alt", "Meta", "Lock", "Mod1", "Command",
                                 "Option", "B1", "B2", "B3"):
        mods.append(parts.pop(0))
    if not parts: return ":".join(mods)
    head = parts[0]
    if head in ("KeyPress", "Key"):
        base = "Key:" + (parts[1] if len(parts) > 1 else "")
    elif head in ("ButtonPress", "Button"):
        base = "Button:" + (parts[1] if len(parts) > 1 else "")
    elif head in ("ButtonRelease",):
        base = "ButtonRelease:" + (parts[1] if len(parts) > 1 else "")
    elif head.isdigit():
        base = "Button:" + head
    elif head == "KeyRelease":
        base = "KeyRelease:" + (parts[1] if len(parts) > 1 else "")
    elif head in ("Configure", "FocusIn", "FocusOut", "Destroy", "Enter", "Leave", "Motion", "MouseWheel", "Map",
                  "Unmap", "Visibility", "Expose", "Activate", "Deactivate"):
        base = head
    else:
        base = "Key:" + head
    return ":".join(mods + [base]) if mods else base


# ================================================================ Misc
class Misc:
    _w = "."
    master = None

    # ---- Zeitgeber
    def after(self, ms, func=None, *args):
        if func is None:
            time.sleep(float(ms) / 1000.0); return None
        return core.add_timer(ms, func, args)

    def after_idle(self, func, *args):
        return core.add_timer(0, func, args)

    def after_cancel(self, id):
        if id: core.cancel_timer(id)

    def after_info(self, id=None):
        return tuple(RT.timer_map) if id is None else ()

    # ---- Schleife
    def mainloop(self, n=0):
        RT.quit_flag = False
        core.flush()
        while not RT.quit_flag and RT.root is not None:
            core.step(0.25)
        RT.quit_flag = False

    def quit(self):
        RT.quit_flag = True; core.wake()

    def update(self):
        core.step(0)

    def update_idletasks(self):
        core.flush()

    def wait_window(self, window=None):
        w = window if window is not None else self
        core.run_until(lambda: not w._alive())

    def wait_variable(self, name="PY_VAR"):
        var = _var_of(name)
        box = {"hit": False}
        cb = var.trace_add("write", lambda *a: box.__setitem__("hit", True))
        try:
            core.run_until(lambda: box["hit"])
        finally:
            var.trace_remove("write", cb)

    waitvar = wait_variable

    def wait_visibility(self, window=None):
        return None

    # ---- Bindungen
    def bind(self, sequence=None, func=None, add=None):
        if sequence is None: return tuple(self._binds)
        key = norm_seq(sequence)
        if func is None: return self._binds.get(key, [])
        lst = self._binds.setdefault(key, [])
        if not (add and str(add).startswith("+")): lst.clear()
        lst.append(func)
        self._bind_changed()
        return f"bind{id(func)}"

    def unbind(self, sequence, funcid=None):
        key = norm_seq(sequence)
        if funcid is None: self._binds.pop(key, None)
        else: self._binds[key] = [f for f in self._binds.get(key, []) if f"bind{id(f)}" != funcid]
        self._bind_changed()

    def bind_all(self, sequence=None, func=None, add=None):
        key = norm_seq(sequence)
        lst = RT.bind_all.setdefault(key, [])
        if not (add and str(add).startswith("+")): lst.clear()
        if func is not None: lst.append(func)
        return f"bind{id(func)}"

    def unbind_all(self, sequence):
        RT.bind_all.pop(norm_seq(sequence), None)

    def bind_class(self, className, sequence=None, func=None, add=None):
        d = RT.bind_class.setdefault(className, {})
        key = norm_seq(sequence)
        lst = d.setdefault(key, [])
        if not (add and str(add).startswith("+")): lst.clear()
        if func is not None: lst.append(func)
        return f"bind{id(func)}"

    def unbind_class(self, className, sequence):
        RT.bind_class.get(className, {}).pop(norm_seq(sequence), None)

    def bindtags(self, tagList=None):
        return (self._w, self.winfo_class(), str(self.winfo_toplevel()), "all")

    def _bind_changed(self):
        mark(self)

    def _fire(self, sequence, event=None, toplevel=True):
        """Bindungen in Tk-Reihenfolge: Widget, Klasse, Fenster, „all“. "break" beendet die Kette."""
        key = norm_seq(sequence)
        ev = event or Event(self)
        if not ev.type: ev.type = EventType(key)
        chain = [self._binds.get(key, []), RT.bind_class.get(self.winfo_class(), {}).get(key, [])]
        top = self.winfo_toplevel() if toplevel else None
        if top is not None and top is not self: chain.append(top._binds.get(key, []))
        chain.append(RT.bind_all.get(key, []))
        for handlers in chain:
            for h in list(handlers):
                if call(h, ev) == "break": return "break"
        return None

    def event_generate(self, sequence, **kw):
        ev = Event(self, **{k: v for k, v in kw.items() if k != "when"})
        if kw.get("when") == "tail":
            core.add_timer(0, self._fire, (sequence, ev))
        else:
            self._fire(sequence, ev)

    def event_add(self, virtual, *sequences): pass
    def event_delete(self, virtual, *sequences): pass
    def event_info(self, virtual=None): return ()

    # ---- Fokus
    def focus_set(self):
        RT.focus = self
        queue_msg({"op": "focus", "id": self._id})

    focus = focus_set

    def focus_force(self):
        self.focus_set()

    def focus_get(self):
        return RT.focus

    focus_displayof = focus_get
    focus_lastfor = focus_get

    def tk_focusNext(self): return None
    def tk_focusPrev(self): return None

    def grab_set(self): pass
    def grab_set_global(self): self.grab_set()
    def grab_release(self): pass
    def grab_current(self): return None
    def grab_status(self): return None

    # ---- Zwischenablage
    def clipboard_clear(self, **kw):
        RT.clipboard = ""
        if RT.platform is not None: RT.platform.clipboard_set("")

    def clipboard_append(self, string, **kw):
        RT.clipboard = getattr(RT, "clipboard", "") + str(string)
        if RT.platform is not None: RT.platform.clipboard_set(RT.clipboard)
        queue_msg({"op": "clip", "text": RT.clipboard})

    def clipboard_get(self, **kw):
        if RT.platform is not None:
            v = RT.platform.clipboard_get()
            if v is not None: return v
        v = getattr(RT, "clipboard", "")
        if not v: raise TclError("CLIPBOARD selection doesn't exist or form \"STRING\" not defined")
        return v

    def selection_get(self, **kw):
        return self.clipboard_get()

    def bell(self, displayof=0):
        queue_msg({"op": "bell"})

    # ---- Sonstiges
    def option_add(self, pattern, value, priority=None): pass
    def option_clear(self): pass
    def option_get(self, name, className): return ""
    def option_readfile(self, fileName, priority=None): pass

    def register(self, func, subst=None, needcleanup=1):
        name = f"py{id(func)}{getattr(func, '__name__', '')}"
        RT.__dict__.setdefault("commands", {})[name] = func
        return name

    _register = register

    def deletecommand(self, name):
        RT.__dict__.get("commands", {}).pop(name, None)

    def nametowidget(self, name):
        name = str(name)
        if name in RT.paths: return RT.paths[name]
        if not name.startswith("."):
            base = "" if self._w == "." else self._w
            full = f"{base}.{name}"
            if full in RT.paths: return RT.paths[full]
        raise KeyError(name)

    _nametowidget = nametowidget

    def _root(self):
        w = self
        while w.master is not None: w = w.master
        return w

    def getvar(self, name="PY_VAR"):
        return _var_of(name).get()

    def setvar(self, name="PY_VAR", value="1"):
        _var_of(name).set(value)

    def getboolean(self, s): return getboolean(s)
    def getint(self, s): return int(s)
    def getdouble(self, s): return float(s)

    def image_names(self): return ()
    def image_types(self): return ("photo",)

    def tk_setPalette(self, *a, **kw): pass
    def tk_bisque(self): pass
    def tk_strictMotif(self, boolean=None): return 0

    def winfo_exists(self):
        return 1 if self._alive() else 0

    def _alive(self):
        return RT.widgets.get(self._id) is self

    def winfo_toplevel(self):
        w = self
        while w is not None and not isinstance(w, Wm): w = w.master
        return w

    def winfo_children(self):
        return [c for c in self.children.values() if c._alive()]

    def winfo_parent(self):
        return "" if self.master is None else str(self.master)

    def winfo_name(self):
        return self._name

    def winfo_class(self):
        return self._tkclass

    def winfo_id(self):
        return self._id

    def winfo_pathname(self, id, displayof=0):
        for w in RT.widgets.values():
            if w._id == id: return str(w)
        return ""

    def winfo_ismapped(self):
        w = self
        while w is not None:
            if isinstance(w, Wm):
                return 1 if w._win.get("state") == "normal" else 0
            if w._geo is None: return 0
            w = w.master
        return 1

    winfo_viewable = winfo_ismapped

    def _client_size(self):
        c = RT.client or {}
        return int(c.get("w") or 412), int(c.get("h") or 900)

    def winfo_width(self):
        if isinstance(self, Wm): return self._client_size()[0]
        return int(getattr(self, "_size", (1, 1))[0])

    def winfo_height(self):
        if isinstance(self, Wm): return self._client_size()[1]
        return int(getattr(self, "_size", (1, 1))[1])

    def winfo_reqwidth(self):
        return max(1, min(self._client_size()[0], 380))

    def winfo_reqheight(self):
        return 240

    def winfo_screenwidth(self):
        return self._client_size()[0]

    def winfo_screenheight(self):
        return self._client_size()[1]

    def winfo_screenmmwidth(self): return int(self.winfo_screenwidth() / 6)
    def winfo_screenmmheight(self): return int(self.winfo_screenheight() / 6)
    def winfo_rootx(self): return 0
    def winfo_rooty(self): return 0
    def winfo_x(self): return 0
    def winfo_y(self): return 0
    def winfo_vrootwidth(self): return self.winfo_screenwidth()
    def winfo_vrootheight(self): return self.winfo_screenheight()
    def winfo_pointerx(self): return 0
    def winfo_pointery(self): return 0
    def winfo_pointerxy(self): return (0, 0)

    def winfo_containing(self, rootX, rootY, displayof=0):
        return None

    def winfo_fpixels(self, number):
        return core._num(number)

    def winfo_pixels(self, number):
        return int(core._num(number))

    def winfo_depth(self): return 24
    def winfo_rgb(self, color): return (0, 0, 0)
    def winfo_manager(self): return "" if self._geo is None else self._geo["m"]
    def winfo_geometry(self): return f"{self.winfo_width()}x{self.winfo_height()}+0+0"
    def winfo_server(self): return "tkweb"
    def winfo_atom(self, name, displayof=0): return 1
    def winfo_interps(self, displayof=0): return ()

    # ---- Optionen
    def configure(self, cnf=None, **kw):
        if cnf: kw = {**cnf, **kw}
        if not kw:
            return {k: (k, k, k.capitalize(), "", v) for k, v in self._o.items()}
        for k, v in kw.items():
            self._set_option(k, v)
        mark(self)
        return None

    config = configure

    def cget(self, key):
        return self._get_option(key)

    __getitem__ = cget

    def __setitem__(self, key, value):
        self.configure(**{key: value})

    def keys(self):
        return list(self._o.keys())

    def _set_option(self, key, value):
        self._o[key] = value

    def _get_option(self, key):
        if key in self._o: return self._o[key]
        return self._defaults.get(key, "")

    def __str__(self):
        return self._w

    def __repr__(self):
        return f"<{self.__class__.__module__}.{self.__class__.__name__} object {self._w}>"

    # ---- tk-Attrappe (self.tk.call …)
    @property
    def tk(self):
        return _TkInterp


class Bildlauf:
    """yview/xview wie in Tk (für Rollbalken und Programm) – der Browser rollt selbst, hier wird nur weitergegeben, wohin."""
    def yview(self, *args):
        if not args: return (0.0, 1.0)
        if args[0] == "moveto": self.yview_moveto(args[1])
        elif args[0] == "scroll": self.yview_scroll(args[1], args[2] if len(args) > 2 else "units")
        return None

    def yview_moveto(self, fraction):
        queue_msg({"op": "yview", "id": self._id, "f": float(fraction)})

    def yview_scroll(self, number, what="units"):
        queue_msg({"op": "yscroll", "id": self._id, "n": int(number), "what": str(what)})

    def xview(self, *args): return (0.0, 1.0) if not args else None
    def xview_moveto(self, fraction): pass
    def xview_scroll(self, number, what="units"): pass


class _TkInterpCls:
    def call(self, *args):
        if args and args[0] == "tk" and len(args) > 1 and args[1] == "scaling": return 1.333
        if args and args[0] == "info" and len(args) > 1 and args[1] == "patchlevel": return "8.6.13"
        return ""

    def eval(self, script):
        return ""

    def splitlist(self, v):
        if isinstance(v, (tuple, list)): return tuple(v)
        return tuple(str(v).split())

    split = splitlist

    def getboolean(self, s): return getboolean(s)
    def getint(self, s): return int(s)
    def getdouble(self, s): return float(s)
    def globalgetvar(self, name): return _var_of(name).get()
    def globalsetvar(self, name, value): _var_of(name).set(value)
    def createcommand(self, name, func): pass
    def deletecommand(self, name): pass
    def mainloop(self, n=0): pass
    def willdispatch(self): pass
    def wantobjects(self): return 1


_TkInterp = _TkInterpCls()


# ================================================================ Fensterverwaltung
class Wm:
    def _wm_init(self):
        self._win = {"title": "tk", "state": "normal", "z": next(RT.z), "grab": False, "transient": None,
                     "geometry": "", "resizable": True}
        self._protocols = {}

    def wm_title(self, string=None):
        if string is None: return self._win["title"]
        self._win["title"] = str(string); mark(self)

    title = wm_title

    def wm_geometry(self, newGeometry=None):
        if newGeometry is None:
            w, h = self._client_size(); return f"{w}x{h}+0+0"
        self._win["geometry"] = str(newGeometry); mark(self)

    geometry = wm_geometry

    def wm_minsize(self, width=None, height=None): return None if width is not None else (1, 1)
    minsize = wm_minsize
    def wm_maxsize(self, width=None, height=None): return None if width is not None else self._client_size()
    maxsize = wm_maxsize

    def wm_resizable(self, width=None, height=None):
        if width is None: return (True, True)
        self._win["resizable"] = bool(width) or bool(height); mark(self)

    resizable = wm_resizable

    def wm_withdraw(self):
        self._win["state"] = "withdrawn"; mark(self)

    withdraw = wm_withdraw

    def wm_deiconify(self):
        self._win["state"] = "normal"; self._win["z"] = next(RT.z); mark(self)

    deiconify = wm_deiconify

    def wm_iconify(self):
        self._win["state"] = "iconic"; mark(self)

    iconify = wm_iconify

    def wm_state(self, newstate=None):
        if newstate is None: return self._win["state"]
        if newstate in ("normal", "zoomed"): self.wm_deiconify()
        elif newstate == "withdrawn": self.wm_withdraw()
        elif newstate == "iconic": self.wm_iconify()

    state = wm_state

    def wm_transient(self, master=None):
        if master is None: return self._win["transient"]
        self._win["transient"] = getattr(master, "_id", None); mark(self)

    transient = wm_transient

    def wm_protocol(self, name=None, func=None):
        if name is None: return tuple(self._protocols)
        if func is None: return self._protocols.get(name, "")
        self._protocols[name] = func

    protocol = wm_protocol

    def wm_attributes(self, *args, **kw):
        if len(args) == 1 and not kw: return getattr(self, "_attrs", {}).get(str(args[0]).lstrip("-"), "")
        d = self.__dict__.setdefault("_attrs", {})
        for i in range(0, len(args) - 1, 2): d[str(args[i]).lstrip("-")] = args[i + 1]
        d.update(kw)
        return None

    attributes = wm_attributes

    def lift(self, aboveThis=None):
        self._win["z"] = next(RT.z); mark(self)

    tkraise = lift
    wm_lift = lift

    def lower(self, belowThis=None):
        self._win["z"] = 0; mark(self)

    def grab_set(self):
        self._win["grab"] = True; mark(self)

    def grab_release(self):
        self._win["grab"] = False; mark(self)

    def grab_status(self):
        return "local" if self._win.get("grab") else None

    def _close_request(self):
        """Schließen-Knopf / Android-Zurück: WM_DELETE_WINDOW-Handler oder zerstören."""
        fn = self._protocols.get("WM_DELETE_WINDOW")
        if fn: call(fn)
        else: self.destroy()

    def _noop(self, *a, **kw): return ""
    wm_overrideredirect = overrideredirect = _noop
    wm_iconbitmap = iconbitmap = wm_iconphoto = iconphoto = wm_iconname = iconname = _noop
    wm_iconmask = iconmask = wm_iconposition = iconposition = wm_iconwindow = iconwindow = _noop
    wm_group = group = wm_positionfrom = positionfrom = wm_sizefrom = sizefrom = _noop
    wm_aspect = aspect = wm_focusmodel = focusmodel = wm_client = client = wm_command = command = _noop
    wm_colormapwindows = colormapwindows = wm_frame = frame = wm_manage = wm_forget = _noop


# ================================================================ Widget-Grundklasse
class BaseWidget(Misc):
    _tkclass = "Frame"           # Tk-Klassenname (winfo_class)
    _rcls = "Frame"              # Darstellung in der Oberfläche
    _defaults = {}

    def __init__(self, master=None, cnf=None, **kw):
        if master is None:
            master = RT.root
            if master is None:
                from tkweb.widgets import Tk
                master = Tk()
        kw = {**(cnf or {}), **kw}
        name = kw.pop("name", None)
        self._setup(master, name)
        for k, v in kw.items(): self._set_option(k, v)
        mark(self); mark(master)

    def _setup(self, master, name):
        self.master = master
        self._id = next(RT.ids)
        self._o = {}
        self._binds = {}
        self._geo = None
        self._packlist = []
        self._gcols = {}; self._grows = {}
        self._grid_saved = None
        self._flags = set()
        self.children = {}
        self.widgetName = self._tkclass.lower()
        if name is None:
            cnt = master.__dict__.setdefault("_child_counts", {})
            base = self.__class__.__name__.lower()
            cnt[base] = cnt.get(base, 0) + 1
            name = f"!{base}" + (str(cnt[base]) if cnt[base] > 1 else "")
        self._name = str(name)
        self._w = ("" if master._w == "." else master._w) + "." + self._name
        old = master.children.get(self._name)
        if old is not None and old is not self and old._alive(): old.destroy()
        master.children[self._name] = self
        RT.widgets[self._id] = self
        RT.paths[self._w] = self

    def destroy(self):
        if not self._alive(): return
        for c in list(self.children.values()): c.destroy()
        if self._binds.get("Destroy"): self._fire("Destroy", Event(self), toplevel=False)
        self._ungeo()
        for k in ("textvariable", "variable"):
            v = self._o.get(k)
            if isinstance(v, Variable): v._widgets.discard(self._id)
        RT.widgets.pop(self._id, None)
        RT.paths.pop(self._w, None)
        if self.master is not None and self.master.children.get(self._name) is self:
            del self.master.children[self._name]
        with RT.lock:
            RT.deleted.append(self._id); RT.dirty.discard(self._id); RT.text_dirty.discard(self._id)
        if RT.focus is self: RT.focus = None
        if self.master is not None: mark(self.master)
        self._destroyed()
        core.wake()

    def _destroyed(self):
        pass

    # ---- Geometrie
    def _ungeo(self):
        g = self._geo
        if g is None: return
        m = self.master
        if g["m"] == "pack" and m is not None and self in m._packlist: m._packlist.remove(self)
        if g["m"] == "canvas":
            cv = RT.widgets.get(g.get("canvas"))
            if cv is not None and hasattr(cv, "_drop_window"): cv._drop_window(self)
        self._geo = None
        if m is not None: mark(m)
        mark(self)

    def pack_configure(self, cnf=None, **kw):
        kw = {**(cnf or {}), **kw}
        before, after = kw.pop("before", None), kw.pop("after", None)
        kw.pop("in_", None); kw.pop("in", None)
        old = self._geo if self._geo and self._geo["m"] == "pack" else None
        if self._geo is not None and old is None: self._ungeo()
        g = dict(old) if old else {"m": "pack", "side": "top", "fill": "none", "expand": False, "padx": [0, 0],
                                   "pady": [0, 0], "ipadx": 0, "ipady": 0, "anchor": "center"}
        for k, v in kw.items():
            if k in ("padx", "pady"): g[k] = pad2(v)
            elif k in ("ipadx", "ipady"): g[k] = core._num(v)
            elif k == "expand": g[k] = bool(getboolean(v)) if isinstance(v, str) else bool(v)
            elif k in ("side", "fill", "anchor"): g[k] = str(v)
            elif k == "mit": g[k] = bool(v)                        # (Erweiterung) bleibt beim Nächsten: Beschriftung und Feld
        self._geo = g
        m = self.master; lst = m._packlist
        if self in lst and (before is not None or after is not None): lst.remove(self)
        if self not in lst:
            if before is not None and before in lst: lst.insert(lst.index(before), self)
            elif after is not None and after in lst: lst.insert(lst.index(after) + 1, self)
            else: lst.append(self)
        mark(self); mark(m)

    pack = pack_configure

    def pack_forget(self):
        if self._geo and self._geo["m"] == "pack": self._ungeo()

    def pack_info(self):
        if not self._geo or self._geo["m"] != "pack": raise TclError(f"window \"{self}\" isn't packed")
        g = self._geo
        return {"in": self.master, "side": g["side"], "fill": g["fill"], "expand": int(g["expand"]),
                "padx": g["padx"][0] if g["padx"][0] == g["padx"][1] else tuple(g["padx"]),
                "pady": g["pady"][0] if g["pady"][0] == g["pady"][1] else tuple(g["pady"]),
                "ipadx": g["ipadx"], "ipady": g["ipady"], "anchor": g["anchor"]}

    def pack_slaves(self):
        return list(self._packlist)

    slaves = pack_slaves

    def pack_propagate(self, flag=None):
        return True if flag is None else None

    propagate = pack_propagate

    def grid_configure(self, cnf=None, **kw):
        kw = {**(cnf or {}), **kw}
        kw.pop("in_", None); kw.pop("in", None)
        if not kw and self._grid_saved and (self._geo is None):
            g = dict(self._grid_saved)
        else:
            old = self._geo if self._geo and self._geo["m"] == "grid" else None
            if self._geo is not None and old is None: self._ungeo()
            g = dict(old) if old else {"m": "grid", "row": None, "column": 0, "rowspan": 1, "columnspan": 1,
                                       "sticky": "", "padx": [0, 0], "pady": [0, 0], "ipadx": 0, "ipady": 0}
            for k, v in kw.items():
                if k in ("padx", "pady"): g[k] = pad2(v)
                elif k in ("ipadx", "ipady"): g[k] = core._num(v)
                elif k in ("row", "column", "rowspan", "columnspan"): g[k] = int(v)
                elif k == "sticky": g[k] = "".join(ch for ch in str(v).lower() if ch in "nsew")
            if g["row"] is None:
                rows = [c._geo["row"] for c in self.master.children.values()
                        if c is not self and c._geo and c._geo["m"] == "grid"]
                g["row"] = (max(rows) + 1) if rows else 0
        self._geo = g; self._grid_saved = None
        mark(self); mark(self.master)

    grid = grid_configure

    def grid_forget(self):
        if self._geo and self._geo["m"] == "grid": self._ungeo()
        self._grid_saved = None

    def grid_remove(self):
        if self._geo and self._geo["m"] == "grid":
            saved = dict(self._geo); self._ungeo(); self._grid_saved = saved

    def grid_info(self):
        if not self._geo or self._geo["m"] != "grid": return {}
        g = self._geo
        return {"in": self.master, "row": g["row"], "column": g["column"], "rowspan": g["rowspan"],
                "columnspan": g["columnspan"], "sticky": g["sticky"], "padx": tuple(g["padx"]),
                "pady": tuple(g["pady"]), "ipadx": g["ipadx"], "ipady": g["ipady"]}

    def grid_slaves(self, row=None, column=None):
        out = []
        for c in self.children.values():
            g = c._geo
            if c._alive() and g and g["m"] == "grid":
                if row is not None and g["row"] != row: continue
                if column is not None and g["column"] != column: continue
                out.append(c)
        return out

    def _grid_conf(self, store, index, cnf, kw):
        kw = {**(cnf or {}), **kw}
        idxs = index if isinstance(index, (list, tuple)) else [index]
        if not kw:
            i = idxs[0]
            d = store.get(int(i) if str(i).isdigit() else i, {})
            return {"weight": d.get("weight", 0), "minsize": d.get("minsize", 0), "uniform": d.get("uniform", ""),
                    "pad": d.get("pad", 0)}
        for i in idxs:
            if i == "all":
                cols = set()
                for c in self.children.values():
                    if c._geo and c._geo["m"] == "grid":
                        key = "column" if store is self._gcols else "row"
                        cols.add(c._geo[key])
                for j in cols: store.setdefault(j, {}).update(kw)
            else:
                store.setdefault(int(i), {}).update(kw)
        mark(self)
        return None

    def grid_columnconfigure(self, index, cnf=None, **kw):
        return self._grid_conf(self._gcols, index, cnf, kw)

    columnconfigure = grid_columnconfigure

    def grid_rowconfigure(self, index, cnf=None, **kw):
        return self._grid_conf(self._grows, index, cnf, kw)

    rowconfigure = grid_rowconfigure

    def grid_size(self):
        cols = rows = 0
        for c in self.grid_slaves():
            g = c._geo
            cols = max(cols, g["column"] + g["columnspan"]); rows = max(rows, g["row"] + g["rowspan"])
        return cols, rows

    size = grid_size

    def grid_propagate(self, flag=None):
        return True if flag is None else None

    def grid_bbox(self, column=None, row=None, col2=None, row2=None):
        return (0, 0, 0, 0)

    def grid_location(self, x, y):
        return (0, 0)

    def grid_anchor(self, anchor=None):
        return None

    def place_configure(self, cnf=None, **kw):
        kw = {**(cnf or {}), **kw}
        kw.pop("in_", None); kw.pop("in", None)
        if self._geo is not None and self._geo["m"] != "place": self._ungeo()
        g = dict(self._geo) if self._geo else {"m": "place"}
        for k, v in kw.items(): g[k] = v if k in ("anchor", "bordermode") else core._num(v)
        self._geo = g
        mark(self); mark(self.master)

    place = place_configure

    def place_forget(self):
        if self._geo and self._geo["m"] == "place": self._ungeo()

    def place_info(self):
        return dict(self._geo or {})

    def place_slaves(self):
        return [c for c in self.children.values() if c._geo and c._geo["m"] == "place"]

    def lift(self, aboveThis=None):
        pass

    tkraise = lift

    def lower(self, belowThis=None):
        pass

    # ---- Zustand (ttk)
    def state(self, statespec=None):
        if statespec is None: return tuple(sorted(self._flags))
        if isinstance(statespec, str): statespec = statespec.split()
        prev = tuple(sorted(self._flags))
        for s in statespec:
            s = str(s)
            if s.startswith("!"): self._flags.discard(s[1:])
            else: self._flags.add(s)
        mark(self)
        return prev

    def instate(self, statespec, callback=None, *args, **kw):
        if isinstance(statespec, str): statespec = statespec.split()
        ok = all((s[1:] not in self._flags) if s.startswith("!") else (s in self._flags) for s in map(str, statespec))
        if ok and callback is not None: return callback(*args, **kw)
        return ok

    def _set_option(self, key, value):
        if key in ("textvariable", "variable"):
            old = self._o.get(key)
            if isinstance(old, Variable): old._widgets.discard(self._id)
            var = _var_of(value)
            if var is not None:
                var._widgets.add(self._id)
            self._o[key] = var
            return
        if key == "state":
            st = str(value)
            self._flags.discard("disabled"); self._flags.discard("readonly")
            if st in ("disabled", "readonly"): self._flags.add(st)
            self._o[key] = st
            return
        self._o[key] = value

    def _get_option(self, key):
        if key == "state":
            if "disabled" in self._flags: return "disabled"
            if "readonly" in self._flags: return "readonly"
            return self._o.get("state", "normal")
        return super()._get_option(key)

    def _var_changed(self, var):
        mark(self)

    def _disabled(self) -> bool:
        return "disabled" in self._flags

    # ---- Abgleich
    def _ropts(self) -> dict:
        """Darstellungs-Optionen (JSON) – Unterklassen ergänzen."""
        o = self._o; r = {}
        for k in ("width", "height", "foreground", "background", "anchor", "justify", "wraplength", "cursor",
                  "relief", "borderwidth", "style", "underline", "compound", "orient", "length"):
            if k in o and o[k] not in (None, ""): r[k] = jsonable(o[k])
        if "fg" in o and "foreground" not in r: r["foreground"] = o["fg"]
        if "bg" in o and "background" not in r: r["background"] = o["bg"]
        if "padding" in o: r["padding"] = pad4(o["padding"])
        for k in ("padx", "pady"):
            if k in o: r[k] = core._num(o[k])
        f = core.font_spec(o.get("font"))
        if f: r["font"] = f
        return r

    def _wstate(self) -> dict:
        s = {"op": "w", "id": self._id, "cls": self._rcls, "p": getattr(self.master, "_id", 0),
             "o": self._ropts(), "g": self._geo, "st": sorted(self._flags)}
        if not type(self).__module__.startswith(("tkweb", "tkinter")): s["k"] = type(self).__name__      # eigene Klasse der Anwendung (tk.css: .k-Name)
        if self._packlist: s["pack"] = [c._id for c in self._packlist if c._alive()]
        if self._gcols: s["gc"] = {str(k): v for k, v in self._gcols.items()}
        if self._grows: s["gr"] = {str(k): v for k, v in self._grows.items()}
        if self._binds: s["b"] = sorted(k for k, v in self._binds.items() if v)
        if isinstance(self, Wm): s["win"] = dict(self._win, protocols=sorted(self._protocols))
        return s

    def _client_event(self, msg):
        k = msg.get("k")
        if k == "click":
            ev = Event(self, x=msg.get("x", 0), y=msg.get("y", 0), num=1)
            self._fire("<Button-1>", ev); self._fire("<ButtonRelease-1>", Event(self, num=1))
        elif k == "dblclick":
            self._fire("<Double-Button-1>", Event(self, num=1))
        elif k == "key":
            ks = str(msg.get("key", ""))
            ev = Event(self, keysym=ks, char="\r" if ks == "Return" else "\x1b" if ks == "Escape" else "")
            self._fire(f"<Key-{ks}>", ev)
        elif k == "focus":
            RT.focus = self; self._fire("<FocusIn>", Event(self))
        elif k == "blur":
            self._fire("<FocusOut>", Event(self))
        elif k == "size":
            self._size = (msg.get("w", 1), msg.get("h", 1))
            self._fire("<Configure>", Event(self, width=self._size[0], height=self._size[1]), toplevel=False)
        elif k == "close" and isinstance(self, Wm):
            self._close_request()
