#!/usr/bin/env python3
"""Im Emulator: „Tropfen“ über markiertem Text (ImText.java) und die Kachel „Tropfen sperren“ (SperrKachel.java). Aufruf nach dem Start der App:
python3 android/ci/imtext.py ORDNER   (ein laufender Emulator, adb im Pfad; Bildschirmfotos kommen in den Ordner). Rückgabe 0 = in Ordnung"""
import json, os, shlex, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from finger import adb, knoepfe                                     # noqa: E402

PKG, OUT = "de.tropfen.app", sys.argv[1]
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tropfen", "i18n", "en.json"), encoding="utf-8") as f: EN = json.load(f)["texte"]
FAELLE = (("nur-lesen", "Bis morgen um acht!", True, "Das ist kein Tropfen-Code. Verschlüsseln geht dort, wo du selbst schreibst: Markiere deinen Text im Eingabefeld."),
          ("ohne-bund", "Bis morgen um acht!", False, "Es gibt noch keinen eigenen Schlüsselbund. Lege in Tropfen auf der Seite „Schlüssel“ einen an."))
schlecht = 0


def foto(n):
    with open(os.path.join(OUT, f"imtext-{n}.png"), "wb") as f: f.write(subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True).stdout)


for name, text, lesen, satz in FAELLE:
    adb("shell", "am start -a android.intent.action.PROCESS_TEXT -t text/plain --es android.intent.extra.PROCESS_TEXT " + shlex.quote(text) + f" --ez android.intent.extra.PROCESS_TEXT_READONLY {str(lesen).lower()} -n {PKG}/.ImText")
    for _ in range(20):
        time.sleep(1.5); da = [t for t, _x, _y in knoepfe()]
        if any(t in (satz, EN[satz]) for t in da): break
    gut = any(t in (satz, EN[satz]) for t in da) and any(t in ("Schließen", EN["Schließen"]) for t in da); schlecht += not gut
    foto(name); print("TROPFEN-IMTEXT:", name, "OK" if gut else f"FEHLER {da[:12]}", flush=True); adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1.5)
if int(adb("shell", "getprop", "ro.build.version.sdk").strip() or 0) >= 29:
    adb("shell", "cmd", "statusbar", "add-tile", f"{PKG}/.SperrKachel"); time.sleep(3); adb("shell", "cmd", "statusbar", "click-tile", f"{PKG}/.SperrKachel"); time.sleep(3)
    adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity"); W = lambda t: (t, EN[t]); ist = lambda da, t: next((x for x in da if x[0] in W(t)), None); gut = False
    for _ in range(12):                                            # gesperrt heißt: Das Sperrbild ist da, und von der Seite darunter ist nichts mehr zu lesen
        time.sleep(1.5); da = knoepfe(); gut = bool(ist(da, "Tropfen ist gesperrt") and ist(da, "Entsperren")) and not ist(da, "Verschlüsseln")
        if gut: break
    foto("gesperrt"); schlecht += not gut; print("TROPFEN-KACHEL:", "OK (gesperrt, alles verdeckt)" if gut else f"FEHLER {[x[0][:30] for x in da][:14]}", flush=True); auf = ist(da, "Entsperren")
    if auf: adb("shell", "input", "tap", str(auf[1]), str(auf[2])); time.sleep(3)
    adb("shell", "cmd", "statusbar", "add-tile", f"{PKG}/.TextKachel"); time.sleep(3); adb("shell", "cmd", "statusbar", "click-tile", f"{PKG}/.TextKachel"); gut = False; SAETZE = ("In der Zwischenablage ist kein Text.", FAELLE[1][3])
    for _ in range(12):                                            # je nachdem, ob gerade etwas kopiert ist
        time.sleep(1.5); da = knoepfe(); gut = any(ist(da, t) for t in SAETZE) and bool(ist(da, "Schließen"))
        if gut: break
    foto("kopiert"); schlecht += not gut; print("TROPFEN-KACHEL 2:", "OK" if gut else f"FEHLER {[x[0][:30] for x in da][:14]}", flush=True); adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1.5)
adb("shell", "am", "start", "-n", f"{PKG}/.MainActivity"); time.sleep(3); foto("danach")
if "FATAL EXCEPTION" in adb("logcat", "-d", "-s", "AndroidRuntime:E"): schlecht += 1; print("TROPFEN-IMTEXT: Absturz", flush=True)
sys.exit(schlecht > 0)
