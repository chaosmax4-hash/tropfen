"""Punkt 38: Sprachen – Übersetzung (Python) und gleiche Ergebnisse wie im Plugin/Web (JavaScript, gleiche Dateien).
(3.9.7) Dazu Chinesisch und Japanisch: vollständig, nichts Deutsches übrig, gleiche Platzhalter, Zeilen und Leerzeichen am Rand;
die Browser-Erweiterung hat für jede Sprache dieselben Texte (_locales)."""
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

# (3.9.7) weitere eingebaute Sprachen: genau die Schlüssel der englischen Datei, alles übersetzt
SPRACHEN = {n[:-5]: json.load(open(os.path.join(i18n.HERE, n), encoding="utf-8")) for n in sorted(os.listdir(i18n.HERE)) if n.endswith(".json")}
ok(set(SPRACHEN) == {"en", "ja", "zh"} and all(d["format"] == "tropfen-sprache" and d["sprache"] == c for c, d in SPRACHEN.items()),
   "eingebaut: " + ", ".join(f"{c} ({d['name']})" for c, d in SPRACHEN.items()))
DEUTSCH = re.compile(r"[äöüÄÖÜß„]|\b(der|die|das|und|nicht|ist|ein|eine|mit|für|von|zu|auf|bitte|noch|kein|keine|oder|wird|im|den|dem|des|aus|"
                     r"nur|alle|wie|als|bei|nach|Datei|Schlüssel|Fehler|Stufe|Ordner|Nachricht)\b")
MEHRSPRACHIG = [k for k in EN["texte"] if "Restart Tropfen now" in k or "The language changes" in k]      # die Hinweise zum Sprachwechsel stehen absichtlich in allen Sprachen da
GLEICH = {k for k, v in EN["texte"].items() if not re.search(r"[A-Za-z]{2}", re.sub(r"\{\d+\}|Tropfen|BitLocker|Gist|ID|kbit/s|Web|Anna|Bert|DELETE", "", v))}
CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
for c in ("ja", "zh"):
    tx = SPRACHEN[c]["texte"]
    ok(list(tx) == list(EN["texte"]) and all(tx.values()), f"{c}: jeder Text übersetzt, nichts zu viel ({len(tx)})")
    schlecht = [k for k, v in tx.items() if sorted(re.findall(r"\{\d+\}", k)) != sorted(re.findall(r"\{\d+\}", v)) or EN["texte"][k].count("\n") != v.count("\n")
                or (EN["texte"][k][:1] == " ") != (v[:1] == " ") and v[:1] not in "（，、"]
    ok(not schlecht, f"{c}: gleiche Platzhalter, Zeilen und Leerzeichen am Anfang wie im Englischen {schlecht[:3]}")
    rest = [v for k, v in tx.items() if k not in MEHRSPRACHIG and DEUTSCH.search(v)]
    ok(not rest, f"{c}: nichts Deutsches übrig {rest[:3]}")
    lat = [v for k, v in tx.items() if k not in GLEICH and not CJK.search(v)]
    ok(not lat, f"{c}: nichts nur Englisches übrig {lat[:3]}")
    ok(i18n.set_language(c) == c and i18n.t("Bereit.") == tx["Bereit."] and i18n.zitat("x") == {"ja": "「x」", "zh": "“x”"}[c] and i18n.zahl(2.5) == "2.5",
       f"{c} wählbar: {i18n.t('Bereit.')} {i18n.zitat('x')}")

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
ok(i18n.set_language("nl") == "nl" and i18n.t("Bereit.") == "Klaar." and i18n.t("Abbrechen") == "Cancel", "eigene Sprache aktiv, Fehlendes steht auf Englisch da")
ok(i18n.set_language("xx") == "de", "unbekannte Sprache -> Deutsch")
os.environ["LANG"] = "en_GB.UTF-8"; os.environ.pop("LC_ALL", None); os.environ.pop("LC_MESSAGES", None)
if sys.platform.startswith("linux"):
    ok(i18n.set_language("auto") == "en", "automatisch wie das System (LANG=en_GB)")
    for v, soll in (("zh_CN.UTF-8", "zh"), ("ja_JP.UTF-8", "ja"), ("de_AT.UTF-8", "de"), ("fr_FR.UTF-8", "en"), ("C.UTF-8", "de")):
        os.environ["LANG"] = v
        ok(i18n.set_language("auto") == soll, f"LANG={v} -> {i18n.LANG}")

