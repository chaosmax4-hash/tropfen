"""3.9.7 Kommandozeile mit umgeleiteter Ein- und Ausgabe: immer UTF-8, auch wo Python von sich aus eine alte Codepage nähme (Windows; hier
   mit LC_ALL=C nachgestellt). Vorher brach „tropfen selbsttest“ bei „→“ ab, und aus Umlauten in den Schlüsseln wurde still etwas anderes.
   Aufruf: python3 tests/test_cli397.py"""
import os, subprocess, sys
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
    rc, code, err = tropfen("verschluesseln", "--stufe", str(stufe), "--master-stdin", ein=(KOPF + TEXT).encode())
    ok(rc == 0 and lesbar(code, stufe) == TEXT, f"Stufe {stufe}: Schlüssel und Text mit Umlauten, Chinesisch und Emoji kommen über stdin heil an" + ("" if rc == 0 else f" – {err[-300:]}"))
    rc, klar, err = tropfen("entschluesseln", "--stufe", str(stufe), "--master-stdin", ein=(KOPF + code[:-1]).encode())
    ok(rc == 0 and klar == TEXT + "\n", f"Stufe {stufe}: und lesbar wieder heraus" + ("" if rc == 0 else f" – {err[-300:]}"))
rc, code, err = tropfen("verschluesseln", "--stufe", "2", "--master-stdin", ein=b"\xef\xbb\xbf" + (KOPF + TEXT).replace("\n", "\r\n").encode())
ok(rc == 0 and lesbar(code, 2) == TEXT, "Datei aus dem Windows-Editor (mit Kennung am Anfang und \\r\\n): dasselbe")
if WIN:
    kurz = "Grüße aus Köln\n"
    rc, code, err = tropfen("verschluesseln", "--stufe", "2", "--master-stdin", ein=(KOPF + kurz).encode("cp1252"))
    ok(rc == 0 and lesbar(code, 2) == kurz, "alte Codepage (kein UTF-8): wie bisher")
rc, aus, err = tropfen("selbsttest")
ok(rc == 0 and "Stufe 3: Text hin und zurück" in aus and "Selbsttest: alles OK" in aus, "„tropfen selbsttest“ läuft auch umgeleitet durch" + ("" if rc == 0 else f" – {(aus + err)[-300:]}"))
rc, aus, err = tropfen("verschluesseln", "--stufe", "9")
ok(rc == 2 and "Fehler" in err and "�" not in err, "Meldungen auf stderr sind auch UTF-8")
alt, sys.stdin = sys.stdin, None
try: cli._stdin(); ok(False, "ohne stdin")
except ValueError as e: ok("--text" in str(e), "Windows-Programm ohne Konsole (kein stdin): verständliche Meldung")
finally: sys.stdin = alt
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
