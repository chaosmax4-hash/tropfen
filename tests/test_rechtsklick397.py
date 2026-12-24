"""3.9.7: Rechtsklick und Doppelklick im Dateimanager auf Linux und macOS (tropfen/gui/posixshell.py).
   Jeder Eintrag wird wirklich benutzt, so wie es der Dateimanager täte: Befehlszeile aus der Datei lesen, Platzhalter ersetzen,
   ausführen – auch mit Leerzeichen, Anführungszeichen und Umlauten im Namen. Fremde Einstellungen bleiben unverändert.
   Aufruf: python test_rechtsklick397.py ..       (auf einem Mac zusätzlich mit dem echten „automator“)"""
import configparser, os, plistlib, shlex, shutil, subprocess, sys, tempfile, time, xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..")))
if sys.platform.startswith("win"): print("(nur Linux/macOS)\nALLE OK"); sys.exit(0)
D = tempfile.mkdtemp(prefix="rk 397 ü_"); ECHT_MAC = sys.platform == "darwin"
for v in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "APPIMAGE"): os.environ.pop(v, None)
if not ECHT_MAC: os.environ["HOME"] = D                   # echter Mac: Dienste gehören in den echten Benutzerordner (werden wieder entfernt)
from tropfen import i18n
from tropfen.gui import posixshell as P
fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


# Attrappe von Tropfen: schreibt auf, womit es gestartet wurde
ORT = os.path.join(D, "Pro gramme & Co", "Tropfen's Ordner"); os.makedirs(ORT); PROG, LOG = os.path.join(ORT, "Tropfen"), os.path.join(D, "log.txt")
open(PROG, "w").write(f'#!/bin/sh\nfor a in "$@"; do printf "%s\\n" "$a"; done > "{LOG}"\n'); os.chmod(PROG, 0o755); CMD = [PROG]
DATEI, GEHEIM = os.path.join(D, "Brief an 'Anna' & \"Bert\" $5.txt"), os.path.join(D, "geheim ü.txt.trpf")
for f in (DATEI, GEHEIM): open(f, "wb").write(b"TRPFx")


def lauf(args, **kw):
    if os.path.exists(LOG): os.remove(LOG)
    subprocess.run(args, check=True, timeout=60, **kw)
    for _ in range(100):
        if os.path.exists(LOG): break
        time.sleep(0.05)
    return open(LOG, encoding="utf-8").read().splitlines() if os.path.exists(LOG) else None


def exec_zeile(s, dateien):
    """Exec-Zeile einer .desktop-Datei nach der freedesktop-Regel zerlegen (Anführungszeichen, \\-Schutz, %% → %, %F → Dateien)."""
    aus, i, wort, drin, im = [], 0, "", False, False
    while i < len(s):
        c = s[i]
        if im:
            if c == "\\" and i + 1 < len(s): wort += s[i + 1]; i += 1
            elif c == '"': im = False
            else: wort += c
        elif c == '"': im = drin = True
        elif c == " ":
            if drin or wort: aus.append(wort)
            wort, drin = "", False
        else: wort += c
        i += 1
    if drin or wort: aus.append(wort)
    return [x for a in aus for x in (dateien if a == "%F" else dateien[:1] if a == "%f" else [a.replace("%%", "%")])]