# genaueres Muster gewinnt (mehr fester Text), egal in welcher Reihenfolge die Datei sie hat
SPEZ = {"Partition {0} auf Datenträger {1}": "Partition {0} on disk {1}",
        "Partition {0} auf Datenträger {1} ist wieder ein normales Laufwerk ({2}:)": "Partition {0} on disk {1} is normal again ({2}:)"}
_neu = i18n._compile(SPEZ)
_alt = (i18n.LANG, i18n._TAB, i18n._PAT, i18n._PREF, i18n._WORT, i18n._GLEICH)
i18n.LANG, i18n._TAB, i18n._PAT, i18n._PREF, i18n._WORT, i18n._GLEICH = "xy", *_neu; i18n._CACHE.clear()
ok(i18n.t("Partition 2 auf Datenträger 5 ist wieder ein normales Laufwerk (G:)") == "Partition 2 on disk 5 is normal again (G:)"
   and i18n.t("Partition 2 auf Datenträger 5") == "Partition 2 on disk 5", "genaueres Übersetzungsmuster gewinnt vor dem kürzeren")
i18n.LANG, i18n._TAB, i18n._PAT, i18n._PREF, i18n._WORT, i18n._GLEICH = _alt; i18n._CACHE.clear()

# (3.9.7) Meldungen aus mehreren Teilen: „Titel: Meldung“ und zwei Sätze hintereinander werden ganz übersetzt
TEILE = {
    "Verschlüsseln: OFDM: Abtastrate sr muss für Profil P2 zwischen 12000 und 384000 liegen (jetzt 8000) – üblich: 48000.":
        "Encrypt: OFDM: sample rate sr must be between 12000 and 384000 for profile P2 (now 8000) – usual: 48000.",
    "Neuer Schlüsselbund: „carla“ gibt es schon – bitte einen anderen Namen nehmen.": "New keyring: “carla” already exists – please choose another name.",
    "Passt zum Schlüsselbund „Carla“ – er ist jetzt ausgewählt. Entschlüsselt, alle Prüfungen in Ordnung (S3).":
        "Fits the keyring “Carla” – it is now selected. Decrypted, all checks passed (S3).",
    "Schlüsselbund geladen: „Ben“. Achtung: Bitte warten – es läuft noch ein Vorgang (oder „Abbrechen“).":
        "Keyring loaded: “Ben”. Warning: Please wait – an operation is still running (or “Cancel”).",
    "Anna: Ja": "Anna: Ja", "Anna: Abbrechen": "Anna: Abbrechen", "Hallo. Bitte warten.": "Hallo. Bitte warten.",     # fremder Inhalt bleibt
    "Bericht. Fertig: 3.pdf": "Bericht. Fertig: 3.pdf"}
i18n.set_language("en")
falsch = [(a, i18n.t(a), b) for a, b in TEILE.items() if i18n.t(a) != b]
ok(not falsch, f"Meldungen aus mehreren Teilen ganz übersetzt, fremder Inhalt unangetastet {falsch[:2]}")
i18n.set_language("zh")
ok(not re.search("[a-zäöü]{3}", i18n.t(list(TEILE)[2]).replace("Carla", "")) and "。 " not in i18n.t(list(TEILE)[2]), f"… auch auf Chinesisch: {i18n.t(list(TEILE)[2])}")
i18n.set_language("de")

