"""Tests Geräte-Sync (3.9): Tresor, Zusammenführen, Löschungen, Ordner (inkl. Konfliktkopien), eigener Server."""
import json, os, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(1, os.path.join(HERE, "stubs_full"))
from tropfen.data import kontakte, sync
PW, PW2 = "treppe-wolke-geige-salz-mond", "Blau Tiger rennt schnell nach Hause"   # stark genug für neue Tresore (3.9.7)

FAST = dict(t=1, m=8192, p=1)
ok = 0


def check(cond, msg):
    global ok
    if not cond: raise AssertionError(msg)
    ok += 1; print("PASS", msg)


def dev_dir():
    d = tempfile.mkdtemp(); return os.path.join(d, kontakte.DIR_NAME)


sync.KDF_T, sync.KDF_M, sync.KDF_P = FAST["t"], FAST["m"], FAST["p"]       # Tests schnell

# --- Tresor
st = {"items": {}}
blob = sync.seal(st, "pass wort")
check(sync.unseal(blob, "pass wort") == st, "Tresor leer: hin und zurück")
try:
    sync.unseal(blob, "falsch"); check(False, "falsches Passwort")
except sync.SyncError as e:
    check("Falsches Sync-Passwort" in str(e), "falsches Passwort erkannt")
o = json.loads(blob); o["t"] = 2
try:
    sync.unseal(json.dumps(o).encode(), "pass wort"); check(False, "Kopf manipuliert")
except sync.SyncError:
    check(True, "veränderter Kopf (AAD) wird abgelehnt")
check(sync.unseal(blob, "pass wort") == st, "NFKC: gleiches Passwort")

# --- (22.12.) Version 2: zuerst das echte S1 für Daten, dann S2 – und alte Tresore (v1, nur S2) öffnen weiter
import base64 as _b64m, zlib as _zl
from tropfen.core.backends import _xdec as _xd, _xenc as _xe
from tropfen.core.s1daten import S1Daten as _S1D
from tropfen.data.bundle import bundle_make as _bm, bundle_to_json as _btj
_bd = _bm("A1 ä", "A2", "A3", ""); _bd["name"] = "Anna"
st2 = sync.check_state({"items": {sync.item_id("Anna"): {"k": "bund", "name": "Anna", "t": 5, "dev": "ab" * 8, "del": False,
                                                         "bund": json.loads(_btj(_bd))}}})
check(len(st2["items"]) == 1, "Prüf-Inhalt: ein gültiger Schlüsselbund")
blob2 = sync.seal(st2, "pass wort")
o2 = json.loads(blob2)
check(o2["v"] == 2 == sync.VERSION, "neuer Tresor hat Version 2")
kopf2 = {k: o2[k] for k in ("format", "v", "kdf", "t", "m", "p", "salt")}
salt2, nonce2 = _b64m.b64decode(o2["salt"]), _b64m.b64decode(o2["nonce"])
k2, k1 = sync._keys2("pass wort", salt2, o2["t"], o2["m"], o2["p"])
unter_s2 = _xd(_b64m.b64decode(o2["ct"]), sync.canon(kopf2), nonce2, k2)
try:
    _zl.decompress(unter_s2); roh = True
except _zl.error:
    roh = False
check(unter_s2 is not None and not roh and json.loads(_zl.decompress(_S1D(k1, b"Tropfen/sync2").entschluesseln(unter_s2, nonce2))) == st2,
      "unter S2 liegt das echte S1 (ohne S1 kein lesbarer Inhalt)")
from tropfen.errors import CryptoError as _CE
try:
    _xd(_b64m.b64decode(o2["ct"]), sync.canon(kopf2), nonce2, sync._key("pass wort", salt2, o2["t"], o2["m"], o2["p"]))
    roh_offen = True
except _CE:
    roh_offen = False
check(not roh_offen, "der Argon2id-Schlüssel selbst öffnet S2 nicht (eigene Teilschlüssel für S1 und S2)")
kopf1 = dict(kopf2, v=1)
alt1 = sync.canon(dict(kopf1, nonce=o2["nonce"], ct=_b64m.b64encode(_xe(_zl.compress(sync.canon(st2), 9), sync.canon(kopf1), nonce2,
       sync._key("pass wort", salt2, o2["t"], o2["m"], o2["p"]))).decode()))
check(sync.unseal(alt1, "pass wort") == st2, "alter Tresor (Version 1, nur S2) öffnet weiter – beim nächsten Speichern wird er Version 2")
o3 = dict(o2, v=3)
try:
    sync.unseal(json.dumps(o3).encode(), "pass wort"); check(False, "unbekannte Version")
except sync.SyncError as e:
    check("aktualisieren" in str(e), "unbekannte Version 3 wird mit Hinweis abgelehnt")

