"""Hilfe (3.9.7): App, Discord-Plugin, Web-App und Browser-Erweiterung zeigen denselben Text; Deutsch, Englisch, Chinesisch und
   Japanisch haben dieselben Kapitel; jeder genannte Knopf heißt in der App wirklich so. Aufruf: python3 test_hilfe_js.py"""
import importlib, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, ".."); sys.path.insert(0, ROOT)
from tropfen.gui.help import art, stuecke

fails = 0
def check(ok, name, mehr=""):
    global fails
    print(("OK    " if ok else "FEHLER"), name, "" if ok else mehr)
    if not ok: fails += 1

r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "hilfe_js.py"), "--pruefen"], capture_output=True, text=True)
check(r.returncode == 0, "Plugin, Web-App und Browser-Erweiterung: Hilfe wie in der App", (r.stdout or r.stderr).strip())

HILFE = {k: importlib.import_module("tropfen.gui." + m).HELP_TEXT.strip("\n").split("\n")
         for k, m in {"de": "help", "en": "help_en", "zh": "help_zh", "ja": "help_ja"}.items()}
kapitel = lambda z: re.match(r"\d+(?=\. )", z).group(0) if art(z) == "h2" else ""
de = HILFE["de"]
nummern = [kapitel(z) for z in de if art(z) == "h2"]
check(nummern == [str(i) for i in range(1, 26)] and sum(art(z) == "part" for z in de) == 5, "25 Kapitel in fünf Teilen, fortlaufend gezählt")
for k, zeilen in HILFE.items():
    check(not [z for z in zeilen if art(z) == "" and "".join(s[0] for s in stuecke(z)) != z.strip()], f"{k}: beim Aufbereiten geht kein Text verloren")
    ziele = [s[2] for z in zeilen for s in stuecke(z) if art(z) == "" and s[2]]
    check(ziele and all(x in nummern for x in ziele), f"{k}: Verweise führen zu vorhandenen Kapiteln", ziele)
    if k == "de": continue
    # gleicher Aufbau Zeile für Zeile: Überschrift, Aufzählung, Schritt, Befehl oder Absatz
    form = lambda z: (art(z), kapitel(z), re.match(r"\s*(•|\d+\)|)", z).group(1))
    a, b = [form(z) for z in de], [form(z) for z in zeilen]
    if a != b:
        i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        check(False, f"{k}: gleicher Aufbau wie die deutsche Hilfe", f"\n   Zeile {i}: {de[i:i + 1]} / {zeilen[i:i + 1]}")
    else: check(True, f"{k}: gleicher Aufbau wie die deutsche Hilfe ({len(b)} Zeilen)")

# Was in Anführungszeichen steht, ist ein Knopf, eine Seite oder (ein Stück) einer Meldung der App – oder eines der bekannten fremden Wörter
texte = {k: json.load(open(os.path.join(ROOT, "tropfen", "i18n", k + ".json"), encoding="utf-8"))["texte"] for k in ("en", "zh", "ja")}
glatt = lambda s: re.sub(r"\s*[…:：?？]+\s*$", "", s.replace("", "").strip()).lower()
APP = {k: {glatt(x) for x in v} for k, v in {"de": texte["en"], **{k: v.values() for k, v in texte.items()}}.items()}
FREMD = re.compile(r"(--[a-z]+|:\w+|\d+bit|tropfen .*|python .*|sudo .*|[\w.-]+\.\w+|CABLE Output|BlackHole|S1 \+ S2|Browser-Erweiterung)$")   # Befehle, Dateien, Namen
ANDERE = {                                                                                                   # Windows, Browser, Handy, andere Programme
    "de": "Skripte|Schnellaktionen|Dienste|als Datei|Weitere Optionen anzeigen|aus dieser Quelle installieren|Zum Startbildschirm hinzufügen|"
          "Entpackte Erweiterung laden|Weitere Informationen|Trotzdem ausführen|App nicht installiert|Datenträger formatieren?|Stereomix",
    "en": "Scripts|Quick Actions|Services|as a file|Show more options|install from this source|Add to home screen|Load unpacked|More info|Run anyway|"
          "App not installed|Format disk?|Stereo mix",
    "zh": "脚本|快速操作|服务|作为文件|显示更多选项|安装来自此来源的应用|添加到主屏幕|加载已解压的扩展程序|更多信息|仍要运行|未安装应用|是否格式化磁盘？|立体声混音",
    "ja": "スクリプト|クイックアクション|サービス|ファイルとして|その他のオプションを表示|この提供元のアプリを許可|ホーム画面に追加|パッケージ化されていない拡張機能を読み込む|"
          "詳細情報|実行|アプリはインストールされていません|ディスクをフォーマットしますか？|ステレオミキサー"}
ZITAT = {"de": r"„([^“]+)“", "en": r"“([^”]+)”", "zh": r"“([^”]+)”", "ja": r"「([^」]+)」"}
for k, zeilen in HILFE.items():
    text, unbekannt = "\n".join(z for z in zeilen if art(z) == ""), []
    for q in dict.fromkeys(re.findall(ZITAT[k], text)):
        if q in ANDERE[k].split("|") or FREMD.match(q): continue
        teile = [glatt(t) for t in re.split(r"→|(?<=[^\d\s])[:：] ?", q) if t.strip()]                          # „Mehr → Kopf-Sicherung…“, „Verschlüsseln als: Ton-Datei“
        if all(t in APP[k] for t in teile): continue
        stueck = re.compile(".*?".join(re.escape(t.strip()) for t in glatt(q).split("…")))
        if len(q) >= (2 if k in ("zh", "ja") else 3) and any(stueck.search(x) for x in APP[k]): continue
        unbekannt.append(q)
    check(not unbekannt, f"{k}: alle genannten Knöpfe und Meldungen gibt es wirklich", unbekannt)
# Kapitel 3 nennt jedes Tastenkürzel mit genau den Wörtern der App (tropfen/gui/tasten.py)
from tropfen import i18n
from tropfen.gui import tasten
for k, zeilen in HILFE.items():
    i18n.set_language(k); tafel = {re.split(r"\s{2,}", z.strip(" |"), maxsplit=1)[0]: re.split(r"\s{2,}", z.strip(" |"), maxsplit=1)[-1] for z in zeilen if art(z) == "code"}
    soll = {i18n.t(a): re.split("[:：]", i18n.t(b))[0] for a, b in tasten.zeilen()}
    check(all(tafel.get(a) == b for a, b in soll.items()), f"{k}: alle {len(soll)} Tastenkürzel stehen in der Hilfe", [a for a, b in soll.items() if tafel.get(a) != b])
i18n.set_language("de")
print("\nHILFE:", "ALLES OK" if not fails else f"{fails} FEHLER"); sys.exit(1 if fails else 0)
