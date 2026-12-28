"""Referenz Geräte-Sync (tropfen/data/sync.py). stdin: JSON-Liste von Aufträgen, stdout: Ergebnisse."""
import sys, json, base64
sys.path.insert(0, (__import__("os").path.abspath(__file__ + "/../../..") + "")); sys.path.insert(1, (__import__("os").path.abspath(__file__ + "/../../..") + "/tests/stubs_full"))
from tropfen.data import kontakte, sync
from tropfen.data.bundle import bundle_fingerprint
out = []
for j in json.load(sys.stdin):
    try:
        op, d = j["op"], j.get("dir")
        if op == "save":
            for n, m1, m2, m3, ex in j["bunde"]: kontakte.save(n, m1, m2, m3, ex, folder=d)
            r = True
        elif op == "delete": r = kontakte.delete(j["name"], folder=d)
        elif op == "export": r = base64.b64encode(sync.export_blob(j["pw"], d)).decode()
        elif op == "import": r = sync.import_blob(base64.b64decode(j["blob"]), j["pw"], d)
        elif op == "list":                      # (3.9.7, E4) Name + Fingerabdruck aus der langsamen Ableitung
            r = []
            for n, _pw, p in kontakte.list_all(d):
                b, _h = kontakte.load(n, d)
                r.append([n, bundle_fingerprint(b["s1_master"], b["s2_master"], b["s3_master"], b["extra"])])
        elif op == "unseal": r = sync.unseal(base64.b64decode(j["blob"]), j["pw"])
        elif op == "vec": r = base64.b64encode(sync.seal({"items": {}}, "Vektor", salt=bytes(range(16)), nonce=bytes(range(24)), t=1, m=8192, p=1)).decode()
        elif op == "id": r = sync.item_id(j["name"])
        elif op == "srvsync": r = sync.sync_once(sync.ServerTarget(j["url"], j["token"]), j["pw"], d)
        elif op == "ordnersync": r = sync.sync_once(sync.FolderTarget(j["ordner"]), j["pw"], d)
        out.append({"ok": True, "r": r})
    except Exception as e:
        out.append({"ok": False, "err": f"{type(e).__name__}: {e}"})
print(json.dumps(out))
