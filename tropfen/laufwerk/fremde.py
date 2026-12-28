"""(3.9.7) NTFS und ext2/3/4 LESEN, ohne sie einzuhängen – für inhalt.py (Laufwerke ansehen und Dateien herausholen, überall).

Geschrieben wird hier nie: Beide Dateisysteme führen Buch über jede Änderung (NTFS im $LogFile, ext im Journal). Wer daran vorbei schreibt, macht sie
leicht kaputt. Zum Hineinlegen das Laufwerk unter Windows oder Linux einbinden.

NTFS     Ordner sind B-Bäume ($INDEX_ROOT und $INDEX_ALLOCATION, Name „$I30“); gelesen werden alle benutzten Blöcke. Dateien: klein im MFT-Eintrag selbst,
         groß in Läufen (ntfs.py), auch mit Löchern, über mehrere Einträge verteilt und mit der alten Windows-Komprimierung (LZNT1).
         Nicht: von Windows verschlüsselte Dateien (EFS) und mit „compact /exe“ gepackte (WOF) – das sagt Tropfen dann.
ext2/3/4 Superblock, Gruppen, Inodes, Extents oder indirekte Blöcke. Steht noch etwas im Journal, fehlen vielleicht die neuesten Änderungen – auch das
         wird gesagt.

Alles aus dem Laufwerk gilt als fremde Eingabe: Jede Zahl wird geprüft, bevor damit gerechnet wird."""
import struct

from tropfen.laufwerk import ntfs as N
from tropfen.laufwerk.inhalt import BLOCK, KAPUTT, ORDNER_MAX, SYSTEMORDNER, Dateisystem, Eintrag, InhaltFehler

UNSAUBER = "Dieses Laufwerk wurde nicht sauber getrennt. Die neuesten Änderungen fehlen hier vielleicht."


def lznt1(b: bytes, n: int) -> bytes:
    """Alte NTFS-Komprimierung ([MS-XCA] 2.5): Stücke zu 4096 Byte, jedes mit 2 Byte Kopf; höchstens n Byte"""
    aus, i, ende = bytearray(), 0, len(b)
    while i + 2 <= ende and len(aus) < n:
        h = b[i] | b[i + 1] << 8; i += 2
        if not h: break
        e, start = i + (h & 0xFFF) + 1, len(aus)
        if e > ende: raise InhaltFehler(KAPUTT)
        if not h & 0x8000: aus += b[i:e]; i = e
        while i < e:
            f = b[i]; i += 1
            for bit in range(8):
                if i >= e: break
                if not f >> bit & 1: aus.append(b[i]); i += 1; continue
                if i + 2 > e: raise InhaltFehler(KAPUTT)
                t = b[i] | b[i + 1] << 8; i += 2; da = len(aus) - start; k, d = 12, da - 1      # je weiter im Stück, desto mehr Bit für den Abstand
                while d >= 16: d >>= 1; k -= 1
                laenge, weit = (t & (1 << k) - 1) + 3, (t >> k) + 1
                if weit > da or da + laenge > 4096: raise InhaltFehler(KAPUTT)
                if weit >= laenge: a = len(aus) - weit; aus += aus[a:a + laenge]
                else:
                    for _ in range(laenge): aus.append(aus[-weit])
        fehlt = 4096 - (len(aus) - start)
        if fehlt < 0: raise InhaltFehler(KAPUTT)
        if len(aus) < n: aus += bytes(fehlt)
    return bytes(aus[:n]).ljust(n, b"\0")


