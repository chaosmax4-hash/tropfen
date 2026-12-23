"""Hilfen für die Laufwerk-Prüfungen (test_laufwerk_karte397, test_laufwerk_stoerung397): eine nachgemachte Platte mit Schreibpuffer, Stromausfall,
   defekten Stellen und Aussetzern – und die Buchführung darüber, was danach auf dem Laufwerk stehen darf."""
import errno, os, random, sys, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tropfen.core.keys import parse_extra
from tropfen.laufwerk import kopf as K, traeger as T
KDF = {"a2": [1, 8, 1], "sc": [16, 8, 1]}
BUND = {"s1_master": "Ox4#Pk9!Lm", "s2_master": "Qz7$Wr2@Vn", "s3_master": "Yt5%Hb8&Jc", "extra": parse_extra("Zusatz-Gf3?Kd6")}
K.slot_pruefen = lambda s: ""                                 # winzige Schlüsselableitung: hier geht es um die Umwandlung, nicht um Passwörter
KiB, MiB, B = 1 << 10, 1 << 20, 4096
K.CHUNK, K.MIN_DATA = 64 * KiB, 1 * MiB                       # kleine Stücke: viele Übergänge in kurzer Zeit


class Strom(Exception): pass


class Platte(T.Traeger):
    """Platte mit flüchtigem Schreibpuffer. aus(): Strom weg – von allem seit dem letzten flush kommt je 4-KiB-Block an oder nicht (oder er ist danach
       unlesbar: der Strom fiel mitten im Schreiben dieses Blocks aus).
       defekt: Blöcke, die sich nicht lesen lassen (bis Neues darin wirklich angekommen ist). streik(ab, lang): Nach ab weiteren Zugriffen nimmt sie lang
       Zugriffe (Schreiben, flush) nicht an; von einem abgelehnten Schreiben kommt trotzdem ein Teil an.
       luegt: Bereiche [(von, bis)], für die flush „gesichert“ meldet, obwohl es bei einem Stromausfall doch noch weg sein kann."""
    def __init__(self, size, bs, daten):
        self.size, self.bs, self.name = size, bs, "Test"; self.fest, self.puffer, self.bis, self.schreibt = bytearray(daten).ljust(size, b"\0"), {}, None, 0
        self.lock, self.defekt, self.warten, self.nein, self.rnd = threading.Lock(), set(), 0, 0, random.Random(len(daten)); self.luegt, self.davor = (), {}
    def _read(self, off, n):
        with self.lock:
            a, e = off // B, -(-(off + n) // B)
            if self.defekt and any(i in self.defekt and i not in self.puffer for i in range(a, e)): raise OSError(errno.EIO, "unlesbar")
            return b"".join(self.puffer.get(i) or bytes(self.fest[i * B:(i + 1) * B]) for i in range(a, e))[off - a * B:][:n]
    def streik(self, ab, lang): self.warten, self.nein = ab, lang
    def _streikt(self):
        if self.warten: self.warten -= 1; return False
        if self.nein: self.nein -= 1; return True
        return False
    def _write(self, off, data):
        with self.lock:
            if self.bis is not None:
                self.bis -= 1
                if self.bis < 0: raise Strom()
            nein = self._streikt(); self.schreibt += len(data); mv, p = memoryview(data), 0
            while p < len(data):
                i, a = divmod(off + p, B); k = min(B - a, len(data) - p)
                if not nein or self.rnd.random() < 0.5:
                    b = bytearray(self.puffer.get(i) or self.fest[i * B:(i + 1) * B]); b[a:a + k] = mv[p:p + k]; self.puffer[i] = bytes(b)
                p += k
            if nein: raise OSError(errno.EIO, "nimmt nichts an")
    def flush(self):
        with self.lock:
            if self.bis is not None and self.bis < 0: raise Strom()
            if self._streikt(): raise OSError(errno.EIO, "nimmt nichts an")
            for i, b in self.puffer.items():
                if any(v <= i * B < e for v, e in self.luegt): self.davor[i] = bytes(self.fest[i * B:(i + 1) * B])
                self.fest[i * B:(i + 1) * B] = b; self.defekt.discard(i)
            self.puffer = {}
    def aus(self, rnd, kaputt=0.0, weg=0.0):
        """kaputt: Anteil der gerade geschriebenen Blöcke, die danach unlesbar sind. weg: Anteil dessen, was trotz flush verloren ist (luegt)."""
        for i, b in self.puffer.items():
            if rnd.random() < 0.5: self.fest[i * B:(i + 1) * B] = b; self.defekt.discard(i)
            elif rnd.random() < kaputt: self.defekt.add(i)
        for i, b in self.davor.items():
            if rnd.random() < weg: self.fest[i * B:(i + 1) * B] = b
        self.puffer, self.davor, self.bis, self.warten, self.nein = {}, {}, None, 0, 0


