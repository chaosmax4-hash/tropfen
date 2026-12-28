"""(3.9.7) Eine abgebrochene Verschlüsselung fortsetzen, statt von vorn zu beginnen (Grok 32).

Solange Tropfen eine große Datei verschlüsselt, steht das Ergebnis unter „Ziel.trpf.unfertig“. Bricht man ab, stürzt der PC ab oder ist die Platte voll, bleibt es
liegen – darin ist nur Geheimtext. Verschlüsselt man dieselbe Datei noch einmal an denselben Ort, macht Tropfen dort weiter.

Die wichtigste Regel: Mit denselben Schlüsseln und derselben Blocknummer darf nie etwas anderes verschlüsselt werden als beim ersten Mal, sonst verriete der
Vergleich etwas über den Inhalt. Weiter geht es darum nur, wenn feststeht, dass das Original noch genau dasselbe ist:
  • Bis 2 GB steht der SHA-256 des ganzen Originals in den Angaben (Block 0).
  • Darüber führt Tropfen eine Liste („Ziel.trpf.unfertig.liste“): Bevor es 256 Blöcke verschlüsselt, liest es sie einmal und trägt die Prüfsumme des Originals
    bis zu ihrem Ende ein – mit einem Schlüssel aus S3, von außen sagt sie nichts. So fällt auch auf, was Größe und Zeit nicht verraten (Programme für
    Container lassen die Zeit absichtlich stehen).
Dann kommt beim zweiten Mal Byte für Byte dasselbe heraus. Was schon dasteht, wird trotzdem geprüft, Block für Block (mit der Prüfsumme der S3-Schicht oder des
Fehlerschutzes): Ab der ersten kaputten Stelle – nach einem Stromausfall stehen am Ende oft Nullen – schreibt Tropfen neu. Zur Probe verschlüsselt es den letzten
heilen Block noch einmal; er muss genau so herauskommen, wie er dasteht (eine andere zlib könnte anders packen).
Passt etwas nicht – anderer Schlüsselbund, andere Angaben, anderer Fehlerschutz –, beginnt Tropfen von vorn, mit neuen Zufallswerten. Ebenso, wenn hinter den
Daten schon eine Unterschrift stehen könnte: In ihr steckt die Uhrzeit.

Nicht fortsetzen lassen sich: aufgeteilte Dateien, Ordner (sie entstehen als Datenstrom), Dateien für mehrere Schlüsselbunde (wer in den Umschlägen steht, lässt
sich nicht nachsehen) und das Entschlüsseln – dabei läge Klartext herum."""
import contextlib, hashlib, hmac, json, os, struct, zlib

from tropfen import resources
from tropfen.core import fehlerschutz as FS, filecrypt as F
from tropfen.core.backends import _xdec, aes256_ctr
from tropfen.core.primitives import hkdf_sha512
from tropfen.data.fileio import allein
from tropfen.errors import Cancelled, CryptoError, DecodeError

ENDUNG, LISTE = ".unfertig", ".liste"
AB = 256 << 20                             # erst ab so viel fertigem Geheimtext lohnt es sich, ihn aufzuheben
ABSCHNITT = 256                            # so viele Blöcke deckt ein Eintrag der Liste
_EINTRAG = 40                              # Prüfsumme (32) und eine Probe darauf (8): Halb geschriebene Einträge fallen auf


class _Rest:
    """Strom, der die ersten Byte nicht schreibt, weil sie schon dastehen (am Ende des letzten vollen Abschnitts mit Fehlerschutz)"""

    def __init__(self, ziel, da: bytes): self.ziel, self.da = ziel, da

    def write(self, b) -> int:
        n = len(b)
        if self.da:
            k = min(n, len(self.da))
            if b[:k] != self.da[:k]: raise RuntimeError("Fortsetzen: Was neu herauskommt, passt nicht zu dem, was schon dasteht.")
            self.da, b = self.da[k:], b[k:]
        if b: self.ziel.write(b)
        return n


class Stand:
    """Was in der angefangenen Datei steht: kopf, K, hh, mb (Block 0 im Klartext), mac, i (nächster Block), fertig (so viele Byte des Originals sind drin), lang
       (Byte des Containers bis vor Block i), rest (was davon danach schon dasteht), orig und summe (Prüfsummen über das Fertige), schnitt (so lang bleibt die
       Datei), abschnitte (volle Abschnitte des Fehlerschutzes)"""


