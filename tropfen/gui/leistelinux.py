"""Symbol neben der Uhr unter Linux (3.9.7): StatusNotifierItem und com.canonical.dbusmenu über den eigenen kleinen D-Bus-Anschluss (data/dbus.py) – ohne GTK oder
   Qt. Das zeigen KDE, Cinnamon, XFCE, MATE, LXQt, Budgie und GNOME mit der Erweiterung „AppIndicator“ (bei Ubuntu von Haus aus dabei). Zeigt der Desktop so etwas
   nicht, bleibt da=False, und Tropfen beendet sich beim Schließen wie gewohnt."""
import os, struct, threading, zlib

from tropfen.data import dbus

WACHE, STUECK, MENUE = "org.kde.StatusNotifierWatcher", "org.kde.StatusNotifierItem", "com.canonical.dbusmenu"
P_STUECK, P_MENUE, EIGEN, EINSICHT = "/StatusNotifierItem", "/MenuBar", "org.freedesktop.DBus.Properties", "org.freedesktop.DBus.Introspectable"
_XML = f"""<!DOCTYPE node PUBLIC "-//freedesktop//DTD D-BUS Object Introspection 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/introspect.dtd"><node>
<interface name="{STUECK}"><property name="Category" type="s" access="read"/><property name="Id" type="s" access="read"/><property name="Title" type="s" access="read"/><property name="Status" type="s" access="read"/>
<property name="WindowId" type="i" access="read"/><property name="IconName" type="s" access="read"/><property name="IconPixmap" type="a(iiay)" access="read"/><property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
<property name="ItemIsMenu" type="b" access="read"/><property name="Menu" type="o" access="read"/><method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method><method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
<method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method><signal name="NewToolTip"/><signal name="NewIcon"/><signal name="NewStatus"><arg type="s"/></signal></interface>
<interface name="{MENUE}"><property name="Version" type="u" access="read"/><property name="TextDirection" type="s" access="read"/><property name="Status" type="s" access="read"/><property name="IconThemePath" type="as" access="read"/>
<method name="GetLayout"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/><arg type="u" direction="out"/><arg type="(ia{{sv}}av)" direction="out"/></method>
<method name="GetGroupProperties"><arg type="ai" direction="in"/><arg type="as" direction="in"/><arg type="a(ia{{sv}})" direction="out"/></method><method name="GetProperty"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/></method>
<method name="Event"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="in"/><arg type="u" direction="in"/></method><method name="EventGroup"><arg type="a(isvu)" direction="in"/><arg type="ai" direction="out"/></method>
<method name="AboutToShow"><arg type="i" direction="in"/><arg type="b" direction="out"/></method><method name="AboutToShowGroup"><arg type="ai" direction="in"/><arg type="ai" direction="out"/><arg type="ai" direction="out"/></method>
<signal name="LayoutUpdated"><arg type="u"/><arg type="i"/></signal></interface></node>"""