def karte_wuerfeln(rnd, n, p=0):
    """Mal fast leer, mal fast voll, in Läufen (wie ein echtes Dateisystem); Anfang und Ende sind immer belegt."""
    p, k, wert = p or rnd.choice((0.03, 0.2, 0.5, 0.95)), bytearray(), 1
    while len(k) < n: k += bytes([wert]) * rnd.randrange(1, 12); wert = 1 if rnd.random() < p else 0
    k = k[:n]; k[0] = k[-1] = 1
    return k


def bloecke(lw, anzahl):
    """Jeder 4-KiB-Block der Laufwerksdaten, None = Lesefehler"""
    je, pad = B // lw.bs, lw.lay["pad"]
    try: d = lw.lesen(pad, anzahl * je); return [d[i * B:(i + 1) * B] for i in range(anzahl)]
    except OSError: pass
    aus = []
    for i in range(anzahl):
        try: aus.append(lw.lesen(pad + i * je, je))
        except OSError: aus.append(None)
    return aus


def unbekannt(lw):
    """Blöcke, von denen niemand mehr weiß, was dort steht (volume.py, UNBEKANNT)"""
    return {i for a, k, was in lw.kopf.get("stellen") or () if was == 3 for i in range(a * lw.bs // B, -(-(a + k) * lw.bs // B))}


class Soll:
    """Was in jedem 4-KiB-Block der Laufwerksdaten stehen darf: None = egal (leer), sonst die Menge erlaubter Inhalte.
       jetzt: solange das Laufwerk läuft; fest: nach einem Stromausfall in diesem Augenblick."""
    def __init__(self, daten, karte, je):
        self.jetzt = [(frozenset([daten[i * B:(i + 1) * B]]) if karte[i * B // je] else None) for i in range(len(daten) // B)]; self.fest, self.lose = list(self.jetzt), {}
    def _merken(self, i, b):
        if self.fest[i] is None: self.lose.setdefault(i, set()).add(b)      # nie gesichert, vorher leer: darf nach einem Stromausfall fehlen …
        else: self.fest[i] |= {b}
    def schreiben(self, i, b): self._merken(i, b); self.jetzt[i] = frozenset([b])
    def abgelehnt(self, i, b):                                # alter oder neuer Inhalt
        self._merken(i, b)
        if self.jetzt[i] is not None: self.jetzt[i] |= {b}
    def gesichert(self): self.fest = list(self.jetzt); self.lose = {i: l for i, l in self.lose.items() if self.jetzt[i] is None}
    def abgestuerzt(self): self.jetzt = list(self.fest)
    def belegt(self, je, n): return bytes(any(self.jetzt[i] is not None or i in self.lose for i in range(p * je // B, min(len(self.jetzt), (p + 1) * je // B))) for p in range(n))
    def passt(self, lw, streng=False):
        """Solange die Platte nichts annimmt, darf auch das wartende Stück einen Fehler melden (streng: nur wirklich defekte Stellen und solche, deren Journal
           verloren ging)."""
        h, zone = lw._haengt, unbekannt(lw)
        if not streng:
            for a, k in ([(h["start"], h["anzahl"])] if h else []) + (lw.kopf.get("nachtrag") or {"wo": []})["wo"]: zone.update(range(a * lw.bs // B, -(-(a + k) * lw.bs // B)))
        return all((i in lw.t.defekt or i in zone) if b is None else w is None or b in w for i, (w, b) in enumerate(zip(self.jetzt, bloecke(lw, len(self.jetzt)))))
    def lesen_festlegen(self, lw):
        """Nach dem Absturz: Was jetzt dasteht, gilt ab hier – auch, was nie gesichert war, aber angekommen ist (Windows hat es dann
           vielleicht schon wieder gelesen und verlässt sich darauf)."""
        for i, b in enumerate(bloecke(lw, len(self.jetzt))):
            if b is not None and (self.jetzt[i] is not None or b in self.lose.get(i, ())): self.jetzt[i] = self.fest[i] = frozenset([b])
        self.lose = {}
