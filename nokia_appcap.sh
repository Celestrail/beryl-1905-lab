#!/system/sh
# Capture the nokia app's real behavior: screenshot + its own logcat + mDNS/gateway target
echo "== launching nokia app fresh =="
logcat -c
monkey -p com.nokia.wifi -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
sleep 16
APP=$(ps -A | awk '$NF=="com.nokia.wifi"{print $2}' | head -1)
echo "NOKIA PID=$APP"
# screencap as root in a subshell (does NOT replace this shell)
( exec -a su /sbin/magisk -c 'screencap -p /sdcard/nokia_now.png; echo shot-done' )
echo "shot bytes: $(ls -la /sdcard/nokia_now.png 2>/dev/null | awk '{print $5}')"
echo "=== current focus window ==="
dumpsys window 2>/dev/null | grep -a 'mCurrentFocus' | tail -1
echo "=== nokia app own logcat (last 400, app-relevant tags only) ==="
logcat -d --pid="$APP" 2>/dev/null | grep -aiE 'nokia|zerotouch|zero_touch|onboard|gwif|gateway|l1_|nonce|beacon|http|403|192\.168\.|mdns|nokiadevice|wifidirect|pairing' | tail -70
echo "=== mDNS: what does the phone see as nokiadevice.local? ==="
nslookup nokiadevice.local 2>/dev/null | head -5
echo "=== phone's lan (where it can reach beacons) ==="
ip -4 addr show wlan0 2>/dev/null | grep -a inet
