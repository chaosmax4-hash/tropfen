"""3.9.7: Merkzeichen (core/merkzeichen.py) – unter vielen Schlüsselbunden sofort der richtige; ohne Merkzeichen, bei Schäden und nach dem Sperren wie vorher. Gleich im Browser: discord/test/merk397.mjs"""
import os, secrets, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
D = tempfile.mkdtemp(prefix="merk397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json"); os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = D
from tropfen.app import jobs
from tropfen.core import filecheck as C, filecrypt as F, kdf, merkzeichen as M, s2, s3 as S3
from tropfen.data import bundle, kontakte, qrbund, sync, tresor
from tropfen.errors import DecodeError
kdf.KDF_ROOT_A2, kdf.KDF_ROOT_SCRYPT, S3.KDF_S3_A2, S3.KDF_S3_SCRYPT = ((1, 8192, 1), (1 << 10, 8, 1)) * 2; tresor.KDF_T, tresor.KDF_M = 1, 8192      # die langsame Ableitung prüfen andere Tests
fails = 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
KD = os.path.join(D, "cfg", kontakte.DIR_NAME); G = lambda: secrets.token_urlsafe(18)
for i in range(100): kontakte.save(f"Person {i:03}", G(), G(), G(), "wolke" if i == 70 else "", folder=KD)
laden = lambda ort=KD: [(n, d["s1_master"], d["s2_master"], d["s3_master"], d["extra"]) for n, d in kontakte.alle(ort)]
M.vergessen(); B = laden(); X = B[70]; P = dict(cal_active=False, cal_ts=None, until=3, in_fmt="auto", out_fmt="text", inv=False, rev=False, raw="Hallo", master1=X[1], master2=X[2], master3=X[3], extra3=X[4])
gerufen = []; echt = kdf._kdf_chain
def zaehlen(*a): gerufen.append(a[2]); return echt(*a)
kdf._kdf_chain = S3._kdf_chain = zaehlen; leer = lambda: (gerufen.clear(), kdf.clear_secret_caches() if hasattr(kdf, "clear_secret_caches") else jobs.clear_secret_caches())
c3, c2, c1 = (jobs.encode_job(dict(P, until=u))["code"] for u in (3, 2, 1)); q = os.path.join(D, "brief.txt"); open(q, "wb").write(b"Inhalt " * 300)
F.encrypt_file(q, q + ".trpf", *X[1:]); F.encrypt_file(q, q + ".schutz.trpf", *X[1:], schutz=2); F.encrypt_file(q, q + ".alle.trpf", *B[3][1:], mehr=[X[1:]])
leer(); r = jobs.unter_vielen(dict(P, raw=c3), B); ok(r["plain"] == "Hallo" and r["bund"] == "Person 070" and len(gerufen) <= 3, f"Nachricht S3 unter 100 Schlüsselbunden: {len(gerufen)} statt über 200 langsame Ableitungen")
leer(); r = jobs.unter_vielen(dict(P, raw=c2), B); ok(r["bund"] == "Person 070" and len(gerufen) <= 2, "Nachricht S2: ebenso"); ok(jobs.treffer(c1, B) is None, "S1-Text trägt keins")
for e in (".trpf", ".schutz.trpf"): leer(); n = C.welcher_bund(q + e, B); ok(n == "Person 070" and len(gerufen) <= 3, f"Datei {e}: sofort gefunden")
leer(); r = C.oeffnen(q + ".trpf", B, lambda b: F.decrypt_file(q + ".trpf", D, b[2], b[3], b[4], master1=b[1])); ok(r["bund"] == "Person 070" and len(gerufen) <= 3 and open(r["path"], "rb").read() == b"Inhalt " * 300, "Datei öffnen: gleich mit dem richtigen, obwohl ein anderer gewählt ist")
r = C.oeffnen(q + ".trpf", [X] + B[:3], lambda b: F.decrypt_file(q + ".trpf", D, b[2], b[3], b[4], master1=b[1])); ok(r["bund"] is None, "der richtige ist schon gewählt: nichts umzustellen")
leer(); n = C.welcher_bund(q + ".alle.trpf", B[60:80]); ok(n == "Person 070" and sum(b"S3" in g for g in gerufen) == 11 and len(gerufen) == 13, "Datei für mehrere: gesucht wird mit der äußeren Schicht, S1 und S2 nur beim richtigen")
# ohne Merkzeichen und bei Schäden
M.vergessen(); leer(); ok(C.welcher_bund(q + ".trpf", B[65:75]) == "Person 070" and len(gerufen) == 8, "ohne Merkzeichen: je Schlüsselbund nur eine Ableitung statt drei"); leer(); r = jobs.unter_vielen(dict(P, raw=c3), B[65:75]); ok(r["bund"] == "Person 070" and len(gerufen) == 8, "Nachricht ohne Merkzeichen: ebenso")
b = bytearray(open(q + ".trpf", "rb").read()); b[140] ^= 255; open(q + ".kaputt.trpf", "wb").write(b); ok(C.welcher_bund(q + ".kaputt.trpf", B[65:75]) == "Person 070", "erster Block beschädigt: trotzdem gefunden"); B = laden(); leer()
try: C.oeffnen(q + ".kaputt.trpf", B, lambda b: F.decrypt_file(q + ".kaputt.trpf", D, b[2], b[3], b[4], master1=b[1])); ok(False, "beschädigt")
except DecodeError: ok(len(gerufen) <= 3, "beschädigt, aber der Schlüsselbund steht fest: keine Suche unter den anderen 99")
fremd = [("fremd", G(), G(), G(), None)] + B[:5]
try: jobs.unter_vielen(dict(P, raw=c3), fremd); ok(False, "fremd")
except DecodeError as e: ok("S3" in str(e), "gehört zu keinem: Meldung wie bisher")
# von außen: Zufall
raw = [jobs._roh(jobs.encode_job(P)["code"])[0][96:120] for _ in range(60)]; ok(len({x[-4:] for x in raw}) == 60 and M.fuer(*X[1:]) and all(M.fuer(*X[1:]) not in x for x in raw) and s2.s2_neu(jobs._roh(c2)[0]), "jede Nachricht trägt ein anderes Zeichen; das Kennzeichen von S2 stimmt weiter")
z = "".join(f"{b:08b}" for x in raw for b in x[-4:]); ok(0.42 < z.count("1") / len(z) < 0.58, "die vier Bytes sehen aus wie Zufall")
# unterwegs
d, w = bundle.bundle_from_json_text(bundle.bundle_to_json(bundle.bundle_make(*X[1:4], "wolke"))); M_X = M.fuer(*X[1:]); ok(w is None and M_X and M_X.hex() in bundle.bundle_to_json(bundle.bundle_make(*X[1:4], "wolke")), "reist in der Schlüsselbund-Datei mit")
qr = qrbund.make(bundle.bundle_make(*X[1:4], "wolke")); ok(len(qr["text"]) < 1400, f"Einmal-QR bleibt klein genug: {len(qr['text'])} Zeichen"); C2 = os.path.join(D, "cloud"); os.makedirs(C2); Z = os.path.join(D, "zwei", kontakte.DIR_NAME); PW = "gemeinsames Sync-Passwort mit Treppe und Wolke"
sync.sync_once(sync.FolderTarget(C2), PW, KD); M.vergessen(); r = sync.sync_once(sync.FolderTarget(C2), PW, Z); L = laden(Z); ok(r["neu"] == 100 and jobs.treffer(c3, L)[0] == "Person 070", "nach dem Geräte-Sync erkennt auch das zweite Gerät alles sofort"); r = sync.sync_once(sync.FolderTarget(C2), PW, KD); ok(not (r["neu"] or r["geaendert"]), "und nichts springt hin und her")
alt = B[5]; kontakte.save("Person 005", *alt[1:4], "", folder=KD); ok(M.fuer(*alt[1:]) and kontakte.load("Person 005", KD)[0]["pruefwert"] == bundle.bundle_pruefwert(*alt[1:]), "noch einmal gespeichert: behält seinen Merkschlüssel")
tresor.einrichten(os.path.join(D, "cfg"), passwort="treppe wolke geige salz mond 7"); laden(); ok(M.fuer(*X[1:]), "offen: bekannt"); tresor.sperren(os.path.join(D, "cfg")); ok(not M.fuer(*X[1:]), "gesperrt: Auch die Merkschlüssel sind aus dem Arbeitsspeicher")
shutil.rmtree(D, ignore_errors=True); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
