"""3.9.7: Wartezeit nach falschen Versuchen (data/bremse.py) – Tresor der Schlüsselbunde, Laufwerk-Dateien, und dieselben Zahlen wie in Browser und Discord"""
import json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="bremse397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
from tropfen.data import bremse, kontakte, tresor
from tropfen.laufwerk import datei
fails = 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
def wirft(tun):
    try: tun()
    except Exception as ex: return ex
    return None
uhr = [1_800_000_000.0]; bremse.time.time, echt = (lambda: uhr[0]), bremse.time.time

# ---------------------------------------------------------------- die Zeiten
def ablauf():
    """Drehbuch: was passiert und wie lange man danach warten muss"""
    aus = []
    for schritt, was, dt in (("falsch", "tresor", 1), ("falsch", "tresor", 1), ("falsch", "tresor", 0), ("falsch", "tresor", 5), ("falsch", "tresor", 10.4), ("falsch", "laufwerk:x", 1), ("nichts", "tresor", 7), ("richtig", "tresor", 100), ("falsch", "tresor", 3),
                             *(("falsch", "laufwerk:x", 1000) for _ in range(14)), ("nichts", "laufwerk:x", 899.5), ("nichts", "laufwerk:x", 86400), ("falsch", "laufwerk:x", 0), ("uhr", "", -5000), ("falsch", "laufwerk:x", 0), ("falsch", "laufwerk:x", 0), ("falsch", "laufwerk:x", 0)):
        if schritt in ("falsch", "richtig"): bremse.ergebnis(was, schritt == "richtig")
        aus.append([bremse.rest("tresor"), bremse.rest("laufwerk:x"), bremse.satz("laufwerk:x")]); uhr[0] += dt
    return aus
a = ablauf(); ok([x[0] for x in a[:5]] == [0, 0, 5, 10, 20], "dreimal frei vertippen, dann 5, 10, 20 … Sekunden"); ok(max(x[1] for x in a) == 900 and any("15 Minuten" in x[2] for x in a), "höchstens 15 Minuten"); ok(a[7][0] == 0 and a[8][0] == 0 and a[5][1] == 0, "ein richtiger löscht den Zähler, jedes Laufwerk zählt für sich")
ok(a[-6][1] == 0 and a[-1][1] <= 10, "nach einem Tag fängt es von vorn an, eine zurückgestellte Uhr verlängert nichts")
node = shutil.which("node")
if node:
    js = '''import { Bremse, laufwerk } from %s; let uhr = 1800000000, ablage = null; const b = new Bremse(async () => ablage, async (_k, v) => { ablage = JSON.parse(JSON.stringify(v)); }, () => uhr), aus = [];
for (const [s, was, dt] of %s) { if (s === "falsch" || s === "richtig") await b.ergebnis(was, s === "richtig"); aus.push([await b.rest("tresor"), await b.rest("laufwerk:x"), await b.satz("laufwerk:x")]); uhr += dt; }
console.log(JSON.stringify([aus, await laufwerk("0a1b-2c")]));''' % (json.dumps("file://" + os.path.join(HERE, "..", "discord", "src", "bremse.js")), json.dumps([["falsch", "tresor", 1], ["falsch", "tresor", 1], ["falsch", "tresor", 0], ["falsch", "tresor", 5], ["falsch", "tresor", 10.4], ["falsch", "laufwerk:x", 1], ["nichts", "tresor", 7], ["richtig", "tresor", 100], ["falsch", "tresor", 3]]
        + [["falsch", "laufwerk:x", 1000]] * 14 + [["nichts", "laufwerk:x", 899.5], ["nichts", "laufwerk:x", 86400], ["falsch", "laufwerk:x", 0], ["uhr", "", -5000], ["falsch", "laufwerk:x", 0], ["falsch", "laufwerk:x", 0], ["falsch", "laufwerk:x", 0]]))
    r = subprocess.run([node, "--input-type=module", "-e", js], capture_output=True, text=True); j = json.loads(r.stdout or "[[], 0]"); ok(j[0] == a and j[1] == bremse.laufwerk("0a1b-2c"), "Browser und Discord zählen genauso " + r.stderr[-300:])
