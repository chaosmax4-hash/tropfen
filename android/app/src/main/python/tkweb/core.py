"""tkweb – Laufzeit: Widget-Register, Zeitgeber (after), Ereignisschleife, Abgleich mit der Oberfläche.

   Die Tropfen-Oberfläche ist mit tkinter geschrieben. Auf Android gibt es kein Tk; tkweb bildet die benutzte
   tkinter-API nach und überträgt den Widget-Baum als JSON an eine HTML-Oberfläche (Android-WebView bzw. Browser
   im Test). Klicks und Eingaben kommen als Ereignisse zurück. Der Tropfen-Code läuft dabei unverändert.

   Fäden: Wie bei Tk gehört die Oberfläche EINEM Faden (dem, der mainloop()/wait_window() ausführt). after() und
   post() sind fadensicher; alles andere wird nur vom Oberflächen-Faden aufgerufen (Tropfen rechnet in
   Hintergrund-Fäden und holt Ergebnisse per after() ab)."""
import collections, heapq, itertools, json, sys, threading, time, traceback, weakref


class TclError(Exception):
    pass


class _Runtime:
    def __init__(self):
        self.lock = threading.RLock()
        self.cv = threading.Condition(self.lock)
        self.widgets = {}                  # id -> Widget (lebend)
        self.paths = {}                    # Pfadname -> Widget
        self.ids = itertools.count(1)
        self.timer_seq = itertools.count(1)
        self.timers = []                   # Heap (fällig, Schlüssel)
        self.timer_map = {}                # Schlüssel -> (fn, args)
        self.incoming = collections.deque()
        self.dirty = set()
        self.text_dirty = set()
        self.deleted = []
        self.msgs = []
        self.transport = None
        self.ready = False
        self.client = {}
        self.root = None
        self.dialogs = {}                  # did -> Nachricht (offene Dialoge; nach Neuverbindung erneut senden)
        self.dialog_results = {}
        self.dialog_ids = itertools.count(1)
        self.z = itertools.count(1)
        self.pack_seq = itertools.count(1)
        self.var_ids = itertools.count(0)
        self.vars = weakref.WeakValueDictionary()   # Name -> Variable (wie Tk: frei, wenn niemand sie mehr hält)
        self.focus = None
        self.bind_all = {}
        self.bind_class = {}
        self.quit_flag = False
        self.platform = None
        self.fs_handler = None             # Dateidialog: Verzeichnisse auflisten (tkweb.dialogs)
        self.error_hook = None             # Android: Fehler zusätzlich protokollieren
        self.on_hello = None               # Android: Rückmeldung, dass die Seite verbunden ist
        self.on_call = None                # Rückmeldungen der Seite (t = "call")
        self.on_weg = None                 # Android: Die App ist nicht mehr vorn
        self.dokument, self.waehlt = None, False      # Antwort der Datei-Auswahl des Systems (dialogs.askdocument); sie liegt gerade davor
        self.zuletzt = time.time()         # letzte Eingabe auf der Seite (Tippen, Rollen, Tasten)
        self.stats = {"sent": 0, "batches": 0}
        self.aussehen = {}                 # Nachrichten, die jede (neue) Seite zuerst bekommt: „thema“ und „texte“
        self.tr = None                     # Übersetzer der Anwendung: fn(deutscher Text) -> Text
        self.clipboard = ""


def reset() -> None:
    """Neustart der Oberfläche im selben Prozess (Android: App erneut geöffnet, nachdem sie beendet wurde)."""
    with RT.cv:
        RT.widgets.clear(); RT.paths.clear(); RT.timers.clear(); RT.timer_map.clear(); RT.incoming.clear()
        RT.dirty.clear(); RT.text_dirty.clear(); RT.deleted = []; RT.msgs = []
        RT.dialogs.clear(); RT.dialog_results.clear(); RT.bind_all.clear(); RT.bind_class.clear()
        RT.ready = False; RT.root = None; RT.focus = None; RT.quit_flag = False
        RT.aussehen.clear(); RT.tr = None


RT = _Runtime()


