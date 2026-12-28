"""GUI-Rauchtest 3.1: echte App-Klasse und Callbacks, Hintergrund-Thread – nur Tk ist durch einen Ersatz ohne Bildschirm ersetzt."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "fake_tk")); sys.path.insert(0, HERE)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
from loadmod import load
N = load(sys.argv[1] if len(sys.argv) > 1 else __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), ".."), "NEW")
V30 = load(os.path.join(HERE, "ref", "Tropfen_3_0.pyw"), "V30")
from tkinter import filedialog, messagebox
app = N.App()
btn = {b.kw.get("text"): b for b in app._buttons}
fails = 0
def check(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name)
    if not c: fails += 1; print("   status:", app.status.get(), "\n   msgs:", messagebox.LOG[-2:])
def last_msg(): return messagebox.LOG[-1][2] if messagebox.LOG else ""
def out(): return app.output.get("1.0", "end-1c")
def roundtrip(text, until):
    app.until.set(until); app._set_text(app.input, text); btn["Verschlüsseln"].invoke()
    enc = out(); app._set_text(app.input, enc); btn["Entschlüsseln"].invoke()
    return enc, out()

check(app.master3.get() == "DACHADUS" and app.extra3.get() == "ÖLLERS55", "Standardwerte Master S3 / Zusatzschlüssel")
check("öffentlich bekannt" in app._strength_lbl["S3"][0].kw["text"], "Stärkeanzeige warnt bei S3-Standardwerten")
check(app.extra_lbl.kw["text"] == "gesetzt", f"Zusatzschlüssel: „{app.extra_lbl.kw['text']}“ (E4: kein Kurz-Hash mehr)")
msg = "Hallo GUI 3.1!\nZweite Zeile   "
for u in (1, 2, 3):
    enc, dec = roundtrip(msg, u); check(dec == msg, f"Stufe {u}: Roundtrip mit Standardwerten")

# Zusatzschlüssel eintippen
fp_before = app.fingerprint.get(); app.extra3.set("mein eigener Zusatz")
check(app.fingerprint.get() != fp_before and "mit Zusatzschlüssel" in app._strength_lbl["S3"][0].kw["text"],
      "Eintippen ändert Fingerabdruck und Stärke")
enc, dec = roundtrip("eigener Zusatz", 3); check(dec == "eigener Zusatz", "Stufe 3 mit eingetipptem Zusatzschlüssel")
app.extra3.set("anderer Zusatz"); app._set_text(app.input, enc); n = len(messagebox.LOG); btn["Entschlüsseln"].invoke()
check(len(messagebox.LOG) > n and "HMAC" in last_msg() and out() == "", "falscher Zusatzschlüssel -> Meldung, Ausgabe leer")
app.extra3.set("hex:12")
check(app.extra_lbl.kw["text"] == "ungültig" and "ungültig" in app.fingerprint.get(), "kaputter hex:-Wert wird angezeigt")
n = len(messagebox.LOG); app._set_text(app.input, "x"); btn["Verschlüsseln"].invoke()
check(len(messagebox.LOG) > n and "128 Hex" in last_msg(), "kaputter hex:-Wert -> verständliche Meldung")
kf = os.path.join(HERE, "_kf.bin"); open(kf, "wb").write(os.urandom(100)); filedialog.NEXT["open"] = kf
app.extra_from_file(); check(app.extra3.get().startswith("datei:") and len(app.extra3.get()) == 6 + 128, "Aus Datei… -> datei:<hex>")
app.extra3.set(""); check(app.extra_lbl.kw["text"] == "leer", "Leeren")
enc, dec = roundtrip("ohne Zusatz", 3); check(dec == "ohne Zusatz", "Stufe 3 ohne Zusatzschlüssel")

# Schlüsselbund: erzeugen -> JSON -> laden; WAV; 3.0-Bund
btn["Alle neu würfeln…"].invoke()
kj = os.path.join(HERE, "_gui_bund.json"); filedialog.NEXT["save"] = kj; btn["In Datei speichern…"].invoke()
m3, ex, fp1 = app.master3.get(), app.extra3.get(), app.fingerprint.get()
check(os.path.exists(kj) and len(m3) == 53 and len(ex) == 53 and m3 != ex, "Alle neu würfeln (Master S3 + Zusatz) und als JSON speichern")
enc, dec = roundtrip("Mit neuem Bund", 3); check(dec == "Mit neuem Bund", "Stufe 3 mit neuem Bund")
app.master3.set("x"); app.extra3.set("y"); filedialog.NEXT["open"] = kj; btn["Aus Datei laden…"].invoke()
check(app.master3.get() == m3 and app.extra3.get() == ex and app.fingerprint.get() == fp1, "Bund JSON laden -> identisch")
kw = os.path.join(HERE, "_gui_bund.wav"); filedialog.NEXT["save"] = kw; btn["In Datei speichern…"].invoke()
app.extra3.set("z"); filedialog.NEXT["open"] = kw; btn["Aus Datei laden…"].invoke()
check(app.extra3.get() == ex and app.fingerprint.get() == fp1, "Bund WAV laden -> identisch")
ex30 = os.urandom(64); b30 = V30.bundle_make("A", "B", "alte Passphrase", ex30)
k30 = os.path.join(HERE, "_gui_b30.json"); open(k30, "w", encoding="utf-8").write(V30.bundle_to_json(b30))
filedialog.NEXT["open"] = k30; btn["Aus Datei laden…"].invoke()
check(app.master3.get() == "alte Passphrase" and app.extra3.get() == "hex:" + ex30.hex()
      and app.fingerprint.get().endswith(N.bundle_fingerprint("A", "B", "alte Passphrase", ex30))
      and b30["fingerabdruck"] not in app.fingerprint.get(), "3.0-Schlüsselbund: Passphrase -> Master S3, Zusatz als hex:; "
      "angezeigt wird der langsame Fingerabdruck, nie der schnelle Prüfwert aus der Datei (E4)")
p30 = dict(raw="aus 3.0", in_fmt="auto", until=3, master1="A", master2="B", pass3="alte Passphrase", extra3=ex30,
           cal_active=False, cal_ts=None, inv=False, rev=False, out_fmt="text", sr=48000, bps=1000, f0=750.0, f1=2500.0)
app.until.set(3); app._set_text(app.input, V30.encode_job(p30)["code"]); btn["Entschlüsseln"].invoke()
check(out() == "aus 3.0", "3.0-Nachricht mit geladenem 3.0-Bund decodiert")

# S1 hart: falscher Master S1 -> keine Ausgabe
enc, _ = roundtrip("S1 hart", 1); app.master1.set("falsch"); app._set_text(app.input, enc); n = len(messagebox.LOG)
btn["Entschlüsseln"].invoke(); check(len(messagebox.LOG) > n and "Prüfung S1" in last_msg() and out() == "", "S1 falsch -> Fehler, keine Ausgabe")
app.show_help(); check("DACHADUS" in N.HELP_TEXT and "Master S3" in N.HELP_TEXT, "Hilfe geht auf und nennt die Standard-Schlüssel")
print("\nGUI:", "ALLE OK" if not fails else f"{fails} FEHLER")
for f in ("_kf.bin", "_gui_bund.json", "_gui_bund.wav", "_gui_b30.json"):
    try: os.remove(os.path.join(HERE, f))
    except OSError: pass
