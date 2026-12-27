"""Aufgeteilte .trpf-Dateien (core/teile.py) und Umstellen auf einen neuen Schlüsselbund (app/umschluesseln.py): öffnen mit irgendeinem Teil, fehlende,
beschädigte, umbenannte und fremde Teile, Fehlerschutz ersetzt einen ganzen Teil, prüfen, retten, zusammensetzen, Abbruch, Kommandozeile.
Schreibt mit --vektoren tests/vectors/teile.json neu (dieselbe Datei prüft discord/test/teile397.mjs)."""
import contextlib, hashlib, io, json, os, random, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="teile397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "e.json"); os.environ["HOME"] = D
from tropfen import cli
from tropfen.app import stapel, umschluesseln as U
from tropfen.core import filecheck as C, filecrypt as F, folder as O, teile as T
from tropfen.data import kontakte
from tropfen.errors import DecodeError
fails = n = 0
def ok(c, was):
    global fails, n
    n += 1; fails += not c; print(("PASS " if c else "FAIL ") + was, flush=True)
def fehler(f):
    try: f(); return ""
    except Exception as e: return f"{type(e).__name__}: {e}"
p = lambda *x: os.path.join(D, *x); random.seed(397); K = ("Teil-M1", "Teil-M2", "Teil-M3"); BUND = [("Ich", *K, None)]
lies = lambda q: open(q, "rb").read()
def schreib(q, b): open(q, "wb").write(b); return q
def neu(name): os.makedirs(p(name)); return p(name)
d = random.randbytes(1_500_000); schreib(p("film.bin"), d); W = neu("w")
def auf(q, wohin=None): F.decrypt_file(q, None, K[1], K[2], dst=wohin or p("aus"), master1=K[0]); return lies(wohin or p("aus"))
weg = lambda *q: [os.remove(x) for x in q]

