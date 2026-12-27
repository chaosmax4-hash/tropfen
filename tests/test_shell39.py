"""3.9 Explorer/„Senden an“/Drag & Drop (62, 63): Pfade → passende Aktion; Startargumente; Windows-Registry-Befehle."""
import os, sys, tempfile, types
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_tk")); sys.path.insert(0, HERE); sys.path.append(os.path.join(HERE, "stubs_full"))
D = tempfile.mkdtemp(); os.environ["HOME"] = D; os.environ["TROPFEN_CONFIG"] = os.path.join(D, "c", "e.json")
from loadmod import load
N = load(os.path.join(HERE, ".."), "NEW")
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n); fails += not c
app = N.App(); Q = []; app.after = lambda ms, fn: Q.append(fn)
calls = []
app.folder_encrypt = lambda p=None, m=None: calls.append(("ordner", p))
app.file_encrypt = lambda p=None: calls.append(("enc", p))
app.file_decrypt = lambda p=None: calls.append(("dec", p))
app.files_encrypt = lambda p=None: calls.append(("mehrere", p))
f = os.path.join(D, "brief.txt"); open(f, "w").write("x"); t = os.path.join(D, "brief.txt.trpf"); open(t, "wb").write(b"TRPF")
d = os.path.join(D, "Ordner"); os.makedirs(d)
app.open_paths([t, d, f, os.path.join(D, "gibtsnicht")])
for _ in range(5):
    while Q: Q.pop(0)()
ok(calls == [("dec", t), ("mehrere", [d, f])], f"Drop/Explorer: gemischt – .trpf → entschlüsseln, der Rest danach auf einmal verschlüsseln {calls}")
for p, soll in (([t], ("dec", t)), ([d], ("ordner", d)), ([f], ("enc", f))):
    calls.clear(); app.open_paths(p)
    while Q: Q.pop(0)()
    ok(calls == [soll], f"Drop/Explorer: {os.path.basename(p[0])} allein → {soll[0]}")
calls.clear(); app.open_paths([t], "--verschluesseln"); ok(calls == [("enc", t)], "Rechtsklick „verschlüsseln“ auf .trpf verschlüsselt")
# Startargumente
import tropfen.__main__ as M, tropfen.gui.app as A
seen = {}
A.run = lambda view=None, open_paths=None, verb="--oeffnen": seen.update(paths=open_paths, verb=verb)
sys.argv = ["Tropfen.pyw", f]; M.main(); ok(seen == {"paths": [f], "verb": "--oeffnen"}, "aufs Programmsymbol gezogen (Pfad als Argument) → Oberfläche öffnet ihn")
sys.argv = ["Tropfen.pyw", "--verschluesseln", d]; M.main(); ok(seen == {"paths": [d], "verb": "--verschluesseln"}, "Explorer: --verschluesseln ORDNER")
# Registry (Windows simuliert)
from tropfen.gui import winshell
REG = {}
class K:
    def __init__(s, p): s.p = p
    def __enter__(s): return s
    def __exit__(s, *a): pass
def _open(h, p, *a):
    if not any(k == p or k.startswith(p + "\\") for k, _n in REG): raise FileNotFoundError(p)
    return K(p)
def _query(k, name):
    if (k.p, name) not in REG: raise FileNotFoundError(name)
    return REG[(k.p, name)], 1
def _enum(k, i):
    unter = sorted({kk[len(k.p) + 1:].split("\\")[0] for kk, _n in REG if kk.startswith(k.p + "\\")})
    if i >= len(unter): raise OSError("keine weiteren")
    return unter[i]
def _delkey(h, p):
    if any(k.startswith(p + "\\") for k, _n in REG): raise PermissionError("hat noch Unterschlüssel")
    for x in [x for x in REG if x[0] == p]: del REG[x]
fake = types.SimpleNamespace(HKEY_CURRENT_USER=1, REG_SZ=1, KEY_ALL_ACCESS=1,
    CreateKey=lambda h, p: K(p), SetValueEx=lambda k, name, _r, _t, v: REG.__setitem__((k.p, name), v),
    OpenKey=_open, QueryValueEx=_query, EnumKey=_enum, DeleteKey=_delkey, DeleteValue=lambda k, name: REG.pop((k.p, name)))
