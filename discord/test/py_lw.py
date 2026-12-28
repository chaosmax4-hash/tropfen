"""(3.9.7) Laufwerk-Dateien für die JS-Prüfungen: anlegen, füllen, lesen – mit dem Teil der App (tropfen/laufwerk/datei.py). Eingabe und Ausgabe: JSON"""
import hashlib, json, os, sys, tempfile

os.environ["TROPFEN_CONFIG"] = os.path.join(tempfile.mkdtemp(), "cfg", "einstellungen.json")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from tropfen.core.keys import parse_extra
from tropfen.laufwerk import datei as D, geheimfach as G, inhalt as I

SCHNELL = {"a2": [1, 8192, 1], "sc": [1024, 8, 1]}


def bund(k):
    return {"name": k.get("name", ""), "s1_master": k["s1_master"], "s2_master": k["s2_master"], "s3_master": k["s3_master"], "extra": parse_extra(k.get("s3_zusatzschluessel") or "")}


def tun(j):
    kdf = SCHNELL if j.get("schnell", True) else None
    if j["op"] == "neu":
        wh = []; d = D.neu(j["pfad"], j["mb"] << 20, j["name"], bund(j["kr"]), mit_wh=bool(j.get("wh")), sichern=wh.append if j.get("wh") else None, zusatz=j.get("zusatz", False), kdf=kdf)
        try:
            if j.get("quelle"): I.hineinlegen(d.fs, [os.path.join(j["quelle"], n) for n in sorted(os.listdir(j["quelle"]))])
            if j.get("fach"): f = G.anlegen(d.lw, j["fach"]["mb"] << 20, bund(j["fach"]["kr"]), None, name="Innen"); fs = I.formatieren(f, "Innen"); fs.ordner_neu(fs.wurzel, "Geheim")
        finally: d.schliessen()
        return {"wh": wh[0] if wh else ""}
    d = D.LaufwerkDatei(j["pfad"], kdf if j.get("schnell") else None)
    try:
        if not (d.entsperren(j["wh"]) if j.get("wh") else d.probieren([bund(k) for k in j["kr"]])): return None
        alle = {}
        for e in d.fs.baum(d.fs.wurzel):
            if e.eltern: alle[e.pfad] = None if e.ordner else [e.groesse, hashlib.sha256(b"".join(d.fs.strom(e))).hexdigest(), int(e.zeit)]
        return {"name": d.info["name"], "format": d.lw.format, "art": d.fs.art, "fach": d.fach, "alle": alle, "frei": d.fs.frei}
    finally: d.schliessen()


aus = []
for x in json.load(sys.stdin):
    try: aus.append({"ok": True, "r": tun(x)})
    except Exception as ex: aus.append({"ok": False, "err": f"{type(ex).__name__}: {ex}"})
print(json.dumps(aus))
