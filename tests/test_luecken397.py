"""3.9.7: Sync-Konflikte, Warnung vor dem Löschen, Alter der Schlüssel, Reisemodus, Speicherschutz, Mitschnitt, QR-Codes aus Fotos, Notfallkarten,
Sync-Server auf diesem PC, Tempo-Anzeige, Hilfe zur Fehlermeldung, Fußzeile."""
import datetime, json, math, os, re, shutil, subprocess, sys, tempfile, time, wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import nacl  # noqa: F401
except ImportError:
    sys.path.insert(1, os.path.join(os.path.dirname(os.path.abspath(__file__)), "stubs_full"))
D = tempfile.mkdtemp(prefix="luecken397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "einstellungen.json"); os.environ["TROPFEN_SPRACHE"] = "de"
import numpy as np

from tropfen.core import aufteilen, kdf, s3 as S3
from tropfen.data import kontakte, lwbunde, papierkorb, qr, qrlesen, reise, sync, syncserver
from tropfen.app import notfallkarte as N, sicherheit

kdf.KDF_ROOT_A2, kdf.KDF_ROOT_SCRYPT, S3.KDF_S3_A2, S3.KDF_S3_SCRYPT = ((1, 8192, 1), (1 << 10, 8, 1)) * 2
FEHLER = []


def ok(b, was):
    print(("PASS " if b else "FAIL ") + was)
    if not b: FEHLER.append(was)


def wirft(f, wort="") -> bool:
    try: f()
    except (ValueError, OSError, sync.SyncError) as e: return wort in str(e)
    return False


# ---------------------------------------------------------------- Sync: derselbe Schlüsselbund auf zwei Geräten geändert
def geraet(n): d = os.path.join(D, n, "schluesselbuende"); os.makedirs(d); return d


PW, WOLKE = "Ein langes Sync-Passwort 4711 grün", os.path.join(D, "wolke"); os.makedirs(WOLKE); sync_ = lambda f: sync.sync_once(sync.FolderTarget(WOLKE), PW, f)
A, B = geraet("a"), geraet("b"); sync.seal = (lambda alt: lambda o, pw, **k: alt(o, pw, t=1, m=8192))(sync.seal)
kontakte.save("Anna", "a1-alt", "a2-alt", "a3-alt", "", folder=A); sync_(A); sync_(B)
kontakte.save("Anna", "a1-A", "a2-A", "a3-A", "", folder=A); time.sleep(0.02); kontakte.save("Anna", "a1-B", "a2-B", "a3-B", "", folder=B)
r1 = sync_(A); r2 = sync_(B); r3 = sync_(A)
da = lambda f: kontakte.load("Anna", f)[0]["s1_master"]; korb = lambda f: [papierkorb._lesen(p)["bund"]["s1_master"] for _z, _s, p in papierkorb._dateien(f)]
ok(not r1["beide"] and r2["beide"] == ["Anna"] and da(A) == da(B) == "a1-B", "Konflikt gemeldet, die neuere Fassung gilt auf beiden Geräten")
ok("a1-A" in korb(B) and "a1-A" in korb(A), "die unterlegene Fassung liegt auf beiden Geräten im Papierkorb")
ok(sync.beide_satz(r2).startswith("„Anna“ wurde auf zwei") and not sync.beide_satz(r1) and "wurden" in sync.beide_satz({"beide": ["A", "B"]}), "verständlicher Satz dazu, ohne Konflikt keiner")
kontakte.save("Anna", "a1-C", "a2-C", "a3-C", "", folder=A); r4 = sync_(A); r5 = sync_(B); ok(not r4["beide"] and not r5["beide"] and da(B) == "a1-C", "nur auf einem Gerät geändert: kein Konflikt")
kontakte.save("Anna", "gleich", "gleich2", "gleich3", "", folder=A); kontakte.save("Anna", "gleich", "gleich2", "gleich3", "", folder=B); sync_(A); ok(not sync_(B)["beide"], "auf beiden Geräten dasselbe eingetragen: kein Konflikt")
del r3

# ---------------------------------------------------------------- Warnung: dieser Schlüsselbund öffnet noch ein Laufwerk
lwbunde.merken("u1", "Stick", {"name": "Anna", "s1_master": "x"}); lwbunde.merken("u2", "Privat", {"name": "anna"}); lwbunde.merken("u3", "Alt", "Passwort"); lwbunde.merken("u4", "Ohne", {"name": ""})
ok(sorted(lwbunde.mit("Anna")) == ["Privat", "Stick"] and not lwbunde.mit("Ben") and "Stick" in lwbunde.warnung("ANNA") and lwbunde.warnung("Ben") == "", "Laufwerke eines Schlüsselbunds gemerkt, nur Namen")
lwbunde.umbenennen("Anna", "Anna neu"); lwbunde.vergessen("u1"); t = open(lwbunde.pfad(), encoding="utf-8").read()
ok(lwbunde.mit("Anna neu") == ["Privat"] and not lwbunde.mit("Anna") and "s1_master" not in t and "x" not in json.loads(t)["u2"].values(), "umbenennen, vergessen; nichts Geheimes in der Datei")
open(lwbunde.pfad(), "w").write("kaputt"); ok(lwbunde.alle() == {} and lwbunde.mit("Anna") == [], "kaputte Liste: leer statt Absturz")

# ---------------------------------------------------------------- Alter der Schlüssel
K = os.path.join(D, kontakte.DIR_NAME); kontakte.save("Neu", "n1", "n2", "n3", "", folder=K)
def altern(name, tage):
    p = next(p for n, _pw, p in kontakte.list_all(K) if n == name); b = json.load(open(p, encoding="utf-8")); b.pop("pruefsumme", None)
    b["erstellt"] = (datetime.datetime.now() - datetime.timedelta(days=tage)).isoformat(timespec="seconds"); from tropfen.data.bundle import bundle_to_json; open(p, "w", encoding="utf-8").write(bundle_to_json(b))
alter = lambda: next((p for p in sicherheit.punkte("a", "b", "c", "", 3, {}, D) if p["titel"] == "Alter der Schlüssel"), None)
ok(alter() is None, "Alter: junge Schlüssel – kein Punkt in der Übersicht"); altern("Neu", 400); x = alter(); ok(x and x["stufe"] == "info" and "13 Monaten" in x["text"], "Alter: nach einem Jahr ein Hinweis")
altern("Neu", 800); ok(alter()["stufe"] == "warn", "Alter: nach zwei Jahren „verbessern“")

# ---------------------------------------------------------------- Reisemodus
R = os.path.join(D, "stick", "Tropfen"); os.makedirs(R); os.makedirs(os.path.join(R, "tropfen", "data")); shutil.copy(reise.__file__, os.path.join(R, "tropfen", "data", "reise.py")); open(os.path.join(R, "Tropfen.pyw"), "w").close()
alt_env = {k: os.environ.pop(k, None) for k in ("TROPFEN_CONFIG", "APPIMAGE")}
import importlib.util
sp = importlib.util.spec_from_file_location("reise_stick", os.path.join(R, "tropfen", "data", "reise.py")); S = importlib.util.module_from_spec(sp); sp.loader.exec_module(S)
heim = os.path.join(D, "heim"); os.makedirs(os.path.join(heim, "schluesselbuende")); open(os.path.join(heim, "einstellungen.json"), "w").write("{}"); open(os.path.join(heim, "schluesselbuende", "a.json"), "w").write("geheim")
ok(S.ort() == os.path.join(R, "Tropfen-Daten") and not S.an() and S.hindernis() == "", "Reisemodus: aus dem Quelltext neben dem Programm, noch aus")
S.einschalten(heim); ok(S.an() and S.ordner() == os.path.join(R, "Tropfen-Daten") and open(os.path.join(S.ordner(), "schluesselbuende", "a.json")).read() == "geheim" and os.path.exists(os.path.join(heim, "einstellungen.json")) and wirft(lambda: S.einschalten(heim), "schon an"),
                            "einschalten: alles kopiert, das Alte bleibt, zweimal geht nicht")
open(os.path.join(S.ordner(), "einstellungen.json"), "w").write('{"neu": 1}'); liegt = S.ausschalten(heim)
ok(not S.an() and os.path.isdir(liegt) and open(os.path.join(heim, "einstellungen.json")).read() == "{}", "ausschalten: Vorhandenes wird nicht überschrieben, die Reise-Daten bleiben liegen")
os.replace(liegt, os.path.join(R, "Tropfen-Daten")); leer = os.path.join(D, "leer", "Tropfen"); ok(S.ausschalten(leer) == "" and open(os.path.join(leer, "einstellungen.json")).read() == '{"neu": 1}' and not os.path.exists(os.path.join(R, "Tropfen-Daten")), "ausschalten auf einem PC ohne Einstellungen: zieht um")
os.environ["APPIMAGE"] = os.path.join(R, "Tropfen.AppImage"); ok(S.ort() == os.path.join(R, "Tropfen-Daten"), "AppImage: neben der Datei, nicht im eingehängten Bild"); os.environ.pop("APPIMAGE")
frozen = lambda exe, **env: subprocess.run([sys.executable, "-c", f"import sys,os; sys.frozen=True; sys.executable={exe!r}; os.environ.update({env!r}); sys.path.insert(0,{os.path.dirname(reise.__file__)!r}); import reise; print(reise.ort() or 'fest')"], capture_output=True, text=True).stdout.strip()
fest, lose = (["/usr/lib/tropfen/Tropfen", "/opt/Tropfen/Tropfen"], "/media/stick/Tropfen/Tropfen") if os.name != "nt" else (
    [os.path.join(os.environ["LOCALAPPDATA"], "Programs", "Tropfen", "Tropfen.exe").upper(), os.path.join(os.environ["ProgramFiles"], "Tropfen", "Tropfen.exe")], "E:\\Tropfen\\Tropfen.exe")
ok([frozen(x) for x in fest] == ["fest", "fest"] and frozen(lose) == os.path.join(os.path.dirname(lose), "Tropfen-Daten"), "fest installiert: kein Reisemodus, vom Stick: ja")
for k, v in alt_env.items():
    if v is not None: os.environ[k] = v
ok(reise.ordner() == "" and wirft(lambda: reise.einschalten(D)), "mit eigenem Einstellungsort (TROPFEN_CONFIG) nie")

# ---------------------------------------------------------------- Speicherschutz
from tropfen import speicherschutz as P
f = P.Fest(b"geheim" * 9); a = f.adresse; ok(bytes(f) == b"geheim" * 9 and len(f) == 54 and a % 4096 == 0, f"fester Speicher: eigene Seite, Inhalt stimmt (festgehalten: {'ja' if f.gesperrt else 'nein'})"); f.weg(); f.weg(); ok(bytes(f) == b"" and f.adresse == 0, "freigegeben: leer, doppelt geht")
if sys.platform.startswith("linux"):
    s = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0,{os.path.dirname(os.path.dirname(P.__file__))!r}); from tropfen import speicherschutz as P; print(P.start(True)); import resource; print(resource.getrlimit(resource.RLIMIT_CORE)[0]); "
                        "import ctypes; print(ctypes.CDLL(None).prctl(3,0,0,0,0)); print(P.start())"], capture_output=True, text=True).stdout.split("\n")
    ok("core" in s[0] and "prctl" in s[0] and s[1:3] == ["0", "0"] and s[3] == s[0], "Programmstart: keine Speicherabbilder, andere Programme bleiben draußen; ein zweites Mal ändert nichts")

