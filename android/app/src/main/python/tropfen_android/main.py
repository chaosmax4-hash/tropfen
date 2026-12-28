"""Tropfen für Android – Einstieg (wird von MainActivity über Chaquopy aufgerufen).

   Ablauf: MainActivity lädt die Oberfläche (assets/web) in eine WebView und ruft start(). Hier läuft die
   unveränderte Tropfen-Oberfläche (tropfen.gui) in einem eigenen Faden; tkweb (statt Tk) schickt den Widgetbaum
   an die WebView und bekommt Klicks/Eingaben zurück (on_message)."""
import ipaddress, json, os, socket, sys, threading, time, traceback

ACT = None                    # aktuelle MainActivity (Java-Objekt)
ARGS = {}
_GUI = None
_perm = {}                    # Berechtigung -> threading.Event
LOG_MAX = 256 * 1024


class JavaTransport:
    """tkweb -> WebView (MainActivity.toJs -> evaluateJavascript im UI-Faden)."""

    def send(self, text):
        a = ACT
        if a is None: return
        try:
            a.toJs(text)
        except Exception:
            traceback.print_exc()


def start(activity, args_json):
    """Aus MainActivity.onCreate. Läuft die Oberfläche schon (Activity neu erzeugt), meldet sich nur die neue
       Seite an („hello“ -> komplettes Bild)."""
    global ACT, ARGS, _GUI
    ACT = activity
    ARGS = json.loads(args_json or "{}")
    _setup_env()
    from tkweb.core import RT
    if _GUI is not None and _GUI.is_alive():
        RT.ready = False
        print("TROPFEN: Oberfläche läuft bereits – neue Seite wird verbunden", flush=True)
        JavaTransport().send('{"t":"ops","ops":[{"op":"rehello"}]}')
        return
    _GUI = threading.Thread(target=_run, name="Tropfen-Oberflaeche", daemon=True)
    _GUI.start()


def _setup_env():
    dl = ARGS.get("download") or ""
    if dl: os.environ["TROPFEN_DOWNLOAD_DIR"] = dl
    if ARGS.get("appfiles"): os.environ["TROPFEN_APP_DIR"] = ARGS["appfiles"]
    os.environ.setdefault("TROPFEN_ANDROID", "1")
    if ARGS.get("files") and not os.environ.get("HOME"): os.environ["HOME"] = ARGS["files"]
    cache = ARGS.get("cache")
    if cache:                                      # Android hat kein /tmp
        os.makedirs(cache, exist_ok=True)
        os.environ["TMPDIR"] = cache
        import tempfile
        tempfile.tempdir = cache


def _sprache():
    """(3.9) Sprache „automatisch“ = Sprache des Handys"""
    try:
        from java.util import Locale
        os.environ.setdefault("LANG", str(Locale.getDefault().toLanguageTag()).replace("-", "_") + ".UTF-8")
    except Exception:
        pass


def _run():
    import tkweb
    from tkweb import core
    from tkweb.core import RT
    from tropfen_android.platform import AndroidPlatform
    core.reset()
    RT.platform = AndroidPlatform(ARGS)
    tkweb.set_transport(JavaTransport())
    RT.transport.send('{"t":"ops","ops":[{"op":"rehello"}]}')     # Seite schon geladen? -> neu anmelden
    RT.error_hook = log_error
    RT.on_hello = _on_hello
    RT.on_call = _on_call
    _install_socket_guard()
    try:
        if ARGS.get("selftest"):
            from tropfen_android import selftest
            selftest.run(ARGS)
        print(f"TROPFEN: Start der Oberfläche (Android API {ARGS.get('sdk')}, {ARGS.get('model', '')})", flush=True)
        _sprache()
        from tropfen.data import sync
        sync.DokumentTarget.zugriff = RT.platform                     # Geräte-Sync über eine Datei in Google Drive, OneDrive …
        from tropfen.gui import app as A
        A.run(ARGS.get("view"))
        print("TROPFEN: Oberfläche beendet", flush=True)
    except BaseException:
        tb = traceback.format_exc()
        log_error(tb)
        a = ACT
        if a is not None:
            try: a.fatal(tb)
            except Exception: pass
        return
    a = ACT
    if a is not None:
        try: a.pythonFinished()
        except Exception: traceback.print_exc()


_asked = {"storage": False}


def _on_hello():
    from tkweb.core import RT, add_timer
    print(f"TROPFEN-UI: Seite verbunden ({len(RT.widgets)} Widgets)", flush=True)
    if not _asked["storage"] and not ARGS.get("selftest"):
        _asked["storage"] = True
        add_timer(1200, _ask_storage)


def _ask_storage():
    """Beim ersten Start einmal fragen: Zugriff auf alle Dateien (wie am PC beliebige Dateien jeder Größe)."""
    from tkweb.core import RT
    flag = os.path.join(ARGS.get("files") or os.path.expanduser("~"), ".dateizugriff_gefragt")
    if RT.platform is None or RT.platform.storage_ok() or os.path.exists(flag): return
    try:
        with open(flag, "w") as f: f.write("1")
    except OSError:
        pass
    from tkinter import messagebox
    if messagebox.askyesno("Dateizugriff", "Tropfen kann – wie am PC – beliebige Dateien jeder Größe ver- und "
                           "entschlüsseln und legt empfangene Dateien unter „Download“ ab. Dafür braucht Android die "
                           "Erlaubnis „Zugriff auf alle Dateien“.\n\nJetzt in den Einstellungen erlauben?\n"
                           "(Geht auch später in der Dateiauswahl über „Zugriff erlauben“.)"):
        RT.platform.request_storage()


