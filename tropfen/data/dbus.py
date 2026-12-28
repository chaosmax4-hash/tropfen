"""Kleiner D-Bus-Anschluss ohne fremde Bibliotheken (3.9.7) – nur, was das Symbol neben der Uhr unter Linux braucht (gui/leistelinux.py): verbinden, Methoden
   rufen, Signale empfangen und eigene Objekte anbieten. Drahtformat nach der D-Bus-Spezifikation: Kopf, Felder, Körper; jeder Wert steht an einer Stelle, die
   durch seine Ausrichtung teilbar ist. Alles, was vom Bus kommt, gilt als fremde Eingabe: Längen und Tiefe sind begrenzt, ein Fehler beendet die Verbindung."""
import os, socket, struct, threading

RUF, ANTWORT, FEHLER, SIGNAL = 1, 2, 3, 4
GROESSTE, TIEFE = 8 << 20, 16
_FEST = {"y": ("B", 1), "b": ("I", 4), "n": ("h", 2), "q": ("H", 2), "i": ("i", 4), "u": ("I", 4), "x": ("q", 8), "t": ("Q", 8), "d": ("d", 8)}
_AUSR = {**{k: n for k, (_f, n) in _FEST.items()}, "s": 4, "o": 4, "g": 1, "a": 4, "(": 8, "{": 8, "v": 1}
_KOPF = {1: "o", 2: "s", 3: "s", 4: "s", 5: "u", 6: "s", 7: "s", 8: "g", 9: "u"}      # Pfad, Schnittstelle, Name, Fehler, Antwort auf, Ziel, Absender, Signatur, Dateien


class DBusFehler(OSError): """Nur für Fachleute: Wer den Bus benutzt, fängt ihn ab und macht ohne weiter"""


def typen(sig: str) -> list:
    """„sa{sv}i“ → [„s“, „a{sv}“, „i“]"""
    aus, i = [], 0

    def einer(i, tief=0):
        if tief > TIEFE or i >= len(sig): raise DBusFehler("D-Bus: signature")
        c = sig[i]
        if c == "a": return einer(i + 1, tief + 1)
        if c in "({":
            zu, i = {"(": ")", "{": "}"}[c], i + 1
            while i < len(sig) and sig[i] != zu: i = einer(i, tief + 1)
            if i >= len(sig): raise DBusFehler("D-Bus: signature")
            return i + 1
        if c not in _AUSR: raise DBusFehler("D-Bus: unknown type")
        return i + 1
    while i < len(sig): j = einer(i); aus.append(sig[i:j]); i = j
    return aus


def packen(sig: str, werte, ab: int = 0) -> bytes:
    """Werte zu einer Signatur. Varianten: (Signatur, Wert). ab: Stelle in der Nachricht (für die Ausrichtung)"""
    aus = bytearray()

    def luecke(n): aus.extend(bytes(-(ab + len(aus)) % n))

    def rein(t, w):
        c = t[0]; luecke(_AUSR[c])
        if c in _FEST: aus.extend(struct.pack("<" + _FEST[c][0], w))
        elif c in "so": b = w.encode("utf-8"); aus.extend(struct.pack("<I", len(b)) + b + b"\0")
        elif c == "g": b = w.encode("ascii"); aus.extend(bytes([len(b)]) + b + b"\0")
        elif c == "v": rein("g", w[0]); rein(w[0], w[1])
        elif c in "({":
            for u, x in zip(typen(t[1:-1]), w): rein(u, x)
        else:                                                      # Liste: Länge ohne die Lücke davor
            u = t[1:]; stelle = len(aus); aus.extend(b"\0\0\0\0"); luecke(_AUSR[u[0]]); anfang = len(aus)
            if u == "y": aus.extend(w)
            else:
                for x in (w.items() if isinstance(w, dict) else w): rein(u, x)
            aus[stelle:stelle + 4] = struct.pack("<I", len(aus) - anfang)
    for t, w in zip(typen(sig), werte): rein(t, w)
    return bytes(aus)


