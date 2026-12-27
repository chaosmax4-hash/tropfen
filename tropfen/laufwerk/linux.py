"""(3.9.7) Linux: ein Tropfen-Laufwerk als ganz normales Laufwerk einhängen – ohne Zusatzpakete, ohne Befehle abzutippen.

So geht es:
  1. Tropfen öffnet /dev/fuse (darf jeder Benutzer) und zeigt darüber EINE Datei: den entschlüsselten Inhalt der Tropfen-
     Partition („platte.img“). Ver- und entschlüsselt wird nur hier im Programm; die Schlüssel verlassen es nie.
  2. Ein kleines Skript läuft mit Systemrechten (pkexec – Linux fragt einmal nach dem Passwort). Es hängt die Datei als
     Gerät ein (Loop) und das Dateisystem darauf als Laufwerk: unter /media/<Benutzer>/<Name> (bzw. /run/media/…) oder,
     bei „Ordner wie BitLocker“, genau IN dem Ordner.
  3. Das Skript bleibt laufen, solange das Laufwerk da ist, und wartet auf „trennen“ – so fragt Linux beim Trennen nicht
     noch einmal nach dem Passwort. Endet Tropfen (auch durch einen Absturz), räumt es von selbst auf.
Ganze Laufwerke und USB-Sticks, die unter Windows verschlüsselt wurden (Partitionstyp „Tropfen“), gehen genauso auf: Das Skript
überlässt Tropfen das Gerät nur für den Augenblick des Öffnens.

Wer darf was: „platte.img“ gehört dem Benutzer (Modus 0600, vom Kernel geprüft), andere Benutzer kommen nicht daran.
Das Skript nimmt nur feste Wörter an, hängt immer mit nosuid und nodev ein und nutzt eigene Einhängepunkte, die nur root
ändern kann. Beim Ordner prüft es, dass er wirklich diesem Benutzer gehört, und hängt genau dort ein, wo es geprüft hat.

Warum nicht ganz ohne Passwort? Ein Gerät für den Kernel darf unter Linux nur root anlegen. Der Umweg über udisks (Loop als
Benutzer) scheitert ab Linux 6.18 an Dateien, die ein Programm des Benutzers zeigt: Der Kernel sieht dort die Größe 0."""
import errno, os, re, shutil, socket, stat, struct, subprocess, sys, threading, time

LINUX = sys.platform == "linux" and not hasattr(sys, "getandroidapilevel") and "ANDROID_ROOT" not in os.environ
DATEI = "platte.img"
MAX_IO = 1 << 20                              # größte Lese-/Schreibanfrage (256 Seiten – das Höchste, was FUSE erlaubt)
FAEDEN = 4                                    # so viele Anfragen rechnet Tropfen gleichzeitig
ROOT_WEG = None                               # nur Tests: statt pkexec z. B. ["sudo", "-n"]
DATEISYSTEME = {"ext4": ("mkfs.ext4",), "NTFS": ("mkfs.ntfs", "mkntfs"), "exFAT": ("mkfs.exfat",)}
SUCHPFAD = "/usr/local/sbin:/usr/sbin:/sbin:/usr/local/bin:/usr/bin:/bin"


class LinuxFehler(Exception):
    """Verständliche Meldung, warum das Einhängen nicht ging."""


class Abgebrochen(LinuxFehler):
    """Die Passwort-Frage von Linux wurde abgebrochen."""


class KeinWeg(LinuxFehler):
    """Hier kann Tropfen nicht selbst einhängen (kein pkexec, kein Passwort-Fenster) – es bleiben die Befehle."""


class Benutzt(LinuxFehler):
    """Programme haben auf dem Laufwerk noch etwas offen."""


# ======================================================================================================
# Was geht hier?
# ======================================================================================================
def _befehl(name: str) -> str:
    return shutil.which(name, path=os.environ.get("PATH", "") + ":" + SUCHPFAD) or ""


def umgebung(**dazu) -> dict:
    """Umgebung für Programme des Systems: ohne die Bibliotheken, die das fertige Tropfen (AppImage) für sich selbst mitbringt."""
    u = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "LD_LIBRARY_PATH_ORIG", "LD_PRELOAD")}
    if os.environ.get("LD_LIBRARY_PATH_ORIG"):             # PyInstaller merkt sich hier den ursprünglichen Wert
        u["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH_ORIG"]
    return dict(u, **dazu)


def weg() -> list:
    """Wie das Skript zu Systemrechten kommt: [] = Tropfen läuft schon als root, None = geht hier nicht."""
    if ROOT_WEG is not None:
        return list(ROOT_WEG)
    if os.geteuid() == 0:
        return []
    p = _befehl("pkexec")
    return [p] if p else None


def geht() -> bool:
    """Kann Tropfen hier selbst einhängen?"""
    return LINUX and os.access("/dev/fuse", os.R_OK | os.W_OK) and bool(_befehl("losetup")) and weg() is not None


