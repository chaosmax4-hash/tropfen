"""tkweb – modale Dialoge (Meldungen, Zahleneingabe, Dateiauswahl) und Verzeichnislisten für die Dateiauswahl."""
import os, stat
from tkweb import core
from tkweb.core import RT, queue_msg


def run_dialog(spec: dict):
    """Dialog anzeigen und (verschachtelte Schleife) auf die Antwort warten."""
    did = next(RT.dialog_ids)
    msg = dict(spec, op="dlg", did=did)
    with RT.lock:
        RT.dialogs[did] = msg
    queue_msg(msg)
    core.run_until(lambda: did in RT.dialog_results)
    with RT.lock:
        RT.dialogs.pop(did, None)
    queue_msg({"op": "dlgclose", "did": did})
    return RT.dialog_results.pop(did, None)


def _parent_id(options):
    p = options.get("parent")
    return getattr(p, "_id", None)


# ================================================================ Meldungen (tkinter.messagebox)
OK, CANCEL, YES, NO, RETRY, IGNORE, ABORT = "ok", "cancel", "yes", "no", "retry", "ignore", "abort"
_LABELS = {"ok": "OK", "cancel": "Abbrechen", "yes": "Ja", "no": "Nein", "retry": "Wiederholen",
           "ignore": "Ignorieren", "abort": "Abbrechen"}


def _msg(title, message, icon, buttons, default, options):
    icon = options.get("icon", icon)
    default = options.get("default", default)
    r = run_dialog({"kind": "msg", "title": "" if title is None else str(title),
                    "msg": "" if message is None else str(message), "detail": str(options.get("detail", "") or ""),
                    "icon": str(icon), "buttons": [[b, core.tr(_LABELS.get(b, b))] for b in buttons],
                    "default": str(default), "parent": _parent_id(options)})
    return r


def showinfo(title=None, message=None, **options):
    _msg(title, message, "info", ["ok"], "ok", options); return "ok"


def showwarning(title=None, message=None, **options):
    _msg(title, message, "warning", ["ok"], "ok", options); return "ok"


def showerror(title=None, message=None, **options):
    _msg(title, message, "error", ["ok"], "ok", options); return "ok"


def askquestion(title=None, message=None, **options):
    r = _msg(title, message, "question", ["yes", "no"], "yes", options)
    return "yes" if r == "yes" else "no"


def askyesno(title=None, message=None, **options):
    return _msg(title, message, "question", ["yes", "no"], "yes", options) == "yes"


def askokcancel(title=None, message=None, **options):
    return _msg(title, message, "question", ["ok", "cancel"], "ok", options) == "ok"


def askyesnocancel(title=None, message=None, **options):
    r = _msg(title, message, "question", ["yes", "no", "cancel"], "yes", options)
    return True if r == "yes" else False if r == "no" else None


def askretrycancel(title=None, message=None, **options):
    return _msg(title, message, "warning", ["retry", "cancel"], "retry", options) == "retry"


# ================================================================ Eingabe (tkinter.simpledialog)
def _ask(kind, title, prompt, options):
    init = options.get("initialvalue")
    while True:
        r = run_dialog({"kind": "ask", "type": kind, "title": str(title or ""), "prompt": str(prompt or ""),
                        "init": "" if init is None else str(init), "min": options.get("minvalue"),
                        "max": options.get("maxvalue"), "show": options.get("show", ""),
                        "parent": _parent_id(options)})
        if r is None: return None
        if kind == "string": return str(r)
        try:
            v = int(str(r).strip()) if kind == "int" else float(str(r).strip().replace(",", "."))
        except ValueError:
            showwarning(core.tr("Ungültige Eingabe"), core.tr("Bitte eine Zahl eingeben." if kind == "float" else
                                                              "Bitte eine ganze Zahl eingeben.")); init = r; continue
        lo, hi = options.get("minvalue"), options.get("maxvalue")
        if lo is not None and v < lo:
            showwarning(core.tr("Zu klein"), core.tr(f"Der kleinste erlaubte Wert ist {lo}.")); init = r; continue
        if hi is not None and v > hi:
            showwarning(core.tr("Zu groß"), core.tr(f"Der größte erlaubte Wert ist {hi}.")); init = r; continue
        return v


def askinteger(title, prompt, **kw):
    return _ask("int", title, prompt, kw)


def askfloat(title, prompt, **kw):
    return _ask("float", title, prompt, kw)


def askstring(title, prompt, **kw):
    return _ask("string", title, prompt, kw)


# ================================================================ Dateiauswahl (tkinter.filedialog)
_LAST = {"dir": None}


def _platform():
    if RT.platform is None:
        from tkweb.platform import DesktopPlatform
        RT.platform = DesktopPlatform()
    return RT.platform


def _types(filetypes):
    out = []
    for ft in filetypes or ():
        try:
            label, pats = ft[0], ft[1]
        except (TypeError, IndexError):
            continue
        if isinstance(pats, str): pats = pats.split()
        out.append([str(label), [str(p) for p in pats]])
    return out


def _start_dir(initialdir):
    pf = _platform()
    for d in (initialdir, _LAST["dir"]):
        if d and os.path.isdir(str(d)) and pf.is_visible(str(d)): return os.path.abspath(str(d))
    return pf.default_dir()


