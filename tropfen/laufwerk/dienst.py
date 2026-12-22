"""Verwaltung der Tropfen-Laufwerke: finden, anlegen, umwandeln, einbinden, trennen, entfernen.

Ein eingebundenes Laufwerk = Laufwerk (Schlüssel im Speicher) + iSCSI-Ziel (127.0.0.1) + Windows-Platte.
Die Umwandlung läuft in einem Hintergrund-Thread (pausierbar) und macht Platz, wenn Windows gerade liest/schreibt.

Schichten mit BitLocker:
  • Tropfen ÜBER BitLocker: Container-Datei auf einem BitLocker-Laufwerk (oder auf C:). Daten: erst Tropfen,
    dann BitLocker. Beide Schlüssel nötig.
  • Tropfen UNTER BitLocker: auf dem eingebundenen Tropfen-Laufwerk BitLocker einschalten (Windows-Assistent).
  • Beides gleichzeitig geht auch."""
import base64, json, os, shutil, sys, threading, time

from tropfen.laufwerk import kopf as K, traeger as T, iscsi as I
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
    os.replace(tmp, p)


class Eintrag:
    """Ein bekanntes Tropfen-Laufwerk (Container oder Partition)."""

    def __init__(self, quelle: str, pfad: str = "", disk: int = None, part: int = None, offset: int = 0,
                 groesse: int = 0, bs: int = 512):
        self.quelle, self.pfad, self.disk, self.part = quelle, pfad, disk, part
        self.offset, self.groesse, self.bs = offset, groesse, bs
        self.info = None
        self.lw = None
        self.t = None
        self.ziel = None
        self.vdisk = None
        self.vpfad = ""                 # Volume-Pfad der eingebundenen Tropfen-Platte (zum Sperren beim Trennen)
        self.vpart = None               # Partition auf der Tropfen-Platte
        self.vordner = ""               # (3.9.7) im Ordner bereitgestellt (Ordner wie BitLocker) – sonst leer
        self.buchstabe = ""
        self.thread = None
        self.stop = threading.Event()
        self.pause = threading.Event()
        self.fehler = ""
        self.fehler_art = ""            # "fehlt" (Datei/Platte nicht da), "kopf" (Kopf kaputt), "lesen"
        self.meldung = ""
        self.tempo = 0.0

    @property
    def uuid(self) -> str:
        return (self.info or {}).get("uuid", "")

    @property
    def name(self) -> str:
        return (self.info or {}).get("name", "") or os.path.basename(self.pfad) or "Tropfen"

    @property
    def ordner(self) -> str:
        """(3.9.7) Ordner wie BitLocker: der Ordner, in dem dieser Container entsperrt erscheint (sonst leer)."""
        i = self.info or {}
        return i.get("ordner", "") if i.get("art") == "ordner" else ""

    @property
    def ort(self) -> str:
        if self.ordner:
            return self.ordner
        if self.quelle == "container":
            return self.pfad
        return f"Datenträger {self.disk}, Partition {self.part}"

    @property
    def eingebunden(self) -> bool:
        return self.ziel is not None

    def traeger_oeffnen(self, nur_lesen: bool = False, log=None):
        if self.t is None:
            if self.quelle == "container":
                self.t = T.oeffnen(self.pfad, nur_lesen=nur_lesen)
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
        self.lw = None


