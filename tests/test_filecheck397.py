"""Dateien prüfen und retten (3.9.7): heile Dateien, falscher Schlüsselbund, kaputte Blöcke, kaputte Längen, abgeschnitten, fehlende oder
   zusätzliche Bytes, gepackt und ungepackt, Stufe 2 und 3, Ordner-Archive. Aufruf: python test_filecheck397.py [Ordner]"""
import os, random, struct, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..")))
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(1, os.path.join(HERE, "stubs_nacl"))
from tropfen import resources
from tropfen.core import filecheck as C, filecrypt as F, folder as O
resources.FILE_CHUNK = 64 << 10                            # kleine Blöcke: schnell und trotzdem viele
fails, T0 = 0, time.time()


def ok(c, name):
    global fails
    print(("PASS " if c else "FAIL ") + name + f"   [{time.time() - T0:.0f}s]", flush=True)
    fails += not c


D = tempfile.mkdtemp(prefix="tropfen_pruef_"); P = lambda n: os.path.join(D, n)
A = ("Anna", "Anna-S1-xyz", "Anna-S2-xyz", "Anna-S3-xyz", b"zusatz"); B = ("Ben", "Ben-S1", "Ben-S2", "Ben-S3", None)
rnd = random.Random(5)
roh = bytes(rnd.getrandbits(8) for _ in range(700_000)); text = ("Zeile mit Text, die sich packen lässt.\n" * 20000).encode()
open(P("roh.bin"), "wb").write(roh); open(P("text.txt"), "wb").write(text)


def enc(n, stufe):
    """stufe 2 = alte Datei (S1 + S2), wie sie frühere Stände schrieben – neue gibt es nur noch mit S1 + S2 + S3"""
    z = P(f"{n}.{stufe}.trpf"); F._STUFE = stufe
    try: F.encrypt_file(P(n), z, A[1], A[2], A[3], A[4])
    finally: F._STUFE = 3
    return z


def kopie(q, name, aendern):
    d = bytearray(open(q, "rb").read()); d = aendern(d) or d
    z = P(name); open(z, "wb").write(d); return z


def lagen(q):
    """[(Position des Längenfelds, Länge)] aller Blöcke"""
    with open(q, "rb") as f: k = F.read_header(f)
    d = open(q, "rb").read(); pos, aus = len(k.head), []
    while True:
        n = struct.unpack(">I", d[pos:pos + 4])[0]
        if n == 0: return aus
        aus.append((pos, n)); pos += 4 + n


def gerettet(z, bund=A):
    r = C.retten(z, D, bund); d = open(r["path"], "rb").read(); os.remove(r["path"]); return r, d