# ---------------------------------------------------------------- Aussehen und Sprache der Seite
# Alle Texte, die tk.js selbst schreibt (Fensterknopf, Eingabe, Dateiauswahl) – die Anwendung übersetzt sie mit sprache()
SEITE = ("Schließen", "OK", "Abbrechen", "Anzeigefehler: {0}", "Erlaubt: {0} bis {1}", "Datei öffnen", "Dateien öffnen", "Speichern unter",
         "Ordner wählen", "Dateien", "Übergeordneter Ordner", "Tropfen darf noch nicht auf deine Dateien zugreifen.", "Zugriff erlauben",
         "Neuer Ordner", "Dateiname", "Speichern", "Diesen Ordner wählen", "Öffnen", "Öffnen ({0})", "Orte …",
         "Keine passenden Dateien in diesem Ordner.", "Öffnen mit …", "Teilen …", "Name des neuen Ordners:",
         "Bitte einen gültigen Dateinamen eingeben.", "„{0}“ gibt es schon.\nErsetzen?", "Datei ersetzen?", "Nein", "Ersetzen")


def tr(text: str) -> str:
    """Text der Bedienung in der Sprache der Anwendung (ohne Übersetzer: Deutsch)."""
    return RT.tr(text) if RT.tr is not None else text


def _aussehen(name: str, msg: dict) -> None:
    RT.aussehen[name] = dict(msg, op=name)
    if RT.ready: queue_msg(RT.aussehen[name])


def thema(d: dict) -> None:
    """Farben und Schriftgröße: {"modus": "system" | "hell" | "dunkel" | "kontrast", "skala": 1.0} – tk.js/tk.css setzen es um."""
    _aussehen("thema", d)


def sprache(uebersetzer, code: str = "de") -> None:
    """Übersetzer der Anwendung einsetzen: gilt für die Meldungsfenster (tkweb.dialogs) und die Texte der Seite."""
    RT.tr = uebersetzer
    _aussehen("texte", {"sprache": code, "texte": {s: uebersetzer(s) for s in SEITE}})
    melden = getattr(RT.platform, "texte", None)             # Android: Benachrichtigung, Auswahl „Öffnen mit“
    if melden is not None: melden(uebersetzer)


def set_transport(transport) -> None:
    """transport.send(text) liefert eine JSON-Nachricht an die Oberfläche (aus dem Oberflächen-Faden)."""
    RT.transport = transport


def post(raw) -> None:
    """Nachricht der Oberfläche einreihen (beliebiger Faden)."""
    with RT.cv:
        RT.incoming.append(raw)
        RT.cv.notify_all()


def wake() -> None:
    with RT.cv:
        RT.cv.notify_all()


# ---------------------------------------------------------------- Zeitgeber
def add_timer(ms, fn, args=()) -> str:
    try:
        ms = float(ms)
    except (TypeError, ValueError):
        ms = 0.0
    with RT.cv:
        key = f"after#{next(RT.timer_seq)}"
        heapq.heappush(RT.timers, (time.monotonic() + max(0.0, ms) / 1000.0, key))
        RT.timer_map[key] = (fn, tuple(args))
        RT.cv.notify_all()
    return key


def cancel_timer(key) -> None:
    with RT.cv:
        RT.timer_map.pop(key, None)


# ---------------------------------------------------------------- Ereignisschleife
def report(exc_type, exc, tb) -> None:
    """Fehler in einem Rückruf: wie tkinter (Traceback auf stderr) – plus Meldung in der Oberfläche."""
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    sys.stderr.write("Exception in Tkinter callback\n" + text)
    if RT.error_hook is not None:
        try:
            RT.error_hook(text)
        except Exception:
            pass
    queue_msg({"op": "toast", "kind": "err", "text": tr("Interner Fehler:") + f" {exc_type.__name__}: {exc}"})


def call(fn, *args):
    try:
        return fn(*args)
    except SystemExit:
        raise
    except Exception:
        et, ev, tb = sys.exc_info()
        root = RT.root
        try:
            if root is not None and hasattr(root, "report_callback_exception"):
                root.report_callback_exception(et, ev, tb)
            else:
                report(et, ev, tb)
        except Exception:
            report(et, ev, tb)
    return None