class Verwaltung:
    def __init__(self, log=None, kdf: dict = None, anbinden: bool = True):
        self.log = log or (lambda *a: None)
        self.kdf = kdf                      # nur Tests: schwächere Ableitung
        self.anbinden = anbinden and WIN    # False: nur iSCSI-Ziel starten (Linux/Tests)
        self.eintraege = []
        self.lock = threading.RLock()

    # ------------------------------------------------------------------ Finden
    def suchen(self, inventar: dict = None) -> list:
        with self.lock:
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
                else "kopf" if isinstance(ex, K.KopfFehler) else "lesen"
            if e.fehler_art == "kopf" and e.t is not None:
                try:                                   # kein Kopf, aber Klartext-Dateisystem am Anfang: schon entschlüsselt
                    fs = K.dateisystem(e.t.read(0, 4096))
                    if fs:
                        e.fehler_art, e.fehler = "klartext", f"Kein Tropfen-Kopf, am Anfang steht unverschlüsselt {fs}"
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
        if Laufwerk.erkennen(t):
            e.schliessen()
            self._lesen(e)
            raise K.KopfFehler("Der Kopf auf dem Laufwerk ist in Ordnung – nichts einzuspielen.")
        try:
            if not kopf_einspielen(t, blob, geheimnis):
                raise PermissionError("Passwort oder Wiederherstellungsschlüssel passt nicht zu dieser Sicherung.")
        finally:
            e.schliessen()
        self._lesen(e)
        self.log(f"{e.name}: Kopf aus der Sicherung wiederhergestellt")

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
    def entsperren(self, e: Eintrag, geheimnis) -> bool:
        if e.lw is None and not self._lesen(e):
            raise K.KopfFehler(e.fehler or "Laufwerk nicht lesbar")
        if not e.lw.entsperren(geheimnis):
            return False
        e.info = e.lw.info()
        if K.verfahren(e.lw.kopf) != "s1":
            self.log(f"{e.name}: älteres Verfahren, noch ohne das echte S1 – das Laufwerk geht ganz normal weiter. Für den "
                     "vollen Schutz: „Tropfen entfernen“ und neu verschlüsseln (Container: Daten in einen neuen kopieren).")
        return True

    def einbinden(self, e: Eintrag, geheimnis=None, wunsch: str = "", formatieren: str = "", label: str = "",
                  als_laufwerk: bool = False) -> str:
        """Entsperren (falls nötig), iSCSI-Ziel starten, Windows verbinden, Buchstaben setzen. Gibt den Buchstaben zurück
           (Linux/Tests: leer – das Ziel läuft dann nur). (3.9.7) Ordner wie BitLocker: erscheint IM Ordner (kein
           Buchstabe) – außer als_laufwerk=True (Umwandeln/Zurückholen brauchen einen Buchstaben)."""
        with self.lock:
            if e.eingebunden:
                return e.buchstabe
            if e.lw is None or not e.lw.offen:
                if geheimnis is None or not self.entsperren(e, geheimnis):
                    raise PermissionError("Passwort oder Schlüssel falsch")
            if e.quelle == "partition" and e.lw.kopf.get("zustand") == "verschluesseln" \
                    and e.lw.grenze < e.lw.erster_schritt:
                e.lw.schritt()                    # Anfang mit NTFS-Bootsektor sofort verschlüsseln
            uid = e.lw.kopf["uuid"]
            ordner = e.ordner if (e.ordner and not als_laufwerk and not formatieren
                                  and e.lw.kopf.get("ordner_zustand", "fertig") == "fertig") else ""
            if ordner and self.anbinden:
                self._ordner_frei(e)                  # Hinweis/Schreibschutz weg, Ordner muss leer sein
            e.ziel = I.Ziel(e.lw, IQN_PREFIX + uid[:16], "tropfen", I.zufalls_geheimnis(16), uid,
                            name=e.lw.kopf.get("name", "Tropfen"), log=self.log).start()
            self.log(f"Tropfen-Ziel läuft auf 127.0.0.1:{e.ziel.port}")
            try:
                if self.anbinden:
                    from tropfen.laufwerk import windows as W
                    t0 = time.monotonic()
                    r = W.einbinden_windows(e.ziel.port, e.ziel.iqn, "tropfen", e.ziel.chap_geheimnis, uid,
                                            "" if ordner else (wunsch or e.lw.kopf.get("buchstabe", "")), formatieren,
                                            label or e.lw.kopf.get("name", "Tropfen"), ordner=ordner)
                    e.vdisk, e.buchstabe, e.vpfad = r.get("Disk"), r.get("Letter", ""), r.get("Pfad") or ""
                    e.vpart, e.vordner = r.get("Part"), ordner
                    dt = time.monotonic() - t0
                    if ordner:
                        self.log(f"Windows: Tropfen-Ordner {ordner} entsperrt (Datenträger {e.vdisk}, {dt:.1f} s)")
                    elif e.buchstabe:
                        self.log(f"Windows: Tropfen-Platte ist Datenträger {e.vdisk}, Laufwerk {e.buchstabe}: ({dt:.1f} s)")
                    else:
                        self.log(f"Windows: Tropfen-Platte ist Datenträger {e.vdisk}, ohne Laufwerksbuchstaben ({dt:.1f} s)")
                    if e.buchstabe and e.buchstabe != e.lw.kopf.get("buchstabe") and not e.ordner:
                        e.lw.kopf_setzen(buchstabe=e.buchstabe)
            except Exception:
                self._abbauen(e)
                if ordner and self.anbinden:
                    self._ordner_hinweis(e)
                raise
            e.info = e.lw.info()
            if e.lw.wandelt:
                self.wandler_start(e)
            return e.buchstabe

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
        """Windows trennen und iSCSI-Ziel beenden. streng=True: klappt das Abmelden in Windows nicht, bleibt das Ziel
           an (sonst hinge Windows an einer verschwundenen Platte) und es gibt einen Fehler."""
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
                        W.zugriffspfad_weg(e.vdisk, e.vpart, e.vordner)
                    except Exception as ex:
                        self.log(f"Hinweis: Bereitstellung in {e.vordner} nicht aufgehoben ({ex})")
                try:
                    self.log("Windows: " + (W.trennen(e.ziel.port, e.ziel.iqn, e.ziel.seriennr) or "abgemeldet"))
                except Exception as ex:
                    self.log(f"Trennen: {ex}")
                    if streng:
                        if e.vordner and e.vdisk is not None:   # Platte bleibt: Dateien wieder im Ordner zeigen
                            try:
                                W.zugriffspfad_dazu(e.vdisk, e.vpart, e.vordner)
                            except Exception as ex2:
                                self.log(f"Hinweis: {ex2}")
                        raise
            e.ziel.stop()
            e.ziel = None
        war_ordner = e.vordner
        e.vdisk = None
        e.vpart = None
        e.vpfad = ""
        e.vordner = ""
        e.buchstabe = ""
        if war_ordner and self.anbinden:
            self._ordner_hinweis(e)

    def trennen(self, e: Eintrag, erzwingen: bool = False, schluessel_behalten: bool = False):
        """Sicher trennen: Umwandlung anhalten (Schritt zu Ende), Windows schreibt alles weg, Platte abmelden."""
        with self.lock:
            self.wandler_stop(e)
            if not e.eingebunden:
                return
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
            e.lw.flush()
            if not schluessel_behalten:
                e.lw.sperren()
            e.info = e.lw.info()
            if schluessel_behalten:
                self.log(f"{e.name}: getrennt (Schlüssel bleiben für den Abschluss im Speicher)")
            else:
                self.log(f"{e.name}: getrennt und gesperrt")

    def alle_trennen(self, erzwingen: bool = True):
        for e in list(self.eintraege):
            try:
                self.trennen(e, erzwingen=erzwingen)
            except Exception as ex:
                self.log(f"{e.name}: {ex}")

    # ------------------------------------------------------------------ Umwandlung im Hintergrund
    def wandler_start(self, e: Eintrag):
        if e.thread and e.thread.is_alive():
            return
        e.stop.clear()
        e.thread = threading.Thread(target=self._wandler, args=(e,), name="tropfen-umwandlung", daemon=True)
        e.thread.start()

    def wandler_stop(self, e: Eintrag):
        e.stop.set()
        if e.thread and e.thread is not threading.current_thread():
            e.thread.join(120)
        e.thread = None

    def _wandler(self, e: Eintrag):
        lw = e.lw
        try:
            t0, n0 = time.monotonic(), lw.grenze
            while not e.stop.is_set():
                if e.pause.is_set():
                    time.sleep(0.3)
                    continue
                if time.monotonic() - lw.stat["letzte_io"] < 0.3:      # Windows arbeitet gerade: kurz Vortritt
                    time.sleep(0.05)
                if not lw.schritt(untergrenze=lw.erster_schritt if e.quelle == "partition" else 0):
                    break
                dt = time.monotonic() - t0
                if dt > 1:
                    e.tempo = (lw.grenze - n0) * lw.bs / dt
            e.info = lw.info()
            z = lw.kopf.get("zustand")
            if not e.stop.is_set() and (z == "klar" or (z == "entschluesseln" and lw.grenze <= lw.erster_schritt)):
                e.meldung = "entschluesselt"
                self.log(f"{e.name}: entschlüsselt – zum Abschluss wird nur noch der Anfang zurückgewandelt")
            elif lw.kopf.get("zustand") == "fertig":
                self.log(f"{e.name}: vollständig verschlüsselt")
        except Exception as ex:
            e.fehler = f"Umwandlung angehalten: {ex}"
            self.log(e.fehler)

    # ------------------------------------------------------------------ Anlegen
    @staticmethod
    def _schutz(schutz) -> tuple:
        """(3.9.7) Wie das neue Laufwerk aufgeht → (Schlüsselplätze, Format).
           dict = Schlüsselbund (s1_master, s2_master, s3_master, extra) → Format 3: S1 → S2 → S3, alle Master nötig.
           str  = Passwort → Format 1 (alte Art, eine Schicht) – wird abgelehnt, außer Tests schalten
                  kopf.ALTFORMAT_ANLEGEN ein (Grok B10)."""
        if isinstance(schutz, dict):
            name = str(schutz.get("name") or "").strip()
            return [("bund", schutz, ("Schlüsselbund " + name).strip() if name else "Schlüsselbund")], K.FORMAT
        return [("passwort", schutz, "Passwort")], 1

    def neu_container(self, pfad: str, groesse: int, name: str, schutz, gruendlich: bool = False,
                      fs: str = "NTFS", wunsch: str = "", fortschritt=None, mit_wh: bool = True, extra: dict = None) -> tuple:
        say = fortschritt or self.log
        pfad = os.path.abspath(pfad)
        groesse -= groesse % (1 << 20)
        say("Container-Datei wird angelegt …")
        T.container_anlegen(pfad, groesse)
        try:
            e = Eintrag("container", pfad=pfad)
            t = e.traeger_oeffnen()
            plaetze, fmt = self._schutz(schutz)
            e.lw, wh = Laufwerk.anlegen(t, name, plaetze, "verschluesseln" if gruendlich else "fertig",
                                        dict({"art": "container", "fs": fs}, **(extra or {})), kdf=self.kdf,
                                        mit_wh=mit_wh, fmt=fmt)
            e.info = e.lw.info()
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
        # gleich einbinden: unter Windows mit Buchstabe und Dateisystem, unter Linux läuft die Platte (open-iscsi)
        say("Windows bindet das Laufwerk ein und formatiert es …" if self.anbinden else "Platte wird bereitgestellt …")
        self.einbinden(e, wunsch=wunsch, formatieren=fs, label=name)
        return e, wh

    def _einrichten(self, disk: int, part: int, p: dict, dk: dict, name: str, schutz, zustand: str, extra: dict,
                    sperre, groesse: int, bs: int, say, mit_wh: bool = True) -> tuple:
        """Tropfen-Kopf auf eine Partition schreiben – ALLES über den gesperrten Volume-Griff (Windows erlaubt das
           Schreiben nur dort, solange es die Partition kennt). Der Anfang wird noch unter der Sperre unlesbar gemacht:
           beim Umwandeln verschlüsselt, bei „neu“ mit verschlüsselten Nullen überschrieben. Danach kann Windows die
           Partition nach dem Lösen der Sperre nicht mehr als NTFS einhängen. Gibt (Hauptschlüssel, Wiederherstellungs-
           schlüssel) zurück."""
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
            plaetze, fmt = self._schutz(schutz)
            lw, wh = Laufwerk.anlegen(tv, name, plaetze, zustand, extra, kdf=self.kdf, mit_wh=mit_wh, fmt=fmt)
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
                     muss_sperren: bool = False) -> tuple:
        """Gemeinsamer Ablauf für „umwandeln“ und „neu“: sperren → Buchstabe weg → Kopf + Anfang über den Griff →
           Sperre lösen → Typ „Tropfen“ + versteckt → über Tropfen einbinden."""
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
        master = None
        try:
            if not sperre.dasd():
                self.log("Hinweis: erweiterter Zugriff (DASD) nicht bestätigt")
            if p.get("Letter"):
                try:
                    W.buchstabe_entfernen(disk, part, p["Letter"])
                except W.WinFehler as ex:
                    self.log(f"Hinweis: Buchstabe {p['Letter']}: nicht entfernt ({ex})")
            if pruefen:
                pruefen(T.GriffTraeger(sperre.h, bs, S))
            extra = dict(extra, orig_typ=alt["typ"], orig_stil=alt["stil"], orig_attr=alt.get("attr", 0))
            master, wh = self._einrichten(disk, part, p, dk, name, schutz, zustand, extra, sperre, S, bs, say, mit_wh)
        except Exception:
            sperre.close()
            if master is None and p.get("Letter"):
                try:
                    W.buchstabe_setzen(disk, part, p["Letter"])
                except Exception:
                    pass
            raise
        sperre.close()
        try:
            W.tropfen_typ(disk, part, alt)
            self.log("Partition als Tropfen-Laufwerk gekennzeichnet (versteckt)")
        except Exception as ex:                    # Laufwerk geht trotzdem; Tropfen findet es auch ohne den Typ
            self.log(f"Hinweis: Partitionstyp nicht gesetzt ({ex})")
        e = Eintrag("partition", disk=disk, part=part, offset=p["Offset"], groesse=S, bs=bs)
        t = e.traeger_oeffnen(log=self.log)
        e.lw = Laufwerk(t)
        e.lw.mit_schluessel(master)
        e.info = e.lw.info()
        with self.lock:
            self.eintraege.append(e)
        return e, wh

    def neu_partition(self, disk: int, part: int, name: str, schutz, gruendlich: bool = True,
                      fs: str = "NTFS", inventar: dict = None, ganzer_datentraeger: bool = False,
                      fortschritt=None, mit_wh: bool = True) -> tuple:
        """Partition (oder ganzen Datenträger) NEU als Tropfen-Laufwerk – alles darauf wird gelöscht."""
        from tropfen.laufwerk import windows as W
        say = fortschritt or self.log
        inv = inventar or W.inventar()
        dk = next((d for d in inv["disks"] if d["Number"] == disk), None)
        if dk is None or dk.get("IsBoot") or dk.get("IsSystem"):
            raise W.WinFehler("Dieser Datenträger enthält Windows – das geht nicht.")
        if ganzer_datentraeger:
            if any(p.get("System") for p in dk["Teile"]):
                raise W.WinFehler("Auf diesem Datenträger liegt eine System-Partition.")
            say("Datenträger wird geleert …")
            for p in dk["Teile"]:
                if p.get("VolPfad"):
                    W.Gesperrt(p["VolPfad"], erzwingen=True).close()
            part = W.datentraeger_leeren(disk, "GPT")
            time.sleep(1)
            inv = W.inventar()
            dk = next(d for d in inv["disks"] if d["Number"] == disk)
        p = next((x for x in dk["Teile"] if x["Nr"] == part), None)
        if p is None or p.get("System"):
            raise W.WinFehler("Diese Partition geht nicht (System oder nicht gefunden).")
        e, wh = self._uebernehmen(disk, part, p, dk, name, schutz, "verschluesseln" if gruendlich else "fertig",
                                  {"art": "partition", "fs": fs}, True, say, mit_wh=mit_wh)
        say("Windows bindet das Laufwerk ein und formatiert es …")
        self.einbinden(e, wunsch=p.get("Letter", ""), formatieren=fs, label=name)
        return e, wh

    def umwandeln(self, disk: int, part: int, name: str, schutz, inventar: dict = None, fortschritt=None,
                  mit_wh: bool = True, erzwingen: bool = False) -> tuple:
        """Vorhandenes NTFS-Laufwerk OHNE Datenverlust verschlüsseln (wie BitLocker). Das Laufwerk ist danach sofort
           wieder benutzbar, die Verschlüsselung läuft im Hintergrund.
           erzwingen=True (nach Rückfrage): ist das Laufwerk noch benutzt, wird es wie bei „chkdsk /X“ kurz abgemeldet
           und DANN exklusiv gesperrt – ohne echte Sperre wird nie umgewandelt (muss_sperren)."""
        from tropfen.laufwerk import traeger as T
        from tropfen.laufwerk import windows as W
        say = fortschritt or self.log
        inv = inventar or W.inventar()
        dk = next((d for d in inv["disks"] if d["Number"] == disk), None)
        p = next((x for x in (dk or {}).get("Teile", []) if x["Nr"] == part), None)
        if dk is None or p is None:
            raise W.WinFehler("Partition nicht gefunden")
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
        if int(p.get("Frei") or 0) < K.META + (64 << 20):
            raise W.WinFehler("Zu wenig freier Platz (mindestens 96 MiB frei nötig)")
        ziel = S - K.META
        # 1) Platz für die Verwaltung schaffen: Dateisystem um 32 MiB verkleinern, Partition wieder auf alte Größe
        with T.oeffnen(W.disk_pfad(disk), bs=bs, base=p["Offset"], size=S, nur_lesen=True) as tr:
            belegt = W.ntfs_sektoren(tr) * bs
        if belegt == 0:
            raise W.WinFehler("Kein NTFS am Anfang der Partition gefunden")
        if belegt > ziel:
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

        def pruefen(tv):
            if W.ntfs_sektoren(tv) * bs > ziel:
                raise W.WinFehler("NTFS reicht in den Verwaltungsbereich – abgebrochen, nichts verändert")

        # 2) sperren, Kopf + Anfang über den gesperrten Griff, dann Typ „Tropfen“ (versteckt) und über Tropfen einbinden
        e, wh = self._uebernehmen(disk, part, p, dk, name, schutz, "verschluesseln",
                                  {"art": "partition", "fs": "NTFS", "buchstabe": p.get("Letter", ""), "umgewandelt": True},
                                  erzwingen, say, pruefen, mit_wh=mit_wh, muss_sperren=True)
        say("Laufwerk wird über Tropfen wieder eingebunden …")
        self.einbinden(e, wunsch=p.get("Letter", ""))
        return e, wh

    # ------------------------------------------------------------------ (3.9.7) Ordner wie BitLocker
    def ordner_wurzel(self, e: Eintrag) -> str:
        """Wo der Inhalt der (als Laufwerk) eingebundenen Tropfen-Platte gerade zu sehen ist."""
        if e.buchstabe:
            return e.buchstabe + ":\\"
        raise K.KopfFehler("Die Tropfen-Platte hat keinen Laufwerksbuchstaben bekommen – bitte in der "
                           "Datenträgerverwaltung nachsehen.")

    def _ordner_frei(self, e: Eintrag):
        """Vor dem Entsperren: alter Bereitstellungspunkt (nach Absturz), Hinweis und Schreibschutz weg; leer?"""
        from tropfen.laufwerk import ordner as O
        from tropfen.laufwerk import windows as W
        o = e.ordner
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
            O.hinweis_setzen(e.ordner, e.pfad)
        except Exception as ex:
            self.log(f"Hinweis im gesperrten Ordner nicht gesetzt: {ex}")

    def ordner_aufraeumen(self):
        """Beim Start: gesperrte Tropfen-Ordner in Ordnung bringen (verwaister Bereitstellungspunkt nach einem Absturz,
           fehlender Hinweis)."""
        if not self.anbinden:
            return
        from tropfen.laufwerk import windows as W
        for e in list(self.eintraege):
            if not e.ordner or e.eingebunden or e.lw is None or e.lw.kopf.get("ordner_zustand", "fertig") != "fertig":
                continue
            try:
                if W.bereitstellung_weg(e.ordner):
                    self.log(f"{e.ordner}: alter Bereitstellungspunkt entfernt")
            except W.WinFehler as ex:
                self.log(f"Hinweis: {ex}")
            self._ordner_hinweis(e)

    def ordner_verschluesseln(self, ordner: str, name: str, schutz, groesse: int = 0, mit_wh: bool = True,
                              fortschritt=None) -> tuple:
        """Ordner an seinem Platz verschlüsseln (wie BitLocker). Rückgabe (Eintrag, Wiederherstellungsschlüssel).
           Bis zum Löschen der Originale ist nichts verändert – geht vorher etwas schief, verschwindet der neue
           Container wieder. Bleiben Originale übrig (offen, gerade verändert), kommt O.OrdnerRest: der Container
           bleibt (Zustand „kopiert“) und ordner_fertig() macht später weiter. Linux: nur Container + Ziel, den Rest
           machen die angezeigten Befehle."""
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
        extra = {"art": "ordner", "ordner": info["pfad"], "ordner_zustand": "neu" if self.anbinden else "fertig"}
        e, wh = self.neu_container(info["container"], groesse, name, schutz, gruendlich=False, fs="NTFS",
                                   fortschritt=say, mit_wh=mit_wh, extra=extra)
        if self.anbinden:
            from tropfen.laufwerk import windows as W
            try:
                W.attribute(info["container"], setzen=O.FA_HIDDEN)      # liegt neben dem Ordner – nicht im Weg
            except OSError:
                pass
        if not self.anbinden:
            return e, wh                              # Linux: Befehle (kopieren, vergleichen, im Ordner einhängen)
        try:
            self.ordner_fertig(e, say)
        except O.OrdnerRest:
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
        O.kopieren(o, ziel, say)
        say("Jede Datei wird verglichen (SHA-256) …")
        falsch = O.vergleichen(o, ziel, dateien, ordner, say)
        if falsch:
            raise O.OrdnerFehler("Beim Vergleichen waren Dateien anders – es wurde NICHTS gelöscht:",
                                 [f"{r} ({g})" for r, g in falsch])
        e.lw.kopf_setzen(ordner_zustand="kopiert")
        self.trennen(e, schluessel_behalten=True)
        say("Alles gleich – die Originale werden gelöscht (nur unveränderte) …")
        rest = O.originale_loeschen(o, dateien, say)
        if rest:
            raise O.OrdnerRest("Ein paar Dateien sind noch im Ordner (offen oder gerade verändert) – sie sind NICHT "
                               "verloren. Bitte die Programme schließen und „Ordner fertig sperren“ klicken:",
                               [f"{r} ({g})" for r, g in rest])
        e.lw.kopf_setzen(ordner_zustand="fertig")
        e.info = e.lw.info()
        self.einbinden(e)
        say(f"Fertig: {o} ist jetzt ein Tropfen-Ordner (entsperrt).")

    def ordner_zurueck(self, e: Eintrag, fortschritt=None):
        """Ordnerschutz entfernen: Inhalt zurück in den normalen Ordner, jede Datei vergleichen – erst dann wird der
           Container gelöscht. Geht etwas schief, bleibt der Tropfen-Ordner unverändert."""
        from tropfen.laufwerk import ordner as O
        say = fortschritt or self.log
        o = e.ordner
        if e.lw is None or not e.lw.offen:
            raise PermissionError("Erst entsperren")
        if e.eingebunden:
            self.trennen(e, schluessel_behalten=True)
        if self.anbinden:
            O.hinweis_entfernen(o)
        if not O.ist_leer(o):
            self._ordner_hinweis(e)
            raise O.OrdnerFehler(f"Im Ordner {o} liegen fremde Dateien – bitte erst woanders hin verschieben:",
                                 sorted(os.listdir(o)))
        self.einbinden(e, als_laufwerk=True)
        ziel = self.ordner_wurzel(e)
        dateien, ordner = O.bestand(ziel)
        frei = shutil.disk_usage(o).free
        if frei < sum(g for g, _m in dateien.values()) + (64 << 20):
            self.trennen(e, schluessel_behalten=True)
            self._ordner_hinweis(e)
            raise O.OrdnerFehler("Zu wenig freier Platz auf dem Laufwerk, um den Inhalt zurückzuholen.")
        say(f"{len(dateien)} Dateien werden zurück in den Ordner kopiert …")
        O.kopieren(ziel, o, say)
        say("Jede Datei wird verglichen (SHA-256) …")
        falsch = O.vergleichen(ziel, o, dateien, ordner, say)
        if falsch:
            self.trennen(e, schluessel_behalten=True)
            raise O.OrdnerFehler("Beim Vergleichen waren Dateien anders – der Tropfen-Ordner (verschlüsselt) bleibt "
                                 "unverändert, nichts gelöscht:", [f"{r} ({g})" for r, g in falsch])
        self.trennen(e)
        self._container_weg(e)
        say(f"{o} ist wieder ein normaler Ordner – der verschlüsselte Container ist gelöscht.")

    def _container_weg(self, e: Eintrag):
        """Eigenen (Ordner-)Container trennen, vergessen und löschen."""
        if e.eingebunden:
            self.trennen(e, erzwingen=True)
        p = e.pfad
        self.container_merken(p, merken=False)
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
            os.remove(p)
        except OSError as ex:
            self.log(f"Container {p} bleibt liegen: {ex}")

    # ------------------------------------------------------------------ Entfernen (Rückwandlung)
    def entfernen_starten(self, e: Eintrag):
        """Tropfen von einer Partition entfernen: im Hintergrund entschlüsseln (Laufwerk bleibt nutzbar)."""
        if e.quelle != "partition":
            raise K.KopfFehler("Container sind Dateien – einfach die Daten herauskopieren und die Datei löschen.")
        e.lw.entschluesseln_starten()
        e.info = e.lw.info()
        if e.eingebunden:
            self.wandler_start(e)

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
