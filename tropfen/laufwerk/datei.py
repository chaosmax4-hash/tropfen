"""(3.9.7) Eine Laufwerk-Datei (.tlw) im Programm öffnen, füllen und neu anlegen – ohne sie einzuhängen. Das geht überall: am Handy, auf dem Mac, am
fremden PC ohne Administratorrechte. Eingehängt (dienst.py) ist sie ein richtiges Laufwerk mit Buchstaben; hier zeigt Tropfen selbst, was darin liegt
(inhalt.py). Es ist dieselbe Datei mit denselben Schlüsseln: Was hier hineinkommt, sieht man später auch dort – und umgekehrt.

Immer nur einer: Solange sie irgendwo offen ist, hält Tropfen eine Sperre auf der Datei (traeger.allein). Zwei Programme, die gleichzeitig in dasselbe
Dateisystem schreiben, machen es kaputt."""
import os

from tropfen import resources
from tropfen.data import bremse, lwbunde
from tropfen.laufwerk import geheimfach as G, inhalt as I, kopf as K, traeger as T
from tropfen.laufwerk.volume import Laufwerk

ENDUNG = ".tlw"
KLEINSTE = 64 << 20                        # 32 MiB Verwaltung und etwas Platz
BELEGT = "Diese Laufwerk-Datei ist gerade woanders offen – eingebunden als Laufwerk oder in einem anderen Tropfen. Bitte dort zuerst sperren."


def groesse_lesen(text: str) -> int:
    """„1,5 GB“, „700 MB“, „2“ (GB) → Byte, auf ganze MiB. ValueError mit einem Satz"""
    t = text.strip().replace(",", ".").upper().replace(" ", ""); mal = 1 << 30
    for ende, m in (("TB", 1 << 40), ("GB", 1 << 30), ("MB", 1 << 20)):
        if t.endswith(ende): t, mal = t[:-2], m; break
    try: n = float(t)
    except ValueError: n = 0
    if not 0 < n < 1 << 40 or n * mal > 256 << 40: raise ValueError("Bitte eine Größe angeben, zum Beispiel „2 GB“ oder „500 MB“.")
    return int(n * mal) >> 20 << 20


