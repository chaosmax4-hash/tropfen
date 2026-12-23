"""Erzeugt tests/vectors/tropfen-vectors.json (Punkt 99): feste Prüfwerte für Nachbau-Implementierungen.
   S1 ist deterministisch (gleiche Ausgabe), S2/S3/.trpf enthalten Zufall (Nonce/Salt) – dort gilt: muss entschlüsselbar
   sein und genau den Klartext ergeben. Aufruf: python3 make_vectors39.py"""
import base64, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.append(os.path.join(HERE, "stubs_full"))
import altdatei
from tropfen.app.jobs import encode_job
from tropfen.core import filecrypt
from tropfen.core.kdf import kdf_root, kdf_root2
from tropfen.core.keys import parse_extra
from tropfen.core.s1 import parse_human_date
from tropfen.data import sync
from tropfen.data.bundle import bundle_fingerprint, bundle_make, bundle_to_json
from tropfen.version import VERSION
KRS = {
    "default": {"s1_master": "A1B2C3D4", "s2_master": "DULLUNGEN", "s3_master": "DACHADUS", "s3_zusatzschluessel": "ÖLLERS55", "kalender": None},
    "anna": {"s1_master": "Anna-S1 ÄÖÜ", "s2_master": "Kätzchen 2", "s3_master": "drei×Drei", "s3_zusatzschluessel": "hex:" + "0a" * 64,
             "kalender": {"aktiv": True, "datum": "24.12.2026"}},
}
TEXTS = ["Hallo", "Grüße aus München – ẞ und ß 😀👍🏽", "A", "line1\nline2\ttab", "日本語 текст, ελληνικά – ﬁ Ⅻ"]
def P(kr, until):
    cal = kr.get("kalender")
    return dict(until=until, master1=kr["s1_master"], master2=kr["s2_master"], master3=kr["s3_master"],
                extra3=parse_extra(kr["s3_zusatzschluessel"]), cal_active=bool(cal and cal["aktiv"]),
                cal_ts=parse_human_date(cal["datum"]) if cal and cal["aktiv"] else None, inv=False, rev=False, in_fmt="text")
