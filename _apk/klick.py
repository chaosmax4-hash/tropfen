"""Handy-App im Emulator bedienen: jede Seite und ein paar neue Fenster antippen, Bildschirmfotos und sichtbare Texte ablegen."""
import json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.join("android", "ci")); from finger import adb, knoepfe                  # noqa: E402
OUT = sys.argv[1]; EN = json.load(open("tropfen/i18n/en.json", encoding="utf-8"))["texte"]; nr = [0]
B, H = (int(x) for x in re.search(r"(\d+)x(\d+)", adb("shell", "wm", "size"))[0].split("x"))


def foto(n):
    nr[0] += 1; b = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout
    open(os.path.join(OUT, f"s{nr[0]:02d}-{n}.png"), "wb").write(b); print("BILD", nr[0], n, len(b), flush=True)


def rollen(runter=True): adb("shell", "input", "swipe", str(B // 2), str(int(H * (.72 if runter else .35))), str(B // 2), str(int(H * (.35 if runter else .80))), "400"); time.sleep(1.2)


def tippe(text, rollt=0, warte=3.0):
    soll = {text, EN.get(text, text)}
    for i in range(rollt + 1):
        da = knoepfe(); k = next((x for x in da if x[0].strip() in soll and 60 < x[2] < H - 20), None)
        if k: adb("shell", "input", "tap", str(k[1]), str(k[2])); time.sleep(warte); print("getippt:", text, k, flush=True); return True
        if i < rollt: rollen()
    print("NICHT GEFUNDEN:", text, "| da:", " | ".join(x[0][:30] for x in da)[:900], flush=True); return False


def texte(n): print("TEXTE", n, " | ".join(x[0][:60] for x in knoepfe())[:1500], flush=True)
def zurueck():
    if any(x[0].startswith("Tropfen 3") for x in knoepfe()[:3]): return                   # kein Fenster offen: „Zurück“ verließe die App
    adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(2)


def schliessen():
    """Willkommen oder Rückfrage offen? Weg damit."""
    for _ in range(3):
        if any(x[0].startswith("Tropfen 3") for x in knoepfe()[:3]): return
        if not (tippe("Später") or tippe("Nein")): zurueck()


adb("shell", "am", "start", "-W", "-n", "de.tropfen.app/.MainActivity"); time.sleep(5); knoepfe(); texte("Start"); foto("start"); schliessen(); foto("haupt")
print("WebView:", re.findall(r"Current WebView package[^\n]*", adb("shell", "dumpsys", "webviewupdate")), flush=True)
if tippe("Einstellungen") and tippe("Schlüssel nicht auf Bildschirmfotos und Übertragungen zeigen", rollt=7): foto("Fotoschutz aus")
for seite in ("Nachricht", "Dateien", "Laufwerke", "Schlüssel", "Ton", "Einstellungen"):
    for _ in range(3): rollen(False)
    if not tippe(seite): continue
    foto(seite)
    for t in range(3): rollen(); foto(f"{seite}-{t + 2}")
for seite, knopf in (("Schlüssel", "Neuer Schlüsselbund…"), ("Schlüssel", "Notfallkarte…"), ("Schlüssel", "Schützen…"), ("Schlüssel", "Alle anzeigen…"), ("Dateien", "Datei verschlüsseln…")):
    for _ in range(4): rollen(False)
    if tippe(seite) and tippe(knopf, rollt=5): texte(knopf); foto(re.sub(r"\W", "", knopf)); zurueck()
for _ in range(4): rollen(False)
if tippe("Hilfe"): texte("Hilfe"); foto("Hilfe"); zurueck()
foto("ende")
