"""3.9.7: Groks Prüfbericht („Fix report for Claude Opus.txt“) – je Punkt ein echter Nachweis.

A1 (C-01)  Datei ändert sich während des Verschlüsselns -> Fehler, KEINE Ausgabe, keine Temp-Datei
A2 (C-13)  „dieselbe Datei“ prüft das Dateisystem (Verknüpfung, harter Link, relativer Pfad), nicht nur den Text
A3 (C-05/C-06)  Umbenennen am Ende scheitert -> Klartext-Temp-Datei bzw. -Ordner wird trotzdem entfernt
A4 (C-17, C-15)  Erweiterungs-Regeln: eigene Mustersprache in linearer Zeit, Hinweis statt Einfrieren/stillem Auslassen
A5 (C-02)  QWERTZ32 in linearer Zeit, Ausgabe Byte für Byte wie vorher
A6 (C-18/C-19)  PNG: höchstens so viel entpacken wie nötig (keine „Bombe“), kaputte Bilder -> klare Meldung
A7 (L-05)  Laufwerk-Schlüsselplätze werden VOR jeder Ableitung geprüft; ein beschädigter Platz hält die anderen nicht auf
B11 (L-06)  kaputte Kopf-Felder -> „Kein Tropfen-Laufwerk“ statt Absturz
B10 (L-01)  neue Laufwerke nie mehr im alten Format 1 (ein Passwort, eine Schicht)
B12 (L-07)  iSCSI: angekündigte Datenlänge eines Nicht-WRITE-Befehls begrenzt
B1 (C-03), B9 (C-16)  Einstellungen: Coderate 1/3 bleibt, Werte neuerer Versionen bleiben, totes Feld weg
B2 (C-04)  Kalender vor 1970 auch unter Windows   B3 (C-07)  Ordner-Namen: nichts überschrieben, Windows-taugliche Namen
B5 (C-08)  „Auto“ verschlüsselt immer den Text   B6 (C-10/C-11)  lange Namen behalten die Endung, unmögliche Zeit kein Absturz
B7 (C-12)  einzelne Ersatzzeichen -> klare Meldung   B8 (C-14)  echte Bild-Grenze
C1 (C-20)  Kommandozeile: Schlüssel aus Datei, Umgebung, stdin oder verdeckter Abfrage; Standardwerte nur mit --unsicher
C2 (C-21)  Updates: festes Repository, Weiterleitung vorher geprüft, Version geprüft, Stück-Download, Tauschen statt Überkopieren
C3 (C-30)  Schlüsselbund: falsche Prüfsumme nur nach Bestätigung, Kalender an ohne Datum abgelehnt, halbe Zeichen klar
           abgelehnt; Abgleich: eine falsche Uhr gewinnt nicht mehr jeden Abgleich (hybride Uhr), Zeiten nur Jahr 1970–9999,
           eine nicht lesbare Datei wird nie als „gelöscht“ weitergegeben und vor dem Wiederherstellen aufgehoben
C4 (C-32)  private Dateien unter Windows wirklich privat (Zugriffsliste statt der dort wirkungslosen Rechte 600),
           Tropfens Ordner 700 bzw. „nur du, SYSTEM, Administratoren“ – nur der eigene Ordner, nie ein fremder
C5 (C-31)  Altformat 2.x: teure Ableitung nur, wenn es überhaupt noch in Frage kommt, und nur bis 4096 Zeichen Master
D2 (C-23)  „Abbrechen“ wirkt mitten in S1, langer Text: Fortschritt ohne Sprung und Hinweis auf den Datei-Weg
D4 (C-26)  S3: über 4 GiB klare Meldung   D5 (C-27)  Verschlüsseln im Speicher ohne Klartext auf der Platte, ML-KEM-Probe einmal
           (D1: test_vorlagen397.py, D3: test_stego397.py)
E2 (C-29)  Sprachdatei: nichts fehlt, nichts leer, für Python und JavaScript dieselbe Datei
Weitere Punkte kommen unten dazu, sobald sie umgesetzt sind.   Aufruf: python3 tests/test_grok397.py"""
import os, shutil, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
try:
    import nacl.bindings  # noqa: F401
except ImportError:
    sys.path.insert(0, os.path.join(HERE, "stubs_nacl"))
TMP = tempfile.mkdtemp(prefix="grok397-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(TMP, "cfg")
from tropfen import resources
from tropfen.core import filecrypt as FC
from tropfen.core.folder import FolderError, encrypt_folder
from tropfen.data.fileio import same_file
fails = 0
T0 = time.time()


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n + f"   [{time.time() - T0:.0f}s]", flush=True)
    fails += not c


def fehler(fn):
    try:
        fn(); return None
    except Exception as e:
        return e


def reste(d):
    return sorted(x for x in os.listdir(d) if x.endswith(".tmp"))


M1, M2, M3 = "Grok-A1 S1 Kx7#", "Grok-A1 S2 Qw9$", "Grok-A1 S3 Zz5%"

# ---------------------------------------------------------------- A1: Datei ändert sich während des Verschlüsselns
d = os.path.join(TMP, "a1"); os.makedirs(d)
alt_chunk, alt_progress = resources.FILE_CHUNK, resources.progress
resources.FILE_CHUNK = 64 << 10                                   # kleine Blöcke: mehrere Fortschritts-Meldungen


def fall(name, aendern):
    src, dst = os.path.join(d, name), os.path.join(d, name + ".trpf")
    with open(src, "wb") as f: f.write(os.urandom(300 << 10))
    schon = [False]

    def prog(frac, text=None, *mehr):
        if not schon[0]:
            schon[0] = True; aendern(src)
        return alt_progress(frac, text, *mehr)
    resources.progress = prog
    try:
        e = fehler(lambda: FC.encrypt_file(src, dst, M1, M2, M3, compress=False))
    finally:
        resources.progress = alt_progress
    return e, dst


def wachsen(p):
    with open(p, "ab") as f: f.write(os.urandom(200 << 10))


def schrumpfen(p):
    with open(p, "r+b") as f: f.truncate(100 << 10)


for name, aendern in (("waechst.bin", wachsen), ("schrumpft.bin", schrumpfen)):
    e, dst = fall(name, aendern)
    ok(isinstance(e, ValueError) and "während des Verschlüsselns geändert" in str(e) and not os.path.exists(dst)
       and not reste(d), f"A1: Datei {name.split('.')[0]} beim Verschlüsseln -> klarer Fehler, keine Ausgabe, keine Temp-Datei"
       f" ({e})")
src = os.path.join(d, "normal.bin"); data = os.urandom(300 << 10)
with open(src, "wb") as f: f.write(data)
FC.encrypt_file(src, src + ".trpf", M1, M2, M3)
os.makedirs(os.path.join(d, "aus"))
r = FC.decrypt_file(src + ".trpf", os.path.join(d, "aus"), M2, M3, master1=M1)
ok(open(r["path"], "rb").read() == data, "A1: unveränderte Datei geht weiter hin und zurück")
resources.FILE_CHUNK = alt_chunk

# ---------------------------------------------------------------- A2: dieselbe Datei
d = os.path.join(TMP, "a2"); os.makedirs(d)
a = os.path.join(d, "Bericht.docx"); open(a, "wb").write(b"original")
os.symlink(a, os.path.join(d, "verknuepfung.docx")); os.link(a, os.path.join(d, "hart.docx"))
open(os.path.join(d, "anders.docx"), "wb").write(b"original")
alt = os.getcwd(); os.chdir(d)
try:
    rel_ok = same_file("Bericht.docx", a) and same_file("./x/../Bericht.docx", a)
finally:
    os.chdir(alt)
ok(same_file(a, os.path.join(d, "verknuepfung.docx")) and same_file(a, os.path.join(d, "hart.docx")) and rel_ok
   and not same_file(a, os.path.join(d, "anders.docx")) and not same_file(a, os.path.join(d, "neu.docx")),
   "A2: dieselbe Datei über Verknüpfung, harten Link und relativen Pfad erkannt; gleiche Inhalte ≠ gleiche Datei")
import subprocess
r = subprocess.run([sys.executable, "-m", "tropfen.cli", "datei-verschluesseln", os.path.join(d, "hart.docx"), "--ziel", a,
                    "--stufe", "3", "--master1", M1, "--master2", M2, "--master3", "Grok-A2 S3"], capture_output=True, text=True,
                   cwd=os.path.join(HERE, ".."), env=dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path)))
ok(r.returncode != 0 and "dieselbe Datei" in (r.stdout + r.stderr) and open(a, "rb").read() == b"original",
   "A2: Kommandozeile lehnt Ziel = Quelle (harter Link) ab, Original unverändert")