def main():
    out = {"format": "tropfen-test-vectors", "version": 1, "generated_by": f"Tropfen {VERSION}", "keyrings": {}, "text": [], "files": [], "sync": []}
    alt = os.path.join(HERE, "vectors", "tropfen-vectors.json")
    altdaten = json.load(open(alt, encoding="utf-8")) if os.path.exists(alt) else {}
    # S2 der Generation 3 (Tropfen 3.0 bis 3.9.6) wird nicht mehr geschrieben – die alten Prüfwerte bleiben: jede Umsetzung
    # muss sie weiter lesen können. Neu erzeugt wird nur Generation 4 (Salt je Schlüsselbund, Bindung, 64er-Polster).
    for t in altdaten.get("text", []):
        if t["stage"] >= 2 and t.get("generation", 3) == 3: out["text"].append(dict(t, generation=3))
    for name, kr in KRS.items():
        b = bundle_make(kr["s1_master"], kr["s2_master"], kr["s3_master"], kr["s3_zusatzschluessel"])
        out["keyrings"][name] = dict(kr, fingerprint=b["fingerabdruck"],          # Feld der Datei = Prüfwert (schnell, intern)
                                     fingerprint_slow=bundle_fingerprint(kr["s1_master"], kr["s2_master"], kr["s3_master"],
                                                                         parse_extra(kr["s3_zusatzschluessel"])),   # (3.9.7, E4)
                                     bundle_json=bundle_to_json(dict(b, erstellt="2026-12-02T12:00:00")))
        for t in TEXTS:
            for st in (1, 2, 3):
                if st == 3 and t not in TEXTS[:2]: continue
                code = encode_job(dict(P(kr, st), raw=t))["code"]
                out["text"].append({"keyring": name, "stage": st, "plain": t, "code": code, "deterministic": st == 1}
                                   | ({"generation": 4} if st >= 2 else {}))
        # Zwischenwerte zum Eingrenzen von Fehlern: Wurzeln S1, S2 (Generation 4) und S2 (Generation 3)
        out["keyrings"][name]["root_s1"] = kdf_root("S1", kr["s1_master"]).hex()
        out["keyrings"][name]["root_s2"] = kdf_root2(kr["s2_master"], kr["s1_master"]).hex()
        out["keyrings"][name]["root_s2_gen3"] = kdf_root("S2", kr["s2_master"]).hex()
    T = tempfile.mkdtemp()
    # .trpf Version 1 (bis 3.9.6, ohne S1) und 2 (S1 nur als Schlüsselstrom) lassen sich nicht mehr erzeugen – die alten
    # Prüfwerte bleiben erhalten: jede Umsetzung muss sie weiter lesen können. Neu geschrieben wird nur Version 3 (echtes S1).
    for f in altdaten.get("files", []):
        if f.get("version", 1) in (1, 2): out["files"].append(dict(f, version=f.get("version", 1)))
    for name, data in (("leer.bin", b""), ("brief.txt", "Geheimer Brief ✉\n".encode() * 200), ("zufall.bin", bytes(range(256)) * 12)):
        src = os.path.join(T, name); open(src, "wb").write(data)
        for st in (2, 3):
            kr = KRS["anna"]; dst = src + f".{st}.trpf"
            with altdatei.stufe(st): filecrypt.encrypt_file(src, dst, kr["s1_master"], kr["s2_master"], kr["s3_master"], parse_extra(kr["s3_zusatzschluessel"]))
            out["files"].append({"keyring": "anna", "stage": st, "version": filecrypt.FILE_VERSION, "name": name,
                                 "plain_b64": base64.b64encode(data).decode(), "trpf_b64": base64.b64encode(open(dst, "rb").read()).decode()})
    st = {"items": {sync.item_id("Anna"): {"k": "bund", "name": "Anna", "t": 1764676800000, "dev": "0123456789abcdef", "del": False,
                                           "bund": json.loads(out["keyrings"]["anna"]["bundle_json"])}}}
    out["sync"].append({"password": "Vektor-Passwort ÄÖ", "salt_hex": bytes(range(16)).hex(), "nonce_hex": bytes(range(24)).hex(), "t": 1, "m": 8192, "p": 1,
                        "state": sync.check_state(st), "vault": sync.seal(st, "Vektor-Passwort ÄÖ", salt=bytes(range(16)), nonce=bytes(range(24)), t=1, m=8192, p=1).decode().strip(),
                        "item_id_examples": {n: sync.item_id(n) for n in ("Anna", "  Straße  Nord ", "İstanbul")}})
    # (3.9.7) Direktverbindung: Inhalt S1 → S2 → S3 aus festen Sitzungsdaten (deterministisch, byte-gleich prüfbar)
    from tropfen.core.linkkeys import LinkSession
    okm = bytes((7 * i + 3) & 255 for i in range(192))
    out["link"] = []
    for initiator in (True, False):
        for plain in (b"", "Hallo über Funk – S1 → S2 → S3".encode(), bytes(range(256)) * 3):
            aad, nonce = b"AAD|" + bytes([len(plain) & 255]), b"TLv2" + bytes(range(20))
            ct = LinkSession(okm, initiator).seal(plain, aad, nonce)
            out["link"].append({"okm_hex": okm.hex(), "initiator": initiator, "aad_hex": aad.hex(), "nonce_hex": nonce.hex(),
                                "plain_hex": plain.hex(), "ct_hex": ct.hex()})
    p = os.path.join(HERE, "vectors", "tropfen-vectors.json")
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(p, os.path.getsize(p), "Bytes,", len(out["text"]), "Texte,", len(out["files"]), "Dateien")


if __name__ == "__main__":
    main()