def dateisystem_von(pfad: str) -> str:
    """Art des Dateisystems, auf dem ein Pfad liegt (aus /proc/self/mountinfo; "" = unbekannt)."""
    try:
        dev = os.stat(pfad).st_dev
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as f:
            for z in f:
                links, _, rechts = z.partition(" - ")
                if links.split()[2] == f"{os.major(dev)}:{os.minor(dev)}":
                    return rechts.split()[0]
    except (OSError, IndexError, ValueError):
        pass
    return ""


def im_netz(pfad: str) -> bool:
    """Liegt der Pfad auf einem Netzlaufwerk?"""
    fs = dateisystem_von(pfad) if LINUX else ""
    return fs.startswith(("nfs", "cifs", "smb", "fuse.sshfs", "fuse.rclone", "fuse.gvfsd", "9p", "ceph", "afs", "davfs", "fuse.davfs"))


def partitionen() -> list:
    """Unter Windows mit Tropfen verschlüsselte Laufwerke und USB-Sticks, erkannt am Partitionstyp (dafür braucht es noch keine
       Rechte): [{"pfad", "groesse", "bs", "modell"}]."""
    import json
    from tropfen.laufwerk import kopf as K
    b, out = _befehl("lsblk"), []
    if not (LINUX and b):
        return out
    try:
        r = subprocess.run([b, "-J", "-b", "-p", "-o", "NAME,PARTTYPE,SIZE,LOG-SEC,MODEL"], capture_output=True, text=True, errors="replace",
                           timeout=20, env=umgebung(LC_ALL="C.UTF-8"))
        baum = [(d, "") for d in json.loads(r.stdout).get("blockdevices", [])]
    except (OSError, ValueError, subprocess.SubprocessError):
        return out
    while baum:
        d, modell = baum.pop(0)
        modell = str(d.get("model") or modell).strip()
        baum += [(k, modell) for k in d.get("children") or []]
        if str(d.get("parttype") or "").lower() in (K.GPT_TROPFEN, hex(K.MBR_TROPFEN)) and int(d.get("size") or 0) > K.META:
            out.append({"pfad": d["name"], "groesse": int(d["size"]), "bs": int(d.get("log-sec") or 512), "modell": modell})
    return out


def dateisysteme() -> list:
    """Welche Dateisysteme sich hier anlegen lassen – das beste für Linux zuerst."""
    return [n for n, werkzeuge in DATEISYSTEME.items() if any(_befehl(w) for w in werkzeuge)]


# ======================================================================================================
# FUSE: eine Datei zeigen (Protokoll 7.31, siehe include/uapi/linux/fuse.h)
# ======================================================================================================
KOPF_REIN, KOPF_RAUS = struct.Struct("<IIQQIIIHH"), struct.Struct("<IiQ")
ATTR = struct.Struct("<QQQQQQIIIIIIIIII")
LOOKUP, FORGET, GETATTR, SETATTR, OPEN, READ, WRITE, STATFS, RELEASE = 1, 2, 3, 4, 14, 15, 16, 17, 18
FSYNC, FLUSH, INIT, OPENDIR, READDIR, RELEASEDIR, FSYNCDIR = 20, 25, 26, 27, 28, 29, 30
INTERRUPT, DESTROY, BATCH_FORGET = 36, 38, 42
ASYNC_READ, BIG_WRITES, ASYNC_DIO, MAX_PAGES = 1 << 0, 1 << 5, 1 << 15, 1 << 22
FATTR_SIZE = 1 << 3