def step(timeout: float = 0.05) -> None:
    """Ein Durchlauf: fällige Zeitgeber und eingegangene Ereignisse abarbeiten, dann Änderungen senden."""
    with RT.cv:
        now = time.monotonic()
        if not RT.incoming and not (RT.timers and RT.timers[0][0] <= now) and timeout > 0:
            wait = timeout
            if RT.timers: wait = max(0.0, min(timeout, RT.timers[0][0] - now))
            if wait > 0: RT.cv.wait(wait)
        evs = list(RT.incoming); RT.incoming.clear()
        now = time.monotonic(); due = []
        while RT.timers and RT.timers[0][0] <= now:
            _t, key = heapq.heappop(RT.timers)
            item = RT.timer_map.pop(key, None)
            if item is not None: due.append(item)
    evs = [m for m in (call(_auspacken, raw) for raw in evs) if m is not None]
    letztes = next((m for m in reversed(evs) if m.get("t") == "hello"), None)      # Solange Python noch startet, meldet sich die Seite alle 1,5 s: ein Bild genügt
    for m in evs:
        if m.get("t") != "hello" or m is letztes: call(_handle, m)
    for fn, args in due:
        call(fn, *args)
    flush()


def run_until(cond, timeout: float = None) -> None:
    """Verschachtelte Schleife (modale Dialoge, wait_window): läuft, bis cond() wahr ist."""
    end = None if timeout is None else time.monotonic() + timeout
    flush()
    while not cond():
        if RT.quit_flag and RT.root is None: return
        if end is not None and time.monotonic() > end: return
        step(0.1)


def _auspacken(raw):
    return json.loads(raw) if isinstance(raw, (str, bytes)) else raw


def _handle(msg):
    t = msg.get("t")
    if t in ("ev", "dialog", "fs", "wach"): RT.zuletzt = time.time()         # da ist jemand
    if t == "hello":
        RT.client = msg; RT.ready = True
        send_snapshot()
        if RT.on_hello is not None: RT.on_hello()
    elif t == "ev":
        w = RT.widgets.get(msg.get("id"))
        if w is not None: w._client_event(msg)
    elif t == "dialog":
        RT.dialog_results[msg.get("did")] = msg.get("r")
        RT.dialogs.pop(msg.get("did"), None)
    elif t == "fs":
        if RT.fs_handler is not None: RT.fs_handler(msg)
    elif t == "size":
        RT.client.update({k: msg[k] for k in ("w", "h") if k in msg})
    elif t == "call":                      # Rückmeldungen der Seite (z. B. „gezeichnet“)
        if RT.on_call is not None: RT.on_call(msg)


# ---------------------------------------------------------------- Abgleich
def mark(w) -> None:
    RT.dirty.add(w._id)


def queue_msg(msg: dict) -> None:
    with RT.lock:
        RT.msgs.append(msg)
    wake()


def flush() -> None:
    if not RT.ready or RT.transport is None:
        with RT.lock:
            RT.dirty.clear(); RT.text_dirty.clear(); RT.deleted = []; RT.msgs = []
        return
    with RT.lock:
        dirty = sorted(RT.dirty); RT.dirty.clear()
        texts = sorted(RT.text_dirty); RT.text_dirty.clear()
        deleted = RT.deleted; RT.deleted = []
        msgs = RT.msgs; RT.msgs = []
    ops = [{"op": "del", "id": i} for i in deleted]
    for i in dirty:
        w = RT.widgets.get(i)
        if w is not None: ops.append(w._wstate())
    for i in texts:
        w = RT.widgets.get(i)
        if w is not None:
            op = w._text_op()
            if op is not None: ops.append(op)
    ops.extend(msgs)
    if ops: _send(ops)


def _send(ops) -> None:
    text = json.dumps({"t": "ops", "ops": ops}, ensure_ascii=False, separators=(",", ":"), default=str)
    RT.stats["sent"] += len(text); RT.stats["batches"] += 1
    try:
        RT.transport.send(text)
    except Exception:
        traceback.print_exc()


