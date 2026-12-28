"""Gegenstück der App zu neu397.mjs: Dateien prüfen und retten, Geräte koppeln, Sicherheits-Übersicht. JSON auf stdin → JSON auf stdout."""
import base64, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", ".."); sys.path.insert(0, ROOT); sys.path.append(os.path.join(ROOT, "tests", "stubs_full")); sys.path.append(os.path.join(ROOT, "tests"))
import altdatei
D = tempfile.mkdtemp(); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "cfg", "einstellungen.json")
from tropfen import resources
from tropfen.app import sicherheit
from tropfen.core import filecheck, filecrypt
from tropfen.core.keys import parse_extra
from tropfen.data import koppeln, kontakte, qrbund
B64, UNB = lambda b: base64.b64encode(b).decode(), base64.b64decode


def bund(k): return k.get("name", ""), k["s1_master"], k["s2_master"], k["s3_master"], parse_extra(k["s3_zusatzschluessel"])


out = []
for j in json.load(sys.stdin):
    if j["op"] == "zu":                                              # Datei verschlüsseln (Blockgröße wählbar: kleine Dateien mit vielen Blöcken)
        resources.FILE_CHUNK = j.get("chunk", 1 << 20); p = os.path.join(D, j["name"])
        with open(p, "wb") as f: f.write(UNB(j["data"]))
        n, m1, m2, m3, x = bund(j["kr"])
        with altdatei.stufe(j["stufe"]): filecrypt.encrypt_file(p, p + ".trpf", m1, m2, m3, x, compress=j["packen"])
        with open(p + ".trpf", "rb") as f: out.append(B64(f.read()))
    elif j["op"] == "pruefen":
        p = os.path.join(D, "p.trpf")
        with open(p, "wb") as f: f.write(UNB(j["data"]))
        b = filecheck.pruefen(p, [bund(k) for k in j["bunde"]]); r = None
        if b["bund"] and b["zustand"] in ("beschaedigt", "abgeschnitten"):
            try:
                g = filecheck.retten(p, tempfile.mkdtemp(dir=D), next(bund(k) for k in j["bunde"] if k["name"] == b["bund"]))
                with open(g["path"], "rb") as f: r = B64(f.read())
            except ValueError as e: r = str(e)
        out.append({**{k: b[k] for k in ("zustand", "bund", "name", "groesse", "stufe", "ordner", "verloren", "grund")}, "gerettet": r})
    elif j["op"] == "koppeln_zu": out.append(qrbund.make(koppeln.paket(j["ziele"], j["pw"], j["auto"]), 15, j["code"])["text"])
    elif j["op"] == "koppeln_auf": out.append(koppeln.lesen(qrbund.open_qr(j["text"], j["code"])))
    elif j["op"] == "sicherheit":
        o = tempfile.mkdtemp(dir=D); k = j["kr"]
        for i in range(j["anzahl"]): kontakte.save(f"P{i}", *(j["bunde"][i] if j.get("bunde") else (f"a{i}", f"b{i}", f"c{i}", "")), folder=os.path.join(o, kontakte.DIR_NAME))
        l = sicherheit.punkte(k["s1_master"], k["s2_master"], k["s3_master"], k["s3_zusatzschluessel"], j["stufe"], {"updates": j["updates"]}, o, platte=False)
        out.append([[x["stufe"], x["titel"], x["text"], x["tat"]] for x in l] + [list(sicherheit.fazit(l))])
json.dump(out, sys.stdout)