def _file(mode, options):
    pf = _platform()
    r = run_dialog({"kind": "file", "mode": mode, "title": str(options.get("title", "") or ""),
                    "dir": _start_dir(options.get("initialdir")), "file": str(options.get("initialfile", "") or ""),
                    "types": _types(options.get("filetypes")), "ext": str(options.get("defaultextension", "") or ""),
                    "confirm": bool(options.get("confirmoverwrite", True)), "parent": _parent_id(options),
                    "roots": _orte(pf), "perm": pf.storage_ok()})
    if r is None or r == "" or r == []:
        return () if mode == "opens" else ""
    if mode == "opens":
        paths = [os.path.abspath(p) for p in r]
        if paths: _LAST["dir"] = os.path.dirname(paths[0])
        return tuple(paths)
    path = os.path.abspath(str(r))
    _LAST["dir"] = path if mode == "dir" else os.path.dirname(path)
    return path


def askopenfilename(**options):
    return _file("opens" if options.get("multiple") else "open", options)


def askopenfilenames(**options):
    return _file("opens", options)


def asksaveasfilename(**options):
    return _file("save", options)


def askdirectory(**options):
    return _file("dir", options)


def askopenfile(mode="r", **options):
    p = askopenfilename(**options)
    return open(p, mode) if p else None


def askopenfiles(mode="r", **options):
    return [open(p, mode) for p in askopenfilenames(**options)]


def asksaveasfile(mode="w", **options):
    p = asksaveasfilename(**options)
    return open(p, mode) if p else None


def askdocument(neu=False, name="datei"):
    """Erweiterung (kein tkinter): eine einzelne Datei in einer Cloud-App (Google Drive, OneDrive …) aussuchen oder dort anlegen, mit der Auswahl des Systems.
       → (Adresse, Name) oder None; lesen und schreiben: RT.platform.dokument_lesen/_schreiben."""
    pf = _platform(); RT.dokument, RT.waehlt = None, True
    try:
        if not pf.dokument_waehlen(neu, name): return None
        core.run_until(lambda: RT.dokument is not None)
        r = RT.dokument
        return r if r and r[0] else None
    finally: RT.dokument, RT.waehlt = None, False


def browse(directory, **options):
    """Erweiterung (kein tkinter): Ordner ansehen, Dateien mit einer anderen App öffnen oder teilen."""
    _file("browse", dict(options, initialdir=directory, title=options.get("title") or core.tr("Dateien")))


def handle_fs(msg):
    """Anfragen der Dateiauswahl (Verzeichnis lesen, Ordner anlegen, Berechtigung, Öffnen/Teilen)."""
    pf = _platform()
    op = msg.get("op"); did = msg.get("did"); path = str(msg.get("path") or "")
    err = None
    if op == "perm":
        pf.request_storage()
    elif op == "mkdir":
        name = str(msg.get("name") or "").strip()
        if not name or "/" in name or name in (".", ".."):
            err = core.tr("Ungültiger Ordnername.")
        else:
            try:
                os.makedirs(os.path.join(path, name), exist_ok=False)
                path = os.path.join(path, name)
            except OSError as e:
                err = core.tr("Ordner ließ sich nicht anlegen:") + f" {e.strerror or e}"
    elif op in ("open", "share"):
        try:
            ok = pf.open_path(path) if op == "open" else pf.share_path(path)
            if not ok: err = core.tr("Keine App zum Öffnen gefunden." if op == "open" else "Teilen ist hier nicht möglich.")
        except Exception as e:
            err = str(e)
        queue_msg({"op": "fsmsg", "did": did, "err": err})
        return
    if not path: path = pf.default_dir()
    queue_msg(_listing(did, path, err))


def _listing(did, path, err=None):
    pf = _platform()
    path = os.path.abspath(path)
    entries = []
    try:
        with os.scandir(path) as it:
            for e in it:
                if e.name.startswith("."): continue
                try:
                    st = e.stat()
                    isdir = stat.S_ISDIR(st.st_mode)
                    entries.append([e.name, isdir, 0 if isdir else st.st_size, int(st.st_mtime)])
                except OSError:
                    continue
    except PermissionError:
        err = err or (core.tr("Kein Zugriff auf diesen Ordner.") + ("" if pf.storage_ok() else
                                                                     " " + core.tr("Bitte „Zugriff auf alle Dateien“ erlauben.")))
    except OSError as e:
        err = err or core.tr("Ordner nicht lesbar:") + f" {e.strerror or e}"
    entries.sort(key=lambda x: (not x[1], x[0].lower()))
    parent = os.path.dirname(path)
    if parent == path or not pf.is_visible(parent): parent = None
    return {"op": "fsl", "did": did, "path": path, "parent": parent, "entries": entries, "err": err,
            "perm": pf.storage_ok(), "roots": _orte(pf)}


def _orte(pf):
    """Orte der Dateiauswahl mit übersetzter Aufschrift (die Pfade bleiben)."""
    return [[core.tr(name), pfad] for name, pfad in pf.roots()]


RT.fs_handler = handle_fs