# ---------------------------------------------------------------- A3: Umbenennen scheitert -> nichts Halbes, kein Klartext
d = os.path.join(TMP, "a3"); os.makedirs(d)
src = os.path.join(d, "geheim.txt"); open(src, "wb").write(b"KLARTEXT " * 1000)
ziel_ordner = os.path.join(d, "ziel.trpf"); os.makedirs(ziel_ordner); open(os.path.join(ziel_ordner, "x"), "w").write("x")
e = fehler(lambda: FC.encrypt_file(src, ziel_ordner, M1, M2, M3))
ok(e is not None and not reste(d), f"A3: Verschlüsseln auf einen vorhandenen Ordner -> Fehler, keine Temp-Datei ({type(e).__name__})")
FC.encrypt_file(src, src + ".trpf", M1, M2, M3)
aus = os.path.join(d, "aus"); os.makedirs(os.path.join(aus, "geheim.txt"))
open(os.path.join(aus, "geheim.txt", "y"), "w").write("y")
e = fehler(lambda: FC.decrypt_file(src + ".trpf", aus, M2, M3, master1=M1, dst=os.path.join(aus, "geheim.txt")))
ok(e is not None and not reste(aus) and os.listdir(os.path.join(aus, "geheim.txt")) == ["y"],
   f"A3: Entschlüsseln auf einen belegten Platz -> Fehler, KEINE Klartext-Temp-Datei bleibt ({type(e).__name__})")
quelle = os.path.join(d, "Ordner"); os.makedirs(os.path.join(quelle, "unter"))
open(os.path.join(quelle, "unter", "a.txt"), "w").write("geheimer Inhalt")
encrypt_folder(quelle, os.path.join(d, "Ordner.trpf"), M1, M2, M3)
voll = os.path.join(d, "voll"); os.makedirs(voll); open(os.path.join(voll, "z"), "w").write("z")
e = fehler(lambda: FC.decrypt_file(os.path.join(d, "Ordner.trpf"), d, M2, M3, master1=M1, dst=voll))
ok(isinstance(e, FolderError) and "nichts gespeichert" in str(e) and not reste(d) and os.listdir(voll) == ["z"],
   f"A3: Ordner entpacken auf einen belegten Ordner -> klare Meldung, entpackter Klartext wieder entfernt ({e})")

# ---------------------------------------------------------------- A4: Muster-Regeln frieren nie ein (eigene Mustersprache)
from tropfen.data import erweiterungen as E
ext = E.parse({"format": "tropfen-erweiterung", "v": 1, "id": "trimmen", "name": "Trimmen",
               "nach_entschluesseln": [{"suche": "\\s+$", "ersetze": ""}, {"suche": "(a+)+$", "ersetze": "!"}]})
for laenge in (20_000, 199_999):                        # 199 999 + "x" = genau die Höchstlänge 200 000
    angriff = " " * laenge + "x"                       # Text von der Gegenstelle: früher 2,5 s bzw. Minuten mit re
    hw, t0 = [], time.time()
    r = E.after_decrypt([ext], angriff, hw)
    ok(r == angriff and time.time() - t0 < 5, f"A4: Angriffstext mit {laenge} Leerzeichen: {time.time() - t0:.2f} s, kein Einfrieren")
hw, t0 = [], time.time()
r = E.after_decrypt([ext], "a" * 30 + "!", hw)
ok(r == "a" * 30 + "!" and time.time() - t0 < 1, f"A4: Grok-Beispiel (a+)+$ auf 'a'*30+'!' in {time.time() - t0:.3f} s")
ext2 = E.parse({"format": "tropfen-erweiterung", "v": 1, "id": "teuer", "nach_entschluesseln": [{"suche": "[ab]{0,1000}c", "ersetze": ""}]})
hw, t0 = [], time.time()
r = E.after_decrypt([ext2], "ab" * 20000, hw)
ok(r == "ab" * 20000 and len(hw) == 1 and "zu aufwendig" in hw[0] and time.time() - t0 < 15,
   f"A4: zu aufwendig -> Text unverändert + Hinweis nach {time.time() - t0:.1f} s ({hw})")
hw = []
r = E.after_decrypt([ext2], "x" * 200_001, hw)
ok(len(r) == 200_001 and hw and "zu lang" in hw[0], "A4/E3: zu langer Text -> Hinweis statt stillem Überspringen")
hw = []
ok(E.after_decrypt([ext], "Hallo   ", hw) == "Hallo" and not hw, "A4: normale Regel wirkt weiter, kein Hinweis")

# ---------------------------------------------------------------- A5: QWERTZ32 linear, Ausgabe unverändert
from tropfen.core import codec as Q
import random
_ALT_A = Q.QWERTZ32_ALPHABET


def alt_encode(data):                                    # die alte (quadratische) Rechnung als Maßstab
    n = len(data) * 8
    if n == 0: return ""
    nchars = (n + 4) // 5
    v = int.from_bytes(data, "big") << (nchars * 5 - n)
    return "".join(_ALT_A[(v >> (5 * (nchars - 1 - i))) & 31] for i in range(nchars))


def alt_decode(s, strip_foreign=False):
    vals = []
    for ch in s:
        v = Q._MAP32_DEC.get(ch)
        if v is not None: vals.append(v)
        elif ch.isspace() or strip_foreign: continue
        else: raise ValueError(f"Ungültiges QWERTZ32-Zeichen: {ch!r}")
    nbits = 5 * len(vals); nbytes = nbits // 8; rest = nbits - 8 * nbytes
    v = 0
    for x in vals: v = (v << 5) | x
    return (v >> rest).to_bytes(nbytes, "big") if nbytes else b""


rnd = random.Random(397)
gleich = True
for n in list(range(0, 90)) + [255, 256, 1000, 4097]:
    d = bytes(rnd.getrandbits(8) for _ in range(n))
    gleich &= Q.b32_qwertz_encode(d) == alt_encode(d) and Q.b32_qwertz_decode(alt_encode(d)) == d
for n in range(0, 40):                                    # beliebige Längen, auch „krumme“ Reste
    t = "".join(rnd.choice(_ALT_A) for _ in range(n))
    gleich &= Q.b32_qwertz_decode(t) == alt_decode(t)
    t2 = " ".join(t[i:i + 5] for i in range(0, len(t), 5)) + "\n"
    gleich &= Q.b32_qwertz_decode(t2) == alt_decode(t2)
    t3 = "Ä" + t + "?!"
    gleich &= Q.b32_qwertz_decode(t3, strip_foreign=True) == alt_decode(t3, strip_foreign=True)
e1, e2 = fehler(lambda: Q.b32_qwertz_decode("qwe!rt")), fehler(lambda: alt_decode("qwe!rt"))
ok(gleich and str(e1) == str(e2), "A5: QWERTZ32 neu = alt, Byte für Byte (alle Längen 0–89 + große, krumme Reste, "
   "Leerraum, fremde Zeichen, gleiche Fehlermeldung)")
big = os.urandom(1 << 20)
t0 = time.time(); txt = Q.b32_qwertz_encode(big); t1 = time.time(); back = Q.b32_qwertz_decode(txt); t2 = time.time()
ok(back == big and t2 - t0 < 1.0, f"A5: 1 MiB hin {t1 - t0:.3f} s, zurück {t2 - t1:.3f} s (früher 400 KB = 28 s)")

# ---------------------------------------------------------------- A6: PNG – keine Bombe, klare Fehler
import struct, tracemalloc, zlib
from tropfen.core import stego as SG


def chunk(t, b):
    return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xFFFFFFFF)


def png(w, h, ctype, raw, plte=None, ihdr=None):
    kopf = ihdr if ihdr is not None else struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0)
    return (SG.PNG_SIG + chunk(b"IHDR", kopf) + (chunk(b"PLTE", plte) if plte is not None else b"")
            + chunk(b"IDAT", raw) + chunk(b"IEND", b""))


bombe = png(10, 10, 0, zlib.compress(b"\0" * (300 << 20), 9))
tracemalloc.start(); t0 = time.time()
w, h, px = SG.png_read(bombe)
spitze = tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
ok(len(bombe) < 400_000 and (w, h) == (10, 10) and spitze < 20 << 20 and time.time() - t0 < 2,
   f"A6: PNG-Bombe ({len(bombe) // 1024} KB, ganz entpackt 300 MiB) gelesen mit {spitze >> 20} MiB Spitze in {time.time() - t0:.2f} s")
F6 = {"Palette zu klein (Farbe 5 von 2)": png(2, 1, 3, zlib.compress(b"\0\x00\x05"), plte=b"\0" * 6),
      "Palette fehlt": png(2, 1, 3, zlib.compress(b"\0\x00\x01")),
      "Kopf nur 8 Byte": png(2, 1, 0, zlib.compress(b"\0\x00\x00"), ihdr=b"\0\0\0\x02\0\0\0\x01"),
      "Bilddaten kaputt": png(2, 1, 0, b"\x78\x9c\xff\xff\xff"),
      "zu wenig Bilddaten": png(4, 4, 0, zlib.compress(b"\0\x01")),
      "Breite 0": png(0, 5, 0, zlib.compress(b"\0" * 5)),
      "abgeschnitten": png(4, 4, 0, zlib.compress(b"\0" * 20))[:40]}
for was, daten in F6.items():
    e = fehler(lambda: SG.png_read(daten))
    ok(type(e) is SG.StegoError, f"A6: {was} -> klare Meldung ({e})")
gut = png(3, 2, 2, zlib.compress(b"\0" + bytes(range(9)) + b"\0" + bytes(range(9, 18))))
w, h, px = SG.png_read(gut)
ok((w, h) == (3, 2) and bytes(px[:8]) == bytes((0, 1, 2, 255, 3, 4, 5, 255)), "A6: gültiges PNG wird weiter richtig gelesen")