def send_snapshot() -> None:
    """Komplettes Bild (nach dem Laden bzw. Neuladen der Seite)."""
    with RT.lock:
        RT.dirty.clear(); RT.text_dirty.clear(); RT.deleted = []
        msgs = RT.msgs; RT.msgs = []
    ops = [{"op": "reset"}] + list(RT.aussehen.values())
    for i in sorted(RT.widgets):
        ops.append(RT.widgets[i]._wstate())
    for i in sorted(RT.widgets):
        w = RT.widgets[i]
        if hasattr(w, "_text_full"): ops.append(w._text_full())
    ops.extend(RT.dialogs.values())
    ops.extend(m for m in msgs if m.get("op") not in ("dlg", "dlgclose", "thema", "texte"))
    if RT.transport is not None: _send(ops)


# ---------------------------------------------------------------- Hilfen für Optionen
def font_spec(font):
    """Tk-Schrift -> {family, size(pt), bold, italic, mono} (oder None)."""
    if font is None or font == "": return None
    if hasattr(font, "_spec"): return font._spec()
    if isinstance(font, str):
        named = {"TkFixedFont": ("Consolas", 10), "TkDefaultFont": ("Segoe UI", 10), "TkTextFont": ("Segoe UI", 10),
                 "TkHeadingFont": ("Segoe UI", 10, "bold"), "TkCaptionFont": ("Segoe UI", 11, "bold"),
                 "TkSmallCaptionFont": ("Segoe UI", 8), "TkMenuFont": ("Segoe UI", 10), "TkTooltipFont": ("Segoe UI", 9)}
        if font in named: font = named[font]
        elif font.startswith("{"):
            fam, _, rest = font[1:].partition("}"); font = (fam,) + tuple(rest.split())
        else:
            font = tuple(font.split())
    parts = list(font)
    fam = str(parts[0]) if parts else ""
    size = 10
    if len(parts) > 1:
        try: size = abs(int(float(parts[1])))
        except (TypeError, ValueError): size = 10
    styles = " ".join(str(p) for p in parts[2:]).lower()
    mono = any(k in fam.lower() for k in ("consolas", "courier", "mono", "fixed", "menlo", "lucida console"))
    return {"family": fam, "size": size, "bold": "bold" in styles, "italic": "italic" in styles, "mono": mono}


def pad2(v):
    """padx/pady: Zahl oder (links, rechts) -> [a, b]."""
    if v is None or v == "": return [0, 0]
    if isinstance(v, (tuple, list)):
        vals = [_num(x) for x in v]
        return [vals[0], vals[1] if len(vals) > 1 else vals[0]]
    if isinstance(v, str) and " " in v.strip():
        a, b = v.split()[:2]; return [_num(a), _num(b)]
    n = _num(v); return [n, n]


def pad4(v):
    """ttk padding: n | (l, t) | (l, t, r) | (l, t, r, b) -> [l, t, r, b]."""
    if v is None or v == "": return [0, 0, 0, 0]
    if isinstance(v, str): v = v.split()
    if not isinstance(v, (tuple, list)): n = _num(v); return [n, n, n, n]
    vals = [_num(x) for x in v]
    if len(vals) == 1: return vals * 4
    if len(vals) == 2: return [vals[0], vals[1], vals[0], vals[1]]
    if len(vals) == 3: return [vals[0], vals[1], vals[2], vals[1]]
    return vals[:4]


def _num(v) -> float:
    try:
        if isinstance(v, str):
            s = v.strip()
            if s.endswith("c"): return float(s[:-1]) * 37.8
            if s.endswith("m"): return float(s[:-1]) * 3.78
            if s.endswith("i"): return float(s[:-1]) * 96
            if s.endswith("p"): return float(s[:-1]) * 1.333
            return float(s)
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def jsonable(v):
    if v is None or isinstance(v, (bool, int, float, str)): return v
    if isinstance(v, (list, tuple)): return [jsonable(x) for x in v]
    if isinstance(v, dict): return {str(k): jsonable(x) for k, x in v.items()}
    return str(v)