# ---------------------------------------------------------------- aufteilen und öffnen
i = F.encrypt_file(p("film.bin"), p("w", "film.bin.trpf"), *K, teile=400_000); t = i["teile"]; namen = [os.path.basename(x) for x in t]
ok(namen == [f"film.bin.teil0{k}von04.trpf" for k in (1, 2, 3, 4)] and max(map(os.path.getsize, t)) == 400_000 and sorted(os.listdir(W)) == namen, "vier Teile, keiner größer als erlaubt, nichts anderes bleibt liegen")
ok(i["path"] == t[0] and i["out_size"] == sum(map(os.path.getsize, t)), "Rückgabe: erster Teil und die ganze Größe"); ok(all(auf(x) == d for x in t), "irgendein Teil genügt zum Öffnen")
ok(F.peek_file(t[2])["teile"] == 4 and C.welcher_bund(t[1], BUND) == "Ich", "Anzahl und Schlüsselbund lassen sich ablesen"); gut = {x: lies(x) for x in t}
os.rename(t[1], p("w", "ganz anders.dat")); os.rename(t[2], p("w", "Film_mkv_teil03von04.trpf")); ok(auf(t[0]) == d and auf(p("w", "ganz anders.dat")) == d, "Namen sind egal (Discord ersetzt Sonderzeichen)"); weg(p("w", "ganz anders.dat"), p("w", "Film_mkv_teil03von04.trpf"))
ok("Es fehlen die Teile 2, 3." in fehler(lambda: auf(t[0])), "fehlende Teile werden genannt"); schreib(t[2], gut[t[2]]); ok("Es fehlt: Teil 2." in fehler(lambda: auf(t[3])), "ein fehlender Teil auch"); schreib(t[1], gut[t[1]])
b = bytearray(gut[t[2]]); b[5000] ^= 1; schreib(t[2], bytes(b)); ok("Teil 3 von 4 ist beschädigt" in fehler(lambda: auf(t[0])), "sagt, welcher Teil beschädigt ist"); schreib(t[2], gut[t[2]][:-7000]); ok("Teil 3 von 4 ist beschädigt" in fehler(lambda: auf(t[0])), "auch, wenn er zu kurz ist"); schreib(t[2], gut[t[2]])
ok("Master S1" in fehler(lambda: F.decrypt_file(t[0], None, "x", "y", dst=p("aus"), master1="z")), "falscher Schlüssel: dieselbe Meldung wie sonst")
zwei = F.encrypt_file(p("film.bin"), p("w", "film.bin.trpf"), *K, teile=400_000)["teile"]; ok([os.path.basename(x) for x in zwei] == [f"film.bin (2).teil0{k}von04.trpf" for k in (1, 2, 3, 4)] and lies(t[0]) == gut[t[0]], "noch einmal: überschreibt nichts")
ok(auf(zwei[0]) == d and auf(t[0]) == d and T.nur_erste(t + zwei + [p("film.bin")]) == [t[0], zwei[0], p("film.bin")], "zwei aufgeteilte Fassungen im selben Ordner kommen sich nicht in die Quere")
shutil.copy(t[1], p("w", "Kopie.trpf")); ok(auf(t[0]) == d, "ein doppelter Teil stört nicht"); weg(*zwei, p("w", "Kopie.trpf"))
i = F.encrypt_file(p("film.bin"), p("klein.trpf"), *K, teile=2_000_000); ok(i["teile"] == [] and i["path"] == p("klein.trpf") and auf(p("klein.trpf")) == d, "passt es hinein, wird nicht geteilt")
ok("mindestens 64 KB" in fehler(lambda: F.encrypt_file(p("film.bin"), p("x.trpf"), *K, teile=1000)) and not [x for x in os.listdir(D) if x.endswith(".tmp")], "zu kleine Teile: klare Meldung, nichts bleibt liegen")
G = neu("g"); g = F.encrypt_file(p("film.bin"), p("g", "g.trpf"), *K, teile=300_000, schutz=1, zusatz=1)["teile"]; ok(len(g) == 7 and auf(g[3]) == d and F.peek_file(g[0])["schutz"] == 1 and F.peek_file(g[0])["zusatz"] == 1, "mit Fehlerschutz und Zusatz-Schichten")
S = neu("s"); s = F.encrypt_file(p("film.bin"), p("s", "s.trpf"), *K, teile=400_000, schutz=3)["teile"]; weg(s[1]); ok(auf(s[0]) == d and C.pruefen(s[0], BUND)["zustand"] == "reparierbar", "starker Fehlerschutz ersetzt sogar einen ganzen fehlenden Teil")
weg(s[2], s[3]); ok("Es fehlen die Teile" in fehler(lambda: auf(s[0])), "bis es zu viele sind")
M = neu("m"); os.makedirs(p("ordner", "u")); schreib(p("ordner", "u", "a.bin"), d); schreib(p("ordner", "b.txt"), b"b"); o = O.encrypt_folder(p("ordner"), p("m", "ordner.trpf"), *K, teile=500_000)["teile"]
F.decrypt_file(o[1], None, K[1], K[2], dst=p("m", "ordner"), master1=K[0]); ok(len(o) == 4 and lies(p("m", "ordner", "u", "a.bin")) == d, "ganzer Ordner in Teilen: hin und zurück")

