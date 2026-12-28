"""Oberfläche (3.9.7): Rechtsklick und Doppelklick im Dateimanager von Linux und macOS – das Gegenstück zu winshell.py.

   Nur für den angemeldeten Benutzer (Ordner im eigenen Benutzerverzeichnis), ohne Administratorrechte, jederzeit entfernbar:
     Linux   Doppelklick auf .trpf (Dateityp „application/x-tropfen“ + Programmeintrag tropfen.desktop) und Rechtsklick
             „Mit Tropfen verschlüsseln/entschlüsseln“ in Dolphin (KDE), Nemo (Cinnamon), Thunar (XFCE) sowie Dateien/Nautilus
             (GNOME) und Caja (MATE) – dort unter „Skripte“, weil GNOME fremden Programmen keinen eigenen Eintrag gibt.
             Kann Tropfen hier Laufwerke einbinden (laufwerk/linux.py): dazu Rechtsklick auf Ordner (verschlüsseln an
             seinem Platz, entsperren, sperren) und Doppelklick auf Container (.tlw)
     macOS   Rechtsklick → Schnellaktionen/Dienste „Mit Tropfen verschlüsseln/entschlüsseln“ (Automator-Dienst);
             Doppelklick auf .trpf bringt das Programm selbst mit (Tropfen.app, packaging/build_pc.py)
   Eingetragen wird nur, was es gibt: der Eintrag für Thunar z. B. nur, wenn Thunar da ist. Fremde Einstellungen (Thunar
   hält alle Aktionen in EINER Datei) bleiben Zeichen für Zeichen erhalten; vor der ersten Änderung entsteht eine Kopie."""
import os, plistlib, re, shlex, shutil, subprocess, sys

from tropfen.i18n import t

MIME = "application/x-tropfen"
MIME_TLW = "application/x-tropfen-laufwerk"
MARKE = "tropfen"                                          # so beginnen alle eigenen Dateien und Kennungen
VERBEN = (("verschluesseln", "Mit Tropfen verschlüsseln", "--verschluesseln"), ("entschluesseln", "Mit Tropfen entschlüsseln", "--oeffnen"))
# Ordner wie BitLocker – dieselben Texte wie im Windows-Explorer (winshell.ORDNER_VERBEN), immer genau EIN Ordner
ORDNER = (("ordner", "Ordner verschlüsseln (bleibt an seinem Platz)…", "--laufwerk-ordner"), ("ordner-auf", "Tropfen-Ordner entsperren", "--laufwerk-ordner-auf"),
          ("ordner-zu", "Tropfen-Ordner sperren", "--laufwerk-ordner-zu"))
SICHERUNG = ".tropfen-sicherung"
MAC = sys.platform == "darwin"


def _haus(*teile) -> str: return os.path.join(os.path.expanduser("~"), *teile)
def _daten(*teile) -> str: return os.path.join(os.environ.get("XDG_DATA_HOME") or _haus(".local", "share"), *teile)
def _einst(*teile) -> str: return os.path.join(os.environ.get("XDG_CONFIG_HOME") or _haus(".config"), *teile)


def launch_command() -> list:
    """Befehl (als Liste), mit dem der Dateimanager Tropfen startet: AppImage, fertiges Programm oder Python + Tropfen.pyw."""
    if os.environ.get("APPIMAGE"): return [os.environ["APPIMAGE"]]
    if getattr(sys, "frozen", False): return [sys.executable]
    return [sys.executable, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "Tropfen.pyw")]


def _exec(cmd: list, *rest) -> str:
    """Exec-Zeile einer .desktop-Datei: Argumente nach der freedesktop-Regel in Anführungszeichen, „%“ verdoppelt."""
    q = lambda a: '"' + re.sub(r'(["`$\\])', r"\\\1", a).replace("%", "%%") + '"' if re.search(r"[^\w@+=:,./-]", a) else a
    return " ".join([q(a) for a in cmd] + list(rest))


def _schreiben(p: str, text: str, ausfuehrbar: bool = False) -> str:
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".neu"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f: f.write(text)
    os.chmod(tmp, 0o755 if ausfuehrbar else 0o644); os.replace(tmp, p)
    return p


def _still(*args) -> bool:
    """Hilfsprogramm des Systems aufrufen, wenn es da ist (Datenbanken auffrischen) – nie ein Fehler."""
    if not shutil.which(args[0]): return False
    try: return subprocess.run(args, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError): return False