class LaufwerkDatei:
    """Eine Container-Datei. Gesperrt weiß man nur, dass es eine ist (info); mit dem Schlüsselbund wird daraus ein Dateisystem (fs). traeger: statt einer
       Datei etwas, das schon offen ist – ein USB-Stick (platte.py); pfad ist dann nur sein Name."""

    def __init__(self, pfad: str, kdf: dict = None, traeger: T.Traeger = None):
        self.pfad, self.kdf, self.fach, self.bund = os.path.abspath(pfad) if traeger is None else pfad, kdf, False, ""
        self.t = traeger; self.lw = self.aussen = self._fs = None
        if traeger is None:
            try: self.t = T.oeffnen(self.pfad)
            except PermissionError: self.t = T.oeffnen(self.pfad, nur_lesen=True)  # schreibgeschützt: ansehen geht
        try:
            if not T.allein(self.t): raise I.InhaltFehler(BELEGT)
            try: self.lw = Laufwerk(self.t)
            except (K.KopfFehler, ValueError) as ex:
                try: neuer = Laufwerk.zu_neu(self.t)
                except (K.KopfFehler, ValueError): neuer = False          # viel zu klein
                if neuer: raise I.InhaltFehler("Diese Laufwerk-Datei kommt aus einem neueren Tropfen. Bitte zuerst das Update einspielen.") from ex
                raise I.InhaltFehler("Das ist keine Laufwerk-Datei von Tropfen – oder ihr Kopf ist beschädigt. Mit einer Kopf-Sicherung geht sie im Fenster „Laufwerke“ vielleicht "
                                     "wieder auf.") from ex
        except BaseException: self.schliessen(); raise

    def __enter__(self): return self
    def __exit__(self, *_a): self.schliessen()

    @property
    def info(self) -> dict: return self.lw.info()

    @property
    def offen(self) -> bool: return self.lw is not None and self.lw.offen

    @property
    def nur_lesen(self) -> bool: return self.t.nur_lesen

    def entsperren(self, geheimnis, gruendlich: bool = False) -> bool:
        """Schlüsselbund (dict wie aus kontakte.load), Wiederherstellungsschlüssel (Text) oder Schlüsseldatei (Bytes). Passt er außen nicht, probiert Tropfen
           auch ein Geheimfach – und sagt danach in jedem Fall nur „stimmt nicht“. gruendlich: auch die zweite Kopie des Geheimfach-Kopfes."""
        return self.offen or self._aussen(geheimnis) or self._fach(geheimnis, gruendlich)

    def versuchen(self, geheimnis, gruendlich: bool = False) -> bool:
        """Ein Versuch von Hand: wie entsperren(), nach drei falschen aber mit Wartezeit (data/bremse.py, wirft dann Bremst)."""
        was = bremse.laufwerk(self.lw.kopf["uuid"] if self.lw.kopf else self.pfad); bremse.pruefen(was)
        gut = self.entsperren(geheimnis, gruendlich); bremse.ergebnis(was, gut); return gut

    def _aussen(self, geheimnis) -> bool:
        if not self.lw.entsperren(geheimnis): return False
        if isinstance(geheimnis, dict): self.bund = str(geheimnis.get("name") or ""); lwbunde.merken(self.lw.kopf["uuid"], self.lw.kopf.get("name", ""), geheimnis)
        return True

    def _fach(self, geheimnis, gruendlich: bool) -> bool:
        f = G.oeffnen(self.lw, geheimnis, self.kdf, beide=gruendlich)
        if f is None: return False
        self.aussen, self.lw, self.fach = self.lw, f, True                # davon wird nirgends etwas gemerkt
        return True

    def probieren(self, bunde: list) -> str:
        """bunde: [{"name", "s1_master", "s2_master", "s3_master", "extra"}, …]. Der, der beim letzten Mal gepasst hat, kommt zuerst dran (jeder Versuch
           rechnet absichtlich lange). Erst alle außen, dann alle für ein Geheimfach. → Name des passenden („?“ ohne Namen) oder „“."""
        war = lwbunde.alle().get(self.lw.kopf["uuid"], {}).get("bund", "").casefold(); reihe = sorted(bunde, key=lambda b: str(b.get("name") or "").casefold() != war)
        n = 2 * len(reihe)
        for i, (innen, b) in enumerate([(False, b) for b in reihe] + [(True, b) for b in reihe]):
            with resources.teil(i / n, (i + 1) / n, str(b.get("name") or "")):
                try: ja = self._fach(b, False) if innen else self._aussen(b)
                except K.KopfFehler:
                    if len(reihe) == 1: raise                             # unvollständiger Schlüsselbund: bei mehreren einfach den nächsten
                    continue
                if ja: return str(b.get("name") or "?")
        return ""

    @property
    def fs(self) -> I.Dateisystem:
        if not self.offen: raise PermissionError("Laufwerk ist gesperrt")
        if self._fs is None: self._fs = I.oeffnen(self.lw)
        return self._fs

    def schuetzen(self, geheimnis) -> bool:
        """In dieser Datei liegt ein Geheimfach, und außen soll etwas dazukommen: Mit seinem Schlüsselbund weiß Tropfen, wo es liegt, und schreibt dort
           nichts hin. False: Er passt zu keinem Geheimfach (oder es gibt keins)."""
        if self.fach: raise I.InhaltFehler("Offen ist gerade das Geheimfach selbst. Schützen lässt es sich nur, wenn das äußere Laufwerk offen ist.")
        f = G.oeffnen(self.lw, geheimnis, self.kdf, beide=True)
        if f is None: return False
        self.lw.schutz = f.t.ab // self.lw.bs, f.t.size // self.lw.bs; f.sperren()
        if self.fs.schreibbar: self.fs.schuetzen(f.t.ab)
        return True

    def fach_platz(self) -> int:
        """Größtes Geheimfach, das hier noch hineinpasst (Byte); 0 = keins"""
        if self.fach or self.nur_lesen or self.lw.schutz or not G.geht(self.lw): return 0
        try: n = G.belegung(self.lw).hoechstens
        except (G.FachFehler, OSError): return 0
        return n if n >= 80 << 20 else 0

    def fach_anlegen(self, groesse: int, bund: dict, zusatz: bool = False, mit_wh: bool = False, sichern=None):
        """Geheimfach (geheimfach.py) anlegen und gleich als exFAT einrichten – dafür braucht es kein System, das formatiert. Danach ist hier weiter der äußere
           Teil offen, und das neue Geheimfach ist geschützt."""
        K.bund_teile(bund); wh = K.wh2_neu() if mit_wh else ""
        if wh and sichern is not None: sichern(wh)
        resources.stage("lw-fach", "Freien Platz mit Zufall füllen", max(1.0, self.fs.frei / 200e6))

        def stand(fertig, von): resources.checkpoint(); resources.progress(fertig / max(1, von), None, fertig)
        f = G.anlegen(self.lw, groesse, bund, self.kdf, zusatz, wh, fortschritt=stand, fs="exFAT", name=self.lw.kopf.get("name", "") or "Tropfen")
        I.formatieren(f, "Tropfen"); self.lw.schutz = f.t.ab // self.lw.bs, f.t.size // self.lw.bs; f.sperren(); self.fs.schuetzen(f.t.ab)

    def sperren(self):
        """Schlüssel vergessen; die Datei bleibt in der Hand"""
        self._fs = None
        if self.lw is not None: self.lw.sperren()
        if self.aussen is not None: self.lw, self.aussen, self.fach = self.aussen, None, False

    def schliessen(self):
        if self.lw is not None: self.sperren()
        if self.t is not None:
            t, self.t = self.t, None
            try: t.flush()
            finally: t.close()
        self.lw = None