# ---------------------------------------------------------------- Mitschnitt
from tropfen.audio.mitschnitt import Mitschnitt
w = os.path.join(D, "m.wav"); m = Mitschnitt(w, 8000, max_s=0.5); m.gehoert(np.full(1000, 0.5)); m.gesendet(np.full(1500, -0.25)); m.gehoert(np.full(1000, 2.0)); m.gehoert(np.array([np.nan] * 1000)); m.gehoert(np.zeros(5000)); voll = m.offen; m.zu()
with wave.open(w) as x: n, art = x.getnframes(), (x.getnchannels(), x.getsampwidth(), x.getframerate()); d = np.frombuffer(x.readframes(n), "<i2").reshape(-1, 2)
ok(art == (2, 2, 8000) and n == 4000 and not voll and m.sekunden == 0.5, "Mitschnitt: zwei Kanäle, hört an der Grenze auf")
ok(d[0, 0] == 16384 and not d[:1000, 1].any() and (d[1000:2500, 1] == -8192).all() and not d[2500:, 1].any() and d[1000, 0] == 32767 and d[2000, 0] == 0, "links gehört, rechts gesendet – zur richtigen Zeit; zu laut oder ungültig stört nicht")
from tropfen.audio import live
class Eng:
    fs = 8000
    def feed(self, b): self.n = getattr(self, "n", 0) + len(b)
