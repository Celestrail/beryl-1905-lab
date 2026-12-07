#!/system/bin/sh
echo "=== su paths the app probes ==="
ls -la /system/bin/su /system/xbin/su /system/sbin/su /su /data/local/xbin/su 2>&1
echo "=== clear app's remembered root-block + relaunch ==="
am force-stop com.nokia.wifi
pm clear com.nokia.wifi
sleep 2
logcat -c 2>/dev/null
am start -n com.nokia.wifi/.MainActivity >/dev/null 2>&1
sleep 20
pid=$(pidof com.nokia.wifi | tr ' ' '\n' | head -1)
echo "nokia pid: $pid (alive=$(test -n "$pid" && echo yes || echo no))"
echo "=== app's own log lines (root/detect/err) ==="
logcat -d 2>/dev/null | grep -iE "nokia|flutter" | grep -iE "root|detect|denied|error|fail" | head -20
echo "=== UI dump (flutter) ==="
uiautomator dump /sdcard/wd3.xml >/dev/null 2>&1 || uiautomator dump /sdcard/window_dump.xml >/dev/null 2>&1
echo "dump done"
echo DONE
