"""„Tropfen“ über markiertem Text, einmal ganz durch: Schlüsselbund anlegen, in der Kontakte-App einen Namen markieren, verschlüsseln lassen (ersetzt den Text), den Code markieren und lesen."""
import json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.join("android", "ci")); from finger import adb                  # noqa: E402
OUT = sys.argv[1]; EN = json.load(open("tropfen/i18n/en.json", encoding="utf-8"))["texte"]; nr = [0]


def foto(n):
    nr[0] += 1; b = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout
    open(os.path.join(OUT, f"t{nr[0]:02d}-{n}.png"), "wb").write(b)


def da():
    """Alles Sichtbare, auch aus kleinen Fenstern darüber (das Menü über einer Markierung ist ein eigenes)"""
    adb("shell", "rm", "-f", "/sdcard/u.xml"); adb("shell", "uiautomator", "dump", "--windows", "/sdcard/u.xml"); x = adb("shell", "cat", "/sdcard/u.xml"); aus = []
    if "<node" not in x: adb("shell", "uiautomator", "dump", "/sdcard/u.xml"); x = adb("shell", "cat", "/sdcard/u.xml")
    for k in re.findall(r"<node [^>]*>", x):
        g = lambda n: (re.search(rf' {n}="([^"]*)"', k) or [0, ""])[1]; b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', k)
        if b and (g("text") or g("content-desc")): aus.append((g("text"), g("content-desc"), g("class"), (int(b[1]) + int(b[3])) // 2, (int(b[2]) + int(b[4])) // 2))
    return aus


def zeig(n): foto(n); print(n, "|", " | ".join((t or "~" + c)[:50] for t, c, *_r in da())[:900], flush=True)
def tipp(*soll, warte=2.5, versuche=6):
    alle = {s for x in soll for s in (x, EN.get(x, x))}
    for _ in range(versuche):
        k = next((k for k in da() if k[0].strip() in alle or k[1].strip() in alle), None)
        if k: adb("shell", "input", "tap", str(k[3]), str(k[4])); time.sleep(warte); print("getippt:", k, flush=True); return True
        time.sleep(1.5)
    print("NICHT DA:", soll, flush=True); return False


def lang(k):
    """Antippen, warten, bis die Tastatur da ist (das Feld rutscht dann hoch), und dort lange drücken"""
    adb("shell", "input", "tap", str(k[3]), str(k[4])); time.sleep(3); n = next((x for x in da() if x[0] == k[0] and x[2] == k[2]), k); x = min(n[3], 110) if len(n[0]) < 40 else n[3]
    print("lange drücken:", x, n[4], flush=True); adb("shell", "input", "swipe", str(x), str(n[4]), str(x), str(n[4]), "1300"); time.sleep(2)


def menue():
    """Im Menü über der Markierung „Tropfen“ antippen, notfalls hinter den drei Punkten"""
    if any(k[0] == "Tropfen" for k in da()): return tipp("Tropfen")
    return tipp("More options", "Weitere Optionen", versuche=3) and (time.sleep(1.5) or zeig("mehr") or tipp("Tropfen"))


adb("shell", "am", "start", "-W", "-n", "de.tropfen.app/.MainActivity"); time.sleep(6); tipp("Später", versuche=2)
for _ in range(6):                                                 # der erste Tipp kommt manchmal, bevor die Seite zuhört
    if any(k[0] in ("Neuer Schlüsselbund…", EN["Neuer Schlüsselbund…"]) for k in da()): break
    tipp("Schlüssel", versuche=2)
tipp("Neuer Schlüsselbund…"); zeig("neuer-bund")
for _ in range(20):                                                # der Emulator ist langsam: warten, bis das Fenster mit dem Namen da ist
    if any(k[0] == "OK" for k in da()): break
    time.sleep(1.5)
adb("shell", "input", "text", "Anna"); time.sleep(1.5); zeig("name"); tipp("OK"); time.sleep(6); zeig("bund-da")
adb("shell", "am start -a android.intent.action.INSERT -t vnd.android.cursor.dir/contact --es name HalloWelt"); time.sleep(5); zeig("kontakt"); tipp("CANCEL", "Cancel", "Skip", versuche=1); feld = None
for _ in range(15):
    feld = next((k for k in da() if "HalloWelt" in k[0]), None)
    if feld: break
    time.sleep(1.5)
print("Feld:", feld, flush=True); gut = False
if feld:
    lang(feld); zeig("markiert")
    if menue():
        time.sleep(3); zeig("fenster"); tipp("Verschlüsseln"); time.sleep(8); zeig("ersetzt"); code = next((k for k in da() if len(k[0]) > 200), None); print("CODE:", code and (len(code[0]), code[0][:40]), flush=True)
        if code:
            lang(code); tipp("Select all", "Alles auswählen", versuche=1); zeig("code-markiert")
            if menue(): time.sleep(8); zeig("gelesen"); gut = any(k[0] == "HalloWelt" for k in da())
print("DIREKT IM TEXT:", "OK" if gut else "NICHT GESCHAFFT", flush=True)
