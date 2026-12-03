"""Live-Funk-Sendung der Tropfen-App (Nachricht an alle, ohne Verbindung) als WAV – für den Fake-Mikrofon-Eingang von Chromium."""
import sys, json, wave, numpy as np
sys.path.insert(0, (__import__("os").path.abspath(__file__ + "/../../..") + "")); sys.path.insert(1, (__import__("os").path.abspath(__file__ + "/../../..") + "/tests/stubs_full"))
from tropfen.app.jobs import encode_job
from tropfen.app.ofdm_settings import message_payload
from tropfen.core.keys import parse_extra
from tropfen.audio.live import LiveEngine, LiveSender
kr = json.loads(sys.argv[1]); text = sys.argv[2]; out = sys.argv[3]
p = dict(raw=text, until=3, master1=kr["s1_master"], master2=kr["s2_master"], master3=kr["s3_master"], extra3=parse_extra(kr["s3_zusatzschluessel"]),
         cal_active=False, cal_ts=None, inv=False, rev=False, in_fmt="text")
payload, itype = message_payload(encode_job(p)["code"], 3)
eng = LiveEngine(48000)
s = LiveSender(eng, payload, itype, mode=(0, 2, 0), probe=False, confirm=False, extra_pct=15, frame_s=8)
eng.start_sender(s)
sig = np.concatenate([np.zeros(48000 * 2)] + [x for x, _w in eng.tx] + [np.zeros(48000 * 3)]) * 0.7
with wave.open(out, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000)
    w.writeframes((np.clip(sig, -1, 1) * 32767).astype("<i2").tobytes())
print(len(sig) / 48000)
