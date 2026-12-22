"""Referenz Tresor (tropfen/data/tresor.py). stdin: JSON-Liste von Aufträgen, stdout: Ergebnisse."""
import base64, json, os, sys
R = os.path.abspath(__file__ + "/../../.."); sys.path.insert(0, R); sys.path.insert(1, R + "/tests/stubs_nacl")
from tropfen.data import tresor as T
from tropfen.laufwerk import kopf as K
B, U = (lambda b: base64.b64encode(b).decode()), base64.b64decode
out = []
for j in json.load(sys.stdin):
    op = j["op"]; o = j.get("ordner")
    if j.get("schnell"): T.KDF_T, T.KDF_M = 1, 8192
    try:
        if op == "alphabet": r = K.WH2_ALPHABET
        elif op == "wh2": r = [K.wh2_neu(), K.wh2_lesen(j["text"]) or "", K.wh2_aus_text(j["text"])]
        elif op == "schloss_neu": r = T._schloss_neu(j["art"], j["geheim"], j["id"], U(j["k"]))
        elif op == "schloss_auf": r = T._schloss_auf(j["s"], j["geheim"], j["id"]); r = r and B(r)
        elif op == "probe": r = T._probe(U(j["k"]), j["id"])
        elif op == "zu":                                   # eine Datei mit festem Schlüssel verpacken
            T._OFFEN.clear(); T._schreiben({"format": T.FORMAT, "v": 1, "id": j["id"], "probe": T._probe(U(j["k"]), j["id"]), "schloesser": []}, o)
            T._OFFEN[T._pfad(o)] = (j["id"], U(j["k"])); r = B(T.verpacken(j["text"].encode(), j["art"], o))
        elif op == "auf": T._OFFEN[T._pfad(o)] = (j["id"], U(j["k"])); r = T.auspacken(U(j["blob"]), j["art"], o).decode()
        out.append({"ok": True, "r": r})
    except Exception as e: out.append({"ok": False, "err": f"{type(e).__name__}: {e}"})
print(json.dumps(out))
