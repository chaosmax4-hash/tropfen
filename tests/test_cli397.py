"""3.9.7 Kommandozeile mit umgeleiteter Ein- und Ausgabe: immer UTF-8, auch wo Python von sich aus eine alte Codepage nähme (Windows; hier
   mit LC_ALL=C nachgestellt). Vorher brach „tropfen selbsttest“ bei „→“ ab, und aus Umlauten in den Schlüsseln wurde still etwas anderes.
   Aufruf: python3 tests/test_cli397.py"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, ".."); sys.path.insert(0, ROOT)
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(1, os.path.join(HERE, "stubs_nacl"))
from tropfen import cli
from tropfen.app.jobs import decode_job
WIN, fails = sys.platform == "win32", 0
UMGEBUNG = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING") and not k.startswith(("LC_", "TROPFEN_"))}
UMGEBUNG["PYTHONPATH"] = os.pathsep.join(p for p in sys.path[1:] if "stubs_nacl" in p or p in os.environ.get("PYTHONPATH", "").split(os.pathsep))
if not WIN: UMGEBUNG.update(LC_ALL="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c


def tropfen(*args, ein=b""):
    r = subprocess.run([sys.executable, "-m", "tropfen", *args], input=ein, capture_output=True, cwd=ROOT, env=UMGEBUNG, timeout=300)
    return r.returncode, r.stdout.decode("utf-8", "replace").replace("\r\n", "\n"), r.stderr.decode("utf-8", "replace").replace("\r\n", "\n")


r = subprocess.run([sys.executable, "-c", "import sys; print(sys.stdout.encoding)"], stdout=subprocess.PIPE, text=True, env=UMGEBUNG)
print("Python selbst nähme hier: " + r.stdout.strip())
ok("utf" not in r.stdout.lower(), "die Probe-Umgebung hat wirklich eine alte Codepage")

SCHLUESSEL, TEXT = ("Schlüssel-ä", "S2-ö", "S3-ü"), "Grüße, 你好, Привет, 😀\nzweite Zeile\n"
KOPF = "\n".join(SCHLUESSEL) + "\n\n"


def lesbar(code, stufe):                                 # [:-1]: ohne den Zeilenwechsel, den die Ausgabe anhängt (Stufe 1 behielte ihn im Text)
    p = dict(raw=code[:-1], in_fmt="auto", out_fmt="text", until=stufe, master1=SCHLUESSEL[0], master2=SCHLUESSEL[1], master3=SCHLUESSEL[2],
             extra3=None, cal_active=False, cal_ts=None, inv=False, rev=False, auto_fix=True, sr=48000, bps=1000, f0=750.0, f1=2500.0, audio_mode="bfsk")
    try: return decode_job(p)["plain"]
    except Exception as e: return repr(e)


for stufe in (1, 2):
    rc, code, err = tropfen("verschluesseln", "--stufe", str(stufe), "--master-stdin", "--unsicher", ein=(KOPF + TEXT).encode())
    ok(rc == 0 and lesbar(code, stufe) == TEXT, f"Stufe {stufe}: Schlüssel und Text mit Umlauten, Chinesisch und Emoji kommen über stdin heil an" + ("" if rc == 0 else f" – {err[-300:]}"))
    rc, klar, err = tropfen("entschluesseln", "--stufe", str(stufe), "--master-stdin", ein=(KOPF + code[:-1]).encode())
    ok(rc == 0 and klar == TEXT + "\n", f"Stufe {stufe}: und lesbar wieder heraus" + ("" if rc == 0 else f" – {err[-300:]}"))
rc, code, err = tropfen("verschluesseln", "--stufe", "2", "--master-stdin", "--unsicher", ein=b"\xef\xbb\xbf" + (KOPF + TEXT).replace("\n", "\r\n").encode())
ok(rc == 0 and lesbar(code, 2) == TEXT, "Datei aus dem Windows-Editor (mit Kennung am Anfang und \\r\\n): dasselbe")
if WIN:
    kurz = "Grüße aus Köln\n"
    rc, code, err = tropfen("verschluesseln", "--stufe", "2", "--master-stdin", "--unsicher", ein=(KOPF + kurz).encode("cp1252"))
    ok(rc == 0 and lesbar(code, 2) == kurz, "alte Codepage (kein UTF-8): wie bisher" + ("" if rc == 0 else f" – {err[-300:]}"))
rc, aus, err = tropfen("selbsttest")
ok(rc == 0 and "Stufe 3: Text hin und zurück" in aus and "Selbsttest: alles OK" in aus, "„tropfen selbsttest“ läuft auch umgeleitet durch" + ("" if rc == 0 else f" – {(aus + err)[-300:]}"))
rc, aus, err = tropfen("verschluesseln", "--stufe", "9")
ok(rc == 2 and "Fehler" in err and "�" not in err, "Meldungen auf stderr sind auch UTF-8")

# ------------------------------------------------------------ gespeicherte Schlüsselbunde, prüfen, retten, Sicherheit
D = tempfile.mkdtemp(prefix="tropfen_cli_"); UMGEBUNG["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json")
os.makedirs(os.path.join(D, "cfg")); P = lambda *n: os.path.join(D, *n)
alt_cfg = os.environ.get("TROPFEN_CONFIG"); os.environ["TROPFEN_CONFIG"] = UMGEBUNG["TROPFEN_CONFIG"]
from tropfen.data import kontakte
geheim = {"Anna": ("Anna-1 grüner Baum", "Anna-2 blaue Tür", "Anna-3 leise Uhr"), "Ben": ("Ben-1 alter Hut", "Ben-2 roter Zug", "Ben-3 kalter Tee")}
for n, k in geheim.items(): kontakte.save(n, *k, "")
def abgelegt(pfad, daten):
    with open(pfad, "wb") as f: f.write(daten)
    return pfad
inhalt = os.urandom(300_000) * 9                                       # 2,7 MB: mehrere Blöcke
abgelegt(P("urlaub.bin"), inhalt); abgelegt(P("notiz.txt"), "Grüße aus Köln\n".encode())
rc, aus, err = tropfen("datei-verschluesseln", P("urlaub.bin"), "--stufe", "3", "--bund", "anna", "--fehlerschutz", "aus", "--unsicher", "--ziel", P("urlaub.trpf"))
ok(rc == 0 and os.path.isfile(P("urlaub.trpf")), "--bund nimmt auch den Namen eines gespeicherten Schlüsselbunds (Groß- und Kleinschreibung egal)" + ("" if rc == 0 else f" – {err[-300:]}"))
rc, aus, err = tropfen("datei-verschluesseln", P("notiz.txt"), "--bund", "Ben", "--unsicher", "--ziel", P("notiz.trpf")); ok(rc == 0, "und für die zweite Person")
rc, aus, err = tropfen("datei-verschluesseln", P("notiz.txt"), "--stufe", "2", "--bund", "Ben")
ok(rc == 2 and "immer durch S1, S2 und S3" in err and not os.path.exists(P("notiz.txt.trpf")), "Dateien mit weniger Schichten gibt es nicht: --stufe 2 wird abgelehnt")
from tropfen.core.filecrypt import peek_file
k1, k2 = peek_file(P("urlaub.trpf")), peek_file(P("notiz.trpf"))
ok(k1["stage"] == k2["stage"] == 3 and k1["schutz"] == 0 and k2["schutz"] == 1, "im Kopf der neuen Dateien steht: S1 + S2 + S3; Fehlerschutz 5/6, wenn man nichts anderes sagt")
rc, aus, err = tropfen("datei-verschluesseln", P("notiz.txt"), "--bund", "Gibtsnicht")
ok(rc == 1 and "„Gibtsnicht“ gibt es nicht" in err and "Anna, Ben" in err and "Traceback" not in err, f"unbekannter Name: verständliche Meldung ({err.strip()[-120:]})")

rc, aus, err = tropfen("pruefen", D)
ok(rc == 0 and aus.count("in Ordnung: ") == 2 and "Schlüsselbund „Anna“, urlaub.bin (2,6 MiB)" in aus and "„Ben“, notiz.txt" in aus and "2 von 2 Dateien in Ordnung" in err,
   "pruefen: ganzer Ordner, findet zu jeder Datei den passenden Schlüsselbund und zeigt ihren Namen" + ("" if rc == 0 else f" – {(aus + err)[-400:]}"))
heil = open(P("urlaub.trpf"), "rb").read(); kaputt = bytearray(heil); kaputt[len(kaputt) // 2] ^= 1
abgelegt(P("kaputt.trpf"), bytes(kaputt)); abgelegt(P("halb.trpf"), heil[:len(heil) * 2 // 3])
rc, aus, err = tropfen("pruefen", P("kaputt.trpf"), P("halb.trpf"), P("urlaub.trpf"), P("notiz.txt"))
z = aus.splitlines()
ok(rc == 1 and z[0].startswith("BESCHÄDIGT: ") and "Verloren: " in z[0] and z[1].startswith("ABGESCHNITTEN: ") and z[2].startswith("in Ordnung: ") and z[3].startswith("keine Tropfen-Datei: ") and "1 von 4" in err,
   "pruefen: beschädigt, abgeschnitten, heil und fremd werden unterschieden, Rückgabe 1" + ("" if rc == 1 else f" – {(aus + err)[-400:]}"))
ok(open(P("urlaub.trpf"), "rb").read() == heil and open(P("kaputt.trpf"), "rb").read() == bytes(kaputt), "pruefen verändert nichts")
os.makedirs(P("raus"))
rc, aus, err = tropfen("retten", P("kaputt.trpf"), "--ordner", P("raus"))
neu = open(aus.strip(), "rb").read() if os.path.isfile(aus.strip()) else b""
gleich = sum(a == b for a, b in zip(neu[::997], inhalt[::997])) / max(1, len(inhalt[::997]))
ok(rc == 1 and len(neu) == len(inhalt) and gleich > 0.5 and "es fehlen" in err, f"retten: {gleich:.0%} der Datei kommen an der richtigen Stelle heraus, der Rest sind Nullen")
rc, aus, err = tropfen("retten", P("urlaub.trpf"), "--ordner", P("raus"))
ok(rc == 0 and open(aus.strip(), "rb").read() == inhalt, "retten: eine heile Datei kommt vollständig heraus, Rückgabe 0")
shutil.rmtree(P("leer"), ignore_errors=True); os.makedirs(P("leer"))
rc, aus, err = tropfen("pruefen", P("leer")); ok(rc == 1 and "keine .trpf-Dateien" in err, "pruefen: leerer Ordner – klare Meldung")

rc, aus, err = tropfen("sicherheit")
ok(rc == 1 and "[X]" in aus and "[ok]" in aus and not any(g in aus + err for k in geheim.values() for g in k), "sicherheit: mit den öffentlichen Standard-Schlüsseln wird gewarnt (Rückgabe 1), kein Geheimnis in der Ausgabe")
rc, aus, err = tropfen("sicherheit", "--bund", "Ben")
ok("Schlüsselbund: Ben" in err and "Standard-Schlüssel" not in aus, "sicherheit --bund Ben: prüft wirklich diesen Schlüsselbund")
rc, aus, err = tropfen("sicherheit", "--master-stdin", 
                       ein="k7#Lm2Qx9vT4sWz8pR3nB6yH\nP3nB6yHd1RfK5gJcT8vX2mQz\nZ8uM2eXa7VtC4qLwE5rN9kGb\nW9sD5jN1hG6bY3rFU4xK7tVc\n".encode())
ok(rc == 0 and "[X]" not in aus and "Stark" in aus, "sicherheit --master-stdin: gewürfelte Schlüssel sind stark, nichts ist rot (Rückgabe 0)" + ("" if rc == 0 else f" – {(aus + err)[-600:]}"))
from tropfen.data.config import save_config
save_config({"bund_name": "Anna"}, UMGEBUNG["TROPFEN_CONFIG"])
rc, aus, err = tropfen("sicherheit")
ok("Schlüsselbund: Anna" in err and "Standard-Schlüssel" not in aus, "sicherheit: ohne Angabe der zuletzt benutzte Schlüsselbund")
if alt_cfg is None: del os.environ["TROPFEN_CONFIG"]
else: os.environ["TROPFEN_CONFIG"] = alt_cfg
shutil.rmtree(D, ignore_errors=True)

alt, sys.stdin = sys.stdin, None
try: cli._stdin(); ok(False, "ohne stdin")
except ValueError as e: ok("--text" in str(e), "Windows-Programm ohne Konsole (kein stdin): verständliche Meldung")
finally: sys.stdin = alt
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
