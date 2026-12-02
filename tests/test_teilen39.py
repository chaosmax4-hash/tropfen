"""3.9 Teilen → Tropfen (70): geteilter Text (Code wird gleich entschlüsselt), Dateien, Zwischenablage."""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_tk")); sys.path.insert(0, HERE); sys.path.append(os.path.join(HERE, "stubs_full"))
D = tempfile.mkdtemp(); os.environ["HOME"] = D; os.environ["TROPFEN_CONFIG"] = os.path.join(D, "c", "e.json")
from loadmod import load
N = load(os.path.join(HERE, ".."), "NEW")
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n); fails += not c
app = N.App(); app.after = lambda ms, fn: fn()
calls = []
app.on_decode = lambda: calls.append(("dec", app.input.get("1.0", "end-1c")))
app.open_paths = lambda p, v="--oeffnen": calls.append(("files", p))
code = "qwertzuiop" * 12
app.receive_shared(code, []); ok(calls[-1] == ("dec", code), "geteilter Tropfen-Code → Eingabe + gleich entschlüsseln")
calls.clear(); app.receive_shared("Hallo Welt", []); ok(not calls and app.input.get("1.0", "end-1c") == "Hallo Welt", "geteilter normaler Text → Eingabe (zum Verschlüsseln)")
app.receive_shared("", ["/x/bild.jpg", "/x/a.trpf"]); ok(calls[-1] == ("files", ["/x/bild.jpg", "/x/a.trpf"]), "geteilte Dateien → wie Drag & Drop")
app.clipboard_get = lambda: code
calls.clear(); app.paste_decrypt(); ok(calls == [("dec", code)], "„Aus Zwischenablage entschlüsseln“")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
