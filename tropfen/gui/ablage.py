"""Oberfläche: Zwischenablage für Geheimes (3.9.7). Klartext und Schlüssel, die man mit einem Knopf in Tropfen kopiert, verschwinden nach einer
einstellbaren Zeit wieder – aber nur, wenn noch genau das darin steht. Hat man inzwischen etwas anderes kopiert, bleibt es unberührt.

   Windows:  Der Eintrag kommt nicht in den Verlauf (Win + V) und nicht in die Cloud-Zwischenablage. Ob noch dasselbe darin steht, sagt der
             Zähler von Windows, ohne etwas zu lesen.
   Linux:    KDE bekommt das Zeichen, dass es ein Geheimnis ist (kein Eintrag im Verlauf).
   Android:  keine Vorschau, kein Verlauf. Nachsehen darf eine App nur, solange sie vorn ist – sonst holt Tropfen es beim Zurückkommen nach.
Codes (Verschlüsseltes) sind nicht geheim und bleiben liegen."""
import sys
import tkinter as tk

from tropfen.data.config import load_config

WAHL = {20: "nach 20 Sekunden", 40: "nach 40 Sekunden", 120: "nach 2 Minuten", 0: "nie"}
STANDARD = 40
WIN = sys.platform.startswith("win")
_da = {}                                       # was Tropfen zuletzt Geheimes hineingelegt hat: w, text bzw. nummer, uhr


def sekunden() -> int:
    return load_config().get("ablage_leeren", STANDARD)


def satz() -> str:
    """Zusatz für die Meldung nach dem Kopieren („“ = bleibt liegen)."""
    n = sekunden()
    return f"Nach {n} Sekunden verschwindet es wieder aus der Zwischenablage." if n else ""


def geheim(w, text: str) -> bool:
    """Geheimen Text kopieren. False, wenn ein anderes Programm die Zwischenablage gerade festhält."""
    vergessen()
    n, platt = sekunden(), _android()
    if platt is not None:
        platt.clipboard_geheim(text, n); return True
    if WIN:
        nummer = _win_setzen(w.winfo_id(), text)
        if nummer is None: return False
        _da.update(w=w, nummer=nummer)
    else:
        from tropfen.gui.bausteine import kopieren
        if not kopieren(w, text): return False
        try: w.clipboard_append("secret", type="x-kde-passwordManagerHint")
        except Exception: pass                          # nur KDE kennt es, tkweb und macOS nicht
        _da.update(w=w, text=text)
    if n: _da["uhr"] = w.after(1000 * n, leeren)
    return True


def vergessen():
    """Nichts mehr löschen (es wird gleich etwas Neues hineingelegt)."""
    uhr, w = _da.get("uhr"), _da.get("w")
    if uhr is not None:
        try: w.after_cancel(uhr)
        except tk.TclError: pass
    _da.clear()


def leeren():
    """Geheimes jetzt löschen, falls es noch darin steht (Zeit um, gesperrt, Programm zu)."""
    platt = _android()
    if platt is not None: platt.clipboard_leeren(); return
    w, text, nummer = _da.get("w"), _da.get("text"), _da.get("nummer")
    vergessen()
    if w is None: return
    try:
        if nummer is not None: _win_leeren(w.winfo_id(), nummer)
        elif w.clipboard_get() == text: w.clipboard_clear(); w.clipboard_append("")
    except tk.TclError: pass                            # leer, etwas anderes als Text oder das Fenster ist schon zu


def _android():
    """Anbindung ans Handy (tkweb), wenn sie das Leeren selbst übernimmt."""
    try: from tkweb.core import RT
    except ImportError: return None
    return RT.platform if hasattr(RT.platform, "clipboard_geheim") else None


# ---------------------------------------------------------------- Windows
_OHNE_VERLAUF = ("ExcludeClipboardContentFromMonitorProcessing", "CanIncludeInClipboardHistory", "CanUploadToCloudClipboard")


def _api():
    import ctypes
    from ctypes import wintypes as W
    u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    u.OpenClipboard.argtypes, u.SetClipboardData.argtypes, u.SetClipboardData.restype = [W.HWND], [W.UINT, W.HANDLE], W.HANDLE
    u.RegisterClipboardFormatW.argtypes, u.RegisterClipboardFormatW.restype = [W.LPCWSTR], W.UINT
    u.GetClipboardSequenceNumber.restype = W.DWORD
    k.GlobalAlloc.argtypes, k.GlobalAlloc.restype = [W.UINT, ctypes.c_size_t], W.HGLOBAL
    k.GlobalLock.argtypes, k.GlobalLock.restype = [W.HGLOBAL], ctypes.c_void_p
    k.GlobalUnlock.argtypes = k.GlobalFree.argtypes = [W.HGLOBAL]
    return u, k


def _auf(u, fenster) -> bool:
    import time
    for i in range(8):                                  # ein anderes Programm hält sie oft nur ganz kurz
        if u.OpenClipboard(fenster): return True
        time.sleep(0.04)
    return False


def _win_setzen(fenster, text: str):
    """Text und die drei Zeichen „kein Verlauf, keine Cloud“ hineinlegen. Rückgabe: Zählerstand danach oder None."""
    import ctypes
    u, k = _api()

    def legen(art, daten: bytes) -> bool:
        h = k.GlobalAlloc(2, len(daten))                 # GMEM_MOVEABLE; gehört nach SetClipboardData dem System
        if not h: return False
        p = k.GlobalLock(h); ctypes.memmove(p, daten, len(daten)); k.GlobalUnlock(h)
        if u.SetClipboardData(art, h): return True
        k.GlobalFree(h); return False
    if not _auf(u, fenster): return None
    try:
        u.EmptyClipboard()
        ok = legen(13, text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16-le", "surrogatepass") + b"\0\0")          # CF_UNICODETEXT
        for name in _OHNE_VERLAUF: legen(u.RegisterClipboardFormatW(name), bytes(4))
    finally: u.CloseClipboard()
    return u.GetClipboardSequenceNumber() if ok else None


def _win_leeren(fenster, nummer: int):
    u, _k = _api()
    if u.GetClipboardSequenceNumber() != nummer or not _auf(u, fenster): return
    try:
        if u.GetClipboardSequenceNumber() == nummer: u.EmptyClipboard()
    finally: u.CloseClipboard()
