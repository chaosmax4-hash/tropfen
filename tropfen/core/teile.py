"""Krypto-Schicht: eine .trpf in Teile fester Größe aufteilen (3.9.7) – für Discord, E-Mail oder Sticks mit FAT32.

   Aufgeteilt wird die fertig verschlüsselte Datei, mit oder ohne Fehlerschutz. An der Verschlüsselung ändert das nichts, und Zusammensetzen geht
   ohne Schlüssel. Jeder Teil ist für sich eine Datei „….teil01von04.trpf“; der Name ist nur für Menschen, es zählt der Kopf:
       Kopf (48)      "TRPT" | 1 | 0 0 0 | Kennung (8, zufällig, bei allen Teilen gleich) | Nummer u32 (ab 1) | Anzahl u32 |
                      Länge der ganzen Datei u64 | Stelle dieses Teils darin u64 | Länge dieses Teils u64
       Inhalt         dieser Ausschnitt der .trpf
       Prüfsumme (16) SHA-256(Inhalt | Kopf)[0:16] – sagt, WELCHER Teil beschädigt ist; gegen absichtliches Verändern schützt wie immer die .trpf selbst
   Öffnet man irgendeinen Teil, sucht Tropfen die anderen im selben Ordner. Fehlt einer, sagt es welcher – oder rechnet ihn aus dem Fehlerschutz
   nach, wenn der stark genug ist (core/fehlerschutz.py)."""
import hashlib, io, os, re, shutil, struct

from tropfen import resources
from tropfen.errors import DecodeError

MAGIC, KOPF, ENDE = b"TRPT", 48, 16
KLEINSTER = 1 << 16                                        # kleiner lohnt sich kein Teil
MAX_TEILE = 9999
WORTE = ("teil", "von")                                    # für die Dateinamen; andere Sprachen: ("part", "of"), siehe gui/app.py setup_language
_NAME = re.compile(r"\.(?:teil|part)\d+(?:von|of)\d+$", re.I)


def _kopf(kennung: bytes, nr: int, anzahl: int, ganz: int, ab: int, laenge: int) -> bytes:
    return MAGIC + b"\1\0\0\0" + kennung + struct.pack(">IIQQQ", nr, anzahl, ganz, ab, laenge)


def kopf_lesen(b: bytes):
    """{kennung, nr, anzahl, ganz, ab, laenge} – None, wenn das kein Teil ist. DecodeError bei einer neueren Fassung oder Unsinn."""
    if len(b) < KOPF or b[:4] != MAGIC: return None
    if b[4] != 1: raise DecodeError("Dieser Teil stammt von einem neueren Tropfen – bitte Tropfen aktualisieren.")
    nr, anzahl, ganz, ab, laenge = struct.unpack(">IIQQQ", b[16:KOPF])
    if not (1 <= nr <= anzahl <= MAX_TEILE and laenge and ab + laenge <= ganz): raise DecodeError("Tropfen-Datei: Kopf dieses Teils beschädigt.")
    return dict(kennung=b[8:16], nr=nr, anzahl=anzahl, ganz=ganz, ab=ab, laenge=laenge)


def _kopf_von(pfad: str):
    try:
        with open(pfad, "rb") as f: return kopf_lesen(f.read(KOPF))
    except (OSError, DecodeError): return None


def ist_teil(f) -> bool:
    f.seek(0); b = f.read(4); f.seek(0)
    return b == MAGIC


def name(basis: str, nr: int, anzahl: int) -> str:
    """„Film.mkv.trpf“ → „Film.mkv.teil01von12.trpf“ (andere Sprachen: part01of12)"""
    stamm, ext = os.path.splitext(basis); b = max(2, len(str(anzahl)))
    return f"{stamm}.{WORTE[0]}{nr:0{b}}{WORTE[1]}{anzahl:0{b}}{ext}"


