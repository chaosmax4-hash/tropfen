"""(3.9.7) Linux: Arbeiten AUF dem eingehängten Tropfen-Laufwerk (kopieren, vergleichen) in einem eigenen Prozess.

Warum? Das Laufwerke-Fenster liefert dem Kernel die entschlüsselten Daten. Würde derselbe Prozess auf dem Laufwerk auch Dateien
lesen und schreiben und dabei hart beendet, wartete er auf sich selbst: Linux könnte ihn nicht beenden, und das Laufwerk
hinge bis zum Neustart. Mit einem zweiten Prozess endet der erste sofort, das Hilfsprogramm räumt auf (linux.py), und der
zweite bekommt nur einen Lesefehler.

Aufruf intern: „tropfen laufwerk-arbeit“ – Auftrag als JSON auf stdin, Fortschritt und Ergebnis als JSON-Zeilen auf stdout."""
import json, os, subprocess, sys


def _aufruf() -> list:
    """Tropfen noch einmal starten: als fertiges Programm (AppImage, tar.gz) oder mit Python."""
    return [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-m", "tropfen"]


def _wurzel() -> str:
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Arbeiter:
    """Dieselben Aufrufe wie in ordner.py, nur in einem eigenen Prozess."""

    def bestand(self, wurzel: str) -> tuple:
        d, o = self._los("bestand", wurzel=wurzel)
        return {k: tuple(v) for k, v in d.items()}, set(o)

    def kopieren(self, quelle: str, ziel: str, say=print):
        self._los("kopieren", say, quelle=quelle, ziel=ziel)

    def vergleichen(self, quelle: str, ziel: str, dateien: dict, ordner=(), say=None) -> list:
        return [tuple(x) for x in self._los("vergleichen", say, quelle=quelle, ziel=ziel, dateien=dateien, ordner=sorted(ordner))]

    def sichern(self, pfad: str):
        self._los("sichern", pfad=pfad)

    def frisch(self, wurzel: str):
        """Neues ext4: nur dieser Benutzer darf hineinsehen, der leere Ordner „lost+found“ kommt weg."""
        self._los("frisch", wurzel=wurzel)

    @staticmethod
    def _los(tun: str, say=None, **was):
        from tropfen.laufwerk.ordner import OrdnerFehler
        frei = getattr(sys, "frozen", False)      # dasselbe Programm, dieselben mitgebrachten Bibliotheken: Umgebung bleibt, wie sie ist
        p = subprocess.Popen(_aufruf() + ["laufwerk-arbeit"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, encoding="ascii", cwd=None if frei else _wurzel())
        try:
            p.stdin.write(json.dumps(dict(was, tun=tun)))      # JSON nur mit ASCII: auch kaputte Dateinamen kommen heil an
            p.stdin.close()
            for z in p.stdout:
                a = json.loads(z)
                if "say" in a:
                    if say:
                        say(a["say"])
                elif "fehler" in a:
                    raise OrdnerFehler(a["fehler"], a.get("liste"))
                else:
                    return a["ergebnis"]
            raise OrdnerFehler(f"Das Kopieren wurde unterbrochen: {p.stderr.read().strip()[-300:] or p.wait()}")
        finally:
            for f in (p.stdin, p.stdout, p.stderr):
                try:
                    f.close()
                except OSError:
                    pass
            p.wait()


def _tun(a: dict, say):
    from tropfen.laufwerk import ordner as O
    if a["tun"] == "bestand":
        d, o = O.bestand(a["wurzel"])
        return d, sorted(o)
    if a["tun"] == "kopieren":
        return O.kopieren(a["quelle"], a["ziel"], say)
    if a["tun"] == "vergleichen":
        return O.vergleichen(a["quelle"], a["ziel"], {k: tuple(v) for k, v in a["dateien"].items()}, a["ordner"], say)
    if a["tun"] == "sichern":
        return O.sichern(a["pfad"])
    if a["tun"] == "frisch":
        os.chmod(a["wurzel"], 0o700)
        try:
            os.rmdir(os.path.join(a["wurzel"], "lost+found"))
        except OSError:
            pass
        return None
    raise ValueError(a["tun"])


def main() -> int:
    raus = lambda **k: (sys.stdout.write(json.dumps(k) + "\n"), sys.stdout.flush())
    try:
        raus(ergebnis=_tun(json.loads(sys.stdin.read()), lambda text: raus(say=text)))
    except BrokenPipeError:
        return 1
    except Exception as ex:
        raus(fehler=str(ex) or repr(ex), liste=getattr(ex, "liste", []))
        return 1
    return 0