q = live.LiveRunner.__new__(live.LiveRunner); q.eng, q.mitschnitt = Eng(), None; q._hoeren(np.zeros(10)); q.mitschneiden(w); q._hoeren(np.ones(100)); e = q.mitschnitt_ende(); q._hoeren(np.zeros(5)); ok(q.eng.n == 115 and e.n == 100 and q.mitschnitt_ende() is None, "Live-Funk: mitschneiden an und aus, der Empfang läuft einfach weiter")

# ---------------------------------------------------------------- QR-Codes aus Bildern
rng = np.random.default_rng(7)
def bild(m, px=6, rand=4): a = np.pad(np.array(m), rand); return np.where(np.kron(a, np.ones((px, px), bool)), 20.0, 235.0)
def schraeg(b, grad, kipp, rausch):
    """Drehen und perspektivisch verzerren (rückwärts abgetastet), dazu Rauschen und ein Helligkeitsverlauf"""
    h, w = b.shape; W = int(max(h, w) * 1.6); y, x = np.mgrid[0:W, 0:W].astype(float); c, s = math.cos(math.radians(grad)), math.sin(math.radians(grad)); u, v = (x - W / 2) / W, (y - W / 2) / W
    t = 1 + kipp * u + kipp / 2 * v; u, v = u / t, v / t; X, Y = (c * u + s * v) * W + w / 2, (-s * u + c * v) * W + h / 2; i, j = np.floor(X).astype(int), np.floor(Y).astype(int); fx, fy = X - i, Y - j
    g = lambda i, j: np.where((i >= 0) & (j >= 0) & (i < w) & (j < h), b[np.clip(j, 0, h - 1), np.clip(i, 0, w - 1)], 235.0)
    z = g(i, j) * (1 - fx) * (1 - fy) + g(i + 1, j) * fx * (1 - fy) + g(i, j + 1) * (1 - fx) * fy + g(i + 1, j + 1) * fx * fy
    return z * (0.55 + 0.45 * x / W) + rng.normal(0, rausch, z.shape)