# --- zwei Geräte über einen Cloud-Ordner
A, B, cloud = dev_dir(), dev_dir(), tempfile.mkdtemp()
kontakte.save("Anna", "AnnaGeheimEins", "A2", "A3", "", folder=A)
kontakte.save("Bert", "B1", "B2", "B3", "", folder=A)
kontakte.save("Carla", "C1", "C2", "C3", "", folder=B)
T = sync.FolderTarget(cloud)
sA = sync.sync_once(T, PW, A); time.sleep(0.01)
sB = sync.sync_once(T, PW, B); time.sleep(0.01)
sync.sync_once(T, PW, A)
names = lambda f: sorted(n for n, _fp, _p in kontakte.list_all(f))
check(names(A) == names(B) == ["Anna", "Bert", "Carla"], "Ordner: beide Geräte haben alle drei Bunde")
check(open(os.path.join(cloud, sync.FILE_NAME), "rb").read().startswith(b'{"ct":'), "Ablage ist verschlüsselt")
check(b"AnnaGeheimEins" not in open(os.path.join(cloud, sync.FILE_NAME), "rb").read(), "kein Klartext-Geheimnis in der Ablage")

# Änderung + Löschung wandern
kontakte.save("Anna", "A1neu", "A2", "A3", "", folder=B); time.sleep(0.01)
kontakte.delete("Bert", folder=A); time.sleep(0.01)
sync.sync_once(T, PW, B); sync.sync_once(T, PW, A); sync.sync_once(T, PW, B)
check(names(A) == names(B) == ["Anna", "Carla"], "Löschung wandert zu allen Geräten")
check(kontakte.load("Anna", A)[0]["s1_master"] == "A1neu", "Änderung wandert (Anna auf A aktualisiert)")
# zweiter Abgleich ohne Änderung schreibt nichts
m = os.path.getmtime(os.path.join(cloud, sync.FILE_NAME)); time.sleep(0.02)
r = sync.sync_once(T, PW, A)
check(not r["hochgeladen"] and os.path.getmtime(os.path.join(cloud, sync.FILE_NAME)) == m, "ohne Änderung kein Hochladen")

# Konfliktkopie vom Cloud-Dienst
C = dev_dir(); kontakte.save("Dora", "D1", "D2", "D3", "", folder=C)
sync.export_blob  # vorhanden
open(os.path.join(cloud, "tropfen-sync (Konflikt PC2).trps"), "wb").write(sync.seal(sync.local_state(sync.load_device(C), C), PW))
sync.sync_once(T, PW, A)
check("Dora" in names(A) and not any("Konflikt" in f for f in os.listdir(cloud)), "Konfliktkopie wird eingelesen und aufgeräumt")

# Gerät zu Gerät (Datei)
D = dev_dir()
st2 = sync.import_blob(sync.export_blob(PW2, A), PW2, D)
check(names(D) == names(A) and st2["neu"] == len(names(A)), "Gerät zu Gerät: Export/Import")

# Zusammenführen ist reihenfolgeunabhängig
x = sync.local_state(sync.load_device(A), A); y = sync.local_state(sync.load_device(C), C)
check(sync.canon(sync.merge(x, y)) == sync.canon(sync.merge(y, x)), "merge kommutativ")
check(sync.canon(sync.merge(x, x)) == sync.canon(x), "merge idempotent")

