"""Gegenstelle für den Kreuztest: echte Tropfen-3.8.6-LinkEngine (Python) über stdin/stdout (eine JSON-Zeile je Befehl)."""
import sys, json, base64, numpy as np
sys.path.insert(0, (__import__("os").path.abspath(__file__ + "/../../..") + "")); sys.path.insert(1, (__import__("os").path.abspath(__file__ + "/../../..") + "/tests/stubs_full"))
from tropfen.audio.link import LinkEngine
from tropfen.core.linkkeys import LinkKeys
from tropfen.core.keys import parse_extra
from tropfen.data.bundle import bundle_fingerprint
cfg = json.loads(sys.argv[1]); kr = cfg["kr"]
ex = parse_extra(kr.get("s3_zusatzschluessel", ""))
keys = LinkKeys(kr["s1_master"], kr["s2_master"], kr["s3_master"], ex, bundle_fingerprint(kr["s1_master"], kr["s2_master"], kr["s3_master"], ex), public=cfg.get("public", False))
eng = LinkEngine(cfg["fs"], keys, kex=cfg.get("kex", False), stufen=cfg.get("stufen", "frei"), duplex=cfg.get("duplex", False))
def enc(o):
    if isinstance(o, (bytes, bytearray)): return {"b64": base64.b64encode(bytes(o)).decode()}
    if isinstance(o, dict): return {str(k): enc(v) for k, v in o.items() if k not in ("snr", "snr_carriers", "sym_db", "freqs", "snr_carrier_db")}
    if isinstance(o, (list, tuple)): return [enc(v) for v in o]
    if isinstance(o, (np.floating, np.integer)): return o.item()
    if isinstance(o, set): return sorted(o)
    if isinstance(o, np.ndarray): return None
    return o
for line in sys.stdin:
    c = json.loads(line); r = {}
    op = c["op"]
    if op == "feed":
        eng.feed(np.frombuffer(base64.b64decode(c["blk"]), dtype=np.float32))
        evs = eng.step()
        r["events"] = [[k, enc(d)] for k, d in evs if k in ("link", "link_sas", "link_text", "link_datei", "link_gesendet", "fehler", "link_tempo", "link_test")]
        r["tx"] = []
        while eng.tx:
            sig, what = eng.tx.pop(0)
            r["tx"].append([base64.b64encode(np.asarray(sig, dtype=np.float32).tobytes()).decode(), what])
    elif op == "mute": eng.rx.mute(c["s"])
    elif op == "connect": eng.connect()
    elif op == "disconnect": eng.disconnect()
    elif op == "text": r["tid"] = eng.send_text(c["text"])
    elif op == "file": r["tid"] = eng.send_file(c["name"], data=base64.b64decode(c["data"]))
    elif op == "status": r = enc(eng.status())
    sys.stdout.write(json.dumps(r) + "\n"); sys.stdout.flush()