if not ECHT_MAC:
    P.MAC = False; P._laufwerke = lambda: False; BIN = os.path.join(D, "bin"); os.makedirs(BIN); echt = os.environ["PATH"]
    for n in ("dolphin", "nemo", "thunar", "nautilus", "caja"): open(os.path.join(BIN, n), "w").write("#!/bin/sh\n"); os.chmod(os.path.join(BIN, n), 0o755)
    ok(P.dateimanager() == [] or shutil.which("nautilus"), "ohne Dateimanager wird keiner erfunden"); nur = P._linux_dateien(CMD)
    ok(len(nur) == 2, "… dann nur Dateityp und Programmeintrag"); os.environ["PATH"] = BIN + os.pathsep + echt
    uca = P._uca_pfad(); os.makedirs(os.path.dirname(uca)); FREMD = '<?xml version="1.0" encoding="UTF-8"?>\n<!-- meine Aktionen -->\n<actions>\n<action>\n\t<icon>utilities-terminal</icon>\n\t<name>Terminal hier öffnen &amp; los</name>\n\t<unique-id>1700000000-1</unique-id>\n\t<command>exo-open --working-directory %f</command>\n\t<patterns>*</patterns>\n\t<directories/>\n</action>\n</actions>\n'
    open(uca, "w", encoding="utf-8").write(FREMD); fremd_skript = os.path.join(P._skript_ordner()[0], "Mein Skript"); os.makedirs(os.path.dirname(fremd_skript)); open(fremd_skript, "w").write("#!/bin/sh\necho tropfen\n")
    ok(not P.files_installed(CMD), "vorher: nicht eingetragen"); i18n.set_language("de"); P.install_files(CMD); ok(P.files_installed(CMD) and not P.files_installed(CMD + ["x"]), "eingetragen; ein anderer Programmort fällt auf")
    # Dateityp und Doppelklick
    m = ET.parse(P._daten("mime", "packages", "tropfen.xml")).getroot(); ns = "{http://www.freedesktop.org/standards/shared-mime-info}"
    ok(m.find(f"{ns}mime-type").get("type") == P.MIME and m.find(f".//{ns}glob").get("pattern") == "*.trpf" and m.find(f".//{ns}match").get("value") == "TRPF", "Dateityp .trpf mit Kennung")
    def ini(p): c = configparser.RawConfigParser(strict=False, interpolation=None); c.optionxform = str; c.read(p, encoding="utf-8"); return c
    d = ini(P._daten("applications", "tropfen.desktop"))["Desktop Entry"]; ok(lauf(exec_zeile(d["Exec"], [GEHEIM])) == [GEHEIM] and P.MIME in d["MimeType"], "Doppelklick auf .trpf startet Tropfen mit der Datei (Leerzeichen, Umlaute, Anführungszeichen im Weg)")
    if shutil.which("update-mime-database"):
        subprocess.run(["update-mime-database", P._daten("mime")], check=True); ok("application/x-tropfen:*.trpf" in open(P._daten("mime", "globs2"), encoding="utf-8").read().replace("50:", ""), "die echte Dateityp-Datenbank nimmt den Eintrag an")
    if shutil.which("desktop-file-validate"): ok(subprocess.run(["desktop-file-validate", P._daten("applications", "tropfen.desktop")]).returncode == 0, "desktop-file-validate: gültig")
    for ordner in (P._daten("kio", "servicemenus"), P._daten("kservices5", "ServiceMenus")):
        for k, verb, was in (("verschluesseln", "--verschluesseln", DATEI), ("entschluesseln", "--oeffnen", GEHEIM)):
            p = os.path.join(ordner, f"tropfen-{k}.desktop"); c = ini(p); ok(os.access(p, os.X_OK) and lauf(exec_zeile(c[f"Desktop Action tropfen_{k}"]["Exec"], [was, D])) == [verb, was, D], f"Dolphin ({os.path.basename(ordner)}): {k}")
    c = ini(P._daten("nemo", "actions", "tropfen-verschluesseln.nemo_action"))["Nemo Action"]; ok(lauf(exec_zeile(c["Exec"].replace("%F", '"' + DATEI.replace('"', '\\"') + '"'), [])) == ["--verschluesseln", DATEI] and c["Quote"] == "double", "Nemo: verschlüsseln")
    for o in P._skript_ordner(): ok(lauf([os.path.join(o, "Mit Tropfen verschlüsseln"), os.path.basename(DATEI)], cwd=D) == ["--verschluesseln", os.path.basename(DATEI)], f"Skript für {'GNOME Dateien' if 'nautilus' in o else 'Caja'}")
    neu = open(uca, encoding="utf-8").read(); a = {x.findtext("unique-id"): x for x in ET.fromstring(neu.encode()).findall("action")}
    ok(set(a) == {"1700000000-1", "tropfen-verschluesseln", "tropfen-entschluesseln"} and lauf(["sh", "-c", a["tropfen-verschluesseln"].findtext("command").replace("%F", shlex.quote(DATEI))]) == ["--verschluesseln", DATEI], "Thunar: neue Aktion neben den eigenen")
    ok(open(uca + P.SICHERUNG, encoding="utf-8").read() == FREMD and os.path.exists(P._daten("icons", "hicolor", "256x256", "apps", "tropfen.png")), "Thunar: Kopie der alten Einstellungen; Symbol kopiert")
    P.install_files(CMD); ok(open(uca, encoding="utf-8").read() == neu, "zweimal eintragen macht nichts doppelt")
    i18n.set_language("en"); ok(not P.files_installed(CMD), "Sprache gewechselt: Einträge werden erneuert"); P.install_files(CMD); o = P._skript_ordner()[0]
    ok(sorted(os.listdir(o)) == ["Decrypt with Tropfen", "Encrypt with Tropfen", "Mein Skript"] and "Terminal hier" in open(uca, encoding="utf-8").read(), "… ohne alte Einträge zurückzulassen"); i18n.set_language("de")
    P.uninstall_files(); rest = [os.path.relpath(os.path.join(w, f), D) for w, _d, fs in os.walk(D) for f in fs if ".local" in w or ".config" in w]
    ok(open(uca, encoding="utf-8").read() == FREMD and os.path.exists(fremd_skript) and not [x for x in rest if "tropfen" in os.path.basename(x).lower() and not x.endswith(P.SICHERUNG)] and P.MIME not in (open(P._einst("mimeapps.list")).read() if os.path.exists(P._einst("mimeapps.list")) else ""), f"abschalten: alles weg, Fremdes unverändert {[x for x in rest if 'mime/' not in x]}")
    open(uca, "w", encoding="utf-8").write("<kaputt"); ok("Thunar" not in P.install_files(CMD) and open(uca, encoding="utf-8").read() == "<kaputt", "unbekannter Aufbau der Thunar-Datei: nicht angefasst")
    os.remove(uca); P.install_files(CMD); ok(len(ET.parse(uca).getroot().findall("action")) >= 2, "Thunar ohne eigene Datei: neu angelegt"); P.uninstall_files()
    # Kann Tropfen hier Laufwerke einbinden: Ordner sperren/entsperren und Doppelklick auf .tlw
    P._laufwerke = lambda: True; open(uca, "w", encoding="utf-8").write(FREMD); P.install_files(CMD); ok(P.files_installed(CMD), "mit Laufwerken: eingetragen")
    ORDNER, TLW = os.path.join(D, "Mein 'privater' Ordner"), os.path.join(D, "Mein Laufwerk.tlw"); os.makedirs(ORDNER); open(TLW, "wb").write(b"x"); arten = ("ordner", "ordner-auf", "ordner-zu")
    d = ini(P._daten("applications", "tropfen-laufwerk.desktop"))["Desktop Entry"]; ok(lauf(exec_zeile(d["Exec"], [TLW])) == ["--laufwerk-oeffnen", TLW] and d["MimeType"] == P.MIME_TLW + ";", "Doppelklick auf .tlw öffnet den Container")
    ok(P.MIME_TLW in {x.get("type") for x in ET.parse(P._daten("mime", "packages", "tropfen.xml")).getroot()}, "Dateityp .tlw")
    c = ini(P._daten("kio", "servicemenus", "tropfen-ordner.desktop")); ok(c["Desktop Entry"]["MimeType"] == "inode/directory;" and all(lauf(exec_zeile(c[f"Desktop Action tropfen_{k}"]["Exec"], [ORDNER, "/zu/viel"])) == [f"--laufwerk-{k}", ORDNER] for k in arten), "Dolphin: Ordner verschlüsseln, entsperren, sperren (Untermenü)")
    for k in arten: c = ini(P._daten("nemo", "actions", f"tropfen-{k}.nemo_action"))["Nemo Action"]; ok(c["Extensions"] == "dir;" and c["Selection"] == "s" and lauf(exec_zeile(c["Exec"].replace("%F", '"' + ORDNER + '"'), [])) == [f"--laufwerk-{k}", ORDNER], f"Nemo: {k}")
    for o in P._skript_ordner(): ok(lauf([os.path.join(o, "Tropfen-Ordner sperren"), ORDNER]) == ["--laufwerk-ordner-zu", ORDNER], f"Skript Ordner sperren für {'GNOME Dateien' if 'nautilus' in o else 'Caja'}")
    a = {x.findtext("unique-id"): x for x in ET.fromstring(open(uca, encoding="utf-8").read().encode()).findall("action")}
    ok(all(a[f"tropfen-{k}"].find("directories") is not None and a[f"tropfen-{k}"].find("text-files") is None and lauf(["sh", "-c", a[f"tropfen-{k}"].findtext("command").replace("%f", shlex.quote(ORDNER))]) == [f"--laufwerk-{k}", ORDNER] for k in arten), "Thunar: Ordner verschlüsseln, entsperren, sperren (nur bei Ordnern)")
    P.uninstall_files(); rest = [f for w, _d, fs in os.walk(D) for f in fs if (".local" in w or ".config" in w) and "tropfen" in f.lower() and not f.endswith(P.SICHERUNG)]
    ok(open(uca, encoding="utf-8").read() == FREMD and not rest and not [x for o in P._skript_ordner() for x in os.listdir(o) if x != "Mein Skript"], f"… und abschalten räumt auch das weg {rest}")
    os.environ["APPIMAGE"] = "/opt/Tropfen.AppImage"; ok(P.launch_command() == ["/opt/Tropfen.AppImage"], "AppImage: der Eintrag zeigt auf die AppImage-Datei"); os.environ.pop("APPIMAGE"); os.environ["PATH"] = echt
