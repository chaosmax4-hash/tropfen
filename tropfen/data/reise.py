"""Reisemodus (3.9.7): Tropfen auf einem USB-Stick, ohne Einstellungen auf dem fremden PC zu hinterlassen.

   Gibt es neben dem Programm einen Ordner „Tropfen-Daten“, liegen dort alle Einstellungen, Schlüsselbunde, geladenen Updates und die
   Browser-Erweiterung – sonst wie immer im Benutzerordner. Tropfen trägt sich dann auch nicht in den Rechtsklick ein. Geht nur mit einer Fassung,
   die man mitnehmen kann (portable Zip, AppImage, Mac-App, Quelltext), nicht mit der fest installierten.

   Ehrlich gesagt gehört dazu: Das Betriebssystem merkt sich manches selbst (zuletzt geöffnete Dateien, gestartete Programme). Darauf hat kein
   Programm Einfluss – an einem fremden PC kann außerdem jemand mitlesen."""
import os, shutil, sys

ORDNER = "Tropfen-Daten"


def ort() -> str:
    """Wo der Ordner liegt oder läge – „“, wenn dieses Tropfen nicht zum Mitnehmen ist (fest installiert, Android, Git-Arbeitskopie)."""
    if os.environ.get("ANDROID_ROOT") and os.environ.get("ANDROID_DATA"): return ""
    bild = os.environ.get("APPIMAGE")
    if bild: return os.path.join(os.path.dirname(os.path.abspath(bild)), ORDNER)
    if getattr(sys, "frozen", False):
        d = os.path.dirname(os.path.abspath(sys.executable))
        if sys.platform == "darwin":                                   # …/Tropfen.app/Contents/MacOS: neben die App, nie in sie hinein
            app = os.path.dirname(os.path.dirname(d))
            return os.path.join(os.path.dirname(app), ORDNER) if app.endswith(".app") and "/AppTranslocation/" not in app else ""
        fest = [os.path.join(os.environ.get("LOCALAPPDATA") or "?", "Programs"), os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), "/usr", "/opt"]
        nc = lambda p: os.path.normcase(os.path.abspath(p)) + os.sep
        return "" if any(f and nc(d).startswith(nc(f)) for f in fest) else os.path.join(d, ORDNER)
    d = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(d, ORDNER) if os.path.isfile(os.path.join(d, "Tropfen.pyw")) and not os.path.exists(os.path.join(d, ".git")) else ""


def ordner() -> str:
    """Einstellungsordner im Reisemodus, sonst „“."""
    d = ort()
    return d if d and os.path.isdir(d) and not os.environ.get("TROPFEN_CONFIG") else ""


def an() -> bool: return bool(ordner())


def hindernis() -> str:
    """Warum sich der Reisemodus hier nicht einschalten lässt – „“ = geht."""
    from tropfen.i18n import N_
    d = ort()
    if not d: return N_("Dieses Tropfen ist fest installiert. Der Reisemodus geht mit der Fassung zum Mitnehmen: Windows „portable.zip“, Linux AppImage, macOS die App im Zip.")
    if os.environ.get("TROPFEN_CONFIG"): return N_("Die Einstellungen liegen schon an einem eigenen Ort (TROPFEN_CONFIG).")
    if not os.access(os.path.dirname(d), os.W_OK): return N_("In den Ordner, in dem Tropfen liegt, lässt sich nichts schreiben.")
    return ""


def einschalten(alt: str):
    """Einstellungen und Schlüsselbunde aus alt (bisheriger Einstellungsordner) neben das Programm kopieren. Die alten bleiben, wo sie sind.
       Erst wenn alles kopiert ist, gilt der neue Ordner: Bis dahin heißt er anders."""
    grund = hindernis()
    if grund: raise ValueError(grund)
    ziel = ort()
    if os.path.lexists(ziel): raise ValueError("Der Reisemodus ist schon an.")
    neu = ziel + ".neu"
    shutil.rmtree(neu, ignore_errors=True); os.mkdir(neu)
    try:
        for n in sorted(os.listdir(alt)) if os.path.isdir(alt) else []:
            q, z = os.path.join(alt, n), os.path.join(neu, n)
            if os.path.isdir(q): shutil.copytree(q, z)
            elif os.path.isfile(q): shutil.copy2(q, z)
        os.replace(neu, ziel)
    except BaseException:
        shutil.rmtree(neu, ignore_errors=True); raise


def ausschalten(zurueck: str):
    """Wieder die Einstellungen im Benutzerordner nehmen. Gibt es dort noch keine, zieht der Inhalt von „Tropfen-Daten“ dorthin um; sonst bleibt der
       Ordner unter einem anderen Namen liegen (nichts wird überschrieben und nichts gelöscht). Rückgabe: Ort des liegen gebliebenen Ordners oder „“."""
    d = ordner()
    if not d: raise ValueError("Der Reisemodus ist nicht an.")
    if not os.path.isdir(zurueck) or not os.listdir(zurueck):
        os.makedirs(os.path.dirname(zurueck), exist_ok=True)
        if os.path.isdir(zurueck): os.rmdir(zurueck)
        shutil.copytree(d, zurueck); shutil.rmtree(d, ignore_errors=True)
        if not os.path.isdir(d): return ""
    i, weg = 1, d + " (alt)"
    while os.path.lexists(weg): i += 1; weg = f"{d} (alt {i})"
    os.replace(d, weg)
    return weg
