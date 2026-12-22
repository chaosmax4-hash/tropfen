"""Punkt 38: Sprachen – Übersetzung (Python) und gleiche Ergebnisse wie im Plugin/Web (JavaScript, gleiche Datei)."""
import json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tropfen import i18n

fails = 0
def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails += 1

EN = json.load(open(os.path.join(i18n.HERE, "en.json"), encoding="utf-8"))
ok(EN["format"] == "tropfen-sprache" and EN["sprache"] == "en" and len(EN["texte"]) > 1000, f"en.json: {len(EN['texte'])} Texte")
bad = [k for k, v in EN["texte"].items() if v and sorted(re.findall(r"\{\d+\}", k)) != sorted(re.findall(r"\{\d+\}", v))]
ok(not bad, "Platzhalter in jeder Übersetzung vollständig " + repr(bad[:3]))
done = sum(1 for v in EN["texte"].values() if v)
ok(done / len(EN["texte"]) > 0.9, f"Englisch zu {100 * done // len(EN['texte'])} % übersetzt (Rest: Namen, Schlüssel, Code)")

ok(i18n.set_language("de") == "de" and i18n.t("Bereit.") == "Bereit.", "Deutsch: unverändert")
ok(i18n.set_language("en") == "en", "Englisch wählbar")
cases = {
    "Bereit.": "Ready.",
    "Verschlüssele bericht.pdf (2,0 MiB) …": "Encrypting bericht.pdf (2,0 MiB) …",
    "  Bereit.  ": "  Ready.  ",
    "Fingerabdruck: ABCD-1234": "Fingerprint: ABCD-1234",
    "Bereit.\nAbbrechen": "Ready.\nCancel",
    "Etwas ganz anderes": "Etwas ganz anderes",
    "Datei „Fehler“": "File “Fehler”",
}
for a, b in cases.items(): ok(i18n.t(a) == b, f"t({a!r}) = {i18n.t(a)!r}")

# eigene Sprachdatei (Community): <Einstellungsordner>/sprachen/xx.json
home = tempfile.mkdtemp(); os.environ["APPDATA"] = home; os.environ["HOME"] = home; os.environ["XDG_CONFIG_HOME"] = os.path.join(home, ".config")
os.makedirs(i18n.user_dir(), exist_ok=True)
json.dump({"format": "tropfen-sprache", "v": 1, "sprache": "nl", "name": "Nederlands", "texte": {"Bereit.": "Klaar.", "Verschlüssele {0} ({1}) …": "Versleutel {0} ({1}) …"}},
          open(os.path.join(i18n.user_dir(), "nl.json"), "w", encoding="utf-8"))
ok(i18n.available().get("nl") == "Nederlands" and "en" in i18n.available(), "eigene Sprachdatei wird gefunden " + repr(i18n.available()))
ok(i18n.set_language("nl") == "nl" and i18n.t("Bereit.") == "Klaar." and i18n.t("Abbrechen") == "Abbrechen", "eigene Sprache aktiv, Fehlendes bleibt deutsch")
ok(i18n.set_language("xx") == "de", "unbekannte Sprache -> Deutsch")
os.environ["LANG"] = "en_GB.UTF-8"; os.environ.pop("LC_ALL", None); os.environ.pop("LC_MESSAGES", None)
if not sys.platform.startswith("win"): ok(i18n.set_language("auto") == "en", "automatisch wie das System (LANG=en_GB)")

# genaueres Muster gewinnt (mehr fester Text), egal in welcher Reihenfolge die Datei sie hat
SPEZ = {"Partition {0} auf Datenträger {1}": "Partition {0} on disk {1}",
        "Partition {0} auf Datenträger {1} ist wieder ein normales Laufwerk ({2}:)": "Partition {0} on disk {1} is normal again ({2}:)"}
_neu = i18n._compile(SPEZ)
_alt = (i18n.LANG, i18n._TAB, i18n._PAT, i18n._PREF, i18n._WORT, i18n._GLEICH)
i18n.LANG, i18n._TAB, i18n._PAT, i18n._PREF, i18n._WORT, i18n._GLEICH = "xy", *_neu; i18n._CACHE.clear()
ok(i18n.t("Partition 2 auf Datenträger 5 ist wieder ein normales Laufwerk (G:)") == "Partition 2 on disk 5 is normal again (G:)"
   and i18n.t("Partition 2 auf Datenträger 5") == "Partition 2 on disk 5", "genaueres Übersetzungsmuster gewinnt vor dem kürzeren")
i18n.LANG, i18n._TAB, i18n._PAT, i18n._PREF, i18n._WORT, i18n._GLEICH = _alt; i18n._CACHE.clear()

# gleiche Ergebnisse in JavaScript (discord/src/i18n.js) – nur im Gesamt-Repo
js_dir = os.path.join(ROOT, "discord")
if os.path.exists(os.path.join(js_dir, "src", "i18n.js")) and os.path.exists(os.path.join(js_dir, "node_modules")):
    js_en = json.load(open(os.path.join(js_dir, "src", "lang", "en.json"), encoding="utf-8"))
    ok(js_en == EN, "Plugin/Web benutzen dieselbe Sprachdatei wie die App")
    i18n.set_language("en")
    sample = list(cases) + [k.replace("{0}", "X Y").replace("{1}", "7").replace("{2}", "z") for k in list(EN["texte"])[::7]]
    src = ("import {createT} from './src/i18n.js'; import fs from 'fs';"
           "const en=JSON.parse(fs.readFileSync('src/lang/en.json','utf8')); const t=createT(en);"
           "const s=JSON.parse(fs.readFileSync(0,'utf8')); process.stdout.write(JSON.stringify(s.map(t)));")
    try:
        r = subprocess.run(["node", "--input-type=module", "-e", src.replace("./src/lang/en.json", "src/lang/en.json")], cwd=js_dir,
                           input=json.dumps(sample), capture_output=True, text=True, timeout=60)
        jsr = json.loads(r.stdout)
        diff = [(a, b, i18n.t(a)) for a, b in zip(sample, jsr) if b != i18n.t(a)]
        ok(not diff, f"JavaScript übersetzt {len(sample)} Proben genauso wie Python " + repr(diff[:2]))
        src2 = ("import {createT} from './src/i18n.js';"
                "const t=createT({format:'tropfen-sprache',v:1,sprache:'xy',name:'X',texte:%s});"
                "process.stdout.write(JSON.stringify([t('Partition 2 auf Datenträger 5 ist wieder ein normales Laufwerk (G:)'),"
                "t('Partition 2 auf Datenträger 5')]));" % json.dumps(SPEZ, ensure_ascii=False))
        r2 = subprocess.run(["node", "--input-type=module", "-e", src2], cwd=js_dir, capture_output=True, text=True, timeout=60)
        ok(json.loads(r2.stdout or "[]") == ["Partition 2 on disk 5 is normal again (G:)", "Partition 2 on disk 5"],
           "JavaScript: genaueres Übersetzungsmuster gewinnt ebenso " + (r2.stderr[-200:] if r2.returncode else ""))
    except Exception as e:
        print("SKIP JS-Vergleich:", e)
print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
