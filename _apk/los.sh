#!/usr/bin/env bash
# los.sh 64|32: erst der gewohnte Ablauf (Selbsttest, Fingerabdruck, Start), dann alle Seiten antippen und fotografieren
O=_apk/aus$1; rm -rf $O; mkdir -p $O; cp _apk/app-test.sh _apk/imtext.py android/ci/; cp _apk/en.json tropfen/i18n/
adb root; sleep 3; adb wait-for-device; (python3 _apk/loecher.py $O/loecher.txt 130 &)
if [ -f _apk/nur-text ]; then adb install -r tropfen.apk; adb shell pm grant de.tropfen.app android.permission.POST_NOTIFICATIONS; else   # NUR_TEXT
timeout 420 bash android/ci/app-test.sh tropfen.apk $O > $O/ablauf.txt 2>&1; echo "app-test: $?" >> $O/ablauf.txt
timeout 420 python3 _apk/klick.py $O > $O/klick.txt 2>&1; echo "klick: $?" >> $O/klick.txt; fi
timeout 600 python3 _apk/text.py $O > $O/text.txt 2>&1; echo "text: $?" >> $O/text.txt; cat $O/text.txt | tail -40
adb exec-out screencap -p > $O/zuletzt.png; adb logcat -d -v time | tail -600 | gzip > $O/logcat-rest.txt.gz
adb logcat -d -v time -s python.stdout:V python.stderr:V TropfenJS:V Tropfen:V AndroidRuntime:E chaquopy:V > $O/logcat-ende.txt 2>/dev/null
adb logcat -d -v time | grep -E "FATAL|ANR in|de.tropfen.app" | tail -200 > $O/logcat-app.txt; rm -f $O/logcat-alles.txt
tail -30 $O/ablauf.txt; cat $O/klick.txt | tail -40; exit 0
