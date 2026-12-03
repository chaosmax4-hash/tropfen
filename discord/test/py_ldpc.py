import sys, json, numpy as np
sys.path.insert(0, (__import__("os").path.abspath(__file__ + "/../../..") + ""))
from tropfen.audio.ldpc import ldpc_code
out = {}
r = np.random.default_rng(5)
for n, k, w in [(256, 64, 5), (2304, 1152, 4), (2304, 1536, 4), (2304, 1728, 4), (2304, 1920, 4)]:
    c = ldpc_code(n, k, w)
    info = r.integers(0, 2, k).astype(np.uint8)
    cw = c.encode(info[None])[0]
    out[f"{n}|{k}|{w}"] = dict(info=info.tolist(), cw="".join(map(str, cw.tolist())))
json.dump(out, sys.stdout)