def neu(pfad: str, groesse: int, name: str, bund: dict, mit_wh: bool = True, sichern=None, zusatz: bool = False, fuellen: bool = False, kdf: dict = None) -> LaufwerkDatei:
    """Neue Laufwerk-Datei mit leerem exFAT, gleich offen. sichern(Text): bekommt den Wiederherstellungsschlüssel, BEVOR etwas angelegt ist; wirft es, bleibt
       alles, wie es war. zusatz: mit den vier Zusatz-Schichten. fuellen: Erst alles mit Zufall überschreiben – dann verrät die Datei auch nicht, wie voll sie
       ist, und ein Geheimfach fällt später nicht auf (am PC anzulegen)."""
    groesse -= groesse % (1 << 20)
    if groesse < KLEINSTE: raise I.InhaltFehler("Zu klein – eine Laufwerk-Datei braucht mindestens 64 MB.")
    K.bund_teile(bund)                                                    # unvollständig? Dann jetzt sagen, nicht nach dem Anlegen
    wh = mit_wh
    if mit_wh and sichern is not None: wh = K.wh2_neu(); sichern(wh)
    T.container_anlegen(pfad, groesse); t = None
    try:
        t = T.oeffnen(pfad); T.allein(t)
        if fuellen:
            resources.stage("lw-zufall", "Mit Zufall füllen", max(0.5, groesse / 200e6))
            for i in range(0, groesse, I.BLOCK):
                resources.checkpoint(); t.write(i, os.urandom(min(I.BLOCK, groesse - i))); resources.progress(min(1.0, (i + I.BLOCK) / groesse), None, i)
        lwname = str(name).strip() or "Tropfen"; bez = str(bund.get("name") or "").strip()
        lw, _wh = Laufwerk.anlegen(t, lwname, [("bund", bund, ("Schlüsselbund " + bez).strip())], "fertig", {"art": "container", "fs": "exFAT"}, kdf=kdf, mit_wh=wh,
                                   fmt=K.FORMAT_MEHR if zusatz else K.FORMAT)
        resources.stage("lw-format", "Dateisystem anlegen", 1.0)
        fs = I.formatieren(lw, lwname)
    except BaseException:
        try:
            if t is not None: t.close()
            os.remove(pfad)
        except OSError: pass
        raise
    d = LaufwerkDatei.__new__(LaufwerkDatei)
    d.pfad, d.kdf, d.fach, d.bund, d.t, d.lw, d.aussen, d._fs = os.path.abspath(pfad), kdf, False, bez, t, lw, None, fs
    lwbunde.merken(lw.kopf["uuid"], lwname, bund)
    return d