# gleiche Ergebnisse in JavaScript (discord/src/i18n.js) – nur im Gesamt-Repo
js_dir = os.path.join(ROOT, "discord")
if os.path.exists(os.path.join(js_dir, "src", "i18n.js")) and os.path.exists(os.path.join(js_dir, "node_modules")):
    lang = os.path.join(js_dir, "src", "lang")
    ok({n for n in os.listdir(lang) if n.endswith(".json")} == {c + ".json" for c in SPRACHEN} and
       all(json.load(open(os.path.join(lang, c + ".json"), encoding="utf-8")) == d for c, d in SPRACHEN.items()), "Plugin/Web benutzen dieselben Sprachdateien wie die App")
    sample = list(cases) + list(TEILE) + [k.replace("{0}", "X Y").replace("{1}", "7").replace("{2}", "z") for k in list(EN["texte"])[::7]]
    # wie im fertigen Plugin: Modul aus build-sprachen.mjs, deutsche Texte nur einmal, wieder zusammengesetzt von src/lang/index.js
    src = ("import {pick, BUILTIN} from './src/i18n.js'; import {modul} from './build-sprachen.mjs'; import fs from 'fs';"
           "const u = s => 'data:text/javascript,' + encodeURIComponent(s), sp = u(modul(process.cwd()));"
           "await import(u(fs.readFileSync('src/lang/index.js','utf8').replace('../i18n.js', new URL('file://' + process.cwd() + '/src/i18n.js')).replace('tropfen:sprachen', sp)));"
           "const s=JSON.parse(fs.readFileSync(0,'utf8')), o={};"
           "for (const c of Object.keys(BUILTIN)) { const t=pick(c); o[c]=s.map(t); }"
           "o.nl=s.map(pick('nl','',{nl:{format:'tropfen-sprache',v:1,sprache:'nl',name:'N',texte:{'Bereit.':'Klaar.'}}}));"
           "o.wahl=['zh-TW','ja','de-AT','fr-FR','en-US',''].map(x=>pick('auto',x).lang);"
           "process.stdout.write(JSON.stringify(o));")
    try:
        r = subprocess.run(["node", "--input-type=module", "-e", src], cwd=js_dir,
                           input=json.dumps(sample), capture_output=True, text=True, timeout=60)
        jsr = json.loads(r.stdout or "{}")
        ok(set(jsr) == set(SPRACHEN) | {"nl", "wahl"}, "JavaScript kennt dieselben Sprachen " + r.stderr[-300:])
        for c in SPRACHEN:
            i18n.set_language(c)
            diff = [(a, b, i18n.t(a)) for a, b in zip(sample, jsr[c]) if b != i18n.t(a)]
            ok(not diff, f"{c}: JavaScript übersetzt {len(sample)} Proben genauso wie Python " + repr(diff[:2]))
        ok(jsr["nl"][0] == "Klaar." and "Cancel" in jsr["nl"][4], f"JavaScript: eigene Sprachdatei, Fehlendes auf Englisch ({jsr['nl'][4]!r})")
        ok(jsr["wahl"] == ["zh", "ja", "de", "en", "en", "de"], f"JavaScript: automatische Wahl {jsr['wahl']}")
        i18n.set_language("en")
        src2 = ("import {createT} from './src/i18n.js';"
                "const t=createT({format:'tropfen-sprache',v:1,sprache:'xy',name:'X',texte:%s});"
                "process.stdout.write(JSON.stringify([t('Partition 2 auf Datenträger 5 ist wieder ein normales Laufwerk (G:)'),"
                "t('Partition 2 auf Datenträger 5')]));" % json.dumps(SPEZ, ensure_ascii=False))
        r2 = subprocess.run(["node", "--input-type=module", "-e", src2], cwd=js_dir, capture_output=True, text=True, timeout=60)
        ok(json.loads(r2.stdout or "[]") == ["Partition 2 on disk 5 is normal again (G:)", "Partition 2 on disk 5"],
           "JavaScript: genaueres Übersetzungsmuster gewinnt ebenso " + (r2.stderr[-200:] if r2.returncode else ""))
    except Exception as e:
        print("SKIP JS-Vergleich:", e)

# Browser-Erweiterung: Texte außerhalb des Fensters (Beschreibung, Rechtsklick, Schloss) in jeder Sprache
ext = os.path.join(js_dir, "ext-src")
if os.path.isdir(ext):
    loc = {n: json.load(open(os.path.join(ext, "_locales", n, "messages.json"), encoding="utf-8")) for n in sorted(os.listdir(os.path.join(ext, "_locales")))}
    man = open(os.path.join(ext, "manifest.json"), encoding="utf-8").read()
    benutzt = set(re.findall(r"__MSG_(\w+)__", man)) | set(re.findall(r"""(?:getMessage|\bT)\("(\w+)"\)""", "".join(
        open(os.path.join(ext, f), encoding="utf-8").read() for f in ("content.js", "background.js"))))
    ok(set(loc) == {"de", "en", "ja", "zh_CN"} and json.loads(man)["default_locale"] == "en" and all(set(m) == benutzt and all(x["message"] for x in m.values()) for m in loc.values()),
       f"Erweiterung: {', '.join(loc)} haben alle {len(benutzt)} benutzten Texte")
    ok(all(len(m["beschreibung"]["message"]) <= 132 for m in loc.values()), "Erweiterung: Beschreibung höchstens 132 Zeichen (Grenze der Läden)")
    fertig = os.path.join(ROOT, "browser-extension", "_locales")
    ok(all(json.load(open(os.path.join(fertig, n, "messages.json"), encoding="utf-8")) == m for n, m in loc.items()) and set(os.listdir(fertig)) == set(loc), "Erweiterung: gebaute Fassung hat dieselben Texte")
print("ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