# ---------------------------------------------------------------- Schreiben
class Schreiber:
    """Datenstrom, der sich auf mehrere Dateien verteilt: write(…) wie bei einer Datei, am Ende ende(True) – oder ende(False), dann bleibt nichts.
       Erst wenn alles fertig ist, bekommen die Teile ihre Namen; Vorhandenes wird nie überschrieben."""

    def __init__(self, dst: str, groesse: int):
        if groesse < KLEINSTER: raise ValueError(f"Ein Teil muss mindestens {KLEINSTER >> 10} KB groß sein.")
        self.dst, self.platz, self.kennung = dst, groesse - KOPF - ENDE, os.urandom(8)
        self.teile, self.f, self.ganz, self.pfade = [], None, 0, []

    def write(self, b) -> int:
        n0, b = len(b), memoryview(b)
        while len(b):
            if self.f is None:
                if len(self.teile) >= MAX_TEILE: raise ValueError("Das wären zu viele Teile – bitte größere wählen.")
                from tropfen.core.filecrypt import _temp_beside
                tmp, self.f = _temp_beside(self.dst); self.f.write(bytes(KOPF)); self.teile.append([tmp, self.ganz, 0, hashlib.sha256()])
            t = self.teile[-1]; n = min(len(b), self.platz - t[2])
            self.f.write(b[:n]); t[3].update(b[:n]); t[2] += n; self.ganz += n; b = b[n:]
            if t[2] == self.platz: self.f.close(); self.f = None
        return n0

    def ende(self, ok: bool):
        try:
            if self.f is not None: self.f.close(); self.f = None
            if ok: self._fertig()
        finally:
            if not ok or not self.pfade:
                for t in self.teile:
                    try: os.remove(t[0])
                    except OSError: pass

    def _einzeln(self):
        """Es passt doch in eine Datei (gut gepackt): eine ganz normale daraus machen, ohne Kopf und Ende eines Teils."""
        from tropfen.core.filecrypt import _finish_temp, _temp_beside
        tmp, f = _temp_beside(self.dst); ok = False
        try:
            with open(self.teile[0][0], "rb") as q:
                q.seek(KOPF); shutil.copyfileobj(q, f, 1 << 20)
            ok = True
        finally: _finish_temp(tmp, f, self.dst, ok)
        resources.geduldig(os.remove, self.teile[0][0]); self.pfade = [self.dst]

    def _fertig(self):
        m = len(self.teile)
        if m == 1: return self._einzeln()
        for i, (tmp, ab, laenge, summe) in enumerate(self.teile, 1):
            k = _kopf(self.kennung, i, m, self.ganz, ab, laenge); summe.update(k)
            with open(tmp, "r+b") as f: f.write(k); f.seek(0, 2); f.write(summe.digest()[:ENDE]); f.flush(); os.fsync(f.fileno())
        basis, n = self.dst, 1
        while True:                                        # freier Name für ALLE Teile
            ziele = [name(basis, i, m) for i in range(1, m + 1)]
            if not any(os.path.lexists(z) for z in ziele): break
            n += 1; s, e = os.path.splitext(self.dst); basis = f"{s} ({n}){e}"
        fertig = []
        try:
            for (tmp, *_r), z in zip(self.teile, ziele): resources.geduldig(os.replace, tmp, z); fertig.append(z)
        except OSError:
            for z in fertig:
                try: os.remove(z)
                except OSError: pass
            raise
        self.pfade = ziele


# ---------------------------------------------------------------- Lesen
def finden(pfad: str) -> tuple:
    """(Kopf des Teils pfad, {Nummer: Pfad}) – alle Teile derselben Datei im selben Ordner, egal wie sie heißen."""
    k = _kopf_von(pfad)
    if k is None:
        with open(pfad, "rb") as f: kopf_lesen(f.read(KOPF))        # nennt den Grund
        raise DecodeError("Tropfen-Datei: Kopf dieses Teils beschädigt.")
    ordner, da = os.path.dirname(os.path.abspath(pfad)), {k["nr"]: pfad}
    try: namen = sorted(os.listdir(ordner))
    except OSError: namen = []
    aehnlich = _NAME.sub("", os.path.splitext(os.path.basename(pfad))[0])
    namen.sort(key=lambda n: not n.startswith(aehnlich))   # ähnliche Namen zuerst: dann muss Tropfen nicht den ganzen Ordner lesen
    for n in namen:
        if len(da) == k["anzahl"]: break
        p = os.path.join(ordner, n)
        if not os.path.isfile(p) or os.path.getsize(p) < KOPF + ENDE: continue
        x = _kopf_von(p)
        if x and x["kennung"] == k["kennung"] and (x["anzahl"], x["ganz"]) == (k["anzahl"], k["ganz"]): da.setdefault(x["nr"], p)
    return k, da


def nur_erste(pfade: list) -> list:
    """Aus einer Auswahl je aufgeteilter Datei nur einen Teil behalten – sonst würde sie so oft geöffnet, wie Teile gewählt sind."""
    aus, gesehen = [], set()
    for p in pfade:
        k = _kopf_von(p) if os.path.isfile(p) else None
        if k:
            if k["kennung"] in gesehen: continue
            gesehen.add(k["kennung"])
        aus.append(p)
    return aus