# macOS: Aufbau überall prüfen, auf einem echten Mac wirklich ausführen
P.MAC = True; vorher = P._mac_dienste(); P.install_files(CMD); o = P._dienst("Mit Tropfen verschlüsseln")
w, info = plistlib.load(open(os.path.join(o, "document.wflow"), "rb")), plistlib.load(open(os.path.join(o, "Info.plist"), "rb")); befehl = w["actions"][0]["action"]["ActionParameters"]
ok(P.files_installed(CMD) and info["NSServices"][0]["NSMenuItem"]["default"] == "Mit Tropfen verschlüsseln" and befehl["inputMethod"] == 1, "macOS: Schnellaktion angelegt")
ok(lauf(["/bin/sh", "-c", befehl["COMMAND_STRING"], "sh", DATEI, D]) == ["--verschluesseln", DATEI, D], "macOS: der Befehl startet Tropfen mit den gewählten Dateien")
ok("*.TRPF" in P._thunar_text("", ["tropfen"]), "Thunar: „Entschlüsseln“ auch bei .TRPF in Großbuchstaben")
if not ECHT_MAC:                                             # startet Tropfen nicht mehr (verschoben, gelöscht), kommt eine Mitteilung statt gar nichts
    bin_, log = os.path.join(D, "nur-hier"), os.path.join(D, "mitteilung.txt"); os.makedirs(bin_, exist_ok=True)
    with open(os.path.join(bin_, "osascript"), "w") as f: f.write(f'#!/bin/sh\nprintf "%s\\n" "$@" > {shlex.quote(log)}\n')
    os.chmod(os.path.join(bin_, "osascript"), 0o755)
    P.uninstall_files(); P.install_files(["/gibt/es/nicht mehr/Tropfen"]); b2 = plistlib.load(open(os.path.join(o, "document.wflow"), "rb"))["actions"][0]["action"]["ActionParameters"]["COMMAND_STRING"]
    subprocess.run(["/bin/sh", "-c", b2, "sh", DATEI], env={**os.environ, "PATH": bin_ + os.pathsep + os.environ["PATH"]}, timeout=20)
    for _ in range(100):
        if os.path.exists(log) and os.path.getsize(log): break
        time.sleep(0.05)
    m = open(log, encoding="utf-8").read() if os.path.exists(log) else ""
    ok("display notification" in m and "Tropfen ließ sich nicht starten" in m and 'with title "Tropfen"' in m, "macOS: startet Tropfen nicht mehr, sagt eine Mitteilung Bescheid")
    P.uninstall_files(); P.install_files(CMD)
if ECHT_MAC:
    ok(lauf(["automator", "-i", DATEI, os.path.dirname(o)]) == ["--verschluesseln", DATEI], "macOS: „automator“ führt den Dienst wirklich aus")
    ok(subprocess.run(["plutil", "-lint", os.path.join(o, "Info.plist"), os.path.join(o, "document.wflow")]).returncode == 0, "macOS: plutil findet nichts")
i18n.set_language("en"); P.install_files(CMD); ok(len(P._mac_dienste()) == 2 and any("Encrypt with Tropfen" in x for x in P._mac_dienste()), "macOS: Sprache gewechselt – alte Einträge weg")
P.uninstall_files(); ok(P._mac_dienste() == [] and not P.files_installed(CMD), "macOS: abschalten räumt auf"); i18n.set_language("de")
if ECHT_MAC and vorher: P.install_files()
shutil.rmtree(D, ignore_errors=True); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