# ---------------------------------------------------------------- Linux
def _laufwerke() -> bool:
    """Kann Tropfen hier Laufwerke und Ordner selbst einbinden?"""
    from tropfen.laufwerk import linux
    return linux.geht()


def _da(programm: str, *ordner) -> bool: return bool(shutil.which(programm)) or any(os.path.isdir(o) for o in ordner)


def dateimanager() -> list:
    """Gefundene Dateimanager (für Linux) mit ihrem Namen in der Oberfläche."""
    alle = (("dolphin", "Dolphin", []), ("nemo", "Nemo", []), ("thunar", "Thunar", [_einst("Thunar")]), ("nautilus", "Dateien (GNOME)", []), ("caja", "Caja", []))
    return [(k, n) for k, n, o in alle if _da(k, *o)]


def _mime_xml() -> str:
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="{MIME}">
    <comment>Tropfen file (encrypted)</comment>
    <comment xml:lang="de">Tropfen-Datei (verschlüsselt)</comment>
    <comment xml:lang="ja">Tropfen ファイル（暗号化済み）</comment>
    <comment xml:lang="zh_CN">Tropfen 文件（已加密）</comment>
    <icon name="tropfen"/>
    <magic priority="60"><match type="string" offset="0" value="TRPF"/></magic>
    <glob pattern="*.trpf"/>
  </mime-type>
  <mime-type type="{MIME_TLW}">
    <comment>Tropfen drive (encrypted)</comment>
    <comment xml:lang="de">Tropfen-Laufwerk (verschlüsselt)</comment>
    <comment xml:lang="ja">Tropfen ドライブ（暗号化済み）</comment>
    <comment xml:lang="zh_CN">Tropfen 驱动器（已加密）</comment>
    <icon name="tropfen"/>
    <glob pattern="*.tlw"/>
  </mime-type>
</mime-info>
'''


def _desktop(cmd) -> str:
    return f'''[Desktop Entry]
Type=Application
Name=Tropfen
Comment={t("Verschlüsselung S1/S2/S3 für Text und Dateien")}
Exec={_exec(cmd, "%F")}
Icon=tropfen
Terminal=false
Categories=Utility;Security;
MimeType={MIME};
Actions=sperren;
X-Tropfen=1

[Desktop Action sperren]
Name={t("Alles sperren")}
Icon=tropfen
Exec={_exec(cmd, "sperren")}
'''


def _desktop_tlw(cmd) -> str:
    return f'''[Desktop Entry]