class _Strom:
    """Inhalt eines NTFS-Attributs: klein im Eintrag oder in Läufen"""

    def __init__(self, fs, teile: list):
        a = teile[0]; self.fs, self.klein, self.laeufe, self.einheit = fs, None, [], 0
        if not a[8]: self.klein = N._inhalt(a); self.groesse = self.gueltig = len(self.klein); return
        art, stelle = struct.unpack_from("<H", a, 12)[0], 0
        self.groesse, self.gueltig = struct.unpack_from("<QQ", a, 0x30)
        for t in teile:
            erster, letzter, ab = struct.unpack_from("<QQH", t, 0x10)
            if not t[8] or erster != stelle: raise InhaltFehler(KAPUTT)
            neu = N._laeufe(t, ab)
            if any(l >= 0 and l + n > fs.n.anzahl or l < -1 for l, n in neu): raise InhaltFehler(KAPUTT)
            self.laeufe += neu; stelle += sum(n for _l, n in neu)
            if stelle != letzter + 1: raise InhaltFehler(KAPUTT)
        if art & 0x4000: raise InhaltFehler("Diese Datei hat Windows selbst verschlüsselt (EFS). Öffnen kann sie nur das Windows-Konto, dem sie gehört.")
        if art & 0xFF:
            if not 1 <= a[0x22] <= 6: raise InhaltFehler(KAPUTT)
            self.einheit = fs.n.cluster << a[0x22]
        if self.gueltig > self.groesse or self.groesse > max(stelle, 1) * fs.n.cluster: raise InhaltFehler(KAPUTT)

    def _roh(self, ab: int, n: int) -> bytes:
        aus, c = [], self.fs.n.cluster
        for lcn, k in self.laeufe:
            m = k * c
            if ab >= m: ab -= m; continue
            j = min(m - ab, n); aus.append(bytes(j) if lcn < 0 else self.fs.p.roh(lcn * c + ab, j)); n -= j; ab = 0
            if not n: break
        if n: raise InhaltFehler(KAPUTT)
        return b"".join(aus)

    def _gepackt(self, nr: int) -> bytes:
        """Eine Komprimier-Einheit: Belegt ihr Inhalt weniger Cluster, als sie groß ist, dann ist er gepackt; der Rest ist ein Loch"""
        c, e = self.fs.n.cluster, self.einheit; von, bis, da, p = nr * e // c, (nr + 1) * e // c, 0, 0
        for lcn, k in self.laeufe:
            if lcn >= 0: da += max(0, min(p + k, bis) - max(p, von))
            p += k
        if p < bis: bis = max(p, von)                                   # letzte, angefangene Einheit
        if not da: return bytes(e)
        b = self._roh(von * c, da * c)
        return b if da * c == e else lznt1(b, e)

    def lesen(self, ab: int, n: int) -> bytes:
        n = min(n, self.groesse - ab)
        if n <= 0: return b""
        if self.klein is not None: return self.klein[ab:ab + n]
        voll = max(0, min(n, self.gueltig - ab))
        if self.einheit:
            a, z = ab // self.einheit, (ab + voll - 1) // self.einheit + 1 if voll else ab // self.einheit
            b = b"".join(self._gepackt(i) for i in range(a, z))[ab - a * self.einheit:][:voll]
        else: b = self._roh(ab, voll) if voll else b""
        return b + bytes(n - voll)