# ---------------------------------------------------------------- prüfen, retten, zusammensetzen
x = C.pruefen(t[3], BUND); ok(x["zustand"] == "ok" and x["teile"] == 4 and x["bund"] == "Ich" and x["groesse"] == len(d), "Dateien prüfen: alles da"); b[5000] ^= 0; schreib(t[2], bytes(b)); x = C.pruefen(t[0], BUND)
ok(x["zustand"] == "beschaedigt" and "Teil 3 ist beschädigt" in x["grund"], "Dateien prüfen: nennt den beschädigten Teil"); schreib(t[2], gut[t[2]]); weg(t[3]); x = C.pruefen(t[0], BUND); ok(x["zustand"] in ("abgeschnitten", "beschaedigt") and "Teil 4 fehlt" in x["grund"], "Dateien prüfen: nennt den fehlenden Teil")
r = C.retten(t[0], neu("r"), BUND[0]); ok(lies(r["path"])[:1 << 20] == d[:1 << 20] and r["verloren"] > 0, "Retten holt aus den vorhandenen Teilen alles Heile"); schreib(t[3], gut[t[3]]); weg(t[0]); x = C.pruefen(t[1], BUND); ok(x["zustand"] == "abgeschnitten" and "Teil 1 fehlt" in x["grund"], "auch wenn der erste fehlt"); schreib(t[0], gut[t[0]])
z = T.zusammensetzen(t[2]); ok(os.path.basename(z) == "film.bin.trpf" and lies(z)[:4] == b"TRPF" and auf(z) == d, "zusammensetzen geht ohne Schlüssel"); weg(z)
schreib(t[2], bytes(b)); ok("Teil 3 von 4 ist beschädigt" in fehler(lambda: T.zusammensetzen(t[0])) and not os.path.exists(z), "nicht aus beschädigten Teilen"); schreib(t[2], gut[t[2]])
k = bytearray(gut[t[0]]); k[4] = 2; schreib(p("neuer.trpf"), bytes(k)); ok("neueren Tropfen" in fehler(lambda: auf(p("neuer.trpf"))), "neueres Format: klare Meldung"); k[4] = 1; k[16:20] = b"\0\0\0\7"; schreib(p("neuer.trpf"), bytes(k)); ok("beschädigt" in fehler(lambda: auf(p("neuer.trpf"))), "Kopf mit Unsinn: abgelehnt"); weg(p("neuer.trpf"))
class Bricht(io.RawIOBase):
    name, size, mtime = "x.bin", 3_000_000, 0
    def __init__(self): self.n = 0
    def read(self, n):
        self.n += 1
        if self.n > 2: raise OSError("USB-Stick abgezogen")
        return bytes(n)
ab = neu("ab"); ok("abgezogen" in fehler(lambda: F.encrypt_file(None, p("ab", "x.trpf"), *K, source=Bricht(), teile=400_000)) and os.listdir(ab) == [], "Abbruch mittendrin: kein halber Teil bleibt liegen")
w = [T.WORTE, setattr(T, "WORTE", ("part", "of"))][0]; ok(T.name("a.trpf", 3, 120) == "a.part003of120.trpf", "andere Sprachen: part 003 of 120"); T.WORTE = w

# ---------------------------------------------------------------- mehrere auf einmal; gelöscht wird erst nach dem Vergleich
v = neu("v"); schreib(p("v", "eins.bin"), d); schreib(p("v", "zwei.txt"), b"zwei"); r = stapel.verschluesseln([p("v", "eins.bin"), p("v", "zwei.txt")], p("v"), *K, None, loesche=True, teile=400_000)
ok(r["geloescht"] == 2 and not r["fehler"] and sorted(os.listdir(v)) == [f"eins.bin.teil0{k}von04.trpf" for k in (1, 2, 3, 4)] + ["zwei.txt.trpf"], "mehrere mit „Originale löschen“ und Teilen")
zv = neu("zv"); r = stapel.entschluesseln([p("v", q) for q in sorted(os.listdir(v))], zv, BUND); ok(len(r["fertig"]) == 2 and lies(p("zv", "eins.bin")) == d and lies(p("zv", "zwei.txt")) == b"zwei", "alle ausgewählt: jede Datei wird nur einmal geöffnet")

