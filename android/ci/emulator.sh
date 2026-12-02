#!/usr/bin/env bash
# Startet einen Android-Emulator (bevorzugt Android 17 = API 37, sonst 36), installiert die APK und führt den
# eingebauten Selbsttest aus. Ergebnisse (Logcat, Bildschirmfotos) landen in ci-out/.
# Aufruf: bash android/ci/emulator.sh <apk> [api-stufen …]
set -u
APK="$1"; shift || true
LEVELS="${*:-37 36}"
OUT="${CI_OUT:-ci-out}"
mkdir -p "$OUT"
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
SDKM="$SDK/cmdline-tools/latest/bin/sdkmanager"
AVDM="$SDK/cmdline-tools/latest/bin/avdmanager"
[ -x "$SDKM" ] || SDKM="$(command -v sdkmanager)"
[ -x "$AVDM" ] || AVDM="$(command -v avdmanager)"
export PATH="$SDK/emulator:$SDK/platform-tools:$PATH"
yes | "$SDKM" --licenses > /dev/null 2>&1 || true
"$SDKM" --install "emulator" "platform-tools" > "$OUT/sdk-install.txt" 2>&1 || true
"$SDKM" --list > "$OUT/sdk-list.txt" 2>/dev/null || true

PKG=""; API=""
for lvl in $LEVELS; do
  for target in google_apis google_apis_playstore default; do
    cand=$(grep -oE "system-images;android-${lvl}(\.[0-9]+)?;${target};x86_64" "$OUT/sdk-list.txt" | sort -u | head -1)
    if [ -n "$cand" ]; then PKG="$cand"; API="$lvl"; break 2; fi
  done
done
if [ -z "$PKG" ]; then
  echo "Kein passendes Emulator-Abbild gefunden (gesucht: $LEVELS)" | tee "$OUT/result.txt"
  exit 1
fi
echo "Emulator-Abbild: $PKG" | tee "$OUT/abbild.txt"
"$SDKM" --install "$PKG" >> "$OUT/sdk-install.txt" 2>&1
echo no | "$AVDM" create avd -n tropfen -k "$PKG" -d pixel_7 --force >> "$OUT/sdk-install.txt" 2>&1 || \
  echo no | "$AVDM" create avd -n tropfen -k "$PKG" --force >> "$OUT/sdk-install.txt" 2>&1
CFG="$HOME/.android/avd/tropfen.avd/config.ini"
if [ -f "$CFG" ]; then
  { echo "hw.ramSize=4096"; echo "disk.dataPartition.size=6G"; echo "hw.keyboard=yes"; } >> "$CFG"
fi

emulator -avd tropfen -no-window -gpu swiftshader_indirect -no-snapshot -no-boot-anim -camera-back none \
  -camera-front none -netdelay none -netspeed full > "$OUT/emulator.txt" 2>&1 &
EMU=$!
adb wait-for-device
for i in $(seq 1 180); do
  [ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = "1" ] && break
  sleep 3
done
sleep 10
adb shell settings put global window_animation_scale 0 || true
adb shell settings put global transition_animation_scale 0 || true
adb shell settings put global animator_duration_scale 0 || true
adb shell getprop ro.build.version.release > "$OUT/android-version.txt"
echo "API $API, Android $(cat "$OUT/android-version.txt")"

bash "$(dirname "$0")/app-test.sh" "$APK" "$OUT"
RC=$?
adb emu kill > /dev/null 2>&1 || kill $EMU > /dev/null 2>&1 || true
exit $RC
