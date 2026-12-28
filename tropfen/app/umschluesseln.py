"""Anwendungs-Schicht: vorhandene .trpf-Dateien auf einen neuen Schlüsselbund umstellen (3.9.7) – einzeln oder einen ganzen Ordner mit allem darin.

   Jede Datei: den passenden gespeicherten Schlüsselbund finden, in einem Zug alt → neu verschlüsseln (nur im Arbeitsspeicher, nie als Klartext auf der
   Platte), die neue Datei ganz lesen und vergleichen, dann erst an die Stelle der alten setzen. Die alte Fassung wird überschrieben und gelöscht.
   Bricht etwas ab, steht dort immer eine vollständige Datei, die alte oder die neue; beim nächsten Mal geht es mit dem Rest weiter."""
import errno, os, stat

from tropfen import resources
from tropfen.app.stapel import _anteile
from tropfen.core import filecheck, filecrypt, teile
from tropfen.core.filecrypt import FILE_EXT
from tropfen.data import loeschen
from tropfen.data.fileio import temp_name
from tropfen.errors import DecodeError, klartext
from tropfen.i18n import t as _t


def dateien(pfade: list) -> list:
    """Alle .trpf aus Dateien und Ordnern (mit Unterordnern; Verknüpfungen bleiben außen vor)."""
    aus = []
    for p in pfade:
        if os.path.isdir(p):
            for d, _u, namen in os.walk(p, followlinks=False):
                aus += [os.path.join(d, n) for n in sorted(namen) if n.lower().endswith(FILE_EXT) and not os.path.islink(os.path.join(d, n))]
        else: aus.append(p)
    return aus


def _ersetzen(alt: str, neu: str) -> None:
    """neu an die Stelle von alt setzen (ein Schritt), die alte Fassung überschreiben. Wo es keine zweiten Namen für eine Datei gibt (FAT, exFAT,
       manche Netzlaufwerke), wird sie nur gelöscht."""
    st = os.stat(alt); rest = temp_name(alt)
    if not st.st_mode & stat.S_IWUSR: raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), alt)      # schreibgeschützt: nicht anfassen
    try: os.link(alt, rest)
    except (OSError, AttributeError, NotImplementedError): rest = None
    try: resources.geduldig(os.replace, neu, alt)
    except OSError:
        if rest: resources.geduldig(os.remove, rest)
        raise
    try: os.chmod(alt, stat.S_IMODE(st.st_mode)); os.utime(alt, ns=(st.st_atime_ns, st.st_mtime_ns))        # Rechte und Datum wie vorher
    except OSError: pass
    if rest: loeschen.weg(rest)


def umschluesseln(pfade: list, neu: tuple, bunde: list, zusatz: int = 0, unterschrift: bytes = None, mehr=()) -> dict:
    """pfade: .trpf-Dateien; neu: (Name, S1, S2, S3, Zusatz); bunde: alle, die in Frage kommen, gleich aufgebaut. mehr: für wen die Dateien außerdem
       sein sollen [(S1, S2, S3, Zusatz)] – dann wird auch neu geschrieben, was der neue Schlüsselbund schon öffnet.
       -> {"fertig": [Pfad], "schon": [Pfad, hat den neuen schon], "fehler": [(Pfad, Grund)], "ohne": [Pfad, eine fremde Unterschrift fiel weg]}"""
    aus, salz = {"fertig": [], "schon": [], "fehler": [], "ohne": []}, os.urandom(32)
    andere = [b for b in bunde if b[1:] != neu[1:]]
    resources.stage("umschluesseln", "Dateien umschlüsseln")
    for i, (p, von, bis) in enumerate(_anteile(pfade)):
        tmp = None
        try:
            with resources.teil(von, bis, _t(f"{i + 1} von {len(pfade)}: {os.path.basename(p)}")):
                with open(p, "rb") as f:
                    if teile.ist_teil(f): raise DecodeError("Diese Datei ist aufgeteilt. Entschlüssele sie zuerst und verschlüssele sie dann neu.")
                name = filecheck.welcher_bund(p, [("", *neu[1:])] + andere)
                if name == "" and not mehr: aus["schon"].append(p); continue
                if name is None: raise DecodeError("Kein gespeicherter Schlüsselbund passt.")
                b = neu if name == "" else next(x for x in andere if x[0] == name); andere.sort(key=lambda x: x[0] != name)      # der nächste passt meist auch hier
                tmp = temp_name(p); weg = filecrypt.umschluesseln(p, tmp, b[1:], neu[1:], zusatz, salz, unterschrift, mehr)["unterschrift_weg"]
                _ersetzen(p, tmp); tmp = None
                if weg: aus["ohne"].append(p)
            aus["fertig"].append(p)
        except resources.Cancelled as e: e.fertig += len(aus["fertig"]); raise
        except (OSError, ValueError, RuntimeError) as e: aus["fehler"].append((p, klartext(e)))
        finally:
            if tmp and os.path.exists(tmp): os.remove(tmp)
    return aus
