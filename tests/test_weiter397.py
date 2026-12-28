"""3.9.7: Prüfsumme des Originals (Grok 33) und eine abgebrochene Verschlüsselung fortsetzen (Grok 32, core/fortsetzen.py)"""
import hashlib, os, random, shutil, subprocess, sys, tempfile, time, types
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
TMP = tempfile.mkdtemp(prefix="weiter397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(TMP, "cfg", "einstellungen.json")
from tropfen import resources
from tropfen.core import fehlerschutz as FS, filecheck, filecrypt as F, fortsetzen as W, signatur
from tropfen.errors import Cancelled, DecodeError
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n, flush=True); fails += not c
def wirft(tun):
    try: tun()
    except Exception as ex: return ex
    return None
KR = ("Master eins", "Master zwei", "Master drei", b"zusatz"); W.AB = 2 << 20; r = random.Random(397); MB = 1 << 20
auf = lambda p, **k: F.decrypt_file(p, None, KR[1], KR[2], KR[3], master1=KR[0], dst=p + ".klar", **k)
def lies(p):
    with open(p, "rb") as f: return f.read()
def leg(p, b, zeit=1.7e9):
    with open(p, "wb") as f: f.write(b)
    os.utime(p, (zeit, zeit))
if len(sys.argv) > 1:                                      # Kindprozess: verschlüsseln, bis jemand ihn umbringt
    W.ABSCHNITT, F.SUMME_BIS = 4, int(sys.argv[3]); F.encrypt_file(sys.argv[1], sys.argv[2], *KR, merken=True); sys.exit(0)

# ---------------------------------------------------------------- Prüfsumme des Originals
q = os.path.join(TMP, "brief.txt"); inhalt = b"Hallo Welt\n" * 5000; leg(q, inhalt); soll = hashlib.sha256(inhalt).hexdigest()
i = F.encrypt_file(q, q + ".trpf", *KR); a = auf(q + ".trpf"); b = filecheck.pruefen(q + ".trpf", [("Teng", *KR)])
ok(i["sha256"] == a["sha256"] == b["sha256"] == soll and b["zustand"] == "ok", "SHA-256 des Originals: steht verschlüsselt in der Datei, beim Entschlüsseln und Prüfen verglichen")
roh = lies(q + ".trpf"); ok(soll.encode() not in roh and bytes.fromhex(soll) not in roh, "von außen ist sie nicht zu sehen")
grenze, F.SUMME_BIS = F.SUMME_BIS, 1000; i = F.encrypt_file(q, q + ".g.trpf", *KR); b = filecheck.pruefen(q + ".g.trpf", [("Teng", *KR)]); F.SUMME_BIS = grenze
ok(i["sha256"] == soll and b["sha256"] == "" and b["zustand"] == "ok", "sehr große Dateien: nicht zweimal lesen – die Summe steht dann nur im Ergebnis")
echt = F._original; F._original = lambda *_a: "ab" * 32; ex = wirft(lambda: F.encrypt_file(q, q + ".f.trpf", *KR)); F._original = echt
ok("geändert" in str(ex) and not os.path.exists(q + ".f.trpf"), "das Original ändert sich zwischen den beiden Durchgängen: Abbruch, nichts gespeichert")
sig = hashlib.sha256                                       # Ein Fehler in S1 (nach allen anderen Prüfungen) fiele auf: beim Entschlüsseln eine falsche Summe vorspielen
class Falsch:
    def __init__(self, *_a): self.h = sig()
    def update(self, b): self.h.update(b)
    def hexdigest(self): return "cd" * 32
alt = F.hashlib; F.hashlib = types.SimpleNamespace(sha512=hashlib.sha512, shake_256=hashlib.shake_256, sha256=lambda *a: Falsch() if not a else sig(*a)); ex = wirft(lambda: auf(q + ".trpf")); F.hashlib = alt
ok(isinstance(ex, DecodeError) and "Prüfsumme des Originals" in str(ex), "käme beim Entschlüsseln etwas anderes heraus: klarer Satz, nichts gespeichert")

# ---------------------------------------------------------------- fortsetzen
gross = os.path.join(TMP, "film.mkv"); G = r.randbytes(24 * MB) + b"Ende"; leg(gross, G); text = os.path.join(TMP, "lang.log"); L = r.randbytes(12 * MB).hex().encode(); leg(text, L)
def abbrechen(src, dst, anteil, keys=KR, wort="verschlüsseln", **kw):
    """Bis zu diesem Anteil verschlüsseln, dann „Abbrechen“ → die Ausnahme"""
    job, alt = resources.Job(), resources.progress
    def fort(f, *a, **k):
        if f >= anteil and wort in str(a[:1]) + str(job.cur): job.cancel()
        return alt(f, *a, **k)
    resources.progress = fort
    try:
        with resources.running(job): F.encrypt_file(src, dst, *keys, merken=True, **kw)
    except Cancelled as ex: return ex
    finally: resources.progress = alt
    return None