def _on_call(msg):
    if msg.get("what") == "rendered":
        print(f"TROPFEN-UI: gezeichnet ({msg.get('widgets')} Widgets, {msg.get('windows')} Fenster sichtbar)",
              flush=True)


# ------------------------------------------------------------------ Aufrufe aus Java
def on_share(json_text):
    """(3.9) „Teilen → Tropfen“ aus anderen Apps: Text ins Eingabefeld (Tropfen-Code wird gleich entschlüsselt),
       Dateien wie Drag & Drop (.trpf entschlüsseln, sonst verschlüsseln)."""
    try:
        d = json.loads(json_text or "{}")
    except ValueError:
        return
    def go(tries=[0]):
        from tropfen.gui import app as A
        a = getattr(A, "CURRENT", None)
        if a is None:
            if tries[0] < 50:
                tries[0] += 1; threading.Timer(0.2, go).start()
            return
        a.after(0, lambda: a.receive_shared(d.get("text") or "", list(d.get("files") or []), d.get("kopie") or ""))
    go()


def im_text(args_json, was, text, name="", nur_lesen=False) -> str:
    """„Tropfen“ im Menü über markiertem Text einer anderen App (ImText.java; tropfen/app/imtext.py). Läuft auch, ohne dass Tropfen selbst offen ist."""
    global ARGS
    if not ARGS:                                   # das Hauptfenster war noch nicht da: Ordner und Sprache wie dort
        ARGS = json.loads(args_json or "{}"); _setup_env(); _sprache()
        from tropfen import i18n
        from tropfen.data.config import load_config
        i18n.set_language(load_config().get("sprache", "auto"))
    from tropfen.app import imtext
    return json.dumps(imtext.auftrag(str(was), str(text), str(name), bool(nur_lesen)))


def on_message(text):
    """WebView -> Python (JavaBridge-Faden): nur einreihen."""
    from tkweb import core
    core.post(text)


def on_permission(name, granted):
    ev = _perm.get(str(name))
    if ev is not None: ev.set()


def on_dokument(adresse, name):
    """Antwort der Datei-Auswahl des Systems (Geräte-Sync über eine Cloud-App); leer = abgebrochen"""
    from tkweb.core import RT, add_timer
    add_timer(0, lambda: setattr(RT, "dokument", (str(adresse), str(name))))


def on_resume():
    from tkweb.core import RT
    if RT.platform is not None and hasattr(RT.platform, "resumed"): RT.platform.resumed()


def on_stop():
    """Die App ist nicht mehr vorn. Sperren entscheidet und macht gui/wache.py, im Faden der Oberfläche."""
    from tkweb.core import RT, add_timer
    if RT.on_weg is not None and not RT.waehlt: add_timer(0, RT.on_weg)          # nur die Datei-Auswahl liegt davor


def ist_offen() -> bool:
    """Für die Kachel in den Schnelleinstellungen (SperrKachel.java): Gibt es gerade etwas zu sperren?"""
    from tropfen.gui import app as A
    a = getattr(A, "CURRENT", None)
    return a is not None and not a.wache.zu


def on_sperren():
    from tkweb.core import add_timer
    from tropfen.gui import app as A
    a = getattr(A, "CURRENT", None)
    if a is not None: add_timer(0, a.alles_sperren)


def on_destroy(activity):
    global ACT
    try:
        same = ACT is not None and (ACT is activity or ACT.equals(activity))
    except Exception:
        same = True
    if same: ACT = None


# ------------------------------------------------------------------ Berechtigungen
def need_permission(name: str, code: int = 20, timeout: float = 180.0) -> bool:
    """Laufzeit-Berechtigung prüfen und ggf. erfragen (blockiert den aufrufenden Faden bis zur Antwort)."""
    a = ACT
    if a is None: return False
    if a.hasPermission(name): return True
    ev = threading.Event(); _perm[name] = ev
    a.requestPermission(name, int(code))
    ev.wait(timeout)
    _perm.pop(name, None)
    a = ACT
    return bool(a is not None and a.hasPermission(name))


def sdk() -> int:
    try:
        return int(ARGS.get("sdk") or 0)
    except (TypeError, ValueError):
        return 0


def _is_local(host) -> bool:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return str(host).endswith(".local")
    return not ip.is_loopback and (ip.is_private or ip.is_link_local)


def _install_socket_guard():
    """Android 17: Verbindungen ins lokale Netz (z. B. rigctld auf dem PC) brauchen ACCESS_LOCAL_NETWORK."""
    if getattr(socket.create_connection, "_tropfen", False): return
    orig = socket.create_connection

    def create_connection(address, *a, **kw):
        host = address[0] if isinstance(address, tuple) else address
        if sdk() >= 37:
            try:
                infos = socket.getaddrinfo(host, None)
                if any(_is_local(i[4][0]) for i in infos):
                    need_permission("android.permission.ACCESS_LOCAL_NETWORK", 14)
            except OSError:
                pass
        return orig(address, *a, **kw)
    create_connection._tropfen = True
    socket.create_connection = create_connection


# ------------------------------------------------------------------ Protokoll
def log_path() -> str:
    base = ARGS.get("files") or os.path.expanduser("~")
    return os.path.join(base, "tropfen-fehler.log")


def log_error(text: str) -> None:
    sys.stderr.write(text + "\n")
    try:
        p = log_path()
        if os.path.exists(p) and os.path.getsize(p) > LOG_MAX:
            os.replace(p, p + ".alt")
        with open(p, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text.rstrip() + "\n\n")
    except OSError:
        pass
