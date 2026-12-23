"""pyserial-Ersatz für Android (Tropfen): nur die Steuerleitungen RTS/DTR für die Sendetaste (PTT) über
   USB-Seriell-Adapter (CP210x – z. B. Digirig –, FTDI, CH34x, PL2303, CDC-ACM). Daten werden nicht übertragen."""
VERSION = "3.5-android"
__version__ = VERSION


class SerialException(OSError):
    pass


def _usb():
    from java import jclass
    return jclass("de.tropfen.app.UsbPtt")


def _act():
    from tropfen_android import main
    if main.ACT is None: raise SerialException("Die App ist gerade nicht im Vordergrund – bitte Tropfen öffnen und noch einmal versuchen.")
    return main.ACT


def device_name(port: str) -> str:
    """„USB: Digirig (cp210x, 10c4:ea60) [/dev/bus/usb/001/002]“ -> „/dev/bus/usb/001/002“."""
    p = str(port or "")
    if p.endswith("]") and "[" in p: return p[p.rindex("[") + 1:-1]
    return p


class Serial:
    def __init__(self, port=None, baudrate=9600, *args, **kw):
        self.port = port
        self.baudrate = baudrate
        self._rts = True
        self._dtr = True
        self._h = None
        if port is not None and not kw.get("do_not_open"):
            self.open()

    @property
    def is_open(self):
        return self._h is not None

    def open(self):
        if self._h is not None: return
        if not self.port: raise SerialException("Kein Anschluss gewählt")
        try:
            self._h = int(_usb().open(_act(), device_name(self.port), 30000))
        except Exception as e:
            raise SerialException(str(e).split("\n")[0]) from None
        self._apply()

    def _apply(self):
        if self._h is None: return
        try:
            _usb().setLines(self._h, bool(self._dtr), bool(self._rts))
        except Exception as e:
            raise SerialException(str(e).split("\n")[0]) from None

    @property
    def rts(self):
        return self._rts

    @rts.setter
    def rts(self, v):
        self._rts = bool(v); self._apply()

    @property
    def dtr(self):
        return self._dtr

    @dtr.setter
    def dtr(self, v):
        self._dtr = bool(v); self._apply()

    def setRTS(self, v=True):
        self.rts = v

    def setDTR(self, v=True):
        self.dtr = v

    def close(self):
        if self._h is not None:
            try: _usb().close(self._h)
            except Exception: pass
            self._h = None

    def write(self, data):
        return len(data)

    def read(self, size=1):
        return b""

    def flush(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()