sys.modules["winreg"] = fake; winshell.sys = types.SimpleNamespace(platform="win32", executable=sys.executable, frozen=False)
os.environ["APPDATA"] = D; os.makedirs(os.path.join(D, "Microsoft", "Windows", "SendTo"))
done = winshell.install('"C:\\Python\\pythonw.exe" "C:\\Tropfen\\Tropfen.pyw"')
ok(REG[(r"Software\Classes\.trpf", "")] == "Tropfen.Datei" and '--oeffnen "%1"' in REG[(r"Software\Classes\Tropfen.Datei\shell\open\command", "")]
   and '--verschluesseln "%1"' in REG[(r"Software\Classes\*\shell\TropfenVerschluesseln\command", "")]
   and (r"Software\Classes\Directory\shell\TropfenVerschluesseln\command", "") not in REG
   and os.path.exists(os.path.join(D, "Microsoft", "Windows", "SendTo", "Tropfen.cmd")), "Explorer-Einbindung: .trpf-Doppelklick, Rechtsklick Datei/Ordner, „Senden an“ (nur HKCU) – " + ", ".join(done))
# (3.9.7) Laufwerke im Explorer: Rechtsklick auf ein Laufwerk → „Tropfen“ (Untermenü), .tlw-Container per Doppelklick
C = r"Software\Classes"
# (3.9.7) Ordner wie BitLocker: Rechtsklick auf einen Ordner → „Tropfen“ → verschlüsseln (bleibt an seinem Platz) …
OM = rf"{C}\Directory\ContextMenus\Tropfen\shell"
ok(REG.get((rf"{C}\Directory\shell\Tropfen", "ExtendedSubCommandsKey")) == r"Directory\ContextMenus\Tropfen"
   and '--laufwerk-ordner "%1"' in REG[(rf"{OM}\1ordner\command", "")]
   and '--laufwerk-ordner-auf "%1"' in REG[(rf"{OM}\2auf\command", "")]
   and '--laufwerk-ordner-zu "%1"' in REG[(rf"{OM}\3zu\command", "")]
   and '--verschluesseln "%1"' in REG[(rf"{OM}\4datei\command", "")]
   and (rf"{OM}\1ordner", "HasLUAShield") in REG and (rf"{OM}\4datei", "HasLUAShield") not in REG,
   "Ordner im Explorer: Untermenü „Tropfen“ – verschlüsseln an Ort und Stelle, entsperren, sperren (mit Schild), "
   "als .trpf verschicken; der alte Einzel-Eintrag (nur .trpf) ist weg")
ok(REG.get((rf"{C}\Drive\shell\Tropfen", "ExtendedSubCommandsKey")) == r"Drive\ContextMenus\Tropfen"
   and '--laufwerk-verschluesseln "%1"' in REG[(rf"{C}\Drive\ContextMenus\Tropfen\shell\1verschluesseln\command", "")]
   and '--laufwerk-sperren "%1"' in REG[(rf"{C}\Drive\ContextMenus\Tropfen\shell\2sperren\command", "")]
   and (rf"{C}\Drive\ContextMenus\Tropfen\shell\1verschluesseln", "HasLUAShield") in REG
   and REG[(rf"{C}\.tlw", "")] == "Tropfen.Laufwerk"
   and '--laufwerk-oeffnen "%1"' in REG[(rf"{C}\Tropfen.Laufwerk\shell\open\command", "")],
   "Laufwerke im Explorer: Untermenü „Tropfen“ (Verschlüsseln/Sperren/Verwalten, mit Schild), .tlw-Doppelklick")
from tropfen import i18n
i18n.set_language("en"); REG.clear(); winshell.install_drives('"C:\\Tropfen\\Tropfen.exe"')
ok(REG[(rf"{C}\Drive\ContextMenus\Tropfen\shell\1verschluesseln", "MUIVerb")] == "Encrypt with Tropfen…"
   and REG[(rf"{C}\Drive\shell\Tropfen", "TropfenSprache")] == "en", "Explorer-Einträge in der Sprache der Oberfläche (merkt sich die Sprache)")
CMD = '"C:\\Tropfen\\Tropfen.exe"'
ok(winshell.drives_installed("en", CMD) and not winshell.drives_installed("de", CMD)
   and not winshell.drives_installed("en", '"D:\\woanders\\Tropfen.exe"'),
   "Laufwerks-Einträge: erkannt, wenn Sprache UND Programmpfad stimmen (verschoben/neu installiert → neu eintragen)")
# beim Start: eintragen, wenn nötig – aber nie gegen die Wahl des Benutzers
appmod = sys.modules[type(app).__module__]
alt_sys, alt_lc = appmod.sys, winshell.launch_command
appmod.sys = types.SimpleNamespace(platform="win32"); winshell.launch_command = lambda: CMD
REG.clear(); app._config["explorer_laufwerke"] = False; app._config["explorer_dateien"] = False; app._explorer_laufwerke()
ok(not REG, "Explorer-Einbindung abgeschaltet: der Start trägt Dateien und Laufwerke NICHT still wieder ein")
del app._config["explorer_laufwerke"]; app._explorer_laufwerke()
ok(winshell.drives_installed("en", CMD) and not winshell.files_installed(), "nur Laufwerke an: nur Laufwerke eingetragen")
del app._config["explorer_dateien"]; app._explorer_laufwerke()
ok(winshell.drives_installed("en", CMD) and winshell.files_installed(CMD, "en")
   and REG[(r"Software\Classes\*\shell\TropfenVerschluesseln", "")] == "Encrypt with Tropfen",
   "sonst: beim Start Dateien/Ordner UND Laufwerke eingetragen (in der Sprache der Oberfläche)")