class Dateidienst:
    """Zeigt den entschlüsselten Inhalt der Tropfen-Partition als eine Datei. fd = geöffnetes /dev/fuse (das Einhängen
       selbst macht das Skript mit Systemrechten)."""

    def __init__(self, lw, fd: int, uid: int, gid: int, log=None):
        self.fd, self.uid, self.gid, self.log = fd, uid, gid, log or (lambda *a: None)
        self.lw, self.bs, self.pad, self.groesse = None, 512, 0, 0      # Laufwerk noch gesperrt: die Datei ist leer
        if lw is not None:
            self.laden(lw)
        self.fehler = []
        self.zaehler = {"lesen": 0, "schreiben": 0, "sichern": 0}
        self._rand = threading.Lock()                 # Schreiben, das nicht auf Sektorgrenzen passt: lesen, ändern, schreiben
        self.aus = False                              # abgeschaltet: jeder Zugriff bekommt nur noch einen Fehler
        self._faeden, self._laufen, self._zahl = [], 0, threading.Lock()

    def laden(self, lw):
        self.lw, self.bs, self.pad, self.groesse = lw, lw.bs, lw.lay["pad"], lw.lay["daten"] * lw.bs

    def start(self):
        self._laufen = FAEDEN
        for i in range(FAEDEN):
            t = threading.Thread(target=self._faden, name=f"tropfen-fuse-{i}", daemon=True)
            t.start(); self._faeden.append(t)
        return self

    def ende(self, warten: float = 5.0) -> bool:
        """Nach dem Aushängen: warten, bis der Kernel die Verbindung beendet hat. Hält noch ein Programm eine Datei offen
           (erzwungen getrennt), wird nur abgeschaltet: Es bekommt ab jetzt Fehler statt Daten und kann nichts mehr in den
           Container schreiben – auch nicht, wenn er gleich wieder eingebunden wird. Schließt es die Datei, endet alles."""
        bis = time.monotonic() + warten
        for t in self._faeden:
            t.join(max(0.0, bis - time.monotonic()))
        self.aus = any(t.is_alive() for t in self._faeden)
        return not self.aus

    # ------------------------------------------------------------------ Inhalt
    def lesen(self, off: int, n: int) -> bytes:
        n = min(n, self.groesse - off)
        if n <= 0:
            return b""
        bs = self.bs
        a, e = off // bs, (off + n + bs - 1) // bs
        d = self.lw.lesen(self.pad + a, e - a)
        return d if len(d) == n else d[off - a * bs:off - a * bs + n]

    def schreiben(self, off: int, data) -> None:
        if off + len(data) > self.groesse:
            raise OSError(errno.ENOSPC, "")
        bs = self.bs
        if off % bs == 0 and len(data) % bs == 0:
            self.lw.schreiben(self.pad + off // bs, data)
            return
        with self._rand:
            a, e = off // bs, (off + len(data) + bs - 1) // bs
            alt = bytearray(self.lw.lesen(self.pad + a, e - a))
            alt[off - a * bs:off - a * bs + len(data)] = data
            self.lw.schreiben(self.pad + a, bytes(alt))

    # ------------------------------------------------------------------ Protokoll
    def _attr(self, knoten: int) -> bytes:
        if knoten == 1:
            return ATTR.pack(1, 0, 0, 0, 0, 0, 0, 0, 0, stat.S_IFDIR | 0o500, 2, self.uid, self.gid, 0, 4096, 0)
        return ATTR.pack(2, self.groesse, (self.groesse + 511) // 512, 0, 0, 0, 0, 0, 0, stat.S_IFREG | 0o600, 1,
                         self.uid, self.gid, 0, 4096, 0)

    def _antwort(self, nr: int, daten=b"", fehler: int = 0):
        kopf = KOPF_RAUS.pack(16 + len(daten), -fehler, nr)
        try:
            os.writev(self.fd, [kopf, daten] if len(daten) else [kopf])
        except OSError as ex:                          # ENOENT: der Kernel hat die Anfrage inzwischen aufgegeben
            if ex.errno not in (errno.ENOENT, errno.ENODEV):
                raise

    def _faden(self):
        try:
            self._schleife()
        finally:
            with self._zahl:
                self._laufen -= 1
                if self._laufen == 0:                  # der Letzte macht das Licht aus
                    os.close(self.fd)

    def _schleife(self):
        puffer = bytearray(MAX_IO + 4096)
        blick = memoryview(puffer)
        while True:
            try:
                n = os.readv(self.fd, [puffer])
            except OSError as ex:
                if ex.errno in (errno.EINTR, errno.EAGAIN, errno.ENOENT):
                    continue
                return                                 # ENODEV: ausgehängt
            if n < KOPF_REIN.size:
                return
            laenge, art, nr, knoten, *_ = KOPF_REIN.unpack_from(puffer)
            try:
                self._anfrage(art, nr, knoten, blick[KOPF_REIN.size:laenge])
            except OSError as ex:
                self._stoerung(nr, art, ex, ex.errno or errno.EIO)
            except Exception as ex:                    # z. B. Laufwerk schon gesperrt: sauberer Lesefehler, kein Hänger
                self._stoerung(nr, art, ex, errno.EIO)

    def _stoerung(self, nr, art, ex, nummer):
        self.fehler.append(f"{art}: {ex}")
        del self.fehler[:-20]
        try:
            self._antwort(nr, fehler=nummer)
        except OSError:
            pass

    def _anfrage(self, art: int, nr: int, knoten: int, rest):
        if self.aus and art in (READ, WRITE, FSYNC):
            raise OSError(errno.EIO, "")
        if art == READ:
            _fh, off, n = struct.unpack_from("<QQI", rest)
            self.zaehler["lesen"] += 1
            self._antwort(nr, self.lesen(off, n))
        elif art == WRITE:
            _fh, off, n = struct.unpack_from("<QQI", rest)
            self.zaehler["schreiben"] += 1
            self.schreiben(off, rest[40:40 + n])
            self._antwort(nr, struct.pack("<II", n, 0))
        elif art in (FSYNC, FLUSH):
            if art == FSYNC:
                self.zaehler["sichern"] += 1
                self.lw.flush()
            self._antwort(nr)
        elif art == INIT:
            gross, klein, voraus, kann = struct.unpack_from("<IIII", rest)
            if gross != 7 or klein < 23:
                self._antwort(nr, fehler=errno.EPROTO)
                return
            self._antwort(nr, struct.pack("<IIIIHHIIHHI28x", 7, 31, voraus, kann & (ASYNC_READ | BIG_WRITES | ASYNC_DIO | MAX_PAGES),
                                          64, 48, MAX_IO if kann & MAX_PAGES else 128 << 10, 1, MAX_IO >> 12, 0, 0))
        elif art == LOOKUP:
            if knoten == 1 and bytes(rest).split(b"\0")[0] == DATEI.encode():
                self._antwort(nr, struct.pack("<QQQQII", 2, 1, 3600, 3600 if self.lw is not None else 0, 0, 0) + self._attr(2))
            else:
                self._antwort(nr, fehler=errno.ENOENT)
        elif art in (GETATTR, SETATTR):
            if art == SETATTR:                         # Größe bleibt, Zeiten und Rechte sind egal
                gueltig, _p, _fh, neu = struct.unpack_from("<IIQQ", rest)
                if gueltig & FATTR_SIZE and neu != self.groesse:
                    raise OSError(errno.EPERM, "")
            self._antwort(nr, struct.pack("<QII", 3600 if self.lw is not None else 0, 0, 0) + self._attr(knoten))
        elif art in (OPEN, OPENDIR):
            self._antwort(nr, struct.pack("<QII", knoten, 0, 0))
        elif art == READDIR:
            _fh, off, _n = struct.unpack_from("<QQI", rest)
            liste = b""
            for i, (k, typ, name) in enumerate(((1, 4, b"."), (1, 4, b".."), (2, 8, DATEI.encode()))):
                if i >= off:
                    liste += struct.pack("<QQII", k, i + 1, len(name), typ) + name + bytes(-len(name) % 8)
            self._antwort(nr, liste)
        elif art == STATFS:
            b = self.groesse // 4096
            self._antwort(nr, struct.pack("<QQQQQIIII24x", b, 0, 0, 2, 0, 4096, 255, 4096, 0))
        elif art in (RELEASE, RELEASEDIR, FSYNCDIR, DESTROY):
            self._antwort(nr)
        elif art in (FORGET, BATCH_FORGET, INTERRUPT):
            pass                                       # darauf erwartet der Kernel keine Antwort
        else:                                          # z. B. FALLOCATE (TRIM): gibt es hier absichtlich nicht
            self._antwort(nr, fehler=errno.ENOSYS)


# ======================================================================================================
# Das Skript mit Systemrechten
# ======================================================================================================
# Eingabe (fd 0): /dev/fuse von Tropfen. Ausgabe (fd 1): Verbindung zu Tropfen in beide Richtungen.
# $1 Benutzer-Nummer, $2 Gruppen-Nummer, $3 Sektorgröße, $4 Name des Laufwerks, $5 Ordner (wie BitLocker) oder leer,
# $6 Partition eines unter Windows verschlüsselten Laufwerks (/dev/…) oder leer
SKRIPT = r"""
set -u
umask 022
PATH=/usr/sbin:/usr/bin:/sbin:/bin; LC_ALL=C; export PATH LC_ALL
U=$1; G=$2; BS=$3; NAME=$4; ORDNER=$5; GER=$6; ALT=
case "$U$G$BS" in *[!0-9]*|"") echo "FEHLER Nummern"; exit 1;; esac
B=$(mktemp -d /run/tropfen.XXXXXX) || { echo "FEHLER mktemp"; exit 1; }
chmod 711 "$B"; mkdir "$B/p"
FUSE=; L=; PLATZ=; EIGEN=; DA=; TOT=; WECKER=; NUR=
wo() {   # Wo das Gerät gerade wirklich eingehängt ist: Der Ordner darüber kann inzwischen anders heißen
  z=$(grep -- " - [^ ]* $L " /proc/self/mountinfo | head -n 1 | cut -d ' ' -f 5)
  [ -z "$z" ] || printf '%b' "$(printf '%s' "$z" | sed 's/\\\([0-7][0-7][0-7]\)/\\0\1/g')"
}
still() { [ -z "$WECKER" ] || kill -9 "$WECKER" 2>/dev/null; WECKER=; }      # -9: Ein TERM gleich nach dem Start ginge verloren
wecken() {   # Alle 10 Sekunden sichern, was noch im Zwischenspeicher liegt: Endet Tropfen hart, fehlt höchstens so viel
  still
  ( while sleep 10 && kill -0 $$; do sync -f -- "$(wo)"; done ) >/dev/null 2>&1 & WECKER=$!
}
zurueck() {   # geliehen war nur der Besitzer. Hat das System ihn inzwischen selbst neu gesetzt (udev), bleibt es dabei
  [ -z "$ALT" ] || [ "$(stat -c %u "$GER" 2>/dev/null)" != "$U" ] || chown "$ALT" "$GER" 2>/dev/null
  ALT=
}
aushaengen() {
  [ -n "$DA" ] || return 0
  still; n=0
  while P=$(wo); [ -n "$P" ]; do
    umount -- "$P" 2>/dev/null && continue
    n=$((n+1)); [ "$n" -ge 12 ] && { wecken; return 1; }
    sleep 0.25
  done
  DA=
  [ -z "$EIGEN" ] || rmdir -- "$EIGEN" 2>/dev/null
  EIGEN=
  return 0
}
ende() {
  trap - EXIT HUP INT TERM
  still; zurueck
  # Tropfen ist weg (Absturz): zuerst die FUSE-Verbindung kappen – sonst wartet jeder Zugriff ewig auf eine Antwort
  [ -z "$TOT" ] || [ -z "$FUSE" ] || umount -f "$B/p" 2>/dev/null
  if [ -n "$DA" ]; then
    n=0
    while P=$(wo); [ -n "$P" ] && [ "$n" -lt 20 ]; do
      { [ -z "$TOT" ] && umount -- "$P" 2>/dev/null; } || umount -l -- "$P" 2>/dev/null
      n=$((n+1))
    done
    [ -z "$EIGEN" ] || rmdir -- "$EIGEN" 2>/dev/null
  fi
  [ -z "$L" ] || losetup -d "$L" 2>/dev/null
  [ -z "$FUSE" ] || umount "$B/p" 2>/dev/null || umount -l "$B/p" 2>/dev/null
  rmdir "$B/p" "$B" 2>/dev/null
  exit 0
}
trap ende EXIT HUP INT TERM
versuch() {   # $1 Dateisystem-Treiber, $2 Optionen: am vorbereiteten Ort einhängen
  if [ "$ORT" = ordner ]; then
    # Genau dort einhängen, wo geprüft wurde: Der Ordner ist das Arbeitsverzeichnis, ein Tausch gegen einen Link hilft nicht
    ( cd -- "$ORDNER" 2>/dev/null && [ "$(pwd -P)" = "$ORDNER" ] && [ "$(stat -c %u .)" = "$U" ] \
      && mount -c -i -t "$1" -o "$2" "$L" . ) 2>"$B/meldung"
  else
    mount -t "$1" -o "$2" "$L" "$PLATZ" 2>"$B/meldung"
  fi
}
einhaengen() {   # $1: ordner oder laufwerk, $2: Dateisystem (von Tropfen erkannt)
  ORT=$1; EIGEN=
  if [ "$ORT" = ordner ]; then
    PLATZ=$ORDNER
  else
    case "$NAME" in ""|.|..|*/*) NAME=Tropfen;; esac
    N=$(id -un "$U" 2>/dev/null) || N=$U
    if [ -d "/media/$N" ]; then P=/media/$N; elif [ -d "/run/media/$N" ]; then P=/run/media/$N
    elif [ -d /run/media ] || [ ! -d /media ]; then P=/run/media/$N; else P=/media/$N; fi
    if [ ! -d "$P" ]; then      # wie udisks: gehört root, nur dieser Benutzer darf hineinsehen
      mkdir -p "${P%/*}"; mkdir -m 750 "$P"; setfacl -m "u:$U:rx" "$P" 2>/dev/null || chmod 755 "$P"
    fi
    n=1; PLATZ=$P/$NAME
    until mkdir -m 755 -- "$PLATZ" 2>/dev/null; do n=$((n+1)); [ "$n" -gt 50 ] && { echo "FEHLER mkdir $PLATZ"; return 1; }; PLATZ="$P/$NAME $n"; done
    EIGEN=$PLATZ
  fi
  R=nosuid,nodev$NUR; E="uid=$U,gid=$G,umask=077"; WIE=
  case "$2" in
    ext) if versuch ext4 "$R"; then WIE=ext4; elif [ -n "$NUR" ] && versuch ext4 "$R,noload"; then WIE=ext4; fi;;
    NTFS) if versuch ntfs3 "$R,$E,windows_names"; then WIE=ntfs3; elif versuch ntfs3 "$R,$E"; then WIE=ntfs3
          elif [ "$ORT" != ordner ] && versuch ntfs-3g "$R,$E,windows_names"; then WIE=ntfs-3g
          elif versuch ntfs3 "$R,$E,ro"; then WIE=nur-lesen; fi;;
    exFAT) versuch exfat "$R,$E" && WIE=exfat;;
    FAT) versuch vfat "$R,$E,utf8" && WIE=vfat;;
    *) echo "unbekanntes Dateisystem" >"$B/meldung";;
  esac
  if [ -z "$WIE" ]; then
    [ -z "$EIGEN" ] || rmdir -- "$EIGEN" 2>/dev/null
    EIGEN=; echo "FEHLER mount $(tr '\n' ' ' <"$B/meldung" | cut -c1-400)"; rm -f "$B/meldung"; return 1
  fi
  rm -f "$B/meldung"; DA=1; wecken
  [ "$ORT" = ordner ] && echo "EIN $WIE" || printf 'EIN %s %s\n' "$WIE" "$PLATZ"
}
if [ -n "$GER" ]; then      # nur eine Partition vom Typ „Tropfen“, die gerade niemand eingehängt hat
  case "${GER#/dev/}" in "$GER"|""|*[!A-Za-z0-9_-]*) echo "FEHLER $GER"; exit 1;; esac      # nur ein Name direkt unter /dev
  TYP=$(blkid -p -s PART_ENTRY_TYPE -o value "$GER" 2>/dev/null)      # direkt vom Datenträger gelesen
  if [ ! -b "$GER" ] || { [ "$TYP" != 045826eb-5fc4-44b8-b2ca-223fc7fb4a7b ] && [ "$TYP" != 0x7f ]; } || grep -q "^$GER " /proc/mounts; then
    echo "FEHLER $GER"; exit 1
  fi
  udevadm settle --timeout=5 2>/dev/null      # gerade erst eingesteckt? Dann setzt das System noch selbst den Besitzer
  ALT=$(stat -c %u "$GER"); chown "$U" "$GER" || { echo "FEHLER chown $GER"; exit 1; }
fi
mount -i -t fuse.tropfen -o "fd=0,rootmode=40000,user_id=$U,group_id=$G,allow_other,default_permissions,nosuid,nodev,noexec" \
  tropfen "$B/p" 2>"$B/meldung" || { echo "FEHLER fuse $(tr '\n' ' ' <"$B/meldung")"; rm -f "$B/meldung"; exit 1; }
FUSE=1; rm -f "$B/meldung"
exec 0</dev/null
echo "FUSE $B/p"
while :; do
  IFS= read -r z <&1 || { TOT=1; break; }
  case "$z" in
    offen) zurueck; echo OFFEN;;
    name) IFS= read -r NAME <&1; echo NAME;;
    nurlesen) NUR=,ro; echo NURLESEN;;      # vor „geraet“: das ganze Gerät ist dann schreibgeschützt
    geraet)
      RO=; [ -z "$NUR" ] || RO=--read-only
      [ -n "$L" ] || L=$(losetup --find --show $RO --sector-size "$BS" --direct-io=on "$B/p/platte.img" 2>/dev/null) \
        || L=$(losetup --find --show $RO --sector-size "$BS" "$B/p/platte.img" 2>/dev/null) \
        || L=$(losetup --find --show $RO "$B/p/platte.img" 2>/dev/null) || L=
      if [ -n "$L" ]; then echo "GERAET $L"; else echo "FEHLER losetup"; fi;;
    "laufwerk "*|"ordner "*) einhaengen "${z%% *}" "${z#* }";;
    aushaengen) if aushaengen; then echo AUS; else echo BENUTZT; fi;;
    loesen) [ -z "$DA" ] || { P=$(wo); sync -f -- "$P" 2>/dev/null; umount -l -- "$P" 2>/dev/null; DA=; [ -z "$EIGEN" ] || rmdir -- "$EIGEN" 2>/dev/null; EIGEN=; }; echo AUS;;
    ende) break;;
    *) echo "FEHLER Befehl";;
  esac
done
"""


def _name(name: str) -> str:
    """Name als Ordnername unter /media: ohne Schrägstriche, Steuerzeichen und Punkte am Rand."""
    n = re.sub(r"[/\x00-\x1f\x7f]", "_", str(name)).strip(" .")[:60]
    return n or "Tropfen"


def _genau(ordner: str) -> str:
    """Der Weg zum Ordner ohne Links (z. B. /home → /var/home) – ist der Ordner selbst ein Link, bleibt er stehen, und das
       Skript lehnt ihn ab."""
    return os.path.join(os.path.realpath(os.path.dirname(ordner)), os.path.basename(ordner)) if ordner else ""


def _besitzer() -> tuple:
    """Wem das Laufwerk gehört: dem Benutzer – auch wenn Tropfen mit sudo gestartet wurde."""
    if os.getuid() == 0 and os.environ.get("SUDO_UID", "").isdigit() and os.environ.get("SUDO_GID", "").isdigit():
        return int(os.environ["SUDO_UID"]), int(os.environ["SUDO_GID"])
    return os.getuid(), os.getgid()


class Platte:
    """Ein entsperrtes Tropfen-Laufwerk, das unter Linux als normales Laufwerk eingehängt ist."""

    def __init__(self, lw, name: str = "Tropfen", ordner: str = "", log=None, partition: str = "", bs: int = 0):
        """partition: ein unter Windows verschlüsseltes Laufwerk (/dev/…). Dann gibt es noch kein lw – erst öffnet start() das
           Gerät für diesen Benutzer, dann liest Tropfen den Kopf und meldet es mit laden()."""
        self.lw, self.name, self.ordner, self.log = lw, _name(name), ordner, log or (lambda *a: None)
        self.partition, self.bs = partition, lw.bs if lw is not None else bs or 512
        self.uid, self.gid = _besitzer()
        self.nur_lesen = False
        self.pfad = ""                                 # wo es gerade zu sehen ist
        self.treiber = ""
        self.geraet = ""
        self.dienst = None
        self.proz = None
        self.sock = None
        self._datei = None
        self._neu = False                              # gerade mit ext4 formatiert, noch nie eingehängt
        self._lock = threading.RLock()

    # ------------------------------------------------------------------ Gespräch mit dem Skript
    def _zeile(self) -> str:
        z = self._datei.readline()
        if not z:
            raise EOFError
        return z.rstrip("\n")

    def _sag(self, wort: str) -> str:
        """Ein Wort schicken, eine Antwort lesen. FEHLER … wird zur Meldung."""
        try:
            self.sock.sendall(wort.encode("utf-8") + b"\n")
            a = self._zeile()
        except (EOFError, OSError):
            raise LinuxFehler("Das Hilfsprogramm mit Systemrechten ist nicht mehr da – bitte trennen und neu einbinden.") from None
        if a.startswith("FEHLER "):
            raise LinuxFehler(f"Linux konnte das Laufwerk nicht einhängen: {a[7:].strip()}")
        return a

    def start(self):
        """/dev/fuse öffnen, Skript mit Systemrechten starten, Datei zeigen, Gerät anlegen (noch kein Dateisystem)."""
        w = weg()
        if not geht() or w is None:
            raise KeinWeg("Hier kann Tropfen Laufwerke nicht selbst einhängen (es fehlt pkexec, losetup oder /dev/fuse).")
        fuse = os.open("/dev/fuse", os.O_RDWR | os.O_CLOEXEC)
        hier, dort = socket.socketpair()
        try:
            self.proz = subprocess.Popen(
                w + ["/bin/sh", "-c", SKRIPT, "tropfen-laufwerk", str(self.uid), str(self.gid), str(self.bs),
                     self.name, _genau(self.ordner), self.partition],
                stdin=fuse, stdout=dort.fileno(), stderr=subprocess.PIPE, env=umgebung(), start_new_session=True)
        except OSError as ex:
            os.close(fuse); hier.close()
            raise KeinWeg(f"Das Hilfsprogramm ließ sich nicht starten: {ex}") from ex
        finally:
            dort.close()
        self.sock, self._datei = hier, hier.makefile("r", encoding="utf-8", errors="replace", newline="\n")
        try:
            a = self._zeile()
        except (EOFError, OSError):
            os.close(fuse)
            self._warum()
        if not a.startswith("FUSE "):
            os.close(fuse); self._weg(); self._warten()
            raise LinuxFehler(f"Linux konnte die Tropfen-Platte nicht zeigen: {a.removeprefix('FEHLER ').strip()}")
        self.bild = os.path.join(a[5:], DATEI)
        self.dienst = Dateidienst(self.lw, fuse, self.uid, self.gid, self.log).start()
        return self

    def geoeffnet(self):
        """Tropfen hält die Partition jetzt offen: Das Gerät gehört ab sofort wieder dem System."""
        self._sag("offen")

    def laden(self, lw, name: str):
        """Laufwerk ist entsperrt: ab jetzt zeigt die Datei seinen Inhalt."""
        self.lw, self.name = lw, _name(name)
        self.dienst.laden(lw)
        self._sag("name\n" + self.name)

    def _warum(self):
        """Das Skript ist gar nicht erst losgelaufen: abgebrochen, falsches Passwort oder kein Passwort-Fenster? Wirft immer."""
        rc = self.proz.wait()
        text = (self.proz.stderr.read() or b"").decode("utf-8", "replace").strip()
        self._weg()
        if rc == 126:
            raise Abgebrochen("Abgebrochen – ohne das Passwort lässt Linux kein Laufwerk einhängen.") from None
        if rc == 127 and "not authorized" in text.lower():
            raise Abgebrochen("Linux hat das Einhängen nicht erlaubt (Passwort falsch oder dieser Benutzer darf es nicht).") from None
        raise KeinWeg(f"Linux konnte nicht nach dem Passwort fragen ({text[-300:] or rc}).") from None

    # ------------------------------------------------------------------ Dateisystem
    def formatieren(self, fs: str, label: str, dateien: int = 0):
        """Neues Dateisystem anlegen – als normaler Benutzer, direkt in der gezeigten Datei (dafür braucht es kein root).
           dateien: so viele Dateien und Ordner sollen auf jeden Fall hineinpassen (ext4 legt ihre Zahl beim Anlegen fest)."""
        werkzeug = next((w for w in map(_befehl, DATEISYSTEME.get(fs, ())) if w), "")
        if not werkzeug:
            raise LinuxFehler(f"Zum Formatieren mit {fs} fehlt hier das Programm {DATEISYSTEME.get(fs, ('?',))[0]}. Mit ext4 geht es immer.")
        kurz = re.sub(r"[^\w .-]", "_", label or "Tropfen")
        plaetze = max(self.dienst.groesse // 16384, 2 * int(dateien or 0) + 8192)
        opt = {"ext4": ["-q", "-F", "-m", "0", "-N", str(plaetze), "-L", kurz.encode()[:16].decode("utf-8", "ignore"),
                        "-E", f"root_owner={self.uid}:{self.gid},nodiscard"],
               "NTFS": ["-Q", "-q", "-F", "-s", str(self.lw.bs), "-L", kurz[:32]],
               "exFAT": ["-L", kurz[:11]]}[fs]
        r = subprocess.run([werkzeug, *opt, self.bild], stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
                           env=umgebung(LC_ALL="C.UTF-8"))
        if r.returncode:
            raise LinuxFehler(f"Formatieren ({fs}) hat nicht geklappt: {(r.stderr or r.stdout).strip()[-300:]}")
        self.lw.flush()                                # geschrieben ist schon alles (FUSE ohne Zwischenspeicher)
        self._neu = fs == "ext4"

    def einhaengen(self, im_ordner: bool = False, nur_lesen: bool = False) -> str:
        """Als Laufwerk (/media/…) oder im Ordner zeigen. Gibt den Pfad zurück. nur_lesen: schreibgeschützt (Gerät und Dateisystem)."""
        from tropfen.laufwerk import kopf as K
        with self._lock:
            if self.pfad:
                return self.pfad
            fs = K.dateisystem(self.dienst.lesen(0, 4096))
            if not fs:
                raise LinuxFehler("In diesem Tropfen-Laufwerk ist noch kein Dateisystem, das Linux kennt.")
            if not self.geraet:
                self.nur_lesen = nur_lesen
                if nur_lesen: self._sag("nurlesen")
                self.geraet = self._sag("geraet").split(" ", 1)[1]
            a = self._sag(("ordner " if im_ordner else "laufwerk ") + fs)
            self.treiber, _, pfad = a[4:].partition(" ")
            self.pfad = _genau(self.ordner) if im_ordner else pfad
            if nur_lesen: pass
            elif os.statvfs(self.pfad).f_flag & os.ST_RDONLY:
                self.log("Nur zum Lesen eingehängt: Das NTFS-Dateisystem wurde unter Windows nicht sauber beendet. Dort einmal einbinden "
                         "und trennen (oder prüfen lassen), dann geht auch Schreiben wieder.")
            if self._neu:
                from tropfen.laufwerk.arbeit import Arbeiter
                self._neu = False
                Arbeiter().frisch(self.pfad)
            return self.pfad

    def aushaengen(self, erzwingen: bool = False):
        """Dateisystem abmelden (Platte bleibt da). Wird es benutzt: Benutzt – mit den Programmen, die etwas offen haben."""
        with self._lock:
            if not self.pfad:
                return
            a = self._sag("aushaengen")
            if a == "BENUTZT":
                if not erzwingen:
                    wer = ", ".join(wer_benutzt(self.pfad))
                    if wer:
                        raise Benutzt(f"Das Laufwerk wird gerade benutzt: {wer}. Bitte dort schließen und nochmal versuchen.")
                    raise Benutzt("Das Laufwerk wird gerade benutzt (offene Dateien oder Fenster). Bitte dort schließen und "
                                  "nochmal versuchen.")
                self._sag("loesen")
            self.pfad = self.treiber = ""

    def ende(self, erzwingen: bool = False):
        """Alles abbauen: aushängen, Gerät weg, Datei weg, Skript beenden."""
        with self._lock:
            if self.pfad:
                try:
                    self.aushaengen(erzwingen)
                except Benutzt:
                    raise
                except LinuxFehler as ex:              # Skript schon weg (z. B. von außen beendet): es hat selbst aufgeräumt
                    self.log(str(ex)); self.pfad = ""
            if self.sock is not None:
                try:
                    self.sock.sendall(b"ende\n")
                    self.sock.shutdown(socket.SHUT_WR)
                except OSError:
                    pass
            if self.proz is not None:
                self._warten()
            if self.dienst is not None:
                self.dienst.ende(3.0)
            self._weg()

    def _warten(self):
        """Das Skript räumt auf und endet – so lange warten, damit danach wirklich nichts mehr da ist."""
        try:
            self.proz.wait(15)
        except subprocess.TimeoutExpired:
            self.log("Das Hilfsprogramm braucht ungewöhnlich lange zum Aufräumen")

    def _ort(self) -> str:
        """Wo das Gerät gerade wirklich eingehängt ist (leer = nirgends) – der Ordner darüber kann inzwischen anders heißen."""
        orte = []
        try:
            with open("/proc/self/mountinfo", "rb") as f:
                for z in f:
                    links, _, rechts = z.partition(b" - ")
                    if rechts.split()[1] == os.fsencode(self.geraet):
                        orte.append(os.fsdecode(re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m.group(1), 8)]), links.split()[4])))
        except (OSError, IndexError):
            pass
        return self.pfad if self.pfad in orte else (orte or [""])[0]

    def lebt(self) -> bool:
        """Läuft das Skript noch, und ist das Laufwerk noch da? (Es könnte jemand von Hand ausgehängt haben.)"""
        if self.proz is None or self.proz.poll() is not None:
            return False
        if self.pfad:
            self.pfad = self._ort()
            return bool(self.pfad)
        return True

    def _weg(self):
        for x in (self._datei, self.sock, self.proz.stderr if self.proz else None):
            try:
                if x is not None:
                    x.close()
            except OSError:
                pass
        self._datei = self.sock = None
        self.geraet = self.pfad = ""


def wer_benutzt(pfad: str) -> list:
    """Welche eigenen Programme haben auf diesem Laufwerk etwas offen? (Programme anderer Benutzer sieht nur root.)"""
    out = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            wege = [f"/proc/{pid}/cwd", f"/proc/{pid}/root"] + [f"/proc/{pid}/fd/{x}" for x in os.listdir(f"/proc/{pid}/fd")]
        except OSError:
            continue
        for w in wege:
            try:
                ziel = os.readlink(w)                  # nur der Name: ein hängendes Netzlaufwerk hält uns so nicht auf
                if ziel == pfad or ziel.startswith(pfad + "/"):
                    with open(f"/proc/{pid}/comm", encoding="utf-8", errors="replace") as f:
                        out[f.read().strip()] = True
                    break
            except OSError:
                continue
    return sorted(out)[:8]