def lesen(sig: str, b: bytes, pos: int = 0, ordnung: str = "<"):
    """→ ([Werte], Stelle danach). Varianten kommen als ihr Wert heraus, a{…} als dict, ay als bytes"""
    def raus(t, pos, tief):
        if tief > TIEFE: raise DBusFehler("D-Bus: nesting")
        c = t[0]; pos += -pos % _AUSR[c]
        if c in _FEST: f, n = _FEST[c]; w = struct.unpack_from(ordnung + f, b, pos)[0]; return (bool(w) if c == "b" else w), pos + n
        if c in "so":
            n = struct.unpack_from(ordnung + "I", b, pos)[0]
            if pos + 4 + n + 1 > len(b): raise DBusFehler("D-Bus: string length")
            return b[pos + 4:pos + 4 + n].decode("utf-8", "replace"), pos + 5 + n
        if c == "g": n = b[pos]; return b[pos + 1:pos + 1 + n].decode("ascii", "replace"), pos + 2 + n
        if c == "v":
            s, pos = raus("g", pos, tief + 1); u = typen(s)
            if len(u) != 1: raise DBusFehler("D-Bus: variant")
            return raus(u[0], pos, tief + 1)
        if c in "({":
            aus = []
            for u in typen(t[1:-1]): w, pos = raus(u, pos, tief + 1); aus.append(w)
            return tuple(aus), pos
        n = struct.unpack_from(ordnung + "I", b, pos)[0]; u = t[1:]; pos += 4; pos += -pos % _AUSR[u[0]]; ende = pos + n
        if n > GROESSTE or ende > len(b): raise DBusFehler("D-Bus: array length")
        if u == "y": return bytes(b[pos:ende]), ende
        aus = []
        while pos < ende: w, pos = raus(u, pos, tief + 1); aus.append(w)
        return (dict(aus) if u[0] == "{" else aus), pos
    aus = []
    try:
        for t in typen(sig): w, pos = raus(t, pos, 0); aus.append(w)
    except (struct.error, IndexError, TypeError): raise DBusFehler("D-Bus: damaged") from None
    return aus, pos


def nachricht(art: int, nr: int, felder: dict, sig: str = "", werte=()) -> bytes:
    k = packen(sig, werte) if sig else b""
    f = [(n, (_KOPF[n], w)) for n, w in felder.items() if w is not None] + ([(8, ("g", sig))] if sig else [])
    kopf = struct.pack("<cBBBII", b"l", art, 0, 1, len(k), nr) + packen("a(yv)", [f], 12)
    return kopf + bytes(-len(kopf) % 8) + k


