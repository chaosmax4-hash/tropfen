"""serial.tools.list_ports für Android: angeschlossene USB-Seriell-Adapter."""


class ListPortInfo:
    def __init__(self, device, description):
        self.device = device
        self.name = device
        self.description = description
        self.hwid = description

    def __iter__(self):
        return iter((self.device, self.description, self.hwid))


def comports(include_links=False):
    try:
        from java import jclass
        from tropfen_android import main
        if main.ACT is None: return []
        out = []
        for s in jclass("de.tropfen.app.UsbPtt").list(main.ACT):
            s = str(s)
            dev, _, label = s.partition("|")
            out.append(ListPortInfo(f"USB: {label} [{dev}]", label))
        return out
    except Exception:
        return []
