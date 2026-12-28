"""Direkt in anderen Apps, einmal ganz durch: Schlüsselbund anlegen; eine Probe-App gibt markierten Text hin wie ein fremdes Eingabefeld und zeigt, was zurückkommt;
den Code wieder lesen; dasselbe mit der Kachel „Kopierter Text“ und der Zwischenablage."""
import json, os, re, shlex, subprocess, sys, time
sys.path.insert(0, os.path.join("android", "ci")); from finger import adb                  # noqa: E402
OUT = sys.argv[1]; EN = json.load(open("tropfen/i18n/en.json", encoding="utf-8"))["texte"]; nr = [0]; PKG = "de.tropfen.app"; schlecht = []


def foto(n):
    nr[0] += 1; b = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout
    open(os.path.join(OUT, f"t{nr[0]:02d}-{n}.png"), "wb").write(b)


def da():
    adb("shell", "rm", "-f", "/sdcard/u.xml"); adb("shell", "uiautomator", "dump", "/sdcard/u.xml"); x = adb("shell", "cat", "/sdcard/u.xml"); aus = []
    for k in re.findall(r"<node [^>]*>", x):
        g = lambda n: (re.search(rf' {n}="([^"]*)"', k) or [0, ""])[1]; b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', k)
        if b and g("text"): aus.append((g("text"), (int(b[1]) + int(b[3])) // 2, (int(b[2]) + int(b[4])) // 2))
    return aus


def felder():
    """Eingabefelder: (Inhalt, x, y)"""
    adb("shell", "rm", "-f", "/sdcard/u.xml"); adb("shell", "uiautomator", "dump", "/sdcard/u.xml"); aus = []
    for k in re.findall(r"<node [^>]*>", adb("shell", "cat", "/sdcard/u.xml")):
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', k)
        if b and 'class="android.widget.EditText"' in k: aus.append(((re.search(r' text="([^"]*)"', k) or [0, ""])[1], (int(b[1]) + int(b[3])) // 2, (int(b[2]) + int(b[4])) // 2, "focused" if 'focused="true"' in k else ""))
    return aus


def worte(*soll): return {s for x in soll for s in (x, EN.get(x, x))}
def warte(passt, zeit=40):
    ende = time.time() + zeit
    while time.time() < ende:
        d = da(); w = next((k for k in d if k[0] == "Wait"), None)
        if w and any("isn't responding" in k[0] or "isn&#39;t responding" in k[0] or "keeps stopping" in k[0] for k in d): print("     (System: ", d[0][0], "- Wait)", flush=True); adb("shell", "input", "tap", str(w[1]), str(w[2])); time.sleep(3); ende += 10; continue
        k = next((k for k in d if passt(k[0])), None)
        if k: return k
        time.sleep(1)
    return None


def tipp(*soll, zeit=20, danach=1.5):
    w = worte(*soll); k = warte(lambda t: t.strip() in w, zeit)
    if k: adb("shell", "input", "tap", str(k[1]), str(k[2])); time.sleep(danach)
    print("getippt:" if k else "NICHT DA:", soll, k and k[1:], flush=True); return bool(k)


def ok(c, was):
    foto(re.sub(r"\W+", "-", was)[:28]); print("OK  " if c else "FEHLER", was, flush=True)
    if not c: schlecht.append(was); print("   da:", " | ".join(k[0][:40] for k in da())[:900], flush=True)


def probe(text, lesen=False):
    adb("shell", "am", "force-stop", "de.tropfen.probe"); adb("shell", f"am start -n de.tropfen.probe/.Probe --es text {shlex.quote(text)} --ez lesen {str(lesen).lower()}")


adb("shell", "am", "force-stop", PKG); time.sleep(1); adb("shell", "am", "start", "-W", "-n", f"{PKG}/.MainActivity"); time.sleep(20); tipp("Entsperren", zeit=6)
for _ in range(6):                                                 # erster Start: Willkommen und die Frage nach dem Dateizugriff
    if warte(lambda t: t in worte("Schlüssel"), 2) and not warte(lambda t: t in worte("Später", "Nein"), 2): break
    tipp("Nein", zeit=2) or tipp("Später", zeit=2) or adb("shell", "input", "swipe", "160", "450", "160", "200", "300")
for _ in range(8):                                                 # der erste Tipp kommt manchmal, bevor die Seite zuhört
    if warte(lambda t: t in worte("Neuer Schlüsselbund…"), 3): break
    tipp("Schlüssel", zeit=5)
tipp("Neuer Schlüsselbund…"); warte(lambda t: t == "OK", 30); f = felder(); print("Felder:", f, flush=True); foto("frage")
if f: adb("shell", "input", "tap", str(f[-1][1]), str(f[-1][2])); time.sleep(1.5)
adb("shell", "input", "text", "Anna"); time.sleep(1.5); print("getippt:", felder(), flush=True); foto("getippt"); tipp("OK"); time.sleep(2); print("danach:", " | ".join(k[0][:60] for k in da())[:1800], flush=True)
ok(bool(warte(lambda t: t == "Anna", 30)), "Schlüsselbund Anna angelegt")
print(adb("install", "-r", "probe.apk"), flush=True)
probe("HalloWelt"); ok(bool(warte(lambda t: t == "Anna", 60)), "markierter Text: Das kleine Fenster fragt nach dem Schlüsselbund, Anna ist gewählt"); tipp("Verschlüsseln")
k = warte(lambda t: t.startswith("ZURUECK"), 60); code = k[0].split(": ", 1)[1] if k else ""; ok(bool(re.fullmatch(r"[a-z2-7]{200,}", code)), f"der Code kommt in die andere App zurück ({len(code)} Zeichen)")
probe(code or "nichts", True); ok(bool(warte(lambda t: t == "HalloWelt", 60)), "markierter Code: wird gleich gelesen"); ok(any("Anna" in k[0] for k in da()), "mit dem Namen des Schlüsselbunds")
tipp("Kopieren"); tipp("Schließen")
if int(adb("shell", "getprop", "ro.build.version.sdk").strip() or 0) >= 29:
    kachel = f"{PKG}/.TextKachel"; adb("shell", "cmd", "statusbar", "add-tile", kachel); time.sleep(3); adb("shell", "cmd", "statusbar", "click-tile", kachel)
    ok(bool(warte(lambda t: t == "Anna", 60)), "Kachel: nimmt den kopierten Text und fragt nach dem Schlüsselbund"); tipp("Verschlüsseln")
    ok(bool(warte(lambda t: t in worte("Verschlüsselt und kopiert. Füge den Code jetzt in der anderen App ein."), 60)), "Kachel: verschlüsselt und kopiert"); tipp("Schließen")
    adb("shell", "cmd", "statusbar", "click-tile", kachel); ok(bool(warte(lambda t: t == "HalloWelt", 60)), "Kachel noch einmal: liest den kopierten Code"); tipp("Schließen")
tot = adb("logcat", "-d", "-s", "AndroidRuntime:E"); ok("FATAL EXCEPTION" not in tot, "kein Absturz"); print(tot[-1500:] if "FATAL" in tot else "", flush=True)
print("DIREKT IN ANDEREN APPS:", "ALLES OK" if not schlecht else f"{len(schlecht)} FEHLER", flush=True)