# ---------------------------------------------------------------- A7 + B11: Laufwerk-Kopf vom Datenträger prüfen
import copy, json as _json
from tropfen.core.keys import parse_extra
from tropfen.laufwerk import kopf as K, traeger as TR, volume as V
KDF = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}
BUND = {"s1_master": "Sonne-S1-7781", "s2_master": "Mond-S2-1903", "s3_master": "Stern-S3-4402", "extra": parse_extra("Komet-Z-55")}
t = TR.SpeicherTraeger(48 << 20)
lw, wh = V.Laufwerk.anlegen(t, "Grok-A7", [("bund", BUND, "Anna")], kdf=KDF)
lw.schreiben(100, (b"Daten" * 103)[:512])
echt = V.Laufwerk(t).kopf


def mit_kopf(aendern, nur_a=False):
    """Kopie des Trägers, deren Kopf (beide Kopien, oder nur Kopie A) verändert ist – SHA-256 stimmt, die HMAC nicht."""
    t2 = TR.SpeicherTraeger(t.size)
    t2.write(0, t.read(0, t.size))
    k = copy.deepcopy(echt)
    aendern(k)
    raw = K.canon(k)
    import hashlib as _h
    blob = (K.MAGIC + struct.pack("<HHI", int(k.get("v", 2)) if isinstance(k.get("v"), int) else 2, 0, len(raw))
            + _h.sha256(raw).digest())
    blob = (blob + b"\0" * (64 - len(blob)) + raw).ljust(K.HDR, b"\0")
    lay = K.aufteilung(t.size, t.bs)
    t2.write(lay["meta_start"] * t.bs, blob)
    if not nur_a: t2.write(t2.size - K.HDR, blob)
    return t2


def bund_platz(k):
    return next(x for x in k["slots"] if x["art"] == "bund")


boese = {"Argon2id t=40, 256 MiB": lambda k: bund_platz(k).update(kdf={"a2": [40, 262144, 4], "sc": [1024, 8, 1]}),
         "scrypt-Werte fehlen": lambda k: bund_platz(k).update(kdf={"a2": [1, 8192, 1]}),
         "Salz kein Base64": lambda k: bund_platz(k).update(salz="!!kein base64!!"),
         "scrypt N = 2^22": lambda k: bund_platz(k).update(kdf={"a2": [1, 8192, 1], "sc": [1 << 22, 8, 1]}),
         "Nonce 8 statt 12 Byte": lambda k: bund_platz(k).update(nonce=K.b64(b"\0" * 8)),
         "Schlüssel zu kurz": lambda k: bund_platz(k).update(ct=K.b64(b"\0" * 40)),
         "Kennung kein Hex": lambda k: bund_platz(k).update(id="zzzzzzzz"),
         "Argon2id p=0": lambda k: bund_platz(k).update(kdf={"a2": [1, 8192, 0], "sc": [1024, 8, 1]})}
for was, aendern in boese.items():
    t2 = mit_kopf(aendern)
    t0 = time.time()
    e = fehler(lambda: V.Laufwerk(t2).entsperren(BUND))
    dt = time.time() - t0
    ok(isinstance(e, K.KopfFehler) and "beschädigt" in str(e) and dt < 1.0,
       f"A7: {was} -> sofort klare Meldung ohne Ableitung ({dt * 1000:.0f} ms): {str(e)[:90]}")
# ein beschädigter Platz hält die anderen nicht auf: nur Kopie A beschädigt -> der heile gleiche Platz in Kopie B öffnet
t2 = mit_kopf(lambda k: bund_platz(k).update(kdf={"a2": [40, 262144, 4], "sc": [1024, 8, 1]}), nur_a=True)
lw2 = V.Laufwerk(t2)
t0 = time.time(); e = fehler(lambda: lw2.entsperren(BUND))
ok(e is None and lw2.offen and lw2.lesen(100, 1)[:5] == b"Daten" and time.time() - t0 < 30,
   f"A7: Kopie A beschädigt, Kopie B heil -> beschädigter Platz übersprungen, Schlüsselbund öffnet über Kopie B, Daten lesbar ({e})")
# ganzer Kopf verändert: der Wiederherstellungsschlüssel öffnet zwar den Hauptschlüssel, aber die HMAC des Kopfes
# entlarvt die Änderung – so muss es sein (kein veränderter Kopf wird übernommen)
t2 = mit_kopf(lambda k: bund_platz(k).update(kdf={"a2": [40, 262144, 4], "sc": [1024, 8, 1]}))
e = fehler(lambda: V.Laufwerk(t2).entsperren(wh))
ok(isinstance(e, K.KopfFehler) and "nicht echt" in str(e), f"A7: veränderter Kopf (beide Kopien) wird nach dem Öffnen als nicht echt erkannt ({e})")
ok(V.Laufwerk(t).entsperren(BUND), "A7: unverändertes Laufwerk geht mit dem Schlüsselbund auf")
# B11: kaputte Kopf-Felder -> „Kein Tropfen-Laufwerk“ statt Absturz
for was, aendern in {"uuid xyz": lambda k: k.update(uuid="xyz"), "slots ist Text": lambda k: k.update(slots="x"),
                     "zustand unbekannt": lambda k: k.update(zustand="kaputt"), "bs Text": lambda k: k.update(bs="512"),
                     "Platz ohne art": lambda k: k["slots"][0].pop("art"), "seq negativ": lambda k: k.update(seq=-1)}.items():
    t2 = mit_kopf(aendern)
    e = fehler(lambda: V.Laufwerk(t2))
    ok(isinstance(e, K.KopfFehler) and "Kein Tropfen-Laufwerk" in str(e) and V.Laufwerk.erkennen(t2) is None,
       f"B11: Kopf mit {was} -> „Kein Tropfen-Laufwerk“, kein Absturz")

# ---------------------------------------------------------------- B10: Format 1 (ein Passwort) nicht mehr neu anlegen
e = fehler(lambda: V.Laufwerk.anlegen(TR.SpeicherTraeger(48 << 20), "Alt", [("passwort", "geheim-123", "P")], kdf=KDF, fmt=1))
ok(isinstance(e, K.KopfFehler) and "S1 → S2 → S3" in str(e), f"B10: neues Laufwerk mit nur einem Passwort wird abgelehnt ({e})")
from tropfen.laufwerk import dienst as D
plaetze, fmt = D.Verwaltung._schutz("nur-ein-Passwort")
e = fehler(lambda: V.Laufwerk.anlegen(TR.SpeicherTraeger(48 << 20), "X", plaetze, kdf=KDF, fmt=fmt))
ok(fmt == 1 and isinstance(e, K.KopfFehler), "B10: auch über die Verwaltung (Passwort-Text) entsteht kein Format-1-Laufwerk")

# ---------------------------------------------------------------- B12: iSCSI – angekündigte Länge begrenzen
import socket, concurrent.futures as _cf
from tropfen.laufwerk import iscsi as I
if not lw.offen: lw.entsperren(BUND)
z = I.Ziel(lw, "iqn.2026-12.de.tropfen:grok", "tropfen", I.zufalls_geheimnis(), lw.kopf["uuid"])
a_sock, b_sock = socket.socketpair()
vb = I._Verbindung(z, a_sock); vb.full = True; vb.pool = _cf.ThreadPoolExecutor(1)
bhs = bytearray(48); bhs[0] = 0x01; bhs[1] = 0x80 | 0x20                     # SCSI-Befehl, Final + Write
bhs[16:20] = b"\x00\x00\x00\x07"; struct.pack_into(">I", bhs, 20, 0xFFFFFFFF)   # ITT 7, ExpectedDataTransferLength 4 GiB
bhs[32] = 0x15                                                                # MODE SELECT(6) – kein WRITE
t0 = time.time(); tracemalloc.start()
e = fehler(lambda: vb._scsi(bytes(bhs), b""))
spitze = tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
b_sock.settimeout(5); antwort = b_sock.recv(48)
ok(e is None and antwort[0] == 0x21 and antwort[3] == 0x02 and antwort[16:20] == b"\x00\x00\x00\x07" and spitze < 16 << 20,
   f"B12: MODE SELECT mit 4 GiB angekündigt -> CHECK CONDITION, {spitze >> 20} MiB Speicher (vorher 4 GiB reserviert)")
vb.pool.shutdown(); a_sock.close(); b_sock.close()

# ---------------------------------------------------------------- B1 + B9: Einstellungen
from tropfen.data import config as CFG
from tropfen.audio.ofdm import OFDM_RATES
cp = os.path.join(TMP, "cfg", "einst.json")
CFG.save_config({"ofdm_ri": 4, "wav_cr": 4, "sr": 48000}, cp)
c = CFG.load_config(cp)
ok(c.get("ofdm_ri") == 4 and c.get("wav_cr") == 4 and CFG.CODERATEN == len(OFDM_RATES),
   f"B1: robusteste Coderate 1/3 (Index 4) wird gespeichert und gelesen; Schema = {len(OFDM_RATES)} Coderaten wie im Modem")
import json as _js
roh = {"version": CFG.CONFIG_VERSION, "werte": {"sr": 44100, "zukunft_wert": {"a": [1, 2]}, "master9": "GEHEIM",
                                                  "zukunft_passwort": "GEHEIM2", "master1": "GEHEIM3"}}
