import json, sys, os, time
_H = os.path.dirname(os.path.abspath(__file__))
for _r in (os.path.join(_H, "..", ".."), os.path.join(_H, "..", "..", "Tropfen-Repo"), (__import__("os").path.abspath(__file__ + "/../../..") + "")):
    if os.path.isdir(os.path.join(_r, "tropfen")):
        sys.path.insert(0, _r)
        try: import nacl.bindings  # noqa: F401
        except ImportError: sys.path.insert(1, os.path.join(_r, "tests", "stubs_full"))
        break
from tropfen.data import qrbund, qr
from tropfen.data.bundle import bundle_make, bundle_parse, bundle_to_json, bundle_fingerprint
from tropfen.core.keys import parse_extra
out = []
for j in json.load(sys.stdin):
    try:
        if j["op"] == "make":
            d = bundle_make(*j["m"]); d["name"] = j.get("name", "")
            r = qrbund.make(json.loads(bundle_to_json(d)), j.get("min", 15), j.get("code"))
            m = j["m"]                          # (3.9.7, E4) Fingerabdruck aus der langsamen Ableitung (nicht das Dateifeld)
            out.append({"ok": True, "r": [r["text"], bundle_fingerprint(m[0], m[1], m[2], parse_extra(m[3])), r["code"]]})
        elif j["op"] == "open":
            b = qrbund.open_qr(j["text"], j.get("code"), j.get("used", []))
            d, warn = bundle_parse(b)
            out.append({"ok": True, "r": [bundle_fingerprint(d["s1_master"], d["s2_master"], d["s3_master"], d.get("extra")), b.get("name", "")]})
        elif j["op"] == "matrix":
            out.append({"ok": True, "r": ["".join("1" if v else "0" for v in row) for row in qr.encode(j["text"])]})
    except Exception as e:
        out.append({"ok": False, "err": f"{type(e).__name__}: {e}", "kind": getattr(e, "kind", "")})
print(json.dumps(out))
