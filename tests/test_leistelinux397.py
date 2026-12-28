"""3.9.7: Linux – Symbol neben der Uhr (gui/leistelinux.py) und die Taste unter Wayland (ueberall.TastePortal) über den eigenen D-Bus-Anschluss (data/dbus.py). Läuft an einem
echten Bus (dbus-run-session); Leiste und Portal spielt der Test. gdbus (GLib) prüft das Drahtformat unabhängig. In einer echten XFCE-Leiste wurde es von Hand geprüft."""
import os, queue, shutil, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); WURZEL = os.path.join(HERE, ".."); sys.path.insert(0, WURZEL)
if not sys.platform.startswith("linux") or not shutil.which("dbus-run-session"): print("SKIP: nur Linux mit dbus-run-session"); sys.exit(0)
if os.environ.get("TROPFEN_EIGENER_BUS") != "1": sys.exit(subprocess.run(["dbus-run-session", "--", sys.executable, os.path.abspath(__file__)], env=dict(os.environ, TROPFEN_EIGENER_BUS="1")).returncode)
D = tempfile.mkdtemp(prefix="ll397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "e.json"); os.environ["XDG_RUNTIME_DIR"] = os.path.join(D, "lauf"); os.mkdir(os.environ["XDG_RUNTIME_DIR"], 0o700); os.environ["WAYLAND_DISPLAY"] = "wayland-9"
from tropfen.data import dbus, ueberall as U
from tropfen.gui import leiste, leistelinux as L
fails = 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
def warten(bis, zeit=8):
    t = time.time() + zeit
    while time.time() < t and not bis(): time.sleep(0.02)
    return bis()

# Drahtformat
W = [("sa{sv}i", ["Hä 😀", {"a": ("i", -5), "b": ("as", ["x", "y"])}, 7]), ("a(iiay)", [[(1, 2, b"abc"), (3, 4, b"")]]), ("(ia{sv}av)", [(0, {"x": ("b", True)}, [("(ia{sv}av)", (1, {}, []))])]), ("ydxtnqbgo", [255, 1.5, -9, 9, -3, 3, False, "a{sv}", "/a"]), ("ax", [[]]), ("ya(yv)", [1, [(2, ("s", "z"))]])]
def flach(w): return tuple(flach(x) for x in w) if isinstance(w, (list, tuple)) else {k: flach(x) for k, x in w.items()} if isinstance(w, dict) else w
gelesen = [dbus.lesen(s, dbus.packen(s, w))[0] for s, w in W]
ok(gelesen[0] == ["Hä 😀", {"a": -5, "b": ["x", "y"]}, 7] and gelesen[1] == [[(1, 2, b"abc"), (3, 4, b"")]] and gelesen[2] == [(0, {"x": True}, [(1, {}, [])])] and flach(gelesen[3]) == flach(W[3][1]) and gelesen[4] == [[]] and gelesen[5] == [1, [(2, "z")]], "jede Art von Wert kommt heil an")
schlecht = 0
import random
z = random.Random(397)
for s, w in W * 60:
    b = bytearray(dbus.packen(s, w)); b[z.randrange(len(b))] ^= 1 << z.randrange(8); b = bytes(b[:z.randrange(1, len(b) + 1)])
    try: dbus.lesen(s, b)
    except dbus.DBusFehler: schlecht += 1
ok(schlecht > 50, f"beschädigte Nachrichten: {schlecht} von 360 abgewiesen, keine bringt das Programm aus dem Tritt")
for s in ("a", "(i", "z", "a{s", "(" * 40 + "i" + ")" * 40):
    try: dbus.typen(s); ok(False, f"Signatur {s[:6]}")
    except dbus.DBusFehler: pass

# Die Leiste des Desktops, gespielt
class Leiste:
    def __init__(self):
        self.stuecke = []; self.b = dbus.Bus(self.ruf); self.b.rufen("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName", "su", [L.WACHE, 4])
    def ruf(self, pfad, sch, name, w):
        if name == "RegisterStatusNotifierItem": self.stuecke.append(w[0]); return "", []
        if name == "Get" and w[1] == "IsStatusNotifierHostRegistered": return "v", [("b", True)]
post = queue.Queue(); teil = leiste._Unix(post, [("zeigen", "Tropfen zeigen"), ("sperren", "Alles_sperren"), ("", ""), ("ende", "Beenden")], {"zeigen", "sperren", "ende"})
teil.einstellen(True, {}); warten(lambda: teil.symbol is not None); ok(teil.symbol is not None and not teil.da, "Desktop ohne solche Leiste: kein Symbol, Schließen beendet wie gewohnt")
leis = Leiste(); ok(warten(lambda: teil.da) and leis.stuecke == [teil.symbol.name], "die Leiste kommt später dazu: Das Symbol meldet sich von selbst an"); ziel = leis.stuecke[0]; b = leis.b
def frage(pfad, sch, name, sig="", w=()): return b.rufen(ziel, pfad, sch, name, sig, w)
s = frage(L.P_STUECK, L.EIGEN, "GetAll", "s", [L.STUECK])[0]; ok(s["Id"] == "tropfen" and s["Menu"] == L.P_MENUE and [(x[0], len(x[2])) for x in s["IconPixmap"]] == [(48, 9216), (32, 4096), (24, 2304)] and any(s["IconPixmap"][0][2]), "Name, Menü und Bild in drei Größen")
_n, baum = frage(L.P_MENUE, L.MENUE, "GetLayout", "iias", [0, -1, []]); ok([x[1].get("label", x[1].get("type")) for x in baum[2]] == ["Tropfen zeigen", "Alles__sperren", "separator", "Beenden"], "das Menü mit Strich; ein Unterstrich bleibt einer")
frage(L.P_MENUE, L.MENUE, "Event", "isvu", [2, "clicked", ("s", ""), 0]); frage(L.P_MENUE, L.MENUE, "Event", "isvu", [2, "hovered", ("s", ""), 0]); frage(L.P_MENUE, L.MENUE, "Event", "isvu", [99, "clicked", ("s", ""), 0]); frage(L.P_STUECK, L.STUECK, "Activate", "ii", [1, 1]); ok([post.get(timeout=2), post.get(timeout=2)] == ["sperren", "zeigen"] and post.empty(), "Menüpunkt und Klick kommen an, alles andere nicht")
try: frage(L.P_STUECK, "a.b", "Loeschen"); ok(False, "Unbekanntes")
except dbus.DBusFehler as e: ok("UnknownMethod" in str(e), "Unbekanntes wird abgelehnt")
if shutil.which("gdbus"):
    g = lambda *a: subprocess.run(["gdbus", *a[:1], "--session", "--dest", ziel, "--object-path", *a[1:]], capture_output=True, text=True, timeout=20).stdout
    a1, a2, a3 = g("introspect", L.P_STUECK), g("call", L.P_STUECK, "--method", L.EIGEN + ".GetAll", L.STUECK), g("call", L.P_MENUE, "--method", L.MENUE + ".GetLayout", "--", "0", "-1", "[]"); ok("IconPixmap" in a1 and "'Title': <'Tropfen'>" in a2 and "Alles__sperren" in a3, "gdbus (GLib) liest Beschreibung, Eigenschaften und Menü")
b.ende(); ok(warten(lambda: not teil.da), "Leiste abgestürzt: Tropfen weiß, dass es kein Symbol mehr gibt"); leis = Leiste(); ok(warten(lambda: teil.da) and leis.stuecke == [ziel], "neue Leiste: Das Symbol ist wieder da")
teil.einstellen(False, {}); ok(warten(lambda: teil.symbol is None and not teil.da), "Haken weg: Symbol weg"); teil.versteckt(True); ok(U.melden("zeigen", nur_versteckt=True) == 1 and post.get(timeout=2) == "zeigen", "noch einmal gestartet: holt das versteckte Fenster"); teil.versteckt(False); ok(U.melden("zeigen", nur_versteckt=True) == 0, "sichtbar: startet ganz normal")

# Das Portal, gespielt: antwortet erst mit einer Adresse, dann mit einem Signal
class Portal:
    def __init__(self, nein=False):
        self.nein, self.rufe = nein, []; self.b = dbus.Bus(self.ruf); self.b.rufen("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName", "su", [U.TastePortal.ORT, 4])
    def ruf(self, pfad, sch, name, w):
        if name not in ("CreateSession", "BindShortcuts"): return None
        self.rufe.append((name, w)); opt = w[-1]; weg = "/org/freedesktop/portal/desktop/request/1_1/" + opt["handle_token"]; bind = name == "BindShortcuts"
        threading.Timer(0.15, lambda: self.b.signal(weg, "org.freedesktop.portal.Request", "Response", "ua{sv}", [1 if self.nein and bind else 0, {} if bind else {"session_handle": ("s", "/org/freedesktop/portal/desktop/session/1_1/tropfen")}])).start(); return "o", [weg]
    def druck(self, was="sperren"): self.b.signal(U.TastePortal.WEG, U.TastePortal.NAME, "Activated", "osta{sv}", ["/org/freedesktop/portal/desktop/session/1_1/tropfen", was, 1, {}])
ok(U.wayland() and list(U.tasten()) == list(U.TASTEN), "Wayland erkannt"); p = Portal(); teil.einstellen(False, {"sperren": "su-f11"}); ok(warten(lambda: len(p.rufe) == 2), "Taste gewählt: Das Portal wird gefragt"); w = p.rufe[1][1]; ok(w[1] == [("sperren", {"description": "Alles sperren", "preferred_trigger": "CTRL+SHIFT+F11"})], f"mit Namen und Wunschtaste {w[1]}")
time.sleep(0.4); p.druck("anderes"); p.druck(); ok(post.get(timeout=3) == "sperren" and post.empty(), "gedrückt: sperrt, genau einmal"); p.druck("kopiert"); time.sleep(0.3); ok(post.empty(), "eine Taste, die man nicht gewählt hat, tut nichts")
teil.einstellen(False, {"sperren": "su-f11", "kopiert": "su-f10"}); ok(warten(lambda: len(p.rufe) == 4) and [(x[0], x[1]["preferred_trigger"]) for x in p.rufe[3][1][1]] == [("sperren", "CTRL+SHIFT+F11"), ("kopiert", "CTRL+SHIFT+F10")], "zweite Taste: Das Portal bekommt beide in einer Anmeldung")
time.sleep(0.4); p.druck("kopiert"); ok(post.get(timeout=3) == "kopiert" and post.empty(), "die zweite öffnet nur hier das kleine Fenster"); teil.einstellen(False, {}); time.sleep(0.3); p.druck(); time.sleep(0.4); ok(post.empty(), "abgewählt: hört nicht mehr zu"); p.b.ende(); time.sleep(0.2)
p = Portal(nein=True); teil.einstellen(False, {"sperren": "su-f9"}); ok(post.get(timeout=5) == "taste-geht-nicht", "im Fenster des Systems abgelehnt: Tropfen sagt es"); teil.nochmal(""); p.nein = False; teil.einstellen(False, {"sperren": "su-f9"}); time.sleep(0.8); p.druck(); ok(post.get(timeout=3) == "sperren", "noch einmal gewählt: klappt"); p.b.ende(); teil.einstellen(False, {})
teil.einstellen(False, {"sperren": "su-f11"}); ok(post.get(timeout=35) == "taste-geht-nicht", "Desktop ohne dieses Portal: Tropfen sagt es (daneben steht der Weg über die Einstellungen)"); teil.ende(); leis.b.ende(); ok(U.melden() == 0, "nach dem Beenden hört niemand mehr zu")
shutil.rmtree(D, ignore_errors=True); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