def innen(p, b, schutz):
    """Der Container ohne Fehlerschutz, so weit er heil ist"""
    if not schutz: return b
    voll = FS.abschnitt_groesse(FS.VOLL, schutz); n = len(b) // voll if p.endswith(W.ENDUNG) else None
    import io
    try: return FS.Leser(io.BytesIO(b), n * voll if n else None).read() if n != 0 else b""
    except DecodeError: return b""
def weiter(src, klar, anteil=0.7, dazwischen=None, keys=KR, **kw):
    """abbrechen, etwas anstellen, noch einmal → (alles gut?, Info, „fort“ oder „neu“)"""
    dst = src + ".trpf"; halb = dst + W.ENDUNG; schutz = kw.get("schutz", 0)
    for p in (dst, halb, halb + W.LISTE): os.path.exists(p) and os.remove(p)
    ex = abbrechen(src, dst, anteil, **kw); liegt = os.path.isfile(halb); vorher = innen(halb, lies(halb), schutz) if liegt else b""
    if dazwischen: dazwischen(halb)
    i = F.encrypt_file(src, dst, *keys, merken=True, **kw); neu = innen(dst, lies(dst), schutz); d = F.decrypt_file(dst, None, *keys[1:], master1=keys[0], dst=dst + ".klar"); gleich = lies(d["path"]) == klar; os.remove(d["path"])
    b = filecheck.pruefen(dst, [("Teng", *keys)])["zustand"]
    # Die wichtigste Regel: dieselben Zufallswerte im Kopf nur, wenn auch alles danach Byte für Byte gleich ist
    art = "neu" if neu[12:60] != vorher[12:60] else "fort" if neu[:len(vorher)] == vorher or dazwischen else "VERSCHIEDEN"
    gut = isinstance(ex, Cancelled) and getattr(ex, "liegt", "") == halb and liegt and gleich and b == "ok" and not os.path.exists(halb) and not os.path.exists(halb + W.LISTE) and (art == "fort") == (i["fortgesetzt"] > 0)
    return gut, i, art, vorher, neu
