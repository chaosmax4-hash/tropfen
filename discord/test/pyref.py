"""Referenz: echte Tropfen-3.8.6-Module. stdin: JSON-Liste von Aufträgen, stdout: JSON-Liste von Ergebnissen."""
import sys, json, os, base64, tempfile
sys.path.insert(0, (__import__("os").path.abspath(__file__ + "/../../..") + "")); sys.path.append((__import__("os").path.abspath(__file__ + "/../../..") + "/tests/stubs_full"))
sys.path.append(os.path.abspath(__file__ + "/../../../tests")); import altdatei
from tropfen.app.jobs import encode_job, decode_job
from tropfen.core.keys import parse_extra
from tropfen.core.s1 import parse_human_date
from tropfen.core import filecrypt
from tropfen.data.bundle import bundle_fingerprint, bundle_from_json_text, bundle_make, bundle_to_json
def P(kr, until):
    cal = kr.get("kalender") or None
    return dict(until=until, master1=kr["s1_master"], master2=kr["s2_master"], master3=kr["s3_master"],
                extra3=parse_extra(kr.get("s3_zusatzschluessel","")), cal_active=bool(cal and cal["aktiv"]),
                cal_ts=parse_human_date(cal["datum"]) if cal and cal["aktiv"] else None, inv=False, rev=False, in_fmt="text")
def umpacken(code, von, nach):
    """Wie ein Empfänger betrügen könnte: eine unterschriebene S2-Nachricht unter einem anderen Schlüsselbund weiterschicken."""
    from tropfen.core import s2; from tropfen.core.codec import b32_qwertz_decode, b32_qwertz_encode; from tropfen.core.kdf import kdf_root2
    w = lambda k: kdf_root2(k["s2_master"], k["s1_master"]); c1, sig, _ang = s2.s2_oeffnen(b32_qwertz_decode(code), w(von)); return b32_qwertz_encode(s2.s2_seal(c1, w(nach), sig))
out = []
for job in json.load(sys.stdin):
    try:
        op = job["op"]; kr = job.get("kr")
        if op == "enc": r = encode_job(dict(P(kr, job["until"]), raw=job["text"], unterschrift=bytes.fromhex(job["geheim"]) if job.get("geheim") else None))["code"]
        elif op == "decsig": x = decode_job(dict(P(kr, job["until"]), raw=job["code"])); r = {"plain": x["plain"], "unterschrift": x["unterschrift"]}      # (3.9.7) mit Unterschrift
        elif op == "umpacken": r = umpacken(job["code"], kr, job["nach"])
        elif op == "dec": r = decode_job(dict(P(kr, job["until"]), raw=job["code"]))["plain"]
        elif op == "fenc":
            d = tempfile.mkdtemp(); src = os.path.join(d, job["name"]); open(src, "wb").write(base64.b64decode(job["data"]))
            with altdatei.stufe(job["stage"]): filecrypt.encrypt_file(src, src + ".trpf", kr["s1_master"], kr["s2_master"], kr["s3_master"], parse_extra(kr.get("s3_zusatzschluessel","")))
            r = base64.b64encode(open(src + ".trpf", "rb").read()).decode()
        elif op == "fdec":
            d = tempfile.mkdtemp(); src = os.path.join(d, "x.trpf"); open(src, "wb").write(base64.b64decode(job["data"]))
            info = filecrypt.decrypt_file(src, d, kr["s2_master"], kr["s3_master"], parse_extra(kr.get("s3_zusatzschluessel","")), master1=kr["s1_master"])
            r = {"name": info["name"], "data": base64.b64encode(open(info["path"], "rb").read()).decode()}
        elif op == "bundle":
            b, warn = bundle_from_json_text(job["json"])
            r = {"pw": b["pruefwert"], "fp": bundle_fingerprint(b["s1_master"], b["s2_master"], b["s3_master"], b["extra"]),
                 "warn": warn, "m3": b["s3_master"], "extra": b["extra_text"]}
        elif op == "mkbundle":
            b = bundle_make(kr["s1_master"], kr["s2_master"], kr["s3_master"], kr.get("s3_zusatzschluessel","")); b["name"] = job["name"]
            r = bundle_to_json(b)
        out.append({"ok": True, "r": r})
    except Exception as e:
        out.append({"ok": False, "err": f"{type(e).__name__}: {e}"})
json.dump(out, sys.stdout)