class Bus:
    """Verbindung zum Sitzungs-Bus. bei_ruf(Pfad, Schnittstelle, Name, Werte) → (Signatur, Werte) beantwortet Rufe von außen (None = unbekannt);
       bei_signal(Pfad, Name, Werte) bekommt Signale. Beides läuft im Lese-Thread."""

    def __init__(self, bei_ruf=None, bei_signal=None, adresse: str = None):
        self.bei_ruf, self.bei_signal, self._nr, self._warten, self._schloss, self.offen = bei_ruf, bei_signal, 0, {}, threading.Lock(), True
        self.s = self._verbinden(adresse or os.environ.get("DBUS_SESSION_BUS_ADDRESS") or f"unix:path=/run/user/{os.getuid()}/bus"); self._rest = b""
        threading.Thread(target=self._lesen, name="Tropfen-DBus", daemon=True).start()
        self.name = self.rufen("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "Hello")[0]

    @staticmethod
    def _verbinden(adresse: str):
        for a in adresse.split(";"):
            art, _, rest = a.partition(":"); w = dict(x.split("=", 1) for x in rest.split(",") if "=" in x)
            ziel = w.get("path") or ("\0" + w["abstract"] if "abstract" in w else "")
            if art != "unix" or not ziel: continue
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                s.settimeout(5); s.connect(ziel); s.sendall(b"\0AUTH EXTERNAL " + str(os.getuid()).encode().hex().encode() + b"\r\n"); z = b""
                while not z.endswith(b"\r\n") and len(z) < 1024:
                    x = s.recv(256)
                    if not x: break
                    z += x
                if not z.startswith(b"OK "): raise DBusFehler("D-Bus: auth")
                s.sendall(b"BEGIN\r\n"); s.settimeout(None); return s
            except OSError: s.close()
        raise DBusFehler("D-Bus: no connection")

    def _genau(self, n: int) -> bytes:
        while len(self._rest) < n:
            x = self.s.recv(max(4096, n - len(self._rest)))
            if not x: raise DBusFehler("D-Bus: closed")
            self._rest += x
        b, self._rest = self._rest[:n], self._rest[n:]; return b

    def _lesen(self):
        try:
            while self.offen:
                k = self._genau(16)
                if k[:1] not in (b"l", b"B"): raise DBusFehler("D-Bus: damaged")
                o = "<" if k[:1] == b"l" else ">"; art, laenge, nr, felder = k[1], *struct.unpack(o + "III", k[4:16])
                if laenge > GROESSTE or felder > GROESSTE: raise DBusFehler("D-Bus: message size")
                f = dict(lesen("a(yv)", k + self._genau(felder + -(16 + felder) % 8), 12, o)[0][0]); koerper = self._genau(laenge)
                self._bekommen(art, nr, f, lesen(f[8], koerper, 0, o)[0] if f.get(8) else [])
        except OSError: pass
        finally:
            self.offen = False
            for w in list(self._warten.values()): w[0].set()

    def _bekommen(self, art, nr, f, werte):
        if art in (ANTWORT, FEHLER):
            w = self._warten.pop(f.get(5), None)
            if w: w[1] = werte if art == ANTWORT else DBusFehler(f"{f.get(4)}: {werte[0] if werte else ''}"); w[0].set()
        elif art == SIGNAL:
            if self.bei_signal: self.bei_signal(f.get(1), f.get(3), werte)
        elif art == RUF:
            try: r = self.bei_ruf(f.get(1), f.get(2), f.get(3), werte) if self.bei_ruf else None
            except Exception: r = None                                 # eine Anfrage, die nicht passt, darf die Verbindung nicht kosten
            if r is None: self._senden(FEHLER, {4: "org.freedesktop.DBus.Error.UnknownMethod", 5: nr, 6: f.get(7)}, "s", ["unknown"])
            else: self._senden(ANTWORT, {5: nr, 6: f.get(7)}, *r)

    def _senden(self, art, felder, sig="", werte=(), warte=None) -> int:
        with self._schloss:
            self._nr += 1; nr = self._nr
            if warte is not None: self._warten[nr] = warte
            self.s.sendall(nachricht(art, nr, felder, sig, werte)); return nr

    def rufen(self, ziel, pfad, schnittstelle, name, sig="", werte=(), zeit=5.0) -> list:
        """Methode rufen und auf die Antwort warten (nicht aus bei_ruf oder bei_signal heraus: Die laufen im Lese-Thread)"""
        w = [threading.Event(), DBusFehler("D-Bus: no reply")]; self._senden(RUF, {1: pfad, 2: schnittstelle, 3: name, 6: ziel}, sig, werte, w)
        w[0].wait(zeit)
        if isinstance(w[1], Exception): raise w[1]
        return w[1]

    def signal(self, pfad, schnittstelle, name, sig="", werte=()): self._senden(SIGNAL, {1: pfad, 2: schnittstelle, 3: name}, sig, werte)

    def ende(self):
        self.offen = False
        try: self.s.shutdown(socket.SHUT_RDWR)
        except OSError: pass
        self.s.close()
