"""(3.9.7) USB-Stick am Handy als Träger für tropfen/laufwerk: Sektoren lesen und schreiben über UsbPlatte.java"""
from java import jclass

from tropfen.i18n import N_
from tropfen.laufwerk import traeger as T

FRAGE = 120_000                                                    # ms: So lange darf die Frage von Android offen stehen
SAETZE = (N_("Der USB-Stick antwortet nicht."), N_("Der USB-Stick ist nicht mehr da."), N_("Der USB-Stick lässt sich nicht öffnen."), N_("Der USB-Stick ist schon geschlossen."))      # aus UsbPlatte.java und Massenspeicher.java


def _java(): return jclass("de.tropfen.app.UsbPlatte")


def _satz(e) -> str:
    """Aus einer Java-Ausnahme ein Satz für Menschen. „SCSI 3/1100“: So sagt der Stick selbst, was los ist"""
    s = str((e.getMessage() if hasattr(e, "getMessage") else e) or "")
    if s in SAETZE: return s
    if s.startswith("SCSI 3/"): return "Eine Stelle auf dem USB-Stick lässt sich nicht lesen. Er geht vielleicht kaputt – sichere zuerst deine Daten."
    if s.startswith("SCSI 7/"): return "Der USB-Stick ist schreibgeschützt."
    return SAETZE[0]


def sticks(ctx) -> list:
    return [tuple(str(s).split("|", 1)) for s in _java().liste(ctx)]


class UsbTraeger(T.Traeger):
    def __init__(self, ctx, kennung: str, name: str = ""):
        try: nr = int(_java().oeffnen(ctx, kennung, FRAGE))
        except Exception as e: raise T.TraegerFehler(_satz(e)) from e
        if not nr: raise PermissionError("Ohne die Erlaubnis von Android kann Tropfen den USB-Stick nicht öffnen.")
        self.nr = nr; self.bs, sektoren, zu = (int(x) for x in _java().masse(nr)); self.size, self.nur_lesen, self.name = self.bs * sektoren, bool(zu), name or kennung

    def _tun(self, was, *a):
        if not self.nr: raise T.TraegerFehler("Der USB-Stick ist schon geschlossen.")
        try: return getattr(_java(), was)(self.nr, *a)
        except Exception as e: raise T.TraegerFehler(_satz(e)) from e

    def _read(self, off, n): return bytes(self._tun("lesen", off // self.bs, n // self.bs)) if n else b""
    def _write(self, off, data): self._tun("schreiben", off // self.bs, bytes(data))
    def flush(self):
        if not self.nur_lesen: self._tun("sichern")

    def close(self):
        nr, self.nr = self.nr, 0
        if nr: _java().schliessen(nr)
