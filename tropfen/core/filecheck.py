"""Krypto-Schicht (3.9.7): .trpf-Dateien prüfen und retten – ohne etwas zu verändern.

   pruefen(): Ist die Datei heil? Welcher Schlüsselbund passt? Jeder Block ist einzeln verschlüsselt und geprüft (Poly1305);
   darum lässt sich genau sagen, WO etwas kaputt ist (defekter USB-Stick, abgebrochener Download, gekürzte Datei).
   retten(): schreibt alles, was noch heil ist, in eine neue Datei. Fehlende Stellen werden mit Nullen gefüllt, damit der Rest
   an seinem Platz bleibt (Videos, Bilder, Texte lassen sich so oft noch öffnen). Bei Ordnern werden alle Dateien ausgepackt, die
   vollständig heil sind.
   reparieren(): Dateien mit Fehlerschutz (core/fehlerschutz.py) enthalten Zusatzdaten. Reichen sie, entsteht daraus wieder eine
   vollständig heile Datei – ganz ohne Schlüssel.

   Was nicht geht: ohne den richtigen Schlüsselbund lesen – und eine Datei retten, deren Kopf (die ersten rund 100 Byte: Nonces und
   Salt) beschädigt ist; ohne ihn entstehen andere Schlüssel. Das ist Absicht (sonst könnte es ein Angreifer auch)."""
import contextlib, hashlib, hmac, json, os, re, struct, tarfile, time, zlib
from collections import namedtuple

from tropfen import resources
from tropfen.core import angaben, fehlerschutz, filecrypt as F, merkzeichen
from tropfen.core.folder import FolderError, _frei, _name_fuer_hier, _teile
from tropfen.errors import CryptoError, DecodeError, Verfallen


_Meta = namedtuple("_Meta", "roh werte")