else: print("SKIP ohne Node.js")
p = bremse._pfad(); text = open(p, encoding="utf-8").read(); ok(os.path.basename(p) == "versuche.json" and "0a1b" not in text, "der Stand liegt im Einstellungsordner, ohne Kennungen")
with open(p, "w") as f: f.write("[kaputt")
ok(bremse.rest("tresor") == 0, "unlesbarer Stand: gilt als leer"); bremse.ergebnis("x", True)

# ---------------------------------------------------------------- Tresor der gespeicherten Schlüsselbunde
folder = os.path.join(D, "cfg", kontakte.DIR_NAME); kontakte.save("Anna", "Anna-S1 mit Wolke 7", "Kätzchen und Treppe 2", "drei mal Drei mit Geige", "", folder=folder); ORT = os.path.join(D, "cfg"); PW = "treppe wolke geige salz mond 7"
tresor.KDF_T, tresor.KDF_M = 1, 8192                            # die langsame Ableitung prüfen andere Tests
tresor.einrichten(ORT, passwort=PW); tresor.sperren(ORT); os.path.exists(p) and os.remove(p)
r = [tresor.oeffnen(f"falsch {i}", ORT) for i in range(3)]; ex = wirft(lambda: tresor.oeffnen(PW, ORT)); ok(r == [False] * 3 and isinstance(ex, bremse.Bremst) and "Der nächste Versuch geht in 5 Sekunden." in str(ex) and tresor.zustand(ORT) == "zu", "nach drei falschen Passwörtern hilft auch das richtige erst nach 5 Sekunden")
uhr[0] += 5; ok(tresor.oeffnen(PW, ORT) and bremse.rest("tresor") == 0, "dann geht es wieder, und der Zähler ist weg"); tresor.ausschalten(ORT)

# ---------------------------------------------------------------- Laufwerk-Dateien
BUND = {"name": "Teng", "s1_master": "Ein guter erster Teil 1", "s2_master": "und ein zweiter dazu 2", "s3_master": "der dritte Teil kommt zuletzt 3", "extra": b""}; tlw = os.path.join(D, "a.tlw")
datei.neu(tlw, 70 << 20, "Test", BUND, mit_wh=False).schliessen(); os.path.exists(p) and os.remove(p)
d = datei.LaufwerkDatei(tlw); r = [d.versuchen(dict(BUND, s3_master=f"falsch {i}")) for i in range(3)]; ex = wirft(lambda: d.versuchen(BUND)); ok(r == [False] * 3 and isinstance(ex, bremse.Bremst) and not d.offen, "Laufwerk-Datei: nach drei falschen Schlüsselbunden muss man warten")
d.schliessen(); d = datei.LaufwerkDatei(tlw); ok(isinstance(wirft(lambda: d.versuchen(BUND)), bremse.Bremst), "neu öffnen umgeht das nicht"); ok(d.probieren([dict(BUND, name="x", s1_master="anders")]) == "" and bremse.rest(bremse.laufwerk(d.lw.kopf["uuid"])) == 5, "was Tropfen selbst durchprobiert, zählt nicht")
uhr[0] += 6; ok(d.versuchen(BUND) and d.offen, "danach geht es auf"); d.schliessen()
from tropfen.laufwerk.dienst import Eintrag, Verwaltung
import inspect
v = Verwaltung(log=lambda *_a: None) if "log" in inspect.signature(Verwaltung).parameters else Verwaltung(); e = Eintrag("container", tlw, groesse=os.path.getsize(tlw)); r = [v.versuchen(e, dict(BUND, s2_master=f"falsch {i}")) for i in range(3)]; ex = wirft(lambda: v.versuchen(e, BUND))
ok(r == [False] * 3 and isinstance(ex, bremse.Bremst), "Fenster „Laufwerke“: genauso, mit demselben Zähler"); uhr[0] += 6; ok(v.versuchen(e, BUND) and bremse.rest(bremse.laufwerk(e.uuid)) == 0, "und danach offen"); v.zusperren(e)
bremse.time.time = echt; shutil.rmtree(D, ignore_errors=True)
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