open(cp, "w", encoding="utf-8").write(_js.dumps(roh))
CFG.save_config({"sr": 48000}, cp)
w = _js.load(open(cp, encoding="utf-8"))["werte"]
ok(w.get("zukunft_wert") == {"a": [1, 2]} and w.get("sr") == 48000 and "GEHEIM" not in open(cp, encoding="utf-8").read(),
   f"B9: Einstellungen einer neueren Version bleiben beim Speichern erhalten, Geheimnis-artige Namen nie ({sorted(w)})")
ok("file_stage" not in CFG.SCHEMA, "B9: totes Feld „file_stage“ (folgt „Bis Stufe“) aus dem Schema entfernt")

# ---------------------------------------------------------------- B2: Kalender vor 1970 (Windows)
import datetime as _dt
from tropfen.core import s1 as S1M
from tropfen.legacy import legacy2x as L2


class _WinDatetime(_dt.datetime):                         # wie Windows: fromtimestamp mit negativer Zahl -> OSError
    @classmethod
    def fromtimestamp(cls, t, tz=None):
        if t < 0: raise OSError(22, "Invalid argument")
        return super().fromtimestamp(t, tz)


class _WinModul:
    datetime, date, timezone, timedelta = _WinDatetime, _dt.date, _dt.timezone, _dt.timedelta


alt_mod, alt_l2 = S1M.datetime, L2.datetime
S1M.datetime = L2.datetime = _WinModul
try:
    tage = {txt: S1M.cal_day(True, S1M.parse_human_date(txt)) for txt in ("31.12.1969", "01.01.1900", "01.01.1970", "22.12.2026", "1969-12-31 23:59")}
    doy = L2.alt_cal_doy(True, S1M.parse_human_date("31.12.1969"))
finally:
    S1M.datetime, L2.datetime = alt_mod, alt_l2
erw = {"31.12.1969": _dt.date(1969, 12, 31).toordinal(), "01.01.1900": _dt.date(1900, 1, 1).toordinal(),
       "01.01.1970": 719163, "22.12.2026": _dt.date(2026, 12, 22).toordinal(), "1969-12-31 23:59": _dt.date(1969, 12, 31).toordinal()}
ok(tage == erw and doy == 365, f"B2: Kalender-Tage vor 1970 auch „unter Windows“ (fromtimestamp verboten) richtig: {tage}")
e = fehler(lambda: S1M.cal_day(True, -10 ** 13))
ok(isinstance(e, ValueError) and "Jahr 1 bis 9999" in str(e), f"B2: Datum außerhalb 1–9999 -> klare Meldung ({e})")

# ---------------------------------------------------------------- B3: Ordner-Namen beim Entpacken
from tropfen.core import folder as FO
ok([FO._name_fuer_hier(x, win=True) for x in ("NUL", "a:b", "x.", "con.txt", "COM1", "LPT9.log", "...", "ok?.txt", "Ä ö")]
   == ["_NUL", "a_b", "x", "_con.txt", "_COM1", "_LPT9.log", "_", "ok_.txt", "Ä ö"]
   and [FO._name_fuer_hier(x, win=False) for x in ("NUL", "a:b", "x.")] == ["NUL", "a:b", "x."],
   "B3: Namen für Windows angepasst (Gerätenamen, : ? usw., Punkt am Ende), unter Linux unverändert")
if os.name == "nt":
    print("(einen Ordner „a:b“ gibt es unter Windows nicht – dieser Teil läuft unter Linux)")
else:
    d = os.path.join(TMP, "b3"); quelle = os.path.join(d, "Projekt")
    os.makedirs(os.path.join(quelle, "a:b")); os.makedirs(os.path.join(quelle, "Daten"))
    for rel, inhalt in (("File.txt", b"erste"), ("file.txt", b"zweite"), ("a:b/x.txt", b"im Doppelpunkt-Ordner"),
                        ("Daten/NUL", b"kein Geraet"), ("Daten/ende.", b"Punkt am Ende")):
        open(os.path.join(quelle, rel), "wb").write(inhalt)
    FO.encrypt_folder(quelle, os.path.join(d, "Projekt.trpf"), M1, M2, M3)
    aus = os.path.join(d, "aus"); os.makedirs(aus)
    r = FC.decrypt_file(os.path.join(d, "Projekt.trpf"), aus, M2, M3, master1=M1)
    inh = {os.path.relpath(os.path.join(dp, f), r["path"]): open(os.path.join(dp, f), "rb").read()
           for dp, _, fs in os.walk(r["path"]) for f in fs}
    ok(inh == {"File.txt": b"erste", "file.txt": b"zweite", "a:b/x.txt": b"im Doppelpunkt-Ordner", "Daten/NUL": b"kein Geraet",
               "Daten/ende.": b"Punkt am Ende"}, f"B3: Linux-Ordner mit „a:b“ wird wieder genau so entpackt (vorher abgelehnt): {sorted(inh)}")
    # Windows/macOS nachgestellt: Groß/klein egal (lexists ohne Unterschied) + Windows-Namen
    alt_lex, alt_win = FO.os.path.lexists, FO._WIN


    def lex_ohne_gross_klein(p):
        ordner, name = os.path.split(p)
        try: return any(x.lower() == name.lower() for x in os.listdir(ordner))
        except OSError: return False


    FO.os.path.lexists, FO._WIN = lex_ohne_gross_klein, True
    try:
        aus2 = os.path.join(d, "aus2"); os.makedirs(aus2)
        r = FC.decrypt_file(os.path.join(d, "Projekt.trpf"), aus2, M2, M3, master1=M1)
    finally:
        FO.os.path.lexists, FO._WIN = alt_lex, alt_win
    inh = {os.path.relpath(os.path.join(dp, f), r["path"]): open(os.path.join(dp, f), "rb").read()
           for dp, _, fs in os.walk(r["path"]) for f in fs}
    ok(len(inh) == 5 and sorted(inh.values()) == sorted([b"erste", b"zweite", b"im Doppelpunkt-Ordner", b"kein Geraet", b"Punkt am Ende"])
       and "a_b/x.txt" in inh and "Daten/_NUL" in inh and "Daten/ende" in inh and len(r.get("umbenannt", [])) >= 3,
       f"B3: wie unter Windows: nichts überschrieben („ (2)“), a:b -> a_b, NUL -> _NUL, „ende.“ -> „ende“ ({sorted(inh)})")

# ---------------------------------------------------------------- B5: „Auto“ verschlüsselt immer den Text
from tropfen.app.jobs import resolve_plaintext
t, note = resolve_plaintext("01000001", "auto")
ok(t == "01000001" and "als Text verschlüsselt" in note and resolve_plaintext("01000001", "bin")[0] == "A",
   "B5: „01000001“ mit Auto bleibt Text (Hinweis), Bits nur mit „Binär“")

# ---------------------------------------------------------------- B6: lange Namen, unmögliche Zeit
d = os.path.join(TMP, "b6"); os.makedirs(os.path.join(d, "aus"))
for name in ("x" * 240 + ".pdf", "文" * 80 + ".pdf"):
    src = os.path.join(d, name); open(src, "wb").write(b"%PDF-1.4 test")
    FC.encrypt_file(src, os.path.join(d, "lang.trpf"), M1, M2, M3)
    r = FC.decrypt_file(os.path.join(d, "lang.trpf"), os.path.join(d, "aus"), M2, M3, master1=M1)
    neu = os.path.basename(r["path"])
    ok(neu.endswith(".pdf") and len(neu.encode()) <= 200 and open(r["path"], "rb").read() == b"%PDF-1.4 test",
       f"B6: langer Name ({len(name.encode())} Bytes) -> {len(neu.encode())} Bytes, Endung .pdf bleibt")


class _Quelle:
    def __init__(self, data):
        self.data, self.size, self.name, self.mtime, self.pos = data, len(data), "zeit.bin", 2 ** 70, 0

    def read(self, n):
        b = self.data[self.pos:self.pos + n]; self.pos += len(b); return b


FC.encrypt_file(None, os.path.join(d, "zeit.trpf"), M1, M2, M3, source=_Quelle(b"Zeitreise"))
e = fehler(lambda: FC.decrypt_file(os.path.join(d, "zeit.trpf"), os.path.join(d, "aus"), M2, M3, master1=M1))
ok(e is None and open(os.path.join(d, "aus", "zeit.bin"), "rb").read() == b"Zeitreise",
   f"B6: Zeitstempel 2^70 -> Datei gespeichert, kein OverflowError ({e})")

# ---------------------------------------------------------------- B7: einzelne Ersatzzeichen
from tropfen.core.primitives import nfkc
from tropfen.app.jobs import encode_job
e = fehler(lambda: nfkc("ab\ud800"))
MELDUNG = ("Master/Schlüssel: ungültiges Zeichen an Stelle 3 (ein einzelnes Ersatzzeichen U+D800, z. B. aus einer kaputten "
           "Zwischenablage) – bitte neu tippen oder neu einfügen.")
ok(type(e) is ValueError and str(e) == MELDUNG and nfkc("Grüße 😀") == "Grüße 😀".encode(),
   "B7: Master mit Ersatzzeichen -> klare Meldung (gleich wie JavaScript); gültige Texte unverändert")