chunk = resources.FILE_CHUNK
for n, voll in (("roh.bin", roh), ("text.txt", text)):
    for st in (2, 3):
        q = enc(n, st); L = lagen(q); b = C.pruefen(q, [B, A])
        ok(b["zustand"] == "ok" and b["bund"] == "Anna" and b["name"] == n and b["groesse"] == len(voll) and not b["kaputt"], f"{n} S{st}: heil, richtiger Schlüsselbund gefunden")
        ok(C.pruefen(q, [B])["zustand"] == "schluessel", f"{n} S{st}: kein passender Schlüsselbund")
        k = kopie(q, "k1.trpf", lambda d: d.__setitem__(L[3][0] + 4 + L[3][1] // 2, d[L[3][0] + 4 + L[3][1] // 2] ^ 1)); b = C.pruefen(k, [A]); r, d = gerettet(k)
        ok(b["zustand"] == "beschaedigt" and b["kaputt"] == [(3, 3)] and b["verloren"] == chunk and d[:2 * chunk] == voll[:2 * chunk]
           and d[2 * chunk:3 * chunk] == bytes(chunk) and d[3 * chunk:] == voll[3 * chunk:], f"{n} S{st}: ein kaputter Block – genau 64 KiB fehlen")
        k = kopie(q, "k2.trpf", lambda d: d.__setitem__(slice(L[4][0], L[4][0] + 4), b"\xff\xff\xff\xff")); b = C.pruefen(k, [A]); r, d = gerettet(k)
        erw = [] if n == "roh.bin" else [(4, 4)]
        ok(b["kaputt"] == erw and d[:3 * chunk] == voll[:3 * chunk] and d[4 * chunk:] == voll[4 * chunk:] and len(d) == len(voll), f"{n} S{st}: Längenfeld kaputt – {'nichts' if not erw else 'nur dieser Block'} verloren")
        k = kopie(q, "k3.trpf", lambda d: d[:L[5][0] + 4 + L[5][1] // 2]); b = C.pruefen(k, [A]); r, d = gerettet(k)
        ok(b["zustand"] == "abgeschnitten" and len(d) == len(voll) and d[:4 * chunk] == voll[:4 * chunk] and not any(d[4 * chunk:]), f"{n} S{st}: abgeschnitten – der Anfang ist da")
        k = kopie(q, "k4.trpf", lambda d: d[:L[2][0] + 60] + d[L[2][0] + 67:]); b = C.pruefen(k, [A]); r, d = gerettet(k)
        ok(b["kaputt"] and d[:chunk] == voll[:chunk] and d[2 * chunk:] == voll[2 * chunk:], f"{n} S{st}: 7 Byte fehlen mittendrin – danach geht es weiter")
        k = kopie(q, "k4b.trpf", lambda d: d[:L[2][0] + 60] + d[L[2][0] + 67:L[3][0] - 2] + b"\0\0" + d[L[3][0]:]); b = C.pruefen(k, [A]); r, d = gerettet(k)
        ok(b["verloren"] == chunk and d[:chunk] == voll[:chunk] and d[2 * chunk:] == voll[2 * chunk:], f"{n} S{st}: … auch wenn direkt davor Nullen stehen: genau ein Block verloren")
        k = kopie(q, "k5.trpf", lambda d: d.__setitem__(L[0][0] + 20, d[L[0][0] + 20] ^ 8)); b = C.pruefen(k, [A]); r, d = gerettet(k)
        ok(b["zustand"] == "beschaedigt" and b["bund"] == "Anna" and d == voll, f"{n} S{st}: Name/Größe kaputt – Inhalt trotzdem vollständig")
        if st == 3:
            k = kopie(q, "k6.trpf", lambda d: d.__setitem__(len(d) - 5, d[-5] ^ 1)); b = C.pruefen(k, [A])
            ok(b["zustand"] == "beschaedigt" and b["verloren"] == 0, f"{n} S3: nur die Gesamt-Prüfsumme kaputt")
            k = kopie(q, "k8.trpf", lambda d: d[:-32]); b = C.pruefen(k, [A]); r, d = gerettet(k)
            ok(b["zustand"] == "beschaedigt" and "Gesamt-Prüfsumme fehlt" in b["grund"] and b["verloren"] == 0 and d == voll, f"{n} S3: die Prüfsumme am Ende fehlt – kein „abgeschnitten“, vom Inhalt fehlt nichts")
        for was, mehr in (("4 Byte Müll", b"ABCD"), ("viele Nullen", bytes(100_000)), ("eine zweite Kopie der Datei", open(q, "rb").read())):
            k = kopie(q, "k9.trpf", lambda d: d + mehr); b = C.pruefen(k, [A]); r, d = gerettet(k)
            ok(b["zustand"] == "beschaedigt" and "fremde Daten" in b["grund"] and b["verloren"] == 0 and d == voll, f"{n} S{st}: hinten angehängt: {was} – richtig benannt, Inhalt heil")
        k = kopie(q, "k10.trpf", lambda d: d.__setitem__(L[-2][0] + 30, d[L[-2][0] + 30] ^ 1)); b = C.pruefen(k, [A]); r, d = gerettet(k)
        ok(b["zustand"] == "beschaedigt" and len(b["kaputt"]) == 1 and d[-1000:] == voll[-1000:], f"{n} S{st}: vorletzter Block kaputt – der letzte wird trotzdem gelesen")
        k = kopie(q, "k7.trpf", lambda d: d.__setitem__(40, d[40] ^ 1))
        ok(C.pruefen(k, [A])["zustand"] == "schluessel", f"{n} S{st}: Kopf kaputt – ehrlich „nicht lesbar“")
open(P("leer.txt"), "wb").close(); ok(C.pruefen(enc("leer.txt", 3), [A])["zustand"] == "ok", "leere Datei")
ok(C.pruefen(P("text.txt"), [A])["zustand"] == "keine", "keine Tropfen-Datei")
# viele zufällige Schäden: nie ein Absturz, nie falsche Daten
q = enc("roh.bin", 2); falsch = 0
for r_ in range(40):
    def wirr(d):
        for _ in range(rnd.randint(1, 4)): d[rnd.randrange(120, len(d))] ^= 1 << rnd.randrange(8)
    k = kopie(q, "z.trpf", wirr); b = C.pruefen(k, [A]); r, d = gerettet(k)
    for a in range(0, len(roh), chunk):
        s = d[a:a + chunk]
        if s != roh[a:a + chunk] and any(s): falsch += 1
ok(not falsch, "40 Dateien mit zufälligen Bitfehlern: Gerettetes ist immer echt, nie erfunden")
# Ordner
os.makedirs(P("Urlaub/Bilder")); inhalt = {}
for i in range(12):
    n = f"Urlaub/Bilder/foto{i}.jpg"; inhalt[n] = bytes(rnd.getrandbits(8) for _ in range(50_000)); open(P(n), "wb").write(inhalt[n])
O.encrypt_folder(P("Urlaub"), P("u.trpf"), A[1], A[2], A[3], A[4]); L = lagen(P("u.trpf"))
k = kopie(P("u.trpf"), "u2.trpf", lambda d: d.__setitem__(L[4][0] + 99, d[L[4][0] + 99] ^ 1)); b = C.pruefen(k, [A]); r = C.retten(k, D, A)
da = {os.path.relpath(os.path.join(w, f), r["path"]).replace(os.sep, "/"): open(os.path.join(w, f), "rb").read() for w, _o, fs in os.walk(r["path"]) for f in fs}
ok(b["ordner"] and r["dateien"] == len(da) >= 9 and all(inhalt["Urlaub/" + n] == v for n, v in da.items()), f"Ordner: {len(da)} von 12 Dateien gerettet, alle echt")
ok(not any(n.endswith(".tar") for n in os.listdir(D)), "kein Rest-Archiv liegt herum")
import shutil; shutil.rmtree(D, ignore_errors=True)
print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