W.ABSCHNITT = 4
for modus, bis in (("", grenze), (", Datei über 2 GB (mit Liste)", 1000)):
    F.SUMME_BIS = bis
    for titel, src, klar, kw in (("ohne Fehlerschutz", gross, G, {}), ("mit Fehlerschutz 5/6", gross, G, dict(schutz=1)), ("mit Fehlerschutz 1/2", gross, G, dict(schutz=4)), ("gepackt", text, L, {}),
                                 ("gepackt, mit Fehlerschutz", text, L, dict(schutz=1)), ("mit Zusatz-Schichten und Unterschrift", gross, G, dict(zusatz=1, unterschrift=signatur.neu())),
                                 ("mit verborgener Größe", gross, G, dict(fuellen=True)), ("mit Notiz", gross, G, dict(angaben={"notiz": "für Oma"}))):
        gut, i, art, *_x = weiter(src, klar, **kw)
        ok(gut and art == "fort" and i["fortgesetzt"] >= 13 * MB and i["sha256"] == hashlib.sha256(klar).hexdigest(), f"{titel}{modus}: abgebrochen und ab {i['fortgesetzt'] // MB} MB fortgesetzt, das Vorhandene blieb Byte für Byte, die Datei ist ganz")
    def schneiden(p):                                      # mitten in einem Block abgerissen (Absturz)
        with open(p, "r+b") as f: f.truncate(os.path.getsize(p) - 300001)
    gut, i, art, *_x = weiter(gross, G, dazwischen=schneiden); ok(gut and i["fortgesetzt"] >= 15 * MB, f"mitten in einem Block abgerissen{modus}: ab dort weiter")
    def leer_hinten(p):                                    # Stromausfall: das Ende ist angelegt, aber nie geschrieben worden
        with open(p, "r+b") as f: f.seek(-2500000, 2); f.write(bytes(2500000))
    for s in (0, 1):
        gut, i, art, vor, neu = weiter(gross, G, dazwischen=leer_hinten, schutz=s); ok(gut and 5 * MB <= i["fortgesetzt"] <= 15 * MB and neu[:len(vor)] == vor, f"Stromausfall, am Ende stehen Nullen{' (mit Fehlerschutz)' if s else ''}{modus}: ab der letzten heilen Stelle weiter, es kommt dasselbe heraus")
    for wo, was, erwartet in ((5, "im fertigen Teil", "neu"), (19, "im angekündigten, noch nicht fertigen Teil", "neu"), (22, "dahinter", "neu" if bis == grenze else "fort")):
        H = G[:wo * MB] + b"anders" + G[wo * MB + 6:]; gut, i, art, *_x = weiter(gross, H, dazwischen=lambda p: leg(gross, H)); leg(gross, G)
        ok(gut and art == erwartet, f"das Original wurde {was} geändert (gleiche Größe und Zeit){modus}: " + ("von vorn, mit neuen Zufallswerten" if erwartet == "neu" else "dort war noch nichts verschlüsselt, also geht es weiter"))
    gut, i, art, *_x = weiter(gross, G, dazwischen=lambda p: leg(gross, G, 1.6e9)); leg(gross, G); ok(gut and art == "neu", f"andere Änderungszeit{modus}: von vorn (sie steht in den Angaben)")
    alt = F.zlib; andere = types.SimpleNamespace(compress=lambda b, _s: alt.compress(b, 1), error=alt.error, decompressobj=alt.decompressobj)
    def zlib(z): F.zlib = W.zlib = z
    gut, i, art, *_x = weiter(text, L, dazwischen=lambda p: zlib(andere)); zlib(alt)
    ok(gut and art == "neu", f"eine andere zlib packt anders{modus}: von vorn")
    andere = ("Master eins", "Master zwei", "ein anderer", b""); gut, i, art, *_x = weiter(gross, G, keys=andere); ok(gut and art == "neu", f"anderer Schlüsselbund{modus}: von vorn")
    # Kindprozess, mitten drin umgebracht
    dst = gross + ".trpf"; os.remove(dst); p = subprocess.Popen([sys.executable, os.path.abspath(__file__), gross, dst, str(bis)], env=dict(os.environ)); zeit = time.time() + 60
    while time.time() < zeit and p.poll() is None and not (os.path.exists(dst + W.ENDUNG) and os.path.getsize(dst + W.ENDUNG) > 9 * MB): time.sleep(0.002)
    p.kill(); p.wait(); lag = os.path.exists(dst + W.ENDUNG); i = F.encrypt_file(gross, dst, *KR, merken=True); d = auf(dst); ok(lag and i["fortgesetzt"] >= 5 * MB and lies(d["path"]) == G, f"Programm abgeschossen{modus}: ab {i['fortgesetzt'] // MB} MB weiter, die Datei ist ganz"); os.remove(d["path"])
# ---- die Liste
halb_liste = lambda tun: lambda p: tun(p + W.LISTE)
gut, i, art, *_x = weiter(gross, G, dazwischen=halb_liste(os.remove)); ok(gut and art == "neu", "die Liste fehlt: von vorn, denn eine Änderung fiele sonst nicht auf")
def anhaengen(p):
    with open(p, "ab") as f: f.write(bytes(57))
gut, i, art, *_x = weiter(gross, G, dazwischen=halb_liste(anhaengen)); ok(gut and art == "fort", "halb geschriebener Eintrag in der Liste: zählt nicht, sonst geht es weiter")
def kuerzen(p):
    with open(p, "r+b") as f: f.truncate(80)
gut, i, art, *_x = weiter(gross, G, dazwischen=halb_liste(kuerzen)); ok(gut and art == "fort" and i["fortgesetzt"] == 8 * MB, "die Liste ist kürzer: nur so weit gilt das Vorhandene")
abbrechen(gross, gross + ".trpf", 0.7); ln = lies(gross + ".trpf" + W.ENDUNG + W.LISTE); hh = [hashlib.sha256(G[:n * 4 * MB]).digest() for n in range(1, 8)]
ok(len(ln) == 5 * 40 and not any(h in ln for h in hh), "die Liste verrät nichts: Ohne Schlüssel lässt sich an ihr kein Inhalt probieren")
os.remove(gross + ".trpf" + W.ENDUNG); os.remove(gross + ".trpf" + W.ENDUNG + W.LISTE)
echt = W.Halb.abschnitt
def dreht(self, K, i, chunk, orig):                        # ein Programm schreibt hinein, nachdem der Abschnitt schon angekündigt ist
    echt(self, K, i, chunk, orig)
    if i == 9:
        with open(gross, "r+b") as f: f.seek(11 * MB + 300000); f.write(b"anders")
