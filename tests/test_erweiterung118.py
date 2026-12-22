"""Punkt 118: Erweiterungen – Format, Wirkung in der App, gleiche Ergebnisse wie im Plugin (JavaScript)."""
import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
home = tempfile.mkdtemp(); os.environ.update(HOME=home, APPDATA=home, XDG_CONFIG_HOME=os.path.join(home, ".config"), TROPFEN_CONFIG=os.path.join(home, "e.json"))
from tropfen.data import erweiterungen as E
from tropfen import i18n
fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails += 1
raw = open(os.path.join(ROOT, "docs", "beispiel-erweiterung.json"), encoding="utf-8").read()
e = E.parse(raw)
ok(e["id"] == "funkrunde" and len(e["vor"]) == 1 and e["sprache"], "Beispiel-Erweiterung gültig")
cases = ["Hallo :gruss! Wir sehen uns: :treff. Ruf DL1ABC und do2xy an. :unbekannt bleibt, a:gruss auch.", "nichts", "", "Ä :gruss Ö"]
outs = [E.before_encrypt([e], c) for c in cases]
ok(outs[0].startswith("Hallo Viele Grüße aus der Funkrunde Nord! Wir sehen uns: Treffen wie immer um 20 Uhr.") and "DL1ABC (Rufzeichen)" in outs[0]
   and "do2xy (Rufzeichen)" in outs[0] and ":unbekannt" in outs[0] and "a:gruss" in outs[0], "Textbausteine + Ersetzung vor dem Verschlüsseln: " + outs[0][:90])
back = [E.after_decrypt([e], o) for o in outs]
ok("DL1ABC [Funk]" in back[0], "nach dem Entschlüsseln: Anzeige-Ersetzung")
for bad, msg in [({"format": "x"}, "keine"), ({"format": "tropfen-erweiterung", "v": 1, "id": "A B"}, "id"),
                 ({"format": "tropfen-erweiterung", "v": 1, "id": "a", "vor_verschluesseln": [{"suche": "(?<=x)y", "ersetze": ""}]}, "Rückschau"),
                 ({"format": "tropfen-erweiterung", "v": 1, "id": "a", "vor_verschluesseln": [{"suche": "(", "ersetze": ""}]}, "ungültig")]:
    try: E.parse(bad); ok(False, "abgelehnt: " + msg)
    except E.ErweiterungError as x: ok(msg.lower() in str(x).lower(), f"abgelehnt ({x})")
os.makedirs(E.folder(), exist_ok=True)
open(os.path.join(E.folder(), "funkrunde.json"), "w", encoding="utf-8").write(raw)
open(os.path.join(E.folder(), "kaputt.json"), "w").write("{")
exts, errs = E.load_all()
ok(len(exts) == 1 and len(errs) == 1, "Ordner: gültige geladen, kaputte gemeldet")
ok(i18n.available().get("nds") == "Plattdüütsch" and i18n.set_language("nds") == "nds" and i18n.t("Bereit.") == "Klor.", "Sprache aus der Erweiterung wählbar")
i18n.set_language("de")
js = os.path.join(ROOT, "discord")
if os.path.exists(os.path.join(js, "src", "erweiterungen.js")):
    src = ("import * as E from './src/erweiterungen.js'; import fs from 'fs'; const [raw, cases] = JSON.parse(fs.readFileSync(0, 'utf8'));"
           "const e = E.parse(raw); process.stdout.write(JSON.stringify(cases.map(c => [E.beforeEncrypt([e], c), E.afterDecrypt([e], E.beforeEncrypt([e], c))])));")
    r = subprocess.run(["node", "--input-type=module", "-e", src], cwd=js, input=json.dumps([raw, cases]), capture_output=True, text=True, timeout=60)
    jr = json.loads(r.stdout) if r.stdout else None
    ok(jr == [[o, b] for o, b in zip(outs, back)], "Plugin/Web (JavaScript) liefert genau dasselbe" + ("" if jr else " – " + r.stderr[:200]))
print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