p = dict(raw="Hallo \udc00 Welt", in_fmt="text", until=1, master1="m1", master2="m2", master3="m3", extra3=None,
         cal_active=False, cal_ts=None, inv=False, rev=False, out_fmt="text")
e = fehler(lambda: encode_job(p))
ok(type(e) is ValueError and "Eingabe: ungültiges Zeichen an Stelle 7" in str(e), f"B7: Text mit Ersatzzeichen -> klare Meldung ({e})")

# ---------------------------------------------------------------- B8: Bild-Grenze
e = fehler(lambda: SG.embed(None, b"\0" * (SG.MAX_DATEN + 1)))
ok(isinstance(e, SG.StegoError) and "Zu groß zum Verstecken" in str(e) and SG.MAX_DATEN == SG.capacity(40_000_000, 1),
   f"B8: mehr als ein Bild fasst ({SG.MAX_DATEN} Byte) -> sofort klare Meldung ({str(e)[:60]}…)")

# ---------------------------------------------------------------- C1: Schlüssel auf der Kommandozeile
def cli(*args, stdin=None, env=None):
    e = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    for k in ("TROPFEN_MASTER1", "TROPFEN_MASTER2", "TROPFEN_MASTER3", "TROPFEN_ZUSATZ"): e.pop(k, None)
    e.update(env or {})
    r = subprocess.run([sys.executable, "-m", "tropfen.cli", *args], capture_output=True, text=True, input=stdin,
                       cwd=os.path.join(HERE, ".."), env=e, timeout=300)
    return r.returncode, r.stdout, r.stderr


rc, out, err = cli("verschluesseln", "--stufe", "2", "--text", "Hallo")
ok(rc == 1 and "Schlüssel fehlen" in err and "--unsicher" in err, f"C1: ohne Schlüssel bricht die Kommandozeile ab ({err.strip()[:70]}…)")
rc, out, err = cli("verschluesseln", "--stufe", "2", "--text", "Hallo", "--unsicher")
ok(rc == 0 and out.strip() and "Standardwerte" in err, "C1: öffentliche Standard-Schlüssel nur mit --unsicher (mit Warnung)")
UMG = {"TROPFEN_MASTER1": "Umgebung-S1 #1", "TROPFEN_MASTER2": "Umgebung-S2 #2", "TROPFEN_MASTER3": "Umgebung-S3 #3",
       "TROPFEN_ZUSATZ": "Umgebung-Z"}
rc, code, err = cli("verschluesseln", "--stufe", "2", "--text", "über Umgebungsvariablen", env=UMG)
ok(rc == 1 and "leicht zu erraten" in err and not code, "C1: leicht zu erratende Schlüssel nur mit --unsicher")
rc, code, err = cli("verschluesseln", "--stufe", "2", "--text", "über Umgebungsvariablen", "--unsicher", env=UMG)
rc2, out2, err2 = cli("entschluesseln", "--text", code.strip(), env=UMG)
ok(rc == 0 and rc2 == 0 and out2.strip() == "über Umgebungsvariablen", "C1: Schlüssel aus Umgebungsvariablen (nicht in der Prozessliste)")
rc, code, err = cli("verschluesseln", "--stufe", "2", "--master-stdin", "--unsicher",
                    stdin="Umgebung-S1 #1\nUmgebung-S2 #2\nUmgebung-S3 #3\nUmgebung-Z\nText aus stdin\nzweite Zeile")
rc2, out2, err2 = cli("entschluesseln", "--text", code.strip(), env=UMG)
ok(rc == 0 and rc2 == 0 and out2 == "Text aus stdin\nzweite Zeile\n", "C1: --master-stdin: erste 4 Zeilen Schlüssel, Rest ist der Text")
rc, out, err = cli("verschluesseln", "--stufe", "2", "--master-stdin", stdin="nur eine Zeile")
ok(rc == 1 and "--master-stdin" in err, "C1: --master-stdin mit zu wenig Zeilen -> klare Meldung")

# ---------------------------------------------------------------- C2: Updates
import io, urllib.request
from tropfen.data import update as UP
ok(UP.ALLOWED.match("https://github.com/chaosmax4-hash/tropfen/releases/download/v4/Tropfen-4.0-android.apk")
   and UP.ALLOWED.match(UP.API) and not UP.ALLOWED.match("https://github.com/boese/tropfen/releases/download/v4/x.apk")
   and not UP.ALLOWED.match("https://api.github.com/repos/boese/tropfen/releases/latest")
   and not UP.ALLOWED.match("https://objects.githubusercontent.com/x"),
   "C2: nur dieses Repository als Quelle (Besitzer/Name fest, nicht nur github.com)")
req = urllib.request.Request("https://github.com/chaosmax4-hash/tropfen/releases/download/v4/x")
e = fehler(lambda: UP._Weiterleitung().redirect_request(req, None, 302, "Found", {}, "https://boese.example/x.msi"))
e2 = fehler(lambda: UP._Weiterleitung().redirect_request(req, None, 302, "Found", {}, "https://objects.githubusercontent.com/abc"))
ok(isinstance(e, ValueError) and e2 is None, "C2: Weiterleitung wird VOR dem Folgen geprüft (fremd abgelehnt, GitHub-Download-Server erlaubt)")
WEB2 = {}
def get2(url, limit=0, timeout=0):
    if not UP.ALLOWED.match(url): raise ValueError("Adresse")
    return WEB2[url]
for tag in ("v9.9.9-boese", "v../../x", "v9", "v9.9.9.9.9"):
    WEB2[UP.API] = _js.dumps({"tag_name": tag, "assets": []}).encode()
    ok(UP.check({}, force=True, get=get2, k="msi") is None, f"C2: Versionsnummer „{tag}“ wird nicht angenommen")
st = {}
e = fehler(lambda: UP.check(st, force=True, get=lambda *a, **k: (_ for _ in ()).throw(OSError("kein Netz")), k="msi"))
ok(isinstance(e, OSError) and "geprueft" not in st, "C2: „geprüft“ erst nach einer gelungenen Abfrage (sonst 6 h kein neuer Versuch)")


class _Antwort(io.BytesIO):
    def geturl(self): return "https://objects.githubusercontent.com/x"


alt_oeffnen = UP._oeffnen
UP._oeffnen = lambda url, timeout: _Antwort(b"P" * (3 << 20))
try:
    zp = os.path.join(TMP, "paket.bin")
    sha = UP._laden_in_datei("https://github.com/chaosmax4-hash/tropfen/releases/download/v4/x", zp)
    e = fehler(lambda: UP._laden_in_datei("https://github.com/chaosmax4-hash/tropfen/releases/download/v4/x", zp + "2", limit=1 << 20))
finally:
    UP._oeffnen = alt_oeffnen
import hashlib as _hl
ok(sha == _hl.sha256(b"P" * (3 << 20)).hexdigest() and os.path.getsize(zp) == 3 << 20 and isinstance(e, ValueError),
   "C2: Paket in Stücken direkt in die Datei (Prüfsumme dabei gerechnet), Größengrenze greift")
ad = os.path.join(TMP, "apk"); os.makedirs(ad)
for n in ("Tropfen-9.9.0-android.apk", "Tropfen-9.10.0-android.apk", "Tropfen-3.9.0-android.apk"): open(os.path.join(ad, n), "wb").write(b"x")
ok(UP.apk_pending(ad) == os.path.join(ad, "Tropfen-9.10.0-android.apk") and sorted(os.listdir(ad)) == ["Tropfen-9.10.0-android.apk"],
   "C2: Android: höchste neue Version gewinnt (9.10 > 9.9, als Zahlen), alte APKs aufgeräumt")
# Einspielen der Python-Fassung: Abbruch mitten im Tauschen -> alter Stand ganz erhalten
prog, neu = os.path.join(TMP, "prog"), os.path.join(TMP, "neu")
for o, inhalt in ((prog, "alt"), (neu, "neu")):
    os.makedirs(os.path.join(o, "tropfen")); open(os.path.join(o, "Tropfen.pyw"), "w").write(inhalt)
    open(os.path.join(o, "tropfen", "version.py"), "w").write(inhalt)
open(os.path.join(prog, "tropfen", "entfernt.py"), "w").write("alt"); open(os.path.join(prog, "meins.txt"), "w").write("bleibt")
alt_replace, n_aufrufe = UP.os.replace, [0]
def kaputt(a_, b_):
    n_aufrufe[0] += 1
    if n_aufrufe[0] == 3: raise OSError("Datei gesperrt")
    return alt_replace(a_, b_)
UP.os.replace = kaputt
try:
    e = fehler(lambda: UP._tauschen(neu, prog, ("tropfen", "Tropfen.pyw")))
finally:
    UP.os.replace = alt_replace
reste = [x for x in os.listdir(prog) if ".neu-" in x or ".alt-" in x]
ok(isinstance(e, OSError) and open(os.path.join(prog, "Tropfen.pyw")).read() == "alt" and open(os.path.join(prog, "tropfen", "version.py")).read() == "alt"
   and not reste, f"C2: Abbruch beim Tauschen -> alter Stand vollständig zurück, nichts liegt halb herum ({reste})")
