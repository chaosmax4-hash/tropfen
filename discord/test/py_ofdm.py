"""stdin JSON-Aufträge: tx (Signal erzeugen) / rx (Signal decodieren). Signale als float32-Base64."""
import sys, json, base64, numpy as np
sys.path.insert(0, (__import__("os").path.abspath(__file__ + "/../../..") + ""))
from tropfen.audio.ofdm import ofdm_tx, ofdm_rx_all
out = []
for j in json.load(sys.stdin):
    try:
        if j["op"] == "tx":
            x = ofdm_tx(base64.b64decode(j["payload"]), j["ptype"], j["pid"], j["b"], j["ri"], j["fs"], j.get("lead", 0.5), 0.0, tidx=j.get("tidx", 0))
            out.append({"ok": True, "sig": base64.b64encode(x.astype(np.float32).tobytes()).decode()})
        else:
            x = np.frombuffer(base64.b64decode(j["sig"]), dtype=np.float32).astype(np.float64)
            fr, errs = ofdm_rx_all(x, j["fs"])
            out.append({"ok": True, "frames": [dict(payload=base64.b64encode(f["payload"]).decode(), pid=f["pid"], b=f["b"], ri=f["ri"], ptype=f["ptype"], tidx=f["tidx"], snr=f["snr_db"], ppm=f["sco_ppm"]) for f in fr], "errs": [str(e) for e in errs]})
    except Exception as e:
        out.append({"ok": False, "err": repr(e)})
json.dump(out, sys.stdout)