inh = [b"Hallo", "Größe und Käse – tropfen:".encode() * 5, bytes(range(1, 128)) * 5, b"z" * 1300, b"q" * 2331]
ok(all(qrlesen.finden(bild(qr.encode(t), 4)) == [t] for t in inh), "QR lesen: Versionen 1 bis 40, gerade")
gut = sum(qrlesen.finden(schraeg(bild(qr.encode(inh[k % 3]), 6), g, kp, 6)) == [inh[k % 3]] for k, (g, kp) in enumerate([(0, 0.2), (13, 0.1), (45, 0), (90, 0.25), (179, -0.2), (-37, 0.15), (260, 0.1), (5, -0.3), (118, 0.2)]))
ok(gut == 9, f"QR lesen: gedreht, gekippt, ungleich hell und verrauscht ({gut} von 9)")
z = np.full((600, 1150), 240.0); a1, a2 = bild(qr.encode(b"links" * 40), 5), bild(qr.encode(b"rechts" * 40), 5); z[30:30 + len(a1), 20:20 + len(a1)] = a1; z[40:40 + len(a2), 600:600 + len(a2)] = a2; ok(qrlesen.finden(z) == [b"links" * 40, b"rechts" * 40], "zwei Codes auf einem Blatt, von links nach rechts")
c = bild(qr.encode(inh[2]), 6); yy, xx = np.mgrid[0:c.shape[0], 0:c.shape[1]]; c[(yy - 330) ** 2 + (xx - 300) ** 2 < 60 ** 2] = 235; ok(qrlesen.finden(c) == [inh[2]], "ein Fleck auf dem Code: Reed-Solomon ergänzt es")
c[200:460, 150:460] = 235; ok(qrlesen.finden(c) == [], "zu viel zerstört: nichts statt etwas Falschem")
ok(all(qrlesen.finden(x) == [] for x in (rng.integers(0, 256, (300, 400)).astype(float), np.zeros((50, 50)), np.full((3, 9), 9.0), np.kron(rng.integers(0, 2, (40, 40)) * 255.0, np.ones((8, 8))))), "Zufallsbilder, leer, winzig: nichts gefunden, kein Absturz")
bl = [int(v) for v in rng.integers(0, 256, 60)]; from tropfen.data.qr import _divisor, _remainder
voll = bl + _remainder(bl, _divisor(26)); r = []
for n in range(0, 16):
    k = list(voll)
    for i in rng.choice(len(k), n, replace=False): k[i] ^= int(rng.integers(1, 256))
    r.append(qrlesen.reparieren(k, 26))