class Halb:
    """Eine Verschlüsselung von src nach dst, die man fortsetzen kann. keys: (Master S1, S2, S3, Zusatz). pfad: die angefangene Datei („“: Dieses Mal geht es
       nicht, weil ein anderes Tropfen gerade daran schreibt oder der Name zu lang ist). stand: was davon schon fertig ist, sonst None."""

    def __init__(self, src: str, dst: str, schutz: int, keys: tuple, unterschrift: bool):
        self.src, self.dst, self.pfad, self.schutz, self.keys, self.unterschrift = src, dst, dst + ENDUNG, schutz, keys, unterschrift
        self.f = self.stand = self.k = None
        self.mit_liste, self.summen, self.h = False, [], hashlib.sha256()          # summen: SHA-256 des Originals bis zum Ende jedes angekündigten Abschnitts

    # ---- vorher: Liegt schon etwas da?
    def aufnehmen(self, meta: dict, kopf_soll: tuple):
        """→ Stand oder None (von vorn). meta: So sähe Block 0 jetzt aus. kopf_soll: (Version, Stufe, Flags, Satz, Blockgröße)"""
        self.mit_liste = "sha256" not in meta
        try: f = open(self.pfad, "r+b")
        except OSError: return None
        if not allein(f): f.close(); self.pfad = ""; return None
        self.f = f
        try:
            with open(self.src, "rb") as q: self.stand = self._lesen(q, json.loads(json.dumps(meta)), kopf_soll)
        except (DecodeError, CryptoError, OSError, ValueError, KeyError, struct.error, zlib.error): self.stand = None
        if not self.stand: self.k, self.summen, self.h = None, [], hashlib.sha256()
        return self.stand

    def _lesen(self, q, meta, kopf_soll):
        st = Stand(); f = self.f; ende = f.seek(0, 2); f.seek(0); innen = f; voll = st.abschnitte = 0
        if self.schutz:
            voll = FS.abschnitt_groesse(FS.VOLL, self.schutz); n = ende // voll
            while n and not self._ganz(f, n - 1, voll): n -= 1                  # nur volle, unversehrte Abschnitte
            if not n: return None
            innen = FS.Leser(f, n * voll); st.abschnitte = n; ende = n * FS.VOLL
            if innen.stufe != self.schutz or innen.laenge != ende: return None
        k = st.kopf = F.read_header(innen)
        if (k.ver, k.stage, k.flags, k.satz, k.chunk) != kopf_soll or k.umschlaege: return None
        K = st.K = F._schluessel_zu(k, *self.keys); hh = st.hh = F._kopf_summe(k.head); maxct = k.chunk + k.chunk // 100 + 1024 + 32
        st.mac = hmac.new(K.k_mac, F._CTX + b"/mac|" + k.head, hashlib.sha512)
        st.orig, st.summe, st.fertig, st.i, st.lang = hashlib.sha256(), hashlib.sha512(), 0, 0, len(k.head)
        resources.stage("file-weiter", "Angefangene Datei prüfen", max(0.2, ende / 400e6))

        def block():
            """Block i, wie er dasteht – oder None, wenn er nicht ganz da ist"""
            innen.seek(st.lang); lb = innen.read(4); n = struct.unpack(">I", lb)[0] if len(lb) == 4 else 0
            c = innen.read(n) if 32 <= n <= maxct else b""
            return lb + c if len(c) == n and n else None

        def nehmen(roh): st.mac.update(roh); st.lang += len(roh); st.i += 1
        roh = block(); st.mb = F._open_block(K, k.n2, 0, False, roh[4:], hh) if roh else b""
        if not roh or json.loads(st.mb.decode("utf-8")) != meta: return None
        nehmen(roh); soll = self._liste_lesen(K) if self.mit_liste else None; letzter = None
        while soll is None or (st.i - 1) // ABSCHNITT < len(soll):
            roh = block(); cur = q.read(k.chunk) if roh else b""
            if not roh or not cur: break
            if st.fertig + len(cur) >= meta["size"]:                          # der letzte Block des Originals entsteht immer neu
                if self.unterschrift and st.lang + len(roh) < ende: return None
                break
            if not self.schutz and not self._heil(K, k.n2, st.i, roh[4:], hh): break
            nehmen(roh); st.orig.update(cur); st.fertig += len(cur); letzter = roh[4:], cur
            if self.unterschrift: st.summe.update(cur)
            if soll and (st.i - 1) % ABSCHNITT == 0 and not self._stimmt(K, soll, st.orig): return None
            resources.progress(st.lang / ende, None, st.lang)
        if letzter is None or self.schutz and innen.kaputt: return None
        if F._seal_block(K, k.n2, st.i - 1, False, zlib.compress(letzter[1], 6) if k.flags & F.FLAG_ZLIB else letzter[1], hh) != letzter[0]: return None
        if soll:                                                               # auch das Angekündigte, aber noch nicht Fertige muss dasselbe sein
            self.h = st.orig.copy(); q.seek(st.fertig); n = st.i - 1
            while len(self.summen) < len(soll):
                cur = q.read(k.chunk); self.h.update(cur); n += 1; resources.checkpoint()
                if (n % ABSCHNITT == 0 or len(cur) < k.chunk) and not self._stimmt(K, soll, self.h): return None
        innen.seek(st.lang); st.rest = innen.read(ende - st.lang) if self.schutz else b""; st.schnitt = st.abschnitte * voll if self.schutz else st.lang
        return st

    @staticmethod
    def _ganz(f, nr: int, voll: int) -> bool:
        try: return not FS.Leser(f, (nr + 1) * voll).kaputt
        except DecodeError: return False

    @staticmethod
    def _heil(K, n2, i, ct, hh) -> bool:
        """Nur die äußere Schicht prüfen (S3): Das ist viel schneller, als alles aufzumachen."""
        e = aes256_ctr(K.k_aes, hashlib.sha256(K.n3 + struct.pack(">Q", i)).digest()[:16], F._zusatz(K, i, ct))
        try: _xdec(e, F._aad(hh, i, False), K.n3[:16] + struct.pack(">Q", i), K.k_aead); return True
        except CryptoError: return False

    # ---- schreiben
    def ziel(self):
        """(Name, Datei): die angefangene an der richtigen Stelle, sonst eine leere"""
        if self.f is None and self.pfad:
            try: self.f = os.fdopen(os.open(self.pfad, os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600), "r+b")
            except OSError: pass
            if self.f and not allein(self.f): self.f.close(); self.f = None
        if self.f is None: self.pfad = ""; return F._temp_beside(self.dst)
        self.f.seek(self.stand.schnitt if self.stand else 0); self.f.truncate()
        if not self.stand: self._liste_weg()
        return self.pfad, self.f

    def strom(self, roh): return _Rest(roh, self.stand.rest) if self.stand and self.stand.rest else roh

    def abschnitt(self, K, i: int, chunk: int, orig):
        """Vor Block i. Fängt hier ein Abschnitt an, kommt er in die Liste, und der davor muss so gewesen sein, wie er angekündigt war."""
        nr = (i - 1) // ABSCHNITT
        if not self.mit_liste or not self.pfad or (i - 1) % ABSCHNITT: return
        if nr: self.vergleichen(nr - 1, orig)
        if nr < len(self.summen): return
        with open(self.src, "rb") as q:
            q.seek((i - 1) * chunk)
            for _ in range(ABSCHNITT): self.h.update(q.read(chunk)); resources.checkpoint()
        self.f.flush(); os.fsync(self.f.fileno()); self.summen.append(self.h.digest())         # was vor dem Eintrag liegt, ist damit wirklich auf der Platte
        with open(self.pfad + LISTE, "r+b" if nr else "wb") as f:
            f.seek(nr * _EINTRAG); f.write(self._eintrag(K, nr, self.h)); f.truncate(); f.flush(); os.fsync(f.fileno())

    def vergleichen(self, nr: int, orig):
        if self.mit_liste and self.pfad and self.summen and orig.digest() != self.summen[nr]: raise ValueError(F.GEAENDERT)

    def behalten(self, fehler: BaseException) -> bool:
        """Lohnt es sich, die angefangene Datei liegen zu lassen? Nicht, wenn der Inhalt schuld war (das Original hat sich geändert …)."""
        if not self.pfad or not isinstance(fehler, (Cancelled, OSError, KeyboardInterrupt, SystemExit, MemoryError)): return False
        try: return os.path.getsize(self.pfad) >= AB
        except OSError: return False

    def zu(self, weg: bool):
        """Am Ende. weg: Die angefangene Datei gibt es nicht mehr, also auch ihre Liste nicht."""
        if self.f: self.f.close()
        if weg and self.pfad: self._liste_weg()

    # ---- die Liste
    def _eintrag(self, K, nr: int, h) -> bytes:
        if self.k is None: self.k = hkdf_sha512(K.k_mac, K.n3, F._CTX + b"/Fortsetzen", 32)
        e = hmac.new(self.k, struct.pack(">Q", nr) + h.digest(), hashlib.sha512).digest()[:32]
        return e + hashlib.sha256(e).digest()[:8]

    def _stimmt(self, K, soll: list, h) -> bool:
        nr = len(self.summen); self.summen.append(h.digest())
        return self._eintrag(K, nr, h) == soll[nr]

    def _liste_lesen(self, K) -> list:
        """Alle ganz geschriebenen Einträge. Ein Abschnitt kommt erst dran, wenn sein Eintrag sicher dasteht."""
        aus = []
        with contextlib.suppress(OSError), open(self.pfad + LISTE, "rb") as f:
            while len(e := f.read(_EINTRAG)) == _EINTRAG and hashlib.sha256(e[:32]).digest()[:8] == e[32:]: aus.append(e)
        return aus

    def _liste_weg(self):
        with contextlib.suppress(OSError): os.remove(self.pfad + LISTE)