UP._tauschen(neu, prog, ("tropfen", "Tropfen.pyw"))
ok(open(os.path.join(prog, "Tropfen.pyw")).read() == "neu" and not os.path.exists(os.path.join(prog, "tropfen", "entfernt.py"))
   and open(os.path.join(prog, "meins.txt")).read() == "bleibt" and not [x for x in os.listdir(prog) if ".neu-" in x or ".alt-" in x],
   "C2: Tauschen: neue Fassung ganz, alte entfernte Dateien weg, eigene Dateien bleiben")
alt_tmp = tempfile.mkdtemp(prefix="tropfen-update-"); jung = tempfile.mkdtemp(prefix="tropfen-update-")
os.utime(alt_tmp, (time.time() - 3 * 86400, time.time() - 3 * 86400))
UP.aufraeumen()
ok(not os.path.exists(alt_tmp) and os.path.exists(jung), "C2: alte Update-Ordner im Temp werden aufgeräumt, frische bleiben")
shutil.rmtree(jung, ignore_errors=True)

# ---------------------------------------------------------------- C3: Schlüsselbund-Prüfsumme, Kalender, Sync-Uhr
from tropfen.data import bundle as BU, kontakte as KO, sync as SY, autobund as AB
e = fehler(lambda: BU.bundle_make("S1-c3", "S2-c3", "S3-c3", "", cal_active=True, cal_date="  "))
ok(isinstance(e, ValueError) and "ohne Datum" in str(e), "C3: Kalender an, aber ohne Datum -> wird gar nicht erst gespeichert")
b3 = BU.bundle_make("S1-c3", "S2-c3", "S3-c3", "", cal_active=False, cal_date="")
roh = _js.loads(BU.bundle_to_json(b3)); roh["kalender"] = {"aktiv": True, "datum": " "}; roh["pruefsumme"] = BU._bundle_checksum(roh)
e = fehler(lambda: BU.bundle_parse(roh))
ok(isinstance(e, ValueError) and "ohne Datum" in str(e), "C3: … und beim Laden abgelehnt (auch mit passender Prüfsumme)")
roh = _js.loads(BU.bundle_to_json(b3)); roh["s2_master"] = "S2-verändert"
_d, w = BU.bundle_parse(roh)
ok(w and "Prüfsumme" in w and "Prüfwert" in w, "C3: verändertes Geheimnis -> Prüfsumme UND Prüfwert gemeldet")
e = fehler(lambda: BU.bundle_from_json_text(BU.bundle_to_json(b3).replace('"S1-c3"', '"S1\\ud800c3"')))
ok(isinstance(e, ValueError) and "U+D800" in str(e) and "beschädigt" in str(e),
   f"C3: halbes Zeichen (\\ud800) im Schlüsselbund -> klare Meldung statt Absturz ({str(e)[:60]}…)")
e = fehler(lambda: BU.bundle_from_json_text(BU.bundle_to_json(b3).replace('"S1-c3"', '"S1\\ud83d\\ude00c3"')))
ok(e is None, "C3: ein ganzes Zeichen aus zwei Hälften (Emoji als \\ud83d\\ude00) bleibt erlaubt")
e = fehler(lambda: BU.bundle_from_json_text("[" * 200000))
ok(isinstance(e, ValueError) and "verschachtelt" in str(e), "C3: tausendfach verschachtelt -> klare Meldung statt RecursionError")
# Kommandozeile: verändert = Fehler, nur mit --unsicher
bp = os.path.join(TMP, "c3_bund.json")
open(bp, "w", encoding="utf-8").write(_js.dumps(roh, ensure_ascii=False))
rc, out, err = cli("verschluesseln", "--stufe", "2", "--text", "Hallo", "--bund", bp)
ok(rc == 1 and "Prüfsumme" in err and "--unsicher" in err, "C3: Kommandozeile: veränderter Schlüsselbund -> Abbruch mit Hinweis")
rc, out, err = cli("verschluesseln", "--stufe", "2", "--text", "Hallo", "--bund", bp, "--unsicher")
ok(rc == 0 and out.strip() and "Achtung: Schlüsselbund" in err, "C3: … mit --unsicher trotzdem (mit Warnung)")
# automatischer Schlüsselbund: Warnung kommt mit
ad = os.path.join(TMP, "c3_auto")
AB.auto_save("A1-c3", "A2-c3", "A3-c3", "", "Test", ad)
ap = AB.auto_path(ad); t = open(ap, encoding="utf-8").read().replace("A2-c3", "A2-xx")
open(ap, "w", encoding="utf-8").write(t)
a3 = AB.auto_load(ad)
ok(len(a3) == 3 and a3[2] and "Prüfsumme" in a3[2], "C3: automatischer Schlüsselbund: Warnung wird mitgeliefert (Laufwerk-Dialog fragt)")

# Sync: Zeiten
ok(SY.check_state({"items": {"x": {"k": "bund", "name": "X", "t": True, "dev": "d", "del": True}}})["items"] == {}
   and SY.check_state({"items": {"x": {"k": "bund", "name": "X", "t": SY.T_MAX + 1, "dev": "d", "del": True}}})["items"] == {}
   and SY.check_state({"items": {"x": {"k": "bund", "name": "X", "t": -1, "dev": "d", "del": True}}})["items"] == {}
   and "x" in SY.check_state({"items": {"x": {"k": "bund", "name": "X", "t": SY.T_MAX, "dev": "d", "del": True}}})["items"],
   "C3: Abgleich: Zeit muss eine ganze Zahl von 1970 bis 9999 sein (true/false wie in JS abgelehnt)")
JETZT, ZUKUNFT = 1_790_000_000_000, 4_102_444_800_000                     # 2026 bzw. 2100
fa, fb = os.path.join(TMP, "sync_a"), os.path.join(TMP, "sync_b")
dev_a, dev_b = SY.load_device(fa), SY.load_device(fb)
KO.save("Xaver", "X1", "X2-b", "X3", "", folder=fb)                     # Gerät B: Uhr steht auf 2100
st_b = SY.local_state(dev_b, fb, now=ZUKUNFT); SY.apply_state(st_b, dev_b, fb)
m = SY.merge(SY.local_state(dev_a, fa, now=JETZT), st_b); SY.apply_state(m, dev_a, fa)
ok(KO.load("Xaver", fa)[0]["s2_master"] == "X2-b", "C3: Gerät A übernimmt Bs Schlüsselbund (B mit Uhr im Jahr 2100)")
KO.save("Xaver", "X1", "X2-a", "X3", "", folder=fa)                     # A ändert ihn DANACH (richtige Uhr)
st_a = SY.local_state(dev_a, fa, now=JETZT + 60_000)
iid = SY.item_id("Xaver")
ok(st_a["items"][iid]["t"] == ZUKUNFT + 1, f"C3: As Änderung bekommt „zuletzt gesehene Zeit + 1“ statt der eigenen Uhr ({st_a['items'][iid]['t']})")
m = SY.merge(st_a, SY.local_state(dev_b, fb, now=ZUKUNFT + 5)); SY.apply_state(m, dev_a, fa); SY.apply_state(m, dev_b, fb)
ok(KO.load("Xaver", fa)[0]["s2_master"] == "X2-a" and KO.load("Xaver", fb)[0]["s2_master"] == "X2-a",
   "C3: … und gewinnt auf beiden Geräten (vorher gewann B mit der falschen Uhr jeden Abgleich)")
KO.save("Xaver", "X1", "X2-b2", "X3", "", folder=fb)                    # B ändert wieder – nach dem Lesen von As Fassung
m = SY.merge(SY.local_state(dev_b, fb, now=ZUKUNFT + 9), SY.local_state(dev_a, fa, now=JETZT + 120_000))
ok(m["items"][iid]["bund"]["s2_master"] == "X2-b2", "C3: eine spätere Änderung von B gewinnt natürlich auch (Reihenfolge stimmt)")
# Uhr geht NACH: eigene neue Änderung verliert nicht mehr
dev_c, fc = SY.load_device(os.path.join(TMP, "sync_c")), os.path.join(TMP, "sync_c")
SY.apply_state(m, dev_c, fc)
KO.save("Xaver", "X1", "X2-c", "X3", "", folder=fc)
m2 = SY.merge(SY.local_state(dev_c, fc, now=1_000), m)                    # Uhr von C: 1970
ok(m2["items"][iid]["bund"]["s2_master"] == "X2-c", "C3: Gerät mit Uhr im Jahr 1970: seine neue Änderung gewinnt trotzdem")
# nicht lesbare Datei: nie „gelöscht“ melden, beim Wiederherstellen aufheben
KO.save("Cara", "C1", "C2", "C3", "", folder=fa)
s1 = SY.local_state(dev_a, fa, now=JETZT + 200_000); SY.apply_state(s1, dev_a, fa)
cp = [p for n, _f, p in KO.list_all(fa) if n == "Cara"][0]
gut_text = open(cp, encoding="utf-8").read()
open(cp, "w", encoding="utf-8").write(gut_text.replace('"version": 4', '"version": 99'))
cid = SY.item_id("Cara")
s2 = SY.local_state(dev_a, fa, now=JETZT + 300_000)
ok(cid not in s2["items"] and [x[2] for x in KO.kaputte(fa)] == ["Cara"] and "Version" in KO.kaputte(fa)[0][1],
   "C3: nicht lesbare Datei wird NICHT als „gelöscht“ gemeldet (sonst verschwände sie auf allen Geräten)")