# ---------------------------------------------------------------- neuer Schlüsselbund für einen Ordner
N, ALT2 = ("neu", "N1", "N2", "N3", b"zusatz"), ("Zweiter", "Z1", "Z2", "Z3", None); u = neu("u"); os.makedirs(p("u", "tief")); zeit = (1_600_000_000, 1_600_000_000)
F.encrypt_file(p("film.bin"), p("u", "a.trpf"), *K, schutz=2); schreib(p("t.txt"), "hallo ".encode() * 50000); F.encrypt_file(p("t.txt"), p("u", "tief", "b.trpf"), *ALT2[1:4], zusatz=1); F.encrypt_file(p("t.txt"), p("u", "c.trpf"), *N[1:4], N[4]); F.encrypt_file(p("t.txt"), p("u", "d.trpf"), "weg", "weg", "weg")
O.encrypt_folder(p("ordner"), p("u", "o.trpf"), *K); schreib(p("u", "lies mich.txt"), b"x"); os.utime(p("u", "a.trpf"), zeit); c0 = lies(p("u", "c.trpf")); d0 = lies(p("u", "d.trpf")); a0 = lies(p("u", "a.trpf"))
pf = U.dateien([u]); ok([os.path.basename(x) for x in pf] == ["a.trpf", "c.trpf", "d.trpf", "o.trpf", "b.trpf"], "findet alle .trpf im Ordner, auch in Unterordnern"); r = U.umschluesseln(pf, N, BUND + [ALT2, N])
ok([os.path.basename(x) for x in r["fertig"]] == ["a.trpf", "o.trpf", "b.trpf"] and [os.path.basename(x) for x in r["schon"]] == ["c.trpf"] and [os.path.basename(x) for x, _g in r["fehler"]] == ["d.trpf"] and "Kein gespeicherter" in r["fehler"][0][1], "umgestellt, schon neu, geht nicht – jede richtig")
nauf = lambda q, z: (F.decrypt_file(q, None, N[2], N[3], N[4], dst=z, master1=N[1]), z)[1]
ok(lies(nauf(p("u", "a.trpf"), p("na"))) == d and lies(nauf(p("u", "tief", "b.trpf"), p("nb"))) == lies(p("t.txt")) and lies(os.path.join(nauf(p("u", "o.trpf"), p("no")), "u", "a.bin")) == d, "alle gehen mit dem neuen auf, auch der Ordner")
ok("Prüfung fehlgeschlagen" in fehler(lambda: auf(p("u", "a.trpf"))) and F.peek_file(p("u", "a.trpf"))["schutz"] == 2 and F.peek_file(p("u", "tief", "b.trpf"))["zusatz"] == 1 and int(os.stat(p("u", "a.trpf")).st_mtime) == zeit[1], "mit dem alten nicht mehr; Fehlerschutz, Zusatz-Schichten und Datum bleiben")
ok(lies(p("u", "c.trpf")) == c0 and lies(p("u", "d.trpf")) == d0 and sorted(os.listdir(u)) == ["a.trpf", "c.trpf", "d.trpf", "lies mich.txt", "o.trpf", "tief"], "was nicht dran war, ist unverändert; keine Reste")
r = U.umschluesseln(U.dateien([u]), N, BUND + [ALT2, N]); ok(len(r["schon"]) == 4 and not r["fertig"], "noch einmal: nichts mehr zu tun"); r = U.umschluesseln([t[0]], N, BUND); ok("aufgeteilt" in r["fehler"][0][1] and auf(t[0]) == d, "aufgeteilte Dateien: klare Meldung, unverändert")
schreib(p("k.trpf"), a0[:-3000] + bytes(3000)); schreib(p("k2.trpf"), (lambda q: q[:-40] + b"\1" + q[-39:])(lies(p("klein.trpf")))); r = U.umschluesseln([p("k2.trpf")], N, BUND); ok(len(r["fehler"]) == 1 and lies(p("k2.trpf"))[:1000] == lies(p("klein.trpf"))[:1000] and not [x for x in os.listdir(D) if x.endswith(".tmp")], "beschädigte Datei: bleibt, wie sie ist")
echt = F.encrypt_file; F.encrypt_file = lambda *a, **kw: (_ for _ in ()).throw(OSError(28, "No space left on device")); shutil.copy(p("klein.trpf"), p("k3.trpf")); r = U.umschluesseln([p("k3.trpf")], N, BUND); F.encrypt_file = echt; ok(len(r["fehler"]) == 1 and lies(p("k3.trpf")) == lies(p("klein.trpf")), "kein Platz: die alte bleibt")
if hasattr(os, "geteuid"): os.chmod(p("k3.trpf"), 0o400); r = U.umschluesseln([p("k3.trpf")], N, BUND); ok(len(r["fehler"]) == 1 and lies(p("k3.trpf")) == lies(p("klein.trpf")), "schreibgeschützt: nicht angefasst"); os.chmod(p("k3.trpf"), 0o600)

