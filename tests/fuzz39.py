"""Fuzzing (Punkt 97): zufällig beschädigte .trpf-Dateien, Sync-Tresore, Text-Codes und Schlüsselbunde dürfen NIE
   abstürzen oder Falsches liefern – nur saubere Fehler (ValueError/DecodeError/CryptoError/SyncError).
   Aufruf: python3 fuzz39.py [Durchläufe] [Startwert]   (Standard 300, zufälliger Startwert – wird ausgegeben)"""
import os, random, sys, tempfile, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.append(os.path.join(HERE, "stubs_full"))
import altdatei
from tropfen.core import filecrypt
from tropfen.data import sync
from tropfen.data.bundle import bundle_from_json_text, bundle_make, bundle_to_json
from tropfen.app.jobs import decode_job, encode_job
from tropfen.errors import CryptoError, DecodeError
N = int(sys.argv[1]) if len(sys.argv) > 1 else 300
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else random.randrange(1 << 30)
rnd = random.Random(SEED); print("Startwert", SEED, flush=True)
OK = (ValueError, DecodeError, CryptoError, sync.SyncError, UnicodeError, KeyError, TypeError, OverflowError)
sync.KDF_T, sync.KDF_M = 1, 8192


def mutate(b: bytes) -> bytes:
    b = bytearray(b)
    for _ in range(rnd.randint(1, 6)):
        op = rnd.random()
        if op < 0.5 and b: b[rnd.randrange(len(b))] ^= 1 << rnd.randrange(8)
        elif op < 0.7 and b: i = rnd.randrange(len(b)); del b[i:i + rnd.randint(1, 64)]
        elif op < 0.85: i = rnd.randrange(len(b) + 1); b[i:i] = os.urandom(rnd.randint(1, 64))
        elif b: b = b[:rnd.randrange(len(b))]
    return bytes(b)


T = tempfile.mkdtemp(); fails = 0
src = os.path.join(T, "x.bin"); open(src, "wb").write(os.urandom(rnd.randint(0, 3_000_000)))
good = {}
for st in (2, 3):
    p = os.path.join(T, f"g{st}.trpf")
    with altdatei.stufe(st): filecrypt.encrypt_file(src, p, "m1", "m2", "m3")
    good[st] = open(p, "rb").read()
blob = sync.seal({"items": {}}, "pw")
P = dict(until=2, master1="A1B2C3D4", master2="DULLUNGEN", master3="DACHADUS", extra3=None, cal_active=False, cal_ts=None, inv=False, rev=False, in_fmt="text")
code = encode_job(dict(P, raw="Fuzz-Text mit Ümlauten"))["code"]
bund = bundle_to_json(bundle_make("a", "b", "c", "d"))
for i in range(N):
    kind = i % 4
    try:
        if kind < 2:
            st = 2 + kind; bad = mutate(good[st]); p = os.path.join(T, "m.trpf"); open(p, "wb").write(bad)
            out = tempfile.mkdtemp(dir=T)
            try:
                r = filecrypt.decrypt_file(p, out, "m2", "m3", master1="m1")
                if bad != good[st] and open(r["path"], "rb").read() != open(src, "rb").read():
                    print("FALSCH: veränderte Datei ergab andere Daten ohne Fehler"); fails += 1
            except OK:
                if os.listdir(out): print("Reste nach Fehler:", os.listdir(out)); fails += 1
        elif kind == 2:
            try: sync.unseal(mutate(blob), "pw")
            except OK: pass
            try: bundle_from_json_text(mutate(bund.encode()).decode("utf-8", "replace"))
            except (OK + (json.JSONDecodeError,)): pass
        else:
            m = list(code)
            for _ in range(rnd.randint(1, 4)): m[rnd.randrange(len(m))] = rnd.choice("qwertzuiopasdfghjklyxcvbnm234567")
            try:
                r = decode_job(dict(P, raw="".join(m)))
                if r.get("plain") not in (None, "Fuzz-Text mit Ümlauten"): print("FALSCH: veränderter Code ergab anderen Text:", r.get("plain")[:40]); fails += 1
            except OK: pass
    except Exception as e:
        print(f"ABSTURZ ({type(e).__name__}) in Durchlauf {i} (Art {kind}): {e}"); fails += 1
print(f"\nFuzzing: {N} Durchläufe, " + ("ALLE OK" if not fails else f"{fails} FEHLER") + f" (Startwert {SEED})")
sys.exit(1 if fails else 0)