open(cp, "w", encoding="utf-8").write(gut_text[:-30])                         # abgeschnitten: Name nicht mehr lesbar
s2b = SY.local_state(dev_a, fa, now=JETZT + 300_000)
ok(cid not in s2b["items"] and len(KO.kaputte(fa)) == 1, "C3: … auch wenn die Datei abgeschnitten ist (Name nicht mehr lesbar)")
stats = SY.apply_state(SY.merge(s2, s1), dev_a, fa)
gesichert = [x for x in os.listdir(os.path.dirname(cp)) if ".beschaedigt-" in x]
ok(KO.load("Cara", fa)[0]["s2_master"] == "C2" and stats.get("gesichert") == 1 and len(gesichert) == 1,
   f"C3: Abgleich stellt Cara wieder her und hebt die kaputte Datei auf ({gesichert})")
os.remove(cp)
s3 = SY.local_state(dev_a, fa, now=JETZT + 400_000)
ok(s3["items"][cid]["del"] is True and s3["items"][cid]["t"] == JETZT + 400_000,
   "C3: wirklich gelöschte Datei wird weiter als „gelöscht“ gemeldet")

# ---------------------------------------------------------------- C4: private Dateien (Windows-Zugriffsliste, Ordner 700)
from tropfen.data import fileio as FIO
import stat as _stat
alt_cfg = os.environ.pop("TROPFEN_CONFIG", None)
prof = FIO.profil_ordner(); os.makedirs(prof, exist_ok=True); os.chmod(prof, 0o755)
FIO._ORDNER_OK.clear()
FIO.write_private_file(os.path.join(prof, "probe.json"), b"{}")
UNIX = os.name != "nt"                                       # die Rechte 700/600 gibt es unter Windows nicht (dort: Zugriffsliste, unten)
ok(not UNIX or _stat.S_IMODE(os.stat(prof).st_mode) == 0o700 and _stat.S_IMODE(os.stat(os.path.join(prof, "probe.json")).st_mode) == 0o600,
   "C4: Linux/macOS: Tropfens Ordner wird 700 (Namen der Schlüsselbunde für andere unsichtbar), Dateien 600")
fremd = os.path.join(TMP, "fremder-ordner"); os.makedirs(fremd); os.chmod(fremd, 0o755)
os.environ["TROPFEN_CONFIG"] = os.path.join(fremd, "einst.json"); FIO._ORDNER_OK.clear()
FIO.write_private_file(os.path.join(fremd, "einst.json"), b"{}")
ok(not UNIX or _stat.S_IMODE(os.stat(fremd).st_mode) == 0o755 and _stat.S_IMODE(os.stat(os.path.join(fremd, "einst.json")).st_mode) == 0o600,
   "C4: eigener Ort (TROPFEN_CONFIG): der gewählte Ordner bleibt unverändert, nur die Datei ist privat")
os.environ.pop("TROPFEN_CONFIG")
# Windows nachgestellt: welche Befehle, in welcher Reihenfolge, Datei dabei noch leer?
befehle = []


class _R:
    def __init__(self, rc, out=b""): self.returncode, self.stdout, self.stderr = rc, out, b""


def _lauf(args, **kw):
    groesse = os.path.getsize(args[1]) if args[0].endswith("icacls.exe") and os.path.isfile(args[1]) else None
    befehle.append((list(args), groesse, kw.get("creationflags")))
    if args[0].endswith("whoami.exe"): return _R(0, WHO)
    return _R(ICACLS_RC)


alt_run, alt_win = FIO.subprocess.run, FIO.WIN
FIO.subprocess.run, FIO.WIN = _lauf, True
try:
    WHO, ICACLS_RC = b'"PC\\teng","S-1-5-21-1111-2222-3333-1001"\r\n', 0
    FIO._SID = None; FIO._ORDNER_OK.clear(); os.remove(os.path.join(prof, "probe.json"))
    FIO.write_private_file(os.path.join(prof, "kontakt.json"), b"geheim")
    ic = [b for b in befehle if b[0][0].endswith("icacls.exe")]
    ok(len(ic) == 1 and ic[0][0][1:] == [prof, "/inheritance:r", "/grant:r", "*S-1-5-21-1111-2222-3333-1001:(OI)(CI)F",
                                         "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F", "/Q"] and ic[0][2] == 0x08000000
       and open(os.path.join(prof, FIO.PRIVAT_MARKE), encoding="utf-8").readline().startswith("S-1-5-21-1111-2222-3333-1001|"),
       "C4: Windows: Tropfens Ordner -> nur du, SYSTEM, Administratoren (SIDs, also in jeder Sprache), ohne Fenster, gemerkt")
    befehle.clear(); FIO._ORDNER_OK.clear()
    FIO.write_private_file(os.path.join(prof, "kontakt2.json"), b"geheim")
    ok(not [b for b in befehle if b[0][0].endswith("icacls.exe")], "C4: … beim nächsten Programmstart nicht noch einmal (Merkdatei passt)")
    befehle.clear()
    ziel = os.path.join(TMP, "export.json")
    FIO.write_private_file(ziel, b"x" * 100)
    ic = [b for b in befehle if b[0][0].endswith("icacls.exe")]
    ok(len(ic) == 1 and ic[0][0][2:6] == ["/inheritance:r", "/grant:r", "*S-1-5-21-1111-2222-3333-1001:F", "*S-1-5-18:F"]
       and ic[0][0][1].endswith(".tmp") and ic[0][1] == 0 and open(ziel, "rb").read() == b"x" * 100,
       "C4: Export woanders hin: die Datei bekommt eigene Rechte, BEVOR die Daten hineinkommen (Größe dabei 0)")
    befehle.clear(); ICACLS_RC = 5
    FIO.write_private_file(ziel, b"y")
    ok(open(ziel, "rb").read() == b"y" and not [x for x in os.listdir(TMP) if x.endswith(".tmp")],
       "C4: geht es nicht (z. B. USB-Stick mit FAT32), wird trotzdem gespeichert – kein Absturz, nichts bleibt liegen")
    befehle.clear(); FIO._SID = None; WHO, ICACLS_RC = b'"AzureAD\\\\teng","S-1-12-1-111-222-333-444"\r\n', 0
    FIO.write_private_file(ziel, b"z")
    ok(any(b[0][4:5] == ["*S-1-12-1-111-222-333-444:F"] for b in befehle), "C4: auch Microsoft-Entra-Konten (SID S-1-12-1-…)")
    befehle.clear(); alt_z = FIO._zugriff_da; FIO._zugriff_da = lambda p, o: False
    FIO.write_private_file(ziel, b"n"); FIO._zugriff_da = alt_z
    ok(open(ziel, "rb").read() == b"n" and [b[0][2] for b in befehle if b[0][0].endswith("icacls.exe")] == ["/inheritance:r", "/reset"],
       "C4: Sicherheitsnetz: käme Tropfen selbst nicht mehr heran, werden sofort wieder die normalen Rechte gesetzt")
    befehle.clear(); FIO._SID = None; WHO = b"Zugriff verweigert"
    FIO.write_private_file(ziel, b"w")
    ok(open(ziel, "rb").read() == b"w" and not [b for b in befehle if b[0][0].endswith("icacls.exe")],
       "C4: Benutzer nicht ermittelbar -> keine halben Rechte, Datei trotzdem gespeichert")
finally:
    FIO.subprocess.run, FIO.WIN = alt_run, alt_win
    FIO._SID = None; FIO._ORDNER_OK.clear()
    if alt_cfg is not None: os.environ["TROPFEN_CONFIG"] = alt_cfg

# ---------------------------------------------------------------- C5: Altformat nur noch, wenn es möglich ist
from tropfen.app import jobs as JO
zahl = {"s5": 0, "s14": 0}
alt5, alt14 = JO.alt_derive_s5_seed, JO.alt_derive_s14_seeds
def _z5(m): zahl["s5"] += 1; return alt5(m)
def _z14(m): zahl["s14"] += 1; return alt14(m)
JO.alt_derive_s5_seed, JO.alt_derive_s14_seeds = _z5, _z14
P5 = {"in_fmt": "auto", "out_fmt": "text", "cal_active": False, "cal_ts": None, "inv": False, "rev": False,
      "master1": "C5-S1", "master2": "C5-S2", "master3": "C5-S3", "extra3": None, "auto_fix": True}
def dec(code, **k):
    zahl["s5"] = zahl["s14"] = 0; t = time.time()
    e = fehler(lambda: JO.decode_job(dict(P5, raw=code, until=2, **k)))
    return str(e) if e else "", dict(zahl), time.time() - t
