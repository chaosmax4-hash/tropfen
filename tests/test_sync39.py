"""Tests Geräte-Sync (3.9): Tresor, Zusammenführen, Löschungen, Ordner (inkl. Konfliktkopien), eigener Server."""
import json, os, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(1, os.path.join(HERE, "stubs_full"))
from tropfen.data import kontakte, sync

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

# --- zwei Geräte über einen Cloud-Ordner
A, B, cloud = dev_dir(), dev_dir(), tempfile.mkdtemp()
kontakte.save("Anna", "AnnaGeheimEins", "A2", "A3", "", folder=A)
kontakte.save("Bert", "B1", "B2", "B3", "", folder=A)
kontakte.save("Carla", "C1", "C2", "C3", "", folder=B)
T = sync.FolderTarget(cloud)
sA = sync.sync_once(T, "pw", A); time.sleep(0.01)
sB = sync.sync_once(T, "pw", B); time.sleep(0.01)
sync.sync_once(T, "pw", A)
names = lambda f: sorted(n for n, _fp, _p in kontakte.list_all(f))
check(names(A) == names(B) == ["Anna", "Bert", "Carla"], "Ordner: beide Geräte haben alle drei Bunde")
check(open(os.path.join(cloud, sync.FILE_NAME), "rb").read().startswith(b'{"ct":'), "Ablage ist verschlüsselt")
check(b"AnnaGeheimEins" not in open(os.path.join(cloud, sync.FILE_NAME), "rb").read(), "kein Klartext-Geheimnis in der Ablage")

# Änderung + Löschung wandern
kontakte.save("Anna", "A1neu", "A2", "A3", "", folder=B); time.sleep(0.01)
kontakte.delete("Bert", folder=A); time.sleep(0.01)
sync.sync_once(T, "pw", B); sync.sync_once(T, "pw", A); sync.sync_once(T, "pw", B)
check(names(A) == names(B) == ["Anna", "Carla"], "Löschung wandert zu allen Geräten")
check(kontakte.load("Anna", A)[0]["s1_master"] == "A1neu", "Änderung wandert (Anna auf A aktualisiert)")
# zweiter Abgleich ohne Änderung schreibt nichts
m = os.path.getmtime(os.path.join(cloud, sync.FILE_NAME)); time.sleep(0.02)
r = sync.sync_once(T, "pw", A)
check(not r["hochgeladen"] and os.path.getmtime(os.path.join(cloud, sync.FILE_NAME)) == m, "ohne Änderung kein Hochladen")

# Konfliktkopie vom Cloud-Dienst
C = dev_dir(); kontakte.save("Dora", "D1", "D2", "D3", "", folder=C)
sync.export_blob  # vorhanden
open(os.path.join(cloud, "tropfen-sync (Konflikt PC2).trps"), "wb").write(sync.seal(sync.local_state(sync.load_device(C), C), "pw"))
sync.sync_once(T, "pw", A)
check("Dora" in names(A) and not any("Konflikt" in f for f in os.listdir(cloud)), "Konfliktkopie wird eingelesen und aufgeräumt")

# Gerät zu Gerät (Datei)
D = dev_dir()
st2 = sync.import_blob(sync.export_blob("pw2", A), "pw2", D)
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
url = f"http://127.0.0.1:{srv.server_address[1]}/derk"
E, F = dev_dir(), dev_dir()
kontakte.save("Emil", "E1", "E2", "E3", "", folder=E)
kontakte.save("Fritz", "F1", "F2", "F3", "", folder=F)
sync.sync_once(sync.ServerTarget(url, "tok"), "pw", E); sync.sync_once(sync.ServerTarget(url, "tok"), "pw", F)
sync.sync_once(sync.ServerTarget(url, "tok"), "pw", E)
check(names(E) == names(F) == ["Emil", "Fritz"], "Server: beide Geräte abgeglichen")
try:
    sync.sync_once(sync.ServerTarget(url, "falsch"), "pw", E); check(False, "Token")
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
sync.sync_once(sync.ServerTarget(url, "tok"), "pw", E); sync.sync_once(sync.ServerTarget(url, "tok"), "pw", F)
check("Gustav" in names(F), "Server: nach Konflikt richtig abgeglichen")
srv.shutdown()

# --- Plugin-Vektoren (für src/sync.js): fester Tresor
vec = sync.seal({"items": {}}, "Vektor", salt=bytes(range(16)), nonce=bytes(range(24)), t=1, m=8192, p=1)
print("VEC", vec.decode().strip())
print(f"\nalle {ok} Prüfungen bestanden")
