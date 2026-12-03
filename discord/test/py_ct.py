import sys, json, base64, numpy as np
sys.path.insert(0, (__import__("os").path.abspath(__file__ + "/../../..") + ""))
from tropfen.audio.channeltest import ofdm_test_tx, ofdm_test_rx, ofdm_recommend, bicm_mi, _mi_table
out = []
for j in json.load(sys.stdin):
    if j["op"] == "tx":
        x = ofdm_test_tx(j["fs"], 0.3, report=j.get("report"), tids=j.get("tids"))
        out.append(base64.b64encode(x.astype(np.float32).tobytes()).decode())
    elif j["op"] == "rx":
        x = np.frombuffer(base64.b64decode(j["sig"]), dtype=np.float32).astype(np.float64)
        m = ofdm_test_rx(x, j["fs"]); r = ofdm_recommend(m)
        out.append(dict(frames={str(k): dict(snr=v["snr_db"], dip=v["dip"], dec=v["decoded"]) for k, v in m["frames"].items()},
                        best=None if r["best"] is None else [r["best"]["pid"], r["best"]["b"], r["best"]["ri"], r["best"]["reserve"]], fluct=r["fluct"]))
    elif j["op"] == "mi":
        out.append([float(bicm_mi(b, s)) for b in (1, 2, 4, 6, 8, 10) for s in (-3.0, 0.0, 5.5, 12.25, 20.0, 31.0)])
json.dump(out, sys.stdout)
