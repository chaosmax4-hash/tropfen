"""Verwaltung der Tropfen-Laufwerke: finden, anlegen, umwandeln, einbinden, trennen, entfernen.

Ein eingebundenes Laufwerk = Laufwerk (Schlüssel im Speicher) + iSCSI-Ziel (127.0.0.1) + Windows-Platte.
Linux: Laufwerk + FUSE-Datei + Loop-Gerät, von Tropfen selbst eingehängt (linux.py). Geht das nicht (kein pkexec), bleibt das
iSCSI-Ziel mit Befehlen zum Abtippen.
Die Umwandlung läuft in einem Hintergrund-Thread (pausierbar) und macht Platz, wenn Windows gerade liest/schreibt.

Schichten mit BitLocker:
  • Tropfen ÜBER BitLocker: Container-Datei auf einem BitLocker-Laufwerk (oder auf C:). Daten: erst Tropfen,
    dann BitLocker. Beide Schlüssel nötig.
  • Tropfen UNTER BitLocker: auf dem eingebundenen Tropfen-Laufwerk BitLocker einschalten (Windows-Assistent).
  • Beides gleichzeitig geht auch."""
import base64, collections, itertools, json, os, shutil, sys, threading, time

from tropfen.data import bremse, lwbunde
from tropfen.laufwerk import geheimfach as G, kopf as K, traeger as T, iscsi as I
from tropfen.resources import geduldig
from tropfen.laufwerk.volume import Laufwerk

WIN = sys.platform.startswith("win")
IQN_PREFIX = "iqn.2026-12.de.tropfen:"


def _cfg_pfad() -> str:
    from tropfen.data.config import config_dir
    return os.path.join(config_dir(), "laufwerke.json")