ok(all(x == voll for x in r[:14]) and all(x is None or x != voll for x in r[14:]), "Reed-Solomon: 13 von 13 möglichen Fehlern berichtigt, 14 und 15 nicht")

# ---------------------------------------------------------------- Notfallkarten
from tropfen.laufwerk import ablage as AB, kopf as KO
wh = KO.wh2_neu(); karte = N.wieder_karte(wh, "Büro <&> „X“"); c = N.codes(karte["zeilen"]); s = N.seite([karte]); ohne = "".join(wh.split())
ok(len(c) == 2 and all(len(x.encode()) <= N.JE_CODE + 21 for x in c) and KO.wh2_aus_text(N.zusammen(c[::-1])[0]) == ohne, "Karte: zwei Codes, in beliebiger Reihenfolge wieder der Schlüssel")
ok(N.zusammen(c[1:]) == (c[1].split("\n", 1)[1], [1]) and N.zusammen(["tropfen:abc"]) == ("tropfen:abc", []), "es fehlt ein Code: gesagt, welcher; fremder Code bleibt, wie er ist")
ok("&lt;&amp;&gt;" in s and "<script" not in s and not re.search(r"https?://|src=|url\(", s) and s.count("<svg") == 2, "die Seite: Namen sicher eingesetzt, kein Skript, keine fremden Adressen")
wege = re.findall(r'<path d="([^"]*)"', s); n = int(re.search(r'viewBox="-4 -4 (\d+)', s)[1]); m = np.zeros((n - 8, n - 8), bool)
for x, y, l in re.findall(r"M(\d+) (\d+)h(\d+)", wege[0]): m[int(y), int(x):int(x) + int(l)] = True
ok(qrlesen.finden(bild(m, 5)) == [c[0].encode()], "der gezeichnete Code lässt sich lesen")
p = os.path.join(D, "wh.txt"); AB.schreiben(p, "Mein: Laufwerk", "", wh); ok(AB.wofuer(open(p, encoding="utf-8").read()) == "Mein: Laufwerk" and AB.wofuer("Tropfen – Wiederherstellungsschlüssel für die gespeicherten Schlüsselbunde (512 Zeichen):\nabc") == "", "Name des Laufwerks aus der gespeicherten Datei")
teile = aufteilen.aufteilen('{"a": 1}', 2, 3); tk_ = [N.teil_karte(x, i, 3, 2, "AB") for i, x in enumerate(teile, 1)]; t, f_ = N.zusammen([x for k in tk_[1:] for x in N.codes(k["zeilen"])][::-1]); ok(not f_ and aufteilen.zusammensetzen(aufteilen.lesen(t)) == '{"a": 1}' and N.seite(tk_).count('class="karte"') == 3, "Teile eines Schlüsselbunds als Karten: zwei von drei genügen")
try:
    from PIL import Image
    Image.fromarray(np.clip(np.hstack([np.pad(b, ((0, 600 - len(b)), (0, 0)), constant_values=235) for b in (bild(qr.encode(x.encode()), 5) for x in c)]), 0, 255).astype(np.uint8)).save(os.path.join(D, "karte.jpg"), quality=70); ok(KO.wh2_aus_text(N.zusammen(qrlesen.aus_datei(os.path.join(D, "karte.jpg")))[0]) == ohne, "als JPG-Foto gespeichert und wieder gelesen")
