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
f = os.path.join(D, "brief.txt"); open(f, "w").write("x"); t = os.path.join(D, "brief.txt.trpf"); open(t, "wb").write(b"TRPF")
d = os.path.join(D, "Ordner"); os.makedirs(d)
app.open_paths([t, d, f, os.path.join(D, "gibtsnicht")])
for _ in range(5):
    while Q: Q.pop(0)()
ok(calls == [("dec", t), ("ordner", d), ("enc", f)], f"Drop/Explorer: .trpf → entschlüsseln, Ordner → Ordner verschlüsseln, Datei → verschlüsseln {calls}")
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
fake = types.SimpleNamespace(HKEY_CURRENT_USER=1, REG_SZ=1, KEY_ALL_ACCESS=1,
    CreateKey=lambda h, p: K(p), SetValueEx=lambda k, name, _r, _t, v: REG.__setitem__((k.p, name), v))
sys.modules["winreg"] = fake; winshell.sys = types.SimpleNamespace(platform="win32", executable=sys.executable, frozen=False)
os.environ["APPDATA"] = D; os.makedirs(os.path.join(D, "Microsoft", "Windows", "SendTo"))
done = winshell.install('"C:\\Python\\pythonw.exe" "C:\\Tropfen\\Tropfen.pyw"')
ok(REG[(r"Software\Classes\.trpf", "")] == "Tropfen.Datei" and '--oeffnen "%1"' in REG[(r"Software\Classes\Tropfen.Datei\shell\open\command", "")]
   and '--verschluesseln "%1"' in REG[(r"Software\Classes\*\shell\TropfenVerschluesseln\command", "")]
   and (r"Software\Classes\Directory\shell\TropfenVerschluesseln\command", "") in REG
   and os.path.exists(os.path.join(D, "Microsoft", "Windows", "SendTo", "Tropfen.cmd")), "Explorer-Einbindung: .trpf-Doppelklick, Rechtsklick Datei/Ordner, „Senden an“ (nur HKCU) – " + ", ".join(done))
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