def cfg_laden() -> dict:
    try:
        with open(_cfg_pfad(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def cfg_speichern(d: dict):
    p = _cfg_pfad()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".neu"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    geduldig(os.replace, tmp, p)


def _t(text: str) -> str:
    """Nur ein Zeichen für tools/i18n_extract.py: Diesen Text zeigt das Fenster und übersetzt ihn dabei."""
    return text


class Eintrag:
    """Ein bekanntes Tropfen-Laufwerk (Container oder Partition)."""
    _nummern = itertools.count(1)

    def __init__(self, quelle: str, pfad: str = "", disk: int = None, part: int = None, offset: int = 0,
                 groesse: int = 0, bs: int = 512):
        self.nr = next(self._nummern)   # bleibt gleich, auch wenn sich die Liste ändert: Das Fenster merkt sich daran, was gewählt ist
        self.quelle, self.pfad, self.disk, self.part = quelle, pfad, disk, part
        self.offset, self.groesse, self.bs = offset, groesse, bs
        self.modell = ""                # Linux: Bezeichnung des Datenträgers (USB-Stick, Platte)
        self.info = None
        self.lw = None
        self.aussen = None              # offen ist gerade ein Geheimfach (lw): das äußere Laufwerk, gesperrt
        self.versuche = 0               # falsche Schlüsselbunde nacheinander (geheimfach.oeffnen, beide)
        self.t = None
        self.ziel = None
        self.platte = None              # (3.9.7) Linux: von Tropfen selbst eingehängt (linux.Platte)
        self.vdisk = None
        self.vpfad = ""                 # Volume-Pfad der eingebundenen Tropfen-Platte (zum Sperren beim Trennen)
        self.vpart = None               # Partition auf der Tropfen-Platte
        self.vordner = ""               # (3.9.7) im Ordner bereitgestellt (Ordner wie BitLocker) – sonst leer
        self.umbenannt = ""             # Windows: der entsperrte Ordner heißt jetzt so – beim Trennen kommt der Container mit
        self.buchstabe = ""
        self.thread = None
        self.stop = threading.Event()
        self.pause = threading.Event()
        self.fehler = ""
        self.fehler_art = ""            # "fehlt" (Datei/Platte nicht da), "kopf" (Kopf kaputt), "lesen",
                                        # "rechte" (Linux: Partition, die das System erst nach dem Passwort freigibt)
        self.meldung = ""
        self.warnung = ""                     # (3.9.7) einmal zeigen: unlesbare Stellen auf der Festplatte
        self.tempo = 0.0                      # Umwandlung: Byte je Sekunde und Sekunden bis zum Ende (0 = noch nicht bekannt)
        self.rest = 0.0

    @property
    def uuid(self) -> str:
        return (self.info or {}).get("uuid", "")

    @property
    def name(self) -> str:
        return (self.info or {}).get("name", "") or self.modell or os.path.basename(self.pfad) or "Tropfen"

    @property
    def ordner(self) -> str:
        """(3.9.7) Ordner wie BitLocker: der Ordner, in dem dieser Container entsperrt erscheint (sonst leer). Er liegt immer
           direkt neben „<Name>.tropfen.tlw“ – auch wenn der Ordner darüber inzwischen anders heißt, der USB-Stick einen
           anderen Buchstaben hat oder an einem anderen PC steckt. Eine Kopie mit anderem Namen ist ein normales Laufwerk."""
        if self.quelle != "container" or (self.info or {}).get("art") != "ordner":
            return ""
        from tropfen.laufwerk import ordner as O
        return O.ordner_fuer(self.pfad)

    @property
    def ort(self) -> str:
        if self.ordner:
            return self.ordner
        if self.quelle == "container" or self.pfad:
            return self.pfad
        return f"Datenträger {self.disk}, Partition {self.part}"

    @property
    def fach(self) -> bool:
        """Ist gerade ein Geheimfach offen? (geheimfach.py)"""
        return self.lw is not None and self.lw.fach

    @property
    def eingebunden(self) -> bool:
        return self.ziel is not None or (self.platte is not None and bool(self.platte.pfad))

    def traeger_oeffnen(self, nur_lesen: bool = False, log=None):
        if self.t is None:
            if self.quelle == "container":
                self.t = T.oeffnen(self.pfad, nur_lesen=nur_lesen)
            elif self.pfad:                             # Linux: die Partition selbst (/dev/sdb1)
                self.t = T.oeffnen(self.pfad, bs=self.bs, base=0, size=self.groesse, nur_lesen=nur_lesen)
            else:
                from tropfen.laufwerk import windows as W
                wege = [T.oeffnen(W.disk_pfad(self.disk), bs=self.bs, base=self.offset, size=self.groesse,
                                  nur_lesen=nur_lesen)]
                if W.WIN and self.part:                 # Ausweichweg: die Partition selbst
                    try:
                        wege.append(T.oeffnen(W.part_pfad(self.disk, self.part), bs=self.bs, base=0,
                                              size=self.groesse, nur_lesen=nur_lesen))
                    except OSError:
                        pass
                self.t = wege[0] if len(wege) == 1 else T.Mehrweg(wege, log)
        return self.t

    def schliessen(self):
        if self.t is not None:
            try:
                self.t.close()
            except OSError:
                pass
            self.t = None
        self.lw = self.aussen = None


class Verwaltung:
    def __init__(self, log=None, kdf: dict = None, anbinden: bool = True):
        self.log = log or (lambda *a: None)
        self.kdf = kdf                      # nur Tests: schwächere Ableitung
        self.anbinden = anbinden and WIN    # False: nur iSCSI-Ziel starten (Linux/Tests)
        self.linux = anbinden and self._linux_geht()      # (3.9.7) Linux: Tropfen hängt selbst ein (linux.py)
        self.eintraege = []
        self.ruhend = {}                    # Windows: gesperrt, aber ein Programm hält die Platte noch offen – Kennung → iSCSI-Ziel
        self.lock = threading.RLock()

    @staticmethod
    def _linux_geht() -> bool:
        if not sys.platform.startswith("linux"):
            return False
        from tropfen.laufwerk import linux as X
        return X.geht()

    @property
    def selbst(self) -> bool:
        """Bindet Tropfen hier selbst ein (Windows, Linux mit pkexec)? Sonst gibt es nur die Befehle."""
        return bool(self.anbinden or self.linux)

    # ------------------------------------------------------------------ Finden
    def suchen(self, inventar: dict = None) -> list:
        with self.lock:
            for e in self.eintraege:
                self._umgezogen(e)
            alt = {(e.quelle, e.pfad, e.disk, e.offset): e for e in self.eintraege}
            neu = []
            cfg = cfg_laden()
            for p in cfg.get("container", []):
                key = ("container", p, None, 0)
                e = alt.get(key) or Eintrag("container", pfad=p)
                if not e.eingebunden:
                    self._lesen(e)
                neu.append(e)                          # gemerkt: auch zeigen, wenn die Datei fehlt oder kaputt ist
            if inventar is not None:
                for dk in inventar.get("disks", []):
                    for pt in dk.get("Teile", []):
                        # Tropfen-Partitionen am Typ erkennen – und vorsichtshalber auch Partitionen ohne Dateisystem
                        # (falls Windows den Typ nicht setzen ließ): dort steht der Tropfen-Kopf am Ende
                        roh = not pt.get("FS") and not pt.get("System") and \
                            pt.get("Typ") not in ("Reserved", "Recovery", "System", "Unknown") and pt.get("Size", 0) > K.META
                        if not (pt.get("Tropfen") or roh):
                            continue
                        key = ("partition", "", dk["Number"], pt["Offset"])
                        e = alt.get(key) or Eintrag("partition", disk=dk["Number"], part=pt["Nr"], offset=pt["Offset"],
                                                    groesse=pt["Size"], bs=dk.get("LBS") or 512)
                        e.part = pt["Nr"]
                        if e.eingebunden or self._lesen(e) or pt.get("Tropfen"):
                            neu.append(e)                  # Tropfen-Partition mit kaputtem Kopf: zeigen (Sicherung!)
                        elif roh:
                            e.fehler = ""                  # ganz normale leere Partition – kein Fehler
            for e in self.eintraege:                         # Linux: von außen ausgehängt oder Hilfsprogramm beendet
                if e.platte is not None and e.platte.lebt():
                    e.vpfad = e.platte.pfad                  # der Ordner darüber kann inzwischen anders heißen
                    e.vordner = e.vpfad if e.vordner else ""
                elif e.platte is not None:
                    self.log(f"{e.name}: wurde außerhalb von Tropfen getrennt")
                    self._platte_ende(e, erzwingen=True)
                    self.zusperren(e)
            if self.linux:                                   # (3.9.7) unter Windows verschlüsselte Laufwerke und USB-Sticks
                from tropfen.laufwerk import linux as X
                for p in X.partitionen():
                    e = alt.get(("partition", p["pfad"], None, 0)) or Eintrag("partition", pfad=p["pfad"], groesse=p["groesse"], bs=p["bs"])
                    e.modell = p["modell"]
                    if e.groesse != p["groesse"] and not e.eingebunden:      # anderer Stick am selben Anschluss
                        e.schliessen()
                        e.info, e.groesse, e.bs = None, p["groesse"], p["bs"]
                    if e.platte is None:
                        self._lesen(e)
                    neu.append(e)
            for e in self.eintraege:                         # Eingebundene nie aus der Liste verlieren
                if e.eingebunden and e not in neu:
                    neu.append(e)
            self.eintraege = neu
            return list(neu)

    def _lesen(self, e: Eintrag) -> bool:
        if e.lw is not None and e.lw.offen:            # entsperrt (Schlüssel behalten): nicht neu einlesen
            return True
        e.schliessen()
        try:
            t = e.traeger_oeffnen(log=self.log)
            e.lw = Laufwerk(t)
            e.info = e.lw.info()
            e.fehler, e.fehler_art = "", ""
            return True
        except (OSError, K.KopfFehler, ValueError) as ex:
            e.fehler = str(ex)
            e.fehler_art = "fehlt" if isinstance(ex, FileNotFoundError) or getattr(ex, "errno", None) in (2, 3) \
                else "kopf" if isinstance(ex, K.KopfFehler) else \
                "rechte" if self.linux and e.quelle == "partition" and isinstance(ex, PermissionError) else "lesen"
            if e.fehler_art == "kopf" and e.t is not None:
                try:                                   # kein Kopf, aber Klartext-Dateisystem am Anfang: schon entschlüsselt
                    fs = K.dateisystem(e.t.read(0, 4096))
                    if fs:
                        e.fehler_art, e.fehler = "klartext", _t(f"Kein Tropfen-Kopf, am Anfang steht unverschlüsselt {fs}")
                except OSError:
                    pass
            e.schliessen()
            return False

    def container_vergessen(self, e: Eintrag):
        """Container nur aus der Liste nehmen – die Datei selbst bleibt, wie sie ist."""
        if e.quelle != "container" or e.eingebunden:
            raise K.KopfFehler("Nur getrennte Container können aus der Liste genommen werden")
        self.container_merken(e.pfad, merken=False)
        e.schliessen()
        with self.lock:
            if e in self.eintraege:
                self.eintraege.remove(e)

    def sichtbar_machen(self, e: Eintrag) -> str:
        """Partition, die schon entschlüsselt ist, deren Typ aber noch „Tropfen“ (versteckt) ist – z. B. wenn beim
           Abschluss von „Tropfen entfernen“ das Zurücksetzen des Typs scheiterte: wieder als normales Laufwerk zeigen.
           Nur, wenn am Anfang wirklich ein unverschlüsseltes Dateisystem steht. Gibt den Buchstaben zurück."""
        from tropfen.laufwerk import windows as W
        if e.quelle != "partition" or e.fehler_art != "klartext" or e.eingebunden:
            raise K.KopfFehler("Nur für schon entschlüsselte Partitionen ohne Tropfen-Kopf")
        info = W.partition_info(e.disk, e.part)
        if info["offset"] != e.offset or str(info["typ"]).lower() not in (K.GPT_TROPFEN, str(K.MBR_TROPFEN)):    # inzwischen eine andere Platte
            raise W.ZielWeg("Das gewählte Laufwerk ist nicht mehr da oder hat sich seit dem Auswählen geändert. Tropfen hat nichts angefasst. "
                            "Bitte „Liste neu einlesen“ und noch einmal auswählen.")
        W.wiederherstellen(e.disk, e.part, {"typ": K.GPT_BASIC if info["stil"] == "GPT" else K.MBR_NTFS, "attr": 0,
                                            "stil": info["stil"]})
        with self.lock:
            if e in self.eintraege:
                self.eintraege.remove(e)
        e.schliessen()
        time.sleep(2)
        try:                                      # war die Partition noch als „RAW“ eingehängt: neu einhängen lassen
            vp = W.volume_pfad(e.disk, e.part)
            if vp:
                W.Gesperrt(vp, erzwingen=True).close()
        except (OSError, W.WinFehler) as ex:
            self.log(f"Hinweis: {ex}")
        letter = W.buchstabe_setzen(e.disk, e.part, "")
        if letter:
            self.log(f"Partition {e.part} auf Datenträger {e.disk} ist wieder ein normales Laufwerk ({letter}:)")
        else:
            self.log(f"Partition {e.part} auf Datenträger {e.disk} ist wieder ein normales Laufwerk")
        return letter

    def kopf_wiederherstellen(self, e: Eintrag, blob: bytes, geheimnis) -> None:
        """Kopf-Sicherung einspielen, wenn beide Kopf-Kopien auf dem Laufwerk kaputt sind. Prüft Laufwerk, Größe,
           Geheimnis und ob die Sicherung noch zum Stand passt (siehe kopf_einspielen)."""
        from tropfen.laufwerk.volume import kopf_einspielen
        if e.eingebunden:
            raise K.KopfFehler("Erst trennen")
        e.schliessen()
        t = e.traeger_oeffnen(log=self.log)
        try:
            if G.einspielen(t, blob, geheimnis, self.kdf):     # passt zu einem Geheimfach: Nur dessen Kopf kommt zurück (steht nicht im Protokoll)
                return
            if Laufwerk.erkennen(t):
                raise K.KopfFehler("Der Kopf auf dem Laufwerk ist in Ordnung – nichts einzuspielen.")
            if not kopf_einspielen(t, blob, geheimnis):
                raise PermissionError("Passwort oder Wiederherstellungsschlüssel passt nicht zu dieser Sicherung.")
        finally:
            e.schliessen()
            self._lesen(e)
        self.log(f"{e.name}: Kopf aus der Sicherung wiederhergestellt")

    @staticmethod
    def kopf_sicherung(e: Eintrag) -> bytes:
        """Kopf-Sicherung: der Kopf und die beiden Stellen, an denen der eines Geheimfachs stünde – immer, auch ohne eines."""
        return G.sicherung(e.aussen or e.lw)

    def container_merken(self, pfad: str, merken: bool = True):
        cfg = cfg_laden()
        lst = [p for p in cfg.get("container", []) if os.path.normcase(p) != os.path.normcase(pfad)]
        if merken:
            lst.append(pfad)
        cfg["container"] = lst
        cfg_speichern(cfg)

    def container_hinzufuegen(self, pfad: str) -> Eintrag:
        e = Eintrag("container", pfad=os.path.abspath(pfad))
        if not self._lesen(e):
            raise K.KopfFehler(f"Keine Tropfen-Laufwerk-Datei: {pfad}")
        self.container_merken(e.pfad)
        with self.lock:
            self.eintraege.append(e)
        return e

    def _umgezogen(self, e: Eintrag):
        """Umbenannt oder verschoben, während es offen war? Linux: die Container-Datei oder ein Ordner darüber. Windows: der
           entsperrte Ordner selbst. Den neuen Ort merken, sonst stünde alles nach dem Trennen als „fehlt“ in der Liste.
           Datenträger nummeriert Windows neu, wenn einer dazukommt oder geht – der offene Griff zeigt immer auf denselben: ihn fragen."""
        if e.t is None:
            return
        if e.quelle != "container":
            griff = getattr(getattr(e.t, "wege", [e.t])[0], "h", None)
            if griff is not None:
                from tropfen.laufwerk import windows as W
                e.disk = W.geraet_von(griff)[0]
            return
        if self.anbinden and e.vordner and not os.path.lexists(e.vordner):
            from tropfen.laufwerk import windows as W
            e.vordner = W.bereitstellung_suchen(os.path.dirname(e.vordner), e.vpfad) or e.vordner
        if not self.linux:
            return
        try:
            neu = os.readlink(f"/proc/self/fd/{e.t.fd}")
            if os.path.exists(e.pfad) and os.path.samefile(e.pfad, neu) or not os.path.samestat(os.stat(neu), os.fstat(e.t.fd)):
                return
        except (OSError, AttributeError, TypeError):
            return                                     # gelöscht: Es gibt keinen neuen Ort
        self.container_merken(e.pfad, merken=False)
        self.container_merken(neu)
        self.log(f"{e.name}: Die Container-Datei liegt jetzt hier: {neu}")
        e.pfad = neu

    def ordner_finden(self, ordner: str):
        """Eintrag zu einem angeklickten Ordner (None = kein Tropfen-Ordner) – auch wenn er noch nicht in der Liste steht oder
           gesperrt umbenannt oder verschoben wurde: Dann kommt sein Container nach."""
        from tropfen.laufwerk import ordner as O
        nc, o = os.path.normcase, O.normal(ordner)
        with self.lock:
            for x in self.eintraege:
                self._umgezogen(x)
                if x.ordner and nc(o) == nc(x.vordner or x.ordner) and (x.eingebunden or os.path.isfile(x.pfad)):
                    return x
            c, soll = O.container_von(o), O.container_fuer(o)
            if not c:
                return None
            for x in [x for x in self.eintraege if x.quelle == "container" and nc(os.path.abspath(x.pfad)) in (nc(c), nc(soll))]:
                if x.eingebunden:
                    return None
                x.schliessen()                         # veralteter Eintrag (alter Ort oder zuletzt nicht lesbar)
                self.eintraege.remove(x)
            if nc(c) != nc(soll):
                try:
                    geduldig(os.rename, c, soll)
                except OSError as ex:
                    raise O.OrdnerFehler(f"Der verschlüsselte Container zu diesem Ordner liegt noch hier: {c}. Bitte ihn neben den "
                                         "Ordner verschieben, dann nochmal versuchen.") from ex
                self.container_merken(c, merken=False)
                self.log(f"Der Ordner heißt oder liegt jetzt anders – sein Container kommt mit: {soll}")
            e = self.container_hinzufuegen(soll)
            return e if e.ordner else None

    # ------------------------------------------------------------------ Auto-Entsperren (DPAPI)
    @staticmethod
    def _auto_entropie(uuid: str, a: dict) -> bytes:
        """(3.9.7, Grok E8) Der Windows-Schutz ist an dieses eine Laufwerk gebunden; Einträge von vorher haben kein „v“."""
        return b"Tropfen-Laufwerk|" + uuid.encode() if a.get("v") == 2 else b"Tropfen-Laufwerk"

    def auto_an(self, e: Eintrag):
        from tropfen.laufwerk import windows as W
        geheim = os.urandom(32)
        sid = e.lw.slot_hinzufuegen("auto", geheim, "Dieser PC (automatisch)")
        cfg = cfg_laden()
        a = {"sid": sid, "v": 2}
        a["blob"] = base64.b64encode(W.dpapi(geheim, True, self._auto_entropie(e.uuid, a))).decode()
        cfg.setdefault("auto", {})[e.uuid] = a
        cfg_speichern(cfg)

    def auto_aus(self, e: Eintrag):
        cfg = cfg_laden()
        a = cfg.get("auto", {}).pop(e.uuid, None)
        cfg_speichern(cfg)
        if a and e.lw and e.lw.offen:
            try:
                e.lw.slot_entfernen(a["sid"])
            except K.KopfFehler:
                pass

    @staticmethod
    def auto_vergessen(uuid: str):
        """Das Laufwerk ist wieder normal (oder sein Container gelöscht): Das gemerkte Geheimnis dazu braucht niemand mehr."""
        cfg = cfg_laden()
        if cfg.get("auto", {}).pop(uuid, None) is not None:
            cfg_speichern(cfg)

    def auto_hat(self, e: Eintrag) -> bool:
        return e.uuid in cfg_laden().get("auto", {})

    def auto_geheimnis(self, e: Eintrag):
        a = cfg_laden().get("auto", {}).get(e.uuid)
        if not a:
            return None
        from tropfen.laufwerk import windows as W
        try:
            return W.dpapi(base64.b64decode(a["blob"]), False, self._auto_entropie(e.uuid, a))
        except Exception:
            return None

    # ------------------------------------------------------------------ Einbinden / Trennen
    def zusperren(self, e: Eintrag):
        """Schlüssel vergessen. War ein Geheimfach offen, steht der Eintrag wieder für das äußere Laufwerk."""
        if e.lw is None:
            return
        e.lw.sperren()
        if e.quelle == "container" and e.t is not None:
            T.freigeben(e.t)
        if e.aussen is not None:
            e.lw, e.aussen = e.aussen, None
        e.lw.schutz, e.lw.schutz_an = None, False
        e.info = e.lw.info()

    def entsperren(self, e: Eintrag, geheimnis, schuetzen=None) -> bool:
        """schuetzen: Schlüsselbund eines Geheimfachs darin – dorthin schreibt dann niemand (nur mit dem Schlüsselbund für außen sinnvoll)."""
        if e.lw is None and not self._lesen(e):
            if e.fehler_art == "rechte":
                self._linux_partition(e)
            else:
                raise K.KopfFehler(e.fehler or "Laufwerk nicht lesbar")
        if e.quelle == "container" and not T.allein(e.t):          # gerade ohne Einhängen offen (datei.py), vielleicht in einem anderen Tropfen
            raise K.KopfFehler("Diese Laufwerk-Datei ist gerade woanders offen – eingebunden als Laufwerk oder in einem anderen Tropfen. Bitte dort zuerst sperren.")
        if not e.lw.entsperren(geheimnis):               # Passt er zu einem Geheimfach? Das probiert Tropfen bei jedem Laufwerk
            e.versuche += 1
            fach = G.oeffnen(e.lw, geheimnis, self.kdf, beide=e.versuche > 1)
            if fach is None:
                if e.quelle == "container": T.freigeben(e.t)
                return False
            e.aussen, e.lw, e.versuche = e.lw, fach, 0
            e.info = fach.info()
            return True
        e.versuche = 0
        if schuetzen is not None:
            fach = G.oeffnen(e.lw, schuetzen, self.kdf, beide=True)
            if fach is None:
                self.zusperren(e)
                raise K.KopfFehler("Der zweite Schlüsselbund passt zu keinem Geheimfach in diesem Laufwerk. Es bleibt gesperrt.")
            e.lw.schutz = fach.t.ab // e.lw.bs, fach.t.size // e.lw.bs
            fach.sperren()
        e.info = e.lw.info()
        lwbunde.merken(e.uuid, e.name, geheimnis)
        stellen = sum(k for _a, k, _was in e.lw.kopf.get("stellen") or ()) * e.lw.bs
        if stellen:
            self.log(f"{e.name}: unlesbare Stellen auf der Festplatte: {stellen >> 10} KiB")
        self._stellen_melden(e, 0, 0)
        if K.verfahren(e.lw.kopf) not in ("s1", "mehr"):
            self.log(f"{e.name}: älteres Verfahren, noch ohne das echte S1 – das Laufwerk geht ganz normal weiter. Für den "
                     "vollen Schutz: „Tropfen entfernen“ und neu verschlüsseln (Container: Daten in einen neuen kopieren).")
        return True

    def versuchen(self, e: Eintrag, geheimnis, schuetzen=None) -> bool:
        """Ein Versuch von Hand: wie entsperren(), nach drei falschen aber mit Wartezeit (data/bremse.py, wirft dann Bremst)."""
        if e.lw is None: self._lesen(e)
        was = bremse.laufwerk(e.uuid or e.pfad or str(e.nr)); bremse.pruefen(was)
        gut = self.entsperren(e, geheimnis, schuetzen); bremse.ergebnis(was, gut); return gut

    def einbinden(self, e: Eintrag, geheimnis=None, wunsch: str = "", formatieren: str = "", label: str = "",
                  als_laufwerk: bool = False, nur_lesen: bool = False) -> str:
        """Entsperren (falls nötig), iSCSI-Ziel starten, Windows verbinden, Buchstaben setzen. Gibt den Buchstaben zurück
           (Linux/Tests: leer – das Ziel läuft dann nur). (3.9.7) Ordner wie BitLocker: erscheint IM Ordner (kein
           Buchstabe) – außer als_laufwerk=True (Umwandeln/Zurückholen brauchen einen Buchstaben). nur_lesen: Das System sieht eine
           schreibgeschützte Platte, Tropfen schreibt auch selbst nichts (eine Umwandlung ruht so lange)."""
        with self.lock:
            if e.eingebunden:
                return e.buchstabe
            if e.lw is None or not e.lw.offen:
                if geheimnis is None or not self.entsperren(e, geheimnis):
                    raise PermissionError("Passwort oder Schlüssel falsch")
            nur_lesen = e.lw.nur_lesen = nur_lesen or e.lw.t.nur_lesen
            if not nur_lesen: self._nachziehen(e)
            if not nur_lesen and e.quelle == "partition" and e.lw.kopf.get("zustand") == "verschluesseln" \
                    and e.lw.grenze < e.lw.erster_schritt:
                e.lw.schritt()                    # Anfang mit NTFS-Bootsektor sofort verschlüsseln
            uid = e.lw.kopf["uuid"]
            ordner = e.ordner if (e.ordner and not als_laufwerk and not formatieren
                                  and e.lw.kopf.get("ordner_zustand", "fertig") == "fertig") else ""
            if ordner and self.anbinden:
                from tropfen.laufwerk import windows as W
                fs = W.dateisystem_von(os.path.dirname(ordner))[0]
                if fs.upper() != "NTFS":              # z. B. eine Sicherungskopie auf einem exFAT-Stick
                    self.log(f"{ordner}: Auf diesem Datenträger ({fs or '?'}) kann Windows nichts IN einem Ordner zeigen – geht als "
                             "normales Laufwerk auf")
                    ordner = ""
            if ordner and self.selbst:
                try:
                    self._ordner_frei(e)              # Hinweis/Schreibschutz weg, Ordner muss leer sein
                except Exception:
                    self._platte_ende(e)
                    raise
            if self.linux and self._linux_ein(e, ordner, formatieren, label):
                e.info = e.lw.info()
                if e.lw.wandelt and not nur_lesen:
                    self.wandler_start(e)
                return ""
            e.ziel = self.ruhend.pop(uid, None)           # Windows hat die Platte seit dem Sperren noch nicht losgelassen: gleich weiter damit
            geweckt = e.ziel is not None
            if geweckt:
                e.ziel.wecken(e.lw)
            else:
                e.ziel = I.Ziel(e.lw, IQN_PREFIX + uid[:16], "tropfen", I.zufalls_geheimnis(16), uid,
                                name=e.lw.kopf.get("name", "Tropfen"), log=self.log).start()
            self.log(f"Tropfen-Ziel läuft auf 127.0.0.1:{e.ziel.port}")
            try:
                if self.anbinden:
                    from tropfen.laufwerk import windows as W
                    t0 = time.monotonic()
                    r = W.einbinden_windows(e.ziel.port, e.ziel.iqn, "tropfen", e.ziel.chap_geheimnis, uid,
                                            "" if ordner else (wunsch or e.lw.kopf.get("buchstabe", "")), formatieren,
                                            label or e.lw.kopf.get("name", "Tropfen"), ordner=ordner, wecken=geweckt, nur_lesen=nur_lesen)
                    e.vdisk, e.buchstabe, e.vpfad = r.get("Disk"), r.get("Letter", ""), r.get("Pfad") or ""
                    e.vpart, e.vordner = r.get("Part"), ordner
                    dt = time.monotonic() - t0
                    if ordner:
                        self.log(f"Windows: Tropfen-Ordner {ordner} entsperrt (Datenträger {e.vdisk}, {dt:.1f} s)")
                    elif e.buchstabe:
                        self.log(f"Windows: Tropfen-Platte ist Datenträger {e.vdisk}, Laufwerk {e.buchstabe}: ({dt:.1f} s)")
                    else:
                        self.log(f"Windows: Tropfen-Platte ist Datenträger {e.vdisk}, ohne Laufwerksbuchstaben ({dt:.1f} s)")
                    if e.buchstabe and e.buchstabe != e.lw.kopf.get("buchstabe") and not e.ordner and not nur_lesen:
                        try:
                            e.lw.kopf_setzen(buchstabe=e.buchstabe)
                        except OSError as ex:             # die Platte nimmt gerade nichts an: Lesen geht trotzdem
                            self.log(f"Hinweis: {ex}")
            except Exception:
                self._abbauen(e)
                if ordner and self.anbinden:
                    self._ordner_hinweis(e)
                raise
            e.info = e.lw.info()
            if e.lw.wandelt and not nur_lesen:
                self.wandler_start(e)
            return e.buchstabe

    def _linux_partition(self, e: Eintrag):
        """Linux: unter Windows verschlüsseltes Laufwerk öffnen – das System fragt nach dem Passwort und überlässt Tropfen das
           Gerät nur für diesen Augenblick (danach hält Tropfen es offen, und es gehört wieder dem System)."""
        from tropfen.laufwerk import linux as X
        if e.platte is None or not e.platte.lebt():
            self._platte_ende(e)
            e.platte = X.Platte(None, e.name, "", self.log, partition=e.pfad, bs=e.bs)
            try:
                e.platte.start()
            except X.LinuxFehler:
                e.platte = None
                raise
        try:
            if not self._lesen(e):
                raise K.KopfFehler(e.fehler or "Laufwerk nicht lesbar")
            e.platte.geoeffnet()
        except Exception:
            self._platte_ende(e)
            raise

    def _linux_ein(self, e: Eintrag, ordner: str, formatieren: str, label: str) -> bool:
        """(3.9.7) Linux: als normales Laufwerk einhängen – unter /media/… oder im Ordner. False = hier nicht möglich
           (kein Passwort-Fenster): dann startet wie früher nur das Ziel, und das Fenster zeigt die Befehle."""
        from tropfen.laufwerk import linux as X
        t0 = time.monotonic()
        try:
            if e.platte is not None and e.platte.lw is None and e.platte.lebt():      # Partition: gerade erst entsperrt
                e.platte.laden(e.lw, e.lw.kopf.get("name", "Tropfen"))
            if e.platte is not None and e.quelle == "container" and e.platte.nur_lesen != e.lw.nur_lesen:
                self._platte_ende(e)                          # das Gerät ist noch andersherum angelegt (nur lesen / auch schreiben)
            if e.platte is None or not e.platte.lebt():       # sonst: nur ausgehängt, das Hilfsprogramm wartet noch
                self._platte_ende(e)
                e.platte = X.Platte(e.lw, e.lw.kopf.get("name", "Tropfen"), e.ordner, self.log)
                e.platte.start()
            if formatieren:
                e.platte.formatieren(formatieren, label or e.lw.kopf.get("name", "Tropfen"), e.lw.kopf.get("dateien", 0))
            e.vpfad, e.vordner = e.platte.einhaengen(im_ordner=bool(ordner), nur_lesen=bool(e.lw.nur_lesen)), ordner
        except X.KeinWeg as ex:
            e.platte = None
            self.linux = False
            self.log(str(ex))
            self.log("Tropfen stellt die Platte darum nur bereit – eingehängt wird mit den angezeigten Befehlen.")
            return False
        except Exception:
            self._platte_ende(e)
            if ordner:
                self._ordner_hinweis(e)
            raise
        self.log(f"Linux: eingehängt in {e.vpfad} ({e.platte.treiber}, {time.monotonic() - t0:.1f} s)")
        return True

    def _platte_ende(self, e: Eintrag, erzwingen: bool = False):
        """Linux: alles abbauen (aushängen, Gerät weg, Hilfsprogramm beenden)."""
        p = e.platte
        if p is None:
            return
        p.ende(erzwingen)
        if p.dienst is not None and p.dienst.fehler:
            self.log(f"Letzte Fehler der Tropfen-Platte: {p.dienst.fehler[-3:]}")
        e.platte = None
        e.vpfad = e.vordner = ""

    @staticmethod
    def dateisystem_da(e: Eintrag) -> bool:
        """Hat die Partition auf der (entsperrten) Tropfen-Platte schon ein Dateisystem? (NTFS, exFAT, FAT, ext2/3/4)"""
        lw = e.lw
        if lw is None or not lw.offen:
            return False
        return bool(K.dateisystem(lw.lesen(lw.lay["pad"], max(1, 4096 // lw.bs))))

    def linux_befehle(self, e: Eintrag, t=lambda s: s) -> str:
        """Linux: Befehle, mit denen open-iscsi (iscsiadm) die laufende Tropfen-Platte einbindet und wieder trennt.
           Das Ziel lauscht nur auf 127.0.0.1; das CHAP-Passwort ist bei jedem Einbinden neu. t: Übersetzung der
           Kommentarzeilen."""
        z = e.ziel
        if z is None:
            return ""
        n = f"iscsiadm -m node -T {z.iqn} -p 127.0.0.1:{z.port}"
        teil = f"/dev/disk/by-path/ip-127.0.0.1:{z.port}-iscsi-{z.iqn}-lun-0-part1"
        zeilen = [t("# Einbinden (als root, Paket open-iscsi):"),
                  f"{n} -o new",
                  f"{n} -o update -n node.session.auth.authmethod -v CHAP",
                  f"{n} -o update -n node.session.auth.username -v tropfen",
                  f"{n} -o update -n node.session.auth.password -v {z.chap_geheimnis}",
                  f"{n} --login"]
        if not self.dateisystem_da(e):
            zeilen += [t("# Nur beim ersten Mal – es gibt noch kein Dateisystem:"), f"mkfs.ntfs -Q -L Tropfen {teil}"]
        if e.ordner:                               # (3.9.7) Ordner wie BitLocker: im Ordner selbst einhängen
            from tropfen.laufwerk import ordner as O
            return "\n".join(zeilen + O.linux_befehle(e.ordner, teil, n, not self.dateisystem_da(e), t))
        zeilen += [t("# Dateisystem einhängen:"), f"mkdir -p /mnt/tropfen && mount {teil} /mnt/tropfen", "",
                   t("# Trennen – zuerst hier, danach in Tropfen auf „Trennen“ klicken:"),
                   "umount /mnt/tropfen",
                   f"{n} --logout && {n} -o delete"]
        return "\n".join(zeilen)

    def _abbauen(self, e: Eintrag, streng: bool = False):
        """Windows trennen und iSCSI-Ziel beenden. Hält ein Programm die Platte noch offen, ist sie trotzdem schon abgemeldet und
           abgeschaltet: Das Laufwerk gilt als gesperrt, und das Ziel ruht ohne Inhalt, bis Windows die Platte loslässt (_nachraeumen).
           streng=True: Lässt sie sich nicht einmal abschalten, bleibt alles eingebunden, und es gibt einen Fehler."""
        if e.ziel is not None:
            z = e.ziel.zaehler
            # jeder Teil ein eigener Satz (die Oberfläche übersetzt Meldungen als Ganzes)
            self.log(f"iSCSI-Statistik: {z['anmeldungen']} Anmeldungen, {z['befehle']} Befehle, {z['lesen']} Lesen, "
                     f"{z['schreiben']} Schreiben")
            if z["unbekannt"]: self.log(f"iSCSI: unbekannte Befehle {sorted(hex(k) for k in z['unbekannt'])}")
            if e.ziel.fehler: self.log(f"iSCSI: letzte Fehler {e.ziel.fehler[-3:]}")
            if self.anbinden:
                from tropfen.laufwerk import windows as W
                if e.vordner and e.vdisk is not None:   # (3.9.7) Ordner: Bereitstellung aufheben, dann trennen
                    try:
                        if os.path.normcase(e.vordner) == os.path.normcase(e.ordner):
                            W.zugriffspfad_weg(e.vdisk, e.vpart, e.vordner)
                        else:                           # inzwischen umbenannt: Windows kennt nur den alten Namen
                            W.bereitstellung_weg(e.vordner)
                    except Exception as ex:
                        self.log(f"Hinweis: Bereitstellung in {e.vordner} nicht aufgehoben ({ex})")
                try:
                    r = W.trennen(e.ziel.port, e.ziel.iqn, e.ziel.seriennr)
                    self.log("Windows: " + r["bericht"])
                    if not r["weg"] and not r["offline"]:
                        raise W.WinFehler("Windows lässt die Tropfen-Platte nicht los. " + r["bericht"].partition("\n")[2])
                    if not r["weg"]:
                        self._ruhen(e)
                except Exception as ex:
                    self.log(f"Trennen: {ex}")
                    if streng:
                        self._wieder_da(e)
                        raise
            if e.ziel is not None:
                e.ziel.stop()
                e.ziel = None
        war_ordner = e.vordner
        e.vdisk = None
        e.vpart = None
        e.vpfad = ""
        e.vordner = ""
        e.buchstabe = ""
        if war_ordner and self.anbinden:
            if os.path.normcase(war_ordner) == os.path.normcase(e.ordner):
                self._ordner_hinweis(e)
            else:
                e.umbenannt = war_ordner

    def _wieder_da(self, e: Eintrag):
        """Trennen ging nicht: Platte einschalten, Buchstabe oder Ordner zurück – sonst wäre das Laufwerk weg, obwohl es noch offen ist."""
        from tropfen.laufwerk import windows as W
        if e.vdisk is None:
            return
        try:
            W.platte_einschalten(e.vdisk)
            if e.vordner:
                W.zugriffspfad_dazu(e.vdisk, e.vpart, e.vordner)
            elif e.buchstabe:
                W.buchstabe_setzen(e.vdisk, e.vpart or 1, e.buchstabe)
        except Exception as ex:
            self.log(f"Hinweis: Laufwerk wieder zeigen ging nicht ({ex})")

    def _ruhen(self, e: Eintrag):
        """Das Dateisystem ist abgemeldet, die Platte abgeschaltet – nur ein fremder Griff hindert Windows am Abmelden. Ab jetzt gibt das
           Ziel nichts mehr her; ein Faden meldet ab, sobald es geht."""
        z, disk = e.ziel, e.vdisk
        z.ruhen()
        e.ziel = None
        self.ruhend[z.seriennr] = z
        threading.Thread(target=self._nachraeumen, args=(z, disk, e.name), name="tropfen-nachraeumen", daemon=True).start()

    def _nachraeumen(self, z, disk, name: str, pause: float = 10.0):
        from tropfen.laufwerk import offen, windows as W
        try:
            wer = offen.wer_haelt_platte(disk) if disk is not None else []
        except Exception as ex:
            wer = []
            self.log(f"Hinweis: {ex}")
        self.log(f"{name}: gesperrt. Diese Programme halten die abgeschaltete Platte noch offen: {', '.join(wer[:5])}" if wer else
                 f"{name}: gesperrt. Ein Programm hält die abgeschaltete Platte noch offen")
        while self.ruhend.get(z.seriennr) is z:
            time.sleep(pause)
            pause = min(pause * 2, 300.0)
            with self.lock:
                if self.ruhend.get(z.seriennr) is not z:            # inzwischen wieder entsperrt
                    return
                try:
                    if not W.trennen(z.port, z.iqn, z.seriennr, zeit=3)["weg"]:
                        continue
                except Exception as ex:
                    self.log(f"Trennen: {ex}")
                    continue
                self.ruhend.pop(z.seriennr, None)
            z.stop()
            self.log(f"{name}: Windows hat die Platte jetzt losgelassen")

    def _nachziehen(self, e: Eintrag):
        """Der gesperrte Ordner ist weg. Heißt er daneben nur anders, bekommt sein Container denselben Namen – sonst legte Tropfen
           ihn unter dem alten Namen neu an, und es gäbe ihn zweimal."""
        from tropfen.laufwerk import ordner as O
        if e.ordner and not e.eingebunden and e.platte is None and not os.path.lexists(e.ordner):
            e.umbenannt = O.umbenannt_zu(e.pfad)
            if e.umbenannt:
                self._container_nach(e)

    def _container_nach(self, e: Eintrag):
        """Der Ordner wurde umbenannt (Windows: auch, während er entsperrt war). Jetzt ist er gesperrt – der Container bekommt
           denselben Namen, die Schlüssel bleiben (falls noch gebraucht), und der Hinweis kommt in den Ordner."""
        from tropfen.laufwerk import ordner as O
        alt, o, master = e.pfad, e.umbenannt, e.lw.master if e.lw is not None else None
        e.umbenannt = ""
        e.schliessen()
        try:
            geduldig(os.rename, alt, O.container_fuer(o))
            e.pfad = O.container_fuer(o)
            self.container_merken(alt, merken=False)
            self.container_merken(e.pfad)
            self.log(f"Der Ordner heißt oder liegt jetzt anders – sein Container kommt mit: {e.pfad}")
        except OSError as ex:                         # der Hinweis nennt den Container: „Ordner entsperren“ versucht es wieder
            self.log(f"Hinweis: {ex}")
        if self._lesen(e) and master:
            e.lw.mit_schluessel(master)
            e.info = e.lw.info()
        try:
            O.hinweis_setzen(o, e.pfad)
        except Exception as ex:
            self.log(f"Hinweis im gesperrten Ordner nicht gesetzt: {ex}")

    def trennen(self, e: Eintrag, erzwingen: bool = False, schluessel_behalten: bool = False):
        """Sicher trennen: Umwandlung anhalten (Schritt zu Ende), Windows schreibt alles weg, Platte abmelden."""
        with self.lock:
            self.wandler_stop(e)
            if e.platte is not None:
                self._umgezogen(e)
                war_ordner = e.vordner
                self._platte_ende(e, erzwingen)       # wird es benutzt, bleibt alles, wie es ist (linux.Benutzt)
                if war_ordner:
                    self._ordner_hinweis(e)
                self._nach_trennen(e, schluessel_behalten)
                return
            if not e.eingebunden:
                return
            self._umgezogen(e)
            if self.anbinden and e.vdisk is not None:
                from tropfen.laufwerk import windows as W
                # prüft „wird benutzt“, leert die Puffer, meldet das Dateisystem ab; der Griff muss VOR dem Abmelden
                # der Platte wieder zu sein, sonst lehnt Windows das Abmelden ab
                try:
                    if not e.vpfad:
                        raise FileNotFoundError("kein Volume-Pfad bekannt")
                    W.Gesperrt(e.vpfad, erzwingen=erzwingen).close()
                except OSError:                   # Pfad unbekannt oder veraltet (z. B. neu formatiert): nachsehen
                    pt = W.platte_partition(e.vdisk)
                    if pt.get("Pfad"):
                        W.Gesperrt(pt["Pfad"], erzwingen=erzwingen).close()
            self._abbauen(e, streng=True)
            self._nach_trennen(e, schluessel_behalten)
            if e.umbenannt:
                self._container_nach(e)

    def _nach_trennen(self, e: Eintrag, schluessel_behalten: bool):
        if e.lw is None:                              # Linux: abgebrochen, bevor etwas offen war
            return
        e.lw.flush()
        if not schluessel_behalten:
            self.zusperren(e)
        e.info = e.lw.info()
        if schluessel_behalten:
            self.log(f"{e.name}: getrennt (Schlüssel bleiben für den Abschluss im Speicher)")
        else:
            self.log(f"{e.name}: getrennt und gesperrt")
        if self.linux and e.quelle == "partition" and not schluessel_behalten:      # Gerät loslassen: Stick darf abgezogen werden
            e.schliessen()
            self._lesen(e)

    def platz_knapp(self) -> list:
        """Eingebundene Container, deren Datenträger voll wird: Die Datei wächst dort erst beim Schreiben. Ohne Platz gingen neue
           Dateien auf dem Tropfen-Laufwerk kaputt. Rückgabe: [(Eintrag, frei, so viel kann der Container noch wachsen)]."""
        out = []
        for e in list(self.eintraege):
            if e.quelle != "container" or not e.eingebunden or e.t is None:
                continue
            try:
                offen, frei = e.t.size - T.belegt(e.pfad), shutil.disk_usage(os.path.dirname(e.pfad)).free
            except OSError:
                continue
            if frei < min(offen, 1 << 30) and offen > 16 << 20:
                out.append((e, frei, offen))
        return out

    def alle_trennen(self, erzwingen: bool = True):
        for e in list(self.eintraege):
            try:
                self.trennen(e, erzwingen=erzwingen)
            except Exception as ex:
                self.log(f"{e.name}: {ex}")

    def ende(self):
        """Tropfen geht zu: Ziele, die noch ruhen, mit beenden (Windows räumt sie beim nächsten Start von Tropfen auf)."""
        for z in list(self.ruhend.values()):
            z.stop(1.0)
        self.ruhend.clear()

    # ------------------------------------------------------------------ Umwandlung im Hintergrund
    def wandler_start(self, e: Eintrag):
        if e.thread and e.thread.is_alive():
            return
        e.stop = threading.Event()                    # jeder Faden hat seinen eigenen: Ein alter, der noch einen Schritt zu Ende bringt, hört danach auf
        e.fehler = ""
        e.thread = threading.Thread(target=self._wandler, args=(e, e.stop), name="tropfen-umwandlung", daemon=True)
        e.thread.start()

    def wandler_stop(self, e: Eintrag):
        e.stop.set()
        if e.thread and e.thread is not threading.current_thread():
            e.thread.join(120)
        e.thread = None

    def _stellen_melden(self, e: Eintrag, unlesbar: int, unbekannt: int) -> tuple:
        """Neue unlesbare oder verlorene Stellen (Byte bis hierher bekannt) ins Protokoll, beim ersten Mal auch als Meldung."""
        s = e.lw.stat
        if s["unlesbar"] != unlesbar:
            if not unlesbar:
                e.warnung = _t("Die Festplatte hat Stellen, die sich nicht lesen lassen. Das war schon vorher so, Tropfen lässt sie, wie "
                               "sie sind, und macht mit dem Rest weiter. Bitte wichtige Dateien bald woanders sichern. Welche Dateien es "
                               "trifft, zeigt Windows: Rechtsklick auf das Laufwerk → Eigenschaften → Tools → „Prüfen“.")
            self.log(f"{e.name}: unlesbare Stellen auf der Festplatte: {s['unlesbar'] >> 10} KiB")
        if s["unbekannt"] != unbekannt:
            e.warnung = _t("Der Strom oder die Verbindung zur Festplatte war mitten im Umwandeln weg, und die Festplatte hat dabei etwas "
                           "verloren, das sie schon als gespeichert gemeldet hatte. Tropfen hat gerettet, was sicher stimmt. Bei einem "
                           "kleinen Rest ist es unklar: Dort kommt jetzt ein Lesefehler, nie etwas Falsches. Welche Dateien es trifft, zeigt "
                           "Windows: Rechtsklick auf das Laufwerk → Eigenschaften → Tools → „Prüfen“.")
            self.log(f"{e.name}: beim Stromausfall verloren, bleibt gesperrt: {s['unbekannt'] >> 10} KiB")
        return s["unlesbar"], s["unbekannt"]

    @staticmethod
    def schonend() -> bool:
        """Umwandeln, ohne zu stören: Andere Programme haben immer Vorrang (dafür dauert es länger). Einstellung im Fenster."""
        return bool(cfg_laden().get("schonend", False))

    def schonend_setzen(self, an: bool):
        cfg = cfg_laden()
        cfg["schonend"] = bool(an)
        cfg_speichern(cfg)

    @staticmethod
    def _vorrang(schonend: bool):
        """Vorrang des laufenden Umwandlungs-Fadens. Immer: weniger als Programme im Vordergrund. Schonend: auch die Festplatte bekommt er nur, wenn
           sie sonst niemand braucht (Windows: Hintergrund-Modus, Linux: Ein-/Ausgabe-Klasse „idle“)."""
        from tropfen.laufwerk import kern
        kern.FADEN.allein = schonend                          # ohne Helfer: Die laufen mit normalem Vorrang
        try:
            if WIN:
                import ctypes
                k = ctypes.WinDLL("kernel32")                     # eigene Fassung: Angaben zu den Funktionen gelten sonst im ganzen Programm
                k.GetCurrentThread.restype = ctypes.c_void_p
                k.SetThreadPriority.argtypes = [ctypes.c_void_p, ctypes.c_int]
                ich = k.GetCurrentThread()
                k.SetThreadPriority(ich, 0x10000 if schonend else 0x20000)      # Hintergrund-Modus an oder aus
                if not schonend:
                    k.SetThreadPriority(ich, -1)                                # „niedriger als normal“
            elif sys.platform.startswith("linux"):
                import ctypes, platform
                nr = {"x86_64": 251, "aarch64": 30}.get(platform.machine())
                if nr:                                        # ioprio_set(IOPRIO_WHO_PROCESS, 0 = dieser Faden, Klasse << 13)
                    ctypes.CDLL(None).syscall(ctypes.c_long(nr), 1, 0, 3 << 13 if schonend else 0)
                os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 19 if schonend else 5)
        except (OSError, AttributeError, ValueError):         # nur eine Bitte an das System
            pass

    def _wandler(self, e: Eintrag, stop):
        lw, sanft = e.lw, None
        gemeldet = lw.stat["unlesbar"], lw.stat["unbekannt"]
        try:
            messung = collections.deque()                     # (Zeit, umgewandelte Byte, erledigte Arbeit) der letzten zwei Minuten
            while not stop.is_set():
                if e.pause.is_set():
                    messung.clear()
                    stop.wait(0.3)
                    continue
                if sanft != self.schonend():
                    sanft = self.schonend()
                    self._vorrang(sanft)
                t0 = time.monotonic()
                if not lw.schritt(untergrenze=lw.erster_schritt if e.quelle == "partition" else 0):
                    break
                gemeldet = self._stellen_melden(e, *gemeldet)
                jetzt = time.monotonic()
                fertig, gesamt = lw.arbeit()
                messung.append((jetzt, lw.stat["umgewandelt"], fertig))
                while jetzt - messung[0][0] > 120:
                    messung.popleft()
                dt, arbeit = jetzt - messung[0][0], fertig - messung[0][2]
                if dt > 3 and arbeit > 0:
                    e.tempo, e.rest = (lw.stat["umgewandelt"] - messung[0][1]) / dt, (gesamt - fertig) / arbeit * dt
                if jetzt - lw.stat["letzte_io"] < 1:          # Windows arbeitet gerade darauf: Es bekommt die Hälfte der Zeit
                    stop.wait(min(jetzt - t0, 1.0) * (4 if sanft else 1))
            e.info = lw.info()
            z = lw.kopf.get("zustand")
            if not stop.is_set() and (z == "klar" or (z == "entschluesseln" and lw.grenze <= lw.erster_schritt)):
                e.meldung = "entschluesselt"
                self.log(f"{e.name}: entschlüsselt – zum Abschluss wird nur noch der Anfang zurückgewandelt")
            elif lw.kopf.get("zustand") == "fertig":
                self.log(f"{e.name}: vollständig verschlüsselt")
        except OSError as ex:                             # Kabel, Strom, defekte Platte: Es geht nichts verloren, der Schritt steht im Journal
            self.log(f"Umwandlung angehalten: {ex}")
            e.fehler = _t("Umwandlung angehalten: Die Festplatte antwortet nicht richtig. Es ist nichts verloren. Bitte Kabel und Strom der "
                          "Festplatte prüfen, dann „Umwandlung fortsetzen“ drücken. Kommt das öfter, geht die Festplatte vielleicht kaputt – "
                          "dann bitte zuerst wichtige Dateien woanders sichern.")
        except Exception as ex:
            e.fehler = _t(f"Umwandlung angehalten: {ex}")
            self.log(e.fehler)

    # ------------------------------------------------------------------ Anlegen
    @property
    def fs_standard(self) -> str:
        """Dateisystem für neue Laufwerke: Windows NTFS, Linux ext4 (kennt Rechte, Links und jeden Dateinamen)."""
        return "ext4" if self.linux else "NTFS"

    @staticmethod
    def _schutz(schutz, zusatz: bool = False) -> tuple:
        """(3.9.7) Wie das neue Laufwerk aufgeht → (Schlüsselplätze, Format).
           dict = Schlüsselbund (s1_master, s2_master, s3_master, extra) → Format 3: S1 → S2 → S3, alle Master nötig. zusatz: dazu die vier
           Zusatz-Schichten (Format 6).
           str  = Passwort → Format 1 (alte Art, eine Schicht) – wird abgelehnt, außer Tests schalten
                  kopf.ALTFORMAT_ANLEGEN ein (Grok B10)."""
        if isinstance(schutz, dict):
            name = str(schutz.get("name") or "").strip()
            return [("bund", schutz, ("Schlüsselbund " + name).strip() if name else "Schlüsselbund")], K.FORMAT_MEHR if zusatz else K.FORMAT
        return [("passwort", schutz, "Passwort")], 1

    def neu_container(self, pfad: str, groesse: int, name: str, schutz, gruendlich: bool = False,
                      fs: str = "", wunsch: str = "", fortschritt=None, mit_wh: bool = True, extra: dict = None, sichern=None, zusatz: bool = False) -> tuple:
        """zusatz: mit den vier Zusatz-Schichten. sichern(Text): bekommt den Wiederherstellungsschlüssel, BEVOR irgendetwas angelegt ist. Wirft es, bleibt alles, wie es war."""
        say = fortschritt or self.log
        fs = fs or self.fs_standard
        pfad = os.path.abspath(pfad)
        groesse -= groesse % (1 << 20)
        mit_wh = self._wh(mit_wh, sichern)
        say("Container-Datei wird angelegt …")
        T.container_anlegen(pfad, groesse)
        try:
            e = Eintrag("container", pfad=pfad)
            t = e.traeger_oeffnen(); T.allein(t)
            plaetze, fmt = self._schutz(schutz, zusatz)
            e.lw, wh = Laufwerk.anlegen(t, name, plaetze, "verschluesseln" if gruendlich else "fertig",
                                        dict({"art": "container", "fs": fs}, **(extra or {})), kdf=self.kdf,
                                        mit_wh=mit_wh, fmt=fmt, karte=self._alles_leer(t) if gruendlich else None)
            e.info = e.lw.info(); lwbunde.merken(e.uuid, name, schutz)
        except Exception:
            try:
                if e.t:
                    e.t.close()
                os.remove(pfad)
            except OSError:
                pass
            raise
        self.container_merken(pfad)
        with self.lock:
            self.eintraege.append(e)
        # gleich einbinden: Windows mit Buchstabe und Dateisystem, Linux unter /media (ohne pkexec: nur die Platte, Befehle)
        say("Windows bindet das Laufwerk ein und formatiert es …" if self.anbinden else
            "Linux bindet das Laufwerk ein und formatiert es …" if self.linux else "Platte wird bereitgestellt …")
        try:
            self.einbinden(e, wunsch=wunsch, formatieren=fs, label=name)
        except Exception:                             # z. B. Passwort-Frage abgebrochen: Es ist noch nichts darin, und den
            self.log("Abgebrochen – der neue, leere Container wird wieder entfernt")   # Wiederherstellungsschlüssel hat noch niemand gesehen
            self._container_weg(e)
            raise
        return e, wh

    @staticmethod
    def _wh(mit_wh, sichern):
        """Wiederherstellungsschlüssel würfeln und gleich sichern lassen → sein Text (oder unverändert mit_wh, wenn niemand sichert)."""
        if not mit_wh or sichern is None:
            return mit_wh
        text = K.wh2_neu()
        sichern(text)
        return text

    @staticmethod
    def _alles_leer(t) -> bytes:
        """Belegungskarte eines neuen Laufwerks: Nichts muss gerettet werden, „gründlich“ überschreibt alles mit Zufall."""
        return bytes(-(-K.aufteilung(t.size, t.bs)["daten"] * t.bs // K.CHUNK))

    def _einrichten(self, disk: int, part: int, p: dict, dk: dict, name: str, schutz, zustand: str, extra: dict,
                    sperre, groesse: int, bs: int, say, mit_wh=True, karte=None, gruendlich: bool = True, stand: dict = None,
                    zusatz: bool = False) -> tuple:
        """Tropfen-Kopf auf eine Partition schreiben – ALLES über den gesperrten Volume-Griff (Windows erlaubt das
           Schreiben nur dort, solange es die Partition kennt). Der Anfang wird noch unter der Sperre unlesbar gemacht:
           beim Umwandeln verschlüsselt, bei „neu“ mit Zufall oder verschlüsselten Nullen überschrieben. Danach kann Windows die
           Partition nach dem Lösen der Sperre nicht mehr als NTFS einhängen. Gibt (Hauptschlüssel, Wiederherstellungs-
           schlüssel) zurück – beim Umwandeln legt es beides in stand ab, sobald der Inhalt selbst angefasst wird: Ab da gibt es kein
           Zurück zu NTFS."""
        from tropfen.laufwerk import traeger as T
        from tropfen.laufwerk import windows as W
        wege = [T.GriffTraeger(sperre.h, bs, groesse)]
        for pfad, base in ((W.disk_pfad(disk), p["Offset"]), (W.part_pfad(disk, part), 0)):
            try:
                wege.append(T.oeffnen(pfad, bs=bs, base=base, size=groesse))
            except OSError as ex:
                if getattr(ex, "errno", None) != 21:      # 21 „Gerät nicht bereit“: normal, solange gesperrt ist
                    self.log(f"Hinweis: {pfad} nicht offen ({ex})")
        tv = T.Mehrweg(wege, self.log)
        try:
            # Weg vorher prüfen: 4 KiB aus dem (freien) Verwaltungsbereich lesen und unverändert zurückschreiben
            probe = groesse - K.HDR
            tv.write(probe, tv.read(probe, 4096))
            self.log(f"Einrichtung schreibt über: {tv.wege[tv.aktiv].name}")
            plaetze, fmt = self._schutz(schutz, zusatz)
            lw, wh = Laufwerk.anlegen(tv, name, plaetze, zustand, extra, kdf=self.kdf, mit_wh=mit_wh, fmt=fmt, karte=karte,
                                      gruendlich=gruendlich)
            lwbunde.merken(lw.kopf["uuid"], name, schutz)
            if stand is not None and extra.get("umgewandelt"): stand.update(master=lw.master, wh=wh)
            if zustand == "verschluesseln":
                say("Anfang (mit dem Bootsektor) wird verschlüsselt …")
                lw.schritt()
            else:                                 # neu & schnell: alten Bootsektor unlesbar machen (verschl. Nullen)
                n = lw.erster_schritt
                lw.schreiben(lw.lay["pad"], bytes(n * bs))
            lw.flush()
            return lw.master, wh
        finally:
            for w in tv.wege[1:]:
                w.close()

    def _uebernehmen(self, disk: int, part: int, p: dict, dk: dict, name: str, schutz, zustand: str,
                     extra: dict, erzwingen: bool, say, pruefen=None, mit_wh: bool = True,
                     muss_sperren: bool = False, gruendlich: bool = True, sichern=None, zusatz: bool = False) -> tuple:
        """Gemeinsamer Ablauf für „umwandeln“ und „neu“: sperren → Buchstabe weg → Kopf + Anfang über den Griff →
           Sperre lösen → Typ „Tropfen“ + versteckt → über Tropfen einbinden.
           pruefen(Träger): letzte Prüfung unter der Sperre, gibt die Belegungskarte zurück (None = alles umwandeln).
           sichern(Text): Wiederherstellungsschlüssel ablegen, bevor das erste Byte geschrieben wird."""
        from tropfen.laufwerk import traeger as T
        from tropfen.laufwerk import windows as W
        bs = dk.get("LBS") or 512
        S = int(p["Size"])
        if not p.get("VolPfad"):
            raise W.WinFehler("Windows meldet für diese Partition kein Laufwerk – sie lässt sich nicht sperren.")
        alt = W.partition_info(disk, part)
        say("Laufwerk wird gesperrt …")
        try:
            sperre = W.Gesperrt(p["VolPfad"], erzwingen=erzwingen, muss_sperren=muss_sperren)
        except W.LaufwerkBenutzt as ex:            # (3.9.7) der Fenster-Teil fragt nach (wer benutzt es, übernehmen?)
            ex.pfad = (p.get("Letter") + ":") if p.get("Letter") else ex.pfad
            raise
        if sperre.gesperrt and sperre.erzwungen:
            self.log(f"Erst nach dem erzwungenen Abmelden gesperrt ({sperre.versuche} Versuche) – wie chkdsk /X")
        elif sperre.gesperrt:
            self.log(f"Gesperrt nach {sperre.versuche} Versuch(en)")
        else:
            self.log(f"Nicht sperrbar nach {sperre.versuche} Versuchen – Laufwerk erzwungen abgemeldet")
        master, stand, fehler = None, {}, None
        try:
            if W.geraet_von(sperre.h) != (disk, part):       # der gesperrte Griff sagt selbst, auf welcher Platte er liegt
                raise W.ZielWeg("Windows meldet das gewählte Laufwerk jetzt an einer anderen Stelle. Tropfen hat nichts angefasst. Bitte "
                                "„Liste neu einlesen“ und noch einmal auswählen.")
            if not sperre.dasd():
                self.log("Hinweis: erweiterter Zugriff (DASD) nicht bestätigt")
            if p.get("Letter"):
                try:
                    W.buchstabe_entfernen(disk, part, p["Letter"])
                except W.WinFehler as ex:
                    self.log(f"Hinweis: Buchstabe {p['Letter']}: nicht entfernt ({ex})")
            karte = pruefen(T.GriffTraeger(sperre.h, bs, S)) if pruefen else None
            extra = dict(extra, orig_typ=alt["typ"], orig_stil=alt["stil"], orig_attr=alt.get("attr", 0))
            mit_wh = self._wh(mit_wh, sichern)
            master, wh = self._einrichten(disk, part, p, dk, name, schutz, zustand, extra, sperre, S, bs, say, mit_wh, karte, gruendlich, stand, zusatz)
        except Exception as ex:
            if not stand:                          # am Inhalt ist noch nichts geändert: alles wieder wie vorher
                sperre.close()
                if p.get("Letter"):
                    try:
                        W.buchstabe_setzen(disk, part, p["Letter"])
                    except Exception as ex2:
                        self.log(f"Hinweis: Buchstabe {p['Letter']}: nicht zurückgesetzt ({ex2})")
                raise
            # Mitten im ersten Schritt gestört: Der Anfang kann schon verschlüsselt sein. Als normales Laufwerk dürfte Windows es nie mehr
            # zeigen (es böte an, es zu formatieren). Es wird ein Tropfen-Laufwerk; beim Entsperren macht das Journal den Schritt zu Ende.
            fehler, master, wh = ex, stand["master"], stand["wh"]
        sperre.close()
        try:
            W.tropfen_typ(disk, part, alt)
            self.log("Partition als Tropfen-Laufwerk gekennzeichnet (versteckt)")
        except Exception as ex:                    # Laufwerk geht trotzdem; Tropfen findet es auch ohne den Typ
            self.log(f"Hinweis: Partitionstyp nicht gesetzt ({ex})")
        e = Eintrag("partition", disk=disk, part=part, offset=p["Offset"], groesse=S, bs=bs)
        try:
            e.lw = Laufwerk(e.traeger_oeffnen(log=self.log))
            e.lw.mit_schluessel(master)
        except Exception as ex:
            if not stand:
                raise
            fehler = fehler or ex
        with self.lock:
            self.eintraege.append(e)
        if fehler is not None:
            if e.lw is not None:
                e.lw.sperren()
            self._lesen(e)
            raise W.Angefangen(f"Die Festplatte hat beim ersten Schritt einen Fehler gemeldet ({fehler}). Es ist nichts verloren. Das Laufwerk steht "
                               "jetzt gesperrt in der Liste. Bitte Kabel und Strom der Festplatte prüfen und es dann entsperren, Tropfen macht genau "
                               "dort weiter.", e) from fehler
        e.info = e.lw.info()
        return e, wh

    def _gleich_einbinden(self, e: Eintrag, wh: str, **kw) -> tuple:
        """Letzter Schritt nach dem Einrichten. Geht nur er schief, ist das Laufwerk trotzdem schon verschlüsselt: gesperrt in der Liste lassen."""
        from tropfen.laufwerk import windows as W
        try:
            self.einbinden(e, **kw)
        except Exception as ex:
            self.wandler_stop(e)
            e.lw.sperren()
            e.info = e.lw.info()
            raise W.Angefangen(f"Das Laufwerk ist jetzt ein Tropfen-Laufwerk, aber Windows konnte es noch nicht einbinden ({ex}). Es ist nichts "
                               "verloren. Es steht gesperrt in der Liste, bitte dort „Entsperren…“ drücken.", e) from ex
        return e, wh

    def neu_partition(self, ken: dict, name: str, schutz, gruendlich: bool = False, fs: str = "NTFS",
                      fortschritt=None, mit_wh: bool = True, sichern=None, zusatz: bool = False) -> tuple:
        """Partition oder ganzen Datenträger (ken: windows.kennung) NEU als Tropfen-Laufwerk – alles darauf wird gelöscht."""
        from tropfen.laufwerk import windows as W
        say = fortschritt or self.log
        dk, p = W.finden(ken, W.inventar())
        buchstabe = next((x["Letter"] for x in ([p] if p else dk["Teile"]) if x.get("Letter")), "")
        if dk.get("IsBoot") or dk.get("IsSystem"):
            raise W.WinFehler("Dieser Datenträger enthält Windows – das geht nicht.")
        if p is None:
            if any(x.get("System") for x in dk["Teile"]):
                raise W.WinFehler("Auf diesem Datenträger liegt eine System-Partition.")
            if any(e.eingebunden and e.quelle == "partition" and e.disk == dk["Number"] for e in self.eintraege):
                raise W.WinFehler("Auf diesem Datenträger ist ein Tropfen-Laufwerk offen. Bitte zuerst sperren.")
            mit_wh, sichern = self._wh(mit_wh, sichern), None              # vor dem Löschen: Geht das Speichern nicht, bleibt alles, wie es war
            say("Datenträger wird geleert …")
            for x in dk["Teile"]:
                if x.get("VolPfad"):
                    sperre = W.Gesperrt(x["VolPfad"], erzwingen=True)
                    hier = W.geraet_von(sperre.h)[0]
                    sperre.close()
                    if hier != dk["Number"]:
                        raise W.ZielWeg("Windows meldet das gewählte Laufwerk jetzt an einer anderen Stelle. Tropfen hat nichts angefasst. Bitte "
                                        "„Liste neu einlesen“ und noch einmal auswählen.")
            nr = W.datentraeger_leeren(dk, "GPT")
            time.sleep(1)
            platte = [(x, y) for x in W.inventar()["disks"] if x["Number"] == dk["Number"] and W.kennung(x)["platte"][:4] == ken["platte"][:4]
                      for y in x["Teile"] if y["Nr"] == nr]
            if len(platte) != 1:
                raise W.ZielWeg("Windows zeigt den geleerten Datenträger nicht mehr an. Bitte „Liste neu einlesen“ und noch einmal versuchen.")
            dk, p = platte[0]
        if p.get("System") or p.get("Tropfen"):
            raise W.WinFehler("Diese Partition geht nicht (sie gehört zu Windows oder ist schon ein Tropfen-Laufwerk).")
        e, wh = self._uebernehmen(dk["Number"], p["Nr"], p, dk, name, schutz, "verschluesseln" if gruendlich else "fertig",
                                  {"art": "partition", "fs": fs}, True, say, self._alles_leer if gruendlich else None, mit_wh=mit_wh, sichern=sichern,
                                  zusatz=zusatz)
        say("Windows bindet das Laufwerk ein und formatiert es …")
        return self._gleich_einbinden(e, wh, wunsch=buchstabe, formatieren=fs, label=name)

    # ------------------------------------------------------------------ Geheimfach
    def fach_platz(self, e: Eintrag) -> int:
        """So groß kann ein Geheimfach in diesem offenen Laufwerk höchstens werden (Byte). Ist es eingebunden, wird es dafür getrennt."""
        with self.lock:
            if e.lw is None or not e.lw.offen or e.fach:
                raise K.KopfFehler("Erst entsperren")
            if e.eingebunden:
                self.trennen(e, schluessel_behalten=True)
            return G.belegung(e.lw).hoechstens

    def fach_anlegen(self, e: Eintrag, groesse: int, bund: dict, zusatz: bool = False, mit_wh: bool = True, sichern=None, fs: str = "", fortschritt=None,
                     abbruch=None) -> tuple:
        """Geheimfach im freien Platz eines offenen Laufwerks (exFAT, FAT32) anlegen und gleich öffnen → (Eintrag, Wiederherstellungsschlüssel).
           Steht mit Absicht nirgends im Protokoll. fortschritt(erledigt, gesamt) in Byte, solange der freie Platz mit Zufall gefüllt wird."""
        with self.lock:
            hoechstens = self.fach_platz(e)
            if groesse > hoechstens:
                raise G.FachFehler("So viel Platz ist am Ende des Laufwerks nicht frei.")
            if self.auto_hat(e):                          # sonst ginge immer der äußere Teil von selbst auf, und das Fach wäre nicht zu erreichen
                self.auto_aus(e)
            wh, fs = self._wh(mit_wh, sichern), fs or self.fs_standard
            wh = wh if isinstance(wh, str) else K.wh2_neu() if wh else ""
            aussen = e.lw
            fach = G.anlegen(aussen, groesse, bund, self.kdf, zusatz, wh, fortschritt=fortschritt, abbruch=abbruch, fs=fs)
            aussen.sperren()
            e.aussen, e.lw, e.info = aussen, fach, fach.info()
            self.einbinden(e, formatieren=fs, label=e.name)
            return e, wh

    def fach_loeschen(self, e: Eintrag):
        """Das offene Geheimfach für immer löschen; sein Platz gehört wieder dem äußeren Laufwerk."""
        with self.lock:
            if not e.fach:
                raise K.KopfFehler("Gerade ist kein Geheimfach offen.")
            if e.eingebunden:
                self.trennen(e, schluessel_behalten=True)
            e.lw.loeschen()
            self.zusperren(e)

    def tempo_krypto(self, bs: int = 512, zusatz: bool = False) -> float:
        """So schnell verschlüsselt dieser Rechner (Byte je Sekunde, gemessen)."""
        from tropfen.laufwerk.xts import Kaskade
        k = Kaskade(K.master_neu(K.FORMAT_MEHR if zusatz else K.FORMAT), bs)
        probe = os.urandom(4 << 20 if k.kern is not None else 256 << 10)
        k.encrypt(probe, 0)                                   # einmal warm laufen (Tabellen, Fäden)
        t0 = time.perf_counter()
        for _ in range(3):
            k.encrypt(probe, 0)
        return 3 * len(probe) / (time.perf_counter() - t0)

    def dauer_schaetzen(self, dk: dict, p: dict = None, neu: bool = False, zusatz: bool = False) -> dict:
        """Ungefähr, wie lange das Verschlüsseln dauert: kurz vom Laufwerk lesen (nur lesen) und die Verschlüsselung messen. p None = ganzer
           Datenträger, neu = alles darauf wird gelöscht. Rückgabe in Byte und Sekunden: {belegt, groesse, schnell, gruendlich}."""
        from tropfen.laufwerk import windows as W
        p = p or {"Offset": 0, "Size": dk["Size"]}
        bs, groesse = dk.get("LBS") or 512, int(p["Size"])
        lesen, sprung = W.tempo_messen(dk["Number"], p["Offset"], groesse)
        krypto = self.tempo_krypto(bs, zusatz)
        lesen *= 0.8                                  # innen ist eine Festplatte langsamer als außen, Schreiben langsamer als Lesen
        frei = groesse if neu else int(p.get("Frei") or 0)
        voll = 3 * K.CHUNK / lesen + K.CHUNK / krypto + 6 * sprung      # lesen, ins Journal, an seine Stelle; dazwischen hin und her
        leer = K.CHUNK / lesen + sprung
        belegt = groesse - frei
        return {"belegt": belegt, "groesse": groesse, "schnell": belegt / K.CHUNK * voll,
                "gruendlich": belegt / K.CHUNK * voll + frei / K.CHUNK * leer}

    def umwandeln(self, ken: dict, name: str, schutz, fortschritt=None, mit_wh: bool = True, erzwingen: bool = False,
                  gruendlich: bool = False, sichern=None, zusatz: bool = False) -> tuple:
        """Vorhandenes NTFS-Laufwerk (ken: windows.kennung) OHNE Datenverlust verschlüsseln (wie BitLocker). Das Laufwerk ist danach sofort
           wieder benutzbar, die Verschlüsselung läuft im Hintergrund.
           gruendlich: auch den freien Platz unlesbar machen (alte Reste gelöschter Dateien), sonst nur den belegten. Neues wird immer verschlüsselt.
           erzwingen=True (nach Rückfrage): ist das Laufwerk noch benutzt, wird es wie bei „chkdsk /X“ kurz abgemeldet
           und DANN exklusiv gesperrt – ohne echte Sperre wird nie umgewandelt (muss_sperren)."""
        from tropfen.laufwerk import ntfs as N
        from tropfen.laufwerk import traeger as T
        from tropfen.laufwerk import windows as W
        say = fortschritt or self.log
        dk, p = W.finden(ken, W.inventar())           # frisch gelesen: Die Nummern von vorhin können heute eine andere Platte meinen
        disk, part = dk["Number"], p["Nr"]
        if p.get("System"):
            raise W.WinFehler("Das Windows-Laufwerk (System) kann Tropfen nicht verschlüsseln – dafür BitLocker nehmen "
                              "und Tropfen als Container obendrauf.")
        if p.get("Tropfen"):
            raise W.WinFehler("Ist schon ein Tropfen-Laufwerk")
        if (p.get("BitLocker") or {}).get("an"):
            raise W.WinFehler("Auf diesem Laufwerk ist BitLocker an. Ohne Datenverlust geht Tropfen nur auf Laufwerken "
                              "ohne BitLocker. Für „Tropfen über BitLocker“ einen Container auf dem Laufwerk anlegen.")
        if (p.get("FS") or "").upper() != "NTFS":
            if p.get("FS"): raise W.WinFehler(f"Ohne Datenverlust geht es nur mit NTFS (hier: {p['FS']}).")
            raise W.WinFehler("Ohne Datenverlust geht es nur mit NTFS (hier ist kein Dateisystem).")
        if p.get("Letter") and os.path.exists(p["Letter"] + ":\\pagefile.sys"):
            raise W.WinFehler("Auf dem Laufwerk liegt die Auslagerungsdatei von Windows.")
        bs = dk.get("LBS") or 512
        S = int(p["Size"])
        if S < 2 * K.META + K.MIN_DATA:
            raise W.WinFehler("Zu klein (mindestens 80 MiB)")
        try:
            defekt = bool(p.get("VolPfad")) and W.fehlerhaft(p["VolPfad"])
        except OSError as ex:
            self.log(f"Hinweis: {ex}")
            defekt = False
        if defekt:
            raise W.WinFehler("Das Dateisystem auf diesem Laufwerk hat Fehler. Bitte zuerst reparieren lassen: im Explorer Rechtsklick auf "
                              "das Laufwerk → Eigenschaften → Tools → „Prüfen“ (oder als Administrator chkdsk mit /F). Danach nochmal "
                              "verschlüsseln. Es wurde nichts verändert.")
        ziel = S - K.META
        # 1) Platz für die Verwaltung schaffen: Dateisystem um 32 MiB verkleinern, Partition wieder auf alte Größe
        with T.oeffnen(W.disk_pfad(disk), bs=bs, base=p["Offset"], size=S, nur_lesen=True) as tr:
            belegt = W.ntfs_sektoren(tr) * bs
        if belegt == 0:
            raise W.WinFehler("Kein NTFS am Anfang der Partition gefunden")
        if belegt > ziel:                             # sonst war es beim letzten Versuch („wird benutzt“) schon so weit
            if int(p.get("Frei") or 0) < K.META + (64 << 20):
                raise W.WinFehler("Zu wenig freier Platz (mindestens 96 MiB frei nötig)")
            say("Dateisystem wird um 32 MiB verkleinert …")
            W.verkleinern(disk, part, ziel)
            kurz = W.partition_info(disk, part)["laenge"]
            if kurz > ziel or kurz < ziel - (16 << 20):
                raise W.WinFehler(f"Verkleinern hat nicht wie erwartet geklappt ({kurz} statt {ziel} Byte)")
            W.partition_wachsen(disk, part, S - kurz)                 # nur der Eintrag wächst, NTFS bleibt kleiner
            neu = W.partition_info(disk, part)
            with T.oeffnen(W.disk_pfad(disk), bs=bs, base=p["Offset"], size=S, nur_lesen=True) as tr:
                belegt = W.ntfs_sektoren(tr) * bs
            if neu["laenge"] != S or neu["offset"] != p["Offset"] or belegt > ziel:
                raise W.WinFehler("Platz für die Verwaltung konnte nicht geschaffen werden (Partition unverändert lassen "
                                  "und Datenträgerverwaltung prüfen).")

        # Was ist belegt? Leere Stücke müssen nicht gerettet werden (volume.py, Belegungskarte). Drei Quellen: Windows (jetzt, solange es das
        # Laufwerk noch kennt), dann unter der Sperre von der Platte die Belegungstabelle und jede einzelne Datei (ntfs.py). Leer ist nur,
        # was alle leer nennen. Fehlt eine oder passen sie nicht zusammen, wird einfach alles umgewandelt – das dauert nur länger.
        daten, windows = K.aufteilung(S, bs)["daten"] * bs, None
        try:
            schatten = W.schattenkopien(p["VolPfad"])
            if schatten:
                say("Auf dem Laufwerk liegen Schattenkopien (ältere Fassungen von Dateien). Damit sie heil bleiben, wird auch der freie "
                    "Platz umgewandelt – das dauert länger.")
            else:
                windows = W.belegung_eingehaengt(p["VolPfad"], daten, K.CHUNK)
        except (N.Unklar, OSError, W.WinFehler) as ex:
            self.log(f"Hinweis: Belegung laut Windows unklar ({ex})")

        def pruefen(tv):
            if W.ntfs_sektoren(tv) * bs > ziel:
                raise W.WinFehler("NTFS reicht in den Verwaltungsbereich – abgebrochen, nichts verändert")
            if windows is None:
                return None
            say("Tropfen liest, wo Dateien liegen …")
            try:
                platte, fehlten = N.belegung(tv, daten, K.CHUNK)
            except N.Unklar as ex:
                self.log(f"Hinweis: Belegung auf der Platte unklar ({ex}) – alles wird umgewandelt")
                return None
            karte = bytearray(a | b for a, b in zip(platte, windows))
            anders = karte.count(1) - platte.count(1)         # seit eben gelöscht: wenige. Viele heißt, eine Quelle ist falsch gelesen
            if anders > 64 + platte.count(1) // 20:
                self.log(f"Hinweis: Windows und Platte nennen verschiedene Belegungen ({anders} Stücke) – alles wird umgewandelt")
                return None
            self.log(f"Belegt: {karte.count(1)} von {len(karte)} Stücken zu 16 MiB")
            if fehlten:
                self.log(f"Hinweis: {fehlten} Stücke mit Dateien standen nicht in der Belegungstabelle – bitte einmal chkdsk laufen lassen")
            return karte

        # 2) sperren, Kopf + Anfang über den gesperrten Griff, dann Typ „Tropfen“ (versteckt) und über Tropfen einbinden
        try:
            e, wh = self._uebernehmen(disk, part, p, dk, name, schutz, "verschluesseln",
                                      {"art": "partition", "fs": "NTFS", "buchstabe": p.get("Letter", ""), "umgewandelt": True},
                                      erzwingen, say, pruefen, mit_wh=mit_wh, muss_sperren=True, gruendlich=gruendlich, sichern=sichern,
                                      zusatz=zusatz)
        except (W.LaufwerkBenutzt, W.Angefangen):     # benutzt: das Fenster fragt nach und versucht es gleich noch einmal
            raise
        except Exception:
            self.umwandeln_absagen(ken)
            raise
        say("Laufwerk wird über Tropfen wieder eingebunden …")
        return self._gleich_einbinden(e, wh, wunsch=p.get("Letter", ""))

    def umwandeln_absagen(self, ken: dict):
        """Doch nicht umgewandelt: Das Dateisystem bekommt die 32 MiB zurück, die schon für Tropfen frei gemacht waren."""
        from tropfen.laufwerk import windows as W
        try:
            dk, p = W.finden(ken, W.inventar())
            S = int(p["Size"])
            with T.oeffnen(W.disk_pfad(dk["Number"]), base=p["Offset"], size=S, nur_lesen=True) as tr:
                belegt = W.ntfs_sektoren(tr) * tr.bs              # 0: kein NTFS mehr am Anfang – dann ist es schon umgewandelt
            if p.get("Letter") and 0 < belegt <= S - K.META:
                W.dateisystem_erweitern(p["Letter"])
        except Exception as ex:
            self.log(f"Hinweis: {ex}")

    # ------------------------------------------------------------------ (3.9.7) Ordner wie BitLocker
    def ordner_wurzel(self, e: Eintrag) -> str:
        """Wo der Inhalt der (als Laufwerk) eingebundenen Tropfen-Platte gerade zu sehen ist."""
        if e.buchstabe:
            return e.buchstabe + ":\\"
        if e.platte is not None and e.platte.pfad:
            return e.platte.pfad
        raise K.KopfFehler("Die Tropfen-Platte hat keinen Laufwerksbuchstaben bekommen – bitte in der "
                           "Datenträgerverwaltung nachsehen.")

    def _ordner_frei(self, e: Eintrag):
        """Vor dem Entsperren: alter Bereitstellungspunkt (nach Absturz), Hinweis und Schreibschutz weg; leer?"""
        from tropfen.laufwerk import ordner as O
        from tropfen.laufwerk import windows as W
        o = e.ordner
        if self.linux:
            if os.path.islink(o):
                raise O.OrdnerFehler(f"Statt des Ordners liegt hier ein Link: {o}. Bitte den Link wegnehmen, dann nochmal "
                                     "entsperren – der Ordner entsteht neu.")
            if os.path.ismount(o):
                raise O.OrdnerFehler(f"Im Ordner {o} ist schon ein Laufwerk eingehängt – bitte erst dort aushängen.")
        else:
            try:
                if W.bereitstellung_weg(o):
                    self.log(f"{o}: alter Bereitstellungspunkt entfernt (Tropfen war nicht sauber beendet)")
            except W.WinFehler as ex:
                self.log(f"Hinweis: {ex}")
        os.makedirs(o, exist_ok=True)               # Ordner gelöscht/umbenannt? An derselben Stelle neu anlegen
        O.hinweis_entfernen(o)
        if not O.ist_leer(o):
            fremd = sorted(os.listdir(o))
            self._ordner_hinweis(e)
            raise O.OrdnerFehler(f"Im gesperrten Ordner {o} liegen Dateien, die nicht in den Tropfen-Ordner gehören. "
                                 "Bitte woanders hin verschieben, dann nochmal entsperren:", fremd)

    def _ordner_hinweis(self, e: Eintrag):
        """Gesperrt: Hinweis-Datei, Schloss-Symbol, Schreibschutz (nur wenn der Ordner fertig umgewandelt ist)."""
        from tropfen.laufwerk import ordner as O
        if not e.ordner or (e.lw is not None and e.lw.kopf.get("ordner_zustand", "fertig") != "fertig"):
            return
        try:
            if self.linux and os.path.islink(e.ordner):      # nichts durch einen fremden Link hindurch schreiben
                return
            O.hinweis_setzen(e.ordner, e.pfad)
        except Exception as ex:
            self.log(f"Hinweis im gesperrten Ordner nicht gesetzt: {ex}")

    def ordner_aufraeumen(self):
        """Beim Start: gesperrte Tropfen-Ordner in Ordnung bringen (verwaister Bereitstellungspunkt nach einem Absturz,
           fehlender Hinweis)."""
        if not self.selbst:
            return
        from tropfen.laufwerk import windows as W
        for e in list(self.eintraege):
            if not e.ordner or e.eingebunden or e.lw is None or e.lw.kopf.get("ordner_zustand", "fertig") != "fertig":
                continue
            self._nachziehen(e)
            if not os.path.isdir(e.ordner):               # verschoben oder gelöscht: nicht neu anlegen, erst beim Entsperren
                continue
            if self.linux:
                if os.path.ismount(e.ordner):             # dort hängt etwas anderes: nicht hineinschreiben
                    continue
            else:
                try:
                    if W.bereitstellung_weg(e.ordner):
                        self.log(f"{e.ordner}: alter Bereitstellungspunkt entfernt")
                except W.WinFehler as ex:
                    self.log(f"Hinweis: {ex}")
            self._ordner_hinweis(e)

    def ordner_verschluesseln(self, ordner: str, name: str, schutz, groesse: int = 0, mit_wh: bool = True,
                              fortschritt=None, sichern=None, zusatz: bool = False) -> tuple:
        """Ordner an seinem Platz verschlüsseln (wie BitLocker). Rückgabe (Eintrag, Wiederherstellungsschlüssel).
           Bis zum Löschen der Originale ist nichts verändert – geht vorher etwas schief, verschwindet der neue
           Container wieder. Bleiben Originale übrig (offen, gerade verändert), kommt O.OrdnerRest: der Container
           bleibt (Zustand „kopiert“) und ordner_fertig() macht später weiter. Linux ohne pkexec: nur Container +
           Ziel, den Rest machen die angezeigten Befehle."""
        from tropfen.laufwerk import ordner as O
        say = fortschritt or self.log
        say("Ordner wird geprüft …")
        info = O.pruefen(ordner, [x.ordner for x in self.eintraege if x.ordner])
        groesse = max(int(groesse or 0), O.vorschlag_groesse(info))
        frei = shutil.disk_usage(os.path.dirname(info["pfad"])).free
        if frei < groesse + (64 << 20):
            raise O.OrdnerFehler(f"Zu wenig Platz: der Tropfen-Ordner braucht {groesse >> 20} MiB, frei sind "
                                 f"{frei >> 20} MiB.")
        say(f"{info['dateien']} Dateien ({info['bytes'] >> 20} MiB) – Tropfen-Container mit {groesse >> 20} MiB "
            "wird angelegt …")
        extra = {"art": "ordner", "ordner": info["pfad"], "ordner_zustand": "neu" if self.selbst else "fertig",
                 "dateien": info["dateien"] + info["ordner"]}
        e, wh = self.neu_container(info["container"], groesse, name, schutz, gruendlich=False, fortschritt=say,
                                   mit_wh=mit_wh, extra=extra, sichern=sichern, zusatz=zusatz)
        if self.anbinden:
            from tropfen.laufwerk import windows as W
            try:
                W.attribute(info["container"], setzen=O.FA_HIDDEN)      # liegt neben dem Ordner – nicht im Weg
            except OSError:
                pass
        if not self.selbst:                           # Linux ohne pkexec: Befehle (kopieren, vergleichen, einhängen)
            if e.lw.kopf.get("ordner_zustand") == "neu":    # erst beim Einbinden zeigte sich: kein Passwort-Fenster
                e.lw.kopf_setzen(ordner_zustand="fertig")
                e.info = e.lw.info()
            return e, wh
        try:
            self.ordner_fertig(e, say)
        except O.OrdnerRest as ex:
            ex.eintrag = e
            raise
        except Exception:
            if e.lw is not None and e.lw.kopf.get("ordner_zustand") == "neu":
                self.log("Abgebrochen, bevor etwas gelöscht wurde – der neue Container wird wieder entfernt")
                self._container_weg(e)
            raise
        return e, wh

    def ordner_fertig(self, e: Eintrag, fortschritt=None):
        """Inhalt (noch einmal) in den Container bringen, jede Datei vergleichen, Originale löschen und den Ordner
           entsperrt zeigen. Darf beliebig oft laufen (z. B. nachdem eine offene Datei geschlossen wurde)."""
        from tropfen.laufwerk import ordner as O
        say = fortschritt or self.log
        o = e.ordner
        if e.lw is None or not e.lw.offen:
            raise PermissionError("Erst entsperren")
        if e.eingebunden and e.vordner:
            return                                    # schon fertig und im Ordner
        if not e.eingebunden:
            self.einbinden(e, als_laufwerk=True)
        ziel = self.ordner_wurzel(e)
        dateien, ordner = O.bestand(o)
        say(f"{len(dateien)} Dateien werden in den Tropfen-Ordner kopiert …")
        self._auf(e).kopieren(o, ziel, say)
        # Einmal ab- und wieder anmelden: Erst so liest der Vergleich wirklich aus dem verschlüsselten Container und nicht bloß
        # aus dem Zwischenspeicher des Systems. Danach werden schließlich die Originale gelöscht.
        self._kurz_weg(e, erzwingen=True)
        self.einbinden(e, als_laufwerk=True)
        ziel = self.ordner_wurzel(e)
        say("Jede Datei wird verglichen (SHA-256) …")
        falsch = self._auf(e).vergleichen(o, ziel, dateien, ordner, say)
        if falsch:
            raise O.OrdnerFehler("Beim Vergleichen waren Dateien anders – es wurde NICHTS gelöscht:",
                                 [f"{r} ({g})" for r, g in falsch])
        e.lw.kopf_setzen(ordner_zustand="kopiert")
        self._kurz_weg(e)
        say("Alles gleich – die Originale werden gelöscht (nur unveränderte) …")
        rest = O.originale_loeschen(o, dateien, say)
        if rest:
            self._platte_ende(e)
            raise O.OrdnerRest("Ein paar Dateien sind noch im Ordner (offen oder gerade verändert) – sie sind NICHT "
                               "verloren. Bitte die Programme schließen und „Ordner fertig sperren“ klicken:",
                               [f"{r} ({g})" for r, g in rest])
        e.lw.kopf_setzen(ordner_zustand="fertig")
        e.info = e.lw.info()
        self.einbinden(e)
        say(f"Fertig: {o} ist jetzt ein Tropfen-Ordner (entsperrt).")

    @staticmethod
    def _auf(e: Eintrag):
        """Kopieren und Vergleichen auf dem eingebundenen Laufwerk: unter Linux in einem eigenen Prozess (arbeit.py)."""
        from tropfen.laufwerk import arbeit as A, ordner as O
        return A.Arbeiter() if e.platte is not None else O

    def _kurz_weg(self, e: Eintrag, erzwingen: bool = False):
        """Container kurz abmelden, Schlüssel behalten. Linux: nur aushängen – das Hilfsprogramm bleibt, sonst fragte Linux
           gleich noch einmal nach dem Passwort."""
        if e.platte is None:
            self.trennen(e, erzwingen=erzwingen, schluessel_behalten=True)
            return
        self.wandler_stop(e)
        e.platte.aushaengen(erzwingen)
        e.vpfad = e.vordner = ""
        e.lw.flush()

    def ordner_zurueck(self, e: Eintrag, fortschritt=None):
        """Ordnerschutz entfernen: Inhalt zurück in den normalen Ordner, jede Datei vergleichen – erst dann wird der
           Container gelöscht. Geht etwas schief, bleibt der Tropfen-Ordner unverändert."""
        from tropfen.laufwerk import ordner as O
        say = fortschritt or self.log
        self._nachziehen(e)
        o = e.ordner
        if e.lw is None or not e.lw.offen:
            raise PermissionError("Erst entsperren")
        if e.eingebunden:
            self._kurz_weg(e)
            o = e.ordner                              # vielleicht gerade erst als umbenannt erkannt
        if self.selbst:
            O.hinweis_entfernen(o)
        if not O.ist_leer(o):
            self._platte_ende(e)
            self._ordner_hinweis(e)
            raise O.OrdnerFehler(f"Im Ordner {o} liegen fremde Dateien – bitte erst woanders hin verschieben:",
                                 sorted(os.listdir(o)))
        self.einbinden(e, als_laufwerk=True)
        ziel = self.ordner_wurzel(e)
        dateien, ordner = self._auf(e).bestand(ziel)
        frei = shutil.disk_usage(o).free
        if frei < sum(g for g, _m in dateien.values()) + (64 << 20):
            self.trennen(e, schluessel_behalten=True)
            self._ordner_hinweis(e)
            raise O.OrdnerFehler("Zu wenig freier Platz auf dem Laufwerk, um den Inhalt zurückzuholen.")
        say(f"{len(dateien)} Dateien werden zurück in den Ordner kopiert …")
        self._auf(e).kopieren(ziel, o, say)
        say("Jede Datei wird verglichen (SHA-256) …")
        falsch = self._auf(e).vergleichen(ziel, o, dateien, ordner, say)
        if falsch:
            self.trennen(e, schluessel_behalten=True)
            raise O.OrdnerFehler("Beim Vergleichen waren Dateien anders – der Tropfen-Ordner (verschlüsselt) bleibt "
                                 "unverändert, nichts gelöscht:", [f"{r} ({g})" for r, g in falsch])
        say("Alles gleich – die Dateien werden fest auf den Datenträger geschrieben …")
        self._auf(e).sichern(o)                       # erst dann darf der Container weg (Stromausfall)
        self.trennen(e)
        self._container_weg(e)
        say(f"{o} ist wieder ein normaler Ordner – der verschlüsselte Container ist gelöscht.")

    def _container_weg(self, e: Eintrag):
        """Eigenen (Ordner-)Container trennen, vergessen und löschen."""
        if e.eingebunden:
            self.trennen(e, erzwingen=True)
        p = e.pfad
        self.container_merken(p, merken=False)
        self.auto_vergessen(e.uuid); lwbunde.vergessen(e.uuid)
        e.schliessen()
        with self.lock:
            if e in self.eintraege:
                self.eintraege.remove(e)
        if self.anbinden:
            from tropfen.laufwerk import windows as W
            try:
                W.attribute(p, loeschen=0x7)
            except OSError:
                pass
        try:
            geduldig(os.remove, p)
        except OSError as ex:
            self.log(f"Container {p} bleibt liegen: {ex}")

    # ------------------------------------------------------------------ Entfernen (Rückwandlung)
    def entfernen_starten(self, e: Eintrag):
        """Tropfen von einer Partition entfernen: im Hintergrund entschlüsseln (Laufwerk bleibt nutzbar). Wird es gerade erst verschlüsselt, geht
           es von dort aus zurück."""
        if e.fach:
            raise K.KopfFehler("Gerade ist das Geheimfach offen. Bitte sperren und mit dem Schlüsselbund für außen entsperren.")
        if e.quelle != "partition":
            raise K.KopfFehler("Container sind Dateien – einfach die Daten herauskopieren und die Datei löschen.")
        self.wandler_stop(e)
        try:
            e.lw.entschluesseln_starten(self._belegt(e))
            e.info = e.lw.info()
            e.pause.clear()
        finally:                                      # ging es nicht, läuft das Verschlüsseln eben weiter
            if e.eingebunden and e.lw.wandelt:
                self.wandler_start(e)

    def _belegt(self, e: Eintrag):
        """Belegungskarte eines eingebundenen Tropfen-Laufwerks (für „Tropfen entfernen“) oder None = alles umwandeln. Das Laufwerk ist
           dabei in Benutzung: Tropfen merkt sich ab jetzt jedes Schreiben, dann schreibt Windows alles weg und nennt die Belegung."""
        lw = e.lw
        if not (self.anbinden and e.eingebunden and e.vpfad) or lw.kopf.get("zustand") not in ("fertig", "verschluesseln"):
            return None
        from tropfen.laufwerk import windows as W
        try:
            if lw.lesen(lw.lay["pad"], 1)[3:11] != b"NTFS    " or W.schattenkopien(e.vpfad):    # auch BitLocker darauf: alles
                return None
            lw.karte_aufnehmen()
            return W.belegung_eingehaengt(e.vpfad, lw.lay["daten"] * lw.bs, K.CHUNK)
        except Exception as ex:                       # dann eben alles – daran soll das Entfernen nicht scheitern
            self.log(f"Hinweis: Belegung laut Windows unklar ({ex})")
            return None

    def entfernen_abschliessen(self, e: Eintrag):
        """Nach vollständiger Entschlüsselung: trennen, Verwaltung löschen, alten Partitionstyp zurück, NTFS wieder
           auf volle Größe. Danach ist es ein ganz normales Laufwerk."""
        from tropfen.laufwerk import windows as W
        z = e.lw.kopf.get("zustand")
        if not (z == "klar" or (z == "entschluesseln" and e.lw.grenze <= e.lw.erster_schritt)):
            raise K.KopfFehler("Noch nicht vollständig entschlüsselt")
        self.trennen(e, schluessel_behalten=True)
        while e.lw.schritt(0):                   # Anfang (Bootsektor) erst jetzt – Windows hat die Platte nicht mehr
            pass
        if e.lw.kopf.get("zustand") != "klar":
            raise K.KopfFehler("Entschlüsseln wurde nicht fertig")
        kopf = dict(e.lw.kopf)
        e.lw.verwaltung_loeschen()
        self.auto_vergessen(e.uuid); lwbunde.vergessen(e.uuid)
        self._umgezogen(e)
        e.schliessen()
        stil = kopf.get("orig_stil", "GPT")
        W.wiederherstellen(e.disk, e.part, {"typ": kopf.get("orig_typ", K.GPT_BASIC if stil == "GPT" else K.MBR_NTFS),
                                            "attr": kopf.get("orig_attr", 0), "stil": stil})
        with self.lock:
            if e in self.eintraege:
                self.eintraege.remove(e)
        time.sleep(2)
        try:
            vp = W.volume_pfad(e.disk, e.part)
            if vp:                                # falls noch „RAW“ eingehängt war: neu einhängen lassen (dann NTFS)
                W.Gesperrt(vp, erzwingen=True).close()
            letter = W.buchstabe_setzen(e.disk, e.part, kopf.get("buchstabe", ""))
            if letter and kopf.get("umgewandelt"):
                W.dateisystem_erweitern(letter)
            return letter
        except Exception as ex:
            self.log(f"Hinweis: {ex}")
            return ""