try:
    c3 = JO.encode_job(dict(P5, raw="C5 Stufe drei", until=3))["code"]
    c2 = JO.encode_job(dict(P5, raw="C5 Stufe zwei", until=2))["code"]
    ok(JO.decode_job(dict(P5, raw=c3, until=2))["plain"] == "C5 Stufe drei"
       and JO.decode_job(dict(P5, raw=c2, until=2))["plain"] == "C5 Stufe zwei", "C5: S2 und S3 lassen sich normal entschlüsseln")
    e, z, _t5 = dec(c3, master3="falsch")
    ok("HMAC" in e and z == {"s5": 0, "s14": 0}, f"C5: S3-Text mit falschem Master S3 -> S3-Meldung, KEINE Altformat-Rechnung ({z})")
    e, z, _t5 = dec(c3, master2="falsch")
    ok(e.startswith("S3 stimmt, aber S2 passt nicht") and z == {"s5": 0, "s14": 0}, f"C5: S3 stimmt, Master S2 falsch -> genau das gesagt ({e})")
    e, z, _t5 = dec(c3, master1="falsch")
    ok("Master S1 oder Master S2 falsch" in e and z == {"s5": 0, "s14": 0}, "C5: S3 stimmt, Master S1 falsch -> klare Meldung, kein Altformat-Versuch")
    e, z, _t5 = dec(c2, master2="falsch")
    ok("Master S1 oder Master S2 falsch" in e and z["s5"] == 1, "C5: neuer S2-Text mit falschem Master: Meldung nennt beide Master, Altes wird (einmal) mitgeprüft")
    # S2 aus Tropfen 3.0 bis 3.9.6 (feste Prüfwerte, wird nicht mehr geschrieben)
    c2 = next(t["code"] for t in _json.load(open(os.path.join(HERE, "vectors", "tropfen-vectors.json"), encoding="utf-8"))["text"]
              if t["stage"] == 2 and t.get("generation") == 3)
    e, z, _t5 = dec(c2, master2="falsch")
    ok("Altformat 2.x geprüft" in e and z["s5"] == 1, "C5: reiner S2-Text mit falschem Master: Altformat wird (einmal) mitgeprüft")
    e, z, dt = dec(c2, master2="x" * 300_000)
    ok("nur das neue Format geprüft" in e and z["s5"] == 0 and dt < 20,
       f"C5: Master mit 300 000 Zeichen: {dt:.1f} s (vorher gemessen: 100 000 Zeichen = 12 s, 470 MiB); die Meldung sagt es")
finally:
    JO.alt_derive_s5_seed, JO.alt_derive_s14_seeds = alt5, alt14

# ---------------------------------------------------------------- D2: langer Text – Abbrechen, Fortschritt, Hinweis
import threading
lang = "Ein langer Text zum Abbrechen, ganz ohne Pause dazwischen. " * 40000                     # 2,4 Mio. Zeichen
for name, wann in (("Schlüssel fertig, mitten in S1", 1.6), ("mitten im Selbsttest (S1 rückwärts)", None)):
    job, erg = resources.Job(), {}
    def rechne():
        try:
            with resources.running(job): JO.encode_job(dict(P5, raw=lang if wann else lang[:600_000], until=1))
        except Exception as e: erg["e"] = e
        erg["fertig"] = time.time()
    if wann is None:                                                       # Selbsttest: beim ersten s1_decode abbrechen
        alt_dec = JO.s1_decode
        def _dec(*a, **k): threading.Timer(0.3, job.cancel).start(); return alt_dec(*a, **k)
        JO.s1_decode = _dec
    th = threading.Thread(target=rechne); start = time.time(); th.start()
    if wann: time.sleep(wann); job.cancel(); ab = time.time()
    th.join(60)
    if wann is None: JO.s1_decode = alt_dec; ab = erg["fertig"]
    ok(isinstance(erg.get("e"), resources.Cancelled) and erg["fertig"] - ab < 0.5, f"D2: Abbrechen – {name}: hört sofort auf")
job = resources.Job(JO.text_plan(1, 120_000, True)); stand = []
def misst():
    with resources.running(job): erg["r"] = JO.encode_job(dict(P5, raw=lang[:120_000], until=1))
th = threading.Thread(target=misst); th.start()
while th.is_alive(): stand.append(job.snapshot()[0]); time.sleep(0.02)
ok(all(b >= a - 0.02 for a, b in zip(stand, stand[1:])) and len(stand) > 5, f"D2: Fortschritt läuft bei langem Text nur vorwärts ({len(stand)} Messungen)")
j2 = resources.Job([("a", 1.0, "A"), ("b", 1.0, "B")]); j2.stage("a"); j2.progress(1.0); f1 = j2.snapshot()[0]
j2.stage("b", None, 9.0); f2 = j2.snapshot()[0]                             # zweiter Abschnitt doch viel länger als geplant
ok(f1 > 0.45 and f2 >= f1, f"D2: Plan wird unterwegs länger -> Balken bleibt stehen, springt nie zurück ({f1:.2f} -> {f2:.2f})")
ok(len(erg["r"]["hinweise"]) == 1 and "120000 Zeichen" in erg["r"]["hinweise"][0] and "4-mal" in erg["r"]["hinweise"][0]
   and JO.lang_hinweis(99_999, 1) == [], f"D2: Hinweis bei sehr langem Text: {erg['r']['hinweise'][0]}")

# ---------------------------------------------------------------- D4 + D5
from tropfen.core import s3 as S3M, linkkeys as LKM
class Riesig(bytes):
    def __len__(self): return 1 << 32
e = fehler(lambda: S3M.s3_seal(Riesig(b""), b"x" * 32))
ok(isinstance(e, ValueError) and "4 GiB" in str(e), f"D4: S3 mit über 4 GiB -> klare Meldung statt OverflowError ({e})")
import builtins, tempfile as _tf
offen, alt_open, alt_osopen, alt_mk = [], builtins.open, os.open, _tf.mkdtemp
builtins.open = lambda f, *a, **k: (offen.append(f), alt_open(f, *a, **k))[1]
os.open = lambda f, *a, **k: (offen.append(f), alt_osopen(f, *a, **k))[1]
_tf.mkdtemp = lambda *a, **k: (offen.append("mkdtemp"), alt_mk(*a, **k))[1]
try:
    geheim = b"streng geheim, nie auf die Platte " * 40000
    enc = FC.encrypt_bytes(geheim, "/weg/zum/Brief.txt", M1, M2, M3, mtime=1_700_000_000)
finally:
    builtins.open, os.open, _tf.mkdtemp = alt_open, alt_osopen, alt_mk
q = os.path.join(TMP, "speicher.trpf"); open(q, "wb").write(enc); dd = os.path.join(TMP, "speicher-aus"); os.makedirs(dd)
info = FC.decrypt_file(q, dd, M2, M3, master1=M1)
offen = [x for x in offen if not str(x).startswith("/proc/")]              # (freier Arbeitsspeicher, vor Argon2id gelesen)
ok(not offen and len(enc) < len(geheim) // 10 and open(info["path"], "rb").read() == geheim and os.path.basename(info["path"]) == "Brief.txt"
   and int(os.path.getmtime(info["path"])) == 1_700_000_000,
   f"D5: im Speicher verschlüsselt (keine einzige Datei geöffnet), gepackt, Name und Datum bleiben ({offen})")
zahl_gen = []; echt = LKM._mlkem.MLKEM768PrivateKey
class _Zaehl:
    @staticmethod
    def generate(): zahl_gen.append(1); return echt.generate()
LKM._kem_classes.cache_clear(); LKM._mlkem.MLKEM768PrivateKey = _Zaehl
try:
    for _ in range(3): LKM.kem_new(768)
finally:
    LKM._mlkem.MLKEM768PrivateKey = echt; LKM._kem_classes.cache_clear()
ok(len(zahl_gen) == 4, f"D5: ML-KEM wird einmal geprüft statt bei jedem Tausch ({len(zahl_gen)} Schlüssel für 3 Tausche + 1 Probe)")
from tropfen.gui import linkchat as LC
alt_b = LC.KEM_BACKEND
try:
    LC.KEM_BACKEND = "Python"; h1 = LC.kex_note(); os.environ["TROPFEN_APP_DIR"] = "x"; h2 = LC.kex_note()
finally:
    LC.KEM_BACKEND = alt_b; os.environ.pop("TROPFEN_APP_DIR", None)
ok("Python-Ersatz" in h1 and h2 == "" and (LC.kex_note() == "" or alt_b == "Python"), "D5: Live-Fenster sagt, wenn ML-KEM mit dem Python-Ersatz läuft (auf Android nicht, dort gibt es kein pip)")

# ---------------------------------------------------------------- E2: Sprachdatei vollständig, eine Quelle für alles
import re as _re
r = subprocess.run([sys.executable, os.path.join(HERE, "..", "tools", "i18n_extract.py"), "fehlend",
                    os.path.join(HERE, "..", "tropfen", "i18n", "en.json")], capture_output=True, text=True)
ok(r.returncode == 0 and not r.stdout.strip(), f"E2: jeder Text der Oberfläche ist übersetzt, kein leerer Eintrag ({r.stderr.strip()}) {r.stdout[:200]}")
en_a = open(os.path.join(HERE, "..", "tropfen", "i18n", "en.json"), "rb").read()
en_b = open(os.path.join(HERE, "..", "discord", "src", "lang", "en.json"), "rb").read()
ok(en_a == en_b, "E2: App, Plugin, Web-App und Erweiterung benutzen dieselbe Sprachdatei")
tx = _js.loads(en_a)["texte"]; ph = lambda x: sorted(set(_re.findall(r"\{\d+\}", x)))
ok(not [k for k, v in tx.items() if ph(k) != ph(v)], "E2: Platzhalter in Text und Übersetzung stimmen überein")

shutil.rmtree(TMP, ignore_errors=True)
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
