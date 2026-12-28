#!/usr/bin/env python3
"""Im Emulator einen Fingerabdruck einrichten, damit der Selbsttest das Schloss „Fingerabdruck“ (tropfen/data/tresor.py, Finger.java) wirklich benutzen
kann. Geht das nicht (andere Einstellungs-App, altes Android), ist das kein Fehler: Der Selbsttest überspringt diese eine Prüfung dann und sagt es.
Aufruf: python3 android/ci/finger.py   (ein laufender Emulator, adb im Pfad)"""
import re, subprocess, sys, time

PIN = "1111"
WEITER = re.compile(r"^(more|i agree|agree|agree and continue|next|start|continue|done|ok|got it|confirm|accept|scroll down)$", re.I)


def adb(*a, t=60):
    try: return subprocess.run(["adb", *a], capture_output=True, text=True, errors="replace", timeout=t).stdout
    except subprocess.TimeoutExpired: return ""


def anzahl() -> int:
    return max([int(x) for x in re.findall(r'"count":\s*(\d+)', adb("shell", "dumpsys", "fingerprint"))] + [0])


def knoepfe() -> list:
    adb("shell", "uiautomator", "dump", "/sdcard/u.xml"); x = adb("shell", "cat", "/sdcard/u.xml"); aus = []
    for m in re.finditer(r"<node [^>]*>", x):
        k = m[0]; text = re.search(r' text="([^"]*)"', k); b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', k)
        if text and b and text[1]: aus.append((text[1], (int(b[1]) + int(b[3])) // 2, (int(b[2]) + int(b[4])) // 2))
    return aus


def main() -> int:
    if int(adb("shell", "getprop", "ro.build.version.sdk").strip() or 0) < 30: print("Fingerabdruck: erst ab Android 11"); return 0
    adb("shell", "svc", "power", "stayon", "true"); adb("shell", "locksettings", "set-pin", PIN)
    adb("shell", "am", "start", "-a", "android.settings.FINGERPRINT_ENROLL"); time.sleep(5)
    for i in range(60):
        if anzahl(): break
        da = knoepfe(); texte = " | ".join(t for t, _x, _y in da)[:200]
        if re.search(r"\bPIN\b", texte) and not re.search(r"touch the sensor|put your finger|lift", texte, re.I):
            adb("shell", "input", "text", PIN); adb("shell", "input", "keyevent", "KEYCODE_ENTER"); time.sleep(3); continue
        k = next((x for x in da if WEITER.match(x[0].strip())), None)
        if k: adb("shell", "input", "tap", str(k[1]), str(k[2])); time.sleep(2)
        adb("emu", "finger", "touch", "1"); time.sleep(0.6); adb("emu", "finger", "remove", "1"); time.sleep(0.6)
        if i % 10 == 9: print("Fingerabdruck einrichten:", texte)
    n = anzahl(); print(f"Fingerabdruck: {n} eingerichtet" if n else "Fingerabdruck ließ sich hier nicht einrichten – diese Prüfung entfällt")
    adb("shell", "input", "keyevent", "KEYCODE_HOME"); time.sleep(2)
    return 0


if __name__ == "__main__": sys.exit(main())
