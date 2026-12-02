"""Prüft tests/vectors/tropfen-vectors.json mit der App (Python) – Gegenstück zu discord/test/vectors.mjs."""
import base64, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..")); sys.path.append(os.path.join(HERE, "stubs_full"))
from make_vectors39 import P
from tropfen.app.jobs import decode_job, encode_job
from tropfen.core import filecrypt
from tropfen.core.keys import parse_extra
from tropfen.data import sync
from tropfen.data.bundle import bundle_from_json_text
V = json.load(open(os.path.join(HERE, "vectors", "tropfen-vectors.json"), encoding="utf-8"))
fails = n = 0
def ok(c, m):
    global fails, n
    n += 1
    if not c: print("FAIL", m); fails += 1
for name, kr in V["keyrings"].items():
    d, w = bundle_from_json_text(kr["bundle_json"]); ok(d["fingerprint"] == kr["fingerprint"] and not w, "Schlüsselbund " + name)
for v in V["text"]:
    kr = V["keyrings"][v["keyring"]]
    if v["deterministic"]: ok(encode_job(dict(P(kr, 1), raw=v["plain"]))["code"] == v["code"], "S1 gleich " + v["plain"][:10])
    ok(decode_job(dict(P(kr, v["stage"]), raw=v["code"]))["plain"] == v["plain"], f"S{v['stage']} " + v["plain"][:10])
T = tempfile.mkdtemp()
for f in V["files"]:
    kr = V["keyrings"][f["keyring"]]; p = os.path.join(T, "v.trpf"); open(p, "wb").write(base64.b64decode(f["trpf_b64"]))
    r = filecrypt.decrypt_file(p, tempfile.mkdtemp(), kr["s2_master"], kr["s3_master"], parse_extra(kr["s3_zusatzschluessel"]))
    ok(r["name"] == f["name"] and open(r["path"], "rb").read() == base64.b64decode(f["plain_b64"]), ".trpf " + f["name"])
for s in V["sync"]:
    ok(sync.seal(s["state"], s["password"], salt=bytes.fromhex(s["salt_hex"]), nonce=bytes.fromhex(s["nonce_hex"]), t=s["t"], m=s["m"], p=s["p"]).decode().strip() == s["vault"], "Tresor byte-gleich")
    ok(sync.unseal(s["vault"].encode(), s["password"]) == s["state"], "Tresor öffnen")
    for nm, iid in s["item_id_examples"].items(): ok(sync.item_id(nm) == iid, "ID " + nm)
print(f"Testvektoren: {n - fails}/{n} bestanden (Python)" + (" – ALLE OK" if not fails else ""))
sys.exit(1 if fails else 0)
