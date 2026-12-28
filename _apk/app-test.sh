#!/usr/bin/env bash
# Installiert die APK im laufenden Emulator, startet den Selbsttest und die Oberfläche, macht Bildschirmfotos.
set -u
APK="$1"; OUT="$2"
PKG=de.tropfen.app
log() { adb logcat -d -v time -s python.stdout:V python.stderr:V TropfenJS:V Tropfen:V AndroidRuntime:E chaquopy:V > "$OUT/logcat-tropfen.txt" 2>/dev/null; }
adb install -r -g "$APK" > "$OUT/install.txt" 2>&1 || { cat "$OUT/install.txt"; echo "INSTALLATION FEHLGESCHLAGEN" > "$OUT/result.txt"; exit 1; }
cat "$OUT/install.txt"
adb shell appops set $PKG MANAGE_EXTERNAL_STORAGE allow || true
adb shell pm grant $PKG android.permission.RECORD_AUDIO || true
python3 "$(dirname "$0")/finger.py" || true            # für das Schloss „Fingerabdruck“; klappt es nicht, wird nur diese Prüfung übersprungen
adb logcat -c
adb shell am start -W -n $PKG/.MainActivity --ez selftest true
RES=""
for i in $(seq 1 240); do
  sleep 5; log
  if grep -q "TROPFEN-FINGER: warten" "$OUT/logcat-tropfen.txt" && ! grep -q "TROPFEN-FINGER: fertig" "$OUT/logcat-tropfen.txt"; then
    adb exec-out screencap -p > "$OUT/0-finger.png"; adb emu finger touch 1; sleep 1; adb emu finger remove 1
  fi
  if grep -q "TROPFEN-SELFTEST: ERGEBNIS" "$OUT/logcat-tropfen.txt"; then RES=$(grep "TROPFEN-SELFTEST: ERGEBNIS" "$OUT/logcat-tropfen.txt" | tail -1); break; fi
  if grep -q "FATAL EXCEPTION" "$OUT/logcat-tropfen.txt"; then break; fi
done
UI=""
for i in $(seq 1 60); do
  log
  if grep -q "TROPFEN-UI: gezeichnet" "$OUT/logcat-tropfen.txt"; then UI=ok; break; fi
  sleep 3
done
sleep 4
adb exec-out screencap -p > "$OUT/1-start.png"
adb shell input keyevent KEYCODE_ENTER; sleep 6
adb exec-out screencap -p > "$OUT/2-nach-enter.png"
adb shell input keyevent KEYCODE_BACK; sleep 3
adb exec-out screencap -p > "$OUT/3-nach-zurueck.png"
IMTEXT=ok; python3 "$(dirname "$0")/imtext.py" "$OUT" || IMTEXT="Fenster über markiertem Text oder Kachel: Fehler"
log
adb logcat -d -v time > "$OUT/logcat-alles.txt" 2>/dev/null
adb shell run-as $PKG cat files/tropfen-fehler.log > "$OUT/tropfen-fehler.log" 2>/dev/null || true
grep "TROPFEN" "$OUT/logcat-tropfen.txt" | sed 's/^.*TROPFEN/TROPFEN/' | head -80
echo "Selbsttest: ${RES:-keine Rückmeldung}"
echo "Oberfläche: ${UI:-nicht gezeichnet}"
echo "Direkt im Text: $IMTEXT"
if [[ "$RES" == *"ERGEBNIS OK"* && "$UI" == "ok" && "$IMTEXT" == "ok" ]] && ! grep -q "FATAL EXCEPTION" "$OUT/logcat-tropfen.txt"; then
  echo "OK" > "$OUT/result.txt"; exit 0
fi
echo "FEHLER: ${RES:-Selbsttest ohne Ergebnis}; Oberfläche ${UI:-nicht gezeichnet}; direkt im Text $IMTEXT" > "$OUT/result.txt"
exit 1