# ---------------------------------------------------------------- Kommandozeile
def tropfen(*a):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e): rc = cli.main(list(a))
    return rc, o.getvalue(), e.getvalue()
kontakte.save("Alt", *K, ""); kontakte.save("Neu", "Neu-1", "Neu-2", "Neu-3", ""); q = neu("cli"); schreib(p("cli", "x.bin"), d)
rc, o, e = tropfen("datei-verschluesseln", p("cli", "x.bin"), "--teile", "400KB", "--bund", "Alt", "--fehlerschutz", "aus"); zeilen = [z for z in o.split("\n") if z]; ok(rc == 0 and len(zeilen) == 4 and "aufgeteilt in 4 Teile" in e, "datei-verschluesseln --teile 400KB")
rc, o, e = tropfen("zusammensetzen", zeilen[1]); ok(rc == 0 and auf(o.strip()) == d, "zusammensetzen"); rc, o, e = tropfen("umschluesseln", o.strip(), "--bund", "Neu"); ok(rc == 0 and "1 Dateien umgeschlüsselt" in e, "umschluesseln --bund Neu")
os.remove(p("cli", "x.bin")); rc, o, e = tropfen("datei-entschluesseln", p("cli", "x.bin.trpf"), "--bund", "Neu"); ok(rc == 0 and lies(p("cli", "x.bin")) == d, "und geht mit dem neuen auf"); rc, o, e = tropfen("datei-entschluesseln", *zeilen, "--bund", "Alt"); ok(rc == 0 and len(o.strip().split("\n")) == 1, "alle Teile angegeben: einmal entschlüsselt")
rc, o, e = tropfen("umschluesseln", p("cli", "x.bin.trpf")); ok(rc != 0 and "neue Schlüsselbund fehlt" in e, "ohne Angabe des neuen: klare Meldung"); ok("bitte so angeben" in fehler(lambda: cli._mb("viel")) and cli._mb("20MB") == 20_000_000 and cli._mb("4 gb") == 4_000_000_000 and cli._mb("1,5") == 1_500_000, "Größenangaben")

# ---------------------------------------------------------------- gemeinsame Vektoren mit JavaScript
VEKTOREN = os.path.join(HERE, "vectors", "teile.json"); klein = hashlib.shake_256(b"Tropfen/Teile/Vektor").digest(200_000)
if "--vektoren" in sys.argv:
    os.urandom, echt_u = (lambda n: bytes(range(n)) if n == 8 else echt_u(n)), os.urandom
    y = F.encrypt_bytes(klein, "klein.bin", *K, mtime=1798372800); w = T.Schreiber(p("vek.trpf"), 70_000); w.write(y); w.ende(True); os.urandom = echt_u
    json.dump({"s1": K[0], "s2": K[1], "s3": K[2], "trpf": y.hex(), "groesse": 70_000, "kennung": bytes(range(8)).hex(), "teile": [hashlib.sha256(lies(q)).hexdigest() for q in w.pfade], "namen": [os.path.basename(q) for q in w.pfade]}, open(VEKTOREN, "w"), indent=1)
V = json.load(open(VEKTOREN)); y = bytes.fromhex(V["trpf"]); w = T.Schreiber(p("vek2.trpf"), V["groesse"]); w.kennung = bytes.fromhex(V["kennung"])
for a in range(0, len(y), 9_999): w.write(y[a:a + 9_999])
w.ende(True); ok([hashlib.sha256(lies(q)).hexdigest() for q in w.pfade] == V["teile"] and [os.path.basename(q).replace("vek2", "vek") for q in w.pfade] == V["namen"] and auf(w.pfade[1]) == klein, "gespeicherte Vektoren")
shutil.rmtree(D); print(f"\n{fails} FEHLER" if fails else f"\nALLE {n} OK"); sys.exit(1 if fails else 0)