winshell.uninstall_files()
ok(not winshell.files_installed() and winshell.drives_installed(), "Dateien/Ordner einzeln abschaltbar (Laufwerke bleiben)")
winshell.install_files(CMD); winshell.uninstall_drives()
ok(winshell.files_installed() and not winshell.drives_installed(), "Laufwerke einzeln abschaltbar (Dateien bleiben)")
# Windows 11: ganzes Rechtsklick-Menü (Tropfen direkt sichtbar) – nur HKCU, wieder abschaltbar
winshell.set_classic_menu(True)
ok(winshell.classic_menu_on() and REG.get((winshell.CLASSIC_KEY + r"\InprocServer32", "")) == "", "Windows 11: ganzes Menü an")
winshell.set_classic_menu(False)
ok(not winshell.classic_menu_on() and not any(k.startswith(winshell.CLASSIC_KEY) for k, _n in REG), "…und wieder aus (Schlüssel weg)")
# Einstellungen werden wirklich gespeichert (die Einstellungsdatei behält nur bekannte Schlüssel)
from tropfen.data import config as CF
ok(CF.SCHEMA["explorer_dateien"](False) and CF.SCHEMA["explorer_laufwerke"](True), "Explorer-Schalter stehen im Schema (werden gespeichert)")
gespeichert = []
app.save_settings = lambda: gespeichert.append(dict(app._config))
winshell.install(CMD); app.explorer_apply(False, False)
try: wert = N.App._settings_values(app).get("explorer_laufwerke")
except Exception as ex: wert = f"Fehler: {ex}"
ok(not winshell.drives_installed() and app._config.get("explorer_laufwerke") is False and gespeichert
   and gespeichert[-1].get("explorer_laufwerke") is False and wert is False,
   f"„Explorer / Rechtsklick…“ beides aus: alles weg, und die Wahl wird gespeichert (in den Einstellungen: {wert})")
app.explorer_apply(True, True)
ok(winshell.installed() and winshell.drives_installed() and app._config.get("explorer_laufwerke") is True,
   "wieder einschalten: Dateien UND Laufwerke im Explorer")
appmod.sys, winshell.launch_command = alt_sys, alt_lc
# Deinstallation (MSI ruft das nur beim echten Entfernen auf, nicht beim Update)
sys.argv = ["Tropfen.exe", "--explorer-entfernen"]
class WinSys:                                                # wie sys, aber auf Windows (sonst nimmt main den Linux-Weg)
    platform = "win32"
    def __getattr__(self, name): return getattr(sys, name)
M.sys = WinSys()
try: M.main(); code = None
except SystemExit as ex: code = ex.code
finally: M.sys = sys
rest = sorted({k for k, _n in REG if "Tropfen" in k or k.endswith((".tlw", ".trpf"))})
ok(code == 0 and not rest, f"Tropfen.exe --explorer-entfernen: alle Explorer-Einträge weg (Rest: {rest})")
wxs = open(os.path.join(HERE, "..", "packaging", "windows", "tropfen.wxs"), encoding="utf-8").read()
ok("--explorer-entfernen" in wxs and 'REMOVE~=&quot;ALL&quot; AND NOT UPGRADINGPRODUCTCODE' in wxs,
   "MSI: räumt die Explorer-Einträge beim Deinstallieren weg – beim Update nicht")
i18n.set_language("de")
import tropfen.gui.laufwerke as LW
gesehen = []
LW.auftrag_geben = lambda art, ziel="": gesehen.append((art, ziel)) or 0
for argv in (["Tropfen.exe", "--laufwerk-verschluesseln", "E:\\"], ["Tropfen.exe", "--laufwerk-oeffnen", "D:\\a.tlw"],
             ["Tropfen.exe", "--laufwerk-ordner", "D:\\Privat"], ["Tropfen.exe", "--laufwerk-ordner-zu", "D:\\Privat"]):
    sys.argv = argv
    try: M.main()
    except SystemExit: pass
ok(gesehen == [("verschluesseln", "E:\\"), ("oeffnen", "D:\\a.tlw"), ("ordner", "D:\\Privat"), ("ordner-zu", "D:\\Privat")],
   f"Startargumente aus dem Explorer → Laufwerks-/Ordner-Auftrag {gesehen}")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
