#!/usr/bin/env python3
"""(3.9.7) Vorsichtige Passwort-Stärke: typische schwache Passwörter zählen wenig, Zufälliges viel; die JS-Fassung
(discord/src/staerke.js – Plugin, Web-App, Erweiterung) rechnet genau dasselbe; die JS-Listen sind aktuell."""
import json, os, random, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
from tropfen.core.keys import estimate_bits, generate_secret, strength_text
from tropfen.core.staerke import schaetzen
fails = 0


def ok(c, n):
    global fails
    print(("PASS " if c else "FAIL ") + n); fails += not c


SCHWACH = ["Passwort1!", "hallo", "Tr0pfen!2026", "qwertz123", "aaaaaaaaaaaa", "p@ssw0rd", "A1B2C3D4", "DULLUNGEN",
           "24.12.1990", "Sommer2026!", "ichliebedich", "123456789", "Schalke04", "asdfghjkl", "Passw0rd!"]
ok(all(schaetzen(p) < 40 for p in SCHWACH), "typische Passwörter < 40 Bit: " + ", ".join(f"{p}={schaetzen(p):.0f}" for p in SCHWACH))
ok(30 < schaetzen("correct horse battery staple") < 80, f"vier Wörter: schwach, nicht stark ({schaetzen('correct horse battery staple'):.0f})")
ok(schaetzen("k#9Lq2!vX7@pZ4&mR1^w") > 90, f"20 zufällige Zeichen: hoch ({schaetzen('k#9Lq2!vX7@pZ4&mR1^w'):.0f})")
ok(schaetzen("Donaudampfschifffahrtsgesellschaft") < 70, "lange zusammengesetzte Wörter zählen als Wörter")
ok(estimate_bits("AAAAA-AAAAA") < 30 and estimate_bits(generate_secret(9), generated=True) > 260, "gewürfelt: exakt; nur ähnlich aussehend: geschätzt")
ok(strength_text(schaetzen("Passwort1!"))[1] == "err", "Anzeige: „Passwort1!“ ist rot (sehr schwach)")
# Python = JS
random.seed(397)
proben = SCHWACH + ["correct horse battery staple", "k#9Lq2!vX7@pZ4&mR1^w", "Donaudampfschifffahrtsgesellschaft", "Ich mag Kekse und Tee",
                    "ÄÖÜ äöü ß ẞ", "İstanbul", "Σίσυφος", "日本語のパスワード", "", " ", "x", generate_secret(6), "2026-12-24", "1.5.26", "Hallo!Welt"]
zeichen = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*-_.äöüß "
proben += ["".join(random.choice(zeichen) for _ in range(random.randint(1, 24))) for _ in range(300)]
js = subprocess.run(["node", "-e", "import('./src/staerke.js').then(m => { const p = JSON.parse(require('fs').readFileSync(0, 'utf8')); "
                     "process.stdout.write(JSON.stringify(p.map(x => [m.schaetzen(x), m.estimateBits(x), m.strengthText(m.schaetzen(x))[0]]))); })"],
                    cwd=os.path.join(ROOT, "discord"), input=json.dumps(proben), capture_output=True, text=True)
try:
    jsw = json.loads(js.stdout)
except ValueError:
    jsw = []
    print(js.stderr[-500:])
anders = [(p, schaetzen(p), w[0]) for p, w in zip(proben, jsw) if abs(schaetzen(p) - w[0]) > 0.011
          or strength_text(schaetzen(p))[0] != w[2] or abs(estimate_bits(p) - w[1]) > 0.011]
ok(len(jsw) == len(proben) and not anders, f"JS rechnet wie Python ({len(proben)} Proben)" + (f" – anders: {anders[:3]}" if anders else ""))
import staerke_js
ok(open(os.path.join(ROOT, "discord", "src", "staerke_listen.js"), encoding="utf-8").read() == staerke_js.text(),
   "discord/src/staerke_listen.js ist aktuell (tools/staerke_js.py)")
print("\nALLE OK" if not fails else f"\n{fails} FEHLER"); sys.exit(1 if fails else 0)