Type=Application
Name={t("Tropfen-Laufwerk")}
Exec={_exec(cmd, "--laufwerk-oeffnen", "%f")}
Icon=tropfen
Terminal=false
NoDisplay=true
MimeType={MIME_TLW};
X-Tropfen=1
'''


def _dolphin(cmd) -> dict:
    kopf = "[Desktop Entry]\nType=Service\nX-KDE-ServiceTypes=KonqPopupMenu/Plugin\nServiceTypes=KonqPopupMenu/Plugin\n"
    aus = {f"tropfen-{k}.desktop": f"{kopf}X-KDE-Priority=TopLevel\nMimeType={'all/all' if k == 'verschluesseln' else MIME};\nActions={MARKE}_{k};\n\n"
           f"[Desktop Action {MARKE}_{k}]\nName={t(name)}\nIcon=tropfen\nExec={_exec(cmd, verb, '%F')}\n" for k, name, verb in VERBEN}
    if _laufwerke():                                       # Ordner: Untermenü „Tropfen“ wie im Windows-Explorer
        aus["tropfen-ordner.desktop"] = f"{kopf}X-KDE-Submenu=Tropfen\nMimeType=inode/directory;\nActions={';'.join(f'{MARKE}_{k}' for k, _n, _v in ORDNER)};\n" + "".join(
            f"\n[Desktop Action {MARKE}_{k}]\nName={t(name)}\nIcon=tropfen\nExec={_exec(cmd, verb, '%f')}\n" for k, name, verb in ORDNER)
    return aus


def _nemo(cmd) -> dict:
    return {f"tropfen-{k}.nemo_action": f"[Nemo Action]\nActive=true\nName={t(name)}\nComment={t(name)}\nExec={_exec(cmd, verb, '%F')}\nIcon-Name=tropfen\n"
            f"Selection={'s' if k.startswith('ordner') else 'notnone'}\nExtensions={'any' if k == 'verschluesseln' else 'dir' if k.startswith('ordner') else 'trpf'};\nQuote=double\n"
            for k, name, verb in VERBEN + (ORDNER if _laufwerke() else ())}


def _skripte(cmd) -> dict:
    return {t(name): f"#!/bin/sh\n# {MARKE}: angelegt von Tropfen („Rechtsklick…“ im Hauptfenster), dort auch wieder abschaltbar\n"
            f"exec {' '.join(shlex.quote(a) for a in cmd)} {verb} \"$@\"\n" for _k, name, verb in VERBEN + (ORDNER if _laufwerke() else ())}


_UCA = re.compile(r"[ \t]*<action>(?:(?!</action>).)*?<unique-id>tropfen-(?:(?!</action>).)*?</action>[ \t]*\n?", re.S)


def _uca_pfad() -> str: return _einst("Thunar", "uca.xml")


def _thunar_text(alt: str, cmd=None) -> str:
    """uca.xml ohne (cmd=None) bzw. mit den Tropfen-Aktionen; alles andere bleibt, wie es ist."""
    text = _UCA.sub("", alt)
    if cmd is None: return text
    x = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    dateien = "\t<audio-files/>\n\t<image-files/>\n\t<other-files/>\n\t<text-files/>\n\t<video-files/>\n"
    aktion = lambda k, name, verb, platz, unter, muster, wofuer: (
        f"<action>\n\t<icon>tropfen</icon>\n\t<name>{x(t(name))}</name>\n\t<submenu>{unter}</submenu>\n\t<unique-id>tropfen-{k}</unique-id>\n"
        f"\t<command>{x(' '.join(shlex.quote(a) for a in cmd))} {verb} {platz}</command>\n\t<description>{x(t(name))}</description>\n\t<range></range>\n"
        f"\t<patterns>{muster}</patterns>\n{wofuer}</action>\n")
    neu = "".join(aktion(k, name, verb, "%F", "", "*" if k == "verschluesseln" else "*.trpf;*.TRPF", ("\t<directories/>\n" if k == "verschluesseln" else "") + dateien) for k, name, verb in VERBEN)
    if _laufwerke(): neu += "".join(aktion(k, name, verb, "%f", "Tropfen", "*", "\t<directories/>\n") for k, name, verb in ORDNER)
    i = text.rfind("</actions>")
    if i < 0:
        if text.strip(): raise ValueError("unerwarteter Aufbau")    # lieber nichts ändern
        return f'<?xml version="1.0" encoding="UTF-8"?>\n<actions>\n{neu}</actions>\n'
    return text[:i] + neu + text[i:]


def _thunar(cmd) -> bool:
    p = _uca_pfad(); alt = None
    try:
        with open(p, encoding="utf-8") as f: alt = f.read()
    except FileNotFoundError:
        if cmd is None: return False
        try:
            with open("/etc/xdg/Thunar/uca.xml", encoding="utf-8") as f: alt = f.read()      # sonst fielen die Standard-Aktionen weg
        except OSError: alt = ""
    neu = _thunar_text(alt, cmd)
    if neu == alt: return True
    if os.path.exists(p) and not os.path.exists(p + SICHERUNG): shutil.copy2(p, p + SICHERUNG)
    _schreiben(p, neu); return True


def _skript_ordner() -> list:
    return [o for prog, o in (("nautilus", _daten("nautilus", "scripts")), ("caja", _einst("caja", "scripts"))) if _da(prog, o)]


def _symbol() -> None:
    """Programmsymbol in die üblichen Ordner (Menü, Rechtsklick, Dateityp)."""
    q, z = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tropfen.png"), _daten("icons", "hicolor", "256x256", "apps", "tropfen.png")
    if os.path.exists(q): os.makedirs(os.path.dirname(z), exist_ok=True); shutil.copyfile(q, z)


def _linux_dateien(cmd) -> dict:
    """{Pfad: (Inhalt, ausführbar)} aller Dateien, die Tropfen für die gefundenen Dateimanager anlegt."""
    da = {k for k, _n in dateimanager()}
    aus = {_daten("mime", "packages", "tropfen.xml"): (_mime_xml(), False), _daten("applications", "tropfen.desktop"): (_desktop(cmd), False)}
    if _laufwerke(): aus[_daten("applications", "tropfen-laufwerk.desktop")] = (_desktop_tlw(cmd), False)
    if "dolphin" in da:                                    # neuere (kio) und ältere (kservices5) KDE-Fassungen; „ausführbar“ verlangt KDE
        for o in (_daten("kio", "servicemenus"), _daten("kservices5", "ServiceMenus")):
            for n, s in _dolphin(cmd).items(): aus[os.path.join(o, n)] = (s, True)
    if "nemo" in da:
        for n, s in _nemo(cmd).items(): aus[_daten("nemo", "actions", n)] = (s, False)
    for o in _skript_ordner():
        for n, s in _skripte(cmd).items(): aus[os.path.join(o, n)] = (s, True)
    return aus


def _eigene(p: str) -> bool:
    """Nur Dateien anfassen, die Tropfen angelegt hat."""
    try:
        with open(p, encoding="utf-8") as f: return MARKE in f.read(4096).lower()
    except (OSError, UnicodeDecodeError): return False


# ---------------------------------------------------------------- macOS
def _dienst(name: str) -> str: return _haus("Library", "Services", name + ".workflow", "Contents")


def _workflow(cmd, verb: str) -> dict:
    """Automator-Dienst „Shell-Skript ausführen“ mit den gewählten Dateien als Argumente."""
    u = lambda i: f"7B0F3C52-5A1E-4C0B-9A77-54524F50000{i}"
    # Automator meldet immer Erfolg, weil Tropfen im Hintergrund startet. Klappt der Start nicht (Programm verschoben oder gelöscht), sagt
    # eine Mitteilung Bescheid – vorher passierte einfach nichts.
    satz = t("Tropfen ließ sich nicht starten. Öffne Tropfen und schalte den Rechtsklick unter „Einstellungen“ noch einmal ein.").replace("\\", "").replace('"', "")
    meldung = shlex.quote(f'display notification "{satz}" with title "Tropfen"')
    skript = f"({' '.join(shlex.quote(a) for a in cmd)} {verb} \"$@\" >/dev/null 2>&1 || osascript -e {meldung}) >/dev/null 2>&1 &"
    return {"AMApplicationBuild": "523", "AMApplicationVersion": "2.10", "AMDocumentVersion": "2",
            "actions": [{"action": {
                "AMAccepts": {"Container": "List", "Optional": True, "Types": ["com.apple.cocoa.string"]}, "AMActionVersion": "2.0.3", "AMApplication": ["Automator"],
                "AMParameterProperties": {k: {} for k in ("COMMAND_STRING", "CheckedForUserDefaultShell", "inputMethod", "shell", "source")},
                "AMProvides": {"Container": "List", "Types": ["com.apple.cocoa.string"]},
                "ActionBundlePath": "/System/Library/Automator/Run Shell Script.action", "ActionName": "Run Shell Script",
                "ActionParameters": {"COMMAND_STRING": skript, "CheckedForUserDefaultShell": True,
                                     "inputMethod": 1, "shell": "/bin/sh", "source": ""},
                "BundleIdentifier": "com.apple.RunShellScript", "CFBundleVersion": "2.0.3", "CanShowSelectedItemsWhenRun": False, "CanShowWhenRun": True,
                "Category": ["AMCategoryUtilities"], "Class Name": "RunShellScriptAction", "InputUUID": u(1), "OutputUUID": u(2), "UUID": u(3), "Keywords": ["Shell"],
                "UnlocalizedApplications": ["Automator"], "isViewVisible": 1}, "isViewVisible": 1}],
            "connectors": {},
            "workflowMetaData": {"serviceApplicationBundleID": "com.apple.finder", "serviceInputTypeIdentifier": "com.apple.Automator.fileSystemObject",
                                 "serviceOutputTypeIdentifier": "com.apple.Automator.nothing", "serviceProcessesInput": 0,
                                 "workflowTypeIdentifier": "com.apple.Automator.servicesMenu"}}


def _mac_an(cmd) -> list:
    aus = []
    for k, name, verb in VERBEN:
        o = _dienst(t(name)); os.makedirs(o, exist_ok=True)
        info = {"CFBundleIdentifier": f"io.github.chaosmax4-hash.tropfen.dienst.{k}", "CFBundleName": t(name), "NSServices": [{
            "NSMenuItem": {"default": t(name)}, "NSMessage": "runWorkflowAsService", "NSRequiredContext": {"NSApplicationIdentifier": "com.apple.finder"},
            "NSSendFileTypes": ["public.item"]}]}
        for n, d in (("Info.plist", info), ("document.wflow", _workflow(cmd, verb))):
            with open(os.path.join(o, n), "wb") as f: plistlib.dump(d, f)
        aus.append(t(name))
    _still("/System/Library/CoreServices/pbs", "-update")
    return aus


def _mac_dienste() -> list:
    """Ordner aller Tropfen-Dienste (in jeder Sprache)."""
    aus, wurzel = [], _haus("Library", "Services")
    for n in (sorted(os.listdir(wurzel)) if os.path.isdir(wurzel) else []):
        try:
            with open(os.path.join(wurzel, n, "Contents", "Info.plist"), "rb") as f: k = plistlib.load(f).get("CFBundleIdentifier", "")
        except (OSError, ValueError, plistlib.InvalidFileException): continue
        if str(k).startswith("io.github.chaosmax4-hash.tropfen.dienst."): aus.append(os.path.join(wurzel, n))
    return aus


# ---------------------------------------------------------------- gemeinsam (gleiche Namen wie in winshell)
def install_files(cmd: list = None) -> list:
    """Alles eintragen. Rückgabe: was es jetzt gibt (für die Meldung)."""
    cmd = cmd or launch_command()
    uninstall_files(still=True)                            # andere Sprache/anderer Ort: alte Einträge weg
    if MAC: return ["Rechtsklick → Schnellaktionen: " + ", ".join(_mac_an(cmd))]
    _symbol()
    for p, (s, x) in _linux_dateien(cmd).items(): _schreiben(p, s, x)
    da = dateimanager()
    if "thunar" in [k for k, _n in da]:
        try: _thunar(cmd)
        except (OSError, ValueError): da = [x for x in da if x[0] != "thunar"]
    _still("update-mime-database", _daten("mime")); _still("update-desktop-database", _daten("applications"))
    _still("xdg-mime", "default", "tropfen.desktop", MIME)
    if _laufwerke(): _still("xdg-mime", "default", "tropfen-laufwerk.desktop", MIME_TLW)
    _still("kbuildsycoca6") or _still("kbuildsycoca5")
    return ["Doppelklick auf .trpf und .tlw" if _laufwerke() else "Doppelklick auf .trpf"] + [n for _k, n in da]


def uninstall_files(still: bool = False) -> None:
    if MAC:
        for o in _mac_dienste(): shutil.rmtree(o, ignore_errors=True)
        if not still: _still("/System/Library/CoreServices/pbs", "-update")
        return
    orte = [_daten("mime", "packages"), _daten("applications"), _daten("kio", "servicemenus"), _daten("kservices5", "ServiceMenus"), _daten("nemo", "actions"),
            _daten("nautilus", "scripts"), _einst("caja", "scripts")]
    for o in orte:
        for n in (os.listdir(o) if os.path.isdir(o) else []):
            p = os.path.join(o, n); skript = o.endswith("scripts")
            if (n.startswith("tropfen") or skript) and os.path.isfile(p) and _eigene(p) and (not skript or f"# {MARKE}: angelegt von Tropfen" in open(p, encoding="utf-8").read(400)): os.remove(p)
    try: _thunar(None)
    except (OSError, ValueError): pass
    if still: return
    try:                                                   # Zuordnung „.trpf → tropfen.desktop“ (xdg-mime) und Symbol
        with open(_einst("mimeapps.list"), encoding="utf-8") as f: alt = f.readlines()
        neu = [z for z in alt if z.strip().rstrip(";") not in (f"{MIME}=tropfen.desktop", f"{MIME_TLW}=tropfen-laufwerk.desktop")]
        if neu != alt: _schreiben(_einst("mimeapps.list"), "".join(neu))
    except (OSError, UnicodeDecodeError): pass
    try: os.remove(_daten("icons", "hicolor", "256x256", "apps", "tropfen.png"))
    except OSError: pass
    _still("update-mime-database", _daten("mime")); _still("update-desktop-database", _daten("applications"))


def files_installed(cmd: list = None, _lang: str = None) -> bool:
    """Eingetragen – mit genau diesem Befehl und in der jetzigen Sprache?"""
    cmd = cmd or launch_command()
    if MAC:
        try:
            for _k, name, verb in VERBEN:
                with open(os.path.join(_dienst(t(name)), "document.wflow"), "rb") as f:
                    if plistlib.load(f) != _workflow(cmd, verb): return False
            return True
        except (OSError, ValueError, plistlib.InvalidFileException): return False
    try:
        for p, (s, _x) in _linux_dateien(cmd).items():
            with open(p, encoding="utf-8") as f:
                if f.read() != s: return False
        if "thunar" in [k for k, _n in dateimanager()]:
            with open(_uca_pfad(), encoding="utf-8") as f: u = f.read()
            if _thunar_text(u, cmd) != u: return False
        return True
    except (OSError, UnicodeDecodeError, ValueError): return False