class Ntfs(Dateisystem):
    art = "NTFS"

    def __init__(self, p):
        super().__init__(p)
        try:
            self.n = N.Ntfs(p, p.groesse); self.wurzel.nr = 5
            v = self._teile(3).get((0x60, "")); self.name = N._inhalt(v[0]).decode("utf-16-le", "replace") if v and not v[0][8] else ""
            if self.n.fehlerhaft() or not self.n.protokoll_sauber(): self.warnung = UNSAUBER
        except (N.Unklar, struct.error, IndexError) as ex: raise InhaltFehler(KAPUTT) from ex

    def _teile(self, nr: int) -> dict:
        """(Art, Name) → Bytes aller Teile dieses Attributs, auch aus weiteren MFT-Einträgen, der Reihe nach"""
        def alle(e): return [(art, bytes(a[(o := struct.unpack_from("<H", a, 10)[0]):o + 2 * n]).decode("utf-16-le", "replace") if n else "", a) for art, n, _x, a in N._attribute(e)]
        roh = alle(self.n.eintrag(nr)); liste = [a for art, _n, a in roh if art == N.LISTE]
        if liste:
            s = _Strom(self, liste); b, p, mehr = s.lesen(0, min(s.groesse, 1 << 20)), 0, set()
            while p + 26 <= len(b):
                l = struct.unpack_from("<H", b, p + 4)[0]; mehr.add(struct.unpack_from("<Q", b, p + 16)[0] & 0xFFFFFFFFFFFF)
                if l < 26: raise N.Unklar("Liste")
                p += l
            for x in sorted(mehr - {nr}): roh += [t for t in alle(self.n.eintrag(x)) if t[0] != N.LISTE]
        aus = {}
        for art, name, a in roh: aus.setdefault((art, name), []).append(a)
        for l in aus.values(): l.sort(key=lambda a: struct.unpack_from("<Q", a, 0x10)[0] if a[8] else 0)
        return aus

    def _lesen_ordner(self, o):
        try: return self._ordner(o)
        except (N.Unklar, struct.error, IndexError) as ex: raise InhaltFehler(KAPUTT) from ex

    def _ordner(self, o) -> list:
        t = self._teile(o.nr); w = t.get((0x90, "$I30")); aus = {}
        if not w: raise InhaltFehler(KAPUTT)
        c = N._inhalt(w[0]); block = struct.unpack_from("<I", c, 8)[0]; ab, bis = struct.unpack_from("<II", c, 16); bereiche = [c[16 + ab:16 + bis]]
        if (0xA0, "$I30") in t:
            s, k = _Strom(self, t[(0xA0, "$I30")]), _Strom(self, t[(0xB0, "$I30")])
            if block not in (512, 1024, 2048, 4096, 8192, 16384, 32768, 65536) or s.groesse > ORDNER_MAX: raise InhaltFehler(KAPUTT)
            bits, roh = k.lesen(0, min(k.groesse, 1 << 20)), s.lesen(0, s.groesse)
            for i in range(len(roh) // block):
                if i >> 3 < len(bits) and bits[i >> 3] >> (i & 7) & 1:
                    b = roh[i * block:(i + 1) * block]
                    if b[:4] != b"INDX": self.kaputt += 1; continue
                    b = N._entpacken(bytearray(b)); ab, bis = struct.unpack_from("<II", b, 24); bereiche.append(bytes(b[24 + ab:24 + bis]))
        for b in bereiche:
            p = 0
            while p + 16 <= len(b):
                ref, laenge, n, art = struct.unpack_from("<QHHH", b, p)
                if art & 2 or laenge < 16: break
                e = self._eintrag(o, ref & 0xFFFFFFFFFFFF, b[p + 16:p + 16 + n]) if n >= 68 else None
                if e: aus[(e.nr, e.name)] = e
                p += laenge
        return list(aus.values())

    def _eintrag(self, o, nr: int, f: bytes):
        zeit, groesse, art, tag, n, raum = *struct.unpack_from("<Q", f, 16), *struct.unpack_from("<QIIBB", f, 48)
        name = f[66:66 + 2 * n].decode("utf-16-le", "surrogatepass")
        if raum == 2 or nr < 16 or len(f) < 66 + 2 * n: return None     # kurzer DOS-Name; Verwaltungsdateien von NTFS
        e = Eintrag(name, bool(art & 0x10000000), groesse, max(0.0, zeit / 1e7 - 11644473600), nr, attribute=art, eltern=o)
        e.verborgen = art & 6 == 6 or name.lower() in SYSTEMORDNER
        if art & 0x400:
            if tag == 0x80000017: e.verweis = "Diese Datei hat Windows zusammengepresst (compact). Das kann nur Windows selbst öffnen."
            elif tag in (0xA0000003, 0xA000000C): e.verweis = "Verknüpfung auf einen anderen Ort"
            elif tag & 0xFFFF0FFF == 0x9000001A: e.verweis = "Diese Datei liegt nur in der Cloud (OneDrive)."
        return e

    def strom(self, e, ab=0, laenge=None):
        if isinstance(e.verweis, str): raise InhaltFehler(e.verweis)
        try:
            t = self._teile(e.nr).get((N.DATEN, "")); s = _Strom(self, t) if t else None; e.groesse = s.groesse if s else 0
            ende = e.groesse if laenge is None else min(e.groesse, ab + laenge)
            while ab < ende: b = s.lesen(ab, min(BLOCK, ende - ab)); yield b; ab += len(b)
        except (N.Unklar, struct.error, IndexError) as ex: raise InhaltFehler(KAPUTT) from ex

    @property
    def frei(self):
        try:
            s = _Strom(self, self._teile(6)[(N.DATEN, "")]); belegt = sum(bin(int.from_bytes(s.lesen(i, 1 << 20), "little")).count("1") for i in range(0, s.groesse, 1 << 20))
            return max(0, s.groesse * 8 - belegt) * self.n.cluster
        except (N.Unklar, KeyError, struct.error): return 0


class Ext(Dateisystem):
    art, gross_klein = "ext4", True

    def __init__(self, p):
        super().__init__(p); s = p.lesen(1024, 1024)
        (inodes, bloecke), (erster, gr), je_bl, je_in = struct.unpack_from("<II", s, 0), struct.unpack_from("<II", s, 20), *struct.unpack_from("<I", s, 32), *struct.unpack_from("<I", s, 40)
        kann, self.rand = struct.unpack_from("<II", s, 96); gross = struct.unpack_from("<I", s, 76)[0]
        if s[56:58] != b"\x53\xef" or gr > 6 or not je_bl or not je_in or not inodes: raise InhaltFehler(KAPUTT)
        self.b = 1024 << gr; self.je_in, self.inodes, self.bloecke = je_in, inodes, bloecke | (struct.unpack_from("<I", s, 336)[0] << 32 if kann & 0x80 else 0)
        self.in_gr = struct.unpack_from("<H", s, 88)[0] if gross else 128; self.gd = struct.unpack_from("<H", s, 254)[0] if kann & 0x80 else 32
        if self.in_gr < 128 or self.in_gr & self.in_gr - 1 or self.in_gr > self.b or self.gd < 32 or self.bloecke * self.b > p.groesse or erster > 1: raise InhaltFehler(KAPUTT)
        if kann & ~(0x2 | 0x4 | 0x40 | 0x80 | 0x100 | 0x200 | 0x400 | 0x2000 | 0x4000 | 0x8000 | 0x10000 | 0x20000 | 0x1):
            raise InhaltFehler("Dieses ext4 benutzt etwas, das Tropfen noch nicht kennt. Bitte unter Linux einbinden.")
        self.gd_ab, self.name, self.wurzel.nr = (erster + 1) * self.b, s[120:136].split(b"\0")[0].decode("utf-8", "replace"), 2
        self.art = "ext4" if kann & 0x40 else "ext3" if struct.unpack_from("<I", s, 92)[0] & 4 else "ext2"
        self._freie = struct.unpack_from("<I", s, 12)[0] | (struct.unpack_from("<I", s, 344)[0] << 32 if kann & 0x80 else 0)
        if kann & 4: self.warnung = UNSAUBER

    @property
    def frei(self): return self._freie * self.b

    def _block(self, nr: int, n: int = 1) -> bytes:
        if not 0 < nr or nr + n > self.bloecke: raise InhaltFehler(KAPUTT)
        return self.p.lesen(nr * self.b, n * self.b)

    def _inode(self, nr: int) -> bytes:
        if not 0 < nr <= self.inodes: raise InhaltFehler(KAPUTT)
        g, i = divmod(nr - 1, self.je_in); d = self.p.lesen(self.gd_ab + g * self.gd, self.gd)
        t = struct.unpack_from("<I", d, 8)[0] | (struct.unpack_from("<I", d, 40)[0] << 32 if self.gd >= 64 else 0)
        return self.p.lesen(t * self.b + i * self.in_gr, self.in_gr)

    def _groesse(self, i: bytes) -> int:
        """Länge der Datei – höchstens so viel, wie sich mit ihrer Art von Zeigern überhaupt ansprechen lässt"""
        n, je = struct.unpack_from("<I", i, 4)[0] | struct.unpack_from("<I", i, 108)[0] << 32, self.b // 4
        return min(n, self.b * (1 << 32 if struct.unpack_from("<I", i, 32)[0] & 0x80000 else 12 + je + je ** 2 + je ** 3))

    def _stuecke(self, i: bytes, n: int) -> list:
        """[(erster Block der Datei, Anzahl, Block auf dem Laufwerk oder 0 = Nullen), …] für die ersten n Blöcke"""
        aus = []
        if struct.unpack_from("<I", i, 32)[0] & 0x80000:                # Extents
            def gehen(b, tiefe):
                magie, zahl, _max, t = struct.unpack_from("<HHHH", b)
                if magie != 0xF30A or t != tiefe or 12 + 12 * zahl > len(b): raise InhaltFehler(KAPUTT)
                for k in range(zahl):
                    if t: _e, tief, hoch = struct.unpack_from("<IIH", b, 12 + 12 * k); gehen(self._block(tief | hoch << 32), t - 1)
                    else:
                        e, m, hoch, tief = struct.unpack_from("<IHHI", b, 12 + 12 * k)
                        aus.append((e, m - 32768 if m > 32768 else m, 0 if m > 32768 else tief | hoch << 32))
            tiefe = struct.unpack_from("<H", i, 46)[0]
            if tiefe > 5: raise InhaltFehler(KAPUTT)
            gehen(i[40:100], tiefe)
            return sorted(aus)
        je = self.b // 4; zeiger = struct.unpack_from("<15I", i, 40); fertig = 0

        def tief(nr, stufe):                                            # stufe 0: Daten, 1–3: Blöcke voller Zeiger
            nonlocal fertig
            if fertig >= n: return
            if not nr: fertig += je ** stufe; return                    # Loch
            if not stufe:
                if aus and aus[-1][0] + aus[-1][1] == fertig and aus[-1][2] + aus[-1][1] == nr: aus[-1] = (aus[-1][0], aus[-1][1] + 1, aus[-1][2])
                else: aus.append((fertig, 1, nr))
                fertig += 1; return
            for x in struct.unpack(f"<{je}I", self._block(nr)): tief(x, stufe - 1)
        for k, z in enumerate(zeiger): tief(z, max(0, k - 11))
        return aus

    def _klein(self, i: bytes) -> tuple:
        """„inline_data“: Ganz kleine Dateien und Ordner stehen im Inode selbst – 60 Byte vorn, der Rest im Zusatz-Attribut „system.data“ dahinter"""
        a = 128 + (struct.unpack_from("<H", i, 128)[0] if len(i) > 128 else 0); p = a + 4
        if a + 4 <= len(i) and i[a:a + 4] == b"\0\0\x02\xea":
            while p + 16 <= len(i) and any(i[p:p + 4]):
                nl, index, wo, _inum, n = struct.unpack_from("<BBHII", i, p)
                if index == 7 and i[p + 16:p + 16 + nl] == b"data": return i[40:100], i[a + 4 + wo:a + 4 + wo + n]
                p += 16 + (nl + 3 & ~3)
        return i[40:100], b""

    def _strom(self, i: bytes, ab: int, ende: int):
        b = self.b; art = struct.unpack_from("<I", i, 32)[0]
        if art & 0x800: raise InhaltFehler("Diese Datei hat Linux selbst verschlüsselt (fscrypt).")
        if art & 0x10000000:
            x = b"".join(self._klein(i))
            if ende > len(x): raise InhaltFehler(KAPUTT)
            yield x[ab:ende]; return
        for e, n, wo in self._stuecke(i, -(-ende // b)) + [(-(-ende // b), 0, 0)]:
            if ab >= ende: return
            while ab < min(e * b, ende): m = min(BLOCK, min(e * b, ende) - ab); yield bytes(m); ab += m      # Loch davor
            bis = min((e + n) * b, ende)
            if wo and (wo < 1 or wo + n > self.bloecke): raise InhaltFehler(KAPUTT)
            while ab < bis:
                m = min(BLOCK, bis - ab); yield self.p.roh((wo - e) * b + ab, m) if wo else bytes(m); ab += m

    def _lesen_ordner(self, o):
        try: return self._ordner(o)
        except struct.error as ex: raise InhaltFehler(KAPUTT) from ex

    def _ordner(self, o) -> list:
        i = self._inode(o.nr); n = self._groesse(i); aus = []
        if i[1] & 0xF0 != 0x40 or n > ORDNER_MAX: raise InhaltFehler(KAPUTT)
        klein = struct.unpack_from("<I", i, 32)[0] & 0x10000000; teile = self._klein(i) if klein else (b"".join(self._strom(i, 0, n)),)
        b, p = teile[0], 4 if klein else 0                              # im Inode stehen vorn 4 Byte: der Ordner darüber
        if len(teile) > 1: b = b[4:] + teile[1]; p = 0
        while p + 8 <= len(b):
            nr, laenge, nl, _art = struct.unpack_from("<IHBB", b, p)
            if laenge < 8 or laenge & 3 or nl + 8 > laenge: raise InhaltFehler(KAPUTT)
            roh = b[p + 8:p + 8 + nl]; p += laenge
            if not nr or roh in (b".", b"..", b""): continue
            x = self._inode(nr); mode = struct.unpack_from("<H", x)[0] & 0xF000; name = roh.decode("utf-8", "replace")
            e = Eintrag(name, mode == 0x4000, 0 if mode == 0x4000 else self._groesse(x), float(struct.unpack_from("<I", x, 16)[0]), nr, eltern=o)
            e.verborgen = name.lower() in SYSTEMORDNER
            if mode == 0xA000: e.verweis = "Verknüpfung auf einen anderen Ort"
            elif mode not in (0x4000, 0x8000): e.verweis = "keine gewöhnliche Datei"
            aus.append(e)
        return aus

    def strom(self, e, ab=0, laenge=None):
        if isinstance(e.verweis, str): raise InhaltFehler(e.verweis)
        try: i = self._inode(e.nr); n = self._groesse(i); yield from self._strom(i, ab, n if laenge is None else min(n, ab + laenge))
        except struct.error as ex: raise InhaltFehler(KAPUTT) from ex