# --- eigener Server
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import sync_server
from http.server import ThreadingHTTPServer
srvdir = tempfile.mkdtemp()
srv = ThreadingHTTPServer(("127.0.0.1", 0), sync_server.make_handler(srvdir, "tok"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_address[1]}/anna"
E, F = dev_dir(), dev_dir()
kontakte.save("Emil", "E1", "E2", "E3", "", folder=E)
kontakte.save("Fritz", "F1", "F2", "F3", "", folder=F)
sync.sync_once(sync.ServerTarget(url, "tok"), PW, E); sync.sync_once(sync.ServerTarget(url, "tok"), PW, F)
sync.sync_once(sync.ServerTarget(url, "tok"), PW, E)
check(names(E) == names(F) == ["Emil", "Fritz"], "Server: beide Geräte abgeglichen")
try:
    sync.sync_once(sync.ServerTarget(url, "falsch"), PW, E); check(False, "Token")
except sync.SyncError as e:
    check("401" in str(e), "Server: falsches Token abgelehnt")
# gleichzeitiges Schreiben: veraltetes ETag -> 412 -> erneuter Versuch klappt
t1 = sync.ServerTarget(url, "tok"); t1.read()
t2 = sync.ServerTarget(url, "tok"); t2.read(); t2.write(t2.read()[0] + b" ")
kontakte.save("Gustav", "G1", "G2", "G3", "", folder=E)
try:
    t1.write(b"x"); check(False, "412")
except sync.ConflictError:
    check(True, "Server: veraltetes ETag -> Konflikt erkannt")
sync.sync_once(sync.ServerTarget(url, "tok"), PW, E); sync.sync_once(sync.ServerTarget(url, "tok"), PW, F)
check("Gustav" in names(F), "Server: nach Konflikt richtig abgeglichen")
# (3.9.7, Grok N-6) unsinnige oder fehlende Länge, zu wenig Daten: klare Antwort statt Absturz oder ewigem Warten
import socket
def roh(kopf, daten=b"", warten=6):
    s = socket.create_connection(srv.server_address, timeout=warten); t = time.time()
    s.sendall(f"PUT /anna HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer tok\r\n{kopf}\r\n".encode() + daten)
    try: r = s.recv(200)
    except socket.timeout: r = b"(keine Antwort)"
    s.close(); return r.split(b"\r\n")[0].decode(), time.time() - t
antworten = [roh(k)[0].split(" ")[1:2] for k in ("Content-Length: abc\r\n", "Content-Length: -5\r\n", "Content-Length: ²\r\n", "", "Content-Length: 99999999\r\n", "Content-Length: 0\r\n")]
check(antworten == [["400"], ["400"], ["400"], ["411"], ["413"], ["413"]], f"Server: falsche Längenangabe -> saubere Fehlermeldung ({antworten})")
sync_server_zeit = srv.RequestHandlerClass.timeout; srv.RequestHandlerClass.timeout = 1
_a, dauer = roh("Content-Length: 5000000\r\n", b"abc"); srv.RequestHandlerClass.timeout = sync_server_zeit
check(dauer < 4 and 5 <= sync_server_zeit <= 60 and t1.read()[0], f"Server: angekündigt, aber nicht gesendet -> Verbindung endet nach dem Zeitlimit ({dauer:.1f} s), der Tresor bleibt heil")
srv.shutdown()
def lauscht(*args):
    """Auf welcher Adresse hört der Server, wenn man ihn so startet?"""
    alt, sys.argv = sys.argv, ["sync_server.py", "--ordner", srvdir, "--port", "0", *args]; wo = []
    class Probe:
        def __init__(self, adresse, _h): wo.append(adresse[0])
        def serve_forever(self): pass
    echt, sync_server.ThreadingHTTPServer = sync_server.ThreadingHTTPServer, Probe
    try: sync_server.main()
    finally: sync_server.ThreadingHTTPServer = echt; sys.argv = alt
    return wo[0]
os.environ.pop("TROPFEN_SYNC_TOKEN", None)
check(lauscht() == "127.0.0.1" and lauscht("--token", "x") == "0.0.0.0" and lauscht("--host", "192.168.1.5") == "192.168.1.5", "Server: ohne Token nur auf diesem Rechner erreichbar")

# --- (3.9.7) Sicherheits-Prüfung E3: Tresor stärker, Schutz vor manipulierten Dateien, neue Tresore nur mit starkem Passwort
check(json.loads(sync.seal({"items": {}}, PW, t=1, m=8192))["m"] == 8192 and json.loads(sync.seal({"items": {}}, PW))["m"] == 256 * 1024,
      "neue Tresore: Argon2id 256 MiB (vorher 64 MiB)")
alt64 = sync.seal({"items": {}}, "pass wort", m=64 * 1024)
check(sync.unseal(alt64, "pass wort") == {"items": {}}, "alter Tresor (64 MiB) öffnet weiter")
echt = sync._argon2id_raw
def _kein_kdf(*a, **k): raise AssertionError("Schlüsselableitung lief trotz unzulässiger Werte")
sync._argon2id_raw = _kein_kdf
for t, m, p, was in ((10, 1 << 20, 1, "1 GiB, 10 Durchgänge"), (7, 8192, 1, "7 Durchgänge"), (1, 1 << 20, 1, "1 GiB"),
                     (4, 256 * 1024, 1, "mehr Arbeit als 3 x 256 MiB"), (3, 65536, 8, "8 Threads")):
    o = json.loads(alt64); o.update(t=t, m=m, p=p)
    try:
        sync.unseal(json.dumps(o).encode(), "pass wort"); check(False, f"manipulierte Werte ({was}) abgelehnt")
    except sync.SyncError as e:
        check("Schlüssel-Parameter" in str(e), f"manipulierte Werte ({was}) abgelehnt, bevor gerechnet wird")
sync._argon2id_raw = echt
leer = sync.FolderTarget(tempfile.mkdtemp(prefix="tropfen397sync_"))
for pw in ("pw", "Sommer2024!", "hund katze maus baum"):
    try:
        sync.sync_once(leer, pw, A); check(False, f"schwaches Passwort für neuen Tresor: {pw}")
    except sync.SyncError as e:
        check("zu schwach" in str(e) and not leer.read(), f"neuer Tresor mit „{pw}“ abgelehnt, nichts geschrieben")
try:
    sync.export_blob("pw", A); check(False, "Export mit schwachem Passwort")
except sync.SyncError as e:
    check("zu schwach" in str(e), "Export (neuer Tresor) mit schwachem Passwort abgelehnt")
altes = sync.FolderTarget(tempfile.mkdtemp(prefix="tropfen397sync_"))
altes.write(sync.seal(sync.local_state(sync.load_device(A), A), "pw", m=65536))
check(isinstance(sync.sync_once(altes, "pw", A), dict), "BESTEHENDER Tresor mit altem, schwachem Passwort synchronisiert weiter")

# --- Plugin-Vektoren (für src/sync.js): fester Tresor
vec = sync.seal({"items": {}}, "Vektor", salt=bytes(range(16)), nonce=bytes(range(24)), t=1, m=8192, p=1)
print("VEC", vec.decode().strip())
print(f"\nalle {ok} Prüfungen bestanden")