def bildpunkte(png: bytes, groessen=(48, 32, 24)) -> list:
    """PNG (RGBA, 8 Bit) → [(Breite, Höhe, ARGB-Bytes)] in den gewünschten Größen, jede aus dem Durchschnitt der Punkte darunter"""
    pos, teile, b, h = 8, b"", 0, 0
    while pos < len(png):
        n, art = struct.unpack(">I4s", png[pos:pos + 8]); d = png[pos + 8:pos + 8 + n]; pos += 12 + n
        if art == b"IHDR": b, h, tiefe, farbe, _k, _f, versetzt = struct.unpack(">IIBBBBB", d)
        elif art == b"IDAT": teile += d
    if (tiefe, farbe, versetzt) != (8, 6, 0): return []
    roh, z, vor, zeilen = zlib.decompress(teile), b * 4, bytes(b * 4), []
    for y in range(h):
        f, x = roh[y * (z + 1)], bytearray(roh[y * (z + 1) + 1:(y + 1) * (z + 1)])
        for i in range(z):
            l, o, lo = x[i - 4] if i >= 4 else 0, vor[i], vor[i - 4] if i >= 4 else 0
            if f == 1: x[i] = x[i] + l & 255
            elif f == 2: x[i] = x[i] + o & 255
            elif f == 3: x[i] = x[i] + (l + o >> 1) & 255
            elif f == 4: p = l + o - lo; a, c, e = abs(p - l), abs(p - o), abs(p - lo); x[i] = x[i] + (l if a <= c and a <= e else o if c <= e else lo) & 255
        vor = bytes(x); zeilen.append(vor)
    aus = []
    for g in groessen:
        d = bytearray()
        for y in range(g):
            y0, y1 = y * h // g, max(y * h // g + 1, (y + 1) * h // g)
            for x in range(g):
                x0, x1 = x * b // g, max(x * b // g + 1, (x + 1) * b // g); s = [0, 0, 0, 0]; n = (y1 - y0) * (x1 - x0)
                for q in zeilen[y0:y1]:
                    for i in range(x0 * 4, x1 * 4, 4): a = q[i + 3]; s[0] += a; s[1] += q[i] * a; s[2] += q[i + 1] * a; s[3] += q[i + 2] * a
                d += bytes((s[0] // n, *(c // s[0] if s[0] else 0 for c in s[1:])))
        aus.append((g, g, bytes(d)))
    return aus


class Symbol:
    """post bekommt Aufträge („zeigen“ beim Klick, sonst der gewählte Menüpunkt)"""

    def __init__(self, post, menue: list, tipp: str = "Tropfen"):
        self.post, self.menue, self.tipp, self.da, self.zu = post, menue, tipp, False, False
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tropfen.png"), "rb") as f: self.bild = bildpunkte(f.read())
        self.bus = dbus.Bus(self._ruf, self._signal); self.name = f"{STUECK}-{os.getpid()}-1"
        frei = lambda n, sig, w: self.bus.rufen("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", n, sig, w)
        frei("RequestName", "su", [self.name, 4]); frei("AddMatch", "s", [f"type='signal',sender='org.freedesktop.DBus',interface='org.freedesktop.DBus',member='NameOwnerChanged',arg0='{WACHE}'"])
        self._anmelden()

    def _anmelden(self):
        """Dem Desktop sagen, dass es das Symbol gibt. Er meldet sich vielleicht erst später (Anmeldung, Neustart der Leiste): siehe _signal"""
        try:
            self.bus.rufen(WACHE, "/StatusNotifierWatcher", WACHE, "RegisterStatusNotifierItem", "s", [self.name])
            self.da = bool(self.bus.rufen(WACHE, "/StatusNotifierWatcher", EIGEN, "Get", "ss", [WACHE, "IsStatusNotifierHostRegistered"])[0])
        except OSError: self.da = False

    def _signal(self, _pfad, name, werte):
        if name != "NameOwnerChanged" or len(werte) != 3 or werte[0] != WACHE: return
        self.da = False
        if werte[2] and not self.zu: threading.Thread(target=self._anmelden, name="Tropfen-Leiste", daemon=True).start()      # nicht im Lese-Thread: Er wartete auf sich selbst

    # ---- Fragen des Desktops
    def _stueck(self) -> dict:
        return {"Category": ("s", "ApplicationStatus"), "Id": ("s", "tropfen"), "Title": ("s", "Tropfen"), "Status": ("s", "Active"), "WindowId": ("i", 0), "IconName": ("s", ""), "IconPixmap": ("a(iiay)", self.bild),
                "ToolTip": ("(sa(iiay)ss)", ("", [], self.tipp, "")), "ItemIsMenu": ("b", False), "Menu": ("o", P_MENUE)}

    _LISTE = {"Version": ("u", 3), "TextDirection": ("s", "ltr"), "Status": ("s", "normal"), "IconThemePath": ("as", [])}

    def _punkt(self, i: int) -> dict:
        if i == 0: return {"children-display": ("s", "submenu")}
        text = self.menue[i - 1][1]
        return {"label": ("s", text.replace("_", "__")), "enabled": ("b", True), "visible": ("b", True)} if text else {"type": ("s", "separator"), "visible": ("b", True)}

    def _ruf(self, pfad, schnittstelle, name, w):
        if schnittstelle == "org.freedesktop.DBus.Peer" and name == "Ping": return "", []
        if schnittstelle == EINSICHT and name == "Introspect":
            return "s", [_XML if pfad in (P_STUECK, P_MENUE) else f'<node><node name="{P_STUECK[1:]}"/><node name="{P_MENUE[1:]}"/></node>']
        if schnittstelle == EIGEN and pfad in (P_STUECK, P_MENUE):
            alle = self._stueck() if pfad == P_STUECK else self._LISTE
            return ("v", [alle[w[1]]]) if name == "Get" and w[1] in alle else ("a{sv}", [alle]) if name == "GetAll" else None
        if pfad == P_STUECK and schnittstelle in (STUECK, None):
            if name == "Activate": self.post.put("zeigen")
            return ("", []) if name in ("Activate", "SecondaryActivate", "ContextMenu", "Scroll", "ProvideXdgActivationToken") else None
        if pfad != P_MENUE or schnittstelle not in (MENUE, None): return None
        alle = range(1, len(self.menue) + 1)
        if name == "GetLayout": return "u(ia{sv}av)", [1, (w[0], self._punkt(w[0]), [("(ia{sv}av)", (i, self._punkt(i), [])) for i in alle] if w[0] == 0 and w[1] != 0 else [])]
        if name == "GetGroupProperties": return "a(ia{sv})", [[(i, self._punkt(i)) for i in (w[0] or [0, *alle]) if 0 <= i <= len(self.menue)]]
        if name == "GetProperty": p = self._punkt(w[0]).get(w[1]); return p and ("v", [p])
        if name in ("Event", "EventGroup"):
            for i, art, *_r in ([w] if name == "Event" else w[0]):
                if art == "clicked" and 0 < i <= len(self.menue) and self.menue[i - 1][0]: self.post.put(self.menue[i - 1][0])
            return ("", []) if name == "Event" else ("ai", [[]])
        return ("b", [False]) if name == "AboutToShow" else ("aiai", [[], []]) if name == "AboutToShowGroup" else None

    # ---- von außen
    def text(self, tipp: str):
        if tipp != self.tipp:
            self.tipp = tipp
            try: self.bus.signal(P_STUECK, STUECK, "NewToolTip")
            except OSError: pass

    def ende(self): self.zu, self.da = True, False; self.bus.ende()       # mit der Verbindung verschwindet auch das Symbol
