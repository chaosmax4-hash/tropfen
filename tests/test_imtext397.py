"""3.9.7: „Tropfen“ im Menü über markiertem Text (tropfen/app/imtext.py; das Fenster dazu ist ImText.java und wird im Nachbau eines Handys geprüft)."""
import json, os, shutil, sys, tempfile, types
HERE = os.path.dirname(os.path.abspath(__file__)); WURZEL = os.path.join(HERE, ".."); sys.path[:0] = [WURZEL, os.path.join(WURZEL, "android", "app", "src", "main", "python")]
D = tempfile.mkdtemp(prefix="im397-"); os.environ["TROPFEN_CONFIG"] = os.path.join(D, "einstellungen.json")
from tropfen.data.config import load_config, save_config
save_config({"sprache": "de", "s3_standard": True, "until": 3}); from tropfen import i18n; i18n.set_language("de")
from tropfen.app import imtext as I
from tropfen.app.jobs import encode_job
from tropfen.data import kontakte, signaturen, tresor
from tropfen.core import angaben
fails = 0
def ok(c, was):
    global fails
    print(("PASS " if c else "FAIL ") + was, flush=True); fails += not c
A = lambda was, text, name="", nur=False: I.auftrag(was, text, name, nur)
r = A("lage", "Bis morgen um acht!"); ok(r["tun"] == "nichts" and "noch keinen eigenen Schlüsselbund" in r["satz"] and r["texte"]["zu"] == "Schließen", "ohne eigenen Schlüsselbund: sagt es, statt mit den bekannten Schlüsseln zu verschlüsseln")
W = lambda n: (f"Anfang-{n}-Qz7!kT2#vLp9", f"Mitte-{n}-Rw4$hN8%xJd3", f"Ende-{n}-Mb6&yC1*sGf5", f"Zusatz-{n}-Vt0?zK9+aHe2")
kontakte.save("Anna", *W("a")); kontakte.save("Ben", *W("b")); kontakte.save("Schwach", "hallo", "hallo1", "hallo2", ""); c = load_config(); c["bund_name"] = "Ben"; save_config(c)
r = A("lage", "Bis morgen um acht!"); ok(r["tun"] == "schreiben" and r["namen"][r["gewaehlt"]] == "Ben" and dict(zip(r["namen"], r["schwach"])) == {"Anna": False, "Ben": False, "Schwach": True}, "eigener Text: der zuletzt benutzte Schlüsselbund ist gewählt, ein schwacher gekennzeichnet")
r = A("lage", "Bis morgen um acht!", nur=True); ok(r["tun"] == "nichts" and "kein Tropfen-Code" in r["satz"], "gewöhnlicher Text, den man nur lesen kann: erklärt, wo es geht")
code = A("schreiben", "Bis morgen um acht!\nÄÖÜ 😀", "Anna")["text"]; ok(A("lage", code, nur=True)["tun"] == "lesen", "das Ergebnis ist ein Code"); r = A("lesen", code); ok(r.get("text") == "Bis morgen um acht!\nÄÖÜ 😀" and "Schlüsselbund: Anna" in r["satz"], "und wird gelesen, auch wenn gerade Ben gewählt ist")
ok(A("lesen", code.upper())["text"].startswith("Bis morgen"), "auch groß geschrieben"); r = A("lesen", code[:-9]); ok("fehler" in r and r["fehler"] and "Traceback" not in r["fehler"], f"abgeschnitten: {r.get('fehler', '')[:70]}")
signaturen.anlegen(); r = A("lesen", A("schreiben", "unterschrieben", "Ben")["text"]); ok(r["text"] == "unterschrieben" and "unterschrieben" in r["satz"], f"mit Unterschrift: {r['satz'].splitlines()[-1][:60]}")
d = dict(kontakte.alle())["Anna"]; p = I._job("nur einmal", in_fmt="text", until=3, master1=d["s1_master"], master2=d["s2_master"], master3=d["s3_master"], extra3=d["extra"], zusatz=1, unterschrift=None, angaben=angaben.neu(0, True))
e1 = encode_job(p)["code"]; r1, r2 = A("lesen", e1), A("lesen", e1); ok(r1.get("text") == "nur einmal" and "nur für einmal" in r1["satz"] and "fehler" in r2 and "text" not in r2, "Nachricht für einmal: beim zweiten Mal nicht mehr – auch nicht über den Umweg")
c = load_config(); c["until"], c["zusatz_schichten"] = 1, 2; save_config(c); r = A("schreiben", "nie nur S1", "Anna"); ok(A("lesen", r["text"])["text"] == "nie nur S1" and "getarnt" not in A("lesen", r["text"])["satz"], "nie nur mit S1, und mit neun Zusatz-Schichten"); ok("fehler" in A("schreiben", "x", "Gibtsnicht") and "fehler" not in A("lage", "x" * 99999) and A("lage", "x" * 100001)["tun"] == "nichts", "unbekannter Schlüsselbund und zu viel Text")
# gesperrt
PW = "Vx7-qLm2-Tz9k-Rw4p-Hb6s"; tresor.einrichten(passwort=PW); tresor.sperren(); ok(A("lage", code)["tun"] == "auf" and A("lage", "Hallo du")["tun"] == "auf" and "fehler" in A("lesen", code) and "fehler" in A("schreiben", "x", "Anna"), "mit Passwort gesperrt: öffnet Tropfen, liest nichts und verschlüsselt nichts")
tresor.oeffnen(PW); ok(A("lesen", code)["text"].startswith("Bis morgen"), "entsperrt: geht wieder")
sys.modules["tropfen.gui.app"] = types.SimpleNamespace(CURRENT=types.SimpleNamespace(wache=types.SimpleNamespace(zu=True))); ok(A("lage", code)["tun"] == "auf", "Hauptfenster gesperrt: auch hier zu"); del sys.modules["tropfen.gui.app"]
from tropfen_android import main as H
r = json.loads(H.im_text(json.dumps(dict(files=D, cache=os.path.join(D, "cache"))), "lesen", code)); ok(r.get("text", "").startswith("Bis morgen"), "über den Weg von Android, ohne dass das Hauptfenster je offen war")
shutil.rmtree(D, ignore_errors=True); print("ALLE OK" if not fails else f"{fails} FEHLER"); sys.exit(fails > 0)