except ImportError: print("ausgelassen: JPG (ohne Pillow)")

# ---------------------------------------------------------------- Sync-Server auf diesem PC
sv = syncserver.Server(os.path.join(D, "sv"), "tok", 0, nur_hier=True); u = f"http://127.0.0.1:{sv.port}/tropfen"; E1, E2 = geraet("e1"), geraet("e2"); kontakte.save("Emil", "e1", "e2", "e3", "", folder=E1)
sync.sync_once(sync.ServerTarget(u, "tok"), PW, E1); sync.sync_once(sync.ServerTarget(u, "tok"), PW, E2); ok(kontakte.load("Emil", E2)[0]["s1_master"] == "e1" and wirft(lambda: sync.sync_once(sync.ServerTarget(u, "x"), PW, E2), "401"), "Server im Programm: zwei Geräte abgeglichen, falsches Token abgelehnt")
sv.ende(); ok(wirft(lambda: sync.sync_once(sync.ServerTarget(u, "tok"), PW, E2)) and wirft(lambda: syncserver.Server(D, "", 0), "Token"), "beendet: nicht mehr erreichbar; ohne Token startet er nie")
ok(all(re.fullmatch(r"(\d{1,3}\.){3}\d{1,3}", x) and not x.startswith("127.") for x in syncserver.adressen()), "Adressen für die anderen Geräte")
from tropfen.data import caddy
ok([caddy.adresse_pruefen(x) for x in ("https://Sync.Example.org/x", "a-b.dyndns.net.")] == ["sync.example.org", "a-b.dyndns.net"] and all(wirft(lambda x=x: caddy.adresse_pruefen(x), "Internet-Adresse") for x in ("", "localhost", "1.2.3.4", "a b.de", "-x.de", "x..de")), "Internet-Adresse: aufgeräumt, Falsches abgelehnt")
ok(len(caddy.SUMMEN) == 6 and all(re.fullmatch(r"[0-9a-f]{128}", x) for x in caddy.SUMMEN.values()), "Caddy: sechs festgeschriebene Prüfsummen")
class Netz:
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def read(self, n, _da=[b"boeses Programm"]): return _da.pop() if _da else b""
import urllib.request as UR
echt, UR.urlopen = UR.urlopen, lambda *a, **k: Netz()
if caddy.paket(): ok(wirft(lambda: caddy.holen(os.path.join(D, "caddy")), "Prüfsumme") and not os.listdir(os.path.join(D, "caddy")), "verändertes Paket: abgelehnt, nichts bleibt liegen")
UR.urlopen = echt

# ---------------------------------------------------------------- Tempo der Dateiarbeiten
from tropfen import resources
j = resources.Job(None, "x"); uhr = [100.0]; echt_zeit, resources.time = resources.time, type("T", (), {"monotonic": staticmethod(lambda: uhr[0]), "time": time.time, "sleep": time.sleep, "perf_counter": time.perf_counter})
for i in range(1, 21): uhr[0] += 0.1; j.progress(i / 40, None, i * 1_000_000)
v1 = j.tempo(); uhr[0] += 0.1; j.progress(0.5, None, 500_000); uhr[0] += 0.1; j.progress(0.5, None, 1_500_000); v2 = j.tempo(); uhr[0] += 20; v3 = j.tempo(); resources.time = echt_zeit
ok(9.9e6 < v1 < 10.1e6 and 8e6 < v2 < 11e6 and v3 is None, "Tempo: 10 MB/s, über die nächste Datei hinweg, nach einer Pause keins")

print(); shutil.rmtree(D, ignore_errors=True)
if FEHLER: print(f"{len(FEHLER)} FEHLER:", *FEHLER, sep="\n  "); sys.exit(1)
print("ALLE OK")