W.Halb.abschnitt = dreht; ex = wirft(lambda: F.encrypt_file(gross, gross + ".x.trpf", *KR, merken=True)); W.Halb.abschnitt = echt; leg(gross, G)
ok("geändert" in str(ex) and not [n for n in os.listdir(TMP) if ".x.trpf" in n], "das Original ändert sich nach der Ankündigung: Abbruch, nichts bleibt liegen")
F.SUMME_BIS = grenze
# ---- Unterschrift, zweites Programm, Kleinkram
geheim = signatur.neu(); dst = gross + ".trpf"; os.path.exists(dst) and os.remove(dst); echt = F._finish_temp
def voll(tmp, f, path, gut, behalten=False): f.flush(); shutil.copy(tmp, TMP + "/kopie"); return echt(tmp, f, path, gut, behalten)
F._finish_temp = voll; F.encrypt_file(gross, dst, *KR, merken=True, unterschrift=geheim); F._finish_temp = echt; vorher = lies(TMP + "/kopie"); os.remove(dst)
with open(dst + W.ENDUNG, "wb") as f: f.write(vorher[:-40])
i = F.encrypt_file(gross, dst, *KR, merken=True, unterschrift=geheim); ok(i["fortgesetzt"] == 0 and lies(dst)[12:60] != vorher[12:60], "die Unterschrift stand schon da (mit Uhrzeit): von vorn")
os.remove(dst); F._finish_temp = voll; F.encrypt_file(gross, dst, *KR, merken=True); F._finish_temp = echt; vorher = lies(TMP + "/kopie"); os.remove(dst)
with open(dst + W.ENDUNG, "wb") as f: f.write(vorher[:-40])
i = F.encrypt_file(gross, dst, *KR, merken=True); ok(i["fortgesetzt"] == 23 * MB + 0 or i["fortgesetzt"] == 24 * MB, "ohne Unterschrift, fast fertig: nur der letzte Block entsteht neu"); ok(lies(dst) == vorher, "und die Datei ist dieselbe, Byte für Byte")
os.remove(dst); os.remove(TMP + "/kopie"); abbrechen(gross, dst, 0.7); halb = open(dst + W.ENDUNG, "r+b"); from tropfen.data.fileio import allein
vor = lies(dst + W.ENDUNG); ok(allein(halb), "Sperre"); i = F.encrypt_file(gross, dst, *KR, merken=True); d = auf(dst)
ok(i["fortgesetzt"] == 0 and lies(d["path"]) == G and lies(dst + W.ENDUNG) == vor and not [n for n in os.listdir(TMP) if n.endswith(".tmp")], "ein anderes Tropfen schreibt gerade daran: Dieses nimmt einen anderen Namen, beide stören sich nicht"); halb.close(); os.remove(d["path"]); os.remove(dst)
ex = abbrechen(gross, dst, 0.0, wort="file-weiter"); ok(isinstance(ex, Cancelled) and ex.liegt == dst + W.ENDUNG and lies(dst + W.ENDUNG) == vor, "Abbrechen, während Tropfen das Angefangene prüft: Es bleibt, wie es ist")
i = F.encrypt_file(gross, dst, *KR, merken=True); ok(i["fortgesetzt"] >= 13 * MB, "und beim nächsten Mal geht es weiter")
os.remove(dst); leg(dst + W.ENDUNG, b"irgendwas"); i = F.encrypt_file(gross, dst, *KR, merken=True); ok(i["fortgesetzt"] == 0 and not os.path.exists(dst + W.ENDUNG), "unter dem Namen liegt etwas anderes: wird ersetzt")
os.remove(dst); W.AB = 20 * MB; ex = abbrechen(gross, dst, 0.7); ok(not ex.liegt and not os.path.exists(dst + W.ENDUNG) and not [n for n in os.listdir(TMP) if n.endswith(".tmp")], "wenig Fertiges: bleibt nicht liegen")
W.AB = 2 * MB; ex = abbrechen(gross, dst, 0.7, mehr=[("x", "y", "z", None)]); ok(not ex.liegt and not os.path.exists(dst + W.ENDUNG), "für mehrere Schlüsselbunde: nichts bleibt liegen")
lang = os.path.join(TMP, "n" * 245); leg(lang, G[:4 * MB]); i = F.encrypt_file(lang, lang + ".trpf", *KR, merken=True); ok(os.path.exists(lang + ".trpf") and i["fortgesetzt"] == 0, "Name zu lang für „.unfertig“: geht trotzdem")
shutil.rmtree(TMP, ignore_errors=True)
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