class _Datei:
    """Eine geöffnete .trpf-Datei mit passenden Schlüsseln; bloecke() überspringt kaputte Stellen."""

    def __init__(self, f, pfad: str, kopf, K):
        self.f, self.k, self.K = f, kopf, K
        self.gesamt = F.innen(f, pfad)
        self.hh = F._kopf_summe(kopf.head)
        self.mehr = 16 + (16 if kopf.stage == 3 else 0)            # Prüfsummen je Block (S2, S3)
        self.maxct = kopf.chunk + kopf.chunk // 100 + 1024 + 32
        self.ende = self.gesamt - (32 if kopf.stage == 3 else 0)   # hier endet eine vollständige Datei (dahinter der HMAC)
        self.gepackt = bool(kopf.flags & F.FLAG_ZLIB)
        self.geflickt = False                                      # eine Längenangabe war kaputt, der Block dahinter aber heil
        self.daten = None                                          # so viele Blöcke gehören zum Inhalt (None: Größe unbekannt); dahinter liegt nur Füllung
        self.letzter = False                                       # der zuletzt geöffnete Block trägt das Zeichen „letzter“

    def _satz(self, pos: int):
        """(Länge, Chiffrat, „danach kommt das Ende“) an dieser Stelle – oder None, wenn dort kein Block stehen kann."""
        self.f.seek(pos); lb = self.f.read(4)
        if len(lb) < 4: return None
        n = struct.unpack(">I", lb)[0]
        if not self.mehr <= n <= self.maxct or pos + 4 + n > self.gesamt: return None
        ct = self.f.read(n)
        return n, ct, self.f.read(4) == b"\0\0\0\0" and pos + 8 + n == self.ende

    def auf(self, i: int, ct: bytes, letzter: bool):
        """Block i öffnen (Klartext, noch gepackt) – None, wenn die Prüfsumme nicht stimmt."""
        for l in (letzter, not letzter):                           # abgeschnitten: der echte letzte Block fehlt, alle tragen „nicht letzter“
            try: p = F._open_block(self.K, self.k.n2, i, l, ct, self.hh)
            except CryptoError: continue
            self.letzter = l
            return p
        return None

    def abschluss(self, pos: int) -> str:
        """Hinter dem letzten Block (pos) stehen Länge 0 und bei S3 der HMAC. „“ = genau so; sonst, was damit nicht stimmt."""
        self.f.seek(pos); lb = self.f.read(4)
        soll = pos + 4 + (32 if self.k.stage == 3 else 0)
        if self.gesamt > soll and lb == b"\0\0\0\0": return "Hinter dem Ende stehen noch fremde Daten, der Inhalt ist heil."
        if self.gesamt < soll or lb != b"\0\0\0\0": return "Nur der Abschluss mit der Gesamt-Prüfsumme fehlt oder ist beschädigt, der Inhalt ist heil."
        return ""

    def _ohne_laenge(self, pos: int, i: int):
        """Nur das Längenfeld ist kaputt? Ungepackte Blöcke sind alle gleich lang (der letzte füllt den Rest; hinter ihm kann Füllung liegen)."""
        for n in {self.k.chunk + self.mehr, self.ende - 4 - (pos + 4), *([self.rest + self.mehr] if self.daten else [])}:
            if self.mehr <= n <= self.maxct and pos + 4 + n <= self.gesamt:
                self.f.seek(pos + 4); ct = self.f.read(n)
                p = self.auf(i, ct, pos + 8 + n == self.ende)
                if p is not None: self.geflickt = True; return n, p
        return None

    def _suchen(self, pos: int, i: int):
        """Nächsten heilen Block hinter pos finden: (Position, Nummer, Länge, Klartext) – oder None."""
        fest = 4 + self.k.chunk + self.mehr
        if not self.gepackt and i > 0:                             # feste Länge: einfach blockweise weitergehen
            j, q = i + 1, pos + fest
            while q + 4 < self.gesamt:
                s = self._satz(q); p = self.auf(j, s[1], s[2]) if s else None
                if p is None:
                    o = self._ohne_laenge(q, j)
                    if o: return q, j, o[0], o[1]
                else: return q, j, s[0], p
                j += 1; q += fest
        # sonst (gepackt, oder es fehlen/kommen Bytes dazu): nach etwas suchen, das wie ein Block aussieht, und es prüfen
        # (3.9.7) mit Vorausschau, damit sich Fundstellen überlappen dürfen: Endet der kaputte Block davor mit einer Null, begann der Treffer ein Byte
        # zu früh und verschluckte den echten Anfang – der nächste heile Block galt dann auch als verloren (1 von 256 Fällen)
        muster = re.compile(rb"(?=\x00[\x00-" + re.escape(bytes([min(255, (self.maxct >> 16) + 1)])) + rb"])", re.S)
        q, grenze = pos + 1, min(self.gesamt, pos + (96 << 20))
        while q < grenze:
            self.f.seek(q); d = self.f.read(min(8 << 20, grenze - q) + 1)
            if len(d) < 2: return None
            for m in muster.finditer(d):
                a = q + m.start()
                if a >= grenze: break
                s = self._satz(a)
                if s is None: continue
                self.f.seek(a + 4 + s[0]); nl = self.f.read(4)
                if not s[2] and (len(nl) < 4 or not self.mehr <= struct.unpack(">I", nl)[0] <= self.maxct): continue
                for j in range(i, i + 2 + (a - pos) // max(1, self.mehr + 1) if a - pos < 4096 else i + 12):
                    p = self.auf(j, s[1], s[2])
                    if p is not None: return a, j, s[0], p
            q += len(d) - 1
        return None

    def bloecke(self):
        """Alle Blöcke der Reihe nach: (Nummer, Klartext | None, Position dahinter). Klartext None = verloren.
           Am Ende (-1, Zustand, Position) mit Zustand „ende“ (vollständig) oder „abgeschnitten“."""
        pos, i, schluss = len(self.k.head), 0, False
        while True:
            self.f.seek(pos); lb = self.f.read(4)
            if schluss or lb == b"\0\0\0\0" and pos + 4 == self.ende: yield -1, "ende", pos; return
            if pos >= self.gesamt or len(lb) < 4: yield -1, "abgeschnitten", pos; return
            s = self._satz(pos)
            p = self.auf(i, s[1], s[2]) if s else None
            if p is None and not (self.gepackt or i == 0):
                o = self._ohne_laenge(pos, i)
                if o: s, p = (o[0], None, None), o[1]
            if p is not None:
                pos += 4 + s[0]; schluss = self.letzter             # dahinter kommt kein Block mehr, auch wenn dort noch etwas steht
                yield i, p, pos
                i += 1; continue
            if s:                                                  # Block kaputt, Länge stimmt: der nächste schließt direkt an
                self.f.seek(pos + 4 + s[0])
                if s[2] or self.f.read(4) == b"\0\0\0\0" and pos + 8 + s[0] == self.ende:
                    pos += 4 + s[0]; yield i, None, pos; i += 1; continue
                t = self._satz(pos + 4 + s[0])
                if t and self.auf(i + 1, t[1], t[2]) is not None:
                    pos += 4 + s[0]; yield i, None, pos; i += 1; continue
            nxt = self._suchen(pos, i)
            if nxt is None: yield i, None, self.gesamt; yield -1, "abgeschnitten", self.gesamt; return
            for j in range(i, nxt[1]): yield j, None, nxt[0]
            pos, i = nxt[0], nxt[1]

    def metadaten(self, meta: dict):
        """Merken, wo der Inhalt aufhört – bei Dateien mit verborgener Größe folgen darauf noch Blöcke ohne Bedeutung."""
        g = meta.get("size")
        if F.hat_fuellung(self.k, meta) and isinstance(g, int) and g >= 0:
            self.daten = -(-g // self.k.chunk); self.rest = g - (self.daten - 1) * self.k.chunk if g else 0

    def fuellung(self, i: int) -> bool: return self.daten is not None and i > self.daten

    def siegel(self, p) -> bool:
        """Ist dieser gerade geöffnete Block die Unterschrift am Ende (core/filecrypt.py)? Sie gehört nicht zum Inhalt."""
        return bool(p is not None and self.letzter and len(p) == F._SIEGEL_LEN and p.startswith(F.SIEGEL))

    def auspacken(self, p: bytes):
        """Klartext eines Datenblocks (bei gepackten Dateien entpackt) – None, wenn er sich nicht entpacken lässt."""
        if not self.gepackt: return p
        z = zlib.decompressobj()
        try: p = z.decompress(p, self.k.chunk + 1)
        except zlib.error: return None
        return None if z.unconsumed_tail or len(p) > self.k.chunk else p


def _passend(f, pfad: str, kopf, bunde, melden):
    """Den Schlüsselbund finden, mit dem sich die Datei öffnen lässt: (Name, _Datei, Metadaten (Bytes, gelesen)|None) oder None. Steht ein
       Merkzeichen darin (core/merkzeichen.py), ist es dieser; sonst rechnet Tropfen bei jedem zuerst nur die äußere Schicht nach."""
    t = treffer(kopf, bunde); bunde, d, erste, pos = [t] if t else bunde, _Datei(f, pfad, kopf, None), [], len(kopf.head)
    for i in (0, 1):
        s = d._satz(pos) if len(bunde) > 1 else None
        if s is None: break
        erste.append((i, s[1])); pos += 4 + s[0]
    for nr, (name, m1, m2, m3, extra) in enumerate(bunde):
        if melden: melden(nr, len(bunde), name)
        try:
            if erste and not F.aussen_passt(kopf, m3, extra, erste): continue
            K = F.schluessel(kopf, m1, m2, m3, extra)
        except (ValueError, CryptoError): continue
        d = _Datei(f, pfad, kopf, K)
        s = d._satz(len(kopf.head))
        p = d.auf(0, s[1], s[2]) if s else None
        if p is not None:
            try: meta = _Meta(p, json.loads(p.decode("utf-8")))
            except (ValueError, UnicodeDecodeError): continue       # Versionen 1/2: S2 passt, S1 nicht
            d.metadaten(meta.werte); return name, d, meta
        if s:                                                       # Metadaten kaputt? Dann muss wenigstens Block 1 passen
            t = d._satz(len(kopf.head) + 4 + s[0])
            if t and d.auf(1, t[1], t[2]) is not None: return name, d, None
    return None


def treffer(kopf, bunde: list):
    """Der Schlüsselbund, dessen Merkzeichen in dieser Datei steht, oder None"""
    return merkzeichen.treffer(bunde, merkzeichen.DATEI, kopf.n3, kopf.salt3) if kopf.stage == 3 else None


def oeffnen(pfad: str, bunde: list, tun) -> dict:
    """tun(Schlüsselbund) entschlüsselt die Datei: mit dem, dessen Merkzeichen darin steht, sonst mit dem ersten (gerade gewählten), und passt der nicht, mit dem
       richtigen unter allen anderen. Ergebnis von tun(), dazu „bund“: sein Name, wenn es nicht der erste war. Passt keiner, zählt die Meldung des ersten."""
    try:
        with F.lesen(pfad) as f: t = treffer(F.read_header(f), bunde)
    except (OSError, ValueError): t = None                        # tun() nennt gleich den Grund
    erster = t or bunde[0]
    try: return dict(tun(erster), bund=None if erster is bunde[0] else erster[0])
    except Verfallen: raise
    except DecodeError:
        name = welcher_bund(pfad, bunde[1:]) if t is None and len(bunde) > 1 else None      # mit Treffer ist die Datei beschädigt: Weitersuchen bringt nichts
        if name is None: raise
        return dict(tun(next(x for x in bunde[1:] if x[0] == name)), bund=name)


def welcher_bund(pfad: str, bunde):
    """Name des Schlüsselbunds, mit dem sich die Datei öffnen lässt – oder None."""
    with F.lesen(pfad) as f:
        fund = _passend(f, pfad, F.read_header(f), bunde, None)
    return fund[0] if fund else None


def pruefen(pfad: str, bunde, melden=None) -> dict:
    """Datei prüfen. bunde: [(Name, Master S1, S2, S3, Zusatz-Bytes|None), …]. melden(nr, anzahl, name): für die Anzeige.
       Rückgabe: zustand „ok“ | „reparierbar“ (der Fehlerschutz stellt alles wieder her) | „beschaedigt“ | „abgeschnitten“ |
       „schluessel“ (keiner passt) | „keine“ (keine Tropfen-Datei), bund, name, groesse, stufe, ordner, bloecke, kaputt [(erster, letzter)],
       verloren (Bytes), schutz (Stufe des Fehlerschutzes, 0 = ohne), repariert (so viele kaputte Teile stellt er wieder her),
       unterschrift ({pk, zeit, ok} – nur wenn alles heil ist, sonst None), angaben (Ablauf, einmal, Notiz), mehrere (Plätze für Schlüsselbunde, 0 = nur einer),
       sha256 (Prüfsumme des Originals – nur wenn sie in der Datei steht und stimmt)."""
    aus = dict(sha256="", angaben={}, mehrere=0, pfad=pfad, zustand="keine", bund=None, name=None, groesse=None, stufe=None, ordner=False, bloecke=0, kaputt=[], verloren=0,
               grund="", dateigroesse=os.path.getsize(pfad), schutz=0, repariert=0, teile=0, teile_fehlend=[], teile_kaputt=[], unterschrift=None)
    with contextlib.ExitStack() as offen:
        try:
            f = offen.enter_context(F.lesen(pfad, luecken=True)); t = F.teile_von(f)
            if t: aus.update(dateigroesse=t.laenge, teile=t.anzahl, teile_fehlend=t.fehlend, teile_kaputt=t.kaputte(False))
            aus.update(F.schutz_von(f)); kopf = F.read_header(f)
        except DecodeError as e:
            aus["grund"] = str(e)
            if aus["teile_fehlend"]: aus["zustand"], aus["grund"] = "abgeschnitten", _teile_grund(aus)      # der Anfang steckt in einem fehlenden Teil
            return aus
        aus.update(stufe=kopf.stage, version=kopf.ver, zustand="schluessel", mehrere=len(kopf.umschlaege))
        fund = _passend(f, pfad, kopf, bunde, melden)
        if fund is None:
            aus["grund"] = "Kein Schlüsselbund passt – oder der Anfang der Datei ist beschädigt."
            if aus["schutz"]:                                      # der Fehlerschutz lässt sich auch ohne Schlüssel ganz prüfen
                f.alles_pruefen(); aus.update(F.schutz_von(f))
            return aus
        name, d, meta = fund; meta_roh, meta = meta or (None, None)
        aus["bund"] = name
        resources.stage("pruefen|" + pfad, f"Datei prüfen: {os.path.basename(pfad)}", max(0.2, d.gesamt / 60e6 * (2 if kopf.stage == 3 else 1)))
        if meta: aus.update(name=str(meta.get("name") or ""), groesse=int(meta.get("size") or 0), ordner=meta.get("ordner") is True, meta=meta, angaben=angaben.aus_meta(meta))
        fertig, stand, letzte, summe, orig, siegel, leer_kaputt = 0, "ende", 0, hashlib.sha512(), hashlib.sha256(), None, False
        for i, p, pos in d.bloecke():
            if i < 0: stand = p; break
            letzte = i
            if i > 0 and d.siegel(p): siegel = p; continue
            if d.fuellung(i): leer_kaputt |= p is None; continue
            aus["bloecke"] = i
            if p is not None and i > 0:
                p = d.auspacken(p)
                if p is not None: fertig += len(p); summe.update(p); orig.update(p)
            if p is None:
                if aus["kaputt"] and aus["kaputt"][-1][1] == i - 1: aus["kaputt"][-1] = (aus["kaputt"][-1][0], i)
                else: aus["kaputt"].append((i, i))
            resources.progress(pos / max(1, d.gesamt), f"Datei prüfen: {F._size(pos)} von {F._size(d.gesamt)}", pos)
        aus["heil"] = fertig
        if aus["groesse"] is not None: aus["verloren"] = max(0, aus["groesse"] - fertig)
        elif aus["kaputt"]: aus["verloren"] = sum(b - a + 1 for a, b in aus["kaputt"] if a > 0) * kopf.chunk
        if stand == "abgeschnitten" or (aus["groesse"] is not None and not aus["kaputt"] and fertig < aus["groesse"]):
            aus["zustand"] = "abgeschnitten"; aus["grund"] = "Das Ende der Datei fehlt."
        elif aus["kaputt"]:
            aus["zustand"] = "beschaedigt"
            aus["grund"] = "Der Name und die Größe sind beschädigt, der Inhalt ist heil." if aus["kaputt"] == [(0, 0)] else "Ein Teil der Datei ist beschädigt."
        elif leer_kaputt: aus["zustand"], aus["grund"] = "beschaedigt", "Nur die Füllung zum Verbergen der Größe ist beschädigt, der Inhalt ist heil."
        elif d.geflickt:                                           # normales Entschlüsseln bräche hier ab – „Retten“ macht sie wieder heil
            aus["zustand"], aus["grund"] = "beschaedigt", "Nur eine Längenangabe ist beschädigt, der Inhalt ist heil."
        else:
            aus["zustand"], falsch = "ok", d.abschluss(pos)
            if falsch: aus["zustand"], aus["grund"] = "beschaedigt", falsch
            elif kopf.stage == 3 and not _hmac_stimmt(f, d, letzte):
                aus["zustand"], aus["grund"] = "beschaedigt", "Nur die Gesamt-Prüfsumme am Ende ist beschädigt, der Inhalt ist heil."
        aus.update(F.schutz_von(f))
        if meta and meta.get("unterschrift") == 1 and not aus["kaputt"] and aus["zustand"] == "ok":
            if siegel: aus["unterschrift"] = F.siegel_pruefen(d.K, siegel, meta_roh, summe)
            else: aus["zustand"], aus["grund"] = "beschaedigt", "Die Unterschrift am Ende fehlt, der Inhalt ist heil."
        soll = F.original_summe(meta or {})
        if aus["zustand"] == "ok" and soll:
            if orig.hexdigest() == soll: aus["sha256"] = soll
            else: aus["zustand"], aus["grund"] = "beschaedigt", "Die Prüfsumme des Originals stimmt nicht."
        if aus["zustand"] == "ok" and aus["repariert"]:
            aus["zustand"], aus["grund"] = "reparierbar", "Die Datei hat kaputte Stellen, aber der Fehlerschutz stellt alles wieder her."
        elif aus["zustand"] != "ok" and (aus["teile_fehlend"] or aus["teile_kaputt"]):
            aus["grund"] = _teile_grund(aus)
    return aus


def _teile_grund(aus: dict) -> str:
    weg = [f"{nr} fehlt" for nr in aus["teile_fehlend"][:8]] + [f"{nr} ist beschädigt" for nr in aus["teile_kaputt"][:8]]
    return f"Aufgeteilt in {aus['teile']} Teile: Teil " + ", Teil ".join(weg) + "."


def reparieren(pfad: str, ziel: str) -> dict:
    """Aus einer beschädigten Datei mit Fehlerschutz wieder eine heile machen (neue Datei, gleiche Stufe). Braucht keinen Schlüssel.
       Rückgabe: path, repariert. DecodeError, wenn die Datei keinen Fehlerschutz hat oder zu viel kaputt ist."""
    with F.lesen(pfad, luecken=True) as f:
        if not isinstance(f, fehlerschutz.Leser): raise DecodeError("Diese Datei hat keinen Fehlerschutz – hier hilft nur „Retten“.")
        resources.stage("reparieren", "Datei reparieren", max(0.2, f.laenge / 60e6))
        tmp, out = F._temp_beside(ziel); ok = False
        try:
            h = fehlerschutz.Schreiber(out, f.stufe)
            while True:
                b = f.read(1 << 20)
                if not b: break
                h.write(b)
                resources.progress(f.tell() / max(1, f.laenge), f"Datei reparieren: {F._size(f.tell())} von {F._size(f.laenge)}")
            h.fertig()
            if f.offen: raise DecodeError("Es ist mehr kaputt, als der Fehlerschutz ausgleichen kann. „Retten“ holt heraus, was noch heil ist.")
            ok = True
        finally:
            F._finish_temp(tmp, out, ziel, ok)
        return dict(path=ziel, repariert=f.kaputt, schutz=f.stufe)


def _hmac_stimmt(f, d: _Datei, letzter: int) -> bool:
    m = hmac.new(d.K.k_mac, F._CTX + b"/mac|" + d.k.head, hashlib.sha512)
    f.seek(len(d.k.head)); rest = d.ende - len(d.k.head)
    while rest > 0:
        b = f.read(min(1 << 20, rest))
        if not b: return False
        m.update(b); rest -= len(b)
    m.update(struct.pack(">Q", letzter + 1))
    return hmac.compare_digest(m.digest()[:32], f.read(32))


def _name_gerettet(ordner: str, name: str) -> str:
    stamm, ext = os.path.splitext(name)
    return _frei(os.path.join(ordner, f"{stamm} (gerettet){ext}"))


def retten(pfad: str, ordner: str, bund) -> dict:
    """Alles Heile retten. bund: (Name, Master S1, S2, S3, Zusatz|None) – der aus pruefen(). ordner: Ziel.
       Rückgabe: path, heil, verloren (Bytes), luecken [(von, bis)] und bei Ordnern dateien/fehlend."""
    with F.lesen(pfad, luecken=True) as f:
        kopf = F.read_header(f)
        fund = _passend(f, pfad, kopf, [bund], None)
        if fund is None: raise DecodeError("Dieser Schlüsselbund passt nicht zu der Datei – oder ihr Anfang ist beschädigt.")
        _n, d, meta = fund
        meta = meta.werte if meta else {}; hinweise = angaben.aus_meta(meta)
        angaben.pruefen(hinweise, kopf.n2, datei=True)
        name = "".join(c if c not in '<>:"/\\|?*\0' and ord(c) >= 32 else "_" for c in os.path.basename(str(meta.get("name") or "")))
        name = _name_fuer_hier(name).strip() or os.path.splitext(os.path.basename(pfad))[0] or "gerettet.bin"
        soll = int(meta["size"]) if str(meta.get("size", "")).isdigit() else None
        ordner_art = meta.get("ordner") is True
        ziel = _name_gerettet(ordner, name)
        resources.stage("retten", "Datei retten", max(0.2, d.gesamt / 60e6 * (2 if kopf.stage == 3 else 1)))
        tmp, out = F._temp_beside(ziel)
        ok, heil, luecken = False, 0, []
        try:
            for i, p, pos in d.bloecke():
                if i < 0: break
                if i == 0 or d.siegel(p) or d.fuellung(i): continue
                start = (i - 1) * kopf.chunk
                if p is not None: p = d.auspacken(p)
                if p is None:
                    bis = start + kopf.chunk if soll is None else min(soll, start + kopf.chunk)
                    if bis > start: luecken.append((start, bis))
                    continue
                out.seek(start); out.write(p); heil += len(p)      # Lücken dazwischen bleiben Nullen
                resources.progress(pos / max(1, d.gesamt), f"Datei retten: {F._size(pos)} von {F._size(d.gesamt)}")
            ist = out.seek(0, os.SEEK_END)
            if soll is not None and ist < soll:                    # Ende fehlt: auf die richtige Länge bringen
                if luecken and luecken[-1][1] >= ist: luecken[-1] = (luecken[-1][0], soll)
                else: luecken.append((ist, soll))
                out.truncate(soll)
            ok = heil > 0 or soll == 0
            if ok: ok = False; angaben.geoeffnet(hinweise, kopf.n2); ok = True
        finally:
            F._finish_temp(tmp, out, ziel, ok)
        if not ok: raise DecodeError("Es ist kein einziger heiler Block übrig – hier lässt sich nichts retten.")
    aus = dict(path=ziel, name=name, heil=heil, verloren=sum(b - a for a, b in luecken), luecken=luecken, ordner=ordner_art)
    if ordner_art: aus.update(_ordner_retten(ziel, _frei(os.path.join(ordner, (name[:-4] if name.lower().endswith(".tar") else name) + " (gerettet)")), luecken))
    return aus


def _ordner_retten(tar: str, ziel: str, luecken) -> dict:
    """Aus einem lückenhaften Ordner-Archiv jede Datei holen, die vollständig heil ist; das Archiv selbst wird danach entfernt."""
    da, fehlt = 0, []
    os.makedirs(ziel)
    try:
        with tarfile.open(tar, "r:", encoding="utf-8", errors="surrogateescape", ignore_zeros=True) as t:
            for m in t:
                try: teile = [_name_fuer_hier(x) for x in _teile(m)[1:]]
                except FolderError: continue
                if m.isdir(): os.makedirs(os.path.join(ziel, *teile), exist_ok=True); continue
                if not (m.isreg() and teile): continue
                if any(a < m.offset_data + m.size and b > m.offset_data for a, b in luecken): fehlt.append(m.name); continue
                p = os.path.join(ziel, *teile); os.makedirs(os.path.dirname(p), exist_ok=True); p = _frei(p)
                quelle = t.extractfile(m)
                with open(p, "xb") as aus:
                    while True:
                        b = quelle.read(1 << 20)
                        if not b: break
                        aus.write(b)
                try: os.utime(p, (time.time(), m.mtime))
                except (OSError, OverflowError, ValueError): pass
                da += 1
    except (tarfile.TarError, OSError) as e:
        if not da: return {"dateien": 0, "fehlend": fehlt, "path": tar, "hinweis": str(e)}      # dann bleibt das Archiv liegen
    os.remove(tar)
    return {"dateien": da, "fehlend": fehlt, "path": ziel}