class Leser(io.RawIOBase):
    """Alle Teile lesen, als wären sie eine Datei (read, seek, tell). fehlend: Nummern, die nicht da sind – dort stehen Nullen."""

    _f, _nr = None, 0                                      # gerade geöffneter Teil

    def __init__(self, pfad: str):
        super().__init__()
        self.kopf, self.da = finden(pfad); self.anzahl, self.laenge = self.kopf["anzahl"], self.kopf["ganz"]
        self.fehlend = [i for i in range(1, self.anzahl + 1) if i not in self.da]
        self.stuecke = sorted((x["ab"], x["laenge"], nr) for nr, x in ((nr, _kopf_von(p)) for nr, p in self.da.items()) if x)
        self.pos, self.benutzt = 0, set()

    def vollstaendig(self):
        """DecodeError, wenn Teile fehlen (und kein Fehlerschutz sie ersetzen kann)."""
        if not self.fehlend: return
        welche = ", ".join(map(str, self.fehlend[:12])) + (" …" if len(self.fehlend) > 12 else "")
        raise DecodeError(f"Diese Datei ist in {self.anzahl} Teile aufgeteilt. Es fehlt: Teil {welche}. Lege alle Teile in denselben Ordner."
                          if len(self.fehlend) == 1 else
                          f"Diese Datei ist in {self.anzahl} Teile aufgeteilt. Es fehlen die Teile {welche}. Lege alle in denselben Ordner.")

    def readable(self) -> bool: return True
    def seekable(self) -> bool: return True
    def tell(self) -> int: return self.pos

    def seek(self, wo: int, art: int = 0) -> int:
        self.pos = max(0, wo + (self.pos if art == 1 else self.laenge if art == 2 else 0)); return self.pos

    def _datei(self, nr: int):
        if self._nr != nr:
            if self._f: self._f.close()
            self._f, self._nr = open(self.da[nr], "rb"), nr; self.benutzt.add(nr)
        return self._f

    def read(self, n: int = -1) -> bytes:
        rest = max(0, self.laenge - self.pos); n = rest if n is None or n < 0 else min(n, rest); aus = bytearray()
        while len(aus) < n:
            p, will = self.pos, n - len(aus)
            t = next(((ab, l, nr) for ab, l, nr in self.stuecke if ab <= p < ab + l), None)
            if t is None:                                  # Loch bis zum nächsten vorhandenen Teil
                bis = min([ab for ab, _l, _nr in self.stuecke if ab > p], default=self.laenge); b = bytes(min(will, bis - p))
            else:
                f = self._datei(t[2]); f.seek(KOPF + p - t[0]); b = f.read(min(will, t[0] + t[1] - p))
                if not b: b = bytes(min(will, t[0] + t[1] - p))      # Datei kürzer als angesagt: wie ein Loch, die Prüfsumme meldet es
            aus += b; self.pos += len(b)
        return bytes(aus)

    def readinto(self, puffer) -> int:
        b = self.read(len(puffer)); puffer[:len(b)] = b; return len(b)

    def kaputte(self, nur_benutzte: bool = True) -> list:
        """Nummern der Teile, deren Prüfsumme nicht stimmt."""
        aus = []
        for nr, p in sorted(self.da.items()):
            if nur_benutzte and nr not in self.benutzt: continue
            try:
                with open(p, "rb") as f:
                    k = f.read(KOPF); x = kopf_lesen(k); h, rest = hashlib.sha256(), x["laenge"] if x else 0
                    while rest:
                        resources.checkpoint(); b = f.read(min(rest, 1 << 20))
                        if not b: break
                        h.update(b); rest -= len(b)
                    h.update(k)
                    if not x or rest or f.read(ENDE) != h.digest()[:ENDE]: aus.append(nr)
            except (OSError, DecodeError): aus.append(nr)
        return aus

    def close(self):
        if self._f: self._f.close(); self._f, self._nr = None, 0
        super().close()


def zusammensetzen(pfad: str, dst: str = None) -> str:
    """Aus den Teilen wieder die eine .trpf machen (ohne Schlüssel). Rückgabe: Pfad."""
    from tropfen.core.filecrypt import _finish_temp, _free_name, _temp_beside
    with Leser(pfad) as t:
        t.vollstaendig(); kaputt = t.kaputte(False)
        if kaputt: raise DecodeError(_kaputt_text(kaputt, t.anzahl))
        stamm = os.path.splitext(os.path.basename(pfad))[0]
        dst = dst or _free_name(os.path.join(os.path.dirname(os.path.abspath(pfad)), _NAME.sub("", stamm) + ".trpf"))
        tmp, f = _temp_beside(dst); ok = False
        try:
            while True:
                b = t.read(4 << 20)
                if not b: break
                f.write(b); resources.progress(t.pos / t.laenge, "Teile zusammensetzen")
            ok = True
        finally: _finish_temp(tmp, f, dst, ok)
    return dst


def _kaputt_text(nummern: list, anzahl: int) -> str:
    if len(nummern) == 1: return f"Teil {nummern[0]} von {anzahl} ist beschädigt. Lade oder kopiere ihn noch einmal."
    return f"Von {anzahl} Teilen sind diese beschädigt: {', '.join(map(str, nummern))}. Lade oder kopiere sie noch einmal."
