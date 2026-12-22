"""Prüft tests/vectors/tropfen-vectors.json mit der App (Python) – Gegenstück zu discord/test/vectors.mjs."""
import base64, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..")); sys.path.append(os.path.join(HERE, "stubs_full"))
from make_vectors39 import P
from tropfen.app.jobs import decode_job, encode_job
from tropfen.core import filecrypt
from tropfen.core.keys import parse_extra
from tropfen.data import sync
from tropfen.data.bundle import bundle_fingerprint, bundle_from_json_text
V = json.load(open(os.path.join(HERE, "vectors", "tropfen-vectors.json"), encoding="utf-8"))
fails = n = 0
def ok(c, m):
    global fails, n
    n += 1
    if not c: print("FAIL", m); fails += 1
for name, kr in V["keyrings"].items():
    d, w = bundle_from_json_text(kr["bundle_json"]); ok(d["pruefwert"] == kr["fingerprint"] and not w, "Schlüsselbund " + name)   # (E4: Feld = Prüfwert)
    ok(bundle_fingerprint(d["s1_master"], d["s2_master"], d["s3_master"], d["extra"]) == kr["fingerprint_slow"], "Fingerabdruck (langsam) " + name)
for v in V["text"]:
    kr = V["keyrings"][v["keyring"]]
    if v["deterministic"]: ok(encode_job(dict(P(kr, 1), raw=v["plain"]))["code"] == v["code"], "S1 gleich " + v["plain"][:10])
    ok(decode_job(dict(P(kr, v["stage"]), raw=v["code"]))["plain"] == v["plain"], f"S{v['stage']} " + v["plain"][:10])
T = tempfile.mkdtemp()
for f in V["files"]:
    kr = V["keyrings"][f["keyring"]]; p = os.path.join(T, "v.trpf"); open(p, "wb").write(base64.b64decode(f["trpf_b64"]))
    r = filecrypt.decrypt_file(p, tempfile.mkdtemp(), kr["s2_master"], kr["s3_master"], parse_extra(kr["s3_zusatzschluessel"]),
                               master1=kr["s1_master"])
    ok(r["name"] == f["name"] and open(r["path"], "rb").read() == base64.b64decode(f["plain_b64"])
       and r["version"] == f.get("version", 1), f".trpf v{f.get('version', 1)} Stufe {f['stage']} " + f["name"])
ok({f.get("version", 1) for f in V["files"]} == {1, 2, 3} and filecrypt.FILE_VERSION == 3,
   ".trpf: Prüfwerte für Version 1 (ohne S1), 2 (S1 nur als Schlüsselstrom) und 3 (echtes S1 → S2 → S3, wird geschrieben)")
from tropfen.core.linkkeys import LinkSession
from tropfen.core.backends import _xenc
for v in V.get("link", []):
    okm, aad, nonce = bytes.fromhex(v["okm_hex"]), bytes.fromhex(v["aad_hex"]), bytes.fromhex(v["nonce_hex"])
    plain, ct = bytes.fromhex(v["plain_hex"]), bytes.fromhex(v["ct_hex"])
    tx, rx = LinkSession(okm, v["initiator"]), LinkSession(okm, not v["initiator"])
    ok(tx.seal(plain, aad, nonce) == ct and rx.open(ct, aad, nonce) == plain, f"Direktverbindung S1→S2→S3 ({len(plain)} Byte)")
    ok(not plain or ct != _xenc(plain, aad, nonce, tx.enc_tx), "Direktverbindung: nicht nur S2 (Schichten wirklich da)")
ok(len(V.get("link", [])) == 6, "Prüfwerte für die Direktverbindung vorhanden")
for s in V["sync"]:
    ok(sync.seal(s["state"], s["password"], salt=bytes.fromhex(s["salt_hex"]), nonce=bytes.fromhex(s["nonce_hex"]), t=s["t"], m=s["m"], p=s["p"]).decode().strip() == s["vault"], "Tresor byte-gleich")
    ok(sync.unseal(s["vault"].encode(), s["password"]) == s["state"], "Tresor öffnen")
    for nm, iid in s["item_id_examples"].items(): ok(sync.item_id(nm) == iid, "ID " + nm)
print(f"Testvektoren: {n - fails}/{n} bestanden (Python)" + (" – ALLE OK" if not fails else ""))
sys.exit(1 if fails else 0)
